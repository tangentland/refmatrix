---
gmd: "0.1"
id: impl-fix-pins
title: "fix-pins: bug-654 and bug-656, tests read the value they guard (kind: bug fix)"
tags: [implementation-summary, bug-fix, tests, templates, versions, budget]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-07
  author: fix-pins
---

# fix-pins {#root}

rel: implements -> [[agent-brief-fix-pins]]
rel: related-to -> [[bug_registry#registry]]

kind: bug fix

Branch `fix-pins` in `/Volumes/littlebig/refmatrix-fix-pins`, base `7969dba1` (0.93.1 as
deployed at `6eed8fd6`, plus the brief). No red run (L413-L415): full-0931's E lines at
`822fe07e` (the registry symptoms of bug-654 and bug-656) are the evidence. No `src/` file
changed. {#where}

## Orient {#orient}

- Memory recall (`rmx-master memory recall "test pins a literal value the change bumps"`):
  nothing on point (save-states and one bound impression).
- The mod's `mcp__rmx__memory_recall` failed in this session ("no hook answered this call"),
  so lookups ran through `scripts/rmx-master` and the clone's files.
- Registry: bug-654 and bug-656 name each other as one mechanism; bug-655 (the installed
  copies) is the re-render leg, fixed at `6eed8fd6`. No earlier row of the mechanism. {#orient-body}

## Census and fix {#fix}

The mechanism: a test pins a packaged template's `metadata.version` (or a generated budget) as a
literal, so the change the test guards breaks it. Every site in `tests/` of a literal version
table (`grep` for `_VERSION = {` / `VERSIONS = {`):

1. `_SKILL_VERSION` (`tests/test_instruction_units.py`, `test_first_skills_are_units`): the
   failing site.
2. `_UNIT_VERSION` (same file: the gate triggers in `test_first_skills_are_units`, and
   `test_first_denies_inventory`).
3. `PACK_VERSIONS` (`tests/instruction_units_support.py`, `pack_problems`).
4. `_CHECK_VERSION` (`tests/test_instruction_checks.py`, `test_first_checks_table`).

One helper, `instruction_units_support.released_version(rel)`, returns the version of the
template's newest `templates/VERSIONS.json` row, and asserts the row exists (a file with no row
fails; no silent 1.0.0 default). All four tables are gone; every site reads the helper. The
claim stays: each file carries a version, and it is the one its newest release row records, so
a bump with no row, or a row with no bump, still fails. The scope widened past the brief's one
site (sites 2-4); the lead was told by SendMessage with the options and this pick before the
build (L562).

bug-656: the `--timeout` token is asserted against `hooks.PROMPT_RECALL_TIMEOUT_S`, plus an
assert that the budget differs from `HANG_GUARD_S` (otherwise the `with_budget` swap leg cannot
show anything). Renamed for the budget:
`test_bug228_the_generated_recall_command_carries_its_budget_and_with_budget_swaps_only_it`.
`tests/test_hook_install_and_promote.py:703` (`PROMPT_RECALL_TIMEOUT_S == 10`) is left as is: it
pins L554's ruled value on purpose, and is not a test of something else. {#fix-body}

## Tests {#tests}

One run at the committed sha `4a0c4eb6`, mini lane slot `rmxtest1`, log
`workflow/review-output/fix-pins-4a0c4eb6.log`: `tests/test_instruction_units.py`,
`tests/test_instruction_checks.py` (added: site 4), `tests/test_timing_helpers.py`,
`tests/test_repo_hooks_in_sync.py`. Tally: **611 passed, 1 skipped, 1 xfailed** (exit 0).

`tests/test_repo_hooks_in_sync.py` passes, so bug-655's re-rendered copies at `6eed8fd6` are
current; nothing was changed for it. {#tests-body}

## A1: each converted site can fail {#a1}

Commit `a3d1c9f6` on branch `fix-pins-plant` (from `4a0c4eb6`; a plant, never merged) bumps
one template per site a patch above its newest VERSIONS.json row, so the two sides the guard
compares (the template file, the table) disagree. Mini lane, log
`workflow/review-output/fix-pins-plant-a3d1c9f6.log`: **5 failed in 1.42s**, each on its version:

- `test_first_skills_are_units[brief]` (skill site): E `assert '2.3.2' == '2.3.1'`
- `test_first_skills_are_units[bsd-pass]` (gate site): E `bsd-pass-gate: a packaged trigger
  carries metadata.version: 1.0.1 (L241)`, `assert '1.0.2' == '1.0.1'`
- `test_first_denies_inventory[find-from-root]`: E `assert '1.0.2' == '1.0.1'`
- `test_pack_files_are_well_formed`: E `skills/ch-bsd-node/SKILL.md: metadata.version is
  '1.1.1', want 1.1.0`
- `test_instruction_checks.py::test_first_checks_table[seen-failing]`: E
  `assert '1.3.1' == '1.3.0'`

{#a1-body}

## Registry {#registry}

bug-654 and bug-656: Fix `4a0c4eb6`, Guard the tests above. bug-655: Fix `6eed8fd6` (its
class stays bug-650's units-compile leg). The three Status cells stay `open`: the commit check
`fixed-is-reachable` (R162) refuses `fixed` from a branch, so the lead records it on master at
the merge.

Withdrawal (L577): neither row could be withdrawn. Both were red in the release's full suite,
and a red test is fixed or marked strict xfail, never left (test discipline rule 8); the fix
costs less than the xfail and its row. {#registry-body}

## Self-audit {#self-audit}

```
SA-1 real:     the four files on the mini lane at 4a0c4eb6 -> 611 passed, 1 skipped,
               1 xfailed (fix-pins-4a0c4eb6.log). Before the commit, a read of every
               templates/{skills,triggers,rules,checks,practices/tdd} unit's metadata.version
               against its newest VERSIONS.json row -> "0 []" (no file without a row, no
               mismatch), so the helper's no-row assert fires for none of today's files.
SA-10 power:   kind: bug fix, no red run (L413-L415); A1's plant run (#a1) shows all
               five converted sites failing on a planted mismatch. The seen-failing evidence is
               full-0931 at 822fe07e: test_first_skills_are_units[brief] E assert '2.3.1' ==
               '2.1.0'; test_bug228_..._5s_budget_... E assert (1 == 1 and 10.0 == 5.0).
SA-8 handoff:  none. The class leg of bug-655 (a template commit re-renders the repo's copy)
               is bug-650's open row, unchanged.
```

{#self-audit-body}

## Open items {#open}

- None in scope. The tool-call note: the session's `mcp__rmx__memory_recall` returned "no hook
  answered this call" (the mod registered the tool, nothing served it); reported to the lead.
  {#open-body}
