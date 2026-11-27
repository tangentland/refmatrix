---
gmd: "0.1"
id: impl-task-U1-use-observations
title: "U1 GREEN: the hold-out arm, cue/path/mode fields and the read-only `rmx telemetry --use` report"
tags: [implementation-summary, u1, used-signal, telemetry, recall-events, held-out]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
  author: green-u1
---

# U1 GREEN: use observations, recorded only {#root}

rel: implements -> [[task-U1-use-observations]]
rel: derives-from -> [[task-U1-red-notes]]
rel: amends -> [[task-21.1-context-usage-telemetry#req-schema]]

Branch `task-U1-use-observations` in `/Volumes/littlebig/refmatrix-green-u1`. The final `src/` sha
is `16a9c370`; this summary is committed on top of it. GREEN wrote no test and edited none. {#where}

GREEN `src/` commits, in order:

| sha | what |
|---|---|
| `0443ad0c` | the build |
| `95421328` | grep-floor paths; the scan cue from the scan's own ids; the fast ring window |
| `0ce695c4` | an unusable rate setting is counted on the row |
| `ddbe8d3c` | paths stored project-relative |
| `fc0cd5d2` | L280 (2): the recall leg returns the cue ids |
| `58adfa13` | AC-13: the lookup overlaps the embedding |
| `16a9c370` | L283: one `observed()` rule |

{#where-shas}

RED's commits are merged in: `0b2bbeba` (T2/T5/T14), `8b2db931` and `b5afe046` (L280 (1)),
`66105d2c` (T3 (a)) and `1e7552ef` (L283: the M8 and M13 killing cases). The first five GREEN
commits were made in RED's clone, against the brief; L282 moved the work here at 713b2a78.
`workflow/bug_registry.md` row bug-326 (fixed by D2c here) is left to the lead. {#where-history}

## What was built {#changes}

- **`src/refmatrix/use_observations.py` (new).** It holds the whole of U1's logic:
  - **The policy.** `read_rate`, `policy`, and `held_out(root, session, key, rate)`, a sha256 of
    the store salt, session and key, taken under the rate. The salt is the store root's
    `norm_path`: derived, never written.
  - **`observed(channel, invocation)`**: THE rule for which calls are observed, a hook-invoked
    `scan_prompt` / `prompt_recall` call. `plan` and the prompt recall's cue request both use it
    (L283).
  - **The D4 rule** (`eligible`): a doc, code, subject, or a typed memory that is not `feedback`
    or `guardrail`. An untyped memory is NOT eligible, because it could be a rule.
  - **The call `Plan` (D7).** Nothing is held out when telemetry is off, the event file cannot
    be appended to, the call has no session, or the rate file is unusable. One stderr line says
    which, it is counted on the query.log row (`holdout_skipped`), and the policy records `@0`.
  - **`withhold`.** It cuts the chosen items' owned bytes out of the payload, moves the offsets
    of the rest and adds nothing. An item whose cut would clip an item that stays is not
    withheld.
  - **`held_rows`**: one row per key, carrying the call's retrieved rank.
  - **The cue**: `gate_terms`, `cue_from_resolved` (scan), `cue_ids` and `CueLookup` (recall),
    `annotate`.
  - **The mode**: `bucket`, `_ring_window`, `mode_counts`.
  - **The report**: `report`, `report_lines`.

  {#c-module}
- **`telemetry.py`.**
  - The `held_out` stage and the fields `cue`, `cue_n`, `path`, `mode`, `mode_n`; `v` stays 1.
  - `call_events(held=, obs=)` writes `delivered` / `held-out` and `holdout-v1@<rate>` only for
    an observed call. Every other row keeps `fixed`.
  - The writer counts unwritten rows by stage, and `emit_call` says so when a withheld item's
    row failed.
  - The agent-usage fold leaves `held_out` out, and adds one line naming it only when there are
    some (AC-8).

  {#c-telemetry}
- **`context.py`.** `render_text_spans` gives each item a `cut`: the lines it owns, relative to
  its `offset_bytes`. {#c-context}
- **`scan.py`.** `match_concepts(resolved=)` hands back the concept ids the scan already
  resolved, so scan-prompt's cue costs no lookup. Each section's items carry `cue_of`. {#c-scan}
- **`daemon.py`, `recall.py`, `verbs.py`, `store.py` (L280 (2)).**
  - The hook's prompt recall sends its gate terms (`cue_terms`) with the dense recall.
  - The leg that serves the recall (the daemon's `memory_recall` op, or the replica leg, which
    the no-daemon path also uses) resolves them with `resolve_concept_ids_many(...,
    all_partitions=True)`. It does this on its own store, on a thread that runs while the query
    is embedded (`CueLookup`; the daemon waits at most `CUE_LOOKUP_TIMEOUT_S`, 5 s).
  - The ids come back in an out-parameter (`cue`), never in the verb's result, so the MCP and
    CLI output and verb parity do not move.
  - A failure is counted on the row (`cue_error`) and said once.

  {#c-recall}
- **`cli.py`.**
  - scan-prompt: the plan is read once when the call starts; the hold-out runs inside the
    replica read (`_scan_holdout`) and the mode after the phase read; `holdout_skipped` /
    `held_out` are counted on the query.log row (T5).
  - `memory recall --stdin-json`: the plan is built in `_echo_pack`, with the session resolved
    once (`event_session`). Delivered rows keep their base pack ranks. `_observe` writes the cue
    from the recall's own ids, and `close_row` counts `cue_error`.
  - `rmx telemetry --use [--format json]`.
  - The focus hook records `Agent`, `Task`, `SendMessage` and every `mcp__*` call by tool name
    only (D2c).

  {#c-cli}
- **`hooks.py`, `.claude/settings.json`, `README.md`.** The focus capture matcher gains
  `Agent|SendMessage|mcp__refmatrix__.*` (`FOCUS_CAPTURE_MATCHER`). The settings and the README
  hooks table were regenerated to match. {#c-hooks}
- **The task-21.1 R10 table** gains the stage and the five fields (the spec's `#files`).
  {#c-spec}

## Lanes {#lanes}

| run | sha | files | result |
|---|---|---|---|
| r1 | `0443ad0c` | RED's 4 files | 155 passed, 6 failed (grep-floor rows had no path; the 2 fixture conflicts L280 (1) fixed) |
| r2 | `95421328` | RED's 4 files | 158 passed, 3 failed (2 fixture, T3) |
| r5 | `fc0cd5d2` | RED's 4 files | 161 passed |
| r7 | `16a9c370` | RED's 4 files (with L283's M8/M13 cases) | **164 passed** |
| final s0-s2 | `16a9c370` | 325 files (see below) | 4,983 passed, 1 skipped, 1 xpassed, 2 failed (see below) |
| hub rerun | `16a9c370` | `tests/test_hub.py` | 12 passed |

The 325 files of the final verify are:
- every test importing `telemetry`, `context`, `scan`, `cli`, `hooks`, `use_observations`,
  `daemon`, `verbs`, `recall` or `store`;
- the nine repo guards, `test_verb_parity` among them;
- `test_gmd_lint_requires_version`.

The final verify's two failures:
- `test_gmd_lint_requires_version`: bug-297. Its 21 E lines are identical to
  `i1b2-fold2-verify-p3`, and none names a file U1 touched.
- `test_hub.py::test_set_watchdog_via_rpc`: `ConnectionRefusedError` at `hub.py:1169`. It
  passed at `fc0cd5d2`, and on a rerun of the file at the final sha: 12 passed. The test
  connects as soon as the socket file exists, before the hub listens. That is a race under load
  (16-18), and U1 did not touch `hub.py`. No registry row was written, since ids are the lead's.

{#lanes-table}

Earlier runs, superseded by the final verify: 189 files at `95421328` (3,466 passed, plus
bug-297) and the six shards at `fc0cd5d2` (five completed: 4,052 passed, 1 skipped, 1 xpassed,
0 failed; the sixth was cancelled when the sha moved). Logs are in `workflow/review-output/`:
`u1-green-r*.log`, `u1-green-final-s*.log` and `u1-mut-<id>.log`. {#lanes-earlier}

## Mutations {#mutations}

- Each mutant is one scratch commit on `16a9c370`, built with git plumbing; the working tree
  was never mutated. The refs are `u1-mut-<id>` in this clone.
- Each was run alone, as a queue, against its named test's file.
- Every killed mutant failed in seconds, and none hung.

{#mut-how}

| id | mutation | killed by (E line) |
|---|---|---|
| M1 | select at rate 1 whatever the file says | `test_rate_zero[*]`: "a held_out row at rate 0" |
| M2 | feedback eligible | `test_holdout_eligibility[prompt_recall]`: "ineligible ('feedback_…', 'memory') was withheld" |
| M3 | concept eligible | `test_holdout_eligibility[scan_prompt]`: "ineligible (…, 'concept') was withheld" |
| M4 | no held_out row written | `test_holdout_eligibility[*]`: "has 0 held_out rows (M4)" |
| M4b | window = whole ring / no `test` bucket | `test_mode_counts_only_the_last_20_events` / `test_mode_is_textless_counts`: test 0 != 2 |
| M5 | hash keyed on the process | `test_holdout_is_sticky_and_proportional`: "one session withheld different sets" |
| M6 | backfill (recall: retrieved-not-given lines; scan: retrieved items appended) | `test_no_backfill[prompt_recall]` / `[scan_prompt]`: "items the base call did not deliver entered the payload" |
| M7 | the arm runs with telemetry off | `test_no_holdout_without_a_record[no-telemetry-*]` |
| M8 | `observed()` ignores the invocation | `test_pull_calls_keep_everything[agent-scan]` and `[agent-prompt-recall]` |
| M9 | cue not capped | `test_cue_is_bounded_and_textless[prompt_recall]` |
| M10 | prompt terms written as text (`cue_n`) | `test_cue_is_bounded_and_textless[scan_prompt]` |
| M11 | `v` 2 | `test_u1_held_out_rows_keep_the_event_schema`: 2 == 1 |
| M12 | the report puts every row in the delivered arm | `test_report_classes[held-out-informed]` (M12), `test_report_prints_per_channel_kind_and_arm` |
| M13 | an earlier delivery in the context not seen | `test_report_classes[already-held-by-delivery]` |
| M14 | unparseable not counted | `test_report_edges[unparseable]`: "unparseable=0" |
| M15 | the report writes a file | `test_report_edges[read-only]`: "the report wrote ['cli.log', 'use-report.cache']" |
| X1 / X2 | `FIXED_ARM` / `FIXED_POLICY` changed | `test_pull_calls_keep_everything[*]` (5 failed) |
| X4 | `cue_n` = terms with a concept | `test_cue_is_bounded_and_textless[scan_prompt]` |
| X5 | the arm on session_start | `test_pull_calls_keep_everything[session-start]` |
| X6 | a held-out row's offset is 0 | `test_holdout_eligibility[*]`: 0 is None |
| X7 | held rows kept for a call that printed nothing | survives: equivalent (L283 (4)). Neither producer selects anything when it printed nothing |
| X8 | `delivered_in_session` reads held_out | `test_u1_held_out_rows_keep_the_event_schema` |
| X9 | the Agent input kept in the ring | `test_capture_records_spawns_textless[*]` |
| X10 | the marker ignored | `test_report_classes[after-compaction]` |
| X11 | agent-usage folds held_out | `test_u1_agent_usage_prints_the_same_counts_with_held_out_rows` |
| L280-op | the recall payload drops `cue_terms` | `test_cue_is_bounded_and_textless[prompt_recall]`: "cue sizes [0, 0, …]" |

{#mut-table}

29 run, 28 killed. X7 survives, and is ruled equivalent. {#mut-count}

## Real run {#real}

A throwaway project (`/private/tmp/claude-501/u1x/realrun2.py`):
- HOME is a throwaway, and `$HOME/bin/rmx` is a shim to the dev venv over this clone.
- It fires the GENERATED commands through `/bin/bash -c`, with the envelope on stdin: focus
  pre/post for an Agent call, a pytest Bash call and a Read; the input hook; scan-prompt.
- One session runs at rate 0 and one at rate 1, then `rmx telemetry --use`.
- There is no daemon, so scan-prompt only. Prompt recall is covered by the lane tests, which run
  a real daemon.

{#real-how}

```
use observations · …/p/.refmatrix/recall-events.jsonl
log_bytes=51686 growth_7d_bytes=51686 rows=20 unparseable=0 malformed=0 excluded_test_rows=0
classes by channel / kind / arm (positive = caused + informed, over caused + informed + ignored):
  scan_prompt concept delivered: n=12 already-held=0 caused=0 informed=0 ignored=0 unclassified=12 positive_rate=-
  scan_prompt doc delivered: n=4 already-held=0 caused=0 informed=2 ignored=2 unclassified=0 positive_rate=0.50
  scan_prompt doc held-out: n=4 already-held=0 caused=0 informed=2 ignored=2 unclassified=0 positive_rate=0.50
  scan_prompt doc difference delivered - held-out: +0.000 (95% interval -0.693 .. +0.693)
unclassified: no evidence route=12
units: not measured (no instruction ledger at …/instructions/ledger.jsonl); their outcome is owned by task I1.i's context review
```

A held-out row (abridged):

```
"stage": "held_out", "name": "wombat_guide.md", "kind": "doc", "rank": 2,
"offset_bytes": null, "bytes": null, "arm": "held-out", "policy": "holdout-v1@1",
"cue": [31], "cue_n": 2, "path": "corpus/wombat_guide.md",
"mode": {"read": 0, "search": 0, "edit": 0, "bash": 0, "test": 1, "agent": 1, "other": 0},
"mode_n": 2
```

The rate-1 payload was 686 B against 893 B at rate 0. The Agent call's `SECRET` prompt is in no
file under `stm/`. {#real-out}

### The first-run anomaly, explained {#real-anomaly}

What was seen: in the first of the early real runs (12:32), the first scan-prompt call wrote
`fixed` rows with no cue, which is what the code before U1 writes. {#anomaly-seen}

The cause, from the shared clone's reflog:
- `/Volumes/littlebig/refmatrix-red-u1`, `git reflog --date=iso`:
  `12:32:05 checkout: moving from task-U1-use-observations to u1-l280-base` (red-u1's scratch
  branch "L280 tests on base src (0b2bbeba src)", with the U1 source absent), then
  `12:32:06 checkout: moving from u1-l280-base to task-U1-use-observations`.
- The anomalous call's query.log and cli.log rows are both stamped `12:32:06`.
- So that call imported the pre-U1 `src/` from the shared working tree, under the same `rmx`
  binary. This is the hazard L282 removed by moving GREEN to its own clone.

{#anomaly-cause}

The check the lead asked for (L283 (5)):
- 4 re-runs, each from a fresh sandbox (`realrun2.py`).
- Every generated hook's environment resolves `command -v rmx` to that run's
  `$HOME/bin/rmx` shim, which reports `refmatrix 0.86.0`.
- 0 delivered rows were `fixed`.

The binary was never the variable: the deployed `~/bin/rmx` is shadowed by the hook's
`PATH="$HOME/bin:…"`. The source tree was. {#anomaly-check}

## AC-13: cost on a copy of the live snapshot, per channel {#ac13}

- The copy is `catalog.read.duckdb`, 1.5 GB, opened read-only.
- 60 prompts, taken from the input events of a real 3.7 MB ring, which is also the mode's ring.
- The machine was under load 16-18 throughout (other tracks' lanes).
- The grep floor ran rg: `shutil.which("rg")` = `/opt/local/bin/rg`, the same binary the
  hook's PATH resolves.
- Scripts and logs are in the session scratchpad's `ac13/` (`u1steps.py`, `u1steps.log`,
  `bench2.log`).

{#ac13-how}

| channel | before U1 | U1, first design (`95421328`) | U1 final (`16a9c370`) |
|---|---|---|---|
| scan_prompt (render 665 ms p50 / 959 ms p95) | +0 | about +8 ms p95 (path query 3.2 + mode 5.0) | **+5.4 ms p95** (`_scan_holdout` + mode; max 5.8) |
| prompt_recall | +0 | about +23 ms p95 (a second snapshot open plus the concept and path lookup, plus mode) | **+17.7 ms p95** for the cue lookup timed on its own plus mode (max 18.8) |

{#ac13-numbers}

- The 17.7 ms is a worst case. Since `58adfa13` the lookup runs beside the embedding, so the
  latency it adds is max(0, lookup − embed).
- Both channels are under the 20 ms band. L280 (2) supersedes the spec's fallback clause.
- The hook-form end-to-end timing on the copy (`e2e.py`) is INVALID and is not used. It ran
  under `PATH=/usr/bin:/bin`, where `type -P rg` finds nothing. Every scan-prompt call, before
  and after alike, took the grep floor's fallback, `grep -rnHiF`, over the 1.5 GB catalog copy,
  and hit `_BACKSTOP_TIMEOUT_S` (15 s) once per floor call. That is bug-337, logged on master,
  and it is not U1's to fix. The hook's real PATH (`$HOME/bin:$HOME/.local/bin:/opt/local/bin:
  /usr/bin:/bin`) resolves `/opt/local/bin/rg`.
- The in-process run above is the result. Its interpreter resolves `shutil.which("rg")` to
  `/opt/local/bin/rg`, the hook's own binary.

{#ac13-notes}

Row size, measured on the real run's rows (D9; band 160 B, L283 (2)):
- delivered and held-out rows: +159 B each (the 7-key `mode` dict is about 95 B of it);
- retrieved rows: +72 B each (five null keys; the writer fills every field).

{#ac13-size}

## Self-audit {#self-audit}

```
1 real:     realrun2.py (generated hooks, rate 0 and 1, 4 fresh runs) → `rmx telemetry --use` above; a held_out row
            with cue/path/mode; 0 fixed rows; hook rmx = the sandbox shim
2 wiring:   test_use_observations.py::* enter via the generated UserPromptSubmit commands and `rmx telemetry --use`;
            agent routes via `rmx scan-prompt` / `memory recall --stdin-json` as CLAUDECODE; test_stm.py spawn case via
            the generated focus hooks
3 census:   event writer callers (grep emit_call|emit_recall_events|emit_context_call) → 7: cli context (fixed), cli
            scan_prompt (observed), cli recall (observed only via observed()); verbs.py context, MCP recall, 2 others
            (fixed, untouched). memory_recall op callers: verbs._dense_legs only (payload_memory_recall); the cue is an
            internal out-param MCP cannot set (Verb.run drops unknown keys). Readers of stage/arm: agent_usage_report
            (X11), delivered_in_session (X8), 19.2's fold (not in src). Left: 31.5's capture records the pre-hold-out
            blocks beside the post-hold-out payload sha (risk 3's regime mark)
4 bound:    scan: 2 stat + 1 read, one path query on the held snapshot, ring window; recall: the lookup on the serving
            leg's own store beside the embedding, joined after it (daemon: ≤ CUE_LOOKUP_TIMEOUT_S 5 s), ring window
            after the payload. AC-12 green on a held writer, both channels
5 busy:     held writer → AC-12 (scan reads the lock-free snapshot; recall beside it prints nothing → no hold-out, no
            row); down → the replica leg serves the cue too; no daemon and no replica → recall prints nothing
6 guard:    D7 telemetry-off / read-only file / read-only dir → test_no_holdout_without_a_record[*] (real chmod/env);
            unusable rate forced ("abc", "2"); cue failure → L280-op mutant (cue_terms dropped) fails AC-7 and the row
            counts `cue_error`; a held_out row failing AFTER the check is reachable only by a race: not forced
7 loud:     rate "abc" → exit 0, stderr "rmx: scan_prompt: hold-out: rate setting unusable (…: not a number ('abc'));
            nothing held out", row holdout_skipped; read-only events file at rate 1 → "…nothing held out at rate 1: the
            event file … is not writable" + the writer's "append failed", row holdout_skipped
8 handoff:  bug-326 row status → lead; 31.5 capture regime mark → risk 3 (recorded, unchanged)
9 measure:  AC-13 per channel above: U1's added steps on the real call inputs, 60 prompts, 1.5 GB copy, load 16-18,
            p95 and max (no interval); a false "under 20 ms" would read > 20 ms; prompt_recall's is a worst case
10 power:   RED's tests failed at RED's sha with their E lines (task-U1-red-notes#e-table); 28 of 29 mutants killed by
            their named test, X7 ruled equivalent
```

{#self-audit-body}
