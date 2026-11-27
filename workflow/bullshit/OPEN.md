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
| h1b-r1-S3 | [[bsd-h1b-r1-ab7c0b1a]] | SKETCHY (handed off) | - | - | - | - | ch-bsd's assertion-gate sections, memory layers 3-4 and rules 4/11 move to a consumer's overlay or the node cell, recorded only in the H1.b summary | a consumer running assertion gates loses the procedure at H1.f if the summary is not read | H1.f (clause entered on its POP row 2026-11-26) | 2026-11-26 |
| h1b-r1-S4 | [[bsd-h1b-r1-ab7c0b1a]] | SKETCHY (handed off) | - | - | - | - | I1.c risk 8 (do the consumers' CLAUDE.md carry the release-branch rule) unanswered; no fleet list was supplied | `release-branch-commit`'s promotion to the template has no deciding owner | H1.f (the lead, with the fleet list; clause on the H1.f POP row) | 2026-11-26 |
| i1b3-r1-S3 | [[bsd-i1b3-r1-7b6c8bef]] | SKETCHY (handed off) | - | - | - | - | hook_failures.jsonl outside the jsonl_ledger helper: no reap, no lock, row-count report state | unbounded growth under a persistent failure | bug-333 (small fix after I1.b3 merges) | 2026-11-26 |
| i1c-r1-B1 | [[bsd-i1c-r1-6a2f837b]] | BULLSHIT | SA-1, SA-3 | task-I1.c-first-denies#risks | brief | check-gap | deploy-from-master denies the sanctioned pull as typed (`-q`, `2>&1 \| tail -3`): 20 of 20 real deploy pulls in 13 transcripts | every deploy is denied at window 1 | I1.c fold (L288 P2, L290 (1)): transcript-form pass fixtures, then confirm-lite; confirm-lite [[bsd-i1c-c-22c1a652]]: closes at the I1.c merge | 2026-11-26 |
| i1c-r1-G1 | [[bsd-i1c-r1-6a2f837b]] | GATE | - | none | n/a | novel | X6: `file_target` without `expanduser`, verify set passed (combined `3f57aa0e`) | a `~/` file_path judged at cwd | I1.c fold (L290 (4)): a `~/` file-tool case; confirm-lite [[bsd-i1c-c-22c1a652]]: closes at the I1.c merge | 2026-11-26 |
| i1c-r1-G2 | [[bsd-i1c-r1-6a2f837b]] | GATE | - | none | n/a | novel | X11: relative file_path with no cwd judged at the process cwd, verify set passed | a no-cwd envelope judged in the wrong tree instead of unreadable | I1.c fold (L290 (4)): a no-cwd relative case; confirm-lite [[bsd-i1c-c-22c1a652]]: closes at the I1.c merge | 2026-11-26 |
| i1c-r1-G3 | [[bsd-i1c-r1-6a2f837b]] | GATE | - | none | n/a | novel | X2: `unless` reads every key value, not the matched ones, verify set passed | none today (no MultiEdit+unless unit); the T19 contract unpinned | I1.c fold (L290 (4)): a sample-unit case; confirm-lite [[bsd-i1c-c-22c1a652]]: closes at the I1.c merge | 2026-11-26 |
| i1c-r1-S2 | [[bsd-i1c-r1-6a2f837b]] | SKETCHY (handed off) | - | - | - | - | commit-before-mutation over-denies the tester's own notes and registry edits and a 2-file mutant's 2nd site; GREEN's and ch-bsd's loops unbound | R065's scope wrong: over-denies the tester, misses ch-bsd | ruled L290 (6), built in the I1.c fold; confirm-lite [[bsd-i1c-c-22c1a652]]: closes at the I1.c merge | 2026-11-26 |
| u1-r1-B1 | [[bsd-u1-r1-7d40e30c]] | BULLSHIT | SA-9, SA-1 | none | n/a | novel | a held-out doc stays in the payload via its section-anchor concept and its other key (P-D: full text at rate 1); arm hashed per key, not per file | the held-out arm's touches are contaminated, can't be repaired afterwards | U1 fold (L291 (1)) | 2026-11-26 |
| u1-r1-B2 | [[bsd-u1-r1-7d40e30c]] | BULLSHIT | SA-9 | none | n/a | novel | a held-out repeat in one context is never already-held (P-B: 4 informed vs 2 informed + 2 already-held) | the arms count different units; the interval is too narrow | U1 fold (L291 (2)) | 2026-11-26 |
| u1-r1-B3 | [[bsd-u1-r1-7d40e30c]] | BULLSHIT | SA-6, SA-10 | task-U1-use-observations#d8-rules | brief | check-gap | `eid in cue` compares an entity id with concept ids, so informed-by-named-cue never fires (P-C; Y1 survives 164) | caused is inflated by every prompt that named its item | U1 fold (L291 (3)) | 2026-11-26 |
| u1-r1-B4 | [[bsd-u1-r1-7d40e30c]] | BULLSHIT | SA-9, SA-3 | measurement-task-21.5-usage-weight-2026-11-13#evidence | brief | check-gap | used events match only delivered rows, so a held-out memory fetched by `memory get` is `ignored` (P-E: 0 vs 1 used events) | the held-out memory arm is biased low and the evidence is never written | U1 fold (L291 (4)) | 2026-11-26 |
| u1-r1-G1 | [[bsd-u1-r1-7d40e30c]] | GATE | - | none | n/a | novel | Y12: the mcp__ textless check dropped, 164 passed (P-A kills it) | MCP inputs written into the ring unseen (bug-326) | U1 fold (L291 (5)) | 2026-11-26 |
| u1-r1-G2 | [[bsd-u1-r1-7d40e30c]] | GATE | - | none | n/a | novel | Y3: the global-file appendability check off, 164 passed | a global item withheld unrecorded (D7) | U1 fold (L291 (5)) | 2026-11-26 |
| u1-r1-G3 | [[bsd-u1-r1-7d40e30c]] | GATE | - | none | n/a | novel | Y4: the withhold overlap guard off, 164 passed | a half-cut item delivered unseen | U1 fold (L291 (5)) | 2026-11-26 |
| u1-r1-G4 | [[bsd-u1-r1-7d40e30c]] | GATE | - | none | n/a | novel | Y8: cue_error not counted on the row, 164 passed | a failed cue lookup goes unsaid (stderr is discarded) | U1 fold (L291 (5)) | 2026-11-26 |
| u1-r1-G5 | [[bsd-u1-r1-7d40e30c]] | GATE | - | none | n/a | novel | Y14: an untyped memory eligible, 164 passed | a memory that may be a rule is withheld | U1 fold (L291 (5)) | 2026-11-26 |
| u1-r1-S1 | [[bsd-u1-r1-7d40e30c]] | SKETCHY (handed off) | - | - | - | - | global-scope items withheld at the project rate; their rows go to the global file the project report never reads | withheld global memories unmeasured and uncounted | ruled L291 (6): never held out; U1 fold | 2026-11-26 |
| u1-r1-S2 | [[bsd-u1-r1-7d40e30c]] | SKETCHY (handed off) | - | - | - | - | only the newest compaction marker bounds a context; earlier contexts run from session start | already-held overcounted in sessions with 2+ compactions | ruled L291 (7): boundaries from the ring's compaction events; U1 fold | 2026-11-26 |
| i1c-c-B1 | [[bsd-i1c-c-22c1a652]] | BULLSHIT | SA-3, SA-1 | none | n/a | novel | test-output-to-file's per-call `unless` misses an enclosing group, subshell or loop redirect: `( pytest ) 2>&1 \| tee log`, `{ …; pytest; } > log`, `for … done \| tee log` denied (lane `1ea412df`); about 20 in the 30-day ring | a captured test run denied, in the tdd pack every project gets | I1.c fold 3 (L302): RED pass fixtures for the four shapes, then GREEN, then confirm-lite | 2026-11-27 |
| i1c-c-B2 | [[bsd-i1c-c-22c1a652]] | BULLSHIT | SA-6, SA-10 | instruction-replay#pattern-bugs | brief | check-gap | P7 built only for top-level help: `rmx install-hooks --help` and `python -m refmatrix.cli install-hooks --help` denied; the first replay's 3 P7 hashes still fire | a subcommand's help denied in the dev tree (about 4 in 30 days) | I1.c fold 3 (L302): fixtures for the 3 ruled forms, help/version after any subcommand | 2026-11-27 |
| u1-c-S1 | [[bsd-u1-c-de8f9798]] | SKETCHY (handed off) | - | - | - | - | named-cue `informed` needs a concept named like the item; ~36% of live memory names have none (440/692), so a prompt naming them is classed `caused` | the caused/informed split skews; the arm comparison does not | bug-348 small fix (L309), ships before the rate is set | 2026-11-27 |
| i1c-c2-B1 | [[bsd-i1c-c2-9a5de452]] | BULLSHIT | SA-3, SA-6 | none | n/a | novel | since fold 3, a one-line shell function body is not parsed as calls: `f() { find / -name x; }; f`, `g() { git add -A; }; g`, `RX() { .venv-eval/bin/rmx sync; }; RX` not denied (lane `6ea5a5d1`); fired at `4760aeca` | every unit, R001 included, skipped for a command inside a one-line function | I1.c fold 4 (L320): RED then GREEN, then a probe-only confirm | 2026-11-27 |
| i1c-c2-S1 | [[bsd-i1c-c2-9a5de452]] | SKETCHY (handed off) | - | - | - | - | dev-rmx-live-store passes `-h` anywhere, but `rmx grep -h` is grep's no-filename flag: `.venv-eval/bin/rmx grep -h store_lock src/` not denied (lane `75109b97`) | dev rmx grep runs in the store tree and brokers learn hits to the live daemon | I1.c fold 4 (L320 (2)) | 2026-11-27 |
| i1e-r1-B1 | [[bsd-i1e-r1-a7e2bca5]] | BULLSHIT | SA-1, SA-3 | none | n/a | novel | 7 commit/release units' Fix says "amend"; after a hook stop the commit was not made, so the printed fix folds the stopped change into the previous commit (probe: `feature b` rewritten, release never committed) | following the hook's fix rewrites the previous master commit, often a `--no-ff` merge | I1.e fold (L323 (1)) | 2026-11-27 |
| i1e-r1-B2 | [[bsd-i1e-r1-a7e2bca5]] | BULLSHIT | SA-1, SA-9 | bug_registry#bug-253 | read | salience-miss | gmd-lint exits 2 ("dev interpreter not found") in the 29 of 39 clones with no `.venv-eval`, reported as `fail`; the AC-9 replay linked `.venv-eval` and never ran a clone's path | every lint-scope commit in such a clone gets a false "breaks gmd-lint; amend" | I1.e fold (L323 (1)) | 2026-11-27 |
| i1e-r1-B3 | [[bsd-i1e-r1-a7e2bca5]] | BULLSHIT | SA-3, SA-7 | claude#no-silent-failures | read | salience-miss | `save-state --commit` commits through `_ss_sh` (exit code ignored, stderr discarded, 20 s bound): a hook stop prints "committed (nothing to commit)", exit 0 | save-state's commit silently not made, with everything left staged | I1.e fold (L323 (1)) | 2026-11-27 |
| i1e-r1-G1 | [[bsd-i1e-r1-a7e2bca5]] | GATE | - | none | n/a | novel | fixed-is-reachable's not-on-master clause dropped: test_builtin 2 passed (5dd2e4f7) | a `fixed` recorded on a branch passes | I1.e fold (L323 (1)) | 2026-11-27 |
| i1e-r1-G2 | [[bsd-i1e-r1-a7e2bca5]] | GATE | - | none | n/a | novel | the leg's `deadline=` dropped: dispatch + checks 116 passed (5aa8b3f9) | a slow check outlives the 10 s entry timeout; text and rows lost | I1.e fold (L323 (1)) | 2026-11-27 |
| i1e-r1-G3 | [[bsd-i1e-r1-a7e2bca5]] | GATE | - | none | n/a | novel | the cut to the 4,000 B instruction_post cap dropped: 116 passed (5aa8b3f9) | an over-cap report becomes a 2 KB preview with no pointer | I1.e fold (L323 (1)) | 2026-11-27 |
| i1e-r1-S1 | [[bsd-i1e-r1-a7e2bca5]] | SKETCHY (handed off) | - | - | - | - | the clone leg judges intra-clone merges as trunk merges: pop-in-commit fails all 6 RED→GREEN merges of this range | false "amend before the lead merges" on every fold merge | ruled L323 (1): merge-scoped checks only for a merge into the trunk; I1.e fold | 2026-11-27 |
| i1e-r1-S2 | [[bsd-i1e-r1-a7e2bca5]] | SKETCHY (handed off) | - | - | - | - | the bind matches `git merge-base` (17% of matching calls), failed commits and `git log --grep`; each repeats an unchanged HEAD's report | repeated up-to-4 KB blocks, against the user's never-repeat rule | ruled L323 (1): tighter ERE (with `-C`) + per-HEAD dedupe; I1.e fold | 2026-11-27 |
| i1e-r1-S3 | [[bsd-i1e-r1-a7e2bca5]] | SKETCHY (handed off) | - | - | - | - | AC-9 record: self-audit misses judged against a form from 11-25; 58649a55 mis-cited; pop-in-commit fails 31 of 32 master merges since 11-25 | window 2 stops nearly every dev-tree merge, and the record understates it | ruled L323 (2): record corrected by green-i1e; the lead's merges carry the POP from now; go/no-go at window 2 | 2026-11-27 |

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
