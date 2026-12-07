"""Free disk space: delete the run folders of videos that are already live, and old podcast downloads.

A run folder is deleted (video, slides, caption, everything) once the video has been live on
YouTube and/or Instagram for a chosen number of days. Optionally also old runs Synergia never
posted (test renders, or videos posted by hand). Never touched: videos never posted by
Synergia, anything still waiting in the upload queue or for its Reel, and anything whose go-live
time hasn't come yet. The topic history lives elsewhere (cache/history.json), so Synergia still
won't repeat those topics.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from synergia.config import CFG
from synergia.publish import read_ledger

PLATFORMS = ("youtube", "instagram")


@dataclass
class Candidate:
    folder: Path
    size: int
    live_since: datetime


def _when(entry: dict) -> datetime | None:
    """When a post went (or goes) live: its scheduled time, else when it was uploaded."""
    for key in ("publish_at", "uploaded_at"):
        try:
            if entry.get(key):
                return datetime.fromisoformat(entry[key]).astimezone()
        except ValueError:
            pass
    return None


def _pending(folder: Path) -> bool:
    """Still waiting for YouTube or for its Reel (these need the video file)."""
    from synergia.publish import instagram, queue
    if queue.entry(folder):
        return True
    return bool(instagram.is_configured() and queue.ig_entry(folder))


def size_of(paths: list[Path]) -> int:
    total = 0
    for p in paths:
        try:
            total += sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() \
                else p.stat().st_size
        except OSError:
            pass
    return total


def candidate(folder: Path, cutoff: datetime, now: datetime) -> Candidate | None:
    """The run folder, if it is live everywhere it was posted and has been since before `cutoff`."""
    ledger = read_ledger(folder)
    posts = [ledger[p] for p in PLATFORMS if isinstance(ledger.get(p), dict)]
    if not posts or _pending(folder):
        return None
    times = [_when(p) for p in posts]
    if any(t is None or t > now for t in times):         # not live yet (or no date to go by)
        return None
    live = max(times)
    if live > cutoff:
        return None
    return Candidate(folder, size_of([folder]), live)


def run_folders() -> list[Path]:
    root = CFG.output.dir
    return sorted((d for d in root.glob("*/*") if d.is_dir()), key=lambda d: d.name) if root.is_dir() else []


def candidates(days: int, now: datetime | None = None) -> list[Candidate]:
    now = now or datetime.now().astimezone()
    cutoff = now - timedelta(days=days)
    return [c for d in run_folders() if (c := candidate(d, cutoff, now))]


def _made_at(folder: Path) -> datetime:
    """When a run was rendered: the date in its name (2026-11-16_193403_...), else the folder date."""
    try:
        return datetime.strptime(folder.name[:17], "%Y-%m-%d_%H%M%S").astimezone()
    except ValueError:
        return datetime.fromtimestamp(folder.stat().st_mtime).astimezone()


def _in_autopilot_review() -> set[str]:
    """Run folders an Autopilot batch still needs (waiting for review, approval or a re-render)."""
    from synergia import autopilot as ap
    out = set()
    for f in ap._dir().glob("*.json"):
        try:
            b = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if b.get("closed"):
            continue
        out |= {i["folder"] for i in b.get("items", []) if i.get("folder") and i.get("status") in ap.OPEN_STATES}
    return out


def unposted(days: int, now: datetime | None = None) -> list[Candidate]:
    """Runs Synergia never posted (test renders, or videos posted by hand), made more than `days`
    days ago, and not waiting in the queue or in an Autopilot review."""
    now = now or datetime.now().astimezone()
    cutoff = now - timedelta(days=days)
    review = _in_autopilot_review()
    out = []
    for d in run_folders():
        ledger = read_ledger(d)
        if any(isinstance(ledger.get(p), dict) for p in PLATFORMS) or _pending(d):
            continue
        if d.relative_to(CFG.output.dir).as_posix() in review:
            continue
        made = _made_at(d)
        if made <= cutoff:
            out.append(Candidate(d, size_of([d]), made))
    return out


def clean(c: Candidate) -> int:
    """Delete a candidate's run folder and forget its finished queue entries. Returns the bytes freed."""
    from synergia.publish import queue
    freed = remove([c.folder])
    if not c.folder.exists():
        queue.forget(c.folder)
    return freed


# ---------------------------------------------------------------- podcast downloads
def downloads_dir() -> Path:
    return CFG.output.shared_cache / "downloads"


def _used_file() -> Path:
    return downloads_dir() / "last_used.json"


def mark_used(path: Path) -> None:
    """Note that a download was just used (its file dates can't be touched: the transcript cache
    keys on them, and Windows' "last opened" date changes whenever anything reads the file)."""
    f = _used_file()
    try:
        data = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        data = {}
    data[path.name] = datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        f.write_text(json.dumps(data, indent=1), encoding="utf-8")
    except OSError:
        pass


def old_downloads(days: int, now: datetime | None = None) -> list[Path]:
    """Podcast downloads (shared by every profile) not downloaded or used for `days` days."""
    now = now or datetime.now().astimezone()
    cutoff = now - timedelta(days=days)
    d = downloads_dir()
    if not d.is_dir():
        return []
    try:
        used = json.loads(_used_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        used = {}
    out = []
    for p in d.iterdir():
        if p == _used_file():
            continue
        try:
            last = datetime.fromtimestamp(p.stat().st_mtime).astimezone()
            if p.name in used:
                last = max(last, datetime.fromisoformat(used[p.name]).astimezone())
        except (OSError, ValueError):
            continue
        if last < cutoff:
            out.append(p)
    return out


def remove(paths: list[Path]) -> int:
    freed = 0
    for p in paths:
        size = size_of([p])
        try:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
            freed += size
        except OSError:
            pass
    return freed


def human(n: int) -> str:
    if n >= 1024 ** 3:
        return f"{n / 1024 ** 3:.1f} GB"
    if n >= 1024 ** 2:
        return f"{n / 1024 ** 2:.0f} MB"
    return f"{max(1, n // 1024)} KB" if n else "0 KB"
