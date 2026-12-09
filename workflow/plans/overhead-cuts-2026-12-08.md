---
gmd: "0.1"
id: overhead-cuts-2026-12-08
title: "Workflow overhead cuts proposed 2026-12-08 (the user: \"we need to reduce the workflow overhead\")"
tags: [process, overhead, proposal]
metadata:
  node_type: proposal
  created: 2026-12-08
---

# Workflow overhead cuts, 2026-12-08 {#root}

The user, 2026-12-08: "we need to reduce the workflow overhead". The measure is one day of the
0.94.0 build (session 67d35b17, master's first-parent log since 2026-12-08 00:00). **Adopted
whole by the user, 2026-12-08 ("do all of them"): L610.** {#ask}

rel: amends -> [[process-v2]]
rel: related-to -> [[plan-35-lean-bookkeeping]]

## What one day cost {#measure}

- 172 lead commits on master. 20 were merges, and 16 of those brought `src/` changes. The rest:
  32 brief or amendment commits, 25 POP-row edits, 22 registry-row commits, 17 limit raises, and
  7 ch-bsd report persists.
- `src/`: +4,836 / -1,031 lines. `workflow/`, `tests/` and `.claude/`: +30,267 / -618 (35.3's
  267-record migration is part of it).
- Each ch-bsd BULLSHIT round ran three agents in series (RED, GREEN, the ch-bsd confirm). Today
  that was bug-634, 34.2, 26.5 and G11a.
- Five agents stopped at a run limit and asked for a raise (chg-sw, chg-lc, red-265 twice, and
  arch-cf2a by bug-548). Each raise was a lead turn, a commit on master, a copy and commit in the
  clone, a parse check and a message.
- Every amendment was written twice: on master, then copied into the clone.
- Each report reached the lead twice: by SendMessage and again in the idle notification.

{#measure-body}

## The cuts {#cuts}

1. **A ch-bsd BULLSHIT round is one agent** (amends L415's "a major finding runs RED and
   GREEN"). ch-bsd's probe is the seen-failing evidence. The area's owner writes the test from
   it, sees the test fail, fixes the code and runs it once. ch-bsd's confirm stays for shared
   code. RED and GREEN stay separate for a feature's first build and a class fix. This saves one
   agent and one handoff per round. {#cut-one-agent-round}
2. **No `lane_runs` or `commits` limit; `tool_calls` and `active_min` stay**, with the
   utilization watch as the check. Today's raises were all on those two limits. {#cut-limits}
3. **Amendments go to the clone only.** The lead commits an amendment to the agent's brief in its
   clone (the hook reads it there), and master gets it at the merge. That is one commit, not
   three. {#cut-amend-once}
4. **Agents report once,** in their final message (the idle notification carries it), not also
   by SendMessage. A mid-task ask or block still goes by SendMessage. {#cut-report-once}
5. **The POP changes at merges and releases only,** not at each dispatch. Who is running what
   is in the launch ledger and ListAgents. `pop-in-commit` already asks for the merge update.
   {#cut-pop-at-merge}
6. **MEH stays in the ch-bsd report.** It gets no registry row until a second sighting; the
   pre-logging search covers `workflow/bullshit/`. SKETCHY rows stay. Today that was 14 MEH
   rows. {#cut-meh-in-report}
7. **The impressions window is folded once per release,** not on each report that crosses the
   cap. The cap goes to 80 lines between releases. Today that was two folds, each a new memory
   file plus anchor rows. {#cut-fold-at-release}

{#cuts-body}

## Kept {#kept}

These stay: the seen-failing check, RED and GREEN for a feature's first build, ch-bsd at
releases, at plan completion and on shared code, L609's guarded final run, the registry rows for
BULLSHIT, GATE and SKETCHY, and the lead's read of every diff before a merge. {#kept-body}
