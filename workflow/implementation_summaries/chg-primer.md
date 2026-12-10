---
gmd: "0.1"
id: chg-primer
title: "chg-primer: the primer through its own SessionStart entry, not a CLAUDE.md import (bug-740), written as typed edges (L625)"
tags: [implementation-summary, change, primer, hooks, context]
metadata:
  node_type: summary
  created: 2026-12-09
---

# chg-primer: one primer per session, written as typed edges {#root}

rel: implements -> [[agent-brief-chg-primer#root]]

kind: change

Branch `chg-primer`, from master `04609fc3`. Part A is `0680378e`, with the fix of the first
final run's failures in `2db57236` ([[#final-fixes]]). The registry row is `e52628e6`. Part B
is `a00a37d6`, form S per the lead's A1 (`8c91968b`). The first Part B, the edge-per-line form
of the original brief, was built in `0680378e` and replaced there ([[#part-b]]). {#lead}

## Orient {#orient}

- Memory recall ("primer SessionStart hook output", "SessionStart hook stdout dropped on
  non-zero exit"): `feedback_errors_fail_loudly_on_the_console`,
  `feedback_hook_exit_127_check_launcher_path` (it names `reference_hook_output_10k_cap`, the
  cap behind the 9,000 B bound). Nothing on the primer itself.
- Context lookup: `_claude_hook_block` (one definer, `hooks.py`), `build_primer` (called by the
  `primer` command only; no verb, `verbs.py` lists `primer` as a CLI-only command),
  `render_managed` read in the source. The store reads `build_primer`'s callers as `calls` rows
  and its callees as `called_by` rows (bug-549), which is the direction Part B renders.
- Registry, by mechanism (hook output, generated config, an import read before a rewrite):
  bug-740's own row only. No earlier row on an `@` import or a file Claude Code tracks.
  {#orient-body}

## Part A: the duplicate load (bug-740) {#part-a}

- `primer_context` is a hook flag: `HOOK_FLAG_DEFAULTS` (default off), the stamp
  (`.claude/rmx-hooks.json`, always recorded by `--apply`), and `rmx install-hooks
  --primer-context/--no-primer-context` (None keeps the recorded value).
- On, `_claude_hook_block` renders a SessionStart entry of its own, matcher
  `startup|resume|clear|compact`, whose command (`hooks._primer_context_cmd`) prints
  `<store>/PRIMER.md` with `awk`, no `rmx` process. A missing file prints nothing and exits 0.
  An unreadable one fails inside `_counted` (kind `hook`, hook `primer context`), so it is a
  `hook_failures.jsonl` row the SessionStart report says. Past 9,000 B
  (`PRIMER_CONTEXT_MAX_BYTES`) the print stops at the last whole line that leaves 64 B, and a
  closing line says `# [PRIMER.md cut at 9000 B: N of M lines not shown]`. The background regen
  is unchanged.
- Migration (`install`): with no `primer_context` in the stamp, the flag is on when the root
  `CLAUDE.md` has a line that is exactly `@.refmatrix/PRIMER.md`, off otherwise. A `CLAUDE.md`
  read error refuses the install before any write. On `--apply` the line is removed whatever
  the flag. The removal is a writer target (`primer_import_target`, kind `primer-import`),
  preflighted with the git hooks and the briefing and written by `compose.place`, the one
  writer. `decide` routes the kind through `_forced`, so the file is backed up to
  `<RMX_HOME>/backups/instructions/` before any write, and the plan line reads `write
  <CLAUDE.md> (its `@.refmatrix/PRIMER.md` line removed: the SessionStart hook prints the
  primer, bug-740); the previous copy is backed up to <path>`. It is skipped, and said, when
  the settings write is skipped (rmx hooks present and no `--force`). That is decided before
  the settings write, so the import never goes before the entry that replaces it. In a
  composed project the practice stance region's render of CLAUDE.md is stripped of the line
  too, or the composed write would put it back. Where the removed line stood between blank
  lines, one blank goes with it.
- `--check`: `check_all` adds `check_primer_import`, which fails the artifacts leg with the
  `compose.INSTALL_LINES` class `primer-import`: `drift     CLAUDE.md imports
  `@.refmatrix/PRIMER.md`: ...; `rmx install-hooks --apply --force` backs it up, then removes
  the line`. It is a class line because the hint census (bug-414) admits a printed `rmx` route
  only from a table whose hints a test follows. `test_every_install_hint_works` follows it in
  both project kinds (a plant added to `tests/test_composition.py`).
- Texts: the briefing's freshness list and its "Auto-generated context" entry (no longer "Add
  `@.refmatrix/PRIMER.md` to your project CLAUDE.md"), `primer.py`'s docstring, the `--out`
  and `--primer` help, `docs/INTEGRATION.md`'s hooks table (a row for the print entry), the
  glossary in `PROJECT_PROFILE.md`. `templates/agents/gmd-curator.md` never told anyone to
  import the primer, so it is unchanged.
- This repo: `CLAUDE.md` lost line 17 (the import) and line 16 (its hand-written HTML comment,
  which said the primer is never read without the include). `.claude/settings.json` and
  `.claude/rmx-hooks.json` were regenerated with the clone's `_claude_hook_block`,
  `_strip_rmx_hooks` and `search_hook_block` for the dev-tree root, under a throwaway HOME with
  HOME paths normalised (scratch `regen.py`). The emulation reproduced the committed file byte
  for byte before the flag was set. After it, `render_managed` against the file: 0 drift
  entries, one new entry (`SessionStart`, `startup|resume|clear|compact`). The mod's
  `hookargs.ts` by `python -m refmatrix.modgen --write` (`--check` exit 0), and the CLI tree in
  `docs/ARCHITECTURE.md` by `scripts/gen-cli-tree.py`.
- `mod/tests/hookargs.test.ts` pinned the four flag keys; it now lists `primer_context` too,
  as the brief puts the flag in `HOOK_FLAG_DEFAULTS`, which `hook_args` hands the mod.

{#part-a-body}

## Part B: the relational form, form S (L625, A1) {#part-b}

- The first build followed the original brief's B1-B3: one typed edge per line. The lead's A1
  replaced Part B with form S, and `a00a37d6` replaces that build. On the store copy it showed
  44 of 150 symbols in the budget, and its `mentions` edge nearly always named the biggest doc
  node (`ledger-rulings#rulings`).
- `build_primer(form=)`, `rmx primer --form relational|counts`, default `relational`. Same
  selection, order and budget, with the same cost per line (`len // 4 + 1`).
- Form S: a `# legend` of the codes the shown rows use, then one row per symbol in rank order:
  `#<rank> <symbol> [@<path>[:<line>]] <code>:<count> ... n=<cells>`. Codes, legend text,
  `relational_legend` and the row-id escaping (`_row_id`) are `context.py`'s, with no second
  table. Each stored linkage count is read from the symbol through `relation_code("concept",
  ...)` (bug-549's `direction_from_anchor`), so a stored `calls` count (the symbol's callers)
  lands on `cr` and a stored `called_by` count on `ce`. The A1 names this as the primer's D1
  fix ([[relational-context-form-2026-12#d1]]). The base counts form already read through
  `direction_from_anchor` (bug-549), so D1 was a PRIMER.md written before that fix; form S
  keeps the direction and also says it in the legend ([[#run-time]]). A linkage the table lacks gets
  `relation_code`'s own-letter code (`lead`, `deno`) and legend line.
- Cell order: `RELATION_CODES`' relation order (df, im, cr, ce, ip, mn, isa, rel), then the
  rest by code. The legend lists codes in the order the rows first use them.
- `@<where>` is the definition site: a `defines` row's first `linkage_evidence` line; else a
  defining entity's own `line` (its metadata, which the semantic units carry) with its file;
  else its path alone. A path inside the project is written relative to it. Evidence covers
  691 of the 26,254 `defines` rows on the store copy, so without the metadata fallback most
  rows would have no site. The A1 says "@<path>:<line> of its definition, when it has one";
  the path-only fallback is the one addition.
- Budget: a row enters whole, with the legend lines it adds, or not; the budget stops at the
  first that does not fit. The closing lines are `# [truncated by --max-tokens=N; showed K of
  M symbols]` and `# K of M symbols shown, ~T tokens`.
- Header: today's, plus one `# form: relational (S) ...` line stating the row shape. In the
  relational form the line "orientation (NAME(total_refs) linkage:count …)" reads
  "orientation (one row per symbol, its cells in the legend)". The counts form's header is
  byte-for-byte today's.

{#part-b-body}

## Census of sites {#census}

- What reaches a session: the CLAUDE.md import (removed by the migration), the new print
  entry, nothing else. `src/` reads `PRIMER.md` nowhere else (`grep -rn "PRIMER.md\|rmx primer"
  src`). `scripts/score-injection-blocks.py --primer` tokenises the file's text, and the names
  and `path:line`s are still in it.
- Writers of `primer_context`: `install` (from the option, the stamp, or the migration) and
  `record_flags` through `hook_opts`. Readers: `render_managed` (`--check`, the composed
  path's announce check), `_install_claude_hooks`, `hook_args` (the mod).
- `build_primer`'s callers: the `primer` command and the five primer tests. The one test that
  read the counts form (`test_primer_counts_read_from_the_concept`) now passes
  `form="counts"`. Direction sites: the relational form reads every count through
  `relation_code`; the counts form keeps `direction_from_anchor` as before (bug-549's fix
  there was already in). `rmx context`'s own P text (D1 for `render_text`) is not this
  change's.

{#census-body}

## Primer run time {#run-time}

The same throwaway store: an APFS clone of the dev tree's `catalog.read.duckdb` (3.6 GB) in
the scratchpad, `rmx primer --out` under a throwaway HOME, `/usr/bin/time -p`:

| code | form | real |
|---|---|---|
| base `04609fc3` | counts | 1.41 s, 1.13 s |
| `0680378e` | counts | 1.11 s |
| `0680378e` | edge per line (replaced) | 1.19 s, 1.18 s |
| `a00a37d6` | relational (S) | 1.07 s, 1.04 s |

Form S adds one query (the definition sites) and stays near 1 s, far below a few seconds.
`--form counts` printed the same bytes as the base code, apart from the `generated` line. The
S file is 7,817 B and shows 75 of 150 symbols in the 2,000-token budget; the counts form showed
126. The legend's 9 lines and the `@<path>:<line>` sites take the difference. On the copy the
sites are absolute paths, because the copy's project root is the scratch dir; in the dev tree
they are relative. The live primer's head:

```
# legend
isa = is-a edge with the anchor
mn = mentions the anchor
df = defines the anchor (its definition)
cr = calls the anchor (a caller)
ce = is called by the anchor (a callee)
...
#3 ingest_gmd @.../src/refmatrix/cli/ingest_cmds.py:959 df:4 cr:1 ce:123 mn:504 lead:129 n=5
#4 scan_prompt @.../src/refmatrix/scan.py:906 df:4 cr:61 ce:217 mn:336 lead:75 n=5
```

The counts form prints the same symbol as `scan_prompt(693) called_by:61 calls:217`. The
base code already reads its counts through `direction_from_anchor` (bug-549, 2026-12-05), so
the two forms agree: 61 callers (`cr`), 217 callees (`ce`). D1's `build_context(224)
called_by:15 calls:83` was a PRIMER.md written before that fix. In form S the direction is
also in the legend text, not only in the name. {#run-time-body}

## Tests and runs {#tests}

- `tests/test_hook_wiring.py::test_primer_context_replaces_the_claude_md_import`
  [import, no-import, check-drift, cut]: through `rmx install-hooks --apply/--check` on a
  sandbox project. It runs the written entry's command with `/bin/bash -c` and an envelope, as
  Claude Code does.
- `tests/test_v2_features.py::test_primer_form` [relational, budget, counts]: through `rmx
  primer` on a seeded store. The relational case checks the rows in rank order (`#1 target_fn
  @m.py:12 df:1 cr:3 ce:1 mn:1 n=4`: the three seeded callers on `cr`, the one callee on `ce`)
  and the legend, exactly the codes used with `RELATION_CODES`' text. The budget case (480
  tokens) checks one whole row with only its four legend lines and the truncation line. The
  counts case compares the whole output with `_COUNTS_BEFORE_L625`, which is base
  `04609fc3`'s `build_primer` on the same seed (checked equal in the scratchpad).
- Changed with the contract: `tests/test_modgen.py::test_hookargs_equal_what_hooks_py_renders`
  (the fifth flag default), `mod/tests/hookargs.test.ts` (the flag keys),
  `tests/test_composition.py::_plant_install` (a plant for the `primer-import` class, which
  `test_every_install_hint_works` requires of every class), and
  `test_primer_counts_read_from_the_concept` (`form="counts"`).

Runs (all on the mini; a run that names only test nodes gets no guards, "node-only run: not a
verify run", so the runs of record name whole files too):

- `chg-primer-final` at `e52628e6` (Part A and the first Part B; 136 guards added by the
  diff's labels): **4 failed, 1032 passed, 1 xfailed** in 1105 s. All four came from this
  branch ([[#final-fixes]]).
- `chg-primer-final2` at `2db57236` (node-only, no guards): the four that failed, plus the
  tests of what the fix touched (`test_every_install_hint_works` all classes,
  `test_install_hint_guard`, `test_every_install_writer_is_preflighted`): **48 passed** in 72 s.
- `chg-primer-final3` at `a00a37d6` (form S; guards on): the primer tests, the install-hooks
  primer test, `tests/test_modgen.py`, `tests/test_docs_generated.py`. 137 guards added by the diff's labels: **1040 passed, 1 xfailed, 0 failed** in 1098 s. This is the run of record.

{#tests-body}

## The first final run's fixes {#final-fixes}

- `test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`: E `hint-printing functions
  outside a class table (PATTERN hint-route-not-followed #class-fix ...): hooks.py:
  check_primer_import`. The drift line named `rmx install-hooks --apply --force` from a bare
  function. It is now the `compose.INSTALL_LINES` class `primer-import`, and
  `test_every_install_hint_works` follows it in both kinds (a plant in `_plant_install`).
- Reading that guard's neighbours turned up a second defect the run did not reach:
  `_remove_primer_import` wrote CLAUDE.md with `write_bytes`, outside `compose.place` (the
  writer census `test_every_install_writer_is_preflighted` lists every writing call in
  `hooks.py`). The removal is now a preflighted `place` target. Its skip was also read AFTER
  the settings write, so a plain `--apply` on a fresh project would have kept the line. It is
  read before now (SA-1 below shows the fresh-project removal). In a composed project the stance
  render of CLAUDE.md held the import and would have written it back; that render is stripped
  too.
- `test_modgen.py::test_hookargs_equal_what_hooks_py_renders`: E `Left contains 1 more item:
  {'primer_context': False}`. The test pinned the four flag defaults; the brief adds the fifth.
- `test_hook_wiring.py::test_primer_context_replaces_the_claude_md_import[import]` and `[cut]`:
  E `assert [] == ['startup|resume|clear|compact']`. The test's entry filter dropped every
  command containing `rmx primer`, and the print command's `_counted` message holds `rmx
  primer context`. The filter now drops the regen (`rmx primer --out`) only. This was a test
  defect, not a code defect.

{#final-fixes-body}

## Self-audit {#self-audit}

```
SA-1 real:     `rmx primer --out` (a00a37d6) on the APFS clone of the dev store (scratch,
               throwaway HOME) -> "# legend", "cr = calls the anchor (a caller)", ...,
               "#4 scan_prompt @.../src/refmatrix/scan.py:906 df:4 cr:61 ce:217 mn:336
               lead:75 n=5", ... "# 75 of 150 symbols shown, ~1971 tokens";
               the print command on a scratch store: missing -> no output, exit 0, no row;
               20,000 B -> 8,944 B ending "# [PRIMER.md cut at 9000 B: 112 of 200 lines not
               shown]"; mode 000 -> exit 0 and the row {"hook": "primer context", "kind":
               "hook", "event": "SessionStart", "exit": 2, ...};
               `rmx install-hooks --apply` (2db57236's code) on a fresh scratch project whose
               CLAUDE.md imports the primer -> "write .../CLAUDE.md (its
               `@.refmatrix/PRIMER.md` line removed: the SessionStart hook prints the primer,
               bug-740); the previous copy is backed up to .../backups/instructions/...",
               flag True, the entry printed "x defines y" on a compact envelope; the line
               re-added -> plain --apply "skip ... already has rmx hooks ...; pass --force",
               --check "drift     CLAUDE.md imports `@.refmatrix/PRIMER.md`: ...", --apply
               --force -> removed
SA-10 power:   N/A, kind: change (L413-L415): no red run; the symptom is bug-740's row and
               docs/context_samples/2026-12-07-startup-67d35b17.txt
SA-8 handoff:  bug-740 stays `open (chg-primer: fix 0680378e ...)`: the `fixed-is-reachable`
               commit check (R162) refuses `fixed` on a branch, so the lead records it on
               master at the merge (the brief asked for it here)
```

{#self-audit-body}

## Open items {#open}

- bug-740 `fixed <merge sha>`: the lead, on master (R162).
- The fleet: each project picks up the migration at its next `rmx install-hooks --apply
  --force` (release-deploy step 6). A plain `--apply` skips the settings write, so the CLAUDE.md
  line stays and is said as `skip`; `--check` names it as drift until then.
- Form S shows 75 of 150 symbols in 2,000 tokens, against the counts form's 126 ([[#run-time]]).
  The budget is unchanged, as the brief says. Whether to raise `--max-tokens` for the
  SessionStart regen (the print is capped at 9,000 B either way) is the lead's call.
- `relation_code` gives store linkages outside `RELATION_CODES` their own-letter codes (`lead`,
  `deno`), and on this store they are in most rows. Naming them in `RELATION_CODES` would be a
  change to 24.6's table, not this change's.

{#open-body}
