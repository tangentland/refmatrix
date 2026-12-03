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
persisting a report. Keep this file to open rows only. A `CLASS-FIX` row (L382) is a code pattern's class fix, opened when its PATTERN file is written: its owner cell names the POP row, and it holds the next release until the class fix merges (release-deploy `#checklist-release` step 2); only a user ruling defers it. {#rules}

rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f5]]

The `question` column (after `level`) names the self-audit question ch-bsd said missed a BULLSHIT-level row: `SA-1`..`SA-10` (several allowed), `none: <proposal>`, or `unnamed` (its report names none); `-` for GATE and SKETCHY rows. `python3 scripts/bsd-tally.py` tallies it and exits 1 on an empty or `-` cell in a BULLSHIT-level row. The `prior` column (after `question`; Q92 = a, L259) names, for every BULLSHIT-level and GATE row, the earliest artifact that already covered the defect before the range's base commit: `<doc-id>#<anchor>` (a memory, impression, bug-registry row, rule, ADR or spec anchor, `CLAUDE.md` / `PROJECT_PROFILE.md` anchor) or `none`. The `reach` column says where the author could have met it: `brief`, `definition`, `read`, `injected`, `not-reached`, `n/a` (exactly when `prior` is `none`) or `unknown-transcript`; the value sets are [[agent-brief-m7-prior-knowledge#labels]], verbatim. The `class` column (after `reach`) is M7's class: `novel`, `retrieval-miss`, `salience-miss` or `check-gap`; it is its own column because the other two cannot tell a salience miss from a check gap (lead amendment, [[agent-brief-bsd-prior-reach#change-list]] item 4). All three are `-` for SKETCHY rows, and `pending (M7)` in rows from before the columns existed, until M7 labels them. `bsd-tally.py` tallies `class`, counts `pending (M7)`, and exits 1 on an empty, `-` or out-of-set cell in a BULLSHIT-level or GATE row, or on a contradiction (`novel` exactly when `prior` is `none`; `retrieval-miss` exactly when `reach` is `not-reached`). {#question-column}

rel: depends-on -> [[bsd-closed-findings]]
rel: specified-by -> [[agent-brief-m7-prior-knowledge#labels]]

| id | report | level | question | prior | reach | class | finding (one line) | consequence | owner / next | opened |
|---|---|---|---|---|---|---|---|---|---|---|
| t02-r1-S4 | [[bsd-reprobe-c7550ad5]] (from 2026-11-15-2009-t02-r1-1121b4e) | SKETCHY (handed off) | - | - | - | - | `register_spawn` has no adopter; per-test leak attribution missing | no leak unseen (ledger + reaper fail the session); attribution only | T0.9 `#c-kit` (`tests/daemons.py`, `recorded_daemon`) | 2026-11-15 |
| 294a-r1-s-2 | [[bsd-294a-r1-1bb14a5b]] | SKETCHY (handed off) | - | - | - | - | 56 of 213 `tier_unit` files spawn a process or connect to a unix socket at runtime; `tier_of` reads source only (bug-305) | no unsafe run (AC-12's live-touch guard fails the run); the unit tier is mis-classified, so it is not the fast, daemon-free tier it claims | T1 tier layout, bug-305 `open` (L197) | 2026-11-24 |
| h1b-r1-S3 | [[bsd-h1b-r1-ab7c0b1a]] | SKETCHY (handed off) | - | - | - | - | ch-bsd's assertion-gate sections, memory layers 3-4 and rules 4/11 move to a consumer's overlay or the node cell, recorded only in the H1.b summary | a consumer running assertion gates loses the procedure at H1.f if the summary is not read | H1.f (clause entered on its POP row 2026-11-26) | 2026-11-26 |
| h1b-r1-S4 | [[bsd-h1b-r1-ab7c0b1a]] | SKETCHY (handed off) | - | - | - | - | I1.c risk 8 (do the consumers' CLAUDE.md carry the release-branch rule) unanswered; no fleet list was supplied | `release-branch-commit`'s promotion to the template has no deciding owner | H1.f (the lead, with the fleet list; clause on the H1.f POP row) | 2026-11-26 |
| i1b3-r1-S3 | [[bsd-i1b3-r1-7b6c8bef]] | SKETCHY (handed off) | - | - | - | - | hook_failures.jsonl outside the jsonl_ledger helper: no reap, no lock, row-count report state | unbounded growth under a persistent failure | bug-333 (small fix after I1.b3 merges) | 2026-11-26 |
| 311r6-c-S1 | [[bsd-311r6-c-b780f4a4]] | SKETCHY (handed off) | - | - | - | - | `rmx memory link m mentions X` pins nothing, so the bridge clear removes it on m's next edit (as base's purge did) | a hand memory link lost (body-link types only) | bug-354 small fix after the R6 merge (L330 (3)) | 2026-11-29 |
| m3-S1 | [[bsd-m3-g32-confirm-0d49675c]] | SKETCHY (handed off) | - | - | - | - | `#recovered-partial` omits set 1b's join recipe (pair id = sha256 of [corp, stratum, s, pi, ch, fk, touch_ts], first 12 hex); `draw.py` and `proto5` exist only in lbl-215's archived transcript | 25.2 R0 may report set 1b unusable for a fixable reason, or guess the recipe | 25.2 R0 (or a one-line fold) | 2026-11-29 |
| m3-S2 | [[bsd-m3-g32-confirm-0d49675c]] | SKETCHY (handed off) | - | - | - | - | relation-gaps' phase-2 rerun (GMD-provenance combos) has no task; the file still calls bug-216 suspected and concept-first, though 0.84.0 fixed it (misbound 928 → 0) | withdrawn relevance rows stay unresolved; plan-28 cites them | the lead: a POP row or a ruling; a dated fixed-in line | 2026-11-29 |
| 0890-r1-S1 | [[bsd-0890-r1-0e02f931]] | SKETCHY (handed off) | - | - | - | - | a subagent's hook ask was never probed; 3 window-1 units fire only for subagents | L351's exit count is unverifiable for those 3 | window 1 install: a probe, or the install L-row says they are unverified | 2026-11-29 |
| 0890-r1-S4 | [[bsd-0890-r1-0e02f931]] | SKETCHY (handed off) | - | - | - | - | asked ledger rows carry no tool_use_id or approval outcome | L351's 7-day count is hand-built | bug-390: a field or a join script, before window 1's day 7 | 2026-11-29 |
| 0890-c-C1 | [[bsd-0890-r1-0e02f931]] | SKETCHY (handed off) | - | - | - | - | a subagent in ~/.claude/projects/<slug>/ gets no ask for a dev-tree store write: where: store's store_tree knows no slug mapping, cli._root does | a subagent memory-dir write to the live store passes unasked (0 in 30 days) | bug-395: where: store asks discovery.resolve_root; after 0.89.0 | 2026-11-30 |
| 0900-r1-S2 | [[bsd-0900-r1-e01aaa82]] | SKETCHY (handed off) | - | - | - | - | bug-398's class (feedback never folds) has no Q id or owner; about 8 entries of headroom; the third MEMORY.md tail cut, Seen not bumped | the session-start index is cut again within days (loud) | Q143 = a (L372): 26.7 as POP row 1e before the mod; bug-045/398 Seen 3 `recurring` | 2026-11-30 |
| i1g-early-B1 | [[bsd-i1g-early-d1d33de8]] | BULLSHIT | SA-3, SA-1 | task-agent-start-context#risks | brief | check-gap | the RED fires a gated (denied) Agent call and requires its pack be delivered; D4 oldest-first contradicted risk 3 "retry replaces" | an off-by-one recall to the next same-type spawn in every context | the I1.g GREEN builder: AC-6b, AC-6c, the RED edit (spec settled `#d4`, ACs in `#early-look`) | 2026-11-30 |
| i1g-early-G1 | [[bsd-i1g-early-d1d33de8]] | GATE | - | task-agent-start-context#d7 | brief | check-gap | AC-10 cannot see a recall-step failure that drops the call's own gate or deny (`_counted` exits 0 either way) | Agent gates fail open | the I1.g GREEN builder: AC-10 asserts the decision (`#early-look`) | 2026-11-30 |
| 267-S1 | [[bsd-267-257fe8f6]] | SKETCHY (handed off; blocks Q145) | - | - | - | - | flat virtual scores fold the 20 newest feedback rules first; successors and amendments fold before their targets; contradicts Q143 (a) "oldest first" | on the day of the marker, the newest user rules leave the index and stale rules show alone | answered by L375 (a feedback class map like impressions; no age fold); closes when that task merges | 2026-11-30 |
| 0902-r1-B1 | [[bsd-0902-c4e81660]] | BULLSHIT | SA-10 | bug_registry#bug-418 | read | salience-miss | seen-failing takes any table cell as a test's error (`_short_row_error`, `_error_text`): a row of `test_foo` and `AC-3` passes | rule 7's one mechanical check cannot fail for a test listed beside its AC | checks.py owner (L370): bug-454; does not hold 0.90.2 (L406) | 2026-11-30 |
| 0904-B1 | [[bsd-0904-4eccd37d]] | BULLSHIT | SA-3, SA-1 | finished-bugs#bug-157 | unknown-transcript | check-gap | bug-476's dedupe keys on the session alone: in-session `curator status` prints nothing and `status --drain` drains what it did not print | curator queue entries lost unseen (p1: 3 -> 0) | fixed on the branches (`70018e09` release, `bdc6129a` port; [[bsd-0904-confirm-a9453124]] c1, c2); closes when reachable from master | 2026-12-01 |
| 0904-B2 | [[bsd-0904-4eccd37d]] | BULLSHIT | SA-1, SA-7 | finished-bugs#bug-080 | read | salience-miss | the switch's unreadable-marker report goes to stderr, which the hook discards; the row carries nothing | the pause fails open with no word while the flip log says off | store scope fixed (`70018e09` / `bdc6129a`, [[bsd-0904-confirm-a9453124]] c3); **global scope open** (c4): the log shares `<rmx home>/switches/` with the global marker; move it out + a scope-parametrized test; holds 0.90.4 unless the user defers (Q182) | 2026-12-01 |
| 0904-CF1 | [[2026-12-01-pattern-scan-hook-stderr-not-a-surface]] | CLASS-FIX | - | - | - | - | scan / recall hook path: stderr is not a surface (bug-256, bug-268, 0904-B2): one recording helper + a must-fail check | a hook-path report reaches no one | POP row 1p: **class fix merged** (`db239847`, green-cf1; guard `test_every_prompt_hook_command_keeps_its_stderr` with planted failures); moves to CLOSED at the release's step 1b walk; deferred from 0.90.4 by the user, L429 | 2026-12-01 |
| 0910-B1 | [[bsd-0910-fb4ae5f9]] | BULLSHIT | SA-3, SA-6 | bsd-pattern-long-read-under-the-mirror-lock#class-fix | not-reached | retrieval-miss | in-host `snapshot_read` runs the verb's fn under the mirror use-lock; the class-fix census reads `daemon.OPS` only | every in-host read blocks the daemon's other mirror reads for its run (`rmx verb run` now; every mod read from 24.5) | holds the release: `private=True` + census over `INPROC_OPS` with a planted case (RED/GREEN, the verb-host owner) | 2026-12-03 |
| 0910-S1 | [[bsd-0910-fb4ae5f9]] | SKETCHY (handed off) | - | - | - | - | CF1 exempts `curator status` as stdout-only; it prints warnings with `err=True` behind `|| true` | a curator spool warning reaches no one on the prompt path | bug-534 | 2026-12-03 |
| 0910-S2 | [[bsd-0910-fb4ae5f9]] | SKETCHY (handed off) | - | - | - | - | 26.10 D6 steps 1-3 (the draft feedback map, Q192) have no owner; live MEMORY.md 24,768 chars vs the 24,000 cap | bug-398's class not closed; the index is cut | bug-535, on row 1f | 2026-12-03 |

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
