"""Generate `MEMORY.md` — the flat memory index — under a hard line cap.

`MEMORY-RULES.md` caps the index at 200 lines because everything past that is
cut when the file is loaded into a session's context. Nothing enforced it:
`handoff._ss_update_index` appends one line per memory and never collapses
anything, so the index grew monotonically and on 2026-09-16 stood at 234 lines /
34 KB — the last 34 entries silently unreachable from the surface whose entire
job is to reach them. The memories were on disk the whole time.

Three rules, in the order they fire:

1. **Keep the hooks.** The one-line descriptions are hand-written and are the
   value of the index; regenerating them from titles would destroy the curation
   this is meant to protect. Existing hooks are parsed out of the current file
   and reused verbatim (truncated, never rewritten). Only a memory with no entry
   yet gets a hook derived from its title.
2. **Collapse what is a pointer rather than content.** Impressions are an
   agent's cross-run ledger, already indexed in `workflow/bullshit/
   IMPRESSIONS.md`; save-states are read by `rmx recall-state`, which always
   wants the newest. Both become a single line that says how many they stand
   for, so nothing is hidden — it is summarised. When the curated impression
   class map (`CLASS_MAP_REL`) reads, impressions render instead as one line
   per class naming its top lessons (M9 R3, L266, 2026-11-25).
3. **Fold the oldest PROJECT notes last, and never feedback.** Feedback is how
   the user corrects behaviour and it outranks a project note when something has
   to give; project notes are recoverable through `rmx memory list` and the
   store, and the fold line says how many were folded. When the curated feedback
   class map reads (`CLASS_MAPS`, task 26.10, L375), feedback renders as one line
   per class, ranked, and is never folded by age; the budget gives from the
   impression class lines first, then the feedback ones.

Run by hand or in a check:

    python3 -m refmatrix.memory_index <memdir> [--check]
    python3 -m refmatrix.memory_index --repair-cut-hooks <memdir> [--apply] [--restore k=text]

The second form is bug-195's one-shot repair of hook values bug-193 cut.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from refmatrix import memory_layout

# Past this width an entry stops being a one-line hook and starts being prose
# that pushes the cap down for everyone else.
#
# 150, not 200 (bug-398, L366, 2026-11-30). Claude Code loads "the first 200
# lines or 25KB of MEMORY.md, whichever comes first" (code.claude.com/docs/en/
# memory.md#how-it-works; no setting raises it). Feedback never folds, so once
# the project notes are folded the line width alone decides whether the index
# loads whole: the live index was 143 entries, nearly every line at 200 chars,
# 25,148 chars, its tail cut on every session start. At 150 it renders 22,695.
# The parser (`_index_hook_records`) computes a line's hook room from this same
# constant, so a hook the old cap cut still reads as the renderer's cut and the
# sidecar keeps it whole (bug-193). Folding feedback, or consolidating it, is
# the class fix; this buys room, it does not bound the growth.
MAX_LINE_CHARS = 150

# When an entry's link alone is over MAX_LINE_CHARS, its title is shortened --
# but never below this many leading chars, so the entry stays recognisable
# (bug-192, ch-bsd 26.1 #b-1).
TITLE_MIN_CHARS = 40

# The cap `MEMORY-RULES.md` names. Advisory: it shapes the index, it does not
# decide whether the index survives the load -- MAX_INDEX_CHARS does.
MAX_LINES = 200

# THE cap that matters. The loader that truncates MEMORY.md counts CHARACTERS
# against a ~24.4 KiB budget; it does not count lines, and it does not count
# bytes. bug-042 capped lines, `--check` reported "in sync", and 38 entries
# stayed unreachable -- the cap was on a dimension nothing enforces (bug-045).
#
# The unit was settled by measuring the live index (197 lines / 31,607 bytes /
# 31,043 chars) against the session banner, which read "MEMORY.md is 30.3KB
# (limit: 24.4KB) ... 38 of 197 lines were cut off, starting at line 160":
#
#   unit=bytes, budget 24.4 KiB -> first line past budget 157, 41 cut
#   unit=chars, budget 24.4 KiB -> first line past budget 160, 38 cut  <-- banner
#   chars/1024 = 30.3 KiB                                              <-- banner
#
# Characters reproduce both banner numbers exactly; bytes reproduce neither.
# The default keeps ~1 KiB of headroom under the observed limit because the
# number belongs to the harness doing the loading, not to rmx -- hence the env
# override, so a changed limit does not need a release.
MAX_INDEX_CHARS = int(os.environ.get("RMX_MEMORY_INDEX_CHARS") or 24000)

INDEX_NAME = "MEMORY.md"

# Files in the memory dir that are not memories. The one definition lives in
# `memory_layout` (ADR-0005 #one-walk, task 26.1); this name stays for callers.
_NOT_A_MEMORY = set(memory_layout.NOT_A_MEMORY)

# The first line of the carried-prose block an ORGANISED dir's index starts
# with (task 26.1 AC-5). Regeneration used to drop every hand-written line that
# was not an entry: viascope 62, cliquedb 29, viascope2 12, cliquet 8 (ch-bsd
# plan-26 r1 #b4). The marker line is how a later render recognises the block
# and re-carries it ONCE instead of nesting it.
CARRY_HEAD = "<!-- carried from the hand-written index; edit freely -->"

# The generated fold line (`_render_entries`). Not an entry, not prose.
_FOLD_RE = re.compile(r"^- (\d+) older project memories folded\b")
_IMPS_RE = re.compile(r"^- \[ch-bsd impressions \((\d+)\)\]\(impressions/\)")
_SAVES_RE = re.compile(r"^- \[Save-states \((\d+)\), newest ")

# The curated impression class map (M9 R3, L266, 2026-11-25). The single
# `ch-bsd impressions (N)` line reached none of M7's 13 retrieval misses; one
# line per self-audit class naming its top lessons reached 8 of 13 at 869 B
# (docs/architecture/explorations/impression-routes.md). The lead writes the
# map; the renderer only reads it.
#
# Its place: `reference/`, typed `reference`, the `reference_` prefix. Not
# `impressions/`: every file there is kind `impression` (`Entry.kind` reads the
# folder first), so it would be counted as one, and ADR-0005 #authority makes a
# `reference`-typed file in `impressions/` a folder/type mismatch that
# `memory organise` reports on every run. In `reference/` the folder, the type
# and the filename prefix agree, so organise has nothing to move, and the
# bridge ingests it as an ordinary recallable reference memory.
class ClassMap(NamedTuple):
    """One row of `CLASS_MAPS` (task 26.10 D2): where a kind's curated class map lives, the label
    its class lines carry, the id prefix they drop, and what the index falls back to when the
    map cannot be read."""
    rel: str
    label: str
    prefix: str
    fallback: str


# THE class-map table, keyed by kind (task 26.10 D2, L375): one row per kind, one reader
# (`_read_class_map`), one fallback (`_class_map`), one class-line regex (`_CLASS_RE`). A third
# kind is a row here, never a second reader. Impressions first: the class lines give in this
# order under the char budget (D3).
CLASS_MAPS = {
    "impression": ClassMap("reference/reference_impression_classes.md", "ch-bsd",
                           "impression_bsd_", "the single impressions pointer line"),
    "feedback": ClassMap("reference/reference_feedback_classes.md", "feedback", "feedback_",
                         "every feedback memory keeps its own line"),
}
# The impression map, by the name 26.x callers and tests know it.
CLASS_MAP_REL = CLASS_MAPS["impression"].rel
# A class line's own width cap. The map lists every lesson of a class; a line
# shows the first lessons in rank order that fit it (lead amendments,
# 2026-11-25): every gist is cut at a word boundary, down to
# CLASS_GIST_FLOOR chars, before the lowest-ranked lesson is dropped.
# 300 by the lead's ruling on the real-map table (2026-11-25): the SA-only map
# shows 24 of 50 lessons at 3,019 B, where 200 showed 10.
CLASS_LINE_CHARS = 300
CLASS_GIST_FLOOR = 30
_MORE_RE = re.compile(r" \(\+\d+ more\)$")
_CLASS_LABELS = "|".join(re.escape(m.label) for m in CLASS_MAPS.values())
_CLASS_RE = re.compile(rf"^- \[(?:{_CLASS_LABELS}): [^\]]*\]\(([^)#]+)#[^)]*\)")
_CLASS_HEAD_RE = re.compile(r"^## ([^\[\]{}]+?) \{#([a-z0-9][a-z0-9._/-]*)\}\s*$")
_LESSON_RE = re.compile(
    r"^- \[\[([^\]#|\s]+)(#[a-z0-9][a-z0-9._/-]*)?\]\](?:\s+—\s*(.*))?$")

# When carried prose alone leaves less than this share of the char budget for
# entries, an organised write refuses rather than fold every entry away
# (task 26.1 AC-5).
MIN_ENTRY_SHARE = 0.25

# An organised write refuses when fewer than this share of the old index's
# content lines would remain (task 26.1 AC-6).
MIN_CONTENT_KEPT = 0.5


def _frontmatter(text: str) -> dict:
    """Minimal frontmatter read: `title` and `metadata.type` only.

    Deliberately not a YAML parse — the memory dir is GMD with a fixed shape,
    and a dependency here would run on every save-state.
    """
    out: dict = {}
    if not text.startswith("---"):
        return out
    body = text.split("---", 2)
    if len(body) < 3:
        return out
    in_meta = False
    for raw in body[1].splitlines():
        line = raw.rstrip()
        if not line:
            continue
        if line.startswith("metadata:"):
            in_meta = True
            continue
        if in_meta and not line.startswith(" "):
            in_meta = False
        key, _, val = line.strip().partition(":")
        val = val.strip().strip('"').strip("'")
        if in_meta:
            if key.strip() == "type":
                out["type"] = val
            elif key.strip() in ("created", "updated"):
                out.setdefault(key.strip(), val)
        elif key.strip() in ("id", "title"):
            out[key.strip()] = val
    return out


def _first_prose(text: str) -> str:
    """The first non-heading, non-`rel:` body line — the fallback hook."""
    seen_h1 = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# "):
            seen_h1 = True
            continue
        if not seen_h1 or not line:
            continue
        if line.startswith(("#", "rel:", "---", "```", "|", ">")):
            continue
        return line
    return ""


def _kind_of_type(mtype: str) -> str:
    """The render class of a `metadata.type`: feedback and reference keep
    their own sections; every other type renders (and folds) as a project
    note, as it always has."""
    if mtype.startswith("impression"):
        return "impression"
    if mtype.startswith("session/recall-state"):
        return "savestate"
    if mtype.startswith("feedback"):
        return "feedback"
    if mtype.startswith("reference"):
        return "reference"
    return "project"


_REL_TARGET_RE = re.compile(r"^rel:\s*[a-z][a-z0-9-]*\s*->\s*\[\[([^\]#|\s]+)", re.M)


class Entry:
    __slots__ = ("path", "rel", "id", "title", "mtype", "hook", "mtime", "created",
                 "rel_targets")

    def __init__(self, path: Path, memdir: Path, hooks: dict):
        self.path = path
        self.rel = str(path.relative_to(memdir))
        text = path.read_text(errors="replace")
        fm = _frontmatter(text)
        # The store identity (ADR-0005 #identity): the frontmatter `id`, which
        # MEMORY-RULES requires to equal the stem. Never the folder.
        self.id = fm.get("id") or path.stem
        self.title = fm.get("title") or path.stem
        self.mtype = fm.get("type") or path.stem.split("_")[0]
        self.mtime = path.stat().st_mtime
        self.created = fm.get("created") or ""
        # Rule 1: a curated hook wins over anything derived. Looked up by path
        # first (the pre-ADR key), then by id, so a hook survives a move
        # between folders (task 26.1 AC-4).
        self.hook = hooks.get(self.rel) or hooks.get(self.id) or _first_prose(text)
        # The `rel:` targets this file states: 19.2 R7's virtual score reads "rel:-anchored"
        # (carries or is the target of a `rel:` edge) from the files alone (task 26.7).
        self.rel_targets = tuple(_REL_TARGET_RE.findall(text))

    @property
    def kind(self) -> str:
        """Folder first, then the stem / frontmatter (task 26.1 AC-7). In a
        layout-1 dir the folder IS the type (ADR-0005 #folders); a flat dir has
        no folder to read, so the pre-ADR rules decide."""
        parts = Path(self.rel).parts
        if len(parts) > 1 and parts[0] in memory_layout.FOLDERS:
            return _kind_of_type(memory_layout.FOLDERS[parts[0]])
        if self.path.stem.startswith("savestate_"):
            return "savestate"
        if self.mtype.startswith("feedback"):
            return "feedback"
        if self.mtype.startswith("reference"):
            return "reference"
        return "project"

    def line(self) -> str:
        """The entry's index line: at most MAX_LINE_CHARS, and NEVER cut inside
        its `](rel)` link (bug-192, ch-bsd 26.1 #b-1, 2026-11-09).

        HEAD cut the whole line at 200 chars. With a long title the cut landed
        before `](rel)`: the memory became unreachable from the index (cliquedb's
        live index holds 8 such lines), and an organised render read the cut
        line as prose, carried it, and rendered the entry again -- the carried
        block grew 8 lines per render until the index froze over budget.

        Shortened in a fixed order: the hook first (byte-identical to HEAD's
        cut whenever HEAD's cut fell inside the hook, so short-title indexes
        do not change), then -- only when the link alone is over the cap -- the
        hook is dropped and the title is shortened, keeping at least its first
        TITLE_MIN_CHARS. A link longer than that leaves the line over the cap
        rather than cutting the link: an over-long line still reaches its file."""
        link = f"]({self.rel})"
        out = f"- [{self.title}{link}"
        placed = _with_hook(out, self.hook)
        if placed is not None:
            return placed
        if len(out) <= MAX_LINE_CHARS:
            return out
        keep = max(TITLE_MIN_CHARS, MAX_LINE_CHARS - len(f"- [{link}") - 1)
        return f"- [{self.title[:keep].rstrip()}…{link}"


def _with_hook(link_part: str, hook: str) -> "str | None":
    """`link_part — hook`, the hook cut to the line's room -- THE hook placement,
    shared by `Entry.line` and the bug-199 repair's line rewrite so the two can
    never cut a hook differently. None when there is no hook or under 2 chars
    of room (the caller decides what the hook-less line looks like)."""
    if not hook:
        return None
    room = MAX_LINE_CHARS - len(link_part) - len(" — ")
    if len(hook) <= room:
        return f"{link_part} — {hook}"
    if room >= 2:
        # Same bytes as HEAD's whole-line cut when it fell in the hook.
        return f"{link_part} — {hook[:room - 1].rstrip()}…"
    return None


def _split_entry_line(line: str) -> "tuple[str, str, str] | None":
    """`(link part, rel, hook)` of one linked entry line, or None for any other
    line (a generated save-state pointer or fold line included) -- THE index-line
    split, read by `_index_hook_records` and by the bug-199 repair's rewrite.

    Split at the LINK, not at the first em dash: titles contain " — "
    themselves ("Capture reasoning deliberately — extended-thinking is
    redacted"), so partitioning on the dash stole half the title into the
    hook and the next render shifted it again — a generator that was not
    idempotent on its own output. Caught on the real index, not in a
    fixture, because the fixture titles had no dashes (2026-09-16)."""
    if (not line.startswith("- [") or _SAVES_RE.match(line) or _FOLD_RE.match(line)
            or _CLASS_RE.match(line) or _route_class(line) is not None):
        # A class line is generated from the map: its lessons are no hook,
        # and an organised write would keep them as dead ones (`_dead_hooks`).
        return None
    head, sep, rest = line.partition("](")
    if not sep:
        return None
    rel, sep, tail = rest.partition(")")
    if not sep:
        return None
    hook = tail.lstrip()
    if hook.startswith("—"):
        hook = hook[1:]
    return f"{head}]({rel})", rel, hook.strip()


def _is_entry_line(line: str) -> bool:
    return line.startswith("- [") and "](" in line


def _link_refs(lines: list) -> set:
    """The link targets of an index's entry lines -- WHOLE links only. A line
    HEAD cut inside its link (`](feedback/feedback_cut_ins…`, no closing `)`)
    names no file, so it never counts as a memory "whose file is gone": the
    memory exists and the next render links it again (task 26.1 spec
    #fu-dropped; ch-bsd 26.1 r2, bug-193, 2026-11-09)."""
    refs = set()
    for ln in lines:
        if not _is_entry_line(ln):
            continue
        rel, sep, _ = ln.split("](", 1)[1].partition(")")
        # `x.md#slug` names x.md: a class line's anchor never makes the map's
        # file read as gone when a slug changes.
        rel = rel.split("#", 1)[0]
        if sep and rel and not rel.endswith("…"):
            refs.add(rel)
    return refs


def _parse_index_hooks(idx: Path) -> dict:
    """`{relative path: hook}` exactly as written in an existing index -- the
    `{rel: hook}` projection of `_index_hook_records`, never a second parser
    (ch-bsd 26.1 r3 #m-2, 2026-11-10: `_dead_hooks` and `load_hooks` read the
    index through two copies of one partition + dash-strip, free to drift)."""
    return {rel: hook for rel, (hook, _room) in _index_hook_records(idx).items()}


def _is_path_key(key: str) -> bool:
    """A sidecar / index key that names a FILE (the pre-ADR shape), as opposed
    to a memory id (task 26.1 AC-4) or a generated pointer (`impressions/`)."""
    return key.endswith(".md")


def _id_of_link(memdir: Path, rel: str) -> str:
    """The memory id a path-shaped hook key points at: the linked file's
    frontmatter `id` when it exists, else its stem -- MEMORY-RULES makes the id
    equal the stem, which is what lets a hook whose file has MOVED find the
    memory again (ADR-0005 #hooks)."""
    p = memdir / rel
    if p.is_file():
        try:
            fid = _frontmatter(p.read_text(errors="replace")).get("id")
        except OSError as exc:
            print(f"{INDEX_NAME}: {rel}: unreadable ({exc}); keying its hook by "
                  f"the file stem", file=sys.stderr)
            fid = None
        if fid:
            return fid
    return Path(rel).stem


def _with_id_aliases(memdir: Path, hooks: dict) -> dict:
    """Every path-keyed hook ALSO under the id its link points at. Path keys
    are kept as they are: a dead link's hook stays findable under its path."""
    out = dict(hooks)
    for k, v in hooks.items():
        if _is_path_key(k):
            out.setdefault(_id_of_link(memdir, k), v)
    return out


HOOKS_SIDECAR = ".memory_hooks.json"


class SidecarError(RuntimeError):
    """The hook sidecar exists but cannot be read or is not a JSON object."""


def _load_sidecar(memdir: Path) -> "tuple[bytes, dict] | None":
    """THE sidecar reader: `(raw bytes, parsed object)`, or None when there is
    no sidecar. RAISES `SidecarError` on an unreadable file, unparseable JSON,
    or a non-object. The render path (`_read_sidecar`) degrades on that with a
    named warning; the bug-195 repair refuses on it -- one parse, two policies
    (bug-195 / ch-bsd 26.1 r3 s-2, 2026-11-10)."""
    side = memdir / HOOKS_SIDECAR
    if not side.exists():
        return None
    try:
        raw = side.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise SidecarError(f"{side}: hook sidecar unreadable "
                           f"({type(exc).__name__}: {exc})") from exc
    if not isinstance(data, dict):
        raise SidecarError(f"{side}: hook sidecar is a JSON {type(data).__name__}, "
                           f"not an object")
    return raw, data


def _dump_sidecar(data: dict) -> str:
    """THE sidecar serialisation -- the bytes `save_hooks` has always written."""
    return json.dumps(data, indent=0, sort_keys=True, ensure_ascii=False)


def _sidecar_mode(side: Path) -> int:
    """The mode the sidecar write must leave: the existing file's permission
    bits, else what `write_text` would have created -- `0o666 & ~umask`. The
    umask has no read-only accessor before Python 3.15, so it is read by
    setting it and restoring it at once (ch-bsd bug-195 r1 m-1, 2026-11-10)."""
    try:
        return stat.S_IMODE(side.stat().st_mode)
    except FileNotFoundError:
        pass
    umask = os.umask(0o022)
    os.umask(umask)
    return 0o666 & ~umask


def _store_sidecar(memdir: Path, data: dict) -> None:
    """Write the sidecar atomically: a temp file in the memdir, then a rename,
    so a crash mid-write never leaves a half sidecar (bug-195 R3, 2026-11-10).
    RAISES on failure, after removing the temp file; callers decide whether
    that is a warning (`save_hooks`) or a refusal (the repair).

    The file keeps its mode (`_sidecar_mode`): `mkstemp` creates 0600 and the
    rename keeps it, so ccb9398 turned every save-state's sidecar owner-only
    where `write_text` had left 0644 (ch-bsd bug-195 r1 m-1, 2026-11-10)."""
    _atomic_write_text(memdir, HOOKS_SIDECAR, _dump_sidecar(data))


def _atomic_write_text(memdir: Path, name: str, text: str) -> None:
    """THE atomic memdir write: temp file beside the target, fsync, rename,
    the target's mode kept (`_sidecar_mode` reads any file's bits). Shared by
    the sidecar and the bug-199 repair's MEMORY.md rewrite (2026-11-10), so
    the index rewrite is no less crash-safe than the sidecar one. RAISES on
    failure, after removing the temp file.

    `memdir` is the target's directory (any directory: save-state passes
    `savestates/`). Every save-state write goes through here since bug-208
    (2026-12-07): `Path.write_text` truncates first, so a write that failed
    part-way (ENOSPC, EIO, EFBIG) left a truncated save-state, or a truncated
    MEMORY.md, with a fresh mtime that the walk then ranked newest. The temp is
    `.<name>.<random>.tmp`: hidden, and never `.md`, so neither the memory walk
    nor a `savestate_*.md` glob reads a temp a hard crash left behind."""
    target = memdir / name
    mode = _sidecar_mode(target)
    fd, tmp = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=memdir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fchmod(fh.fileno(), mode)
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def _read_sidecar(memdir: Path) -> dict:
    hooks: dict = {}
    try:
        loaded = _load_sidecar(memdir)
    except SidecarError as exc:
        print(f"{INDEX_NAME}: {exc}; folded entries may lose their curated hooks",
              file=sys.stderr)
        loaded = None
    if loaded is not None:
        hooks.update({str(k): str(v) for k, v in loaded[1].items()})
    return hooks


def load_hooks(memdir: Path) -> dict:
    """Curated hooks: the index PLUS the sidecar of hooks for folded entries.

    Without the sidecar the generator is not idempotent on its own output
    (bug-050). The index alone only shows entries it still lists, so a
    folded entry loses its curated hook, falls back to derived prose — usually
    LONGER — which grows the render and folds two more. Rendering the live
    index from itself moved the fold 56 -> 58 with no memory added, and
    `--check` read out of sync immediately after a successful write. Every
    save-state would have degraded the index a little further.

    DUAL reader, every dir, marker or not (task 26.1 AC-4, ADR-0005 #marker):
    a sidecar keyed by path (pre-ADR, and what an un-organised write still
    writes) and one keyed by memory id (an organised write) are both read, and
    every path key is also aliased to its id. A reader writes no file.

    Precedence, every dir (task 26.1 spec #fu-hooks; ch-bsd 26.1 r2, bug-193,
    2026-11-09 -- narrows the remedy GREEN's "an empty index hook never erases a
    curated hook"): the index hook replaces the sidecar value, because the
    index is what a human last edited -- EXCEPT where the index could not carry
    the hook (`_index_hook_wins`). A hook deleted from a line that had room
    for it is CLEARED, as at HEAD 61b3bde, so a marker-off dir keeps HEAD's
    hook-clear byte for byte (ADR-0005 #marker).
    """
    memdir = Path(memdir)
    side = _with_id_aliases(memdir, _read_sidecar(memdir))
    hooks = dict(side)
    moved: dict = {}       # the `{id: path}` map, built once, on the first dead link
    for rel, (hook, room) in _index_hook_records(memdir / INDEX_NAME).items():
        if not _is_path_key(rel):
            hooks[rel] = hook                  # a generated pointer (`impressions/`)
            continue
        mid, derived = _link_identity(memdir, rel, moved)
        # ONE decision per memory, written under both keys: `Entry` looks the
        # path up first, so a path key the sidecar never had (an organised,
        # id-keyed sidecar) must not let the cut win by the back door.
        # The existing value is the sidecar's, else the memory's DERIVED hook
        # (ch-bsd 26.1 r3 #m-1, 2026-11-10): with `cur` empty a cut of derived
        # prose won and `save_hooks` froze it into the sidecar as if curated --
        # how live refmatrix's sidecar came to hold 37 derived cuts (bug-195).
        cur = side.get(rel) or side.get(mid) or derived
        val = hook if _index_hook_wins(hook, cur, room) else cur
        hooks[rel] = val
        hooks[mid] = val
    return hooks


# Marks `load_hooks`' `{id: [rel]}` map as built (no stem contains a NUL).
_MOVED_BUILT = "\0built"


def _ids_on_disk(memdir: Path) -> dict:
    """`{id: [rel, ...]}` over `memory_layout.iter_memory_files` (THE walk), the
    id being the stem MEMORY-RULES requires it to equal. A list, so a stem two
    folders share is seen as ambiguous rather than resolved to either."""
    out: dict = {}
    for p in memory_layout.iter_memory_files(memdir):
        out.setdefault(p.stem, []).append(str(p.relative_to(memdir)))
    return out


def _link_identity(memdir: Path, rel: str, moved: "dict | None" = None) -> tuple:
    """`(memory id, derived hook)` of the file an index link names: the id as
    `_id_of_link` gives it, and `_first_prose` of the file.

    When the link's path is gone, the memory is looked up BY ID in `moved`
    (an `{id: [rel]}` map `load_hooks` builds once from the walk; task 26.3
    #inherit-261-r4, ch-bsd 26.1 r4 #m-1, 2026-11-10): a file moved into a type
    folder keeps its derived hook, so a HEAD cut of that prose on the stale
    line can never win and be frozen into the sidecar as if curated -- bug-195's
    shape by the move door. Only a link whose id is on disk NOWHERE (or in two
    places, which is said) has no derived value."""
    p = memdir / rel
    if not p.is_file() and moved is not None:
        if _MOVED_BUILT not in moved:
            moved.update(_ids_on_disk(memdir))
            moved[_MOVED_BUILT] = []
        stem = Path(rel).stem
        found = moved.get(stem) or []
        if len(found) == 1:
            return _link_identity(memdir, found[0])
        if len(found) > 1:
            print(f"{INDEX_NAME}: {rel}: the link's file is gone and id {stem!r} is at "
                  f"{len(found)} paths ({', '.join(found)}); no derived hook",
                  file=sys.stderr)
    if p.is_file():
        try:
            text = p.read_text(errors="replace")
        except OSError as exc:
            print(f"{INDEX_NAME}: {rel}: unreadable ({exc}); keying its hook by "
                  f"the file stem, no derived hook", file=sys.stderr)
            return Path(rel).stem, ""
        return _frontmatter(text).get("id") or Path(rel).stem, _first_prose(text)
    return Path(rel).stem, ""


def _index_hook_records(idx: Path) -> dict:
    """`{rel: (hook, room)}` for every linked entry line of an index -- THE
    index-line parser (`_parse_index_hooks` is its projection; ch-bsd 26.1 r3
    #m-2, 2026-11-10). `room` is the line's NUMERIC hook room, `MAX_LINE_CHARS
    - len(link part) - len(" — ")`, the same arithmetic `Entry.line` cuts with
    (ch-bsd 26.1 r3 #s-1: a yes/no "had room" could not tell a value the line
    carried whole from one it cut).

    Generated pointer lines are no hook source (ch-bsd 26.1 r3 #m-3): the
    save-state pointer (`_SAVES_RE`) links `savestate_X.md`, so its generated
    "session handoffs; ..." text won over savestate_X's curated hook (cliquedb
    lost one that way, pre-existing at 61b3bde); the fold line carries no link
    and is skipped by name all the same. The `impressions/` pointer is kept --
    `load_hooks` stores it under its own non-path key."""
    out: dict = {}
    if not idx.exists():
        return out
    for line in idx.read_text(errors="replace").splitlines():
        split = _split_entry_line(line)
        if split is None:
            continue
        link_part, rel, hook = split
        out[rel] = (hook, MAX_LINE_CHARS - len(link_part) - len(" — "))
    return out


def _index_hook_wins(hook: str, cur: str, room: int) -> bool:
    """Whether an index hook replaces the existing value `cur` -- the sidecar
    value, else the memory's derived hook (task 26.1 spec #fu-hooks; ch-bsd 26.1
    r2, bug-193, 2026-11-09; narrowed by ch-bsd 26.1 r3 #s-1, 2026-11-10). It
    does, except when the index line could not carry `cur`:

    (a) the hook is empty and the link alone left under 2 chars of room --
        `Entry.line` dropped the hook, so the empty read is the renderer's;
    (b) the hook is `prefix…`, the prefix a prefix of `cur`, AND `len(cur) >
        room` -- the renderer's cut (bug-193: taking it wrote the cut over the
        full text, 246 chars became 171 in two renders);
    (c) the hook is a bare `…` AND `len(cur) > room` (HEAD cuts that ended
        `.md)…`).

    On a line that HAD room for `cur`, a `prefix…` or `…` is the user's own
    shortening and replaces, as at HEAD 61b3bde -- r3's probe: c9a035e reverted
    "the curated hook…" to the full sidecar value and said nothing. A hand edit
    that is not a prefix of `cur` always replaces."""
    if not cur or hook == cur:
        return True
    cut = len(cur) > room
    if hook == "…":
        return not cut
    if hook.endswith("…") and cur.startswith(hook[:-1].rstrip()):
        return not cut
    if not hook and room < 2:
        return False
    return True


def save_hooks(memdir: Path, entries: list, *, dead: "dict | None" = None) -> None:
    """Persist every entry's hook, listed or folded, so curation survives a
    fold. Written on the same call that rewrites the index.

    Un-organised dir (no `.memory-layout`): HEAD's path-keyed sidecar, byte for
    byte -- its write is what keeps bug-050's fold idempotent there (r3 s1).
    Organised dir: keyed by memory id, so a move never loses a hook, plus every
    `dead` hook kept under the key it was found under (task 26.1 AC-4)."""
    memdir = Path(memdir)
    data = _hooks_data(memdir, entries, dead=dead)
    try:
        _store_sidecar(memdir, data)
    except Exception as exc:  # noqa: BLE001 — named, never mute
        print(f"{INDEX_NAME}: could not write hook sidecar "
              f"({type(exc).__name__}: {exc}); folded entries will lose their "
              f"curated hooks on the next render", file=sys.stderr)


def _hooks_data(memdir: Path, entries: list, *, dead: "dict | None" = None) -> dict:
    """The sidecar's content: id-keyed plus the dead hooks in an organised dir, HEAD's
    path-keyed map in any other (`save_hooks`; the organised triple write, task 26.7 R8)."""
    if memory_layout.is_organised(memdir):
        data = dict(dead or {})
        data.update({e.id: e.hook for e in entries if e.hook})
        return data
    return {e.rel: e.hook for e in entries if e.hook}


def _dead_hooks(memdir: Path, entries: list) -> dict:
    """Curated hooks (sidecar or index) that point at NO current memory.

    A path key is alive when it names a current file or the id its link
    points at is a current memory's id (a moved file); an id key is alive when
    a current memory carries that id. Anything else is dead -- and KEPT under
    the key it was found under, never silently discarded (task 26.1 AC-4: a
    file that is gone right now may come back, and the hook is hand-written)."""
    rels = {e.rel for e in entries}
    ids = {e.id for e in entries}
    raw = _read_sidecar(memdir)
    raw.update(_parse_index_hooks(memdir / INDEX_NAME))
    dead: dict = {}
    for k, v in raw.items():
        if not v or k.endswith("/"):          # a generated pointer's hook
            continue
        if _is_path_key(k):
            if k in rels or _id_of_link(memdir, k) in ids:
                continue
        elif k in ids:
            continue
        dead[k] = v
    return dead


def collect(memdir: Path) -> list:
    """Every memory in the dir, through THE walk (`memory_layout.iter_memory_files`).

    Ungated, every dir (task 26.1 AC-3, ADR-0005 #marker r4 s1): the old
    `*.md` + `impressions/*.md` glob saw 4 of viascope's ~146 memories, and
    gating the walk would have kept that wipe. On a dir flat except for
    `impressions/` it yields what the glob did, in the same order."""
    memdir = Path(memdir)
    hooks = load_hooks(memdir)
    return [Entry(p, memdir, hooks) for p in memory_layout.iter_memory_files(memdir)]


def _prose_lines(lines: list) -> list:
    """Hand-written prose of an index (ORGANISED path only): every non-blank
    line that is not entry-shaped, a fold line, or the carried block's own
    header (task 26.1 AC-5). Verbatim, in order.

    Entry-shaped means it starts `- [`, link or no link (AC-5 amended
    2026-11-09, ch-bsd 26.1 #b-1, bug-192): HEAD's 200-char cut left link-less
    `- [Long title…` lines in live indexes (cliquedb: 8), and reading those as
    prose carried them and re-rendered the same entry every pass. They are
    dropped here and the memory is rendered again WITH its link."""
    return [ln for ln in lines
            if ln.strip() and ln.strip() != CARRY_HEAD
            and not ln.startswith("- [") and not _FOLD_RE.match(ln)
            and _route_class(ln) is None and not _NOTE_RE.match(ln)]


def _carried_block(prose: list) -> str:
    """The block an organised index starts with. Empty when there is no prose,
    so a prose-free organised index carries no empty header."""
    if not prose:
        return ""
    return "\n".join([CARRY_HEAD, *prose]) + "\n\n"


def _index_lines(memdir: Path) -> list:
    idx = memdir / INDEX_NAME
    return idx.read_text(errors="replace").splitlines() if idx.exists() else []


class ClassMapError(ValueError):
    """A class map exists but cannot be read as one."""


def _norm_gist(raw: str) -> str:
    """A lesson's gist as a class line carries it: a `;` becomes `,`, so the rendered
    `gist (id); gist (id)` hook splits back into its lessons (`named_ids`), and a trailing
    `…` / `...` is dropped, so on a rendered line the marker only ever means "cut by the
    renderer" (the user, 2026-11-25). One rule for a map gist and a feedback memory's hook
    (task 26.10 D2, Q188)."""
    return re.sub(r"\s*(…|\.\.\.)+$", "", raw.strip().replace(";", ","))


def _read_class_map(memdir: Path, kind: str) -> "list | None":
    """`[(title, slug, [(target, gist), ...]), ...]` in the map's order, or None
    when there is no map for `kind` (a row of `CLASS_MAPS`). RAISES `ClassMapError` naming
    the line.

    The shape (MEMORY-RULES GMD, one H2 per class): `## <title> {#<slug>}`,
    then every lesson of the class in rank order, `- [[<id>]] — <gist>` or
    `- [[<id>#<anchor>]] — <gist>` (the feedback map carries no gist: a feedback lesson
    shows its memory's hook, task 26.10 Q188). Other prose and `rel:` lines are the
    curator's and are skipped. The gist is normalised by `_norm_gist`."""
    p = memdir / CLASS_MAPS[kind].rel
    if not p.is_file():
        return None
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise ClassMapError(f"unreadable ({type(exc).__name__}: {exc})") from exc
    start = 0
    if lines and lines[0].strip() == "---":
        close = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if close is None:
            raise ClassMapError("its frontmatter is never closed")
        start = close + 1
    classes: list = []
    for n in range(start, len(lines)):
        ln = lines[n].rstrip()
        if ln.startswith("## "):
            m = _CLASS_HEAD_RE.match(ln)
            if not m:
                raise ClassMapError(f"line {n + 1}: a class heading is "
                                    f"'## <title> {{#<slug>}}', got {ln!r}")
            if any(slug == m.group(2) for _t, slug, _l in classes):
                raise ClassMapError(f"line {n + 1}: duplicate class slug {m.group(2)!r}")
            classes.append((m.group(1).strip(), m.group(2), []))
        elif ln.startswith("- "):
            if not classes:
                raise ClassMapError(f"line {n + 1}: a lesson before the first class heading")
            m = _LESSON_RE.match(ln)
            if not m:
                raise ClassMapError(f"line {n + 1}: not a lesson ('- [[<id>]] — <gist>' or "
                                    f"'- [[<id>#<anchor>]] — <gist>'): {ln!r}")
            classes[-1][2].append((m.group(1) + (m.group(2) or ""), _norm_gist(m.group(3) or "")))
    if not classes:
        raise ClassMapError("no class sections ('## <title> {#<slug>}')")
    return classes


def _class_map(memdir: Path, kind: str, *, reasons: "dict | None" = None) -> "list | None":
    """The map of `kind`, or None. An unparseable map falls back (`ClassMap.fallback`) and
    says why ONCE on stderr -- a curation slip must not empty the index, and must not be
    silent (CLAUDE.md #no-silent-failures). The reason is also put in `reasons[kind]`, for
    the index's own note line (D5: stderr on the hook path reaches no one, 0904-CF1)."""
    try:
        return _read_class_map(memdir, kind)
    except ClassMapError as exc:
        spec = CLASS_MAPS[kind]
        print(f"{INDEX_NAME}: {spec.rel}: {exc}; rendering {spec.fallback} instead",
              file=sys.stderr)
        if reasons is not None:
            reasons[kind] = str(exc)
        return None


def _say_stale_lessons(spec: ClassMap, classes: list, ids: set) -> None:
    """One stderr line naming every lesson in the map whose id (anchor off)
    is no memory on disk, shown on a line or not. The lesson still renders --
    the curator's map is not rewritten behind their back -- but a pointer to
    nothing is never silent (CLAUDE.md #no-silent-failures; lead, 2026-11-25)."""
    stale = []
    for _t, _s, lessons in classes:
        for target, _g in lessons:
            base = target.split("#", 1)[0]
            if base not in ids and base not in stale:
                stale.append(base)
    if stale:
        print(f"{INDEX_NAME}: {spec.rel}: {len(stale)} lesson id(s) name no memory "
              f"file: {', '.join(stale)}", file=sys.stderr)


def _short_id(spec: ClassMap, target: str) -> str:
    return target[len(spec.prefix):] if target.startswith(spec.prefix) else target


def _cut_gist(gist: str, width: int) -> str:
    """`gist` whole when it fits `width`; else cut after its last whole word that
    leaves room for `…`, the marker that says the renderer cut it. A first word
    longer than the room is cut inside the word rather than lost."""
    if len(gist) <= width:
        return gist
    if width < 2:
        return ""
    room = width - 1
    head = gist[:room]
    if gist[room] != " " and " " in head:
        head = head.rsplit(" ", 1)[0]
    head = head.rstrip(" ,;:-—")
    return (head or gist[:room]) + "…"


def _lesson_item(spec: ClassMap, target: str, gist: str, width: int) -> str:
    cut = _cut_gist(gist, width)
    sid = _short_id(spec, target)
    return f"{cut} ({sid})" if cut else f"({sid})"


def _class_line(spec: ClassMap, title: str, slug: str, lessons: list, *,
                cap: "int | None" = None, keep: "int | None" = None) -> "tuple[str, int]":
    """`(line, lessons shown)` under CLASS_LINE_CHARS, in the amended order:
    the first `keep` lessons (all by default), every gist cut to the widest
    common width (at most `cap`) that fits, never below CLASS_GIST_FLOOR; only
    when the floor does not fit is the lowest-ranked lesson dropped, and the
    line says `(+N more)`. A lone lesson may go below the floor, down to its id
    alone, before it is dropped. The class line itself always renders."""
    link = f"- [{spec.label}: {title}]({spec.rel}#{slug})"
    total = len(lessons)
    n = total if keep is None else min(keep, total)
    while n > 0:
        shown = lessons[:n]
        more = f" (+{total - n} more)" if n < total else ""

        def line(width: int) -> str:
            return (f"{link} — " + "; ".join(_lesson_item(spec, t, g, width) for t, g in shown)
                    + more)

        hi = max(len(g) for _t, g in shown)
        if cap is not None:
            hi = min(hi, cap)
        lo = min(hi, CLASS_GIST_FLOOR if n > 1 else 0)
        if len(line(lo)) <= CLASS_LINE_CHARS:
            while lo < hi:                     # the widest width that fits
                mid = (lo + hi + 1) // 2
                if len(line(mid)) <= CLASS_LINE_CHARS:
                    lo = mid
                else:
                    hi = mid - 1
            return line(lo), n
        n -= 1
    return link + (f" (+{total} more)" if total else ""), 0


class ClassSet(NamedTuple):
    """The class lines of one kind in one render (task 26.10 D3): its `CLASS_MAPS` row, the
    classes with the lessons that get a line (a no-line memory's lesson left out, a feedback
    lesson's gist its memory's hook), and `classified`, the ids of the feedback memories the
    class lines stand for (they keep no line of their own)."""
    kind: str
    spec: ClassMap
    classes: list
    classified: frozenset


def _class_lines(cset: ClassSet, cap: "int | None", drop: int) -> "tuple[list, list]":
    """`(lines, ids shown)`: every class line with gists cut to `cap`, after `drop` more
    lessons are removed under the char budget: one at a time from the class showing the
    most (ties: the later class), so a lower rank always goes first, and no class line
    goes."""
    classes = cset.classes
    fitted = [_class_line(cset.spec, t, s, ls, cap=cap)[1] for t, s, ls in classes]
    for _ in range(min(drop, sum(fitted))):
        top = max(fitted)
        i = max(j for j, k in enumerate(fitted) if k == top)
        fitted[i] -= 1
    lines: list = []
    shown: list = []
    for (t, s, ls), k in zip(classes, fitted):
        line, n = _class_line(cset.spec, t, s, ls, cap=cap, keep=k)
        lines.append(line)
        shown.extend(target.split("#", 1)[0] for target, _g in ls[:n])
    return lines, shown


def _give_class_lines(sets: list, assemble, fits) -> str:
    """The render's last resort, once folding has run out (task 26.10 D3): the class lines
    give, one kind at a time in `CLASS_MAPS` order (impressions first, then feedback), each
    the existing way -- every gist cut to one common width (the widest that fits, down to the
    floor), then lessons dropped, lowest rank first. `assemble(states)` renders with
    `{kind: (cap, drop)}`; `fits(text)` judges it."""
    states: dict = {}
    text = assemble(states)
    for cset in sets:
        widest = max((len(g) for _t, _s, ls in cset.classes for _i, g in ls), default=0)
        lo, hi = CLASS_GIST_FLOOR, max(CLASS_GIST_FLOOR, widest)
        if fits(assemble({**states, cset.kind: (lo, 0)})):
            while lo < hi:                     # the widest width that fits
                mid = (lo + hi + 1) // 2
                if fits(assemble({**states, cset.kind: (mid, 0)})):
                    lo = mid
                else:
                    hi = mid - 1
            return assemble({**states, cset.kind: (lo, 0)})
        droppable = sum(_class_line(cset.spec, t, s, ls, cap=lo)[1] for t, s, ls in cset.classes)
        drop = 0
        states[cset.kind] = (lo, 0)
        text = assemble(states)
        while not fits(text) and drop < droppable:
            drop += 1
            states[cset.kind] = (lo, drop)
            text = assemble(states)
        if fits(text):
            return text
    return text


class Finding(NamedTuple):
    """One thing wrong with a class map (D4): `text` for `--check` and the write's report,
    `short` for the index's note line."""
    text: str
    short: str


def _canon(entries: list) -> dict:
    """`{id or file stem: id}` over `entries`: a lesson names a memory by either."""
    out = {}
    for e in entries:
        out[e.path.stem] = e.id
        out[e.id] = e.id
    return out


def _map_findings(kind: str, classes: "list | None", err: str, entries: list,
                  successors: "dict | None", *, marked: bool = False) -> list:
    """The findings of `kind`'s map (D4), none when it is sound, in this order: an unreadable
    map; for a marked dir (`marked`) with feedback memories, a missing feedback map; a feedback
    memory in no class or in two; a lesson naming no memory file or a memory that is not
    feedback; a successor ranked below the rule it amends or supersedes in its own class (only
    with `successors`; across classes no rank rule applies, Q195). The impression map is a
    curated top, not every impression: it is judged on readability and on a lesson naming no
    memory file, which `_say_stale_lessons` also says on stderr as before.

    CF1 (0904-CF1, bug-497, L458; spec D5): the stale impression lesson and the missing feedback
    map of a marked dir are findings here, so the index's note line (the one surface every
    session loads; stderr on the hook path reaches no one) and `--check` read the one judge."""
    spec = CLASS_MAPS[kind]
    if err:
        return [Finding(f"{spec.rel}: unreadable ({err}); rendering {spec.fallback} instead",
                        f"unreadable ({err})")]
    if kind == "impression" and classes is not None:
        canon = _canon(entries)
        stale: list = []
        for _t, _s, lessons in classes:
            for target, _g in lessons:
                base = target.split("#", 1)[0]
                if base not in canon and base not in stale:
                    stale.append(base)
        return [Finding(f"{spec.rel}: lesson {base} names no memory file",
                        f"{_short_id(spec, base)} names no memory") for base in stale]
    if kind != "feedback":
        return []
    if classes is None:
        n = sum(1 for e in entries if e.kind == kind)
        if marked and n:
            return [Finding(f"{spec.rel}: missing; a marked dir with {n} feedback memories "
                            f"needs its feedback class map",
                            f"missing ({n} feedback memories)")]
        return []
    canon = _canon(entries)
    ent = {e.id: e for e in entries}
    feedback = sorted(e.id for e in entries if e.kind == kind)
    where: dict = {}
    for ci, (_t, slug, lessons) in enumerate(classes):
        for target, _g in lessons:
            base = target.split("#", 1)[0]
            where.setdefault(canon.get(base, base), []).append((ci, slug))
    out: list = []
    for mid in feedback:
        at = sorted({slug for _ci, slug in where.get(mid, [])})
        n = len(where.get(mid, []))
        sid = _short_id(spec, mid)
        if n == 0:
            out.append(Finding(f"{mid}: in no class of {spec.rel}", f"{sid} in no class"))
        elif n > 1:
            out.append(Finding(f"{mid}: in {n} classes of {spec.rel} ({', '.join(at)})",
                               f"{sid} in {n} classes"))
    for mid in sorted(where):
        e = ent.get(mid)
        if e is None:
            out.append(Finding(f"{spec.rel}: lesson {mid} names no memory file",
                               f"{_short_id(spec, mid)} names no memory"))
        elif e.kind != kind:
            out.append(Finding(f"{spec.rel}: lesson {mid} is not a feedback memory "
                               f"({e.mtype})", f"{_short_id(spec, mid)} is not feedback"))
    for tgt in sorted(successors or {}):
        for src in sorted(successors[tgt]):
            for ci, (_t, slug, lessons) in enumerate(classes):
                ids = [canon.get(t.split("#", 1)[0], t.split("#", 1)[0]) for t, _g in lessons]
                if tgt in ids and src in ids and ids.index(src) > ids.index(tgt):
                    out.append(Finding(
                        f"{src} is ranked below {tgt} in class {slug} of {spec.rel}; a "
                        f"successor ranks above the rule it amends or supersedes",
                        f"{_short_id(spec, src)} ranked below {_short_id(spec, tgt)}"))
    return out


def _note_of(spec: ClassMap, findings: list) -> str:
    """D4's note: ONE `- index note:` line per map with findings, at most CLASS_LINE_CHARS:
    the map's path, the count, the findings that fit (`(+N more)` for the rest). The index is
    the one surface every session loads; stderr on the hook path reaches no one (0904-CF1)."""
    n = len(findings)
    head = (f"- index note: {spec.rel}: {n} finding{'' if n == 1 else 's'}: ")
    shorts = [f.short for f in findings]
    for k in range(n, 0, -1):
        more = f" (+{n - k} more)" if k < n else ""
        line = head + "; ".join(shorts[:k]) + more
        if len(line) <= CLASS_LINE_CHARS:
            return line
    more = f" (+{n - 1} more)" if n > 1 else ""
    room = CLASS_LINE_CHARS - len(head) - len(more) - 1
    return head + shorts[0][:max(0, room)] + "…" + more


def _class_sets(memdir: Path, entries: list, by: dict, no_line: dict, *,
                successors: "dict | None" = None) -> "tuple[list, list, set]":
    """`(sets, notes, mapped)` of one render (task 26.10 D3-D5): a `ClassSet` for every kind
    whose map reads (impressions: only when an impression keeps a line; feedback: whenever a
    feedback memory is on disk), the note lines of the maps with findings, and `mapped`, the
    kinds whose map file exists -- readable or not, it ends the feedback fold (D5: own lines,
    none folded). A no-line memory's lesson is on no class line (ADR 0007; both kinds)."""
    sets: list = []
    notes: list = []
    mapped: set = set()
    reasons: dict = {}
    canon = _canon(entries)
    ids = {e.id for e in entries} | {e.path.stem for e in entries}
    for kind, spec in CLASS_MAPS.items():
        if not (by.get(kind) if kind == "impression"
                else any(e.kind == kind for e in entries)):
            continue
        if (memdir / spec.rel).is_file():
            mapped.add(kind)
        classes = _class_map(memdir, kind, reasons=reasons)
        findings = _map_findings(kind, classes, reasons.get(kind, ""), entries, successors,
                                 marked=memory_layout.is_organised(memdir))
        if findings:
            notes.append(_note_of(spec, findings))
        if classes is None:
            continue
        if kind == "impression":
            _say_stale_lessons(spec, classes, ids)
        hooks = {e.id: e.hook for e in entries if e.kind == kind} if kind == "feedback" else {}
        built: list = []
        classified: set = set()
        for title, slug, lessons in classes:
            items: list = []
            for target, gist in lessons:
                mid = canon.get(target.split("#", 1)[0])
                if kind == "feedback":
                    if mid not in hooks:
                        continue            # no feedback memory by that name: a finding
                    classified.add(mid)
                    gist = _norm_gist(hooks[mid])
                if mid in no_line:
                    continue
                items.append((target, gist))
            built.append((title, slug, items))
        sets.append(ClassSet(kind, spec, built, frozenset(classified)))
    return sets, notes, mapped


def _render_entries(memdir: Path, entries: list, *, max_lines: int, max_chars: int) -> str:
    by = {}
    for e in entries:
        by.setdefault(e.kind, []).append(e)

    # Rule 2's impressions pointer, by class when the curated map reads; task 26.10: the
    # feedback memories the feedback map classes become one line per class too (no age fold).
    imps = by.get("impression", [])
    sets, notes, mapped = _class_sets(memdir, entries, by, {})
    cset = {c.kind: c for c in sets}
    hidden_maps = {c.spec.rel for c in sets}
    classified = cset["feedback"].classified if "feedback" in cset else frozenset()

    # The own lines: an unclassified feedback memory keeps its line and never folds (Q191).
    own: list = []
    for kind in ("feedback", "reference", "project"):
        # With the class lines, the map is reached through them.
        own.extend(e.line() for e in by.get(kind, [])
                   if e.rel not in hidden_maps and not (kind == "feedback" and e.id in classified))

    saves = by.get("savestate", [])
    saves_line = ""
    if saves:
        # ADR-0005 #newest: the ONE ordering (`updated` date, then mtime;
        # never `created`), shared with recall-state (task 26.1 AC-1), in
        # EVERY dir (task 26.3 #rd-one-newest, 2026-11-10). Un-organised dirs
        # used HEAD's (created, mtime) here while recall-state took the newest
        # mtime: two answers to "newest" -- the defect. The flat pointer
        # changing is the named exception to 26.1 AC-9's byte-identity.
        first = memory_layout.sort_savestates([e.path for e in saves])[0]
        newest = next(e for e in saves if e.path == first)
        saves_line = (f"- [Save-states ({len(saves)}), newest {newest.path.stem}]"
                      f"({newest.rel}) — session handoffs; `rmx recall-state` reads the newest")

    def body_lines(states: dict) -> list:
        """The index lines before folding: the feedback class lines, then the own lines
        (feedback, reference, project), then Rule 2's pointer classes."""
        out: list = []
        if "feedback" in cset:
            out.extend(_class_lines(cset["feedback"], *states.get("feedback", (None, 0)))[0])
        out.extend(own)
        if "impression" in cset:
            out.extend(_class_lines(cset["impression"], *states.get("impression", (None, 0)))[0])
        elif imps:
            out.append(
                f"- [ch-bsd impressions ({len(imps)})](impressions/) — cross-run audit "
                f"memories; full ledger in `workflow/bullshit/IMPRESSIONS.md`")
        if saves_line:
            out.append(saves_line)
        return out

    # Rule 3: fold the oldest project notes, never feedback, and say the count.
    #
    # Two budgets, and the CHARACTER one is the one that decides whether the
    # tail is readable at all (bug-045). Folding is driven by both: take the
    # larger of what the line cap needs and what the char cap needs, then
    # verify the rendered result actually fits instead of assuming the
    # arithmetic did -- the fold line itself has a length, and so does every
    # line that survives.
    projects = sorted(by.get("project", []), key=lambda e: e.mtime)

    def _assemble(fold_n: int, states: "dict | None" = None) -> str:
        body = body_lines(states or {})
        if fold_n > 0:
            fold = projects[:fold_n]
            folded = {e.rel for e in fold}
            body = [l for l in body
                    if not any(f"]({rel})" in l for rel in folded)]
            body.append(
                f"- {len(fold)} older project memories folded — `rmx memory list` or "
                f"`rmx memory search <term>` reaches them; nothing was deleted")
        return "\n".join(body + notes) + "\n"

    n_lines = len(body_lines({})) + len(notes)
    need = n_lines - max_lines + 1 if n_lines > max_lines else 0
    text = _assemble(need)
    # Grow the fold until the rendered text fits the char budget. Bounded by
    # the number of foldable entries: when they run out the index is as small
    # as folding can make it, and `write()` says so rather than pretending.
    while len(text) > max_chars and need < len(projects):
        # Estimate the shortfall in entries rather than stepping one at a time:
        # a 400-entry index would otherwise re-render 250 times.
        over = len(text) - max_chars
        mean = max(1, (len(text) // max(1, n_lines)))
        need = min(len(projects), need + max(1, over // mean))
        text = _assemble(need)
    # Only when folding has run out do the class lines give: impressions first, then
    # feedback, each by cutting every gist to one common width (the widest that fits, down to
    # the floor), then dropping lessons, lowest rank first. Projects fold first: the live index
    # is already folded to fit (183 notes, 2026-11-25), so cutting lessons first
    # would strip every class line whenever there is char pressure.
    if sets and len(text) > max_chars:
        text = _give_class_lines(sets, lambda st: _assemble(need, st),
                                 lambda t: len(t) <= max_chars)
    return text


def _render_organised(memdir: Path, entries: list, prose: list, *, max_lines: int,
                      max_chars: int) -> str:
    """The layout-1 renderer (ADR-0005 #hooks, task 26.1 AC-5): the carried
    prose block first, then the entries under what the block leaves of BOTH
    budgets -- the prose's characters count against `MAX_INDEX_CHARS`."""
    block = _carried_block(prose)
    return block + _render_entries(
        memdir, entries,
        max_lines=max(1, max_lines - block.count("\n")),
        max_chars=max_chars - len(block))


# ---- task 26.7: plan-19's 19.3 render (ADR 0007 #memory-index first, L372) ----------------
#
# Why (2026-11-30): MEMORY.md passed Claude Code's load limit three times (bug-042, bug-045,
# bug-398) because feedback never folded; the class was named 0900-r1-S2 / Q143 and ruled L372.
# In a dir with the layout marker (AC-D) the index is now: a memory superseded by another (an
# inbound `supersedes` edge whose head is on disk) or encoded as a unit (`rel: encoded-as`) has
# NO line (ADR 0007 #memory-index); then one block per LIVE compiled subject whose line prints a
# command returning every member; value order from a score SNAPSHOT (R7); a fold by value in
# tiers -- rest, then curated-inbound, then feedback LAST -- where every folded memory is behind
# a printed command that returns it (R4); and the index triple written under one lock (R8).
# The graph input (subjects, the no-line set, the curated-inbound set) comes from the store, read
# by `graph_from_store`: over the replica by the daemon's `memory_index_graph` op (save-state),
# over the WRITER store in-daemon after the bridge's last memory write (19.3 R5, bsd-267-early
# B1). Scores are 19.3 R7's virtual scores until 19.2 lands.

SCORES_SIDECAR = ".memory_scores.json"
LOCK_NAME = ".memory_index.lock"

# 19.2 R7 defaults (d9e): every memory at `base`; feedback, user-asserted (`user`,
# `guardrail`) and `rel:`-anchored memories at `asserted_floor`.
SCORE_BASE = 0.25
SCORE_ASSERTED_FLOOR = 1.0
_USER_ASSERTED = ("user", "guardrail")

# 19.3 R3 (d8b): the fold order, first to last.
FOLD_TIERS = ("rest", "curated-inbound", "feedback")
# A curated memory is the source that makes its target curated-inbound; save-states and
# impressions are not curated sources (19.3 R3).
CURATED_SOURCE_TYPES = frozenset({"feedback", "project", "reference"})
# The GMD `rel:` verbs a curated memory states (the GMD primer's vocabulary plus the memory
# verbs of MEMORY-RULES). Structural linkages (`mentions`, `defines`, ...) are not `rel:` edges.
# Not the supersede verb: its target has no line, so its tier never matters, and this module
# never maps that edge itself (L372; `SupersedeView` does).
REL_VERBS = ("amends", "implements", "realizes", "derives-from", "evidence-for",
             "depends-on", "contradicts", "defined-in", "part-of", "motivates", "catalogs",
             "specifies", "specified-by", "reinforces", "recalls", "related-to", "supports",
             "instance-of", "example-of", "solves")

# The lock wait of a write with no caller budget (R8). save-state passes what its deadline
# leaves (bsd-267-early B3). `RMX_MEMORY_INDEX_LOCK_S` is the test-sized knob.
DEFAULT_LOCK_TIMEOUT_S = float(os.environ.get("RMX_MEMORY_INDEX_LOCK_S") or 10.0)
# The subject line shows this many top member hooks before its command.
SUBJECT_HOOK_ITEMS = 2

SUBJECT_CMD = "rmx memory recall --subject {slug} --k {n}"
TYPE_CMD = "rmx memory list --type {mtype} --limit {n}"

# THE table of generated route lines (bsd-267-early B6): every line the 19.3 render prints that
# stands for memories it does not link one by one. `check_reach` runs the `cmd` of each; the
# prose reader and the hook parser skip every one of them.
ROUTES = {
    "subject": re.compile(
        r"^- \*\*(?P<label>.+?)\*\* \((?P<n>\d+) memories\)(?:: .*)? — "
        r"(?P<cmd>rmx memory recall --subject (?P<slug>\S+) --k (?P<k>\d+))$"),
    "type-fold": re.compile(
        r"^- (?P<n>\d+) (?P<mtype>\S+) memories folded — "
        r"(?P<cmd>rmx memory list --type (?P<type>\S+) --limit (?P<k>\d+))$"),
    # The save-states pointer is HEAD's line byte for byte (26.3 AC-5): it links the newest;
    # the others are reached by their type route, a `type-fold` line. It runs no command.
    "savestates": re.compile(
        r"^- \[Save-states \((?P<n>\d+)\), newest [^\]]*\]\([^)]*\) — "
        r"session handoffs; `rmx recall-state` reads the newest$"),
    "impressions": re.compile(
        r"^- \[ch-bsd impressions \((?P<n>\d+)\)\]\(impressions/\) — "
        r"(?P<cmd>rmx memory list --type (?P<type>\S+) --limit (?P<k>\d+))$"),
}
_NOTE_RE = re.compile(r"^- index note: ")


def _route_class(line: str) -> "str | None":
    """The ROUTES class a line belongs to, or None."""
    for name, rx in ROUTES.items():
        if rx.match(line):
            return name
    return None


def _quant(x: float) -> float:
    """3 significant digits (19.3 R7), so a snapshot does not churn on float noise."""
    return float(f"{float(x):.3g}")


def _virtual_scores(entries: list) -> dict:
    """19.3 R7's virtual score of every entry, from the files alone: `asserted_floor` for
    feedback, user-asserted and `rel:`-anchored memories (carries a `rel:` or is the target of
    one), `base` for the rest."""
    targets = {t for e in entries for t in e.rel_targets}
    out = {}
    for e in entries:
        asserted = (e.kind == "feedback" or e.mtype.startswith(_USER_ASSERTED)
                    or bool(e.rel_targets) or e.id in targets)
        out[e.id] = SCORE_ASSERTED_FLOOR if asserted else SCORE_BASE
    return out


def _virtual_graph() -> dict:
    return {"source": "virtual", "subjects": [], "no_line": {}, "heads": {}, "inbound": [],
            "type_counts": {}, "ids": {}, "mtypes": {}, "scores": {}}


def _type_routable(e: Entry, graph: dict) -> bool:
    """Whether `rmx memory list --type <e.mtype>` can return `e` (19.3 R4). With store facts in
    the graph, only when the store holds the memory under that type: on the live copy two
    memories were folded behind routes that could not return them -- one never bridged, one
    stored as `curated` while its file says `reference` (task 26.7 AC-S1, 2026-11-30). Without
    store facts (no snapshot yet) the route is assumed, as the virtual render must."""
    known = graph.get("mtypes")
    if not known:
        return True
    return e.mtype in (known.get(e.id) or [])


def _read_snapshot(memdir: Path) -> "dict | None":
    """The last score snapshot, or None when there is none. An unreadable one is SAID and
    treated as none (the render falls back to virtual scores, never crashes save-state)."""
    p = Path(memdir) / SCORES_SIDECAR
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"{INDEX_NAME}: {p}: score snapshot unreadable ({type(exc).__name__}: {exc}); "
              f"rendering with virtual scores", file=sys.stderr)
        return None
    if not isinstance(data, dict):
        print(f"{INDEX_NAME}: {p}: score snapshot is a JSON {type(data).__name__}, not an "
              f"object; rendering with virtual scores", file=sys.stderr)
        return None
    return data


def _no_line(graph: dict, disk: dict) -> dict:
    """`{memory id: reason}` of the on-disk memories that get no index line (ADR 0007
    #memory-index). A superseded memory is exempt only when one of its heads is a memory on
    disk; with no live head on disk it keeps its line (bsd-267-early M3), so it can never
    vanish from the index and from every route at once."""
    heads = graph.get("heads") or {}
    out = {}
    for mid, reason in (graph.get("no_line") or {}).items():
        if mid not in disk:
            continue
        hs = heads.get(mid)
        if hs is not None and not any(h in disk for h in hs):
            continue
        out[mid] = str(reason)
    return out


def _scores(graph: dict, entries: list) -> dict:
    """Every entry's score: the snapshot's, else its virtual score -- a memory written after
    the last snapshot renders at its R7 virtual score, never dropped (bsd-267-early S2)."""
    given = graph.get("scores") or {}
    virt = _virtual_scores(entries)
    return {e.id: _quant(given[e.id]) if e.id in given else virt[e.id] for e in entries}


def _tier(e: Entry, inbound: set) -> str:
    if e.kind == "feedback":
        return "feedback"
    return "curated-inbound" if e.id in inbound else "rest"


def _note_line(graph: dict) -> str:
    """The one-line note of a render that did not get a fresh daemon graph (19.3 R7). It names
    the snapshot by its DATE, never its age: the render must not read the clock (AC-5)."""
    src = graph.get("source")
    if src == "snapshot":
        day = time.strftime("%Y-%m-%d", time.gmtime(float(graph.get("t_snap") or 0)))
        return (f"- index note: no daemon graph at the last write; subjects and scores are "
                f"the snapshot of {day}")
    if src == "virtual":
        return "- index note: no score snapshot yet; virtual scores from the files, no subjects"
    return ""


def _subject_line(subj: dict, members: list, n: int) -> str:
    """`- **<label>** (<n> memories): <top hooks …> — rmx memory recall --subject <slug> --k
    <n>` (19.3 R1). The command is never cut; the hooks take what the line has left."""
    label = " ".join(str(subj.get("label") or subj["slug"]).split()).replace("**", "*")
    head = f"- **{label}** ({n} memories)"
    tail = " — " + SUBJECT_CMD.format(slug=subj["slug"], n=n)
    room = MAX_LINE_CHARS - len(head) - len(": ") - len(tail)
    gist = "; ".join(e.hook for e in members[:SUBJECT_HOOK_ITEMS] if e.hook)
    if gist and room >= 12:
        if len(gist) > room:
            gist = gist[:room - 1].rstrip(" ;,") + "…"
        return f"{head}: {gist}{tail}"
    return head + tail


def _render_tiered(memdir: Path, entries: list, prose: list, graph: dict, *,
                   max_lines: int, max_chars: int) -> str:
    """The 19.3 render of an organised dir: the carried prose block (26.1 AC-5), then the body
    under what the block leaves of both budgets."""
    block = _carried_block(prose)
    return block + _tiered_body(memdir, entries, graph,
                                max_lines=max(1, max_lines - block.count("\n")),
                                max_chars=max_chars - len(block))


def _tiered_body(memdir: Path, entries: list, graph: dict, *, max_lines: int,
                 max_chars: int) -> str:
    disk = {e.id: e for e in entries}
    no_line = _no_line(graph, disk)
    scores = _scores(graph, entries)
    inbound = set(graph.get("inbound") or [])
    by: dict = {}
    for e in entries:
        if e.id not in no_line:
            by.setdefault(e.kind, []).append(e)

    imps = by.get("impression", [])
    # Task 26.10: the class lines of both kinds. A classified feedback memory has no line of
    # its own and is never folded by age (267-S1); an unclassified one keeps its line and never
    # folds either, so no feedback memory is in the fold queue once its map exists (D3, D5).
    sets, class_notes, mapped = _class_sets(memdir, entries, by, no_line,
                                            successors=graph.get("successors"))
    cset = {c.kind: c for c in sets}
    hidden_maps = {c.spec.rel for c in sets}
    classified = cset["feedback"].classified if "feedback" in cset else frozenset()
    line_entries = [e for k in ("feedback", "reference", "project") for e in by.get(k, [])
                    if e.rel not in hidden_maps
                    and not (k == "feedback" and e.id in classified)]

    def okey(e: Entry) -> tuple:
        # R2: score descending; ties by `created` (older first), then by name.
        return (-scores[e.id], e.created, e.id)

    line_ids = {e.id for e in line_entries}
    live = []
    for subj in graph.get("subjects") or []:
        if subj.get("stale") or subj.get("scope") == "pattern":
            continue                       # AC-8 (19.4 R5) and AC-A (26.6 R-A)
        members = sorted((disk[m] for m in subj.get("members") or [] if m in line_ids),
                         key=okey)        # M2: a member that is no file is never inlined
        if members:
            live.append((subj, members))
    live.sort(key=lambda sm: (okey(sm[1][0]), str(sm[0].get("label") or sm[0]["slug"])))
    assigned: dict = {}
    blocks = []
    for subj, members in live:
        mine = [e for e in members if e.id not in assigned]
        for e in mine:
            assigned[e.id] = subj["slug"]
        n = max(len(subj.get("members") or []), len(members))
        blocks.append((_subject_line(subj, members, n), mine))
    sections = {k: sorted((e for e in by.get(k, []) if e.id in line_ids
                           and e.id not in assigned), key=okey)
                for k in ("feedback", "reference", "project")}
    # R3: tier first; within a tier the lower score folds first, at equal score the NEWER
    # `created` first, then by name (three stable sorts, last key first).
    # R4: a memory folds only behind a route that returns it -- a subject member (the store's
    # own subject) or a memory the store holds under its type; any other keeps its line.
    queue = [e for e in sorted(line_entries, key=lambda e: e.id)
             if (e.id in assigned or _type_routable(e, graph))
             and not (e.kind == "feedback" and "feedback" in mapped)]
    queue.sort(key=lambda e: e.created, reverse=True)
    queue.sort(key=lambda e: (FOLD_TIERS.index(_tier(e, inbound)), scores[e.id]))
    lines_of = {e.id: e.line() for e in line_entries}

    # `--limit`: every file of that type on disk, no-line ones included (S2), and never under
    # the store's count when the graph read one: the command must return all of them.
    on_disk: dict = {}
    for e in entries:
        on_disk[e.mtype] = on_disk.get(e.mtype, 0) + 1
    tc = graph.get("type_counts") or {}

    def limit(mtype: str) -> int:
        return max(on_disk.get(mtype, 0), int(tc.get(mtype) or 0))

    def route_types(group: list) -> list:
        """The mtypes of a pointer group, most memories first."""
        counts: dict = {}
        for e in group:
            counts[e.mtype] = counts.get(e.mtype, 0) + 1
        return sorted(counts, key=lambda m: (-counts[m], m))

    # Save-states and impressions are reached through their pointer's type route; one the
    # store does not hold under that type gets its own line (R4), unless a class line names it.
    imp_set = cset.get("impression")
    lessons = ({t.split("#", 1)[0] for _t, _s, ls in imp_set.classes for t, _g in ls}
               if imp_set else set())
    unrouted = sorted((e for e in imps + by.get("savestate", [])
                       if not _type_routable(e, graph) and e.id not in lessons),
                      key=lambda e: e.id)
    extra_types: list = []
    pointer_tail: list = [e.line() for e in unrouted]
    if imps:
        types = route_types(imps)
        pointer_tail.append(f"- [ch-bsd impressions ({len(imps)})](impressions/) — "
                            + TYPE_CMD.format(mtype=types[0], n=limit(types[0])))
        extra_types.extend(types[1:])
    saves = by.get("savestate", [])
    route_n: dict = {}            # {mtype: memories a pointer stands for beyond its link}
    if saves:
        first = memory_layout.sort_savestates([e.path for e in saves])[0]
        newest = next(e for e in saves if e.path == first)
        pointer_tail.append(f"- [Save-states ({len(saves)}), newest {newest.path.stem}]"
                            f"({newest.rel}) — session handoffs; `rmx recall-state` reads "
                            f"the newest")
        for mt in route_types(saves):
            n = sum(1 for x in saves if x.mtype == mt and x is not newest)
            if n:
                route_n[mt] = n
    for mt in extra_types:
        route_n.setdefault(mt, sum(1 for x in imps if x.mtype == mt))
    note = _note_line(graph)
    # The feedback memories the class lines stand for, that a class line may not show.
    canon = _canon(entries)
    stood_for = [e for e in entries if e.kind == "feedback" and e.id in classified
                 and e.id not in no_line]

    def assemble(k: int, states: "dict | None" = None) -> str:
        states = states or {}
        folded = queue[:k]
        gone = {e.id for e in folded}
        out: list = []
        for sline, mine in blocks:
            out.append(sline)
            out.extend(lines_of[e.id] for e in mine if e.id not in gone)
        shown: set = set()
        if "feedback" in cset:
            fb_lines, targets = _class_lines(cset["feedback"],
                                             *states.get("feedback", (None, 0)))
            out.extend(fb_lines)
            shown = {canon.get(t, t) for t in targets}
        for kind in ("feedback", "reference", "project"):
            out.extend(lines_of[e.id] for e in sections[kind] if e.id not in gone)
        if "impression" in cset:
            out.extend(_class_lines(cset["impression"], *states.get("impression", (None, 0)))[0])
        out.extend(pointer_tail)
        fold_n: dict = {}
        for e in folded:
            if e.id not in assigned:      # a subject member is behind its subject line
                fold_n[e.mtype] = fold_n.get(e.mtype, 0) + 1
        # D3: the type-fold route counts every classified memory its class line does not
        # show, so `check_reach` holds (`rmx memory list --type feedback` returns it).
        for e in stood_for:
            if e.id not in shown:
                fold_n[e.mtype] = fold_n.get(e.mtype, 0) + 1
        for mt, n in route_n.items():
            fold_n[mt] = fold_n.get(mt, 0) + n
        for mt in sorted(fold_n):
            out.append(f"- {fold_n[mt]} {mt} memories folded — "
                       + TYPE_CMD.format(mtype=mt, n=limit(mt)))
        if note:
            out.append(note)
        out.extend(class_notes)
        return "\n".join(out) + "\n"

    def fits(text: str) -> bool:
        return len(text) <= max_chars and text.count("\n") <= max_lines

    k = 0
    text = assemble(0)
    while not fits(text) and k < len(queue):
        k += 1
        text = assemble(k)
    # Only when every line is folded do the class lines give (as in `_render_entries`):
    # impressions first, then feedback.
    if sets and not fits(text):
        text = _give_class_lines(sets, lambda st: assemble(k, st), fits)
    return text


def _snapshot_of(graph: dict, entries: list, *, source: str, t_snap: float,
                 max_lines: int, max_chars: int) -> dict:
    """R7's snapshot: every score computed ONCE at `t_snap`, quantized, with the tiers and
    the graph the render reads, and the budget it was written at (bsd-267-early S5)."""
    scores = _scores(graph, entries)
    inbound = set(graph.get("inbound") or [])
    return {"t_snap": t_snap, "source": source,
            "scores": dict(sorted(scores.items())),
            "tiers": {e.id: _tier(e, inbound) for e in sorted(entries, key=lambda x: x.id)},
            "subjects": list(graph.get("subjects") or []),
            "no_line": dict(sorted((graph.get("no_line") or {}).items())),
            "heads": dict(sorted((graph.get("heads") or {}).items())),
            "inbound": sorted(inbound),
            "type_counts": dict(sorted((graph.get("type_counts") or {}).items())),
            "ids": dict(sorted((graph.get("ids") or {}).items())),
            "mtypes": dict(sorted((graph.get("mtypes") or {}).items())),
            "skipped_edges": int(graph.get("skipped_edges") or 0),
            "max_lines": max_lines, "max_chars": max_chars,
            # task 26.10 D1: `{target: [sources]}` from `supersede.py`'s mapping of the
            # `amends` / `supersedes` edges. Absent in a virtual snapshot, so `--check` says
            # `ranking: not checked` rather than pass what it never read.
            **({"successors": {k: sorted(v) for k, v in sorted(graph["successors"].items())}}
               if graph.get("successors") is not None else {})}


def _render_graph(memdir: Path) -> dict:
    """The graph a render with no caller graph reads: the last snapshot, else virtual."""
    return _read_snapshot(memdir) or _virtual_graph()


def named_ids(memdir: Path, lines: list, *, graph: "dict | None" = None,
              routes: bool = False) -> set:
    """THE named counter (bsd-267-early contracts): the ids of the memories an index NAMES --
    inline by a link, as a member of a subject line, as a lesson of a class line -- over the
    memories that keep a line (ADR 0007: a no-line memory is never named). With `routes`, a
    type fold, save-states or impressions route also names every memory of its type: the shrink
    guard counts a fold as a summary, not a loss (26.1 AC-6); AC-1's ratio does not."""
    memdir = Path(memdir)
    entries = collect(memdir)
    disk = {e.id: e for e in entries}
    g = graph if graph is not None else _render_graph(memdir)
    keep = set(disk) - set(_no_line(g, disk))
    by_rel = {e.rel: e.id for e in entries}
    members = {str(s.get("slug")): list(s.get("members") or []) for s in g.get("subjects") or []}
    stems = {e.path.stem: e.id for e in entries}
    named: set = set()
    for ln in lines:
        m = ROUTES["subject"].match(ln)
        if m:
            named.update(x for x in members.get(m["slug"], []) if x in keep)
            continue
        cm = _CLASS_RE.match(ln)
        if cm:
            body = _MORE_RE.sub("", ln)
            hook = body.split(") — ", 1)[1] if ") — " in body else ""
            label = ln[len("- ["):].split(": ", 1)[0]
            prefix = next((m.prefix for m in CLASS_MAPS.values() if m.label == label), "")
            for item in filter(None, hook.split("; ")):
                base = item.rpartition("(")[2].rstrip(")").split("#", 1)[0]
                for c in (base, prefix + base):
                    if stems.get(c) in keep:
                        named.add(stems[c])
            mapped = stems.get(Path(cm.group(1)).stem)
            if mapped in keep:
                named.add(mapped)
            continue
        cls = _route_class(ln)
        if cls is not None and cls != "subject":
            rm_type = ROUTES[cls].match(ln).groupdict().get("type")
            if routes and rm_type:
                named.update(e.id for e in entries if e.mtype == rm_type and e.id in keep)
            if cls == "type-fold":
                continue
        elif routes and _FOLD_RE.match(ln):
            named.update(e.id for e in entries if e.kind == "project" and e.id in keep)
            continue
        if _is_entry_line(ln):
            rel = ln.split("](", 1)[1].split(")", 1)[0].split("#", 1)[0]
            i = by_rel.get(rel)
            if i in keep:
                named.add(i)
    return named


def _take_lock(memdir: Path, timeout: float) -> "int | None":
    """An exclusive `fcntl` lock on `.memory_index.lock`, waited for at most `timeout`
    seconds (R8). Returns the fd (closing it releases the lock), or None."""
    fd = os.open(Path(memdir) / LOCK_NAME, os.O_RDWR | os.O_CREAT, 0o644)
    end = time.monotonic() + max(0.0, float(timeout))
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            if time.monotonic() >= end:
                os.close(fd)
                return None
            time.sleep(0.02)


def _dump_snapshot(snap: dict) -> str:
    return json.dumps(snap, indent=0, sort_keys=True, ensure_ascii=False)


def graph_from_store(store) -> dict:
    """THE graph of a memory partition (19.3 R5), read from `store` bound to it: the live and
    marked subjects with their member names, the no-line set (ADR 0007 #memory-index), the
    curated-inbound set (19.3 R3), the per-type counts and the `{name: entity id}` map that
    `check_reach` matches command output by. Edges are mapped by `supersede.memory_edges`
    (bug-325; L372: no second parse). The daemon's `memory_index_graph` op calls it over a
    private snapshot store; the bridge calls it over the WRITER store under `_store_lock`
    (bsd-267-early B1), the CLI's daemon-down bridge over its own store (bug-421).

    A handful of statements whatever the corpus (bsd-267 B1 / S3, bug-424): subjects and their
    members in one join, each edge read once and scoped to this partition (M3, bug-427). It
    took 2.3 s and 1,384 queries on a copy of the live catalog -- `subject_leaves` per subject
    and an `IN` lookup per 500 edge endpoints -- held under the mirror's one reader lock or the
    writer lock. `skipped_edges` counts the edges mapped to no memory (a SECTION target, a node
    that is no memory's), reported by `--check-reach`, never discarded."""
    from refmatrix import supersede
    from refmatrix.stm import subject_slug

    pid = store._partition_id
    by_subject: dict = {}
    for r in store._read().execute(
            "WITH subj AS (SELECT e.id, e.name, mc.metadata FROM entities e "
            "  JOIN memory_content mc ON mc.entity_id = e.id "
            "  WHERE e.partition_id = ? AND e.kind = 'memory' AND mc.mtype = 'subject'), "
            "leaf AS (SELECT el.concept_id AS sid, l.name AS member FROM entity_links el "
            "  JOIN linkage_types lt ON lt.id = el.linkage_id AND lt.name = 'part-of' "
            "  JOIN subj ON subj.id = el.concept_id "
            "  JOIN memory_content lmc ON lmc.entity_id = el.entity_id "
            "  JOIN entities l ON l.id = el.entity_id AND l.kind = 'memory') "
            "SELECT subj.id, subj.name, subj.metadata, leaf.member FROM subj "
            "LEFT JOIN leaf ON leaf.sid = subj.id", (pid,)).fetchall():
        sub = by_subject.setdefault(int(r["id"]), {"name": str(r["name"]),
                                                   "metadata": r["metadata"], "members": set()})
        if r["member"] is not None:
            sub["members"].add(str(r["member"]))
    subjects = []
    for sub in by_subject.values():
        meta = json.loads(sub["metadata"]) if sub["metadata"] else {}
        name = sub["name"]
        label = str(meta.get("label") or name)
        slug = name[len("subject_"):] if name.startswith("subject_") else subject_slug(label)
        subjects.append({"slug": slug, "label": label or slug,
                         "scope": str(meta.get("compiled_scope") or "memory"),
                         "stale": bool(meta.get("stale")),
                         "members": sorted(sub["members"])})
    subjects.sort(key=lambda s: s["slug"])
    view = supersede.SupersedeView(store, partition_id=pid)
    no_line: dict = {}
    heads: dict = {}
    for mid in sorted(view.succ, key=view.name):
        hs = view.heads_of(mid)
        if not hs:
            continue                       # a cycle: the original keeps its line (bug-325)
        names = [view.name(h) for h in hs]
        no_line[view.name(mid)] = "superseded by " + ", ".join(names)
        heads[view.name(mid)] = names
    encoded, enc_skipped = supersede.encoded_as_counted(store, partition_id=pid)
    for name, unit in sorted(encoded.items()):
        no_line.setdefault(name, f"encoded as {unit}")
    rows = store._read().execute(
        "SELECT e.id, e.name, mc.mtype FROM entities e "
        "JOIN memory_content mc ON mc.entity_id = e.id "
        "WHERE e.kind = 'memory' AND e.partition_id = ?", (pid,)).fetchall()
    mtype_of = {int(r["id"]): str(r["mtype"] or "") for r in rows}
    ids: dict = {}
    mtypes: dict = {}
    type_counts: dict = {}
    for r in rows:
        ids.setdefault(str(r["name"]), []).append(int(r["id"]))
        mtypes.setdefault(str(r["name"]), set()).add(str(r["mtype"] or ""))
        mt = str(r["mtype"] or "")
        type_counts[mt] = type_counts.get(mt, 0) + 1
    edges, names, rel_skipped = supersede.memory_edges(store, REL_VERBS, partition_id=pid)
    inbound = sorted({names[t] for s, t, _v in edges
                      if t in mtype_of and mtype_of.get(s, "").startswith(
                          tuple(CURATED_SOURCE_TYPES))
                      and not mtype_of.get(s, "").startswith(("session", "impression"))})
    # The rank rule's input (task 26.10 D1): every memory's amenders and successors, from the
    # SAME view as `no_line` above (bug-325: one mapping of these edges, never a second parse).
    successors: dict = {}
    for tgt, srcs in [*view.succ.items(), *view.amenders.items()]:
        successors.setdefault(view.name(tgt), set()).update(view.name(s) for s in srcs)
    return {"source": "daemon", "subjects": subjects, "no_line": no_line, "heads": heads,
            "successors": {k: sorted(v) for k, v in sorted(successors.items())},
            "inbound": inbound, "type_counts": dict(sorted(type_counts.items())),
            "ids": {k: sorted(v) for k, v in sorted(ids.items())},
            "mtypes": {k: sorted(v) for k, v in sorted(mtypes.items())}, "scores": {},
            "skipped_edges": view.skipped_endpoints + enc_skipped + rel_skipped}


class Reach(NamedTuple):
    """`check_reach`'s answer (19.3 R4 as amended by ADR 0007)."""
    ok: bool
    missing: list                    # memory ids neither inline, returned nor exempt
    exempt: dict                     # {memory id: reason} (no-line memories)
    checked: int                     # len(routed): the memories judged by a route's output
    failed: list                     # [(printed command, why it did not run)]
    commands: list                   # every printed command, as run
    routed: list                     # memory ids on disk, neither inline nor exempt (M4)
    skipped_edges: int               # the graph's edges mapped to no memory (bug-427)


# One printed command's budget in `check_reach`: a CLI start plus one daemon read.
REACH_COMMAND_TIMEOUT_S = 120.0


def _run_route(cmd: str, root: "Path | None", timeout: float) -> "tuple[str | None, str]":
    """`(stdout, why)` of a printed route command run LITERALLY through the `rmx` CLI of this
    interpreter (bsd-267-early B6): the reader's default partition and width, `REFMATRIX_ROOT`
    only when the caller names a store root. `stdout` is None when it could not run."""
    argv = shlex.split(cmd)
    if not argv or argv[0] != "rmx":
        return None, f"not an rmx command: {cmd!r}"
    env = dict(os.environ)
    if root is not None:
        env["REFMATRIX_ROOT"] = str(root)
    try:
        r = subprocess.run([sys.executable, "-m", "refmatrix.cli", *argv[1:]], env=env,
                           capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or [""]
        return None, f"exit {r.returncode}: {tail[0][:200]}"
    return r.stdout, ""


def _cell(value: str) -> "re.Pattern":
    """`value` as a whole cell of the CLI's table (`│ value │`), or a whole line."""
    return re.compile(rf"(?:^|[│|])[ \t]*{re.escape(value)}[ \t]*(?:[│|]|$)", re.M)


def route_returns(out: str, mid: str, ids: list) -> bool:
    """Whether a route's printed output returns memory `mid`: its full name or one of its
    entity ids FILLING a table cell (bsd-267-early B6: a name the table cut to `…` is not it).
    A bare token is not enough: the content column carries hash fragments that are all digits
    and `[[name]]` links to other memories, and both read as "returned" (the B6 plant's
    short limit was masked by a content `17`, 2026-11-30)."""
    if _cell(mid).search(out):
        return True
    return any(_cell(str(int(i))).search(out) for i in ids)


def check_reach(memdir: Path, *, root: "Path | None" = None,
                timeout: float = REACH_COMMAND_TIMEOUT_S) -> Reach:
    """19.3 R4, executed: a memory on disk is reachable iff an inline line names it, or a route
    line printed in the index carries a command that, RUN through the CLI, prints its entity id
    or its full name. A no-line memory (ADR 0007) is exempt and named with its reason. Every
    memory on disk is judged (`checked`); a command that cannot run is a failure naming it,
    never "reachable" (bsd-267-early B6)."""
    memdir = Path(memdir)
    entries = collect(memdir)
    disk = {e.id: e for e in entries}
    lines = _index_lines(memdir)
    g = _render_graph(memdir)
    exempt = _no_line(g, disk)
    # Inline = a link or a class-line lesson. A subject line names its members only through
    # its command's OUTPUT: the snapshot's member list is never taken on trust (B6).
    inline = named_ids(memdir, lines, graph={**g, "subjects": []})
    ids = {k: [int(x) for x in v] for k, v in (g.get("ids") or {}).items()}
    returned: set = set()
    failed: list = []
    commands: list = []
    for ln in lines:
        cls = _route_class(ln)
        if cls is None:
            continue
        cmd = ROUTES[cls].match(ln).groupdict().get("cmd")
        if not cmd:
            continue                      # a pointer that links, not a route that runs
        commands.append(cmd)
        out, why = _run_route(cmd, root, timeout)
        if out is None:
            failed.append((cmd, why))
            continue
        returned.update(mid for mid in disk
                        if mid not in returned and route_returns(out, mid, ids.get(mid, [])))
    # bsd-267 M4 (bug-428): `checked` is observed -- the memories a route had to return, each
    # judged by a command's output -- not `len(disk)` by construction.
    routed = sorted(m for m in disk if m not in inline and m not in exempt)
    missing = [m for m in routed if m not in returned]
    return Reach(ok=not missing and not failed, missing=missing, exempt=dict(sorted(exempt.items())),
                 checked=len(routed), failed=failed, commands=commands, routed=routed,
                 skipped_edges=int(g.get("skipped_edges") or 0))


def render(memdir: Path, *, max_lines: int = MAX_LINES,
           max_chars: int = MAX_INDEX_CHARS, graph: "dict | None" = None) -> str:
    """The index `write` would produce. An organised dir (`.memory-layout`) gets the 19.3
    render (task 26.7) from `graph`, else from the last score snapshot, else from virtual
    scores; any other dir gets the pre-ADR render exactly, and no graph or snapshot is read
    (ADR-0005 #marker, AC-D: a deploy changes no un-organised dir's files). Never reads the
    clock (19.3 AC-5)."""
    memdir = Path(memdir)
    entries = collect(memdir)
    if memory_layout.is_organised(memdir):
        return _render_tiered(memdir, entries, _prose_lines(_index_lines(memdir)),
                              graph if graph is not None else _render_graph(memdir),
                              max_lines=max_lines, max_chars=max_chars)
    return _render_entries(memdir, entries,
                           max_lines=max_lines, max_chars=max_chars)


class Refusal(NamedTuple):
    """One refusal of an organised write (bsd-267 B5, hint-route-not-followed): what it says,
    and its remedy COMMAND when the remedy is a run, printed whole on its own line -- a hint a
    reader can paste, never a flag of a command that does not take it. None when the remedy is
    an edit (move the prose) or a retry."""
    text: str
    command: "str | None" = None


# THE refusals of the index write (`write`, `_write_organised`). Every row with a command is
# triggered and its printed command run as printed by
# tests/test_memory_index.py::test_every_refusal_remedy_runs_as_printed, and an ast census
# (test_every_refusal_of_the_index_write_goes_through_the_table) holds every refusal to this
# table (bsd-267 confirm B5).
REFUSALS = {
    "prose-share": Refusal(
        "the carried hand-written prose ({prose} prose lines, {block} chars) leaves less than "
        "{share}% of the {max_chars}-char budget for entries; move that prose into a memory"),
    "prose-fit": Refusal(
        "even with every foldable entry folded the render is {chars} chars, over the "
        "{max_chars}-char budget, and without the carried hand-written prose ({prose} prose "
        "lines, {block} chars) it would fit ({bare} chars) -- move that prose into a memory"),
    "shrink": Refusal(
        "the render would keep {after} of {before} content lines (entries + prose; under "
        "{kept}%) -- a partial view of {memdir} ({visible} memories visible)",
        "rmx memory index {memdir} --allow-shrink"),
    "lock": Refusal(
        "could not take {lock} within {wait:.1f}s (another index write holds it); {hooks} and "
        "{scores} also untouched"),
    # `write`'s, before either render: an empty dir is never rendered (2026-09-16).
    "empty": Refusal("no memory files found under {memdir}"),
}


def _refuse(out, key: str, **fmt) -> int:
    """Say refusal `key` of `REFUSALS` on `out`: its text, then its remedy command on a line of
    its own (the memdir shell-quoted, so it runs as printed). Returns 0, `write`'s "nothing
    written"."""
    r = REFUSALS[key]
    print(f"{INDEX_NAME}: {r.text.format(**fmt)}; index left untouched", file=out)
    if r.command:
        cmd = r.command.format(**{**fmt, "memdir": shlex.quote(str(fmt["memdir"]))})
        print(f"{INDEX_NAME}: if that is on purpose, run once: {cmd}", file=out)
    return 0


def _write_organised(memdir: Path, entries: list, *, max_lines: int, max_chars: int,
                     out, graph: "dict | None" = None, allow_shrink: bool = False,
                     lock_timeout: float = DEFAULT_LOCK_TIMEOUT_S) -> int:
    """An organised dir's write: carried prose, the refusals, and the index triple --
    `MEMORY.md`, the id-keyed hook sidecar and the score snapshot -- each written atomically
    under ONE lock on `.memory_index.lock` (task 26.1 AC-4..AC-6, ADR-0005 #hooks; task 26.7
    R7/R8). Every refusal leaves the triple untouched, says why on `out`, and returns 0.

    `graph` is a fresh store graph (`graph_from_store`); without one this is the no-daemon
    path, and the last snapshot is reused with the note (19.3 R7), else virtual scores.
    `allow_shrink` lets THIS write past the content-shrink guard (spec #cap, Q112 = a): it is
    never a default, never read from the environment, and only `run` passes it: the module
    entry's and `rmx memory index`'s `--allow-shrink`, the remedy a shrink refusal prints."""
    idx = memdir / INDEX_NAME
    before_lines = _index_lines(memdir)
    prose = _prose_lines(before_lines)
    block = _carried_block(prose)
    # AC-5: prose counts against the char budget. When it alone leaves less
    # than a quarter for entries, refuse -- folding every entry away to make
    # room for prose would hide the memories the index exists to reach.
    if prose and (max_chars - len(block)) < MIN_ENTRY_SHARE * max_chars:
        return _refuse(out, "prose-share", prose=len(prose), block=len(block),
                       share=int(MIN_ENTRY_SHARE * 100), max_chars=max_chars)
    if graph is not None:
        snap = _snapshot_of(graph, entries, source="daemon", t_snap=time.time(),
                            max_lines=max_lines, max_chars=max_chars)
    else:
        old = _read_snapshot(memdir)
        if old is not None:
            # A snapshot that was never a daemon graph stays "virtual": re-writing it must not
            # change its note, or the no-daemon write is not idempotent (bug-050's property).
            src = "virtual" if old.get("source") == "virtual" else "snapshot"
            snap = {**old, "source": src, "max_lines": max_lines, "max_chars": max_chars}
        else:
            snap = _snapshot_of(_virtual_graph(), entries, source="virtual", t_snap=time.time(),
                                max_lines=max_lines, max_chars=max_chars)
    text = _render_tiered(memdir, entries, prose, snap, max_lines=max_lines,
                          max_chars=max_chars)
    # Refuse only when the CARRIED PROSE is what blocks the fit (26.1 remedy, 2026-11-09):
    # the same entries rendered without the block would fit, so the user can move prose into
    # a memory. Otherwise write it and let `_report` say STILL OVER.
    if len(text) > max_chars and prose:
        bare = _render_tiered(memdir, entries, [], snap, max_lines=max_lines,
                              max_chars=max_chars)
        if len(bare) <= max_chars:
            return _refuse(out, "prose-fit", chars=len(text), max_chars=max_chars,
                           prose=len(prose), block=len(block), bare=len(bare))
    after_lines = text.splitlines()
    # AC-6: the shrink guard counts CONTENT -- entries plus prose -- through THE named counter
    # (a route is a summary, not a loss; a no-line memory is not content).
    before_content = sum(1 for ln in before_lines if _is_entry_line(ln)) + len(prose)
    after_content = len(named_ids(memdir, after_lines, graph=snap, routes=True)) + len(prose)
    shrinks = bool(before_content) and after_content < MIN_CONTENT_KEPT * before_content
    if shrinks and not allow_shrink:
        return _refuse(out, "shrink", after=after_content, before=before_content,
                       kept=int(MIN_CONTENT_KEPT * 100), memdir=memdir, visible=len(entries))
    before_refs = _link_refs(before_lines)
    after_refs = _link_refs(after_lines)
    gone = sorted(r for r in before_refs - after_refs if not (memdir / r).exists())
    # Entry-shaped lines with no link are never prose (AC-5) and never carried:
    # each one is COUNTED and NAMED verbatim, so a hand-written `- [ ] todo` is
    # not lost in silence (CLAUDE.md #no-silent-failures; task 26.1 spec
    # #fu-skips; ch-bsd 26.1 r2, 2026-11-09).
    unlinked = [ln for ln in before_lines if ln.startswith("- [") and not _is_entry_line(ln)]
    dead = _dead_hooks(memdir, entries)
    fd = _take_lock(memdir, lock_timeout)
    if fd is None:
        return _refuse(out, "lock", lock=LOCK_NAME, wait=lock_timeout, hooks=HOOKS_SIDECAR,
                       scores=SCORES_SIDECAR)
    try:
        _atomic_write_text(memdir, INDEX_NAME, text)
        try:
            _store_sidecar(memdir, _hooks_data(memdir, entries, dead=dead))
        except Exception as exc:  # noqa: BLE001 — named, never mute
            print(f"{INDEX_NAME}: could not write hook sidecar ({type(exc).__name__}: {exc}); "
                  f"folded entries will lose their curated hooks on the next render", file=out)
        _atomic_write_text(memdir, SCORES_SIDECAR, _dump_snapshot(snap))
    finally:
        os.close(fd)
    _report(out, before_lines, after_lines, text, entries, max_lines, max_chars, gone,
            tiered=True)
    note = _note_line(snap)
    if note:
        print(f"{INDEX_NAME}: {note[len('- index note: '):]}", file=out)
    _say_class_notes(out, after_lines)
    if shrinks:
        _say_lost_lines(out, memdir, entries, before_lines, after_lines, snap,
                        before_content, after_content,
                        sum(len(ln) + 1 for ln in before_lines), len(text))
    if prose:
        print(f"{INDEX_NAME}: carried {len(prose)} hand-written prose line(s)", file=out)
    if unlinked:
        shown = unlinked[:20]
        print(f"{INDEX_NAME}: dropped {len(unlinked)} entry-shaped line(s) with no link "
              f"(a line starting '- [' is never carried as prose; a memory among them is "
              f"rendered again with its link): " + " | ".join(shown)
              + (f" … and {len(unlinked) - len(shown)} more" if len(unlinked) > 20 else ""),
              file=out)
    if dead:
        names = sorted(dead)
        print(f"{INDEX_NAME}: kept {len(dead)} curated hook(s) whose link is dead "
              f"under their own key in {HOOKS_SIDECAR}: {', '.join(names[:5])}"
              f"{' …' if len(names) > 5 else ''}", file=out)
    return len(after_lines)


def _say_lost_lines(out, memdir: Path, entries: list, before_lines: list, after_lines: list,
                    snap: dict, before_content: int, after_content: int, before_chars: int,
                    after_chars: int) -> None:
    """The allowance's report (spec #cap): the counts before and after, and EVERY memory that
    lost its line, with the reason -- never cut to a few names (bsd-267-early S4)."""
    by_rel = {e.rel: e.id for e in entries}
    stems = {e.path.stem: e.id for e in entries}

    def ids_of(lines: list) -> set:
        out_ids = set()
        for ln in lines:
            if _is_entry_line(ln) and _route_class(ln) is None:
                rel = ln.split("](", 1)[1].split(")", 1)[0].split("#", 1)[0]
                i = by_rel.get(rel) or stems.get(Path(rel).stem)
                if i:
                    out_ids.add(i)
        return out_ids

    disk = {e.id: e for e in entries}
    no_line = _no_line(snap, disk)
    lost = sorted(ids_of(before_lines) - ids_of(after_lines))
    why = [f"{i} ({no_line.get(i) or 'folded behind its route line'})" for i in lost]
    print(f"{INDEX_NAME}: --allow-shrink: {before_content} -> {after_content} content lines, "
          f"{before_chars} -> {after_chars} chars; {len(lost)} memories lost their line: "
          + ", ".join(why), file=out)


def _say_class_notes(out, lines: list) -> None:
    """The write's report names what the index's class notes name (task 26.10 D4): the index
    carries the finding for every session; the report is for the one that wrote it."""
    for ln in lines:
        if _NOTE_RE.match(ln) and any(m.rel in ln for m in CLASS_MAPS.values()):
            print(f"{INDEX_NAME}: {ln[len('- index note: '):]}", file=out)


def _report(out, before_lines, after_lines, text, entries, max_lines, max_chars,
            gone, *, tiered: bool = False) -> None:
    over = len(text) > max_chars
    print(f"{INDEX_NAME}: {len(before_lines)} -> {len(after_lines)} lines, "
          f"{len(text)} chars (caps {max_lines} lines / {max_chars} chars; "
          f"{len(entries)} memories on disk)", file=out)
    if over:
        # Folding ran out of foldable entries. The index still will not fit,
        # and saying "in sync" here is exactly the silence bug-042 created.
        why = ("every entry is folded, feedback last" if tiered
               else "feedback entries are never folded")
        print(f"{INDEX_NAME}: STILL OVER the {max_chars}-char budget at "
              f"{len(text)} chars — the tail WILL be cut on load; nothing left "
              f"to fold ({why})", file=out)
    if gone:
        print(f"{INDEX_NAME}: dropped {len(gone)} entr"
              f"{'y' if len(gone) == 1 else 'ies'} whose file is gone: "
              f"{', '.join(gone[:5])}{' …' if len(gone) > 5 else ''}", file=out)


def write(memdir: Path, *, max_lines: int = MAX_LINES,
          max_chars: int = MAX_INDEX_CHARS, out=None, graph: "dict | None" = None,
          allow_shrink: bool = False, lock_timeout: float = DEFAULT_LOCK_TIMEOUT_S) -> int:
    """Rewrite the index. Returns the number of lines written, and SAYS what it
    did — a silent rewrite of the memory index is the shape this project's
    no-silent-failures rule exists to prevent.

    An organised dir takes `_write_organised` (task 26.1); every other dir
    takes the pre-ADR write below unchanged, including its prose-dropping
    compaction and its path-keyed sidecar (ADR-0005 #marker, r3 s1/m4: a guard
    there would refuse every index write in the fleet's un-organised dirs)."""
    # stderr, NOT stdout: `rmx mcp` speaks JSON-RPC on stdout and save-state
    # calls this with no `out=`, so a report line lands mid-protocol and the
    # client fails to parse the frame around it (bug-045 / ch-bsd #b-2). The
    # failure branch below already used stderr; only the success path leaked.
    # An explicit `out=` still wins -- the CLI passes stdout deliberately.
    out = out if out is not None else sys.stderr
    memdir = Path(memdir)
    idx = memdir / INDEX_NAME
    entries = collect(memdir)
    # NEVER generate from an empty dir. The index is derived FROM the files, so
    # a memdir that reads empty — the wrong path, an unreadable mount, an index
    # written before its files land — would render an empty index and delete
    # every entry. Found by `test_update_index_replaces_not_duplicates`, which
    # exercises exactly that shape (2026-09-16).
    if not entries:
        return _refuse(out, "empty", memdir=memdir)
    if memory_layout.is_organised(memdir):
        return _write_organised(memdir, entries, max_lines=max_lines,
                                max_chars=max_chars, out=out, graph=graph,
                                allow_shrink=allow_shrink, lock_timeout=lock_timeout)
    before_lines = idx.read_text(errors="replace").splitlines() if idx.exists() else []
    before_refs = _link_refs(before_lines)
    text = render(memdir, max_lines=max_lines, max_chars=max_chars)
    after_lines = text.splitlines()
    after_refs = _link_refs(after_lines)
    # An entry can legitimately disappear: it was collapsed into a pointer, or
    # its file is gone (the forget flow deletes both). Either way the count is
    # PRINTED — a memory index that quietly loses rows is the failure this
    # whole thing exists to fix.
    gone = sorted(r for r in before_refs - after_refs
                  if not (memdir / r).exists())
    # Atomic (bug-208): save-state runs this compaction, and a part-way failure of an
    # in-place write left MEMORY.md truncated.
    _atomic_write_text(memdir, INDEX_NAME, text)
    # Persist EVERY entry's hook, listed or folded, so the next render
    # does not lose the folded ones and fold further (bug-050).
    save_hooks(memdir, entries)
    _report(out, before_lines, after_lines, text, entries, max_lines, max_chars, gone)
    _say_class_notes(out, after_lines)
    return len(after_lines)


def check(memdir: Path, *, max_lines: int = MAX_LINES,
          max_chars: int = MAX_INDEX_CHARS) -> bool:
    """True when the index on disk equals what `render` would write."""
    memdir = Path(memdir)
    idx = memdir / INDEX_NAME
    if not idx.exists():
        return False
    return idx.read_text(errors="replace") == render(
        memdir, max_lines=max_lines, max_chars=max_chars)


class ClassCheck(NamedTuple):
    """`check_classes`' answer (task 26.10 D4): `findings` (one line each), and `ranking` --
    `checked` when the successor rank rule ran, `not checked` when the graph had no
    `successors` (a flat dir reads no graph), `""` when there is no feedback map to rank."""
    findings: list
    ranking: str


def check_classes(memdir: Path, graph: "dict | None" = None) -> ClassCheck:
    """THE judge of the class maps (task 26.10 D4): the findings of `_map_findings` over every
    map, the missing feedback map of a marked dir (Q190; a flat dir without one is unchanged:
    no fleet dir changes) and a stale impression lesson (CF1, bug-497) included.
    `graph` is the score snapshot (or a daemon graph) of a marked dir; its `successors` switch
    the ranking leg on. Reads no store and writes nothing."""
    memdir = Path(memdir)
    entries = collect(memdir)
    successors = (graph or {}).get("successors")
    out: list = []
    ranking = ""
    for kind, spec in CLASS_MAPS.items():
        present = [e for e in entries if e.kind == kind]
        if not present:
            continue
        err = ""
        try:
            classes = _read_class_map(memdir, kind)
        except ClassMapError as exc:
            classes, err = None, str(exc)
        out.extend(f.text for f in _map_findings(kind, classes, err, entries, successors,
                                                 marked=memory_layout.is_organised(memdir)))
        if kind == "feedback" and classes is not None:
            ranking = "checked" if successors is not None else "not checked"
    return ClassCheck(out, ranking)


# ---- bug-195: the one-shot repair of hook values bug-193 cut ------------------

# The classes a `…`-ended sidecar value falls into, in report order.
REPAIR_CLASSES = ("derived", "bare", "curated-lost", "gone")

# The classes whose key `--apply` drops so the memory's derived hook returns.
_REPAIR_DROPS = frozenset({"derived", "bare"})


class RepairError(RuntimeError):
    """A repair refusal: printed by name, exit non-zero, nothing written."""


def _repair_backup_dir(memdir: Path) -> Path:
    """`<user_home>/backups/memory-hooks/<memdir-slug>-<timestamp>/` (bug-195 R3).
    The slug is the project dir's name for a `.../<project>/memory` dir -- the
    part that tells two projects' backups apart -- else the memdir's own name."""
    from refmatrix import taxonomy

    m = memdir.resolve()
    name = m.parent.name if m.name == "memory" and m.parent.name else m.name
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "memdir"
    stamp = time.strftime("%Y%m%dT%H%M%S") + f"-{time.time_ns() % 1_000_000_000:09d}"
    return taxonomy.user_home() / "backups" / "memory-hooks" / f"{slug}-{stamp}"


def _memory_text(memdir: Path, key: str, path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise RepairError(f"{HOOKS_SIDECAR}: {key}: memory file {path} unreadable "
                          f"({type(exc).__name__}: {exc}); nothing repaired") from exc


def _ids_to_files(memdir: Path) -> dict:
    """`{memory id: path}` over THE walk (`memory_layout.iter_memory_files`), the
    same identity `Entry` uses (frontmatter `id`, else the stem). Every file is
    read: an unreadable one could be the memory an id key names, so it refuses
    rather than calling that key gone."""
    out: dict = {}
    for f in memory_layout.iter_memory_files(memdir):
        rel = str(f.relative_to(memdir))
        fid = _frontmatter(_memory_text(memdir, rel, f)).get("id") or f.stem
        out.setdefault(fid, f)
    return out


def classify_cut_hooks(memdir: Path, data: dict) -> list:
    """`[(key, class)]` for every sidecar value ending in `…`, in key order
    (bug-195 / ch-bsd 26.1 r3 s-2, 2026-11-10). Values not ending in `…` are
    never classified -- they are not cuts.

    - `bare`: the value is exactly `…` (HEAD cuts that ended `.md)…`).
    - `derived`: the memory's file exists and the cut's prefix starts its
      `_first_prose` -- a frozen cut of the derived hook (37 on live refmatrix).
    - `curated-lost`: the file exists and the prefix is not its prose -- the
      full curated text is gone; kept, and named for the user to rewrite.
    - `gone`: the key names no current memory -- never touched.

    Key resolution: a path key (`*.md`, including `impressions/x.md`) against
    the memdir; any other key as a memory id through THE walk (`load_hooks`
    reads id keys in every dir, so they are resolved in every dir). RAISES
    `RepairError` naming the key when a memory file cannot be read."""
    out: list = []
    ids: "dict | None" = None
    for key in sorted(data):
        val = data[key]
        if not isinstance(val, str) or not val.endswith("…"):
            continue
        if _is_path_key(key):
            f = memdir / key
            path = f if f.is_file() else None
        else:
            if ids is None:
                ids = _ids_to_files(memdir)
            path = ids.get(key)
        if val == "…":
            # A bare `…` carries nothing to keep, file or no file -- but a key
            # whose memory is gone is still never touched.
            out.append((key, "bare" if path is not None else "gone"))
            continue
        if path is None:
            out.append((key, "gone"))
            continue
        prefix = val[:-1].rstrip()
        prose = _first_prose(_memory_text(memdir, key, path))
        out.append((key, "derived" if prefix and prose.startswith(prefix)
                    else "curated-lost"))
    return out


def _parse_restores(restores: list) -> dict:
    """`k=text` pairs, split on the FIRST `=` (the text may hold `=`)."""
    out: dict = {}
    for r in restores:
        key, sep, text = r.partition("=")
        if not sep or not key:
            raise RepairError(f"--restore {r!r}: expected <key>=<text>")
        out[key] = text
    return out


class RepairedIndex(NamedTuple):
    """What `_repaired_index` decided for MEMORY.md (bug-199, 2026-11-10; the
    three line lists split by ch-bsd bug-199 r1 #s-1, 2026-11-10)."""
    raw: bytes               # the index's bytes before the repair (the backup)
    text: str                # the index text to write
    rewritten: list          # rels whose line was the old render, now the new one
    replaced: list           # rels whose HAND EDIT a `--restore` replaced
    kept: list               # rels whose hand edit a drop left alone

    @property
    def written(self) -> list:
        """Every rel whose line changes on disk."""
        return self.rewritten + self.replaced


def _repaired_index(memdir: Path, old: dict, new: dict, changed: set,
                    restored: set) -> "RepairedIndex | None":
    """MEMORY.md with the HOOK part of every index line whose memory a repair
    changed rewritten to the repaired value, or None when there is no index
    (bug-199, 2026-11-10).

    Why: the repair wrote only the sidecar, and the stale `prefix…` left on a
    line WITH room is, to `_index_hook_wins`, the user's own shortening -- so
    the next `write` put 26 of 29 live restores back to their cuts. Only the
    hook part of the affected lines changes (the link part, every other line,
    and the line endings stay byte-identical): a whole-index re-render would
    also re-render hand edits elsewhere away, and `write`'s own guards would
    refuse it on an index that carries prose.

    A line is affected when its link, or the memory id the link points at, is
    a `changed` key. Its new hook is what `Entry` reads from the NEW sidecar
    alone -- path key, then id, then the memory's derived hook -- placed by
    `_with_hook`, the renderer's own cut.

    A line is rewritten only when it still IS what the OLD sidecar value
    renders to (ch-bsd bug-199 r1 #s-1, 2026-11-10): anything else is a hand
    edit made after the last `write`, which base fb0f35e kept and 30c35a9
    overwrote while printing a plain `rewrite`. On a DROP the hand edit is
    KEPT (`kept`) -- it is what `load_hooks` lets win anyway. On a `--restore`
    of that memory (`restored`: the restore keys and the ids behind them) it is
    REPLACED (`replaced`; team-lead decision, 2026-11-10): the restore is the
    newer, explicit instruction, and a kept hand edit would win the next
    `write` and revert the restore -- bug-199 again. The caller backs the old
    bytes up, so a replaced edit stays recoverable.

    RAISES `RepairError` on an index that cannot be read as UTF-8: rewriting it
    with replacement chars would corrupt the user's file."""
    idx = memdir / INDEX_NAME
    if not idx.exists():
        return None
    try:
        raw = idx.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise RepairError(f"{idx}: unreadable ({type(exc).__name__}: {exc}); "
                          f"nothing repaired") from exc
    old_side = _with_id_aliases(memdir, {str(k): str(v) for k, v in old.items()})
    side = _with_id_aliases(memdir, {str(k): str(v) for k, v in new.items()})
    lines = text.splitlines(keepends=True)
    rewritten: list = []
    replaced: list = []
    kept: list = []
    for i, full in enumerate(lines):
        body = full.rstrip("\r\n")
        split = _split_entry_line(body)
        if split is None:
            continue
        link_part, rel, _old = split
        if not _is_path_key(rel):
            continue                           # a generated pointer (`impressions/`)
        mid, derived = _link_identity(memdir, rel)
        if rel not in changed and mid not in changed:
            continue
        line = _with_hook(link_part, side.get(rel) or side.get(mid) or derived) or link_part
        if line == body:
            continue
        old_hook = old_side.get(rel) or old_side.get(mid) or derived
        if body != (_with_hook(link_part, old_hook) or link_part):
            if rel not in restored and mid not in restored:
                kept.append(rel)
                continue
            replaced.append(rel)
        else:
            rewritten.append(rel)
        lines[i] = line + full[len(body):]
    return RepairedIndex(raw, "".join(lines), rewritten, replaced, kept)


def _with_link_ids(memdir: Path, keys: set) -> set:
    """`keys` plus the memory id behind every path key -- `_id_of_link`, the
    alias `load_hooks` and `Entry` resolve a moved file's hook through (ch-bsd
    bug-199 r1 #m-1, 2026-11-10). Without it a `--restore` keyed by a moved
    file's OLD path matched no line (the line links the NEW path), the apply
    printed `restored 1, rewrote 0`, and the next `write` put the cut back."""
    return set(keys) | {_id_of_link(memdir, k) for k in keys if _is_path_key(k)}


def repair_cut_hooks(memdir: Path, *, apply: bool = False,
                     restores: "list | None" = None, out=None) -> int:
    """Classify, and with `apply` repair, the hook values bug-193 froze into the
    sidecar (bug-195 / ch-bsd 26.1 r3 s-2, 2026-11-10).

    bug-193 saved `Entry.line`'s `prefix…` cut back into `.memory_hooks.json`
    as if it were curated; the fixed precedence (25af9ca) stops new damage but
    never heals old values -- live refmatrix held 66 `…`-ended values. Dropping
    a `derived` or `bare` key lets the full derived hook return on the next
    render; `curated-lost` and `gone` keys are kept byte-identical. `restores`
    (`k=text`, R5) set explicit values the operator recovered from git -- the
    tool never guesses curated text.

    Dry-run by default: prints, writes nothing. `apply` backs the sidecar up
    under `taxonomy.user_home()` FIRST and refuses if that fails, then writes
    atomically (`_store_sidecar`). A second apply finds nothing and says so.

    The index is repaired with it (bug-199, 2026-11-10): every MEMORY.md line
    of a dropped or restored key gets the repaired hook (`_repaired_index`),
    backed up into the SAME backup dir before anything is written, and written
    atomically after the sidecar -- otherwise the stale cut on the line wins
    the next `write` and undoes the repair. Each rewritten line is printed; a
    line that is not the old sidecar value's render is a hand edit, KEPT on a
    drop and REPLACED by a `--restore`, and printed as such (ch-bsd bug-199 r1
    #s-1, 2026-11-10). A `--restore` keyed by a moved file's old path reaches
    its line through the id behind that path (#m-1).

    Every failure is printed by name and returns non-zero, with no traceback
    (R4). No partial write: a failure before the sidecar write writes nothing,
    and an index-write failure AFTER it puts the sidecar back to its original
    bytes (`_roll_back_sidecar`, #s-2) -- 30c35a9 left the repaired sidecar
    beside the stale index, which is the bug-199 state. The one partial state
    left is a rollback that fails too; it is named as a second failure, with
    the backup to copy back. Returns the exit code."""
    out = out if out is not None else sys.stdout
    memdir = Path(memdir)
    try:
        if not memdir.is_dir():
            raise RepairError(f"{memdir}: not a directory")
        wanted = _parse_restores(restores or [])
        try:
            loaded = _load_sidecar(memdir)
        except SidecarError as exc:
            raise RepairError(f"{exc}; nothing repaired") from exc
        if loaded is None:
            if wanted:
                raise RepairError(f"{memdir / HOOKS_SIDECAR}: no hook sidecar; "
                                  f"--restore has nothing to restore into")
            print(f"{HOOKS_SIDECAR}: no hook sidecar in {memdir}; nothing to repair",
                  file=out)
            return 0
        raw, data = loaded
        missing = sorted(k for k in wanted if k not in data)
        if missing:
            raise RepairError(f"--restore: no such key in {memdir / HOOKS_SIDECAR}: "
                              f"{', '.join(missing)}")
        found = classify_cut_hooks(memdir, data)
        new = {k: v for k, v in data.items()
               if k not in {key for key, cls in found if cls in _REPAIR_DROPS}}
        new.update(wanted)
        changed = _with_link_ids(
            memdir, {k for k in set(data) | set(new) if data.get(k) != new.get(k)})
        index = (_repaired_index(memdir, data, new, changed, _with_link_ids(memdir, set(wanted)))
                 if changed else None)
    except RepairError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1

    for key, cls in found:
        print(f"  {cls:<12} {key}", file=out)
    counts = {c: sum(1 for _, k in found if k == c) for c in REPAIR_CLASSES}
    print(f"{len(found)} cut value(s) in {memdir / HOOKS_SIDECAR}: "
          + "  ".join(f"{c}: {counts[c]}" for c in REPAIR_CLASSES), file=out)

    for key in wanted:
        print(f"  restore      {key}", file=out)
    if new == data:
        print("nothing to repair", file=out)
        return 0
    dropped = len(data) - len(set(new) & set(data))
    rewritten = index.rewritten if index is not None else []
    replaced = index.replaced if index is not None else []
    kept = index.kept if index is not None else []
    for rel in rewritten:
        print(f"  {'would rewrite' if not apply else 'rewrite'} {INDEX_NAME} line {rel}",
              file=out)
    for rel in replaced:
        print(f"  {'would replace' if not apply else 'replaced'} the hand edit on "
              f"{INDEX_NAME} line {rel} with its --restore value (the hand-edited line "
              f"is in the backup)", file=out)
    for rel in kept:
        print(f"  {'would keep' if not apply else 'kept'} {INDEX_NAME} line {rel}: a hand "
              f"edit, not the old sidecar value's render", file=out)
    written = index.written if index is not None else []
    if not apply:
        print(f"dry-run: would drop {dropped} key(s), restore {len(wanted)} and "
              f"rewrite {len(written)} {INDEX_NAME} line(s) ({len(replaced)} replacing a "
              f"hand edit), keep {len(kept)} hand-edited line(s); rerun with --apply "
              f"to write", file=out)
        return 0

    bakdir = _repair_backup_dir(memdir)
    backups = [(bakdir / HOOKS_SIDECAR, raw)]
    if written:
        backups.append((bakdir / INDEX_NAME, index.raw))
    try:
        bakdir.mkdir(parents=True, exist_ok=False)
        for bak, content in backups:
            bak.write_bytes(content)
            if bak.read_bytes() != content:
                raise OSError(f"{bak} does not read back as the original")
    except OSError as exc:
        print(f"refused: backup to {bakdir} failed ({type(exc).__name__}: {exc}); "
              f"{memdir / HOOKS_SIDECAR} and {memdir / INDEX_NAME} left untouched",
              file=sys.stderr)
        return 1
    for bak, _content in backups:
        print(f"backup: {bak}", file=out)
    # Task 26.7 R8: in an organised dir the index triple has ONE writer at a time, under
    # `.memory_index.lock`; this repair writes two of its files, so it takes the same lock. An
    # un-organised dir has no lock file (ADR-0005 #marker), as at HEAD.
    fd = None
    if memory_layout.is_organised(memdir):
        fd = _take_lock(memdir, DEFAULT_LOCK_TIMEOUT_S)
        if fd is None:
            print(f"refused: could not take {LOCK_NAME} within {DEFAULT_LOCK_TIMEOUT_S:.1f}s "
                  f"(another index write holds it); {memdir / HOOKS_SIDECAR} and "
                  f"{memdir / INDEX_NAME} left untouched, backed up in {bakdir}",
                  file=sys.stderr)
            return 1
    try:
        try:
            _store_sidecar(memdir, new)
        except OSError as exc:
            print(f"refused: writing {memdir / HOOKS_SIDECAR} failed "
                  f"({type(exc).__name__}: {exc}); the old sidecar and index are "
                  f"intact and backed up in {bakdir}", file=sys.stderr)
            return 1
        if written:
            try:
                _atomic_write_text(memdir, INDEX_NAME, index.text)
            except OSError as exc:
                return _roll_back_sidecar(memdir, raw, bakdir, exc)
    finally:
        if fd is not None:
            os.close(fd)
    print(f"applied: dropped {dropped} key(s), restored {len(wanted)}, rewrote "
          f"{len(written)} {INDEX_NAME} line(s) ({len(replaced)} replacing a hand edit), "
          f"kept {len(kept)} hand-edited line(s); {len(new)} hook(s) remain", file=out)
    return 0


def _roll_back_sidecar(memdir: Path, raw: bytes, bakdir: Path, exc: OSError) -> int:
    """The MEMORY.md write failed AFTER the sidecar write: put the sidecar back
    to its ORIGINAL bytes, atomically and with its mode kept (THE atomic write,
    `_atomic_write_text`), and refuse -- returns the exit code, always 1
    (ch-bsd bug-199 r1 #s-2, 2026-11-10).

    Why: 30c35a9 left a repaired sidecar beside the stale index -- the bug-199
    state itself, so the next automated `write` (every save-state runs one)
    read the stale cuts as hand edits and reverted the repair -- and printed
    `refused` after it had written. `raw` decoded as UTF-8 when `_load_sidecar`
    read it, so the text round-trips to the same bytes. A rollback that fails
    too is named as a SECOND failure, with the backup to copy back by hand:
    never a silent pass, never a message claiming nothing changed."""
    side, idx = memdir / HOOKS_SIDECAR, memdir / INDEX_NAME
    first = f"writing {idx} failed ({type(exc).__name__}: {exc})"
    try:
        _atomic_write_text(memdir, HOOKS_SIDECAR, raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError) as rb:
        print(f"refused: {first}; and putting {side} back to its original bytes failed "
              f"too ({type(rb).__name__}: {rb}) -- the sidecar is REPAIRED while the index "
              f"is stale, and the next write would let the stale lines win: copy "
              f"{bakdir / HOOKS_SIDECAR} to {side} before it. Backup: {bakdir}",
              file=sys.stderr)
        return 1
    print(f"refused: {first}; {side} was put back to its original bytes, so nothing "
          f"was changed -- both files are as they were before the apply. Backup: {bakdir}",
          file=sys.stderr)
    return 1


_USAGE = ("usage: python3 -m refmatrix.memory_index <memdir> [--check | --check-reach "
          "[--root <store root>] | --allow-shrink]\n"
          "       python3 -m refmatrix.memory_index --repair-cut-hooks <memdir> "
          "[--apply] [--restore <key>=<text> ...]")


def main(argv: "list[str] | None" = None) -> int:
    """The module entry. Every `--` flag is a known one or an error: HEAD
    dropped any `--` arg it did not know and rendered, so a mistyped
    `--repair-cut-hook` would have REWRITTEN the index it meant to inspect
    (bug-195, 2026-11-10)."""
    args = list(sys.argv[1:] if argv is None else argv)
    checking = applying = reach = shrink = False
    root_arg: "str | None" = None
    repair: "str | None" = None
    restores: list = []
    pos: list = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--root":
            if i + 1 >= len(args):
                print(f"--root needs a value\n{_USAGE}", file=sys.stderr)
                return 2
            root_arg = args[i + 1]
            i += 2
            continue
        if a in ("--repair-cut-hooks", "--restore"):
            if i + 1 >= len(args):
                print(f"{a} needs a value\n{_USAGE}", file=sys.stderr)
                return 2
            if a == "--restore":
                restores.append(args[i + 1])
            elif repair is not None:
                print(f"--repair-cut-hooks given twice\n{_USAGE}", file=sys.stderr)
                return 2
            else:
                repair = args[i + 1]
            i += 2
            continue
        if a == "--check":
            checking = True
        elif a == "--apply":
            applying = True
        elif a == "--check-reach":
            reach = True
        elif a == "--allow-shrink":
            shrink = True
        elif a.startswith("--"):
            print(f"unknown flag {a}\n{_USAGE}", file=sys.stderr)
            return 2
        else:
            pos.append(a)
        i += 1
    if repair is not None:
        if pos or checking:
            print(f"--repair-cut-hooks takes its memdir as its value and no other "
                  f"argument or --check\n{_USAGE}", file=sys.stderr)
            return 2
        return repair_cut_hooks(Path(repair), apply=applying, restores=restores)
    if applying or restores:
        print(f"--apply / --restore belong to --repair-cut-hooks\n{_USAGE}",
              file=sys.stderr)
        return 2
    if len(pos) != 1:
        print(_USAGE, file=sys.stderr)
        return 2
    memdir = Path(pos[0])
    if sum((checking, reach, shrink)) > 1:
        print(f"--check, --check-reach and --allow-shrink are separate runs\n{_USAGE}",
              file=sys.stderr)
        return 2
    if root_arg is not None and not reach:
        print(f"--root belongs to --check-reach\n{_USAGE}", file=sys.stderr)
        return 2
    # A plain write reports on stderr, as it always has at this entry; the others on stdout.
    rc, refused = run(memdir, check_only=checking, reach=reach, allow_shrink=shrink,
                      root=Path(root_arg) if root_arg else None,
                      out=sys.stdout if (checking or reach or shrink) else sys.stderr)
    # A refused PLAIN write exits 0 at this entry: 26.1 AC-5's tests pin it
    # (tests/test_memory_index_layout.py). `--allow-shrink` is a request for one write, so its
    # refusal exits 1 (bsd-267 M6, bug-430); `rmx memory index` exits 1 on every refusal.
    return 0 if refused and not shrink else rc


def run(memdir: Path, *, check_only: bool = False, reach: bool = False,
        allow_shrink: bool = False, root: "Path | None" = None,
        out=None) -> "tuple[int, bool]":
    """One run of the index command, for the module entry and `rmx memory index` (AC-B5): a
    write, `--check`, `--check-reach` or the one `--allow-shrink` write, its report on `out`
    (stdout by default). Returns `(exit code, refused)`: a refused write is exit 1 (bsd-267
    M6, bug-430: it exited 0), `refused` lets the module entry keep 26.1's exit for a plain
    write."""
    out = out if out is not None else sys.stdout
    if reach:
        rep = check_reach(memdir, root=root)
        print(f"{INDEX_NAME}: check-reach: {rep.checked} memories judged by "
              f"{len(rep.commands)} route command(s) run: "
              f"{'ok' if rep.ok else 'FAILED'}", file=out)
        for mid, why in rep.exempt.items():
            print(f"  exempt {mid}: {why}", file=out)
        for cmd, why in rep.failed:
            print(f"  could not run `{cmd}`: {why}", file=out)
        for mid in rep.missing:
            print(f"  unreachable {mid}: no inline line, no route returned it", file=out)
        if rep.skipped_edges:
            print(f"  {rep.skipped_edges} edge(s) mapped to no memory: a memory's rel line "
                  f"whose target is a section, a doc or an unresolved name; they set no line "
                  f"and count no inbound", file=out)
        return (0 if rep.ok else 1), False
    if check_only:
        ok = check(memdir)
        print(f"{INDEX_NAME}: {'in sync' if ok else 'STALE — run without --check'}", file=out)
        # task 26.10 D4: the class maps' findings, beside the drift verdict. A flat dir reads
        # no graph (26.7 AC-D), so its ranking leg is not run, and the line says so.
        cc = check_classes(memdir, _render_graph(memdir)
                           if memory_layout.is_organised(Path(memdir)) else None)
        for finding in cc.findings:
            print(f"{INDEX_NAME}: {finding}", file=out)
        if cc.ranking == "not checked":
            print(f"{INDEX_NAME}: ranking: not checked (no successor graph: a successor ranked "
                  f"below its target is not judged; save-state in a marked dir records it)",
                  file=out)
        return (0 if ok and not cc.findings else 1), False
    written = write(memdir, out=out, allow_shrink=allow_shrink)
    return (0 if written else 1), not written


if __name__ == "__main__":
    raise SystemExit(main())
