---
gmd: "0.1"
id: impl-task-U1-use-observations
title: "U1 GREEN: the hold-out arm, cue/path/mode fields and the read-only `rmx telemetry --use` report"
tags: [implementation-summary, u1, used-signal, telemetry, recall-events, held-out]
metadata:
  node_type: implementation-summary
  status: green-pending-ruling
  created: 2026-11-26
  author: green-u1
---

# U1 GREEN: use observations, recorded only {#root}

rel: implements -> [[task-U1-use-observations]]
rel: derives-from -> [[task-U1-red-notes]]
rel: amends -> [[task-21.1-context-usage-telemetry#req-schema]]

Branch `task-U1-use-observations` in `/Volumes/littlebig/refmatrix-red-u1`, on top of RED's tests
(`97f872cd`, RED's ruling pins `0b2bbeba`, the L280 fixture fixes `8b2db931` and `b5afe046`).
GREEN commits: `0443ad0c` (the build), `95421328` (grep-floor paths, scan cue from the scan's own
ids, fast ring window), `0ce695c4` (an unusable rate setting counted on the row), `ddbe8d3c`
(paths stored project-relative), plus this summary. GREEN wrote no test and edited none.
`workflow/bug_registry.md` (bug-326, fixed by D2c here) is left to the lead. {#where}

## What was built {#changes}

- **`src/refmatrix/use_observations.py` (new).** The policy (`read_rate`, `policy`,
  `held_out(root, session, key, rate)`: sha256 of store salt + session + key under the rate; the
  salt is the store root's `norm_path`, derived, never written), the D4 rule (`eligible`: doc,
  code, subject, a typed memory that is not `feedback` / `guardrail`; an untyped memory is NOT
  eligible, since it could be a rule), the call `Plan` (D7: telemetry off, an unappendable event
  file, no session, or an unusable rate file all hold nothing out and say so in ONE stderr line;
  the policy then records `@0`), `withhold` (the chosen items' owned bytes cut from the payload,
  offsets of the rest moved, nothing added; an item whose cut would clip an item that stays is
  not withheld), `held_rows` (one row per key, the call's retrieved rank), the cue
  (`gate_terms`, `cue_from_resolved`, `cue_and_paths`, `annotate`), the mode (`bucket`,
  `_ring_window`, `mode_counts`) and the report (`report`, `report_lines`). {#c-module}
- **`telemetry.py`.** `held_out` stage; the fields `cue`, `cue_n`, `path`, `mode`, `mode_n`
  (`v` stays 1); `call_events(held=, obs=)` writes `delivered` / `held-out` and
  `holdout-v1@<rate>` only for an observed call, so every other row keeps `fixed`; the writer
  counts unwritten rows by stage and `emit_call` says a withheld item whose row failed; the
  agent-usage fold leaves `held_out` out and adds one line naming it only when there are some
  (AC-8). {#c-telemetry}
- **`context.py`.** `render_text_spans` gives each item a `cut` (the lines it owns, relative to
  its `offset_bytes`, so no caller that shifts offsets has to shift it). {#c-context}
- **`scan.py`.** `match_concepts(resolved=)` hands back the concept ids the scan already
  resolved, so scan-prompt's cue costs no lookup; each section's items carry `cue_of`. {#c-scan}
- **`cli.py`.** scan-prompt: the plan read once when the call starts, the hold-out inside the
  replica read (`_scan_holdout`), the mode after the phase read, `holdout_skipped` / `held_out`
  on the query.log row (T5). `memory recall --stdin-json`: the plan in `_echo_pack` (session
  resolved once, `event_session`), the base pack ranks kept on delivered rows, the cue / path /
  mode in `_RecallCall._observe` (one read on the lock-free snapshot, after the payload is
  written). `rmx telemetry --use [--format json]`. The focus hook records `Agent`, `Task`,
  `SendMessage` and every `mcp__*` call by tool name only (D2c). {#c-cli}
- **`hooks.py`, `.claude/settings.json`, `README.md`.** The focus capture matcher gains
  `Agent|SendMessage|mcp__refmatrix__.*` (`FOCUS_CAPTURE_MATCHER`); the settings and the README
  hooks table were regenerated to match (`scripts/gen-cli-tree.py`). {#c-hooks}
- **task-21.1 R10 table** gains the stage and the five fields (spec `#files`). {#c-spec}

## Lanes {#lanes}

| run | sha | files | result |
|---|---|---|---|
| r1 | `0443ad0c` | RED's 4 files | 155 passed, 6 failed (grep-floor rows had no path; 2 fixture conflicts) |
| r2 | `95421328` | RED's 4 files | 158 passed, 3 failed (2 fixture conflicts, T3) |
| verify s0-s3 | `95421328` | 189 files: every test importing `telemetry`, `context`, `scan`, `cli`, `hooks`, `use_observations`, plus the nine repo guards and `test_gmd_lint_requires_version` | 3,466 passed, 1 skipped, 1 xpassed, 1 failed: bug-297, E lines identical to `i1b2-fold2-verify-p3` (21 dangling memory-dir ids, none in a file U1 touched) |
| r4 | `b5afe046` | RED's 4 files (after L280 1) | 160 passed, 1 failed: `test_cue_is_bounded_and_textless[scan_prompt]`, T3, awaiting the ruling |

Logs: `workflow/review-output/u1-green-r1.log`, `-r2`, `-r4`, `u1-green-verify-s0..s3.log`,
`u1-mut-<id>.log`. `./scripts/lint-gmd.sh` (with `RMX_DEV_PYTHON`): 1 error, RED's notes'
`[[agent-brief-red-wave-1126#report]]`, a brief that is on master but not in this clone's base.
It resolves at merge. {#lanes-body}

## Mutations {#mutations}

Each is one scratch commit on a GREEN sha, built with git plumbing (the working tree was never
mutated; refs `u1-mut-<id>`), run alone on a lane against its named test. Every killed mutant
failed in seconds; none hung. The survivors were re-run on `b5afe046`. {#mut-how}

| id | mutation | killed by (E line) |
|---|---|---|
| M1 | select at rate 1 whatever the file says | `test_rate_zero[*]`: "a held_out row at rate 0" |
| M2 | feedback eligible | `test_holdout_eligibility[prompt_recall]`: "ineligible ('feedback_wombat_tip_01', 'memory') was withheld" |
| M3 | concept eligible | `test_holdout_eligibility[scan_prompt]`: "ineligible ('wombat_guide.md#_h1', 'concept') was withheld" |
| M4 | no held_out row written | `test_holdout_eligibility[*]`: "has 0 held_out rows (M4)" |
| M4b | window = whole ring / no `test` bucket | `test_mode_counts_only_the_last_20_events`: mode_n 26 != 20 / `test_mode_is_textless_counts`: test 0 != 2 |
| M5 | hash keyed on the process | `test_holdout_is_sticky_and_proportional`: "one session withheld different sets" |
| M6 | backfill (recall: retrieved-not-given lines; scan: retrieved items appended) | `test_no_backfill[prompt_recall]` / `[scan_prompt]`: "items the base call did not deliver entered the payload" |
| M7 | arm runs with telemetry off | `test_no_holdout_without_a_record[no-telemetry-*]`: "the rate-1 call withheld an item" |
| M8 | arm on a non-hook invocation | **survives** (see below) |
| M9 | cue not capped | `test_cue_is_bounded_and_textless[prompt_recall]`: 35 <= 16 |
| M10 | prompt terms written as text (`cue_n`) | `test_cue_is_bounded_and_textless[*]` |
| M11 | `v` 2 | `test_u1_held_out_rows_keep_the_event_schema`: 2 == 1 |
| M12 | report puts every row in the delivered arm | `test_report_prints_per_channel_kind_and_arm` |
| M13 | earlier delivery in the context not seen | **survives** (see below) |
| M14 | unparseable not counted | `test_report_edges[unparseable]`: "unparseable=0" |
| M15 | report writes a file | `test_report_edges[read-only]`: "the report wrote ['cli.log', 'use-report.cache']" |
| X1 / X2 | `FIXED_ARM` / `FIXED_POLICY` changed | `test_pull_calls_keep_everything[*]` |
| X4 | `cue_n` = terms with a concept | `test_cue_is_bounded_and_textless[scan_prompt]`: 35 == 40 |
| X5 | arm on session_start | `test_pull_calls_keep_everything[session-start]` |
| X6 | held-out row offset 0 | `test_holdout_eligibility[*]`: 0 is None |
| X7 | held rows kept for a call that printed nothing | **survives** (equivalent, see below) |
| X8 | `delivered_in_session` reads held_out | `test_u1_held_out_rows_keep_the_event_schema`: "a withheld item reads as delivered" |
| X9 | Agent input kept in the ring | `test_capture_records_spawns_textless[*]`: "the Agent text was written into …jsonl" |
| X10 | marker ignored | `test_report_classes[after-compaction]` |
| X11 | agent-usage folds held_out | `test_u1_agent_usage_prints_the_same_counts_with_held_out_rows`: "folded=4" moved |

{#mut-table}

- **M8 survives**: no test drives `rmx scan-prompt` / `memory recall --stdin-json` as an agent
  (`CLAUDECODE=1`) at rate 1; AC-6's routes (`rmx context`, MCP recall, SessionStart) never build
  a plan, so they cannot see the invocation check. A test gap for RED. {#mut-m8}
- **M13 survives**: in the `already-held` case the doc's file was also Read (t4) before its
  second delivery (t5), so the file-touch leg classes it `already-held` without the
  earlier-delivery leg. A test gap: a case that is delivered twice and never touched. {#mut-m13}
- **X7 is equivalent**: neither producer selects items when nothing was printed (scan-prompt
  runs the hold-out only on a non-empty result; a degraded recall never reaches `_echo_pack`),
  so the `if payload` guard on `held` is redundant and removing it changes nothing. {#mut-x7}

## Real run {#real}

A throwaway project (`/private/tmp/claude-501/u1x/realrun.py`). HOME is a throwaway, and
`$HOME/bin/rmx` is a shim to the dev venv over this clone. The run fires the GENERATED commands
through `/bin/bash -c` with the envelope on stdin: focus pre/post for Agent, a pytest Bash call
and a Read; the input hook; scan-prompt. It runs one session at rate 0 and one at rate 1, then
`rmx telemetry --use`. There is no daemon: scan-prompt reads a copy of the catalog as its
snapshot. Prompt recall needs a daemon and an embedder and is covered by the lane tests, which
run a real daemon. {#real-how}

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

A held-out row (abridged): `"stage": "held_out", "name": "wombat_guide.md", "kind": "doc",
"rank": 2, "offset_bytes": null, "bytes": null, "arm": "held-out", "policy": "holdout-v1@1",
"cue": [31], "cue_n": 2, "path": "corpus/wombat_guide.md", "mode": {"read": 0, "search": 0,
"edit": 0, "bash": 0, "test": 1, "agent": 1, "other": 0}, "mode_n": 2`. The rate-1 payload was
686 B against 893 B at rate 0. The Agent call's `SECRET` prompt is in no file under `stm/`.
{#real-out}

One anomaly, seen once and not reproduced: in the first of four real runs, the FIRST
scan-prompt call of the rate-0 session wrote `fixed` rows with no cue, which is what the code
before U1 writes. The next three runs, and every lane test, wrote `delivered` / `holdout-v1@0`.
I did not find the cause. It is said here, not explained away. {#real-anomaly}

## AC-13: cost on a copy of the live snapshot {#ac13}

Component timing (not the 100 hook-form calls through a daemon). The copy is
`catalog.read.duckdb`, 1.5 GB, opened `read_only`. The 100 prompts are the input events of a
real 3.7 MB ring. The script and log are in the session scratchpad (`ac13/bench2.py`,
`bench2.log`). {#ac13-how}

| added work | p50 | p95 |
|---|---|---|
| scan-prompt: the path lookup of 12 ids on the store it already holds (the cue costs nothing: `match_concepts`' ids) | 0.0 ms | 3.2 ms |
| both channels: the mode window on a 3.7 MB ring | 4.3 ms | 5.0 ms |
| prompt_recall: the snapshot open plus the concept and path lookup | 11.3 ms | 17.6 ms |

- scan-prompt adds about 8 ms p95, inside the band.
- prompt_recall adds about 23 ms p95, over the 20 ms band.
- The spec's fallback ("cut the prompt-recall cue to the ids the call already holds") leaves an
  empty cue, because the recall call holds no concept ids, and that fails
  AC-7[prompt_recall]. This is a ruling for the lead (see the report).
- The prompt_recall work runs after the payload is written, on the lock-free snapshot, outside
  the recall's `--timeout` clock.

{#ac13-numbers}

Row size, measured on the real run's rows (D9):

- delivered / held-out rows: +159 B each (the `mode` dict is about 95 B of it). D9 said "under
  150 B".
- retrieved rows: +72 B each (five null keys; the writer fills every field).

{#ac13-size}

## Self-audit {#self-audit}

```
1 real:     realrun.py (generated hooks, rate 0 and 1) → `rmx telemetry --use` output above; a held_out row with cue/path/mode
2 wiring:   test_use_observations.py::* enter via the generated UserPromptSubmit commands and `rmx telemetry --use`;
            test_stm.py::test_capture_records_spawns_textless via the generated focus hooks
3 census:   writer callers (grep emit_call|emit_recall_events|emit_context_call) → 7: cli.py:6018 context (fixed),
            :10238 scan_prompt (observed), :13949 recall (observed only for hook prompt_recall); verbs.py:1110 context,
            :1360 MCP recall, :2044, :2629 (all fixed, untouched). Readers of stage/arm: agent_usage_report (held_out
            kept out, X11), delivered_in_session (delivered only, X8), 19.2's fold (not built in src). Left: 31.5's
            capture records the PRE-hold-out blocks with the post-hold-out payload sha (risk 3's regime mark; not changed)
4 bound:    scan: plan (2 stat + 1 read), path query on the held snapshot, ring window, inside the call; recall: one
            snapshot open + 2 queries + ring window AFTER the payload, outside `--timeout` (no lock, no daemon); worst
            case unbounded only by a stalled disk. AC-12 passes on a held writer, both channels
5 busy:     held writer → AC-12 green (scan reads the lock-free snapshot; recall beside it prints nothing → no hold-out,
            no row); down → recall degrades and prints nothing → no hold-out; scan reads the snapshot as before
6 guard:    D7 telemetry-off / read-only file / read-only dir → test_no_holdout_without_a_record[*] (real chmod, real env);
            unusable rate → forced ("abc", "2"): one stderr line each; held_out row write failing AFTER the check is
            reachable only by a race (file made unwritable between plan and emit): not forced
7 loud:     forced: rate "abc" → exit 0, stderr "rmx: scan_prompt: hold-out: rate setting unusable (…: not a number ('abc'));
            nothing held out", row holdout_skipped; read-only events file at rate 1 → "rmx: scan_prompt: hold-out: nothing
            held out at rate 1: the event file … is not writable" + the writer's "append failed", row holdout_skipped
8 handoff:  fixture conflict (L280 1, fixed by RED b5afe046); T3 (scan cue reach 16) → lead ruling pending;
            AC-13 recall over band → lead ruling pending; M8 / M13 test gaps → RED; bug-326 row status → lead
9 measure:  AC-13 numbers above: component p95 over 100 real prompts on a 1.5 GB snapshot copy, idle machine (load not
            reproduced), no interval; a false "under 20 ms" would read > 20 ms, and prompt_recall does (~23 ms)
10 power:   RED's tests failed at RED's sha with their E lines (task-U1-red-notes#e-table); 25 of 28 mutants killed by
            their named reason (table), 3 survivors explained
```

{#self-audit-body}
