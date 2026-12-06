---
gmd: "0.1"
id: agent-brief-green-0920o
title: "Brief: green-0920o (ch-builder, Sonnet): GREEN for the outbox: 0920-B2 with bug-567 (make red-0920's tests pass)"
tags: [agent-brief, green, ch-bsd-finding, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-0920o: GREEN for the outbox: 0920-B2 with bug-567 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0920o, `ch-builder` in the **GREEN** role for a **major ch-bsd finding** (L503): make
red-0920's tests for the outbox: 0920-B2 with bug-567 pass. **Never change a test RED wrote**; a test you think is wrong goes
to the lead with its E line and the requirement. You own `mod/src/outbox.ts`, `mod/src/observe.ts`, and what they call in `route.ts` / `session.ts` for this release; the other
GREEN owns the other leg, so stay in your files. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0920o`, branch `green-0920o`: red-0920's tests with
  master merged; the dispatch names the sha. Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the report `workflow/bullshit/bsd-0920-52846c49.md` (its section for your finding,
  and `#docs`); L503 in `workflow/ledgers/rulings.md` (the lead's design rulings); RED's notes
  `workflow/implementation_summaries/0920-red-notes.md` (your rows); 24.5's spec `#decisions`
  and 24.6's `#r6`; `eval/mod_probe/batch5/`; `mod/tests/support.ts`.
- **Build:** each outbox entry keeps its store and `replay` sends only the current store's entries (an entry of another store waits for a session of that store); every load / modify / save of the outbox uses `ifVersion` and retries on a conflict, losing no entry; an edit whose observe was queued is enqueued for sync with no daemon (its paths from the call itself), so no edited path is lost. Nothing else.
- **Run:** RED's tests for your leg and the tests of every file you touch, at your committed sha,
  on the local lane (`scripts/lane-local.sh`), in the foreground (Bash timeout 600000). The TS
  tests run through `tests/test_mod_gates.py`, and their per-test lines with `claude plugin
  test mod` on a `git archive` of the committed sha in the scratchpad (bug-559). No test run on
  an uncommitted tree. Tallies from the log's verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-0920o.md` (what changed, each
  RED test with its tally, the self-audit answers, `#open`). Report as text, and send it to the
  lead with SendMessage.
- **Hard rules:** read-only against every live store; no plugin install or settings edit on this
  machine; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from
  `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on the mod's outbox and the plugin store; context lookups on your files;
  a registry search on the `daemon-concurrency` and `silent-failure` families; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=350 commits=16 lane_runs=6 active_min=120

## Amendments {#amendments}

**A1 (the lead, 2026-12-06), red-0920's issues (`0920-red-notes.md`):** (2) an edit whose observe was queued reaches the store through the `rmx_sync` verb, directly or through the outbox, as RED pinned; no direct `dirty.queue` write. (5) every load / modify / save of the outbox, replay's included, uses `ifVersion` and retries; the replay-versus-enqueue race stays unpinned (the kit has no gate on `store.get`): say how your code closes it in your summary. Issue 7 needs nothing.
