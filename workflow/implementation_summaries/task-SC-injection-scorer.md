---
gmd: "0.1"
id: impl-task-SC-injection-scorer
title: "POP row SC: the S0b scorer (scripts/score-injection-blocks.py), built ahead of row 14"
tags: [implementation-summary, plan-31, task-31.5, s0b, scorer, sc, primer]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-29
---

# POP row SC: the S0b scorer {#root}

rel: implements -> [[task-31.5-scan-prompt-block-measure#s0b]]
rel: implements -> [[task-31.5-scan-prompt-block-measure#ac-1-1]]
rel: implements -> [[task-31.5-scan-prompt-block-measure#ac-1-2]]
rel: derives-from -> [[agent-brief-build-sc]]
rel: specifies -> [[task-I1.i-context-review#q1]]
rel: reinforces -> [[feedback_no_raw_prompts_in_public_repo]]
rel: reinforces -> [[feedback_generated_data_off_watched_tree]]

`scripts/score-injection-blocks.py` joins the 31.5 capture to the transcripts and gives every
main-loop discovery call one class of `#r0b-3-table`, then the per-kind rows of `#r1-1-table`
and the band of `#r1-2-table`. Tests: `tests/test_score_injection_blocks.py` (20), on a
synthetic fixture in `tests/fixtures/injection_score/` that the test's own builder reproduces
byte for byte. No `src/` change. Small path (L165), group B, L297 (1) / L338. {#lead}

## What it reads and writes {#io}

Inputs are paths on the command line (`--capture`, `--transcript`, `--primer`, `--events`,
`--labels`, `--project-root`, `--out`, `--instant LABEL=ISO`), never a walk. The output
directory is refused, exit 2, when it sits under a directory holding `.refmatrix/` or when git
would track it (`git check-ignore` on the directory). Three files: `summary.json` (the
contract below), `calls.jsonl` (one row per scored call: ids, class, lag, kinds, pair ids) and
`candidates.jsonl` (label candidates and whether the seeded draw took them). Every file and
every printed line holds counts, ids and hashes; `--show-missed` prints the `nowhere` targets
on the terminal only. {#io-body}

## The summary file, the contract I1.i reads {#summary-format}

`summary.json`, `format` `rmx-injection-score-summary`, `v` 1. L338 (I1.i Q1 = a): the review
verb reads this file and never runs the scorer. The script's docstring is the full field list;
`test_the_summary_format_is_pinned` pins the keys. Top level, exactly:
`format`, `v`, `generated_by`, `inputs`, `join`, `window`, `calls`, `primer`, `kinds`,
`ignored`, `labels`, `regimes`, `constants`. What I1.i R6 reads is `primer`:
- `classified`: discovery calls with a class in `CLASSIFIED` (all exclusions removed,
  `no_capture` included);
- `uncovered` = `primer_only` + `nowhere` (calls);
- `primer_only_share` = `primer_only` / `classified` (null at 0): the share only the PRIMER
  could have served;
- `nowhere_targets`: distinct targets nothing delivered and the PRIMER lacks (count only);
- `uncovered_by_target` `{path, identifier}`, `primer_file` (bool).

`join` carries `hooks_before_capture` beside `hooks_unjoined`, so a window that starts before
the capture is not read as a join failure. A change to any pinned key bumps `v` and amends
I1.i in the same commit. {#summary-format-body}

## Readings of the spec this build chose {#readings}

Each is in the code's docstrings; ch-bsd or the lead can overturn any. {#readings-lead}

1. **Lag and credit.** `lag` counts prompts since the most recent matching block of the kind
   (AC-0b.2: delivered at lag 2 beats dropped at lag 0). The use is credited to the item's
   first delivery in the segment (`#r1-1-table`). {#r-lag}
2. **"Not touched before that delivery"** is checked against the first delivery in the
   segment; a target the agent touched earlier in the session is `self_found`. {#r-touched}
3. **Search: a name match outranks a path match** (`ignored` before `followed`): `followed`
   is a match "only through its path argument". {#r-search}
4. **`prompt_named`** excludes a fetch, and removes a search's path argument from the
   `followed` check; a prompt-named searched name can still be `ignored`. {#r-prompt-named}
5. **`no_capture`** (a class added): a call on a prompt with no joined capture record is in
   no rate and never `uncovered`. Found on the real-data run: 102 pre-capture prompts had
   diluted `primer_only_share` (0.013 before, 0.008 after). Their regime, `no-capture`, is
   descriptive (calls per prompt, the share in the hook stdout, previewed bytes), `#r0b-6`.
   {#r-no-capture}
6. **`avoidable_unverified` in row 2:** `nx' = nx +` prompts with only `not_built` blocks of
   the kind, and the unverified prompts are added to `a`'s numerator. {#r-unverified}
7. **Weighted use:** distinct credited prompts among the C/I-labelled sampled candidates ÷ the
   sampling fraction, capped at `nd`. A kind with an unlabelled sampled candidate reads no band
   (`not read`, with the reason); a kind with no candidate reads 0 uses. {#r-weights}
8. **Replies:** an identifier-shaped token of a main-loop reply that names a delivered item is
   a `reply` candidate of that kind (`#r1-1-table`'s "a reply naming one of its items").
   {#r-reply}
9. **Memory files are `out_of_project`** (they live under `~/.claude`), so recall's use reads
   through reply candidates only. Bash edits (`sed -i`, redirects) do not make a read
   `required`; only Edit, Write, MultiEdit and NotebookEdit do. {#r-memory}
10. **Imports:** `refmatrix.scan.is_identifier_shaped` beside `refmatrix.shell_calls`.
    `#r0b-1` says "standard library only apart from shell_calls", but `#r0b-2-rules` names
    `scan.is_identifier_shaped` as the one shared classifier; reusing it wins
    (`feedback_reuse_shared_stoplist`). The import pulls in `refmatrix.store`. {#r-imports}

## RED, then GREEN {#red-green}

- RED at `81631413` (`sc-red.log`): 17 failed, 1 passed. 16 with
  `E   FileNotFoundError: [Errno 2] No such file or directory: '…/scripts/score-injection-blocks.py'`,
  the CLI one with `can't open file '…/score-injection-blocks.py'` (AC-0b.1: "at base the
  script does not exist"). The one pass is the fixture guard
  `test_the_committed_fixture_is_the_builder_output`, which needs no script.
- GREEN `d22f4302` (`sc-green1.log`): 18 passed.
- Three defects found on the real-data run, each with a test first:
  - `e44fb85c` (`sc-red2.log`, 3 failed): `assert 1 == 2 … len({'fe7190cdbb3da184'})` (two
    greps in one Bash line shared one pair id) and `KeyError: 'hooks_before_capture'`;
  - `5a8fc847` (`sc-red3.log`): `assert ('uncovered' == 'no_capture'`;
  - `ca710157` (`sc-red4.log`):
    `assert ('uncovered', 'nowhere') == ('uncovered', 'primer_only')` (a call moved from
    `ignored` skipped the PRIMER split).
- The fixes are `2ac09ea0`, `c57dd9ea` and `2e60f522`. `c57dd9ea` also corrects one RED
  expectation from 2 to 3 no-capture prompts: the fixture's two record-less hook prompts count
  too.

{#red-green-body}

## Mutants {#mutants}

Each mutant is a detached commit off the branch, run on the mini lane on the whole test file
with `--timeout=120`. Every mutant FAILED and none hung. Logs:
`workflow/review-output/sc-mut*-<id>.log`. {#mutants-lead}

| Id | Mutation | Base | Killing test (E line) |
|---|---|---|---|
| M0b-1 | a fetch of a delivered path is `ignored` | `84cbcb6c` | `test_each_class_is_assigned_by_its_rule` (class map differs) + 7 more |
| M0b-2a | dropped checked before delivered | `84cbcb6c` | `test_delivered_outranks_dropped_and_lag_is_counted`: `('avoidable', 0) == ('ignored', 2)` |
| M0b-2b | lag 7+ feeds the rate (`RATE_LAG_MAX` 99) | `84cbcb6c` | `test_lag_7_and_over_feeds_no_rate`: `assert (1 == 0)`; `test_per_kind_rates_on_the_fixture` |
| M0b-3 | plain words become targets | `84cbcb6c` | `test_plain_words_heredocs_and_shell_variables_are_not_targets` |
| M0b-4 | a Read before an Edit is scored | `84cbcb6c` | `test_a_read_before_an_edit_is_required_not_ignored` |
| M0b-5 | an unjoined record is not counted | `84cbcb6c` | `test_unjoined_records_are_counted_in_both_directions`: `(2, 1, 0) == (2, 1, 1)` |
| M0b-6a | the report prints the missed targets | `84cbcb6c` | `test_the_report_holds_counts_only`: `AssertionError: canarypath7f3` |
| M0b-6b | an output dir under a store root is accepted | `84cbcb6c` | `test_an_output_dir_under_a_store_root_is_refused`: `assert 0 == 2` |
| M0b-7 | the grep-then-read check removed (the read is `followed`) | `84cbcb6c` | `test_each_class_is_assigned_by_its_rule` |
| M0b-8 | a grep inside a delivered file is `ignored` | `84cbcb6c` | `test_each_class_is_assigned_by_its_rule` |
| M0b-9 | sampled labels counted unweighted | `84cbcb6c` | `test_a_sampled_kind_weights_its_labels`: `assert 30 == 60.0` |
| M1-1 | `u` divides by all prompts | `84cbcb6c` | `test_per_kind_rates_on_the_fixture`: `assert 0.2 == 0.2222…` |
| M1-2 | the band is read from the point estimate | `84cbcb6c` | `test_band_assignment_follows_the_intervals`: `(2, 'cut') == (7, 'ambiguous')`; `test_every_count_gets_exactly_one_band` |
| M1-3 | row 4 removed, falls through to `cut` | `2ac09ea0` | `test_band_assignment_follows_the_intervals`: `(2, 'cut') == (4, 'ambiguous')`; `test_every_count_gets_exactly_one_band`: `(80, 0, 40, 0) … 2 == 4` |
| MSC-1 | `nowhere_targets` renamed in the summary | `2ac09ea0` | `test_the_summary_format_is_pinned`: key sets differ |
| MSC-2 | `primer_only_share` over `uncovered` | `84cbcb6c` | `test_each_class_is_assigned_by_its_rule`: `0.5 == 0.111…` |
| MSC-3 | the pair id drops the Bash sub-call index | `2ac09ea0` | `test_each_discovery_call_of_a_bash_line_is_its_own_candidate`: `1 == 2` |
| MSC-4 | `hooks_before_capture` never counted | `c57dd9ea` | `test_unjoined_records_are_counted_in_both_directions`: `assert 0 == 1` |
| MSC-5 | no-capture prompts scored as captured | `c57dd9ea` | `test_unjoined_records_are_counted_in_both_directions`: `('uncovered' == 'no_capture'` |
| MSC-6 | a moved call is always `nowhere` | `2e60f522` | `test_a_stale_or_answer_absent_ignored_call_moves_to_uncovered`: `('uncovered', 'nowhere') == ('uncovered', 'primer_only')` |
{#mutants-table}

An earlier M1-3 at `84cbcb6c` changed row 2 together with row 4. `band()` then raised on an
empty row set, so the totality guard killed it, not the fall-through. The `2ac09ea0` version
is the clean fall-through. The round-2 logs also fail
`test_unjoined_records_are_counted_in_both_directions`: that was `2ac09ea0`'s own
`hooks_before_capture` bug (`< first - window`), fixed in `c57dd9ea`. Each mutant also failed
its own named test. {#mutants-notes}

## Verify {#verify}

The verify set is the test file plus the nine repo guards (brief `#hard-rules`). At
`2ac09ea0` (`sc-verify.log`): 1 failed, 390 passed. All nine guards passed; the one failure
was that sha's own `hooks_before_capture` bug, fixed in `c57dd9ea`. The final run, at `ad891287`
(`sc-verify2.log`, mini slot), is 392 passed and 0 failed: the 20 scorer tests and the nine
guards. The commit after it changes only this file. MSC-6 ran at `0f649b7f`
(`sc-mut4-MSC-6.log`): 1 failed, the move test,
`('uncovered', 'nowhere') == ('uncovered', 'primer_only')`. {#verify-body}

## Real-data run (read-only, a copy in the scratchpad, nothing committed) {#real-run}

Inputs, all copied into the session scratchpad: the dev tree's 5 capture day files (4.2 MB),
the 5 main transcripts touched since 2026-11-24 (118 MB), `PRIMER.md`, and `recall-events`
`held_out` rows (0; U1's rate is not on). The run took 1.9 s. At `c57dd9ea`:
- join: records 661, in scope 658, joined 652 (text 646, time only 6), records unjoined 6,
  hooks 929, hooks unjoined 277, all 277 before the first capture record; join rate 0.991.
- window: 329 prompts, 227 with a record, 4 sessions, 18 segments, 5 of them with 20+ prompts.
- classes: `self_found` 451, `followed` 71, `ignored` 137, `avoidable` 47, `uncovered` 1193,
  `unscorable` 827, `required` 20, `prompt_named` 23, `out_of_project` 260, `no_capture` 752.
- primer: `classified` 1899, `primer_only` 15, `nowhere` 1178, `primer_only_share` 0.008,
  `nowhere_targets` 930.

These are unlabelled counts from a partial window: no band is read from them, and they are
not the measurement. Row 14 reads that from the window `#r1-0` defines. {#real-run-body}

## Not built here {#not-here}

Each of these is row 14's (L297 (1)): {#not-here-lead}

- the labelling (`#r0b-5`: the forks, ch-bsd's blind 60 pairs, the hashed labelled fixture);
- the window's reading (`#ac-1-0`, `#ac-1-3`) and AC-0b.7;
- S2-S3;
- reading the regime instants from the daemon log's version lines (`#r0b-6`). The scorer
  splits by the capture's `rmx_version` and by `--instant` flags the caller passes, and
  regimes A and B (no capture) read as the `no-capture` regime.

{#not-here-list}

## Self-audit {#self-audit}

1. **real:** the scorer on a copy of the real capture and transcripts (`#real-run`): exit 0,
   1.9 s, `join_rate=0.991`, `before_capture=277`. Three defects found there, each fixed
   test-first. {#sa-1}
2. **wiring:** every test enters through `main(argv)`.
   `test_the_cli_runs_on_the_committed_fixture` runs the script as a subprocess, the way a
   user does. {#sa-2}
3. **census:** `rg -l 'score-injection-blocks|score_injection_blocks' src scripts tests eval`
   finds only the script and its test; the rest are plans, the brief and the POP. I1.i (not built) is the one consumer, through `summary.json`. The
   scorer imports `shell_calls.calls` and `scan.is_identifier_shaped` unchanged. One sibling
   reader of the same data is not cross-checked: `telemetry.capture_report`, the
   `rmx telemetry` capture line. AC-0b.4's join counts are this script's own. {#sa-3}
4. **bound:** no daemon and no RPC. Two `git` calls, 30 s each (60 s worst case); the rest is
   linear file reads. 1.9 s on 122 MB of input. {#sa-4}
5. **busy:** N/A. The scorer reads files only and never opens a store or the daemon, so a
   busy or down daemon cannot change its output. {#sa-5}
6. **guard:** the store-root guard fires on an ancestor holding `.refmatrix/` (forced on the
   dev tree's `workflow/`, exit 2). Its test builds a real `.refmatrix/`. The tracked-dir guard
   runs on a real `git init` repository, ignored and not, with no patching. {#sa-6}
7. **loud:** these were forced:
   - an output dir under the dev tree: exit 2, stderr
     `refused: … is under a store root (/Users/tholley/claude_tools/refmatrix)`;
   - a missing input: exit 2, stderr `cannot read an input (FileNotFoundError: …)`;
   - garbage bytes and bad JSON: exit 0 with `malformed=2` on the join line (counted, never
     skipped).

   {#sa-7}
8. **handoff:** `#not-here`. Every item is row 14's under L297 (1); none is deferred without
   an owner. {#sa-8}
9. **measure:** the scorer reports numbers; it claims none. `primer_only_share` would read
   high if `uncovered` were inflated. The real-data run found exactly that, from no-capture
   prompts, and fixed it (0.013 to 0.008). {#sa-9}
10. **power:** each RED test failed at base for its stated reason (`#red-green`). Each mutant
    fails its named test, with the E line in `#mutants-table`. The sampled fixture holds 300
    candidates, so a weighting change moves 30 to 60. The rates fixture's content kind is
    dropped on one prompt, so dividing by all prompts misreads 2/9 as 2/10. {#sa-10}
