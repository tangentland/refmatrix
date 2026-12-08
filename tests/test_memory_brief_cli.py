"""`rmx memory brief` and `memory compile` through the CLI: compile scope keys, real-daemon
regressions, GMD output and skip accounting (bug-198, plans 7-10 r1/r4).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 3 round, bug and task files; each
section below the first is headed by the file it came from.

bug-198: `memory brief`'s compile scope gets its own key, distinct from
recall's `scope`.

RED first (ch-bsd 26.6 r2 #m-2-r2, 2026-11-10). The brief action rode
`rmx_memory`'s `scope` parameter for its COMPILE scope (`memory | pattern`)
while recall uses the same parameter for `project | global | both`; the schema
documented neither meaning, and the CLI `memory brief` had no `--scope`, so MCP
could brief the pattern corpus and the CLI could not. One parameter name was
carrying two vocabularies.

Contract (bug-198 Fix column):
  * the brief action takes `compile_scope` (memory | pattern), and recall's
    `scope` no longer reaches the brief op as a compile scope;
  * `rmx memory brief --scope memory|pattern` passes it (and `--compile` plans
    that same scope: one corpus for all four detectors, #rm-one-corpus);
  * the generated MCP schema describes both keys;
  * an invalid value fails loudly, before any daemon call.
"""
from __future__ import annotations

import inspect
import json

import pytest
from click.testing import CliRunner

from refmatrix import consolidate, verbs
from refmatrix import cli as cli_mod
import refmatrix.mcp as mcp
import numpy as np
from refmatrix import brief, terms
from refmatrix.cli import main as cli_main
from refmatrix.store import Store
import importlib.util
import lance
import subprocess
import sys
from pathlib import Path


@pytest.fixture(autouse=True)
def _no_live_cli_log(monkeypatch):
    """The CLI's `_memory_intent` writes into the LIVE cli.log otherwise (the
    sibling fixture in test_brief_surfaces.py)."""
    from refmatrix import telemetry
    monkeypatch.setattr(telemetry, "log_cli_intent", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(telemetry, "log_cli_invocation", lambda *a, **k: None, raising=False)


# ---------------------------------------------------------------- the verb ---

def test_the_memory_verb_has_a_compile_scope_parameter():
    params = inspect.signature(verbs.VERBS["rmx_memory"].fn).parameters
    assert "compile_scope" in params, sorted(params)


@pytest.fixture
def op_calls(tmp_path, monkeypatch):
    """Record what the verb sends to the daemon, with no daemon: the brief
    action's routing is the unit here, not the op."""
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    seen: list = []
    monkeypatch.setattr(verbs, "memory_partition", lambda r, **kw: "proj")
    monkeypatch.setattr(verbs, "require_daemon", lambda r, **kw: {"up": True})

    def _call(r, op, args, **kw):
        seen.append((op, dict(args)))
        return {"briefs": [], "stats": {}, "names": {}}
    monkeypatch.setattr(verbs, "_call", _call)
    return root, seen


def _brief_args(seen) -> dict:
    ops = [a for op, a in seen if op == "memory_brief"]
    assert ops, f"the verb never issued memory_brief: {seen}"
    return ops[-1]


@pytest.mark.parametrize("sc", ["memory", "pattern"])
def test_compile_scope_reaches_the_brief_op(op_calls, sc):
    root, seen = op_calls
    verbs.memory(root, "brief", compile_scope=sc)
    assert _brief_args(seen).get("scope") == sc, seen


@pytest.mark.parametrize("old", ["pattern", "memory", "both", "project"])
def test_brief_refuses_recalls_scope_before_the_daemon(op_calls, old):
    """bug-200 m-1 (ch-bsd bug-197/198 r1, 2026-11-10): the OLD key `scope=pattern` was
    silently ignored and answered from the MEMORY corpus. Recall's `scope` sent with the
    brief action is refused BY NAME, pointing at `compile_scope`, before any daemon call --
    this replaces the bug-198 test that pinned the silent ignore."""
    root, seen = op_calls
    with pytest.raises(verbs.VerbArgsError) as ei:
        verbs.memory(root, "brief", scope=old)
    assert "compile_scope" in str(ei.value), str(ei.value)
    assert "scope" in str(ei.value).replace("compile_scope", ""), str(ei.value)
    assert not seen, f"refused BEFORE any daemon call: {seen}"


def test_the_mcp_tool_refuses_recalls_scope_on_brief(op_calls):
    """The transport path (`Verb.run`, which MCP calls) refuses the old key the same way."""
    root, seen = op_calls
    with pytest.raises(verbs.VerbArgsError) as ei:
        verbs.VERBS["rmx_memory"].run(root, {"action": "brief", "scope": "pattern"})
    assert "compile_scope" in str(ei.value), str(ei.value)
    assert not seen, seen


def test_brief_with_no_scope_and_a_compile_scope_still_runs(op_calls):
    """The refusal is for a non-None `scope` only: `scope=None` (every real caller, plan-24
    task 24.6 included) briefs as before."""
    root, seen = op_calls
    verbs.memory(root, "brief", scope=None, compile_scope="pattern")
    assert _brief_args(seen).get("scope") == "pattern", seen


@pytest.mark.parametrize("bad", ["both", "project", "bogus"])
def test_an_invalid_compile_scope_fails_loudly_before_the_daemon(op_calls, bad):
    root, seen = op_calls
    with pytest.raises(verbs.VerbArgsError) as ei:
        verbs.memory(root, "brief", compile_scope=bad)
    assert "compile_scope" in str(ei.value), str(ei.value)
    assert not [op for op, _ in seen if op == "memory_brief"], seen


def test_the_mcp_tool_rejects_an_invalid_compile_scope(op_calls):
    """The transport path (`Verb.run`, which MCP calls) fails the same way."""
    root, seen = op_calls
    with pytest.raises(verbs.VerbArgsError):
        verbs.VERBS["rmx_memory"].run(root, {"action": "brief", "compile_scope": "both"})
    assert not seen, seen


# -------------------------------------------------------------- the schema ---

def _props() -> dict:
    return mcp.TOOLS["rmx_memory"]["schema"]["properties"]


def test_the_mcp_schema_describes_compile_scope():
    props = _props()
    assert "compile_scope" in props, sorted(props)
    frag = props["compile_scope"]
    text = json.dumps(frag)
    assert "memory" in text and "pattern" in text, frag
    assert frag.get("description"), frag
    assert "brief" in frag["description"], frag


def test_the_mcp_schema_describes_recalls_scope():
    frag = _props()["scope"]
    desc = frag.get("description") or ""
    assert desc, frag
    for word in ("recall", "project", "global", "both"):
        assert word in desc, (word, desc)
    # and it no longer claims (or is silent about) the brief compile scope
    assert "pattern" not in desc, desc


# ----------------------------------------------------------------- the CLI ---

@pytest.fixture
def cli_seen(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    seen: list = []

    def fake_memory(r, action, **kw):
        seen.append({"action": action, **kw})
        return {"briefs": [], "stats": {"skipped": 0, "briefs": 0}}
    monkeypatch.setattr(verbs, "memory", fake_memory)
    return seen


def test_cli_brief_defaults_to_the_memory_compile_scope(cli_seen):
    r = CliRunner().invoke(cli_mod.main, ["memory", "brief", "--json"])
    assert r.exit_code == 0, r.output
    assert cli_seen[-1].get("compile_scope") == consolidate.DEFAULT_SCOPE, cli_seen
    assert "scope" not in cli_seen[-1], cli_seen


def test_cli_brief_scope_pattern_reaches_the_verb_as_compile_scope(cli_seen):
    r = CliRunner().invoke(cli_mod.main, ["memory", "brief", "--scope", "pattern", "--json"])
    assert r.exit_code == 0, r.output
    assert cli_seen[-1].get("compile_scope") == "pattern", cli_seen
    assert "scope" not in cli_seen[-1], cli_seen


# `--compile --scope pattern` end to end: the faked-plan test that lived here (ch-bsd
# bug-197/198 r1 #m-2) is replaced by a real-daemon test in
# `tests/test_memory_compile_scope.py` (bug-200 m-2).


def test_cli_brief_rejects_an_invalid_scope(cli_seen):
    """A click Choice: `both` (recall's vocabulary) is refused BY VALUE. HEAD
    also exits 2, but for `No such option: --scope` — that is not this check."""
    r = CliRunner().invoke(cli_mod.main, ["memory", "brief", "--scope", "both", "--json"])
    assert "No such option" not in r.output, r.output
    assert r.exit_code == 2, r.output
    assert "Invalid value" in r.output and "both" in r.output, r.output
    assert not cli_seen, cli_seen


# ---- folded from test_brief_bsd_r1.py: Regressions for ch-bsd plans-7-10 round 1 (bsd-plan7-10-r1-399d0a3). 

# Skip ONLY when lance is not installed; an installed-but-broken lance fails
# here instead of skipping (ch-bsd r8 #s-4).
if importlib.util.find_spec("lance") is None:
    pytest.skip("lance not installed", allow_module_level=True)
PART = "memory-proj"


@pytest.fixture
def store(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    yield s
    s.close()


# ── #b-1: --gmd crashes on dicts off the wire ──────────────────────────────

def test_render_gmd_accepts_the_dicts_the_daemon_actually_returns():
    """The daemon serialises via `as_dict()`; the verb returns dicts over the
    wire; the CLI handed them straight to render_gmd, which indexed `b.cls`."""
    wire = [{"class": "singleton", "label": "lonely", "finding": "touched once",
             "evidence": [4], "detail": {}, "mtype": "brief/singleton"}]
    out = brief.render_gmd(wire, names={4: "lonely"})
    assert "singleton" in out
    assert "[[lonely]]" in out


def _fake_brief_payload(root, action, **kw):
    """The shape the daemon op actually returns — INCLUDING `names`.

    The first version of this fake omitted `names`, so no wikilink existed in
    the rendered doc and the rich-markup defect below had nothing to eat
    (ch-bsd r3 #b-1-r3). A fake that drops the field under test proves nothing.
    """
    return {"briefs": [{"class": "singleton", "label": "x", "finding": "f",
                        "evidence": [1], "detail": {},
                        "mtype": "brief/singleton"}],
            "names": {"1": "note-one"},
            "stats": {"skipped": 0, "briefs": 1, "partition": "p"}}


def test_cli_gmd_flag_runs_end_to_end(monkeypatch):
    """No test invoked --gmd through the CLI; it died on every real call."""
    from refmatrix import verbs
    monkeypatch.setattr(verbs, "memory", _fake_brief_payload)
    res = CliRunner().invoke(cli_main, ["memory", "brief", "--gmd"])
    assert res.exit_code == 0, res.output + str(res.exception)
    assert "gmd:" in res.output


def test_cli_gmd_output_keeps_its_wikilinks_and_edges(monkeypatch):
    """`console.print` parsed `[[note-one]]` as rich markup and emitted `[]`,
    deleting every link and every `rel:` target — and `tools/gmd/lint.py`
    reported 0 errors on the wreckage because `[[]]` is not a wikilink
    (ch-bsd r3 #b-1-r3). The CONTENT is the assertion, not the exit code."""
    from refmatrix import verbs
    monkeypatch.setattr(verbs, "memory", _fake_brief_payload)
    res = CliRunner().invoke(cli_main, ["memory", "brief", "--gmd"])
    assert res.exit_code == 0, res.output
    assert "[[note-one]]" in res.output, res.output
    assert "rel: evidence-for -> [[note-one]]" in res.output, res.output
    assert "-> []" not in res.output, "rich ate the wikilink"


def test_cli_gmd_output_survives_the_repo_linter_with_its_edges(monkeypatch,
                                                                tmp_path):
    """Lint alone cannot catch this — assert the edges are THERE first."""
    from refmatrix import verbs
    monkeypatch.setattr(verbs, "memory", _fake_brief_payload)
    res = CliRunner().invoke(cli_main, ["memory", "brief", "--gmd"])
    assert res.output.count("rel: evidence-for ->") >= 1
    assert "[[" in res.output and "]]" in res.output


# ── #b-3: the shared stoplist, sixth site ──────────────────────────────────

def test_orphan_concept_drops_stopwords(store):
    """The top brief on the live replica was the word `the`."""
    with store.with_partition(PART):
        junk = store.add_concept("the")
        real = store.add_concept("fast-exit")
        for i in range(6):
            m = store.add_memory(f"m{i}", "body", mtype="project")
            store.link("mentions", junk, m)
            store.link("mentions", real, m)
        labels = [b.label for b in brief.orphan_concept(store, min_mentions=3)]
    assert "the" not in [l.lower() for l in labels], labels
    assert any("fast" in l for l in labels), labels


def test_brief_uses_the_shared_stoplist_by_identity():
    """One definition, imported — the whole point of the module docstring."""
    assert brief.STOPWORDS is terms.STOPWORDS


def test_orphan_concept_drops_memory_id_shaped_names(store):
    """`project_daemon_sigabrt_diagnosed` surfaced as a 'concept'."""
    with store.with_partition(PART):
        c = store.add_concept("project_daemon_sigabrt_diagnosed")
        for i in range(5):
            m = store.add_memory(f"n{i}", "body", mtype="project")
            store.link("mentions", c, m)
        labels = [b.label for b in brief.orphan_concept(store, min_mentions=3)]
    assert labels == [], labels


# ── #b-4: saved briefs re-enter the corpus ─────────────────────────────────

def test_saved_briefs_are_excluded_from_the_next_run(store):
    with store.with_partition(PART):
        c = store.add_concept("orphan_term")
        for i in range(5):
            m = store.add_memory(f"k{i}", "about orphan_term", mtype="project")
            store.link("mentions", c, m)
        before = brief.compile_briefs(store, min_mentions=3)["stats"]["memories"]
        # simulate --save writing its own output back
        store.add_memory("brief-orphan-concept-orphan_term", "finding",
                         mtype="brief/orphan-concept")
        after = brief.compile_briefs(store, min_mentions=3)["stats"]["memories"]
    assert after == before, "a saved brief re-entered its own corpus"


def test_brief_mtypes_are_in_the_exclusion_set():
    assert any("brief" in p for p in brief.EXCLUDE_MTYPES), brief.EXCLUDE_MTYPES


# ── #b-5: the GMD round trip — removed with its direction ──────────────────
#
# The three `parse_gmd` tests that lived here went with `brief.parse_gmd` and
# `_parse_evidence` (T0.5 R5.2, ruling O2): no production path read the index
# back, so the brief index is one-directional, store -> GMD. Evidence is still
# pinned where it is written: test_brief_gmd.py's unresolved-evidence carriers.


# ── #m-17: an unrecognised class must not be silent ────────────────────────

def test_an_unknown_brief_class_is_reported_not_silently_empty(store):
    with pytest.raises(ValueError) as e:
        brief.compile_briefs(store, classes=["bogus-class"])
    assert "bogus-class" in str(e.value)


# ── #b-2: contradicted must fire on the endpoints real data has ────────────

def test_contradicted_fires_on_concept_anchor_endpoints(store):
    """On the live replica 54 of 59 `contradicts` endpoints are CONCEPT nodes
    (GMD `#anchor` ids), not memory rows — so the class scored 0 on 41 pairs
    and the CLI blamed 'unresolvable ids' (ch-bsd r1 #b-2)."""
    with store.with_partition(PART):
        a = store.add_concept("adr-0042#old-spec")
        b = store.add_concept("adr-0087#zone-class")
        store.link("contradicts", a, b)
        out = brief.contradicted(store)
    assert len(out) == 1, out
    assert sorted(out[0].evidence) == sorted([a, b])


def test_contradicted_still_honours_supersedes_on_concept_endpoints(store):
    with store.with_partition(PART):
        a = store.add_concept("adr-0042#old-spec")
        b = store.add_concept("adr-0087#zone-class")
        store.link("contradicts", a, b)
        store.add_linkage_type("supersedes")
        store.link("supersedes", b, a)
        assert brief.contradicted(store) == []


def test_contradicted_reports_a_real_skip_reason_not_a_wrong_one(store):
    """An endpoint in neither the memory set nor the entity table is the only
    thing that should count as a skip."""
    with store.with_partition(PART):
        a = store.add_concept("x#one")
        b = store.add_concept("y#two")
        store.link("contradicts", a, b)
        out, skipped, why = brief.contradicted(store, count_skips=True)
    assert skipped == 0, "a resolvable concept pair must not be counted a skip"
    assert len(out) == 1
    assert why == {}, why


# ── #s-15: corroboration must use the AUTHORING clock, not the ingest clock ──

def test_corroborated_prefers_the_authored_date_over_the_ingest_date(store):
    """`memory_dates` read `entities.created_at` — the day the BRIDGE ingested
    the file. On the live replica 74 of 236 rows share one bridge run, and a
    `reingest --force` (routine here) collapses every memory onto one day and
    silences the class permanently with no counter that moves (ch-bsd r1 #s-15).
    The authored date is in each memory's `metadata.created` and was ignored."""
    with store.with_partition(PART):
        ids = {}
        for i, day in enumerate(["2026-06-01", "2026-07-02", "2026-08-03"]):
            ids[f"a{i}"] = store.add_memory(
                f"a{i}", "body", mtype="project", metadata={"created": day})
        # every row shares ONE ingest timestamp, as after a re-derive
        dates = brief.memory_dates(store, ids.values())
    days = {brief._day(v) for v in dates.values()}
    assert len(days) == 3, (
        f"authored dates collapsed to {len(days)} day(s) — the ingest clock won")


def test_corroborated_falls_back_to_created_at_when_unauthored(store):
    with store.with_partition(PART):
        eid = store.add_memory("plain", "body", mtype="project")
        dates = brief.memory_dates(store, [eid])
    assert dates[eid] > 0


# ── #b-2-r2: workflow-authored contradicts edges are a convention ──────────

@pytest.mark.parametrize("a_name,b_name", [
    ("bsd-plan3-verbs-parity-8ba4799#bs-1", "tdd-governance"),
    # task 35.3 R8 (Q305, D4): the record nodes, namespaced by their subdirectory
    ("pop/queue/6c#6c", "adr-0087#zone-class"),
    ("pop/releases/0.94.0#0.94.0", "adr-0087#zone-class"),
    ("bullshit/findings/i1g-early-b1#i1g-early-b1", "adr-0087#zone-class"),
])
def test_contradicted_excludes_workflow_authored_citation_edges(store, a_name, b_name):
    """45 of 47 emitted on the live replica were ch-bsd's OWN
    `rel: contradicts -> [[rule]]` lines — a ledger citation convention, not a
    corpus disagreement (ch-bsd r2 #b-2-r2). Same principle as
    feedback_operational_content_not_in_graph: process artifacts are not
    knowledge. Task 35.3 (R8): a POP, release or finding record (`pop/…`,
    `bullshit/…`) is workflow-authored too, and its skip counts as one."""
    with store.with_partition(PART):
        a = store.add_concept(a_name)
        b = store.add_concept(b_name)
        store.link("contradicts", a, b)
        out, skipped, why = brief.contradicted(store, count_skips=True)
    assert out == []
    assert (skipped, why) == (1, {"workflow_authored": 1}), (skipped, why)


@pytest.mark.parametrize("a_name", [
    "adr-0042#old-spec",
    # task 35.3 G3: the record namespaces match with their `/`, so a corpus name that only
    # begins like one is still reported (mutant 12)
    "popcorn-notes#x",
    "bullshitless-notes#x",
])
def test_contradicted_keeps_a_genuine_corpus_disagreement(store, a_name):
    with store.with_partition(PART):
        a = store.add_concept(a_name)
        b = store.add_concept("adr-0087#zone-class")
        store.link("contradicts", a, b)
        assert len(brief.contradicted(store)) == 1


def test_endpoint_fallthrough_still_honours_mtype_exclusion(store):
    """`_endpoint`'s docstring said mtype exclusions 'still apply'; the
    get_entity_by_id fallthrough bypassed them for rows excluded by mtype but
    not by the name regex (ch-bsd r2 #b-2-r2c)."""
    with store.with_partition(PART):
        keep = store.add_memory("real-note", "x", mtype="project")
        skip = store.add_memory("savestate_abc123", "x", mtype="session/digest")
        store.link("contradicts", keep, skip)
        out, skipped, why = brief.contradicted(store, count_skips=True)
    assert out == [], "an mtype-excluded row reached the class"
    assert skipped == 1
    assert why.get("unresolvable_or_mtype") == 1, why


def test_contradicted_finding_does_not_claim_both_sides_are_memories(store):
    """The line read 'two memories contradict' over two concept anchors."""
    with store.with_partition(PART):
        a = store.add_concept("adr-0042#old-spec")
        b = store.add_concept("adr-0087#zone-class")
        store.link("contradicts", a, b)
        out = brief.contradicted(store)
    assert "memories" not in out[0].finding, out[0].finding


# ---- folded from test_plan7_10_remedy_r4.py: ch-bsd r4 remedy — plans 7-10, round 4 (report 2026-09-16-0142). 

# Skip ONLY when lance is not installed; an installed-but-broken lance fails
# here instead of skipping (ch-bsd r8 #s-4).
if importlib.util.find_spec("lance") is None:
    pytest.skip("lance not installed", allow_module_level=True)

REPO = Path(__file__).resolve().parents[1]


# ── #b-1-r4: render_gmd(stats=) had no production caller ───────────────────

def _fake_brief_payload_plan7_10_remedy_r4(root, action, **kw):
    """The daemon's real shape, INCLUDING `stats.memories`.

    The r3 fake omitted `names` and the rich-markup defect had nothing to eat.
    This one carries the COUNT, because the fake that drops the field under
    test proves nothing — the same lesson, one field over (ch-bsd r4 #b-1-r4).
    """
    return {"briefs": [{"class": "singleton", "label": "x", "finding": "f",
                        "evidence": [1], "detail": {},
                        "mtype": "brief/singleton"}],
            "names": {"1": "note-one"},
            "stats": {"skipped": 0, "briefs": 1, "partition": "p",
                      "memories": 5}}


def test_cli_gmd_headline_carries_the_memory_count(monkeypatch):
    """`--json` said 243 and `--gmd` said "an unrecorded number of" — on the
    same store, in the same command. The GMD one is the surface that becomes a
    node in the graph (ch-bsd r4 #b-1-r4)."""
    from refmatrix import verbs
    monkeypatch.setattr(verbs, "memory", _fake_brief_payload_plan7_10_remedy_r4)
    res = CliRunner().invoke(cli_main, ["memory", "brief", "--gmd"])
    assert res.exit_code == 0, res.output + str(res.exception)
    assert "over 5 memories" in res.output, res.output
    assert "an unrecorded number of" not in res.output, res.output


def test_gmd_fallback_still_fires_when_the_count_is_genuinely_absent():
    """The honest-fallback string is not deleted — it is restored to meaning
    what it says. It must fire when, and only when, the count is unknown."""
    wire = [{"class": "singleton", "label": "x", "finding": "f",
             "evidence": [1], "detail": {}, "mtype": "brief/singleton"}]
    out = brief.render_gmd(wire, names={1: "note-one"}, stats={})
    assert "an unrecorded number of memories" in out


# ── #b-2-r4: the fixing commit deleted a graph node ────────────────────────


def test_linter_reports_an_unbalanced_fence(tmp_path):
    """r3: "a linter that only reports malformed constructs cannot report
    absent ones". An odd fence count is the one-line assertion that would have
    caught #b-2-r4, so the linter now makes it (#b-2-r4)."""
    doc = tmp_path / "broken.md"
    doc.write_text(
        '---\ngmd: "0.1"\nid: broken\ntitle: "Broken"\ntags: [t]\n---\n\n'
        '# Broken {#root}\n\n```\nfenced\n```\n\n```\n\n'
        '## Swallowed {#swallowed}\n\ntext\n')
    out = subprocess.run(
        [sys.executable, str(REPO / "tools" / "gmd" / "lint.py"), str(doc)],
        capture_output=True, text=True)
    assert out.returncode != 0, out.stdout + out.stderr
    assert "fence" in (out.stdout + out.stderr).lower(), out.stdout + out.stderr


# ── #s-1-r4: the `memory compile --out -` sibling has no CLI test at all ───

def test_cli_memory_compile_out_dash_keeps_its_wikilinks(tmp_path, monkeypatch):
    """The brief site got the `click.echo` fix AND three assertions; the
    compile sibling got the fix and nothing. Reverting it to `console.print`
    left 95 tests green (mutation M2, ch-bsd r4 #s-1-r4).

    Task 26.6 r1 remedy `#rm-real-fallback` (ch-bsd 26.6 r1 #m-2, 2026-11-10):
    this ran on `_store` -> `object()` with `compile_memories` / `apply_plan`
    patched, so `run_compile` hit AttributeError on `stamp_derive` and passed
    THROUGH the `stamp_error` branch; its `daemon_mod.ping` patch was dead (the
    CLI no longer pings). It now drives the daemon-down fallback on a REAL
    throwaway store: subjects written, the stamp recorded, no "NOT recorded"
    line, and the `--out -` wikilinks intact."""
    import tempfile

    from refmatrix import daemon as daemon_mod
    from refmatrix import discovery
    from tests.test_memory_compile_scope import P, _seed_scopes

    base = Path(tempfile.mkdtemp(prefix="r266f-"))
    root = base / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    part = discovery.store_name(root)
    try:
        _seed_scopes(s, part)
    finally:
        s.close()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    try:
        assert not daemon_mod.ping(root, retries=0), "control: the daemon must be DOWN"
        res = CliRunner().invoke(
            cli_main, ["memory", "compile", "--apply", "--out", "-", *P])
        out = res.output + (getattr(res, "stderr", "") or "")
        assert res.exit_code == 0, out + str(res.exception)
        assert "compiling in-process" in out, out
        assert "NOT recorded" not in out, out
        assert "[[m_ops_a]]" in out, out
        assert "rel: catalogs -> [[m_ops_b]]" in out, out
        assert "-> []" not in out, "rich ate the wikilink"
        s = Store(root)
        try:
            with s.with_partition(part):
                st = s.derive_status()["memory_compile"]
                subs = {x["name"] for x in s.list_subjects()}
        finally:
            s.close()
        assert {"subject_daemon_ops", "subject_jetsam"} <= subs, subs
        assert st["stamped"] is True and st["needs_compile"] is False, st
    finally:
        import shutil
        shutil.rmtree(base, ignore_errors=True)


# ── #s-2-r4: skipped_by does not cover the detector that skips ─────────────

def test_skipped_by_accounts_for_every_skip(store):
    """`sum(skipped_by.values()) == skipped` is the whole point of the
    breakdown and nothing asserted it. When `singleton` skipped, the CLI
    printed a literal `(?)` — the fourth wording of that sentence and the
    first that does not attempt an explanation (#s-2-r4)."""
    with store.with_partition(PART):
        store.add_memory("kept", "a daemon note", mtype="project")
        plan = {"clusters": [], "crosscutting": [],
                "unclustered": ["kept", "vanished-one", "vanished-two"],
                "stats": {"partition": PART}, "params": {}}
        res = brief.compile_briefs(
            store, classes=["singleton"], plan=plan)
    stats = res["stats"]
    assert stats["skipped"] == 2, stats
    assert sum(stats["skipped_by"].values()) == stats["skipped"], stats


def test_cli_never_prints_a_bare_question_mark_for_skips(monkeypatch):
    """What the user saw: `2 row(s) skipped (?) — counted, not dropped`."""
    from refmatrix import verbs

    def _payload(root, action, **kw):
        return {"briefs": [], "names": {},
                "stats": {"skipped": 2, "briefs": 0, "partition": "p",
                          "memories": 3,
                          "skipped_by": {"singleton_unresolved": 2}}}

    monkeypatch.setattr(verbs, "memory", _payload)
    res = CliRunner().invoke(cli_main, ["memory", "brief"])
    assert res.exit_code == 0, res.output + str(res.exception)
    assert "(?)" not in res.output, res.output
    assert "singleton_unresolved=2" in res.output, res.output


# ── #s-3-r4: the bucket carrying 51/51 of real drops has no assertion ──────

def test_workflow_authored_bucket_counts_what_it_drops(store):
    """On the live replica this bucket is 51 of 51 skips and the suite could
    delete it green (mutation M3). The two assertions that existed covered the
    bucket that is always ZERO in production (#s-3-r4)."""
    with store.with_partition(PART):
        a = store.add_concept("bsd-pattern-partial-bound#cause")
        b = store.add_concept("adr-0087#zone-class")
        store.link("contradicts", a, b)
        _, skipped, why = brief.contradicted(store, count_skips=True)
    assert skipped == 1, why
    assert why == {"workflow_authored": 1}, why


def test_operational_bucket_counts_what_it_drops(store):
    """The sibling bucket, same shape. Both were deletable with a green
    suite; neither is now (#s-3-r4)."""
    op_name = "session-2026-09-16"
    assert brief.OPERATIONAL_RE.match(op_name), "fixture must hit the bucket"
    with store.with_partition(PART):
        a = store.add_concept(op_name)
        b = store.add_concept("adr-0087#zone-class")
        store.link("contradicts", a, b)
        _, skipped, why = brief.contradicted(store, count_skips=True)
    assert skipped == 1, why
    assert why == {"operational": 1}, why


# ── #m-4-r4: inspect.getsource makes the suite non-hermetic ────────────────
