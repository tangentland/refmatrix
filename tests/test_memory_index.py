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
    tiny = mi.render(memdir, max_chars=80)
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
    # A live subject whose store members include both no-line memories: its line names its
    # members, and only the no-line rule keeps those two out of the count.
    _snap(memdir, no_line=NO_LINE, type_counts={"feedback": 4}, subjects=[
        _subject("rules", ["feedback_new", "feedback_old", "feedback_encoded"])])
    text = mi.render(memdir)
    assert "- **rules** (3 memories)" in text, text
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
    scores.update({f"project_r{i:02d}": 30.0 for i in range(10)})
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
    assert [gone[r] for r in rest] == sorted((gone[r] for r in rest), reverse=True), gone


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


def _advance_every_clock(monkeypatch, seconds: float) -> None:
    """Every wall clock a render could read moves by `seconds`: `time.time`, `time.time_ns`
    and `datetime.datetime.now` / `utcnow` (bsd-267-early B4)."""
    import datetime as dt_mod

    real, real_ns = time.time, time.time_ns
    monkeypatch.setattr(time, "time", lambda: real() + seconds)
    monkeypatch.setattr(time, "time_ns", lambda: real_ns() + int(seconds * 1e9))

    class _Later(dt_mod.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt_mod.datetime.fromtimestamp(real() + seconds, tz)

        @classmethod
        def utcnow(cls):
            return dt_mod.datetime.utcfromtimestamp(real() + seconds)

    monkeypatch.setattr(dt_mod, "datetime", _Later)


def test_write_records_a_score_snapshot_and_check_ignores_the_clock(memdir, monkeypatch):
    """R7 / AC-5 (bsd-267-early B4): `write()` records `{t_snap, scores, tiers}`; the scores sit
    ABOVE the floor and their order differs from `created` order, under a budget that folds;
    advancing every wall clock by 10 half-lives leaves `check()` in sync and the render
    byte-identical -- after a daemon-graph write and after a no-daemon write (its note).
    Mutations: the render recomputing a score from `now()` (10 half-lives clamp every score to
    the floor, so the fold falls to `created` order); the note printing the snapshot's age."""
    _organise(memdir)
    names = [f"project_p{i}" for i in range(8)]
    for i, m in enumerate(names):
        # created and scores both ascend with i: the scores fold p0 first, while at equal
        # (clamped) scores the NEWER `created` -- p7 -- would fold first.
        _gm(memdir, "project", m, mtype="project", body=f"note {i} " + "w" * 60,
            created=f"2026-0{1 + i}-01")
    graph = {"source": "daemon", "subjects": [], "no_line": {}, "heads": {}, "inbound": [],
             "type_counts": {"project": 8}, "ids": {},
             "scores": {m: 2.0 + i for i, m in enumerate(names)}}
    budget = len(mi.render(memdir, graph=graph, max_chars=10 ** 6)) - 3 * 80
    mi.write(memdir, graph=graph, max_chars=budget)
    snap = json.loads((memdir / SNAP).read_text())
    assert {"t_snap", "scores", "tiers"} <= set(snap), snap
    assert snap["scores"]["project_p0"] == 2.0 and snap["tiers"]["project_p0"] == "rest", snap
    text = (memdir / "MEMORY.md").read_text()
    assert set(names[:3]) - _ids(text) and set(names[-3:]) <= _ids(text), text
    _advance_every_clock(monkeypatch, 10 * 30 * 86400.0)
    assert mi.check(memdir, max_chars=budget), "check() went out of sync because time passed"
    assert mi.render(memdir, max_chars=budget) == text
    # The no-daemon path: the snapshot reused, with its note; the clock moves again.
    mi.write(memdir, max_chars=budget)
    noted = (memdir / "MEMORY.md").read_text()
    assert "- index note: " in noted, noted
    _advance_every_clock(monkeypatch, 20 * 30 * 86400.0)
    assert mi.check(memdir, max_chars=budget), "the no-daemon note moved with the clock"
    assert mi.render(memdir, max_chars=budget) == noted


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
    torn: list = []

    def locked_reader() -> None:
        import fcntl

        while not stop.is_set():
            lock = memdir / ".memory_index.lock"
            if not lock.exists() or not (memdir / SNAP).exists():
                continue
            with open(lock, "a+") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_SH)
                try:
                    budget = json.loads((memdir / SNAP).read_text())["max_chars"]
                    text = (memdir / "MEMORY.md").read_text()
                    if text != mi.render(memdir, max_chars=budget):
                        torn.append(budget)
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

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
    t2 = threading.Thread(target=locked_reader, daemon=True)
    t2.start()
    procs = [subprocess.Popen([sys.executable, "-c", code, str(memdir), str(b)], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
             for b in (24000, 6000)]
    try:
        for p in procs:
            assert p.wait(timeout=120) == 0, p.stderr.read().decode()[-2000:]
    finally:
        stop.set()
        t.join(timeout=10)
        t2.join(timeout=30)
    assert not bad, bad[:3]
    assert not torn, f"a reader holding the lock saw MEMORY.md and its snapshot torn: {torn[:3]}"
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
    for i in range(25):
        assert f"feedback_f{i:02d} (superseded by feedback_f39)" in said, (i, said)

    (memdir / "MEMORY.md").write_text(old_index)
    buf = io.StringIO()
    mi.write(memdir, out=buf)
    assert "untouched" in buf.getvalue(), "the allowance outlived its one write"
    assert (memdir / "MEMORY.md").read_text() == old_index


def test_save_state_and_the_bridge_never_pass_the_allowance(tmp_path):
    """spec #cap / bsd-267-early S4: the save-state index step and the bridge refuse the
    shrinking render exactly as a plain write does, the dir byte-identical. Mutation: the
    allowance hard-wired at the save-state call."""
    from refmatrix import handoff, ingest_gmd

    proj = tmp_path / "proj"
    root = proj / ".refmatrix"
    mem = handoff.default_memory_dir(proj)
    mem.mkdir(parents=True)
    _shrink_fixture(mem)
    _gm(mem, "savestates", "savestate_x", mtype="session/recall-state")
    before = {p.relative_to(mem): p.read_bytes() for p in mem.rglob("*") if p.is_file()}
    handoff._ss_update_index(mem, "savestate_x", "Save-state x", "the newest")
    assert {p.relative_to(mem): p.read_bytes() for p in mem.rglob("*") if p.is_file()} == before
    graph = json.loads((mem / SNAP).read_text())
    res = ingest_gmd.regenerate_memory_index(root, [str(mem / "feedback" / "feedback_f00.md")],
                                             memory_only=False, read_graph=lambda: graph)
    assert "untouched" in res["report"], res
    assert {p.relative_to(mem): p.read_bytes() for p in mem.rglob("*") if p.is_file()} == before
    # bsd-267 M6 (bug-430): the bridge's line says the refusal only.
    line = ingest_gmd.render_memory_index_line(res)
    assert "untouched" in line and "regenerated" not in line, line


ALLOWANCE_RE = re.compile(r"allow_shrink\s*=\s*(?!False\b)(?!allow_shrink\b)\w+")


def _allowance_sites(src: str) -> list:
    """Every truthy `allow_shrink=` in a call, outside a signature's `allow_shrink: bool =
    False` and a pass-through of the caller's own flag."""
    return [m.group(0) for m in ALLOWANCE_RE.finditer(src)]


def test_no_src_module_passes_a_truthy_allowance_outside_the_module_entry():
    """bsd-267-early S4's census: the allowance is passed only by `memory_index.main` and `run`
    (the module entry and `rmx memory index --allow-shrink`, which passes its own flag
    through): no save-state, bridge or compile path hard-wires it. Planted must-fail: a
    hard-wired call is caught."""
    assert _allowance_sites("mi.write(memdir, out=buf, allow_shrink=True)") == [
        "allow_shrink=True"]
    src = Path(mi.__file__).parent
    hits = {}
    for f in sorted(src.rglob("*.py")):
        text = f.read_text(encoding="utf-8")
        if f.name == "memory_index.py":
            text = text.split("def main(", 1)[0]   # the module entry is the one allowed site
        found = _allowance_sites(text)
        if found:
            hits[str(f.relative_to(src))] = found
    assert hits == {}, hits


# The modules that may name the `supersedes` verb in code: the mapper itself, the GMD writer's
# verb list, and brief.py's contradiction reader (pre-existing; it reads pairs for briefs).
# practices.py (bug-493): its three sites read a project INSTRUCTION UNIT's `rel: supersedes ->
# [[practice-<name>#<unit>]]` (task-H1.c D12: a project unit replaces a practice pack's unit in
# the compiled table) and print `rmx install-hooks --check`'s `superseded` line; no memory and no
# store edge is read, so it maps nothing this guard covers and a fold into supersede.py (bug-325's
# memory mapping on the push channels) would mix two graphs.
SUPERSEDES_ALLOWED = {"supersede.py", "ingest_gmd.py", "brief.py", "practices.py"}
SUPERSEDES_RE = re.compile(r"""["']supersedes["']""")


def _supersedes_sites(src: str) -> int:
    code = "\n".join(ln for ln in src.splitlines() if not ln.lstrip().startswith("#"))
    return len(SUPERSEDES_RE.findall(code))


def test_no_second_supersedes_mapper_in_src():
    """bsd-267-early S8 / L372: the index's no-line set comes from `supersede.SupersedeView`;
    no other module maps a `supersedes` edge to a memory. Planted must-fail: a module that
    queries the verb is caught."""
    assert _supersedes_sites("rows = q(\"SELECT ... WHERE lt.name = 'supersedes'\")") == 1
    src = Path(mi.__file__).parent
    hits = {str(f.relative_to(src)): n for f in sorted(src.rglob("*.py"))
            if f.name not in SUPERSEDES_ALLOWED
            and (n := _supersedes_sites(f.read_text(encoding="utf-8")))}
    assert hits == {}, hits


def test_a_subject_member_that_is_no_file_is_never_inlined_or_counted(memdir):
    """bsd-267-early M2: a subject member the store has but the dir does not is never inlined
    and never named; the subject's `--k` still covers it."""
    members = _subject_fixture(memdir)
    snap = json.loads((memdir / SNAP).read_text())
    snap["subjects"][0]["members"] = members + ["project_ghost"]
    (memdir / SNAP).write_text(json.dumps(snap))
    text = mi.render(memdir)
    assert "project_ghost" not in text and "--subject daemon_ops --k 16" in text, text
    assert "project_ghost" not in mi.named_ids(memdir, text.splitlines())


def test_a_superseded_memory_with_no_head_on_disk_keeps_its_line(memdir):
    """bsd-267-early M3: a superseded memory is exempt only when one of its heads is a memory
    on disk; with none it keeps its line, so it never vanishes from the index."""
    _organise(memdir)
    _gm(memdir, "feedback", "feedback_orphan", mtype="feedback")
    _gm(memdir, "feedback", "feedback_kept", mtype="feedback")
    _snap(memdir, no_line={"feedback_orphan": "superseded by feedback_gone",
                           "feedback_kept": "superseded by feedback_orphan"},
          heads={"feedback_orphan": ["feedback_gone"], "feedback_kept": ["feedback_orphan"]})
    out = mi.render(memdir)
    assert "](feedback/feedback_orphan.md)" in out and "feedback_kept.md" not in out, out


def test_a_memory_written_after_the_snapshot_renders_and_counts_in_its_type_limit(memdir):
    """bsd-267-early S2: a memory on disk but not in the snapshot renders at its virtual
    score (never dropped, never a crash), and a type fold's `--limit` counts every file of the
    type on disk at render time, no-line ones included."""
    _no_line_fixture(memdir)
    mi.write(memdir)
    _gm(memdir, "feedback", "feedback_later", mtype="feedback", body="written after")
    assert "](feedback/feedback_later.md)" in mi.render(memdir)
    tiny = mi.render(memdir, max_chars=80)
    assert "rmx memory list --type feedback --limit 5" in tiny, tiny


def test_a_memory_no_route_returns_keeps_its_line(memdir):
    """19.3 R4 on the real distribution (task 26.7 AC-S1, the live copy 2026-11-30): with the
    store's facts in the graph, a memory folds only behind a route that returns it. One stored
    under another type (`curated`, its file says `reference`) and one never bridged (an
    impression the store lacks) keep a line under a budget that folds everything else; the
    routable ones fold."""
    _organise(memdir)
    for i in range(6):
        _gm(memdir, "reference", f"reference_r{i}", mtype="reference", body=f"ref {i} " + "r" * 60)
    _gm(memdir, "reference", "reference_odd", mtype="reference", body="stored as curated")
    for i in range(3):
        _gm(memdir, "impressions", f"impression_bsd_i{i}", mtype="impression", body=f"imp {i}")
    _gm(memdir, "impressions", "impression_bsd_unbridged", mtype="impression", body="absent")
    mtypes = {f"reference_r{i}": ["reference"] for i in range(6)}
    mtypes["reference_odd"] = ["curated"]
    mtypes.update({f"impression_bsd_i{i}": ["impression"] for i in range(3)})
    _snap(memdir, mtypes=mtypes, scores={"reference_odd": 0.0},
          type_counts={"reference": 6, "impression": 3, "curated": 1})
    out = mi.render(memdir, max_chars=400)
    assert "](reference/reference_odd.md)" in out, out
    assert "](impressions/impression_bsd_unbridged.md)" in out, out
    assert "](impressions/impression_bsd_i0.md)" not in out, out
    assert " reference memories folded — rmx memory list --type reference" in out, out


def test_an_unmarked_dir_gets_heads_files_and_save_state_asks_no_daemon(memdir, capsys):
    """bsd-267-early S7 (ADR-0005 #marker): an un-organised write leaves HEAD's file set -- no
    score snapshot, no lock file -- and save-state's index step on it makes no daemon call."""
    from refmatrix import handoff

    for i in range(3):
        _gm(memdir, "", f"project_p{i}", mtype="project")
    mi.write(memdir)
    assert sorted(p.name for p in memdir.iterdir()) == [
        ".memory_hooks.json", "MEMORY.md", "project_p0.md", "project_p1.md", "project_p2.md"]
    _gm(memdir, "", "savestate_x", mtype="session/recall-state")
    handoff._ss_update_index(memdir, "savestate_x", "Save-state x", "the newest",
                             root=memdir.parent / "no-store" / ".refmatrix", deadline=None)
    err = capsys.readouterr().err
    assert "daemon graph" not in err and "memory_index_graph" not in err, err
    assert not (memdir / SNAP).exists() and not (memdir / ".memory_index.lock").exists()


@pytest.mark.parametrize("flags", [[], ["--check"], ["--allow-shrink"]])
def test_rmx_memory_index_and_its_flags_run_through_the_cli(memdir, flags):
    """bsd-267-early B5 (AC-B5): `rmx memory index <memdir>`, `--check` and `--allow-shrink`
    (one write, the counts and names printed, a following plain run refused) in
    `cli/memory_cmds.py`. bsd-267 M6 (bug-430): a refused write exits 1, a written one 0."""
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod

    _shrink_fixture(memdir)
    old_index = (memdir / "MEMORY.md").read_text()
    r = CliRunner().invoke(cli_mod.main, ["memory", "index", str(memdir), *flags])
    if flags == ["--allow-shrink"]:
        assert r.exit_code == 0, r.output
        assert "40 -> 15 content lines" in r.output, r.output
        (memdir / "MEMORY.md").write_text(old_index)
        again = CliRunner().invoke(cli_mod.main, ["memory", "index", str(memdir)])
        assert again.exit_code == 1 and "untouched" in again.output, again.output
    elif flags == ["--check"]:
        assert r.exit_code == 1 and "MEMORY.md" in r.output, r.output
    else:
        assert r.exit_code == 1 and "untouched" in r.output, r.output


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
    at = [i for i, ln in enumerate(lines) if ln.startswith("- **daemon ops**")]
    assert at, f"no subject line: {lines}"
    at = at[0]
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


# ---- AC-0, AC-2, R5, AC-E (c), B1-B3, B6: a real store behind a real sandbox daemon ----------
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
SYN_IMPS = [f"impression_bsd_syn_{i}" for i in range(8)]
SYN_SAVES = ["savestate_synaaa", "savestate_synbbb"]


def build_synthetic(d: Path) -> None:
    """The AC-0 synthetic organised memdir: 15 subject members, 60 rest notes, 20 feedback,
    a superseded pair (plain and `#root`-anchored), a SECTION target (supersedes a section,
    not the memory: supersede.py's mapping), an `encoded-as` feedback memory, an `amends` pair,
    a reference citing ten notes, 8 impressions under an overflowing class map, 2 save-states,
    edges from an impression and a save-state (not curated sources, S3), and curated hooks on
    five memories (AC-E)."""
    _organise(d)
    for i, m in enumerate(SYN_MEMBERS):
        _gm(d, "project", m, title=f"Member {i} {_word(m, 2)}", mtype="project",
            body=f"{_word(m, 8)} member", created=f"2026-0{1 + i % 9}-1{i % 9}")
    for i, m in enumerate(SYN_REST + SYN_PATTERN):
        _gm(d, "project", m, title=f"Note {i} {_word(m, 2)}", mtype="project",
            body=f"{_word(m, 10)} note", created=f"2026-0{1 + i % 9}-2{i % 9}")
    for i, m in enumerate(SYN_FEEDBACK):
        _gm(d, "feedback", m, title=f"Rule {i} {_word(m, 2)}", mtype="feedback",
            body=f"{_word(m, 9)} rule",
            rels=[("depends-on", SYN_REST[13])] if i == 0 else ())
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
    _gm(d, "feedback", "feedback_am_old", title="Amended rule", mtype="feedback",
        body="amended rule")
    _gm(d, "feedback", "feedback_am_new", title="Amendment", mtype="feedback",
        body="the amendment", rels=[("amends", "feedback_am_old")])
    _gm(d, "reference", "reference_cites", title="Cites", mtype="reference",
        body="cites", rels=[("depends-on", m) for m in SYN_REST[:10]])
    for i, m in enumerate(SYN_IMPS):
        _gm(d, "impressions", m, title=f"Impression {i}", mtype="impression",
            body=f"{_word(m, 6)} impression",
            rels=[("depends-on", SYN_REST[11])] if i == 0 else ())
    for i, m in enumerate(SYN_SAVES):
        _gm(d, "savestates", m, title=f"Save-state {i}", mtype="session/recall-state",
            body="a handoff", created=f"2026-11-2{i}",
            rels=[("depends-on", SYN_REST[12])] if i == 0 else ())
    # The class map overflows its line: every impression is a lesson with a long gist.
    rows = [{"class": "SA-1", "rank": k, "lesson": m, "citations": 0,
             "gist": f"lesson {k} with a gist long enough to overflow {_word(m, 4)}"}
            for k, m in enumerate(SYN_IMPS, 1)]
    write_class_map(d, rows, empty=())
    (d / mi.HOOKS_SIDECAR).write_text(json.dumps({
        SYN_MEMBERS[0]: "syn curated one", SYN_REST[59]: "syn curated folded",
        SYN_REST[3]: "syn curated type line", SYN_FEEDBACK[0]: "syn curated feedback",
        f"{SYN_MEMBERS[1]}.md": "syn curated moved"}))


SYN_NO_LINE = {"feedback_old": "superseded by feedback_new",
               "feedback_old2": "superseded by feedback_new2",
               "feedback_encoded": "encoded as unit-r001"}
# S3: exactly the targets of a `rel:` edge from a curated memory (feedback, project,
# reference), never from an impression or a save-state; a section target is not the memory.
# A superseded target is not in it: it has no line, so its tier never matters (S8).
SYN_INBOUND = sorted(SYN_REST[:10] + [SYN_REST[13], "feedback_am_old"])

# HEAD 87cd6504's inline count of `build_synthetic` at SYN_BUDGET, measured when the fixture
# was last changed (the build, 2026-11-30, after bsd-267-early) by rendering it with HEAD's
# `memory_index` (19 #m-2: frozen, not recomputed). Subjects live in the store only, so HEAD's
# render of the files is the same with or without them.
# HEAD inlined 51 of the 119 memories at 5,946 chars.
SYN_BUDGET = 6000
SYN_HEAD_INLINE = 51
# Four more live subjects over the rest notes, so the named count can show AC-1's ratio.
SYN_TOPICS = {f"topic {c}": SYN_REST[20 + 10 * i:30 + 10 * i] for i, c in enumerate("abcd")}
# bsd-267 M3 (bug-427): ANOTHER partition of the same store holds memories named like two live
# rest notes, one superseded there and one encoded as a unit there. The graph of the memory
# partition is keyed by memory name, so an unscoped edge read takes both lines away here.
SYN_TWIN_PART = "memory-twin"
SYN_TWINS = {"superseded": SYN_REST[40], "encoded": SYN_REST[41]}


def _build_syn(**daemon_env):
    """`(root, mem, part, daemon)`: `build_synthetic` in the sandbox HOME's project memory dir,
    bridged, subjects seeded, served by a real sandbox daemon. The caller stops it."""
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
        with st.with_partition(SYN_TWIN_PART):
            tw = {n: st.add_memory(n, "a twin in another partition", mtype="project")
                  for n in (*SYN_TWINS.values(), "twin_successor")}
            st.link("supersedes", tw["twin_successor"], tw[SYN_TWINS["superseded"]])
            st.add_pending_ref(tw[SYN_TWINS["encoded"]], "encoded-as", "unit-twin",
                               ref="unit-twin", file="twin.md", line=1)
    finally:
        st.close()
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", **daemon_env)
    try:
        res = dm.call(root, "snapshot", {"force": True}, timeout=300)
        assert res.get("ok"), res
    except BaseException:
        d.stop()
        raise
    return root, mem, part, d


def _drop_syn(mem: Path, d) -> None:
    import shutil
    d.stop()
    shutil.rmtree(mem, ignore_errors=True)


@pytest.fixture(scope="module")
def syn_store():
    """The read-only cases' store, shared by the module: every case first writes the index
    from a fresh graph and restores any file it edits (bsd-267-early M4)."""
    root, mem, part, d = _build_syn()
    try:
        yield root, mem, part
    finally:
        _drop_syn(mem, d)


@pytest.fixture
def syn_fresh():
    """A store of its own for a case that writes memories or stops the daemon, with the
    snapshot tick held back a minute so a replica read sees nothing written after the build
    (19.3 R5's mutation, bsd-267-early B1)."""
    made = []

    def make():
        root, mem, part, d = _build_syn(RMX_SNAPSHOT_DEBOUNCE_MS="60000")
        made.append((mem, d))
        return root, mem, part, d

    yield make
    for mem, d in made:
        _drop_syn(mem, d)


def _graph(root: Path, part: str) -> dict:
    """The daemon's graph op (R5), asserted to have answered as one."""
    from refmatrix import daemon as dm

    r = dm.call(root, "memory_index_graph", {"partition": part}, timeout=60, retries=0)
    g = r.get("result") if r.get("ok") else None
    assert isinstance(g, dict) and "no_line" in g and "subjects" in g, r
    return g


def test_the_graph_op_reads_supersedes_through_supersede_py_and_marks_subjects(syn_store):
    """R5 (save-state's path, over the replica) and spec #adr-0007-delta: the `supersedes`
    edges are mapped by `supersede.py` (bug-325) -- a plain target and an `X#root` target are
    the memory, a SECTION target is not -- and `encoded-as` is the memory's own edge. S3: the
    curated-inbound set is exact (an impression's and a save-state's edges do not count; an
    `amends` target counts and keeps its line). bsd-267 M3 (bug-427): the edges are read from
    THIS partition only -- a twin memory of the same name superseded or encoded in another
    partition keeps its line here -- and the edges mapped to no memory (the SECTION target) are
    counted and reach `--check-reach`'s report, never discarded."""
    from tests import task21_1_support as h

    root, mem, part = syn_store
    g = _graph(root, part)
    assert g["no_line"] == SYN_NO_LINE, g["no_line"]
    assert g["skipped_edges"] >= 1, g.get("skipped_edges")
    mi.write(mem, graph=g, max_chars=10 ** 6)
    r = h.run_rmx(["memory", "index", "--check-reach", str(mem)], root=root, timeout=600)
    assert f"{g['skipped_edges']} edge(s) mapped to no memory" in r.stdout, r.stdout[-2000:]
    subj = {s["slug"]: s for s in g["subjects"]}
    assert sorted(subj["daemon_ops"]["members"]) == SYN_MEMBERS, subj
    assert subj["pattern_pattern_stuff"]["scope"] == "pattern", subj
    assert subj["gone_stale"]["stale"] is True, subj
    assert g["inbound"] == SYN_INBOUND, g["inbound"]
    assert g["type_counts"]["feedback"] == len(SYN_FEEDBACK) + 9, g["type_counts"]
    mi.write(mem, graph=g, max_chars=10 ** 6)
    assert "](feedback/feedback_am_old.md)" in (mem / "MEMORY.md").read_text()


def test_ac0_the_synthetic_dir_fits_and_names_half_again_heads_inline_count(syn_store):
    """AC-0 / AC-1 on the synthetic organised dir: the render fits the budget, and the memories
    NAMED (inline or in a subject line, over those that keep a line) are >= 1.5x HEAD's inline
    count, frozen at RED."""
    root, mem, part = syn_store
    mi.write(mem, graph=_graph(root, part), max_chars=SYN_BUDGET)
    text = (mem / "MEMORY.md").read_text()
    assert len(text) <= SYN_BUDGET, len(text)
    named = mi.named_ids(mem, text.splitlines())
    assert not named & set(SYN_NO_LINE)
    assert len(named) >= 1.5 * SYN_HEAD_INLINE, (len(named), SYN_HEAD_INLINE)


def _line_class_cases(text: str) -> dict:
    """{route class: [its lines]} of a rendered index."""
    out: dict = {}
    for ln in text.splitlines():
        cls = mi._route_class(ln)
        if cls:
            out.setdefault(cls, []).append(ln)
    return out


REACH_BUDGET = 2500


def test_check_reach_follows_every_printed_route_literally(syn_store):
    """R4 / AC-2 and bsd-267-early B6: one case per route class of the module table -- subject
    lines, a type fold per type (a folded FEEDBACK memory among them), the save-states pointer
    (2 save-states), the impressions pointer (its class map overflows) -- each command RUN
    through the CLI, a memory returned only if its entity id or full name is in the output, and
    every memory on disk judged. Planted must-fails: snapshot members that disagree with the
    store; commands that cannot run; a type line whose `--limit` is short by one."""
    from refmatrix import daemon as dm

    root, mem, part = syn_store
    mi.write(mem, graph=_graph(root, part), max_chars=REACH_BUDGET)
    text = (mem / "MEMORY.md").read_text()
    cases = _line_class_cases(text)
    assert set(cases) == set(mi.ROUTES), cases
    assert any(" feedback memories folded" in ln for ln in cases["type-fold"]), cases
    assert " (+" in "".join(ln for ln in text.splitlines() if MAP_LINK in ln), "no overflow"
    rep = mi.check_reach(mem, root=root)
    assert rep.ok and rep.missing == [] and rep.failed == [], rep
    assert rep.exempt == SYN_NO_LINE, rep
    # bsd-267 M4 (bug-428): `checked` counts the memories a route had to return -- on disk,
    # not named inline, not exempt -- observed, not `len(disk)` by construction.
    g0 = json.loads((mem / SNAP).read_text())
    routed = ({e.id for e in mi.collect(mem)} - set(SYN_NO_LINE)
              - mi.named_ids(mem, text.splitlines(), graph={**g0, "subjects": []}))
    assert routed and rep.routed == sorted(routed) and rep.checked == len(routed), rep
    runnable = [ln for v in cases.values() for ln in v
                if mi.ROUTES[mi._route_class(ln)].match(ln).groupdict().get("cmd")]
    assert len(rep.commands) == len(runnable), rep
    assert any("--type session/recall-state" in c for c in rep.commands), rep
    snap_path = mem / SNAP
    snap = snap_path.read_text()
    try:
        # (1) The snapshot says a rest note (no subject, not cited) is a daemon_ops member at
        # the lowest score; at one char under the full render only it folds, behind the
        # subject line, and no type route is printed: the store's subject does not return it.
        g = json.loads(snap)
        ghost = SYN_REST[14]
        for subj in g["subjects"]:
            if subj["slug"] == "daemon_ops":
                subj["members"] = sorted(subj["members"] + [ghost])
        g["scores"][ghost] = 0.0
        full = len(mi.render(mem, graph=g, max_chars=10 ** 6))
        mi.write(mem, graph=g, max_chars=full - 1)
        folded_text = (mem / "MEMORY.md").read_text()
        assert ghost not in _ids(folded_text), folded_text
        assert "--type project" not in folded_text, folded_text
        rep = mi.check_reach(mem, root=root)
        assert not rep.ok and rep.missing == [ghost], rep
        # (2) A route that cannot run is a failure naming its command, never "reachable".
        mi.write(mem, graph=_graph(root, part), max_chars=REACH_BUDGET)
        rep = mi.check_reach(mem, root=mem / "MEMORY.md")
        assert not rep.ok and len(rep.failed) == len(rep.commands), rep
        assert all(cmd.startswith("rmx memory ") and why for cmd, why in rep.failed), rep
        # (3) A type route's `--limit` short by one: the plant runs the route at its limit and
        # one under it, and the one memory the short output loses -- folded, keeping a line, no
        # live subject's member -- is what check_reach must name.
        g = _graph(root, part)
        mi.write(mem, graph=g, max_chars=600)
        idx = mem / "MEMORY.md"
        text = idx.read_text()
        inline = _ids(text)
        live_members = {m for sj in g["subjects"] if not sj["stale"] and sj["scope"] != "pattern"
                        for m in sj["members"]}
        disk = {e.id for e in mi.collect(mem)}
        plant = None
        for ln in text.splitlines():
            rm = mi.ROUTES["type-fold"].match(ln)
            if not rm:
                continue
            n = int(rm["k"])
            short_cmd = rm["cmd"].rsplit(" ", 1)[0] + f" {n - 1}"
            full_out, why_full = mi._run_route(rm["cmd"], root, 120.0)
            short_out, why_short = mi._run_route(short_cmd, root, 120.0)
            assert full_out is not None and short_out is not None, (why_full, why_short)
            lost = [m for m in sorted(disk) if mi.route_returns(full_out, m, g["ids"].get(m, []))
                    and not mi.route_returns(short_out, m, g["ids"].get(m, []))]
            assert len(lost) == 1, (short_cmd, lost, short_out[-1500:])
            if (lost[0] not in inline and lost[0] not in SYN_NO_LINE
                    and lost[0] not in live_members):
                plant = (ln, ln.replace(rm["cmd"], short_cmd), lost[0])
                break
        assert plant, f"no type route whose cut row is a folded memory: {text}"
        ln, short_ln, top = plant
        idx.write_text(text.replace(ln, short_ln))
        rep = mi.check_reach(mem, root=root)

        def who_returns() -> list:
            out = []
            for c in rep.commands:
                o, _w = mi._run_route(c, root, 120.0)
                if o and mi.route_returns(o, top, g["ids"].get(top, [])):
                    hit = [x for x in o.splitlines() if top in x or any(
                        str(i) in x for i in g["ids"].get(top, []))]
                    out.append((c, hit[:3]))
            return out

        assert not rep.ok and rep.missing == [top], (top, rep.missing, who_returns())
    finally:
        mi.write(mem, graph=_graph(root, part), max_chars=SYN_BUDGET)
        assert dm.ping(root)


def test_recall_pack_prints_each_curated_hook_after_the_regroup(syn_store):
    """AC-E (c): the real `rmx memory recall --pack` (25.1 R3/R4) over the regrouped dir's
    store prints each named hit's curated hook, not its first sentence (25.1 AC-9's id-keyed
    case). Mutation: keying the 19.3 render's hooks by path (the moved member)."""
    from tests import task21_1_support as h

    root, mem, part = syn_store
    mi.write(mem, graph=_graph(root, part), max_chars=SYN_BUDGET)
    r = h.run_rmx(["memory", "recall", "--recent", "--pack", "--k", "200",
                   "--max-bytes", "200000"], root=root, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    want = {SYN_MEMBERS[0]: "syn curated one", SYN_REST[59]: "syn curated folded",
            SYN_REST[3]: "syn curated type line", SYN_FEEDBACK[0]: "syn curated feedback",
            SYN_MEMBERS[1]: "syn curated moved"}
    lines = r.stdout.splitlines()
    for mid, hook in want.items():
        hit = [ln for ln in lines if ln.startswith(f"- {mid} — ")]
        assert hit and hook in hit[0], (mid, hit)
        assert _word(mid, 6) not in hit[0], ("the first sentence, not the hook", hit)


def _save_state(root: Path, mem: Path, *extra: str, timeout: float = 120.0,
                env: "dict | None" = None):
    """`rmx save-state` (the entry point users run) over `mem`, in a fresh STM session. `env`
    adds child environment variables (26.10: `RMX_MEMORY_INDEX_CHARS`, the budget knob)."""
    import uuid

    from refmatrix import stm as stm_mod
    from tests import task21_1_support as h

    sess = f"b267{uuid.uuid4().hex[:6]}"
    stm_mod.Stm(root, sess).record("input", "save the session over the synthetic memdir")
    t0 = time.monotonic()
    r = h.run_rmx(["save-state", "-s", sess, "--memory-dir", str(mem), "--no-lint", *extra],
                  root=root, RMX_SESSION=sess, timeout=timeout, **(env or {}))
    return r, time.monotonic() - t0


def test_save_state_writes_the_index_from_the_daemons_graph(syn_fresh):
    """bsd-267-early B2: through `rmx save-state` (no bridge: `--no-sync`), the index step
    takes the graph from the daemon: the superseded and encoded memories have no line, the live
    subject renders, the pattern and stale ones do not. Mutation: `compose_save_state` not
    passing `root=`."""
    root, mem, part, _d = syn_fresh()
    r, _t = _save_state(root, mem, "--no-sync")
    assert r.returncode == 0, r.stderr[-2000:]
    text = (mem / "MEMORY.md").read_text()
    for m in SYN_NO_LINE:
        assert f"{m}.md" not in text, (m, text)
    assert "- **daemon ops** (15 memories)" in text, text
    assert "**pattern stuff**" not in text and "**gone stale**" not in text, text
    assert _other_notes(text) == [], text
    assert json.loads((mem / SNAP).read_text())["no_line"] == SYN_NO_LINE


def test_the_bridge_renders_from_the_writers_graph_after_its_last_write(syn_fresh):
    """bsd-267-early B1 (19.3 R5 / 19.4 R2): a memory written this session that `supersedes` an
    indexed one, then `rmx save-state` with its bridge; the replica is held back a minute
    (`RMX_SNAPSHOT_DEBOUNCE_MS=60000`), so only a read of the WRITER sees the new edge. With no
    sleep, the final MEMORY.md has no line for the superseded memory and keeps the subject
    block. Mutation: the bridge writing with no graph."""
    root, mem, part, _d = syn_fresh()
    target = SYN_FEEDBACK[5]
    assert f"]({'feedback'}/{target}.md)" in (mem / "MEMORY.md").read_text()
    _gm(mem, "feedback", "feedback_newest", title="Newest rule", mtype="feedback",
        body="the newest rule", rels=[("supersedes", target)])
    r, _t = _save_state(root, mem)
    assert r.returncode == 0, r.stderr[-2000:]
    text = (mem / "MEMORY.md").read_text()
    assert f"{target}.md" not in text, text
    assert "](feedback/feedback_newest.md)" in text, text
    assert "- **daemon ops** (15 memories)" in text, text
    snap = json.loads((mem / SNAP).read_text())
    assert snap["no_line"].get(target) == "superseded by feedback_newest", snap["no_line"]


# bsd-267 B4: how long past save-state's own budget the hung case keeps the daemon stopped. A
# save-state inside its deadline has rendered and exited by then (the gate returns at its exit,
# so a passing run never waits this out); one that ignores the deadline is still waiting on the
# daemon, which then answers it. Generous, so a loaded lane's CLI start cannot reach it.
GATE_MARGIN_S = 20.0
# bsd-267 confirm B4: a read that ignores the deadline and falls back to the no-deadline default
# (`RMX_SS_GRAPH_TIMEOUT_S`, 10 s in production) waited 10 s, under the gate, and passed (bsd's
# mutant 8c633e3e). The hung case sets that knob far above the gate, so such a read is still
# waiting when the daemon resumes.
NO_DEADLINE_GRAPH_S = 6 * GATE_MARGIN_S


@pytest.mark.parametrize("state", ["held-writer", "hung", "down"])
def test_save_state_is_bounded_when_the_daemon_cannot_answer(tmp_path, state):
    """bsd-267-early B3: the graph call runs once (`retries=0`) inside what save-state's
    deadline leaves, and the lock wait too (`--timeout 3`, the command's own knob). A held
    writer does not stop the read (it is lock-free over the replica: busy is not absent), so the
    index takes the fresh graph. A daemon that is down gives the last snapshot plus the note.

    bsd-267 B4: the hung case is a discriminator that reads no clock. A real daemon process is
    stopped with SIGSTOP (its socket still accepting) and resumed with SIGCONT only after the
    save-state exits or GATE_MARGIN_S past its budget, whichever comes first. A save-state that
    keeps its deadline rendered from the snapshot, with the note, before the daemon could
    answer; one that ignores it takes the daemon's late, fresh graph and renders no note.
    Mutations: a default `daemon.call` (60 s x 3); bsd's `0f317734`, a graph read that waits
    30 s whatever the deadline; bsd's `8c633e3e`, one that takes the no-deadline default
    (held at NO_DEADLINE_GRAPH_S here, the knob `RMX_SS_GRAPH_TIMEOUT_S`)."""
    import signal

    from refmatrix import daemon as dm
    from tests.held_writer import HeldWriterDaemon
    from tests.timing import HANG_GUARD_S

    root = Path(os.environ["REFMATRIX_ROOT"])
    mem = tmp_path / "mem"
    mem.mkdir()
    _subject_fixture(mem)
    mi.write(mem)
    budget = 3.0

    def run(fresh: bool):
        # The hang guard (29.4 #r3-rule, class A): `rmx save-state` must come back under
        # HANG_GUARD_S; the default call (60 s x 3) does not. The time goes in messages only.
        r, took = _save_state(root, mem, "--no-sync", "--timeout", str(budget),
                              timeout=HANG_GUARD_S)
        assert r.returncode == 0, (f"after {took:.1f}s", r.stderr[-2000:])
        assert list(mem.rglob("savestate_*.md")), f"no handoff file after {took:.1f}s"
        text = (mem / "MEMORY.md").read_text()
        if fresh:
            assert _other_notes(text) == [], text
        else:
            assert "- index note: no daemon graph at the last write" in text, text
            assert "- **daemon ops** (15 memories)" in text, text

    if state == "down":
        run(fresh=False)
        return
    with HeldWriterDaemon(root, flush_s=3600.0) as hd:
        # A replica, so the memory partition resolves without asking the daemon.
        assert dm.call(root, "snapshot", {"force": True}, timeout=60).get("ok")
        if state == "held-writer":
            hd.hold()
            run(fresh=True)
            assert hd.is_held()
            return
        import uuid

        from refmatrix import stm as stm_mod
        from tests import task21_1_support as h

        sess = f"b267{uuid.uuid4().hex[:6]}"
        stm_mod.Stm(root, sess).record("input", "save the session while the daemon hangs")
        os.kill(hd.pid, signal.SIGSTOP)
        try:
            p = subprocess.Popen(
                [h.rmx_bin(), "save-state", "-s", sess, "--memory-dir", str(mem), "--no-lint",
                 "--no-sync", "--timeout", str(budget)],
                env=h.rmx_env(root, RMX_SESSION=sess,
                              RMX_SS_GRAPH_TIMEOUT_S=str(NO_DEADLINE_GRAPH_S)),
                cwd=str(root.parent),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                p.wait(timeout=budget + GATE_MARGIN_S)
            except subprocess.TimeoutExpired:
                pass                      # still waiting on the daemon: it answers from here
        finally:
            os.kill(hd.pid, signal.SIGCONT)
        out, err = p.communicate(timeout=HANG_GUARD_S)
        assert p.returncode == 0, err[-2000:]
        assert list(mem.rglob("savestate_*.md")), "no handoff file"
        text = (mem / "MEMORY.md").read_text()
        assert "- index note: no daemon graph at the last write" in text, (
            "the graph read outlived save-state's deadline and took the daemon's late answer",
            err[-2000:])
        assert "- **daemon ops** (15 memories)" in text, text


def test_rmx_memory_index_check_reach_runs_through_the_cli(syn_store, monkeypatch):
    """R4's command, `rmx memory index --check-reach`, in `cli/memory_cmds.py` (AC-B5; R9,
    brief build-267 #where)."""
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod

    root, mem, _part = syn_store
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    r = CliRunner().invoke(cli_mod.main, ["memory", "index", "--check-reach", str(mem)])
    assert r.exit_code == 0, r.output
    assert "exempt" in r.output and "feedback_old" in r.output, r.output


def _prose_refusal_fixture(d: Path) -> None:
    """An organised dir whose MEMORY.md carries hand-written prose over three quarters of the
    char budget: the render refuses (26.1 AC-5's share rule)."""
    _subject_fixture(d)
    mi.write(d)
    prose = "".join(f"Hand-written prose line {i:03d}, kept by the render and counted. "
                    f"{'x' * 30}\n" for i in range(260))
    assert len(prose) > (1 - mi.MIN_ENTRY_SHARE) * mi.MAX_INDEX_CHARS
    (d / "MEMORY.md").write_text(prose + (d / "MEMORY.md").read_text())


@pytest.mark.parametrize("refusal", ["shrink", "prose"])
def test_a_refused_save_state_render_says_which_save_state_the_index_does_not_name(
        tmp_path, refusal):
    """bsd-267 B2 (26.3 AC-5 on the path production runs; AC-S4): through `rmx save-state`
    (daemon down), a render the shrink guard or the carried prose refuses leaves MEMORY.md
    byte-identical, and the command SAYS that the index does not name the save-state it just
    wrote, by id, with the refusal. `compose_save_state` writes `savestates/<id>.md` before the
    index step, so the empty-dir needle is never what production takes."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    mem = tmp_path / "mem"
    mem.mkdir()
    if refusal == "shrink":
        _shrink_fixture(mem)
    else:
        _prose_refusal_fixture(mem)
    before = (mem / "MEMORY.md").read_bytes()
    r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3")
    assert r.returncode == 0, r.stderr[-2000:]
    saves = sorted(p.stem for p in (mem / "savestates").glob("savestate_*.md"))
    assert len(saves) == 1, saves
    assert (mem / "MEMORY.md").read_bytes() == before
    said = [ln for ln in r.stdout.splitlines() if f"does not name {saves[0]}" in ln]
    assert said, (r.stdout[-2000:], r.stderr[-2000:])
    assert ("content lines" if refusal == "shrink" else "prose") in said[0], said


def test_the_daemon_down_bridge_renders_from_its_own_stores_graph(syn_fresh):
    """bsd-267 B3 (bug-421; spec #early-look AC-B1, the CLI in-process half): with the daemon
    down, `rmx ingest-gmd --as-memory` over the marked dir renders the index from the graph of
    the store it just wrote -- a memory superseded this batch loses its line and the index
    carries no snapshot note. Mutation: the in-process bridge writing with no graph."""
    from tests import task21_1_support as h

    root, mem, part, d = syn_fresh()
    target = SYN_FEEDBACK[6]
    assert f"](feedback/{target}.md)" in (mem / "MEMORY.md").read_text()
    d.stop()
    _gm(mem, "feedback", "feedback_newest_down", title="Newest rule, daemon down",
        mtype="feedback", body="the newest rule, bridged in-process",
        rels=[("supersedes", target)])
    r = h.run_rmx(["ingest-gmd", "--as-memory", str(mem)], root=root, timeout=600)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
    text = (mem / "MEMORY.md").read_text()
    assert f"{target}.md" not in text, text
    assert "](feedback/feedback_newest_down.md)" in text, text
    assert _other_notes(text) == [], text
    snap = json.loads((mem / SNAP).read_text())
    assert snap["source"] == "daemon" and snap["no_line"].get(target), snap.get("no_line")


# bsd-267 B5: each refusal of `_write_organised` whose table row prints a command is triggered
# here, and the command it prints is run LITERALLY.
REMEDY_TRIGGERS = {"shrink": _shrink_fixture}
REMEDY_RE = re.compile(r"run once: (?P<cmd>rmx \S.*)$")


def test_every_refusal_remedy_runs_as_printed(tmp_path):
    """bsd-267 B5 (hint-route-not-followed): `_write_organised`'s refusal lines are ONE table
    (`memory_index.REFUSALS`); every row that prints a command is triggered here through
    `rmx memory index`, the printed command is run as printed (the reader's `rmx`), ONE write
    goes through, and the next plain run, over the same old index, refuses again. Planted
    must-fail: a row with a command this test has no trigger for."""
    import shlex

    from tests import task21_1_support as h
    from tests.timing import HANG_GUARD_S

    rows = {k: r for k, r in mi.REFUSALS.items() if r.command}
    assert sorted(rows) == sorted(REMEDY_TRIGGERS), (sorted(rows), sorted(REMEDY_TRIGGERS))
    planted = {**rows, "planted": mi.Refusal("planted {x}", "rmx planted {memdir}")}
    assert sorted(k for k, r in planted.items() if r.command) != sorted(REMEDY_TRIGGERS)
    root = Path(os.environ["REFMATRIX_ROOT"])
    for key, make in REMEDY_TRIGGERS.items():
        mem = tmp_path / f"mem-{key}"
        mem.mkdir()
        make(mem)
        old_index = (mem / "MEMORY.md").read_text()
        r = h.run_rmx(["memory", "index", str(mem)], root=root, timeout=HANG_GUARD_S)
        assert r.returncode == 1, (key, r.stdout[-2000:], r.stderr[-2000:])
        cmds = [m["cmd"] for m in map(REMEDY_RE.search, r.stdout.splitlines()) if m]
        assert len(cmds) == 1, (key, r.stdout[-2000:])
        argv = shlex.split(cmds[0])
        assert argv[0] == "rmx", cmds
        done = h.run_rmx(argv[1:], root=root, timeout=HANG_GUARD_S)
        assert done.returncode == 0, (key, cmds[0], done.stdout[-2000:], done.stderr[-2000:])
        assert (mem / "MEMORY.md").read_text() != old_index, (key, done.stdout[-2000:])
        (mem / "MEMORY.md").write_text(old_index)
        again = h.run_rmx(["memory", "index", str(mem)], root=root, timeout=HANG_GUARD_S)
        assert again.returncode == 1 and "untouched" in again.stdout, (key, again.stdout)
        assert (mem / "MEMORY.md").read_text() == old_index


# bsd-267 confirm B5: `memory_index.py` as of this file's import, for the refusal census (an
# `ast` read of the source, never `inspect.getsource`: tests/test_plan7_10_remedy_r4.py).
_MI_SRC = Path(mi.__file__).read_text(encoding="utf-8")
# The index write's refusal paths: the function that refuses an empty dir and the organised one.
REFUSING_WRITERS = ("write", "_write_organised")
_REFUSAL_TEXT = re.compile(r"untouched|--allow-shrink|run once|refus", re.IGNORECASE)


def _refusal_breaches(src: str, funcs=REFUSING_WRITERS) -> list:
    """Every refusal of the index write goes through `_refuse` and its table: in `funcs`, no
    `return 0` outside `return _refuse(...)`, and no string literal (an f-string's parts
    included; the docstring excepted) that says a refusal or prints a remedy."""
    import ast

    out = []
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name in funcs):
            continue
        doc = node.body[0] if node.body and isinstance(node.body[0], ast.Expr) else None
        for n in ast.walk(node):
            if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) \
                    and n.value.value == 0:
                out.append(f"{node.name}:{n.lineno}: return 0 outside _refuse")
            if (isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and _REFUSAL_TEXT.search(n.value)
                    and not (doc is not None and n is doc.value)):
                out.append(f"{node.name}:{n.lineno}: free-form refusal text {n.value[:50]!r}")
    return out


def test_every_refusal_of_the_index_write_goes_through_the_table():
    """bsd-267 confirm B5 (the class of hint-route-not-followed): the index write refuses only
    through `_refuse` and a `REFUSALS` row, so the remedy test above reaches every remedy the
    write can print. Planted must-fail: a free-form remedy printed around the table."""
    planted = (
        'def _write_organised(memdir, out):\n'
        '    """Every refusal leaves the index untouched."""\n'
        '    if memdir:\n'
        '        print(f"MEMORY.md: shrinks; run once: rmx memory index {memdir} '
        '--allow-shrink", file=out)\n'
        '        return 0\n'
        '    return _refuse(out, "lock", lock="x")\n')
    got = _refusal_breaches(planted)
    assert any("return 0" in g for g in got) and any("run once" in g for g in got), got
    assert not any("untouched" in g for g in got), ("the docstring is not a refusal", got)
    assert _refusal_breaches(_MI_SRC) == []


def test_a_save_state_whose_bridge_writes_the_index_does_not_say_it_is_unnamed(tmp_path):
    """bsd-267 confirm MEH: save-state's own render is refused (daemon down, so the snapshot's
    stale no-line set makes it shrink), then its bridge renders from the store it just wrote
    and the index names the save-state. `rmx save-state` must not print the stale "does not
    name" line: `index.unnamed` is judged after the bridge."""
    import rmx_sandbox
    from tests import task21_1_support as h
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
    try:
        _shrink_fixture(mem)
        r, _t = _save_state(root, mem, "--no-promote", "--timeout", "120", timeout=600)
        assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
        saves = sorted(p.stem for p in (mem / "savestates").glob("savestate_*.md"))
        assert len(saves) == 1, saves
        text = (mem / "MEMORY.md").read_text()
        assert f"](savestates/{saves[0]}.md)" in text, (text, r.stdout[-2000:])
        stale = [ln for ln in r.stdout.splitlines() if "does not name" in ln]
        assert stale == [], (stale, r.stdout[-2000:])
    finally:
        import shutil
        shutil.rmtree(mem, ignore_errors=True)



# ---- task 26.10: the feedback class map (L375, L437, L440; spec task-26.10-feedback-class-map) ---
#
# Feedback gets a curated class map like ch-bsd impressions: `reference/reference_feedback_classes.md`,
# ~10 classes, `- [[<feedback id>]]` lessons in rank order (a successor above the rule it amends or
# supersedes). `MEMORY.md` renders ONE line per class, in the feedback section's place; nothing folds
# feedback by age; an unclassified feedback memory keeps its own line; a no-line lesson is on no class
# line and in no count; `--check` (D4's `check_classes`) fails on a feedback memory not in exactly one
# class and on a successor ranked below its target; every write adds one `- index note:` line per map
# with findings (the one surface every session loads, 0904-CF1); an unreadable map takes the same note.
# The lesson text is the memory's curated hook (Q188 = a, L440), `CLASS_LINE_CHARS` stays 300 (Q189).
# R1-R10 are the spec's `#red` table, one test each; the tests read nothing but the entry points users
# run (`rmx save-state`, the generated SessionStart command, `rmx memory index --check`, the module
# entry) and the public names the spec's D2 gives (`CLASS_MAPS`, `_read_class_map`, `_class_map`).

import ast  # noqa: E402
import io  # noqa: E402

from tests.memory_index_support import FB_MAP_REL, write_feedback_map  # noqa: E402

FB_LINK = f"]({FB_MAP_REL}#"
FB_PREFIX = "- [feedback: "
IMP_PREFIX = "- [ch-bsd: "


def _fb(d: Path, marked: bool, name: str, *, hook: str, created: str = "2026-09-01",
        title: "str | None" = None, rels=()) -> Path:
    """One feedback memory: in `feedback/` of a marked dir, at the root of a flat one. Its first
    prose line is its derived hook."""
    return _gm(d, "feedback" if marked else "", name, title=title, mtype="feedback", body=hook,
               created=created, rels=rels)


def class_items(line: str) -> "tuple[list, int]":
    """`([short ids shown], N more)` of a rendered class line."""
    m = re.search(r" \(\+(\d+) more\)$", line)
    more = int(m.group(1)) if m else 0
    body = line[:m.start()] if m else line
    if ") — " not in body:
        return [], more
    return [item.rpartition("(")[2].rstrip(")")
            for item in body.split(") — ", 1)[1].split("; ")], more


def _lines_with(text: str, prefix: str) -> list:
    return [ln for ln in text.splitlines() if ln.startswith(prefix)]


_MISSING_FB_MAP_NOTE = re.compile(r"^- index note: reference/reference_feedback_classes\.md: "
                                  r"1 finding: missing \(\d+ feedback memories\)$")


def _other_notes(text: str) -> list:
    """Every `- index note:` line but CF1 D5's one: a marked dir with feedback memories and no
    feedback class map carries `missing (N feedback memories)`. These fixtures have no map, so
    that line is expected; any other note still fails the test that reads this."""
    return [ln for ln in text.splitlines()
            if ln.startswith("- index note:") and not _MISSING_FB_MAP_NOTE.match(ln)]


def _note_lines(text: str, needle: str) -> list:
    """The `- index note:` lines that name `needle` (a map path): D4's one line per map."""
    return [ln for ln in text.splitlines() if ln.startswith("- index note:") and needle in ln]


# ---- R1 ---------------------------------------------------------------------------------------

R1_CLASSES = [("Process", "process", ["feedback_a_rule", "feedback_b_rule", "feedback_c_rule"]),
              ("Tests", "tests", ["feedback_d_rule", "feedback_e_rule"])]
# Curated hooks (the sidecar); `feedback_c_rule` has none, so its first prose is its hook.
R1_CURATED = {"feedback_a_rule": "curated hook of a",
              "feedback_b_rule": "second rule hook; split here",
              "feedback_d_rule": "fourth rule hook", "feedback_e_rule": "fifth rule hook"}


def _r1_dir(d: Path) -> None:
    for mid in ("feedback_a_rule", "feedback_b_rule", "feedback_d_rule", "feedback_e_rule"):
        _fb(d, False, mid, hook=f"decoy derived prose of {mid}")
    _fb(d, False, "feedback_c_rule", hook="third rule hook")
    _fb(d, False, "feedback_unfiled", hook="unfiled hook", title="Unfiled rule")
    _gm(d, "", "project_p1", mtype="project", body="a project note")
    (d / mi.HOOKS_SIDECAR).write_text(json.dumps(R1_CURATED), encoding="utf-8")
    write_feedback_map(d, R1_CLASSES)


def test_a_flat_dir_with_a_feedback_map_renders_one_line_per_class(tmp_path):
    """R1 / D3 / Q188: through `rmx save-state` over a FLAT dir, each class is ONE line in map and
    rank order, the lesson text is the memory's curated hook (the sidecar's, else its first prose,
    `;` read as `,` like a map gist), the id is shown without `feedback_`; a classified memory and
    the map have no line of their own, an unclassified one keeps its own; `load_hooks` returns every
    classified memory's curated hook unchanged (26.7 AC-E: a class-line item is never read back as
    a hook). Mutants: a class-line item read back as the hook; a gist taken from the body."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    mem = tmp_path / "mem"
    mem.mkdir()
    _r1_dir(mem)
    hooks_before = {i: mi.load_hooks(mem).get(i) for i in R1_CURATED}
    assert hooks_before == R1_CURATED, hooks_before
    r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3")
    assert r.returncode == 0, r.stderr[-2000:]
    text = (mem / "MEMORY.md").read_text(encoding="utf-8")
    expect = [
        f"{FB_PREFIX}Process]({FB_MAP_REL}#process) — curated hook of a (a_rule); "
        "second rule hook, split here (b_rule); third rule hook (c_rule)",
        f"{FB_PREFIX}Tests]({FB_MAP_REL}#tests) — fourth rule hook (d_rule); "
        "fifth rule hook (e_rule)"]
    assert _lines_with(text, FB_PREFIX) == expect, f"no `{FB_PREFIX}` class line:\n{text}"
    lines = text.splitlines()
    for _t2, _s, ids in R1_CLASSES:
        for mid in ids:
            assert f"]({mid}.md)" not in text, f"{mid} kept its own line:\n{text}"
    assert f"]({FB_MAP_REL})" not in text, f"the map has a line of its own:\n{text}"
    assert "- [Unfiled rule](feedback_unfiled.md) — unfiled hook" in lines, text
    proj = lines.index("- [project_p1](project_p1.md) — a project note")
    assert all(lines.index(ln) < proj for ln in expect), "class lines sit in the feedback section"
    classified = {i for _t3, _s2, ids in R1_CLASSES for i in ids}
    assert classified <= mi.named_ids(mem, lines), "the class lines name every classified memory"
    assert {i: mi.load_hooks(mem).get(i) for i in R1_CURATED} == hooks_before
    mi.write(mem, out=io.StringIO())
    assert _lines_with((mem / "MEMORY.md").read_text(encoding="utf-8"), FB_PREFIX) == expect
    assert {i: mi.load_hooks(mem).get(i) for i in R1_CURATED} == hooks_before


# ---- R2 ---------------------------------------------------------------------------------------

R2_A = ["f11", "f09", "f07", "f05", "f03", "f01"]       # class A in rank order: the newest first
R2_B = ["f00", "f02", "f04", "f06", "f08", "f10"]


def _r2_dir(d: Path) -> None:
    """A marked dir: 12 classified rules with spread `created` (f11 the newest) at equal virtual
    scores, one newer unclassified rule, 30 project notes."""
    _organise(d)
    for i in range(12):
        _fb(d, True, f"feedback_f{i:02d}", hook=f"rule hook {i:02d}",
            created=f"2026-{i + 1:02d}-01")
    _fb(d, True, "feedback_unfiled", hook="unfiled hook", title="Unfiled rule",
        created="2026-12-02")
    for i in range(30):
        _gm(d, "project", f"project_p{i:02d}", mtype="project",
            body=f"project note {i:02d} with some prose to cost characters",
            created=f"2026-0{1 + i % 9}-1{i % 9}")
    write_feedback_map(d, [("Rules A", "rules-a", [f"feedback_{i}" for i in R2_A]),
                           ("Rules B", "rules-b", [f"feedback_{i}" for i in R2_B])])


@pytest.mark.parametrize("budget", [2400, 750])
def test_in_a_marked_dir_no_feedback_memory_folds_by_age(tmp_path, budget):
    """R2 / D3 (267-S1, bug-398): under a budget that folds the project notes and then the age
    fold would take the NEWEST feedback first (every feedback memory has the same virtual score),
    classified rules are never folded by age: the newest-created rule, ranked first in its class,
    stays named; under a tighter budget the class lines give lessons lowest rank first (a prefix of
    the map's order), the type-fold line counts exactly the classified memories no class line
    shows, and the unclassified rule keeps its own line. Mutant: classified feedback folded by
    `created`."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    mem = tmp_path / "mem"
    mem.mkdir()
    _r2_dir(mem)
    r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3",
                        env={"RMX_MEMORY_INDEX_CHARS": str(budget)})
    assert r.returncode == 0, r.stderr[-2000:]
    text = (mem / "MEMORY.md").read_text(encoding="utf-8")
    assert len(text) <= budget, (len(text), budget)
    cls = _lines_with(text, FB_PREFIX)
    assert [(ln.split("](")[0]) for ln in cls] == [f"{FB_PREFIX}Rules A", f"{FB_PREFIX}Rules B"], (
        f"the newest feedback memory was folded by age (267-S1); no class lines:\n{text}")
    shown = []
    for ln, order in zip(cls, (R2_A, R2_B)):
        ids, more = class_items(ln)
        assert ids == order[:len(ids)] and len(ids) >= 1, (ln, "lowest rank drops first")
        assert more == len(order) - len(ids), ln
        shown.append(ids)
    assert "f11" in shown[0], "the newest rule, ranked first, stays named"
    assert "](feedback/feedback_unfiled.md)" in text, "an unclassified rule keeps its own line"
    hidden = 12 - sum(len(s) for s in shown)
    fold = [mm for mm in map(mi.ROUTES["type-fold"].match, text.splitlines())
            if mm and mm["mtype"] == "feedback"]
    if budget == 2400:
        assert hidden == 0 and not fold, text
    else:
        assert hidden > 0, f"the tight budget must make the class lines give:\n{text}"
        assert len(fold) == 1 and int(fold[0]["n"]) == hidden, (hidden, fold, text)
        assert int(fold[0]["k"]) >= 13, fold[0].string


# ---- R3 ---------------------------------------------------------------------------------------

def _r3_dir(d: Path, marked: bool) -> None:
    """Both maps on one dir: 6 impression lessons and 6 feedback lessons in two classes each, every
    gist or hook long enough to be cut by a shrinking budget, and 8 project notes."""
    if marked:
        _organise(d)
    rows = [{"class": c, "rank": k, "lesson": f"impression_bsd_{c.lower()}_{k}", "citations": 0,
             "gist": f"impression gist {c} number {k} that is long enough to be cut by the budget"}
            for c in ("SA-1", "SA-6") for k in (1, 2, 3)]
    for r in rows:
        _gm(d, "impressions", r["lesson"], mtype="impression")
    write_class_map(d, rows, empty=())
    ids = [f"feedback_g{i}" for i in range(6)]
    for i, mid in enumerate(ids):
        _fb(d, marked, mid, hook=f"feedback hook number {i} that is long enough to be cut by it")
    write_feedback_map(d, [("Rules A", "rules-a", ids[:3]), ("Rules B", "rules-b", ids[3:])])
    for i in range(8):
        _gm(d, "project" if marked else "", f"project_p{i}", mtype="project",
            body=f"project note {i} with some prose to cost characters")


def _shown_in(text: str, prefix: str) -> int:
    return sum(len(class_items(ln)[0]) for ln in _lines_with(text, prefix))


@pytest.mark.parametrize("marked", [False, True], ids=["flat", "marked"])
def test_class_lines_give_impressions_first_then_feedback(tmp_path, marked):
    """R3 / D3: under a shrinking `max_chars`, once the project notes are folded the class lines
    give impressions first (gists cut, then lessons dropped), then feedback: no feedback lesson
    drops while an impression lesson is still shown. The sweep must see both phases: impression
    lessons dropping with every feedback lesson shown, and feedback lessons dropping after.
    Mutant: one pool of lessons dropped by rank across both kinds."""
    d = tmp_path / "memory"
    d.mkdir()
    _r3_dir(d, marked)
    full = mi.render(d, max_chars=10 ** 6)
    assert _shown_in(full, FB_PREFIX) == 6 and _shown_in(full, IMP_PREFIX) == 6, (
        f"no `{FB_PREFIX}` class lines:\n{full}")
    saw_impressions_first = saw_feedback_drop = False
    for budget in range(len(full), 100, -30):
        text = mi.render(d, max_chars=budget)
        imp, fb = _shown_in(text, IMP_PREFIX), _shown_in(text, FB_PREFIX)
        if fb < 6:
            assert imp == 0, (budget, imp, fb, text)
        saw_impressions_first |= imp < 6 and fb == 6
        saw_feedback_drop |= fb < 6
    assert saw_impressions_first and saw_feedback_drop, (saw_impressions_first, saw_feedback_drop)


# ---- R5 ---------------------------------------------------------------------------------------

R5_CLASSES = [("Process", "process", ["feedback_a_rule", "feedback_b_rule"]),
              ("Tests", "tests", ["feedback_d_rule"])]
R5_FILED = ("feedback_a_rule", "feedback_b_rule", "feedback_d_rule")


def _r5_dir(d: Path, marked: bool = False) -> None:
    if marked:
        _organise(d)
    for mid in R5_FILED:
        _fb(d, marked, mid, hook=f"hook of {mid}")
    write_feedback_map(d, R5_CLASSES)


def _r5_loose(d: Path) -> None:
    _fb(d, False, "feedback_zz_loose", hook="a rule in no class")


def _r5_twice(d: Path) -> None:
    write_feedback_map(d, [R5_CLASSES[0], ("Tests", "tests", ["feedback_d_rule", "feedback_a_rule"])])


def _r5_stale(d: Path) -> None:
    write_feedback_map(d, [R5_CLASSES[0],
                           ("Tests", "tests", ["feedback_d_rule", "feedback_zz_gone"])])


def _r5_not_feedback(d: Path) -> None:
    _gm(d, "", "project_zz_notes", mtype="project", body="a project note")
    write_feedback_map(d, [R5_CLASSES[0],
                           ("Tests", "tests", ["feedback_d_rule", "project_zz_notes"])])


def _r5_unreadable(d: Path) -> None:
    write_feedback_map(d, body="Just prose.\n")


# case -> (the dir's edit, marked dir, what the output must name)
R5_CASES = {
    "no-class": (_r5_loose, False, ["zz_loose"]),
    "two-classes": (_r5_twice, False, ["a_rule"]),
    "stale-lesson": (_r5_stale, False, ["zz_gone"]),
    "non-feedback-lesson": (_r5_not_feedback, False, ["zz_notes"]),
    "unreadable-map": (_r5_unreadable, False, ["reference_feedback_classes.md", "no class sections"]),
    "marked-dir-without-a-map": (None, True, ["reference_feedback_classes.md"]),
}


def _check_cli(mem: Path):
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod

    return CliRunner().invoke(cli_mod.main, ["memory", "index", str(mem), "--check"])


@pytest.mark.parametrize("case", sorted(R5_CASES))
def test_the_check_fails_on_a_feedback_memory_not_classed_once(tmp_path, case):
    """R5 / D4 / Q190: `rmx memory index <memdir> --check`, over an index that is in sync with its
    files, still exits 1 and prints one line naming each finding: a feedback memory in no class, in
    two, a lesson naming no memory file, a lesson that is not feedback, an unreadable map (its path
    and the reason), a marked dir with feedback memories and no map. The verdict is the finding,
    never the drift (`STALE` is not printed). Mutants: a finding class dropped from `check_classes`."""
    edit, marked, needles = R5_CASES[case]
    mem = tmp_path / "mem"
    mem.mkdir()
    _r5_dir(mem, marked)
    if edit is not None:
        edit(mem)
    else:
        (mem / FB_MAP_REL).unlink()
    mi.write(mem, out=io.StringIO())
    r = _check_cli(mem)
    assert "STALE" not in r.output, r.output
    assert r.exit_code == 1 and all(n in r.output for n in needles), (
        f"exit {r.exit_code}, wanted a finding naming {needles}:\n{r.output}")


@pytest.mark.parametrize("case", ["complete-map", "flat-dir-without-a-map"])
def test_the_check_passes_where_every_feedback_memory_is_classed_or_no_map_is_needed(
        tmp_path, case):
    """R5's guard cases (green at HEAD, must stay so): a complete map exits 0, and a flat dir
    without a map is unchanged (Q190), `in sync`."""
    mem = tmp_path / "mem"
    mem.mkdir()
    _r5_dir(mem)
    if case == "flat-dir-without-a-map":
        (mem / FB_MAP_REL).unlink()
    mi.write(mem, out=io.StringIO())
    r = _check_cli(mem)
    assert r.exit_code == 0 and "in sync" in r.output, r.output


# ---- R6 ---------------------------------------------------------------------------------------

# The census of 26.7 AC-S8 extended: the graph op's `successors` ({target: [sources]}) are
# `supersede.py`'s mapping of the `amends` and `supersedes` edges of `build_synthetic`; a SECTION
# target (`feedback_sec`) is not a memory, so its edge maps to nothing.
SYN_SUCCESSORS = {"feedback_old": ["feedback_new"], "feedback_old2": ["feedback_new2"],
                  "feedback_am_old": ["feedback_am_new"]}
SYN_PAIRS = ["feedback_new", "feedback_old", "feedback_new2", "feedback_old2",
             "feedback_sec", "feedback_sec_new", "feedback_encoded",
             "feedback_am_new", "feedback_am_old"]


def _syn_classes(swap: "tuple | None" = None) -> list:
    """Every feedback memory of `build_synthetic` in one of three classes; the third holds the
    pairs, successors above their targets, except the pair `swap` puts target first."""
    pairs = list(SYN_PAIRS)
    if swap:
        a, b = pairs.index(swap[0]), pairs.index(swap[1])
        pairs[a], pairs[b] = pairs[b], pairs[a]
    return [("Rules A", "rules-a", SYN_FEEDBACK[:10]), ("Rules B", "rules-b", SYN_FEEDBACK[10:]),
            ("Pairs", "pairs", pairs)]


def _syn_cross_classes(target_first: bool) -> list:
    """`_syn_classes()` with the `amends` pair split across classes (Q195): the target ends
    `Rules A`, the successor leads `Pairs` (`target_first`), or the other way round."""
    classes = _syn_classes()
    pairs = [m for m in classes[2][2] if m not in ("feedback_am_new", "feedback_am_old")]
    a, b = ("feedback_am_old", "feedback_am_new") if target_first else (
        "feedback_am_new", "feedback_am_old")
    return [("Rules A", "rules-a", [*classes[0][2], a]), classes[1],
            ("Pairs", "pairs", [b, *pairs])]


def _names(out: str, mid: str) -> bool:
    """Whether `out` names memory `mid`, by its id or its id without `feedback_` (the class lines'
    short form), as a whole token."""
    short = mid[len("feedback_"):]
    return bool(re.search(rf"(?<![A-Za-z0-9_])(?:feedback_)?{re.escape(short)}(?![A-Za-z0-9_])",
                          out))


@pytest.mark.parametrize("verb", ["amends", "supersedes", "cross-class"])
def test_the_check_fails_a_successor_ranked_below_its_target(tmp_path, syn_fresh, verb):
    """R6 / D1 / D4 / Q195: the snapshot records `successors` from the graph op (`supersede.py`'s
    mapping, never a second parse); with a successor ranked below the rule it `amends` or
    `supersedes`, `rmx memory index --check` (after `rmx save-state` on a real daemon's graph)
    exits 1 naming the pair and no other; reordered, exit 0 with the ranking leg run. In a flat
    dir no graph is read: the check says `ranking: not checked`, which is not a pass. Mutant: the
    ranking leg skipped when `successors` exist.

    `cross-class` (Q195, L440) is the guard case, green at base: an `amends` pair whose successor
    and target sit in DIFFERENT classes has no rank rule across classes, so `--check` exits 0
    with the ranking leg run, in either class order. Mutant: a rank rule applied across classes."""
    from tests import task21_1_support as h

    if verb == "cross-class":
        root, mem, _part, _d = syn_fresh()
        for target_first in (True, False):
            write_feedback_map(mem, _syn_cross_classes(target_first))
            r, _t = _save_state(root, mem, "--no-sync")
            assert r.returncode == 0, r.stderr[-2000:]
            res = h.run_rmx(["memory", "index", str(mem), "--check"], root=root, timeout=300)
            out = res.stdout + res.stderr
            assert res.returncode == 0 and "ranking: not checked" not in out, (
                target_first, res.returncode, out[-2000:])
            assert json.loads((mem / SNAP).read_text()).get("successors") == SYN_SUCCESSORS
        return

    pair = ("feedback_am_new", "feedback_am_old") if verb == "amends" else (
        "feedback_new", "feedback_old")
    other = {"feedback_new2", "feedback_old2", "feedback_am_new", "feedback_am_old",
             "feedback_new", "feedback_old"} - set(pair)

    root, mem, _part, _d = syn_fresh()
    write_feedback_map(mem, _syn_classes(swap=pair))
    r, _t = _save_state(root, mem, "--no-sync")
    assert r.returncode == 0, r.stderr[-2000:]
    bad = h.run_rmx(["memory", "index", str(mem), "--check"], root=root, timeout=300)
    out = bad.stdout + bad.stderr
    assert bad.returncode == 1 and "STALE" not in out, (bad.returncode, out[-2000:])
    snap = json.loads((mem / SNAP).read_text())
    assert snap.get("successors") == SYN_SUCCESSORS, snap.get("successors")
    assert all(_names(out, m) for m in pair), f"the pair {pair} is not named:\n{out[-2000:]}"
    assert not any(_names(out, m) for m in other), f"another pair is named:\n{out[-2000:]}"
    assert "ranking: not checked" not in out, out[-2000:]

    write_feedback_map(mem, _syn_classes())
    r, _t = _save_state(root, mem, "--no-sync")
    assert r.returncode == 0, r.stderr[-2000:]
    good = h.run_rmx(["memory", "index", str(mem), "--check"], root=root, timeout=300)
    out = good.stdout + good.stderr
    assert good.returncode == 0 and "ranking: not checked" not in out, (good.returncode, out[-2000:])

    # flat: no graph is read, so the ranking is not judged, and the check says so
    flat = tmp_path / "flat"
    flat.mkdir()
    _r5_dir(flat)
    mi.write(flat, out=io.StringIO())
    fr = _check_cli(flat)
    assert fr.exit_code == 0 and "ranking: not checked" in fr.output, fr.output


# ---- R7 ---------------------------------------------------------------------------------------

R7_CLASSES = [("Process", "process", ["feedback_a_rule", "feedback_b_rule"])]


@pytest.mark.parametrize("marked", [False, True], ids=["flat", "marked"])
def test_unclassified_feedback_is_named_on_one_note_line(tmp_path, marked):
    """R7 / D4: with two feedback memories in no class, `rmx save-state` writes ONE `- index note:`
    line for the map, at most `CLASS_LINE_CHARS`, naming the count, the ids and the map's path; the
    command's printed report names them too; once they are classed the note is gone. The note is
    in the index because `MEMORY.md` is the one surface every session loads (0904-CF1). Mutant: the
    finding on stderr only."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    mem = tmp_path / "mem"
    mem.mkdir()
    if marked:
        _organise(mem)
    for mid in ("feedback_a_rule", "feedback_b_rule"):
        _fb(mem, marked, mid, hook=f"hook of {mid}")
    for mid in ("feedback_zz_one", "feedback_zz_two"):
        _fb(mem, marked, mid, hook=f"hook of {mid}")
    write_feedback_map(mem, R7_CLASSES)
    r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3")
    assert r.returncode == 0, r.stderr[-2000:]
    text = (mem / "MEMORY.md").read_text(encoding="utf-8")
    note = _note_lines(text, "reference_feedback_classes.md")
    assert len(note) == 1, f"no index note line naming the map:\n{text}"
    assert len(note[0]) <= mi.CLASS_LINE_CHARS, (len(note[0]), note[0])
    assert re.search(r"\b2\b", note[0]) and "zz_one" in note[0] and "zz_two" in note[0], note[0]
    said = r.stdout + r.stderr
    assert "zz_one" in said and "zz_two" in said, said[-2000:]
    write_feedback_map(mem, [("Process", "process",
                              ["feedback_a_rule", "feedback_b_rule", "feedback_zz_one",
                               "feedback_zz_two"])])
    r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3")
    assert r.returncode == 0, r.stderr[-2000:]
    assert not _note_lines((mem / "MEMORY.md").read_text(encoding="utf-8"),
                           "reference_feedback_classes.md")


# ---- the SessionStart bridge, R8 and R9 ---------------------------------------------------------

def _session_start_bridge(root: Path) -> list:
    """Run the GENERATED SessionStart bridge command (`rmx ingest-gmd --as-memory --detach <the
    store's memory dir>`) as Claude Code does, then wait for its detached job through the daemon's
    job table; returns the finished jobs."""
    from refmatrix import daemon as dm
    from tests import task21_1_support as h

    cmd = h.generated_cmd(root, "SessionStart", "ingest-gmd --as-memory --detach")
    r = h.run_hook(cmd, root=root, timeout=300)
    assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        res = dm.call(root, "ingest_gmd_status", {}, timeout=10, retries=0)
        jobs = (res.get("result") or {}).get("jobs") or []
        if jobs and all(j.get("status") in ("done", "error") for j in jobs):
            assert all(j.get("status") == "done" for j in jobs), jobs
            return jobs
        time.sleep(0.1)
    pytest.fail("the detached SessionStart bridge job never finished")


def _syn_feedback_ids(extra=()) -> list:
    return [*SYN_FEEDBACK, "feedback_old", "feedback_new", "feedback_old2", "feedback_new2",
            "feedback_sec", "feedback_sec_new", "feedback_encoded", "feedback_am_old",
            "feedback_am_new", *extra]


def test_the_sessionstart_bridge_renders_class_lines_and_drops_a_superseded_lesson(syn_fresh):
    """R8 / D3 / 26.7 AC-E: a memory written this session `supersedes` a classified one; the
    generated SessionStart bridge command, waited on through its job, renders the index from the
    writer's graph: the superseded lesson is on no class line and in no count (`(+N more)`
    included, for the superseded and the encoded memories too), its successor is named, and
    `--check-reach` is ok: every classified memory is named or returned by the feedback type route.
    Mutant: a no-line lesson on its class line."""
    from tests import task21_1_support as h

    root, mem, _part, _d = syn_fresh()
    target = SYN_FEEDBACK[5]
    _gm(mem, "feedback", "feedback_newest", title="Newest rule", mtype="feedback",
        body="the newest rule", rels=[("supersedes", target)])
    ids = _syn_feedback_ids(["feedback_newest"])
    write_feedback_map(mem, [(f"Rules {n}", f"rules-{n}", ids[i:i + 3])
                             for n, i in enumerate(range(0, len(ids), 3))])
    _session_start_bridge(root)
    text = (mem / "MEMORY.md").read_text(encoding="utf-8")
    cls = _lines_with(text, FB_PREFIX)
    assert cls, f"no `{FB_PREFIX}` class line:\n{text}"
    shown = [i for ln in cls for i in class_items(ln)[0]]
    more = sum(class_items(ln)[1] for ln in cls)
    gone = {target, *SYN_NO_LINE}
    assert target[len("feedback_"):] not in shown and "newest" in shown, shown
    assert not {m[len("feedback_"):] for m in gone} & set(shown), (gone, shown)
    assert len(shown) + more == len(ids) - len(gone), (len(shown), more, len(ids), gone)
    assert f"{target}.md" not in text, text
    rr = h.run_rmx(["memory", "index", "--check-reach", str(mem)], root=root, timeout=600)
    assert rr.returncode == 0 and ": ok" in rr.stdout, (rr.stdout[-2000:], rr.stderr[-2000:])


# ---- R9 ---------------------------------------------------------------------------------------

BAD_MAP_REASON = "no class sections"
MAP_OF = {"feedback": "reference_feedback_classes.md",
          "impression": "reference_impression_classes.md"}


def _bad_map(d: Path, kind: str) -> None:
    if kind == "feedback":
        write_feedback_map(d, body="Just prose.\n")
    else:
        write_class_map(d, body="Just prose.\n")


@pytest.mark.parametrize("kind", ["feedback", "impression"])
@pytest.mark.parametrize("where", ["save-state-flat", "bridge-marked"])
def test_an_unreadable_class_map_falls_back_and_says_so_in_the_index(tmp_path, request, kind,
                                                                      where):
    """R9 / D5 / Q194: an unreadable map takes every memory of its kind as unclassified (feedback:
    own lines, none folded; impressions: today's single pointer line), and the index carries ONE
    `- index note:` line naming the map and the reason; the write's report carries it too
    (`rmx save-state` prints it, the bridge's job report holds it). A curation slip never empties
    the index and is never stderr-only. Mutant: the reason on stderr only."""
    name = MAP_OF[kind]
    if where == "save-state-flat":
        root = Path(os.environ["REFMATRIX_ROOT"])
        mem = tmp_path / "mem"
        mem.mkdir()
        class_fixture(mem)
        for mid in ("feedback_x_one", "feedback_x_two"):
            _fb(mem, False, mid, hook=f"hook of {mid}")
        _bad_map(mem, kind)
        r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3")
        assert r.returncode == 0, r.stderr[-2000:]
        said = r.stdout + r.stderr
        text = (mem / "MEMORY.md").read_text(encoding="utf-8")
        own = ["](feedback_x_one.md)", "](feedback_x_two.md)"]
        if kind == "impression":
            assert TODAY_IMPS.format(n=4) in text.splitlines(), text
    else:
        root, mem, _part, _d = request.getfixturevalue("syn_fresh")()
        _bad_map(mem, kind)
        jobs = _session_start_bridge(root)
        said = "\n".join(str((j.get("result") or {}).get("report") or "") for j in jobs)
        text = (mem / "MEMORY.md").read_text(encoding="utf-8")
        own = [f"](feedback/{m}.md)" for m in SYN_FEEDBACK]
        if kind == "impression":
            assert "- [ch-bsd impressions (8)](impressions/)" in text, text
    note = _note_lines(text, name)
    assert len(note) == 1 and BAD_MAP_REASON in note[0], f"no index note line naming {name}:\n{text}"
    assert name in said and BAD_MAP_REASON in said, f"the write's report omits the map:\n{said[-2000:]}"
    assert FB_PREFIX not in text and "feedback memories folded" not in text, text
    if kind == "feedback":
        assert all(o in text for o in own), f"a feedback memory lost its own line:\n{text}"


# ---- R10 --------------------------------------------------------------------------------------

_SRC_DIR = Path(mi.__file__).parent
_MAP_PATH_RE = re.compile(r"reference_[a-z0-9]+_classes\.md")
_CLASS_LINE_RX = r"\]\(([^)#]+)#"            # the capture a class-line regex carries
_READER_ARGS = ["memdir", "kind"]            # D2: `_read_class_map(memdir, kind)`


def _str_of(node) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value for v in node.values
                       if isinstance(v, ast.Constant) and isinstance(v.value, str))
    return ""


def _class_map_breaches(sources: dict) -> list:
    """D2's one-reader rule over `{file name: source}`: `_read_class_map` and `_class_map` are
    defined once each, in `memory_index.py`, both `(memdir, kind)`; a `reference_*_classes.md`
    string literal (a docstring is prose) appears once in all of `src/`, in `memory_index.py`; no
    second `re` call carries a class-line pattern."""
    out: list = []
    literals: dict = {}
    defs: dict = {"_read_class_map": [], "_class_map": []}
    regexes: list = []
    for name, src in sources.items():
        tree = ast.parse(src)
        docs = {id(n.body[0].value) for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                for lit in _MAP_PATH_RE.findall(n.value):
                    literals.setdefault(lit, []).append(f"{name}:{n.lineno}")
            if isinstance(n, ast.FunctionDef) and n.name in defs:
                defs[n.name].append((name, n))
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and isinstance(n.func.value, ast.Name) and n.func.value.id == "re"
                    and n.args and _CLASS_LINE_RX in _str_of(n.args[0])):
                regexes.append(f"{name}:{n.lineno}")
    for lit, at in sorted(literals.items()):
        if len(at) > 1 or any(not a.startswith("memory_index.py:") for a in at):
            out.append(f"path literal {lit} at {', '.join(at)}: one table row, no other copy")
    for fn, found in defs.items():
        where = [f"{n}:{f.lineno}" for n, f in found]
        if len(found) != 1 or found[0][0] != "memory_index.py":
            out.append(f"{fn} is defined {len(found)} times ({', '.join(where)}): one reader")
        elif [a.arg for a in found[0][1].args.args] != _READER_ARGS:
            out.append(f"{fn} takes {[a.arg for a in found[0][1].args.args]}, not {_READER_ARGS}")
    if len(regexes) > 1:
        out.append(f"{len(regexes)} class-line regexes ({', '.join(regexes)}): one `_CLASS_RE`")
    return out


def test_one_class_map_reader_serves_every_kind(tmp_path):
    """R10 / D2: `CLASS_MAPS` holds both kinds (path, label, id prefix), one `_read_class_map(memdir,
    kind)` reads either map and one `_class_map(memdir, kind)` is its fallback; a guard over `src/`
    holds the rest: no second reader, no `reference_*_classes.md` literal beside the table, no second
    class-line regex. Planted must-fail: a second module with its own reader, path literal and
    regex trips each rule. Mutant: a second map reader."""
    maps = mi.CLASS_MAPS
    assert sorted(maps) == ["feedback", "impression"], sorted(maps)
    for kind, want in (("impression", ("reference/reference_impression_classes.md", "ch-bsd",
                                       "impression_bsd_")),
                       ("feedback", (FB_MAP_REL, "feedback", "feedback_"))):
        row = repr(maps[kind])
        assert all(w in row for w in want), (kind, row)
    d = tmp_path / "memory"
    d.mkdir()
    write_class_map(d)
    write_feedback_map(d, R1_CLASSES)
    assert [t for t, _s, _l in mi._read_class_map(d, "impression")][:2] == [
        TITLES["SA-1"], TITLES["SA-6"]]
    assert [(t, [i for i, _g in ls]) for t, _s, ls in mi._read_class_map(d, "feedback")] == [
        (t, ids) for t, _s, ids in R1_CLASSES]
    assert mi._class_map(d, "feedback") == mi._read_class_map(d, "feedback")
    planted = {
        "planted.py": 'import re\nPATH = "reference/reference_planted_classes.md"\n'
                      'RX = re.compile(r"^- \\[x: [^\\]]*\\]\\(([^)#]+)#[^)]*\\)")\n'
                      "def _read_class_map(memdir, kind):\n    return None\n"}
    real = {p.relative_to(_SRC_DIR).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(_SRC_DIR.rglob("*.py"))}
    got = _class_map_breaches({**real, **planted})
    assert any("path literal reference_planted_classes.md" in g for g in got), got
    assert any("_read_class_map is defined 2 times" in g for g in got), got
    assert any("class-line regexes" in g for g in got), got
    assert _class_map_breaches(real) == []


# ---- CF1 R6 (0904-CF1; spec D5, bug-497): every class-map finding is on the note line ------------
#
# `_map_findings` is the one judge both surfaces read (26.10 D4): the `- index note:` line of
# MEMORY.md, the one surface every session loads (stderr on the hook path reaches no one), and
# `rmx memory index --check`. At HEAD two findings reach neither: an impression map's lesson that
# names no memory (said on stderr only; `--check` reads "in sync") and the missing feedback map
# of a marked dir (`--check` only). Each surface is the command a user's hook runs: save-state
# over a flat dir, the bridge (`rmx ingest-gmd --as-memory`, through the store's daemon) over
# the store's marked memory dir.

CF1_STALE = "impression_bsd_gone_one"


@pytest.fixture(scope="module")
def bridge_marked():
    """A store served by a real sandbox daemon whose project memory dir is MARKED (`.memory-layout`):
    the only dir the bridge writes an index into. Each case clears and refills the dir."""
    import rmx_sandbox
    from tests import task21_1_support as h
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
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1")
    try:
        yield root, mem
    finally:
        d.stop()
        import shutil
        shutil.rmtree(mem, ignore_errors=True)
        rmx_sandbox.remove_tree(root.parent)


def _cf1_fill(mem: Path, case: str, marked: bool) -> None:
    """`case` = stale-lesson: an impression class map with one lesson naming no memory file;
    missing-map: two feedback memories and no feedback class map (a marked dir)."""
    if marked:
        _organise(mem)
    if case == "stale-lesson":
        class_fixture_impressions = ("impression_bsd_my_fix_needs_measuring",
                                     "impression_bsd_ledger_2026_11_09",
                                     "impression_bsd_guard_cannot_fire")
        for name in class_fixture_impressions:
            _mem(mem / "impressions", name, title=name, mtype="impression")
        write_class_map(mem, [*ROWS, {"class": "SA-6", "rank": 2, "lesson": CF1_STALE,
                                      "citations": 0, "gist": "a lesson whose file was removed"}])
    else:
        for mid in ("feedback_a_rule", "feedback_b_rule"):
            _fb(mem, marked, mid, hook=f"hook of {mid}")


_CF1_CASES = {
    "stale-lesson / save-state flat": ("stale-lesson", "save-state"),
    "stale-lesson / bridge marked": ("stale-lesson", "bridge"),
    "missing-map / bridge marked": ("missing-map", "bridge"),
}


@pytest.mark.parametrize("case", list(_CF1_CASES))
def test_every_class_map_finding_is_on_the_note_line(case, tmp_path, request):
    """R6 (spec #red, D5). The finding is ONE `- index note:` line of the index the writer
    wrote (at most `CLASS_LINE_CHARS`, naming the map and the finding); `rmx memory index <dir>
    --check` exits 1 naming it; and the stale lesson's one stderr line stays (`--check` run).
    Mutant GREEN kills: the stale finding on stderr only.
    HEAD: stale lesson: `--check` exits 0 and says `in sync`; missing map: no note line
    naming the map."""
    from tests import task21_1_support as h

    finding, surface = _CF1_CASES[case]
    if surface == "save-state":
        root = Path(os.environ["REFMATRIX_ROOT"])
        mem = tmp_path / "mem"
        mem.mkdir()
        _cf1_fill(mem, finding, marked=False)
        r, _t = _save_state(root, mem, "--no-sync", "--timeout", "3")
        assert r.returncode == 0, r.stderr[-2000:]
    else:
        import shutil
        root, mem = request.getfixturevalue("bridge_marked")
        for child in mem.iterdir():
            shutil.rmtree(child) if child.is_dir() else child.unlink()
        _cf1_fill(mem, finding, marked=True)
        r = h.run_rmx(["ingest-gmd", "--as-memory", str(mem)], root=root, timeout=600)
        assert r.returncode == 0, (r.stdout[-2000:], r.stderr[-2000:])
    text = (mem / "MEMORY.md").read_text(encoding="utf-8")
    chk = h.run_rmx(["memory", "index", str(mem), "--check"], root=root, timeout=300)
    out = chk.stdout + chk.stderr

    if finding == "stale-lesson":
        map_rel, named = "reference_impression_classes.md", "gone_one"
        assert chk.returncode == 1 and named in out, (
            f"{case}: `--check` does not fail on a lesson that names no memory: "
            f"rc={chk.returncode} {out[-1200:]!r}")
        said = [ln for ln in chk.stderr.splitlines() if "name no memory file" in ln]
        assert len(said) == 1 and CF1_STALE in said[0], (
            f"{case}: the stale lesson's stderr line is not said once: {said}")
    else:
        map_rel, named = "reference_feedback_classes.md", "missing"
    notes = _note_lines(text, map_rel)
    assert len(notes) == 1, f"{case}: want ONE note line naming {map_rel}:\n{text}"
    assert len(notes[0]) <= mi.CLASS_LINE_CHARS, (len(notes[0]), notes[0])
    assert named in notes[0], f"{case}: the note names no finding: {notes[0]!r}"
    if finding == "missing-map":
        assert "missing (2 feedback memories)" in notes[0], notes[0]
        assert chk.returncode == 1 and map_rel in out and "missing" in out, (
            f"{case}: `--check` does not name the missing map: rc={chk.returncode} {out[-1200:]!r}")
