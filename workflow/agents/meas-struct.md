---
gmd: "0.1"
id: agent-brief-meas-struct
title: "Brief: meas-struct (ch-architect, a measurement): event-time structure blocks and the relational form, replayed and pre-registered"
tags: [agent-brief, measurement, plan-36, structure, format]
metadata:
  node_type: brief
  created: 2026-12-08
---

# meas-struct: structure blocks and the relational form {#root}

rel: derives-from -> [[plan36-confirm-2026-12-08]]

You are meas-struct, `ch-architect`. **Kind of work:** a measurement; no `src/` change, no tests.
It is L616 (2): the user proposed a GMD outline or a tldr map of the files being worked on, and
"context in relational form". What passes joins 36.5 as an event-time block (L616 (3)); the
format ships with a live A/B either way, since a replay cannot show use. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-meas-struct`, branch `meas-struct` from master
  (the commit that adds this brief). Output: `workflow/measurements/plan36-structure-2026-12-08.md`
  (GMD) and its scripts and outputs in `workflow/measurements/plan36-structure-2026-12-08/`;
  commit only ids, ranks, counts and bytes, as the earlier replays did.
- **Read first:** the rulings L614-L616 in `workflow/ledgers/rulings.md`;
  [[plan36-confirm-2026-12-08]] whole and its harness
  (`workflow/measurements/plan36-scope-baseline-2026-12-08/`: `confirm.py`, `arms.py`,
  `lexical.py`, `filegraph.py`); [[plan36-replay-2026-12-07]] `#method` and `#block`;
  [[plan36-rows-ext-2026-12-08]] (how rows were found and labelled); the M8 rubric
  `workflow/agents/m8-registry-prior.md`. Rebuild inputs the way those did, in your scratchpad,
  read-only against the originals (a copy of the memory dir, a copy of
  `.refmatrix/catalog.read.duckdb` opened `read_only=True` under `.venv-eval`, checkouts at each
  cut as `git worktree`s in your scratchpad).
- **Pre-register first:** commit the doc's `#prereg` section (row sets, arms, forms, reach
  rule, baselines, tests, decision) before any arm runs.

## What is measured {#arms}

1. **The format of the lesson block:** the split block on the 89 rows (it must reproduce the
   confirmation's 32 of 89 at 4 KB in gist form; report any difference first), in gist form and
   in relational form (typed edges, one per line: `<item> <verb> <target>`), at 1, 2 and 4 KB.
2. **Three event-time structure blocks** of the files touched at the event: a tldr map (the
   `tldr` CLI's structure of those files), a GMD outline (headings, anchors and `rel:` edges of
   the touched docs) and the `rmx context` bundle of those files, each in gist and relational
   form, at 1, 2 and 4 KB, on two row sets you build and pre-register:
   - **SA-3 rows:** ch-bsd findings and registry rows whose miss was a caller or sibling not
     checked (the `question` column's SA-3, or the M8 class with an SA-3 reason). The event is
     the author's edit; the touched files come from the branch diff at the finding's range;
     reach is the block naming the missed caller or sibling (file, or `path::qualname`).
   - **Doc-edit lint rows:** commits whose `.md` change failed GMD lint on a broken anchor or
     edge (the check ledger's `gmd-lint` failures, the registry, and fix commits in git
     history). Reach is the block showing the target the link should have named.
3. **The bundle is the product's:** the `rmx context` block comes from `rmx context` itself
   (the deployed CLI on a throwaway store at the cut under a short `mkdtemp()` root, or
   `scripts/rmx-master` where the cut is master), never a reimplementation. If it cannot be
   produced at the cuts in the time box, say why and leave it out.

## The rule {#rule}

- Reach per arm, form and budget, Wilson 95%; the rows each pair reaches in common.
- A baseline per row set that an agent has today at no cost (pre-register it: e.g. the touched
  files' names, or a plain `rmx grep` of the touched symbols), and paired exact McNemar of each
  structure block against it at 2 and 4 KB; the relational form against the gist form, paired,
  per block. Holm across the family, as the confirmation did.
- **Decision (pre-register):** a structure block passes only if it beats its baseline at
  p < 0.05 after Holm at 2 or 4 KB; the relational form is reported, not gated (L616 (3)).
- Say what the rows can and cannot show (n, correlated authors, reach is not use).

## Rules {#rules}

- **Hard rules:** read-only against every live store and the memory dir (copies only); no
  filesystem search from `/`; never export `REFMATRIX_ROOT`. Token-conservative: targeted
  reads, `scripts/rmx-master` lookups, no subagents.
- **Orient first:** a memory recall on plan-36's replay and the split block; a context lookup
  on `confirm.py`. Name what you found.
- **Ask (L562)** where the harness and this brief disagree, and before any deviation from the
  pre-registration. Report once, in your final message: the reach tables, the tests, the
  verdict under the rule, and what you could not run.

limits: tool_calls=450 active_min=240

## Amendments {#amendments}
- **A1 (2026-12-08, the lead, for 36.5's spec, arch-365's ask 2):** add one arm to your
  pre-registration, before it is committed: **SP-36.1**, the confirmation's split block (SP) with
  36.1's area table (`workflow/plans/plan-36-context-exposure-tasks/` 36.1's spec, `#d3-table`,
  `#starting-table`, and its D6 brief mapping) in place of `replay.py`'s `area_of` and cue, with
  `process`, `gmd-docs` and the `shared` files read as no area in the strength half (as the
  replay's HUB_PREFIX did). Report its reach on the 89 rows at 1, 2 and 4 KB beside SP's 32 at
  4 KB, with the paired McNemar SP-36.1 vs SP; descriptive, not a gate. If 36.1's spec is not at
  that path, find it with `scripts/rmx-master context "36.1 code areas"`.
- **A2 (2026-12-08, the lead, the user's L619: "the start context block may need to be bigger -
  we should measure at 4k and 8k"):** before `#prereg` is committed, add 8 KB to the lesson-block
  arms on the 89 rows: SP (gist and relational), SP-36.1 and B0 at 8 KB as well as 1, 2 and
  4 KB (the split at 8 KB is 4 KB strength + 4 KB BM25). Pre-register one more test per arm:
  8 KB against 4 KB of the same arm, paired exact McNemar, in the Holm family; 36.5 takes 8 KB
  if SP (or SP-36.1, the arm 36.5 builds) at 8 KB reaches more priors than at 4 KB at p < 0.05.
  Report the mean bytes each block actually fills per row at each budget. The structure blocks
  are event-time, not the start block: they stay at 1, 2 and 4 KB.
- **A3 (2026-12-08, the lead, the user's L620: "we should then consider 4k, 6k, and 8k start
  blocks"; your last round under L612):** add 6 KB to the start-block arms (SP gist and
  relational, SP-36.1, B0) on the 89 rows, as a dated addendum to `#prereg` committed before
  the 6 KB arm runs; it says which lesson-block results you had already seen when it was added.
  The B rule becomes, fixed by the lead and the user, not by the data: paired exact McNemar 6 vs
  4 and 8 vs 6 (and 8 vs 4, reported) in the Holm family; **B is the smallest of 4, 6 and 8 KB
  that no larger budget beats at p < 0.05**, decided on SP-36.1, SP beside it. Report the mean
  bytes filled per row at each budget.
