---
gmd: "0.1"
id: task-342-green-summary
title: "Task 34.2 GREEN summary: the push channels deliver memory bodies without their rel: lines and no amended-by line"
tags: [task, feature, green, plan-34, push-channels, supersede, token-budget]
metadata:
  node_type: summary
  kind: feature
  created: 2026-12-08
---

# Task 34.2 GREEN summary {#root}

rel: implements -> [[agent-brief-green-342]]
rel: evidence-for -> [[task-34.2-push-token-quick-win#red]]
rel: evidence-for -> [[task-34.2-push-token-quick-win#mutants]]
rel: depends-on -> [[red-342]]

kind: feature

Branch `green-342`, code head `df9df0f4` on `675944d1` (master `8146b535` with red-342
`e246ca4c` merged). No RED test was changed and no test was added. {#lead}

## Orient {#orient}

- Recall (`--k 5`, supersede, push channels, `rel:` lines): nothing on point
  (`project_memory_reembed_on_edit_fix`, `project_078x_liveness_and_edge_format` and three
  others, none about the push bodies).
- Context and reads: `supersede.py` (the view, `apply_to_rows`, `live_rows`, `apply_to_bundle`),
  `recall_pack.hook_line`, `scan.py`'s `_live` and its two call sites, `verbs._live_successors`
  and `_memory_recall_rows`' push step, the CLI's replica fall-through, `ingest_gmd.parse_gmd`'s
  body loop and `attr_blocks` (35.0).
- Registry, by mechanism (supersede, `amended_by`, `hook_line`; families `retrieval-ranking`
  and `memory-session`): no `amended_by` row; bug-493 (a second `supersedes` mapper in
  `practices.py`) shares a word, not this mechanism.
- The census of `amended_by` (`rg -n amended_by src`) found a reader the spec did not name:
  `memory_index` reads `SupersedeView.amenders` for its rank rule. So the view keeps `amenders`
  and keeps reading `amends` edges; only `amended_by()` and every push producer and render go.

{#orient-body}

## Per RED row {#rows}

- **R5 (AC-5)**: new leaf `src/refmatrix/gmd_syntax.py` holds `_REL_RE`, `_CODE_FENCE_RE`,
  `is_edge_line` and `strip_edge_lines(text) -> (text, removed)`. It imports nothing from
  `refmatrix`. It splits lines with `splitlines(keepends=True)` like the parser, toggles a fence
  on the stripped line, and folds only the blank runs that a removal leaves. `ingest_gmd.py`
  imports both patterns, and every use moves with them, 35.0's `attr_blocks` included. Test:
  `test_gmd_anchor_parity.py::test_strip_removes_exactly_the_parsers_edge_lines` (8 cases).
- **R1 (AC-1)**: `scan.py` runs `_strip(b)` per bundle, right after `_live(b)` at both sites (the
  symbol sections and the content bundle). It covers the anchor body and every entry body, so a
  substituted successor's body is stripped too, and so is a cut body (its marker stays). The
  count goes to `trace["edge_lines_removed"]`, and the scan verb writes it to the call's
  `query.log` row beside `supersede_<k>`. Test:
  `test_scan_prompt_dedup.py::test_scan_prompt_hook_delivers_bodies_without_edge_lines`.
- **R2 (AC-2, AC-6)**: `verbs.push_rows(read, rows, warnings, left_s, *, project, merge=None)` is
  the one push row step. It runs the supersede step on project rows, then `merge`, then
  `strip_push_rows` on every row, global ones included, whether supersede ran, was skipped or
  did not apply. The verb calls it for every `supersede.HOOK_CHANNELS` channel. The CLI's replica
  fall-through calls it too, with its global leg as `merge`, so the order stays as before:
  supersede, then the merge, then the strip. The packer gets stripped rows, so the capture's
  `body_bytes` and `body_sha256` and the recall event's `body_bytes` describe the delivered body.
  The count goes to `out["edge_lines_removed"]`, to the verb's own `query.log` row (the mod's
  push) and to `_RecallCall.edge_lines_removed`, which `close_row` logs. Test:
  `test_verbs_memory_recall.py::test_session_start_hook_delivers_bodies_without_edge_lines`
  (5 cases).
- **R3 (AC-1, AC-3)**: `supersede.apply_to_rows` and `apply_to_bundle` attach no `amended_by`.
  These go with them: `SupersedeView.amended_by()`, `ContextEntry.amended_by`,
  `ContextBundle.anchor_amended_by`, the four renders in `context.py` (`_render_entry`,
  `render_text_spans`, `_entry_prose`, `render_relational_spans`) and `recall_pack.hook_line`'s
  line. `SupersedeView.__bool__` now reads successors only. Docstrings are updated (supersede
  item 3, `hook_line`). Tests: R3's four tests, six cases.
- **R4 (AC-4)**: no pull path calls `push_rows` or `_strip`, so every pull keeps every line.
  Test: `test_pull_calls_return_the_superseded_memory_asked_for` (6 cases).
- **Census**: `test_every_push_step_strips_through_the_one_definition` (run with
  `LANE_GUARDS=1`). `verbs.py` and `scan.py` each run a push step and call `strip_edge_lines`.
  `cli/memory_cmds.py` no longer calls `live_rows` itself; it calls `verbs.push_rows`, which
  makes it the census's case, not a way around it.
- **Docs**: `docs/SYSTEM.md` `#push-bodies`. GMD lint: 1954 files, 0 errors, 0 warnings.

{#rows-body}

## Tests and tallies {#tests}

| log | sha | run | tally |
|---|---|---|---|
| `green-342-r1` | `df9df0f4` | `LANE_GUARDS=1`: `test_scan_prompt_dedup.py`, `test_verbs_memory_recall.py`, `test_gmd_anchor_parity.py`, `test_derive_pass_identity.py` (store.py touched) + 137 repo guards | 1 failed, 1045 passed, 1 xfailed |

The one failure is not this task's. It is
`test_deferrals_clean.py::test_no_stale_phase_language_in_src`, E
`src/refmatrix/handoff.py:1982: 'not yet': # append (an alert not yet said keeps its ALERTS: line), fresh past the cap`.
The line is the same at master `8146b535`; chg-lc A1 `8540473f` introduced it, and the
registry has no row for it. Every RED case passed. The local run of the lane script was killed
by my 590 s `timeout` while the run kept going on the mini (`rmxtest2`). I polled its log
there and copied it back with `scp`, so the log is the slot's own. {#tests-body}

## Mutation table {#mutants}

Each mutant is its own detached commit on `df9df0f4` and runs on the node ids of its killing
test. `__pycache__` was cleared after the batch.

| # | mutant | sha | killing test | log | result |
|---|---|---|---|---|---|
| M1 | the strip moved into `recall_pack.pack`, push rows unstripped | `8e18192c` | R4 [recall, mcp_pack, verb_session_start], R2 (all 5) | `green-342-m1` | killed, 8 failed: `a pull lost the body's edge line`, `assert 727 == 604` (capture vs delivered `body_bytes`) |
| M2 | the strip only when the supersede step ran (inside `live_rows`) | `c93b5505` | R2 [skipped-daemon, skipped-replica] | `green-342-m2` | killed: `edge line delivered on session_start: 'rel: related-to -> [[feedback_every_dispatch_states_its_limits]]' (b325_fenced_note, skipped-daemon)` |
| M3 | global rows skipped by the strip | `2f585704` | R2 [global] | `green-342-m3` | killed: `edge line delivered on session_start: 'rel: related-to -> [[b325_plain_new]]' (b325_global_rule, global)` |
| M4 | the strip without the fence rule | `727caa4b` | R5 [fenced, crlf], R1 [anchor] | `green-342-m4` | killed: `AssertionError: ('fenced', …`, `the fenced example was not delivered whole` |
| M5 | `amended_by` attached to rows and entries, not printed | `68ede382` | R3; since A1, bug-706's `[json]` case | `green-342-m5`, `green-342-m5-files` (both files whole: 89 passed) | passed R3 at `68ede382`; **not equivalent** (bsd-342 S6, [[#a1]]): killed by tests/test_verbs_memory_recall.py::test_session_start_hook_delivers_the_live_successors_and_no_amendment_line E AssertionError: amended_by printed: ['b325_amend_note'] (the `[json]` case, red-342 A2, on `fa7cd1fe`) |

M5 is equivalent on every delivered surface. Nothing renders the key any more, and recall
events and capture hits were never built from it: `telemetry.recall_item` and the delivered
event copy only `superseded` and `superseded_by`. The mod delivers the result's `text` only
(`mod/src/context.ts`, `textOf`). The spec's note that "the recall-event and capture carry no
`amended_by`" describes a key they never had, so R3 cannot see an attached but unread key. A
test on a dict key that nothing reads would test the implementation, not the behaviour, so no
test was added. The lead decides. **Withdrawn at A1:** this was wrong. `rmx memory recall
--session-start --json` prints the row's keys, so `amended_by` reaches that output (bsd-342 S6,
bug-706). {#mutants-body}

## Spec issues {#spec-issues}

spec issues: four, each resolved as below; the lead may overrule. {#spec-issues-lead}

1. **`memory_index` reads `SupersedeView.amenders`.** The spec says `amended_by` goes "with
   any reader that only fed it". `amenders` also feeds the memory index's rank rule, so it
   stays, and the view still reads `amends` edges. `supersede_skipped_endpoints` keeps its
   meaning.
2. **The derive-pass hash.** After the move, an edit to the edge patterns in `gmd_syntax.py`
   would no longer change the `gmd` pass's code hash. That is a silent gap in `behind_code`.
   `store._DERIVE_PASS_MODULES` now lists `gmd_syntax.py` for `gmd` and `sessions`. This is
   `store.py`, a file `#files` does not name. The union `_DERIVE_CODE_MODULES` is unchanged.
3. **The scan verb's JSON form** (`fmt="json"`) runs neither `_live` nor the strip. The verb
   calls it "a structured answer, not a hook payload", so it is a pull, as it already is for
   supersede.
4. **Row 7 (red-342 issue 7)**: a memory's `X#root` concept tldr in a scan bundle (the title and
   its first 8 body lines, `rel:` lines included) is not a memory body under Q322 = a. It keeps
   its lines and is out of scope here. The after measurement's kind split counts it apart.

{#spec-issues-body}

## Deploy note {#deploy}

`ingest_gmd.py` changes (the two patterns are imported now) and `gmd_syntax.py` joins the `gmd`
and `sessions` module sets. After the deploy, every fleet store reads `behind_code` for both
passes (the hub's `derive_stale` alert) until it is re-ingested. This task changes no derived
row; 35.0's parser edit raises the same alert in the same deploy. `store.py` also changed, so
the union hash moves too. AC-7 (the after measurement) is the lead's. {#deploy-body}

## Self-audit {#self-audit}

```
SA-1 real:     the strip against the parser over the real memory dir, read-only
               (scratchpad g342_sa1.py: parse_gmd + strip_edge_lines per file body)
               -> files=545 parser_edge_lines=1222 stripped=1222 mismatches=0;
               the generated SessionStart / UserPromptSubmit / scan-prompt hooks on sandbox
               stores in green-342-r1 (R1-R4 through the hook entry points), all passed
SA-10 power:   RED's E lines at 4806df2d are in red-342's notes (#tests); each mutant above
               fails its named test for the reason it names (M1-M4); M5 is equivalent (above)
SA-8 handoff:  test_deferrals_clean failure (handoff.py:1982, chg-lc 8540473f) -> the lead,
               no registry row yet; M5's equivalence -> the lead; AC-7 -> the lead (brief)
```

{#self-audit-body}

## A1 (bsd-342's pass) {#a1}

The brief's amendment A1 ([[bsd-342-47fd7f4f]]): master `cf9254c6` merged at `a34ce6a1`; texts
at `cb5d473f`; red-342's A2 tests `396dd049` merged at `a0a17f3d`. No src change beyond the one
comment line; no RED test changed. {#a1-lead}

| item | cell |
|---|---|
| 342-B1 | the derive-set fix (`df9df0f4`, `store._DERIVE_PASS_MODULES`) is pinned by red-342's `test_derive_pass_identity.py::test_editing_gmd_syntax_makes_the_gmd_passes_stale` [gmd, sessions]; passes at `a0a17f3d` |
| S3 | `docs/SYSTEM.md` `#push-bodies-body`: `edge_lines_removed` counts the lines removed from the rows handed to the packer, delivered or not, an upper bound (as `#d3-count`) |
| S4 | `docs/SYSTEM.md` `#push-bodies-kept`: doc and code entry text, a memory's node-concept tldrs and the STM topic composite keep their `rel:` lines |
| bug-705 | red-342's `test_prompt_recall_push_row_counts_the_edge_lines_it_strips` [hook, mod] pins the prompt_recall hook's row and the mod push's own row; passes at `a0a17f3d` |
| bug-706 | M5 is not equivalent (above); red-342's `[json]` case of `test_session_start_hook_delivers_the_live_successors_and_no_amendment_line` pins it; passes at `a0a17f3d` |
| bug-707 | `supersede.py` module docstring item 3 cites `plan-34-negation#g6` (no task spec yet) |

Run: `green-342-a1` at `a0a17f3d`, `tests/test_derive_pass_identity.py` and
`tests/test_verbs_memory_recall.py`: 41 passed. GMD lint: 0 errors, 0 warnings. {#a1-body}
