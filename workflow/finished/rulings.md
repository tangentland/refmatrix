---
gmd: "0.1"
id: finished-rulings
title: "Finished: rulings and plan decisions applied"
tags: [workflow, planning, pop, history, finished]
metadata:
  node_type: ledger
  created: 2026-11-26
---

# Finished: rulings and plan decisions applied {#root}

rel: part-of -> [[pop-finished]]

Rulings and plan decisions that were applied, moved whole from [[ledger-rulings]] and [[ledger-decisions]] (before 2026-11-26, from the POP). Append-only history, not state: nothing here decides what is next. Split out of [[pop-finished]] on 2026-11-26 (the user, 2026-11-26: "we need a similar organization applied to the pop-finished.md - its too cluttered. Put the \"finished\" docs in a finished folder"); each entry is unedited apart from its heading level. {#lead}

## Ruling finished: L206, the indexer stagger {#l206-finished-2026-11-24}

Merged `2d7e41f6` with registry row `8806d897` (bug-311), both reachable from master; shipped in
0.85.0 (`0a9896eb`, whose release notes name it); deployed with the six indexer plists
re-rendered (`de8f625e`). The row as it stood:

| L | date | source | ruling | applied to |
|---|---|---|---|---|
| L206 | 2026-11-24 | The user: "yes stagger the indexers" (after the 06:25Z overload: six launchd `rmx session ingest` jobs, `StartInterval` 600 each, overlapped 7-wide; bug-309 note) | **Small fix, one agent (L165), now; not held for bug-309's measurement.** The generated session-indexer plist (`session_launchctl.render_plist`) fires on a per-store offset inside the interval (`StartCalendarInterval` minutes, the offset a stable function of the store, spread so six stores do not share a minute), and `rmx session ingest` takes a user-level one-at-a-time lock: a run that finds another indexer running exits 0 with one counted line, never silently. `check()` reports an old `StartInterval` plist as drift; the fleet reinstall rides the next release (R0 if merged before its gate). Test through the CLI and the rendered plist. **Done, merged** (fix-stagger `2d7e41f6` + registry `8806d897`, bug-311: `sha256(label) % step` slot, moved forward past an installed store's minutes and kept once installed; `fcntl.flock` on `~/.refmatrix/session-indexer.lock`, a skipped run prints `skipped=1` with the holder; RED 13, lane 637 passed); rides release R0, whose full suite covers its `cli.py` importers; deploy re-renders the six indexer plists (`check()` reports the old `StartInterval` form as drift) | bug-309, bug-311; `src/refmatrix/session_launchctl.py` |
{#l206-finished-2026-11-24-table}
