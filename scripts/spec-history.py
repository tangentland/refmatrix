#!/usr/bin/env python3
"""spec-history: for each task spec, find its longest version in git history and compare it
with the current file.

Why: L550 (2026-12-07) found that specs written under the one-page rule (L165, 2026-11-15 to
L550) dropped detail to fit a page; the restore passes recovered interfaces, refusals, failure
modes and risks. The user then asked (L554) to check every unbuilt spec for a more detailed
version in recent history to compare against. This lists, per spec, the current line count,
the longest earlier version (sha, date, lines) and the drop, so a reviewer reads only the specs
whose history holds more than the file does now. Renames are followed (`git log --follow`).

Usage: scripts/spec-history.py [--since YYYY-MM-DD] [--min-drop N] [paths...]
  default paths: every task-*.md under workflow/plans/ (finished plans excluded).
  A spec is listed when its longest version since --since is at least --min-drop lines longer
  than the current file. Exit 0; a git error is printed and exits 1 (never skipped).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"spec-history: git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def versions(path: str, since: str) -> list[tuple[str, str, str]]:
    """(sha, date, path at that sha) for every commit touching the file, newest first."""
    out = git("log", "--follow", f"--since={since}", "--format=%H %as", "--name-only", "--", path)
    rows, sha, date = [], None, None
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 40:
            sha, date = parts
        elif sha:
            rows.append((sha, date, line.strip()))
            sha = None
    return rows


def lines_at(sha: str, path: str) -> int | None:
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{sha}:{path}"],
                       capture_output=True, text=True)
    return None if r.returncode != 0 else len(r.stdout.splitlines())  # deleted at that sha


def status(p: Path) -> str:
    for line in p.read_text().splitlines()[:40]:
        s = line.strip()
        if s.startswith("status:"):
            return s.split(":", 1)[1].strip()
    return "-"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-10-15")
    ap.add_argument("--min-drop", type=int, default=20)
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args()
    paths = a.paths or sorted(str(p.relative_to(ROOT)) for p in (ROOT / "workflow/plans").rglob("task-*.md"))
    shown = 0
    print("status | now | longest | drop | longest at | spec")
    for path in paths:
        cur = len((ROOT / path).read_text().splitlines())
        best = (cur, "-", "-")
        for sha, date, at in versions(path, a.since):
            n = lines_at(sha, at)
            if n is not None and n > best[0]:
                best = (n, sha[:8], date)
        if best[0] - cur >= a.min_drop:
            shown += 1
            print(f"{status(ROOT / path)} | {cur} | {best[0]} | {best[0] - cur} | {best[1]} {best[2]} | {path}")
    print(f"{shown} of {len(paths)} spec(s) have a version at least {a.min_drop} lines longer since {a.since}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
