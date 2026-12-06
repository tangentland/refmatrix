---
gmd: "0.1"
id: release-plan
title: "Release plan: the releases to mod start"
tags: [planning, releases]
metadata:
  node_type: index
  created: 2026-11-26
---

# Release plan: the releases to mod start {#root}

rel: part-of -> [[plan-of-plans]]
rel: depends-on -> [[orchestration#release]]

Moved out of [[plan-of-plans#queue]] on 2026-11-26 (the user, 2026-11-26: "move the releases out as well"). The queue rows in [[plan-of-plans]] name the release each task ships in; this file holds the grouping, the gates and their state. A release that ships is appended to [[pop-finished]] and deleted here, in one commit. {#moved}

## Releases {#queue-releases}


Adopted by L135 (lead, 2026-11-15) as the release plan; the kind of each release (major / minor) is restated in its release commit (L131).

One test lane, and a major release (`0.N.0`) costs one full suite of about an hour on merged
`master` (L118, L119, L131). Every task below changes a shared path, so each group is a major
release. The grouping is the fewest gates the fixed points allow; the fixed points are in the
last column. {#queue-releases-lead}

31.5's capture fallback (AC-0.17) is a setting in R1, not a release (L140). {#queue-releases-contingent}

| release | holds | fixed by |
|---|---|---|
| R0 (L201) — **deployed 2026-11-24** (`0a9896eb`) | **C1 compaction-as-handoff** and **the 0.85.0 README** (the user: "we need to update the readme.md"; readme-085 `9b4803c7` on `docs-readme-085`: compaction-handoff subsection, the hand-written settings row, the staggered indexers, `handoffs/` in the layout, Development on `scripts/ptest.sh` with a measured 5,536 tests, the stale `[watch,dense]` install extras; the "honest assessment" section waits for the post-0.85.0 external-review pass), with everything on `master` at its merge (T0.2-T0.6, S1, the Stop-hook bound, the storage caps, merged bug fixes: bug-293/294/296/298/301/303; the L206 indexer stagger, bug-311) | the user's go (L201); one hook install window; `/mcp` reconnect; **the session indexers re-render via `rmx hub relaunch-fleet`** with the deployed rmx (`check()` reports the old `StartInterval` plist as drift and `reinstall()` writes the calendar form; planned minutes refmatrix :01, cliquedb :02, viascope :03, cliquet :05, orderly :08, atldb :09, every 10 min; a store relaunch-fleet does not discover gets `rmx session launchctl install --force` from that store); verify with `rmx session launchctl install --check` per store |
| **0.86.0** (L239, L246) — **deployed 2026-11-25** (`89e05d4c`; deploy at `ff9ad3ce`) | C2 hook writes queue + its fold, bug-318 parts 1-2, H1.a reconciled templates, B1 F4/F7, I1.a, T0.9 (a); **pushed** to GitHub `main` at `850400e7` (L247) | major (shared paths): full suite on merged `master` 5657 passed, 0 failed; deploy pre-approved by L239 |
| **0.87.0** (L270, split by L292) — **deployed 2026-11-26** (`3d183f1b`) | on `master`: bug-325, bug-295, bug-318 part 3, bug-329, I1.b2 (`dd48a761`), H1.b (`de9a610a`), I1.b3 (`58649a55`), L287 (3) recall checks (`f39f0742`), bug-345 (`d4680cb3`). Deploys code; the fleet's hook re-install waits for I1 window 1 (L226, L270). Deploy: daemons and hub on 0.87.0 (hub by stop + one kickstart); `install-hooks --check` in sync on the 7 hub repos; thiquet (`~/github/atollogy/bdep/thiquet`, off the hub) carries pre-0.85.0 hooks and its re-install waits for the user's go; `~/.refmatrix/recall-checks.allow` lists this repo, and the live recall-state prints the pop-drift lines; backups in `/Volumes/littlebig/refmatrix-backup-0870-*` | major (shared path: the hook generator). Gate: slot leg full-0870 on `rmxtest7` at `85b53d9d` (no `src/` change since): 6,047 passed, 15 failed = 13 bug-297 (the slot environment; the same files pass in the dev tree) + 2 bug-345 (a moved spec path, fixed `d4680cb3`, lane `t37-path-fix` 63 passed); dev-tree leg `gate-0870-devtree` at `c8907de9`: 129 passed, 0 failed. Against 0.86.0 (5,657 passed, 0 failed, in-tree): no new E line once the environment is accounted for |
| **0.88.0** (L292, L318, L337) — **deployed 2026-11-29** (`7b121d3d`) | on `master`: U1 (`c0486280`) with bug-348 (`b645f260`), I1.c, I1.d (`8af36fb0`), 31.1 R6 (`1c73434b`), H1.c1 (`8adbea7c`), I1.e (`98d4b9cc`), 31.3 (`5a4dd13d`, bug-242's guard, bug-344, bug-362), V1 (`be32c1f3`), bug-351 (`92386eaf`), bug-357 and bug-374 (`8450214d`, `eff73ed9`). Deploys code; the fleet's hook re-install waits for an install window. Deploy: daemons and hub on 0.88.0 (daemon relaunch verified pid 75381→90002, fleet relaunched, hub by stop + one kickstart, pid 90651); `install-hooks --check` clean in this repo, the six fleet repos drift (matchers widened, instruction artifacts not installed) until their H1.f window; no new `FatalException`; live check: new recall events carry U1's `cue` / `mode` / `arm` / `policy`; derive drift (gmd, ingest, semantic) waits for row 11's one forced reingest (Q40); backups in `/Volumes/littlebig/refmatrix-backup-0880-20261129-0442` | major (shared paths: the hook generator, the dispatcher, ingest). Gate: slot leg `full-0880` on `rmxtest7` at `902d4649`: 6,604 passed, 9 failed = 7 bug-297 (the slot environment: no memory dir; the same files pass in the dev tree) + bug-357 (U1 holdout flake) + bug-374 (the bug-253 scan read I1.c's command-text fixtures as lookups); both fixed test-side, lane `gate0880-fix2` 185 passed, bug-357's mutant `676e0cf3` killed; dev-tree leg `gate-0880-devtree` at `902d4649`: 131 passed. Against 0.87.0 (`full-0870`: 15 failed): 8 earlier failures now pass, no new E line on code |
| R1 | 29.4 stage 5 (T0.7 + 29.4d), with plan-31's early items 31.3, 31.4, 31.1 and 31.6. (29.4 stages 2-4, 31.5 step 0, the Stop-hook promote bound and the storage caps shipped in 0.85.0, R0) | 29.4 has one release point, after stage 5 ([[task-29.4-suite-health#r10]]); L201 shipped stages 2-4 early, in R0. 31.5's capture count started at the 0.85.0 deploy |
| R2 | 29.5, alone (**shipped in 0.90.4**: merged `d9a48a37` 2026-11-30, lean, L355 (b)) | L105: released alone; its merge is a store event |
| R3 | 29.3, 29.2 (deploy A, then deploy B), 29.4f; 29.6 is docs | L107, L109: one announced window, two deploys; the pass-file edits ship with 29.2 R7 |
| R4 | plan-30 release A (30.5), with 31.2 | [[plan-30-materialisation#releases]]; 31.2's store write (plan-31 D14) runs after the deploy, on its own go |
| R5 | plan-30 release B (30.1-30.3), with T2's code: 26.5, 27.0, 26.7, the 26.6 R3 residual | release B's fleet `pagerank` re-derive is one announced window; 26.8's rollout and plan-27's migrations follow as live steps |
| R6 | plan-30 release C (30.4), with 25.2, 25.3 and 26.9 (10.3 moved into I1.b, L226) | bug-182's overruns are re-counted after C (L128) |
| R7 | G22, with T4: bug-185, 23.2, 23.1b, 23.1a, 23.1c, 23.3, 23.5 | G22 is after release C (L128); its per-store re-derives and bug-185's index build each have their own go; 23.5's R9 needs R5's residual (L1) |
| R8 | bug-218 R1-R7, with 31.5's cut (its prompt-recall-channel half after I1.h, L226), 21.2 and 21.4 R1-R3 (R4 moved into I1.h, L226) | bug-218 needs bug-185 merged; bug-218's re-orientation has its own go |

Eight full-suite gates. 30.6 (with G30), 21.5 phase M and the plan-24 freshness revision ship no
`src/` and need no release. A store-changing step runs one at a time, announced and backed up,
after its release deploys ([[orchestration#release]]). {#queue-releases-body}
