---
gmd: "0.1"
id: task-24.8-merge-notes
title: "Task 24.8 merge notes: what the lead does at the merge (after 0.92.0's deploy shows a mod row)"
tags: [task, plan-24, merge, mod]
metadata:
  node_type: summary
  created: 2026-12-06
---

# Task 24.8 merge notes {#root}

rel: depends-on -> [[task-24.8-retire-mcp-and-retarget#red-rulings]]

green-248 (`bc4ac780`, build `89da36e2`, base `70b1481e`) passes red-248's nine tests (run A 561
passed, 1 skipped in a clone; run B's two failures are bug-563, fixed on master, and bug-489).
It merges only after 0.92.0's deploy and a session whose `rmx mod status` shows a mod row (rev
row 6, L503). The lead's list at the merge (green-248 `#open`): {#lead}

1. The lead's test edit: `@pytest.mark.repo_guard` on red-248's `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp` and `::test_no_template_unit_or_hook_entry_names_the_old_tool_prefix` (bug-489's class; fix-0920b marks master's 19).
2. In the dev tree after the merge: `.mcp.json` is gone, `.claude/settings.json` and `.claude/agents/` re-rendered (the render also carries 24.6's and CF1's failure-counting wrappers the committed file lagged); run `tests/test_repo_hooks_in_sync.py::test_installed_hooks_match_generated` in the dev tree.
3. Docs outside `#files` that still name `.mcp.json`: `docs/ONBOARDING.md` (lines 20-60), `docs/hooks/intuition-style-hooks.md:151`.
4. Memories to update: `feedback_mcp_server_reload_and_orphans`, `feedback_mcp_first_agent_stm` (the tools are `mcp__rmx__<v>`; `rmx mcp` is for other clients).
5. The lead's records: AC-1's cites, the R2 session record, AC-4's `ch-architect` spawn offered `mcp__rmx__*`.
6. Claude Code sessions lose `claude/channel` bus pushes at the merge (L502); the bus stays readable through `mcp__rmx__bus_read`.

{#list}
