"""`rmx memory organise`, the engine half (task 26.5, ADR-0005 #consequences): the file work of
the one mover of a memory dir's files into ADR-0005's type folders.

WHY A MODULE OF ITS OWN (task 26.5 `#d1-surface`, ADR 0006 L1/L2): the verb
(`verbs.memory_organise`) resolves the store, makes every daemon call and sequences the
steps; this module does the file work -- the plan, the staged index verdict, the backup and
its manifest, the moves, the record, the marker, the rollback and the lock -- and imports
neither `refmatrix.cli` (L1) nor `refmatrix.verbs` (L2's ratchet has no entry for it). It
never opens a store.

WHY IT IS SAFE ON THE USER'S OWN DIR (AC-8, L548): from the 0.94.0 deploy any session can run
it on its own memory dir, four releases before 26.8 runs it on refmatrix's. So nothing moves
before a full backup (every file, dotfiles included, counted against a full `os.walk`), a
second run is refused by a lock outside the memdir, nothing is ever overwritten (a target
that exists is a conflict, a target that appears is skipped), a git-tracked dir is staged and
never committed, and the CLI prints the rollback command on stderr the moment the archive
exists, so every failure after the backup, an interrupt included, has named it (265-S2). The
archive, its record and every aside live under `~/.refmatrix/backups/memory-organise/`,
where the bridge never reads (S3), and nothing here deletes an archive.
"""
from __future__ import annotations

import contextlib
import contextvars
import fcntl
import hashlib
import io
import json
import os
import shlex
import shutil
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path

from refmatrix import memory_index, memory_layout
from refmatrix.memory_layout import (FOLDERS, MARKER_NAME, NOT_A_MEMORY, SAVESTATE_FOLDER,
                                     SAVESTATE_PREFIX)

# Bounds (task 26.5 `#bounds`): each git call. On expiry the run fails closed before the next
# move (exit 1), naming the call.
GIT_TIMEOUT_S = 30.0

FIX_PATH = ("pass the `~/.claude/projects/<slug>/memory` path, not its symlink target or a "
            "relative path")

# The archive member that carries the manifest (AC-8). A dotfile name, so a restored archive
# could never be walked as a memory.
MANIFEST_NAME = ".memory-organise-manifest.json"

# A file with no `metadata.type` is placed by its name's prefix (bug-544's shape, AC-2 row 6).
PREFIX_TYPES = {"feedback_": "feedback", "project_": "project", "reference_": "reference",
                "user_": "user", "guardrail_": "guardrail", "impression_": "impression"}

# The non-memory files whose rollback follows the record (AC-5 `#impl-notes-r5`).
INDEX_FILES = ("MEMORY.md", memory_index.HOOKS_SIDECAR, memory_index.SCORES_SIDECAR)

# Every line of 26.5 that names an `rmx` command for its reader to run (PATTERN
# hint-route-not-followed `#class-fix`): the verb and the CLI print them only through this
# table, and `tests/test_memory_organise.py::test_every_organise_hint_works` plants each class
# and follows its route as printed. `dir` is shell-quoted (`#d1-printed`).
ORGANISE_LINES = {
    # AC-1 `#fresh-candidates`: only the caller's own root matches the memdir's slug. Launchd
    # supervision is what makes it a candidate: `rmx daemon start` registers nothing (L-ruling
    # on green-265's L562 question, 2026-12-08)
    "caller-store": ("the memory dir {memdir} matches only the caller's store {caller}, which "
                     "is neither supervised nor registered; run `rmx daemon launchctl install` "
                     "in {dir} (launchd then supervises it and runs its rmx daemon start), "
                     "then run this again. Nothing was changed"),
    # AC-1 `#d2-daemon`: the apply or the rollback will bridge, and the store's daemon is down
    "daemon-down": ("{error}: the {run} bridges into that store and never writes it "
                    "in-process; run `rmx daemon start` in {dir}, then run this again. "
                    "Nothing was changed"),
    # AC-4 step 7: the bridge deferred behind another ingest job
    "deferred-check": "  `rmx memory organise {memdir} --check` stays red until a bridge has run",
}

# Where a run's progress lines go the moment each step happens (265-S2): the CLI points it at
# stderr around the verb, so a run interrupted after its backup (a Ctrl-C, a killed agent)
# has already named the archive and its rollback. MCP and the mod set none and read the
# result instead.
_PROGRESS: "contextvars.ContextVar" = contextvars.ContextVar("organise_progress",
                                                             default=None)


@contextlib.contextmanager
def progress_to(sink):
    """Send `announce`'s lines to `sink(line)` for the calls inside the block."""
    token = _PROGRESS.set(sink)
    try:
        yield
    finally:
        _PROGRESS.reset(token)


def announce(*lines: str) -> None:
    """Each line to the progress sink now, when one is set (`progress_to`)."""
    sink = _PROGRESS.get()
    if sink is not None:
        for line in lines:
            sink(line)


class OrganiseRefused(Exception):
    """Refused before any change (exit 2). `kind` is `args` when the call itself is wrong (the
    path, the store, the archive, the action: `VerbArgsError` on MCP) and `fix` when the state
    needs a fix first (the daemon, the lock, the marker: `VerbError` naming the fix)."""

    def __init__(self, message: str, *, kind: str = "fix"):
        super().__init__(message)
        self.kind = kind


class OrganiseFailed(Exception):
    """A failure that ends the run with exit 1: a staging, backup, git, move, record, marker
    or index step that did not complete. Whatever ran before it is reported with it."""


# ---- paths and the clock ---------------------------------------------------------------------

def backups_dir() -> Path:
    """`~/.refmatrix/backups/memory-organise/` (RMX_HOME honoured): outside every memdir."""
    from refmatrix.taxonomy import user_home
    return user_home() / "backups" / "memory-organise"


def ensure_backups_dir() -> Path:
    d = backups_dir()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def _local_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(p: Path) -> "str | None":
    """sha256 of a file's bytes (through a symlink: the bytes the bridge reads), or None when it
    is absent."""
    try:
        return _sha(p.read_bytes())
    except FileNotFoundError:
        return None


def quote(p) -> str:
    return shlex.quote(str(p))


def rollback_command(memdir, archive) -> str:
    """The printed rollback line's command (`#d1-printed`): paths shell-quoted, so it runs as
    printed."""
    return f"rmx memory organise {quote(memdir)} --rollback {quote(archive)}"


# ---- AC-1: the memdir path -------------------------------------------------------------------

def check_memdir_path(memory_dir: str) -> Path:
    """The memdir AS GIVEN, refused (exit 2, `args`) unless it is absolute and is
    `~/.claude/projects/<slug>/memory`. Never `.resolve()`d before the check: a symlinked
    memdir (viascope's) resolves out of `projects/` and would match no slug (r2 m2, r3 m10). A
    subdir is refused too: organising `feedback/` as if it were the memdir would move files
    inside it."""
    raw = str(memory_dir)
    if not os.path.isabs(raw):
        raise OrganiseRefused(f"{raw}: not an absolute path; {FIX_PATH}", kind="args")
    given = Path(os.path.normpath(raw))
    projects = Path(os.path.normpath(Path.home() / ".claude" / "projects"))
    if given.name != "memory" or given.parent.parent != projects:
        raise OrganiseRefused(f"{raw}: not a memory dir of {projects}; {FIX_PATH}",
                              kind="args")
    if not given.is_dir():
        raise OrganiseRefused(f"{raw}: no such directory; {FIX_PATH}", kind="args")
    return given


def slug_of(given: Path) -> str:
    return given.parent.name


# ---- the marker (AC-8: checked first) ---------------------------------------------------------

def read_marker(resolved: Path) -> "tuple[dict | None, bytes | None]":
    """`(keys, bytes)` of the memdir's `.memory-layout`, `(None, None)` when absent. An
    unreadable marker, or one naming another layout, is refused (exit 2) naming the file, and
    is never overwritten (ADR-0005 #marker-encoding)."""
    marker = resolved / MARKER_NAME
    if not (marker.exists() or marker.is_symlink()):
        return None, None
    try:
        memory_layout.is_organised(resolved)
        raw = marker.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (memory_layout.MemoryLayoutError, OSError, ValueError) as exc:
        raise OrganiseRefused(f"{marker}: {exc}; nothing was changed (fix or move the "
                              f"{MARKER_NAME} marker aside)") from exc
    return dict(data), raw


# ---- AC-2: the plan --------------------------------------------------------------------------

def _facts(memdir: Path, p: Path) -> dict:
    """What placement needs of one walked file: its id (frontmatter `id`, else its stem: the
    bridge's memory-id rule), its `metadata.type` (the bridge's own reader), whether it is GMD,
    and why it cannot be read or parsed."""
    from refmatrix.ingest_gmd import (_parse_frontmatter, frontmatter_doc_id,
                                      frontmatter_type_refusal)
    rel = str(p.relative_to(memdir))
    out = {"rel": rel, "path": p, "id": p.stem, "mtype": None, "gmd": False, "why": None}
    try:
        text = p.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        out["why"] = f"unreadable ({type(exc).__name__}: {exc})"
        return out
    lines = text.splitlines()
    try:
        fm, _start = _parse_frontmatter(lines)
    except Exception as exc:  # noqa: BLE001 — named as the file's reason, never dropped
        out["why"] = f"frontmatter does not parse ({type(exc).__name__}: {exc})"
        return out
    if "gmd" not in (fm or {}):
        out["why"] = "no GMD frontmatter"
        return out
    refusal = frontmatter_type_refusal(fm)
    if refusal:
        out["why"] = f"the GMD parse refuses its frontmatter ({refusal})"
        return out
    out["gmd"] = True
    out["id"] = frontmatter_doc_id(fm) or p.stem
    _ti, _mi, value, _err = memory_layout._type_line(text.splitlines(keepends=True))
    out["mtype"] = value or None
    return out


def authority_mtype(memdir: Path, f: dict) -> "str | None":
    """The type the bridge stores for a walked file (ADR-0005 #authority): a save-state path is
    `session/recall-state`; any other GMD file its `metadata.type`, else the bridge default
    (`curated`). None for a file the bridge does not store."""
    if not f.get("gmd"):
        return None
    if memory_layout.is_savestate_path(memdir, f["path"]):
        return memory_layout.SAVESTATE_MTYPE
    return f.get("mtype") or "curated"


def plan(resolved: Path, *, only: "str | None" = None) -> dict:
    """AC-2's placement of every file the one walk yields (`iter_memory_files`; its skips are
    named in `skipped`): the first row of `#d3-placement` that matches decides. Writes
    nothing. `only` narrows the moves to those into one table folder.

    Returns the plan the result carries (`moves`, `by_prefix`, `type_mismatch`,
    `misfiled_savestates`, `conflicts`, `unplaceable`, `duplicate_ids`, `skipped`), paths
    relative to the memdir, plus `facts` (per walked file, for the verb's store reads; not
    rendered)."""
    skipped: list = []
    files = list(memory_layout.iter_memory_files(resolved, skipped=skipped))
    facts = [_facts(resolved, p) for p in files]
    claims: dict = {}
    for f in facts:
        if f["gmd"]:
            claims.setdefault(f["id"], []).append(f["rel"])
    dups = {i: ps for i, ps in claims.items() if len(ps) > 1}
    out: dict = {"moves": [], "by_prefix": [], "type_mismatch": [], "misfiled_savestates": [],
                 "conflicts": [], "unplaceable": [], "in_place": [],
                 "duplicate_ids": [[i, ps] for i, ps in dups.items()],
                 "skipped": [str(Path(s).relative_to(resolved)) if Path(s).is_relative_to(
                     resolved) else str(s) for s in skipped]}
    taken: set = set()
    for f in facts:
        rel = f["rel"]
        parts = Path(rel).parts
        name = parts[-1]
        top = len(parts) == 1
        folder = None if top else parts[0]
        target = None
        if f["gmd"] and f["id"] in dups:
            continue                                        # row 1: both stay, listed
        if name.startswith(SAVESTATE_PREFIX) and top:
            target = f"{SAVESTATE_FOLDER}/{name}"           # row 2
        elif name.startswith(SAVESTATE_PREFIX) and folder != SAVESTATE_FOLDER:
            out["misfiled_savestates"].append(rel)          # row 3: report-only
            continue
        elif folder == SAVESTATE_FOLDER:
            out["in_place"].append(rel)                     # row 4: the folder is authoritative
            continue
        else:
            prefix = next((pf for pf in PREFIX_TYPES if name.startswith(pf)), None)
            why = f["why"]
            if why is None and f["mtype"] is None and prefix is None:
                why = "no metadata.type and no known name prefix"
            if why is None and f["mtype"] is not None:
                try:
                    memory_layout.folder_for_type(f["mtype"])
                except memory_layout.MemoryLayoutError:
                    why = f"unknown metadata.type {f['mtype']!r}"
            if why is not None:
                out["unplaceable"].append({"path": rel, "reason": why})   # row 5
                continue
            if f["mtype"] is None:                          # row 6: placed by its prefix
                pfolder = memory_layout.folder_for_type(PREFIX_TYPES[prefix])
                out["by_prefix"].append(rel)
                if folder == pfolder:
                    out["in_place"].append(rel)
                    continue
                target = f"{pfolder}/{name}"
            else:
                tfolder = memory_layout.folder_for_type(f["mtype"])
                if folder == tfolder:
                    out["in_place"].append(rel)             # row 7
                    continue
                if folder in FOLDERS:
                    out["type_mismatch"].append(rel)        # row 8: report-only
                    continue
                target = f"{tfolder}/{name}"                # row 9
        if only is not None and Path(target).parts[0] != only:
            out["in_place"].append(rel)
            continue
        dst = resolved / target
        if dst.exists() or dst.is_symlink() or target in taken:
            out["conflicts"].append(rel)                    # row 10: never overwrite
            continue
        taken.add(target)
        out["moves"].append({"from": rel, "to": target})
    out["facts"] = facts
    return out


def unmoved_facts(p: dict) -> list:
    """The walked files the plan leaves where they are (for `mtype_repair`: R-264b)."""
    moved = {m["from"] for m in p["moves"]}
    return [f for f in p["facts"] if f["rel"] not in moved]


def public_plan(p: dict) -> dict:
    """The plan as the result carries it (no `facts`)."""
    return {k: v for k, v in p.items() if k not in ("facts", "in_place")}


# ---- the report-only facts: prose and git ----------------------------------------------------

def prose(resolved: Path) -> dict:
    """`prose_lines` / `prose_chars` the organised index would carry from `MEMORY.md` (26.1
    AC-5), counted by the index's own reader."""
    pl = memory_index._prose_lines(memory_index._index_lines(resolved))
    return {"prose_lines": len(pl), "prose_chars": len(memory_index._carried_block(pl))}


def _run_git(args: list, *, what: str) -> subprocess.CompletedProcess:
    """One git call, bounded (`GIT_TIMEOUT_S`). A call that cannot run or does not finish is
    `OrganiseFailed` naming it (fail closed on every git call)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True,
                              timeout=GIT_TIMEOUT_S, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        raise OrganiseFailed(f"git call failed ({what}: git {' '.join(args)}): "
                             f"{type(exc).__name__}: {exc}") from exc


def _git_ok(args: list, *, what: str) -> str:
    cp = _run_git(args, what=what)
    if cp.returncode != 0:
        raise OrganiseFailed(f"git call failed ({what}: git {' '.join(map(str, args))}): "
                             f"exit {cp.returncode}: {(cp.stderr or cp.stdout).strip()}")
    return cp.stdout


class Git:
    """The owning repo of the RESOLVED memdir and the memory files it tracks. `top` None: not
    in a repo, or no file of the memdir tracked (an untracked dir)."""

    def __init__(self, resolved: Path):
        self.resolved = resolved
        self.top: "Path | None" = None
        self.tracked: set = set()
        self.total = sum(len(fs) for _d, _ds, fs in os.walk(resolved))
        cp = _run_git(["-C", str(resolved), "rev-parse", "--show-toplevel"],
                      what="find the owning repo")
        if cp.returncode != 0:
            return
        top = Path(cp.stdout.strip())
        rel = self._rel_to_top(resolved, top)
        listed = _git_ok(["-C", str(top), "ls-files", "-z", "--", rel or "."],
                         what="list the tracked files")
        base = Path(rel) if rel else Path()
        tracked = {str(Path(x).relative_to(base)) for x in listed.split("\0") if x}
        if tracked:
            self.top, self.tracked = top, tracked
            self.memrel = base

    @staticmethod
    def _rel_to_top(resolved: Path, top: Path) -> str:
        try:
            return str(resolved.relative_to(top.resolve()))
        except ValueError:
            return str(resolved.relative_to(top))

    def describe(self) -> str:
        if self.top is None:
            return "untracked"
        return f"git_tracked: {self.top} {len(self.tracked)} of {self.total}"

    def in_repo(self, rel: str) -> str:
        return str(self.memrel / rel)

    def mv(self, frm: str, to: str) -> None:
        _git_ok(["-C", str(self.top), "mv", "--", self.in_repo(frm), self.in_repo(to)],
                what=f"move {frm} to {to}")
        self.tracked.discard(frm)
        self.tracked.add(to)

    def stage(self, rels: list, *, what: str) -> None:
        """`git add -A` of the paths that are on disk or in the index (a deletion stages too);
        an old path `git mv` already took out of both is not a pathspec git would match."""
        keep = sorted({r for r in rels if (self.resolved / r).exists()
                       or (self.resolved / r).is_symlink() or r in self.tracked})
        if keep:
            _git_ok(["-C", str(self.top), "add", "-A", "--", *[self.in_repo(r) for r in keep]],
                    what=what)

    def unstage(self, rels: list, *, what: str) -> None:
        """`git rm --cached` (the files stay on disk): the paths the apply added to the index
        leave it again, so the rollback restores the index the apply found (265-S1)."""
        if rels:
            _git_ok(["-C", str(self.top), "rm", "--cached", "-f", "-q", "--ignore-unmatch",
                     "--", *[self.in_repo(r) for r in rels]], what=what)
            self.tracked.difference_update(rels)

    def known(self) -> set:
        """The memdir-relative paths git knows: in the index now or in HEAD (a commit's
        pathspec must match one of them; an untracked path is never named)."""
        known = set(self.tracked)
        if _run_git(["-C", str(self.top), "rev-parse", "-q", "--verify", "HEAD"],
                    what="read HEAD").returncode != 0:
            return known                            # an unborn branch: the index only
        memrel = str(self.memrel)
        out = _git_ok(["-C", str(self.top), "ls-tree", "-r", "-z", "--name-only", "HEAD",
                       "--", memrel], what="list HEAD's files")
        for x in out.split("\0"):
            if not x:
                continue
            known.add(x if memrel == "." else str(Path(x).relative_to(memrel)))
        return known

    def summary(self, staged_rels: list, message: str) -> dict:
        """The staged paths, the dirty entries outside them (those under the memdir named), and
        the exact commit command (`--` paths, never `-a`; r2 m5)."""
        out = _git_ok(["-C", str(self.top), "status", "--porcelain=v1", "-z",
                       "--untracked-files=all"], what="read the work tree's state")
        items = out.split("\0")
        staged = {self.in_repo(r) for r in staged_rels}
        dirty, under = 0, []
        i = 0
        memrel = str(self.memrel)
        while i < len(items):
            ent = items[i]
            i += 1
            if not ent:
                continue
            xy, path = ent[:2], ent[3:]
            paths = [path]
            if xy[0] in "RC" and i < len(items):
                paths.append(items[i])
                i += 1
            if any(p in staged for p in paths):
                continue
            dirty += 1
            if any(p == memrel or p.startswith(memrel + "/") for p in paths):
                under.append(path)
        # No paths, no command: `git commit -m ... --` with an empty pathspec would commit the
        # whole index, the user's other staged work included.
        cmd = (f"git -C {quote(self.top)} commit -m {quote(message)} -- "
               + " ".join(quote(p) for p in sorted(staged))) if staged else None
        return {"paths": sorted(staged), "dirty_outside": dirty,
                "dirty_under_memdir": under, "commit_command": cmd}


# ---- AC-3: the staged verdict ----------------------------------------------------------------

def _refusal_key(said: str) -> str:
    """The `memory_index.REFUSALS` key a refused write said (its text's fixed head), read from
    the table itself: no refusal check is copied here (L301)."""
    for key, r in memory_index.REFUSALS.items():
        head = r.text.split("{", 1)[0]
        if f"{memory_index.INDEX_NAME}: {head}" in said:
            return key
    return "unknown"


def merged_marker(existing: "dict | None", archive) -> dict:
    """ADR-0005 #amend-2026-12-07: `{"layout": 1, "organised": <ISO with offset>, "backup":
    <archive>}` merged over an existing marker's keys, which are kept."""
    data = dict(existing or {})
    data.update({"layout": memory_layout.LAYOUT_VERSION, "organised": _local_iso(),
                 "backup": str(archive)})
    return data


def stage(resolved: Path, p: dict, slug: str, *, marker: "dict | None",
          keep_rendered: bool, on_copy=None) -> dict:
    """AC-3: the index verdict of the dir AFTER the planned moves, from `memory_index.write`
    itself, on a copy under the backups dir; the memdir is never written. `on_copy(copy)` runs
    on the staged copy before it is removed (the verb's refresh projection, AC-2). Returns
    `{"verdict": ok | refuse(<key>) | not staged, "rendered": <path or None>, "said",
    "projection"}`. A copy that cannot be made is `OrganiseFailed` (exit 1, nothing moved)."""
    if not p["moves"]:
        return {"verdict": "not staged", "rendered": None, "said": "",
                "projection": on_copy(None) if on_copy else None}
    try:
        bdir = ensure_backups_dir()
        stamp = _utc_stamp()
        copy = bdir / f"preview-{slug}-{stamp}"
        shutil.copytree(resolved, copy, symlinks=True)
    except (OSError, shutil.Error) as exc:
        raise OrganiseFailed(f"the staged copy for the index verdict could not be made under "
                             f"{backups_dir()} ({type(exc).__name__}: {exc}); nothing was "
                             f"moved") from exc
    try:
        for m in p["moves"]:
            dst = copy / m["to"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(copy / m["from"], dst)
        memory_layout.normalise_savestate_types(copy, apply=True)
        memory_index._atomic_write_text(copy, MARKER_NAME, json.dumps(
            merged_marker(marker, "<staged>"), indent=None) + "\n")
        buf = io.StringIO()
        try:
            written = memory_index.write(copy, out=buf)
        except Exception as exc:  # noqa: BLE001 — a render that raises refuses, named
            written = 0
            buf.write(f"{memory_index.INDEX_NAME}: {type(exc).__name__}: {exc}\n")
        said = buf.getvalue()
        rendered = None
        if written:
            verdict = "ok"
            if keep_rendered:
                rendered = bdir / f"preview-{slug}-{stamp}.md"
                shutil.copyfile(copy / memory_index.INDEX_NAME, rendered)
        else:
            verdict = f"refuse({_refusal_key(said)})"
        projection = on_copy(copy) if on_copy else None
    except OSError as exc:
        raise OrganiseFailed(f"staging the planned moves in {copy} failed "
                             f"({type(exc).__name__}: {exc}); nothing was moved") from exc
    finally:
        _remove_copy(copy)
    return {"verdict": verdict, "rendered": str(rendered) if rendered else None, "said": said,
            "projection": projection}


def _remove_copy(copy: Path) -> None:
    """The staged copy goes once its verdict is read; one that cannot be removed is said."""
    try:
        shutil.rmtree(copy)
    except OSError as exc:
        raise OrganiseFailed(f"the staged copy {copy} could not be removed "
                             f"({type(exc).__name__}: {exc})") from exc


# ---- AC-8: the lock --------------------------------------------------------------------------

class Lock:
    """The exclusive non-blocking `flock` on `backups/<slug>.lock` (outside the memdir), the
    holder's pid written in it. A second run is refused (exit 2) naming that pid; a dead
    holder's lock is released by the kernel. Preview and check take none."""

    def __init__(self, slug: str):
        self.path = backups_dir() / f"{slug}.lock"
        self.fd: "int | None" = None

    def __enter__(self) -> "Lock":
        try:
            ensure_backups_dir()
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        except OSError as exc:
            raise OrganiseFailed(f"the lock {self.path} could not be opened "
                                 f"({type(exc).__name__}: {exc}); nothing was changed") from exc
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                pid = os.read(fd, 64).decode("ascii", "replace").strip() or "unknown"
            finally:
                os.close(fd)
            raise OrganiseRefused(f"another memory organise run holds {self.path} (pid "
                                  f"{pid}); nothing was changed -- wait for it to finish")
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode("ascii"))
        self.fd = fd
        return self

    def __exit__(self, *exc) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


# ---- AC-8: the backup ------------------------------------------------------------------------

def _walk_all(resolved: Path) -> "tuple[list, list]":
    """Every file (symlinks included, never followed) and every directory under the memdir,
    dotfiles and dot-dirs included: what the backup holds and its count is checked against."""
    files, dirs = [], []
    for d, ds, fs in os.walk(resolved):
        base = Path(d)
        for x in ds:
            dirs.append(str((base / x).relative_to(resolved)))
        for x in fs:
            files.append(str((base / x).relative_to(resolved)))
    return sorted(files), sorted(dirs)


def backup(given: Path, resolved: Path, slug: str,
           marker_bytes: "bytes | None") -> "tuple[Path, dict]":
    """`backups/<slug>-<UTC ts>.tar.gz` (dir 0700, archive 0600): every file under the
    resolved memdir and a manifest (`memdir` as given, `resolved`, `created`, the marker's
    bytes or `absent`, each file's sha256 / mtime / mode / link, every dir). Its member count
    must equal a full `os.walk`'s plus the manifest (M7). A backup that fails raises
    `OrganiseFailed` before anything moved; its partial file is removed. Returns the archive
    and the manifest's `files`: the sha of the bytes each move then moves is the apply's
    record of it (265-B1), never the disk read after the moves."""
    try:
        bdir = ensure_backups_dir()
        files, dirs = _walk_all(resolved)
        entries: dict = {}
        for rel in files:
            p = resolved / rel
            st = os.lstat(p)
            link = os.readlink(p) if p.is_symlink() else None
            data = link.encode() if link is not None else p.read_bytes()
            entries[rel] = {"sha256": _sha(data), "mtime_ns": st.st_mtime_ns,
                            "atime_ns": st.st_atime_ns, "mode": st.st_mode & 0o7777,
                            "link": link}
    except OSError as exc:
        raise OrganiseFailed(f"the backup of {resolved} failed reading its files "
                             f"({type(exc).__name__}: {exc}); nothing was moved") from exc
    manifest = {"memdir": str(given), "resolved": str(resolved), "created": _local_iso(),
                "marker": marker_bytes.decode("utf-8", "replace") if marker_bytes is not None
                else "absent", "files": entries, "dirs": dirs}
    stamp = _utc_stamp()
    arc = bdir / f"{slug}-{stamp}.tar.gz"
    try:
        fd = os.open(arc, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError as exc:
        raise OrganiseFailed(f"the backup archive {arc} could not be created "
                             f"({type(exc).__name__}: {exc}); nothing was moved") from exc
    try:
        with os.fdopen(fd, "wb") as fh, tarfile.open(fileobj=fh, mode="w:gz") as tar:
            for rel in files:
                tar.add(resolved / rel, arcname=rel, recursive=False)
            blob = json.dumps(manifest, indent=1, sort_keys=True).encode("utf-8")
            info = tarfile.TarInfo(MANIFEST_NAME)
            info.size, info.mode = len(blob), 0o600
            tar.addfile(info, io.BytesIO(blob))
        with tarfile.open(arc, "r:gz") as tar:
            n = len(tar.getmembers())
        if n != len(files) + 1:
            raise OrganiseFailed(f"the backup {arc} holds {n} members, not the {len(files)} "
                                 f"files of a full walk plus its manifest")
    except BaseException as exc:
        try:
            arc.unlink()
        except FileNotFoundError:
            pass
        if isinstance(exc, OrganiseFailed):
            raise
        if isinstance(exc, Exception):
            raise OrganiseFailed(f"the backup of {resolved} failed ({type(exc).__name__}: "
                                 f"{exc}); nothing was moved") from exc
        raise
    return arc, entries


def record_path(arc) -> Path:
    return Path(f"{arc}.applied.json")


def write_record(arc: Path, given: Path, resolved: Path, ids: dict, other: dict, *,
                 git_state: "dict | None" = None) -> Path:
    """`<archive>.applied.json` (AC-4 step 4): the sha256 of every file the apply moved or
    rewrote, by id at its new path, as the apply wrote it (the backup's sha for a move, the
    rewrite's own for a rewrite: 265-B1), and of the index files it left. AC-5 reads it to
    tell "unchanged since the apply" from "edited after it" (a write during the run is the
    latter). `git_state` (a tracked dir): `added`, the paths the apply's staging put in the
    index that it had not tracked, which the rollback takes out again (265-S1)."""
    rec = {"archive": str(arc), "memdir": str(given), "resolved": str(resolved),
           "written": _local_iso(), "ids": ids, "other": other}
    if git_state is not None:
        rec["git"] = git_state
    rp = record_path(arc)
    memory_index._atomic_write_text(rp.parent, rp.name,
                                    json.dumps(rec, indent=1, sort_keys=True) + "\n")
    return rp


def index_shas(resolved: Path) -> dict:
    return {name: _file_sha(resolved / name) for name in INDEX_FILES
            if (resolved / name).exists()}


# ---- AC-4: the writes ------------------------------------------------------------------------

def apply_moves(resolved: Path, p: dict, git: Git) -> dict:
    """AC-4 step 3: each planned move inside the memdir, a table folder created on first use:
    `git mv` for a tracked file (never a delete plus an untracked file), else `os.replace`
    with the mtime restored. A source that vanished or a target that appeared since the plan
    is skipped and listed. A failed git call stops the run before its move (`OrganiseFailed`
    carrying what moved so far in `.moved`)."""
    moved, vanished, appeared = [], [], []
    for m in p["moves"]:
        src, dst = resolved / m["from"], resolved / m["to"]
        if not (src.exists() or src.is_symlink()):
            vanished.append(m["from"])
            continue
        if dst.exists() or dst.is_symlink():
            appeared.append(m["to"])
            continue
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if git.top is not None and m["from"] in git.tracked:
                git.mv(m["from"], m["to"])
            else:
                st = os.lstat(src)
                os.replace(src, dst)
                os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns), follow_symlinks=False)
        except (OrganiseFailed, OSError) as exc:
            err = OrganiseFailed(f"moving {m['from']} to {m['to']} failed: {exc}")
            err.moved = moved  # type: ignore[attr-defined]
            raise err from exc
        moved.append(dict(m))
    return {"moved": moved, "vanished": vanished, "appeared": appeared}


def write_marker(resolved: Path, existing: "dict | None", arc: Path) -> dict:
    """AC-4 step 5, with the one atomic-write helper."""
    data = merged_marker(existing, arc)
    memory_index._atomic_write_text(resolved, MARKER_NAME, json.dumps(data) + "\n")
    return data


def write_index(resolved: Path) -> str:
    """AC-4 step 6: `memory_index.write`, the organised renderer. A refusal here is a bug
    (AC-3 ran the same render): `OrganiseFailed` with what it said."""
    buf = io.StringIO()
    n = memory_index.write(resolved, out=buf)
    if not n:
        raise OrganiseFailed(f"the index write after the moves refused: "
                             f"{buf.getvalue().strip()}")
    return buf.getvalue()


# ---- AC-5: rollback --------------------------------------------------------------------------

def _is_memory_rel(rel: str) -> bool:
    parts = Path(rel).parts
    return (rel.endswith(".md") and parts[-1] not in NOT_A_MEMORY
            and not any(x.startswith(".") for x in parts))


def _id_of(data: bytes, rel: str) -> str:
    from refmatrix.ingest_gmd import _parse_frontmatter, frontmatter_doc_id
    try:
        fm, _s = _parse_frontmatter(data.decode("utf-8").splitlines())
        return frontmatter_doc_id(fm) or Path(rel).stem
    except Exception:  # noqa: BLE001 — an unparseable file is named by its stem, as the walk does
        return Path(rel).stem


def read_archive(arc: str, given: Path, resolved: Path) -> dict:
    """The archive's manifest and members, refused (exit 2, `args`) when it is missing,
    unreadable or another dir's (its manifest's memdir and resolved path must equal this
    call's)."""
    path = Path(arc)
    if not path.is_file():
        raise OrganiseRefused(f"archive {arc} not found; nothing was changed", kind="args")
    try:
        with tarfile.open(path, "r:gz") as tar:
            members: dict = {}
            manifest = None
            for m in tar.getmembers():
                if m.name == MANIFEST_NAME:
                    manifest = json.loads(tar.extractfile(m).read().decode("utf-8"))
                elif m.issym():
                    members[m.name] = {"link": m.linkname, "data": None}
                elif m.isfile():
                    members[m.name] = {"link": None, "data": tar.extractfile(m).read()}
    except (OSError, tarfile.TarError, ValueError) as exc:
        raise OrganiseRefused(f"archive {arc} cannot be read ({type(exc).__name__}: {exc}); "
                              f"nothing was changed", kind="args") from exc
    if not isinstance(manifest, dict):
        raise OrganiseRefused(f"archive {arc} has no manifest; nothing was changed",
                              kind="args")
    if manifest.get("memdir") != str(given) or manifest.get("resolved") != str(resolved):
        raise OrganiseRefused(
            f"archive {arc} is not this dir's (it backs up {manifest.get('memdir')}, resolved "
            f"{manifest.get('resolved')}); nothing was changed", kind="args")
    return {"manifest": manifest, "members": members}


def _write_bytes(dst: Path, data: bytes, mode: int) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.organise-tmp")
    tmp.write_bytes(data)
    os.chmod(tmp, mode or 0o644)
    os.replace(tmp, dst)


def _restore(resolved: Path, rel: str, member: dict, info: dict) -> None:
    """The archive's bytes (or link) back at `rel`, mtime kept."""
    dst = resolved / rel
    if member.get("link") is not None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.organise-tmp")
        if tmp.is_symlink() or tmp.exists():
            tmp.unlink()
        os.symlink(member["link"], tmp)
        os.replace(tmp, dst)
    else:
        _write_bytes(dst, member["data"], int(info.get("mode") or 0o644))
    os.utime(dst, ns=(int(info.get("atime_ns") or info["mtime_ns"]), int(info["mtime_ns"])),
             follow_symlinks=False)


def restore_mtimes(resolved: Path, manifest: dict) -> list:
    """Every file of the archive whose bytes equal the archive's now gets the archive's mtime
    back (AC-5 "the rest back with mtimes", 265-M7). The rollback's LAST step, after its own
    bridge: an index write (the apply's, or the bridge's regeneration of an organised dir)
    rewrites a sidecar with equal bytes and a new mtime. Returns the paths it set."""
    done = []
    for rel, info in sorted((manifest.get("files") or {}).items()):
        want = info.get("mtime_ns")
        dst = resolved / rel
        try:
            st = os.lstat(dst)
        except FileNotFoundError:
            continue
        if want is None or st.st_mtime_ns == int(want):
            continue
        data = os.readlink(dst).encode() if dst.is_symlink() else dst.read_bytes()
        if _sha(data) != info.get("sha256"):
            continue
        os.utime(dst, ns=(int(info.get("atime_ns") or want), int(want)), follow_symlinks=False)
        done.append(rel)
    return done


def _aside(aside_dir: Path, rel: str, data: "bytes | None", link: "str | None") -> Path:
    dst = aside_dir / rel
    dst.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if link is not None:
        os.symlink(link, dst)
    else:
        dst.write_bytes(data or b"")
    return dst


def _move(resolved: Path, frm: str, to: str, git: Git, touched: list) -> None:
    src, dst = resolved / frm, resolved / to
    dst.parent.mkdir(parents=True, exist_ok=True)
    if git.top is not None and frm in git.tracked:
        git.mv(frm, to)
    else:
        st = os.lstat(src)
        os.replace(src, dst)
        os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns), follow_symlinks=False)
    touched += [frm, to]


def rollback(given: Path, resolved: Path, arc: str, arch: dict, slug: str, git: Git, *,
             prefer_archive: "set | None" = None) -> dict:
    """AC-5: each id's current file, wherever it is, compared with the apply's record (with its
    archive copy when the record has none):

    - unchanged since the apply: the archive's bytes back at the archive path, mtime kept;
    - changed after it: its current bytes kept (in a rollback to a MARKED archive where it is;
      to a FLAT archive at its archive path, with its current bytes and mtime) and the archive
      copy set aside with one `kept current ...` line; `prefer_archive` swaps the two;
    - only in the archive: restored; only now: kept, listed; one id at two paths now: both
      untouched, a conflict.

    Then the index files (restored only when equal to the record and no file was kept away
    from its archive path, else set aside and the index regenerated BEFORE the marker step),
    the marker (back to the archive's state: aside when the archive had none), and the folders
    the archive did not hold (removed once empty). Returns what it did, `moved_ids` the ids the
    verb forces through the hash gate.

    In a tracked dir the paths the apply's staging added to the index (the record's
    `git.added`) leave it first (`git rm --cached`), so the rollback stages the inverse of the
    apply, tracked paths only (265-S1); `unstaged` lists them."""
    prefer = set(prefer_archive or ())
    manifest, members = arch["manifest"], arch["members"]
    info_of = manifest.get("files") or {}
    rp = record_path(arc)
    record = None
    if rp.is_file():
        try:
            record = json.loads(rp.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise OrganiseFailed(f"the apply's record {rp} cannot be read "
                                 f"({type(exc).__name__}: {exc}); nothing was changed") from exc
    rec_ids = (record or {}).get("ids") or {}
    rec_other = (record or {}).get("other") or {}
    marked_archive = manifest.get("marker", "absent") != "absent"
    aside_dir = ensure_backups_dir() / f"aside-{slug}-{_utc_stamp()}"
    out: dict = {"restored": [], "kept": [], "set_aside": [], "only_now": [],
                 "conflicts": [], "moved_ids": [], "lines": [], "touched": [],
                 "unstaged": [], "index_regenerated": False, "aside_dir": str(aside_dir)}
    touched: list = out["touched"]
    if git.top is not None:
        added = sorted(set(((record or {}).get("git") or {}).get("added") or ())
                       & git.tracked)
        git.unstage(added, what="take the apply's added paths out of the index")
        out["unstaged"] = added

    arch_ids: dict = {}
    for rel, m in members.items():
        if _is_memory_rel(rel):
            data = m["data"] if m["data"] is not None else b""
            arch_ids.setdefault(_id_of(data, rel), []).append(rel)
    cur_ids: dict = {}
    for p in memory_layout.iter_memory_files(resolved):
        rel = str(p.relative_to(resolved))
        try:
            data = p.read_bytes()
        except OSError:
            data = b""
        cur_ids.setdefault(_id_of(data, rel), []).append(rel)

    kept_away = False
    moved_ids: set = set()
    for mid in sorted(set(arch_ids) | set(cur_ids)):
        a_paths, c_paths = arch_ids.get(mid, []), cur_ids.get(mid, [])
        if len(c_paths) > 1:
            if sorted(c_paths) != sorted(a_paths) or any(
                    _file_sha(resolved / c) != (info_of.get(c) or {}).get("sha256")
                    for c in c_paths):
                out["conflicts"].append({"id": mid, "paths": c_paths})
                kept_away = True
            continue
        if not a_paths:
            out["only_now"].append(c_paths[0])
            continue
        if len(a_paths) > 1:
            # A duplicate id in the archive: each of its paths is put back only when nothing
            # is there now; a current file elsewhere is kept, listed.
            for a in a_paths:
                if not (resolved / a).exists():
                    _restore(resolved, a, members[a], info_of.get(a) or {})
                    out["restored"].append(a)
                    touched.append(a)
            for c in c_paths:
                if c not in a_paths:
                    out["only_now"].append(c)
            continue
        a = a_paths[0]
        member, info = members[a], info_of.get(a) or {}
        if not c_paths:
            if (resolved / a).exists() or (resolved / a).is_symlink():
                out["conflicts"].append({"id": mid, "paths": [a]})
                kept_away = True
                continue
            _restore(resolved, a, member, info)
            out["restored"].append(a)
            touched.append(a)
            moved_ids.add(mid)
            continue
        c = c_paths[0]
        cur = resolved / c
        cur_link = os.readlink(cur) if cur.is_symlink() else None
        cur_data = cur_link.encode() if cur_link is not None else cur.read_bytes()
        cur_sha = _sha(cur_data)
        ref = (rec_ids.get(mid) or {}).get("sha256") or info.get("sha256")
        if c != a and ((resolved / a).exists() or (resolved / a).is_symlink()):
            out["conflicts"].append({"id": mid, "paths": [c, a]})
            kept_away = True
            continue
        if cur_sha == ref or mid in prefer:
            if cur_sha != ref:
                where = _aside(aside_dir, c, cur_data if cur_link is None else None, cur_link)
                out["set_aside"].append(str(where))
                out["lines"].append(f"restored the archive copy of {resolved / a}; current "
                                    f"copy set aside at {where}")
            if cur_sha == info.get("sha256") and c == a:
                continue                                    # untouched by the apply
            if c != a:
                _move(resolved, c, a, git, touched)
            if cur_sha != info.get("sha256"):
                _restore(resolved, a, member, info)
                touched.append(a)
            else:
                os.utime(resolved / a, ns=(int(info.get("atime_ns") or info["mtime_ns"]),
                                           int(info["mtime_ns"])), follow_symlinks=False)
            out["restored"].append(a)
            moved_ids.add(mid)
            continue
        # changed after the apply: kept current, the archive copy set aside
        where = _aside(aside_dir, a, member.get("data"), member.get("link"))
        out["set_aside"].append(str(where))
        final = c if marked_archive else a
        if final != c:
            _move(resolved, c, a, git, touched)
            moved_ids.add(mid)
        if final != a:
            kept_away = True
        out["kept"].append(final)
        out["lines"].append(f"kept current {resolved / final}; archive copy set aside at "
                            f"{where}")

    # The index files and the other non-memory files of the archive (r4 m1).
    regenerate = False
    for rel in sorted(members):
        if _is_memory_rel(rel) or rel == MARKER_NAME:
            continue
        info = info_of.get(rel) or {}
        cur = resolved / rel
        cur_sha = _file_sha(cur) if not cur.is_symlink() else _sha(os.readlink(cur).encode())
        if cur_sha == info.get("sha256"):
            continue
        rec_sha = rec_other.get(rel)
        same_as_apply = (cur_sha is None) if rel not in rec_other else cur_sha == rec_sha
        if same_as_apply and not kept_away:
            _restore(resolved, rel, members[rel], info)
            out["restored"].append(rel)
            touched.append(rel)
            continue
        member = members[rel]
        where = _aside(aside_dir, rel, member.get("data"), member.get("link"))
        out["set_aside"].append(str(where))
        out["lines"].append(f"kept current {cur}; archive copy set aside at {where}")
        if rel in INDEX_FILES:
            regenerate = True
    if regenerate:
        # Before the marker step: the organised renderer carries the prose (r4 m1).
        write_index(resolved)
        out["index_regenerated"] = True
        touched.append(memory_index.INDEX_NAME)

    # The marker returns to the archive's state.
    mk = resolved / MARKER_NAME
    if marked_archive:
        want = manifest["marker"].encode("utf-8")
        if not mk.exists() or mk.read_bytes() != want:
            info = info_of.get(MARKER_NAME) or {}
            if MARKER_NAME in members:
                _restore(resolved, MARKER_NAME, members[MARKER_NAME], info)
            else:
                memory_index._atomic_write_text(resolved, MARKER_NAME, want.decode("utf-8"))
            touched.append(MARKER_NAME)
    elif mk.exists() or mk.is_symlink():
        where = aside_dir / MARKER_NAME
        where.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.move(str(mk), str(where))
        out["set_aside"].append(str(where))
        out["lines"].append(f"marker {mk} set aside at {where} (the archive had none)")
        touched.append(MARKER_NAME)

    # Folders the archive did not hold, once empty (`savestates/` included, 26.3 GREEN).
    keep_dirs = set(manifest.get("dirs") or [])
    for d, ds, fs in os.walk(resolved, topdown=False):
        dp = Path(d)
        if dp == resolved:
            continue
        rel = str(dp.relative_to(resolved))
        if rel not in keep_dirs and not any(dp.iterdir()):
            dp.rmdir()
    out["moved_ids"] = sorted(moved_ids)
    return out


# ---- AC-6: the check's finding count ---------------------------------------------------------

def check_findings(p: dict, normalise: list, mtype_repair: list, refresh: "dict | None",
                   verdict: str) -> list:
    """The `--check` findings that fail it (exit 1), one line each; `type_mismatch`,
    `by_prefix` and `unplaceable` are reported elsewhere and never fail it."""
    out = []
    if p["moves"]:
        out.append(f"{len(p['moves'])} file(s) to move: "
                   + ", ".join(m["from"] for m in p["moves"]))
    if p["misfiled_savestates"]:
        out.append(f"misfiled_savestates: {', '.join(p['misfiled_savestates'])}")
    bad = [e for e in normalise]
    if bad:
        out.append("mis-typed save-state(s): " + ", ".join(e["id"] for e in bad))
    if p["duplicate_ids"]:
        out.append("duplicate_ids: " + ", ".join(f"{i} ({', '.join(ps)})"
                                                 for i, ps in p["duplicate_ids"]))
    if mtype_repair:
        out.append("mtype_repair: " + ", ".join(mtype_repair))
    if isinstance(refresh, dict) and refresh.get("refresh_pending"):
        out.append(f"refresh_pending: {refresh['refresh_pending']}")
    if p["moves"] and verdict.startswith("refuse"):
        out.append(f"index: {verdict}")
    return out
