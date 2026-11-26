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
| h1b-r1-G1 | [[bsd-h1b-r1-ab7c0b1a]] | GATE | - | none | n/a | novel | X1: --check's `not selected N pack file(s)` line removed (`hooks.check_artifacts`), 220 passed | unselected pack files could go silent in --check unseen | H1.b fold: assert the line in `[pack-not-selected]` (red-h1b) | 2026-11-26 |
| h1b-r1-G2 | [[bsd-h1b-r1-ab7c0b1a]] | GATE | - | none | n/a | novel | X3: `load_layers` `packaged_at` built from the unfiltered package, 220 passed | a local file at a pack path could vanish from --check and the compile unseen | H1.b fold: a local pack-path case (red-h1b) | 2026-11-26 |
| h1b-r1-G3 | [[bsd-h1b-r1-ab7c0b1a]] | GATE | - | none | n/a | novel | X4: `COPY_FREE_KEYS` widened by `model`, 220 passed | a changed `model:` (or any key but `tools:`) in an installed agent could read as generated unseen | H1.b fold: parametrize `[agents-tools-line]` over the cores' keys (red-h1b) | 2026-11-26 |
| h1b-r1-G4 | [[bsd-h1b-r1-ab7c0b1a]] | GATE | - | none | n/a | novel | X5: D7 continuation no longer swallows column-0 `- ` items, 220 passed | a column-0 `skills:` block list could read as false drift unseen | H1.b fold: `[agents-skills-block-list-col0]` (red-h1b) | 2026-11-26 |
| h1b-r1-S3 | [[bsd-h1b-r1-ab7c0b1a]] | SKETCHY (handed off) | - | - | - | - | ch-bsd's assertion-gate sections, memory layers 3-4 and rules 4/11 move to a consumer's overlay or the node cell, recorded only in the H1.b summary | a consumer running assertion gates loses the procedure at H1.f if the summary is not read | H1.f (clause entered on its POP row 2026-11-26) | 2026-11-26 |
| h1b-r1-S4 | [[bsd-h1b-r1-ab7c0b1a]] | SKETCHY (handed off) | - | - | - | - | I1.c risk 8 (do the consumers' CLAUDE.md carry the release-branch rule) unanswered; no fleet list was supplied | `release-branch-commit`'s promotion to the template has no deciding owner | H1.f (the lead, with the fleet list; clause on the H1.f POP row) | 2026-11-26 |
| i1b3-r1-B1 | [[bsd-i1b3-r1-7b6c8bef]] | BULLSHIT | SA-6, SA-10 | task-I1.b3-dispatcher#ac-4 | brief | check-gap | an unreadable marker is read as `now` in once_suppresses, so a gate denies every retry (p1: gated x3) | a session held behind a gate until the next compaction | I1.b3 fold: reset on the marker's mtime + a third-call test, then confirm-lite | 2026-11-26 |
| i1b3-r1-B2 | [[bsd-i1b3-r1-7b6c8bef]] | BULLSHIT | SA-10, SA-3 | task-I1.b3-dispatcher#d6 | brief | check-gap | per-entry decide drops the cross-entry priority sort, so pack goes by id (p2); AC-6's id order equals its priority order | over the cap the most important unit becomes a pointer | I1.b3 fold: sort by (-priority, id) + a reversed fixture | 2026-11-26 |
| i1b3-r1-B3 | [[bsd-i1b3-r1-7b6c8bef]] | BULLSHIT | SA-7, SA-3 | task-I1.b3-dispatcher#d9 | brief | check-gap | --instructions without SessionStart counts capture failures but renders no report entry; nothing else reads hook_failures.jsonl | STM capture failures counted, never said | I1.b3 fold: render the report whenever counting is on | 2026-11-26 |
| i1b3-r1-G1 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X1: a `[[ =~ ]]` exit 2 read as a miss, 482 passed | a corrupt pattern disables every unit unseen | I1.b3 fold: p4 as a test | 2026-11-26 |
| i1b3-r1-G2 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X2: a missing sidecar not counted, 482 passed | every call starts Python uncounted | I1.b3 fold: p5 as a test | 2026-11-26 |
| i1b3-r1-G3 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X3/X4/X10: the sidecar's --apply removal and --check drift/missing, 482 passed | a stale pattern under-matches unseen | I1.b3 fold: 3 sidecar lifecycle cases | 2026-11-26 |
| i1b3-r1-G4 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X5/X6: the `"` escaping and the unreadable-line report, 482 passed | a failure's cause lost or a row never said | I1.b3 fold: a quote-in-stderr case + a planted bad line | 2026-11-26 |
| i1b3-r1-G5 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X9: the PostToolUse dedupe removed, 482 passed | a unit delivered twice in one inject | I1.b3 fold: one delivery for a Post-bound + Pre-fallback unit | 2026-11-26 |
| i1b3-r1-G6 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X11: an unreadable once entry suppresses, 482 passed | a gate never delivered in that context | I1.b3 fold: test_gate_once[corrupt-entry] | 2026-11-26 |
| i1b3-r1-G7 | [[bsd-i1b3-r1-7b6c8bef]] | GATE | - | none | n/a | novel | X14: the --root=X form not followed, 482 passed | a deny in the wrong tree | I1.b3 fold: an AC-1 root-eq-flag case | 2026-11-26 |
| i1b3-r1-S3 | [[bsd-i1b3-r1-7b6c8bef]] | SKETCHY (handed off) | - | - | - | - | hook_failures.jsonl outside the jsonl_ledger helper: no reap, no lock, row-count report state | unbounded growth under a persistent failure | bug-333 (small fix after I1.b3 merges) | 2026-11-26 |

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
