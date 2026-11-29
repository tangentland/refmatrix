---
gmd: "0.1"
id: impl-task-31-1-type-refusal
title: "31.1 R1-R5 GREEN: a list frontmatter id or title is refused per file by lint and ingest alike, named on every route (bug-244, bug-255, bug-258)"
tags: [implementation-summary, plan-31, task-31.1, bug-244, bug-255, bug-258, gmd, frontmatter, sync, lint]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-29
---

# 31.1 R1-R5 GREEN: frontmatter type refusal {#root}

rel: implements -> [[task-31.1-frontmatter-type-refusal#acceptance]]
rel: implements -> [[task-31.1-frontmatter-type-refusal#r2-sync-order]]
rel: depends-on -> [[agent-brief-green-311]]
rel: depends-on -> [[311-red-notes]]
rel: related-to -> [[impl-task-31-1-r6-anchor-keep]]

green-311, clone `/Volumes/littlebig/refmatrix-green-311`, branch `task-31.1-type-refusal`, cut
from master `6e48f83f`; RED `7e0eeb11` (tests `ab64c57e`) merged first. GREEN wrote no test and
edited none of RED's. RED's eight traps are contracts as written (L342). {#lead}

## Orientation findings {#orient}

- `rmx-master memory recall "frontmatter list id title refused skipped"` returned nothing on
  this mechanism (top hits: `impression_bsd_unread_diagnostic_field`,
  `project_sync_mtime_gate_strands_docs`). The second is the mtime-gate class `#r2-sync-order`
  step 3 relies on: an unstamped file reaches `_sync_one` again, so a refusal repeats.
- bug-244 (ingest side), bug-255 (lint side) and bug-258 (the dropped skip) read as the spec
  states them. The `silent-failure` family (41 rows) has no sibling on `skipped_unparseable`;
  the nearest shape is 26.2's per-path refusal (`memory_ownership_errors`), whose readers this
  task routes through one accessor.
- Census of the code: `parse_gmd`'s six callers and the five `memory_ownership_errors` readers
  are where the spec's `#census-result` puts them (by symbol at `6e48f83f`). One reader the
  census does not list: `rmx watch` (the foreground watcher's `on_batch`) printed no refusal
  of either kind; see [[#incidental]].

## What changed {#changes}

- **R1** (`src/refmatrix/ingest_gmd.py`). `class GmdFrontmatterError(ValueError)`;
  `FRONTMATTER_STRING_KEYS = ("id", "title")`; `frontmatter_type_refusal(fm: dict) -> str |
  None` (the one rule text: a non-empty list); `frontmatter_refusal(path: Path) -> str | None`
  (`"<Class>: <message>"`: non-UTF-8, unreadable, or the type rule). `parse_gmd` raises
  `GmdFrontmatterError` after `_parse_frontmatter` and before the `gmd`-key test, so strict,
  lenient and `memory_ids` parses and a plain file all refuse; a non-UTF-8 file still raises
  `UnicodeDecodeError` from `read_text` first (trap: non-UTF-8). The message:
  ``frontmatter `id` must be a string, got a list: ['a', 'b']``.
- **R2, ingest** (`ingest.py`, `daemon.py`, `cli.py`). `_ingest_markdown_gmd` puts
  `st.skipped_unparseable` on the store as `gmd_files_skipped` (`[path, error]`) with
  `gmd_files_covered` (the files the pass was given); `_op_ingest_path` and `cli._ingest`'s
  in-process leg reset both and return them. `gmd_pass_failure_message(result, path)` returns,
  when no pass failed and files were skipped: `GMD pass skipped N markdown file(s) under <path>:
  <path>: <error> | …; the other M were GMD-parsed. Fix the file(s) and re-run.` The CLI raises
  it as its one `Error:` line (exit 1); `ingest_path_start`'s job records it as its top-level
  `error` through the existing `failure=` hook.
- **R2, sync** (`sync.py`). `_sync_one(s, ap, project_root, gmd_paths, gmd_refused) -> str`
  asks `frontmatter_refusal(ap)` for a GMD file BEFORE `purge_legacy_relpath_doc`; a refused
  path returns `refused`: not purged, not on `gmd_paths`, never in `touched_existing`, so never
  stamped. After the batch call, each `skipped_unparseable` path is added to `gmd_refused` and
  kept out of `touched_existing` (step 2). The report gains `gmd_refused`, the sync log line
  `gmd_refused=N`. `sync_refusals(report) -> list[list[str]]` is the one accessor (both kinds);
  `flush_queue`'s re-enqueue, `raise_if_refused`, the watch flush and the async flush read it,
  and `rmx sync`'s in-process tail passes both keys. `refusal_summary` keeps its wording and
  folds whitespace in each error. `raise_if_refused` raises `SyncRefusedError(ValueError)`
  (`#risk-class`: the old `MemoryOwnershipError` named the wrong cause); `rmx sync`'s CLI
  boundary catches both classes.
- **The watch flush line** (`daemon.py`). On a refusal the flush logs ONE line,
  `watch flush failed: <summary> [watch flush: paths=… +… ~… -…]`, instead of the counts line
  followed by the failure line: AC-4's daemon test reads the first new `watch flush` line and
  needs it to say the flush failed (its RED E line was the counts line). A clean flush logs the
  counts line as before.
- **R3** (`tools/gmd/lint.py`). `frontmatter_type_issues(path, fm) -> list[Issue]`: one
  `bad-frontmatter-type` error on line 1 per non-empty list `id`, `title`, or `name` when there
  is no truthy `id`. `Doc.type_refused` keeps the doc out of the id table (`main._ingest`), so
  `key in docs` never sees a list. The doc keeps its raw `doc_id`: with the exclusion removed
  (mutation 11) the traceback returns, which is the RED contract for that row.
- **R5** (`scripts/check-gmd-parity.py`). `scan(..., frontmatter=None)` asks `parse_gmd` for
  EVERY file before the not-GMD skip, reads the lint's refusal from `lint.parse_doc`'s issues
  only (trap: AC-10 (ii)'s double), and on a split appends `(path, "lint only" | "ingester
  only", message)`; both refusing adds nothing. `main` prints
  `[frontmatter-parity] <side>: …` and counts the splits in its summary line;
  `find_divergences` (no list) turns a split into a failure, so it is never silent. One
  exception, added after the first verify run: a memory dir's `MEMORY.md` is not asked (the
  bridge skips `MEMORY_INDEX_FILES` before its parse, so the ingester has no verdict on it) and
  keeps the pre-31.1 path; asking it failed
  `tests/test_bug179_anchor_parity.py::test_m5_memory_files_are_parsed_the_way_the_bridge_parses_them`
  (`AssertionError: ['MEMORY.md', 'feedback_fx_rule.md', …]`: the spy saw a parse the bridge
  never makes).
- **Docs and registries.** `docs/gmd/SPEC.md` §2 and `docs/INTEGRATION.md` (one paragraph
  each); three `workflow/test_mock_registry.md` rows (R4's script, AC-5's parser double, AC-10
  (ii)'s lint double), ids the lead's.

## Upstream lint (R3 `#r3-upstream`, L342) {#upstream}

- The patch `workflow/review-output/31.1-upstream-lint.patch` (against upstream `3e6a8e7`):
  `lint.py`, `scripts/test-lint-gates.py` (seven `FRONTMATTER_CASES`: five must-fail, each
  checked for exit 1, one line-1 error naming the key and no traceback; two empty-value cases
  clean) and `SPEC.md` §2. In a scratch clone of upstream: new lint + new cases `46 cases
  pass`; the `3e6a8e7` lint + new cases `5 of 46 FAILED` (the five list cases).
- The lead applied it as upstream **`a541248`** ("feat(lint): a list frontmatter id/title is
  a bad-frontmatter-type error (refmatrix 31.1 R3)") and synced every lane slot's upstream
  checkout to it (mini rmxtest1-2, local rmxtest1-6: `a541248`, read by `git log`).
- **Re-vendor:** `git show a541248:lint.py` hashes `3c38a45aff2f…`, the same blob as this
  branch's `tools/gmd/lint.py`, so the re-vendor changes no byte; `docs/gmd/SPEC.md` differs
  from `a541248:SPEC.md` only in its `id:` line (bug-179 AC-8 parity, both checked by `diff`).


## Per AC {#per-ac}

All in `tests/test_gmd_frontmatter_refusal.py` unless named. First GREEN run:
`311-green-r1.log` (mini, `7f86067a`): **172 passed, 1 failed** (RED's five files); the one is
AC-7's upstream case, which passes only once the lead commits the upstream patch
([[#upstream]]).

| AC | where | result at `7f86067a` |
|---|---|---|
| AC-1 | `parse_gmd` + `frontmatter_type_refusal` | 18 refusal rows and 42 characterization rows pass |
| AC-2 | the two existing guards (`ingest_gmd.py` pass 1, `_parse_memory_walk`) catch the raise | 8 pass (docs strict/lenient, as-memory, plan-refresh x list id/title) |
| AC-3 | `_ingest_markdown_gmd` -> store -> `_op_ingest_path` / `cli._ingest` -> `gmd_pass_failure_message` | op result, `rmx ingest` both routes, job record: pass |
| AC-4 | `_sync_one` pre-check, `gmd_refused`, `sync_refusals`, `SyncRefusedError`, watch/async lines | `flush_queue` x2 + fix, `rmx sync` x2 + fix, the watching daemon: pass (list title, non-UTF-8) |
| AC-5 | the pre-check (non-UTF-8) and step 2 (`skipped_unparseable` -> `gmd_refused`, not touched) | the non-UTF-8 legs of AC-3/AC-4 and the patched-parser leg: pass |
| AC-6 | (RED's re-point) | `tests/test_bug241_r2_l112.py`, `tests/test_bug241_r3_l114.py`: 13 pass; the old-`BAD_MD` record is [[#ac6]] |
| AC-7 | `lint.frontmatter_type_issues`, `Doc.type_refused` | 7 lint cases pass; the upstream case: [[#upstream]] |
| AC-8 | measurement | [[#r0]] |
| AC-9 | both rules | 20 shapes pass |
| AC-10 | `check-gmd-parity.scan(frontmatter=…)` | (i) 2, (ii) 2, (iii) 1 pass |


## AC-8 / R0: re-measured at base {#r0}

R0's three scripts ran on a `git archive` of base `6e48f83f` (src, tools, the census dir), dev
`.venv-eval`, throwaway stores under `/tmp`; logs `workflow/review-output/311-green-r0-*.log`.

- **Census (AC-8):** zero in every list and empty column. Eight repos: 1,767 markdown files
  (refmatrix 1,089, up from 786), 1,689 with frontmatter, 0 unreadable; 26 memory dirs (21
  non-empty, 1,102 files, 1,075 with frontmatter), 0 unreadable, `nested_id` 1 (the known
  out-of-scope file). No live-store consequence, as the spec says; no stop.
- **Probe A at base** reproduces `#baseline-raise-table`: every list row raises `TypeError` in
  the batch (`ingest_gmd.py:1676` / `:1482` / `:1036` at this base); the lint crashes on a list
  id and passes a list title. **At GREEN** (`7f86067a`): every list row raises
  `GmdFrontmatterError` at the parse, the batch completes with `unparseable=1` and the good doc
  present, `plan_memory_refresh` passes, and the lint exits 1 with one error per list row.
- **Probe B**: the eleven other shapes unchanged base vs GREEN (non-UTF-8 lands in
  `skipped_unparseable`); only the cited line of the `RMX_INGEST_NODE_YIELD_EVERY=x` raise moved
  (`#risk-knob`, not fixed here).

## AC-6: the old `BAD_MD` versions at GREEN {#ac6}

The spec expected the pre-RED versions of the four S2/M2 tests (the real `BAD_MD` list `id:`
input) to FAIL at GREEN. **They pass**, and the reason is the record's point:

- `311-green-ac6-oldbadmd.log` (mini, scratch `9e4194df` = GREEN `7f86067a` with the two test
  files from `6e48f83f`): **13 passed**. The old predicates are also met by the new skip
  report: the op test asks for ANY int field whose key holds `gmd` to be > 0 (now
  `gmd_files_covered` = 4, while `gmd_pass_failed` is 0); the CLI test asks for exit != 0 and an
  `Error:` line mentioning `gmd` (now the skip sentence); M2 asks for `gmd` in the job's
  reports. So the old input no longer makes the pass fail (AC-3 pins `gmd_pass_failed == 0` on
  the same file), and the old tests no longer test the failed-pass chain at all.
- Proof that they are blind and the re-point was needed: a scratch mutant that stops counting a
  failed pass (`_ingest_markdown_gmd`'s `except`: `gmd_pass_failures += 0`).
  `311-green-ac6-blind-old.log` (old tests, `a09cba90`): **13 passed**, the mutant unseen.
  `311-green-ac6-blind-repointed.log` (RED's re-pointed tests, `fae14b3d`): **5 failed, 8
  passed**, all five ids (`a GMD pass that raised is not counted in the op result: {…
  'gmd_pass_failed': 0 …}`).

For the lead: the AC-6 wording ("the old versions fail at GREEN") does not hold; what holds is
that they go blind. Not a code change; a spec-text discrepancy, flagged, not patched.


## Verify set {#verify}

Every run on a committed sha in a lane slot; tallies read from the logs.

| log | lane | sha | files | tally |
|---|---|---|---|---|
| `311-green-r1.log` | mini rmxtest2 | `7f86067a` | RED's five files | 172 passed, 1 failed (AC-7 upstream, pending `a541248` then) |
| `311-green-verify.log` | local rmxtest4 | `7f86067a` | 84 files: every test importing `ingest_gmd`, `sync`, `ingest`, the lint, the parity script or `gmd_gate_tree`, and the nine repo guards | 2036 passed, 11 failed |
| `311-green-final.log` | mini rmxtest1 | `b667a6df` (final code) | RED's three files, the three GMD-gate files, the nine guards | **570 passed, 8 failed** |
| `311-green-merged.log` | mini rmxtest1 | `a3c00f62` (master `65da0197` merged by `scripts/merge-master.sh`; one `bug_registry.md` row conflict, both sides kept in id order) | the same set, `test_ac8_spec_differs_from_upstream_only_in_its_id_line` and `test_ac8_spec_carries_the_two_rule_lines_upstream_and_here` included | **570 passed, 8 failed**: the same 8 bug-297 (b) cases; both `test_ac8_spec_*` pass |
| `RMX_DEV_PYTHON=… ./scripts/lint-gmd.sh` | clone | merged tree | the repo gate | exit 0: `0 errors, 0 warnings`, parity `0 frontmatter-type split(s)`, ledger 0 findings |

The 11 at `7f86067a`, by E line:
- **Fixed in `b667a6df`:** `test_m5_memory_files_are_parsed_the_way_the_bridge_parses_them`
  (my parity change asked `parse_gmd` about `MEMORY.md`; see [[#changes]]), and the two
  `test_ac8_*` upstream-parity cases (`tools/gmd/lint.py (3c38a45aff) matches no committed
  upstream lint.py`; the SPEC line diff), which needed upstream `a541248` and the slot sync. All
  three pass in `311-green-final.log`, as does AC-7's upstream case.
- **bug-297 (b), not this change (8 in the final run):** `test_ac5_real_corpus_…`,
  `test_bug254_…`, both `test_ac5b_…`, `test_ac6_…` (`bug-254: the gate's resolver finds no
  memory dir for <slot run dir>`), `test_the_repo_scope_is_clean_under_the_stricter_gate`
  and `test_an_empty_own_slug_memory_dir_falls_back_through_the_real_script` (`in-scope GMD
  errors: … [dangling-doc]` on memory ids): the same seven, same E lines, fail in
  `full-0880.log` (rmxtest7, `902d4649`) and `local-macports-path.log` (rmxtest4). The eighth,
  `test_the_repo_gate_reports_zero_warnings` (31.4, after 0.88.0), fails by the same mechanism
  (`memory dir: None`, `1409 errors, 0 warnings`, every one a memory-id `dangling-doc`): a
  devtree-tier test a lane slot cannot pass (bug-297 (b)). The clone's own repo gate, with its
  memory dir, is clean (the row above).


## Mutations {#mutations}

On `7f86067a`; the five whose killing tests run the parity script (3, 10, 13, 14, own-2) were
rebuilt and re-run on the final `b667a6df` after its `check-gmd-parity.py` change, with the
same tallies (`aee32fae`, `b846d4f3`, `b2315a8e`, `ca523004`, `f41e872b`; the logs of that
re-run replace the first ones). `src/` and `tools/` are byte-identical between the two shas. One site per
scratch commit built by git plumbing from the head's blobs (`scratch-311-<name>` branches; the
working tree was never edited, so the restore `git checkout -- src/ tools/` was a no-op, run in
its own command, and `__pycache__` was cleared after the batch). Each ran on the mini lane, on
the killing tests of RED's table only. Logs `workflow/review-output/311-green-mut-<name>.log`.
Every one failed for its named reason; none hung.

| # | mutation | sha | tally | first E line |
|---|---|---|---|---|
| 1 | drop the `id` half (`FRONTMATTER_STRING_KEYS = ("title",)`) | `77df2d11` | 16 failed, 30 passed | `DID NOT RAISE` (AC-1 list-id) |
| 2 | drop the `title` half | `3446e3bf` | 17 failed, 31 passed | `DID NOT RAISE` (AC-1 list-title; AC-4 list-title) |
| 3 | the check after the `gmd`-key test | `fac70033` | 5 failed, 35 passed | `DID NOT RAISE` (plain-list-*-strict, AC-9 plain, AC-10 (i) plain) |
| 4 | `_ingest_markdown_gmd` records no skips | `f43c9842` | 8 failed | op result lacks `gmd_files_skipped` (both CLI routes, job record) |
| 5 | the op drops `gmd_files_skipped` | `6efbb8da` | 5 failed, 2 passed | op result lacks it; the two in-process CLI legs stay green |
| 6 | `_sync_paths` leaves `gmd_refused` empty | `f7eb0633` | 5 failed | `flush 1: gmd_refused does not name …/docs/a.md: []` |
| 7 | the accessor returns `memory_ownership_errors` only | `73240515` | 4 failed | `raise_if_refused`: `DID NOT RAISE` |
| 8 | the R4 fixture stops patching | `8a01ab43` | 5 failed | all five S2/M2 ids: `the op result does not carry the patched pass's error` |
| 9 | refuse an empty `id:` | `a80b20f8` | 8 failed, 54 passed | AC-1 empty-id/empty-list-id rows: `GmdFrontmatterError … got a list: []`; AC-9 |
| 10 | the lint checks `id` only | `3430476a` | 6 failed, 23 passed | AC-7 list-title: `expected one bad-frontmatter-type issue: []`; AC-9; AC-10 (i) |
| 11 | the lint adds the refused doc to its id table | `e6f36569` | 3 failed, 4 passed | `the lint crashed:` (list-id x2, list-name-no-id) |
| 12 | the lint errors on an empty `title:` | `6037466f` | 2 failed, 25 passed | `an empty value is absent, not an error` |
| 13 | `scan()` compares only lint-GMD files | `af722902` | 1 failed, 1 passed | AC-10 (ii) plain-list-id: no `[frontmatter-parity]` line |
| 14 | `scan()` reports nothing on a split | `5f52d932` | 2 failed | AC-10 (ii) both cases |
| 15 | the refusal asked after the guard's purge | `7f42ba43` | 4 failed | `the refused doc's rows changed (ids incl. the relpath row): {… 'docs/a.md': 32} -> {…}` |
| 16 | a refused path counted as touched | `6132c239` | 4 failed | `the refused file's mtime was stamped` |
| 17 | `flush_queue` requeues ownership refusals only | `d5f8e2da` | 2 failed | `after flush 1 the queue must hold exactly the refused file: []` |
| 18 | step 2 dropped (the whole loop) | `d3a92a8c` | 1 failed | `the path the GMD pass skipped is not in gmd_refused` |
| 18b | step 2's half: the skipped path stays touched | `67e9a38d` | 1 failed | `flush 1: the skipped path was stamped` |
| own-1 | the message omits the value | `1be9598c` | 18 failed | `the refusal does not name the key `id` and its value` |
| own-2 | the parity finding names the wrong side | `429c0e49` | 2 failed | no `'ingester only'` line |
| own-3 | the ingest sentence miscounts the rest | `e82e3449` | 4 failed | the `Error:` line lacks `the other 3 were GMD-parsed` |


## Incidental {#incidental}

- **bug-382** (`workflow/bug_registry.md`, `silent-failure`, Guard `prose-only`): `rmx watch`
  (the foreground watcher's `on_batch`) printed nothing for a path the sync refused per path,
  26.2's ownership refusals included. Fixed here through `sync_refusals`: one `Error: watch
  flush failed: …` line on stderr, the watcher keeps running. **No RED test drives it**: named
  for ch-test-engineer (the extend target is the AC-4 daemon test's file or
  `tests/test_sync_fails_loudly_r1.py`). A second `prose-only` row in the family opens a guard
  task, per the registry rule.
- **Registry status rows** for bug-244, bug-255 and bug-258 are left for the lead at merge: a
  fix sha must be reachable from `master` before it is recorded as fixed.


## Self-audit {#self-audit}

Against the ch-bsd self-audit questions (SA-1..SA-10).

- **SA-1 ran it for real.** R0's probes ran base and GREEN code on throwaway stores; ad-hoc
  probes of `flush_queue` x2 (the relpath row kept at id 23, `touched` 1 then 0, requeued 1
  both times) and of `ingest_path` (the skip sentence, `d00..d02` with anchors) before any lane
  run. The census read the real fleet repos and memory dirs, read-only.
- **SA-2 through the entry point.** RED's tests drive `rmx ingest` (both routes), the verb's job
  record, `rmx sync -f`, a watching daemon, the async-flush op, the lint CLI and the parity
  script. `rmx watch` is the one route changed without a test (bug-382, flagged).
- **SA-3 census of callers and siblings.** Every reader of `memory_ownership_errors` now goes
  through `sync_refusals` except `cli._ingest`'s ingest-route check, which reads the ingest op's
  own refusal list (not a sync report). `parse_gmd`'s other callers: `prestage_hashes` counts a
  raise as `skipped` (unchanged), `_gmd_route_pending` returns False on any raise (unchanged;
  the mtime gate still sends an edited refused file to `_sync_one`, which refuses it),
  `check-rel-landing.py` lists parse failures (unchanged). The sibling condition in
  `_sync_paths`' touched filter was extended for step 2 beside the L322 refusals it already held.
- **SA-4 bounded.** `frontmatter_refusal` is one file read per GMD path in the sync batch,
  which `_sync_one`'s 512-byte sniff already opens; no new wait.
- **SA-5 busy is not absent.** Not touched: no daemon-state classification changed.
- **SA-6 the guard can fire.** Mutations 13/14 and own-2 show the parity check fails on the
  AC-10 (ii) double; mutation 11 shows the lint's id-table exclusion is load-bearing.
- **SA-7 failures are loud.** A refused or skipped GMD file now reaches every route that
  carries edits: `rmx ingest` (`Error:`, exit 1), the job record, `rmx sync` (`Error:`,
  exit 1), the watch and async records, `rmx daemon status`, `rmx watch` (stderr). Every skip
  is counted and named (`gmd_files_skipped`, `gmd_refused`, `gmd_refused=N` on the sync log).
- **SA-8 nothing handed off on paper.** Handed off with an owner: bug-382's test
  (ch-test-engineer), the AC-6 wording (the lead / alignment), the registry status rows (the
  lead at merge), the lane-slot upstream sync ([[#upstream]]).
- **SA-9 the number measures the claim.** The `the other M were GMD-parsed` count is files
  given to the pass minus files it skipped (not `st.docs`, whose meaning on a resumed or
  hash-skipped doc this task did not measure); own-3 pins it.
- **SA-10 the test can fail for the reason it names.** Every mutation's first E line above is
  the row's named reason. AC-6's old tests were shown NOT to fail (see [[#ac6]]): a test that
  cannot fail for its reason is reported, not counted.

**Discrepancies surfaced, not patched:** (1) AC-6's "old versions fail" (see [[#ac6]]);
(2) R3 says a refused doc is "keyed by its filename stem"; the lint keeps the raw `doc_id` on
the refused `Doc` (it reaches no table, and its doc-level checks do not read it) so that RED's
mutation 11 is killable as contracted; (3) the watch flush's log shape changed from two lines
to one on a refusal ([[#changes]]), which RED's AC-4 daemon test requires.


## Fold of bsd-311 r1 (ruling L349) {#fold}

bsd-311 r1: 1 BULLSHIT, 1 GATE, 0 SKETCHY, 2 MEH. M1 and M2 went to bug rows that 31.6's entry
owns. red-311 wrote the B1 and G1 tests on `task-31.1-fold-red` (`f61fe7a1`, from `11ce527c`),
and GREEN merged it as `afe8ab0f`. {#fold-lead}

- **B1, a file `rmx ingest` refused is stamped, so later syncs skip it.** The code+docs
  route's markdown semantic pass stamps the file's mtime. At the sync mtime gate,
  `_gmd_route_pending` called `parse_gmd`, which raises `GmdFrontmatterError` on such a file,
  and a bare `except` returned False ("not pending"). Every later sync then counted the file
  `skipped_unchanged`. **Fix (`cbda415e`):** a parse that raises is pending, so `_sync_one`
  reaches its pre-check and refuses the file, named, on every sync. Any other parse failure
  reaches the GMD pass, whose guard names the file in `gmd_refused`. No error is read as
  "unchanged". A store error from the hash lookup is no longer caught and propagates.
- **One site, not two.** My first fold (`ea9242ef`) put an explicit `frontmatter_refusal`
  check before an `except` that returned True. Each of those two checks catches the B1 input
  on its own, so the lead's two mutants ("revert the pending rule", "restore the bare except")
  would each have been masked by the other. `cbda415e` keeps one rule at one site. It covers
  the same inputs, because `parse_gmd` raises on exactly `frontmatter_refusal`'s reasons. The
  two mutants are then the same edit (`except: return False`), shown in [[#fold-mutants]].
- **G1 (bug-382's test).** red-311's
  `test_ac4_rmx_watch_prints_each_refusal_and_keeps_watching` drives `rmx watch`; the code it
  tests is unchanged from `11ce527c`.

**Verify** (`311-green-fold-verify.log`, mini, `cbda415e`): **755 passed, 0 failed**. It
covered 25 files: RED's files including both fold tests, every test that imports `sync`, and
the nine repo guards. The repo gate (`lint-gmd.sh`) exits 0. {#fold-verify}

**Mutants** (scratch commits built by git plumbing; the working tree was never edited): {#fold-mutants}

| mutant | sha | killing test | tally | E line |
|---|---|---|---|---|
| revert the pending rule = restore the bare `except` (`except Exception: return False`) | `2138899f` | `test_ac4_a_file_rmx_ingest_refused_is_refused_again_by_every_sync_route` | 2 failed (`list-id`, `list-title`) | `rmx sync -f (unchanged since the refused ingest): rmx sync exited 0 over a refused file` |
| `rmx watch` echo off (`if refused and False:`, bsd's G1 shape) | `cb0f5348` | `test_ac4_rmx_watch_prints_each_refusal_and_keeps_watching` | 1 failed | ``rmx watch` printed 0 refusal line(s) naming …/docs/a.md, wanted 1`` |

