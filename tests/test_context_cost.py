"""What rmx spends of the model's context window, measured at the real boundary.

RED first for task 9.2 (plan-9). Three hooks fire on every prompt and each one
writes its output straight into the context window. `query.log` and `cli.log`
have always recorded LATENCY and never BYTES, so this project can say a hook
took 1.7 s and cannot say whether it charged 400 bytes or 40 KB of the window it
was supposed to be enriching.

Counting happens ONCE, around `sys.stdout` in `cli_entry` — not at N renderers.
That is the honest boundary: a hook captures this process's stdout and injects
exactly those bytes, so the count is the real payload rather than an estimate of
it, covers every command uniformly, and cannot drift. An `out_bytes` set at each
render site is the four-copies-of-one-thing failure
`feedback_reuse_shared_stoplist` records.

What these tests pin:

  * A `rich.Console` built BEFORE the wrapper is installed is still counted —
    `cli.py`'s `console` is module-level, so if rich bound stdout eagerly the
    wrapper would measure only bare `print` and silently under-report every
    table the CLI emits.
  * BYTES, not characters. A UTF-8 prompt must not under-count.
  * The proxy is transparent. `isatty()` in particular changes how rich
    renders, so a wrapper that lied about it would change the very bytes it
    exists to measure.
  * Restoration on `SystemExit` — click exits that way on every single run.
  * Telemetry stays best-effort: a counting failure must never fail the command.
"""
from __future__ import annotations

import io
import json
import re
import sys

import pytest

from refmatrix import telemetry


# ── the proxy ──────────────────────────────────────────────────────────────

def test_the_proxy_counts_bytes_written_by_print():
    inner = io.StringIO()
    p = telemetry.CountingStream(inner)
    print("hello", file=p)
    assert p.out_bytes == len("hello\n".encode())


def test_a_rich_console_built_before_the_wrapper_is_still_counted(monkeypatch):
    """`cli.py`'s `console` is created at import time. If rich bound stdout
    eagerly, this wrapper would miss every table the CLI prints."""
    from rich.console import Console

    console = Console()                      # bound before the swap, as in cli.py
    inner = io.StringIO()
    proxy = telemetry.CountingStream(inner)
    monkeypatch.setattr(sys, "stdout", proxy)
    console.print("a rendered line")
    assert proxy.out_bytes > 0
    assert "a rendered line" in inner.getvalue()


def test_multibyte_output_is_counted_in_bytes_not_characters():
    inner = io.StringIO()
    p = telemetry.CountingStream(inner)
    text = "→ café ✓"                        # 8 chars, more than 8 bytes
    p.write(text)
    assert p.out_bytes == len(text.encode("utf-8"))
    assert p.out_bytes > len(text)


def test_the_proxy_is_transparent_about_ttyness_and_encoding():
    """rich branches on isatty() to decide colour and width — a wrapper that
    lied would change the bytes it is measuring."""
    class Inner(io.StringIO):
        def isatty(self): return True
        def fileno(self): return 7
        @property
        def encoding(self): return "utf-8"

    p = telemetry.CountingStream(Inner())
    assert p.isatty() is True
    assert p.encoding == "utf-8"
    assert p.fileno() == 7
    p.flush()                                 # must not raise


def test_a_stream_without_fileno_does_not_break_the_proxy():
    """pytest's captured stdout has no real fd."""
    class NoFd(io.StringIO):
        def fileno(self): raise io.UnsupportedOperation("no fileno")

    p = telemetry.CountingStream(NoFd())
    with pytest.raises(io.UnsupportedOperation):
        p.fileno()
    p.write("still works")
    assert p.out_bytes == len("still works")


def test_write_returns_what_the_inner_stream_returned():
    inner = io.StringIO()
    p = telemetry.CountingStream(inner)
    assert p.write("abc") == 3


# ── the record ─────────────────────────────────────────────────────────────

def test_log_cli_invocation_records_out_bytes_and_an_estimate(tmp_path):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    telemetry.log_cli_invocation(
        root, argv=["scan-prompt"], cwd=str(tmp_path), exit_code=0,
        latency_ms=12, error=None, pid=1, out_bytes=4000)
    row = json.loads((root / telemetry.CLI_LOG_NAME).read_text().splitlines()[-1])
    assert row["out_bytes"] == 4000
    assert row["out_tokens_est"] == 1000            # bytes // 4, approximate


def test_out_bytes_is_optional_so_callers_that_do_not_count_still_log(tmp_path):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    telemetry.log_cli_invocation(
        root, argv=["stats"], cwd=str(tmp_path), exit_code=0,
        latency_ms=3, error=None, pid=1)
    row = json.loads((root / telemetry.CLI_LOG_NAME).read_text().splitlines()[-1])
    assert row["out_bytes"] is None
    assert row["out_tokens_est"] is None


# ── cli_entry wiring ───────────────────────────────────────────────────────

def test_cli_entry_installs_and_restores_the_proxy_around_a_normal_run(monkeypatch):
    from refmatrix import cli as cli_mod

    seen: dict = {}
    original = sys.stdout

    def fake_main():
        seen["during"] = sys.stdout
        print("some output")

    monkeypatch.setattr(cli_mod, "main", fake_main)
    # `cli_entry` imports the module locally as `_tel`; `cli.telemetry` is the
    # click COMMAND of that name, so the module is the patch target.
    monkeypatch.setattr(telemetry, "log_cli_invocation",
                        lambda root, **kw: seen.update(kw))
    monkeypatch.setattr(cli_mod, "_reexec_for_fork_safety", lambda: None)

    cli_mod.cli_entry()
    assert isinstance(seen["during"], telemetry.CountingStream)
    assert sys.stdout is original, "stdout was not restored"
    assert seen["out_bytes"] >= len("some output\n")


def test_cli_entry_restores_stdout_even_when_click_exits(monkeypatch):
    """Click raises SystemExit on EVERY run. If restoration lived only on the
    happy path, stdout would stay wrapped for the whole process."""
    from refmatrix import cli as cli_mod

    original = sys.stdout
    seen: dict = {}

    def fake_main():
        print("before exit")
        raise SystemExit(0)

    monkeypatch.setattr(cli_mod, "main", fake_main)
    # `cli_entry` imports the module locally as `_tel`; `cli.telemetry` is the
    # click COMMAND of that name, so the module is the patch target.
    monkeypatch.setattr(telemetry, "log_cli_invocation",
                        lambda root, **kw: seen.update(kw))
    monkeypatch.setattr(cli_mod, "_reexec_for_fork_safety", lambda: None)

    with pytest.raises(SystemExit):
        cli_mod.cli_entry()
    assert sys.stdout is original
    assert seen["out_bytes"] >= len("before exit\n")


def test_a_counting_failure_does_not_fail_the_command(monkeypatch):
    """These logs are diagnostics, not memory."""
    from refmatrix import cli as cli_mod

    original = sys.stdout

    class Exploding(telemetry.CountingStream):
        @property
        def out_bytes(self):
            raise RuntimeError("counter exploded")

    monkeypatch.setattr(telemetry, "CountingStream", Exploding)
    monkeypatch.setattr(cli_mod, "main", lambda: print("ok"))
    monkeypatch.setattr(cli_mod, "_reexec_for_fork_safety", lambda: None)
    # ch-bsd r1 #s-12: without this, cli_entry's finally block calls the REAL
    # logger with _root() -> this project, and 32 pytest runs became rows in
    # the live .refmatrix/cli.log that `rmx telemetry --context` reads.
    monkeypatch.setattr(telemetry, "log_cli_invocation",
                        lambda root, **kw: None)
    # SIBLING: `log_cli_intent` writes a phase:"start" row BEFORE the command
    # body runs, and patching only the end-phase logger left it leaking
    # (ch-bsd r2). Harmless to the report — `phase == "start"` is skipped — but
    # a leak into the live log all the same.
    monkeypatch.setattr(telemetry, "log_cli_intent",
                        lambda root, **kw: None, raising=False)

    cli_mod.cli_entry()                        # must not raise
    assert sys.stdout is original


# ── the report (task 9.3) ──────────────────────────────────────────────────

def _cli_log(tmp_path, rows):
    root = tmp_path / ".refmatrix"
    root.mkdir(exist_ok=True)
    (root / telemetry.CLI_LOG_NAME).write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n")
    return root


def _rec(argv, *, out_bytes=None, source="hook", ts="2026-09-15T10:00:00",
         pid=1, legacy=False):
    r = {"ts": ts, "argv": argv, "cwd": "/x", "exit_code": 0,
         "latency_ms": 10, "error": None, "pid": pid, "source": source}
    if not legacy:
        r["out_bytes"] = out_bytes
        r["out_tokens_est"] = (out_bytes // 4) if out_bytes is not None else None
    return r


def test_per_command_totals_and_percentiles_match_hand_computed_values(tmp_path):
    root = _cli_log(tmp_path, [
        _rec(["scan-prompt"], out_bytes=100),
        _rec(["scan-prompt"], out_bytes=300),
        _rec(["scan-prompt"], out_bytes=200),
        _rec(["memory", "recall"], out_bytes=1000),
    ])
    s = telemetry.summarize_context(root)
    assert s["total_bytes"] == 1600
    scan = s["by_command"]["scan-prompt"]
    assert scan["n"] == 3
    assert scan["total_bytes"] == 600
    assert scan["p50_bytes"] == 200
    assert s["by_command"]["memory recall"]["total_bytes"] == 1000


def test_rows_without_out_bytes_are_counted_as_uncounted_not_as_zero(tmp_path):
    """Every row before plan-9 lacks the field. Folding them in as zeros would
    halve every average and make the surface look free."""
    root = _cli_log(tmp_path, [
        _rec(["scan-prompt"], out_bytes=400),
        _rec(["scan-prompt"], legacy=True),
        _rec(["scan-prompt"], legacy=True),
    ])
    s = telemetry.summarize_context(root)
    assert s["uncounted"] == 2
    scan = s["by_command"]["scan-prompt"]
    assert scan["n"] == 1, "legacy rows must not enter the counted set"
    assert scan["mean_bytes"] == 400, "a legacy row averaged in as 0 would give 133"


def test_a_log_that_is_entirely_legacy_reports_nothing_counted(tmp_path):
    root = _cli_log(tmp_path, [_rec(["stats"], legacy=True) for _ in range(5)])
    s = telemetry.summarize_context(root)
    assert s["total_bytes"] == 0
    assert s["uncounted"] == 5
    assert s["by_command"] == {}


def test_the_hook_budget_sums_only_hook_rows_inside_one_window(tmp_path):
    """The number that answers 'what does rmx charge me every turn'."""
    root = _cli_log(tmp_path, [
        _rec(["scan-prompt"], out_bytes=2000, ts="2026-09-15T10:00:00"),
        _rec(["memory", "recall"], out_bytes=3000, ts="2026-09-15T10:00:01"),
        # a human command in the same second must NOT enter the hook budget
        _rec(["context", "foo"], out_bytes=9000, source="interactive",
             ts="2026-09-15T10:00:01"),
        # a later prompt is a different window
        _rec(["scan-prompt"], out_bytes=1000, ts="2026-09-15T10:05:00"),
    ])
    s = telemetry.summarize_context(root, window_s=5)
    assert s["hook_budget"]["windows"] == 2
    assert s["hook_budget"]["p50_bytes"] in (1000, 5000)
    assert s["hook_budget"]["max_bytes"] == 5000
    assert 9000 not in (s["hook_budget"]["max_bytes"],)


def test_the_summary_states_its_grouping_rule(tmp_path):
    """A reader must not have to infer how a 'prompt' was defined."""
    root = _cli_log(tmp_path, [_rec(["scan-prompt"], out_bytes=10)])
    s = telemetry.summarize_context(root, window_s=7)
    assert s["hook_budget"]["window_s"] == 7
    assert "window" in s["hook_budget"]["grouping"].lower()


def test_token_estimates_are_labelled_as_estimates(tmp_path):
    root = _cli_log(tmp_path, [_rec(["scan-prompt"], out_bytes=4000)])
    s = telemetry.summarize_context(root)
    assert s["total_tokens_est"] == 1000
    assert not any(k == "total_tokens" for k in s), "an exact-sounding key would be a lie"


def test_an_absent_cli_log_is_an_empty_report_not_a_crash(tmp_path):
    s = telemetry.summarize_context(tmp_path / ".refmatrix")
    assert s["total_bytes"] == 0 and s["uncounted"] == 0


def test_the_cli_exposes_the_report(tmp_path, monkeypatch):
    from click.testing import CliRunner
    from refmatrix.cli import main as cli_main

    root = _cli_log(tmp_path, [_rec(["scan-prompt"], out_bytes=2048)])
    monkeypatch.setattr("refmatrix.cli._root", lambda: root)
    res = CliRunner().invoke(cli_main, ["telemetry", "--context", "--format", "json"])
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["total_bytes"] == 2048


def test_a_command_is_its_subcommand_path_never_its_arguments(tmp_path):
    """`scan-prompt <the user's whole prompt>` must not become one row per
    prompt: that scatters the highest-volume surface in the product into
    samples of one and makes every percentile meaningless."""
    root = _cli_log(tmp_path, [
        _rec(["scan-prompt", "how does the daemon own the catalog"], out_bytes=100),
        _rec(["scan-prompt", "what is the memory bridge"], out_bytes=300),
        _rec(["scan-prompt", "scan prompt ranking"], out_bytes=200),
    ])
    s = telemetry.summarize_context(root)
    assert list(s["by_command"]) == ["scan-prompt"]
    assert s["by_command"]["scan-prompt"]["n"] == 3
    assert s["by_command"]["scan-prompt"]["p50_bytes"] == 200


def test_a_group_keeps_its_subcommand_but_drops_the_value(tmp_path):
    """`memory recall <query>` is `memory recall`, not `memory recall <query>`."""
    root = _cli_log(tmp_path, [
        _rec(["memory", "recall", "daemon catalog"], out_bytes=10),
        _rec(["memory", "recall", "something else"], out_bytes=20),
        _rec(["memory", "list"], out_bytes=30),
    ])
    s = telemetry.summarize_context(root)
    assert sorted(s["by_command"]) == ["memory list", "memory recall"]
    assert s["by_command"]["memory recall"]["n"] == 2


# ---- task-I1.b2: the instruction ledger, its `loaded` writer, and the `instructions` view ------
#
# Spec: workflow/plans/plan-32-tasks/task-I1.b2-marker-and-ledger.md (D6-D9, AC-5 to AC-8);
# ADR-0007 #ledger #ledger-row #ledger-writers. Each load is fired the way Claude Code fires
# `InstructionsLoaded` (probe P3's envelope fields): every generated command of the event whose
# matcher matches the envelope's `load_reason`, by `/bin/bash -c` with the envelope on stdin,
# in the per-test sandbox project, under the recorded `instructions` option. The rule is a real
# local unit (`sample-rule`, compiled by a real `rmx install-hooks --apply`); `CLAUDE.md` is a
# real file. The views are read through `rmx telemetry --context` (text and `--format json`).
# No daemon is up; one AC-5 case runs beside a held writer lock (risk 5). Clocks move only by
# the knobs (`RMX_HANDOFF_NOW`, `RMX_INSTRUCTIONS_NOW`), never by a wait.

import os  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

from tests import instruction_units_support as iu  # noqa: E402
from tests import task21_1_support as h  # noqa: E402

LS = "i1b2ledg01"
CLAUDE_MD_TEXT = "# Project rules {#root}\n\nI1B2-CLAUDE-MD: keep the ledger free of paths.\n"


class _Loads:
    """A sandbox project with `sample-rule` installed and compiled, a `CLAUDE.md`, and the
    instruction entries rendered (resolved paths: the spelling Claude Code hands a hook)."""

    def __init__(self):
        self.root, proj = iu.sandbox()
        self.proj = Path(proj).resolve()
        iu.install_local(self.proj, ids=("sample-rule",))
        r = iu.apply(self.root)
        assert r.returncode == 0, iu.out_of(r)
        self.rule = self.proj / ".claude" / "rules" / "sample-rule.md"
        self.claude_md = self.proj / "CLAUDE.md"
        self.claude_md.write_text(CLAUDE_MD_TEXT, encoding="utf-8")
        self.hooks = iu.render_hooks(self.proj)
        compiled = json.loads((self.proj / iu.COMPILED).read_text(encoding="utf-8"))
        self.rule_sha = {u["id"]: u["sha"] for u in compiled["units"]}["sample-rule"]

    def rule_env(self, **kw):
        return iu.rule_load_env(self.proj, LS, self.rule, **kw)

    def claude_md_env(self, reason="compact", **kw):
        return iu.file_load_env(self.proj, LS, self.claude_md, reason=reason, **kw)

    def fire(self, env_in, **extra):
        res = iu.fire(self.root, self.hooks, "InstructionsLoaded", env_in["load_reason"],
                      env_in, **extra)
        r = iu.result_of(res, iu.LOADED_NEEDLE)
        assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
        return r


@pytest.mark.parametrize("state", ["no-daemon", "beside-held-writer"])
def test_loaded_rows(state):
    """AC-5 (D7, D8). Firing the `InstructionsLoaded` entry for a path rule in the main session
    (`path_glob_match`) and for a `CLAUDE.md` reload in a subagent (`compact`, `agent_id` +
    `agent_type`) appends exactly two rows to `<store>/instructions/ledger.jsonl`, each with
    exactly D7's keys: `unit` the unit id (rule; `unit_sha` its compiled sha) or
    `file:<sha256 of the path>` (CLAUDE.md, not a unit); `type` = `memory_type`; `cause` =
    `load_reason`; `bytes` = the file's size; `outcome` `loaded`; `event`
    `InstructionsLoaded`; `agent_id` / `agent_type` from the envelope (null in the main
    session); `tool` null; `session` the envelope's; `ts` ISO-8601 inside the run. No path text
    from either envelope (file, trigger, glob, cwd, transcript, the file name `CLAUDE.md`) is in
    the ledger file. Risk 5: beside a held writer lock it does not wait.
    HEAD: no `InstructionsLoaded` entry is generated."""
    fx = _Loads()
    held = iu.held_writer(fx.root) if state == "beside-held-writer" else None
    try:
        t0 = time.time()
        fx.fire(fx.rule_env(), timeout=60)
        fx.fire(fx.claude_md_env(**iu.SUBAGENT), timeout=60)
        t1 = time.time()
    finally:
        if held is not None:
            held.close()
    if held is not None:
        assert t1 - t0 < 30, f"risk 5: the loaded writer waited on the held writer ({t1 - t0:.1f}s)"
    led = iu.ledger_path(fx.root)
    rows, bad = iu.ledger_rows(led)
    assert bad == 0 and len(rows) == 2, (bad, rows)
    for r in rows:
        assert set(r) == iu.LEDGER_KEYS, f"D7: row keys {sorted(r)}"
        assert r["event"] == "InstructionsLoaded" and r["outcome"] == "loaded", r
        assert r["session"] == LS and r["tool"] is None and r["type"] == "Project", r
        assert isinstance(r["v"], int) and isinstance(r["ts"], str), r
        assert int(t0) - 1 <= iu.epoch_of(r["ts"]) <= t1 + 1, r
    rule = next(r for r in rows if r["cause"] == "path_glob_match")
    md = next(r for r in rows if r["cause"] == "compact")
    assert rule["unit"] == "sample-rule" and rule["unit_sha"] == fx.rule_sha, rule
    assert rule["bytes"] == fx.rule.stat().st_size, rule
    assert rule["agent_id"] is None and rule["agent_type"] is None, rule
    assert md["unit"] == iu.path_hash_unit(fx.claude_md), md
    assert md["bytes"] == fx.claude_md.stat().st_size, md
    assert md["agent_id"] == iu.SUBAGENT["agent_id"], md
    assert md["agent_type"] == iu.SUBAGENT["agent_type"], md
    text = led.read_text(encoding="utf-8")
    envs = (fx.rule_env(), fx.claude_md_env(**iu.SUBAGENT))
    leaked = sorted({v for e in envs for k in ("file_path", "trigger_file_path", "cwd",
                                               "transcript_path") for v in [e.get(k)]
                     if v and v in text}
                    | {g for e in envs for g in (e.get("globs") or []) if g in text}
                    | {n for n in (str(fx.proj), str(fx.root.parent), "CLAUDE.md",
                                   "sample-rule.md", "docs/adr") if n in text})
    assert not leaked, f"D7: path text in the ledger: {leaked}"


_LEDGERS = ["handoff", "instructions", "instructions-at-most-daily"]


def _rows_after(path: Path) -> "tuple[list[dict], int]":
    return iu.ledger_rows(path)


_LEDGERS += ["handoff-bad-ts", "instructions-bad-ts", "append-waits-for-the-lock",
             "handoff-lone-surrogate", "helper-row-epoch-raises", "handoff-deep-nest",
             "instructions-deep-nest"]


def _helper_reap_survives_a_raising_row_epoch(now: int) -> None:
    """B1, the helper's catch-all (lead, fold of bsd-i1b2 r1): `jsonl_ledger.append`'s reap is
    handed a `row_epoch` that raises (`OverflowError`) for one row. That row is kept (no
    readable time), the reap still drops the row past its keep time, the appended row is
    written, and the reap stamp is written at `now` (so the next append does not reap again).
    No real ledger row reaches this today once the epoch functions catch their own errors;
    this pins the helper. c3df67a2: the `OverflowError` escapes `append`."""
    from refmatrix import jsonl_ledger
    root, _proj = iu.sandbox()
    path = Path(root) / "helper-ledger" / "ledger.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"id": "raises", "t": now}) + "\n"
                    + json.dumps({"id": "old", "t": now - 10 * iu.DAY}) + "\n",
                    encoding="utf-8")

    def row_epoch(row: dict) -> float:
        if row.get("id") == "raises":
            raise OverflowError("planted: mktime argument out of range")
        return float(row["t"])

    res = jsonl_ledger.append(path, {"id": "new", "t": now}, now=now, keep_s=iu.DAY,
                              row_epoch=row_epoch)
    rows, bad = iu.ledger_rows(path)
    ids = [r.get("id") for r in rows]
    assert bad == 0 and "raises" in ids, f"the row whose epoch raised was dropped: {ids}"
    assert "new" in ids, f"the append did not write its row: {ids}"
    assert "old" not in ids and res.reaped == 1, (
        f"the reap stopped at the raising row: {ids} reaped={res.reaped}")
    sp = jsonl_ledger.stamp_path(path)
    assert sp.is_file() and float(sp.read_text().strip()) == float(now), (
        f"the reap stamp was not written at now: {sp}")


# A valid JSON row whose `ts` no clock can hold: `time.mktime` overflows on year 1 (B1).
BAD_TS = "0001-01-01T00:00:00"


def _views_render(root: Path, key: str) -> dict:
    """`rmx telemetry --context`, text and JSON, both exit 0; the JSON view `key`."""
    t = iu.telemetry_context(root, json_format=False)
    assert t.returncode == 0 and "Traceback" not in t.stderr, (
        f"B1: the text view died: {t.returncode} {t.stderr[-800:]}")
    assert [ln for ln in t.stdout.splitlines() if ln.startswith(f"{key}:")], t.stdout[-1500:]
    j = iu.telemetry_context(root, json_format=True)
    assert j.returncode == 0, f"B1: the JSON view died: {j.returncode} {j.stderr[-800:]}"
    view = json.loads(j.stdout).get(key)
    assert isinstance(view, dict), sorted(json.loads(j.stdout))
    return view


def _stamped_without_reap_error(path: Path, now: int, stderr: str) -> None:
    """B1 (lead, fold of bsd-i1b2 r1, green's mutant B1ab): the append that reaped over the
    planted row wrote the reap stamp at `now` (so the next append does not reap again) and its
    command said no reap error. An append that swallows a reap error writes its row but never
    the stamp, so every later append re-reaps and prints the error."""
    from refmatrix import jsonl_ledger
    sp = jsonl_ledger.stamp_path(path)
    assert sp.is_file() and float(sp.read_text().strip()) == float(now), (
        f"B1: the reap over the planted row left no stamp at {now}: "
        f"{sp.read_text().strip() if sp.is_file() else 'absent'}")
    assert "reap" not in stderr.lower(), f"B1: the append said a reap error: {stderr[-600:]}"


# b2-c1-S1 (bsd-i1b2 confirm-lite 18c5c149): one ledger line nested deeper than the
# interpreter's recursion limit. `json.loads` raises RecursionError (not a ValueError) on it.
DEEP_NEST = "[" * 200_000 + "]" * 200_000


def _planted_bad_ts(which: str, now: int, kind: str = "bad-ts") -> None:
    """A planted line in a ledger with no reap stamp (so the next append reaps): the append,
    the PreCompact save and the views survive. `bad-ts` (B1, bsd-i1b2 r1): a valid row whose
    `ts` cannot be converted, kept as a row. `deep-nest` (b2-c1-S1): a line nested 200,000
    deep, kept in the file and counted as ONE unreadable line by the ledger and by the view."""
    tag = "B1" if kind == "bad-ts" else "S1(c1)"
    if which == "handoff":
        root, proj = iu.sandbox()
        hooks = iu.render_hooks(proj)
        path = iu.handoff_ledger_path(root)
        planted_row = {"ts": BAD_TS, "event": "pull", "session": "planted01", "bytes": 1,
                       "seconds": 1.0}
    else:
        fx = _Loads()
        root, path = fx.root, iu.ledger_path(fx.root)
        planted_row = {k: None for k in iu.LEDGER_KEYS}
        planted_row.update(v=1, ts=BAD_TS, session="planted01", event="InstructionsLoaded",
                           unit="planted-unit", outcome="loaded", bytes=1, type="Project",
                           cause="session_start")
    line = json.dumps(planted_row) if kind == "bad-ts" else DEEP_NEST
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(line + "\n", encoding="utf-8")

    if which == "handoff":
        res = iu.fire(root, hooks, "PreCompact", "auto", iu.precompact_env(proj, LS),
                      **iu.clock_env(now))
        cmd = iu.result_of(res, "save-state --precompact")
        err = cmd.stderr.decode("utf-8", "replace")
        assert cmd.returncode == 0, (
            f"{tag}: the PreCompact save exits {cmd.returncode}: {err[-800:]}")
        assert "authoritative" in cmd.stdout.decode("utf-8", "replace").lower(), (
            f"{tag}: the summary instruction is gone: {cmd.stdout[:400]!r} {err[-400:]}")
    else:
        res = iu.fire(root, fx.hooks, "InstructionsLoaded", "session_start",
                      fx.claude_md_env(reason="session_start"), **iu.clock_env(now))
        cmd = iu.result_of(res, iu.LOADED_NEEDLE)
        err = cmd.stderr.decode("utf-8", "replace")
        assert "Traceback" not in err, (
            f"{tag}: `rules loaded` crashed on a planted line: {err[-800:]}")
    _stamped_without_reap_error(path, now, err)
    assert cmd.returncode == 0, (
        f"{tag}: the command failed on a planted line: {cmd.returncode} {err[-800:]}")
    rows, bad = iu.ledger_rows(path)
    mine = ([r for r in rows if r.get("event") == "precompact" and r.get("session") == LS]
            if which == "handoff" else [r for r in rows if r.get("session") == LS])
    assert mine, f"{tag}: the append at now wrote no row: {rows}"
    key = "handoff" if which == "handoff" else "instructions"
    if kind == "bad-ts":
        assert [r for r in rows if r.get("ts") == BAD_TS], f"{tag}: the planted row was dropped"
        view = _views_render(root, key)
        if which != "handoff":
            assert {u.get("unit") for u in view.get("units") or []} >= {"planted-unit"}, view
        return
    raw = path.read_text(encoding="utf-8").splitlines()
    assert raw.count(DEEP_NEST) == 1, f"{tag}: the deep-nested line was not kept in the file"
    assert bad == 1, f"{tag}: want the deep-nested line counted as one unreadable line: {bad}"
    view = _views_render(root, key)
    assert view.get("unreadable_lines") == 1, (
        f"{tag}: the {key} view must count the deep-nested line: {view.get('unreadable_lines')}")


def _append_waits_for_the_lock() -> None:
    """G2 (bsd-i1b2 r1, mutant B `1dbb7899`: the flock removed, survived). The test holds
    `LOCK_EX` on the ledger's lock file (`jsonl_ledger.lock_path`, a real lock). A generated
    `rmx rules loaded` is started; once `lsof` shows it holding the lock file open, it must
    not write while the lock is held (checked for a test-sized 2 s). Released, the row lands."""
    import fcntl
    import subprocess
    from refmatrix import jsonl_ledger
    fx = _Loads()
    path = iu.ledger_path(fx.root)
    lp = jsonl_ledger.lock_path(path)
    lp.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lp, os.O_WRONLY | os.O_CREAT, 0o644)
    fcntl.flock(fd, fcntl.LOCK_EX)
    cmd = iu.the_command(fx.hooks, "InstructionsLoaded", iu.LOADED_NEEDLE)
    p = subprocess.Popen(["/bin/bash", "-c", cmd], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         env=h.rmx_env(fx.root), cwd=str(fx.proj))
    try:
        p.stdin.write(json.dumps(fx.claude_md_env(reason="session_start")).encode())
        p.stdin.close()

        def opened_by_child() -> bool:
            q = subprocess.run(["/usr/sbin/lsof", "-t", "--", str(lp)], capture_output=True,
                               text=True, timeout=30)
            return any(x.strip() and int(x) != os.getpid() for x in q.stdout.split())

        deadline = time.monotonic() + 90
        reached = False
        while time.monotonic() < deadline:
            if p.poll() is not None or iu.ledger_rows(path)[0]:
                break
            if opened_by_child():
                reached = True
                break
            time.sleep(0.05)
        settle = time.monotonic() + 2.0
        while reached and time.monotonic() < settle:
            if p.poll() is not None or iu.ledger_rows(path)[0]:
                break
            time.sleep(0.05)
        rows, _ = iu.ledger_rows(path)
        assert not rows and p.poll() is None, (
            f"G2: the append did not wait for the held ledger lock (reached={reached}, "
            f"exit={p.poll()}, rows={rows})")
        assert reached, "G2: the append never opened the ledger's lock file"
    finally:
        os.close(fd)                                   # releases the flock
    try:
        out, err = p.communicate(timeout=60)
    finally:
        if p.poll() is None:
            p.kill()
    assert p.returncode == 0, (p.returncode, err.decode()[-800:])
    rows, _ = iu.ledger_rows(path)
    assert len(rows) == 1 and rows[0]["session"] == LS, rows


@pytest.mark.parametrize("ledger", _LEDGERS)
def test_ledgers_share_one_helper(ledger):
    """AC-6 (D6, D7). One helper appends, reaps and counts for both ledgers. A row is written
    by a real append at a clock 8 days (handoff: the PreCompact save's `precompact` row) or
    100 days (instructions: a `loaded` row) in the past; a `{` line is planted; an append at
    now reaps the old row (past the keep time: 7 days, 90 days) and keeps the `{` line; the
    view (`rmx telemetry --context --format json`, `handoff` / `instructions`) reports one
    unreadable line. `instructions-at-most-daily`: the reap runs at most once a day, on an
    append (a row that crosses the 90 days an hour after a reap is kept until the append a
    day later). `tests/test_compaction_handoff.py` passing unchanged is the rest of AC-6.
    HEAD: an append that is not a handoff write reaps nothing (handoff); no `InstructionsLoaded`
    entry is generated (instructions).

    The fold of bsd-i1b2 r1 (`workflow/bullshit/2026-11-26-0507-i1b2-r1-c3df67a2.md`):
    `[handoff]` also asserts G3's `reap` row. `*-bad-ts` (B1): a valid JSON row whose `ts`
    cannot be turned into a time (`0001-01-01T00:00:00`, `mktime` overflows) is planted in a
    ledger with no reap stamp; an append at now still writes its row and keeps the planted one,
    the generated PreCompact save still exits 0 and prints its summary instruction (handoff),
    `rmx rules loaded` exits 0 (instructions), and `rmx telemetry --context` renders, text and
    JSON. `append-waits-for-the-lock` (G2): while the test holds `LOCK_EX` on the ledger's lock
    file, a generated `rmx rules loaded` that has opened it writes nothing; released, its row
    lands. `handoff-lone-surrogate` (S1): a handoff row holding a lone surrogate is written (as
    on master, `ensure_ascii`) and does not raise. c3df67a2: B1 and S1 fail; G2 and G3 pass
    there and kill mutants B and C. `*-deep-nest` (confirm-lite b2-c1-S1): a line nested
    200,000 deep (`json.loads` raises RecursionError) is kept and counted as one unreadable
    line; the append writes, the stamp is written, the save prints, both views render."""
    now = int(time.time())
    if ledger.endswith("-bad-ts"):
        return _planted_bad_ts(ledger.split("-")[0], now)
    if ledger.endswith("-deep-nest"):
        return _planted_bad_ts(ledger.split("-")[0], now, kind="deep-nest")
    if ledger == "append-waits-for-the-lock":
        return _append_waits_for_the_lock()
    if ledger == "helper-row-epoch-raises":
        return _helper_reap_survives_a_raising_row_epoch(now)
    if ledger == "handoff-lone-surrogate":
        root, _proj = iu.sandbox()
        from refmatrix import handoff
        odd = "/x/caf\udc80.txt"
        ok = handoff._record_event(root, {"event": "pull", "session": "s1lone01", "path": odd,
                                          "bytes": 1, "seconds": 0.5})
        assert ok is True, "S1: the row was not written"
        rows, bad = iu.ledger_rows(iu.handoff_ledger_path(root))
        assert bad == 0 and [r for r in rows if r.get("path") == odd], (bad, rows)
        return
    if ledger == "handoff":
        root, proj = iu.sandbox()
        hooks = iu.render_hooks(proj)
        path = iu.handoff_ledger_path(root)
        env_in = iu.precompact_env(proj, LS)
        iu.fire(root, hooks, "PreCompact", "auto", env_in, **iu.clock_env(now - 8 * iu.DAY))
        rows, _ = _rows_after(path)
        assert [r for r in rows if r.get("event") == "precompact"
                and now - iu.row_epoch(r) > 7 * iu.DAY], (
            f"precondition: no 8-day-old precompact row was appended: {rows}")
        with path.open("a", encoding="utf-8") as f:
            f.write("{\n")
        iu.fire(root, hooks, "PreCompact", "auto", env_in, **iu.clock_env(now))
        keep, view_key = 7 * iu.DAY, "handoff"
        # bsd-i1b2 r1 G3 (mutant C `ebc55f40`: the append-reap's `reap` row dropped, survived):
        # rows an append-reap dropped are recorded as ONE `reap` row, as `reap_handoffs` does.
        reaps = [r for r in _rows_after(path)[0]
                 if r.get("event") == "reap" and int(r.get("rows") or 0) >= 1]
        assert len(reaps) == 1, f"G3: want one `reap` row (rows >= 1) after the append-reap: {reaps}"
    else:
        fx = _Loads()
        root, path = fx.root, iu.ledger_path(fx.root)
        env_in = fx.claude_md_env(reason="session_start")
        if ledger == "instructions":
            fx.fire(env_in, **iu.clock_env(now - 100 * iu.DAY))
            rows, _ = _rows_after(path)
            assert len(rows) == 1 and now - iu.row_epoch(rows[0]) > 90 * iu.DAY, (
                f"precondition: no 100-day-old row (ts from the clock knob): {rows}")
            with path.open("a", encoding="utf-8") as f:
                f.write("{\n")
            fx.fire(env_in, **iu.clock_env(now))
        else:
            t1 = now - 120 * iu.DAY
            tr = t1 + 90 * iu.DAY - 1800
            fx.fire(env_in, **iu.clock_env(t1))                  # r1; first reap
            fx.fire(env_in, **iu.clock_env(tr))                  # a reap; r1 is 89.98 d old
            fx.fire(env_in, **iu.clock_env(tr + 3600))           # r1 now 90 d + 30 min old
            rows, _ = _rows_after(path)
            assert len(rows) == 3 and min(iu.row_epoch(r) for r in rows) <= t1 + 1, (
                f"D7: a second reap ran within a day of the last one: {rows}")
            with path.open("a", encoding="utf-8") as f:
                f.write("{\n")
            fx.fire(env_in, **iu.clock_env(tr + 25 * 3600))      # a day later: reaped
            rows, bad = _rows_after(path)
            assert len(rows) == 3 and min(iu.row_epoch(r) for r in rows) > t1 + 1, (
                f"D7: the append a day after the last reap did not reap: {rows}")
            assert bad == 1, f"the `{{` line was not kept for the count: {bad}"
            return
        keep, view_key = 90 * iu.DAY, "instructions"

    rows, bad = _rows_after(path)
    old = [r for r in rows if now - iu.row_epoch(r) > keep]
    assert not old, f"D6/D7: an append at now did not reap rows past {keep // iu.DAY} days: {old}"
    assert rows, "the append at now wrote no row"
    assert bad == 1, f"the `{{` line must stay in the ledger (counted, never dropped): {bad}"
    r = iu.telemetry_context(root, json_format=True)
    assert r.returncode == 0, r.stderr[-800:]
    view = json.loads(r.stdout).get(view_key)
    assert isinstance(view, dict), f"D9: no `{view_key}` view in telemetry --context"
    assert view.get("unreadable_lines") == 1, (
        f"D6: the {view_key} view must count the unreadable line: {view.get('unreadable_lines')}")


@pytest.mark.parametrize("case", ["unwritable-ledger-dir", "no-store"])
def test_loaded_failures(case):
    """AC-7 (D7; ADR-0007 #consequences). `unwritable-ledger-dir`: a real 0555
    `<store>/instructions/` -> the generated `rmx rules loaded` exits 1 with exactly one stderr
    line naming the ledger's directory, no traceback, no row anywhere. `no-store`: the project's
    `.refmatrix/` is gone and no `REFMATRIX_ROOT` is set (a Claude Code hook's env, cwd = the
    project) -> exit 0, no row in the project, no row in the global store, and no store is
    created. HEAD: no `InstructionsLoaded` entry is generated."""
    fx = _Loads()
    cmd = iu.the_command(fx.hooks, "InstructionsLoaded", iu.LOADED_NEEDLE)
    env_in = fx.rule_env()
    glob_ledger = iu.ledger_path(h.global_root())
    glob_before = iu.file_state(glob_ledger)
    if case == "unwritable-ledger-dir":
        d = iu.ledger_path(fx.root).parent
        iu.unwritable(d)
        try:
            r = iu.run_entry(cmd, fx.root, env_in)
        finally:
            iu.restore(d)
        err = r.stderr.decode("utf-8", "replace")
        lines = [ln for ln in err.splitlines() if ln.strip()]
        assert r.returncode == 1, f"AC-7: want exit 1, got {r.returncode}: {err}"
        assert "Traceback" not in err, err
        spellings = {str(d), str(Path(d).resolve())}
        assert len(lines) == 1 and any(s in lines[0] for s in spellings), (
            f"AC-7: want ONE stderr line naming {d}: {lines}")
        assert not iu.ledger_path(fx.root).exists()
    else:
        moved = fx.root.parent / "store-moved-away"
        os.rename(fx.root, moved)
        env = h.clean_env(HOME=os.environ["HOME"], REFMATRIX_ROOT=None)
        r = iu.run_entry(cmd, fx.root, env_in, cwd=fx.proj, env=env)
        err = r.stderr.decode("utf-8", "replace")
        assert r.returncode == 0, f"AC-7: no store must not be an error: {r.returncode} {err}"
        assert "Traceback" not in err, err
        assert not fx.root.exists(), "AC-7: the loaded writer created a store"
        assert not iu.ledger_path(moved).exists(), "AC-7: a row was written with no store"
    assert iu.file_state(glob_ledger) == glob_before, "AC-7: a row went to the global store"


def _unreadable_import_is_noted() -> None:
    """M2 (bsd-i1b2 r1): `instructions.known_files` skipped a CLAUDE.md `@import` it could not
    read with an uncounted `continue`. The project's CLAUDE.md imports `docs/extra.md`, a real
    file made unreadable (0000); after a CLAUDE.md load the JSON view's `instructions.notes`
    has a note naming it, and the text view prints it. c3df67a2: no note."""
    fx = _Loads()
    extra = fx.proj / "docs" / "extra.md"
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_text("# Extra {#root}\n\n@docs/deeper.md\n", encoding="utf-8")
    fx.claude_md.write_text(CLAUDE_MD_TEXT + "\n@docs/extra.md\n", encoding="utf-8")
    fx.fire(fx.claude_md_env(reason="session_start"))
    os.chmod(extra, 0)
    try:
        try:
            extra.read_text()
        except OSError:
            pass
        else:
            raise AssertionError(f"{extra} is still readable after chmod 0 (running as root?)")
        j = iu.telemetry_context(fx.root, json_format=True)
        t = iu.telemetry_context(fx.root, json_format=False)
    finally:
        os.chmod(extra, 0o644)
    assert j.returncode == 0 and t.returncode == 0, (j.stderr[-600:], t.stderr[-600:])
    notes = json.loads(j.stdout)["instructions"].get("notes") or []
    assert [n for n in notes if "extra.md" in n], (
        f"M2: an unreadable imported file is skipped uncounted; notes={notes}")
    assert [ln for ln in t.stdout.splitlines() if "note" in ln and "extra.md" in ln], (
        t.stdout[-1500:])


def _hook_failures_are_counted() -> None:
    """S4 (bsd-i1b3 r1): task-I1.b3 risk 7 names `rmx telemetry --context` as a loud point for
    the dispatcher's failures, so the `instructions` view reports `<store>/hook_failures.jsonl`.
    The file holds four rows in the wrapper's shape (two dispatcher, one capture, one of the
    subagent launch ledger's entry, kind `agents`: Q141, L367). JSON:
    `instructions.hook_failures` is an object (lead ruling on RED's trap (a), 2026-11-26:
    `{rows, dispatcher, capture, agents, unreadable_lines, last, last_cause}`) with
    `rows == 4`, `dispatcher == 2`, `capture == 1`, `agents == 1` (an `agents` row is not a
    dispatcher failure). Text: one line naming hook failures (`hook failures:` or
    `hook_failures`) followed by the count 4.
    `7b6c8bef`: the view does not read the file. `9d46ac76`: the `agents` row counts as a
    dispatcher failure.
    CF2 (task-cf2 D4b `#failure-schema`, Q-d = Q297 (a)): the second row's stderr is click's
    usage-error line (`No such command`), read as `skew` at read time by the one split
    (`instructions._failure_kind`), so dispatcher is 1 and skew 1, and the text line names
    every kind of the split (bug-732)."""
    root, _proj = iu.sandbox()
    rows = [{"ts": 1764140000, "hook": "rules fire PreToolUse", "kind": "dispatcher", "exit": 1,
             "stderr": "Error: compiled table unreadable"},
            {"ts": 1764140060, "hook": "rules fire PreToolUse", "kind": "dispatcher", "exit": 2,
             "stderr": "Error: No such command 'rules'."},
            {"ts": 1764140120, "hook": "focus hook tool", "kind": "capture", "event": "tool",
             "exit": 1, "stderr": "PermissionError: stm"},
            {"ts": 1764140180, "hook": "handoff agent launch", "kind": "agents",
             "event": "launch", "exit": 1, "stderr": "PermissionError: agents"}]
    (root / "hook_failures.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows),
                                              encoding="utf-8")
    j = iu.telemetry_context(root, json_format=True)
    t = iu.telemetry_context(root, json_format=False)
    assert j.returncode == 0 and t.returncode == 0, (j.stderr[-600:], t.stderr[-600:])
    view = json.loads(j.stdout).get("instructions") or {}
    hf = view.get("hook_failures")
    assert isinstance(hf, dict), (
        f"S4: the instructions view does not report hook_failures: {view}")
    assert (hf.get("rows"), hf.get("dispatcher"), hf.get("capture"), hf.get("agents"),
            hf.get("skew")) == (4, 1, 1, 1, 1), (
        f"S4: hook_failures' count or its split is wrong: {hf}")
    lines = [ln for ln in t.stdout.splitlines() if re.search(r"hook[ _]failures:? 4\b", ln)]
    assert len(lines) == 1, (
        "S4: want one text line naming hook failures with the count 4; got "
        f"{[ln for ln in t.stdout.splitlines() if 'failure' in ln]}")
    assert "skew 1" in lines[0] and "dispatcher 1" in lines[0], (
        f"bug-732: the text line does not name the skew row: {lines[0]}")


@pytest.mark.parametrize("fmt", ["text", "json", "unreadable-import", "hook-failures"])
def test_instructions_view(fmt):
    """AC-8 (D9). After AC-5's two loads, `rmx telemetry --context` shows, per unit and agent
    type, the count by outcome, the bytes and the last use, and the unreadable lines. JSON
    (`--format json`): `instructions.units` has one entry per (unit, agent type) --
    `{"unit", "name", "agent_type", "outcomes", "bytes", "last"}` -- and
    `instructions.unreadable_lines`; the `CLAUDE.md` hash is shown by name (`name` holds
    `CLAUDE.md`). Text: one line per entry carrying the name, the outcome, the bytes and the
    last use (to the minute); the subagent's line carries its agent type.
    HEAD: no `InstructionsLoaded` entry is generated, so nothing is recorded.
    `unreadable-import`: bsd-i1b2 r1 M2 (`_unreadable_import_is_noted`)."""
    if fmt == "unreadable-import":
        return _unreadable_import_is_noted()
    if fmt == "hook-failures":
        return _hook_failures_are_counted()
    fx = _Loads()
    fx.fire(fx.rule_env())
    fx.fire(fx.claude_md_env(**iu.SUBAGENT))
    rows, _ = iu.ledger_rows(iu.ledger_path(fx.root))
    assert len(rows) == 2, rows
    by_cause = {r["cause"]: r for r in rows}
    rule, md = by_cause["path_glob_match"], by_cause["compact"]
    r = iu.telemetry_context(fx.root, json_format=(fmt == "json"))
    assert r.returncode == 0, r.stderr[-800:]
    if fmt == "json":
        view = json.loads(r.stdout).get("instructions")
        assert isinstance(view, dict), "D9: no `instructions` view"
        assert view.get("unreadable_lines") == 0, view
        units = view.get("units")
        assert isinstance(units, list) and len(units) == 2, units
        u_rule = next(u for u in units if u.get("unit") == "sample-rule")
        u_md = next(u for u in units if u.get("unit") == iu.path_hash_unit(fx.claude_md))
        assert u_rule["outcomes"] == {"loaded": 1} and u_rule["bytes"] == rule["bytes"], u_rule
        assert u_rule["last"] == rule["ts"] and u_rule["agent_type"] in (None, "main"), u_rule
        assert u_md["outcomes"] == {"loaded": 1} and u_md["bytes"] == md["bytes"], u_md
        assert u_md["last"] == md["ts"], u_md
        assert u_md["agent_type"] == iu.SUBAGENT["agent_type"], u_md
        assert "CLAUDE.md" in str(u_md.get("name") or ""), (
            f"D9: the CLAUDE.md hash is not shown by name: {u_md}")
        return

    out = r.stdout

    def minute(ts: str) -> "tuple[str, str]":
        return ts[:16], ts[:16].replace("T", " ")

    def line_for(name, row, *extra):
        hits = [ln for ln in out.splitlines()
                if name in ln and "loaded" in ln and str(row["bytes"]) in ln
                and any(m in ln for m in minute(row["ts"])) and all(x in ln for x in extra)]
        assert len(hits) == 1, (
            f"D9: want one text line with {name}, loaded, {row['bytes']} B, {row['ts'][:16]}, "
            f"{extra}:\n{out[-3000:]}")
    line_for("sample-rule", rule)
    line_for("CLAUDE.md", md, iu.SUBAGENT["agent_type"])
