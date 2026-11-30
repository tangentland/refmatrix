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

{#runs-body}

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
SA-8 handoff:  see #open.
```

## Open items {#open}

{#open-body}
