---
gmd: "0.1"
id: impl-fix-bug325-supersede
title: "bug-325: the hook memory channels deliver the live successor, not the superseded memory"
tags: [implementation-summary, bug-325, memory, recall, scan-prompt, supersedes, gmd]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-25
  author: fix-325
---

# bug-325: deliver the successor, not the superseded memory {#root}

rel: implements -> [[agent-brief-fix-325#fix]]
rel: implements -> [[bug_registry#registry]]
rel: depends-on -> [[self-audit#questions]]

## Why {#why}

M4 (2026-11-25) measured 4.7% of memory deliveries already superseded when delivered, and 19.4%
of memory-delivering queries carrying at least one. No injection path read `supersedes`; GMD
says a superseded node is history. Q88 = a (L254) fixes the two per-prompt hook channels:
`scan_prompt` and `prompt_recall`. {#why-body}

## What shipped {#shipped}

| where | what |
|---|---|
| `supersede.py` (new) | `SupersedeView`: the `supersedes` / `amends` edges between memory rows, read once from `entity_links` (ids are global, so any partition binding works). A source `X#<any>` maps to memory `X`; a target maps when it is the memory row or `X#root`. `heads_of` follows every chain to its live heads (superseded by the fold below: it was `head_of`, the highest id), records a cycle once and returns None (the original is delivered). `apply_to_rows` (recall rows) and `apply_to_bundle` (scan-prompt entries) substitute, dedupe against the payload, and set `amended_by`. `HOOK_CHANNELS = {scan_prompt, prompt_recall}`. |
| `verbs.py` `_memory_recall_rows` | on `channel in HOOK_CHANNELS` (only the CLI's `--stdin-json` call passes `prompt_recall`; MCP passes no channel, interactive recall passes `recall`), the final project rows go through `_live_successors` on the verb-layer snapshot before the pack. Any failure there is a `warnings` line (stderr on the hook) and the rows go out as retrieved. Cycles are a warnings line. `res["supersede"]` carries the counts. |
| `recall_pack.py` `hook_line` | a row with `amended_by` gets one `  amended by: <ids>` line in the same block, so the budget fit keeps or drops it with its hit. |
| `scan.py` `scan_prompt` | every bundle the text path renders goes through `_live` after `_retrieve` (so `retrieved` still names what was found). Non-named symbols (PPR expansions, plain words) that are a superseded memory or its `#root` node are replaced by the head, or dropped when the head is already shown or listed (`_live_names`). The anchor's delivered event carries `superseded`. A symbol the prompt NAMED stays. Cycles go to stderr once and the counts go to `trace["supersede"]`. |
| `cli.py` `scan_prompt_cmd` | `supersede_substituted` / `supersede_dropped` / `supersede_cycles` go on the call's query.log row. The generated command sends stderr to /dev/null, so the row is where a scan-prompt cycle is counted. |
| `context.py` | `ContextEntry.superseded` / `.amended_by`; `ContextBundle.anchor_superseded`. `_render_entry` puts the `amended by:` line right under the naming line (a body block still ends the entry, so its span is kept). `bundle_items` passes `superseded` on. |
| `telemetry.py` | `superseded` appended to `RECALL_EVENT_FIELDS_V1` (additive, `v` stays 1); `recall_item` and `_item_fields` carry it. |

`src` diff vs `ca59b2a3`: 6 modules changed plus the new `supersede.py` (about 230 lines with
its docstring). That is over the small-fix guide's ~100 lines. {#shipped-body}

## Tests {#tests}

The two existing feature files were extended, and the shared fixture builder went into the hook
harness `tests/task21_1_support.py`: `build_b325_store` / `remove_b325_store`. It writes GMD memories with real
`rel: supersedes` / `rel: amends` lines into the project's memory dir (the production location,
outside the project tree), brings them in with `rmx ingest-gmd --as-memory`, and serves them from
a real sandbox daemon (embedded and snapshotted). Every case runs the GENERATED UserPromptSubmit
command. {#tests-body}

- `tests/test_verbs_memory_recall.py`: `test_b325_prompt_recall_delivers_the_live_successor`
  [plain, chain, dup], `..._names_an_amendment_on_one_line`,
  `..._cycle_is_loud_once_and_delivers_the_originals`,
  `test_b325_pull_calls_return_the_memory_asked_for` [memory_get, context, mcp_recall].
- `tests/test_scan_prompt_dedup.py`: `test_b325_scan_prompt_delivers_the_live_successor`
  [plain, chain, dup] (entries, anchors and tier-header symbols),
  `..._names_an_amendment_on_one_line`, `..._cycle_is_counted_once_and_delivers_the_originals`.

E lines at base `ca59b2a3` (`workflow/review-output/b325-red-base.log`, `-amend.log`): all 10
channel cases fail; the 4 pull-call cases pass (they are guards). {#e-lines}

| test | E at base |
|---|---|
| recall [plain] | `AssertionError: plain: superseded b325_plain_old delivered: [...]` |
| recall [chain] | `AssertionError: chain: superseded b325_chain_1 delivered: [...]` |
| recall [dup] | `AssertionError: dup: superseded b325_dup_old delivered: [...]` |
| recall amend | `assert [] == ['  amended by: b325_amend_note']` |
| recall cycle | `assert [] == ['# rmx: warning: supersedes cycle among b325_cycle_a, b325_cycle_b; delivered the original (bug-325)']` |
| scan [plain] / [chain] / [dup] | `AssertionError: <case>: superseded <old> delivered: [...]` |
| scan amend | `At index 0 diff: '    # «Vexil» quorum tapir rule {#root}' != '    amended by: b325_amend_note'` |
| scan cycle | `assert None == 1` (`supersede_cycles` absent from the row) |

The second RED, the symbol tier (`11d3a0f8`, run against the first fix `8c92b682`,
`b325-red-anchor.log`), failed scan [plain] with `superseded b325_plain_old taken as a symbol:
['vexil', 'rule', 'marmoset', 'quorum', 'b325_plain_old']`, and [chain] the same way for
`b325_chain_1`. {#e-lines-anchor}

## Mutations {#mutations}

Each mutation was applied alone and restored with `git checkout -- src/` in its own command;
`__pycache__` was cleared after the batch. The run covered both files (35 tests) on `a1ed6b45`
(logs `b325-mut-*.log`). `6dac4047` only removes an unreachable branch; the mutated lines are
unchanged. {#mutations-body}

| mutant | change | killed by |
|---|---|---|
| M1 drop the substitution | `head_of` returns None up front | 8: recall + scan [plain, chain, dup] and both cycle tests |
| M2 stop at one hop | `while` becomes `if` in `head_of` | 4: recall + scan [chain], both cycle tests |
| M3a skip the dedupe (rows) | `if head in present` becomes `if False` | recall [dup] |
| M3b skip the dedupe (bundle) | `if hname in keys` becomes `if False` | scan [dup] |
| M4a drop the amends pointer (rows) | `if amends` becomes `if False` | recall amend |
| M4b drop the amends pointer (bundle) | `if amends` becomes `if False` | scan amend |
| M5 drop the symbol-tier substitution | `_live_names` returns its input | scan [plain, chain] |

## Self-audit {#self-audit}

1. **Ran it for real.** This was run through the generated hooks on a sandbox store. Per-prompt recall
   for `plain` printed `- b325_plain_new — Kettle descaling — …` in rank 2, where
   `b325_plain_old` had been. `amend` printed `- b325_amend_base — …` and then
   `  amended by: b325_amend_note`. `cycle` delivered both originals, with stderr
   `# rmx: warning: supersedes cycle among b325_cycle_a, b325_cycle_b; delivered the original
   (bug-325)`. scan-prompt `plain`: the CONTENT MATCH section shows `b325_plain_new  [memory]`
   and `b325_chain_3  [memory]`, and `b325_amend_base#root` with `amended by: b325_amend_note`.
   Its query.log row has `supersede_substituted: 7, supersede_dropped: 6`. The delivered events
   include `{'channel': 'prompt_recall', 'name': 'b325_plain_new', 'superseded':
   'b325_plain_old'}`. {#q1}
2. **The test reaches the wiring.** Every case runs the generated hook command (`/bin/bash -c`,
   envelope on stdin) against a real daemon. Nothing in `src/` is patched. {#q2}
3. **Census.** Changed: `_memory_recall_rows` (callers `verbs.memory_recall`, from `cli.py`
   13272 and 13395 and from MCP), `pack_recall`/`hook_line` (`verbs.py` 1293 → `recall_pack.py`
   207), `bundle_items` (`context.py` 1669/1671/1743, `scan.py`), `recall_item` (`cli.py`
   13706-07), `scan_prompt` (`cli.py` 10079). Left alone, by the brief's scope or by design:
   **(a)** the `session_start` pack, a third push channel that is not in Q88's two;
   **(b)** global-scope recall rows, because the view reads the project store;
   **(c)** scan-prompt's JSON render, which is an answer and not the hook payload;
   **(d)** the STM topic composite appended by scan-prompt, which renders focus topics, not
   memory rows;
   **(e)** a tier-1 symbol the prompt NAMED;
   **(f)** a target `X#section`, which supersedes a section, not the memory.
   The lead should rule on (a), (b) and (d). {#q3}
4. **Bounded.** On recall, `snapshot_read` adds one `daemon_status` ping (0.5 s, `retries=0`), a
   read-only DuckDB open and three SELECTs. It does not run under the verb's `_left` deadline, so
   the worst case is about 0.5 s plus the open beyond the 5 s budget when the ping meets a busy
   daemon. On scan-prompt it is three SELECTs on the replica already open. {#q4}
5. **Busy / down.** Forced: with `catalog.read.duckdb` removed under a live daemon, the hook
   delivered the rows as retrieved and printed `# rmx: warning: supersede check skipped
   (VerbBusyError: no read snapshot yet …); delivered rows as retrieved (bug-325)`. With the
   daemon down, the hook's dense recall raises `VerbAbsentError` before this step, which is
   unchanged. {#q5}
6. **Guards fire.** The cycle branch fires on `b325_cycle_a`/`_b`. Dedupe fires on `b325_dup_*`
   (rows) and on dup's content bundle. The symbol-tier drop fires when the head is already
   shown. Each is killed by a mutation above. {#q6}
7. **Loud.** Recall: a cycle or a failed supersede read is a stderr warning (pasted in q1 and
   q5). scan-prompt: the cycle is counted on the query.log row, and a raised error lands in that
   row's `error` field. {#q7}
8. **Handoffs.** None filed. Census items (a), (b) and (d) are listed for the lead. No registry
   row was edited, per the brief. {#q8}

## Fold after ch-bsd r1 {#fold-r1}

The report is `workflow/bullshit/2026-11-25-1335-bug325-r1-2e063d44.md` (id `bsd-bug325-r1-2e063d44`, on master since `cf03e4cd`, not on this branch), which came back DIRTY (B1, B2, G1, S1-S3, M2-M4). The
fold is `a71afc97` (tests, RED), `00559f9f` (src) and `20f2843e` (the section-symbol test).
{#fold-r1-body}

| finding | what changed |
|---|---|
| B1 | `apply_to_bundle` substitutes only in untyped groups (`UNTYPED_GROUPS`: mentions, content, lead, walk). `walk` is the seeded-PPR association group, not a claim edge. In a typed group the original stays and gains `superseded by: <heads>`. The bundle's anchor is a dedupe key, so no bundle lists itself. |
| B2 | Any `X#<anchor>` of a superseded `X` maps to the head's `#root`, or is dropped when the head is already present. This applies to entries (`SupersedeView.target`) and to symbol-tier names (`_live_names`). |
| G1 | `test_scan_prompt_capture_past_the_token_stop_carries_the_successor`: four named knobs reach the token stop. The cut fifth symbol holds `#ballot`, and the cut content bundle holds the memory. |
| S1 | `session_start` joins `HOOK_CHANNELS`. It is covered through the verb and through the CLI's replica fall-through (`supersede.live_rows` on the replica). |
| S2 | `_live_successors` runs only with at least `MIN_BUDGET_S` (1 s) of the `--timeout` left. A skip (budget, or an unreadable snapshot) is a warning and is counted (`skipped: 1`). The recall's query.log row carries `supersede_*`, as scan-prompt's row does. |
| S3 | A named anchor gets `superseded by:` or `amended by:` (`ContextBundle.anchor_superseded_by` / `anchor_amended_by`). A path-less concept named after a memory denotes it. |
| M2 | Every live head of a fork is delivered, deduped. |
| M3 | `SupersedeView.skipped_endpoints` counts edges with a non-memory endpoint, and it is written on the query.log rows. |
| M4 | Tests are renamed after their behaviour (`test_*_hook_*`). |

Known limits, per the lead's ruling, recorded in the bug-325 registry row: global-scope rows,
the STM composite, and `--format json`. {#fold-r1-limits}

**E lines at `2e063d44`** (`b325-fold-red.log`, `b325-fold-red-sectionsym.log`): 13 of the new
or changed cases fail. {#fold-r1-red}

- recall [fork]: `b325_fork_a delivered 0x`
- recall cycle: `assert None == 1` (`supersede_cycles` absent on the row)
- session_start [daemon] and [replica]: `['b325_plain_old', 'b325_fork_old', 'b325_chain_1', 'b325_amend_base']` delivered
- skip counted: `assert None == 1`
- scan [plain] and [section]: `superseded b325_plain_old delivered`
- scan [fork]: `b325_fork_a delivered 0x`
- typed edge: `{('b325_chain_3', 'contradicts'): None, ('b325_plain_new', 'depends-on'): None}`
- own SUPERSEDES group: `assert [] == ['b325_plain_old']`
- named anchor: `assert '' == '  superseded by: b325_plain_new'`
- capture: `'b325_plain_old' not in {...}` fails
- section symbol: `'b325_plain_old' not in ['seals', 'clerk', 'b325_plain_old', 'vexil_ballot_box', 'b325_plain_new']`

**Mutations** (one at a time, each restored with `git checkout -- src/` in its own command,
`__pycache__` cleared after the batch; logs `b325-mut-F*.log`): {#fold-r1-mutations}

| mutant | killed by |
|---|---|
| F1 substitute in typed groups again | typed-edge test, own-SUPERSEDES-group test |
| F2a no section mapping (entries) | scan [plain], [section], the capture test |
| F2b no section mapping (symbol tier) | the section-symbol test (survived until `20f2843e` added it) |
| F3a drop `_live(b)` in `_capture_cut` | the capture test |
| F3b drop `_live(cbundle)` in `_after_tier1_stop` | the capture test |
| F4a drop `session_start` from `HOOK_CHANNELS` | session_start [daemon], [replica] |
| F4b drop the replica fall-through step | session_start [replica] |
| F5 drop the skip counter | the skipped-check test |
| F6 one head only | recall [fork], scan [fork], session_start both |
| F7 drop the named-anchor pointer | the named-anchor test |

**Probe on a read-only copy of the live catalog** (`cat.duckdb`, ch-bsd's run5 and run4
metrics, script `scratchpad/b325/probe.py`): {#fold-r1-probe}

- B1, entries swapped under a typed group, over 280 bundles: 111 before (part-of 63,
  denotes 22, related-to 21, depends-on 3, contradicts 2) and 0 after. After the fold, 138
  typed entries are kept with a pointer, and 0 bundles list themselves.
- B2, superseded-memory items delivered as current by scan_prompt, over 87 prompts (ch-bsd's 4
  plus one per section of a superseded memory, 83 sections): 66 before (all sections) and 0
  after.

## Fold after the confirm-lite (c1) {#fold-c1}

The confirm-lite came back GO and named four follow-ups: G2, S4, S5 and the replica-path MEH.
The report is `bsd-bug325-c1-a4370862`, on master and not on this branch. The fold is
`f389f656` (tests, RED) and `52da71b9` (src). {#fold-c1-body}

| finding | what changed |
|---|---|
| G2 + MEH | `supersede.live_rows` owns the `MIN_BUDGET_S` check, so both callers skip when less than 1 s of the `--timeout` is left. The callers are the verb (`_live_successors`, passed `deadline - now`) and the CLI's replica fall-through (passed `budget - elapsed`). The skip is printed and counted (`supersede_skipped`). |
| S4 | `_after_tier1_stop` maps the other-symbol tier through `_live_names` before `_capture_cut`, as the payload path does. |
| S5 | A delivered event for a superseded item kept on purpose carries `superseded_by` (the heads it points at). That covers a typed entry, a named anchor, and the memory body attached under that anchor. It is a new field in `RECALL_EVENT_FIELDS_V1`, additive, and `v` stays 1. |
| MEH | Tests assert `supersede_marked` and `supersede_skipped_endpoints` on the query.log rows. The fixture gains `b325_section_ref`, which supersedes a section; it is counted as 2 skipped endpoints, its `#root` edge and the root mirror. |
| M3 residual | An `amended by:` line can name an amender that is itself superseded. The lead left this as a known limit, and it is noted in the registry row. |

**E lines at `a4370862`** (`b325-c1-red.log`): {#fold-c1-red}

- the budget-skip test [replica]: `assert 'b325_plain_old' in ['b325_plain_new', ...]`. The step ran and substituted.
- the typed-edge test: `all(e.get("superseded_by") == heads ...)` is False.
- the named-anchor test: the same `superseded_by` assertion fails.
- the tier-one-stop capture test: `'b325_plain_old' not in {...}` fails, because the cut block is anchored at `b325_plain_old#ballot`.

The budget-skip test [daemon] passes at `a4370862`, because the verb already had the check. It is
a pin, and mutants C1a, C1b and C1c below show it can fail.

**Mutations** (each applied alone, restored with `git checkout -- src/` in its own command,
`__pycache__` cleared after the batch, all on `52da71b9`; logs `b325-mut-C*.log`):
{#fold-c1-mutations}

| mutant | killed by |
|---|---|
| C1a `MIN_BUDGET_S = 0` | budget-skip [daemon] and [replica] |
| C1b the budget condition always false | budget-skip [daemon] and [replica] |
| C1c the verb passes no budget | budget-skip [daemon] |
| C1d the replica fall-through passes no budget | budget-skip [replica] |
| C2 the raw `rest` goes to the capture | the tier-one-stop capture test |
| C3a no `superseded_by` on an entry | typed-edge test, named-anchor test |
| C3b no `superseded_by` on an anchor | named-anchor test |

Verify of record: the lane log `b325-verify-c1` (the shared verify set, including
`tests/test_plan4_remedy.py` and the repo guards). Its counts are in the report to the lead.
{#fold-c1-verify}
