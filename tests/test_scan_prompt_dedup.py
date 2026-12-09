"""scan-prompt slot hygiene: twin collapse, operational-anchor gate,
root-anchor dedup, cross-section dedup.

Observed live (2026-09-06, three consecutive prompts): `scan-prompt` and
`scan_prompt` each took a symbol slot (same_as twins); PPR expansion spent two
of five slots on `savestate_*#focus` / `#session` anchors the prompt never
named; the content bundle listed a memory row AND its `#root` concept with the
same headline; and the symbol bundle for the prompt's main term re-printed the
memories the content section had just shown. Four fixes, one budget.
"""
from __future__ import annotations

import json

import pytest

from refmatrix.ingest_gmd import ingest_gmd_paths
from refmatrix.scan import (
    _dedup_twin_concepts,
    _is_operational_anchor,
    _ppr_rerank,
    _render_key,
    match_concepts,
    scan_prompt,
)
from refmatrix.store import Store


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    yield s
    s.close()


# --- 1. alias twins collapse to one slot -----------------------------------


def test_dedup_keeps_first_of_a_twin_pair():
    got = _dedup_twin_concepts(["scan-prompt", "scan_prompt", "ScanPrompt"])
    assert got == ["scan-prompt"]


def test_dedup_keeps_distinct_anchors_of_one_doc():
    got = _dedup_twin_concepts(["doc#alpha", "doc#beta"])
    assert got == ["doc#alpha", "doc#beta"]


def test_match_concepts_collapses_variant_twins(store):
    store.add_concept("scan-prompt")
    store.add_concept("scan_prompt")
    got = match_concepts(store, ["scan-prompt", "scan_prompt"],
                         drop_unlinked_plain=False)
    assert len(got) == 1


def test_match_concepts_case_twins_collapse(store):
    store.add_concept("context")
    store.add_concept("Context")
    got = match_concepts(store, ["context", "Context"],
                         drop_unlinked_plain=False)
    assert len(got) == 1


# --- 2. PPR expansion never spends slots on operational anchors -------------


def test_operational_anchor_predicate():
    assert _is_operational_anchor("savestate_82464028d71d#focus")
    assert _is_operational_anchor("savestate_82464028d71d")
    assert _is_operational_anchor("session-abc123#events")
    assert _is_operational_anchor("focus_summary_deadbeef")
    assert not _is_operational_anchor("project_scan_prompt_junk_gate#root")
    assert not _is_operational_anchor("scan-prompt")


def test_ppr_rerank_drops_walk_discovered_savestate(store, monkeypatch):
    """Save-state cards mention everything a session touched, so they win
    walk mass on ANY prompt — but the prompt never named them."""
    from refmatrix import ppr as ppr_mod

    store.add_concept("seed")
    monkeypatch.setattr(
        ppr_mod, "rank_related_for_prompt",
        lambda *a, **k: [
            {"name": "savestate_abc#focus"},
            {"name": "related-thing"},
            {"name": "seed"},
        ])
    got = _ppr_rerank(store, ["seed"], max_concepts=5)
    assert "savestate_abc#focus" not in got
    assert "related-thing" in got
    assert "seed" in got


def test_ppr_rerank_keeps_a_savestate_the_prompt_named(store, monkeypatch):
    """Query-driven relevance stays: a seed IS the prompt's own term."""
    from refmatrix import ppr as ppr_mod

    store.add_concept("savestate_abc#focus")
    monkeypatch.setattr(
        ppr_mod, "rank_related_for_prompt",
        lambda *a, **k: [{"name": "savestate_abc#focus"}])
    got = _ppr_rerank(store, ["savestate_abc#focus"], max_concepts=5)
    assert "savestate_abc#focus" in got


# --- 3 + 4. content root-twin dedup and cross-section dedup -----------------

TARGET = """---
gmd: "0.1"
id: doc-target
title: "Target"
tags: [t]
metadata: {node_type: memory, type: test/doc}
---

# Target {#root}

The rare sneakers sat in the common closet.
"""


@pytest.fixture
def gmd_store(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "doc-target.md").write_text(TARGET, encoding="utf8")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True,
                     memory_mtype_default="test/doc")
    yield s
    s.close()


def test_content_bundle_dedups_doc_and_its_root_anchor(gmd_store):
    """GMD ingest makes a memory row `X` AND a concept `X#root` with the same
    headline; both rank on the same terms. One hit, not two."""
    payload = scan_prompt(gmd_store, "rare closet", fmt="json",
                          composite=False)
    content_names = []
    for bundle in json.loads(payload):
        if bundle.get("anchor") is None:
            for entries in bundle.get("groups", {}).values():
                content_names.extend(e["name"] for e in entries)
    hits = {n for n in content_names
            if n in ("doc-target", "doc-target#root")}
    assert len(hits) <= 1, f"root twin not collapsed: {sorted(hits)}"


def test_render_key_folds_root_anchor_onto_base():
    assert _render_key("doc-target#root") == _render_key("doc-target")
    assert _render_key("doc-target#other") != _render_key("doc-target")


def test_symbol_bundles_skip_rows_the_content_section_showed(gmd_store):
    """Cross-section dedup: a row rendered in the content-match section must
    not re-render inside a per-symbol bundle."""
    out = scan_prompt(gmd_store, "rare closet", fmt="text", composite=False)
    for name in ("doc-target  [", "doc-target#root  ["):
        assert out.count(name) <= 1, (
            f"{name!r} rendered {out.count(name)}x:\n{out}")


# --- 5. concentration demotion of shape-0 centrality ------------------------
# `working` (df=56, max mention tf=2, PageRank-central) cleared the shape-0
# floor and earned the fattest bundle in the hook, because PageRank rewards
# being mentioned everywhere — the exact profile of a discourse word. Peak
# per-doc tf is the discriminator: every domain hub has a document that is
# ABOUT it (`memory` 24, `hub` 15); no discourse word does (all measured <= 2).


def test_diffuse_central_word_loses_its_centrality():
    from refmatrix.scan import _salience_from_parts

    kw = dict(df=56, token="working", name="working", code_frac=1.0,
              n_docs=1666)
    undemoted = _salience_from_parts(central=1.86, max_tf=None, **kw)
    demoted = _salience_from_parts(central=1.86, max_tf=2.0, **kw)
    assert demoted < undemoted
    assert demoted < 1.55, "diffuse word must fall below the shape-0 floor"


def test_concentrated_hub_keeps_full_centrality():
    from refmatrix.scan import _salience_from_parts

    kw = dict(df=209, token="memory", name="memory", code_frac=1.0,
              n_docs=1666)
    assert (_salience_from_parts(central=2.5, max_tf=24.0, **kw)
            == _salience_from_parts(central=2.5, max_tf=None, **kw))


def test_shaped_token_is_exempt_from_demotion():
    from refmatrix.scan import _salience_from_parts

    kw = dict(central=2.0, df=50, name="scan_prompt", token="scan_prompt",
              code_frac=1.0, n_docs=1666)
    assert (_salience_from_parts(max_tf=1.0, **kw)
            == _salience_from_parts(max_tf=None, **kw))


def test_identity_preserved_when_max_tf_is_none():
    """The code_frac=1.0 identity property extends: max_tf=None means the
    original expression exactly."""
    from refmatrix.scan import _salience_from_parts, _token_shape_score
    import math

    central, df, token, name = 1.7, 45, "just", "just"
    got = _salience_from_parts(central=central, df=df, token=token, name=name,
                               code_frac=1.0, n_docs=0, max_tf=None)
    want = central + 1.5 * (1.0 / math.log2(df + 2)) + _token_shape_score(token)
    assert abs(got - want) < 1e-9


def test_demotion_env_kill_switch(monkeypatch):
    from refmatrix.scan import _salience_from_parts

    monkeypatch.setenv("RMX_SCAN_CONC_DEMOTE", "0")
    kw = dict(central=1.86, df=56, token="working", name="working",
              code_frac=1.0, n_docs=1666)
    assert (_salience_from_parts(max_tf=2.0, **kw)
            == _salience_from_parts(max_tf=None, **kw))


def test_concentration_curve_shape():
    from refmatrix.scan import _mention_concentration

    assert _mention_concentration(0) == 0.0
    assert abs(_mention_concentration(2) - 0.5) < 0.01
    assert _mention_concentration(8) == 1.0
    assert _mention_concentration(24) == 1.0


# --- 6. superseded memories: the live successor fills the slot (bug-325) -------------------
# M4 (2026-11-25) measured superseded memories in 4.7% of memory deliveries on the logged product
# path; no injection path read `supersedes`. Q88 = a (L254): on the scan-prompt hook a superseded
# memory (its row, its `#root`, any section of it) in an untyped group is replaced by its live
# successor(s) (chains to the heads), dropped when a successor is already in the payload; a typed
# edge to it (depends-on, contradicts, supersedes, ...) keeps it and points at the successor; an
# amended memory carries one `amended by:` line (task 34.2 R3 drops it); a memory the prompt
# names gets the same pointer
# on its anchor; a cycle delivers the original and is counted once (`supersede_cycles` on the
# call's query.log row: the generated command sends stderr to /dev/null). GMD files with real
# `rel:` lines through the real bridge, a real sandbox daemon, the GENERATED scan-prompt command.

import json  # noqa: E402
import re  # noqa: E402

from tests import task21_1_support as h  # noqa: E402

_SUP = h.B325_PROMPTS
h.mark_token(*_SUP.values())                       # live-log guard (bug-134)
# Task 24.6 R10 (C7): the payload is the relational form S. An item is a row, `#<rank> <id>
# [<kind>] [@<path>] <cells> n=<cells>`; its first cell's code names its relation to the
# section's anchor (the `# legend` says which linkage), `an` the anchor itself. A bundle's
# anchor names an item too: PPR expansion can pick a superseded memory's `#root` node as a
# symbol the prompt never named, and its bundle then shows the superseded memory as current.
# A row's prose (its `superseded by:` / `amended by:` pointers first) is its entry
# `#<rank> <id>` in the section's prose block, each line indented four spaces.
_ROW = re.compile(r"^#(?P<rank>\d+) (?P<name>\S+) \[(?P<kind>\w+)\](?: @\S+)?"
                  r"(?P<cells>(?: \S+)*) n=\d+$")
_LEGEND_EDGE = re.compile(r"^a `(?P<linkage>[^`]+)` edge with the anchor$")
# The symbol tier's header lists every symbol it builds a bundle for, delivered or cut.
_SYMBOLS = re.compile(r"^# refmatrix context for prompt-mentioned symbols: (?P<names>.+)$")
_POINTER = re.compile(r"^superseded by: ")


def _base(name: str) -> str:
    return name.partition("#")[0]


@pytest.fixture(scope="module")
def supersede_store():
    root, d = h.build_b325_store(embed=False)
    try:
        yield root
    finally:
        h.remove_b325_store(root, d)


@pytest.fixture
def _live_logs_untouched_here():
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


class _Scan:
    """One generated scan-prompt call: its payload lines, its delivered events, its query.log
    row and (when captured) its injection-capture record."""

    def __init__(self, root, case: str, *, argv: str = "", **env):
        cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
        # task 24.6 R8: `( <counted scan-prompt> ) ; ( <counted curator status> )`
        cmd = cmd[:cmd.find(" ; ( exec 3>&1; E=$( { rmx curator status")]
        if argv:
            # A test-sized knob goes on the scan-prompt argv itself, inside its `_counted`.
            assert cmd.count(" ; } 2>&1") == 1, cmd
            cmd = cmd.replace(" ; } 2>&1", f" {argv} ; }} 2>&1")
        before_ev = h.line_count(root / "recall-events.jsonl")
        before_q = h.line_count(root / "query.log")
        r = h.run_hook_bytes(cmd, root=root, envelope={
            "session_id": "sess-b325", "prompt": _SUP[case],
            "hook_event_name": "UserPromptSubmit", "cwd": "", "transcript_path": ""}, **env)
        assert r.returncode == 0, r.stderr[-2000:]
        self.lines = r.stdout.decode("utf-8").splitlines()
        assert self.lines, f"{case}: scan-prompt delivered nothing"
        self.evs = [e for e in h.events(root)[before_ev:]
                    if e.get("channel") == "scan_prompt" and e.get("stage") == "delivered"]
        rows = [q for q in h.query_rows(root)[before_q:] if q.get("kind") == "scan"]
        assert len(rows) == 1, rows
        self.row = rows[0]
        self.root = root

    def _linkages(self) -> "dict[str, str]":
        """The legend's codes, each to the linkage it names (`an` to `anchor`, `bd`, the
        anchor's same-named memory, to `attached`)."""
        from refmatrix.context import RELATION_CODES
        known = {code: key for key, (code, _t) in RELATION_CODES.items()}
        out: dict = {}
        if self.lines[:1] != ["# legend"]:
            return out
        for ln in self.lines[1:]:
            if not ln.strip():
                break
            code, _sep, text = ln.partition(" = ")
            m = _LEGEND_EDGE.match(text)
            out[code] = m.group("linkage") if m else known.get(code, code)
        return out

    def items(self) -> "list[tuple[int, str, str | None]]":
        """(line index, rendered name, its linkage or None for an anchor), every memory or
        concept row the payload names."""
        links = self._linkages()
        out = []
        for i, ln in enumerate(self.lines):
            m = _ROW.match(ln)
            if not m or m.group("kind") not in ("memory", "concept"):
                continue
            code = (m.group("cells").split() or [""])[0].split(":", 1)[0]
            link = links.get(code, code)
            if link == "attached":
                continue        # P printed the anchor's same-named memory on the anchor's line
            out.append((i, m.group("name"), None if link == "anchor" else link))
        return out

    def prose(self, i: int) -> "list[str]":
        """The prose lines (stripped) of the row at line `i`: its `#<rank> <id>` entry."""
        m = _ROW.match(self.lines[i])
        head = f"#{m.group('rank')} {m.group('name')}"
        if head not in self.lines:
            return []
        out = []
        for ln in self.lines[self.lines.index(head) + 1:]:
            if not ln.startswith("    "):
                break
            out.append(ln.strip())
        return out

    def pointer(self, i: int) -> "str | None":
        first = (self.prose(i) or [""])[0]
        return first if _POINTER.match(first) else None

    def current(self, *, entries_only: bool = False) -> "list[str]":
        """Base names of the items delivered as current (no `superseded by:` pointer)."""
        return [_base(n) for i, n, g in self.items() if self.pointer(i) is None
                and not (entries_only and g is None)]

    def symbols(self) -> "list[str]":
        return [_base(n.strip()) for ln in self.lines if (m := _SYMBOLS.match(ln))
                for n in m.group("names").split(",")]

    def capture(self) -> dict:
        recs = []
        for f in sorted((self.root / "injection-capture").glob("capture-*.jsonl")):
            recs += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x]
        mine = [c for c in recs if c.get("query_id") == self.row["query_id"]]
        assert len(mine) == 1, [c.get("query_id") for c in recs]
        return mine[0]


# (case, the memory the bundles retrieve, its live heads, superseded memories not delivered)
_SCAN_CASES = [
    ("plain", "b325_plain_old", ["b325_plain_new"], ["b325_plain_old"]),
    ("chain", "b325_chain_1", ["b325_chain_3"], ["b325_chain_1", "b325_chain_2"]),
    ("dup", "b325_dup_old", ["b325_dup_new"], ["b325_dup_old"]),
    ("fork", "b325_fork_old", ["b325_fork_a", "b325_fork_b"], ["b325_fork_old"]),
    ("section", "b325_plain_old", ["b325_plain_new"], ["b325_plain_old"]),
]


@pytest.mark.parametrize("case,retrieved,heads,gone", _SCAN_CASES,
                         ids=[c[0] for c in _SCAN_CASES])
def test_scan_prompt_hook_delivers_the_live_successor_of_a_superseded_memory(
        supersede_store, _live_logs_untouched_here, case, retrieved, heads, gone):
    """No item names the superseded memory as current (its row, `#root`, or a section such as
    `#ballot`: bsd-325 r1 B2), and no symbol header does; each live head is ONE item (a chain
    is followed to C; two successors are both delivered; a head already in the payload is not
    repeated); a substituted item's delivered event carries `superseded` = the memory retrieved
    (`dup`: the head was there on its own, the superseded entry is only dropped)."""
    sc = _Scan(supersede_store, case)
    current, symbols = sc.current(), sc.symbols()
    for g in gone:
        assert g not in current, f"{case}: superseded {g} delivered: {current}"
        assert g not in symbols, f"{case}: superseded {g} taken as a symbol: {symbols}"
    entries = sc.current(entries_only=True)
    for head in heads:
        # Entries only: a symbol the PPR walk picked for the head's own node is scan-prompt's
        # existing tier logic, not a substitution.
        assert entries.count(head) == 1, f"{case}: {head} delivered {entries.count(head)}x"
        sub = [e for e in sc.evs if _base(e.get("name") or "") == head]
        assert sub, f"{case}: no delivered event for {head}"
        marked = [e for e in sub if e.get("superseded") is not None]
        if case == "dup":
            assert not marked, marked
        else:
            assert [e.get("superseded") for e in marked] == [retrieved], sub


def test_scan_prompt_hook_takes_the_successor_for_a_superseded_section_symbol(
        supersede_store, _live_logs_untouched_here):
    """bsd-325 r1 B2 on the symbol tier: the walk picks `b325_plain_old#ballot` for a prompt
    about the clerk and the seals (without the mapping its bundle is delivered, anchored at the
    section). The tier maps it to the successor, which the content section already shows, so
    neither a header nor an anchor names the superseded memory."""
    sc = _Scan(supersede_store, "section_symbol")
    assert "b325_plain_old" not in sc.symbols(), sc.symbols()
    assert "b325_plain_old" not in sc.current(), sc.current()


def test_scan_prompt_hook_keeps_a_typed_edge_and_points_at_the_successor(
        supersede_store, _live_logs_untouched_here):
    """bsd-325 r1 B1: an edge the graph holds for the superseded memory (`b325_typed_ref`
    depends-on `b325_plain_old`, contradicts `b325_chain_1`) is shown as it is, with a
    `superseded by:` line; the successor is never put under that heading (it holds no such
    edge)."""
    sc = _Scan(supersede_store, "typed")
    typed = {(n, g): sc.pointer(i) for i, n, g in sc.items() if g in ("depends-on", "contradicts")}
    assert typed.get(("b325_plain_old", "depends-on")) == "superseded by: b325_plain_new", typed
    assert typed.get(("b325_chain_1", "contradicts")) == "superseded by: b325_chain_3", typed
    assert not {_base(n) for n, _g in typed} & {"b325_plain_new", "b325_chain_3"}, typed
    # bsd-325 c1 S5: every delivered event for a kept superseded memory says it is pointed at
    # its successor, so a re-measure of M4 tells these designed deliveries from a leak.
    for old, heads in (("b325_plain_old", ["b325_plain_new"]), ("b325_chain_1", ["b325_chain_3"])):
        evs = [e for e in sc.evs if _base(e.get("name") or "") == old]
        assert evs and all(e.get("superseded_by") == heads for e in evs), evs
    # The call's row counts the kept-with-pointer entries and the skipped endpoints: the
    # fixture's `b325_section_ref` supersedes a section, through its `#root` edge and the
    # root mirror (2), bsd-325 c1 MEH.
    assert sc.row.get("supersede_marked", 0) >= 2, sc.row
    assert sc.row.get("supersede_skipped_endpoints") == 2, sc.row


def test_scan_prompt_hook_never_lists_a_bundle_inside_its_own_supersedes_group(
        supersede_store, _live_logs_untouched_here):
    """bsd-325 r1 B1: the bundle of the successor (`b325_plain_new`, named by the prompt) shows
    the memory it supersedes under SUPERSEDES, never itself."""
    sc = _Scan(supersede_store, "named_new")
    sup = [_base(n) for _i, n, g in sc.items() if g == "supersedes"]
    assert sup == ["b325_plain_old"], sup


def test_scan_prompt_hook_points_a_named_memory_at_its_successor_and_not_its_amendment(
        supersede_store, _live_logs_untouched_here):
    """bsd-325 r1 S3: a prompt that names a superseded memory gets that memory, with the same
    `superseded by:` line an entry gets. Task 34.2 R3 (D2 `#d2-amended`, inverting bug-325's
    pin): a named amended memory is delivered with no `amended by:` line."""
    sc = _Scan(supersede_store, "named_old")
    anchors = {_base(n): i for i, n, g in sc.items() if g is None}
    # task 24.6 R10 (C7): the pointer is the first line of the anchor row's prose entry
    assert sc.prose(anchors["b325_plain_old"])[:1] == ["superseded by: b325_plain_new"], \
        sc.prose(anchors["b325_plain_old"])
    assert "b325_amend_base" in anchors, f"amended memory not delivered: {sorted(anchors)}"
    said = [ln for ln in sc.lines if ln.strip().startswith("amended by:")]
    assert not said, f"{said[0].strip()!r} delivered"
    evs = [e for e in sc.evs if _base(e.get("name") or "") == "b325_plain_old"]
    assert evs and all(e.get("superseded_by") == ["b325_plain_new"] for e in evs), evs


def test_scan_prompt_hook_delivers_an_amended_memory_with_no_amended_by_line(
        supersede_store, _live_logs_untouched_here):
    """bug-325 #fix 3 delivered the amended memory's entry with ONE `amended by:` line. Task 34.2
    R3 (D2 `#d2-amended`) inverts it: the entry is still delivered, and no line of the payload,
    nor of the capture's blocks, says `amended by:`."""
    sc = _Scan(supersede_store, "amend", RMX_INJECTION_CAPTURE="full")
    at = [i for i, n, g in sc.items() if g is not None and _base(n) == "b325_amend_base"]
    assert at, f"amended memory not delivered: {sc.current()}"
    said = [ln for ln in sc.lines if ln.strip().startswith("amended by:")]
    assert not said, f"{said[0].strip()!r} delivered"
    texts = [b.get("text") or "" for b in sc.capture().get("blocks") or []]
    assert any(texts), "fixture: the capture stored no block text"
    said = [ln for t in texts for ln in t.splitlines() if ln.strip().startswith("amended by:")]
    assert not said, f"{said[0].strip()!r} in the capture"


def _memory_rows(sc: "_Scan", text: str) -> "list[tuple[str, bool, list[str]]]":
    """(name, is the bundle's anchor or its attached memory, prose lines less their four-space
    indent) of every `memory` row `text` renders. A memory's body is its row's prose: an anchor
    memory's under its own row, a concept anchor's same-named memory under its `attached` row,
    an entry's under its row (task 24.6 R10's relational form)."""
    links = sc._linkages()
    lines = text.splitlines()
    out = []
    for ln in lines:
        m = _ROW.match(ln)
        if not m or m.group("kind") != "memory":
            continue
        code = (m.group("cells").split() or [""])[0].split(":", 1)[0]
        head = f"#{m.group('rank')} {m.group('name')}"
        prose: "list[str]" = []
        if head in lines:
            for nxt in lines[lines.index(head) + 1:]:
                if not nxt.startswith("    "):
                    break
                prose.append(nxt[4:])
        out.append((_base(m.group("name")), links.get(code, code) in ("anchor", "attached"),
                    prose))
    return out


def _held_edges(name: str) -> int:
    """The edge lines the memory's stored body holds (the parser's count)."""
    return len(h.gmd_edge_lines(h.b325_stored_body(name))) if name in h.B325_MEMORIES else 0


def _body_shown(name: str, prose: "list[str]") -> bool:
    """The row's prose carries the memory's body (its `# <title> {#root}` heading line)."""
    return f"# {h.B325_MEMORIES[name][0]} {{#root}}" in prose if name in h.B325_MEMORIES \
        else False


@pytest.mark.parametrize("case,prompt", [("anchor", "named_edges"), ("entry", "named_old")],
                         ids=["anchor", "entry"])
def test_scan_prompt_hook_delivers_bodies_without_edge_lines(
        supersede_store, _live_logs_untouched_here, case, prompt):
    """Task 34.2 R1 (AC-1, D2 `#d2-rel`, D3 `#d3-count`): a memory body scan-prompt delivers,
    as a bundle's anchor (`show b325_plain_new and b325_fenced_note`) or as an entry, holds no
    line the GMD parser reads as a `rel:` edge; the fenced example in the real memory's body
    stays; no memory row of the capture's blocks holds one either; and the call's query.log row
    carries `edge_lines_removed`, at least the edge lines of the whole bodies it delivered."""
    sc = _Scan(supersede_store, prompt, RMX_INJECTION_CAPTURE="full")
    rows = [(n, a, p) for n, a, p in _memory_rows(sc, "\n".join(sc.lines))
            if a == (case == "anchor")]
    held = [(n, p) for n, _a, p in rows if _held_edges(n) and _body_shown(n, p)]
    assert held, (f"fixture: no {case} memory row delivered a body that holds edge lines: "
                  f"{[(n, len(p)) for n, _a, p in rows]}")
    for name, prose in held:
        got = h.edge_lines_in("\n".join(prose) + "\n")
        assert not got, f"edge line delivered on scan_prompt: {got[0]!r} ({name}, {case})"
    if case == "anchor":
        fenced = [p for n, p in held if n == "b325_fenced_note"]
        assert fenced, f"fixture: the fenced note's body was not delivered: {held}"
        want = h.B325_FENCED_EXAMPLE.splitlines()
        got = fenced[0]
        assert any(got[i:i + len(want)] == want for i in range(len(got))), \
            f"the fenced example was not delivered whole: {got}"
    texts = [b.get("text") or "" for b in sc.capture().get("blocks") or []]
    assert any(texts), "fixture: the capture stored no block text"
    for t in texts:
        for name, _a, prose in _memory_rows(sc, t):
            got = h.edge_lines_in("\n".join(prose) + "\n")
            assert not got, f"edge line in the capture on scan_prompt: {got[0]!r} ({name})"
    whole = sum(_held_edges(n) for n, _a, p in _memory_rows(sc, "\n".join(sc.lines))
                if _body_shown(n, p) and not any("[body truncated" in x for x in p))
    n = sc.row.get("edge_lines_removed")
    assert isinstance(n, int) and n >= whole, (n, whole, sc.row)


def test_scan_prompt_hook_cycle_is_counted_once_and_delivers_the_originals(
        supersede_store, _live_logs_untouched_here):
    """bug-325 #fix 1: A supersedes B supersedes A. Both originals are delivered, and the
    call's query.log row counts ONE cycle (the hook's stderr goes to /dev/null)."""
    sc = _Scan(supersede_store, "cycle")
    assert {"b325_cycle_a", "b325_cycle_b"} <= set(sc.current()), sc.current()
    assert sc.row.get("supersede_cycles") == 1, sc.row


def test_scan_prompt_capture_past_the_byte_fit_carries_the_successor(
        supersede_store, _live_logs_untouched_here):
    """bsd-325 r1 G1: past the token stop the capture builds the bundles the payload could not
    carry (task 31.5). Four named knobs reach the stop; the cut fifth symbol's bundle holds the
    superseded memory's `#ballot` section and the cut content bundle holds the memory itself.
    Neither cut block names the superseded memory: the symbol block carries the successor
    in its place, and the content block, built after it, drops it as already shown.

    Task 24.6 R10 (C7, q3): the token stop is gone; every bundle is built and a test-sized
    `--max-bytes 1200` cuts the named tier and the content, stored as `dropped_bytes`."""
    sc = _Scan(supersede_store, "token_stop", argv="--max-bytes 1200",
               RMX_INJECTION_CAPTURE="full")
    cut = [b for b in sc.capture()["blocks"] if b.get("state") == "dropped_bytes"]
    kinds = {b.get("kind") for b in cut}
    assert {"symbol_named", "content"} <= kinds, f"the stop was not reached as built: {kinds}"
    names = {_base(n) for b in cut for n in b.get("names") or []}
    assert "b325_plain_old" not in names, sorted(names)
    got = {_base(n) for b in cut if b.get("kind") == "symbol_named" for n in b.get("names") or []}
    assert "b325_plain_new" in got, f"no successor in the cut symbol blocks: {sorted(got)}"


def test_scan_prompt_capture_past_a_tier_one_cut_maps_the_other_symbols(
        supersede_store, _live_logs_untouched_here):
    """bsd-325 c1 S4: when the named tier reaches the token stop, the capture builds the
    other-symbol tier the stop cut. The walk put `b325_plain_old#ballot` there; it is built as
    the successor (or dropped as already shown), as the payload path maps it, never under the
    superseded memory's name. Three named knobs reach a test-sized `--max-tokens 1500`.

    Task 24.6 R10 (C7, q3): the cut is the byte fit's, a test-sized `--max-bytes 800` inside
    the named tier; what it cut is `dropped_bytes`."""
    sc = _Scan(supersede_store, "token_stop_rest", argv="--max-bytes 800",
               RMX_INJECTION_CAPTURE="full")
    blocks = sc.capture()["blocks"]
    states = {(b.get("kind"), b.get("state")) for b in blocks}
    assert ("symbol_named", "dropped_bytes") in states, f"no tier-one cut: {states}"
    cut = {_base(n) for b in blocks if b.get("state") == "dropped_bytes"
           for n in b.get("names") or []}
    assert "b325_plain_old" not in cut, sorted(cut)


# ---- bug-475: an agent's report is not a prompt to scan ------------------------------------
#
# 2026-12-01: a subagent's report reaches the lead as a UserPromptSubmit whose prompt starts
# `<agent-message from="...">`; the scan-prompt and memory-recall entries injected context for
# the symbols in the agent's text (HF_HUB_OFFLINE, ADOPT_GRACE_S, ...) on every report. The
# generated entries print nothing for such a prompt; the same text as the user's own prompt
# still gets its context (the control). The skip lives where the prompt is read, so the mod's
# `prompt.submit` (24.6), which calls the same verbs, inherits it.

#
# bsd-0904 S1 (L426, 2026-12-01): the predicate matched `<agent-message ` only. In 7 days of the
# dev store's query.log `<task-notification>` drew 330 scans and `<cross-session-message` 33,
# against 56 agent messages: ~85% of the non-user prompts were still searched. One predicate
# skips all three wrappers; the user's own text stays the control.

_PROMPT_WRAPS = {
    "agent-message": '<agent-message from="a0b1c2d3e4f5">\n{}\n</agent-message>',
    "task-notification": ("<task-notification>\n<task-id>b7c1d2e3f4a5</task-id>\n"
                          "<status>completed</status>\n"
                          "<summary>Agent \"lane run\" completed</summary>\n"
                          "<result>{}</result>\n</task-notification>"),
    "cross-session-message": ('<cross-session-message from="worker [3fa9c1]">\n{}\n'
                              "</cross-session-message>"),
}


@pytest.mark.parametrize("wrap", sorted(_PROMPT_WRAPS))
@pytest.mark.parametrize("needle", ["scan-prompt", "memory recall"])
def test_an_agent_message_prompt_gets_no_injected_context(supersede_store,
                                                          _live_logs_untouched_here, needle,
                                                          wrap):
    root = supersede_store
    cmd = h.generated_cmd(root, "UserPromptSubmit", needle)

    def run(prompt: str) -> "tuple[str, int]":
        before = h.line_count(root / "query.log")
        r = h.run_hook_bytes(cmd, root=root, envelope={
            "session_id": "sess-b475", "prompt": prompt,
            "hook_event_name": "UserPromptSubmit", "cwd": "", "transcript_path": ""})
        assert r.returncode == 0, r.stderr[-2000:]
        return r.stdout.decode("utf-8"), h.line_count(root / "query.log") - before

    # The control: the user's prompt is searched (a query.log row; this store holds no vectors,
    # so recall may deliver nothing, but it asks); the agent's report is neither searched nor
    # answered.
    _out, asked = run(_SUP["plain"])
    assert asked >= 1, f"control: {needle} logged no query for the user's prompt"
    out, asked = run(_PROMPT_WRAPS[wrap].format(_SUP["plain"]))
    assert out.strip() == "" and asked == 0, (
        f"bug-475/0904-S1: {needle} searched ({asked} query row(s)) or injected context for a "
        f"<{wrap}> prompt: {out[:400]!r}")


# ---- bug-476: the curator line is said once per change per session -------------------------
#
# 2026-12-01: `curator-queue: 249 curator-relevant file change(s) ...` came back unchanged on
# every prompt of a session (~500 B each). Claude Code sets `CLAUDE_CODE_SESSION_ID` in every
# child of the session; with it set, the HOOK's `rmx curator status` prints its line once per
# session and again only when the line changes. Without it, every call prints, as before.
#
# bsd-0904 B1 (L426, 2026-12-01): the dedupe keyed on `CLAUDE_CODE_SESSION_ID` alone, so it
# silenced every in-session caller: an agent's explicit `rmx curator status` printed '' after
# the hook had said the line, and `status --drain` printed '' and drained the spool 3 -> 0
# (bug-157's loss, again). The line is suppressed only under the hook invocation; an explicit
# call always prints, and `--drain` prints every entry it drains (the spool keeps the rest).
# The hook form is the GENERATED UserPromptSubmit entry, its environment prefix included, with
# its scan-prompt segment cut (this per-test store has no daemon).

def _curator_store() -> "tuple[Path, Path]":
    import os
    from pathlib import Path
    root = Path(os.environ["REFMATRIX_ROOT"])
    root.mkdir(parents=True, exist_ok=True)
    return root, root.parent


def _curator_hook_cmd(root) -> str:
    cmd = h.generated_cmd(root, "UserPromptSubmit", "rmx curator status")
    # task 24.6 R8: the scan command is `( <counted scan-prompt> ) ; ( <counted curator
    # status> )`; the curator half runs alone with the command's environment
    head = cmd.find("( exec 3>&1")
    at = cmd.find("( exec 3>&1; E=$( { rmx curator status")
    assert 0 < head < at, cmd
    return cmd[:head] + cmd[at:]


def _curator_status(root, session: "str | None", *, hook: bool, args=(), **env) -> str:
    """One `rmx curator status` in `session` (as Claude Code sets `CLAUDE_CODE_SESSION_ID` in
    every child of a session): the generated hook form, or an agent's explicit call."""
    if hook:
        assert not args, args
        r = h.run_hook(_curator_hook_cmd(root), root=root, CLAUDE_CODE_SESSION_ID=session,
                       envelope={"session_id": session or "", "prompt": "next step",
                                 "hook_event_name": "UserPromptSubmit", "cwd": "",
                                 "transcript_path": ""}, **env)
    else:
        r = h.run_rmx(["curator", "status", *args], root=root, CLAUDE_CODE_SESSION_ID=session,
                      CLAUDECODE="1", **env)
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout


def test_the_curator_line_is_said_once_per_change_per_session(tmp_path):
    from refmatrix import gmd_curator
    root, proj = _curator_store()
    gmd_curator.write_spool(root, [str(proj / "docs" / f"b476_change_{i}.md") for i in range(3)])

    def status(session: "str | None") -> str:
        return _curator_status(root, session, hook=True)

    assert "curator-queue: 3 " in status("sess-b476a"), "control: no curator line"
    assert status("sess-b476a").strip() == "", "bug-476: an unchanged line said twice"
    assert "curator-queue: 3 " in status("sess-b476b"), "another session never saw the line"
    gmd_curator.write_spool(root, [str(proj / "docs" / "b476_change_3.md")])
    assert "curator-queue: 4 " in status("sess-b476a"), "a changed line was not said"
    assert status("sess-b476a").strip() == "", "bug-476: the changed line said twice"
    assert "curator-queue: 4 " in status(None), "with no session every call prints (1)"
    assert "curator-queue: 4 " in status(None), "with no session every call prints (2)"


def test_an_explicit_in_session_curator_status_always_prints(tmp_path):
    from refmatrix import gmd_curator
    root, proj = _curator_store()
    gmd_curator.write_spool(root, [str(proj / "docs" / f"b904_ask_{i}.md") for i in range(3)])
    assert "curator-queue: 3 " in _curator_status(root, "sess-b904a", hook=True), (
        "control: the hook said no curator line")
    for n in (1, 2):
        out = _curator_status(root, "sess-b904a", hook=False)
        assert "curator-queue: 3 " in out, (
            f"0904-B1: an explicit in-session `rmx curator status` (call {n}, after the hook "
            f"said the line) printed {out!r}")


@pytest.mark.parametrize("source", ["agent", "hook"])
def test_an_in_session_curator_drain_prints_every_entry_it_drains(tmp_path, source):
    """`--drain` under either invocation, in a session whose hook already said the line."""
    from pathlib import Path
    from refmatrix import gmd_curator
    root, proj = _curator_store()
    rels = [f"docs/b904_drain_{i}.md" for i in range(3)]
    gmd_curator.write_spool(root, [str(proj / r) for r in rels])
    assert "curator-queue: 3 " in _curator_status(root, "sess-b904d", hook=True), (
        "control: the hook said no curator line")

    def queued() -> "set[str]":
        return {e["path"] for e in gmd_curator.read_spool(root, max_entries=None)["entries"]}

    before = queued()
    assert len(before) == 3, before
    extra = {"RMX_INVOCATION_SOURCE": "hook"} if source == "hook" else {}
    out = _curator_status(root, "sess-b904d", hook=False, args=["--drain"], **extra)
    drained = sorted(str(Path(p).name) for p in before - queued())
    unprinted = [d for d in drained if d not in out]
    assert not unprinted, (
        f"0904-B1: `status --drain` ({source}) drained {len(drained)} entr(ies), printed none "
        f"of {unprinted}: stdout {out!r}")
    assert all(r in out for r in rels) and not queued(), (
        f"0904-B1: `status --drain` ({source}) did not print and drain all 3: stdout {out!r}, "
        f"left {sorted(queued())}")


# bsd-350 S2 (2026-12-08): a curator line paused by `rmx switch curator off` is not marked said:
# the same session's hook, once the switch is back on, says it (bug-476's once-per-session rule
# must not count a paused call as said).

def test_a_paused_curator_line_is_said_once_the_switch_is_on(tmp_path):
    from refmatrix import gmd_curator
    root, proj = _curator_store()
    gmd_curator.write_spool(root, [str(proj / "docs" / f"s2_said_{i}.md") for i in range(2)])
    rmx_home = tmp_path / "rmxhome"
    rmx_home.mkdir()

    def switch(*args: str) -> None:
        r = h.run_rmx(["switch", "curator", *args], root=root, RMX_HOME=str(rmx_home))
        assert r.returncode == 0, (args, r.stdout[-1000:], r.stderr[-2000:])

    def status() -> str:
        return _curator_status(root, "sess-s2-said", hook=True, RMX_HOME=str(rmx_home))

    switch("off")
    try:
        paused = status()
        assert paused.strip() == "", f"control: the paused hook said the line: {paused!r}"
    finally:
        switch("on")
    back = status()
    assert "curator-queue: 2 " in back, (
        f"bsd-350 S2: the line paused in session sess-s2-said was marked said, so the same "
        f"session's hook printed {back!r} once the switch was on")


# ---- L423 (1): the scan-prompt switch ------------------------------------------------------
#
# 2026-12-01, L423: scan-prompt can be paused so it can be compared with tool-keyed injection
# (POP row 7). `rmx switch scan-prompt off` pauses the generated UserPromptSubmit scan-prompt
# entry: it prints no context block, and the curator line on the same entry is still said.
# Prompt recall and input capture are other entries and are untouched. An explicit
# `rmx scan-prompt` still answers: the switch pauses the hook, not the tool. Like `rmx learn`,
# a store marker and a user-level marker (`--global`, under the rmx home: `RMX_HOME`, else
# `~/.refmatrix`); either one turns it off. Every flip is a dated line in the status, so a
# comparison can tell which prompts ran with it off. Each call gets its own `RMX_HOME` (a global
# flip never reaches a parallel shard) and its own session (no per-session dedupe hides a block).

_SWITCH_FLIP = re.compile(r"last flip: \d{4}-\d\d-\d\dT\S+ (on|off) \((store|global)\)")


def _hook_writes(root) -> dict:
    """What a scan-prompt hook call writes: query.log rows, recall events, capture records
    (bsd-0904 S3: a paused call writes none of them)."""
    caps = sum(h.line_count(f) for f in (root / "injection-capture").glob("capture-*.jsonl"))
    return {"query.log": h.line_count(root / "query.log"),
            "recall-events": h.line_count(root / "recall-events.jsonl"), "capture": caps}


# L600 (the user, 2026-12-08): prompt-time injection paused. `prompt-recall` and `curator` join
# `scan-prompt` in `switches.SWITCHES`, with the same markers, flip log and status. Each pauses
# only its own block, on the GENERATED hook entry AND on the mod's push (the verbs the mod's
# `prompt.submit` calls under a UserPromptSubmit caller): the gate is in the command or verb
# both run, never only in hook text (0930-CF1's class). An explicit command still answers.
# The mod's push is driven here in-process through `verbs.VERBS[...]`, under the caller the
# mod's host sets (`invocation="mod"`, `hook_event="UserPromptSubmit"`); the TypeScript
# `onPromptSubmit` itself is not reached (no harness runs the mod against a Python store).

_SWITCH_NAMES = ("scan-prompt", "prompt-recall", "curator")
# The module's store keeps one curator spool, so the count grows across tests: match any count.
_CURATOR_LINE = re.compile(r"curator-queue: \d+ ")


def _curator_alone(cmd: str) -> str:
    """A generated entry's `rmx curator status` half with the entry's environment prefix (the
    scan-prompt segment on UserPromptSubmit, the PRIMER regeneration on SessionStart, cut)."""
    from refmatrix.hooks import HOOK_ENV
    at = cmd.find("( exec 3>&1; E=$( { rmx curator status")
    assert cmd.startswith(HOOK_ENV) and at > 0, cmd
    return HOOK_ENV + cmd[at:]


def _mod_push(root, prompt: str, session: str) -> "dict[str, str]":
    """What the mod's `prompt.submit` gets back from the three verbs it calls (context.ts), each
    a push: `{block: pushed text}`, and `recall-mode`, the recall's mode (its pack can be empty
    on a fresh store inside the budget, so "not paused" is its on-control; paused is judged on
    the text, bsd-350 M1)."""
    from refmatrix import hooks, verbs
    with verbs.caller(session=session, invocation="mod", hook_event="UserPromptSubmit",
                      in_host=True):
        scan = verbs.VERBS["rmx_scan_prompt"].run(root, {"text": prompt, "session": session})
        rec = verbs.VERBS["rmx_memory_recall"].run(root, {
            "query": prompt, "k": hooks.PROMPT_RECALL_K, "scope": hooks.PROMPT_RECALL_SCOPE,
            "pack": True, "trigger": "prompt", "timeout": hooks.PROMPT_RECALL_TIMEOUT_S})
        cur = verbs.VERBS["rmx_curator"].run(root, {"action": "status"})
    return {"scan-prompt": scan.get("text") or "", "prompt-recall": rec.get("text") or "",
            "recall-mode": str(rec.get("mode")), "curator": cur.get("text") or ""}


def _mod_says(push: "dict[str, str]") -> "dict[str, bool]":
    """Each block's on-signal in a mod push."""
    return {"scan-prompt": "=== context for" in push["scan-prompt"],
            "prompt-recall": push["recall-mode"] != "paused",
            "curator": _CURATOR_LINE.search(push["curator"]) is not None}


@pytest.mark.parametrize("scope", ["store", "global"])
@pytest.mark.parametrize("name", _SWITCH_NAMES)
def test_a_switch_pauses_only_its_own_block(supersede_store, tmp_path, monkeypatch,
                                            _live_logs_untouched_here, name, scope):
    from refmatrix import gmd_curator
    root = supersede_store
    prompt = _SUP["plain"]
    gmd_curator.write_spool(root, [str(root.parent / "docs" / "l423_change.md")])
    scan_cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
    recall_cmd = h.generated_cmd(root, "UserPromptSubmit", "memory recall")
    start_cmd = _curator_alone(h.generated_cmd(root, "SessionStart", "rmx curator status"))
    flag = ["--global"] if scope == "global" else []
    rmx_home = tmp_path / "rmxhome"
    rmx_home.mkdir()
    monkeypatch.setenv("RMX_HOME", str(rmx_home))      # the mod push runs in this process
    calls = iter(range(1000))
    tag = f"{name}-{scope}"         # sessions unique across the module's cases (bug-476 dedupe)

    def hook(cmd: str, event: str = "UserPromptSubmit") -> str:
        r = h.run_hook_bytes(cmd, root=root, RMX_HOME=str(rmx_home), envelope={
            "session_id": f"sess-l600-{tag}-{next(calls)}", "prompt": prompt,
            "hook_event_name": event, "cwd": "", "transcript_path": ""})
        assert r.returncode == 0, r.stderr[-2000:]
        return r.stdout.decode("utf-8")

    def hooks_say() -> "dict[str, bool]":
        scan, start = hook(scan_cmd), hook(start_cmd, "SessionStart")
        return {"scan-prompt": "=== context for" in scan,
                "curator": _CURATOR_LINE.search(scan) is not None,
                "prompt-recall": bool(hook(recall_cmd).strip()),
                "curator@SessionStart": _CURATOR_LINE.search(start) is not None}

    def switch(*args: str) -> str:
        r = h.run_rmx(["switch", name, *args], root=root, RMX_HOME=str(rmx_home))
        assert r.returncode == 0, (args, r.stdout[-1000:], r.stderr[-2000:])
        return r.stdout

    def explicit() -> str:
        """The paused point's explicit command (an agent's call): it still answers."""
        args = {"scan-prompt": ["scan-prompt", "--text", prompt],
                "prompt-recall": ["memory", "recall", prompt, "--pack"],
                "curator": ["curator", "status"]}[name]
        r = h.run_rmx(args, root=root, RMX_HOME=str(rmx_home), CLAUDECODE="1")
        assert r.returncode == 0, r.stderr[-2000:]
        return r.stdout

    own = {"scan-prompt": scan_cmd, "prompt-recall": recall_cmd}.get(name)
    # The module's first recall on a fresh store can come back empty inside the hook's 5 s
    # budget (lane lead-scanswitch-control, 2026-12-01: the [store] case alone); warm it once.
    hook(recall_cmd)
    on = hooks_say()
    assert all(on.values()), f"control: with every switch on a block was missing: {on}"
    mod_on = _mod_says(_mod_push(root, prompt, f"sess-l600-mod-{tag}-{next(calls)}"))
    assert all(mod_on.values()), f"control: the mod push missed a block: {mod_on}"
    if own is not None:
        w0 = _hook_writes(root)
        hook(own)
        w1 = _hook_writes(root)
        assert any(w1[k] > w0[k] for k in w0), f"control: an unpaused {name} wrote {w0} -> {w1}"
    assert "ON" in switch(), "the switch starts on"
    try:
        switch("off", *flag)
        st = switch()
        assert "OFF" in st, f"status after off: {st!r}"
        flip = _SWITCH_FLIP.search(st)
        assert flip and flip.groups() == ("off", scope), f"no dated flip line: {st!r}"
        off = hooks_say()
        paused = {name} | ({"curator@SessionStart"} if name == "curator" else set())
        assert {b for b, said in off.items() if not said} == paused, (
            f"L600: `rmx switch {name} off` ({scope}) left the hooks saying {off}")
        pushed = _mod_push(root, prompt, f"sess-l600-mod-{tag}-{next(calls)}")
        assert pushed[name] == "", (
            f"L600 / 0930-CF1: `rmx switch {name} off` ({scope}) left the mod push its "
            f"{name} text: {pushed[name][:300]!r}")
        mod_off = _mod_says(pushed)
        assert {b for b, said in mod_off.items() if not said and b != name} == set(), (
            f"L600: `rmx switch {name} off` ({scope}) paused another mod block: {mod_off}")
        if own is not None:
            w0 = _hook_writes(root)
            hook(own)
            w1 = _hook_writes(root)
            assert w1 == w0, f"0904-S3: a paused {name} hook call wrote {w0} -> {w1}"
        out = explicit()
        want = {"scan-prompt": "=== context for", "prompt-recall": "# rmx recall",
                "curator": "curator-queue: "}[name]
        assert want in out, f"an explicit `{name}` call was paused too: {out[:400]!r}"
    finally:
        switch("on", *flag)
    st = switch()
    assert "ON" in st and (_SWITCH_FLIP.search(st) or [None, None])[1] == "on", st
    back = hooks_say()
    assert all(back.values()), f"`rmx switch {name} on` did not restore every block: {back}"


# bsd-0904 B2 (L426, 2026-12-01): with the switch off at store scope and `<store>/switches`
# unreadable, the marker walk falls through it (the pause fails open, the entry injects) and the
# report went to stderr, which the generated command sends to /dev/null: no word anywhere while
# the flip log says off. The report lands where the hook keeps it, and `rmx switch scan-prompt`
# status prints it once the marker reads again. Through the GENERATED entry, its redirect
# included.
#
# bsd-0904 confirm (L430, the lead's edit, 2026-12-01): the global scope failed. The log was in
# `<rmx home>/switches/`, the global marker's own directory, so an unreadable global marker took
# the log with it. The log is pinned at `<rmx home>/switch-hook-reports.log`, beside bug-080's
# `learn-switch.log`, outside every marker directory, and the test runs at both scopes.

@pytest.mark.parametrize("scope", ["store", "global"])
@pytest.mark.parametrize("name", _SWITCH_NAMES)
def test_an_unreadable_switch_marker_is_reported_where_the_hook_keeps_it(
        supersede_store, tmp_path, _live_logs_untouched_here, name, scope):
    """L600: every switch, scan-prompt's rule (0904-B2, L430): the entry fails open, the report
    is kept where the hook keeps it and status prints it."""
    import os
    root = supersede_store
    from refmatrix import gmd_curator
    gmd_curator.write_spool(root, [str(root.parent / "docs" / "l600_unreadable.md")])
    scan_cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
    # task 24.6 R8: counted, no longer masked; the report goes where the hook keeps it anyway
    assert "rmx scan-prompt" in scan_cmd and " 2>/dev/null" not in scan_cmd, scan_cmd
    cmd, said_it = {
        "scan-prompt": (scan_cmd, lambda out: "=== context for" in out),
        "curator": (scan_cmd, lambda out: _CURATOR_LINE.search(out) is not None),
        "prompt-recall": (h.generated_cmd(root, "UserPromptSubmit", "memory recall"),
                          lambda out: bool(out.strip())),
    }[name]
    rmx_home = tmp_path / "rmxhome"
    rmx_home.mkdir()
    report = rmx_home / "switch-hook-reports.log"
    sw_dir = (root if scope == "store" else rmx_home) / "switches"
    flag = () if scope == "store" else ("--global",)

    def switch(*args: str) -> str:
        r = h.run_rmx(["switch", name, *args], root=root, RMX_HOME=str(rmx_home))
        assert r.returncode == 0, (args, r.stdout[-1000:], r.stderr[-2000:])
        return r.stdout

    def run(session: str) -> str:
        r = h.run_hook_bytes(cmd, root=root, RMX_HOME=str(rmx_home), envelope={
            "session_id": session, "prompt": _SUP["plain"],
            "hook_event_name": "UserPromptSubmit", "cwd": "", "transcript_path": ""})
        assert r.returncode == 0, r.stderr[-2000:]
        return r.stdout.decode("utf-8")

    run("sess-b904-warm")     # a fresh store's first recall can miss the hook's budget
    switch("off", *flag)
    try:
        assert "OFF" in switch(), f"control: the {scope} marker did not turn the switch off"
        assert sw_dir.is_dir(), f"control: the {scope} marker's directory is not {sw_dir}"
        mode = sw_dir.stat().st_mode & 0o7777
        os.chmod(sw_dir, 0)
        try:
            out = run("sess-b904-unreadable")
        finally:
            os.chmod(sw_dir, mode)
        assert said_it(out), (
            f"the unreadable {name} marker no longer reads as absent (the entry was paused): "
            f"{out[:400]!r}")
        lines = report.read_text(encoding="utf-8").splitlines() if report.exists() else []
        said = [ln for ln in lines if f"switch {name}: " in ln and "UNREADABLE" in ln]
        assert said, (f"0904-B2 ({name}, {scope} scope): the hook's unreadable-marker report "
                      f"reached no surface it keeps: {report} holds {lines!r}")
        st = switch()
        assert "OFF" in st, f"control: the marker reads again, the switch is off: {st!r}"
        assert "UNREADABLE" in st, (
            f"0904-B2 ({name}, {scope} scope): `rmx switch {name}` status does not print the "
            f"hook's report {said[-1]!r}: {st!r}")
    finally:
        switch("on", *flag)


# ---- L432: every switch hint routes to a command that works (PATTERN hint-route-not-followed) --
#
# Written by the lead (L418, L432, 2026-12-01). The switch's `rmx ...` hints are one class table,
# `switches.SWITCH_LINES`. The cases come from `SWITCH_CLASSES`: each reads its line where a user
# meets it (status, the marker file, the refused flip) and runs every `rmx ...` route the line
# names, literally. A class added to the table with no case here fails (`planted-class`).

_SWITCH_ROUTE = re.compile(r"`(rmx [^`]+)`")


def _switch_routes(text: str) -> "list[list[str]]":
    import shlex
    return [shlex.split(m)[1:] for m in _SWITCH_ROUTE.findall(" ".join(text.split()))]


# A pauses line's route, the arguments a user adds to it, and what its answer holds (L600).
_PAUSES_ROUTES = {
    "scan-prompt": (["scan-prompt"], ["--text", _SUP["plain"]], "=== context for"),
    "prompt-recall": (["memory", "recall"], [_SUP["plain"], "--pack"], "# rmx recall"),
    "curator": (["curator", "status"], [], "curator-queue: "),
}


def _follow_pauses_of(name: str):
    def follow(root, rmx_home, _switch):
        from refmatrix import gmd_curator
        gmd_curator.write_spool(root, [str(root.parent / "docs" / "l600_route.md")])

        def switch(*args: str) -> str:
            r = h.run_rmx(["switch", name, *args], root=root, RMX_HOME=str(rmx_home))
            assert r.returncode == 0, (args, r.stdout[-1000:], r.stderr[-2000:])
            return r.stdout
        route, extra, want = _PAUSES_ROUTES[name]
        switch("off")
        try:
            routes = _switch_routes(switch())
            assert route in routes, f"the {name} pauses line names no `rmx {route}`: {routes}"
            for args in routes:
                r = h.run_rmx([*args, *extra], root=root, RMX_HOME=str(rmx_home),
                              CLAUDECODE="1")
                assert r.returncode == 0 and want in r.stdout, (
                    f"L432: `rmx {' '.join(args)}` (the {name} pauses line's route) answered "
                    f"nothing while paused: {r.stdout[:400]!r} {r.stderr[-400:]!r}")
        finally:
            switch("on")
    return follow


def _follow_marker(root, rmx_home, switch):
    switch("off")
    body = (root / "switches" / "scan-prompt.off").read_text(encoding="utf-8")
    routes = _switch_routes(body)
    assert (["switch", "scan-prompt", "off"] in routes
            and ["switch", "scan-prompt", "on"] in routes), f"marker body routes: {body!r}"
    for args in routes:
        r = h.run_rmx(args, root=root, RMX_HOME=str(rmx_home))
        assert r.returncode == 0, (args, r.stderr[-1000:])
        want = r"\bOFF\b" if args[-1] == "off" else r"\bON\b"
        st = switch()
        assert re.search(want, st), f"L432: `rmx {' '.join(args)}` left status {st!r}"


def _follow_flip(root, rmx_home, switch):
    flips = root / "switches" / "flips.jsonl"
    flips.parent.mkdir(parents=True, exist_ok=True)
    if flips.exists():
        flips.unlink()
    flips.mkdir()
    try:
        r = h.run_rmx(["switch", "scan-prompt", "off"], root=root, RMX_HOME=str(rmx_home))
        text = r.stdout + r.stderr
        assert r.returncode != 0, f"control: an unwritable flip log was not refused: {text!r}"
        routes = _switch_routes(text)
        assert ["switch", "scan-prompt"] in routes, f"the refusal names no route: {text!r}"
        for args in routes:
            r2 = h.run_rmx(args, root=root, RMX_HOME=str(rmx_home))
            assert r2.returncode == 0 and re.search(r"\bOFF\b", r2.stdout), (
                f"L432: `rmx {' '.join(args)}` (the refusal's route) did not show what took "
                f"effect: exit {r2.returncode} {r2.stdout[-600:]!r} {r2.stderr[-600:]!r}")
    finally:
        flips.rmdir()


_SWITCH_HINT_CASES = {"pauses-scan-prompt": _follow_pauses_of("scan-prompt"),
                      "pauses-prompt-recall": _follow_pauses_of("prompt-recall"),
                      "pauses-curator": _follow_pauses_of("curator"),
                      "marker-body": _follow_marker, "flip-unrecorded": _follow_flip}


def _switch_classes() -> "list[str]":
    from refmatrix import switches
    return sorted(switches.SWITCH_CLASSES)


@pytest.mark.parametrize("cls", [*_switch_classes(), "planted-class"])
def test_every_switch_hint_works(supersede_store, tmp_path, _live_logs_untouched_here, cls):
    """L432 (PATTERN hint-route-not-followed): one case per `switches.SWITCH_CLASSES` class,
    following every route its line names; `planted-class` proves a class with no case fails."""
    if cls == "planted-class":
        missing = (set(_switch_classes()) | {"planted-class"}) - set(_SWITCH_HINT_CASES)
        assert missing == {"planted-class"}, f"the derivation missed a planted class: {missing}"
        return
    assert cls in _SWITCH_HINT_CASES, (
        f"L432: SWITCH_LINES class {cls!r} has no followed case here")
    root = supersede_store
    rmx_home = tmp_path / "rmxhome"
    rmx_home.mkdir()

    def switch(*args: str) -> str:
        r = h.run_rmx(["switch", "scan-prompt", *args], root=root, RMX_HOME=str(rmx_home))
        assert r.returncode == 0, (args, r.stdout[-1000:], r.stderr[-2000:])
        return r.stdout

    try:
        _SWITCH_HINT_CASES[cls](root, rmx_home, switch)
    finally:
        h.run_rmx(["switch", "scan-prompt", "on"], root=root, RMX_HOME=str(rmx_home))
