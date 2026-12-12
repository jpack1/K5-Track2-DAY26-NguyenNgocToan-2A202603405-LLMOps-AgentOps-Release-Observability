"""Test tự viết cho StickyRouter (Bonus B1)."""

from lab.canary import StickyRouter

SESSIONS = [f"T{i:03d}" for i in range(200)]


def test_ramp_up_never_moves_an_open_session():
    # Router bốc thăm lại mỗi lượt sẽ fail ở đây: session stable có bucket 5..49 sẽ nhảy sang canary khi tăng tỉ lệ.
    r = StickyRouter()
    r.set_percent(5)
    first = {s: r.assign(s) for s in SESSIONS}
    for pct in (25, 50):
        r.set_percent(pct)
        assert {s: r.assign(s) for s in SESSIONS} == first
    assert set(first.values()) == {"canary", "stable"}


def test_ramp_down_never_moves_an_open_canary_session():
    r = StickyRouter()
    r.set_percent(50)
    canary = [s for s in SESSIONS if r.assign(s) == "canary"]
    r.set_percent(0)
    assert canary and all(r.assign(s) == "canary" for s in canary)


def test_new_sessions_follow_current_percent():
    r = StickyRouter()
    r.set_percent(25)
    got = [r.assign(s) for s in SESSIONS]
    expected = ["canary" if r.bucket(s) < 25 else "stable" for s in SESSIONS]
    assert got == expected


def test_abort_drains_canary_and_sends_new_sessions_to_stable():
    r = StickyRouter()
    r.set_percent(50)
    open_ = SESSIONS[:100]
    canary = sorted(s for s in open_ if r.assign(s) == "canary")
    drained = r.abort()
    assert drained == canary and r.canary_percent == 0
    assert all(r.assign(s) == "stable" for s in SESSIONS[100:])  # session mới
    assert all(r.assign(s) == "canary" for s in canary)            # session cũ giữ cohort tới khi đóng
    r.set_percent(50)                                               # đã abort: không mở lại canary cho session mới
    assert r.assign("new-after-abort") == "stable"


def test_end_session_frees_assignment():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("x") == "canary"
    r.end_session("x")
    r.set_percent(0)
    assert r.assign("x") == "stable"
