#!/usr/bin/env python3
"""Task 24.0 R4: the AFTER run's driver (bug-607). The SAME instrument as `#before`
(`harness.measure`, `report.read_log` / `join_timings`), with the two things R4 adds:

1. the render carries the recorded `mod_guard` (`.claude/rmx-hooks.json`, as `install-hooks`
   renders it since 24.6 R7), and every timed run sees the mod's marker FRESH (`RMX_MOD_LIVE` =
   now, `RMX_MOD_EVENTS` = the recorded classes), so a stood-down entry is timed the way it runs
   in a session with the mod (the mod refreshes the marker every 10 s; one series can outlast the
   45 s window, so the marker is reset before each run, outside the timed span);
2. the mod's own cost per call: the median `wall_ms` per verb of the `source: mod` rows (24.2 R9)
   in the SAME copy of `cli.log`, joined to the same per-prompt counts by `KEY_VERB`.

    after.py time --project DIR --out FILE [--runs N --warmups N]          (starts a throwaway daemon)
    after.py report --cli-log COPY --harness-json FILE --before-json FILE --now ISO --window-days N
                    --mod-since ISO --out FILE

`report` prints JSON (counts only: no raw row, argv or cwd, R5). Stdlib plus this clone's src.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load(name: str, fname: str):
    spec = importlib.util.spec_from_file_location(name, _HERE / fname)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return sys.modules[spec.name]


harness = _load("hook_cost_harness", "harness.py")
report = _load("hook_cost_report", "report.py")

# The hook command a moved class ran (its `cli.log` key) -> the verb the mod calls for it
# (mod/src/context.ts, observe.ts, stop.ts, rules.ts). A mod row names only the verb, so a verb
# that serves several keys (`rmx_focus_observe`: input, tool-pre, tool, say) has one median.
KEY_VERB = {
    "focus hook --event input": "rmx_focus_observe",
    "scan-prompt --composite-every": "rmx_scan_prompt",
    "curator status": "rmx_curator",
    "memory recall --stdin-json": "rmx_memory_recall",
    "focus hook --event tool-pre": "rmx_focus_observe",
    "focus hook --event tool": "rmx_focus_observe",
    "sync --flush-queue": "rmx_sync",
    "focus hook --event say": "rmx_focus_observe",
    "focus summarize --promote": "rmx_focus",
}
KEY_EVENT = {
    "focus hook --event input": "UserPromptSubmit", "scan-prompt --composite-every": "UserPromptSubmit",
    "curator status": "UserPromptSubmit", "memory recall --stdin-json": "UserPromptSubmit",
    "focus hook --event tool-pre": "PreToolUse", "focus hook --event tool": "PostToolUse",
    "sync --flush-queue": "Stop", "focus hook --event say": "Stop",
    "focus summarize --promote": "Stop",
}


# ----------------------------------------------------------------------------------------- time


def time_after(project: Path, runs: int, warmups: int) -> dict:
    from refmatrix import hooks
    classes = hooks.recorded_mod_guard(project) or []
    if not classes:
        raise SystemExit(f"{project}: no recorded mod_guard; an AFTER run times the stood-down render")
    events = ",".join(classes)
    orig = harness._run_once

    def fresh_marker(argv, stdin, cwd, env):
        if env is not None:                       # outside the timed span (orig starts the clock)
            env["RMX_MOD_LIVE"] = str(int(time.time()))
            env["RMX_MOD_EVENTS"] = events
        return orig(argv, stdin, cwd, env)

    orig_render_block = harness.render_block

    def render_guarded(project_root, flags, store_root):
        # `_claude_hook_block(..., mod_guard=...)` ends in this same `_add_mod_guard` call
        # (hooks.py), which is how `install-hooks` renders the recorded classes
        block = orig_render_block(project_root, flags, store_root)
        hooks._add_mod_guard(block, hooks.parse_mod_guard(flags.get("mod_guard")) or [])
        return block

    harness._run_once = fresh_marker
    harness.render_block = render_guarded
    try:
        res = harness.measure(project, runs=runs, warmups=warmups, daemon=True)
    finally:
        harness._run_once = orig
        harness.render_block = orig_render_block
    res["mod_guard"] = classes
    res["marker"] = "RMX_MOD_LIVE fresh before every run; RMX_MOD_EVENTS=" + events
    return res


# --------------------------------------------------------------------------------------- report


def count_key(command: str) -> "tuple[str | None, list[str]]":
    """(key, keys) of the command WITHOUT its stand-down prefix: the key its rows had before the
    guard, so a stood-down entry is joined to the same per-prompt counts as `#before`'s row."""
    from refmatrix import hooks
    for cls in hooks.MOD_CLASSES:
        pre = hooks.MOD_GUARD(cls)
        if command.startswith(pre):
            return harness.command_keys(command[len(pre):])
    return harness.command_keys(command)


def before_table(doc: Path) -> "list[dict]":
    """`#before`'s per-command rows (the committed numbers; the BEFORE harness JSON is not kept)."""
    rows, on = [], False
    for line in doc.read_text().splitlines():
        if line.startswith("### Per command {#per-command}"):
            on = True
            continue
        if on and line.startswith("### "):
            break
        if on and line.startswith("| ") and not line.startswith("| #"):
            cells = [c.strip() for c in line.strip().strip("|").replace("\\|", "\x00").split("|")]
            cells = [c.replace("\x00", "|") for c in cells]
            rows.append({"n": int(cells[0]), "event": cells[1], "matcher": cells[2],
                         "key": None if cells[3] == "-" else cells[3], "median_ms": float(cells[4]),
                         "p95_ms": float(cells[5]), "per_prompt": cells[9]})
    if not rows:
        raise SystemExit(f"{doc}: no #before per-command rows found")
    return rows


def before_per_prompt(doc: Path) -> dict:
    """`#before`'s per-prompt rows: {stat: (wait, sum)}."""
    out, on = {}, False
    for line in doc.read_text().splitlines():
        if line.startswith("### Per prompt {#per-prompt}"):
            on = True
            continue
        if on and line.startswith("### "):
            break
        if on and (line.startswith("| p50 ") or line.startswith("| p95 ")):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            out[c[0]] = (float(c[1]), float(c[2]))
    return out


def mod_rows(path: Path, since: datetime) -> dict:
    """Per verb, the `wall_ms` of every `source: mod` row at or after `since` (status 200); every
    other status is counted per verb, never dropped silently. Also per verb at mod_version 0.93.0."""
    walls: "defaultdict[str, list[int]]" = defaultdict(list)
    walls93: "defaultdict[str, list[int]]" = defaultdict(list)
    not_ok: Counter = Counter()
    not_ok_status: Counter = Counter()
    prompt_recall: "dict[str, list[int]]" = {}     # mod_version -> [not 200, all]
    first = last = None
    all_rows = agent_rows = in_range = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"mod"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict) or r.get("source") != "mod":
                continue
            all_rows += 1
            ts = datetime.fromisoformat(r["ts"])
            if ts < since:
                continue
            in_range += 1
            agent_rows += 1 if r.get("agent_id") else 0
            first = first or ts
            last = ts
            verb = str(r.get("cmd", "")).split(" ", 1)[-1]
            if verb == "rmx_memory_recall" and r.get("hook_event") == "UserPromptSubmit":
                pr = prompt_recall.setdefault(str(r.get("mod_version")), [0, 0])
                pr[0] += 1 if r.get("status") != 200 else 0
                pr[1] += 1
            if r.get("status") != 200:
                not_ok[verb] += 1
                not_ok_status[f"{verb} {r.get('status')}"] += 1
                continue
            walls[verb].append(int(r["wall_ms"]))
            if r.get("mod_version") == "0.93.0":
                walls93[verb].append(int(r["wall_ms"]))
    hours = (last - first).total_seconds() / 3600 if first and last and last > first else None

    def st(xs):
        return ({"n": len(xs), "median_ms": float(statistics.median(xs)),
                 "p95_ms": harness.percentile(xs, 0.95)} if xs else {"n": 0})
    return {"verbs": {v: {**st(xs), "not_ok": not_ok.get(v, 0), "v0930": st(walls93.get(v, [])),
                          "per_hour": round(len(xs) / hours, 1) if hours else None,
                          "wall_s_per_hour": round(sum(xs) / 1000 / hours, 1) if hours else None}
                      for v, xs in sorted(walls.items())},
            "not_ok_only": {v: n for v, n in not_ok.items() if v not in walls},
            "all_rows": all_rows, "in_range": in_range, "agent_rows": agent_rows,
            "not_ok_status": dict(sorted(not_ok_status.items())), "prompt_recall": prompt_recall,
            "first": first.isoformat() if first else None, "last": last.isoformat() if last else None,
            "hours": round(hours, 2) if hours else None}


def shell_latency(path: Path, now: datetime, window_days: int, keys: "set[str]") -> dict:
    """Per key, the `latency_ms` of the `source: hook` finished rows in `#before`'s window: the
    shell command's work on the LIVE store after its imports (what a mod row's `wall_ms` is the
    in-daemon twin of). The harness times the process around a THROWAWAY store, so its medians
    are not the live work; this column is."""
    start = now - timedelta(days=window_days)
    lat: "defaultdict[str, list[int]]" = defaultdict(list)
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"hook"' not in line:
                continue
            try:
                r = json.loads(line)
                ts = datetime.fromisoformat(r["ts"])
                argv = r["argv"]
            except (ValueError, KeyError, TypeError):
                continue
            if r.get("source") != "hook" or r.get("phase") is not None or not (start <= ts <= now):
                continue
            k = harness.argv_key([str(a) for a in argv])
            if k in keys and isinstance(r.get("latency_ms"), (int, float)):
                lat[k].append(r["latency_ms"])
    return {k: {"n": len(v), "median_ms": float(statistics.median(v)),
                "p95_ms": harness.percentile(v, 0.95)} for k, v in sorted(lat.items())}


def build(cli_log: Path, after_json: Path, before_doc: Path, now: datetime, window_days: int,
          mod_since: datetime) -> dict:
    hj = json.loads(after_json.read_text())
    res = report.read_log(cli_log, now, window_days)
    prompts = res["prompts"]
    stats = report.per_prompt_stats(prompts)
    shell = []
    for e in hj["entries"]:
        k, ks = count_key(e["command"])
        from refmatrix import hooks
        shell.append({**e, "key": k, "keys": ks, "stood_down": hooks.mod_class(e["event"], e["command"])
                      if any(e["command"].startswith(hooks.MOD_GUARD(c)) for c in hooks.MOD_CLASSES)
                      else ("agent-check" if e["command"].startswith(hooks.AGENT_CHECK_STANDDOWN())
                            else None)})
    before = before_table(before_doc)
    mods = mod_rows(cli_log, mod_since)
    mv = mods["verbs"]
    mod_entries = []
    for key, verb in KEY_VERB.items():
        if verb in mv and "median_ms" in mv[verb]:
            mod_entries.append({"event": KEY_EVENT[key], "key": key, "verb": verb,
                                "median_ms": mv[verb]["median_ms"]})
    # rules: the mod asks the verb only on a prefilter hit, as the shell entry started `rmx` only on
    # one; a hit left a `rules fire --event <E>` row, so those rows are its counts
    for ev in ("PreToolUse", "PostToolUse"):
        mod_entries.append({"event": ev, "key": f"rules fire --event {ev}", "verb": "rmx_rules_fire",
                            "median_ms": mv["rmx_rules_fire"]["median_ms"]})
    # the edit enqueue: keyless in the shell (once per tool call in the join), `rmx_sync` in the mod
    mod_entries.append({"event": "PostToolUse", "key": None, "verb": "rmx_sync",
                        "median_ms": mv["rmx_sync"]["median_ms"]})
    before_entries = [{"event": b["event"], "key": b["key"], "median_ms": b["median_ms"]} for b in before]
    live = shell_latency(cli_log, now, window_days, {me["key"] for me in mod_entries if me["key"]})
    return {
        "harness": {k: hj[k] for k in ("sha", "claude_version", "machine", "load_avg", "runs", "warmups",
                                       "daemon", "floor", "unmeasured", "mod_guard", "marker")},
        "prompts": len(prompts), "rows_read": res["rows_read"], "rows_counted": res["rows_counted"],
        "excluded": res["excluded"], "no_prompt_cwds": res["no_prompt_cwds"],
        "counts": stats["commands"], "tool_calls": stats["tool_calls"],
        "shell": [{k: e[k] for k in ("event", "matcher", "key", "keys", "stood_down", "median_ms",
                                     "p95_ms", "floor_ms", "added_ms", "failed_runs")} for e in shell],
        "before_per_prompt": before_per_prompt(before_doc),
        "before": before, "mod": mods, "mod_entries": mod_entries, "shell_latency": live,
        "per_prompt": {"before_recomputed": report.join_timings(prompts, before_entries),
                       "after_shell": report.join_timings(prompts, shell),
                       "mod": report.join_timings(prompts, mod_entries),
                       "after_total": report.join_timings(prompts, shell + mod_entries),
                       # the live work alone, both sides on the live store, keyed entries only
                       "before_live_work": report.join_timings(prompts, [
                           {"event": me["event"], "key": me["key"],
                            "median_ms": live[me["key"]]["median_ms"]}
                           for me in mod_entries if me["key"] and me["key"] in live]),
                       "mod_keyed": report.join_timings(prompts, [
                           me for me in mod_entries if me["key"] and me["key"] in live])},
    }


# -------------------------------------------------------------------------------------- section


def pair_rows(shell: "list[dict]", before: "list[dict]") -> "list[dict | None]":
    """The `#before` row of each AFTER entry: same event and same (unguarded) key, in render
    order. An entry the BEFORE render did not hold pairs with None."""
    used: set = set()
    out = []
    for e in shell:
        hit = None
        for b in before:
            if b["n"] not in used and b["event"] == e["event"] and b["key"] == e["key"]:
                hit = b
                break
        if hit:
            used.add(hit["n"])
        out.append(hit)
    return out


def _f(x) -> str:
    return report._f(x)


def section(d: dict, *, now: str, window_days: int, mod_since: str, copy_at: str, load_end: str) -> str:
    h = d["harness"]
    pairs = pair_rows(d["shell"], d["before"])
    cmds = d["counts"]
    L = ["## AFTER {#after}", "",
         "R4's AFTER run on the deployed 0.93.0 (bug-607): the same harness, the render `install-hooks` "
         "writes today (the recorded `mod_guard`), with the mod's marker fresh before every run, so a "
         "stood-down entry is timed the way it runs in a session with the mod. Beside it, the mod's own "
         "cost per call from the `source: mod` rows (24.2 R9) of the same `cli.log` copy. Both are "
         "joined to `#before`'s counts (the same 7-day window, re-read from the new copy), so the "
         "per-prompt change is the cost per call alone. Driver: `eval/hook_cost/after.py`. {#after-lead}", "",
         "rel: depends-on -> [[#before]]", "",
         f"- sha: {h['sha']}",
         f"- Claude Code: {h['claude_version']}",
         f"- machine: {h['machine']}",
         "- load: " + ", ".join(f"{x:.2f}" for x in h["load_avg"]) + f" (at the end of the timing; "
         f"{load_end})",
         f"- window: {window_days} days to {now} (`#before`'s counts window), re-read from a copy of "
         f"`cli.log` taken {copy_at}; the mod's rows from {mod_since} (0.92.0's deploy) to the copy",
         f"- runs: {h['runs']} per command after {h['warmups']} warm-ups discarded; floor = "
         f"`bash -c 'exit 0'`, median {_f(h['floor']['median_ms'])} ms, p95 {_f(h['floor']['p95_ms'])} ms; "
         "commands ran against a daemon of a throwaway store",
         f"- mod_guard: {', '.join(h['mod_guard'])}; marker: `RMX_MOD_LIVE` set to the current epoch "
         f"second before every run (outside the timed span), `RMX_MOD_EVENTS` = the recorded classes",
         f"- prompts counted: {d['prompts']}; rows read {d['rows_read']}, counted {d['rows_counted']}", "",
         "### Per command, before and after {#after-per-command}", "",
         "`key` is the entry's key with its stand-down prefix removed: the rows it left before the "
         "guard, so it joins the same counts. `stood down`: the class whose guard now fronts it "
         "(`agent-check`: 0930-B1's stand-down). `before` is `#before`'s median for the same event and "
         "key (`new`: not in that render). Change = after minus before.", "",
         "| # | event | matcher | key | stood down | before ms | after median ms | after p95 ms | added ms | change ms | failed runs | runs per prompt p50 / p95 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, (e, b) in enumerate(zip(d["shell"], pairs), 1):
        c = cmds.get(e.get("key") or "")
        per = f"{_f(c['p50'])} / {_f(c['p95'])}" if c else "-"
        L.append(f"| {i} | {e['event']} | {report._cell(e.get('matcher') or '-')} | {e.get('key') or '-'} | "
                 f"{e.get('stood_down') or '-'} | {_f(b['median_ms']) if b else 'new'} | "
                 f"{_f(e['median_ms'])} | {_f(e['p95_ms'])} | {_f(e['added_ms'])} | "
                 f"{_f(round(e['median_ms'] - b['median_ms'], 2)) if b else '-'} | "
                 f"{e.get('failed_runs', 0)} | {per} |")
    gone = [b for b in d["before"] if b not in pairs]
    if gone:
        L += ["", "`#before` rows with no AFTER entry: " + ", ".join(
            f"{b['n']} ({b['event']}, {b['key'] or '-'})" for b in gone) + "."]
    m = d["mod"]
    serves: "defaultdict[str, list[str]]" = defaultdict(list)
    for me in d["mod_entries"]:
        serves[me["verb"]].append(me["key"] or "")
    L += ["", "### The mod's cost per call {#after-mod}", "",
          f"`wall_ms` of the `source: mod` rows with status 200, {m['first']} to {m['last']} "
          f"({_f(m['hours'])} h): the daemon's time from the request to the answer, which is what a "
          "call costs the store; the engine's side of the socket is not in a row. A row names its "
          "verb only, so one verb's median covers every key it serves. 0.93.0's own rows are shown "
          "beside (the mod's version header).", "",
          "| verb | serves | rows | median ms | p95 ms | 0.93.0 rows / median ms | not 200 | calls per hour |",
          "|---|---|---|---|---|---|---|---|"]
    for v, x in m["verbs"].items():
        sv = ", ".join(f"`{k}`" if k else "the edit enqueue" for k in dict.fromkeys(serves.get(v, [])))
        sv = sv or "none (not a hook's work)"
        v93 = x["v0930"]
        L.append(f"| {v} | {sv} | {x['n']} | {_f(x.get('median_ms'))} | {_f(x.get('p95_ms'))} | "
                 f"{v93['n']} / {_f(v93.get('median_ms'))} | {x['not_ok']} | {_f(x['per_hour'])} |")
    live = d.get("shell_latency") or {}
    L += ["", "The same keys' work on the live store before the mod: the `latency_ms` of their shell "
          "rows in the counts window (taken after the imports, so it is the work, not the process). "
          "The mod's `wall_ms` is that work's in-daemon twin; the harness rows above time the "
          "process around a throwaway store, whose recall and summarize have little to do.", "",
          "| key | verb | shell rows | shell latency median ms | p95 ms | mod median ms |",
          "|---|---|---|---|---|---|"]
    for me in d["mod_entries"]:
        if not me["key"]:
            continue
        x = live.get(me["key"], {"n": 0})
        L.append(f"| {me['key']} | {me['verb']} | {x['n']} | {_f(x.get('median_ms'))} | "
                 f"{_f(x.get('p95_ms'))} | {_f(me['median_ms'])} |")
    if m["not_ok_status"]:
        L += ["", "Not 200, by verb and status: " + ", ".join(f"{k} x{n}" for k, n in m["not_ok_status"].items())
              + ". The prompt's recall (`rmx_memory_recall` on UserPromptSubmit), not 200 of all, by the "
              "mod's version: " + ", ".join(f"{ver} {a} of {b}" for ver, (a, b) in sorted(m["prompt_recall"].items()))
              + "."]
    if m["not_ok_only"]:
        L += ["", "Verbs with no status-200 row: " + ", ".join(f"{v} ({n})" for v, n in m["not_ok_only"].items()) + "."]
    pp = d["per_prompt"]
    L += ["", "### Per prompt, before and after {#after-per-prompt}", "",
          "`#before`'s rule (d4): per prompt each entry's median times its runs, an event's wait is its "
          "longest entry, the sum adds them all. `before` is recomputed from `#before`'s medians on the "
          "re-read counts (it equals `#before`'s table when the counts are the same). `shell` is the "
          "AFTER entries; `mod` joins each moved key's verb median to that key's counts (a rules hit "
          "is a `rules fire` row; the edit enqueue runs once per tool call, as its shell entry is "
          "counted); `total` joins both.", "",
          "| stat | before wait ms | after shell wait ms | mod wait ms | after total wait ms | before sum ms | after total sum ms |",
          "|---|---|---|---|---|---|---|"]
    for q in ("p50", "p95"):
        L.append(f"| {q} | {_f(pp['before_recomputed']['wait_ms'][q])} | {_f(pp['after_shell']['wait_ms'][q])} | "
                 f"{_f(pp['mod']['wait_ms'][q])} | {_f(pp['after_total']['wait_ms'][q])} | "
                 f"{_f(pp['before_recomputed']['sum_ms'][q])} | {_f(pp['after_total']['sum_ms'][q])} |")
    L += ["", "The process against the live work, per prompt, by the same rule. `process` is the harness "
          "(throwaway store) before and after; `live work` is the moved keys' shell `latency_ms` before "
          "and the same keys' mod `wall_ms` after (the edit enqueue has no shell row and is left out of "
          "both).", "",
          "| stat | process before wait ms | process after wait ms | live work before wait ms | live work after (mod) wait ms | live work before sum ms | live work after (mod) sum ms |",
          "|---|---|---|---|---|---|---|"]
    for q in ("p50", "p95"):
        L.append(f"| {q} | {_f(pp['before_recomputed']['wait_ms'][q])} | {_f(pp['after_shell']['wait_ms'][q])} | "
                 f"{_f(pp['before_live_work']['wait_ms'][q])} | {_f(pp['mod_keyed']['wait_ms'][q])} | "
                 f"{_f(pp['before_live_work']['sum_ms'][q])} | {_f(pp['mod_keyed']['sum_ms'][q])} |")
    bpp = d["before_per_prompt"]
    # compared as the report prints them (`report._f`, six significant digits)
    same = all(float(_f(pp["before_recomputed"]["wait_ms"][q])) == bpp[q][0] and
               float(_f(pp["before_recomputed"]["sum_ms"][q])) == bpp[q][1] for q in ("p50", "p95"))
    ex = d["excluded"]
    v = m["verbs"]
    fo = v.get("rmx_focus", {})
    L += ["", "### Method notes and limits {#after-limits}", "",
          f"- Counts: {d['prompts']} prompts, rows counted {d['rows_counted']} (`#before`: 65641 from its "
          f"copy). `#before`'s per-prompt figures recomputed from its medians on these counts: "
          + ("equal to its table." if same else "NOT equal to its table (see `before` above)."),
          "- Runs per prompt that differ from `#before`'s column (the extra rows' keys): "
          + (", ".join(f"`{b['key']}` {b['per_prompt']} -> {_f(cmds[b['key']]['p50'])} / {_f(cmds[b['key']]['p95'])}"
                       for b in d["before"] if b["key"] and b["key"] in cmds
                       and b["per_prompt"] != f"{_f(cmds[b['key']]['p50'])} / {_f(cmds[b['key']]['p95'])}")
             or "none") + ".",
          "- Excluded rows: " + ", ".join(f"{k.replace('_', ' ')} {ex[k]}" for k in report.EXCLUDED_ORDER)
          + f". The unparseable rows are the mod's ({m['all_rows']} `source: mod` rows in the copy carry "
          "no argv); they are read by the mod's table instead.",
          f"- The stood-down shell entries leave no row (they exit before `rmx` starts); they are joined "
          "by the key their rows had before the guard. Every per-prompt figure uses `#before`'s window, "
          "so no stood-down count is read from after the mod.",
          "- `rmx_scan_prompt` is the paused path: the global `scan-prompt` switch has been off since "
          "2026-12-02T10:20Z (L423 (1), `~/.refmatrix/switches/flips.jsonl`), after `#before`'s window "
          "and before the mod, so its rows are not a scan's cost, and `scan-prompt --composite-every`'s "
          "live-work row is the scan when it was on.",
          f"- `rmx_focus` serves the turn-end `summarize --promote` and the health tick's `subject` and "
          f"`context`; a row names no action, so its median ({_f(fo.get('median_ms'))} ms, n {fo.get('n', 0)}; "
          f"0.93.0: {_f(fo.get('v0930', {}).get('median_ms'))} ms, n {fo.get('v0930', {}).get('n', 0)}) "
          "is the mix. The shell's own summarize had the same ~7 s tail at p95 (the live-work table); the "
          "rendered command's `--timeout` is 8 s.",
          "- What the AFTER shell wait still holds: the entries no class moves, on the events that run "
          "per prompt or per tool call: " + ", ".join(
              f"#{i} {e['event']} `{(e.get('keys') or ['-'])[0]}` {_f(e['median_ms'])} ms "
              + ("per tool call" if e["event"] in report.PER_TOOL_EVENTS and not e.get("key") else
                 "per prompt" if not e.get("key") else "per row")
              for i, e in enumerate(d["shell"], 1)
              if not e.get("stood_down") and e["median_ms"] > 10
              and e["event"] in report.PER_PROMPT_EVENTS + report.PER_TOOL_EVENTS) + ". The fixture "
          "has no nudge marker or handoff point, so a `handoff` entry may take a longer path here "
          "than in a session (`#before`'s fixture note).",
          "- Calls joined to no key: `rmx_store_identity` (the health tick), `rmx_job` (a poll on a "
          "submitted job, a wait of up to 20 s each), `rmx_context` (an agent's tool). Their rate and "
          "daemon time per hour are in the mod's table (`calls per hour`; "
          + ", ".join(f"{n} {_f(v[n]['wall_s_per_hour'])} s of daemon wall per hour"
                      for n in ("rmx_store_identity", "rmx_job") if n in v) + ").",
          f"- {m['agent_rows']} of the {m['in_range']} mod rows in range are a subagent's calls (they carry "
          "an agent id). `#before`'s counts excluded a subagent's hook rows (its clone has no prompt "
          "marker), so neither side's per-prompt figure holds them.",
          "- `wall_ms` is the daemon's side of a call; the mod's side (the socket round trip and the "
          "JSON) is in no row and is not here.",
          "- The harness runs against a throwaway store, as `#before` did: its process figures are "
          "comparable before and after; its recall and summarize work is not the live store's (the "
          "live-work table is).",
          ""]
    return "\n".join(L)


def write_section(doc: Path, text: str, today: str) -> None:
    """Replace (or add) the `## AFTER {#after}` section at the end of the report, and set the
    frontmatter's `updated:` to `today`."""
    import re
    body = doc.read_text()
    if "## AFTER {#after}" in body:
        body = body[:body.index("## AFTER {#after}")]
    body = re.sub(r"(?m)^  updated: .*$", f"  updated: {today}", body, count=1)
    doc.write_text(body.rstrip("\n") + "\n\n" + text)


# ---------------------------------------------------------------------------------------- main


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("time", help="the harness on the stood-down render, with a throwaway daemon")
    t.add_argument("--project", required=True, type=Path)
    t.add_argument("--runs", type=int, default=harness.DEFAULT_RUNS)
    t.add_argument("--warmups", type=int, default=harness.DEFAULT_WARMUPS)
    t.add_argument("--out", required=True, type=Path)
    r = sub.add_parser("report", help="join the AFTER timings and the mod rows to the same counts")
    r.add_argument("--cli-log", required=True, type=Path, help="a COPY of cli.log")
    r.add_argument("--harness-json", required=True, type=Path)
    r.add_argument("--before-doc", required=True, type=Path)
    r.add_argument("--now", required=True, help="the END of #before's counts window (ISO)")
    r.add_argument("--window-days", required=True, type=int)
    r.add_argument("--mod-since", required=True, help="first instant of the mod's rows (ISO)")
    r.add_argument("--out", required=True, type=Path)
    w = sub.add_parser("section", help="write the ## AFTER section from a report JSON")
    w.add_argument("--report-json", required=True, type=Path)
    w.add_argument("--doc", required=True, type=Path)
    w.add_argument("--now", required=True)
    w.add_argument("--window-days", required=True, type=int)
    w.add_argument("--mod-since", required=True)
    w.add_argument("--copy-at", required=True)
    w.add_argument("--load-end", required=True)
    w.add_argument("--today", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "section":
        d = json.loads(a.report_json.read_text())
        write_section(a.doc, section(d, now=a.now, window_days=a.window_days, mod_since=a.mod_since,
                                     copy_at=a.copy_at, load_end=a.load_end), a.today)
        print(f"wrote ## AFTER to {a.doc}")
        return 0
    if a.cmd == "report":
        out = build(a.cli_log, a.harness_json, a.before_doc, datetime.fromisoformat(a.now),
                    a.window_days, datetime.fromisoformat(a.mod_since))
        a.out.write_text(json.dumps(out, indent=1, default=str) + "\n")
        print(f"{out['prompts']} prompts, {out['rows_counted']} of {out['rows_read']} rows -> {a.out}")
        return 0
    if a.cmd == "time":
        res = time_after(a.project.resolve(), a.runs, a.warmups)
        a.out.write_text(json.dumps(res, indent=1) + "\n")
        print(f"timed {len(res['entries'])} commands (mod_guard {','.join(res['mod_guard'])}) -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
