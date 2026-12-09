---
name: ch-implement
description: Execute the feature's tasks.md in dependency order, then trigger post-implementation review
argument-hint: [optional task subset]
allowed-tools: [Task, Read, Write, Edit, Grep, Glob, Bash]
model: inherit
enabled: true
metadata:
  version: 2.1.0
  installed_from: "0.93.2+c20f46479a91"
---

# /ch-implement — Execute the plan {#root}

Runs the tasks to working code. Last in the SDD chain; hands off to the review gates.

## Steps {#steps}

1. Run `scripts/sdd/check-prerequisites.sh --json --require-tasks --include-tasks`. Parse paths.
2. Load `tasks.md`, `plan.md`, `data-model.md`, `contracts/`, and `workflow/CONSTITUTION.md`.
3. Execute tasks in order, honoring dependencies and phase boundaries:
   - Complete **Setup** then **Foundational** before any user story.
   - Run `[P]`-marked tasks in the same phase concurrently only when they touch disjoint files.
   - Stop at each user-story **checkpoint** and verify that story is independently testable before
     moving on.
   - Mark each task done in `tasks.md` as it lands.

   Dispatch each task to `ch-builder` by its kind (process v2; the `dispatch-red-green` skill
   has the line, the lead's brief names the kind):
   - **Initial development** (a feature's first build) and a **pattern's class fix**: RED and
     GREEN in separate hands. RED writes the spec's tests and sees each fail at a commit without
     the fix (its E line): for a spec of about 8 RED rows or fewer its architect, in the spec's
     run; otherwise a RED `ch-builder`. GREEN, always its own `ch-builder`, starts from RED's
     committed tests, makes them pass, never modifies them, and runs RED's tests and its own at
     its committed sha before it reports. The lead writes no tests.
   - **A major `ch-bsd` finding**: one `ch-builder`, the area's owner: the test from ch-bsd's
     probe, seen failing at a commit without the fix, then the fix, run once.
   - **Every later bug fix and small change**: one `ch-builder`, no red run. The lead's brief
     names any test; the agent fixes, runs it once at its committed sha and declares
     `kind: bug fix` or `kind: change` in its summary; the lead reviews the diff and the test
     output before the merge.
4. Honor the constitution: concrete `src/` only (no stubs/mocks/workarounds), mocks confined to
   tests per `workflow/test_mock_registry.md`, real-auth tests for new protected endpoints,
   contract tests for new UI-facing shapes. Tests run in the project's canonical env — all of them: a task runs its own tests, and the
   full suite runs once, at the release.
5. Keep artifacts current: update `docs/architecture/ARCHITECTURE_INDEX.md`,
   write an implementation summary to
   `workflow/implementation_summaries/<feature>.md`.
6. Report tasks completed vs remaining, tests run, and any deviations from the plan.

## Next {#next}

Post-implementation gates (see `CLAUDE.md` Quality Gates):
- `/ch-review` — optional multi-agent review (code, architecture, tests, gaps/docs).
- `@ch-bsd` — runtime-integration audit: prove the code executes in production paths. It runs
  at a release, at a plan's completion, and over a feature's own commits when it changes shared
  code (the daemon, the store, hooks, the mod) and merges.
Resolve Critical/High before commit.
