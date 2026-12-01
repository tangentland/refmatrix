#!/usr/bin/env python3
"""Task 24.0 R2, R3: how often each hook command runs per prompt (from a COPY of `cli.log`), joined
with the harness's per-command timings into the wait and the sum per prompt, and the committed report.

    report.py --cli-log FILE [--harness-json FILE] --now ISO --window-days N
              [--json] [--out FILE --stage before]

Counts only, never a raw row, an argv value or a cwd in any output (feedback_no_raw_prompts_in_public_repo).

How a row is attributed (L417, d3: no new field in any `cli.log` row). A row's session is its `cwd`.
A PROMPT is one `focus hook --event input` marker row; it runs until the next marker of the same cwd.
A UserPromptSubmit row (the marker itself, `scan-prompt ...`, `memory recall --stdin-json`,
`rules fire --event UserPromptSubmit`) goes with the nearest marker within 2 s on either side (its
siblings run in parallel and may log first); every other row goes with the last marker at or before
it. Every non-blank line is counted exactly once: as a counted row or under one named exclusion, in
this order: unparseable, not a hook row, outside the window, no `cwd`, a cwd with no prompt marker
(an agent's clone), before the cwd's first prompt.

Limitation: two sessions at once in the same cwd merge into one stream of prompts; their rows are
attributed by time alone.
"""
from __future__ import annotations

import argparse
import bisect
import importlib.util
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("hook_cost_harness", _HERE / "harness.py")
harness = importlib.util.module_from_spec(_spec)
sys.modules.setdefault(_spec.name, harness)
_spec.loader.exec_module(harness)

MARKER = "focus hook --event input"
TOOL_PRE = "focus hook --event tool-pre"
PROMPT_EVENT_KEYS = ("scan-prompt", "memory recall --stdin-json", "rules fire --event UserPromptSubmit")
SIBLING_WINDOW_S = 2
PER_PROMPT_EVENTS = ("UserPromptSubmit", "Stop")           # run once per prompt when they log nothing
PER_TOOL_EVENTS = ("PreToolUse", "PostToolUse")            # run once per tool call when they log nothing
EXCLUDED_ORDER = ("no_cwd", "unparseable", "outside_window", "before_first_prompt", "not_hook",
                  "no_prompt_cwd")


def _is_prompt_event_key(key: str) -> bool:
    return key == MARKER or any(key == p or key.startswith(p + " ") for p in PROMPT_EVENT_KEYS)


def _p50(values: "list[float]") -> "float | None":
    return float(statistics.median(values)) if values else None


def read_log(path: Path, now: datetime, window_days: int) -> dict:
    """Attribute every non-blank line of the log copy; see the module docstring."""
    excluded: Counter = Counter({k: 0 for k in EXCLUDED_ORDER})
    start = now - timedelta(days=window_days)
    candidates: "defaultdict[str, list[tuple[datetime, int, str]]]" = defaultdict(list)
    rows_read = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for n, line in enumerate(fh):
            if not line.strip():
                continue
            rows_read += 1
            try:
                row = json.loads(line)
                ts = datetime.fromisoformat(row["ts"])
                argv = row["argv"]
                if not isinstance(row, dict) or not isinstance(argv, list):
                    raise ValueError("not a row")
            except (ValueError, KeyError, TypeError):
                excluded["unparseable"] += 1
                continue
            # an intent row (`phase: start`) pairs with the finished row of the same call
            if row.get("source") != "hook" or row.get("phase") is not None:
                excluded["not_hook"] += 1
                continue
            if not (start <= ts <= now):
                excluded["outside_window"] += 1
                continue
            cwd = row.get("cwd")
            if not isinstance(cwd, str) or not cwd:
                excluded["no_cwd"] += 1
                continue
            candidates[cwd].append((ts, n, harness.argv_key([str(a) for a in argv])))
    prompts: "list[Counter]" = []
    no_prompt = {"cwds": 0, "rows": 0, "tool_pre": 0}
    for cwd, rows in candidates.items():
        rows.sort(key=lambda r: (r[0], r[1]))
        marks = [i for i, (_, _, k) in enumerate(rows) if k == MARKER]
        if not marks:
            no_prompt["cwds"] += 1
            no_prompt["rows"] += len(rows)
            no_prompt["tool_pre"] += sum(1 for _, _, k in rows if k == TOOL_PRE)
            excluded["no_prompt_cwd"] += len(rows)
            continue
        mark_ts = [rows[i][0] for i in marks]
        counts = [Counter() for _ in marks]
        for i, (ts, _, key) in enumerate(rows):
            at_or_before = bisect.bisect_right(mark_ts, ts) - 1       # last marker at or before
            if _is_prompt_event_key(key):
                nxt = at_or_before + 1
                prev_d = (ts - mark_ts[at_or_before]).total_seconds() if at_or_before >= 0 else None
                next_d = (mark_ts[nxt] - ts).total_seconds() if nxt < len(marks) else None
                prev_ok = prev_d is not None and prev_d <= SIBLING_WINDOW_S
                next_ok = next_d is not None and next_d <= SIBLING_WINDOW_S
                if next_ok and not (prev_ok and prev_d <= next_d):
                    at_or_before = nxt          # the nearer marker, a tie going to the earlier
            if at_or_before < 0:
                excluded["before_first_prompt"] += 1
                continue
            counts[at_or_before][key] += 1
        prompts.extend(counts)
    rows_counted = sum(sum(c.values()) for c in prompts)
    assert rows_read == rows_counted + sum(excluded.values()), "a log line is unaccounted for"
    return {"prompts": prompts, "excluded": dict(excluded), "no_prompt_cwds": no_prompt,
            "rows_read": rows_read, "rows_counted": rows_counted}


def per_prompt_stats(prompts: "list[Counter]") -> dict:
    keys = sorted({k for c in prompts for k in c})
    commands = {}
    for k in keys:
        v = [c.get(k, 0) for c in prompts]
        commands[k] = {"p50": _p50(v), "p95": harness.percentile(v, 0.95)}
    tools = [c.get(TOOL_PRE, 0) for c in prompts]
    return {"commands": commands, "tool_calls": {"p50": _p50(tools), "p95": harness.percentile(tools, 0.95)}}


def join_timings(prompts: "list[Counter]", entries: "list[dict]") -> dict:
    """R3, d4: per prompt, each entry's median times its runs (its key's rows; a command with no
    row of its own runs once per prompt on UserPromptSubmit/Stop and once per tool call on a tool
    event; any other event adds nothing per prompt). An event's wait is its longest entry; the sum
    is the plain total of all entries."""
    timed = {k for e in entries for k in ([e.get("key")] + list(e.get("keys") or [])) if k}
    waits, sums = [], []
    for c in prompts:
        tools = c.get(TOOL_PRE, 0)
        per_event: "dict[str, float]" = defaultdict(float)
        total = 0.0
        for e in entries:
            ev = e["event"]
            if ev not in PER_PROMPT_EVENTS + PER_TOOL_EVENTS:
                continue
            if e.get("key"):
                runs = c.get(e["key"], 0)
            else:
                runs = 1 if ev in PER_PROMPT_EVENTS else tools
            cost = e["median_ms"] * runs
            per_event[ev] = max(per_event[ev], cost)
            total += cost
        waits.append(sum(per_event.values()))
        sums.append(total)
    untimed = sorted({k for c in prompts for k in c} - timed)
    return {"wait_ms": {"p50": _p50(waits), "p95": harness.percentile(waits, 0.95)},
            "sum_ms": {"p50": _p50(sums), "p95": harness.percentile(sums, 0.95)},
            "untimed_keys": untimed}


def _cell(x) -> str:
    return str(x).replace("|", "\\|")        # a matcher holds `|`; unescaped it splits the table cell


def _f(x) -> str:
    return "-" if x is None else f"{x:g}" if isinstance(x, (int, float)) else str(x)


def write_report(path: Path, res: dict, hj: dict, *, window_days: int, now: str) -> None:
    ex = res["excluded"]
    npc = res["no_prompt_cwds"]
    lines = [
        "---", 'gmd: "0.1"', "id: hook-cost-baseline",
        'title: "Hook-cost baseline: what each generated hook command costs, timed around its process, and how often it runs per prompt"',
        "tags: [measurement, hooks, plan-24, baseline]", "metadata:", "  node_type: measurement",
        f"  updated: {now[:10]}", "---", "",
        "# Hook-cost baseline {#root}", "",
        "rel: implements -> [[task-24.0-hook-cost-baseline]]", "",
        "A baseline, not a gate (D0, d5): the cost the mod removes is the process itself, timed here "
        "by `eval/hook_cost/harness.py` around each generated command, and joined with how often the "
        "command ran per prompt in a copy of `cli.log`. Never a raw row, an argv value or a cwd. "
        "{#why}", "",
        "## BEFORE {#before}", "",
        f"- sha: {hj['sha']}",
        f"- Claude Code: {hj['claude_version']}",
        f"- machine: {hj['machine']}",
        "- load: " + ", ".join(f"{x:.2f}" for x in hj["load_avg"]),
        f"- window: {window_days} days to {now} (the counts' window; one copy of `cli.log`)",
        f"- runs: {hj['runs']} per command after {hj['warmups']} warm-ups discarded; floor = "
        f"`bash -c 'exit 0'` timed the same way, median {_f(hj['floor']['median_ms'])} ms, p95 "
        f"{_f(hj['floor']['p95_ms'])} ms" + ("; commands ran against a daemon of a throwaway store"
                                            if hj.get("daemon") else
                                            "; no daemon of the throwaway store was running"),
        f"- prompts counted: {len(res['prompts'])}; rows read {res['rows_read']}, counted "
        f"{res['rows_counted']}", "",
        "### Per command {#per-command}", "",
        "Timed around the process, one fixture envelope per event and matcher. `key` is the "
        "`cli.log` key its rows land under (none: the entry leaves no row of its own, or only on a "
        "hit). Added = median minus the floor (below zero: under the floor's own noise).", "",
        "| # | event | matcher | key | median ms | p95 ms | floor ms | added ms | failed runs | runs per prompt p50 / p95 |",
        "|---|---|---|---|---|---|---|---|---|---|"]
    cmds = res["stats"]["commands"]
    for i, e in enumerate(hj["entries"], 1):
        c = cmds.get(e.get("key") or "")
        per = f"{_f(c['p50'])} / {_f(c['p95'])}" if c else "-"
        lines.append(f"| {i} | {e['event']} | {_cell(e.get('matcher') or '-')} | {e.get('key') or '-'} | "
                     f"{_f(e['median_ms'])} | {_f(e['p95_ms'])} | {_f(e['floor_ms'])} | "
                     f"{_f(e['added_ms'])} | {e.get('failed_runs', 0)} | {per} |")
    lines += ["", "### Per prompt {#per-prompt}", "",
              "Each entry's median times its runs in the prompt. The wait is the sum over events of "
              "the event's longest command (hooks of one event run in parallel, d4); the sum adds "
              "every command (the upper bound). A matcher is not modelled: an entry with no row runs "
              "once per tool call.", "",
              "| stat | wait ms | sum ms | tool calls per prompt |", "|---|---|---|---|"]
    tj = res["timings"]
    tc = res["stats"]["tool_calls"]
    for q in ("p50", "p95"):
        lines.append(f"| {q} | {_f(tj['wait_ms'][q])} | {_f(tj['sum_ms'][q])} | {_f(tc[q])} |")
    lines += ["", "### Unmeasured {#unmeasured}", "",
              "Hooks that are not rendered by the generator, each with one wall-clock timing "
              "(not a distribution):", ""]
    if hj["unmeasured"]:
        lines += [f"- {u['name']}: {_f(u['wall_ms'])} ms" for u in hj["unmeasured"]]
    else:
        lines.append("- none existed at the run")
    if tj["untimed_keys"]:
        lines += ["", "Logged commands with no timing of their own (their cost is in the entry that "
                  "starts them, or they are not hook commands the generator renders): "
                  + ", ".join(f"`{k}`" for k in tj["untimed_keys"]) + "."]
    lines += ["", "### Excluded rows {#excluded}", "",
              "Every non-blank line of the log copy is counted once: counted or under one of these.", ""]
    lines += [f"- {k.replace('_', ' ')}: {ex[k]}" for k in EXCLUDED_ORDER]
    plural = "" if npc["cwds"] == 1 else "s"
    lines += ["",
              f"- Excluded, no prompt marker: {npc['cwds']} cwd{plural}, {npc['rows']} rows, "
              f"{npc['tool_pre']} tool-pre calls (an agent's clone runs hooks and has no prompt).",
              "- Limitation: two sessions at once in the same cwd merge into one stream of prompts; "
              "their rows are attributed by time alone.",
              "- Fixture: one fresh session per command (no gate or nudge state from an earlier "
              "entry); the instruction dispatcher's compiled table and prefilter are a read-only copy "
              "of the project's, and the fixture tool call matches no prefilter pattern, so a "
              "`rules fire` entry is timed on the miss path most calls take; a session's own state "
              "files (a handoff point, a nudge marker) are absent.",
              "- Limitation: counts come from `cli.log`, which a prefiltered entry that never starts "
              "`rmx` leaves no row in; those entries are timed by the harness and counted once per "
              "prompt or tool call.", ""]
    path.write_text("\n".join(lines))


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cli-log", required=True, type=Path, help="a COPY of cli.log")
    ap.add_argument("--harness-json", type=Path)
    ap.add_argument("--now", required=True, help="ISO time the window ends at")
    ap.add_argument("--window-days", required=True, type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--stage", choices=["before"])
    a = ap.parse_args(argv)
    if a.out is not None and (a.stage is None or a.harness_json is None):
        ap.error("--out needs --stage before and --harness-json")
    now = datetime.fromisoformat(a.now)
    res = read_log(a.cli_log, now, a.window_days)
    res["stats"] = per_prompt_stats(res["prompts"])
    hj = json.loads(a.harness_json.read_text()) if a.harness_json else None
    res["timings"] = join_timings(res["prompts"], hj["entries"]) if hj else None
    if a.out is not None:
        write_report(a.out, res, hj, window_days=a.window_days, now=a.now)
    if a.json:
        out = {"prompts": len(res["prompts"]), "commands": res["stats"]["commands"],
               "tool_calls": res["stats"]["tool_calls"], "excluded": res["excluded"],
               "no_prompt_cwds": res["no_prompt_cwds"], "rows_read": res["rows_read"],
               "rows_counted": res["rows_counted"]}
        if res["timings"]:
            out.update(res["timings"])
        print(json.dumps(out, indent=1))
    else:
        print(f"{len(res['prompts'])} prompts, {res['rows_counted']} of {res['rows_read']} rows counted"
              + (f" -> {a.out}" if a.out else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
