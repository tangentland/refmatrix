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
- **A3 (2026-12-08, the lead): build bug-635's class guard now (L599: its second sighting is
  bug-680's VERSIONS half),** on `fix-680`: a commit check (`checks.py`, beside the others,
  within the commit check's time budget) that fails a commit or merge changing a packaged
  template (`src/refmatrix/templates/`) whose version has no `VERSIONS.json` row, judged with
  `scripts/template-versions.py`'s own check (one function, never a copy), naming each template
  and its version and the command that appends the row. Your test (L448): through `rmx rules
  check` on a throwaway repo, a template bumped without its row fails, with its row passes, an
  unchanged template is not judged; a must-fail case proves the check can fail. Note in bug-635
  and bug-680's rows that the guard is this check. Run its file once at your committed sha (your
  last lane start), then report: one ch-bsd changeset review then covers fix-680 and the guard.

limits: tool_calls=480 commits=18 lane_runs=6 active_min=260
