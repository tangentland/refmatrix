---
gmd: "0.1"
id: agent-brief-green-0930w
title: "Brief: green-0930w (ch-builder, Sonnet): GREEN for 0930-B1 (bug-492, recurring): the no-mod dispatch warning, the caveats, the deploy step"
tags: [agent-brief, green, ch-bsd-finding, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-0930w: GREEN for 0930-B1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0930w, `ch-builder` in the **GREEN** role for a **major ch-bsd finding** (L525): make red-0930's B1 tests pass. **Never change a test RED wrote**; a test you think is wrong goes to the lead with its E line and the requirement. You own `hooks.py` (`_add_agent_ledger_entries`, the new entry), `cli/state_cmds.py` (`handoff agent`), `agent_ledger.py` if needed, the generated `.claude/settings.json`, and the docs below; the other GREENs own the daemon op and the forget route, so stay in your files. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0930w`, branch `green-0930w`: red-0930's tests with master merged; the dispatch names the sha. `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); at most 2 runs at a time, never slot 7.
- **Read:** `workflow/bullshit/bsd-0930-c4e2b034.md` `#b1` and `#completion`; L525 in `workflow/ledgers/rulings.md`; RED's notes `workflow/implementation_summaries/0930-red-notes.md` (the B1 rows) and `workflow/agents/red-0930.md` (the lead's B1 ruling: `rmx handoff agent --event check`, PreToolUse `Agent`, always rendered, a fresh-`RMX_MOD_LIVE` prefix that starts no `rmx`, a warning never a deny); bug-492 in `workflow/bug_registry.md`; `hooks.py` `MOD_GUARD`, `_counted`.
- **Build:** the check and its entry as ruled; the generated `.claude/settings.json` re-rendered in the same commit (dev-tree python, `hooks` render; never the deploy `rmx` against the live store). The caveat (a session without the mod gives agents no rmx tool, silently but for this warning; `rmx mod status`; `scripts/rmx-master`) in `CLAUDE.md` `#mcp-servers`, `docs/INTEGRATION.md` `#claude-code-mod` and `.claude/PROJECT_PROFILE.md` `#corpus` (its "spawned agents are offered them" becomes conditional). A step in `.claude/skills/release-deploy/SKILL.md` `#checklist-deploy`: after the deploy, `rmx mod status` lists each open session working on rmx; restart any that started before `rmx mod enable` or shows no mod row. Nothing else.
- **Registry:** bug-492's row: `Seen` +1, status `recurring`, this sighting (0930-B1, agents' `tools:`), your fix; its `Guard` names your tests. The class fix (`install-hooks --check` over agents' tools) is 0.94.0's (L525 Q248): say so in the row, do not build it.
- **Run:** RED's B1 tests and the tests of every file you touch (`tests/test_hook_wiring.py`, `tests/test_hooks.py`, `tests/test_repo_hooks_in_sync.py`, `tests/test_docs_generated.py`), at your committed sha, on a lane, foreground (Bash timeout 600000). No run on an uncommitted tree. Tallies from the log's verdict line. `./scripts/lint-gmd.sh` clean.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-0930w.md` (what changed, each RED test with its tally, the self-audit answers, `#open`). Report as text, and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no plugin install, no `rmx mod enable`, no settings edit outside your clone; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on bug-492, the mod's stand-down marker and the agent ledger; context lookups on your files; a registry search on Families `generated-config` and `silent-failure`; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=350 commits=16 lane_runs=6 active_min=120

## Amendments {#amendments}

**A1 (the lead, 2026-12-06), red-0930's issues (`0930-red-notes.md`):** (1) an unknown type (no definition in the project or `$HOME`) gives silence, exit 0, no row, as RED predicts; (2) `hookSpecificOutput.hookEventName` is `PreToolUse`, as RED asserts; (3) the check entry carries a Claude Code `timeout` of `agent_ledger.HOOK_TIMEOUT_S`, as the ledger's two do; (4) "the project" is the rendered store root's parent (the entry's `REFMATRIX_ROOT`), not the envelope's `cwd` or the process cwd. RED's head is `e28ede97`.
