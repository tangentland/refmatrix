"""Tests for `rmx context`."""
from __future__ import annotations

import json

import pytest

from refmatrix.context import (
    LINKAGE_LABELS,
    build_context,
    render_json,
    render_text,
)
from refmatrix.store import Store


@pytest.fixture
def filled(tmp_path):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    parser = s.add_concept("parser", description="anything that turns text into structure")
    foo = s.upsert_entity(kind="code", name="src/foo.py", path="/p/foo.py",
                          tldr="dispatch + parse")
    bar = s.upsert_entity(kind="code", name="src/bar.py", path="/p/bar.py",
                          tldr="caller of parser")
    readme = s.upsert_entity(kind="doc", name="README.md", path="/p/README.md",
                             tldr="overview")
    s.link("defines", parser, foo)
    s.link("called_by", parser, bar)
    s.weighted_link("mentions", parser, readme, weight=3.0)
    s.weighted_link("mentions", parser, foo, weight=1.0)
    yield s, dict(parser=parser, foo=foo, bar=bar, readme=readme)
    s.close()


def test_build_context_groups_by_linkage(filled):
    s, ids = filled
    b = build_context(s, "parser")
    assert b.anchor is not None
    assert b.anchor.kind == "concept"
    # we should see at least defines, called_by, mentions
    assert "defines" in b.groups
    assert "called_by" in b.groups
    assert "mentions" in b.groups
    # mentions is weighted; readme (w=3) should rank above foo (w=1)
    mentions_names = [e.entity.name for e in b.groups["mentions"]]
    assert mentions_names[0] == "README.md"


def test_build_context_returns_empty_for_unknown_symbol(filled):
    s, _ = filled
    b = build_context(s, "no-such-thing")
    assert b.anchor is None
    assert b.groups == {}


def test_build_context_respects_linkage_filter(filled):
    s, _ = filled
    b = build_context(s, "parser", linkages=["defines"])
    assert list(b.groups.keys()) == ["defines"]


def test_build_context_respects_max_entities(filled):
    s, _ = filled
    b = build_context(s, "parser", max_entities=2)
    assert b.total_entities() == 2
    assert b.truncated is True


def test_build_context_respects_token_budget(filled):
    s, _ = filled
    # Tiny budget — header alone may consume it. We expect truncation.
    b = build_context(s, "parser", max_tokens=10)
    assert b.truncated is True


def test_render_text_includes_labels_and_tldr(filled):
    s, _ = filled
    out = render_text(build_context(s, "parser"))
    assert "context for `parser`" in out
    assert LINKAGE_LABELS["defines"] in out
    assert "dispatch + parse" in out


def test_render_json_is_parseable_and_well_shaped(filled):
    s, _ = filled
    raw = render_json(build_context(s, "parser"))
    data = json.loads(raw)
    assert data["ref"] == "parser"
    assert data["anchor"]["kind"] == "concept"
    assert "groups" in data and isinstance(data["groups"], dict)
    assert all(
        all(set(item) >= {"name", "kind", "tldr", "linkage"} for item in entries)
        for entries in data["groups"].values()
    )
    assert "estimated_tokens" in data


def test_static_edge_group_carries_completeness_note(filled):
    """`called_by`/`calls` are static-extraction — the renderer must flag them
    as a lower bound, never a census (cliquedb bug #5fcfecd3862a, asks #2+#3)."""
    s, _ = filled
    out = render_text(build_context(s, "parser"))
    assert "completeness: static-extraction only" in out
    assert "lower bound, not a census" in out
    # Non-SQL anchor → general dynamic-dispatch wording, not the SQL variant.
    assert "dynamic-dispatch call sites" in out
    # The note attaches to the static-edge group, not to `mentions`.
    lines = out.splitlines()
    note_idx = next(i for i, ln in enumerate(lines) if "completeness:" in ln)
    header = next(lines[j] for j in range(note_idx, -1, -1) if "(" in lines[j]
                  and lines[j].endswith("):"))
    assert "called_by" in header


def test_completeness_note_sql_variant_calls_out_dynamic_sql(tmp_path):
    """SQL anchor → the note names dynamic SQL (`EXECUTE format`) explicitly."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    fn = s.add_concept("facet_key", description="clique key builder")
    caller = s.upsert_entity(kind="code", name="resolve_predicate",
                             path="/p/sql/D1_facade_verbs.sql", tldr="verb")
    s.link("calls", fn, caller)
    out = render_text(build_context(s, "facet_key"))
    assert "dynamic SQL (`EXECUTE format(...)`)" in out
    assert "not resolved" in out
    s.close()


def test_group_notes_surfaced_in_json(filled):
    s, _ = filled
    data = json.loads(render_json(build_context(s, "parser")))
    assert "group_notes" in data
    assert "called_by" in data["group_notes"]
    assert "static-extraction only" in data["group_notes"]["called_by"]
    # `mentions` is not a static-edge group → no note.
    assert "mentions" not in data["group_notes"]


def test_entity_anchored_context_pulls_concepts_and_siblings(filled):
    s, ids = filled
    # anchor on the foo file (an entity, not a concept)
    b = build_context(s, "src/foo.py")
    assert b.anchor is not None
    assert b.anchor.kind == "code"
    # We expect to see the parser concept in the bundle (foo is `defines` parser)
    flat_names = {
        entry.entity.name for entries in b.groups.values() for entry in entries
    }
    assert "parser" in flat_names


def test_build_context_inlines_memory_body_for_bare_slug(tmp_path):
    """A slug that exists as BOTH a concept and a same-named memory anchors on
    the concept (concept-first resolution) but must still surface the memory
    body — `rmx context <slug>` should return content, not just a graph stub."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    s.add_concept("widget_notes", description="concept stub for the slug")
    s.add_memory(
        name="widget_notes",
        content="# Widget notes\n\nThe frobnicator must be primed first.",
        mtype="project",
    )
    b = build_context(s, "widget_notes")
    assert b.anchor is not None
    # concept-first resolution: anchor is the concept node...
    assert b.anchor.kind == "concept"
    # ...but the memory body is enriched onto the bundle.
    assert b.anchor_body is not None
    assert "frobnicator must be primed" in b.anchor_body
    assert "--- body ---" in render_text(b)
    s.close()


def test_kwic_line_whole_line_and_expand():
    from refmatrix.kwic import kwic_line
    body = "intro\nThe FOV wedge here\ntrailing\nmore"
    # default: just the whole matched line, term marked
    assert kwic_line(body, "fov wedge") == "The «FOV» wedge here"
    # expand=1: one context line each side
    assert kwic_line(body, "fov wedge", expand=1).splitlines() == [
        "intro", "The «FOV» wedge here", "trailing",
    ]
    # no hit → empty
    assert kwic_line(body, "absent") == ""


def test_build_context_content_fusion_surfaces_phrase_matches(tmp_path):
    """A natural-language phrase whose terms were never co-mentioned on one
    node has no graph anchor — content-ranked fusion (BM25 over `mentions`)
    must still surface the entities whose bodies contain the terms, ranked,
    under a `content` group."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    # weak anchor: the concept the phrase canonicalizes to, with NO edges
    s.add_concept("fov_wedge")
    fov = s.add_concept("fov")
    wedge = s.add_concept("wedge")
    cam = s.add_concept("camera")
    f1 = s.upsert_entity(kind="code", name="src/region_detection.py",
                         tldr="convert each camera FOV wedge to a polygon")
    f3 = s.upsert_entity(kind="doc", name="docs/spatial.md",
                         tldr="The FOV wedge as calibration primitive")
    f4 = s.upsert_entity(kind="doc", name="docs/unrelated.md",
                         tldr="camera mounting guide")
    for c, ent, w in [(fov, f1, 3.0), (wedge, f1, 2.0),
                      (fov, f3, 2.0), (wedge, f3, 3.0), (cam, f4, 5.0)]:
        s.weighted_link("mentions", c, ent, weight=w)
    s.flush_fragments()

    b = build_context(s, "fov wedge", max_entities=10)
    assert "content" in b.groups
    names = [e.entity.name for e in b.groups["content"]]
    # both-term docs surface; the camera-only doc does not
    assert "src/region_detection.py" in names
    assert "docs/spatial.md" in names
    assert "docs/unrelated.md" not in names
    # content hits carry KWIC snippets
    assert any(e.snippet for e in b.groups["content"])
    s.close()


def test_build_context_truncates_long_anchor_body_to_budget(tmp_path):
    """A long memory body must not swallow the whole bundle — it's capped to a
    fraction of max_tokens so the scan-prompt hook's small per-concept budget
    still leaves room for the graph view."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    s.add_concept("big_note", description="stub")
    s.add_memory(name="big_note", content="lorem ipsum " * 1000, mtype="project")
    b = build_context(s, "big_note", max_tokens=600)
    assert b.anchor_body is not None
    assert "body truncated to fit budget" in b.anchor_body
    s.close()


# --- bug-549/550/551 (fix-549g): one direction table, a non-code hit's file, a section's
# inbound edges. Real Store rows through build_context / render_text; nothing patched. ---


def _sections(text: str) -> "dict[str, str]":
    """Group label -> the lines under it, from `render_text` output."""
    out: dict[str, list[str]] = {}
    cur = None
    for ln in text.splitlines():
        if ln.endswith("):") and not ln.startswith(" "):
            cur = ln
            out[cur] = []
        elif cur is not None:
            out[cur].append(ln)
    return {k: "\n".join(v) for k, v in out.items()}


def _call_graph(tmp_path):
    """`target` has 2 callers and 1 callee, stored as the ingest passes write it:
    caller_entity --calls--> callee_concept, then `derive_called_by`."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ents, cons = {}, {}
    for n in ("target", "alpha_caller", "beta_caller", "gamma_callee"):
        ents[n] = s.upsert_entity("code", f"mod.py::{n}", path="/mod.py", tldr=f"def {n}")
        cons[n] = s.upsert_entity("concept", n)
    items = [("defines", cons[n], ents[n], 1.0) for n in ents]
    items += [("calls", cons["target"], ents["alpha_caller"], 1.0),
              ("calls", cons["target"], ents["beta_caller"], 1.0),
              ("calls", cons["gamma_callee"], ents["target"], 1.0)]
    s.bulk_link(items)
    s.derive_called_by()
    return s


@pytest.mark.parametrize("ref", ["target", "code:mod.py::target"],
                         ids=["concept-anchor", "entity-anchor"])
def test_context_direction_labels_read_from_the_anchor(tmp_path, ref):
    """bug-549: `CALLS` lists what the anchor calls and `CALLED BY` what calls it, for a
    concept anchor as for an entity anchor."""
    s = _call_graph(tmp_path)
    sections = _sections(render_text(build_context(s, ref, grep_backstop=False)))
    called_by = next(v for k, v in sections.items() if k.startswith("CALLED BY"))
    calls = next(v for k, v in sections.items() if k.startswith("CALLS"))
    assert "alpha_caller" in called_by and "beta_caller" in called_by
    assert "gamma_callee" not in called_by
    assert "gamma_callee" in calls
    assert "alpha_caller" not in calls and "beta_caller" not in calls
    s.close()


def test_markdown_content_hit_prints_its_path_and_line(tmp_path):
    """bug-550: a doc content hit carries its file (and its line when known) in the
    rendered prose, as a code hit does."""
    md = tmp_path / "notes.md"
    md.write_text("# Notes\n\nintro\n\nThe zephyr gasket seals the manifold.\n")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ent = s.upsert_entity(kind="doc", name="notes.md", path=str(md),
                          tldr="The zephyr gasket seals the manifold.")
    z = s.add_concept("zephyr")
    g = s.add_concept("gasket")
    s.weighted_link("mentions", z, ent, weight=3.0)
    s.weighted_link("mentions", g, ent, weight=3.0)
    s.flush_fragments()
    b = build_context(s, "zephyr gasket", max_entities=10, grep_backstop=False)
    hits = [e for e in b.groups.get("content", []) if e.entity.name == "notes.md"]
    assert hits, "the doc is a content hit"
    entry_text = render_text(b).split("CONTENT MATCH (content):", 1)[1]
    assert str(md) in entry_text
    s.close()


def test_section_anchor_lists_the_typed_edges_into_it(tmp_path):
    """bug-551: `doc#section` returns the `rel: implements` / `depends-on` edges other docs
    point at it, not only its own `part-of` edge."""
    from refmatrix.ingest_gmd import ingest_gmd_paths
    s = Store(tmp_path / ".refmatrix")
    s.init()
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "plan.md").write_text(
        '---\ngmd: "0.1"\nid: plan-x\ntitle: "Plan"\ntags: [t]\n---\n\n'
        "# Plan {#root}\n\n## Queue {#queue}\n\nThe queue text.\n")
    (docs / "impl.md").write_text(
        '---\ngmd: "0.1"\nid: impl-y\ntitle: "Impl"\ntags: [t]\n---\n\n'
        "# Impl {#root}\n\n## Work {#work}\n\n"
        "rel: implements -> [[plan-x#queue]]\nrel: depends-on -> [[plan-x#queue]]\n")
    ingest_gmd_paths(s, [docs / "plan.md", docs / "impl.md"])
    for fuse in (False, True):
        b = build_context(s, "plan-x#queue", fuse=fuse, grep_backstop=False)
        for verb in ("implements", "depends-on"):
            assert [e.entity.name for e in b.groups.get(verb, [])] == ["impl-y#work"], (
                fuse, verb)
    s.close()


@pytest.mark.parametrize("name,kind", [("tern colony", "concept"), ("tern\tnote", "memory")],
                         ids=["concept-space", "memory-tab"])
def test_rmx_context_resolves_the_percent_encoded_id_a_scan_row_prints(name, kind):
    """Task 24.6 A1 (6): an S row (and the scan's `+N more: rmx context <id>` line) prints an
    entity's name with its whitespace percent-encoded, so the row stays one token
    (`context._row_id`). `rmx context <that id>`, through the CLI, resolves the entity: the
    anchor is the named entity, not a content-ranked grep over the encoded string."""
    import shutil
    import rmx_sandbox
    from pathlib import Path
    from refmatrix.context import _row_id
    from tests import task21_1_support as h
    base = Path(rmx_sandbox.short_root("enc.")).resolve()
    try:
        root = base / "proj" / ".refmatrix"
        s = Store(root)
        s.init()
        try:
            c = s.add_concept("tern colony")
            m = s.add_memory(name="tern\tnote", content="the tern colony counts its nests",
                             mtype="feedback")
            s.link("mentions", c, m)
            s.flush_fragments()
        finally:
            s.close()
        rid = _row_id(name)
        assert rid != name and not any(ch.isspace() for ch in rid), f"fixture: {rid!r}"
        r = h.run_rmx(["context", rid, "--format", "json"], root=root)
        assert r.returncode == 0, r.stderr[-1500:]
        out = json.loads(r.stdout)
        assert out["anchor"] is not None and (out["anchor"]["name"], out["anchor"]["kind"]) == (
            name, kind), f"`rmx context {rid}` did not resolve {name!r}: {r.stdout[:600]}"
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_every_row_id_escape_decodes_back():
    """Task 24.6 A3 (2): `_row_id`'s escape and `row_id_decode` read ONE table
    (`context.ROW_ID_ESCAPED`). Every character in it is escaped (the id holds none of them but
    the escape's own `%`) and decodes back exactly, U+2028 included; the table holds every
    whitespace character (`str.isspace`, what `\\s` matched before the table); a name with no
    escaped character is its own id; an escape of a character outside the table is left as
    written. Planted: a decoder that read its own narrower list (the A1 regex) loses U+2028."""
    import re as _re
    from refmatrix.context import ROW_ID_ESCAPED, _row_id, row_id_decode
    spaces = {chr(i) for i in range(0x110000) if chr(i).isspace()}
    assert spaces <= ROW_ID_ESCAPED, sorted(hex(ord(c)) for c in spaces - ROW_ID_ESCAPED)
    assert " " in ROW_ID_ESCAPED and "%" in ROW_ID_ESCAPED
    for ch in sorted(ROW_ID_ESCAPED):
        name = f"a{ch}b{ch}"
        rid = _row_id(name)
        assert not (set(rid) & (ROW_ID_ESCAPED - {"%"})), (repr(ch), rid)
        assert row_id_decode(rid) == name, (repr(ch), rid, row_id_decode(rid))
    assert _row_id("doc-0#root") == "doc-0#root" == row_id_decode("doc-0#root")
    assert row_id_decode("%41%u0042") == "%41%u0042"            # 'A', 'B': not in the table
    narrow = _re.compile(r"%(09|0A|0B|0C|0D|1C|1D|1E|1F|20|85|A0)", _re.I)
    planted = narrow.sub(lambda m: chr(int(m.group(1), 16)), _row_id("a b"))
    assert planted != "a b", "the planted narrow decoder should lose U+2028"
