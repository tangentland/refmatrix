---
gmd: "0.1"
id: impl-chg-w1
title: "chg-w1: window 1's two promotions to deny (L591) and its four over-blocks, bug-660 to bug-663 (A1)"
tags: [implementation-summary, instructions, window-1, change]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-08
---

# chg-w1 {#root}

rel: implements -> [[agent-brief-chg-w1]]
rel: derives-from -> [[window1-review-2026-12-07#asks]]
rel: derives-from -> [[bug_registry#bug-660]]
rel: derives-from -> [[bug_registry#bug-661]]
rel: derives-from -> [[bug_registry#bug-662]]
rel: derives-from -> [[bug_registry#bug-663]]

kind: change

Branch `chg-w1`, base `7f21020c`. One agent, no red run (L413-L415). The lead's design answers
are A1 (Q1-Q3, option (a) each), given after a replay of the 13 reviewed over-block commands,
pulled from their transcripts, through `decide()`. A2 raised the limits. {#lead}

## Orient {#orient}

- Recall (window 1, `where: store`): `reference_subagent_hook_ask_stalls_2026_11_29` (an ask
  stalls a background subagent; bug-396). Nothing else bearing.
- Registry, family `generated-config` and the `where: store` mechanism: bug-395 (the slug
  resolver, a sibling, not touched), bug-396 (fix (a), the `cd $(mktemp)` shape, already built
  as P5/P10), bug-664 (a clone's `install-hooks --check` reads the global store; met here,
  worked around with a one-process `REFMATRIX_ROOT` under a throwaway HOME). No row could be
  withdrawn: each has approved over-blocks on record.

{#orient-body}

## Changes {#changes}

1. **Promotion (L591)** `2d4a00f3`: `find-from-root` and `no-skipped-groups` are `kind: deny`
   (2.0.0, a contract change, L241), the comment naming L591; VERSIONS rows appended
   (`scripts/template-versions.py --append`, check clean); `.claude/rmx-instructions.json`
   regenerated with the clone's code (`hooks.render_artifacts`, throwaway HOME; only the
   compiled table kept, the installed agents' id and stamp churn reverted, bug-387). Tests:
   `FIRST_DENIES` reads `deny` for both; the first-deny unit-file test reads the L591 comment;
   `test_window_one_asks_through_the_hook`'s shipped layer is `hub-start` (`f685e54d`).
2. **bug-660 / bug-662** `39be8d1b`. The brief's premise (HOME / RMX_HOME as scratch) was
   wrong and A1 replaced it: rmx opens the cwd's project store first, so those are never read
   as a root. Three mechanisms, each in one place:
   - `shell_calls.calls`: a `;` inside an open loop, `{ }` group, `if` or `case` ends no `&&`
     list (`new_list`; fix-0920b's `D=$(mktemp …) && for …; do (cd $D …)`);
   - `shell_calls._segments` leaves an `FN` marker at a dropped function head; `calls` gives a
     body call the body did not move the `sites` of each later call of the function;
     `instructions._site_views` judges it there, in `_bind_fires` and `effective_targets`
     (build-h1c2's `R() { … rmx "$@"; }; cd $P && R init`);
   - `shell_calls.line_bindings` + `instructions._scratch_text`: an unresolved target whose
     leading `$NAME` the line binds only to temp-root paths (a literal, `$(mktemp …)` there, or
     such a name plus a suffix) is judged as a fresh dir (bsd-0902, green-1m, perf-tuner).
   Accepted under-matches (A1), named in `dev-rmx-live-store`'s comment: a sourced file or the
   inherited environment rebinding the name; a `..` held in a variable of the path's rest. The
   clone case is a fixture (`add-all-shared-tree`), no code.
3. **bug-661** `39be8d1b`: new `when:` state `ref-off-branch: {branch: master}`
   (`instructions._ff_to_branch`), bound on both `deploy-from-master` binds: `merge --ff-only
   <ref>` / `pull --ff-only origin <ref>` pass when `<ref>` is an ancestor of `master` in the
   deploy tree's local origin; anything unread keeps asking. Test
   `test_deploy_fast_forward_to_master` (a dev repo, its clone as `~/refmatrix` under a test
   HOME).
4. **bug-663** `39be8d1b`, `949b9c30`: new `where: project` (`instructions._in_project`,
   stat-only): `.claude/rmx-instructions.json` at the target's work-tree top, or, in no work
   tree, at the nearest directory above it (`949b9c30`: the lane's sandbox project is no git
   repo, and `test_window_one_asks_through_the_hook[tdd-pack-*]` saw nothing fire); an
   unresolved `cd` holds (`_where_at`). `test-output-to-file` 1.1.0 binds it; its fixtures
   carry a marker repo, plus a pass in a repo without one.

Replay of the 13 reviewed commands at `39be8d1b` (the scratchpad's `w1eval.py`, live cwd, the
hook's temp roots): all 13 over-blocks pass; the right fires still ask (fix-bsdpass-l369's
HOME-only dev-tree run, the dev-tree `git commit -am`); the 2 unclear (`install-hooks --check`
in the dev tree) still ask. Two judgments changed and are reported: window 1's right fire
`merge --ff-only cd330a51` passes today because `cd330a51` is on `master` now
(`git merge-base --is-ancestor cd330a51 master` exit 0); the test's `rel-x` commit is the
off-master case. bsd-0900's planted probe ran in a `mktemp` dir, so `test-output-to-file` no
longer asks on it (it still fires `no-skipped-groups`, now a deny). {#changes-replay}

## Census {#census}

`where:` targets are read in two places, `_bind_fires` (command binds) and `effective_targets`
(the rest, and the commit checks); both go through `_site_views`. The temp-root rule is applied
in `_bind_fires` only: the four units are command binds, and `effective_targets` is given no
temp roots. The `UNRESOLVED` hold is one place, `_where_at`, now for `store` and `project`.
Non-dispatch `shell_calls` readers (bug-318's milestone capture) are untouched: `open_groups`,
`cond` and `FN` exist in dispatch mode only. {#census-body}

## Tests {#tests}

- `chgw1-instr`: did not run (`-n` given to a lane with no xdist; pytest exit 4).
- `chgw1-instr2` at `f685e54d`, `tests/test_instruction_units.py` and
  `tests/test_instruction_dispatch.py`: 2 failed, 542 passed in 621.07s. Both failures were
  `test_window_one_asks_through_the_hook[tdd-pack-main|sub]` (E `assert None == 'ask'`;
  `nothing answered`): `where: project` read the sandbox project, which is no git repo, as no
  project. Fixed in `949b9c30`.
- `chgw1-fix` at `949b9c30` (the fix surface, L411: the two failures and the cases of the
  changed function): `test_window_one_asks_through_the_hook` (6),
  `test_first_denies_fire_and_pass[test-output-to-file|dev-rmx-live-store|add-all-shared-tree]`,
  `test_scratch_store_under_a_temp_root` (2), `test_deploy_fast_forward_to_master`: 12 passed
  in 56.51s.
- Before commit, the six units' fixtures through `instructions.run_fixtures`: all ok (9/9, 7/7,
  8/8, 12/12, 7/7, 7/7).

{#tests-body}

## Self-audit {#self-audit}

```
SA-1 real:     the 13 window-1 commands through instructions.decide at the live cwd (w1eval.py)
               -> 13 over-blocks pass, the right fires ask (#changes-replay)
SA-10 power:   N/A, kind: change (no red run, L413-L415); the registry symptoms are the evidence,
               and each over-block asked at 7f21020c in the same replay
SA-8 handoff:  bug-664 met, not fixed here (its own row); the temp-root rule is not applied in
               effective_targets (no unit needs it; stated in #census)
```

## Open items {#open}

- The lead closes bug-660 to bug-663 at the merge (their Fix and Guard cells are written).
- `effective_targets` does not apply the temp-root rule (no unit needs it today).

rel: related-to -> [[bug_registry#bug-664]]
