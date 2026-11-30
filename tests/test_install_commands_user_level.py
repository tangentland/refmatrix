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

from refmatrix import compose as _compose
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
    # H1.c3 AC-37 (bsd-h1c3-early S10): the project's own CLAUDE.md, the stance's second copy
    paths += [p for p in [proj / "CLAUDE.md"] if p.is_file()]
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
# that ships recall-state one minor above, is `stale 1.0.0 -> 1.1.0` (for a 1.0.0 file). It is
# printed, not failed: the copy is shared by every project.

def test_a_stale_user_level_copy_is_stale_in_check(tmp_path_factory, tmp_path, monkeypatch):
    from tests import instruction_units_support as iu
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    newer = iu.build_newer_site(tmp_path_factory.mktemp("newer-user"), "minor",
                                rels=(iu.USER_LEVEL_FILE,))
    pair = iu.newer_pair(iu.USER_LEVEL_FILE, "minor")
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
    hit = iu.lines_with(out, "stale", "~/.claude/commands/recall-state.md", pair)
    assert hit, f"a stale user-level copy is not `stale {pair}`:\n{out}"
    assert c.returncode == 0, f"a stale user-level copy failed --check (printed only):\n{out}"


# ---- bsd-h1c2 r1 B2 (bug-392), M1, M2: the user-level pair goes through the preflight ----------
#
# B2: `_install_user_level` backed up a differing copy itself, outside `compose.preflight_targets`,
# so an unwritable `backups/commands/` was a FileExistsError traceback after the project's agents
# and git hooks had been replaced. M2: a stale copy is refmatrix's own, so a plain `--apply` or
# `rmx init` replaces it (backed up, as before); M1: the stale line names its fix once.

def _user_project(tmp_path, monkeypatch, *, roster: bool):
    from tests import instruction_units_support as iu
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    rmx_home = tmp_path / "rmxhome"
    root, proj = iu.sandbox()
    import subprocess
    subprocess.run(["git", "init", "-q", str(proj)], check=True, capture_output=True)
    env = dict(RMX_HOME=str(rmx_home))
    if roster:
        r = iu.rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
                   "--no-search", "--apply", "--roster", "recall-state,ch-alignment", **env)
        assert r.returncode == 0, iu.out_of(r)
    else:
        (proj / ".claude").mkdir(parents=True, exist_ok=True)
        (proj / ".claude" / "rmx-hooks.json").write_text('{"flags": {}}\n')
        r = iu.rmx(root, "init", timeout=180, **env)
        assert r.returncode == 0, iu.out_of(r)
    return iu, root, proj, home, rmx_home, env


@pytest.mark.parametrize("where", ["composed-apply", "uncomposed-init"])
def test_a_failed_user_level_backup_replaces_nothing(where, tmp_path, monkeypatch):
    """B2. A differing user-level recall-state and an edited project agent; the user-level
    backup directory's place taken by a file. `--apply --force` (composed) and `rmx init
    --force` (uncomposed) exit 1 with a clean refusal naming recall-state, no traceback, and
    neither the user-level copy nor the project's agent is replaced."""
    iu, root, proj, home, rmx_home, env = _user_project(
        tmp_path, monkeypatch, roster=where == "composed-apply")
    user = home / ".claude" / "commands" / "recall-state.md"
    user.write_text("my own recall-state\n", encoding="utf-8")
    agent = proj / ".claude" / "agents" / ("ch-alignment.md" if where == "composed-apply"
                                           else "ch-bsd.md")
    agent.write_text(agent.read_text(encoding="utf-8") + "\nHAND-EDIT-B2\n", encoding="utf-8")
    agent_before = agent.read_bytes()
    (rmx_home / "backups").mkdir(parents=True, exist_ok=True)
    (rmx_home / "backups" / "commands").write_text("not a directory\n")
    if where == "composed-apply":
        r = iu.rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
                   "--no-search", "--apply", "--force", **env)
    else:
        r = iu.rmx(root, "init", "--force", timeout=180, **env)
    out = iu.out_of(r)
    assert r.returncode == 1, f"B2: a failed user-level backup did not refuse:\n{out}"
    assert "Traceback" not in out, f"B2: a failed user-level backup is a traceback:\n{out}"
    assert "nothing was replaced" in out and "recall-state" in out, out
    # bsd-h1c2 confirm MEH: the refusal names the command that was typed
    typed = "rmx install-hooks" if where == "composed-apply" else "rmx init"
    other = "rmx init:" if where == "composed-apply" else "rmx install-hooks:"
    assert f"{typed}:" in out and other not in out, f"the refusal names another command:\n{out}"
    assert user.read_text(encoding="utf-8") == "my own recall-state\n"
    assert agent.read_bytes() == agent_before, (
        f"B2: the project's {agent.name} was replaced before the user-level backup failed")


def test_a_stale_user_level_copy_is_replaced_by_a_plain_apply(tmp_path_factory, tmp_path,
                                                              monkeypatch):
    """M2, M1. This checkout's recall-state read by a release that ships it one minor above: a
    plain `--apply` (no --force) replaces it, backing the old copy up to
    `<user home>/backups/commands/`; the `--check` line before it names the fix once."""
    iu, root, proj, home, rmx_home, env = _user_project(tmp_path, monkeypatch, roster=True)
    newer = iu.build_newer_site(tmp_path_factory.mktemp("newer-m2"), "minor",
                                rels=(iu.USER_LEVEL_FILE,))
    user = home / ".claude" / "commands" / "recall-state.md"
    old = user.read_bytes()
    c = iu.check(root, PYTHONPATH=newer, **env)
    hit = iu.lines_with(iu.out_of(c), "stale", "~/.claude/commands/recall-state.md")
    assert hit, iu.out_of(c)
    assert hit[0].count("replaces it") == 1, f"M1: the stale line repeats its fix: {hit[0]}"
    r = iu.rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
               "--no-search", "--apply", PYTHONPATH=newer, **env)
    out = iu.out_of(r)
    assert r.returncode == 0, out
    assert iu.NEWER_MARK in user.read_text(encoding="utf-8"), (
        f"M2: a plain --apply left the stale user-level copy:\n{out}")
    saved = sorted((rmx_home / "backups" / "commands").glob("recall-state.md.*"))
    assert len(saved) == 1 and saved[0].read_bytes() == old, (
        f"M2: the stale copy was not backed up: {saved}")


# ---- bsd-h1c2 confirm B3 and confirm-2: every user-level `--check` hint names a command that works
#
# The stale user-level line said `rmx install-hooks --apply` writes the pair; in an uncomposed
# project it does not (it writes no command at all), so the line stayed stale after the command
# it named (probe f-U6). The first fix covered the stale and local-edit branches from a hand list,
# and the out-of-sync branch kept the composed route (confirm-2, the PATTERN
# hint-route-not-followed, third sighting). The class check: one case per class
# `user_level_lines` can print (`compose.USER_LEVEL_CLASSES`, read from the module, not listed
# here), in a composed and an uncomposed sandbox. Each `rmx …` command the line names is run,
# literally, and the line must then read `generated`. A class with no plant below fails, so a
# class added to the module cannot skip the check. h1c2-c2-S1: a dropped preload on a user-level
# command is named with the backup route, never a bind to `agent:<command>`.


_SHOWN = "~/.claude/commands/recall-state.md"


def _hints(line: str) -> "list[list[str]]":
    import re
    return [c.split()[1:] for c in re.findall(r"`(rmx [^`]+)`", line)]


def _plant(cls: str, user: Path, tmp_path_factory, iu) -> "tuple[object, dict]":
    """(what to put at the user-level copy, extra env) for one class: bytes, None (no file) or
    "dir" (a directory, which no read can open)."""
    if cls == _compose.NOT_INSTALLED:
        return None, {}
    if cls == _compose.UNREADABLE:
        return "dir", {}
    if cls == _compose.CURRENT:
        return user.read_bytes(), {}
    if cls == _compose.OUT_OF_SYNC:
        text = user.read_text(encoding="utf-8")
        assert "model: inherit\n" in text, "fixture: recall-state has no `model: inherit` line"
        return text.replace("model: inherit\n", "model: inherit\nskills: [my-notes]\n",
                            1).encode("utf-8"), {}
    if cls == _compose.STALE:
        return user.read_bytes(), {"PYTHONPATH": iu.build_newer_site(
            tmp_path_factory.mktemp("newer-user"), "minor", rels=(iu.USER_LEVEL_FILE,))}
    if cls == _compose.LOCAL_EDIT:
        return b"my own recall-state\n", {}
    pytest.fail(f"no plant for the user-level class {cls!r}: add one, so its hint is followed")


def _put(user: Path, plant: object) -> None:
    import shutil
    if user.is_dir():
        shutil.rmtree(user)
    elif user.exists():
        user.unlink()
    if plant == "dir":
        user.mkdir(parents=True)
    elif plant is not None:
        user.write_bytes(plant)


def _class_line(out: str) -> "list[str]":
    """The `--check` line(s) classing the user-level recall-state (a local edit's diff lines,
    which name the path too, excluded)."""
    return [ln for ln in out.splitlines() if _SHOWN in ln
            and not ln.lstrip().startswith(("---", "+++"))]


def _no_bind(text: str) -> "list[str]":
    """The lines of `text` on the user-level recall-state that send the user to a bind."""
    return [ln for ln in text.splitlines() if "recall-state" in ln
            and ("who: agent:" in ln or "SubagentStart" in ln or "SKILL.md" in ln)]


@pytest.mark.parametrize("cls", _compose.USER_LEVEL_CLASSES, ids=lambda c: c.replace(" ", "-"))
@pytest.mark.parametrize("kind", ["composed", "uncomposed"])
def test_every_user_level_hint_works(kind, cls, tmp_path_factory, tmp_path, monkeypatch):
    iu, root, proj, home, rmx_home, env = _user_project(
        tmp_path, monkeypatch, roster=kind == "composed")
    user = home / ".claude" / "commands" / "recall-state.md"
    plant, extra = _plant(cls, user, tmp_path_factory, iu)
    pp = {**env, **extra}
    _put(user, plant)
    c = iu.check(root, **pp)
    out = iu.out_of(c)
    lines = _class_line(out)
    label = "generated" if cls == _compose.CURRENT else cls
    assert len(lines) == 1 and lines[0].strip().startswith(f"{label} "), (
        f"the {cls} plant did not print one `{label}` line for {_SHOWN}:\n{out}")
    line = lines[0]
    hints = _hints(line)
    if cls in (_compose.CURRENT, _compose.UNREADABLE):
        # nothing to do (current), or the OS error the line names: no command to follow
        assert not hints, f"the {cls} line names a command: {line}"
        return
    assert hints, f"the {cls} line names no command: {line}"
    for args in hints:
        _put(user, plant)
        r = iu.rmx(root, *args, timeout=180, **pp)
        ran = iu.out_of(r)
        assert r.returncode == 0, f"`rmx {' '.join(args)}` failed:\n{ran}"
        after = iu.out_of(iu.check(root, **pp))
        now = _class_line(after)
        assert now and now[0].strip().startswith("generated "), (
            f"B3: in a {kind} project `rmx {' '.join(args)}`, which the {cls} line names, left "
            f"{_SHOWN} {cls}:\n{line}\n---\n{after}")
        assert not _no_bind(ran), (
            f"h1c2-c2-S1: `rmx {' '.join(args)}` sends a user-level command's dropped preload "
            f"to a bind:\n{_no_bind(ran)}")
    if cls == _compose.OUT_OF_SYNC:
        assert "my-notes" in line, (
            f"the out-of-sync line does not name the dropped preload: {line}")
        assert not _no_bind(line), (
            f"h1c2-c2-S1: the --check line sends a user-level command's dropped preload to a "
            f"bind:\n{line}")
