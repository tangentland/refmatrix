---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-29 (session 9080ba4d, which took the lead from 767af9df at ~02:40; 767af9df holds
every dev-tree merge and commit). Master holds the whole 0.88.0 batch: I1.c, I1.d, 31.1 R6, H1.c1, I1.e,
31.3 (`5a4dd13d`), V1 (`be32c1f3`) and bug-351 (`92386eaf`). Its full suite is running at
`902d4649`; the release commit (version bump) and the deploy follow. **0.87.0 is the deployed
build.** The previous handoff is archived as [[handoff-027-767af9df-086-deployed]].

rel: supersedes -> [[handoff-027-767af9df-086-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[orchestration]]
rel: depends-on -> [[velocity-2026-11-29]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning o the mod work`** (set 2026-11-26,
session 767af9df). Its scope is the POP queue up to row 17 (mod start), the B track's rows 4-16
and the A track's remaining I1 and H1 items included. It is done when every row before 17 in
[[plan-of-plans#queue]] is finished or ruled. Restore by re-issuing `/goal <that exact text>`.
{#active-goal-body}

**Position.**
- **The 0.88.0 release:**
  - The batch is merged. 31.3's second gate failed on a MacPorts-PATH test (bug-362, folded by
    the lead `dec72c34`: `-I -S`). V1 and bug-351 were merged master-first with V1's own
    `scripts/merge-master.sh`.
  - Findings ledger walk done (`902d4649`): i1c-r4-B1 and i1c-r4-S1 closed; 9 open, none
    BULLSHIT or GATE.
  - Gate legs at `902d4649`: dev-tree leg `gate-0880-devtree` 131 passed. Slot leg `full-0880`
    on rmxtest7 is run by the full-0880 subagent.
  - Next: compare its failures by E line with full-0870 (13 bug-297), bump both version files
    in the release commit (+ `workflow/releases.md`, POP), and deploy (release-deploy skill).
    Then compose this tree with `stacks.exclude [docker]` (h1c1-r1-S1), which closes i1d-r1-S2.
- **Master merges are held** until the release commit lands, so the full-suite sha stays the
  release.
- **Upstream GMD linter:** 31.4's D10 patch is landed in `~/claude_tools/gmd` as `3e6a8e73`
  (`--strict`, `session/recall-state`). The user pushes it.
- **Process:** L337 is in force. Lanes: mini first. Next ids are Q123 and bug-369 (bug-363 to
  bug-368 are allocated to the agents below).
{#position}

**Agents in flight** (each in its own clone; read its report, then continue):

| agent | type | work | clone / branch | base | artifact | brief |
|---|---|---|---|---|---|---|
| full-0880 | general-purpose (sonnet) | the 0.88.0 full suite, `LANE_GROUP=FULL` slot 7 | dev tree | `902d4649` | `workflow/review-output/full-0880.log` + E lines | prompt only (ORCHESTRATION `#full-suite`) |
| build-314 | general-purpose | 31.4 retire standing warnings (small) | `/Volumes/littlebig/refmatrix-build-314` / `task-31.4-retire-standing-warnings` | `be32c1f3` | head + summary; the lead's memory-file (D9) and MEMORY-RULES (D10) edits in its report | `workflow/agents/build-314.md` |
| build-row4 | general-purpose | 29.4d `FULL` runner mode + 23.0 rows + T0.7 AC-7.1/7.2/R7.8 (small) | `/Volumes/littlebig/refmatrix-build-row4` / `task-row4-t07-294d` | `be32c1f3` | head + summary with the leg S / leg D commands | `workflow/agents/build-row4.md` |
| fix-i1v | general-purpose | I1.v probe constants on (small, L284) | `/Volumes/littlebig/refmatrix-fix-i1v` / `task-I1.v-probe-constants-on` | `902d4649` | head + summary | `workflow/agents/fix-i1v.md` |
| bsd-m3 | ch-bsd | M3 / G32 confirm-lite over four 21.5 measurement files | `/Volumes/littlebig/refmatrix-bsd-m3` (read-only) | `0d49675c` | report as text; the lead persists it | `workflow/agents/bsd-m3.md` |

build-313, fix-v1 and fix-351 are done; their work is merged. {#agents}

## This session {#did}

- **Merged to master:**
  - **I1.d** `8af36fb0`, folding L303/L329/L331, with the R6 integration (L335).
  - **H1.c1** `8adbea7c`, folding L332/L334/L336. L336: overlay skills leave the preload/bind
    equality and are pinned to their role.
  - **I1.e** `98d4b9cc`, folding L323/L327.
  - All twelve findings they closed moved to `CLOSED.md` as upheld.
- **L337 (Q121 = a), the velocity rules.** The record showed 253 master commits in 3.5 days, only 8
  of them task merges ([[velocity-2026-11-29]]). The rules are in ORCHESTRATION
  (`#task-merge-on-go`, `#task-authority`, `#pop-truth`). Lane groups now come from a clone's
  name. POP row V1 holds the tooling.
- **The mini is back:**
  - `lane-mini.sh` is at parity with lane-local: bug-341, the per-clone cap, groups.
  - rg 16 is installed, `python3` is MacPorts 3.14, and MacPorts is first on the run's PATH.
  - Every lane account (local rmxtest1-7, mini 1-3) has `~/claude_tools/gmd`
    (`scripts/lane-gmd-sync.sh`). That took bug-297 from 13 failures to the 7 devtree-tier ones.
  - Mini runs before today all ran pytest on 3.14.10; only bare-`python3` subprocesses saw 3.9,
    and that changed no result.
- **No Homebrew python3:** lane-local's PATH drops Homebrew, and `~/.bash_profile` puts MacPorts
  first (Q122 = b; backup `~/.bash_profile.bak-2026-11-29`).
- **Bug rows:** bug-357 (U1 holdout flake, random session ids) and notes on bug-297 and bug-281.
  bug-281's no-rg branch is now unexercised on the mini.

## Next {#next}

1. **The 0.88.0 release.**
   - When full-0880 reports, compare by E line with full-0870.
   - Write the release commit: both version files, `workflow/releases.md`, the POP, and a body
     with the counts and the bsd-tally lines.
   - Deploy by the release-deploy checklist: status of the deploy tree, ff pull, daemon
     relaunch, version -v, relaunch-fleet, install-hooks --check, the stderr read, a live check.
   - Then compose this tree with `stacks.exclude [docker]` (h1c1-r1-S1, i1d-r1-S2).
2. **Merges after the release, each master-first via `merge-master.sh`, then the merge gate:**
   - build-314 (31.4), after the lead's D9 memory edits and D10 MEMORY-RULES lines from its
     report;
   - build-row4;
   - fix-i1v.
3. **Row 4's clean run** (R7.4 legs S and D) is the lead's. It runs at the first master sha
   after the 0.88.x deploy and install window, with build-row4's `FULL` runner mode merged
   (Q98 = a: load ≤ 8.0, so drain both groups).
4. **bsd-m3:** persist its report, and add OPEN rows if any. A clean G32 unblocks row 15 and
   25.2's R0.
5. **Then the queue:**
   - row 5: 31.1 R1-R5, then 31.6, then 5b (bug-185);
   - row 6: 29.1;
   - row 7: 29.5, alone;
   - group A: I1.g and I1.f (approved), then I1.i, I1.h, and H1.c2 to H1.g (specs owed, on
     Fable).

## Open {#open}

- **Not pushed:** master is ~700 commits ahead of `origin/main` (the user pushes).
- **OPEN.md:** i1d-r1-S2, h1c1-r1-S1, h1c1-r1-S2 and the older handed-off rows.
- E1 still owes python310, the rmxtest3 canary and the lock rebuild. The macOS updates on the mini
  are not applied.
- bug-322 (hub handshake after relaunch-fleet) recurs.

## Resume {#resume}

1. Read the compaction handoff file if one is named; `/recall-state`; this file;
   [[plan-of-plans#queue]].
2. `ListAgents`; for each `#agents` row: alive → wait; done → read its report or log yourself.
3. Lanes: the mini first (`scripts/lane-mini.sh`), then `scripts/lane-local.sh`. Never run the
   dev-venv `rmx` against a live store.
