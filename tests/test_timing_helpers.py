"""Task 29.4c R3 (`task-29.4-suite-health#r3-classes`, `#r3-bug228`, `#files-table`): the
helpers in `tests/timing.py` that replace wall-clock bounds.

RED at `c4b44d0`: `tests/timing.py` does not exist.

Contract pinned for GREEN:
- `HANG_GUARD_S`: one number, >= 60 s (plan-29 D14: far above any real duration; its only job
  is to turn a hang into a stack trace);
- `wait_for(predicate, *, timeout=HANG_GUARD_S, interval=..., what="...")`: polls until the
  predicate is truthy and returns that value; at the deadline it raises `AssertionError` whose
  message names `what` and the elapsed seconds (class A: the time goes in the message only);
- `with_budget(command, seconds)`: the generated command with its one `--timeout <n>` value
  replaced by `seconds`; raises unless it replaced exactly one token (29.4 #r3-bug228).
"""
from __future__ import annotations

import re

import pytest
import os
from pathlib import Path
from refmatrix import daemon as dm
from tests import task21_1_support as h


def _t():
    from tests import timing
    return timing


def test_hang_guard_is_one_number_of_at_least_60_seconds():
    t = _t()
    assert isinstance(t.HANG_GUARD_S, (int, float)) and not isinstance(t.HANG_GUARD_S, bool)
    assert t.HANG_GUARD_S >= 60, t.HANG_GUARD_S


def test_wait_for_returns_the_predicates_value_as_soon_as_it_holds():
    calls = {"n": 0}

    def ready():
        calls["n"] += 1
        return "row" if calls["n"] == 3 else None

    assert _t().wait_for(ready, interval=0.01, what="the row") == "row"
    assert calls["n"] == 3, calls


def test_wait_for_raises_at_its_deadline_naming_what_and_the_elapsed_time():
    with pytest.raises(AssertionError) as ei:
        _t().wait_for(lambda: False, timeout=0.2, interval=0.02, what="the pid to exit")
    msg = str(ei.value)
    assert "the pid to exit" in msg, msg
    m = re.search(r"(\d+(?:\.\d+)?)\s*s", msg)
    assert m and float(m.group(1)) >= 0.2, msg


def _tokens(cmd: str) -> list:
    return cmd.split()


def test_with_budget_replaces_the_one_timeout_value():
    cmd = "export X=1; rmx memory recall --stdin-json --k 12 --pack --timeout 5"
    out = _t().with_budget(cmd, 60.0)
    a, b = _tokens(cmd), _tokens(out)
    assert len(a) == len(b), (cmd, out)
    diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    assert diff == [len(a) - 1], (cmd, out)
    assert float(b[-1]) == 60.0, out


def test_with_budget_raises_when_there_is_no_budget_token():
    with pytest.raises((ValueError, AssertionError)):
        _t().with_budget("rmx memory recall --stdin-json --pack", 60.0)


def test_with_budget_raises_when_there_are_two_budget_tokens():
    with pytest.raises((ValueError, AssertionError)):
        _t().with_budget("rmx a --timeout 5 && rmx b --timeout 5", 60.0)


# ---- folded from test_t03_outcome_mechanisms.py: Task T0.3 + 29.4c: the no-daemon mechanism tests that bug-231's and bug-228's replacements 

def test_bug231_graceful_stop_returns_when_the_pid_is_gone_not_at_the_deadline(
        tmp_path, monkeypatch):
    """No daemon answers here. The pid file names a test-owned child (`sleep`), so the REAL
    `ping` finds no socket and `graceful_stop` sends SIGTERM to that child; only `is_alive` is
    replaced (29.4 #r3-bug231; ch-bsd t03 r1 M2: ping and call are not patched), by a counter
    that turns false on its k-th call. The call must return True after exactly k polls under a
    grace it never comes near (HANG_GUARD_S); a stop that waited out its grace would poll ~20
    times a second until the deadline."""
    import subprocess
    import sys

    from tests.timing import HANG_GUARD_S

    root = tmp_path / ".refmatrix"
    root.mkdir()
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
    dm.pid_path(root).write_text(str(child.pid))
    k = 4
    polls = {"n": 0}
    real_is_alive = dm.is_alive

    def is_alive(pid):
        if pid != child.pid:
            return real_is_alive(pid)
        polls["n"] += 1
        return polls["n"] < k

    monkeypatch.setattr(dm, "is_alive", is_alive)
    report: dict = {}
    try:
        ok = dm.graceful_stop(root, grace=HANG_GUARD_S, report=report)
        assert ok is True, report
        assert report.get("signal") == "SIGTERM" and report.get("pid") == child.pid, report
        assert polls["n"] == k, polls
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()


@pytest.fixture
def root():
    return Path(os.environ["REFMATRIX_ROOT"])


def test_bug228_the_generated_recall_command_carries_its_budget_and_with_budget_swaps_only_it(
        root):
    """The split's no-daemon half: the generated UserPromptSubmit recall command carries the
    prompt recall's budget (`hooks.PROMPT_RECALL_TIMEOUT_S`, read, not a literal: the 5 s pin
    broke when L554 raised it to 10, bug-656), and `with_budget(cmd, HANG_GUARD_S)` changes that
    one token and nothing else (the live half runs the swapped command)."""
    from refmatrix.hooks import PROMPT_RECALL_TIMEOUT_S
    from tests.timing import HANG_GUARD_S, with_budget

    cmd = h.generated_cmd(root, "UserPromptSubmit", "memory recall --stdin-json")
    toks = cmd.split()
    idx = [i for i, t in enumerate(toks) if t == "--timeout"]
    assert len(idx) == 1 and float(toks[idx[0] + 1]) == float(PROMPT_RECALL_TIMEOUT_S), cmd
    assert float(PROMPT_RECALL_TIMEOUT_S) != float(HANG_GUARD_S), (
        "the swap is unobservable when the budget already equals HANG_GUARD_S")
    out = with_budget(cmd, HANG_GUARD_S).split()
    assert len(out) == len(toks), (cmd, out)
    diff = [i for i, (a, b) in enumerate(zip(toks, out)) if a != b]
    assert diff == [idx[0] + 1] and float(out[idx[0] + 1]) == float(HANG_GUARD_S), (cmd, out)
