"""Task 24.7 RED (red-247, L476, L500): `rmx mod status | enable | disable`, the operator command
that turns the deploy tree's mod on for this user (R3, R4, d4, d9, d11; AC-2, AC-3, AC-4's status
half).

Through the entry point the operator calls: `python -m refmatrix.cli mod ...` under the test's
interpreter, with `PYTHONPATH` led by this checkout's `src/`. Nothing is faked: the settings files,
the deploy tree and the `cli.log` rows are real files in a fixture `HOME` under a short sandbox
root. Isolation (the brief's hard rule, AC-2): the child's `HOME` is the fixture's, its
`CLAUDE_CONFIG_DIR` is the fixture's `.claude`, and `RMX_DEPLOY_ROOT`, `CLAUDE_CODE_PLUGIN_DIRS`,
`REFMATRIX_ROOT`, `RMX_HOME` are removed from its environment, so no test reads or writes this
machine's `~/.claude`, its plugin list or a live store (the autouse fixture `fx` builds it).

API this file pins where the spec names none (red-247's notes, `#issues`; the lead ratifies):

  rmx mod enable [--dry-run]    exit 0; stdout: the unified diff of the settings file, and (not on
                                --dry-run) the backup's path. The backup is under
                                `<user home>/backups/settings/` (q2: `compose.Backup`), user home =
                                `$RMX_HOME` else `~/.refmatrix`.
  rmx mod disable [--dry-run]   the same, removing every entry that resolves to the deploy folder.
  refusals                      exit 1, nothing written: stderr holds "deploy tree" (no deploy
                                tree), "mod/.claude-plugin/plugin.json" (none in it), "not a JSON
                                object" (the settings file).
  rmx mod status --json         one object:
      settings_file   the file read ($CLAUDE_CONFIG_DIR/settings.json, else ~/.claude/settings.json)
      settings_value  its env.CLAUDE_CODE_PLUGIN_DIRS, or null
      process_value   the calling process's CLAUDE_CODE_PLUGIN_DIRS, or null
      names_deploy    whether settings_value holds the deploy folder (entries compared resolved)
      deploy_root     upgrade.deploy_root(), or null
      deploy_version  <deploy_root>/mod/.claude-plugin/plugin.json's version, or null
      deploy_reason   why there is no deploy_version (null when there is one)
      options         the user settings' pluginConfigs["rmx@inline"].options, or null (d11)
      installed       [{id, scope, file}]: every TRUE enabledPlugins key rmx@<m>, m != inline,
                      in the user settings and the current project's .claude/settings.json and
                      .claude/settings.local.json (scope user | project | local)
      inline_off      [{scope, file}]: every file of those three whose enabledPlugins["rmx@inline"]
                      is false (batch 6 row N6, L500 q7: that keeps the mod out)
      store_log       this store's .refmatrix/cli.log, or null for a cwd with no store
      global_log      the global store's cli.log (`~/.refmatrix/cli.log`, the hub's rows)
      sessions        newest first, at most 10: the newest `invocation: "mod"` row of each of the
                      10 most recent sessions, as {session, ts, mod_version, mod_provenance, log}
                      (`log` = the path of the cli.log it came from)
  rmx mod status                the text form: a cwd with no store says "no store"; no row says
                                "no mod request seen in these logs"; a file in `inline_off` is
                                one line naming `rmx@inline` and the file.

`rmx mod` is CLI-only (d9, q1): its `INTERNAL_CLI` rows are pinned in tests/test_verb_parity.py.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py

REPO = Path(__file__).resolve().parents[1]
VAR = "CLAUDE_CODE_PLUGIN_DIRS"
DEPLOY_VERSION = "9.8.7"
_SCRUB = ("RMX_DEPLOY_ROOT", VAR, "REFMATRIX_ROOT", "RMX_HOME", "CLAUDE_CONFIG_DIR")


@dataclass
class Fx:
    base: Path
    home: Path
    config: Path            # the fixture's `.claude` (CLAUDE_CONFIG_DIR)
    settings: Path          # config / settings.json
    deploy: Path            # the deploy tree (~/refmatrix in the fixture HOME)
    deploy_mod: Path        # what enable adds: <deploy_root()>/mod
    project: Path           # a project with a store (`.refmatrix/`) and its `.claude/`
    nostore: Path           # a directory with no store at or above it
    env: dict

    @property
    def backups(self) -> Path:
        return self.home / ".refmatrix" / "backups" / "settings"

    def backup_files(self) -> "list[Path]":
        return sorted(p for p in self.backups.rglob("*") if p.is_file()) if self.backups.exists() else []

    def write_settings(self, obj, path: "Path | None" = None) -> bytes:
        p = path or self.settings
        p.parent.mkdir(parents=True, exist_ok=True)
        data = (json.dumps(obj, indent=2) + "\n").encode("utf-8")
        p.write_bytes(data)
        return data

    def read_settings(self, path: "Path | None" = None):
        return json.loads((path or self.settings).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def fx() -> Fx:
    """The fixture HOME (AC-2): `<base>/h` with `.claude/` (CLAUDE_CONFIG_DIR), a deploy tree
    `refmatrix/` holding `pyproject.toml` and `mod/.claude-plugin/plugin.json` at 9.8.7, the global
    store `.refmatrix/`; a project with a store; a directory with no store."""
    base = Path(rmx_sandbox.short_root("rmo-")).resolve()
    for p in base.parents:
        assert not (p / ".refmatrix").is_dir(), (
            f"fixture: {p}/.refmatrix exists above the test root, so the no-store case has a store")
    home = base / "h"
    config = home / ".claude"
    config.mkdir(parents=True)
    (home / ".refmatrix").mkdir()
    deploy = home / "refmatrix"
    (deploy / "mod" / ".claude-plugin").mkdir(parents=True)
    (deploy / "pyproject.toml").write_text(
        f'[project]\nname = "refmatrix"\nversion = "{DEPLOY_VERSION}"\n', encoding="utf-8")
    (deploy / "mod" / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": "rmx", "version": DEPLOY_VERSION}, indent=2) + "\n", encoding="utf-8")
    project = base / "p"
    (project / ".refmatrix").mkdir(parents=True)
    (project / ".claude").mkdir()
    nostore = base / "n"
    nostore.mkdir()
    env = dict(os.environ)
    for k in _SCRUB:
        env.pop(k, None)
    env["HOME"] = str(home)
    env["CLAUDE_CONFIG_DIR"] = str(config)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO / "src")] + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p])
    f = Fx(base=base, home=home, config=config, settings=config / "settings.json", deploy=deploy,
           deploy_mod=deploy / "mod", project=project, nostore=nostore, env=env)
    try:
        yield f
    finally:
        shutil.rmtree(base, ignore_errors=True)


def mod(fx: Fx, *args: str, cwd: "Path | None" = None,
        env: "dict | None" = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "refmatrix.cli", "mod", *args],
                          cwd=str(cwd or fx.project), env=env or fx.env,
                          capture_output=True, text=True, timeout=120)


def said(r: subprocess.CompletedProcess, args) -> str:
    return (f"rmx mod {' '.join(args)}: exit {r.returncode}\nstdout: {r.stdout[-1500:]}\n"
            f"stderr: {r.stderr[-1500:]}")


def ok(fx: Fx, *args: str, **kw) -> subprocess.CompletedProcess:
    r = mod(fx, *args, **kw)
    assert r.returncode == 0, said(r, args)
    return r


def status_json(fx: Fx, **kw) -> dict:
    r = ok(fx, "status", "--json", **kw)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        raise AssertionError(f"rmx mod status --json printed no JSON object: {r.stdout[-1500:]}")


def entries(value: "str | None") -> "list[str]":
    return [e for e in (value or "").split(os.pathsep) if e]


def has_diff_adding(text: str, path: Path, sign: str = "+") -> bool:
    lines = text.splitlines()
    return (any(ln.startswith("---") for ln in lines) and any(ln.startswith("+++") for ln in lines)
            and any(ln.startswith(sign) and not ln.startswith(sign * 3) and str(path) in ln
                    for ln in lines))


# ---- AC-2: enable ------------------------------------------------------------------------------

@pytest.mark.parametrize("shape", ["plain", "mode-0600", "symlinked"])
def test_enable_adds_the_deploy_mod_to_the_user_env_and_keeps_other_keys(fx, shape):
    """R3, AC-2: `enable` writes `<deploy_root()>/mod` into the user settings' `env` block; every
    other key (top level and in `env`) is kept. R3's write: the file's mode is kept, and a
    symlinked settings file is written at its target (the link stays a link)."""
    before = {"model": "opus", "permissions": {"allow": ["Bash(ls:*)"]}, "env": {"FOO": "1"}}
    target = fx.settings
    if shape == "symlinked":
        target = fx.base / "dotfiles" / "settings.json"
        fx.write_settings(before, target)
        fx.settings.symlink_to(target)
    else:
        fx.write_settings(before)
    if shape == "mode-0600":
        os.chmod(fx.settings, 0o600)
    ok(fx, "enable")
    after = fx.read_settings(target)
    assert after["env"].get(VAR) == str(fx.deploy_mod), (
        f"env.{VAR} is {after['env'].get(VAR)!r}, expected the deploy folder {fx.deploy_mod}")
    assert after["env"]["FOO"] == "1", after
    assert {k: v for k, v in after.items() if k != "env"} == {
        k: v for k, v in before.items() if k != "env"}, after
    if shape == "mode-0600":
        assert stat.S_IMODE(os.stat(fx.settings).st_mode) == 0o600, "the file's mode was not kept"
        # bug-566: the backup holds the same secrets, so it keeps the source's mode too
        (saved,) = fx.backup_files()
        assert stat.S_IMODE(os.stat(saved).st_mode) == 0o600, (
            f"the backup {saved} is {oct(stat.S_IMODE(os.stat(saved).st_mode))}, the source 0600")
    if shape == "symlinked":
        assert fx.settings.is_symlink(), "the symlink was replaced by a file"
        assert os.readlink(fx.settings) == str(target)


def test_enable_appends_after_an_existing_entry_with_os_pathsep(fx):
    """R3, AC-2: the value becomes the old entries, in order, then the deploy folder, joined by
    `os.pathsep` (the engine splits on the path delimiter: rev row 14)."""
    old = f"/opt/one{os.pathsep}/opt/two"
    fx.write_settings({"env": {VAR: old}})
    ok(fx, "enable")
    assert fx.read_settings()["env"][VAR] == f"{old}{os.pathsep}{fx.deploy_mod}"


def test_enable_backs_up_first_and_prints_the_diff_and_dry_run_writes_nothing(fx):
    """R3, AC-2, q2: `--dry-run` prints the diff and writes nothing (no file change, no backup);
    `enable` backs the file up (its bytes as they were) under `<user home>/backups/settings/`,
    writes, and prints the unified diff and the backup's path."""
    original = fx.write_settings({"model": "opus"})
    dry = ok(fx, "enable", "--dry-run")
    assert has_diff_adding(dry.stdout, fx.deploy_mod), (
        f"--dry-run printed no unified diff adding {fx.deploy_mod}: {dry.stdout[-1500:]}")
    assert fx.settings.read_bytes() == original, "--dry-run changed the settings file"
    assert fx.backup_files() == [], f"--dry-run made a backup: {fx.backup_files()}"
    r = ok(fx, "enable")
    assert has_diff_adding(r.stdout, fx.deploy_mod), f"enable printed no diff: {r.stdout[-1500:]}"
    saved = fx.backup_files()
    assert len(saved) == 1, f"expected one backup under {fx.backups}, found {saved}"
    assert saved[0].read_bytes() == original, "the backup does not hold the file as it was"
    assert str(saved[0]) in r.stdout, f"enable did not print the backup's path {saved[0]}"
    assert fx.read_settings()["env"][VAR] == str(fx.deploy_mod)


@pytest.mark.parametrize("present", ["by-enable", "tilde-spelled"])
def test_a_second_enable_writes_nothing(fx, present):
    """R3, AC-2: the deploy folder already present (entries compared RESOLVED: a `~`-led entry
    naming it counts) → exit 0 and nothing written: no change, no backup."""
    if present == "by-enable":
        fx.write_settings({"model": "opus"})
        ok(fx, "enable")
    else:
        fx.write_settings({"env": {VAR: "~/refmatrix/mod"}})
    data, mtime = fx.settings.read_bytes(), fx.settings.stat().st_mtime_ns
    n = len(fx.backup_files())
    ok(fx, "enable")
    assert fx.settings.read_bytes() == data, "a second enable changed the settings file"
    assert fx.settings.stat().st_mtime_ns == mtime, "a second enable rewrote the settings file"
    assert len(fx.backup_files()) == n, "a second enable made a backup"


# ---- AC-2: disable -----------------------------------------------------------------------------

@pytest.mark.parametrize("before", [
    pytest.param({"model": "opus"}, id="absent"),
    pytest.param({"model": "opus", "env": {VAR: "/opt/other"}}, id="other-entry"),
    pytest.param({"model": "opus", "env": {"FOO": "1"}}, id="other-env-keys"),
])
def test_disable_restores_the_previous_value(fx, before):
    """R3, AC-2: `disable` after `enable` restores the file's settings: an entry it added leaves,
    another entry stays; an emptied value removes the key, and an emptied `env` is removed. It
    backs up and prints the diff as `enable` does."""
    fx.write_settings(before)
    ok(fx, "enable")
    assert str(fx.deploy_mod) in entries(fx.read_settings()["env"][VAR])
    n = len(fx.backup_files())
    r = ok(fx, "disable")
    assert fx.read_settings() == before, f"disable left {fx.read_settings()}, expected {before}"
    assert has_diff_adding(r.stdout, fx.deploy_mod, sign="-"), (
        f"disable printed no diff removing {fx.deploy_mod}: {r.stdout[-1500:]}")
    assert len(fx.backup_files()) == n + 1, "disable made no backup"


# ---- AC-2: the path written, the refusals, the file read ------------------------------------

def test_enable_under_the_dev_tree_interpreter_writes_the_deploy_tree(fx):
    """R3, AC-2: run by the dev tree's interpreter on this checkout's source, `enable` adds the
    fixture's `<deploy_root()>/mod`, never the tree the command runs from."""
    probe = subprocess.run([sys.executable, "-c", "import refmatrix; print(refmatrix.__file__)"],
                           env=fx.env, cwd=str(fx.project), capture_output=True, text=True,
                           timeout=60)
    assert Path(probe.stdout.strip()).resolve().is_relative_to(REPO / "src"), (
        f"fixture: the child does not import this checkout: {probe.stdout}{probe.stderr}")
    fx.write_settings({})
    ok(fx, "enable")
    got = entries(fx.read_settings()["env"][VAR])
    assert got == [str(fx.deploy_mod)], got
    assert not any(Path(e).expanduser().resolve().is_relative_to(REPO) for e in got), (
        f"enable wrote the running tree ({REPO}): {got}")


@pytest.mark.parametrize("writer", ["enable", "disable"])
@pytest.mark.parametrize("broken", ["no-deploy-tree", "no-mod-manifest", "not-a-json-object"])
def test_enable_and_disable_refuse_and_write_nothing(fx, broken, writer):
    """R3, AC-2, D6 (`#red-rulings`: `disable` refuses as `enable` does): no deploy tree, a deploy
    tree with no `mod/.claude-plugin/plugin.json`, or a settings file that is not a JSON object →
    exit 1, stderr naming the reason, nothing written (the file unchanged, no backup). Row 12's
    `enable` legs, and A1's `disable` legs (the file names the deploy folder, so `disable` has
    something it would remove)."""
    if broken == "not-a-json-object":
        fx.settings.write_text("[1, 2]\n", encoding="utf-8")
    else:
        fx.write_settings({"model": "opus", "env": {VAR: str(fx.deploy_mod)}})
    if broken == "no-deploy-tree":
        (fx.deploy / "pyproject.toml").unlink()
    if broken == "no-mod-manifest":
        (fx.deploy_mod / ".claude-plugin" / "plugin.json").unlink()
    data = fx.settings.read_bytes()
    r = mod(fx, writer)
    assert r.returncode == 1, said(r, [writer])
    reason = {"no-deploy-tree": "deploy tree", "no-mod-manifest": "mod/.claude-plugin/plugin.json",
              "not-a-json-object": "not a JSON object"}[broken]
    assert reason.lower() in r.stderr.lower(), f"stderr does not name {reason!r}: {r.stderr[-800:]}"
    assert fx.settings.read_bytes() == data, f"a refused {writer} changed the settings file"
    assert fx.backup_files() == [], f"a refused {writer} made a backup: {fx.backup_files()}"


@pytest.mark.parametrize("state", ["no-entry", "no-file"])
def test_disable_with_nothing_to_remove_writes_nothing_and_says_so(fx, state):
    """D6 (A1): `disable` when no entry resolves to the deploy folder, or with no settings file at
    all → exit 0, nothing written (the file unchanged, or still absent), no backup, and a line
    saying so. Pinned (red-247's notes): the line names the settings file and holds "nothing"."""
    if state == "no-entry":
        fx.write_settings({"model": "opus", "env": {VAR: "/opt/other"}})
        data, mtime = fx.settings.read_bytes(), fx.settings.stat().st_mtime_ns
    else:
        assert not fx.settings.exists()
    r = ok(fx, "disable")
    if state == "no-entry":
        assert fx.settings.read_bytes() == data, "disable with nothing to remove changed the file"
        assert fx.settings.stat().st_mtime_ns == mtime, "disable with nothing to remove rewrote it"
    else:
        assert not fx.settings.exists(), "disable with no settings file created one"
    assert fx.backup_files() == [], (
        f"disable with nothing to remove made a backup: {fx.backup_files()}")
    out = r.stdout + r.stderr
    hit = [ln for ln in out.splitlines() if str(fx.settings) in ln and "nothing" in ln.lower()]
    assert hit, f"no line names {fx.settings} and says nothing was removed:\n{out[-1500:]}"


def test_enable_with_no_settings_file_writes_only_the_env_block_and_says_none_existed(fx):
    """D6 (A1): `enable` with no settings file writes a new file holding only
    `{"env": {"CLAUDE_CODE_PLUGIN_DIRS": "<deploy_root>/mod"}}`, makes no backup (there is nothing
    to back up), and prints a line naming the file and saying none existed. Pinned (red-247's
    notes): that line holds "no settings file", "none existed", "did not exist" or "not exist"."""
    assert not fx.settings.exists()
    r = ok(fx, "enable")
    assert fx.settings.exists(), "enable with no settings file wrote none"
    assert fx.read_settings() == {"env": {VAR: str(fx.deploy_mod)}}, fx.read_settings()
    assert fx.backup_files() == [], (
        f"enable with no settings file made a backup: {fx.backup_files()}")
    out = r.stdout + r.stderr
    said_none = re.compile(r"no settings file|none existed|did not exist|not exist", re.I)
    hit = [ln for ln in out.splitlines() if str(fx.settings) in ln and said_none.search(ln)]
    assert hit, f"no line names {fx.settings} and says none existed:\n{out[-1500:]}"


def test_the_settings_file_follows_claude_config_dir(fx):
    """R3, AC-2 (rev row 13): the file is `$CLAUDE_CONFIG_DIR/settings.json` when it is set, else
    `~/.claude/settings.json`; the other file is not touched."""
    other = fx.base / "cfg2"
    moved = other / "settings.json"
    fx.write_settings({"model": "moved"}, moved)
    home_file = fx.write_settings({"model": "home"})
    env = dict(fx.env, CLAUDE_CONFIG_DIR=str(other))
    assert status_json(fx, env=env)["settings_file"] == str(moved)
    ok(fx, "enable", env=env)
    assert fx.read_settings(moved)["env"][VAR] == str(fx.deploy_mod)
    assert fx.settings.read_bytes() == home_file, "enable under CLAUDE_CONFIG_DIR wrote ~/.claude"
    unset = {k: v for k, v in fx.env.items() if k != "CLAUDE_CONFIG_DIR"}
    assert status_json(fx, env=unset)["settings_file"] == str(fx.home / ".claude" / "settings.json")
    ok(fx, "enable", env=unset)
    assert fx.read_settings()["env"][VAR] == str(fx.deploy_mod)


# ---- AC-3, R3: the installed copies and the project switch -------------------------------------

def _settings_at(fx: Fx, scope: str) -> Path:
    return {"user": fx.settings, "project": fx.project / ".claude" / "settings.json",
            "local": fx.project / ".claude" / "settings.local.json"}[scope]


@pytest.mark.parametrize("scope", ["user", "project", "local"])
def test_status_lists_an_enabled_marketplace_rmx(fx, scope):
    """R3, R4, AC-3: every TRUE `enabledPlugins` key `rmx@<m>` (m other than `inline`) in the user
    settings and the current project's two settings files is listed with its scope and file; a
    false one, `rmx@inline` and another plugin are not. (Batch 6 row 22: the inline copy wins in
    every scope, so there is no refusal to test: RED row 15 is dropped.)"""
    fx.write_settings({"model": "opus"})
    path = _settings_at(fx, scope)
    plugins = {"rmx@tangentland": True, "rmx@elsewhere": False, "rmx@inline": True,
               "other@tangentland": True}
    if path == fx.settings:
        fx.write_settings({"model": "opus", "enabledPlugins": plugins})
    else:
        fx.write_settings({"enabledPlugins": plugins}, path)
    got = status_json(fx)["installed"]
    assert got == [{"id": "rmx@tangentland", "scope": scope, "file": str(path)}], got


@pytest.mark.parametrize("scope", ["project", "local", "user"])
def test_status_shows_a_settings_file_that_turns_the_inline_copy_off(fx, scope):
    """L500 q7, batch 6 row N6: `enabledPlugins["rmx@inline"]: false` in a project's
    `.claude/settings.json` keeps the mod out of that project's sessions (a user-level false does
    the same; D7: a project's `.claude/settings.local.json` too, probed yes), so `rmx mod status`
    shows it: `inline_off` names the scope and the file, and the text form has one line naming
    `rmx@inline` and the file. A true value in the project's other file is not listed."""
    fx.write_settings({"env": {VAR: str(fx.deploy_mod)}})
    path = _settings_at(fx, scope)
    if path == fx.settings:
        fx.write_settings({"env": {VAR: str(fx.deploy_mod)}, "enabledPlugins": {"rmx@inline": False}})
    else:
        fx.write_settings({"enabledPlugins": {"rmx@inline": False}}, path)
        other = _settings_at(fx, "project" if scope == "local" else "local")
        fx.write_settings({"enabledPlugins": {"rmx@inline": True}}, other)
    got = status_json(fx)
    assert got.get("inline_off") == [{"scope": scope, "file": str(path)}], got.get("inline_off")
    text = ok(fx, "status").stdout
    hit = [ln for ln in text.splitlines() if "rmx@inline" in ln and str(path) in ln]
    assert hit, f"no status line names rmx@inline and {path}:\n{text[-1500:]}"


# ---- AC-4, R3: the session record --------------------------------------------------------------

def _mod_row(session: str, ts: str, version: "str | None", provenance: "str | None") -> dict:
    """A row as `telemetry.log_mod_verb` writes it (24.2 R9; the host's own writing is pinned by
    tests/test_verb_host_http.py::test_the_mod_headers_land_in_the_requests_cli_log_row)."""
    return {"ts": ts, "invocation": "mod", "source": "mod", "cmd": "verb rmx_context",
            "session": session, "hook_event": None, "prompt_id": None, "agent_id": None,
            "t_start_ms": 0, "t_end_ms": 1, "queue_ms": 0, "wall_ms": 1, "latency_ms": 1,
            "status": 200, "outcome": "ok", "mod_version": version, "mod_provenance": provenance,
            "pid": 1}


def _write_log(path: Path, rows: "list[dict]") -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


@pytest.mark.parametrize("where", ["store-and-global", "no-store-no-rows"])
def test_status_json_reports_the_newest_version_and_provenance_per_session(fx, where):
    """R3, d8, AC-4: from this store's `cli.log` and the global store's (the hub's rows), the
    newest `invocation: "mod"` row of each of the 10 most recent sessions, newest first, with the
    log it came from; a row sent without the headers reads null; a shell row is not a mod row. A
    cwd with no store reads the global log alone and says so; no row says "no mod request seen in
    these logs", never "no mod"."""
    fx.write_settings({})
    store_log = fx.project / ".refmatrix" / "cli.log"
    global_log = fx.home / ".refmatrix" / "cli.log"
    if where == "no-store-no-rows":
        _write_log(global_log, [{"ts": "2026-12-06T10:00:00", "invocation": "cli",
                                 "session": "S-a", "cmd": "status"}])
        got = status_json(fx, cwd=fx.nostore)
        assert got["store_log"] is None, got
        assert got["global_log"] == str(global_log), got
        assert got["sessions"] == [], got["sessions"]
        text = ok(fx, "status", cwd=fx.nostore).stdout
        assert "no store" in text, f"the text does not say the cwd has no store:\n{text[-1500:]}"
        assert "no mod request seen in these logs" in text, text[-1500:]
        return
    rows = [_mod_row(f"S-c{i:02d}", f"2026-12-06T09:00:{i:02d}", "0.90.0", "rmx@inline")
            for i in range(1, 10)]
    rows += [_mod_row("S-a", "2026-12-06T10:00:01", "0.91.0", "rmx@inline"),
             _mod_row("S-b", "2026-12-06T10:00:03", None, None),
             _mod_row("S-a", "2026-12-06T10:00:05", "0.92.0", "rmx@inline"),
             {"ts": "2026-12-06T10:00:09", "invocation": "cli", "session": "S-a",
              "cmd": "status", "mod_version": "shell", "mod_provenance": "shell"}]
    _write_log(store_log, rows)
    _write_log(global_log, [_mod_row("S-g", "2026-12-06T11:00:00", "0.92.0", "rmx@tangentland")])
    got = status_json(fx)
    assert got["store_log"] == str(store_log) and got["global_log"] == str(global_log), got
    want = [{"session": "S-g", "ts": "2026-12-06T11:00:00", "mod_version": "0.92.0",
             "mod_provenance": "rmx@tangentland", "log": str(global_log)},
            {"session": "S-a", "ts": "2026-12-06T10:00:05", "mod_version": "0.92.0",
             "mod_provenance": "rmx@inline", "log": str(store_log)},
            {"session": "S-b", "ts": "2026-12-06T10:00:03", "mod_version": None,
             "mod_provenance": None, "log": str(store_log)}]
    want += [{"session": f"S-c{i:02d}", "ts": f"2026-12-06T09:00:{i:02d}", "mod_version": "0.90.0",
              "mod_provenance": "rmx@inline", "log": str(store_log)} for i in range(9, 2, -1)]
    assert got["sessions"] == want, json.dumps(got["sessions"], indent=1)


def test_status_reads_the_logs_tail_not_the_whole_file(fx):
    """bug-570: the served-copy lookup reads the newest end of `cli.log` (a dev store's is 75 MB).
    A log of one old mod row and 5 MiB of junk, then 5 MiB of valid shell rows (more than the 4 MiB
    status reads), then the newest mod rows, reports the newest session and counts none of the
    junk as unparsed (the head is not read, and the tail starts mid-line by design)."""
    fx.write_settings({})
    store_log = fx.project / ".refmatrix" / "cli.log"
    mib = 1024 * 1024
    old = json.dumps(_mod_row("S-old", "2026-12-01T09:00:00", "0.90.0", "rmx@inline")) + "\n"
    junk = ("x" * 99 + "\n") * (5 * mib // 100)
    shell = (json.dumps({"ts": "2026-12-06T09:00:00", "invocation": "cli", "session": "S-sh",
                         "cmd": "status", "pad": "p" * 60}) + "\n") * (5 * mib // 140)
    new = "".join(json.dumps(_mod_row("S-new", f"2026-12-06T10:00:0{i}", "0.92.0", "rmx@inline"))
                  + "\n" for i in range(3))
    store_log.write_text(old + junk + shell + new, encoding="utf-8")
    assert len((shell + new).encode()) > 4 * mib and store_log.stat().st_size > 10 * mib
    got = status_json(fx)
    assert [(x["session"], x["ts"]) for x in got["sessions"]] == [("S-new", "2026-12-06T10:00:02")], (
        got["sessions"])
    assert got["unparsed_log_lines"] == {}, got["unparsed_log_lines"]


@pytest.mark.parametrize("deploy", ["present", "no-deploy-tree", "no-mod-manifest"])
def test_status_json_reports_the_env_the_deploy_version_and_the_options(fx, deploy):
    """R3, d11, AC-2: the file read; its value and the calling process's; whether the value names
    the deploy folder (a `~`-led spelling counts); `deploy_root()` and its mod manifest's version,
    or the reason there is none; the deploy copy's options (`pluginConfigs["rmx@inline"]`, never
    an installed copy's). `status` exits 0 whatever it finds."""
    value = f"/opt/a{os.pathsep}~/refmatrix/mod"
    fx.write_settings({"env": {VAR: value, "FOO": "1"},
                       "pluginConfigs": {"rmx@inline": {"options": {"status_line": "compact"}},
                                         "rmx@tangentland": {"options": {"status_line": "off"}}}})
    if deploy == "no-deploy-tree":
        (fx.deploy / "pyproject.toml").unlink()
    if deploy == "no-mod-manifest":
        (fx.deploy_mod / ".claude-plugin" / "plugin.json").unlink()
    got = status_json(fx, env=dict(fx.env, **{VAR: "/opt/proc"}))
    assert got["settings_file"] == str(fx.settings), got
    assert got["settings_value"] == value, got
    assert got["process_value"] == "/opt/proc", got
    assert got["options"] == {"status_line": "compact"}, got
    if deploy == "present":
        assert got["deploy_root"] == str(fx.deploy), got
        assert got["deploy_version"] == DEPLOY_VERSION, got
        assert got["deploy_reason"] is None, got
        assert got["names_deploy"] is True, got
    elif deploy == "no-deploy-tree":
        assert got["deploy_root"] is None and got["deploy_version"] is None, got
        assert "deploy tree" in str(got["deploy_reason"]).lower(), got
        assert got["names_deploy"] is False, got
    else:
        assert got["deploy_root"] == str(fx.deploy) and got["deploy_version"] is None, got
        assert "mod/.claude-plugin/plugin.json" in str(got["deploy_reason"]), got
