---
gmd: "0.1"
id: bsd-677-cdcdd8c1
title: "ch-bsd changeset review of fix-677 (L448) 936dcb27..cdcdd8c1: every enqueue route refuses outside paths and records them; no BULLSHIT; 3 SKETCHY, 1 MEH"
tags: [ch-bsd, report, changeset-review, bug-677, bug-593, bsd-pass]
metadata:
  node_type: report
  created: 2026-12-08
---

# bsd-350 A2: changeset review of fix-677, 936dcb27..cdcdd8c1 {#root}

rel: implements -> [[agent-brief-bsd-350#amendments]]
rel: evidence-for -> [[bsd-350-500ac0ef#seen-outside]]

Written 2026-12-08T04:20-0800 by bsd-350 (`ch-bsd`), under brief A2. The code at `cdcdd8c1`
equals `5bebe0cb`, where fix-677's run `fix-677-r2a` passed 61 of 61, so the head was not re-run.
One lane run, on a mutant. {#lead}

**Verdict: no BULLSHIT; GO.** I recommend three things before or at the merge: S1's two test
cases (cheap), S2's flush-side check (a fold), and merging in the same step as the deploy (S3).
{#verdict-lead}

## Answers {#answers}

1. **Every outside path is refused, and every legitimate one admitted, with one exception: a
   case-variant path (M1).**

   Every enqueue route reaches `sync.enqueue_owned`:
   - the hook's CLI (`rmx sync --enqueue-only`, which calls the `rmx_sync` verb);
   - the mod's `observePost` (`observe.ts:88`, the same verb in the daemon);
   - the daemon op `_op_enqueue`.

   `enqueue` itself stays raw only for the flush's re-queue and the stale remainder, both the
   store's own paths. The routes outside the check are open item 1 (S2).

   Probe of `discovery.store_owns_path` on a throwaway store under a sandbox HOME:

   | path | result |
   |---|---|
   | the project tree; a file in a new subdir; a relative path; `docs/../docs/a.md` | owned |
   | the project's memory dir | owned |
   | any other file under `~/.claude/projects/<slug>/` | owned (wider than the memory dir; no consequence found) |
   | a symlink outside the project pointing in | owned; the flush stores the resolved project path, so no outside path enters |
   | `..` escaping the tree | refused |
   | a symlink inside the project pointing out (file or dir) | refused |
   | a nested store's tree | refused |
   | `/private/tmp` | refused |
   | `$HOME` outside the projects dir | refused |
   | a case-variant of the project path on APFS | refused, with a false reason (M1) |

   {#a-paths}
2. **Every refusal is counted where a reader sees it.** Each is one `hook` row of
   `hook_failures.jsonl` through `hook_reports.record`: at most 3 rows a call and the rest as
   `more`, one row per path per hour (open item 2). `instructions.failure_report` says it at
   SessionStart, and the CLI also names it on stderr. The mod ignores the verb's `refused`, so
   on the mod route the SessionStart report is the only surface. That is enough. {#a-counted}
3. **The tests can fail for their stated reasons, with one gap.**
   - The new test kills "admit everything", the dropped memory-dir branch, the dropped ledger
     row and the dropped `<&0`. Run 1's 6 `hook` cases failed with `JSONDecodeError`.
   - The `..`-escaping and symlink forms are unpinned (S1).
   - The six moved tests still fail for their named reason: x is refused by the flush for its
     broken metadata, whichever memory dir it sits in. The move only puts x where the
     enqueue's own check now admits it. The suite's sandbox HOME keeps the new slug dir off
     the real `~/.claude`. {#a-tests}
4. **`install-hooks --check` holds after the deploy, not between the merge and the deploy.**
   With the branch's generator, the branch's `.claude/settings.json` (a tracked file, so it is
   the dev tree's state after the merge) equals `render_managed(dev tree, recorded flags)`:
   `equal = True`. The deployed `rmx` (`~/refmatrix` at `6eed8fd6`) lacks `<&0`, so the deployed
   `rmx install-hooks --check` reports one drift pair from the merge until the deploy (S3). No
   commit check runs it. {#a-hooks-check}
5. **Open item 1: fold the flush-side half now, and give the explicit `-f` half a row (S2).**
   {#a-open-1}

## Findings {#findings}

### S1. SKETCHY: the boundary's `.resolve()` is unpinned {#s1}

**File:** `src/refmatrix/discovery.py` (`store_owns_path`, `p = Path(path).resolve()`);
`tests/test_sync_and_extras.py` (`_ENQUEUE_CASES`).

**What:** without the resolve, `..`-escaping paths, symlinked-out files and symlinked-out
directories are all admitted. My probe of that logic gave `fixed=False mutant=True` for all
three. Mutant `bsd-677-mut-noresolve` (`719a3b13`) passes all 38 tests of
`tests/test_sync_and_extras.py`, the 12 new cases included (log
`workflow/review-output/bsd-677-mut-noresolve.log`). No such path exists in the dev tree today
(its only symlink is the store's own `read_only.duckdb`).

**Fix:** two places in `_ENQUEUE_CASES`, `dotdot-escape` (`proj/docs/../../<outside>/x.py`) and
`symlink-out` (`proj/link -> <outside dir>`, file `proj/link/x.py`), both refused.
**Recorded mechanism:** NO.

### S2. SKETCHY: open item 1, the flush and an explicit `-f` reach the store unchecked {#s2}

**File:** `src/refmatrix/sync.py` (`flush_queue`, `_sync_paths`);
`src/refmatrix/cli/ingest_cmds.py:715` (`sync`, daemon down: `syncmod.enqueue(root, paths)`).

**What:** the check sits where paths enter the queue, not where the flush takes them out.
Lines an older `rmx` queued are indexed by the first flush after the deploy. So are lines the
hook route queues between the merge and the deploy (S3). Both can land after the lead's live
cleanup (fix-677 `#cleanup`), so the cleanup would not stick. The live `dirty.queue` is absent
right now, so the residue depends on the window. An explicit `rmx sync -f <outside>` (daemon
up: `sync_files`; daemon down: a raw enqueue) still indexes the path. That is an operator's
named choice, not the leak route.

**Fix:**
- Fold now: `flush_queue` passes its drained lines through `store_owns_path` and records the
  refused ones as `enqueue_owned` does. This is one predicate at the one exit, and it makes the
  deploy-time state clean whatever was queued before.
- A row: whether an explicit `-f` of an outside path is refused with an error or kept as an
  operator's right.

**Recorded mechanism:** NO (the census's site 6, named by fix-677 itself).

### S3. SKETCHY: the merged `<&0` takes effect before the deploy brings the check {#s3}

**File:** `.claude/settings.json` (tracked; the PostToolUse `Edit|Write|...` entry, `) <&0 &
disown`); the deployed `rmx` at `6eed8fd6`.

**What:** Claude Code reads the tracked settings file at the merge. The hook then calls the
deployed `rmx sync --enqueue-only`, which has no ownership check. Until the deploy, the hook
route stops failing on an empty stdin (bug-593) and starts enqueuing every edited path, clones
and `/private/tmp` included. That route runs in this project: the dev ledger holds 50
`sync enqueue` `JSONDecodeError` rows, the newest at 2026-12-06 18:39, from sessions where the
mod was not live. In the same window the deployed `rmx install-hooks --check` shows one drift
pair. The lead ruled the change outside 0930-CF1 because it needs no new capability. It does,
however, make an old runtime's unchecked enqueue live: config ahead of the runtime by
consequence.

**Fix:** merge and deploy in one step (or let the settings hunk land through the deploy's
`install-hooks --apply`), and run the cleanup after the first post-deploy flush (S2).
**Recorded mechanism:** related to 0930-CF1 (generated config ahead of the runtime); the lead's
ruling stands unless it reopens it.

### M1. MEH: a case-variant of an owned path is refused with a false reason {#m1}

`discovery.store_owns_path`: on APFS, `/…/MY_PROJ/docs/a.md` names the project's own file, but
`.resolve()` keeps the given case, so the owner `.refmatrix` compares unequal. The path is
refused, and the ledger row says "outside the store's project". Before the fix it would have
been indexed under a second path string, so refusing is safer. The reason should say so, or
the comparison should go by `(st_dev, st_ino)` of the owner dir and admit the canonical path.

## Carried over {#carried-over}

Changeset review: no `OPEN.md` row's code is in it.

## For the lead to persist {#for-the-lead-to-persist}

- Bug rows: S1 and M1 if not folded; S2's explicit `-f` half.
- Fold before the merge: S2's flush-side check and S1's two cases.
- Merge order: S3.

## Verdict {#verdict}

4 findings (0 BULLSHIT, 0 GATE, 3 SKETCHY, 1 MEH). GO, merged together with the deploy.
