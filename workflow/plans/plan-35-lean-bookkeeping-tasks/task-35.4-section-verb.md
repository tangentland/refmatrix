---
gmd: "0.1"
id: task-35.4-section-verb
title: "Task 35.4: the section verb (POP row 1s): read, replace and set the fields of one GMD section by <doc-id>#<anchor>, on 35.0's toolkit"
tags: [task, feature, gmd, verbs, cli, mod, plan-35, bookkeeping]
metadata:
  node_type: task
  status: drafting
  kind: feature
  plan: plan-35-lean-bookkeeping
  pop_row: 1s
  created: 2026-12-07
  updated: 2026-12-07
---

# Task 35.4: the section verb {#root}

> Plan-35 task 35.4 = POP row 1s · kind: feature (RED and GREEN apart) · rulings L466, L468,
> L524, L534, L536 · 0.94.0, first, after 35.0 · read at `0b56bc61` · status drafting (the lead
> approves).

rel: implements -> [[plan-35-lean-bookkeeping#tasks]]
rel: amends -> [[task-1s-gmd-section-verb]]
rel: depends-on -> [[task-35.0-gmd-0-2#d3-extent]]
rel: depends-on -> [[task-35.0-gmd-0-2#d4-write]]
rel: depends-on -> [[task-35.0-gmd-0-2#d6-home]]
rel: derives-from -> [[task-35.0-gmd-0-2#downstream]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-354]]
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
   `/usr/bin/python3`, Python 3.9.6, while `section.py` needs Python 3.10 or later. {#found-toolkit}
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
- **How it runs.** The argv is `[subproc.python_executable(), <toolkit>, <the argv the gmd
  dispatcher passes on: section get|set, attr get|set …>, --json]`. The cwd is `top`, content
  goes on stdin (`--content-file -`), and the process starts with `start_new_session=True`. It is
  bounded by the verb's remaining budget. The verb never goes through `gmd`, because that runs
  Python 3.9 ([[#found-toolkit]]).
- **Mapping the answer.**
  - Exit 0: the parsed JSON plus the verb's fields.
  - Exit 1: a `VerbError` that carries the toolkit's reason verbatim, prefixed with the ref.
  - Exit 2, unparsable stdout, or a JSON missing a key the verb reads: a `VerbError` that names
    the toolkit path. None of these is ever a result.
  - A timeout kills the session. The error says the write may or may not have landed, that
    repeating the call is safe (`natural`), and names any `.*.tmp` candidate newer than the call
    that is left beside the file.
- **The verb's own checks** are only these: the ref's syntax, doc resolution (1s D2's three steps,
  with ambiguity named), scope, `max_bytes >= 0`, and `repo` for writes. It never checks `base`.
  The toolkit runs its no-op rule before its base check, and a replay depends on that order.
- **Toolkit changes this task makes,** upstream first (35.0 D6's order, the lead's step between):
  - `--json` on `attr get|set` (only if Q1 is (a));
  - D7's lock and `--lock-wait`;
  - one sentence in SPEC §6b;
  - a re-pin of `tools/gmd/UPSTREAM`. {#d3-body}

## D4. Results and rendering {#d4-results}

- **The result** is the toolkit's JSON (35.0 D4: 1s D3's read shape and 1s D4's replace shape; for
  `attr_get`, `{anchor, gmd, attrs}`; for `attr_set`, `{changed, applied, diff, attrs}`). The verb
  adds `ref`, `doc_id`, `repo`, `path` (relative to `repo`) and `toolkit`. It cuts a replace's
  `diff` to `max_bytes` of whole lines.
- **CLI.**
  - `read`: stdout is `text` exactly; stderr gets 1s D3's line.
  - `replace` and `attr-set`: stdout is the diff. stderr gets one line: `rmx section: <path>
    #<anchor> dry run|applied|unchanged base <12 hex> [-> <12 hex>]`, with the lint findings
    reported as unjudged.
  - `attr-get`: stdout is the `key: value` lines, or the bare value when a KEY is given.
  - `--json` prints the result. Exit 0 means done or no change, 1 refused, 2 usage.
- **The lean edit** is `read` (which returns `sha`) and then `replace apply=true base=<sha[:12]>`:
  two calls, with the dry run optional. Changing one field of a record is one `attr_set`.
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

- **The lock (amends 35.0 D4; a toolkit change).** Every toolkit write (`section set --apply`,
  `attr set`, `view render`) holds an exclusive `flock` on the *resolved* file's directory, from
  reading B0 until the rename.
  - It waits at most `--lock-wait S` (default 10 s); after that it is refused with `another GMD
    write holds <dir> (waited S s)`.
  - Dry runs and reads take no lock. The rename is atomic, so a reader, the watcher's ingest
    included, sees either the old bytes or the new.
  - A killed toolkit's lock is released by the kernel.
- **The verb's knob.** The verb passes `--lock-wait` from `RMX_SECTION_LOCK_WAIT_S` (envknob,
  default 10 s), capped by its remaining budget.

| case | what each caller gets |
|---|---|
| two writes to different sections or records of one file | the second waits, reads the new B0 (its section's `base` still matches), and both land |
| two writes to the same section | the second's `base` is stale, so it is refused naming the current sha; re-read and retry |
| two `attr_set` calls on the same key | the last writer wins; each result's diff shows the value it replaced |
| a writer that takes no lock (an editor, the Edit tool, a git checkout or merge) | before the toolkit's re-read: the verb is refused (the file changed). In the milliseconds between that re-read and the rename, one of the two changes can be lost. This is named, not closed: POSIX has no compare-and-rename |

{#d7-body}

## What carries over from 1s {#carry}

| 1s item | in 35.4 |
|---|---|
| D1 verb | **changes:** four actions (Q1), `apply` per action, the engine is resolution plus an adapter, and the CLI takes `rules check`'s form |
| D2 addressing | the ref syntax, the doc-id walk and the doc-level refusals **carry**. Anchor-to-node and the block extent **move** to 35.0 D3. The difflib suggestion **drops** unless the toolkit prints one |
| D3 read | **carries** (the shape now comes from the toolkit's `--json`) |
| D4 replace | **moves** to 35.0 D4 and is **amended** by D7. "A missing `base` is a `VerbArgsError`" **changes** to the toolkit's refusal, which comes after its no-op check |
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
| R13 | **carries** as R11, with the `attr` rows added: the seed goes 57 → 60 |
| mutants | **move** to 35.0's mutants 6-9 and its B2 and B3 rows, except scope-by-prefix and the order of the no-op check, which stay here |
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
  - `docs/a.md` (`id: adoc`, `gmd: "0.2"`): `## One {#one}` with a `rel:`, a list item `{#li}`
    and `### Sub {#sub}`; `## Two {#two}` with `state: open` and `next: fix`; and a fenced
    `## Fake {#fake}`;
  - `docs/b.md` (`bdoc`, 0.1);
  - `docs/stemonly.md`;
  - `docs/t1.md` and `docs/t2.md` (both `id: twin`);
  - `notes/plain.md` (no `gmd:`);
  - a sibling project, `proj2/`.
- **Entry points.** The CLI (`CliRunner`, with the cwd in the project) runs every row. The verb
  host runs the rows marked H: a module-scoped `HostDaemon` with `HttpUnixClient`, `POST
  /v1/verbs/rmx_section`, which is the mod tool's path. RED's base has 35.0's slice B merged.
- **E at HEAD:** the CLI gives `No such command 'section'`, the host gives `404 UnknownVerb`, and
  R10 gives `KeyError: 'rmx_section'`.

| # | test (`tests/test_gmd_section_verb.py`) | asserts |
|---|---|---|
| R1 | `test_read_resolves_the_ref_in_the_tree` [`adoc#one`, `docs/a.md#one`, `fx/adoc#one`, `[[adoc#one]]`, a stem ref, `adoc#li`; H: `adoc#one`] | `text` is the fixture's literal bytes from `## One` through `### Sub`'s last line; `sha`, `lines`, children `[sub]`; `toolkit` is the project's copy; CLI stdout is exactly the text; no `.refmatrix/` is created in the project or in HOME |
| R2 | `test_read_refuses_what_it_cannot_address` [no doc, `twin`, `notes/plain.md#x`, `adoc` with no anchor, `../proj2/a.md#one`, `.refmatrix/s.md#a`, `adoc#nope`, `adoc#fake`, `adoc#_h1`] | exit 1 with the reason; the last three carry the toolkit's reason verbatim, naming the anchor |
| R3 | `test_read_is_bounded_by_max_bytes` [the default on a 20 KB section, 100, 0, -1] | whole lines, `truncated`, and the whole section's `bytes` and `sha`; the stderr names the cut and the children; -1 is a usage error |
| R4 | `test_the_toolkit_is_the_trees_then_the_home` [the tree's copy; the tree's copy removed and `<HOME>/claude_tools/gmd` added; neither] | `toolkit` names the one that ran; with neither, it is refused naming both paths and nothing is written |
| R5 | `test_replace_dry_run_then_apply_with_the_reads_base` [CLI; H with `repo`] | the dry run carries a diff, `base`, the graph and `lint.unjudged`, and leaves the bytes, inode and mtime unchanged. The apply with the *read's* `sha[:12]` leaves the bytes outside the span identical, changes the inode, keeps mode 0640, and a new read returns the new sha. Dropping `### Sub` is refused unnamed and applies with `drop_anchors=["sub"]` / `--drop-anchor sub`. No `.tmp` is left |
| R6 | `test_replace_refuses_content_that_is_not_the_section` [the level changed, a block split in two, `{#two}` reused, two anchors on one line] | refused; the file is unchanged |
| R7 | `test_replays_are_no_ops` [replace with the current content and no base; the same with a stale base; `attr_set` of the same values twice] | `changed: false`; the bytes, inode and mtime are unchanged |
| R8 | `test_attr_get_and_set_by_ref` [get all; get `state`; set; add; `--unset`; `--dry-run`; `bdoc#x` (0.1)] | only the block's lines change; the dry run writes nothing; the 0.1 doc is refused with `attributes need gmd: "0.2"` |
| R9 | `test_writes_stay_in_repo_gmd_files` [a non-GMD file, a `.refmatrix/` file, a `docs/` symlink to a GMD file outside, a memory file under `<HOME>/.claude/projects/-p/memory/` with `repo=<HOME>/.claude` as a git tree; H: `replace` without `repo`; H: `attr_set` without `repo`] | refused; nothing is written at the target |
| R10 | `test_writes_to_one_directory_serialize` [the test holds `docs/`'s flock with `RMX_SECTION_LOCK_WAIT_S=0.3`; two threads of `VERBS["rmx_section"].run` apply `#one` and `#two`; two apply `#one` with one base] | held: refused naming `docs/`, and the file is unchanged. Two sections: both changes are in the file. Same section: one applies and the other is refused naming the current sha |

{#red-table}

**R11: rows in `tests/test_verb_parity.py`.** {#red-parity}

- `PAIRING["rmx_section"] = (("section", "read"), {}, {"action", "content", "base", "apply",
  "drop_anchors", "drop_edges", "key", "values", "unset", "repo"})`, and `CLI_INVOKE`.
- `_ACTIONS_SEED`, `CLI_ACTION_INVOKE` and `ACTION_PAIRING` get a row each for `replace`,
  `attr-get` and `attr-set`, so the seed goes 57 → 60.
- `ACTION_SHAPE_DIFFERENCES` gets rows for the `multiple=True` options and for the `KEY=VALUE`
  positionals.
- The E lines are 1s R13's, with the three action paths named.

**Mutants GREEN kills:**

1. a doc resolved through the store (R1);
2. the toolkit taken from the running code's own tree (R4, the neither case);
3. a write without `repo` defaulting to the server's project (R9 H);
4. the verb checking `base` before the toolkit's no-op (R7);
5. no lock, or one not honoured (R10);
6. exit 1, or a dropped reason, read as success (R2, R6);
7. scope checked by string prefix (R2 `proj2`, R9 symlink);
8. a cut in the middle of a line (R3). {#mutants}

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
- **Toolkit, upstream first** ([[#d3-toolkit]]): `section.py`, SPEC §6b, `tools/gmd/UPSTREAM`.
- **Tests:** new `tests/test_gmd_section_verb.py`; `tests/test_verb_parity.py`. There is no new
  mock: `HostDaemon`'s seams are registered (task 24.2), and R10's lock is a real second writer.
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
   toolkit's path; it never returns a wrong result.
4. **The lock covers a whole directory.** A POP write can wait out one bug-registry write: about
   1.5 s of lint, measured.
5. **`verbs.py` is over the ceiling, and 29.5b may move the registry first.** The verb's roughly
   40 lines move with it; the engine module is not affected.
6. **GREEN needs 35.0's slice B merged** and the lead's upstream step for the toolkit changes
   (35.0 risk 4).

Each decision was checked against these risks; none contradicts them. {#risks-body}

## Questions {#questions}

- **Q1.** Should the verb have the `attr_get` and `attr_set` actions? **(a, rec)** Yes: 35.3's
  records make one field the cheapest edit (cost: R8, two parity rows, `--json` on `gmd attr`).
  (b) No: only read and replace, with fields edited by `gmd attr set` in a shell.
- **Q2.** Which toolkit runs? **(a, rec)** The tree's `tools/gmd/section.py`, then the canonical
  home, else refused. (b) Always the canonical home. (c) Only the tree's.
- **Q3.** Where does the lock go? **(a, rec)** In `section.py`, built by 35.4's GREEN upstream
  first, with R10 here. (b) Folded into 35.0's slice B before that is built, with 35.0's RED
  gaining the test. (c) The verb locks around its own call only, which leaves `gmd` shell callers
  unserialized. (d) No lock: a parallel write is refused and retried, and the window before the
  rename stays open.
- **Q4.** Which surfaces get tested? **(a, rec)** The CLI on every row, and the verb host (the mod
  tool's path) on R1, R5 and R9. `rmx mcp` is covered by the generated-schema parity only. (b) 1s's
  [cli, mcp] on every row. {#questions-list}
