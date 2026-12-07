---
gmd: "0.1"
id: commit-check-review-2026-12-07
title: "The commit check reviewed whole (L555, bug-631): every leg timed on three real shapes, its correctness, duplicated work and slow legs, and what 35.0 D7 adds"
tags: [measurement, performance, rules-check, commit-check, budget-latency]
metadata:
  node_type: measurement
  created: 2026-12-07
  commit: 3761b6b4
---

# The commit check, reviewed whole {#root}

rel: implements -> [[agent-brief-perf-cc]]
rel: depends-on -> [[ledger-rulings#rulings]]
rel: evidence-for -> [[bug_registry]]
rel: evidence-for -> [[task-35.0-gmd-0-2#d7-risks]]
rel: derives-from -> [[slow-verbs-2026-12-02]]

perf-cc (`ch-performance-tuner`), base master `3761b6b4`, read-only. The commit check is the
compiled `check` units run by `checks.run_checks`, reached today through the PostToolUse leg
(`rmx rules fire --event PostToolUse`, or the mod's `rmx_rules_fire` verb). Measured with the
clone's `src` under `.venv-eval`, in throwaway clones, with no store and no daemon. {#lead}

## Answer {#answer}

- **One leg is the time.** The whole check takes 3.0-3.2 s end to end on all three shapes.
  `gmd-lint` alone is 2.70-2.81 s of it. The other six or seven checks run side by side and
  finish in 0.15-0.36 s. The shape barely matters. What matters is whether the commit touches an
  in-scope `.md` file. If it does not, the lint exits in 7 ms and the whole check takes about
  0.4 s. {#answer-time}
- **The lint leg repeats whole-tree work.** Each run parses all 1,846 docs (22.6 MB) twice with
  lint's parser, once in the lint and once in the parity step. It also parses them once with the
  ingester's parser. Its three steps run one after another, though none needs another's output.
  Running them side by side measured 2.75 s → 1.78-1.94 s. A parse cache keyed by content would
  bring the leg to about 0.45 s (an estimate built from measured parts). Neither fix drops any
  part of the check. {#answer-lint}
- **No 3.2 s budget exists in code.** The live bounds are 60 s per check, `RMX_CHECK_TIMEOUT_S`
  (`checks.py:43`), and 9 s for the dispatcher. The 9 s is `DISPATCH_TIMEOUT_S` 10 less 1
  (`instructions.py:2330`, `:2498-2510`; the mod's `FIRE_DEADLINE_S`, `mod/src/rules.ts:35`). The
  3.2 s figure matches the leg's own measured wall time. [[#budget]]
- **Correctness.** bug-630 is confirmed at `d5215241`, through both triggers, and its fix was
  checked on five real merges. Trigger one judges a merge of master into a branch as a merge
  (latent: no `commit-msg` hook is installed here). The per-check `seconds` are wrong. The
  seen-failing check reads an added summary twice. [[#findings]]
- **D7 adds 0.1 s in the usual case and up to 0.7 s** for a clone 571 commits behind. That makes
  3.1-3.9 s today, 1.9-2.6 s after F2, and about 0.6-1.2 s after F1. [[#d7]]

## Orient {#orient}

- **Memory.** The MCP recall timed out (daemon busy), so the recall ran through
  `scripts/rmx-master`. It found `feedback_measure_slow_before_mechanism`: a declared bound is a
  ceiling, not a latency, and the slow-verbs precedent applies. It also found
  `feedback_clean_corpus_hides_a_dead_gate`, which bears on F1: a cache needs a fixture that must
  fail. {#orient-memory}
- **Registry.** Family `budget-latency`: bug-429, bug-445 (a timed-out check exception kills only
  `sh`), bug-591, bug-628 and bug-631. Rows about the rules check: bug-448 (the deploy tree's
  post-merge check), bug-495 (a commit made while the lint was failing; the commit check caught
  it, so the lint runs once by hand and once in the check), bug-630 and bug-631. None of them
  times the legs. {#orient-registry}
- **The ruling.** L555: review every leg before cutting anything. [[ledger-rulings#rulings]]
  {#orient-ruling}

## Method {#method}

- **Shapes.** All three are real commits, each in its own throwaway clone of this clone, so the
  origin chain is 2 hops to the dev tree, as for a clone of a clone:
  - S1, a plain commit on master: `3761b6b4`, 4 files.
  - S2, master merged into a branch: `d5215241`, the merge of `8985f393` into arch-295b, which is
    bug-630's case. The PostToolUse leg demotes it to `commit`, and its range has 114 files.
  - S3, a branch merged into master: `3aca3122`, the fix-208 merge, 6 files, one of them a test
    file. {#method-shapes}
- **Harness.** `harness.py` runs the PostToolUse leg's path: `head_context`, the `on_trunk`
  demotion, then `run_checks`. It runs each check alone 3 times and takes the median, then all
  checks side by side 3 times. Git calls are counted with `GIT_TRACE2_EVENT`, one file per git
  process, so no shim sits on the timed path. {#method-harness}
- **End to end.** `rmx rules fire --event PostToolUse` ran with an envelope for `git commit`. For
  trigger one, `rmx rules check --on auto` ran on staged merges. {#method-end-to-end}
- **Isolation.** `RMX_HOME` pointed at a scratch dir, so no `cli.log` row reached a live store.
  `REFMATRIX_ROOT` was set only on the one `rules fire` command, and to the throwaway clone's
  missing `.refmatrix`. {#method-isolation}
- **Conditions.** Warm page cache, load average about 5 on 16 cores. The same S1 run in this
  clone on littlebig (SD card, HFS+) took 2.71 s against 2.83 s on the internal disk, so the disk
  is not a factor once the cache is warm. Scripts: [[#scripts]]. {#method-conditions}

## Where the 3.2 s budget is {#budget}

No code sets it, and nothing reads it. The bounds that act on the check:

- 60 s per check: `RMX_CHECK_TIMEOUT_S`, `checks.py:43`, `:267-278`.
- The PostToolUse leg's `deadline`: the dispatcher's 9 s, counted from the CLI's start
  (`instructions.py:2498-2510`, `verbs.py:3761-3767` `timeouts={"*": 9.0}`).
- The hook entry's `timeout`: 10 s.

On S1-S3 the leg measured 3.02-3.20 s end to end. That is about 0.14 s for the dispatcher process
and its table, 0.03-0.04 s for the context, and 2.82-2.87 s for `run_checks`. Trigger one measured
3.01-3.21 s, which includes its fork-safety re-exec of about 0.09 s (the `commit-msg` hook does
not export `OBJC_DISABLE_INITIALIZE_FORK_SAFETY`). If the lead wants a budget, it should be
declared from these numbers, and F6 makes it observable. {#budget-body}

## Timing per shape {#timing}

The median of 3 runs for each check run alone. "Side by side" is `run_checks`, which runs them all
concurrently. "End to end" is the whole PostToolUse leg.

| check (on) | S1 plain | S2 master→branch | S3 branch→master | git calls S1 / S2 / S3 | processes |
|---|---|---|---|---|---|
| gmd-lint (commit) | 2.812 s | 2.748 s | 2.809 s | 7 / 7 / 7 | sh, gmd-lint.sh (printf, grep, origin walk), lint-gmd.sh, 4 Python: resolver, lint.py, parity (dev venv), ledger |
| fixed-is-reachable (commit) | 0.172 s | 0.280 s **fail** | 0.203 s | 6 / 28 / 10 | sh, rmx |
| pop-in-commit (commit) | 0.146 s | 0.318 s | 0.178 s | 3 / 36 / 8 | sh, rmx |
| registry-row (commit) | 0.147 s | 0.136 s | 0.153 s | 3 / 1 / 3 | sh, rmx |
| seen-failing (merge) | - | - (demoted) | 0.181 s | - / - / 7 | sh, rmx |
| question-cell (commit) | 0.008 s | 0.045 s | 0.008 s | 0 / 0 / 0 | sh, grep; python3 bsd-tally only when OPEN/CLOSED is in the files (S2) |
| impressions-cap, no-local-mcp (commit) | 0.007 s each | 0.008 s each | 0.007 s each | 0 | sh, grep |
| context (`head_context`) | 0.039 s | 0.027 s | 0.024 s | 8 / 5 / 5 | in the dispatcher |
| **side by side (`run_checks`)** | **2.825 s** | **2.839 s** | **2.867 s** | | 8-9 Python starts per run |
| **end to end (`rules fire`)** | **3.05-3.20 s** | **3.02-3.05 s** | **3.04-3.06 s** | | |

{#timing-table}

The gate's own steps, alone in this clone: memory-dir resolver 0.04 s, `lint.py --strict` 0.86 s,
`check-gmd-parity.py` 1.65 s, `check-ledger-anchors.py` 0.11 s. They run one after another
(`lint-gmd.sh:113-118`). Inside them (`lintsplit.py`): the file walk takes 0.03 s and reading the
files 0.03 s, `lint.parse_doc` over 1,846 docs 0.65 s, `ingest_gmd.parse_gmd` 0.64 s, and
`find_project_root` per file 0.055 s. A `git` call costs 1-1.5 ms and an `rmx` start 0.12-0.13 s.
Neither is a lever on today's critical path. {#timing-gate}

## Findings, ranked by the seconds they would save {#findings}

**F1. The gate parses the whole tree on every commit. Saving: about 2.3 s.** {#f1}

- **Where.** `tools/gmd/lint.py` `parse_doc`, called by lint and again by
  `check-gmd-parity.py:154`; `parse_gmd` at `check-gmd-parity.py:122-123`. A commit changes 1 to
  114 docs, and all 1,846 are parsed, about 1.95 s of CPU per run.
- **The fix.** Cache each doc's parse results under a key made of its content hash plus a hash of
  the parser's own file, and reuse lint's cached parse in parity.
- **Cost, measured on this tree.**
  - Hashing all 1,846 files takes 0.053 s.
  - Loading every doc's `parse_doc` result takes 0.013 s (2.6 MB pickle).
  - What lint does besides parsing takes about 0.21 s. For parity it is about 0.36 s, mostly the
    import, the two walks and the root and ignore lookups.
  - The gate as a whole would take about 0.45 s.
- **Behaviour: none,** if the key holds content and parser version.
- **Conditions.** This is an upstream toolkit change (D6 order), and stdlib only. It needs a
  fixture that must fail, so a stale cache cannot hide a broken doc.
- **The estimate is not prototyped end to end.**

**F2. The gate's three steps run one after another. Saving: about 0.9 s, measured.** {#f2}

- **Where.** `scripts/lint-gmd.sh:113-118`.
- **The fix.** Run the lint, the parity and the ledger step side by side. Buffer each step's
  output and print it in step order, and keep the exit as the worst of the three.
- **Measured** (`concurrent_gate.py`, throwaway clone): 1.78-1.94 s against 2.75 s.
- **Behaviour: none.** Every step still runs, and the exit and the output order are unchanged.
- **After F2,** parity's 1.65 s is the critical path. With F1 in place, F2 still saves about
  0.35 s.

**F3. Lint's parse runs twice: duplicated work, about 0.65 s of CPU.** {#f3}

- **Where.** Parity runs `lint.parse_doc` on every doc lint already parsed
  (`check-gmd-parity.py:154`). Its `_files` also walks the scope twice (`:112`, `:118`).
- **The fix.** One process parses once and feeds both: parity already loads lint
  (`_load_lint`, `:96`).
- **Saving.** Wall time once F2 is in: about 0, because parity's own `parse_gmd` keeps it at
  about 1.6 s. F1 makes this moot.
- **Behaviour change, if F1 is not taken:** parity and ledger anchors could judge only the
  commit's changed docs, since both are per-doc properties. Then lint is the critical path,
  0.86 s, saving about 0.8 s after F2. A divergence already in an untouched doc would then be
  seen only by the full gate.

**F4. bug-630 confirmed: a merge of master into a branch fails fixed-is-reachable. Seconds: 0.**
{#f4}

- **Seen.** At `d5215241` (S2), through both triggers, it names bug-605 to bug-623, 10 rows.
  `dc9d6734` names 1 row.
- **Cause.** `_Env.old` is the first parent only (`checks.py:573-578`). So `newly`
  (`checks.py:740-746`) takes the rows master fixed as this commit's own. `trunk_ok` is false on a
  branch (`checks.py:769-777`).
- **The fix.** For a merge (two or more parents, or MERGE_HEAD while the commit is being made), a
  row is newly fixed only when it differs from that row in every parent.
- **Checked in memory on five real merges:**
  - `d5215241`: 10 → 0.
  - `dc9d6734`: 1 → 0.
  - `3aca3122`: 1 → 1 (the lead's own `fixed` row, recorded in the merge commit, is still judged).
  - `b5124e2f` and `e775278e`: 0 → 0.
- **Why "every parent" and not "the trunk's side".** Telling the trunk's side by ancestry depends
  on time: once arch-295b merged, both parents of `d5215241` are ancestors of master. A clone's
  local master is also stale.
- **Behaviour change.** A row a branch recorded as fixed is no longer judged again when it merges
  into master. It passes there today anyway (reachable, and on master). The branch's own commit
  has already judged it.
- **Cost.** One more registry read and parse per extra parent, about 0.02 s.

**F5. Trigger one judges a merge of master into a branch as a merge. Seconds: 0. Latent.** {#f5}

- **Where.** `hook_context` (`checks.py:183-204`) lacks the demotion the PostToolUse leg applies
  (`instructions.py:2816-2822`).
- **Seen** on a staged merge of `8985f393` into `7c702bcb`: seen-failing fails on master's added
  tests (5 shown, the runner keeps 5 stderr lines), as well as bug-630.
- **Latent** because the `commit-msg` hook is rendered only with `--commit-msg`. Neither the dev
  tree nor a clone has it.
- **The fix.** Apply the demotion once, in a helper both triggers call.
- **Behaviour change:** yes, for trigger one.

**F6. The per-check `seconds` are wrong. Seconds: 0, but this is what makes a budget
observable.** {#f6}

- **Where.** `run_checks` waits on the processes in the order they were started
  (`checks.py:405-419`). A check that finished early gets the end time of a slower one started
  before it. Example: S1 reported `impressions-cap` at 2.819 s, though it runs in 0.007 s.
- **Not recorded anywhere useful.** Only failed rows carry `seconds` (`checks.py:335-341`), and no
  ledger row does (`checks.py:511-524`). This is the "no per-check timing exists" in bug-631.
- **The fix.** Record each process's own end, with a poll loop or one waiter per process, and
  add the seconds to the `check_run` row.
- **Behaviour:** only the reported numbers change.

**F7. The builtins are separate processes with repeated git calls. Saving: 0 now, about 0.1-0.2 s
after F1.** {#f7}

- **Separate processes.** 3-4 `rmx rules builtin` processes start at 0.13 s each, about 0.5 s of
  CPU. Each re-runs `toplevel()`.
- **The registry is read twice.** The 381 KB registry is read and parsed by registry-row and by
  fixed-is-reachable, separately.
- **Repeated calls inside a builtin.**
  - `_Env.old` resolves `commit^1` again on every call (`checks.py:575-577`): 7 of pop-in-commit's
    36 calls at S2.
  - `_show` runs `cat-file -e` before every `show`, two processes per blob (`checks.py:607-612`).
  - pop-in-commit reads the POP's old and new texts twice each (`:686`, `:703`).
  - fixed-is-reachable resolves the same sha and runs is-ancestor on it once per row: 5 times for
    `d4c69cf8` at S2.
  - `head_context` reads `pyproject.toml` at both ends even when the commit does not touch it
    (`checks.py:225-226`).
  - At S2, 16 of the 64 builtin git calls repeat an earlier one.
- **The fix.** Memoize `_Env.new`, `_Env.old` and `_rev`, and use one `git cat-file --batch` per
  process. Optionally, one process runs every builtin with a shared cache and keeps a separate
  outcome per unit. That changes the units' `run:` lines.
- **Saving.** None while gmd-lint is the critical path. After F1, the builtins become it, at
  0.15-0.36 s.

**F8. seen-failing reads an added summary twice. Seconds: milliseconds.** {#f8}

- **Where.** `source_texts` takes every `.md` the range adds (`checks.py:599-603`).
  `_range_summaries` takes the summaries the range adds or modifies (`checks.py:810`), and both
  feed `texts` (`checks.py:1036-1039`).
- **How often.** 25 of the last 60 merges into master added a summary, `3aca3122` among them.
- **Effect.** The summary's blob is shown twice and scanned twice. A mutant left alive that it records
  is reported twice.
- **The fix.** Use `--diff-filter=M` for the extra texts, or dedupe by path.
- **Behaviour:** the duplicate lines go.

**F9. The origin chain is walked twice per gmd-lint, and D7 adds a third walk. Saving: about
0.04-0.08 s.** {#f9}

- **The walks.** `gmd-lint.sh:25-45` walks it to find the interpreter. `gmd_memdir.py`, called at
  `lint-gmd.sh:94`, walks it for the memory dir. D7's `--target` would walk it again.
- **The fix.** One resolver call that prints the interpreter, the memory dir and the target.
- **Behaviour: none.**

**F10. On the mod path, the check holds a daemon write-lane worker. Not measured: the live daemon
is off-limits.** {#f10}

- **Where.** `rmx_rules_fire` is `writes=True` (`verbs.py:3761-3767`). So the about 3 s check
  runs in one of the 4 write-lane workers (`verbs_host.py:66-67`, `:562`), the lane every mod
  rules decision also uses.
- **The risk.** N commits at once hold N of the 4 workers for about 3 s each.
- **What helps.** F1 cuts the hold to about 0.7 s.
- **Next step.** A follow-up should read the lane waits in `rmxd.log`.

## D7's added cost, measured the same way {#d7}

D7 runs before the lint, one step after another, in `lint-gmd.sh`. Its steps were measured in a
throwaway clone whose branch tip is `90f63d2c`, against the dev tree's master:

| D7 step | measured |
|---|---|
| `gmd_memdir.py --target` (a Python start and the walk) | about 0.04 s (the resolver's time) |
| `git fetch --quiet --no-tags <dev tree> +master:refs/gmd-lint/target` | 0.01-0.02 s when up to date; 0.12 s with 37 new commits; 0.61 s with 571 (a clone 3 days behind) |
| `merge-base --is-ancestor HEAD REF` | under 0.01 s |
| `merge-tree --write-tree REF HEAD` | 0.04 s the first time, under 0.01 s after |
| `diff --name-status -z --no-renames HEAD <tree> -- *.md` | under 0.01 s (18 docs differ) |
| the changed docs' blobs and their parse | about 0.03 s with a `git show` per doc, about 0.01 s with one `cat-file --batch`; the parse is about 0.35 ms a doc |

{#d7-table}

- **Total added.** About 0.1 s in the usual case, and up to about 0.7 s on the first check after
  master moved far. {#d7-total}
- **The leg with D7.** 3.1-3.9 s today. 1.9-2.6 s after F2. About 0.6-1.2 s after F1 and F2,
  where the fetch's tail dominates. {#d7-leg}
- **Asks for D7's build.** Read the merge-tree blobs with one `git cat-file --batch`. Fold
  `--target` into the one resolver call (F9). Time the gate both ways, as risk 1 already asks
  GREEN to; the numbers above are its baseline. [[task-35.0-gmd-0-2#d7-risks]] {#d7-recs}

## Scripts {#scripts}

`workflow/measurements/commit-check-review-2026-12-07/`:

- `harness.py`: the per-check, side-by-side and git-count runs.
- `lintsplit.py`: the gate's parse split.
- `cachetest.py`: F1's cost to hash the files and load a cache.
- `concurrent_gate.py`: F2's prototype.
- `README.txt`: how they were run.

{#scripts-list}
