"""The memory index is generated and capped, not appended forever.

`MEMORY.md` is the flat index loaded into context at session start, and
`MEMORY-RULES.md` caps it at 200 lines "(after-200 lines truncate on context
load)". Nothing enforced that: `handoff._ss_update_index` appends one line per
memory and never collapses anything, so on 2026-09-16 the file stood at 234
lines / 34 KB and the tail — 34 entries — was silently cut from every session's
context. The memories were on disk and unreachable through the index that exists
to reach them.

These tests cover the generator: it keeps the curated hooks, collapses the
classes that are pointers rather than content, and holds the cap.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from refmatrix import memory_index as mi


def _mem(d: Path, name: str, *, title: str, mtype: str, body: str = "body") -> Path:
    p = d / f"{name}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        '---\ngmd: "0.1"\n'
        f"id: {name}\n"
        f'title: "{title}"\n'
        "tags: [x]\n"
        "metadata:\n  node_type: memory\n"
        f"  type: {mtype}\n"
        "  created: 2026-09-01\n"
        "---\n\n"
        f"# {title} {{#root}}\n\n{body}\n"
    )
    return p


@pytest.fixture
def memdir(tmp_path):
    d = tmp_path / "memory"
    d.mkdir()
    return d


# ---- the curated hooks survive ------------------------------------------

def test_existing_hooks_are_preserved(memdir):
    """The one-line hooks are hand-written and are the whole value of the
    index. A generator that regenerated them from titles would quietly
    destroy the curation it is meant to protect."""
    _mem(memdir, "project_alpha", title="Alpha", mtype="project")
    (memdir / "MEMORY.md").write_text(
        "- [Alpha](project_alpha.md) — the hook a human wrote\n")

    out = mi.render(memdir)
    assert "— the hook a human wrote" in out
    assert out.count("project_alpha.md") == 1


def test_a_new_memory_without_a_hook_gets_one_from_its_title(memdir):
    _mem(memdir, "project_beta", title="Beta ships", mtype="project")
    out = mi.render(memdir)
    assert "](project_beta.md)" in out and "Beta ships" in out


def test_no_memory_file_is_dropped(memdir):
    for i in range(5):
        _mem(memdir, f"project_p{i}", title=f"P{i}", mtype="project")
    _mem(memdir, "feedback_f", title="F", mtype="feedback")
    _mem(memdir, "reference_r", title="R", mtype="reference")
    out = mi.render(memdir)
    for i in range(5):
        assert f"project_p{i}.md" in out
    assert "feedback_f.md" in out and "reference_r.md" in out


# ---- the collapses ------------------------------------------------------

def test_impressions_collapse_to_one_pointer(memdir):
    for i in range(12):
        _mem(memdir / "impressions", f"impression_i{i}", title=f"I{i}",
             mtype="impression")
    out = mi.render(memdir)
    lines = [l for l in out.splitlines() if "impressions/" in l]
    assert len(lines) == 1, lines
    assert "12" in lines[0], "the pointer must say how many it stands for"


def test_savestates_collapse_to_one_pointer_naming_the_newest(memdir):
    for day in ("2026-09-01", "2026-09-14", "2026-09-16"):
        _mem(memdir, f"savestate_{day.replace('-', '')}",
             title=f"Save-state {day}", mtype="session/recall-state")
    out = mi.render(memdir)
    lines = [l for l in out.splitlines() if "savestate_" in l]
    assert len(lines) == 1, lines
    assert "20260916" in lines[0], "the newest is the one worth naming"
    assert "3" in lines[0]


def test_a_long_hook_is_truncated_not_wrapped(memdir):
    _mem(memdir, "project_long", title="Long", mtype="project")
    (memdir / "MEMORY.md").write_text(
        "- [Long](project_long.md) — " + ("x" * 500) + "\n")
    out = mi.render(memdir)
    line = next(l for l in out.splitlines() if "project_long.md" in l)
    assert len(line) <= mi.MAX_LINE_CHARS
    assert line.endswith("…")


# ---- the cap ------------------------------------------------------------

def test_the_cap_holds_by_folding_the_oldest_projects(memdir):
    for i in range(400):
        _mem(memdir, f"project_p{i:03d}", title=f"P{i}", mtype="project")
    out = mi.render(memdir, max_lines=200)
    body = out.splitlines()
    assert len(body) <= 200, len(body)
    fold = [l for l in body if "older project memor" in l]
    assert len(fold) == 1, "one fold line, naming the count"
    folded = int("".join(c for c in fold[0] if c.isdigit())[:3])
    kept = len([l for l in body if l.startswith("- [") and "older project" not in l])
    assert folded + kept >= 400 - 5, (folded, kept)


def test_feedback_is_never_folded_away(memdir):
    """Feedback is how the user corrects behaviour; it outranks project notes
    when something has to go."""
    for i in range(300):
        _mem(memdir, f"project_p{i:03d}", title=f"P{i}", mtype="project")
    for i in range(20):
        _mem(memdir, f"feedback_f{i:02d}", title=f"F{i}", mtype="feedback")
    out = mi.render(memdir, max_lines=100)
    for i in range(20):
        assert f"feedback_f{i:02d}.md" in out, f"feedback_f{i:02d} was folded"


# ---- mechanics ----------------------------------------------------------

def test_render_is_idempotent(memdir):
    for i in range(30):
        _mem(memdir, f"project_p{i:02d}", title=f"P{i}", mtype="project")
    _mem(memdir / "impressions", "impression_a", title="A", mtype="impression")
    first = mi.render(memdir)
    (memdir / "MEMORY.md").write_text(first)
    assert mi.render(memdir) == first


def test_write_reports_what_changed_and_check_detects_drift(memdir, capsys):
    _mem(memdir, "project_a", title="A", mtype="project")
    assert mi.check(memdir) is False          # index missing => drifted
    n = mi.write(memdir)
    assert n > 0
    assert mi.check(memdir) is True
    # stderr: the report must never touch stdout, which is the MCP JSON-RPC
    # channel (bug-045 / ch-bsd #b-2).
    out = capsys.readouterr().err
    assert "MEMORY.md" in out

    _mem(memdir, "project_b", title="B", mtype="project")
    assert mi.check(memdir) is False


def test_the_index_never_indexes_itself(memdir):
    _mem(memdir, "project_a", title="A", mtype="project")
    out = mi.render(memdir)
    assert "](MEMORY.md)" not in out


# ---- the wiring ---------------------------------------------------------

def test_save_state_compacts_the_index_it_just_appended_to(memdir, capsys):
    """The write that GROWS the index is the write that must cap it. A helper
    nobody calls would leave the index growing exactly as before."""
    from refmatrix import handoff

    for i in range(260):
        _mem(memdir, f"project_p{i:03d}", title=f"P{i}", mtype="project")
    memdir.joinpath("MEMORY.md").write_text(
        "\n".join(f"- [P{i}](project_p{i:03d}.md) — hook {i}" for i in range(260))
        + "\n")
    assert len(memdir.joinpath("MEMORY.md").read_text().splitlines()) == 260

    _mem(memdir, "savestate_20260916", title="Save-state", mtype="session/recall-state")
    handoff._ss_update_index(memdir, "savestate_20260916", "Save-state", "the newest")

    lines = memdir.joinpath("MEMORY.md").read_text().splitlines()
    assert len(lines) <= mi.MAX_LINES, len(lines)
    assert any("savestate_20260916" in l for l in lines), "the new entry survived"
    assert any("older project memories folded" in l for l in lines)
    assert "MEMORY.md" in capsys.readouterr().err, "the compaction must say so"


def test_compaction_failure_is_said_not_swallowed(memdir, monkeypatch, capsys):
    from refmatrix import handoff
    from refmatrix import memory_index as mi_mod

    _mem(memdir, "project_a", title="A", mtype="project")
    monkeypatch.setattr(mi_mod, "check",
                        lambda *a, **kw: (_ for _ in ()).throw(OSError("disk")))
    handoff._ss_update_index(memdir, "project_a", "A", "hook")
    assert "compaction failed" in capsys.readouterr().err


# ---- two defects the real index found that the fixtures did not ---------

def test_a_title_containing_an_em_dash_survives_a_round_trip(memdir):
    """Caught on the real index, not here: `partition(" — ")` split at the
    first em dash, which lives INSIDE the title, so half the title migrated
    into the hook and every re-render shifted it again."""
    _mem(memdir, "feedback_dash",
         title="Capture reasoning deliberately — thinking is redacted",
         mtype="feedback")
    (memdir / "MEMORY.md").write_text(
        "- [Capture reasoning deliberately — thinking is redacted]"
        "(feedback_dash.md) — record WHY at decision points\n")

    first = mi.render(memdir)
    assert "— record WHY at decision points" in first
    assert first.count("thinking is redacted") == 1, first
    (memdir / "MEMORY.md").write_text(first)
    assert mi.render(memdir) == first, "render is not idempotent on its own output"


def test_the_newest_savestate_is_by_date_not_by_name(memdir):
    """Save-state ids are session hashes, so sorting the NAMES picked an
    arbitrary one and labelled it newest — which it was on the real index."""
    import os

    for stem, created, age in (("savestate_fd45323ccbb8", "2026-07-01", 3000),
                               ("savestate_005c1cfc17f6", "2026-09-16", 0),
                               ("savestate_aaa1111bbbb2", "2026-08-01", 1500)):
        p = _mem(memdir, stem, title=f"Save-state {created}",
                 mtype="session/recall-state")
        os.utime(p, (p.stat().st_atime - age, p.stat().st_mtime - age))

    line = next(l for l in mi.render(memdir).splitlines() if "Save-states" in l)
    assert "savestate_005c1cfc17f6" in line, line


def test_an_empty_memdir_never_wipes_the_index(memdir, capsys):
    """The index is derived FROM the files, so a dir that reads empty — the
    wrong path, an unreadable mount, an index written before its files land —
    must leave it alone rather than render nothing over it."""
    idx = memdir / "MEMORY.md"
    idx.write_text("- [Old](savestate_x.md) — old hook\n- [Keep](other.md) — keep\n")
    assert mi.write(memdir) == 0
    assert idx.read_text().count("savestate_x.md") == 1
    assert "left untouched" in capsys.readouterr().err


def test_an_entry_whose_file_is_gone_is_dropped_and_counted(memdir, capsys):
    _mem(memdir, "project_here", title="Here", mtype="project")
    (memdir / "MEMORY.md").write_text(
        "- [Here](project_here.md) — kept\n- [Gone](project_gone.md) — deleted\n")
    mi.write(memdir)
    # stderr: the report must never touch stdout, which is the MCP JSON-RPC
    # channel (bug-045 / ch-bsd #b-2).
    out = capsys.readouterr().err
    assert "dropped 1 entry" in out and "project_gone.md" in out
    assert "project_here.md" in (memdir / "MEMORY.md").read_text()



# ---- the impression class map (M9 R3, L266) ------------------------------
#
# M9 measured the single folded `ch-bsd impressions (N)` line reaching none of
# the 13 retrieval misses an author had; one line per self-audit class, naming
# its top lessons, reached 8 of 13. The map is curated by the lead in the
# memory dir from `classes-lessons.jsonl` rows ({class, rank, lesson,
# citations, gist}); these fixtures build theirs from rows of that shape.

CLASS_MAP_REL = "reference/reference_impression_classes.md"
MAP_LINK = f"]({CLASS_MAP_REL}#"
TODAY_IMPS = ("- [ch-bsd impressions ({n})](impressions/) — cross-run audit memories; "
              "full ledger in `workflow/bullshit/IMPRESSIONS.md`")

TITLES = {"SA-1": "SA-1 Ran it for real", "SA-6": "SA-6 The guard can fire",
          "SA-10": "SA-10 The test can fail for the reason it names",
          "other:test-power": "other: test power"}

ROWS = [
    {"class": "SA-1", "rank": 2, "lesson": "impression_bsd_ledger_2026_11_09#imp-carry-rule",
     "citations": 3, "gist": "the carry rule eats its output"},
    {"class": "SA-1", "rank": 1, "lesson": "impression_bsd_my_fix_needs_measuring",
     "citations": 4, "gist": "measure your own fix..."},
    {"class": "SA-6", "rank": 1, "lesson": "impression_bsd_guard_cannot_fire",
     "citations": 20, "gist": "a guard on a value nobody sets…"},
]


def map_from_rows(rows, titles=TITLES, *, empty=("other:test-power",)) -> str:
    """The map body from `classes-lessons.jsonl`-shaped rows: classes in first-seen order,
    lessons by `rank`, `- [[lesson]] — gist`. `empty` adds classes with no lesson yet."""
    order: list = []
    for r in rows:
        if r["class"] not in order:
            order.append(r["class"])
    parts = []
    for c in [*order, *empty]:
        parts.append(f"## {titles.get(c, c)} {{#{c.lower().replace(':', '-')}}}\n")
        for r in sorted((r for r in rows if r["class"] == c), key=lambda r: r["rank"]):
            parts.append(f"- [[{r['lesson']}]] — {r['gist']}")
        parts.append("")
    return "\n".join(parts)


def write_class_map(d: Path, rows=ROWS, *, body: "str | None" = None, **kw) -> Path:
    """The curated map as the lead writes it: GMD, type reference, one H2 per class."""
    p = d / CLASS_MAP_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        '---\ngmd: "0.1"\nid: reference_impression_classes\n'
        'title: "ch-bsd impression classes"\ntags: [reference, impressions]\n'
        "metadata:\n  node_type: memory\n  type: reference\n  created: 2026-11-25\n"
        "---\n\n# ch-bsd impression classes {#root}\n\nCurated by the lead.\n\n"
        + (map_from_rows(rows, **kw) if body is None else body), encoding="utf-8")
    return p


def class_fixture(d: Path) -> None:
    for name in ("impression_bsd_my_fix_needs_measuring", "impression_bsd_ledger_2026_11_09",
                 "impression_bsd_guard_cannot_fire", "impression_bsd_unnamed"):
        _mem(d / "impressions", name, title=name, mtype="impression")
    _mem(d, "feedback_a", title="A", mtype="feedback")


def test_the_class_map_renders_one_line_per_class_in_map_order(memdir, capsys):
    """Gist first, then the short id; a source `...` / `…` is normalised away on read, so a
    gist that fits carries no marker (the marker only ever means "cut by the renderer")."""
    class_fixture(memdir)
    write_class_map(memdir)
    out = mi.render(memdir)
    lines = out.splitlines()
    cls = [l for l in lines if MAP_LINK in l]
    assert cls == [
        f"- [ch-bsd: SA-1 Ran it for real]({CLASS_MAP_REL}#sa-1) — measure your own fix "
        "(my_fix_needs_measuring); the carry rule eats its output "
        "(ledger_2026_11_09#imp-carry-rule)",
        f"- [ch-bsd: SA-6 The guard can fire]({CLASS_MAP_REL}#sa-6) — a guard on a value "
        "nobody sets (guard_cannot_fire)",
        f"- [ch-bsd: other: test power]({CLASS_MAP_REL}#other-test-power)",
    ], out
    assert "…" not in out and "..." not in out, "a gist that fits is rendered whole, unmarked"
    assert "ch-bsd impressions (" not in out, "the single line is replaced, not kept beside"
    assert f"]({CLASS_MAP_REL})" not in out, "the map is reached through its class lines"
    assert lines.index(cls[0]) > lines.index("- [A](feedback_a.md) — body")
    assert capsys.readouterr().err == ""


def test_a_class_lists_every_lesson_not_only_five(memdir):
    """The map carries every lesson of a class; the renderer takes the first N in rank
    order that the budget allows and counts the rest as `(+N more)`."""
    class_fixture(memdir)
    rows = [{"class": "SA-1", "rank": k, "lesson": f"impression_bsd_l{k}", "citations": 0,
             "gist": "g"} for k in range(1, 9)]
    write_class_map(memdir, rows, empty=())
    line = next(l for l in mi.render(memdir).splitlines() if MAP_LINK in l)
    assert line.endswith("— g (l1); g (l2); g (l3); g (l4); g (l5); g (l6); g (l7); g (l8)"), line


def test_a_missing_class_map_renders_todays_line_byte_identically(memdir, capsys):
    class_fixture(memdir)
    assert mi.render(memdir) == "- [A](feedback_a.md) — body\n" + TODAY_IMPS.format(n=4) + "\n"
    assert capsys.readouterr().err == ""


BAD_MAPS = {
    "not-a-lesson": ("## SA-1 ran it {#sa-1}\n\n- prose in a list, no wikilink\n",
                     "line 18: not a lesson"),
    "heading-without-slug": ("## SA-1 ran it\n", "line 16: a class heading is"),
    "no-class": ("Just prose.\n", "no class sections"),
    "duplicate-slug": ("## SA-1 a {#sa-1}\n\n## SA-1 b {#sa-1}\n", "duplicate class slug 'sa-1'"),
    "lesson-before-class": ("- [[impression_bsd_x]] — g\n## SA-1 a {#sa-1}\n",
                            "before the first class heading"),
}


@pytest.mark.parametrize("case", sorted(BAD_MAPS))
def test_an_unparseable_class_map_renders_todays_line_and_says_why_once(memdir, capsys, case):
    class_fixture(memdir)
    body, reason = BAD_MAPS[case]
    write_class_map(memdir, body=body)
    out = mi.render(memdir)
    assert TODAY_IMPS.format(n=4) in out.splitlines(), out
    assert MAP_LINK not in out
    # Not hidden: the map is an ordinary reference memory again, linked by its own line.
    assert f"]({CLASS_MAP_REL})" in out
    err = [l for l in capsys.readouterr().err.splitlines() if l.strip()]
    assert len(err) == 1, err
    assert CLASS_MAP_REL in err[0] and reason in err[0], err


def test_a_lesson_id_that_names_no_memory_is_said_once_on_stderr(memdir, capsys):
    """A stale id still renders (the curator's line is not rewritten behind their back),
    but it is never silent: one stderr line names every id with no memory file."""
    class_fixture(memdir)
    # gone_two is ranked after enough real lessons that no line cap shows it.
    filler = [{"class": "SA-1", "rank": k, "lesson": "impression_bsd_my_fix_needs_measuring",
               "citations": 0, "gist": "a real lesson with a gist long enough to fill"}
              for k in range(3, 3 + mi.CLASS_LINE_CHARS // 40)]
    write_class_map(memdir, [*ROWS, *filler,
                             {"class": "SA-6", "rank": 2, "lesson": "impression_bsd_gone_one",
                              "citations": 0, "gist": "a lesson whose file was removed"},
                             {"class": "SA-1", "rank": 999,
                              "lesson": "impression_bsd_gone_two#imp-x", "citations": 0,
                              "gist": "another"}])
    out = mi.render(memdir)
    assert "(gone_one)" in out, out
    # gone_two is past SA-1's line budget (`(+N more)`): the check covers every lesson in
    # the map, shown or not, because the curator is the one who must fix it.
    assert "(gone_two#imp-x)" not in out and " more)" in out, out
    err = [l for l in capsys.readouterr().err.splitlines() if l.strip()]
    assert len(err) == 1, err
    assert CLASS_MAP_REL in err[0] and "2 lesson id" in err[0], err
    assert "impression_bsd_gone_one" in err[0] and "impression_bsd_gone_two" in err[0], err
    assert "guard_cannot_fire" not in err[0] and "my_fix_needs_measuring" not in err[0], err


# ---- the 19.3 render (task 26.7; L372: the no-line rule first, then the tiered fold) ----
#
# Task 26.7 builds plan-19's 19.3 over the type-folder layout: one block per LIVE compiled
# subject with a command that returns every member, value order from a score snapshot, a fold
# by value in tiers (rest, then curated-inbound, then feedback LAST), an executed reachability
# check, and an atomic, locked write of the index triple. ADR 0007 `#memory-index` goes first
# (L372): a memory with an inbound `supersedes` edge, or with its own `rel: encoded-as`, has no
# index line. Why now: bug-398's class (0900-r1-S2, Q143) -- feedback never folded, so
# MEMORY.md passed Claude Code's load limit three times (bug-042, bug-045, bug-398).
#
# The graph input (subjects, the no-line set, scores, the curated-inbound set, the per-type
# counts) comes from the daemon's `memory_index_graph` read op (R5) and is recorded by `write()`
# in the score snapshot `.memory_scores.json` (R7), which `render()` and `check()` read. These
# unit tests write that snapshot as the op would have; the daemon tests below read it from a
# real store.

import json
import os
import re
import subprocess
import sys
import threading
import time

SNAP = ".memory_scores.json"
LINK_ID = re.compile(r"\]\((?:[a-z]+/)?([A-Za-z0-9_.-]+)\.md\)")


def _gm(d: Path, folder: str, name: str, *, title: "str | None" = None, mtype: str,
        body: str = "body", rels=(), created: str = "2026-09-01") -> Path:
    """One GMD memory in `<d>/<folder>/` (the type-folder layout), `rel:` lines included."""
    p = (d / folder if folder else d) / f"{name}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    rel_lines = "".join(f"rel: {v} -> [[{t}]]\n" for v, t in rels)
    p.write_text('---\ngmd: "0.1"\n'
                 f"id: {name}\n"
                 f'title: "{title or name}"\n'
                 "tags: [x]\n"
                 "metadata:\n  node_type: memory\n"
                 f"  type: {mtype}\n"
                 f"  created: {created}\n"
                 "---\n\n"
                 f"# {title or name} {{#root}}\n\n{body}\n\n{rel_lines}", encoding="utf-8")
    return p


def _organise(d: Path) -> None:
    (d / ".memory-layout").write_text('{"layout": 1}\n', encoding="utf-8")


def _snap(d: Path, **graph) -> None:
    """The score snapshot as `write()` records it from the daemon's graph op."""
    base = {"t_snap": 1.0, "source": "daemon", "scores": {}, "subjects": [], "no_line": {},
            "inbound": [], "type_counts": {}}
    (d / SNAP).write_text(json.dumps({**base, **graph}), encoding="utf-8")


def _subject(slug: str, members, *, label: "str | None" = None, scope: str = "memory",
             stale: bool = False) -> dict:
    return {"slug": slug, "label": label or slug.replace("_", " "), "scope": scope,
            "stale": stale, "members": list(members)}


def _ids(text: str) -> set:
    """Memory ids an index links inline."""
    return set(LINK_ID.findall(text))


NO_LINE = {"feedback_old": "superseded by feedback_new",
           "feedback_encoded": "encoded as unit-r001"}


def _no_line_fixture(d: Path) -> None:
    """spec #adr-0007-delta's fixture: one superseded memory, one feedback memory carrying
    `rel: encoded-as`, one plain feedback memory (and the successor)."""
    _organise(d)
    _gm(d, "feedback", "feedback_old", title="Old rule", mtype="feedback")
    _gm(d, "feedback", "feedback_new", title="New rule", mtype="feedback",
        rels=[("supersedes", "feedback_old")])
    _gm(d, "feedback", "feedback_encoded", title="Encoded rule", mtype="feedback",
        rels=[("encoded-as", "unit-r001")])
    _gm(d, "feedback", "feedback_plain", title="Plain rule", mtype="feedback")
    _snap(d, no_line=NO_LINE, type_counts={"feedback": 4})


def test_a_superseded_or_encoded_memory_has_no_line_and_a_plain_feedback_keeps_its_own(memdir):
    """ADR 0007 `#memory-index` (L372, first): a no-line memory is not in a subject block, not
    on a type line and not counted by a fold line; a feedback memory with neither edge renders
    by 19.3's rule. Mutation: rendering a line for a superseded memory."""
    _no_line_fixture(memdir)
    out = mi.render(memdir)
    assert "feedback_old.md" not in out, out
    assert "feedback_encoded.md" not in out, out
    assert "](feedback/feedback_plain.md)" in out and "](feedback/feedback_new.md)" in out, out
    # Under a budget that folds every feedback line, the fold counts only lines that existed.
    tiny = mi.render(memdir, max_chars=120)
    fold = [ln for ln in tiny.splitlines() if "feedback memories folded" in ln]
    assert fold and fold[0].startswith("- 2 feedback memories folded"), tiny


def test_check_reach_names_each_no_line_memory_as_exempt_and_fails_on_one_with_neither_edge(
        memdir):
    """R4 as amended: `check_reach` exempts the no-line memories and names each with its
    reason; a memory with no line and neither edge is still a failure. Mutation: failing on,
    or silently skipping, a no-line memory."""
    _no_line_fixture(memdir)
    mi.write(memdir)
    rep = mi.check_reach(memdir)
    assert rep.exempt == NO_LINE, rep
    assert rep.missing == [] and rep.ok, rep
    idx = memdir / "MEMORY.md"
    idx.write_text("".join(ln + "\n" for ln in idx.read_text().splitlines()
                           if "feedback_plain" not in ln))
    rep = mi.check_reach(memdir)
    assert rep.missing == ["feedback_plain"] and not rep.ok, rep


def test_named_memories_are_counted_over_those_that_keep_a_line(memdir):
    """AC-1 as amended: the named count (inline or in a subject line) excludes the no-line
    memories. Mutation: counting them."""
    _no_line_fixture(memdir)
    text = mi.render(memdir)
    assert mi.named_ids(memdir, text.splitlines()) == {"feedback_new", "feedback_plain"}


def _subject_fixture(d: Path, *, marked: "str | None" = None) -> list:
    """An organised dir: subject `daemon_ops` with 15 project members (scores 15..1), subject
    `jetsam` with 3, 10 rest projects and 3 feedback. `marked` makes `jetsam` pattern-scope or
    stale. Returns daemon_ops' member ids in score order."""
    _organise(d)
    members = [f"project_s{i:02d}" for i in range(15)]
    for i, m in enumerate(members):
        _gm(d, "project", m, title=f"Subject member {i}", mtype="project",
            body=f"member {i} of daemon ops, a hook long enough to cost some characters")
    jet = [f"project_j{i}" for i in range(3)]
    for m in jet:
        _gm(d, "project", m, mtype="project", body="jetsam member")
    for i in range(10):
        _gm(d, "project", f"project_r{i:02d}", mtype="project", body=f"rest note {i}")
    for i in range(3):
        _gm(d, "feedback", f"feedback_f{i}", mtype="feedback", body=f"feedback rule {i}")
    scores = {m: float(15 - i) for i, m in enumerate(members)}
    scores.update({m: 20.0 for m in jet})
    _snap(d, scores=scores, subjects=[
        _subject("daemon_ops", members),
        _subject("jetsam", jet, scope="pattern" if marked == "pattern" else "memory",
                 stale=marked == "stale")],
        type_counts={"project": 28, "feedback": 3})
    return members


def test_a_live_subject_renders_one_line_whose_command_returns_every_member(memdir):
    """R1: `- **<label>** (<n> memories): <top hooks …> — rmx memory recall --subject <slug>
    --k <n>`, then its top members inline by score. `<n>` is the member count, so the printed
    command returns every member (`verbs.memory_recall` truncates to `[:k]`). Mutation: the
    printed `--k <n>` dropped."""
    members = _subject_fixture(memdir)
    lines = mi.render(memdir).splitlines()
    subj = [ln for ln in lines if ln.startswith("- **daemon ops**")]
    assert len(subj) == 1, lines
    assert subj[0].startswith("- **daemon ops** (15 memories): "), subj
    assert subj[0].endswith(" — rmx memory recall --subject daemon_ops --k 15"), subj
    at = lines.index(subj[0])
    assert f"](project/{members[0]}.md)" in lines[at + 1], lines[at:at + 3]
    for m in members:
        assert sum(f"]({'project'}/{m}.md)" in ln for ln in lines) <= 1, m
    # Five members folded: they leave their inline lines, the subject line still says 15.
    full = "\n".join(lines) + "\n"
    folded = mi.render(memdir, max_chars=len(full) - 5 * 60)
    gone = set(members) - _ids(folded)
    assert gone and gone == set(members[-len(gone):]), (gone, folded)
    assert "--subject daemon_ops --k 15" in folded


@pytest.mark.parametrize("marked", ["pattern", "stale"])
def test_a_pattern_scope_or_stale_subject_renders_no_line_and_its_members_stay_reachable(
        memdir, marked):
    """AC-A (26.6 R-A: pattern subjects belong to the impressions layer) and AC-8 (19.4 R5's
    `stale` mark): no subject line; the members render on their type lines. Mutation:
    rendering a pattern-scope subject."""
    _subject_fixture(memdir, marked=marked)
    out = mi.render(memdir)
    assert "- **daemon ops** (15 memories)" in out, out
    assert "**jetsam**" not in out and "--subject jetsam" not in out, out
    assert {"project_j0", "project_j1", "project_j2"} <= _ids(out), out


def _first_gone(d: Path, ids: set, *, low: int = 200, step: int = 40) -> dict:
    """`{id: the largest budget at which it was folded}` over decreasing budgets."""
    full = len(mi.render(d, max_chars=10 ** 6))
    out: dict = {}
    for budget in range(full, low, -step):
        for g in ids - _ids(mi.render(d, max_chars=budget)):
            out.setdefault(g, budget)
    return out


def test_folding_takes_rest_then_curated_inbound_then_feedback_last(memdir):
    """R3 / AC-3 (d8b): every `rest` entry folds before any `curated-inbound` one, and every
    curated-inbound entry before any feedback one -- with every feedback memory forced cold
    (lowest score) and the inbound ones scored below the rest. Feedback DOES fold, last (L372;
    HEAD never folded it: bug-398). Mutation: the tiers collapsed into one."""
    _organise(memdir)
    rest = [f"project_r{i:02d}" for i in range(8)]
    inbound = [f"project_c{i:02d}" for i in range(4)]
    fb = [f"feedback_f{i:02d}" for i in range(4)]
    for m in rest + inbound:
        p = _gm(memdir, "project", m, mtype="project", body=f"{m} note with a modest hook")
        if m in inbound:                 # HEAD folds by mtime: make the inbound ones oldest
            os.utime(p, (1_000_000, 1_000_000))
    for m in fb:
        _gm(memdir, "feedback", m, mtype="feedback", body=f"{m} rule with a modest hook")
    _gm(memdir, "reference", "reference_cites", mtype="reference",
        rels=[("depends-on", m) for m in inbound])
    scores = {m: 10.0 + i for i, m in enumerate(rest)}
    scores.update({m: 5.0 + i for i, m in enumerate(inbound)})
    scores.update({m: 0.1 for m in fb})
    scores["reference_cites"] = 50.0
    _snap(memdir, scores=scores, inbound=inbound,
          type_counts={"project": 12, "feedback": 4, "reference": 1})
    gone = _first_gone(memdir, set(rest + inbound + fb))
    assert set(fb) & set(gone), f"feedback never folded: {gone}"
    for r in rest:
        for c in inbound:
            assert gone[r] >= gone.get(c, -1), ("rest after inbound", r, c, gone)
    for c in inbound:
        for f in fb:
            assert gone[c] >= gone.get(f, -1), ("inbound after feedback", c, f, gone)
    # Within the rest tier, lower score first.
    assert [gone[r] for r in rest] == sorted(gone[r] for r in rest), gone


def test_at_equal_score_the_newer_memory_folds_first(memdir):
    """AC-4: two never-recalled memories, equal score, one older: the NEWER `created` folds
    first (R3)."""
    _organise(memdir)
    _gm(memdir, "project", "project_older", mtype="project", body="x" * 60,
        created="2026-01-01")
    _gm(memdir, "project", "project_newer", mtype="project", body="x" * 60,
        created="2026-06-01")
    _snap(memdir, scores={"project_older": 1.0, "project_newer": 1.0},
          type_counts={"project": 2})
    gone = _first_gone(memdir, {"project_older", "project_newer"}, low=40, step=5)
    assert gone["project_newer"] > gone.get("project_older", -1), gone


def test_write_records_a_score_snapshot_and_check_ignores_the_clock(memdir, monkeypatch):
    """R7 / AC-5: `write()` records `{t_snap, scores, tiers}`; advancing the clock by 10
    half-lives with no other change leaves `check()` in sync and the render byte-identical.
    Mutation: `render()` reading `now()`."""
    _organise(memdir)
    for i in range(6):
        _gm(memdir, "project", f"project_p{i}", mtype="project")
    _gm(memdir, "feedback", "feedback_a", mtype="feedback")
    mi.write(memdir)
    snap = json.loads((memdir / SNAP).read_text())
    assert {"t_snap", "scores", "tiers"} <= set(snap), snap
    assert snap["tiers"]["feedback_a"] == "feedback", snap
    text = (memdir / "MEMORY.md").read_text()
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 10 * 30 * 86400.0)
    assert mi.check(memdir), "check() went out of sync because time passed"
    assert mi.render(memdir) == text


def test_with_no_daemon_the_render_uses_snapshot_scores_never_mtime(memdir, capsys):
    """AC-6: the order and the fold follow the snapshot's scores (or the virtual scores) plus
    a note, never file mtime, and save-state succeeds. Mutation: mtime order restored."""
    from refmatrix import handoff

    _organise(memdir)
    names = [f"project_p{i}" for i in range(10)]
    for i, m in enumerate(names):
        p = _gm(memdir, "project", m, mtype="project", body=f"note {i} " + "y" * 50)
        os.utime(p, (2_000_000 + i, 2_000_000 + i))     # p0 oldest by mtime
    # p0..p4 score HIGH: mtime order would fold them first, score order keeps them.
    _snap(memdir, scores={m: (100.0 if i < 5 else 1.0) for i, m in enumerate(names)},
          type_counts={"project": 10})
    full = len(mi.render(memdir, max_chars=10 ** 6))
    out = mi.render(memdir, max_chars=full - 4 * 70)
    assert set(names[:5]) <= _ids(out), out
    assert set(names[5:]) - _ids(out), out
    # No snapshot at all: virtual scores from the files, said once, never a crash.
    (memdir / SNAP).unlink()
    _gm(memdir, "savestates", "savestate_x", mtype="session/recall-state")
    handoff._ss_update_index(memdir, "savestate_x", "Save-state x", "the newest")
    err = capsys.readouterr().err
    assert "virtual scores" in err, err
    assert "](project/project_p0.md)" in (memdir / "MEMORY.md").read_text()


def test_two_concurrent_writers_leave_each_sidecar_one_writers_complete_output(memdir):
    """R8 / AC-7: MEMORY.md, `.memory_hooks.json` and `.memory_scores.json` are written to a tmp
    file and `os.replace`d under one lock on `.memory_index.lock`. Two concurrent writer
    PROCESSES (an fcntl lock is per process) at different budgets; a reader polls the sidecars
    the whole time and must never see a partial file. Mutation: a non-atomic `write_text`."""
    _organise(memdir)
    for i in range(300):
        _gm(memdir, "project", f"project_p{i:03d}", mtype="project",
            body=f"note {i} " + "z" * 120)
    code = ("import sys; from pathlib import Path; from refmatrix import memory_index as mi\n"
            "for _ in range(8): mi.write(Path(sys.argv[1]), max_chars=int(sys.argv[2]))\n")
    env = {**os.environ, "PYTHONPATH": str(Path(mi.__file__).parents[1])}
    stop = threading.Event()
    bad: list = []

    def poll() -> None:
        while not stop.is_set():
            for name in (mi.HOOKS_SIDECAR, SNAP):
                p = memdir / name
                try:
                    raw = p.read_bytes()
                except FileNotFoundError:
                    continue
                try:
                    json.loads(raw.decode("utf-8"))
                except ValueError as exc:
                    bad.append((name, len(raw), str(exc)))

    t = threading.Thread(target=poll, daemon=True)
    t.start()
    procs = [subprocess.Popen([sys.executable, "-c", code, str(memdir), str(b)], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
             for b in (24000, 6000)]
    try:
        for p in procs:
            assert p.wait(timeout=120) == 0, p.stderr.read().decode()[-2000:]
    finally:
        stop.set()
        t.join(timeout=10)
    assert not bad, bad[:3]
    assert (memdir / ".memory_index.lock").exists(), "no index lock file"
    assert json.loads((memdir / SNAP).read_text())["scores"], "no score snapshot written"
    text = (memdir / "MEMORY.md").read_text()
    assert text in (mi.render(memdir, max_chars=24000), mi.render(memdir, max_chars=6000))


def test_a_writer_that_cannot_take_the_lock_says_so_and_leaves_the_triple(memdir):
    """R8: a writer that cannot take `.memory_index.lock` within its budget reports it and
    leaves the old triple intact. The budget is a test-sized knob (`lock_timeout`)."""
    import fcntl
    import io

    _organise(memdir)
    _gm(memdir, "project", "project_a", mtype="project")
    mi.write(memdir)
    before = {n: (memdir / n).read_bytes() for n in ("MEMORY.md", mi.HOOKS_SIDECAR, SNAP)}
    _gm(memdir, "project", "project_b", mtype="project")
    with open(memdir / ".memory_index.lock", "a+") as held:
        fcntl.flock(held.fileno(), fcntl.LOCK_EX)
        buf = io.StringIO()
        assert mi.write(memdir, out=buf, lock_timeout=0.2) == 0
    assert "lock" in buf.getvalue() and "untouched" in buf.getvalue(), buf.getvalue()
    assert {n: (memdir / n).read_bytes() for n in before} == before


def _shrink_fixture(d: Path) -> None:
    """An old index listing 40 memories, 25 of which are now superseded: the render keeps
    under half its content lines (ADR-0005's shrink guard, MIN_CONTENT_KEPT)."""
    _organise(d)
    names = [f"feedback_f{i:02d}" for i in range(40)]
    for m in names:
        _gm(d, "feedback", m, mtype="feedback", body=f"{m} rule")
    (d / "MEMORY.md").write_text("".join(f"- [{m}](feedback/{m}.md) — {m} rule\n"
                                         for m in names))
    _snap(d, no_line={m: "superseded by feedback_f39" for m in names[:25]},
          type_counts={"feedback": 40})


def test_the_shrink_guard_refuses_unless_the_one_write_carries_the_allowance(memdir):
    """spec #cap (Q112 = a): without the flag the guard refuses exactly as today, the dir
    byte-identical; with `--allow-shrink` that ONE write goes through and prints the counts
    before and after and every memory that lost its line, with the reason; a later plain
    write is guarded again. No environment variable or default enables it. Mutation: an
    allowance that persists past its one write."""
    import io

    _shrink_fixture(memdir)
    before = {p.name: p.read_bytes() for p in memdir.iterdir() if p.is_file()}
    buf = io.StringIO()
    mi.write(memdir, out=buf)
    assert "untouched" in buf.getvalue(), buf.getvalue()
    assert {p.name: p.read_bytes() for p in memdir.iterdir() if p.is_file()} == before
    old_index = (memdir / "MEMORY.md").read_text()

    buf = io.StringIO()
    mi.write(memdir, out=buf, allow_shrink=True)
    said = buf.getvalue()
    assert "feedback_f00.md" not in (memdir / "MEMORY.md").read_text()
    assert "40 -> 15 content lines" in said, said
    assert "feedback_f00 (superseded by feedback_f39)" in said, said

    (memdir / "MEMORY.md").write_text(old_index)
    buf = io.StringIO()
    mi.write(memdir, out=buf)
    assert "untouched" in buf.getvalue(), "the allowance outlived its one write"
    assert (memdir / "MEMORY.md").read_text() == old_index


def test_the_allowance_is_a_flag_of_the_module_entry_point(memdir, capsys):
    _shrink_fixture(memdir)
    assert mi.main([str(memdir), "--allow-shrink"]) == 0, capsys.readouterr().err
    assert "feedback_f00.md" not in (memdir / "MEMORY.md").read_text()


def test_the_19_3_render_runs_only_where_the_layout_marker_is(tmp_path):
    """AC-D (r2 s2): one twin with `.memory-layout`, one without, same files and snapshot.
    The un-organised twin keeps HEAD's render (26.1 AC-9): the snapshot changes nothing."""
    on, off = tmp_path / "on", tmp_path / "off"
    on.mkdir()
    off.mkdir()
    _subject_fixture(on)
    _subject_fixture(off)
    (off / ".memory-layout").unlink()
    assert "- **daemon ops** (15 memories)" in mi.render(on)
    plain = mi.render(off)
    assert "**daemon ops**" not in plain
    (off / SNAP).unlink()
    assert mi.render(off) == plain


def test_the_impression_class_lines_survive_the_regroup_and_count_against_the_budget(tmp_path):
    """AC-A2 (M9 R3): the class lines `_render_entries` renders from the class map are kept
    by the 19.3 render, the same lines as HEAD's render of the same files, and their
    characters count against the budget. Mutation: a 19.3 render that drops them or leaves
    them out of the count."""
    on, off = tmp_path / "on", tmp_path / "off"
    for d in (on, off):
        d.mkdir()
        _subject_fixture(d)
        class_fixture(d)
        write_class_map(d)
    (off / ".memory-layout").unlink()
    regrouped = mi.render(on)
    assert "- **daemon ops** (15 memories)" in regrouped
    cls = [ln for ln in regrouped.splitlines() if MAP_LINK in ln]
    assert cls and cls == [ln for ln in mi.render(off).splitlines() if MAP_LINK in ln]
    budget = len(regrouped) - 400
    tight = mi.render(on, max_chars=budget)
    assert len(tight) <= budget and [ln for ln in tight.splitlines() if MAP_LINK in ln], tight


def test_carried_prose_survives_the_19_3_render_and_counts_against_the_budget(memdir):
    """AC-B: 26.1's carried prose survives byte-for-byte, first, and counts against the
    budget."""
    _subject_fixture(memdir)
    prose = ["# My memory index", "", "Hand-written: read feedback first.", "> a quote"]
    (memdir / "MEMORY.md").write_text("\n".join(prose) + "\n")
    mi.write(memdir)
    text = (memdir / "MEMORY.md").read_text()
    assert text.startswith(mi.CARRY_HEAD + "\n# My memory index\nHand-written: read feedback "
                           "first.\n> a quote\n"), text
    assert "- **daemon ops** (15 memories)" in text
    budget = len(text) - 300
    assert len(mi.render(memdir, max_chars=budget)) <= budget


def test_a_moved_memorys_curated_hook_appears_on_its_subject_member_line(memdir):
    """AC-C (B4: hooks keyed by memory id): after 26.5 moves a file, its curated hook is on its
    line under its subject, unchanged. Mutation: keying the 19.3 render's hooks by path."""
    members = _subject_fixture(memdir)
    (memdir / mi.HOOKS_SIDECAR).write_text(json.dumps(
        {f"{members[0]}.md": "the hand-written hook of the moved member"}))
    lines = mi.render(memdir).splitlines()
    at = next(i for i, ln in enumerate(lines) if ln.startswith("- **daemon ops**"))
    assert lines[at + 1].endswith(f"](project/{members[0]}.md) — the hand-written hook of the "
                                  "moved member"), lines[at:at + 2]


HOOKED = {
    "project_s00": "one subject's member, curated",      # in one subject block
    "project_j0": "in two subjects, curated",            # in two subject blocks
    "project_s14": "folded behind the tier fold, curated",
    "project_r03": "no live subject, on its type line, curated",
    "project_s01": "moved by 26.5, curated under its old path",
}


def _ac_e_fixture(d: Path) -> None:
    _subject_fixture(d)
    snap = json.loads((d / SNAP).read_text())
    snap["subjects"].append(_subject("both", ["project_j0", "project_r09"]))
    (d / SNAP).write_text(json.dumps(snap))
    side = {k: v for k, v in HOOKED.items() if k != "project_s01"}
    side["project_s01.md"] = HOOKED["project_s01"]
    (d / mi.HOOKS_SIDECAR).write_text(json.dumps(side))


def test_curated_hooks_read_back_unchanged_after_the_regroup(memdir):
    """AC-E (a): `load_hooks` returns the same hook for each covered id before the 19.3 render
    and after it, byte-identical -- never subject-line text, a fold line, or a cut ending in
    `…`. (b): two consecutive writes leave `.memory_hooks.json` byte-identical and `check()`
    in sync (bug-050). Mutations: a member line with a shortened hook; folded entries dropped
    from `save_hooks`."""
    _ac_e_fixture(memdir)
    before = {k: mi.load_hooks(memdir).get(k) for k in HOOKED}
    assert before == HOOKED, before
    full = len(mi.render(memdir))
    mi.write(memdir, max_chars=full - 200)
    text = (memdir / "MEMORY.md").read_text()
    assert "- **daemon ops** (15 memories)" in text and "project_s14.md" not in text, text
    assert {k: mi.load_hooks(memdir).get(k) for k in HOOKED} == HOOKED
    side = (memdir / mi.HOOKS_SIDECAR).read_bytes()
    mi.write(memdir, max_chars=full - 200)
    assert (memdir / mi.HOOKS_SIDECAR).read_bytes() == side
    assert mi.check(memdir, max_chars=full - 200)


# ---- AC-0, AC-2, R5, AC-E (c): a real store behind a real sandbox daemon --------------------
#
# The memory dir is a committed SYNTHETIC organised dir (AC-0 as amended 2026-11-27, L301):
# hashed content, built here, brought into a sandbox store by the real bridge (`rmx ingest-gmd
# --as-memory`), subjects seeded as `memory compile --apply` writes them, served by a real
# sandbox daemon. The run on a copy of the live dir is a measurement, not a suite test.

def _word(seed: str, n: int) -> str:
    import hashlib
    h = hashlib.sha256(seed.encode()).hexdigest()
    return " ".join(h[i:i + 6] for i in range(0, min(len(h), 6 * n), 6))


SYN_MEMBERS = [f"project_s{i:02d}" for i in range(15)]
SYN_REST = [f"project_r{i:02d}" for i in range(60)]
SYN_FEEDBACK = [f"feedback_f{i:02d}" for i in range(20)]
SYN_PATTERN = [f"project_q{i}" for i in range(3)]


def build_synthetic(d: Path) -> None:
    """The AC-0 synthetic organised memdir: 15 subject members, 60 rest notes, 20 feedback,
    a superseded pair (plain and `#root`-anchored), a SECTION target (supersedes a section,
    not the memory: supersede.py's mapping), an `encoded-as` feedback memory, a reference, and
    curated hooks on five memories (AC-E)."""
    _organise(d)
    for i, m in enumerate(SYN_MEMBERS):
        _gm(d, "project", m, title=f"Member {i} {_word(m, 2)}", mtype="project",
            body=f"{_word(m, 8)} member", created=f"2026-0{1 + i % 9}-1{i % 9}")
    for i, m in enumerate(SYN_REST + SYN_PATTERN):
        _gm(d, "project", m, title=f"Note {i} {_word(m, 2)}", mtype="project",
            body=f"{_word(m, 10)} note", created=f"2026-0{1 + i % 9}-2{i % 9}")
    for i, m in enumerate(SYN_FEEDBACK):
        _gm(d, "feedback", m, title=f"Rule {i} {_word(m, 2)}", mtype="feedback",
            body=f"{_word(m, 9)} rule")
    _gm(d, "feedback", "feedback_old", title="Old rule", mtype="feedback", body="old rule")
    _gm(d, "feedback", "feedback_new", title="New rule", mtype="feedback", body="new rule",
        rels=[("supersedes", "feedback_old")])
    _gm(d, "feedback", "feedback_old2", title="Old rule two", mtype="feedback", body="old 2")
    _gm(d, "feedback", "feedback_new2", title="New rule two", mtype="feedback", body="new 2",
        rels=[("supersedes", "feedback_old2#root")])
    _gm(d, "feedback", "feedback_sec", title="Sectioned rule", mtype="feedback",
        body="sectioned\n\n## Details {#details}\n\nthe details")
    _gm(d, "feedback", "feedback_sec_new", title="Section successor", mtype="feedback",
        body="section successor", rels=[("supersedes", "feedback_sec#details")])
    _gm(d, "feedback", "feedback_encoded", title="Encoded rule", mtype="feedback",
        body="encoded", rels=[("encoded-as", "unit-r001")])
    _gm(d, "reference", "reference_cites", title="Cites", mtype="reference",
        body="cites", rels=[("depends-on", m) for m in SYN_REST[:10]])
    (d / mi.HOOKS_SIDECAR).write_text(json.dumps({
        SYN_MEMBERS[0]: "syn curated one", SYN_REST[59]: "syn curated folded",
        SYN_REST[3]: "syn curated type line", SYN_FEEDBACK[0]: "syn curated feedback",
        f"{SYN_MEMBERS[1]}.md": "syn curated moved"}))


SYN_NO_LINE = {"feedback_old": "superseded by feedback_new",
               "feedback_old2": "superseded by feedback_new2",
               "feedback_encoded": "encoded as unit-r001"}

# HEAD's inline count of `build_synthetic` at SYN_BUDGET, measured at RED (task 26.7 step 2,
# 2026-11-30) by rendering it with HEAD 87cd6504's `memory_index` (19 #m-2: frozen at RED).
# HEAD inlined 52 of the 106 memories at 5,929 chars (subjects live in the store only, so
# HEAD's render of the files is the same with or without them).
SYN_BUDGET = 6000
SYN_HEAD_INLINE = 52
# Four more live subjects over the rest notes, so the named count can show AC-1's ratio.
SYN_TOPICS = {f"topic {c}": SYN_REST[20 + 10 * i:30 + 10 * i] for i, c in enumerate("abcd")}


@pytest.fixture(scope="module")
def syn_store():
    """`(root, memdir, partition)`: `build_synthetic` in the sandbox HOME's project memory dir,
    bridged, subjects seeded, served by a real sandbox daemon; torn down after the module."""
    import shutil

    import rmx_sandbox
    from tests import task21_1_support as h
    from refmatrix import daemon as dm
    from refmatrix.handoff import default_memory_dir
    from refmatrix.store import Store

    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    st = Store(root)
    try:
        st.init()
    finally:
        st.close()
    mem = default_memory_dir(root.parent)
    mem.mkdir(parents=True)
    build_synthetic(mem)
    r = h.run_rmx(["ingest-gmd", "--as-memory", str(mem)], root=root, timeout=600)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
    st = Store(root)
    try:
        row = st._read().execute(
            "SELECT p.name FROM entities e JOIN partitions p ON p.id = e.partition_id "
            "WHERE e.kind = 'memory' AND e.name = ?", [SYN_MEMBERS[0]]).fetchone()
        part = row[0]
        with st.with_partition(part):
            def ids(names):
                q = ",".join("?" for _ in names)
                return [int(x[0]) for x in st._read().execute(
                    f"SELECT id FROM entities WHERE kind = 'memory' AND name IN ({q})",
                    list(names)).fetchall()]
            for label, names, prefix, meta in (
                    ("daemon ops", SYN_MEMBERS, "", {"compiled_scope": "memory"}),
                    *((t, ms, "", {"compiled_scope": "memory"}) for t, ms in SYN_TOPICS.items()),
                    ("pattern stuff", SYN_PATTERN, "pattern_", {"compiled_scope": "pattern"}),
                    ("gone stale", SYN_REST[:3], "", {"compiled_scope": "memory",
                                                      "stale": True})):
                rec = st.upsert_subject(label, slug_prefix=prefix,
                                        metadata={"compiled_by": "test", **meta})
                for leaf in ids(names):
                    st.link_part_of(leaf, int(rec["id"]))
    finally:
        st.close()
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1")
    try:
        res = dm.call(root, "snapshot", {"force": True}, timeout=300)
        assert res.get("ok"), res
        yield root, mem, part
    finally:
        d.stop()
        shutil.rmtree(mem, ignore_errors=True)


def test_the_graph_op_reads_supersedes_through_supersede_py_and_marks_subjects(syn_store):
    """R5 (save-state's path, over the replica) and spec #adr-0007-delta: the `supersedes`
    edges are mapped by `supersede.py` (bug-325) -- a plain target and an `X#root` target are
    the memory, a SECTION target is not -- and `encoded-as` is the memory's own edge."""
    from refmatrix import daemon as dm

    root, _mem, part = syn_store
    g = dm.call(root, "memory_index_graph", {"partition": part}, timeout=60, retries=0)
    assert g["no_line"] == SYN_NO_LINE, g["no_line"]
    subj = {s["slug"]: s for s in g["subjects"]}
    assert sorted(subj["daemon_ops"]["members"]) == SYN_MEMBERS, subj
    assert subj["pattern_pattern_stuff"]["scope"] == "pattern", subj
    assert subj["gone_stale"]["stale"] is True, subj
    assert set(SYN_REST[:10]) <= set(g["inbound"]), g["inbound"]
    assert g["type_counts"]["feedback"] == len(SYN_FEEDBACK) + 7, g["type_counts"]


def test_save_state_writes_the_index_from_the_daemons_graph(syn_store, capsys):
    """R5 + the wiring: the write that grows the index (save-state) takes the graph from the
    daemon and records it; the superseded memories leave the index, the subject renders."""
    from refmatrix import handoff

    root, mem, _part = syn_store
    _gm(mem, "savestates", "savestate_syn", mtype="session/recall-state")
    handoff._ss_update_index(mem, "savestate_syn", "Save-state syn", "the newest", root=root)
    text = (mem / "MEMORY.md").read_text()
    for m in SYN_NO_LINE:
        assert f"{m}.md" not in text, m
    assert "- **daemon ops** (15 memories)" in text, text
    assert "**pattern stuff**" not in text and "**gone stale**" not in text, text
    assert json.loads((mem / SNAP).read_text())["no_line"] == SYN_NO_LINE


def test_ac0_the_synthetic_dir_fits_and_names_half_again_heads_inline_count(syn_store):
    """AC-0 / AC-1 on the synthetic organised dir: the render fits the budget, and the memories
    NAMED (inline or in a subject line, over those that keep a line) are >= 1.5x HEAD's inline
    count, frozen at RED."""
    from refmatrix import daemon as dm

    root, mem, part = syn_store
    g = dm.call(root, "memory_index_graph", {"partition": part}, timeout=60, retries=0)
    mi.write(mem, graph=g, max_chars=SYN_BUDGET, allow_shrink=True)
    text = (mem / "MEMORY.md").read_text()
    assert len(text) <= SYN_BUDGET, len(text)
    named = mi.named_ids(mem, text.splitlines())
    assert not named & set(SYN_NO_LINE)
    assert len(named) >= 1.5 * SYN_HEAD_INLINE, (len(named), SYN_HEAD_INLINE)


def test_check_reach_executes_every_printed_command_against_the_store(syn_store):
    """R4 / AC-2: a memory is reachable iff an inline line names it or a printed command,
    EXECUTED against the store, returns it. Deleting the subject line fails the check listing
    exactly that subject's folded members; a subject line whose `--k` is too small fails too.
    Mutations: reachability judged by "a fold line names a command" without running it; the
    check made vacuous."""
    from refmatrix import daemon as dm

    root, mem, part = syn_store
    g = dm.call(root, "memory_index_graph", {"partition": part}, timeout=60, retries=0)
    mi.write(mem, graph=g, max_chars=SYN_BUDGET, allow_shrink=True)
    rep = mi.check_reach(mem, root=root)
    assert rep.ok and rep.missing == [], rep
    assert rep.exempt == SYN_NO_LINE, rep
    assert rep.checked >= len(SYN_MEMBERS + SYN_REST + SYN_FEEDBACK), rep
    idx = mem / "MEMORY.md"
    text = idx.read_text()
    folded = sorted(set(SYN_MEMBERS) - _ids(text))
    assert len(folded) >= 5, f"the budget folded {folded}; AC-2 wants 5 of 15 folded"
    subj = next(ln for ln in text.splitlines() if ln.startswith("- **daemon ops**"))
    try:
        idx.write_text(text.replace(subj + "\n", ""))
        rep = mi.check_reach(mem, root=root)
        assert not rep.ok and rep.missing == folded, (rep, folded)
        idx.write_text(text.replace("--subject daemon_ops --k 15", "--subject daemon_ops --k 2"))
        rep = mi.check_reach(mem, root=root)
        assert not rep.ok and rep.missing and set(rep.missing) <= set(folded), rep
    finally:
        idx.write_text(text)


def test_recall_pack_prints_each_curated_hook_after_the_regroup(syn_store):
    """AC-E (c): the real `rmx memory recall --pack` (25.1 R3/R4) over the regrouped dir's
    store prints each named hit's curated hook, not its first sentence (25.1 AC-9's id-keyed
    case). Mutation: keying the 19.3 render's hooks by path (the moved member)."""
    from tests import task21_1_support as h
    from refmatrix import daemon as dm

    root, mem, part = syn_store
    g = dm.call(root, "memory_index_graph", {"partition": part}, timeout=60, retries=0)
    mi.write(mem, graph=g, max_chars=SYN_BUDGET, allow_shrink=True)
    r = h.run_rmx(["memory", "recall", "--recent", "--pack", "--k", "200",
                   "--max-bytes", "200000"], root=root, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    want = {SYN_MEMBERS[0]: "syn curated one", SYN_REST[59]: "syn curated folded",
            SYN_REST[3]: "syn curated type line", SYN_FEEDBACK[0]: "syn curated feedback",
            SYN_MEMBERS[1]: "syn curated moved"}
    lines = r.stdout.splitlines()
    for mid, hook in want.items():
        hit = [ln for ln in lines if ln.startswith(f"- {mid} — ")]
        assert hit and hit[0].startswith(f"- {mid} — {hook}"), (mid, hit)


@pytest.mark.xfail(strict=True, reason="29.5 merge")
def test_rmx_memory_index_check_reach_runs_through_the_cli(syn_store, monkeypatch):
    """R4's command, `rmx memory index --check-reach`: added to `cli/memory_cmds.py` after 29.5
    moves the memory group (R9; brief build-267 #where)."""
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod

    root, mem, _part = syn_store
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    r = CliRunner().invoke(cli_mod.main, ["memory", "index", "--check-reach", str(mem)])
    assert r.exit_code == 0, r.output
    assert "exempt" in r.output and "feedback_old" in r.output, r.output
