---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-29 (session 9080ba4d, which took the lead from 767af9df at about 02:40; 767af9df
holds every dev-tree merge and commit). **0.88.0 is released (`7b121d3d`) and deployed.** After it,
master gained row 4's build half, SC, 31.4 and this tree's composition. The previous handoff is
archived as [[handoff-027-767af9df-086-deployed]].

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
- **0.88.0 is deployed.** The daemons and the hub run 0.88.0. This repo's hooks are in sync. The
  six fleet repos show hook drift until their H1.f window. The re-derive (`reingest --force`)
  waits for row 11's single forced reingest (Q40). Backups are in
  `/Volumes/littlebig/refmatrix-backup-0880-*`.
- **Merged since the release:**
  - row 4's build half (29.4d `FULL` runner mode; `fdfb67be`; bug-377 folded);
  - SC, the S0b scorer (`1a814f49`);
  - 31.4, the strict gate (`59cad657`). The lead applied D9 to the memory dir and wrote the two
    `MEMORY-RULES.md` lines; every lane slot's gmd mirror is at upstream `3e6a8e73`.
  - **This tree is composed** (`21368f52`: `stacks.exclude [docker]`, `--roster all`), which
    closed i1d-r1-S2 and h1c1-r1-S1.
- **Done on the M lane:**
  - M3 / G32 (no blockers; bug-371);
  - M2 (L339 adopts R-220f; bug-372, bug-373).
- **Specs:** I1.i and H1.d are approved by L338, the lead deciding on the user's pattern.
- **Install window 1** (`install-hooks --apply --instructions …` in this tree) is the user's
  go. It waits on replay-i1c2's verdict. Row 4's clean run waits on window 1.
- **Next ids:** Q123, bug-378. bug-375 and bug-376 are red-311's.
{#position}

**Agents in flight** (each in its own clone; read its report, then continue):

| agent | type | work | clone / branch | base | artifact | brief |
|---|---|---|---|---|---|---|
| fix-i1v | general-purpose | I1.v probe constants on (small, L284) | `/Volumes/littlebig/refmatrix-fix-i1v` / `task-I1.v-probe-constants-on` | `902d4649` | head + summary | `workflow/agents/fix-i1v.md` |
| red-311 | ch-test-engineer | 31.1 R1-R5 RED (large) | `/Volumes/littlebig/refmatrix-red-311` / `task-31.1-type-refusal-red` | `59cad657` | tests + `311-red-notes.md` | `workflow/agents/red-311.md` |
| replay-i1c2 | general-purpose | I1.c's second replay before window 1 (M lane) | `/Volumes/littlebig/refmatrix-replay-i1c2` / `replay-i1c2` | `213746e0` | `instruction-replay.md` `#second-pass` + verdict | `workflow/agents/replay-i1c2.md` |

build-313, fix-v1, fix-351, build-314, build-row4, build-sc, bsd-m3, probe-m2, spec-i1i-h1d and full-0880 are done; their work is merged or persisted. {#agents}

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

1. **replay-i1c2's verdict.** If it reads ready, put window 1 to the user (Q123). After the go,
   apply it in this tree, then run row 4's clean run: leg S is `LANE_GROUP=FULL
   LANE_RUNNER=ptest scripts/lane-local.sh … --tier all`; leg D is the dev-tree devtree tier under
   `lockf`. Keep the load at or below 8 (Q98 = a).
2. **fix-i1v:** merge it master-first via `merge-master.sh`, then the gate. Then I1.g's RED and
   GREEN, one instruction-chain task at a time.
3. **red-311 → green-311 (31.1 R1-R5).** Then 31.6 and 5b. 31.1's upstream lint patch is the
   lead's to land.
4. **Then:** row 6 (29.1) after row 4, row 7 (29.5, alone); I1.f and I1.i in group A; H1.c2.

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
