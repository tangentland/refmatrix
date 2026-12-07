---
gmd: "0.1"
id: task-1s-gmd-section-verb
title: "Task 1s: read and replace one GMD section by its anchor (rmx_section)"
tags: [task, feature, gmd, verbs, cli, mcp]
metadata:
  node_type: task
  status: approved
  kind: feature
  pop_row: 1s
  created: 2026-12-03
  updated: 2026-12-03
---

# Task 1s: one GMD section, read and replaced by its anchor {#root}

> POP row 1s · kind: feature, RED and GREEN apart · ruling L466 · ships in a release after the
> next one · read at `b07b8d2a`.
> **Amended by [[task-35.4-section-verb]]** (L536, L546): each item's fate is its [[task-35.4-section-verb#carry]].

rel: implements -> [[plan-of-plans#queue]]
rel: related-to -> [[task-35.4-section-verb]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-1s]]
rel: derives-from -> [[impression_bsd_doc_edit_is_graph_mutation]]
rel: depends-on -> [[refmatrix/gmd-spec#block-ids]]
rel: depends-on -> [[refmatrix/gmd-spec#typed-edges]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#idempotency]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#layering]]

**Why.** Agents edit the POP, the ledgers and the bug registry (55 KB, 323 KB and 281 KB at
`b07b8d2a`) one section at a time with a text match. A GMD edit is a graph mutation: `6b6a610`
added one stray fence and `#next` left the graph, and no gate reports an anchor or a `rel:` edge
that is gone. `rmx context <doc>#<anchor>` answers from the store's index of the dev tree, not
from the file in the caller's clone. This verb reads a section by its stable key, and replaces it
only when the graph change is the one the caller named. texio selects by heading title; it is not
adopted. {#why}

## D1. The verb and its two forms {#verb}

- **Verb** `rmx_section(root, ref, *, action: "read" | "replace" = "read", content=None,
  base=None, apply=False, drop_anchors: list[str] | None = None, drop_edges: list[str] | None =
  None, max_bytes=16000, repo=None)`. The MCP tool is generated from it.
- **CLI.** `rmx section read REF [--max-bytes N] [--json]` is the CLI_MAP twin. `rmx section
  replace REF --content-file PATH|- [--base HEX] [--apply] [--drop-anchor ID]... [--drop-edge
  EDGE]... [--max-bytes N] [--json]` is a CLI_ACTIONS twin. Both live in a new member,
  `cli/section_cmds.py`.
- **Declared fields:** `writes={"replace"}` and `idempotent_by={"replace": "natural"}` (an applied
  content sent again is a no-op, D4 step 1). `timeouts={"*": SYNC_DEADLINE_S}`; the lint
  subprocess is bounded by `verb_timeout` (gate R13). It is `tier="store"`, `surface="model"`. It
  makes no daemon call and reads or writes no store.
- **Where the code goes.** The mechanics go in a new engine module, `src/refmatrix/gmd_section.py`,
  which imports `ingest_gmd` and `checks` and never `verbs` or `cli` (ADR 0006 L2). `verbs.py`
  holds only the thin verb, because it is 4,944 lines, over ADR 0006's ceiling.
- **The tree** is `checks.toplevel(repo or root.parent)`, the git work tree. This follows
  `rules_check` (`verbs.py:3071`). The CLI passes `repo=<its cwd>` and `root=_cli._root()`, and
  `root` is never opened. So the CLI works in a clone with no store, and it never walks `$HOME`
  (which is the parent of the global store that `_root()` falls back to).
- **`replace` needs `repo`.** Without it the verb raises `VerbArgsError` (Q-a). Over MCP the
  default is the server's project, and for every subagent that is the lead's dev tree. {#verb-body}

## D2. Addressing {#addressing}

- **The ref** is `<doc>#<anchor>`, optionally wrapped as `[[…]]`. A `<doc>` that ends in `.md` or
  `.gmd` is a path, either absolute or relative to the tree root. Anything else is a doc id. Ids
  may contain `/`, so a slash alone does not make a path.
- **From doc id to file.** The verb walks the tree with `ingest_gmd.collect_gmd_files([top])`, the
  doc walk with `should_ignore`, and reads only the frontmatter. It tries three matches in order:
  1. a literal `id`;
  2. `<project>/<doc>`, where the project is `.gmd/config.yml` `project:`, else the tree's
     directory name (SPEC #project-namespace);
  3. the filename stem of a GMD doc.

  The first step with a match wins. Two files matching at that step make the ref ambiguous.
- **Why a walk, not the store.** The store's `path` names the tree it indexed (the dev tree), a
  clone has no store, and the store lags the file. Measured cost of the walk plus a 200 B
  frontmatter peek: 0.24 s on the dev tree (1,551 `.md` files) and 0.52 s on a littlebig clone
  (1,401).
- **From anchor to node.** The nodes are those of `parse_gmd(path)`, the store's own parser, so
  there is no fourth parser. Auto ids (`_hN`), `__root__`, anchors inside fences and anchors on a
  fence info string are not addressable.
- **Heading anchor.** The section runs from the heading line to the last non-blank line before the
  next heading at the same or a higher level (anchored or not, outside fences), or to EOF. **Nested
  subsections are included.** SPEC §6 makes them its children, and `bug_registry#details` should
  mean every bug. A read lists `children` for a shallow walk.
- **Block anchor.** The block is the one whose line carries the anchor:
  - a table row: that line only;
  - a list item: from its marker line through its continuation lines and deeper-indented lines,
    nested items included;
  - a paragraph or blockquote: bounded by blank lines.

  `parse_gmd` records only the anchor's line (`ingest_gmd.py:485-499`), so this extent rule is new.
  It is stated in `gmd_section.py`'s docstring.
- **Refusals** are a `VerbError` naming the ref:
  - no such doc (by id, `<project>/` id or stem);
  - an ambiguous doc (the paths are named);
  - not GMD (no `gmd:` frontmatter, or a frontmatter refusal);
  - no anchor in the ref (the top-level anchors are named);
  - an unknown anchor (up to 5 close ids, by difflib);
  - an anchor carried twice (both lines are named);
  - a target outside D5. {#addressing-body}

## D3. Read {#read}

- **Result:** `{ref, doc_id, path (relative to the tree), anchor, kind: heading|block, level,
  lines: [first, last], bytes, sha, text, truncated, children: [{anchor, title, line, bytes}]}`.
  `sha` is the sha256 of the whole section's UTF-8 bytes.
- **Budget.** `max_bytes` bounds `text` to the longest whole-line prefix that fits. 0 means the
  whole section; a negative value is a `VerbArgsError`. `bytes` and `sha` are always the whole
  section's.
- **Measured against the 16,000 B default.** A bug-registry bug section fits (the largest is
  4,678 B). The POP `#queue` (22,814 B) is cut, and its child `#queue-stale` can be read alone
  (Q-f).
- **CLI output.** stdout is `text` exactly, so `> file` round-trips. stderr gets one line:
  `rmx section: <path>:<a>-<b> #<anchor> <bytes> B sha <12 hex>`. When the text is cut, stderr also
  gets `truncated at <n> of <bytes> B; --max-bytes 0 reads it whole; children: #a (n B), …`.
  `--json` prints the result. {#read-body}

## D4. Replace {#replace}

Steps 1-5 run on a dry run and on an apply alike.

1. **Locate and normalise.** Locate the section (D2) in the file's bytes, B0. Drop trailing blank
   lines from `content` and end it with one newline. If `content` equals the current section, the
   result is `{changed: false}`: nothing is written and `base` is not checked.
2. **Shape.** A heading section's content starts with a heading at the same level that carries the
   target anchor. A block's content carries the anchor. The target anchor is never renamed or
   dropped.
3. **Splice.** B1 = the bytes before the span + content + the bytes after it. Nothing outside the
   span changes.
4. **Gates on B1.** Each gate refuses and names what it saw.
   - Fence lines are balanced (SPEC #fences).
   - No id appears twice, and no line carries two `{#…}` outside inline code.
   - The target, located again in B1, spans exactly `content`. So no sibling heading, level change
     or split block gets through.
   - **The graph diff** compares `parse_gmd` over the whole file, B0 against B1. It covers authored
     anchors, and `rel:` edges as a multiset of `(owner, verb, target)`, where the owner is the
     nearest authored anchor above the edge (SPEC #typed-edges).
     - Every dropped anchor must be named in `drop_anchors`, and every dropped edge in `drop_edges`,
       written as `#<owner> rel: <verb> -> <target>` (the form the refusal prints).
     - A named item that the replace keeps is refused too.
     - `[[…]]` mentions that are dropped or added are reported, not refused. L466 names only
       anchors and `rel:` edges.
5. **Lint.** The verb runs `<top>/tools/gmd/lint.py --reconcile` as a bounded subprocess under
   `sys.executable`, twice: on B0, and on a dot-prefixed `.tmp` candidate beside the file. The
   candidate sits in the repo so that lint reads the repo's config and corpus, and `.tmp` is
   outside the corpus extensions, so no watcher ingests it.
   - A finding `(severity, rule, message)` that is in the candidate's output and not in B0's is
     new. Any new error or warning refuses the replace. Findings that were already there never
     block.
   - The one exception: a new `dangling-doc` finding (a doc id lint cannot find) goes in
     `lint.unjudged` and does not refuse. The verb's lint cannot see every corpus the repo gate
     sees. In a littlebig clone, refmatrix's gate finds the memory dir through
     `scripts/gmd_memdir.py`; `--reconcile` does not (Q-h). A new `dangling-anchor` or
     `dangling-local` finding still refuses.
   - If the tree has no linter, the result says `lint: {ran: false, why}` and the parse gates stand
     alone (Q-b).
   - A lint run that exits 2 or prints no summary line is a refusal, never a clean result.
6. **Dry run** (the default). The result is `{changed, applied: false, base: <current sha>, diff,
   graph: {anchors, rels, refs: {added, dropped}}, lint}`. `diff` is unified, numbered as in the
   file and cut at `max_bytes`. The candidate is removed.
7. **Apply** (`apply=true`).
   - It needs `base`: at least 12 hex characters of the current section's sha, from the read or
     the dry run. A missing `base` is a `VerbArgsError`. A `base` that does not match is refused,
     naming the current sha.
   - It reads the file again and refuses if the file is no longer B0.
   - It chmods the candidate to the file's mode, fsyncs it, and calls `os.replace` onto the
     resolved path. A symlink is written through, never replaced. The result adds `applied: true`
     and `sha: <new>`.
   - An OSError at any step is a refusal that names it. A candidate left behind is named. {#replace-body}

## D5. Where it may read and write {#scope}

The verb reads and writes only a GMD file (frontmatter `gmd:`) whose resolved path lies inside the
tree. It refuses anything under `<top>/.git/`, under `<top>/.refmatrix/` (any store file), or under
`~/.claude/projects/` (memory dirs and transcripts: a memory changes only by the bridge's amend and
supersede rules). Reads are held to the same scope (Q-c). The verb writes the file only. A store
learns of the edit through its watcher or sync, as it does from any editor. {#scope-body}

## RED tests {#red}

- **Fixture project.** It lives under `rmx_sandbox.short_root("sec")` and is set up with
  `git init`, `.gmd/config.yml` (`project: fx`) and a copy of the repo's `tools/gmd/lint.py`.
  HOME points into the root, `REFMATRIX_ROOT` is unset, and there is no `.refmatrix/`.
- **`docs/a.md`** (`id: adoc`) holds:
  - `# A {#root}`;
  - `## One {#one}`, with prose, `rel: depends-on -> [[bdoc#x]]`, a two-line paragraph that ends
    `{#para}`, a list item `{#li}` with a continuation line and a nested item, a table row
    `{#row}`, and `### Sub {#sub}`;
  - an anchorless `## Plain`;
  - a fence holding `## Fake {#fake}`;
  - `## Two {#two}`.
- **The other docs:**
  - `docs/b.md` (`bdoc`, `{#x}`);
  - `docs/stemonly.md` (GMD, no `id`);
  - `docs/t1.md` and `docs/t2.md` (both `id: twin`);
  - `notes/plain.md` (no `gmd:`).
- **Entry points.** The CLI runs through `CliRunner` with the cwd in the project. MCP runs through
  `mcp.handle_message` `tools/call` with `root=<project>`. Each test is parametrized over
  `[cli, mcp]`.
- **E at HEAD** for every test in the new file: CLI `No such command 'section'`; MCP
  `unknown tool: rmx_section`.

| # | test (`tests/test_gmd_section_verb.py`) | asserts |
|---|---|---|
| R1 | `test_read_returns_the_heading_section_with_its_subsections` [`adoc#one`, `docs/a.md#one`, `fx/adoc#one`, `[[adoc#one]]`, a stem ref] | `text` is the file's bytes from `## One` to the last non-blank line before `## Plain`, `### Sub` included; lines, bytes, `sha == sha256(text)`; children `[sub]`; no `.refmatrix/` created in the project or HOME |
| R2 | `test_read_selects_a_block_anchor` [para, li, row] | both lines of the paragraph; the item with its continuation and nested item; the row alone |
| R3 | `test_read_refuses_what_it_cannot_address` [no doc, `twin`, `notes/plain.md#x`, `adoc#nope` (suggests `one`), `adoc#fake`, `adoc#_h1`, `adoc`, `../x.md#a`, `.refmatrix/s.md#a`, a doc with `{#one}` twice] | CLI exit 1 and MCP isError, each with its named reason |
| R4 | `test_read_is_bounded_by_max_bytes` [default on a 20 KB section, 100, 0] | whole lines within the budget, `truncated`, the whole section's `bytes` and `sha`; CLI stderr names the cut and the children |
| R5 | `test_replace_dry_run_reports_and_writes_nothing` | diff, `base`, graph and lint in the result; the file's bytes, inode and mtime unchanged; nothing left beside it |
| R6 | `test_replace_apply_splices_only_the_section` | with `base`: bytes before and after the span identical; the section equals the content; mode 0640 kept; inode changed; no `.tmp` left; a read returns the new sha |
| R7 | `test_replace_apply_needs_the_current_base` [none, stale (edited after the dry run), a 12-hex prefix] | none and stale refused (stale names the current sha), file unchanged; the prefix applies |
| R8 | `test_replace_refuses_an_unnamed_graph_drop` [drop `#sub`; drop the `rel:`; move the `rel:` under `### Sub`; an unclosed fence that swallows `#two` (the `6b6a610` shape)] | refused, each drop listed in its printed form, file unchanged; the first three apply once named; naming a kept item is refused; the fence case is refused, named or not |
| R9 | `test_replace_refuses_content_that_is_not_the_section` [level changed, target anchor renamed, a `## New` sibling inside, a block split in two, `{#two}` reused, two anchors on one line] | refused, file unchanged |
| R10 | `test_replace_refuses_a_new_lint_finding` [a new `[[bdoc#nosuch]]`, a new `[[#nolocal]]`, a malformed `rel:` line] | refused naming the rule; a new `[[nosuch]]` applies and is listed in `lint.unjudged`; a doc with a warning elsewhere still applies; with the linter removed it applies and says `lint: not run` (result and CLI) |
| R11 | `test_replace_of_the_current_content_is_a_no_op` | `changed: false` even with a stale base; bytes, inode and mtime unchanged |
| R12 | `test_replace_writes_only_repo_gmd_files` [non-GMD file, a `.refmatrix/` file, a symlink in `docs/` to a GMD file outside the tree, a memory file under `<HOME>/.claude/projects/-p/memory/` with `repo=<HOME>/.claude` as a git tree, a replace without `repo` (MCP only: the CLI always passes it)] | refused; nothing written at the target |

{#red-table}

**R13: rows in `tests/test_verb_parity.py`.** {#red-parity}

- `PAIRING["rmx_section"] = (("section", "read"), {}, {"action", "content", "base", "apply",
  "drop_anchors", "drop_edges", "repo"})`.
- `CLI_INVOKE["rmx_section"]`.
- For `("section", "replace")`: `_ACTIONS_SEED`, `CLI_ACTION_INVOKE` and `ACTION_PAIRING`.
  `content_file` and `as_json` are CLI-only. The two `multiple=True` drop options get
  `ACTION_SHAPE_DIFFERENCES` rows.
- The seed count becomes 57.

E at HEAD:
- `test_pairing_covers_every_cli_twin`: `AssertionError: ['rmx_section']`;
- `test_cli_twin_calls_its_verb[rmx_section]`: `KeyError: 'rmx_section'`;
- `test_cli_actions_are_the_seeded_dispatcher_twins`: an `AssertionError` naming
  `('section', 'replace')`.

**Mutants GREEN kills:**
- the section ends at the next heading of any level (R1);
- the owner is left out of an edge's identity (R8, move case);
- the graph diff covers the span only (R8, fence case);
- apply skips the base check (R7);
- lint is judged by its exit code or its count, not by new findings (R10);
- no chmod (R6);
- scope is checked by string prefix, not by resolved path (R12);
- the no-op check runs after the base check (R11). {#mutants}

**Live check.** In its own clone, GREEN runs `rmx section read plan-of-plans#queue`, `rmx section
read bug_registry#bug-526`, and a dry-run replace of `#bug-526` with one word changed, and reports
the output. {#live-check}

## Files {#files}

- **Source:**
  - new `src/refmatrix/gmd_section.py`;
  - `src/refmatrix/verbs.py`: the verb, plus `CLI_MAP`, `CLI_WIRING` (`calls`) and
    `CLI_ACTIONS` rows;
  - new `src/refmatrix/cli/section_cmds.py`, and its import line in `cli/__init__.py`;
  - `mod/src/generated/verbs.ts` and `verb-schema.json`, regenerated by
    `python -m refmatrix.modgen` (held by `tests/test_modgen.py`).
- **Tests:** new `tests/test_gmd_section_verb.py`; `tests/test_verb_parity.py`.
- **Not changed:** `ingest_gmd.py`, `store.py`, `daemon.py`, `tools/gmd/`, and every hook.
- **No ADR is needed.** The verb follows ADR 0008 (one verb, generated twins, `natural`
  idempotence) and ADR 0006 (an engine module behind a thin verb). {#files-body}

## Questions {#questions}

- Q-a: should `replace` need an explicit `repo`? **(a, rec)** yes, on every surface; the CLI
  always passes its cwd. (b) no: default to the store's project, as read does.
- Q-b: what if the tree has no `tools/gmd/lint.py`? **(a, rec)** apply on the parse gates and say
  `lint: not run` in the result and on the CLI. (b) refuse the write. (c) fall back to
  `~/claude_tools/gmd/lint.py`.
- Q-c: may read reach a project's memory dir? **(a, rec)** no, only the repo in this task;
  `rmx memory get` counts the use. (b) yes, read only.
- Q-d: should `rmx_section` join the ch-* agents' MCP tool lists? **(a, rec)** not in this task;
  agents use the CLI from their clone. (b) yes, with Q-a (a).
- Q-e: the names `rmx_section` and `rmx section read|replace`? **(a, rec)** yes. (b)
  `rmx_gmd_section` and `rmx gmd section …`.
- Q-f: a 16,000 B default read budget? **(a, rec)** yes. (b) 32,000 B, so the POP queue fits.
- Q-g: write the block-extent rule into SPEC §3 (`docs/gmd/SPEC.md`, vendored from upstream)?
  **(a, rec)** no; the module docstring only. (b) yes, upstream first.
- Q-h: should a new `dangling-doc` finding refuse a replace? **(a, rec)** no: report it in
  `lint.unjudged`, because the verb's lint may miss a corpus the repo gate scans (a clone's memory
  dir); the commit gate judges it. (b) yes, refuse every new finding. {#questions-list}
