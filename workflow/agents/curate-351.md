---
gmd: "0.1"
id: agent-brief-curate-351
title: "Brief: curate-351 (gmd-curator): plan-35's 35.1 trim and 35.2 rules in the instructions"
tags: [agent-brief, change, bookkeeping, plan-35]
metadata:
  node_type: brief
  created: 2026-12-06
---

# curate-351: trim the bookkeeping to current state {#root}

rel: implements -> [[plan-35-lean-bookkeeping#tasks]]

You are curate-351, `gmd-curator`. **Kind:** a change (docs and instructions; no `src/` logic):
plan-35's 35.1 and 35.2 (L523). The user: "the overhead is slowing us down and costing tokens".
{#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-curate-351`, branch `curate-351`, base master (the
  dispatch names the sha).
- **Read:** `workflow/plans/plan-35-lean-bookkeeping.md` (`#rules` 1-2 are the requirement); L523
  in `workflow/ledgers/rulings.md`; `workflow/plan-of-plans.md`'s own rules and `#queue`;
  `handoff.md`; `workflow/releases.md`.
- **35.1, the trim.** Every POP row's state cell becomes current state only: where it stands, the
  next step, and the refs that step needs (a sha, a brief, a spec), about 400 characters at most;
  history (what was done, by whom, earlier shas) is cut, since git and the ledgers hold it.
  Never drop an open item, a pending decision, a backup path still needed, or a next step. Keep
  the table, its columns, row ids and order: `handoff.py`, `context.py`, `brief.py`,
  `checks.py` and `scripts/pop-drift.py` parse it; read how each parses it first (`rg -n`) and
  keep every parse working. `handoff.md`'s position block and `releases.md`'s rows: link to the
  POP row instead of restating it (rule 2). Record the byte counts before and after for each file.
- **35.2, the rules.** Rules 1-2 as one short paragraph each in the POP's own rules section and in
  the `save-state` and `ch-handoff` command templates (`src/refmatrix/templates/commands/`);
  if a template is rendered into `.claude/commands/`, re-render it the way its header says, or
  name the step for the lead.
- **Run:** `./scripts/lint-gmd.sh` (exit 0, zero warnings); the tests that read the POP or the two
  templates (`rg -l` for them), once, on a lane at your committed sha (`scripts/lane-mini.sh`,
  else `scripts/lane-local.sh`).
- **Artifact:** commits; `workflow/implementation_summaries/curate-351.md` (kind: change; byte
  counts; each reader and how its parse was kept; anything cut that you were unsure of, listed).
  Report as text, with a one-page summary.
- **Hard rules:** read-only against every live store; no `rmx` write verb; never export
  `REFMATRIX_ROOT`; no filesystem search from `/`.
- **Orient first:** a memory recall on the POP's rules and save-state; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=300 commits=10 lane_runs=3 active_min=90

## Amendments {#amendments}
