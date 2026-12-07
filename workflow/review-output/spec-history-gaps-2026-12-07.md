---
gmd: "0.1"
id: spec-history-gaps-2026-12-07
title: "Spec history gaps, 2026-12-07: what four unbuilt specs lost against their longer versions in history (hist-specs, L554)"
tags: [review, specs, history, plan-26, plan-29, plan-10, plan-35]
metadata:
  node_type: review
  created: 2026-12-07
---

# Spec history gaps, 2026-12-07 {#root}

rel: implements -> [[agent-brief-hist-specs]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: related-to -> [[task-26.5-memory-organise-verb]]
rel: related-to -> [[task-26.5-memory-organise-verb-2026-11-27]]
rel: related-to -> [[task-29.5-split-giant-modules]]
rel: related-to -> [[task-10.4-non-human-prompt-gate]]
rel: related-to -> [[task-1s-gmd-section-verb]]
rel: related-to -> [[task-35.4-section-verb]]
rel: related-to -> [[task-35.0-gmd-0-2]]
rel: related-to -> [[spec-gaps-2026-12-07]]

hist-specs (ch-architect), a read-only history diff (L554). Each pair is the longer text in
history against the current one, read at `master` `b5124e2f` and re-checked at `3761b6b4` (no
spec in scope changed between; 26.5 is the full redo merged at `84ddb663`).
Every detail the older text holds and the current one lacks is classed: **lost** (still needed,
missing: one line each, the old anchor, then the current anchor it belongs under), **dropped**
(a ruling, an answered question or a scope cut removed it) or **superseded** (code or a built task
settles it). Only lost items go to the authors. Rulings and questions were read in
`workflow/ledgers/` before any call of dropped. {#lead}

The orientation recall surfaced `feedback_spec_length_fits_the_work` (L550) and
`feedback_lean_process_reset` (L165), the rule that made these texts short. The pattern in what
was lost is the same in three of the four pairs: a hand-off whose receiver still points back at
the sender (26.5 and 27.5 on bug-202; 29.5 and 29.6 on the citation tool), and a test leg that
was the only thing able to fail a stated rule (1s's kept-item and fence legs, 29.5's re-export
patch census). Lines of the shape "X is Y's" were checked at Y. {#pattern}

## 26.5: the 2026-11-27 archive (1,789 lines) against the redo (664) {#t265}

rel: related-to -> [[task-27.5-cliquedb-at-session-boundary#r-202b-live]]

Compared against the 663-line full redo (arch-265 `a76118a7`, merged at `84ddb663`), not the
493-line text. Its ledger ([[task-26.5-memory-organise-verb#ledger]]) was checked line by line
against the rulings and questions, not taken as given ([[#t265-ledger-check]]). Two items are
lost; one ledger call is wrong (L-265-1). {#t265-lead}

**Lost**

- **L-265-1 (high): bug-202's existence check and its single-file force have no owner.** Old:
  [[task-26.5-memory-organise-verb-2026-11-27#r-202a]] and `#r-202b`; after Q114 the archive's
  [[task-26.5-memory-organise-verb-2026-11-27#bug202-amended]] still said "R-202a still runs first
  and is logged", and plan-26 still says "26.5 keeps the existence check"
  (`plan-26-memory-organisation.md:634`). The redo's ledger (`#r-202a`, `#r-202b`) hands both to
  27.5, but [[task-27.5-cliquedb-at-session-boundary#r-202b-live]] runs "only if 26.5's R-202a
  found the files" and runs "the single-file bridge that 26.5 built". Q114 = a moved only the
  build decision, not the read-only check. Nobody runs the check or writes
  `workflow/review-output/26.5-bug202-existence.log`, and in the "the rows belong" branch nobody
  builds `--force-rebridge`. Belongs under [[task-26.5-memory-organise-verb#needs-27]] (keep R-202a
  in 26.5, read-only, as the archive did), or 27.5 AC-5 is amended to run the check and build the
  flag itself; one of the two texts must change. {#l-265-1}
- **L-265-2 (low): the positive leg of the explicit-project test.** Old:
  [[task-26.5-memory-organise-verb-2026-11-27#fresh-project]] test (f), "`project=B`: the same
  result as (a)". The redo's R1 asserts only the refusal (`project=A`), so a verb that refuses
  every explicit `project` passes. Belongs under [[task-26.5-memory-organise-verb#d2-explicit]],
  R1's parameter list ([[task-26.5-memory-organise-verb#red-table]]). {#l-265-2}

**The ledger's "moved out or dropped" calls, checked** {#t265-ledger-check}

- **Holds:** bug-208 to fix-208 (Q312 = a, L551; fix-208 merged, below); the two parts (Q113 = a,
  then Q313 = a turns part 2 into its own spec); the reroute and every item filed under it
  (R-220b-f, `#r-220-every-dir`, AC-220, the routes table, `#fresh-routing`, `#fresh-refusal`,
  `#fresh-classifier`, `#fresh-job-error`, `#fresh-sync-plain`, `#fresh-callers`,
  `#fresh-bounds`) to bug-220's spec (Q313 = a, L551); R-220f's probe answered
  (`measurement-m2-cross-partition-rel-2026-11-29#answer` exists); the derive flip (P1): none
  here, since the redo edits no `_DERIVE_PASS_MODULES` file (`store.py:723`: `ingest.py`,
  `ingest_gmd.py`, `session_ingest.py`, `embedder.py`, `vectors.py` and the rest; `daemon.py`,
  `cli/` and `memory_layout.py` are in no pass's set); T2-O1 to bug-220's spec, T2-O3 to fix-208,
  T2-O4 to AC-7, T2-O5 to 26.8 AC-8 (present, Q115 = a); Q8 b (Q8 = a, POP row G22); P7 to 26.9
  (plan-26 `#rev-note-fresh`: "ruled at 26.9's entry rewrite", L301); P8 (ADR-0005 Accepted);
  P9 (Q113, then Q313); the revision rounds and approvals as history (L550), their rules being in
  the carried list, which the item-by-item read above confirms; the freshness proposals decided
  (L138, L162).
- **Wrong:** R-202a and R-202b to 27.5 under Q114 (L-265-1). Q114 = a moved only the decision to
  build `--force-rebridge`; T2-O2's "→ 27.5" is right for the live restore only.
- **Holds, with a note:** Q313's question text names bug-220 as "the bridge's twin purge loses an
  edge", the R-220f slice; the ledger sends the whole `#bug220-route` there, which matches L551
  ("bug-220 gets its own spec") and the redo's `#q2` ("written from the archive's
  `#bug220-route`"). That spec has no owner yet (the redo's SA-8; POP commit `58c313c2`), so
  everything filed under it waits on paper until one is named.

Also dropped, outside the ledger's list: the forced re-bridge of every save-state, now the
`mtype_repair` rows (Q315 = a); the caller's root as a slug candidate, now excluded (the
archive's P3, decided at L138). One inbound cite went stale with the renumbering:
`task-26.8-refmatrix-live-rollout.md:175` says "26.5 AC-8" for `--check`, which is the redo's
AC-6; the redo's `#needs-268` already sends 26.8 to its next pass. {#t265-dropped}

**Superseded:** R-208a-d and AC-208 by fix-208 (`b2010159`, merged at `3aca3122`; its summary names
a test for each of AC-208 (a)-(e)); `cctree.slug_for` (bug-342's amendment) by
`discovery.projects_slug` and `root_from_projects_slug` (`discovery.py:97-120`, moved by bug-389);
`gitrun.run_git` (29.3 slice a) is unbuilt (no `src/refmatrix/gitrun.py`), and the redo's
`#fresh-plan29` says the second to land adapts; the save-state line's file is `cli/state_cmds.py:18`,
not the archive's `cli/session_cmds.py`; viascope's prose-first order lives in 27.2a ("Runs
BEFORE"), the daemon-first step in 27.4 AC-0; 3.7 and bug-216 are merged. {#t265-superseded}

## 29b: task 29.5 at `a0ca8577` (1,579 lines) against the current text (583) {#t29b}

The old text's `cli` half (the click-tree map and gates G1-G3, the one-copy probe, R2's cli
rules, AC-4) is built (29.5a) and skipped. What is left is compared with the store, verbs and
daemon split. The old anchors are in `git show a0ca8577:workflow/plans/plan-29-code-quality-tasks/task-29.5-split-giant-modules.md`. {#t29b-lead}

rel: related-to -> [[task-29.6-citation-and-pin-repoint]]

**Lost**

- **L-29b-1 (high): pins in unbuilt specs, and who builds the citation tool.** Old `#r0` item 11,
  `#r8` items 2 and 5: R0 inventories every unbuilt spec's pin on a core (a qualified-name
  exemption such as `store.Store.rebuild_entities_indexes`, an AST scope keyed on `store.py`, a
  non-recursive `src/refmatrix/*.py` walk), because "a pin that points nowhere passes"; and a spec
  built after the split but before 29.6 re-points its own pins first. Current R0 11 lists `src/`,
  `scripts/`, `eval/`, `.claude/`, `mod/` and `docs/`, not `workflow/plans/`, and
  [[task-29.5-split-giant-modules#r9-after]] covers line citations only. Separately, current
  [[task-29.5-split-giant-modules#r8]] says the citation tool stays 29.6's, while
  [[task-29.6-citation-and-pin-repoint]] still depends on "29.5's `tools/repoint_citations.py`
  and its dry run" (its header and step 4, citing 29.5 `#ac-8`), so the tool has no builder.
  Belongs under [[task-29.5-split-giant-modules#r0]] item 11 and `#r9-after`; 29.6's spec needs the
  matching amendment. Next to rev-specs' [[spec-gaps-2026-12-07#t29b-citation-form]] (the form, not
  the pins); one owner can take both. {#l-29b-1}
- **L-29b-2 (medium): a test that patches a re-export must fail.** Old `#ac-3`, third must-fail
  case: "a synthetic test that patches a `refmatrix.<core>` attribute that is a re-export (so the
  patch would reach nothing) fails, naming it", for every family. Inventory 1 keeps names patched
  at the base in the core, but a test written after the split (34.1's, row 7's) that patches a
  re-exported helper reaches the callers that read it through the alias and silently misses the
  ones inside its own member. Not built in 29.5a (no such case in `tests/test_split_module.py` or
  `tests/test_import_layering_census.py`). Belongs under [[task-29.5-split-giant-modules#censuses]]
  (the member census row) and T7 ([[task-29.5-split-giant-modules#red-list]]). {#l-29b-2}
- **L-29b-3 (medium): R0 9 has no branch for a non-zero count.** Old `#r9-restamp` and `#ac-17`:
  if a fleet store holds a stamp under a pass name `_DERIVE_PASS_MODULES` does not map, the task
  stops before the store phase merges and reports the stores, names and counts; the stamp is never
  rewritten through `stamp_derive` or the `derive_stamp` op (that writes a history row for a derive
  that never ran), nor by 29.2's rehash (which leaves an unmapped name untouched); the lead chooses
  a user-gated re-derive through `rmx reingest`, or a release whose note names the stamps that will
  read `behind_code`; and R0 records whether this rmx still runs a pass of that name. Current R0 9
  says "Expected zero" and stops. Belongs under [[task-29.5-split-giant-modules#r0]] item 9 and
  [[task-29.5-split-giant-modules#r5]] item 3. {#l-29b-3}
- **L-29b-4 (medium): the surface dumps must be deterministic.** Old `#r4-gates` ("The dump is
  deterministic, and that is tested") and old AC-1's G1 leg: a default is written as a literal or
  its type's qualified name, never a bare `repr` (which carries an object address), and a test
  dumps an unchanged tree in two child processes and compares the bytes. The rule is built only in
  the click dump (`tools/split_module.py:814-823`, `val`); the new `Store`, op-table and verb
  surface dumps name defaults with no rendering rule, and T5 has no determinism case. Belongs under
  [[task-29.5-split-giant-modules#r4-gates]] (the family's surface row) and T5. {#l-29b-4}
- **L-29b-5 (low): a coupling the tool cannot express.** Old `#r3`, last bullet, and the old red-gate
  bullet: "a fix that the move makes necessary and the tool cannot make is its own commit, before
  the move, with its own test". Current [[task-29.5-split-giant-modules#r4-red-stops]] allows only
  a tool fix, and `#r4-drop` then drops the whole phase. Say whether a preparatory commit is
  allowed or the phase drops. {#l-29b-5}
- **L-29b-6 (low): named plants for the gates T1-T9 do not cover.** Old AC-1 and mutations 11-12:
  a one-character edit to `pagerank.py` fails the pass-module gate; a test failing with a different
  E line fails the phase-set and full-suite comparison; the ceiling's 3,001-line plant sits in a
  subpackage, so a non-recursive census fails it. Current [[task-29.5-split-giant-modules#ac-1]]
  names T1-T9 and T5 only, and the ceiling row's plant says "a 3,001-line new module" with no
  location ([[task-29.5-split-giant-modules#censuses]]). {#l-29b-6}
- **L-29b-7 (low): the deploy note on `code_hash`.** Old `#r0` item 8 and `#r5` item 4: the union
  hash `rmx derive status` prints (`cli/catalog_cmds.py:655`) changes once, and the deploy note
  says nothing compares against it. Current R5 3 states the change; the deploy note in
  [[task-29.5-split-giant-modules#r9]] item 3 does not, so an operator reads it as a stale store.
  {#l-29b-7}
- **L-29b-8 (low): when the after-count is taken.** Old `#r9-store-event` step 6 and `#ac-15`:
  count again only when the daemon reports no sync or ingest job and an empty change queue, read
  twice a minute apart, and record that status line. Current
  [[task-29.5-split-giant-modules#r9-store-event]] says "count again after the sync" (29.5a's
  short form has the same gap). {#l-29b-8}

**Dropped:** a suite run around every commit, G6's watcher-out merge gate and the long store-event
procedure (L355 (b), L509: the full suite equal before and after; D23's short form); the derive
digest, G11 and AC-16 (L355 (b); current R5 4); R6's private-name census, its pass-module rows and
AC-6 (L355 (b); current R6); "released alone, with its own go" (L549: first in 0.95.0); the ADR
written first (ADR 0006 and its amendment, L532 Q270). {#t29b-dropped}

**Superseded:** the dev MCP server's reconnect after a merge (the mod, served over the daemon;
CLAUDE.md `#mcp-servers`); the duckdb 1.5.3 baseline wait (decided); `tests/tiering.py`'s
`ALWAYS_FILES` row (verify runs are lane runs, rule 9; `scripts/ptest.py:715` only validates the
list); the 29.2 `typing_store` host (unbuilt; current R5 1 accepts it); `test_bug212_r4_red.py`'s
re-key (folded into `tests/test_git_hooks_and_store_guard.py:1741`, covered by inventory 3); the
tool's refusal of a member over the ceiling (current SA-9 checks `plan`'s projection against the
real file at each phase's end, and phase 4 lands the census). {#t29b-superseded}

## 10.4: the text at `ff8ca4dc` (329 lines) against the current one (269) {#t104}

The shrink is Q10 (plan-10 decisions log, L23: no separate gate, the same dedupe as a human
prompt), which removed the gate, the policy table and the A/B. Two details outlived it. The old
anchors are in `git show ff8ca4dc:workflow/plans/plan-10-injection-dedup-tasks/task-10.4-non-human-prompt-gate.md`. {#t104-lead}

**Lost**

- **L-104-1 (medium): the per-family telemetry report has no requirement.** Old `#r4` and AC-4:
  `rmx telemetry --context` shows, per surface, the counts by family, and an AC reads it. Current
  [[task-10.4-non-human-prompt-gate#files]] still lists `telemetry.py` ("`prompt_family` in the
  reports"), but no R and no AC says which report, its shape, or a test; R5's "after" counts have
  no named source. Belongs under [[task-10.4-non-human-prompt-gate#r3]] and AC-2. {#l-104-1}
- **L-104-2 (medium): where the recall row's family is computed.** Old `#files`: "No verb
  parameter is added (25.2's `gate_thin_prompt` carries it), so verb parity is unchanged". 25.2 is
  not built (`prompt_gate` and `gate_thin_prompt` are absent from `src/`), and current R3 says only
  that `memory recall --stdin-json` "computes `ambient_family(prompt)` once" and labels the
  `prompt_recall` row "through `_RecallCall`". Say whether the verb computes the family from the
  query it receives (no new parameter) or the CLI passes it (a new verb parameter: parity rows and
  schema hashes change). Belongs under [[task-10.4-non-human-prompt-gate#r3]] and `#files`.
  {#l-104-2}

**Dropped:** n5 and R2 (the gate), n11 and R3 (`NON_HUMAN_POLICY`), curator status through the
policy, R6's pre-ship offline precondition, AC-2, AC-3, AC-5, AC-6 and AC-8b, the dependency on
25.2 (Q10); R7's live A/B, `arms.py` and AC-8d (Q10, and Q14 under L83: no live leg); R5's
delivered-unit and bytes-per-prompt legs (Q10: nothing is gated, so nothing to measure).
{#t104-dropped}

**Superseded, and stale in the current text:** `cli.py:1981` and `:2139` are now
`cli/focus_cmds.py:740` (`_is_ambient_prompt`, re-exported at `cli/__init__.py:2374`), `stm.py:108`
is `:111`, and the Files row `src/refmatrix/cli.py` is the `cli/` package (29.5a). Not history,
but a builder needs the re-point. {#t104-superseded}

## 1s (283 lines) as the source of 35.4 and 35.0 D3-D4 {#t1s}

[[task-35.4-section-verb#carry]] tables every 1s item, and its calls hold; 1s D2's doc walk and
D5's scope are carried by reference, and 1s stays the text they point at. The losses are three
test legs that went to 35.0's B rows without arriving. {#t1s-lead}

**Lost**

- **L-1s-1 (medium): naming a kept item is refused, and nothing tests it.** Old 1s R8
  ([[task-1s-gmd-section-verb#red-table]]): "naming a kept item is refused". The rule is in
  [[task-35.0-gmd-0-2#d4-replace]] step 4, but 35.0 B3 asserts only the refusals and "the first
  three apply once named", and 35.4 R5 tests names that apply. Belongs under 35.0 B3
  ([[task-35.0-gmd-0-2#red-table]]). {#l-1s-1}
- **L-1s-2 (low): the fence case, named.** Old 1s R8: "the fence case is refused, named or not".
  35.0 B3 keeps the unclosed fence but not its named variant, so nothing asserts that naming the
  anchors a fence swallows (the `6b6a610` shape) never lets the fence through. Belongs under
  35.0 B3. {#l-1s-2}
- **L-1s-3 (medium): two lint legs.** Old 1s R10: a new `[[bdoc#nosuch]]` (a cross-doc
  `dangling-anchor`) is refused, and "a doc with a warning elsewhere still applies". 35.0 B4 has
  neither: a toolkit that widens the `dangling-doc` exception to `dangling-anchor` passes, and
  nothing pins "findings that were already there never block" or the line-number masking of
  [[task-35.0-gmd-0-2#d4-replace]] step 5 (plant the finding below the span and change the span's
  line count). Belongs under 35.0 B4. The second leg also catches rev-specs'
  [[spec-gaps-2026-12-07#t350-path-mask]] (a path in a message reads as new); one test serves both.
  {#l-1s-3}

**Dropped:** 1s R10's "lint: not run" and Q-b (35.4 Q2 = Q300: a missing toolkit is refused); the
verb-side `VerbArgsError` on a missing `base` (now the toolkit's refusal after its no-op check,
35.4 `#carry`); `parse_gmd` as the graph-diff parser (35.0 D4 step 4: lint's `parse_doc`, with
the reason); the CLI's `root=_cli._root()` (35.4 D2: the `rules check` form, with the reason);
Q-g (L524). {#t1s-dropped}

**Superseded:** 1s Files' `CLI_WIRING (calls)` row (`verbs.py:5179-5184` derives every `calls`
entry from `CLI_MAP`); the difflib suggestion, which 35.4 `#carry` marks "drops unless the toolkit
prints one", is printed by 35.0 D3 and asserted by B8, so that `#carry` line is stale.
{#t1s-superseded}
