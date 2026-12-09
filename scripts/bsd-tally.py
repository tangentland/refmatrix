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

Task 35.3 D4: the findings are records (`workflow/bullshit/findings/<id>.md`)
and OPEN.md / CLOSED.md render them as GMD 0.2 views. The tally reads the
records each view selects (the vendored `tools/gmd/lint.py`'s `view_records`,
loaded by path as `check-ledger-anchors.py` loads it), never the rendered
region, so a record edited after its render is judged by the record. Open is
membership in OPEN.md's view; closed is the record's `outcome`. Each record is
the row the tally used to read: `id` from its title, `level` from `severity`
(35.0 reserves `level`), the other keys as stored. Every error names the
record, `findings/<id>.md:<line>`. A ledger doc with no view, or a view that
cannot be read, is an error naming it: one reader, no table fallback. A file
in a view's `from` directory that is not exactly one record (unreadable, at
`gmd: "0.1"`, a note line above its attributes) is an error naming it: the
renderer drops such a file uncounted (bsd-353 353-B1).
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LEDGER = REPO / "workflow" / "bullshit"
LINT_PATH = REPO / "tools" / "gmd" / "lint.py"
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


def load_lint():
    """The vendored linter, loaded by path; registered in `sys.modules` before it runs: its
    dataclasses resolve their module by name."""
    name = "_bsd_tally_lint"
    spec = importlib.util.spec_from_file_location(name, LINT_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {LINT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _src(rec: dict, ledger: Path) -> str:
    """`findings/<id>.md:<line>`: the record's path under the ledger's directory, its line."""
    p = Path(rec["@path"]).resolve()
    try:
        rel = p.relative_to(ledger.resolve().parent).as_posix()
    except ValueError:
        rel = p.as_posix()
    return f"{rel}:{rec['@line']}"


_REPORTED: "set[Path]" = set()


def _rel_src(f: Path, ledger: Path) -> str:
    """`findings/<id>.md`: a source file's path under the ledger's directory."""
    try:
        return f.resolve().relative_to(ledger.resolve().parent).as_posix()
    except ValueError:
        return str(f)


def source_files(lint, path: Path, params: dict) -> "list[Path]":
    """Every `*.md` file the view's `from` paths name (a directory: the files directly in
    it), whether or not it yields a record: the renderer and `view_records` skip a file that
    yields none, uncounted (bsd-353 353-B1)."""
    try:
        return [f for _item, files in lint.view_from(path, params["from"]) for f in files]
    except lint.ViewError:
        return []


def record_problem(lint, f: Path) -> "str | None":
    """Why the source file `f` is not exactly one record (35.3 D1: one record per file), or
    None. `scripts/check-view-sources.py` (the lint gate's step) holds the same test for every
    view's sources; this copy lets the tally run where only it and the toolkit are copied."""
    try:
        f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return f"cannot be read ({e})"
    try:
        d, _issues = lint.parse_doc(f.resolve())
    except Exception as e:  # noqa: BLE001 -- a record lint cannot parse is named, never skipped
        return f"does not parse ({e})"
    if d.gmd_version is None:
        return "is no GMD doc (no `gmd:` frontmatter), so it holds no record"
    if d.read_as != "0.2":
        return f'is at gmd: "{d.gmd_version}", which holds no attributes (a record is 0.2)'
    n = len(lint.doc_records(f))
    if n != 1:
        return (f"yields {n} records, want exactly one (its attributes directly under its one "
                "heading; a note line between them makes it no record)")
    return None


def read_rows(lint, path: Path, errors: list[str]) -> list[dict]:
    """The records the views of one ledger doc select, as the row dicts the tally reads: `id`
    from the record's title, `level` from `severity`, the other attributes as stored."""
    if not path.is_file():
        errors.append(f"{path.name}: no such ledger doc at {path}")
        return []
    views = lint.view_records(path)
    if not views:
        errors.append(f"{path.name}: holds no gmd:view over the finding records (the tally "
                      "reads the records, never a table)")
        return []
    rows = []
    for v in views:
        if v.get("error"):
            errors.append(f"{path.name}: a view cannot be read: {v['error']}")
            continue
        for f in source_files(lint, path, v["params"]):
            why = record_problem(lint, f)
            if why and f.resolve() not in _REPORTED:
                _REPORTED.add(f.resolve())
                errors.append(f"{_rel_src(f, path)}: {why}: it is in no view, the tally or "
                              "open-findings (353-B1); write it from OPEN.md "
                              "#finding-record-template")
        for rec in v["records"]:
            row = {k: str(val) for k, val in rec.items() if not k.startswith("@")}
            row.pop("severity", None)
            row["id"] = rec["@title"]
            row["level"] = str(rec.get("severity", ""))
            row["_src"] = _src(rec, path)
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
    try:
        lint = load_lint()
    except Exception as exc:  # noqa: BLE001 -- any load failure stops the tally, named
        print(f"bsd-tally: cannot run: the vendored linter {LINT_PATH} does not load: {exc}",
              file=sys.stderr)
        return 1
    rows = [(r, "open") for r in read_rows(lint, a.open, errors)]
    rows += [(r, r.get("outcome", "")) for r in read_rows(lint, a.closed, errors)]

    per_q = {n: {"open": 0, "upheld": 0, "overruled": 0} for n in QUESTIONS}
    nones: list[tuple[str, str]] = []
    unnamed = 0
    total = {"open": 0, "upheld": 0, "overruled": 0}
    per_class = {c: 0 for c in CLASSES + (PENDING,)}
    for r, state in rows:
        if "BULLSHIT" in r["level"] or "GATE" in r["level"]:
            why = label_problem(r.get("prior", ""), r.get("reach", ""), r.get("class", ""))
            if why:
                errors.append(
                    f"{r['id']}: {r['_src']}: {r['level']} row has prior "
                    f"{r.get('prior', '')!r}, reach {r.get('reach', '')!r}, class "
                    f"{r.get('class', '')!r}: {why}")
            else:
                per_class[r.get("class", "")] += 1
        if "BULLSHIT" not in r["level"]:
            continue
        if state not in total:
            errors.append(f"{r['id']}: {r['_src']}: outcome {state!r} is not "
                          "upheld or overruled")
            continue
        q = r.get("question", "")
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
