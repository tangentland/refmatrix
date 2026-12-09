"""GMD (Graph Markdown) ingest for refmatrix.

Parses `.gmd` / `.md` files with `gmd:` frontmatter and registers them in the
store:
  - Each `{#id}` node → entity of kind 'doc', name=<doc-id>#<node-id>.
  - Each `rel: <verb> -> <target>` → linkage (auto-create type).
  - Heading hierarchy → implicit `part-of` linkage on direct parents.
  - Frontmatter `imports:` → `imports` linkage on doc-level entity.
  - Title tokens + `alias=[...]` attribute → mentions concepts for retrieval.
  - `[[ref]]` outside rel: lines → `mentions` linkage.

This is what makes `rmx context <doc-id>#<node-id>` return a useful slice.
Node body text IS indexed: body term frequencies land as weighted `mentions`
edges through the weight-aware `bulk_link` path (0.35.0/0.36.1), which is what
`content_rank`'s BM25 scores over.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Callable, Iterable

from refmatrix.gmd_syntax import _CODE_FENCE_RE, _REL_RE
from refmatrix.memory_layout import SAVESTATE_MTYPE
from refmatrix.store import MemoryOwnershipError, Store


def _doc_content_hash(path: Path) -> str:
    """SHA1 of file bytes. Used as the resume primitive — when a file's
    hash matches the hash stored in its entity meta from a prior
    fully-completed ingest, both passes are skipped. Hash is written
    only at the END of pass2 so a crashed mid-pass2 file is re-ingested
    cleanly on resume."""
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _existing_hash_for(store: Store, name: str, kinds: tuple[str, ...]) -> str | None:
    """Read `gmd_content_hash` from an entity's meta. Returns None when
    the entity doesn't exist, has no meta, or the hash key is absent.
    Used by both the auto-resume skip path and `prestage_hashes`."""
    con = store._connect()
    placeholders = ",".join("?" * len(kinds))
    row = con.execute(
        f"SELECT meta FROM entities "
        f"WHERE partition_id=? AND kind IN ({placeholders}) AND name=? "
        f"LIMIT 1",
        (store._partition_id, *kinds, name),
    ).fetchone()
    if row is None or row[0] is None:
        return None
    try:
        meta = json.loads(row[0])
    except (ValueError, TypeError):
        return None
    h = meta.get("gmd_content_hash")
    return h if isinstance(h, str) and h else None


def _write_content_hash(store: Store, eid: int, content_hash: str) -> None:
    """Merge `gmd_content_hash` + `gmd_pass2_done=True` into an entity's
    meta JSON. Called at the END of pass2 file processing so the hash
    only marks fully-ingested state. Re-running ingest after a hash
    write is fast: hash match -> skip both passes for this file."""
    con = store._connect()
    row = con.execute(
        "SELECT meta, kind, name, path, tldr FROM entities WHERE id=?", (eid,)
    ).fetchone()
    try:
        existing = json.loads(row[0]) if row and row[0] else {}
    except (ValueError, TypeError):
        existing = {}
    if not isinstance(existing, dict):
        existing = {}
    if existing.get("gmd_content_hash") == content_hash and existing.get("gmd_pass2_done") is True:
        # Already marked with this content: a no-op, so no write -- and no
        # `updated_at` bump. A moved file re-ingested with unchanged bytes
        # (task 26.2 AC-1) would otherwise re-stale its vector on every move
        # (`pending_embeddings` reads vectors_updated_at < updated_at).
        return
    existing["gmd_content_hash"] = content_hash
    existing["gmd_pass2_done"] = True
    con.execute(
        "UPDATE entities SET meta=?, updated_at=? WHERE id=?",
        (json.dumps(existing), time.time(), eid),
    )
    con.commit()
    # Logged as the row's `entity` event (task 33.1 AC-4): it is the one write that changes a
    # re-derived memory row's meta now that an unchanged upsert logs nothing, and a replay
    # then holds the same meta as the catalog (red-331 spec issue 3).
    if row is not None:
        store._log_event("entity", kind=row[1], name=row[2], path=row[3], tldr=row[4],
                         meta=existing)


def prestage_hashes(store: Store, paths: list[Path], *,
                    kinds: tuple[str, ...] = ("memory", "doc"),
                    lenient: bool = False,
                    project_root: "Path | None" = None) -> dict:
    """Backfill `gmd_content_hash` for files whose entities are already
    fully ingested in the active partition.

    Bootstraps the resume feature without re-running the full pipeline:
    walks `paths`, matches each file by doc-id (frontmatter `id:` or
    filename stem) against the partition's `kind IN kinds` entities,
    and writes the current file hash + `gmd_pass2_done=True` into the
    entity meta. After this, the next `ingest_gmd_paths` call will
    skip files whose content hasn't changed.

    Assumes the current DB state reflects a successful ingest. If a
    prior ingest was interrupted mid-pass2 for some file, prestaging
    will mark that file as done — the file's stale rels won't be
    refreshed. Run a full `ingest_gmd_paths` over the suspect files
    instead.

    Returns `{"considered": N, "written": M, "skipped": K, "missing": K}`.
    """
    considered = written = skipped = missing = 0
    for path in paths:
        considered += 1
        try:
            doc = parse_gmd(path, lenient=lenient, project_root=project_root)
        except Exception:
            doc = None
        if doc is None:
            skipped += 1
            continue
        eid_row = store._connect().execute(
            "SELECT id, meta FROM entities "
            "WHERE partition_id=? AND name=? AND kind IN " +
            "(" + ",".join("?" * len(kinds)) + ") "
            "LIMIT 1",
            (store._partition_id, doc.doc_id, *kinds),
        ).fetchone()
        if eid_row is None:
            missing += 1
            continue
        existing_hash = None
        try:
            meta = json.loads(eid_row[1]) if eid_row[1] else {}
            if isinstance(meta, dict):
                existing_hash = meta.get("gmd_content_hash")
        except (ValueError, TypeError):
            pass
        current_hash = _doc_content_hash(path)
        if existing_hash == current_hash and current_hash:
            skipped += 1
            continue
        _write_content_hash(store, eid_row[0], current_hash)
        written += 1
    return {"considered": considered, "written": written,
            "skipped": skipped, "missing": missing}

# ---- spec syntax patterns -------------------------------------------------

_ID_RE = re.compile(r"\{#([a-z0-9][a-z0-9._/-]*)([^}]*)\}")
_WIKILINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
# The edge-line patterns live in `gmd_syntax` (task 34.2 D3): the push channels' strip reads
# them there, so the parser and the strip read one definition of an edge line.

# Inline code is matched as CommonMark backtick RUNS — an opening run of N
# backticks, not adjacent to another, closes at the next run of exactly N. The
# old single-run pattern read a double-backtick span as two empty spans and
# exposed an anchor quoted inside it. Same pattern as the vendored
# tools/gmd/lint.py and slice.py, so the three parsers agree (bug-179 R3b,
# 2026-11-09). Masking keeps the line length, so column offsets stay valid.
_INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_FRONTMATTER_DELIM = "---"
_TITLE_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{2,}")
_BODY_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_BODY_STOPWORDS = {
    "the", "and", "for", "with", "from", "this", "that", "have", "has", "had",
    "are", "was", "were", "but", "not", "any", "all", "can", "will", "would",
    "should", "could", "into", "out", "off", "via", "per", "non", "such",
    "than", "then", "when", "where", "what", "which", "while", "after", "before",
    "user", "you", "your", "they", "them", "their", "its", "it's", "don't",
    "wasn't", "isn't", "doesn't", "didn't",
}
_ATTR_LIST_RE = re.compile(r'([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)')
# GMD 0.2 (task 35.0 D2): an attribute line, the exact pattern of `tools/gmd/lint.py`'s
# `ATTR_LINE_RE` (parity: `scripts/check-gmd-parity.py` compares the two parsers' attributes).
_ATTR_LINE_RE = re.compile(r"^([a-z][a-z0-9_-]*): [ \t]*(\S.*?)[ \t]*$")
# `[[commit:<sha>]]` (D2b `#d2-edges-commit`), read in 0.2 docs only.
_COMMIT_PREFIX = "commit:"
_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{8,64}$")

# Verbs from spec §8 with their rmx linkage direction conventions.
# rmx `link(linkage, concept_id, entity_id)` packs (a, b) where the bitmap
# semantic is whatever the linkage type defines. For GMD, we always pack
# (src_node, dst_node) — query side filters by `from=` to walk forward.
RECOMMENDED_VERBS = {
    "supports", "contradicts", "derives-from", "supersedes",
    "depends-on", "instance-of", "part-of", "mentions",
    "defines", "example-of", "parent", "defined-in",
    "evidence-for", "motivates", "solves",
}


@dataclass
class GmdNode:
    id: str
    line: int
    level: int
    title: str
    parent: str | None = None
    body_lines: list[str] = field(default_factory=list)
    rels: list[tuple[int, str, str]] = field(default_factory=list)
    refs: list[tuple[int, str]] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    attrs: dict[str, str] = field(default_factory=dict)
    # GMD 0.2 (task 35.0 D2b): a `rel:` line's number -> its edge attributes, for a tail that
    # parses whole under `_ATTR_LIST_RE` (a dict keyed by line, not a fourth `rels` field: two
    # readers unpack the `(line, verb, target)` triple). Plan 36's 36.8 stores them.
    rel_attrs: dict[int, dict[str, str]] = field(default_factory=dict)


@dataclass
class GmdDoc:
    path: Path
    doc_id: str
    title: str
    gmd_version: str
    imports: list[str]
    nodes: list[GmdNode]
    tags: list[str] = field(default_factory=list)


# ---- frontmatter (minimal YAML) -------------------------------------------

def _parse_frontmatter(lines: list[str]) -> tuple[dict, int]:
    if not lines or lines[0].strip() != _FRONTMATTER_DELIM:
        return {}, 0
    fm: dict = {}
    i = 1
    list_key: str | None = None
    while i < len(lines) and lines[i].strip() != _FRONTMATTER_DELIM:
        stripped = lines[i].strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if stripped.startswith("- ") and list_key:
            fm[list_key].append(stripped[2:].strip().strip("\"'"))
            i += 1
            continue
        if ":" in stripped:
            key, _, val = stripped.partition(":")
            key, val = key.strip(), val.strip()
            if val == "":
                fm[key] = []
                list_key = key
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                fm[key] = (
                    [x.strip().strip("\"'") for x in inner.split(",") if x.strip()]
                    if inner else []
                )
                list_key = None
            else:
                fm[key] = val.strip("\"'")
                list_key = None
        i += 1
    return fm, (i + 1 if i < len(lines) else i)


class GmdFrontmatterError(ValueError):
    """A markdown file's frontmatter `id` or `title` is a non-empty list (task 31.1 R1,
    bug-244, 2026-11-29).

    WHY. `_parse_frontmatter` yields strings and lists only, and `parse_gmd` handed a list
    `id:` on as `GmdDoc.doc_id`. The per-file guards of the batch passes wrap the parse, so the
    list got past them and raised later, inside the batch, as `TypeError: cannot use 'list' as
    a dict key` (or `expected string or bytes-like object` for a list `title:`): one file made
    0.83.1's fallback register EVERY markdown file of the tree as a plain doc, on every ingest.
    Raised by the parse, the existing guards catch it and skip ONE file, named. A `ValueError`,
    so every handler that already sees a bad parse sees this one."""


# The two frontmatter keys `parse_gmd` types (task 31.1 R1). The lint's `bad-frontmatter-type`
# refuses exactly these values (R3), and `scripts/check-gmd-parity.py` checks the two agree (R5).
FRONTMATTER_STRING_KEYS = ("id", "title")


def frontmatter_type_refusal(fm: dict) -> "str | None":
    """THE rule of task 31.1 R1, on a parsed frontmatter dict: why `id` or `title` is refused,
    or None. Only a NON-EMPTY list is refused: an empty value (`id:`, `id: []`, `title:`) is
    absent, as it was before, and the fallback id and title apply (`#r1-empty`; the parser
    cannot tell `id:` from `id: []`). Every other value the minimal parser makes is a string."""
    for key in FRONTMATTER_STRING_KEYS:
        val = fm.get(key)
        if isinstance(val, list) and val:
            return f"frontmatter `{key}` must be a string, got a list: {val!r}"
    return None


def frontmatter_refusal(path: Path) -> "str | None":
    """The reason a markdown file is refused BEFORE it is parsed, as `<Class>: <message>`, or
    None (task 31.1 R1 `#r1-where`): it cannot be read as UTF-8, or its frontmatter `id` or
    `title` is a non-empty list (`frontmatter_type_refusal`, the one text `parse_gmd` raises).

    The sync route asks this before it purges anything at the path (`#r2-sync-order` step 1,
    ch-bsd r1 B1): a refusal found only by the batch GMD pass comes after `_sync_one` has run
    the path's purge and is then undone by the semantic pass's `mark_tracked`, so the next
    sync skips the file and the refusal goes quiet. A file that cannot be read at all (an
    `OSError`: it vanished or lost its permissions after the caller's `exists()`) is refused the
    same way, named, rather than raised into the caller's whole-batch transaction; the next
    sync of a vanished path purges it."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError) as e:
        return f"{type(e).__name__}: {e}"
    why = frontmatter_type_refusal(_parse_frontmatter(lines)[0])
    return f"{GmdFrontmatterError.__name__}: {why}" if why else None


def _edge_attrs(tail: "str | None") -> dict[str, str]:
    """A `rel:` line's `{...}` tail as edge attributes (D2b): `_ATTR_LIST_RE` pairs, quotes
    stripped, but only when the tail parses WHOLE (nothing but pairs and whitespace); the colon
    form `{k: "v"}` and any other unparsed tail carry none. Lint's `edge_attrs` reads the same."""
    if not tail:
        return {}
    out: dict[str, str] = {}
    pos = 0
    for m in _ATTR_LIST_RE.finditer(tail):
        if tail[pos:m.start()].strip():
            return {}
        out[m.group(1)] = m.group(2).strip().strip('"')
        pos = m.end()
    if tail[pos:].strip():
        return {}
    return out


def _heading_anchor(line: str) -> "str | None":
    hm = _HEADING_RE.match(line)
    if not hm:
        return None
    scan = _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)
    m = _ID_RE.search(scan, hm.start(2))
    return m.group(1) if m else None


def attr_blocks(lines: list[str], body_start: int) -> dict:
    """The attribute blocks of a 0.2 doc (task 35.0 D2), keyed by heading line (1-based):
    (the heading's anchor or None, [(line, key, value)], the run-on line or None).

    The twin of `tools/gmd/lint.py`'s `attr_blocks`: a candidate run starts at the first
    non-blank line after a heading and runs while each line is an attribute line or a `rel:`
    line (a blank line, a heading, a fence or EOF ends it); a run with at least one attribute
    line is the block, and a line of another shape ends it (lint's `attr-block-run-on`); a run
    of `rel:` lines only is not a block. Parity is checked, never assumed."""
    out: dict = {}
    in_code = False
    pending = None
    i, n = body_start, len(lines)
    while i < n:
        line = lines[i]
        if _CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
            pending = None
            i += 1
            continue
        if in_code:
            i += 1
            continue
        if _HEADING_RE.match(line):
            pending = (i + 1, _heading_anchor(line))
            i += 1
            continue
        if pending is None or not line.strip():
            i += 1
            continue
        head, pending = pending, None
        found: list[tuple[int, str, str]] = []
        runon = None
        j = i
        while j < n:
            ln = lines[j]
            if not ln.strip() or _HEADING_RE.match(ln) or _CODE_FENCE_RE.match(ln.strip()):
                break
            if ln.startswith("rel:"):
                j += 1
                continue
            am = _ATTR_LINE_RE.match(ln)
            if am and am.group(1) != "rel":
                found.append((j + 1, am.group(1), am.group(2)))
                j += 1
                continue
            runon = j + 1
            break
        if found:
            out[head[0]] = (head[1], found, runon)
        i = j
    return out


def _parse_attrs(raw: str) -> tuple[dict[str, str], list[str]]:
    """Return (key=value attrs, alias list extracted from alias=[...])."""
    attrs: dict[str, str] = {}
    aliases: list[str] = []
    for k, v in _ATTR_LIST_RE.findall(raw):
        v = v.strip()
        if k == "alias" and v.startswith("[") and v.endswith("]"):
            for tok in v[1:-1].split(","):
                tok = tok.strip().strip("\"'")
                if tok:
                    aliases.append(tok)
        else:
            attrs[k] = v.strip('"')
    return attrs, aliases


# ---- doc parsing ----------------------------------------------------------

def frontmatter_doc_id(fm: dict) -> "str | None":
    """The doc id a file's frontmatter gives it, or None (its path or stem names it): THE
    rule `parse_gmd` and `ingest.markdown_doc_name` share (bsd-331 M2), so every pass on every
    route names one file's doc alike. Only a GMD file (a `gmd:` key) is named by its string
    `id:`; a plain file that carries `id:` is named by its path (the lead's A5, keeping L329
    (2): two plain `README.md` with `id: readme` stay two docs). The lenient parse used to take
    any `id:`, so `rmx ingest` named such a file by its id and `rmx sync` by its path: a twin
    on every sync, tombstoned by the next ingest."""
    if "gmd" not in fm:
        return None
    doc_id = fm.get("id")
    return doc_id if isinstance(doc_id, str) and doc_id else None


def _lenient_doc_id(path: Path, project_root: "Path | None") -> str:
    """Collision-free doc id for markdown that carries no `id:` frontmatter.

    The id IS the project-relative path, which normalizes document references
    onto one rule: **an authored doc is named by its `id:`, everything else by
    its path — the same way code entities are named.**

    `path.stem` is what authored GMD falls back to, and it is fine there because
    an author picks the filename. For plain markdown it collides immediately —
    every `README.md` in a repo becomes the doc id `README`, and they would all
    upsert onto ONE entity, silently merging unrelated documents.

    A slug (`docs-architecture-decisions`) would also be unique, but it is
    synthetic: nobody would write `[[docs-architecture-decisions#ordering]]`,
    and `resolve_entity("docs/architecture/DECISIONS.md")` — the reference a
    human or an agent actually reaches for — would miss. Using the path keeps
    the natural reference working and makes anchors read as
    `docs/architecture/DECISIONS.md#ordering`.
    """
    try:
        rel = path.resolve().relative_to(Path(project_root).resolve()) \
            if project_root else Path(path.name)
    except Exception:
        rel = Path(path.name)
    return rel.as_posix() or path.name


def parse_gmd(path: Path, *, lenient: bool = False,
              project_root: "Path | None" = None,
              memory_ids: bool = False) -> GmdDoc | None:
    """Parse a GMD doc.

    Strict (default): returns None unless the file carries `gmd:` frontmatter.

    `lenient=True` parses PLAIN markdown with the same machinery. The heading
    tree, body lines, anchors and `part-of` containment all come from the
    markdown structure itself — the only things frontmatter adds are the
    explicit `id:`, `title:`, `tags:` and `imports:`, and of those only the id
    matters for correctness (see `_lenient_doc_id`). `rel:` lines are still
    read if present, so a plain file that happens to use them keeps its edges.

    This exists because the main ingest path must content-index markdown that
    is NOT authored GMD — generated reports, vendored READMEs, sub-project
    docs. Without it those files register as entities with no body terms and
    are unretrievable by their own content at any k.
    """
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    fm, body_start = _parse_frontmatter(lines)
    # Before the `gmd`-key test (task 31.1 R1 `#r1-where`), so the rule covers strict,
    # lenient and `memory_ids` parses alike, and a plain file a lenient walk reads: from here
    # on `doc_id` and `title` are always `str`. A non-UTF-8 file has already raised
    # `UnicodeDecodeError` above, as it always did.
    why = frontmatter_type_refusal(fm)
    if why:
        raise GmdFrontmatterError(why)
    if "gmd" not in fm and not lenient:
        return None
    # `memory_ids`: a curated memory file is named by its frontmatter `id`,
    # else its STEM (the memory-file rule: id == filename stem) — never the
    # path-shaped lenient id, which would name it `note.md`.
    doc_id = frontmatter_doc_id(fm) or (
        path.stem if memory_ids else
        (_lenient_doc_id(path, project_root) if lenient else path.stem))
    title = fm.get("title") or doc_id
    _tags = fm.get("tags")
    tags = _tags if isinstance(_tags, list) else []
    _imports = fm.get("imports")
    imports = _imports if isinstance(_imports, list) else []

    nodes: list[GmdNode] = []
    by_id: dict[str, GmdNode] = {}
    root = GmdNode(id="__root__", line=body_start, level=0, title=title)
    nodes.append(root)
    by_id[root.id] = root

    stack: list[GmdNode] = [root]
    current = root
    in_code = False
    auto = 0
    # GMD 0.2 (task 35.0 D1, D2): attribute blocks are read in 0.2 docs only, so every 0.1
    # doc's graph is unchanged by construction (guard G1). Their lines stay in `body_lines`
    # (the node's tldr shows them, their links are harvested) and register no anchor.
    v02 = str(fm.get("gmd")) == "0.2"
    blocks = attr_blocks(lines, body_start) if v02 else {}
    attr_lines = {ln for _h, (_a, found, _r) in blocks.items() for ln, _k, _v in found}

    for idx in range(body_start, len(lines)):
        line = lines[idx]
        line_no = idx + 1

        if _CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
            current.body_lines.append(line)
            continue
        if in_code:
            current.body_lines.append(line)
            continue

        scan = _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)

        hm = _HEADING_RE.match(line)
        if hm:
            level = len(hm.group(1))
            rest = hm.group(2)
            # The anchor is read from `scan`, as the body branch and lint read
            # it: on the raw heading a backtick-quoted `{#x}` in the title was
            # taken for the id (bug-179 R3, 2026-11-09). `scan` has the same
            # length as `line`, so the match maps onto `rest` by the heading-
            # prefix offset, and the title cuts only that one span — never
            # `_ID_RE.sub`, which would also delete the quoted `{#x}`.
            off = hm.start(2)
            idm = _ID_RE.search(scan, off)
            if idm:
                nid = idm.group(1)
                node_attrs, aliases = _parse_attrs(idm.group(2))
                a, b = idm.start() - off, idm.end() - off
                heading_text = (rest[:a] + rest[b:]).strip()
            else:
                auto += 1
                nid = f"_h{auto}"
                node_attrs, aliases = {}, []
                heading_text = rest.strip()
            if nid in by_id:
                auto += 1
                nid = f"{nid}_{auto}"
            elif idm and line_no in blocks:
                # inline pairs in written order, then the block's (D2 order); a block under
                # an unanchored heading has no owner (lint's `attr-no-anchor`)
                node_attrs = dict(node_attrs)
                for _ln, _k, _v in blocks[line_no][1]:
                    node_attrs[_k] = _v
            while stack and stack[-1].level >= level:
                stack.pop()
            parent = stack[-1] if stack else root
            node = GmdNode(
                id=nid, line=line_no, level=level,
                title=heading_text, parent=parent.id,
                attrs=node_attrs, aliases=aliases,
            )
            stack.append(node)
            nodes.append(node)
            by_id[nid] = node
            current = node
            continue

        rm = _REL_RE.match(line) if line.startswith("rel:") else None
        if rm:
            verb = rm.group(1)
            target = rm.group(2).strip()
            # One edge per target (task 35.0 D2b): `rel: v -> [[a]] [[b]] {k=v}` is two edges
            # with the same attributes, keyed by the line in `rel_attrs`.
            targets = [w.group(0) for w in _WIKILINK_RE.finditer(target)] or [target]
            for tgt in targets:
                current.rels.append((line_no, verb, tgt))
            e_attrs = _edge_attrs(rm.group(3))
            if e_attrs:
                current.rel_attrs[line_no] = e_attrs
            current.body_lines.append(line)
            continue

        current.body_lines.append(line)

        # A `rel:`-prefixed line is never a block, well-formed or not: SPEC §5
        # gives its trailing `{...}` to edge attributes. A malformed one used to
        # fall through to the anchor scan below and register its id, while lint
        # keys the same rule on the bare prefix (bug-179 R2/d8, 2026-11-09).
        # Its wikilinks are still harvested below, as before.
        is_rel_line = line.startswith("rel:") or line_no in attr_lines

        # A `{#id}` on a paragraph or list item is a NODE, not decoration.
        # GMD's primer says an anchor is "a stable node id for any heading,
        # paragraph, or list item"; `tools/gmd/lint.py` implemented that and
        # this parser did not, so for months a `rel:` edge aimed at a
        # list-item anchor linted clean and resolved to nothing in the graph.
        # 71 of the 73 anchors in workflow/bullshit/IMPRESSIONS.md — every
        # per-run `{#imp-*}` the audit ledger cites — were invisible here
        # (bug-036). Two parsers, one syntax, never compared.
        bm = None if is_rel_line else _ID_RE.search(scan)
        if bm and line.strip():
            bid = bm.group(1)
            # Never shadow an existing id: the heading branch owns collisions,
            # and a body anchor that silently displaced one would move edges.
            if bid not in by_id:
                b_attrs, b_aliases = _parse_attrs(bm.group(2))
                b_node = GmdNode(
                    id=bid, line=line_no, level=current.level + 1,
                    title=_ID_RE.sub("", line).strip().lstrip("-*").strip(),
                    parent=current.id, attrs=b_attrs, aliases=b_aliases,
                )
                b_node.body_lines.append(line)
                nodes.append(b_node)
                by_id[bid] = b_node
        # `current` is deliberately NOT reassigned. The spec attaches a `rel:`
        # to the nearest enclosing block with an id, which now includes a list
        # item — but measured over docs/, workflow/, eval/ and CLAUDE.md that
        # would move 32 of 599 existing edges (5.3%) to a different owner.
        # Making ids RESOLVABLE is reversible; re-pointing live edges is not,
        # so it is a separate decision with its own measurement (bug-036).

        for wm in _WIKILINK_RE.finditer(scan):
            current.refs.append((line_no, wm.group(1).strip()))

    return GmdDoc(
        path=path, doc_id=doc_id, title=title,
        gmd_version=str(fm.get("gmd", "lenient")),
        imports=imports, nodes=nodes, tags=tags,
    )


# ---- commit refs (task 35.0 D2b, L575) -------------------------------------

def _repo_root(path: Path) -> "Path | None":
    """Nearest ancestor holding a `.git` entry (lint's walk)."""
    start = path.resolve().parent
    for p in [start, *start.parents]:
        if (p / ".git").exists():
            return p
    return None


def _git_full_shas(root: Path, shas: list[str]) -> dict[str, "str | None"]:
    """One `git cat-file --batch-check` (5 s bound) for `<sha>^{commit}` of each sha: the full
    commit sha, or None when git answers missing or ambiguous or cannot run. The caller counts
    every None (`commit refs unresolved`)."""
    import subprocess
    out: dict[str, "str | None"] = {s: None for s in shas}
    try:
        p = subprocess.run(["git", "--git-dir", str(root / ".git"), "cat-file", "--batch-check"],
                           input="".join(f"{s}^{{commit}}\n" for s in shas),
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return out
    if p.returncode != 0:
        return out
    for sha, ln in zip(shas, p.stdout.splitlines()):
        parts = ln.split()
        if len(parts) >= 2 and parts[1] == "commit" and parts[0].startswith(sha):
            out[sha] = parts[0]
    return out


def _resolve_commit_refs(docs) -> dict:
    """`(repo root, written sha) -> full sha | None` for every well-formed commit ref of the
    batch's 0.2 docs, with one batch-check per repository."""
    by_root: dict = {}
    for doc in docs:
        if doc.gmd_version != "0.2":
            continue
        root = _repo_root(doc.path)
        if root is None:
            continue
        for node in doc.nodes:
            refs = [r for _l, _v, t in node.rels for r in _WIKILINK_RE.findall(t)]
            refs += [r for _l, r in node.refs]
            for r in refs:
                r = r.strip()
                if r.startswith(_COMMIT_PREFIX) and _COMMIT_SHA_RE.match(r[len(_COMMIT_PREFIX):]):
                    by_root.setdefault(root, set()).add(r[len(_COMMIT_PREFIX):])
    full: dict = {}
    for root, shas in by_root.items():
        for sha, f in _git_full_shas(root, sorted(shas)).items():
            full[(root, sha)] = f
    return full


def _commit_node(store: Store, doc, ref: str, commit_full: dict, stats) -> int:
    """The concept `commit/<full sha>` a commit ref links to, created here (L575): the written
    prefix is its alias, a variant concept linked `same_as` (as `add_concept` makes), so two
    prefixes of one commit are one node. A ref git cannot resolve links to
    `commit/<written form>` and is counted."""
    written = ref[len(_COMMIT_PREFIX):]
    root = _repo_root(doc.path)
    full = commit_full.get((root, written)) if root is not None else None
    if full is None:
        stats.commit_unresolved += 1
        return store.add_concept(f"commit/{written}", description=f"commit {written}")
    cid = store.add_concept(f"commit/{full}", description=f"commit {full}")
    if written != full:
        vid = store.upsert_entity(kind="concept", name=f"commit/{written}",
                                  meta={"description": f"alias of 'commit/{full}'"})
        if vid != cid:
            store.link("same_as", vid, cid)
    return cid


# ---- ref resolution -------------------------------------------------------

def _split_ref(ref: str) -> tuple[str | None, str]:
    ref = ref.strip()
    if ref.startswith("#"):
        return None, ref[1:]
    if "#" in ref:
        d, _, a = ref.partition("#")
        return d, a
    return ref, ""


def _entity_name(doc_id: str, node_id: str) -> str:
    if node_id == "__root__" or not node_id:
        return doc_id
    return f"{doc_id}#{node_id}"


_ADR_GMD_ID_RE = re.compile(r"^adr-(\d{4})-")


def _adr_slash_alias(doc_id: str) -> str | None:
    """If `doc_id` is an ADR-style GMD id like `adr-0078-json-schema-as-type-
    authority`, return the slash-form alias `adr/0078` used by the
    non-GMD ADR ingester. Allows GMD rel: edges and prose searches to
    resolve regardless of which form the caller used."""
    m = _ADR_GMD_ID_RE.match(doc_id)
    return f"adr/{m.group(1)}" if m else None


def _resolve_target_eid(
    store, eid_by_name: dict, target_name: str
) -> int | None:
    """Look up a wikilink target across this batch (`eid_by_name`) AND the
    persistent store. The batch-only dict misses any target that was
    ingested in a prior call — per-file watcher ingests and partial-tree
    invocations would silently drop every cross-file rel: edge without
    this DB fallback.

    Resolution order (bug-216 R6, 2026-11-13):
    - an ANCHORED target (`doc#id`) is a node: `concept`, then `doc`, `memory`;
    - a BARE target (`doc-id`) is the doc: `doc`, then `memory` (a doc id
      ingested with --as-memory is a `kind=memory` entity), then `concept`
      -- a concept only when no doc or memory of that name exists.
    The bare order was concept-first, so a same-named PATH-LESS concept
    (minted by a plain `[[doc-id]]` mention, by title terms, by extraction)
    won over the doc even when it was created after it: bsd-215m1 measured
    3,662 of 5,431 live `rel:` evidence rows landing path-less, 1,909+ of
    them on a doc that IS ingested. A concept hit for a bare name is never
    cached in `eid_by_name`, so the batch dict holds only docs/memories (and
    pass 1's own registrations) under a bare id."""
    eid = eid_by_name.get(target_name)
    if eid is not None:
        return eid
    bare = "#" not in target_name
    kinds = ("doc", "memory", "concept") if bare else ("concept", "doc", "memory")
    for kind in kinds:
        e = store.get_entity(kind, target_name)
        if e is not None:
            if not (bare and kind == "concept"):
                eid_by_name[target_name] = e.id  # cache for the rest of this batch
            return e.id
    return None


def _target_name(doc_id: str, ref: str) -> "tuple[str | None, str]":
    """(`target_doc`, entity name) for one wikilink ref as written in `doc_id`."""
    target_doc, anchor = _split_ref(ref)
    if target_doc is None:
        return None, _entity_name(doc_id, anchor)
    return target_doc, (_entity_name(target_doc, anchor) if anchor else target_doc)


def _resolve_ref(store, eid_by_name: dict, target_doc: "str | None",
                 target_name: str) -> "int | None":
    """`_resolve_target_eid` plus the ADR slug/slash bridge: a wikilink like
    [[adr-0078-json-schema-as-type-authority]] also resolves against the
    non-GMD ADR ingester's `adr/0078` entity."""
    eid = _resolve_target_eid(store, eid_by_name, target_name)
    if eid is None and target_doc:
        slash = _adr_slash_alias(target_doc)
        if slash:
            eid = _resolve_target_eid(store, eid_by_name, slash)
    return eid


def resolve_pending_refs(store: Store, names: "set[str]", eid_by_name: dict,
                         stats: "IngestStats") -> None:
    """Resolve the pending `rel:` rows whose target is one of `names` -- the
    docs / memories / anchors this ingest just registered (bug-216 R10,
    2026-11-13). Each resolved row becomes its edge plus its evidence row and
    is deleted; a row whose SOURCE no longer exists is deleted and counted as
    dropped (the purge removes them too -- this is the second safeguard, for
    a source removed by a path that does not run `purge_entity`). A row whose
    target still does not resolve stays pending.

    WHY: GMD ingest skips unchanged files and nothing retried a dangling
    target when it appeared. A pending row exists only for a citer this code
    (re)processed, though: the citers an older build ingested carry none and a
    matching GMD content hash, so un-ignoring the rule docs (R4) binds them
    only after `rmx reingest --force --no-sessions` re-processes every citer
    (ruling L81 S1 / L86); from then on a late target binds here with no edit
    to its citers."""
    rows = store.pending_refs_for(names)
    for row in rows:
        src = row["source_id"]
        if not store.entity_exists(src):
            store.delete_pending_ref(row)
            stats.pending_dropped += 1
            continue
        target_doc, _anchor = _split_ref(row["ref"])
        tgt = _resolve_ref(store, eid_by_name, target_doc, row["target_name"])
        if tgt is None:
            continue
        store.delete_pending_ref(row)
        if tgt == src:
            # a root-mirror row whose target turned out to be the doc itself
            continue
        store.link(row["linkage"], src, tgt, weight=row["weight"])
        store.add_evidence(row["linkage"], src, tgt, file=row["file"], line=row["line"],
                           detail=row["detail"])
        stats.pending_resolved += 1
        stats.rels += 1


# ---- what an edit removed (task 31.1 R6) -----------------------------------

# How many removed names one report spells out; the rest are counted. The cap
# `report()` puts on `skipped_unparseable` (amended 2026-11-26, L295 (5)).
ANCHORS_REMOVED_NAMES_SHOWN = 20


def anchors_removed_lines(n: int, names: "list[str]") -> "list[str]":
    """`anchors_removed: N` and one line per removed name, capped at 20 with the
    remainder counted; nothing when N is 0. ONE wording for every route that
    re-derives a GMD file: the bridge / `ingest-gmd` report, `rmx sync` and
    `rmx ingest` (#r6-removed-how; ruling L305: the count and the name on
    every route)."""
    if not n:
        return []
    lines = [f"anchors_removed: {n} (rows the edited GMD text no longer names, "
             f"removed with their links; inbound rel: lines left pending)"]
    for name in names[:ANCHORS_REMOVED_NAMES_SHOWN]:
        lines.append(f"  {name}")
    if len(names) > ANCHORS_REMOVED_NAMES_SHOWN:
        lines.append(f"  ... and {len(names) - ANCHORS_REMOVED_NAMES_SHOWN} more")
    return lines


def _stale_gmd_rows(store: Store, path: Path, resolved: str, doc: "GmdDoc", *,
                    as_memory: bool) -> "list[tuple[int, str, str]]":
    """`(id, kind, name)` of every GMD row at `path` (literal or resolved) that
    the new parse `doc` did not produce (#r6-removed-rows). Called after pass 1
    wrote the new parse, so every row the parse names already carries this path.

    - an anchor concept (`meta.gmd_node`) whose name is not one of the parse's
      node names. On the bridge (`as_memory`) only this memory's own
      `<id>#...` anchors are judged (#r6-removed-bridge): the memory's own
      re-derive decides from its new text, NOT through `purge_path`'s memory
      keep, which is why a heading deleted in place used to stay (bug-206). On
      a non-memory route an anchor a bridged memory owns is never selected
      (`Store._memory_owned_anchor_ids`, 26.2's ownership rule);
    - on a non-memory route, a GMD `doc` row (one this pass wrote: its `meta`
      carries `gmd_version`) whose name is not the new doc id: the row a
      changed `id:` leaves behind. The file's relpath row is never one: the
      semantic pass writes it with no `gmd_version` (and where a lenient doc's
      id IS its relpath, it is the new doc id). A `memory` row is never
      selected, whatever the file's `id:` now says (forgetting a memory is
      `forget_memory`'s)."""
    keep = {doc.doc_id} | {_entity_name(doc.doc_id, nd.id) for nd in doc.nodes}
    paths = sorted({str(path), resolved})
    con = store._connect()
    found = [(int(r[0]), str(r[1]), str(r[2]), r[3]) for r in con.execute(
        "SELECT id, kind, name, meta FROM entities WHERE partition_id = ? "
        f"AND path IN ({', '.join('?' for _ in paths)}) AND kind IN ('concept', 'doc') "
        "ORDER BY id", (store._partition_id, *paths)).fetchall()]
    out: list[tuple[int, str, str]] = []
    for eid, kind, name, meta_json in found:
        if name in keep:
            continue
        try:
            meta = json.loads(meta_json) if meta_json else {}
        except (TypeError, ValueError):
            meta = {}
        if not isinstance(meta, dict):
            meta = {}
        if kind == "concept":
            if not meta.get("gmd_node"):
                continue
            if as_memory and not name.startswith(f"{doc.doc_id}#"):
                continue
            out.append((eid, kind, name))
        elif not as_memory and "gmd_version" in meta:
            out.append((eid, kind, name))
    if not as_memory:
        owned = store._memory_owned_anchor_ids(
            str(path), out, caller=f"the GMD removal step for {str(path)!r}")
        out = [r for r in out if r[0] not in owned]
    return out


def _remove_stale_gmd_rows(store: Store, rows: "list[tuple[int, str, str]]",
                           stats: "IngestStats") -> None:
    """Remove `rows` (`_stale_gmd_rows`) with their links (#r6-removed-how) and
    turn each inbound `rel:` line into a pending row (#r6-removed-inbound).

    Per row, BEFORE its purge: its `rel:` evidence at either end is taken
    (`Store.take_rel_evidence_at`, the edge weight read with it); every
    inbound row whose citer is not itself being removed becomes one
    `add_pending_ref` with the fields of #r6-removed-fields -- `target_name`
    the removed row's own entity name (never the link as written: once 31.6
    binds `[[A#sec]]` to `adoc#sec` the two differ, and `resolve_pending_refs`
    retries only names a batch registers), `ref` the link as written (from the
    evidence detail, a ` (root-mirror)` marker stripped), and `detail` the
    evidence row's own, so a root-level line gets two rows. The line then
    counts as unresolved, and binds with no edit to the citer when the row
    comes back (bug-216 R10's rule). Then one `purge_entity` per row, every
    vector in ONE batched Lance delete (bug-085)."""
    if not rows:
        return
    removing = {eid for eid, _k, _n in rows}
    for eid, _kind, name in rows:
        for ev in store.take_rel_evidence_at(eid):
            # an outgoing row (the removed row is the citer) or a citer this
            # step removes too: no pending row (its purge would drop it anyway)
            if ev["concept_id"] in removing:
                continue
            detail = ev["detail"] or ""
            ref = detail.split("-> ", 1)[1] if "-> " in detail else name
            ref = ref.removesuffix(" (root-mirror)")
            if store.add_pending_ref(ev["concept_id"], ev["linkage"], name, ref=ref,
                                     file=ev["file"], line=ev["line"],
                                     weight=ev["weight"], detail=ev["detail"]):
                stats.pending_recorded += 1
    ids_by_kind: dict[str, list[int]] = {}
    for eid, kind, _name in rows:
        ids_by_kind.setdefault(kind, []).append(eid)
    store._drop_lance_for_purge_batch(ids_by_kind)
    for eid, _kind, name in rows:
        store.purge_entity(eid, _skip_lance=True)
        stats.anchors_removed += 1
        stats.anchors_removed_names.append(name)


# The GMD-produced linkages a re-derive clears on the rows it keeps (bug-352,
# ruling L325 (1)): where the kept row is the `entity_id` (the term / tag /
# title-token concept links INTO it), and where it is the `concept_id` (its
# hierarchy and import links OUT of it). Its outgoing `rel:` edges go by
# evidence key; `coref` is cleared in pass 1, where it is rewritten.
# `same_as` is not here: the ADR alias is a function of the doc id, so an
# in-place re-derive cannot leave a stale one, and canon `same_as` links on the
# same row are not the GMD pass's to delete.
_GMD_INTO_ROW = ("mentions", "titles", "aliases", "lead")
_GMD_OUT_OF_ROW = ("part-of", "imports")


def kept_other_end_sql(alias: str, n_rows: int) -> str:
    """The SQL condition under which a link a re-derive would clear is KEPT,
    judged on its OTHER end `alias` (an `entities` alias); `n_rows` `?`
    placeholders follow for the re-derived doc's own row ids.

    Rulings L328 / L330 (1), 2026-11-29: the catalog keeps no provenance for the
    body-link types (`rmx link` writes no evidence row), so the pin is the
    provenance, per the `rmx link` / `--no-protect` contract. A link is kept
    when its other end is a learned `query/...` concept, or is pinned --
    directly, or through the canonical its `same_as` names (`rmx add concept
    note-manual` pins `note_manual`; `rmx link note-manual X` links the dash
    variant) -- AND lies outside the doc's own rows. A link between two rows of
    the doc being re-derived (part-of child -> parent) is the GMD pass's and is
    cleared whatever either row's pin (L326: a pin keeps the row, never its
    stale links). A default manual link between two rows of one doc is the
    stated under-match (bsd-311r6 c-B1)."""
    marks = ", ".join("?" for _ in range(n_rows))
    return (f"({alias}.name LIKE 'query/%' OR ((COALESCE({alias}.protected, 0) = 1 "
            f"OR EXISTS (SELECT 1 FROM entity_links sa "
            f"JOIN linkage_types slt ON slt.id = sa.linkage_id "
            f"JOIN entities cc ON cc.id = sa.entity_id "
            f"WHERE sa.concept_id = {alias}.id AND slt.name = 'same_as' "
            f"AND COALESCE(cc.protected, 0) = 1)) "
            f"AND {alias}.id NOT IN ({marks})))")


def _clear_previous_links(store: Store, row_ids: "list[int]", file: str, *,
                          into: "tuple[str, ...]" = _GMD_INTO_ROW,
                          out_of: "tuple[str, ...]" = _GMD_OUT_OF_ROW,
                          with_rel: bool = True):
    """The `Store.replacing_links` scope over the links the PREVIOUS version of
    `file` wrote on its kept rows `row_ids` (the doc-level row and its anchors):
    the re-derive that runs inside it writes exactly this version's, and its exit
    writes only the difference (task 33.1 D3, bug-517: until then this unlinked
    them all and the pass linked them again, an `unlink` and a `link` event per
    unchanged edge). The scope's `cleared` is the links removed.

    bug-352 (bsd-311r6 r1 B1, ruling L325 (1), 2026-11-27): before R6 the GMD
    dispatch's whole-path purge removed them; R6 keeps the rows in place and
    pass 2 only adds, so an edit kept its old body terms, title tokens, parent
    and deleted `rel:` edges -- BM25 ranked an anchor for words it no longer
    holds, and the typed graph kept edges the text deleted.

    Both legs keep what `kept_other_end_sql` keeps (L328, L330 (1)): the `into`
    linkages judge the concept end, the `out_of` linkages the entity end, so a
    default `rmx link --type part-of adoc#sec edoc` survives while the doc's
    own `part-of child -> parent` is cleared. Inbound edges are never selected
    (their linkages are not here). The doc's own outgoing `rel:` edges go by
    evidence key: every `rel:` evidence row of `file` whose citing side is a
    kept row (the evidence itself is cleared by pass 2's `clear_rel_evidence`)."""
    if not row_ids:
        return store.replacing_links(())
    con = store._connect()
    marks = ", ".join("?" for _ in row_ids)
    n = len(row_ids)
    rows: list[tuple[str, int, int]] = []
    if into:
        rows += [(r[0], int(r[1]), int(r[2])) for r in con.execute(
            f"SELECT lt.name, el.concept_id, el.entity_id FROM entity_links el "
            f"JOIN linkage_types lt ON lt.id = el.linkage_id "
            f"JOIN entities c ON c.id = el.concept_id "
            f"WHERE el.entity_id IN ({marks}) "
            f"AND lt.name IN ({', '.join('?' for _ in into)}) "
            f"AND NOT {kept_other_end_sql('c', n)}",
            (*row_ids, *into, *row_ids)).fetchall()]
    if out_of:
        rows += [(r[0], int(r[1]), int(r[2])) for r in con.execute(
            f"SELECT lt.name, el.concept_id, el.entity_id FROM entity_links el "
            f"JOIN linkage_types lt ON lt.id = el.linkage_id "
            f"JOIN entities t ON t.id = el.entity_id "
            f"WHERE el.concept_id IN ({marks}) "
            f"AND lt.name IN ({', '.join('?' for _ in out_of)}) "
            f"AND NOT {kept_other_end_sql('t', n)}",
            (*row_ids, *out_of, *row_ids)).fetchall()]
    if with_rel:
        rows += [(r[0], int(r[1]), int(r[2])) for r in con.execute(
            f"SELECT DISTINCT lt.name, ev.concept_id, ev.entity_id FROM linkage_evidence ev "
            f"JOIN linkage_types lt ON lt.id = ev.linkage_id "
            f"WHERE ev.file = ? AND ev.detail LIKE 'rel: %' AND ev.concept_id IN ({marks})",
            (file, *row_ids)).fetchall()]
    return store.replacing_links(rows)


# ---- ingest ---------------------------------------------------------------

@dataclass
class IngestStats:
    docs: int = 0
    nodes: int = 0
    rels: int = 0
    mentions: int = 0
    linkage_types_added: set[str] = field(default_factory=set)
    unresolved: list[tuple[Path, int, str]] = field(default_factory=list)
    # Files the pass-1 loop did NOT ingest, COUNTED (plan-5 task 5.1: the
    # 0.66.1 bridge skipped 21 memory files with a bare `continue`, and the
    # SessionStart recall said "no memories" on a store that was behind).
    skipped_non_gmd: int = 0                       # strict mode: no `gmd:` frontmatter
    skipped_unparseable: list[tuple[Path, str]] = field(default_factory=list)
    skipped_index: list[str] = field(default_factory=list)   # MEMORY.md: an index, not a memory
    # --as-memory replaces a prior kind='doc' entity; a purge that failed is counted (bug-111).
    doc_drop_failed: list[tuple[Path, str]] = field(default_factory=list)
    # Task 26.2 (2026-11-10): the path-aware resume gate's terms. A memory file
    # whose stored `source_path` disagrees with its resolved path is re-ingested
    # once and lands in exactly ONE term, by the stored path's shape (spec
    # #impl-notes-r5 m3): missing or symlink-form -> `stale_before`; a real,
    # different path -> `moved`. `moved_legacy` is a ROW count: the other rows
    # (legacy `memory_sync_disk` duplicates) on a moved file's old path,
    # refreshed with it (AC-1b, r6-lite n2). `forced` counts save-states 26.5
    # AC-5 forces through the gate; nothing forces yet, so it reads 0 until
    # 26.5 lands -- it is printed so the post-apply comparison (26.8) has the
    # same four terms before and after. `skipped_unchanged`: files the gate
    # skipped (hash match, and in an organised memdir a literal path match).
    moved: int = 0
    stale_before: int = 0
    forced: int = 0
    moved_legacy: int = 0
    skipped_unchanged: int = 0
    # AC-4: an id claimed by two or more files in one walk -- neither is
    # written; `(id, [paths])`, in walk order.
    duplicate_ids: list[tuple[str, list[Path]]] = field(default_factory=list)
    # An unreadable `.memory-layout` met by the gate (the path-aware rule was
    # applied there; `_OrganisedDirs`), named in the report.
    marker_errors: list[str] = field(default_factory=list)
    # bug-669: the paths a `cancel_check` left unstarted (pass 1 never begun), in walk order.
    cancelled_unstarted: list[Path] = field(default_factory=list)
    # Task 26.4 AC-1 (ADR-0005 #authority, 2026-11-11): a save-state file
    # (`memory_layout.is_savestate_path`) is stored as `session/recall-state`
    # whatever its frontmatter says. Each override is `(id, from, to)`, where
    # `from` is the type the row would have carried (the frontmatter's, or the
    # bridge default when the file has none). Counted and named, never silent:
    # the disagreement between disk and store is said until the file is fixed.
    mtype_normalised: list[tuple[str, str, str]] = field(default_factory=list)
    # bug-216 R10: unresolved `rel:` lines recorded as pending; pending lines
    # this ingest resolved (their target arrived); pending rows dropped
    # because their source entity is gone. bug-216 R7: `denotes` links added.
    pending_recorded: int = 0
    pending_resolved: int = 0
    pending_dropped: int = 0
    # task 35.0 (D2b `#d2-edges-commit`, L575): `[[commit:<sha>]]` refs (0.2 docs) that git
    # could not resolve, linked to `commit/<written form>`; counted and printed, never silent.
    commit_unresolved: int = 0
    denotes_added: int = 0
    # bug-667 (L598): resolved prose wikilinks linked to the node they resolve to,
    # `mentions(target, source)`; printed by `report()`, carried by `as_dict()`.
    wikilink_edges: int = 0
    # bug-667: bare-anchor concepts (`b_1`, `why`) this ingest marked noise because no
    # producer but a wikilink links them, and those it unmarked because one now does
    # (`judge_bare_anchor_noise`). Only the concepts this GMD ingest touched are judged, and
    # a NULL-weight `mentions` from SQL body refs, pseudo type refs or a learned grep hit
    # counts as a wikilink, not as another producer (bug-728).
    anchor_noise_marked: int = 0
    anchor_noise_unmarked: int = 0
    # Task 31.1 R6 (#r6-removed-how, bug-206 / bug-264, 2026-11-27): the rows a
    # re-derived file's new text no longer names -- the anchors an edit deleted
    # and the `doc` row (with its anchors) a changed `id:` left behind --
    # removed with their links. The count is exact; the names, in removal order.
    anchors_removed: int = 0
    anchors_removed_names: list[str] = field(default_factory=list)
    # bug-352 (L325 (1)): links the previous version of a re-derived file wrote
    # on the rows it keeps, cleared before this version's are written.
    links_cleared: int = 0
    # Ruling L322 (26.2 r2 #s2-1's rule, kept under R6): a file whose removal
    # step cannot decide memory ownership (`MemoryOwnershipError`) is refused
    # PER PATH -- nothing removed, no pass 2, no content hash, so the next run
    # retries it -- and the rest of the batch commits. `[path, message]`, the
    # shape `sync`'s `memory_ownership_errors` carries.
    memory_ownership_refused: list[list[str]] = field(default_factory=list)

    @property
    def refresh_pending(self) -> int:
        """AC-3's pre-registered quantity (r6-lite n2): the three file terms +
        `moved_legacy`. 26.5 AC-8 re-exports the same number."""
        return self.moved + self.stale_before + self.forced + self.moved_legacy

    def as_dict(self) -> dict:
        """The counters, structurally — for the daemon result and the
        bridge's callers (ch-bsd plan-5 #m-7: no report scraping).

        EVERY field, so a counter added later cannot be left out (bsd-350 B1, 2026-12-08:
        `commit_unresolved` and `linkage_types_added` were counted, printed by `report()` and
        missing here, bug-258's mechanism again). The keys below keep the shapes their
        consumers read (`unresolved` is a count); any other field goes in as plain JSON."""
        out = self._shaped()
        for f in fields(self):
            if f.name not in out:
                out[f.name] = _plain(getattr(self, f.name))
        return out

    def log_tokens(self, skip: "tuple[str, ...]" = ()) -> str:
        """Every nonzero field as ` <name>=<n>` (n a container's length), for a log line on a
        route that prints no report (bsd-350 B1 pass 2, the lead's ruling after A5): the
        daemon's watch flush and the edit hook's async flush write only `_sync_paths`'
        `sync.log` line, so a counter left off it reached no surface. Every field, so a counter
        added later is on the line too; `skip` names fields the line already carries."""
        out = []
        for f in fields(self):
            if f.name in skip:
                continue
            v = getattr(self, f.name)
            n = len(v) if isinstance(v, (list, tuple, set, frozenset, dict)) else v
            if isinstance(n, bool):
                n = int(n)
            if isinstance(n, int) and n:
                out.append(f" {f.name}={n}")
        return "".join(out)

    def _shaped(self) -> dict:
        return {"docs": self.docs, "nodes": self.nodes, "rels": self.rels,
                "mentions": self.mentions, "unresolved": len(self.unresolved),
                "skipped_non_gmd": self.skipped_non_gmd,
                "skipped_unparseable": [[str(p), e] for p, e in self.skipped_unparseable],
                "skipped_index": list(self.skipped_index),
                "doc_drop_failed": [[str(p), e] for p, e in self.doc_drop_failed],
                "moved": self.moved, "stale_before": self.stale_before,
                "forced": self.forced, "moved_legacy": self.moved_legacy,
                "skipped_unchanged": self.skipped_unchanged,
                "duplicate_ids": [[i, [str(p) for p in ps]]
                                  for i, ps in self.duplicate_ids],
                "marker_errors": list(self.marker_errors),
                "mtype_normalised": [[i, f, t] for i, f, t in self.mtype_normalised],
                "pending_recorded": self.pending_recorded,
                "pending_resolved": self.pending_resolved,
                "pending_dropped": self.pending_dropped,
                "denotes_added": self.denotes_added,
                "anchors_removed": self.anchors_removed,
                "anchors_removed_names": list(self.anchors_removed_names),
                "links_cleared": self.links_cleared,
                "memory_ownership_refused": [list(r) for r in self.memory_ownership_refused]}

    def refresh_lines(self, *, always: bool = False) -> list[str]:
        """`<term>: N` for the four refresh terms (AC-3). The bridge report
        prints the non-zero ones; `--dry-run` prints all four plus
        `refresh_pending` (`always=True`)."""
        terms = [("moved", self.moved), ("stale_before", self.stale_before),
                 ("forced", self.forced), ("moved_legacy", self.moved_legacy)]
        lines = [f"{t}: {n}" for t, n in terms if always or n]
        if always:
            lines.insert(0, f"refresh_pending: {self.refresh_pending}")
        return lines

    def duplicate_lines(self) -> list[str]:
        """AC-4: the refused ids, every claiming path named (never truncated:
        each one is a memory that did not reach the store)."""
        if not self.duplicate_ids:
            return []
        lines = [f"duplicate_ids: {len(self.duplicate_ids)} (neither file written; "
                 f"give each memory its own frontmatter id)"]
        for i, ps in self.duplicate_ids:
            lines.append(f"  {i}: " + ", ".join(str(p) for p in ps))
        return lines

    def mtype_normalised_lines(self) -> list[str]:
        """Task 26.4 AC-1: `mtype_normalised: N` and one line per overridden id
        (never truncated -- each is a file whose type disagrees with its row
        until `rmx memory organise --apply` corrects it, 26.5)."""
        if not self.mtype_normalised:
            return []
        lines = [f"mtype_normalised: {len(self.mtype_normalised)} (save-state stored as "
                 f"session/recall-state; its file says otherwise)"]
        for i, frm, to in self.mtype_normalised:
            lines.append(f"  {i}: {frm} -> {to}")
        return lines

    def report(self) -> str:
        lines = [
            f"ingested {self.docs} doc(s), {self.nodes} node(s), "
            f"{self.rels} rel: edge(s), {self.mentions} mention(s)",
            f"skipped_non_gmd: {self.skipped_non_gmd}",
            f"skipped_unparseable: {len(self.skipped_unparseable)}",
        ]
        if self.skipped_unchanged:
            lines.append(f"skipped_unchanged: {self.skipped_unchanged}")
        lines.extend(self.refresh_lines())
        lines.extend(self.duplicate_lines())
        lines.extend(self.mtype_normalised_lines())
        for err in self.marker_errors:
            lines.append(f"marker_error: {err}")
        if self.skipped_index:
            lines.append(f"skipped_index: {len(self.skipped_index)} "
                         f"({', '.join(self.skipped_index)})")
        for p, err in self.skipped_unparseable[:20]:
            lines.append(f"  {p}: {err}")
        if len(self.skipped_unparseable) > 20:
            lines.append(f"  ... and {len(self.skipped_unparseable) - 20} more")
        if self.doc_drop_failed:
            lines.append(f"doc_drop_failed: {len(self.doc_drop_failed)}")
            for p, err in self.doc_drop_failed[:20]:
                lines.append(f"  {p}: {err}")
        if self.linkage_types_added:
            lines.append(
                "new linkage types: "
                + ", ".join(sorted(self.linkage_types_added))
            )
        if self.commit_unresolved:
            lines.append(f"commit refs unresolved: {self.commit_unresolved} (outside a git "
                         f"checkout, or git answered missing or ambiguous: linked to "
                         f"commit/<written form>)")
        if self.pending_resolved:
            lines.append(f"pending refs resolved: {self.pending_resolved} "
                         f"(their target was ingested)")
        if self.pending_dropped:
            lines.append(f"pending refs dropped: {self.pending_dropped} "
                         f"(their source entity is gone)")
        if self.denotes_added:
            lines.append(f"denotes links added: {self.denotes_added}")
        if self.wikilink_edges:
            lines.append(f"wikilink edges: {self.wikilink_edges}")
        if self.anchor_noise_marked or self.anchor_noise_unmarked:
            lines.append(f"bare-anchor concepts marked noise: {self.anchor_noise_marked}, "
                         f"unmarked: {self.anchor_noise_unmarked}")
        lines.extend(anchors_removed_lines(self.anchors_removed, self.anchors_removed_names))
        if self.links_cleared:
            lines.append(f"links_cleared: {self.links_cleared} (the previous version's GMD "
                         f"links on re-derived rows)")
        if self.memory_ownership_refused:
            lines.append(f"memory_ownership_refused: {len(self.memory_ownership_refused)} "
                         f"(file(s) not re-derived; their entities kept)")
            for path, msg in self.memory_ownership_refused:
                lines.append(f"  {path}: {msg}")
        if self.unresolved:
            lines.append(f"unresolved refs: {len(self.unresolved)}"
                         + (f" ({self.pending_recorded} rel: line(s) recorded as pending: "
                            f"they resolve when their target is ingested)"
                            if self.pending_recorded else ""))
            for p, ln, r in self.unresolved[:10]:
                lines.append(f"  {p}:{ln}: [[{r}]]")
            if len(self.unresolved) > 10:
                lines.append(f"  ... and {len(self.unresolved) - 10} more")
        return "\n".join(lines)


def _plain(v):
    """A stats field as plain JSON: a set sorted, a path a string, containers element-wise."""
    if isinstance(v, (set, frozenset)):
        return sorted(_plain(x) for x in v)
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, Path):
        return str(v)
    return v


def _doc_authority(doc) -> float:
    """Source-authority multiplier for a GMD doc's typed `rel:` edges.

    An ADR's `supersedes`/`implements`/`depends-on` is a decision record;
    a design doc's is a commitment; ordinary prose is baseline. Applies to
    rel: edges ONLY — the mentions/content channels carry term frequency
    and must stay multiplier-free. Env-tunable: RMX_ADR_AUTHORITY (3.0),
    RMX_DESIGN_AUTHORITY (1.5)."""
    import os as _os
    tags = {str(tg).lower() for tg in (doc.tags or [])}
    path_l = str(doc.path).lower()
    try:
        adr = float(_os.environ.get("RMX_ADR_AUTHORITY", "3.0") or "3.0")
    except ValueError:
        adr = 3.0
    try:
        design = float(_os.environ.get("RMX_DESIGN_AUTHORITY", "1.5") or "1.5")
    except ValueError:
        design = 1.5
    if "adr" in tags or "/adr/" in path_l:
        return adr
    if tags & {"design", "plan", "architecture"}:
        return design
    return 1.0


def _ensure_linkage(store: Store, verb: str, stats: IngestStats) -> None:
    """Ensure linkage type exists; record in stats if newly created."""
    try:
        store.get_linkage_id(verb)
    except KeyError:
        store.add_linkage_type(
            verb, directed=True,
            description=f"GMD verb '{verb}'",
        )
        stats.linkage_types_added.add(verb)


def _title_concept_tokens(title: str) -> list[str]:
    """Identifier-shaped tokens from a heading title for retrieval surfaces.

    Stopword-filtered on the same list as the body TF pass. Without this,
    a prose heading ("What the config does after boot") files `What`, `the`,
    `after` as weight-2.0 `mentions` concepts — they then dominate the
    `mentions` walk on the doc entity and pull in unrelated nodes from other
    repos that happen to share a common word."""
    return [t for t in _TITLE_TOKEN_RE.findall(title)
            if t.lower() not in _BODY_STOPWORDS]


def _body_term_frequencies(body_lines: list[str]) -> dict[str, int]:
    """TF map over node body. Lowercase, stopword-filtered, length>=3."""
    tf: dict[str, int] = {}
    for line in body_lines:
        if line.startswith("rel:"):
            continue
        for m in _BODY_TOKEN_RE.findall(line):
            t = m.lower()
            if len(t) < 3 or t in _BODY_STOPWORDS:
                continue
            tf[t] = tf.get(t, 0) + 1
    return tf


# How many leading body lines count as the "lead" of a node.
_LEAD_LINES = 3


def _body_terms_on() -> bool:
    """Emit the per-node body term-frequency sweep. ON by default.

    `RMX_GMD_BODY_TERMS=0` ingests a document's STRUCTURE without its PROSE:
    entities, `part-of` containment, title tokens, aliases, tags and every
    `rel:` edge still land; only the body tf sweep is skipped.

    This exists for operational content — plans, handoffs, session summaries.
    The standing rule keeps that material out of the concept graph because it
    "co-mentions nearly everything, so it dominates co-mention weights and
    drowns out specs/code". That objection is specifically about BODY TERMS.
    A plan's durable residue is its decisions and its `supersedes` /
    `implements` / `depends-on` edges, which outlive the process narrative and
    carry none of the co-mention mass. This flag keeps the second and drops
    the first."""
    return os.environ.get("RMX_GMD_BODY_TERMS", "1") not in ("0", "false", "False")


def _coref_on() -> bool:
    """Resolve pronouns to antecedents during the memory ingest and emit the
    counts as a `coref` linkage (see coref.py). OFF by default until the
    retrieval effect is measured; `RMX_INGEST_COREF=1` enables. The stored
    resolutions also let the embedder substitute antecedents into the text
    it encodes, so both channels ride one sidecar."""
    return os.environ.get("RMX_INGEST_COREF", "0") not in ("0", "false", "False")


def _lead_terms_on() -> bool:
    """Record which terms appear in a node's OPENING lines, as a `lead`
    linkage. OFF by default; `RMX_LEAD_TERMS=1` enables. Requires re-ingest.

    `_body_term_frequencies` is position-blind: a term on line 1 and a term on
    line 400 produce the same tf and are indistinguishable afterwards. Lead
    position is one of the oldest signals in IR — prose states its subject
    early — and it is free to capture here because the parser already has the
    body split into lines.

    Recorded as a LINKAGE, not folded into `mentions.weight`, for the same
    reason title tokens should not be: `weight` is read as term frequency by
    BM25 and summed into document length, so an importance judgement placed
    there is both saturated and self-penalising.

    ON by default as of the measurement below — the only structural signal of
    eight that this corpus could test AND that paid. MemAware `context`,
    90 HELD-OUT questions (disjoint from the set the boost weight was tuned
    on): MRR 0.206 -> 0.248 (+20%), hit@20 0.378 -> 0.511 (+35%). The gain
    replicates the tuning set's +21% MRR, so it is not selection.

    Costs ~7% more edges (44.5k `lead` rows on a 1307-document corpus) and
    needs a re-ingest before an existing store benefits.
    `RMX_LEAD_TERMS=0` opts out."""
    return os.environ.get("RMX_LEAD_TERMS", "1") not in ("0", "false", "False")


def _lead_term_keys(body_lines: list[str]) -> set[str]:
    """Terms occurring in the first `_LEAD_LINES` non-empty, non-`rel:` lines."""
    lead: list[str] = []
    for line in body_lines:
        if not line.strip() or line.startswith("rel:"):
            continue
        lead.append(line)
        if len(lead) >= _LEAD_LINES:
            break
    return set(_body_term_frequencies(lead))


def _title_phrases_on() -> bool:
    """Emit the multi-word structure of a HEADING as `phrase/*` concepts.
    OFF by default; `RMX_TITLE_PHRASES=1` enables. Requires re-ingest.

    Distinct from the body phrase miner that was measured and closed. That one
    mined prose automatically: 549k keys, 82% hapax, no reachability gain.
    A title is the opposite population -- author-ASSERTED, curated, and tiny
    (1626 title tokens over 811 nodes on the MemAware corpus, so ~1.3k pairs
    against the body miner's 549k). `_title_concept_tokens` currently shreds
    "Worker lifecycle" into two independent concepts and discards the fact
    that a human wrote them as a unit.

    The reachability ceiling still applies -- a pair's documents are a subset
    of its tokens' -- so this cannot move hit@20. It can only move ranking, by
    separating documents that merely share both words from the one actually
    about the pair. That is the metric the mined version lost on, and it lost
    there because of volume, which is the objection this population does not
    have."""
    return os.environ.get("RMX_TITLE_PHRASES", "0") not in ("0", "false", "False")


def _title_phrase_keys(title: str) -> list[str]:
    """Alphabetized co-occurring token pairs from a heading, same identity the
    body miner uses (see `ingest.text_phrases`) so the two agree on what a
    phrase key looks like."""
    from refmatrix.ingest import text_phrases
    toks = _title_concept_tokens(title)
    if len(toks) < 2:
        return []
    return list(text_phrases(" ".join(toks), stop=frozenset()))


def _split_title_links() -> bool:
    """Write title tokens and aliases as their own linkages instead of as
    weighted `mentions`. OFF by default; `RMX_SPLIT_TITLE_LINKS=1` enables.

    `mentions.weight` is read as TERM FREQUENCY by `content_rank`'s BM25 (and,
    summed, as document length). Writing 2.0 for a title token and 3.0 for an
    alias puts an importance judgement into a frequency field, and the two are
    then indistinguishable downstream: a stored 3.0 could mean "occurred three
    times" or "is an alias", and nothing can tell them apart afterwards.

    It is not a rounding error either. Measured on the MemAware corpus, 99.5%
    of title tokens (1618 of 1626) never appear in their node's body, so the
    fabricated 2.0 is what BM25 actually scores for them -- and title tokens
    are the most discriminative terms a document has.

    With this on, `mentions` carries only real counts (a title token occurred
    once, in the heading) and the structural fact moves to `titles`/`aliases`,
    where a ranker can consult it deliberately. Requires re-ingest."""
    return os.environ.get("RMX_SPLIT_TITLE_LINKS", "0") not in ("0", "false", "False")


def _body_phrases(body_lines: list[str]) -> dict[str, int]:
    """Co-occurring content-word pairs over a node body, as `phrase/*` keys.

    Same miner the docstring pass uses, handed the PROSE stoplist so phrases
    and body terms agree on what counts as content. Bodies are joined with
    newlines because the miner treats a line break as a clause break -- a
    phrase never spans two lines.
    """
    from refmatrix.ingest import text_phrases
    text = "\n".join(l for l in body_lines if not l.startswith("rel:"))
    return dict(text_phrases(text, stop=_BODY_STOPWORDS))


# ---- task 26.2: the path-aware memory gate + the duplicate-id refusal ----------
#
# WHY (ch-bsd plan-26 r1, reproduced on the production CLI): the resume gate
# skipped a memory file when the stored `gmd_content_hash` for its NAME
# matched, so a file moved with its bytes unchanged was skipped and its row
# kept `source_path=<old path>` and its `x#anchor` concepts `path=<old path>`.
# Organising a memdir (26.5) moves every file. The gate below reuses the path
# the row ALREADY records (no second key, r1 #s5) and is marker-gated (AC-3b):
# only files under an organised memdir (`memory_layout.is_organised`) get it,
# so the deploy causes no fleet-wide refresh. ONE classifier serves the bridge
# and `--dry-run`, so the measured `refresh_pending` is the refresh the bridge
# then performs.


@dataclass
class _MemRow:
    """The id row a memory file maps to: its entity id, the stored hash, and
    the stored `memory_content.metadata.source_path` (None when absent)."""
    eid: int
    content_hash: "str | None"
    source_path: "str | None"


def _memory_row(store: Store, name: str) -> "_MemRow | None":
    con = store._connect()
    row = con.execute(
        "SELECT e.id, e.meta, mc.metadata FROM entities e "
        "LEFT JOIN memory_content mc ON mc.entity_id = e.id "
        "WHERE e.partition_id = ? AND e.kind = 'memory' AND e.name = ? LIMIT 1",
        (store._partition_id, name)).fetchone()
    if row is None:
        return None

    def _obj(raw) -> dict:
        try:
            v = json.loads(raw) if raw else {}
        except (TypeError, ValueError):
            return {}
        return v if isinstance(v, dict) else {}
    h = _obj(row[1]).get("gmd_content_hash")
    sp = _obj(row[2]).get("source_path")
    return _MemRow(int(row[0]), h if isinstance(h, str) and h else None,
                   sp if isinstance(sp, str) and sp else None)


def parse_path_map(specs) -> list[tuple[str, str]]:
    """`--path-map FROM=TO` specs -> `[(from, to)]`, longest `from` first.
    Fail-closed: a spec without `=` or with an empty side RAISES (a silently
    dropped map would report the ~100% relocation it exists to remove)."""
    out: list[tuple[str, str]] = []
    for spec in specs or ():
        frm, sep, to = str(spec).partition("=")
        frm, to = frm.strip().rstrip("/"), to.strip().rstrip("/")
        if not sep or not frm or not to:
            raise ValueError(f"--path-map {spec!r}: expected FROM=TO with both sides non-empty")
        out.append((frm, to))
    out.sort(key=lambda ft: len(ft[0]), reverse=True)
    return out


def _map_path(p: "str | None", path_map: "list[tuple[str, str]] | None") -> "str | None":
    """Rewrite a STORED path through `--path-map` (AC-3 relocated twin): the
    first `from` that is `p` or a directory prefix of it wins."""
    if p is None or not path_map:
        return p
    for frm, to in path_map:
        if p == frm or p.startswith(frm + "/"):
            return to + p[len(frm):]
    return p


class _OrganisedDirs:
    """Which files are under an organised memdir (AC-3b): the nearest ancestor
    carrying `.memory-layout`, read by `memory_layout.is_organised`, looked for
    no higher than the memdir the bridge was pointed at. Cached per
    (directory, bound): one stat per ancestor per run.

    Bounded (task 26.2, ch-bsd r1 #m-3, 2026-11-10): ADR-0005 #marker puts the
    marker at `<memdir>/.memory-layout`. The walk used to climb to `/`, so a
    `.memory-layout` in an ancestor (`~/.claude/projects/`, shared by every
    memdir below it) turned the path-aware gate on for dirs that were never
    organised. `roots` are the bridge's targets (resolved); a file is bounded by
    the deepest target DIR that contains it, and a file under none (a file
    target, or a direct caller that names no dir) by its own directory -- the
    only dir the call named. A target that is a SUBDIR of an organised memdir
    therefore does not see the memdir's marker and keeps the hash-only rule,
    which is the pre-26.2 behaviour, never a wrong refresh.

    An UNREADABLE marker is never read as 'not organised' (ADR-0005
    #marker-encoding) and never fails the ingest (task 26.6: the memories are
    saved, the index is not regenerated). The gate takes the path-aware rule
    there -- a refresh only re-points provenance, identity is the id -- and the
    error is kept on `errors` for the report (CLAUDE.md #no-silent-failures)."""

    def __init__(self, roots: "Iterable[Path] | None" = None) -> None:
        self._cache: dict[tuple[Path, Path], bool] = {}
        self.errors: list[str] = []
        # Deepest first, so a nested target bounds its own files.
        self._roots = sorted({Path(r).resolve() for r in (roots or ())
                              if Path(r).is_dir()},
                             key=lambda r: len(r.parts), reverse=True)

    def _bound(self, rp: Path) -> Path:
        for r in self._roots:
            if rp.is_relative_to(r):
                return r
        return rp.parent

    def is_savestate(self, path: Path) -> bool:
        """Task 26.4 AC-1: is this walked file a save-state of the memdir the
        bridge was pointed at? The memdir is the same bound the marker lookup
        uses (the deepest target dir holding the file, else the file's own
        dir), and the answer is `memory_layout.is_savestate_path` -- THE one
        predicate (ADR-0005 #authority; team-lead decision 2026-11-11: a
        `savestate_*` file in any other folder is misfiled, 26.5 reports it,
        and the bridge does not re-type it).

        The walked path is judged first, unresolved, so a `.md` symlink inside
        the memdir is judged by where it sits, not where it points; a path
        that only matches a target once resolved (`/var` vs `/private/var`)
        is judged resolved."""
        from refmatrix.memory_layout import is_savestate_path
        p = Path(path).absolute()
        for cand in (p, p.resolve()):
            for r in self._roots:
                if cand.is_relative_to(r):
                    return is_savestate_path(r, cand)
        return is_savestate_path(p.parent, p)

    def __call__(self, path: Path) -> bool:
        from refmatrix.memory_layout import MARKER_NAME, MemoryLayoutError, is_organised
        rp = Path(path).resolve()
        bound = self._bound(rp)
        seen: list[Path] = []
        result = False
        for d in rp.parents:
            if (d, bound) in self._cache:
                result = self._cache[(d, bound)]
                break
            seen.append(d)
            if (d / MARKER_NAME).exists():
                try:
                    result = is_organised(d)
                except MemoryLayoutError as exc:
                    self.errors.append(f"{exc} -- the path-aware gate applied under {d}")
                    result = True
                break
            if d == bound:
                break
        for d in seen:
            self._cache[(d, bound)] = result
        return result


class _SourcePathIndex:
    """Memory rows by RESOLVED stored `source_path` (after `--path-map`), built
    lazily once per run -- the lookup HEAD never had (AC-1b: HEAD only wrote
    `source_path`). Kept current as the run refreshes rows."""

    def __init__(self, store: Store, path_map) -> None:
        self._store = store
        self._map = path_map
        self._by_path: "dict[str, list[tuple[int, str]]] | None" = None

    def _load(self) -> dict:
        if self._by_path is None:
            self._by_path = {}
            for eid, name, meta in self._store._connect().execute(
                    "SELECT e.id, e.name, mc.metadata FROM entities e "
                    "JOIN memory_content mc ON mc.entity_id = e.id "
                    "WHERE e.partition_id = ? AND e.kind = 'memory'",
                    (self._store._partition_id,)).fetchall():
                try:
                    sp = (json.loads(meta) if meta else {}).get("source_path")
                except (TypeError, ValueError, AttributeError):
                    sp = None
                if isinstance(sp, str) and sp:
                    key = str(Path(_map_path(sp, self._map)).resolve())
                    self._by_path.setdefault(key, []).append((int(eid), str(name)))
        return self._by_path

    def rows_on(self, resolved_old: str, exclude: "set[int]") -> list[tuple[int, str]]:
        return [r for r in self._load().get(resolved_old, []) if r[0] not in exclude]

    def moved(self, eids: "list[int]", old: str, new: str) -> None:
        idx = self._load()
        gone = set(eids)
        keep = [r for r in idx.get(old, []) if r[0] not in gone]
        moved = [r for r in idx.get(old, []) if r[0] in gone]
        idx[old] = keep
        idx.setdefault(new, []).extend(moved)


@dataclass
class _GateDecision:
    """What the memory gate decided for one file. `term` is the ONE refresh
    term (`moved` / `stale_before`) or None; `legacy` the other rows on a
    moved file's old path, refreshed with it."""
    skip: bool
    term: "str | None" = None
    legacy: list = field(default_factory=list)
    old_resolved: "str | None" = None


def _memory_gate(row: "_MemRow | None", current_hash: str, resolved: str, *,
                 path_aware: bool, path_map, index: "_SourcePathIndex",
                 walk_eids: "set[int]") -> _GateDecision:
    """THE memory resume gate (bridge and `--dry-run` alike).

    Hash-only (HEAD's gate, un-organised dirs, AC-3b): skip when the stored
    hash matches. Path-aware (organised dirs, and every `--dry-run`): skip
    only when the hash matches AND the stored `source_path` EQUALS the
    resolved file path -- literally (#rd-literal): a stored path that only
    resolves to it is the symlink form and is refreshed once. A path that
    disagrees is ONE term by the stored path's shape (#impl-notes-r5 m3):
    missing, or not equal to its own resolution (symlink form) ->
    `stale_before`; otherwise -> `moved`. Whenever the file's old path
    (resolved) differs from its new one, every OTHER memory row on that old
    path -- not an id row of any file in this walk -- is refreshed with it
    (AC-1b), whatever term the id row lands in (r6-lite n2)."""
    if row is None:
        return _GateDecision(skip=False)
    hash_match = bool(current_hash) and row.content_hash == current_hash
    if not path_aware:
        return _GateDecision(skip=hash_match)
    stored = _map_path(row.source_path, path_map)
    if stored == resolved:
        return _GateDecision(skip=hash_match)
    if stored is None:
        return _GateDecision(skip=False, term="stale_before")
    old_resolved = str(Path(stored).resolve())
    term = "stale_before" if old_resolved != stored else "moved"
    legacy = []
    if old_resolved != resolved:
        legacy = index.rows_on(old_resolved, walk_eids | {row.eid})
    return _GateDecision(skip=False, term=term, legacy=legacy, old_resolved=old_resolved)


def split_claims(claims: "dict[str, list[Path]]") -> "tuple[set[str], list]":
    """AC-4: which ids this walk may write. An id claimed by ONE file is
    written; an id claimed by two or more is refused -- neither file is
    written, the stored row keeps its prior content, and the claim is
    returned as `(id, [paths])` to be counted and named (at HEAD the last file
    walked silently won). Not marker-gated: a silent last-wins is a defect in
    every dir (#rd-fresh-duplicate).

    THE single place a claim is judged, for the bridge and `--dry-run` alike.
    The one sanctioned pair -- a save-state at the top level and its
    `savestates/` copy mid-move (#rd-262-263) -- never reaches it: task 26.3
    resolves that pair in the WALK (`memory_layout.iter_memory_files`, 26.3
    #rm-newer-copy; spec #ac-4c-combined), which keeps one copy and names the
    dropped one on its skip list. So no exemption lives here; a pair that does
    reach this function is a real conflict and is refused."""
    refused: set[str] = set()
    dups: list = []
    for doc_id, ps in claims.items():
        if len(ps) > 1:
            refused.add(doc_id)
            dups.append((doc_id, list(ps)))
    return refused, dups


def _parse_memory_walk(paths: list[Path], stats: "IngestStats", *,
                       project_root, verbose: bool) -> list:
    """Parse every memory file once: `[(path, doc, hash)]`, with the index /
    unparseable / non-GMD skips counted on `stats` exactly as pass 1 counted
    them, and contested ids (AC-4) removed and recorded. Shared by the bridge
    and `--dry-run`."""
    parsed: list = []
    for path in paths:
        try:
            current_hash = _doc_content_hash(path)
        except Exception:
            current_hash = ""
        if path.name in MEMORY_INDEX_FILES:
            # The flat index is not a memory (ch-bsd plan-5 #b-2).
            stats.skipped_index.append(path.name)
            continue
        try:
            doc = parse_gmd(path, lenient=True, project_root=project_root, memory_ids=True)
        except Exception as e:
            # Counted AND named in the report (plan-5 task 5.1).
            stats.skipped_unparseable.append((path, f"{type(e).__name__}: {e}"))
            if verbose:
                print(f"  skip {path}: {type(e).__name__}: {e}")
            continue
        if doc is None:
            stats.skipped_non_gmd += 1
            continue
        parsed.append((path, doc, current_hash))
    claims: dict[str, list[Path]] = {}
    for path, doc, _h in parsed:
        claims.setdefault(doc.doc_id, []).append(path)
    refused, dups = split_claims(claims)
    stats.duplicate_ids.extend(dups)
    return [e for e in parsed if e[1].doc_id not in refused]


def _count_term(stats: "IngestStats", decision: _GateDecision) -> None:
    if decision.term == "moved":
        stats.moved += 1
    elif decision.term == "stale_before":
        stats.stale_before += 1
    stats.moved_legacy += len(decision.legacy)


def plan_memory_refresh(store: Store, paths: list[Path], *,
                        path_map=None, project_root: "Path | None" = None) -> "IngestStats":
    """`rmx ingest-gmd --as-memory --dry-run` (AC-3): what the bridge's
    path-aware gate WOULD refresh, writing nothing. Evaluates the MARKER-ON
    rule for every file whatever the dir's marker says (r4 s2: it answers
    "what would organising refresh"); `path_map` rewrites stored paths before
    comparing (the relocated twin, r3 s2). Read-only: every statement here is
    a SELECT, so it runs on a `--store-snapshot` copy opened read-only."""
    stats = IngestStats()
    entries = _parse_memory_walk(paths, stats, project_root=project_root, verbose=False)
    rows = {doc.doc_id: _memory_row(store, doc.doc_id) for _p, doc, _h in entries}
    walk_eids = {r.eid for r in rows.values() if r is not None}
    index = _SourcePathIndex(store, path_map)
    for path, doc, h in entries:
        d = _memory_gate(rows[doc.doc_id], h, str(Path(path).resolve()), path_aware=True,
                         path_map=path_map, index=index, walk_eids=walk_eids)
        if d.skip:
            stats.skipped_unchanged += 1
        _count_term(stats, d)
    return stats


def judge_bare_anchor_noise(store: Store, bare: "Iterable[int]",
                            touched: "Iterable[int]" = ()) -> "tuple[int, int]":
    """Re-judge the noise flag of the bare-anchor concepts one GMD ingest touched; return
    `(marked, unmarked)`.

    bug-667, the rulings of 2026-12-09 (the user and the lead): the fix is additive, so the
    concept a prose wikilink mints for a BARE anchor (`b_1`, `root`, `why`) and its `mentions`
    stay, and such a concept is noise -- the reversible flag default queries, the primer and
    scan-prompt skip and `--full` still shows -- exactly while no other producer links it.
    Another producer is any link on the concept end but a NULL-weight `mentions` (a wikilink's
    own write; body terms, titles, tags and aliases carry a weight) and `same_as` (its spelling
    variants): a concept that is also a body or title term (`plans`, `test_mock_registry`) or a
    doc-id concept (`denotes`) is not noise. The weight test is not exact: the NULL-weight
    `mentions` that `ingest.py` writes for SQL body refs and pseudo type refs, and the daemon
    for a learned grep hit, are read as wikilinks too, not as another producer (bug-728).
    Judged, only here (inside a GMD ingest): `bare` (the concepts this ingest minted or linked
    for a bare anchor) and every concept of `touched` (the concept ends of the links this ingest
    wrote and of the links it replaced) that a wikilink still cites (a NULL-weight `mentions`).
    A concept one of those ingests touches is unmarked when it then has another producer's link
    and marked when it has none; a marked concept that code or another producer links later
    stays marked until a later GMD ingest touches it (bug-728). Which producer minted a concept
    is not on record (its meta description is overwritten by the next producer's), so the
    wikilink's own link is the test. Not judged: a
    protected row, and a namespaced name (`commit/...`, `query/...`, `phrase/...`: an anchor
    never holds a `/`; `prune-noise` owns the namespaced flags). `rmx unnoise` reverses a mark
    until the concept's next re-judge; a re-judge also reverts a hand `rmx noise` on a cited
    word that another producer links.

    It reads the links this ingest wrote, so it flushes a caller's `deferred_links()` buffer
    first: `rmx sync` and the background flushes hold one around the whole pass, and before
    bug-734 (fix-0940c) the judge saw none of the pass's wikilink `mentions` or `denotes` there,
    so nothing was marked on those routes."""
    store.flush_deferred_links()
    con = store._connect()
    chunk = 450
    ids = sorted({int(c) for c in (*bare, *touched) if c is not None})
    mark: list[int] = []
    unmark: list[int] = []
    for i in range(0, len(ids), chunk):
        part = ids[i:i + chunk]
        for eid, noise, other in con.execute(
                f"SELECT e.id, e.noise, EXISTS ("
                f"  SELECT 1 FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
                f"  WHERE el.concept_id = e.id AND lt.name <> 'same_as' "
                f"  AND NOT (lt.name = 'mentions' AND el.weight IS NULL)) "
                f"FROM entities e WHERE e.id IN ({','.join('?' * len(part))}) "
                f"AND e.kind = 'concept' AND e.protected = 0 AND e.name NOT LIKE '%/%' "
                f"AND EXISTS (SELECT 1 FROM entity_links el JOIN linkage_types lt "
                f"  ON lt.id = el.linkage_id WHERE el.concept_id = e.id "
                f"  AND lt.name = 'mentions' AND el.weight IS NULL)", part).fetchall():
            if other and noise:
                unmark.append(int(eid))
            elif not other and not noise:
                mark.append(int(eid))
    marked = store.set_entity_flag(mark, "noise", True) if mark else 0
    unmarked = store.set_entity_flag(unmark, "noise", False) if unmark else 0
    return marked, unmarked


def ingest_gmd_paths(
    store: Store, paths: list[Path], verbose: bool = False,
    yield_lock: Callable[[], None] | None = None,
    yield_every: int = 10,
    as_memory: bool = False,
    memory_mtype_default: str = "curated",
    progress_cb: Callable[[str, int, int, Path], None] | None = None,
    lenient: bool = False,
    project_root: "Path | None" = None,
    marker_roots: "Iterable[Path] | None" = None,
    cancel_check: "Callable[[], bool] | None" = None,
) -> IngestStats:
    """Two-pass ingest: parse all docs first (build id table), then link.

    `cancel_check` (bug-669): asked before each doc's pass 1; once it answers True the pass
    stops there, the docs already begun take pass 2 as usual, and the rest are listed in
    `stats.cancelled_unstarted` (nothing written for them, no hash stamped), for the caller to
    report and re-queue. A shutdown then bounds the batch to the doc in flight.

    Two-pass so cross-doc `[[doc-id#anchor]]` references resolve against the
    full set being ingested in this call, not just docs seen earlier.

    `yield_lock`: optional callable invoked every `yield_every` docs in
    each pass. The daemon passes a callback that releases + reacquires its
    `_store_lock` so CLI ops can interleave during a long ingest. Without
    this, a multi-thousand-file ingest holds the lock the entire time and
    `rmx query`, `rmx stats`, etc. queue behind it until completion. See
    daemon `_op_ingest_gmd` for the standard daemon callback.

    `as_memory`: when True, each doc-level entity is registered as
    `kind=memory` and a memory_content sidecar is upserted from the doc
    body + frontmatter. This is the path curated `.md` memories take
    so they participate in `rmx memory recall`. Node-level anchors stay
    `kind=concept` regardless — they're still graph-citation points,
    not memory bodies. The frontmatter's `metadata.type` becomes the
    memory mtype (falls back to `memory_mtype_default`).

    `marker_roots`: the bridge's targets -- the memdirs it was pointed at. The
    `.memory-layout` lookup stops there (task 26.2 r1 #m-3, ADR-0005 #marker);
    see `_OrganisedDirs`. Only read when `as_memory`.
    """
    stats = IngestStats()

    # Resolved once per run, not per node: `phrases_enabled()` reads the
    # environment and both emission sites sit inside the per-doc loop.
    from refmatrix.ingest import phrases_enabled
    _phrases_on = phrases_enabled()

    # Intra-doc lock-yield cadence. `yield_lock` fires between DOCS, but a
    # single huge doc (e.g. a live session transcript with thousands of
    # nodes) would otherwise hold `_store_lock` for its entire node loop —
    # long enough to time out CLI pings and stall every queued write. Tick
    # the same yield callback every N node-ops so one giant file can't
    # monopolize the writer. Same safety as the inter-doc yield (per-batch
    # commits; no open transaction spans the release).
    import os as _os
    node_yield_every = max(1, int(
        _os.environ.get("RMX_INGEST_NODE_YIELD_EVERY", "200") or "200"
    ))
    _node_ops = [0]

    def _node_tick() -> None:
        if yield_lock is None:
            return
        _node_ops[0] += 1
        if _node_ops[0] % node_yield_every == 0:
            yield_lock()

    # ---- pass 1: parse + register entities -------------------------------
    docs: list[GmdDoc] = []
    eid_by_name: dict[str, int] = {}
    # Doc-level entity ids, indexed by doc_id. Kept separate from
    # `eid_by_name` because that map is overwritten by the `__root__`
    # anchor (its `_entity_name` collapses to the bare doc_id). Pass2's
    # resume marker writes the file hash onto THIS eid — the
    # memory/doc-kind row — not the concept eid that ends up under the
    # same key in `eid_by_name`.
    doc_level_eid: dict[str, int] = {}
    pass1_processed = 0
    # The resume gate must look at the kind THIS ingest produces: a file
    # ingested earlier as a doc is not "already bridged" for a memory run
    # (ch-bsd plan-5 #s-3 follow-up: the bridge after a plain doc ingest over
    # the memory dir created no memory rows because the doc row's hash
    # matched).
    skip_lookup_kinds = ("memory",) if as_memory else ("doc",)
    # Map doc_id -> SHA1 of the file content captured at pass1 entry.
    # Used by pass2's final per-file step to mark the entity as fully
    # ingested with this content. Recorded once at the START so a
    # concurrent file edit during ingest doesn't pollute the marker.
    file_hashes: dict[str, str] = {}
    # Files we recognize as "fully ingested with this content" — both
    # passes skip work for these. Just register the entity id in
    # `eid_by_name` so cross-doc wikilink resolution still finds them.
    skip_docs: set[str] = set()
    # The files pass 1 (re)wrote, for the removal step after it (task 31.1 R6).
    rederived: list[tuple[Path, str, GmdDoc]] = []

    # Parse first, write second (task 26.2 AC-4): a contested id must be known
    # before EITHER claimant is written, or the last file walked silently wins.
    entries: list = []
    if as_memory:
        entries = _parse_memory_walk(paths, stats, project_root=project_root,
                                     verbose=verbose)
    else:
        for path in paths:
            # Resume fast path: if an entity for this doc already exists
            # with a matching gmd_content_hash, skip both passes. The hash
            # is only set at the END of pass2, so a partial prior ingest
            # leaves the hash unset and we re-process.
            try:
                current_hash = _doc_content_hash(path)
            except Exception:
                current_hash = ""
            try:
                doc = parse_gmd(path, lenient=lenient, project_root=project_root)
            except Exception as e:
                # Counted AND named in the report (plan-5 task 5.1).
                stats.skipped_unparseable.append((path, f"{type(e).__name__}: {e}"))
                if verbose:
                    print(f"  skip {path}: {type(e).__name__}: {e}")
                continue
            if doc is None:
                stats.skipped_non_gmd += 1
                continue
            entries.append((path, doc, current_hash))

    # The memory gate's inputs (task 26.2): each file's id row, read once; the
    # id rows of the whole walk (never refreshed as some other file's legacy
    # row); the organised-dir test (AC-3b); the old-path index (AC-1b).
    mem_rows: dict[str, "_MemRow | None"] = {}
    walk_eids: set[int] = set()
    organised = _OrganisedDirs(marker_roots)
    path_index = _SourcePathIndex(store, None)
    if as_memory:
        mem_rows = {doc.doc_id: _memory_row(store, doc.doc_id) for _p, doc, _h in entries}
        walk_eids = {r.eid for r in mem_rows.values() if r is not None}

    for entry_i, (path, doc, current_hash) in enumerate(entries):
        if cancel_check is not None and cancel_check():
            stats.cancelled_unstarted = [p for p, _d, _h in entries[entry_i:]]
            break
        gate: "_GateDecision | None" = None
        path_aware = False
        resolved_path = str(Path(path).resolve())
        if as_memory:
            path_aware = organised(path)
            gate = _memory_gate(mem_rows.get(doc.doc_id), current_hash, resolved_path,
                                path_aware=path_aware, path_map=None, index=path_index,
                                walk_eids=walk_eids)
            if current_hash:
                file_hashes[doc.doc_id] = current_hash
            row = mem_rows.get(doc.doc_id)
            if gate.skip and row is not None:
                # Unchanged (hash, and in an organised dir the literal path):
                # register the id for pass-2 cross-refs and write nothing.
                stats.skipped_unchanged += 1
                docs.append(doc)
                stats.docs += 1
                eid_by_name[doc.doc_id] = row.eid
                doc_level_eid[doc.doc_id] = row.eid
                skip_docs.add(doc.doc_id)
                pass1_processed += 1
                if progress_cb is not None:
                    progress_cb("pass1-skip", pass1_processed, len(paths), path)
                continue
            _count_term(stats, gate)
        elif current_hash:
            file_hashes[doc.doc_id] = current_hash
            existing_hash = _existing_hash_for(
                store, doc.doc_id, skip_lookup_kinds,
            )
            if existing_hash == current_hash:
                # Lookup the entity id once and stash it for pass2
                # cross-ref resolution. Skip all writes for this file.
                row = store._connect().execute(
                    "SELECT id FROM entities "
                    "WHERE partition_id=? AND name=? "
                    f"  AND kind IN ({', '.join('?' for _ in skip_lookup_kinds)}) LIMIT 1",
                    (store._partition_id, doc.doc_id, *skip_lookup_kinds),
                ).fetchone()
                if row is not None:
                    docs.append(doc)
                    stats.docs += 1
                    eid_by_name[doc.doc_id] = row[0]
                    doc_level_eid[doc.doc_id] = row[0]
                    skip_docs.add(doc.doc_id)
                    pass1_processed += 1
                    if progress_cb is not None:
                        progress_cb(
                            "pass1-skip", pass1_processed, len(paths), path,
                        )
                    continue
        docs.append(doc)
        stats.docs += 1

        # doc-level entity (represents the whole file). When
        # `as_memory`, route through add_memory so the entity lands in
        # kind=memory + a memory_content sidecar gets populated. That
        # is the path curated .md memory files need to participate in
        # `rmx memory recall`'s kind-filtered ann_search.
        if as_memory:
            # Drop a prior kind=doc entity for this name if one exists
            # (typical: a previous `rmx ingest-gmd` without --as-memory).
            # Leaves the (partition, kind=memory, name) slot free for
            # add_memory below. Idempotent — no-op when none exists.
            # Through purge_entity, never a bare DELETE: the raw row delete
            # left the doc's entity_links rows (both sides), fragment bits and
            # vector naming a dead id, which the fragment repair later turned
            # back into bits (bug-111, cliquedb 2026-10-14).
            # Matched on path as well as name (r1 #4): a project doc in the same partition whose
            # GMD id equals a memory file's id is a different file and is not this one's prior row.
            try:
                vec_failed0 = getattr(store, "vector_delete_failures", 0)
                for (old_id,) in store._connect().execute(
                    "SELECT id FROM entities WHERE partition_id = ? "
                    "AND kind = 'doc' AND name = ? AND path IN (?, ?)",
                    (store._partition_id, doc.doc_id, str(path), str(Path(path).resolve())),
                ).fetchall():
                    store.purge_entity(int(old_id))
                vec_failed = getattr(store, "vector_delete_failures", 0) - vec_failed0
                if vec_failed:
                    # purge_entity prints and counts a failed Lance delete on the store; the
                    # ingest result names it too (r1 #5).
                    raise RuntimeError(f"{vec_failed} vector delete(s) failed")
            except Exception as exc:
                # Counted and printed, never verbose-only (memory-path rule).
                stats.doc_drop_failed.append((path, repr(exc)))
                print(f"  warn: doc->memory cleanup failed for "
                      f"{doc.doc_id}: {exc!r}")
            try:
                raw_text = path.read_text(encoding="utf-8")
                fm_lines = raw_text.splitlines()
                fm_data, body_start = _parse_frontmatter(fm_lines)
            except Exception:
                fm_data, body_start, raw_text = {}, 0, ""
                fm_lines = []
            body = "\n".join(fm_lines[body_start:]).lstrip("\n") if raw_text else ""
            # _parse_frontmatter doesn't unwrap nested `metadata:` blocks.
            # Pull `metadata.type` directly off the raw frontmatter slice.
            mtype = memory_mtype_default
            raw_meta: dict[str, str] = {}
            in_meta_block = False
            for line in fm_lines[: body_start - 1] if body_start else []:
                if line.strip() == "metadata:":
                    in_meta_block = True
                    continue
                if in_meta_block:
                    if line.startswith("  ") and ":" in line:
                        k, _, v = line.strip().partition(":")
                        raw_meta[k.strip()] = v.strip().strip("\"'")
                    elif line.strip() and not line.startswith("  "):
                        in_meta_block = False
            if raw_meta.get("type"):
                mtype = raw_meta["type"]
            # Task 26.4 AC-1 (ADR-0005 #authority): a save-state's row type is
            # `session/recall-state` wherever its frontmatter came from.
            # cliquedb's four hand-written save-states said `project`, so
            # hook-mode recall's `session/*` exclusion did not hide them and
            # they rode every prompt's payload (bug-164's symptom). The file is
            # NOT written here -- `memory_layout.normalise_savestate_types`
            # corrects it under `organise --apply` (26.5); until then the
            # override is counted and named. `raw_meta` (the metadata mirror)
            # keeps the file's own value, so the row records the disagreement.
            if organised.is_savestate(path) and mtype != SAVESTATE_MTYPE:
                stats.mtype_normalised.append((doc.doc_id, mtype, SAVESTATE_MTYPE))
                mtype = SAVESTATE_MTYPE
            mem_metadata = {
                "source": "ingest_gmd_as_memory",
                # In an organised dir the RESOLVED path is stored, since the
                # path-aware gate compares it literally (task 26.2 AC-1/AC-2).
                "source_path": resolved_path if path_aware else str(path),
                "gmd_version": doc.gmd_version,
                "title": doc.title,
            }
            for k, v in raw_meta.items():
                if k not in mem_metadata:
                    mem_metadata[k] = v
            _mem_content = body or raw_text
            legacy_eids = [eid for eid, _n in (gate.legacy if gate else [])]
            # The id row and the legacy rows on its old path are ONE store
            # write (AC-1b, r6-lite n1): an id row is never refreshed without
            # them. Both writers use `_maybe_commit` inside the transaction.
            with store.transaction():
                doc_eid = store.add_memory(
                    name=doc.doc_id,
                    content=_mem_content,
                    mtype=mtype,
                    tags=list(doc.tags) if doc.tags else None,
                    metadata=mem_metadata,
                )
                if legacy_eids:
                    store.refresh_memory_source_path(legacy_eids, resolved_path)
            if legacy_eids and gate is not None and gate.old_resolved:
                path_index.moved(legacy_eids, gate.old_resolved, resolved_path)
            # The previous version's coref antecedents go before this version's
            # are written (bug-352, L325 (1)); here, not in pass 2, because they
            # are written here.
            with _clear_previous_links(
                    store, [doc_eid], str(path), into=("coref",), out_of=(),
                    with_rel=False) as _cscope:
                if _coref_on():
                    # Resolutions are stored against EXACTLY the string that
                    # became memory_content.content -- the embedder re-applies
                    # them to that same string, so offsets never drift.
                    from refmatrix import coref as _coref
                    from refmatrix.ingest import \
                        _bulk_add_concepts as _coref_add_concepts
                    _res = _coref.resolve_text(_mem_content, min_confidence=0.25)
                    store.save_coref(doc_eid, _res)
                    if _res:
                        _ensure_linkage(store, "coref", stats)
                        _c_specs = [(t, f"coref antecedent '{t}'")
                                    for t in _coref.antecedent_counts(_res)]
                        _c_ids = _coref_add_concepts(store, _c_specs)
                        store.bulk_link(
                            [("coref", _c_ids[t], doc_eid, float(n))
                             for t, n in _coref.antecedent_counts(_res).items()],
                            update_weight=True)
            stats.links_cleared += _cscope.cleared
        else:
            doc_eid = store.upsert_entity(
                kind="doc", name=doc.doc_id, path=str(path),
                tldr=doc.title,
                meta={"gmd_version": doc.gmd_version, "tags": doc.tags},
            )
        eid_by_name[doc.doc_id] = doc_eid
        doc_level_eid[doc.doc_id] = doc_eid
        # ADR same_as bridge: link the GMD-id form (adr-0078-foo-bar) to the
        # non-GMD ADR ingester's slash-form (adr/0078) so wikilinks against
        # either form resolve to a unified concept. The slash form is a
        # `concept` entity created by ingest._ingest_adr; here we use
        # upsert_entity to ensure it exists, then add a same_as edge.
        slash = _adr_slash_alias(doc.doc_id)
        if slash is not None:
            slash_eid = store.upsert_entity(
                kind="concept", name=slash,
                meta={"description": f"ADR slug alias of '{doc.doc_id}'"},
            )
            _ensure_linkage(store, "same_as", stats)
            store.link("same_as", doc_eid, slash_eid)
            eid_by_name[slash] = slash_eid

        # node entities (one per {#id})
        # Registered as kind='concept' so they're queryable via the standard
        # `rmx neighbors / context / scan-prompt` paths (which resolve refs
        # to concepts first). The doc-level file remains kind='doc'.
        for node in doc.nodes:
            name = _entity_name(doc.doc_id, node.id)
            # The synthetic `__root__` node maps to the bare doc-id, which is
            # ALREADY materialized as the doc-level entity above (a `memory`
            # under as_memory, else a `doc`). Minting a parallel `kind=concept`
            # here created a duplicate node per subject and split this subject's
            # inbound rel: edges across the two (cross-doc targets resolved to
            # the concept via _resolve_target_eid, while pass-2 mentions landed
            # on the memory). Skip it: the doc-level entity IS the root node.
            # eid_by_name[doc_id] already points at doc_eid (set above), so
            # pass-2 title/body/rel edges land on it.
            if name == doc.doc_id:
                eid_by_name.setdefault(name, doc_eid)
                continue
            tldr = (
                f"{node.title}\n\n"
                + "\n".join(node.body_lines[:8]).strip()
            )[:500]
            # The attributes first, the structural keys after them (task 35.0 D2): an
            # attribute named `line` or `level` used to overwrite the store's own key.
            meta = {
                **node.attrs,
                "doc": doc.doc_id, "anchor": node.id,
                "level": node.level, "line": node.line,
                "gmd_node": True,
                **({"aliases": node.aliases} if node.aliases else {}),
            }
            eid = store.upsert_entity(
                kind="concept", name=name,
                # the moved file's anchors follow it (task 26.2 AC-1)
                path=resolved_path if path_aware else str(path),
                tldr=tldr, meta=meta,
            )
            eid_by_name.setdefault(name, eid)
            stats.nodes += 1
            _node_tick()

        rederived.append((path, resolved_path, doc))
        pass1_processed += 1
        if progress_cb is not None:
            progress_cb("pass1", pass1_processed, len(paths), path)
        if yield_lock and pass1_processed % yield_every == 0:
            # Lock-yield window: daemon releases + reacquires _store_lock so
            # CLI ops queued behind us get a turn. See module docstring.
            yield_lock()

    stats.marker_errors.extend(organised.errors)

    # What each re-derived file's new text no longer names goes, with its links
    # (task 31.1 R6 #r6-removed, ruling L147/L148; bug-206 on the bridge). AFTER
    # the whole of pass 1, so a name another file of this batch now claims has
    # already moved to that file's path and is not selected; BEFORE pass 2, so
    # a re-derived citer's own lines are re-derived against the final rows
    # (31.6's unlink rule runs after the doc's pass-2 writes, #r6-removed-r5).
    #
    # A file whose stale rows include an anchor whose ownership cannot be read
    # (`MemoryOwnershipError`) is refused PER PATH (ruling L322; 26.2 r2 #s2-1):
    # nothing of it is removed, pass 2 skips it and stamps no content hash (so
    # the next run retries it), and it is named in `memory_ownership_refused`.
    # Raised here it would roll back every healthy file of the batch.
    refused_docs: set[int] = set()
    for _path, _resolved, _doc in rederived:
        try:
            _stale = _stale_gmd_rows(store, _path, _resolved, _doc, as_memory=as_memory)
        except MemoryOwnershipError as exc:
            stats.memory_ownership_refused.append([str(_path), str(exc)])
            refused_docs.add(id(_doc))
            continue
        _remove_stale_gmd_rows(store, _stale, stats)

    # Every name this batch registers -- doc ids, anchor nodes, ADR slash
    # aliases, skipped (unchanged) docs included: a pending `rel:` line whose
    # target is one of them resolves after pass 2 (bug-216 R10). And the names
    # whose same-named path-less concepts get a `denotes` link to the doc /
    # memory (bug-216 R7(b)); pass 2 adds the concept names it mints.
    batch_names: set[str] = set()
    denotes_names: set[str] = set()
    # The concepts pass 2 mints for a BARE anchor, and the concept ends of the links it writes
    # and replaces: re-judged for noise at the end (bug-667, `judge_bare_anchor_noise`).
    bare_anchor_cids: set[int] = set()
    touched_cids: set[int] = set()
    for doc in docs:
        batch_names.add(doc.doc_id)
        denotes_names.add(doc.doc_id)
        for node in doc.nodes:
            batch_names.add(_entity_name(doc.doc_id, node.id))
        _slash = _adr_slash_alias(doc.doc_id)
        if _slash:
            batch_names.add(_slash)

    # ---- pass 2: hierarchy + rel: + mentions ----------------------------
    _ensure_linkage(store, "part-of", stats)
    _ensure_linkage(store, "mentions", stats)
    # Title/alias structure as its OWN linkage rather than as a magic weight.
    # See `_split_title_links`.
    _split_titles = _split_title_links()
    _tphrases = _title_phrases_on()
    _lead_on = _lead_terms_on()
    _body_on = _body_terms_on()
    if _split_titles:
        _ensure_linkage(store, "titles", stats)
        _ensure_linkage(store, "aliases", stats)
    if _lead_on:
        _ensure_linkage(store, "lead", stats)
    _ensure_linkage(store, "imports", stats)
    # Bulk concept creation (mirrors add_concept, batched). Lazy import to
    # avoid a circular import with refmatrix.ingest (which calls this module).
    from refmatrix.ingest import _bulk_add_concepts

    # `[[commit:<sha>]]` refs of the 0.2 docs (task 35.0 D2b): resolved to full shas with one
    # `git cat-file --batch-check` per repository, as lint resolves them.
    commit_full = _resolve_commit_refs(docs)

    pass2_processed = 0
    for doc in docs:
        if id(doc) in refused_docs:
            # refused per path above (L322): not re-derived, no hash stamped
            pass2_processed += 1
            continue
        doc_eid = eid_by_name[doc.doc_id]
        # Resume skip: pass1 found a matching gmd_content_hash. The
        # file's rels were persisted in the prior ingest's pass2 (hash
        # is only set after pass2 completes). Skip the whole rel loop.
        if doc.doc_id in skip_docs:
            pass2_processed += 1
            if progress_cb is not None:
                progress_cb(
                    "pass2-skip", pass2_processed, len(docs), doc.path,
                )
            if yield_lock and pass2_processed % yield_every == 0:
                yield_lock()
            continue

        # This doc's `rel:` lines are re-derived below, so the evidence rows and
        # pending rows its previous version recorded go first (bug-216 R10):
        # `add_evidence` appends, and a line resolved earlier (directly or as a
        # pending row) would otherwise carry two evidence rows after an edit.
        # The previous version's links on the rows this doc keeps go first
        # (bug-352, L325 (1)); its outgoing `rel:` edges are found by the
        # evidence rows the next line clears, so this runs before it.
        _kept = {doc_eid, doc_level_eid.get(doc.doc_id)}
        _kept.update(eid_by_name.get(_entity_name(doc.doc_id, nd.id)) for nd in doc.nodes)
        # The doc's previous links are REPLACED, not cleared: the scope writes only the
        # difference at its exit (task 33.1 D3, bug-517); it closes before the next doc.
        with _clear_previous_links(
                store, sorted(i for i in _kept if i is not None), str(doc.path)) as _rscope:
            store.clear_rel_evidence(str(doc.path))
            store.clear_pending_refs_for_file(str(doc.path))

            # Pre-collect this doc's UNCONDITIONAL concepts (tags + per-node title
            # tokens / aliases / body terms) in add_concept order, then bulk-create
            # them so the link pass below is a map lookup, not ~1 upsert per term
            # (the dominant cost in the GMD ingest profile). First-description-wins
            # is preserved by collection order. Conditional wikilink-anchor
            # concepts stay inline -- they depend on link resolution.
            concept_specs: list[tuple[str, str]] = []
            for tag in doc.tags:
                concept_specs.append((tag, f"tag '{tag}'"))
                denotes_names.add(tag)
            for node in doc.nodes:
                _seen_tok: set[str] = set()
                for tok in _title_concept_tokens(node.title):
                    if tok in _seen_tok:
                        continue
                    _seen_tok.add(tok)
                    concept_specs.append((tok, f"title token '{tok}'"))
                    # a title that spells a doc id mints that id's concept
                    # (bug-216 #rev-3-contracts finding: the second producer)
                    denotes_names.add(tok)
                for alias in node.aliases:
                    concept_specs.append((alias, f"alias '{alias}'"))
                if _tphrases:
                    for ph in _title_phrase_keys(node.title):
                        concept_specs.append((
                            f"phrase/{ph}",
                            f"title phrase '{ph.replace(chr(95), chr(32))}'"))
                if _body_on:
                    for term in _body_term_frequencies(node.body_lines):
                        concept_specs.append((term, f"body term '{term}'"))
                if _phrases_on:
                    for ph in _body_phrases(node.body_lines):
                        concept_specs.append((
                            f"phrase/{ph}",
                            f"phrase '{ph.replace(chr(95), chr(32))}'"))
            cids = _bulk_add_concepts(store, concept_specs)

            # Unconditional links are batched and written with ONE weight-aware
            # bulk_link per doc. They used to go per-row because bulk_link was
            # first-wins (DO NOTHING), which corrupts a `mentions` weight whenever
            # one concept reaches the same node twice -- as a title token (2.0)
            # and again as a body term (tf). `update_weight=True` gives bulk_link
            # link()'s own last-non-null-wins conflict rule, so append order here
            # carries exactly the semantics the sequential calls had.
            #
            # This is the dominant cost of the pass: the body term-frequency sweep
            # emits one link per unique term per node, which on prose-sized
            # documents is thousands per file (measured: ~2.3 s/doc, 20 min for a
            # 1307-document corpus).
            #
            # rel: edges stay per-row below -- they are few, and each needs
            # _ensure_linkage plus target resolution before its weight is known.
            link_batch: list[tuple[str, int, int, float | None]] = []

            # frontmatter imports
            for imp in doc.imports:
                target = eid_by_name.get(imp)
                if target is None:
                    # cross-batch reference may not be in this ingest; skip silently
                    continue
                link_batch.append(("imports", doc_eid, target, None))

            # tags as mentions
            for tag in doc.tags:
                # tf=1.0, not NULL. A tag OCCURS -- once, as a tag -- and NULL was
                # read by `content_rank` as `float(w or 0.0)` = 0.0, so a
                # frontmatter tag scored NOTHING in BM25 while still counting in
                # `concept_df` and depressing its own concept's idf. A pure penalty
                # for existing, on the highest-precision term signal a document has
                # (a human wrote it to say what the doc is about). Tags are only
                # 0.7-1.9% of edges, so this will not move an aggregate metric --
                # it makes the few that exist capable of mattering at all.
                link_batch.append(("mentions", cids[tag], doc_eid, 1.0))
                stats.mentions += 1

            # Source authority for this doc's typed rel: edges (ADR 3x,
            # design 1.5x, else 1x). Computed once per doc.
            _authority = _doc_authority(doc)

            # per-node processing
            for node in doc.nodes:
                src_name = _entity_name(doc.doc_id, node.id)
                src_eid = eid_by_name[src_name]

                # part-of: heading hierarchy
                if node.parent:
                    parent_name = _entity_name(doc.doc_id, node.parent)
                    parent_eid = eid_by_name.get(parent_name)
                    if parent_eid is not None and parent_eid != src_eid:
                        link_batch.append(("part-of", src_eid, parent_eid, None))

                # title tokens → mentions (lets prose queries find this node)
                title_concepts: set[str] = set()
                for tok in _title_concept_tokens(node.title):
                    if tok in title_concepts:
                        continue
                    title_concepts.add(tok)
                    if _split_titles:
                        # An honest tf: the token occurred ONCE, in the heading.
                        # The fact that it was a TITLE is structure, and structure
                        # belongs in a linkage, not in a fabricated frequency.
                        link_batch.append(("mentions", cids[tok], src_eid, 1.0))
                        link_batch.append(("titles", cids[tok], src_eid, 1.0))
                    else:
                        link_batch.append(("mentions", cids[tok], src_eid, 2.0))
                    stats.mentions += 1

                # aliases → mentions with high weight
                for alias in node.aliases:
                    if _split_titles:
                        link_batch.append(("mentions", cids[alias], src_eid, 1.0))
                        link_batch.append(("aliases", cids[alias], src_eid, 1.0))
                    else:
                        link_batch.append(("mentions", cids[alias], src_eid, 3.0))
                    stats.mentions += 1

                # body terms → mentions with weight = tf (BM25 will normalize)
                # Appended AFTER the title/alias passes: on a collision the tf wins,
                # which is what the sequential link() calls did.
                if _body_on:
                    for term, tf in _body_term_frequencies(node.body_lines).items():
                        link_batch.append(("mentions", cids[term], src_eid, float(tf)))
                        stats.mentions += 1

                # phrase pairs → mentions, same tf weighting as unigrams. Namespaced
                # so `--no-phrases` recall and the noise pruner can tell the two
                # apart, and so a pair key can never collide with a real symbol.
                if _phrases_on:
                    for ph, tf in _body_phrases(node.body_lines).items():
                        link_batch.append(
                            ("mentions", cids[f"phrase/{ph}"], src_eid, float(tf)))
                        stats.mentions += 1

                if _tphrases:
                    for ph in _title_phrase_keys(node.title):
                        link_batch.append(
                            ("mentions", cids[f"phrase/{ph}"], src_eid, 1.0))
                        stats.mentions += 1

                if _lead_on:
                    # Structure only — the term already carries its tf on the
                    # `mentions` edge; this records WHERE it first appeared.
                    for term in _lead_term_keys(node.body_lines):
                        cid = cids.get(term)
                        if cid is not None:
                            link_batch.append(("lead", cid, src_eid, 1.0))

                # rel: edges
                _v02 = doc.gmd_version == "0.2"
                for line_no, verb, target in node.rels:
                    _ensure_linkage(store, verb, stats)
                    resolved = False
                    _weight = _authority if _authority != 1.0 else None
                    for wm in _WIKILINK_RE.finditer(target):
                        ref = wm.group(1).strip()
                        if _v02 and ref.startswith(_COMMIT_PREFIX):
                            # a commit is a node, never a pending doc ref (L575)
                            cid = _commit_node(store, doc, ref, commit_full, stats)
                            store.link(verb, src_eid, cid, weight=_weight)
                            store.add_evidence(verb, src_eid, cid, file=str(doc.path),
                                               line=line_no, detail=f"rel: {verb} -> {ref}")
                            if node.id == "root" and doc_eid != src_eid:
                                store.link(verb, doc_eid, cid, weight=_weight)
                                store.add_evidence(verb, doc_eid, cid, file=str(doc.path),
                                                   line=line_no,
                                                   detail=f"rel: {verb} -> {ref} (root-mirror)")
                            stats.rels += 1
                            resolved = True
                            continue
                        target_doc, target_name = _target_name(doc.doc_id, ref)
                        target_eid = _resolve_ref(store, eid_by_name, target_doc, target_name)
                        if target_eid is None:
                            stats.unresolved.append((doc.path, line_no, ref))
                            # Pending, not dropped (bug-216 R10): the edge lands
                            # when the target is ingested, with no edit to this doc.
                            _detail = f"rel: {verb} -> {ref}"
                            if store.add_pending_ref(src_eid, verb, target_name, ref=ref,
                                                     file=str(doc.path), line=line_no,
                                                     weight=_weight, detail=_detail):
                                stats.pending_recorded += 1
                            if node.id == "root" and doc_eid != src_eid:
                                store.add_pending_ref(doc_eid, verb, target_name, ref=ref,
                                                      file=str(doc.path), line=line_no,
                                                      weight=_weight,
                                                      detail=f"{_detail} (root-mirror)")
                            continue
                        store.link(verb, src_eid, target_eid, weight=_weight)
                        store.add_evidence(
                            verb, src_eid, target_eid,
                            file=str(doc.path), line=line_no,
                            detail=f"rel: {verb} -> {ref}",
                        )
                        stats.rels += 1
                        resolved = True
                        # Mirror root-level rels onto the doc-level entity.
                        # The GMD primer puts most cross-doc edges on the H1
                        # `{#root}` node, which lands the linkage on the
                        # `<doc>#root` concept entity — invisible to
                        # `rmx neighbors <doc>` and to the degree-walk that
                        # starts from the doc-level memory. Mirror the edge
                        # to the doc-level entity so memory→memory rel:
                        # chains traverse naturally in build_context.
                        if (
                            node.id == "root"
                            and doc_eid != src_eid
                            and doc_eid != target_eid
                        ):
                            store.link(verb, doc_eid, target_eid, weight=_weight)
                            store.add_evidence(
                                verb, doc_eid, target_eid,
                                file=str(doc.path), line=line_no,
                                detail=f"rel: {verb} -> {ref} (root-mirror)",
                            )
                    if not resolved and not target.startswith(("http://", "https://")):
                        stats.unresolved.append((doc.path, line_no, target))

                # Plain (prose) wikilinks. The source node MENTIONS the node the link
                # resolves to: `mentions(target, source)`, the shape of every mention
                # (concept = what is mentioned, entity = who mentions it) with the
                # resolved node as the concept. bug-667 (L598, 2026-12-09): the link
                # only minted a path-less concept named by the BARE anchor (or doc id)
                # and dropped `target_eid`, so every doc's `#b-1` / `#root` was one
                # concept and the target's identity was lost. The ruling of
                # 2026-12-09 keeps the fix additive: that concept and its link stay
                # (no reader loses a result), the node edge is added beside them. An
                # unresolved link is counted and named in `stats.unresolved` (the
                # report's `unresolved refs:` line). `mentions` on a kept row is in
                # `_GMD_INTO_ROW`, so an edit that drops the link drops both edges.
                for line_no, ref in node.refs:
                    if _v02 and ref.startswith(_COMMIT_PREFIX):
                        cid = _commit_node(store, doc, ref, commit_full, stats)
                        store.link("mentions", cid, src_eid)
                        stats.mentions += 1
                        continue
                    target_doc, target_name = _target_name(doc.doc_id, ref)
                    anchor = _split_ref(ref)[1]
                    target_eid = _resolve_ref(store, eid_by_name, target_doc, target_name)
                    if target_eid is None:
                        stats.unresolved.append((doc.path, line_no, ref))
                        continue
                    concept_name = anchor or target_doc or ""
                    cid = None
                    if concept_name:
                        cid = store.add_concept(
                            concept_name,
                            description=f"GMD anchor '{concept_name}'",
                        )
                        store.link("mentions", cid, src_eid)
                        stats.mentions += 1
                        if anchor:
                            bare_anchor_cids.add(cid)
                        # the production producer of a same-named path-less
                        # concept: it denotes the doc it names (bug-216 R7(b))
                        denotes_names.add(concept_name)
                    # The node edge; none to itself, and none twice when the bare
                    # name resolved to that same concept (no doc of that id).
                    if target_eid not in (src_eid, cid):
                        store.link("mentions", target_eid, src_eid)
                        stats.wikilink_edges += 1

                _node_tick()

            # One weight-aware write for every unconditional link in this doc.
            # Ordering against the per-row wikilink `mentions` above does not
            # matter: those pass weight=None, and both conflict rules leave a
            # stored weight untouched when the incoming one is NULL.
            if link_batch:
                store.bulk_link(link_batch, update_weight=True)
            touched_cids.update(k[1] for k in _rscope.keys)
            touched_cids.update(row[1] for row in link_batch)
        stats.links_cleared += _rscope.cleared

        # Mark file fully ingested for resume. The hash was captured at
        # pass1 entry (before any writes), so this writes the snapshot
        # of the source-of-truth at the time work began. Files modified
        # mid-ingest will still match on the next run only if their
        # mid-ingest hash equals the post-ingest hash — a rare benign
        # case.
        # Use `doc_level_eid` (NOT `doc_eid` / `eid_by_name`): the
        # `__root__` concept node shares the bare doc_id name and
        # overwrites `eid_by_name[doc.doc_id]` during pass1's node loop.
        captured = file_hashes.get(doc.doc_id)
        write_eid = doc_level_eid.get(doc.doc_id)
        if captured and write_eid is not None:
            try:
                _write_content_hash(store, write_eid, captured)
            except Exception as exc:
                if verbose:
                    print(
                        f"  warn: hash write failed for {doc.doc_id}: "
                        f"{exc!r}"
                    )

        pass2_processed += 1
        if progress_cb is not None:
            progress_cb("pass2", pass2_processed, len(docs), doc.path)
        if yield_lock and pass2_processed % yield_every == 0:
            yield_lock()

    # Pending `rel:` lines whose target this batch registered (bug-216 R10),
    # then the `denotes` links for the ids it wrote and the concepts it minted
    # (bug-216 R7(b)). Both counted in the report; an error here fails the
    # ingest loudly -- these are the graph's edges, not a best-effort extra.
    resolve_pending_refs(store, batch_names, eid_by_name, stats)
    stats.denotes_added += store.link_denotes(denotes_names)["added"]
    # After `link_denotes`: a bare anchor that names a doc is a doc-id concept, never noise.
    _m, _u = judge_bare_anchor_noise(store, bare_anchor_cids, touched_cids)
    stats.anchor_noise_marked += _m
    stats.anchor_noise_unmarked += _u

    # Which code derived this partition's GMD graph (bug-039). The GMD passes
    # changed under a store that kept reading green — the body-anchor fix
    # (bug-036) alone re-shaped what a `{#anchor}` becomes — so the deriving
    # version has to be on the record. Failure is said, never swallowed.
    try:
        store.stamp_derive("gmd")
    except Exception as exc:          # noqa: BLE001 — said, never mute
        import sys as _sys
        print(f"warning: derive stamp `gmd` failed: "
              f"{type(exc).__name__}: {exc}", file=_sys.stderr)

    return stats


# Files a memory dir carries that are indexes over memories, not memories.
MEMORY_INDEX_FILES = frozenset({"MEMORY.md"})


# How many skipped names one skip line spells out; the rest are counted.
MEMORY_SKIP_NAMES_SHOWN = 20


def render_memory_skip_line(skipped) -> str:
    """THE line that says what the memory walk did not take: the count of every
    skip and the names (ch-bsd 26.1 #s-3, 2026-11-09). One renderer for the
    in-process bridge, the daemon-backed CLI and the detached-start report, so
    the three cannot drift. Empty when nothing was skipped."""
    names = [str(p) for p in skipped]
    if not names:
        return ""
    shown = names[:MEMORY_SKIP_NAMES_SHOWN]
    more = len(names) - len(shown)
    return (f"ingest-gmd --as-memory: skipped {len(names)} non-memory path(s) "
            f"(dot-path, README.md, nested MEMORY.md, symlinked folder, dangling "
            f"link, .gmd, or a top-level save-state shadowed by its savestates/ "
            f"copy; ADR-0005 #one-walk): {', '.join(shown)}"
            f"{f' … and {more} more' if more else ''}")


def collect_gmd_files(targets: list[Path], *, as_memory: bool = False,
                      skipped: "list | None" = None,
                      ignored: "list | None" = None) -> list[Path]:
    """Expand a list of files or directories to candidate GMD paths.

    `as_memory=True` (task 26.1 AC-2, ADR-0005 #one-walk, 2026-11-09): a
    directory target is a MEMORY DIR and is expanded with
    `memory_layout.iter_memory_files` -- the one walk of a memdir. The doc walk
    below (`rglob`) took dot-dirs, so a `.organise-rollback-1/x.md` aside was
    ingested as a memory (ch-bsd plan-26 r1 #s3). Every memory call site passes
    the flag -- the daemon sync and detached ops, both prestage twins, the
    in-process bridge -- so prestage stamps hashes on exactly the set the bridge
    ingests (r2 m1, r3 m7). Doc ingest keeps its own walk.

    Two details on the memory path, both so nothing is skipped silently:
    - the memdir's own top-level `MEMORY.md` is still passed through, so
      `ingest_gmd_paths` keeps COUNTING and naming it as `skipped_index`
      (ch-bsd plan-5 #b-2's report contract);
    - every other path the walk excluded (dot-paths, `README.md`, a nested
      `MEMORY.md`, a symlinked folder, a dangling `.md` link, a `.gmd`) is
      counted and named. With `skipped=` the caller takes the list and reports
      it to ITS caller (the daemon ops return it in their result, the CLI
      prints it); without it, the line goes to stderr here. At HEAD the daemon
      ops printed it to the daemon's own stderr log, which no caller reads
      (ch-bsd 26.1 #s-3, 2026-11-09).

    The DOC walk of a directory goes through `ingest.should_ignore` (bug-216
    R2, 2026-11-13): it honoured no ignore spec at all, so `rmx ingest-gmd .`
    took `.claude/agents/*`, `node_modules/` and every spec-excluded path while
    the sync and the watcher took the rule docs' re-includes -- four walkers,
    four answers. The spec is read from the PROJECT root, found by walking up
    from the target to the `.refmatrix/` dir (a target with none above it is
    its own root), so `ingest-gmd docs/` anchors `docs/private` where the
    author wrote it. The built-in segment rules apply BELOW the target only
    (`base=t`): a directory handed in explicitly -- `.refmatrix/sessions/` by
    `rmx session ingest` -- is taken as given, as a file target is. Every excluded path is counted and named: into `ignored`
    when the caller passes it (`render_ignored_line`), else on stderr here.
    Explicit file targets are taken as given; the memory walk is never put
    through the doc rule (the memdir lives under `~/.claude/`).
    """
    import sys as _sys
    out: list[Path] = []
    seen: set[Path] = set()
    for t in targets:
        if t.is_file():
            if t not in seen:
                out.append(t)
                seen.add(t)
        elif t.is_dir() and as_memory:
            from refmatrix.memory_layout import iter_memory_files
            excluded: list[Path] = []
            for p in iter_memory_files(t, skipped=excluded):
                if p not in seen:
                    out.append(p)
                    seen.add(p)
            index = [p for p in excluded
                     if p.parent == t and p.name in MEMORY_INDEX_FILES]
            for p in index:
                if p not in seen:
                    out.append(p)
                    seen.add(p)
            other = [p for p in excluded if p not in index]
            if skipped is not None:
                skipped.extend(other)
            elif other:
                print(render_memory_skip_line(other), file=_sys.stderr)
        elif t.is_dir():
            from refmatrix.ingest import find_project_root, should_ignore
            proj = find_project_root(t) or t
            excluded: list[Path] = []
            for ext in ("*.gmd", "*.md"):
                for p in sorted(t.rglob(ext)):
                    if p in seen:
                        continue
                    if should_ignore(p, proj, base=t):
                        excluded.append(p)
                        continue
                    out.append(p)
                    seen.add(p)
            if ignored is not None:
                ignored.extend(excluded)
            elif excluded:
                print(render_ignored_line(excluded), file=_sys.stderr)
    return out


def render_ignored_line(ignored) -> str:
    """THE line naming what the doc walk excluded by the ignore rules (bug-216
    R2): the count and the first names. Empty when nothing was excluded."""
    names = [str(p) for p in ignored]
    if not names:
        return ""
    shown = names[:MEMORY_SKIP_NAMES_SHOWN]
    more = len(names) - len(shown)
    return (f"ingest-gmd: ignored {len(names)} path(s) excluded by the ignore rules "
            f"(INGEST_IGNORE_DIRS, .refmatrix_ignore, hidden directories): "
            f"{', '.join(shown)}{f' … and {more} more' if more else ''}")


# ---- memory rows need VECTORS, or recall cannot see them (bug-065) --------

# How many embed batches ONE as-memory ingest will pay for. The bridge writes
# a handoff plus whatever memory files a session produced — single digits in
# normal use — so 8 x 256 is ~2000 rows, far past any real session. A store
# that is thousands of vectors behind (a first run, a model switch) is NOT
# silently re-embedded inside a bridge call: the cap is hit, the remainder is
# COUNTED, and `rmx embed --kinds memory` is named.
MEMORY_EMBED_DRAIN_BATCHES = 8
MEMORY_EMBED_BATCH = 256


def drain_memory_vectors(embed_batch, *, partition: str,
                         batches: int = MEMORY_EMBED_DRAIN_BATCHES,
                         limit: int = MEMORY_EMBED_BATCH) -> dict:
    """Embed the `kind=memory` rows an as-memory ingest just wrote.

    WHY THIS LIVES HERE (bug-065, 2026-10-01): this module inserts memory rows
    with no vectors, and nothing drained them. `finalize_save_state` had zero
    occurrences of `embed`, so every save-state produced durable, UNREACHABLE
    memories — hit twice in one day, by me (four new memories; `rmx memory
    search "verify fix reachable from master"` returned NO matches while
    `memory get` found every row) and independently by a ch-bsd run whose
    distinctive phrase returned five OTHER documents. recall is the only way
    the next session reaches a memory, so a row without a vector is half
    saved.

    The first fix put the drain in `finalize_save_state`, which made `rmx
    save-state` correct and left `rmx ingest-gmd --as-memory` — the SessionStart
    catch-up hook, `rmx memory sync-disk`, and any by-hand run — still writing
    vectorless rows. The rule belongs to the WRITE, not to one of its callers:
    an as-memory ingest implies memory vectors
    (`feedback_main_path_must_exercise_core_mechanisms`).

    `embed_batch(args) -> dict` is injected so this module never imports the
    daemon: the daemon op passes `_op_embed`, and the CLI's in-process branch
    passes the same function over its own store. One implementation, two
    injection points, no import cycle.

    Bounded, counted, and SAID — never raises, and never returns silence.
    Returns {"partition", "embedded", "remaining", "batches", "capped",
    "error"}.
    """
    out: dict = {"partition": partition, "embedded": 0, "remaining": None,
                 "batches": 0, "capped": False, "error": None}
    try:
        for i in range(int(batches)):
            res = embed_batch({"kinds": ["memory"], "limit": int(limit),
                               "rebuild": False, "partition": partition})
            if not isinstance(res, dict):
                out["error"] = f"embed returned {type(res).__name__}, not a dict"
                return out
            if res.get("ok") is False:
                out["error"] = res.get("error", "embed failed")
                return out
            out["batches"] = i + 1
            embedded = int(res.get("embedded", 0))
            out["embedded"] += embedded
            out["remaining"] = int(res.get("remaining", 0))
            if not out["remaining"]:
                return out
            # `embedded == 0` ends it too: a pass that can make no progress
            # would otherwise spin the full budget for nothing. EXCEPT a batch
            # whose rows all changed while the model ran (ch-bsd r10 #m-1):
            # they are still pending and the next batch embeds their new text.
            # The batch budget still bounds a row rewritten on every pass.
            if not embedded and not res.get("changed_while_encoding"):
                return out
        out["capped"] = True
    except Exception as e:      # noqa: BLE001 — reported, never hidden
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def render_memory_embed_line(emb: "dict | None") -> str:
    """One line for the drain's outcome, or "" when there was nothing to do.

    Shared so the daemon's report and the CLI's in-process report say the same
    thing — and so a FAILED drain is impossible to render as success. A memory
    that is saved and unreachable names the command that finishes the job.
    """
    if not emb:
        return ""
    if emb.get("error"):
        return (f"memory embed FAILED: {emb['error']} — the memories are "
                f"SAVED but recall cannot see them; run "
                f"`rmx embed --kinds memory` by hand")
    if emb.get("capped"):
        return (f"memory embed capped after {emb.get('batches')} batches: "
                f"{emb.get('embedded')} embedded, {emb.get('remaining')} "
                f"still without vectors — finish with "
                f"`rmx embed --kinds memory`")
    if emb.get("embedded"):
        return (f"memory embed: {emb['embedded']} row(s) now reachable by "
                f"recall in {emb.get('partition')}")
    return ""


def regenerate_memory_index(store_root: Path, files: list, *,
                            memory_only: bool, read_graph=None) -> dict:
    """Regenerate `MEMORY.md` after a bridge batch — plan-19's 19.4 R2, built by
    task 26.6 (plan-26), 2026-11-09.

    The index used to be written only by save-state, so a memory that reached
    the store any other way (the SessionStart `--detach` catch-up, a by-hand
    `ingest-gmd --as-memory`) was absent from the index until the next
    save-state. Rules:

    - The memdir is the STORE's memory root, `handoff.default_memory_dir(<the
      store's project root>)`, never the bridge's target: a target such as
      `impressions/` or one file resolves to the same root, and no index is
      ever written inside the target.
    - Only a batch that ingested at least one file under that root regenerates
      it (a sessions-card ingest does not).
    - MARKER-GATED (task-26.6 r2 s2): only a root that `memory_layout.
      is_organised` (the ONE marker reader) is rewritten. An un-organised dir
      keeps HEAD's behaviour — the bridge writes no index there.
    - The global store has no project memory root: skipped and SAID.

    Returns `{status, memdir?, lines?, report?, reason?}` with status one of
    `written`, `refused` (the write said why and left the index untouched: bsd-267 M6,
    bug-430), `unorganised`, `skipped`. A marker that cannot be read RAISES
    (`memory_layout.MemoryLayoutError`) — the caller reports it; it is never
    read as "not organised"."""
    import io

    from refmatrix import handoff, memory_index, memory_layout

    if memory_only:
        return {"status": "skipped", "no_memory_root": True,
                "reason": "the global store has no project memory root"}
    memdir = handoff.default_memory_dir(Path(store_root).parent)
    mroot = memdir.resolve()
    inside = False
    for f in files:
        try:
            Path(f).resolve().relative_to(mroot)
        except ValueError:
            continue
        inside = True
        break
    if not inside:
        return {"status": "skipped", "memdir": str(memdir),
                "reason": "no ingested file under the store's memory root"}
    if not memory_layout.is_organised(memdir):
        return {"status": "unorganised", "memdir": str(memdir)}
    # Task 26.7 (19.3 R5, bsd-267-early B1): the organised render reads the store's graph
    # (subjects, the no-line set) as of THIS batch. `read_graph` is the caller's reader over
    # its writer store -- the daemon's `_bridge_index_graph`. Without one the write takes the
    # no-daemon path (the last snapshot, with its note), and the report says so.
    graph = read_graph() if read_graph is not None else None
    buf = io.StringIO()
    lines = memory_index.write(memdir, out=buf, graph=graph)
    return {"status": "written" if lines else "refused", "memdir": str(memdir), "lines": lines,
            "graph": "writer" if graph is not None else "snapshot",
            "report": buf.getvalue().strip()}


def render_memory_index_line(idx: "dict | None") -> str:
    """One report line for `regenerate_memory_index`, or "" when there is
    nothing a reader needs (an un-organised dir, a non-memory batch). Shared by
    the daemon's report and the CLI's in-process report, like the embed line."""
    from refmatrix.memory_index import INDEX_NAME

    if not idx:
        return ""
    st = idx.get("status")
    if st == "error":
        return (f"{INDEX_NAME} NOT regenerated: {idx.get('error')} — "
                f"the memories are SAVED; fix the cause and run save-state")
    if st == "written":
        rep = idx.get("report") or ""
        return (f"{INDEX_NAME} regenerated in {idx.get('memdir')} "
                f"({idx.get('lines')} line(s))" + (f"\n{rep}" if rep else ""))
    if st == "refused":
        # The write's own lines say the refusal, its remedy and "index left untouched"; no
        # "regenerated (0 line(s))" above them (bsd-267 M6, bug-430: the 26.6 shape).
        return idx.get("report") or f"{INDEX_NAME}: index left untouched in {idx.get('memdir')}"
    if st == "skipped" and idx.get("no_memory_root"):
        return f"{INDEX_NAME} not regenerated: {idx.get('reason')}"
    return ""


def regenerate_memory_index_reported(store_root: Path, files: list, *,
                                     memory_only: bool, read_graph=None) -> dict:
    """`regenerate_memory_index`, with a failure CAPTURED as `status: error`
    instead of raised: by the time the index is regenerated the batch's rows are
    committed, and failing the whole ingest would report saved memories as
    lost. The error is carried in the result and rendered into the report by
    `render_memory_index_line` (CLAUDE.md #no-silent-failures). Every exception
    type is captured, as `drain_memory_vectors` does: this runs after the
    daemon's ingest try-block, so an escaped error would leave the job reading
    `running` forever and every bridge waiting on it would time out."""
    try:
        return regenerate_memory_index(store_root, files, memory_only=memory_only,
                                       read_graph=read_graph)
    except Exception as exc:      # noqa: BLE001 — reported in the result, never hidden
        return {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
