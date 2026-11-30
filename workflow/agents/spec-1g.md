---
gmd: "0.1"
id: agent-brief-spec-1g
title: "Brief: spec-1g (ch-architect, Fable), the one-page spec for POP row 1g: a commit check that fails a change to a spec test's assertion without a ruling id"
tags: [agent-brief, spec, plan-32, checks, red-green, l377]
metadata:
  node_type: brief
  created: 2026-11-30
---

# spec-1g: a spec's tests are GREEN's to pass, not to change {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[bsd-pattern-test-rewritten-to-pass]]
rel: depends-on -> [[task-I1.e-first-checks]]

You are spec-1g, ch-architect on Fable. Write the one-page task spec for POP row 1g. The user,
2026-11-30 (L377): "the red tests should be part of the spec"; approval covers spec and tests
together; GREEN may not change a spec test without a ruling, "and a commit check enforces it".
The class it closes is [[bsd-pattern-test-rewritten-to-pass]] (3 sightings, the latest 267-B2:
26.3 AC-5's assertions rewritten to pass 26.7's code). {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-spec-1g`, branch `spec-1g-spec-tests-held`, base master
  `e3d61c73`. Docs only: the new spec file, and `task-I1.e-first-checks.md` only if a cross-link
  must change. No `src/`, no tests, no lane slot.
- Commit on your branch; the lead reads, merges and approves. Return your report as text; do not
  write a report file.

{#where-body}

## Read first {#read}

- `workflow/bullshit/2026-11-30-PATTERN-test-rewritten-to-pass.md` (shape, sightings, class fix).
- `workflow/bullshit/2026-11-30-0735-bsd-267-257fe8f6.md` `#b2` and `#confirm-b2` (the latest
  sighting, and why the needle was removed by the lead's decision).
- `workflow/ledgers/rulings.md` rows L165 (specs one page), L369, L370 (one owner per code area),
  L376, L377, L378, L379, L380, L382.
- `src/refmatrix/checks.py` whole (935 lines): the builtin commit checks (`builtin_seen_failing`,
  `builtin_never_red`, `builtin_registry_row`), `hook_context`, `load_checks`, `run_checks`,
  the `BUILTINS` table. 1g is a new builtin beside them.
- `workflow/plans/plan-32-tasks/task-I1.e-first-checks.md` (how a builtin check is specced, its
  fixtures, its must-fail cases) and `tests/test_instruction_checks.py` (the fixture shape).
- `workflow/templates/task-spec.md`; `CLAUDE.md` `#test-discipline`; `workflow/ORCHESTRATION.md`
  `#task-one-path`.
- `workflow/bug_registry.md`: rows for bug-410, bug-412, bug-418 (the in-flight changes to
  `builtin_seen_failing` on `fix-handoff-check`; your check must not collide with them).

{#read-body}

## What the spec must settle {#build}

1. **Which tests are a spec's.** How the check knows a test belongs to a spec: the spec names
   its RED tests (node ids or a file + function list in a fixed section), or the RED commit's
   sha, or both. Pick one, say why, and say what an older spec without the section gets.
2. **What a change to an assertion is.** Decide by AST, not by text: an `assert` changed or
   removed, a `pytest.raises` / expected value changed, the test deleted or renamed, an `xfail`
   or `skip` added, a parametrize case dropped. List what is NOT a change (a comment, a
   reformat, a helper rename with the same assertions) and give each its fixture.
3. **What allows it.** A ruling id (an `L` row that exists in `workflow/ledgers/rulings.md`)
   named in the commit message, or the spec amended in the same commit. Say which, and how the
   check reads each.
4. **Where it runs.** The commit event(s) through `checks.py` (commit, merge), the message it
   prints (it names the test, the spec, and the two ways to allow it), and the ask or deny it
   becomes under the I1.c window rules.
5. **The RED tests**, listed by name and failing reason, for a separate `ch-test-engineer` to
   write at spec time (L377, L379): through the entry point (the commit check as installed),
   each with a planted must-fail case; the GREEN agent is a separate `ch-implementer`.
6. **Owner and order.** `checks.py` is in flight on `fix-handoff-check` (bug-418); name that
   builder's area (L370) and say 1g's GREEN starts after `fix-handoff-check` merges.
7. **Lean** (L165): one page of prose plus tables. Requirements numbered, each with an
   acceptance line and a mutation where code is involved.

Write it to `workflow/plans/plan-32-tasks/task-1g-spec-tests-held.md` with GMD frontmatter
(`gmd: "0.1"`, unique `id`, `title`, `tags`, `metadata.status: drafting`), an anchor on every
heading, and `rel:` edges for every citation. Lint it with `python3 tools/gmd/lint.py <path>`
(zero errors; cross-doc `dangling-doc` warnings from single-file scope are expected) and run
`./scripts/lint-gmd.sh` in your clone before the commit.

{#build-body}

## Hard rules {#rules}

- Read-only against every live store. Look things up with
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs only) or the
  read-only refmatrix MCP tools. No `rmx sync`, `ingest`, `memory add`, `daemon …`, `hub …`.
- No filesystem search from `/`; scope every search to the clone.
- You run no tests.

{#rules-body}

## Orient first {#orient}

`rmx_memory_recall` on "test rewritten to pass" and "spec test assertion ruling"; a context
lookup on `builtin_seen_failing`, `run_checks` and `hook_context`; a bug-registry search for
the family `docs-process` and the words "rewritten", "re-pointed", "assertion". Name what you
found in the report.

{#orient-body}

## Time box {#time}

60 minutes. Report when done or when blocked: branch head, the spec path, the decisions you
made for items 1-4 with one line each, any question for the user (the lead allocates its Q id),
and what you found while orienting.

{#time-body}

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~12:20 PST by the lead as `spec-1g` (ch-architect, `model: fable`, effort
`high`), agent id `aspec-1g-e830182327647bc5`. The dispatch prompt points at this file and
repeats the rulings L377, L379, L370, L382, L165.

{#dispatch-body}

## Amendments {#amendments}

None yet.

{#amendments-body}
