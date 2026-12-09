"""CF1 (0904-CF1, POP row 1p; L429, L458): a report on the prompt hook path reaches a surface
someone reads. RED's tests R1-R3 (spec `workflow/plans/task-cf1-hook-report-surface.md` `#red`;
R4 is in `tests/test_hook_wiring.py`, R5 beside it, R6 in `tests/test_memory_index.py`).

Every case runs the GENERATED UserPromptSubmit command (`hooks._claude_hook_block`, its
`2>/dev/null || true` redirect included, as Claude Code runs it: `/bin/bash -c`, the envelope on
stdin) in a REAL state of a sandbox store, then the GENERATED SessionStart report entry
(`rmx rules fire --event SessionStart`) and `rmx telemetry --context`. A corrupt focus graph is
a file of the wrong shape, an unreadable switch marker is a `chmod 0` directory, an unwritable
capture directory is `chmod 0555`; nothing in `src/` is patched.

Why the surface is what these assert (spec #why): at exit 0 Claude Code keeps a hook's stderr
out of the model's context, and the scan command discards it anyway, so a line the command
prints is read by nobody. The reporter records it to `<store>/hook_failures.jsonl` as a
`report` row, and the SessionStart report says it once.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import uuid
from pathlib import Path

import pytest

from tests import instruction_units_support as iu
from tests import task21_1_support as h

_ROOT_UID = hasattr(os, "geteuid") and os.geteuid() == 0

# One line of the SessionStart report for the `report` kind (spec D3):
# `rmx hook reports: N report(s) since <ts> (last: <command>: <line>), newest <ts>`.
REPORT_LINE_RE = re.compile(r"^rmx hook reports: (\d+) reports?(?:\(s\))? since .*$", re.M)


@pytest.fixture(autouse=True)
def _live_logs_untouched(monkeypatch):
    for k in h.CLAUDE_ENV:
        monkeypatch.delenv(k, raising=False)
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


# ---- the calls --------------------------------------------------------------------------------

def _sid(tag: str) -> str:
    s = f"cf1{tag}{uuid.uuid4().hex[:8]}"
    h.mark_token(s)
    return s


def _prompt_env(proj: Path, session: str, prompt: str) -> dict:
    return {"session_id": session, "prompt": prompt, "hook_event_name": "UserPromptSubmit",
            "cwd": str(proj), "transcript_path": ""}


def _prompt_hook(root: Path, which: str, session: str, prompt: str, *, keep_stderr=False,
                 **extra):
    """The generated UserPromptSubmit command (`scan` or `recall`), run as the hook runs it.
    `keep_stderr` takes the scan command's redirect off: the CONTROL that shows the state really
    prints its line (the recall command keeps its stderr as generated)."""
    needle = {"scan": "scan-prompt", "recall": "memory recall --stdin-json"}[which]
    cmd = h.generated_cmd(root, "UserPromptSubmit", needle)
    if which == "scan":
        # task 24.6 R8: the scan command no longer masks stderr (`_counted`, kind `hook`), so
        # `keep_stderr` changes nothing: the line reaches the hook's stderr either way
        assert " 2>/dev/null" not in cmd, f"fixture: the scan command masks stderr again: {cmd}"
    extra.setdefault("RMX_RERANK", "0")
    return h.run_hook_bytes(cmd, root=root, envelope=_prompt_env(root.parent, session, prompt),
                            timeout=180, **extra)


def _session_start(root: Path, tag: str) -> str:
    """stdout of the generated SessionStart report entry (the one `session_report` fires)."""
    cmd = h.generated_cmd(root, "SessionStart", "rules fire --event SessionStart")
    r = iu.run_entry(cmd, root, iu.session_start_env(root.parent, _sid(tag), "startup"))
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-1500:]
    return r.stdout.decode("utf-8", "replace")


def _report_rows(root: Path) -> "list[dict]":
    return [r for r in iu.failure_rows(root) if r.get("kind") == "report"]


# ---- R1 ---------------------------------------------------------------------------------------
#
# A report the command prints at HEAD reaches no one: scan-prompt's stderr goes to /dev/null, and
# the recall command's exit-0 warning stays out of the model's context. Each case is a real
# state whose line the command prints at HEAD (probed with the redirect removed).

@contextlib.contextmanager
def _corrupt_focus_graph(root: Path, session: str):
    """`stm.py` `_say_corrupt`: valid JSON of the wrong shape (bug-268's `[]`). An unparseable
    file is read as empty without a word, so it is not the state."""
    g = root / "stm" / f"{session}.focus.json"
    g.parent.mkdir(parents=True, exist_ok=True)
    g.write_text("[]", encoding="utf-8")
    yield {}


@contextlib.contextmanager
def _unreadable_switch_marker(root: Path, session: str):
    """`switches.say_hook_report` (bsd-0904 B2): the store's `switches/` directory is `chmod 0`,
    so the marker walk falls through it and says so."""
    d = root / "switches"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0)
    try:
        yield {}
    finally:
        os.chmod(d, 0o755)


@contextlib.contextmanager
def _unwritable_capture_dir(root: Path, session: str):
    """`telemetry._capture_say`: `injection-capture/` exists and cannot be written, so the
    capture's `.gitignore` cannot be created (a store with no capture file yet)."""
    d = iu.unwritable(root / "injection-capture")
    try:
        yield {}
    finally:
        iu.restore(d)


@contextlib.contextmanager
def _bad_budget_knob(root: Path, session: str):
    """`cli/scan_cmds.py`: a `VerbError` becomes a `ClickException`, exit 1 (the command's
    `|| true` makes the hook's exit 0)."""
    yield {"RMX_HOOK_BUDGET_BYTES": "abc"}


@contextlib.contextmanager
def _no_state(root: Path, session: str):
    yield {}


# id -> (command, the state, the row's `hook`, a fragment of the line, the row's `exit`)
_R1_CASES = {
    "scan: corrupt focus graph":
        ("scan", _corrupt_focus_graph, "scan-prompt", "focus graph", 0),
    "scan: unreadable store switch marker":
        ("scan", _unreadable_switch_marker, "scan-prompt", "marker UNREADABLE", 0),
    "scan: unwritable injection-capture":
        ("scan", _unwritable_capture_dir, "scan-prompt", "injection capture", 0),
    "scan: non-integer RMX_HOOK_BUDGET_BYTES":
        ("scan", _bad_budget_knob, "scan-prompt", "RMX_HOOK_BUDGET_BYTES", 1),
    # No daemon runs on this store: `memory_cmds._degrade_or_raise` prints
    # `# rmx: warning: recall skipped: …` and exits 0 (the unmasked command's exit-0 warning).
    "recall: daemon down, recall skipped":
        ("recall", _no_state, "memory recall", "recall skipped", 0),
}


@pytest.mark.skipif(_ROOT_UID, reason="root ignores chmod")
@pytest.mark.parametrize("case", list(_R1_CASES))
def test_a_prompt_hook_report_reaches_session_start(case):
    """R1 (spec #red). The generated command in the state that makes it print a report: stdout
    and exit are what they are at HEAD (nothing delivered, exit 0 through `|| true`); ONE
    `report` row of `<store>/hook_failures.jsonl` carries the command, the event and the line;
    the generated SessionStart entry says it in ONE `rmx hook reports: 1 report` line naming the
    command and the line; `rmx telemetry --context` counts `report 1`; a second SessionStart
    says nothing (said once). Mutants GREEN kills: record only on a non-zero exit; the report
    skipping the `report` kind.
    HEAD: no `report` row in `hook_failures.jsonl`."""
    which, state, hook, fragment, row_exit = _R1_CASES[case]
    root, _proj = iu.sandbox()
    sess = _sid("r1")
    prompt = "how does build_context work in context.py"
    with state(root, sess) as extra:
        r = _prompt_hook(root, which, sess, prompt, **extra)
        # the control: the same state, the scan command's redirect off, prints the line
        c = _prompt_hook(root, which, sess, prompt, keep_stderr=True, **extra)
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0 and r.stdout == b"", (
        f"{case}: the hook's stdout or exit changed: rc={r.returncode} out={r.stdout[:300]!r} "
        f"err={err[-600:]!r}")
    cerr = c.stderr.decode("utf-8", "replace")
    assert fragment in cerr and c.stdout == b"", (
        f"fixture {case}: the state does not print its line: out={c.stdout[:300]!r} "
        f"err={cerr[-800:]!r}")

    rows = _report_rows(root)
    assert len(rows) == 1, (
        f"{case}: want ONE `report` row in hook_failures.jsonl, got {len(rows)}; the file: "
        f"{iu.failure_rows(root)}")
    row = rows[0]
    assert row.get("hook") == hook and row.get("event") == "UserPromptSubmit", row
    assert row.get("exit") == row_exit, row
    assert fragment in str(row.get("stderr")), f"{case}: the row does not carry the line: {row}"

    first = _session_start(root, "r1a")
    said = REPORT_LINE_RE.findall(first)
    lines = [ln for ln in first.splitlines() if ln.startswith("rmx hook reports:")]
    assert len(lines) == 1 and said == ["1"], (
        f"{case}: want ONE `rmx hook reports: 1 report` line at SessionStart, got {lines}; "
        f"the whole output: {first[-1200:]!r}")
    assert hook in lines[0] and fragment in lines[0], (
        f"{case}: the line names neither the command nor the report: {lines[0]!r}")
    assert len(lines[0]) <= 400, f"{case}: the report line is {len(lines[0])} B: {lines[0]!r}"

    t = iu.telemetry_context(root, json_format=False)
    assert t.returncode == 0, t.stderr[-800:]
    hf = [ln for ln in t.stdout.splitlines() if "hook_failures:" in ln]
    assert len(hf) == 1 and re.search(r"\breport 1\b", hf[0]), (
        f"{case}: `rmx telemetry --context` does not count the report: {hf}")

    second = _session_start(root, "r1b")
    assert "rmx hook reports:" not in second, (
        f"{case}: the report was said again at the next SessionStart: {second[-800:]!r}")


# ---- R2 ---------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def served_store():
    """A healthy store (L462): GMD memories through the real bridge, embedded, served by a real
    sandbox daemon, its GLOBAL store served too (a recall on `--scope both` with no global daemon
    says `global rows omitted`), and no bug-325 cycle pair (a scan that meets one says
    `supersedes cycle`). Both lines are real reports, so a store that has them is not quiet."""
    cycle = ("b325_cycle_a", "b325_cycle_b")
    root, d = h.build_b325_store(embed=True, without=cycle)
    gd = None
    try:
        gd = h.SandboxDaemon(h.global_root(), RMX_RERANK="0")
        gd.wait_models_warm()
        yield root
    finally:
        if gd is not None:
            gd.stop()
        h.remove_b325_store(root, d)


@pytest.mark.parametrize("which", ["scan", "recall"])
def test_a_healthy_prompt_records_no_report(served_store, which):
    """R2 (spec #red; a guard, green at HEAD). The generated commands on a healthy store deliver
    and print nothing worth recording: no `report` row, no SessionStart line, no `report` in
    the telemetry count. The delivery is asserted, so the silence is not an empty call's."""
    root = served_store
    prompt = h.B325_PROMPTS["plain"]
    sess = _sid("r2")
    before = len(_report_rows(root))
    r = _prompt_hook(root, which, sess, prompt)
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode == 0, (r.returncode, err[-1500:])
    if which == "scan":
        assert b"=== context for" in r.stdout, (
            f"fixture: the healthy scan delivered nothing: {r.stdout[:400]!r} {err[-800:]!r}")
    else:
        assert h.pack_rows(r.stdout), (
            f"fixture: the healthy recall delivered nothing: {r.stdout[:400]!r} {err[-800:]!r}")
    assert len(_report_rows(root)) == before, (
        f"{which}: a healthy call recorded a report: {_report_rows(root)[before:]}")
    assert "rmx hook reports:" not in _session_start(root, "r2")
    t = iu.telemetry_context(root, json_format=False)
    assert t.returncode == 0, t.stderr[-800:]
    assert not re.search(r"\breport [1-9]", t.stdout), t.stdout[-1500:]


# ---- R3 ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("every_s,rows_wanted", [(None, 1), ("0", 3)],
                         ids=["default-hourly", "knob-0"])
def test_a_repeated_report_is_one_row_per_hour(every_s, rows_wanted):
    """R3 (spec #red, D2). Three generated scan calls in one state that prints a line naming a
    NEW 32-hex query id each time (`injection-capture` is a FILE: `cannot create … record for
    query <id> not written`). By default the three are ONE row: the rate limit keys on the
    normalised line (digit runs and hex ids to `#`), within `RMX_HOOK_REPORT_EVERY_S` = 3600 s.
    With the knob at 0 each call is a row. Mutant GREEN kills: dedupe on the raw line.
    HEAD: 0 rows."""
    root, _proj = iu.sandbox()
    (root / "injection-capture").write_text("not a directory\n", encoding="utf-8")
    extra = {} if every_s is None else {"RMX_HOOK_REPORT_EVERY_S": every_s}
    for i in range(3):
        r = _prompt_hook(root, "scan", _sid(f"r3{i}"), "how does build_context work", **extra)
        assert r.returncode == 0 and r.stdout == b"", (r.returncode, r.stdout[:300])
    rows = _report_rows(root)
    assert len(rows) == rows_wanted, (
        f"{every_s!r}: want {rows_wanted} `report` row(s) for 3 identical-but-for-the-id "
        f"calls, got {len(rows)}: {rows}")
    for row in rows:
        assert row.get("hook") == "scan-prompt" and "injection capture" in str(row["stderr"]), row


# ---- task 33.2 R7 (AC-8): the failure report says each row once across a rotation --------------
#
# Spec `workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.2-telemetry-retention.md` D6
# and its shared schema with CF2 (`#d6-cf2`): `said_total` in `.hook_failures.reported.json` is
# the one authority for "new", counted over the class's lifetime (the rollup plus the raw rows),
# all kinds together; the legacy `rows` and per-kind keys stay written over the live file. The
# rows here are written as `hooks._counted` writes them (click's `Error: No such command ...` as
# literal `stderr`); nothing CF2 adds is imported, so the cases collect before and after CF2.

from tests import telemetry_retention_support as T  # noqa: E402

# A line of the report that says rows (`... N <noun> since <ts> ...`), any kind.
_SAID_LINE_RE = re.compile(r"^rmx [^:]+:.*?(-?\d+) [a-z -]*?(?:failures?|times?|reports?|"
                           r"\(s\)).* since .*$", re.M)
_HF = "hook_failures.jsonl"


def _hf_rows(root: Path, stamps, *, kind="dispatcher", first=0, stderr=None) -> int:
    with (root / _HF).open("a", encoding="utf-8") as fh:
        for k, ts in enumerate(stamps):
            row = T.hook_row(ts, first + k, kind=kind,
                             stderr=stderr or f"Error: boom {first + k}")
            fh.write(json.dumps(row) + "\n")
    return first + len(stamps)


def _state(root: Path) -> dict:
    return json.loads((root / ".hook_failures.reported.json").read_text(encoding="utf-8"))


def _write_state(root: Path, state: dict) -> None:
    (root / ".hook_failures.reported.json").write_text(json.dumps(state) + "\n",
                                                       encoding="utf-8")


def _said_counts(out: str) -> "list[int]":
    return [int(m) for m in _SAID_LINE_RE.findall(out)]


def _live_rows(root: Path) -> int:
    p = root / _HF
    return len([ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]) \
        if p.exists() else 0


def _close_and_roll(root: Path, monkeypatch, *, now: float, seg: int) -> "tuple[Path, dict]":
    """A daemon on the sandbox store closes the class's live file at `seg` bytes (the tick: no
    daemon process writes this class) and rolls the segment up."""
    env = T.knobs(monkeypatch, now=now, seg=seg)
    T.start_daemon(root)
    T.wait_retention(root, _HF, **env)
    segp = root / f"{_HF}.000001"
    assert T.poll(lambda: T.rolled_rows(root, _HF, segp.name), 5.0), (
        f"the closed {_HF} segment was not rolled up: {T.segments(root, _HF)}")
    return segp, env


_R7_CASES = ["said-then-archived", "archived-unsaid", "pre-33.2-state", "usage-error-0.93",
             "clamp", "legacy-rows"]


@pytest.fixture
def _r7_store():
    root = Path(os.environ["REFMATRIX_ROOT"])
    yield root
    T.stop_daemon(root)


@pytest.mark.parametrize("case", _R7_CASES)
def test_the_failure_report_says_each_row_once_across_a_rotation(_r7_store, monkeypatch,
                                                                 tmp_path, case):
    """AC-8 (D6, bug-333), through the generated SessionStart entry. `said-then-archived`: rows
    said, their segment closed, rolled, offered and archived, one new row: said once, nothing
    again; `said_total` = the lifetime total. `archived-unsaid`: rows never said whose segment
    was archived are said as a count (`N of them in a segment removed before this report`).
    `pre-33.2-state`: a state with no `said_total` starts from `_said_rows` once, then keeps
    `said_total`. `usage-error-0.93`: a 0.93 state that said 112 usage-error rows under
    `handoff` and `agents`; their segment closed and rolled; two SessionStarts say nothing and
    print no negative count, whatever `_failure_kind` reads them as, and the rollup key carries
    `usage_error: true`. `clamp`: `said_total` above the class total: nothing said, the one
    clamp line, reset. `legacy-rows`: the legacy `rows` equals the live file's rows."""
    root = _r7_store
    seg = 16 * T.KIB
    if case in ("said-then-archived", "archived-unsaid"):
        n = 0
        while (root / _HF).stat().st_size < seg + 2 * T.KIB if (root / _HF).exists() else True:
            n = _hf_rows(root, [T.DAY0 - 2 * T.DAY + 60 * n], first=n)
        if case == "said-then-archived":
            out = T.session_start(root, "s1")
            assert _said_counts(out) == [n], f"the first report did not say the {n} rows: {out!r}"
        segp, env = _close_and_roll(root, monkeypatch, now=T.NOW61, seg=seg)
        assert T.poll(lambda: segp.name in T.offers(root, **env)[0], 5.0), "not offered"
        r = T.rmx(root, "telemetry", "retention", "--archive", str(tmp_path / "a"), **env)
        assert r.returncode == 0 and not segp.exists(), r.stdout + r.stderr
        _hf_rows(root, [T.NOW61 - 60], first=n)
        out = T.session_start(root, "s2")
        if case == "said-then-archived":
            assert _said_counts(out) == [1], f"rows said again across the archive: {out!r}"
        else:
            assert _said_counts(out) == [n + 1], out
            assert f"{n} of them in a segment removed before this report" in out, (
                f"the removed unsaid rows are not said as a count: {out!r}")
        st = _state(root)
        assert st.get("said_total") == n + 1, f"said_total is not the lifetime total: {st}"
        assert st.get("rows") == _live_rows(root), f"the legacy rows is not the live file's: {st}"
        return
    if case == "pre-33.2-state":
        _hf_rows(root, [T.NOW61 - 3600 + k for k in range(5)])
        _write_state(root, {"agents": 0, "capture": 0, "dispatcher": 5, "handoff": 0, "hook": 0,
                            "report": 0, "rows": 5, "unreadable": 0})
        _hf_rows(root, [T.NOW61 - 60, T.NOW61 - 30], first=5)
        out = T.session_start(root, "p1")
        assert _said_counts(out) == [2], out
        assert _state(root).get("said_total") == 7, (
            f"no said_total in the report state after the first 33.2 report: {_state(root)}")
        _hf_rows(root, [T.NOW61 - 10], first=7)
        out = T.session_start(root, "p2")
        assert _said_counts(out) == [1] and _state(root).get("said_total") == 8, out
        return
    if case == "usage-error-0.93":
        _hf_rows(root, [T.DAY0 + k for k in range(70)], kind="handoff",
                 stderr="Error: No such command 'handoff'.")
        _hf_rows(root, [T.DAY0 + 100 + k for k in range(42)], kind="agents", first=70,
                 stderr="Error: No such command 'agent'.")
        _write_state(root, {"agents": 42, "capture": 0, "dispatcher": 0, "handoff": 70, "hook": 0,
                            "report": 0, "rows": 112, "unreadable": 0})
        # 112 rows are 15,780 B: an 8 KiB segment is crossed (the lead's correction)
        segp, _env = _close_and_roll(root, monkeypatch, now=T.DAY0 + T.DAY, seg=8 * T.KIB)
        keys = [r.get("key") for r in T.rollup(root, _HF) if T.seg_name(r) == segp.name
                and "unreadable" not in r]
        assert keys and all(isinstance(k, dict) and k.get("usage_error") is True for k in keys), (
            f"the rollup key does not carry usage_error: true: {keys}")
        for tag in ("u1", "u2"):
            out = T.session_start(root, tag)
            assert not _said_counts(out), f"{tag}: usage-error rows said again: {out!r}"
            assert not re.search(r"(?m)^rmx .*-\d", out), f"{tag}: a negative count: {out!r}"
        return
    if case == "clamp":
        _hf_rows(root, [T.NOW61 - 3600 + k for k in range(3)])
        _write_state(root, {"agents": 0, "capture": 0, "dispatcher": 3, "handoff": 0, "hook": 0,
                            "report": 0, "rows": 3, "said_total": 500, "unreadable": 0})
        out = T.session_start(root, "c1")
        assert ("rmx rules: failure report state said 500 rows, the class holds 3; reset, "
                "nothing said") in out, f"no clamp line: {out!r}"
        assert not _said_counts(out), out
        assert _state(root).get("said_total") == 3, _state(root)
        _hf_rows(root, [T.NOW61 - 10], first=3)
        assert _said_counts(T.session_start(root, "c2")) == [1]
        return
    # legacy-rows
    n = 0
    while (root / _HF).stat().st_size < seg + 2 * T.KIB if (root / _HF).exists() else True:
        n = _hf_rows(root, [T.DAY0 + 60 * n], first=n)
    _close_and_roll(root, monkeypatch, now=T.DAY0 + T.DAY, seg=seg)
    _hf_rows(root, [T.DAY0 + T.DAY - 60, T.DAY0 + T.DAY - 30], first=n)
    out = T.session_start(root, "l1")
    assert _said_counts(out) == [n + 2], out
    st = _state(root)
    assert st.get("rows") == _live_rows(root) == 2, f"the legacy rows is not the live file's: {st}"
    assert st.get("said_total") == n + 2, st


# ---- green-332 (task 33.2 D6; bsd-cf2 S1 and C-S2): a rollback across CF2, then the roll-forward --

def test_a_rollback_across_cf2_and_the_roll_forward_say_nothing_again(_r7_store):
    """bsd-cf2 S1 / C-S2 (ADR 0007 `#amend-15`, task-cf2 D4b: "the code fix is 33.2's GREEN's").
    0.94 said every row and kept `said_total` beside the legacy keys; a rollback to 0.93 rewrote
    the legacy keys under its own split (the usage-error rows under their written kind) and
    carried CF2's `skew` count and `said_total` as found. With no row added since, the
    roll-forward's report says nothing. Before D6 the stored per-kind counts no longer summed to
    `rows`, so `_said_rows` fell back to `dispatcher + capture` and said every row past them
    again (239 rows on a copy of the live log). Through the generated SessionStart entry."""
    root = _r7_store
    n = 0
    for kind in ["dispatcher"] * 5 + ["handoff"] * 4 + ["hook"] * 6 + ["report"] * 3:
        n = _hf_rows(root, [T.NOW61 - 3600 + n], kind=kind, first=n)
    n = _hf_rows(root, [T.NOW61 - 1800 + j for j in range(4)], kind="agents", first=n,
                 stderr="Error: No such command 'agent'.")
    _write_state(root, {"agents": 4, "capture": 0, "dispatcher": 5, "handoff": 4, "hook": 6,
                        "report": 3, "rows": n, "skew": 4, "said_total": n, "unreadable": 0})
    out = T.session_start(root, "rf")
    assert not _said_counts(out), f"the roll-forward said rows again: {out!r}"
    assert _state(root).get("said_total") == n, _state(root)
    _hf_rows(root, [T.NOW61 - 60], first=n)
    out = T.session_start(root, "rf2")
    assert _said_counts(out) == [1], f"the next row is not said once: {out!r}"
