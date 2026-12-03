"""Post a run folder's video to Instagram as a Reel (Instagram API with Instagram Login).

One-time setup is in the README ("Posting to Instagram"): a Meta developer app with the Instagram
use case and the access token its dashboard generates, pasted into Synergia (Upload page). Two kinds
of token work: "API setup with Instagram login" (IG…, graph.instagram.com, 60 days, renewed here
while in use) and, for apps created since late 2026, "API setup with Unified login" (EAA…, a
system-user token for graph.facebook.com that doesn't expire). Publishing is the same on both.

Instagram downloads the video from a public link, so it is served through a temporary tunnel
(publish/tunnel.py) while Instagram fetches it. The API can't schedule, so publish() waits until
the go-live time before the final "publish" call.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta

from synergia.config import CFG
from synergia.publish import Post, https_context, record

GRAPH = "https://graph.instagram.com"          # tokens from "API setup with Instagram login" (IG…)
GRAPH_FB = "https://graph.facebook.com"        # tokens from "Unified login" / "Facebook login" (EAA…)
CAPTION_MAX = 2200
MIN_SECONDS, MAX_SECONDS = 3, 15 * 60
MAX_BYTES = 300 * 1024 * 1024
REFRESH_EVERY = timedelta(days=3)     # renew the 60-day token this often (it must be a day old)
POLL_SECONDS = 5
PROCESS_TIMEOUT = 15 * 60             # Instagram's video processing


class NotConfigured(RuntimeError):
    pass


class NeedsSignIn(RuntimeError):
    """The saved token expired or was revoked: a new one has to be pasted in."""


class ApiError(RuntimeError):
    def __init__(self, msg: str, code: int | None = None, subcode: int | None = None):
        super().__init__(msg)
        self.code, self.subcode = code, subcode


def _cfg(name: str, default):
    return getattr(getattr(CFG, "instagram", None), name, default)


def _token_path():
    return _cfg("token_file", CFG.root / "secrets" / "instagram_token.json")


def _version() -> str:
    return str(_cfg("api_version", "v23.0"))


# ---------------------------------------------------------------- token file

def load_token() -> dict:
    try:
        data = json.loads(_token_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and data.get("access_token") else {}
    except (OSError, ValueError):
        return {}


def _save_token(data: dict) -> None:
    p = _token_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1), encoding="utf-8")


def is_configured() -> bool:
    return bool(load_token())


def username() -> str:
    return load_token().get("username", "")


def connected_at() -> datetime | None:
    at = load_token().get("connected_at")
    try:
        return datetime.fromisoformat(at).astimezone() if at else None
    except ValueError:
        return None


def needs_refresh(data: dict, now: datetime | None = None) -> bool:
    now = now or datetime.now().astimezone()
    try:
        last = datetime.fromisoformat(data.get("refreshed_at") or data["connected_at"]).astimezone()
    except (KeyError, ValueError):
        return True
    return now - last >= REFRESH_EVERY


# ---------------------------------------------------------------- HTTP

def host_for(token: str) -> str:
    """Instagram Login tokens start with "IG"; the others (Unified login's system-user tokens and
    Facebook Login tokens, "EAA…") are used on graph.facebook.com."""
    return GRAPH if token.strip().startswith("IG") else GRAPH_FB


def _call(method: str, path: str, params: dict, timeout: int = 60, host: str = GRAPH) -> dict:
    url = path if path.startswith("http") else f"{host}/{_version()}/{path.lstrip('/')}"
    data = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data}")
    else:
        req = urllib.request.Request(url, data=data.encode(), method=method,
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=https_context()) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except (ValueError, OSError):
            err = {}
        msg = err.get("error_user_msg") or err.get("message") or f"HTTP {e.code}"
        code = err.get("code")
        if code == 190:
            raise NeedsSignIn("The Instagram token has expired or was revoked. Generate a new one in "
                              "the Meta app and paste it on the Upload page.") from e
        raise ApiError(_friendly(msg, code, err.get("error_subcode")), code,
                       err.get("error_subcode")) from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise ApiError(f"Couldn't reach Instagram: {getattr(e, 'reason', e)}") from e


def _friendly(msg: str, code: int | None, subcode: int | None) -> str:
    if code in (4, 17, 32, 613):
        return "Instagram's API rate limit was hit. Try again in an hour."
    if subcode == 2207042 or code == 9:
        return "Instagram's limit of 100 API posts a day was reached. Try again tomorrow."
    if code == 10 or code == 200:
        return (f"Instagram refused the permission ({msg}). Check the Meta app's token has the "
                "content publishing permission (instagram_business_content_publish or "
                "instagram_content_publish) and your account is added to it.")
    return msg


def _authed(method: str, path: str, params: dict | None = None, timeout: int = 60) -> dict:
    tok = _token()
    return _call(method, path, {**(params or {}), "access_token": tok["access_token"]}, timeout,
                 tok.get("host") or GRAPH)


def _token() -> dict:
    data = load_token()
    if not data:
        raise NotConfigured("Instagram isn't connected. Paste an access token on the Upload page "
                            "(see 'Posting to Instagram' in README.md).")
    if (data.get("host") or GRAPH) == GRAPH and needs_refresh(data):   # system-user tokens don't expire
        try:
            res = _call("GET", f"{GRAPH}/refresh_access_token",
                        {"grant_type": "ig_refresh_token", "access_token": data["access_token"]})
        except ApiError:
            return data           # e.g. younger than a day: keep using the current token
        if res.get("access_token"):
            data["access_token"] = res["access_token"]
            if res.get("expires_in"):
                data["expires_at"] = (datetime.now().astimezone()
                                      + timedelta(seconds=int(res["expires_in"]))).isoformat(timespec="seconds")
        data["refreshed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        _save_token(data)
    return data


def _fb_account(token: str, account_id: str) -> tuple[str, str]:
    """(Instagram account ID, username) for a graph.facebook.com token."""
    def call(path: str, fields: str) -> dict:
        return _call("GET", path, {"fields": fields, "access_token": token}, host=GRAPH_FB)

    if account_id:
        acc = call(account_id, "id,username")
        return str(acc.get("id") or account_id), acc.get("username", "")
    found: list[dict] = []
    try:   # Unified login: the Instagram accounts assigned to the system user
        found = call("me/assigned_instagram_accounts", "id,username").get("data") or []
    except ApiError:
        pass
    if not found:
        try:   # Facebook login: Instagram accounts linked to the user's Pages
            pages = call("me/accounts", "instagram_business_account{id,username}").get("data") or []
            found = [p["instagram_business_account"] for p in pages if p.get("instagram_business_account")]
        except ApiError:
            pass
    if len(found) == 1:
        return str(found[0]["id"]), found[0].get("username", "")
    raise ValueError("Couldn't tell which Instagram account this token is for. Paste the Instagram "
                     "account ID too (it's shown next to the account in the Meta app).")


def connect(token: str, account_id: str = "") -> str:
    """Check a pasted access token, save it, and return the account's @username."""
    token, account_id = token.strip(), (account_id or "").strip()
    if not token:
        raise ValueError("Paste the access token first.")
    host = host_for(token)
    try:
        if host == GRAPH:
            me = _call("GET", "me", {"fields": "user_id,username,account_type", "access_token": token})
            uid, name = str(me.get("user_id") or me.get("id") or ""), me.get("username", "")
        else:
            uid, name = _fb_account(token, account_id)
    except NeedsSignIn as e:
        raise ValueError("Instagram didn't accept that token. Generate a new one and copy all of it.") from e
    if not uid:
        raise ValueError("Instagram didn't return the account for that token.")
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    _save_token({"access_token": token, "user_id": uid, "username": name, "host": host,
                 "connected_at": now, "refreshed_at": now})
    return name


def disconnect() -> None:
    _token_path().unlink(missing_ok=True)


# ---------------------------------------------------------------- caption + checks

def build_caption(post: Post) -> str:
    """Title, then the description, keeping only the first max_hashtags hashtags."""
    keep = int(_cfg("max_hashtags", 5))
    seen: list[str] = []

    def tag(m: re.Match) -> str:
        t = m.group(1).lower()
        if t in seen:
            return m.group(0)
        if len(seen) < keep:
            seen.append(t)
            return m.group(0)
        return ""

    desc = re.sub(r"(?<![\w&])#(\w+)", tag, post.description)
    desc = re.sub(r"[ \t]{2,}", " ", desc)
    desc = "\n".join(line.rstrip() for line in desc.splitlines()).strip()
    desc = re.sub(r"\n{3,}", "\n\n", desc)
    text = "\n\n".join(x for x in (post.title.strip(), desc) if x)
    if len(text) > CAPTION_MAX:
        text = text[:CAPTION_MAX - 1].rsplit(" ", 1)[0].rstrip() + "…"
    return text


def reel_warnings(info: dict, size: int) -> list[str]:
    """Reasons Instagram would reject the video or not show it as a full-screen Reel."""
    w = []
    if info["duration"] < MIN_SECONDS:
        w.append(f"video is {info['duration']:.1f}s; Reels must be at least {MIN_SECONDS}s")
    if info["duration"] > MAX_SECONDS:
        w.append(f"video is {info['duration'] / 60:.0f} min; Reels posted through the API max out at 15 min")
    if size > MAX_BYTES:
        w.append(f"video is {size / 1e6:.0f} MB; the limit is 300 MB")
    if info["height"] < info["width"]:
        w.append(f"video is landscape ({info['width']}x{info['height']}); Reels should be vertical (9:16)")
    return w


def is_limit_error(err: BaseException) -> bool:
    return isinstance(err, ApiError) and (err.code in (4, 9, 17, 32, 613) or err.subcode == 2207042)


# ---------------------------------------------------------------- publishing

def publish(post: Post, at: datetime | None = None,
            on_status: Callable[[str], None] | None = None) -> dict:
    """Post post.video as a Reel and record it in posted.json. If `at` is in the future, the Reel
    is prepared now and goes live at that time. Returns {'id', 'url', 'file'}."""
    from synergia.publish import tunnel

    say = on_status or (lambda _m: None)
    user = _token()["user_id"]
    say("Opening a temporary link for Instagram…")
    with tunnel.serve(post.video) as url:
        say("Instagram is downloading the video…")
        container = _authed("POST", f"{user}/media", {
            "media_type": "REELS", "video_url": url, "caption": build_caption(post),
            "share_to_feed": "true" if _cfg("share_to_feed", True) else "false"})["id"]
        deadline = time.monotonic() + PROCESS_TIMEOUT
        while True:
            st = _authed("GET", container, {"fields": "status_code,status"})
            code = st.get("status_code")
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                raise ApiError(f"Instagram couldn't process the video: {st.get('status') or code}")
            if time.monotonic() > deadline:
                raise ApiError("Instagram took too long to process the video.")
            say("Instagram is processing the video…")
            time.sleep(POLL_SECONDS)
    if at:
        wait = (at - datetime.now().astimezone()).total_seconds()
        if wait > 0:
            say(f"Ready. Waiting to post at {at:%H:%M}…")
            time.sleep(wait)
    say("Posting…")
    media = _authed("POST", f"{user}/media_publish", {"creation_id": container})["id"]
    try:
        link = _authed("GET", media, {"fields": "permalink"}).get("permalink")
    except ApiError:
        link = None
    result = {"id": media, "url": link or f"https://www.instagram.com/{username()}/", "file": post.video.name}
    record(post.folder, "instagram", result)
    return result
