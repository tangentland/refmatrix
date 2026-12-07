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
