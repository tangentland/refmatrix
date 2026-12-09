---
gmd: "0.1"
id: task-350-green-summary
title: "Task 35.0 GREEN summary: GMD 0.2 (attributes, sections, views, D7's branch-aware lint)"
tags: [task, feature, green, gmd, plan-35, bookkeeping]
metadata:
  node_type: summary
  kind: feature
  created: 2026-12-08
---

# Task 35.0 GREEN summary {#root}

rel: implements -> [[agent-brief-green-350]]
rel: evidence-for -> [[task-35.0-gmd-0-2#mutants]]
rel: evidence-for -> [[task-35.0-gmd-0-2#d7-acs]]
rel: depends-on -> [[task-350-red-notes]]

Branch `green-350`, code head `500ac0ef` (base `e8897ecf`, red-350's tests merged). Upstream gmd
`0b8b0dc` (branch `green-350` of the gmd clone, fast-forwarded live by the lead): `lint gates: 76
cases pass`. No RED test or gate case was changed. {#lead}

## Upstream {#upstream}

Commits `6e2181f` (slice A: 0.2 parse, schemas, commit refs, `needs-0.2`, `section.py` with
`section|attr|edge get`), `bdc78fd` (slice B: `section set`, `attr set`, `edge set|rm`, the write
contract, the directory lock), `467fb93` (slice C: views, `view render|show`), `968ee40` (D7
`--against`), `0b8b0dc` (schema messages name the kind only). SPEC §1-§5, §3a, §3b, §6a, §6b,
§10a, §11, §14 and PRIMER `#v02` are written. Mirrored into `tools/gmd/` and pinned in
`tools/gmd/UPSTREAM` (5 exact files, 5 localized). {#upstream-body}

## Each AC, its change and its test {#acs}

| AC | change | test (file) |
|---|---|---|
| A1, A9 | `lint.attr_blocks` + `_merge_block`; twin `ingest_gmd.attr_blocks` | `test_attribute_block_is_read_on_an_anchored_heading`, `test_where_an_attribute_block_starts` |
| A2 | `lint._block_issues` (run-on, duplicate, conflict, reserved, anchor-on-attr, no-anchor) | `test_attribute_errors_are_named` |
| A3, G1 | `v02` guards in lint and the bridge | `test_a_0_1_doc_reads_no_attribute_block`, `test_0_1_corpus_reads_unchanged` |
| A4 | `unknown-gmd-version` warning | `test_unknown_gmd_version_warns` |
| A5 | bridge node meta: attributes first, structural keys after | `test_store_meta_carries_attributes_under_its_own_keys` |
| A6, A11, A16 | `scripts/check-gmd-parity.py` `AttrReport` (attr, edge, unread-tail lines) | `tests/test_gmd_anchor_parity.py` |
| A7 | `tools/gmd/UPSTREAM`, `scripts/check-gmd-vendor.py` (pwd home, not `$HOME`) | `test_mirror_matches_its_pin` |
| A8 | `section.py` stdlib, Python 3.9 | `test_toolkit_runs_on_the_system_python` |
| A10 | edge tail parsed whole (`bad-edge-attrs`, `duplicate-edge-attr`, `duplicate-edge`, `bad-edge-weight`) | `test_edge_attributes_are_read_and_checked` |
| A12 | `[[commit:<sha>]]` via `cat-file --batch-check` `^{commit}`; bridge `commit/<full sha>` | `test_commit_targets_resolve_in_git` |
| A13 | `_read_schema_blocks` (strict), `schema-attr`, `schema-edge` | `test_record_schema_is_enforced_per_kind` |
| A14, D2c | `scripts/check-attr-rebuild.py` | `test_a_rebuild_from_the_files_reproduces_the_store`, `test_a_rebuild_names_a_store_file_gone_from_disk` (GREEN's) |
| A15 | `instructions.PRACTICE_EDGE_RE` takes the brace tail (bug-652) | `tests/test_instruction_units.py` |
| B1-B13 | `section.py`: extent, `section get|set`, `attr set`, `edge set|rm`, `DirLock`, the write contract | the B tests in the main file |
| C1-C9 | lint views (`parse_view_params` .. `view_sources`); `view render|show` | the C tests in the main file |
| D7 | `lint.py --against`; `gmd_memdir.py --target`; `scripts/lint-gmd.sh` fetch to `refs/gmd-lint/target` | 6 tests in `tests/test_gmd_lint_requires_version.py` |

{#acs-table}

The rewrite (`scripts/gmd-rewrite-colon-edge-attrs.py`) over the lint scope: 40 colon-form
edge tails in 24 docs; 38 lines rewritten, 2 merged into an existing brace tail
(`task-23.5…:1158`, `task-bug185…:63`), 0 left. {#rewrite}

Site census: the block reader has two sites (lint, the bridge) held equal by the parity gate;
the edge tail has three readers (lint, the bridge, `PRACTICE_EDGE_RE`), all take it, and A16's
`edge-attrs-unread` fails a tail any reader drops; the commit form has two sites in each of
lint and the bridge (`rel:` and prose), all four under `v02`. {#census}

## Runs {#runs}

- `green-350-verify-151bf474` (mini): 3 failed, 115 passed. A7 (`$HOME` redirected by the
  lane), A13 (the message named the allowed `ships-in`), A14 (`clear_tracked_stamps` empties
  `tracked_files`); fixed at `3343236b` and `43b76c75`.
- `green-350-importers-151bf474` (local): 675 passed.
- `green-350-reverify-43b76c75` (mini, main file): 65 passed.
- `green-350-a3-500ac0ef` (mini, main file, with GREEN's A3 case): 66 passed.
- `g350-mut-7-r2` (mini, the 4-file verify set at `43b76c75` plus mutant 7's `section.py` edit):
  1 failed, 118 passed; the failure is `test_mirror_matches_its_pin`, so every other test in
  the set passes at the head.
- Lint gate (`scripts/lint-gmd.sh`, D7 step on): 0 errors, 0 warnings, 2.00 s (1.88 s off).

Lane starts: 10 of 12 (4 runs, 6 queues). {#runs-body}

## Mutation table {#mutation}

62 mutants (the spec has no 20; 7b added by the lead's A3), each a scratch ref `g350-mut-<n>` on `43b76c75` (7b on `500ac0ef`) built with
`git commit-tree` (no branch commit), its killing test's file run on its own ref; logs
`workflow/review-output/g350-mut-<n>.log`, re-runs `-r2`. Every toolkit mutant also fails
`test_mirror_matches_its_pin` (the mirror no longer matches its pin); a verdict counts only the
named killer. {#mutation-lead}

| result | mutants |
|---|---|
| killed by the named test, first run | 2-6, 8-19, 21-33, 35-45, 47, 48, 50-62 |
| killed after a rebuild to the spec's wording (`-r2`) | 1, 34, 46, 49 |
| killed by GREEN's A3 case (`g350-mut-7b-r2`) | 7b |
| equivalent as built (the lead's A3) | 7 |

{#mutation-table}

- **1** first dropped only the parse guard; the merge and `_block_issues` kept theirs. Rebuilt:
  all three unguarded. Killed by A3 and G1.
- **34** first widened only the unjudged list; the judged list still held `dangling-anchor`.
  Rebuilt: both lists. Killed.
- **46** first dropped the guard at the prose site only; the `rel:` site still gave
  `dangling-doc`. Rebuilt: both sites. Killed.
- **49** first skipped the bad line; the completeness check still gave `bad-config`. Rebuilt:
  the line clears the schema ("read as no schema"). Killed.
- **7** (the graph diff covers the span only) is equivalent: the fence gate
  (`section.py` `section_set`, `unclosed-fence` → `Refused`) refuses first, and only an unclosed
  fence changes the parse past the span (a sibling heading is refused by B3; a view marker
  swallows no anchor). Survives on the verify set (`g350-mut-7-r2`); ruled equivalent as built (A3).
- **7b** (A3: the wording's edge half; rels dropped and added narrowed to edges whose line
  lies in the span, anchors as 7) is killed by
  `test_section_set_refuses_an_owner_change_past_the_span` (GREEN's): a `rel:` under an
  unanchored heading after the span takes its owner from the span. `E AssertionError: not
  refused:` (`assert 1 == 0`). {#mutants-notes}

## Self-audit {#self-audit}

```
SA-1 real:     tools/gmd/gmd section get workflow/plans/plan-35-lean-bookkeeping.md#root --max-bytes 300
               -> "gmd section: …:12-49 #root 3296 B sha 6e6f18debef0", rc 0;
               scripts/lint-gmd.sh in the clone -> 0 errors, 0 warnings, the D7 step on
SA-10 power:   tests/test_gmd_attributes_sections_views.py::test_a_rebuild_names_a_store_file_gone_from_disk
               fails on g350-mut-62 (exit 0 kept when a file is gone):
               E AssertionError: check-attr-rebuild: the store names a file that is gone from disk: …/gone.md
SA-8 handoff:  mutant 7 ruled equivalent (A3); A14 scope -> D2c at the merge (A2)
```

{#self-audit-body}

## Spec issues {#spec-issues}

spec issues: (1) A14's scope: `clear_tracked_stamps` deletes `tracked_files`, so the scope is
that table plus the store's GMD doc entities, and stale falls back to the entity `updated_at`
(the lead's A2; D2c at the merge). (2) A store entity whose file is gone is named, counted and
exits 1, never skipped: `test_a_rebuild_names_a_store_file_gone_from_disk` and mutant 62.
(3) The colon-form census found 40 lines (`#rewrite`). (4) Schema messages name the kind, not
the allowed lists (A13's case rejects a message naming `ships-in`). (5) The spec has no
mutant 20. (6) Mutant 7 is equivalent as built (ruled, A3); its edge half is 7b, killed. {#spec-issues-body}

## Fix round (A4, A5: bsd-350) {#fix-round}

rel: evidence-for -> [[bsd-350-500ac0ef#b1]]

Merged master `3639ff84` (`aa12e6ea`: `ingest_gmd.py` keeps master's restructured node loop with
35.0's commit-ref branches re-applied; the brief keeps A3-A5) and red-350b `f7465272`
(`fa7a84c3`). Upstream gmd `8a9514f` (gates 76 pass), mirrored in `8c50e365`. {#fix-round-lead}

- **B1 (BULLSHIT), the class:** `IngestStats.as_dict()` carries every dataclass field (the old
  keys keep their shapes); the GMD pass's `report()` rides as `gmd_report` on the sync result,
  on the `ingest_path` result (daemon op and the CLI's in-process leg, through the store's
  `gmd_reports` side channel) and in a sync refusal's error on the daemon route;
  `cli._say_gmd_report` prints it on `rmx sync` (both legs), `rmx ingest` and the foreground
  watcher, leaving the anchors_removed lines to `_say_anchors_removed` (`e4d00274`,
  `2f911a10`). RED's census: see `#fix-round-runs`.
- **B2 / bug-673:** `lint.store_owners` (twin of `parse_gmd`'s walk) keys the graph diff and
  `edge rm`'s own drop; parity's `[owner-parity]` compares it with the ingester on every doc
  (8340 `rel:` lines, 0 splits); `--lint` is test-only and the summary names the lint compared.
  GREEN's `test_section_set_keys_edges_on_the_store_owner` (A3 re-judged: applies unnamed;
  bsd-350's probe; a renumber past the span) and `test_parity_gate_compares_edge_owners`.
- **bug-674:** the rebuild check keys scope, stale rule, rebuild and comparison by partition;
  `test_a_rebuild_compares_each_partition_on_its_own`. On a copy of the dev snapshot
  (`.venv-eval`, read-only copy): `rebuild-parity: 27426 nodes compared, 39 stale files
  skipped, 52 files gone, 1325 difference(s)`, exit 1, 52 min; 0 `differ` (bsd-350's cross-
  partition ones are gone); 1208 rebuild-only nodes in `refmatrix` (326 at littlebig clone
  paths, 882 in dev-tree docs, most in `workflow/finished/` task files), 107 store-only, 10
  memory nodes not in the store: store drift for its own rows.
- **bug-675:** a refused file is named with its refusal, counted, exit 1;
  `test_a_rebuild_names_a_file_the_bridge_refuses`.
- **bug-676:** the candidate write loops on the count and an `OSError` is the named refusal;
  `test_a_candidate_write_is_whole_or_a_named_refusal` (short write by `RLIMIT_FSIZE` in the
  child, nothing patched; a read-only directory). {#fix-round-body}

### Fix-round runs {#fix-round-runs}

rel: depends-on -> [[task-350b-red-notes#spec-issues]]

- `green-350-fix-e4d00274` (mini, main + parity files): 1 failed, 111 passed: RED's census
  collected no counter, because master's `cancelled_unstarted: list[Path]` had no sample
  (RED's spec issue 4, `ab98f3fa`).
- `green-350-touched-e4d00274` (local, the touched files' tests, 9 files): 1 failed, 673
  passed: `test_m1_foreground_watch_prints_anchors_removed` (the watcher lost its
  anchors_removed line); fixed at `2f911a10`, `green-350-anchors-2f911a10`: 46 passed.
- `green-350-final-779d926a` (mini): 2 failed, 137 passed: `skipped_non_gmd` (sync) and
  `links_cleared`, RED's table stale after master's 33.1 (RED's spec issue 5, amended at
  `60e2102a`).
- `green-350-final-touched-779d926a` (local, the 9 touched files): 674 passed.
- `green-350-final-66a55566` (mini, main + parity files with red-350b `8e49b9a5`): **139
  passed** (27 census counter cases collected, B2's 2 cases, GREEN's tests).

Lane starts: 10 of 12. {#fix-round-runs-body}

## Round 3 (A6: 350-B1 pass 2) {#round-3}

rel: evidence-for -> [[bsd-350-500ac0ef#pass-2-b1]]
rel: depends-on -> [[task-350c-red-notes#e-table]]

Merged red-350c `0b99edd0` (`872f2b06`). The fix (`2de56605`): `IngestStats.log_tokens(skip)`
writes every nonzero field as ` <name>=<n>` (a container's length), so a counter added later is
on the line too; `_sync_paths` appends it to its `sync.log` line, the one surface the daemon's
watch flush and the edit hook's async flush write, skipping the fields the line already says in
its own tokens (`anchors_removed`, `anchors_removed_names`, `memory_ownership_refused`,
`cancelled_unstarted`). Census of the GMD pass's routes with no terminal: the two flushes and
`rmx sync --since` from the git hooks (stdout to `/dev/null`) all run `_sync_paths`, so all
three carry the tokens; the detached `ingest-gmd` and `ingest_path` jobs keep the report in the
job's result (`ingest_gmd_status`). D1, D2, R1, X6 are pinned by red-350c's tests. {#round-3-body}

- `green-350-r3-2de56605` (mini; the main, edit-keeps-anchors and parity files): 190 passed.
- `green-350-r3-touched-2de56605` (local; the other 8 touched files' tests): 628 passed.

Lane starts: 12 of 13.
