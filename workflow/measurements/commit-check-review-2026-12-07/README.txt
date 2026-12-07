perf-cc, 2026-12-07: the scripts behind commit-check-review-2026-12-07.md. All run under the dev
interpreter with the clone's src first on the import path, in throwaway clones, with RMX_HOME set
to a scratch dir (so the CLI's cli.log row never reaches a live store) and a dev `rmx` first on
PATH (a python script that inserts the clone's src and calls refmatrix.cli.cli_entry).
- harness.py <repo> <rev> <outdir> <reps>: the PostToolUse leg's path (head_context, the
  on_trunk demotion, run_checks); each check alone (median of reps), its git calls by
  GIT_TRACE2_EVENT, then all side by side.
- lintsplit.py <root> <memdir>: the gate's parse work split (walk, read, lint.parse_doc,
  ingest_gmd.parse_gmd, find_project_root).
- cachetest.py <root> <memdir> <outdir>: what a content-keyed parse cache costs to hash and load.
- concurrent_gate.py <throwaway clone>: the side-by-side gate prototype.
- budget.py <repo> <command> <K> <reps>: `instructions.fire` for a PostToolUse envelope, in
  process, with `checks.run_checks` wrapped only to stamp its entry and the deadline it got; K
  CPU-bound threads stand in for a busy daemon (a simulation of GIL contention).
- gilgit.py <K> <repo>: one `git rev-parse` through subprocess.run with K busy threads.
The pre-check profile was cProfile over `instructions.fire` with run_checks returning an empty
Report and 4 busy threads; the live evidence is a copy of the dev store's
`instructions/ledger.jsonl` and the tail of `rmxd.log`, read in the scratchpad.
