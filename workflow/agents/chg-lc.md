---
gmd: "0.1"
id: agent-brief-chg-lc
title: "Brief: chg-lc (ch-builder, a change and bug-488): row lc's checks at the action (L580, L590)"
tags: [agent-brief, change, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# chg-lc: row lc {#root}

rel: implements -> [[plan-of-plans#queue]]

You are chg-lc, `ch-builder`. **Kind of work:** a change with one bug fix: one agent, no red
run; the brief names the tests; run them once at your committed sha. Read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify` and
`ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-chg-lc`, branch `chg-lc`, base master (the
  dispatch names the sha). `scripts/lane-mini.sh`, else `lane-local.sh`; never slot 7.
- **(1) bug-488 (L590):** at the `lane_runs` limit `agent_limits` denies only a further lane
  start; polls, reads, kills, edits, commits and SendMessage pass. Find where the "runs + 1"
  briefing rule is written (the brief skill, its overlay, ORCHESTRATION) and retire it in the
  same change.
- **(2) L580 (1), bug-487 prevented:** a teammate cannot end its turn while a background task
  it started is still running: the stop is refused with "poll the run inside your turn".
- **(3) L580 (2):** the post-compaction hook starts `scripts/utilization.py watch` itself when
  an agent is open, instead of telling the lead to.
- **(4) L580 (3):** `pop-in-commit` also requires the row a merge or release commit names
  (`POP row <id>`) to change in its diff, not only the file.
- **Read:** L580 and L590 (grep their rows); bug-487 and bug-488 in the registry;
  `src/refmatrix/agent_limits.py`, the Stop/SubagentStop and post-compaction generators in
  `hooks.py`, `pop-in-commit` in `checks.py`.
- **Tests:** extend the existing files for each (agent limits, hook wiring, instruction checks;
  no per-bug file), through the entry points (the hook, `rmx rules check`); real states, only
  process boundaries faked. Hook config is generated: regenerate, never hand-edit.
- **Artifact:** branch commits; `workflow/implementation_summaries/chg-lc.md` (`kind: change`
  on its own line; per item the change and its test, the tally and log name, self-audit);
  bug-488's Fix and Guard cells. Report by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; `install-hooks --apply` only in your clone; no other change.
  Token-conservative.
- **Orient first:** a recall on agent limits and background runs (`--k 5`); a registry search
  on Families `generated-config` and `budget-latency` for these mechanisms; say whether any
  row could be withdrawn instead (L577).
- **Ask (L562)** where the sources are silent. **Time box:** as the limits say (L558).

limits: tool_calls=300 commits=10 lane_runs=2 active_min=150

## Amendments {#amendments}
- **A1 (ask: gap; item 3's alert channel):** (a): recall-state's handoff starts the watch
  detached when `scripts/utilization.py` exists and an open ledger agent is listed, one at a
  time by a pid file under `.refmatrix/agents/`, its line saying "watch started, pid N, log L";
  the lead's existing per-prompt remind entry says a new STOP alert from that log once (one
  line, then marked said: hook text is paid in tokens).
- **A2 (2026-12-08, the lead, on the watch's alert: chg-lc stopped at lane_runs 2/2, bug-488's shape):**
  a raise: one more lane run if item 3's run needs a fix, and headroom to commit and report.

limits: tool_calls=330 commits=12 lane_runs=4 active_min=180
- **A2 (2026-12-08, the lead): bug-680, a bug fix (one agent, no red run; your summary's new
  section declares `kind: bug fix`), on branch `fix-680` from master `62dae920`.** fix-677's
  lane `fix-677-r2b` (at its `5bebe0cb`, whose base files these are) shows three tests red on
  master, all from files your merge `2eb6b3b2` last changed, with no registry row:
  `tests/test_hooks.py::test_template_versions[repo]` and `[history-row]` (E
  `checks/pop-in-commit.md: version 1.1.0 has no row` / `skills/brief/SKILL.md: version 2.3.2
  has no row`) and `tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]` (E
  `hint-printing functions outside a class table ...: checks.py:NEXT_JUDGE_HEAD`). A red test
  on master is fixed now (CLAUDE.md `#test-discipline` rule 8). Fix the sources, never the
  tests: the two VERSIONS rows, and `NEXT_JUDGE_HEAD`'s hint into its class table (or the
  ratchet's allowed set only if the table cannot hold it, with the reason). Write bug-680's row
  in the registry's `#new` table (full M8 columns; Family generated-config; introduced by
  `2eb6b3b2`; status `in fix`). Run the two files once at your committed sha (one lane start),
  then report.

limits: tool_calls=400 commits=15 lane_runs=5 active_min=220
- **A6 (2026-12-08, the lead; L370: `agent_limits.py` is yours this release, from bug-488).**
  Fix group G8, two bug fixes, one agent, no red run (the registry symptoms are the evidence);
  summary `workflow/implementation_summaries/fix-g8.md` declaring `kind: bug fix` for both. Work
  on a new branch **`fix-g8`** in your clone, from master (this amendment's commit); leave
  `fix-680` exactly as it is (it merges in the deploy step).
  1. **bug-548** (recurring, seen 3; fail-open, so fixed now): a `limits:` value of `0` is legal
     and means "none allowed" for that key (`lane_runs=0`: every lane start denied, as at the
     limit); a malformed value is said once, the key keeps what it had, and the agent's other
     rules and limits keep running: a bad limits line never disables the dispatch for the agent.
     Today's sighting: a later valid amendment line for the key did not clear the dispatch
     line's problem; say in the summary whether it should and why. Test through the entry point
     (the PreToolUse rules dispatch for an agent whose brief holds the line): `lane_runs=0`
     denies a lane start and the other rules still run; `lane_runs=x` reports the problem and
     the rules still run. Extend the limits test file; no new per-bug file.
  2. **bug-493** (a red repo guard, rule 8): `tests/test_memory_index.py::test_no_second_supersedes_mapper_in_src`
     reports `{'practices.py': 3}`. Read `practices.py`'s `rel: supersedes` / `amends` handling
     and `supersede.py` (bug-325's one mapping), then fold or allow-list with the reason written
     in the test; say which and why.
  Before the fix: `rmx-master memory search` on limits lines and the supersede guard, and a
  registry search of the `agent-limits` and `supersede` tags. One lane start for both test files
  at your committed sha (`LANE_GUARDS` default: the guards run); tally from the log; write each
  row's Fix, Status (`fixed <sha>`), Seen and Guard cells. Report.

limits: tool_calls=480 commits=19 lane_runs=11 active_min=260
- **Raise (2026-12-08, the lead, on chg-lc's request):** lane_runs 11 → 13. fix-g8-r2 at
  `1769baf4` waited for a mini slot past the 10-minute Bash cap and was killed with no log, yet
  counted. Run the remaining starts in the background (`run_in_background`) and poll inside
  your turn (bug-487); a guarded run takes ~14 min (L608).

limits: tool_calls=480 commits=19 lane_runs=13 active_min=260
- **A7 (2026-12-08, the lead; G9, your area):** bug-397 (seen 2), one bug fix, no red run,
  summary `workflow/implementation_summaries/fix-g9.md` (`kind: bug fix`), new branch `fix-g9`
  from master: `scripts/utilization.py` reads a slot busy only for a process that descends from a
  lane run or is a python/rmx process, never the slot user's idle macOS agents. One test through
  `utilization.py snapshot` on a real process tree. Earlier runs `LANE_GUARDS=0`, the final run
  the default (L609), in the background (bug-719). Status stays `open` on the branch. Report.

limits: tool_calls=560 commits=24 lane_runs=15 active_min=320
- **A8 (2026-12-08, the lead; clone-only; L610 cut 2): no `lane_runs` or `commits` limit.** A
  change, one agent, summary `workflow/implementation_summaries/chg-l610-limits.md`
  (`kind: change`), new branch `chg-l610-limits` from master (`ffa97476` or later). The limits
  hook enforces `tool_calls` and `active_min` only; a `lane_runs=` or `commits=` key in a brief
  is accepted and ignored with one said line (old briefs keep parsing). Census every reader and
  text first (`agent_limits.py`, the dispatcher, `utilization.py`'s limit lines and alerts, the
  brief skill's item 8 and its packaged template with its version, the ch-* overlays, the
  `limits:` line rule): each follows. Tests through the PreToolUse dispatch (a lane start and a
  commit past any old count are allowed; `tool_calls` and `active_min` still stop) and through
  `utilization.py snapshot`. Earlier runs `LANE_GUARDS=0`, the final run the default (L609), in
  the background. Report once, in your final message.

limits: tool_calls=700 commits=40 lane_runs=40 active_min=420
