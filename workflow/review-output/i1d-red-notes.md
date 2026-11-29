---
gmd: "0.1"
id: i1d-red-notes
title: "I1.d RED notes for GREEN: tests by AC, E lines at the RED sha, mutations, traps"
tags: [red-notes, plan-32, i1, instructions, skills, gate, preload]
metadata:
  node_type: report
  created: 2026-11-26
  author: red-i1d
---

# I1.d RED notes {#root}

rel: depends-on -> [[task-I1.d-first-skills]]
rel: depends-on -> [[task-I1.b3-dispatcher]]
rel: depends-on -> [[agent-brief-red-wave-1126#mutations]]

RED tests on branch `task-I1.d-first-skills` (clone `/Volumes/littlebig/refmatrix-red-i1d`, base
`c8d9432e` = master `51dc7c86` + I1.b3 `7b6c8bef`). Tests only; no `src/` change. Lane logs
(`scripts/lane-local.sh`): `workflow/review-output/i1d-red-r6.log` (final), `-r5.log`, `-r4.log`.
The scratch stand-in GREEN and its mutants live on throwaway branches (`scratch-i1d-*`,
`mut-i1d-*`) that are never merged. {#where}

## How the tests drive the code {#how}

- **Sandbox.** Every behaviour test is a per-test sandbox project holding the clone's package
  (the packaged layer) and this checkout's local layer (`iu.install_checkout_local`, which
  copies every local unit the compiler's loader sees), compiled by a real `install-hooks
  --apply`, the block rendered with the b3 events (`iu.dispatch_hooks`).
- **The command.** `iu.fire_every_entry` fires every dispatcher entry the event renders for the
  call by `/bin/bash -c`, envelope on stdin; an event with no entry contributes nothing, so a
  project whose units do not exist yet answers "not gated" (the RED reason, never a fixture
  error). `iu.delivered` takes the one answer; two entries answering one call fail.
- **Which gate.** A gate is found by its `from:` (`<skill>#<anchor>`), never by its unit id;
  the reason's `[rmx <label>: <id>]` labels are mapped back to `from:` values.
{#how-body}

## E lines at the RED sha {#elines}

All on `i1d-red-r6.log` (sha `049e6119`): 48 failed, 89 passed over `tests/test_instruction_units.py` and `tests/test_hooks.py`. The 48 are all new I1.d cases; the 89 are the 77 existing tests (all green) and 12 new cases green at base. "green at base" rows are `pass`
envelopes or planted cases: correct at base by design; the mutation table shows what each kills.
{#elines-lead}

| test | AC | E line at RED | passes when |
|---|---|---|---|
| `test_first_skills_are_units[<7 skills>]` | AC-1 | `skill <id> (<layer>) is not at <path>` | each skill is a skill unit in its layer, within its limit, binds `SubagentStart who: agent:<type>` for exactly its preloads, its gate(s) are one trigger each with `from: <id>#<anchor>` and the table's tool/who/where/mode/fallback; packaged files carry `metadata.version: 1.0.0` and have a copy under `.claude/skills/` |
| `test_practice_tdd_names_its_slots` | AC-1 | `no practice manifest at src/refmatrix/templates/practices/tdd/practice.md` | `practice.md` id `practice-tdd`, version 1.0.0, anchors `{#dispatch-red-green}` `{#mutation-loop}`, a line putting each in its slot |
| `test_this_checkouts_local_units[no-local-units]` | AC-1 | `this checkout has no local units …` | the local units exist; then one case per envelope, runner + generated command |
| `test_first_skills_gate[<11 fire cases>]` | AC-1, AC-5, AC-10 | `<case>: not gated (no dispatcher output; want [...]). Compiled gates: []; PreToolUse entries: 0` | the gates fire in order, whole, within `instruction_pre`, `gated` rows; the retry prints nothing and writes `suppressed_once` |
| `test_first_skills_gate[<9 pass cases>]` | AC-1, AC-5 | green at base | none of the seven skills' gates answer them |
| `test_context_skills_take_their_fallback[brief\|lane-verify]` | AC-10 | `no compiled gate from \`<id>#checklist\`: []` | compiled `mode: context, fallback: gate`; with CONTEXT_VERIFIED off, a deny with the checklist, then the retry passes |
| `test_version_edit_reaches_one_context[main-store]` | AC-5 | `main-store: no deny at all (want release-deploy#checklist-release): None` | the release gate alone |
| `test_version_edit_reaches_one_context[subagent-store\|main-nostore]` | AC-5 | `…: no deny at all (want version-edit): None` | I1.c's `version-edit` deny alone, no `gated` row (needs I1.c, [[#trap-i1c]]) |
| `test_gate_fixtures_pin_who_and_where[<6 gates>]` | #risks 6 | `no gate unit from \`<skill>#<anchor>\`` | each `who`/`where` has a pass fixture differing from a fire fixture only there |
| `test_agent_gates_rank_brief_first` | AC-5 | `no gate unit from \`brief#checklist\`` | priority brief > dispatch-red-green > bsd-pass |
| `test_bsd_pass_gates_both_spellings[ch-bsd\|refmatrix:ch-bsd]` | #risks 3 | `<name>: bsd-pass#checklist-lead is not among the gates []` | bare and namespaced ch-bsd both carry bsd-pass |
| `test_bsd_pass_gates_both_spellings[ch-bsd-helper]` | #risks 3 | green at base | a near name does not |
| `test_preload_lists_match_skill_binds` | AC-11 | `` `bsd-pass` is preloaded in []; the spec's list is ['ch-bsd'] `` | binds and `skills:` lines agree both ways, equal the spec's lists, practice skills first, each list < 24,000 B |
| `test_a_packaged_file_is_one_graph_node[agent]` | AC-2 | `agent: the store holds 2 docs for one packaged file … [('gmd-curator', …/templates/agents/gmd-curator.md), ('src/refmatrix/templates/agents/gmd-curator.md', …same path)]` | one doc entity per file ([[#trap-ac2]]) |
| `test_a_packaged_file_is_one_graph_node[skill]` | AC-2 | `packaged skill not shipped: no src/refmatrix/templates/skills/brief/SKILL.md` | as `[agent]` once brief ships |
| `test_bsd_pass_is_the_one_home[bsd-pass]` | AC-3 | `skill \`bsd-pass\` is not at …` | the six table lines verbatim (pinned in `tests/fixtures/instruction_units/i1d/`) and F4's sentence |
| `test_release_deploy_checklists_carry_their_rows[checklist-*]` | AC-4 | `skill \`release-deploy\` is not at …` | each checklist names its literals; `status --short` before `--ff-only` (Q57) |
| `test_rule_sources_point_at_their_skill[<7 sites>]` | AC-7 | `<file> <site> does not name the skill \`<id>\`` | each site keeps its anchor and names its skill; ch-bsd.md no longer holds the table |
| planted cases (`[planted-changed-cell]`, `[planted-dropped-item]`) | rule 5 | green at base | the guards can fail |
| `tests/test_hooks.py::test_briefing_names_the_mcp_tool_first` | AC-6 | `the briefing does not name the MCP tool \`rmx_focus_note\`` | `rmx_focus_note` first, the Bash form after it as the fallback when no server is connected |

{#elines-table}

## Mutations {#mutations}

Run on a scratch stand-in GREEN (minimal skills, gates, agent lines, pointers and the C12 line,
written by RED on `scratch-i1d-*` only, to prove the tests can pass and can fail). Its baseline
fails only `test_first_skills_gate[agent-ch-bsd|agent-namespaced-ch-bsd]` (I1.b3 B2, fixed upstream: [[#trap-pack-order]]),
the I1.c-dependent `test_version_edit_reaches_one_context` cases and AC-2. Each mutant is one
commit on its own branch, run on the lane; restored by `git checkout` of the scratch branch.
{#mutations-lead}

| # | mutation | killing test(s) (new failures vs the scratch baseline) |
|---|---|---|
| M1 | the briefing names the Bash form before the MCP tool | `test_briefing_names_the_mcp_tool_first` |
| M2 | `bsd-pass` removed from `ch-bsd.md`'s `skills:` line | `test_preload_lists_match_skill_binds` |
| M3 | brief's gate `from: brief#root` | `test_first_skills_are_units[brief]`, `test_first_skills_gate[agent-fg\|bg\|fork]`, `test_context_skills_take_their_fallback[brief]`, `test_gate_fixtures_pin_who_and_where[brief#checklist]` (the compile does NOT refuse when the root is under 2,000 B: [[#trap-m3]]) |
| M4 | mutation-loop's `unless: tests/` removed | `test_packaged_unit_fixtures[mutation-loop-gate/pass[0]]`, `test_first_skills_gate[sed-i-test-path]` |
| O1 | brief's gate `who: main` → `any` | `test_first_skills_are_units[brief]`, `test_first_skills_gate[agent-from-subagent]`, `test_packaged_unit_fixtures[brief-gate/pass[0]]` |
| O2 | the release gate's `where: store` dropped | `test_first_skills_are_units[release-deploy]`, `test_first_skills_gate[version-main-nostore]`, `test_this_checkouts_local_units[release-version-gate/pass[1]]` |
| O3 | brief / dispatch-red-green gate priorities swapped | none at first (b3 packs by id: [[#trap-pack-order]]); case added: `test_agent_gates_rank_brief_first` (fails on the mutant, passes on the scratch) |
| O4 | `_outcome` ignores the fallback while CONTEXT_VERIFIED is off (src, b3 code) | `test_context_skills_take_their_fallback[brief\|lane-verify]`, `test_first_skills_gate[agent-*\|test-run-main\|lane-script-main]`, `test_packaged_unit_fixtures[brief-gate/fire[0]]` |
| O5 | lane-verify's `SubagentStart` bind for ch-bsd removed (the agent line kept) | `test_preload_lists_match_skill_binds`, `test_first_skills_are_units[lane-verify]`, `test_this_checkouts_local_units[lane-verify/fire[2]]` |
| O6 | bsd-pass's gate matches `^ch-bsd$` (namespaced lost) | none at first (the namespaced gate case already fails on b3's order); case added: `test_bsd_pass_gates_both_spellings[refmatrix:ch-bsd]` (fails on the mutant `i1d-mut-O6b.log`, passes on the scratch `i1d-scratch-r6.log`) |
| O7 | the GATE row dropped from bsd-pass's table | `test_bsd_pass_is_the_one_home[bsd-pass]` |
| O8 | `status --short` dropped from the deploy checklist | `test_release_deploy_checklists_carry_their_rows[checklist-deploy]` |
| O9 | `once_suppresses` always False (src, b3 code) | `test_first_skills_gate[<every fire case>]`, `test_context_skills_take_their_fallback[*]` |
| O10 | ORCHESTRATION `#release` pointer line removed | `test_rule_sources_point_at_their_skill[orchestration#release]` |

{#mutations-table}

## Traps for the lead {#traps}

- **Pack order: I1.b3 B2, fixed upstream.** On `7b6c8bef`, `instructions.fire` packs in
  compiled-table (id) order: `_decide_each` decides one entry at a time and nothing re-sorts
  (D6 says by priority), so the ch-bsd Agent call comes out brief, bsd-pass,
  dispatch-red-green. This is i1b3-r1-B2 ([[bsd-i1b3-r1-7b6c8bef]]); green-i1b3 folded it at
  `7512cb94` (sort by precedence, -priority, id before pack). E line of
  `test_first_skills_gate[agent-ch-bsd|agent-namespaced-ch-bsd]` against a stand-in GREEN on
  `7b6c8bef`: "I1.b3 B2, fixed upstream". The cases stay as written; they pass once I1.d is
  rebased onto I1.b3's fixed merge (lead, 2026-11-26). {#trap-pack-order}
- **I1.c dependency.** `test_version_edit_reaches_one_context[subagent-store|main-nostore]`
  expect I1.c's unit id `version-edit`; they stay red on an I1.d branch without I1.c. The lead
  orders the merges or rebases GREEN. {#trap-i1c}
- **Shared test.** `test_this_checkouts_local_units` is named by I1.c AC-1 and I1.d AC-1. Mine
  is parametrized over the local layer as the loader sees it, with a failing
  `[no-local-units]` case when it is empty; red-i1c was asked to agree one definition (no
  answer by the RED sha). red-i1c's branch (`5bedf8b0`) defines its own
  `test_this_checkouts_local_units(uid)`, `install_checkout_local` and `checkout_local_files`
  in the same files, and makes the same two harness changes as [[#trap-harness]] (its `pass`
  check also reads the ledger, stronger than mine). At merge keep ONE of each, I1.c's; my
  gate tests only need `install_checkout_local(proj)` to copy the local layer. A plain merge
  can leave two `def`s, and Python keeps the last one without a word. {#trap-shared-test}
- **Two harness changes the first packaged units force.** (1) `test_apply_compiles_local_units`
  now accepts packaged unit ids beside `LOCAL_SAMPLES` (any shipped unit broke its equality).
  (2) a `pass` envelope through the command now means THIS unit's label is absent: brief's gate
  answers every Agent call, so `bsd-pass-gate`'s pass envelope was answered by brief. Both were
  seen on the scratch run. {#trap-harness}
- **AC-2.** In a sandbox with no ignore file, syncing the source alone gives TWO doc entities
  with the same path: one named by the GMD id (`gmd-curator`), one by the relative path
  (`src/refmatrix/templates/agents/gmd-curator.md`). The `.claude/` copy is not walked (hidden
  dir), and re-including `.claude/skills` / `.claude/agents` in `.refmatrix_ignore` did not
  bring it in either, so that config was dropped. Per the spec this puts AC-2 on the large path
  (ingest); it may be every GMD file, not only packaged ones (a likely bug row, family
  graph-consistency; bug-266 is a sibling shape). The live dev tree ignores both `.claude` and
  `src/refmatrix/templates`, where the pair has zero docs; that config is not tested.
  {#trap-ac2}
- **M3's premise.** The compile refuses a root-pointed gate only when the skill's root section
  is over 2,000 B; for a short skill it compiles. The inventory test pins `from:` exactly and the
  gate test pins the compiled text to the skill's anchored section. {#trap-m3}
- **Contracts the spec leaves open, pinned here:** skill bytes are the whole `SKILL.md` file
  (frontmatter included); gate unit ids are free (found by `from:`); bsd-pass is the lowest of
  the three Agent gates and the only one that may become a pointer; brief and
  dispatch-red-green gate the foreground, background and fork forms (a fork gets no preload but
  is gated); a skill with no preload (brief, release-deploy) has no `SubagentStart agent:` bind
  but needs some bind; the deploy gate is pinned on the literal `git -C ~/refmatrix pull`
  (`cd ~/refmatrix && git pull` and `$HOME`-expanded forms are not); lane-verify's "test run"
  is pinned as `python -m pytest …` and `scripts/lane-*.sh`; mutation-loop's "outside the test
  paths" is `tests/`, and "tracked" is not tested (no `when:` state reads it); practice.md's
  slot shape (an anchor per unit, a line naming the slot and the unit); AC-4's literals; AC-6's
  "fallback" wording (`connected`, `fallback` or `fall back` between the two forms).
  {#trap-open}
- **I1.c's D3 and the release gate's fixtures.** Once a file tool is judged at its
  `file_path`'s directory (I1.c D3), a `where: store` Edit fixture needs a `file_path` inside
  the fixture's state directory; the scratch used a relative `pyproject.toml`, which works only
  while `cwd` is judged. Ruled L278 (8), master `5a0682d7`: I1.c D3 resolves a relative
  `file_path` against the envelope's `cwd` before judging its directory (option a); I1.c GREEN
  owns it, red-i1c adds the case; no I1.d test change. {#trap-d3}

## L303 additions {#l303}

On the RED branch merged with green-i1d's `7b57401d`; tests at `bfc63e94`. Lane
`i1d-red-l303.log` (three files): 4 failed, 297 passed. The 4 are the two `version-edit` cases
(I1.c's, L278) and the two `skill-self-audit` pins below; the three premise tests pass. {#l303-lead}

- **G3/G4 (green's survivors):** `test_a_removed_gmd_anchor_leaves_no_entity[sync|reingest]`, through
  `rmx sync --files` / `rmx ingest <project>` on a sandbox daemon. Green at `bfc63e94`; on a
  combined G3+G4 mutant (`6ea7c6cf`, `i1d-mut-green-G3G4.log`) both fail: "the removed anchor
  `xdoc#beta` survives". `[sync]` reaches only `sync._sync_one` (G3), `[reingest]` only
  `ingest._ingest_markdown_gmd` (G4). {#l303-g3g4}
- **No-unit premise:** `build_no_unit_site` (the package minus every packaged unit file, plus
  `ships`) for `test_check_compiled_file_absent[zero-units]`,
  `test_check_classes[sidecar-stale-removed]` (keeps the one packaged rule) and
  `test_instruction_entries_follow_the_recorded_option[tool-units-post-fallback]` (rendered by the
  child's `--apply --instructions`, read from `settings.json`). {#l303-no-unit}
- **self-audit id:** a skill's unit id IS its GMD `id:` (`instructions._parse`), so both become
  `skill-self-audit`; the skill keeps its name `self-audit` (directory, `name:`, the agents'
  `skills:` lines). `test_first_skills_are_units[self-audit]` pins the id and the name; AC-11 keys
  skills by name; `test_packaged_skill_ids_do_not_collide` (plus a planted case) guards every
  packaged skill id against the repo's GMD ids. E line at `bfc63e94`: "unit/GMD id
  'self-audit' … want 'skill-self-audit'". {#l303-self-audit}

## L329 fold (bsd-i1d r1) {#l329}

Base green-i1d `f0ad0042` (code `cea912ae`, I1.c merged); tests at `483cfd01`. Lane
`i1d-fold-red.log` (test_instruction_units, test_hooks_reproducible, `--timeout=900`): 9 failed,
353 passed, every failure a new case for its named reason. Mutants `c1ce1d92` (never merged),
`i1d-fold-mut.log`: 9 failed. {#l329-lead}

| case | finding | E line at `cea912ae` / mutant result |
|---|---|---|
| `test_first_skills_gate[version-sed-main-store]` | B1 | labels `['mutation-loop#checklist']`, want the release checklist (which must carry OPEN.md and bsd-tally.py) |
| `…[version-multiedit-main-store]`, `…[version-write-main-store]` | B1 | not gated |
| `…[version-sed-subagent]`, `…[sed-unrelated-file]`, `test_version_edit_reaches_one_context[subagent-sed-store]` | B1 / AC-5 | green at base; killed by the mutants "version-edit loses its Bash bind" and "mutation-loop's sed bind dead" |
| `test_a_plain_markdown_file_keeps_its_path_name` | G1 | green at base; killed by bsd-i1d's 11ab57f3 (`if True:`): docs/b/README.md gains a doc `readme` |
| `test_a_path_ref_resolves_to_its_gmd_doc[context\|link]` | S1 | anchor None; `no entity named 'docs/sdoc.md'` |
| `test_check_classes[init-then-check]` | S2 | the installed ch-bsd's `skills:` is `[]` |
| `test_first_skills_gate[deploy-pull-abs-home\|deploy-pull-cd]` | M1 | not gated (the absolute spelling is read from deploy-from-master, so no user name in the test) |
| `test_bsd_pass_is_the_one_home[bsd-pass]` | M4 | item 5 lacks `prior`, `reach`, `class` |

{#l329-table}

Traps: S2 covers ch-bsd only (the ruling's scope); the other agent templates' preloads stay
H1.c's. The release gate's `#lead` wording ("first Edit") has no test. {#l329-traps}

## Not tested by RED {#not-tested}

AC-8 (a real spawned agent quoting its preloads, P11's script; the lead's or GREEN's run), AC-9
(the 30-day replay record), AC-3's and AC-4's summary mappings (the lead reads them), and AC-7's
`./scripts/lint-gmd.sh` exit 0 (the repo gate). {#not-tested-body}
