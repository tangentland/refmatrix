---
gmd: "0.1"
id: green-0920o
title: "green-0920o: the outbox keeps its store and saves with ifVersion; an edit whose observe never answered enqueues its input paths (0920-B2, bug-567)"
tags: [green, ch-bsd, mod, outbox]
metadata:
  node_type: summary
  kind: feature GREEN
  created: 2026-12-06
---

# green-0920o {#root}

rel: implements -> [[agent-brief-green-0920o]]
rel: implements -> [[0920-red-notes#outbox]]
rel: evidence-for -> [[bsd-0920-52846c49#b2]]

`kind: feature GREEN` (a major finding's GREEN). Branch `green-0920o`, base `29dd167e`, no `src/`
change, all in `mod/src/outbox.ts`, `mod/src/observe.ts` and one line in `mod/src/route.ts`. {#summary}

## What changed {#changed}

- **Store per entry (0920-B2).** `Entry.store` is `found.storeRoot`, set by `engineWrite`.
  `replay` sends only entries whose store is the session's (`mineOf`); another store's entries
  stay for a session of theirs. `count`, `S.outbox` and the `outbox:N` status line count this
  store's entries. An entry with no `store` (queued before this change) is read as the current
  store's, as it was sent before (`#open` 1).
- **`ifVersion` everywhere (A1 item 5).** One helper, `update($, change)`: a versioned read, `change`
  on the list, `store.set` with `ifVersion`, and a re-read and re-apply when `isSet` is false (16
  tries, then a loud error). `enqueue` and `replay`'s removal both use it; there is no other
  `store.set` of `outbox`.
- **The replay-versus-enqueue race, how it is closed.** `replay` reads a snapshot, sends it, then
  removes what it settled by KEY inside `update`, which re-reads the fresh list under the version
  check. An entry another session queued while the pass awaited the host is therefore kept (it is not
  in `done`) and is sent on the next tick; two replays of one store racing send the same key twice
  and the host settles it once (24.2 d10). Pinned only in part by the test of `#tests` row 4: its race lands during the send, before the re-read, so no test fails when replay's save drops `ifVersion` (confirm-0920 S2, bug-577; corrected by the lead).
- **bug-567 (A1 item 2).** `observe` now says whether the host answered (`answered`). An edit
  tool's `rmx_sync(enqueue)` takes the observe's `refs` when it answered, and the call's own
  `file_path` / `notebook_path` when it was queued or failed; it goes through `engineWrite`, so with
  no daemon it is an outbox entry, no direct `dirty.queue` write. A Read enqueues nothing.

## Tests {#tests}

Tallies from the lane gate `tests/test_mod_gates.py` at `d05f67d3` (log `green0920o-gates3`: 2 failed,
15 passed; its `claude plugin test mod` leg 126 pass, 18 fail of 144) and the per-test lines of
`claude plugin test mod` on a `git archive` of `d05f67d3` (scratchpad log `g0o-ts3.log`).

| test | result | how seen failing |
|---|---|---|
| `outbox across stores (0920-B2) > an entry queued under store A ... ticks` (RED) | FAIL at `d05f67d3`, see `#open` 2 | at base: `expected no rmx_focus_observe request from store B's session, received 1: ["tu-A"]`; with the test's last `fetches` read taken after the write (a scratch copy) it passes |
| `... > two sessions queuing at once lose no entry` (RED) | pass | at base `expected 4 queued entries, received ["tu-4"]` |
| `observe > <tool>: the observe busy ...` x4, `... the daemon absent and the spawn failing ...` x4, `a Read ...` (RED) | pass | base E lines in `0920-red-notes` |
| added: `a save that loses the version race re-reads and keeps the other session's entry` | pass | at base src: `expected both entries, received ["tu-mine"]` |
| added: `a replay's removal of what it sent keeps an entry queued while it sent` | pass | guard: it also passes at base src (the old re-read already kept it); it pins the property under the new `update` |
| added: `an entry recorded before entries carried a store is replayed by the current store` | pass | guard: also passes at base src; pins `#open` 1 |

The 17 other failures of the log are all `rules > ...` and `rules under load (bug-564) > ...`: the
rules leg (green-0920r). The 113 older tests, the 36 `outbox`, `clear`, `observe`, `health`
and `handshake` ones among them, pass. {#tally}

## Self-audit {#self-audit}

SA-1 real:     N/A: the mod runs only inside Claude Code's engine and no plugin may be installed on this machine; the entry points are driven by the harness (`engineWrite`, `h.toolCall`, `h.advance`) as the kit's `$` answers them.
SA-10 power:   `mod/tests/outbox.test.ts::a save that loses the version race ...` fails at base src with `AssertionError: expected both entries, received ["tu-mine"]`; the two guards are marked above as passing at base.
SA-8 handoff:  `#open` 1 (legacy entries) and 2 (RED's test) -> the lead, named below; nothing else deferred.

## Open {#open}

1. **Legacy entries.** An outbox entry from before this change has no store and is replayed by whichever
   store's session ticks first, as the old code did. It is a one-time exposure; the alternative (hold
   them forever) leaves entries nobody can send. The lead may rule otherwise.
2. **A RED test looks wrong, so the gate stays red on it.** `outbox across stores (0920-B2) > an entry
   queued under store A is never sent to store B, ...`, last `ids(sentB)` check: E line
   `AssertionError: B replays its own entry and none of A's` (`Expected: ["tu-B"]`, `Received: ["tu-B", "tu-B"]`).
   Both are tu-B to B's socket under one key: the first is B's own failed direct attempt (the harness
   records an `http.fetch` that is answered `missing`, and `b.w.phase` is `'replay'` since the first
   tick, so the test's read cannot tell it from the replay). The requirement (B sends B's entry only,
   none of A's) holds. The fix is in the test: take `fetches(b.w, VERB)` after `upAgain(b.w)` (a count
   before the tick, a slice after), which I checked in a scratch copy (the test then passes at `d05f67d3`).
   I did not edit it.
3. **A harness edit I did make** (`mod/tests/support.ts`, commit `6c75c340`): the stand-in `call` returned
   `a.value` for every op, so a versioned `$.store.get(key, { isVersioned: true })` answered the bare
   list and dropped `version`, where the engine's types say `{ value, version }`. No `ifVersion` could
   be read through it. The lead's call: keep it, or move it into RED's file.
4. The status line's `outbox:N` now counts this store's entries only; `outbox_max_entries` and the byte
   cap still bound the whole shared file, and a drop is loud as before.
