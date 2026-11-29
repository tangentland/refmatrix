---
gmd: "0.1"
id: agent-brief-build-313
title: "Brief: build-313, task 31.3 (the ledger anchor guard), small path: one agent writes test and fix"
tags: [agent-brief, plan-31, task-31.3, lint, ledger]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-313: task 31.3, the ledger anchor guard {#root}

rel: implements -> [[task-31.3-ledger-anchor-guard]]
rel: depends-on -> [[spec-alignment-2026-11-26#row-5]]

POP row 5's next item after 31.1 R6 (merged). 31.3 touches no `src/`, so it is a small task
(L295 (1)): you write the tests and the fix, in that order, and each new test is seen failing
before its fix. The 17 mutation rows stand (L244, Q74 = a: a gate script outside `src/` counts
as `src/`). There is no further spec round (Q72 = b) and no ch-bsd pass; the lead reads the diff.
{#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-build-313`, branch `task-31.3-ledger-anchor-guard`, base
  `09f8ff2b` (master). Registered in `scripts/lane-groups.conf` as group B.
- Commit on that branch only. Never write in the dev tree `/Users/tholley/claude_tools/refmatrix`
  or any other clone.

{#where-body}

## Read first {#read}

- The spec, whole: `workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.3-ledger-anchor-guard.md`
  (revision 3 plus the 2026-11-26 alignment amendments: `#amended-2026-11-26`, `#r5-done`,
  `#r6-list`, `#r6-bypass`, `#ac-7` to `#ac-10`, `#census-table`).
- `workflow/measurements/spec-alignment-2026-11-26.md` `#row-5` (what align-row5 found).
- The rulings, in `workflow/ledgers/rulings.md`: L125 and L133 (D7 and its order), L140 (the
  approval), L244, L295 (all five clauses). Their text is summarised in [[#rulings]].
- `scripts/lint-gmd.sh`, `scripts/gmd_memdir.py`, `scripts/check-gmd-parity.py`,
  `tools/gmd/lint.py` (`ID_RE`, `strip_inline_code`), and the three hand-built gate-tree helpers
  the spec names in `#r6`.
- Bug rows bug-242 (the shape), bug-344 (the register), and bug-297 (the lane environment
  failure of `test_the_repo_scope_is_clean_under_the_stricter_gate`), in
  `workflow/bug_registry.md`.

{#read-body}

## Rulings you need {#rulings}

- **L295 (1):** small; one agent, test and fix; the mutation rows stand.
- **L295 (3), bug-344:** the 15 D7 ids are in the ledger archives but not in
  `workflow/bullshit/IMPRESSION_ANCHORS.md`. Add a `[[<ledger-id>#<id>]]` pointer for each of the
  15 to that register, in its existing format, in this branch. That is a repo file, so it is yours.
- **L295 (5):** align-row5's amendments are adopted as written. So:
  - a stub `lint-gmd.sh` written from a literal is exempt from the bypass scan, and a planted
    stub case proves it;
  - the helper supplies the dev interpreter as a `.venv-eval` symlink or `RMX_DEV_PYTHON`;
  - "script or tool path" means a path under `scripts/` or `tools/`;
  - AC-7 and the `devtree`-tier files of AC-8 are proven on the merged dev tree, not on a lane.
- **D7 (L125, L133):** done on 2026-11-15. The 15 ids are present at `6aae8a2a`. For AC-11, record
  the census output at your base (`workflow/measurements/task-31.3-ledger-census/ledger_census.py`
  over the memory dir, read-only), with the date of the lead's edit, in the implementation summary
  ahead of your first fix commit.
- **The memory dir is the lead's.** You never edit a file under `~/.claude/projects/…/memory/`.
  You read it for the census only.

{#rulings-body}

## Hard rules {#hard-rules}

- Read-only against every live refmatrix store. Forbidden from any shell: `rmx sync`, `ingest`,
  `ingest-gmd`, `memory add|forget`, `daemon …`, `hub …`. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs only) or the
  read-only refmatrix MCP tools. Never export `REFMATRIX_ROOT`.
- Never run `find /` or search from the filesystem root. Scope every search to the clone.
- Run tests only on a committed sha. Lanes:
  - Use the **Mac mini lane first**: `scripts/lane-mini.sh /Volumes/littlebig/refmatrix-build-313
    <sha> <log-name> -q -p no:cacheprovider --timeout=900 <files…>`.
  - The local lane `scripts/lane-local.sh` (group B) is the fallback only if the mini answers
    "DID NOT RUN".
  - At most 2 runs at a time, and only on AC power (`pmset -g batt`).
  - The `devtree`-tier files (`test_gmd_lint_requires_version`, `test_bug179_anchor_parity`,
    `test_bug230_repo_scope_gate`, `test_lint_gmd_memdir_fallback`): run them in your clone with
    the dev tree's interpreter, `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python -m
    pytest … 2>&1 | tee workflow/review-output/<name>.log`. State in the summary that the lead
    re-runs them on the merged dev tree.
  - `test_the_repo_scope_is_clean_under_the_stricter_gate` fails on lanes as bug-297. Compare its
    E line with base, never its name.
- The verify set: your new test files, the five AC-8 files, every test that runs
  `scripts/lint-gmd.sh`, and the nine repo guards (the `lane-verify` skill lists them).
- The mutation loop as the `mutation-loop` skill says:
  - commit before mutating;
  - mutate one site at a time, M1 to M17;
  - each mutant must FAIL its named test, not hang;
  - restore with `git checkout` in its own command;
  - clear `__pycache__` after the batch.
- Test discipline (CLAUDE.md `#test-discipline`): no new per-round files, behaviour not source
  text, no real waits.

{#hard-rules-body}

## Orient first {#orient}

Before writing code, and name what you found in the report:
- `rmx-master memory recall "ledger anchor cut bullet guard"`.
- `rmx-master context` on `lint-gmd.sh`, `gmd_memdir`, `_gate_root`.
- A `workflow/bug_registry.md` search on the family (`docs-process`) and on "anchor", "lint gate",
  "gate tree".

{#orient-body}

## Artifact and report {#artifact}

- Commits on the branch: the tests first, seen failing at base for the reason each names, quoting
  their E lines; then the checker, the wrapper step, the helper, the three thin callers, the
  register's 15 pointers, ORCHESTRATION `#reports`' R4 sentence, and
  `workflow/implementation_summaries/task-31.3-ledger-anchor-guard.md`.
- The summary contains:
  - the AC-11 census;
  - AC-8's counts at base and after;
  - each mutant's sha, the test it fails and its E line;
  - the verify tallies;
  - the self-audit answers (the `self-audit` skill).
- Return your report as text. It names the final head sha, the tallies, every E line that differs
  from base, and anything you could not do. Do not merge to master; the lead does.
- Box: 120 minutes. Report when done, or as soon as you are blocked (SendMessage to the lead).

{#artifact-body}
