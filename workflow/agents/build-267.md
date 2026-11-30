---
gmd: "0.1"
id: agent-brief-build-267
title: "Brief: build-267, task 26.7 (MEMORY.md grouped by subject and folded by value; the superseded no-line rule first, L372), early ch-bsd look after the test-first commit (L369)"
tags: [agent-brief, ch-builder, plan-26, memory-index, memory-path]
metadata:
  node_type: brief
  created: 2026-11-30
---

# build-267: MEMORY.md bounded {#root}

rel: implements -> [[task-26.7-memory-index-by-subject]]
rel: depends-on -> [[ledger-rulings]]

You are the `memory_index` area's builder for this release (L370): 26.7 now, and any finding
or fold in `memory_index` / the index write path while you live. One path (L355): you write
the tests and the change, each test seen failing first by its E line; the lead reads the diff.
26.7 is a critical path (L357): the index write is a memory path (`save-state`, the bridge,
SessionStart). So, under L369, the tests come first and **you stop after the test-first
commit**: the lead runs an early ch-bsd look at the spec plus those tests, scoped to this task,
and sends its findings to you as acceptance criteria. Then you build. One ch-bsd pass on the
code follows before the merge. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-267`, branch `task-26.7-memory-index`, base master
  `87cd6504` (lane group B, registered). Commit only there. When master moves:
  `git -C <clone> fetch origin`, fast-forward the clone's local `master`, then
  `scripts/merge-master.sh <clone>` (bug-402: the script does not fetch).
- **Do not edit `src/refmatrix/cli.py`**: 29.5 is moving it into the `cli/` package (its
  window, R9). Ruling for 26.7 (as H1.c3's amendment 2): build and test everything else now
  (`memory_index.py`, the daemon read op, `handoff._ss_update_index`); the
  `rmx memory index` command (`<memdir>`, `--check`, `--allow-shrink`, `--check-reach`) goes into
  `cli/memory_cmds.py` after 29.5 merges
  (fetch, merge master, add it, test it through the CLI). Until then each of those four CLI cases is
  `xfail(strict=True, reason="29.5 merge")` (AC-B5).

{#where-body}

## What to build {#build}

- The spec: [[task-26.7-memory-index-by-subject]], the whole file: `#requirements`,
  `#plan-19-delta`, `#adr-0007-delta`, `#cap`, `#acceptance`, `#files`, `#test-strategy`,
  `#ac-e`, `#q8-b`. It builds [[task-19.3-subject-tiered-index]]; read that too.
- **The order (L372):** ADR 0007 `#memory-index`'s no-line rule first (a memory with an inbound
  `supersedes` edge gets no index line; it stays on disk and in recall), then 19.3's tiered
  fold by value, feedback folded last. The `supersedes` edges come from `supersede.py`'s
  mapping (bug-325), not from a second parse.
- **Why now:** bug-398's class (0900-r1-S2, Q143): `MEMORY.md` passed Claude Code's 25 KB
  load limit three times (bug-042, bug-045, bug-398) because feedback entries never fold. The
  session-start index was cut again today (24.7 KB against a 24.4 KB limit). The acceptance
  test that matters: the real memory dir (a copy) renders under the cap with nothing lost
  from recall.
- The notes of the builders before you in this area:
  `workflow/implementation_summaries/fix-0900.md` (B3 / bug-404: bug-398's transition guard,
  the `fits-the-old-cap-only` case and its mutant `75c34431`) and bug-398's fix (`89078c41`,
  fixtures `0ab6ca31`).
- Extend the existing test files (CLAUDE.md `#test-discipline`): `tests/test_memory_index.py`,
  `tests/test_memory_index_char_budget.py`. Each guard has a planted must-fail case.

{#build-body}

## Steps {#steps}

1. Orient (below). 2. Write every AC's test, commit, run them on a lane, and record each E line
(the tests fail for the reason they name). 3. **Stop and report** the test-first sha and the E
lines; wait for the lead's message with the early look's ACs. 4. Build, test, run the verify
set. 5. Write the summary and report.

{#steps-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on the memory index, fold and supersede; context lookups
  on `memory_index.py`, `supersede.py`, `handoff.py::_ss_update_index`; a bug-registry search
  by mechanism (`memory-session` family; bug-042, bug-045, bug-325, bug-398, bug-404). Name
  what you found.
- Read-only against every live store; look things up with
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools. Never export `REFMATRIX_ROOT`. Never run `rmx sync/ingest/memory add|forget|organise|
  compile --apply/daemon/hub`. Never search the filesystem from `/`. A real-memory-dir test
  runs on a **copy** (`cp -R` of `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory`
  into a short `mkdtemp()` root), never on the live dir. **Never run dev code with the dev tree
  `/Users/tholley/claude_tools/refmatrix` as cwd or as an argument**: it hits the
  `dev-rmx-live-store` ask, which stalls a background agent until the user answers (it did,
  for 50 minutes today). Avoid `cd "$VAR"`.
- Tests run only through `scripts/lane-mini.sh` / `lane-local.sh` (group B) on committed shas,
  at most 2 in flight, on the head only, never slot 7. Verify set: the 26.7 test files, every
  importer of a module you change, the nine repo guards (bug-417 will replace the list with a
  marker: if it merges first, use the marker), and `test_template_versions`. Lane notices often
  do not reach agents: watch your own logs, with a deadline. `./scripts/lint-gmd.sh` with
  `RMX_DEV_PYTHON`: 0 errors, 0 warnings.
- Write `workflow/implementation_summaries/task-26.7-memory-index.md` (GMD), with the
  self-audit answers (`self-audit` skill). Seen-failing lines as
  `<file>::<test> E <error>`, with full node ids. Write bug rows only under ids the lead gives.
- Report as text, both at the step-3 stop and as your final message, and send it with
  SendMessage to the lead as well (final messages have not reached the lead today): head sha,
  each AC with its test and seen-failing E line, the verify tallies with log names, open items.
  Box: 60 minutes to the step-3 stop; 180 minutes for the build after it.

{#rules-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T04:52 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `abuild-267-51d0eba1cde91fd6` | ch-builder (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-abuild-267-51d0eba1cde91fd6.jsonl` |

{#dispatch-body}
