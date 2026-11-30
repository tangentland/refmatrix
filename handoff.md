---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-29, saved 23:3x PST (session 9080ba4d, before a user restart). **0.89.1 is
deployed; window 1 is installed in ask mode.** H1.c2 waits on one confirm; agent-defs (row 4b) is
built and waits for H1.c2's merge. The previous handoff is archived as
[[handoff-027-767af9df-086-deployed]].

rel: supersedes -> [[handoff-027-767af9df-086-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[orchestration]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (re-set 2026-11-29,
session 9080ba4d). Restore by re-issuing `/goal <that exact text>`. {#active-goal-body}

**Scope, as cut by L355 (the user, "yes on all four"):** the queue at the top of
[[plan-of-plans#queue]]:
1. window 1 in ask mode (I1.c's 15 denies as `ask`);
2. H1.c2, then H1.c3;
3. I1.g's GREEN, then window 2 in ask mode;
4. 29.5, lean: the `cli.py` package move only (4b, the builder and runner agent definitions,
   comes first, L363);
5. row 16, the plan-24 revision, on the inputs that exist now;
6. mod start.

Everything else is post-mod ([[plan-of-plans#post-mod-l355]]). **Done when** items 1-5 are
merged, released and installed, and row 16's revision is approved. {#scope}

**How work runs now (L355-L358, L362, L363; ORCHESTRATION `#task-one-path`, `#pop-truth`):**
- One agent writes the test and the change, the test seen failing first; the lead reads the diff;
  the changed area's tests pass; merge. No RED/GREEN split, no mutation loop, no confirm pass, no
  replay gate, no pre-mod measurement row.
- ch-bsd runs once per release (beside its full suite) and once on a critical-path task (code
  inside a hook, store writes, release / deploy). A BULLSHIT on shipped behaviour holds the
  merge or release and gets one confirm by probe; everything else is a bug row.
- At most 3 rows in flight, release work excluded (L352).
- Agent type and effort by role (L362): ch-bsd xhigh; `ch-builder` xhigh for `src/` (from H1.c3
  on, L363); ch-architect on Fable high; `ch-runner` medium; never `general-purpose` for rmx
  work once the builder and runner exist.
- Rulings only for the user's decisions; the lead's reasons go in commit messages. The POP is one
  line per item.
- Window 1 and window 2 install in ask mode; after 7 days with zero wrongful blocks the user did
  not approve, one ruling promotes them to `deny` (L351).

{#how}

**Position.**
- **Done:** row 1 (window 1 installed on 0.89.1 `7c45d897`, the 7-day count to 2026-12-07);
  row 5 (plan-24 and its ten specs approved, L365; Q140 = `mcp__rmx__<verb>`, L364).
- **Row 2, H1.c2:** built `cf013d9a`; r1's B1/B2 (bug-391/392) fixed in the fold `ad9d1675` and
  upheld by bsd-h1c2's confirm, which found B3 (OPEN `h1c2-c-B3`). B3's RED `8c5fea6f`, fix
  `123b9f66` (each user-level `--check` hint names the route of its project kind). Head
  `5a68dac9`, paused clean: focused runs green (`h1c2-b3-iu-9fdfe033` 410 passed; the 5
  failures of `h1c2-b3-focused-123b9f66` were the intended 1.0.1 bumps of five units master's
  0.89.1 edited at 1.0.0, accepted by the lead).
- **Row 4b, agent-defs:** built `ccc8b9f1`, folded `de6b763f` (the packaged brief item neutral,
  L362's table in PROJECT_PROFILE `#agents`, the project-specifics guard reads packaged skills);
  verify green (1287 passed, 1 skipped); the lead read the diff. Waits for H1.c2's merge.
- **Next, in order:**
  0. **bug-398's 18 red tests first** (POP row 1b, L366): the merge of `123a3704` lowered
     `MAX_LINE_CHARS` to 150 before its verify run ended (the user's call). `bug398-verify`
     (log in `/Volumes/littlebig/refmatrix-bug398/workflow/review-output/`): 9 failed, 11 errors;
     18 are fixtures sized for the 200 cap (`test_bug199_r2_remedy`, `test_bug199_repair_rewrites_index`
     "precondition: the line has room"; `test_memory_index_layout` cut-link lines;
     `test_memory_index_char_budget::test_char_budget_cuts_gists_first...` "the fixture must fit
     whole at first"; `test_r3_one_parser...`); the 2 `test_gmd_lint_requires_version` failures are
     bug-155's clone-only gate, same E at `332d3227`. Fix each fixture (check none is a real
     regression), re-run the 11 memory_index importers + the nine guards, commit on master.
  1. bsd-h1c2 (re-dispatch from its brief's `#resume-point`): the one confirm of B3 on
     `5a68dac9`.
  2. On GO: build-h1c2 (re-dispatch from its brief's `#resume-point`) runs the verify set on the
     head; read its logs yourself after their expected duration (agent lane notices did not
     arrive twice this session). Then merge H1.c2 `--no-ff`; close h1c2-r1-B1, -B2, -c-B3 (and
     S1, S3 if done) in OPEN.md with the merge sha; bug-391..394 fixed; POP row 2.
  3. agent-defs (re-dispatch from its brief's `#resume-point`): merge master, VERSIONS rows, one
     verify run. The lead merges it with the census lines (ORCHESTRATION `#task-one-path`,
     `#task-small`, `#full-suite`; CLAUDE.md `#agent-skill-workflow`;
     `scripts/agent-isolated.sh` `--agent ch-builder`, the flag exists).
  4. **A session restart after agent-defs merges** so `ch-builder` / `ch-runner` load (agent
     definitions load at session start: bsd-0890 ran the pre-r4 ch-bsd text). Check that they
     appear in the Agent tool's list. The restart now does not load them: they are not on master.
  5. Then H1.c3 (ch-builder), 29.5 (ch-builder, group B, its own full-suite baseline on
     `rmxtest7`, `cli.py` is 29.5's alone) and, after H1.c3, I1.g's GREEN on `d1d33de8` (one
     ch-bsd pass), then window 2.
- **No user decision is pending.** Open proposals from the user, to bring back later as
  questions: Q127 (the replay as a table-driven test), Q128 (ch-bsd on spec + RED before GREEN),
  Q129 (one RED/GREEN pair per code area). {#position}

**Agents at save time** (in-process; the restart ends them; re-dispatch each from its brief, whose
`#amendments` hold every message sent after dispatch and whose `#resume-point` says where it
stood):

| agent | type | work | clone / branch | base | at save time | brief |
|---|---|---|---|---|---|---|
| build-h1c2 | general-purpose (L363: ch-builder from H1.c3 on) | H1.c2 + its folds; B3's fix | `/Volumes/littlebig/refmatrix-h1c2` / `task-H1.c2-replace-safely` | `2d1af3cd` era master, merged to `4ffa77b6` | paused clean at `5a68dac9`; reported | `workflow/agents/build-h1c2.md` |
| bsd-h1c2 | ch-bsd | H1.c2's critical-path pass; one confirm of B3 left | `/Volumes/littlebig/refmatrix-bsd-h1c2` / `bsd-h1c2` | `cf013d9a` | standing by | `workflow/agents/bsd-h1c2.md` |
| agent-defs | general-purpose | row 4b: ch-builder, ch-runner, ch-bsd xhigh, brief item 8 | `/Volumes/littlebig/refmatrix-agent-defs` / `task-agent-defs-builder-runner` | `b25d8c15` | head `de6b763f`; waits for H1.c2 | `workflow/agents/agent-defs.md` |

Idle and done (their work is merged or parked): red-i1g (I1.g RED `d1d33de8`, waiting for item
3), spec-295, green-311, red-311, bsd-311, fix-ask-mode, bsd-pass-r4, full-0890, bsd-0890,
fix-0890-b1, plan-24-rev. Lane registrations: `scripts/lane-groups.conf` (only build-h1c2 has a
box). {#agents}

## This session {#did}

- **The process reset (L351-L358):** window 1 in ask mode; WIP ≤ 3; one process path; ch-bsd per
  release and per critical-path task; the POP at one line per item.
- **31.1 R1-R5** merged; **I1.g RED** `d1d33de8`; **ADR 0006** Accepted; **29.5** cut to the lean
  `cli.py` move and approved.
- **Release 0.89.0** (full suite on `rmxtest7`; ch-bsd r4's first release pass, DIRTY with B1 =
  bug-388), then **0.89.1** with B1's class fix (L360), bug-389 and S3's text; deployed; window 1
  installed (`18d3ae80`).
- **Plan-24** revised to L361 and approved with its ten specs (L364, L365).
- **Effort by role and no general-purpose (L362, L363)**; row 4b built.
- **H1.c2:** two ch-bsd rounds (B1/B2, then B3), each fixed by its builder.
- **Bugs logged late:** bug-396 (a window-1 ask from a background subagent stalls it until the
  user answers; build-h1c2 waited 4.5 h) and bug-397 (`utilization.py` reads every slot busy).

## Open {#open}

- **Not pushed:** master is ~1,060 commits ahead of `origin/main` (the user pushes).
- **OPEN.md:** h1c2-r1-B1/B2 and h1c2-c-B3 close at H1.c2's merge; 0890-r1-S1 (subagent asks;
  bug-396 is its first real case), 0890-r1-S4 (bug-390) before window 1's day 7; the older
  handed-off SKETCHY rows.
- The utilization watch alerts at the first stale box; clear a box when its agent ends.

## Resume {#resume}

1. Read the compaction handoff file if one is named; `/recall-state`; this file;
   [[plan-of-plans#queue]].
2. `ListAgents`: after a restart none of the `#agents` rows is alive. For each, check its clone
   (`git log`, `git status`, its `workflow/review-output/` logs) against the brief's
   `#resume-point`, then re-dispatch from the brief file.
3. Follow `#position`'s next steps; keep to `#how`.

{#resume-body}
