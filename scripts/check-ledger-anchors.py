#!/usr/bin/env python3
"""The lint gate's third step: in a ch-bsd ledger, every dated bullet ends with exactly one {#id}.

WHY (bug-242, 2026-11-13). Three ch-bsd ledger bullets were committed to
`workflow/bullshit/IMPRESSIONS.md` cut to their first line, with no body and no `{#id}`; each was
a lesson another run was meant to recall, and none was addressable. `tools/gmd/lint.py` passed,
because a bullet without an anchor is legal GMD. This is that workflow's own convention, not
GMD's, so it is a step of `scripts/lint-gmd.sh` and not a rule in the vendored linter
(task-31.3-ledger-anchor-guard `#r2-why`; `tests/test_bug179_anchor_parity.py` pins the linter
to an upstream blob).

The rule (`#r1`):
- a LEDGER DOC is a doc whose frontmatter `id` is `bsd-impressions` or whose `tags` include
  `ledger-archive`; selection is by frontmatter, never by path, so a renamed or moved ledger stays
  covered;
- a DATED BULLET is a line starting `- 20YY-MM-DD` at column 0, outside a code fence, plus the
  lines after it indented by two or more spaces (or a tab); any other line ends the block;
- its ANCHOR is matched by the linter's own `ID_RE` after the linter's own `strip_inline_code`
  (an id in a code span is not an anchor), with the linter's fence rule and frontmatter reader:
  two parsers of one syntax drift (task-bug179-lint-ingest-anchor-parity).

Findings, each `path:line: error: [<code>] <first 60 characters of the bullet>` on stdout, all of
them (the checker never stops at the first): `ledger-no-anchor` (the bug-242 shape),
`ledger-multi-anchor`, `ledger-anchor-not-last` (text follows the id: joined or cut mid-way).

A check whose input vanished must not read as clean (`#r3`): one summary line on stderr, and exit
2 when no ledger doc was found among the targets, or when `workflow/bullshit/IMPRESSIONS.md`
exists under the root (the working directory, which the wrapper sets to the checkout) and was not
selected. Exit codes: 0 clean, 1 findings, 2 could not check.

It runs under `python3`, never the dev interpreter: standard library plus the vendored linter, no
`refmatrix`, so a clone with no `.venv-eval` still runs it (bug-253). Usage:

    python3 scripts/check-ledger-anchors.py <file-or-dir>...
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

LINT_PATH = Path(__file__).resolve().parent.parent / "tools" / "gmd" / "lint.py"
WINDOW_REL = Path("workflow") / "bullshit" / "IMPRESSIONS.md"
WINDOW_ID = "bsd-impressions"
ARCHIVE_TAG = "ledger-archive"
DATED = re.compile(r"^- 20\d\d-\d\d-\d\d\b")
UNDATED = re.compile(r"^- ")
CONTINUATION = re.compile(r"^(?: {2,}|\t)\S")


def _load_lint():
    """The vendored linter, by path (it is a script, not a package). Registered in
    `sys.modules` before it runs: its dataclasses resolve their module by name."""
    name = "_ledger_anchor_lint"
    spec = importlib.util.spec_from_file_location(name, LINT_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _files(targets: list) -> "tuple[list, list]":
    """The `*.md` / `*.gmd` files under the targets (as lint walks them), and the targets that
    do not exist."""
    files, missing = [], []
    for t in targets:
        p = Path(t)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(f for ext in ("*.gmd", "*.md") for f in p.rglob(ext)
                                if f.is_file()))
        else:
            missing.append(t)
    return files, missing


def _is_ledger(fm: dict) -> bool:
    tags = fm.get("tags") or []
    if isinstance(tags, str):
        tags = [tags]
    return fm.get("id") == WINDOW_ID or ARCHIVE_TAG in tags


def _blocks(lint, lines: list, body_start: int):
    """Yield `(first_line_no, [lines])` for each dated bullet, and count the undated ones."""
    blocks, undated = [], 0
    cur = None
    in_code = False
    for idx in range(body_start, len(lines)):
        line = lines[idx]
        if lint.CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
            cur = None
            continue
        if in_code:
            continue
        if DATED.match(line):
            cur = (idx + 1, [line])
            blocks.append(cur)
        elif cur is not None and CONTINUATION.match(line):
            cur[1].append(line)
        else:
            cur = None
            if UNDATED.match(line):
                undated += 1
    return blocks, undated


def _judge(lint, body: list) -> "str | None":
    """The finding code for one bullet's lines, or None when it ends with exactly one anchor."""
    scans = [lint.strip_inline_code(l) for l in body]
    found = [(i, m) for i, s in enumerate(scans) for m in lint.ID_RE.finditer(s)]
    if not found:
        return "ledger-no-anchor"
    if len(found) > 1:
        return "ledger-multi-anchor"
    i, m = found[0]
    last = max(j for j, s in enumerate(scans) if s.strip())
    if i != last or scans[i][m.end():].strip():
        return "ledger-anchor-not-last"
    return None


def main(argv: list) -> int:
    if not argv:
        sys.stderr.write("usage: check-ledger-anchors.py <file-or-dir>...\n")
        return 2
    if not LINT_PATH.is_file():
        sys.stderr.write(f"ledger anchors: gmd lint not found at {LINT_PATH}\n")
        return 2
    lint = _load_lint()
    files, missing = _files(argv)
    window = (Path.cwd() / WINDOW_REL).resolve()
    docs = bullets = findings = undated = 0
    window_selected = False
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as e:
            print(f"{f}:1: error: [ledger-unreadable] {type(e).__name__}: {e}")
            findings += 1
            continue
        fm, body_start = lint.parse_frontmatter(lines)
        if not _is_ledger(fm):
            continue
        docs += 1
        window_selected = window_selected or f.resolve() == window
        blocks, n_undated = _blocks(lint, lines, body_start)
        undated += n_undated
        for line_no, body in blocks:
            bullets += 1
            code = _judge(lint, body)
            if code is not None:
                findings += 1
                print(f"{f}:{line_no}: error: [{code}] {body[0][:60]}")
    sys.stderr.write(f"ledger anchors: {docs} ledger doc(s), {bullets} dated bullet(s), "
                     f"{findings} finding(s), {undated} undated bullet(s) not checked\n")
    could_not = []
    for t in missing:
        could_not.append(f"target not found at {t}")
    if docs == 0:
        could_not.append("no ledger doc among the targets (a doc with id `bsd-impressions` or "
                         "the tag `ledger-archive`): nothing was checked")
    if window.is_file() and not window_selected:
        could_not.append(f"{WINDOW_REL} exists under {Path.cwd()} and was not selected as a "
                         "ledger doc (its id or tags changed, or it is outside the targets)")
    for why in could_not:
        sys.stderr.write(f"ledger anchors: {why}; exit 2\n")
    if could_not:
        return 2
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
