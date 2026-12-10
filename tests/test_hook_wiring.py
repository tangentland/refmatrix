"""Phase 4/wiring: hook templates carry the invocation form, focus capture,
and scope=both recall; `rmx focus hook` parses Claude envelopes."""
from __future__ import annotations

import json

from click.testing import CliRunner

from refmatrix.cli import main
from refmatrix.hooks import _claude_hook_block
from refmatrix.stm import Stm
import ast
import subprocess
from refmatrix import hooks as hooks_mod
from tests.test_hooks_reproducible import _cmds, _project


def _all_commands(block):
    cmds = []
    for entries in block["hooks"].values():
        for e in entries:
            for h in e.get("hooks", []):
                cmds.append(h["command"])
    return cmds


def test_hook_block_tags_invocation_source(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix")
    rmx_cmds = [c for c in _all_commands(block) if "rmx " in c]
    assert rmx_cmds
    assert all("RMX_INVOCATION_SOURCE=hook" in c for c in rmx_cmds)


def test_hook_block_has_focus_capture(tmp_path):
    cmds = _all_commands(_claude_hook_block(tmp_path / ".refmatrix"))
    assert any("focus hook --event tool" in c for c in cmds)
    assert any("focus hook --event input" in c for c in cmds)


def test_hook_block_recall_scope_both(tmp_path):
    cmds = _all_commands(_claude_hook_block(tmp_path / ".refmatrix"))
    recalls = [c for c in cmds if "memory recall" in c]
    assert recalls and all("--scope both" in c for c in recalls)


def test_focus_hook_input_event(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    envelope = json.dumps({"prompt": "work on build_context in context.py",
                           "session_id": "S1"})
    r = CliRunner().invoke(main, ["focus", "hook", "--event", "input"],
                           input=envelope)
    assert r.exit_code == 0
    rows = Stm(root, "S1").tail()
    assert rows and rows[-1]["kind"] == "input"
    assert "build_context" in rows[-1]["refs"]


def test_focus_hook_tool_event(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    envelope = json.dumps({"tool_name": "Edit", "session_id": "S2",
                           "tool_input": {"file_path": "/proj/store.py"}})
    r = CliRunner().invoke(main, ["focus", "hook", "--event", "tool"],
                           input=envelope)
    assert r.exit_code == 0
    rows = Stm(root, "S2").tail()
    assert rows and rows[-1]["kind"] == "tool"
    assert "/proj/store.py" in rows[-1]["refs"]


def test_focus_hook_empty_envelope_noop(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    r = CliRunner().invoke(main, ["focus", "hook", "--event", "input"], input="")
    assert r.exit_code == 0  # malformed stdin = silent no-op


# ---- task-I1.b2: the compaction marker (10.3 R1-R4 with D1-D5) ---------------------------------
#
# Spec: workflow/plans/plan-32-tasks/task-I1.b2-marker-and-ledger.md (AC-1 to AC-4; D4 puts them
# here). Every event is fired the way Claude Code fires it: each command of the GENERATED config
# (rendered under the recorded `instructions` option, task-I1.b #c-flag) whose matcher matches,
# run by `/bin/bash -c` with the envelope on stdin, in the per-test sandbox project. The marker
# file is 10.3 f2's `stm/<session>.emitted/marker.json` (D3: `marker.<agent_id>.json` for a
# subagent's own compaction); `stm.last_marker` is called directly only in addition. No daemon
# is up; one case of AC-2 runs beside a held writer lock (risk 5). Nothing in `src/` is patched.

import os
import re
import time
from pathlib import Path

import pytest

from tests import instruction_units_support as iu
from tests import task21_1_support as h

S = "i1b2sess01"


def _strip_instruction_entries(hooks: dict) -> dict:
    """`hooks` minus every command carrying the marker, the loaded writer or the tool events'
    dispatcher (task-I1.b3 #d1: `rules fire`), empty entries and events dropped, with the four
    STM capture commands reduced to their event name (task-I1.b3 #d9 renders them through the
    counted-failure helper whenever the option is on; AC-8 pins their text): what the render
    must equal with the option absent. The SessionStart report entry stays: it renders whenever
    a counted producer does, and the launch ledger's two render whatever the option (bsd-0900
    B1, bug-403)."""
    out: dict = {}
    for ev, entries in hooks.items():
        kept = []
        for e in entries:
            hs = [_capture_key(hk) for hk in e.get("hooks", [])
                  if iu.MARKER_NEEDLE not in hk.get("command", "")
                  and iu.LOADED_NEEDLE not in hk.get("command", "")
                  and (iu.FIRE_NEEDLE not in hk.get("command", "")
                       or "rules fire --event SessionStart" in hk.get("command", ""))]
            if hs:
                kept.append({**e, "hooks": hs})
        if kept:
            out[ev] = kept
    return out


_CAPTURE_RE = re.compile(r"focus hook --event (input|tool|tool-pre|say)(?![\w-])")


def _capture_key(hk: dict) -> dict:
    """A capture hook with its command replaced by `capture:<event>`; any other hook as is."""
    m = _CAPTURE_RE.search(hk.get("command", ""))
    return {**hk, "command": f"capture:{m.group(1)}"} if m else hk


def _normalized_base(hooks: dict) -> dict:
    return {ev: [{**e, "hooks": [_capture_key(hk) for hk in e.get("hooks", [])]}
                 for e in entries] for ev, entries in hooks.items()}


def _focus_session_start_entries(hooks: dict) -> list:
    return [e for e, _c in iu.entries_with(hooks, "SessionStart",
                                           "focus hook --event session-start")]


_AC1_OPTIONS = {
    "on": dict(),
    "on-checkpoint-off": dict(precompact_checkpoint=False),
    "on-no-memory-hooks": dict(memory_hooks=False),
    "only-precompact": dict(),
    "off": dict(),
    # task-I1.b3 D1 / RED's trap 1 (lead ruling 2026-11-26): a tool event's dispatcher entry
    # renders only when a compiled unit's outcome lands on it; task 1m D8 (L403): except
    # PreToolUse, which renders whenever it is in the option.
    "tool-units-deny-gate": dict(),
    "tool-units-context": dict(),
    "tool-units-post-fallback": dict(),
}

# The local units of each tool-entry case: deny and gate land on PreToolUse only (the gate's
# text comes from sample-skill, which is not dispatched); sample-context is a `context` inject
# with `fallback: post`. task-I1.v (L284): CONTEXT_VERIFIED is on, so in this checkout it lands
# on PreToolUse only (`tool-units-context`); its `post` fallback lands on PostToolUse only in a
# release with the probes off (`tool-units-post-fallback`, a branch the code keeps).
_TOOL_UNITS = {"tool-units-deny-gate": ("sample-deny", "sample-gate", "sample-skill"),
               "tool-units-context": ("sample-context",),
               "tool-units-post-fallback": ("sample-context",)}


def _tool_entries_follow_the_units(option: str) -> None:
    """task-I1.b3 D1 + RED's trap 1, as task 1m D8 amends it (L403): with every b3 event in the
    option, after a real `install-hooks --apply`, a project whose units deliver only at
    PreToolUse (deny, gate) renders exactly one PreToolUse dispatcher entry and NO PostToolUse
    one. A project whose only unit is a `context` inject with `fallback: post`:
    `tool-units-context` (task-I1.v, L284: CONTEXT_VERIFIED on) renders exactly one PreToolUse
    entry and NO PostToolUse one; `tool-units-post-fallback` (a release with the probes off)
    exactly one PostToolUse entry AND one PreToolUse one: the PreToolUse entry no longer follows
    the units, it renders whenever PreToolUse is in the option (the agent limits step runs on
    it). The PostToolUse entry still renders only when a unit's outcome lands on it."""
    from refmatrix import instructions
    root, proj = iu.sandbox()
    iu.install_local(proj, _TOOL_UNITS[option])
    if option in ("tool-units-context", "tool-units-post-fallback"):
        # L303 (2), kept at the I1.c merge (lead, 2026-11-28): the project's ONLY unit is the
        # context inject, so no packaged unit may land on PreToolUse. On this checkout's package
        # the I1.c denies always do, which makes the trap-1 check below vacuous; a refmatrix that
        # ships no unit renders the block (`--apply --instructions` in the child, so the child's
        # package decides the entries), and its packaged events are empty.
        import tempfile
        site = iu.build_no_unit_site(Path(tempfile.mkdtemp(prefix="nounit-")),
                                     probes_off=option == "tool-units-post-fallback")
        pp = dict(PYTHONPATH=iu.overlay_pythonpath(site))
        r = iu.rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
                   "--no-search", "--apply", "--force", "--instructions",
                   ",".join(iu.DISPATCH_EVENTS), **pp)
        assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
        on = iu.settings_hooks(proj)
        packaged: set = set()
    else:
        r = iu.apply(root)
        assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
        on = iu.dispatch_hooks(proj)
        # task-I1.c: the packaged units (template denies, practice/tdd) compile into every
        # project, so the events THEY land on render whatever the local units are. Read off a
        # path with no local layer (nothing is created): the package's own delivery events.
        packaged = instructions.delivery_events(proj / "no-local-layer") or set()
    pre = iu.dispatch_hooks_of(on, "PreToolUse")
    post = iu.dispatch_hooks_of(on, "PostToolUse")
    if option == "tool-units-deny-gate":
        assert len(pre) == 1, f"D1: want one PreToolUse dispatcher entry; got {len(pre)}"
        want_post = 1 if "PostToolUse" in packaged else 0
        assert len(post) == want_post, (
            f"D1/trap 1: no local unit's outcome lands on PostToolUse (packaged: "
            f"{sorted(packaged)}), yet {len(post)} PostToolUse dispatcher entr(y/ies) "
            f"rendered: {[hk['command'][-90:] for _e, hk in post]}")
        return
    assert not packaged, packaged                          # empty here (L303 (2))
    # task 1m D8: PreToolUse in the option renders its entry whatever the units (the limits
    # step); the post-fallback release has no PreToolUse unit and still gets one
    want_pre, want_post = (1, 0) if option == "tool-units-context" else (1, 1)
    assert (len(pre), len(post)) == (want_pre, want_post), (
        f"D1/trap 1 ({option}): PreToolUse / PostToolUse dispatcher entries "
        f"{len(pre)} / {len(post)}, want {want_pre} / {want_post}")


@pytest.mark.parametrize("option", list(_AC1_OPTIONS))
def test_instruction_entries_follow_the_recorded_option(option):
    """AC-1 (render half; the CLI --apply/--check half is in test_hooks_reproducible.py). With
    `instructions` on: PreCompact holds the save entry and exactly ONE marker command, in an
    entry of its own (never chained into the save command, 10.3 R1); SessionStart holds exactly
    one marker command, in its own entry with matcher `compact|clear` (D1); one
    `InstructionsLoaded` entry runs `rmx rules loaded` (D8); the session-start focus entry is
    byte-identical to the render without the option (D1: no dispatch built into it); and the
    render minus those three commands IS the render without the option. The marker entries do
    not depend on the memory hooks or the checkpoint (10.3 R1: "present whether or not ...").
    `only-precompact`: the option lists PreCompact alone, so only that entry renders (#c-flag:
    the list of events whose entries are rendered). `off`: no instruction entry anywhere (the
    behaviour HEAD already has; the case guards that the option stays opt-in).
    HEAD: the option is not read, so no marker or loaded command is rendered.
    `tool-units-*` (task-I1.b3 D1, trap 1): see `_tool_entries_follow_the_units`."""
    if option in _TOOL_UNITS:
        _tool_entries_follow_the_units(option)
        return
    _root, proj = iu.sandbox()
    flags = _AC1_OPTIONS[option]
    events = (("PreCompact",) if option == "only-precompact"
              else None if option == "off" else iu.INSTRUCTION_EVENTS)
    base = iu.render_hooks(proj, instructions=None, **flags)
    on = iu.render_hooks(proj, instructions=events, **flags)
    if option == "off":
        assert on == base
        cmds = [hk["command"] for ents in on.values() for e in ents for hk in e["hooks"]]
        assert not [c for c in cmds if iu.MARKER_NEEDLE in c or iu.LOADED_NEEDLE in c], cmds
        assert "InstructionsLoaded" not in on
        return

    pre = iu.entries_with(on, "PreCompact", iu.MARKER_NEEDLE)
    assert len(pre) == 1, f"AC-1: want exactly one PreCompact marker command; got {pre}"
    entry, cmd = pre[0]
    assert len(entry["hooks"]) == 1, f"AC-1: the marker shares a PreCompact entry: {entry}"
    assert not any(n in cmd for n in iu.SAVE_NEEDLES), f"AC-1: marker chained to save: {cmd}"
    saves = [c for e in on.get("PreCompact", []) for hk in e["hooks"]
             for c in [hk["command"]] if any(n in c for n in iu.SAVE_NEEDLES)]
    assert not [c for c in saves if "compact-marker" in c], f"AC-1: chained into save: {saves}"
    if flags.get("memory_hooks", True):
        assert len(saves) == 1, f"AC-1: the PreCompact save entry is not kept: {on['PreCompact']}"

    ss = iu.entries_with(on, "SessionStart", iu.MARKER_NEEDLE)
    loaded = iu.entries_with(on, "InstructionsLoaded", iu.LOADED_NEEDLE)
    if option == "only-precompact":
        assert not ss and not loaded, (
            f"#c-flag: an event not in the option rendered its entry: {ss} {loaded}")
    else:
        assert len(ss) == 1, f"D1: want exactly one SessionStart marker command; got {ss}"
        sentry, _scmd = ss[0]
        assert sentry.get("matcher") == "compact|clear", sentry
        assert len(sentry["hooks"]) == 1, f"D1: the SessionStart marker is chained: {sentry}"
        assert len(on.get("InstructionsLoaded", [])) == 1 and len(loaded) == 1, (
            f"D8: want one InstructionsLoaded entry running `rmx rules loaded`: "
            f"{on.get('InstructionsLoaded')}")

    assert _focus_session_start_entries(on) == _focus_session_start_entries(base), (
        "AC-1: the session-start focus entry changed under the option (D1)")
    assert _strip_instruction_entries(on) == _normalized_base(base), (
        "AC-1: the option changed more than its own entries")


def _fire_marker_only(root, hooks, event, value, env_in, **extra):
    """Just the marker command(s) of `event` whose matcher matches."""
    return iu.fire(root, hooks, event, value, env_in, only=iu.MARKER_NEEDLE, **extra)


def _last(root, session, agent_id=None):
    from refmatrix import stm
    if agent_id is None:
        return stm.last_marker(root, session)
    return stm.last_marker(root, session, agent_id=agent_id)


def _assert_marker(root, session, source, t0, t1, agent_id=None):
    m = _last(root, session, agent_id)
    assert m is not None, f"no marker read for {session}/{agent_id}"
    assert m.source == source, (m.source, source)
    ts = iu.epoch_of(m.ts)
    assert int(t0) - 1 <= ts <= t1 + 1, f"marker ts {m.ts!r} is outside the run [{t0}, {t1}]"


_AC2_CASES = ["precompact", "compact", "clear", "resume", "startup",
              "precompact-beside-held-writer", "compact-option-off"]


@pytest.mark.parametrize("source", _AC2_CASES)
def test_marker_by_event(source):
    """AC-2 (10.3 AC-2/AC-3 with D1/D2). The whole fan-out of the event fires. PreCompact ->
    `last_marker(...).source == "precompact"` with a ts inside the run; SessionStart `compact`
    and `clear` -> those; `resume` and `startup` -> the marker file is unchanged (bytes and
    mtime), both through the fan-out and when the marker command itself is handed that
    envelope (D1: it reads `source` and writes nothing for any other event). The marker
    command's stdout is empty in every case (D2: every PreCompact stdout byte is a summary
    instruction) and it exits 0. Risk 5: once beside a held writer lock, no daemon up: it does
    not wait. `compact-option-off`: without the option the SessionStart(compact) fan-out writes
    no marker (D1: no dispatch inside `--event session-start`).
    HEAD: no marker command is generated."""
    root, proj = iu.sandbox()
    if source == "compact-option-off":
        hooks = iu.render_hooks(proj, instructions=None)
        iu.fire(root, hooks, "SessionStart", "compact", iu.session_start_env(proj, S, "compact"))
        assert not iu.emitted_dir(root, S).exists(), (
            f"D1: a marker was written with the option off: {list(iu.emitted_dir(root, S).iterdir())}")
        assert _last(root, S) is None
        return
    hooks = iu.render_hooks(proj)
    marker = iu.marker_file(root, S)

    if source in ("resume", "startup"):
        mcmd = iu.the_command(hooks, "PreCompact", iu.MARKER_NEEDLE)
        r = iu.run_entry(mcmd, root, iu.precompact_env(proj, S))
        assert r.returncode == 0, r.stderr.decode()[-600:]
        before = iu.file_state(marker)
        assert before is not None, "the PreCompact marker entry wrote no marker.json"
        env_in = iu.session_start_env(proj, S, source)
        res = iu.fire(root, hooks, "SessionStart", source, env_in)
        assert not [c for c, _r in res if iu.MARKER_NEEDLE in c], (
            f"D1: the marker entry's matcher matched {source}")
        sscmd = iu.the_command(hooks, "SessionStart", iu.MARKER_NEEDLE)
        r = iu.run_entry(sscmd, root, env_in)
        assert r.returncode == 0 and r.stdout == b"", (r.returncode, r.stdout, r.stderr)
        assert iu.file_state(marker) == before, f"AC-2: SessionStart({source}) moved the marker"
        assert _last(root, S).source == "precompact"
        return

    held = iu.held_writer(root) if source == "precompact-beside-held-writer" else None
    try:
        t0 = time.time()
        if source.startswith("precompact"):
            event, value, want = "PreCompact", "auto", "precompact"
            env_in = iu.precompact_env(proj, S)
        else:
            event, value, want = "SessionStart", source, source
            env_in = iu.session_start_env(proj, S, source)
        if held is not None:
            res = _fire_marker_only(root, hooks, event, value, env_in, timeout=60)
        else:
            res = iu.fire(root, hooks, event, value, env_in)
        t1 = time.time()
    finally:
        if held is not None:
            held.close()
    r = iu.result_of(res, iu.MARKER_NEEDLE)
    assert r.returncode == 0, f"marker entry exit {r.returncode}: {r.stderr.decode()[-600:]}"
    assert r.stdout == b"", f"D2: the marker entry printed on stdout: {r.stdout[:300]!r}"
    if held is not None:
        assert t1 - t0 < 20, f"risk 5: the marker entry waited on the held writer ({t1 - t0:.1f}s)"
    assert marker.is_file(), f"no {marker}"
    _assert_marker(root, S, want, t0, t1)


_AC3_CASES = ["nothing-else-moves", "unreadable", "unwritable-precompact",
              "unwritable-compact", "exit-2-never-passed", "no-store"]

_OLD_RMX_NO_MARKER = """#!/bin/sh
# An older deployed rmx whose `focus hook --event` has no `compact-marker` choice (a rollback
# after install window 1): click's usage error, exit 2 (bug-308).
echo "Usage: rmx focus hook [OPTIONS]" >&2
echo "Try 'rmx focus hook --help' for help." >&2
echo "" >&2
echo "Error: Invalid value for '--event': 'compact-marker' is not one of 'input', 'tool', 'tool-pre', 'say', 'session-start'." >&2
exit 2
"""


@pytest.mark.parametrize("case", _AC3_CASES)
def test_marker_failures(case, capfd):
    """AC-3 (10.3 R3, R4, f5; D2). `nothing-else-moves`: every file under `stm/` but the
    `.emitted` directory (the ring, `focus.json` and its graph `turn`) is byte-identical around
    the marker entries of PreCompact, SessionStart(compact) and SessionStart(clear).
    `unreadable`: a marker file holding `{` reads as `source == "unreadable"` (ts now) with ONE
    stderr line; the next generated write replaces it. `unwritable-*`: a real 0555
    `.emitted` directory -> the marker entry exits 1 (never 2, bug-308) with exactly one stderr
    line, `Error: compaction marker not written: ...`, no traceback, nothing on stdout.
    `exit-2-never-passed`: an older `rmx` on the hook PATH that exits 2 for the unknown
    `--event` choice -> the generated marker command exits 1, not 2 (the `_handoff_cmd` rule;
    the stub is registered in workflow/test_mock_registry.md). `no-store` (bsd-i1b2 r1 G1):
    with the project's `.refmatrix/` gone and no `REFMATRIX_ROOT`, the generated marker exits
    0, prints nothing and creates no store, no `stm/` and no global marker (kills mutant A).
    HEAD: no marker command is generated, and `stm.last_marker` does not exist."""
    root, proj = iu.sandbox()
    hooks = iu.render_hooks(proj)
    from refmatrix import stm

    if case == "nothing-else-moves":
        s = stm.Stm(root, S)
        s.record("input", "work on build_context in context.py", refs=["build_context"])
        s.record("tool", "Edit src/refmatrix/context.py", refs=["src/refmatrix/context.py"])
        before = iu.stm_snapshot(root)
        assert any(k.endswith(".focus.json") for k in before) and any(
            k.endswith(".jsonl") for k in before), sorted(before)
        t0 = time.time()
        for event, value, env_in in (
                ("PreCompact", "auto", iu.precompact_env(proj, S)),
                ("SessionStart", "compact", iu.session_start_env(proj, S, "compact")),
                ("SessionStart", "clear", iu.session_start_env(proj, S, "clear"))):
            res = _fire_marker_only(root, hooks, event, value, env_in)
            assert len(res) == 1 and res[0][1].returncode == 0, (
                event, [(c[-60:], r.returncode, r.stderr[-300:]) for c, r in res])
        assert iu.stm_snapshot(root) == before, "R3: the marker moved the ring or focus graph"
        _assert_marker(root, S, "clear", t0, time.time())
        return

    if case == "unreadable":
        p = iu.marker_file(root, S)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{")
        capfd.readouterr()
        t0 = time.time()
        m = _last(root, S)
        t1 = time.time()
        err = capfd.readouterr().err
        assert m is not None and m.source == "unreadable", m
        assert int(t0) - 1 <= iu.epoch_of(m.ts) <= t1 + 1, m
        assert len([ln for ln in err.splitlines() if ln.strip()]) == 1, (
            f"f5: want ONE stderr line for an unreadable marker: {err!r}")
        r = iu.run_entry(iu.the_command(hooks, "PreCompact", iu.MARKER_NEEDLE), root,
                         iu.precompact_env(proj, S))
        assert r.returncode == 0, r.stderr.decode()[-600:]
        assert _last(root, S).source == "precompact"
        return

    if case == "exit-2-never-passed":
        cmd = iu.the_command(hooks, "PreCompact", iu.MARKER_NEEDLE)
        home = Path(proj) / "oldhome"
        (home / "bin").mkdir(parents=True)
        stub = home / "bin" / "rmx"
        stub.write_text(_OLD_RMX_NO_MARKER)
        stub.chmod(0o755)
        env = h.rmx_env(root)
        env["HOME"] = str(home)                  # HOOK_ENV puts $HOME/bin first on PATH
        r = iu.run_entry(cmd, root, iu.precompact_env(proj, S), env=env)
        assert r.returncode != 2, "bug-308: the marker command passed click's exit 2 through"
        assert r.returncode == 1, (r.returncode, r.stderr.decode()[-600:])
        assert r.stdout == b"", r.stdout
        return

    if case == "no-store":
        # bsd-i1b2 r1 G1 (mutant A `534da0c6`: the no-store guard deleted, survived 145
        # tests). The project's `.refmatrix/` is gone and the hook's env has no
        # `REFMATRIX_ROOT` (Claude Code sets none): the generated marker writes nothing
        # anywhere and creates no store, no `stm/` and no global marker.
        g = h.global_root()
        g_before = sorted(str(p.relative_to(g)) for p in (g / "stm").rglob("*")) if (
            g / "stm").exists() else None
        moved = Path(proj) / "store-moved-away"
        os.rename(root, moved)
        env = h.clean_env(HOME=os.environ["HOME"], REFMATRIX_ROOT=None)
        for event, value, env_in in (
                ("PreCompact", "auto", iu.precompact_env(proj, S)),
                ("SessionStart", "compact", iu.session_start_env(proj, S, "compact"))):
            cmds = [c for e, c in iu.entries_with(hooks, event, iu.MARKER_NEEDLE)
                    if iu.matches(e.get("matcher"), value)]
            assert len(cmds) == 1, (event, cmds)
            for c in cmds:
                r = iu.run_entry(c, root, env_in, cwd=proj, env=env)
                err = r.stderr.decode("utf-8", "replace")
                assert r.returncode == 0, f"G1: no store must not be an error: {r.returncode} {err}"
                assert r.stdout == b"" and "Traceback" not in err, (r.stdout, err)
        assert not root.exists(), f"G1: the marker created a store: {sorted(root.rglob('*'))}"
        assert not (moved / "stm").exists(), "G1: a marker reached the moved store"
        g_after = sorted(str(p.relative_to(g)) for p in (g / "stm").rglob("*")) if (
            g / "stm").exists() else None
        assert g_after == g_before, f"G1: the marker wrote into the global store: {g_after}"
        return

    d = iu.emitted_dir(root, S)
    iu.unwritable(d)
    try:
        if case == "unwritable-precompact":
            res = iu.fire(root, hooks, "PreCompact", "auto", iu.precompact_env(proj, S))
        else:
            res = iu.fire(root, hooks, "SessionStart", "compact",
                          iu.session_start_env(proj, S, "compact"))
    finally:
        iu.restore(d)
    r = iu.result_of(res, iu.MARKER_NEEDLE)
    err = r.stderr.decode("utf-8", "replace")
    lines = [ln for ln in err.splitlines() if ln.strip()]
    assert r.returncode == 1, f"R4/D2: want exit 1 on a failed write, got {r.returncode}: {err}"
    assert "Traceback" not in err, err
    assert len(lines) == 1 and lines[0].startswith("Error: compaction marker not written"), (
        f"R4: want one `Error: compaction marker not written: ...` line: {lines}")
    assert r.stdout == b"", r.stdout


@pytest.mark.parametrize("who,event", [("subagent", "PreCompact"), ("subagent", "compact"),
                                       ("teammate", "PreCompact"), ("teammate", "compact")])
def test_marker_is_per_context(who, event):
    """AC-4 (D3, bug-307; P5: a subagent's PreCompact and SessionStart(compact) both carry its
    `agent_id`). The lead's marker is written first; then the other context's compaction (the
    lead's `session_id` + its own `agent_id` / `agent_type`) fires the whole fan-out. It writes
    `marker.<agent_id>.json`, leaves the session's `marker.json` unchanged (bytes and mtime),
    and `last_marker(root, session, agent_id=...)` reads it, while the lead's read is still
    the lead's. Before it, that context has no marker of its own (never inherited).
    HEAD: no marker command is generated."""
    root, proj = iu.sandbox()
    hooks = iu.render_hooks(proj)
    ctx = iu.SUBAGENT if who == "subagent" else iu.TEAMMATE
    aid = ctx["agent_id"]
    r = iu.run_entry(iu.the_command(hooks, "PreCompact", iu.MARKER_NEEDLE), root,
                     iu.precompact_env(proj, S))
    assert r.returncode == 0, r.stderr.decode()[-600:]
    lead = iu.file_state(iu.marker_file(root, S))
    assert lead is not None
    assert _last(root, S, aid) is None, "D3: a subagent inherited the lead's marker"
    t0 = time.time()
    if event == "PreCompact":
        res = iu.fire(root, hooks, "PreCompact", "auto",
                      iu.precompact_env(proj, S, prompt_id="p-77", **ctx))
        want = "precompact"
    else:
        res = iu.fire(root, hooks, "SessionStart", "compact",
                      iu.session_start_env(proj, S, "compact", prompt_id="p-77",
                                           model="claude-opus-5-5", **ctx))
        want = "compact"
    t1 = time.time()
    rr = iu.result_of(res, iu.MARKER_NEEDLE)
    assert rr.returncode == 0 and rr.stdout == b"", (rr.returncode, rr.stdout, rr.stderr)
    assert iu.marker_file(root, S, aid).is_file(), (
        f"D3: no marker.{aid}.json; .emitted holds "
        f"{sorted(p.name for p in iu.emitted_dir(root, S).iterdir())}")
    assert iu.file_state(iu.marker_file(root, S)) == lead, (
        "D3: a subagent's compaction moved the session's marker")
    _assert_marker(root, S, want, t0, t1, agent_id=aid)
    assert _last(root, S).source == "precompact"


# ---- task-I1.b3 AC-8: capture failures are counted (D9, C13's hook half, Q56 = a) -------------
#
# Spec: workflow/plans/plan-32-tasks/task-I1.b3-dispatcher.md #ac-8. With the recorded
# `instructions` option on, the four STM capture entries (`input`, `tool`, `tool-pre`, `say`)
# are rendered through D8's counted-failure helper: no `2>/dev/null`, no `|| true`, exit 0, a
# non-zero exit appended to `<store>/hook_failures.jsonl`, and the next SessionStart prints
# `rmx focus hook: N capture failures since <ts> (last: <event>: <cause>)` once per count.
# With the option absent they are byte-identical to base. The failure is real: `<store>/stm`
# is a 0555 directory.

S8 = "i1b3cap01"


def _capture_commands(hooks: dict) -> "dict[str, list[tuple[str, str]]]":
    """{capture event: [(hook event, command)]} of every STM capture command in `hooks`."""
    out: dict = {}
    for ev, entries in hooks.items():
        for e in entries:
            for hk in e.get("hooks", []):
                m = _CAPTURE_RE.search(hk.get("command", ""))
                if m:
                    out.setdefault(m.group(1), []).append((ev, hk["command"]))
    return out


def _capture_envelope(proj: Path, event: str) -> dict:
    if event == "input":
        return iu.envelope(proj, "UserPromptSubmit", S8,
                           prompt="look at alpha_beta_gamma in the parser")
    if event == "tool-pre":
        return iu.bash_env(proj, S8, "ls -la")
    if event == "tool":
        return iu.bash_env(proj, S8, "ls -la", event="PostToolUse")
    t = proj / "say-transcript.jsonl"
    t.write_text(json.dumps({"type": "assistant", "message": {
        "role": "assistant", "content": [{"type": "text",
                                          "text": "I read the parser and found the bug."}]}})
                 + "\n")
    return dict(iu.envelope(proj, "Stop", S8, stop_hook_active=False), transcript_path=str(t))


# (capture event, the recorded option): every b3 event, and (bsd-i1b3 r1 B3) the option
# listing PreToolUse alone -- counting is on, SessionStart is not listed.
_CAPTURE_CASES = [(e, "all") for e in iu.CAPTURE_EVENTS] + [("input", "PreToolUse-only")]


@pytest.mark.parametrize("event,option", _CAPTURE_CASES,
                         ids=[f"{e}-{o}" if o != "all" else e for e, o in _CAPTURE_CASES])
def test_capture_failures_are_counted(event, option):
    """AC-8 (D9). Option absent: each of the four capture commands is exactly HEAD's
    (`<HOOK_ENV>rmx focus hook --event <e> 2>/dev/null || true`). Option on: each is one
    command holding no `2>/dev/null` and no `|| true`; fired with `<store>/stm` unwritable it
    exits 0 and `hook_failures.jsonl` gains ONE row; the next SessionStart prints exactly one
    `rmx focus hook: 1 capture failure(s) since <ts> (last: <event>: <cause>)` line (the event
    named as the capture event or its hook event) and no dispatcher-failed line; fired again,
    it prints none. `tool-pre` reaches `Stm._write_inflight`, which swallows an OSError today
    (a trap for GREEN: C13 says a capture failure is counted).
    `input-PreToolUse-only` (bsd-i1b3 r1 B3): `--instructions PreToolUse`, no SessionStart.
    Counting is on, so the failure is still said at SessionStart: the report entry renders
    whenever counting is on, not only when SessionStart is listed.
    HEAD: the option renders the capture commands unchanged (`2>/dev/null || true`)."""
    from refmatrix.hooks import HOOK_ENV
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    base = _capture_commands(iu.render_hooks(proj, instructions=None))
    on_hooks = (iu.render_hooks(proj, instructions=("PreToolUse",))
                if option == "PreToolUse-only" else iu.dispatch_hooks(proj))
    on = _capture_commands(on_hooks)
    if option == "PreToolUse-only":
        assert len(iu.dispatch_hooks_of(on_hooks, "SessionStart")) == 1, (
            "B3: counting is on (`--instructions PreToolUse`) but no SessionStart report entry "
            f"renders: {[hk['command'][-80:] for e in on_hooks.get('SessionStart', []) for hk in e['hooks']]}")
    for e in iu.CAPTURE_EVENTS:
        assert [c for _ev, c in base.get(e, [])] == [
            HOOK_ENV + f"rmx focus hook --event {e} 2>/dev/null || true"], (e, base.get(e))
        assert len(on.get(e, [])) == 1, (e, on.get(e))
        _ev, cmd = on[e][0]
        assert "2>/dev/null" not in cmd and "|| true" not in cmd, (
            f"D9: the {e} capture entry is still masked under the option: {cmd}")

    hook_event, cmd = on[event][0]
    assert hook_event == iu.CAPTURE_HOOK_EVENT[event], (event, hook_event)
    env_in = _capture_envelope(proj, event)
    stm = root / "stm"
    before = len(iu.failure_rows(root))
    iu.unwritable(stm)
    try:
        r = iu.run_entry(cmd, root, env_in, timeout=60)
    finally:
        iu.restore(stm)
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
    rows = iu.failure_rows(root)[before:]
    assert len(rows) == 1, (f"D9: an unwritable stm/ was not counted once: {rows}; "
                            f"stderr {r.stderr.decode()[-600:]!r}")

    out1, _res = iu.session_report(root, on_hooks, proj, S8)
    said = iu.CAPTURE_FAILED_RE.findall(out1)
    assert len(said) == 1, f"D9: want one capture-failures line at SessionStart: {out1!r}"
    n, _since, ev_named, cause = said[0]
    assert int(n) == 1 and cause.strip(), said
    assert ev_named.strip() in (event, iu.CAPTURE_HOOK_EVENT[event]), said
    assert not iu.DISPATCH_FAILED_RE.search(out1), (
        f"a capture failure was reported as a dispatcher failure: {out1!r}")
    out2, _res = iu.session_report(root, on_hooks, proj, S8)
    assert not iu.CAPTURE_FAILED_RE.search(out2), f"D9: said twice for one count: {out2!r}"


def test_parallel_tool_pre_captures_are_not_misattributed():
    """bsd-i1b3 r1 S2 (probe p7). Claude Code runs parallel tool calls, so the generated
    `tool-pre` capture command runs concurrently for one session. Under the option a failure is
    counted (D9), so a failure that is not one must not be: with one fixed temp name
    (`.inflight.json.tmp`) one process's `os.replace` takes another's temp file and the loser
    is counted as a `FileNotFoundError` blamed on the wrong call. With a per-process temp name
    no row is written. Three rounds of 24 parallel captures, one session, a writable store.
    The lost-entry race under the read-modify-write is bug-332 and is NOT asserted here.
    `7b6c8bef`: fixed temp name; a misattributed row is expected in at least one round.

    Determinism (lead ruling on RED's trap (e), 2026-11-26): the FAIL side is probabilistic
    (it needs two processes to meet on the shared temp name; 3 x 24 makes a miss unlikely, and
    the RED run at 84725029 saw 4 rows), but the PASS side is deterministic: with a per-process
    temp name no `os.replace` can lose its source, so no row is ever written."""
    import subprocess
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    on = _capture_commands(iu.dispatch_hooks(proj))
    (_ev, cmd), = on["tool-pre"]
    env = iu.hook_env(root)
    errs = []
    for rnd in range(3):
        procs = []
        for i in range(24):
            p = subprocess.Popen(["/bin/bash", "-c", cmd], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                                 cwd=str(proj))
            procs.append((p, json.dumps(iu.bash_env(proj, "i1b3par01", f"ls /tmp/r{rnd}x{i}"))))
        for p, data in procs:
            p.stdin.write(data.encode())
            p.stdin.close()
        for p, _data in procs:
            p.wait(timeout=60)
            err = p.stderr.read().decode("utf-8", "replace")
            p.stdout.close()
            p.stderr.close()
            assert p.returncode == 0, (p.returncode, err[-400:])
            if err.strip():
                errs.append(err.strip()[-200:])
    rows = iu.failure_rows(root)
    assert rows == [], (
        f"S2: {len(rows)} capture failure row(s) from parallel tool-pre captures that did not "
        f"fail: {[x.get('stderr') for x in rows][:3]}; stderr {errs[:3]}")


# ---- Q141 / L367: the launch-ledger entry's failures are counted (brief build-agent-ledger) -----
#
# The generated PostToolUse(Agent) ledger entry records a failure the way the capture entries
# record theirs (D8's helper): exit 0, nothing on stdout, one `hook_failures.jsonl` row, said
# once at the next SessionStart under its own name. The failure is real: `<store>/agents` is a
# 0555 directory, so the ledger's lock file cannot be created.

AGENT_LEDGER_FIX = Path(__file__).resolve().parent / "fixtures" / "agent_ledger"
LEDGER_FAILED_RE = re.compile(r"rmx handoff agent: (\d+) agent-ledger failures? since (\S+) "
                              r"\(last: (\S+): (.+)\)")


@pytest.mark.parametrize("option", ["all", "off"])
def test_agent_ledger_failures_are_counted(option):
    """Q141 / L367 (#build item 1: "a failure is recorded the way the generated capture hooks
    record theirs (`hook_failures.jsonl`), never swallowed"). The ledger's launch entry is one
    command with no `2>/dev/null` and no `|| true`; fired with `<store>/agents` unwritable it
    exits 0 with no stdout and `hook_failures.jsonl` gains ONE row of kind `agents`, event
    `launch`; the next SessionStart prints exactly one `rmx handoff agent: 1 agent-ledger
    failure since <ts> (last: launch: <cause>)` line and no dispatcher or capture line; fired
    again it prints none. HEAD: the generator renders no ledger entry.
    `off` (bsd-0900 B1, bug-403): the `instructions` option absent, every consumer's default.
    The ledger entries render and count all the same, so the report must render too; at
    4cb2d13a it rendered only when the option listed an event, and the row was never said.
    Both ledger entries carry a Claude Code `timeout` of 10 s, as the dispatcher's do (bsd-0900
    M1: the append's lock has no timeout of its own)."""
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    hooks = (iu.dispatch_hooks(proj) if option == "all"
             else iu.render_hooks(proj, instructions=None))
    cmds = [hk["command"] for e in hooks.get("PostToolUse", [])
            if iu.matches(e.get("matcher"), "Agent") for hk in e.get("hooks", [])
            if "handoff agent --event launch" in hk.get("command", "")]
    assert len(cmds) == 1, f"want one PostToolUse(Agent) ledger entry: {cmds}"
    cmd = cmds[0]
    assert "2>/dev/null" not in cmd and "|| true" not in cmd, f"the ledger entry is masked: {cmd}"
    env_in = json.loads((AGENT_LEDGER_FIX / "post_agent_async.json").read_text(encoding="utf-8"))
    env_in.update(session_id="ledgerfail01", cwd=str(proj))
    before = len(iu.failure_rows(root))
    agents = root / "agents"
    iu.unwritable(agents)
    try:
        r = iu.run_entry(cmd, root, env_in, timeout=60)
    finally:
        iu.restore(agents)
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
    assert r.stdout == b"", f"the ledger entry printed on stdout: {r.stdout[:300]!r}"
    rows = iu.failure_rows(root)[before:]
    assert len(rows) == 1, (f"an unwritable agents/ was not counted once: {rows}; "
                            f"stderr {r.stderr.decode()[-600:]!r}")
    assert rows[0].get("kind") == "agents" and rows[0].get("event") == "launch", rows[0]
    out1, _res = iu.session_report(root, hooks, proj, "ledgerfail01")
    said = LEDGER_FAILED_RE.findall(out1)
    assert len(said) == 1, f"want one agent-ledger failure line at SessionStart: {out1!r}"
    n, _since, ev, cause = said[0]
    assert int(n) == 1 and ev == "launch" and cause.strip(), said
    assert not iu.DISPATCH_FAILED_RE.search(out1) and not iu.CAPTURE_FAILED_RE.search(out1), (
        f"a ledger failure was reported as a dispatcher or capture failure: {out1!r}")
    out2, _res = iu.session_report(root, hooks, proj, "ledgerfail01")
    assert not LEDGER_FAILED_RE.search(out2), f"said twice for one count: {out2!r}"
    timeouts = {ev: [hk.get("timeout") for e in hooks.get(ev, []) for hk in e.get("hooks", [])
                     if "handoff agent --event" in hk.get("command", "")]
                for ev in ("PostToolUse", "SubagentStop")}
    assert timeouts == {"PostToolUse": [10], "SubagentStop": [10]}, (
        f"M1: a ledger entry carries no 10 s Claude Code timeout: {timeouts}")


# ---- 0930-B1 (bug-492's recurrence, L525): the agent-start warning when no mod serves rmx -------
#
# 24.8 left every rendered agent definition listing only `mcp__rmx__*` tools, which only a session
# that loaded the mod serves; an agent spawned from any other session ran with no rmx tool and
# nothing said so (bsd-0930 #b1). The lead's design: `rmx handoff agent --event check`, a
# PreToolUse entry matched `Agent`, always rendered beside the ledger's (no option), through
# `_counted` (kind `agents`), behind a shell prefix that exits 0 without starting `rmx` while
# `RMX_MOD_LIVE` is under `MOD_GUARD_WINDOW_S` old. It reads `tool_input.subagent_type`, resolves
# the definition (the project's `.claude/agents/<t>.md`, then `$HOME/.claude/agents/<t>.md`), and
# when its `tools:` names an `mcp__rmx__` tool and the marker is unset or stale it prints
# `hookSpecificOutput.additionalContext` and a `systemMessage`; exit 0, never a deny. An
# unreadable definition is one stderr line and exit 1, counted.

AGENT_CHECK_NEEDLE = "handoff agent --event check"
AGENT_CHECK_TYPE = "probe-agent"
# What the warning must name (L525): the type, the loss, the way to see the mod, the fallback.
AGENT_CHECK_WORDS = (AGENT_CHECK_TYPE, "no rmx tool", "rmx mod status", "scripts/rmx-master")

_DEF_MCP_LIST = ("[Read, Bash, mcp__rmx__context, mcp__rmx__memory_recall]")
_DEF_MCP_CSV = "Read, Bash, mcp__rmx__context"
_DEF_NO_MCP = "[Read, Grep, Bash]"


def _agent_def(tools: str) -> str:
    return (f'---\nname: "{AGENT_CHECK_TYPE}"\ndescription: "a probe definition"\n'
            f"tools: {tools}\n---\n\nA probe agent for the 0930-B1 check.\n")


def _agent_check_cmd(hooks: dict) -> "tuple[dict, str]":
    """(entry, command) of THE PreToolUse(Agent) check entry."""
    hits = [(e, hk["command"]) for e in hooks.get("PreToolUse", [])
            if iu.matches(e.get("matcher"), "Agent") for hk in e.get("hooks", [])
            if AGENT_CHECK_NEEDLE in hk.get("command", "")]
    assert len(hits) == 1, (
        f"want one PreToolUse(Agent) `rmx {AGENT_CHECK_NEEDLE}` entry, got {len(hits)}: "
        f"{[c for _e, c in hits]}")
    return hits[0]


def _agent_pre_envelope(proj: Path, session: str, subagent_type: str) -> dict:
    return iu.envelope(proj, "PreToolUse", session, tool_name="Agent",
                       tool_use_id="toolu_b1probe", tool_input={
                           "description": "b1 probe", "prompt": "Do nothing.",
                           "subagent_type": subagent_type})


def _b1_home() -> Path:
    import rmx_sandbox
    home = Path(rmx_sandbox.short_root("b1h")).resolve()
    (home / ".claude" / "agents").mkdir(parents=True)
    return home


def _marker(state: str) -> "str | None":
    now = int(time.time())
    return {"unset": None, "fresh": str(now),
            "stale": str(now - hooks_mod.MOD_GUARD_WINDOW_S - 60)}[state]


def test_agent_check_entry_is_always_rendered():
    """0930-B1 (L525): under every `instructions` setting (absent, empty, each event, all, and
    absent with the memory hooks off) the block holds ONE PreToolUse entry matched exactly
    `Agent` running `rmx handoff agent --event check`, unmasked, through `_counted` with kind
    `agents` and event `check`, its `RMX_MOD_LIVE` stand-down ahead of the `rmx` start.
    44f13f38: no such entry; the only Agent entry is the PostToolUse launch ledger."""
    root, proj = iu.sandbox()
    bad = {}
    for name, kw in _CENSUS_OPTIONS.items():
        hooks = iu.render_hooks(proj, **kw)
        try:
            entry, cmd = _agent_check_cmd(hooks)
        except AssertionError as exc:
            bad[name] = str(exc)
            continue
        problems = []
        if entry.get("matcher") != "Agent":
            problems.append(f"matcher {entry.get('matcher')!r}, want 'Agent'")
        if "2>/dev/null" in cmd or "|| true" in cmd:
            problems.append("masked")
        if '"kind": "agents"' not in cmd or '"event": "check"' not in cmd:
            problems.append("not counted as kind agents, event check")
        live = cmd.find("RMX_MOD_LIVE")
        if live < 0 or live > cmd.index(f"rmx {AGENT_CHECK_NEEDLE}"):
            problems.append("no RMX_MOD_LIVE stand-down ahead of the rmx start")
        if problems:
            bad[name] = problems
    assert not bad, f"the agent check entry, by option: {bad}"


# case: (where the definition is: project / home / both / none, its tools, the marker, warns)
_AGENT_CHECK_CASES = {
    "mcp-unset": ("project", _DEF_MCP_LIST, "unset", True),
    "mcp-stale": ("project", _DEF_MCP_LIST, "stale", True),
    "mcp-fresh": ("project", _DEF_MCP_LIST, "fresh", False),
    "mcp-csv-unset": ("project", _DEF_MCP_CSV, "unset", True),
    "no-mcp-unset": ("project", _DEF_NO_MCP, "unset", False),
    "home-mcp-unset": ("home", _DEF_MCP_LIST, "unset", True),
    "project-wins-unset": ("both", _DEF_NO_MCP, "unset", False),
    "unknown-type-unset": ("none", "", "unset", False),
}


@pytest.mark.parametrize("case", list(_AGENT_CHECK_CASES))
def test_agent_check_warns_when_no_mod_serves_the_agents_rmx_tools(case):
    """0930-B1 (L525): the generated PreToolUse(Agent) entry, and the bare
    `rmx handoff agent --event check` it runs, given an Agent call's envelope. The definition
    names an `mcp__rmx__` tool (a YAML list or a comma string) and `RMX_MOD_LIVE` is unset or
    older than `MOD_GUARD_WINDOW_S`: stdout is ONE JSON object whose
    `hookSpecificOutput.additionalContext` (event `PreToolUse`) and `systemMessage` each name
    the type, "no rmx tool", `rmx mod status` and `scripts/rmx-master`, with no deny or block.
    A fresh marker, a definition with no `mcp__rmx__` tool, a project definition that shadows a
    home one, and a type with no definition anywhere (a built-in such as `general-purpose`):
    nothing on stdout. Always exit 0 and no `hook_failures.jsonl` row.
    44f13f38: there is no entry, and `--event check` is a usage error (exit 2)."""
    where, tools, marker, warns = _AGENT_CHECK_CASES[case]
    root, proj = iu.sandbox()
    home = _b1_home()
    if where in ("project", "both"):
        d = proj / ".claude" / "agents"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{AGENT_CHECK_TYPE}.md").write_text(_agent_def(tools), encoding="utf-8")
    if where in ("home", "both"):
        (home / ".claude" / "agents" / f"{AGENT_CHECK_TYPE}.md").write_text(
            _agent_def(_DEF_MCP_LIST if where == "both" else tools), encoding="utf-8")
    env = h.clean_env(HOME=str(home), REFMATRIX_ROOT=str(root), RMX_MOD_LIVE=_marker(marker))
    env_in = _agent_pre_envelope(proj, "b1check01", AGENT_CHECK_TYPE)
    before = len(iu.failure_rows(root))
    bare = subprocess.run([h.rmx_bin(), "handoff", "agent", "--event", "check"],
                          input=json.dumps(env_in).encode(), env=env, cwd=str(proj),
                          capture_output=True, timeout=120)
    assert bare.returncode == 0, (
        f"[{case}] `rmx {AGENT_CHECK_NEEDLE}` exited {bare.returncode}: "
        f"{bare.stderr.decode()[-600:]}")
    _entry, cmd = _agent_check_cmd(iu.render_hooks(proj, instructions=None))
    gen = iu.run_entry(cmd, root, env_in, env=env, timeout=120)
    assert gen.returncode == 0, (case, gen.returncode, gen.stderr.decode()[-600:])
    assert iu.failure_rows(root)[before:] == [], (
        f"[{case}] counted a failure: {iu.failure_rows(root)[before:]}; "
        f"stderr {gen.stderr.decode()[-600:]!r}")
    for label, r in (("bare", bare), ("generated", gen)):
        out = r.stdout.decode()
        if not warns:
            assert out == "", f"[{case}] the {label} check printed: {out[:600]!r}"
            continue
        assert out.strip(), f"[{case}] the {label} check printed no warning"
        doc = json.loads(out)
        hso = doc.get("hookSpecificOutput") or {}
        assert hso.get("hookEventName") == "PreToolUse", f"[{case}] {label}: {doc}"
        assert hso.get("permissionDecision") != "deny" and doc.get("decision") != "block", (
            f"[{case}] the {label} check denied the call: {doc}")
        for key, text in (("additionalContext", hso.get("additionalContext") or ""),
                          ("systemMessage", doc.get("systemMessage") or "")):
            missing = [w for w in AGENT_CHECK_WORDS if w not in text]
            assert not missing, f"[{case}] {label} {key} lacks {missing}: {text!r}"


def test_agent_check_unreadable_definition_is_counted():
    """0930-B1 (L525): a definition the check cannot read (mode 000) is ONE stderr line and
    exit 1 from the bare command, nothing on stdout; through the generated entry it exits 0
    and `hook_failures.jsonl` gains ONE row of kind `agents`, event `check`, said once at the
    next SessionStart as `rmx handoff agent: 1 agent-ledger failure since <ts> (last: check:
    <cause>)`. 44f13f38: `--event check` is a usage error, and no entry renders."""
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    home = _b1_home()
    d = proj / ".claude" / "agents"
    d.mkdir(parents=True, exist_ok=True)
    defn = d / f"{AGENT_CHECK_TYPE}.md"
    defn.write_text(_agent_def(_DEF_MCP_LIST), encoding="utf-8")
    env = h.clean_env(HOME=str(home), REFMATRIX_ROOT=str(root), RMX_MOD_LIVE=None)
    env_in = _agent_pre_envelope(proj, "b1unread01", AGENT_CHECK_TYPE)
    hooks = iu.render_hooks(proj, instructions=None)
    os.chmod(defn, 0)
    try:
        bare = subprocess.run([h.rmx_bin(), "handoff", "agent", "--event", "check"],
                              input=json.dumps(env_in).encode(), env=env, cwd=str(proj),
                              capture_output=True, timeout=120)
        _entry, cmd = _agent_check_cmd(hooks)
        before = len(iu.failure_rows(root))
        gen = iu.run_entry(cmd, root, env_in, env=env, timeout=120)
    finally:
        os.chmod(defn, 0o644)
    err = [ln for ln in bare.stderr.decode().splitlines() if ln.strip()]
    assert bare.returncode == 1 and bare.stdout == b"" and len(err) == 1, (
        f"want exit 1, no stdout, one stderr line; got exit {bare.returncode}, "
        f"stdout {bare.stdout[:300]!r}, stderr {err}")
    assert gen.returncode == 0 and gen.stdout == b"", (gen.returncode, gen.stdout[:300])
    rows = iu.failure_rows(root)[before:]
    assert len(rows) == 1 and rows[0].get("kind") == "agents" \
        and rows[0].get("event") == "check", f"want one agents/check row: {rows}"
    out, _res = iu.session_report(root, hooks, proj, "b1unread01")
    said = LEDGER_FAILED_RE.findall(out)
    assert len(said) == 1 and int(said[0][0]) == 1 and said[0][2] == "check", (
        f"want one agent-ledger failure line naming `check`: {out!r}")


@pytest.mark.parametrize("marker", ["fresh", "unset"])
def test_agent_check_prefix_stands_down_before_rmx_starts(marker):
    """0930-B1 (L525): the generated entry run by `/bin/sh` with no `rmx` on PATH (PATH
    `/usr/bin:/bin`, a HOME with no `bin/`). With a fresh `RMX_MOD_LIVE` the prefix exits 0
    before any `rmx` start: no stdout, no stderr, no `hook_failures.jsonl` row. `unset` is the
    control that shows `rmx` really is absent: the entry tries it, and `_counted` records ONE
    row (exit 127) and still exits 0. 44f13f38: no entry renders."""
    root, proj = iu.sandbox()
    home = _b1_home()
    _entry, cmd = _agent_check_cmd(iu.render_hooks(proj, instructions=None))
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "REFMATRIX_ROOT": str(root)}
    if marker == "fresh":
        env["RMX_MOD_LIVE"] = _marker("fresh")
    env_in = _agent_pre_envelope(proj, "b1prefix01", AGENT_CHECK_TYPE)
    before = len(iu.failure_rows(root))
    r = subprocess.run(["/bin/sh", "-c", cmd], input=json.dumps(env_in).encode(), env=env,
                       cwd=str(proj), capture_output=True, timeout=60)
    rows = iu.failure_rows(root)[before:]
    assert r.returncode == 0 and r.stdout == b"", (r.returncode, r.stdout[:300])
    if marker == "fresh":
        assert r.stderr == b"" and rows == [], (
            f"the stand-down started rmx: stderr {r.stderr[-400:]!r}, rows {rows}")
    else:
        assert len(rows) == 1 and rows[0].get("exit") == 127, (
            f"control: with no marker the entry must try the absent rmx (one exit-127 row): "
            f"{rows}; stderr {r.stderr[-400:]!r}")


# ---- bug-619: the agent check's line is a class table whose routes a test follows -------------
#
# PATTERN hint-route-not-followed `#class-fix-per-function`: `agent_ledger.check` prints only
# through `agent_ledger.CHECK_LINES`; the cases are that table's classes (a class with no plant
# fails). Each is planted (a definition listing a mod tool, no live marker), the bare check prints
# exactly the table's line, and every `rmx` route in it is run as printed in a sandbox HOME that
# holds a deploy tree. The line's last step, "restart this one", is a Claude Code session start,
# a process boundary no test runs: it is faked as what that start does once the settings name
# the deploy mod, `RMX_MOD_LIVE` set fresh (test_mock_registry.md), and the check then says
# nothing.

# class: (the definition's tools, the marker) of its plant
_AGENT_CHECK_PLANTS = {"no-mod": (_DEF_MCP_LIST, "unset")}


def _deploy_tree(home: Path) -> Path:
    """`iu.deploy_tree` (moved there for CF2's tests, which share it)."""
    return iu.deploy_tree(home)


@pytest.mark.parametrize("cls", ["no-mod"])
def test_every_agent_check_hint_works(cls):
    """bug-619: the agent check's class `cls` planted; the bare `rmx handoff agent --event check`
    prints exactly the table's line; `rmx mod status` and `rmx mod enable`, run as printed, exit 0
    and enable writes the deploy mod into the user settings; the restarted session (the faked
    boundary: the marker fresh, the settings' plugin dirs in its env) gets no warning."""
    import re
    import string
    from refmatrix import agent_ledger

    assert set(_AGENT_CHECK_PLANTS) == set(agent_ledger.CHECK_LINES), (
        f"an agent check class with no plant, or a plant with no class: "
        f"{sorted(set(_AGENT_CHECK_PLANTS) ^ set(agent_ledger.CHECK_LINES))}")
    tools, marker = _AGENT_CHECK_PLANTS[cls]
    root, proj = iu.sandbox()
    home = _b1_home()
    mod_dir = _deploy_tree(home)
    d = proj / ".claude" / "agents"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{AGENT_CHECK_TYPE}.md").write_text(_agent_def(tools), encoding="utf-8")
    base_env = dict(HOME=str(home), REFMATRIX_ROOT=str(root),
                    CLAUDE_CONFIG_DIR=str(home / ".claude"), RMX_DEPLOY_ROOT=None,
                    CLAUDE_CODE_PLUGIN_DIRS=None)
    env_in = json.dumps(_agent_pre_envelope(proj, "b1hint01", AGENT_CHECK_TYPE)).encode()

    def _check(**extra) -> str:
        r = subprocess.run([h.rmx_bin(), "handoff", "agent", "--event", "check"], input=env_in,
                           env=h.clean_env(**{**base_env, **extra}), cwd=str(proj),
                           capture_output=True, timeout=120)
        assert r.returncode == 0, (r.returncode, r.stderr.decode()[-600:])
        return r.stdout.decode()

    out = _check(RMX_MOD_LIVE=_marker(marker))
    assert out.strip(), f"[{cls}] the planted check printed nothing"
    text = (json.loads(out).get("hookSpecificOutput") or {}).get("additionalContext") or ""
    rx = ""
    for lit, field, _spec, _conv in string.Formatter().parse(agent_ledger.CHECK_LINES[cls]):
        rx += re.escape(lit) + ("" if field is None else "(?P<%s>.+?)" % field)
    m = re.search(rx, text)
    assert m and m.group("agent_type") == AGENT_CHECK_TYPE, (
        f"[{cls}] the check does not print the table's line: {text!r}")
    routes = re.findall(r"`(rmx [^`]+)`", m.group(0))
    assert routes, f"[{cls}] the line names no rmx route: {m.group(0)!r}"
    for route in routes:
        r = subprocess.run([h.rmx_bin(), *route.split()[1:]], env=h.clean_env(**base_env),
                           cwd=str(proj), capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, f"[{cls}] `{route}` exited {r.returncode}: {r.stderr[-800:]}"
    settings = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    dirs = (settings.get("env") or {}).get("CLAUDE_CODE_PLUGIN_DIRS") or ""
    named = [str(Path(x).resolve()) for x in dirs.split(os.pathsep) if x]
    assert str(mod_dir.resolve()) in named, (
        f"[{cls}] after the routes the user settings do not name the deploy mod: {settings}")
    after = _check(RMX_MOD_LIVE=_marker("fresh"), CLAUDE_CODE_PLUGIN_DIRS=dirs)
    assert after == "", f"[{cls}] the restarted session still got the warning: {after[:600]!r}"


# ---- CF2 R3 (0930-CF1; spec task-cf2 D2, D5): the capability line is a class table -------------
#
# `capabilities.CAPABILITY_LINES` is the one table every miss prints through (bug-619's rule,
# registered in test_hooks_reproducible.py `_HINT_TABLES`). Each class is planted in a sandbox
# project applied in its own HOME, `rmx install-hooks --check` prints the table's line, and every
# backticked `rmx` route of the class's line is run as printed: `rmx install-hooks --check` is
# the diagnostic, so it exits 1 and names the same miss again; `rmx mod enable` exits 0 and the
# agent leg of the next `--check` is clean (D5: the real twin of the faked session restart).
# The older runtimes are `iu.older_rmx` (workflow/test_mock_registry.md, CF2's row).

_DEF_UNSERVED = "[Read, Bash, mcp__rmx__context, mcp__rmx__focus_note]"
# class: a word the printed line holds because of the plant (a field's value, or the route)
_CAPABILITY_PLANTS = {
    "cli-command": "handoff nudge",       # the hook runtime lacks the command
    "cli-option": "handoff agent",        # ... the choice `handoff agent --event check`
    "tool-unserved": "focus_note",        # the mod's schema lacks `rmx_focus_note`
    "mod-off": "rmx mod enable",          # agents list mcp__rmx__ tools, no settings scope loads
    "runtime-unknown": "not on the hook PATH",   # no rmx on HOOK_ENV's PATH
}


def capability_rx(fmt: str) -> str:
    """A regex of one `CAPABILITY_LINES` entry: its literal text, each field any text."""
    import string
    rx = ""
    for lit, field, _spec, _conv in string.Formatter().parse(fmt):
        rx += re.escape(lit) + ("" if field is None else "(.+?)")
    return rx + "$"


def capability_hits(fmt: str, text: str, token: str) -> "list[str]":
    """Every printed instance of the table line `fmt` in `text` that holds `token`."""
    return [m.group(0) for m in re.finditer(capability_rx(fmt), text, re.M)
            if token in m.group(0)]


@pytest.mark.parametrize("cls", list(_CAPABILITY_PLANTS))
def test_every_capability_hint_works(cls):
    """CF2 R3 (D2 `CAPABILITY_LINES`, D5): each class of the capability table planted, printed
    by `rmx install-hooks --check`, and its routes followed as printed. The plants: an older
    hook runtime without `handoff nudge` (cli-command) or without `--event check`
    (cli-option); an agent listing `mcp__rmx__focus_note` with the deploy mod enabled and its
    schema without that verb (tool-unserved); an agent listing mod tools and no settings scope
    naming the mod (mod-off); no `rmx` on the hook PATH (runtime-unknown).
    HEAD: `ModuleNotFoundError: No module named 'refmatrix.capabilities'`."""
    from refmatrix import capabilities

    assert set(_CAPABILITY_PLANTS) == set(capabilities.CAPABILITY_LINES), (
        f"a capability class with no plant, or a plant with no class: "
        f"{sorted(set(_CAPABILITY_PLANTS) ^ set(capabilities.CAPABILITY_LINES))}")
    fmt = capabilities.CAPABILITY_LINES[cls]
    token = _CAPABILITY_PLANTS[cls]
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r3")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    extra = {}
    if cls == "cli-command":
        iu.older_rmx(home, commands=("handoff nudge",))
    elif cls == "cli-option":
        iu.older_rmx(home, choices=(("handoff agent", "--event", "check"),))
    elif cls in ("tool-unserved", "mod-off"):
        iu.cf2_mod_home(home, drop_verbs=("rmx_focus_note",) if cls == "tool-unserved" else ())
        if cls == "tool-unserved":
            en = iu.cf2_rmx(root, home, "mod", "enable")
            assert en.returncode == 0, iu.out_of(en)[-800:]
        d = proj / ".claude" / "agents"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{AGENT_CHECK_TYPE}.md").write_text(
            _agent_def(_DEF_UNSERVED if cls == "tool-unserved" else _DEF_MCP_LIST),
            encoding="utf-8")
    else:
        extra = {"PATH": "/usr/bin:/bin"}
    r = iu.cf2_rmx(root, home, "install-hooks", "--check", **extra)
    out = iu.out_of(r)
    hits = capability_hits(fmt, out, token)
    assert hits, (f"[{cls}] `install-hooks --check` does not print the table's line holding "
                  f"{token!r} (exit {r.returncode}):\n{out[-2500:]}")
    routes = re.findall(r"`(rmx [^`{}]+)`", fmt)
    assert routes, f"[{cls}] the table's line names no rmx route: {fmt!r}"
    for route in routes:
        rr = iu.cf2_rmx(root, home, *route.split()[1:], **extra)
        rout = iu.out_of(rr)
        if route == "rmx install-hooks --check":
            assert rr.returncode == 1 and capability_hits(fmt, rout, token), (
                f"[{cls}] `{route}` as printed does not exit 1 naming the same miss "
                f"(exit {rr.returncode}):\n{rout[-2500:]}")
        elif route == "rmx mod enable":
            assert rr.returncode == 0, f"[{cls}] `{route}` exited {rr.returncode}: {rout[-800:]}"
            after = iu.out_of(iu.cf2_rmx(root, home, "install-hooks", "--check", **extra))
            left = [ln for c in ("mod-off", "tool-unserved")
                    for ln in capability_hits(capabilities.CAPABILITY_LINES[c], after, "")]
            assert not left, f"[{cls}] after `{route}` the agent leg still says: {left}"
        else:
            raise AssertionError(f"[{cls}] a route this test does not follow: `{route}`")


# ---- bsd-0900 B1 (bug-403): every counted producer is said at SessionStart ----------------------
#
# i1b3-r1-B3 coupled the SessionStart report to the `instructions` option ("whenever counting is
# on"), and the launch ledger then added two counted producers that render with the option off,
# so their failures were counted and never said. The census walks every command of the rendered
# block that appends to `hook_failures.jsonl` (`hooks._counted`'s row), under every option
# setting, and asks two things of each: a SessionStart entry that fires at `startup` runs the
# report on the SAME store, and the report names the producer's kind (the line each firing test
# matches: dispatcher, capture, agents). A new counted producer that bypasses the coupling, or a
# new kind the report would lump under another name (bsd-0900 M2: 0.89.1 said ledger rows as
# "dispatcher failed"), fails it.

_COUNTED_ROW_RE = re.compile(r">> '([^']+)/hook_failures\.jsonl'")
_COUNTED_KIND_RE = re.compile(r'"kind": "([^"]+)"')
_REPORT_RE = re.compile(r"REFMATRIX_ROOT='([^']+)' rmx rules fire --event SessionStart")
# task 1k (L393-L396): the compaction producers' kind (PreCompact's bridge start, the nudge).
HANDOFF_FAILED_RE = re.compile(r"rmx handoff: (\d+) compaction hook failures? since (\S+) ")
# task 24.6 R8: the plumbing commands that masked their failure (scan-prompt, curator status, the
# PRIMER, the edit enqueue) are counted producers of kind `hook` (`hooks.HOOK_KIND`).
HOOK_FAILED_RE = re.compile(r"rmx hooks: (\d+) hook command failures? since (\S+) ")
_REPORTED_KINDS = {"dispatcher": iu.DISPATCH_FAILED_RE, "capture": iu.CAPTURE_FAILED_RE,
                   "agents": LEDGER_FAILED_RE, "handoff": HANDOFF_FAILED_RE,
                   "hook": HOOK_FAILED_RE}
# CF1 (0904-CF1, L458; spec D3): a prompt hook's stderr line, recorded as a `report` row, is said
# once as `rmx hook reports: N report(s) since <ts> (last: <command>: <line>), newest <ts>`.
HOOK_REPORTS_RE = re.compile(r"rmx hook reports: (\d+) reports?(?:\(s\))? since (\S+) ")
# Every kind a report can say, this release's included: `_said` reads it. `_REPORTED_KINDS` stays
# the counted producers' (a `report` row is not a `_counted` producer's).
_SAID_KINDS = {**_REPORTED_KINDS, "report": HOOK_REPORTS_RE}
_CENSUS_OPTIONS = {
    "off": dict(instructions=None),
    "off-no-memory-hooks": dict(instructions=None, memory_hooks=False),
    "empty": dict(instructions=()),
    **{f"only-{ev}": dict(instructions=(ev,)) for ev in iu.DISPATCH_EVENTS},
    "all": dict(instructions=iu.DISPATCH_EVENTS),
}


def _counted_producers(hooks: dict) -> "list[tuple[str, str, str]]":
    """(hook event, kind, store) of every command of `hooks` that counts its failure."""
    out = []
    for ev, entries in hooks.items():
        for e in entries:
            for hk in e.get("hooks", []):
                c = hk.get("command", "")
                m = _COUNTED_ROW_RE.search(c)
                if m:
                    out += [(ev, k, m.group(1)) for k in (_COUNTED_KIND_RE.findall(c) or ["?"])]
    return out


def _unreported_counted(hooks: dict) -> "list[str]":
    """`<event>: <kind> (<why>)` for every counted producer no SessionStart report says."""
    reports = {m.group(1) for e in hooks.get("SessionStart", [])
               if iu.matches(e.get("matcher"), "startup") for hk in e.get("hooks", [])
               for m in [_REPORT_RE.search(hk.get("command", ""))] if m}
    out = []
    for ev, kind, store in _counted_producers(hooks):
        if store not in reports:
            out.append(f"{ev}: {kind} (no SessionStart report on {store})")
        elif kind not in _REPORTED_KINDS:
            out.append(f"{ev}: {kind} (the report names no such kind)")
    return out


def test_every_counted_producer_is_reported_at_session_start():
    """bsd-0900 B1 (bug-403), the class: under every `instructions` setting (absent, empty, each
    event alone, all, and absent with the memory hooks off) the rendered block's counted
    producers are each said by a SessionStart report on their store, under their own kind. The
    census is seen to fire on two planted bypasses: the report entry dropped from a render, and
    a counted producer of a kind the report does not name.
    4cb2d13a: with the option absent or empty, the ledger's PostToolUse and SubagentStop
    producers have no SessionStart report."""
    from refmatrix import hooks as hooks_mod
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]

    planted = iu.render_hooks(proj, instructions=iu.DISPATCH_EVENTS)
    planted["SessionStart"] = [e for e in planted.get("SessionStart", [])
                               if not any(_REPORT_RE.search(hk.get("command", ""))
                                          for hk in e.get("hooks", []))]
    kinds = {k for _ev, k, _s in _counted_producers(planted)}
    assert kinds >= {"dispatcher", "capture", "agents"}, f"the census walks too little: {kinds}"
    missed = _unreported_counted(planted)
    assert len(missed) == len(_counted_producers(planted)), (
        f"the census passed a render with no report entry: {missed}")
    planted = iu.render_hooks(proj, instructions=iu.DISPATCH_EVENTS)
    planted.setdefault("PostToolUse", []).append({"hooks": [{"type": "command", "command": (
        hooks_mod._counted("true", root, hook="planted", kind="planted"))}]})
    assert _unreported_counted(planted) == [
        "PostToolUse: planted (the report names no such kind)"], _unreported_counted(planted)

    misses = {}
    for name, kw in _CENSUS_OPTIONS.items():
        hooks = iu.render_hooks(proj, **kw)
        assert ("PostToolUse", "agents", str(root)) in _counted_producers(hooks), (name, hooks)
        missed = _unreported_counted(hooks)
        if missed:
            misses[name] = missed
    assert not misses, f"counted producers no SessionStart report says, by option: {misses}"


# ---- CF1 (0904-CF1, L429 / L458; spec D6): no prompt hook command drops its stderr ---------------
#
# The class (bug-256, bug-268, 0904-B2): a prompt hook command whose stderr is discarded, with a
# line added under it later, reports to nobody. The rule is held at the COMMAND, so a new line
# cannot dodge it: every `rmx` command a rendered UserPromptSubmit entry runs is `_counted` (its
# sink is in the command), or REPORTED (`hook_reports.REPORTED`: its click callback carries
# `__rmx_hook_reports__ == <command>`), or on the named exempt list, whether or not its stderr is
# masked (L460: Claude Code keeps a hook's exit-0 stderr from the model either way). A render that holds a REPORTED command also renders the SessionStart report entry. The
# census walks every option setting, as the counted-producer census does.

_RMX_CMD_RE = re.compile(r"(?<![\w./-])rmx ([a-z][a-z-]*(?: [a-z][a-z-]*)?)")


def _prompt_exempt(name: str, segment: str) -> bool:
    """The one command the spec names as exempt: `focus hook --event input` is I1.b3's counted
    capture. (`curator status` was exempt as stdout-only until 24.6 R8 / bug-534: it prints its
    spool warnings on stderr, so it is REPORTED now.)"""
    return name == "focus hook" and "--event input" in segment


def _hook_report_mark(name: str) -> "str | None":
    """`__rmx_hook_reports__` of the click callback of `rmx <name>` (None: unmarked), or a
    sentence saying the name is no command."""
    import click

    from refmatrix.cli import main
    cmd, ctx = main, click.Context(main)
    for part in name.split():
        cmd = cmd.get_command(ctx, part) if isinstance(cmd, click.Group) else None
        if cmd is None:
            return f"<no such command: rmx {name}>"
    return getattr(cmd.callback, "__rmx_hook_reports__", None)


def _prompt_stderr_problems(hooks: dict, reported: "tuple[str, ...]") -> "list[str]":
    """What breaks the rule in a rendered block's UserPromptSubmit entries, one line each."""
    out = []
    holds_reported = False
    for e in hooks.get("UserPromptSubmit", []):
        for hk in e.get("hooks", []):
            cmd = hk.get("command", "")
            counted = bool(_COUNTED_ROW_RE.search(cmd))
            for m in _RMX_CMD_RE.finditer(cmd):
                name = m.group(1)
                seg = re.split(r";|\|\||&&|\n", cmd[m.end():], maxsplit=1)[0]
                if any(name.startswith(x) for x in reported):
                    holds_reported = True
                    mark = _hook_report_mark(name)
                    if mark != name:
                        out.append(f"{name}: REPORTED but its callback carries the mark {mark!r}")
                elif counted or _prompt_exempt(name, seg):
                    continue
                else:
                    out.append(f"{name}: the command is neither counted, REPORTED nor exempt")
    reports = {m.group(1) for e in hooks.get("SessionStart", [])
               if iu.matches(e.get("matcher"), "startup") for hk in e.get("hooks", [])
               for m in [_REPORT_RE.search(hk.get("command", ""))] if m}
    if holds_reported and not reports:
        out.append("a REPORTED command renders no SessionStart report entry")
    return sorted(set(out))


def test_every_prompt_hook_command_keeps_its_stderr():
    """CF1 R5 (D6, amended by L460): under every option setting of the census, every `rmx`
    command of a rendered UserPromptSubmit entry is counted, REPORTED (its callback marked) or
    exempt, masked or not, and a render with a REPORTED command renders the SessionStart report
    entry. The walk sees the generated scan-prompt, memory-recall and handoff-remind commands,
    and fires on four planted breaks: `rmx planted 2>/dev/null || true` and `rmx unmasked` (no
    redirect) added to the render; a REPORTED name whose callback has no mark; the report entry
    dropped from a render.
    HEAD: `ModuleNotFoundError: No module named 'refmatrix.hook_reports'`."""
    from refmatrix.hook_reports import REPORTED

    assert set(REPORTED) == {"scan-prompt", "memory recall", "handoff remind",
                             "curator status"}, REPORTED
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]

    base = iu.render_hooks(proj, instructions=iu.DISPATCH_EVENTS)
    seen = {m.group(1) for e in base["UserPromptSubmit"] for hk in e["hooks"]
            for m in _RMX_CMD_RE.finditer(hk["command"])}
    assert {"scan-prompt", "memory recall", "handoff remind", "curator status"} <= seen, (
        f"the walk sees too little of the UserPromptSubmit commands: {sorted(seen)}")
    assert _prompt_stderr_problems(base, REPORTED) == [], _prompt_stderr_problems(base, REPORTED)

    planted = iu.render_hooks(proj, instructions=iu.DISPATCH_EVENTS)
    planted["UserPromptSubmit"].append({"hooks": [{"type": "command", "command": (
        'export RMX_INVOCATION_SOURCE=hook; rmx planted 2>/dev/null || true')}]})
    planted["UserPromptSubmit"].append({"hooks": [{"type": "command", "command": (
        'export RMX_INVOCATION_SOURCE=hook; rmx unmasked || true')}]})
    got = _prompt_stderr_problems(planted, REPORTED)
    assert got == ["planted: the command is neither counted, REPORTED nor exempt",
                   "unmasked: the command is neither counted, REPORTED nor exempt"], (
        f"the walk passed an uncounted, unmarked command (masked or not): {got}")

    # a REPORTED name whose callback has no mark: `focus hook` is a real command, unmarked
    got = _prompt_stderr_problems(base, (*REPORTED, "focus hook"))
    assert got == ["focus hook: REPORTED but its callback carries the mark None"], got

    dropped = iu.render_hooks(proj, instructions=iu.DISPATCH_EVENTS)
    dropped["SessionStart"] = [e for e in dropped.get("SessionStart", [])
                               if not any(_REPORT_RE.search(hk.get("command", ""))
                                          for hk in e.get("hooks", []))]
    got = _prompt_stderr_problems(dropped, REPORTED)
    assert got == ["a REPORTED command renders no SessionStart report entry"], got

    misses = {}
    for name, kw in _CENSUS_OPTIONS.items():
        hooks = iu.render_hooks(proj, **kw)
        found = _prompt_stderr_problems(hooks, REPORTED)
        if found:
            misses[name] = found
    assert not misses, f"prompt hook commands that drop stderr, by option: {misses}"


# bsd-0900 M2: a row is said once, whatever release said it. (rows in the file as (kind, event),
# the report state an earlier report left, {kind: N} the next report says).
_SAID_ONCE_CASES = {
    # 0.89.1 split the rows into `capture` and everything else: it said 3 ledger rows as
    # "dispatcher failed 3 times" and kept {dispatcher: 3}
    "after-0.89.1": ([("agents", "launch")] * 3,
                     {"capture": 0, "dispatcher": 3, "unreadable": 0}, {}),
    # this release said 3 rows, then a rollback to 0.89.1 said 2 more ledger rows as dispatcher
    # failures and kept the keys it does not know
    "rollback-to-0.89.1": ([("dispatcher", None)] + [("agents", "launch")] * 4,
                           {"agents": 2, "capture": 0, "dispatcher": 5, "rows": 3,
                            "unreadable": 0}, {}),
    # the class holds fewer rows than the state says were said (a state copied from another
    # store, a hand edit, a rollback). Task 33.2 D6 point 4 (the clamp, shared with CF2): nothing
    # is said again and `said_total` is reset; the old "file was cut: count from its start"
    # reset said rows again after every rotation (bug-333), so it goes (RED red-332, Q1 = a)
    "cut": ([("agents", "stop")] * 2,
            {"agents": 5, "capture": 0, "dispatcher": 0, "rows": 5, "unreadable": 0},
            {}),
    # CF1 (bug-528, L458 Q206 = a): rows of EVERY kind this release knows, and the state this
    # release's report keeps (`rows` is their sum): nothing is said again. `_said_rows` left out
    # `handoff`, so on the live file (258 rows, 70 `handoff`) each SessionStart said 175 rows
    # again. The new row is a `report` (CF1's kind), said once as `report`.
    "every-kind": ([("dispatcher", None)] * 2 + [("capture", "tool"), ("agents", "launch")]
                   + [("handoff", "PreCompact")] * 3 + [("report", "UserPromptSubmit")],
                   {"agents": 1, "capture": 1, "dispatcher": 2, "handoff": 3, "report": 1,
                    "rows": 8, "unreadable": 0}, {},
                   ("report", "UserPromptSubmit")),
}


def _failure_row(kind: str, event: "str | None", ts: int) -> dict:
    """A row of `kind`. Its cause is not one of click's usage-error lines: since CF2 (task-cf2
    D4, Q-d) a usage-error row reads `skew` at report time and is said in the capability line,
    not under its written kind, which these cases count (CF2 R4 holds the skew rows)."""
    hook = {"agents": f"handoff agent {event}", "report": "scan-prompt"}.get(kind, "rules fire x")
    row = {"ts": ts, "hook": hook, "kind": kind, "exit": 2,
           "stderr": "Error: the ledger row could not be written."}
    if event:
        row["event"] = event
    return row


def _said(out: str) -> "dict[str, int]":
    return {k: sum(int(m[0]) for m in rx.findall(out))
            for k, rx in _SAID_KINDS.items() if rx.search(out)}


@pytest.mark.parametrize("case", list(_SAID_ONCE_CASES))
def test_a_failure_row_is_said_once_across_releases(case):
    """bsd-0900 M2 (AC-B1a: "check failure_report's reset so one row is not said twice"). The
    report state an earlier release left decides which rows were said: 0.89.1 said ledger rows
    as dispatcher failures, so its counts are per ITS split, and the next report must not say
    them again under the ledger's name (nor reset the dispatcher count and say the rest again).
    A file cut below the count is still read from its start. Then one new ledger row is said
    once. Through the generated SessionStart report entry.
    4cb2d13a: `after-0.89.1` says the 3 ledger rows again; `rollback-to-0.89.1` says 1 dispatcher
    and 2 ledger rows again.
    CF1 R4: `every-kind` holds rows of all five kinds and this release's state, and says
    nothing; its one new row is a `report` and is said once as `report`. HEAD: `every-kind:
    rows said again` (`_said_rows` leaves out `handoff`; `report` reads as the dispatcher's)."""
    from refmatrix import instructions
    rows, state, want, *more = _SAID_ONCE_CASES[case]
    new_kind, new_event = more[0] if more else ("agents", "launch")
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    hooks = iu.dispatch_hooks(proj)
    path = root / instructions.HOOK_FAILURES_REL
    path.write_text("".join(json.dumps(_failure_row(k, ev, 1764140000 + i)) + "\n"
                            for i, (k, ev) in enumerate(rows)), encoding="utf-8")
    (root / instructions.FAILURES_REPORTED_REL).write_text(json.dumps(state) + "\n",
                                                           encoding="utf-8")
    out1, _res = iu.session_report(root, hooks, proj, "saidonce01")
    assert _said(out1) == want, f"{case}: rows said again, or a cut file not read: {out1!r}"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(_failure_row(new_kind, new_event, 1764149999)) + "\n")
    out2, _res = iu.session_report(root, hooks, proj, "saidonce01")
    assert _said(out2) == {new_kind: 1}, f"{case}: one new row, said {out2!r}"


# ---- CF2 R4 (D4, D4b): the hook runtime says a missing capability once, with its calls ---------
#
# At SessionStart the hook runtime itself runs the generated report entry, so it checks the
# project's installed config against its own manifest and says each miss ONCE per change, with
# the calls rejected since (one counted line, never a failure of the hook's own kind). A row is
# `skew` when its stderr is one of click's usage-error lines (`instructions.USAGE_ERROR_RE`, read
# at report time); our own exit 2 (`focus_cmds`' `SystemExit(2)`) is not.

_REJECTED_RE = re.compile(r"(\d+) call(?:s|\(s\))? rejected")
# click 8.3's UsageError family, as `_counted` stores the last stderr line (D4's list)
_USAGE_FORMS = (
    ("handoff", "handoff nudge", "UserPromptSubmit", "Error: No such command 'nudge'."),
    ("hook", "scan-prompt", None, "Error: No such option: --composite-every"),
    ("agents", "handoff agent check", "check",
     "Error: Invalid value for '--event': 'check' is not one of 'launch', 'stop'."),
    ("capture", "capture tool-pre", "tool-pre", "Error: Missing option '--event'."),
    ("dispatcher", "rules fire SessionStart", None, "Error: Missing argument 'NAME'."),
    ("handoff", "precompact-bridge", "PreCompact", "Error: Missing parameter: name"),
    ("hook", "curator status", None, "Error: Got unexpected extra argument (planted)"),
)
# our own exit 2: the session resolver's refusal (`focus_cmds._resolve_stm_session_source`)
_OWN_EXIT_2 = ("capture", "capture input", "input",
               "rmx: no session to write to: CLAUDE_CODE_SESSION_ID is unset")
_R4_CASES = ["counted-nudge", "masked", "forms", "state-0.93"]


def _rejected(line: str) -> "int | None":
    m = _REJECTED_RE.search(line)
    return int(m.group(1)) if m else None


def _row(kind: str, hook: str, event: "str | None", stderr: str, ts: int) -> dict:
    """A `hook_failures.jsonl` row as `hooks._counted` writes it."""
    row = {"ts": ts, "hook": hook, "kind": kind, "exit": 2, "stderr": stderr}
    if event:
        row["event"] = event
    return row


@pytest.mark.parametrize("case", _R4_CASES)
def test_session_start_says_a_missing_command_once_with_its_calls(case):
    """CF2 R4 (D4; D4b's position rule). `counted-nudge`: the older hook runtime lacks
    `handoff nudge`; the generated UserPromptSubmit entry runs 3 times (3 counted rows), then the
    generated SessionStart entry on the same runtime says ONE line naming `handoff nudge` with
    3 calls rejected, and no `rmx handoff: 3 compaction hook failures`; a second SessionStart
    says nothing; one more call is said with 1. `masked`: the option-off render's capture
    `tool-pre` is masked and the runtime lacks the `tool-pre` choice: no row, and the line is
    still said, with no call counted. `forms`: one row of each usage-error form (as `_counted`
    writes them, kinds mixed) and one `SystemExit(2)` row: the forms are said as calls rejected,
    7, the `SystemExit(2)` row as its own kind. `state-0.93`: a 0.93 report state that already
    said 112 usage-error rows under `handoff` and `agents`: nothing is said again, and the
    stored counts are rewritten under the new kinds (`skew` 112, sum = `rows`).
    HEAD: `rmx handoff: 3 compaction hook failures` is said and no capability line."""
    from refmatrix import instructions
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r4")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    hooks = iu.settings_hooks(proj)
    env = iu.cf2_env(root, home)
    sess = "cf2r4" + re.sub(r"[^a-z0-9]", "", case)
    fails = root / instructions.HOOK_FAILURES_REL

    def report() -> str:
        out, _res = iu.session_report(root, hooks, proj, sess, env=env)
        return out

    if case == "counted-nudge":
        iu.older_rmx(home, commands=("handoff nudge",))
        cmd = iu.the_command(hooks, "UserPromptSubmit", "handoff nudge")
        env_in = iu.envelope(proj, "UserPromptSubmit", sess, prompt="cf2 r4")

        def call() -> None:
            rr = iu.run_entry(cmd, root, env_in, env=env)
            assert rr.returncode == 0, (rr.returncode, rr.stderr.decode()[-600:])

        for _ in range(3):
            call()
        rows = iu.failure_rows(root)
        assert len(rows) == 3 and all("No such command" in str(x.get("stderr")) for x in rows), (
            f"fixture: the older runtime did not reject 3 counted calls: {rows}")
        out1 = report()
        named = [ln for ln in out1.splitlines() if "handoff nudge" in ln]
        assert len(named) == 1 and _rejected(named[0]) == 3, (
            f"want ONE line naming `handoff nudge` with 3 calls rejected: {out1!r}")
        assert not HANDOFF_FAILED_RE.search(out1), (
            f"the rejected calls were said as compaction hook failures: {out1!r}")
        out2 = report()
        assert "handoff nudge" not in out2 and not _REJECTED_RE.search(out2) \
            and _said(out2) == {}, f"the second SessionStart said it again: {out2!r}"
        call()
        out3 = report()
        named = [ln for ln in out3.splitlines() if "handoff nudge" in ln]
        assert len(named) == 1 and _rejected(named[0]) == 1, (
            f"one more rejected call is not said once with 1: {out3!r}")
        return
    if case == "masked":
        iu.older_rmx(home, choices=(("focus hook", "--event", "tool-pre"),))
        cmd = iu.the_command(hooks, "PreToolUse", "focus hook --event tool-pre")
        assert "2>/dev/null || true" in cmd, f"fixture: the capture is not masked: {cmd}"
        rr = iu.run_entry(cmd, root, iu.bash_env(proj, sess, "ls"), env=env)
        assert rr.returncode == 0 and iu.failure_rows(root) == [], (
            f"fixture: a masked call wrote a row: {iu.failure_rows(root)}")
        out1 = report()
        named = [ln for ln in out1.splitlines() if "tool-pre" in ln]
        assert len(named) == 1 and _rejected(named[0]) in (None, 0), (
            f"want ONE line naming the masked `focus hook --event tool-pre`, no call counted: "
            f"{out1!r}")
        out2 = report()
        assert "tool-pre" not in out2, f"the second SessionStart said it again: {out2!r}"
        return
    if case == "forms":
        rows = [_row(*f, 1764200000 + i) for i, f in enumerate(_USAGE_FORMS)]
        rows.append(_row(*_OWN_EXIT_2, 1764200100))
        fails.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
        out1 = report()
        rej = [ln for ln in out1.splitlines() if _REJECTED_RE.search(ln)]
        assert len(rej) == 1 and _rejected(rej[0]) == len(_USAGE_FORMS), (
            f"want ONE line saying {len(_USAGE_FORMS)} calls rejected as usage errors: "
            f"{out1!r}")
        assert _said(out1) == {"capture": 1}, (
            f"a usage-error row said under its kind, or the SystemExit(2) row not said as its "
            f"own: {out1!r}")
        return
    # state-0.93: bug-492's live shape, the rows a 0.93 report already said
    rows = ([_row("handoff", "handoff nudge", "UserPromptSubmit",
                  "Error: No such command 'nudge'.", 1764100000 + i) for i in range(70)]
            + [_row("agents", "handoff agent check", "check",
                    "Error: Invalid value for '--event': 'check' is not one of 'launch', "
                    "'stop'.", 1764100100 + i) for i in range(42)])
    fails.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    state = {"agents": 42, "capture": 0, "dispatcher": 0, "handoff": 70, "hook": 0,
             "report": 0, "rows": 112, "unreadable": 0}
    (root / instructions.FAILURES_REPORTED_REL).write_text(json.dumps(state) + "\n",
                                                           encoding="utf-8")
    out1 = report()
    assert not _REJECTED_RE.search(out1) and _said(out1) == {}, (
        f"rows a 0.93 report said were said again: {out1!r}")
    st = json.loads((root / instructions.FAILURES_REPORTED_REL).read_text(encoding="utf-8"))
    counts = {k: st.get(k) for k in instructions.FAILURE_KINDS}
    assert st.get("skew") == 112 and st.get("handoff") == 0 and st.get("agents") == 0 \
        and st.get("rows") == 112 \
        and sum(v for v in counts.values() if isinstance(v, int)) == 112, (
            f"the stored counts are not rewritten under the new kinds: {st}")
    with fails.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(_row("agents", "handoff agent check", "check",
                                 "Error: No such option: --event", 1764109999)) + "\n")
    out2 = report()
    rej = [ln for ln in out2.splitlines() if _REJECTED_RE.search(ln)]
    assert len(rej) == 1 and _rejected(rej[0]) == 1 and _said(out2) == {}, (
        f"one new usage-error row is not said once as 1 call rejected: {out2!r}")


# ---- task-H1.c3 AC-22 (#d14): `practice: none` at SessionStart ------------------------------

S22 = "h1c3none01"
# Since bsd-0900 B1 (`fbc1ad46`) the report entry (`rules fire --event SessionStart`, no matcher)
# renders beside every counted producer, and the launch ledger's entries always render: every
# project whose Claude hook block is managed announces the line, the `instructions` option off
# included. The one render that does not is a project with no rmx block (`--no-claude`).
_NOT_ANNOUNCED = ("no-claude",)
# Amendment 2 (ruling (d)): `rules_fire`'s SessionStart branch (`cli/admin_cmds.py`, after
# 29.5's move) calls `instructions.practice_lines(root, raw)`.
_NONE_CASES = ["startup", "resume", "compact", "clear", "active-startup", "pretooluse-only",
               "option-off", "no-claude", "stale-flags", "no-key"]


@pytest.mark.parametrize("source", _NONE_CASES)
def test_practice_none_line(source):
    """AC-22, AC-29 (#d14; bsd-h1c3-early S2). A composed project with `practices: []`: every
    rendered SessionStart command is fired. On `startup` and `resume` ONE `practice: none` line
    prints when a rendered command announces it, none on `compact` or `clear` (M21); with a
    practice active, never. The line prints iff neither `--apply` nor `--check` says it is
    "not announced", judged on the rendered config, never on the option list:
    `pretooluse-only` and `option-off` render the report entry (announced: the line prints);
    `no-claude` renders no rmx block (both say not announced, nothing prints). `stale-flags`
    (compiled with tdd, the flags set to `[]` with no `--apply`) and `no-key` (a compiled file
    with no `practices` key): no line."""
    root, proj = iu.sandbox()
    iu.compose_flags(proj, practices=["tdd"] if source in ("active-startup", "stale-flags")
                     else [])
    if source == "option-off":
        r = iu.rmx(root, *iu.APPLY_ARGS, timeout=180)
    elif source == "no-claude":
        r = iu.rmx(root, *iu.APPLY_ARGS, "--no-claude", timeout=180)
    else:
        events = "PreToolUse" if source == "pretooluse-only" else ",".join(iu.DISPATCH_EVENTS)
        r = iu.rmx(root, *iu.APPLY_ARGS, "--instructions", events, timeout=180)
    out = iu.out_of(r)
    assert r.returncode == 0, out[-2000:]
    if source == "stale-flags":
        iu.compose_flags(proj, practices=[])
    if source == "no-key":
        cp = proj / iu.COMPILED
        doc = json.loads(cp.read_text())
        doc.pop("practices", None)
        cp.write_text(json.dumps(doc))
    cout = iu.out_of(iu.check(root, timeout=120))
    said = [t for t in (out, cout) if iu.lines_with(t, iu.PRACTICE_NONE, "not announced")]
    fired = "startup" if source in ("active-startup", "pretooluse-only", "option-off",
                                    "no-claude", "stale-flags", "no-key") else source
    # `--no-claude` writes no settings.json: no rmx hook runs at all
    hooks = (iu.settings_hooks(proj) if (proj / ".claude" / "settings.json").is_file()
             else {})
    all_out = ""
    for e in hooks.get("SessionStart", []):
        if not iu.matches(e.get("matcher"), fired):
            continue
        for hk in e.get("hooks", []):
            if "rules fire" in hk.get("command", ""):
                rr = iu.run_entry(hk["command"], root, iu.session_start_env(proj, S22, fired),
                                  timeout=120)
                all_out += rr.stdout.decode("utf-8", "replace")
    lines = [ln for ln in all_out.splitlines() if iu.PRACTICE_NONE in ln]
    if source in _NOT_ANNOUNCED:
        assert len(said) == 2, (f"D14: --apply and --check do not both say not announced:\n"
                                f"{out}\n{cout}")
    else:
        assert not said, (f"D14: `not announced` said though a rendered command announces it:"
                          f"\n{out}\n{cout}")
    # AC-29: the line prints iff it is announced, where it applies (`practices: []` with the
    # key, fired on startup or resume)
    applies = source in ("startup", "resume", "pretooluse-only", "option-off", "no-claude")
    if applies and not said:
        assert len(lines) == 1, f"D14: want one `{iu.PRACTICE_NONE}` line on {fired}: {all_out!r}"
    else:
        assert not lines, f"D14: a `{iu.PRACTICE_NONE}` line for {source}: {lines!r}"


# ---- folded from test_bug118_optional_hook_exit.py: bug-118: the generated cat-herder BLOCKING hooks never blocked. 

SCRIPTS = ("enforce-test-to-file.sh", "enforce-rmx-grep.sh", "adr-gate.sh")


def _script_cmds(block):
    out = {}
    for _, _, c in _cmds(block):
        for n in SCRIPTS:
            if f".claude/hooks/{n}" in c:
                out[n] = c
    return out


def _run(cmd: str, proj: Path) -> int:
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(proj)}
    return subprocess.run(["/bin/bash", "-c", cmd], env=env, cwd=str(proj),
                          capture_output=True, timeout=30).returncode


def _stub(proj: Path, name: str, code: int) -> None:
    hd = proj / ".claude" / "hooks"
    hd.mkdir(parents=True, exist_ok=True)
    p = hd / name
    p.write_text(f"#!/bin/sh\necho blocked-by-{name} >&2\nexit {code}\n")
    p.chmod(0o755)


@pytest.mark.parametrize("name", SCRIPTS)
def test_generated_hook_propagates_the_scripts_exit_2(tmp_path, name):
    proj = _project(tmp_path)
    _stub(proj, name, 2)
    block = _claude_hook_block(proj / ".refmatrix", project_root=proj, enforce=True)
    cmds = _script_cmds(block)
    assert name in cmds, cmds
    assert _run(cmds[name], proj) == 2, cmds[name]


@pytest.mark.parametrize("name", SCRIPTS)
def test_generated_hook_exits_0_when_the_script_is_absent(tmp_path, name):
    proj = _project(tmp_path)                          # no .claude/hooks at all
    block = _claude_hook_block(proj / ".refmatrix", project_root=proj, enforce=True)
    assert _run(_script_cmds(block)[name], proj) == 0


@pytest.mark.parametrize("name", SCRIPTS)
def test_generated_hook_exits_0_when_the_script_passes(tmp_path, name):
    proj = _project(tmp_path)
    _stub(proj, name, 0)
    block = _claude_hook_block(proj / ".refmatrix", project_root=proj, enforce=True)
    assert _run(_script_cmds(block)[name], proj) == 0


def test_no_generated_command_swallows_a_project_hooks_exit(tmp_path):
    proj = _project(tmp_path)
    block = _claude_hook_block(proj / ".refmatrix", project_root=proj, enforce=True)
    for ev, _, c in _cmds(block):
        if "$CLAUDE_PROJECT_DIR" in c:
            assert "|| true" not in c, f"{ev}: swallowed project-hook exit: {c}"


def test_one_helper_renders_every_optional_project_hook():
    """AST check against bypass: the only string literal in hooks.py that
    names a `$CLAUDE_PROJECT_DIR/.claude/hooks/` path lives inside
    `_optional_project_hook`. A second hand-rendered site fails here."""
    src = Path(hooks_mod.__file__).read_text()
    tree = ast.parse(src)
    helper = [n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_optional_project_hook"]
    assert len(helper) == 1, "hooks._optional_project_hook must exist exactly once"
    inside = {id(n) for n in ast.walk(helper[0])}
    stray = [(n.lineno, n.value) for n in ast.walk(tree)
             if isinstance(n, ast.Constant) and isinstance(n.value, str)
             and "$CLAUDE_PROJECT_DIR/.claude/hooks" in n.value and id(n) not in inside]
    assert not stray, f"optional project hook rendered outside the helper: {stray}"


def test_helper_rendering_is_if_then_fi():
    c = hooks_mod._optional_project_hook("x.sh")
    assert c == ('if [ -x "$CLAUDE_PROJECT_DIR/.claude/hooks/x.sh" ]; '
                 'then "$CLAUDE_PROJECT_DIR/.claude/hooks/x.sh"; fi')


# ---- ch-bsd r2 d-1: enforce-rmx-grep with the learn.off stand-down ----------

def _grep_hook_exit(proj: Path, home: Path, command: str) -> int:
    """Run the GENERATED PreToolUse command for enforce-rmx-grep against this
    repo's real script, as Claude Code would: CLAUDE_PROJECT_DIR = the repo,
    the tool input on stdin. `rmx` must be resolvable for the script to act
    at all, so a stub that is never executed sits on PATH."""
    import json
    block = _claude_hook_block(proj / ".refmatrix", project_root=proj, enforce=True)
    cmd = _script_cmds(block)["enforce-rmx-grep.sh"]
    stub = home / "bin"
    stub.mkdir(exist_ok=True)
    (stub / "rmx").write_text("#!/bin/sh\nexit 97\n")
    (stub / "rmx").chmod(0o755)
    env = {"PATH": f"{stub}:/usr/bin:/bin", "HOME": str(home), "CLAUDE_PROJECT_DIR": str(proj)}
    r = subprocess.run(["/bin/bash", "-c", cmd], env=env, cwd=str(proj), timeout=30,
                       input=json.dumps({"tool_input": {"command": command}}),
                       capture_output=True, text=True)
    return r.returncode


REPO = Path(__file__).resolve().parents[1]


def test_bare_corpus_grep_is_blocked_without_a_learn_off_marker(tmp_path):
    home = tmp_path / "home"
    (home / ".refmatrix").mkdir(parents=True)
    assert _grep_hook_exit(REPO, home, "grep -rn foo src") == 2


def test_bare_corpus_grep_passes_while_learn_off_is_set(tmp_path):
    """0611d2f (cherry-picked): the script stands down while the grep->graph
    loop is off — the generated command (bug-118, now able to block) and the
    script together exit 0 with a decoy `~/.refmatrix/learn.off` in a tmp HOME."""
    home = tmp_path / "home"
    (home / ".refmatrix").mkdir(parents=True)
    (home / ".refmatrix" / "learn.off").write_text("decoy marker (test)\n")
    assert _grep_hook_exit(REPO, home, "grep -rn foo src") == 0


# ---- bug-473: a failure line names its newest row's time -----------------------------------
#
# 2026-12-01: the session start after a /clear said "94 agent-ledger failures since
# 2026-11-30T02:28:19-08:00" and "70 compaction hook failures since ..." -- every row was from
# 11-30, before 0.90.x added `handoff agent` and `handoff nudge`, and nothing on the line said
# they had stopped. Each line now ends with the newest row it counts: `..., newest <ts>`.

@pytest.mark.parametrize("kind", list(_REPORTED_KINDS))
def test_a_failure_line_names_its_newest_row(kind):
    from refmatrix import instructions
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    hooks = iu.dispatch_hooks(proj)
    first, newest = 1764140000, 1764190000
    ev = {"agents": "stop", "capture": "tool"}.get(kind)
    rows = [_failure_row(kind, ev, first), _failure_row(kind, ev, first + 60),
            _failure_row(kind, ev, newest)]
    (root / instructions.HOOK_FAILURES_REL).write_text(
        "".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    out, _res = iu.session_report(root, hooks, proj, "newest473")
    lines = [ln for ln in out.splitlines() if _REPORTED_KINDS[kind].search(ln)]
    assert len(lines) == 1, f"{kind}: want one report line: {out!r}"
    assert _said(out) == {kind: 3}, out
    assert instructions.ledger_ts(first) in lines[0], lines[0]
    assert lines[0].rstrip().endswith(f"newest {instructions.ledger_ts(newest)}"), (
        f"bug-473: the {kind} line does not end with its newest row's time: {lines[0]!r}")


# ---- bug-474: no capture write goes through a fixed temp name ------------------------------
#
# 2026-12-01: 15 capture rows `FileNotFoundError: ... <session>.focus.json.tmp` in the dev store.
# S2's fix above gave the tool-pre inflight write a per-process temp name; the focus graph
# (`_save_graph`) and the input hook's pre-snapshot still write through one fixed name
# (`<file>.json.tmp`), so two parallel captures of one session take each other's temp file.
# Deterministic form: a directory planted at the fixed temp name of every json file the session
# has fails any write through that name; a per-process temp name never meets it. The lost update
# under the read-modify-write stays bug-332 and is not asserted here.

@pytest.mark.parametrize("event", iu.CAPTURE_EVENTS)
def test_no_capture_write_goes_through_a_fixed_temp_name(event):
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    caps = _capture_commands(iu.dispatch_hooks(proj))
    (_ev, cmd), = caps[event]
    env_in = _capture_envelope(proj, event)
    # The graph is saved when an event admits refs: the tool and say cases name some (the live
    # rows were `focus hook tool` captures of real work).
    if event == "tool":
        env_in = iu.bash_env(proj, S8, "grep -n alpha_beta_gamma src/refmatrix/parser_core.py",
                             event="PostToolUse")
    elif event == "say":
        (proj / "say-transcript.jsonl").write_text(json.dumps({"type": "assistant", "message": {
            "role": "assistant", "content": [{"type": "text", "text":
                "I read alpha_beta_gamma in src/refmatrix/parser_core.py and fixed "
                "parse_tokens_fast."}]}}) + "\n")
    # A session's focus graph starts at its first prompt: the input capture runs first, as in a
    # live session, then this event's own capture creates whatever else it writes.
    (_ev, in_cmd), = caps["input"]
    for c, e in ((in_cmd, _capture_envelope(proj, "input")), (cmd, env_in)):
        r = iu.run_entry(c, root, e, timeout=60)
        assert r.returncode == 0 and iu.failure_rows(root) == [], (
            f"a setup capture failed before the {event} case: {iu.failure_rows(root)}")
    stm = root / "stm"
    planted = []
    for p in sorted(stm.rglob("*.json")):
        t = p.with_name(p.name + ".tmp")
        t.mkdir()
        planted.append(t.name)
    assert planted, f"the {event} capture wrote no json file under {stm}"
    r = iu.run_entry(cmd, root, env_in, timeout=60)
    rows = iu.failure_rows(root)
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-600:])
    assert rows == [], (
        f"bug-474: a {event} capture wrote through a fixed temp name {planted}: "
        f"{[x.get('stderr') for x in rows][:2]}")


# ---- task 24.6 R8, AC-8 (red-246): one failure surface -------------------------------------------
#
# The generated entries that still mask (`scan-prompt ... 2>/dev/null || true`, both `curator status
# || true`, the PRIMER regeneration's `>/dev/null 2>&1 || true`, the edit enqueue's `( python3 -c ...
# 2>/dev/null || true )`) go through `hooks._counted` like the four capture commands; `curator
# status` joins CF1's REPORTED (bug-534). With the `instructions` option off the four capture
# commands keep their mask byte for byte (I1.b3 d9).

_MASK_RE = re.compile(r"2>/dev/null|\|\| true")
_RMX_AT_RE = re.compile(r"(?<![\w./'-])rmx ([a-z][a-z-]*)(?: ([a-z][a-z-]*))?")
_CENSUS_WITH_PRIMER = {name: {"primer": True, **kw} for name, kw in _CENSUS_OPTIONS.items()}


def _masked_rmx_commands(hooks: dict, *, capture_mask_allowed: bool) -> "list[str]":
    """`<event>: <rmx command>` of every `rmx` command of a rendered block whose own segment (up
    to the next `;`) carries `2>/dev/null` or `|| true`, the four capture commands left out when
    `capture_mask_allowed` (the option off). The edit enqueue is `sync --enqueue-only` (its `rmx`
    is a list item inside a `python3 -c` string, so it is read by its flag)."""
    two_word = ("focus", "curator", "rules", "memory", "handoff")
    out = []
    for event, entries in hooks.items():
        for e in entries:
            for hk in e.get("hooks", []):
                cmd = hk.get("command", "")
                if "--enqueue-only" in cmd and _MASK_RE.search(cmd):
                    out.append(f"{event}: sync --enqueue-only")
                for m in _RMX_AT_RE.finditer(cmd):
                    tail = cmd[m.end():]
                    if not _MASK_RE.search(re.split(r";", tail, maxsplit=1)[0]):
                        continue
                    name = (f"{m.group(1)} {m.group(2)}" if m.group(1) in two_word and m.group(2)
                            else m.group(1))
                    if (capture_mask_allowed and name == "focus hook"
                            and re.match(r" --event (?:input|tool-pre|tool|say) 2>/dev/null \|\| true\b",
                                         tail)):
                        continue
                    out.append(f"{event}: {name}")
    return sorted(out)


def test_no_generated_rmx_command_masks_outside_counted():
    """AC-8, R8 (L458's one failure surface): under every option setting of the census, no
    generated `rmx` command carries `2>/dev/null` or `|| true`, except the four capture commands
    with the `instructions` option off. The census fires on three planted breaks: an added
    `rmx planted 2>/dev/null || true`; a capture command masked while the option is ON; and (the
    control) a `_counted` command, which is not reported. HEAD: scan-prompt, `curator status` (2),
    the PRIMER and the edit enqueue are masked."""
    root, proj = iu.sandbox()
    iu.install_local(proj)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]

    planted = iu.render_hooks(proj, primer=True, instructions=iu.DISPATCH_EVENTS)
    planted["UserPromptSubmit"].append({"hooks": [{"type": "command", "command": (
        'export RMX_INVOCATION_SOURCE=hook; rmx planted 2>/dev/null || true')}]})
    assert "UserPromptSubmit: planted" in _masked_rmx_commands(planted, capture_mask_allowed=True)
    counted = iu.render_hooks(proj, primer=True, instructions=iu.DISPATCH_EVENTS)
    counted["PostToolUse"].append({"hooks": [{"type": "command", "command": hooks_mod._counted(
        "rmx planted", root, hook="planted", kind="capture")}]})
    assert not [m for m in _masked_rmx_commands(counted, capture_mask_allowed=True)
                if "planted" in m], "a `_counted` command was reported as masked"
    off = iu.render_hooks(proj, primer=True, instructions=None)
    assert any("focus hook" in m for m in _masked_rmx_commands(off, capture_mask_allowed=False)), (
        "the census cannot see the option-off capture masks it is told to allow")
    assert not any("focus hook" in m for m in _masked_rmx_commands(off, capture_mask_allowed=True))
    assert [m for m in _masked_rmx_commands(iu.render_hooks(proj, primer=True, instructions=("PreCompact",)),
                                            capture_mask_allowed=False) if "focus hook" in m] == [], (
        "an option with one event listed still masks a capture command")

    misses = {}
    for name, kw in _CENSUS_WITH_PRIMER.items():
        hooks = iu.render_hooks(proj, **kw)
        off_option = not kw.get("instructions")
        found = _masked_rmx_commands(hooks, capture_mask_allowed=off_option)
        if found:
            misses[name] = found
    assert not misses, f"masked outside _counted: {misses}"


def test_curator_status_is_reported():
    """AC-8, R8, bug-534: `rmx curator status` is a `hook_reports.REPORTED` command, so a warning
    it prints on stderr under the hook (a spool line it could not read) is recorded as a `report`
    row of `hook_failures.jsonl`, which the next SessionStart says. HEAD: it is not REPORTED
    (`CF1`'s census exempted it as stdout-only; `_counted` sees no exit-0 warning)."""
    import time
    import uuid

    from refmatrix import hook_reports
    assert "curator status" in hook_reports.REPORTED, hook_reports.REPORTED
    assert _hook_report_mark("curator status") == "curator status"
    root, proj = iu.sandbox()
    spool = root / "curator.spool"
    spool.mkdir(parents=True)
    (spool / f"{time.time_ns():020d}-{uuid.uuid4()}.jsonl").write_text(
        json.dumps({"ts": time.time(), "path": "/p/a.md", "reason": "fs-change"}) + "\n"
        + '{"ts": 1, "path": \n', encoding="utf-8")
    r = h.run_rmx(["curator", "status"], root=root, cwd=proj, RMX_INVOCATION_SOURCE="hook")
    assert r.returncode == 0, r.stderr[-800:]
    assert "rmx curator" in r.stderr, f"fixture: the bad spool line printed no warning: {r.stderr!r}"
    rows = [json.loads(ln) for ln in (root / "hook_failures.jsonl").read_text().splitlines()
            if ln.strip()] if (root / "hook_failures.jsonl").exists() else []
    got = [x for x in rows if x.get("kind") == "report" and "curator" in str(x.get("hook"))]
    assert got, f"no `report` row for `curator status` in hook_failures.jsonl: {rows}"


# ---- task 33.2 R15 (AC-15): the SessionStart entry's cost ---------------------------------------

def test_the_session_start_entry_stays_within_its_cost(monkeypatch):
    """AC-15 (spec `task-33.2-telemetry-retention.md` D3 "SessionStart cost"). On a store with
    three offered `cli.log` segments, a 10 MiB `hook_failures` segment and a `hook_failures`
    rollup of 1,000 rows, the median of 10 runs of the generated `rules fire --event
    SessionStart` command gains at most 300 B of stdout and 20 ms of wall time over the same
    store without 33.2's files (the segments, the rollups, `telemetry-retention.json`: what a
    release before 33.2 reads). The offers are made by a real daemon's tick at day 0 + 61;
    the two configurations run interleaved, each settled by one run first (its report state
    kept apart). CF2's capability check joins the same entry: whichever of 33.2 and CF2 merges
    second runs this with both and writes the figure into both specs."""
    import statistics
    from tests import telemetry_retention_support as T
    root, _proj = iu.sandbox()
    big = 10 * 1024 * T.KIB
    T.knobs(monkeypatch, seg=big, class_max=128 * 1024 * T.KIB)
    nxt = 0
    for seq in (1, 2, 3):
        nxt = T.fill(root / f"cli.log.{seq:06d}", "cli.log", nbytes=64 * T.KIB,
                     start_ts=T.DAY0 - (5 - seq) * T.DAY, first=nxt)
    T.fill(root / "cli.log", "cli.log", nbytes=8 * T.KIB, start_ts=T.NOW61 - 3600, first=nxt)
    hf = "hook_failures.jsonl"
    rows = [json.dumps(T.hook_row(T.NOW61 - 5 * T.DAY + k, k)) + "\n"
            for k in range(big // 120)]
    seg11 = root / f"{hf}.000011"
    with seg11.open("w", encoding="utf-8") as fh:
        while seg11.stat().st_size < big:
            fh.write("".join(rows[:2000]))
            fh.flush()
    with (root / f"{hf}.rollup.jsonl").open("w", encoding="utf-8") as fh:
        for k in range(1000):
            fh.write(json.dumps({"segment": f"{hf}.{1 + k // 100:06d}",
                                 "day": time.strftime("%Y-%m-%d",
                                                      time.localtime(T.DAY0 + (k % 100) * 3600)),
                                 "class": hf, "key": {"kind": "dispatcher", "hook": f"h{k % 7}",
                                                      "usage_error": False},
                                 "rows": 3, "sum": None}) + "\n")
    T.write_rows(root / hf, hf, [T.NOW61 - 600 + k for k in range(20)], first=10**6)
    T.start_daemon(root)
    try:
        T.poll(lambda: (root / "telemetry-retention.json").exists(), T.TICK_WAIT_S)
        time.sleep(1.0)
    finally:
        T.stop_daemon(root)

    import re as _re
    aside = root.parent / "pre-33.2-aside"
    aside.mkdir()
    pat = _re.compile(r".*\.\d{6}$|.*\.rollup\.jsonl$|^telemetry-retention\.json$")
    state = ".hook_failures.reported.json"
    keep = {"full": root.parent / "state-full.json", "pre": root.parent / "state-pre.json"}

    def config(which: str) -> None:
        src, dst = (aside, root) if which == "full" else (root, aside)
        for p in list(src.iterdir()):
            if pat.match(p.name):
                p.rename(dst / p.name)
        other = "pre" if which == "full" else "full"
        if (root / state).exists():
            (root / state).rename(keep[other])
        if keep[which].exists():
            keep[which].rename(root / state)

    config("full")
    full_out = T.session_start(root, "cost0")
    assert T.OFFER_LINE_RE.search(full_out), (
        f"no offer line on a store with three offered segments: {full_out!r}")
    config("pre")
    T.session_start(root, "cost1")
    sizes = {"full": [], "pre": []}
    walls = {"full": [], "pre": []}
    for k in range(10):
        for which in ("pre", "full"):
            config(which)
            t0 = time.monotonic()
            out = T.session_start(root, f"cost{which}{k}")
            walls[which].append(time.monotonic() - t0)
            sizes[which].append(len(out.encode()))
    gain_b = statistics.median(sizes["full"]) - statistics.median(sizes["pre"])
    gain_ms = 1000 * (statistics.median(walls["full"]) - statistics.median(walls["pre"]))
    assert gain_b <= 300, f"the SessionStart entry gained {gain_b} B of stdout (cap 300 B)"
    assert gain_ms <= 20, f"the SessionStart entry gained {gain_ms:.1f} ms (cap 20 ms)"


# ---- bug-740 (L625): the primer reaches a session through its own SessionStart entry ---------

_PRIMER_CASES = ("import", "no-import", "check-drift", "cut")


def _primer_entries(hooks: dict) -> "list[dict]":
    """The SessionStart entries whose command prints the primer (not the background regen)."""
    return [blk for blk in hooks.get("SessionStart", [])
            for hk in blk.get("hooks", [])
            if "PRIMER.md" in hk.get("command", "") and "rmx primer --out" not in hk["command"]]


@pytest.mark.parametrize("case", _PRIMER_CASES)
def test_primer_context_replaces_the_claude_md_import(case):
    """bug-740: a root CLAUDE.md line `@.refmatrix/PRIMER.md` was read at load, before the
    SessionStart regen rewrote the file, so Claude Code sent the primer twice. Through `rmx
    install-hooks`: with the line (`import`), `--apply` removes it, backs the file up, records
    `primer_context` on and writes a SessionStart entry (`startup|resume|clear|compact`) whose
    command prints PRIMER.md; without it (`no-import`) the flag is off, no entry, CLAUDE.md
    byte-identical; a CLAUDE.md that imports it again is drift on `--check` (`check-drift`); a
    PRIMER.md over 9,000 B is printed cut at a line, with a closing count line (`cut`)."""
    root, proj = iu.sandbox()
    md = proj / "CLAUDE.md"
    head = "# P {#root}\n\nsome rule\n\n"
    before = (head + hooks_mod.PRIMER_IMPORT_LINE + "\n\nmore text\n"
              if case in ("import", "cut") else head + "more text\n")
    md.write_text(before)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    flags = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())["flags"]
    entries = _primer_entries(iu.settings_hooks(proj))
    if case == "no-import":
        assert flags["primer_context"] is False, flags
        assert entries == [], entries
        assert md.read_text() == before
        return
    if case == "check-drift":
        md.write_text(before + hooks_mod.PRIMER_IMPORT_LINE + "\n")
        c = iu.check(root)
        assert c.returncode == 1, iu.out_of(c)[-1500:]
        assert iu.lines_with(iu.out_of(c), "drift", "CLAUDE.md imports",
                             hooks_mod.PRIMER_IMPORT_LINE), iu.out_of(c)[-1500:]
        return
    # import / cut: the line is gone, the original is backed up, the flag is on
    assert md.read_text() == head + "more text\n", md.read_text()
    said = iu.lines_with(iu.out_of(r), "write", str(md), "PRIMER.md` line removed",
                         "backed up to")
    assert len(said) == 1, iu.out_of(r)[-1500:]
    backup = Path(said[0].rsplit("backed up to ", 1)[1].strip())
    assert backup.read_text() == before, backup
    assert flags["primer_context"] is True, flags
    assert [blk.get("matcher") for blk in entries] == ["startup|resume|clear|compact"], entries
    cmd = entries[0]["hooks"][0]["command"]
    primer = root / "PRIMER.md"
    if case == "import":
        primer.write_text("# refmatrix primer\nm.py::f defines f m.py:1\n")
        run = h.run_hook(cmd, root=root, envelope={"hook_event_name": "SessionStart",
                                                   "source": "compact"})
        assert run.returncode == 0, run.stderr
        assert run.stdout == primer.read_text(), run.stdout
        return
    lines = [f"edge {i:04d} " + "x" * 90 for i in range(200)]       # 20,000 B
    primer.write_text("\n".join(lines) + "\n")
    run = h.run_hook_bytes(cmd, root=root, envelope={"hook_event_name": "SessionStart",
                                                     "source": "startup"})
    assert run.returncode == 0, run.stderr
    out = run.stdout.decode()
    assert len(run.stdout) <= hooks_mod.PRIMER_CONTEXT_MAX_BYTES, len(run.stdout)
    got = out.splitlines()
    shown = got[:-1]
    assert shown == lines[:len(shown)] and shown, got[:3]
    assert got[-1] == (f"# [PRIMER.md cut at {hooks_mod.PRIMER_CONTEXT_MAX_BYTES} B: "
                       f"{len(lines) - len(shown)} of {len(lines)} lines not shown]"), got[-1]
