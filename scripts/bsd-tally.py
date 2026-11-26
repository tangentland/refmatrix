#!/usr/bin/env python3
"""Tally ch-bsd BULLSHIT findings by the self-audit question that missed them.

Reads workflow/bullshit/OPEN.md and CLOSED.md (the findings ledger) and prints,
per question SA-1..SA-10 (workflow/SELF_AUDIT.md `#questions`): the BULLSHIT-level
rows open, closed-upheld and closed-overruled; every `none:` proposal; the
`unnamed` count; and F5's upheld / overruled rate. Derived, never kept by hand.

Q92 = a (L259, 2026-11-25): over BULLSHIT-level and GATE rows it also tallies
M7's `class` column (workflow/agents/m7-prior-knowledge.md `#labels`), checked
against the row's `prior` and `reach` cells. `class` is its own column because
the two cells cannot tell a salience miss from a check gap (lead amendment,
workflow/agents/bsd-prior-reach.md item 4). `pending (M7)` in all three cells
(rows from before the columns existed) is counted and printed, not refused.

Exit 1, naming the row id, for a BULLSHIT-level row whose `question` cell is
empty or `-`, holds an unknown token; for a BULLSHIT-level or GATE row whose
`prior` / `reach` / `class` cell is empty, `-` or outside the M7 value sets,
or that contradicts itself (`novel` iff prior `none`; `retrieval-miss` iff
reach `not-reached`; reach `n/a` iff prior `none`; `pending (M7)` in all three
or none); or for any row it cannot parse.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LEDGER = REPO / "workflow" / "bullshit"
QUESTIONS = {
    1: "ran it for real", 2: "the test reaches the wiring",
    3: "census of callers and siblings", 4: "the whole path is bounded",
    5: "busy is not absent", 6: "the guard can fire",
    7: "failures are loud", 8: "nothing handed off on paper",
    # Q97 = a (L267, 2026-11-25): M9 found 27 of 84 impressions and 144 of 309 ledger
    # bullets fit none of the eight; the two largest uncovered classes became questions.
    9: "the number measures the claim", 10: "the test can fail for the reason it names",
}
# M7 `#labels`, verbatim. `prior` is `<doc-id>#<anchor>` (bare or as a
# `[[wikilink]]`) or `none`.
REACH = ("brief", "definition", "read", "injected", "not-reached", "n/a",
         "unknown-transcript")
CLASSES = ("novel", "retrieval-miss", "salience-miss", "check-gap")
PENDING = "pending (M7)"
LABEL_COLS = ("prior", "reach", "class")
PRIOR_RE = re.compile(r"(\[\[)?[A-Za-z0-9_./-]+#[A-Za-z0-9_.-]+(?(1)\]\])")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split(" | ")]


def read_rows(path: Path, errors: list[str]) -> list[dict]:
    """Table rows of one ledger as dicts keyed by header cell."""
    rows, header = [], None
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.startswith("|") or line.startswith("|---"):
            continue
        cells = _cells(line)
        if cells[0] == "id":
            header = cells
            continue
        if header is None:
            errors.append(f"{path.name}:{n}: row before any header: {cells[0]}")
            continue
        missing = [c for c in ("question",) + LABEL_COLS if c not in header]
        if missing:
            errors.append(f"{path.name}: the header has no "
                          f"{', '.join(f'`{c}`' for c in missing)} column")
            return rows
        if len(cells) != len(header):
            errors.append(f"{cells[0]}: {path.name}:{n}: {len(cells)} cells, "
                          f"the header has {len(header)}")
            continue
        row = dict(zip(header, cells))
        row["_src"] = f"{path.name}:{n}"
        rows.append(row)
    return rows


def classify(q: str) -> tuple[str, list[int]] | None:
    """('sa', [n..]) | ('none', []) | ('unnamed', []); None = invalid."""
    if q == "unnamed":
        return "unnamed", []
    if q.startswith("none:") and q[5:].strip():
        return "none", []
    parts = [p.strip() for p in re.split(r",|\+", q)]
    nums = []
    for p in parts:
        m = re.fullmatch(r"SA-(\d+)", p)
        if not m or int(m.group(1)) not in QUESTIONS:
            return None
        nums.append(int(m.group(1)))
    return "sa", nums


def label_problem(prior: str, reach: str, cls: str) -> str | None:
    """Why a row's prior / reach / class cells are invalid; None = they agree."""
    cells = (prior, reach, cls)
    if PENDING in cells:
        return None if cells == (PENDING,) * 3 else f"`{PENDING}` in only some cells"
    if prior != "none" and not PRIOR_RE.fullmatch(prior):
        return "prior is not `<doc-id>#<anchor>` or `none`"
    if reach not in REACH:
        return f"reach is not one of {', '.join(REACH)}"
    if cls not in CLASSES:
        return f"class is not one of {', '.join(CLASSES)}"
    if (prior == "none") != (reach == "n/a"):
        return "reach is `n/a` exactly when prior is `none`"
    if (cls == "novel") != (prior == "none"):
        return "class is `novel` exactly when prior is `none`"
    if (cls == "retrieval-miss") != (reach == "not-reached"):
        return "class is `retrieval-miss` exactly when reach is `not-reached`"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--open", type=Path, default=LEDGER / "OPEN.md")
    ap.add_argument("--closed", type=Path, default=LEDGER / "CLOSED.md")
    a = ap.parse_args(argv)

    errors: list[str] = []
    rows = [(r, "open") for r in read_rows(a.open, errors)]
    rows += [(r, r.get("outcome", "")) for r in read_rows(a.closed, errors)]

    per_q = {n: {"open": 0, "upheld": 0, "overruled": 0} for n in QUESTIONS}
    nones: list[tuple[str, str]] = []
    unnamed = 0
    total = {"open": 0, "upheld": 0, "overruled": 0}
    per_class = {c: 0 for c in CLASSES + (PENDING,)}
    for r, state in rows:
        if "BULLSHIT" in r["level"] or "GATE" in r["level"]:
            why = label_problem(r["prior"], r["reach"], r["class"])
            if why:
                errors.append(
                    f"{r['id']}: {r['_src']}: {r['level']} row has prior "
                    f"{r['prior']!r}, reach {r['reach']!r}, class "
                    f"{r['class']!r}: {why}")
            else:
                per_class[r["class"]] += 1
        if "BULLSHIT" not in r["level"]:
            continue
        if state not in total:
            errors.append(f"{r['id']}: {r['_src']}: outcome {state!r} is not "
                          "upheld or overruled")
            continue
        q = r["question"]
        c = classify(q) if q not in ("", "-") else None
        if c is None:
            errors.append(f"{r['id']}: {r['_src']}: BULLSHIT-level row has "
                          f"question {q!r}; want SA-1..SA-10, `none: <proposal>` "
                          "or `unnamed`")
            continue
        total[state] += 1
        kind, nums = c
        if kind == "sa":
            for n in nums:
                per_q[n][state] += 1
        elif kind == "none":
            nones.append((r["id"], q[5:].strip()))
        else:
            unnamed += 1
    if errors:
        for e in errors:
            print(f"bsd-tally: {e}", file=sys.stderr)
        return 1

    for n, label in QUESTIONS.items():
        d = per_q[n]
        print(f"SA-{n} {label}: {d['open'] + d['upheld'] + d['overruled']} "
              f"(open {d['open']}, upheld {d['upheld']}, overruled {d['overruled']})")
    print(f"none: {len(nones)}")
    for rid, proposal in nones:
        print(f"  none: {rid}: {proposal}")
    print(f"unnamed: {unnamed}")
    n_all = sum(total.values())
    print(f"BULLSHIT-level rows: {n_all} (open {total['open']}, "
          f"upheld {total['upheld']}, overruled {total['overruled']})")
    closed = total["upheld"] + total["overruled"]
    rate = f"{100 * total['upheld'] / closed:.0f}%" if closed else "n/a"
    print(f"F5 upheld rate: {total['upheld']}/{closed} closed = {rate}; "
          f"overruled {total['overruled']}")
    for c in CLASSES:
        print(f"class {c}: {per_class[c]}")
    print(f"{PENDING}: {per_class[PENDING]}")
    print(f"prior/reach rows (BULLSHIT-level and GATE): {sum(per_class.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
