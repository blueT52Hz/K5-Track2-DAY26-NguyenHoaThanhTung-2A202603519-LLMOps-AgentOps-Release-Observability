"""Test tự viết cho B1: cohort của session phải được giữ nguyên."""

from lab.canary import StickyRouter


def test_raising_percent_does_not_move_open_sessions():
    router = StickyRouter()
    router.set_percent(5)
    sessions = [f"ticket-{i}" for i in range(200)]
    first = {s: router.assign(s) for s in sessions}
    for percent in (25, 50, 100):
        router.set_percent(percent)
        assert {s: router.assign(s) for s in sessions} == first
    # Session mới thì theo tỉ lệ hiện tại.
    assert router.assign("ticket-new") == "canary"


def test_abort_sends_new_sessions_to_stable_and_drains_canary():
    router = StickyRouter()
    router.set_percent(50)
    sessions = [f"ticket-{i}" for i in range(100)]
    canary = sorted(s for s in sessions if router.assign(s) == "canary")
    assert canary

    assert router.abort() == canary
    assert router.canary_percent == 0
    # Session canary đang mở không bị đổi bundle giữa chừng.
    assert all(router.assign(s) == "canary" for s in canary)
    assert all(router.assign(f"after-{i}") == "stable" for i in range(100))


def test_closed_session_is_assigned_again():
    router = StickyRouter()
    router.set_percent(100)
    assert router.assign("t1") == "canary"
    router.set_percent(0)
    assert router.assign("t1") == "canary"
    router.end_session("t1")
    assert router.assign("t1") == "stable"
