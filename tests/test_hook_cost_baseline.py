"""Task 24.0 (RED): the hook-cost baseline harness and report (`eval/hook_cost/harness.py`,
`eval/hook_cost/report.py`).

The decision the spec closes (d1..d5): the cost the mod removes is the process itself, so ONE
instrument times every GENERATED hook command around its process (`/bin/bash -c`, a fixture envelope
on stdin, warm-ups discarded, `bash -c 'exit 0'` as the floor), and a report joins those medians with
how often each command ran per prompt in a COPY of `cli.log`. Nothing here is a gate (d5).

The interface these tests pin (the spec names the files and the figures, not the call shapes; RED
chose them and says so in `workflow/implementation_summaries/task-24.0-red-notes.md`):

  harness.py   function  measure(project_root, *, runs, warmups, render=None, env=None) -> dict
               CLI       --project DIR --runs N --warmups N --out FILE   (JSON)
  report.py    CLI       --cli-log FILE [--harness-json FILE] --now ISO --window-days N
                         [--json] [--out FILE --stage before]

Every report case goes through the report's CLI; the harness is exercised both as a function (to
plant an entry the generator never renders: AC-1) and as a CLI against the real render (R1's recorded
flags). Only process boundaries are faked, and each is registered in
`workflow/test_mock_registry.md`: a stub `rmx` on the hook's `$HOME/bin` that records and exits 0
(the real `rmx` would reach a daemon and a store), and a stub `claude` that prints a version.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
_HC = _REPO / "eval" / "hook_cost"
HARNESS = _HC / "harness.py"
REPORT = _HC / "report.py"
BASELINE_PY = _REPO / "workflow" / "measurements" / "instruction-probes" / "cost" / "baseline.py"
BASELINE_MD = _REPO / "workflow" / "measurements" / "hook-cost-baseline.md"
LINTER = _REPO / "tools" / "gmd" / "lint.py"
SPEC = (_REPO / "workflow" / "plans" / "plan-24-mod-transport-tasks"
        / "task-24.0-hook-cost-baseline.md")

NOW = "2026-12-01T12:00:00"
SHA = "0123456789abcdef0123456789abcdef01234567"


def _env(**extra) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(_REPO / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env.update(extra)
    return env


def _load_harness():
    spec = importlib.util.spec_from_file_location("hook_cost_harness", HARNESS)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _project(tmp_path: Path, name: str = "proj") -> Path:
    """A project root holding the repo's recorded hook flags (`.claude/rmx-hooks.json`), no store."""
    proj = tmp_path / name
    (proj / ".claude").mkdir(parents=True)
    shutil.copyfile(_REPO / ".claude" / "rmx-hooks.json", proj / ".claude" / "rmx-hooks.json")
    return proj


def _block(*entries) -> dict:
    """A hooks block in the shape `hooks._claude_hook_block` returns: (event, matcher, command)."""
    out: dict = {"hooks": {}}
    for event, matcher, command in entries:
        ent: dict = {"hooks": [{"type": "command", "command": command}]}
        if matcher is not None:
            ent["matcher"] = matcher
        out["hooks"].setdefault(event, []).append(ent)
    return out


# --------------------------------------------------------------------------------------- AC-1


def test_a_planted_slow_entry_is_timed_above_its_sleep_and_the_floor_stays_low(tmp_path):
    """AC-1 (R1): a render entry whose command sleeps 50 ms reports a median of at least 50 ms; the
    floor (`bash -c 'exit 0'`, the same way) is under 20 ms."""
    h = _load_harness()
    proj = _project(tmp_path)
    res = h.measure(proj, runs=5, warmups=1,
                    render=lambda root, flags: _block(("UserPromptSubmit", None, "sleep 0.05")))
    [row] = res["entries"]
    assert row["median_ms"] >= 50, row
    assert row["floor_ms"] < 20, row
    assert row["added_ms"] == pytest.approx(row["median_ms"] - row["floor_ms"], abs=0.02)
    assert row["p95_ms"] >= row["median_ms"]


def test_the_harness_times_every_entry_the_render_holds(tmp_path):
    """AC-1 (R1): a render with one more entry gives one more row; every row names its event and
    matcher, in render order."""
    h = _load_harness()
    proj = _project(tmp_path)
    two = [("PreToolUse", "Bash", "exit 0"), ("Stop", None, "exit 0")]
    three = two + [("PostToolUse", "Edit|Write", "exit 0")]
    r2 = h.measure(proj, runs=2, warmups=1, render=lambda root, flags: _block(*two))
    r3 = h.measure(proj, runs=2, warmups=1, render=lambda root, flags: _block(*three))
    assert len(r2["entries"]) == 2
    assert len(r3["entries"]) == 3
    assert [(e["event"], e.get("matcher")) for e in r3["entries"]] == [
        (ev, m) for ev, m, _ in three]
    assert {"runs": 2, "warmups": 1} == {k: r3[k] for k in ("runs", "warmups")}


def test_each_entry_gets_one_fixture_envelope_for_its_event_and_matcher(tmp_path):
    """AC-1 (R1, d1): the envelope on stdin carries the entry's event; a tool entry carries a tool
    its matcher accepts; the run count is warm-ups plus runs."""
    h = _load_harness()
    proj = _project(tmp_path)
    rec = tmp_path / "envelopes.jsonl"
    cmd = f"{{ cat; echo; }} >> {rec}"
    h.measure(proj, runs=2, warmups=1, render=lambda root, flags: _block(
        ("PreToolUse", "Bash|Edit", cmd), ("UserPromptSubmit", None, cmd)))
    envs = [json.loads(ln) for ln in rec.read_text().splitlines() if ln.strip()]
    assert len(envs) == 2 * (2 + 1)                    # two entries, (runs + warm-ups) each
    pre = [e for e in envs if e["hook_event_name"] == "PreToolUse"]
    ups = [e for e in envs if e["hook_event_name"] == "UserPromptSubmit"]
    assert len(pre) == 3 and len(ups) == 3
    assert all(e["tool_name"] in ("Bash", "Edit") for e in pre)
    assert all(isinstance(e["session_id"], str) and e["session_id"] for e in envs)
    assert all(isinstance(e["cwd"], str) and not e["cwd"].startswith(str(proj)) for e in envs)


def _stub_home(tmp_path: Path) -> Path:
    """A throwaway HOME whose `bin/rmx` records its cwd, REFMATRIX_ROOT and args, and a PATH stub
    `claude`: the process boundaries (registry rows `stub rmx on $HOME/bin` and `stub claude`)."""
    home = tmp_path / "home"
    (home / "bin").mkdir(parents=True)
    rmx = home / "bin" / "rmx"
    rmx.write_text('#!/bin/sh\nprintf \'%s|%s|%s\\n\' "$PWD" "${REFMATRIX_ROOT-}" "$*" '
                   '>> "$HOME/stub-rmx.log"\nexit 0\n')
    rmx.chmod(0o755)
    (home / ".claude" / "hooks").mkdir(parents=True)
    guard = home / ".claude" / "hooks" / "grep-rewrite-guard.sh"
    guard.write_text("#!/bin/sh\nexit 0\n")
    guard.chmod(0o755)
    cbin = tmp_path / "claude-bin"
    cbin.mkdir()
    claude = cbin / "claude"
    claude.write_text('#!/bin/sh\necho "9.9.9 (Claude Code)"\n')
    claude.chmod(0o755)
    return home


def _rendered_count(proj: Path) -> int:
    """How many commands `hooks._claude_hook_block` renders for the project's recorded flags: the
    kwargs are `hooks.render_managed`'s, spelled out so the count is read from the generator."""
    from refmatrix import hooks
    flags = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())["flags"]
    block = hooks._claude_hook_block(
        proj / ".refmatrix", primer=flags.get("primer", True),
        scan_prompt=flags.get("scan_prompt", True), memory_hooks=flags.get("memory_hooks", True),
        composite_every=flags.get("composite_every", 3),
        precompact_checkpoint=flags.get("precompact_checkpoint", True),
        stop_promote=flags.get("stop_promote", True), resume_focus=flags.get("resume_focus", 15),
        enforce=flags.get("enforce"), project_root=proj, instructions=flags.get("instructions"))
    return sum(len(e["hooks"]) for ents in block["hooks"].values() for e in ents)


def _run_harness_cli(tmp_path: Path, proj: Path, home: Path) -> dict:
    out = tmp_path / "harness.json"
    env = _env(HOME=str(home), PATH=f"{tmp_path / 'claude-bin'}{os.pathsep}{os.environ['PATH']}")
    r = subprocess.run([sys.executable, str(HARNESS), "--project", str(proj), "--runs", "2",
                        "--warmups", "1", "--out", str(out)],
                       env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(out.read_text())


def test_the_cli_times_every_entry_of_the_recorded_flags_and_never_touches_the_project_store(
        tmp_path):
    """AC-1 (R1, d1, d2): `harness.py --project` renders the entries `_claude_hook_block` holds for
    `.claude/rmx-hooks.json`, one row each, with the run's sha, Claude Code version, machine and load;
    the commands run in a throwaway root, never the project's own store (d2)."""
    proj = _project(tmp_path)
    home = _stub_home(tmp_path)
    res = _run_harness_cli(tmp_path, proj, home)

    assert len(res["entries"]) == _rendered_count(proj)
    assert re.fullmatch(r"[0-9a-f]{40}", res["sha"]), res["sha"]
    assert "9.9.9" in res["claude_version"]
    assert isinstance(res["machine"], str) and res["machine"]
    assert len(res["load_avg"]) == 3 and all(isinstance(x, (int, float)) for x in res["load_avg"])
    assert res["floor"]["median_ms"] >= 0

    log = (home / "stub-rmx.log").read_text().splitlines()
    assert log, "no rendered command reached the stub rmx: the commands did not run"
    for line in log:
        cwd, root, _args = line.split("|", 2)
        assert not cwd.startswith(str(proj)), line
        assert not cwd.startswith(str(_REPO)), line
        if root:
            assert not root.startswith(str(proj)), line
            assert not root.startswith(str(_REPO)), line


@pytest.mark.parametrize("event,key", [
    ("UserPromptSubmit", "scan-prompt --composite-every"),
    ("UserPromptSubmit", "memory recall --stdin-json"),
    ("UserPromptSubmit", "focus hook --event input"),
    ("PreToolUse", "focus hook --event tool-pre"),
    ("Stop", "focus summarize --promote"),
])
def test_an_entry_names_the_cli_log_key_its_rows_land_under(tmp_path, event, key):
    """AC-1/AC-2 join (R1, R2): each timed entry carries `key`, the same key the report derives from
    a `cli.log` row's argv (null for an entry with no `rmx` of its own), so a median and a count meet."""
    proj = _project(tmp_path)
    res = _run_harness_cli(tmp_path, proj, _stub_home(tmp_path))
    assert any(e["event"] == event and e.get("key") == key for e in res["entries"]), (
        event, key, sorted({(e["event"], e.get("key")) for e in res["entries"]}))


def test_the_unmeasured_hooks_that_exist_are_listed_with_one_wall_clock_timing_each(tmp_path):
    """R3: the hand-written hooks under the project's `.claude/hooks/` and the user-global grep
    hooks that exist at the run are listed as unmeasured, each with one wall-clock timing."""
    proj = _project(tmp_path)
    (proj / ".claude" / "hooks").mkdir()
    hand = proj / ".claude" / "hooks" / "hand-written.sh"
    hand.write_text("#!/bin/sh\nexit 0\n")
    hand.chmod(0o755)
    res = _run_harness_cli(tmp_path, proj, _stub_home(tmp_path))
    by_name = {u["name"]: u for u in res["unmeasured"]}
    assert {"hand-written.sh", "grep-rewrite-guard.sh"} <= set(by_name), sorted(by_name)
    assert all(isinstance(u["wall_ms"], (int, float)) and u["wall_ms"] >= 0
               for u in by_name.values())


def _has_own_timer(text: str) -> bool:
    return "perf_counter_ns" in text


def test_the_baseline_script_calls_the_harness_it_keeps_no_second_timer():
    """R1 (one copy): I1.b0's timing code moved to `eval/hook_cost/harness.py`; `baseline.py` calls
    it. A guard on that stated rule, with its must-fail case planted."""
    assert _has_own_timer("t = time.perf_counter_ns()")            # the planted must-fail shape
    assert not _has_own_timer("from hook_cost import harness")
    assert _has_own_timer(HARNESS.read_text()), "the timing code is not in harness.py"
    base = BASELINE_PY.read_text()
    assert not _has_own_timer(base), "baseline.py still holds its own copy of the timer"
    assert "hook_cost" in base and "harness" in base, "baseline.py does not call the harness"


# --------------------------------------------------------------------------------------- AC-2

TOOLS_A = list(range(10))                 # tool calls of cwd A's ten prompts
TOOLS_B = [1] * 9 + [40]                  # cwd B's: nine of one, one of forty
EARLY_SCAN = (1, 3, 5)                    # B's prompts whose `scan-prompt` is logged 1 s BEFORE its marker
PROMPT = ["focus", "hook", "--event", "input"]
SCAN = ["scan-prompt", "--composite-every", "3", "--max-tokens", "2000", "--timeout", "5"]
RECALL = ["memory", "recall", "--stdin-json", "--k", "12", "--scope", "both", "--pack"]
TOOL_PRE = ["focus", "hook", "--event", "tool-pre"]
TOOL = ["focus", "hook", "--event", "tool"]
CWD_A = "/Users/zz-secret-user/proj-A"   # two sessions at once = two cwds (L417 (1)): the dev tree
CWD_B = "/Users/zz-secret-user/proj-B"   # and a second checkout that also takes prompts
CWD_CLONE = "/Volumes/littlebig/zz-clone"   # an agent's clone: no prompt marker, ever
T0 = "2026-11-30T00:00:00"


def _ts(sec: int, day: str = "2026-11-30") -> str:
    return f"{day}T{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


_ABSENT = object()


def _row(argv, cwd, source="hook", ts=None, **extra) -> dict:
    """One `cli.log` row, as `telemetry.log_cli` writes it: NO `session` field (L417 (1)); a row's
    session is its `cwd`. `cwd` `_ABSENT` leaves the key out."""
    row = {"ts": ts, "argv": argv, "exit_code": 0, "latency_ms": 5, "outcome": "ok",
           "error": None, "pid": 1, "source": source}
    if cwd is not _ABSENT:
        row["cwd"] = cwd
    row.update(extra)
    return row


def _cwd_rows(cwd: str, tools: list[int], *, start: int, before: list[list[str]],
              early_scan: tuple = ()) -> list[dict]:
    """A cwd's rows on its own clock. A prompt: marker, `scan-prompt`, `memory recall` in one second
    T, then each tool call's `tool-pre` and `tool` rows at T+1+i; the next prompt starts 3 s after the
    last row. A prompt in `early_scan` logs its `scan-prompt` at T-1, before the marker (the sibling
    that runs in parallel and lands first)."""
    rows = []
    t = start
    for a in before:
        rows.append(_row(a, cwd, ts=_ts(t)))
        t += 1
    t += 4
    for i, k in enumerate(tools):
        if i in early_scan:                       # the sibling lands first, 1 s before its marker
            rows += [_row(SCAN, cwd, ts=_ts(t - 1)), _row(PROMPT, cwd, ts=_ts(t)),
                     _row(RECALL, cwd, ts=_ts(t))]
        else:
            rows += [_row(PROMPT, cwd, ts=_ts(t)), _row(SCAN, cwd, ts=_ts(t)),
                     _row(RECALL, cwd, ts=_ts(t))]
        for j in range(k):
            rows += [_row(TOOL_PRE, cwd, ts=_ts(t + 1 + j)), _row(TOOL, cwd, ts=_ts(t + 1 + j))]
        t += k + 3
    return rows


def _write_cli_log(path: Path, rows_in_order: list, garbage_at: int | None = None) -> int:
    """Stamp ascending in-window `ts` (one second apiece) on the rows that have none, write one JSON
    line each (a garbage line at `garbage_at`, a blank line, both outside the returned total);
    returns the number of non-blank lines written."""
    lines = []
    sec = 0
    for r in rows_in_order:
        if r["ts"] is None:
            r["ts"] = _ts(sec)
            sec += 1
        lines.append(json.dumps(r))
    if garbage_at is not None:
        lines.insert(garbage_at, "{not json at all")
    lines.insert(1, "")
    path.write_text("\n".join(lines) + "\n")
    return sum(1 for ln in lines if ln.strip())


def _interleaved_log(tmp_path: Path) -> tuple[Path, dict]:
    a = _cwd_rows(CWD_A, TOOLS_A, start=0, before=[["sync", "--flush-queue", "--async"],
                                                    ["save-state", "--precompact", "-m", "SECRET-MSG"]])
    b = _cwd_rows(CWD_B, TOOLS_B, start=1, before=[], early_scan=EARLY_SCAN)
    old = [_row(TOOL_PRE, CWD_A, ts="2026-11-20T00:00:00") for _ in range(2)]
    nocwd = [_row(TOOL_PRE, _ABSENT, ts=_ts(30)), _row(TOOL_PRE, _ABSENT, ts=_ts(60)),
             _row(TOOL_PRE, None, ts=_ts(90))]
    not_hook = [_row(["context", "SECRET-QUERY"], CWD_A, source="agent", ts=_ts(40 + i))
                for i in range(4)]
    clone = ([_row(TOOL_PRE, CWD_CLONE, ts=_ts(20 + i)) for i in range(3)]
             + [_row(["rules", "fire", "--event", "PreToolUse"], CWD_CLONE, ts=_ts(50 + i))
                for i in range(2)])
    rows = old + sorted(a + b + nocwd + not_hook + clone, key=lambda r: r["ts"])   # stable: file = time
    p = tmp_path / "cli.log"
    n = _write_cli_log(p, rows, garbage_at=100)
    return p, {"rows_read": n, "a_rows": len(a), "b_rows": len(b)}


def _report(tmp_path: Path, log: Path, *, harness_json: Path | None = None, out: Path | None = None,
            window_days: int = 7, extra: tuple = ()) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(REPORT), "--cli-log", str(log), "--now", NOW,
           "--window-days", str(window_days), "--json", *extra]
    if harness_json is not None:
        cmd += ["--harness-json", str(harness_json)]
    if out is not None:
        cmd += ["--out", str(out), "--stage", "before"]
    return subprocess.run(cmd, env=_env(), capture_output=True, text=True, timeout=120)


def _report_json(tmp_path: Path, log: Path, **kw) -> dict:
    r = _report(tmp_path, log, **kw)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout)


def _entries() -> list[dict]:
    def e(event, key, median, matcher=None):
        return {"event": event, "matcher": matcher, "key": key, "median_ms": median,
                "p95_ms": median * 1.5, "floor_ms": 4.0, "added_ms": median - 4.0,
                "command": "rmx ZZ-CMD-MARK-" + (key or "none")}
    return [
        e("UserPromptSubmit", "scan-prompt --composite-every", 100.0),
        e("UserPromptSubmit", "memory recall --stdin-json", 80.0),
        e("UserPromptSubmit", "focus hook --event input", 20.0),
        e("UserPromptSubmit", None, 30.0),                       # leaves no row: once per prompt
        e("PreToolUse", "focus hook --event tool-pre", 10.0, "Bash"),
        e("PreToolUse", None, 5.0),                              # leaves no row: once per tool call
        e("SessionStart", "memory recall --session-start", 500.0),   # not a per-prompt command
    ]


def _harness_json(tmp_path: Path) -> Path:
    p = tmp_path / "harness-fixture.json"
    p.write_text(json.dumps({
        "sha": SHA, "claude_version": "9.9.9 (Claude Code)", "machine": "arm64",
        "load_avg": [1.5, 2.5, 3.5], "runs": 200, "warmups": 10,
        "floor": {"median_ms": 4.0, "p95_ms": 5.0, "min_ms": 3.0, "max_ms": 6.0},
        "entries": _entries(),
        "unmeasured": [{"name": "grep-rewrite-guard.sh", "wall_ms": 12.5}],
    }))
    return p


def _p(values: list[int], q: float) -> float:
    """Nearest-rank percentile, the one the report states (the 19th of 20 values for p95)."""
    s = sorted(values)
    import math
    return float(s[max(1, math.ceil(q * len(s))) - 1])


def test_counts_per_prompt_are_exact_over_two_interleaved_sessions(tmp_path):
    """AC-2 (R2, L417 (1)): rows of two cwds (two sessions) interleaved in the file are attributed by cwd, and the
    per-prompt run count of each hook command (p50 and p95 over the 20 prompts, p95 the nearest rank)
    and the tool calls per prompt are exact; a prompt is a `focus hook --event input` row."""
    log, _ = _interleaved_log(tmp_path)
    res = _report_json(tmp_path, log)
    tools = TOOLS_A + TOOLS_B
    assert res["prompts"] == 20
    assert res["tool_calls"] == {"p50": statistics.median(tools), "p95": _p(tools, 0.95)}
    assert (res["tool_calls"]["p50"], res["tool_calls"]["p95"]) == (1.0, 9.0)
    once = {"p50": 1.0, "p95": 1.0}
    assert res["commands"] == {
        "focus hook --event input": once,
        "scan-prompt --composite-every": once,
        "memory recall --stdin-json": once,
        "focus hook --event tool-pre": {"p50": 1.0, "p95": 9.0},
        "focus hook --event tool": {"p50": 1.0, "p95": 9.0},
    }


def test_rows_that_are_not_counted_are_counted_as_excluded_never_dropped_silently(tmp_path):
    """AC-2 (R2, L417 (1)): a row without a `cwd` (absent or null), an unparseable line, a row older
    than the window, a row before its cwd's first prompt, a non-hook row and a row of a cwd that never
    has a prompt marker (an agent's clone) each land in a named excluded count, and every non-blank
    line is accounted for exactly once. The clone's rows and `tool-pre` calls are also summarised as
    one line's worth of figures."""
    log, meta = _interleaved_log(tmp_path)
    res = _report_json(tmp_path, log)
    assert res["excluded"] == {"no_cwd": 3, "unparseable": 1, "outside_window": 2,
                               "before_first_prompt": 2, "not_hook": 4, "no_prompt_cwd": 5}
    assert res["no_prompt_cwds"] == {"cwds": 1, "rows": 5, "tool_pre": 3}
    assert res["rows_read"] == meta["rows_read"]
    assert res["rows_counted"] == meta["a_rows"] + meta["b_rows"] - 2
    assert res["rows_read"] == res["rows_counted"] + sum(res["excluded"].values())


def test_a_sibling_logged_just_before_its_marker_still_counts_toward_its_prompt(tmp_path):
    """AC-2 (L417 (2)): a UserPromptSubmit row goes with the nearest marker within 2 s on either side,
    so a `scan-prompt` logged 1 s before its `focus hook --event input` marker belongs to THAT
    prompt, not the previous one (three such prompts: attributed wrongly they would give p95 2)."""
    log, _ = _interleaved_log(tmp_path)
    res = _report_json(tmp_path, log)
    assert res["commands"]["scan-prompt --composite-every"] == {"p50": 1.0, "p95": 1.0}


def test_only_a_prompt_event_row_reaches_back_to_the_next_marker(tmp_path):
    """AC-2 (L417 (2)): every row other than a UserPromptSubmit sibling goes with the last marker AT OR
    BEFORE it, however near the next marker is: a `tool-pre` row 1 s before the first marker has no
    marker at or before it, so it is excluded as before-first-prompt, not counted for that prompt."""
    rows = [_row(TOOL_PRE, "/w/a", ts=_ts(5)), _row(PROMPT, "/w/a", ts=_ts(6)),
            _row(TOOL_PRE, "/w/a", ts=_ts(7))]
    log = tmp_path / "cli.log"
    _write_cli_log(log, rows)
    res = _report_json(tmp_path, log)
    assert res["excluded"]["before_first_prompt"] == 1
    assert res["prompts"] == 1 and res["tool_calls"] == {"p50": 1.0, "p95": 1.0}


def test_wait_per_event_is_its_longest_command_and_the_sum_is_printed_beside_it(tmp_path):
    """AC-2 (R3, d3, d4): per prompt, each command's median times its runs; an event's wait is its
    longest command, the plain sum its upper bound; p50 and p95 over the prompts are exact. A command
    with no row (key null) runs once per prompt on a prompt event and once per tool call on a tool
    event; a SessionStart command adds nothing per prompt; a logged key with no timing is named."""
    log, _ = _interleaved_log(tmp_path)
    res = _report_json(tmp_path, log, harness_json=_harness_json(tmp_path))
    tools = TOOLS_A + TOOLS_B
    wait = [100.0 + 10.0 * k for k in tools]       # UPS: max(100, 80, 20, 30); PreToolUse: max(10k, 5k)
    total = [230.0 + 15.0 * k for k in tools]      # 100 + 80 + 20 + 30, plus 10k + 5k
    assert res["wait_ms"] == {"p50": statistics.median(wait), "p95": _p(wait, 0.95)}
    assert res["sum_ms"] == {"p50": statistics.median(total), "p95": _p(total, 0.95)}
    assert (res["wait_ms"], res["sum_ms"]) == ({"p50": 110.0, "p95": 190.0},
                                               {"p50": 245.0, "p95": 365.0})
    assert res["untimed_keys"] == ["focus hook --event tool"]


@pytest.mark.parametrize("argv,key", [
    (["rules", "builtin", "pop-in-commit"], "rules builtin pop-in-commit"),
    (["rules", "fire", "--event", "PreToolUse"], "rules fire --event PreToolUse"),
    (["memory", "recall", "--session-start", "--k", "12"], "memory recall --session-start"),
    (["sync", "--flush-queue", "--async"], "sync --flush-queue"),
    (["ingest-gmd", "--as-memory", "/x/y"], "ingest-gmd --as-memory"),
    (["save-state", "--precompact", "-m", "SECRET-MSG"], "save-state --precompact"),
])
def test_a_row_is_keyed_by_its_subcommand_path_and_first_flag_never_its_values(
        tmp_path, argv, key):
    """AC-2 (R2): the `cli.log` key is the leading non-flag tokens, then the first flag (with its
    value only when it is `--event`): enough to tell `memory recall --stdin-json` from
    `--session-start`, and carrying no argv value (no path, no message)."""
    log = tmp_path / "cli.log"
    _write_cli_log(log, [_row(PROMPT, "/w/a"), _row(argv, "/w/a")])
    r = _report(tmp_path, log)
    assert r.returncode == 0, r.stdout + r.stderr
    assert key in json.loads(r.stdout)["commands"]
    assert "SECRET" not in r.stdout and "/x/y" not in r.stdout


# --------------------------------------------------------------------------------------- AC-3


def _lint(*paths: Path) -> tuple[int, list[str]]:
    r = subprocess.run([sys.executable, str(LINTER), *map(str, paths)],
                       capture_output=True, text=True)
    out = r.stdout + r.stderr
    # a single file cites docs outside the scanned set: `dangling-doc` is the repo gate's to judge
    other = [ln for ln in out.splitlines()
             if ": warn: [" in ln and "[dangling-doc]" not in ln]
    return r.returncode, other


def _assert_report_shape(text: str, *, sha: str | None = None) -> None:
    assert re.search(r"^## .*\{#before\}\s*$", text, re.M), "no BEFORE section anchored {#before}"
    assert re.search(r"^- sha: " + (sha or r"[0-9a-f]{7,40}") + r"\s*$", text, re.M)
    assert re.search(r"^- Claude Code: \S", text, re.M)
    assert re.search(r"^- machine: \S", text, re.M)
    assert re.search(r"^- load: [\d.]+, [\d.]+, [\d.]+\s*$", text, re.M)
    assert re.search(r"^- window: 7 days", text, re.M)
    low = text.lower()
    header = [ln.lower() for ln in text.splitlines() if ln.lstrip().startswith("|")]
    assert any(all(w in ln for w in ("median", "p95", "floor", "added")) for ln in header), (
        "no per-command table (median, p95, floor, added)")
    assert any("wait" in ln and "sum" in ln for ln in header), "no per-prompt table (wait, sum)"
    assert re.search(r"limitation.*same cwd", text, re.I), "the merged-sessions limitation is unstated"
    assert '"argv"' not in text and '"cwd"' not in text and "/Users/" not in text
    assert "unmeasured" in low


def test_the_report_after_a_run_lints_clean_and_holds_no_argv(tmp_path):
    """AC-3 (R4, R5): the report the CLI writes for the BEFORE run is a GMD doc that lints with zero
    errors and no warning beyond a cross-doc citation, states sha, Claude Code version, machine,
    load and the counts' window, lists the unmeasured hooks, and holds neither a command line, an
    argv value, a cwd nor a raw row of the `cli.log` it read."""
    log, _ = _interleaved_log(tmp_path)
    out = tmp_path / "hook-cost-baseline.md"
    r = _report(tmp_path, log, harness_json=_harness_json(tmp_path), out=out)
    assert r.returncode == 0, r.stdout + r.stderr
    text = out.read_text()
    _assert_report_shape(text, sha=SHA)
    assert "grep-rewrite-guard.sh" in text and "12.5" in text
    assert re.search(r"no prompt marker.*1 cwd.*5 rows.*3 tool-pre", text, re.I), (
        "the clone's rows are not summarised in one line")
    for leak in ("SECRET", "ZZ-CMD-MARK", "zz-secret-user", "zz-clone"):
        assert leak not in text, leak
    code, other = _lint(out, SPEC)
    assert code == 0, other
    assert not other, other


@pytest.mark.repo_guard("code", "process")
def test_the_committed_baseline_report_exists_lints_clean_and_holds_no_argv():
    """AC-3 (R5): `workflow/measurements/hook-cost-baseline.md`, written by the BEFORE run at mod
    start, has the report's shape and lints clean; the AFTER section is added once 24.6 deploys."""
    assert BASELINE_MD.exists(), f"{BASELINE_MD} does not exist: the BEFORE run was not committed"
    _assert_report_shape(BASELINE_MD.read_text())
    code, other = _lint(BASELINE_MD, SPEC)
    assert code == 0, other
    assert not other, other
