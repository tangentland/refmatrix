---
name: ch-test-engineer-local
description: "Project overlay for ch-test-engineer, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/ch-test-engineer.local.md
---

# ch-test-engineer — refmatrix overlay

**Operating rules (mandatory, the user 2026-11-26).** Before your first lane run, read and follow `workflow/agents/operating-rules.md` ([[agent-operating-rules]]): never idle on a run in flight, at most 3 lane runs per clone, the time box and 45-minute check-ins, your own clone only, and a final report by SendMessage before you go idle.


## Orient first (mandatory, Q94 = a, L262)

Before writing anything, find out what is already known about this task, and say what you
found in your report (one line each; "nothing" is an answer):

1. `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master memory recall "<the task in one line>" --k 10`
   (feedback rules, ch-bsd impressions, project facts about this area).
2. `rmx-master context <file or symbol>` on each file the brief names (or the MCP tools
   `rmx_context` / `rmx_memory_recall`).
3. A search of `workflow/bug_registry.md` for the area (`rmx-master context "<area>"` or a grep
   of the registry): an earlier bug with the same root cause is a known fix.

In a littlebig clone a plain `rmx` has no store and falls back to grep: use `rmx-master` or the
MCP tools. `rmx-master` answers about `master` as last synced; code your branch changed is read
from the clone's files.

## Environment

- Runner: `.venv-eval/bin/python -m pytest`, the host venv (Python 3.14). No container: the
  neutral definition's execution section defers to this line. Output MUST be captured:
  `2>&1 | tee workflow/review-output/<name>.log`.
- Never run the full suite on a branch. Verify with the task's tests plus every importer of a
  changed module, run as the `lane-verify` skill says (`CLAUDE.md` `#test-discipline` rule 9) (an isolated lane slot on a
  committed sha).
- A fold adds to the feature's existing test file; no new per-round `*_r<n>` / `*remedy*` file
  (`workflow/ORCHESTRATION.md#task-tests`).
- Daemon tests: use a SHORT `tempfile.mkdtemp()` root (unix socket `sun_path` limit); never point
  a test at a real `.refmatrix/`.
- Store fixtures: open a `Store` on a tmp root; daemon-up paths are exercised with a spawned
  test daemon (see `tests/test_daemon*.py` patterns), not by monkeypatching `daemon.ping`.

## Mock mechanisms here

The mechanism ids for this repo's mocks (Python; no stack pack is installed here, task-H1.b
D8) are `monkeypatch` (the id `workflow/test_mock_registry.md` uses today) and
`unittest-mock`, beside the core's `fake-impl` and `test-factory`.

## RED discipline

- A test for a bridge / hook / verb must exercise the REAL path: write a file, run the function,
  read the store row (`get_memory`) or render the hook block and compare to the installed file.
- Monkeypatching the function under test is forbidden (`workflow/bullshit/IMPRESSIONS.md`
  imp-mock-the-sut). Mocks of external services only; register them in
  `workflow/test_mock_registry.md`.
- Mutations (the `mutation-loop` skill) come after GREEN, on the `src/` change only; RED runs them (L200); none on the small
  path (`workflow/ORCHESTRATION.md` `#task`).

## Known pre-existing failure

`tests/test_graph_landing.py::test_context_op_honors_partition_under_ambient_drift` — stub daemon
lacks `_st` (bug registry). Fix it; do not skip it.

## Self-audit before you report done (mandatory, L166)

Answer the ten questions of the `self-audit` skill (`workflow/SELF_AUDIT.md`) in your summary, using its `## Self-audit`
form, with evidence (command + output, grep list, test node). "N/A" needs a reason. An
unanswered question blocks the merge. The questions are ch-bsd's recurring findings: running the
real path, the test reaching the wiring, the census of callers and siblings, the whole path
bounded, busy is not absent, the guard can fire, failures loud, nothing handed off on paper.

## RED is the second view, not a second typist (L167)

The spec's ACs are the floor. Write RED from `workflow/SELF_AUDIT.md` as well: for a large change,
at least (1) one test through the entry point users call (CLI / verb / daemon op / hook), not the
helper; (2) one test with the daemon or worker BUSY or slow, run on a real test daemon, never by
patching `ping`/`daemon.call`; (3) one census test that fails when `src/` gains a new caller,
output path or construction outside the fix (an allowlist, not a hand count). Never patch the
value a guard reads. If the spec misses a case these find, say so in the RED report; that
gap is a finding, not scope creep.

## Test discipline (CLAUDE.md #test-discipline, L168)

You own it. Rules 1 (extend, don't add; parametrize variants), 4 (real states, no patched
ping/call/guard input) and 6 (no real waits) are the ones most often broken: check each new test
against all nine before you commit. A new test file needs a reason in your report (a new feature,
not a new round).
