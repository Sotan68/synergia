"""Clean up: which runs may lose their video, what stays behind, old podcast downloads. No network."""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from synergia.config import CFG  # noqa: E402
from synergia.publish import cleanup, queue, record  # noqa: E402
from synergia.publish import instagram  # noqa: E402

NOW = datetime(2026, 12, 7, 12, 0).astimezone()


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(CFG.output, "dir", tmp_path / "output")
    monkeypatch.setattr(CFG.output, "cache_dir", tmp_path / "cache")
    monkeypatch.setattr(CFG.output, "shared_cache", tmp_path / "shared")
    monkeypatch.setattr(CFG.instagram, "token_file", tmp_path / "secrets" / "instagram_token.json")
    (tmp_path / "output").mkdir()
    return tmp_path


def make_run(root: Path, name: str) -> Path:
    d = root / "output" / "A - Psychology Explainer" / name
    d.mkdir(parents=True)
    (d / "explainer.mp4").write_bytes(b"v" * 5000)
    Image.new("RGB", (108, 192), "white").save(d / "01_hook.png")
    (d / "caption.txt").write_text("TITLE:\nx\n", encoding="utf-8")
    (d / "script.json").write_text("{}", encoding="utf-8")
    return d


def posted(folder: Path, platform: str, when: datetime) -> None:
    record(folder, platform, {"id": "1", "url": f"https://{platform}.com/x",
                              "publish_at": when.isoformat(timespec="minutes")})


def names(cands) -> list[str]:
    return sorted(c.folder.name for c in cands)


def test_only_runs_live_long_enough_everywhere(sandbox):
    old = make_run(sandbox, "2026-11-01_000000_old")
    posted(old, "youtube", NOW - timedelta(days=30))
    posted(old, "instagram", NOW - timedelta(days=29))
    recent = make_run(sandbox, "2026-12-05_000000_recent")
    posted(recent, "youtube", NOW - timedelta(days=2))
    scheduled = make_run(sandbox, "2026-12-06_000000_scheduled")
    posted(scheduled, "youtube", NOW + timedelta(days=1))      # uploaded, not live yet
    make_run(sandbox, "2026-11-02_000000_never_posted")
    mixed = make_run(sandbox, "2026-11-03_000000_mixed")
    posted(mixed, "youtube", NOW - timedelta(days=30))
    posted(mixed, "instagram", NOW - timedelta(days=1))        # the Reel only just went out

    assert names(cleanup.candidates(14, NOW)) == [old.name]
    assert names(cleanup.candidates(0, NOW)) == sorted([old.name, recent.name, mixed.name])


def test_queued_or_waiting_for_reel_is_kept(sandbox):
    a = make_run(sandbox, "2026-11-01_000000_a")
    posted(a, "youtube", NOW - timedelta(days=30))
    rel = a.relative_to(CFG.output.dir).as_posix()
    queue.save([{"folder": rel, "publish_at": (NOW - timedelta(days=30)).isoformat(timespec="minutes"),
                 "status": queue.UPLOADED, "added_at": "x", "attempts": 0}])
    assert names(cleanup.candidates(14, NOW)) == [a.name]      # Instagram not connected: no Reel to wait for
    instagram._save_token({"access_token": "IGx", "user_id": "1", "username": "me",
                           "connected_at": (NOW - timedelta(days=60)).isoformat()})
    assert cleanup.candidates(14, NOW) == []                   # its Reel is still to be posted


def test_clean_deletes_the_folder_and_its_queue_entry(sandbox):
    d = make_run(sandbox, "2026-11-01_000000_old")
    keep = make_run(sandbox, "2026-12-06_000000_new")
    posted(d, "youtube", NOW - timedelta(days=30))
    rel = d.relative_to(CFG.output.dir).as_posix()
    queue.save([{"folder": rel, "publish_at": (NOW - timedelta(days=30)).isoformat(timespec="minutes"),
                 "status": queue.UPLOADED, "added_at": "x", "attempts": 0}])
    [c] = cleanup.candidates(14, NOW)
    assert c.size > 5000
    assert cleanup.clean(c) == c.size
    assert not d.exists() and keep.exists()
    assert queue.load() == []


def test_old_downloads(sandbox):
    dl = cleanup.downloads_dir()
    dl.mkdir(parents=True)
    old, new = dl / "old.mp4", dl / "new.mp4"
    old.write_bytes(b"x" * 100)
    new.write_bytes(b"x" * 100)
    t = (NOW - timedelta(days=20)).timestamp()
    os.utime(old, (t, t))
    assert cleanup.old_downloads(14, NOW) == [old]
    cleanup.mark_used(old)                                     # clipped again today: keep it
    assert cleanup.old_downloads(14, datetime.now().astimezone()) == []
    cleanup._used_file().unlink()
    assert cleanup.remove([old]) == 100 and not old.exists() and new.exists()


def test_human():
    assert cleanup.human(0) == "0 KB"
    assert cleanup.human(5 * 1024 ** 2) == "5 MB"
    assert cleanup.human(int(1.4 * 1024 ** 3)) == "1.4 GB"


def test_unposted_runs_skip_queue_and_autopilot_review(sandbox):
    from synergia import autopilot as ap
    old = make_run(sandbox, "2026-11-01_000000_test_render")
    new = make_run(sandbox, "2026-12-06_000000_new_render")
    review = make_run(sandbox, "2026-11-02_000000_in_review")
    queued = make_run(sandbox, "2026-11-03_000000_queued")
    live = make_run(sandbox, "2026-11-04_000000_live")
    posted(live, "youtube", NOW - timedelta(days=30))
    rel = lambda d: d.relative_to(CFG.output.dir).as_posix()          # noqa: E731
    queue.save([{"folder": rel(queued), "publish_at": (NOW + timedelta(days=1)).isoformat(timespec="minutes"),
                 "status": queue.QUEUED, "added_at": "x", "attempts": 0}])
    (ap._dir() / "b1.json").write_text(
        '{"id": "b1", "items": [{"id": 1, "status": "review", "folder": "%s"}]}' % rel(review),
        encoding="utf-8")
    assert names(cleanup.unposted(14, NOW)) == [old.name]
    assert names(cleanup.unposted(0, NOW)) == sorted([old.name, new.name])
