"""plan-2 task 2.3 — THIS repo's installed hooks equal what its own generator
renders. Drift (a hand-edited or hand-added hook) fails the suite, which is
the point: hooks are generated, never authored (constitution X).

bug-170 (task-t0-suite-trust-sweep `#t0-2` R2.1, AC-2.1): the 23.0 sandbox moves `HOME` to
`/private/tmp/rmx-*/h`, and this test undid only `RMX_CLAUDE_HOOKS_DIR`, so the generator
rendered every `~`-relative path (the two `~/.claude/hooks/*.sh` commands and the SessionStart
memory dir) under the sandbox home and compared it with hooks installed under the real one:
3 HOME lines and 3 `script … differs` lines in every dev-tree run since 0.79.1 (2026-11-08
onward; 0.83.0 release suite, 2026-11-14). Clones skip the test, so no release saw it.

The comparison is `installed_hooks_diff(project_root, hooks_dir)`: the render with the REAL
home, captured before the redirect (`RMX_SANDBOX_REAL_HOME`), restored for that one render,
and the three user-global scripts read from `hooks_dir`; no `src/` change (`hooks.check` takes
no home, `hooks.py:737`); read-only. The tests below build an installed checkout in a tmp dir
the way an install under the real home writes it, so the main-tree condition is reproduced in
any checkout.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from refmatrix import hooks as hooks_mod

REPO = Path(__file__).resolve().parents[1]

# `.claude/settings.json` is committed and its commands carry absolute paths,
# so a SECOND checkout of this commit (a detached `git worktree`, a clone)
# holds hooks belonging to the first. Comparing them there measures the path
# prefix, not drift — and failed the suite at the very sha under test
# (bug-054 / ch-bsd #m-5). The check runs where it means something.
_OWNER = hooks_mod.installed_root(REPO)


def installed_hooks_diff(project_root: Path, hooks_dir: Path) -> "tuple[bool, str]":
    """`hooks.check(project_root)` as the hooks were installed: rendered with the real home
    (`RMX_SANDBOX_REAL_HOME`) and the user-global scripts read from `hooks_dir`. Reads only;
    `HOME` and `RMX_CLAUDE_HOOKS_DIR` are what they were when it returns.

    bug-170 (T0.2 R2.1, 2026-11-15): this used to undo only `RMX_CLAUDE_HOOKS_DIR`, so the
    render ran under the sandbox `HOME` and every `~`-relative path differed from hooks
    installed under the real one. `hooks.check` takes no home (`hooks.py:737`; no `src/`
    change, ruling L122), so the real home is restored for this ONE render, and
    `RMX_CLAUDE_HOOKS_DIR` (which `search_hooks.hooks_dir()` reads) names the scripts compared.
    Every later test runs sandboxed again."""
    keys = ("HOME", "RMX_CLAUDE_HOOKS_DIR")
    saved = {k: os.environ.get(k) for k in keys}
    os.environ["HOME"] = os.environ["RMX_SANDBOX_REAL_HOME"]
    os.environ["RMX_CLAUDE_HOOKS_DIR"] = str(hooks_dir)
    try:
        return hooks_mod.check(project_root)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _real_home() -> Path:
    return Path(os.environ["RMX_SANDBOX_REAL_HOME"])


@pytest.mark.skipif(not (REPO / ".claude" / "rmx-hooks.json").exists(),
                    reason="not an rmx-hooks-managed checkout")
@pytest.mark.skipif(_OWNER is not None and _OWNER != REPO,
                    reason="hooks belong to another checkout of this commit")
def test_installed_hooks_match_generated():
    # This test checks the REAL checkout against the REAL ~/.claude/hooks (read-only), rendered
    # with the real home the hooks were installed under (bug-170).
    ok, diff = installed_hooks_diff(REPO, _real_home() / ".claude" / "hooks")
    assert ok, "hooks drift — run `rmx install-hooks --apply --force`:\n" + diff


# ---- bug-170: the comparison, on a checkout installed under the real home ------------------

def _install_under_real_home(tmp_path: Path, monkeypatch) -> "tuple[Path, Path, dict]":
    """A tmp checkout whose `.claude/settings.json` and user-global scripts are what
    `rmx install-hooks --apply` writes under the REAL home, with this repo's recorded flags:
    the main tree's state, reproduced in any checkout. Renders with `HOME` set to the real home
    (read-only: nothing is written there), and writes only under `tmp_path`."""
    from refmatrix import search_hooks
    proj = (tmp_path / "proj").resolve()
    hooks_dir = (tmp_path / "installed-hooks").resolve()
    (proj / ".claude").mkdir(parents=True)
    hooks_dir.mkdir()
    flags_file = REPO / ".claude" / "rmx-hooks.json"
    (proj / ".claude" / "rmx-hooks.json").write_text(flags_file.read_text())
    flags = json.loads(flags_file.read_text()).get("flags") or {}
    with monkeypatch.context() as m:
        m.setenv("HOME", str(_real_home()))
        m.setenv("RMX_CLAUDE_HOOKS_DIR", str(hooks_dir))
        block = hooks_mod.render_managed(proj, flags)
        scripts = search_hooks.render_scripts()
    (proj / ".claude" / "settings.json").write_text(json.dumps({"hooks": block["hooks"]}))
    for name, content in scripts.items():
        (hooks_dir / name).write_text(content)
    return proj, hooks_dir, scripts


def _drift(diff: str) -> list:
    """The lines that make `check` fail (`? ` lines are foreign hooks, listed, never failed)."""
    return [ln for ln in diff.splitlines() if ln and not ln.startswith("? ")]


@pytest.mark.repo_guard("code", "process")
def test_bug170_the_comparison_renders_with_the_home_the_hooks_were_installed_with(
        tmp_path, monkeypatch):
    """R2.1: hooks installed under the real home compare clean. At c4b44d0 the render ran under
    the sandbox home: `- PostToolUse/Grep: …<real home>/.claude/hooks/grep-tool-teach.sh` /
    `+ …/private/tmp/rmx-…/h/.claude/hooks/…`, the same for `grep-rewrite-guard.sh` and the
    SessionStart memory dir, plus `script … differs` x3 (bug-170's E lines)."""
    proj, hooks_dir, _ = _install_under_real_home(tmp_path, monkeypatch)
    ok, diff = installed_hooks_diff(proj, hooks_dir)
    assert ok and not _drift(diff), (
        "hooks installed under the real home do not compare clean; the render is not using "
        "the home they were installed with (bug-170):\n" + diff)


@pytest.mark.repo_guard("code", "process")
def test_bug170_ac21_one_changed_script_byte_is_the_only_drift(tmp_path, monkeypatch):
    """AC-2.1: with the scripts dir a copy of the installed one with ONE byte of one script
    changed, the comparison reports that script `differs`, and nothing else: it looks at real
    content, and the HOME-derived entries match. (Mutation M2.2, the comparison skips the
    scripts: this goes green, so the test is red.)"""
    proj, hooks_dir, scripts = _install_under_real_home(tmp_path, monkeypatch)
    name = sorted(scripts)[0]
    f = hooks_dir / name
    data = bytearray(f.read_bytes())
    i = data.index(b"#") if b"#" in data else 0
    data[i] = ord("@") if data[i] != ord("@") else ord("#")
    f.write_bytes(bytes(data))
    ok, diff = installed_hooks_diff(proj, hooks_dir)
    assert not ok, f"a changed byte in {name} was not reported:\n{diff}"
    assert _drift(diff) == [f"- script {name} differs from the generator's render "
                            "(rmx install-hooks --apply --force)"], (
        f"expected exactly one drift line, for {name}; got:\n{diff}")


@pytest.mark.repo_guard("code", "process")
def test_bug170_the_comparison_restores_the_sandbox_and_writes_nothing(tmp_path,
                                                                       monkeypatch):
    """R2.1: the real home is restored for ONE render. After the call, `HOME` and
    `RMX_CLAUDE_HOOKS_DIR` are the sandbox's again (every later test still runs sandboxed),
    and the installed files it read are byte-for-byte and mtime unchanged."""
    proj, hooks_dir, _ = _install_under_real_home(tmp_path, monkeypatch)
    files = [proj / ".claude" / "settings.json", proj / ".claude" / "rmx-hooks.json",
             *sorted(hooks_dir.iterdir())]
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in files}
    env_before = {k: os.environ.get(k) for k in ("HOME", "RMX_CLAUDE_HOOKS_DIR")}
    installed_hooks_diff(proj, hooks_dir)
    assert {k: os.environ.get(k) for k in env_before} == env_before
    assert sorted(hooks_dir.iterdir()) == files[2:], "the comparison wrote into the hooks dir"
    for p, (data, mtime) in before.items():
        assert (p.read_bytes(), p.stat().st_mtime_ns) == (data, mtime), f"{p} was written"


# ---- task-I1.b1 AC-6: this checkout's instruction artifacts equal their render -------------
#
# Rules, skills, the compiled `.claude/rmx-instructions.json` (tracked in git, so every clone
# carries the table) and the refmatrix-marked git hooks fail on drift; agents and commands are
# classed and printed, never failed, until H1.c adds backup-before-replace (task-I1.b1
# #agents-leg: this repo's gmd-curator.md differs from its template). Unlike the settings
# comparison above, none of these carries an absolute path, so the test runs in every checkout.

def test_repo_instruction_artifacts_match_their_render():
    compiled = REPO / ".claude" / "rmx-instructions.json"
    assert compiled.exists(), (
        f"{compiled} is not in this checkout: `rmx install-hooks --apply` writes it and it is "
        "tracked (task-I1.b1 #d5)")
    ok, report = hooks_mod.check_artifacts(REPO)
    print(report)
    assert ok, "instruction artifacts drift — run `rmx install-hooks --apply`:\n" + report
    curator = [ln for ln in report.splitlines() if "gmd-curator.md" in ln]
    assert curator and any(c in curator[0] for c in ("generated", "drift")), (
        f"the packaged agent gmd-curator.md is not classed in the report:\n{report}")
    assert [ln for ln in report.splitlines() if "bug-registry.md" in ln and "local" in ln], (
        f"this repo's own rule .claude/rules/bug-registry.md is not listed as local:\n{report}")


# ---- H1.a AC-2: this checkout's agents and commands are the packaged ones (bug-319) --------
#
# `rmx init` installs refmatrix/templates/{agents,commands}/*.md; this repo is one more project
# that installed them, so each `.claude/` file with a packaged name equals what the installer
# writes, byte for byte. At 8c4c9eb3 the template's gmd-curator.md lacked the GMD frontmatter,
# the MCP tools, the overlay and the raw-`git` sections this repo's copy had, and cat-herder
# shipped a third, pre-task-3.7 copy (bug-319, task-H1.a AC-2). The allowed differences are the
# frontmatter `id:` line (an installed GMD doc carries its project's id, `refmatrix/gmd-curator`)
# and, since task-H1.b #d7, the frontmatter `skills:` line (I1.d's hand-written preloads).
# The comparison needs no hooks and no home, so it runs in any checkout (a clone included).

def installed_template_drift(checkout: Path,
                             tmp_path: Path) -> "tuple[list[str], list[str]]":
    """(drift, written): one drift line per `<checkout>/.claude/{agents,commands}/<name>` that
    differs from what `install_agents` + `install_commands` write for <name>, as
    `init_agents.template_copy_class` classes it: the frontmatter `id:` line excepted (H1.a) and,
    since task-H1.b #d7, the frontmatter `skills:` line (I1.d writes it by hand until H1.c).
    `written` names every file the installer wrote (`agents/x.md`, `commands/y.md`). It writes
    into a fresh tmp project and a tmp user dir; `checkout` is only read."""
    from refmatrix.init_agents import install_agents, install_commands, template_copy_class
    proj = tmp_path / "fresh"
    user = tmp_path / "user-commands"
    install_agents(proj, force=True)
    install_commands(proj, force=True, user_dir=user, backup_dir=tmp_path / "backups")
    written = {f"agents/{p.name}": p for p in (proj / ".claude" / "agents").glob("*.md")}
    written |= {f"commands/{p.name}": p for p in (proj / ".claude" / "commands").glob("*.md")}
    written |= {f"commands/{p.name}": p for p in user.glob("*.md")}
    drift = []
    for rel, packaged in sorted(written.items()):
        mine = checkout / ".claude" / rel
        if not mine.is_file():
            continue
        want = packaged.read_text(encoding="utf-8")
        have = mine.read_text(encoding="utf-8")
        if template_copy_class(have, want) != "generated":
            pairs = zip(have.splitlines() + [None], want.splitlines() + [None])
            first = next((i for i, (a, b) in enumerate(pairs, 1) if a != b),
                         "end (line endings)")
            drift.append(f".claude/{rel} differs from the packaged copy (first at line {first})")
    return drift, sorted(written)


def test_installed_agents_and_commands_equal_the_packaged_templates(tmp_path):
    from tests import instruction_units_support as iu
    drift, written = installed_template_drift(REPO, tmp_path)
    # the installer really wrote the files H1.a reconciles and H1.b's twelve cores and thirteen
    # SDD commands (#d8, #d9); an empty install passes nothing
    required = ({"agents/gmd-curator.md", "commands/commit-state.md", "commands/save-state.md",
                 "commands/recall-state.md"}
                | {f"agents/{r}.md" for r in iu.CORE_ROLES}
                | {f"commands/{c}.md" for c in iu.SDD_COMMANDS})
    not_written = sorted(required - set(written))
    # ... and this checkout holds each of them (the user-level pair lives in ~/.claude)
    # L392: an agent this checkout does not roster has no copy here (its template still ships)
    off = {f"agents/{a}.md" for a in _OFF_ROSTER}
    not_here = sorted(r for r in required - {"commands/save-state.md", "commands/recall-state.md"}
                      - off if not (REPO / ".claude" / r).is_file())
    assert not not_written and not not_here, (
        f"the installer did not write {not_written}; this checkout lacks {not_here}")
    assert not drift, ("installed copies drifted from src/refmatrix/templates/ — edit the "
                       "template, then reinstall it here:\n" + "\n".join(drift))


# (rel, plant, drift?) H1.a's one-line body edit for an agent and a command; task-H1.b #d7's two
# inputs (a `skills:` line the template lacks is not drift, a `tools:` line that differs is:
# mutations M3 and M4) and a `skills:` line in the BODY, which is not the frontmatter key.
#
# ch-bsd h1b-r1 G3 (mutant X4: `model` added to the free keys survived; only `tools:` was
# pinned): every frontmatter key a core carries, other than the two free ones, is planted on
# ch-bsd (the core that carries all of them) and must read as drift. G4 (X5): a column-0
# `skills:` block list (`- a` items at column 0) is not drift either.
CORE_KEYS = ("gmd", "title", "tags", "metadata", "name", "description", "tools", "model",
             "effort", "enabled")
FREE_KEYS = ("id", "skills")
_KEY_CORE = "agents/ch-bsd.md"
_DRIFT_PLANTS = ([("agents/gmd-curator.md", "body-line", True),
                  ("commands/commit-state.md", "body-line", True),
                  ("agents/gmd-curator.md", "skills-line", False),
                  ("agents/gmd-curator.md", "tools-line", True),
                  ("agents/gmd-curator.md", "skills-in-body", True),
                  ("agents/gmd-curator.md", "skills-block-list", False),
                  ("agents/gmd-curator.md", "skills-block-list-col0", False)]
                 + [(_KEY_CORE, f"key:{k}", True) for k in CORE_KEYS])


def _frontmatter_keys(lines: "list[str]") -> "dict[str, int]":
    """{top-level frontmatter key: its line index} of `lines` (a file's lines, keepends)."""
    close = lines.index("---\n", 1)
    return {ln.split(":", 1)[0]: i for i, ln in enumerate(lines[1:close], 1)
            if ln[:1].isalpha() and ":" in ln}


@pytest.mark.repo_guard("code", "process")
def test_every_core_frontmatter_key_is_planted():
    """G3's completeness half: a key a packaged agent carries that is neither free nor in
    CORE_KEYS has no drift plant, so a mutant freeing it would survive."""
    from importlib import resources
    seen = set()
    for p in resources.files("refmatrix.templates.agents").iterdir():
        if p.is_file() and p.name.endswith(".md"):
            seen |= set(_frontmatter_keys(p.read_text(encoding="utf-8")
                                          .splitlines(keepends=True)))
    assert seen - set(FREE_KEYS) <= set(CORE_KEYS), (
        f"frontmatter keys with no drift plant: {sorted(seen - set(FREE_KEYS) - set(CORE_KEYS))}")
    assert {"model", "tools", "effort"} <= seen, f"no packaged core carries them: {sorted(seen)}"


@pytest.mark.parametrize("rel,plant,is_drift", _DRIFT_PLANTS,
                         ids=[f"{r.split('/')[0]}-{p}" for r, p, _ in _DRIFT_PLANTS])
def test_installed_template_drift_fails_on_a_planted_one_line_edit(tmp_path, rel, plant,
                                                                   is_drift):
    """AC-2's must-fail case (H1.a), and task-H1.b AC-7's two inputs: a checkout whose copy
    equals the package except ONE line (or one `skills:` block) is reported exactly when that
    line is not one of the two a project may differ in, the frontmatter `id:` (always tried
    first: never drift) and `skills:`. Every other frontmatter key a core carries is drift."""
    from importlib import resources
    kind, name = rel.split("/")
    text = (resources.files(f"refmatrix.templates.{kind}") / name).read_text(encoding="utf-8")
    checkout = tmp_path / "checkout"
    (checkout / ".claude" / kind).mkdir(parents=True)
    target = checkout / ".claude" / rel
    lines = text.splitlines(keepends=True)
    # a project's id never counts as drift. Only the FRONTMATTER `id:` is the project's: ch-bsd's
    # body carries an `id: bsd-<plan>-…` template line, which is the core's text (G3's first run
    # replaced it too and read the copy as drift).
    if lines[0] == "---\n" and not any(ln.startswith("id: ") for ln in lines[1:8]):
        lines.insert(1, "id: some-project/x\n")
    else:
        close = lines.index("---\n", 1)
        lines = [("id: some-project/x\n" if i < close and ln.startswith("id: ") else ln)
                 for i, ln in enumerate(lines)]
    target.write_text("".join(lines), encoding="utf-8")
    assert installed_template_drift(checkout, tmp_path / "a")[0] == [], "the id line counted"
    if plant == "body-line":
        body = len(lines) - 3
        lines[body] = lines[body].rstrip("\n") + " (edited)\n"
    elif plant == "skills-line":
        lines.insert(lines.index("---\n", 1), "skills: [self-audit, lane-verify]\n")
    elif plant == "tools-line":
        t = next(i for i, ln in enumerate(lines) if ln.startswith("tools:"))
        lines[t] = lines[t].rstrip("\n") + ", WebFetch\n"
    elif plant == "skills-in-body":
        # before the body's last `## ` heading: a line that is neither indented nor `- `, so a
        # block-list continuation rule cannot swallow real body lines with it (build-h1b's M8
        # survivor: planted above two `- ` items, the mutant's continuation drop kept the drift)
        close = lines.index("---\n", 1)
        h = max(i for i, ln in enumerate(lines) if i > close and ln.startswith("## "))
        lines.insert(h, "skills: [self-audit, lane-verify]\n")
    elif plant == "skills-block-list":
        # the other shape I1.d may write: a frontmatter block list, continuation lines included
        lines[lines.index("---\n", 1):lines.index("---\n", 1)] = [
            "skills:\n", "  - self-audit\n", "  - lane-verify\n"]
    elif plant == "skills-block-list-col0":
        # YAML's other block-list spelling: the `- ` items at column 0 (G4, mutant X5)
        lines[lines.index("---\n", 1):lines.index("---\n", 1)] = [
            "skills:\n", "- self-audit\n", "- lane-verify\n"]
    elif plant.startswith("key:"):
        key = plant[len("key:"):]
        keys = _frontmatter_keys(lines)
        assert key in keys, f"{rel} carries no `{key}:` key; it has {sorted(keys)}"
        k = keys[key]
        nxt = lines[k + 1]
        # a block value (`description: >`, `metadata:` + indented lines) changes on its first
        # continuation line; a one-line value on the key's own line
        at = k + 1 if (nxt[:1].isspace() or nxt.startswith("- ")) else k
        lines[at] = lines[at].rstrip("\n") + " (edited)\n"
    else:
        raise AssertionError(plant)
    target.write_text("".join(lines), encoding="utf-8")
    drift = installed_template_drift(checkout, tmp_path / "b")[0]
    if is_drift:
        assert len(drift) == 1 and drift[0].startswith(f".claude/{rel} differs"), drift
    else:
        assert drift == [], f"a differing frontmatter `skills:` key was counted: {drift}"


# ---- task-H1.c1 AC-8: every rostered agent of this checkout fits the preload budget ----------
#
# task-H1.c #d5 (ADR-0007 #composition-rules): an agent's preload list is at most 50,000 B, the
# 25k-token window at 2.0 B per token. This checkout's own overlays are the largest lists the
# render meets (seven `.claude/agents/*.local.md`). A shared clone of this sha is composed with
# `--roster all` at the REAL default (no knob), then each rendered list is summed here, a second
# hand on the render's sum.

PRELOAD_BUDGET_BYTES = 50_000


def test_every_rostered_agent_of_this_checkout_fits_the_preload_budget(tmp_path):
    import subprocess

    import yaml

    from tests import task21_1_support as h
    clone = tmp_path / "co"
    r = subprocess.run(["git", "clone", "-q", "--shared", str(REPO), str(clone)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    store = clone / ".refmatrix"
    store.mkdir()
    r = h.run_rmx(["install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
                   "--no-search", "--apply", "--force", "--roster", "all"],
                  root=store, cwd=clone, timeout=300)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0, f"this checkout does not compose at the real default:\n{out}"
    overlays = sorted(p.name[:-len(".local.md")]
                      for p in (clone / ".claude" / "agents").glob("*.local.md"))
    assert overlays, "this checkout has no overlay; the budget would be measured on nothing"
    over, unrendered = [], []
    for p in sorted((clone / ".claude" / "agents").glob("*.md")):
        if p.name.endswith(".local.md"):
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        close = lines.index("---", 1)
        hit = [ln for ln in lines[1:close] if ln.startswith("skills:")]
        names = [str(s) for s in (yaml.safe_load(hit[0].split(":", 1)[1]) if hit else [])]
        role = p.name[:-3]
        if role in overlays and f"{role}-local" not in names:
            unrendered.append(role)
        total = sum((clone / ".claude" / "skills" / s / "SKILL.md").stat().st_size
                    for s in names)
        if total > PRELOAD_BUDGET_BYTES:
            over.append(f"{p.name}: {total:,} B ({', '.join(names)})")
    assert not unrendered, f"overlays not preloaded by their agent: {unrendered}"
    assert not over, "agents over the 50,000 B preload budget:\n" + "\n".join(over)


# ---- L332 (1), bsd-h1c1 r1 B1: this checkout's agents reach their overlays ------------------
#
# Until the lead composes this tree (after the 0.88.0 deploy), its 13 installed agents are not
# rendered with a `<role>-local` preload, so each must carry the canonical overlay line that an
# uncomposed agent follows; at 6299c231 they said the overlay "arrives as the `<role>-local`
# skill", and no such skill existed (B1 probe 2: check_artifacts ok=True, 7 overlays unreached).

@pytest.mark.repo_guard("code", "process")
def test_this_checkouts_agents_reach_their_overlays():
    from tests.test_composition import overlay_line
    agents = REPO / ".claude" / "agents"
    cores = sorted(p for p in agents.glob("*.md") if not p.name.endswith(".local.md"))
    # 15 packaged agents less the three L392 took off this checkout's roster
    assert len(cores) >= 12, f"this checkout installs {len(cores)} agents"
    missing = [p.name for p in cores if overlay_line(p.name[:-3]) not in p.read_text()]
    assert not missing, ("installed agents without the canonical overlay line (L332):\n"
                         + "\n".join(missing))
    overlays = sorted(p.name[:-len(".local.md")] for p in agents.glob("*.local.md"))
    assert overlays, "this checkout has no overlay; the case would prove nothing"
    unreached = []
    for role in overlays:
        a = agents / f"{role}.md"
        skill = REPO / ".claude" / "skills" / f"{role}-local" / "SKILL.md"
        if not skill.is_file() and not (a.is_file() and overlay_line(role) in a.read_text()):
            unreached.append(role)
    assert not unreached, f"overlays neither preloaded nor pointed at: {unreached}"


# ---- task-H1.c2 AC-15: this checkout is composed and current ---------------------------------
#
# A clone of this sha (so a dirty working tree proves nothing) holds every artifact its render
# writes, each current: every rendered agent, command, rule, skill and overlay skill is classed
# `generated` by `check_artifacts`, and each versioned one carries its stamp (task-H1.c D7).
# Planted: the clone's ch-bsd agent without its stamp fails, named.

def test_this_checkout_is_composed_and_current(tmp_path):
    import subprocess

    from refmatrix import compose, instructions
    clone = tmp_path / "co"
    r = subprocess.run(["git", "clone", "-q", "--shared", str(REPO), str(clone)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    comp = compose.load(clone)
    assert comp is not None, "this checkout records no roster: it is not composed"
    rend = compose.render(clone, comp, strict=False)
    # bug-408 (H1.c3): a composed checkout with a check compiled, the option on and (bug-441,
    # window 2) the recorded `commit_msg` option on demands its commit-msg hook; git hooks are per clone (untracked), so the fresh clone gets the ones
    # `--apply` writes before its tracked artifacts are compared
    want_msg = hooks_mod.wants_commit_msg(clone, hooks_mod.recorded_instructions(clone),
                                          rend.compiled)
    hooks_mod._install_git_hooks(clone, apply=True, force=False, commit_msg=want_msg)
    ok, report = hooks_mod.check_artifacts(clone)
    assert ok, "this checkout's artifacts are not current — run `rmx install-hooks --apply`:\n" \
        + report
    lines = report.splitlines()
    files = sorted(rel for rel, k in rend.kinds.items() if k not in ("compiled", "generated"))
    assert len(files) >= 40, f"the render holds only {len(files)} files"
    not_current = [rel for rel in files
                   if not [ln for ln in lines if ln.split()[:2] == ["generated", rel]]]
    assert not not_current, "rendered files not classed generated:\n" + "\n".join(not_current)
    # the overlay skills and CLAUDE.md (task-H1.c3 D11: the project's own file, only its stance
    # region generated) carry no stamp
    unstamped = [rel for rel in files if rend.kinds[rel] not in ("overlay", "claude-md")
                 and instructions.stamp_of((clone / rel).read_text(encoding="utf-8")) is None]
    assert not unstamped, "installed copies without their stamp:\n" + "\n".join(unstamped)
    agent = clone / ".claude" / "agents" / "ch-bsd.md"
    agent.write_text("".join(ln for ln in agent.read_text(encoding="utf-8")
                             .splitlines(keepends=True) if "installed_from:" not in ln))
    ok, report = hooks_mod.check_artifacts(clone)
    assert not ok and [ln for ln in report.splitlines()
                       if "out of sync" in ln and "ch-bsd.md" in ln], (
        f"the planted unstamped ch-bsd agent passed --check:\n{report}")


# ---- L392: one build agent type; this checkout's roster leaves out the retired roles ---------

_OFF_ROSTER = ("ch-test-engineer", "ch-implementer", "ch-gap-master")


def test_this_checkout_rosters_one_build_agent():
    """L392 (process-v2-texts amendment 8): ch-builder is RED and GREEN as two instances, so
    this checkout's composition record rosters neither ch-test-engineer nor ch-implementer, nor
    ch-gap-master, and holds no copy of them or of their generated overlay skills. Row 1l then
    retired the three from the packaged templates too (L392): see
    `test_no_packaged_file_names_a_retired_agent`. HEAD: `roster: all`."""
    from refmatrix import compose
    comp = compose.load(REPO)
    assert comp is not None, "this checkout is not composed"
    kept = [a for a in _OFF_ROSTER if a in comp.agents]
    assert not kept, f"L392: the roster still holds {kept}"
    copies = [rel for a in _OFF_ROSTER
              for rel in (f".claude/agents/{a}.md", f".claude/skills/{a}-local/SKILL.md")
              if (REPO / rel).exists()]
    assert not copies, f"L392: copies of off-roster agents remain: {copies}"
    assert "ch-builder" in comp.agents


# Row 1l (L392, bug-456): ch-test-engineer, ch-implementer and ch-gap-master are retired from the
# packaged set, so no packaged command, skill, agent, trigger, check or practice file names one
# (a bind to a retired agent never fires, and a consumer's dispatch would name an agent that is not
# there). `skills/brief/SKILL.md` is row 1m's and still holds its fixtures' `ch-implementer`: the
# one named exemption, to be dropped when 1m lands.
_RETIRED_PACKAGED = {"skills/brief/SKILL.md": "row 1m owns the brief skill"}


def retired_agent_hits(files: "dict[str, str]") -> "list[str]":
    """`rel:line` of every packaged text line that names a retired agent, outside the named
    exemptions."""
    out = []
    for rel, text in sorted(files.items()):
        if rel in _RETIRED_PACKAGED:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for a in _OFF_ROSTER:
                if a in line:
                    out.append(f"{rel}:{n}: {a}")
    return out


def _packaged_texts() -> "dict[str, str]":
    root = REPO / "src" / "refmatrix" / "templates"
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(root.rglob("*.md")) if "__pycache__" not in p.parts}


@pytest.mark.repo_guard("process")
@pytest.mark.parametrize("plant", [None, "agent", "command", "skill-bind", "practice"])
def test_no_packaged_file_names_a_retired_agent(plant):
    """Row 1l, bug-456: no packaged agent, command, skill, trigger or practice file names
    ch-test-engineer, ch-implementer or ch-gap-master, and none of the three ships as an agent
    core. The plants (a name added to a copy of each kind of file) must be reported."""
    files = _packaged_texts()
    if plant is None:
        shipped = [a for a in _OFF_ROSTER if f"agents/{a}.md" in files]
        assert not shipped, f"a retired agent still ships as a core: {shipped}"
        hits = retired_agent_hits(files)
        assert not hits, "packaged files name a retired agent:\n" + "\n".join(hits)
        return
    rel = {"agent": "agents/ch-bsd.md", "command": "commands/ch-review.md",
           "skill-bind": "practices/tdd/skills/dispatch-red-green/SKILL.md",
           "practice": "practices/tdd/practice.md"}[plant]
    files[rel] += "\nwho: agent:ch-test-engineer\n"
    hits = retired_agent_hits(files)
    assert any(h.startswith(f"{rel}:") for h in hits), (plant, hits)


# ---- task-H1.c3 AC-30 (Q144 = L376, with L377 and L379): the tdd stance teaches the split ------
#
# The packaged tdd practice keeps RED and GREEN in separate hands (L376), and this checkout runs
# it: its stance (`templates/practices/tdd/stance.md`, at most 600 B of plain text, D9) states
# the split, and this checkout's `CLAUDE.md` region and every rostered agent's region hold it.
# Process v2 (L385, L386; process-v2-texts, bsd-h1c3 partial S1) narrows the split; L413-L415
# (row 1l) draw the line: RED and GREEN in separate hands for initial development, a major
# finding and a class fix, RED's tests come with the spec, GREEN never changes them and runs them
# before it reports, and every later bug fix or small change is one agent with no red run (the
# brief names any test, the lead reviews). L610 (cut 1): a major ch-bsd finding is one agent, the
# area's owner, its test written from ch-bsd's probe and seen failing before the fix. L613
# (chg-texts, stance 4.1.0): a feature of about 8 RED rows or fewer has its RED written by its
# architect, with the spec.

_SPLIT_CLAUSES = ("A feature's first build and a class fix "
                  "have RED and GREEN in separate hands",
                  "A major ch-bsd finding is one agent",
                  "with the spec", "by its architect at 8 RED rows or fewer",
                  "never changes them", "runs them before it reports",
                  "A later bug fix or small change is one agent with no red run",
                  "the brief names any test")


@pytest.mark.repo_guard("code", "process")
def test_the_tdd_stance_teaches_the_split_and_this_checkout_carries_it():
    from refmatrix import compose, practices
    text = (REPO / "src" / "refmatrix" / "templates" / "practices" / "tdd" / "stance.md"
            ).read_text(encoding="utf-8")
    _fm, body = practices._frontmatter(text)
    stance = body.strip()
    assert not practices.stance_problems(stance), practices.stance_problems(stance)
    missing = [c for c in _SPLIT_CLAUSES if c not in stance]
    assert not missing, (f"AC-30 (L376, L377, L379): the tdd stance does not teach the split; "
                         f"missing {missing}:\n{stance}")
    comp = compose.load(REPO)
    assert comp is not None and "tdd" in comp.practices, (
        "this checkout does not run the tdd practice")
    rend = compose.render(REPO, comp, strict=False)
    rels = ["CLAUDE.md"] + sorted(r for r, k in rend.kinds.items() if k == "agent")
    assert len(rels) > 10, f"the render rosters only {rels}"
    want = practices.stance_region(stance)
    wrong = [rel for rel in rels
             if practices.regions((REPO / rel).read_text(encoding="utf-8")) != [want]]
    assert not wrong, ("AC-30: this checkout's stance regions do not hold the tdd stance "
                       "(run `rmx install-hooks --apply`):\n" + "\n".join(wrong))
