---
gmd: "0.1"
id: impl-chg-texts
title: "chg-texts: L612's round cap and labels, L613's RED author, and the L610 sites green-0940cf's A4 missed"
tags: [implementation-summary, process, change, l610, l612, l613]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-08
---

# chg-texts {#root}

rel: implements -> [[agent-brief-chg-texts]]
rel: implements -> [[overhead-cuts-2026-12-08]]

kind: change

One agent, no red run, two rounds (dispatch; A1). Branch `chg-texts` from master `c69dec48`.
Round 1 wrote L610's cuts 1 and 3-7 and L612 (`d1a84a5e`, regenerated `c6584eb8`). Master then
merged green-0940cf's A4, the same L610 texts (`9b4bd769`). By the lead's correction, master is
merged in (`7f28cf05`) with master's text kept wherever both state a rule. Round 2 (`96a35b8a`,
regenerated `83b8d911`) adds L612 with the lead's labels, L613, and the L610 sites A4 missed.
A last merge of master `d531927f` (`f0317a58`: G11a, chg-rounds' L612 hook, L614) is followed by
the hook's label convention in the texts and the brief's own amendments as hook entries.
{#lead}

## Kept from round 1, and why {#kept}

Each of these is a site A4 did not change, so master still stated the old rule there:

- `.claude/rules/bug-registry.md`: the search before logging covers the ch-bsd reports in
  `workflow/bullshit/`, where a MEH now stays (cut 6).
- `workflow/plan-of-plans.md` `#queue-l355-list`: a row no longer carries the agent and clone
  in flight, and it changes at merges and releases only (cut 5).
- `workflow/bullshit/IMPRESSIONS.md` line 9: the window's own cap line says 80 and once per
  release (cut 7; `de415ada`).
- Re-applied on master's text in round 2, from round 1's edits:
  - `process-v2`: master added an L610 sentence but kept a major finding under RED and GREEN
    in `#flow`, the group row, the dividing line and `#testing`, and "SKETCHY and MEH become bug
    rows" in `#review`.
  - `dispatch-red-green`: "SKETCHY and MEH rows" became "SKETCHY rows".
  - The save-state command's check of rows "marked running, in flight or dispatched".
- New in round 2 on the same grounds: `ch-implement` (packaged) still gave a major finding RED
  and GREEN.

Everything else in round 1 is dropped for master's wording. That includes `bsd-pass`: master
states the shared-code confirm in `#checklist-lead` and `#one-pass`, and its installed copy is
9,990 of its 10,000 B limit, so round 1's `#confirm` and `#patterns` lines are left out. The rest
dropped for master's wording: the stance, `dispatch-red-green`'s
finding section, the brief items, ORCHESTRATION's sections, `ch-builder`, `ch-bsd`, the
overlays, the operating rules, the check script and unit, `release-deploy`, `CLAUDE.md` and
`PROJECT_PROFILE.md`. {#kept-body}

## Round 2 {#changed}

- **L612, at most 4 rounds, by label:** a work amendment is `- **A<n> …` and counts as a round;
  a `Raise`, `Ruling` or `Correction` is none; past round 4 a fresh agent of the same type takes
  the work. Sites: `brief` 3.1.0 (item 10 and a new `#amendments` section, which also holds the
  raise rule moved out of item 8), ORCHESTRATION `#rounds`, `CLAUDE.md` step 1,
  `dispatch-red-green` 3.1.0 item 5, the operating rules `#reporting`, `process-v2` `#changes`
  item 9. An answer to an ask was recorded as `A<n> (ask: …)`, which the label rule would count
  as a round. ORCHESTRATION `#asks` and the operating rules now record it as
  `Ruling (ask: <kind>; <anchor>)`; an answer that gives new work is an `A<n>`.
- **L613, who writes RED:** at about 8 RED rows or fewer, the architect writes RED in the
  spec's run, sees each test fail on a lane, and commits spec and tests together. A larger
  feature and a class fix keep a RED agent. GREEN is always its own agent, and the lead writes
  no tests. Sites:
  - the stance 4.1.0 (598 B) and its rendered regions;
  - `dispatch-red-green` `#lead` item 4 and `#red`, and `brief` item 1;
  - `ch-architect` 1.3.0 (`#red-with-spec`) and its overlay (operating rules,
    `LANE_GUARDS=0`, notes table);
  - `ch-builder` 2.1.0 and its overlay (RED for the rest);
  - the packaged `ch-specify` 1.3.0, `ch-tasks` 1.2.0, `ch-test-gen` 1.2.0 and
    `ch-implement` 2.1.0;
  - `CLAUDE.md` step 2, `PROJECT_PROFILE.md` `#agents`, ORCHESTRATION `#roles-lead`,
    `#roles-models` and `#task-feature`, `process-v2` `#kinds` and `#testing`;
  - `lead-writes-src` (the lead writes no tests).
- **Generated:** `VERSIONS.json` rows by `scripts/template-versions.py --append` (11 rows; round
  1's rows were dropped with master's table). Installed copies, `-local` skills,
  `rmx-instructions.json` and the stance regions come from `install-hooks --apply` under the
  clone's code (`REFMATRIX_ROOT=<clone>/.refmatrix`, throwaway HOME) with `--no-claude`. That run
  also reaps `.claude/settings.json` and rewrites `.claude/rmx-hooks.json`, so both were restored
  from git.
- **Test moved with its text:** `tests/test_repo_hooks_in_sync.py` `_SPLIT_CLAUSES` (the
  stance's L613 clause).

{#changed-body}

## The hook's label convention {#labels}

The texts match `agent_limits.count_rounds` and `_rounds_reason` and `docs/INTEGRATION.md`
`#agent-run-limits`. Every amendment is one column-0 list entry below `## Amendments`, outside a
code fence. A `- **A<n> …` entry is a round, and the dispatch is round 1. A `- **Raise …`,
`- **Ruling …` or `- **Correction …` entry is no round. At a 5th round the limits hook denies
every tool but SendMessage, and no `limits:` line lifts it. Sites:
- `brief` 3.2.0 `#amendments`;
- ORCHESTRATION `#rounds` and `#asks` (an ask's answer is a `- **Ruling (ask: …)` entry);
- the operating rules `#asking` and `#reporting`;
- `CLAUDE.md` step 1.

This brief's A1 heading is now a `- **A1` entry. The lead's ruling on the ask and its two
corrections are `- **Ruling` and `- **Correction` entries. `count_rounds` on the brief gives 2.
{#labels-body}

## The final run's fixes {#final-fixes}

The first final run (`chg-texts-final` at `3b251f0b`) had 3 failed and 1230 passed. Each failure
came from this branch:

- `test_instruction_units.py::test_first_skills_are_units[bsd-pass]`: E `bsd-pass: SKILL.md is
  10,217 B; the limit is 10,000 B (#preloads)`. Fixed by taking master's `bsd-pass` back
  whole; its 5.0.1 row was removed.
- `test_instruction_units.py::test_brief_checklist_names_effort_by_role[None]`: E `the agent
  table does not give ch-builder ('two instances', 'high')`. `PROJECT_PROFILE.md` `#agents`
  says "two instances" again.
- `test_hooks.py::test_packaged_templates_hold_no_project_specifics`: E `a ruling or question
  id (L-row / Q-row)` at 9 lines of `brief`, `dispatch-red-green`, `ch-architect`,
  `ch-builder` and `bsd-pass`. The ids were removed from the packaged files; the repo-local
  texts keep them.

The rows for the four packaged files whose bodies changed again (unreleased, on this branch
only) were rewritten at the same versions. Their installed copies were replaced with
`--force` under the throwaway HOME, because their earlier bytes matched no row any more.
{#final-fixes-body}

## Tests {#tests}

Run of record, guards on (L609): `chg-texts-final3` at `ce46a279`, 1322 passed, 1 skipped,
1 xfailed. It ran `tests/test_instruction_units.py`, `tests/test_hooks.py`,
`tests/test_repo_hooks_in_sync.py`, `tests/test_instruction_checks.py` and
`tests/test_agent_limits.py`, with the repo guards. Before it, `chg-texts-final2` at `3093a778`
had 1146 passed, 1 skipped and 1 xfailed, after `chg-texts-final` at `3b251f0b` had 3 failures
(`#final-fixes`).
`chg-texts-final` also ran `tests/test_instruction_checks.py`, `tests/test_composition.py`,
`tests/test_install_commands_user_level.py` and `tests/test_docs_generated.py`, which passed.

## Self-audit {#self-audit}

```
## Self-audit
SA-1 real:     the clone's `install-hooks --check` -> every instruction artifact generated and
               current; the hooks drift is the baseline's (53 path-prefix lines: the settings
               name the dev tree); impressions-cap.sh in a scratch repo -> 80 lines rc=0,
               81 lines "has 81 lines in this commit; the cap is 80" rc=1; gate texts under the
               2,000 B inject cap (brief 1,720, dispatch-red-green 1,805);
               ./scripts/lint-gmd.sh -> 0 errors, 0 warnings
SA-10 power:   N/A: kind: change, no red run (L413-L415); the one test changed is the stance
               guard's clause list, moved with the text it reads
SA-8 handoff:  see #open
```

## Open {#open}

- The merge commits `7f28cf05` and `f0317a58` fail `fixed-is-reachable`, on bug-720 and on
  bug-454, bug-469, bug-700 and bug-702. Those rows are master's own and came in with the
  merges: a merge of master into a branch is judged as a branch fix. Nothing on this branch
  writes them.
- POP row `ak`'s next step tallies `A<n> (ask: …)` amendments. Under L612's labels an ask's
  answer is a `Ruling (ask: …)`, so the tally reads `(ask:` whatever its label. Row ak is the
  lead's to reword.
- bug-491 (withdrawn: covered) was covered by the rule that a teammate also sends its report by
  SendMessage, which L610 retires. It reopens if a report is lost.
