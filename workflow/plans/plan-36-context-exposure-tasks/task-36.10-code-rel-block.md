---
gmd: "0.1"
id: task-36.10-code-rel-block
title: "Task 36.10: code files say what they implement: a compact # rel: block in Python and shell files, its place and form held by the GMD gate, ingested as edges from the file's entity, its drift dated by git blame"
tags: [task, plan-36, gmd, code, ingest, drift]
metadata:
  node_type: task
  status: drafting
  kind: feature
  pop_row: 36
  plan: plan-36-context-exposure
  created: 2026-12-08
  author: ch-architect (arch-wh)
---

# Task 36.10: the code-file `# rel:` block {#root}

> POP row 36 · kind: feature, its first build: RED and GREEN apart (L415) · ADR 0009
> `#amend-scope-q7` option (a), chosen by the user (L588 Q345) · read at `7f21020c` · after
> 36.9 · subjects: `store-daemon` (code ingest), `instructions` (the gmd-lint check),
> `lanes-tests` · shared code (ingest, the toolkit): a ch-bsd pass at its merge (L559).

rel: implements -> [[plan-36-context-exposure#tasks]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-q7]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-tasks]]
rel: derives-from -> [[ledger-rulings#rulings]] {row="L570, L588, L589"}
rel: depends-on -> [[task-36.9-typed-scopes#d3-code]]
rel: depends-on -> [[task-36.9-typed-scopes#d4-recorder]]
rel: depends-on -> [[task-35.0-gmd-0-2#d3-extent]]
rel: depends-on -> [[task-35.0-gmd-0-2#d6-home]]

## Goal {#goal}

Today no code file carries a `rel:` line: a doc names code, never the reverse. A module's reader
cannot see what it implements, and nothing flags a module whose ADR changed. This task lets a
Python or shell file say it in a compact block of `# rel:` comment lines. The GMD gate holds the
block's place, form and targets. Ingest writes the block's edges from the file's entity, so the
walk runs both ways. The block's drift is `process:`'s fingerprint, taken at the commit that
last touched the line (git blame), so a line needs no `at` or `fp` of its own (ADR 0009
`#amend-scope-q7`). {#goal-body}

## D1. The block {#d1-block}

```python
#!/usr/bin/env python3
"""Module docstring."""
# rel: implements -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope]]
# rel: specified-by -> [[task-36.9-typed-scopes#d4-recorder]]
from __future__ import annotations
```

{#d1-example}

- **A line** is exactly `# rel: <verb> -> <target>` at column 0, with one target and no
  `{...}` tail. The verb follows the GMD rule: a recommended verb or one in `extra_verbs`. The
  target is any form lint resolves in a 0.2 doc, including `[[commit:]]` and 36.9's
  `[[code:]]`: block syntax is 0.2 syntax.
- **The block** is one run of such lines, with no blank line, prose comment or other line
  between them. A file has at most one block.
- **Its place:**
  - Python: after the shebang and the PEP 263 encoding lines and after the module docstring
    (if any). It comes before the first statement that follows them, so before the first
    import, `from __future__` included. Comment and blank lines may stand between the docstring
    and the block.
  - Shell: after the shebang. It comes before the first line that is neither a comment nor
    blank.
  - In both, it never starts on line 1 (L588: tools that read a file's first lines are
    untouched).
- **Identity:** no `id` and no anchor. The owner of every edge is the file's entity (kind
  `code`, name the repo-relative path, as ingest names it today). Qualnames are not owners.
- **Other file types** take no block: a `# rel:` line there is ordinary text.

## D2. The gate {#d2-gate}

The toolkit's lint learns code blocks ([[#q1]]). Like every toolkit change, it lands upstream
first (35.0 D6's order), and the SPEC gains a section, "Code files", that states D1. In that
order, its upstream commit follows 35.4's `--json` (A2). {#d2-lead}

- **Scope.** `lint.py --code <path>...` scans the `.py`, `.pyi`, `.sh`, `.bash` and `.zsh`
  files under the paths it is given. A file with no `rel:` substring is skipped by a byte
  prefilter, so an unblocked tree costs one read per file. `scripts/lint-gmd.sh` passes `--code
  src scripts tests tools eval`.
- **Findings** (errors; each names the file, line and reason):
  - `code-rel-place`: a block on line 1, a block after the first statement or command, a second
    run, or an indented `# rel:` line.
  - `code-rel-gap`: a non-`# rel:` line between two block lines.
  - `code-rel-form`: a comment that reads as a block line but is not one: `#rel:`, `# rel :`,
    `# Rel:`, a missing `->`, two targets, or a `{...}` tail. This catches a misspelled line,
    which would otherwise be ignored silently ([[#q4]]).
  - The ordinary target and verb findings (`dangling-doc`, `dangling-anchor`, `unknown-verb`,
    `dangling-commit`, `dangling-code`, `bad-code-ref`), resolved against the same scanned set
    as the docs.
- **Python place** is found from `tokenize` (comments) and `ast` (the docstring's end and the
  first statement's line). Both are stdlib and run on 3.9. A file that does not parse is
  `code-rel-place` with the parser's message, and only when it holds a `rel:` substring.
- **Parity:** `scripts/check-gmd-parity.py` compares lint's block edges with the ingester's
  (D3), per file and line: `[code-rel-parity] <file>:<line>: lint {…} ingester {…}`. Its summary
  counts `code blocks: <n> compared`.
- **The commit check.** `scripts/checks/gmd-lint.sh` today runs only when a scoped `.md` changes.
  It also runs when a changed `.py`/`.sh` file in those roots holds a `rel:` substring at the
  commit. A commit that touches no blocked code file is unchanged.

## D3. Ingest {#d3-ingest}

- **The parser.** `parse_code_rel_block(text, suffix)` sits beside `parse_gmd` in
  `ingest_gmd.py` and returns `(line, verb, target)` triples plus any D2 finding. It applies
  D1's rules. Parity (D2) holds it equal to lint's.
- **The edges** are written by the bridge's one rel-edge writer, with the file's entity as
  owner. They take the same target resolution, the same pending refs and the same evidence as a
  doc's `rel:` line. A code target lands as 36.9 D5 says.
- **The census.** Every code-ingest route that writes a `.py`/`.sh` file's entity writes its
  block: the tree pass, a one-file sync, reingest, and the daemon's `ingest_path`. GREEN lists
  them (SA-3).
- **Replace on re-ingest.** A changed file's block edges are re-derived: a removed line's edge
  goes, a changed target moves, and the file's edges from other passes (`imports`, `has-part`,
  `in-area`) stay. A file whose block has a D2 finding writes none of its block edges. The
  report counts it and names the file.
- **Counted** in each ingest report: `code rel blocks: <n> files, <e> edges, <p> pending, <f>
  refused`.
- **Not ingested:** `scripts/` and `tools/` are not corpus roots (PROJECT_PROFILE `#corpus`).
  Their blocks are linted (D2) but reach no store. The SA-1 paste says so.
- **The walk.** No new linkage. The edge `implements` from `pool.py` to the ADR anchor makes
  `rmx query "implements:<anchor>"` return the module, and `rmx neighbors <path>` show the
  anchor.

## D4. Drift by blame {#d4-drift}

The drift is computed, never stored (ADR 0009 S4). Blame is git history, not file content, so
storing it would break L570's rebuild from files ([[#q5]]). {#d4-lead}

- **The engine.** `pool.block_drift(repo, paths=None)` covers every block line. It takes `at`,
  the commit `git blame --porcelain -L <first>,<last> HEAD -- <path>` gives that line (one blame
  per file). It finds the target's doc path through the repo's GMD id index at HEAD. It then
  compares 36.9's process fingerprint of the target's extent at `at` (`git show <at>:<path>`)
  with the extent now.
- **States:**
  - `current`;
  - `possibly stale: <target> changed since <at>`;
  - `dangling`: the target is gone at HEAD;
  - `moved since <at>`: the target's file is absent at `at`;
  - `uncommitted`: blame reports the line as not committed;
  - `n/a`: a commit or code target. A code target's state is its resolution at HEAD
    (`dangling-code` or `current`).
- **The surface.** A fourth action of 36.9's verb: `rmx scope blocks [<path>...] [--json]`. It
  prints one line per block edge and a summary by state, and exits 0. It is read-only and makes
  no store call. 36.3's curator sweep calls the same function, so there is one drift
  computation for blocks.
- **Bound.** One `git blame` per blocked file, one `git cat-file --batch` for every
  `(at, path)` read, and every call is bounded and loud on timeout (36.9's helper).

## D5. First blocks {#d5-adopters}

GREEN writes the first real blocks into the modules plan 36 creates: `pool.py`, `pool_sites.py`
and `code_areas.py`. Each `implements` its ADR 0009 anchor, and `pool_sites.py` also
`derives-from` [[locator-forms-2026-12-07#for-bug-site]]. They are the gate's real input. No rule
yet requires a block ([[#q2]]).

## Acceptance criteria {#acceptance}

Each AC names its test ([[#red]]). Lint cases run `tools/gmd/lint.py` and `scripts/lint-gmd.sh` on a
`tests/gmd_gate_tree.py` checkout. Ingest cases run `rmx ingest` on a sandbox daemon's
throwaway store under a short `mkdtemp()` root. The check case goes through the generated
commit hook. {#acceptance-lead}

- **AC-1 Place and form are held** (each D2 finding, Python and shell). C1.
- **AC-2 Targets are resolved** like a doc's, `commit:` and `code:` included. C1.
- **AC-3 The gate runs on a blocked code commit** and skips an unblocked one. C2.
- **AC-4 Parity:** lint and ingester agree on the real blocks and on the fixtures. C3.
- **AC-5 Ingest writes, replaces and counts** the block edges on every route, and refuses a
  bad block. C4.
- **AC-6 The walk runs both ways.** C4.
- **AC-7 Drift by blame:** each state on a fixture repo with real commits. C5.
- **AC-8 The real blocks are clean** in this checkout's gate. C6.

## RED tests {#red}

`tests/test_code_rel_block.py` is the feature's one new file. Real input: C6 reads D5's blocks
in this checkout. C1's Python fixtures copy the real head of a module with a shebang, a
docstring and `from __future__` ([[spec-lessons#t-real-input]]). The E lines are at the base
(master with 36.9 merged). {#red-lead}

| # | test (file) | entry point | asserts | E at base |
|---|---|---|---|---|
| C1 | `test_code_rel_block_place_form_and_targets` [after the docstring; after the shebang and coding line; shell after the shebang; line 1; after an import; a gap; a second run; indented; `#rel:`; a `{k=v}` tail; two targets; an unknown verb; a dangling anchor; a `[[commit:]]` and a `[[code:]]` target; a `.js` file with `// rel:`; a file that does not parse] (`tests/test_code_rel_block.py`) | `tools/gmd/lint.py --strict --code` | each D2 code with its line; the valid ones clean; the `.js` file not judged | `unrecognized arguments: --code` |
| C2 | `test_gmd_lint_check_runs_on_blocked_code` (`tests/test_instruction_checks.py`) | the generated commit hook | a commit of a `.py` with a bad block fails `gmd-lint`; a `.py` commit with no `rel:` skips it | the check skips the `.py` commit |
| C3 | `test_parity_compares_code_blocks` (`tests/test_gmd_anchor_parity.py`) | `scripts/check-gmd-parity.py` | exit 0, `code blocks: <n> compared`; a planted ingester divergence exits 1 with the parity line | no code-block count |
| C4 | `test_code_rel_blocks_are_ingested` [a block with three verbs; then an edit removing one line and changing a target; a bad block; a target ingested later (pending)] (`tests/test_code_rel_block.py`) | `rmx ingest`, `rmx sync <file>`, `rmx query`, `rmx neighbors` | the edges from `("code", <path>)`; after the edit, the removed edge gone and the changed one moved, `imports` intact; the bad block none, counted; the pending one linked later; the query and the walk both ways; the count line | no edge |
| C5 | `test_block_drift_by_blame` [target section unchanged; edited after the block's commit; target anchor removed; target file absent at `at`; an uncommitted block line] (same) | `rmx scope blocks --json` | the five states, `at` equal to the line's blame commit | `No such command 'blocks'` |
| C6 | `test_the_real_code_blocks_are_clean` (same, repo guard) | `scripts/lint-gmd.sh` on this checkout | exit 0; the lint summary counts D5's files | the count is absent |

{#red-table}

## Files {#files}

- `tools/gmd/lint.py`, `docs/gmd/SPEC.md` (upstream first, 35.0 D6).
- `src/refmatrix/ingest_gmd.py` (`parse_code_rel_block`, the edge write) and the code-ingest
  routes in `src/refmatrix/ingest.py` (D3's census).
- `src/refmatrix/pool.py` (`block_drift`), `src/refmatrix/verbs.py` and the `scope` CLI
  member (the `blocks` action).
- `scripts/lint-gmd.sh` (`--code`), `scripts/checks/gmd-lint.sh` (the trigger),
  `scripts/check-gmd-parity.py`.
- D5's three modules (their blocks).
- Tests: `tests/test_code_rel_block.py` (new), `tests/test_instruction_checks.py`,
  `tests/test_gmd_anchor_parity.py`, `tests/test_verb_parity.py` (the action).

{#files-body}

## Risks (self-audit) {#risks}

- **SA-1 real:** GREEN's summary pastes `lint-gmd.sh` on its base with D5's blocks,
  `rmx scope blocks` on this checkout, and an ingest of a copy of this repo into a throwaway
  store with `rmx query "implements:refmatrix/adr-0009-context-pool-and-selection#amend-scope"`.
- **SA-2 wiring:** the toolkit CLI, the gate script, the generated hook, `rmx ingest` and
  `rmx scope` are the entry points.
- **SA-3 census:** every code-ingest route (D3). The readers of a file's edges that must not
  delete the block's edges: the purge and the re-derive of `in-area`, `imports` and `has-part`.
  The gate's other steps (parity, ledger anchors).
- **SA-4 bound:** the `rel:` prefilter keeps `--code` to one read per file (GREEN pastes the
  gate's time before and after); one blame per blocked file; one batch read; each call bounded.
- **SA-5 busy vs down:** lint and `scope blocks` call no daemon. Ingest's block edges ride its
  daemon ops.
- **SA-6 the guard can fire:** C1 plants each finding, and C2 a failing commit. C6 fails at the
  next bad real block.
- **SA-7 loud:** a refused block is counted and named in ingest, and a misspelled line is
  `code-rel-form`, never ignored.
- **SA-8 handoff:** the curator's sweep calling `block_drift` and its decisions are 36.3's. A
  rule that requires blocks is not decided ([[#q2]]). Nothing else.
- **SA-9 the number:** `at` is compared with an independent `git blame` in C5. The gate's count
  is compared with the blocked files `git grep -l '^# rel:'` lists.
- **SA-10 power:** every E line is a missing flag, count, edge or command.
- **The gate's cost on code commits** rises only for blocked files, by one lint run (about 1 s
  over the scope today). GREEN measures it under the dispatcher's budget.
- **Spec lessons:** `g-level` (the plan's row); `m-contradicting-specs`: the gmd-lint unit's
  text ("when markdown changes") is amended in the same commit;
  `i-stale-by-another-task`: 36.9 builds `pool.py`, the `scope` verb and the `code:` target
  this task extends, and 36.3 calls `block_drift`, so GREEN starts after 36.9 merges;
  `t-real-input`: C1's module head and C6.

## Questions {#questions}

For the lead (L562). Each gives options and my pick. The spec is written on the picks.
**Answered by the lead (A2, 2026-12-08): Q1 to Q5 each (a).** {#questions-lead}

1. **Q1 The gate's home** {#q1}: (a) the toolkit's lint learns code blocks (`--code`) and the
   SPEC states them, upstream first; (b) a refmatrix-only builtin check that imports lint's
   resolver. **Pick (a):** one GMD gate, and the SPEC owns the syntax (L588 names "the GMD
   gate").
2. **Q2 Who writes blocks** {#q2}: (a) only D5's three modules now; a rule (in a brief or the
   builder definition) waits for a ruling after use; (b) a rule now that every new module
   carries one. **Pick (a).**
3. **Q3 Target forms in a block** {#q3}: (a) any 0.2 target (`commit:` and `code:`
   included); (b) doc and anchor targets only. **Pick (a):** one target grammar.
4. **Q4 A comment that looks like a block line but is not one** {#q4}: (a) a finding
   anywhere in the file; (b) ignored as prose. **Pick (a):** otherwise a misspelled edge
   vanishes silently.
5. **Q5 Where block drift lives** {#q5}: (a) computed by `block_drift` on demand
   (`rmx scope blocks`, 36.3's sweep); (b) `at` and `fp` stored on the edge at ingest (needs
   blame inside ingest, and cannot be rebuilt from file content, L570). **Pick (a).**
