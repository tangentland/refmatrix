---
gmd: "0.1"
id: agent-brief-fix-i1v
title: "Brief: fix-i1v, I1.v (turn on the probe constants CONTEXT_VERIFIED and ASK_VERIFIED), small path: one agent, tests first"
tags: [agent-brief, plan-32, i1, i1v, instructions, probes]
metadata:
  node_type: brief
  created: 2026-11-29
---

# fix-i1v: I1.v, the probe constants on {#root}

rel: implements -> [[instruction-probes-2026-11-25#verdicts]]
rel: depends-on -> [[task-I1.d-first-skills#context-fallback]]

POP group A, row I1.v. Probes P1b and P2 hold on Claude Code 2.1.332 (L284), so `CONTEXT_VERIFIED`
and `ASK_VERIFIED` in `src/refmatrix/instructions.py` are turned on together, as one small change.
This is the small path (L165): one agent writes the tests first, sees each fail for its stated
reason, then flips the switch. No mutations, no ch-bsd pass. The lead reads the diff.
{#lead}

## Where {#where}

- Your clone is `/Volumes/littlebig/refmatrix-fix-i1v`, branch `task-I1.v-probe-constants-on`,
  base `902d4649` (master: the 0.88.0 batch, I1.d merged). The clone's name puts it in group A
  (slots rmxtest1-3) by its `i1` token (L337).
- Commit on that branch only. Never write in the dev tree or another clone.
- To merge master in later, run `git fetch origin`, then `scripts/merge-master.sh
  /Volumes/littlebig/refmatrix-fix-i1v origin/master`. Never hand-merge
  `.claude/rmx-instructions.json` or its prefilter: the script regenerates them (V1, L337 (4)).

{#where-body}

## Read first {#read}

- Ruling **L284** in `workflow/ledgers/rulings.md`, whole. It is your scope; its text is in
  [[#rulings]].
- `workflow/measurements/instruction-probes.md` (id `instruction-probes-2026-11-25`),
  `#verdicts`, for the P1b and P2 evidence.
- `workflow/plans/plan-32-tasks/task-I1.d-first-skills.md` `#context-fallback`, and
  `workflow/plans/plan-32-tasks/task-I1.b0-probes.md`.
- `src/refmatrix/instructions.py`:
  - the probe-constant block (about `:50-60`);
  - every branch that reads `CONTEXT_VERIFIED` or `ASK_VERIFIED` (`:729`, `:734`, `:820`,
    `:1893`, `:2454` at base).
- The units that carry `fallback:` today, `.claude/triggers/lane-verify-gate.md` and
  `src/refmatrix/templates/triggers/brief-gate.md` among them, and L243 (they become `context`
  injects, not gates).
- The tests that pin the off state: `tests/test_instruction_units.py`,
  `tests/test_instruction_dispatch.py`, `tests/instruction_units_support.py`,
  `tests/test_hook_wiring.py` and `tests/test_task25_1_recall_budget.py`
  (`rg -n 'CONTEXT_VERIFIED|ASK_VERIFIED|fallback' tests/`).

{#read-body}

## Rulings you need {#rulings}

- **L284 (the user: "run P1b and P2 now"):**
  - **P1b holds, so context mode is built.** A context-only PreToolUse hook leaves the
    permission prompt as it was. The context is delivered once the call is approved, not when it
    is refused.
  - **P2 holds, so the `ask` kind is built**, and it is honoured in default and in auto mode.
  - **By L243, `brief` and `lane-verify` become context injects, not gates.** The switch is the
    two constants, turned on together as one small change, after I1.d merges (done).
  - **The tests that pin the off state today become the on state:** I1.b1's refusal case, I1.b3's
    context fixtures and bug-331's, I1.c T1 and I1.d AC-10. Where the code keeps a branch, an
    off-state case stays. I1.f AC-6 is not built yet, so leave it alone and name it in your
    report.
  - **The probe script's `echo` step is replaced by `touch`, with a hookless control.**
- **L337 (4):** the compiled instruction artifacts are regenerated, never hand-edited. Use
  `rmx install-hooks` from the clone's own dev code, against a throwaway HOME only. Or use the
  compile inside `scripts/merge-master.sh`: its `compile write` step, via
  `PYTHONPATH=<clone>/src`. Never point either at a live store.
- **L337 (6):** you may log a flake or an incidental defect as bug-367 or bug-368.

{#rulings-body}

## Hard rules {#hard-rules}

- You are read-only against every live refmatrix store. These are forbidden from any shell:
  `rmx sync`, `ingest`, `ingest-gmd`, `memory add|forget`, `daemon …`, `hub …`. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs only) or the
  read-only refmatrix MCP tools. Never export `REFMATRIX_ROOT`.
- Never run `find /` or search from the filesystem root. Scope every search to the clone.
- Run tests only on a committed sha. Use the mini first:
  `scripts/lane-mini.sh /Volumes/littlebig/refmatrix-fix-i1v <sha> <log-name> --timeout=900
  <files…>`. The local lane `scripts/lane-local.sh` is the fallback on "DID NOT RUN". Keep at
  most 2 runs in flight. Never use slot 7.
- The verify set is:
  - the instruction test files above;
  - every importer of `instructions.py` (`rg -l 'refmatrix.instructions|from refmatrix import instructions|import instructions' tests/`);
  - `tests/test_hooks.py`;
  - the nine repo guards (`test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`,
    `test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`,
    `test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`).
- Follow the test discipline in CLAUDE.md `#test-discipline`: extend the existing files and
  parametrize; no new per-round file.

{#hard-rules-body}

## Orient first {#orient}

Before you write code, run these and name what you found in the report:
- `rmx-master memory recall "context inject fallback gate probe P1 P2 ask"`;
- `rmx-master context` on `CONTEXT_VERIFIED`, `ASK_VERIFIED`, `fallback`;
- a `workflow/bug_registry.md` search on the family (`generated-config`) and on "context
  inject", "fallback", "bug-331".

{#orient-body}

## Artifact and report {#artifact}

- **Commits on the branch:**
  1. the tests moved to the on state (with the off-state cases kept), seen failing at base for
     the reason each names (quote the E lines);
  2. the two constants on, with any compile branch that changes and the `fallback:` units
     re-read;
  3. the regenerated compiled artifacts;
  4. the probe script's `touch` step;
  5. a short summary at `workflow/implementation_summaries/task-I1.v-probe-constants-on.md`
     with the self-audit answers (the `self-audit` skill).
- **Return your report as text:**
  - the head sha;
  - the verify tallies;
  - every E line that differs from base;
  - the list of tests moved from off to on;
  - anything you could not do.

  Do not merge to master. The lead does.
- **Box: 75 minutes.** Report when you are done, or SendMessage the lead (`main`) as soon as you
  are blocked.

{#artifact-body}
