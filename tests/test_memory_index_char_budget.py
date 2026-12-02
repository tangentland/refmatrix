"""bug-045 (ch-bsd #b-1/#b-2): the index is capped in the unit the loader cuts in,
and it stops writing to the MCP channel.

#b-1. bug-042 capped LINES (`MAX_LINES = 200`). The loader that truncates
`MEMORY.md` does not count lines — it counts CHARACTERS against a ~24.4 KiB
budget. So the cap sat on a dimension nothing enforces, `--check` reported "in
sync", and 38 entries stayed unreachable through the surface whose entire job is
to reach them.

The unit was settled by measurement, not by argument. The live index is 197
lines / 31,607 bytes / 31,043 chars, and the session banner reads "MEMORY.md is
30.3KB (limit: 24.4KB) … 38 of 197 lines were cut off, starting at line 160":

    unit=bytes  budget=24.4 KiB -> first line past budget = 157, 41 cut
    unit=chars  budget=24.4 KiB -> first line past budget = 160, 38 cut   <-- banner
    chars/1024 = 30.3 KiB                                                 <-- banner

Characters reproduce BOTH banner numbers exactly; bytes reproduce neither. (The
audit that found the defect prescribed a BYTE cap — right defect, wrong unit.
Recorded here because the next reader will otherwise re-derive it.)

#b-2. `write()` defaulted its report to stdout. `rmx mcp` speaks JSON-RPC on
stdout, and save-state calls `write()` without an `out=`, so a line reading
`MEMORY.md: 1 -> 2 lines` lands mid-protocol. The failure branch three lines up
already used stderr; only the success path was wrong.
"""
from __future__ import annotations

import io
import json
import sys

import pytest

from refmatrix import memory_index as mi


def _memdir(tmp_path, n: int, *, hook_chars: int = 120, kind: str = "project",
            title_chars: int = 0, start: int = 0):
    d = tmp_path / "memory"
    d.mkdir(exist_ok=True)
    for i in range(start, start + n):
        title = f"Entry {i:04d}" + (" " + "t" * title_chars if title_chars else "")
        (d / f"{kind}_entry_{i:04d}.md").write_text(
            "---\n"
            'gmd: "0.1"\n'
            f"id: {kind}_entry_{i:04d}\n"
            f'title: "{title}"\n'
            "metadata:\n"
            f"  type: {kind}\n"
            f"  created: 2026-09-{(i % 28) + 1:02d}\n"
            "---\n\n"
            f"# Entry {i:04d} {{#root}}\n\n"
            + ("x" * hook_chars) + "\n",
            encoding="utf-8",
        )
    return d


def test_render_stays_inside_the_char_budget(tmp_path):
    """The property that actually matters: what render() returns must survive
    the loader whole."""
    d = _memdir(tmp_path, 400)
    text = mi.render(d)
    assert len(text) <= mi.MAX_INDEX_CHARS, (
        f"rendered index is {len(text)} chars, over the "
        f"{mi.MAX_INDEX_CHARS}-char budget — the tail is unreachable"
    )


def test_the_budget_is_counted_in_characters_not_bytes(tmp_path):
    """A multi-byte index must not be folded as if it were ASCII. Every hook
    here is em-dashes (3 bytes, 1 char); counting bytes would fold ~3x too
    hard and silently drop entries that fit."""
    d = _memdir(tmp_path, 120, hook_chars=0)
    for i, p in enumerate(sorted(d.glob("*.md"))):
        p.write_text(
            p.read_text(encoding="utf-8").replace("x" * 0, "") + ("—" * 100) + "\n",
            encoding="utf-8",
        )
    text = mi.render(d)
    assert len(text) <= mi.MAX_INDEX_CHARS
    # The real assertion: we did not fold as if bytes were the unit. A byte cap
    # would leave the char length far under budget on a 3-bytes-per-char index.
    assert len(text.encode("utf-8")) > mi.MAX_INDEX_CHARS, (
        "test is not exercising the multi-byte case"
    )


def test_a_small_index_is_not_folded_at_all(tmp_path):
    """The cap must not fire when there is nothing to cap, or every session
    pays a fold it did not need."""
    d = _memdir(tmp_path, 5)
    text = mi.render(d)
    assert "folded" not in text
    assert len([l for l in text.splitlines() if l.startswith("- [")]) == 5


def test_check_agrees_with_the_char_budget(tmp_path):
    """`--check` reporting "in sync" on an index the loader truncates is the
    exact failure of bug-042: the gate must measure what the loader measures."""
    d = _memdir(tmp_path, 400)
    mi.write(d, out=io.StringIO())
    assert mi.check(d) is True
    assert len((d / mi.INDEX_NAME).read_text(encoding="utf-8")) <= mi.MAX_INDEX_CHARS


def test_write_reports_to_stderr_not_stdout_by_default(tmp_path, capsys):
    """stdout is the MCP JSON-RPC channel. save-state calls write() with no
    `out=`, so the default is what lands mid-protocol."""
    d = _memdir(tmp_path, 3)
    mi.write(d)
    cap = capsys.readouterr()
    assert cap.out == "", f"write() wrote to stdout: {cap.out!r}"
    assert mi.INDEX_NAME in cap.err


def test_write_empty_dir_notice_also_avoids_stdout(tmp_path, capsys):
    """The no-entries branch was already correct; keep it that way."""
    d = tmp_path / "memory"
    d.mkdir()
    mi.write(d)
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "no memory files found" in cap.err


def test_an_explicit_out_still_wins(tmp_path):
    """The CLI passes stdout deliberately; that path must keep working."""
    d = _memdir(tmp_path, 3)
    buf = io.StringIO()
    mi.write(d, out=buf)
    assert mi.INDEX_NAME in buf.getvalue()


def test_the_char_budget_is_overridable(tmp_path, monkeypatch):
    """The number belongs to the harness that loads the file, not to rmx, so it
    must be settable without a release."""
    monkeypatch.setenv("RMX_MEMORY_INDEX_CHARS", "900")
    import importlib
    mod = importlib.reload(mi)
    try:
        d = _memdir(tmp_path, 100)
        text = mod.render(d)
        assert len(text) <= 900
    finally:
        monkeypatch.delenv("RMX_MEMORY_INDEX_CHARS", raising=False)
        importlib.reload(mi)


def test_a_budget_that_cannot_be_met_is_announced_not_faked(tmp_path, capsys):
    """Rule 3 says feedback is NEVER folded. So an index that is all feedback can
    exceed the budget and there is nothing legitimate to do about it — except
    say so. The cap is a fold instruction, not a licence to drop feedback, and
    a silent over-budget index is bug-042 rebuilt (ch-bsd #s-4)."""
    d = _memdir(tmp_path, 200, kind="feedback")
    text = mi.render(d)
    kept = [l for l in text.splitlines() if l.startswith("- [")]

    # Every feedback entry survives: the budget never costs a feedback row.
    assert len(kept) == 200
    assert len(text) > mi.MAX_INDEX_CHARS      # genuinely cannot fit
    assert "folded" not in text                # and nothing was folded to fake it

    mi.write(d)
    err = capsys.readouterr().err
    assert "STILL OVER" in err, (
        "an index that cannot meet the budget must say so; a quiet one is the "
        "silence bug-042 created"
    )


def _live_shaped(tmp_path, *, title_chars: int = 95, hook_chars: int = 160):
    """The live index's shape on 2026-11-29 (bug-398): 143 entries, nearly all
    feedback and reference (which never fold), long titles and long hooks, so
    every line reached the 200-char line cap: 25,148 chars against Claude Code's
    documented 25KB load limit ("the first 200 lines or 25KB of MEMORY.md,
    whichever comes first"), the tail cut on every session start."""
    d = _memdir(tmp_path, 130, kind="feedback", title_chars=title_chars, hook_chars=hook_chars)
    _memdir(tmp_path, 13, kind="reference", title_chars=title_chars, hook_chars=hook_chars,
            start=130)
    return d


def test_a_live_shaped_index_fits_the_load_limit_without_folding(tmp_path, capsys):
    """bug-398: with nothing left to fold, the per-line cap decides whether the
    index loads whole. Through `write()`, the save-state path: every entry kept,
    the file inside the budget, no STILL OVER."""
    d = _live_shaped(tmp_path)
    mi.write(d)
    err = capsys.readouterr().err
    text = (d / "MEMORY.md").read_text(encoding="utf-8")
    kept = [l for l in text.splitlines() if l.startswith("- [")]
    assert "STILL OVER" not in err, (
        f"bug-398: a 143-entry feedback/reference index is still over the budget "
        f"at a {mi.MAX_LINE_CHARS}-char line cap: {len(text)} chars")
    assert len(kept) == 143 and len(text) <= mi.MAX_INDEX_CHARS, (len(kept), len(text))
    assert max(len(l) for l in kept) <= mi.MAX_LINE_CHARS


# (title chars, hook chars) of the memories the previous release indexed (bsd-0900 B3, bug-404):
# the live shape, whose hooks the 200 cap already cut, and hooks that fit a line's 200-cap room
# but not its 150-cap room, the case a parser still computing its room at 200 loses.
_TRANSITION_CASES = {"cut-by-both-caps": (95, 160), "fits-the-old-cap-only": (10, 100)}


@pytest.mark.parametrize("case", list(_TRANSITION_CASES))
def test_the_first_render_at_a_lower_line_cap_keeps_every_full_hook(tmp_path, monkeypatch,
                                                                    case):
    """bug-398's transition, guarding bug-193: an index written by the previous
    release cut each hook at the 200-char cap. The next render, at the lower cap,
    must read those cut hooks as the renderer's cuts, never as the user's own
    shortening, so the sidecar keeps every hook whole. It renders twice at the
    lower cap: the first writes its own cuts into the index, the second reads them
    back, so the index-line parser must compute each line's hook room at the cap
    `Entry.line` cut with.
    bsd-0900 B3: `fits-the-old-cap-only` is the case a parser still computing its
    room at 200 loses (the cut hook, 98 chars, replaces the 100-char hook). Seen
    failing on the planted mutant commit (marked MUTANT, never merged), passing on
    the real code; `cut-by-both-caps` passes the mutant (the cut is in both rooms)."""
    title_chars, hook_chars = _TRANSITION_CASES[case]
    d = _live_shaped(tmp_path, title_chars=title_chars, hook_chars=hook_chars)
    monkeypatch.setattr(mi, "MAX_LINE_CHARS", 200)      # the index 0.89.1 wrote
    mi.write(d, out=io.StringIO())
    before = json.loads((d / ".memory_hooks.json").read_text(encoding="utf-8"))
    monkeypatch.undo()
    mi.write(d, out=io.StringIO())
    mi.write(d, out=io.StringIO())
    after = json.loads((d / ".memory_hooks.json").read_text(encoding="utf-8"))
    short = sorted({len(h) for h in after.values() if len(h) < hook_chars})
    assert after == before and not short, (
        f"a hook cut by a line cap replaced its full text in the sidecar "
        f"({hook_chars}-char hooks now {short} chars)")


def test_folding_prefers_old_project_notes_over_feedback(tmp_path):
    """When there IS something foldable, feedback must not be what gives."""
    d = _memdir(tmp_path, 150, kind="feedback")
    for i in range(150):
        (d / f"project_old_{i:04d}.md").write_text(
            "---\n"
            'gmd: "0.1"\n'
            f"id: project_old_{i:04d}\n"
            f'title: "Old {i:04d}"\n'
            "metadata:\n"
            "  type: project\n"
            "  created: 2026-01-01\n"
            "---\n\n"
            f"# Old {i:04d} {{#root}}\n\n" + ("y" * 120) + "\n",
            encoding="utf-8",
        )
    text = mi.render(d)
    assert "older project memories folded" in text
    feedback_rows = [l for l in text.splitlines() if "feedback_entry_" in l]
    assert len(feedback_rows) == 150, "folding took feedback rows"


# --- bug-050: the generator must be idempotent on its own output ------------


def test_render_is_idempotent_once_folding_kicks_in(tmp_path):
    """Rendering the index from its own output must produce the same index.

    It did not. `parse_hooks` can only see entries the index still LISTS, so a
    folded entry lost its curated hook, fell back to derived prose (usually
    longer), the render grew, and two more entries folded. On the live index
    that moved the fold 56 -> 58 with no memory added, and `check()` read out
    of sync immediately after a successful `write()` — so every save-state
    would have degraded the index a little further.
    """
    d = _memdir(tmp_path, 400)
    mi.write(d, out=io.StringIO())

    first = (d / mi.INDEX_NAME).read_text(encoding="utf-8")
    assert "folded" in first, "test corpus is not big enough to fold"
    assert mi.check(d) is True, "check() disagreed with the file write() just made"

    mi.write(d, out=io.StringIO())
    second = (d / mi.INDEX_NAME).read_text(encoding="utf-8")
    assert second == first, "a second write changed the index"

    third = mi.render(d)
    assert third == first, "render() of its own output is not stable"


def test_a_folded_entry_keeps_its_curated_hook(tmp_path):
    """The sidecar exists so curation survives a fold: an entry that folds out
    and later returns must come back with its hand-written hook, not a derived
    one."""
    d = _memdir(tmp_path, 400)
    mi.write(d, out=io.StringIO())

    # `load_hooks` is THE production reader (task 26.1 #r3-dead, ch-bsd r3 #b-1: the
    # `parse_hooks` this test used to call had no production caller left). The listed set
    # is read straight off the index text, so the test leans on no second parser.
    hooks = mi.load_hooks(d)
    text = (d / mi.INDEX_NAME).read_text(encoding="utf-8")
    listed = {ln.split("](", 1)[1].split(")", 1)[0]
              for ln in text.splitlines() if ln.startswith("- [") and "](" in ln}
    rels = {e.rel for e in mi.collect(d)}
    folded = sorted(rels - listed)
    assert folded, "nothing folded; the test corpus is too small"
    assert all(hooks.get(rel) for rel in folded), (
        "a folded entry lost its hook — load_hooks did not read it back from the sidecar")
    side = json.loads((d / mi.HOOKS_SIDECAR).read_text(encoding="utf-8"))
    assert all(hooks[rel] == side[rel] for rel in folded), (
        "load_hooks returned a folded entry's hook that is not the sidecar's")


def test_a_missing_sidecar_is_not_fatal(tmp_path):
    """First run on an existing memory dir has no sidecar; that must be
    ordinary, not an error."""
    d = _memdir(tmp_path, 20)
    mi.write(d, out=io.StringIO())
    (d / mi.HOOKS_SIDECAR).unlink()
    assert mi.render(d)          # does not raise


def test_a_corrupt_sidecar_is_reported_not_swallowed(tmp_path, capsys):
    d = _memdir(tmp_path, 20)
    mi.write(d, out=io.StringIO())
    (d / mi.HOOKS_SIDECAR).write_text("{not json", encoding="utf-8")
    mi.render(d)
    assert "sidecar unreadable" in capsys.readouterr().err


def test_the_sidecar_is_not_indexed_as_a_memory(tmp_path):
    """It lives in the memory dir but is not a memory."""
    d = _memdir(tmp_path, 5)
    mi.write(d, out=io.StringIO())
    text = (d / mi.INDEX_NAME).read_text(encoding="utf-8")
    assert mi.HOOKS_SIDECAR not in text



# ---- the impression class lines under both budgets (M9 R3, L266) ---------
#
# The order, per line and under the char budget (lead amendment, 2026-11-25):
# cut every gist at a word boundary with `…`, down to a floor; only then drop
# the lowest-ranked lesson, counted as `(+N more)`; never drop a class line.
# Under the char budget the oldest project notes fold before any of that.

import re  # noqa: E402

from tests.test_memory_index import MAP_LINK, write_class_map  # noqa: E402

WORDS = ("alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike "
         "november oscar papa quebec romeo sierra tango uniform victor whiskey xray yankee")


def _class_dir(tmp_path, rows, *, projects: int = 0, feedback: int = 0):
    d = tmp_path / "memory"
    d.mkdir()
    imps = d / "impressions"
    imps.mkdir()
    for r in rows:
        stem = r["lesson"].split("#")[0]
        (imps / f"{stem}.md").write_text(
            f'---\ngmd: "0.1"\nid: {stem}\ntitle: "{stem}"\nmetadata:\n'
            f"  type: impression\n---\n\n# {stem} {{#root}}\n\nimp\n", encoding="utf-8")
    write_class_map(d, rows, empty=())
    for kind, n in (("project", projects), ("feedback", feedback)):
        for i in range(n):
            # The hook fills its line's room exactly, sized from MAX_LINE_CHARS: a literal
            # 120 fit the 200 cap whole and was cut (`…`) at 150 (bug-398), so a fixture that
            # "must fit whole at first" no longer did.
            room = mi.MAX_LINE_CHARS - len(f"- [{kind} {i:03d}]({kind}_e{i:03d}.md) — ")
            (d / f"{kind}_e{i:03d}.md").write_text(
                f'---\ngmd: "0.1"\nid: {kind}_e{i:03d}\ntitle: "{kind} {i:03d}"\n'
                f"metadata:\n  type: {kind}\n---\n\n# E {{#root}}\n\n" + "x" * room + "\n",
                encoding="utf-8")
    return d


def _rows(n_classes: int, n_lessons: int, gist: str) -> list:
    return [{"class": f"SA-{c}", "rank": k, "lesson": f"impression_bsd_c{c}l{k}",
             "citations": 0, "gist": gist}
            for c in range(1, n_classes + 1) for k in range(1, n_lessons + 1)]


_MORE = re.compile(r" \(\+(\d+) more\)$")


def _parse(line: str) -> "tuple[list, int]":
    """`([(gist, id), ...], N more)` of a rendered class line."""
    m = _MORE.search(line)
    more = int(m.group(1)) if m else 0
    body = line[:m.start()] if m else line
    if ") — " not in body:
        return [], more
    items = []
    for item in body.split(") — ", 1)[1].split("; "):
        gist, _, sid = item.rpartition(" (")
        items.append((gist, sid.rstrip(")")))
    return items, more


def _class_lines(text: str) -> list:
    return [l for l in text.splitlines() if MAP_LINK in l]


@pytest.mark.parametrize("word_len", [9, 13])
def test_an_over_long_gist_is_cut_at_a_word_boundary_and_marked(tmp_path, word_len):
    """The planted gist cannot fit the line: it ends `…` right after a whole word of the
    source, and its id is whole. The short gist beside it fits and carries no marker.

    Two word lengths, so a mid-word cut cannot land on a space by chance at every cap:
    at CLASS_LINE_CHARS 300 a cut inside WORDS fell exactly before a space and the
    mid-word mutant (M11) survived."""
    word = "abcdefghijklmnopqrstuvwxyz"[:word_len]
    long_gist = " ".join([word] * (mi.CLASS_LINE_CHARS // word_len + 2))   # > any cap
    rows = [{"class": "SA-1", "rank": 1, "lesson": "impression_bsd_long", "citations": 0,
             "gist": long_gist},
            {"class": "SA-1", "rank": 2, "lesson": "impression_bsd_short", "citations": 0,
             "gist": "short one"}]
    line = _class_lines(mi.render(_class_dir(tmp_path, rows)))[0]
    assert len(line) <= mi.CLASS_LINE_CHARS, len(line)
    (g1, id1), (g2, id2) = _parse(line)[0]
    assert (id1, id2) == ("long", "short"), line
    assert g1.endswith("…") and not g1.endswith(" …"), g1
    kept = g1[:-1]
    assert long_gist.startswith(kept) and long_gist[len(kept)] == " ", \
        f"not a word boundary: {g1!r}"
    assert g2 == "short one", "a gist that fits is rendered whole, with no marker"


def test_gists_are_cut_before_any_lesson_drops(tmp_path):
    """Three lessons whose whole gists overflow the line but fit once cut to the floor:
    all three stay, cut, and nothing reads `(+N more)`."""
    room = mi.CLASS_LINE_CHARS - len(f"- [ch-bsd: SA-1]({mi.CLASS_MAP_REL}#sa-1) — ")
    per = room // 3 - len("; (c1lN)")          # what each lesson may spend on its gist
    assert per >= mi.CLASS_GIST_FLOOR, "the fixture must fit three at the floor"
    rows = [{"class": "SA-1", "rank": k, "lesson": f"impression_bsd_c1l{k}", "citations": 0,
             "gist": WORDS} for k in (1, 2, 3)]
    line = _class_lines(mi.render(_class_dir(tmp_path, rows)))[0]
    items, more = _parse(line)
    assert [i for _g, i in items] == ["c1l1", "c1l2", "c1l3"] and more == 0, line
    assert all(g.endswith("…") for g, _i in items), line
    assert len(line) <= mi.CLASS_LINE_CHARS


def test_a_dropped_lesson_is_counted_as_n_more(tmp_path):
    """Nine lessons cannot all fit at the floor: the lowest-ranked go, and the line ends
    `(+N more)` with N the exact number not shown; every shown gist kept the floor."""
    rows = [{"class": "SA-1", "rank": k, "lesson": f"impression_bsd_c1l{k}", "citations": 0,
             "gist": WORDS} for k in range(1, 10)]
    line = _class_lines(mi.render(_class_dir(tmp_path, rows)))[0]
    items, more = _parse(line)
    assert 1 <= len(items) < 9, line
    assert more == 9 - len(items), line
    assert [i for _g, i in items] == [f"c1l{k}" for k in range(1, len(items) + 1)], line
    assert all(len(g) >= mi.CLASS_GIST_FLOOR - 5 for g, _i in items), line
    assert len(line) <= mi.CLASS_LINE_CHARS


def _shown(text):
    return [len(_parse(l)[0]) for l in _class_lines(text)]


def test_char_budget_cuts_gists_first_then_drops_lowest_rank_never_a_class(tmp_path):
    d = _class_dir(tmp_path, _rows(8, 2, "alpha bravo charlie delta echo foxtrot golf hotel"),
                   feedback=3)
    full = mi.render(d, max_chars=10 ** 6)
    assert _shown(full) == [2] * 8 and "…" not in full, "the fixture must fit whole at first"
    # A little over: the gists are cut, every lesson stays.
    budget = len(full) - 40
    text = mi.render(d, max_chars=budget)
    assert len(text) <= budget and _shown(text) == [2] * 8, text
    assert "…" in text and " more)" not in text, text
    # Far over: gists at the floor are not enough; rank-2 lessons drop, later class first,
    # stopping mid-round so the order shows; every class line stays.
    # The smallest budget that still shows all 16 (gists at the floor), found by probing,
    # since a word-boundary cut lands a few chars under the floor.
    at_floor = len(full)
    while at_floor > len(full) // 2 and sum(_shown(mi.render(d, max_chars=at_floor - 5))) == 16:
        at_floor -= 5
    assert at_floor > len(full) // 2, "no lesson dropped at half the budget: drops never run"
    budget = at_floor - 60
    text = mi.render(d, max_chars=budget)
    assert len(_class_lines(text)) == 8, "a class line is never dropped"
    assert len(text) <= budget, (len(text), budget)
    counts = _shown(text)
    assert 0 < 16 - sum(counts) < 8, f"the fixture must stop mid-round: {counts}"
    assert counts == sorted(counts, reverse=True), counts
    for line in _class_lines(text):
        items, more = _parse(line)
        assert more == 2 - len(items), line


def test_project_notes_fold_before_any_gist_is_cut(tmp_path):
    d = _class_dir(tmp_path, _rows(8, 3, "short gist"), projects=30)
    full = mi.render(d, max_chars=10 ** 6)
    budget = len(full) - 1000
    text = mi.render(d, max_chars=budget)
    assert len(text) <= budget
    assert "older project memories folded" in text
    assert _class_lines(text) == _class_lines(full), "class lines changed before folding ran out"


def test_the_19_3_render_folds_feedback_last_to_fit_a_multibyte_char_budget(tmp_path):
    """Task 26.7 (19.3 test strategy: a CHARACTER budget checked with a multibyte fixture; the
    bug-045 lesson) and bug-398's class (Q143, L372): an organised dir of FEEDBACK only, every
    hook multibyte, renders under the char budget by folding feedback -- the last tier -- into
    a type fold line that names a command returning every one. HEAD never folded feedback, so
    the same dir ended STILL OVER. The fit is in characters: the bytes are over the budget."""
    d = _memdir(tmp_path, 60, kind="feedback", hook_chars=0)
    for p in sorted(d.glob("feedback_entry_*.md")):
        p.write_text(p.read_text(encoding="utf-8") + "ü—é " * 30 + "\n", encoding="utf-8")
    (d / ".memory-layout").write_text('{"layout": 1}\n', encoding="utf-8")
    budget = 4000
    text = mi.render(d, max_chars=budget)
    assert len(text) <= budget, len(text)
    assert len(text.encode("utf-8")) > budget, "the fixture is not multibyte enough to tell"
    fold = [ln for ln in text.splitlines() if "feedback memories folded" in ln]
    assert len(fold) == 1, text
    assert fold[0].endswith("rmx memory list --type feedback --limit 60"), fold
    buf = io.StringIO()
    assert mi.write(d, max_chars=budget, out=buf) > 0, buf.getvalue()
    assert "STILL OVER" not in buf.getvalue(), buf.getvalue()
    assert (d / "MEMORY.md").read_text(encoding="utf-8") == mi.render(d, max_chars=budget)


# ---- task 26.10 R4 (bug-398, L375, L440): the feedback section is bounded by its classes ------------

import os  # noqa: E402
import subprocess  # noqa: E402

from tests.memory_index_support import FB_MAP_REL, write_feedback_map  # noqa: E402
from tests.test_memory_index import FB_PREFIX  # noqa: E402


def _feedback_classes(n: int, classes: int) -> list:
    """`n` feedback ids (`_memdir`'s `feedback_entry_NNNN`) dealt into `classes` classes in order."""
    ids = [f"feedback_entry_{i:04d}" for i in range(n)]
    per = -(-n // classes)
    return [(f"Class {c + 1}", f"class-{c + 1}", ids[c * per:(c + 1) * per]) for c in range(classes)]


def _module_entry(d) -> "subprocess.CompletedProcess":
    """The real entry point `python -m refmatrix.memory_index <memdir>` (a plain write, report on
    stderr), the way `tests/test_memory_index_layout.py::run_entry` runs it."""
    return subprocess.run([sys.executable, "-m", "refmatrix.memory_index", str(d)],
                          capture_output=True, text=True, env=dict(os.environ), timeout=120)


def _feedback_section(text: str) -> list:
    """The index lines the feedback memories cost: a class line, or a memory's own line."""
    return [ln for ln in text.splitlines()
            if ln.startswith(FB_PREFIX) or "](feedback_entry_" in ln]


def test_the_feedback_section_is_bounded_by_its_classes(tmp_path):
    """R4 / D3 budget (bug-398): 125 live-shaped feedback memories (long titles, hooks that fill a
    line) in 10 classes, written through the module entry, cost at most one class line each, every
    line at most `CLASS_LINE_CHARS`, and the report says nothing is `STILL OVER`; 20 more
    classified rules, written to the same entry, add no line and stay in that bound, so adding a
    classified rule does not grow the section by a line. Mutant: classified rules keep their own
    lines (the section grows with the rules)."""
    d = _memdir(tmp_path, 125, kind="feedback", title_chars=95, hook_chars=160)
    write_feedback_map(d, _feedback_classes(125, 10))
    bound = 10 * mi.CLASS_LINE_CHARS

    def section() -> "tuple[list, str]":
        r = _module_entry(d)
        assert r.returncode == 0, r.stderr[-2000:]
        assert "STILL OVER" not in r.stderr, r.stderr[-2000:]
        text = (d / mi.INDEX_NAME).read_text(encoding="utf-8")
        lines = _feedback_section(text)
        assert len(lines) <= 10, f"{len(lines)} feedback lines over the bound of 10 class lines"
        assert all(ln.startswith(FB_PREFIX) and len(ln) <= mi.CLASS_LINE_CHARS for ln in lines), lines
        assert sum(len(ln) for ln in lines) <= bound, (sum(len(ln) for ln in lines), bound)
        assert f"]({FB_MAP_REL})" not in text
        return lines, text

    before, _text = section()
    assert len(before) == 10, before
    _memdir(tmp_path, 20, kind="feedback", title_chars=95, hook_chars=160, start=125)
    extra = [f"feedback_entry_{125 + i:04d}" for i in range(20)]
    write_feedback_map(d, [(t, sl, ids + extra[2 * ci:2 * ci + 2])
                           for ci, (t, sl, ids) in enumerate(_feedback_classes(125, 10))])
    after, _text = section()
    assert len(after) == len(before) == 10, (len(before), len(after))
