"""The operator command for the deploy tree's Claude Code mod: `rmx mod status | enable | disable`
(task 24.7 R3, R4, d4, d5, d8, d9, d11; L500).

Why this module exists: the workstation runs the exact mod build its daemons run, from the deploy
tree (`upgrade.deploy_root() / "mod"`), and Claude Code 2.1.337 loads such a folder only from
`CLAUDE_CODE_PLUGIN_DIRS` in the process env or in the USER settings' `env` block, never a
project's (batch 6 row N3). Setting it by hand in `~/.claude/settings.json` is the kind of edit
`hooks.py` refuses to make silently ("we never silently edit ~/.claude/settings.json"), and a
live session writes the same file. So this is the ONE rmx writer of the user's Claude Code
settings, and it writes the way such a file must be written: backed up first through
`compose.Backup` (q2, `<user home>/backups/settings/`), a unified diff printed, `--dry-run`
first, a re-read that refuses when the bytes changed since the first read, and an atomic replace
that keeps the file's mode and writes a symlinked file at its target (bug-199's
`memory_index._atomic_write_text`, the one atomic write helper).

The only path either writer adds or removes is `<deploy_root()>/mod`, never the tree the command
runs from (bug-008's lesson: a user-global file is never pointed at a foreign tree), and both
refuse (exit 1, nothing written) when there is no deploy tree, the deploy tree has no
`mod/.claude-plugin/plugin.json`, or the settings file is not a JSON object.

It is CLI-only (d9, q1): a verb is a model tool or a mod engine call served by the daemon, and
this command writes the user's own settings, so it is an `INTERNAL_CLI` operator command as
`switch` is (L423); the click member `cli/mod_cmds.py` parses, calls down and prints.

`status` also says which copy served each recent session (d8): every mod request carries
`X-Rmx-Mod-Version` and `X-Rmx-Mod-Provenance`, the verb host logs them in the request's
`cli.log` row (24.2 R9, `telemetry.log_mod_verb`), and two copies named `rmx` never both load
(batch 6 row 22: the inline copy wins in every scope), so the rows are the durable record of
which build, from which copy, answered. An append failure there is not counted
(`telemetry._append_cli_row`), so no row reads "no mod request seen in these logs", never "no
mod".
"""
from __future__ import annotations

import difflib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

VAR = "CLAUDE_CODE_PLUGIN_DIRS"
PLUGIN = "rmx"
INLINE_ID = f"{PLUGIN}@inline"
MANIFEST_REL = "mod/.claude-plugin/plugin.json"
RECENT_SESSIONS = 10
LOG_TAIL_BYTES = 4 * 1024 * 1024    # status reads this much of each `cli.log`, newest end (bug-570)


class ModCtlError(Exception):
    """A refusal: the command exits 1 with this text on stderr and writes nothing."""


# ---- where things are ---------------------------------------------------------------------------

def settings_path() -> Path:
    """The user's Claude Code settings file: `$CLAUDE_CONFIG_DIR/settings.json` when the variable
    is set (the engine reads it there, rev row 13), else `~/.claude/settings.json`."""
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    base = Path(env).expanduser() if env else Path.home() / ".claude"
    return base / "settings.json"


@dataclass
class Deploy:
    root: "Path | None"
    version: "str | None"
    reason: "str | None"          # why there is no version; None when there is one

    @property
    def folder(self) -> "Path | None":
        return self.root / "mod" if self.root is not None else None


def deploy() -> Deploy:
    """`upgrade.deploy_root()` and its mod manifest's version, or the reason there is none."""
    from refmatrix import upgrade
    root = upgrade.deploy_root()
    if root is None:
        named = os.environ.get("RMX_DEPLOY_ROOT") or str(Path.home() / "refmatrix")
        return Deploy(None, None, f"no deploy tree: {named} holds no pyproject.toml "
                                  "(RMX_DEPLOY_ROOT names another)")
    manifest = root / MANIFEST_REL
    if not manifest.is_file():
        return Deploy(root, None, f"the deploy tree {root} has no {MANIFEST_REL}")
    try:
        version = json.loads(manifest.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError) as e:
        return Deploy(root, None, f"{manifest}: unreadable ({type(e).__name__}: {e})")
    if not isinstance(version, str) or not version:
        return Deploy(root, None, f"{manifest}: no version")
    return Deploy(root, version, None)


def _require_deploy() -> Deploy:
    d = deploy()
    if d.reason is not None:
        raise ModCtlError(f"{d.reason}; nothing written")
    return d


# ---- the settings file --------------------------------------------------------------------------

def _read(path: Path) -> "tuple[bytes | None, dict | None]":
    """(bytes, object) of a settings file, (None, None) when there is none. A file that is not a
    JSON object raises `ModCtlError` naming it."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None, None
    except OSError as e:
        raise ModCtlError(f"{path}: cannot read it ({type(e).__name__}: {e}); nothing written")
    try:
        obj = json.loads(data.decode("utf-8"))
    except ValueError as e:
        raise ModCtlError(f"{path} is not a JSON object: it does not parse ({e}); nothing "
                          "written")
    if not isinstance(obj, dict):
        raise ModCtlError(f"{path} is not a JSON object (it holds a {type(obj).__name__}); "
                          "nothing written")
    return data, obj


def _env_of(path: Path, obj: dict) -> "tuple[dict, str | None]":
    env = obj.get("env")
    if env is None:
        env = {}
    if not isinstance(env, dict):
        raise ModCtlError(f"{path}: `env` is not a JSON object; nothing written")
    value = env.get(VAR)
    if value is not None and not isinstance(value, str):
        raise ModCtlError(f"{path}: env.{VAR} is not a string; nothing written")
    return env, value


def entries(value: "str | None") -> "list[str]":
    """The value's entries, in order, split on the path separator as the engine splits it
    (rev row 14); empty entries are dropped."""
    return [e for e in (value or "").split(os.pathsep) if e.strip()]


def _resolved(entry: str) -> "Path | None":
    """An entry as the engine reads it: trimmed and `~`-expanded; one that is neither absolute
    nor `~`-led is skipped by the engine (None here)."""
    e = entry.strip()
    if not (e.startswith("~") or os.path.isabs(e)):
        return None
    try:
        return Path(e).expanduser().resolve()
    except (OSError, RuntimeError):
        return None


def _names(entry: str, folder: Path) -> bool:
    r = _resolved(entry)
    return r is not None and r == folder.resolve()


def _dumps(obj: dict) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def _diff(path: Path, old: "bytes | None", new: str) -> str:
    before = old.decode("utf-8") if old is not None else ""
    return "".join(difflib.unified_diff(
        before.splitlines(keepends=True), new.splitlines(keepends=True),
        fromfile=str(path) if old is not None else "/dev/null", tofile=f"{path} (after)"))


@dataclass
class Result:
    lines: "list[str]"            # what the command prints, in order
    wrote: bool = False
    backup: "Path | None" = None


def _write(path: Path, old: "bytes | None", new: str, dry_run: bool, said: "list[str]") -> Result:
    """R3's write: the diff; on `--dry-run` nothing more. Else the backup (an existing file only),
    a re-read that refuses when the bytes changed since the first read, then the atomic replace
    at the file's target (a symlink stays a link), the mode kept."""
    from refmatrix import compose, memory_index, taxonomy
    lines = list(said)
    diff = _diff(path, old, new)
    lines.append(diff.rstrip("\n"))
    if dry_run:
        lines.append(f"--dry-run: {path} not written")
        return Result(lines)
    backup = None
    if old is not None:
        try:
            backup = compose.Backup(path.parent).save(
                path.name, old, backup_dir=taxonomy.user_home() / "backups" / "settings",
                mode=stat.S_IMODE(path.stat().st_mode))     # bug-566: the source's mode
        except compose.BackupFailed as e:
            raise ModCtlError(e.message("rmx mod")) from e
        except OSError as e:
            raise ModCtlError(f"{path}: cannot read its mode for the backup ({type(e).__name__}: "
                              f"{e}); nothing written") from e
    try:
        now = path.read_bytes()
    except FileNotFoundError:
        now = None
    except OSError as e:
        raise ModCtlError(f"{path}: cannot re-read it before the write ({type(e).__name__}: "
                          f"{e}); nothing written")
    if now != old:
        raise ModCtlError(f"{path} changed since it was read (a live session writes it too); "
                          f"nothing written" + (f"; the backup {backup} holds it as first read"
                                                 if backup else "") + "; run it again")
    target = path.resolve() if path.is_symlink() else path
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        memory_index._atomic_write_text(target.parent, target.name, new)
    except OSError as e:
        raise ModCtlError(f"{target}: the write failed ({type(e).__name__}: {e}); the file is "
                          f"as it was" + (f"; backup {backup}" if backup else ""))
    lines.append(f"wrote {path}" + (f" (-> {target})" if target != path else ""))
    if backup is not None:
        lines.append(f"backup: {backup}")
    return Result(lines, wrote=True, backup=backup)


# ---- the two writers ----------------------------------------------------------------------------

def enable(dry_run: bool = False) -> Result:
    """Add `<deploy_root()>/mod` to the user settings' `env.CLAUDE_CODE_PLUGIN_DIRS`: the old
    entries, in order, then the deploy folder, joined by `os.pathsep`. Already present (entries
    compared resolved) → nothing written. No settings file → a new one holding only that `env`
    block (D6), no backup."""
    folder = _require_deploy().folder
    path = settings_path()
    old, obj = _read(path)
    if obj is None:
        new = _dumps({"env": {VAR: str(folder)}})
        return _write(path, None, new, dry_run, [
            f"{path}: no settings file existed; enable writes a new one holding only env.{VAR}"])
    env, value = _env_of(path, obj)
    have = entries(value)
    if any(_names(e, folder) for e in have):
        return Result([f"{path}: env.{VAR} already names the deploy copy {folder}; nothing "
                       "written"])
    out = dict(obj)
    out["env"] = {**env, VAR: os.pathsep.join(have + [str(folder)])}
    return _write(path, old, _dumps(out), dry_run, [])


def disable(dry_run: bool = False) -> Result:
    """Remove every entry that resolves to `<deploy_root()>/mod`; an emptied value removes the
    key, and an `env` left empty is removed. Nothing to remove, or no file → nothing written,
    no backup (D6)."""
    folder = _require_deploy().folder
    path = settings_path()
    old, obj = _read(path)
    if obj is None:
        return Result([f"{path}: no settings file, so nothing to remove; nothing written"])
    env, value = _env_of(path, obj)
    have = entries(value)
    kept = [e for e in have if not _names(e, folder)]
    if len(kept) == len(have):
        return Result([f"{path}: no env.{VAR} entry names the deploy copy {folder}; nothing "
                       "to remove, nothing written"])
    new_env = dict(env)
    if kept:
        new_env[VAR] = os.pathsep.join(kept)
    else:
        del new_env[VAR]
    out = dict(obj)
    if new_env:
        out["env"] = new_env
    else:
        del out["env"]
    return _write(path, old, _dumps(out), dry_run, [])


# ---- status -------------------------------------------------------------------------------------

def _scopes(cwd: Path) -> "list[tuple[str, Path]]":
    """The settings files R3 reads: the user's, then the current project's two (the cwd's
    `.claude/`, D3). A project file that IS the user file (a cwd of `~`) is read once."""
    user = settings_path()
    out = [("user", user)]
    for scope, name in (("project", "settings.json"), ("local", "settings.local.json")):
        p = cwd / ".claude" / name
        try:
            same = p.exists() and user.exists() and p.resolve() == user.resolve()
        except OSError:
            same = False
        if not same:
            out.append((scope, p))
    return out


@dataclass
class ModConfig:
    """Which mod the settings scopes `status` reads would load (CF2, task-cf2 D2
    `served_tools`): `folder`, the first `env.CLAUDE_CODE_PLUGIN_DIRS` entry (user scope first,
    then the project's two) that is an rmx plugin folder; `market`, an enabled `rmx@<market>`
    install (a folder rmx does not know); `unreadable`, each settings file that could not be
    read, named. No log is read."""
    folder: "Path | None"
    market: "str | None"
    unreadable: "list[str]"


def _plugin_folder(entry: str) -> "Path | None":
    r = _resolved(entry)
    if r is None:
        return None
    try:
        name = json.loads((r / ".claude-plugin" / "plugin.json").read_text(
            encoding="utf-8")).get("name")
    except (OSError, ValueError, AttributeError):
        return None
    return r if name == PLUGIN else None


def mod_configured(cwd: "Path | None" = None) -> ModConfig:
    """The settings scopes' answer to "is the rmx mod loaded here" (`ModConfig`), read the way
    `status` reads them: the user settings, then `<cwd>/.claude/settings.json` and
    `settings.local.json`. The process env is not read: a session started on these settings is
    what a dispatched agent runs in (0930-B1)."""
    cwd = Path(cwd) if cwd is not None else Path.cwd()
    folder: "Path | None" = None
    market: "str | None" = None
    unreadable: "list[str]" = []
    for _scope, p in _scopes(cwd):
        try:
            _data, obj = _read(p)
        except ModCtlError as e:
            unreadable.append(str(e).removesuffix("; nothing written"))
            continue
        if obj is None:
            continue
        env = obj.get("env")
        value = env.get(VAR) if isinstance(env, dict) else None
        if folder is None and isinstance(value, str):
            for e in entries(value):
                f = _plugin_folder(e)
                if f is not None:
                    folder = f
                    break
        plugins = obj.get("enabledPlugins")
        if isinstance(plugins, dict) and market is None:
            for key, on in plugins.items():
                if key.startswith(f"{PLUGIN}@") and key != INLINE_ID and on is True:
                    market = key
                    break
    return ModConfig(folder, market, unreadable)


def _plugins_of(path: Path) -> "tuple[dict, str | None]":
    """`enabledPlugins` of one settings file, or ({}, the reason it could not be read)."""
    try:
        _data, obj = _read(path)
    except ModCtlError as e:
        return {}, str(e).removesuffix("; nothing written")
    if obj is None:
        return {}, None
    plugins = obj.get("enabledPlugins")
    if plugins is None:
        return {}, None
    if not isinstance(plugins, dict):
        return {}, f"{path}: `enabledPlugins` is not a JSON object"
    return plugins, None


def _tail_text(log: Path) -> "str | None":
    """The last `LOG_TAIL_BYTES` of `log` as text, from a line boundary (the partial first line a
    mid-file start lands in is dropped, by design: it is not a parse failure); None when there is
    no log. bug-570: the served-copy lookup wants the newest rows, and a dev store's log is
    75 MB (0.86 s, 750 MB RSS read whole)."""
    try:
        with open(log, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            start = max(0, size - LOG_TAIL_BYTES)
            f.seek(start)
            data = f.read()
    except FileNotFoundError:
        return None
    if start > 0:
        nl = data.find(b"\n")
        data = data[nl + 1:] if nl >= 0 else b""
    return data.decode("utf-8", errors="replace")


def _mod_rows(log: Path) -> "tuple[list[dict], int]":
    from refmatrix import telemetry
    text = _tail_text(log)
    if text is None:
        return [], 0
    rows, bad = telemetry._parse_jsonl_counted(text)
    return [r for r in rows if r.get("invocation") == "mod"], bad


def _sessions(logs: "list[Path]") -> "tuple[list[dict], dict[str, int]]":
    """The newest `invocation: "mod"` row of each of the `RECENT_SESSIONS` most recent sessions
    across `logs`, newest first; and the unparseable line count per log (counted, never
    skipped silently)."""
    newest: "dict[object, dict]" = {}
    bad: "dict[str, int]" = {}
    for log in logs:
        rows, n = _mod_rows(log)
        if n:
            bad[str(log)] = n
        for r in rows:
            ts = str(r.get("ts") or "")
            key = r.get("session")
            had = newest.get(key)
            if had is None or ts >= had["ts"]:
                newest[key] = {"session": key, "ts": ts, "mod_version": r.get("mod_version"),
                               "mod_provenance": r.get("mod_provenance"), "log": str(log)}
    ordered = sorted(newest.values(), key=lambda s: s["ts"], reverse=True)
    return ordered[:RECENT_SESSIONS], bad


def status(cwd: "Path | None" = None) -> dict:
    """R3's status as one JSON-ready object (the keys red-247 pinned, `#issues` 5; D3)."""
    from refmatrix import discovery, hub
    cwd = Path(cwd) if cwd is not None else Path.cwd()
    path = settings_path()
    d = deploy()
    settings_error = None
    try:
        _data, obj = _read(path)
    except ModCtlError as e:
        obj, settings_error = None, str(e).removesuffix("; nothing written")
    value = options = None
    if obj is not None:
        env = obj.get("env")
        v = env.get(VAR) if isinstance(env, dict) else None
        value = v if isinstance(v, str) else None
        cfg = obj.get("pluginConfigs")
        inline = cfg.get(INLINE_ID) if isinstance(cfg, dict) else None
        options = inline.get("options") if isinstance(inline, dict) else None
    folder = d.folder
    installed, inline_off, unreadable = [], [], []
    for scope, p in _scopes(cwd):
        plugins, why = _plugins_of(p)
        if why is not None and p != path:
            unreadable.append(why)
        for key, on in plugins.items():
            if key.startswith(f"{PLUGIN}@") and key != INLINE_ID and on is True:
                installed.append({"id": key, "scope": scope, "file": str(p)})
        if plugins.get(INLINE_ID) is False:
            inline_off.append({"scope": scope, "file": str(p)})
    store = discovery.store_for_cwd(cwd)
    store_log = store / "cli.log" if store is not None else None
    global_log = hub.global_store_root() / "cli.log"
    logs = ([store_log] if store_log is not None else []) + [global_log]
    sessions, bad = _sessions(logs)
    return {
        "settings_file": str(path),
        "settings_error": settings_error,
        "settings_value": value,
        "process_value": os.environ.get(VAR),
        "names_deploy": folder is not None and any(_names(e, folder) for e in entries(value)),
        "deploy_root": str(d.root) if d.root is not None else None,
        "deploy_version": d.version,
        "deploy_reason": d.reason,
        "options": options,
        "installed": installed,
        "inline_off": inline_off,
        "unreadable_settings": unreadable,
        "cwd": str(cwd),
        "store_log": str(store_log) if store_log is not None else None,
        "global_log": str(global_log),
        "unparsed_log_lines": bad,
        "sessions": sessions,
    }


def status_lines(s: dict) -> "list[str]":
    """The text form of `status`: one fact a line, paths whole (never wrapped)."""
    out = [f"settings: {s['settings_file']}"]
    if s["settings_error"]:
        out.append(f"  unreadable: {s['settings_error']}")
    out.append(f"  env.{VAR}: {s['settings_value'] if s['settings_value'] is not None else '(not set)'}")
    out.append(f"  this process's {VAR}: "
               f"{s['process_value'] if s['process_value'] is not None else '(not set)'}")
    if s["deploy_reason"] is None:
        out.append(f"deploy copy: {s['deploy_root']}/mod at {s['deploy_version']}; the user "
                   f"settings {'load' if s['names_deploy'] else 'do not load'} it")
    else:
        out.append(f"deploy copy: none ({s['deploy_reason']})")
    out.append(f"  options (pluginConfigs[\"{INLINE_ID}\"]): "
               f"{json.dumps(s['options']) if s['options'] is not None else '(defaults)'}")
    for off in s["inline_off"]:
        out.append(f"{INLINE_ID} is turned off ({off['scope']} scope) in {off['file']}: the "
                   "deploy copy does not load there")
    for i in s["installed"]:
        out.append(f"installed copy enabled: {i['id']} ({i['scope']} scope) in {i['file']}; the "
                   f"inline copy loads first when both are on")
    for why in s["unreadable_settings"]:
        out.append(f"unreadable: {why}")
    if s["store_log"] is None:
        out.append(f"no store at or above {s['cwd']}: reading the global log alone")
    else:
        out.append(f"store log: {s['store_log']}")
    out.append(f"global log: {s['global_log']}")
    for log, n in s["unparsed_log_lines"].items():
        out.append(f"  {log}: {n} line(s) did not parse and were not read")
    if not s["sessions"]:
        out.append("no mod request seen in these logs")
    else:
        out.append(f"newest mod request of the {len(s['sessions'])} most recent sessions:")
        for r in s["sessions"]:
            out.append(f"  {r['ts']}  {r['session']}  {r['mod_version'] or '(no version)'}  "
                       f"{r['mod_provenance'] or '(no provenance)'}  {r['log']}")
    return out
