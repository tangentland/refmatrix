---
gmd: "0.1"
id: impl-task-24.8-retire-mcp-and-retarget
title: "Task 24.8 GREEN: rmx mcp leaves the Claude Code path, .mcp.json goes, every mcp__refmatrix__rmx_<v> in a template, the capture matcher and the briefing is swept to mcp__rmx__<v>"
tags: [implementation-summary, green, mod, plan-24, task-24-8, mcp, retire]
metadata:
  node_type: implementation-summary
  status: complete-with-open-items
  kind: feature GREEN
  created: 2026-12-06
---

# green-248: retire `rmx mcp` on the Claude Code path, sweep the tool names {#root}

rel: implements -> [[agent-brief-green-248#root]]
rel: implements -> [[task-24.8-retire-mcp-and-retarget#acceptance]]
rel: derives-from -> [[task-24.8-red-notes]]
rel: depends-on -> [[task-24.8-retire-mcp-and-retarget#red-rulings]]

kind: feature GREEN (L415). Branch `green-248`, base `70b1481e` (red-248 `f5f803dc` with master
merged). Code head `89da36e2`; this summary is the next commit. No test RED wrote was changed
(`git diff 70b1481e HEAD -- tests` is empty). {#head}

## Orient {#orient}

- Memory recall on 24.8, the MCP retirement and the tool names: nothing (an empty result).
- Context: `FOCUS_CAPTURE_MATCHER` (one definition, `hooks.py:142`, two render sites);
  `CLAUDE_BRIEFING` (`hooks.py:2250`); `mcp_cmd` (`cli/hub_cmds.py:386`). Read from the clone.
- Registry: bug-560 (the committed `.mcp.json` and `install.sh`'s copy of it) is R2's row.
  bug-492's class (the dev tree's generated config runs ahead of the deploy) sets the merge order
  in [[#open]]. {#orient-body}

## What changed {#changed}

- **R2.** `.mcp.json` deleted; `install.sh`'s copy fallback list drops it.
- **R3.** `rmx mcp --help` and `mcp.py`'s docstring say "for MCP clients other than Claude Code";
  `CLAUDE.md` `#mcp-servers` rewritten (the mod, `rmx mod enable|status`, no `.mcp.json`) and
  `#write-decisions` names `mcp__rmx__focus_note`; `docs/INTEGRATION.md` gains `#claude-code-mod`
  (under `## Claude Code integration`) and the top-level `#other-mcp-clients` (the one `rmx mcp`
  snippet); `docs/SYSTEM.md`'s "only HTTP is the web UI" corrected and `docs/ARCHITECTURE.md`
  gains `#http-tiers-and-mod`, both citing ADR 0008; `SETUP.md` loses its four `.mcp.json`
  passages (Step 4 removed, later steps renumbered 4-7; Step 3's lead sentence no longer names the
  file). `hooks.CLAUDE_BRIEFING` names `mcp__rmx__focus_note` first, the Bash form as the fallback
  "when the rmx mod is not loaded".
- **R7.** Eleven agent templates' `tools:` line (seven tools each) to `mcp__rmx__<v>`;
  `ch-runner.md`, `ch-builder.md` and `commands/ch-specify.md` prose (`mcp__rmx__change_subject`,
  a model verb); `FOCUS_CAPTURE_MATCHER` to `mcp__rmx__.*`; `PROJECT_PROFILE.md` `#corpus`;
  `scripts/score-injection-blocks.py` takes both prefixes (history); `eval/hook_cost/harness.py`'s
  candidate. `use_observations.bucket` was already fix-bucket's (both prefixes), not touched.
- **Versions.** Each of the 12 changed templates got a minor bump (`1.0.1` to `1.1.0`, etc.:
  the tool names are a contract change, no new section) and `scripts/template-versions.py
  --append` wrote its row in `VERSIONS.json`; the script's check is clean (66 files).
  `general-purpose.md` is untouched.
- **Re-rendered, never hand-edited.** `rmx install-hooks --apply --force --no-git --no-briefing`
  in the clone under a throwaway `HOME`, `RMX_CLAUDE_HOOKS_DIR`, `REFMATRIX_ROOT=<clone>/.refmatrix`
  and `RMX_HUB_MODELS=0` (`.claude/agents/*.md` x11, `.claude/commands/ch-specify.md`,
  `.claude/settings.json`); `scripts/gen-cli-tree.py` (README hooks table, CLI tree). The clone's
  absolute paths in `settings.json` were then mapped back to the dev tree's (`/Users/tholley/...`,
  the memory-dir slug), the way a dev-tree `--apply` would write them; `install-hooks --check`
  in the clone reports only "differ by path prefix, not by content". `.claude/rmx-instructions.json`
  needed no change (88,926 B; no unit names a tool). {#changed-body}

## Acceptance criteria {#acs}

| AC | evidence |
|---|---|
| AC-1 (R1) | the lead's records, not built here: (a) [[mod-probe-batch3-results#results]] row 12; (b) [[mod-probe-batch4-results#ac8]] case 1; (c) and (d) plan-24 `#reprobe` rows 23, 24; (e) row N7 answered yes, [[mod-probe-batch7-results#results]] |
| AC-2 (R2, R4) | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp` (all 6 sites) pass; `tests/test_mcp_*.py` and `test_phase8_mcp_sched.py` pass (run A below). The session R2 records is the lead's ([[#open]]) |
| AC-3 (R3) | `./scripts/lint-gmd.sh` 0 errors 0 warnings; `test_briefing_names_the_mcp_tool_first` and `tests/test_docs_generated.py` pass (run A) |
| AC-4 (R7) | `test_no_template_unit_or_hook_entry_names_the_old_tool_prefix` (both sites), `tests/test_composition.py::test_every_mcp_tool_an_agent_names_is_a_mod_tool`, `tests/test_stm.py::test_capture_records_spawns_textless[mcp__rmx__context]` pass (run A). The `ch-architect` spawn with the mod live is the lead's |

{#acs-table}

## Test runs {#runs}

Both on `scripts/lane-local.sh`, group B, at the committed head `89da36e2`:

- **Run A**, `workflow/review-output/green-248-a-89da36e2.log`: `tests/test_hooks.py`,
  `test_composition.py`, `test_stm.py`, `test_compaction_handoff.py`, `test_docs_generated.py`,
  `test_repo_hooks_in_sync.py`, `tests/test_mcp_*.py` (7 files), `test_phase8_mcp_sched.py`:
  **561 passed, 1 skipped in 318.25s**. The skip is `test_installed_hooks_match_generated`, which
  skips in a clone by design (the hooks belong to the dev tree's checkout).
- **Run B**, `workflow/review-output/green-248-b-89da36e2.log`: the other files this change
  touches the subject of: `test_use_observations.py`, `test_hook_cost_baseline.py`,
  `test_hooks_reproducible.py`, `test_instruction_units.py`, `test_modgen.py`,
  `test_repo_guards.py`, `test_rule_docs_in_graph.py`, `test_score_injection_blocks.py`:
  **2 failed, 1077 passed in 1183.67s**. Both failures are not this change's:
  `test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`, E `hint-printing functions
  outside a class table ...: verbs.py:_trailer` (bug-563, master, green-247's lane saw the same E
  line; `verbs.py` is untouched here); and `test_repo_guards.py::
  test_every_repo_wide_scanner_carries_the_repo_guard_mark`, E `21 test(s) read the repo's tree
  without @pytest.mark.repo_guard` (bug-489's class). Of the 21, 19 are master's (`test_mod_gates`,
  `test_modgen`, ...) and **two are RED's**: `tests/test_hooks.py::
  test_no_claude_code_caller_of_rmx_mcp` (`:1550`) and `::
  test_no_template_unit_or_hook_entry_names_the_old_tool_prefix` (`:1509`). I may not edit them
  ([[#open]] item 7).

No test was added: every behaviour RED did not pin (the `VERSIONS.json` rows, the SETUP.md edit,
the score script's two prefixes) is held by an existing guard (`test_hooks.py` AC-11's version
guard, `test_score_injection_blocks.py`) or is prose. {#runs-body}

## Self-audit {#self-audit}

SA-1 real: `PYTHONPATH=src python -m refmatrix.cli mcp --help` (the clone, throwaway store root)
-> "Run the refmatrix MCP server over stdio, for MCP clients other than Claude Code (Claude Code
uses the rmx mod)."; `scripts/template-versions.py` -> "66 file(s); each version and source_sha
equals its last row"; `rmx install-hooks --apply --force` then `--check` -> content equal, path
prefix only.
SA-10 power: RED's nine tests each failed at base for the reason they name
(`task-24.8-red-notes#tests`, `red-248-a-b2b5b183.log`: 9 failed); they pass at `89da36e2` with
no edit to a test.
SA-8 handoff: the items in [[#open]]; each is the lead's or has a named owner.
{#self-audit-body}

## Open {#open}

1. **Merge order (bug-492's class).** This commit rewrites the dev tree's `.claude/settings.json`,
   `.claude/agents/` and deletes `.mcp.json`. It merges only after the deploy of 24.5-24.7 and a
   session whose `rmx mod status` shows a mod row (R2, `#red-rulings`). AC-1's record, the R2
   session and AC-4's `ch-architect` spawn are the lead's.
2. **`settings.json` carried unrelated stale hunks.** The committed file was behind the generator
   since the 24.6 and CF1 hook changes (the sync-enqueue, primer and scan-prompt entries now
   count their failures through the `hook_failures.jsonl` wrapper). The re-render includes them,
   as a re-render does; they need a deployed `rmx` that supports them, which is the same
   precondition as item 1. In the dev tree `test_installed_hooks_match_generated` runs (it skips
   in a clone), so the lead should run it after applying.
3. **Dev-tree apply.** The lead applies `rmx install-hooks --apply --force` in the dev tree at
   the merge (the clone's paths were mapped back by hand to what that writes); `--check` there is
   the check on this.
4. **Not swept, outside the spec's `#files`:** `docs/ONBOARDING.md` (lines 20-60) and
   `docs/hooks/intuition-style-hooks.md:151` still tell a new project to fill in or edit
   `.mcp.json`; `scripts/checks/no-local-mcp.sh` stays (the spec keeps it).
5. **Memories** `feedback_mcp_server_reload_and_orphans` and `feedback_mcp_first_agent_stm`
   are the lead's (R3).
7. **RED's two repo-reading tests lack `@pytest.mark.repo_guard`** (E line above). The fix is a
   mark on each (or `pytestmark` on the file), RED's or the lead's; GREEN did not change a test.
   The guard also names 19 other master tests (bug-489's class), so it stays red until the
   lead's fix-census (bug-479, bug-563) lands.
6. **q2 (L502):** Claude Code sessions lose `claude/channel` pushes at the merge; the bus stays
   readable through `mcp__rmx__bus_read`.
