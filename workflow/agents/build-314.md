---
gmd: "0.1"
id: agent-brief-build-314
title: "Brief: build-314, task 31.4 (retire the standing lint warnings), small path: one agent writes test and fix"
tags: [agent-brief, plan-31, task-31.4, lint, gmd, warnings]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-314: task 31.4, zero standing lint warnings {#root}

rel: implements -> [[task-31.4-retire-standing-warnings]]
rel: depends-on -> [[spec-alignment-2026-11-26#row-5]]

POP row 5's next item: 31.3 merged at `5a4dd13d`. 31.4 touches no `src/`, so it is a small task
(L295 (1)). You write the tests and then the fix, in that order, and you see each new test fail
before its fix. The mutation rows stand (L244, Q74 = a: a gate script outside `src/` counts as
`src/`). There is no further spec round (Q72 = b) and no ch-bsd pass; the lead reads the diff.
{#lead}

## Where {#where}

- Your clone is `/Volumes/littlebig/refmatrix-build-314`, on branch
  `task-31.4-retire-standing-warnings`. The base is `be32c1f3` (master, with 31.3 and V1
  merged). The clone is registered in `scripts/lane-groups.conf` as group B.
- Commit on that branch only. Never write in the dev tree `/Users/tholley/claude_tools/refmatrix`,
  in `~/claude_tools/gmd` (the upstream linter), in `~/.claude/`, or in any other clone.
- To merge master in later, run `scripts/merge-master.sh /Volumes/littlebig/refmatrix-build-314
  origin/master` after `git fetch origin`, never a hand merge (V1, L337 (4)).

{#where-body}

## Read first {#read}

- The spec, all of it: `workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.4-retire-standing-warnings.md`.
  That is revision 3 plus the 2026-11-26 amendments, `#amended-2026-11-26` and everything it
  lists: `#r4-rel`, `#r5-list`, `#r5-added`, `#ac-1`, `#census-table`, `#files-table`,
  `#risks-list`, `#d9`, `#d10`.
- `workflow/measurements/spec-alignment-2026-11-26.md` `#row-5`. The anchor tables are in
  `spec-alignment-2026-11-26-reports` `#row-5`.
- 31.3's implementation summary, `workflow/implementation_summaries/task-31.3-ledger-anchor-guard.md`,
  and `tests/gmd_gate_tree.py`. Every gate test builds its tree through that helper (`build()`,
  `gate_env()`). `test_no_test_builds_a_gate_tree_by_hand` fails any test that copies the gate
  by hand.
- `scripts/lint-gmd.sh` (three steps since 31.3), `tools/gmd/lint.py`, the upstream
  `~/claude_tools/gmd/lint.py` (read only), and `tests/test_gmd_lint_requires_version.py`.
- Bug rows bug-343 (save-state's lint leg), bug-297 (the lane environment failure) and bug-325
  (supersede delivery), all in `workflow/bug_registry.md`.

{#read-body}

## Rulings you need {#rulings}

- **L295 (1):** small; one agent, test and fix; the mutation rows stand.
- **L295 (5):** align-row5's amendments are adopted as written. The behaviour-named test file
  (`tests/test_gmd_zero_warnings.py` passes `test_suite_discipline.py`), the census rows, and
  the corrected `#risks-list` and `#census-table` all hold.
- **D8 (L125):** all four warning classes fail the gate; none is retired.
- **D10 (Q37 = a) and the upstream linter.** The upstream change is `--strict` plus the
  `session/recall-state` enum line. The lead lands it in `~/claude_tools/gmd`, because you may
  not write there. The steps:
  1. Write it in your clone's `tools/gmd/lint.py` (and its gate test, if the upstream has one).
  2. Save the same change as a patch against the upstream HEAD (`efb514a`) at
     `workflow/review-output/31.4-upstream-lint.patch`.
  3. SendMessage the lead (`main`) with the patch path.
  4. The lead applies the patch upstream, commits, and replies with the upstream sha.
  5. You re-vendor `tools/gmd/lint.py` from that committed blob and cite the sha, as the
     vendoring convention and the bug-179 parity tests require.
- **D9 (L125; Q103 = a) is the lead's:** the five memory files' inverse verbs, and the
  `rel: supersedes` forward edge on `project_daemon_ingest_jetsam_diagnosed`. Do not edit
  memory files. List in your report the exact lines the lead must change, and the lint result
  you expect after the change.
- **`~/.claude/MEMORY-RULES.md` is the lead's** (D10's line and the rewritten "Custom-verb
  warnings OK" line, Q104 = a). Put the two exact new lines in your report.
- **Q105 = a:** the memory hook is unchanged. A memory that fails the strict gate shows at the
  repository gate, not at write time.
- **The instruction files:** make the `CLAUDE.md` and `.claude/PROJECT_PROFILE.md` edits that
  `#r5` and `#r5-added` name exactly, and quote their diffs in the summary.

{#rulings-body}

## Hard rules {#hard-rules}

- You are read-only against every live refmatrix store. These are forbidden from any shell:
  `rmx sync`, `ingest`, `ingest-gmd`, `memory add|forget`, `daemon …`, `hub …`. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs only) or the
  read-only refmatrix MCP tools. Never export `REFMATRIX_ROOT`.
- Never run `find /` or search from the filesystem root. Scope every search to the clone.
- Run tests only on a committed sha.
  - Use the **Mac mini lane first**: `scripts/lane-mini.sh /Volumes/littlebig/refmatrix-build-314
    <sha> <log-name> --timeout=900 <files…>`. The local lane `scripts/lane-local.sh` (group B) is
    the fallback, only when the mini answers "DID NOT RUN".
  - Keep at most 2 runs in flight, and run only on AC power (`pmset -g batt`).
  - The `devtree`-tier files (`test_gmd_lint_requires_version`, `test_bug179_anchor_parity`,
    `test_bug230_repo_scope_gate`, `test_lint_gmd_memdir_fallback`) run in your clone, under the
    dev tree's interpreter and with output to a file:
    `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python -m pytest … 2>&1 | tee
    workflow/review-output/<name>.log`. The lead's merge gate re-runs them on the merged dev tree.
  - `test_the_repo_scope_is_clean_under_the_stricter_gate` fails on lanes as bug-297. Compare its
    E line with base, never only its name.
- The verify set is:
  - your new and changed test files;
  - every test that runs `scripts/lint-gmd.sh` or imports `tools/gmd/lint.py`;
  - the nine repo guards (`test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`,
    `test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`,
    `test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`).
- Run the mutation loop as the `mutation-loop` skill says. Commit before mutating, mutate one
  site at a time, and each mutant must FAIL its named test, not hang. Restore with
  `git checkout` in its own command, and clear `__pycache__` after the batch.
- A test that runs a checker under the system `python3` to prove it uses only the stdlib runs it
  with `-I -S` (bug-362).
- Follow the test discipline in CLAUDE.md `#test-discipline`.

{#hard-rules-body}

## Orient first {#orient}

Before you write code, run these, and name what you found in the report:
- `rmx-master memory recall "standing lint warnings strict gate"`;
- `rmx-master context` on `lint-gmd.sh`, `--strict`, `unknown-verb`;
- a `workflow/bug_registry.md` search on the family (`docs-process`) and on "warning",
  "strict", "lint gate".

{#orient-body}

## Artifact and report {#artifact}

- **Commits on the branch:** the tests first, each seen failing at base for the reason it names
  (quote its E line); then the fix the spec's `#files-table` lists, including the 28 `rel:`
  lines and the 9 links; then `workflow/implementation_summaries/task-31.4-retire-standing-warnings.md`.
- **The summary holds:** the baseline counts at base, each mutant's sha with the test it fails
  and its E line, the verify tallies, the quoted diffs of the instruction files, and the
  self-audit answers (the `self-audit` skill).
- **Bug rows:** you may log a flake or an incidental defect as bug-363 or bug-364 (L337 (6)).
- **Return your report as text.** It names the final head sha, the tallies, every E line that
  differs from base, the upstream patch path, the lead's memory-file and MEMORY-RULES edits, and
  anything you could not do. Do not merge to master; the lead does.
- **Box: 120 minutes.** Report when done, or SendMessage the lead (`main`) as soon as you are
  blocked.

{#artifact-body}
