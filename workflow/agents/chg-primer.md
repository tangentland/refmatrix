---
gmd: "0.1"
id: agent-brief-chg-primer
title: "Brief: chg-primer (ch-builder): the primer through the SessionStart hook, not an import (bug-740), in the relational form (L625)"
tags: [agent-brief, change, primer, hooks, context]
metadata:
  node_type: brief
  created: 2026-12-09
---

# chg-primer: one primer per session, written as typed edges {#root}

You are chg-primer, `ch-builder`. **Kind of work:** a change (`kind: change`, L625: the user
said "just fix the duplicate load"): one agent, no red run, the tests named below, run once at
your committed sha. Two parts in one area, the primer: how it reaches a session (bug-740) and
how it is written (the relational form). {#lead}

rel: implements -> [[ledger-rulings#rulings-table]]

- **Where:** a new clone `/Volumes/littlebig/refmatrix-chg-primer` of the dev tree at master
  (the sha that holds this brief), branch `chg-primer`.
- **Read:** L625 and L616 in `workflow/ledgers/rulings.md`; `docs/context_samples/README.md`
  (`#breakdown`, the evidence); `src/refmatrix/hooks.py` (`_claude_hook_block`: `flush_cmd`'s
  comment on why a SessionStart entry with context output is its own entry, then `bg_parts` and
  `sess_cmd`; `render_managed`; the briefing text near "Add `@.refmatrix/PRIMER.md`");
  `src/refmatrix/primer.py`; `rmx primer` in `src/refmatrix/cli/query_cmds.py`;
  `workflow/measurements/plan36-structure-2026-12-08.md#prereg-arms` (how the relational form
  was rendered).

## Part A: the duplicate load (bug-740) {#part-a}

**Evidence.** In `docs/context_samples/2026-12-07-startup-67d35b17.txt` the primer is in the
instruction files (generated 2026-12-06 22:50, through CLAUDE.md's `@.refmatrix/PRIMER.md`) and
again as a file changed on disk (generated 2026-12-07 17:13), 8,456 B. Claude Code reads the
import at load; the SessionStart hook's background `rmx primer --out` (startup|resume) rewrites
the file after that, so Claude Code sends the new copy too. A rewrite while any session has the
file imported does the same in that session at its next turn. {#evidence}

1. **The primer is printed, not imported.** A new hook flag `primer_context` (in the stamp's
   flags and `HOOK_FLAG_DEFAULTS`; `rmx install-hooks --primer-context/--no-primer-context`).
   On: a SessionStart entry of its own (matcher `startup|resume|clear|compact`, so it outlives a
   compaction as the import did) prints the current `.refmatrix/PRIMER.md` to stdout. A missing
   file prints nothing and is no failure (the background regen writes it for the next session);
   an unreadable one is counted the way the other hooks count failures (`_counted`). The print is
   bounded at 9,000 B, cut at a line boundary with a last line saying how many lines were cut.
   The background regen stays as it is.
2. **Migration in `rmx install-hooks --apply`.** When the stamp holds no `primer_context`, it is
   decided from the project's root `CLAUDE.md`: a line that is exactly `@.refmatrix/PRIMER.md`
   sets it on and is removed (the file backed up first, as install-hooks backs up instruction
   files, and one printed line names the file and the removal); no such line sets it off (two
   fleet projects have none and must not start getting a primer). A `CLAUDE.md` that still holds
   the line is drift on `--check` and removed by `--apply`, whatever the flag.
3. **Texts:** every text that says to import the primer or that it is regenerated for an import
   (the briefing `hooks.py` renders, the hooks table line, `primer.py`'s docstring, the `--out`
   help, `templates/agents/gmd-curator.md` if it says so) says it reaches a session through the
   SessionStart hook, naming bug-740 where a WHY belongs. The repo's own `CLAUDE.md` loses its
   line 17, and the repo's generated files are regenerated with the clone's generator under a
   throwaway HOME (as mrg-0940 and green-332 did), never by hand.

## Part B: the relational form (L625) {#part-b}

1. `rmx primer` writes one typed edge per line, `<subject> <verb> <object>`, the form
   meas-struct rendered (`#prereg-arms`). Same selection and order as today (top_n,
   symbol_like, exclude, min_refs, noise, partition), the same `--max-tokens` budget, the same
   `#` header with one added line stating the form.
2. **Per symbol, in rank order:** its definitions first, `<entity> defines <symbol>` with
   `path:line` where the evidence has it (at most 2); then at most 3 edges, one per linkage in
   the order calls, called_by, imports, mentions (a linkage it lacks is skipped), each naming the
   linked entity with the most references of its own. A symbol enters whole or not; the budget
   stops at the first that does not fit, and the closing line says how many were shown.
3. **Direction:** every line reads true left to right, the verb the store's linkage name, its
   direction resolved as `rmx context` resolves it (`context.direction_from_anchor`). Where the
   store's semantics leave a direction unclear, ask the lead before choosing.
4. `--form relational|counts`, default `relational`; `counts` is today's output, unchanged.
5. Report the primer's run time before and after on the same throwaway store; it runs in the
   background at SessionStart, so say if it grows past a few seconds.

## Tests (named by the lead) {#tests}

Extend the files that hold these features; no new per-round file.

- **Install-hooks** (the file that tests `install-hooks --apply/--check`, e.g.
  `tests/test_hook_wiring.py`), one parametrized test through the CLI on a temp project: with
  the import line, `--apply` removes it, leaves a backup, sets the flag, and writes the print
  entry with matcher `startup|resume|clear|compact`, and running that entry's command in the
  project prints `PRIMER.md`; without the line, the flag is off, no print entry, `CLAUDE.md`
  byte-identical; `--check` on a `CLAUDE.md` that still imports it reports drift. One case: the
  print over 9,000 B is cut with its count line.
- **The primer** (`tests/test_v2_features.py`'s primer tests), through `rmx primer` on a seeded
  throwaway store: relational lines; one seeded call's edge reads in its true direction; a
  symbol's definitions come first; the budget cuts at whole symbols; `--form counts` prints what
  today's code prints on the same store.
- The final run carries the repo guards its diff's labels select (`lane-verify`); the generated
  config guards (`test_repo_hooks_in_sync`, `test_hooks_reproducible`, `test_docs_generated`)
  will be among them.

## Rules {#rules}

- **Registry:** bug-740's row is written (open, by the lead at `8632f3d2`); at your fix set its
  status to `fixed <sha>`, its Guard to the tests that now hold it, and correct any cell your
  reading of the code changes.
- **Artifact:** branch `chg-primer`; summary `workflow/implementation_summaries/chg-primer.md`
  (`kind: change`, both parts, the runs, the primer's run time, the self-audit answers); your
  report once, in your final message.
- **Hard rules:** read-only against every live store (no `rmx install-hooks --apply` outside a
  throwaway project and HOME); no filesystem search from `/`; never export `REFMATRIX_ROOT`; your
  tests on a lane at your committed sha (`lane-verify`), no importer sweep, no re-run of a test
  already run; GMD lint clean.
- **Orient first:** a memory recall on the primer and on SessionStart hook output; a context
  lookup on `primer.py`, `_claude_hook_block` and `render_managed`; a registry search by
  mechanism (hook output, generated config, import). Name the findings in your report.
- **Tools:** the lead's session runs a stale mod (bug-737); if an `mcp__rmx__*` call fails, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb>`. The live dev store is busy
  with a re-derive, so lookups may be slow.
- Ask the lead where these rulings are silent or disagree with the code.

limits: tool_calls=260 active_min=180

## Amendments {#amendments}
- **A1 (2026-12-09, the lead; Part B replaced):** "the relational form we discussed" is form S,
  labeled sparse rows ([[relational-context-form-2026-12#recommendation]], L479), which task 24.6
  R10 already ships for injected context: `context.py`'s `RELATION_CODES`, `relation_code`
  (direction read from the anchor through `direction_from_anchor`, bug-549's one table),
  `relational_legend` and the row-id escaping. Not the edge-per-line form of
  `plan36-structure-2026-12-08` (it halved a block's reach at equal bytes). Part B becomes:
  1. `rmx primer` (default form) prints a `# legend` of the codes its rows use, then one row
     per symbol in today's rank order: `#<rank> <symbol> [@<path>:<line> of its definition,
     when it has one] <code>:<count> ... n=<cells>`, one cell per relation the symbol has, the
     count of entities in that relation, read from the symbol as the anchor (`cr` its callers,
     `ce` its callees, `df`, `ip`, `mn`, ...), the codes and legend text reused from
     `RELATION_CODES` and `relation_code`, never a second table. Same selection, order and
     `--max-tokens` budget; rows enter whole.
  2. This fixes the primer's D1 ([[relational-context-form-2026-12#d1]]): today's
     `build_context(224) called_by:15 calls:83` means 83 callers and 15 callees. The test's
     seeded call checks that a callee's caller count lands on `cr`.
  3. `--form counts` stays today's output, unchanged. Drop B2's neighbour edges and B3.
  The tests in `#tests` change to match: legend present and limited to the codes used, rows in
  rank order, the seeded direction on `cr`/`ce`, whole rows under the budget, `--form counts`
  unchanged. If you had built B2 already, replace it; say so in the summary.
