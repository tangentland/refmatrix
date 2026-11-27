---
gmd: "0.1"
id: agent-brief-green-u1
title: "GREEN brief: task-U1 use observations; the lead's rulings on RED's traps"
tags: [agent-brief, green, u1, observations]
metadata:
  node_type: brief
  created: 2026-11-26
---

# GREEN: U1 use observations {#root}

rel: implements -> [[task-U1-use-observations]]
rel: depends-on -> [[agent-brief-red-wave-1126]]

You are the GREEN implementer for [[task-U1-use-observations]]. Read the spec, then RED's tests
at `97f872cd` and RED's notes `workflow/review-output/task-U1-red-notes.md` (`#e-table`,
`#traps`, `#mutations`), both in the clone. Change `src/` so that RED's 40 failing tests pass.
Write no tests, and edit none of RED's. If a test looks wrong, stop and report it, with the
reason. {#role}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-green-u1` (cloned from RED's; never write in `refmatrix-red-u1`), branch
  `task-U1-use-observations` at `edc3638d`. Work on top of it, and commit at natural points.
  Never push.
- **Rules:** every live store is read-only to you; use `scripts/rmx-master` read verbs. Never
  `find /`. Never export `REFMATRIX_ROOT`.
- **Tests:** only `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh` (six slots), on
  a committed sha, with a deadline on every wait.
- **bug-297:** `test_gmd_lint_requires_version` fails on every lane slot for environmental
  reasons. Compare its E lines against master.

{#where-body}

## Lead rulings on RED's traps (binding) {#rulings}

- **T1:** accepted. Delivered rows carry `delivered`/`holdout-v1@<rate:g>`, held-out rows carry
  `held-out`, and retrieved rows keep `fixed`/`fixed-v0`.
- **T2:** accepted. `mode` is a dict of the 7 buckets. Every ring event counts toward the
  20-event window, inputs included: one definition, no special case.
- **T3, T4:** accepted as RED wrote them.
- **T5:** accepted. The generated scan-prompt command sends its stderr to `/dev/null`, so D7's
  line is never seen there. Count the skip on that call's `query.log` row as well, so the
  report can say it.
- **T6, T7, T8:** accepted (the third AC-5 case; `use_observations.held_out(root, session,
  (name, kind, scope), rate)`; `rmx telemetry --use --format json` with `rows`,
  `unparseable`, `log_bytes`, `growth_7d_bytes`).
- **T9:** accepted. The generic `cli.log` row every `rmx` command writes is allowed under
  AC-10's "no file changed".
- **T10, T11, T12:** accepted as RED wrote them.
- **T14:** SessionStart rows carry `session: null`. The report counts them as unclassed with
  the reason `no session`. They are never dropped silently and never guessed.

{#rulings-body}

## Verify, mutations, summary {#verify}

1. **Verify set:**
   - RED's 4 files;
   - every test file that imports a module you change (list them by grep);
   - the nine repo guards;
   - `./scripts/lint-gmd.sh`, at 0 errors.
2. **Mutations:** RED's M1-M15, M4b and X1-X11, each applied alone to your `src/` change. Each
   must FAIL its named test, not hang. Restore with `git checkout` in its own command, and
   clear `__pycache__` after the batch.
3. **Real run:** a sandbox project, the real hooks, one session at rate 1 and one at rate 0.
   Paste the `rmx telemetry --use` output and a held-out row.
4. **Summary:** write `workflow/implementation_summaries/task-U1-use-observations.md` (GMD):
   the changes, the lanes, the mutation table, the real run, the self-audit. Report the shas
   and counts to the lead as text.

{#verify-body}

## The U1 fold (L291, L293) {#fold}

Added 2026-11-26 15:44. ch-bsd's r1 ([[bsd-u1-r1-7d40e30c]]) found 4 BULLSHIT, 5 GATE and 3
SKETCHY. L291 folds them all into one RED-then-GREEN fold before the rate is set. red-u1's
RED is `red-u1-fold` at `2168cec7`, cut from your `7d40e30c`: 8 failing for their named reasons,
89 passing (lane log `u1-fold-final`). Fetch it from `/Volumes/littlebig/refmatrix-red-u1` and
build on top of it. Time box: 60 minutes from 15:44. {#fold-what}

**What to build (L291):**
1. B1: choose the arm by file, hashed on `path` when the item has one. A held-out path withholds
   every span carrying it, a path-bearing concept included. A concept with a path is classed by
   its path.
2. B2: an earlier `held_out` row of the same key in the same context counts as `already-held`.
3. B3: compare the cue with the concept id of the item's name, recorded at write time.
4. B4: the used-lookup also matches the session's `held_out` rows (`ref_query_id` names the
   held_out row). The agent-usage fold keeps them out.
5. S1: scope=global items are never held out.
6. S2: every context boundary in a session comes from the ring's compaction events (SessionStart
   `compact`). The newest marker is only the fallback.
7. S3 + G4: the cue wait takes `min(RMX_CUE_LOOKUP_TIMEOUT_S, left())` on both legs. A failed or
   timed-out lookup is counted as `cue_error` on the `query.log` row.
8. M1: scan footers are recomputed after a withhold. M2: `_echo_pack`'s length mismatch is
   counted and said.

{#fold-build}

**L293, the rulings on red-u1's traps (binding):**
1. The knob is `RMX_CUE_LOOKUP_TIMEOUT_S`.
2. B3's and B4's own sessions, K and L, stand.
3. G2: under S1 the global events-file appendability check can never be reached. Delete it along
   with S1. S1's case stands for G2.
4. G3: name the render whose withheld cut overlaps an item that stays, and send it to the lead.
   If there is one, red-u1 writes its case. If none exists, the overlap guard cannot fire:
   delete it (CLAUDE.md `#no-mocks`) and say so in your summary.
5. S3's replica leg is built like the daemon leg, `reply(min(RMX_CUE_LOOKUP_TIMEOUT_S, left()))`.
   Only the daemon leg has a test, because no real state routes a slow lookup to the replica.
6. M1 and M2 have no RED case. Fold them yourself, and the lead checks the diff.

{#fold-rulings}

**Done when:**
- the 8 RED cases pass on your final sha;
- mutants on the fold's `src/` change each fail a test (B1-B4, S1, S2, the cue knob), with logs;
- the U1 verify set (the 4 U1 files plus every importer of a changed module) passes on the final
  sha, with bug-297's E lines compared against master;
- you return a summary as text, holding the sha, the logs, the mutant table and the G3 answer.

A confirm-lite follows. {#fold-done}
