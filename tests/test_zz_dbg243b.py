"""TEMPORARY green-243 check: the 5 failing RED tests with the two test faults repaired
(a wait_for on the read; a write action in place of promote). Deleted in the next commit."""
from tests.test_hub_http import *  # noqa
from tests.test_hub_http import _ok, _err, _flat


def test_b_get_after_add(hub_main):
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory_add", {"name": "b1", "content": "zz-b1", "mtype": "feedback"}, session=S))
    def got():
        p = run_rmx(["memory", "get", "b1", "--scope", "global"], root=hub_main.home)
        return p.returncode == 0 and "zz-b1" in _flat(p.stdout)
    wait_for(got, what="b1 readable")


def test_b_recall_after_action_add(hub_main):
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory", {"action": "add", "name": "b2", "content": "x", "mtype": "feedback"}, session=S))
    def got():
        rec = _ok(c.verb("rmx_memory_recall", {"scope": "global", "recent": True, "k": 50}, session=S))
        return "b2" in [m.get("name") for m in rec["memories"]]
    wait_for(got, what="b2 recalled")
    def got2():
        rec = _ok(c.verb("rmx_memory_recall", {"recent": True, "k": 50}, session=S))
        return "b2" in [m.get("name") for m in rec["memories"]]
    wait_for(got2, what="b2 recalled with no scope")


FORGET = {"action": "forget", "scope": "global", "name": "zz-red243-no-such-memory"}


def test_b_forget_held_deadline(held_hub):
    c = hub_client(held_hub.home)
    held_hub.held.hold()
    try:
        err = _err(c.verb("rmx_memory", FORGET, session=S, deadline_s=2), 503, "NotConfirmed")
    finally:
        held_hub.held.release()
    assert "not confirmed" in err["message"].lower(), err


def test_b_forget_held_default(held_hub):
    c = hub_client(held_hub.home)
    held_hub.held.hold()
    try:
        t0 = time.monotonic()
        err = _err(c.verb("rmx_memory", FORGET, session=S), 503, "NotConfirmed")
        elapsed = time.monotonic() - t0
    finally:
        held_hub.held.release()
    assert "not confirmed" in err["message"].lower() and "25s" in err["message"], err
    assert elapsed >= 23, elapsed
