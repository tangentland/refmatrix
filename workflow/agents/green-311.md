---
gmd: "0.1"
id: agent-brief-green-311
title: "GREEN brief: task 31.1 R1-R5 (frontmatter type refusal, bug-244/255/258) on red-311's RED (L342)"
tags: [agent-brief, green, plan-31, task-31.1, bug-244, bug-255, bug-258]
metadata:
  node_type: brief
  created: 2026-11-29
---

# GREEN: 31.1 R1-R5, a list `id:` or `title:` is refused, named and skipped {#root}

rel: implements -> [[task-31.1-frontmatter-type-refusal#acceptance]]
rel: depends-on -> [[agent-brief-red-311]]
rel: depends-on -> [[agent-brief-green-311r6]]

You are green-311. RED is red-311's `7e0eeb11` (tests `ab64c57e`) on branch
`task-31.1-type-refusal-red` in `/Volumes/littlebig/refmatrix-red-311`; its notes are
`workflow/review-output/311-red-notes.md` there. 57 new tests fail for their named reason.
Build R1-R5 of the spec until they pass. Write no tests and edit none of RED's. {#role}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-green-311`, branch `task-31.1-type-refusal`, cut from
  master `6e48f83f`. Merge RED's branch first (fetch it from the red clone); then build.
- **Merging master in:** `scripts/merge-master.sh <clone>`.
- **Lanes:** group B; the mini first, then local; at most 2 runs; never slot 7; committed shas.

{#where-body}

## Read first {#read}

- The spec whole: `workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.1-frontmatter-type-refusal.md`
  (R1-R5, `#r2-sync-order`, `#r3-upstream`, AC-1..AC-10, `#mutations`, `#files`).
- RED's notes whole, `#traps` above all.
- [[agent-brief-green-311r6]]: same file set (R6 is merged), same rules.
- Code: `src/refmatrix/ingest_gmd.py` (`parse_gmd`, `_ingest_markdown_gmd`), `sync.py`
  (`_sync_paths`, the purge guard, `touched_existing`), `ingest.py`, `daemon.py` (the ingest op,
  the watch and async-flush routes, `flush_queue`), `cli.py` (`rmx ingest`, `rmx sync`),
  `tools/gmd/lint.py` and `tools/gmd/parity.py` (or wherever `scan()` lives).

{#read-body}

## Rulings you need {#rulings}

- **L342 (yours):** RED's eight traps are your contracts as written. You add the three
  `workflow/test_mock_registry.md` rows RED lists (R4's patch script, AC-5's in-process
  `monkeypatch`, AC-10 (ii)'s lint without the check). AC-8 / R0 (the census and probes) and
  AC-6's "old `BAD_MD` fails" record go in your summary.
- **The upstream lint (L342, as 31.4's D10).** You may not write in `~/claude_tools/gmd`.
  1. Write the lint change in your clone's `tools/gmd/lint.py`, and the `bad-frontmatter-type`
     cases in a copy of the upstream `scripts/test-lint-gates.py`.
  2. Save both as one patch against upstream HEAD `3e6a8e7` at
     `workflow/review-output/31.1-upstream-lint.patch`.
  3. SendMessage the lead (`team-lead`) with the path. The lead applies it upstream, runs the
     gate test there, commits, and replies with the sha.
  4. Re-vendor `tools/gmd/lint.py` from that committed blob and cite the sha (bug-179 parity).
- **L337:** only BULLSHIT and GATE hold a merge; you may update an expectation a rebase made
  stale, quoting the E line before and after; an incidental defect is yours to log as bug-382.
- **Large (L295 (1)):** one ch-bsd pass follows your report.

{#rulings-body}

## Hard rules and done {#done}

- Read-only against every live store; lookups through
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never search from `/`.
- No silent failure on a memory path: every skip is counted and named (CLAUDE.md
  `#no-silent-failures`).
- Mutations 1-18 and own-1..own-3 each killed on your final sha by the test RED's table names;
  one site at a time, restored with `git checkout -- src/ tools/` in its own command,
  `__pycache__` cleared after the batch.
- Verify set: RED's files, every importer of `ingest_gmd`, `sync`, `ingest`, and the lint, the
  nine repo guards (the `lane-verify` skill), and `RMX_DEV_PYTHON=<dev tree>/.venv-eval/bin/python
  ./scripts/lint-gmd.sh`.
- Orient first, findings named in the summary: `rmx-master memory recall "frontmatter list id
  title refused skipped"`; `rmx-master context` on `parse_gmd`, `_sync_paths`,
  `_ingest_markdown_gmd`; `workflow/bug_registry.md` rows bug-244, bug-255, bug-258 and the
  `silent-failure` family.
- Summary at `workflow/implementation_summaries/task-31.1-type-refusal.md` (with the self-audit).
- Report to the lead by SendMessage, as text: head sha, verify tally with log names, mutation
  table, the upstream sha used, open items.
- **Box:** 120 minutes from dispatch. Report when done or as soon as you are blocked.

{#done-body}
