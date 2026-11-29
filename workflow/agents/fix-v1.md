---
gmd: "0.1"
id: agent-brief-fix-v1
title: "Brief: fix-v1, POP row V1 (velocity tooling, L337), small path"
tags: [agent-brief, velocity, tooling, l337]
metadata:
  node_type: brief
  created: 2026-11-29
---

# fix-v1: POP row V1 {#root}

rel: implements -> [[velocity-2026-11-29#changes]]

You are on the small path (ORCHESTRATION `#task-small`): you write the test and the fix, the test
is seen failing first, and the lead reads the diff. There are no mutations and no ch-bsd pass,
because none of this is `src/` logic. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-fix-v1`, branch `task-V1-velocity-tooling`, base `002768f9`.
- Lanes: `scripts/lane-mini.sh` first, then `scripts/lane-local.sh`. The clone takes group B from
  its name (L337); it needs no registration.

{#where-body}

## What {#what}

Read POP row V1 and ruling L337 (`workflow/ledgers/rulings.md`), then build two things:
- **(a) `scripts/merge-master.sh <clone>`.**
  - It runs `git merge master` in a task clone.
  - When the only conflicts are in `.claude/rmx-instructions.json` and
    `.claude/rmx-instructions.prefilter`, it regenerates both from the merged layers with the
    clone's own dev code (`PYTHONPATH=<clone>/src`, a throwaway HOME, never the live store), adds
    them and concludes the merge.
  - Any other conflict stops the script, names the files and leaves the merge for the agent.
  - It then proves the result: the compiled file must equal a fresh compile (the
    `install-hooks --check` artifact leg).
  - How green-i1e did this by hand is in the message of `e8e50569` in
    `/Volumes/littlebig/refmatrix-green-i1e`. Find the compile entry point with
    `rmx-master context` on `compile` / `_install_artifacts`.
  - The test builds a real repo with two branches that both change a local unit, so the
    generated files conflict. It shows the script resolves that, and that it refuses a real
    source conflict.
- **(b) The `bsd-pass` skill's action column** in both copies, which must stay byte-identical:
  `src/refmatrix/templates/skills/bsd-pass/SKILL.md` and `.claude/skills/bsd-pass/SKILL.md`.
  - SKETCHY becomes a bug row with an owner, folded only when it is a one-line fix in the same
    commit, and it never holds the merge.
  - MEH works the same way.
  - Rule 3's text: no confirm pass after a fold unless the pass had a BULLSHIT.
  - BULLSHIT and GATE are unchanged.
  - Keep the skill under its size limit. The skill test (`tests/test_instruction_units.py`) must
    stay green.

{#what-body}

## Hard rules {#hard-rules}

- Read-only against every live refmatrix store. No `rmx sync`, `ingest`, `memory add`, `daemon`
  or `hub` from any shell.
- Lookups go through `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <read verb>`.
- Never export `REFMATRIX_ROOT`. Never search from `/`.
- Tests run on a committed sha through a lane, at most 2 runs at a time, on AC power.
- The verify set is your test file, `tests/test_instruction_units.py`, `tests/test_hooks.py` and
  the nine repo guards (the `lane-verify` skill lists them).
- Bug rows: you may log a flake or an incidental defect as bug-358 or bug-359 (L337 (6)).

{#hard-rules-body}

## Orient, report, box {#report}

- **Orient first.** Run a memory recall on "merge conflict generated artifact rmx-instructions",
  and a bug-registry search on `generated-config`. Name what you found.
- **Report.** Return the report as text: the final head sha, the test seen failing (its E line),
  the verify tally and the self-audit answers. Do not merge to master.
- **Box.** 90 minutes. Message the lead as soon as you are blocked.

{#report-body}
