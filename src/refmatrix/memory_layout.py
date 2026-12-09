"""The curated memory dir's layout, in ONE place (ADR-0005, task 26.1, 2026-11-09).

WHY THIS MODULE EXISTS. Before it, three readers each kept their own walk of
`~/.claude/projects/<slug>/memory/` and they disagreed:

- `memory_index.collect` globbed `*.md` + `impressions/*.md`, so on a copy of
  viascope's dir (146 memories in `feedback/`, `project/`, `reference/`)
  `memory_index.write` turned a 157-line / 61-link index into 1 line
  (ch-bsd plan-26 r1 #b4);
- `ingest_gmd.collect_gmd_files` `rglob`-ed everything, so a
  `.organise-rollback-1/x.md` aside inside a memdir was ingested as a memory
  (ch-bsd plan-26 r1 #s3);
- `handoff` read save-states at the top level only, and recall-state and the
  index had two different definitions of "newest" (r2 #s3, r3 #m2).

ADR-0005 #one-walk makes `iter_memory_files` the only walk of a memory dir and
`iter_savestates` the only "newest" ordering; ADR-0005 #folders is `FOLDERS`;
ADR-0005 #marker-encoding is `is_organised`. Callers must not keep a private
glob -- that is how the three walks drifted apart (feedback_converge_repeated_shapes).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Iterator, NamedTuple

# ADR-0005 #folders, layout version 1: folder -> the `metadata.type` it holds.
# Type folders are singular (one type value each); lifecycle collections are
# plural (a machine-written series). A change here is a new layout version and
# needs an ADR that amends ADR-0005.
FOLDERS: dict = {
    "feedback": "feedback",
    "project": "project",
    "reference": "reference",
    "user": "user",
    "guardrail": "guardrail",
    "impressions": "impression",
    "savestates": "session/recall-state",
}

_FOLDER_OF_TYPE: dict = {mtype: folder for folder, mtype in FOLDERS.items()}

# The layout version this module reads and writes (ADR-0005 #marker).
LAYOUT_VERSION = 1

MARKER_NAME = ".memory-layout"
SAVESTATE_FOLDER = "savestates"
SAVESTATE_PREFIX = "savestate_"
# The ONE type a save-state carries (ADR-0005 #authority, task 26.4): the
# bridge stores it whatever the frontmatter says, and
# `normalise_savestate_types` writes it into a file that says otherwise.
SAVESTATE_MTYPE = FOLDERS[SAVESTATE_FOLDER]

# Files inside a memory dir that are never memories, at any depth. `MEMORY.md`
# is the flat index (not GMD, MEMORY-RULES #index); `README.md` is prose about
# the dir. Dotfiles (the hooks sidecar, the marker) are excluded by name shape.
NOT_A_MEMORY = frozenset({"MEMORY.md", "README.md"})


class MemoryLayoutError(ValueError):
    """A memory dir whose layout cannot be read safely.

    Raised, never defaulted: reading an unreadable `.memory-layout` as "not
    organised" would re-enable the pre-ADR renderer over an organised dir
    (ADR-0005 #marker-encoding, pinned 2026-11-09).

    `memdir` is the dir whose marker could not be read, when the error is a marker's
    (`is_organised`), else None. The bridge places a target at that dir and lets its own marker
    read report the error (bug-733: 26.5's resolver refused the whole bridge instead, against
    26.2/26.6's rule that an unreadable marker never fails the ingest)."""

    def __init__(self, *args, memdir: "Path | None" = None) -> None:
        super().__init__(*args)
        self.memdir = memdir


def folder_for_type(mtype: str) -> str:
    """The ADR-0005 folder for a `metadata.type`. An unknown type RAISES:
    `organise` (26.5) must report a type it cannot place, never guess a folder
    for it -- a guess is a hand-move with no ADR behind it."""
    try:
        return _FOLDER_OF_TYPE[mtype]
    except KeyError:
        raise MemoryLayoutError(
            f"metadata.type {mtype!r} has no folder in the ADR-0005 layout "
            f"(known: {', '.join(sorted(_FOLDER_OF_TYPE))})") from None


def savestate_dir(memdir) -> Path:
    """Where layout-1 save-states live (`savestates/`, ADR-0005 #folders)."""
    return Path(memdir) / SAVESTATE_FOLDER


def _is_memory_name(name: str) -> bool:
    return name.endswith(".md") and not name.startswith(".") and name not in NOT_A_MEMORY


def savestate_pair(memdir, name: str) -> "tuple[Path, Path] | None":
    """`(kept, other)` when save-state `name` has BOTH a top-level copy and a
    `savestates/` copy, else None (task 26.3 #rm-newer-copy, ch-bsd 26.3 r1
    #s-1, 2026-11-10).

    A pair forms when another writer -- an MCP server not yet respawned after
    the deploy, or a dir without the marker that still has `savestates/` --
    puts a fresh top-level copy beside an older folder copy. The replace-first
    writer cannot leave one by crashing. So the kept copy is the one that sorts
    newest under ADR-0005 #newest's key (`_SaveKey`: `updated` date, then mtime),
    and only a FULL tie keeps `savestates/`. #rd-duplicate kept the folder copy
    unconditionally, which read the STALE copy in exactly those shapes."""
    if not name.startswith(SAVESTATE_PREFIX):
        return None
    top, sub = Path(memdir) / name, savestate_dir(memdir) / name
    if not (top.is_file() and sub.is_file()):
        return None
    # The key WITHOUT its path component, so the tie rule is stated here, not
    # left to how the two path strings happen to compare.
    if _SaveKey(top).key[:3] > _SaveKey(sub).key[:3]:
        return top, sub
    return sub, top


def is_savestate_path(memdir, path) -> bool:
    """THE test of "is this memory file a save-state" (ADR-0005 #legacy,
    #authority): a file directly under `savestates/`, or a legacy top-level
    `savestate_*.md`. A `savestate_*` stem in any other folder is not one.
    `iter_savestates` and handoff's recents both ask this, so the two cannot
    disagree on what a save-state is (task 26.3 AC-4)."""
    rel = Path(path).relative_to(Path(memdir)).parts
    return (len(rel) == 2 and rel[0] == SAVESTATE_FOLDER) or \
        (len(rel) == 1 and rel[0].startswith(SAVESTATE_PREFIX))


def iter_memory_files(memdir, *, skipped: "list | None" = None) -> Iterator[Path]:
    """THE walk of a memory dir (ADR-0005 #one-walk): every `.md` file,
    recursively, except `MEMORY.md`, `README.md`, a dotfile, or anything under a
    dot-directory at any depth (a `.organise-rollback-1/` aside is never a
    memory store -- ch-bsd plan-26 r1 #s3).

    Dot-ness is judged on the path RELATIVE to `memdir`, never on its absolute
    parts: every real memdir lives under `~/.claude/`, which is itself a dot-dir.

    Order is deterministic and matches the pre-ADR `memory_index.collect` on a
    dir that is flat except for `impressions/` (top-level files by name, then
    each sub-folder by name), so a flat dir's index renders byte-identically
    (task 26.1 AC-8).

    `skipped`, when given, receives EVERY path the walk excluded, so a caller
    on a memory path can COUNT and print what it did not take (CLAUDE.md
    #no-silent-failures) instead of the skip being invisible: a non-memory
    `.md` (`MEMORY.md`, `README.md`, a dotfile), every `.md`/`.gmd` under a
    dot-directory, a symlinked sub-folder (the folder itself -- it is never
    followed out of the memdir), a dangling `.md` symlink, and any `.gmd` file
    (HEAD's `rglob` bridge ingested `.gmd`; the memory walk does not, so it is
    named rather than dropped). ch-bsd 26.1 #s-3, 2026-11-09: the last three
    shapes were dropped uncounted.

    One layout rule lives here too, because every reader must agree on it
    (task 26.3 #rm-newer-copy, superseding #rd-duplicate; #rd-duplicate-vs-262,
    2026-11-10): when a save-state id has both a top-level `savestate_<x>.md`
    and `savestates/savestate_<x>.md`, the walk yields only the copy
    `savestate_pair` keeps (the NEWER one; `savestates/` on a full tie). The
    other copy goes on `skipped`, so the bridge counts and names it until the
    next organised save of that id removes the top-level copy. Recall-state,
    the index, the recents and the bridge therefore see one copy, and 26.2's
    duplicate-id refusal never sees the pair. Every OTHER duplicate id is
    still yielded twice, for that refusal to judge.
    """
    root = Path(memdir)
    # The losing copy of every save-state pair, decided once, before the walk:
    # the top level is walked before `savestates/`, so the decision cannot wait
    # for the second copy to be reached.
    losers: set = set()
    try:
        with os.scandir(savestate_dir(root)) as it:
            for e in it:
                pair = savestate_pair(root, e.name) if _is_memory_name(e.name) else None
                if pair:
                    losers.add(pair[1])
    except (FileNotFoundError, NotADirectoryError):
        pass        # no `savestates/` folder: no pair can exist

    def _skip(p: Path) -> None:
        if skipped is not None:
            skipped.append(p)

    def _walk(d: Path) -> Iterator[Path]:
        try:
            with os.scandir(d) as it:
                ents = sorted(it, key=lambda e: e.name)
        except FileNotFoundError:
            return
        dirs = []
        for e in ents:
            if e.is_dir():
                dirs.append(e)
                continue
            if e.name.endswith(".gmd"):
                # Never a memory here (the memory walk takes `.md` only) --
                # but named, never dropped (ch-bsd 26.1 #s-3).
                _skip(d / e.name)
                continue
            if not e.name.endswith(".md"):
                continue
            if not e.is_file():
                # A dangling `.md` symlink (or a non-regular file): nothing to
                # ingest, and the caller is told so (ch-bsd 26.1 #s-3).
                _skip(d / e.name)
                continue
            if (d / e.name) in losers:
                # The older copy of a save-state pair (#rm-newer-copy).
                _skip(d / e.name)
                continue
            if _is_memory_name(e.name):
                yield d / e.name
            else:
                _skip(d / e.name)
        for e in dirs:
            # A symlinked sub-folder is not followed: the walk stays inside the
            # memdir it was asked about (the same rule as `os.walk` and `rglob`).
            # The folder itself goes on `skipped` (ch-bsd 26.1 #s-3).
            if e.is_symlink():
                _skip(d / e.name)
                continue
            if e.name.startswith("."):
                if skipped is not None:
                    skipped.extend(sorted(
                        p for p in Path(e.path).rglob("*")
                        if p.name.endswith((".md", ".gmd"))))
                continue
            yield from _walk(d / e.name)

    if not root.is_dir():
        return iter(())
    return _walk(root)


# ---- ONE "newest" save-state (ADR-0005 #newest) ---------------------------

_DATE_ONLY = re.compile(r"\d{4}-\d{2}-\d{2}")


class _SaveKey:
    """One save-state's sort key, `(date, mtime, name, path)` (ADR-0005 #newest,
    amended 2026-11-09, ch-bsd 26.1 #s-2).

    `date` is the calendar date of `metadata.updated` -- date-only or a full
    datetime, read in its own offset -- and, with no readable `updated`, the
    LOCAL date of the mtime. Time of day never decides: the earlier rule let
    two timed values compare datetimes while a mixed pair compared mtimes, so
    three same-day save-states formed a cycle and `newest` followed scandir
    order. One tuple per file is a total order by construction."""
    __slots__ = ("path", "day", "mtime", "key")

    def __init__(self, path: Path):
        self.path = path
        self.mtime = path.stat().st_mtime
        self.day = _updated_day(path) or date.fromtimestamp(self.mtime)
        # The path closes the order: `savestates/x.md` and a top-level `x.md`
        # (26.4's mid-move window, mtime preserved) tie on everything else
        # (ch-bsd 26.1 r2, 2026-11-09, spec #fu-order).
        self.key = (self.day, self.mtime, path.name, str(path))


def _updated_day(path: Path) -> "date | None":
    """The calendar date of `metadata.updated`, or None when it is absent or
    unreadable (the caller then dates the file by its mtime)."""
    raw = _frontmatter_updated(path)
    if not raw:
        return None
    try:
        if _DATE_ONLY.fullmatch(raw):
            # Date-only is never read as midnight (r3 m2): it is a date, and
            # within that date mtime decides.
            return date.fromisoformat(raw)
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
    except ValueError as exc:
        # Said, never mute: an unreadable `updated:` falls back to the mtime's
        # date, which is the documented key when `updated` is absent.
        print(f"memory_layout: {path}: unreadable metadata.updated {raw!r} "
              f"({exc}); dating it by mtime", file=sys.stderr)
        return None


def _frontmatter_updated(path: Path) -> str:
    """`metadata.updated` of a memory file, read with the index's own minimal
    frontmatter reader (one parser for the memory dir, not two)."""
    from refmatrix.memory_index import _frontmatter
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"memory_layout: {path}: unreadable ({exc}); ordering it by mtime",
              file=sys.stderr)
        return ""
    return _frontmatter(text).get("updated", "")


def sort_savestates(paths) -> list:
    """Save-state paths ordered newest-first by the ONE ADR-0005 key,
    `(date, mtime, name, path)` descending. `created` is never a key (r2 s3: a
    session created earlier but saved later wins). The result does not depend
    on the input order (ch-bsd 26.1 #s-2)."""
    keys = [_SaveKey(Path(p)) for p in paths]
    keys.sort(key=lambda k: k.key, reverse=True)
    return [k.path for k in keys]


def iter_savestates(memdir) -> list:
    """Every save-state, newest-first: `savestates/*.md` plus legacy top-level
    `savestate_*.md` (ADR-0005 #legacy -- a flat dir stays readable forever).
    Nothing else: a `savestate_*` stem in another folder or in a dot-dir is not
    a save-state. Of a top-level / `savestates/` pair of one id the walk yields
    only the copy `savestate_pair` keeps, so this list holds each id once
    (task 26.3 #rm-newer-copy)."""
    root = Path(memdir)
    return sort_savestates(p for p in iter_memory_files(root)
                           if is_savestate_path(root, p))


# ---- save-state type correction (task 26.4 AC-3, ADR-0005 #authority) -----

def _type_line(lines: list) -> "tuple[int | None, int | None, str | None, str | None]":
    """`(type_idx, meta_idx, value, error)` of a memory file's `metadata.type`.

    Read by the bridge's own rule (`ingest_gmd.ingest_gmd_paths`, as-memory
    pass 1), so this function and the bridge cannot disagree on what a file's
    type is: a `metadata:` line opens the block, an indented `key: value` line
    inside it is a field (the LAST `type` wins), and a non-blank unindented line
    closes it. `lines` keep their line endings. `error` names a file that has
    no frontmatter or no `metadata:` block -- there is no line to correct."""
    if not lines or lines[0].rstrip("\r\n") != "---":
        return None, None, None, "no frontmatter (the file does not open with ---)"
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip("\r\n") == "---"), None)
    if end is None:
        return None, None, None, "unterminated frontmatter (no closing ---)"
    type_idx = meta_idx = None
    value = None
    in_meta = False
    for i in range(1, end):
        line = lines[i].rstrip("\r\n")
        if line.strip() == "metadata:":
            in_meta = True
            if meta_idx is None:
                meta_idx = i
            continue
        if in_meta:
            if line.startswith("  ") and ":" in line:
                k, _, v = line.strip().partition(":")
                if k.strip() == "type":
                    type_idx, value = i, v.strip().strip("\"'")
            elif line.strip() and not line.startswith("  "):
                in_meta = False
    if meta_idx is None:
        return None, None, None, "no metadata: block to carry the type"
    return type_idx, meta_idx, value, None


def normalise_savestate_types(memdir, *, apply: bool) -> list:
    """Correct every save-state FILE whose `metadata.type` is not
    `session/recall-state` (task 26.4 AC-3, ADR-0005 #authority). Returns one
    entry per mis-typed save-state, in walk order:
    `{"id", "path", "from", "to", "error"}` -- `from` is the file's type (None
    when it has none), `error` is None, or names why THAT file was not (or,
    with `apply=False`, could not be) corrected; `sha256` is the sha of the
    bytes the correction writes (a preview entry: would write; an applied
    one: wrote, absent when the write failed), 26.5's record (265-B1, S2).
    `apply=False` is the preview list 26.5's `organise` prints and writes
    nothing.

    WHY it is a metadata correction, not a content update (ch-bsd r1 #s2,
    2026-11-09): ADR-0005 #newest orders save-states by `(updated date, mtime,
    name)`. A rewrite that moved the mtime or stamped `updated:` would make a
    June/July hand-typed save-state newer than the August one, and
    `rmx recall-state` would resume from the wrong session. So only the `type:`
    line changes (or, when the metadata block has none, one `type:` line is
    added at the top of it); `updated`, `created`, `originSessionId` and the
    body are byte-identical, and the prior atime/mtime are restored.

    WHICH files: the save-states the one walk yields and the one predicate
    accepts (`iter_memory_files` + `is_savestate_path`): `savestates/*.md` and
    a legacy top-level `savestate_*.md`. A `savestate_*` stem in another folder
    is misfiled, not re-typed (team-lead decision 2026-11-11); 26.5's
    `organise --check` reports it. The losing copy of a top-level/`savestates/`
    pair is not walked, so it is not corrected here either.

    No silent failure on this memory path: an unreadable file, one with no
    frontmatter or metadata block, a symlink (replacing it would turn the link
    into a regular file), and a failed write each come back as an entry with
    `error` set, and the caller (26.5's `organise --apply`) prints them. The
    write is replace-first (`.<name>.normalise-tmp`, a dotfile the walk skips
    and counts), so a crash leaves the old file whole, never half a file."""
    import shutil

    root = Path(memdir)
    out: list = []
    for p in iter_memory_files(root):
        if not is_savestate_path(root, p):
            continue
        entry = {"id": p.stem, "path": str(p), "from": None, "to": SAVESTATE_MTYPE,
                 "error": None}
        try:
            text = p.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            entry["error"] = f"unreadable: {type(exc).__name__}: {exc}"
            out.append(entry)
            continue
        from refmatrix.memory_index import _frontmatter
        entry["id"] = _frontmatter(text).get("id") or p.stem
        lines = text.splitlines(keepends=True)
        type_idx, meta_idx, value, err = _type_line(lines)
        if err is None and value == SAVESTATE_MTYPE:
            continue                                   # already right: not listed
        entry["from"] = value or None
        if err is None and p.is_symlink():
            err = "a symlink; correct the file it points to by hand"
        if err is not None:
            entry["error"] = err
            out.append(entry)
            continue
        if type_idx is not None:
            old = lines[type_idx]
            body = old.rstrip("\r\n")
            indent = body[:len(body) - len(body.lstrip())]
            lines[type_idx] = f"{indent}type: {SAVESTATE_MTYPE}{old[len(body):]}"
        else:
            meta = lines[meta_idx]
            eol = meta[len(meta.rstrip("\r\n")):] or "\n"
            lines.insert(meta_idx + 1, f"  type: {SAVESTATE_MTYPE}{eol}")
        data = "".join(lines).encode("utf-8")
        # The sha of the bytes the correction writes (265-B1, S2): 26.5's apply records it
        # before and after its writes, never the file read back later, which a writer
        # during the run may have replaced. Set on a preview entry, and on an applied one
        # only once written.
        sha = hashlib.sha256(data).hexdigest()
        if not apply:
            entry["sha256"] = sha
        else:
            tmp = p.with_name(f".{p.name}.normalise-tmp")
            try:
                st = p.stat()
                tmp.write_bytes(data)
                shutil.copymode(p, tmp)
                os.replace(tmp, p)
            except OSError as exc:
                entry["error"] = f"not written: {type(exc).__name__}: {exc}"
                try:
                    tmp.unlink(missing_ok=True)
                except OSError as exc2:
                    entry["error"] += f"; and {tmp} was left behind ({exc2})"
                out.append(entry)
                continue
            entry["sha256"] = sha
            try:
                os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
            except OSError as exc:
                # The type IS corrected, but the mtime moved: named, because
                # it can move "newest" (ADR-0005 #newest) -- never swallowed.
                entry["error"] = (f"type corrected but mtime NOT restored "
                                  f"({type(exc).__name__}: {exc}); it may now sort newest")
        out.append(entry)
    return out


# ---- the one memdir resolver (task 26.5 AC-7, bug-213) ---------------------

class MemdirRef(NamedTuple):
    """A memory dir as `memdir_of` found it: `memdir` the dir (as matched: the as-given form
    when the projects shape matched, else the resolved one), `unresolved` its
    `~/.claude/projects/<slug>/memory` form when one is known (the as-given path, else the
    symlink there that points at it), else None -- a memdir with neither has no slug."""
    memdir: Path
    unresolved: "Path | None"


def _projects_dir() -> Path:
    return Path.home() / ".claude" / "projects"


def _projects_memdir(p: Path) -> "Path | None":
    """`p` (or its ancestor) as `~/.claude/projects/<slug>/memory`, judged on the path AS GIVEN
    (normalised, never resolved: a symlinked memdir resolves out of `projects/`)."""
    projects = Path(os.path.normpath(_projects_dir()))
    q = Path(os.path.normpath(p))
    for cand in (q, *q.parents):
        if cand.name == "memory" and cand.parent.parent == projects:
            return cand
    return None


def memdir_of(path, *, as_given=None) -> "MemdirRef | None":
    """THE memdir of a file or folder of a memory dir (task 26.5 AC-7, bug-213), or None.

    WHY (bug-213, 2026-11-11): `rmx ingest-gmd --as-memory <file|subdir>` judged 26.4's
    save-state rule against the target instead of the memdir, so `feedback/savestate_x.md`
    was stored as a save-state and `savestates/handoff.md` was not. In order:

    1. the `~/.claude/projects/<slug>/memory` shape on the as-given path (`as_given`, else
       `path`), never resolved first (viascope's memdir is a symlink out of `projects/`);
    2. the nearest ancestor holding a `.memory-layout`, on the as-given form, then the resolved
       form, read by `is_organised`: a malformed marker RAISES (`MemoryLayoutError`), it is
       never skipped as "not a memdir";
    3. a `~/.claude/projects/*/memory` symlink whose target holds the resolved path (one listing
       of `projects/` per call).

    A path that is itself a memdir answers itself. bug-220's spec reuses this function; there
    is no second resolver."""
    given = Path(os.path.abspath(as_given if as_given is not None else path))
    hit = _projects_memdir(given)
    if hit is not None:
        return MemdirRef(hit, hit)
    resolved = Path(path).resolve()
    for form in (given, resolved):
        start = form if form.is_dir() else form.parent
        for d in (start, *start.parents):
            if (d / MARKER_NAME).exists():
                is_organised(d)                      # a malformed marker raises, named
                return MemdirRef(d, _projects_memdir(d) or _symlink_into(d))
    link = _symlink_into(resolved)
    if link is not None:
        target = link.resolve()
        return MemdirRef(target, link)
    return None


def _symlink_into(resolved: Path) -> "Path | None":
    """The `~/.claude/projects/<slug>/memory` symlink whose target is or holds `resolved`."""
    projects = _projects_dir()
    try:
        slugs = sorted(projects.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return None
    for slug in slugs:
        m = slug / "memory"
        if not m.is_symlink():
            continue
        try:
            target = m.resolve()
        except OSError:
            continue
        if resolved == target or resolved.is_relative_to(target):
            return m
    return None


# ---- the marker (ADR-0005 #marker-encoding) -------------------------------

def is_organised(memdir) -> bool:
    """True when `<memdir>/.memory-layout` is a layout-1 marker.

    No file -> False (an un-organised dir keeps the pre-ADR behaviour). A file
    that does not parse as a JSON object with `"layout": 1` RAISES naming the
    file: a silent "not organised" would run the old renderer over an
    organised dir. Extra keys are ignored so a later layout can add fields.
    """
    marker = Path(memdir) / MARKER_NAME
    if not marker.exists():
        return False
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise MemoryLayoutError(
            f"{marker}: the {MARKER_NAME} marker is unreadable "
            f"({type(exc).__name__}: {exc}); fix or move it aside -- it is never "
            f"read as 'not organised'", memdir=Path(memdir)) from exc
    layout = data.get("layout") if isinstance(data, dict) else None
    # `type(...) is int`: JSON `true` is a bool, and `True == 1` in Python.
    if not isinstance(data, dict) or type(layout) is not int or layout != LAYOUT_VERSION:
        raise MemoryLayoutError(
            f"{marker}: the {MARKER_NAME} marker names layout {layout!r}, not "
            f"{LAYOUT_VERSION} (expected a JSON object with \"layout\": "
            f"{LAYOUT_VERSION}); this rmx does not read that layout", memdir=Path(memdir))
    return True
