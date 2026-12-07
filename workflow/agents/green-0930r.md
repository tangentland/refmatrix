---
gmd: "0.1"
id: agent-brief-green-0930r
title: "Brief: green-0930r (ch-builder, Sonnet): GREEN for 0930-B2 (bug-598) with S2 and M1: writer swaps refused during a cooperative ingest; the false 'killed by' claims corrected"
tags: [agent-brief, green, ch-bsd-finding, daemon]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-0930r: GREEN for 0930-B2 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0930r, `ch-builder` in the **GREEN** role for a **major ch-bsd finding** (L525): make red-0930's B2 tests pass. **Never change a test RED wrote**; a test you think is wrong goes to the lead with its E line and the requirement. You own `daemon.py` (the writer-swapping ops RED censused, `_op_replica_merge` first, and the claims at `:4200`, `:7330`), the `rmx replica merge` CLI message, `docs/ARCHITECTURE.md:350`, and the texts below; the other GREENs own the hook and the forget route. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0930r`, branch `green-0930r`: red-0930's tests with master merged; the dispatch names the sha. `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); at most 2 runs at a time, never slot 7.
- **Read:** `workflow/bullshit/bsd-0930-c4e2b034.md` `#b2`, `#s2`, `#m1`, `#s3` (T3's line); L525 (MB ruled equivalent under R3; no killing case) and L522 in `workflow/ledgers/rulings.md`; RED's notes `workflow/implementation_summaries/0930-red-notes.md` (the B2 rows and the op census); `workflow/plans/task-bug586-write-ops-bind-partition.md` `#mutants`, `#rule`; `workflow/implementation_summaries/586-green.md`; `daemon.py` `_partition_keeping_yield`, `_daemon_bind`, `_register_ingest_job`.
- **Build:** each censused op that replaces the writer Store is refused while a cooperative ingest job is registered, naming the job id and saying to retry when it ends (`rmx ingest-status <id>`); the CLI exits non-zero with that line. With the refusal, `#s2`'s claim ("while `_store_lock` is free the writer is bound to home") holds: say why at `daemon.py:4200`, `:7330` and `docs/ARCHITECTURE.md:350`. Correct the false claims: `586-green.md:104`, T1's docstring (`tests/test_ingest_partition_yield_race.py:494`, red-586's, not red-0930's), the spec's `#mutants` (MB equivalent under R3, L525, with the reason), and T3's exempt reason (`:607`, false under the issue-1 ruling). Nothing else.
- **Registry:** bug-598 (allocated): symptom `#b2`/`#m1` (a replica merge in a session ingest's yield swaps the writer; the job keeps the old Store; MB's false "killed by"), files, root cause, fix, Family `daemon-concurrency`, Prior `bsd-pattern-test-sized-below-its-property#class-fix` / definition / check-gap, Guard your tests.
- **Run:** RED's B2 tests and the tests of every file you touch (`tests/test_ingest_partition_yield_race.py`, `tests/test_replica_merge.py`, `tests/test_replica_merge_recovery.py`), at your committed sha, on a lane, foreground (Bash timeout 600000). No run on an uncommitted tree. Tallies from the log's verdict line. `./scripts/lint-gmd.sh` clean.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-0930r.md` (what changed, each RED test with its tally, the self-audit answers, `#open`). Report as text, and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; real test daemons on short `mkdtemp()` roots; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on bug-586, the partition-keeping yield and the replica merge; context lookups on your files; a registry search on Families `daemon-concurrency` and `graph-consistency`; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=350 commits=16 lane_runs=6 active_min=120

## Amendments {#amendments}

**A1 (the lead, 2026-12-06), red-0930's issues (`0930-red-notes.md`):** RED's census holds: `replica_merge` is the only op that swaps the writer, on its real and its dry-run path; refuse both. (5) The refusal is decided before the writer lock is taken (never queued behind a parked job), answered `{ok: false, error}` naming the job id; the CLI exits non-zero with that line. (9) T3's false exempt reason (`_op_ann_search`, `:607`) is yours, as the brief says. RED's head is `e28ede97`.
