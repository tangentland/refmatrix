---
gmd: "0.1"
id: agent-brief-green-342
title: "Brief: green-342 (ch-builder, GREEN of 34.2): the push token quick win"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-342: GREEN of 34.2 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-342, `ch-builder`. **Kind of work: GREEN of a feature's first build** (34.2, the
push token quick win, approved spec): you make red-342's tests pass and never change them.
Named teammates get no preloaded skills (bug-642): read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`, `mutation-loop` and
`ch-builder-local` first. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-green-342`, branch `green-342`: master (this brief's
  commit) with red-342 `e246ca4c` merged. `scripts/lane-mini.sh`, else `lane-local.sh`; never
  slot 7.
- 26.5's GREEN may run beside you on `verbs.py` (the user, 2026-12-08: "start 26.5 and 34.2 in
  parallel"); keep your `verbs.py` edits to the push rows' strip step, and the lead merges the
  two in order.

## Read {#read}

- The spec `workflow/plans/plan-34-negation-tasks/task-34.2-push-token-quick-win.md` whole: D1-D4,
  `#acs`, `#red`, `#mutants`, `#files`, `#specs-changed-35-0`, `#why-paused-l600`, `#risks`.
- red-342's notes `workflow/implementation_summaries/red-342.md`: each test, its E line, the
  fixture `b325_fenced_note`, spec issues 1-7, and the census test it added.
- 35.0 as built in `ingest_gmd.py`'s body loop (`parse_gmd`): the patterns you move.

## Rulings {#rulings}

- L483, L484, L490, L491, L495, L557, L559 (Q322, Q323 = a: memory bodies only), L600.
- **red-342's spec issues, ruled as it resolved them:** (1) the fenced-example fixture is built
  from a real memory's text plus `docs/gmd/SPEC.md`'s example, since no real memory holds a fenced
  edge; (2) the skipped case's fresh note; (3) the global row added with `Store.add_memory`;
  (4) R1 asserts `edge_lines_removed` at least, R2 equal; (5) R4's MCP pack case uses session-start
  mode; (6) the trailing-edge shape is not pinned. (7) A memory's `X#root` concept tldr is not a
  memory body under Q322 = a: out of scope, name it in your summary for row 7.
- **The census test** (`test_every_push_step_strips_through_the_one_definition`, a
  `@repo_guard`, not in the spec's table): it holds, and it is the spec's own D3 ("where, once").
  Run it with `LANE_GUARDS=1`.
- **AC-7 (the after measurement) is the lead's**, from the deploy. Not yours.
- **Known failure, not yours:** `tests/test_hook_reports.py::test_a_prompt_hook_report_reaches_session_start[scan: unreadable store switch marker]`
  is bug-699 (red at master); do not run or fix it.

## Build and tests {#tests}

- The files `#files` names: new leaf `src/refmatrix/gmd_syntax.py` (`_REL_RE`,
  `_CODE_FENCE_RE`, `strip_edge_lines`), `ingest_gmd.py` importing them (every use moves, 35.0's
  included), `supersede.py` (no `amended_by`), `context.py`, `recall_pack.py` (`hook_line`),
  `scan.py`, `verbs.py`, `cli/memory_cmds.py`, `docs/SYSTEM.md` (push bodies). The
  `edge_lines_removed` field on the call's `query.log` row (D3).
- Every RED test passes on a lane at your committed sha: `tests/test_scan_prompt_dedup.py`,
  `tests/test_verbs_memory_recall.py`, `tests/test_gmd_anchor_parity.py` (with `LANE_GUARDS=1`
  for the census). Also once: `tests/test_docs_generated.py` if a generated doc changes, and
  `./scripts/lint-gmd.sh` (zero errors, zero warnings). Re-run only a test that is wrong,
  insufficient, broken or regressed.
- **Mutants** (`#mutants`, per `mutation-loop`, each its own sha): the strip in
  `render_text_spans` or `pack` (R4, R2); the strip inside `live_rows` (R2's skipped case);
  global rows skipped (R2); a regex without the fence rule (R5, R1); `amended_by` attached but
  not printed (R3). Each is killed by the test the spec names.
- **Deploy note** (spec `#risks`): `ingest_gmd.py`'s code hash changes, so every fleet store reads
  `behind_code` after the deploy; say so in your summary.

## Artifact {#artifact}

Branch commits; `workflow/implementation_summaries/green-342.md` (`kind: feature`): per RED row
the change and its test, the tallies and log names, the mutation table, the census, the deploy
note, self-audit. Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never edit a RED test; no hook, agent definition or instruction text changes.
- Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted reads,
  memory recall at `--k 5`, no subagents, the report written once. Poll anything you run in the
  background inside your turn (bug-487).
- **Orient first:** a recall on supersede, push channels and `rel:` lines (`--k 5`);
  `scripts/rmx-master context` on `supersede.py`, `recall_pack.hook_line` and `scan.py`'s `_live`;
  a registry search on Families `retrieval-ranking` and `memory-session` and on `amended_by`;
  name what you found.
- **Bugs you see (L599):** fix nothing outside your files; name each in your report with its
  symptom verbatim.
- **Ask (L562)** where the spec is silent or wrong, with the options and your pick; go on with
  what the answer does not change. **Time box:** as the limits say. Near a limit, ask the lead
  with the shas done, what is left, the amount and why (L558).

limits: tool_calls=550 commits=20 lane_runs=9 active_min=300

## Amendments {#amendments}
- **A1 (bsd-342's pass, [[bsd-342-47fd7f4f]], 2026-12-08): the texts, then red-342's pins.**
  Merge master `cf9254c6` first (the spec's corrections `#corrected-bsd-342`, `#d3-count`,
  `#d3-recorded`, `#measure-after-kinds`; bug-705..707's rows). Then:
  - **S4:** `docs/SYSTEM.md` `#push-bodies` names the two pushed sources that keep their `rel:`
    lines: a memory's node-concept tldrs (red-342 issue 7, out of scope under Q322 = a) and the
    STM topic composite.
  - **S3:** the same section says what `edge_lines_removed` counts, as `#d3-count` now does (lines
    removed from the rows handed to the packer, delivered or not; an upper bound).
  - **bug-707 (S7):** `supersede.py:23` cites `plan-34-negation#g6` for slice 6 until its spec
    exists.
  - When red-342 reports A2 (342-B1's derive-set case, bug-705's and bug-706's pins), merge its
    sha and run `tests/test_derive_pass_identity.py` and `tests/test_verbs_memory_recall.py` once.
    No src change is expected; if a pin fails at your head, ask.
  Add a `#a1` note and the bug-705..707 cells to your summary, and report. bsd-342 confirms after.

limits: tool_calls=550 commits=24 lane_runs=10 active_min=360
