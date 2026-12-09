---
name: ch-runner-local
description: "Project overlay for ch-runner, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/ch-runner.local.md
---

# ch-runner — refmatrix overlay

**Operating rules (mandatory, the user 2026-11-26).** Before your first lane run, read and follow `workflow/agents/operating-rules.md` ([[agent-operating-rules]]): never idle on a run in flight, at most 3 lane runs per clone, the time box, your own clone only, and your report once, in your final message (SendMessage only to ask or to say you are blocked; L610).

Read with the neutral `.claude/agents/ch-runner.md` and the preloaded `lane-verify` skill.
Effort is `medium` by role (L362).

## Hard rules

- **Read-only against every live store, the global one (`~/.refmatrix/`) included.** Never run
  `rmx sync`, `ingest`, `ingest-gmd`, `reingest`, `memory add|forget|organise|compile --apply`,
  `protect`, `noise`, `forget`, `partition …`, `daemon …` or `hub …`, from any shell.
- **Never export `REFMATRIX_ROOT`.** Lookups go through
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs (`context`, `query`,
  `neighbors`, `where`, `locate`, `search`, `memory recall|search|get|list`) or the read-only MCP
  tools.
- **Never search the filesystem from `/`**; no `rm -rf` in the shared session scratchpad.
- The only file you write is the log the lane script copies to `workflow/review-output/`.

## The lanes

- `scripts/lane-mini.sh <repo> <ref> <log-name> <files…>` (the mini first; past a 2-minute wait
  for its two slots it falls back to `lane-local.sh`, said on the log's head line, bug-720) or
  `scripts/lane-local.sh …`, in the clone's group of `scripts/lane-groups.conf`, on a committed
  sha. At most 2 runs at once; never slot 7 (`rmxtest7`) except for the release full suite,
  which runs there with `LANE_GROUP=FULL`, one run at a time (`workflow/ORCHESTRATION.md`
  `#full-suite`).
- **In the background, watched in the turn (bug-719, bug-487):** every lane start is a Bash
  call with `run_in_background: true`: a guarded task run (~14 min, L608) outlasts the Bash
  tool's 10-minute cap, and a call killed at the cap loses its run yet counts it. Then watch it
  inside the turn until it ends and read the tally line from its log (`lane-verify`
  `#foreground`); never end the turn while it runs. Claude Code starts no turn for an idle
  agent's finished background run (its completion is only queued as a `task-notification`), so
  the agent sits idle until someone messages it: red-0904fix sat 2 h with its logs on disk.
- The repo-wide guards ride the run whose sha the lead merges: by default the lanes add each
  test marked `repo_guard` whose `code` / `process` label the branch's diff touches (the
  `lane-verify` skill, bug-417, L608), `LANE_GUARDS=all` every one; an earlier run passes
  `LANE_GUARDS=0` (L609). A verify set names only the task's tests and the importers.
- A run that crawls with little CPU: check `pmset -g` for battery and sleep before blaming load.

## The comparison

- The baseline is the brief's log, else the last release's full-suite log in
  `workflow/review-output/`.
- A known failure has a `workflow/bug_registry.md` row (and an `xfail(strict=True,
  reason="bug-NNN")` marker); name the row. A failure with no row is reported as such, for the
  lead to log.
