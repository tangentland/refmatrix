#!/usr/bin/env python3
"""gmd lint — validate Graph Markdown documents.

Two phases:
  Phase 1 (doc-level) — always hard errors. Per-file structure the author
    controls: duplicate {#id}, malformed rel:, dangling SAME-DOC [[#id]],
    frontmatter sanity. Runs for every target.
  Phase 2 (cross-doc) — corpus resolution: dangling [[doc#id]] / wrong anchor
    in another doc. These are hard errors ONLY when a directory/corpus is in
    scope (the scan can actually see the targets). For single-file / file-list
    targets they downgrade to WARNINGS, so linting one new file never throws
    on links to docs outside the scan. CI lints the tree (dir → phase 2 on).

Phase selection:
  - default: AUTO — phase 2 on iff any target is a directory.
  - --phase1 : force doc-level only (cross-doc unresolved → warning).
  - --phase2 : force cross-doc errors (e.g. file targets + --scope corpus).
  - --scope <path> : add files to the resolution set without reporting their
    own issues (resolve cross-tree refs without scanning the whole tree).
  - --reconcile : link-reconciliation mode. AUTO-DISCOVERS the corpus for each
    target — walks up to the repo root (nearest ancestor with a `.git`), adds
    that whole tree as resolution scope, and ALSO adds the project's Claude
    memory dir (~/.claude/projects/<dashified-repo-path>/memory) when it exists
    — then forces phase 2. Turns a single-file lint's "dangling because
    unscanned" WARNINGS into real cross-doc checks: links that resolve anywhere
    in the repo/memory corpus pass; only genuinely-missing targets error. Use
    it to validate one file's cross-doc links without enumerating every --scope.

Strictness:
  - default: warnings are reported and the exit stays 0.
  - --strict : any warning also exits 1, and the summary line ends
    `(strict: warnings fail)`. For a repository's commit gate: a warning tier
    that never fails is read by nobody, so a new warning there would not be
    read either (refmatrix task 31.4, 2026-11-29: its gate stood at 93
    warnings). Opt-in, so the single-file lint a memory hook runs, and every
    project that does not ask for it, keeps today's behaviour. It covers every
    warn class, including one added later: nothing has to remember to promote it.

GMD 0.2 (refmatrix task 35.0, 2026-12-08):
  - `gmd: "0.2"` declares 0.2; a `"0.1"` doc keeps its exact 0.1 meaning, and any
    other value is the warning `unknown-gmd-version` (the doc is read as 0.1).
  - Node attributes: an attribute block (`key: value` lines right after an
    anchored heading) is read in 0.2 docs only; the inline list `{#id k=v}` is
    read in every doc, with the one grammar both parsers use (`ATTR_LIST_RE`).
  - Edge attributes: the `{...}` tail of a `rel:` line is read in every doc and
    checked in 0.2 docs only (`bad-edge-attrs`, `duplicate-edge-attr`,
    `duplicate-edge`, `bad-edge-weight`).
  - Commit targets `[[commit:<sha>]]` (0.2 docs) resolve in git, existence only
    (`bad-commit-ref`, `dangling-commit`, the warning `commit-unchecked`).
  - Record schemas: `.gmd/config.yml` `record_kinds:` and `edge_facets:`, read
    strictly (`bad-config`), give `schema-attr` and `schema-edge`.
  - Views: `<!-- gmd:view ... -->` regions are rendered from their records and
    compared byte for byte (`stale-view` and the `view-*` codes); a marker in a
    0.1 doc is `needs-0.2`. `view_records(path)` and `view_sources(path)` are
    the public record API.

Branch-aware resolution (refmatrix task 35.0 D7, L556):
  - --against REF : for cross-doc resolution only, add the GMD docs of the tree
    that merging REF into HEAD would give (`git merge-tree --write-tree REF
    HEAD`): an added or modified *.md/*.gmd path under the targets and --scope
    paths resolves against the merge tree's blob, a deleted one leaves the
    table, every other path resolves against the working tree. Each file's own
    issues are still the working tree's. So a link to a doc REF gained after the
    branch's base resolves, while a link to a doc either side deleted, or to an
    anchor REF removed, still fails (the merge result, not the union). The
    summary gains `against <REF> <12 hex>: +a ~m -d docs, <k> refs resolved only
    there`. A conflict uses no merge-tree doc: one stderr line names the
    conflicted paths and the summary says `against <REF>: off (conflict)`.
    Exit 2 when REF does not resolve, the cwd is not in a git checkout, git is
    older than 2.38, or merge-tree fails for another reason.

Usage:
  gmd lint <file-or-dir> [...] [--phase1|--phase2] [--reconcile] [--scope P]
           [--strict] [--against REF]

Exit codes:
  0 = no errors (warnings allowed, unless --strict)
  1 = errors found, or (--strict) warnings found
  2 = invocation error
"""

from __future__ import annotations

import fnmatch
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

RECOMMENDED_VERBS = {
    # GMD primer + ADR vocab.
    "supports", "contradicts", "derives-from", "supersedes",
    "amends",
    "depends-on", "instance-of", "part-of", "mentions",
    "defines", "example-of", "parent", "defined-in",
    "evidence-for", "motivates", "solves",
    "implements", "realizes", "specifies", "specified-by",
    "encoded-as", "catalogs",
    # MEMORY-RULES memory-layer vocab.
    "related-to", "reinforces", "recalls",
}

# Canonical memory `metadata.type` enum (mirrors ~/.claude/MEMORY-RULES.md
# #frontmatter). Files carrying `metadata.node_type: memory` should declare a
# `metadata.type` drawn from this set. `guardrail` = enforceable action-policy
# rule compiled into auto-mode (p20-0). This is a WARN-level check: an unknown
# type fails lint only under --strict (a repository gate that asks for it), so
# it can't regress other projects — elsewhere it only flags drift.
# `curated`/`observation`/`note`/`decision` are the rmx-side sync-disk defaults
# and are accepted alongside the authored types. `session/recall-state` is the
# type rmx writes on every save-state (`savestate_*.md`, refmatrix handoff.py):
# without it every save-state warned, 50 of refmatrix's 93 standing warnings
# (task 31.4 R3).
KNOWN_MEMORY_TYPES = {
    "user", "feedback", "project", "reference", "impression", "guardrail",
    "curated", "observation", "note", "decision",
    "session/recall-state",
}

ID_RE = re.compile(r"\{#([a-z0-9][a-z0-9._/-]*)([^}]*)\}")
WIKILINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
REL_RE = re.compile(
    r"^rel:\s+([a-z][a-z0-9-]*)\s*->\s*(\S+(?:\s+\S+)*?)(?:\s*\{([^}]*)\})?\s*$"
)
FRONTMATTER_DELIM = "---"

# A genuinely-flat file opts out IN THE FILE, with a reason, so the exemption
# is visible to a reader instead of hidden in the linter:
#     <!-- not-gmd: flat one-line-per-entry index, see MEMORY-RULES -->
NOT_GMD_RE = re.compile(r"^<!--\s*not-gmd:\s*(.*?)\s*-->\s*$")
CODE_FENCE_RE = re.compile(r"^(```|~~~)")
# Inline code is matched as CommonMark backtick RUNS: an opening run of N
# backticks, not adjacent to another backtick, closes at the next run of exactly
# N. The old single-run pattern read a ``double-backtick`` span as two empty
# spans and exposed an anchor or wikilink quoted inside it (bug-179 R3b,
# 2026-11-09). Masking keeps the line length, so column offsets stay valid.
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")

# ---- GMD 0.2 (refmatrix task 35.0) ------------------------------------------------------------
# The versions this toolkit knows. Any other `gmd:` value warns (`unknown-gmd-version`) and the
# doc is read as 0.1, so a mistyped 0.2 doc never gains attributes silently.
GMD_VERSIONS = ("0.1", "0.2")
# An attribute line (SPEC §3a): column 0, a lower-case key, `: `, a non-empty value; trailing
# spaces and tabs are stripped. `refmatrix.ingest_gmd` uses this exact pattern (parity).
ATTR_LINE_RE = re.compile(r"^([a-z][a-z0-9_-]*): [ \t]*(\S.*?)[ \t]*$")
# The one attribute-list grammar (SPEC §3): inline node attributes, edge attributes, view params.
ATTR_LIST_RE = re.compile(r'([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)')
# The store's own meta keys and the syntax words: never a node attribute (`reserved-attr`). An
# inline `alias=[...]` is SPEC §3's alias form, so the inline list may carry `alias`.
RESERVED_BLOCK_KEYS = {"id", "rel", "alias", "aliases", "doc", "anchor", "level", "line",
                       "gmd_node"}
RESERVED_INLINE_KEYS = RESERVED_BLOCK_KEYS - {"alias"}
# `[[commit:<sha>]]` (SPEC §4): 8 to 64 lower-case hex, no anchor.
COMMIT_PREFIX = "commit:"
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{8,64}$")
WEIGHT_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
COMMIT_CHECK_TIMEOUT = 5.0
# View markers (SPEC §10a): column 0, outside fences.
VIEW_OPEN_RE = re.compile(r"^<!--\s*gmd:view(?:\s+(.*?))?\s*-->\s*$")
VIEW_END_RE = re.compile(r"^<!--\s*gmd:view-end\s*-->\s*$")


# Project-local additions to RECOMMENDED_VERBS, loaded from `.gmd/config.yml`
# (`extra_verbs:`). Populated by main() before ingest. Previously that config key
# was written by `gmd init` and never read by anything.
EXTRA_VERBS: set[str] = set()


def strip_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


@dataclass
class Issue:
    path: Path
    line: int
    severity: str  # "error" | "warn"
    code: str
    msg: str

    def fmt(self) -> str:
        return f"{self.path}:{self.line}: {self.severity}: [{self.code}] {self.msg}"


@dataclass
class Doc:
    path: Path
    doc_id: str | None = None
    gmd_version: str | None = None
    imports: list[str] = field(default_factory=list)
    node_ids: dict[str, int] = field(default_factory=dict)  # id -> line
    refs: list[tuple[int, str, str | None, str, bool]] = field(default_factory=list)
    # (line, raw, target_doc, target_anchor, in_rel)
    rels: list[tuple[int, str, str]] = field(default_factory=list)
    # (line, verb, target_raw)
    external_ids: set[str] = field(default_factory=set)
    # Its frontmatter `id`/`title`/`name` is a list (`bad-frontmatter-type`): kept out of the
    # id table, so a list never reaches the `key in docs` lookup.
    type_refused: bool = False
    # ---- GMD 0.2 (task 35.0) ----
    # The version the doc is READ as: "0.2" or "0.1" (an unknown value reads as 0.1).
    read_as: str = "0.1"
    node_type: str | None = None
    lines: list[str] = field(default_factory=list)
    body_start: int = 0
    # anchor -> its attributes, inline pairs in written order, then block pairs (D2).
    attrs: dict[str, dict[str, str]] = field(default_factory=dict)
    aliases: dict[str, list[str]] = field(default_factory=dict)
    # (line, level, anchor or None, title) for every heading outside fences.
    headings: list[tuple[int, int, str | None, str]] = field(default_factory=list)
    # heading line -> (anchor or None, [(line, key, value)], run-on line or None)
    blocks: dict[int, tuple[str | None, list[tuple[int, str, str]], int | None]] = field(
        default_factory=dict)
    # rel: line -> its attributes (only a tail that parses whole and is non-empty), and -> its
    # owner, the nearest anchored heading above it ("" = the doc root), D2b.
    rel_attrs: dict[int, dict[str, str]] = field(default_factory=dict)
    rel_owner: dict[int, str] = field(default_factory=dict)
    # rel: line -> the owner the STORE gives it ("" = the doc root): the enclosing heading,
    # an unanchored one included under its auto id `_hN` (`store_owners`). The graph diff
    # keys edges on it (bug-673); D2b's identity above stays the nearest anchored heading.
    store_owner: dict[int, str] = field(default_factory=dict)
    # One per target: (line, owner, verb, target as written).
    edges: list[tuple[int, str, str, str]] = field(default_factory=list)
    # (line, the ref as written, without the brackets): `[[commit:...]]` in a 0.2 doc.
    commit_refs: list[tuple[int, str]] = field(default_factory=list)
    # Views (D5): {"line", "end", "params", "owner_line", "owner"}; end None = unclosed.
    views: list[dict] = field(default_factory=list)


def parse_frontmatter(lines: list[str]) -> tuple[dict, int]:
    """Return (frontmatter_dict, body_start_line_index). Minimal YAML."""
    if not lines or lines[0].strip() != FRONTMATTER_DELIM:
        return {}, 0
    fm: dict = {}
    i = 1
    current_list_key: str | None = None
    while i < len(lines) and lines[i].strip() != FRONTMATTER_DELIM:
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if stripped.startswith("- ") and current_list_key:
            fm[current_list_key].append(stripped[2:].strip())
            i += 1
            continue
        if ":" in stripped:
            key, _, val = stripped.partition(":")
            key = key.strip()
            val = val.strip()
            if val == "":
                fm[key] = []
                current_list_key = key
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                if inner:
                    fm[key] = [x.strip().strip("\"'") for x in inner.split(",")]
                else:
                    fm[key] = []
                current_list_key = None
            else:
                fm[key] = val.strip("\"'")
                current_list_key = None
        i += 1
    body_start = i + 1 if i < len(lines) else i
    return fm, body_start


# The frontmatter keys whose value must be a string (refmatrix task 31.1 R3). `name:` is the
# legacy id alias, read only when there is no `id:`.
FRONTMATTER_STRING_KEYS = ("id", "title")


def frontmatter_type_issues(path: Path, fm: dict) -> list[Issue]:
    """One `bad-frontmatter-type` error on line 1 per frontmatter key whose value is a
    NON-EMPTY list: `id`, `title`, and `name` when it stands in for an absent `id`. An empty
    value (`id:`, `id: []`, `title:`) is absent, not an error, as the ingester reads it."""
    keys = list(FRONTMATTER_STRING_KEYS)
    if not fm.get("id"):
        keys.append("name")
    out = []
    for key in keys:
        val = fm.get(key)
        if isinstance(val, list) and val:
            out.append(Issue(path, 1, "error", "bad-frontmatter-type",
                             f"frontmatter `{key}` must be a string, got a list: {val!r}"))
    return out


def parse_attr_list(raw: str) -> tuple[list[tuple[str, str]], bool]:
    """`ATTR_LIST_RE` over `raw`: (pairs in written order, values with surrounding quotes
    stripped; whether the text parses WHOLE, i.e. nothing but pairs and whitespace). The colon
    form `{k: "v"}` does not parse whole (`bad-edge-attrs`)."""
    pairs: list[tuple[str, str]] = []
    pos = 0
    whole = True
    for m in ATTR_LIST_RE.finditer(raw):
        if raw[pos:m.start()].strip():
            whole = False
        pairs.append((m.group(1), m.group(2).strip().strip('"')))
        pos = m.end()
    if raw[pos:].strip():
        whole = False
    return pairs, whole


def inline_attrs(raw: str) -> tuple[dict[str, str], list[str], list[str]]:
    """An anchor's inline list (`{#id k=v ...}`), as `parse_gmd` reads it: (attributes,
    aliases from `alias=[...]`, keys written twice)."""
    attrs: dict[str, str] = {}
    aliases: list[str] = []
    dups: list[str] = []
    for k, v in ATTR_LIST_RE.findall(raw):
        v = v.strip()
        if k == "alias" and v.startswith("[") and v.endswith("]"):
            for tok in v[1:-1].split(","):
                tok = tok.strip().strip("\"'")
                if tok:
                    aliases.append(tok)
            continue
        if k in attrs:
            dups.append(k)
        attrs[k] = v.strip('"')
    return attrs, aliases, dups


def edge_attrs(tail: "str | None") -> dict[str, str]:
    """The attributes of a `rel:` line's `{...}` tail: empty unless it parses whole (D2b).
    `refmatrix.ingest_gmd` reads the same (parity)."""
    if not tail:
        return {}
    pairs, whole = parse_attr_list(tail)
    return dict(pairs) if whole else {}


def heading_anchor(line: str) -> tuple[str | None, str]:
    """(anchor or None, title without its `{#...}`) of a heading line."""
    hm = HEADING_RE.match(line)
    if not hm:
        return None, ""
    rest = hm.group(2)
    scan = strip_inline_code(line)
    off = hm.start(2)
    m = ID_RE.search(scan, off)
    if not m:
        return None, rest.strip()
    a, b = m.start() - off, m.end() - off
    return m.group(1), (rest[:a] + rest[b:]).strip()


def attr_blocks(lines: list[str], body_start: int
                ) -> dict[int, tuple[str | None, list[tuple[int, str, str]], int | None]]:
    """The attribute blocks of a 0.2 doc (SPEC §3a), keyed by heading line (1-based):
    (the heading's anchor or None, [(line, key, value)], the run-on line or None).

    A candidate run starts at the first non-blank line after a heading and runs while each line
    is an attribute line or a `rel:` line; a blank line, a heading, a fence or EOF ends it. A run
    with at least one attribute line is the block; a line of any other shape before its end is
    the run-on line (`attr-block-run-on`) and ends it. A run of `rel:` lines only is not a
    block. `refmatrix.ingest_gmd.attr_blocks` is this function's twin (parity)."""
    out: dict = {}
    in_code = False
    pending: "tuple[int, str | None] | None" = None
    i, n = body_start, len(lines)
    while i < n:
        line = lines[i]
        if CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
            pending = None
            i += 1
            continue
        if in_code:
            i += 1
            continue
        if HEADING_RE.match(line):
            pending = (i + 1, heading_anchor(line)[0])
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
            if (not ln.strip() or HEADING_RE.match(ln) or CODE_FENCE_RE.match(ln.strip())):
                break
            if ln.startswith("rel:"):
                j += 1
                continue
            am = ATTR_LINE_RE.match(ln)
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


def _merge_block(doc: Doc, path: Path, anchor: str, inline: dict[str, str],
                 block: tuple, issues: list[Issue]) -> None:
    """Add a heading's block pairs after its inline pairs (D2 order), with the block errors."""
    merged = doc.attrs.setdefault(anchor, {})
    seen: set[str] = set()
    for ln, k, v in block[1]:
        if k in seen:
            issues.append(Issue(path, ln, "error", "duplicate-attr",
                                f"attribute `{k}` written twice in the block of `{{#{anchor}}}`"))
        seen.add(k)
        if k in inline:
            issues.append(Issue(path, ln, "error", "attr-conflict",
                                f"attribute `{k}` is in both the block and the inline list of "
                                f"`{{#{anchor}}}`"))
        if k in RESERVED_BLOCK_KEYS:
            issues.append(Issue(path, ln, "error", "reserved-attr",
                                f"attribute `{k}` is reserved (the store's own meta key or a "
                                "syntax word)"))
        merged[k] = v


def _block_issues(doc: Doc, path: Path, blocks: dict) -> list[Issue]:
    out: list[Issue] = []
    for h_line, (anchor, found, runon) in sorted(blocks.items()):
        if anchor is None:
            out.append(Issue(path, h_line, "error", "attr-no-anchor",
                             "an attribute block under a heading with no anchor: an attribute "
                             "must be addressable, so anchor the heading `{#id}`"))
        if runon is not None:
            out.append(Issue(path, runon, "error", "attr-block-run-on",
                             f"line {runon} runs on from the attribute block at line "
                             f"{found[0][0]} without a blank line: a key with a typo, or prose "
                             "that needs a blank line above it"))
    return out


def _edge_identity_issues(doc: Doc, path: Path) -> list[Issue]:
    """`duplicate-edge`: one (owner, verb, target) on two lines of a doc (D2b identity)."""
    out: list[Issue] = []
    first: dict[tuple[str, str, str], int] = {}
    for ln, owner, verb, target in doc.edges:
        key = (owner, verb, target.strip())
        if key in first and first[key] != ln:
            out.append(Issue(path, ln, "error", "duplicate-edge",
                             f"edge `#{owner or 'root'} rel: {verb} -> {target}` also at line "
                             f"{first[key]}; one edge per (owner, verb, target): merge the "
                             "lines, a list value in one attribute"))
        else:
            first.setdefault(key, ln)
    return out


def parse_doc(path: Path) -> tuple[Doc, list[Issue]]:
    issues: list[Issue] = []
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    fm, body_start = parse_frontmatter(lines)
    doc = Doc(path=path)
    # `id:` is canonical per MEMORY-RULES. Legacy memory files used
    # `name:` instead; treat that as an alias so old files keep
    # resolving against their filename-stem wikilinks. If neither is
    # present, the filename stem is the last-resort fallback so a
    # well-named legacy file still indexes.
    doc.doc_id = fm.get("id") or fm.get("name") or path.stem
    if isinstance(doc.doc_id, str):
        shape = id_shape_issue(path, 1, "bad-doc-id", doc.doc_id)
        if shape:
            issues.append(shape)
    # A non-empty list `id:` or `title:` (or a legacy `name:` read as the id) is an ERROR
    # (refmatrix task 31.1 R3, bug-255, 2026-11-29). The minimal parser makes strings and
    # lists only; a list id crashed `main` with a traceback naming no file (`key in docs`),
    # and a list title passed with 0 errors while the store ingester refused the file. The
    # rule is the ingester's (`parse_gmd` raises `GmdFrontmatterError`): an empty value is
    # absent on both sides. A refused doc keeps its other doc-level checks but stays out of
    # the id table cross-doc links resolve against (`main._ingest`).
    for issue in frontmatter_type_issues(path, fm):
        issues.append(issue)
        doc.type_refused = True
    doc.gmd_version = fm.get("gmd")
    # Memory files are GMD-equivalent even when the legacy frontmatter
    # never set `gmd:`. Detect via the memory marker the
    # MEMORY-RULES schema mandates (`metadata.node_type: memory`) and
    # treat as GMD so cross-references between memories resolve. The
    # minimal YAML parser in parse_frontmatter flattens nested keys,
    # so the marker shows up at the top level too — accept either.
    if doc.gmd_version is None:
        meta = fm.get("metadata")
        nested_node_type = (
            meta.get("node_type") if isinstance(meta, dict) else None
        )
        if fm.get("node_type") == "memory" or nested_node_type == "memory":
            doc.gmd_version = "0.1"
    # GMD 0.2 (task 35.0 D1): "0.2" reads as 0.2; "0.1" and every other value read as 0.1, and
    # an unknown value warns, so a mistyped 0.2 doc never loses its attributes silently.
    if doc.gmd_version is not None:
        if doc.gmd_version == "0.2":
            doc.read_as = "0.2"
        elif doc.gmd_version not in GMD_VERSIONS:
            issues.append(Issue(
                path, 1, "warn", "unknown-gmd-version",
                f"`gmd: {doc.gmd_version!r}` is not a GMD version this toolkit knows "
                f"({', '.join(GMD_VERSIONS)}); the doc is read as 0.1, so attribute blocks "
                "and views in it are not read",
            ))
    v02 = doc.read_as == "0.2"
    _nt = fm.get("node_type")
    doc.node_type = _nt if isinstance(_nt, str) and _nt else None
    doc.lines = lines
    doc.body_start = body_start

    # Memory `metadata.type` enum check (WARN-only, never fails lint). The
    # minimal frontmatter parser flattens nested `metadata.*` keys to the top
    # level, so `metadata.type: guardrail` surfaces as fm["type"]. Only assess
    # files that self-identify as memories.
    _meta = fm.get("metadata")
    _nested_node_type = _meta.get("node_type") if isinstance(_meta, dict) else None
    if fm.get("node_type") == "memory" or _nested_node_type == "memory":
        _mtype = fm.get("type")
        if isinstance(_meta, dict) and _meta.get("type"):
            _mtype = _meta.get("type")
        if isinstance(_mtype, str) and _mtype and _mtype not in KNOWN_MEMORY_TYPES:
            issues.append(Issue(
                path, 1, "warn", "unknown-memory-type",
                f"metadata.type `{_mtype}` not in known memory-type enum "
                f"({', '.join(sorted(KNOWN_MEMORY_TYPES))})",
            ))

    imports = fm.get("imports", [])
    if isinstance(imports, list):
        doc.imports = imports

    # A missing `gmd:` key is an ERROR, not a warning (40edd2f, 2026-10-02).
    # As a warning it was the gate that could not fail: a file without the key
    # is never recognized as GMD, so NONE of its anchors, wikilinks or `rel:`
    # edges are checked — and nine in-scope docs drifted out of the graph
    # unnoticed while `lint-gmd.sh` reported success. A linter that reports
    # malformed constructs cannot report ABSENT ones unless it insists the file
    # declare itself.
    #
    # RESTORED 2026-10-06: `84cd783` ("sync gmd tooling") replaced this file
    # with the upstream canonical copy, which still had the warning, so the
    # gate silently reverted four commits after it landed and took seven tests
    # with it. That commit's own verification — "lint error counts are
    # identical before and after in this repo" — could not see the regression,
    # because 40edd2f had already converted every file that lacked the key.
    # A check whose corpus is clean cannot tell you it stopped checking.
    #
    # Genuinely-flat files opt out IN THE FILE, with a reason (NOT_GMD_RE).
    # MEMORY.md keeps its by-name exemption because it is GENERATED (bug-042)
    # and the generator would have to learn to emit the marker.
    if doc.gmd_version is None and path.name != "MEMORY.md":
        opt_out = NOT_GMD_RE.match(lines[0].strip()) if lines else None
        if opt_out is None:
            issues.append(Issue(
                path, 1, "error", "no-gmd-version",
                "no `gmd:` key — file not recognized as GMD, so its anchors, "
                "wikilinks and `rel:` edges are NOT checked. Add "
                '`gmd: "0.1"` frontmatter, or opt out on line 1 with '
                "`<!-- not-gmd: <reason> -->`",
            ))
        elif not opt_out.group(1).strip():
            issues.append(Issue(
                path, 1, "error", "not-gmd-no-reason",
                "`not-gmd` opt-out carries no reason — say why this file is "
                "flat so the next reader need not guess",
            ))

    in_code = False
    fence_opened_at = 0
    # GMD 0.2: attribute blocks (0.2 docs only, D1/D2) and the lines they hold.
    blocks = attr_blocks(lines, body_start) if v02 else {}
    doc.blocks = blocks
    attr_line_at: dict[int, tuple[str, str]] = {}
    for _h, (_a, _found, _ro) in blocks.items():
        for _ln, _k, _v in _found:
            attr_line_at[_ln] = (_k, _v)
    owner = ""  # the nearest anchored heading above (D2b identity); "" = the doc root
    heading_level = 0
    heading_line = 0
    open_view: "dict | None" = None

    for idx, line in enumerate(lines):
        line_no = idx + 1
        if idx < body_start:
            continue
        if CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
            if in_code:
                fence_opened_at = line_no
            continue
        if in_code:
            continue

        scan_line = strip_inline_code(line)

        hm = HEADING_RE.match(line)
        if hm:
            h_anchor, h_title = heading_anchor(line)
            heading_level = len(hm.group(1))
            heading_line = line_no
            doc.headings.append((line_no, heading_level, h_anchor, h_title))
            if h_anchor is not None:
                owner = h_anchor

        # View markers (D5): column 0, outside fences. Read in every version so a 0.1 doc's
        # marker is `needs-0.2` (D1's one exception) instead of a comment nothing checks.
        vm = VIEW_OPEN_RE.match(line)
        if vm:
            if open_view is not None:
                doc.views.append(open_view)  # unclosed: no end before the next open
            h = doc.headings[-1] if doc.headings else None
            open_view = {"line": line_no, "end": None, "params": (vm.group(1) or "").strip(),
                         "owner_line": h[0] if h else None, "owner": h[2] if h else None}
            if not v02:
                issues.append(Issue(
                    path, line_no, "error", "needs-0.2",
                    "a view marker needs `gmd: \"0.2\"`; in a 0.1 doc it is a comment nothing "
                    "checks",
                ))
            continue
        if VIEW_END_RE.match(line):
            if open_view is not None:
                open_view["end"] = line_no
                doc.views.append(open_view)
                open_view = None
            continue

        # Extract {#id} anchors (heading or end-of-line on other blocks).
        # bug-179 (2026-11-09): a compaction packed 7-30 ids per line into one
        # ledger; lint registered every one and passed with 0 errors while the
        # store ingester registers only the first, so 188 of 200 ids resolved to
        # nothing. Lint now registers what the store registers: never an id on
        # a `rel:` line (SPEC §5 gives that `{...}` slot to edge attributes, and
        # the trigger is the bare prefix, well-formed or not), and only the
        # first id of any other line, with an error for the rest.
        id_matches = list(ID_RE.finditer(scan_line))
        if line.startswith("rel:") and id_matches:
            issues.append(Issue(
                path, line_no, "error", "anchor-on-rel",
                f"{{#{id_matches[0].group(1)}}} on a rel: line — a rel: line is not a "
                "block; put the id on the paragraph above",
            ))
            id_matches = []
        elif line_no in attr_line_at and id_matches:
            # GMD 0.2: like a `rel:` line, an attribute line is not a block, so no anchor is
            # registered there (parse_gmd registers none either).
            issues.append(Issue(
                path, line_no, "error", "anchor-on-attr",
                f"{{#{id_matches[0].group(1)}}} on an attribute line — an attribute line is "
                "not a block; anchor the heading instead",
            ))
            id_matches = []
        elif len(id_matches) > 1:
            ids = ", ".join(m.group(1) for m in id_matches)
            issues.append(Issue(
                path, line_no, "error", "multi-anchor",
                f"{len(id_matches)} block ids on one line ({ids}) — SPEC §3 allows one "
                "id per block; the store registers only the first",
            ))
            id_matches = id_matches[:1]
        for m in id_matches:
            _shape = id_shape_issue(path, line_no, "bad-id", m.group(1))
            if _shape:
                issues.append(_shape)
            anchor = m.group(1)
            attrs = m.group(2).strip()
            if anchor in doc.node_ids:
                issues.append(Issue(
                    path, line_no, "error", "duplicate-id",
                    f"duplicate anchor `{anchor}` (also at line {doc.node_ids[anchor]})",
                ))
            else:
                doc.node_ids[anchor] = line_no
                # The inline list, read with parse_gmd's exact grammar in every version.
                i_attrs, i_aliases, _dups = inline_attrs(m.group(2))
                doc.attrs[anchor] = i_attrs
                if i_aliases:
                    doc.aliases[anchor] = i_aliases
                if v02:
                    for k in i_attrs:
                        if k in RESERVED_INLINE_KEYS:
                            issues.append(Issue(
                                path, line_no, "error", "reserved-attr",
                                f"attribute `{k}` on `{{#{anchor}}}` is reserved (the store's "
                                "own meta key or a syntax word)",
                            ))
                    if hm and heading_line == line_no and line_no in blocks:
                        _merge_block(doc, path, anchor, i_attrs, blocks[line_no], issues)
            if "external=true" in attrs:
                doc.external_ids.add(anchor)

        # rel: lines
        if line.startswith("rel:"):
            m = REL_RE.match(line)
            if not m:
                issues.append(Issue(
                    path, line_no, "error", "malformed-rel",
                    f"rel: line does not match `rel: <verb> -> <target> [{{attrs}}]`: {line!r}",
                ))
                continue
            verb = m.group(1)
            target_raw = m.group(2).strip()
            doc.rels.append((line_no, verb, target_raw))
            doc.rel_owner[line_no] = owner
            tail = m.group(3)
            e_attrs = edge_attrs(tail)
            if e_attrs:
                doc.rel_attrs[line_no] = e_attrs
            wls = [w.group(0) for w in WIKILINK_RE.finditer(target_raw)]
            for t in (wls or [target_raw]):
                doc.edges.append((line_no, owner, verb, t))
            if v02 and tail is not None:
                pairs, whole = parse_attr_list(tail)
                if not whole:
                    issues.append(Issue(
                        path, line_no, "error", "bad-edge-attrs",
                        f"edge attributes `{{{tail}}}` do not parse as `k=v` pairs (SPEC §5); "
                        "write `{k=v k2=\"two words\"}`",
                    ))
                seen: set[str] = set()
                for k, v in pairs:
                    if k in seen:
                        issues.append(Issue(
                            path, line_no, "error", "duplicate-edge-attr",
                            f"edge attribute `{k}` written twice on one edge",
                        ))
                    seen.add(k)
                    if k == "weight" and whole and not WEIGHT_RE.match(v):
                        issues.append(Issue(
                            path, line_no, "error", "bad-edge-weight",
                            f"edge `weight={v}` is not a decimal number",
                        ))
            if verb not in RECOMMENDED_VERBS and verb not in EXTRA_VERBS:
                issues.append(Issue(
                    path, line_no, "warn", "unknown-verb",
                    f"verb `{verb}` not in recommended vocabulary",
                ))
            for wm in WIKILINK_RE.finditer(target_raw):
                ref = wm.group(1)
                if v02 and ref.strip().startswith(COMMIT_PREFIX):
                    doc.commit_refs.append((line_no, ref.strip()))
                    continue
                doc_id, anchor = _split_ref(ref)
                doc.refs.append((line_no, ref, doc_id, anchor, True))
            if not WIKILINK_RE.search(target_raw):
                if not (target_raw.startswith("http://") or target_raw.startswith("https://")
                        or target_raw == "[]"):
                    issues.append(Issue(
                        path, line_no, "warn", "rel-target-shape",
                        f"rel target `{target_raw}` is not a [[wikilink]] or URL",
                    ))
            continue

        # Other wikilinks in body (skip inline code)
        for wm in WIKILINK_RE.finditer(scan_line):
            ref = wm.group(1)
            if v02 and ref.strip().startswith(COMMIT_PREFIX):
                doc.commit_refs.append((line_no, ref.strip()))
                continue
            doc_id, anchor = _split_ref(ref)
            doc.refs.append((line_no, ref, doc_id, anchor, False))

    if open_view is not None:
        doc.views.append(open_view)

    if v02:
        issues.extend(_block_issues(doc, path, blocks))
        issues.extend(_edge_identity_issues(doc, path))
        for line_no, ref in doc.commit_refs:
            sha = ref[len(COMMIT_PREFIX):]
            if not COMMIT_SHA_RE.match(sha):
                issues.append(Issue(
                    path, line_no, "error", "bad-commit-ref",
                    f"[[{ref}]] is not a commit ref: `[[commit:<sha>]]` takes 8 to 64 "
                    "lower-case hex characters and no anchor",
                ))

    # An UNCLOSED fence is the one malformation this linter was structurally
    # blind to: every heading, anchor and `rel:` edge after it is read as code
    # and simply never exists. That is not a formatting nit — it silently
    # DELETES graph nodes, and the linter reports zero errors while it does.
    # A stray fence in eval/production/longmemeval/REPORT.md removed its
    # `#next` node this way, in the very commit that fixed a renderer for
    # deleting graph edges (ch-bsd r4 #b-2-r4). Also lost in `84cd783`'s
    # upstream sync and restored 2026-10-06.
    if in_code:
        issues.append(Issue(
            path, fence_opened_at or 1, "error", "unclosed-fence",
            f"code fence opened at line {fence_opened_at} is never closed — "
            f"every heading, anchor and rel: edge after it is invisible",
        ))
    doc.store_owner = store_owners(lines, body_start, set(attr_line_at))

    return doc, issues


def store_owners(lines: list[str], body_start: int, attr_lines: "set[int]") -> dict[int, str]:
    """Each `rel:` line (1-based) -> the node the refmatrix bridge stores its edges under:
    `parse_gmd`'s owner walk, line for line. The owner is the enclosing heading, anchored or
    not; an unanchored heading is `_h<n>` (n counts unanchored headings and id collisions, a
    colliding id becomes `<id>_<n>`), and a body anchor claims its id first. The section
    contract's graph diff keys on it, so a write that moves a stored edge (an unanchored
    heading added above a `rel:`) is a drop to name (bsd-350 S1, bug-673).
    `refmatrix.ingest_gmd.parse_gmd` is this walk's twin; `check-gmd-parity.py` compares
    them (`[owner-parity]`)."""
    out: dict[int, str] = {}
    seen = {"__root__"}
    current, in_code, auto = "", False, 0
    for idx in range(body_start, len(lines)):
        line = lines[idx]
        line_no = idx + 1
        if CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
            continue
        if in_code:
            continue
        scan = strip_inline_code(line)
        hm = HEADING_RE.match(line)
        if hm:
            idm = ID_RE.search(scan, hm.start(2))
            if idm:
                nid = idm.group(1)
            else:
                auto += 1
                nid = f"_h{auto}"
            if nid in seen:
                auto += 1
                nid = f"{nid}_{auto}"
            seen.add(nid)
            current = nid
            continue
        if line.startswith("rel:") and REL_RE.match(line):
            out[line_no] = current
            continue
        if line.startswith("rel:") or line_no in attr_lines or not line.strip():
            continue
        bm = ID_RE.search(scan)
        if bm:
            seen.add(bm.group(1))
    return out


def _split_ref(ref: str) -> tuple[str | None, str]:
    """[[#id]] -> (None, 'id'); [[doc#id]] -> ('doc', 'id'); [[doc]] -> ('doc', '')."""
    ref = ref.strip()
    if ref.startswith("#"):
        return None, ref[1:]
    if "#" in ref:
        doc_id, _, anchor = ref.partition("#")
        return doc_id, anchor
    return ref, ""


def _norm_id(s: str) -> str:
    """Normalize a doc id for cross-form lookup. Kebab-case and
    snake-case slugs reference the same logical doc — `project-foo-bar`
    and `project_foo_bar` resolve to one another. Lowercase too so
    case drift doesn't break links."""
    return s.replace("-", "_").lower()


def resolve_refs(
    docs: dict[str, Doc],
    paths_by_id: dict[str, Doc],
    cross_doc_severity: str = "error",
    literal_ids: set[str] | None = None,
    ambiguous_stems: set[str] | None = None,
) -> list[Issue]:
    # Build a normalized lookup table alongside the literal one so
    # legacy kebab `name:` ids match new snake `id:` ids and vice
    # versa. Literal hits take precedence.
    #
    # `cross_doc_severity` is the severity for PHASE-2 cross-doc misses
    # (`dangling-doc`, `dangling-anchor`). "error" in corpus/dir mode;
    # "warn" in single-file / file-list mode where the scan can't be
    # expected to contain every referenced doc. Same-doc `[[#id]]`
    # (`dangling-local`) is PHASE 1 — always an error.
    norm_by_id = {_norm_id(k): v for k, v in paths_by_id.items()}
    literal_ids = literal_ids or set()
    ambiguous_stems = ambiguous_stems or set()
    issues: list[Issue] = []
    _proj_cache: dict[Path, str | None] = {}
    for doc in docs.values():
        # A doc's own project scopes its unprefixed refs: inside project `foo`,
        # `[[bar#x]]` may address `foo/bar`. Keeps every pre-existing unprefixed
        # link working once ids gain a project prefix.
        _dir = doc.path.parent
        if _dir not in _proj_cache:
            _proj_cache[_dir] = project_name(doc.path)
        _project = _proj_cache[_dir]
        for line_no, raw, doc_id, anchor, in_rel in doc.refs:
            if doc_id is None:
                if anchor and anchor not in doc.node_ids and anchor not in doc.external_ids:
                    issues.append(Issue(
                        doc.path, line_no, "error", "dangling-local",
                        f"[[#{anchor}]] does not resolve to any anchor in this doc",
                    ))
                continue
            # Literal id, then project-scoped, then the normalized
            # kebab/snake variants of each.
            target = paths_by_id.get(doc_id)
            if target is None and _project:
                target = paths_by_id.get(f"{_project}/{doc_id}")
            if target is None:
                target = norm_by_id.get(_norm_id(doc_id))
            if target is None and _project:
                target = norm_by_id.get(_norm_id(f"{_project}/{doc_id}"))
            if target is not None and doc_id in ambiguous_stems and doc_id not in literal_ids:
                issues.append(Issue(
                    doc.path, line_no, "warn", "ambiguous-stem",
                    f"[[{raw}]] resolves by filename stem `{doc_id}`, which "
                    f"matches several docs; use the project-prefixed id",
                ))
            if target is None:
                issues.append(Issue(
                    doc.path, line_no, cross_doc_severity, "dangling-doc",
                    f"[[{raw}]] — no doc with id `{doc_id}` in scanned set",
                ))
                continue
            if anchor and anchor not in target.node_ids and anchor not in target.external_ids:
                issues.append(Issue(
                    doc.path, line_no, cross_doc_severity, "dangling-anchor",
                    f"[[{raw}]] — doc `{doc_id}` has no anchor `{anchor}`",
                ))
    return issues


def _repo_root(path: Path) -> Path | None:
    """Nearest ancestor (including path's own dir) containing a `.git` entry."""
    start = path if path.is_dir() else path.parent
    for p in [start, *start.parents]:
        if (p / ".git").exists():
            return p
    return None


def load_config(root: Path) -> dict:
    """Read `.gmd/config.yml` from `root`. Minimal reader: the keys the
    linter honours (`project`, `extra_verbs`, `ignore`). Missing file or
    unparseable lines yield defaults — config is always optional.

    GMD 0.2 (task 35.0 D2b `#d2-edges-schema`): the `record_kinds:` and
    `edge_facets:` blocks have their own STRICT reader (`_read_schema_blocks`):
    read leniently, an unparseable schema line would silently become no schema,
    a gate that cannot fire. Its findings are `cfg["config_issues"]`, each a
    `bad-config` error naming `.gmd/config.yml:<line>`."""
    cfg: dict = {"project": None, "extra_verbs": [], "ignore": [],
                 "record_kinds": {}, "edge_facets": {}, "config_issues": []}
    f = root / ".gmd" / "config.yml"
    if not f.is_file():
        return cfg
    text_lines = f.read_text(encoding="utf-8").splitlines()
    owned = _block_lines(text_lines)
    current_list = None
    for n, raw in enumerate(text_lines, 1):
        if n in owned:
            continue
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- ") and current_list is not None:
            cfg[current_list].append(line[2:].strip().strip("\"'"))
            continue
        if ":" in line:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            if key not in ("project", "extra_verbs", "ignore"):
                current_list = None
                continue
            if val == "":
                cfg[key] = []
                current_list = key
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                cfg[key] = [x.strip().strip("\"'") for x in inner.split(",")] if inner else []
                current_list = None
            else:
                cfg[key] = val.strip("\"'")
                current_list = None
    _read_schema_blocks(f, text_lines, owned, cfg)
    return cfg


_SCHEMA_BLOCKS = ("record_kinds", "edge_facets")
_BLOCK_HEAD_RE = re.compile(r"^(record_kinds|edge_facets):\s*(?:#.*)?$")
_KIND_RE = re.compile(r"^  ([A-Za-z0-9][\w./-]*):\s*$")
_KIND_LIST_RE = re.compile(r"^    (attrs|edges):\s*\[(.*)\]\s*$")
_FACET_RE = re.compile(r"^  ([a-z][a-z0-9-]*):\s*\[(.*)\]\s*$")


def _block_lines(text_lines: list[str]) -> dict[int, str]:
    """Line number -> block name, for every line inside a `record_kinds:` or `edge_facets:`
    block (its head included): from the head to the next non-blank line at column 0."""
    owned: dict[int, str] = {}
    block = None
    for n, raw in enumerate(text_lines, 1):
        m = _BLOCK_HEAD_RE.match(raw)
        if m:
            block = m.group(1)
            owned[n] = block
            continue
        if block is None:
            continue
        if raw.strip() and not raw[0].isspace() and not raw.startswith("#"):
            block = None
            continue
        owned[n] = block
    return owned


def _flow_list(inner: str) -> list[str]:
    inner = inner.strip()
    return [x.strip().strip("\"'") for x in inner.split(",")] if inner else []


def _read_schema_blocks(f: Path, text_lines: list[str], owned: dict[int, str],
                        cfg: dict) -> None:
    """The strict reader of `record_kinds:` and `edge_facets:` (stdlib only, Python 3.9)."""
    known = RECOMMENDED_VERBS | set(cfg.get("extra_verbs") or [])
    issues = cfg["config_issues"]
    kinds: dict[str, dict] = cfg["record_kinds"]
    facets: dict[str, list[str]] = cfg["edge_facets"]
    kind_line: dict[str, int] = {}
    current = None

    def bad(n: int, msg: str) -> None:
        issues.append(Issue(f, n, "error", "bad-config", msg))

    for n in sorted(owned):
        raw = text_lines[n - 1]
        block = owned[n]
        if _BLOCK_HEAD_RE.match(raw):
            current = None
            continue
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if block == "record_kinds":
            km = _KIND_RE.match(raw)
            if km:
                name = km.group(1)
                if name in kinds:
                    bad(n, f"record kind `{name}` declared twice (also at line "
                           f"{kind_line[name]})")
                    current = None
                    continue
                kinds[name] = {}
                kind_line[name] = n
                current = name
                continue
            lm = _KIND_LIST_RE.match(raw)
            if lm and current is not None:
                key = lm.group(1)
                if key in kinds[current]:
                    bad(n, f"record kind `{current}` has two `{key}:` lists")
                    continue
                vals = _flow_list(lm.group(2))
                kinds[current][key] = vals
                if key == "edges":
                    for v in vals:
                        if v not in known:
                            bad(n, f"record kind `{current}` allows edge verb `{v}`, which is "
                                   "neither a recommended verb nor in `extra_verbs`")
                continue
            bad(n, f"`record_kinds:` line is not `  <node_type>:` or `    attrs|edges: [...]` "
                   f"(a flow list): {raw.strip()!r}")
            continue
        fm_ = _FACET_RE.match(raw)
        if not fm_:
            bad(n, f"`edge_facets:` line is not `  <verb>: [keys]` (a flow list): "
                   f"{raw.strip()!r}")
            continue
        verb = fm_.group(1)
        if verb in facets:
            bad(n, f"edge facet verb `{verb}` declared twice")
            continue
        if verb not in known:
            bad(n, f"edge facet verb `{verb}` is neither a recommended verb nor in "
                   "`extra_verbs`")
        facets[verb] = _flow_list(fm_.group(2))
    for name, spec in kinds.items():
        for key in ("attrs", "edges"):
            if key not in spec:
                bad(kind_line[name], f"record kind `{name}` has no `{key}: [...]` list")
                spec[key] = []


def project_name(path: Path) -> str | None:
    """The id namespace for docs under `path`. `.gmd/config.yml` `project:` wins;
    otherwise the repo directory name. SPEC §2: a doc id is unique *within a
    project*, so the project is what makes an id globally addressable."""
    resolved = (path if path.is_dir() else path.parent).resolve()
    # `~/.claude/` is not a repo but is a real shared namespace: the global
    # agents, commands and memory dirs all live there, and their ids collide
    # with every project copy unless they get a namespace of their own.
    claude_home = (Path.home() / ".claude").resolve()
    if resolved == claude_home or claude_home in resolved.parents:
        return "claude"
    # Resolve first: `_repo_root(Path("SPEC.md"))` walks from `Path(".")`, whose
    # `.name` is the empty string — that silently yielded no project at all for
    # every relative target.
    root = _repo_root(resolved)
    if root is None:
        return None
    configured = load_config(root).get("project")
    return configured or root.resolve().name or None


def id_shape_issue(path: Path, line: int, kind: str, ident: str) -> Issue | None:
    """SPEC §3: ids MAY contain `/` for hierarchy but MUST NOT start or end with
    `/`, and MUST NOT contain `//`. These were unenforced."""
    if ident.startswith("/") or ident.endswith("/"):
        return Issue(path, line, "error", kind,
                     f"id `{ident}` must not start or end with `/` (SPEC \u00a73)")
    if "//" in ident:
        return Issue(path, line, "error", kind,
                     f"id `{ident}` must not contain consecutive `//` (SPEC \u00a73)")
    return None


def _claude_memory_dir(repo_root: Path) -> Path | None:
    """The Claude memory dir for a repo, per the ~/.claude convention.

    Claude Code slugifies the project abspath by replacing every
    non-alphanumeric character with `-` (so `claude_tools` becomes
    `claude-tools`), not just the slashes. Try that form first; keep the
    old slash-only form as a fallback for dirs created by other tooling."""
    import re as _re
    base = Path.home() / ".claude" / "projects"
    for slug in (_re.sub(r"[^A-Za-z0-9]", "-", str(repo_root)),
                 str(repo_root).replace("/", "-")):
        cand = base / slug / "memory"
        if cand.is_dir():
            return cand
    return None


def _discover_corpus(target_files: list[Path]) -> list[str]:
    """--reconcile: auto-discover the resolution scope for each target.

    Walk up from each target to its repo root (nearest ancestor with a
    `.git`) and add that whole tree; also add the project's Claude memory
    dir (GMD memories are part of the cross-doc corpus) when it exists.
    Returns a deduped list of scope directories to feed the resolver, so
    a single-file lint resolves its cross-doc links against the full repo
    + memory corpus instead of warning on every unscanned target.
    """
    scopes: list[str] = []
    seen: set[Path] = set()
    for f in target_files:
        root = _repo_root(f.resolve())
        if root is None or root in seen:
            continue
        seen.add(root)
        scopes.append(str(root))
        mem = _claude_memory_dir(root)
        if mem is not None and mem.is_dir():
            scopes.append(str(mem))
    return scopes


def collect_files(targets: list[str], ignore: list[str] | None = None) -> list[Path]:
    ignore = ignore or []
    out: list[Path] = []
    for t in targets:
        p = Path(t)
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            for ext in ("*.gmd", "*.md"):
                # `is_file()` filter: `gmd init` creates a `.gmd/` DIRECTORY,
                # which `rglob("*.gmd")` matches as an entry — it then surfaced
                # as a bogus `parse-fail` (IsADirectoryError) on every recursive
                # lint of a scaffolded project.
                out.extend(sorted(
                    f for f in p.rglob(ext)
                    if f.is_file() and not _is_ignored(f, ignore)
                ))
        else:
            print(f"gmd lint: not found: {t}", file=sys.stderr)
    return out


def _is_ignored(f: Path, patterns: list[str]) -> bool:
    """Match `.gmd/config.yml` `ignore:` globs against the path and its parents."""
    s = f.as_posix()
    for pat in patterns:
        pat = pat.strip()
        if not pat:
            continue
        if f.match(pat) or fnmatch.fnmatch(s, pat) or fnmatch.fnmatch(s, f"*/{pat}"):
            return True
        bare = pat.rstrip("/*").lstrip("*/")
        if bare and f"/{bare}/" in f"/{s}/":
            return True
    return False


_CONFIG_CACHE: dict[Path, dict] = {}


def config_for(path: Path) -> "tuple[Path | None, dict]":
    """(repo root, its `.gmd/config.yml`) for a doc, cached per root."""
    root = _repo_root(path.resolve())
    if root is None:
        return None, load_config(Path("/nonexistent-gmd-root"))
    if root not in _CONFIG_CACHE:
        _CONFIG_CACHE[root] = load_config(root)
    return root, _CONFIG_CACHE[root]


def schema_issues(doc: Doc, cfg: dict) -> list[Issue]:
    """`schema-attr` / `schema-edge` (D2b `#d2-edges-schema`): a 0.2 doc whose
    `metadata.node_type` is a declared record kind may carry only the kind's node-attribute keys
    and edge verbs. A 0.1 doc, a doc with no node type and an undeclared kind are not checked;
    a mention is not an edge."""
    kinds = cfg.get("record_kinds") or {}
    if doc.read_as != "0.2" or not doc.node_type or doc.node_type not in kinds:
        return []
    spec = kinds[doc.node_type]
    allowed_attrs = set(spec.get("attrs") or [])
    allowed_edges = set(spec.get("edges") or [])
    out: list[Issue] = []
    block_line: dict[tuple[str, str], int] = {}
    for _h, (anchor, found, _ro) in doc.blocks.items():
        for ln, k, _v in found:
            if anchor is not None:
                block_line.setdefault((anchor, k), ln)
    for anchor, attrs in doc.attrs.items():
        for k in attrs:
            if k not in allowed_attrs:
                ln = block_line.get((anchor, k), doc.node_ids.get(anchor, 1))
                out.append(Issue(doc.path, ln, "error", "schema-attr",
                                 f"node attribute `{k}` on `{{#{anchor}}}` is not allowed by "
                                 f"record kind `{doc.node_type}` (.gmd/config.yml record_kinds); "
                                 "a field that names another node is an edge (`rel:`)"))
    for ln, verb, _t in doc.rels:
        if verb not in allowed_edges:
            out.append(Issue(doc.path, ln, "error", "schema-edge",
                             f"edge verb `{verb}` is not allowed by record kind "
                             f"`{doc.node_type}` (.gmd/config.yml record_kinds)"))
    return out


def _git_batch_check(root: Path, shas: list[str]
                     ) -> "tuple[dict[str, str] | None, str | None]":
    """One `git cat-file --batch-check` per repository, bounded at 5 s: sha -> `ok` (a commit),
    `missing` or `ambiguous`; or (None, why it could not run). The `^{commit}` peel makes a
    blob's or a tree's sha `missing`."""
    import subprocess
    inp = "".join(f"{s}^{{commit}}\n" for s in shas)
    cmd = ["git", "--git-dir", str(root / ".git"), "cat-file", "--batch-check"]
    try:
        p = subprocess.run(cmd, input=inp, capture_output=True, text=True,
                           timeout=COMMIT_CHECK_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"`git cat-file --batch-check` timed out after {COMMIT_CHECK_TIMEOUT:g} s"
    except OSError as e:
        return None, f"git cannot run ({type(e).__name__}: {e})"
    if p.returncode != 0:
        why = (p.stderr.strip().splitlines() or [f"exit {p.returncode}"])[0]
        return None, f"`git cat-file --batch-check` failed: {why}"
    got = p.stdout.splitlines()
    if len(got) != len(shas):
        return None, (f"`git cat-file --batch-check` answered {len(got)} lines for "
                      f"{len(shas)} refs")
    answers: dict[str, str] = {}
    for s, ln in zip(shas, got):
        parts = ln.split()
        if ln.endswith(" missing"):
            answers[s] = "missing"
        elif ln.endswith(" ambiguous"):
            answers[s] = "ambiguous"
        elif len(parts) >= 2 and parts[1] == "commit":
            answers[s] = "ok"
        else:
            answers[s] = ln.strip() or "no answer"
    return answers, None


def commit_issues(docs: list[Doc]) -> list[Issue]:
    """`dangling-commit` / `commit-unchecked` (D2b `#d2-edges-commit`): every well-formed
    `[[commit:<sha>]]` of a 0.2 doc resolves in the doc's repository, existence only. One
    batch-check per repository per run; outside a checkout, or when git cannot answer, each
    ref is the warning `commit-unchecked`, never resolved."""
    by_root: dict[Path, list[tuple[Doc, int, str]]] = {}
    out: list[Issue] = []
    for d in docs:
        for ln, ref in d.commit_refs:
            sha = ref[len(COMMIT_PREFIX):]
            if not COMMIT_SHA_RE.match(sha):
                continue  # bad-commit-ref, reported by parse_doc
            root = _repo_root(d.path.resolve())
            if root is None:
                out.append(Issue(d.path, ln, "warn", "commit-unchecked",
                                 f"[[{ref}]] is not checked: the doc is outside any git "
                                 "checkout"))
                continue
            by_root.setdefault(root, []).append((d, ln, sha))
    for root, refs in by_root.items():
        shas = sorted({s for _d, _l, s in refs})
        answers, why = _git_batch_check(root, shas)
        for d, ln, sha in refs:
            if answers is None:
                out.append(Issue(d.path, ln, "warn", "commit-unchecked",
                                 f"[[commit:{sha}]] is not checked in {root}: {why}"))
            elif answers.get(sha) != "ok":
                out.append(Issue(d.path, ln, "error", "dangling-commit",
                                 f"[[commit:{sha}]]: git answers `{answers.get(sha)}` in "
                                 f"{root}"))
    return out


def gmd02_issues(target_docs: list[Doc]) -> list[Issue]:
    """The GMD 0.2 checks that read beyond one file: config faults (once per config), record
    schemas, commit refs and views."""
    out: list[Issue] = []
    seen_roots: set = set()
    for d in target_docs:
        root, cfg = config_for(d.path)
        if root is not None and root not in seen_roots:
            seen_roots.add(root)
            out.extend(cfg.get("config_issues") or [])
        out.extend(schema_issues(d, cfg))
    out.extend(commit_issues([d for d in target_docs if d.read_as == "0.2"]))
    for d in target_docs:
        out.extend(view_issues(d))
    return out


# ---- views (SPEC §10a, task 35.0 D5) -------------------------------------------------------------
# One renderer: lint compares every view's region with it (`stale-view`), `section.py`'s
# `view render` and `view show` write and print its bytes, and `view_records` / `view_sources`
# are the record API scripts load by path. No command named in a doc ever runs (Q5 = a).

VIEW_PARAMS = ("from", "cols", "head", "where", "sort")
VIEW_PSEUDO = ("@ref", "@anchor", "@title")
_VIEW_KEY_RE = re.compile(r"^[A-Za-z_][\w-]*$")
_VIEW_REL_COL_RE = re.compile(r"^rel:([a-z][a-z0-9-]*)(?:\.([A-Za-z_][\w-]*))?$")
_NAT_RE = re.compile(r"(\d+)")


class ViewError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code = code
        self.msg = msg


def parse_view_params(raw: str) -> dict:
    """A marker's PARAMS (SPEC §3's attribute-list grammar), validated: `view-bad-param` for an
    unknown or repeated parameter, a text that does not parse, a missing `from` or `cols`,
    `head` and `cols` of different lengths, a pseudo-key in `where`, or an edge column in
    `sort`."""
    pairs, whole = parse_attr_list(raw)
    if not whole:
        raise ViewError("view-bad-param", f"the parameters `{raw}` do not parse as k=v pairs")
    params: dict = {}
    for k, v in pairs:
        if k not in VIEW_PARAMS:
            raise ViewError("view-bad-param", f"unknown view parameter `{k}` (known: "
                            f"{', '.join(VIEW_PARAMS)})")
        if k in params:
            raise ViewError("view-bad-param", f"view parameter `{k}` given twice")
        params[k] = v
    for k in ("from", "cols"):
        if not params.get(k):
            raise ViewError("view-bad-param", f"a view needs `{k}=`")
    cols = [c.strip() for c in params["cols"].split(",")]
    for c in cols:
        if c in VIEW_PSEUDO or _VIEW_REL_COL_RE.match(c) or _VIEW_KEY_RE.match(c):
            continue
        raise ViewError("view-bad-param", f"column `{c}` is not an attribute key, a pseudo-key "
                        f"({', '.join(VIEW_PSEUDO)}) or `rel:<verb>[.<key>]`")
    if "head" in params:
        heads = [h.strip() for h in params["head"].split(",")]
        if len(heads) != len(cols):
            raise ViewError("view-bad-param", f"`head` has {len(heads)} labels and `cols` "
                            f"{len(cols)} columns")
    _where_conds(params.get("where"))  # validated here, so a bad view never renders
    _sort_keys(params.get("sort"))
    return params


def _where_conds(raw: "str | None") -> list[tuple]:
    out: list[tuple] = []
    if not raw:
        return out
    for c in raw.split(";"):
        c = c.strip()
        if not c:
            raise ViewError("view-bad-param", f"an empty condition in `where={raw}`")
        neg = c.startswith("!")
        body = c[1:] if neg else c
        if body.startswith("rel:"):
            rest = body[4:]
            verb, eq, target = rest.partition("=")
            if not re.match(r"^[a-z][a-z0-9-]*$", verb) or (neg and eq) or (eq and not target):
                raise ViewError("view-bad-param", f"edge condition `{c}` is not `rel:<verb>`, "
                                "`!rel:<verb>` or `rel:<verb>=<target>`")
            out.append(("norel", verb) if neg else (("relto", verb, target) if eq
                                                     else ("rel", verb)))
            continue
        if neg:
            key, kind, val = body, "absent", None
        elif "!=" in body:
            key, _, val = body.partition("!=")
            kind = "ne"
        elif "=" in body:
            key, _, val = body.partition("=")
            kind = "eq"
        else:
            key, kind, val = body, "present", None
        if key.startswith("@"):
            raise ViewError("view-bad-param", f"`where` takes attribute keys, not the pseudo-key "
                            f"`{key}`")
        if not _VIEW_KEY_RE.match(key):
            raise ViewError("view-bad-param", f"`where` condition `{c}` names no attribute key")
        out.append((kind, key, val))
    return out


def _sort_keys(raw: "str | None") -> list[tuple[str, bool]]:
    out = []
    if not raw:
        return out
    for k in raw.split(","):
        k = k.strip()
        desc = k.startswith("-")
        key = k[1:] if desc else k
        if key.startswith("rel:"):
            raise ViewError("view-bad-param", f"`sort={raw}`: an edge column is not a sort key (a "
                            "record may own several edges of a verb)")
        if key not in ("@anchor", "@title") and not _VIEW_KEY_RE.match(key):
            raise ViewError("view-bad-param", f"`sort` key `{k}` is not an attribute key, "
                            "`@anchor` or `@title`")
        out.append((key, desc))
    return out


def _natural(v: str) -> list:
    """Natural order: digit runs key as (0, int), other runs as (1, casefold), so an int is
    never compared with a str and `7a` sorts before `a7`."""
    return [(0, int(p)) if p.isdigit() else (1, p.casefold())
            for p in _NAT_RE.split(v) if p != ""]


_DOC_CACHE: dict = {}


def _parsed(path: Path) -> "Doc | None":
    key = path.resolve()
    if key not in _DOC_CACHE:
        try:
            d, _issues = parse_doc(key)
        except Exception:  # noqa: BLE001 -- an unreadable source is reported by its own lint
            d = None
        _DOC_CACHE[key] = d
    d = _DOC_CACHE[key]
    return d if d is not None and d.gmd_version is not None else None


def doc_records(path: Path) -> list[dict]:
    """The records of a source doc: anchored headings with node attributes, in document order;
    each a dict of its attributes plus `@anchor`, `@title`, `@ref`, `@path`, `@line` and
    `@edges` (`[{verb, target, attrs, line}]`, the `rel:` lines it owns, in document order)."""
    d = _parsed(path)
    if d is None:
        return []
    out = []
    for line, _lv, anchor, title in d.headings:
        if not anchor or d.node_ids.get(anchor) != line or not d.attrs.get(anchor):
            continue
        rec: dict = dict(d.attrs[anchor])
        rec["@anchor"] = anchor
        rec["@title"] = title
        rec["@ref"] = f"[[{d.doc_id}#{anchor}]]"
        rec["@path"] = str(path)
        rec["@line"] = line
        rec["@edges"] = [{"verb": v, "target": t, "attrs": dict(d.rel_attrs.get(ln) or {}),
                          "line": ln} for ln, owner, v, t in d.edges if owner == anchor]
        out.append(rec)
    return out


def view_from(doc_path: Path, raw: str) -> list[tuple[str, list[Path]]]:
    """`from=` resolved: [(the path as written, its files)], in source order. A path ending in
    `/` is every `*.md` directly in that directory, in name order. Every file must resolve, after
    symlinks, inside the doc's repo root (the nearest ancestor with `.git`, else the doc's own
    directory)."""
    base = doc_path.resolve().parent
    repo = _repo_root(doc_path.resolve())
    repo = (repo or base).resolve()
    out = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            raise ViewError("view-bad-param", f"an empty path in `from={raw}`")
        p = base / item
        if item.endswith("/"):
            if not p.is_dir():
                raise ViewError("view-source-missing", f"`from` directory `{item}` does not "
                                "exist")
            files = sorted((x for x in p.iterdir() if x.suffix == ".md" and x.is_file()),
                           key=lambda x: x.name)
        else:
            if not p.exists():
                raise ViewError("view-source-missing", f"`from` path `{item}` does not exist")
            if p.is_dir():
                raise ViewError("view-source-missing", f"`from` path `{item}` is a directory: "
                                "end it with `/`")
            files = [p]
        for f in [p] + files:
            rf = f.resolve()
            if rf != repo and repo not in rf.parents:
                raise ViewError("view-source-outside", f"`from` path `{item}` resolves to {rf}, "
                                f"outside the repo root {repo}")
        out.append((item, files))
    return out


def _edge_cell(rec: dict, verb: str, key: "str | None") -> str:
    parts = []
    for e in rec.get("@edges") or []:
        if e["verb"] != verb:
            continue
        if key is None:
            a = e["attrs"]
            parts.append(e["target"] + (" (" + ", ".join(f"{k}={v}" for k, v in a.items()) + ")"
                                        if a else ""))
        elif key in e["attrs"]:
            parts.append(e["attrs"][key])
    return ", ".join(parts)


def _target_inner(t: str) -> str:
    t = t.strip()
    return t[2:-2] if t.startswith("[[") and t.endswith("]]") else t


def _holds(rec: dict, cond: tuple) -> bool:
    kind = cond[0]
    edges = rec.get("@edges") or []
    if kind == "rel":
        return any(e["verb"] == cond[1] for e in edges)
    if kind == "norel":
        return not any(e["verb"] == cond[1] for e in edges)
    if kind == "relto":
        return any(e["verb"] == cond[1] and _target_inner(e["target"]) == cond[2] for e in edges)
    key = cond[1]
    if kind == "present":
        return key in rec
    if kind == "absent":
        return key not in rec
    if kind == "eq":
        return rec.get(key) == cond[2]
    return rec.get(key) != cond[2]  # ne: a missing value is not equal


def _sorted(recs: list[dict], keys: list[tuple[str, bool]]) -> list[dict]:
    """Stable passes from the last key to the first: present values by natural order (reversed
    for a `-` key), missing values last under either direction, ties in source order."""
    out = list(recs)
    for key, desc in reversed(keys):
        have = [r for r in out if key in r]
        miss = [r for r in out if key not in r]
        have.sort(key=lambda r: _natural(str(r[key])), reverse=desc)
        out = have + miss
    return out


def view_rows(doc_path: Path, params: dict) -> "tuple[list[dict], list[tuple[str, list[Path]]]]":
    """A view's records after `where` and `sort`, and its resolved sources. `view-empty-source`
    when a `from` path yields no record before `where` (an empty result after it is legal)."""
    srcs = view_from(doc_path, params["from"])
    recs: list[dict] = []
    for item, files in srcs:
        got = [r for f in files for r in doc_records(f)]
        if not got:
            raise ViewError("view-empty-source", f"`from` path `{item}` yields no record (no "
                            "anchored heading with attributes)")
        recs.extend(got)
    conds = _where_conds(params.get("where"))
    recs = [r for r in recs if all(_holds(r, c) for c in conds)]
    return _sorted(recs, _sort_keys(params.get("sort"))), srcs


def render_view(doc_path: Path, params: dict) -> list[str]:
    """The region's lines between the markers: a blank line, the header row, the separator, one
    row per record, a blank line. `|` in a cell is `\\|`; a missing value is an empty cell."""
    recs, _srcs = view_rows(doc_path, params)
    cols = [c.strip() for c in params["cols"].split(",")]
    heads = ([h.strip() for h in params["head"].split(",")] if "head" in params else cols)

    def cell(rec: dict, col: str) -> str:
        m = _VIEW_REL_COL_RE.match(col)
        if m and col.startswith("rel:"):
            v = _edge_cell(rec, m.group(1), m.group(2))
        else:
            v = rec.get(col, "")
        return str(v).replace("|", "\\|")

    out = ["", "| " + " | ".join(heads) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in recs:
        out.append("| " + " | ".join(cell(r, c) for c in cols) + " |")
    out.append("")
    return out


def view_region(doc: Doc, view: dict) -> list[str]:
    return doc.lines[view["line"]:(view["end"] or view["line"]) - 1]


def view_status(doc: Doc) -> list[dict]:
    """Each view of a 0.2 doc, in document order: {view, anchor, params, lines (its render) or
    None, code and msg when it cannot be rendered}."""
    out = []
    owners: dict = {}
    for v in doc.views:
        st = {"view": v, "anchor": v.get("owner"), "params": None, "lines": None, "code": None,
              "msg": None}
        out.append(st)
        if v["end"] is None:
            st["code"], st["msg"] = "view-unclosed", "a view marker with no `<!-- gmd:view-end -->`"
            continue
        if v["owner_line"] is None or v["owner"] is None:
            where = ("comes before the first heading" if v["owner_line"] is None
                     else "sits under a heading with no anchor")
            st["code"], st["msg"] = "view-no-anchor", f"a view that {where} has no address"
            continue
        if v["owner_line"] in owners:
            st["code"], st["msg"] = ("view-duplicate", f"a second view in #{v['owner']} (the "
                                     f"first at line {owners[v['owner_line']]}); a section holds "
                                     "one view")
            continue
        owners[v["owner_line"]] = v["line"]
        try:
            st["params"] = parse_view_params(v["params"])
            st["lines"] = render_view(doc.path, st["params"])
        except ViewError as e:
            st["code"], st["msg"] = e.code, e.msg
    return out


def view_issues(doc: Doc) -> list[Issue]:
    """Lint's view checks (D5): every code is an error, so it fails without `--strict`."""
    if doc.read_as != "0.2" or not doc.views:
        return []
    out: list[Issue] = []
    for st in view_status(doc):
        v = st["view"]
        if st["code"]:
            out.append(Issue(doc.path, v["line"], "error", st["code"], st["msg"]))
            continue
        region = view_region(doc, v)
        if region != st["lines"]:
            n = len(region)
            i = next((k for k in range(min(n, len(st["lines"])))
                      if region[k] != st["lines"][k]), min(n, len(st["lines"])))
            out.append(Issue(doc.path, v["line"], "error", "stale-view",
                             f"view #{v['owner']} differs from its render at line "
                             f"{v['line'] + 1 + i}; run: gmd view render {doc.path}"))
    return out


def view_records(path) -> list[dict]:
    """Public record API (35.0 `#amend-api`, the lead's A2): per view of the doc, in document
    order, `{"params": {...}, "records": [...]}` with the records after `where` and `sort`, in
    their rendered row order; each record is its attributes plus `@anchor`, `@title`, `@ref`,
    `@path`, `@line` and `@edges`. A view that cannot be rendered has no records and an
    `error` (`<code>: <message>`)."""
    d = _parsed(Path(path))
    if d is None:
        return []
    out = []
    for v in d.views:
        try:
            if d.read_as != "0.2":
                raise ViewError("needs-0.2", "a view marker needs `gmd: \"0.2\"`")
            params = parse_view_params(v["params"])
            recs, _srcs = view_rows(d.path, params)
            out.append({"params": params, "records": recs})
        except ViewError as e:
            pairs, _w = parse_attr_list(v["params"])
            out.append({"params": dict(pairs), "records": [], "error": f"{e.code}: {e.msg}"})
    return out


def view_sources(path) -> list[Path]:
    """Public record API: the files every view of the doc reads, after `from` resolution, in
    source order, each once."""
    d = _parsed(Path(path))
    out: list[Path] = []
    if d is None:
        return out
    for v in d.views:
        try:
            params = parse_view_params(v["params"])
            for _item, files in view_from(d.path, params["from"]):
                for f in files:
                    if f not in out:
                        out.append(f)
        except ViewError:
            continue
    return out


# ---- branch-aware resolution (task 35.0 D7, L556) -----------------------------------------------
# `--against REF` adds, for cross-doc resolution only, the GMD docs of the tree that merging REF
# into HEAD would give (`git merge-tree --write-tree REF HEAD`), so a link to a doc the target
# gained after the branch's base resolves (bug-249's shape), while a link to a doc either side
# deleted, or to an anchor the target removed, still fails: the merge result, not the union.

MIN_GIT = (2, 38)


class AgainstError(Exception):
    """Exit 2: `--against` cannot be used, with the cause."""


def _git_out(cwd: Path, *args: str, check: bool = True, timeout: float = 60):
    import subprocess
    env = {k: v for k, v in __import__("os").environ.items()
           if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    try:
        p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, env=env,
                           timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise AgainstError(f"git {' '.join(args)} could not run: {e}")
    if check and p.returncode != 0:
        raise AgainstError(f"git {' '.join(args)} failed: "
                           f"{p.stderr.decode(errors='replace').strip()}")
    return p


def against_plan(ref: str, cwd: Path, targets: list[str], scopes: list[str]) -> dict:
    """What `--against REF` changes in the resolution table: {"ref", "sha", "top", "added",
    "modified", "deleted" (repo-relative paths), "blobs" {path: bytes}, "conflict": [paths] or
    None}. Raises AgainstError (exit 2) when REF does not resolve, the cwd is not in a git
    checkout, git is older than 2.38, or merge-tree fails for a reason other than a conflict."""
    top_p = _git_out(cwd, "rev-parse", "--show-toplevel", check=False)
    if top_p.returncode != 0:
        raise AgainstError(f"--against needs a git checkout: {cwd} is not in one")
    top = Path(top_p.stdout.decode().strip()).resolve()
    ver = _git_out(cwd, "--version").stdout.decode()
    m = re.search(r"(\d+)\.(\d+)", ver)
    if not m or (int(m.group(1)), int(m.group(2))) < MIN_GIT:
        raise AgainstError(f"--against needs git >= 2.38 (`merge-tree --write-tree`); "
                           f"found {ver.strip()}")
    rp = _git_out(cwd, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False)
    if rp.returncode != 0:
        raise AgainstError(f"--against {ref}: the ref does not resolve to a commit")
    sha = rp.stdout.decode().strip()
    mt = _git_out(cwd, "merge-tree", "--write-tree", "--name-only", ref, "HEAD", check=False)
    out = mt.stdout.decode(errors="replace").split("\n")
    if mt.returncode == 1:
        conflicted = []
        for ln in out[1:]:
            if not ln.strip():
                break
            if ln not in conflicted:
                conflicted.append(ln)
        return {"ref": ref, "sha": sha, "top": top, "conflict": conflicted}
    if mt.returncode != 0:
        raise AgainstError(f"git merge-tree --write-tree {ref} HEAD failed: "
                           f"{mt.stderr.decode(errors='replace').strip()}")
    tree = out[0].strip()
    roots = []
    for t in list(targets) + list(scopes):
        try:
            roots.append(Path(t).resolve().relative_to(top).as_posix())
        except ValueError:
            continue
    diff = _git_out(cwd, "diff", "--name-status", "-z", "--no-renames", "HEAD", tree).stdout
    parts = diff.decode(errors="replace").split("\0")
    plan = {"ref": ref, "sha": sha, "top": top, "conflict": None, "added": [],
            "modified": [], "deleted": [], "blobs": {}}
    i = 0
    while i + 1 < len(parts):
        status, path = parts[i], parts[i + 1]
        i += 2
        if not path.endswith((".md", ".gmd")):
            continue
        if not any(r in ("", ".") or path == r or path.startswith(r.rstrip("/") + "/")
                   for r in roots):
            continue
        if status.startswith("D"):
            plan["deleted"].append(path)
            continue
        plan["added" if status.startswith("A") else "modified"].append(path)
        plan["blobs"][path] = _git_out(cwd, "show", f"{tree}:{path}").stdout
    return plan


def against_docs(plan: dict, tmp: Path) -> "tuple[dict[Path, Doc], set[Path]]":
    """The merge-result docs to resolve against: (working-tree path -> its doc parsed from the
    merge tree's blob, the working-tree paths that leave the table)."""
    replaced: dict[Path, Doc] = {}
    for rel, data in plan["blobs"].items():
        f = tmp / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        try:
            d, _issues = parse_doc(f)
        except Exception:  # noqa: BLE001 -- an unparseable blob resolves nothing
            continue
        if d.gmd_version is not None and not d.type_refused:
            replaced[(plan["top"] / rel).resolve()] = d
    gone = {(plan["top"] / rel).resolve() for rel in plan["deleted"]}
    return replaced, gone


def _resolution_table(docs: dict[str, Doc]) -> "tuple[dict, set, set]":
    by_id_or_stem: dict[str, Doc] = {}
    for key, d in docs.items():
        by_id_or_stem.setdefault(key, d)
    literal_ids = set(docs.keys())
    stem_counts: dict[str, int] = {}
    for d in docs.values():
        stem_counts[d.path.stem] = stem_counts.get(d.path.stem, 0) + 1
    ambiguous_stems = {s for s, n in stem_counts.items() if n > 1} - literal_ids
    for d in docs.values():
        by_id_or_stem.setdefault(d.path.stem, d)
    return by_id_or_stem, literal_ids, ambiguous_stems


def _parse_args(argv: list[str]) -> tuple[list[str], list[str], int | None, bool, bool]:
    """Split argv into (targets, scope_paths, force_phase, reconcile, strict).

    `--scope <path>` (repeatable): files scanned for doc-id resolution
    only — refs from `targets` can resolve to anchors / doc-ids in
    these paths, but no issues from scope files are reported.

    Use case: a memory file references `[[task-spec-XYZ]]` that lives
    in a sibling project tree. Without scope, the ref dangles because
    the lint scan never crossed the tree boundary. With
    `--scope ~/proj/docs/`, the ref resolves and only memory-side
    issues surface in the output.

    `--phase1` / `--phase2` override phase auto-detection (returned as
    `force_phase`; None = auto = phase 2 iff a target is a directory).

    `--strict`: any warning also exits 1 (see the module docstring).
    """
    targets: list[str] = []
    scopes: list[str] = []
    force_phase: int | None = None
    reconcile = False
    strict = False
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--scope":
            if i + 1 >= len(argv):
                print(
                    "gmd lint: --scope requires a path argument",
                    file=sys.stderr,
                )
                sys.exit(2)
            scopes.append(argv[i + 1])
            i += 2
            continue
        if a.startswith("--scope="):
            scopes.append(a.split("=", 1)[1])
            i += 1
            continue
        if a in ("--phase1", "--phase-1"):
            force_phase = 1
            i += 1
            continue
        if a in ("--phase2", "--phase-2"):
            force_phase = 2
            i += 1
            continue
        if a in ("--reconcile", "--reconcile-corpus"):
            reconcile = True
            i += 1
            continue
        if a == "--strict":
            strict = True
            i += 1
            continue
        targets.append(a)
        i += 1
    return targets, scopes, force_phase, reconcile, strict


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    # --against REF (task 35.0 D7), taken out before the other flags
    against_ref = None
    rest = [argv[0]]
    i = 1
    while i < len(argv):
        if argv[i] == "--against":
            if i + 1 >= len(argv):
                print("gmd lint: --against requires a REF argument", file=sys.stderr)
                return 2
            against_ref = argv[i + 1]
            i += 2
            continue
        if argv[i].startswith("--against="):
            against_ref = argv[i].split("=", 1)[1]
            i += 1
            continue
        rest.append(argv[i])
        i += 1
    argv = rest
    targets, scope_paths, force_phase, reconcile, strict = _parse_args(argv)
    plan = None
    if against_ref is not None:
        try:
            plan = against_plan(against_ref, Path.cwd(), targets, scope_paths)
        except AgainstError as e:
            print(f"gmd lint: {e}", file=sys.stderr)
            return 2
    if not targets:
        print(
            "gmd lint: at least one target file or directory required",
            file=sys.stderr,
        )
        return 2
    target_files = collect_files(targets)
    if not target_files:
        print("gmd lint: no files matched", file=sys.stderr)
        return 2
    # Project-local config: extra_verbs widens the recommended vocabulary so a
    # project's own verbs stop warning. Read from the first target's repo root.
    _root = _repo_root(target_files[0])
    if _root is not None:
        _cfg = load_config(_root)
        EXTRA_VERBS.update(_cfg.get("extra_verbs") or [])
        _ignore = _cfg.get("ignore") or []
        if _ignore:
            target_files = collect_files(targets, _ignore)
    # --reconcile: auto-discover the repo + memory corpus as resolution
    # scope so a single-file lint checks its cross-doc links for real.
    if reconcile:
        scope_paths = list(scope_paths) + _discover_corpus(target_files)
    scope_files = collect_files(scope_paths) if scope_paths else []
    # Scope files supplement the resolution set but never produce
    # issues themselves. Deduplicate against target files so a path
    # that appears in both surfaces as a target (issues reported).
    target_set = {f.resolve() for f in target_files}
    scope_files = [
        f for f in scope_files if f.resolve() not in target_set
    ]
    target_paths = {f.resolve() for f in target_files}

    docs: dict[str, Doc] = {}
    all_issues: list[Issue] = []

    def _ingest(f: Path, *, report_issues: bool) -> None:
        try:
            doc, issues = parse_doc(f)
        except Exception as e:
            if report_issues:
                all_issues.append(Issue(
                    f, 0, "error", "parse-fail",
                    f"{type(e).__name__}: {e}",
                ))
            return
        if report_issues:
            all_issues.extend(issues)
            if doc.gmd_version is not None:
                target_docs.append(doc)
        if doc.gmd_version is None or doc.type_refused:
            return
        key = doc.doc_id or f.stem
        if key in docs:
            if report_issues:
                all_issues.append(Issue(
                    f, 1, "error", "duplicate-doc-id",
                    f"doc id `{key}` also used by {docs[key].path}",
                ))
            return
        docs[key] = doc

    target_docs: list[Doc] = []
    for f in target_files:
        _ingest(f, report_issues=True)
    for f in scope_files:
        _ingest(f, report_issues=False)

    # GMD 0.2 (task 35.0): config faults, record schemas and commit refs of the targets.
    all_issues.extend(gmd02_issues(target_docs))

    # Every file is ALSO addressable by its filename stem, regardless
    # of `id` / `name`. Lets cross-refs use the stable filename even
    # when the file's frontmatter slug drifts (legacy `name:` rename,
    # `id:` typo, etc.). Literal id still wins; stem is a fallback.
    # A stem shared by several docs is an ambiguous address: `setdefault`
    # silently binds it to whichever was ingested first, so those are recorded
    # and a ref relying on one gets a warning instead of an arbitrary target.
    by_id_or_stem, literal_ids, ambiguous_stems = _resolution_table(docs)

    # Two-phase selection. Phase 2 (cross-doc errors) is on when a
    # directory/corpus is in scope (the scan can see referenced docs),
    # off for file-only targets so linting one new file never throws on
    # links to docs outside the scan. --phase1/--phase2 override.
    if force_phase == 1:
        cross_doc = False
    elif force_phase == 2:
        cross_doc = True
    elif reconcile:
        # --reconcile implies phase 2 (the corpus is now loaded), unless the
        # caller explicitly forced --phase1 above.
        cross_doc = True
    else:
        cross_doc = any(Path(t).is_dir() for t in targets)
    cross_doc_severity = "error" if cross_doc else "warn"

    # `resolve_refs` walks every doc in `docs` (which now includes
    # scope docs) and emits issues for any unresolved ref. Filter the
    # results to keep only issues whose source path is a target file —
    # scope files contribute resolution-only, not issue-reporting.
    ref_issues = resolve_refs(
        docs, by_id_or_stem, cross_doc_severity,
        literal_ids=literal_ids, ambiguous_stems=ambiguous_stems,
    )
    against_line = None
    if plan is not None and plan["conflict"] is not None:
        c = plan["conflict"]
        print(f"gmd lint: --against {plan['ref']}: merging it into HEAD conflicts in {len(c)} "
              f"path(s) ({', '.join(c[:3])}{', ...' if len(c) > 3 else ''}); resolving "
              "against the working tree", file=sys.stderr)
        against_line = f"against {plan['ref']}: off (conflict)"
    elif plan is not None:
        # Resolution only: each target's own refs are still the working tree's; the table they
        # resolve against is the merge result's (added and modified docs from the merge tree,
        # deleted ones gone, every other path the working tree's).
        import tempfile
        with tempfile.TemporaryDirectory(prefix="gmd-against-") as td:
            replaced, gone = against_docs(plan, Path(td))
            table = {k: d for k, d in docs.items()
                     if d.path.resolve() not in gone and d.path.resolve() not in replaced}
            for d in replaced.values():
                key = d.doc_id or d.path.stem
                table[key] = d
            t_by, t_lit, t_amb = _resolution_table(table)
            merged = resolve_refs(docs, t_by, cross_doc_severity, literal_ids=t_lit,
                                  ambiguous_stems=t_amb)
        base_keys = {(i.path.resolve(), i.line, i.msg) for i in ref_issues
                     if i.code in ("dangling-doc", "dangling-anchor")
                     and i.path.resolve() in target_paths}
        new_keys = {(i.path.resolve(), i.line, i.msg) for i in merged
                    if i.code in ("dangling-doc", "dangling-anchor")
                    and i.path.resolve() in target_paths}
        ref_issues = merged
        against_line = (f"against {plan['ref']} {plan['sha'][:12]}: +{len(plan['added'])} "
                        f"~{len(plan['modified'])} -{len(plan['deleted'])} docs, "
                        f"{len(base_keys - new_keys)} refs resolved only there")
    all_issues.extend(
        i for i in ref_issues if i.path.resolve() in target_paths
    )

    errors = [i for i in all_issues if i.severity == "error"]
    warns = [i for i in all_issues if i.severity == "warn"]

    for i in sorted(all_issues, key=lambda x: (str(x.path), x.line)):
        print(i.fmt())

    print(
        f"\ngmd lint: {len(target_files)} files, {len(docs)} GMD docs, "
        f"{len(errors)} errors, {len(warns)} warnings"
        f" [phase {'2 cross-doc' if cross_doc else '1 doc-level'}]"
        + (
            f" (scope: +{len(scope_files)} doc(s) used for resolution only)"
            if scope_files else ""
        )
        + (" (strict: warnings fail)" if strict else "")
        + (f" ({against_line})" if against_line else ""),
        file=sys.stderr,
    )
    return 1 if errors or (strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
