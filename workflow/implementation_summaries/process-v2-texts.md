---
gmd: "0.1"
id: impl-process-v2-texts
title: "process-v2-texts (POP row 1j parts 1-3): the skills and stance at process v2, three commit checks retired, the spec-lessons skill"
tags: [implementation-summary, process-v2, skills, checks, spec-lessons]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# process-v2-texts {#root}

rel: implements -> [[process-v2#changes]]

A change under process v2 (L385-L388), one agent (build-1j, brief `workflow/agents/build-1j.md` on
master). Branch `process-v2-texts`, base
`05688aa2`. {#lead}

## What changed {#changed}

**Part 1** (`6c42d981` test first, `ee0b77dd`, `abd6f2ff`):

- Packaged texts:
  - `bsd-pass` 4.0.0: ch-bsd runs at a release or at a plan's completion, never per feature, and
    there is no early look. Each iteration narrows: pass 2 checks only pass 1's BULLSHIT fixes,
    and a BULLSHIT still open after it goes to the user. SKETCHY and MEH findings become bug
    rows. The severity table is unchanged.
  - tdd `stance.md` 2.0.0: fixes bsd-h1c3 partial S1.
  - `practice.md` 1.2.0, `dispatch-red-green` 2.0.0: the work is classed as a feature, a change,
    a bug fix or a bug-fix group, and GREEN runs its own tests.
  - `brief` 2.0.0: a fixed template plus the delta, 40 lines or fewer. Item 1 is the kind of
    work, and the PROFILE's pointer now names item 9.
  - `self-audit` 2.0.0: three questions, keeping their ids SA-1, SA-10 and SA-8.
  - `ch-builder` core 1.0.1.
- Local texts:
  - `lane-verify` 2.0.0.
  - `release-deploy`: the flow report (L384) and the user's go / no-go (L388).
  - The implementer, test-engineer and architect overlays. The implementer's summary carries a
    "spec issues:" line.
  - H1.c3's `#install-note`.
- Scripts: `lane-local.sh` and `lane-mini.sh` add repo guards only with `LANE_GUARDS=1`, and
  log line 2 says so.

**Part 2** (`18553ced` test first, `d40fb7f8`):

- Removed: `handoff-ac`, `never-red` and `self-audit-section`, as unit files, as builtins, and
  their helpers.
- Kept: `registry_rows` and `_registry_ids`. `practice.md` 1.3.0 lists `completion:
  [seen-failing]`.
- seen-failing (unit 1.1.0) accepts a table row that names a test by its short name, when the
  row or its section (heading to heading) names the file.

**Part 3** (`a85cd202` test first, `4c98cb91`):

- `workflow/spec-lessons.md`: `#general` plus six `#subject-<area>` sections, seeded with
  2026-11-30's five cases.
- The local `spec-lessons` skill (id `skill-spec-lessons`), bound at SubagentStart for
  ch-architect. Its `#general` is the file's, and a test keeps the two equal.
- The architect's orient step 4 reads the subject sections the brief names.
- `task-spec.md` ends with "check the lessons for your subjects".

Every packaged bump has a VERSIONS row, appended with `scripts/template-versions.py --append`.
The test pins were updated: `_SKILL_VERSION`, `_TDD_SLOTS` and `_CHECK_VERSION`.

Generated artifacts were rendered by `hooks.render_artifacts` with the clone's code in a
throwaway HOME. A copy whose core did not change keeps its `id:` and `installed_from:` lines
(`c0e34de0`'s precedent). The render's own check reads clean: 0 of 51 artifacts differ.
{#changed-body}

## Tests, seen failing first {#seen-failing}

Logs are in `workflow/review-output/`.

| file | test | sha | E line |
|---|---|---|---|
| tests/test_test_lanes.py | test_a_slot_run_carries_every_marked_repo_guard[task-run] | `6c42d981` (1j-p1-red) | E AssertionError: guard node added to: |
| tests/test_instruction_checks.py | test_builtin[seen-failing/test-named-short-in-table-row-file-in-row] | `18553ced` (1j-p2-red) | E AssertionError: seen-failing/test-named-short-in-table-row-file-in-row: seen-failing failed on its passing state |
| tests/test_instruction_checks.py | test_builtin[seen-failing/test-named-short-in-table-row-file-in-section] | `18553ced` (1j-p2-red) | E AssertionError: seen-failing/test-named-short-in-table-row-file-in-section: seen-failing failed on its passing state |
| tests/test_instruction_checks.py | test_retired_checks_are_gone | `18553ced` (1j-p2-red) | E AssertionError: src/refmatrix/templates/checks/handoff-ac.md is a retired check and still ships (and never-red, self-audit-section) |
| tests/test_instruction_units.py | test_spec_lessons_feed_the_architect | `a85cd202` (1j-p3-red) | E FileNotFoundError: [Errno 2] No such file or directory: '…/.claude/skills/spec-lessons/SKILL.md' |
| tests/test_instruction_units.py | test_first_skills_are_units[spec-lessons] | `a85cd202` (1j-p3-red) | E AssertionError: skill `spec-lessons` (L) is not at .claude/skills/spec-lessons/SKILL.md |

The guard twins `…-file-elsewhere` and `…-e-dash` already failed at `18553ced`, and they are
meant to fail. {#seen-failing-body}

## Runs {#runs}

All runs are on `scripts/lane-local.sh`, group A. Line 2 of each log reads `repo guards added:
0 (a task run: …)`, as part 1's lane change intends.

- `1j-p1-A` at `ee0b77dd`: tests/test_test_lanes.py and tests/test_instruction_units.py. 481
  passed.
- `1j-p1-B` at `ee0b77dd`: test_repo_hooks_in_sync, test_composition and
  test_hooks.py::test_template_versions. 2 failed, 128 passed, 1 skipped:
  - the AC-30 stance guard, which still pinned L376's clauses; fixed at `abd6f2ff`;
  - the bug-441 XPASS below.
- `1j-p2-checks` at `d40fb7f8`: tests/test_instruction_checks.py. 79 passed, 1 xfailed.
- `1j-head-A` at `6b7a0c39`: tests/test_instruction_units.py and
  tests/test_repo_hooks_in_sync.py. 1 failed, 474 passed, 1 skipped. The failure is the bug-441
  XPASS.
- `1j-head-B` at `6b7a0c39`: tests/test_composition.py and test_hooks.py::test_template_versions.
  103 passed.
- `1j-head-C` at `6b7a0c39`: tests/test_hooks.py and tests/test_hooks_reproducible.py. 270
  passed.
- `1j-base-441` at base `05688aa2`: the same test fails the same way, `[XPASS(strict)]
  bug-441`. So the XPASS is the lane environment, not this branch.

No full suite was run (brief `#rules`). {#runs-body}

## Amendments 1-8 and the bug-441 xfail {#amendments}

The branch merged master `035f500a` (L389 to L392) with `scripts/merge-master.sh` at `67f1e034`.

- **The bug-441 xfail** (`75d10fd1`) holds only in its own state: a real checkout (`.git` is a
  directory) whose instructions option is on with a compiled check and that has no
  `.git/hooks/commit-msg`. A lane worktree has a `.git` file, so the test runs there as a plain
  test. It passed at `50a5efee` (1j-amd-red).
- **Amendments 1-7** (`50a5efee` test first, `58eefe6b` change):
  - Every packaged agent core states its effort. ch-architect, ch-performance-tuner and
    ch-security-auditor are xhigh; ch-builder is high; the six cores that had no effort get high.
    Each core gets a version bump and a VERSIONS row, and the copies are rendered.
  - PROJECT_PROFILE `#agents`: ch-architect runs on Opus 5.5 at xhigh, for task specs and ADRs.
    A new line says every other definition states its own effort, unset is high.
  - The table has no ch-doc-writer line, so amendment 4's doc-writer scope had no place to go.
  - Seen failing: `tests/test_hooks.py::test_core_effort_by_role[ch-builder-None]` failed with
    E AssertionError: agents/ch-builder.md: ["effort 'xhigh'; want 'high'"]. Nine other cores
    failed the same way, each on effort None or its old value.
  - Seen failing: `tests/test_instruction_units.py::test_brief_checklist_names_effort_by_role[None]`
    failed with E AssertionError: ["the agent table does not give ch-architect ('Opus', 'xhigh')"].
- **Amendment 8** (`8079dfb2` test first, `dc1e462d` change, `6e599297` guards):
  - The roster is now an explicit list without ch-test-engineer, ch-implementer and
    ch-gap-master. It was applied through `compose.write_files`, which removed the two generated
    overlay skills.
  - The render never removes an unrostered packaged agent copy; it reports it as "unrostered,
    not compared". So the three agent copies and the two retired overlays were removed with
    `git rm`.
  - The ch-builder overlay now covers RED and GREEN as two instances, and holds the test strategy
    the test-engineer overlay had.
  - Profile lines updated. `dispatch-red-green` 2.0.1 names roles. `lane-verify` 2.0.1 binds
    ch-bsd, ch-builder and ch-runner.
  - Three guards now compare over the roster.
  - Seen failing: `test_brief_checklist_names_effort_by_role[None]` failed with E AssertionError:
    ["the agent table does not give ch-builder ('two instances', 'high')", "the agent table still
    names ch-test-engineer …"].
  - Seen failing: `tests/test_repo_hooks_in_sync.py::test_this_checkout_rosters_one_build_agent`
    failed with E AssertionError: L392: the roster still holds ['ch-test-engineer',
    'ch-implementer', 'ch-gap-master'] (1j-amd8-red).

Runs at the new head:

| log | sha | files | result |
|---|---|---|---|
| 1j-head3-A | `6e599297` | test_instruction_units, test_repo_hooks_in_sync | 477 passed, 1 skipped |
| 1j-head2-B | `dc1e462d` | test_hooks, test_hooks_reproducible, test_composition | 377 passed |

No test file changed after `dc1e462d`.

- **Amendment 9** (`8fd84745`): the ch-builder core 1.1.0.
  - Step 5 now runs the task's own tests at its committed sha: no importer sweep and no repo-guard
    set. Tests re-run only when one is wrong, insufficient or broken, or on a regression.
    Verification is the release's full suite.
  - The report's item 3 now says "the test tallies".
  - The overlay sentence no longer names "the guards every verify set carries".
  - It has a VERSIONS row, and the copy is rendered.
  - No pin covers the text, so there was no test first.
  - 1j-amd9 (test_hooks, test_repo_hooks_in_sync): 156 passed, 1 skipped.
{#amendments-body}

## Self-audit {#self-audit}

```
SA-1 real:     seen-failing replayed on the real merges with RMX_CHECK_* set (clone code
               vs 05688aa2 code): H1.c3's merge b6551c53, 6 problems -> 1 (the one left is a
               row whose E cell names no error, a real bug-418 case); 26.7's merge 8982e089,
               7 -> 7 (its seven tests are named nowhere in that range, a real miss).
               The render: 51 artifacts, 0 differ after the writes.
SA-10 power:   see #seen-failing; each new test failed at its test-first sha for its reason.
               The must-fail plants are test_spec_lessons_feed_the_architect[edited-general,
               no-subject, template-line] and the twins …-file-elsewhere and …-e-dash.
SA-8 handoff:  each open item in #open names its owner (the lead, Q156, bug-446);
               no deferred AC.
```

## Open items {#open}

- **The retired checks are still in the deployed rmx.** It reports
  `handoff-ac: no builtin check` on every commit here (bug-446). After this merges and deploys,
  the compiled tables of fleet repos that still list the three checks hit the same error until
  each runs `install-hooks --apply` (release-deploy step 6).
- **The other packaged cores still describe the old process.** They wait for Q156. The
  RED/GREEN memory and bug-407's closure note are the lead's.
- **The fold is not built.** `workflow/spec-lessons.md` is seeded only; the lead folds it at
  release. No bug row's `spec-gap:` field exists yet, and no check enforces the `spec issues:`
  line.

- **The render never removes an unrostered packaged agent copy.** It reports the copy as "not
  compared" and leaves it, so Claude Code would still offer that agent type. Amendment 8 used
  `git rm` for this. If removal should go through the render, that needs an orphan rule (a bug
  row, the lead's call).
- **Packaged binds still name ch-test-engineer.** `dispatch-red-green`, `mutation-loop` and the
  `commit-before-mutation` deny are bound to ch-test-engineer and ch-implementer. In this repo
  nobody is preloaded with them, and the deny does not fire for a ch-builder acting as RED. The
  builder overlay carries the RED and GREEN essentials. A local bind for ch-builder is the
  lead's call.

{#open-body}
