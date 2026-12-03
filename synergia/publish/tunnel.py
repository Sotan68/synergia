"""Serve one local file at a temporary public https link (a free Cloudflare quick tunnel).

Instagram's API (with Instagram Login) can't take a video file directly: it downloads the video
from a public URL. While a Reel is being posted, serve() shares just that one file, under a random
path, through `cloudflared tunnel --url`, and closes everything as soon as Instagram has it.
No Cloudflare account is needed. cloudflared.exe is downloaded to tools/ on first use.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from synergia.config import ROOT
from synergia.publish import https_context

DOWNLOAD_URL = ("https://github.com/cloudflare/cloudflared/releases/latest/download/"
                "cloudflared-windows-amd64.exe")
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
START_TIMEOUT = 60      # seconds for cloudflared to print its URL
REACH_TIMEOUT = 60      # seconds to wait for the URL to answer from the internet


class TunnelError(RuntimeError):
    pass


def exe_path() -> Path:
    return ROOT / "tools" / "cloudflared.exe"


def ensure_cloudflared() -> Path:
    """cloudflared.exe in tools/, downloaded from Cloudflare's GitHub releases the first time."""
    exe = exe_path()
    if exe.is_file():
        return exe
    exe.parent.mkdir(parents=True, exist_ok=True)
    part = exe.with_suffix(".part")
    try:
        with urllib.request.urlopen(DOWNLOAD_URL, timeout=120, context=https_context()) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    except OSError as e:
        part.unlink(missing_ok=True)
        raise TunnelError(f"Couldn't download cloudflared (needed to post to Instagram): {e}") from e
    part.replace(exe)
    return exe


def parse_tunnel_url(line: str) -> str | None:
    """The quick-tunnel address in a line of cloudflared's output, if there is one."""
    m = URL_RE.search(line)
    return m.group(0) if m else None


def _handler(path: Path, route: str):
    size = path.stat().st_size

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:   # keep the console quiet
            pass

        def _range(self) -> tuple[int, int] | None:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
            if not m or not any(m.groups()):
                return None
            a, b = m.groups()
            if a == "":                        # last N bytes
                start, end = max(0, size - int(b)), size - 1
            else:
                start, end = int(a), min(int(b), size - 1) if b else size - 1
            return (start, end) if start <= end < size else None

        def _send(self, body: bool) -> None:
            if self.path.split("?", 1)[0] != route:
                self.send_error(404)
                return
            rng = self._range()
            start, end = rng or (0, size - 1)
            self.send_response(206 if rng else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if rng:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if not body:
                return
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                try:
                    while left > 0 and (chunk := f.read(min(1 << 16, left))):
                        self.wfile.write(chunk)
                        left -= len(chunk)
                except (ConnectionError, OSError):
                    pass   # the downloader hung up

        def do_GET(self) -> None:  # noqa: N802
            self._send(True)

        def do_HEAD(self) -> None:  # noqa: N802
            self._send(False)

    return Handler


def _public_ip(host: str) -> str | None:
    """Look the host up with Cloudflare's public DNS (over HTTPS), not this PC's resolver: a fresh
    quick-tunnel name asked too early gets cached here as "doesn't exist" for minutes."""
    req = urllib.request.Request(f"https://cloudflare-dns.com/dns-query?name={host}&type=A",
                                 headers={"Accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(req, timeout=10, context=https_context()) as r:
            answers = json.loads(r.read().decode("utf-8")).get("Answer") or []
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return next((a["data"] for a in answers if a.get("type") == 1), None)


def fetch(url: str, method: str = "HEAD", headers: dict | None = None) -> tuple[int, bytes]:
    """HTTPS request to a quick-tunnel URL, connecting to the address public DNS gives for it."""
    import http.client
    import socket

    parts = urllib.parse.urlsplit(url)
    ip = _public_ip(parts.hostname or "")
    if not ip:
        raise OSError(f"{parts.hostname} doesn't resolve yet")
    ctx = https_context()
    sock = socket.create_connection((ip, 443), timeout=20)
    conn = http.client.HTTPSConnection(parts.hostname, 443, timeout=20, context=ctx)
    conn.sock = ctx.wrap_socket(sock, server_hostname=parts.hostname)
    try:
        conn.request(method, parts.path or "/", headers={"User-Agent": "Synergia", **(headers or {})})
        r = conn.getresponse()
        return r.status, r.read()
    finally:
        conn.close()


def _reachable(url: str) -> bool:
    try:
        return fetch(url)[0] == 200
    except (OSError, ValueError, Exception):  # noqa: BLE001 — any failure just means "not yet"
        return False


@contextmanager
def serve(path: Path) -> Iterator[str]:
    """Yield a public https URL for `path`; the file stops being reachable when the block ends."""
    path = Path(path)
    route = f"/{secrets.token_urlsafe(24)}{path.suffix}"
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(path, route))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    proc = None
    try:
        exe = ensure_cloudflared()
        proc = subprocess.Popen(
            [str(exe), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{server.server_port}"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "NO_COLOR": "1"})
        found: dict = {}

        def read() -> None:   # cloudflared keeps writing logs; drain them so it never blocks
            for line in proc.stdout:
                if "url" not in found and (u := parse_tunnel_url(line)):
                    found["url"] = u
            found["eof"] = True

        threading.Thread(target=read, daemon=True).start()
        deadline = time.monotonic() + START_TIMEOUT
        while "url" not in found:
            if found.get("eof") or proc.poll() is not None:
                raise TunnelError("cloudflared stopped before opening the tunnel.")
            if time.monotonic() > deadline:
                raise TunnelError("cloudflared didn't open a tunnel in time. Check the internet "
                                  "connection and try again.")
            time.sleep(0.2)
        url = found["url"] + route
        # The new hostname takes a few seconds to work. If it still isn't reachable after the
        # wait, carry on anyway: Instagram reports an error if it can't download the video either.
        deadline = time.monotonic() + REACH_TIMEOUT
        while not _reachable(url) and time.monotonic() < deadline:
            if proc.poll() is not None:
                raise TunnelError("cloudflared stopped while the tunnel was starting.")
            time.sleep(3)
        yield url
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        server.shutdown()
        server.server_close()
