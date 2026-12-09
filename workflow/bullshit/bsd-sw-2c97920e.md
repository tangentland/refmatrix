---
gmd: "0.1"
id: bsd-sw-2c97920e
title: "ch-bsd changeset review of chg-sw (L448, L600) a51d7592..2c97920e: every switch pauses its block on the hook and the mod; no BULLSHIT; 2 SKETCHY, 1 MEH"
tags: [ch-bsd, report, changeset-review, switches, L600, bsd-pass]
metadata:
  node_type: report
  created: 2026-12-08
---

# bsd-350 A1: changeset review of chg-sw, a51d7592..2c97920e {#root}

rel: implements -> [[agent-brief-bsd-350#amendments]]
rel: related-to -> [[ledger-rulings#rulings]] {row=L600}

Written 2026-12-08T03:47-0800 by bsd-350 (`ch-bsd`), under brief A1. The changeset is chg-sw
`e60b06d0` (code), `c74a3cbf` (tests) and two summary commits; the code at `2c97920e` equals
`c74a3cbf`, where chg-sw's run `chg-sw-2` passed 57 of 57 in `tests/test_scan_prompt_dedup.py`, so
the head was not re-run. Two lane runs, both on mutants. {#lead}

**Verdict: GO once S1's text lands. No BULLSHIT.** S2 and M1 are bug rows. {#verdict-lead}

## Answers {#answers}

1. **Every path is paused, and the mod has no bypass.** There are four gates, all on
   `switches.paused_push`:
   - scan-prompt: `verbs.scan_prompt` (shell hook and mod);
   - prompt recall, shell hook: `cli/memory_cmds._memory_recall_impl` (`--stdin-json` under
     invocation `hook`);
   - prompt recall, mod: `verbs.memory_recall` (`trigger="prompt"` under a UserPromptSubmit
     caller, invocation `hook` or `mod`);
   - the curator line: `verbs.curator(status)` (any hook or mod call).

   The two recall gates are disjoint. The CLI passes no `trigger` to the verb, so the shell hook
   is paused only by the CLI's gate and the mod only by the verb's. Census of `mod/src/`:
   - `onPromptSubmit` (`context.ts`) calls only `rmx_focus_observe` (input capture) and the three
     gated verbs.
   - `session.start` runs the handshake only; SessionStart's curator line is the shell entry
     (`rmx curator status` under invocation `hook`, gated).
   - `rules.ts` adds context at tool time, not at the prompt.
   - `wake.ts` submits through `prompt.submit`, so its turn passes the same gates.

   The generated config has one prompt-recall form (`--stdin-json`) and no user-level recall or
   curator hook. {#a-paths}
2. **The tests can fail for their stated reasons, with one exception.**
   - Mutant `bsd-sw-mut-cli` (`7d8ae45e`, the CLI recall gate removed): 4 failed, 53 passed.
     `test_a_switch_pauses_only_its_own_block[prompt-recall-store|global]` fail with "left the
     hooks saying {... 'prompt-recall': True ...}"; the unreadable-marker case fails for both
     scopes. Killed.
   - Other gates, read: without the verb gate the mod's `mode` is never `paused`, so `_mod_push`
     fails; without the curator gate the line is printed while off; gating every `status` call
     fails `explicit()`.
   - Mutant `bsd-sw-mut-said` (`852845ce`, the paused curator call marks the line as said)
     survives: 57 passed (S2). {#a-power}
3. **A paused recall writes nothing, and only code comments say so.** The CLI path returns before
   it reads the query, with the query-log row suppressed. The verb path returns before events,
   the capture and the hold-out. Input capture is untouched: it is a separate shell entry
   (`rmx focus hook --event input`), and the mod observes the input before any verb runs. That
   no query row, event or capture is written is said in the code comments, the CLI docstring
   and the summary, not in the lines `rmx switch NAME` prints (S1). {#a-silent}
4. **`--drain` is never gated, and an explicit command is never paused.**
   - The curator gate is skipped when `drains` is set, and `drain` is its own action outside
     the gated branch. No generated hook drains.
   - An agent's or operator's `rmx curator status` is no hook call: no caller `hook_event`, and
     invocation `agent` or `interactive`.
   - The mod's MCP tool call has invocation `mod` with no `hook_event`.
   - An explicit `rmx memory recall` takes no `--stdin-json` and passes no `trigger="prompt"`
     under a push caller.
   - The test's `explicit()` asserts all three while paused. {#a-explicit}

## Findings {#findings}

### S1. SKETCHY (docs: text before the merge): the switch's text omits that a paused push writes nothing {#s1}

**File:** `src/refmatrix/switches.py` (`SWITCH_LINES`, `pauses-prompt-recall` and
`pauses-curator`; scan-prompt's line has the same gap since L423).

**What:** while paused, a hook's prompt recall (and scan-prompt) leaves no query.log row, recall
event or injection capture. A curator line on hold leaves the queue in place and marks nothing
as said. The lines `rmx switch NAME` prints name the block and the explicit command that still
answers, but not that the telemetry goes quiet. The user will turn both switches off globally
after the deploy (L600), so recall telemetry goes dark for weeks. A reader of query.log, the
recall events or the 31.5 capture then sees a gap with nothing in those logs to explain it,
only the flip log.

**Fix:** one clause in each pauses line (scan-prompt's too): "a paused push writes no query.log
row, event or capture; the flip log dates the gap".
**Recorded mechanism:** NO.

### S2. SKETCHY: "the paused curator line is not marked said" has no test that can fail {#s2}

**File:** `src/refmatrix/verbs.py` (`curator`, the paused branch returns before
`_curator_hook_session`'s said-marking); `tests/test_scan_prompt_dedup.py`
(`test_a_switch_pauses_only_its_own_block`).

**What:** the code and the summary claim a paused call does not mark the line as said, so the
line is said again once the switch is on. Every `hooks_say()` and `_mod_push` call opens a new
session, so the dedupe after the switch comes back on is never exercised in the same session.
Mutant `852845ce` marks the line as said while paused, and the file passes 57 of 57
(`workflow/review-output/bsd-sw-mut-said.log`). The code is right today.

**Fix:** one case where the session that got a paused call asks again after `on` and gets the
line.
**Recorded mechanism:** NO.

### M1. MEH: the mod-path recall assertion reads a field the mod never reads {#m1}

`_mod_push` judges recall by `rec.get("mode") != "paused"`, while `context.ts` injects `text`.
The on-control is true whatever the recall returns (its docstring defers to the hook control).
Assert `text == ""` when paused, which is what the mod would inject.

## Seen outside the changeset {#seen-outside}

- `tests/test_verb_parity.py::test_ac4_the_generated_mod_surface_has_no_parity_problem` fails on
  master. I reproduced it at `447e219d`: `modgen.parity_problems()` gives
  "mod/src/generated/prefilter.ts: differs from a fresh render". There is no registry row and no
  strict xfail (CLAUDE.md `#test-discipline` rule 8). chg-sw named it as open item 1 instead of
  asking for an id. It is 0930-CF1's class (generated config out of step with its generator).
  It needs a row from the lead.

## Carried over {#carried-over}

Not a range pass: no `OPEN.md` row's code is in this changeset (`switches.py`, `verbs.py`'s
three gates, the two CLI files).

## For the lead to persist {#for-the-lead-to-persist}

- Bug rows: S2, M1, and the master parity failure above.
- Text before the merge: S1.

## Verdict {#verdict}

3 findings (0 BULLSHIT, 0 GATE, 2 SKETCHY, 1 MEH). GO once S1's text lands.
