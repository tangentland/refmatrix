#!/usr/bin/env python3
"""Name every agent clone head the plan-of-plans does not (L287, 2026-11-26).

Why: the POP fell behind twice in one day (H1.c1 GREEN `1a10931d`, U1 r5-r7) because agent
work lands in littlebig clones and the lead recorded it only in a ledger row or not at all.
The user: "we need the pop current at compaction". Nothing tied the POP to compaction: the
PreCompact hook runs only `rmx save-state --precompact`, which never reads it.

For every row of `scripts/lane-groups.conf` that names an agent (the 3rd column), the clone's
task-branch head must be named in `workflow/plan-of-plans.md` by a 7-12 char sha prefix. A head
that is scaffolding (a `mut*` or `*probe*` branch, or a commit whose subject starts `MUTANT` or
says "(not for merge)") falls back to the newest local branch head that is neither. Each head the POP does not name is one line:

    POP behind <agent>: <clone> <branch> <sha> <age> "<subject>"

A clone that cannot be read is a line too, never a skip (CLAUDE.md #no-silent-failures).
Exit 0 when the check ran (lines or none), 1 when the conf or the POP cannot be read.

`--min-age MIN` names only heads older than MIN minutes. The watch passes 45, the agents'
check-in interval (operating-rules #time): an agent commits many times between reports, and the
lead records the report, not each commit, so a head is drift only once a report was due. The compaction check
passes nothing, so the handoff names every unrecorded head, however new.

Task 35.3 D4: the POP's tables are views over record files, so "named in the POP" is named in
`plan-of-plans.md` or in any file its views read (the vendored `tools/gmd/lint.py`'s
`view_sources`): a sha in a record's `refs` or body counts, though no view shows it. A toolkit
that cannot load is `POP drift: cannot run`, exit 1, never a narrower search; a source file that
cannot be read is one `POP drift: cannot read <file>: <error>` line, never a silent skip. It runs
as a recall check inside SessionStart (`handoff.py` `RECALL_CHECK_TIMEOUT_S`, 3 s), so loading
the linter and reading the records stays well inside that.

Callers: `scripts/utilization.py watch` (each sample, an alert on any line) and
`.claude/recall-checks/pop-drift` (the compaction handoff's anomalies, once L287 (3) ships).
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CONF = REPO / "scripts" / "lane-groups.conf"
POP = REPO / "workflow" / "plan-of-plans.md"
LINT_PATH = REPO / "tools" / "gmd" / "lint.py"
GIT_TIMEOUT = 5.0


def _git(clone: str, *args: str) -> str:
    out = subprocess.run(["git", "-C", clone, *args], capture_output=True, text=True,
                         timeout=GIT_TIMEOUT)
    if out.returncode != 0:
        raise RuntimeError((out.stderr.strip() or f"git exit {out.returncode}").splitlines()[0])
    return out.stdout.strip()


def agent_rows(conf_text: str) -> "list[tuple[str, str]]":
    """(clone, agent) for every conf row with an agent column."""
    rows = []
    for line in conf_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 3:
            rows.append((parts[1], parts[2]))
    return rows


def _is_mutant(branch: str, subject: str) -> bool:
    """A mutant or a reviewer's probe branch is scaffolding, not a state the POP records: the
    review report names its probe sha when the lead persists it."""
    return (branch.startswith("mut") or "probe" in branch or subject.startswith("MUTANT")
            or "(not for merge)" in subject)


def task_head(clone: str) -> "tuple[str, str, int, str]":
    """(branch, sha, commit epoch, subject) of the clone's newest non-mutant branch head,
    preferring the checked-out branch."""
    cur = _git(clone, "rev-parse", "--abbrev-ref", "HEAD")
    if cur != "HEAD":
        sha, ts, subj = _git(clone, "log", "-1", "--format=%H%x00%ct%x00%s", cur).split("\0", 2)
        if not _is_mutant(cur, subj):
            return cur, sha, int(ts), subj
    refs = _git(clone, "for-each-ref", "--sort=-committerdate",
                "--format=%(refname:short)%00%(objectname)%00%(committerdate:unix)%00%(subject)",
                "refs/heads/")
    for line in refs.splitlines():
        branch, sha, ts, subj = line.split("\0", 3)
        if not _is_mutant(branch, subj):
            return branch, sha, int(ts), subj
    raise RuntimeError("no non-mutant branch head")


def named_in(sha: str, pop_text: str) -> bool:
    return re.search(rf"\b{sha[:7]}[0-9a-f]{{0,5}}\b", pop_text) is not None


def _age(epoch: int, now: float) -> str:
    m = max(0, int((now - epoch) // 60))
    return f"{m}m" if m < 120 else f"{m // 60}h"


def drift_lines(conf_text: str, pop_text: str, now: "float | None" = None,
                min_age_s: float = 0.0) -> "list[str]":
    now = time.time() if now is None else now
    lines = []
    for clone, agent in agent_rows(conf_text):
        try:
            branch, sha, ts, subj = task_head(clone)
        except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
            lines.append(f"POP drift: cannot read {agent}'s clone {clone}: {exc}")
            continue
        if not named_in(sha, pop_text) and now - ts >= min_age_s:
            lines.append(f'POP behind {agent}: {clone} {branch} {sha[:8]} {_age(ts, now)} '
                         f'"{subj[:90]}"')
    return lines


def load_lint():
    """The vendored linter, loaded by path (as `check-ledger-anchors.py` loads it); registered in
    `sys.modules` before it runs: its dataclasses resolve their module by name."""
    name = "_pop_drift_lint"
    spec = importlib.util.spec_from_file_location(name, LINT_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {LINT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def source_texts(sources: "list[Path]") -> "tuple[list[str], list[str]]":
    """(the text of every file the POP's views read, one `POP drift: cannot read <file>: <error>`
    line per file that cannot be read)."""
    texts, unread = [], []
    for f in sources:
        try:
            texts.append(Path(f).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            try:
                name = Path(f).resolve().relative_to(REPO.resolve()).as_posix()
            except ValueError:
                name = str(f)
            unread.append(f"POP drift: cannot read {name}: {exc}")
    return texts, unread


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-age", type=float, default=0.0, metavar="MIN",
                    help="name only heads older than MIN minutes (the watch passes 45)")
    a = ap.parse_args()
    try:
        conf_text = CONF.read_text(encoding="utf-8")
        pop_text = POP.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"POP drift: cannot run: {exc}")
        return 1
    try:
        lint = load_lint()
        sources = lint.view_sources(POP)
    except Exception as exc:  # noqa: BLE001 -- a toolkit that cannot load stops the check, named
        print(f"POP drift: cannot run: the vendored linter {LINT_PATH} does not load: {exc}")
        return 1
    texts, unread = source_texts(sources)
    for line in unread:
        print(line)
    for line in drift_lines(conf_text, "\n".join([pop_text, *texts]),
                            min_age_s=a.min_age * 60):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
