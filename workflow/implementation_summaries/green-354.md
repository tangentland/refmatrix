---
gmd: "0.1"
id: task-354-green-summary
title: "Task 35.4 GREEN summary: the section verb rmx_section on the GMD toolkit"
tags: [task, feature, green, gmd, verbs, plan-35, bookkeeping]
metadata:
  node_type: summary
  kind: feature
  created: 2026-12-08
---

# Task 35.4 GREEN summary {#root}

rel: implements -> [[agent-brief-green-354]]
rel: evidence-for -> [[task-35.4-section-verb#red]]
rel: evidence-for -> [[task-35.4-section-verb#mutants]]
rel: depends-on -> [[task-354-red-notes]]

kind: feature

Branch `green-354`, code head `6627eedf` (A5 on A4's `3d502264`, below), before it `8e6a1b4d` (A3's deadline knob and tests on `1346fad3`; master merged
for A1, A2 and A3 at `b75dff0b`, `62c72bc5`, `f960b5d3`, no code in the merges). Upstream gmd `9f064f5` (branch `green-354` of the gmd clone, fast-forwarded
live by the lead, every lane slot synced): `lint gates: 86 cases pass`. No RED test was changed;
one test of my own was added beside them. {#lead}

## Orient {#orient}

- Recall (`--k 5`): `impression_bsd_doc_edit_is_graph_mutation` (an edit to a GMD doc is a graph
  mutation: the toolkit's drop gates, passed on verbatim); nothing on the verb itself.
- Context: `CLI_ACTIONS` (task 3.4/3.7 rows: an action twin CALLS its dispatcher verb);
  `tools/gmd/section.py` only as spec mentions.
- Registry by family: `generated-config` bug-679 (the mod's generated files behind their source:
  `modgen --write` run here, parity checked by the mod gates); `graph-consistency` bug-673 and
  bug-676 (the toolkit's edge owner and candidate write, fixed in 35.0). Nothing open on the
  verb's mechanism. {#orient-body}

## Upstream first {#upstream}

`9f064f5` on `8a9514f`: `attr get --json` prints `{anchor, kind, gmd, attrs, inline}` (pairs in
D2 order; `inline` re-read from the anchor line with lint's own grammar, since lint's `attrs`
merges the block into the inline dict); `attr set --json` carries `attrs`, the node's pairs after
the call (read back inside the lock on an apply; on a dry run the pairs the write would leave),
and `sha`, the section's sha after the call (the current one on a dry run or a no-op). The stream
rule is stated in the docstring; argv (unshifted), refusals on stderr and `--lock-wait` were
already 35.0's and are unchanged. 10 gate cases in `scripts/test-lint-gates.py`, 9 of which fail
on `8a9514f` (the 10th, `owner=` exit 2, is 35.0's and passes on both). Mirrored at `abaecf63`,
`tools/gmd/UPSTREAM` pinned to `9f064f5`; the lead's `check-gmd-vendor`: 0 findings. {#upstream-body}

## The source half {#source}

- `src/refmatrix/gmd_section.py` (new engine; imports `checks`, `ingest_gmd`, `subproc`,
  `envknob`, never `verbs` or `cli`): the tree (`tree_top`), the ref (`split_ref`), the doc-id walk
  (`collect_gmd_files` with `ignored=[]`, frontmatter peek; id, then `<project>/<id>`, then a GMD
  stem; ambiguity names the paths), the scope (`in_scope`: resolved path inside the tree, not
  under `.git/`, `.refmatrix/` or `~/.claude/projects/` by `$HOME` and by the password database),
  the toolkit (`find_toolkit`), the budget (R, L, T of D3), the run (`[python, toolkit, args,
  --json]`, cwd the tree, content on stdin, own session, killed on timeout naming any candidate),
  the mapping (exit 0: JSON with its keys checked; 1: `SectionError` with stderr whole; 2:
  `SectionArgsError`).
- `verbs.py`: `section` (thin; maps the two errors to `VerbError` / `VerbArgsError`), its
  `CLI_MAP` row `("section", "read")`, three `CLI_ACTIONS` rows, two `ACTION_DEFAULTS` rows
  (`replace` apply False, `attr_set` apply True); `writes={"replace","attr_set"}`,
  `idempotent_by` natural for both, `timeouts={"*": SYNC_DEADLINE_S}`.
- `cli/section_cmds.py` (+ its import in `cli/__init__.py`): `read`, `replace`, `attr-get`,
  `attr-set` in the `rules check` form (cwd's git top, `root=<top>/.refmatrix` never opened);
  `VerbArgsError` exits 2, `VerbError` 1, each `Error: <reason>` on stderr.
- `mod/src/generated/*` by `python -m refmatrix.modgen --write` (the new tool plus the schema
  hash line in each file); `docs/ARCHITECTURE.md` `cli-tree` by `scripts/gen-cli-tree.py`.
- Not changed: `ingest_gmd.py`, `store.py`, `daemon.py`, `verbs_host.py`, hooks, agent
  definitions. No instruction, skill, agent or hook text names `rmx section` or
  `mcp__rmx__section` (risk 1). {#source-body}

## Per RED row {#rows}

| row | the change that makes it pass |
|---|---|
| R1 | `_walk` (three steps), `resolve_doc` path refs, result fields `ref, doc_id, repo, path, toolkit`; CLI read prints `text` exactly and 1s D3's line |
| R2 | doc-level refusals in `resolve_doc` / `_walk` / `in_scope` / `tree_top`; anchor-level ones are the toolkit's stderr, passed whole (a ref with no anchor goes as `FILE#`) |
| R3 | `max_bytes` passed as `--max-bytes`; verb refuses a negative one (read, replace only: D3 says the others ignore it); CLI truncation line |
| R4 | `find_toolkit`: tree, then `~/claude_tools/gmd`, else refused naming both |
| R5 | `replace` argv (`--content-file=-`, `--base=`, `--apply`, `--drop-anchor=`, `--drop-edge=`); host row through the verb host |
| R6 | toolkit gates, exit 1, passed whole |
| R7 | the verb never checks `base` (the toolkit's no-op runs first) |
| R8 | upstream `attr --json`; `_check_attr_values` (no `=`, set and unset); toolkit exit 2 is `VerbArgsError` |
| R9 | `in_scope`; `repo` required for writes before any lookup |
| R10 | L from `RMX_SECTION_LOCK_WAIT_S` passed as `--lock-wait`; the toolkit's lock refusal passed on |
| R11 | the verb's signature and table rows; click dests `as_json`, `drop_anchor`, `drop_edge`, `content_file`, `values`, `unset`, `key`, `apply` |
| R12 | `writes` declares the two actions RED exempted |

{#rows-table}

**My test** (a gap RED left: an answer out of shape): `test_the_toolkits_answer_is_read_by_exit_code_and_stream`
in `tests/test_gmd_section_verb.py`, 5 cases: a stand-in toolkit (registered in
`workflow/test_mock_registry.md`) answering exit 1 with a result on stdout and the reason on
stderr; exit 1 with no reason; exit 0 missing a key; exit 0 with no JSON; and, with no toolkit,
`max_bytes=-1` is exit 2 (the verb's usage check runs before the lookup). {#my-test}

## Tallies {#tallies}

- `green-354-v1` (mini, `1346fad3`): `tests/test_gmd_section_verb.py`, `test_verb_parity.py`,
  `test_global_memory.py`, `test_docs_generated.py`, `test_mod_gates.py`,
  `test_import_layering_census.py`, `test_gmd_attributes_sections_views.py`: 457 passed, 8 failed.
  All 8 are `test_mod_gates.py`, E "the `claude` binary is not on PATH" (bug-614: the mini has
  no `claude`; an independent second sighting, reported to the lead).
- `green-354-modgates` (local lane `rmxtest4`, `b75dff0b`): `tests/test_mod_gates.py` 17 passed.
- `green-354-a3` (mini, `8e6a1b4d`): `tests/test_gmd_section_verb.py` 66 passed (A3's three tests
  among them).
- `RMX_DEV_PYTHON=.../.venv-eval/bin/python ./scripts/lint-gmd.sh` at `d74887f6`: 1942 files,
  0 errors, 0 warnings. {#tallies-body}

## Mutation table {#mutants}

Each mutant its own branch from `b75dff0b`, run on `tests/test_gmd_section_verb.py` only (mini).
The lazy imports `frontmatter_doc_id`, `frontmatter_type_refusal` (`gmd_section.py:183`, path
refs) and `collect_gmd_files`, `frontmatter_doc_id` (`:204`, the walk) name real functions
(`ingest_gmd.py:423`, `:292`, `:2651`); R1's `path` case reaches line 183 and its `doc-id`,
`project-id`, `stem` cases line 204, all passed in `green-354-v1`.

| mutant | change in `gmd_section.py` | sha | killed by | log |
|---|---|---|---|---|
| base | the verb reads the section and refuses a stale `base` before the toolkit (spec 4) | `c329e865` | `test_replays_are_no_ops[replace-stale-base]`: E `replace-stale-base: exit 1 ... base 000000000000 is stale` | `green-354-mut-base` |
| keys | the toolkit key check off | `2f634578` | `test_the_toolkits_answer_is_read_by_exit_code_and_stream[missing-key]`: E `missing-key: exit 0` | `green-354-mut-keys` |
| maxbytes | the verb's `max_bytes >= 0` check off | `e9c989c9` | `...[usage-before-the-toolkit]`: E `exit 1 ... no GMD toolkit` | `green-354-mut-maxbytes` |
| nodoc | the no-match refusal says only "no such doc" | `15bb361d` | `test_read_refuses_what_it_cannot_address[no-doc]` | `green-354-mut-nodoc` |
| exit2 | toolkit exit 2 mapped to a refusal | `9d6f6712` | `test_attr_get_and_set_by_ref[empty-value]` | `green-354-mut-exit2` |
| exit1 | the `code == 1` branch off | `e1ba5090` | equivalent (63 passed: with the branch off, exit 1 falls to the catch-all `code != 0`, which raises the same `SectionError` with the toolkit's stderr). The behaviour it targets, exit 1 not read as success, is mutant exit1ok's (`0d5633cb`), killed by tests/test_gmd_section_verb.py::test_read_refuses_what_it_cannot_address E the toolkit's reason "an empty anchor; ..." is not passed on: ... printed no JSON object on exit 0 | `green-354-mut-exit1` |
| exit1ok | exit 1 read as success: the `code == 1` branch off and the catch-all narrowed to codes other than 0 and 1, so stdout is parsed (spec mutants 6, 9) | `0d5633cb` | 16 tests, among them `test_read_refuses_what_it_cannot_address[unknown-anchor]` and `[no-anchor]`: E `the toolkit's reason "an empty anchor; ..." is not passed on: ... printed no JSON object on exit 0`; R6's 4 cases, R10 `held`, my `[refusal-on-stderr]` | `green-354-mut-exit1ok` |

| nokill (A3) | the timed-out toolkit's session is not killed (`os.killpg` off) | `43d3b6de` | `test_a_toolkit_that_outlives_its_bound_is_killed_and_its_candidate_named`: E `took 20.1s: the toolkit was not killed at its bound` | `green-354-mut-nokill` |

{#mutants-table}

## Live check {#live-check}

In this clone with the dev venv's `python -m refmatrix.cli`, no store, unbumped version:

- `section read plan-of-plans#queue`: 15,229 B returned (truncated at the 16,000 budget; the
  section is 25,628 B, the file 46,388 B), 0.43 s; stderr names `#queue-releases`, `#queue-notes`.
- `section read bug_registry#bug-548`: 1,259 B of a 343,010 B file, 0.45 s.
- dry-run `replace` of `#bug-548` with one word changed: a 1,435 B diff, `dry run base
  902bca5f54ec`, 3.27 s (two lint runs over the registry), the file unchanged.
- `attr-set bug_registry#bug-548 state=open owner=lead` on a 0.2 scratch copy in a scratch git
  tree: applied, 956 B of JSON, 0.53 s; its `sha` `25c3ee7aa981` equals the next read's. {#live-body}

## Spec issues {#spec-issues}

spec issues: (1) D3's key list for `set` holds for a change only: a `section set` no-op answers
`{changed, applied, base, sha}` with no `diff`, `graph`, `lint`, so the verb checks those three
only when `changed` (else R7 would be refused). (2) `#d3-attr-json` does not say what `attrs` is on
an `attr set` dry run; it is the pairs the write would leave (the lead read and accepted it). (3)
red-354's four rulings applied as made (the three lookups name `nodoc`, `fx/nodoc` and the stem;
the stem doc's `doc_id` is `stemonly`; the `attr-set` stderr line has no `base`; RED's click
names). (4) The timeout path and the spent-budget refusal had no test (no budget knob short of the
25 s declaration); closed by A3: `RMX_SECTION_DEADLINE_S` (`gmd_section.deadline`, unset = the
declared timeout), `test_the_deadline_is_the_declared_one_when_the_knob_is_unset`,
`test_a_toolkit_that_outlives_its_bound_is_killed_and_its_candidate_named` (4.5 s, the stand-in
sleeps 20 s), `test_a_spent_budget_is_refused_before_the_toolkit_runs` (3 s). (5) For any R from 4
to 14 s, D3's formulas give L = R - 4 and T = 1 s exactly, so the T < 1 s refusal compares with a
1e-6 tolerance; float noise would otherwise refuse at that boundary. {#spec-issues-body}

## A4: bsd-354's findings {#a4}

kind: bug fix (each row one agent, no red run; bsd-354 confirms the changed code). Code `3d502264`
on `839fed82` (master merged for A4). Run `green-354-a4` (mini, `3d502264`):
`tests/test_gmd_section_verb.py` and `tests/test_verb_parity.py`, 278 passed.

| row | fix | its test (mine, never inside RED's) |
|---|---|---|
| bug-690 (S1) | `in_scope` compares `(st_dev, st_ino)` along the parents with `<top>`, `<top>/.git`, `<top>/.refmatrix` and each home's `.claude/projects`; nested names compared case-folded; the doc returned under the tree's own spelling | `test_a_case_variant_of_a_forbidden_root_is_refused` [refmatrix, git, memory]: `.REFMATRIX/`, `.GIT/`, `PROJECTS/-p/memory/` with `repo=<HOME>/.claude` and a home toolkit present |
| bug-691 (S2) | `_spawn` kills and reaps the group on any `BaseException` out of the wait, then re-raises | `test_an_interrupted_write_kills_the_toolkit`: SIGINT to a CLI process; a stand-in that writes 3 s after it starts; the doc unchanged 4 s later |
| bug-692 (S3) | an `attr_set` first probes `attr get --json` (read-only); exit 2 there refuses "nothing was written", naming the toolkit; a malformed exit-0 answer to an applying write says "exited 0 (written, or no change)", names the missing keys and the toolkit, asks for a read | `test_an_older_toolkit_is_refused_before_it_writes` [attr_set, attr_get] with gmd `8a9514f`'s `section.py` and `lint.py`; `test_an_answer_out_of_shape_is_named_with_its_toolkit[write-lacks-keys]` |
| bug-693 (S4, ruling b) | the description and the timeout text say a replayed unset is refused naming its key | `test_a_replayed_unset_is_refused_naming_the_key`; the timeout test's `[attr-set-unset]` |
| bug-694 (M1) | the timeout text follows `apply`: a read or a dry run "nothing was written" | the timeout test's `[replace-dry-run]` |
| bug-695 (M2) | exit-0 stderr, less `section get`'s own two human lines, is `warnings` (the CLI prints each); D3's key types checked (a wrong one refused naming it and the toolkit); an exit 2 names the toolkit | `test_an_answer_out_of_shape_is_named_with_its_toolkit` [wrong-type, stderr-warning, exit-2] |

**A5 (bug-691, SIGTERM):** bsd-354's re-check found SIGTERM still left the toolkit running. `cli/section_cmds._call` now installs a SIGTERM handler that raises `Terminated` for the call's duration (main thread only; the old handler restored), so `_spawn` kills the group, and the CLI exits 143 naming it; `_spawn`'s docstring now says a signal reaches it only as an exception (SIGINT by default, SIGTERM where the caller raises; a verb host sent SIGTERM is not covered). `test_an_interrupted_write_kills_the_toolkit` runs [SIGINT, SIGTERM]. Code `6627eedf`; run `green-354-a5` (mini): `tests/test_gmd_section_verb.py` 80 passed.

The mod was regenerated for the description (`modgen --write`); the cli tree is unchanged
(`gen-cli-tree.py --check` ok). The stand-ins are on the registered row in
`workflow/test_mock_registry.md`. {#a4-body}

## Self-audit {#self-audit}

```
SA-1 real:     python -m refmatrix.cli section read bug_registry#bug-548 (this clone) ->
               "rmx section: workflow/bug_registry.md:2184-2195 #bug-548 1259 B sha
               902bca5f54ec", 0.45 s; the four live calls in #live-check
SA-10 power:   GREEN: RED's E lines are red-354's (#e-table); my test fails for its reason under
               its mutants: [missing-key] at 2f634578 E "missing-key: exit 0";
               [usage-before-the-toolkit] at e9c989c9 E "exit 1 ... no GMD toolkit";
               [refusal-on-stderr] at 0d5633cb
SA-8 handoff:  the timeout and spent-budget paths -> closed by A3 (spec issue 4);
               bug-614 second sighting -> the lead bumped it (seen 2); bug-687 (the commit
               check ran refmatrix's units in the gmd repo) -> logged by the lead
```

{#self-audit-body}
