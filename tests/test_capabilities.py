"""CF2 (0930-CF1, POP row 6b): generated config is checked against the runtime that executes it.

Spec `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` `#red`: R1, R2, R5-R11 are
here; R3 and R4 are in `tests/test_hook_wiring.py`, R12 in `tests/test_instruction_checks.py`,
R13 in `tests/test_instruction_dispatch.py`, R14 in `tests/test_instruction_units.py`.

Every case runs in the per-test sandbox project, applied in a HOME of its own under the
sandbox's short root (`iu.short_home`), so the hook runtime `HOOK_ENV` resolves
(`$HOME/bin`, `$HOME/.local/bin`, then `$PATH`) is the test's: the dev `rmx` (`h.rmx_bin()`, first
on the sandbox PATH) unless the test plants the older runtime at `$HOME/bin/rmx`
(`iu.older_rmx`: a real click runtime with a command, an option form, a choice or a builtin
removed; a fake of the deployed binary, a process boundary, in workflow/test_mock_registry.md).
The checker is always `h.rmx_bin()`. A mod is the deploy tree `rmx mod enable` adds
(`iu.cf2_mod_home`: `<home>/refmatrix/mod` with the real `verb-schema.json` `modgen.render()`
writes, less any verb a case drops), enabled by running `rmx mod enable` for real.

Contracts RED pins where the spec leaves a choice (`workflow/implementation_summaries/
red-cf2.md` `#contracts`): a miss line names, on ONE line, the call, the runtime's path and
its version (R1, R5), and a body's file as `<path>:<line>` (R9); the module API R8 and R10
call is `render_needs(block, artifacts)` with `block` = `hooks.render_managed(...)` as returned
and `artifacts` = {the path an artifact is written to: its text}, `body_needs(path)`,
`missing(needs, manifest, tools)` with `tools` a set, a `Need` with `.kind` (`cli`) and
`.name` (the command path first, `rmx ` optional), and a `Miss` whose `repr` names its call.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import instruction_units_support as iu
from tests import task21_1_support as h
from tests.test_hook_wiring import (
    AGENT_CHECK_TYPE, _DEF_MCP_LIST, _agent_def, capability_hits,
)


def _version(binary: Path, root: Path, home: Path) -> str:
    """The version `<binary> version --json` reports (what a miss line names)."""
    r = subprocess.run([str(binary), "version", "--json"], env=iu.cf2_env(root, home),
                       cwd=str(root.parent), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, f"fixture: {binary} version --json: {r.stderr[-600:]}"
    return json.loads(r.stdout)["version"]


def _agent(proj: Path, tools: str) -> Path:
    d = proj / ".claude" / "agents"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{AGENT_CHECK_TYPE}.md"
    p.write_text(_agent_def(tools), encoding="utf-8")
    return p


def _git_init(proj: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "master", str(proj)], check=True,
                   capture_output=True, timeout=30)


def _check(root: Path, home: Path, **over) -> "tuple[int, str]":
    r = iu.cf2_rmx(root, home, "install-hooks", "--check", **over)
    return r.returncode, iu.out_of(r)


def _manifest(root: Path) -> dict:
    """This release's manifest, as `rmx version --json --cli` prints it (D2)."""
    r = iu.rmx(root, "version", "--json", "--cli")
    assert r.returncode == 0, (
        f"`rmx version --json --cli` exited {r.returncode}: {iu.out_of(r)[-800:]}")
    return json.loads(r.stdout)


def _call_name(need) -> str:
    return re.sub(r"^rmx\s+", "", str(need.name))


# ---- R1: a hook call the hook runtime lacks -----------------------------------------------------

# What the older runtime lacks, one plant per kind of name the walk must read (spec R1): a
# command (`handoff nudge`, a settings entry), a choice (`handoff agent --event check`), a git
# hook's command (`sync`), a check unit's builtin (`pop-in-commit`, the packaged unit's `run:`), a
# short option (`save-state`'s `-m`, PreCompact's checkpoint) and an `=` value (the local check
# unit below runs `rules check --on=release`; the runtime's `--on` lacks `release`).
_R1_DROP = dict(commands=("handoff nudge", "sync"), options=(("save-state", "-m"),),
                choices=(("handoff agent", "--event", "check"), ("rules check", "--on", "release")),
                builtins=("pop-in-commit",))
_R1_EQ_UNIT = "cf2-r1-eq-value"
# miss: the words its line holds besides the runtime path and version
_R1_LINES = {
    "command `handoff nudge`": ("handoff nudge", "UserPromptSubmit"),
    "choice `--event check`": ("handoff agent", "check", "PreToolUse"),
    "git hook `sync`": ("sync", "post-commit"),
    "builtin `pop-in-commit`": ("rules builtin", "pop-in-commit"),
    "short option `-m`": ("save-state", "-m"),
    "`=` value `--on=release`": ("rules check", "release"),
}


def test_check_names_a_hook_call_the_runtime_lacks():
    """CF2 R1 (D2, D3, `#builtins`): the project's installed config (settings entries, git
    hooks, the compiled table's check units) names what the older hook runtime at
    `$HOME/bin/rmx` lacks. `rmx install-hooks --check` (the checker `rmx_bin()`, which has all
    of it) exits 1 with one line per miss naming the call, its events, the runtime's path and
    version; the settings and artifact legs stay in sync. HEAD: exit 0."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r1")
    _git_init(proj)
    iu.install_check(proj, _R1_EQ_UNIT, "commit", "rmx rules check --on=release",
                     "CF2 R1: a check unit whose run passes an `=` value.")
    r = iu.cf2_apply(root, home, git=True)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    assert _R1_EQ_UNIT in iu.compiled_units(proj), "fixture: the local unit did not compile"
    older = iu.older_rmx(home, **_R1_DROP)
    ver = _version(older, root, home)
    rc, out = _check(root, home)
    assert rc == 1, f"--check passed a config its hook runtime cannot run (exit {rc}):\n{out[-3000:]}"
    missing = [k for k, words in _R1_LINES.items()
               if not iu.lines_with(out, *words, str(older), ver)]
    assert not missing, (f"no line names each of {missing} with the runtime {older} "
                         f"({ver}):\n{out[-3000:]}")
    assert "hooks in sync" in out and "out of sync" not in out, (
        f"the settings or artifact leg drifted; the plant is the runtime's only:\n{out[-3000:]}")


# ---- R2: an agent tool the session cannot serve -------------------------------------------------

@pytest.mark.parametrize("case", ["tool-unserved", "mod-off"])
def test_check_names_an_agent_tool_its_session_cannot_serve(case):
    """CF2 R2 (D2 `served_tools`, D3 agents): the project's `.claude/agents/` definition lists
    `mcp__rmx__*` tools. `tool-unserved`: the deploy mod is enabled (`rmx mod enable`, the user
    settings) and its schema lacks `rmx_focus_note`, which the agent lists: `--check` exits 1 with
    a line naming the agent, the tool and the mod's folder. `mod-off`: no settings scope names
    the mod, while the PROCESS env names it (`CLAUDE_CODE_PLUGIN_DIRS`, the mutant's input):
    exit 1, a line naming `rmx mod enable`. HEAD: exit 0."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r2")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    extra = {}
    if case == "tool-unserved":
        mod = iu.cf2_mod_home(home, drop_verbs=("rmx_focus_note",))
        en = iu.cf2_rmx(root, home, "mod", "enable")
        assert en.returncode == 0, iu.out_of(en)[-800:]
        _agent(proj, "[Read, Bash, mcp__rmx__context, mcp__rmx__focus_note]")
    else:
        mod = iu.cf2_mod_home(home)
        _agent(proj, _DEF_MCP_LIST)
        extra = {"CLAUDE_CODE_PLUGIN_DIRS": str(mod)}
    rc, out = _check(root, home, **extra)
    assert rc == 1, f"[{case}] --check passed an agent whose tools are not served (exit {rc}):\n{out[-3000:]}"
    if case == "tool-unserved":
        assert iu.lines_with(out, AGENT_CHECK_TYPE, "focus_note", str(mod)), (
            f"no line names the agent, `mcp__rmx__focus_note` and the mod {mod}:\n{out[-3000:]}")
    else:
        assert iu.lines_with(out, "rmx mod enable"), (
            f"the mod-off miss does not name `rmx mod enable`:\n{out[-3000:]}")


# ---- R5: --apply writes and says (Q-a) ----------------------------------------------------------

_R5_UNIT = "cf2-r5-builtin"


def test_apply_writes_and_says_what_its_runtime_lacks():
    """CF2 R5 (D3 `--apply`, Q-a; `#builtins` "Against Q-a"): the older hook runtime lacks
    `handoff nudge`, the choice `--event check` and the builtin `fixed-is-reachable`, which a
    local check unit runs. `rmx install-hooks --apply` (the checker `rmx_bin()`, which has the
    builtin, so the compile accepts the unit) exits 0, writes the settings and the table with
    the unit, and prints one miss line per capability naming the runtime, the builtin's among
    them. HEAD: no miss line."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r5")
    iu.install_check(proj, _R5_UNIT, "commit", "rmx rules builtin fixed-is-reachable",
                     "CF2 R5: a check unit whose builtin the hook runtime lacks.")
    older = iu.older_rmx(home, commands=("handoff nudge",),
                         choices=(("handoff agent", "--event", "check"),),
                         builtins=("fixed-is-reachable",))
    r = iu.cf2_apply(root, home)
    out = iu.out_of(r)
    missing = [what for what, words in {"handoff nudge": ("handoff nudge",),
                                        "--event check": ("handoff agent", "check"),
                                        "fixed-is-reachable": ("fixed-is-reachable",)}.items()
               if not iu.lines_with(out, *words, str(older))]
    assert not missing, f"--apply says no miss line for {missing} (runtime {older}):\n{out[-3000:]}"
    assert r.returncode == 0, f"--apply refused a config only its runtime lacks (Q-a):\n{out[-3000:]}"
    assert _R5_UNIT in iu.compiled_units(proj), "the table was not written with the unit"
    _rc, cout = _check(root, home)
    assert "hooks in sync" in cout, f"--apply did not write the render:\n{cout[-2000:]}"


# ---- R6: an unknown runtime fails --check closed (Q-c) ------------------------------------------

@pytest.mark.parametrize("case", ["no-cli", "no-rmx-on-path"])
def test_an_unknown_runtime_fails_check_closed(case):
    """CF2 R6 (D2 `runtime_manifest`, Q-c): `no-cli`: the hook runtime is a release from
    before CF2 (`version --cli` exits 2); `no-rmx-on-path`: no `rmx` on the hook PATH. `--check`
    exits 1 with the `runtime-unknown` line naming the runtime and the reason, never "fine".
    HEAD: exit 0."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r6")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    extra = {}
    if case == "no-cli":
        older = iu.older_rmx(home, options=(("version", "--cli"),))
        probe = subprocess.run([str(older), "version", "--json", "--cli"],
                               env=iu.cf2_env(root, home), capture_output=True, text=True,
                               timeout=120)
        assert probe.returncode == 2 and "--cli" in probe.stderr, (
            f"fixture: the runtime answers --cli: {probe.returncode} {probe.stderr[-400:]}")
        words = (str(older),)
    else:
        extra = {"PATH": "/usr/bin:/bin"}
        assert shutil.which("rmx", path="/usr/bin:/bin") is None, "fixture: rmx on /usr/bin:/bin"
        words = ("not on the hook PATH",)
    rc, out = _check(root, home, **extra)
    assert rc == 1, f"[{case}] --check read an unknown runtime as fine (exit {rc}):\n{out[-3000:]}"
    from refmatrix import capabilities
    hits = [x for x in capability_hits(capabilities.CAPABILITY_LINES["runtime-unknown"], out, "")
            if all(w in x for w in words)]
    assert hits, f"[{case}] no `runtime-unknown` line names {words}:\n{out[-3000:]}"


# ---- R7: a served install says nothing (no noise) -----------------------------------------------

_NOISE_RE = re.compile(r"capabilit(?:y|ies)|calls? rejected|call\(s\) rejected|hook runtime")


def test_a_served_install_says_nothing():
    """CF2 R7 (no noise): a composed install (`rmx init`: hooks, agents, bodies, the search
    scripts' `"$RMX" grep -E --limit 3`), the instructions option on with the commit-msg hook
    (check units), and the deploy mod enabled with this release's schema. `--check` exits 0 with
    no capability line; the generated SessionStart entry says none. A guard: green at HEAD."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r7")
    iu.cf2_mod_home(home)
    _git_init(proj)
    r = iu.cf2_rmx(root, home, "init")
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    r = iu.cf2_rmx(root, home, "install-hooks", "--apply", "--force", "--instructions",
                   iu.CHECK_EVENTS_ARG, "--commit-msg")
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    en = iu.cf2_rmx(root, home, "mod", "enable")
    assert en.returncode == 0, iu.out_of(en)[-800:]
    assert (home / ".claude" / "hooks" / "grep-tool-teach.sh").is_file(), (
        "fixture: the search scripts were not installed")
    rc, out = _check(root, home)
    noise = [ln for ln in out.splitlines() if _NOISE_RE.search(ln)]
    assert rc == 0 and not noise, f"a served install fails or says a miss ({rc}): {noise}\n{out[-3000:]}"
    hooks = iu.settings_hooks(proj)
    said, _res = iu.session_report(root, hooks, proj, "cf2r7sess", env=iu.cf2_env(root, home))
    noise = [ln for ln in said.splitlines() if _NOISE_RE.search(ln)]
    assert not noise, f"SessionStart said a miss of a served install: {noise}"


# ---- R8: the walk over the render, held to the real render --------------------------------------

_KNOWN_CALLS = ("scan-prompt", "memory recall", "handoff nudge", "handoff agent",
                "handoff remind", "rules fire", "focus hook", "sync", "grep", "rules builtin")


def _render_flags(kw: dict) -> dict:
    kw = dict(kw)
    ins = kw.pop("instructions")
    f = {"search": True, "primer": True, **kw}
    if ins is not None:
        f["instructions"] = list(ins)
    return f


def test_every_rendered_rmx_call_is_in_its_own_manifest():
    """CF2 R8 (D2 `render_needs`, `rmx_calls`; risk "the parser"): under every `_CENSUS_OPTIONS`
    setting (search and primer on), `render_needs` over `hooks.render_managed` plus the written
    artifacts (the generated git hooks, the search scripts, the compiled table) sees at least
    the known calls, `_counted`'s `$( { ... } )` bodies and the script's `"$RMX" grep` among them,
    and every call resolves in this release's own manifest (`rmx version --json --cli`). A
    planted `rmx planted --now` entry is the one miss. HEAD: `No such option: --cli`."""
    from tests.test_hook_wiring import _CENSUS_OPTIONS
    root, proj = iu.sandbox()
    manifest = _manifest(root)
    r = iu.apply(root)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    from refmatrix import capabilities, hooks, search_hooks
    artifacts = {f".git/hooks/{n}": s for n, s in hooks.GENERATED_GIT_HOOKS.items()}
    artifacts.update({f"~/.claude/hooks/{n}": s for n, s in search_hooks.render_scripts().items()})
    artifacts[str(iu.COMPILED)] = (proj / iu.COMPILED).read_text(encoding="utf-8")
    seen: "set[str]" = set()
    bad = {}
    for name, kw in _CENSUS_OPTIONS.items():
        needs = capabilities.render_needs(hooks.render_managed(proj, _render_flags(kw)),
                                          artifacts)
        seen |= {_call_name(n) for n in needs if n.kind == "cli"}
        misses = capabilities.missing(needs, manifest, set())
        if misses:
            bad[name] = [repr(m) for m in misses]
    absent = [k for k in _KNOWN_CALLS if not any(s == k or s.startswith(k + " ") for s in seen)]
    assert not absent, f"the walk sees too little of the render: {absent} not in {sorted(seen)}"
    assert not bad, f"rendered calls this release's own manifest lacks, by option: {bad}"
    block = hooks.render_managed(proj, _render_flags(_CENSUS_OPTIONS["all"]))
    block["hooks"].setdefault("UserPromptSubmit", []).append({"hooks": [
        {"type": "command", "command": hooks.HOOK_ENV + "rmx planted --now"}]})
    misses = capabilities.missing(capabilities.render_needs(block, artifacts), manifest, set())
    assert len(misses) == 1 and "planted" in repr(misses[0]), (
        f"the planted call is not the one miss: {[repr(m) for m in misses]}")


# ---- R9: a body route the hook runtime lacks (D3b) ----------------------------------------------

# Picked from R10's walk of the installed bodies (red-cf2's scan at adf55611): `rmx task pop`
# is named in a fence only (`.claude/commands/stash-pop.md`), `rmx vacuum` inline only (the
# briefing), and `rmx list-entities --kind concept` passes a choice value in a fence (the
# briefing). None of them is a hook call.
# route: (the file, the text that finds its line, the words its miss line holds)
_R9_DEAD = {
    "task pop": (".claude/commands/stash-pop.md", "rmx task pop", ("task pop",)),
    "vacuum": (".refmatrix/CLAUDE.md", "`rmx vacuum", ("vacuum",)),
    "list-entities --kind concept": (".refmatrix/CLAUDE.md", "rmx list-entities --kind concept",
                                     ("list-entities", "concept")),
    "planted-edit": (".claude/commands/detour.md", "rmx planted-edit", ("planted-edit",)),
}
_R9_EDIT = ("\n```bash\nrmx planted-edit --now\nrmx <verb> --help\n```\n\n"
            "```bash example\nrmx planted-example --now\n```\n")


def _line_of(path: Path, needle: str) -> int:
    for n, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if needle in ln:
            return n
    raise AssertionError(f"fixture: {path} holds no {needle!r}")


def test_check_names_a_body_route_the_runtime_lacks():
    """CF2 R9 (D3b): after `rmx init`, the older hook runtime lacks `task pop` (named in an
    installed body's fence), `vacuum` (named inline) and the `concept` choice of
    `list-entities --kind` (a fence); an installed command copy is edited locally to add a fenced
    `rmx planted-edit`, beside a `<verb>` placeholder and a `bash example` fence. `--check`
    exits 1 with one line per dead route naming `<file>:<line>`, the call and the runtime; the
    placeholder and the example are named on no runtime line. HEAD: no such line."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r9")
    _git_init(proj)
    r = iu.cf2_rmx(root, home, "init")
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    with (proj / ".claude" / "commands" / "detour.md").open("a", encoding="utf-8") as fh:
        fh.write(_R9_EDIT)
    older = iu.older_rmx(home, commands=("task pop", "vacuum"),
                         choices=(("list-entities", "--kind", "concept"),))
    rc, out = _check(root, home)
    missing = []
    for call, (rel, needle, words) in _R9_DEAD.items():
        where = f"{rel}:{_line_of(proj / rel, needle)}"
        if not iu.lines_with(out, where, *words, str(older)):
            missing.append(f"{call} at {where}")
    assert not missing, (f"no line names each dead route {missing} with the runtime {older} "
                         f"(exit {rc}):\n{out[-3000:]}")
    assert rc == 1, f"--check passed dead body routes (exit {rc})"
    flagged = [ln for ln in out.splitlines() if str(older) in ln
               and ("planted-example" in ln or "<verb>" in ln)]
    assert not flagged, f"a placeholder or an example fence was read as a route: {flagged}"


# ---- R10: no packaged body names a route its release lacks (D3b) --------------------------------

_R10_PLANT = ("\n```bash\nrmx planted --now\n```\n\nSee `rmx <verb> --help`.\n\n"
              "```bash example\nrmx planted-example\n```\n\n```text\nrmx planted-text\n```\n")


@pytest.mark.repo_guard("code", "process")
def test_no_packaged_body_names_a_route_its_release_lacks(tmp_path):
    """CF2 R10 (D3b, bug-624): every packaged template body (`src/refmatrix/templates/**/*.md`)
    and the briefing (`hooks.CLAUDE_BRIEFING`) walked through `capabilities.body_needs`
    resolve in this release's own manifest (`rmx version --json --cli`): 0 misses over at least
    150 calls (194 measured at 72228fa5). A copy of a template with a planted fenced
    `rmx planted` line is named at its line; a `<verb>` placeholder, a `bash example` fence and
    a `text` fence beside it are not. HEAD: `No such option: --cli`."""
    root, _proj = iu.sandbox()
    manifest = _manifest(root)
    from refmatrix import capabilities, hooks
    briefing = tmp_path / "CLAUDE.md"
    briefing.write_text(hooks.CLAUDE_BRIEFING, encoding="utf-8")
    files = sorted(iu.TEMPLATES.rglob("*.md")) + [briefing]
    needs = [n for p in files for n in capabilities.body_needs(p)]
    calls = [n for n in needs if n.kind == "cli"]
    assert len(calls) >= 150, f"the walk sees {len(calls)} calls in the bodies, under 150"
    misses = capabilities.missing(needs, manifest, set())
    assert not misses, f"packaged bodies name routes this release lacks: {[repr(m) for m in misses]}"
    copy = tmp_path / "detour.md"
    copy.write_text((iu.TEMPLATES / "commands" / "detour.md").read_text(encoding="utf-8")
                    + _R10_PLANT, encoding="utf-8")
    line = _line_of(copy, "rmx planted --now")
    misses = capabilities.missing(capabilities.body_needs(copy), manifest, set())
    assert len(misses) == 1 and "planted" in repr(misses[0]) \
        and str(line) in repr(misses[0]), (
            f"want the planted line (:{line}) as the one miss: {[repr(m) for m in misses]}")


# ---- R11: an input the leg cannot read is named, never skipped ----------------------------------

@pytest.mark.parametrize("case", ["agent-not-yaml", "schema-no-verbs", "settings-not-json"])
def test_an_unreadable_input_is_named_never_skipped(case):
    """CF2 R11 (D3, D4): `agent-not-yaml`: a project agent definition whose frontmatter is not
    YAML; `schema-no-verbs`: the enabled mod's `verb-schema.json` holds no `verbs` (an agent
    lists a mod tool): `--check` exits 1 naming the file. `settings-not-json`: the project's
    `.claude/settings.json` is not JSON when the generated SessionStart entry runs: one
    `dispatcher` row naming it. HEAD: `--check` exit 0 naming no file; SessionStart no row."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2r11")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    if case == "settings-not-json":
        hooks = iu.settings_hooks(proj)
        settings = proj / ".claude" / "settings.json"
        settings.write_text('{"hooks": {not json\n', encoding="utf-8")
        before = len(iu.failure_rows(root))
        cmd = iu.the_command(hooks, "SessionStart", "rules fire --event SessionStart")
        rr = iu.run_entry(cmd, root, iu.session_start_env(proj, "cf2r11sess", "startup"),
                          env=iu.cf2_env(root, home))
        assert rr.returncode == 0, (rr.returncode, rr.stderr.decode()[-600:])
        rows = iu.failure_rows(root)[before:]
        named = [x for x in rows if x.get("kind") == "dispatcher"
                 and "settings.json" in str(x.get("stderr"))]
        assert len(named) == 1, f"the unreadable settings are not one dispatcher row: {rows}"
        return
    if case == "agent-not-yaml":
        bad = proj / ".claude" / "agents" / "cf2-bad-yaml.md"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text('---\nname: "cf2-bad-yaml"\ntools: [Read, mcp__rmx__context\n---\n\nx\n',
                       encoding="utf-8")
        name = bad.name
    else:
        mod = iu.cf2_mod_home(home, schema={"format": 1})
        en = iu.cf2_rmx(root, home, "mod", "enable")
        assert en.returncode == 0, iu.out_of(en)[-800:]
        _agent(proj, _DEF_MCP_LIST)
        name = str(mod / "src" / "generated" / "verb-schema.json")
    rc, out = _check(root, home)
    assert rc == 1 and iu.lines_with(out, name), (
        f"[{case}] the unreadable input is not named, or skipped (exit {rc}):\n{out[-3000:]}")


# ---- green-cf2's gap 1: the runtime ask's bound (D2: 30 s, "timeout" a runtime-unknown reason) --

# A runtime that answers only after `secs`: a shell script at `$HOME/bin/rmx` that sleeps, then
# runs the dev `rmx` (`h.rmx_bin()`), so its answer is this release's manifest. It is not this
# process's console script, so `--check` asks it as a binary (a process boundary, the
# older-runtime row of workflow/test_mock_registry.md).
_SLOW_RMX = "#!/bin/sh\nsleep {secs}\nexec '{rmx}' \"$@\"\n"


@pytest.mark.parametrize("case", ["knob-1s", "real-default"])
def test_a_runtime_that_does_not_answer_in_time_is_unknown(case):
    """green-cf2 (red-cf2 `#spec-issues`: no test-sized knob for D2's 30 s bound; test rule 6).
    The hook runtime answers `version --json --cli` only after 3 s. `knob-1s`: with
    `RMX_RUNTIME_ASK_TIMEOUT_S=1`, `--check` exits 1 with the `runtime-unknown` line naming the
    runtime, the 1 s bound and the knob, never read as fine. `real-default`: the knob unset, the
    bound is the real 30 s (`capabilities.ASK_TIMEOUT_S`), so the same runtime is asked, answers,
    and the check passes with no runtime-unknown line."""
    from refmatrix import capabilities
    root, _proj = iu.sandbox()
    home = iu.short_home("cf2g1")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    slow = home / "bin" / "rmx"
    slow.parent.mkdir(parents=True, exist_ok=True)
    slow.write_text(_SLOW_RMX.format(secs=3, rmx=h.rmx_bin()), encoding="utf-8")
    slow.chmod(0o755)
    unknown = capabilities.CAPABILITY_LINES["runtime-unknown"]
    if case == "knob-1s":
        rc, out = _check(root, home, **{capabilities.ASK_TIMEOUT_ENV: "1"})
        hits = [x for x in capability_hits(unknown, out, str(slow))
                if "1s" in x and capabilities.ASK_TIMEOUT_ENV in x]
        assert rc == 1 and hits, (f"a runtime past the 1 s bound is not unknown, naming the "
                                  f"bound and its knob (exit {rc}):\n{out[-3000:]}")
        return
    rc, out = _check(root, home, **{capabilities.ASK_TIMEOUT_ENV: None})
    assert rc == 0 and not capability_hits(unknown, out, ""), (
        f"a runtime that answers inside the real 30 s bound is not read (exit {rc}):"
        f"\n{out[-3000:]}")
    assert capabilities.ASK_TIMEOUT_S == 30, capabilities.ASK_TIMEOUT_S


# ---- green-cf2's gap: a served `=` value and a served cluster are no miss ------------------------

_SERVED_FORMS_UNIT = "cf2-served-forms"


def test_a_served_option_form_is_no_miss():
    """green-cf2 (its mutant m15 survived RED's rows: R1 plants an `=` value the runtime LACKS,
    so an `=` word read whole is still a miss and the line is still printed). A local check unit
    whose `run:` passes forms the runtime HAS: an `=` value (`rules check --on=commit`) and a
    cluster of two short flags (`version -vh`). On the dev runtime `--check` exits 0 and says no
    capability line: the walk splits `--name=value` at the first `=` and a cluster letter by
    letter, as click reads them (task-cf2 D2)."""
    root, proj = iu.sandbox()
    home = iu.short_home("cf2g3")
    iu.install_check(proj, _SERVED_FORMS_UNIT, "commit",
                     "rmx rules check --on=commit && rmx version -vh",
                     "CF2 gap: a check unit whose run passes served option forms.")
    r = iu.cf2_apply(root, home)
    assert r.returncode == 0, iu.out_of(r)[-1500:]
    assert _SERVED_FORMS_UNIT in iu.compiled_units(proj), "fixture: the local unit did not compile"
    rc, out = _check(root, home)
    noise = [ln for ln in out.splitlines() if _NOISE_RE.search(ln)]
    assert rc == 0 and not noise, (f"a served `=` value or cluster is read as a miss ({rc}): "
                                   f"{noise}\n{out[-3000:]}")


# ---- green-cf2 A1 (bsd-cf2 B1): every rmx-managed entry names a call the judge reads -------------
#
# R8 checks a floor of known names, so an entry whose `rmx` call the judge cannot read (the edit
# enqueue's `subprocess.run(['rmx', ...])` inside `python3 -c`) passed it: bsd-cf2's mutant `mc`
# renamed that call's flag and all of this file stayed green. This enumerates instead: every
# rmx-managed settings entry under every `_CENSUS_OPTIONS` setting (enforce on), every generated
# git hook and every search script yields at least one need, or is named below with its reason.

# An entry or script that calls no `rmx` itself: the text it runs -> why it needs no call.
_NO_RMX_CALL = {
    ".claude/hooks/enforce-test-to-file.sh": "the project's own script (task-cf2 #census-out)",
    ".claude/hooks/enforce-rmx-grep.sh": "the project's own script (task-cf2 #census-out)",
    ".claude/hooks/adr-gate.sh": "the project's own script (task-cf2 #census-out)",
    "p20-0/compile_guardrails.py": "the project's own script (task-cf2 #census-out)",
    "grep-tool-teach.sh": "runs a search script, walked as its own artifact (its `\"$RMX\" grep`)",
    "grep-rewrite-guard.sh": "runs a search script that rewrites a command and calls no rmx",
    "rmxgrep-rewrite.py": "a python3 rewriter: prints a command, calls no rmx",
}
_PLANTED_PY = ("python3 -c \"import subprocess,sys;"
               "sys.exit(subprocess.run(['rmx','planted-py','--now']).returncode)\"")


def _blind_entries(block: dict, scripts: "dict[str, str]") -> "list[str]":
    """Each rmx-managed entry of `block` and each script of `scripts` that yields no need and is
    not named in `_NO_RMX_CALL`."""
    from refmatrix import capabilities, hooks
    out = []
    for ev, entries in (block.get("hooks") or {}).items():
        for e in entries:
            for hk in e.get("hooks", []):
                c = hk.get("command") or ""
                if not hooks._is_rmx_hook(c) or any(k in c for k in _NO_RMX_CALL):
                    continue
                if not capabilities.settings_needs({"hooks": {ev: [{"hooks": [hk]}]}}):
                    out.append(f"{ev}/{e.get('matcher') or ''}: ...{c[-200:]}")
    for name, text in scripts.items():
        if any(name.endswith(k) for k in _NO_RMX_CALL):
            continue
        if not capabilities.render_needs({"hooks": {}}, {name: text}):
            out.append(name)
    return out


@pytest.mark.parametrize("case", ["render", "planted-python"])
def test_every_rmx_managed_entry_names_a_call_the_judge_reads(case):
    """green-cf2 A1 (bsd-cf2 `#b1`; PATTERN `#class-fix`: every generated entry that names a
    runtime capability is checked). `render`: under every `_CENSUS_OPTIONS` setting with the
    enforcement entries on, every rmx-managed settings entry, generated git hook and search
    script yields at least one need for the judge (`capabilities.render_needs`), or is named
    in `_NO_RMX_CALL` with its reason. `planted-python`: an entry that calls `rmx` from a
    `python3 -c` string is the one entry named. HEAD: the PostToolUse edit enqueue
    (`subprocess.run(['rmx','sync','--enqueue-only','-f',p])` in `python3 -c`) is named."""
    from refmatrix import hooks, search_hooks
    from tests.test_hook_wiring import _CENSUS_OPTIONS
    _root, proj = iu.sandbox()
    scripts = {f".git/hooks/{n}": s for n, s in hooks.GENERATED_GIT_HOOKS.items()}
    scripts.update({f"~/.claude/hooks/{n}": s for n, s in search_hooks.render_scripts().items()})
    if case == "planted-python":
        block = hooks.render_managed(proj, dict(_render_flags(_CENSUS_OPTIONS["all"]),
                                                enforce=True))
        block["hooks"].setdefault("PostToolUse", []).append(
            {"matcher": "Edit", "hooks": [{"type": "command",
                                           "command": hooks.HOOK_ENV + _PLANTED_PY}]})
        blind = _blind_entries(block, scripts)
        assert len(blind) == 1 and "planted-py" in blind[0], (
            f"the planted python-wrapped call is not the one blind entry: {blind}")
        return
    blind = {}
    for name, kw in _CENSUS_OPTIONS.items():
        b = _blind_entries(hooks.render_managed(proj, dict(_render_flags(kw), enforce=True)),
                           scripts)
        if b:
            blind[name] = b
    assert not blind, f"rmx-managed entries whose rmx call the judge cannot read: {blind}"
