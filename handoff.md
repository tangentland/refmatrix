---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-29 (session 767af9df). Master holds I1.c, I1.d, 31.1 R6, H1.c1 and I1.e. That is the
0.88.0 batch, not yet released: 31.3 and bug-351 join it first, then one full suite, the release
and the deploy. **0.87.0 is the deployed build.** The previous handoff is archived as
[[handoff-027-767af9df-086-deployed]].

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
- **The 0.88.0 batch:**
  - I1.c, I1.d, R6, H1.c1 (`8adbea7c`) and I1.e (`98d4b9cc`) are merged; each passed its merge
    gate (1,026 and 1,072 passed).
  - 31.3 is built (`b692f93f`). Its gate on master failed once: I1.e's `_install_gmd_lint` builds
    the gate tree by hand. The merge is aborted, and build-313 is converting it.
  - bug-351 is built (`4b45b47c`, M1-M4 killed). It needs master merged in.
- **Rows 4-16:** aligned and their amendments merged; none is started. Row 5's 31.3 is the first.
- **Process:** L337 (Q121 = a) is in force: merge on GO, no confirm after a fold, one task per
  shared file set, standing agent authority ([[velocity-2026-11-29]]).
- **Lanes:** the mini is back (2 slots), and both lanes run with MacPorts first. Q122 = b set your
  shell the same way; restart Claude Code to pick it up.
- **No user decision is pending** (next id Q123).
{#position}

**Agents in flight** (each in its own clone; read its report, then continue):

| agent | type | work | clone / branch | base | artifact | brief |
|---|---|---|---|---|---|---|
| build-313 | general-purpose | 31.3: merge master `f9974736`, convert I1.e's `_install_gmd_lint` to `tests/gmd_gate_tree.py` (the ledger step included), mini verify | `/Volumes/littlebig/refmatrix-build-313` / `task-31.3-ledger-anchor-guard` | `09f8ff2b` (+ master `f9974736`) | a new head + tally | `workflow/agents/build-313.md` + lead message 2026-11-29 ~02:22 |
| fix-v1 | general-purpose | V1: `scripts/merge-master.sh` (regenerate the instruction artifacts at merge) + the bsd-pass action column (L337) | `/Volumes/littlebig/refmatrix-fix-v1` / `task-V1-velocity-tooling` | `002768f9` | head `0cb52923`; verify on the mini running | `workflow/agents/fix-v1.md` |
| fix-351 | general-purpose | bug-351 (deny over-match): done, M1-M4 killed; idle | `/Volumes/littlebig/refmatrix-fix-351` / `bug-351-deny-overmatch` | `8485195d` | `4b45b47c` | `workflow/agents/fix-351.md` |

green-h1c1, red-h1c1 and green-i1e are done: their work is merged. {#agents}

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

1. When build-313 reports, re-run `scripts/ptest.sh --merge-gate` on the 31.3 merge. Then commit
   it with the bug-242 and bug-344 rows (closed by 31.3) and a new bug-362: M11's kill relies on
   the system `python3` lacking pyroaring; the test should use `-S` or a stripped interpreter.
2. bug-351: fix-351 merges master into its branch and re-verifies. The lead then reads the diff
   and merges.
3. V1: read fix-v1's report and diff, then merge.
4. The 0.88.0 release: one full suite on merged master (`LANE_GROUP=FULL`, slot 7, one direct
   subagent), the `release-deploy` skill, the deploy, then compose this tree with `stacks.exclude
   [docker]` first (h1c1-r1-S1). That closes i1d-r1-S2.
5. Rows 4-16 under L337: pair row 4 (T0.7 + 29.4d) with row 5's next item (31.4), never two
   tasks on one file set.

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
