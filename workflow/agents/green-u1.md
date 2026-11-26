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
