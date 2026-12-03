"""Instagram Reels: caption, the due-Reel picker, token refresh, tunnel URL parsing and the scheduled
task's run times. No network. Run: .venv\\Scripts\\python -m pytest tests"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from synergia.config import CFG  # noqa: E402
from synergia.publish import Post, queue, read_ledger, record  # noqa: E402
from synergia.publish import instagram, task, tunnel  # noqa: E402
from synergia.publish import schedule as sch  # noqa: E402


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(CFG.output, "dir", tmp_path / "output")
    monkeypatch.setattr(CFG.output, "cache_dir", tmp_path / "cache")
    monkeypatch.setattr(CFG.instagram, "token_file", tmp_path / "secrets" / "instagram_token.json")
    monkeypatch.setattr(sch, "youtube_scheduled", lambda refresh=False: None)
    (tmp_path / "output").mkdir()
    return tmp_path


def make_run(root: Path, name: str) -> Path:
    d = root / "output" / "D - Brain Test" / name
    d.mkdir(parents=True)
    (d / "brain_test.mp4").write_bytes(b"")
    (d / "caption.txt").write_text(f"TITLE:\n{name}\n", encoding="utf-8")
    return d


def entry(folder: Path, at: datetime, **extra) -> dict:
    rel = folder.relative_to(CFG.output.dir).as_posix()
    return {"folder": rel, "publish_at": at.isoformat(timespec="minutes"), "status": queue.QUEUED,
            "added_at": f"{rel}-added", "attempts": 0, **extra}


# ---------------------------------------------------------------- caption

def test_caption_keeps_five_hashtags_and_credit():
    post = Post(Path("."), Path("x.mp4"), "Why losing hurts",
                "Be honest #mind.\n\n🎙️ Credit: Someone\n\n#a #b #c #d #e #f #g #mind")
    cap = instagram.build_caption(post)
    assert cap.startswith("Why losing hurts\n\nBe honest #mind.")
    assert "🎙️ Credit: Someone" in cap
    assert sorted(instagram.re.findall(r"#(\w+)", cap)) == ["a", "b", "c", "d", "mind", "mind"]
    assert "#e" not in cap and "#g" not in cap and not cap.endswith(" ")


def test_caption_length_limit():
    post = Post(Path("."), Path("x.mp4"), "T", "word " * 1000)
    cap = instagram.build_caption(post)
    assert len(cap) <= instagram.CAPTION_MAX and cap.endswith("…")


def test_reel_warnings():
    ok = {"width": 1080, "height": 1920, "duration": 30.0}
    assert instagram.reel_warnings(ok, 50_000_000) == []
    assert len(instagram.reel_warnings({**ok, "duration": 2.0}, 10)) == 1
    assert len(instagram.reel_warnings({"width": 1920, "height": 1080, "duration": 30.0}, 400_000_000)) == 2


# ---------------------------------------------------------------- token

def test_needs_refresh():
    now = datetime(2026, 12, 3, 12, 0).astimezone()
    fresh = {"connected_at": (now - timedelta(days=1)).isoformat()}
    old = {"connected_at": (now - timedelta(days=30)).isoformat(),
           "refreshed_at": (now - timedelta(days=4)).isoformat()}
    assert not instagram.needs_refresh(fresh, now)
    assert instagram.needs_refresh(old, now)
    assert instagram.needs_refresh({}, now)


def test_token_file_roundtrip(sandbox):
    assert not instagram.is_configured() and instagram.connected_at() is None
    instagram._save_token({"access_token": "t", "user_id": "1", "username": "me",
                           "connected_at": "2026-12-01T10:00:00+02:00"})
    assert instagram.is_configured() and instagram.username() == "me"
    assert instagram.connected_at() == datetime.fromisoformat("2026-12-01T10:00:00+02:00")
    instagram.disconnect()
    assert not instagram.is_configured()


# ---------------------------------------------------------------- due Reels

def test_due_window_and_connect_cutoff(sandbox):
    now = datetime(2026, 12, 3, 11, 50).astimezone()
    lead = timedelta(minutes=10)
    a, b, c, d = (make_run(sandbox, f"2026-12-0{i}_000000_r{i}") for i in range(1, 5))
    items = [entry(a, now + timedelta(minutes=10)),          # this slot: due (prepared ahead)
             entry(b, now + timedelta(hours=4)),             # later today: not yet
             entry(c, now - timedelta(days=2)),              # before Instagram was connected
             entry(d, now - timedelta(hours=1), ig_status=queue.IG_POSTED)]
    due = queue.ig_due(items, now, lead, since=now - timedelta(days=1))
    assert [i["folder"] for i in due] == [items[0]["folder"]]
    assert len(queue.ig_due(items, now, lead, since=None)) == 2    # nothing cut off


def test_post_due_posts_marks_and_retries(sandbox):
    now = datetime(2026, 12, 3, 11, 50).astimezone()
    ok, bad, done = (make_run(sandbox, f"2026-12-0{i}_000000_r{i}") for i in range(1, 4))
    record(done, "instagram", {"id": "x", "url": "https://instagram.com/p/x"})   # posted by hand
    queue.save([entry(ok, now + timedelta(minutes=10)), entry(bad, now - timedelta(minutes=5)),
                entry(done, now - timedelta(minutes=30))])
    calls = []

    def poster(post, when, on_status):
        calls.append((post.folder.name, when))
        if post.folder == bad:
            raise RuntimeError("Instagram couldn't process the video")
        record(post.folder, "instagram", {"id": "1", "url": "https://instagram.com/reel/1"})
        return {"id": "1", "url": "https://instagram.com/reel/1"}

    for _ in range(queue.MAX_ATTEMPTS):
        s = queue.post_due_instagram(ref=now, poster=poster, since=now - timedelta(days=1))
    by = {i["folder"].split("/")[-1]: i for i in queue.load()}
    assert by[ok.name]["ig_status"] == queue.IG_POSTED and read_ledger(ok)["instagram"]
    assert by[done.name]["ig_status"] == queue.IG_POSTED          # found in the ledger, not re-posted
    assert by[bad.name]["ig_status"] == queue.IG_FAILED and by[bad.name]["ig_attempts"] == queue.MAX_ATTEMPTS
    assert [c[0] for c in calls].count(ok.name) == 1 and done.name not in [c[0] for c in calls]
    assert calls[0][0] == bad.name                                # oldest go-live first
    assert json.loads(queue.ig_status_path().read_text(encoding="utf-8")) == s
    assert by[ok.name]["status"] == queue.QUEUED                  # YouTube state untouched


def test_post_due_stops_on_expired_token(sandbox):
    now = datetime(2026, 12, 3, 11, 50).astimezone()
    a, b = (make_run(sandbox, f"2026-12-0{i}_000000_r{i}") for i in range(1, 3))
    queue.save([entry(a, now), entry(b, now + timedelta(minutes=5))])

    def poster(post, when, on_status):
        raise instagram.NeedsSignIn("expired")

    s = queue.post_due_instagram(ref=now, poster=poster, since=now - timedelta(days=1))
    assert s["needs_sign_in"] and not s["posted"]
    assert all("ig_attempts" not in i for i in queue.load())      # an expired token isn't the video's fault


def test_lock_blocks_a_second_run(sandbox):
    now = datetime(2026, 12, 3, 11, 50).astimezone()
    with queue._Lock() as got:
        assert got
        s = queue.post_due_instagram(ref=now, poster=lambda *a: pytest.fail("posted"), since=now)
        assert "another" in s["stopped"]
    with queue._Lock() as got:
        assert got


# ---------------------------------------------------------------- tunnel + task

def test_parse_tunnel_url():
    line = "2026-12-03T10:00:00Z INF |  https://quiet-river-1234.trycloudflare.com                |"
    assert tunnel.parse_tunnel_url(line) == "https://quiet-river-1234.trycloudflare.com"
    assert tunnel.parse_tunnel_url("INF Requesting new quick Tunnel on trycloudflare.com...") is None


def test_wanted_triggers():
    profiles = [(["12:00", "16:00"], True), (["00:05", "18:00"], False), (["00:05"], True)]
    assert task.wanted_triggers("10:15", profiles, 10) == ["10:15", "11:50", "15:50", "23:55"]
    assert task.wanted_triggers("10:15", [(["12:00"], False)], 10) == ["10:15"]


def test_token_kinds_pick_the_api_host(sandbox, monkeypatch):
    assert instagram.host_for("IGAAabc") == instagram.GRAPH
    assert instagram.host_for("EAAGabc") == instagram.GRAPH_FB
    # a Unified-login (system-user) token is never "refreshed", even when old
    instagram._save_token({"access_token": "EAAx", "user_id": "1", "host": instagram.GRAPH_FB,
                           "connected_at": "2020-01-01T00:00:00+00:00"})
    monkeypatch.setattr(instagram, "_call", lambda *a, **k: pytest.fail("refresh called"))
    assert instagram._token()["access_token"] == "EAAx"


def test_upload_page_reels_reserve_slots_and_get_posted(sandbox):
    instagram._save_token({"access_token": "IGx", "user_id": "1", "username": "me",
                           "connected_at": "2026-01-01T00:00:00+00:00"})
    first = sch.next_slot()
    a, b = make_run(sandbox, "2026-12-01_000000_a"), make_run(sandbox, "2026-12-02_000000_b")
    queue.add_reel(a, first)                                     # Instagram only
    assert first in sch.taken() and sch.next_slot() > first      # the slot is now taken
    assert queue.ig_entry(a)["status"] == queue.IG_ONLY
    second = sch.next_slot()
    queue.add_reel(b, second, youtube_url="https://youtube.com/shorts/x")
    assert second in queue.queued_times()                        # kept even if YouTube ignored the time
    queue.add_reel(a, second + timedelta(days=1))                # rescheduling moves it, no duplicate
    assert sum(1 for i in queue.load() if i["folder"].endswith("_a")) == 1

    posted = []

    def poster(post, when, on_status):
        posted.append(post.folder.name)
        record(post.folder, "instagram", {"id": "1", "url": "u"})
        return {"url": "u"}

    queue.post_due_instagram(ref=second, poster=poster)          # b is due, a was moved later
    assert posted == [b.name] and queue.ig_entry(b) is None and queue.ig_entry(a)
    assert all(i["status"] != queue.QUEUED for i in queue.load())   # YouTube's queue never picks these up
