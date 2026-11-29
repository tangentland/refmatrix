"""The session-handoff commands install at USER level (2026-11-10, user).

`/save-state` and `/recall-state` used to be copied into every project's `.claude/commands/`,
so a fix to them had to reach each project copy by hand, and the copies drifted: the user wrote
new user-level versions that had lost the memory-dir rules the project copies carried (memory
before the bridge, `savestates/`, the one "newest" order). Now ONE packaged copy installs into
`~/.claude/commands/`; every other packaged command stays project-local.

A user-level file is shared by every project, so `rmx init` in one project must never clobber
it silently: a differing copy is kept unless `--force`, and `--force` backs it up first.
"""
from __future__ import annotations

from importlib import resources
from pathlib import Path

import pytest

from refmatrix import init_agents
from refmatrix.init_agents import install_commands

USER_LEVEL = ("save-state.md", "recall-state.md")
PROJECT_LEVEL = ("stash.md", "stash-list.md", "stash-pop.md", "detour.md", "return.md",
                 "commit-state.md")
# 26.3 AC-7's wording (tests/test_savestate_subfolder.py RECALL_SOURCE in that branch).
RECALL_SOURCE = "newest save-state (`savestates/`, legacy top-level)"


def _template(name: str) -> str:
    return (resources.files("refmatrix.templates.commands") / name).read_text(encoding="utf-8")


@pytest.fixture
def dirs(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    return proj, tmp_path / "home" / ".claude" / "commands", tmp_path / "backups"


def _install(dirs, force=False):
    proj, user, backup = dirs
    return install_commands(proj, force=force, user_dir=user, backup_dir=backup)


def test_handoff_commands_go_to_the_user_dir_and_nowhere_else(dirs):
    proj, user, _ = dirs
    _install(dirs)
    for name in USER_LEVEL:
        assert (user / name).read_text(encoding="utf-8") == _template(name), name
        assert not (proj / ".claude" / "commands" / name).exists(), name
    for name in PROJECT_LEVEL:
        assert (proj / ".claude" / "commands" / name).is_file(), name
        assert not (user / name).exists(), name


def test_the_default_user_dir_is_the_home_claude_commands_dir():
    assert init_agents.user_commands_dir() == Path.home() / ".claude" / "commands"


def test_the_default_backup_dir_is_under_the_refmatrix_user_home(monkeypatch, tmp_path):
    monkeypatch.setenv("RMX_HOME", str(tmp_path / "rmxhome"))
    assert init_agents.command_backup_dir() == tmp_path / "rmxhome" / "backups" / "commands"


def test_a_current_user_copy_is_reported_and_not_rewritten(dirs):
    _, user, backup = dirs
    user.mkdir(parents=True)
    target = user / "save-state.md"
    target.write_text(_template("save-state.md"), encoding="utf-8")
    before = target.stat().st_mtime_ns
    out = _install(dirs, force=True)
    assert target.stat().st_mtime_ns == before
    assert any(str(target) in line and "current" in line for line in out), out
    assert not backup.exists()


def test_a_differing_user_copy_is_kept_without_force(dirs):
    _, user, backup = dirs
    user.mkdir(parents=True)
    target = user / "recall-state.md"
    target.write_text("my own recall-state\n", encoding="utf-8")
    out = _install(dirs)
    assert target.read_text(encoding="utf-8") == "my own recall-state\n"
    line = next((ln for ln in out if str(target) in ln), "")
    assert "skip" in line and "--force" in line, out
    assert not backup.exists()


def test_force_backs_up_a_differing_user_copy_before_overwriting(dirs):
    _, user, backup = dirs
    user.mkdir(parents=True)
    target = user / "recall-state.md"
    target.write_text("my own recall-state\n", encoding="utf-8")
    out = _install(dirs, force=True)
    assert target.read_text(encoding="utf-8") == _template("recall-state.md")
    saved = [p for p in backup.iterdir() if p.name.startswith("recall-state.md")]
    assert len(saved) == 1, list(backup.iterdir())
    assert saved[0].read_text(encoding="utf-8") == "my own recall-state\n"
    assert any(str(saved[0]) in line for line in out), out


def test_a_failed_backup_leaves_the_user_copy_untouched(dirs):
    _, user, backup = dirs
    user.mkdir(parents=True)
    target = user / "save-state.md"
    target.write_text("mine\n", encoding="utf-8")
    backup.write_text("a file where the backup dir should be\n", encoding="utf-8")
    with pytest.raises(OSError):
        _install(dirs, force=True)
    assert target.read_text(encoding="utf-8") == "mine\n"


def test_a_project_local_copy_is_named_and_never_deleted(dirs):
    proj, _, _ = dirs
    local = proj / ".claude" / "commands" / "save-state.md"
    local.parent.mkdir(parents=True)
    local.write_text("old project copy\n", encoding="utf-8")
    out = _install(dirs, force=True)
    assert local.read_text(encoding="utf-8") == "old project copy\n"
    assert any(str(local) in line and "user-level" in line for line in out), out


def test_rmx_init_installs_the_pair_at_user_level(tmp_path, monkeypatch):
    """The production path (ch-bsd r1 #s-1): `rmx init` passes no user_dir, so the pair must
    land under the HOME it runs with and never in the project it initialises."""
    from click.testing import CliRunner

    from refmatrix.cli import main

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    proj = tmp_path / "proj"
    proj.mkdir()
    r = CliRunner().invoke(main, ["init", "--path", str(proj), "--no-hooks"])
    assert r.exit_code == 0, r.output
    for name in USER_LEVEL:
        assert (home / ".claude" / "commands" / name).read_text(encoding="utf-8") \
            == _template(name), name
        assert not (proj / ".claude" / "commands" / name).exists(), name
    assert (proj / ".claude" / "commands" / "stash.md").is_file()


# ---- the packaged text carries the memory-dir layout (ADR-0005) -------------------------------

def test_recall_state_names_the_savestates_source_and_the_one_shot():
    text = _template("recall-state.md")
    assert RECALL_SOURCE in text
    assert "rmx recall-state" in text
    assert "rmx ingest-gmd --as-memory" in text     # the bridge-lag fallback


def test_save_state_writes_memory_before_the_bridge_runs():
    text = _template("save-state.md")
    memory_step = text.index("Enduring memory")
    bridge_call = text.index("rmx save-state")
    assert memory_step < bridge_call, "memory must be written before save-state's bridge"


def test_save_state_states_the_layout_rules_and_the_commit_all_caveat():
    text = _template("save-state.md")
    for needle in ("savestates/", ".memory-layout", "rmx memory organise", "git add -A"):
        assert needle in text, needle


@pytest.mark.parametrize("name", USER_LEVEL)
def test_the_status_file_falls_back_to_an_existing_handoff_md(name):
    """ch-bsd r1 #s-3 (user decision 2026-11-10): refmatrix and 9 of 10 fleet projects keep
    `handoff.md` and no `workflow/STATUS.md`; a bare STATUS.md default made /save-state start a
    second session file in each. The chain is: CLAUDE.md's file, else handoff.md, else STATUS.md."""
    text = _template(name)
    start = text.index("**Status file**")
    line = text[start:text.index("**Agent brief dir**", start)]
    assert "CLAUDE.md" in line and "`handoff.md` if it exists" in line, line
    assert line.index("handoff.md") < line.index("workflow/STATUS.md"), line


# ---- task-H1.c1 AC-10: one engine --------------------------------------------------------------
#
# task-H1.c #d3: `rmx init` calls `hooks.render_artifacts`; the copy loop in `init_agents` goes.
# So `rmx init` in one fresh project and `install-hooks --apply --roster all` in another write the
# same files, byte for byte, once each project's own path is read as one placeholder (the hook
# commands carry absolute paths and the memory-dir slug). `rmx init --no-agents` records an empty
# roster.

def _project_files(proj: Path) -> "dict[str, bytes]":
    """`.claude/**`, the briefing and the non-sample `.git/hooks/*`, each project's path (and
    its memory-dir slug, `cctree.slug_for`) replaced by `<PROJECT>`."""
    from refmatrix import cctree

    real = str(proj.resolve())
    # bug-338: the slug is cctree.slug_for's (`/` and `_` both to `-`), the one rule the hook
    # render uses; a copy that mapped only `/` left a path with `_` unsubstituted.
    subs = [(real.encode(), b"<PROJECT>"), (cctree.slug_for(proj).encode(), b"<PROJECT>")]
    if str(proj) != real:
        subs.append((str(proj).encode(), b"<PROJECT>"))
    out = {}
    paths = [p for p in sorted((proj / ".claude").rglob("*")) if p.is_file()]
    paths += [p for p in sorted((proj / ".git" / "hooks").glob("*"))
              if p.is_file() and not p.name.endswith(".sample")]
    paths += [p for p in [proj / ".refmatrix" / "CLAUDE.md"] if p.is_file()]
    for p in paths:
        data = p.read_bytes()
        for a, b in subs:
            data = data.replace(a, b)
        out[p.relative_to(proj).as_posix()] = data
    return out


@pytest.mark.parametrize("where", ["sandbox", "underscore-root"])
def test_init_and_install_hooks_render_the_same(where, tmp_path, monkeypatch):
    """AC-10. `underscore-root` (bug-338): the projects sit under a directory whose name holds
    `_`, so the memory-dir slug baked into the hook commands (`cctree.slug_for`: `/` and `_`
    both to `-`) differs from the path with only `/` replaced. A sandbox root that held `_` by
    chance (mkdtemp) made the comparison fail about 1 run in 5; this case makes it every run."""
    import json
    import os
    import subprocess

    import rmx_sandbox

    from tests import instruction_units_support as iu
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    base = Path(os.environ["RMX_SANDBOX_ROOT"])
    made = []
    if where == "sandbox":
        root1, proj1 = iu.sandbox()
    else:
        base = base / "u_x"
        root1 = rmx_sandbox.new_store_root(base)
        proj1 = root1.parent
        made.append(proj1)
    root2 = rmx_sandbox.new_store_root(base)
    root3 = rmx_sandbox.new_store_root(base)
    made += [root2.parent, root3.parent]
    try:
        assert where == "sandbox" or "_" in str(proj1.resolve()), proj1
        _render_the_same(iu, subprocess, json, proj1, root1, root2, root3)
    finally:
        for d in made:
            rmx_sandbox.remove_tree(d)


def _render_the_same(iu, subprocess, json, proj1, root1, root2, root3) -> None:
    for proj in (proj1, root2.parent, root3.parent):
        subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True)
    r = iu.rmx(root1, "init", timeout=180)
    assert r.returncode == 0, iu.out_of(r)
    r = iu.rmx(root2, "install-hooks", "--apply", "--roster", "all", timeout=180)
    assert r.returncode == 0, iu.out_of(r)
    a, b = _project_files(proj1), _project_files(root2.parent)
    assert any(k.startswith(".claude/agents/") for k in a), f"rmx init wrote no agent: {sorted(a)}"
    only = sorted(set(a) ^ set(b))
    differ = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    assert not only and not differ, (
        f"`rmx init` and `install-hooks --apply --roster all` wrote different files; in one "
        f"only: {only}; differing: {differ}")
    rec = json.loads((proj1 / ".claude" / "rmx-hooks.json").read_text())
    assert rec.get("practices") == ["tdd"], f"rmx init did not record practices [tdd]: {rec}"
    r = iu.rmx(root3, "init", "--no-agents", timeout=180)
    assert r.returncode == 0, iu.out_of(r)
    roster = json.loads((root3.parent / ".claude" / "rmx-hooks.json").read_text()).get("roster")
    flat = (roster if isinstance(roster, list)
            else [n for v in (roster or {}).values() for n in v] if isinstance(roster, dict)
            else None)
    assert roster is not None and flat == [], f"--no-agents recorded {roster!r}, not empty"
    agents = sorted((root3.parent / ".claude" / "agents").glob("*.md"))
    assert not agents, f"`rmx init --no-agents` installed agents: {[p.name for p in agents]}"


# ---- task-H1.c2 AC-14: a stale user-level copy is `stale` in --check -------------------------
#
# The user-level pair installs exactly as above (this file passes unchanged), and `--check`
# classes a copy by the release rows (task-H1.c D8): one this checkout wrote, read by a release
# that ships recall-state 1.1.0, is `stale 1.0.0 -> 1.1.0`. It is printed, not failed: the copy
# is shared by every project and only `rmx init` or `--force` writes it.

def test_a_stale_user_level_copy_is_stale_in_check(tmp_path_factory, tmp_path, monkeypatch):
    from tests import instruction_units_support as iu
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    newer = iu.build_newer_site(tmp_path_factory.mktemp("newer-user"), "1.1.0",
                                rels=(iu.USER_LEVEL_FILE,))
    root, proj = iu.sandbox()
    r = iu.rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
               "--no-search", "--apply", "--roster", "recall-state")
    assert r.returncode == 0, iu.out_of(r)
    copy = home / ".claude" / "commands" / "recall-state.md"
    assert copy.read_text(encoding="utf-8") == _template("recall-state.md"), (
        "the user-level copy is not the packaged command, byte for byte")
    c = iu.check(root)
    assert c.returncode == 0, iu.out_of(c)
    assert iu.lines_with(iu.out_of(c), "generated", "~/.claude/commands/recall-state.md"), (
        iu.out_of(c))
    c = iu.check(root, PYTHONPATH=newer)
    out = iu.out_of(c)
    hit = iu.lines_with(out, "stale", "~/.claude/commands/recall-state.md", "1.0.0 -> 1.1.0")
    assert hit, f"a stale user-level copy is not `stale 1.0.0 -> 1.1.0`:\n{out}"
    assert c.returncode == 0, f"a stale user-level copy failed --check (printed only):\n{out}"
