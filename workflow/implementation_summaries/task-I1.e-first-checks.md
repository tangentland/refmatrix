---
gmd: "0.1"
id: impl-task-I1.e-first-checks
title: "I1.e GREEN: the check runner, the commit-msg hook, the PostToolUse leg on HEAD, the builtins and the eleven first checks"
tags: [implementation-summary, plan-32, i1e, instructions, checks, git-hooks]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-27
---

# I1.e GREEN: the first checks {#root}

rel: implements -> [[task-I1.e-first-checks]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#t4-two-triggers]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#amend-8]]
rel: derives-from -> [[i1e-red-notes]]
rel: depends-on -> [[agent-brief-green-i1e]]
rel: evidence-for -> [[instruction-check-replay]]

GREEN by green-i1e on branch `task-I1.e-first-checks` (clone
`/Volumes/littlebig/refmatrix-green-i1e`), cut from master `7446afae`, RED `3e3a5cb4` merged.
Rulings: L304. {#lead}

## What was built {#built}

- `src/refmatrix/checks.py` (new): `run_checks` runs every compiled check of the event
  (`RUNS`: merge = merge + commit, release = release + commit) as `/bin/sh -c <run>` from the
  repository root, side by side, with `RMX_CHECK_ON/_FILES/_RANGE/_MESSAGE/_COMMIT`; exit 126 /
  127, a shell that cannot start, or `RMX_CHECK_TIMEOUT_S` (60 s) is `could not run`; stdout
  and stderr feed the last five lines shown. `hook_context` (D3: MERGE_HEAD, the staged version
  line; a merge's files are `HEAD...MERGE_HEAD`, its range `HEAD..MERGE_HEAD`) and
  `head_context` (D4, any revision). `load_checks`: no table = no checks; an unreadable or
  malformed table raises naming the file (M11). `ledger_rows`: one `check_run`, one
  `check_failed` per failure, no content (AC-12). The seven builtins.
- `hooks.py`: `COMMIT_MSG_HOOK` (exports the hooks' PATH, says and stops when `rmx` is missing,
  `exec rmx rules check --on auto --message "$1"`), `GENERATED_GIT_HOOKS`, `wants_commit_msg`
  (the option on and a check compiled). `_install_git_hooks` writes it or removes a stale one;
  `_check_git_hooks` compares it and names a missing or unwanted one.
- `instructions.py`: a check's PostToolUse bind lands on the dispatcher (`delivery_event`,
  `delivery_prefilter`), so the sidecar and the PostToolUse entry render; `fire` calls
  `_post_checks` (D4): the checks' binds decide, the targets come from `effective_targets`, a
  repo with the generated hook is skipped (M7), else HEAD is judged under the dispatcher's
  budget and the failures go to `additionalContext` naming the check, the short sha and
  "amend before the lead merges".
- `verbs.py` `rules_check` (CLI_MAP `("rules","check")`, MCP tool from VERBS); `cli.py`
  `rmx rules check --on commit|merge|release|auto [--message] [--json]` and `rmx rules builtin
  <name>` (INTERNAL_CLI). The CLI hands the work tree's own `.refmatrix` (or REFMATRIX_ROOT), so
  a clone with no store writes no row and never the global store.
- Units: `templates/checks/` pop-in-commit, registry-row, open-findings, self-audit-section;
  `templates/practices/tdd/checks/` seen-failing, never-red (all `metadata.version: 1.0.0`);
  `.claude/checks/` gmd-lint, fixed-is-reachable, no-local-mcp, impressions-cap, question-cell
  with `scripts/checks/*.sh`. This checkout's `.claude/rmx-instructions.json` and its new
  sidecar `.claude/rmx-instructions.prefilter` are regenerated; the CLI tree in
  `docs/ARCHITECTURE.md` too.
- AC-9: [[instruction-check-replay]].

{#built-body}

## Decisions GREEN made {#decisions}

- **Spec D3 "joins hooks.GIT_HOOK_SCRIPTS": built as `GENERATED_GIT_HOOKS` (L306 (2)).**
  `GIT_HOOK_SCRIPTS` stays the sync hooks (four existing test files walk it as such: each needs
  an `rmx sync` line and is installed unconditionally). `GENERATED_GIT_HOOKS` = the sync hooks
  + `commit-msg`, the set the bug-209 parity leg (`_check_git_hooks`) compares, so the spec's
  reason holds. The spec gets a one-line note at the merge.
- **A repository with no `.refmatrix` (L306 follow-up).** `rmx rules check` resolves its store
  from `REFMATRIX_ROOT`, else `<work tree>/.refmatrix`, never `cli._root()`'s global fallback.
  With no store there it writes no `check_run` / `check_failed` row and says so on stderr,
  without changing the exit (a commit in a storeless checkout is not stopped for want of a
  ledger): `rmx rules check: no store at <tree>/.refmatrix: 1 ledger row(s) (check_run,
  check_failed) not written` (real run, exit 0, three checks passed). The verb returns the same
  line as `unrecorded`, so the MCP tool says it too. The PostToolUse leg writes its rows to the
  store its entry was generated for, which exists wherever the option was applied.
- **No registry / OPEN.md / POP: not checked.** `registry-row`, `open-findings` and
  `pop-in-commit` pass in a project that keeps no such file: packaged checks compile into every
  project (L304 (5)), and without this every merge of a project with no POP would stop.
  `self-audit-section` has no such skip (RED's sandbox has no SELF_AUDIT.md and expects it to
  fire).
- **Opting out of `practice/tdd` (L304 (5)).** No per-practice opt-out exists today: the
  practice's two checks compile wherever the package does, and they run only where the
  `instructions` option is on (the hook and the PostToolUse entry render only then). The real
  opt-out is a practice selection recorded per project and read by `load_layers`, the way
  task-H1.b gates pack files (`unselected`); that is H1.c's selection record. RED's
  `seen-failing` / `never-red` cases need no extra step today.
- **L314 (a), (b), (5) built at `93f2f492`.** self-audit-section binds build merges (the range
  adds or changes a file under `workflow/implementation_summaries/`); seen-failing accepts a
  notes table row with the full node id and its E line in another cell; the PostToolUse
  dispatcher entry's matcher is the tools its units bind (`Bash` here). That matcher breaks
  I1.b3's pinned `test_prefilter_starts_no_process` (it asserts no matcher on both tool
  events): flagged to the lead. Replay counts and the per-call cost are in
  [[instruction-check-replay#post-cost]].
- **Checks run in parallel**, so risk 4's worst case is one `RMX_CHECK_TIMEOUT_S`, not that
  times the checks.

{#decisions-body}

## Self-audit {#self-audit}

```
1 real:     throwaway clone of this branch, dev rmx, `install-hooks --apply --instructions …`,
            `git merge --no-ff topic` with the POP left out → "rmx rules check: pop-in-commit
            fail (commit check, merge): exit 1 … self-audit-section fail … 2 of 10 check(s)
            for merge did not pass / Not committing merge"; HEAD unmoved; 0.75 s.
2 wiring:   AC-1/2/3/6/7/12 go through a real `git commit` / `git merge --no-ff` running the
            generated hook; AC-11 through `rmx rules check`; AC-5 fires the generated
            PostToolUse command (iu.fire_dispatch); AC-4 through `install-hooks --check`.
3 census:   commits: git commit, commit -a (GIT_INDEX_FILE inherited, never dropped),
            add && commit, --amend (staged vs HEAD only), merge --no-ff, save-state --commit
            (runs git commit → the hook); not covered: --no-verify, fast-forward merges (spec).
            Outputs: text (stdout pass / stderr failures) and --json; the MCP tool is the verb.
            Hook generators: GIT_HOOK_SCRIPTS walkers (bug212 x3, sync_fails_loudly) left as
            sync hooks; GENERATED_GIT_HOOKS read by _check_git_hooks only.
4 bound:    each check ≤ RMX_CHECK_TIMEOUT_S (60), all started together: hook worst case
            ≈ 60 s + one rmx start; each git call 20 s; PostToolUse leg inside the
            dispatcher budget (9 s): a check it kills is `could not run`, named. No daemon,
            no retry.
5 busy:     no daemon call anywhere on the path; AC-1 beside-held-writer passes (< 30 s);
            no daemon up in every AC-1..AC-12 case.
6 guard:    could-not-run fires on sh exit 126/127 and on the timeout (AC-3 not-found,
            not-executable, times-out); M7 skip fires on a marked commit-msg
            (post_commit_check[hook-installed]); M11 fires on garbage and mode-000 tables.
7 loud:     forced: no rmx on PATH → exit 1 "refmatrix: commit-msg: rmx is not on PATH (…),
            … the commit is stopped"; unreadable table → exit 1 naming rmx-instructions.json;
            a ledger row not written → exit 1 with the reason; D4 failures → fire's failures.
8 handoff:  self-audit-section scope and seen-failing's form → the lead (record #reading);
            practice opt-out → H1.c selection; test-side fixes → RED (flags below).
9 measure:  AC-9 replay: 1,278 master commits / 216 merges / 69 releases, per-check counts
            and verdicts in workflow/measurements/instruction-check-replay.md; 2 check bugs
            fixed and re-run; control: lint-gmd at 7446afae exits 0.
10 power:   tests/test_instruction_checks.py::test_commit_msg_hook[staged] fails at base:
            E "D3: no executable generated commit-msg hook after --apply"; 17 mutants on the
            lane and 7 builtin mutants by hand each fail their named test (table below).
```

{#self-audit-body}

## Mutants {#mutants}

Each built as a commit on `0b9912a9` (tags `mut/i1e-*`, the tree never touched), run on the
lane against its killing nodes only; logs `workflow/review-output/i1e-green-mut-<id>.log`.

| # | Mutation | Killing node | Result |
|---|---|---|---|
| M1 | hook exits 0 after a failed check | commit_msg_hook[staged] | killed |
| M2 | MERGE_HEAD not read | hook_event[merge-no-ff] | killed |
| M3 | merge skips commit checks | hook_event[merge-no-ff], check_environment[merge] | killed (2) |
| M4 | 126/127 count as passed | unrunnable_check_fails[not-found, not-executable] | killed (2) |
| M5 | no timeout | unrunnable_check_fails[times-out] | killed (41 s) |
| M6 | hook rendered with no check | check_covers_git_hooks[no-check-no-commit-msg] | killed |
| M7 | leg runs with the hook installed | post_commit_check[hook-installed] | killed |
| M8 | leg reads the index | post_commit_check[commit-am-breaks, add-and-commit-breaks] | killed (2) |
| M9 | FILES empty on a merge | check_environment[merge] | killed |
| M11 | unreadable table = no checks | runner_edges[garbage-table, unreadable-table] | killed (2) |
| M12 | unit text in the check_failed row | check_rows | killed |
| R1 | release on any pyproject change | hook_event[pyproject-other-line] | killed |
| R2 | merge files two-dot | check_environment[merge] | killed |
| R3 | check_failed for passing checks | check_rows, post_commit_check[commit-clean] | killed (2) |
| R4a | missing commit-msg not named | check_covers_git_hooks[commit-msg-removed] | killed |
| R4b | edited commit-msg not compared | check_covers_git_hooks[commit-msg-edited] | killed |
| X1 | a check bind lands on no event | post_commit_check[commit-am-breaks] | killed |
| M10 x7 | each builtin's condition dropped | test_builtin[<check>/<failing state>] | killed on the lane at `93f2f492` (logs `i1e-green-mut2-M10*`, E "was let through") |
| M10build | self-audit-section checks every merge (L314 (a) scope dropped) | test_builtin[self-audit-section/non-build-merge-without-lines] | killed |
| M10table | the notes-table form dropped (L314 (b)) | test_builtin[seen-failing/test-named-in-table-row-plain-error-cell] (RED `ec75c8c6`) | killed at `11d11cf0` (`i1e-green-mut3-M10table`: E "…failed on its passing state"); it survived at `93f2f492`, whose case had an `E ` cell |

{#mutants-body}

## The L323 fold (bsd-i1e r1) {#fold-l323}

- **B1**: the report's last line depends on the trigger (`checks.next_step`), quoted from
  the code: at trigger one "the commit was not made: fix, stage the fix, and run `git commit`
  again (HEAD is still the previous commit)"; with MERGE_HEAD held "the merge commit was not
  made and MERGE_HEAD is kept: fix, stage the fix, then run `git commit` to conclude the merge";
  at trigger two "commit <short> is made: fix it and amend before the lead merges" (i1e-c-M3,
  L327). The eleven units' Fix lines say what to change, never "amend" or "merge again".
- **B2**: `scripts/checks/gmd-lint.sh` resolves the dev interpreter: RMX_DEV_PYTHON, the
  checkout's `.venv-eval`, then the origin's `.venv-eval` (a clone's origin is the dev tree);
  none, or no wrapper: exit 127, `could not run`. Probed: a clone of a clone (no venv anywhere)
  exits 127 naming it; a clone whose origin is the dev tree lints (0 errors).
- **B3**: `save-state --commit` runs `git add -A` and `git commit` through `_save_state_commit`
  (exit code and stderr read, the commit bounded by the check timeout + 60 s): a stopped commit
  passes the hook's report to stderr and fails naming the checks ("the commit was stopped by
  the commit-msg hook's check(s) pop-in-commit; nothing was committed and the changes stay
  staged"); "nothing to commit" stays a success. Probed with a stopping hook, a clean commit and
  an empty tree. `_ss_sh` is no longer on this path.
- **S1**: trigger two judges a merge whose HEAD's branch is not `master` (`checks.on_trunk`) as a `commit` over its range, never with the merge checks (L323 (1); built as written in the L327 fold);
  fixed-is-reachable's hook-mode trunk test uses the same function.
- **S2 / M2**: the clone leg decides on its own trigger, `checks.LEG_CALL_RE`
  (`^git +(-C +\S+ +)?(commit|merge)( |$)` against each simple command's words from their
  start; `LEG_SKIP_RE` drops `merge --abort|--quit`), not on each unit's bind: a quoted
  `git merge` (`git log --grep 'git merge'`), `merge-base` and `commit-tree` never trigger it,
  and `git -C <dir> commit` is judged in `<dir>`. The sidecar's PostToolUse literals are the
  leg's (` commit`, ` merge`). The packaged and local units bind the same two forms (split in
  two binds so each bind's prefilter is in its fire envelopes; pass fixtures for `merge-base`
  and `merge --abort`). A (repo, HEAD) is judged at most once per session (a once marker beside
  the session's once entries).
- **M1 (under-match, stated)**: gmd-lint lints the working tree, not the commit: a partial
  stage can pass or fail on content outside the commit.
- **M3 (under-match, stated)**: at trigger one `--amend` is judged on the index against HEAD,
  the commit being amended, so an amended release whose bump is already in HEAD runs as a
  `commit`, not a `release`.
- **S3**: the AC-9 record is corrected ([[instruction-check-replay#pop]],
  [[instruction-check-replay#self-audit]]).

Mutants, one per item, each built as a commit (tags `mut/i1e-L*`) and run on the lane
against its killing case only (logs `workflow/review-output/i1e-green-mut4-<id>.log`, L1m
`i1e-green-mut5-L1m.log`):

| # | Item | Mutation | Killing case | Result |
|---|---|---|---|---|
| L1 | B1 | every stop says the trigger-two "amend" text | test_hook_stop_says_commit_again[commit] | killed: "B1: a trigger-one stop says amend" |
| L1m | B1 | the MERGE_HEAD branch of `next_step` dropped | test_hook_stop_says_commit_again[merge] (RED `e84b7ccf`) | killed at `d97ae2a8`: "rmx's report does not say MERGE_HEAD is kept"; it survived RED's first case |
| L2 | B2 | no interpreter exits 2, not 127 | test_gmd_lint_in_a_clone[no-interpreter] | killed: "a missing dev interpreter is not `could not run`" |
| L3 | B3 | a stopped commit returns no error | test_save_state_commit_stopped_by_the_hook | killed: "save-state --commit exited 0 after the hook stopped it" |
| L4 | S1 | the trunk test dropped | test_post_leg_merge_scope[task-branch] | killed: "a task-branch merge ran a merge check" |
| L5 | S2 | `LEG_SKIP_RE` dropped | test_post_leg_bind_and_once[merge-abort] | killed |
| L5g | S2 | `LEG_CALL_RE` unanchored | test_post_leg_bind_and_once[log-grep] | killed |
| L5c | M2 | the `-C <dir>` group dropped | test_post_leg_bind_and_once[git-C-commit] | killed: "`git -C <repo> commit` was not judged" |
| L6 | S2 | the once marker not read | test_post_leg_bind_and_once[repeat-same-head] | killed: "the same HEAD was reported twice" |

S3 is a record correction, with no mutant; M1 and M3 are stated under-matches. RED's G1-G3 cases
pass on this code (`i1e-green-l323-new2` at `2504345a`: 63 passed, 1 failed, the B2
origin-venv-eval fixture RED then fixed at `a73bed2a`).

Final set on `d97ae2a8` (the I1.e files, the files RED touched, `test_save_state`,
`test_repo_hooks_in_sync` and the repo guards):

- `i1e-green-final2-a` (rmxtest2, sha `d97ae2a8`): 204 passed;
- `i1e-green-final2-b` (rmxtest1, sha `d97ae2a8`): 587 passed, 1 skipped.

{#fold-l323-body}

## The L327 fold (bsd-i1e confirm-lite) {#fold-l327}

Small fold, test first (L165): the cases were committed at `4975002e`/`e331e4c0` and seen
failing on 94e4d9ca's code (tag `l327/base-check`), then the fix `aa2a7531`.

- **c-S1**: `scripts/checks/gmd-lint.sh` walks `origin` hop by hop for a `.venv-eval` (local
  paths only, at most 5 hops, a cycle stops it), as `scripts/gmd_memdir.py` walks it; a GREEN
  clone made from a RED clone, two hops from the dev tree, now lints. Case
  `test_gmd_lint_in_a_clone[two-hop-origin]`.
- **c-S2**: a merge into a task branch in a clone runs the commit checks over its range (it ran
  nothing). Case `test_post_leg_merge_scope[task-branch-commit-check]`: a `bug-777` in the merge
  message with no registry row is reported by registry-row; no merge check runs.
- **c-M1**: a `could not run` line carries the command's own last stderr line (gmd-lint: "no dev
  interpreter …"); sh's generic class is the fallback. Asserted in
  `test_gmd_lint_in_a_clone[no-interpreter]`.
- **c-M2 (under-match, stated)**: `git -c k=v commit` does not match `LEG_CALL_RE` (only `-C`
  is allowed between `git` and the verb); 0 of 10,944 distinct Bash commands in 3 days.
- **c-M3**: the B1 text above is quoted from the code.

{#fold-l327-body}

## Final state {#final}

Final sha `11d11cf0` (RED's folds `7c2ac0bb`, `68eb30f2` (L319 D1 narrowed), `ec75c8c6`
(M10table kill) merged on GREEN's `fbb5998b`). The focused final set (L318: the I1.e files,
the files RED touched, `test_repo_hooks_in_sync` and the repo guards; the 0.88.0 full suite is
the importer gate):

- `i1e-green-final-a` (rmxtest2, sha `11d11cf0`): 187 passed, exit 0;
- `i1e-green-final-b` (rmxtest3, sha `11d11cf0`): 544 passed, 1 skipped, exit 0.

The flags below are history: each one is folded or ruled (L306, L307, L314, L319).

{#final-body}

## Flags {#flags}

- RED's `test_builtin` (15 cases) cannot pass: `_POP` and `_REGISTRY` hold `{#root}` and go
  through `str.format` (`KeyError: '#root'`, same at the base). With `{{#root}}` patched in
  memory, all 15 pass, and the seven M10 mutants each fail their state ("was let through").
- RED's tests to extend: `test_instruction_units.py::test_apply_compiles_local_units`
  (packaged checks now compile into the sample project); `test_verb_parity.py` PAIRING and
  CLI_INVOKE rows for `rules_check`.
- Verify set on `7e353d16` (logs `i1e-green-verify-a`: 19 failed / 839 passed;
  `i1e-green-verify-b`: 3 failed / 690 passed, 1 skipped, 1 xpassed). Beyond the above, three
  existing tests assume a project whose layers hold no unit, which L304 (5) ends (the packaged
  checks are in every project, and their PostToolUse binds render the PostToolUse entry and the
  sidecar): `test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option
  [tool-units-deny-gate]`, `test_hooks_reproducible.py::test_check_classes
  [sidecar-stale-removed]`, `::test_check_compiled_file_absent[zero-units]`. Each needs
  `build_no_check_site`. The cost the lead may weigh: every project with PostToolUse in the
  option now pays one bash per tool call for the prefilter (I1.b3 trap 1's saving is gone).
- `test_wallclock_census.py::test_the_tree_passes_the_wallclock_census`: RED's
  `secs < 30` (test_commit_msg_hook) and `secs < 20` (test_unrunnable_check_fails) are
  unlisted wall-clock bounds (29.4 #r3-rule).
- GREEN-added branches no test kills (for RED): never-red's collected-files filter,
  pop-in-commit's POP-changed-in-the-merge-commit clause and its no-POP skip, registry-row's
  and open-findings' no-file skips. Dropping the never-red filter was tried by hand: RED's
  cases still pass.

{#flags-body}
