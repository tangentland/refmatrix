#!/usr/bin/env python3
"""Corpus-wide parity: lint's registered anchor set == the store ingester's node-id set.

WHY (bug-179, 2026-11-09). `tools/gmd/lint.py` registered every `{#id}` on a line; the store
ingester (`refmatrix.ingest_gmd.parse_gmd`) registers only the first. A compaction packed 200
ids onto 12 lines of `workflow/bullshit/IMPRESSIONS.md`, lint passed with 0 errors, and 188 ids
resolved to `(unknown symbol)`. It was the second time the two parsers disagreed (bug-036 was the
first), and bug-036's one-file parity test lives in the suite, which nobody runs on a docs-only
commit. So the invariant runs HERE, called by `scripts/lint-gmd.sh` — the gate that does run on
a docs commit — and `tests/test_bug179_anchor_parity.py` calls the same `find_divergences`, so
the suite and the gate cannot drift apart.

Scope is whatever the caller passes (files or directories). A file lint does not treat as GMD is
skipped, as lint skips it. Memory dirs are parsed the way the bridge parses them
(`parse_gmd(..., lenient=True, memory_ids=True)`, `ingest_gmd_paths(as_memory=True)`). Ids
excluded from the comparison: `__root__` (the ingester's synthetic doc node) and the ingester's
auto `_hN` / `_hN_M` heading ids, which lint never registers by design.

SCOPE PARITY (bug-216 R3, 2026-11-13). The same "two parsers, never compared" shape, between
SCOPES: the gate linted CLAUDE.md and `.claude/PROJECT_PROFILE.md` and resolved 247 `rel:` lines
citing them, while the store's ingest excluded both (`.refmatrix_ignore` listed `CLAUDE.md` and
`.claude`; the hidden-dir rule dropped the profile), so every one of those edges dangled in the
graph with the gate green. Every GMD doc in the lint scope outside the memory dirs (which reach
the store through the bridge, not the ignore-spec walk) must be INCLUDED by
`refmatrix.ingest.ignore_reason` -- the predicate every ingest walker uses -- with the spec read
from the doc's project root (the nearest `.refmatrix/` above it, else the nearest `.git`, else
this script's checkout). A doc it excludes is an error naming the file and the rule.

FRONTMATTER-TYPE PARITY (task 31.1 R5, bug-255, 2026-11-29). The same two parsers, on which
frontmatter types are legal: a list `id:` crashed the lint and a list `title:` passed it, while
the ingester's batch raised on both. Now both refuse a non-empty list `id` or `title`, and for
every file in scope -- before a file the lint does not treat as GMD is skipped, since the
ingester refuses a plain file too -- the lint's `bad-frontmatter-type` error (read from
`lint.parse_doc`'s own issues) is compared with `parse_gmd` raising `GmdFrontmatterError`. Both
refuse: the lint's error line is the report, and nothing is added here. One side only: a
`[frontmatter-parity]` error naming the file and which side refused. Any other raise stays a
`[parity-parse-fail]`.

ATTRIBUTE PARITY (task 35.0, GMD 0.2, D2 and D2b). The same two parsers now read node attributes
(an anchor's inline list in every doc, plus its attribute block in a 0.2 doc) and edge attributes
(a `rel:` line's `{...}` tail). Each anchor's attribute map and each `rel:` line's attributes are
compared: a disagreement is `[attr-parity] <file>#<anchor>: lint {...} ingester {...}` or
`[edge-parity] <file>:<line>: lint {...} ingester {...}`, and the summary counts the sets
compared, so a gate that compared none says so instead of reading as clean.

UNREAD EDGE TAILS (task 35.0 `#d2-colon-rewrite`). Forty `rel:` lines carried a colon-form tail
(`{ruling: "L130"}`) that neither parser reads, so the store would hold nothing for them. Agents
wrote them by copying the form, so the class is checked, not only the sites: over every doc in
scope, whatever its version, a `rel:` tail that does not parse whole is `[edge-attrs-unread]
<file>:<line>: {...}`, an error (`scripts/gmd-rewrite-colon-edge-attrs.py` rewrites them). It is
this gate's, not lint's, so a 0.1 doc's lint output does not change (guard G1).

This script is refmatrix-specific (it imports `refmatrix`), so it lives in `scripts/`, not in the
vendored `tools/gmd/` mirror (spec #d6), and runs under `.venv-eval/bin/python`.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The checkout's own `src/` first: the gate verifies THIS tree's ingester, never whatever
# `refmatrix` the interpreter happens to have installed (the deploy venv is an editable install
# of a different tree).
sys.path.insert(0, str(ROOT / "src"))

from refmatrix.ingest import find_project_root, ignore_reason  # noqa: E402
from refmatrix.ingest_gmd import MEMORY_INDEX_FILES, GmdFrontmatterError, parse_gmd  # noqa: E402

LINT_PATH = ROOT / "tools" / "gmd" / "lint.py"
_AUTO_ID = re.compile(r"^_h\d+(?:_\d+)?$")

Divergence = tuple[Path, set, set]  # (path, lint-only ids, ingester-only ids)
Exclusion = tuple[Path, str]         # (path, the ingest rule that excludes it)
FrontmatterSplit = tuple[Path, str, str]  # (path, "lint only" | "ingester only", what it said)

# The keys both sides type (task 31.1 R1/R3). The lint also refuses a list legacy `name:`; the
# ingester does not read `name:`, so that refusal is lint-only by design and not compared.
_TYPED_KEYS = ("id", "title")
_REFUSED_KEY = re.compile(r"frontmatter `([^`]+)`")


def _lint_refusal(issues) -> "str | None":
    """The lint's `bad-frontmatter-type` message for `id` or `title`, from `parse_doc`'s own
    issues, or None. Read from the issues and nowhere else, so the gate compares what the lint
    REPORTS (a lint that lost the check is exactly what this must catch)."""
    for i in issues:
        if i.code != "bad-frontmatter-type":
            continue
        m = _REFUSED_KEY.search(i.msg)
        if m and m.group(1) in _TYPED_KEYS:
            return i.msg
    return None


def _project_root(f: Path) -> Path:
    """Where `f`'s ignore spec lives: the nearest `.refmatrix/` above it (what the ingest
    walkers use), else the nearest `.git` (a clone or CI checkout has no store), else ROOT."""
    found = find_project_root(f.resolve())
    if found is not None:
        return found
    for d in f.resolve().parents:
        if (d / ".git").exists():
            return d
    return ROOT


def _load_lint():
    """The lint `--lint <path>` names, else the mirror's. `--lint` is test-only (a planted
    drift's copy, `test_parity_gate_compares_edge_owners`): `scripts/lint-gmd.sh` and the merge
    gate never pass it, and the summary says which lint was compared (the lead, A4 (a))."""
    if not LINT_PATH.is_file():
        raise FileNotFoundError(f"gmd lint not found at {LINT_PATH}")
    name = "_gmd_parity_lint"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, LINT_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve their module by name
    spec.loader.exec_module(mod)
    return mod


def _files(lint, targets: list[Path]) -> list[Path]:
    """Expand files/dirs exactly as lint does, honouring `.gmd/config.yml` `ignore:`."""
    strs = [str(t) for t in targets]
    files = lint.collect_files(strs)
    if files:
        root = lint._repo_root(files[0])
        if root is not None:
            ignore = lint.load_config(root).get("ignore") or []
            if ignore:
                files = lint.collect_files(strs, ignore)
    return files


def _ingest_doc(path: Path, *, memory: bool):
    return parse_gmd(path, lenient=True, memory_ids=True) if memory else parse_gmd(path)


def _ids_of(doc) -> "set[str] | None":
    if doc is None:
        return None
    return {n.id for n in doc.nodes if n.id != "__root__" and not _AUTO_ID.match(n.id)}


def _ingest_ids(path: Path, *, memory: bool) -> set[str] | None:
    return _ids_of(_ingest_doc(path, memory=memory))


class AttrReport:
    """Task 35.0: the attribute and edge-attribute comparisons, and the unread edge tails."""

    def __init__(self) -> None:
        self.attr_sets = 0
        self.edge_sets = 0
        self.attr_splits: list[tuple[Path, str, dict, dict]] = []
        self.edge_splits: list[tuple[Path, int, dict, dict]] = []
        self.owner_sets = 0
        self.owner_splits: list[tuple[Path, int, str, str]] = []
        self.unread: list[tuple[Path, int, str]] = []

    def compare(self, f: Path, lint, ldoc, idoc) -> None:
        for ln, _verb, _t in ldoc.rels:
            m = lint.REL_RE.match(ldoc.lines[ln - 1])
            tail = m.group(3) if m else None
            if tail is not None and not lint.parse_attr_list(tail)[1]:
                self.unread.append((f, ln, tail))
        if idoc is None:
            return
        ing_attrs = {n.id: dict(n.attrs) for n in idoc.nodes
                     if n.id != "__root__" and not _AUTO_ID.match(n.id)}
        for anchor in sorted(set(ldoc.attrs) & set(ing_attrs)):
            la, ia = dict(ldoc.attrs.get(anchor) or {}), ing_attrs[anchor]
            if not la and not ia:
                continue
            self.attr_sets += 1
            if la != ia:
                self.attr_splits.append((f, anchor, la, ia))
        ing_edges: dict[int, dict] = {}
        for n in idoc.nodes:
            ing_edges.update(n.rel_attrs)
        for ln in sorted(set(ldoc.rel_attrs) | set(ing_edges)):
            self.edge_sets += 1
            la, ia = dict(ldoc.rel_attrs.get(ln) or {}), dict(ing_edges.get(ln) or {})
            if la != ia:
                self.edge_splits.append((f, ln, la, ia))
        # Owners (bug-673): the section contract's graph diff keys edges on
        # `lint.store_owners`, the twin of parse_gmd's owner walk; a twin that drifts lets a
        # write move a stored edge unnamed. Every `rel:` line either side owns is compared.
        ing_owner: dict[int, str] = {}
        for n in idoc.nodes:
            for ln, _v, _t in n.rels:
                ing_owner[ln] = "" if n.id == "__root__" else n.id
        lint_owner = dict(getattr(ldoc, "store_owner", {}) or {})
        for ln in sorted(set(lint_owner) | set(ing_owner)):
            self.owner_sets += 1
            lo, io = lint_owner.get(ln, "<none>"), ing_owner.get(ln, "<none>")
            if lo != io:
                self.owner_splits.append((f, ln, lo or "__root__", io or "__root__"))

    def problems(self) -> int:
        return (len(self.attr_splits) + len(self.edge_splits) + len(self.owner_splits)
                + len(self.unread))


def scan(paths, memory_dirs=(), exclusions: "list[Exclusion] | None" = None,
         frontmatter: "list[FrontmatterSplit] | None" = None,
         attrs: "AttrReport | None" = None,
         ) -> tuple[list[Divergence], list[tuple[Path, str]]]:
    """Return (divergences, failures). A failure is a file either parser raised on: it is
    reported, never skipped. With `exclusions`, every GMD doc of `paths` (never of
    `memory_dirs`) that the ingest excludes is appended to it as (path, rule) -- bug-216 R3.

    Every file in scope, GMD to the lint or not, is first checked for frontmatter-type parity
    (task 31.1 R5): a file only one side refuses is appended to `frontmatter` as (path, side,
    what that side said), or to `failures` when no list is passed, so a split is never
    silent. A file both sides refuse is skipped: the lint's own error line reports it."""
    lint = _load_lint()
    divergences: list[Divergence] = []
    failures: list[tuple[Path, str]] = []
    seen: set[Path] = set()
    groups = [(False, [Path(p) for p in paths]), (True, [Path(p) for p in memory_dirs])]
    for memory, targets in groups:
        if not targets:
            continue
        for f in _files(lint, targets):
            key = f.resolve()
            if key in seen:
                continue
            seen.add(key)
            try:
                ldoc, issues = lint.parse_doc(f)
            except Exception as e:  # lint reports this as parse-fail; parity reports it too
                failures.append((f, f"lint.parse_doc raised {type(e).__name__}: {e}"))
                continue
            # The ingester's verdict on EVERY file, before the not-GMD skip below (31.1 R5):
            # `parse_gmd` types the frontmatter before its `gmd`-key test, so it refuses a
            # plain file too, and a comparison over lint-GMD files only would miss the split.
            # A memory dir's flat index is the one exception: the bridge never parses it
            # (`_parse_memory_walk` skips `MEMORY_INDEX_FILES` before its parse), so the
            # ingester has no verdict on it, and it keeps the pre-31.1 path below.
            ing = ing_err = idoc = None
            asked = not (memory and f.name in MEMORY_INDEX_FILES)
            ing_refusal: "str | None" = None
            if asked:
                try:
                    idoc = _ingest_doc(f, memory=memory)
                    ing = _ids_of(idoc)
                except GmdFrontmatterError as e:
                    ing_refusal = str(e)
                except Exception as e:  # noqa: BLE001 -- reported below, never skipped
                    ing_err = e
            lint_refusal = _lint_refusal(issues) if asked else None
            if lint_refusal or ing_refusal:
                if not (lint_refusal and ing_refusal):
                    split = ((f, "lint only", lint_refusal) if lint_refusal
                             else (f, "ingester only", ing_refusal))
                    if frontmatter is not None:
                        frontmatter.append(split)
                    else:
                        failures.append((f, f"frontmatter-parity: {split[1]}: {split[2]}"))
                continue
            if ldoc.gmd_version is None:
                continue  # not GMD to lint (and lint says so itself, as an error or opt-out)
            if exclusions is not None and not memory:
                why = ignore_reason(key, _project_root(f))
                if why is not None:
                    exclusions.append((f, why))
            lint_ids = set(ldoc.node_ids)
            if not asked:
                try:
                    idoc = _ingest_doc(f, memory=memory)
                    ing = _ids_of(idoc)
                except Exception as e:  # noqa: BLE001 -- reported, never skipped
                    ing_err = e
            if ing_err is not None:
                failures.append((f, f"parse_gmd raised {type(ing_err).__name__}: {ing_err}"))
                continue
            if attrs is not None:
                attrs.compare(f, lint, ldoc, idoc)
            # Lint treats the file as GMD and the ingester does not: every lint id is then
            # absent from the store, which is a divergence, not a skip.
            ing_ids = ing if ing is not None else set()
            if lint_ids != ing_ids:
                divergences.append((f, lint_ids - ing_ids, ing_ids - lint_ids))
    return divergences, failures


def find_divergences(paths, memory_dirs=()) -> list[Divergence]:
    """`[(path, lint_only_ids, ingester_only_ids), ...]` over every GMD doc in scope; empty
    means parity. Raises if either parser fails on a file, so a crash is never a pass."""
    divergences, failures = scan(paths, memory_dirs)
    if failures:
        raise RuntimeError("gmd parity: parse failures: " + "; ".join(
            f"{p}: {msg}" for p, msg in failures))
    return divergences


def _parse_argv(argv: list[str]) -> tuple[list[str], list[str]]:
    global LINT_PATH
    paths: list[str] = []
    mem: list[str] = []
    it = iter(argv)
    for a in it:
        if a == "--memory-dir":
            try:
                mem.append(next(it))
            except StopIteration:
                raise SystemExit("check-gmd-parity: --memory-dir needs a path")
        elif a == "--lint":
            try:
                LINT_PATH = Path(next(it)).resolve()
            except StopIteration:
                raise SystemExit("check-gmd-parity: --lint needs a path")
        else:
            paths.append(a)
    return paths, mem


def main(argv: list[str]) -> int:
    """`check-gmd-parity.py <path>... [--memory-dir <dir>]... [--lint <lint.py>]`; 0 = parity,
    1 = divergence or parse failure, 2 = usage. `--lint` compares another lint.py against this
    tree's ingester (default: the mirror, `tools/gmd/lint.py`)."""
    paths, mem = _parse_argv(argv)
    if not paths and not mem:
        print("usage: check-gmd-parity.py <path>... [--memory-dir <dir>]... [--lint <lint.py>]",
              file=sys.stderr)
        return 2
    exclusions: list[Exclusion] = []
    frontmatter: list[FrontmatterSplit] = []
    attrs = AttrReport()
    divergences, failures = scan(paths, mem, exclusions, frontmatter, attrs)
    for p, lint_only, ing_only in divergences:
        print(f"{p}: error: [anchor-parity] lint and the store ingester disagree — "
              f"lint-only: {sorted(lint_only) or '-'}; ingester-only: {sorted(ing_only) or '-'}")
    for p, msg in failures:
        print(f"{p}: error: [parity-parse-fail] {msg}")
    for p, side, said in frontmatter:
        refuser, other = (("the lint", "parse_gmd") if side == "lint only"
                          else ("parse_gmd", "the lint"))
        print(f"{p}: error: [frontmatter-parity] {side}: {refuser} refuses the frontmatter "
              f"type ({said}) and {other} accepts it; lint and the store ingester must refuse "
              f"the same files")
    for p, why in exclusions:
        print(f"{p}: error: [ingest-scope] a linted GMD doc the store ingest excludes, by "
              f"{why} — its anchors resolve for lint and dangle in the graph; re-include it "
              f"(`!<path>` in .refmatrix/.refmatrix_ignore) or take it out of the lint scope")
    for p, anchor, la, ia in attrs.attr_splits:
        print(f"error: [attr-parity] {p}#{anchor}: lint {la} ingester {ia}")
    for p, ln, la, ia in attrs.edge_splits:
        print(f"error: [edge-parity] {p}:{ln}: lint {la} ingester {ia}")
    for p, ln, lo, io in attrs.owner_splits:
        print(f"error: [owner-parity] {p}:{ln}: the rel: line's owner is lint #{lo} "
              f"(lint.store_owners, the graph diff's) and ingester #{io} (the store's)")
    for p, ln, tail in attrs.unread:
        print(f"error: [edge-attrs-unread] {p}:{ln}: {{{tail}}} does not parse as k=v pairs, "
              f"so no parser reads it (scripts/gmd-rewrite-colon-edge-attrs.py rewrites it)")
    n = (len(divergences) + len(failures) + len(exclusions) + len(frontmatter)
         + attrs.problems())
    none = " (none compared)"
    print(f"gmd parity: {len(divergences)} divergent doc(s), {len(failures)} parse failure(s), "
          f"{len(exclusions)} doc(s) outside the ingest scope, "
          f"{len(frontmatter)} frontmatter-type split(s); "
          f"attributes: {attrs.attr_sets} sets compared{'' if attrs.attr_sets else none}, "
          f"{len(attrs.attr_splits)} split(s); "
          f"edges: {attrs.edge_sets} attribute sets compared"
          f"{'' if attrs.edge_sets else none}, {len(attrs.edge_splits)} split(s); "
          f"owners: {attrs.owner_sets} rel: lines compared"
          f"{'' if attrs.owner_sets else none}, {len(attrs.owner_splits)} split(s); "
          f"{len(attrs.unread)} unread edge tail(s); lint compared: "
          f"{'the mirror' if LINT_PATH == ROOT / 'tools' / 'gmd' / 'lint.py' else LINT_PATH}",
          file=sys.stderr if n else sys.stdout)
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
