"""The GMD linter and the store ingester agree on what an anchor is (bug-179, bug-036).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 2 round, bug and task files; each
section below the first is headed by the file it came from.

bug-179 — lint and the store ingester must agree on what a block anchor IS.

On 2026-11-09 commit `efa5f33` packed 200 former-anchor ids onto 12 lines of
`workflow/bullshit/IMPRESSIONS.md` (7-30 per line) to fit a 50-line cap.
`tools/gmd/lint.py` registers EVERY `{#id}` on a line and passed with 0 errors;
`parse_gmd` registers only the first, so 188 ids resolved to `(unknown symbol)`.
It is the second time the two parsers disagreed (bug-036 was the first), and
the one-file parity test bug-036 left behind never runs on a docs-only commit.

Spec: workflow/finished/plans/task-bug179-lint-ingest-anchor-parity.md (R1-R7, AC-1..11).

What this file pins:
  * R1  more than one block id on a line is a lint ERROR; only the first registers.
  * R2  a `{#id}` on ANY `rel:`-prefixed line is a lint ERROR and registers in
        neither tool (well-formed or malformed).
  * R3  the ingester (and upstream `slice.py`) read a heading's anchor past inline
        code, and cut only that span out of the title.
  * R3b inline code is a CommonMark backtick RUN in every parser.
  * R5  corpus-wide parity via `scripts/check-gmd-parity.py`, run by
        `scripts/lint-gmd.sh` — exercised through the REAL shell script (AC-10).

THE FIXTURES QUOTING DOUBLE/TRIPLE BACKTICK SPANS LIVE ONLY HERE, as string
literals (AC-3b): a GMD doc quoting one trips the very bug it tests.

Upstream location: the canonical GMD repo is `~/claude_tools/gmd`. Set
`GMD_UPSTREAM=<path>` to point these tests at another checkout (an isolated
clone during development). A missing upstream FAILS — it is never skipped.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path


from refmatrix.ingest_gmd import parse_gmd
import pytest

REPO = Path(__file__).resolve().parents[1]
LINT = REPO / "tools" / "gmd" / "lint.py"
SLICE = REPO / "tools" / "gmd" / "slice.py"
PARITY = REPO / "scripts" / "check-gmd-parity.py"


AUTO_ID = re.compile(r"^_h\d+(?:_\d+)?$")

HEAD = '---\ngmd: "0.1"\nid: fx\ntitle: "Fx"\ntags: [t]\n---\n\n# Fx {#root}\n\n'


# ---------------------------------------------------------------- helpers

def _load(name: str, path: Path):
    assert path.is_file(), f"{path} is missing"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve their module by name
    spec.loader.exec_module(mod)
    return mod


def _lint_mod():
    return _load("_b179_lint", LINT)


def _slice_mod():
    return _load("_b179_slice", SLICE)


def _parity_mod():
    assert PARITY.is_file(), (
        f"{PARITY.relative_to(REPO)} does not exist — R5 puts the corpus parity "
        "check there (spec #d6)")
    return _load("_b179_parity", PARITY)


def _doc(tmp_path: Path, body: str, name: str = "fx.md") -> Path:
    p = tmp_path / name
    p.write_text(HEAD + body)
    return p


def _lint_ids(path: Path) -> set[str]:
    d, _ = _lint_mod().parse_doc(path)
    return set(d.node_ids)


def _ingest_ids(path: Path) -> set[str]:
    return {n.id for n in parse_gmd(path).nodes
            if n.id != "__root__" and not AUTO_ID.match(n.id)}


def _run_lint(*targets: Path | str, lint: Path = LINT, cwd: Path = REPO):
    p = subprocess.run([sys.executable, str(lint), *map(str, targets)],
                       capture_output=True, text=True, cwd=cwd)
    return p.returncode, p.stdout + p.stderr


# ---------------------------------------------------------------- AC-1 (R1)

def test_ac1_two_ids_on_a_body_line_is_a_lint_error(tmp_path):
    doc = _doc(tmp_path, "- a {#one} b {#two}\n")
    code, out = _run_lint(doc)
    assert code != 0, f"lint exit {code} (expected non-zero):\n{out}"
    assert "[multi-anchor] 2 block ids on one line" in out, out
    assert "registers only the first" in out, out


def test_ac1_only_the_first_body_id_registers_in_lint(tmp_path):
    ids = _lint_ids(_doc(tmp_path, "- a {#one} b {#two}\n"))
    assert "one" in ids and "two" not in ids, sorted(ids)


def test_ac1_two_ids_on_a_heading_is_a_lint_error(tmp_path):
    doc = _doc(tmp_path, "## T {#h1} {#h2}\n\nBody.\n")
    code, out = _run_lint(doc)
    assert code != 0, f"lint exit {code} (expected non-zero):\n{out}"
    assert "[multi-anchor]" in out, out
    ids = _lint_ids(doc)
    assert "h1" in ids and "h2" not in ids, sorted(ids)


def test_ac1_a_link_to_the_second_id_dangles(tmp_path):
    """The store does not have the 2nd id; hiding that recreates the incident."""
    doc = _doc(tmp_path, "- a {#one} b {#two}\n\nSee [[#two]].\n")
    code, out = _run_lint(doc)
    assert code != 0 and "dangling-local" in out, f"lint exit {code}, no dangling-local:\n{out}"


def test_ac1_multi_anchor_lines_register_the_same_id_in_both_tools(tmp_path):
    doc = _doc(tmp_path, "## T {#h1} {#h2}\n\n- a {#one} b {#two}\n")
    assert _lint_ids(doc) == _ingest_ids(doc)


# ---------------------------------------------------------------- AC-2 (R2)

def test_ac2_an_id_on_a_rel_line_is_a_lint_error_and_not_registered(tmp_path):
    doc = _doc(tmp_path, "## Sec {#sec}\n\nrel: related-to -> [[#sec]] {#on-rel}\n")
    code, out = _run_lint(doc)
    assert code != 0, f"lint exit {code} (expected non-zero):\n{out}"
    assert "[anchor-on-rel]" in out, out
    assert "on-rel" not in _lint_ids(doc)
    assert "on-rel" not in _ingest_ids(doc)


def test_ac2_an_id_on_a_malformed_rel_line_registers_in_neither_tool(tmp_path):
    doc = _doc(tmp_path, "## Sec {#sec}\n\nrel: this is not an edge {#on-bad}\n")
    code, out = _run_lint(doc)
    assert code != 0 and "malformed-rel" in out, f"lint exit {code}, no malformed-rel:\n{out}"
    assert "on-bad" not in _lint_ids(doc), "lint registered a malformed rel: line id"
    assert "on-bad" not in _ingest_ids(doc), "parse_gmd registered a malformed rel: line id"


def test_ac2_a_rel_attribute_block_is_not_an_anchor(tmp_path):
    """SPEC §5's `{...}` slot: an attribute list must not trip anchor-on-rel."""
    doc = _doc(tmp_path, "## Sec {#sec}\n\nrel: related-to -> [[#sec]] {weight=0.5}\n")
    code, out = _run_lint(doc)
    assert code == 0, f"lint exit {code} (expected clean):\n{out}"


# ---------------------------------------------------------------- AC-3 (R3)

QUOTED_HEADING = "## The `{#x}` form {#real}\n\nBody.\n"


def test_ac3_ingester_reads_the_heading_anchor_past_inline_code(tmp_path):
    doc = _doc(tmp_path, QUOTED_HEADING)
    by_id = {n.id: n for n in parse_gmd(doc).nodes}
    assert "real" in by_id and "x" not in by_id, sorted(by_id)


def test_ac3_ingester_heading_title_keeps_the_quoted_span(tmp_path):
    """Only the matched anchor span is cut; `_ID_RE.sub` would eat `{#x}` too."""
    doc = _doc(tmp_path, QUOTED_HEADING)
    by_id = {n.id: n for n in parse_gmd(doc).nodes}
    assert "real" in by_id, sorted(by_id)
    assert by_id["real"].title == "The `{#x}` form", repr(by_id["real"].title)


def test_ac3_slice_gives_the_same_id_and_title(tmp_path):
    doc = _doc(tmp_path, QUOTED_HEADING)
    _lines, nodes, _by_id, _start = _slice_mod().parse(doc)
    h2 = [n for n in nodes if n.level == 2]
    assert [n.id for n in h2] == ["real"], [n.id for n in h2]
    assert h2[0].title == "The `{#x}` form", repr(h2[0].title)


def test_ac3_lint_agrees_on_the_quoted_heading(tmp_path):
    doc = _doc(tmp_path, QUOTED_HEADING)
    assert _lint_ids(doc) == _ingest_ids(doc) == {"root", "real"}


# ---------------------------------------------------------------- AC-3b (R3b)
# String literals only — never quote these spans in a GMD doc.

DBL_LIST_ITEM = "- a ``{#x}`` b {#y}\n"
DBL_HEADING = "## The ``{#x}`` form {#y}\n\nBody.\n"
TRIPLE_LIST_ITEM = "- a ```{#x}``` b {#y}\n"
DBL_WIKILINK = "- see ``[[#nowhere]]`` here {#y}\n"


def test_ac3b_lint_registers_only_the_real_anchor(tmp_path):
    ids = _lint_ids(_doc(tmp_path, DBL_LIST_ITEM))
    assert "y" in ids and "x" not in ids, sorted(ids)


def test_ac3b_ingester_registers_only_the_real_anchor(tmp_path):
    ids = _ingest_ids(_doc(tmp_path, DBL_LIST_ITEM))
    assert "y" in ids and "x" not in ids, sorted(ids)


def test_ac3b_slice_reads_past_a_double_backtick_heading_span(tmp_path):
    """slice.py builds nodes for headings only, so its R3b case is a heading."""
    doc = _doc(tmp_path, DBL_HEADING)
    _lines, nodes, _by_id, _start = _slice_mod().parse(doc)
    h2 = [n for n in nodes if n.level == 2]
    assert [n.id for n in h2] == ["y"], [n.id for n in h2]
    assert "``{#x}``" in h2[0].title, repr(h2[0].title)


def test_ac3b_double_backtick_heading_parity(tmp_path):
    doc = _doc(tmp_path, DBL_HEADING)
    assert _lint_ids(doc) == _ingest_ids(doc) == {"root", "y"}


def test_ac3b_triple_backtick_run_is_code_in_both_tools(tmp_path):
    doc = _doc(tmp_path, TRIPLE_LIST_ITEM)
    assert _lint_ids(doc) == _ingest_ids(doc) == {"root", "y"}


def test_ac3b_a_wikilink_quoted_in_double_backticks_is_not_a_link(tmp_path):
    code, out = _run_lint(_doc(tmp_path, DBL_WIKILINK))
    assert code == 0, f"lint exit {code} (expected clean):\n{out}"


# ---------------------------------------------------------------- AC-4 (incident)


# ---------------------------------------------------------------- AC-5 (R5 parity)

SYNTHETIC = (
    "## Multi heading {#mh1} {#mh2}\n\n"
    "- a body line {#mb1} with two {#mb2}\n\n"
    "A paragraph above the edge.\n\n"
    "rel: related-to -> [[#mh1]] {#on-rel}\n"
    "rel: this is not an edge {#on-bad}\n\n"
    "## The `{#qx}` quoted heading {#qreal}\n\n"
    "## The ``{#dx}`` double heading {#dreal}\n\n"
    "- a ``{#lx}`` b {#lreal}\n\n"
    "- **d-1. Bold lead** {#d-1}. Body after the anchor.\n"
)


def test_ac5_parity_script_exposes_find_divergences():
    mod = _parity_mod()
    assert callable(getattr(mod, "find_divergences", None)), dir(mod)
    assert callable(getattr(mod, "main", None)), dir(mod)


def test_ac5_synthetic_fixture_with_every_shape_has_parity(tmp_path):
    """The real corpus is clean, so it cannot show a one-sided revert. This can
    (feedback_clean_corpus_hides_a_dead_gate)."""
    doc = _doc(tmp_path, SYNTHETIC)
    divergent = _parity_mod().find_divergences([doc])
    assert divergent == [], divergent


def test_ac5_synthetic_fixture_registers_the_spec_set_in_both_tools(tmp_path):
    """Parity alone holds if BOTH tools regress the same way; pin the set."""
    doc = _doc(tmp_path, SYNTHETIC)
    want = {"root", "mh1", "mb1", "qreal", "dreal", "lreal", "d-1"}
    assert _lint_ids(doc) == want, sorted(_lint_ids(doc))
    assert _ingest_ids(doc) == want, sorted(_ingest_ids(doc))


# ---------------------------------------------------------------- AC-5b (R4)


# ---------------------------------------------------------------- AC-6 (no FPs)

def test_ac6_bold_lead_mid_line_anchor_lints_clean_and_agrees(tmp_path):
    doc = _doc(tmp_path, "- **d-1. Title** {#d-1}. Body text after the anchor.\n")
    code, out = _run_lint(doc)
    assert code == 0, f"lint exit {code} (expected clean):\n{out}"
    assert _lint_ids(doc) == _ingest_ids(doc) == {"root", "d-1"}


# ---------------------------------------------------------------- AC-8 (upstream)


# ---------------------------------------------------------------- AC-11 (rollout)


# ---------------------------------------------------------------- AC-10 (the gate)

PLANTED_FIXED = (
    '---\ngmd: "0.1"\nid: planted\ntitle: "Planted"\ntags: [t]\n---\n\n'
    "# Planted {#root}\n\n## Sec {#sec}\n\nA paragraph. {#on-rel}\n\n"
    "rel: related-to -> [[#sec]]\n"
)


# ------------------------------------------- audit s3: a crash never passes


# ------------------------------------------- audit m5: parity over a memory dir


# ---- folded from test_gmd_body_anchors.py: bug-036 — the linter and the store disagreed about what an anchor IS. 

def _doc_gmd_body_anchors(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "d.md"
    p.write_text(
        '---\ngmd: "0.1"\nid: d\ntitle: "D"\ntags: [t]\n---\n\n' + body)
    return p


@pytest.mark.parametrize("body, anchor", [
    ("- first thing {#item-one}\n", "item-one"), ("A rule sentence. {#rule}\n", "rule")],
    ids=["list-item", "paragraph"])
def test_a_body_anchor_becomes_a_node(tmp_path, body, anchor):
    doc = _doc_gmd_body_anchors(tmp_path, "# Root {#root}\n\n" + body)
    ids = {n.id for n in parse_gmd(doc).nodes}
    assert anchor in ids, sorted(ids)


def test_a_body_anchor_is_a_child_of_its_enclosing_heading(tmp_path):
    doc = _doc_gmd_body_anchors(
        tmp_path,
        "# Root {#root}\n\n## Section {#sec}\n\n- a point {#point}\n")
    by_id = {n.id: n for n in parse_gmd(doc).nodes}
    assert by_id["point"].parent == "sec", by_id["point"].parent


def test_the_body_anchor_keeps_its_own_text_as_title(tmp_path):
    doc = _doc_gmd_body_anchors(tmp_path, "# Root {#root}\n\n- the sibling keeps the bug {#sib}\n")
    by_id = {n.id: n for n in parse_gmd(doc).nodes}
    assert "sibling keeps the bug" in by_id["sib"].title, by_id["sib"].title


def test_an_anchor_inside_a_code_fence_is_not_a_node(tmp_path):
    """The fence rule is the whole reason #b-2-r4 could delete a node. An
    anchor the parser has been told is code must stay code."""
    doc = _doc_gmd_body_anchors(
        tmp_path,
        "# Root {#root}\n\n```\n- not a node {#fenced}\n```\n\n- real {#real}\n")
    ids = {n.id for n in parse_gmd(doc).nodes}
    assert "fenced" not in ids, sorted(ids)
    assert "real" in ids


def test_inline_code_anchor_is_not_a_node(tmp_path):
    """`{#id}` written INSIDE backticks is being discussed, not declared."""
    doc = _doc_gmd_body_anchors(tmp_path, "# Root {#root}\n\nUse `{#quoted}` for ids.\n")
    ids = {n.id for n in parse_gmd(doc).nodes}
    assert "quoted" not in ids, sorted(ids)


def test_rel_attachment_is_unchanged_by_body_anchors(tmp_path):
    """DELIBERATE LIMITATION, measured before it was accepted.

    The spec says a `rel:` attaches to the nearest enclosing block WITH AN ID,
    which now includes a list item. Re-pointing those edges is a live graph
    mutation across the whole corpus, so this change makes body anchors
    RESOLVABLE without moving any existing edge. Splitting the two means the
    repair is reversible and the attachment question can be measured on its
    own. See bug-036."""
    doc = _doc_gmd_body_anchors(
        tmp_path,
        "# Root {#root}\n\n## Section {#sec}\n\n- a point {#point}\n"
        "rel: related-to -> [[other]]\n")
    by_id = {n.id: n for n in parse_gmd(doc).nodes}
    assert by_id["sec"].rels, "the edge still attaches to the heading"
    assert not by_id["point"].rels


BSD = REPO / "workflow" / "bullshit"


@pytest.mark.parametrize("anchor", ["imp-two-paths", "imp-consolidated-0914",
                                    "imp-getsource-mid-run-edit"])
def test_cited_impression_anchors_resolve_in_the_graph(anchor):
    """Each of these is the target of a `rel:` edge in a committed ch-bsd
    report. A citation that resolves to nothing is a dangling edge whether or
    not a linter says so. They live in the register, not the run window."""
    p = BSD / "IMPRESSION_ANCHORS.md"
    ids = {n.id for n in parse_gmd(p).nodes}
    assert anchor in ids, sorted(i for i in ids if i.startswith("imp-"))[:5]


# ---------------------------------------------------------------- task 35.0 (GMD 0.2)
#
# A6, A11 and A16 of `task-35.0-gmd-0-2` `#red`: the parity gate widens from anchors to node
# attributes (D2) and edge attributes (D2b), and gains the `[edge-attrs-unread]` check over every
# doc in scope, whatever its version (`#d2-colon-rewrite`). The gate is run as `lint-gmd.sh`
# runs it: the script's command line.

REWRITE = REPO / "scripts" / "gmd-rewrite-colon-edge-attrs.py"


def _head(version: str, doc_id: str) -> str:
    return (f'---\ngmd: "{version}"\nid: {doc_id}\ntitle: "Fx"\ntags: [t]\n---\n\n'
            "# Fx {#root}\n\n")


def _parity_run(*targets) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(PARITY), *map(str, targets)],
                          capture_output=True, text=True, cwd=REPO, timeout=600)


def _tree(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir(parents=True, exist_ok=True)  # the docs' project root
    return tmp_path


def test_parity_gate_compares_attributes(tmp_path):
    """A6 (D2 parity): the gate exits 0 on a 0.2 doc with block and inline attributes, and its
    output counts the attribute sets compared (mutant 4: parity compares anchors only)."""
    d = _tree(tmp_path)
    (d / "a.md").write_text(_head("0.2", "attrs") + "## X {#x kind=store}\n\nstate: open\n"
                            "next: merge\n\nProse.\n\n## Y {#y}\n\nowner: lead\n")
    r = _parity_run(d)
    o = r.stdout + r.stderr
    m = re.search(r"attributes: (\d+) sets compared", o)
    assert r.returncode == 0 and m and int(m.group(1)) >= 2, o


A10_BODY_02 = ("## X {#x}\n\n"
               'rel: related-to -> [[#y]] {items="bug-585, 34.1" since=2026-12-07}\n'
               "rel: depends-on -> [[#y]] [[#z]] {k=v}\n"
               "rel: supports -> [[#z]] {tags=[a, b]}\n\n"
               "Prose.\n\n## Y {#y}\n\nY.\n\n## Z {#z}\n\nZ.\n")


def test_parity_gate_compares_edge_attributes(tmp_path):
    """A11 (D2b parity): the gate exits 0 on A10's 0.2 fixture and its summary counts
    `edges: <n> attribute sets compared` (mutant 39: edges compared without their attributes)."""
    d = _tree(tmp_path)
    (d / "e.md").write_text(_head("0.2", "edges") + A10_BODY_02)
    r = _parity_run(d)
    o = r.stdout + r.stderr
    m = re.search(r"edges: (\d+) attribute sets compared", o)
    assert r.returncode == 0 and m and int(m.group(1)) >= 3, o


OWNER_BODY = "## A {#a}\n\nA.\n\n### Sub\n\nrel: depends-on -> [[#a]]\n\n## B {#b}\n\nB.\n"


@pytest.mark.parametrize("planted", [False, True])
def test_parity_gate_compares_edge_owners(tmp_path, planted):
    """bug-673 (A4): the gate compares each `rel:` line's owner in `lint.store_owners` (the
    section contract's graph diff keys on it) with the ingester's. A `rel:` under an unanchored
    `### Sub` is owned by `_h1` on both sides: exit 0, `owners: <n> rel: lines compared`. The
    planted drift is a copy of the mirror's lint whose walk keeps the last ANCHORED heading
    (D2b's rule, the bug bsd-350 S1 found): exit 1, `[owner-parity] <file>:<line>: ... lint #a
    ... ingester #_h1`."""
    d = _tree(tmp_path / "t")
    (d / "o.md").write_text(_head("0.2", "owners") + OWNER_BODY)
    extra = []
    if planted:
        src = (REPO / "tools" / "gmd" / "lint.py").read_text(encoding="utf-8")
        seam = "            current = nid\n            continue"
        assert src.count(seam) == 1, "the planted drift's seam is gone from store_owners"
        bad = tmp_path / "lint_drift.py"
        bad.write_text(src.replace(seam, "            current = nid if idm else current\n"
                                         "            continue"), encoding="utf-8")
        extra = ["--lint", str(bad)]
    r = _parity_run(d, *extra)
    o = r.stdout + r.stderr
    m = re.search(r"owners: (\d+) rel: lines compared", o)
    assert m and int(m.group(1)) >= 1, o
    splits = re.findall(r"\[owner-parity\] \S+:(\d+): .*lint #(\S+) .*ingester #(\S+) ", o)
    if planted:
        assert r.returncode == 1 and len(splits) == 1 and splits[0][1:] == ("a", "_h1"), o
        text = (d / "o.md").read_text().split("\n")
        assert text[int(splits[0][0]) - 1] == "rel: depends-on -> [[#a]]", o
    else:
        assert r.returncode == 0 and not splits, o


COLON_S = ("## S {#s}\n\n"
           'rel: derives-from -> [[ledger-rulings#rulings]] {ruling: "L130"}\n'
           'rel: depends-on -> [[finished-bugs#bug-112]] {bug: "bug-112", gate: "fixed and '
           'reachable from master"}\n'
           'rel: implements -> [[ledger-rulings]] {rows: "L312, L313"}\n'
           "rel: related-to -> [[ledger-rulings#rulings]] {row=L130}\n")
COLON_P = ("## P {#p}\n\n"
           'rel: related-to -> [[bug_registry]] {bug: "bug-186"}\n'
           'rel: related-to -> [[bug_registry]] {bug: "bug-221"}\n')
COLON_Q = ("## Q {#q}\n\n"
           'rel: related-to -> [[bug_registry]] {bug: "bug-1", note: "a"}\n'
           'rel: related-to -> [[bug_registry]] {bug: "bug-2", note: "b"}\n')
REWRITTEN_S = ("## S {#s}\n\n"
               "rel: derives-from -> [[ledger-rulings#rulings]] {row=L130}\n"
               'rel: depends-on -> [[finished-bugs#bug-112]] {row=bug-112 gate="fixed and '
               'reachable from master"}\n'
               'rel: implements -> [[ledger-rulings]] {row="L312, L313"}\n'
               "rel: related-to -> [[ledger-rulings#rulings]] {row=L130}\n")
REWRITTEN_P = "## P {#p}\n\n" + 'rel: related-to -> [[bug_registry]] {row="bug-186, bug-221"}\n'
_UNREAD = re.compile(r"\[edge-attrs-unread\]\s+(\S+?):(\d+):")


def _unread(o: str) -> list:
    return sorted((Path(m.group(1)).name, int(m.group(2))) for m in _UNREAD.finditer(o))


def _colon_lines(p: Path) -> list:
    return [(p.name, i + 1) for i, ln in enumerate(p.read_text().splitlines())
            if ln.startswith("rel:") and ": \"" in ln]


@pytest.mark.repo_guard("code")
def test_no_rel_line_carries_an_unread_attribute_tail(tmp_path):
    """A16 (D2b `#d2-colon-rewrite`, L575): in 0.1 docs every colon-form tail is one
    `[edge-attrs-unread]` error naming file and line (mutant 56), and `{row=L130}` is clean;
    the rewrite script turns the copies into `row=` attributes, values verbatim and a list one
    attribute (mutant 55); two row lines on one identity become one line, while a pair whose
    `note` differs is left and named (mutant 59); the rewritten docs pass; the real scope has no
    `[edge-attrs-unread]` line."""
    d = _tree(tmp_path / "w")
    s = d / "s.md"
    s.write_text(_head("0.1", "cs") + COLON_S)
    p = d / "p.md"
    p.write_text(_head("0.1", "cp") + COLON_P)
    q = d / "q.md"
    q.write_text(_head("0.1", "cq") + COLON_Q)
    want = sorted(_colon_lines(s) + _colon_lines(p) + _colon_lines(q))
    assert len(want) == 7, want
    r = _parity_run(d)
    o = r.stdout + r.stderr
    assert r.returncode == 1 and _unread(o) == want, f"want one line each for {want}:\n{o}"

    assert REWRITE.is_file(), f"{REWRITE.relative_to(REPO)} does not exist"
    w = subprocess.run([sys.executable, str(REWRITE), str(s), str(p), str(q)],
                       capture_output=True, text=True, cwd=REPO, timeout=120)
    wo = w.stdout + w.stderr
    assert s.read_text() == _head("0.1", "cs") + REWRITTEN_S, s.read_text()
    assert p.read_text() == _head("0.1", "cp") + REWRITTEN_P, p.read_text()
    assert q.read_text() == _head("0.1", "cq") + COLON_Q, "a pair with differing notes was merged"
    assert "q.md" in wo, f"the pair left unmerged is not named:\n{wo}"
    r = _parity_run(s, p)
    o = r.stdout + r.stderr
    assert r.returncode == 0 and not _unread(o), o

    r = _parity_run("CLAUDE.md", "docs/", "workflow/", "eval/", ".claude/PROJECT_PROFILE.md")
    o = r.stdout + r.stderr
    assert "gmd parity:" in o, f"the parity gate did not finish:\n{o[-2000:]}"
    unread = [ln for ln in o.splitlines() if "[edge-attrs-unread]" in ln]
    assert not unread, f"{len(unread)} rel: lines with an unread tail:\n" + "\n".join(unread[:20])


# ------------------------------------------------- task 34.2 (push token quick win)
#
# R5 of `task-34.2-push-token-quick-win` `#red` (AC-5): the push channels drop a memory body's
# typed-edge lines through ONE function, `gmd_syntax.strip_edge_lines(text) -> (text, removed)`,
# that reads an edge line by the parser's own patterns (D3 `#d3-one-def`). It removes exactly
# the lines `parse_gmd` reads as edges (column 0, the edge shape, outside a fence) and nothing
# else: an indented, fenced or mid-line `rel:`, a malformed `rel:` line, an attribute-shaped
# line and an inline `{#id k=v}` pair stay. A run of blank lines the removal leaves is one blank
# line (D2 `#d2-rel`); every other byte stays, line ends included (CRLF). The bodies hold no
# blank run of their own, so the expected text reads one way. Parity is against the parser as
# 35.0 leaves it: in a 0.2 doc a `rel:` inside an attribute block is still its heading's edge.

_STRIP_CASES = {
    "col0": ("0.1", "Text.\n\nrel: depends-on -> [[a]]\n\nMore text.\n"),
    "attrs": ("0.1", "Text.\n\nrel: supersedes -> [[old]] {confidence=high}\n"
                     "rel: related-to -> [[b]] [[c]]\n\nMore.\n"),
    "indented": ("0.1", "Text.\n\n  rel: depends-on -> [[a]]\n\nrel: related-to -> [[b]]\n\n"
                        "More.\n"),
    "fenced": ("0.1", "Text.\n\n```\nrel: depends-on -> [[a]]\n```\n\nrel: related-to -> [[b]]"
                      "\n\n~~~\nrel: solves -> [[c]]\n~~~\n\nEnd.\n"),
    "midline": ("0.1", "See rel: depends-on -> [[a]] here.\n\nrel: related-to -> [[b]]\n\n"
                       "rel: not an edge\n\nEnd.\n"),
    "crlf": ("0.1", "Text.\r\n\r\nrel: depends-on -> [[a]]\r\n\r\n```\r\nrel: solves -> [[c]]"
                    "\r\n```\r\n\r\nMore text.\r\n"),
    "attributes-0.1": ("0.1", "## Sec {#sec}\nstatus: open\nowner: lead\n\n"
                              "A paragraph {#para k=v}\n\nrel: depends-on -> [[a]]\n\nEnd.\n"),
    "attributes-0.2": ("0.2", "## Sec {#sec}\nstatus: open\nrel: depends-on -> [[a]]\n"
                              "owner: lead\n\nA paragraph {#para k=v}\n\n"
                              "rel: related-to -> [[b]]\n\nEnd.\n"),
}


def _parser_edge_lines(tmp_path: Path, version: str, body: str) -> "list[int]":
    """0-based indices of `body`'s lines that `parse_gmd` reads as edges (one per line)."""
    head = _head(version, "strip")
    p = tmp_path / "strip.md"
    p.write_bytes((head + body).encode("utf-8"))
    doc = parse_gmd(p)
    off = head.count("\n")
    return sorted({ln - 1 - off for n in doc.nodes for ln, _v, _t in n.rels})


def _without_lines(body: str, drop: "list[int]") -> str:
    """`body` less the lines `drop`, each blank run that leaves folded to one blank line."""
    out: "list[str]" = []
    for i, ln in enumerate(body.splitlines(keepends=True)):
        if i in drop:
            continue
        if not ln.strip() and out and not out[-1].strip():
            continue
        out.append(ln)
    return "".join(out)


@pytest.mark.parametrize("case", list(_STRIP_CASES))
def test_strip_removes_exactly_the_parsers_edge_lines(tmp_path, case):
    """AC-5 (R5): the lines removed are the parser's edge lines, their count is `removed`, and
    the rest of the body is byte-equal (blank runs the removal leaves folded to one)."""
    version, body = _STRIP_CASES[case]
    edges = _parser_edge_lines(tmp_path, version, body)
    assert edges, f"{case}: fixture: the parser reads no edge in the body"
    from refmatrix.gmd_syntax import strip_edge_lines
    text, removed = strip_edge_lines(body)
    assert text == _without_lines(body, edges), (case, text)
    assert isinstance(removed, int) and removed == len(edges), (case, removed, edges)


_PUSH_STEP = re.compile(r"\b(?:live_rows|apply_to_rows|apply_to_bundle)\(")


def _push_census(sources: "dict[str, str]") -> "list[str]":
    """D3's one definition and one step, over `{repo-relative path: source}`: the edge-line
    patterns (`_REL_RE`, `_CODE_FENCE_RE`) are compiled only in `gmd_syntax.py`, which alone
    defines `strip_edge_lines`; every module that runs a supersede push step (`live_rows`,
    `apply_to_rows`, `apply_to_bundle`; `supersede.py` defines them) also calls
    `strip_edge_lines`, so a new push path cannot hand the packer unstripped rows unseen."""
    out = []
    for rel, text in sorted(sources.items()):
        for pat in ("_REL_RE = re.compile", "_CODE_FENCE_RE = re.compile"):
            if pat in text and not rel.endswith("/gmd_syntax.py"):
                out.append(f"{rel}: {pat} outside gmd_syntax.py")
        if (not rel.endswith("/supersede.py") and _PUSH_STEP.search(text)
                and "strip_edge_lines(" not in text):
            out.append(f"{rel}: a supersede push step and no strip_edge_lines call")
    defined = [rel for rel, t in sorted(sources.items())
               if re.search(r"^def strip_edge_lines\(", t, re.M)]
    if defined != ["src/refmatrix/gmd_syntax.py"]:
        out.append(f"strip_edge_lines defined in {defined}, not once in gmd_syntax.py")
    return out


@pytest.mark.repo_guard("code")
def test_every_push_step_strips_through_the_one_definition():
    """Task 34.2 RED's census (D3 `#d3-one-def`, `#d3-step`; SA-3): run over `src/`, with a
    planted module that runs a push step without the strip, which must be named."""
    clean = {"src/refmatrix/gmd_syntax.py": "_REL_RE = re.compile(r'x')\n"
                                            "def strip_edge_lines(text):\n    pass\n",
             "src/refmatrix/scan.py": "supersede_mod.apply_to_bundle(v, s, b)\n"
                                      "strip_edge_lines(b.anchor_body)\n"}
    assert _push_census(clean) == [], _push_census(clean)
    planted = {**clean, "src/refmatrix/planted.py": "rows = supersede.live_rows(read, rows)\n"}
    assert _push_census(planted) == [
        "src/refmatrix/planted.py: a supersede push step and no strip_edge_lines call"]
    src = {str(p.relative_to(REPO)): p.read_text(encoding="utf-8")
           for p in sorted((REPO / "src" / "refmatrix").rglob("*.py"))}
    got = _push_census(src)
    assert not got, "push census:\n" + "\n".join(got)
