---
gmd: "0.2"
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
another task instead of folded. **A row is a record** (task 35.3, L546): each finding, open or
closed, is one file `workflow/bullshit/findings/<id>.md` (its heading the id as written, its
anchor the id lowercased; `level` is stored as `severity`), and the table below is a generated
view of the records with no `outcome`. A finding is added by writing its record (`order: 10`;
the view sorts by `opened`, then `order`); a view region is never edited by hand, since the next
render (`./scripts/lint-gmd.sh` by hand, or `tools/gmd/gmd view render`) overwrites it. A row
leaves this view only with evidence, set on its record by `gmd attr set`: `outcome`, `evidence`
(`fixed <sha>`, the sha reachable from `master`, checked with `git merge-base --is-ancestor`, or
`ruled <L-row>`) and `closed`; [[bsd-closed-findings]] then renders it with that evidence.
ch-bsd re-checks the open rows in its range on every run and carries the rest in its report's
"Carried over" section; the lead updates the records when persisting a report. Keep this view to
open rows only. A `CLASS-FIX` row (L382) is a code pattern's class fix, opened when its PATTERN file is written: its owner cell names the POP row, and it holds the next release until the class fix merges (release-deploy `#checklist-release` step 2); only a user ruling defers it. {#rules}

rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f5]]

**A finding record** is written from this template, nothing else: `gmd: "0.2"` (a 0.1 file holds
no attributes), one H1 whose anchor is the id lowercased, and the attributes directly under it
after one blank line (a note line between the heading and the attributes makes it no record).
`bsd-tally.py` and `./scripts/lint-gmd.sh` refuse a file under `findings/` that is not exactly
one record, naming it (353-B1). An empty column is an absent key; a closed finding adds
`outcome`, `evidence` and `closed`:

```markdown
---
gmd: "0.2"
id: bullshit/findings/<id lowercased>
title: "ch-bsd finding <id>"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# <id as written> {#<id lowercased>}

order: 10
report: [[<the report's doc id>]]
severity: <BULLSHIT | GATE | SKETCHY (handed off) | CLASS-FIX>
question: <SA-n, none: <proposal> or unnamed; - for GATE, SKETCHY and CLASS-FIX>
prior: <doc-id#anchor or none; - for SKETCHY and CLASS-FIX>
reach: <brief, definition, read, injected, not-reached, n/a or unknown-transcript; - for SKETCHY and CLASS-FIX>
class: <novel, retrieval-miss, salience-miss or check-gap; - for SKETCHY and CLASS-FIX>
finding: <one line>
consequence: <one line>
owner: <the owner and the next step>
opened: <YYYY-MM-DD>
```

{#finding-record-template}

The `question`, `prior`, `reach` and `class` columns below are attributes of the finding's record; their rules stand as written. The `question` column (after `level`) names the self-audit question ch-bsd said missed a BULLSHIT-level row: `SA-1`..`SA-10` (several allowed), `none: <proposal>`, or `unnamed` (its report names none); `-` for GATE and SKETCHY rows. `python3 scripts/bsd-tally.py` tallies it and exits 1 on an empty or `-` cell in a BULLSHIT-level row. The `prior` column (after `question`; Q92 = a, L259) names, for every BULLSHIT-level and GATE row, the earliest artifact that already covered the defect before the range's base commit: `<doc-id>#<anchor>` (a memory, impression, bug-registry row, rule, ADR or spec anchor, `CLAUDE.md` / `PROJECT_PROFILE.md` anchor) or `none`. The `reach` column says where the author could have met it: `brief`, `definition`, `read`, `injected`, `not-reached`, `n/a` (exactly when `prior` is `none`) or `unknown-transcript`; the value sets are [[agent-brief-m7-prior-knowledge#labels]], verbatim. The `class` column (after `reach`) is M7's class: `novel`, `retrieval-miss`, `salience-miss` or `check-gap`; it is its own column because the other two cannot tell a salience miss from a check gap (lead amendment, [[agent-brief-bsd-prior-reach#change-list]] item 4). All three are `-` for SKETCHY rows, and `pending (M7)` in rows from before the columns existed, until M7 labels them. `bsd-tally.py` tallies `class`, counts `pending (M7)`, and exits 1 on an empty, `-` or out-of-set cell in a BULLSHIT-level or GATE row, or on a contradiction (`novel` exactly when `prior` is `none`; `retrieval-miss` exactly when `reach` is `not-reached`). {#question-column}

rel: depends-on -> [[bsd-closed-findings]]
rel: specified-by -> [[agent-brief-m7-prior-knowledge#labels]]

<!-- gmd:view from=findings/ where=!outcome cols=@title,report,severity,question,prior,reach,class,finding,consequence,owner,opened head="id,report,level,question,prior,reach,class,finding (one line),consequence,owner / next,opened" sort=opened,order,@anchor -->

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
| i1g-early-B1 | [[bsd-i1g-early-d1d33de8]] | BULLSHIT | SA-3, SA-1 | task-agent-start-context#risks | brief | check-gap | the RED fires a gated (denied) Agent call and requires its pack be delivered; D4 oldest-first contradicted risk 3 "retry replaces" | an off-by-one recall to the next same-type spawn in every context | the I1.g GREEN builder: AC-6b, AC-6c, the RED edit (spec settled `#d4`, ACs in `#early-look`); row 3 is re-evaluated in row 6b's triage (L507) | 2026-11-30 |
| i1g-early-G1 | [[bsd-i1g-early-d1d33de8]] | GATE | - | task-agent-start-context#d7 | brief | check-gap | AC-10 cannot see a recall-step failure that drops the call's own gate or deny (`_counted` exits 0 either way) | Agent gates fail open | the I1.g GREEN builder: AC-10 asserts the decision (`#early-look`); row 3 is re-evaluated in row 6b's triage (L507) | 2026-11-30 |
| 0902-r1-B1 | [[bsd-0902-c4e81660]] | BULLSHIT | SA-10 | bug_registry#bug-418 | read | salience-miss | seen-failing takes any table cell as a test's error (`_short_row_error`, `_error_text`): a row of `test_foo` and `AC-3` passes | rule 7's one mechanical check cannot fail for a test listed beside its AC | checks.py owner (L370): bug-454 in 0.94.0's commit-check group; does not hold 0.90.2 (L406) or 0.93.1 (L573) | 2026-11-30 |
| 0930-CF1 | [[2026-12-07-pattern-generated-config-ahead-of-runtime]] | CLASS-FIX | - | - | - | - | generated config (hooks, agent tool lists) names a capability the executing runtime (deployed `rmx`, the running session) lacks: bug-492, 0930-B1, green-0930w's open 1 | every call through the entry fails, or an agent runs with no rmx tool, until a deploy or restart | 0.94.0 (L525 Q248 deferred it from 0.93.0), with 6b's G14 (bug-492); POP row 6b | 2026-12-07 |
| 634-B1 | [[bsd-634-f44fe83c]] | BULLSHIT | SA-1, SA-3 | finished-bugs#bug-498 | read | check-gap | `query --explain` moved to `_bounded_read`: a writer busy past 2 s gets a stale snapshot answer, and the CLI prints no busy; undoes bug-498's `af799c96` | `rmx query --explain` silently returns pre-write results during any long write | fix-634 (daemon read area), before its merge: a bounded writer wait refusing with `WriterBusy` (ok false), never a snapshot answer; RED's held-writer test through the CLI | 2026-12-08 |
| 634-B2 | [[bsd-634-f44fe83c]] | BULLSHIT | SA-3 | finished-bugs#bug-416 | not-reached | retrieval-miss | five ops newly read through `_read_with_fallback` are missing from `LIVE_COPY_MS`: `test_every_read_op_is_timed_on_the_live_catalog` is red at `f44fe83c` | merging turns master's suite red (the 4th sighting of the mechanism; the PATTERN question is with the user) | fix-634, before its merge: five `private` entries plus `PRIVATE_OP_RUN` args; run the file | 2026-12-08 |
| 634-B3 | [[bsd-634-f44fe83c]] | BULLSHIT | SA-6, SA-3 | bsd-0910-fb4ae5f9#b1 | not-reached | retrieval-miss | the class guard walks `CLI_OPS` only (misses `snapshot_read`) and passes any variable bound, so `_read_with_fallback`'s default branch; 5 plants, 0 named | a new unbounded cli-pool read passes the guard; the summary's claim is false | fix-634, before its merge: walk `CLI_OPS` and `INPROC_OPS`, model the default branch, bug-633's 13 ops allow-listed; RED's plants | 2026-12-08 |
| 342-B1 | [[bsd-342-47fd7f4f]] | BULLSHIT | SA-10 | impression_bsd_ledger_2026_10_14#imp-remedy-guards-unpinned | not-reached | retrieval-miss | `gmd_syntax.py` in the `gmd` and `sessions` derive sets is mutation-invisible (`95767b27`: 182 tests pass); the 2nd sighting of `imp-unpinned-defensive-guard` | the gap green named comes back with no test failing; an edge-pattern edit then raises no `behind_code` | the 34.2 owner, before the merge: a `test_derive_pass_identity.py` case seen failing on `95767b27` (red-342) | 2026-12-08 |
| 0940-CF1 | [[2026-12-08-pattern-merge-turns-an-unrun-test-red]] | CLASS-FIX | - | - | - | - | a merge turns a test red outside its task's run, mostly a repo guard a task run skips (bug-416, bug-699, bug-701, 634-B2) | master's suite is red between a merge and the release's full suite; 0.93.2 shipped one | L608: task runs run the repo guards by default (lane scripts, lane-verify, briefs), RED and GREEN; POP row 6b; holds 0.94.0 | 2026-12-08 |
| 680-B1 | [[bsd-680-fc495c90]] | BULLSHIT | SA-1 | 2026-12-07-pattern-generated-config-ahead-of-runtime#root | injected | check-gap | the `template-versions` unit is live at the merge (the leg reads the dev tree's table) while deployed 0.93.1 has no such builtin: `rules builtin` exits 1, so every commit reads `fail` (0930-CF1's mechanism) | every agent commit and lead merge gets a false fail and "fix it and amend" until 0.94.0 deploys | the lead: merge the check part (chg-lc's round after 680-B2) in the 0.94.0 deploy step (closes on that sha); CF2 takes the unknown-builtin exit (126/127) and a compile refusal of a unit whose builtin rmx lacks | 2026-12-08 |
| 680-B2 | [[bsd-680-fc495c90]] | BULLSHIT | SA-10 | impression_bsd_ledger_2026_10_14#imp-remedy-guards-unpinned | injected | check-gap | `builtin_template_versions`' `.md` filter, removal guard and commit-not-work-tree reads survive together (mutant A, 4 passed); no merge state | a bump with its row only unstaged would pass the class guard with every test green; a template removal or an `__init__.py` edit would be stopped | fixed `d7b17d95` (bsd-350's `#confirm`: mutant a4's four gates each killed by its own state); closes when that sha reaches master in the deploy-step merge, with 680-B1 | 2026-12-08 |

<!-- gmd:view-end -->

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
