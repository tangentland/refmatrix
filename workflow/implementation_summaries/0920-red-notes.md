---
gmd: "0.1"
id: 0920-red-notes
title: "0920 RED notes: B1 + bug-564, B2 + bug-567, B3: the tests and the E line each fails on"
tags: [red, ch-bsd, mod, rules, outbox, scan-prompt]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
---

# 0920 RED notes {#root}

rel: implements -> [[agent-brief-red-0920]]
rel: evidence-for -> [[bsd-0920-52846c49#b1]]
rel: evidence-for -> [[bsd-0920-52846c49#b2]]
rel: evidence-for -> [[bsd-0920-52846c49#b3]]
rel: related-to -> [[bsd-pattern-test-sized-below-its-property]]
rel: related-to -> [[bsd-pattern-busy-is-not-absent]]

Branch `red-0920`, base `a8325fe4` (master with L503). No `src/` and no `mod/src/` code. Files:
`mod/tests/rules.test.ts` (B1, bug-564), `mod/tests/outbox.test.ts` (B2),
`mod/tests/observe.test.ts` (bug-567), `tests/test_scan_prompt_block_order.py` (B3).
`kind: red` (a major finding's RED; the GREENs are green-0920r (the rules leg) and green-0920o
(the outbox); B3 needs none). {#summary}

## Orient {#orient}

- Memory recall on the mod's rules leg, the outbox and the overflow line: nothing specific (three
  process-feedback memories only).
- PATTERN `test-sized-below-its-property`: its class fix is "plant the named mutant and see the
  test fail before merge, the E line in the summary". B3 follows it (M7 below).
- PATTERN `busy-is-not-absent`: bug-564 is its sibling on the mod path: a busy answer was read as
  "allow". bug-564's registry row says "the busy path runs the daemon-free verb, 24.5 d5's spawn
  path", which is how the tests read L503 (2) (issue 1).
- Registry: bug-564 and bug-567 are open, with 0920-B1 and 0920-B2. bug-557 (the harness's
  unset-key read) is the only earlier outbox test-double row; the shared-store fixture below
  uses the same `store.get` answer.
{#orient-body}

## Commits {#commits}

| sha | what |
|---|---|
| `627eaf8b` | B3's test (first fixture; its own sanity assertion failed: 12 ids = 499 B) |
| `a4efaf28` | B3's fixture ids 65 B |
| `bfa24149` | B1, bug-564, B2, bug-567 tests |

## Tests, E lines, GREEN {#tests}

TS tests run at `bfa24149` through `claude plugin test mod` on a `git archive` of the commit
(log `red0920-ts-head.log`: 114 pass, 27 fail, 141 tests; the 113 older tests still pass) and,
as the gate, `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` on
the lane (log `red0920-head`: it fails with `AssertionError: claude plugin test mod: exit 1`).
Every "predicted" E line is the first assertion line the test prints.

### Rules leg (green-0920r) {#rules-leg}

| test (file `mod/tests/rules.test.ts`) | E line at `bfa24149` |
|---|---|
| `rules > a PreToolUse answer with context reaches the same call's tool.call result as context entries` | `AssertionError: expected \`CTX-PRE\` in tool.call's result context, received undefined` |
| `rules > a PostToolUse answer with context ...` | `AssertionError: expected \`CTX-POST\` in tool.call's result context, received undefined` |
| `rules > both halves with context ...` | `AssertionError: expected \`CTX-PRE\` in tool.call's result context, received undefined` |
| `rules > an answer beside the call's own context with context ...` | `AssertionError: expected \`CTX-PRE\` in tool.call's result context, received ["ENGINE-CTX"]` |
| `rules > a PreToolUse context answer is attached to its own call only, by tool_use_id` | `AssertionError: expected CTX-FOR-C1 in the result of toolu_c1, received {"result":"mine"}` |
| `rules under load (bug-564) > <busy>: a deny unit still denies and an ask unit still asks, from the daemon-free path` (x4: VerbBusyError, NotConfirmed (the 9 s deadline of a write verb), TransportBusy (engine abort), 425 InFlight twice) | `AssertionError: deny: expected decision deny, received allow` |
| `rules under load (bug-564) > <busy>: a pass from the daemon-free path is next's verdict, not a failure` (x4) | `AssertionError: the daemon-free path answered: nothing failed` (Expected: 0, Received: 1) |
| `rules under load (bug-564) > <busy>: the call is allowed only when the daemon-free path fails too, counted and said` (x4) | `AssertionError: the daemon-free path was not tried before allowing` (Expected: 1, Received: 0) |

{#rules-table}

What they pin (L503 (1), (2)): the `context` text of a PreToolUse answer is held from
`tool.check` by `tool_use_id` and appears in the `context` array of that call's `tool.call`
result (and not another call's, and once); the PostToolUse text is added after `next`; the
call's own result keys and its own `context` entries stay. On a busy, deadline or 425 answer the
mod runs `[rmx_bin, 'verb', 'run', 'rmx_rules_fire', ...]` with `cwd` the project and
`stdin = {args: {event, envelope}}`, and returns its deny or ask; a pass from it is `next`'s
verdict with `failures` unchanged; only when that spawn fails too is the call allowed, with
`failures` + 1, one transcript line naming rules and the status line.

### Outbox (green-0920o) {#outbox}

| test | E line at `bfa24149` |
|---|---|
| `mod/tests/outbox.test.ts` `outbox across stores (0920-B2) > an entry queued under store A is never sent to store B, and is sent when A's session ticks` | `AssertionError: expected no rmx_focus_observe request from store B's session, received 1: ["tu-A"]` |
| `outbox across stores (0920-B2) > two sessions queuing at once lose no entry` | `AssertionError: expected 4 queued entries, received ["tu-4"]` |
| `mod/tests/observe.test.ts` `observe > <tool>: the observe busy, the path is still sent to rmx_sync(enqueue)` (x4: Edit, Write, MultiEdit, NotebookEdit) | `AssertionError: Edit: expected an rmx_sync request for /w/proj/src/edit.py, received 0` |
| `observe > <tool>: the daemon absent and the spawn failing, the path waits in the outbox and is replayed` (x4) | `AssertionError: Edit: expected an rmx_sync entry in the outbox, received verbs ["rmx_focus_observe","rmx_focus_observe"]` |
| `observe > a Read whose observe was queued enqueues no path` | passes at base by design (a guard against GREEN enqueueing every tool's path) |

{#outbox-table}

What they pin (L503 (3)): the store-switch test runs three sessions over one `$.store` (the
harness shares `store`, `storeVersions` and the version counter between worlds): A queues
`tu-A`; B (project `/w/other`, its own socket) handshakes and ticks twice and makes no
`rmx_focus_observe` request while A's entry stays queued; B's own queued write replays to B's
socket alone; A's next session replays `tu-A` once, to A's socket, under its recorded session
`s-a1`, and the outbox empties. The two-sessions test queues four writes at once from two
sessions and requires all four, and every `outbox` `store.set` to carry `ifVersion`. For
bug-567 an edit's path comes from the call's own input (`file_path`, `notebook_path`) when the
observe was queued, and goes to `rmx_sync` `{action: 'enqueue', files: [path]}` through the same
`engineWrite`, so it queues in the outbox when nothing is reachable and replays once.

### B3 (no GREEN) {#b3}

`tests/test_scan_prompt_block_order.py::test_the_overflow_line_holds_its_cap_when_the_cut_ids_overflow_it`
(x3 caps: 300, 450, 600; fixture `store_long_ids`: 40 memories with 65-byte ids). The test
asserts, besides the fixture's own sanity check (the cut ids are longer together than the
cap), that the line is at most 512 B with its newline, ends ` …`, `N` counts every cut row, and
the named ids are a proper rank-order prefix of the cut.

| ref | result | log |
|---|---|---|
| `bfa24149` (HEAD) | 3 passed | `red0920-head` |
| `09181ae3` (branch `red-0920-m7`: `bfa24149` + cherry-pick of `1b998a4f`, mutant M7, never merged) | 3 failed | `red0920-b3-m7` |

E line at M7 (all three caps): `AssertionError: the overflow line is 809 B, over its 512 B cap`
(`assert 809 <= 512`). The first fixture (`627eaf8b`, ids 40 B) failed its own sanity check at
HEAD with `the 12 cut ids are 499 B together, they fit the 512 B cap`: 12 short ids fit one
line, which is exactly why no earlier fixture could bind the cap.

## Issues {#issues}

1. **L503 (2)'s "daemon-free path in the project" is read as `rmx verb run rmx_rules_fire`**
   (the mod's existing spawn path, `spawnVerb`, same host handler, `--json` body), because
   bug-564's row says so and `rmx rules fire --event` takes hook stdin and prints the hook's
   JSON, not the host body. The tests fix the argv's first four items and `cwd`. A GREEN that
   prefers `rules fire` must tell the lead; the tests would change.
2. **L503 (3)'s "enqueued for sync with no daemon"**: the tests accept any delivery through the
   `rmx_sync` verb (direct when the daemon answers, the outbox otherwise). They do not pin a
   direct write of `dirty.queue` by the mod (it has no such file op today).
3. **A host-side 504 `DeadlineExceeded`** has no mod error class (`ERROR_BY_TYPE` lacks it: it
   becomes `HostError`). `rmx_rules_fire` is a write verb, so its deadline is `NotConfirmed`
   (`verbs_host.map_for`); the busy table pins that one. Whether a `HostError` should also take the
   daemon-free path is open for GREEN and the lead; no test pins it.
4. **The PostToolUse half under load** (bug-564) is not pinned: the tests pin the pre half, the
   only half that can deny or ask. A post-half busy answer today is a counted failure and
   delivers no context.
5. **Replay vs enqueue race**: `replay`'s load-filter-save window has no deterministic test
   (the harness has no gate on `store.get`); only the enqueue-vs-enqueue race is pinned. GREEN's
   `ifVersion` on `replay`'s save is required by L503 (3) but unseen.
6. **Held context for a call that never reaches `tool.call`** (a denied call): the tests do not
   say when the held text is dropped; GREEN should bound the held map.
7. The harness has no `test.each`; the parametrized tests are loops that generate named tests.
