---
gmd: "0.1"
id: green-0930w
title: "green-0930w: GREEN for 0930-B1 (bug-492, recurring): the PreToolUse(Agent) no-mod warning, the caveats, the deploy step"
tags: [green, ch-bsd-finding, mod, generated-config, hooks]
metadata:
  node_type: summary
  kind: feature GREEN
  created: 2026-12-06
---

# green-0930w: GREEN for 0930-B1 {#root}

rel: implements -> [[agent-brief-green-0930w]]
rel: evidence-for -> [[bsd-0930-c4e2b034#b1]]
rel: related-to -> [[0930-red-notes#tests-b1]]
rel: related-to -> [[bug_registry#bug-492]]

`kind: feature GREEN`. Branch `green-0930w`, base `87378129` (red-0930 `e28ede97` with master
`8e786ed1`). Commits: `ee4ec321` (the check, the entry, the generated files, the docs, the
registry row), `af725071` (test_hooks' mod-guard census reads past the new stand-down), and this
summary. {#lead}

## Orient {#orient}

- Memory recall (bug-492, the mod's stand-down marker, the agent ledger): one relevant hit,
  `feedback_mcp_first_agent_stm` (a session started before the mod has the old
  `mcp__refmatrix__rmx_*` names); nothing on an agent-start check.
- Context: `hooks.py` `_add_agent_ledger_entries`, `_agent_ledger_cmd`, `MOD_GUARD`,
  `MOD_GUARD_WINDOW_S`, `_counted`, `_add_mod_guard`; `cli/state_cmds.py` `handoff_agent`,
  `_hook_envelope`; `agent_ledger.py` (`HOOK_TIMEOUT_S`, `record`). Callers and readers from
  `rg -n` (bug-526): `RMX_MOD_LIVE` is read only by `MOD_GUARD` in `src/` (the mod sets it,
  `mod/src/health.ts`); no `src/` parser of an agent definition's `tools:` existed.
- Registry: bug-492 (`generated-config`, open, `prose-only`; this is its third sighting); Q165
  (its first). `silent-failure`: no row on this mechanism. {#orient-body}

## What changed {#changes}

- `agent_ledger.py`: `check(root, envelope)` resolves `tool_input.subagent_type` to the project's
  `.claude/agents/<t>.md` (the project is the store root's parent, A1 (4)), then
  `$HOME/.claude/agents/<t>.md`; a type that names no file (a built-in, or one with a path
  separator) is silence (A1 (1)). `definition_tools` reads `tools:` (a YAML list or a comma
  string). `mod_live` is the Python twin of the shell marker test. The warning names the type,
  "no rmx tool", `rmx mod status` and `scripts/rmx-master`.
- `cli/state_cmds.py`: `rmx handoff agent --event check` prints one JSON object
  (`hookSpecificOutput.hookEventName: PreToolUse` (A1 (2)), `additionalContext`, `systemMessage`)
  or nothing; exit 0, never a deny; an unreadable definition is one stderr line and exit 1.
- `hooks.py`: `_mod_live_sh()` is the one shell marker test, shared by `MOD_GUARD` (its text is
  byte-identical) and `AGENT_CHECK_STANDDOWN()`; `_add_agent_ledger_entries` appends the
  PreToolUse `Agent` entry, always rendered, through `_counted` (kind `agents`, event `check`),
  with `timeout: agent_ledger.HOOK_TIMEOUT_S` (A1 (3)).
- Generated: `.claude/settings.json` (the new entry only: rendered from the clone's code with the
  dev tree's paths and diffed, one hunk), `README.md` hooks table (`scripts/gen-cli-tree.py`,
  `--check` clean), `.claude/rmx-instructions.json` (`render_artifacts`: only
  `release-deploy`'s two units' sha and text change).
- Docs: `CLAUDE.md` `#mcp-servers-no-mod`; `docs/INTEGRATION.md` `#claude-code-mod`;
  `.claude/PROJECT_PROFILE.md` `#corpus` ("spawned agents are offered them only when the
  dispatching session runs the mod"); `release-deploy` step 4 points at a new `#mod-sessions`
  (the step's text is there: `release-deploy-gate` injects `#checklist-deploy` under a 2,000 B
  limit, and a full step 4a made it 2,333 B, then 2,015 B, refused by the compiler).
- `workflow/bug_registry.md` bug-492: Seen 3, `recurring`, the sighting and this fix, the guard
  names the four tests; the class fix is 0.94.0's (L525 Q248), not built.
- `tests/test_hooks.py` (not RED's): 24.6 R7's census `_guard_of` took any `RMX_MOD_LIVE` as a
  class guard, so 5 tests failed at `ee4ec321` (`guard '?', want None`; bug-562's twin
  `an entry was guarded`). It now reads past `AGENT_CHECK_STANDDOWN()` at a command's front, and
  bug-562's twin asserts no class guard instead of no marker text; the planted bypasses are
  unchanged. The lead reviews this. {#changes-body}

## Tests {#tests}

Mini unreachable both times (`mini-lane: mini unreachable — DID NOT RUN`); local lane, group B.

| log | sha | files | verdict |
|---|---|---|---|
| `green-0930w-b1-ee4ec321` | `ee4ec321` | test_hook_wiring, test_hooks, test_repo_hooks_in_sync, test_docs_generated | 5 failed, 271 passed, 1 skipped (the 5 in test_hooks, above) |
| `green-0930w-b1-af725071` | `af725071` | the same, `-rA` | 276 passed, 1 skipped |

RED's 12 B1 tests, each `PASSED` in `green-0930w-b1-af725071.log`:
`test_agent_check_entry_is_always_rendered`;
`test_agent_check_warns_when_no_mod_serves_the_agents_rmx_tools` `[mcp-unset]`, `[mcp-stale]`,
`[mcp-fresh]`, `[mcp-csv-unset]`, `[no-mcp-unset]`, `[home-mcp-unset]`, `[project-wins-unset]`,
`[unknown-type-unset]`; `test_agent_check_unreadable_definition_is_counted`;
`test_agent_check_prefix_stands_down_before_rmx_starts` `[fresh]`, `[unset]`. The skip is
`tests/test_repo_hooks_in_sync.py:68: hooks belong to another checkout of this commit` (every
clone); the settings were checked by the render diff above instead. `./scripts/lint-gmd.sh`
(with `RMX_DEV_PYTHON`): 0 errors, 0 warnings. {#tests-body}

## Census {#census}

The marker test: `rg -n RMX_MOD_LIVE src/` finds only `MOD_GUARD`; it and the new stand-down
now share `_mod_live_sh`, and `agent_ledger.mod_live` is the one Python reader. Agent definition
readers: none before; `agent_definition` + `definition_tools` are the one path. Agent entries in
the render: PreToolUse `Agent` (new), PostToolUse `Agent` launch, SubagentStop stop; all three in
`_add_agent_ledger_entries`, all counted, all with the 10 s timeout. Tests that select generated
entries by `RMX_MOD_LIVE`: `tests/test_hooks.py` (fixed above) and RED's; other tests that fire
Agent envelopes fire only the dispatcher (`FIRE_NEEDLE`) or the ledger entry by its command. {#census-body}

## Self-audit {#self-audit}

```
SA-1 real:     the generated entry under /bin/bash, env -i, HOME with a bin/rmx shim to this
               clone's code, a throwaway project holding the real .claude/agents/ch-builder.md,
               envelope subagent_type ch-builder:
               RMX_MOD_LIVE unset -> {"hookSpecificOutput": {"hookEventName": "PreToolUse",
               "additionalContext": "rmx: agent `ch-builder` lists rmx's mod tools (mcp__rmx__*),
               but no rmx mod is live in this session (RMX_MOD_LIVE unset), so the agent starts
               with no rmx tool ... `rmx mod status` ... scripts/rmx-master <verb> ..."},
               "systemMessage": "..."} [exit 0]
               RMX_MOD_LIVE=$(date +%s) -> no output [exit 0]
               bare `rmx handoff agent --event check`, subagent_type general-purpose -> no output [exit 0]
SA-10 power:   RED's (0930-red-notes #tests-b1), at 0eac6815: e.g.
               test_agent_check_warns_when_no_mod_serves_the_agents_rmx_tools[mcp-unset]:
               E AssertionError: [mcp-unset] `rmx handoff agent --event check` exited 2: ...
               Error: Invalid value for '--event': 'check' is not one of 'launch', 'stop'.
               test_agent_check_entry_is_always_rendered: E AssertionError: the agent check
               entry, by option: {'off': 'want one PreToolUse(Agent) ... entry, got 0: []' ...}
               GREEN adds no test; test_hooks' census change keeps its planted bypasses.
SA-8 handoff:  the class fix (install-hooks --check over agents' tools:) -> 0.94.0, L525 Q248,
               bug-492's row; the dev tree's new entry calls a command the deployed rmx lacks
               until this ships (bug-492's own class) -> #open item 1
```

## Open {#open}

1. Until a deploy carries `--event check`, the dev tree's new PreToolUse(Agent) entry runs the
   deployed `rmx`, which exits 2 (`'check' is not one of 'launch', 'stop'`): `_counted` exits 0
   (no block) and counts one `agents` row per Agent call in a session without a fresh marker,
   said at the next SessionStart. A mod-live session stands down before `rmx` starts. This is
   bug-492's own class; it clears at the deploy.
2. `tests/test_hooks.py` was changed (not RED's test, an older census whose premise the ruling
   changed); the lead reviews `af725071`.
3. Not run: `tests/test_verb_parity.py` holds a comment naming `--event launch|stop` (the pair
   `("handoff", "agent")` is exempt as hook plumbing; the comment is stale, the test unaffected). {#open-body}
