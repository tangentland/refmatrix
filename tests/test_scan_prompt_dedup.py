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
# memory entry is replaced by its live successor (chains to the head), dropped when the successor
# is already in the payload; an amended memory carries one `amended by:` line; a cycle delivers
# the original and is counted once (`supersede_cycles` on the call's query.log row, because the
# generated command sends stderr to /dev/null). GMD files with real `rel:` lines through the real
# bridge, a real sandbox daemon, the GENERATED scan-prompt command.

import re  # noqa: E402

from tests import task21_1_support as h  # noqa: E402

_B325 = h.B325_PROMPTS
h.mark_token(*_B325.values())                      # live-log guard (bug-134)
_ENTRY = re.compile(r"^  (?P<name>\S+)  \[(?P<kind>memory|concept)\]")
# A bundle's anchor names an item too: PPR expansion can pick a superseded memory's `#root` node
# as a symbol the prompt never named, and its bundle then shows the superseded memory as current.
_ANCHOR = re.compile(r"^anchor: (?P<name>\S+)  \[(?P<kind>memory|concept)\]")
# The symbol tier's header lists every symbol it builds a bundle for, delivered or cut.
_SYMBOLS = re.compile(r"^# refmatrix context for prompt-mentioned symbols: (?P<names>.+)$")


@pytest.fixture(scope="module")
def b325_scan():
    root, d = h.build_b325_store(embed=False)
    try:
        yield root
    finally:
        h.remove_b325_store(root, d)


@pytest.fixture
def _b325_live_logs_untouched():
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


def _b325_scan(root, case: str):
    """The generated scan-prompt command (without its chained curator leg) on case `case`'s
    prompt: (payload lines, entry and anchor names as rendered, the call's delivered events, the
    call's query.log row, the symbols the tier headers name)."""
    cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
    cmd = cmd[:cmd.find(" ; rmx curator status")]
    before_ev = h.line_count(root / "recall-events.jsonl")
    before_q = h.line_count(root / "query.log")
    r = h.run_hook_bytes(cmd, root=root, envelope={
        "session_id": "sess-b325", "prompt": _B325[case],
        "hook_event_name": "UserPromptSubmit", "cwd": "", "transcript_path": ""})
    assert r.returncode == 0, r.stderr[-2000:]
    lines = r.stdout.decode("utf-8").splitlines()
    names = [m.group("name").removesuffix("#root") for ln in lines
             if (m := _ENTRY.match(ln) or _ANCHOR.match(ln))]
    assert names, f"{case}: scan-prompt delivered no entry: {lines[:40]}"
    evs = [e for e in h.events(root)[before_ev:]
           if e.get("channel") == "scan_prompt" and e.get("stage") == "delivered"]
    rows = [q for q in h.query_rows(root)[before_q:] if q.get("kind") == "scan"]
    assert len(rows) == 1, rows
    symbols = [n.strip().removesuffix("#root") for ln in lines if (m := _SYMBOLS.match(ln))
               for n in m.group("names").split(",")]
    return lines, names, evs, rows[0], symbols


_B325_SCAN_CASES = [
    ("plain", "b325_plain_old", "b325_plain_new", ["b325_plain_old"]),
    ("chain", "b325_chain_1", "b325_chain_3", ["b325_chain_1", "b325_chain_2"]),
    ("dup", "b325_dup_old", "b325_dup_new", ["b325_dup_old"]),
]


@pytest.mark.parametrize("case,retrieved,head,gone", _B325_SCAN_CASES,
                         ids=[c[0] for c in _B325_SCAN_CASES])
def test_b325_scan_prompt_delivers_the_live_successor(b325_scan, _b325_live_logs_untouched,
                                                      case, retrieved, head, gone):
    """bug-325 #fix 1, 2, 4 on scan-prompt: no entry names the superseded memory; its live head
    is ONE entry; a substituted entry's delivered event carries `superseded` = the memory the
    bundle retrieved (`dup`: the head was there on its own, the superseded entry is dropped).
    No symbol header names it either: PPR expansion picks a superseded memory's `#root` node as
    a symbol the prompt never named, and its bundle would show that memory as current."""
    _lines, names, evs, _row, symbols = _b325_scan(b325_scan, case)
    for g in gone:
        assert g not in names, f"{case}: superseded {g} delivered: {names}"
        assert g not in symbols, f"{case}: superseded {g} taken as a symbol: {symbols}"
    assert names.count(head) == 1, f"{case}: head {head} rendered {names.count(head)}x: {names}"
    sub = [e for e in evs if (e.get("name") or "").removesuffix("#root") == head]
    assert len(sub) == 1, f"{case}: delivered events for {head}: {sub}"
    if case == "dup":
        assert sub[0].get("superseded") is None, sub[0]
    else:
        assert sub[0].get("superseded") == retrieved, sub[0]


def test_b325_scan_prompt_names_an_amendment_on_one_line(b325_scan, _b325_live_logs_untouched):
    """bug-325 #fix 3 on scan-prompt: the amended memory's entry is followed by ONE line naming
    its amendment by id."""
    lines, names, _evs, _row, _sym = _b325_scan(b325_scan, "amend")
    at = [i for i, ln in enumerate(lines)
          if (m := _ENTRY.match(ln)) and m.group("name").removesuffix("#root") == "b325_amend_base"]
    assert at, f"amended memory not delivered: {names}"
    for i in at:
        assert lines[i + 1:i + 2] == ["    amended by: b325_amend_note"], lines[i:i + 3]


def test_b325_scan_prompt_cycle_is_counted_once_and_delivers_the_originals(
        b325_scan, _b325_live_logs_untouched):
    """bug-325 #fix 1 on scan-prompt: A supersedes B supersedes A. Both originals are delivered,
    and the call's query.log row counts ONE cycle (the hook's stderr goes to /dev/null)."""
    _lines, names, _evs, row, _sym = _b325_scan(b325_scan, "cycle")
    assert {"b325_cycle_a", "b325_cycle_b"} <= set(names), names
    assert row.get("supersede_cycles") == 1, row
