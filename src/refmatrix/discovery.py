"""Cross-store discovery + per-store status/footprint.

There is no global registry of refmatrix stores — each `.refmatrix/` is
independent. This module reconstructs the machine-wide view from three sources
(launchd plists, a UI-written registry cache, and the cwd), and reports each
store's daemon liveness, supervision state, and disk footprint. Read-only:
nothing here mutates a catalog. Used by the hub + web UI.
"""
from __future__ import annotations

import json
import os
import plistlib
import subprocess
from pathlib import Path
from typing import Any, Iterable

from refmatrix import launchctl
from refmatrix.taxonomy import user_home
from refmatrix.workdir import current_dir


REGISTRY_FILE = "registry.json"


# ---- registry cache -------------------------------------------------------


def registry_path() -> Path:
    return user_home() / REGISTRY_FILE


def load_registry() -> list[str]:
    p = registry_path()
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text())
        roots = data.get("roots", data) if isinstance(data, dict) else data
        return [str(r) for r in roots] if isinstance(roots, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_registry(roots: list[str]) -> None:
    p = registry_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"roots": sorted(set(roots))}, indent=2))
    tmp.replace(p)


def register_root(root: Path) -> None:
    """Add a `.refmatrix` root to the registry cache (idempotent)."""
    key = str(Path(root).resolve())
    roots = load_registry()
    if key not in roots:
        roots.append(key)
        save_registry(roots)


def unregister_root(root: Path) -> None:
    key = str(Path(root).resolve())
    roots = [r for r in load_registry() if r != key]
    save_registry(roots)


# ---- discovery ------------------------------------------------------------


def _roots_from_launchd() -> list[Path]:
    out: list[Path] = []
    d = launchctl.LAUNCH_AGENTS_DIR
    if not d.is_dir():
        return out
    for plist in d.glob(f"{launchctl.LABEL_PREFIX}*.plist"):
        try:
            data = plistlib.loads(plist.read_bytes())
            r = (data.get("EnvironmentVariables") or {}).get("REFMATRIX_ROOT")
            if r:
                out.append(Path(r))
        except (OSError, plistlib.InvalidFileException):
            continue
    return out


def is_global_root(root: Path) -> bool:
    """True if `root` IS the user-level global store (`~/.refmatrix`, the hub
    home). The home dir doubles as the global store; it is named "global"
    rather than by its parent dir ("tholley")."""
    try:
        return Path(root).resolve() == user_home().resolve()
    except OSError:
        return False


def root_from_projects_slug(cwd: Path, *, include_caller: bool = True) -> "Path | None":
    """When `cwd` is inside `~/.claude/projects/<slug>/...`, resolve the project
    store whose slug matches `<slug>`. The slug is Claude Code's lossy cwd
    encoding (`/` and `_` → `-`) of the project dir — the same encoding
    `handoff.default_memory_dir` uses — so match it against the discovered
    roots' encoded parent dirs rather than trying to invert it (lossy). Moved here
    from `cli` with `resolve_root` (bug-389).

    `include_caller=False` (task 26.5 AC-1, P3): the caller's own root is not a candidate, so
    `rmx memory organise` resolves a memdir's store the same from every directory."""
    slug = _projects_slug_under(cwd)
    if slug is None:
        return None
    for root in discover_roots(include_caller=include_caller):
        if projects_slug(root.parent) == slug:
            return root
    return None


def _projects_slug_under(path: Path) -> "str | None":
    """The `<slug>` of `~/.claude/projects/<slug>/...` when `path` is under it, else None. Shared
    by `root_from_projects_slug` (which store a slug dir belongs to) and `store_owns_path`
    (whether a store owns a path), so the two read the slug dir alike (bug-677)."""
    projects = Path.home() / ".claude" / "projects"
    for base in (projects, projects.resolve()):
        try:
            rel = Path(path).relative_to(base)
        except ValueError:
            continue
        return rel.parts[0] if rel.parts else None
    return None


def projects_slug(path: Path) -> str:
    """Claude Code's lossy encoding of a project dir into its `~/.claude/projects/<slug>` name:
    `/` and `_` become `-` (the encoding `handoff.default_memory_dir` writes with)."""
    return str(Path(path).resolve()).replace("/", "-").replace("_", "-")


def _store_walk(cwd: Path) -> "Path | None":
    """THE one walk from a directory to its project store (bug-389; task 24.3 R3, d10): a
    `~/.claude/projects/<slug>/` cwd's project store first (the generic walk would climb past it
    to the home store and mis-resolve every memory op run there to partition `global`), else
    the nearest `.refmatrix` at or above `cwd` that is NOT the user-level global store, else
    None. `resolve_root` and `store_for_cwd` are this walk with their own tails; there is no
    second walk."""
    proj_root = root_from_projects_slug(cwd)
    if proj_root is not None:
        return proj_root
    return _nearest_store(cwd)


def _nearest_store(d: Path) -> "Path | None":
    """The nearest `.refmatrix` at or above directory `d` that is NOT the user-level global store,
    else None: `_store_walk`'s tail, shared with `store_owns_path` (bug-677)."""
    for p in [d, *d.parents]:
        cand = p / ".refmatrix"
        if cand.is_dir() and not is_global_root(cand):
            return cand
    return None


def store_owns_path(root: Path, path: Path) -> bool:
    """True when the file at `path` belongs to the store at `root`: the store `_store_walk` gives
    for the file's directory is `root`. A path under `~/.claude/projects/<slug>/` belongs to the
    store whose project dir encodes to `<slug>` (the project's memory dir: bug-202's route, kept);
    any other path to the nearest non-global `.refmatrix` at or above it. A path in a littlebig
    clone, a scratchpad, `/private/tmp` or another project's tree has no store or another one,
    so it is not `root`'s; the global store owns no path (it tracks none).

    bug-677 (bsd-350, 2026-12-08): the PostToolUse edit hook (`rmx sync --enqueue-only -f <path>`)
    and the mod's edit observe enqueued every path an edit named into the session's store: the
    dev store held 809 entities at clone paths and 44 under `/private/tmp`, written by teammates
    and subagents of the lead's session. `sync.enqueue_owned` asks this before a path enters the
    queue. The slug test reads the store's own project dir, not `discover_roots()` (a launchd
    read and a registry write on the hottest hook path), so a store not yet registered still
    owns its memory dir. `path` need not exist (an edit may name a file a later call deletes)."""
    return ownership_refusal(root, path) is None


def ownership_refusal(root: Path, path: Path) -> "str | None":
    """None when the store at `root` owns `path` (`store_owns_path`), else why not, for the
    refusal's ledger row: `outside the store's project <proj>`, or, when the path's owner is the
    store's own directory under another spelling (APFS is case-insensitive and `.resolve()` keeps
    the given case), `the store's project <proj> spelled in another letter case`. bsd-677 M1:
    the case-variant was refused (rightly: indexed, it would be a second path string for one
    file) but said to be "outside the project". The path is resolved first, so a `..` that
    climbs out of the tree and a symlink inside it pointing out are judged where they land
    (bsd-677 S1)."""
    root = Path(root).resolve()
    proj = root.parent
    outside = f"outside the store's project {proj}"
    p = Path(path).resolve()
    slug = _projects_slug_under(p)
    if slug is not None:
        owned = not is_global_root(root) and projects_slug(proj) == slug
        return None if owned else outside
    owner = _nearest_store(p.parent)
    if owner is None:
        return outside
    owner = owner.resolve()
    if owner == root:
        return None
    try:
        same_dir = os.path.samefile(owner, root)
    except OSError:
        same_dir = False
    if same_dir:
        return f"the store's project {proj} spelled in another letter case"
    return outside


def resolve_root(cwd: Path) -> Path:
    """The store `rmx` opens from directory `cwd` when no root is named (`REFMATRIX_ROOT`
    unset, no `--root`): `_store_walk`'s answer, else the user-level GLOBAL store
    (`user_home()`), never an auto-created `cwd/.refmatrix`.

    `cli._root` calls it with the process's cwd. In the instruction dispatcher only
    `where: user-store` calls it (`instructions._opens_user_store`, with a call's target;
    bug-389, bsd-0890 r1 S2 and the lead's ruling, 2026-11-29: from a clone, which has no
    store, a subagent's `rmx sync` writes the global store). `where: store` still judges with
    `instructions.store_tree`, which skips the home store and knows no projects-slug mapping,
    so it can disagree with this resolver: a write from a `~/.claude/projects/<slug>/` cwd
    reaches the slug's project store here but is no store there (bug-395, open)."""
    return _store_walk(cwd) or user_home()


# bug-584, ruling L516 (the user on Q240, 2026-12-06): the line a store-less memory write is
# refused with. The leak audit (L1) found 211 of the global store's 232 memory rows came from
# other projects' memory dirs, each written by a memory write run where `resolve_root` found no
# project store and fell back to the global store; recall's `--scope both` then served them to
# every project.
STORELESS_MEMORY_WRITE = "no store here: run rmx init, or pass --global"
# A2 (the lead, 2026-12-06): the refusal never advises a flag the caller lacks. A command with no
# `--global`, `rmx verb run` and the MCP server name the route they do have: the home dir, from
# which a write acts on the global store (L519 (2)).
STORELESS_WRITE_FROM_HOME = ("no store here: run rmx init, or run it from your home dir to act "
                             "on the global store")


class StorelessMemoryWrite(Exception):
    """A memory write that would reach the global store only because its directory has no
    project store (bug-584). Its message starts with `STORELESS_MEMORY_WRITE` when the caller
    has a `--global` flag, else with `STORELESS_WRITE_FROM_HOME` (A2)."""


def home_projects_dir() -> Path:
    """`~/.claude/projects/<slug of the home dir>`: the Claude project dir of the directory
    that holds the global store (`user_home().parent`, `~` outside tests). Its `memory/` is the
    one memory dir whose files the global store takes without `--global` (L516)."""
    return Path.home() / ".claude" / "projects" / projects_slug(user_home().parent)


def _home_owned(p: Path) -> bool:
    """`p` is the home dir itself or inside the home dir's Claude project dir."""
    p = Path(p).resolve()
    if p == user_home().parent.resolve():
        return True
    home_proj = home_projects_dir().resolve()
    return p == home_proj or home_proj in p.parents


def refuse_storeless_memory_write(cwd: Path, sources: "Iterable[Path]" = (), *,
                                  global_flag: bool = False) -> None:
    """THE check of a memory write that names no store (bug-584, L516). Raises
    `StorelessMemoryWrite` when the write would fall back to the global store from a directory
    with no project store; returns when the write has a store of its own.

    It has one when `$REFMATRIX_ROOT` names one, or `_store_walk(cwd)` finds a project store
    (not the global one; the walk maps a `~/.claude/projects/<slug>/` cwd to its project). With
    neither, only the home dir's own writes may land in the global store: `cwd` is the home
    dir or inside its Claude project dir, and every file source (`sources`: the memory dirs an
    ingest or a save-state writes from) is inside that project dir too. An explicit `--global`
    never reaches here (the CLI's `_memory_write_root` returns the global store first). Reads
    never call it: a store-less read still answers from the global store.

    `global_flag`: the caller is a command with a `--global` flag, so the refusal may advise it
    (L516's line); otherwise the line names the home dir (A2: a refusal never advises a flag
    the command lacks)."""
    if env_root() is not None:
        return
    cwd = Path(cwd)
    walked = _store_walk(cwd)
    if walked is not None and not is_global_root(walked):
        return
    srcs = [Path(s) for s in sources]
    if _home_owned(cwd) and all(_home_owned(s) for s in srcs):
        return
    foreign = [str(s) for s in srcs if not _home_owned(s)]
    why = (f"{cwd} has no project store at or above it"
           + (f", and {', '.join(foreign)} is not the home dir's memory dir" if foreign
              else ""))
    memdir = home_projects_dir() / "memory"
    if global_flag:
        raise StorelessMemoryWrite(
            f"{STORELESS_MEMORY_WRITE}\n  ({why}; the global store takes memory only from "
            f"--global or {memdir})")
    raise StorelessMemoryWrite(
        f"{STORELESS_WRITE_FROM_HOME}\n  ({why}; the global store takes a write only from the "
        f"home dir {user_home().parent} or {memdir})")


def env_root() -> "Path | None":
    """`$REFMATRIX_ROOT` when set and non-empty, else None: the one reading of the override,
    which wins over every walk (it needs no cwd, so a vanished cwd does not stop it)."""
    env = os.environ.get("REFMATRIX_ROOT")
    return Path(env) if env else None


def store_for_cwd(cwd: Path) -> "Path | None":
    """The project store a session in `cwd` belongs to, or None (task 24.3 R3, d10):
    `$REFMATRIX_ROOT` first, then `_store_walk` -- the walk `resolve_root` falls back from. No
    store is None, never the global store: the CLI's fall-back to it is `resolve_root`'s, and a
    session under `~` with no project store must not discover `~/.refmatrix` as its project.
    24.5's hub-down walk in the mod is parity-tested against a table this function generates
    (`python -m refmatrix.modgen --discovery-cases`, 24.4)."""
    return env_root() or _store_walk(Path(cwd))


def root_for_project(project: str) -> "Path | None":
    """Map a project NAME (e.g. 'cliquedb') to its `.refmatrix` root among the discovered
    stores, or None. Matches on the store's default partition name (its parent dir basename), so
    'cliquedb' resolves wherever the caller runs. THE one implementation: `mcp` and
    `rmx_discover` both call it (moved here from `mcp._resolve_project_root`, task 24.3 R2).

    No per-root `except Exception: continue` (task 25.1 R10 #r10-no-skip): `store_name` absorbs
    its own failures, so that clause could only hide a defect on a memory path."""
    for root in discover_roots():
        if store_name(root) == project:
            return root
    return None


def rmx_bin_for(root: Path, identity: "dict | None") -> "str | None":
    """The rmx binary that runs `root`'s daemon, for a mod that must start one (d12): the
    identity record's `rmx_bin` when the store has one, else the first argument of the store's
    launchd plist (the registration the hub supervises it by), else None. Never a guess: a
    store with no plist is None; a plist that exists and cannot be read raises (`OSError`,
    `plistlib.InvalidFileException`) for the caller to name."""
    if identity and identity.get("rmx_bin"):
        return str(identity["rmx_bin"])
    try:
        data = plistlib.loads(launchctl.plist_path(root).read_bytes())
    except FileNotFoundError:
        return None
    args = data.get("ProgramArguments") or []
    return str(args[0]) if args else None


def _cwd_root() -> Path | None:
    """`REFMATRIX_ROOT`, else the nearest `.refmatrix/` walking up from the cwd.

    A vanished cwd raises `workdir.WorkingDirectoryGone` (bug-212 r1, ch-bsd s-1, lead
    decision a5, 2026-11-13) -- it is NOT dropped from `discover_roots`' candidates. Dropping
    it would answer "which stores exist" without the one the caller is standing in, silently;
    raising is what `Path.cwd()` did here before, now with a message that names the directory
    (the CLI prints it as one `Error:` line)."""
    env = os.environ.get("REFMATRIX_ROOT")
    if env:
        return Path(env)
    cur = current_dir()
    for d in (cur, *cur.parents):
        cand = d / ".refmatrix"
        if cand.is_dir():
            return cand
    return None


def discover_roots(*, include_caller: bool = True) -> list[Path]:
    """Union of launchd-supervised roots, the registry cache, and the cwd.
    Returns existing `.refmatrix` dirs, deduped + sorted. Self-heals the
    registry: any cached root that no longer exists on disk (e.g. a temp dir
    from a test run) is pruned so the watchdog never thrashes trying to spawn a
    daemon for a path that's gone.

    `include_caller=False` leaves out the caller's own root (`$REFMATRIX_ROOT`, the cwd's
    `.refmatrix`): task 26.5 AC-1 resolves a memory dir's store from the supervised roots, the
    registry and the global store only, so the answer never depends on where the caller
    stands (ADR-0005 #amend-2026-11-27, P3)."""
    seen: dict[str, Path] = {}
    reg = load_registry()
    reg_alive = [r for r in reg if Path(r).is_dir()]
    if len(reg_alive) != len(reg):
        save_registry(reg_alive)  # drop dead entries
    candidates = list(_roots_from_launchd())
    candidates += [Path(r) for r in reg_alive]
    cwd = _cwd_root() if include_caller else None
    if cwd is not None:
        candidates.append(cwd)
    # always include the global store (the home dir doubles as it)
    candidates.append(user_home())
    for c in candidates:
        try:
            rc = c.resolve()
        except OSError:
            rc = c
        if rc.is_dir():
            seen[str(rc)] = rc
    return [seen[k] for k in sorted(seen)]


# ---- per-store status -----------------------------------------------------


def _rss_mb(pid: int) -> float | None:
    """Resident set size of a pid in MB via `ps` (no psutil dependency)."""
    try:
        r = subprocess.run(
            ["ps", "-o", "rss=", "-p", str(pid)],
            capture_output=True, text=True, timeout=2,
        )
        kb = r.stdout.strip()
        return round(int(kb) / 1024, 1) if kb else None
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


def _read_pid(root: Path) -> int | None:
    p = root / "rmxd.pid"
    if not p.exists():
        return None
    try:
        return int(p.read_text().strip())
    except (ValueError, OSError):
        return None


def pid_is_rmx(pid: int) -> bool:
    """Is `pid` a live process whose command line names rmx / refmatrix?
    The supervised daemon runs as `.../bin/rmx daemon start --no-detach`, a
    spawned one as `python -m refmatrix.cli ... daemon start`. Used to tell a
    booting daemon (pid file written, socket not bound yet) from a stale pid
    file whose number a foreign process has since reused. A `ps` failure
    counts as rmx: refusing a write is the safe direction."""
    try:
        os.kill(pid, 0)              # signal 0 = liveness probe, no delivery
    except ProcessLookupError:
        return False
    except PermissionError:
        pass                         # exists, not ours to signal: `ps` decides (bsd-plan5-r3 #m-1)
    except OSError:
        return False
    try:
        import subprocess
        r = subprocess.run(["ps", "-o", "command=", "-p", str(pid)],
                           capture_output=True, text=True, timeout=2.0)
    except Exception:  # noqa: BLE001 — ps missing/hung: assume it is ours
        return True
    if r.returncode != 0:
        return False                 # ps found no such process
    cmd = r.stdout
    return "rmx" in cmd or "refmatrix" in cmd


def daemon_status(root: Path, *, timeout: float = 0.5, retries: int = 2) -> dict:
    """Liveness for one store's daemon. `timeout`/`retries` are the ping
    budget: a hook path passes `retries=0` so classifying a busy daemon
    costs ONE probe (bsd-plan2-r3 #s-3: three full-cost pings before the
    budgeted wait made a 1 s budget cost 7.4 s).

    `busy` distinguishes the two states a failed ping conflates: the process
    is gone (dead, needs a restart) versus the process is alive and not
    answering yet. Reporting the second as dead is how a healthy daemon gets
    needlessly killed — cliquet read `stale pid (socket unreachable)` while a
    direct RPC answered in 0.1s.

    A live rmx pid is busy WITH OR WITHOUT its socket (bsd-plan5-r2 #b-1-r2):
    `serve_forever` writes the pid file, opens the Store, runs the queued
    repair, snapshots, warms the mirror and only then binds the socket — for
    that whole boot window it holds the DuckDB writer lock. Classifying the
    window as absent sent the in-process writer onto the live slot on every
    relaunch (the `Conflicting lock is held` boots in daemon.stderr.log). A
    pid file whose process is gone, or whose number a foreign process has
    reused (`pid_is_rmx`), is absent. `socket` says whether the socket file
    exists (False during boot)."""
    from refmatrix import daemon as daemon_mod
    up = False
    try:
        up = bool(daemon_mod.ping(root, timeout=timeout, retries=retries))
    except Exception:
        up = False
    pid = _read_pid(root)
    sock = daemon_mod.socket_path(root).exists()
    busy = False
    if not up and pid:
        busy = pid_is_rmx(pid)
    return {
        "up": up,
        "pid": pid,
        "busy": busy,
        "socket": sock,
        "rss_mb": _rss_mb(pid) if (up and pid) else None,
    }


def _dir_bytes(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for fn in filenames:
            try:
                total += (Path(dirpath) / fn).stat().st_size
            except OSError:
                pass
    return total


def footprint(root: Path) -> dict:
    """Disk footprint of a store, broken out by tier. Bytes."""
    root = Path(root)
    catalog = sum(
        _dir_bytes(p) for p in root.glob("catalog*.duckdb")
    )
    vectors = _dir_bytes(root / "vectors")
    logs = sum(_dir_bytes(p) for p in root.glob("*.log"))
    total = _dir_bytes(root)
    return {
        "catalog_bytes": catalog,
        "vectors_bytes": vectors,
        "logs_bytes": logs,
        "total_bytes": total,
    }


def partition_marker(start: "Path | None" = None) -> "str | None":
    """The `.refmatrix/partition` marker found walking up from `start` (default: cwd) — a
    one-line partition name that binds a tree to a named partition in a shared store.
    None when no marker is found; an unreadable or empty marker is skipped.

    A vanished cwd raises `workdir.WorkingDirectoryGone` (bug-212 r1, ch-bsd s-1, 2026-11-11):
    with `REFMATRIX_ROOT` set -- the remedy the first fix's error text gave -- this was the raw
    `FileNotFoundError` traceback. It never falls back to the store's own name instead (lead
    decision a4, 2026-11-13): a marker it cannot look for may exist, and picking a partition
    silently would write into the wrong one."""
    cur = Path(start or current_dir()).resolve()
    for p in [cur, *cur.parents]:
        marker = p / ".refmatrix" / "partition"
        if not marker.is_file():
            continue
        try:
            lines = marker.read_text(encoding="utf-8").strip().splitlines()
        except OSError:
            continue
        name = lines[0].strip() if lines else ""
        if name:
            return name
    return None


def resolve_partition(root: Path, *, override: "str | None" = None,
                      cwd: "Path | None" = None) -> str:
    """THE project-partition resolver (task 3.7 remedy r1 R-B2): `override` (the CLI's
    `-p`) → `$RMX_PARTITION` → the `.refmatrix/partition` marker walked up from `cwd` →
    the store's own name. `cli._resolve_partition` and `verbs.project_partition` both
    call it; they used to disagree on the marker, so `rmx_focus` composite and the CLI
    read different partitions of one store."""
    if override:
        return override
    env = os.environ.get("RMX_PARTITION")
    if env:
        return env
    return partition_marker(cwd) or store_name(root)


def store_name(root: Path) -> str:
    if is_global_root(root):
        return "global"  # the home dir (~/.refmatrix) is the global store
    from refmatrix.store import default_partition_name
    try:
        return default_partition_name(root)
    except Exception:
        r = Path(root).resolve()
        return r.parent.name if r.name == ".refmatrix" else r.name


def launchd_state(root: Path) -> dict:
    try:
        return {
            "installed": launchctl.is_installed(root),
            "loaded": launchctl.is_loaded(root),
            "label": launchctl.label_for_root(root),
        }
    except Exception:
        return {"installed": False, "loaded": False, "label": None}


def project_status(root: Path, *, with_footprint: bool = True) -> dict:
    """Full status card for one store: identity, daemon, supervision, disk."""
    root = Path(root)
    status: dict[str, Any] = {
        "root": str(root),
        "name": store_name(root),
        "daemon": daemon_status(root),
        "launchd": launchd_state(root),
    }
    if with_footprint:
        status["footprint"] = footprint(root)
    return status


def all_projects(*, with_footprint: bool = True) -> list[dict]:
    return [
        project_status(r, with_footprint=with_footprint)
        for r in discover_roots()
    ]
