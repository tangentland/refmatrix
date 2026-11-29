---
gmd: "0.1"
id: impl-task-I1.d-first-skills
title: "Implementation summary: task-I1.d, the first seven skills, their gates and preloads, C12, bug-334"
tags: [implementation-summary, plan-32, i1d, skills, gate, preload, bug-334]
metadata:
  node_type: summary
  created: 2026-11-26
  author: green-i1d
---

# I1.d GREEN summary {#root}

rel: implements -> [[task-I1.d-first-skills]]
rel: depends-on -> [[agent-brief-green-i1d]]
rel: depends-on -> [[i1d-red-notes]]

GREEN on branch `task-I1.d-first-skills` (clone `/Volumes/littlebig/refmatrix-green-i1d`), base
master `b0bda1c5` with RED merged at `a8fbe7b0`. Commits: `dc2afd62` (the skills, gates,
preloads, artifacts, C12), `a42436cf` (AC-7 pointers), `a4419f5d` (AC-2, bug-334). {#where}

## What was built {#built}

| Skill | Layer | File | Gate unit (`from:`) | Preloaded in |
|---|---|---|---|---|
| `release-deploy` | L | `.claude/skills/release-deploy/SKILL.md` | `release-version-gate` (`#checklist-release`), `release-deploy-gate` (`#checklist-deploy`) | none |
| `lane-verify` | L | `.claude/skills/lane-verify/SKILL.md` | `lane-verify-gate` (`#checklist`, context, fallback gate) | ch-test-engineer, ch-implementer, ch-bsd |
| `brief` | T | `templates/skills/brief/SKILL.md` | `brief-gate` (`#checklist`, context, fallback gate) | none |
| `bsd-pass` | T | `templates/skills/bsd-pass/SKILL.md` | `bsd-pass-gate` (`#checklist-lead`) | ch-bsd |
| `self-audit` | T | `templates/skills/self-audit/SKILL.md` | none | ch-implementer, ch-test-engineer, ch-architect, ch-bsd |
| `dispatch-red-green` | P `dispatch` | `templates/practices/tdd/skills/dispatch-red-green/SKILL.md` | `dispatch-red-green-gate` (`#lead`) | ch-test-engineer, ch-implementer |
| `mutation-loop` | P `proof` | `templates/practices/tdd/skills/mutation-loop/SKILL.md` | `mutation-loop-gate` (`#checklist`, any context) | ch-test-engineer |

{#built-table}

- Gate priorities: release gates 80, `brief-gate` 70, `dispatch-red-green-gate` 60,
  `bsd-pass-gate` 50, `lane-verify-gate` 45, `mutation-loop-gate` 40. The three Agent gates
  together are 2,398 B of text; all three fit `instruction_pre` (6,000 B) whole.
- `practice.md` (id `practice-tdd`, 1.0.0) names both slots. The five packaged skills are
  copied to `.claude/skills/`, and the compiled table (14 units) and the sidecar are rendered
  by `hooks.render_artifacts`; `hooks.check_artifacts` on the clone is ok.
- `skills:` lines on `.claude/agents/{ch-test-engineer,ch-implementer,ch-bsd,ch-architect}.md`,
  practice skills first. Sizes (whole files): ch-test-engineer 14,262 B, ch-implementer 12,023 B,
  ch-bsd 13,137 B, ch-architect 5,462 B; all under 24,000 B.
- C12: `hooks.CLAUDE_BRIEFING` names `rmx_focus_note(text=...)` first and the Bash form after
  it, "when no refmatrix MCP server is connected".

{#built-notes}

## AC-3: the severity table moved unchanged {#ac-3}

`diff` of the table rows of `ch-bsd.md` `#severity-levels` at `b0bda1c5` against `bsd-pass`'s
table: identical (exit 0). bsd-pass also carries F4's sentence and the one-pass rules; the
trailing "consequence package, L213" citation was dropped from the packaged copy (an L-row is
a dangling citation in other projects; ORCHESTRATION's pointer keeps it). {#ac-3-body}

## AC-4: each checklist line and its row {#ac-4}

| Checklist line | Row / ruling |
|---|---|
| release 1: bump both files; major / minor | R163 |
| release 2: step 1b, OPEN.md -> CLOSED.md by `merge-base --is-ancestor`; open BULLSHIT/GATE holds | L217 |
| release 3: counts and `bsd-tally.py` lines in the body | L217 (F4 D2) |
| release 4: gate on merged master by E line | R163, R062 |
| deploy 1: `git -C ~/refmatrix status --short` first, name every differing file | Q57 = b |
| deploy 2: `--ff-only` pull | R163 |
| deploy 3: `daemon restart --relaunch`; second restart for a stop-path fix | R163, R038 |
| deploy 4: `version -v`, no `[DEV TREE]`; dist-info may lag | R163, R196 |
| deploy 5: `hub relaunch-fleet`; stale hub: `launchctl list`, `rmx hub stop`, one kickstart | R163, R036, R037 |
| deploy 6: `install-hooks --check`; `--apply --force` after backups | R163 |
| deploy 7: `/mcp` reconnect when `mcp.py` changed | R039 |
| deploy 8: `FatalException` in `daemon.stderr.log` | R045 |
| deploy 9: live check after backups | R163 |

{#ac-4-table}

## AC-2: bug-334 {#ac-2}

Measured first (L278 (5)) on a read-only copy of the live `catalog.read.duckdb`: 1,040 GMD
`.md` files carry doc entities in partition `refmatrix`; 964 have more than one; 907 are exactly
the pair {GMD id, relative path}. Cause: `_build_markdown_record` (the markdown semantic pass,
run by sync after the GMD route and by full ingest after `_ingest_markdown_gmd`) names its doc
by the relative path, while the GMD pass names it by `id:`. Fix: `ingest.markdown_doc_name`
names the markdown record's doc by the GMD id, so its links land on the GMD pass's doc. The
pre-GMD purge in `sync._sync_one` and `ingest._ingest_markdown_gmd` asked for the path-named
doc, which existed only as the twin; with the twin gone it would never purge a changed file,
and the GMD pass removes no stale nodes itself, so the purge is now keyed on any entity at the
path. Left: GMD ADRs (`_build_adr_record`, the ADR-number map keys on the path-named doc) and
GMD files with no `id:`; a path-shaped ref (`rmx context docs/x.md`) no longer resolves to an
authored GMD doc, which is named by its id. The live store keeps its twins until a reingest.
{#ac-2-body}

## Results {#results}

- RED's files at the base (`i1d-green-base`, `a8fbe7b0`): 48 failed, 126 passed, the same 48
  failures and E lines as RED's `i1d-red-r6`.
- RED's files on `dc2afd62` (`i1d-green-r1`): 11 failed, 209 passed: the two `version-edit`
  cases (I1.c, L278 (2)), the seven AC-7 sites and AC-2's two, which `a42436cf` and
  `a4419f5d` address.
- Verify set on `a4419f5d` (76 files: the I1.d files, every importer of `hooks`, `ingest` and
  `sync`, `test_repo_hooks_in_sync`, `test_hooks_reproducible`, the nine repo guards), three
  shards: `i1d-green-verify-0` 2 failed / 607 passed (the two `version-edit` cases);
  `-1` 1 failed / 600 passed / 1 skipped; `-2` 2 failed / 514 passed. The three non-I1.c
  failures are I1.b1/b3 tests whose premise, a project with no packaged unit, the shipped
  gates make false ([[#flags]]).
- GMD consumers outside the importer list (67 files that sync or ingest GMD):
  `i1d-green-verify-gmd0`, `-gmd1` (see the report).

{#results-body}

## Mutants {#mutants}

Each is a commit `refs/mut-i1d-green/<k>` on `a4419f5d`, made with a temporary index (the tree
is never edited), run on the file of its killing test. Logs `i1d-green-mut-<k>.log`.

| # | Mutation | Result |
|---|---|---|
| G1 | the briefing names the Bash form before `rmx_focus_note` (spec M1) | killed: `test_briefing_names_the_mcp_tool_first` |
| G2 | `markdown_doc_name` returns the path | killed: `test_a_packaged_file_is_one_graph_node[agent,skill]` |
| G3 | `sync._sync_one`'s pre-GMD purge keyed on the path-named doc again | **survived** 174 tests (bug216 e2e/rev4, bug241, sync_and_extras); probe: an edited GMD file keeps its removed anchor `xdoc#beta` |
| G4 | `_ingest_markdown_gmd`'s purge keyed on the path-named doc again | **survived** (no targeted file); probe: the same stale anchor after a full re-ingest |
| G5 | `bsd-pass` dropped from ch-bsd's `skills:` (spec M2) | killed: `test_preload_lists_match_skill_binds` |
| G6 | `brief-gate` `from: brief#root` (spec M3) | killed: `test_first_skills_are_units[brief]`, `test_context_skills_take_their_fallback[brief]` |
| G7 | `mutation-loop-gate` loses `unless: tests/` (spec M4) | killed: `test_first_skills_gate[sed-i-test-path]`, `test_packaged_unit_fixtures[mutation-loop-gate/pass[0]]` |
| G8 | `bsd-pass-gate` matches `^ch-bsd$` only | killed: `test_bsd_pass_gates_both_spellings[refmatrix:ch-bsd]`, `…[bsd-pass-gate/fire[1]]` |
| G9 | `release-version-gate` loses `where: store` | killed: `test_first_skills_are_units[release-deploy]`, `test_first_skills_gate[version-main-nostore]`, `…[release-version-gate/pass[1]]` |

G3 and G4 are GATE candidates: a killing test (sync, then full ingest, of a GMD file whose edit
removes an anchor; the anchor's concept is gone) is RED's to write. {#mutants-body}

## Flags {#flags}

1. **Three existing tests assume a package with no dispatchable unit:**
   `test_hooks_reproducible.py::test_check_compiled_file_absent[zero-units]`,
   `::test_check_classes[sidecar-stale-removed]`,
   `test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option[tool-units-post-fallback]`.
   Test-side, the same shape as RED's harness change (1). Consequence: every consumer's
   `--apply` now writes a compiled table, a sidecar and a PreToolUse dispatcher entry.
2. **The dev tree's `.claude/settings.json`** gains the PreToolUse dispatcher entry only when
   the lead runs `rmx install-hooks --apply` after the merge; `test_installed_hooks_match_generated`
   (skipped in clones) reads drift until then.
3. **GMD id collision:** the packaged skill `self-audit` has the GMD id of
   `workflow/SELF_AUDIT.md` (`self-audit`); the test pins the unit id. Not in lint scope, and the
   live tree ignores `src/refmatrix/templates`; a tree that walks both merges them on one doc.
4. **bug-334 left:** GMD ADRs, GMD files with no `id:`, path-shaped refs to authored docs, and
   the live store's existing twins (a reingest clears them).
5. **Not done:** AC-8 (a spawned agent quoting its preloads, P11's script) and AC-9 (`rmx rules
   replay` over the live ring): both read or spawn on the live side, which is the lead's.
   `release-version-gate`'s `new_string` match is unmeasurable in the ring (the ring drops
   `new_string`), so its replay will say so.

{#flags-body}

## Self-audit {#self-audit}

```
1 real:     in-process sync and full ingest on a throwaway store (mkdtemp): one doc `xdoc`,
            the removed anchor purged; on G3/G4 source the anchor stays. Gates: RED's tests fire
            every envelope through the generated dispatcher command.
2 wiring:   test_first_skills_gate enters via the generated PreToolUse entry (rmx rules fire);
            AC-2 via `rmx sync` on a sandbox daemon; AC-6 via `rmx install-hooks --apply`.
3 census:   doc-name writers for markdown: _build_markdown_record (fixed), _build_adr_record and
            the ADR upsert in ingest_path (left: ADR-number map), the GMD-pass fallback (plain,
            on failure). Purge-before-GMD sites: sync._sync_one, ingest._ingest_markdown_gmd
            (both fixed). Rule sites: AC-7's seven plus the overlays; CLAUDE.md is I1.h's.
4 bound:    no new call on a hot path; one frontmatter parse per markdown file; one indexed
            path query per GMD file (it replaced one name query).
5 busy:     no daemon read; AC-2 runs on a sandbox daemon (RED's test).
6 guard:    each gate's who/where has a pass fixture differing only there (RED's pin);
            G5-G9 show each binding field fails a test.
7 loud:     a bad unit refuses the compile (check_artifacts ok on the clone, 14 units).
8 handoff:  version-edit cases -> I1.c rebase (L278 (2)); G3/G4 killing test -> RED;
            three premise tests -> lead ruling; AC-8/AC-9 -> lead.
9 measure:  bug-334 count on a read-only catalog copy: 964 of 1,040 doubled; false would read
            ~0 doubled.
10 power:   RED's E lines at base matched r6; every mutant but G3/G4 fails a named test.
```

## L303 round {#l303}

RED's L303 additions (`bfc63e94`, notes `4533d032`) fast-forwarded in. `7063fc0d` renames the
packaged skill's GMD and unit id to `skill-self-audit` (the collision with
`workflow/SELF_AUDIT.md`); `name: self-audit`, the directory and the agents' `skills:` lines are
unchanged, and the compiled table is regenerated. `i1d-green-l303` on `7063fc0d`
(test_instruction_units, test_hooks_reproducible, test_hook_wiring, test_hooks,
test_repo_hooks_in_sync): 2 failed (the two `version-edit` cases, I1.c), 405 passed, 1
skipped. RED's `test_a_removed_gmd_anchor_leaves_no_entity[sync|reingest]` now kill G3 and G4
(RED's `i1d-mut-green-G3G4.log`). `i1d-green-verify-gmd1` on `a4419f5d` finished: 11 failed,
789 passed, 1 xpassed; all 11 are `test_bug179_anchor_parity.py` with "upstream GMD repo not
found at /Users/rmxtest3/claude_tools/gmd" or no memory dir on the slot (bug-297,
environmental). {#l303-body}

## L329 fold {#l329}

RED's fold tests `483cfd01`, the tool-set pin `be2f69ea` and the L331 S2 removal `8380c0a1`
merged at `2a69fc5e`; the fold code is `09470b8b`. B1: release-version-gate binds Edit|MultiEdit,
Write and a Bash in-place edit (version-edit's head) of the version line of `pyproject.toml` or
`src/refmatrix/__init__.py`, main session, store tree; mutation-loop's `unless` excludes a
version-line edit of `pyproject.toml` or a package's `__init__.py`. M1: release-deploy-gate binds
deploy-from-master's spellings. S1: `Store.resolve_entity` falls back to the file-level doc at a
path-shaped ref (`_doc_at_path_ref`). M4: bsd-pass item 5 names the four cells. S2 is H1.c1's
(L331); `templates/agents/ch-bsd.md` is untouched. Mutants F1-F7 (`refs/mut-i1d-green/F*`): all
killed. Verify set on `2a69fc5e` (259 files: every importer of `store`, the I1.d and I1.c
instruction files, the nine guards; AC power, `--timeout=900`): `i1d-fold-verify-0` 2432 passed,
1 skipped; `-1` 1 failed (bug-297, E lines identical to master), 2054 passed, 1 xpassed.
{#l329-body}
