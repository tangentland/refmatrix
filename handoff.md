---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-29 (session 9080ba4d). **0.88.0 is deployed; 0.89.0 is next.** The user cut the
pre-mod queue to six items and replaced the review ceremony with one process path (L351-L358).
The previous handoff is archived as [[handoff-027-767af9df-086-deployed]].

rel: supersedes -> [[handoff-027-767af9df-086-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[orchestration]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (re-set 2026-11-29,
session 9080ba4d). Restore by re-issuing `/goal <that exact text>`. {#active-goal-body}

**Scope, as cut by L355 (the user, "yes on all four"):** the six-line table at the top of
[[plan-of-plans#queue]]:
1. window 1 in ask mode (I1.c's 15 denies as `ask`);
2. H1.c2, then H1.c3;
3. I1.g's GREEN, then window 2 in ask mode;
4. 29.5, lean: the `cli.py` package move only;
5. row 16, the plan-24 revision, on the inputs that exist now;
6. mod start.

Everything else is post-mod ([[plan-of-plans#post-mod-l355]]). **Done when** items 1-5 are
merged, released and installed, and row 16's revision is approved. {#scope}

**How work runs now (L355-L358; ORCHESTRATION `#task-one-path`, `#pop-truth`):**
- One agent writes the test and the change, the test seen failing first; the lead reads the diff;
  the changed area's tests pass; merge. No RED/GREEN split, no mutation loop, no confirm pass, no
  replay gate, no pre-mod measurement row.
- ch-bsd runs once per release (beside its full suite) and once on a critical-path task (code
  inside a hook, store writes, release / deploy). A BULLSHIT on shipped behaviour holds the
  merge or release; everything else is a bug row.
- At most 3 rows in flight, release work excluded (L352).
- Rulings only for the user's decisions; the lead's reasons go in commit messages. The POP is one
  line per item.
- Window 1 and window 2 install in ask mode; after 7 days with zero wrongful blocks the user did
  not approve, one ruling promotes them to `deny` (L351).

{#how}

**Position.**
- **Merged since 0.88.0 (ship in 0.89.0):** I1.v `1ff42a00`; bug-380 `cea749f0` and bug-384
  `68a537fe` (the I1.c replay's over- and under-matches); 31.1 R1-R5 `e692cb81` (bug-244, 255,
  258, 382; its ch-bsd fold closed); the lean 29.5 spec, approved `4274f0ae`; ADR 0006 Accepted
  (Q124 = a); the 30.6 spec (Q123 = a, post-mod).
- **In flight:** fix-ask-mode (below), item 1's flip.
- **Next, in order:**
  1. fix-ask-mode reports → read the diff, merge (the hook-output tests are its verify).
  2. Release 0.89.0 (`release-deploy` skill): the bump, the OPEN.md walk, the full suite on
     `rmxtest7` from one subagent, and **one ch-bsd run over `7b121d3d..` the release commit**,
     in parallel. Deploy. Then window 1: back up `.claude/settings*.json`,
     `.claude/rmx-hooks.json`, `.git/hooks/post-*`; `rmx install-hooks --apply --instructions
     PreToolUse,PostToolUse,PreCompact,SessionStart,InstructionsLoaded`; `--check` clean. Start
     the 7-day ask-mode count.
  3. Then three rows at once: H1.c2 (group A, one agent; H1.c3's compiler change is a critical
     path), 29.5 lean (group B, one agent, its own full-suite baseline on `rmxtest7` after the
     release run), row 16 (P lane).
  4. After H1.c3: I1.g's GREEN on red-i1g's `d1d33de8` (one ch-bsd pass), then window 2.
- **No user decision is pending.** Open proposals from the user, to bring back later as
  questions: Q127 (the replay as a table-driven test), Q128 (ch-bsd on spec + RED before GREEN),
  Q129 (one RED/GREEN pair per code area). {#position}

**Agents in flight** (each in its own clone; read its report, then continue):

| agent | type | work | clone / branch | base | artifact | brief |
|---|---|---|---|---|---|---|
| fix-ask-mode | general-purpose | flip I1.c's 15 deny units to `ask` (L351), tests updated, entry-point ask cases; report whether `enforce-test-to-file.sh` is still emitted | `/Volumes/littlebig/refmatrix-fix-ask-mode` / `ask-mode-window1` | `5ebb5d5d` | head sha + notes | `workflow/agents/fix-ask-mode.md` |

Idle and done (their work is merged or parked): red-i1g (I1.g RED `d1d33de8`, waiting for item
3), spec-295, green-311, red-311, bsd-311, fix-replay2, replay-i1c2. Draft briefs for post-mod
work: `workflow/agents/build-291.md` (29.1), `workflow/agents/red-316.md` (31.6). {#agents}

## This session {#did}

- **I1.c replay closed:** second pass (not ready, P10-P13) → bug-380 → third pass (ready, L347)
  → bug-384 with P14/P15. Then the user ruled window 1 in ask mode with no further replay gate
  (L351).
- **31.1 R1-R5 built and merged:** GREEN `b667a6df`, ch-bsd r1 DIRTY (B1: an ingest-refused file
  silent on later syncs; G1: an untested watch echo), folded `cbda415e` + `f61fe7a1`,
  confirm-lite GO. The upstream lint got `a541248` (lead-applied patch); every lane slot is synced.
- **I1.g RED** done `d1d33de8` (21 RED for D1; AC-7's 3 s bound in its own file, L343/L344).
- **ADR 0006** written (767af9df's agent) and Accepted; **29.5** rewritten, then cut to the
  lean `cli.py` move (222 lines). The measurement behind the cut: the move closes 1 of 70 open
  bugs on the four modules; its value is velocity (~54% of past `cli.py` collisions freed).
- **The process reset (L351-L358):** window 1 in ask mode; a freeze and WIP ≤ 3; one process
  path; ch-bsd per release and per critical-path task; the POP at one line per item (124 KB →
  43 KB, the old queue table archived at [[finished-pop-rewrites#queue-2026-11-29]]).
- **Memory:** three new feedback memories (ask-mode first, one process path, the POP at one line
  per item).

## Open {#open}

- **Not pushed:** master is ~950 commits ahead of `origin/main` (the user pushes).
- **OPEN.md:** the nine older handed-off SKETCHY rows; none blocks 0.89.0.
- `coverage` is not installed in `.venv-eval` or the lane slots (only the dropped 29.5 phase 4
  needed it).
- The foreground `rmx watch` saw no event for a same-bytes same-mtime rewrite (bsd-311's
  confirm-lite, inconclusive, outside 31.1); not chased.

## Resume {#resume}

1. Read the compaction handoff file if one is named; `/recall-state`; this file;
   [[plan-of-plans#queue]].
2. `ListAgents`; for each `#agents` row: alive → wait; done → read its report or its log.
3. Follow `#position`'s next steps; keep to `#how`.

{#resume-body}
