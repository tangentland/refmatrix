"""F4: the findings ledger tallies BULLSHIT by the self-audit question that missed it.

`scripts/bsd-tally.py` reads `workflow/bullshit/OPEN.md` and `CLOSED.md`. Every
test runs it as a subprocess on the real files or on a copy with one planted
row, the way the release step runs it.

Q92 = a (L259, 2026-11-25): BULLSHIT-level and GATE rows also carry `prior`
(what was already known), `reach` (whether it reached the author) and M7's
`class`; the tally checks `class` against the other two (the lead's
amendment: class is not derivable from them) and counts `pending (M7)`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "bsd-tally.py"
LEDGER_DIR = REPO / "workflow" / "bullshit"


def _run(open_md: Path, closed_md: Path):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--open", str(open_md),
         "--closed", str(closed_md)],
        capture_output=True, text=True, timeout=60)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split(" | ")]


def _bullshit_rows(*paths: Path, levels: tuple[str, ...] = ("BULLSHIT",)) -> int:
    """Independent count: table rows whose level cell (3rd) names one of `levels`."""
    n = 0
    for p in paths:
        for line in p.read_text().splitlines():
            if line.startswith("| ") and not line.startswith("| id ") \
                    and not line.startswith("|---"):
                if any(lv in _cells(line)[2] for lv in levels):
                    n += 1
    return n


CLASSES = ("novel", "retrieval-miss", "salience-miss", "check-gap")


def _class_counts(out: str) -> dict[str, int]:
    got = {}
    for name in CLASSES:
        m = re.search(rf"^class {re.escape(name)}: (\d+)$", out, re.M)
        assert m, (name, out)
        got[name] = int(m.group(1))
    m = re.search(r"^pending \(M7\): (\d+)$", out, re.M)
    assert m, out
    got["pending"] = int(m.group(1))
    return got


def test_tally_on_the_committed_ledger():
    r = _run(LEDGER_DIR / "OPEN.md", LEDGER_DIR / "CLOSED.md")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    # Q97 = a (L267, 2026-11-25): SA-9 (the number measures the claim) and SA-10 (the test
    # can fail for the reason it names) joined the eight.
    for n in range(1, 11):
        assert re.search(rf"^SA-{n}\b", out, re.M), out
    assert re.search(r"^unnamed\b", out, re.M), out
    m = re.search(r"^BULLSHIT-level rows: (\d+) \(open (\d+), upheld (\d+), "
                  r"overruled (\d+)\)", out, re.M)
    assert m, out
    total, o, u, ov = map(int, m.groups())
    assert total == o + u + ov
    assert total == _bullshit_rows(LEDGER_DIR / "OPEN.md",
                                   LEDGER_DIR / "CLOSED.md")
    assert total > 0


@pytest.mark.repo_guard
def test_committed_ledgers_carry_prior_reach_and_class_after_question():
    for name in ("OPEN.md", "CLOSED.md"):
        header = next(l for l in (LEDGER_DIR / name).read_text().splitlines()
                      if l.startswith("| id "))
        cells = _cells(header)
        q = cells.index("question")
        assert cells[q + 1:q + 4] == ["prior", "reach", "class"], (name, cells)


def test_class_tally_on_the_committed_ledger_covers_every_bullshit_and_gate_row():
    r = _run(LEDGER_DIR / "OPEN.md", LEDGER_DIR / "CLOSED.md")
    assert r.returncode == 0, r.stderr
    got = _class_counts(r.stdout)
    want = _bullshit_rows(LEDGER_DIR / "OPEN.md", LEDGER_DIR / "CLOSED.md",
                          levels=("BULLSHIT", "GATE"))
    assert sum(got.values()) == want, (got, want, r.stdout)
    m = re.search(r"^prior/reach rows \(BULLSHIT-level and GATE\): (\d+)$",
                  r.stdout, re.M)
    assert m and int(m.group(1)) == want, r.stdout


_GOOD = {"id": "plant-x1", "report": "[[r]]", "level": "BULLSHIT",
         "question": "SA-3, SA-6", "prior": "bsd-impressions#imp-x",
         "reach": "brief", "class": "salience-miss", "finding (one line)": "a planted finding",
         "outcome": "upheld", "evidence": "fixed abc", "closed": "2026-11-25"}
_DROP = object()


def _row(**over):
    """A CLOSED.md row built from the committed header; `_DROP` loses a cell."""
    def build(header: list[str]) -> list[str]:
        vals = {**_GOOD, **over}
        return [vals[h] for h in header if vals.get(h) is not _DROP]
    return build


def _plant_rows(tmp_path: Path, *builders) -> tuple[Path, Path]:
    """Copy both ledgers; add rows to CLOSED.md built from its header."""
    o, c = tmp_path / "OPEN.md", tmp_path / "CLOSED.md"
    shutil.copy(LEDGER_DIR / "OPEN.md", o)
    lines = (LEDGER_DIR / "CLOSED.md").read_text().splitlines()
    header = _cells(next(l for l in lines if l.startswith("| id ")))
    at = max(i for i, l in enumerate(lines) if l.startswith("| "))
    for b in reversed(builders):
        lines.insert(at + 1, "| " + " | ".join(b(header)) + " |")
    c.write_text("\n".join(lines) + "\n")
    return o, c


@pytest.mark.repo_guard
@pytest.mark.parametrize("case,over", [
    ("empty-cell", {"question": ""}),
    ("dash", {"question": "-"}),
    ("unknown-token", {"question": "SA-11"}),  # SA-9, SA-10 valid since Q97 (L267)
    ("missing-column", {"question": _DROP}),
    ("empty-prior", {"prior": ""}),
    ("dash-prior", {"prior": "-"}),
    ("prose-prior", {"prior": "the earlier memory"}),
    ("empty-reach", {"reach": ""}),
    ("unknown-reach", {"reach": "maybe"}),
    ("none-prior-but-reached", {"prior": "none", "reach": "brief", "class": "novel"}),
    ("prior-but-reach-n/a", {"reach": "n/a"}),
    ("half-pending", {"prior": "pending (M7)", "reach": "pending (M7)"}),
    ("empty-class", {"class": ""}),
    ("dash-class", {"class": "-"}),
    ("unknown-class", {"class": "salience-miss or check-gap"}),
    # contradictions: novel iff prior none; retrieval-miss iff reach not-reached
    ("novel-with-a-prior", {"class": "novel"}),
    ("none-prior-not-novel", {"prior": "none", "reach": "n/a", "class": "check-gap"}),
    ("retrieval-miss-but-reached", {"class": "retrieval-miss"}),
    ("not-reached-not-retrieval-miss", {"reach": "not-reached"}),
    ("gate-empty-prior", {"level": "GATE", "question": "-", "prior": ""}),
])
def test_tally_refuses_a_bad_row(tmp_path, case, over):
    o, c = _plant_rows(tmp_path, _row(**over))
    r = _run(o, c)
    assert r.returncode == 1, (case, r.stdout, r.stderr)
    assert "plant-x1" in r.stderr, (case, r.stderr)


@pytest.mark.repo_guard
def test_tally_accepts_a_planted_good_row(tmp_path):
    """The planted rows above fail for their cell, not for being planted."""
    o, c = _plant_rows(tmp_path, _row())
    r = _run(o, c)
    assert r.returncode == 0, r.stderr


@pytest.mark.repo_guard
def test_pending_m7_is_counted_not_refused(tmp_path):
    base = _class_counts(_run(LEDGER_DIR / "OPEN.md",
                              LEDGER_DIR / "CLOSED.md").stdout)
    o, c = _plant_rows(tmp_path, _row(prior="pending (M7)", reach="pending (M7)",
                                      **{"class": "pending (M7)"}))
    r = _run(o, c)
    assert r.returncode == 0, r.stderr
    got = _class_counts(r.stdout)
    assert got["pending"] == base["pending"] + 1, (base, got)
    assert {k: v for k, v in got.items() if k != "pending"} == \
        {k: v for k, v in base.items() if k != "pending"}


@pytest.mark.repo_guard
def test_class_tally_matches_a_planted_table(tmp_path):
    """Each M7 class read from its column, over BULLSHIT-level and GATE rows only."""
    def r(**kw):
        if "cls" in kw:
            kw["class"] = kw.pop("cls")
        return _row(**kw)
    table = [
        r(id="p-novel", prior="none", reach="n/a", cls="novel"),
        r(id="p-retr", prior="[[bug-registry#bug-267]]", reach="not-reached",
          cls="retrieval-miss"),
        r(id="p-retr2", level="GATE", question="-", prior="claude-md#test-discipline",
          reach="not-reached", cls="retrieval-miss"),
        r(id="p-sal-brief", reach="brief", cls="salience-miss"),
        r(id="p-sal-def", reach="definition", cls="salience-miss"),
        r(id="p-sal-read", level="SKETCHY → BULLSHIT (F8)", reach="read",
          cls="salience-miss"),
        r(id="p-gap-inj", reach="injected", cls="check-gap"),
        r(id="p-gap-lead", reach="unknown-transcript", cls="check-gap"),
        r(id="p-pend", prior="pending (M7)", reach="pending (M7)", cls="pending (M7)"),
        # not tallied: a handed-off SKETCHY keeps `-`
        r(id="p-sketchy", level="SKETCHY (handed off)", question="-",
          prior="-", reach="-", cls="-"),
    ]
    head = (LEDGER_DIR / "CLOSED.md").read_text().splitlines()
    header = next(l for l in head if l.startswith("| id "))
    hcells = _cells(header)
    closed = tmp_path / "CLOSED.md"
    closed.write_text("\n".join(
        [header, "|" + "---|" * len(hcells)]
        + ["| " + " | ".join(b(hcells)) + " |" for b in table]) + "\n")
    open_head = next(l for l in (LEDGER_DIR / "OPEN.md").read_text().splitlines()
                     if l.startswith("| id "))
    open_md = tmp_path / "OPEN.md"
    open_md.write_text(open_head + "\n|" + "---|" * len(_cells(open_head)) + "\n")
    r = _run(open_md, closed)
    assert r.returncode == 0, r.stderr
    assert _class_counts(r.stdout) == {
        "novel": 1, "retrieval-miss": 2, "salience-miss": 3, "check-gap": 2,
        "pending": 1}, r.stdout
    assert re.search(r"^prior/reach rows \(BULLSHIT-level and GATE\): 9$",
                     r.stdout, re.M), r.stdout
