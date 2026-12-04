"""Eight relational questions per subgraph, each answer COMPUTED from the bundle's graph model
(relform.model), never typed by hand. Writes questions.json and one reader prompt per
(subgraph, form) under prompts/.

Tags: membership (a linkage's rows), count, two-hop (through a file or a row's own body
edges), typed (a GMD verb), location (an edge's line), negative (a row in another column),
multi (a row in two columns), direction (a caller/callee question asked by meaning, not by
linkage name: P's `CALLS`/`CALLED BY` labels read the other way for a concept anchor).
"""
from __future__ import annotations

import collections
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import relform  # noqa: E402

HERE = Path(__file__).resolve().parent


def by_link(m, ln):
    return sorted({n for l, n, _ in m.entries if l == ln})


def rows_in(m, frag):
    return [r for r in m.rows if r.path and frag in r.path]


def base(p):
    return os.path.basename(p or "")


def line_of(sid, ln, name):
    d = relform.load(sid)
    return next(e["line"] for e in d["groups"][ln] if e["name"] == name)


def weight_of(sid, ln):
    d = relform.load(sid)
    return {e["name"]: e["weight"] for e in d["groups"][ln]}


def q(id_, tag, typ, text, ans):
    return {"id": id_, "tag": tag, "type": typ, "text": text, "answer": ans}


def s1(m):
    sid = m.sid
    calls = by_link(m, "calls")
    files = collections.Counter(base(r.path) for r in m.rows if r.cells.get("cr") is not None)
    return [
        q("q1", "membership", "set", "Which entities are listed under linkage `called_by`?",
          by_link(m, "called_by")),
        q("q2", "count", "int", "How many entities are listed under linkage `calls`?",
          len(calls)),
        q("q3", "two-hop", "int",
          "How many of the entities listed under linkage `calls` live in the file "
          "tests/test_context.py?",
          sum(1 for r in rows_in(m, "tests/test_context.py") if "cr" in r.cells)),
        q("q4", "two-hop", "fileset",
          "Which files hold the entities listed under linkage `calls`? List the file names.",
          sorted(files)),
        q("q5", "negative", "bool",
          "Is src.refmatrix.context.py.ContextEntry listed under linkage `calls`?",
          "src.refmatrix.context.py.ContextEntry" in calls and "yes" or "no"),
        q("q6", "count", "int",
          "How many distinct entities does the rendering list, not counting the anchor?",
          len(m.rows)),
        q("q7", "direction", "set",
          "Which entities does build_context itself call (its callees)?",
          by_link(m, "called_by")),
        q("q8", "two-hop", "set", "List every entity that lives in tests/test_rrf.py.",
          sorted(r.name for r in rows_in(m, "tests/test_rrf.py"))),
    ]


def s2(m):
    sid = m.sid
    wcp = next(r for r in m.rows if r.name == "project_write_control_point")
    return [
        q("q1", "typed", "str", "Which memory does the anchor reinforce?",
          by_link(m, "reinforces")[0]),
        q("q2", "two-hop", "str",
          "project_write_control_point declares a `depends-on` edge of its own. To what?",
          next(t for v, t in wcp.body_edges if v == "depends-on")),
        q("q3", "two-hop", "set",
          "List every target of project_write_control_point's own `related-to` edges.",
          sorted(t for v, t in wcp.body_edges if v == "related-to")),
        q("q4", "multi", "set",
          "Which entities are listed under BOTH linkage `mentions` and linkage `lead`?",
          sorted(set(by_link(m, "mentions")) & set(by_link(m, "lead")))),
        q("q5", "count", "int", "How many entities are listed under linkage `mentions`?",
          len(by_link(m, "mentions"))),
        q("q6", "location", "int",
          "On which line of the anchor's own file is its `related-to` edge to "
          "project_write_control_point written?",
          line_of(sid, "related-to", "project_write_control_point")),
        q("q7", "two-hop", "int",
          "How many distinct listed entities live in files under workflow/bullshit/?",
          len(rows_in(m, "workflow/bullshit/"))),
        q("q8", "membership", "str", "Which listed entity is of kind code? Give its name.",
          next(r.name for r in m.rows if r.kind == "code")),
    ]


def s3(m):
    sid = m.sid
    w = weight_of(sid, "content")
    walk = by_link(m, "walk")
    content = set(by_link(m, "content"))
    same_file = [r.name for r in rows_in(m, "2026-10-14-1110-plan23-spec-review")]
    return [
        q("q1", "membership", "set", "Which entities are listed under linkage `walk`?", walk),
        q("q2", "count", "int", "How many entities are listed under linkage `content`?",
          len(content)),
        q("q3", "membership", "str",
          "Which entity under linkage `content` has the highest score (weight)?",
          max(w, key=w.get)),
        q("q4", "two-hop", "set",
          "Which listed entities live in the file "
          "workflow/bullshit/2026-10-14-1110-plan23-spec-review-binding-exactly-once-and-the-"
          "unseen-wedge-3104a81.md?", sorted(same_file)),
        q("q5", "count", "int", "How many listed entities are of kind doc?",
          sum(1 for r in m.rows if r.kind == "doc")),
        q("q6", "typed", "str",
          "Which concept is the same as the anchor (linkage `same_as`)?",
          by_link(m, "same_as")[0]),
        q("q7", "two-hop", "set",
          "Which listed entities live in the file impression_bsd_ledger_2026_10_14.md?",
          sorted(r.name for r in rows_in(m, "impression_bsd_ledger_2026_10_14.md"))),
        q("q8", "two-hop", "set",
          "Which entities listed under linkage `walk` also have their own `#root` section "
          "listed under linkage `content`? Give the walk entities' names.",
          sorted(n for n in walk if f"{n}#root" in content)),
    ]


def s4(m):
    sid = m.sid
    spb = by_link(m, "specified-by")
    lines = {e["line"]: e["name"] for es in relform.load(sid)["groups"].values() for e in es
             if e["line"] is not None}
    return [
        q("q1", "typed", "str", "What is the anchor part of?", by_link(m, "part-of")[0]),
        q("q2", "count", "int", "How many entities is the anchor specified by?", len(spb)),
        q("q3", "two-hop", "int",
          "How many of the entities the anchor is specified by come from "
          "task-H1.c-composition-and-detection?",
          sum(1 for n in spb if n.startswith("task-H1.c-composition-and-detection#"))),
        q("q4", "location", "int",
          "On which line of the anchor's file is its `derives-from` edge to "
          "ledger-rulings#rulings written?", line_of(sid, "derives-from", "ledger-rulings#rulings")),
        q("q5", "typed", "set", "Which entities does the anchor derive from?",
          by_link(m, "derives-from")),
        q("q6", "negative", "bool", "Does the anchor amend plan-24-mod-transport#questions?",
          "plan-24-mod-transport#questions" in by_link(m, "amends") and "yes" or "no"),
        q("q7", "typed", "str", "What is the anchor evidence for?",
          by_link(m, "evidence-for")[0]),
        q("q8", "location", "str",
          "Which entity's edge is written at line 1160 of the anchor's file?", lines[1160]),
    ]


def s5(m):
    sid = m.sid
    w = weight_of(sid, "mentions")
    return [
        q("q1", "membership", "set", "Which entities are listed under linkage `called_by`?",
          by_link(m, "called_by")),
        q("q2", "direction", "int",
          "How many entities call require_daemon (are its callers)?", len(by_link(m, "calls"))),
        q("q3", "two-hop", "int",
          "How many of the entities listed under linkage `calls` live in "
          "src/refmatrix/cli/catalog_cmds.py?",
          sum(1 for r in rows_in(m, "src/refmatrix/cli/catalog_cmds.py") if "cr" in r.cells)),
        q("q4", "count", "int", "How many entities are listed under linkage `mentions`?",
          len(by_link(m, "mentions"))),
        q("q5", "membership", "set",
          "Which entities listed under linkage `mentions` have weight 3?",
          sorted(n for n, x in w.items() if x == 3)),
        q("q6", "two-hop", "set",
          "Which listed entities live in the file workflow/bullshit/2026-10-15-0404-plan19-21-"
          "r10-spec-diffcheck-h5-order-inverted-and-23-0-interfaces-unprovided-f6400aa.md?",
          sorted(r.name for r in rows_in(m, "2026-10-15-0404-plan19-21-r10"))),
        q("q7", "two-hop", "int",
          "How many distinct listed entities, of any linkage, live in src/refmatrix/verbs.py?",
          len(rows_in(m, "src/refmatrix/verbs.py"))),
        q("q8", "count", "int", "How many listed entities are of kind concept?",
          sum(1 for r in m.rows if r.kind == "concept")),
    ]


BUILD = {"s1-hub-function": s1, "s2-memory": s2, "s3-bug": s3, "s4-doc-section": s4,
         "s5-mixed": s5}

PREAMBLE = """You are a reader in a measurement of context formats. Below is a rendering of one
neighbourhood of a code and documentation graph, then 8 questions about it.
Answer from the rendering ONLY. Use no tools, files, search or prior knowledge.
Reply with ONLY one JSON object and nothing else:
{"q1": ..., "q2": ..., ..., "q8": ...}
Write names exactly as the rendering writes them. A list question takes a JSON list of
names (of files, for a question about files); a count takes an integer; a yes/no question takes "yes" or "no"; a file question
takes the file's name. Use null if the rendering does not say.
"""


def main() -> int:
    out = {}
    pdir = HERE / "prompts"
    pdir.mkdir(exist_ok=True)
    for sid, fn in BUILD.items():
        m = relform.model(sid)
        qs = fn(m)
        assert len(qs) == 8, sid
        out[sid] = qs
        qtext = "\n".join(f"{x['id']}. {x['text']}" for x in qs)
        for form in "PSG":
            rend = (HERE / "renderings" / f"{sid}.{form}.txt").read_text()
            (pdir / f"{sid}.{form}.txt").write_text(
                PREAMBLE + "\n=== RENDERING ===\n" + rend + "=== END RENDERING ===\n\n"
                "=== QUESTIONS ===\n" + qtext + "\n")
    (HERE / "questions.json").write_text(json.dumps(out, indent=1) + "\n")
    for sid, qs in out.items():
        for x in qs:
            print(sid, x["id"], x["tag"], json.dumps(x["answer"])[:150])
    return 0


if __name__ == "__main__":
    sys.exit(main())
