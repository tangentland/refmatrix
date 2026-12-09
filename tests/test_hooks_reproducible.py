"""plan-2 hooks-reproducible (ch-bsd #bs-4, #sk-5).

The Claude Code hook config a project runs is PRODUCED by `rmx install-hooks`
and PROVEN by `rmx install-hooks --check`. Four hand-authored hooks lived only
in this repo's settings.local.json on 2026-09-14; a forced reinstall would have
deleted them, and the PreCompact save-state swallowed the bridge failure the
code was built to shout.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from refmatrix import hooks as hooks_mod
from refmatrix.hooks import _claude_hook_block, install


def _cmds(block, event=None):
    out = []
    for ev, entries in block["hooks"].items():
        if event and ev != event:
            continue
        for e in entries:
            for h in e.get("hooks", []):
                out.append((ev, e.get("matcher"), h["command"]))
    return out


MEMORY_PATH_MARKERS = ("memory recall", "ingest-gmd", "save-state", "focus summarize")


def _project(tmp_path, *, enforce_scripts=False):
    proj = tmp_path / "proj"
    (proj / ".refmatrix").mkdir(parents=True)
    if enforce_scripts:
        hd = proj / ".claude" / "hooks"
        hd.mkdir(parents=True)
        for n in ("enforce-test-to-file.sh", "enforce-rmx-grep.sh", "adr-gate.sh"):
            (hd / n).write_text("#!/bin/sh\nexit 0\n")
        (proj / ".claude" / "p20-0").mkdir()
        (proj / ".claude" / "p20-0" / "compile_guardrails.py").write_text("")
    return proj


# ---- 2.1 the production hooks are first-class generator options ----

def test_precompact_checkpoint_is_loud_and_starts_the_bridge(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix")
    pre = [c for _, _, c in _cmds(block, "PreCompact")]
    ss = [c for c in pre if "rmx save-state" in c]
    assert ss, "PreCompact must checkpoint via save-state"
    # task-compaction-as-handoff R1 (L195, 2026-11-24): PreCompact's save-state runs WITH
    # promote, first; it was `--no-promote` beside a separate `focus summarize --promote`.
    # task 1k D1 (L396 (3)): `--no-sync` went; the save starts the bridge as a detached job.
    assert "--no-sync" not in ss[0] and "--no-promote" not in ss[0], ss[0]
    assert ">/dev/null" not in ss[0] and "|| true" not in ss[0]
    off = _claude_hook_block(tmp_path / ".refmatrix", precompact_checkpoint=False)
    assert not [c for _, _, c in _cmds(off, "PreCompact") if "save-state" in c]


def test_stop_promotes_stm_loud(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix")
    stop = [c for _, _, c in _cmds(block, "Stop")]
    prom = [c for c in stop if "focus summarize --promote" in c]
    assert prom and "2>/dev/null" not in prom[0] and "|| true" not in prom[0]
    off = _claude_hook_block(tmp_path / ".refmatrix", stop_promote=False)
    assert not [c for _, _, c in _cmds(off, "Stop") if "focus summarize" in c]


def test_resume_focus_rides_the_handoff_entry(tmp_path):
    """task 1k D8 (L395): the resume `rmx focus context --top N` entry is folded into the
    handoff file; `resume_focus` is its focus block's N on the compact|clear|resume entry."""
    block = _claude_hook_block(tmp_path / ".refmatrix")
    assert not [c for _, _, c in _cmds(block, "SessionStart") if "focus context" in c]
    hits = [(m, c) for _, m, c in _cmds(block, "SessionStart") if "recall-state --handoff" in c]
    assert len(hits) == 1 and hits[0][0] == "compact|clear|resume", hits
    assert "--focus-top 15" in hits[0][1] and "2>/dev/null" not in hits[0][1]
    off = _claude_hook_block(tmp_path / ".refmatrix", resume_focus=None)
    assert [c for _, _, c in _cmds(off, "SessionStart")
            if "recall-state --handoff" in c and "--focus-top 0" in c]


def test_scan_prompt_composite_every(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix")
    scan = [c for _, _, c in _cmds(block, "UserPromptSubmit") if "scan-prompt" in c]
    assert scan and "--composite-every 3" in scan[0]
    none = _claude_hook_block(tmp_path / ".refmatrix", composite_every=None)
    assert "--composite-every" not in [c for _, _, c in _cmds(none, "UserPromptSubmit") if "scan-prompt" in c][0]


def test_bridge_catch_up_is_detached_and_loud(tmp_path):
    block = _claude_hook_block(tmp_path / ".refmatrix")
    bridge = [c for _, _, c in _cmds(block, "SessionStart") if "ingest-gmd --as-memory" in c]
    assert bridge, "SessionStart bridge catch-up missing"
    assert "--detach" in bridge[0]
    assert ">/dev/null" not in bridge[0] and "|| true" not in bridge[0]
    # and it is NOT buried in the sync/primer background group
    assert "rmx primer" not in bridge[0]


def test_enforce_entries_follow_scripts_on_disk(tmp_path):
    with_scripts = _project(tmp_path, enforce_scripts=True)
    block = _claude_hook_block(with_scripts / ".refmatrix", project_root=with_scripts)
    pre = [c for _, _, c in _cmds(block, "PreToolUse")]
    assert any("enforce-test-to-file.sh" in c for c in pre)
    assert any("enforce-rmx-grep.sh" in c for c in pre)
    assert any("adr-gate.sh" in c for _, _, c in _cmds(block, "PostToolUse"))
    assert any("compile_guardrails.py" in c for _, _, c in _cmds(block, "SessionStart"))
    bare = _project(tmp_path / "b")
    block2 = _claude_hook_block(bare / ".refmatrix", project_root=bare)
    # match the script paths, not bare substrings: pytest's tmp dir carries
    # this test's own name ("…test-enforce-entries…") inside the memdir path.
    leaked = [c for _, _, c in _cmds(block2)
              if ".claude/hooks/enforce-" in c or ".claude/hooks/adr-gate" in c
              or "compile_guardrails" in c]
    assert not leaked, leaked
    forced_off = _claude_hook_block(with_scripts / ".refmatrix", project_root=with_scripts, enforce=False)
    assert not any(".claude/hooks/enforce-" in c for _, _, c in _cmds(forced_off))


# task-I1.b3 #d9 (C13's hook half, Q56 = a; L221: STM capture is a memory path): with the
# recorded `instructions` option on, the four capture entries and every instruction entry
# (the dispatcher, the loaded writer, the compaction marker) are memory paths too.
_INSTRUCTION_MEMORY_MARKERS = (
    "focus hook --event input", "focus hook --event tool", "focus hook --event say",
    "rules fire", "rules loaded", "compact-marker")


@pytest.mark.parametrize("option", ["base", "instructions"])
def test_no_memory_path_hook_is_silenced(option, tmp_path):
    """Everything between a memory file and the store shouts. Non-memory
    plumbing (sync flush, primer, focus events) may stay quiet. `instructions`
    (task-I1.b3 AC-8): the block rendered with the option on; the capture entries
    and the instruction entries join the markers, and at least the four capture
    commands are there to check. HEAD: the option leaves the capture entries
    masked (`2>/dev/null || true`)."""
    if option == "base":
        block = _claude_hook_block(tmp_path / ".refmatrix")
        markers = MEMORY_PATH_MARKERS
    else:
        proj = _project(tmp_path)
        block = hooks_mod.render_managed(proj, {"search": False, "primer": False,
                                                "instructions": list(_iu2.DISPATCH_EVENTS)})
        markers = MEMORY_PATH_MARKERS + _INSTRUCTION_MEMORY_MARKERS
        capture = [c for _ev, _m, c in _cmds(block) if "focus hook --event " in c
                   and "session-start" not in c and "compact-marker" not in c]
        assert len(capture) == 4, capture
    for ev, _, c in _cmds(block):
        if any(m in c for m in markers):
            assert "2>/dev/null" not in c, f"{ev}: silenced memory path: {c}"
            assert "|| true" not in c, f"{ev}: swallowed exit on memory path: {c}"


# ---- 2.2 settings.json target, recorded flags, --check ----

def _apply(proj, **flags):
    return install(project_root=proj, refmatrix_root=proj / ".refmatrix",
                   git=False, claude=True, briefing=False, agent_env=False,
                   search=False, scope="project", apply=True, force=True, **flags)


def test_apply_writes_settings_json_and_records_flags(tmp_path):
    proj = _project(tmp_path)
    _apply(proj)
    settings = proj / ".claude" / "settings.json"
    assert settings.exists()
    assert not (proj / ".claude" / "settings.local.json").exists()
    rec = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())
    assert rec["flags"]["memory_hooks"] is True and "version" in rec
    ok, diff = hooks_mod.check(proj)
    assert ok, diff


def test_check_detects_hand_edit(tmp_path):
    proj = _project(tmp_path)
    _apply(proj)
    settings = proj / ".claude" / "settings.json"
    d = json.loads(settings.read_text())
    ent = d["hooks"]["UserPromptSubmit"][0]["hooks"][0]
    ent["command"] = ent["command"] + " --composite-every 9"
    settings.write_text(json.dumps(d))
    ok, diff = hooks_mod.check(proj)
    assert not ok and "--composite-every 9" in diff


def test_check_reports_missing_generated_entry(tmp_path):
    proj = _project(tmp_path)
    _apply(proj)
    settings = proj / ".claude" / "settings.json"
    d = json.loads(settings.read_text())
    del d["hooks"]["PreCompact"]
    settings.write_text(json.dumps(d))
    ok, diff = hooks_mod.check(proj)
    assert not ok and "PreCompact" in diff


def test_force_keeps_foreign_hooks_and_other_keys(tmp_path):
    proj = _project(tmp_path)
    (proj / ".claude").mkdir(parents=True, exist_ok=True)
    settings = proj / ".claude" / "settings.json"
    settings.write_text(json.dumps({
        "statusLine": {"type": "command", "command": "x.sh"},
        "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]},
    }))
    _apply(proj); _apply(proj)
    d = json.loads(settings.read_text())
    assert d["statusLine"]["command"] == "x.sh"
    cmds = [h["command"] for blks in d["hooks"].values() for b in blks for h in b["hooks"]]
    assert cmds.count("echo mine") == 1
    assert sum("focus hook --event say" in c for c in cmds) == 1


def test_apply_strips_rmx_hooks_from_legacy_local_file(tmp_path):
    """Pre-0.67 installs wrote settings.local.json; leaving that copy in place
    would fire every rmx hook twice."""
    proj = _project(tmp_path)
    (proj / ".claude").mkdir(parents=True, exist_ok=True)
    local = proj / ".claude" / "settings.local.json"
    local.write_text(json.dumps({
        "permissions": {"allow": ["Bash(ls:*)"]},
        "hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": "export RMX_INVOCATION_SOURCE=hook; rmx focus hook --event say"},
            {"type": "command", "command": "echo keep-me"}]}]},
    }))
    _apply(proj)
    d = json.loads(local.read_text())
    assert d["permissions"]["allow"] == ["Bash(ls:*)"]
    cmds = [h["command"] for blks in d.get("hooks", {}).values() for b in blks for h in b["hooks"]]
    assert cmds == ["echo keep-me"]


def test_enforce_entries_are_rmx_managed(tmp_path):
    """The template's enforcement hooks count as rmx-managed so --force
    replaces them and --check covers them."""
    for c in ('[ -x "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce-rmx-grep.sh" ] && ...',
              '"$CLAUDE_PROJECT_DIR/.claude/hooks/adr-gate.sh" 2>/dev/null || true',
              'python3 "$CLAUDE_PROJECT_DIR/.claude/p20-0/compile_guardrails.py"'):
        assert hooks_mod._is_rmx_hook(c)


# ---- CLI surface ----

def test_install_hooks_cli_check_exit_code(tmp_path, monkeypatch):
    from refmatrix import cli as cli_mod
    proj = _project(tmp_path)
    monkeypatch.setattr(cli_mod, "_root", lambda: proj / ".refmatrix")
    r = CliRunner().invoke(cli_mod.main, ["install-hooks", "--check"])
    assert r.exit_code == 1 and "rmx-hooks.json" in r.output
    r = CliRunner().invoke(cli_mod.main, ["install-hooks", "--no-git", "--no-briefing",
                                          "--no-agent-env", "--no-search", "--apply", "--force"])
    assert r.exit_code == 0, r.output
    r = CliRunner().invoke(cli_mod.main, ["install-hooks", "--check"])
    assert r.exit_code == 0, r.output


def test_install_hooks_cli_flags_reach_the_block(tmp_path, monkeypatch):
    from refmatrix import cli as cli_mod
    proj = _project(tmp_path)
    monkeypatch.setattr(cli_mod, "_root", lambda: proj / ".refmatrix")
    r = CliRunner().invoke(cli_mod.main, ["install-hooks", "--no-git", "--no-briefing",
                                          "--no-agent-env", "--no-search", "--no-memory-hooks",
                                          "--no-precompact-checkpoint", "--composite-every", "5",
                                          "--apply", "--force"])
    assert r.exit_code == 0, r.output
    d = json.loads((proj / ".claude" / "settings.json").read_text())
    rendered = json.dumps(d)
    assert "memory recall" not in rendered and "save-state" not in rendered
    assert "--composite-every 5" in rendered
    rec = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())
    assert rec["flags"]["memory_hooks"] is False and rec["flags"]["composite_every"] == 5


def test_ingest_gmd_detach_without_daemon_fails_loud(tmp_path, monkeypatch):
    """The SessionStart bridge uses --detach so it returns immediately; with
    no daemon that must be an error line, not a 25 s foreground ingest."""
    from refmatrix import cli as cli_mod
    from refmatrix import daemon as daemon_mod
    memdir = tmp_path / "mem"; memdir.mkdir()
    (memdir / "m.md").write_text('---\ngmd: "0.1"\nid: m\ntitle: "m"\ntags: [x]\n---\n# m {#root}\n')
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: False)
    r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", "--as-memory", "--detach", str(memdir)])
    assert r.exit_code != 0
    assert "no daemon" in r.output.lower()


# ---- task-I1.b1: --check over every instruction artifact (ADR-0007 #installed-equals-generated)
#
# Through the dev `rmx` in the sandbox project (tests/instruction_units_support.py). AC-4: a
# file is generated (equal to its render), drift (a template name whose content differs: a
# failure for rules, skills and git hooks, printed only for agents and commands until H1.c,
# #agents-leg) or local (listed; its fixtures run); a compiled file that differs from a fresh
# compile fails and names `--apply`. AC-5: every `.git/hooks/<name>` carrying the refmatrix
# marker is compared (bug-209).

import shutil as _shutil  # noqa: E402
import subprocess as _subprocess  # noqa: E402
import sys as _sys  # noqa: E402
from importlib import resources as _resources  # noqa: E402

from tests import instruction_units_support as _iu  # noqa: E402

_LOCAL_TOKENS = ("sample-deny.md", "sample-ask.md", "sample-gate.md", "sample-context.md",
                 "sample-post.md", "sample-check.md", "sample-rule.md", "sample-skill")
_PACKAGED_RULE = Path(".claude") / "rules" / "sample-packaged-rule.md"
_AGENT = Path(".claude") / "agents" / "gmd-curator.md"


@pytest.fixture(scope="module")
def _overlay(tmp_path_factory):
    """A refmatrix that ships one packaged rule (see `build_overlay_site`): the child PYTHONPATH."""
    site = _iu.build_overlay_site(tmp_path_factory.mktemp("site"))
    return _iu.overlay_pythonpath(site)


def _held_writer(root: Path):
    """The sandbox store opened read-write in THIS process: its catalog's writer lock is held
    until `close()`. Proven held: a second process cannot open the catalog file."""
    from refmatrix.store import Store
    s = Store(root)
    s.init()          # opens the connection (Store connects lazily) and keeps it open
    probe = _subprocess.run([_sys.executable, "-c",
                             "import duckdb, sys; duckdb.connect(sys.argv[1])", str(s.db_path)],
                            capture_output=True, text=True, timeout=30)
    assert probe.returncode != 0, "the writer lock is not held; the case would prove nothing"
    return s


_CLASS_CASES = ["clean", "clean-beside-held-writer", "rule-drift", "local-edited",
                "fire-broken", "agent-drift", "rule-edited-apply-without-force",
                "agent-skills-line", "pack-not-selected", "init-then-check",
                "no-roster", "local-pack-name",
                # bsd-i1b3 r1 G3 (mutants X3, X4, X10): the prefilter sidecar is a generated
                # artifact, removed when stale and checked like the compiled table.
                "sidecar-stale-removed", "sidecar-drift", "sidecar-missing",
                # bsd-h1c1 r1 G1, G2 (L332 (2); mutants x1 06666676, x2 d71283e3): the same three
                # in a composed project, whose --apply and --check run compose's sidecar legs
                "sidecar-stale-removed@composed", "sidecar-drift@composed",
                "sidecar-missing@composed"]
# task-H1.c2 AC-12 (D8; M13): each class on each versioned kind, in a composed project
_C2_CLASSES = ["current", "out-of-sync", "stale", "pending-major", "local-edit", "missing"]
_C2_KINDS = ["agent", "command", "rule", "skill"]
_CLASS_CASES += [f"{c}-{k}" for c in _C2_CLASSES for k in _C2_KINDS]
# bsd-h1c2 r1 S2 (bug-393): an older body at the version the template still has
_CLASS_CASES += ["stale-same-version"]
_SIDECAR = Path(".claude") / "rmx-instructions.prefilter"


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", _CLASS_CASES)
def test_check_classes(case, _overlay, request, tmp_path, monkeypatch):
    """AC-4 (task-I1.b1 #d5 #d6). After `--apply`, `--check` exits 0 and lists the local
    files; then one change per case: a generated rule edited is `drift` with its diff, exit 1;
    a local unit edited leaves the compiled file out of sync, exit 1, the line names
    `--apply`; a local unit's `fire` envelope broken (and re-applied) fails naming the unit
    and the envelope; a packaged agent edited is printed as drift, exit 0. No daemon is up;
    one clean run is made beside a held writer lock to show `--check` does not wait on it.

    task-H1.b: `agent-skills-line` (#d7: an installed agent whose frontmatter gains a `skills:`
    line is still `generated`; one whose `tools:` line differs is `drift`); AC-5
    `pack-not-selected` (#d6: no pack file reaches a project that tracks a Dockerfile; a
    packaged skill that is not a pack file still does); AC-6 `init-then-check` (`rmx init`
    installs the cores and `--check` classes every one `generated`)."""
    if case == "pack-not-selected":
        _pack_not_selected(request.getfixturevalue("_overlay_packs"))
        return
    if case == "init-then-check":
        _init_then_check(tmp_path, monkeypatch)
        return
    if case == "no-roster":
        _no_roster(_overlay)
        return
    if case == "local-pack-name":
        _local_pack_name(_overlay)
        return
    if case == "stale-same-version":
        _stale_same_version(request.getfixturevalue("tmp_path"))
        return
    cls_kind = case.rsplit("-", 1)
    if len(cls_kind) == 2 and cls_kind[0] in _C2_CLASSES and cls_kind[1] in _C2_KINDS:
        _class_case(cls_kind[0], cls_kind[1], request)
        return
    composed = case.endswith("@composed")
    case = case.removesuffix("@composed")
    root, proj = _iu.sandbox()
    pp = dict(PYTHONPATH=_overlay)
    if case == "sidecar-stale-removed":
        # task-I1.c: packaged denies deliver on PreToolUse in every project, so removing the
        # local units leaves the sidecar live. The case runs on a release whose only packaged
        # unit is the one rule (`_overlay` minus every other packaged unit).
        pp = dict(PYTHONPATH=request.getfixturevalue("_overlay_rule_only"))
    _iu.install_local(proj)
    agent = proj / _AGENT
    agent.parent.mkdir(parents=True, exist_ok=True)
    agent.write_text(_resources.files("refmatrix.templates.agents")
                     .joinpath("gmd-curator.md").read_text(encoding="utf-8"), encoding="utf-8")
    if composed:
        args = list(_iu.APPLY_ARGS)
        args.insert(1, "--no-git")
        r = _iu.rmx(root, *args, "--roster", "all", **pp)
        assert r.returncode == 0, _iu.out_of(r)
        rec = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())
        assert "roster" in rec, f"fixture: the project is not composed: {sorted(rec)}"
    else:
        r = _iu.apply(root, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    rule = proj / _PACKAGED_RULE

    if case.startswith("clean"):
        held = _held_writer(root) if case == "clean-beside-held-writer" else None
        try:
            r = _iu.check(root, timeout=30, **pp)
        finally:
            if held is not None:
                held.close()
        out = _iu.out_of(r)
        assert r.returncode == 0, out
        for tok in _LOCAL_TOKENS:
            assert _iu.lines_with(out, "local", tok), f"{tok} is not listed as local:\n{out}"
        assert not [ln for ln in out.splitlines() if "drift" in ln.lower()
                    and "hooks drift" not in ln], f"a freshly applied project shows drift:\n{out}"
        return

    if case == "rule-drift":
        assert rule.exists(), f"--apply did not install the packaged rule at {rule}"
        r = _iu.check(root, **pp)
        assert r.returncode == 0, _iu.out_of(r)
        rule.write_text(rule.read_text() + "\nHAND-EDIT-7c1: a local exception.\n")
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode == 1, f"an edited generated rule did not fail --check:\n{out}"
        # task-H1.c2 D8: drift is two classes; a hand edit equals no release row
        assert _iu.lines_with(out, "local edit", "sample-packaged-rule.md"), out
        assert not [ln for ln in _iu.lines_with(out, "sample-packaged-rule.md")
                    if ln.split()[:1] == ["local"] and ln.split()[1:2] != ["edit"]], (
            f"a template-named rule was classed local:\n{out}")
        assert "HAND-EDIT-7c1" in out, f"the local edit's diff is not shown:\n{out}"
    elif case == "local-edited":
        f = proj / ".claude" / "triggers" / "sample-deny.md"
        f.write_text(f.read_text().replace("SAMPLE-DENY-TEXT:", "SAMPLE-DENY-TEXT (edited):"))
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode == 1, f"a stale compiled file read as in sync:\n{out}"
        assert _iu.lines_with(out, "rmx-instructions.json", "--apply"), (
            f"no line names the compiled file and --apply:\n{out}")
    elif case == "fire-broken":
        f = proj / ".claude" / "triggers" / "sample-deny.md"
        text = f.read_text()
        broken = text.replace('{command: "rmfoo --all build/"}', '{command: "echo nothing"}', 1)
        assert broken != text
        f.write_text(broken)
        r = _iu.apply(root, **pp)
        assert r.returncode == 0, _iu.out_of(r)
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode == 1, f"a failing fire fixture did not fail --check:\n{out}"
        assert _iu.lines_with(out, "sample-deny", "fire"), (
            f"no line names the unit and its envelope:\n{out}")
    elif case == "agent-drift":
        agent.write_text(agent.read_text() + "\nHAND-EDIT-a9: a project-local line.\n")
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode == 0, f"agent drift failed --check before H1.c (#agents-leg):\n{out}"
        assert _iu.lines_with(out, "drift", "gmd-curator.md"), (
            f"the edited packaged agent is not printed as drift:\n{out}")
    elif case == "rule-edited-apply-without-force":
        # g-3 (bsd-i1b1 r1, mutant X1): every other case applies with --force, so the guard that
        # keeps a hand-edited installed rule from a plain `--apply` was unpinned.
        assert rule.exists(), f"--apply did not install the packaged rule at {rule}"
        edited = rule.read_bytes() + b"\nHAND-EDIT-g3: kept until --force.\n"
        rule.write_bytes(edited)
        args = [a for a in _iu.APPLY_ARGS if a != "--force"]
        args.insert(1, "--no-git")
        r = _iu.rmx(root, *args, **pp)
        out = _iu.out_of(r)
        assert "--force" not in r.args, r.args
        assert rule.read_bytes() == edited, (
            f"a plain --apply (no --force) overwrote a hand-edited installed rule:\n{out}")
        assert _iu.lines_with(out, "skip", "sample-packaged-rule.md"), (
            f"no `skip` line names the rule --apply left alone:\n{out}")
    elif case == "agent-skills-line":
        # task-H1.b #d7, through --check's agents leg: I1.d writes `skills:` lists by hand in
        # installed agent files until H1.c generates them, so that line is not drift; any other
        # frontmatter line still is (mutations M3 and M4 at the entry point).
        lines = agent.read_text(encoding="utf-8").splitlines(keepends=True)
        lines.insert(lines.index("---\n", 1), "skills: [self-audit, lane-verify]\n")
        agent.write_text("".join(lines), encoding="utf-8")
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode == 0, out
        assert (_iu.lines_with(out, "generated", "gmd-curator.md")
                and not _iu.lines_with(out, "drift", "gmd-curator.md")), (
            f"an installed agent whose only change is a `skills:` line is not generated:\n{out}")
        t = next(i for i, ln in enumerate(lines) if ln.startswith("tools:"))
        lines[t] = lines[t].rstrip("\n") + ", WebFetch\n"
        agent.write_text("".join(lines), encoding="utf-8")
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode == 0, f"agent drift failed --check before H1.c (#agents-leg):\n{out}"
        assert _iu.lines_with(out, "drift", "gmd-curator.md"), (
            f"an installed agent whose `tools:` line differs is not printed as drift:\n{out}")
    elif case.startswith("sidecar-"):
        side = proj / _SIDECAR
        assert side.is_file(), f"fixture: --apply wrote no sidecar at {side}"
        r = _iu.check(root, **pp)
        assert r.returncode == 0, _iu.out_of(r)
        if case == "sidecar-stale-removed":
            # Every unit that delivers on a tool event removed: the sidecar is stale.
            for uid in ("sample-deny", "sample-ask", "sample-gate", "sample-context",
                        "sample-post"):
                (proj / ".claude" / "triggers" / f"{uid}.md").unlink()
            r = _iu.apply(root, **pp)
            assert r.returncode == 0, _iu.out_of(r)
            assert not side.exists(), (
                f"G3: --apply left a stale sidecar no unit delivers on:\n{side.read_text()}")
            r = _iu.check(root, **pp)
            assert r.returncode == 0, _iu.out_of(r)
            return
        if case == "sidecar-drift":
            side.write_text(side.read_text() + "PreToolUse\thand-edited\n")
        else:
            side.unlink()
        r = _iu.check(root, **pp)
        out = _iu.out_of(r)
        assert r.returncode != 0, f"G3: --check passed with the sidecar {case[8:]}:\n{out}"
        assert _iu.lines_with(out, "rmx-instructions.prefilter"), (
            f"no line names the sidecar:\n{out}")
    else:
        raise AssertionError(case)


# ---- task-H1.b AC-5: a pack file reaches no project without a selection (#d6) ---------------
#
# A refmatrix that ships a pack-shaped rule (`rules/stack-docker.md`) and cell
# (`skills/gmd-curator-docker/`: the curator is the role packaged at every sha), plus a
# packaged skill that is NOT a pack file (`sample-packaged-skill`: hyphenated, named for no
# role). Before H1.c nothing selects a stack, so a project that tracks a Dockerfile gets
# neither pack file, installed or compiled, and `--check` demands neither; the other skill is
# installed as any packaged skill is. (M1, the gate removed: the rule is installed. M2, the
# match widened to any hyphenated skill directory: the other skill is not.)

_PACK_SHIPS = ("rules/stack-docker.md", "skills/gmd-curator-docker/SKILL.md",
               "skills/sample-packaged-skill/SKILL.md")


@pytest.fixture(scope="module")
def _overlay_packs(tmp_path_factory):
    """A refmatrix that also ships `_PACK_SHIPS` (see `build_overlay_site`): the child
    PYTHONPATH."""
    site = _iu.build_overlay_site(tmp_path_factory.mktemp("site-packs"), ships=_PACK_SHIPS)
    return _iu.overlay_pythonpath(site)


def _git(proj: Path, *args: str) -> str:
    r = _subprocess.run(["git", "-C", str(proj), *args], capture_output=True, text=True,
                        timeout=20)
    assert r.returncode == 0, f"git {' '.join(args)}: {r.stderr}"
    return r.stdout


def _site_tree(pythonpath: str) -> "tuple[dict[str, bytes], list[str]]":
    """({path under templates/: bytes} of the rules and skills the child's package ships, its
    packaged agent names), read from the overlay site the child imports."""
    import os as _os
    templates = Path(pythonpath.split(_os.pathsep)[0]) / "refmatrix" / "templates"
    tree = {}
    for d in ("rules", "skills"):
        for p in sorted((templates / d).rglob("*")):
            if p.is_file() and p.name != "__init__.py" and "__pycache__" not in p.parts:
                tree[p.relative_to(templates).as_posix()] = p.read_bytes()
    roles = sorted(p.stem for p in (templates / "agents").glob("*.md"))
    return tree, roles


def _pack_not_selected(pythonpath: str) -> None:
    root, proj = _iu.sandbox()
    pp = dict(PYTHONPATH=pythonpath)
    tree, roles = _site_tree(pythonpath)
    packs = _iu.pack_files(tree, roles)
    assert {"rules/stack-docker.md", "skills/gmd-curator-docker/SKILL.md"} <= set(packs), (
        f"the overlay ships no pack-shaped rule and cell; its pack files: {sorted(packs)}")
    # a project that tracks a Dockerfile: the state docker's detection reads (H1.c #d2)
    _git(proj, "init", "-q")
    (proj / "Dockerfile").write_text("FROM scratch\n")
    _git(proj, "add", "Dockerfile")
    _git(proj, "-c", "user.name=rmx-test", "-c", "user.email=rmx-test@example.invalid",
         "-c", "commit.gpgsign=false", "commit", "-q", "-m", "a docker project")
    assert _git(proj, "ls-files").split() == ["Dockerfile"]
    r = _iu.apply(root, git=True, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    installed = [rel for rel in packs if (proj / ".claude" / rel).exists()]
    skills = proj / ".claude" / "skills"
    docker_skills = sorted(p.name for p in skills.iterdir()
                           if p.name.endswith("-docker")) if skills.is_dir() else []
    assert not installed and not docker_skills, (
        f"pack files reached a project that selected no stack: {installed} {docker_skills}\n"
        f"{_iu.out_of(r)}")
    assert not (proj / ".claude" / "rules" / "stack-docker.md").exists()
    other = proj / ".claude" / "skills" / "sample-packaged-skill" / "SKILL.md"
    # task-H1.c D7: the installed copy is the packaged one plus the stamp of this release
    from refmatrix import instructions as _instructions
    want = _instructions.stamp(tree["skills/sample-packaged-skill/SKILL.md"].decode()).encode()
    assert other.is_file() and other.read_bytes() == want, (
        f"a packaged skill that is not a pack file was not installed:\n{_iu.out_of(r)}")
    compiled = json.loads(_iu.compiled_bytes(proj) or b'{"units": []}')
    pack_ids = {_iu.frontmatter_of(tree[rel].decode("utf-8"))[0].get("id")
                for rel in packs if rel.startswith("rules/") or rel.endswith("/SKILL.md")}
    in_compiled = sorted(e["id"] for e in compiled["units"]
                         if e["id"] in pack_ids
                         or any(e.get("source", "").endswith(rel) for rel in packs))
    assert not in_compiled, f"pack units in the compiled file: {in_compiled}"
    assert "sample-packaged-skill" in {e["id"] for e in compiled["units"]}, (
        f"the packaged non-pack skill is not compiled: {[e['id'] for e in compiled['units']]}")
    r = _iu.check(root, **pp)
    out = _iu.out_of(r)
    assert r.returncode == 0, f"--check failed in a project with no stack selected:\n{out}"
    assert not [ln for ln in out.splitlines() if "missing" in ln], (
        f"--check demands a file of an unselected pack:\n{out}")
    # ch-bsd h1b-r1 G1 (mutant X1): the unselected pack files are not silent; --check says so
    _assert_not_selected_line(out, len(packs), {"docker"})
    # G2 (mutant X3): a LOCAL file at a pack path is the project's own unit. It is listed
    # `local` and compiled; it never vanishes because a packaged file of an unselected stack
    # sits at the same path (lead ruling on the fold; H1.c #d6 later refuses such a name).
    local = proj / ".claude" / "skills" / "gmd-curator-docker" / "SKILL.md"
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(tree["skills/gmd-curator-docker/SKILL.md"].decode("utf-8")
                     .replace("id: gmd-curator-docker\n", "id: local-at-a-pack-path\n", 1),
                     encoding="utf-8")
    r = _iu.apply(root, git=True, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    ids = {e["id"] for e in json.loads(_iu.compiled_bytes(proj) or b'{"units": []}')["units"]}
    assert "local-at-a-pack-path" in ids, (
        f"a local unit at a pack path was dropped from the compile: {sorted(ids)}")
    r = _iu.check(root, **pp)
    out = _iu.out_of(r)
    assert r.returncode == 0, out
    assert _iu.lines_with(out, "local", ".claude/skills/gmd-curator-docker/SKILL.md"), (
        f"a local unit at a pack path is not listed as local by --check:\n{out}")


def _assert_not_selected_line(out: str, n: int, stacks: "set[str]") -> None:
    """--check names the pack files it leaves out: `not selected <n> pack file(s) of stack(s)
    <a>, <b>…` (build-h1b's line; G1)."""
    hit = [ln for ln in out.splitlines() if f"not selected {n} pack file(s)" in ln]
    assert len(hit) == 1, f"no `not selected {n} pack file(s)` line in --check:\n{out}"
    named = {x.strip() for x in hit[0].split("stack(s)", 1)[-1].split(":", 1)[0].split(",")}
    assert stacks <= named, f"the line does not name the stacks {sorted(stacks)}: {hit[0]}"


# ---- task-H1.b AC-6: `rmx init` installs the cores and `--check` classes them --------------

def _init_then_check(tmp_path: Path, monkeypatch) -> None:
    """In a fresh git project under a fresh HOME: `rmx init` writes twelve agents (fifteen until
    row 1l retired ch-test-engineer, ch-implementer and ch-gap-master), nineteen project commands
    and the two user-level ones; `--check` prints each `generated` and exits
    0; no pack file is installed (nothing selects a stack before H1.c)."""
    root, proj = _iu.sandbox()
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))       # the child's HOME (`run_rmx` passes it)
    _git(proj, "init", "-q")
    r = _iu.rmx(root, "init", timeout=120)
    init_out = _iu.out_of(r)
    assert r.returncode == 0, init_out
    c = _iu.check(root, timeout=120)
    out = _iu.out_of(c)
    ctx = f"rmx init:\n{init_out}\n--check (exit {c.returncode}):\n{out}"
    want_agents = sorted(f"{a}.md" for a in ("gmd-curator",) + _iu.CORE_ROLES)
    want_cmds = sorted(f"{x}.md" for x in _iu.SDD_COMMANDS + _iu.SESSION_COMMANDS)
    want_user = sorted(f"{x}.md" for x in _iu.USER_COMMANDS)
    have_agents = sorted(p.name for p in (proj / ".claude" / "agents").glob("*.md"))
    have_cmds = sorted(p.name for p in (proj / ".claude" / "commands").glob("*.md"))
    have_user = sorted(p.name for p in (home / ".claude" / "commands").glob("*.md"))
    assert (len(want_agents), len(want_cmds), len(want_user)) == (12, 19, 2)
    assert (have_agents, have_cmds, have_user) == (want_agents, want_cmds, want_user), (
        f"agents missing {sorted(set(want_agents) - set(have_agents))}, extra "
        f"{sorted(set(have_agents) - set(want_agents))}; commands missing "
        f"{sorted(set(want_cmds) - set(have_cmds))}, extra "
        f"{sorted(set(have_cmds) - set(want_cmds))}; user-level {have_user}\n{ctx}")
    assert c.returncode == 0, ctx
    not_generated = ([f".claude/agents/{n}" for n in want_agents]
                     + [f".claude/commands/{n}" for n in want_cmds]
                     + [f"~/.claude/commands/{n}" for n in want_user])
    not_generated = [f for f in not_generated if not _iu.lines_with(out, "generated", f)]
    assert not not_generated, f"not classed generated: {not_generated}\n{ctx}"
    roles = _iu.packaged_agent_names()
    stray = sorted(p.relative_to(proj).as_posix()
                   for p in (proj / ".claude").rglob("*")
                   if p.is_file() and _iu.pack_of(
                       p.relative_to(proj / ".claude").as_posix(), roles))
    assert not stray, f"`rmx init` installed pack files: {stray}\n{ctx}"
    packs = _iu.pack_files(_iu.packaged_tree(), roles)
    stacks = {stack for _, stack in packs.values()}
    _assert_not_selected_line(out, len(packs), stacks)


# ---- task-H1.c1 AC-1 and AC-9 (#d1, #d6) -----------------------------------------------------

_GIT_ID = ("-c", "user.name=rmx-test", "-c", "user.email=rmx-test@example.invalid",
           "-c", "commit.gpgsign=false")


def _tree(proj: Path) -> "dict[str, bytes]":
    """Every file of the project outside `.git/` and `.refmatrix/`."""
    return {p.relative_to(proj).as_posix(): p.read_bytes() for p in sorted(proj.rglob("*"))
            if p.is_file() and p.relative_to(proj).parts[0] not in (".git", ".refmatrix")}


def _no_roster(pythonpath: str) -> None:
    """AC-1 (#d1; M1). A project with no recorded roster renders and checks as I1.b1 left it:
    a second `--apply` without `--roster` changes no file and no `--check` text; the project is
    not composed (its tracked Dockerfile selects no pack, its overlay renders no skill, no other
    agent is installed, the flags file gains no D1 key); `--check` says so in ONE line; an
    edited agent is printed as drift and exit 0."""
    root, proj = _iu.sandbox()
    pp = dict(PYTHONPATH=pythonpath)
    _git(proj, "init", "-q")
    (proj / "Dockerfile").write_text("FROM scratch\n")
    _git(proj, "add", "Dockerfile")
    _git(proj, *_GIT_ID, "commit", "-q", "-m", "a docker project")
    agent = proj / _AGENT
    agent.parent.mkdir(parents=True, exist_ok=True)
    agent.write_text(_resources.files("refmatrix.templates.agents")
                     .joinpath("gmd-curator.md").read_text(encoding="utf-8"), encoding="utf-8")
    (proj / ".claude" / "agents" / "gmd-curator.local.md").write_text(
        "# gmd-curator overlay\n\nNO-ROSTER-OVERLAY-TEXT\n", encoding="utf-8")
    r = _iu.apply(root, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    first = _tree(proj)
    c1 = _iu.check(root, **pp)
    out1 = _iu.out_of(c1)
    assert c1.returncode == 0, out1
    rec = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())
    composed = sorted({"roster", "stacks", "practices"} & set(rec))
    assert not composed, f"a project with no roster was recorded as composed: {composed}"
    assert sorted(p.name for p in (proj / ".claude" / "agents").iterdir()) == [
        "gmd-curator.local.md", "gmd-curator.md"], "--apply with no roster installed agents"
    assert not (proj / ".claude" / "skills" / "gmd-curator-local").exists(), (
        "--apply with no roster rendered the overlay as a skill")
    assert not (proj / ".claude" / "rules" / "stack-docker.md").exists(), (
        "--apply with no roster selected a pack")
    assert agent.read_bytes() == _resources.files("refmatrix.templates.agents").joinpath(
        "gmd-curator.md").read_bytes(), "--apply with no roster re-rendered the agent"
    roster_lines = [ln for ln in out1.splitlines() if "roster" in ln.lower()]
    assert len(roster_lines) == 1, (
        f"--check does not say, in one line, that no roster is recorded:\n{out1}")
    r = _iu.apply(root, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    changed = sorted(k for k in set(first) | set(_tree(proj))
                     if first.get(k) != _tree(proj).get(k))
    assert not changed, f"a second --apply with no roster changed files: {changed}"
    c2 = _iu.check(root, **pp)
    assert (c2.returncode, _iu.out_of(c2)) == (0, out1), (
        f"the --check text changed:\n{out1}\n---\n{_iu.out_of(c2)}")
    agent.write_text(agent.read_text() + "\nHAND-EDIT-c1: a project-local line.\n")
    c3 = _iu.check(root, **pp)
    out3 = _iu.out_of(c3)
    assert c3.returncode == 0, f"agent drift failed --check in a project with no roster:\n{out3}"
    assert _iu.lines_with(out3, "drift", "gmd-curator.md"), out3


_PACK_SHAPED = {
    ".claude/rules/stack-x.md": ("---\npaths: [\"**/*.x\"]\n---\n\n# x stack\n\nLOCAL-STACK-X\n",
                                 True),
    ".claude/skills/ch-builder-x/SKILL.md": (
        "---\nname: ch-builder-x\ndescription: \"A local cell.\"\n---\n\n# x\n\nLOCAL-CELL\n",
        True),
    ".claude/skills/ch-builder-local/SKILL.md": (
        "---\nname: ch-builder-local\ndescription: \"Hand-written.\"\n---\n\n# l\n\nHAND\n",
        False),
}


def _local_pack_name(pythonpath: str) -> None:
    """AC-9 (#d6; M11). In a composed project a local `stack-x.md`, a local `<role>-x` skill and
    a hand-written `<role>-local` with no overlay: `--apply` refuses (writes nothing) and
    `--check` exits 1, naming the file; the two pack-shaped names say "add the stack to the
    template". A local skill of another name is listed `local`."""
    root, proj = _iu.sandbox()
    pp = dict(PYTHONPATH=pythonpath)
    args = [a for a in _iu.APPLY_ARGS if a != "--force"]
    args.insert(1, "--no-git")
    r = _iu.rmx(root, *args, "--roster", "all", **pp)
    assert r.returncode == 0, _iu.out_of(r)
    c = _iu.check(root, **pp)
    assert c.returncode == 0, _iu.out_of(c)
    for rel, (text, pack_shaped) in _PACK_SHAPED.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        name = p.name if p.name != "SKILL.md" else p.parent.name
        before = _tree(proj)
        r = _iu.rmx(root, *args, **pp)
        out = _iu.out_of(r)
        assert r.returncode != 0, f"--apply accepted a local {rel}:\n{out}"
        assert _tree(proj) == before, f"--apply refused {rel} but wrote files"
        assert [ln for ln in out.splitlines() if name in ln], f"no line names {name}:\n{out}"
        if pack_shaped:
            assert "add the stack to the template" in out, out
        c = _iu.check(root, **pp)
        cout = _iu.out_of(c)
        assert c.returncode == 1, f"--check passed with a local {rel}:\n{cout}"
        assert [ln for ln in cout.splitlines() if name in ln], cout
        _shutil.rmtree(p.parent) if p.name == "SKILL.md" else p.unlink()
    mine = proj / ".claude" / "skills" / "my-notes" / "SKILL.md"
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_text("---\nname: my-notes\ndescription: \"Notes.\"\n---\n\n# n\n\nMINE\n")
    r = _iu.rmx(root, *args, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    c = _iu.check(root, **pp)
    cout = _iu.out_of(c)
    assert c.returncode == 0, cout
    assert _iu.lines_with(cout, "local", "my-notes"), f"my-notes is not listed local:\n{cout}"


_GIT_CASES = ["marked-body-rewritten", "unmarked-hook-listed", "marked-hook-unknown-name",
              # bsd-h1c2 r1 S4 (bug-394): an unmarked hook at a name refmatrix writes
              "unmarked-at-refmatrix-name"]
# task-I1.e AC-4 (D3): the generated commit-msg hook exists only where a check does.
_COMMIT_MSG_CASES = ["no-check-no-commit-msg", "check-off-no-commit-msg",
                     "check-renders-commit-msg", "commit-msg-edited", "commit-msg-removed"]


@pytest.fixture(scope="module")
def _no_check_site(tmp_path_factory):
    """A refmatrix that ships no packaged check (`build_no_check_site`): the child PYTHONPATH."""
    return _iu.overlay_pythonpath(_iu.build_no_check_site(tmp_path_factory.mktemp("nocheck")))


def _commit_msg_case(case: str, pp: str) -> None:
    """task-I1.e AC-4 (D3; M6). With the instructions option on: a project with no check unit
    (a refmatrix that ships none, and no local one) gets no `commit-msg` hook and `--check` is
    clean; with one local check the hook is rendered with the refmatrix marker and `--check`
    is clean; an edited hook body is drift naming `commit-msg`; a removed one is named too.
    With the option off, a check unit renders no hook. HEAD: no `commit-msg` is ever rendered,
    so the three `renders` cases fail."""
    root, proj = _iu.sandbox()
    _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                    timeout=10)
    if case != "no-check-no-commit-msg":
        _iu.install_check(proj, "i1e-ac4", "commit", "true", "I1E-AC4 check.")
    if case == "check-off-no-commit-msg":
        r = _iu.apply(root, git=True, PYTHONPATH=pp)
    else:
        r = _iu.apply_checks(root, PYTHONPATH=pp)
    assert r.returncode == 0, _iu.out_of(r)
    hook = _iu.commit_msg_hook(proj)
    if case in ("no-check-no-commit-msg", "check-off-no-commit-msg"):
        assert not hook.exists(), f"M6: a commit-msg hook was rendered for {case}"
        c = _iu.check(root, PYTHONPATH=pp)
        assert c.returncode == 0, _iu.out_of(c)
        return
    assert hook.is_file() and "# refmatrix" in hook.read_text(), (
        f"D3: no generated commit-msg hook carrying the refmatrix marker: {hook}")
    c = _iu.check(root, PYTHONPATH=pp)
    assert c.returncode == 0, f"--check is not clean after --apply:\n{_iu.out_of(c)}"
    if case == "check-renders-commit-msg":
        return
    if case == "commit-msg-edited":
        hook.write_text(hook.read_text() + "exit 0\n")
    else:
        hook.unlink()
    c = _iu.check(root, PYTHONPATH=pp)
    out = _iu.out_of(c)
    assert c.returncode == 1, f"{case}: --check passed:\n{out}"
    assert _iu.lines_with(out, "commit-msg"), f"{case}: commit-msg is not named:\n{out}"


@pytest.mark.parametrize("case", _GIT_CASES + _COMMIT_MSG_CASES)
def test_check_covers_git_hooks(case, request):
    """AC-5 (bug-209). Installed git hooks compare clean; a hook that keeps the refmatrix marker
    but runs another body (the pre-26.2 silent one) fails `--check`, named; a hook without the
    marker is listed, not failed. task-I1.e AC-4: the `commit-msg` cases (`_commit_msg_case`)."""
    if case in _COMMIT_MSG_CASES:
        return _commit_msg_case(case, request.getfixturevalue("_no_check_site"))
    root, proj = _iu.sandbox()
    _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                    timeout=10)
    r = _iu.apply(root, git=True)
    assert r.returncode == 0, _iu.out_of(r)
    hooks_dir = proj / ".git" / "hooks"
    hook = hooks_dir / "post-merge"
    assert hook.exists() and "# refmatrix" in hook.read_text(), hook
    r = _iu.check(root)
    assert r.returncode == 0, _iu.out_of(r)
    if case == "marked-body-rewritten":
        hook.write_text("#!/usr/bin/env bash\n# refmatrix: refresh after merge\n"
                        'rmx sync --since ORIG_HEAD >/dev/null 2>&1 || true\n')
        r = _iu.check(root)
        out = _iu.out_of(r)
        assert r.returncode == 1, f"a rewritten refmatrix git hook read as in sync:\n{out}"
        assert _iu.lines_with(out, "post-merge"), f"the drifted hook is not named:\n{out}"
        # m-1 (bsd-i1b1 r1): settings.json is in sync here; the failure line must not blame it.
        assert not _iu.lines_with(out, "hooks drift", "settings.json"), (
            f"a git-hook-only drift is reported as settings.json drift:\n{out}")
    elif case == "unmarked-at-refmatrix-name":
        # D8: a project's own post-commit is a local edit of refmatrix's hook (refmatrix's sync
        # never runs there): --check fails it with the --force line, as --apply skips it
        (hooks_dir / "post-commit").write_text("#!/bin/sh\necho mine\n")
        (hooks_dir / "post-commit").chmod(0o755)
        r = _iu.check(root)
        out = _iu.out_of(r)
        assert r.returncode == 1, f"S4: an unmarked post-commit passed --check:\n{out}"
        hit = _iu.lines_with(out, "local edit", "post-commit")
        assert hit and "--force" in hit[0], f"S4: no `local edit` line with --force:\n{out}"
    elif case == "marked-hook-unknown-name":
        # g-4 (bsd-i1b1 r1, mutant X3): a refmatrix-marked hook this version does not render
        # (one an older version installed) is drift: bug-209's own class.
        stale = hooks_dir / "pre-push"
        stale.write_text("#!/usr/bin/env bash\n# refmatrix: an older version's hook\n"
                         "rmx sync >/dev/null 2>&1 || true\n")
        stale.chmod(0o755)
        r = _iu.check(root)
        out = _iu.out_of(r)
        assert r.returncode == 1, f"a marked hook with no generated counterpart passed:\n{out}"
        assert _iu.lines_with(out, "pre-push"), f"the stale marked hook is not named:\n{out}"
    else:
        mine = hooks_dir / "pre-push"
        mine.write_text("#!/bin/sh\necho mine\n")
        mine.chmod(0o755)
        r = _iu.check(root)
        out = _iu.out_of(r)
        assert r.returncode == 0, f"a hook without the marker failed --check:\n{out}"
        assert _iu.lines_with(out, "pre-push"), f"the unmarked hook is not listed:\n{out}"


# ---- bsd-0900 r1 B2 (bug-406) and bug-400: every git-hook hint, followed ---------------------
#
# PATTERN hint-route-not-followed (#class-fix): a printed remedy is a claim, so a test follows
# it. The cases are derived from `hooks.GIT_HOOK_CLASSES`, every class `_check_git_hooks` can
# print, in both project kinds; a class with no plant fails, and a line printed around the table
# fails `test_git_hook_hint_guard[source]`. Each routed line is followed literally (`rmx ...` as
# printed, nothing added) and must turn current: the hook `generated`, or gone when the line
# says the route removes it, backed up when it says so. A route that names `--force` must need
# it (bug-400: plain `--apply` writes a missing hook, and `--force` also replaces every other
# local edit of the project); a route without it must leave the project's other local edit as
# it was.

import ast as _ast  # noqa: E402
import re as _re  # noqa: E402

# hooks.py's source, snapshotted at import (test_plan7_10_remedy_r4's guard: reading the source
# through the loaded module slices the current file with an already-loaded code object).
_HOOKS_SRC = Path(hooks_mod.__file__).read_text(encoding="utf-8")

_GIT_KINDS = ("uncomposed", "composed")
_OTHER_EDIT = Path(".claude") / "skills" / "self-audit" / "SKILL.md"
_HINT_RE = _re.compile(r"`(rmx [^`]+)`")
_MARKED = "#!/usr/bin/env bash\n# refmatrix: {what}\nrmx sync >/dev/null 2>&1 || true\n"


def _git_line_re(template: str) -> "_re.Pattern":
    parts = _re.split(r"\{(\w+)\}", template)
    return _re.compile("^" + "".join(_re.escape(p) if i % 2 == 0 else ".+?"
                                     for i, p in enumerate(parts)) + "$")


def _git_classes_of(line: str) -> "list[str]":
    return [c for c, t in hooks_mod.GIT_HOOK_LINES.items() if _git_line_re(t).match(line)]


def _git_project(kind: str, env: dict, *, git: bool = True, checks: bool = False):
    root, proj = _iu.sandbox()
    if git:
        _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                        timeout=10)
    if kind == "composed":
        (proj / ".claude").mkdir(parents=True, exist_ok=True)
        (proj / ".claude" / "rmx-hooks.json").write_text(json.dumps(
            {"flags": {}, "roster": {"agents": [], "commands": []}}) + "\n")
    r = _iu.apply_checks(root, **env) if checks else _iu.apply(root, git=True, **env)
    assert r.returncode == 0, f"fixture: the first --apply failed ({kind}):\n{_iu.out_of(r)}"
    return root, proj


def _plant_git(cls: str, kind: str, env: dict):
    """(root, project, the planted hook's rel or None, the planted bytes or None, undo) for one
    class of `_check_git_hooks`."""
    hooks_dir = Path(".git") / "hooks"
    if cls == "no-git":
        root, proj = _git_project(kind, env, git=False)
        return root, proj, None, None, None
    root, proj = _git_project(kind, env, checks=cls == "missing")
    hd = proj / hooks_dir

    def put(name: str, text: str):
        p = hd / name
        p.write_text(text)
        p.chmod(0o755)
        return f".git/hooks/{name}", p.read_bytes()
    if cls == "no-hooks-dir":
        _shutil.rmtree(hd)
        return root, proj, None, None, None
    if cls == "generated":
        return root, proj, ".git/hooks/post-commit", (hd / "post-commit").read_bytes(), None
    if cls == "unreadable":
        (hd / "post-commit").chmod(0)
        return root, proj, ".git/hooks/post-commit", None, lambda: (hd / "post-commit").chmod(
            0o755)
    if cls == "local":
        return (root, proj, *put("pre-push", "#!/bin/sh\necho mine\n"), None)
    if cls == "local-edit":
        return (root, proj, *put("post-commit", "#!/bin/sh\necho mine\n"), None)
    if cls == "not-rendered":
        return (root, proj, *put("commit-msg", hooks_mod.COMMIT_MSG_HOOK), None)
    if cls == "not-rendered-edited":
        return (root, proj, *put("commit-msg", hooks_mod.COMMIT_MSG_HOOK + "echo mine\n"), None)
    if cls == "unrendered-name":
        return (root, proj, *put("pre-push", _MARKED.format(what="an older version's hook")),
                None)
    if cls == "differs":
        return (root, proj, *put("post-commit", _MARKED.format(what="refresh after commit")),
                None)
    if cls == "missing":
        p = hd / "commit-msg"
        assert p.is_file(), (
            f"plant: --apply rendered no commit-msg hook in a {kind} project though a check is "
            "compiled and the instructions option is on (task-I1.e D3)")
        p.unlink()
        return root, proj, ".git/hooks/commit-msg", None, None
    pytest.fail(f"no plant for the git-hook class {cls!r}: add one, so its hint is followed")


def _git_line(out: str, rel: "str | None") -> "list[str]":
    if rel is None:
        return [ln for ln in out.splitlines() if ln.startswith("  git hooks:")]
    return [ln for ln in out.splitlines()
            if rel in ln and not ln.lstrip().startswith(("---", "+++"))]


def _hook_backups(env: dict) -> "list[Path]":
    d = Path(env["RMX_HOME"]) / "backups" / "instructions"
    return sorted(p for p in d.rglob("*") if p.is_file()) if d.is_dir() else []


def _follow(root: Path, proj: Path, env: dict, cls: str, rel: "str | None",
            planted: "bytes | None", line: str) -> None:
    """Follow every command `line` names, literally, and assert the line turns current."""
    hints = [h.split()[1:] for h in _HINT_RE.findall(line)]
    assert hints, f"{cls}: the line names no command: {line}"
    target = proj / rel if rel else None
    for args in hints:
        other = proj / _OTHER_EDIT
        assert other.is_file(), f"fixture: {_OTHER_EDIT} is not installed"
        other.write_text(other.read_text().rstrip("\n") + "\nThe project's own line.\n")
        edited = other.read_bytes()
        shown = "rmx " + " ".join(args)
        if "--force" in args:
            plain = [a for a in args if a != "--force"]
            r = _iu.rmx(root, *plain, timeout=180, **env)
            assert r.returncode == 0, f"`rmx {' '.join(plain)}` failed:\n{_iu.out_of(r)}"
            still = _git_line(_iu.out_of(_iu.check(root, **env)), rel)
            assert still and cls in _git_classes_of(still[0]), (
                f"bug-400: the {cls} line names `{shown}`, but `rmx {' '.join(plain)}` already "
                f"fixes it, and --force also replaces every other local edit:\n{line}")
        before = _hook_backups(env)
        r = _iu.rmx(root, *args, timeout=180, **env)
        assert r.returncode == 0, f"`{shown}` failed:\n{_iu.out_of(r)}"
        after = _iu.out_of(_iu.check(root, **env))
        now = _git_line(after, rel)
        assert not now or _git_classes_of(now[0]) == ["generated"], (
            f"B2: `{shown}`, which the {cls} line names, left it: {line.strip()}\n---\n"
            f"{now}")
        if "removes it" in line:
            assert not target.exists(), f"B2: `{shown}` did not remove {rel}"
        else:
            assert now, f"{cls}: `{shown}` left no line for {rel}:\n{after}"
        if "backs it up" in line and planted is not None:
            saved = [p for p in _hook_backups(env) if p not in before
                     and p.as_posix().endswith(rel) and p.read_bytes() == planted]
            assert saved, f"B2: `{shown}` promised a backup of {rel}; none holds its bytes"
        if "--force" not in args:
            assert other.read_bytes() == edited, (
                f"`{shown}` replaced the project's other local edit {_OTHER_EDIT}")


def _git_cases():
    # H1.c3 AC-24 (bug-408): the composed `missing` case runs like every other (its strict
    # xfail is gone with the fix)
    return [pytest.param(kind, cls, id=f"{kind}-{cls}")
            for kind in _GIT_KINDS for cls in hooks_mod.GIT_HOOK_CLASSES]


@pytest.mark.parametrize("kind,cls", _git_cases())
def test_every_git_hook_hint_works(kind, cls, tmp_path):
    """B2 (bug-406) and bug-400 (#class-fix of PATTERN hint-route-not-followed). Each class of
    `hooks.GIT_HOOK_CLASSES` is planted in a project of each kind; `--check` prints exactly that
    class for the planted hook; a line naming no command is current (or names the OS error);
    every command a line names is followed literally (`_follow`)."""
    env = {"RMX_HOME": str(tmp_path / "rmxhome")}
    root, proj, rel, planted, undo = _plant_git(cls, kind, env)
    try:
        c = _iu.check(root, **env)
        out = _iu.out_of(c)
        lines = _git_line(out, rel)
        assert len(lines) == 1, f"the {cls} plant did not print one line for {rel}:\n{out}"
        line = lines[0]
        assert _git_classes_of(line) == [cls], (
            f"the {cls} plant printed {_git_classes_of(line)} ({rel}): {line}")
        if not _HINT_RE.search(line):
            assert c.returncode == 0 or "Error" in line, (
                f"the {cls} line fails --check and names no command: {line}\n{out}")
            return
        _follow(root, proj, env, cls, rel, planted, line)
    finally:
        if undo is not None:
            undo()


_GUARD_CASES = ["source", "plant-bypass", "plant-class-without-plant", "plant-unfollowed-route"]
_BYPASS_SRC = '''
def _check_git_hooks(project_root, commit_msg=False):
    ok, lines = True, []
    lines.append(_git_hook_line("generated", rel="x"))
    lines.append(f"  drift     {rel}: a new class printed around the table")
    return ok, lines
'''


def _table_bypasses(src: str) -> "list[str]":
    """Every place in `_check_git_hooks` that puts something into its `lines` other than a
    `_git_hook_line(...)` call (or `_diff_lines(...)` for a diff): `lines.append/insert/extend`,
    `lines +=`, an assignment to `lines`, and a list in a `return`."""
    fn = next(n for n in _ast.walk(_ast.parse(src)) if isinstance(n, _ast.FunctionDef)
              and n.name == "_check_git_hooks")

    def call_of(n, *names) -> bool:
        return isinstance(n, _ast.Call) and getattr(n.func, "id", None) in names

    def entries_ok(v) -> bool:
        return isinstance(v, _ast.List) and all(call_of(e, "_git_hook_line") for e in v.elts)

    bad = []
    for n in _ast.walk(fn):
        if (isinstance(n, _ast.Call) and isinstance(n.func, _ast.Attribute)
                and getattr(n.func.value, "id", None) == "lines"):
            ok = (call_of(n.args[-1], "_git_hook_line") if n.func.attr in ("append", "insert")
                  else call_of(n.args[-1], "_diff_lines") or entries_ok(n.args[-1]))
            if not ok:
                bad.append(f"line {n.lineno}: {_ast.unparse(n)[:90]}")
        elif isinstance(n, _ast.AugAssign) and getattr(n.target, "id", None) == "lines":
            if not (call_of(n.value, "_diff_lines") or entries_ok(n.value)):
                bad.append(f"line {n.lineno}: {_ast.unparse(n)[:90]}")
        elif isinstance(n, (_ast.Assign, _ast.Return)):
            values = n.value.elts if isinstance(n.value, _ast.Tuple) else [n.value]
            for v in values:
                if isinstance(v, _ast.List) and not entries_ok(v):
                    bad.append(f"line {n.lineno}: {_ast.unparse(n)[:90]}")
    return bad


@pytest.mark.parametrize("case", _GUARD_CASES)
def test_git_hook_hint_guard(case, tmp_path):
    """The class test cannot be skipped. `source`: every line `_check_git_hooks` prints goes
    through `_git_hook_line` (the table) or `_diff_lines`. Planted must-fail cases: a line
    printed around the table is found; a class with no plant fails; a line whose route does not
    fix its state (a marked hook this version does not render, `--apply` named) fails
    `_follow`."""
    if case == "source":
        bad = _table_bypasses(_HOOKS_SRC)
        assert not bad, f"_check_git_hooks prints around GIT_HOOK_LINES: {bad}"
    elif case == "plant-bypass":
        assert _table_bypasses(_BYPASS_SRC), "the guard did not find a line printed around it"
    elif case == "plant-class-without-plant":
        with pytest.raises(pytest.fail.Exception):
            _plant_git("no-such-class", "uncomposed", {"RMX_HOME": str(tmp_path / "h")})
    else:
        env = {"RMX_HOME": str(tmp_path / "rmxhome")}
        root, proj, rel, planted, _undo = _plant_git("unrendered-name", "uncomposed", env)
        fake = f"  drift     {rel}: renders no such hook (`rmx install-hooks --apply`)"
        with pytest.raises(AssertionError):
            _follow(root, proj, env, "unrendered-name", rel, planted, fake)



# ---- H1.c3 AC-40 (bug-414): the hint census is a ratchet ------------------------------------
#
# PATTERN hint-route-not-followed `#census`: a function whose string literals name a
# backtick-quoted `rmx <verb>` prints a hint, and a hint is a claim that a test follows (B2's
# class fix). A hint lives in a class table that a derived test follows in every project kind
# (`_HINT_TABLES`), or in one of today's untabled scopes (`_UNTABLED_HINTS`, measured on the
# H1.c3 branch 2026-11-30: 103 of 107 scopes after 29.5's move; the install-hooks / init
# functions the census named next were tabled in this task, `cli/ingest_cmds.py`'s `init` after
# the move; `cli/admin_cmds.py`'s `install_hooks` holds only click help texts).
# A hint added in any other scope fails; a listed scope that no longer prints one fails until
# it is dropped from the list, so the list only shrinks. Docstrings are not hints.

_CENSUS_HINT_RE = _re.compile(r"`rmx [a-z]")
# {module:table}: the test that derives its cases from the table and follows every route
_HINT_TABLES = {
    "hooks.py:GIT_HOOK_LINES": "test_hooks_reproducible.py::test_every_git_hook_hint_works",
    "practices.py:PRACTICE_LINES": "test_composition.py::test_every_practice_hint_works",
    "compose.py:INSTALL_LINES": "test_composition.py::test_every_install_hint_works",
    "compose.py:USER_ROUTES": (
        "test_install_commands_user_level.py::test_every_user_level_hint_works"),
    "switches.py:SWITCH_LINES": "test_scan_prompt_dedup.py::test_every_switch_hint_works",
    # bug-619: the agent check (0930-B1) and the writer-swap refusal (0930-B2) print through
    # their tables
    "agent_ledger.py:CHECK_LINES": "test_hook_wiring.py::test_every_agent_check_hint_works",
    "daemon.py:SWAP_REFUSAL_LINES": (
        "test_ingest_partition_yield_race.py::test_every_swap_refusal_hint_works"),
    # bug-680: the check report's closing next step (bug-640's `--head`) prints through its table
    "checks.py:NEXT_STEP_LINES": (
        "test_instruction_dispatch.py::test_every_next_step_hint_works"),
    # task 26.5 (bsd-265's round, A4): `rmx memory organise`'s refusals and its deferred-bridge
    # line print through their table
    "memory_organise.py:ORGANISE_LINES": (
        "test_memory_organise.py::test_every_organise_hint_works"),
    # CF2 (0930-CF1, task-cf2 D2): every capability miss prints through its table
    "capabilities.py:CAPABILITY_LINES": (
        "test_hook_wiring.py::test_every_capability_hint_works"),
}
_UNTABLED_HINTS = {
    "brief.py": ("render_gmd",),
    "checks.py": ("load_checks",),
    "cli/__init__.py": ("_bridge_wait_for_active_job", "_get_reader", "_read_store",
        "_replica_read", "_replica_store", "_say_vector_delete_failures", "_store_rw"),
    # click `help=` texts naming the commands its hooks run, never a remedy line
    "cli/admin_cmds.py": ("install_hooks",),
    "cli/catalog_cmds.py": ("derive_denotes_cmd", "derive_log", "partition_drop",
        "partition_merge", "partition_rename", "rebuild", "repair_index", "replica_audit"),
    "cli/daemon_cmds.py": ("_respawn", "_verify_relaunch", "daemon_launchctl_install",
        "daemon_restart", "daemon_start", "daemon_status", "render_derive_warning"),
    # task 1k: `focus_context`'s render moved to `handoff.focus_context_lines` /
    # `fit_focus_lines` (one renderer for the command and the handoff file's focus block)
    "cli/focus_cmds.py": ("_file_under_active_subject", "focus_subject",
        "focus_subjects", "focus_summarize"),
    "cli/graph_cmds.py": ("canon_find", "canon_siblings", "coref_link_cmd"),
    "cli/grep_cmds.py": ("grep",),
    "cli/hub_cmds.py": ("_require_hub", "curator_scan", "curator_status", "hub_pause",
        "hub_start", "hub_status"),
    # task 1k D1: `start_bridge_job` holds the `--detach` refusal `ingest_gmd` printed (moved)
    "cli/ingest_cmds.py": ("_bail", "_sync_stale", "import_", "ingest_gmd", "start_bridge_job"),
    "cli/memory_cmds.py": ("memory_compile", "memory_get", "memory_recall", "memory_sync_disk"),
    "cli/query_cmds.py": ("describe",),
    "cli/search_cmds.py": ("context",),
    "cli/session_cmds.py": ("session_launchctl_install",),
    # task 1k: `_precompact_hook`'s deferral line no longer names a command (dropped)
    "cli/state_cmds.py": ("recall_state", "save_state"),
    "cli/vectors_cmds.py": ("embed_cmd",),
    "compose.py": ("__init__",),
    "consolidate.py": ("render_gmd",),
    "context.py": ("render_text_spans",),
    "daemon.py": ("_op_partition_merge", "_op_replica_merge", "_refuse_filesystem_ingest",
        "refuse_unsupervised_start", "spawn_daemon_subprocess"),
    "duckdb_catalog.py": ("CATALOG_DDL",),
    "handoff.py": ("_focus_digest", "_latest_savestate", "_ss_index_graph",  # 26.7, merged before this ratchet
        "fit_focus_lines", "focus_context_lines"),  # task 1k: moved from focus_cmds.focus_context
    "hooks.py": ("AGENT_BASHRC_SECTION", "CLAUDE_BRIEFING"),
    "hub.py": ("run",),
    "ingest.py": ("ingest_path",),
    "ingest_gmd.py": ("render_memory_embed_line",),
    "instructions.py": ("_read_table", "_with_check_text", "fire"),
    "launchctl.py": ("_refuse_dev_tree", "check", "check_hub", "kickstart"),
    "learn_switch.py": ("set_enabled",),
    "mcp.py": ("_target_root",),
    "memory_index.py": ("_assemble", "_render_entries", "ROUTES", "_tiered_body"),  # 26.7
    "primer.py": ("build_primer",),
    "search_hooks.py": ("GUARD_TEMPLATE", "REWRITER_TEMPLATE", "TEACH_TEMPLATE"),
    "session_launchctl.py": ("check",),
    "store.py": ("_note_vector_delete_failure", "link_cross_doc_coref"),
    "taxonomy.py": ("tag_warnings",),
    "upgrade.py": ("_default_restart", "dev_tree_message", "upgrade"),
    # 24.6 R1 (`ff6ead98`): the curator overflow trailer moved here from `cli/hub_cmds.py`
    # (`_trailer`, bug-563); a moved hint, the list does not grow
    "verbs.py": ("LEGACY_UNPAIRED", "MCP_ONLY", "_hub_rpc", "_local_id", "_resolve_concept_id",
        "_trailer", "curate", "local_write", "memory", "snapshot_read"),
}


def _hint_scopes(source: str) -> "dict[str, list[int]]":
    """{scope: [line, ...]} of every non-docstring string literal in `source` naming
    `rmx <verb>` in backticks; the scope is the innermost function, or at module level the name
    a constant is assigned to (a class table is one), else `<module>`."""
    tree = _ast.parse(source)
    docs = {id(n.body[0].value) for n in _ast.walk(tree)
            if isinstance(n, (_ast.Module, _ast.ClassDef, _ast.FunctionDef,
                              _ast.AsyncFunctionDef))
            and n.body and isinstance(n.body[0], _ast.Expr)
            and isinstance(n.body[0].value, _ast.Constant)}
    out: "dict[str, list[int]]" = {}

    def visit(node, scope):
        for ch in _ast.iter_child_nodes(node):
            s = scope
            if isinstance(ch, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
                s = ch.name
            elif scope == "<module>" and isinstance(ch, (_ast.Assign, _ast.AnnAssign)):
                t = ch.targets[0] if isinstance(ch, _ast.Assign) else ch.target
                s = t.id if isinstance(t, _ast.Name) else scope
            if (isinstance(ch, _ast.Constant) and isinstance(ch.value, str)
                    and id(ch) not in docs and _CENSUS_HINT_RE.search(ch.value)):
                out.setdefault(s, []).append(ch.lineno)
            visit(ch, s)
    visit(tree, "<module>")
    return out


def _hint_census(sources: "dict[str, str]") -> "set[str]":
    return {f"{m}:{s}" for m, src in sources.items() for s in _hint_scopes(src)}


def _ratchet(found: "set[str]", untabled: "dict[str, tuple]") -> "tuple[list, list, list]":
    """(new untabled scopes, listed scopes that print no hint, registered tables that hold
    none)."""
    allowed = {f"{m}:{f}" for m, fs in untabled.items() for f in fs}
    return (sorted(found - allowed - set(_HINT_TABLES)), sorted(allowed - found),
            sorted(set(_HINT_TABLES) - found))


def _package_sources() -> "dict[str, str]":
    src = _iu.SRC / "refmatrix"
    return {p.relative_to(src).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(src.rglob("*.py"))}


@pytest.mark.repo_guard("code")
@pytest.mark.parametrize("case", ["ratchet", "plant-new", "plant-gone", "plant-table-gone"])
def test_hint_census_ratchet(case):
    """AC-40 (bug-414). `ratchet`: every hint-printing scope of the package is a class table
    or listed in `_UNTABLED_HINTS`, every listed scope still prints one, and every registered
    table holds hints. Planted must-fail cases: a new function printing a hint is found; a
    listed scope that prints none is found; a registered table that holds none is found."""
    sources = _package_sources()
    if case == "plant-new":
        base, _gone, _t = _ratchet(_hint_census(sources), _UNTABLED_HINTS)
        sources["hooks.py"] += ("\n\ndef _planted():\n"
                                "    return 'run `rmx install-hooks --apply`'\n")
        new, _gone, _t = _ratchet(_hint_census(sources), _UNTABLED_HINTS)
        assert sorted(set(new) - set(base)) == ["hooks.py:_planted"], (
            f"the ratchet missed a planted hint: {new}")
        return
    if case == "plant-gone":
        untabled = {**_UNTABLED_HINTS, "hooks.py": ("_no_such_function",)}
        _new, gone, _t = _ratchet(_hint_census(sources), untabled)
        assert "hooks.py:_no_such_function" in gone, gone
        return
    if case == "plant-table-gone":
        sources["hooks.py"] = sources["hooks.py"].replace("GIT_HOOK_LINES", "_RENAMED")
        _new, _gone, tables = _ratchet(_hint_census(sources), _UNTABLED_HINTS)
        assert "hooks.py:GIT_HOOK_LINES" in tables, tables
        return
    new, gone, tables = _ratchet(_hint_census(sources), _UNTABLED_HINTS)
    assert not new, ("hint-printing functions outside a class table (PATTERN "
                     "hint-route-not-followed #class-fix; table each, with a derived "
                     "hint-following test): " + ", ".join(new))
    assert not gone, ("listed in _UNTABLED_HINTS but printing no hint now (drop them, so the "
                      "list only shrinks): " + ", ".join(gone))
    assert not tables, "registered hint tables that hold no hint: " + ", ".join(tables)

# ---- the fold of bsd-i1b1 r1: s-1 (no compiled file) and s-3 (a local unit at a packaged path)

@pytest.fixture(scope="module")
def _overlay_rule_only(tmp_path_factory):
    """task-I1.c: `_overlay` with every other packaged unit removed first (the I1.c denies,
    `practice/tdd`, H1.b's pack cells): a release that ships the one packaged rule only."""
    site = _iu.build_overlay_site(tmp_path_factory.mktemp("site-ruleonly"), strip_packaged=True)
    return _iu.overlay_pythonpath(site)


@pytest.fixture(scope="module")
def _overlay_no_units(tmp_path_factory):
    """task-I1.c: a refmatrix that ships no packaged unit (the release before the first
    denies). Since I1.c every release ships packaged denies, so a project whose layers compile
    to zero units exists only on such a release."""
    site = _iu.build_overlay_site(tmp_path_factory.mktemp("site-nounits"), ships=(),
                                  strip_packaged=True)
    return _iu.overlay_pythonpath(site)


@pytest.mark.parametrize("units", ["zero-units", "one-unit"])
def test_check_compiled_file_absent(units, _overlay_no_units):
    """s-1 (bsd-i1b1 r1, lead ruling (a)). In a git project whose layers compile to zero units,
    `--apply` writes no `.claude/rmx-instructions.json`, and the project is in sync without
    it: the absent file is `generated`, so release step 3 drops no new file into a consumer
    with no units (spec risk 3). With one local unit and no compiled file, `--check` exits 1
    naming it `missing`. task-I1.c: both cases run on a release that ships no packaged unit
    (`_overlay_no_units`); on this checkout's package every project compiles its packaged
    denies."""
    root, proj = _iu.sandbox()
    pp = dict(PYTHONPATH=_overlay_no_units)
    _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                    timeout=10)
    if units == "one-unit":
        _iu.install_local(proj, ids=("sample-deny",))
    r = _iu.apply(root, git=True, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    if units == "zero-units":
        # F11 (the fold's GREEN mutation): `--apply` itself writes no table where there is no
        # unit, so no new file lands in a consumer repo (ruling (a)); only then is the absence
        # the state `--check` has to read as in sync.
        assert not (proj / _iu.COMPILED).exists(), (
            f"--apply wrote {_iu.COMPILED} in a project with no units:\n{_iu.out_of(r)}")
    else:
        (proj / _iu.COMPILED).unlink()
    r = _iu.check(root, **pp)
    out = _iu.out_of(r)
    if units == "zero-units":
        assert r.returncode == 0, f"a unit-less project without a compiled file fails:\n{out}"
        assert _iu.lines_with(out, "generated", "rmx-instructions.json"), (
            f"the absent zero-unit compiled file is not classed generated:\n{out}")
    else:
        assert r.returncode == 1, f"a missing compiled file with a unit read as in sync:\n{out}"
        assert _iu.lines_with(out, "missing", "rmx-instructions.json"), out


@pytest.fixture(scope="module")
def _overlay_with_triggers(tmp_path_factory):
    """A refmatrix that ships a packaged deny and a packaged check (never installed: they
    compile from the package) beside the packaged rule."""
    site = _iu.build_overlay_site(tmp_path_factory.mktemp("site-s3"),
                                  ships=("rules/sample-packaged-rule.md",
                                         "triggers/sample-packaged-deny.md",
                                         "checks/sample-packaged-check.md"))
    return _iu.overlay_pythonpath(site)


@pytest.mark.parametrize("layer", ["triggers/sample-packaged-deny.md",
                                   "checks/sample-packaged-check.md"])
def test_apply_refuses_a_local_unit_at_a_packaged_path(layer, _overlay_with_triggers):
    """s-3 (bsd-i1b1 r1). Packaged triggers and checks are never installed, so a local file at
    a packaged trigger's or check's `.claude/` path is not an installed copy: it is a local
    unit the loader used to drop silently (`--apply` exit 0, `--check` then asked for
    `--apply --force`, which installs no trigger). It is refused, named."""
    root, proj = _iu.sandbox()
    pp = dict(PYTHONPATH=_overlay_with_triggers)
    r = _iu.apply(root, **pp)
    assert r.returncode == 0, _iu.out_of(r)
    before = _iu.compiled_bytes(proj)
    kind = "deny" if layer.startswith("triggers/") else "check"
    sample = _iu.sample_path("sample-deny" if kind == "deny" else "sample-check")
    local = proj / ".claude" / layer
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(sample.read_text().replace(f"id: sample-{kind}\n", "id: local-shadow\n", 1))
    r = _iu.apply(root, **pp)
    err = r.stderr or ""
    assert r.returncode != 0, (
        f"a local unit at a packaged path was accepted (dropped):\n{_iu.out_of(r)}")
    assert "duplicate path with a packaged unit" in err, err
    assert layer in err, f"stderr does not name {layer}:\n{err}"
    assert _iu.compiled_bytes(proj) == before, "a refused --apply changed the compiled file"


# ---- task-I1.b2 AC-1: the recorded `instructions` option through `rmx install-hooks` ----------
#
# task-I1.b #c-flag / task-I1.b2 #d10: `--apply --instructions <events>` records the list in
# `.claude/rmx-hooks.json` and renders the instruction entries of those events; a later plain
# `--apply` keeps the recorded value; a flags file without the key renders exactly as before.
# `--check` is clean after `--apply` in both. Through the dev `rmx` in the sandbox project.

import os  # noqa: E402

from tests import instruction_units_support as _iu2  # noqa: E402


def _installed_hooks(proj: Path) -> dict:
    return json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]


def _instruction_cmds(hooks: dict) -> "list[tuple[str, str | None, str]]":
    return [(ev, e.get("matcher"), hk["command"]) for ev, ents in hooks.items() for e in ents
            for hk in e.get("hooks", [])
            if _iu2.MARKER_NEEDLE in hk.get("command", "")
            or _iu2.LOADED_NEEDLE in hk.get("command", "")]


@pytest.mark.parametrize("option", ["on", "off"])
def test_instructions_option_is_recorded_and_checked(option):
    """AC-1 (CLI half). `on`: `rmx install-hooks --apply --instructions
    PreCompact,SessionStart,InstructionsLoaded` exits 0, records `flags.instructions` (those
    three events), installs exactly the three instruction commands (PreCompact marker,
    SessionStart(compact|clear) marker, InstructionsLoaded `rules loaded`), and `--check` is
    clean; a second `--apply` with no `--instructions` keeps the recorded list and `--check`
    stays clean. `off`: no `--instructions` -> no `instructions` key is recorded, no instruction
    command is installed, `--check` clean (HEAD's behaviour; the case guards the opt-in).
    HEAD: `--instructions` is not an option (click usage error, exit 2)."""
    root, proj = _iu.sandbox()
    extra = ("--instructions", _iu2.INSTRUCTIONS_ARG) if option == "on" else ()
    r = _iu.rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
                "--no-search", "--apply", "--force", *extra)
    assert r.returncode == 0, _iu.out_of(r)
    rec = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())["flags"]
    got = _instruction_cmds(_installed_hooks(proj))
    if option == "off":
        assert "instructions" not in rec, rec
        assert not got, got
    else:
        assert isinstance(rec.get("instructions"), list) and set(rec["instructions"]) == set(
            _iu2.INSTRUCTION_EVENTS), f"#c-flag: the option is not recorded: {rec}"
        assert len(got) == 3, got
        assert sorted(ev for ev, _m, _c in got) == sorted(_iu2.INSTRUCTION_EVENTS), got
        assert [m for ev, m, _c in got if ev == "SessionStart"] == ["compact|clear"], got
    c = _iu.check(root)
    assert c.returncode == 0, f"AC-1: --check is not clean after --apply:\n{_iu.out_of(c)}"
    if option == "on":
        r = _iu.apply(root)
        assert r.returncode == 0, _iu.out_of(r)
        rec = json.loads((proj / ".claude" / "rmx-hooks.json").read_text())["flags"]
        assert set(rec.get("instructions") or ()) == set(_iu2.INSTRUCTION_EVENTS), (
            f"#c-flag: a plain --apply dropped the recorded option: {rec}")
        assert len(_instruction_cmds(_installed_hooks(proj))) == 3
        c = _iu.check(root)
        assert c.returncode == 0, _iu.out_of(c)


_GUARD_PATHS = ["check-recorded-unknown-event", "apply-unknown-event", "loaded-unreadable-file"]


@pytest.mark.parametrize("path", _GUARD_PATHS)
def test_instruction_guards(path):
    """bsd-i1b2 r1 S3: three guards GREEN showed once by hand, pinned. Each passes at c3df67a2
    (existing behaviour; these pin it).
    `check-recorded-unknown-event`: a recorded `flags.instructions` naming an unknown event
    makes `rmx install-hooks --check` exit 1 naming it (`hooks.check`), never a traceback.
    `apply-unknown-event`: `--apply --instructions bogus` exits 1 (never click's 2) naming
    `bogus`, and writes no flags file. `loaded-unreadable-file`: the generated `rmx rules loaded`
    on a real unreadable (0000) CLAUDE.md still appends its row, `bytes` null, and exits 1 with
    one stderr line."""
    root, proj = _iu.sandbox()
    base = ("install-hooks", "--no-git", "--no-briefing", "--no-agent-env", "--no-search",
            "--apply", "--force")
    if path == "check-recorded-unknown-event":
        r = _iu.rmx(root, *base, "--instructions", _iu2.INSTRUCTIONS_ARG)
        assert r.returncode == 0, _iu.out_of(r)
        fp = proj / ".claude" / "rmx-hooks.json"
        rec = json.loads(fp.read_text())
        rec["flags"]["instructions"] = ["PreCompact", "Bogus"]
        fp.write_text(json.dumps(rec, indent=2) + "\n")
        c = _iu.check(root)
        out = _iu.out_of(c)
        assert c.returncode == 1 and "Traceback" not in out, (c.returncode, out[-1500:])
        assert _iu.lines_with(out, "Bogus"), f"the unknown event is not named:\n{out}"
    elif path == "apply-unknown-event":
        r = _iu.rmx(root, *base, "--instructions", "bogus")
        out = _iu.out_of(r)
        assert r.returncode == 1, f"want exit 1 (never 2), got {r.returncode}:\n{out}"
        assert "bogus" in out and "Traceback" not in out, out
        assert not (proj / ".claude" / "rmx-hooks.json").exists(), "a refused --apply wrote flags"
    else:
        rproj = Path(proj).resolve()
        hooks = _iu2.render_hooks(rproj)
        md = rproj / "CLAUDE.md"
        md.write_text("# Rules {#root}\n\nS3-UNREADABLE\n", encoding="utf-8")
        os.chmod(md, 0)
        try:
            env_in = _iu2.file_load_env(rproj, "s3guard01", md, reason="session_start")
            res = _iu2.fire(root, hooks, "InstructionsLoaded", "session_start", env_in)
        finally:
            os.chmod(md, 0o644)
        r = _iu2.result_of(res, _iu2.LOADED_NEEDLE)
        err = r.stderr.decode("utf-8", "replace")
        lines = [ln for ln in err.splitlines() if ln.strip()]
        assert r.returncode == 1 and "Traceback" not in err, (r.returncode, err[-800:])
        assert len(lines) == 1, lines
        rows, bad = _iu2.ledger_rows(_iu2.ledger_path(root))
        assert bad == 0 and len(rows) == 1, (bad, rows)
        assert rows[0]["bytes"] is None and rows[0]["unit"] == _iu2.path_hash_unit(md), rows


# ---- task-H1.c2 AC-12, AC-13: the four classes and the one way to replace (D7, D8) ----------
#
# A composed project (`--roster ch-alignment,ch-analyze`, a tracked Dockerfile so the docker
# pack's rule half is selected) holds one versioned file of each kind (`_iu.CLASS_FILES`). This
# checkout installs them; a later release of the package (`_iu.build_newer_site`: each of them
# bumped, the rows appended by the real script) classes this checkout's copies as `stale`.

_C2_ROSTER = "ch-alignment,ch-analyze"


@pytest.fixture(scope="module")
def _newer_minor(tmp_path_factory):
    """A refmatrix whose `CLASS_FILES` and recall-state are each one minor above this checkout's
    version: the child PYTHONPATH."""
    return _iu.build_newer_site(tmp_path_factory.mktemp("newer-minor"), "minor")


@pytest.fixture(scope="module")
def _newer_major(tmp_path_factory):
    """The same one major above: a pending major."""
    return _iu.build_newer_site(tmp_path_factory.mktemp("newer-major"), "major")


def _c2_args(*more: str, force: bool = False, git: bool = False) -> "list[str]":
    args = [a for a in _iu.APPLY_ARGS if a != "--force"]
    if not git:
        args.insert(1, "--no-git")
    return args + (["--force"] if force else []) + list(more)


def _c2_project(**extra) -> "tuple[Path, Path]":
    """A composed sandbox project installed by THIS checkout; (store root, project)."""
    root, proj = _iu.sandbox()
    _git(proj, "init", "-q")
    (proj / "Dockerfile").write_text("FROM scratch\n")
    _git(proj, "add", "Dockerfile")
    _git(proj, *_GIT_ID, "commit", "-q", "-m", "a docker project")
    r = _iu.rmx(root, *_c2_args("--roster", _C2_ROSTER), **extra)
    assert r.returncode == 0, _iu.out_of(r)
    for kind, (rel, _) in _iu.CLASS_FILES.items():
        assert (proj / rel).is_file(), f"fixture: the {kind} {rel} was not installed"
    return root, proj


def _without_stamp(text: str) -> str:
    return "".join(ln for ln in text.splitlines(keepends=True)
                   if not ln.lstrip().startswith("installed_from:"))


def _class_case(cls: str, kind: str, request) -> None:
    """AC-12 (D8; M13). On an agent, a command, a rule and a skill of a composed project:
    `current` (exit 0); `out of sync`: the stamp removed, as a copy written before H1.c2
    (exit 1; `--apply` restores it); `stale`: classed by a release that ships the file one minor
    above (`stale 1.0.0 -> 1.1.0` for a 1.0.0 file, exit 1); `pending-major`: the same one major
    above prints `pending major`; `local edit`: a hand edit (the diff, exit 1); `missing`
    (exit 1)."""
    root, proj = _c2_project()
    rel, trel = _iu.CLASS_FILES[kind]
    f = proj / rel
    pp: dict = {}
    if cls == "out-of-sync":
        text = f.read_text(encoding="utf-8")
        assert "installed_from:" in text, f"D7: the installed {rel} carries no stamp:\n{text}"
        f.write_text(_without_stamp(text), encoding="utf-8")
    elif cls == "stale":
        pp = dict(PYTHONPATH=request.getfixturevalue("_newer_minor"))
    elif cls == "pending-major":
        pp = dict(PYTHONPATH=request.getfixturevalue("_newer_major"))
    elif cls == "local-edit":
        f.write_text(f.read_text(encoding="utf-8") + "\nHAND-EDIT-C2: a project's own line.\n",
                     encoding="utf-8")
    elif cls == "missing":
        f.unlink()
    c = _iu.check(root, **pp)
    out = _iu.out_of(c)
    mine = _iu.lines_with(out, rel)
    if cls == "current":
        assert c.returncode == 0, out
        assert any(ln.strip().startswith("generated") and "current" in ln for ln in mine), (
            f"the {kind} is not classed current:\n{out}")
        return
    assert c.returncode == 1, f"--check passed with a {cls} {kind}:\n{out}"
    if cls == "out-of-sync":
        assert [ln for ln in mine if "out of sync" in ln], f"no `out of sync` line:\n{out}"
        r = _iu.rmx(root, *_c2_args())
        assert r.returncode == 0, _iu.out_of(r)
        assert "installed_from:" in f.read_text(encoding="utf-8"), "--apply did not re-stamp it"
        assert _iu.check(root).returncode == 0, "--check fails after --apply re-stamped it"
    elif cls in ("stale", "pending-major"):
        want = _iu.newer_pair(trel, "minor" if cls == "stale" else "major")
        hit = [ln for ln in mine if "stale" in ln and want in ln]
        assert hit, f"no `stale {want}` line for {rel}:\n{out}"
        assert ("pending major" in hit[0]) == (cls == "pending-major"), (
            f"`pending major` is {'missing from' if cls == 'pending-major' else 'on'} a "
            f"{cls} line: {hit[0]}")
        assert not [ln for ln in mine if "local edit" in ln], (
            f"M13: a stale copy was classed as a local edit:\n{out}")
    elif cls == "local-edit":
        assert [ln for ln in mine if "local edit" in ln], f"no `local edit` line:\n{out}"
        assert not [ln for ln in mine if "stale" in ln], (
            f"M13: a local edit was classed as stale:\n{out}")
        assert "HAND-EDIT-C2" in out, f"the local edit's diff is not shown:\n{out}"
    else:
        assert [ln for ln in mine if "missing" in ln], f"no `missing` line:\n{out}"


_REPLACE_CASES = ([f"{k}-{c}" for k in _C2_KINDS
                   for c in ("stale-replaced", "local-skipped", "force-backup",
                             "backup-unwritable")]
                  + [f"githook-{c}" for c in ("local-skipped", "force-backup",
                                              "backup-unwritable")]
                  + ["agent-dropped-preload", "command-dropped-preload", "core-force-backup",
                     # bsd-h1c2 r1 B1 (bug-391): every forced write keeps the copy's own id and
                     # names the preloads it drops; an id/skills-only core is current
                     "core-force-keeps-id", "core-id-skills-only-current",
                     "agent-local-edit-dropped"])
_OWN_HOOK = "#!/bin/sh\n# a project's own post-commit hook\necho mine\n"


def _backups(rmx_home: Path) -> "list[Path]":
    d = rmx_home / "backups" / "instructions"
    return sorted(p for p in d.rglob("*") if p.is_file()) if d.is_dir() else []


@pytest.mark.parametrize("case", _REPLACE_CASES)
def test_replace_with_backup(case, request, tmp_path):
    """AC-13 (D8; M14, M15). For an agent, a command, a rule, a skill and a git hook with no
    marker. `--apply` replaces a stale copy (a release that ships the file one minor above this
    checkout's) and the line names both versions, with no backup; a local edit is skipped,
    unchanged,
    with the `--force` line. `--apply --force` backs the old bytes up to
    `<user home>/backups/instructions/<project>-<stamp>/<path>`, then replaces the file. An
    unwritable backup directory: exit non-zero, the file and the rest of the project unchanged.
    `agent-dropped-preload` (bsd-h1c1 r1 S2, L332 (3)): a plain `--apply` that rewrites a
    hand-written `skills:` list names the entry it drops and how to bind it, and backs the copy
    up first."""
    kind, _, sub = case.partition("-")
    home = tmp_path / "rmxhome"
    env = dict(RMX_HOME=str(home))
    if case == "core-force-backup":
        return _core_force_backup(home, env, tmp_path)
    if kind == "core":
        return _core_own_parts(sub, home, env)
    root, proj = _c2_project(**env)
    if sub == "local-edit-dropped":
        return _local_edit_dropped(root, proj, home, env)
    if kind == "githook":
        rel = ".git/hooks/post-commit"
        f = proj / rel
        f.write_text(_OWN_HOOK)
        f.chmod(0o755)
    else:
        rel, trel = _iu.CLASS_FILES[kind]
        f = proj / rel
    git = kind == "githook"
    if sub == "stale-replaced":
        newer = request.getfixturevalue("_newer_minor")
        r = _iu.rmx(root, *_c2_args(), PYTHONPATH=newer, **env)
        out = _iu.out_of(r)
        assert r.returncode == 0, out
        assert _iu.NEWER_MARK in f.read_text(encoding="utf-8"), (
            f"a plain --apply did not replace the stale {kind}:\n{out}")
        assert _iu.lines_with(out, rel.rsplit("/", 1)[-1], _iu.newer_pair(trel, "minor")), (
            f"the line does not name both versions:\n{out}")
        assert not _backups(home), f"a stale copy was backed up: {_backups(home)}"
        assert _iu.check(root, PYTHONPATH=newer).returncode == 0
        return
    if sub == "dropped-preload":
        mine = proj / ".claude" / "skills" / "my-skill" / "SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("---\nname: my-skill\ndescription: \"Mine.\"\n---\n\n# m\n\nMINE\n")
        text = f.read_text(encoding="utf-8")
        assert "\nskills:" not in text, f"fixture: {rel} has a generated list"
        lines = text.splitlines(keepends=True)
        lines.insert(lines.index("---\n", 1), "skills: [my-skill]\n")
        f.write_text("".join(lines), encoding="utf-8")
        edited = f.read_bytes()
        name = rel.rsplit("/", 1)[-1]
        c = _iu.out_of(_iu.check(root, **env))
        r = _iu.rmx(root, *_c2_args(), **env)
        out = _iu.out_of(r)
        assert r.returncode == 0, out
        # bsd-h1c2 confirm-2 h1c2-c2-S1: the route is the kind's (`compose._drop_hint`), in
        # --check and in the write line: an agent's preload is a SubagentStart bind; a command's
        # render has no `skills:` line and no bind names a command, so its route is the backup
        for where, text_ in (("--check", c), ("--apply", out)):
            hit = _iu.lines_with(text_, name, "my-skill")
            assert hit, f"S2: {where} does not name the dropped preload:\n{text_}"
            if kind == "agent":
                assert "bind" in hit[0], f"S2: {where} names no bind for an agent:\n{hit[0]}"
            else:
                assert "who: agent:" not in hit[0] and "bind my-skill" not in hit[0] and (
                    "backup" in hit[0]), (
                    f"h1c2-c2-S1: {where} sends a command's dropped preload to a bind:\n{hit[0]}")
        saved = _backups(home)
        assert [p for p in saved if p.read_bytes() == edited], (
            f"S2: the hand-written list was rewritten with no backup: {saved}")
        return
    if kind != "githook":
        f.write_text(f.read_text(encoding="utf-8") + "\nHAND-EDIT-C2B: kept until --force.\n",
                     encoding="utf-8")
    edited = f.read_bytes()
    if sub == "local-skipped":
        r = _iu.rmx(root, *_c2_args(git=git), **env)
        out = _iu.out_of(r)
        assert r.returncode == 0, out
        assert f.read_bytes() == edited, f"M14: a local edit was replaced without --force:\n{out}"
        hit = _iu.lines_with(out, "skip", rel.rsplit("/", 1)[-1])
        assert hit and "--force" in hit[0], f"no skip line naming --force:\n{out}"
        assert not _backups(home)
        return
    if sub == "force-backup":
        r = _iu.rmx(root, *_c2_args(force=True, git=git), **env)
        out = _iu.out_of(r)
        assert r.returncode == 0, out
        saved = _backups(home)
        hit = [p for p in saved if p.as_posix().endswith("/" + rel)]
        assert len(hit) == 1 and hit[0].read_bytes() == edited, (
            f"M15: the backup does not hold the old bytes at <stamp dir>/{rel}: {saved}")
        assert hit[0].parent.relative_to(home / "backups" / "instructions").parts[0].startswith(
            proj.name + "-"), f"the backup dir is not <project>-<stamp>: {hit[0]}"
        assert f.read_bytes() != edited, f"--force did not replace the {kind}"
        assert str(hit[0]) in out, f"the line does not name the backup:\n{out}"
        return
    # backup-unwritable: the backup directory's place is taken by a file
    (home / "backups").mkdir(parents=True, exist_ok=True)
    (home / "backups" / "instructions").write_text("not a directory\n")
    before = _tree(proj)
    hooks_before = {p.name: p.read_bytes() for p in (proj / ".git" / "hooks").iterdir()
                    if p.is_file()}
    r = _iu.rmx(root, *_c2_args(force=True, git=git), **env)
    out = _iu.out_of(r)
    assert r.returncode != 0, f"M15: --force went on after its backup failed:\n{out}"
    assert f.read_bytes() == edited, f"M15: the {kind} was replaced though its backup failed"
    assert "nothing was replaced" in out and rel.rsplit("/", 1)[-1] in out, out
    assert _tree(proj) == before, "a failed backup left other files written"
    assert {p.name: p.read_bytes() for p in (proj / ".git" / "hooks").iterdir()
            if p.is_file()} == hooks_before, "a failed backup left git hooks written"


def _core_force_backup(home: Path, env: dict, tmp_path: Path) -> None:
    """`core-force-backup` (H1.c1's hand-off to D8, #answer-2): in an UNCOMPOSED project (a
    flags file with no roster) `rmx init --force` still refreshes the packaged cores, and now
    backs up an edited one first instead of overwriting it with no way back."""
    root, proj = _iu.sandbox()
    _git(proj, "init", "-q")
    (proj / ".claude").mkdir(parents=True, exist_ok=True)
    (proj / ".claude" / "rmx-hooks.json").write_text('{"flags": {}}\n')
    agent = proj / ".claude" / "agents" / "gmd-curator.md"
    agent.parent.mkdir(parents=True)
    agent.write_text(_resources.files("refmatrix.templates.agents").joinpath("gmd-curator.md")
                     .read_text(encoding="utf-8") + "\nHAND-EDIT-CORE: a consumer's line.\n",
                     encoding="utf-8")
    edited = agent.read_bytes()
    r = _iu.rmx(root, "init", "--force", timeout=180, **env)
    out = _iu.out_of(r)
    assert r.returncode == 0, out
    assert "roster" not in json.loads((proj / ".claude" / "rmx-hooks.json").read_text()), (
        "fixture: rmx init composed a project that has a flags file")
    hit = [p for p in _backups(home) if p.as_posix().endswith("/.claude/agents/gmd-curator.md")]
    assert len(hit) == 1 and hit[0].read_bytes() == edited, (
        f"`rmx init --force` replaced an edited core with no backup: {_backups(home)}\n{out}")
    assert agent.read_bytes() != edited, "`rmx init --force` did not refresh the core"


# ---- bsd-h1c2 r1 B1 (bug-391): a forced write keeps the copy's generated parts --------------
#
# 0.88.0's consumers carry their own GMD `id:` and, from I1.d, hand-written `skills:` lines in
# their installed agents. The uncomposed `core` branch wrote the raw core under `--force`: the id
# was reset (bug-387's mechanism at the sibling branch) and the preload dropped unnamed; and a
# copy that differs only in those two lines read `generated` in `--check` but "differs" in the
# writer (two classifiers). The composed LOCAL_EDIT branch dropped a hand-written preload
# unnamed too.

def _uncomposed(root: Path, proj: Path) -> None:
    _git(proj, "init", "-q")
    (proj / ".claude").mkdir(parents=True, exist_ok=True)
    (proj / ".claude" / "rmx-hooks.json").write_text('{"flags": {}}\n')


def _own_parts(text: str, own_id: str, skills: str) -> str:
    lines = text.splitlines(keepends=True)
    close = lines.index("---\n", 1)
    lines = [f"id: {own_id}\n" if i < close and ln.startswith("id: ") else ln
             for i, ln in enumerate(lines)]
    lines.insert(lines.index("---\n", 1), f"skills: [{skills}]\n")
    return "".join(lines)


def _core_own_parts(sub: str, home: Path, env: dict) -> None:
    """`core-force-keeps-id`: `rmx init --force` on an uncomposed project replaces an edited
    core, backed up, with the project's own `id:` kept and the dropped `skills:` entry named
    with how to bind it. `core-id-skills-only-current`: a copy that differs from its core only
    in those two lines is current (the writer's class equals `--check`'s): not rewritten, not
    backed up, under `--force` too."""
    root, proj = _iu.sandbox()
    _uncomposed(root, proj)
    agent = proj / ".claude" / "agents" / "ch-architect.md"
    agent.parent.mkdir(parents=True)
    core = _resources.files("refmatrix.templates.agents").joinpath("ch-architect.md") \
        .read_text(encoding="utf-8")
    text = _own_parts(core, "consu/ch-architect", "self-audit")
    if sub == "force-keeps-id":
        text += "\nHAND-EDIT-B1: a consumer's own line.\n"
    agent.write_text(text, encoding="utf-8")
    before = agent.read_bytes()
    r = _iu.rmx(root, "init", "--force", timeout=180, **env)
    out = _iu.out_of(r)
    assert r.returncode == 0, out
    after = agent.read_text(encoding="utf-8")
    if sub == "id-skills-only-current":
        assert agent.read_bytes() == before, (
            f"B1: a copy differing only in its id and skills lines was rewritten:\n{out}")
        assert not _backups(home), f"B1: it was backed up: {_backups(home)}"
        assert _iu.lines_with(out, "ch-architect.md", "current"), out
        return
    assert "id: consu/ch-architect\n" in after, (
        f"B1: `rmx init --force` reset the project's own id:\n{after[:300]}")
    assert "HAND-EDIT-B1" not in after, "--force did not replace the edited core"
    hit = _iu.lines_with(out, "ch-architect.md", "self-audit")
    assert hit and "bind" in hit[0] or hit and "re-add" in hit[0], (
        f"B1: the dropped preload is not named:\n{out}")
    # bsd-h1c2 confirm MEH: an uncomposed project's preloads are hand-written; the hint never
    # sends the user to edit a packaged skill's SKILL.md
    assert "SKILL.md" not in hit[0] and "re-add" in hit[0], (
        f"the uncomposed drop hint names the wrong route: {hit[0]}")
    saved = [p for p in _backups(home) if p.read_bytes() == before]
    assert saved, f"the edited core was not backed up: {_backups(home)}"


def _local_edit_dropped(root: Path, proj: Path, home: Path, env: dict) -> None:
    """`agent-local-edit-dropped`: in a composed project a hand-edited agent that also carries a
    hand-written `skills: [my-notes]`, replaced under `--force`: backed up, its own id kept and
    the dropped `my-notes` named."""
    f = proj / ".claude" / "agents" / "ch-alignment.md"
    mine = proj / ".claude" / "skills" / "my-notes" / "SKILL.md"
    mine.parent.mkdir(parents=True)
    mine.write_text("---\nname: my-notes\ndescription: \"Mine.\"\n---\n\n# m\n\nMINE\n")
    text = _own_parts(f.read_text(encoding="utf-8"), "proj/ch-alignment", "my-notes")
    f.write_text(text + "\nHAND-EDIT-B1C: a project line.\n", encoding="utf-8")
    before = f.read_bytes()
    r = _iu.rmx(root, *_c2_args(force=True), **env)
    out = _iu.out_of(r)
    assert r.returncode == 0, out
    after = f.read_text(encoding="utf-8")
    assert "id: proj/ch-alignment\n" in after and "HAND-EDIT-B1C" not in after, after[:300]
    hit = _iu.lines_with(out, "ch-alignment.md", "my-notes")
    assert hit and "bind" in hit[0], f"B1: the dropped preload is not named:\n{out}"
    assert [p for p in _backups(home) if p.read_bytes() == before], _backups(home)


# ---- bsd-h1c2 r1 B1, B2 (bug-391, bug-392): the class checks -------------------------------
#
# PATTERN write-outside-the-preflight: every writer of `install` / `rmx init` hands its targets
# to `compose.preflight_targets` (checked and backed up) before any write. Two guards: a runtime
# one, `compose.place` refuses a target no preflight saw; and a census of the writing calls in
# the install modules, each in a function that is either the one writer (`place`, the backup,
# the orphan sweep) or a named writer of a file D8 does not class. And one for B1: a
# `Decision(..., backup=True)` is built only in `compose._forced`, the one forced write that
# keeps the copy's generated parts.

_INSTALL_MODULES = ("compose.py", "hooks.py", "init_agents.py")
# {module: {function: why it may write}}: every other writing call in these modules fails
_WRITERS = {
    "compose.py": {"place": "the one writer: preflighted targets only (D8)",
                   "save": "Backup.save, the backup itself",
                   # bsd-0900 r1 B2 (bug-406): the sweep left write_files for one function
                   # that write_files and the git hooks share
                   "remove_orphans": "the orphan sweep: preflighted orphans only"},
    "hooks.py": {"record_flags": "the flags file (generator state, not a D8 artifact)",
                 "_install_claude_hooks": "settings.json (the generated hook block)",
                 "_install_agent_env": "~/.claude/agent-bashrc.sh and settings env",
                 "_reap_claude_hooks": "settings.json, rmx entries reaped",
                 "_remove_stale_sidecar": "the wholly generated sidecar, removed"},
    "init_agents.py": {},
}
_WRITE_CALLS = ("write_text", "write_bytes", "unlink", "rmdir", "chmod", "rename", "replace",
                "touch", "copyfile", "copy2", "rmtree", "move")


def _writing_calls(source: str) -> "list[tuple[str, str, int]]":
    """(enclosing function, call name, line) of every file-writing call in `source`."""
    import ast
    out = []

    def visit(node, fn):
        for child in ast.iter_child_nodes(node):
            name = fn
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = child.name
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute) \
                    and child.func.attr in _WRITE_CALLS:
                # `str.replace(a, b)` is not `Path.replace(target)`: only a one-argument call
                # can move a file
                if not (child.func.attr in ("replace", "rename") and len(child.args) != 1):
                    out.append((fn, child.func.attr, child.lineno))
            visit(child, name)
    visit(ast.parse(source), "<module>")
    return out


def _forced_outside(source: str) -> "list[int]":
    """Lines where a `Decision(...)` with a `backup=` other than the constant False is built
    outside `_forced`."""
    import ast
    bad = []

    def visit(node, fn):
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, (ast.FunctionDef,
                                                    ast.AsyncFunctionDef)) else fn
            if (isinstance(child, ast.Call) and isinstance(child.func, ast.Name)
                    and child.func.id == "Decision" and fn != "_forced"):
                for kw in child.keywords:
                    if kw.arg == "backup" and not (isinstance(kw.value, ast.Constant)
                                                   and kw.value.value is False):
                        bad.append(child.lineno)
            visit(child, name)
    visit(ast.parse(source), "<module>")
    return bad


_CENSUS_CASES = ["writers", "writers-plant", "forced", "forced-plant", "unpreflighted",
                 "unpreflighted-orphan", "force-orphan", "force-target", "preflighted-read",
                 "preflighted-read-plant"]


def _preflighted_readers(source: str) -> "list[str]":
    """Functions of compose.py that name `_PREFLIGHTED` other than its writer
    (`preflight_targets`) and its one check (`_preflighted`, H1.c3 AC-41): a writer that reads
    the set itself can skip the force it was checked under (bug-415)."""
    import ast
    out = []

    def visit(node, fn):
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, (ast.FunctionDef,
                                                    ast.AsyncFunctionDef)) else fn
            if (isinstance(child, ast.Name) and child.id == "_PREFLIGHTED"
                    and fn not in ("<module>", "preflight_targets", "_preflighted")):
                out.append(f"{fn}:{child.lineno}")
            visit(child, name)
    visit(ast.parse(source), "<module>")
    return out


@pytest.mark.parametrize("case", _CENSUS_CASES)
def test_every_install_writer_is_preflighted(case, tmp_path, monkeypatch):
    """B2's and B1's class checks (bug-392, bug-391). `writers`: each file-writing call in the
    install modules sits in a function `_WRITERS` names; `writers-plant`: a planted stray
    `write_bytes` in a new function is flagged. `forced`: every `Decision(..., backup=...)` is
    built in `compose._forced`; `forced-plant`: one built elsewhere is flagged.
    `unpreflighted`: `compose.place` refuses, by name and before writing, a target that no
    preflight saw. H1.c3 AC-39 (bug-413): `unpreflighted-orphan`, the same for the orphan sweep
    (`compose.remove_orphans`), so deleting its check fails a case. AC-41 (bug-415): a
    preflight records a target or an orphan for the force it was checked under, so a skipped
    local edit (`force-target`, a git hook) or edited orphan (`force-orphan`) is refused by a
    later forced write in the same process, which no writability check or backup preceded."""
    src = _iu.SRC / "refmatrix"
    if case == "writers":
        bad = [f"{m}:{line} {call}() in {fn}" for m in _INSTALL_MODULES
               for fn, call, line in _writing_calls((src / m).read_text())
               if fn not in _WRITERS[m]]
        assert not bad, ("writes outside the preflighted writer and the named non-D8 writers "
                         "(PATTERN write-outside-the-preflight):\n" + "\n".join(bad))
        return
    if case == "writers-plant":
        planted = (src / "hooks.py").read_text() + (
            "\n\ndef _planted(p):\n    p.write_bytes(b'x')\n")
        hits = [fn for fn, _, _ in _writing_calls(planted) if fn not in _WRITERS["hooks.py"]]
        assert hits == ["_planted"], f"the census missed a planted writer: {hits}"
        return
    if case == "forced":
        assert not _forced_outside((src / "compose.py").read_text()), (
            "a backup=True write is built outside compose._forced (bug-391)")
        return
    if case == "forced-plant":
        planted = (src / "compose.py").read_text() + (
            "\n\ndef _planted(d):\n    return Decision('write', d, '', backup=True)\n")
        assert _forced_outside(planted), "the forced-write check missed a planted Decision"
        return
    if case == "preflighted-read":
        bad = _preflighted_readers((src / "compose.py").read_text())
        assert not bad, ("_PREFLIGHTED read outside compose._preflighted, the one check of "
                         "the force a preflight covered (bug-415): " + ", ".join(bad))
        return
    if case == "preflighted-read-plant":
        planted = (src / "compose.py").read_text() + (
            "\n\ndef _planted(t):\n    return _key(t) in _PREFLIGHTED\n")
        assert [r for r in _preflighted_readers(planted) if r.startswith("_planted:")], (
            "the read check missed a planted reader")
        return
    from refmatrix import compose
    if case == "unpreflighted":
        target = tmp_path / "never-preflighted.md"
        with pytest.raises(compose.WriteOutsidePreflight) as e:
            compose.place(tmp_path, "never-preflighted.md", target, b"x", "packaged",
                          apply=True, force=False)
        assert "never-preflighted.md" in str(e.value) and not target.exists()
        return
    monkeypatch.setenv("RMX_HOME", str(tmp_path / "rmxhome"))
    rel = ".claude/skills/gone-pack/SKILL.md"
    target = tmp_path / rel
    target.parent.mkdir(parents=True)
    target.write_bytes(b"an edited orphan\n")
    if case == "unpreflighted-orphan":
        o = compose.Orphan(rel=rel, why="a pack file of a stack not selected", stale=True)
        with pytest.raises(compose.WriteOutsidePreflight) as e:
            compose.remove_orphans(tmp_path, [o], apply=True, force=False)
        assert rel in str(e.value) and target.exists(), (
            "bug-413: the orphan sweep removed an orphan no preflight saw")
        return
    if case == "force-orphan":
        o = compose.Orphan(rel=rel, why="a pack file of a stack not selected", stale=False)
        compose.preflight_targets(tmp_path, [], force=False, orphans=[o])
        with pytest.raises(compose.WriteOutsidePreflight) as e:
            compose.remove_orphans(tmp_path, [o], apply=True, force=True)
        assert rel in str(e.value) and target.exists(), (
            "bug-415: a forced sweep removed an edited orphan that a preflight without --force "
            "skipped (no writability check, no backup before the first write)")
        return
    hook = tmp_path / ".git" / "hooks" / "post-commit"
    hook.parent.mkdir(parents=True)
    hook.write_bytes(b"#!/bin/sh\necho mine\n")
    t = (".git/hooks/post-commit", hook, b"#!/bin/sh\necho generated\n", "githook")
    compose.preflight_targets(tmp_path, [t], force=False)
    with pytest.raises(compose.WriteOutsidePreflight) as e:
        compose.place(tmp_path, *t, apply=True, force=True)
    assert ".git/hooks/post-commit" in str(e.value) and b"mine" in hook.read_bytes(), (
        "bug-415: a forced write replaced a local edit that a preflight without --force "
        "skipped")


def _stale_same_version(tmp_path: Path) -> None:
    """`stale-same-version` (S2, bug-393): a release whose table records an older body of
    self-audit at 1.0.0 (`--history`, the real script), the version the template still has. A
    project holding that older body reads `stale`, not `local edit: it equals no released
    version`, and a plain `--apply` replaces it."""
    site = _iu.build_overlay_site(tmp_path / "site", ships=())
    templates = site / "refmatrix" / "templates"
    rel = "skills/self-audit/SKILL.md"
    older = (templates / rel).read_text(encoding="utf-8") + "\nAN OLDER 1.0.0 BODY.\n"
    old = tmp_path / "old" / rel
    old.parent.mkdir(parents=True)
    old.write_text(older, encoding="utf-8")
    r = _iu.versions_script("--templates", tmp_path / "old", "--versions",
                            templates / "VERSIONS.json", "--history")
    assert r.returncode == 0, f"fixture: --history failed:\n{r.stderr}"
    pp = dict(PYTHONPATH=_iu.overlay_pythonpath(site))
    root, proj = _c2_project(**pp)
    f = proj / ".claude" / rel
    f.write_text(older, encoding="utf-8")
    c = _iu.check(root, **pp)
    out = _iu.out_of(c)
    mine = _iu.lines_with(out, ".claude/" + rel)
    assert c.returncode == 1 and [ln for ln in mine if "stale" in ln], (
        f"S2: an older released body at the current version is not stale:\n{out}")
    assert not [ln for ln in mine if "local edit" in ln], out
    r = _iu.rmx(root, *_c2_args(), **pp)
    assert r.returncode == 0 and "AN OLDER" not in f.read_text(encoding="utf-8"), _iu.out_of(r)


# ---- H1.c3 AC-23..25 (bug-408): one commit-msg rule in every project kind ------------------
#
# task-I1.e D3: the generated `commit-msg` hook exists where the instructions option is on and
# the compiled table holds a check. Until H1.c3 `install` read the compiled table from the
# UNCOMPOSED render only (`artifacts`, None in a composed project) and the composed `--check`
# leg passed no rule at all, so no composed project got the hook (the dev tree among them) and
# `--check` never asked for it.

_C408_KINDS = ("uncomposed", "composed-empty", "composed-all")


def _c408_project(kind: str):
    root, proj = _iu.sandbox()
    _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                    timeout=10)
    if kind != "uncomposed":
        (proj / ".claude").mkdir(parents=True, exist_ok=True)
        roster = "all" if kind == "composed-all" else {"agents": [], "commands": []}
        (proj / ".claude" / "rmx-hooks.json").write_text(json.dumps(
            {"flags": {}, "roster": roster}) + "\n")
    return root, proj


@pytest.mark.parametrize("case", ["checks-on", "option-off", "init-then-instructions",
                                  "window-1", "window-1-stale-hook", "window-2-opt-in"])
@pytest.mark.parametrize("kind", _C408_KINDS)
def test_commit_msg_rendered_in_every_kind(kind, case):
    """AC-23 (bug-408, render) and AC-24 (check). With a check compiled (this checkout ships
    checks) and `--instructions` on, `install-hooks --apply` writes `.git/hooks/commit-msg` ==
    `COMMIT_MSG_HOOK` in each kind, and `--check` then demands exactly it: removed, `--check`
    exits 1 with the `missing` line. With the option off: no hook, and `--check` demands none.
    `init-then-instructions`: `rmx init`, then `--apply --instructions ...`, writes it too.
    Before H1.c3 both composed kinds fail: no hook is written.

    bug-441 (window 1): the hook blocks commits on check failures, which is window 2's install
    step, so it waits for the recorded `commit_msg` option (`--commit-msg`), default off.
    `window-1`: checks compiled, instructions on, the option off -> no hook, `--check` clean.
    `window-1-stale-hook`: a generated hook an earlier `--apply` wrote is removed by the next
    one and `--check` is clean. `window-2-opt-in`: `--commit-msg` writes the hook, a plain
    `--apply` keeps the recorded option and the hook, `--no-commit-msg` removes it."""
    if case.startswith("window-"):
        _bug441_window(kind, case)
        return
    if case == "init-then-instructions" and kind != "uncomposed":
        root, proj = _iu.sandbox()
        _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                        timeout=10)
        if kind == "composed-empty":
            (proj / ".claude").mkdir(parents=True, exist_ok=True)
            (proj / ".claude" / "rmx-hooks.json").write_text(json.dumps(
                {"flags": {}, "roster": {"agents": [], "commands": []}}) + "\n")
        r = _iu.rmx(root, "init", timeout=240)
        assert r.returncode == 0, _iu.out_of(r)[-2000:]
        r = _iu.apply_checks(root)
    elif case == "init-then-instructions":
        root, proj = _iu.sandbox()
        _subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True,
                        timeout=10)
        (proj / ".claude").mkdir(parents=True, exist_ok=True)
        (proj / ".claude" / "rmx-hooks.json").write_text('{"flags": {}}\n')
        r = _iu.rmx(root, "init", timeout=240)
        assert r.returncode == 0, _iu.out_of(r)[-2000:]
        r = _iu.apply_checks(root)
    else:
        root, proj = _c408_project(kind)
        r = _iu.apply_checks(root) if case != "option-off" else _iu.apply(root, git=True)
    assert r.returncode == 0, _iu.out_of(r)[-2000:]
    hook = _iu.commit_msg_hook(proj)
    if case == "option-off":
        assert not hook.exists(), f"M6: a commit-msg hook was rendered with the option off ({kind})"
        c = _iu.check(root)
        assert not [ln for ln in _iu.out_of(c).splitlines()
                    if "commit-msg" in ln and ln.lstrip().startswith("missing")], (
            f"--check demands a commit-msg the render does not write ({kind}):\n{_iu.out_of(c)}")
        return
    assert hook.is_file(), (
        f"bug-408: --apply --instructions wrote no commit-msg hook in a {kind} project though "
        "a check is compiled and the option is on")
    assert hook.read_text() == hooks_mod.COMMIT_MSG_HOOK, f"{kind}: not the generated hook"
    c = _iu.check(root)
    assert _iu.lines_with(_iu.out_of(c), "generated", ".git/hooks/commit-msg"), (
        f"--check does not read the commit-msg hook generated ({kind}):\n{_iu.out_of(c)}")
    hook.unlink()
    c = _iu.check(root)
    out = _iu.out_of(c)
    assert c.returncode == 1 and [ln for ln in out.splitlines()
                                  if ln.lstrip().startswith("missing") and "commit-msg" in ln], (
        f"bug-408: --check does not demand the commit-msg --apply renders ({kind}):\n{out}")


def _bug441_window(kind: str, case: str) -> None:
    root, proj = _c408_project(kind)
    hook = _iu.commit_msg_hook(proj)

    def clean_check(why: str):
        c = _iu.check(root)
        out = _iu.out_of(c)
        assert c.returncode == 0 and not [
            ln for ln in out.splitlines() if "commit-msg" in ln and ln.lstrip().startswith(
                ("missing", "drift"))], f"bug-441: --check not clean {why} ({kind}):\n{out}"
        return out

    if case == "window-2-opt-in":
        r = _iu.apply_checks(root, commit_msg=True)
        assert r.returncode == 0, _iu.out_of(r)[-2000:]
        assert hook.is_file() and hook.read_text() == hooks_mod.COMMIT_MSG_HOOK, (
            f"bug-441: --commit-msg wrote no generated commit-msg hook ({kind})")
        clean_check("with the window-2 option on")
        r = _iu.apply_checks(root, commit_msg=None)  # no --commit-msg: the recorded option is kept
        assert r.returncode == 0, _iu.out_of(r)[-2000:]
        assert hook.is_file(), f"bug-441: a plain --apply dropped the recorded option ({kind})"
        hook.unlink()
        c = _iu.check(root)
        assert c.returncode == 1 and _iu.lines_with(_iu.out_of(c), "missing", "commit-msg"), (
            f"bug-441: --check does not demand the hook with the option on ({kind})")
        r = _iu.apply_checks(root, commit_msg=None)     # the recorded option rewrites it
        assert hook.is_file(), _iu.out_of(r)[-2000:]
        r = _iu.apply_checks(root, commit_msg=False)
        assert r.returncode == 0 and not hook.exists(), (
            f"bug-441: --no-commit-msg left the hook ({kind}):\n{_iu.out_of(r)[-2000:]}")
        clean_check("after --no-commit-msg")
        return
    if case == "window-1-stale-hook":
        # what H1.c3 (an earlier --apply) left in a checkout: the generated hook, marker and all
        r = _iu.apply_checks(root, commit_msg=None)
        assert r.returncode == 0, _iu.out_of(r)[-2000:]
        hook.write_text(hooks_mod.COMMIT_MSG_HOOK)
        hook.chmod(0o755)
        r = _iu.apply_checks(root, commit_msg=None)
        assert r.returncode == 0, _iu.out_of(r)[-2000:]
        assert not hook.exists(), (
            f"bug-441: --apply left the blocking commit-msg hook in a window-1 checkout ({kind})")
        clean_check("after the stale hook was removed")
        return
    r = _iu.apply_checks(root, commit_msg=None)     # window 1: checks compiled, option on
    assert r.returncode == 0, _iu.out_of(r)[-2000:]
    assert not hook.exists(), (
        f"bug-441: --apply wrote the blocking commit-msg hook in a window-1 checkout ({kind})")
    clean_check("in window 1")


def _commit_msg_rule_problems(src: str) -> "list[str]":
    """AC-25's guard over hooks.py: every `_check_git_hooks(...)` call names its `commit_msg`
    (a leg that passes none is the composed leg's bug-408); every `wants_commit_msg(...)` call's
    compiled argument is not the constant None or a conditional with a None branch (the shape
    that read the uncomposed artifacts only)."""
    tree = _ast.parse(src)
    bad = []
    for n in _ast.walk(tree):
        if not isinstance(n, _ast.Call):
            continue
        name = getattr(n.func, "id", None)
        if name == "_check_git_hooks" and not any(k.arg == "commit_msg" for k in n.keywords) \
                and len(n.args) < 2:
            bad.append(f"line {n.lineno}: _check_git_hooks with no commit_msg")
        if name == "wants_commit_msg":
            arg = n.args[2] if len(n.args) > 2 else next(
                (k.value for k in n.keywords if k.arg == "compiled"), None)
            if arg is None or (isinstance(arg, _ast.Constant) and arg.value is None) or (
                    isinstance(arg, _ast.IfExp) and any(
                        isinstance(x, _ast.Constant) and x.value is None
                        for x in (arg.body, arg.orelse))):
                bad.append(f"line {n.lineno}: wants_commit_msg with no compiled bytes of its "
                           "kind")
    return bad


_COMMIT_MSG_PLANT = """
def _check_artifacts(project_root):
    if comp is not None:
        ok_git, git_lines = _check_git_hooks(project_root)
"""


@pytest.mark.parametrize("case", ["source", "plant-composed-leg-no-input"])
def test_commit_msg_one_rule(case):
    """AC-25 (bug-408, the class). `source`: every git-hook leg of hooks.py (install, the
    uncomposed and the composed `--check`) decides the commit-msg hook through
    `wants_commit_msg` with the compiled bytes of its kind. The planted must-fail: the composed
    leg calling `_check_git_hooks(project_root)` with no input is flagged."""
    if case == "source":
        src = (_iu.SRC / "refmatrix" / "hooks.py").read_text()
        bad = _commit_msg_rule_problems(src)
        assert not bad, f"bug-408: a git-hook leg decides commit-msg on no compiled bytes: {bad}"
        assert "def compiled_of(" in src, (
            "bug-408: no one function gives install the compiled bytes of its kind")
        return
    assert _commit_msg_rule_problems(_COMMIT_MSG_PLANT), (
        "the guard missed a composed leg with no commit_msg input")

