---
gmd: "0.1"
id: bsd-open-findings
title: "ch-bsd open findings: every BULLSHIT, GATE and handed-off SKETCHY until closed with evidence"
tags: [ch-bsd, ledger, open-findings, f5]
metadata:
  node_type: ledger
  created: 2026-11-24
---

# Open ch-bsd findings {#root}

Imported by `CLAUDE.md` (always loaded, re-read after compaction), so an unaddressed finding
cannot scroll out of view (L216, 2026-11-24; ch-bsd assessment F1 + F5). {#purpose}

**Rules.** A row is added for every BULLSHIT and GATE, and for every SKETCHY that is handed to
another task instead of folded. A row leaves only with evidence: `fixed <sha>` (the sha reachable
from `master`, checked with `git merge-base --is-ancestor`) or `ruled <L-row>`; it then moves to
[[bsd-closed-findings]] with that evidence. ch-bsd re-checks the open rows in its range on every
run and carries the rest in its report's "Carried over" section; the lead updates this file when
persisting a report. Keep this file to open rows only. {#rules}

rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f5]]

The `question` column (after `level`) names the self-audit question ch-bsd said missed a BULLSHIT-level row: `SA-1`..`SA-10` (several allowed), `none: <proposal>`, or `unnamed` (its report names none); `-` for GATE and SKETCHY rows. `python3 scripts/bsd-tally.py` tallies it and exits 1 on an empty or `-` cell in a BULLSHIT-level row. The `prior` column (after `question`; Q92 = a, L259) names, for every BULLSHIT-level and GATE row, the earliest artifact that already covered the defect before the range's base commit: `<doc-id>#<anchor>` (a memory, impression, bug-registry row, rule, ADR or spec anchor, `CLAUDE.md` / `PROJECT_PROFILE.md` anchor) or `none`. The `reach` column says where the author could have met it: `brief`, `definition`, `read`, `injected`, `not-reached`, `n/a` (exactly when `prior` is `none`) or `unknown-transcript`; the value sets are [[agent-brief-m7-prior-knowledge#labels]], verbatim. The `class` column (after `reach`) is M7's class: `novel`, `retrieval-miss`, `salience-miss` or `check-gap`; it is its own column because the other two cannot tell a salience miss from a check gap (lead amendment, [[agent-brief-bsd-prior-reach#change-list]] item 4). All three are `-` for SKETCHY rows, and `pending (M7)` in rows from before the columns existed, until M7 labels them. `bsd-tally.py` tallies `class`, counts `pending (M7)`, and exits 1 on an empty, `-` or out-of-set cell in a BULLSHIT-level or GATE row, or on a contradiction (`novel` exactly when `prior` is `none`; `retrieval-miss` exactly when `reach` is `not-reached`). {#question-column}

rel: depends-on -> [[bsd-closed-findings]]
rel: specified-by -> [[agent-brief-m7-prior-knowledge#labels]]

| id | report | level | question | prior | reach | class | finding (one line) | consequence | owner / next | opened |
|---|---|---|---|---|---|---|---|---|---|---|
| t02-r1-S4 | [[bsd-reprobe-c7550ad5]] (from 2026-11-15-2009-t02-r1-1121b4e) | SKETCHY (handed off) | - | - | - | - | `register_spawn` has no adopter; per-test leak attribution missing | no leak unseen (ledger + reaper fail the session); attribution only | T0.9 `#c-kit` (`tests/daemons.py`, `recorded_daemon`) | 2026-11-15 |
| 294a-r1-s-2 | [[bsd-294a-r1-1bb14a5b]] | SKETCHY (handed off) | - | - | - | - | 56 of 213 `tier_unit` files spawn a process or connect to a unix socket at runtime; `tier_of` reads source only (bug-305) | no unsafe run (AC-12's live-touch guard fails the run); the unit tier is mis-classified, so it is not the fast, daemon-free tier it claims | T1 tier layout, bug-305 `open` (L197) | 2026-11-24 |
| t05-c2-MB1d | 2026-11-19-1320-t05-confirm-lite2-521f32b6 | GATE (rated by the lead under P1, L218) | - | pending (M7) | pending (M7) | pending (M7) | mutation MB1d (`62da64a6`: the memory_brief op's `exclude_mtypes=brief_mod.EXCLUDE_MTYPES` dropped) survives the verify set (53 passed) | the exclusion is unpinned; a later change can drop it silently | bug-295 (open): a killing test or an L-row ruling | 2026-11-19 |
| b318-r1-S1 | [[bsd-bug318-r1-9954e391]] | SKETCHY (handed off) | - | - | - | - | part 3 (`## Agents in flight`) not built; handed to the lead | the handoff still lacks in-flight agents; bug-318 cannot close | fix-handoff fold (bug-318), then confirm-lite | 2026-11-25 |
| b325-r1-B1 | [[bsd-bug325-r1-2e063d44]] | BULLSHIT | SA-1, SA-10 | none | n/a | novel | substitution keeps the old typed linkage; the payload claims false contradicts / depends-on / part-of edges (111 on a store copy) | scan-prompt payload states edges that do not exist | fix-325 fold | 2026-11-25 |
| b325-r1-B2 | [[bsd-bug325-r1-2e063d44]] | BULLSHIT | SA-3, SA-9 | none | n/a | novel | `X#section` of a superseded memory is still delivered (36 of 73 of scan_prompt's measured exposure) | about half the defect stays on its main channel | fix-325 fold | 2026-11-25 |
| b325-r1-G1 | [[bsd-bug325-r1-2e063d44]] | GATE | - | none | n/a | novel | capture-only `_live` calls (`scan.py:1336`, `:1437`) unpinned | 31.5 capture can record superseded names | fix-325 fold: a killing test | 2026-11-25 |
| b325-r1-S1 | [[bsd-bug325-r1-2e063d44]] | SKETCHY (handed off) | - | - | - | - | session_start folded into the fix; global rows, the composite and `--format json` not covered | global has 0 supersedes edges today; composite and json are not hook payloads | bug-325 registry row (known limits) | 2026-11-25 |
| b325-c1-G2 | [[bsd-bug325-c1-a4370862]] | GATE | - | CLAUDE.md#before-commit | read | check-gap | `MIN_BUDGET_S` gate (`verbs.py:1380`) unpinned | the S2 fix can vanish silently | fix-325 fold: a killing test | 2026-11-25 |
| b325-c1-S5 | [[bsd-bug325-c1-a4370862]] | SKETCHY (handed off) | - | - | - | - | delivered events carry no marker for pointer-kept superseded items | an M4 re-measure for bug-325 closure would read them as leaks | fix-325 fold (`superseded_by` field) | 2026-11-25 |

{#open-table}

**Backfill done (2026-11-24, agent `bsd-open-backfill`)** over the 31 post-reset reports
(2026-11-15 → 11-24, spec reviews and confirm-lites included), rulings searched in
[[plan-of-plans#rulings]] and `workflow/archive/`. BULLSHIT as labelled: 20, all closed `upheld`
with a fix sha reachable from master. SKETCHY re-rated BULLSHIT by F8: 13, 12 closed `upheld`
(8 by [[bsd-reprobe-c7550ad5]], 4 by their confirm-lites); t02 S4 was rated SKETCHY again by
the re-probe and stays open above. GATE (F8): 9, all closed `upheld` (killed in the re-probe).
Handed-off SKETCHY (t02 S4 counted here too): 3, 1 closed (b300 s-1 via bug-302), 2 open. Overruled: 0. Closed rows are
in [[bsd-closed-findings]]. The lead rated the two notes left for it (L218): MB1d (t05 confirm-lite 2) is a GATE, open above
under bug-295; t03 confirm-lite's A2 survivor is a GATE closed `upheld` by L181's fold
(`5f418cdb`, mutant failing in `ff6dd09a`).
Pre-reset reports (2026-09-14 → 11-14, 254 runs) are not backfilled. {#backfill}
