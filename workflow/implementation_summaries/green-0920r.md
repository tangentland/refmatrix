---
gmd: "0.1"
id: green-0920r
title: "green-0920r GREEN summary: the rules leg (0920-B1, bug-564)"
tags: [implementation-summary, green, ch-bsd, mod, rules]
metadata:
  node_type: implementation-summary
  kind: "feature GREEN"
  created: 2026-12-06
---

# green-0920r GREEN summary {#root}

rel: implements -> [[agent-brief-green-0920r]]
rel: evidence-for -> [[bsd-0920-52846c49#b1]]
rel: related-to -> [[0920-red-notes]]

`kind: feature GREEN` (a major ch-bsd finding, L503). Branch `green-0920r`, base `b0c6b342`
(red-0920 `2e12b4f2` with master `33b60caa`). No test RED wrote was changed
(`git diff b0c6b342 -- mod/tests/rules.test.ts` only appends the final `describe`). {#lead}

## What changed {#changes}

| file | change |
|---|---|
| `mod/src/rules.ts` | `fire` returns `{decision, reason, context}`. A rules `context` answer is delivered, not said and dropped: the PreToolUse text is held from `tool.check` by `tool_use_id` (`hold`) and attached to that call's `tool.call` result (`attachContext`: the call's own `context` entries first, then pre, then post, each once); the PostToolUse text comes back from `rulesPost` and is attached after `next`. A busy daemon (`VerbBusyError`, so `NotConfirmed`; `TransportBusy`; `InFlight` (425 twice); a host 504 `DeadlineExceeded`, a `HostError`) takes the daemon-free path, `rmx verb run rmx_rules_fire` in the project (`fireFree` over `spawnVerb`); only when that fails too is the call allowed, `failures` + 1, one status, one line naming both errors. The held map is bounded: **cap 32**, oldest first, said once; a deny's context is not held (its call never reaches `tool.call`). The header comment now says what the code does. |
| `mod/src/index.ts` | the first `tool.call` hook takes the held text in a `finally` (dropped whatever `next` did), runs the post half and returns `attachContext(answer, [...pre, ...post])`; `resetRules()` beside `resetSidecar()`. |
| `mod/src/route.ts` | `spawnVerb` is exported (one word). |
| `src/refmatrix/cli/admin_cmds.py` | the `--mod-guard` help says what `rules` does (delivery through `tool.call`'s result, the daemon-free path on a busy daemon). |

The misleading texts of `#docs` that this leg owns (the `rules.ts` comment, the `--mod-guard` help)
are fixed; the merge-notes AC-7 line and the 24.6 GREEN summary's open 2 are not mine (not in my
files) and stay with the lead. {#docs}

## Census of sites {#census}

`rg -n "engineRead|spawnVerb|rmx_rules_fire" mod/src`: `fire` is the one site that asks
`rmx_rules_fire`, and both halves (`onToolCheck`, `rulesPost`) go through it, so the busy path and
the context return are one code path. Other `engineRead` callers (`context.ts` prompt scan, recall,
curator) are reads that open a store: D4's never-spawn-on-busy binds them and they are untouched. {#census-body}

## Tests {#tests}

RED's rules-leg tests, `claude plugin test mod` on `git archive b2f8fb57` (log
`g0920r-b.log` in the scratchpad): all 5 context tests and the 12 `rules under load (bug-564)`
tests pass (RED's E lines are in [[0920-red-notes#rules-table]]). At `b2f8fb57` the whole TS suite was 134 pass,
11 fail (10 of green-0920o's, the 8 `observe` path tests and the 2 `outbox across stores` tests, and
one older test, see `#changed`); at `86c92c24` it is 135 pass, 10 fail. Lane: `scripts/lane-local.sh` at `b2f8fb57`, log
`green-0920r-gates` (tests/test_mod_gates.py, tests/test_hooks.py): `2 failed, 151 passed`; both
failures are `test_mod_gates` running the same TS suite (the same 11), `assert 1 == 0`. {#tally}

Tests I added (rules.test.ts, `rules under load, beyond the pre half (A1)`), seen failing at
`4867f71e` (the tests, no fix; `claude plugin test mod` on its archive, log `g0920r-a.log`):

| test | E line at `4867f71e` | at `b2f8fb57` |
|---|---|---|
| a host 504 `DeadlineExceeded` takes the daemon-free path | `AssertionError: expected decision deny, received allow` | pass |
| the PostToolUse half takes the daemon-free path on a busy daemon and its context reaches the result | `AssertionError: expected 1 \`verb run rmx_rules_fire\` for the post half, received 0` | pass |
| the held pre-context is bounded (cap 32, oldest said once) | `AssertionError: expected 1 line about the dropped oldest, received 0` | pass |
| the post half with both paths failing is counted and said, the result is the call's own | passes at `4867f71e`: a regression guard (the base already counted and allowed) | pass |

## Tests changed by a ruling {#changed}

Ruling A2 (the lead, 2026-12-06), commit `86c92c24`: red-246's `rules > a held daemon, a verb error
and an abort each give next(e), failures + 1, a status and one line` got one line, `h.w.spawn = ()
=> ({ deny: ENOENT ... })` before its loop, because L503 (2) makes a busy daemon a failure only
when the daemon-free path fails too (its 422 case is unchanged). Old E line at `b2f8fb57`:
`AssertionError: expected rmx.health.failures 1, received 0`. New tally at `86c92c24`: the test
passes; the TS suite is 135 pass, 10 fail (`claude plugin test mod` on the archive, `g0920r-c.log`;
lane log `green-0920r-gates2`, `tests/test_mod_gates.py`: 2 failed, 15 passed, both the same
TS suite). The 10 are green-0920o's. red-0920's tests are untouched. {#changed-body}

## Self-audit {#self-audit}

- **SA-1 real:** the daemon-free entry run once in a throwaway project (`HOME` scrubbed, an
  empty `.refmatrix/`, no `REFMATRIX_ROOT`), with the stdin the mod sends:
  `echo '{"args":{"event":"PreToolUse","envelope":{...}}}' | python -m refmatrix.cli verb run rmx_rules_fire --session s-1 --json`
  -> `{"ok": true, "replayed": false, "result": {"context": null, "decision": null, "failures": ["the compiled table ... is missing (run \`rmx install-hooks --apply\`)"], "reason": null, "units": []}}`.
  It opens no store and answers with the body shape `spawnVerb` parses. The mod itself was run
  only under the test harness (no plugin install on this machine, by rule), so the host-side
  delivery of `context` through `tool.call` is the batch 5 row 7 probe's, not re-run here.
- **SA-10 power:** the table above (E lines at `4867f71e`); RED's own E lines are in its notes.
- **SA-8 handoff:** `#open`. {#sa}

## Open {#open}

1. The 24.6 merge notes' AC-7 line and GREEN open 2 ("as R6 allows") still read as `#docs` says;
   they are not in my files.
2. A busy-path spawn can add up to the verb's declared bound plus 5 s after the 9 s the daemon
   call already waited (`spawnVerb`'s own timeout); not measured on a slow daemon (bug-568's class).
