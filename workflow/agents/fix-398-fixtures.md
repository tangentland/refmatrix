---
gmd: "0.1"
id: agent-brief-fix-398-fixtures
title: "Brief: fix-398-fixtures, the 18 memory-index tests whose fixtures assume the 200-char line cap (POP row 1b, L366, small path)"
tags: [agent-brief, small-fix, bug-398, memory-index, tests]
metadata:
  node_type: brief
  created: 2026-11-30
---

# fix-398-fixtures: fit the fixtures to the 150 cap {#root}

rel: depends-on -> [[bug_registry]]

bug-398 (L366, the user: "fix memory now") lowered `MAX_LINE_CHARS` from 200 to 150 in
`123a3704` so a feedback-heavy `MEMORY.md` fits Claude Code's 25KB load limit; the merge
`89078c41` landed before its verify run ended (the user's call). That run, `bug398-verify` on
`123a3704`, ended 801 passed, 9 failed, 11 errors. 18 of the 20 are tests whose fixtures were
sized for the 200 cap. The other 2 (`test_gmd_lint_requires_version`'s two repo-gate tests) are
bug-155's clone-only lint gate and fail with the same E line at the base `332d3227`
(`bug398-base-failing`): leave them, name them in the report. Small path (L355): you change the
tests, the lead reads the diff. No RED/GREEN split, no mutation run, no ch-bsd. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bug398` (lane group B, registered). Create branch
  `fix-bug-398-fixtures` from master `aca3dce3` (`git fetch origin && git checkout -b
  fix-bug-398-fixtures aca3dce3`). Commit only there. The clone's untracked `.venv-eval` is its
  interpreter; leave it.
- Prior logs: `workflow/review-output/bug398-verify.log`, `bug398-base-failing.log`,
  `bug398-red.log` in this clone.

{#where-body}

## The change {#build}

The 20 non-passing ids, from `bug398-verify.log`:

- `tests/test_bug199_r2_remedy.py`: the five `[organised]` ERRORs (`test_s1_*` x3, `test_s2_*`
  x2) and FAILED `test_m1_a_restore_keyed_by_a_moved_files_old_path_rewrites_its_line`.
- `tests/test_bug199_repair_rewrites_index.py`: the six `[organised]` ERRORs.
- `tests/test_memory_index_char_budget.py::test_char_budget_cuts_gists_first_then_drops_lowest_rank_never_a_class`
  ("the fixture must fit whole at first").
- `tests/test_memory_index_layout.py`: `test_fu_dropped_a_link_cut_by_head_is_not_reported_as_a_gone_file`
  and `test_fu_dropped_only_cut_links_no_gone_line_at_all` (both params), and
  `test_r3_one_parser_parse_index_hooks_is_the_projection_of_the_records`.
- `tests/test_gmd_lint_requires_version.py` x2: bug-155, not yours.

For each of the 18, before changing it: read its E line and decide whether it is a fixture
sized for 200 (a "precondition: the line has room" assert, a hand-built line length, a
cut-link fixture, a budget fixture that must fit whole) or a real regression of the 150 cap in
`src/`. Fix fixtures by deriving sizes from `MAX_LINE_CHARS` (import the constant) rather than
a new literal, so the next cap change cannot break them again. Any real regression: stop, do
not touch `src/`, and report it with its E line (the lead decides). Each changed test keeps its
behaviour claim; quote its E line before and after (standing authority, L337). No new test
file; no `-k` or `--ignore`.

{#build-body}

## Rules and report {#rules}

- **Orient first:** `rmx-master memory recall "memory index line cap"`, `rmx-master context
  MAX_LINE_CHARS`, and a `workflow/bug_registry.md` search on bug-398, bug-199, bug-193 and
  the `memory-session` family. Name what you found in the report.
- Read-only against every live store; lookups only via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`.
- Tests only through `scripts/lane-local.sh` or `scripts/lane-mini.sh` (group B) on a
  committed sha, at most 2 runs, never slot 7. Verify set: every test file that imports
  `refmatrix.memory_index` (grep `tests/`; the last run had 11), plus the repo guards
  `test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`,
  `test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`,
  `test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`,
  `test_template_versions`. Read the tally from the log. Expected: only bug-155's 2.
- Report as text (your final message): head sha, the verify log name and tally, per test the
  diagnosis (fixture or regression) with before/after E lines, and open items. Box: 60 minutes;
  report when done or blocked.

{#rules-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-29T23:55 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `afix-398-fixtures-a377f7ea2e593260` | general-purpose (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-afix-398-fixtures-a377f7ea2e593260.jsonl` |

{#dispatch-body}
