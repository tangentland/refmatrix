---
gmd: "0.1"
id: task-29.2-mypy-gate
title: "Task 29.2: a mypy commit gate — strict on verbs / query / store / handoff / mcp, a baseline that only falls for the rest, and the casts that hide a real type removed (bug-235)"
tags: [task, plan-29, typing, mypy, gate, protocol, query, pql, code-quality]
metadata:
  node_type: task
  status: pending
  plan: plan-29-code-quality
  created: 2026-11-14
  updated: 2026-11-26
---

# Task 29.2: the mypy gate {#root}

> Plan: [[plan-29-code-quality]] ([[plan-29-code-quality#t2]])
> Status: Pending
> Depends on: 29.4 (the healed suite) and 29.5 (the module split), per
> [[plan-29-code-quality#order]]. Runs AFTER the query half of [[task-29.3-converge-shapes]];
> the files both touch are ordered in [[#seam]].
> Review input folded 2026-11-14: [[plan-review-fable-2026-11-14-queue#b1]],
> [[plan-review-fable-2026-11-14-queue#p29-4]],
> [[plan-review-fable-2026-11-14-store#plan29-converge-candidates]] ([[#fold]]).
> Decided: `plan-29 D4` = (c), a normalised-AST derive hash (user, ruling L106; [[#d4]], [[#r7]]).
> Revision round 2 (ruling L105, on ch-bsd spec review r1): [[#rev-round-2]].
> Revision round 3 (ruling L108, on ch-bsd spec review r2): [[#rev-round-3]].
> Revision round 4 (ruling L110, on ch-bsd spec review r3): [[#rev-round-4]].
> After ch-bsd spec review r4 (GO, MEH-only), ruling L111: [[#rev-l111]].
> Decided: `plan-29 D27` = (a), re-derive the affected passes as deploy B's closing step (lead, ruling L109; [[#d27]]).

rel: part-of -> [[plan-29-code-quality]]
rel: implements -> [[tdd-governance]]
rel: depends-on -> [[bug_registry#registry]]
rel: related-to -> [[task-29.3-converge-shapes]]
rel: reinforces -> [[feedback_clean_corpus_hides_a_dead_gate]]
rel: reinforces -> [[feedback_converge_repeated_shapes]]
rel: derives-from -> [[bsd-pattern-prereg-check-unrun-census]]
rel: derives-from -> [[bsd-pattern-guard-cannot-fire]]
rel: realizes -> [[constitution#project-1]]

**Amended 2026-11-26 (spec alignment).** align-r6-8 read this spec against `master` `f39f0742`;
the lead ruled in L296. What changed, each at its own site:
- AC-14 is the verify set per group and one full suite at the release gate, and the test
  strategy has no ch-bsd round of its own for R7 and R8 (L244, Q72 = b and Q73 = a; L296 (4):
  [[#acceptance]], [[#test-strategy]]);
- the `Store._connect` cast went with S1 `72b07b6d`, so its `isinstance` narrowing is dropped
  from [[#measured-casts]], [[#r6]], [[#files]] and [[#derive-hash]];
- the duckdb caveat is closed: the counts reproduce under 1.5.3 ([[#measured-duckdb]]);
- one commit gate with I1.e: if its runner is merged at the start, the type gate is a check
  unit there and `CLAUDE.md` gains no line (L296 (6): [[#r1]], [[#files]]);
- the test file for AC-6 to AC-8 is named for the behaviour ([[#files]]);
- the measured counts are re-read at the task's start ([[#measured-2026-11-26]]).

The revision rounds below are history and are not edited. {#amended-2026-11-26}

rel: derives-from -> [[spec-alignment-2026-11-26#rows-6-8]]

## What this task delivers {#summary}

1. `scripts/check-types.sh`: one command that runs mypy over `src/refmatrix` and exits 0 only when
   the strict modules have zero errors and no other module has more errors than its recorded
   baseline.
2. A baseline file whose counts can only go down.
3. `QueryEngine.run_pql` returns a typed result, which closes bug-235.
4. `_DaemonWriter` and `Store` meet one `typing.Protocol`; `_DaemonWriter.__getattr__` is removed.
5. No `typing.cast` is left in `src/refmatrix`.
6. `store.derive_code_hash` hashes a normalised form of each module, so an annotation-only or
   comment-only edit no longer marks any store `behind_code` ([[#r7]]; `plan-29 D4`). This lands
   first.
7. `rmx derive rehash`: moves a stamp to the new hash scheme only when it can prove the pass's
   files have not changed since the stamp was written, and changes nothing else about the stamp
   ([[#r8]]).

## Measured at `f3709d2` (before the 29.5 split) {#measured}

Every number below came from a script or a log that is committed with this spec
([[bsd-pattern-prereg-check-unrun-census#rule]]: a census sentence names its script and commit).
Scripts: `workflow/plans/plan-29-code-quality-tasks/census/`. Logs: `workflow/review-output/`.
mypy 2.4.1, Python 3.14, 78 source files. The task re-runs all of them at its own start commit
([[plan-29-code-quality#baseline-rule]]) and records the new numbers in its summary. {#measured-rule}

**Amended 2026-11-26 (L296).** Every count in this section, and every count below that quotes
it (203, 716, 527, the public surface, the 46 writer calls and 35 fall-through uses, the 5
signature differences), is the `f3709d2` record and is re-read at the task's start commit, as
the paragraph above says. The tree has grown since: the strict set, the writer surface and the
module list all differ at `f39f0742`
([[spec-alignment-2026-11-26-reports#rows-6-8]] holds that reading). A module added since has
errors, so it gets a cell at the start commit ([[#r3]]). {#measured-2026-11-26}

**Environment caveat: closed (amended 2026-11-26).** The numbers in this section were taken
under duckdb 1.5.2, and this paragraph warned that they could differ under 1.5.3. `.venv-eval`
now has 1.5.3, and align-r6-8 re-ran both censuses at `f3709d2` under duckdb 1.5.3 and mypy
2.4.1: 203 and 716, identical. [[#r3]] still makes the baseline name the duckdb version it was
recorded with. {#measured-duckdb}

### mypy with no configuration {#measured-default}

`mypy src/refmatrix` (log `mypy-baseline.log`, summary by `census/mypy_summary.py`):
**203 errors in 30 of 78 files**, 12.4 s wall.

| module | errors | module | errors | module | errors |
|---|---|---|---|---|---|
| store | 31 | ingest_gmd | 7 | recall_pack | 2 |
| context | 25 | hub | 7 | memory_layout | 2 |
| daemon | 19 | hooks | 6 | embed_worker | 2 |
| cli | 14 | modelsrv | 5 | sync | 1 |
| recall | 11 | consolidate | 5 | subproc | 1 |
| telemetry | 10 | cctree | 4 | search | 1 |
| stm | 10 | memory_index | 3 | pagerank | 1 |
| ingest | 10 | handoff | 3 | models_local | 1 |
| verbs | 8 | scan | 2 | launchctl | 1 |
| ui/server | 8 | reranker | 2 | helix | 1 |

Top error codes: `assignment` 57, `attr-defined` 38, `arg-type` 38, `union-attr` 15,
`var-annotated` 13, `dict-item` 8, `index` 7, `operator` 6, `misc` 6, `name-defined` 5,
`return-value` 4. `query` and `mcp` have 0 errors here, because an unannotated function body is
not checked by default. {#measured-default-codes}

The same run with `--python-version 3.10` (the floor `pyproject.toml` declares) gives the same
203 errors on the same lines (`mypy-py310-probe.log`). {#measured-py310}

### mypy under the configuration this task wires {#measured-gate}

Two runs, with the same result. `census/mypy-gate-wired.ini` is the configuration [[#r2]] wires,
complete: it adds `python_version = 3.10` and `enable_error_code = ignore-without-code` to the
first probe's flags (log `mypy-gate-wired.log`: 716 errors, 527 + 189, the same error set line
for line). The first probe, kept because the review re-ran it, is this one:

Config `census/mypy-gate-probe.ini`: `check_untyped_defs`, `warn_unused_ignores` and
`warn_redundant_casts` everywhere; the strict flags of [[#r2]] on the five modules. Log
`mypy-gate-probe.log`: **716 errors = 527 in the five strict modules + 189 in 29 other modules.**

| strict module | errors | by code |
|---|---|---|
| store | 257 | type-arg 133, no-untyped-call 49, no-untyped-def 31, assignment 22, no-any-return 11, arg-type 4, index 3, misc 2, name-defined 1, attr-defined 1 |
| verbs | 212 | type-arg 137, no-untyped-call 29, no-untyped-def 25, no-any-return 13, arg-type 5, other 3 |
| handoff | 27 | type-arg 15, no-untyped-def 5, no-untyped-call 4, assignment 2, str-unpack 1 |
| mcp | 22 | type-arg 10, no-untyped-call 7, no-untyped-def 5 |
| query | 9 | type-arg 3, no-untyped-def 3, no-untyped-call 2, var-annotated 1 |

The 527 are the work of [[#r2]]: 298 are `type-arg` (a bare `dict` / `list` in a signature), 91
`no-untyped-call`, 69 `no-untyped-def`, 24 `no-any-return`. The other 189 are the starting
baseline of [[#r3]]: cli 32, context 25, daemon 22, telemetry 12, stm 11, recall 11, ingest 10,
ui/server 8, ingest_gmd 7, hub 7, hooks 6, and 18 modules with 5 or fewer. {#measured-gate-split}

Public surface of the five (`census/census_public_annotations.py`, log
`census-public-annotations-f3709d2.log`): 233 public functions and methods, 208 fully annotated,
25 not (store 15, verbs 5, handoff 3, query 1, mcp 1). {#measured-public}

Two more probes, kept for the record:

- `mypy --strict` on everything: 2,422 errors in 67 files (`mypy-strict-probe.log`). This is NOT
  the target; it shows what "strict everywhere" would cost.
- A per-module section that says `strict = True` gives exactly that global result (2,422, the
  same per-module counts; `mypy-per-module-strict-key-probe.log`). In mypy 2.4.1 the `strict` key
  is not per-module, so the strict modules must list the individual flags. {#measured-strict-key}
- A section pattern with a partial wildcard (`refmatrix.sto*`) is rejected with one line
  ("Patterns must be fully-qualified module names, optionally with '*' in some components") and
  mypy then RUNS with that section ignored: 203 errors, none of them from the section's flag
  (`mypy-wildcard-pattern-probe.log`). So `refmatrix.store_*` cannot name 29.5's mixin modules,
  and a mistyped pattern leaves a module un-strict without failing the run. {#measured-wildcard}

### Casts and other ways a type is hidden {#measured-casts}

`grep -rn "cast(" src/refmatrix` finds 4 lines; 3 are `typing.cast`.

| site (symbol; file at `f3709d2`) | what it does | class | action |
|---|---|---|---|
| `_store` (`cli.py`): `cast(Store, _DaemonWriter(...))` | says a proxy with 18 methods and a `__getattr__` is a `Store` | HIDES a real type | removed by [[#r5]] |
| `QueryEngine.run_pql` (`query.py`): `cast("BitMap \| list", ...)` | hides the `int` that `Count()` returns; its own NOTE admits it | HIDES a real type (bug-235) | removed by [[#r4]] |
| `Store._connect` (`store.py`): `cast(sqlite3.Connection, con)` | narrowed the backend connection after `self._backend.kind == "sqlite"` | true at run time, unchecked | none: the cast went with the SQLite backend (S1 `72b07b6d`), so two `typing.cast` calls are left (amended 2026-11-26) |
| `vectors.py`: `now_naive.cast(pa.timestamp(...))` | a pyarrow array method | not a typing cast | none; the census of [[#r6]] must not flag it |

`# type: ignore` comments: 5, all with an error code (`mcp` 2 `attr-defined`, `daemon` 2
`assignment`, `daemon` 1 `misc`). Under `warn_unused_ignores` mypy reports the two `assignment`
ones as the wrong code (`method-assign`). They are counted and ratcheted by [[#r6]]. {#measured-ignores}

### `_DaemonWriter` against `Store` {#measured-writer}

`census/census_writer_surface.py` (log `census-writer-surface-f3709d2.log`; every fall-through
site in `census-writer-surface-fallthrough-f3709d2.log`):

- `_DaemonWriter` defines 18 public methods and a `__getattr__`; `Store` defines 127.
- 1 proxy method has no `Store` method of that name: `ingest_path`.
- 5 of the 17 shared names have different parameter lists: `with_partition` (`partition` vs
  `name`), `forget_memory` (`target` vs `name_or_id`), `bulk_forget_memories` and `prune_noise`
  (positional vs keyword-only), `link_cross_doc_coref` (the proxy lacks `max_sentences`).
- 46 `_store(...)` writer calls. On the objects they return the scan sees 57 attribute uses:
  22 go to an explicit proxy method, and **35 uses of 20 attributes fall through `__getattr__` to
  the lock-free reader.** Of those 20, 11 are mutations (`rename_partition`, `merge_partition`,
  `link_many`, `link_part_of`, `upsert_subject`, `retag_memory`, `repair_fragments`,
  `repair_entity_links_index`, `rebuild_entities_indexes`, `dump_catalog_to_log`, and the private
  `_connect`, 6 uses, which `__getattr__` refuses with `AttributeError`).

Read from the code, not reproduced: the sites checked (`partition_add`, `partition_rename`,
`import_`, `_subject_upsert`, `_subject_link`, the `retag` fallback) all sit in a branch taken
when no daemon answered. They are safe only while that stays true between the gate and the call;
the cast is what lets them compile. The scan follows names inside one function only, so 35 is a
floor; mypy over the Protocol is the complete count. {#measured-writer-note}

## Requirements {#requirements}

### R1: one gate command {#r1}

- `scripts/check-types.sh` is the entry, written like `scripts/lint-gmd.sh`: it finds the repo
  root, requires `.venv-eval/bin/python`, and hands over to `scripts/check_types.py`, which holds
  the logic so tests can call it with other paths.
- It is a separate script. It does NOT join `lint-gmd.sh`: that gate is the docs gate, tests run
  it on docs fixtures, and bug-230 showed that a second step inside one gate can die unseen.
- `CLAUDE.md` gains the command in `#development-commands` and one checklist line in
  `#before-commit` ("type gate exit 0: `./scripts/check-types.sh`").
- A suite test runs the gate on the checkout and requires exit 0, so the full suite fails on a
  type regression. There is no CI and no git pre-commit hook for either gate today.
  - **Amended 2026-11-26 (L296 (6)): one commit gate, shared with I1.e.**
    [[task-I1.e-first-checks]] builds the commit-time check runner. If that runner is merged at
    this task's start commit, `scripts/check-types.sh` registers there as a check unit, and
    `CLAUDE.md` gains neither line above. If this task lands first, it is built as written, and
    I1.e registers the gate when its runner lands. The suite test stands either way.
- `pyproject.toml`: `mypy>=2.4,<2.5` joins the `dev` extra; the configuration lives in
  `[tool.mypy]`. The range admits exactly the `major.minor` the baseline records, so a fresh
  `pip install -e '.[dev]'` cannot pull a mypy the gate refuses. The range is raised only in a
  `--rebaseline` commit ([[#r3]]), together with the baseline's recorded version.
  Nothing is added to the runtime dependencies or to the deploy venv.
- Parameters, all with repo defaults: `--src`, `--config`, `--baseline`, `--cache-dir`,
  `--update`, `--rebaseline`. Tests pass a temp `--cache-dir`; the default `.mypy_cache/` is
  already git-ignored.

Exit codes are fixed, and each prints one summary line on stderr:

| exit | meaning |
|---|---|
| 0 | checked; every module at or under its baseline; no strict or new module has an error |
| 1 | type errors: an error in a module with no baseline cell, or a cell above its baseline |
| 2 | the gate could not run (see [[#r1-cannot-run]]) |
| 3 | the baseline is stale: a cell measured below its recorded count; run `--update` and commit |

**Cannot run is never clean.** Exit 2, with the remedy named, when: the dev interpreter is
missing; `import mypy` fails (`pip install -e '.[dev]'`); mypy exits with its own crash or usage
code; mypy prints a configuration diagnostic (any output line that is not an error, a note or
the summary; [[#measured-wildcard]] is one); the number of parsed error lines differs from mypy's
own `Found N errors` figure; mypy checked fewer files than there are `*.py` files under `--src`
(counted with `rglob`, so packages are included); or the installed mypy `major.minor` or duckdb
version differs from the one the baseline records. {#r1-cannot-run}

### R2: strict on the five public surfaces {#r2}

- **Strict set.** At `f3709d2`: `refmatrix.verbs`, `refmatrix.query`, `refmatrix.store`,
  `refmatrix.handoff`, `refmatrix.mcp`. After 29.5: those, plus every module that 29.5 split out
  of any of them (see [[#split]]), plus the one module this task creates,
  `refmatrix.typing_store`. 29.5 turns `Store` into mixin classes in sibling modules
  `refmatrix.store_<concern>`; each one is listed BY NAME, because a `refmatrix.store_*` pattern
  is not valid ([[#measured-wildcard]]). AC-5 proves the list is complete.
- **Each mixin module type-checks on its own.** A mixin method that uses state or a method
  another mixin defines (`self._connect()`, `self._partition_id`) gets that from ONE declared
  host, `StoreHost`, which lives in `refmatrix/typing_store.py` ([[#seams-295]]):
  - `StoreHost` declares the shared state and the signatures of methods called across mixins. It
    has no behaviour.
  - Each mixin module has `if TYPE_CHECKING: from refmatrix.typing_store import StoreHost as
    _Host` / `else: _Host = object`, and its class is `class _Store<Concern>(_Host):`.
  - At run time every mixin's base is `object`: `Store.__mro__` is unchanged, the mixins still
    hold methods only, and no method is defined in two mixins. `StoreHost` is not one of
    `Store`'s bases.
  - For mypy, each mixin's own definition of a method `StoreHost` declares is checked against
    that declaration (an incompatible override is an error), so the declarations cannot drift
    from the code.
  - A cross-mixin call is never typed by `Any`, by a `# type: ignore`, or by an attribute
    declared again in each mixin.
- **Flags**, listed one by one because of [[#measured-strict-key]]: `disallow_untyped_defs`,
  `disallow_incomplete_defs`, `disallow_untyped_calls`, `disallow_untyped_decorators`,
  `disallow_any_generics`, `disallow_subclassing_any`, `warn_return_any`, `no_implicit_reexport`,
  `strict_equality`, `extra_checks`.
- **Global flags** for every module: `python_version = "3.10"` ([[#measured-py310]]),
  `check_untyped_defs`, `warn_unused_ignores`, `warn_redundant_casts`, `warn_unused_configs`,
  `enable_error_code = ["ignore-without-code"]`.
- **Result:** zero errors in every strict module, with no `ignore_errors`, no per-module
  `disable_error_code`, and no new `# type: ignore` in them.
- An error that names an untyped function in a NON-strict module is fixed by annotating that
  function there. That lowers the other module's baseline; it is not a reason to relax a flag.

### R3: everything else on a baseline that only falls {#r3}

- `scripts/type-baseline.json` records the mypy `major.minor`, the duckdb version
  ([[#measured-duckdb]]), the commit it was recorded at, and one cell per (module, error code)
  with its count. Strict modules have no cells.
- **A module with no cell must be clean.** That one rule covers the strict set and every module
  created later: new modules are born clean.
- A cell above its count is exit 1. The message names the cell, both counts, and every mypy line
  in that cell.
- A cell below its count is exit 3. `--update` rewrites the falling cells and removes cells that
  reached zero. `--update` refuses (exit 1, file byte-identical) when any cell rose or a
  cell-less module has an error.
- A module rename moves its cells by hand in the same commit as the rename; `--update` never
  creates a cell.
- `--rebaseline` is the only path that can raise a count, and it exists for one case: a
  version change of mypy or of duckdb's bundled stubs. It records the new versions, never
  creates a cell for a strict module, and lands in a commit of its own whose message names the
  old and new versions.
- The task's summary records the total at the start commit and at the end. The end total is not
  above the start total.

### R4: `run_pql` returns what it computes (bug-235) {#r4}

- `refmatrix.query` defines the result as a tagged union of three small frozen types: a bitmap
  of entity ids, a weighted list of `(entity id, weight)`, and a count. `run_pql` is annotated
  with that union and holds no `cast`.
- `_PQLEvaluator.eval`, `_parse` and `_call` are annotated. The evaluator's internal value type
  also admits the bare names, strings and integers that are arguments; that value type is the
  one [[task-29.3-converge-shapes#b-r4]] defines, since 29.3's query half lands first
  ([[#seam]]).
- A name, string or integer at the TOP level is not a result, and `run_pql` raises
  `ValueError("PQL: …")` naming it. That requirement, its RED test and its mutation belong to
  29.3 slice b ([[task-29.3-converge-shapes#b-r4]], its AC-b11). This task depends on it (the
  union has no variant for a name) and re-asserts it as a characterization test, AC-7.
- Every caller handles all three variants, and mypy proves it: each dispatch ends in an
  exhaustiveness check (an `assert_never`-style helper; `typing.assert_never` needs Python 3.11
  and the package floor is 3.10, so the helper is local, not a new dependency). Callers at
  `f3709d2`: the daemon op `_op_query`, the CLI `query` command (twice: the replica route and the
  direct route), and the `rmx_matrix` verb's `run` action.
- The `rmx_matrix` verb returns a count as `{"shape": "int", "value": n}`. That is the wire shape
  `_op_query` already returns and the CLI already renders. `rmx matrix run` prints the number.
  The registry row's proposed `{"count": n, "shape": "count"}` is not used ([[#k3]]).
- Every other payload stays byte-identical (`weighted`, `ids`, `bitmap` rows and keys).

### R5: one Protocol for the catalog writer {#r5}

- `refmatrix/typing_store.py` (strict, named in the strict set) defines `StoreWriter`, a
  `typing.Protocol` naming every method a command body may call on what `_store(write=True)`
  returns. The module is a leaf: declarations only, no import of a mixin, of `store.py` or of the
  CLI package outside `TYPE_CHECKING`, so the mixin modules, `store.py` and `refmatrix/cli/` can
  all import it without a cycle. Why it has that name is in [[#seams-295]].
- **It works with a mixin-composed `Store`.** Conformance is structural: a member may be defined
  in any mixin and `Store` satisfies the Protocol through inheritance. Nothing in this
  requirement names the module a method lives in. The summary lists each Protocol member with
  the mixin that defines it; that table is this task's input to the later decision the 29.5 ADR
  leaves open (composition instead of mixins).
- **The proxy's public surface IS the Protocol.** `_DaemonWriter` has no public method outside
  it, and the Protocol has no member the proxy lacks.
- **Standing rule: a later write method joins the Protocol in the change that adds it.** This is
  the checkable form of [[constitution#project-1]] (one writer, daemon-routed). Named by the
  reviews as coming: 23.1's `batch_transaction` and writer queue, `add_evidence_if_absent`,
  `add_memory(updated_at=)`, bug-185's bulk methods, 26.5's reroute, the 22.x ops. Those tasks
  add them; this task adds the rule and the test that enforces it (AC-16).
  - Scope of the rule: a write method that a CLI command or a verb can reach through
    `_store(write=True)` or the proxy. For such a method, joining means a Protocol member, a
    proxy method and a daemon op, together.
  - A write method that only the daemon's own op handlers call on the real `Store` never passes
    through the proxy. It does not become a Protocol member (the proxy could not honour it); it
    goes in the summary's member table marked daemon-only, so the next reader can see it was
    placed on purpose. This narrows the reviews' wording ("must include what these specs add")
    to what a Protocol shared with the proxy can mean; each of those tasks says which of the two
    its method is.
- `_store` is annotated `-> StoreWriter` and holds no `cast`. Both of its returns then have to
  type-check, which is mypy's proof that `Store` and `_DaemonWriter` both conform.
- **`_DaemonWriter.__getattr__` is removed.** It is what makes every attribute type-check and what
  hands an unmirrored mutation to a read-only replica.
- Reads that a command body mixes with writes go through ONE explicit member of the Protocol
  that returns a `Store` for reading: the store itself in-process, the lock-free replica under a
  daemon. The "no reader yet: run `rmx replica refresh`" error keeps its wording.
- The 5 parameter-list differences converge on `Store`'s signatures. A parameter the daemon op
  cannot carry is added to the op's payload or left out of the Protocol member; it is never
  accepted and dropped.
- `ingest_path` becomes a Protocol member that `Store` implements by delegating to
  `refmatrix.ingest.ingest_path`; `_ingest` loses its `isinstance` branch and the proxy keeps its
  progress stream inside its own method.
- **Each fall-through use is resolved as one of three**, in a table in the summary (the 35 of
  [[#measured-writer]], plus any mypy finds that the scan could not):
  - READ: goes through the reader member.
  - DAEMON-ABSENT MUTATION (the site runs only when no daemon exists): takes a `Store` from an
    accessor annotated `-> Store` that refuses when a daemon is up or busy, with the same
    classification `verbs.require_daemon` gives. It never receives the proxy.
  - MUTATION REACHABLE WITH A DAEMON UP: a bug row, and either a daemon op with a proxy method
    or a typed refusal. Not fixed silently inside this task's diff.
- No behaviour changes for a command whose daemon state does not change between its gate and its
  call.

### R6: no cast, and no new ignore {#r6}

- After this task there is no `typing.cast` call in `src/refmatrix`. (Amended 2026-11-26: the
  sentence about `Store._connect`'s cast becoming an `isinstance` narrowing is dropped. S1
  `72b07b6d` removed that cast with the SQLite backend.)
- A census test (AST, alias-aware: `from typing import cast`, `import typing`, `cast as c`) fails
  on any `typing.cast` call outside an allowlist of `module:qualname` entries, each with a
  reason. The allowlist is empty when this task lands. A method named `cast` on another object
  (the pyarrow call) is not flagged.
- The count of `# type: ignore` comments in `src/refmatrix` is a field of the baseline file and
  follows the same rule as a cell: it may only fall (5 at `f3709d2`).

### R7: the derive hash ignores comments, docstrings and annotations (`plan-29 D4` = c) {#r7}

Decided by the user (ruling L106, [[plan-review-2026-11-13#lead]]). This requirement lands
BEFORE any annotation this task adds and before any comment 29.3 adds to a derive-hash file
([[#seam]] step 0).

**What is hashed.** For each file `derive_pass_modules` names, the hash is taken over a
normalised form of its parsed source instead of its bytes. The normal form drops:

- comments and formatting (they are not in the syntax tree; positions are left out);
- docstrings (a string statement that opens a module, class or function);
- annotations on parameters and returns;
- annotations on variables: an annotated assignment with a value becomes a plain assignment, and
  one with no value is removed, EXCEPT in the class bodies named below;
- `if TYPE_CHECKING:` blocks, and import statements from `typing` and `typing_extensions` (an
  annotation edit usually adds one of these).

Everything else stays: a changed statement, constant, default value, decorator, name or import
from any other module changes the hash.

**Where an annotation is behaviour, it is kept** (ch-bsd spec review r2 NS2). In the body of a
class that is decorated `@dataclass` (`dataclass`, `dataclasses.dataclass`, with or without
arguments) or that derives from `NamedTuple` or `TypedDict`, every annotated assignment is kept
whole, annotation included: there the annotation IS the field. At `f3709d2` the pass files hold
six such classes (five in `ingest_gmd.py`, one in `session_ingest.py`). So in those bodies:
adding or removing a field changes the hash; turning `x = 5` into `x: int = 5` changes it; a
changed field type changes it too (the safe side). An annotation on a local variable inside a
function stays neutral everywhere.

**A file the normal form cannot be trusted on is refused** (ch-bsd spec review r4 M3; ruling
L111). The normal form assumes annotations and docstrings do nothing at run time, and that it
recognises every class whose annotations are fields. A pass file is REFUSED when it: {#r7-refuse}

- reads annotations at run time: an `__annotations__` attribute, or a call to
  `typing.get_type_hints` or `inspect.get_annotations`;
- reads docstrings or source at run time: a `__doc__` attribute, or a call to `inspect.getdoc`,
  `inspect.getsource` or `inspect.getsourcelines`;
- uses a field-defining class the normal form does not recognise: `dataclass` imported or
  bound under another name, or an attrs-style class (`attr.s`, `attrs.define` and their
  siblings; any import of `attr` or `attrs`).

A refused file is never normalised. Its `normal` digest is taken over its raw bytes, so every
edit to it, a comment included, reads as a change (the behaviour of `f3709d2` for that file),
and the refusal is reported: `derive_status` names each refused file and the trigger, and
`rmx derive status` prints it. Calling `ast.get_docstring` on a tree parsed from another file is
not a trigger; `ingest.py` does that twice, to the files it ingests.

None exists today: `census/census_normaliser_refusals.py` at `f3709d2` finds 0 triggers in the
seven pass files, and 6 field-defining classes, all of a recognised kind (log
`census-normaliser-refusals-f3709d2.log`). The rule is there for the day one appears.

**The stamp value carries two digests and a tag.** {#r7-value}

- `raw`: the digest of the files' bytes, computed exactly as the `p1` scheme computes it today.
  It does not depend on the interpreter.
- `normal`: the digest of the normal form.
- The tag is new (not `p1`) and carries the Python `major.minor` that produced `normal`, because
  a syntax tree's dump is not stable across interpreter versions.
- `raw` is the witness [[#r8]] verifies against: it lets a stamp written under `p1`, or under
  another Python, be proven unchanged without recomputing a normal form that the running
  interpreter cannot reproduce.

**One comparison function, used by both comparison sites** (NS3). At `f3709d2` a stamp is judged
in two places: `derive_status` (the per-pass rows, which already has a tag rule) and
`_memory_compile_status` (the two compile scopes, which compares hashes with no tag rule and
would read every compile scope as behind once the tag changes). Both call one function, and its
rule is: {#r7-compare}

| stored stamp | compared through | verdict |
|---|---|---|
| current tag | `normal` | equal: current. Different: `behind_code` |
| tag `p1`, or this scheme's tag with another Python | `raw` (for `p1`, the stored hash IS the raw digest) | different: `behind_code`, labelled with the stamp's tag. Equal: `code_unknown`, labelled with its tag, until it is rehashed |
| untagged | nothing (it covers another file set) | `code_unknown`, label `legacy-union`, as today |
| no hash at all | nothing | `behind_code`, as today |

- **An older stamp that is provably behind still reads behind** (ch-bsd spec review r3 NS1). A
  `p1` stamp whose stored hash differs from the current files' `raw` is exactly what
  `derive_status` calls `behind_code` today. Reading it as unknown would hide it, and nothing
  would re-derive it.
- An older stamp whose `raw` is equal is not behind, but its `normal` has never been recorded,
  so the next neutral edit would make it unprovable. It reads `code_unknown` until [[#r8]]
  converts it.
- For a compile scope, `behind_code` sets `needs_compile` as today. `code_unknown` does NOT: the
  line must not send a reader to a re-compile (a write that changes subjects) for a stamp nobody
  has judged.

**A file that does not parse is never "unchanged".** Its raw bytes are hashed under a marker that
cannot equal any normal-form digest, so it reads as changed. `derive_code_hash` raises nothing
from a status read.

**Cost of computing it.** Parsing is paid once per process per file state: the existing cache,
keyed on each file's stat, is kept. Measured once on the dev machine at `f3709d2` (parse plus
dump, one run): `store.py` 73 ms, `ingest.py` 29 ms, `ingest_gmd.py` 20 ms, each other file
under 10 ms. The task lists every caller at its start commit (four call sites in the store
module at `f3709d2`) and shows that no hook-run command computes a hash it does not use.

**Standing cost: keeping `raw` fresh** (ch-bsd spec review r2 M9, restated after r3 NS2).
{#r7-cost}

- A stamp's `raw` is what it recorded when it was written or last rehashed. Every neutral edit
  to a pass file (an annotation, a comment, a `# noqa` justification) leaves `normal` equal and
  makes that `raw` stale. Neutral edits are the point of this requirement, so over time that is
  nearly every pass.
- A stale `raw` is harmless while the Python version stays the same: a current-tag stamp is
  judged by `normal`. It matters at the next Python upgrade, when the stamp is judged by `raw`:
  a stale one reads `behind_code` and has to be re-derived.
- So [[#r8]] also REFRESHES `raw` on a current-tag stamp whose `normal` is equal and whose `raw`
  differs, and the deploy checklist runs `rmx derive rehash --apply` after every deploy that
  touches a pass file ([[#files]]).
- **The cost, stated.** One rehash per store after every deploy that touches a pass file, and
  one more after a Python upgrade of the deploy venv. With that kept up, a Python upgrade costs
  no re-derive, provided the upgrade is deployed with no pass-file change in the same deploy. A
  store whose refresh was missed before an upgrade pays a re-derive of the passes that read
  `behind_code`.

**Existing tests that prove a flip with a comment.** At `f3709d2` the helper `_edit` in
`tests/test_derive_pass_identity.py` appends a comment (5 uses), and
`tests/test_plan12_remedy.py` (5 places) and `tests/test_derive_stamp.py` (1) use comment-only
stand-in modules. Under this requirement a comment is no change, so `@ch-test-engineer` re-points
each to a statement edit in the RED commit and lists them; the comment form becomes the "stays
equal" case of AC-20. No assertion in them is weakened.

**Two docstring edits wait for this requirement** (ruling L122; ch-bsd T0 fresh r1 S2). T0.4's
R4.5 found two stale phrases in pass-module docstrings: `session_ingest.py` line 5 ("later
phases") and `vectors.py` line 14 ("for now"). Under the raw-bytes hash an edit to either flips
its pass on every fleet store, so T0.4 allow-lists both lines in `tests/test_deferrals_clean.py`
with this task as owner ([[task-t0-suite-trust-sweep#r4-5-derive-hold]]). Once the hash ignores docstrings the edits
are neutral. This task's release makes both and deletes both entries: [[#ac-29]]. They are
pass-file edits, so they ride deploy B below, never deploy A. {#r7-t0-docstrings}

**S1's held `sqlite_sql` lines wait for this requirement too** (ruling L187, S1 D1 = b; ch-bsd S1
r1 #b-2, 2026-11-19). S1 dropped the SQLite backend but left the derive-pass modules
byte-identical: `pagerank.py`'s one `bulk_write(..., sqlite_sql=...)` call stays (a keyword
argument is CODE, so the edit is real, not neutral, and flips `pagerank` fleet-wide), with five
comment lines in `pagerank.py`, one in `ingest.py` and one in `vectors.py` that name SQLite; and
`backend.bulk_write` keeps its `sqlite_sql` parameter, accepted and unused, for that caller. All
eight are allow-listed in `tests/test_single_backend.py` (`ALLOW`, owner "29.2 R7 deploy B").
Deploy B makes those edits and deletes the parameter and the entries: [[#ac-30]]. {#r7-s1-sqlite}

rel: derives-from -> [[task-s1-drop-sqlite-backend#d1]]

**What the fleet shows, and in what order things are deployed.** {#r7-release}

- After the deploy that carries this requirement, every existing stamp has the tag `p1` and is
  judged by `raw` ([[#r7-compare]]): one whose pass files are unchanged since it was written
  reads `code_unknown` until it is rehashed; one whose files changed reads `behind_code`, as it
  does today.
- [[#r8]] converts the first kind, stamp by stamp. It leaves the second kind and reports each
  as `left`. A pass file edited in the same deploy, even by one comment, would put every stamp
  of that pass in the second kind.
- So R7's release is ONE announced, user-gated window (ruling L107; a derive-hash change is a
  store-changing release, outside the standing go of L106) with these steps in order:
  1. **Deploy A:** this requirement and [[#r8]], and no edit to any file `_DERIVE_PASS_MODULES`
     names. Then the lead runs `rmx derive rehash --apply` on every store and keeps its output.
  2. **Deploy B:** every edit either task makes to a pass file ([[#derive-hash]]), under its
     own go (it is store-changing too).
  3. **Deploy B's closing step** (`plan-29 D27` = a, [[#d27]]). On every store the lead
     re-derives, through the existing `rmx reingest` path, forced:
     - the passes deploy B's real edits touch (`ingest`, `semantic`, `gmd`, `sessions`,
       `pagerank`);
     - AND every pass that store's rehash reported `left` in step 1, taken from the rehash's own
       output (ruling L110). Those were behind before this release began.
     Then `rmx derive rehash --apply` once more, to refresh `raw` after deploy B's neutral edits
     ([[#r7-cost]]).
  4. **The step is checked, not assumed.** For every pass re-derived on every store, the stamp's
     `derived_at` is later than deploy B; `rmx derive status` reads no `behind_code`; and
     `rmx reingest` exited 0. A pass whose stamp time did not move was not derived, whatever the
     command printed.
- **Two fixes this step depends on.** `rmx reingest` must exit non-zero when a step failed
  (bug-096, fixed by [[task-29.3-converge-shapes#c-r6]], in deploy B or earlier), and a forced
  reingest must not skip the GMD pass when a `.tldr` cache answers (bug-241, fixed in 0.83.1).
  The release does not start until both are fixed on the build being deployed.
- **No memory compile runs in this window.** `consolidate.py` is not edited by plan-29
  ([[task-29.3-converge-shapes#c-pass-rows-held]]; ruling L110), so the two compile scopes do
  not change, and no store's subjects are re-clustered or pruned.
- After deploy B a neutral edit shows nothing. A REAL edit to a pass file makes that pass read
  `behind_code` on every store, correctly: the code that derives did change. Step 3 clears it.
- **`behind_code` caused by this release is allowed only inside this announced window** (ruling
  L109, amending L107 item 4): between deploy B and the end of its closing step, never as a
  state the fleet is left in between releases.
- 29.5's release is not part of this: its module-list change alters no stamped pass's hash
  ([[#derive-hash]]).
- No agent rehashes, re-stamps or re-derives a live store. The lead runs every step.

### R8: `rmx derive rehash` (ch-bsd spec review r2 NB2; ruling L108) {#r8}

**Why.** The only path that writes a stamp today is `Store.stamp_derive`, reached through the
daemon op `derive_stamp`. It writes the running version and the current time and appends a
history row for a derive. Used as a "re-stamp", it would erase which version built the store,
record a derive that never ran, and mark every pass fresh whether or not its stamp was behind.
Nothing in this plan re-stamps through `stamp_derive`.

**The capability is a verb first.** `rmx_derive_rehash` in the verbs module; the daemon op
`derive_rehash`; the CLI `rmx derive rehash [-p PARTITION | --all-partitions] [--apply]`; and
the MCP tool the verb-parity test requires. It routes like every write verb: through the daemon
when one answers, refused when it is busy, in-process through the one checked no-daemon writer
only when no daemon exists.

**What it does, for every row of `derive_stamps` in the chosen partitions, the two compile
scopes' rows included:** {#r8-rule}

| the stored stamp | action | counted as |
|---|---|---|
| current tag, `normal` equal, `raw` equal | none | `current` |
| current tag, `normal` equal, `raw` different (a neutral edit since the stamp) | write the current `raw` into the stamp's value | `refreshed` |
| current tag, `normal` different | none: it is behind | `left` |
| tag `p1`, or this scheme's tag with another Python, and the current files' `raw` EQUALS the stored one | write the current-scheme value (tag, `raw`, `normal`) | `rehashed` |
| the same, and `raw` differs | none: the pass's files changed after the stamp, so it is behind | `left` |
| untagged (`legacy-union`), no hash, or a pass name this rmx has no module set for | none | `unknown` |

`rehashed` and `refreshed` are the only writes. Both are proven: the first by `raw`, the second
by `normal`. A stamp under a pass name with no module set is left for a re-derive; 29.5 offers
that, not a rehash, if its R0 finds one.

**A rehash or a refresh changes one thing.** It rewrites the stamp's hash value. `version` and
`derived_at` are not touched. The write and its history row are one transaction per partition, under the
store lock.

**History says "rehash", never "derive".** One `derive_history` row per rehashed or refreshed
stamp, marked `kind: rehash` and carrying the old and the new value.

- The mark is a `kind` field inside the row's existing `counts` JSON. There is no new column: a
  column would be a schema change on every store and one more table-shape for every table-copy
  path to carry ([[#k9]]).
- A rehash row never prunes a derive row and does not count toward the per-pass history cap of
  derive rows (50 at `f3709d2`).
- **Rehash rows have a cap and a pruning rule of their own** (ch-bsd spec review r4 M4; ruling
  L111): at most 20 per partition and pass. Writing the 21st deletes the oldest REHASH row of
  that partition and pass, and only a rehash row. {#r8-history-cap}
  - Why a cap: the checklist runs a rehash after every deploy that touches a pass file, so
    without one the table gains a row per stamp per such deploy for ever.
  - Why 20: a rehash row records only a hash value changing with nothing derived, so an old one
    explains nothing a derive row does not; 20 is enough to follow a stamp's value back through
    any scheme or interpreter change being debugged, and is under half the derive cap.
  - Nothing else is lost: the stamp's `version` and `derived_at`, and every derive row, are
    untouched by the pruning.
- Every reader of the history knows the mark: `rmx derive log` prints the row as a rehash;
  `rmx derive diff`, and anything else that takes "the last derive", skips it.

**Output.** Per partition and in total: `rehashed`, `refreshed`, `left`, `unknown`, `current`,
and for every stamp that is `left` or `unknown`, its pass name and why. The verb's result
carries the same, as data: the `left` list is what deploy B's closing step reads
([[#r7-release]]). The command exits 0 when it ran, whatever the counts; non-zero only when it
could not run or a write failed, and then it says which partition.

**It writes only when told to** (ch-bsd spec review r3 M5). {#r8-apply}

- The CLI and the MCP tool both default to a dry run. Writing needs an explicit apply: `--apply`
  on the command line, `apply: true` in the verb's arguments. There is no `--dry-run` flag; the
  two surfaces stay in parity because the default lives in the verb.
- A dry run does the same work and writes nothing ([[feedback_dry_run_match_real_cost]]): the
  same reads, the same digests, the same counts, with `would_rehash` and `would_refresh` in
  place of `rehashed` and `refreshed`, and its first output line says it wrote nothing and how
  to apply.
- The rule that no agent rehashes a live store is procedural and stays; the default makes a
  stray call harmless.

**Who runs it.** The lead: in R7's announced window, after every deploy that touches a pass
file, and after a Python upgrade ([[#r7-release]], [[#r7-cost]]). It is safe to run twice: a second run finds every rehashed stamp `current`.

## Acceptance criteria {#acceptance}

Each AC is a test that is RED at the task's start commit, unless marked (characterization).

- **AC-1: the gate fails on input that must fail.** A committed fixture tree
  (`tests/fixtures/type_gate/`: a strict module, a loose module, a config, a baseline) and one
  test per row. Each asserts the exact exit code and the named text:

  | case | planted | expect |
  |---|---|---|
  | F1 | the strict module returns an `int` from a function annotated as a bitmap-or-list (the bug-235 shape, no cast) | exit 1; the line names the file and `[return-value]` |
  | F2 | the strict module has one unannotated function | exit 1; `[no-untyped-def]` |
  | F3 | the loose module has 2 errors in a cell recorded as 1 | exit 1; names the cell, `2 > 1` |
  | F4 | a module with no cell has an error | exit 1 |
  | F5 | a cell recorded as 3 measures 2 | exit 3; `--update` writes 2; the next run exits 0 |
  | F6 | `--update` while another cell rose | exit 1; the baseline file is byte-identical |
  | F7 | a clean fixture | exit 0 (the control: the gate can pass) |

- **AC-2: a gate that did not run is not clean.** With a stand-in for mypy passed by parameter:
  it exits 2 with a traceback → gate exit 2; it prints one error line and `Found 0 errors` → 2;
  it reports `checked 0 source files` → 2; the baseline records another `major.minor` → 2, both
  versions named; the baseline records another duckdb version → 2. With the real mypy and a
  config whose strict section has a partial-wildcard pattern → 2, quoting mypy's line (at the
  start commit this shape runs to completion with the module un-strict). Without the stand-in:
  a Python that cannot `import mypy` → 2 with the `pip install -e '.[dev]'` remedy. None of these
  returns 0, 1 or 3.
- **AC-3: the repo's own configuration is strict where it says.** In a temp copy of
  `src/refmatrix`, one unannotated public function is appended to each strict module; the gate,
  run with the repo's `pyproject.toml` and baseline, exits 1 and names `[no-untyped-def]` once
  per strict module. This is the fixture that proves the real config, not the fixture config.
- **AC-4: the repo passes.** `./scripts/check-types.sh` exits 0 on the checkout; the suite test
  asserts exit 0 (never "not 2"; the bug-230 rule), and fails with the gate's own message
  otherwise.
- **AC-5: strict set and baseline agree.** A test enumerates the strict set from the tree
  (`rglob` under `src/refmatrix`: `verbs`, `query`, `handoff`, `mcp`, `store`, every
  `store_<concern>` module, `typing_store`, and any other module 29.5's symbol map adds) and reads the
  `[tool.mypy]` overrides and the baseline: every enumerated module is in the overrides by its
  full name with all ten flags, and none has a baseline cell. Removing one flag from one module
  fails it; so does a new `store_<concern>.py` file that the overrides do not name.
- **AC-6: bug-235.** In a throwaway store: save `Count(Row(mentions, x))` and run it through the
  `rmx_matrix` verb (`action="run"`, `is_pql=True`) and through the MCP tool. Result:
  `{"shape": "int", "value": n}` with the right `n`; no `isError`. At the start commit this is
  `TypeError: 'int' object is not iterable`. `rmx matrix run --pql` prints `n`.
- **AC-7 (characterization): a top-level non-result is still an error.** `run_pql("foo")`
  raises `ValueError` starting `PQL:` and naming `foo`, before and after this task. It is green
  at this task's start commit, because 29.3 slice b made it so and proved it RED there (its
  AC-b11). Only if this task runs before 29.3(b), against the agreed order, is AC-7 a RED test
  (the start commit then returns the string `'foo'`), and 29.3's AC-b11 becomes the
  characterization.
- **AC-8 (characterization): the other shapes did not move.** Golden payloads recorded at the
  start commit for a `Row`, a `TopN` and an `ids_only` run through the daemon op, the verb and
  the CLI are equal after the change.
- **AC-9: the proxy has no fall-through.** `_DaemonWriter` defines neither `__getattr__` nor
  `__getattribute__`; `_store` contains no `cast`; `_store`'s return annotation is the Protocol.
- **AC-10: mypy enforces the Protocol.** In a temp copy of the tree, a command body that calls
  a `Store` method outside the Protocol on `_store()` (for example `rename_partition`) makes the
  gate exit 1 with `[attr-defined]`; removing one Protocol method from `_DaemonWriter` makes it
  exit 1 on `_store`'s return.
- **AC-11: the daemon-absent accessor refuses a live daemon.** In the sandbox, with a test daemon
  up, the accessor of [[#r5]] raises the typed busy / up refusal and opens nothing; with no
  daemon it returns a `Store`. One command per resolved class of [[#r5]]'s table is run both
  ways.
- **AC-12: the cast census.** The scanner finds every spelling in a synthetic module (direct,
  aliased import, `typing.cast`) and ignores a `.cast(` method call; on the tree it finds none.
  Before [[#r4]] to [[#r6]] land it finds 3.
- **AC-13: the ignore count only falls.** A sixth `# type: ignore` in a temp copy makes the gate
  exit 1.
- **AC-14: no regression.** The verify set (this task's tests plus every importer of a changed
  module) is equal by E line before and after each group of edits, and one full suite, at the
  release gate on merged `master`, is equal by E line with the last release's
  ([[feedback_compare_failures_by_error_not_name]]); the generated CLI tree and verb parity are
  unchanged. (Amended 2026-11-26 by L244, Q73 = a, applied by L296 (4). It read "the full suite
  is equal by E line before and after".)
- **AC-15: registry.** bug-235 is `fixed` with the sha, checked reachable from `master`
  ([[feedback_verify_fix_reachable_from_master]]).
- **AC-16: the proxy and the Protocol are the same set.** A test (AST, reading `Store` through
  its base classes as `census/census_writer_surface.py` does) asserts: the public methods of
  `_DaemonWriter` equal the members of `StoreWriter`; every member resolves on `Store` or one of
  its mixins. A public method added to the proxy alone fails it, which is how a later write
  method is made to join the Protocol.
- **AC-18:** see [[#derive-digest]].
- **AC-20: neutral edits leave the hash equal; real edits change it.** On real COPIES of the
  derive files (the existing `_DERIVE_SRC_DIR` fixture; no monkeypatched hash), per pass. "Hash"
  here is the `normal` digest; the `raw` digest differs on every row.

  | edit to a copy | `normal` |
  |---|---|
  | a comment added; a `# noqa: BLE001 — reason` added to an `except` line | equal |
  | a docstring changed | equal |
  | a parameter and a return annotation added | equal |
  | a local variable inside a function annotated | equal |
  | a module-level `x = 5` annotated, outside any class | equal |
  | in a plain class (no `@dataclass`, no such base), `x = 5` turned into `x: int = 5` | equal |
  | `from typing import Any` added; an `if TYPE_CHECKING:` import added | equal |
  | the file reformatted (blank lines, line breaks) | equal |
  | a statement added; a constant changed; a default value changed | different |
  | `except Exception:` narrowed to `except KeyError:` | different |
  | an import from a non-typing module added | different |
  | a field added to a `@dataclass` (for example `imports: list[str]` on `GmdDoc`) | different |
  | a field removed from a `@dataclass`; a field's type changed | different |
  | in a `@dataclass`, a class-level `x = 5` turned into `x: int = 5` | different |
  | a field added to a `NamedTuple` class and to a `TypedDict` class | different |
  | **a refused file** ([[#r7-refuse]]): a copy given one trigger (in turn: `x.__annotations__`; `typing.get_type_hints(f)`; `f.__doc__`; `inspect.getsource(f)`; `from dataclasses import dataclass as dc`; `import attrs`), then a comment added | different, and `derive_status` names the file and the trigger |
  | a copy that calls `ast.get_docstring` on a parsed tree, then a comment added | equal (not a trigger) |

  RED at the start commit for every "equal" row (the raw-bytes hash differs).
- **AC-21: an older stamp is judged by `raw`, at BOTH comparison sites** ([[#r7-compare]]).
  Through `derive_status`, with real copies of the pass files:

  | stored stamp | files since the stamp | verdict |
  |---|---|---|
  | `p1:` hash | unchanged | `code_unknown`, label `p1`; `behind_code` false |
  | `p1:` hash | one comment added | `behind_code`, label `p1` |
  | `p1:` hash | one real edit | `behind_code`, label `p1` |
  | this scheme, another Python | unchanged | `code_unknown`, labelled with that tag |
  | this scheme, another Python | one comment added | `behind_code`, labelled with that tag |
  | current tag | one comment added | current |
  | current tag | one real edit | `behind_code` |
  | untagged | any | `code_unknown`, label `legacy-union` |
  | no hash | any | `behind_code` |

  RED at the start commit for the labels and for every row a tag change would otherwise turn
  into `legacy-union`.
  - **The compile scopes:** with a `p1:` stamp on `memory-compile` and on
    `memory-compile:pattern` and `consolidate.py` unchanged, `_memory_compile_status` reports
    each scope `code_unknown`, `behind_code` false and `needs_compile` false, and the top-level
    memory fields agree; with `consolidate.py` changed, each reads `behind_code` and
    `needs_compile` true, as today. RED at the start commit once the tag changes (the unchanged
    case reads behind and `needs_compile` true).
  - **One function:** both sites call the same comparison function (AST: the two methods each
    contain a call to it and no hash comparison of their own).
- **AC-22: an unparsable file reads as changed and raises nothing.** A copy with a syntax error
  gives a hash different from the file's last good hash and from the empty hash;
  `derive_status` returns.
- **AC-23: parsed once.** With a counter on the parse step, two `derive_status` calls in one
  process parse each file once; touching a file's content makes it parse again.
- **AC-24: a rehash converts only what it can prove** ([[#r8-rule]]). On a throwaway store whose
  stamps carry `p1` values (computed by the old function, kept in the test for this purpose),
  and copies of the pass files. Every row is run with `--apply`:

  | set-up | after `derive rehash --apply` |
  |---|---|
  | files byte-identical to the stamped ones | every stamp `rehashed`; `derive_status` reads current; `version` and `derived_at` of every stamp equal their values before |
  | one pass file given a comment after the `p1` stamp | that pass's stamps `left`, value untouched, and they read `behind_code`; the other passes `rehashed` |
  | one pass file given a real edit after the `p1` stamp | the same: `left`, untouched, `behind_code` |
  | a stamp with no hash; an untagged stamp | `unknown`, untouched |
  | a stamp under the current scheme with another Python version, files identical | `rehashed` (verified by `raw`) |
  | the two compile-scope stamps, `consolidate.py` identical | both `rehashed`; `_memory_compile_status` reads current |
  | a second run | everything `current`; no row written |
  | **the refresh, end to end:** a current-tag stamp; then a comment is added to its pass file | status still reads current (`normal` equal). Rehash: the stamp is `refreshed`, its `raw` now equals the current files', `version` and `derived_at` unchanged, one history row of `kind` rehash. Then the stamp's tag is rewritten to another Python version (the upgrade, simulated): status reads `code_unknown`, and a rehash counts it `rehashed` |
  | the same without the refresh: comment added, tag rewritten to another Python, no rehash in between | status reads `behind_code`; a rehash counts it `left` (this is the cost [[#r7-cost]] states) |

  The `left` list in the verb's result names exactly the passes of the `left` rows.
- **AC-25: history says rehash.** After AC-24's first row there is one history row per rehashed
  stamp, each with `kind` rehash and the old and new values; a refreshed stamp gets the same
  kind of row; the count of derive rows per pass is what it was; with the history at its cap, a
  rehash prunes no derive row; `rmx derive log` labels the rows; `rmx derive diff` compares the
  same two derive rows as before the rehash.
  - **The rehash cap** ([[#r8-history-cap]]): after 25 refreshes of one stamp there are exactly
    20 rehash rows for that partition and pass, they are the 20 newest, the derive rows of that
    pass are the same rows as before, and another pass's rehash rows are untouched.
- **AC-26: the default writes nothing and counts the same.** With no `--apply`, the store's stamp
  and history tables are equal row for row before and after, the counts equal the applied run's
  (as `would_rehash`, `would_refresh`), and the first output line says nothing was written.
- **AC-27: verb, CLI, MCP, daemon; dry by default on both surfaces** ([[#r8-apply]]). The
  verb-parity test is green with the new verb. `rmx derive rehash` with no flag writes nothing;
  with `--apply` it writes. The MCP tool called with no `apply` argument writes nothing; with
  `apply: true` it writes. The CLI has no `--dry-run` option. The CLI prints the per-partition
  counts and the reason for every `left` and `unknown`; under a test daemon the op runs through
  the daemon; with a daemon that holds its lock an applied run is refused as busy and writes
  nothing; `--all-partitions` covers a memory and a sessions partition.
- **AC-28: nothing re-stamps through `stamp_derive`.** The set of functions that call
  `stamp_derive` is the set recorded at the start commit (the derive passes and the
  `derive_stamp` op); the rehash path is not in it and writes neither `version` nor
  `derived_at` (AST on its write statement, and AC-24's column check).
- **AC-29: T0.4's two held docstrings are fixed, and their allow-list entries are gone**
  ([[#r7-t0-docstrings]]; ruling L122). After this task's deploy-B commit:
  - `src/refmatrix/session_ingest.py`'s module docstring no longer holds `later phases`, and
    `src/refmatrix/vectors.py`'s no longer holds `for now`; each says what is true today, or
    names the task that owns what is left;
  - `tests/test_deferrals_clean.py`'s allow-list holds no entry for a file that
    `_DERIVE_PASS_MODULES` names, and a test asserts that. It is RED at this task's start
    commit, where the two entries exist, and it stays as a guard afterwards: with docstrings
    out of the hash, a pass module has no reason to be excused;
  - the deferral guard passes over `src/` with those entries gone;
  - both edits are docstring-only, so by AC-20 the `normal` digest of `sessions` and of
    `embed` does not move. The test puts the old line back into a copy of each file (AC-20's
    fixture) and asserts that the copy's `normal` digest equals the checked-in file's.

  The edits and the deletions are ONE commit. T0.4 made each entry self-expiring: the guard
  fails if an entry's line no longer holds its phrase, so the edit cannot land without the
  deletion. Mutations: restore one entry (the pass-module test goes red); put `for now` back
  into `vectors.py`'s docstring with the entry gone (the deferral guard goes red). {#ac-29}
- **AC-30: S1's held SQLite lines are gone** ([[#r7-s1-sqlite]]; ruling L187). After this task's
  deploy-B commit: `pagerank.py`'s `bulk_write` call passes no `sqlite_sql=`;
  `backend.bulk_write` has no `sqlite_sql` parameter (a call that passes it is a `TypeError`);
  the seven SQLite comment lines in `pagerank.py`, `ingest.py` and `vectors.py` say what is true
  of the one DuckDB backend; and `tests/test_single_backend.py`'s `ALLOW` holds no entry whose
  owner is "29.2 R7 deploy B". The S1 census guard (AC-3 there) then passes with no pass-module
  entry at all. The `pagerank.py` call edit is real, so `pagerank` is among deploy B's
  re-derived passes ([[#r7-release]] step 3, already listed). Mutations: restore the keyword on
  the call (the `TypeError` test goes red); restore one entry (the census's stale-entry check
  goes red). {#ac-30}
- **AC-17: no mixin hides its host.** No strict module contains a `self` parameter annotated
  `Any`, and the count of `# type: ignore` in the store module family is 0. `Store.__mro__`
  (class names, in order) equals the list recorded at the start commit, and
  `refmatrix.typing_store` is not imported at run time by any mixin module (checked in a child
  process: importing `refmatrix.store` with the `StoreHost` import made to raise still works). The gate's zero
  errors in every `store_<concern>` module is then a real check of cross-mixin calls. One planted
  call from a mixin to a method no host declares makes the gate exit 1 with `[attr-defined]`.

## Test strategy {#test-strategy}

RED first, by `@ch-test-engineer`, recorded to `workflow/review-output/`; GREEN by
`@ch-implementer`, who writes no tests ([[tdd-governance#pipeline]]).

- **R7 and R8 go first**, as their own RED → GREEN, before any annotation edit. Its
  tests use real copies of the derive files, as the existing derive tests do. (Amended
  2026-11-26 by L244, Q72 = b, applied by L296 (4). It read "as their own RED → GREEN → ch-bsd
  round". The task gets one ch-bsd pass over its whole range ([[orchestration#task]]), so R7's
  derive-hash change is reviewed with the annotation edits, not ahead of them.)
- **Order of RED.** AC-1, AC-2 and AC-12 are RED because the script and the scanner do not exist;
  record the collection or import error as the red run. AC-6 is RED on behaviour. AC-7 is characterization. AC-9
  and AC-10 are RED on structure. AC-8 is characterization: its goldens are recorded first.
- **mypy inside the suite.** Each gate test passes a temp `--cache-dir`; tests that check the
  whole tree share one session-scoped cache so the second run is incremental. The gate is a
  child process of a sandboxed test: the RED run must show the child was not killed (the sandbox
  exits 86), and every test asserts the exact exit code.
- **No mocks of the unit under test.** The stand-in for mypy in AC-2 replaces an external tool
  and is recorded in `workflow/test_mock_registry.md`. The fixture tree in AC-1 runs the real
  mypy.
- **Mutations that must turn a named test RED** (planted on a commit that holds the fix; each
  must FAIL, not hang; `__pycache__` cleared after the batch):

  | mutation | must fail |
  |---|---|
  | the gate treats a missing cell as "no limit" | AC-1 F4, AC-3 |
  | the gate compares only the total error count | AC-1 F3 (one cell up, one down) |
  | exit 3 folded into exit 0 | AC-1 F5 |
  | `--update` writes rises too | AC-1 F6 |
  | the gate returns 0 when mypy's exit code is 2 | AC-2 |
  | the parsed-count check removed | AC-2 |
  | one strict flag dropped from one module in `pyproject.toml` | AC-5, AC-3 |
  | `run_pql` wraps a count as a one-element list | AC-6 |
  | the verb's count branch removed | AC-6 |
  | `__getattr__` restored on the proxy | AC-9 |
  | `_store` returns the proxy through a `cast` again | AC-9, AC-12 |
  | the accessor of [[#r5]] skips the daemon classification | AC-11 |
  | a config diagnostic line is ignored by the gate | AC-2 |
  | one `store_<concern>` module dropped from the overrides | AC-5 |
  | a public method added to `_DaemonWriter` only | AC-16 |
  | a mixin's `self` annotated `Any` | AC-17 |
  | a mixin given `StoreHost` as a run-time base | AC-17 (the MRO list) |
  | the `dev` pin widened to `>=2.4` | AC-19 |
  | `ingest.py` drops one linkage it derives | AC-18, graph leg |
  | `embedder.py` truncates the text it embeds | AC-18, vectors leg |
  | `pagerank.py`'s damping constant changed | AC-18, prior leg |
  | `consolidate.py` labels a subject differently | AC-18, compile leg |
  | the digest test skips a leg whose pass has no stamp | AC-18 ("every pass ran") |
  | `derive_code_hash` hashes the raw text again | AC-20 (every "equal" row) |
  | the normal form drops default values too | AC-20 ("a default value changed") |
  | the dataclass / `NamedTuple` / `TypedDict` exception dropped | AC-20 (the four class rows that must differ) |
  | the exception applied to every class body | AC-20 (the plain-class row) |
  | a refused file normalised anyway | AC-20 (the refused-file row, each trigger) |
  | a refusal not reported | AC-20 (the refused-file row: the file is not named) |
  | the scheme tag left at `p1` | AC-21 |
  | a non-current tag compared as if current | AC-21 (reads behind) |
  | `_memory_compile_status` keeps its own comparison | AC-21 (compile scopes; "one function") |
  | `code_unknown` sets `needs_compile` | AC-21 (compile scopes) |
  | an unparsable file hashed as empty | AC-22 |
  | the cache keyed on nothing | AC-23 |
  | the rehash writes on a mismatch | AC-24 (the comment row and the real-edit row) |
  | the rehash overwrites `version` | AC-24 (first row) |
  | the rehash overwrites `derived_at` | AC-24 (first row) |
  | the rehash skips the compile scopes | AC-24 (compile row) |
  | the rehash converts a stamp with no hash | AC-24 (`unknown` row) |
  | the history row written without the rehash mark | AC-25 |
  | a rehash row counted toward the cap | AC-25 (prunes a derive row) |
  | rehash rows never pruned | AC-25 (the cap: 25 rows remain) |
  | the rehash cap prunes the oldest row of ANY kind | AC-25 (a derive row disappears) |
  | `derive diff` takes a rehash row as the last derive | AC-25 |
  | the default run writes | AC-26, AC-27 |
  | the MCP tool defaults to apply while the CLI defaults to dry | AC-27 |
  | an older stamp with `raw` different read as `code_unknown` | AC-21 (the comment and real-edit rows), AC-24 |
  | an older stamp with `raw` equal read as current without a rehash | AC-21 (the unchanged rows) |
  | the rehash skips the refresh of a current-tag stamp | AC-24 (the refresh row: the simulated upgrade is then `left`) |
  | the refresh rewrites `normal` from the files when `normal` differs | AC-24 (a behind stamp would be converted; the real-edit current-tag case in AC-21 reads current after a rehash) |
  | the `left` list omitted from the verb's result | AC-24 |
  | the rehash implemented by calling `stamp_derive` | AC-28, AC-24 |

- **The helper's own promises are mutated before the sites**
  ([[bsd-impression-anchors#imp-convergence-tests-sites-not-helper]]): the gate's exit-code table and
  the baseline rules first, the call sites second.

## Files {#files}

Names after the 29.5 split are resolved by symbol ([[#split]]).

| file | change |
|---|---|
| `scripts/check-types.sh`, `scripts/check_types.py` | create: the gate |
| `scripts/type-baseline.json` | create: the recorded cells, mypy version, ignore count |
| `pyproject.toml` | `mypy>=2.4,<2.5` in `dev`; `[tool.mypy]` and the strict overrides |
| `CLAUDE.md` | `#development-commands` and `#before-commit`; not edited if I1.e's runner is merged at the start ([[#r1]]; L296 (6)) |
| the modules that hold the symbols of `verbs`, `query`, `store`, `handoff`, `mcp` | annotations to zero errors |
| the module that holds `QueryEngine` and `_PQLEvaluator` | the result union; typed evaluator |
| the modules that hold `_op_query`, the CLI `query` and `matrix run` commands, the `rmx_matrix` verb | exhaustive dispatch; the count payload |
| `store.py` and the `store_<concern>` mixin modules | the `TYPE_CHECKING` host base on each mixin; `ingest_path` (the `isinstance` narrowing is dropped: the cast went with S1, amended 2026-11-26) |
| `src/refmatrix/typing_store.py` | create: `StoreWriter`, `StoreHost`; declarations only |
| the CLI module that holds `_DaemonWriter`, `_store`, `_store_rw`, `_ingest` (expected: `refmatrix/cli/__init__.py`) | Protocol return; no `__getattr__`; the daemon-absent accessor |
| the `cli/<group>_cmds.py` modules of the 35 fall-through sites | reader member or the accessor |
| the module that holds `derive_code_hash`, `_DERIVE_HASH_SCHEME`, `derive_status` and `_memory_compile_status` (the store derive mixin after 29.5) | R7: the normal form, the two-digest value, the new tag, the one comparison function |
| `tests/test_derive_hash_normalised.py`; `tests/test_derive_pass_identity.py`, `tests/test_plan12_remedy.py`, `tests/test_derive_stamp.py` | create: AC-20 to AC-23; the three existing files get their comment-only edits re-pointed (test engineer) |
| the verbs module, the daemon op registry, the CLI `derive` group, the store derive module (`derive_history` and its readers) | R8: `rmx_derive_rehash`, `derive_rehash`, `rmx derive rehash`; the rehash mark and the readers that skip it |
| `tests/test_derive_rehash.py` | create: AC-24 to AC-28 |
| `src/refmatrix/session_ingest.py`, `src/refmatrix/vectors.py` (module docstrings only), `tests/test_deferrals_clean.py` | AC-29, in deploy B: the two docstring edits T0.4 held, the two allow-list entries deleted, the no-pass-module-entry test |
| `src/refmatrix/pagerank.py` (one call + five comment lines), `src/refmatrix/ingest.py` and `src/refmatrix/vectors.py` (one comment line each), `src/refmatrix/backend.py` (`bulk_write`'s `sqlite_sql` parameter), `tests/test_single_backend.py` (`ALLOW`) | AC-30, in deploy B: S1's held SQLite lines (L187) |
| `.claude/PROJECT_PROFILE.md` (`#commands`, the Deploy line), `docs/SYSTEM.md` (the derive section), the generated CLI tree | the deploy checklist: R7's window as [[#r7-release]] lists it (deploy A; `rmx derive rehash --apply` with its output kept; deploy B; the forced re-derive of the affected passes and of every `left` pass, with the exact command per pass; no memory compile; the stamp-time check; bug-096 and bug-241 fixed first). Standing lines: `rmx derive rehash --apply` after EVERY deploy that touches a pass file and after a Python upgrade (which ships with no pass-file change); a later release that makes a real edit to a pass file closes with the same re-derive |
| `tests/test_type_gate.py`, `tests/fixtures/type_gate/` | create: AC-1 to AC-5, AC-13 |
| `tests/test_pql_count_result.py` | create: AC-6 to AC-8. Amended 2026-11-26: it was `tests/test_bug235_pql_count.py`, a name `tests/test_suite_discipline.py` (`12b534c4`) now fails. If 29.3's `tests/test_pql_argument_kinds.py` holds `run_pql`'s result tests by then, the cases extend it (`CLAUDE.md#test-discipline` rule 1) |
| `tests/test_store_writer_protocol.py` | create: AC-9 to AC-12, AC-16, AC-17 |
| `tests/test_derive_digest_unchanged.py`, `scripts/derive-digest.py`, `tests/fixtures/derive_digest/` | created by 29.5 at its R0 (L107), to the requirements of [[#derive-digest]]; the golden is re-recorded by 29.3 slice K; this task only runs AC-18 against it |
| `workflow/bug_registry.md`, `workflow/test_mock_registry.md` | bug-235; the mypy stand-in |
| `workflow/implementation_summaries/task-29.2-mypy-gate.md` | the summary, with the before / after tables |

## Key decisions {#decisions}

None of these needs the user; each records the choice and why. The one that did, `plan-29 D4`,
is decided ([[#d4]]). A reviewer who disagrees with one below raises it as a new
`plan-29 D<n>` (D7 to D26 are taken by the 29.1 / 29.4 / 29.5 / 29.6 specs; D5 and D6 are free; D27 is this
spec's). The lead registers D4, D27 and D7 to D26 in [[plan-29-code-quality#decisions]] at merge (L105,
M11).

1. **Strict is per module, whole module**. The plan says "strict on the public API"; the
   user's D1 says "per-module strictness" ([[plan-29-code-quality#decisions]]). mypy cannot make
   only public functions strict, and a private helper returning `Any` defeats the public
   signature above it. Cost measured: 527 errors, 298 of them one mechanical kind. {#k1}
2. **A separate script, not a step of `lint-gmd.sh`**. Two scopes (docs, source), two
   failure modes, and one gate hiding another's crash is bug-230. {#k2}
3. **The count payload is `{"shape": "int", "value": n}`**. The daemon op returns it today
   and the CLI reads it; a second spelling for the verb would be the same value with two wire
   shapes. {#k3}
4. **Cells are (module, code) counts, and a stale cell fails (exit 3)**. A total lets a new
   error hide behind a fixed one; a line-keyed baseline rots on every edit; a stale cell that
   passes leaves slack for a regression. {#k4}
5. **The target is Python 3.10**, the declared floor: same 203 errors today, and it flags
   syntax or stdlib use the floor does not have. {#k5}
6. **mypy is pinned to one `major.minor` (`>=2.4,<2.5`), and the gate refuses any other**. A
   new mypy can change the counts with no code change; that must arrive as its own commit (the
   pin, the baseline and its recorded version move together), not as a red gate in someone
   else's. The pin and the gate's rule now say the same thing (AC-19). {#k6}
7. **The four result dispatches are not merged into one payload function**. Their
   payloads differ by design (the verb's weighted rows carry no `kind` / `path`); merging them
   changes wire shapes. The exhaustiveness check is the guard instead. {#k7}
8. **The derive hash's tag carries the Python version, and an older tag reads unknown**. A
   syntax-tree dump can change with the interpreter; without the version in the tag a Python
   upgrade would mark the whole fleet `behind_code`, the false positive the user's decision
   removes. Reading a non-current tag as unknown is the rule the comparison already applies to
   untagged stamps. {#k8}
9. **A rehash is marked inside the history row's `counts` JSON, not in a new column**. A column
   changes the schema of every store and has to be carried by every table-copy path (the class
   of bug-124). The history table's readers are few and all in this task's reach. {#k9}
10. **The stamp keeps a raw-bytes digest beside the normal-form one**. The rehash needs a hash
    it can recompute to prove a stamp's files are unchanged. For a `p1` stamp that is the `p1`
    hash itself. For a stamp from another Python it cannot be the normal form, which the running
    interpreter cannot reproduce; the raw digest can always be recomputed. Without it, "an
    interpreter upgrade is a rehash, not a re-derive" (L108, M9) would not be true. {#k10}
11. **R7's release is two deploys** ([[#r7-release]]). The rehash ruled in L108 proves a stamp
    against the current files, so the files must not change in the deploy it runs after. {#k11}

## How this adapts to the 29.5 split {#split}

- Every site in this spec is a symbol name. File names and counts are those of `f3709d2` and are
  for tracing only. The census scripts walk `src/refmatrix` with `rglob`, find `_DaemonWriter`,
  `Store` and the cast sites by name in whichever module holds them, and read `Store`'s methods
  through its base classes (checked on a synthetic mixin tree).
- **The layout 29.5 produces** (from its author, 2026-11-14, and
  [[plan-review-fable-2026-11-14-queue#b1]]):
  - `refmatrix/cli/` is a package. Shared helpers stay in `cli/__init__.py` (`_store`,
    `_store_rw`, `_DaemonWriter` and `_ingest` are shared helpers today, so that is where this
    spec expects them); commands move to `cli/<group>_cmds.py`.
  - `store.py` stays and `Store` keeps its name and import path. Its methods move into mixin
    classes in `store_<concern>.py` modules that `Store` inherits (ten of them in 29.5's spec at
    `dba9afd`, cut by method; the names come from the symbol map). This is a file-size split, not
    a decomposition; an ADR written at 29.5's crucible records that.
- **First step of the task:** re-run `census/*.py` and the mypy runs at the start commit, and
  write the new tables into the summary. A count that changed for a reason other than moved code
  is a finding, reported before any edit. A mixin split can itself add errors (a mixin calling a
  method its class does not define); those are counted then, and fixed by [[#r2]]'s declared host.
- **The strict set after the split** is [[#r2]]'s: the five names, every `store_<concern>`
  module, and any module 29.5's symbol map shows now holds a symbol that lived in `verbs.py`,
  `query.py`, `store.py`, `handoff.py` or `mcp.py` at `f3709d2`.
- The CLI package is NOT strict; its modules get baseline cells. The 549 errors `cli.py` shows
  under `--strict` are not this task's work.

### What this task needs from 29.5 {#needs-295}

Confirmed by 29.5's spec (branch `spec-plan29a` at `dba9afd`; cited as code spans for the reason
in [[#fold-cites]]):

- [[task-29.5-split-giant-modules#ac-11]]: the summary carries `symbol → old module → new module`
  for every moved top-level class and function and every moved `Store` method; the same rows are
  in `docs/architecture/module-split-map.md` and `tools/split_maps/symbol_map.json`; and
  `refmatrix.store.Store`, `refmatrix.query.QueryEngine` and `refmatrix.cli:cli_entry` stay
  importable under those names, held by a test. That AC names this section.
- This task reads the strict set and the Protocol's member-by-mixin table from
  `tools/split_maps/symbol_map.json`. Module names are taken from that file at build time, never
  from this spec: 29.5's own R0 re-cuts the map.
- `_sync_memory_dir`, `_subject_link` and `_subject_upsert` STAY in `cli/__init__.py` (ruling
  L105 on ch-bsd B1; an earlier draft of 29.5 moved them). Two of the fall-through sites of
  [[#measured-writer]] are in those functions; they are handled where they are.

### Three seams with 29.5 and 29.3, each stated once {#seams-295}

These answer ch-bsd spec review r1 M6. 29.5's author confirmed each against 29.5's spec on
branch `spec-plan29a` at `321954b` (2026-11-14); the confirming anchor is given as "29.5 side".

1. **The leaf module is `src/refmatrix/typing_store.py`.** It holds `StoreWriter` and
   `StoreHost`.
   - It is NOT named `store_*.py`, on purpose. 29.5's AC-5 puts every `store_*.py` into
     `_DERIVE_CODE_MODULES`; a declarations-only file there would flip the union hash for
     nothing. 29.5's mixin census and its "store family" rule key on the same pattern.
   - Because its name is outside that pattern, this task's strict enumeration names it
     explicitly (AC-5), and a test asserts it is in neither derive table.
   - 29.5 side ([[task-29.5-split-giant-modules#r5]] item 1, `#ac-5`): its AC-5 is keyed on
     "defines a `Store` mixin", not on the file name, so this module is not put in
     `_DERIVE_CODE_MODULES`; it is not in 29.5's store family (`store`, `store_*`). 29.5's AC-5
     tests the file lists, not the hash function, so it holds before and after [[#r7]].
2. **The host is a `TYPE_CHECKING`-only base class** ([[#r2]]). Run-time bases, the MRO and
   "methods only, no method in two mixins" are as 29.5 leaves them; AC-17 holds the MRO.
   - 29.5 side (the same item): its mixin census takes the mixin set from `Store`'s bases at run
     time and accepts a mixin whose only base is the `TYPE_CHECKING` alias (`object` at run
     time). A real common base class would change the MRO 29.5 fixes, which is why the host is
     not one. This task adds the base line to the mixin modules; 29.5 does not.
3. **Which source-walking censuses 29.3 moves** is stated in
   [[task-29.3-converge-shapes#k-r7]], from 29.5's own table
   ([[task-29.5-split-giant-modules#censuses]]): the three tests that walk `src/refmatrix` with
   `ast`. This task adds no census walk of its own outside the kit: AC-5,
   AC-12 and AC-16 are written as kit families if the kit exists when they are written
   ([[#seam]] says it does), and are moved onto it by 29.3's slice K otherwise.
4. **The derive digest** ([[#derive-digest]]; ruling L107). 29.5 builds
   `scripts/derive-digest.py`, both corpora and the test in its phase 0, from that section, and
   its test engineer commits the golden on the `pre-split-29.5` tree before any move
   ([[task-29.5-split-giant-modules#r5-digest]], `#ac-16`); its gate G11 checks the four legs after
   every store-move commit (evidence that the moves left derived state alone; no re-stamp
   depends on it after ruling L108). 29.3 slice K re-records it on the post-29.5 tree. So
   [[#derive-digest]] is the specification 29.5 builds from: what the tool must do is all in that
   section.
5. **The three handoff helpers and `telemetry`'s read of `cli.main`** are 29.5's two declared
   layering exceptions (L105, B1). Their owner is [[task-29.3-converge-shapes#slice-h]] (ruling
   L107), which starts after this task's [[#r5]] because it needs the daemon-absent accessor
   and the writer Protocol.

## The seam with 29.3 {#seam}

Both tasks edit the query module and `handoff`. They are not parallel there
([[plan-review-fable-2026-11-14-queue#p29-4]]). Order for the shared symbols:

| step | task | what | why in this place |
|---|---|---|---|
| 0 | 29.3 (K), then 29.2 [[#r7]] and [[#r8]] | the census kit and the derive digest golden; then the normalised derive hash and the rehash, deployed and run on the fleet (deploy A) | the golden precedes every `src/` edit; the hash change and the rehash precede every edit to a pass file ([[#r7-release]]) |
| 1 | 29.3 (a) | `run_git` adopted in `handoff`, `sync`, `store`, `upgrade`, the CLI | removes git wrappers before they would be annotated |
| 2 | 29.3 (b) | term resolution, PQL argument kinds, the evaluator's value type | the query half first: its behaviour changes are settled before the module is frozen under strict flags |
| 3 | 29.2 [[#r4]] | the `run_pql` result union, on the value type step 2 defined | closes bug-235 on the final evaluator |
| 4 | 29.2 [[#r2]] | the strict pass over the five surfaces and the mixin modules | annotates the final shape of the query module and `handoff` |
| 5 | 29.3 (c) | the broad-except triage inside the strict modules | last, so it does not collide with step 4 |

Rules for both tasks:

- A module 29.3 creates (`gitrun`, `deadline`) has no baseline cell. The gate has not landed
  when 29.3 creates them, so 29.3 proves `mypy --strict` clean on each by a direct run.
- Once the gate has landed, every 29.3 commit passes it; a fall in a cell is committed with
  `--update`.
- 29.3's other slices (d to h) touch no strict module's public surface and may land on either
  side of step 4.
- If the steps cannot be kept in this order, the later task rebases; neither task relaxes a
  requirement to avoid a conflict.

## Edits that change the derive hash {#derive-hash}

`store.derive_code_hash` hashes the CONTENT of the files its two tables name. The list is read
from the tables, not from prose: `census/census_derive_modules.py`, log
`census-derive-modules-f3709d2.log`. At `f3709d2`:

| file | passes whose hash it feeds | in the union | silent handlers 29.3(c) edits |
|---|---|---|---|
| `ingest.py` | `ingest`, `semantic` | yes | 8 |
| `ingest_gmd.py` | `gmd`, `sessions` | yes | 5 |
| `session_ingest.py` | `sessions` | no | 0 |
| `embedder.py` | `embed` | no | 0 |
| `vectors.py` | `embed` | no | 0 |
| `pagerank.py` | `pagerank` | no | 12 |
| `consolidate.py` | the memory compile, both scopes | no | 1 (held: plan-29 does not edit this file) |
| `store.py` | none | yes | 25 |

**Which hash a stamp is compared with.** Every stamp the code writes carries a pass name that
is a key of `_DERIVE_PASS_MODULES`, and each comparison uses that pass's own file set. The
no-argument union (`_DERIVE_CODE_MODULES`) is compared with no stamp: it is only copied into an
output field. So:

- an edit to `store.py`, or to any module 29.5 splits out of it, changes no stamped pass's hash
  (the suite pins this:
  `tests/test_derive_pass_identity.py::test_editing_store_py_does_not_make_any_pass_stale`);
- 29.5's change to the union's file list changes no stamped pass's hash either. An earlier
  round of this spec said it would show in `derive status`; that was wrong (ch-bsd spec review
  r2, its correction to r1 S2; ruling L108). 29.5 needs a re-stamp only if its R0 finds a stamp
  under a pass name that has no entry in the pass table, and that is 29.5's to count;
- the seven files of the table that feed a pass are the ones that matter. Under the raw-bytes
  hash of `f3709d2`, a comment or an annotation in one of them marks every fleet store
  `behind_code` for its passes. [[#r7]] removes that for comments, docstrings and annotations.

Rules for this task:

- **The list is re-read at the start commit** with the script above, and the summary carries the
  table: file, passes, and every edit this task and 29.3 made to it, each marked NEUTRAL (the
  `normal` digest is unchanged) or REAL (it is not).
- **No edit of any kind to a pass file ships before [[#r7]] and [[#r8]] are deployed and the
  fleet is rehashed** ([[#r7-release]], deploy A). Before that, even a comment makes the pass's
  stamps unprovable.
- **Neutral edits** are this task's annotations and 29.3(c)'s `justified` comments. They ship in
  deploy B and show nothing; AC-20 is what makes that true. They do make each stamp's `raw`
  stale, which the rehash after deploy B refreshes ([[#r7-cost]]).
- **Real edits to a pass file** ship in deploy B too (ruling L107: with R7's release, never in
  an ordinary later one). They are:
  - every handler slice c surfaces or narrows rather than justifies
    ([[task-29.3-converge-shapes#c-r7]]);
  - 16 of the 22 private-name rows 29.5 declares instead of fixing, because 29.5 ships under the
    raw-bytes hash and may not change a byte of a pass module
    ([[task-29.5-split-giant-modules#r6]], the table at `#r6-pass-rows`, held by its `#ac-7` and
    `#ac-6`; premise at `#fact-derive`; branch `spec-plan29a` at `75ef65d`). Their owner is
    [[task-29.3-converge-shapes#c-pass-rows]] (lead ruling, 2026-11-14).
  - The other 6 rows are `consolidate.py`'s. They are NOT edited in plan-29
    ([[task-29.3-converge-shapes#c-pass-rows-held]]; ruling L110).

  After deploy B the passes they touch read `behind_code` on every store, until deploy B's
  closing re-derive ([[#r7-release]] step 3; `plan-29 D27`, [[#d27]]).
- One that is not ready for deploy B waits for a release with its own announced, user-gated go.
  No release lets a pass read `behind_code` fleet-wide without one.
- This task's own real edits (`ingest_path`, the declared host) are
  in the store modules and change no stamped pass's hash. (Amended 2026-11-26: the `isinstance`
  narrowing left this list with S1's removal of the cast.)
- **`consolidate.py` is not edited by this task either** ([[task-29.3-converge-shapes#c-pass-rows-held]];
  ruling L110), not even by an annotation. At `f3709d2` none of the 91 `no-untyped-call` errors
  in the strict modules names a function in a pass file (`mypy-gate-wired.log`), so nothing here
  needs one. If one does at the start commit, it is reported before any edit and settled with
  the lead; it is not fixed by an ignore.
- No agent rehashes, re-stamps or re-derives a live store.

### AC-18: the derived state did not move, and the check can fail {#derive-digest}

One test, `tests/test_derive_digest_unchanged.py`, and one tool, `scripts/derive-digest.py`,
shared by 29.2 and 29.3.

- **What is digested.** A throwaway store is derived from a committed fixture corpus
  (`tests/fixtures/derive_digest/corpus/`: Python, GMD docs, a memory dir, one session file),
  through the production ingest path, with every pass of the table above run. Four legs:

  | leg | passes | compared |
  |---|---|---|
  | graph | `ingest`, `semantic`, `gmd`, `sessions` | exactly |
  | vectors | `embed` | text exactly; vector rounded to 1e-5 |
  | prior | `pagerank` | score rounded to 1e-9 |
  | compile | the memory compile, both scopes | exactly |

- **Fields, leg by leg** (ch-bsd spec review r2 M10). An entity is always written as its key
  `(partition name, kind, name)`; a linkage as its name; a file as its path relative to the
  corpus root. Integer ids are never written: they are allocation order. {#derive-digest-fields}

  | leg | table | included | excluded, and why |
  |---|---|---|---|
  | graph | `entities` | key; `path` (relative); `tldr`; `meta` (parsed, keys sorted, absolute paths made relative); `protected`; `noise`; `canonical_name` | `id`, `partition_id` (allocation); `created_at`, `updated_at`, `vectors_updated_at` (clock) |
  | graph | `concepts` | concept key; `description` | `id` |
  | graph | `memory_content` | entity key; `content`; `mtype`; `tags` (sorted); `metadata` (parsed, keys sorted) | `entity_id`; `created_at`, `updated_at`; any metadata key whose value is a clock time, named in the tool's list |
  | graph | `linkage_types` | `name`; `directed`; inverse linkage's name; `description` | `id` |
  | graph | `entity_links` | entity key; linkage; concept key; `weight` | the three ids |
  | graph | `bitmap_fragments` | per linkage, per concept key: the sorted member entity keys, decoded from the blob | the blob's bytes (they encode ids); `partition_id` |
  | graph | `linkage_evidence` | entity key; linkage; concept key; `file` (relative); `line`; `span_end`; `detail` | the three ids |
  | graph | `pending_refs` | source entity key; `linkage`; `target_name`; `ref`; `file` (relative); `line`; `weight`; `detail` | `source_id`, `partition_id`; `created_at` |
  | graph | `tracked_files` | `path` (relative) | `mtime`, `last_synced` (clock); `partition_id` |
  | vectors | (computed) | per entity key: the text `embedder.extract_text_for_entity` returns for it. It is not stored anywhere, so the tool calls that function, the one the embed pass calls, on the derived store | nothing |
  | vectors | the Lance vector table | entity key; the vector; its dimension; the table's model id | the row id; every timestamp column |
  | prior | `pagerank` | entity key; `score` | `entity_id`, `partition_id`; `computed_at` |
  | compile | `entities` + `memory_content` where `mtype` is `subject` | subject name; `content` (the label); `metadata` (parsed, keys sorted) | ids; timestamps |
  | compile | `part-of` rows of `entity_links` and of the fragment | leaf entity key → subject name | ids |

  Not digested, and why: `derive_stamps` and `derive_history` (they hold the hashes, versions
  and times these edits are about); `pair_index`, `coref_resolutions` and `saved_queries` (no
  pass of the table writes them); `partitions` beyond the name.
- **A column the tool does not know stops it.** The included and excluded lists are in the
  tool, and `scripts/derive-digest.py fields` prints them. If a digested table has a column in
  neither list, `record` and `check` exit 2 and name it. A new column is then a decision, never
  a silent omission.
- **Every pass is shown to have run.** The test asserts a derive stamp exists for each pass of
  the table before it digests. A pass that did not run fails the test by name; it never
  contributes an empty leg.
- **How the earlier digest exists at a later commit: a committed golden** (ruling L107).
  - The recording script is `scripts/derive-digest.py`. `scripts/derive-digest.py record` derives
    the corpus and writes `tests/fixtures/derive_digest/golden.json`; `scripts/derive-digest.py
    check` derives it again and compares the four legs. The test calls the same code.
  - The tool always works in a throwaway store under a short temp root and never opens a live
    store. `--corpus` and `--golden` choose other paths (the changed corpus; a worktree).
  - `check` exits 0 when all four legs are equal; 1 when a leg differs, naming the leg and the
    first differing key; 2 when it could not compare (a pass left no stamp, the embed model id
    or the duckdb version differs from the golden's, the corpus is missing). It never reports
    equal for a leg it did not compute.
  - `record` refuses (exit 2, golden untouched) when a pass left no stamp.
  - **First recorded at 29.5's R0**, on the pre-split tree, by `@ch-test-engineer`, and **checked
    after 29.5's store moves** (its gate G11). That check is 29.5's evidence that its moves left
    the derived state alone. 29.5's spec carries the requirement and cites this script path.
  - **Re-recorded by 29.3 slice K on the post-29.5 tree**
    ([[task-29.3-converge-shapes#k-r6]]), before any `src/` edit of 29.2 or 29.3. The
    re-recorded legs must EQUAL the R0 golden's; a difference is a finding, reported before
    anything else is done. The re-record only moves the golden's recorded commit forward.
  - The golden names the commit it was recorded at, the embed model id and the duckdb version
    (1.5.3: it is recorded after the dev venv moves, `plan-review-fable-store D5`).
    At a different model or duckdb version the test FAILS with the re-record procedure (a
    `git worktree` of the recorded commit under a short temp root, `scripts/derive-digest.py
    record` run with that tree on `PYTHONPATH`); it is never skipped and never re-recorded from
    the current tree outside the two points above.
- **It is proven to fail on input that must fail.** A second corpus,
  `tests/fixtures/derive_digest/corpus_changed/`, differs from the first by four small edits, one
  aimed at each leg (a new `def`; one changed sentence in a doc; one new call edge; one new
  memory under a subject). A test asserts that each leg's digest of the changed corpus DIFFERS
  from the golden's, leg by leg. A leg that comes out equal fails that test.
- **And on code that must fail.** Four mutations, each planted and seen red, one per leg (table
  in [[#test-strategy]]).
- **AC-18 itself:** at this task's end commit, and at 29.3's, the four legs equal the golden.
  That is the evidence that the edits of [[#derive-hash]], the real ones included, left the
  derived state alone on the fixture. It is NOT what moves a stamp: [[#r8]] moves a stamp only
  on its own proof, and a pass with a real edit is re-derived (`plan-29 D27`).

## Decisions: `plan-29 D4` and `plan-29 D27`, both decided {#open-decisions}

**plan-29 D4 = (c): the derive hash is computed over a normalised syntax tree.** Decided by the
user, 2026-11-14 (ruling L106, [[plan-review-2026-11-13#lead]]). The lead registers it in
[[plan-29-code-quality#decisions]] at the merge that lands these specs (L105, M11). {#d4}

- **What it is:** [[#r7]], with [[#r8]] as the way existing stamps move to it.
- **The question it answered:** annotation- and comment-only edits to derive-hash files marked
  every fleet store `behind_code` with nothing derived differently. The other options were to
  re-derive every store (a), or to re-stamp every store by hand with an equal-digest test as
  evidence (b). This spec had recommended (b).
- **What it does not remove.**
  1. The deploy that carries [[#r7]] changes the hash tag, so every existing stamp reads
     `code_unknown` until [[#r8]] rehashes it ([[#r7-release]]).
  2. A real edit to a pass file changes that pass's hash: `plan-29 D27`, below.
- 29.5's module-list change is not on this list: it changes no stamped pass's hash
  ([[#derive-hash]]; ruling L108, which supersedes the 29.5 half of L107's re-stamp rule).
- **Cited for reference, decided in L106:** `plan-review-fable D4` (a standing go, except for
  store-changing releases; R7's release is one) and `plan-review-fable-store D5` (duckdb 1.5.3
  in the dev venv before baselines).

**plan-29 D27 = (a): a pass whose file got a real edit is re-derived, as deploy B's closing
step.** Decided by the lead, 2026-11-14 (ruling L109, amended by L110; [[plan-review-2026-11-13#lead]]). The lead
registers it in [[plan-29-code-quality#decisions]] at merge. {#d27}

- **The question.** Ruling L107 has the real edits to pass files ship in R7's release, and
  ruling L108 has that release use the rehash. The rehash converts a stamp only when the old
  scheme's hash of the current files equals the stored one, so it never converts the stamp of a
  pass whose file got a real edit. After deploy B such a pass reads `behind_code` on every
  store, correctly. What clears it?
- **The answer.** The release is one announced window: deploy A (R7 and R8, no pass-file edit),
  the rehash, deploy B (every pass-file edit), and then a forced re-derive on every store,
  through the existing `rmx reingest` path, under deploy B's own go ([[#r7-release]]).
- **Which passes are re-derived.**
  - The passes deploy B's real edits touch: `ingest`, `semantic`, `gmd`, `sessions`, `pagerank`.
    They come from the 16 declared rows of [[task-29.3-converge-shapes#c-pass-rows]] (renames in
    `ingest.py`, `ingest_gmd.py` and `pagerank.py`) and from whichever of slice c's handlers in
    those files are surfaced or narrowed (25 candidates). The exact list is the NEUTRAL / REAL
    table of [[#derive-hash]] at the release commit.
  - AND, per store, every pass the rehash of deploy A reported `left`, read from the rehash's
    own output (ruling L110; ch-bsd spec review r3 NS1). Those stamps were behind before this
    release began, for example on a store not re-derived since a release that changed the
    ingest path, or the `embed` pass anywhere its files changed since its stamp.
  - NOT the memory compile. `consolidate.py` is not edited by plan-29: its 6 declared rows and
    its one silent handler are held ([[task-29.3-converge-shapes#c-pass-rows-held]]; ruling
    L110, deciding ch-bsd r3 NS3 as (a)). So the two compile scopes do not change, and deploy B
    runs no `memory compile`. A re-compile on a live store is not "the same output again": it
    clusters what the store holds now and, with pruning on by default, can remove subjects
    ([[feedback_decay_never_loses_knowledge]]). If a store's rehash reports a compile scope
    `left`, that scope is named in the release record and left for that store's next compile
    under its own go; it is not re-compiled in this window.
- **Cost, as the ruling cites it.** This is how every release that edits `ingest.py` already
  ships: 0.83.0's forced reingest of the refmatrix store took about 22 minutes, embed included,
  11:29 to 11:51 (the lead, L109, from `workflow/review-output/r4-reingest-0.83.0.log` on
  master; the log shows its five steps and 50,608 rows embedded, and its file time is 11:51; the
  start time is the lead's). It is one store and the whole reingest. The other stores are not
  measured.
- **What the re-derive has to be.** A forced one: an unforced reingest skips files whose mtime
  has not changed and would re-stamp passes without deriving them. The deploy checklist names
  the exact command line per pass, read from the CLI at the release commit ([[#files]]).
- **It depends on two fixes** (ch-bsd spec review r3 M4).
  - bug-096: the closing step reads `rmx reingest`'s exit code, and at `f3709d2` that command
    exits 0 with failed steps. 29.3 slice c fixes it ([[task-29.3-converge-shapes#c-r6]]), in
    deploy B or earlier.
  - bug-241: a forced reingest skipped the GMD pass whenever a `.tldr` cache answered, with
    every step reporting ok. It is fixed in 0.83.1.
  - And the step does not trust either: it checks that every re-derived pass's stamp time moved
    ([[#r7-release]] step 4).
- **Rejected, with the ruling's reasons.**
  - (b) an "accept" form of the rehash keyed on the pre-edit hash: it would invent an unproven
    write to every store's stamps.
  - (c) no real edit to a pass file in plan-29: it would push the real fixes (slice c's
    handlers, 29.5's 22 rows) out of the plan.
- **L107 item 4 as amended by L109:** a release may leave passes reading `behind_code` only
  inside its own announced window, with the re-derive as its closing step.

**Amended by ruling L110** (on ch-bsd spec review r3): the `left` passes join the re-derive; the
memory compile leaves it; the two preconditions and the stamp-time check are added.

**Also settled by L109:** the three design choices of [[#k9]], [[#k10]] and R7's dropping of
`TYPE_CHECKING` blocks and `typing` imports are accepted.

## Review findings folded on 2026-11-14 {#fold}

The review documents are `workflow/plan-review-fable-2026-11-14-queue.md` (master `3551894`) and
`workflow/plan-review-fable-2026-11-14-store.md` (master `ec3e0e8`). They landed on master after
this branch's base (`f3709d2`), so they are cited here as `doc-id#anchor` code spans; a wikilink
to a document this branch does not hold fails the repo lint. The same holds for the 29.1 and
29.5 specs ([[task-29.1-registry-triage]], [[task-29.5-split-giant-modules]]), which are on branch
`spec-plan29a` at `dba9afd`. Turn all of them into wikilinks in the merge commit. {#fold-cites}

| finding | change here |
|---|---|
| [[plan-review-fable-2026-11-14-queue#b1]]: `Store` becomes mixin classes | [[#r2]] (each `store_<concern>` module strict, by name; one declared host), [[#r5]] (structural conformance, leaf module, member-by-mixin table), AC-5, AC-16, AC-17, [[#split]] |
| [[plan-review-fable-2026-11-14-queue#p29-4]]: the writer Protocol is the checkable form of Constitution VII; every later write method joins | [[#r5]] standing rule, AC-16 |
| [[plan-review-fable-2026-11-14-store#plan29-converge-candidates]]: the Protocol must include what T4-T6 specs add | [[#r5]] names them; AC-16 makes joining mandatory |
| [[plan-review-fable-2026-11-14-queue#p29-4]]: not parallel on the query module; 29.3's query half first | [[#seam]], [[#r4]] |
| `plan-review-fable-store D5`: dev venv duckdb 1.5.2 below the 1.5.3 floor | not settled here; [[#measured-duckdb]], [[#r3]] (the baseline names the duckdb version), AC-2 |
| 29.5's author: `derive_code_hash` hashes file content; layout of the split; [[task-29.5-split-giant-modules#ac-11]], `#r2b`, `#r5`, `#r0-derive` | [[#derive-hash]], AC-18, `plan-29 D4`; [[#split]]; [[#needs-295]] |

## Revision round 2 (2026-11-14) {#rev-round-2}

Answers ch-bsd spec review r1 ([[bsd-plan29-spec-r1]], master `549458e`, which read this spec at
`65ab0a1`) under ruling L105 ([[plan-review-2026-11-13#lead]]). The report is cited as a code
span for the reason in [[#fold-cites]].

| finding | change | anchor |
|---|---|---|
| S3: the derive-module lists are incomplete; AC-18 cannot fail | the list is read from the two tables by a committed script (8 files; `embedder`, `vectors`, `pagerank`, `consolidate` added); AC-18 is a four-leg digest (graph, vectors, PageRank prior, compile) with a committed golden, a "every pass ran" check, a changed corpus on which each leg must differ, and four mutations | [[#derive-hash]], [[#derive-digest]] |
| S2 (29.5's finding, as far as it touches D4) | D4's scope names both flip releases; the "bundle 29.5" wording is gone (29.5 is released alone); option (c) is a separate task that neither 29.2, 29.3 nor 29.5 does | [[#d4]] |
| S4: AC-7 is not RED under the agreed order | AC-7 is marked characterization; the requirement, its RED test and its mutation are 29.3's (AC-b11) | [[#r4]], AC-7 |
| M4, last bullet: the 716 came from a probe without two of R2's global flags | the wired configuration was run: 716, the same error set | [[#measured-gate]] |
| M5: `mypy>=2.4` against "refuse another `major.minor`" | the pin is `>=2.4,<2.5`, raised only with a rebaseline; a test holds the two together | [[#r1]], [[#k6]], AC-19 |
| M6-1: the leaf module's name | `src/refmatrix/typing_store.py`, named in the strict set, in neither derive table | [[#seams-295]], [[#r5]], AC-5 |
| M6-2: the host against 29.5's mixin census and MRO | a `TYPE_CHECKING`-only base; run-time bases and MRO unchanged, held by AC-17 | [[#seams-295]], [[#r2]], AC-17 |
| M6-3: which censuses 29.3 moves | stated once in 29.3 | [[task-29.3-converge-shapes#k-r7]] |
| M11: D labels are not in the plan | the lead registers D4 and D7 to D22 at merge; said in `#d4` and `#decisions` | [[#d4]] |
| B1 (via L105): the three handoff helpers are not moved by 29.5 | the sentence saying they move is removed | [[#needs-295]] |

| `plan-29 D4` decided (c) (user, L106) | new requirement R7 with AC-20 to AC-23 and six mutations; it lands first; `#derive-hash` now separates neutral from real edits; the D4 section records the decision and what it does not remove | [[#r7]], [[#derive-hash]], [[#d4]], [[#seam]] step 0 |
| B1, as extended to this spec at `11e9f9f` | `#needs-295` says the three helpers stay in `cli/__init__.py`; no text assumes the move; their owner follow-up is named | [[#needs-295]], [[#seams-295]] item 5 |

`plan-review-fable D4` and `plan-review-fable-store D5` are cited as decided in L106; nothing
here decides them.

### Round 2b (ruling L107) {#rev-round-2b}

| ruling | change | anchor |
|---|---|---|
| the R7 release and 29.5's release each carry their own announced, user-gated re-stamp; no deferred single one | stated in R7 and in the D4 section | [[#r7]], [[#d4]] |
| a real edit to a pass file ships with R7, or waits for a release with its own go | a requirement, not a fork for the lead | [[#derive-hash]] |
| the digest golden is first recorded at 29.5's R0, checked after its last store move, and re-recorded by slice K | the script path is named (`scripts/derive-digest.py`, `record` and `check`); the re-record must equal the R0 golden | [[#derive-digest]], [[#seams-295]] item 4 |
| slice h owns 29.5's two layering exceptions | cited as ruled | [[#seams-295]] item 5 |

Nothing in this spec is waiting on another author after round 2b: 29.5's author confirmed all
of [[#seams-295]] at `spec-plan29a` `321954b`, and that section now cites the confirming anchors.

Round 3 supersedes two rows of this table: 29.5's release needs no re-stamp for its module-list
change, and "re-stamp" for R7's release means [[#r8]]'s rehash ([[#rev-round-3]]).

## Revision round 3 (2026-11-14) {#rev-round-3}

Answers ch-bsd spec review r2 ([[bsd-plan29-spec-r2]], master, which read this spec at `cbb4ff8`)
under ruling L108 ([[plan-review-2026-11-13#lead]]).

| finding | change | anchor |
|---|---|---|
| NB2: the re-stamps had no safe mechanism | new requirement R8: a `derive_rehash` op, `rmx derive rehash` and a verb with MCP parity; a stamp is converted only on proof, `version` and `derived_at` are kept, history is marked rehash, compile scopes included, counts printed; AC-24 to AC-28; ten mutations | [[#r8]], [[#r8-rule]] |
| NB2: nothing may re-stamp through `stamp_derive` | stated; held by AC-28 | [[#r8]] |
| NS1, this spec's half: the claim that 29.5's union change shows in `derive status` | removed from `#derive-hash` and from the D4 section; the section now says which hash a stamp is compared with | [[#derive-hash]], [[#d4]] |
| NS1: 29.5's phase-3 edits to pass modules | named as real edits that ship in deploy B; 29.5's anchors cited (`#r6`, `#r6-pass-rows`, `#ac-7`, `#ac-6`, `#fact-derive`); owner is 29.3 slice c | [[#derive-hash]]; [[task-29.3-converge-shapes#c-pass-rows]] |
| NS2: the normal form erased dataclass fields | annotated assignments are kept in `@dataclass`, `NamedTuple` and `TypedDict` bodies; five AC-20 rows; two mutations | [[#r7]], AC-20 |
| NS3: the compile-scope comparison had no tag rule | one comparison function for both sites; `code_unknown` does not set `needs_compile`; AC-21's compile case | [[#r7-compare]], AC-21 |
| M9: the Python version in the tag has a standing cost | stated in R7 and put in the deploy checklist; the stamp keeps a raw-bytes digest so the rehash can prove a stamp across interpreters | [[#r7]], [[#r7-value]], [[#k10]], [[#files]] |
| M10: the digest legs did not list their fields | one row per table: included, excluded and why; an unknown column stops the tool | [[#derive-digest-fields]] |

**What this round found while folding NB2, and could not fold into the rulings as they stand.**
The rehash proves a stamp against the current files. Rulings L107 (real edits ship in R7's
release) and L108 (R7's release uses the rehash) therefore cannot both clear a pass whose file
changes in that release. This spec resolves the part it can: R7's release is two deploys, with
the rehash between them ([[#r7-release]], [[#k11]]), so every neutral edit is covered. The part
it could not resolve was a real edit to a pass file; that became `plan-29 D27`, which the lead
decided (a) in ruling L109: deploy B closes with a forced re-derive of the affected passes
([[#d27]]).

## Revision round 4 (2026-11-14) {#rev-round-4}

Answers ch-bsd spec review r3 ([[bsd-plan29-spec-r3]], master) under ruling L110
([[plan-review-2026-11-13#lead]]).

| finding | change | anchor |
|---|---|---|
| NS1: a provably-behind old stamp read `code_unknown` and stayed there | an older stamp is compared through `raw`: different is `behind_code` labelled with its tag, equal is `code_unknown` until rehashed; AC-21 is a nine-row table; AC-24's comment and real-edit rows read `behind_code`; deploy B's closing step also re-derives every pass the rehash reported `left`, from the rehash's own output | [[#r7-compare]], AC-21, AC-24, [[#r7-release]] step 3, [[#d27]] |
| NS2: `raw` went stale after the first neutral edit | R8 refreshes `raw` on a current-tag stamp with `normal` equal and `raw` different (hash only, history `kind` rehash, counted `refreshed`); the checklist runs the rehash after every deploy that touches a pass file; AC-24 has the refresh row end to end and the row without it; M9's cost is restated | [[#r8-rule]], [[#r7-cost]], AC-24, [[#files]] |
| NS3, decided (a): deploy B would re-compile memory on every store | `consolidate.py` is not edited by plan-29; no memory compile in the window; a compile scope a rehash reports `left` is named, not re-compiled | [[#r7-release]], [[#d27]], [[#derive-hash]]; [[task-29.3-converge-shapes#c-pass-rows-held]] |
| M4: the closing step named one of the two bugs it depends on | bug-241 beside bug-096; the step checks every re-derived pass's stamp time moved | [[#r7-release]] step 4, [[#d27]] |
| M5: the rehash was an MCP write tool with writes on | CLI and MCP tool default to a dry run; writing needs `--apply` / `apply: true`; no `--dry-run` flag; AC-26, AC-27 | [[#r8-apply]] |
| M3 (29.5's): what happens to a stamp under an unmapped pass name | unchanged here and now said: R8 counts it `unknown` and leaves it for a re-derive | [[#r8-rule]] |

### After r4: ruling L111 {#rev-l111}

ch-bsd spec review r4 was GO with MEH findings only. Two are folded here.

| finding | change | anchor |
|---|---|---|
| M3: the normal form assumed no pass file reads annotations or docstrings at run time | such a file, and one with an aliased dataclass or an attrs-style class, is refused: hashed raw and reported, never normalised; AC-20 rows; two mutations; a census that finds none at `f3709d2` | [[#r7-refuse]], AC-20 |
| M4: rehash history rows had no cap | 20 per partition and pass, oldest rehash row pruned, never a derive row; an AC-25 case; two mutations | [[#r8-history-cap]], AC-25 |

### After T0's review: ruling L122 {#rev-l122}

ch-bsd's confirm-lite r1 on the T0 freshness revision found that T0.4 handed two docstring
edits to this task's R7 release while this spec held no AC for them
([[bsd-spec-t0-fresh-r1-5b04e2d]], S2). Folded here, by the T0 revision's author on its branch:

| finding | change | anchor |
|---|---|---|
| S2 / P1: a hand-off with no AC in the receiving spec | this task's release makes the two docstring edits in `session_ingest.py` and `vectors.py` and deletes T0.4's two allow-list entries, in one deploy-B commit; a test keeps pass modules off the allow-list; two mutations | [[#r7-t0-docstrings]], [[#ac-29]], [[#files]] |

No other requirement, AC or mutation changed. {#rev-l122-body}

## Out of scope {#out-of-scope}

- Strict typing of the CLI package, `daemon`, `hub` or any module outside the strict set. They
  only may not get worse.
- `TypedDict` results for verbs. `dict[str, Any]` is accepted in a strict signature.
- A ruff or formatter gate ([[plan-29-code-quality#non-goals]]).
- Static checking between the MCP adapter and the verbs it dispatches to by name; the verb
  parity test covers that.
- One payload function for all query results ([[#k7]]).
- bug-236 and the rest of bug-238: [[task-29.3-converge-shapes#slice-b]]. bug-237 goes to
  29.1's triage (lead, 2026-11-14).
- Stubs for `scipy` (the one `import-untyped` error): it stays in its module's baseline cell.
