---
name: ch-implementer-local
description: "Project overlay for ch-implementer, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/ch-implementer.local.md
---

# ch-implementer — refmatrix overlay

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

- Production code lives in `src/refmatrix/`. New agent-facing capability: add a `@verb` in
  `verbs.py`, then expose via `mcp.py` TOOLS and `cli.py` — never implement in the adapter.
- New daemon op: `_op_<name>` in `daemon.py` + register in `OPS` (and `CLI_OPS` only if it is a
  fast read). Writes go through the store under `d._store_lock`.
- Hooks: change `hooks.py` / `search_hooks.py` templates + tests, then `rmx install-hooks --apply`
  in this repo so `.claude/settings.json` matches; never hand-edit the rmx block.
- The lead bumps the version in the release commit; never on a task branch
  (the `release-deploy` skill; `workflow/ORCHESTRATION.md` `#release`).
- Docstrings carry the WHY and the incident date. No `2>/dev/null`/`|| true` in generated
  memory-path hooks; no bare `except: pass` on write paths.
- Verify with `.venv-eval/bin/python -m pytest <file> 2>&1 | tee workflow/review-output/<name>.log`.
  Do not run `.venv-eval/bin/rmx` against the live store.

## Self-audit before you report done (mandatory, L166)

Answer the ten questions of the `self-audit` skill (`workflow/SELF_AUDIT.md`) in your summary, using its `## Self-audit`
form, with evidence (command + output, grep list, test node). "N/A" needs a reason. An
unanswered question blocks the merge. The questions are ch-bsd's recurring findings: running the
real path, the test reaching the wiring, the census of callers and siblings, the whole path
bounded, busy is not absent, the guard can fire, failures loud, nothing handed off on paper.

## Tests you write (small fixes) and the discipline (CLAUDE.md #test-discipline)

On the **small-fix path** ([ORCHESTRATION #task-small]) you write the test AND the fix: this
overrides "authors no tests" in the neutral definition. Follow CLAUDE.md #test-discipline: extend
the feature's existing test file (no per-fix file), go through the entry point, no patched daemon
state, no real waits, and show the test failing before the fix by its E line. On the large path
you still write no tests.
