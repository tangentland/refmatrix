---
gmd: "0.1"
id: task-35.4-section-verb
title: "Task 35.4: the section verb (POP row 1s): read, replace and set the fields of one GMD section by <doc-id>#<anchor>, on 35.0's toolkit"
tags: [task, feature, gmd, verbs, cli, mod, plan-35, bookkeeping]
metadata:
  node_type: task
  status: approved
  kind: feature
  plan: plan-35-lean-bookkeeping
  pop_row: 1s
  created: 2026-12-07
  updated: 2026-12-07
---

# Task 35.4: the section verb {#root}

> Plan-35 task 35.4 = POP row 1s · kind: feature (RED and GREEN apart) · rulings L466, L468,
> L524, L534, L536, L546 · 0.94.0, first, after 35.0 · read at `0b56bc61` · status approved
> (L546: Q299-Q302 each (a)).

rel: implements -> [[plan-35-lean-bookkeeping#tasks]]
rel: amends -> [[task-1s-gmd-section-verb]]
rel: depends-on -> [[task-35.0-gmd-0-2#d3-extent]]
rel: depends-on -> [[task-35.0-gmd-0-2#d4-write]]
rel: depends-on -> [[task-35.0-gmd-0-2#d6-home]]
rel: derives-from -> [[task-35.0-gmd-0-2#downstream]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-354]]
rel: derives-from -> [[spec-gaps-2026-12-07#t354]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#idempotency]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#layering]]

**Why.** A bookkeeping edit reads and rewrites a whole file. L536 approved 35.0 with Q1 (a): the
extent, the graph diff and the write contract live once, in `tools/gmd/section.py`, and 35.4 is
row 1s amended to a verb that adds what the toolkit cannot know: a doc id, the tree, the scope,
and the CLI and mod surfaces. A POP row edit becomes one call that sends a few hundred bytes and
reads none of the other 34 KB. {#why}

## What the reading found {#found}

1. **The pattern to follow is `rmx_rules_check`** (`verbs.py:3364`): a write verb with no daemon
   call. Its tree is `checks.toplevel(repo or root.parent)`. Its CLI (`cli/admin_cmds.py:373`)
   passes `repo=<cwd's top>` and `root=<top>/.refmatrix`, never opens the store, and calls the
   verb in its own process. Its mod tool runs in the store daemon's verb host, that is, in the
   deployed daemon. {#found-pattern}
2. **The toolkit at runtime.** Save-state (`handoff.py:886`) and the curator (`gmd_curator.py:26`)
   run `~/claude_tools/gmd/lint.py`. The `gmd` dispatcher runs `python3` from `PATH`. Here that is
   `/usr/bin/python3`, Python 3.9.6, and a launchd daemon's `PATH` may hold no `python3` at all.
   Since this was found, 35.0 keeps `section.py` runnable on 3.9 ([[task-35.0-gmd-0-2#d4-write]],
   "The interpreter"). {#found-toolkit}
3. **How a write reaches the store.** The daemon watches its project root recursively. It handles
   `on_moved` by its destination path (`os.replace` is a move) and sends debounced batches
   (500 ms) through `_flush` to `_sync_watch_batch`, which runs `sync_files` for each root
   (`daemon.py:3577`, `:3674`). A littlebig clone has no daemon. {#found-watch}
4. **A gap in the write contract.** 1s D4 step 7 re-reads the file and then renames over it. Two
   applies to *different* sections of one file can run side by side (the lead's parallel tool
   calls, or the verb host's threads). The second is then refused because the file changed under
   it. If its re-read falls in the milliseconds between the other's re-read and rename, the
   other's change is silently lost. A probe confirmed that `flock` on a directory fd excludes a
   second process, both on APFS (the scratchpad) and on littlebig (HFS+), and that `os.replace`
   inside the locked directory still works. {#found-race}
5. **Sizes at `0b56bc61`.** The POP is 34,132 B and its `#queue` is 13,222 B, so it now fits 1s's
   16,000 B budget (it was 22,814 B). `bug_registry.md` is 373,376 B. `lint.py --reconcile` takes
   0.76 s on either file, and a replace runs it twice. `verbs.py` is 5,473 lines, over ADR 0006's
   ceiling. `_ACTIONS_SEED` holds 57. {#found-sizes}
6. **35.0's `gmd attr get|set` have no `--json`** in D4's synopsis. An adapter needs it.
   {#found-attr-json}

## D1. What 35.4 is {#d1-scope}

The verb resolves a ref to a file in a tree, holds it to the scope, runs the toolkit and maps its
answer. Anchor addressing, the extent, the shape gates, the graph diff, lint, `base` and the no-op
rule are all the toolkit's (35.0 D3 and D4). The verb never parses a section itself. It keeps
1s's ref syntax and doc-id walk (1s D2), the read budget and its rendering (1s D3), and the scope
(1s D5). [[#carry]] lists the fate of each 1s item. {#d1-body}

## D2. The verb and its forms {#d2-verb}

```text
rmx_section(root, ref, *, action: "read" | "replace" | "attr_get" | "attr_set" = "read",
            content=None, base=None, apply: bool | None = None, drop_anchors=None,
            drop_edges=None, key=None, values: list[str] | None = None,
            unset: list[str] | None = None, max_bytes=16000, repo=None)
```

- **`apply` is resolved per action** through `ACTION_DEFAULTS`. `replace` defaults to `False`, a
  dry run (1s). `attr_set` defaults to `True` (35.0 D4.3: a computed replace that needs no base).
  `values` takes `KEY=VALUE` strings, split at the first `=`.
- **CLI.** A new member, `cli/section_cmds.py`. `rmx section read REF [--max-bytes N] [--json]` is
  the `CLI_MAP` twin. The `CLI_ACTIONS` twins are:
  - `rmx section replace REF --content-file PATH|- [--base HEX] [--apply] [--drop-anchor ID]...
    [--drop-edge EDGE]... [--max-bytes N] [--json]`;
  - `rmx section attr-get REF [KEY] [--json]`;
  - `rmx section attr-set REF KEY=VALUE... [--unset KEY]... [--apply/--dry-run] [--json]`.

  The adapter takes the `rules check` form: `top = checks.toplevel(cwd)`, `repo=str(top)`, and
  `root=top/.refmatrix`, which is never opened. It does not use `_root()`, whose fallback is the
  global store.
- **Declared fields:** `surface="model"`, `tier="store"`, `writes={"replace", "attr_set"}`,
  `idempotent_by={"replace": "natural", "attr_set": "natural"}` (ADR 0008: a replayed write is a
  no-op, [[#d4-results]]), and `timeouts={"*": SYNC_DEADLINE_S}`, which gives the mod's `sync`
  mode.
- **Writes need `repo`** (1s Q-a, now also for `attr_set`). Without it, `replace` and `attr_set`
  raise `VerbArgsError`. A read defaults to the tree of `root.parent`.
- **The tool description** (generated into the mod's `section` tool, at most 2,048 characters)
  states:
  - the four actions and the ref form `<doc-id>#<anchor>`;
  - that a write needs `repo`;
  - that `replace` is a dry run until `apply=true` with `base` (12 or more hex characters of the
    section's `sha` from a read or a dry run);
  - that `attr_set` applies unless `apply=false`, and returns the section's new `sha`, which is
    the `base` for a following `replace`;
  - the lean edit ([[#d4-results]]).

  The `descriptions=` entries cover `base`, `drop_anchors`, `drop_edges` (the form a refusal
  prints, `#<owner> rel: <verb> -> <target>`), `values` (`KEY=VALUE`), `unset`, `key`,
  `max_bytes` (0 means whole; it also cuts a replace's diff) and `repo`.
- **Where the code goes.** The mechanics go in a new engine module, `src/refmatrix/gmd_section.py`:
  resolve, scope, find the toolkit, run it, map the answer. It imports `checks`, `ingest_gmd`,
  `subproc` and `envknob`, and never `verbs` or `cli` (ADR 0006 L2). `verbs.py` holds only the
  thin verb and its table rows. {#d2-body}

## D3. The toolkit run {#d3-toolkit}

- **Which toolkit runs.** The first that exists of:
  1. `<top>/tools/gmd/section.py`, the copy the tree's own gate runs, which matches the branch;
  2. `~/claude_tools/gmd/section.py`, the canonical home (35.0 D6).

  If neither exists, the call is refused and both paths are named. The result's `toolkit` field
  names the file that ran.
- **How it runs.** The argv is `[subproc.python_executable(), <toolkit>, <args>, --json]`. The
  cwd is `top`, content goes on stdin (`--content-file -`), and the process starts with
  `start_new_session=True`. The verb never goes through `gmd`: the call must not depend on what
  `python3` the caller's or the daemon's `PATH` holds ([[#found-toolkit]]).
- **The budget.** R is `verb_timeout("rmx_section", action)` (25 s) less the time the walk took.
  The verb passes these to the toolkit:
  - L, the lock wait: `RMX_SECTION_LOCK_WAIT_S` (envknob, default 10 s), at most R − 4 s;
  - T, the bound on each of the two lint runs (`--lint-timeout`, whose own default is 60 s):
    (R − L − 2 s) / 2.

  If T comes out under 1 s, the verb refuses without running the toolkit and says the budget is
  spent. The subprocess itself is bounded by R.
- **The toolkit interface the verb reads.** 35.0's GREEN builds it, and R1, R5, R8 and R10 pin it
  through the verb.
  - **argv.** `section.py`'s argv is the `gmd` argv after the dispatcher's own word, so the
    subcommand word comes first:

    ```text
    section get FILE#ANCHOR [--max-bytes N]
    section set FILE#ANCHOR --content-file - [--apply --base HEX] [--drop-anchor ID]...
                [--drop-edge EDGE]... [--max-bytes N] [--lint-timeout S] <lock wait>
    attr get FILE#ANCHOR [KEY]
    attr set FILE#ANCHOR KEY=VALUE... [--unset KEY]... [--dry-run] [--lint-timeout S]
             <lock wait>
    ```

    Each is called with `--json`. `gmd`'s case for `section` and `attr` passes `"$@"` unshifted.
    `<lock wait>` is the option 35.0 D4 names for its lock's bound.
  - **A ref with no anchor** is passed as `FILE#`. The toolkit then refuses it, naming the doc's
    top-level anchors (35.0 `#d3-refusals`).
  - **Exit codes** are 35.0 D4's: 0 means written or no change (a dry run included), 1 means
    refused, and 2 is an invocation error.
  - **Streams.** On exit 0, stdout holds exactly one JSON object. On exit 1 or 2, the reason is
    on stderr, whole, and stdout is ignored. A refusal must never be read from stdout.
  - **The JSON the verb reads.** The `get` and `set` shapes are 35.0's `#d4-read` and
    `#d4-replace`:
    - `get`: `anchor`, `kind`, `level`, `lines`, `bytes`, `sha`, `text`, `truncated`,
      `children`;
    - `set`: `changed`, `applied`, `base`, `diff`, `graph`, `lint`, and `sha` when applied.

    35.4 defines the `attr` shapes ([[#d3-attr-json]]).
- **The `attr` JSON (35.4 adds it to the toolkit).** {#d3-attr-json}
  - **`attr get`** prints `{anchor, kind, gmd, attrs, inline}`:
    - `attrs` is an object of the node's pairs in 35.0 D2's order, its inline `{#x k=v}` pairs
      first and then its block pairs;
    - `inline` lists the keys that come from the inline list, which `attr set` cannot change
      (`attr-conflict`).
    - A heading with no block and no inline pair gives `attrs: {}` and exit 0, and the CLI prints
      nothing.
    - A paragraph or list-item anchor gives its inline pairs. A 0.1 doc gives its inline pairs
      only (35.0 D4).
    - With KEY, `attrs` holds that one pair. A KEY the node does not carry is exit 1, naming it.
  - **`attr set`** prints `{changed, applied, diff, attrs, sha}`. `attrs` is the node's pairs
    after the call. `sha` is the section's sha after the call: on a dry run or a no-op it is the
    current sha. A caller can therefore pass `sha[:12]` as the `base` of a following `replace`
    without reading the section again.
- **Mapping the answer.**
  - Exit 0: the parsed JSON plus the verb's fields.
  - Exit 1: a `VerbError` whose text is `<ref>: ` followed by the toolkit's stderr, verbatim. A
    gate that refuses a dry run is exit 1, just as on an apply (35.0 D4: steps 1-5 run on both).
    An exit 1 with an empty stderr is a `VerbError` naming the toolkit path; it is never a result.
  - Exit 2: a `VerbArgsError` that carries the toolkit's stderr, such as 35.0's `KEY=` with no
    value. The CLI exits 2.
  - Unparsable stdout, or a JSON missing a key above: a `VerbError` that names the toolkit path.
  - A timeout kills the session. The error says the write may or may not have landed, that
    repeating the call is safe (`natural`), and names the candidate `.<name>.<pid>.tmp` (35.0 D4
    step 5) if it is left beside the file.
- **The verb's own checks** are only these:
  - the ref's syntax;
  - a cwd or `repo` that is not in a git work tree (`checks.CheckError`, named);
  - doc resolution: 1s D2's three steps, with no match or an ambiguous match named;
  - the scope;
  - `max_bytes >= 0`;
  - `repo` for writes;
  - for `attr_set`: a `values` entry with no `=`, or a key that is both set and unset, is a
    `VerbArgsError`.

  It never checks `base`. The toolkit runs its no-op rule before its base check, and a replay
  depends on that order (35.0 D4 step 1). `max_bytes`, `key`, `values` and `unset` are ignored by
  the actions that do not take them.
- **Toolkit changes this task makes,** upstream first (35.0 D6's order, with the lead's step
  between):
  - `--json` on `attr get|set`, with the shapes in [[#d3-attr-json]];
  - the stream rule above, if 35.0's build leaves it unsaid;
  - the unshifted `section` and `attr` argv, if 35.0's build shifted it;
  - a re-pin of `tools/gmd/UPSTREAM`.

  The write lock is not among them: 35.0 D4 builds it ([[#d7-concurrency]]). {#d3-body}

## D4. Results and rendering {#d4-results}

- **The result** is the toolkit's JSON: 35.0 `#d4-read` and `#d4-replace`, and
  [[#d3-attr-json]] for the `attr` actions. The verb adds `ref`, `doc_id`, `repo`, `path`
  (relative to `repo`) and `toolkit`. A replace's `diff` is cut by the toolkit at `--max-bytes`,
  which the verb passes from `max_bytes`.
- **CLI.**
  - `read`: stdout is `text` exactly; stderr gets 1s D3's line.
  - `replace` and `attr-set`: stdout is the diff. stderr gets one line: `rmx section: <path>
    #<anchor> dry run|applied|unchanged base <12 hex> [-> <12 hex>]`, with the lint findings
    reported as unjudged.
  - `attr-get`: stdout is the `key: value` lines, or the bare value when a KEY is given. A node
    with no attributes prints nothing and exits 0. A KEY the node lacks exits 1, naming it.
  - `--json` prints the result. Exit 0 means done or no change, 1 refused, 2 usage.
- **The lean edit** is `read` (which returns `sha`) and then `replace apply=true base=<sha[:12]>`:
  two calls, with the dry run optional. Changing one field of a record is one `attr_set`; a queue
  reshuffle is an `attr_set` on each moved record's `order` (35.3, Q309). An `attr_set` returns
  the section's new `sha`, so a `replace` of the same section can follow it without a read; a
  `base` taken before the `attr_set` is stale and refused.
  {#d4-body}

## D5. Scope {#d5-scope}

1s D5 is unchanged:

- The verb reads and writes only a GMD file whose resolved path is inside `top`.
- It refuses anything under `.git/`, `.refmatrix/` and `~/.claude/projects/`.
- Reads are held to the same scope.
- The toolkit writes the file and nothing else. {#d5-body}

## D6. How a write reaches a doc {#d6-reach}

| caller | runs in | writes | the store learns |
|---|---|---|---|
| `rmx section` in a littlebig clone (the deployed `rmx` on `PATH`) | the caller's process; no daemon | the clone (its cwd's top), with the clone's toolkit | nothing, until the lead merges the branch; then the dev-tree daemon's watcher sees the merged files |
| `rmx section` in the dev tree | the caller's process | the dev tree | its daemon's watcher: the rename is an `on_moved` to the doc, which is synced after the 500 ms debounce |
| the mod tool `mcp__rmx__section` | the session store's daemon, in its verb host (deployed code) | the tree that `repo` names (required for a write): the dev tree, or a clone | as in the two rows above, for that tree |

- The verb makes no daemon call, so a dev-tree write is ingested exactly as an editor's would be.
- `rmx section read` reads the file and never lags. `rmx context <doc>#<anchor>` lags by the
  debounce plus the sync.
- A daemon that is down only stops the mod row. The CLI rows need no daemon. {#d6-body}

## D7. Concurrent edits {#d7-concurrency}

- **The lock is 35.0's.** The section-write lock is defined in [[task-35.0-gmd-0-2#d4-write]]
  and built by 35.0's GREEN, because 35.0 builds first. This was moved there by the lead on
  2026-12-07, from the L552 review's `#t354-lock-order`, and it replaces this section's earlier
  definition and Q301's placement. The verb defines no lock of its own; it relies on these
  properties of 35.0's lock:
  - every toolkit write (`section set --apply`, an applying `attr set`, `view render`) holds it
    from reading B0 until the rename, and dry runs and reads take none;
  - it excludes a writer in another process (the CLI against the daemon's verb host), and it is
    released when its holder dies;
  - its wait is bounded per call, and when the bound runs out the write is refused (exit 1),
    naming what holds the lock.
- **What the verb passes.** L from [[#d3-toolkit]], the budget, as the lock-wait option 35.0 D4
  names.
- **Reads need no lock.** The rename is atomic, so a reader, the watcher's ingest included, sees
  either the old bytes or the new.

| case | what each caller gets |
|---|---|
| two writes to different sections or records of one file, or to different keys of one record | the second waits, reads the new B0 (its section's `base` still matches; an `attr_set` has none), and both land |
| two writes to the same section | the second's `base` is stale, so it is refused naming the current sha; re-read and retry |
| two `attr_set` calls on the same key | the last writer wins; each result's diff shows the value it replaced |
| a writer that takes no lock (an editor, the Edit tool, a git checkout or merge) | before the toolkit's re-read: the verb is refused (the file changed). In the milliseconds between that re-read and the rename, one of the two changes can be lost. This is named, not closed: POSIX has no compare-and-rename |
| a `view render` (35.0 `#amend-render`, 35.3 D6) while an `attr set` writes one of the records it reads in another file | 35.0's lock serializes the writes to what a write changes; a render takes no lock on the record files it only reads. A render taken during the record's write can read the old record, and so writes a stale view, which lint's `stale-view` reports only at the next gate. The lock does not make renders exact |

{#d7-body}

## What carries over from 1s {#carry}

| 1s item | in 35.4 |
|---|---|
| D1 verb | **changes:** four actions (Q1), `apply` per action, the engine is resolution plus an adapter, and the CLI takes `rules check`'s form |
| D2 addressing | the ref syntax, the doc-id walk and the doc-level refusals **carry**. Anchor-to-node, the block extent and the anchor-level refusals, the difflib suggestion included, **move** to 35.0 D3 (`#d3-refusals`) and are passed on verbatim. A ref with no anchor is passed as `FILE#` |
| D3 read | **carries** (the shape now comes from the toolkit's `--json`) |
| D4 replace | **moves** to 35.0 D4, which also holds the write lock ([[#d7-concurrency]]). "A missing `base` is a `VerbArgsError`" **changes** to the toolkit's refusal, which comes after its no-op check |
| D5 scope | **carries** |
| R1 | **carries** as R1, with one block anchor added |
| R2 (block extents) | **drops** to 35.0 B1 |
| R3 | **carries** as R2. Doc-level reasons are the verb's; anchor-level reasons are the toolkit's, passed on verbatim |
| R4 | **carries** as R3 |
| R5, R6, R7 | **merge** into R5: one dry run and one apply per surface. 35.0 B2 and B5 hold the splice and base matrix |
| R8 | **shrinks** to R5's drop-name mapping. 35.0 B3 holds the graph diff |
| R9 | **carries** as R6, with only the shape cases 35.0 B3 does not list |
| R10 | **drops** to 35.0 B4. `lint.unjudged` stays in R5. "lint: not run" **drops** (Q-b) |
| R11 | **carries** as R7, with `attr_set` added |
| R12 | **carries** as R9, with a host `attr_set` and no `repo` added |
| R13 | **carries** as R11, with the `attr` rows added: the seed count is `master`'s plus 3 (60 after 26.5). R12, the store-less exemption, is **new** |
| mutants | **move** to 35.0, one by one: the extent ends at a heading of any level (35.0 mutant 6); the owner left out of an edge's identity (35.0 B3's move case); the graph diff covering the span only (35.0 mutant 7); apply skipping the base check (35.0 mutant 9); lint judged by its exit code (35.0 mutant 8); no chmod (35.0 B2's mode). Two **stay here**: scope by string prefix (mutant 7) and the no-op check after the base check (mutant 4) |
| live check | **carries**, re-sized: the POP's `#queue` now fits the budget; it adds an `attr-set`, and the lead's mod-tool read after the deploy |
| files | **changes:** the toolkit is now changed, upstream first; the engine module becomes resolution plus an adapter; `ingest_gmd.py` is still not changed. "No ADR" **carries** |
| Q-a, Q-c, Q-e, Q-f, Q-h | **carry.** Q-a now covers `attr_set`, Q-e adds `attr-get` and `attr-set`, and Q-f still fits `#queue` |
| Q-b | **drops:** the toolkit carries its own lint, and a missing toolkit is refused (Q2) |
| Q-d | **carries:** not on any agent's tool list (risk 1) |
| Q-g | **superseded** by L524 and 35.0 D3 |

{#carry-table}

## RED tests {#red}

- **The fixture** is a project under `rmx_sandbox.short_root("sec")`, created with `git init`,
  `.gmd/config.yml` (`project: fx`), and `tools/gmd/{lint.py,section.py}` copied from the repo.
  `HOME` is `<root>/home`, with no `claude_tools/gmd`. `REFMATRIX_ROOT` is unset and there is no
  `.refmatrix/`.
- **The docs:**
  - `docs/a.md` (`id: adoc`, `gmd: "0.2"`, mode 0640), in this order:
    - `# A {#root}`;
    - `## One {#one}`, with prose, `rel: depends-on -> [[bdoc#x]]`, and a list item
      `{#li kind=step}` that has a continuation line and a nested item;
    - `### Sub {#sub}`;
    - `## Two {#two}`, whose attribute block is `state: open`, `next: fix`;
    - a fence holding `## Fake {#fake}`;
    - `## Big {#big}`, about 20 KB of short lines.
  - `docs/b.md` (`id: bdoc`, `gmd: "0.1"`, `## X {#x kind=store}`);
  - `docs/stemonly.md` (GMD, no `id`, `## S {#s}`);
  - `docs/t1.md` and `docs/t2.md` (both `id: twin`);
  - `docs/dup.md` (GMD, `{#one}` on two headings);
  - `notes/plain.md` (no `gmd:`);
  - a sibling project, `proj2/`, holding `a.md`.
  - The `.refmatrix/` cases plant a GMD file `.refmatrix/s.md` in their own test, so the refusal
    is the scope rule, not a missing file.
- **Entry points.** The CLI (`CliRunner`, with the cwd in the project) runs every row. The verb
  host runs the rows marked H: a module-scoped `HostDaemon` with `HttpUnixClient`, `POST
  /v1/verbs/rmx_section`, which is the mod tool's path. RED's base has 35.0's slice B merged.
- **E at HEAD:** the CLI gives `No such command 'section'`, the host gives `404 UnknownVerb`, and
  R10 gives `KeyError: 'rmx_section'`.

| # | test (`tests/test_gmd_section_verb.py`) | asserts |
|---|---|---|
| R1 | `test_read_resolves_the_ref_in_the_tree` [`adoc#one`, `docs/a.md#one`, `fx/adoc#one`, `[[adoc#one]]`, `stemonly#s`, `adoc#li`; H: `adoc#one`] | `text` is the fixture's literal bytes from `## One` through `### Sub`'s last line (`adoc#li`: the item, its continuation and the nested item); `bytes`, `sha == sha256(text)`, `lines`, children `[sub]`; `doc_id`, `path`; `toolkit` is the project's copy; CLI stdout is exactly the text, and stderr is 1s D3's line; no `.refmatrix/` is created in the project or in HOME |
| R2 | `test_read_refuses_what_it_cannot_address` [no doc, `twin`, `notes/plain.md#x`, `adoc` with no anchor, `../proj2/a.md#one`, `.refmatrix/s.md#a`, `adoc#nope`, `adoc#fake`, `adoc#_h1`, `dup#one`, a cwd outside any git tree] | exit 1, each with its reason: the three lookups tried; both twin paths; not GMD; the top-level anchors listed; outside the tree; a store file; not a git tree. The four anchor cases carry the toolkit's reason verbatim, naming the anchor |
| R3 | `test_read_is_bounded_by_max_bytes` [`adoc#big` at the default, 100, 0, -1] | whole lines, `truncated`, and the whole section's `bytes` and `sha`; the stderr names the cut and the children; -1 is a usage error |
| R4 | `test_the_toolkit_is_the_trees_then_the_home` [the tree's copy; the tree's copy removed and `<HOME>/claude_tools/gmd` added; neither] | `toolkit` names the one that ran; with neither, it is refused naming both paths and nothing is written |
| R5 | `test_replace_dry_run_then_apply_with_the_reads_base` [CLI; H with `repo`] | the dry run carries a diff, `base`, the graph and `lint.unjudged`, and leaves the bytes, inode and mtime unchanged. The apply with the *read's* `sha[:12]` leaves the bytes outside the span identical, changes the inode, keeps mode 0640, and a new read returns the new sha. Dropping `### Sub` is refused unnamed and applies with `drop_anchors=["sub"]` / `--drop-anchor sub`. Dropping the `rel:` is refused, printing the edge, and applies when that printed form is passed as `drop_edges` / `--drop-edge`. No `.tmp` is left |
| R6 | `test_replace_refuses_content_that_is_not_the_section` [`#one` at level 3, `#li` split in two, `{#two}` reused, two anchors on one line] | refused; the file is unchanged |
| R7 | `test_replays_are_no_ops` [replace with the current content and no base; the same with a stale base; `attr_set` of the same values twice] | `changed: false`; the bytes, inode and mtime are unchanged |
| R8 | `test_attr_get_and_set_by_ref` [`adoc#two`: get all; get `state`; get `owner` (absent); set `state`; add `owner`; `--unset next`; `--dry-run`; a `values` entry with no `=`; `owner=` with no value; then a `replace` of `#two` with the `attr_set`'s `sha[:12]` as `base`. `adoc#one` (no attributes); `adoc#li` (inline only); `bdoc#x` (0.1): get, and set] | get prints `state: open` and `next: fix`, or the bare value; the absent KEY exits 1 naming it; `adoc#one` gives `attrs: {}`, exit 0 and an empty stdout; `adoc#li` gives `kind: step` with `inline: ["kind"]`; `bdoc#x` get gives `kind: store`. A set changes only the block's lines; the dry run writes nothing; the entry with no `=` is a usage error from the verb, and `owner=` one from the toolkit (exit 2); the `attr_set`'s `sha` equals a fresh read's, and the `replace` applies; `bdoc#x` set is refused with `attributes need gmd: "0.2"` |
| R9 | `test_writes_stay_in_repo_gmd_files` [a non-GMD file, a `.refmatrix/` file, a `docs/` symlink to a GMD file outside, a memory file under `<HOME>/.claude/projects/-p/memory/` with `repo=<HOME>/.claude` as a git tree; H: `replace` without `repo`; H: `attr_set` without `repo`] | refused; nothing is written at the target |
| R10 | `test_concurrent_writes_through_the_verb` [the test holds 35.0 D4's lock on `docs/a.md`, taken the way 35.0's own lock test takes it, with `RMX_SECTION_LOCK_WAIT_S=0.3`; two threads of `VERBS["rmx_section"].run` apply `#one` and `#two`, each with its read's base; two apply `#one` with one base; two `attr_set` on `#two`, one on `state` and one on `next`] | held: refused within the budget, naming what holds the lock, and the file is unchanged. Two sections: both changes are in the file. Same section: one applies and the other is refused naming the current sha. Two keys: both values are in the block |

{#red-table}

**R11: rows in `tests/test_verb_parity.py`.** {#red-parity}

- `PAIRING["rmx_section"] = (("section", "read"), {}, {"action", "content", "base", "apply",
  "drop_anchors", "drop_edges", "key", "values", "unset", "repo"})`, and `CLI_INVOKE`.
- `_ACTIONS_SEED`, `CLI_ACTION_INVOKE` and `ACTION_PAIRING` get a row each for `replace`,
  `attr-get` and `attr-set`. The count assert in `test_cli_actions_are_the_seeded_dispatcher_twins`
  becomes the count `master` holds at RED's base, plus 3. It is 57 at `e775278e`. 26.5 (merged
  earlier in 0.94.0, L548) adds no action twin, because its `rmx memory organise` is one command
  path, a `CLI_MAP` twin ([[task-26.5-memory-organise-verb#d1-cli]]). So after both land it is
  60.
- `ACTION_SHAPE_DIFFERENCES` gets rows for the `multiple=True` options and for the `KEY=VALUE`
  positionals.
- The E lines are 1s R13's, with the three action paths named.

**R12: rows in `tests/test_global_memory.py`'s `_STORELESS_EXEMPT`.** RED adds
`("rmx_section", "replace")` and `("rmx_section", "attr_set")`, each with the reason "writes a GMD
file in the named repo through the GMD toolkit; no store row". Without them, the census case of
`test_every_write_verb_is_refused_storeless_or_exempt` goes red on GREEN's verb, and GREEN may not
edit tests. `verbs.writes_memory` is not edited. E at HEAD: the `census` case fails, naming
`rmx_section` as a stale exempt entry. {#red-storeless}

**Mutants GREEN kills:**

1. a doc resolved through the store (R1);
2. the toolkit taken from the running code's own tree (R4, the neither case);
3. a write without `repo` defaulting to the server's project (R9 H);
4. the verb checking `base` before the toolkit's no-op (R7);
5. no lock, or one not honoured (R10);
6. exit 1, or a dropped reason, read as success (R2, R6);
7. scope checked by string prefix (R2 `proj2`, R9 symlink);
8. a cut in the middle of a line (R3);
9. a refusal read from stdout, which loses the toolkit's reason (R2, R6);
10. an `attr set` result with no `sha`, or the pre-write one (R8's chained `replace`). {#mutants}

**Live check.** GREEN runs these in its clone, with the dev venv's `python -m refmatrix`, no store
and an unbumped version:

- `section read plan-of-plans#queue`;
- `section read bug_registry#bug-548`;
- a dry-run replace of `#bug-548` with one word changed;
- an `attr-set` on a 0.2 scratch copy.

It reports the bytes returned against each file's size, and each call's time. After the deploy,
the lead reads one section with the mod tool. {#live-check}

## Files {#files}

- **Source:**
  - new `src/refmatrix/gmd_section.py`;
  - `verbs.py`: the verb, plus its `CLI_MAP`, `CLI_ACTIONS` and `ACTION_DEFAULTS` rows;
  - new `cli/section_cmds.py`, with its import in `cli/__init__.py`;
  - `mod/src/generated/*`, from `python -m refmatrix.modgen --write`.
- **Generated docs:** `docs/ARCHITECTURE.md`'s `cli-tree` section, re-rendered by
  `scripts/gen-cli-tree.py` for the new `rmx section` group (GREEN's step).
  `tests/test_docs_generated.py::test_cli_tree_section_equals_its_render` holds it.
- **Toolkit, upstream first** ([[#d3-toolkit]]): `section.py` (the `attr` `--json`, and the
  stream and argv rules if 35.0's build left them out), plus `tools/gmd/UPSTREAM`.
- **Tests:**
  - new `tests/test_gmd_section_verb.py`;
  - `tests/test_verb_parity.py` (R11);
  - `tests/test_global_memory.py` (R12).

  There is no new mock: `HostDaemon`'s seams are registered (task 24.2), and R10's lock holder
  is a real second writer.
- **Not changed:** `ingest_gmd.py`, `store.py`, `daemon.py`, `verbs_host.py`, the hooks and the
  agent definitions.
- **No ADR is needed.** The verb follows ADR 0008 (one verb, generated twins, `natural`) and
  ADR 0006 (an engine module behind a thin verb). Runtime use of the toolkit already has
  precedent ([[#found-toolkit]]). {#files-body}

## Risks {#risks}

1. **The pattern of 0930-CF1** ([[2026-12-07-pattern-generated-config-ahead-of-runtime]]). From
   the deploy's `git pull` until the daemons restart, the mod lists `section` and the host answers
   404. So no instruction, skill or agent definition names `rmx section` or
   `mcp__rmx__section` before 0.94.0 is deployed.
2. **The daemon runs `section.py` from whatever tree `repo` names.** This is the trust
   `rmx_rules_check` already has for a tree's check units, over the user-only socket.
3. **Skew between the deployed verb and a tree's toolkit.** The verb's key check refuses with the
   toolkit's path. Corrected at the merge (bsd-354 S3, bug-692): the verb probes the toolkit before
   an `attr set` and refuses an older one before it writes; a malformed exit-0 answer to a write is
   reported as exited 0 (written, or no change) with the missing keys and the toolkit named, never as
   refused, so the caller reads the section again.
4. **A write can wait out another write's lint.** 35.0's lock is held across the two lint runs,
   about 1.5 s measured, and the verb's budget bounds the wait ([[#d3-toolkit]]).
5. **`verbs.py` is over the ceiling, and 29.5b may move the registry first.** The verb's roughly
   40 lines move with it; the engine module is not affected.
6. **The build order is 35.0, then 35.4.** 35.4's GREEN needs 35.0's slice B merged, with its
   lock, and the lead's upstream step for this task's toolkit changes (35.0 risk 4). 35.3's
   `view render` takes 35.0's lock, so it does not wait on 35.4.

Each decision was checked against these risks; none contradicts them. {#risks-body}

## Questions {#questions}

Answered by L546 (2026-12-07), each as recommended; the text above is the approved design.

- **Q1 = Q299: (a).** The verb carries `attr_get` and `attr_set`: 35.3's records make one field
  the cheapest edit (R8, two parity rows, `--json` on `gmd attr`).
- **Q2 = Q300: (a).** The tree's `tools/gmd/section.py`, then the canonical home, else refused.
- **Q3 = Q301: (a), then moved.** L546 put the write lock in `section.py`, built by 35.4's
  GREEN. The lead then moved it into 35.0's D4, because 35.0 builds first (2026-12-07, the L552
  review's `#t354-lock-order`). 35.4 takes the lock from the toolkit ([[#d7-concurrency]]), and
  R10 still tests it through the verb.
- **Q4 = Q302: (a).** The CLI on every RED row and the verb host (the mod tool's path) on R1, R5
  and R9; `rmx mcp` by the generated-schema parity only. {#questions-list}
