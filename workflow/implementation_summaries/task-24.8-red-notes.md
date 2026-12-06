---
gmd: "0.1"
id: task-24.8-red-notes
title: "Task 24.8 RED notes: rmx mcp leaves the Claude Code path and the tool names are swept, the tests, the E line each fails on at base, the pins, the spec issues"
tags: [task, plan-24, red, mod, mcp, retire]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
---

# Task 24.8 RED notes {#root}

rel: implements -> [[agent-brief-red-248]]
rel: evidence-for -> [[task-24.8-retire-mcp-and-retarget#red-list]]
rel: depends-on -> [[task-24.6-red-notes#tests]]

Branch `red-248`, base `68950e51` (24.6 and fix-bucket merged); the tests' head is `b2b5b183` (this
file is committed after it). No `src/`, no `mod/src/`, no template, doc or `.mcp.json` edited.
Written: two tests in `tests/test_hooks.py` (R4's walk, six sites; R7's prefix guard, two sites)
and one in `tests/test_composition.py` (R7 q4, the positive guard); `tests/test_hooks.py::
test_briefing_names_the_mcp_tool_first` moved to the mod's tool; `mcp__refmatrix__rmx_context`
renamed to `mcp__rmx__context` in `tests/test_stm.py` (three parametrize lists, one branch,
`_SPAWN_BUCKET`) and `tests/test_compaction_handoff.py` (`DENY_TOOLS`, `TEAMMATE_TOOLS`). Row 10
is dropped (fix-bucket `436c06d4` built `bucket` under both prefixes). No new double, so no
`workflow/test_mock_registry.md` row: every test runs real files, the dev `rmx` as a child
process, or `hooks._claude_hook_block` in-process. {#summary}

## Orient {#orient}

- Memory recall on 24.8, the MCP retirement and the tool names: nothing on 24.8; the nearest hit
  was `project_recall_state_cmd_mcp_shipped` (the MCP server is a per-client stdio process).
- Context: `FOCUS_CAPTURE_MATCHER` (one definition, `hooks.py:143`; two render sites `:547`,
  `:551`; fix-bucket's census names it as 24.8's); `CLAUDE_BRIEFING` (`hooks.py:2248`, "With a
  refmatrix MCP server connected"); `mcp.py`'s docstring and `cli/hub_cmds.py:387` `mcp_cmd` both
  say "Configure in Claude Code as an MCP server". Read from the clone's files.
- Bug registry: bug-560 (the committed `.mcp.json` and `install.sh`'s copy of it) is R2's row; no
  earlier row on a tool-name rename or an agent `tools:` list naming an unserved tool. {#orient-body}

## Tests, the predicted and the exact E line at base {#tests}

Run: `workflow/review-output/red-248-a-b2b5b183.log` (lane B, local, at `b2b5b183`; 127 nodes:
9 failed, 118 passed). The 118 are the pins below and the rest of `tests/test_compaction_handoff.py`
(the file was run whole, for row 12). {#tests-lead}

| row | node | predicted | exact at base |
|---|---|---|---|
| 1 | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[install-sh]` | `AssertionError: install.sh:89 names .mcp.json` | `AssertionError: install.sh:89 names .mcp.json` |
| 2 | `::test_no_claude_code_caller_of_rmx_mcp[repo-root]` | `AssertionError: .mcp.json at the repo root (install.sh copies the root into a new project)` | `AssertionError: a .mcp.json at the repo root (install.sh copies the root into a new project)` |
| 3 | `::test_no_claude_code_caller_of_rmx_mcp[mcp-help]` | `AssertionError: rmx mcp --help tells Claude Code to configure it: 'Configure in Claude Code as an MCP server'` | `AssertionError: rmx mcp --help tells Claude Code to configure it: 'Configure in Claude Code as an MCP server'; mcp.py's docstring tells Claude Code to configure it: 'Configure in Claude Code as an MCP server'; rmx mcp --help does not say it is for MCP clients other than Claude Code` (issue 2) |
| 4 | `::test_no_claude_code_caller_of_rmx_mcp[docs]` | `AssertionError: no #other-mcp-clients section in docs/INTEGRATION.md` | `AssertionError: no #other-mcp-clients section in docs/INTEGRATION.md; CLAUDE.md:179: says a .mcp.json runs a server for Claude Code: '.mcp.json` carries'` (issue 3) |
| 6 | `::test_no_template_unit_or_hook_entry_names_the_old_tool_prefix[templates]` | `AssertionError: src/refmatrix/templates/agents/ch-alignment.md:11 names mcp__refmatrix__` | `AssertionError: src/refmatrix/templates/agents/ch-alignment.md:11 names mcp__refmatrix__; src/refmatrix/templates/agents/ch-architect.md:11 names mcp__refmatrix__; src/refmatrix/templates/agents/ch-bsd.md:11 names mcp__refmatrix__ (+8 more)` |
| 7 | `::test_no_template_unit_or_hook_entry_names_the_old_tool_prefix[render]` | `AssertionError: the PostToolUse focus entry's matcher names mcp__refmatrix__.*` | `AssertionError: the PostToolUse focus entry's matcher names mcp__refmatrix__.*; the PreToolUse focus entry's matcher names mcp__refmatrix__.*` |
| 8 | `tests/test_composition.py::test_every_mcp_tool_an_agent_names_is_a_mod_tool` | `AssertionError: ch-alignment names mcp__refmatrix__rmx_context, not mcp__rmx__<a model verb>` | `AssertionError: ch-alignment names mcp__refmatrix__rmx_context, not mcp__rmx__<a model verb>; ch-alignment names mcp__refmatrix__rmx_query, not mcp__rmx__<a model verb>; ch-alignment names mcp__refmatrix__rmx_search, not mcp__rmx__<a model verb> (+74 more)` (11 agents x 7) |
| 9 | `tests/test_stm.py::test_capture_records_spawns_textless[mcp__rmx__context]` | `AssertionError: D2c: no generated focus capture entry matches mcp__rmx__context (pre=0, post=0)` | `AssertionError: D2c: no generated focus capture entry matches mcp__rmx__context (pre=0, post=0)` |
| 11 | `tests/test_hooks.py::test_briefing_names_the_mcp_tool_first` | `AssertionError: the briefing does not name the mod tool mcp__rmx__focus_note` | `AssertionError: the briefing does not name the mod tool mcp__rmx__focus_note` |

{#tests-table}

### Pins, green at base by design {#pins}

Each passes in the run above. A pin's planted E line is what its checker prints for the plant: for
row 5 it was taken by calling `tests.test_hooks._r4_site(site, …)` at `b2b5b183` under
`.venv-eval` (a scratch call, not a lane run); each test also asserts the plant is caught before
it reads the real site, so a checker that misses its plant fails the run.

- **Row 5** `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[render]`: the plant is a
  SessionStart entry running `rmx mcp`. Planted E: `AssertionError: the SessionStart entry runs
  'rmx mcp'`. The checker also flags `mcpServers`, `enabledMcpjsonServers` and
  `enableAllProjectMcpServers` in the block, and a `.mcp.json`, a server snippet or a "configure
  in Claude Code" sentence in `CLAUDE_BRIEFING`.
- **Row 5** `::test_no_claude_code_caller_of_rmx_mcp[templates]`: the plant is
  `agents/planted.md` saying "Add the server to `.mcp.json` first." Planted E: `AssertionError:
  src/refmatrix/templates/agents/planted.md:4 names .mcp.json or an rmx mcp server: 'Add the server
  to `.mcp.json` first.'`
- **Row 12** `tests/test_compaction_handoff.py` `DENY_TOOLS` and `TEAMMATE_TOOLS` renamed to
  `mcp__rmx__context`; the read gate matches every tool, so both pass. Its must-fail case is the
  existing AC-5 assertion's: a gate matcher that drops `mcp__rmx__` tools gives `AssertionError:
  AC-5: mcp__rmx__context was allowed before <handoff path> was read` (the assertion's text; not
  planted and run here).
- **Renamed beside row 12** (issue 1): `tests/test_stm.py::
  test_an_agent_call_under_a_mod_caller_keeps_its_text_in_the_call_log_only[mcp__rmx__context]` and
  `::test_capture_records_spawns_textless_through_the_verb[mcp__rmx__context]`: both reach
  `rmx_focus_observe` directly (no matcher), so both pass. {#pins-body}

The plants of rows 1 to 4, 6 to 8 are caught in the same run (a missed plant would be the E line
instead): install.sh's appended `cp … .mcp.json` line, a `.mcp.json` in a scratch root, a help
text with "Configure in Claude Code as an MCP server", a server snippet appended to README, a
`checks/planted.md` unit binding `mcp__refmatrix__rmx_where`, a PreToolUse entry matching
`mcp__refmatrix__rmx_where`, and an agent naming `mcp__rmx__nope` (the seven read tools under
their mod names pass the same checker).

## The contracts the tests fix for GREEN {#contracts}

- **Docs (row 4).** `docs/INTEGRATION.md` has a heading anchored `{#other-mcp-clients}`; its
  section (to the next heading of its level or higher; a `#` line in a fence is not a heading)
  holds a fenced block matching `"mcpServers"`, `"args": ["mcp"]` or `claude mcp add` that names
  `rmx mcp` or `"rmx"`. Outside it, in `CLAUDE.md`, `README.md` and INTEGRATION.md: no such
  fence, no "`.mcp.json` carries|holds|runs|starts|configures", and no sentence "configure|add|
  register|set up … Claude Code … MCP server".
- **`rmx mcp --help` (row 3).** No "configure … Claude Code … MCP server" sentence, and the
  whitespace-normalized help contains "other than Claude Code"; `mcp.py`'s docstring has no
  configure sentence (R3).
- **The briefing (row 11).** Names `mcp__rmx__focus_note` before `rmx focus note`, names no
  "refmatrix MCP server", and introduces the Bash form with one of "connected", "fallback", "fall
  back", "not loaded", "unavailable".
- **The agents (row 8).** Every `mcp__` entry of a rendered agent's `tools:` is `mcp__rmx__<t>`
  with `rmx_<t>` a `VERBS` entry of `surface == "model"`; every packaged core that names an MCP
  tool must be rendered by `--roster all`. {#contracts-body}

## Spec issues for the lead {#issues}

1. **The census missed three test sites.** `tests/test_stm.py:809`, `:833` and `:1021` name
   `mcp__refmatrix__rmx_context` (24.6 RED's tests, added after `7d84ab0b`). They describe a call
   under a mod caller, whose name is `mcp__rmx__context`, so they are renamed with row 12; they
   pass either way (no matcher on their path).
2. **Row 3 is wider than predicted.** The test also reads `mcp.py`'s docstring (R3 rewords it;
   R4's walk does not list it) and requires "other than Claude Code" in the help (R3's text). Both
   are GREEN's R3 changes already; drop them if the lead wants R4's walk only.
3. **Row 4 also flags `CLAUDE.md:179`** ("`.mcp.json` carries one server: `refmatrix` (`rmx
   mcp`)"). R3 rewrites `#mcp-servers`; GREEN's wording must not say a `.mcp.json` carries, holds,
   runs, starts or configures a server outside `#other-mcp-clients` (a "no `.mcp.json` here"
   passes).
4. **Row 2 reads the filesystem, not git.** `install.sh`'s rsync copies untracked files, so an
   uncommitted `.mcp.json` in the dev tree (q5's rejected alternative) fails the test there; the
   lanes run a clean worktree and are unaffected.
5. **Row 7 names both focus entries** (PostToolUse first, then PreToolUse), as the matcher feeds
   both.
6. **Row 12 has no planted run.** Its must-fail case is the existing AC-5 assertion's text; the
   rename cannot fail by design.
7. `tests/test_use_observations.py:892-893` keep `mcp__refmatrix__` cases on purpose: `bucket`
   takes both prefixes (history, fix-bucket), and R7 does not sweep it.
8. Not run here (the spec says they stay green untouched or go red only while GREEN re-renders):
   `tests/test_mcp_*.py`, `tests/test_phase8_mcp_sched.py`, `test_repo_hooks_in_sync.py`,
   `test_docs_generated.py`, `rmx install-hooks --check`. {#issues-body}

## Self-audit {#self-audit}

- SA-1 ran it for real: lane B at `b2b5b183`, `red-248-a-b2b5b183.log`, "9 failed, 118 passed in
  143.08s"; every E line above is quoted from it.
- SA-2 the test reaches the wiring: row 3 runs the dev `rmx mcp --help` as a child process; row 8
  runs `rmx install-hooks --apply --roster all` and reads the installed agents; row 9 fires the
  generated hooks; row 11 runs `--apply` and reads the written briefing; rows 6, 7 read
  `_claude_hook_block`, the one generator, and the packaged templates.
- SA-3 census: `rg -n "mcp__refmatrix__" src tests scripts eval/hook_cost install.sh
  .claude/PROJECT_PROFILE.md` at base: the eleven cores, `hooks.py:142,144`, `use_observations.py`
  (fix-bucket's both-prefix rule), `score-injection-blocks.py:393`, `harness.py:48`, the profile,
  and the test sites above (issue 1 adds three).
- SA-6 the guard can fire: each of the nine sites asserts its plant is caught before the real read.
- SA-10 the test fails for the reason it names: each E line names the defect (the old name, the
  missing section, the `.mcp.json`), none a collection or import error.
- SA-4, SA-5, SA-7, SA-9: N/A, no budget, daemon state, memory path or measured number in these
  tests. SA-8: nothing handed off beyond the issues above, which are the lead's. {#self-audit-body}
