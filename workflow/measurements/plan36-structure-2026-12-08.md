---
gmd: "0.1"
id: plan36-structure-2026-12-08
title: "Plan 36's structure blocks and the relational form, replayed and pre-registered (L616 (2))"
tags: [measurement, context, plan-36, injection, replay, structure, format]
metadata:
  node_type: measurement
  status: provisional
  created: 2026-12-08
---

# Structure blocks and the relational form: would they have named what the author missed? {#root}

rel: implements -> [[agent-brief-meas-struct]]
rel: derives-from -> [[plan36-confirm-2026-12-08]]
rel: depends-on -> [[plan36-replay-2026-12-07#method]]
rel: depends-on -> [[plan36-rows-ext-2026-12-08]]

**Question (L616 (2)).** The user proposed a GMD outline or a tldr map of the files being worked
on, and "context in relational form". Two questions, replayed: (1) does the split block SP
reach more or fewer of the 89 rows when its items are typed edges instead of gist lines; (2)
would an event-time block built from the files touched at the event (a tldr map, a GMD outline,
the `rmx context` bundle) have named the caller or sibling an SA-3 finding says was missed, or
the target a broken link should have named, more often than the touched files' names alone?
The pre-registration ([[#prereg]]) was committed at `1220dac2`, before any arm ran; the results
follow it. {#question}

## Answer {#answer}

- **No structure block passes.** Under the pre-registered rule neither the tldr map nor the GMD
  outline beats the touched files' names at 2 or 4 KB (no gate test is rejected; the smallest p
  is 0.125). The `rmx context` bundle was not run ([[#prereg-arms-list]]). Nothing joins 36.5
  as an event-time block on this evidence.
- **The tldr map names 4 of 24 SA-3 events at 4 KB** (2 at 1 and 2 KB); 19 events have a
  qualname target it could name. The GMD outline names none: a touched doc's `rel:` edges never
  pointed at a missed doc. On the 6 lint rows the outline names the right target in 4 at 4 KB
  against the names' 1 (3 : 0, p = 0.25); 6 rows cannot pass a Holm bar.
- **The relational form costs reach at every budget.** The lesson block holds about half the
  items (13 against 29 at 4 KB) and reaches 15 of 89 rows against the gist form's 32 (17 : 0,
  p = 0.00002); at 1 and 2 KB, 5 against 11 and 8 against 15. It reached no row the gist form
  missed. In the structure blocks it is equal or lower (tldr map 2 against 4 at 4 KB; outline
  equal).
- **The gist form reproduces the confirmation exactly:** SP reaches 11, 15 and 32 of 89 at 1,
  2 and 4 KB, every row's bits equal to `run-output-confirm-lexical.txt`.
- **The start block's B is 6 KB** under the addendum's reading of the rule (A3), on SP-36.1 and
  on SP: 8 KB beats 4 KB (SP-36.1 37 against 28, 9 : 0, p = 0.0039), and 8 KB does not beat
  6 KB (37 against 32, p = 0.063). 6 KB does not itself beat 4 KB (p = 0.125). If 8 against
  4 KB is only reported, not part of the rule, **B is 4 KB** ([[#results-a3-list]]).
- **SP-36.1 (36.1's area table) reaches fewer rows than SP** at every budget (28 against 32 at
  4 KB, 32 against 39 at 6 KB), descriptive.

{#answer-list}

## Pre-registration {#prereg}

### Rows {#prereg-rows}

- **Lesson rows:** the confirmation's 89 in-pool rows, inputs and wrapper unchanged
  ([[plan36-confirm-2026-12-08#prereg-rows]]); `confirm.py` supplies `rows.tsv` and both gist
  files. Inputs rebuilt 2026-12-08 in this agent's scratchpad: a copy of the memory dir without
  save-states (548 files) and the Agent-call prompts re-extracted by `extract_prompts.py` from a
  copy of the transcripts (1,022 calls, 648 keys; the confirmation had 1,014 and 645).
- **SA-3 rows** (`plan36-structure-2026-12-08/sa3-rows.tsv`, built by `sa3_rows.py`, blind to
  every arm): every finding record in `workflow/bullshit/findings/` whose `question` names
  SA-3 (48). A row needs its report's range `base..head` and a fix commit (the first
  `fixed <sha>` in its `evidence`) that is not a merge and is not inside the range. 18 drop: no
  range 5 (0910-B1, 0920-B2, i1b3-r1-B2, i1b3-r1-B3, i1g-early-B1), no fix sha 3 (267-B2,
  267e-B1, b318-r1-B2), the fix a merge 3 (0930-B3, h1c1-r1-B1, u1-r1-B4), no target outside
  the event 7 (0900-c-B1, 0900-r1-B2, 634-B3, b325-r1-B2, i1b1-r1-b-1, i1c-c-B1, t02-r1-B2).
  30 rows remain; rows that share one range and one fix are one event, so the unit is the event:
  **24 events**. The registry adds none: `SA-3` appears twice in `workflow/bug_registry.md`,
  both in a fix's census text, neither a miss reason.
  - **The event** is the author's edit: the touched files are `git diff base..head`'s, ordered
    by lines changed, most first; the tree is `head`.
  - **Targets** (what the author missed, read from the fix, mechanically): each file the fix
    changed that the range did not touch is a file target; for a `.py` file the range did
    touch, each qualname whose old lines the fix changed, less those the range's own diff
    changed, is a qualname target. Not targets: `tests/`, generated files
    (`.claude/rmx-instructions.json`, `.prefilter`, `.claude/settings.json`,
    `.claude/rmx-hooks.json`, `templates/VERSIONS.json`), `handoff.md`, and `workflow/` except
    its top-level process docs (registries and the POP excluded).
- **Doc-edit lint rows** (`plan36-structure-2026-12-08/lint-rows.tsv`, built by `lint_scan.py`,
  `lint_fix.py` and `lint_rows.py` from the transcript copy, blind to every arm): a
  `dangling-anchor`, `dangling-local` or `dangling-doc` lint error on a repo `.md` the same
  transcript had edited before the error, whose replacement link a later edit in that
  transcript names (the first new link to the same doc, or the first new link in an edit whose
  old text held the broken one). 1,552 lint error lines were read; most are `dangling-doc`
  warnings on memory ids, planted probes, or pre-existing links; of the own-edit ones, most were
  fixed by removing the link, adding the anchor, or a write the scan cannot pair. **6 rows**.
  The check ledger's 79 `gmd-lint` stops name no file or link, and git history holds few landed
  broken links (a stopped commit never lands), so neither adds a row.
  - **The event** is the edit that broke the link: the touched files are the paths the
    transcript edited before the error, most recently edited first; each file's content is its
    blob at the first first-parent `master` commit at or after the error that holds it, with the
    replacement link put back to the broken one in the erroring doc (first occurrence).
  - **Target:** the replacement link (`doc`, `doc#anchor`, or `#anchor` in the erroring doc).

{#prereg-rows-list}

### Arms and forms {#prereg-arms}

1. **The lesson block.** SP exactly as the confirmation ran it (S's half and R1u's half,
   `lexical.fill_split`), imported, not copied (`lessonfmt.py`). **Gist form** is `arms.line_of`
   (`- <gist> (<id>)`). **Relational form** renders each item as typed edges, one per line:
   `<id> rule <gist>`, then up to two of the item's own `rel:` edges (`<id> <verb> <target>`),
   then up to two `<id> applies-to <path>` (the repo paths its text names, first occurrence
   first; a registry row's are its Files cell's). Same items, same orders, same header bytes; an
   item enters whole or not, and each half stops at its first item that does not fit.
2. **Structure blocks** (`struct.py`), each filled line by line to the budget after the lesson
   block's header bytes (43 B), stopping at the first line that does not fit:
   - **N, the baseline:** the touched paths, one per line. It is what the author has at no cost.
     It names a path, and a doc by its file stem.
   - **T, the tldr map:** `tldr extract` (tldr 1.5.2) of each touched `.py`, `.ts` or `.js` file:
     its functions, classes and `Class.method`s in line order, and each one's intra-file callees
     (`call_graph.calls`). Gist: a `<path>` line, then `  <qualname> -> <callee>, …`.
     Relational: `<path> defines <qualname>`, `<qualname> calls <callee>`. It names
     `(path, qualname)` by its definition and `(path, callee)` by a call.
   - **O, the GMD outline:** each touched `.md`: headings with anchors, other `{#anchor}`s, and
     `rel:` edges, in document order (fenced code skipped). Gist: a `<path> (<id>)` line, then
     `  ## <heading> {#a}`, `  {#a}`, `  rel: <verb> -> [[t]]`. Relational: `<doc>#<a> heading
     <text>`, `<doc> has <doc>#<a>`, `<owner> <verb> <t>` (the owner is the nearest anchor above).
     It names a doc by its header, `doc#a` by an anchor, and a `rel:` target as written.
   - **The `rmx context` bundle: not run.** It has to come from `rmx context` on a store of the
     tree at each event. One full-tree `rmx ingest` of one cut (deployed rmx, a short `mktemp`
     root, `rmx init --no-hooks --no-agents` first) ran past 18 minutes at 5 GB before it was
     stopped; a fresh tree has no tldr cache, so code symbols also need `tldr warm` (99 s), and
     an `src`-only ingest holds 193 file entities, on which `rmx context <path>` falls to its
     grep floor. 30 events at that cost do not fit the time box, so the third block is left out,
     as the brief allows ([[agent-brief-meas-struct#arms]] item 3).
   - Budgets 1, 2 and 4 KB. Contents come from git blobs at the event (`git show`), written
     under the scratchpad for `tldr`; no worktree, no store.

{#prereg-arms-list}

### Reach {#prereg-reach}

- **Lesson block:** the block holds the row's prior (the harness's rule).
- **SA-3:** the block names a target: a qualname target `(path, Q)` when a line names `(path,
  Q)` or `(path, last part of Q)`; a file target when a line names its path, or (a `.md`) a
  header or `rel:` target equal to its frontmatter id, `name`, stem or skill directory.
- **Lint:** a `doc#a` target when an anchor line names it or a `rel:` edge targets it exactly; a
  `doc` target when a header names the doc or a `rel:` edge targets it; `#a` as the erroring
  doc's `doc#a`. N names a `doc` target only by a touched file's stem.

{#prereg-reach-list}

### Tests {#prereg-tests}

Every test is a paired exact McNemar (two-sided binomial over the discordant rows); a test
passes when it is rejected and its first arm reaches more rows. {#prereg-tests-lead}

- **Gate family, Holm at 0.05, 8 tests:** T-gist against N and O-gist against N, at 2 and 4 KB,
  on the SA-3 events and on the lint rows.
- **Reported, not gated (one family, Holm at 0.05, 16 tests):** T-rel and O-rel against N, and
  T-rel against T-gist and O-rel against O-gist, at 2 and 4 KB, on both row sets.
- **The lesson block, reported, not gated:** SP relational against SP gist at 1, 2 and 4 KB, on
  the 89 rows; and the new 43 rows' counts beside them.
- **Descriptive:** reach with Wilson 95% intervals for every arm, form and budget; for each
  pair, the rows both reach; median bytes, lines held and lines available.

{#prereg-tests-list}

### Decision {#prereg-decision}

- **A structure block passes** only if one of its two gist-form gate tests on either row set
  (2 or 4 KB) passes under Holm. A block that passes joins 36.5 as an event-time block
  (L616 (3)); one that fails does not.
- **The relational form is reported, not gated** (L616 (3)): it ships with a live A/B either way.
- **The lesson block's gist form must reproduce** the confirmation's SP: 11, 15 and 32 of 89 at
  1, 2 and 4 KB, row for row against `run-output-confirm-lexical.txt`. Any difference is
  reported first, before the relational numbers.

{#prereg-decision-list}

### Known when writing {#prereg-known}

- The confirmation's results ([[plan36-confirm-2026-12-08#answer]]). Its `replay` and `arms`
  stages were re-run on the rebuilt inputs to rebuild `replay-results.json` and
  `arms-results.json` (the lesson script reads neither, but the inputs are checked by them):
  both print the committed outputs line for line, except the replay output's A1 graph-scoped
  section (this run built no `graph_map.tsv`, which SP does not use). No SP, structure or
  relational arm has run.
- The row sets, their targets and their touched files (counts above); no block was rendered.
- **Power, stated in advance.** N cannot name an SA-3 target: a file target is untouched by
  construction and N names no qualname. So an SA-3 gate test is k : 0, and passes at its Holm bar
  only with k >= 9 of 24 (9 : 0 gives p = 0.0039; 8 : 0 gives 0.0078, over the first bar
  0.00625). The lint rows are 6, so 6 : 0 gives p = 0.031 and no lint test can pass under Holm;
  they are reported for what they show.
- The targets are mechanical: a fix commit can change files beyond the missed site (a fold that
  also fixes an unrelated row), which adds targets the author never missed. This favours every
  structure block alike and is not corrected.

{#prereg-known-list}

### Addendum A1-A3: the start block at 1 to 8 KB and SP-36.1 (2026-12-08) {#prereg-a3}

rel: implements -> [[agent-brief-meas-struct#amendments]]

**When.** The lead's A1 and A2 reached the brief at 23:27 and 23:30, before `#prereg` was
committed (`1220dac2`, 23:47), but this agent had not re-read the brief, so they were not in it;
A3 came at 23:47. This addendum is committed before any arm below runs. **Already seen when it
was added:** SP gist and SP relational at 1, 2 and 4 KB on the 89 rows ([[#results-lesson]]),
the structure blocks' results ([[#results-struct]]), and the confirmation's B0 (5, 11, 17 of 89
at 1, 2, 4 KB). **Not seen:** any arm at 6 or 8 KB, and SP-36.1 at any budget. {#prereg-a3-when}

- **Arms** (`startblock.py`), on the 89 rows at 1, 2, 4, 6 and 8 KB (the split is half and
  half: 3 + 3 KB at 6, 4 + 4 KB at 8):
  - **SP** gist and **SP relational**, as above;
  - **SP-36.1** (A1): SP with 36.1's starting table ([[task-36.1-code-areas#starting-table]],
    read from this clone's HEAD) in place of `replay.py`'s `area_of` and cue. A path's area is
    its most specific glob's (D2; a tie, a `shared` file, `process` or `gmd-docs` is no area).
    The cue's files follow D6: the prompt and its brief at the cut, `replay.py`'s path tokens
    plus a bare basename that is one tracked file and a `<stem>.<Name>` whose stem is one
    module, then one hop to every named file matching the table's `specs` globs. An item's
    areas are its text's paths through the same table. The R1u half is SP's, unchanged;
  - **B0**: every pool item by strength (`arms.fill`).
- **Tests.** The B family, Holm at 0.05, 12 tests: for each of SP, SP relational, SP-36.1 and
  B0, 6 against 4 KB, 8 against 6 KB and 8 against 4 KB, paired exact McNemar; a larger budget
  beats a smaller when its test is rejected under Holm and it reaches more rows.
- **The B rule** (fixed by the lead and the user, A3): **B is the smallest of 4, 6 and 8 KB that
  no larger budget beats**, decided on SP-36.1, SP beside it. 4 KB is beaten by 6 or 8 KB, 6 KB
  by 8 KB.
- **Descriptive:** SP-36.1 against SP at each budget (paired exact McNemar, A1); relational
  against gist at 6 and 8 KB; reach with Wilson intervals; the mean bytes each block fills per
  author and the mean items held. **Checks:** SP and SP relational at 1, 2, 4 KB equal
  [[#results-lesson-table]]; B0 equals the confirmation's 5, 11, 17.

{#prereg-a3-list}

## Results {#results}

Run outputs: `plan36-structure-2026-12-08/run-output-lessonfmt.txt` and
`run-output-struct.txt` (ids, counts, bytes and p-values only). {#results-lead}

### The lesson block on 89 rows {#results-lesson}

| form | 1 KB | 2 KB | 4 KB | new rows (of 43) 1 / 2 / 4 KB | items held (median) 1 / 2 / 4 KB |
|---|---|---|---|---|---|
| SP gist | 11 [0.07, 0.21] | 15 [0.10, 0.26] | 32 [0.27, 0.46] | 5 / 8 / 13 | 6 / 14 / 29 |
| SP relational | 5 [0.02, 0.12] | 8 [0.05, 0.17] | 15 [0.10, 0.26] | 2 / 4 / 8 | 3 / 6 / 13 |

{#results-lesson-table}

| relational vs gist | relational only : gist only | both | p |
|---|---|---|---|
| 1 KB | 0 : 6 | 5 | 0.031 |
| 2 KB | 0 : 7 | 8 | 0.016 |
| 4 KB | 0 : 17 | 15 | 0.00002 |

{#results-lesson-pairs}

- **Reproduction first:** 0 of 89 rows differ from the confirmation's SP bits.
- Every row the relational form reaches, the gist form reaches too. Its edges (one `rule` line,
  up to two `rel:` and two `applies-to` lines) about double an item's bytes, so the block holds
  half the items and the priors lower in either half fall out.

{#results-lesson-list}

### The start block at 1 to 8 KB (A1-A3) {#results-a3}

`run-output-startblock.txt`. The checks hold: SP 11, 15, 32 and SP relational 5, 8, 15 at 1, 2,
4 KB as above, and B0 5, 11, 17 as the confirmation's. {#results-a3-lead}

| arm | 1 KB | 2 KB | 4 KB | 6 KB | 8 KB | new rows (of 43) at 4 / 6 / 8 KB |
|---|---|---|---|---|---|---|
| SP | 11 | 15 | 32 [0.27, 0.46] | 39 [0.34, 0.54] | 42 [0.37, 0.57] | 13 / 16 / 16 |
| SP relational | 5 | 8 | 15 [0.10, 0.26] | 18 [0.13, 0.30] | 27 [0.22, 0.41] | 8 / 9 / 11 |
| SP-36.1 | 10 | 13 | 28 [0.23, 0.42] | 32 [0.27, 0.46] | 37 [0.32, 0.52] | 11 / 13 / 14 |
| B0 | 5 | 11 | 17 [0.12, 0.28] | 27 [0.22, 0.41] | 36 [0.31, 0.51] | 9 / 15 / 22 |

{#results-a3-table}

Mean bytes filled per author's block at 1, 2, 4, 6 and 8 KB: SP 939, 1,966, 4,021, 6,074,
8,125; SP relational 846, 1,879, 3,945, 5,986, 8,054; SP-36.1 942, 1,963, 4,015, 6,068, 8,119;
B0 940, 1,970, 4,027, 6,064, 8,110. Mean items held at 4 / 6 / 8 KB: SP 28.7 / 43.6 / 58.3,
SP relational 12.6 / 19.1 / 26.0, SP-36.1 28.9 / 43.4 / 57.9, B0 30.8 / 46.5 / 62.8.
{#results-a3-bytes}

| B family, Holm at 0.05 | larger : smaller only | p | bar | result |
|---|---|---|---|---|
| B0 8 vs 4 KB | 19 : 0 | < 0.00001 | 0.0042 | larger beats |
| SP relational 8 vs 4 KB | 12 : 0 | 0.00049 | 0.0045 | larger beats |
| SP 8 vs 4 KB | 10 : 0 | 0.0020 | 0.0050 | larger beats |
| B0 6 vs 4 KB | 10 : 0 | 0.0020 | 0.0056 | larger beats |
| SP relational 8 vs 6 KB | 9 : 0 | 0.0039 | 0.0063 | larger beats |
| SP-36.1 8 vs 4 KB | 9 : 0 | 0.0039 | 0.0071 | larger beats |
| B0 8 vs 6 KB | 9 : 0 | 0.0039 | 0.0083 | larger beats |
| SP 6 vs 4 KB | 7 : 0 | 0.016 | 0.0100 | not rejected |
| SP-36.1 8 vs 6 KB | 5 : 0 | 0.063 | 0.0125 | not rejected |
| SP-36.1 6 vs 4 KB | 4 : 0 | 0.125 | 0.0167 | not rejected |
| SP 8 vs 6 KB | 3 : 0 | 0.250 | 0.0250 | not rejected |
| SP relational 6 vs 4 KB | 3 : 0 | 0.250 | 0.0500 | not rejected |

{#results-a3-family}

- **B = 6 KB, on SP-36.1 and on SP.** 4 KB is beaten (8 against 4 KB is rejected), and 6 KB is
  not (8 against 6 KB is not). 6 KB is chosen because nothing larger beats it, not because it
  beats 4 KB: SP-36.1 at 6 against 4 KB is 4 : 0, p = 0.125.
- **The B rule has two readings; they give different answers.** The addendum puts 8 against
  4 KB in the family and lets it beat 4 KB, as A2 placed it ("in the Holm family"). The lead's
  A3 message reads "6 vs 4 and 8 vs 6 (8 vs 4 reported)". If 8 against 4 KB is only reported,
  the family is 8 tests, and no 6-vs-4 or 8-vs-6 test is rejected for SP-36.1 or SP (SP 6 vs
  4 KB p = 0.016 against a bar of 0.010). **B is then 4 KB** for both. The lead decides which
  reading the rule meant; the data cannot.
- **SP-36.1 reaches fewer rows than SP at every budget**: 28 against 32 at 4 KB (0 : 4,
  p = 0.125), 32 against 39 at 6 KB (1 : 8, p = 0.039), 37 against 42 at 8 KB (0 : 5,
  p = 0.063); descriptive, no correction. SP's area map was built with the first 46 rows in
  view, so the comparison favours SP.
- **B0 grows the most with bytes** (17, 27, 36 at 4, 6, 8 KB) and at 8 KB reaches more of the
  new rows than SP (22 against 16 of 43).
- The relational form stays far behind at 6 and 8 KB (18 against 39, 27 against 42; never a
  row the gist form misses).

{#results-a3-list}

### The structure blocks {#results-struct}

Reach with Wilson 95% intervals; the SA-3 set is 24 events, the lint set 6 rows.

| arm | SA-3 1 KB | SA-3 2 KB | SA-3 4 KB | lint 1 KB | lint 2 KB | lint 4 KB |
|---|---|---|---|---|---|---|
| N (names) | 0 [0.00, 0.14] | 0 [0.00, 0.14] | 4 [0.07, 0.36] | 1 [0.03, 0.56] | 1 | 1 |
| T gist (tldr map) | 2 [0.02, 0.26] | 2 | 4 [0.07, 0.36] | 0 [0.00, 0.39] | 0 | 0 |
| T relational | 2 | 2 | 2 [0.02, 0.26] | 0 | 0 | 0 |
| O gist (GMD outline) | 0 | 0 | 0 [0.00, 0.14] | 2 [0.10, 0.70] | 3 [0.19, 0.81] | 4 [0.30, 0.90] |
| O relational | 0 | 0 | 0 | 2 | 3 | 4 |

{#results-struct-table}

- **Rows reached at 4 KB.** N on SA-3: `0900-r1-S3`, `0931-r1-B2`, `h1c2-c-B3`, `h1c2-r1-B1`.
  T gist on SA-3: `311-r1-B1`, `g11a-B2`, `h1c2-c-B3`, `i1c-r4-B1` (both with N: `h1c2-c-B3`);
  T relational: `h1c2-c-B3`, `i1c-r4-B1`. O on lint (both forms): `586-red-notes`,
  `green-0930r`, `task-10.3` and `task-36.9` (both with N: `green-0930r`, whose touched set
  holds `bug_registry.md`). Neither block reaches `bsd-0931-p2` (`process-v2#review`, an
  untouched doc) or `pop-rewrites` (`plan-of-plans#freeze-rule`).
- **What the blocks could reach.** 19 of the 24 events have a qualname target in a touched file
  (the only kind the tldr map can name), 5 a `.md` target, 8 an untouched code file. The touched
  sets are large (median 52 files, the tldr map's median 1,103 lines available), so a 4 KB map
  holds the first few files by lines changed (median 125 lines).

{#results-struct-list}

### Gate family, Holm at 0.05 {#results-gate}

| test | first : second only | both | p | Holm bar | result |
|---|---|---|---|---|---|
| SA-3 O gist vs N, 4 KB | 0 : 4 | 0 | 0.125 | 0.0063 | not rejected |
| lint O gist vs N, 4 KB | 3 : 0 | 1 | 0.250 | 0.0071 | not rejected |
| SA-3 T gist vs N, 2 KB | 2 : 0 | 0 | 0.500 | 0.0083 | not rejected |
| lint O gist vs N, 2 KB | 2 : 0 | 1 | 0.500 | 0.0100 | not rejected |
| SA-3 T gist vs N, 4 KB | 3 : 3 | 1 | 1.000 | 0.0125 | not rejected |
| SA-3 O gist vs N, 2 KB | 0 : 0 | 0 | 1.000 | 0.0167 | not rejected |
| lint T gist vs N, 2 KB | 0 : 1 | 0 | 1.000 | 0.0250 | not rejected |
| lint T gist vs N, 4 KB | 0 : 1 | 0 | 1.000 | 0.0500 | not rejected |

{#results-gate-table}

The reported family (relational vs N, relational vs gist, 16 tests) rejects nothing either; the
smallest p is 0.125 (SA-3 O relational vs N, 4 KB). {#results-gate-note}

## Decision {#decision}

- **The tldr map does not pass; the GMD outline does not pass.** No gate test is rejected, so
  neither joins 36.5 as an event-time block (L616 (3)).
- **The `rmx context` bundle was not measured** ([[#prereg-arms-list]]).
- **The relational form**, reported and not gated, reaches fewer rows than the gist form in the
  lesson block at every budget and never more in a structure block.

{#decision-list}

## Deviations {#deviations}

- **`struct.py` is `structblocks.py`.** Run from its own directory, a script named `struct.py`
  shadows Python's `struct` module, so `lessonfmt.py`'s numpy import loaded it and stopped before
  any arm ran. It was renamed; no line of its logic changed. The pre-registration names the old
  file name.
- **The power statement was wrong.** [[#prereg-known-list]] says N cannot name an SA-3 target.
  It can, under the registered reach rule: a `.md` target is named by a touched file's stem, and
  every `SKILL.md` has the stem `SKILL`, so N names `0931-r1-B2`, `h1c2-c-B3` and `h1c2-r1-B1`
  through an unrelated touched skill; `0900-r1-S3`'s target is the template twin of a touched
  agent file. The rule was not changed. **Post hoc**, outside every test: with a `SKILL.md`
  named by its directory only, N reaches 1 SA-3 event at 4 KB (`0900-r1-S3`), and T gist
  against it is 4 : 1 (p = 0.375) and O gist 0 : 1. The decision does not change.
- The `replay` and `arms` stages were re-run before the pre-registration to rebuild their
  inputs ([[#prereg-known-list]]); no other stage was run.
- **A1 and A2 missed the first pre-registration.** They were in the brief before `1220dac2`
  but not read until after the first results; they and A3 entered as the dated addendum
  [[#prereg-a3]] (`069d98b3`), which names what had been seen. SP-36.1 and every 6 and 8 KB arm
  ran only after it.

{#deviations-list}

## What this can and cannot show {#limits}

- **n is small.** 24 SA-3 events and 6 lint rows; no lint test could pass under Holm, as stated
  in advance. A block that helps on a minority of events (the tldr map's 4 of 24) cannot be
  told from none here.
- **Correlated authors and ranges.** Several events share an author or a feature (the three
  h1c2 events share one range), and McNemar treats them as independent.
- **Mechanical targets.** A target is what the fix changed outside the event, so a fold that
  fixed something else adds targets the author never missed, and an in-file sibling the fix
  did not change is not a target. This favours every structure block alike.
- **Touched order decides.** A block holds the first files by lines changed; a range of 50 or
  more files fills 4 KB with its largest files. A block keyed to the file being edited at the
  moment (one file, not the range) is a different arm and was not measured.
- **The lint rows are those a transcript can pair** (a later edit names the replacement link):
  6 of the 1,552 lint errors read, a narrow and possibly unrepresentative set.
- **Reach is not use**, as in [[plan36-replay-2026-12-07#deviations-list]]: a block that names
  the sibling does not show the author would have checked it.
- **The relational form tested is one design** (the gist kept as a `rule` edge, plus up to four
  edges). A relational form without the gist would hold more items and say less; it was not
  run.

{#limits-list}

## Files {#files}

- `plan36-structure-2026-12-08/lessonfmt.py`: the lesson block in both forms on the 89 rows.
- `plan36-structure-2026-12-08/startblock.py`, `run-output-startblock.txt`: A1-A3, the start
  block's arms at 1 to 8 KB, the B family and the B rule.
- `plan36-structure-2026-12-08/structblocks.py`: the structure blocks, the reach rule, the tests.
- `plan36-structure-2026-12-08/sa3_rows.py`, `lint_scan.py`, `lint_fix.py`, `lint_rows.py`:
  the row builders; `sa3-rows.tsv`, `lint-rows.tsv`: the row sets (ids, shas and paths).
- `plan36-structure-2026-12-08/run-output-lessonfmt.txt`, `run-output-struct.txt`: every number
  above.

{#files-list}
