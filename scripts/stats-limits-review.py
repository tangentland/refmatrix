#!/usr/bin/env python3
"""scripts/stats-limits-review.py — task 1m's 7-day review of the agent run limits: keep, raise
or lower each default under the bands written before the install.

Why: task 1m (agent run limits, L403) shipped in 0.90.3 (2026-11-30). Its bands
(`workflow/measurements/1m-agent-limits-evidence.md#bands`) decide each default "after 7 days"
on the stop rows: stops in at most 15% of agents launched -> keep; 15-30% -> raise to 1.25 x the
week's p90; a first-round stop the lead amends with no change of plan -> raise to 1.25 x that
agent's final count; for active minutes, a time stop in more than 1 in 10 boxed agents means
the boxes are short. The rows the review needs do not last the week: the limits files and the
launch ledger are reaped after 7 days (`agent_ledger.KEEP_S`, D12), so an agent from day 1 is
gone by day 8. `snapshot` copies them aside; `review` reads the copy and the live files.

  scripts/stats-limits-review.py snapshot [--store DIR] [--out DIR]   (daily; idempotent)
  scripts/stats-limits-review.py review [--store DIR] [--out DIR] [--since ISO-TIME]

Counts come from the dev tree's `agent_limits.tally` (the hook's own arithmetic, not a copy).
The judgement calls the bands leave to the lead (was a stop amended with no change of plan; was
a runaway hand-stopped) are listed, not decided. Reads the store only; writes only under --out
(default `workflow/review-output/stats/1m-limits/`, gitignored).
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))   # the dev tree's agent_limits, read-only
from refmatrix import agent_limits  # noqa: E402

DEFAULT_OUT = REPO / "workflow" / "review-output" / "stats" / "1m-limits"
INSTALL = "2026-11-30T23:55:00-08:00"   # 0.90.3 deployed (handoff.md #position)
KEEP, RAISE = 0.15, 0.30                # the bands' stop shares


def _lines(p: Path) -> "list[str]":
    try:
        return [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    except FileNotFoundError:
        return []


def _merge(dst: Path, src_lines: "list[str]") -> int:
    """Append to `dst` every line of `src_lines` it does not hold yet; return the count."""
    have = set(_lines(dst))
    new = [x for x in src_lines if x not in have]
    if new:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("a", encoding="utf-8") as f:
            f.write("".join(x + "\n" for x in new))
    return len(new)


def snapshot(store: Path, out: Path) -> int:
    n = _merge(out / "launches.jsonl", _lines(store / "agents" / "launches.jsonl"))
    files = sorted(agent_limits.limits_dir(store).glob("*.jsonl"))
    for f in files:
        n += _merge(out / "limits" / f.name, _lines(f))
    print(f"snapshot: {n} new row(s) from {len(files)} limits file(s) and the launch ledger"
          f" -> {out}")
    return 0


def _rows(lines: "list[str]", where: str) -> "list[dict]":
    rows, bad = [], 0
    for x in lines:
        try:
            rows.append(json.loads(x))
        except ValueError:
            bad += 1
    if bad:
        print(f"warning: {where}: {bad} unreadable line(s)", file=sys.stderr)
    return rows


def _p90(xs: "list[float]") -> float:
    if len(xs) < 2:
        return xs[0] if xs else 0.0
    return statistics.quantiles(xs, n=10, method="inclusive")[-1]


def review(store: Path, out: Path, since: str) -> int:
    d0 = datetime.fromisoformat(since)
    t0 = (d0 if d0.tzinfo else d0.replace(tzinfo=timezone.utc)).timestamp()
    launch_lines = sorted(set(_lines(store / "agents" / "launches.jsonl"))
                          | set(_lines(out / "launches.jsonl")))
    launches = {}
    for r in _rows(launch_lines, "launches"):
        if r.get("event") == "launch" and r.get("agent_id") and (r.get("ts") or 0) >= t0:
            launches[agent_limits.safe_id(str(r["agent_id"]))] = r
    names = {f.name for f in agent_limits.limits_dir(store).glob("*.jsonl")}
    names |= {f.name for f in (out / "limits").glob("*.jsonl")}
    agents = []
    for name in sorted(names):
        lines = sorted(set(_lines(agent_limits.limits_dir(store) / name))
                       | set(_lines(out / "limits" / name)),
                       key=lambda x: json.loads(x).get("t", 0) if x.startswith("{") else 0)
        rows = _rows(lines, name)
        sid = name[:-len(".jsonl")]
        lr = launches.get(sid)
        first = min((r["t"] for r in rows if isinstance(r.get("t"), (int, float))), default=0)
        if lr is None and first < t0:
            continue                    # launched before the window (or its row is reaped)
        cls = agent_limits.class_of((lr or {}).get("subagent_type"))
        agents.append({"id": sid, "name": (lr or {}).get("name") or sid, "cls": cls,
                       "counts": agent_limits.tally(rows),
                       "stops": [f"{r['stop']} {r.get('n')}/{r.get('max')}"
                                 for r in rows if "stop" in r],
                       "launched": bool(lr)})
    launched = len(launches)
    now = datetime.now(timezone.utc)
    day = int((now.timestamp() - t0) // 86400) + 1
    print(f"# 1m limits review: {store}, since {since} (day {day} of 7)\n")
    print(f"agents launched: {launched}; with a limits file: {len(agents)}"
          f" (build {sum(a['cls'] == 'build' for a in agents)},"
          f" review {sum(a['cls'] == 'review' for a in agents)})\n")
    print("| limit | class | default | n | p50 | p90 | max | stops | share | band |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for k in agent_limits.KEYS:
        for cls in ("build", "review"):
            xs = [a["counts"][k] for a in agents if a["cls"] == cls]
            n_cls = sum(1 for lr in launches.values()
                        if agent_limits.class_of(lr.get("subagent_type")) == cls)
            stops = sum(1 for a in agents if a["cls"] == cls
                        and any(str(s).startswith(k) for s in a["stops"]))
            share = stops / n_cls if n_cls else 0.0
            d = agent_limits.DEFAULTS[cls][k]
            if not xs:
                band = "no data"
            elif k == "active_min":
                band = "boxes short: tell the lead" if share > 0.10 else "keep"
            elif share <= KEEP:
                band = "keep"
            elif share <= RAISE:
                band = f"raise to {round(1.25 * _p90(xs))}"
            else:
                band = "past the bands: to the user"
            f = agent_limits.fmt
            print(f"| {k} | {cls} | {d} | {len(xs)} | {f(statistics.median(xs)) if xs else '-'}"
                  f" | {f(_p90(xs)) if xs else '-'} | {f(max(xs)) if xs else '-'} | {stops}"
                  f" | {share:.0%} | {band} |")
    stopped = [a for a in agents if a["stops"]]
    print(f"\nstopped agents ({len(stopped)}): the lead judges each (amended with no change of"
          " plan -> raise that limit to 1.25 x its final count):")
    for a in stopped:
        c = a["counts"]
        print(f"- {a['name']} ({a['cls']}): {'; '.join(map(str, a['stops']))} | final"
              f" {c['tool_calls']} calls, {c['commits']} commits, {c['lane_runs']} lane runs,"
              f" {agent_limits.fmt(c['active_min'])} min")
    print("\nnot visible here: a runaway the lead hand-stopped (TaskStop, a stop message) with no"
          " limit fired; the band lowers the nearest limit to its count at the stop.")
    if day < 7:
        print(f"\nnote: day {day} of 7; the band's verdict is due on day 7. Run `snapshot` daily"
              " until then (the live files are reaped after 7 days).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="task 1m's 7-day limits review")
    ap.add_argument("cmd", choices=("snapshot", "review"), nargs="?", default="review")
    ap.add_argument("--store", type=Path, default=REPO / ".refmatrix")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--since", default=INSTALL, help="YYYY-MM-DD (default: the 0.90.3 install)")
    a = ap.parse_args()
    if a.cmd == "snapshot":
        return snapshot(a.store, a.out)
    snapshot(a.store, a.out)
    return review(a.store, a.out, a.since)


if __name__ == "__main__":
    sys.exit(main())
