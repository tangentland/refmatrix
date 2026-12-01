#!/usr/bin/env python3
"""scripts/stats-window1-asks.py — window 1's exit count (L351): every `asked` row of the
instruction ledger, joined to what the user answered in the transcript.

Why: L351 (2026-11-29) opened window 1 with I1.c's 15 denies installed as `ask`. Its exit is
"7 days of ask mode with zero wrongful blocks the user did not approve", counted on 2026-12-07,
then a promotion to `deny` in an L-row that states the count. An `asked` row
(`instructions._row`) carries no `tool_use_id` and no outcome, because the answer comes after the
hook returns (bug-390, bsd-0890 r1 S4), so the count could only be built by hand. This is
bug-390's join script: each row is matched to the transcript's `tool_use` by session, agent,
tool and time, and that call's `tool_result` says what happened.

  scripts/stats-window1-asks.py [--store DIR] [--since 2026-11-29] [--json]

Outcomes, per row:
- `declined`: the user said no. The block was upheld.
- `ran`: the user approved and the call ran (`ran, errored` when its result is an error). A deny
  would have blocked it: a candidate over-block for the lead to judge (a bug row if wrongful).
- `blocked by hook`: another hook denied the same call. The ask was never the deciding block.
- `no transcript` / `no tool_use match` / `no tool_result`: printed with the row, never dropped
  (CLAUDE.md #no-silent-failures). A synthetic session (a live check) has no transcript.

Read-only: it reads `<store>/instructions/ledger.jsonl` and the transcripts under
`~/.claude/projects/`; it writes nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROJECTS = Path.home() / ".claude" / "projects"
WINDOW1_INSTALL = "2026-11-29"           # 0.89.1, L351
MATCH_BEFORE_S = 300                     # a hook runs after its tool_use is written
MATCH_AFTER_S = 5                        # clock skew between the hook and the transcript
DECLINED = ("The user doesn't want to proceed with this tool use",
            "tool use was rejected", "Permission for this tool use was denied")


def ts_of(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def transcript_for(session: str, agent_id: "str | None") -> "Path | None":
    """The transcript holding the call: the subagent's own file when the row names an agent."""
    pats = ([f"*/{session}/subagents/agent-{agent_id}.jsonl"] if agent_id else []) + \
        [f"*/{session}.jsonl"]
    for pat in pats:
        hits = sorted(PROJECTS.glob(pat))
        if hits:
            return hits[0]
    return None


def calls_of(path: Path, cache: dict) -> "tuple[list, dict]":
    """([(t, tool_use_id, name)], {tool_use_id: (text, is_error)}) of one transcript."""
    if path in cache:
        return cache[path]
    uses: list = []
    results: dict = {}
    bad = 0
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            content = (r.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for c in content:
                if not isinstance(c, dict):
                    continue
                if c.get("type") == "tool_use" and r.get("timestamp"):
                    uses.append((ts_of(r["timestamp"]), c.get("id"), c.get("name")))
                elif c.get("type") == "tool_result":
                    body = c.get("content")
                    if isinstance(body, list):
                        body = " ".join(x.get("text", "") for x in body if isinstance(x, dict))
                    results[c.get("tool_use_id")] = (str(body or ""), bool(c.get("is_error")))
    if bad:
        print(f"warning: {path}: {bad} unreadable line(s)", file=sys.stderr)
    cache[path] = (uses, results)
    return cache[path]


def outcome_of(text: str, is_error: bool) -> str:
    if any(d in text for d in DECLINED):
        return "declined"
    if text.startswith("PreToolUse:") and "hook error" in text[:80]:
        return "blocked by hook"
    return "ran, errored" if is_error else "ran"


def join(row: dict, cache: dict) -> dict:
    out = {"ts": row.get("ts"), "session": row.get("session"), "agent_id": row.get("agent_id"),
           "agent_type": row.get("agent_type"), "tool": row.get("tool"), "unit": row.get("unit"),
           "tool_use_id": None, "outcome": None, "result": None}
    path = transcript_for(str(row.get("session")), row.get("agent_id"))
    if path is None:
        out["outcome"] = "no transcript"
        return out
    uses, results = calls_of(path, cache)
    t = ts_of(row["ts"])
    lo, hi = t - timedelta(seconds=MATCH_BEFORE_S), t + timedelta(seconds=MATCH_AFTER_S)
    cands = [u for u in uses if u[2] == row.get("tool") and lo <= u[0] <= hi]
    if not cands:
        out["outcome"] = "no tool_use match"
        return out
    _, tid, _ = max(cands, key=lambda u: u[0])
    out["tool_use_id"] = tid
    if tid not in results:
        out["outcome"] = "no tool_result"
        return out
    text, is_err = results[tid]
    out["outcome"] = outcome_of(text, is_err)
    out["result"] = text[:120].replace("\n", " ")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="window 1 asks joined to the user's answers (L351)")
    ap.add_argument("--store", type=Path, default=REPO / ".refmatrix")
    ap.add_argument("--since", default=WINDOW1_INSTALL, help="YYYY-MM-DD (default: install)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    ledger = a.store / "instructions" / "ledger.jsonl"
    since = datetime.fromisoformat(a.since).replace(tzinfo=timezone.utc)
    rows, bad = [], 0
    with ledger.open(encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if r.get("outcome") == "asked" and r.get("ts") and ts_of(r["ts"]) >= since:
                rows.append(r)
    if bad:
        print(f"warning: {ledger}: {bad} unreadable line(s)", file=sys.stderr)
    # A call that two units asked about is two rows; an identical row twice is one ask.
    seen: Counter = Counter()
    uniq = []
    for r in rows:
        k = (r.get("session"), r.get("agent_id"), r.get("tool"), r.get("ts"), r.get("unit"))
        seen[k] += 1
        if seen[k] == 1:
            uniq.append(r)
    cache: dict = {}
    joined = [join(r, cache) for r in uniq]
    for j in joined:
        j["dup"] = seen[(j["session"], j["agent_id"], j["tool"], j["ts"], j["unit"])] - 1
    if a.json:
        print(json.dumps(joined, indent=1))
        return 0
    now = datetime.now(timezone.utc)
    day = (now - since).days + 1
    print(f"# window 1 asks (L351): {ledger}, since {a.since} (day {day} of 7)\n")
    print(f"asked rows: {len(rows)} ({len(rows) - len(uniq)} identical duplicates folded)\n")
    print("| ts | session | agent | unit | tool | outcome | result |")
    print("|---|---|---|---|---|---|---|")
    for j in joined:
        dup = f" ×{j['dup'] + 1}" if j["dup"] else ""
        print(f"| {j['ts']} | {str(j['session'])[:8]} | {j['agent_type'] or '-'} | {j['unit']}{dup}"
              f" | {j['tool']} | {j['outcome']} | {j['result'] or ''} |")
    by_unit: dict = {}
    for j in joined:
        by_unit.setdefault(j["unit"], Counter())[j["outcome"]] += 1
    print("\n| unit | " + " | ".join(("declined", "ran", "other")) + " |\n|---|---|---|---|")
    for u, c in sorted(by_unit.items()):
        ran = c["ran"] + c["ran, errored"]
        other = sum(c.values()) - c["declined"] - ran
        print(f"| {u} | {c['declined']} | {ran} | {other} |")
    total = Counter(j["outcome"] for j in joined)
    ran = total["ran"] + total["ran, errored"]
    print(f"\nexit count: {ran} approved ask(s) a deny would have blocked (each for the lead to judge"
          f" as wrongful or not), {total['declined']} declined, "
          f"{len(joined) - ran - total['declined']} unjoined")
    return 0


if __name__ == "__main__":
    sys.exit(main())
