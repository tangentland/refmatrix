#!/usr/bin/env python3
"""Tidy `workflow/bug_registry.md`: repair malformed rows, normalise statuses, archive closed rows.

Why (the user, 2026-12-01: "write a script to archive closed bugs and clean up the malformed rows
and formatting, then run it"): the registry had grown to 449 rows in one 577 KB file, 241 of them
fixed, and 27 rows were malformed — 17 with the wrong cell count (pipes inside backtick code spans
split the columns; two rows had Seen and Family fused; one symptom was cut by an unbalanced
backtick) and the rest with a status outside the Status table's words.

What it does, in order:
1. **Repairs** every row: a pipe inside a code span is escaped (`\\|`), then the per-row fixes in
   `ROW_FIXES` run; every row must end with 11 cells, an integer Seen and a known Family.
2. **Normalises** a status outside the vocabulary onto `open: ...` or `closed: ...`, keeping its
   text (`STATUS_MAP`); a `fixed` status is never rewritten (the `fixed-is-reachable` check
   compares each row's status and sha with the previous commit).
3. **Archives** every `fixed` or `closed` row whole into `workflow/finished/bugs.md` and leaves a
   one-line index row (`| ID | Status | Fix | Archived |`) in the registry, so `checks.registry_rows`
   still reads every id (R158: a message naming `bug-NNN` needs a row) and every archived row keeps
   its status and fix sha (R162 sees nothing newly fixed).
4. **Verifies** with `refmatrix.checks` itself: the same ids before and after, and for every
   archived row the same (status, fixed sha) as before.

Re-runnable: a later run archives the rows fixed since. `--dry-run` prints the plan and writes
nothing. Run under the dev interpreter: `PYTHONPATH=src .venv-eval/bin/python scripts/bug-registry-tidy.py`.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from refmatrix import checks  # noqa: E402  (the registry's one reader: parity by construction)

REG = REPO / "workflow" / "bug_registry.md"
ARCH = REPO / "workflow" / "finished" / "bugs.md"
NCOLS = 11
HEADER = ("| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family "
          "| Prior | Guard |")
SEP = "|" + "|".join(["----"] * NCOLS) + "|"
INDEX_HEADER = "| ID | Status | Fix | Archived |"
INDEX_SEP = "|----|----|----|----|"
FAMILIES = {"test-isolation", "graph-consistency", "daemon-concurrency", "silent-failure",
            "generated-config", "budget-latency", "retrieval-ranking", "memory-session",
            "docs-process", "other"}
ROW_RE = re.compile(r"^\| (bug-\d+) \|")
CANON = re.compile(r"[`*_ ]*(fixed|open|in fix|recurring|closed)\b", re.I)
# A status outside the vocabulary -> its canonical word (the original text is kept after it).
STATUS_MAP = [
    (re.compile(r"(duplicate|accepted|remedied|ruled|moot|superseded)\b", re.I), "closed"),
    (re.compile(r"(scheduled|deferred|post-mod|suspected|fix on branch|fix pending)", re.I),
     "open"),
]


def esc_code_pipes(line: str) -> str:
    """Escape every unescaped `|` inside a backtick code span (GFM splits table cells on them)."""
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            tick = line[i:j]
            k = line.find(tick, j)
            if k == -1:
                out.append(line[i:])
                break
            out.append(tick + re.sub(r"(?<!\\)\|", r"\\|", line[j:k]) + tick)
            i = k + len(tick)
        else:
            out.append(line[i])
            i += 1
    return "".join(out)


def split_cells(line: str) -> list[str]:
    t = line.strip()[1:]
    if t.endswith("|") and not t.endswith("\\|"):
        t = t[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", t)]


def _fix_081(c: list[str]) -> list[str]:
    # an unbalanced backtick in the symptom left its pipes unescaped: cells 1-3 are one symptom
    return [c[0], " \\| ".join(c[1:4])] + c[4:]


def _split_seen_family(c: list[str]) -> list[str]:
    # Seen and Family fused into one cell ("4 budget-latency")
    seen, fam = c[7].split(None, 1)
    return c[:7] + [seen, fam] + c[8:]


ROW_FIXES = {"bug-081": _fix_081, "bug-085": _split_seen_family, "bug-088": _split_seen_family}


def normalise_status(status: str) -> str:
    if CANON.match(status):
        return status
    for rx, word in STATUS_MAP:
        if rx.search(status):
            return f"{word}: {status}"
    raise ValueError(f"status outside the vocabulary and the map: {status!r}")


def is_archivable(status: str) -> bool:
    return re.match(r"[`*_ ]*(fixed|closed)\b", status, re.I) is not None


def row_line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    before_text = REG.read_text()
    before = checks.registry_rows(before_text)
    lines = before_text.splitlines()

    kept, archived, index = [], [], []
    repaired, renamed = [], []
    in_index = False
    for ln in lines:
        if ln.strip() == INDEX_HEADER:
            in_index = True
        m = ROW_RE.match(ln)
        if not m:
            if ln.strip() and not ln.lstrip().startswith("|"):
                in_index = False
            kept.append(ln)
            continue
        if in_index:                      # an index row from an earlier run: keep it as it is
            kept.append(ln)
            continue
        bid = m.group(1)
        cells = split_cells(esc_code_pipes(ln))
        if bid in ROW_FIXES and len(cells) != NCOLS:
            cells = ROW_FIXES[bid](cells)
        if len(cells) != NCOLS:
            raise SystemExit(f"{bid}: {len(cells)} cells after repair, want {NCOLS}")
        if not cells[7].isdigit() or cells[8] not in FAMILIES:
            raise SystemExit(f"{bid}: Seen {cells[7]!r} / Family {cells[8]!r} not valid")
        new_status = normalise_status(cells[6])
        if new_status != cells[6]:
            renamed.append((bid, cells[6][:50], new_status.split(":")[0]))
            cells[6] = new_status
        new_line = row_line(cells)
        if split_cells(ln) != cells:
            repaired.append(bid)
        if is_archivable(cells[6]):
            archived.append((bid, new_line, cells))
        else:
            kept.append(new_line)

    # the index table: one row per archived bug, status verbatim, the sha the check would read
    for bid, _, cells in archived:
        sha = checks._fixed_sha({"status": cells[6], "fix": cells[4]})
        index.append(row_line([bid, cells[6], f"`{sha}`" if sha else "-",
                               "[[finished-bugs#rows]]"]))

    out = "\n".join(kept).rstrip("\n")
    idx_block = ""
    if index:
        marker = "## Archived rows {#archived}"
        if marker not in out:
            out += ("\n\n" + marker + "\n\n"
                    "Rows that read `fixed` or `closed` live whole in [[finished-bugs#rows]] "
                    "(`scripts/bug-registry-tidy.py` moves them). This index keeps one line per "
                    "archived row, so a commit that names an archived bug still finds its row "
                    "(R158) and its status and fix sha stay as they were (R162). {#archived-body}"
                    "\n\nrel: catalogs -> [[finished-bugs]]\n\n" + INDEX_HEADER + "\n" + INDEX_SEP)
        idx_block = "\n".join(index)
        out += "\n" + idx_block
    out += "\n"

    after = checks.registry_rows(out)
    lost = set(before) - set(after)
    if lost:
        raise SystemExit(f"ids no longer read by checks.registry_rows: {sorted(lost)[:10]}")
    for bid, _, cells in archived:
        old, new = before[bid], after[bid]
        if bid in repaired:
            # its old reading was the shifted cells; the repaired row must name a reachable sha
            sha = checks._fixed_sha(new)
            if checks._is_fixed(new.get("status", "")) and (
                    sha is None or checks._git(REPO, "merge-base", "--is-ancestor", sha,
                                               "master", ok=(0, 1, 128)).returncode != 0):
                print(f"  note    {bid}: repaired fixed row names no sha reachable from master "
                      f"({sha}); the fixed-is-reachable report will name it")
            continue
        if checks._is_fixed(old.get("status", "")) and (
                (old.get("status"), checks._fixed_sha(old))
                != (new.get("status"), checks._fixed_sha(new))):
            raise SystemExit(f"{bid}: archived status or sha changed "
                             f"({old.get('status')!r} -> {new.get('status')!r})")

    print(f"rows {len(before)}: repaired {len(repaired)}, statuses normalised {len(renamed)}, "
          f"archived {len(archived)}, left in the registry {len(before) - len(archived)}")
    for bid, old, word in renamed:
        print(f"  status  {bid}: {old!r} -> {word}: ...")
    print(f"  repaired: {', '.join(repaired)}")
    if args.dry_run:
        print("dry run: nothing written")
        return 0

    if ARCH.exists():
        arch_text = ARCH.read_text().rstrip("\n")
    else:
        arch_text = ("---\ngmd: \"0.1\"\nid: finished-bugs\ntitle: \"Finished bugs — fixed and "
                     "closed registry rows, moved whole from the bug registry\"\ntags: [process, "
                     "bugs, archive]\nmetadata:\n  node_type: registry\n---\n\n"
                     "# Finished bugs {#root}\n\nFixed and closed rows of [[bug_registry]], moved "
                     "here whole by `scripts/bug-registry-tidy.py` (the user, 2026-12-01). The "
                     "registry keeps a one-line index row for each. {#lead}\n\n"
                     "rel: part-of -> [[bug_registry]]\n\n## Rows {#rows}\n\n" + HEADER + "\n" + SEP)
    arch_text += "\n" + "\n".join(line for _, line, _ in archived) + "\n"
    REG.write_text(out)
    ARCH.write_text(arch_text)
    print(f"wrote {REG.relative_to(REPO)} ({len(out):,} B, was {len(before_text):,} B) and "
          f"{ARCH.relative_to(REPO)} ({len(arch_text):,} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
