---
gmd: "0.1"
id: agent-brief-chg-w1
title: "Brief: chg-w1 (ch-builder, a change and four bug fixes): window 1's promotion and over-blocks (L591)"
tags: [agent-brief, change, 0.94.0, window-1]
metadata:
  node_type: brief
  created: 2026-12-08
---

# chg-w1: row 1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are chg-w1, `ch-builder`. **Kind of work:** a change with four bug fixes: one agent, no
red run; run the named tests once at your committed sha. Read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify` and
`ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-chg-w1`, branch `chg-w1`, base master (the
  dispatch names the sha). `scripts/lane-mini.sh`, else `lane-local.sh`; never slot 7.
- **(1) Promotion (L591):** `find-from-root` and `no-skipped-groups` go from `kind: ask` to
  `kind: deny` in their templates (`src/refmatrix/templates/triggers/find-from-root.md`,
  `.../practices/tdd/triggers/no-skipped-groups.md`), the comment naming L591, their VERSIONS
  rows, the installed copies regenerated.
- **(2) bug-660 and bug-662 (one mechanism):** `where: store` treats a `cd $VAR` and a root the
  command sets (`HOME`, `RMX_HOME`, `REFMATRIX_ROOT`) as scratch when the value is a literal or a
  `mktemp` under a temp root (P11); an agent's own littlebig clone is not the shared tree.
- **(3) bug-661:** `deploy-from-master` admits `merge --ff-only <ref>` and `pull --ff-only
  origin <ref>` when `<ref>` is a commit on `master`; if the unit language cannot ask git,
  ask the lead with options before building.
- **(4) bug-663:** `test-output-to-file` is scoped to the project tree (`where:` on the
  command's resolved cwd); an unresolved `cd` holds as today.
- **Read:** L591 and `workflow/measurements/window1-review-2026-12-07.md`; bug-660 to bug-663
  (each names its commands); the four units' files; `instructions.py`'s `where` resolution.
- **Tests:** each unit's `fixtures` (the reviewed commands as `pass`, a true case as `fire`)
  and `tests/test_instruction_*.py` through `instructions.fire`; extend, don't add files.
- **Artifact:** branch commits; `workflow/implementation_summaries/chg-w1.md` (`kind: change`
  on its own line; per item the change and its test, the tally and log name, self-audit); the
  four rows' Fix and Guard cells. Report by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; `install-hooks --apply` only in your clone; no other change.
  Token-conservative.
- **Orient first:** a recall on window 1 and `where: store` (`--k 5`); a registry search on
  Family `generated-config` (bug-395 is a sibling of (2)); say if a row could be withdrawn.
- **Ask (L562)** where the sources are silent. **Time box:** as the limits say (L558).

limits: tool_calls=300 commits=10 lane_runs=2 active_min=150

## Amendments {#amendments}
- **A1 (ask: gap ×3, after its replay of the 13 over-blocks):** Q1 (a): the temp-root prefix
  rule (a target whose leading variable is bound only to temp-root literals or `mktemp` under one,
  wherever bound, with no `..` in the rest), a `;` in a for/while header does not end the list,
  and a function body is judged at its call sites after a `cd`; HOME and RMX_HOME are never read
  as a store root (the brief's premise was wrong: the cwd's project store wins); the accepted
  under-matches named in the unit comment; bug-660's Fix cell corrects its root cause. The clone
  case: a fixture, no code. Q2 (a): a `when:` state asking the deploy tree's origin when it is a
  local path, bounded; an unreadable ref keeps asking. Q3 (a): `where: project` by the `.claude/`
  marker at the target's work-tree top; a clone counts, an unresolved `cd` holds; stat-only.
- **A2 (2026-12-08, the lead, on chg-w1's raise request: its first run passed `-n 4`, which the
  lane cannot run, so no test ran):** a raise: the verify run of the two files, one more if it
  shows a failure, and headroom to commit and report (bug-488's deployed rule locks at N).

limits: tool_calls=330 commits=12 lane_runs=4 active_min=180
