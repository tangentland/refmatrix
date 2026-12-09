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
The pre-registration ([[#prereg]]) is committed before any arm below runs. {#question}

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
