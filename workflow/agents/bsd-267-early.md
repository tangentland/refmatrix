---
gmd: "0.1"
id: agent-brief-bsd-267-early
title: "Brief: bsd-267-early, the early ch-bsd look at task 26.7's spec and test-first commits before the build (L369), task scope only"
tags: [agent-brief, ch-bsd, plan-26, memory-index, early-look]
metadata:
  node_type: brief
  created: 2026-11-30
---

# bsd-267-early: look before the build {#root}

rel: depends-on -> [[agent-brief-build-267]]

The user ruled L369 (Q128): a critical-path task gets an early ch-bsd look at its spec and its
test-first commit before the change, **scoped to the task only**. Its findings become acceptance
criteria for the builder. 26.7 is on the critical path: the index write is a memory path
(save-state, the bridge, SessionStart reads `MEMORY.md`). build-267 stopped after its test-first
commits `dc034482` and `023338de` and its RED measurement `82fb6fd8` (no `src/` change) and waits
for your ACs. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsd-267-early`, branch `bsd-267-early` at `82fb6fd8` (lane
  group B). This is a read-only review: commit nothing but probe scripts, and only here. The base
  of the test commits is `87cd6504` (master; it holds fix-0900's merge `fbc1ad46`).
- In flight elsewhere, not yours: 29.5 moves `cli.py` into `cli/` (so 26.7's `rmx memory index` command and its flags wait; at the test-first commit only
  `--check-reach` had a strict xfail, see B5); bug-417 (fix-0900, `fix-guard-set`) replaces
  the verify set's nine-guard list with a marker.

{#where-body}

## What to look at {#scope}

- **The spec:** `workflow/plans/plan-26-memory-organisation-tasks/task-26.7-memory-index-by-subject.md`
  (whole), and the task it builds, `task-19.3-subject-tiered-index`. ADR 0007 `#memory-index`.
  The ruling: L372 in `workflow/ledgers/rulings.md` (the superseded no-line rule first, then the
  tiered fold, feedback last; the `supersedes` edges from `supersede.py`'s mapping, bug-325).
- **The tests:** `git diff 87cd6504..82fb6fd8`; the E lines in the clone's
  `workflow/review-output/b267-red2.log` (local rmxtest4, `023338de`: 25 failed, 50 passed,
  1 xfailed); the RED measurement `workflow/measurements/task-26.7-red-live-copy-2026-11-30.md`.
- **The questions:** Does each test fail for the reason it names? Four E lines name an API that
  does not exist yet (`check_reach`, `named_ids`, the `root=` keyword, the score snapshot): is
  each a real behaviour test once the API exists, or a test of a name? Can each pass only through
  the entry point users run (`save-state`'s `_ss_update_index`, the daemon op, the module entry
  `python -m refmatrix.memory_index` until 29.5)? Does any AC leave a gap a build could pass
  without the behaviour (a guard that cannot fail, a patched value, a fixture standing in for the
  producer, a real-dir test that is not a copy)? Three guards' must-fail cases can only be planted
  mutants at build (AC-5's clock half, AC-7's partial-sidecar reader, the one-write allowance):
  say what each mutant must be.
- **Rule on the builder's API contracts** (in `#report`): accept each, or name the AC that
  replaces it.
- **Weigh Q-1** (in `#report`), the live dir has no `.memory-layout`, so the spec's AC-D limits
  the bound to marked dirs: what does each option leave unbounded or break (save-state's type-folder
  writes, the 26.1 guards, the fleet's indexes)? The user decides it (Q145); your finding informs it.
- **Check against:** the project's instructions (CLAUDE.md `#test-discipline`, the
  `#no-silent-failures` memory-path rule), `workflow/bullshit/IMPRESSIONS.md` and the PATTERN
  files in `workflow/bullshit/` (hint-route-not-followed, handoff-without-sibling-ac), and the
  registry's recurring rows in this area (bug-045 and bug-398, `recurring`: feedback never folds).
  There is no builder summary yet (the test-first stop); the step-3 report in `#report` stands in.
- **Task scope only** (L369): no range review, no carried-over OPEN rows, no other task's code.

{#scope-body}

## build-267's step-3 report (contracts and Q-1) {#report}

API the tests fix:
- `memory_index_graph` daemon op → `{subjects[{slug, label, scope, stale, members}], no_line{id:
  "superseded by X" | "encoded as U"}, inbound[], type_counts{}, scores{}}`.
- `.memory_scores.json` records that graph plus `t_snap` and tiers; `render()` and `check()` read it.
- `write(graph=, allow_shrink=, lock_timeout=)`, with `.memory_index.lock`.
- `check_reach(memdir, root=)` → `.ok`, `.missing`, `.exempt`, `.checked`.
- `named_ids(memdir, lines)`.
- `_ss_update_index(..., root=)`.
- Subject line: `- **<label>** (<n> memories): <hooks> — rmx memory recall --subject <slug> --k <n>`.
- Type fold line: `- <n> <type> memories folded — rmx memory list --type <type> --limit <count>`.

RED measurement (read-only copies): 455 memories, 108 feedback; HEAD renders the copy at 22,846
chars, feedback 16,107 of it; the live file is 25,309 chars (predates fix-0900); 28 superseded
files, 7 still with a line; 0 encoded-as edges; 57 live subjects, 30 stale.

Q-1: the live dir has no `.memory-layout`; AC-D and ADR 0007 limit the 19.3 render (and with it
the no-line rule and the feedback fold) to marked dirs, so 26.7 as specced leaves the live
`MEMORY.md` unbounded until 26.8 places the marker (after 26.5). (a) build to spec; the lead
places the marker on the live dir after the deploy (26.8's marker step pulled ahead; a live
write, backed up; first checked on a copy that a flat dir with the marker renders cleanly and the
26.1 guards do not refuse it). (b) the no-line rule and the fold apply to unmarked dirs too
(contradicts AC-D and the ADR; re-renders every fleet index before plan-27's backups). (c) only
the no-line drop goes unmarked (about 1 KB, no bound). {#report-body}

## Rules and report {#rules}

- Rate under the clone's `.claude/skills/bsd-pass/SKILL.md` and `.claude/agents/ch-bsd.md`.
- **Orient first:** a memory recall on the memory index, fold, supersede and the layout marker;
  context lookups on `memory_index.py`, `supersede.py`, `handoff.py::_ss_update_index`; a
  bug-registry search by mechanism (`memory-session` family; bug-042, bug-045, bug-050, bug-193,
  bug-325, bug-398, bug-404). Name what you found.
- Read-only against every live store. Do lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools. Never export `REFMATRIX_ROOT`. Never run `rmx sync/ingest/memory add|forget|organise|
  compile --apply/daemon/hub`. Never search the filesystem from `/`. **Never run dev code with
  the dev tree as cwd or argument** (the `dev-rmx-live-store` ask stalls a background agent until
  the user answers). Avoid `cd "$VAR"`. A probe on the real memory dir uses a **copy** under a
  short `mkdtemp()` root, with a throwaway HOME / `RMX_HOME`.
- Run tests only through `scripts/lane-mini.sh` (group B), on a committed sha, at most 2 runs,
  never slot 7. Watch your own logs.
- Your final message is your report, as text; also send it to the lead with SendMessage
  (to: "main"), because final messages have not been reaching the lead. Each finding carries:
  its level; its evidence; **the acceptance criterion it becomes** (one line, ready for the
  builder). Then rule on each contract, weigh Q-1, and give a verdict: the build starts as
  specced, or after the listed ACs are added. Do not write the report file; the lead persists it.
  Box: 75 minutes. Report when done or blocked.

{#rules-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T05:08 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `absd-267-early-70d9d72a85694d64` | ch-bsd (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-absd-267-early-70d9d72a85694d64.jsonl` |

{#dispatch-body}
