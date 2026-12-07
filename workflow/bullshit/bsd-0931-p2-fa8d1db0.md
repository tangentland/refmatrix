---
gmd: "0.1"
id: bsd-0931-p2-fa8d1db0
title: "ch-bsd pass 2 of 0.93.1 over 933bfa91..fa8d1db0 (the confirm of B1-B3, the merges since, fix-642 as a pull-in): B1, B3, S1 and 0931-CF1 hold; B2 holds at its four sites and stays open at a fifth (ch-implement); 1 SKETCHY"
tags: [ch-bsd, release, report, confirm, bug-642, bsd-pass]
metadata:
  node_type: report
  created: 2026-12-07
---

# bsd-0931 pass 2: 933bfa91..fa8d1db0 {#root}

rel: implements -> [[agent-brief-bsd-0931#amendments]]
rel: evidence-for -> [[bsd-0931-933bfa91]]
rel: contradicts -> [[process-v2#review]]

Written 2026-12-07T13:49-0800 by bsd-0931 (`ch-bsd`), under brief A1. The clone
`/Volumes/littlebig/refmatrix-bsd-0931` was fast-forwarded to master `fa8d1db0`, and A1 was
committed on the branch as `20f6ec64`, because it was an uncommitted edit in the clone. The
procedure is `bsd-pass` 4.1.2 `#confirm`: pass 1's BULLSHIT rows and the code each fix
touched.

**Verdict for 0.93.1.**

- **Without fix-642: NO-GO until two text fixes land, then GO.** B1, B3, S1 and the class fix
  0931-CF1 hold. B2 holds at its four sites, but a fifth text still states the old rule
  ([[#b2]]): that keeps the row open. The plan-24 move left three stale paths ([[#s1]]).
- **With fix-642: the same, plus one condition.** fix-642 adds no finding, but it must be
  merged with master first. That merge conflicts in three files, and fix-642's ch-bsd 3.2.0
  VERSIONS row is wrong for the merged text ([[#pull-in]]).

{#lead}

## Runs {#runs}

These are two of the four lane runs A1 allows (six in all with pass 1's two), both on the mini.
The logs are in the clone's `workflow/review-output/`.

- `bsd0931-p2-head` at `fa8d1db0`: `test_hook_install_and_promote.py`, `test_hooks.py`,
  `test_instruction_checks.py`, `test_agent_limits.py` and `test_test_lanes.py`. **391 passed,
  1 xfailed** (365 s), with `repo_guard` tests included because the files are named whole.
- `bsd0931-p2-642merge` at `601e70d1`: a trial merge of fix-642 `c7658488` into `fa8d1db0`,
  made in the scratch worktree `wt-p2` and never to be merged ([[#pull-in]]).
  `test_composition.py`, `test_hooks.py`, `test_hook_install_and_promote.py` and
  `test_instruction_checks.py`. **395 passed, 1 xfailed** (344 s).

Probes that ran outside the lanes:

- **The live commit check.** A commit on the scratch branch `bsd-0931-p2-probe` (`7f68a647`,
  never merge) planted bsd-pass `#checklist-lead` over the cap. The live PostToolUse runner
  (deployed rmx) answered `units-compile fail ... refused refmatrix/templates/triggers/
  bsd-pass-gate.md: ... the checklist is 2,135 B ... 1 of 9 check(s) ... did not pass`.
- **The check scripts in the scratch worktree:**
  - `units-compile.sh` exits 0 at baseline.
  - It exits 1 on a planted packaged template.
  - It exits 1 on a planted local skill that feeds a local trigger (`release-deploy` →
    `release-version-gate`, 2,615 B).
  - An installed copy of a packaged skill is not a unit source, so `.claude/skills/bsd-pass`
    exits 0, which is correct.
  - `release-row-shipped.sh` exits 1 on a planted `| **0.93.0** |` row ("its tag rmx--v0.93.0
    exists") and 0 on master.

{#runs-body}

## The confirm {#confirm}

### 0931-r1-B1 holds: close `fixed d19f0623` (the cut) + `fa8d1db0` (the mechanism) {#b1}

- `#checklist-lead` is under the cap (1,900 B of raw section text; the lead's count is 1,910),
  and every inject unit compiles: the units-compile baseline is
  exit 0, and the hook tests pass at `fa8d1db0` (391 passed).
- The (5) mechanism the row asked for is live through the runner users meet, as the
  `7f68a647` probe shows.
- Touched code:
  - brief `#checklist`, the bug-646 cut: 1,919 B, nine items, as L563 says.
  - The installed copies of brief, bsd-pass and ch-bsd equal their templates.
  - `gmd-lint.sh` now sources `dev-python.sh`. The lookup order and the 127 exits match the
    old inline walk.
- The class fix row **0931-CF1 closes** with it (`fixed fa8d1db0`): the PATTERN's class fix
  (`#class-fix`) is built as written, with its planted must-fail fixture.

### 0931-r1-B2 holds at its four sites; stays open at a fifth {#b2}

- bsd-pass `#one-pass` and `#confirm` (4.1.2), ch-bsd `:140`/`:355` (3.1.2, template and
  installed) and ORCHESTRATION `#task` item 4 now carry L559.
- **Not held:** `src/refmatrix/templates/commands/ch-implement.md:52` (installed
  `.claude/commands/ch-implement.md:53`) still says ch-bsd "runs at a release and at a plan's
  completion, **never per feature**". It is shipped, and it contradicts the shared-code feature
  pass.
- This is the same defect as B2, the same ruling left out of a text that states it. Pass 1 missed
  this site: its grep covered the skill and agent files, not `templates/commands/`. So it is not
  re-rated, and the row stays open until that line is fixed.
- The fix is one line in the template and the installed copy: ch-implement's version bump and
  VERSIONS row, no L-row id.
- Incomplete but not false, and worth fixing in the same edit:
  - `commands/ch-review.md:38`: "at a release or a plan's completion (not here)".
  - `CLAUDE.md:258`: "release and plan-completion passes".

### 0931-r1-B3 holds: close `fixed d19f0623` (the cells) + `fa8d1db0` (the check) {#b3}

- `releases.md` `#queue-releases`:
  - 0.93.0 moved to finished-work.
  - The 0.93.1 row's state is a link to POP row 6.
  - The lead paragraph states the major/minor rule with 0.93.1 as minor (L559).
- `release-row-shipped` fires on a planted shipped row and passes master.
- Its reach is what pass 1 proposed: a row left for a tagged version. Stale state in an
  untagged row waits for 35.3's views, as the row says.

### S1 holds: close {#s1-confirm}

The docstring and the comment (`daemon.py:7467-7475`, `:7540-7542`) now name both writer
branches and bug-633. bug-633's symptom names both branches (`:6105`, `:6126`).

### My own miss in pass 1 {#pass1-miss}

At `933bfa91`, `tests/test_hooks.py::test_packaged_templates_hold_no_project_specifics` failed
on the "(L559)" ids in bsd-pass 4.1.0 and ch-bsd. That is bug-650, found by green-0931's verify
run. Pass 1's HEAD run named only `test_hooks.py::test_template_versions` from that file, so it
could not see it. This pass ran `test_hooks.py` whole. {#pass1-miss-body}

## The merges since 933bfa91, first pass {#first-pass}

### SKETCHY {#sketchy}

**S1. The plan-24 move left three test docstrings on a path that no longer exists.**

- **What:** `556b1667` moved plan-24 and its ten task specs to `workflow/finished/plans/`. Three
  test docstrings still cite `workflow/plans/plan-24-mod-transport-tasks/...`:
  - `tests/test_hub_http.py:5`
  - `tests/test_store_identity.py:5`
  - `tests/test_verb_host_http.py:6`
- **Precedent:** every other finished plan's references in `tests/` and `src/` point into
  `workflow/finished/plans/`. Plan-24 is the only one with stale ones.
- **Consequence:** a stale path in the text a reader uses to find a test's spec (`#docs`).
- **Fix:** before the cut, the three lines name `workflow/finished/plans/`.
- **Recorded mechanism:** NO.

{#s1}

### Already on record, not re-rated {#on-record}

- **chg-limits (`469d8ae1`):** it grew the brief `#checklist` to 2,108 B. That is bug-646, the
  PATTERN's third sighting, now fixed. The near-limit notice was checked:
  - `near_at` gives 80%, one short below 5, never at 1.
  - Notice rows are excluded from `tally` and `stopped_state`.
  - The notice rides only on a context or empty outcome, and the units' cap is reduced by its
    bytes.
  - A notice over the cap is said and stays armed.
  - `test_agent_limits.py` passes.
- **chg-nightly (`7a378697`):**
  - `lane-mini.sh`'s two knobs default to the old behaviour (slots `1 2`, `.venv-lane`) and
    refuse a bad value.
  - The nightly's never-silent paths write an `.md` and exit 3.
  - `test_test_lanes.py` passes.
  - Its first run (started 12:33, `workflow/review-output/nightly/`) had not finished when this
    was written, so its outcome is not judged.
- **The ruling and doc commits (L560-L567, plan 36's draft, the plan-24 move):**
  - L563 and L564 make the remaining "one-page summary" texts (brief item 4, self-audit,
    ORCHESTRATION:88) defaults, not contradictions.
  - Plan 36 describes future work.
  - Nothing else misdescribes shipped code.
  - A1 names plan-24's completion as `7689e6ac`; the commit is `556b1667`.

{#on-record-body}

### Seen, not rated {#seen}

`.claude/checks/units-compile.md:56` says a refusal "stops" the commit. In this repo
`commit_msg` is off (window 1, ADR-0007 `:243-247`), so the commit is made and the PostToolUse
runner reports it ("commit ... is made: fix it and amend"). That matches the check family's
wording and the ADR.

## fix-642 as a pull-in, rated separately {#pull-in}

**No finding in its code.** Branch `c7658488` (code `21cf7649`). What I checked:

- `with_skills` renders the fallback from the same list as the `skills:` line.
- In the trial merge, every installed agent's fallback equals its `skills:` line (12 of 12), and
  every named `.claude/skills/<n>/SKILL.md` exists.
- The new refusal can reach only packaged cores (`init_agents.packaged_md("agents")`), and all
  12 carry the marker.
- `strip_generated` strips the fallback region, so `--check` classes a re-rendered copy
  `current` and an old copy `stale`.
- Its own guards' plants fired (summary `#self-audit`).

**Conditions for the pull-in:**

1. **It must be merged with master first.** A trial merge into `fa8d1db0` conflicts in
   `src/refmatrix/templates/agents/ch-bsd.md` (version 3.1.2 against 3.2.0),
   `.claude/agents/ch-bsd.md` and `src/refmatrix/templates/VERSIONS.json`.
   - fix-642's ch-bsd 3.2.0 row (`bc8e039e...`) hashes a text without master's 3.1.2 change
     (bug-650's L-row removal).
   - The merged text is master's 3.1.2 text plus the marker, at 3.2.0, and needs a new row from
     `scripts/template-versions.py --append`. My trial got `cd79f252...`.
   - With that resolution, the units compile and the four test files pass (395 passed).
   - The merge should be fix-642's builder's, rerunning its tests at the merge sha.
2. **Until 0.93.1 deploys,** the deployed 0.93.0 `rmx install-hooks --check` in the dev tree
   will class the 12 re-rendered agents as local edits. 0.93.0's `strip_generated` does not
   know the preload markers. That drift is expected, and the deploy's forced fleet hook step
   replaces it.
3. **Already open:** bug-647 (an uncomposed project gets no fallback).

{#pull-in-body}

## Carried over {#carried-over}

Close with evidence:

- 0931-r1-B1: `fixed d19f0623` + `fa8d1db0`
- 0931-r1-B3: `fixed d19f0623` + `fa8d1db0`
- 0931-CF1: `fixed fa8d1db0`

Stays open: 0931-r1-B2. Its next step is ch-implement `:52`/`:53` ([[#b2]]).

For release step 2:

- 0930-CF1 is deferred to 0.94.0 by L525.
- 0902-r1-B1 still has an L-row only for 0.90.2 (L406), so 0.93.1 needs one.
- i1g-early-B1 and G1 concern unmerged I1.g.

The other open rows are untouched by this range. {#carried-body}

## For the lead to persist {#for-the-lead-to-persist}

- **OPEN.md:**
  - Move 0931-r1-B1, 0931-r1-B3 and 0931-CF1 to CLOSED.md with the shas above, outcome
    `upheld`.
  - 0931-r1-B2's owner cell becomes: "the lead: ch-implement.md:52 (template) and :53
    (installed), version bump and VERSIONS row; bsd-0931 pass 2".
- **Bug rows:** no new row for [[#s1]], since it is fixed before the cut. If it is not, add one
  (family docs-process, Prior `none` / n/a / novel).

{#persist-body}

## Verdict {#verdict}

- **0.93.1 without fix-642:** NO-GO until ch-implement's line (B2) and the three docstring
  paths ([[#s1]]) are fixed, then GO. 0 new BULLSHIT, 1 SKETCHY.
- **With fix-642:** the same, once fix-642 is merged with master as [[#pull-in]] says, and its
  four test files pass at that sha.

{#verdict-body}
