#!/usr/bin/env python3
"""scripts/stats-hook-bytes.py — task 25.1's live check after deploy: the per-hook delivered
byte distribution, re-read from each store's `recall-events.jsonl`, beside 25.1's baseline;
plus the ledger's size and 7-day growth (Q86 = a, L252).

Why: 25.1 (`task-25.1-recall-hook-byte-budget.md` #why) measured the hook payloads before its
byte budget: refmatrix `prompt_recall` p50 15,445 B with 102 of 130 over 10 kB, and cliquedb's
over 10 kB on 123 of 129 prompts, where Claude Code shows a ~2 KB preview instead of the text
(`reference_hook_output_10k_cap`). Its "live check after deploy" (not a gate) asks for the same
table after a week of use, on refmatrix and cliquedb; `plan-25-hook-bytes.md` left it to the
lead. Q86 kept `recall-events.jsonl` whole and asked for its size and 7-day growth to be
printed, with rotation decided at 1 GiB.

  scripts/stats-hook-bytes.py [--store DIR ...] [--days 7] [--json]

With no --store, every store a launchd daemon serves (`~/Library/LaunchAgents/
com.refmatrix.daemon.*.plist`). One query is one hook delivery: its `payload_bytes` (the same on
every `delivered` row of the query). Counts and bytes only; no text is read. Read-only.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

LAUNCH_AGENTS = Path.home() / "Library" / "LaunchAgents"
CAP = 10_000                            # the hook output cap, in characters
ROTATE_AT = 1 << 30                     # Q86: rotation is decided at 1 GiB
CHANNELS = ("prompt_recall", "scan_prompt", "session_start", "precompact", "recall", "context")
BASELINE = {                            # 25.1 #why: p50 / p90 / max, over 10 kB of n
    ("refmatrix", "prompt_recall"): "15,445 / 19,037 / 30,679; 102 of 130",
    ("refmatrix", "scan_prompt"): "7,205 / 9,787 / 11,555; 9 of 138",
    ("refmatrix", "session_start"): "24,680",
    ("cliquedb", "prompt_recall"): "22,258 / 28,622 / 59,196; 123 of 129",
    ("cliquedb", "scan_prompt"): "max 7,511",
    ("cliquedb", "session_start"): "35,395",
}


def daemon_stores() -> "list[Path]":
    out = []
    for p in sorted(LAUNCH_AGENTS.glob("com.refmatrix.daemon.*.plist")):
        m = re.search(r"<string>([^<]*/\.refmatrix)</string>", p.read_text(encoding="utf-8"))
        if m:
            out.append(Path(m.group(1)))
        else:
            print(f"warning: {p.name}: no store root found", file=sys.stderr)
    return out


def pct(xs: "list[int]", q: int) -> int:
    if len(xs) < 2:
        return xs[0] if xs else 0
    return round(statistics.quantiles(xs, n=100, method="inclusive")[q - 1])


def measure(store: Path, since: datetime) -> dict:
    path = store / "recall-events.jsonl"
    res = {"store": str(store), "name": store.parent.name, "exists": path.exists(),
           "size": 0, "rows": 0, "rows_window": 0, "bytes_window": 0, "bad": 0, "channels": {}}
    if not path.exists():
        return res
    res["size"] = path.stat().st_size
    per_query: dict = {}
    cut = since.isoformat()[:19]
    with path.open("rb") as f:
        for raw in f:
            res["rows"] += 1
            try:
                r = json.loads(raw)
            except ValueError:
                res["bad"] += 1
                continue
            ts = str(r.get("ts") or "")
            if ts[:19] < cut:
                continue
            res["rows_window"] += 1
            res["bytes_window"] += len(raw)
            if r.get("stage") == "delivered" and isinstance(r.get("payload_bytes"), int):
                per_query[(r.get("channel"), r.get("query_id"))] = r["payload_bytes"]
    by_ch: dict = {}
    for (ch, _q), b in per_query.items():
        by_ch.setdefault(ch, []).append(b)
    for ch, xs in by_ch.items():
        xs.sort()
        res["channels"][ch] = {"n": len(xs), "p50": pct(xs, 50), "p90": pct(xs, 90),
                               "max": xs[-1], "over_cap": sum(1 for x in xs if x > CAP)}
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="25.1's hook byte distribution after deploy")
    ap.add_argument("--store", type=Path, action="append")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    stores = a.store or daemon_stores()
    since = datetime.now(timezone.utc) - timedelta(days=a.days)
    results = [measure(s, since) for s in stores]
    if a.json:
        print(json.dumps(results, indent=1))
        return 0
    print(f"# hook bytes (25.1 live check), last {a.days} days, since {since:%Y-%m-%dT%H:%MZ}\n")
    print("| store | channel | deliveries | p50 / p90 / max B | over 10 kB | 25.1 baseline |")
    print("|---|---|---|---|---|---|")
    for r in results:
        order = [c for c in CHANNELS if c in r["channels"]] + \
            sorted(c for c in r["channels"] if c not in CHANNELS)
        for ch in order:
            c = r["channels"][ch]
            print(f"| {r['name']} | {ch} | {c['n']} | {c['p50']:,} / {c['p90']:,} / {c['max']:,}"
                  f" | {c['over_cap']} of {c['n']} | {BASELINE.get((r['name'], ch), '-')} |")
    print("\n| store | recall-events.jsonl | rows | rows in window | growth in window | days to 1 GiB |")
    print("|---|---|---|---|---|---|")
    for r in results:
        if not r["exists"]:
            print(f"| {r['name']} | absent | - | - | - | - |")
            continue
        per_day = r["bytes_window"] / a.days
        left = (ROTATE_AT - r["size"]) / per_day if per_day else float("inf")
        print(f"| {r['name']} | {r['size'] / 1e6:,.1f} MB | {r['rows']:,} | {r['rows_window']:,}"
              f" | {r['bytes_window'] / 1e6:,.1f} MB ({per_day / 1e6:.2f} MB/day)"
              f" | {'-' if left == float('inf') else f'{left:,.0f}'} |")
        if r["bad"]:
            print(f"warning: {r['store']}: {r['bad']} unreadable line(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
