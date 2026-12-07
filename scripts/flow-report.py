#!/usr/bin/env python3
"""scripts/flow-report.py — a release commit's flow report (L384, a measure, not a guard).

Why: release-deploy `#checklist-release` step 4 asks the release commit's body for the
(overhead + tests) : code ratio by L384's definition and, per task, the agents, lane runs, review
passes and wall time. 0.92.0's report (725b7abc) was counted by hand; the scripts the lead runs
for rmx live in the project (the user, 2026-12-07), so 0.93.0's comes from here.

  scripts/flow-report.py <base> [<head>] [--root DIR]

Lines changed (added + deleted, `git diff --numstat base..head`):
- code: hand-written `src/**/*.py` and `mod/src/**/*.ts`;
- tests: `tests/**` and `mod/tests/**`;
- other: everything else;
- excluded from all three (generated, committed logs, raw data): `mod/src/generated/`,
  `workflow/review-output/`, `eval/datasets/`, and `*.log`, `*.jsonl`, `*.csv`, `*.tsv` files.
Binary files have no line counts; they are counted and printed, never dropped.

Agents: every `launch` row of `.refmatrix/agents/launches.jsonl` between `<base>`'s commit
time and `<head>`'s (now, for HEAD);
per agent the tally of its limits file (`agent_limits.tally`, the hook's own arithmetic): lane
runs, tool calls, and wall minutes from the launch to its last counted call, idle included. A
limits file reaped after 7 days is read from the 1m snapshot
(`workflow/review-output/stats/1m-limits/limits/`); an agent with neither is printed as such.
Review passes are the `ch-bsd` launches. Read-only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))   # the dev tree's agent_limits, read-only
from refmatrix import agent_limits  # noqa: E402

EXCLUDE_PREFIX = ("mod/src/generated/", "workflow/review-output/", "eval/datasets/")
EXCLUDE_SUFFIX = (".log", ".jsonl", ".csv", ".tsv")
SNAPSHOT = REPO / "workflow" / "review-output" / "stats" / "1m-limits" / "limits"


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True,
                          text=True).stdout


def kind_of(path: str) -> "str | None":
    """`code`, `tests`, `other`, or None for an excluded path."""
    if path.startswith(EXCLUDE_PREFIX) or path.endswith(EXCLUDE_SUFFIX):
        return None
    if path.startswith("tests/") or path.startswith("mod/tests/"):
        return "tests"
    if (path.startswith("src/") and path.endswith(".py")) or \
       (path.startswith("mod/src/") and path.endswith(".ts")):
        return "code"
    return "other"


def lines(base: str, head: str) -> "tuple[dict[str, int], list[str]]":
    out = {"code": 0, "tests": 0, "other": 0, "excluded": 0}
    binary: list[str] = []
    for row in _git("diff", "--numstat", f"{base}..{head}").splitlines():
        a, d, path = row.split("\t", 2)
        if a == "-":
            binary.append(path)
            continue
        k = kind_of(path)
        out[k or "excluded"] += int(a) + int(d)
    return out, binary


def _limits_rows(root: Path, agent_id: str) -> "list[dict] | None":
    for f in (agent_limits.limits_file(root / ".refmatrix", agent_id),   # the store dir
              SNAPSHOT / f"{agent_limits.safe_id(agent_id)}.jsonl"):
        if f.is_file():
            return [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return None


def agents(root: Path, since: float, until: float) -> "list[dict]":
    ledger = root / ".refmatrix" / "agents" / "launches.jsonl"
    out = []
    for x in ledger.read_text().splitlines():
        if not x.strip():
            continue
        r = json.loads(x)
        if r.get("event") != "launch" or not since <= float(r.get("ts", 0)) <= until:
            continue
        rows = _limits_rows(root, r["agent_id"])
        a = {"name": r.get("name") or "", "type": r.get("subagent_type") or "",
             "id": r["agent_id"], "ts": float(r["ts"]), "rows": rows is not None}
        if rows is not None:
            t = agent_limits.tally(rows)
            a.update(lane=t["lane_runs"], calls=t["tool_calls"],
                     wall=((t["last_t"] - a["ts"]) / 60.0) if t["last_t"] else 0.0)
        out.append(a)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="a release commit's flow report (L384)")
    ap.add_argument("base")
    ap.add_argument("head", nargs="?", default="HEAD")
    ap.add_argument("--root", type=Path, default=REPO)
    o = ap.parse_args()
    n, binary = lines(o.base, o.head)
    ratio = (n["other"] + n["tests"]) / n["code"] if n["code"] else float("inf")
    print(f"Flow (L384, a measure): {o.base}..{o.head}, code (src/*.py + mod/src/*.ts "
          f"hand-written) {n['code']:,} / tests {n['tests']:,} / other {n['other']:,} lines "
          f"changed ({n['excluded']:,} excluded: generated, committed logs, raw data; "
          f"{len(binary)} binary), (overhead + tests) : code = {ratio:.2f}.")
    since = float(_git("log", "-1", "--format=%ct", o.base).strip())
    # a past range ends at its head's commit; HEAD's range runs to now
    until = float(_git("log", "-1", "--format=%ct", o.head).strip()) if o.head != "HEAD" \
        else float("inf")
    ag = agents(o.root, since, until)
    named = [a for a in ag if a["name"] and a["rows"]]
    unnamed = [a for a in ag if not a["name"] and a["rows"]]
    missing = [a for a in ag if not a["rows"]]
    print("Per agent launched after the base (limits ledger: lane runs / calls / wall min, idle "
          "included): " + ", ".join(f"{a['name']} {a['lane']}/{a['calls']}/{a['wall']:.0f}"
                                   for a in named) + ".")
    calls = sum(a["calls"] for a in ag if a["rows"])
    lanes = sum(a["lane"] for a in ag if a["rows"])
    span = (f" ({min(a['calls'] for a in unnamed)}-{max(a['calls'] for a in unnamed)} calls each)"
            if unnamed else "")
    print(f"{len(ag)} agents ({len(named)} named above; {len(unnamed)} unnamed helpers{span}), "
          f"{lanes} lane runs, {calls:,} calls.")
    reviews = [a["name"] or a["id"] for a in ag if a["type"] == "ch-bsd"]
    print("Review passes: " + (", ".join(reviews) if reviews else "none") + ".")
    if missing:
        print(f"No limits file (live or snapshot) for {len(missing)} agent(s): "
              + ", ".join(a["name"] or a["id"] for a in missing) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
