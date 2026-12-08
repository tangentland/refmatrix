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

Branch `green-354`, code head `1346fad3`, merged with master for brief A1 at `b75dff0b` (no code
change in the merge). Upstream gmd `9f064f5` (branch `green-354` of the gmd clone, fast-forwarded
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
| exit1 | the `code == 1` branch off | `e1ba5090` | survived, 63 passed: **equivalent**. With the branch off, exit 1 falls to the catch-all `code != 0`, which raises the same `SectionError` carrying the toolkit's stderr; only the empty-stderr wording differs, and the gap test checks only that the toolkit is named, which both wordings do. The mutant did not change behaviour, so `exit1ok` below is the real pass-through mutant (lead A2) | `green-354-mut-exit1` |
| exit1ok | exit 1 read as success: the `code == 1` branch off and the catch-all narrowed to codes other than 0 and 1, so stdout is parsed (spec mutants 6, 9) | `0d5633cb` | 16 tests, among them `test_read_refuses_what_it_cannot_address[unknown-anchor]` and `[no-anchor]`: E `the toolkit's reason "an empty anchor; ..." is not passed on: ... printed no JSON object on exit 0`; R6's 4 cases, R10 `held`, my `[refusal-on-stderr]` | `green-354-mut-exit1ok` |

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
names). (4) The timeout path (D3: kill the session, name the candidate) and the spent-budget
refusal have no test: there is no budget knob short of the 25 s declaration, and the test rules
forbid waiting it out. {#spec-issues-body}

## Self-audit {#self-audit}

```
SA-1 real:     python -m refmatrix.cli section read bug_registry#bug-548 (this clone) ->
               "rmx section: workflow/bug_registry.md:2184-2195 #bug-548 1259 B sha
               902bca5f54ec", 0.45 s; the four live calls in #live-check
SA-10 power:   GREEN: RED's E lines are red-354's (#e-table); my test fails for its reason under
               its mutants: [missing-key] at 2f634578 E "missing-key: exit 0";
               [usage-before-the-toolkit] at e9c989c9 E "exit 1 ... no GMD toolkit";
               [refusal-on-stderr] at 0d5633cb
SA-8 handoff:  the timeout and spent-budget paths untested -> spec issue 4, for the lead;
               bug-614 second sighting -> the lead bumped it (seen 2); bug-687 (the commit
               check ran refmatrix's units in the gmd repo) -> logged by the lead
```

{#self-audit-body}
