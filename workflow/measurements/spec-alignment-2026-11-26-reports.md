---
gmd: "0.1"
id: spec-alignment-2026-11-26-reports
title: "Spec alignment 2026-11-26: the agents' reports, verbatim (rows 5, 6-8, 14-16)"
tags: [measurement, spec-freshness, alignment, raw-report]
metadata:
  node_type: measurement
  created: 2026-11-26
---

# Spec alignment reports, verbatim {#root}

rel: evidence-for -> [[spec-alignment-2026-11-26]]

The alignment agents returned these reports as text; the lead persisted them whole so the spec amenders work from the evidence tables, not from the summary in [[spec-alignment-2026-11-26]]. Headings inside each report are set in bold. {#purpose}

## Row 5: align-row5 (31.3, 31.4, 31.1, 31.6), at `6aae8a2a` {#row-5}

align-row5 report: all four row-5 specs (31.3, 31.4, 31.1, 31.6) are **amend**; none needs a re-spec and nothing they ask for has been built since.

Checked at master `6aae8a2a`, read-only. I ran no tests and opened no store. Two read-only runs produced the counts below: `ledger_census.py` and `python3 -B tools/gmd/lint.py` over the gate's scope.

**What holds across all four**

- **Unchanged files.** `ingest_gmd.py`, `sync.py`, `ingest.py`, `tools/gmd/*` and `scripts/check-gmd-parity.py` have 0 commits since the specs' base `f3a508f`. Every line the specs cite in them holds exactly. Upstream `~/claude_tools/gmd/lint.py` is byte-identical to the vendored copy (last upstream commit `efb514a`, 2026-11-09).
- **Plan-32 touched none of them.** No I1 or H1 merge edits those files. The in-flight clones (I1.c, I1.d, H1.c1, U1, PD) do not either; U1 edits `store.py` and PD edits `handoff.py`.
- **How they are run changed.**
  - L165 and L244 (Q72 = b): no further spec round, one ch-bsd pass on a large change, the verify set and never a branch full suite.
  - L244 (Q74 = a): 31.3 and 31.4 keep their mutation rows.
  - L277 (2): RED runs a mutation pass before GREEN.
  - L192, L197 and `tests/tiering.py`: a test file that reads the real home is `devtree` tier and runs only in the owning tree (the merge gate, `scripts/ptest.py:731`, which also runs `lint-gmd.sh`).
  - The proportionality review rows for these four say "covered by rule": no rewrite.
- **Size.** None of the specs states small or large. 31.1 and 31.6 are large (ingest, store, sync). 31.3 and 31.4 touch no `src/`; that call is yours.

**31.3 ledger anchor guard: amend**

| Anchor | Status | Evidence | Amendment |
|---|---|---|---|
| `#baseline-table` | moved | Census today: 18 ledger docs (`IMPRESSIONS.md` plus 17 archives, all tagged `ledger-archive`), 332 dated bullets, 332 ok, none=0. `IMPRESSIONS.md` is 50 lines, 30 dated, 0 undated. The former-anchors list is now `workflow/bullshit/IMPRESSION_ANCHORS.md` (id `bsd-impression-anchors`, B1 F7 `0cb5a33c`) | recount at the task's base; drop "42 undated in IMPRESSIONS.md" |
| `#r1` | holds | `ID_RE` at `tools/gmd/lint.py:71`, `strip_inline_code` at `:98`; no doc in `workflow/` or `docs/` carries the tag; the register is correctly not selected | none |
| `#r2` | holds | wrapper still has two steps and a worst-of-two exit (`scripts/lint-gmd.sh:86-93`) | none |
| `#r3` | holds | — | none |
| `#r4` | moved | `\[\[orchestration#reports]]` is one paragraph with no numbered steps; "each ending in exactly one `{#id}`" is gone (`ORCHESTRATION.md:168-178`) | add after "copy any new IMPRESSIONS bullet whole": "(each ends in exactly one `{#id}`; the lint gate below checks it)" |
| `#r5` | done (steps 1-2) | D7 applied 2026-11-15 (decisions ledger); all 15 ids are present today (3+2+3+2+2+3) | re-record the census at the task's base; step 3's test is `devtree` tier, so it runs in the dev tree, not on a lane |
| `#r6` | holds, one site moved | the three helpers are still hand-built (`test_bug179_anchor_parity.py:544`, `test_bug216_rev4.py:286`, `test_bug216_scope_parity.py:45`). They now root under `rmx_sandbox.short_root(prefix)`, and `tests/test_tmp_root_census.py` fails a `/tmp` `mkdtemp` (T0.2 `78489af0`, after the spec merge) | "a root under `rmx_sandbox.short_root`"; the dev interpreter is the `.venv-eval` symlink or `RMX_DEV_PYTHON` (`lint-gmd.sh:27`) |
| `#r6-bypass`, `#ac-10` | conflicts with later code | two later sites write a **stub** `lint-gmd.sh` from a literal: `tests/suite_health_tree.py:74-77` and `tests/test_ptest_runner.py:792-793` (29.4a). "Copies or writes `lint-gmd.sh` into a tree" names five sites at base, not three | the scan flags a copy of the checkout's real wrapper, or a `copytree` of `scripts/` or `tools/gmd/`. A literal stub is exempt, with a planted stub case |
| `#r6-imports` | holds | — | none |
| `#ac-1` to `#ac-6` | holds | new, synthetic; both file names pass `tests/test_suite_discipline.py`'s pattern | none |
| `#ac-7` | moved | 18 docs, not 17. `test_gmd_lint_requires_version.py` is `devtree` (`tier_of`) and in `ALWAYS_FILES`; a lane slot or clone sees 1 ledger doc | "1 plus the `impression_bsd_ledger_*` files then present (18 today)"; proven on the merged dev tree |
| `#ac-8` | moved | `test_bug179_anchor_parity`, `test_bug230_repo_scope_gate` and `test_lint_gmd_memdir_fallback` are `devtree`; `test_bug216_rev4` and `test_bug216_scope_parity` are `daemon` tier | quote both runs: two files on a lane, three in the dev tree |
| `#ac-9` | holds, one clarification | the wrapper assigns `DEVPY="${RMX_DEV_PYTHON:-$ROOT/.venv-eval/bin/python}"`, an interpreter and not a gate file | "script or tool path" means a path under `scripts/` or `tools/` |
| `#ac-11` | holds | — | none |
| `#mutations` | holds | kept by L244 (Q74 = a) | cite it in the header |
| `#census-table` | moved | new callers of the real wrapper: `scripts/ptest.py:731` (merge gate) and I1.e's `gmd-lint` check (approved, unbuilt) | add both rows |
| `#why-body` | overstated | 287 of the 302 archive bullets have a pointer `\[\[ledger#id]]` in the register, so a cut that drops such an anchor already fails lint as `dangling-anchor`. The same 287 links were in `IMPRESSIONS.md` at the spec merge `606c0c83`. The 15 without a pointer are exactly D7's 15. Nothing in the repo guards the 30 window bullets, which is bug-242's own shape, or the multi-anchor and not-last shapes | "nothing in the repo stops a cut in the window"; you add the 15 D7 ids to the register |

**Overlap with I1.e: none to resolve.** `gmd-lint` runs `./scripts/lint-gmd.sh`, so 31.3's step is delivered at commit by I1.e. `impressions-cap` and `question-cell` check other things, and no I1.e check reads a bullet's anchor. R6, the shared helper that 31.4, 31.1 and 31.6 use, is still fully needed.

**31.4 retire standing warnings: amend**

| Anchor | Status | Evidence | Amendment |
|---|---|---|---|
| `#baseline-table` | moved, as the spec expects | today: 1,385 files, 0 errors, 92 warnings. `unknown-memory-type` 50 (all save-states), `rel-target-shape` 28 in 19 files, `ambiguous-stem` 9 in 5 files, `unknown-verb` 5 | none; step 0 recounts |
| `#r1`, `#r2` | holds | no `strict` in `lint.py`; four literal warn rules at `:210`, `:329`, `:340`, `:436` | none |
| `#r3` | holds | `KNOWN_MEMORY_TYPES` (`lint.py:66-69`) lacks `session/recall-state`; `handoff.py:312` writes it | none |
| `#r4-rel` bucket 3 | gone | both "not on master" docs are on master now: `workflow/plans/task-dq1-operational-content-out-of-graph.md` and `plan-25-…-tasks/task-25.1b-hook-output-ladder-and-spill.md`. Their 7 lines (5 + 2) land in bucket 1 or 2 | "expected empty at base; a line lands here only if its doc is still not on master" |
| `#r4-steps` step 3 | holds, now load-bearing | after window 2, `gmd-lint` is a `commit-msg` hard stop in the dev tree | none |
| `#r5` | moved and incomplete | there is no "step 4"; the sentence is "Lint (`./scripts/lint-gmd.sh`, 0 errors) before the commit" (`ORCHESTRATION.md:177-178`). `CLAUDE.md:184` and `:282` hold. Not listed: `PROJECT_PROFILE.md:144` ("Zero lint errors before commit"), and two statements that say the opposite of D8: `docs/gmd/PRIMER.md:35` ("Custom verbs are legal (lint warns…)") and `~/.claude/MEMORY-RULES.md:92` ("Custom-verb warnings OK"). The census row R097 names `MR#validation` as a statement of this rule | R5 names rule R097/R098 and edits every statement present at the task's base, with those three added. If I1.e or I1.f merged first, their `gmd-lint` and `gmd-docs` unit text instead (Q2) |
| `#overlap-31-6` | holds | — | none |
| `#ac-1` | moved | the harness it copies reads `RMX_SANDBOX_REAL_HOME`, so `tier_of` makes the **whole file** `devtree`. In a new `tests/test_gmd_zero_warnings.py` that takes AC-2 to AC-5 and AC-7 off the lanes, and the "runs on the 37" leg never runs in a clone | AC-1 extends `tests/test_gmd_lint_requires_version.py` (already `devtree` and `ALWAYS_FILES`); the new file keeps the synthetic criteria |
| `#ac-2` to `#ac-5`, `#ac-7`, `#ac-8` | holds | — | none |
| `#ac-6` | holds | blob test at `test_bug179_anchor_parity.py:468-475`; upstream `scripts/test-lint-gates.py` exists; dev tree only | none |
| `#mutations` | holds | kept by Q74 = a | none |
| `#census-table`, the `src/refmatrix/` row | wrong | "nothing runs the linter" is false: `handoff.py:769-773` (save-state's lint leg) and `gmd_curator.py:26` / `:262` run the upstream linter on one file, without `--strict` | "unchanged without the flag; the enum line removes one warning from every save-state's lint leg" |
| `#risks-list` item 1 | false | `~/.claude/hooks/lint-memory-gmd.sh` exits 0 before building any message when lint's exit is 0 and it found 0 errors. A warn-only memory file shows nothing at write time. The file is dated 2026-11-09, so this was already so at approval | "nothing shows it at write time; the next docs commit's gate does" (Q3) |
| `#d9` | holds, consequence changed | the forward edge exists as `amends` (`project_daemon_ingest_jetsam_diagnosed.md:23`), while the old memory says `superseded-by` (`…hard_death_open.md:22`). bug-325 (`8c92b682`, on master) reads `supersedes` and `amends` on the three push channels (`supersede.py` `_VERBS`). Adding `supersedes` now replaces the old memory with its successor there. Dropping the five inverse lines changes nothing it reads | D9 names the verb and the effect (Q1) |
| `#d10` | holds | I1.f D6 keeps the `MEMORY-RULES.md` import until I1.h (L249) | none |

**Overlap with I1.b3: none.** `_counted` wraps only the dispatcher and the four capture entries (`hooks.py:543`, `:748`, `:768`). A lint warning never reaches `hook_failures.jsonl` or the SessionStart report, and 31.4 adds no hook text.

**Token cost, outside 31.4's scope.** Save-state's lint leg emits standing warnings on every save: the CLI prints the last stdout line (`cli.py:14562-14566`) and the MCP verb returns the whole stdout (`verbs.py:1806`). On `savestate_fd45323ccbb8` that is 11 warn lines, 2,639 B: one `unknown-memory-type` and ten single-file `dangling-doc`. 31.4's enum line removes one of the eleven. This needs a bug row; the id is yours.

**31.1 frontmatter type refusal: amend (small)**

| Anchor | Status | Evidence | Amendment |
|---|---|---|---|
| `#baseline-*`, `#r0` | holds | cited lines in the unchanged files hold | none |
| `#baseline-report-table`, `#census-result` | moved | `cli.py:10927` / `:10938` → `:11186` / `:11197`; `:11053` → `:11312`; `:14501` → `:15265`; `daemon.py:3770` → `:3878`. The caller set is identical: 21 sites at `f3a508f` and at HEAD | new line numbers at RED |
| `#r1` | holds | none of `GmdFrontmatterError`, `frontmatter_refusal`, `gmd_refused`, `gmd_files_skipped`, `purge_legacy_relpath_doc`, `anchors_removed` exists | none |
| `#r2` | holds | still five readers of `memory_ownership_errors`: `sync.py:209`, `:230`; `daemon.py:3319`, `:3634` (were 3211, 3526); `cli.py:9258` (was 9062) | line numbers |
| `#r3`, `#r5` | holds | lint and parity script unchanged | none |
| `#r4` | holds | the tests exist (`test_bug241_r2_l112.py:177`, `:191`; `test_bug241_r3_l114.py:108`; `BAD_MD` at `:62`). A child-process patch of a dependency has a precedent under the lean rules: the mock-registry row "task 31.5 L178 S4" | the foreground daemon child goes through the sandbox's spawn ledger (`rmx_sandbox.register_spawn`) and roots under `short_root` |
| `#r6` | holds, and still live | the guard is unchanged at `sync.py:269-271` and `ingest.py:1508-1509`, so bug-264 has dropped inbound edges on every edit of a synced GMD doc since 2026-11-15 | none; see the note on order |
| `#acceptance-intro` | conflicts | `tests/test_bug244_frontmatter_refusal.py` matches `^test_bug\d`, so `test_suite_discipline.py::test_no_new_round_named_test_files` fails (`f5e3b23a`, 8 hours after the spec merge) | rename, for example `tests/test_gmd_frontmatter_refusal.py` |
| `#ac-1` to `#ac-6`, `#ac-8`, `#ac-11` | holds | — | none |
| `#ac-7`, `#ac-9`, `#ac-10` | holds | they need 31.3's helper; the upstream cases run in the dev tree only | none |
| `#r6-removed-how` | holds, minor | "printed with the names" has no cap; the same `report()` caps `skipped_unparseable` at 20 lines (`ingest_gmd.py:718-721`) | optional: the same cap for `anchors_removed` |
| `#mutations` | holds | — | none |

**31.6 one wikilink resolver: amend**

| Anchor | Status | Evidence | Amendment |
|---|---|---|---|
| `#baseline-*`, `#r0` | holds | the corpus grew (1,382 GMD docs against 1,153); R0 re-measures | none |
| `#r0-census`, `#r5-two-entries` | moved | `link_part_of` is at `store.py:2694` (was 3125). Callers: `cli.py:1960`, `consolidate.py:798`, `daemon.py:5663` and a fourth, `hook_writes.py:325` (C2). It has the same signature, so there are still two entries. bug-218 is still `suspected` and bug-265 `open` | add the fourth call site |
| `#r1` to `#r4` | holds | `_norm_id` at `lint.py:380`, `resolve_refs` at `:388`; `_resolve_target_eid`, `_target_name`, `resolve_pending_refs` at `ingest_gmd.py:490`, `:525`, `:546`. No `resolve.py`, `gmd_resolve.py` or `resolve_link_target` exists | none |
| `#r5` | holds, more needed | bug-325's `SupersedeView` (`supersede.py:87-99`) reads `supersedes` and `amends` rows from `entity_links` with no evidence check. A stale edge (bug-221) therefore hides or annotates a memory on the push channels, and an edge misbound to a path-less concept is dropped as `skipped_endpoints` | name it in `#census-other` as a reader of bound edges |
| `#r6` | holds | one live case in the memory dir: `project_replica_rotation_hardened.md:25` has `rel: amends -> \[\[project-daemon-index-drift-recurrence]]`, and the memory's id is `project_daemon_index_drift_recurrence`. The snapshot's `amends` neighbours of the citer include path-less concept 14850 with the dashed name. I did not establish whether an edge to the memory row also exists | none; it is one of D12's memory-dir links, your edit |
| `#r7`, `#r8` | holds | blob-test parametrize at `test_bug179_anchor_parity.py:468` | none |
| `#r9-reingest` | superseded | "Q40 … open" is answered: L162, one forced reingest per store after 31.1, 31.6 and 26.5 have all landed, refmatrix at 26.8 (`plan-of-plans.md:191`) | cite L162. `#ac-9`, `#ac-13` and R10's apply are window items after the code merge; bug-251 and bug-221 close at the window |
| `#r10` | holds | `repair-index --entities` / `--fragments` at `cli.py:10346`, `:10351`; `derive_history` at `duckdb_catalog.py:177`; `stamp_derive` at `store.py:7092`; `derive_code_hash` at `:841`; `unlink` at `:4730`; `clear_rel_evidence` at `:5783`; 22.2 `#r4` exists | optional: the dry run also prints the `supersedes` / `amends` count, as it does `reinforces` |
| `#acceptance`, first line | conflicts | `tests/test_bug251_one_resolver.py` fails the same guard | rename, for example `tests/test_gmd_link_resolver.py` |
| `#ac-1` to `#ac-8`, `#ac-10` to `#ac-12` | holds | AC-6 and AC-7 extend `test_bug179_anchor_parity.py` (`devtree`) | none |
| `#ac-9`, `#ac-13` | deferred by L162 | as `#r9-reingest` | as above |
| `#mutations` | holds | — | none |

**Questions only the user can decide**

1. **31.4 D9, the forward edge on `project_daemon_ingest_jetsam_diagnosed`.** Recommended: (a) add `rel: supersedes`, as D9 decided, and announce it as a retrieval change. The old memory's own line says `superseded-by`, and it is an open hypothesis its successor calls "mechanistically wrong". Since bug-325 the push channels will deliver the successor in its place. Alternative: (b) drop the inverse line and keep only the existing `amends`; the old memory is still delivered, with an `amended_by` line.
2. **31.4 and `~/.claude/MEMORY-RULES.md:92`, "Custom-verb warnings OK".** Recommended: (a) you rewrite that line in the same edit as D10's, to say an undeclared verb fails refmatrix's repo gate and is declared in `.gmd/config.yml` `extra_verbs`. D10's consent covers one line of that file; this is a second. Alternative: (b) leave it, which keeps an always-on statement that contradicts the gate.
3. **31.4, a write-time signal for a memory that will fail the strict gate.** Recommended: (a) leave the user-level hook as it is, correct risk 1, and add one clause to I1.f's `memory-files` `#write` text. In single-file mode nearly every memory carries `dangling-doc` warnings, so a hook that printed warn lines would pay tokens on every write. Alternative: (b) the hook delivers only the three always-warn classes.

**For the lead, not the user**

- **Order.** bug-264 is live and 31.1 is third in the row. R6 (bug-264 and bug-206, AC-11, mutations 19 to 33) needs neither 31.3's helper nor the upstream linter. It could be built first as its own merge, before R1 to R5.
- **Bug rows to allocate.** The save-state lint leg's output (above), and the register missing D7's 15 ids.
- **I1.e's AC-9 replay.** Once 31.4 turns `--strict` on, replaying `gmd-lint` over 90 days of commits with the current wrapper fails every earlier commit on its standing warnings. I1.e's RED should say which wrapper the replay runs.

Scratch outputs of the two read-only runs:
- `/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/767af9df-786d-4c96-aaa5-86a1e1332279/scratchpad/row5-lint.out`
- `/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/767af9df-786d-4c96-aaa5-86a1e1332279/scratchpad/row5-lint.err`

{#row-5-end}

## Rows 6-8: align-r6-8 (29.1, 29.5, 29.3, 29.2), at `f39f0742` {#rows-6-8}

align-r6-8 report: 29.1 amend, 29.5 re-spec (ADR 0006 is not written), 29.3 amend, 29.2 amend; two questions need the user.

**Alignment Report: POP rows 6-8 (29.1, 29.5, 29.3, 29.2)**

Measured at master `f39f0742` (master moved twice during the check, `9e6204f9` → `f39f0742` → `d6331cbc`; nothing after `f39f0742` is read). Read-only; nothing changed or committed. No tests run.

**Method check.** I re-ran the specs' own census scripts and mypy on a `git archive` of `f3709d2` and of `f39f0742`. The `f3709d2` run reproduces every spec number exactly (click tree 219 / 282,261 B; both maps; private names 76/55/24; mypy 203 and 716; broad handlers 401; git spawns 9; registry 238/81). So the differences below are the tree, not the method. Snapshots and logs: `/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/767af9df-786d-4c96-aaa5-86a1e1332279/scratchpad/align-r6-8/` (`run-old/`, `run-new/`).

**Verdicts**

| spec | verdict | one line |
|---|---|---|
| `task-29.1-registry-triage` | **amend** | the checker's 8-cell rule is false of today's 11-column registry; two rules now overlap I1.e and I1.f; R6 is two-thirds done |
| `task-29.5-split-giant-modules` | **re-spec** | already ruled "rewrite at entry" (L244, proportionality review row 7). ADR 0006 is not written. Design facts hold; the map, one prerequisite, G5's route and one unowned requirement do not |
| `task-29.3-converge-shapes` | **amend** | a-R5 was built differently by bug-318; slice f lost a caller; two new test file names fail a guard now on master |
| `task-29.2-mypy-gate` | **amend** | counts grew (strict set 527 → 602); one cast is already gone; L244's two edits are not in the file |

**ADR 0006:** not written. `docs/adr/` holds 0000-0005 and 0007; `docs/adr/0000-adr-overview.md:64` reserves 0006 for 29.5; no branch holds a draft (`git log --all -- 'docs/adr/0006*'` is empty).

**What changed since `f3709d2` (1,319 commits; `src/` 88 files, +15,009 / -2,321)**

| measure | spec (`f3709d2`) | master `f39f0742` |
|---|---|---|
| `cli.py` / `store.py` / `daemon.py` / `verbs.py` / `ingest.py` | 15,212 / 9,246 / 7,355 / 3,653 / 3,144 | 16,024 / 8,991 / 7,558 / 3,878 / 3,261 |
| `src/refmatrix/*.py` | 75,255 lines, 73 modules | 83,406 lines, 76 modules (new: `instructions` 2,146, `hook_writes` 385, `supersede` 352, `jsonl_ledger` 202, `shell_calls` 186; gone: `duckdb_view`, `migrate`) |
| nearest to the 3,000 ceiling, not in the spec | — | `telemetry.py` 2,826 (was 2,007); `stm` 2,280; `ingest_gmd` 2,299; `handoff` 2,121 (was 928) |
| click tree | 219 paths, 213 visible, 25 groups, 627 params, 282,261 B | 227, 221, 27, 635, 292,944 B. Added: `handoff` (4 commands, C1 `641401c4`), `rules` (3, I1.b1/b2 `bf29ded2`, `dd48a761`). Removed: `migrate-to-duckdb` (S1 `72b07b6d`) |
| callbacks / helpers in `cli.py` | 213 (9,756 lines) / 158 (5,201) | 221 (9,972) / 169 (5,788) |
| `Store` | 191 methods, class 7,968 lines, 1,278 before it | 194 methods (8 added, 5 removed), 7,907, 1,084 |
| test patches on `refmatrix.cli` | 191 sites, 13 names (`_root` 160) | 188 sites, the same 13 names (`_root` 157) |
| `src` modules importing `cli` | 2 (`handoff.py:669`, `:699`; `telemetry.py:1011`) | 2 (`handoff.py:757`, `:788`; `telemetry.py:1012`). No plan-32 module imports `cli` |
| `-m refmatrix.cli` spawn sites | 4 in 3 files (`daemon.py:7059` …) | 4 in 3 files (`daemon.py:7262`, `scheduler.py:131`, `ui/server.py:191`, `:578`) |
| private names across modules | 76 sites, 55 pairs, 24 files | 85, 59, 27. Pass-module rows unchanged: 15 + 7 = 22 |
| mypy, no config | 203 errors, 30 of 78 files | 286, 35 of 86 |
| mypy, gate config | 716 = 527 strict + 189 in 29 modules | 843 = 602 strict + 241 in 33 modules (`handoff` 27 → 85; new: `instructions` 21, `composite` 8, `shell_calls` 5, `supersede` 4) |
| broad handlers | 401 (silent 192) | 420 (re-raised 35, surfaced 189, justified 9, silent 187) |
| git spawns in `src` | 9 in 6 modules | 14 in 7 (+3 `cli.py` from bug-318, +2 `instructions.py`, with a fourth wrapper `instructions._git`, 7 callers) |
| git spawns in `scripts/*.py` | 0 | 6 in 5 scripts, 5 with no timeout |
| registry | 238 rows, 81 not fixed, 8 cells | 339 rows, 127 not fixed (56 of them newer than bug-240), 11 cells |
| line citations in not-completed specs | 271 in 44 files | 279 in 48 |

Re-cut by the spec's own rule, every proposed module is still under 3,000: `cli` core 1,893, `session_cmds` 2,481 (largest), `memory_cmds` 2,350; `store` core 2,146, `store_entities` 1,083.

**29.5 (row 7): re-spec**

ACs that only hold are grouped in one row.

| anchor | status | evidence | amendment for the entry rewrite |
|---|---|---|---|
| `#baseline`, `#map-cli` | moved | table above; `handoff` and `rules` have no module in the map; `migrate-to-duckdb` is listed and gone | assign `handoff` (73 lines; `session_cmds` becomes 2,554) and `rules` (108; `admin_cmds` becomes 286); drop `migrate-to-duckdb` |
| `#map-store` | moved | 8 new methods unmapped: `add_memory_checked`, `_memory_block_rows`, `_purge_memory_blocks`, `_memory_block_postings`, `_memory_block_doclen`, `purge_orphan_gmd_blocks`, `_orphan_gmd_block_rows`, `_unread_fragment_dirs`; `_fragment_path` mapped and gone | map the 8; R0 does this anyway |
| `#baseline-facts` 1-4 | holds | patch surface unchanged; `_DERIVE_CODE_MODULES` and `_DERIVE_PASS_MODULES` unchanged; `test_derive_pass_identity.py:66` exists | none |
| `#r0` item 9 | done in part | `duckdb_view.py`, `_read_via_duckdb`, `brief.parse_gmd` are gone (`21728dac`, `a22cdaa2`). `apply_log_delta` / `_apply_event_body` are still at `store.py:8432`, `:8528`; 16.6 is post-mod (L128) | they move verbatim |
| `#r0` item 10; `#user-decisions` row `plan-review-fable-memory D2` | **superseded** | 0.83.1 is merged (`b11e5e5c`). `legs_ms` is not on master (`git grep legs_ms f39f0742 -- src tests` is empty) and L128 moved it post-mod with 25.1b (POP `#tracks` T3, `#post-mod`) | delete the `legs_ms` prerequisite |
| `#r0` item 13 | done | `.venv-eval` has `duckdb-1.5.3` | none |
| `#r1` | holds, not started | ADR 0006 unwritten. "the next ADR" is no longer 0006 by count | name 0006 by its reservation. The ADR takes ADR 0007 as an input: 0007 lines 876-878 already bind "`cli.py` gains only a thin registration" and "29.6 re-points the units' path globs"; the layering clause names the plan-32 engine modules |
| `#r2`, `#r3` | holds | the four kept helpers exist (`cli.py:6613`, `12076`, `12160`, `12712`); `global` ×4 now at `cli.py:971`, `8635`, `8708`, `12215`; `tools/` has no split tool | none |
| `#r2b` | holds, sites moved | importer lines above; `_command_groups` at `telemetry.py:1006`, caller `:1102`; `_root_from_projects_slug` at `cli.py:171`, used only there; `test_context_cost.py:143`, `:168`, `:193` | re-cite by symbol |
| `#r4` gate G5; `#test-strategy` ("under 9 hours") | **superseded in route and cost** | L286 and ORCHESTRATION `#full-suite`: a full suite runs one at a time on `rmxtest7` through `lane-local.sh`, plain pytest. L192 (3): lanes keep plain pytest. `lane-local.sh` writes no `outcomes.jsonl`, which `--compare --outcomes` reads. Latest times: 0.86 gate 5,657 tests in 1:23:40 serial; 0.87.0 gate three shards 18:31 / 25:39 / 25:04. 26 serial runs is about 30 hours. L244 Q73 kept G5 with a fallback to about 4 runs if the runner is over 30 minutes | question 1 |
| `#r4` G1, G2 | moved | 219 → 227 paths | counts from R0 |
| `#r5` | holds | derive tables unchanged; `consolidate.py`, `pagerank.py`, `ingest_gmd.py`, `vectors.py`, `embedder.py` byte-unchanged since `f3709d2` | none |
| `#r6` | moved | nine new sites: `instructions` ← `stm._safe` ×3; `telemetry` ← `instructions._row_cause`, `_row_ts`; `composite` ← `scan._PROMPT_STOPWORDS`, `stm._safe`; `cli` and `handoff` ← `verbs._write_or_local`; `cli` ← `verbs._PACK_CHANNEL_OF_MODE` | phase 3 now edits plan-32's modules. POP row 7's "(I1 work in flight in its window touches none of the four modules)" contradicts `#r9` item 2 and POP `#groups` ("no group-A branch is open across its window"): correct the row-7 cell to the `#groups` rule |
| `#r7` | moved, one gap | `daemon.py` 7,558 (89 ops, 2,413 lines; `Daemon` 2,777 lines, 73 methods); `ingest.py` is 8.7% over, not 5%. `telemetry.py` is 174 lines under the ceiling and the U1 and I1.c branches edit it; the spec has no rule for a fourth module at the ceiling at base | any module over 3,000 at R0 gets the same assessment and exception row |
| `#r8` | holds | counts above; POP row 8 already adds the units' path globs to 29.6 | none |
| `#r9` | holds | unmerged dev branches touching the two files: `feat/intuition-lance`, `bsd-264r1-mergesim`. Clones with `cli.py` edits in flight: green-i1c, red-i1d, green-h1c1, green-u1 (U1 also `store.py`, `daemon.py`, `verbs.py`). The hook generators (`hooks`, `search_hooks`, `instructions`, `shell_calls`, `hook_writes`) import nothing from `cli` | none |
| `#r9-store-event` | holds | bug-107 is still unfixed (`scheduled`, 31.2 is row 9, after this); bug-177 `recurring` | none |
| `#r10` | overlaps I1.h, I1.f | I1.h (not specced) cuts `CLAUDE.md` to pointers and un-imports the profile; I1.f adds a nested `CLAUDE.md` for `src/refmatrix/` after 29.5 | R10 edits the files as they stand at its merge and adds no new prose rule |
| `#ac-14` | amend scope | since I1.b1, `install-hooks --check` covers rules, skills, agents, commands, the compiled instruction file and the git hooks (ADR 0007 lines 297-299; `--instructions`, `cli.py:10275`) | AC-14 compares every artefact `--check` covers, not only the hook block |
| `#ac-1` to `#ac-13`, `#ac-15` to `#ac-17` | holds | cited files exist: `test_bug212_r4_red.py` (keys at `:254`, `:256`), `test_task21_1_agent_usage_report.py:267`, `test_fork_safety_reexec.py`, `test_docs_generated.py`, `tiering.py:73`, `ptest.sh` with `--tier`, `--compare --outcomes`, `--expect`, `--merge-gate`. Test counts (167, 47, 7) not re-collected | none |
| (no anchor) the test regroup | **missing** | `CLAUDE.md` `#test-discipline` rule 2: "After 29.5 the layout mirrors `src/`". L168 and the POP T1 row: the regroup "rides 29.5 and 29.4f". 29.5 has no requirement for it; its `#r4` forbids test edits in move commits, and a moved file changes the node ids G5 compares. 386 test files, all flat | question 2 |

The rewrite is otherwise sound to build from: every design fact was re-measured and holds.

**29.1 (row 6): amend**

| anchor | status | evidence | amendment |
|---|---|---|---|
| `#baseline` | moved | 339 rows (001-341; 138, 175 absent); 127 not fixed: 104 `open`, 7 `recurring`, 3 `fix …`, 1 `suspected`, 5 already `scheduled → …`, 2 `deferred: …`, and free forms (`open → scheduled: plan-31 31.1`, `post-mod`, `duplicate of bug-221 (L136)`, `fix pending merge`). The spec's own `registry_count.py` crashes on today's file | counts from R2 step 0 |
| `#r1` | holds | track table is now `plan-of-plans#tracks`; L125 on are in `workflow/ledgers/rulings.md`, earlier rows in `workflow/archive/plan-review-2026-11-13.md` | re-point the two sources |
| `#r2` step 2; rule `sched-target` | stale against L165, L232 | owners are now often POP rows with no spec file: `OPEN.md` hands bug-305 to "T1 tier layout" and bug-333 to "small fix after I1.b3 merges"; I1.h and I1.i are "not specced". The rule forces these to `deferred`, which the grammar defines as "nobody owns it yet" | lead ruling 1 below |
| `#r2` step 7; `#r4`; rule `cells`; `#ac-4` fixture; `#ac-6` | **superseded by L272** (`448cf159`) | the table has 11 columns (`Family`, `Prior`, `Guard`). 335 rows have 11 cells; bug-081 13, bug-085 and bug-088 10, bug-335 1 (an escaped backtick inside a code span swallows the row) | "exactly 8" becomes "the header's count (11)"; bug-335 joins the repaired rows; fixture rows become 10 and 12 cells |
| `#r3` | holds | bug-164, 181, 085, 087, 188, 189 still carry the forms R3 handles | none |
| `#r4` rules `fixed-ancestor`, `fixed-git`; the `CLAUDE.md` `#before-commit` and `#cleanup-phase` lines | **overlaps I1.e** | `task-I1.e-first-checks.md:80-81`: checks `registry-row` and `fixed-is-reachable` at commit, approved, not built | one ancestor check: I1.e's unit calls `scripts/check-bug-registry.py`, or whichever lands second reuses the first. If I1.e's runner is merged when 29.1 starts, the checker registers there and `CLAUDE.md` gains no line |
| `#r5` | **overlaps I1.f**; contradicted in one row | `task-I1.f-rules-and-nested.md:85-89`, `:143`: `.claude/rules/bug-registry.md` becomes the installed copy of a packaged template whose source is "R160 and the file's present text". R160 says a recurring bug "becomes `recurring`"; `#r1` says `recurring` alone is not a status. L272 also rewrote the rule file | edit the rule as it stands at base, keeping the M8 columns; the refmatrix grammar (tracks, plan ids) goes in the project layer, not the packaged template; R160's census row changes with it |
| `#r6` | **done in part** | `CLAUDE.md` "~13 min" and the profile's "~1380 tests, ~13 min" were removed by I1.a `23a02b35` (reachable from master); both now state no count. `README.md:517` reads "5,536 tests (… 2026-11-24)" since `9b4803c7`: a hand figure again (the 0.87.0 gate ran 5,781). bug-239 is still `open` | R6 becomes: remove the README number and name the command; "the instruction files get the measured figures" is dropped (I1.a contradicts it); close bug-239 |
| `#r7` | holds | bug-177 `recurring` | none |
| `#starting-map`, `#homes` | moved (inputs only) | 228, 229, 231 fixed (T0.2 `b0d5eabf`, T0.3); 240, 241 fixed in 0.83.1 | none; step 0 recounts |
| `#homes-new-work` (`legs_ms` "must land before 29.5") | superseded | L128 | delete |
| `#ac-1`, `#ac-2`, `#ac-3`, `#ac-5` | holds, counts moved | 81 → 127; the legacy list is 211 ids, not 157 | counts from step 0 |

**29.3 (row 8): amend**

| anchor | status | evidence | amendment |
|---|---|---|---|
| `#slice-k` | holds | `test_bug212_r4_red.py` exists, but it is on T1's shrink-only list (`tests/round_named_allow.json:26`), so T1 step 3 may rename it first | cite the census by behaviour |
| `#a-r4` | moved | 12 sites → 17, plus the wrapper `instructions._git` (`instructions.py:897`, 7 callers) and `known_files` (`:1545`). `instructions.py` is on the hook path and is group A's | the table is re-read at start; adoption there is a change on a shared path |
| `#a-r5` (bug-233) | **built differently** | bug-318 `4ae4ecef` (reachable from master): the repo comes from each call (`shell_calls.calls`, `cli.py:2085`); the label is `git log -1 --format='%h %s'` in that repo, "never from a command's output" (`_git_head_line`, `cli.py:2114`). a-R5 takes the sha and the label from git's output line. bug-233 is still `recurring` | lead ruling 2 below |
| `#a-r6` | **contradicted** | `scripts/ptest.py` docstring (29.4a `bfc34358`): "Stdlib only, and it imports nothing from `refmatrix`". a-R4 moves it onto `run_git` and a-R6 says a script is "adopted, not allow-listed". `pop-drift.py` and `utilization.py` also spawn git and run outside the dev interpreter | lead ruling 3 below |
| `#slice-b` | holds | `query.py` is byte-unchanged; 4 + 6 sites and 6 constructions as measured; bug-234, 236, 238 `open` | none |
| `#c-r1`, `#c-r2`, `#c-r4`, `#c-r5` | holds, counts moved | 420 handlers, 187 silent | counts at start |
| `#c-r3` | stale list | new memory-path modules: `hook_writes.py` (C2 `6b27f219`), `supersede.py` (bug-325); Q56 = a makes hook and STM capture paths memory paths (`instructions.py` counts hook failures) | name the three when the list is re-derived |
| `#c-r6` | holds | bug-096 `open` | none |
| `#c-r7`, `#c-pass-rows`, `#c-pass-rows-held` | holds | pass-file silent handlers 26 → 24 (`ingest.py` 8 → 6); 22 declared rows unchanged; `consolidate.py` byte-unchanged | counts at start |
| AC-c7; `#test-strategy` "after every slice: the full suite" | **superseded by L244 Q73 = a**; edit not applied | no "L244" or "Q73" in the file; last commit `0cb5a33c` changed link targets only | the verify set per group, one full suite at the release gate |
| `#slice-d`, `#slice-e`, `#slice-g` | holds | 56 gates, 66 / 35 / 6 calls, 4 `_left`, 20 copies: all unchanged | none |
| `#slice-f` | moved | 3 callers; `migrate-to-duckdb` was deleted by S1 | f-R2 three callers; AC-f1 RED for `compact` only; AC-f2 three tests |
| `#slice-h` | holds, sites moved | `handoff.py:757`, `:788`; `telemetry.py:1012` | none |
| `#files`: `tests/test_bug233_git_milestone_repo.py`, `tests/test_bug232_caller_remedy.py` | **prohibited by a guard on master** | `tests/test_suite_discipline.py` (`12b534c4`): pattern `^test_bug\d` and `remedy` fail `test_no_new_round_named_test_files` | name both for the behaviour, or extend the existing files (rule 1) |
| `#r0` rule 4 | overlaps P1 (c) | L226 turns P1 (c)'s lints (a `daemon.call` on default retries, `except: pass` on memory paths, a direct `Store()` open) into I1.e check units; I1.e defers them (`task-I1.e-first-checks.md:99`). They are slice e's, slice c's and the bug-212 census's rules | a check unit for these calls the `tests/census/` family; no second scanner |

**29.2 (row 8): amend**

ACs were read by heading; AC-14, AC-29 and AC-30 were checked against master, the others through the requirement they test.

| anchor | status | evidence | amendment |
|---|---|---|---|
| `#measured-default`, `#measured-gate` | moved | table above; public surface 233 / 208 → 258 / 233 (25 unannotated, same) | counts at start |
| `#measured-duckdb` | closed | re-run at `f3709d2` under duckdb 1.5.3 and mypy 2.4.1: 203 and 716, identical | drop the caveat |
| `#measured-casts`, `#r6` | **done in part** | 2 typing casts left (`cli.py:563`, `query.py:210`); the `Store._connect` sqlite cast went with S1 `72b07b6d`. `# type: ignore` still 5 | drop "becomes an `isinstance` narrowing" and its Files row |
| `#measured-writer`, `#r5` | moved | 47 writer calls; `Store` 129 public methods; 6 signature differences (new: `add_memory`, where `Store` took `updated_at` for C2 and the proxy did not, the case R5 lists as "coming"); 36 fall-through uses of 21 attributes (new: `purge_orphan_gmd_blocks`, `cli.py:13982`, in `_memory_write`'s daemon-absent branch) | counts at start |
| `#r1` | overlaps I1.e | "`CLAUDE.md` gains … `#before-commit`" and "no git pre-commit hook for either gate": I1.e builds the commit-time check runner | if I1.e is merged at start, the gate is a check unit there. `pyproject.toml` has no mypy entry yet |
| `#r2`, `#r3` | holds | `handoff` is the strict module that grew (27 → 85). The modules added since have errors, so they get cells at the start commit | none |
| `#r4` | holds | 4 `run_pql` callers, as measured; bug-235 `open` | none |
| `#r7` | holds | `_DERIVE_HASH_SCHEME = "p1"` (`store.py:795`); 4 call sites (`store.py:7110`, `7335`, `7410`, `7513`); 0 refusal triggers, 6 field classes; `_edit` 5 uses; held lines present with this task as owner (`test_deferrals_clean.py:78-88`, `test_single_backend.py:425-436`); bug-241 fixed, bug-096 open | none |
| `#r8` | holds | `derive` has `denotes`, `diff`, `log`, `status`, `unstamp`; stamp writers unchanged | none |
| AC-14; `#test-strategy` "R7 and R8 go first, as their own RED → GREEN → ch-bsd round" | **superseded by L244** (Q72 = b names this site; Q73 = a rewords AC-14); edits not applied | as for 29.3 | apply both |
| `#files`: `tests/test_bug235_pql_count.py` | **prohibited by the same guard** | `^test_bug\d` | rename for the behaviour |
| `#split`, `#needs-295`, `#seams-295`, `#seam` | holds | they depend only on 29.5's symbol map | none |

**Questions for the user**

1. **How do 29.5's G5 runs execute now?** Recommended: **(a)** four full suites on `rmxtest7` (base, after the rename commit, after phase 1, after phase 2), with `lane-local.sh` extended to keep `outcomes.jsonl`; every other move commit runs the verify set plus gates G1-G4 and G7-G12, and a boundary failure is found by bisect. This is Q73's own fallback, reached because L286 made the full suite serial. (b) Keep 26 runs on `rmxtest7`: about 30 hours of one slot. (c) Run `ptest.py` sharded inside the 29.5 clone as the spec says: faster, but unisolated and against L286 and rule 9. Row 4's T0.7 measurement gives the runner's real time; the route question stands either way.
2. **Who does the test regroup that L168 attached to 29.5?** Recommended: **(a)** its own small step after 29.5's last phase merges and before 29.4f, by `git mv` only, with an old-to-new node-id map so E-line comparisons with the last release still work; 29.5 says so in its out-of-scope list. (b) A phase 4 inside 29.5's window. (c) Leave `tests/` flat and correct `CLAUDE.md` rule 2.

**Rulings the lead can make (no user decision needed)**

1. 29.1: accept `scheduled → plan-of-plans#<row>` for an owner that is a POP row with no spec file, resolved against the queue table. Otherwise those rows read `deferred`, which mis-states them.
2. 29.3 a-R5: reduce it to "adopt `run_git` at the six milestone spawns and surface their failures", keep bug-318's read-from-git rule, and close bug-233 on `4ae4ecef` if AC-a7's cases pass at master. The alternative replaces a rule merged two weeks ago.
3. 29.3 a-R6: allow-list `scripts/ptest.py` (and the lead tools) with a reason, and have the census require an explicit `timeout` there. Adoption breaks `ptest.py`'s built contract.
4. Apply L244's pending edits to 29.2 (AC-14, test strategy) and 29.3 (AC-c7, test strategy); confirm Q74 covers 29.1's 26 checker mutations as it does 31.3, 31.4 and 29.6.
5. Correct POP row 7's L226 parenthetical (see `#r6` above).

{#rows-6-8-end}

## Rows 14-16: align-r14-16 (31.5 S0b-S3, 21.4 R4, 21.5 phase M, plan-24) {#rows-14-16}

align-r14-16 report: 31.5 S0b-S3 = amend; 21.5 phase M = amend; plan-24 = the revision's stale-point list is below (24.6, 24.7, 24.8, 24.2a re-spec; the rest amend).

**Alignment Report: POP rows 14-16**

Read-only; nothing changed or committed. Not checked: 21.2 and 21.4 R1-R3 requirement by requirement (not in my spec list; I checked only R4's move and their frontmatter); the `capture:` coverage line (`telemetry` is not an rmx-master verb); 24.1-24.4 were read at decision and requirement level, not every AC; U1 from its spec and the `green-u1` clone's module listing (not merged).

**Verdicts**

| Spec | Verdict |
|---|---|
| task-31.5, S0b to S3 | **amend** |
| task-21.4 R4 (moved to I1.h) | **amend** (spec text never updated; frontmatter `status: pending` on 21.2 and 21.4 while the POP says approved) |
| task-21.5 phase M (R14) | **amend** |
| plan-24 and tasks | 24.6, 24.7, 24.8, 24.2a **re-spec**; 24.0, 24.2, 24.3, 24.4, 24.5 **amend**; 24.1 **aligned** (one note) |

**Row 14: task-31.5 (S0b to S3)**

Facts read from the dev store's capture (counts only): 223 hook scan prompts since 2026-11-24, in **2 sessions** (153, 70); rmx 0.85.0 ×4, 0.85.1 ×75, 0.86.0 ×144; mode `names` on all 446 records; composite delivered on 58 of 223; `symbol_other` 60 `dropped_tokens`, 33 `not_built`. `.claude/rmx-hooks.json` is at 0.85.0 with no `instructions` flag, so I1's window 1 has not happened.

| Anchor | Status | Evidence | Amendment |
|---|---|---|---|
| header, `#files-release` (release A in R1) | moved | shipped in R0 = 0.85.0 `0a9896eb` (`workflow/releases.md:32,35`) | say R0; release B stays R8 |
| `#ac-0-17` (gates `#r1-0`'s start) | done, not recorded | no doc holds the reading. My tally: scan `capture_ms` p95 0.6 ms over the first 100 hook prompts, mode `names` | the lead records it; the window start stands at the 0.85.0 deploy |
| `#r1-0` condition 2, `#sized-week`, `#d2` (6 sessions of 20+) | superseded by how sessions now run | 2 sessions in 3 days against the sized 7 a week. At 800 prompts the window closes short of 6, and `#ac-1-0` then reads no band | Q1 |
| `#r1-0`, `#r0b-6` regimes | holds, incomplete | the window already spans three versions; bug-325 (`e3b7c8c7`, on master, 0.87.0 batch) changes memory items in both payloads; I1 windows 1 and 2 and U1 follow (L226, L252) | regimes listed by `rmx_version` plus each install-window and rate instant; rates printed per regime; a kind pools only across regimes that left its payload alone |
| `#r1-1` `a`, `#r1-2` rows 2-4 | gap opened by L158 | default mode is `names`; `not_built` blocks carry no text and neither `nx` nor `A` says whether they count | `nx` counts dropped-with-text; `avoidable_unverified` printed beside `A`; if adding it would move a kind out of row 2, the kind is `ambiguous` |
| `#actions-table` recall, `#r2-1` | superseded (L226) | retriage `#r14`: the recall cut waits for I1.h and "its band is read on that traffic"; the spec says neither | recall's band is read on a window opening at I1.h's install; the first window reports recall with no band |
| `#r2-1`, every kind | risk | at ~75 prompts a day the window fills by about 2026-11-29; release B is R8, after I1.h moves ~50 KB out of always-on (ADR 0007 `#always-on`) and I1.g adds agent-start context | S2 acts on bands re-read from the capture's latest 400 prompts before release B (the capture stays on, `#d6`) |
| S0b, all of it | still needed, and earlier | `scripts/score-injection-blocks.py` and its test file do not exist. ADR `#primer` and POP row I1.h ("the PRIMER read") need this scorer, but row 14 waits on 12 → 8, and POP `#groups` names no meet point | build the scorer now as its own small task (scripts and tests, no `src/`); add the meet point to `#groups` |
| `#r0b-3` | missing | ADR `#primer` wants the share of discovery calls only the PRIMER could have served, and the missed targets; the scorer has only `uncovered` | PRIMER file as an input; `uncovered` split into `primer_only` and `nowhere`; one fixture case |
| `#r0b-1`, `#r0b-6` transcripts | evidence expiring | 13 transcripts on disk, oldest mtime 2026-11-03, no `cleanupPeriodDays` set; the spec sized 15 back to 2026-10-14. Capture retention is 42 days (`#r0-4`) | Q3; without it R0b.6's A and B columns are `sizing.py`'s committed counts only |
| `#r0b-2` Bash targets | overlaps | `src/refmatrix/shell_calls.py` (`calls(cmd, cwd)`, pure, merged `58649a55`) is the one command segmenter; the lead reads clone paths | scorer uses `shell_calls.calls`; a path outside the project root is `out_of_project`, counted, in no rate (21.5 D15's rule) |
| `#r0b-3` "last compaction boundary" | holds, source unnamed | recall events carry no `source` key; transcripts hold `compact_boundary` (probe P5) | name that record as the source |
| `#r0b-5` | superseded in part | L255: the pilot's labels are lost; labelled sets are committed as hashed fixtures | commit pair hash and label rows, no paraphrase |
| `#r0b-3`, `#ac-2-5` vs U1 | conflict | U1 D3/D6, L252: 10% held out "after 31.5's 400 prompts", but the window can run to 800. A withheld item's target scores `uncovered` | Q2; add class `held_out` (counted, in no rate), read from `held_out` rows by `query_id` |
| `#r2-1`, `#ac-2-3` | holds, run differently | install windows are user-gated (L226); fleet installs are H1.f's | each selected knob is a recorded flag in `.claude/rmx-hooks.json`; fleet repos at their H1.f window |
| `#s3-list`, `#ac-3-1` (ch-bsd reviews the amendment) | superseded | L165, L231 (2) | the lead's read |
| `#out-of-scope`, `#limits-cannot` item 5 | superseded | tool-keyed rules are I1.c (L214, L226); I1.g adds subagent context at window 2 | reword; window 2 is a regime mark for the dispatch stratum |
| `#handoff`, `#r1-2` row 1 | holds, wrong reader | 21.5 R14 has no text reading the capture or an `insufficient` kind; ADR `#context-review` reads "31.5's per-block capture" | an `insufficient` kind is re-read by I1.i's review |
| `#ac-2-0` | done | member filter shipped in release A, `655fad9f` (ancestor of master) | mark done |
| the rest of S0b, S1, S2 and the M0b/M1/M2 mutations | holds | `scan.py:76,144`; `cli.py:9938-9961` (the four existing knobs); `hooks.py:173,361`; the three guard test files exist; `orchestration#task` and `#release` resolve | `cli.py` sites re-pointed by 29.6 |

**21.4 R4:** the spec still places R4's install at "10.4's, else 16.3's" window (both post-mod, L128) and never mentions I1.h. One header note: R4 and its AC move to I1.h (L226); row 14 builds R1-R3.

**Row 15: task-21.5 phase M**

| Anchor | Status | Evidence | Amendment |
|---|---|---|---|
| `#d7`, R14 segment boundary ("a SessionStart recall row whose source is compact or clear") | gone | the recall entry's matcher is `startup\|resume\|clear` (`hooks.py:406`); recall rows have no `source` key; since C1 a compaction writes no recall row: 1 `session_start` row since 2026-11-15 against 9 handoff writes in `handoffs/ledger.jsonl` | boundary = the transcript's `compact_boundary` record, cross-checked with the handoff ledger from 0.85.0 |
| `#r14-source`, `#r14-archive` | evidence expiring | same transcript facts; the frame starts 2026-11-13 and row 15 waits on 14 → 12 → 8 | Q3 |
| `#r14-instrument` | overlaps; run differently | `shell_calls.calls` exists; `CLAUDE.md` `#test-discipline` rules 1, 2, 9 | prototype segments with `refmatrix.shell_calls`; test file named for the behaviour; run through `lane-local.sh` |
| `#r14-source` deliveries | holds until U1 and bug-325 deploy | U1 adds `held_out` rows and `path`, `cue`, `mode` (`v` stays 1) | count `stage=delivered` only; use the row's `path` when present; print `held_out` rows as a second control beside R7's |
| `#r14-bands`, `#dnb-consumers` | overlaps | U1's `use_observations.py` (`green-u1` `16a9c370`, not merged) has its own `_touches` and `_after_delivery`; its `informed` class is the Read/Edit/Write path leg. ADR `#ledger-used` and I1.i name 21.5's join as their method | report the path stratum's precision as the precision of U1's `informed` class; note for phase B: one join, not three |
| `#r14-prereg`, `#r14-labels` | superseded in part | L255 | labels committed as a hashed fixture |
| 31.5's handoff | missing here | 31.5 `#handoff` names phase M; R14 does not mention the capture | one line: units also split by the capture's block kind, report-only, joined by `query_id` |
| `#r14-order` | holds | M3 never run; plan-28 is post-mod | "queue item 7" → row 15 |
| R12 and R14 bands, corpora, pilot exclusion | holds | — | — |

**Row 16: what the plan-24 revision must cover**

Nothing in plan-24 is built (no `mod/`, `modgen.py`, `httpsock.py`, `_entry.py`, `identity.json`). Task specs were last touched 2026-11-13 (24.6 r7); the rest 2026-10-20.

**Plan file.** `#decisions` still lists D1 in force; `#phase-now` says 24.0 and 24.1 start now; `#phase-held` says the hook specs are not built (POP `#p-notes` already owes these). G2's "no hook-output cap" and "the primer as a cached section" conflict with `hook_budget`'s channel table and with ADR `#primer` (L224). Probes ran on 2.1.304; L284 ran on 2.1.332.

| Task | Stale point | Evidence |
|---|---|---|
| 24.6 event map | no rows for what is generated now: C1's handoff pointer, read gate, pull marker and reminder; the compact marker; `rules fire` on PreToolUse, PostToolUse and SessionStart; `rules loaded` on InstructionsLoaded; I1.g's SubagentStart; I1.e's Stop checks | `hooks.py:440-470, 673-730` |
| 24.6 "stays shell" row | PreCompact `memory recall --recent` is gone (C1); `enforce-test-to-file.sh` is deleted by I1.c; `adr-gate.sh` becomes a unit (L234) | `hooks.py:506-515`; ADR `#dispatcher-lead` |
| 24.6 d12, R11 | "instructions passed unchanged", promote then save-state as two calls: C1 is one command whose stdout is the summary instruction, plus the marker write | `hooks.py:506-520` |
| 24.6 d5 (`refmatrix.injected` in `$.state`) | a second delivered-set, never reset at compaction; ADR `#once` keys on (session, agent, unit, sha) in `.emitted/` and resets on 10.3's marker | I1.b2 merged `dd48a761` |
| 24.6 `tool.check` | removed in r2 s9; now the transport for the compiled table. The revision must say where `decide` runs (Python behind a verb, or a TS twin), how the shell prefilter (bash ERE) is generated for TS with parity cases, and keep "never allow" and "every failure allows, counted" | ADR `#split`, `#dispatcher-allow`, `#dispatcher-failure`; `instructions.py:117,732` |
| 24.6 d11, R8 loudness | partly done another way: the four focus entries are counted in `hook_failures.jsonl` and said at SessionStart (I1.b3, `58649a55`); scan, curator and sync entries still mask (`hooks.py:290,361`). R8's `hooks.stderr.log` would be a second failure surface | bug-333 |
| 24.6 d17, R12, AC-13 (`agent.spawn` brief) | duplicates I1.g: becomes a transport of I1.g's block, `spawned` row and once-key | task-agent-start-context; P9 |
| 24.6 d8-d10 stand-down | class list predates the dispatcher. A deny must not stand down unless `tool.check` is shown to fire in every loop; the guard's `date` call lands on a path held to 10 ms; the guard needs a recorded flag for `--check` | ADR `#dispatcher-cost`; `instruction-probes#dispatcher-cost` (4.47 ms) |
| 24.6 d4, R9; the `refmatrix:memory` section | the section is always-on text: say whether it counts in ADR `#always-on`'s 10,000 B and how I1.i measures it (no `loaded` row) | ADR `#always-on`, `#split-t2` |
| 24.6 R1, R2; 24.5 R14 | `recall_k` 5 and session-start `k=10` against the generated `--k 12 --pack` (`hooks.py:419,497`); `userConfig` duplicates project flags in `.claude/rmx-hooks.json`, and 31.5 S2 adds more | — |
| 24.6 R2-R4 vs 31.5 and U1 | the capture and the event emit are written by the CLI emitters (`cli.py:10080-10090, 13634, 13712`), and 31.5 `#ac-0-11` pins "a verb call writes no capture". On the mod path the push is a verb call: the capture, U1's held-out arm and `cue` go dark unless they move behind the caller context | U1 D3, D4 |
| 24.6 R3, R4, AC-3 vs U1 D2c | the mod stores an Agent call's capped `prompt`; U1 (L255) records Agent, SendMessage and MCP calls as name and kind only. One ring policy is needed. Observing every subagent call also changes U1's `mode` counts | U1 `#d2c`, `#d2b` |
| 24.2a | its census of hook paths predates the plumbing now in `INTERNAL_CLI`: `handoff gate/pulled/remind/precompact`, `rules fire`, `rules loaded`, and `focus hook --event compact-marker`. D3 serves verbs only, so each needs a verb form or stays shell with no stand-down. d9's `precompact` trigger has no producer | `verbs.py:3734-3766` |
| 24.2 | d12's ADR number 0005 is taken (0006 is 29.5's); d16's "SQLite mirror in `store.py`" is gone (S1; no `CATALOG_DDL` there); submit-then-poll with idempotency keys overlaps C2's `hook_writes.spool` and L183's enqueue-and-return (23.1c) | `docs/adr/`; `hook_writes.py` |
| 24.3 | A1 (b) is its first route (L226) and needs group access for the `rmxtest*` users, against d1's 0600; d14's synchronous global write is overtaken by L183; `discovery.py` exists but has no `store_for_cwd` | POP row A1 |
| 24.4 | d9 makes a missing `claude` binary a failure: say where the TS gates run now that verify runs as `rmxtest1..7` and on the mini; the generator must also emit the instruction prefilter | L275, L286 |
| 24.5 | teammates are unprobed for every mod event, and the operating model now runs on them; tool routing for an agent whose cwd is a littlebig clone; `e.agentId` against the hook envelope's `agent_id` (the once-ledger key) | `#probes-consequences` (4); `instruction-probes#lead-left` |
| 24.7 | d1 ships `./mod`, but skills, commands and hooks now live in `src/refmatrix/templates/` in plugin layout; d5's one version against per-file versions (L241, ADR `#dist-version`); no per-component stand-down of the installer; plugin agents and skills are namespaced `refmatrix:<name>` (P10); R6 edits `CLAUDE.md` and the profile, which I1.h shrinks and I1.d's `release-deploy` skill replaces | ADR `#dist-post-mod`, `#dist-rules-stay`, `#dist-agent-lists` |
| 24.8 R5 | 21.2 and 21.4 R1-R3 are built pre-mod (row 14) and 21.4 R4 is I1.h's; the 19.6 row builds on `refmatrix.injected` and a compaction lever that 10.3 and C1 already built; "reviewed by ch-bsd like any spec" (L165); it overlaps row 18's re-evaluation of every post-mod item (L129); the rows for plan-10 and 25.1-25.3 are owed | POP `#p-notes` |
| 24.8 R7 | the `tool.check` TS port of the shell guards is dead; `$.agent.register` and `$.command.register` are H1's and 24.7's question now; `skill.prompt` has real skills to probe with after I1.d | — |
| 24.8 R3 | the memory amendment is the lead's; `CLAUDE.md` `#mcp-servers` moves with I1.h | retriage I1.a |
| 24.0 | R6(b)'s unmeasured-hook list is stale; `HOOK_EVENTS` lacks `InstructionsLoaded` and `SubagentStart`; prefiltered entries never start `rmx`, so they leave no `cli.log` row (I1.b0 timed them with its own harness, not 24.0's instrument as ADR `#dispatcher-cost` says); the BEFORE window should open after I1's window 2. R8's OBJC prerequisite is met (`hooks.py:63-65`) | `instruction-probes#baseline` |
| 24.1 | aligned. `launchctl._rmx_path` exists (`launchctl.py:174`). Note: `upgrade.runtime_identity` already exists with another meaning | — |

**Design note's four questions**, answered by ADR 0007: binding syntax = the unit's `bind:`; rule store = repo files compiled to `.claude/rmx-instructions.json`; proof of firing = `fire`/`pass` fixtures; dedupe key = `#once`.

**Re-probe on 2.1.332:** `tool.check` (subagents, teammates, deny and ask, context with no decision); agent type on events; `session.compact` for a subagent's compaction (P5 shows the native hook fires there); whether `turn.complete` can hold a stop for I1.e's checks; `skill.prompt` with a packaged skill; command namespacing; installed against `--plugin-dir` (P-double); interactive subagent tool service.

**Questions for the user**

1. **31.5's window (plan-31 D2).** Recommended: count context segments (session start or compaction to the next compaction) of 20+ prompts instead of sessions, keeping 400 prompts and 80 delivered per kind. No number has been scored yet, so the change is still blind. Otherwise the window runs past 800 or is invalid.
2. **U1's rate (Q85).** Recommended: set the 10% rate when 31.5's window closes, not at 400 prompts. Otherwise the last part of the window is a second regime.
3. **The transcript archive (L53: announced).** Recommended: announce it and start it now, incrementally, for refmatrix and cliquedb. Both 31.5 S0b and phase M read transcripts that are pruned at 30 days.
4. **For row 16's revision to put to you, with my lean:** agent files stay installed and `$.agent.register` waits for row 18; commands stay installer-generated under their bare names and the plugin ships skills and hooks; Agent and SendMessage stay textless on the ring on both transports until 21.5 phase B is unfrozen; the handoff stays pointer-and-gate on the mod path; 24.0 is kept but uses I1.b0's process timing for prefiltered entries.

Files: `/Users/tholley/claude_tools/refmatrix/workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.5-scan-prompt-block-measure.md`, `/Users/tholley/claude_tools/refmatrix/workflow/plans/plan-21-agent-context-usage-tasks/task-21.5-tool-used-signal.md`, `/Users/tholley/claude_tools/refmatrix/workflow/plans/plan-24-mod-transport.md` and `/Users/tholley/claude_tools/refmatrix/workflow/plans/plan-24-mod-transport-tasks/`.

{#rows-14-16-end}
