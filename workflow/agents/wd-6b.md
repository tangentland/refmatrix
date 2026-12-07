---
gmd: "0.1"
id: agent-brief-wd-6b
title: "Brief: wd-6b (ch-builder): L577's withdraw pass over 0.94.0's bug rows in 6b's approved table"
tags: [agent-brief, ch-builder, triage, registry, l577]
metadata:
  node_type: brief
  created: 2026-12-07
---

# wd-6b: withdraw before fix {#root}

rel: depends-on -> [[ledger-rulings#rulings]]
rel: depends-on -> [[6b-triage#fix-groups]]

**Kind of work:** a change: a registry triage under L577, read-only; no code, no tests, no
lane run. **Where:** clone `/Volumes/littlebig/refmatrix-wd-6b`, branch `wd-6b`, base
`0f8b45a0`. You are `ch-builder`, a named teammate, so your preloaded skills did not load
(bug-642). Read `.claude/skills/self-audit/SKILL.md` and `.claude/skills/ch-builder-local/SKILL.md`
first; `dispatch-red-green`, `mutation-loop` and `lane-verify` do not apply to this task. {#lead}

## The ruling {#ruling}

L577 (the user, 2026-12-07): "the instructions for any bug work are if the bug can be plausibly
dropped it should be strongly considered". A row is **withdrawn** when it can plausibly go: the
code it names is gone, or a scheduled task is about to replace it; it duplicates a row, or
another row or plan covers it; it is cosmetic or a wording nit with no live consequence; it was
never reproduced and nothing shows it; or the fix costs more than it saves. **Not for cost
alone** on a memory path, a live store's integrity, or a gate that cannot fail. Read L577 in
`workflow/ledgers/rulings.md` and `.claude/rules/bug-registry.md`. {#ruling-body}

## Scope: a frozen list {#scope}

Only 0.94.0's rows and the mop-up, from `workflow/plans/6b-triage.md` at the base:
- every row of `#fg-table` (G1 to G23) and `#add-groups` (G24a, G24b, G25; G25 names audit
  items, not rows: judge each item);
- every row placed `MOP 0.99.x` in `#residue` (14 rows).

Freeze that list in your first commit, as the table's first column. Rows routed to later
releases or folded into plans are out of scope: they are screened when their release takes
them. {#scope-body}

## Per row {#per-row}

- Read its registry row and detail, then check its claim at the base: the file and line still
  there, a later row or a plan task that covers it, a live instance. Use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` (`context`, `query`, `where`) and
  the clone's files. **One pass, at most 4 tool calls a row**, no research beyond the row's own
  claim.
- Verdict **WITHDRAW**, with one L577 ground and its evidence (a `path:line` gone at the base,
  the covering row or plan anchor, what was searched for a live instance, the cost against what
  it saves) and the reopen condition. Or **KEEP**, with its one reason (a live consequence, a
  memory path, store integrity, a gate).
- When unsure, KEEP and say so: the lead decides the close calls. Never withdraw a `recurring`
  row.
- Per group: whether the group stands once its withdrawn rows leave (a group left with one row
  may join a neighbour in the same owner area). {#per-row-body}

## Artifact and rules {#artifact}

- `workflow/plans/6b-withdraw-pass.md`, GMD 0.1 (frontmatter with `gmd`, `id:
  6b-withdraw-pass`, `title`, `tags`; an anchor on every heading). It holds one table: row,
  group, verdict, ground, evidence, reopen-if. Then counts by verdict and ground, the groups
  that change, and the close calls named for the lead. Commit it on `wd-6b`, and run
  `./scripts/lint-gmd.sh` to exit 0. **Do not edit `workflow/bug_registry.md`:** the lead
  applies the withdrawals.
- **Orient first:** run a memory recall on "withdraw a bug" and "proportionate process" and name
  what you found.
- **Hard rules:** read-only against every live store; never export `REFMATRIX_ROOT`; no
  filesystem search from `/`; no `rmx sync`, `ingest`, `daemon` or `hub`.
- **Ask** the lead by SendMessage where L577 and a row's facts leave the call open on more than
  a handful of rows (one question, the options, your pick). Otherwise KEEP and name the row.
- **Report:** your final message as text, and the same by SendMessage: the sha, the counts, the
  group changes, the close calls. Self-audit: SA-1 (each WITHDRAW checked at the base, not from
  the row's text alone) and SA-8 (each withdrawal's reopen condition names its observable).
- **Time box:** 150 minutes. Near a limit, ask the lead for a raise with what is done, what is
  left, the amount and the reason.

limits: tool_calls=450 commits=3 lane_runs=1 active_min=150

## Amendments {#amendments}

- **A1 (2026-12-07, the lead, on c2d90004):** the pass is approved as written: the 46
  WITHDRAW, the 4 FIXED, the 50 KEEP (203, 226, 595 and 342 stay KEEP), and the group changes.
  Apply it on `wd-6b`: (1) in `workflow/bug_registry.md`, each WITHDRAW row's Status becomes
  `withdrawn: <ground>; reopen if <your reopen-if> (L577, 6b-withdraw-pass)`, and each FIXED row
  `fixed` with its sha in the Fix cell, in whichever row form the row has; then
  `scripts/bug-registry-tidy.py` to fold them into `#archived`, its counts in the commit body;
  (2) in `workflow/plans/6b-triage.md`, `#fg-table` and `#add-groups` take the group changes
  (dissolved groups struck with a pointer to the pass, moves, shrinks), and `#counts` gains a
  line for the withdraw pass. Lint to exit 0, commit, report the sha. Edit no other file.

limits: tool_calls=450 commits=6 lane_runs=1 active_min=150

- **A2 (ask: gap; A1 against `scripts/bug-registry-tidy.py`) → (a):** the tidy script learns
  `withdrawn`: in `CANON` and in the archive set beside `fixed` and `closed`. A1's files widen to
  that script and its existing test file, if there is one: add one case, a `withdrawn` row in the
  details and in the new rows, archived. Run that test file once through `scripts/lane-local.sh`
  at your committed sha. Read whether `checks.registry_rows` and R162 accept the word. If either
  needs a `src/` change, report it and do not edit `src/`: the lead logs the row. bug-534's Fix
  cell takes `ff6ead98`; escaping its index row's `||` is in scope. Summary `kind: change`.

- **A3 (2026-12-07, the lead, on wd-6b's lane-run request):** granted, +1 lane run. The log's
  E line is the test's own: `ARCH.write_text` raises at line 409 because the planted repo has no
  `workflow/finished/` (the lead read `wd-6b-tidy.log`). Fix the fixture, commit, re-run the one
  file once, write the summary (`kind: change`). The retargeted `finished-bugs#` links stand.

limits: tool_calls=450 commits=6 lane_runs=2 active_min=150
