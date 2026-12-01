---
gmd: "0.1"
id: agent-brief-build-1l
title: "Brief: build-1l (ch-builder, a change, Sonnet), POP row 1l: the packaged chain and the process texts follow process v2 and L413-L415"
tags: [agent-brief, change, process, templates, checks]
metadata:
  node_type: brief
  created: 2026-11-30
---

# build-1l: the packaged chain follows process v2 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are build-1l, `ch-builder`, one agent for a **change** (L415): **no red run**; the tests you
need are named below; run them once at your committed sha; the lead reviews diff and output. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-build-1l`, branch `build-1l`, base master (the
  dispatch names it). Lane group A, at most 2 runs at a time, at most 12 runs, never slot 7.
- **Rulings:** L386/L392 (process v2: a spec only for a feature; RED and GREEN two `ch-builder`
  instances; a change or bug fix one `ch-builder`), L401 (ch-bsd's release pass runs before the
  cut, not beside the full suite), L402 (row 1l), L411 (a re-run is on the fix surface only),
  L413-L415 (read them in `workflow/ledgers/rulings.md`: red-green for a feature's first build,
  BULLSHIT/GATE findings and pattern class fixes; one-off bug fixes and small changes take the
  efficient path: the lead's brief names any test, no red run, the lead reviews).
- **Change:** (1) the packaged `/ch-specify`, `/ch-tasks`, `/ch-implement` (and `/ch-review`,
  `/ch-test-gen`, bug-456) under `src/refmatrix/templates/commands/` follow process v2; the
  packaged `ch-test-engineer`, `ch-implementer`, `ch-gap-master` agents retire (remove them and
  every packaged reference; the roster code's lists follow). (2) bug-456: `dispatch-red-green` and
  `mutation-loop` bind to `ch-builder` (SubagentStart), local and packaged. (3) bug-457: L401's
  wording in `workflow/plans/process-v2.md` `#review` and `bsd-pass` `#checklist-lead` item 1,
  local and packaged. (4) L413-L415 in `process-v2.md`, `dispatch-red-green`, the ch-builder
  definition, `CLAUDE.md` `#task-completion-workflow` item 2, and the test-driven practice source
  the generated stance renders from (never edit the generated region by hand; re-render).
  (5) `checks.builtin_seen_failing` (`checks.py:952`): a merge whose summary declares the kind
  `bug fix` or `change` needs no seen-failing E line; a feature still does. Leave bug-454 and the
  brief skill (row 1m owns it) alone.
- **Tests (the lead's, L413):** extend the existing seen-failing tests with one parametrized case:
  kind `bug fix` and `change` with a new test and no E line -> 0 problems; kind `feature` -> the
  problem line as today. Extend the existing roster/template guard so no packaged command, skill
  or agent names the three retired agents (plant one to show it fails). One case through
  `rmx install-hooks --apply` on a throwaway project: ch-builder's SubagentStart preload names
  `dispatch-red-green` and `mutation-loop`. Then the files those tests live in, and
  `tests/test_hooks_reproducible.py` and `tests/test_repo_hooks_in_sync.py`'s file runs.
- **Artifact:** branch commits; a one-page summary `workflow/implementation_summaries/build-1l.md`
  (what changed, the tally lines, the self-audit answers); bug-456/457 rows' fix cells. Report as
  text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master` or the read-only MCP
  tools); no filesystem search from `/`; tests on a lane at a committed sha; never
  `install-hooks --apply` in the dev tree or a fleet repo.
- **Orient first:** a memory recall on "packaged chain process v2 roster cut"; context lookups on
  `builtin_seen_failing`, the roster lists, `templates/commands/ch-implement.md`; a registry search
  of `docs-process` and `generated-config` (bug-447, 450, 456, 457); name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

## Amendments {#amendments}

None yet.
