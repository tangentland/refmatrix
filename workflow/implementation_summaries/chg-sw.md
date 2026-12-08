---
gmd: "0.1"
id: impl-chg-sw
title: "chg-sw: pause switches for prompt recall and the curator line (L600)"
tags: [implementation-summary, change, hooks, switches, generated-config]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-08
---

# chg-sw: prompt-recall and curator switches {#root}

rel: implements -> [[agent-brief-chg-sw]]

`kind: change` (L600, L413-L415). Agent `chg-sw` (ch-builder), clone
`/Volumes/littlebig/refmatrix-chg-sw`, branch `chg-sw`, base `a51d7592`. One agent, no red run. {#lead}

## Orient {#orient}

- **Memory recall** (scan-prompt switch, hook generation, mod prompt push): nothing specific to
  the switch; hits were scan-prompt ranking and recall-hook noise memories.
- **Lookups:** `switches.SWITCHES` and its one consumer (`verbs.scan_prompt`'s push gate); the
  UserPromptSubmit entries (`hooks.py` scan_cmd with the curator line, the
  `memory recall --stdin-json --pack` entry) and the SessionStart curator line; the mod's
  `onPromptSubmit` (`mod/src/context.ts`), which calls the verbs `rmx_scan_prompt`,
  `rmx_memory_recall(trigger="prompt")` and `rmx_curator(status)` under a UserPromptSubmit
  caller.
- **Registry by mechanism** (`generated-config`, config ahead of the runtime): 0930-CF1's
  class. A switch checked only in hook text would miss the mod's push, so every gate sits in
  the command or verb both transports run.

## The change {#change}

- `switches.py`: rows `prompt-recall` and `curator` in `SWITCHES`, their `pauses-*` lines in
  `SWITCH_LINES`, and ONE gate, `paused_push(root, name) -> (paused, warnings)`, which also
  says an unreadable marker where the hook keeps it (the code `verbs.scan_prompt` held, moved).
  Markers, flip log, hook-reports log and status are the existing ones.
- Sites (the census: every path that renders one of the three blocks for a hook or the mod):
  - scan-prompt: `verbs.scan_prompt` (CLI hook and mod), now through `paused_push`.
  - prompt recall: the CLI's hook form (`cli/memory_cmds._memory_recall_impl`, `--stdin-json`
    under invocation `hook`, checked before the store probe) and the verb's push
    (`verbs.memory_recall`, `trigger="prompt"` under a UserPromptSubmit caller, invocation
    `hook`/`mod`). Paused: nothing printed, no query.log row, no events, no capture record.
    SessionStart recall is not prompt recall and is untouched.
  - curator line: `verbs.curator(status)`, the one render the CLI and the mod share, gated on
    `_curator_hook_call()` (a caller with a hook event, or invocation `hook`); `--drain` is never
    gated. Paused: `text` empty, `paused: true`, the queue kept and the line not marked said.
    It pauses every hook and mod curator line, at SessionStart and UserPromptSubmit alike (the
    lead's ruling on option (a): the user asked for the curator line paused, with no event
    limit; no hook-text change or regen). Its status line says so.
- An explicit `rmx scan-prompt`, `rmx memory recall` or `rmx curator status` still answers.
  Input capture is untouched. No hook text, verb schema or CLI symbol changed.

## Tests {#tests}

In `tests/test_scan_prompt_dedup.py`, one test per behaviour, parametrized over the three
names and both scopes:

- `test_a_switch_pauses_only_its_own_block[name-scope]` (replaces the scan-prompt-only test):
  through `rmx switch` and the generated entries (UserPromptSubmit scan, recall and the
  SessionStart curator line) and the mod's push (the three verbs in-process under the mod
  host's caller; the TypeScript `onPromptSubmit` itself is not reached, no harness runs the mod
  against a Python store). Off pauses only its own block on both paths, writes nothing for
  scan and recall, the explicit command answers, on restores every block.
- `test_an_unreadable_switch_marker_is_reported_where_the_hook_keeps_it[name-scope]`.
- `test_every_switch_hint_works`: cases for the two new `pauses-*` classes (the route each
  line names is run while paused).

Lane runs (mini):

- `chg-sw-1` at `e60b06d0`, `test_scan_prompt_dedup.py` + `test_verb_parity.py`:
  9 failed, 240 passed. Eight were the new tests' own defects (repeated mod session ids met
  bug-476's dedupe; a `curator-queue: 1` match while the module store's spool grows), fixed in
  `c74a3cbf`. One, `test_verb_parity.py::test_ac4_the_generated_mod_surface_has_no_parity_problem`
  (E `mod/src/generated/prefilter.ts: differs from a fresh render`), fails identically at
  master `a51d7592` (`modgen.parity_problems()` run there): not this change.
- `chg-sw-2` at `c74a3cbf`, `test_scan_prompt_dedup.py`: 57 passed.

`rmx install-hooks --check` with the clone's dev code under a throwaway HOME prints exactly
what master `a51d7592` prints (diffed): the generator's output is unchanged.

## A1: bsd-350's findings folded {#a1}

On bsd-350's review (`bsd-sw-2c97920e`: GO once S1 lands, 0 BULLSHIT), after merging master
`3639ff84` (bug-679's prefilter fix):

- **S1:** each pauses line `rmx switch NAME` prints (scan-prompt's too) says a paused push
  writes no query.log row, event or capture (the curator's also: keeps the queue, does not mark
  the line said).
- **S2:** `test_a_paused_curator_line_is_said_once_the_switch_is_on`: one session's hook call
  while `curator` is off prints nothing, and the same session's call once it is on prints the
  line. bsd-350's mutant `852845ce` (marks the line said while paused) is its target.
  The mutant, put on scratch commit `5d1bb894` over `044ffbc3` with `git commit-tree`, fails it
  on the mini (log `chg-sw-mut-s2`, 1 failed, exit 1): E `AssertionError: bsd-350 S2: the line
  paused in session sess-s2-said was marked said, so the same session's hook printed '' once
  the switch was on` (recorded by the lead: the lane limit stopped chg-sw's edit).
- **M1:** the mod-path check asserts the paused block's pushed text is `""` (recall included);
  recall's on-control stays "mode is not paused".
- **Lane `chg-sw-3`** at `044ffbc3` (`tests/test_scan_prompt_dedup.py`, `tests/test_verb_parity.py`):
  250 passed, exit 0 (the lead's read of the log).

rel: amends -> [[agent-brief-chg-sw#amendments]]

## Self-audit {#self-audit}

```
SA-1 real:     dev code, throwaway store /tmp/csw.ugqV, RMX_HOME=/tmp/csw.ugqV/h/.refmatrix:
               `rmx curator status` as hook and agent -> both print "curator-queue: 1 ...";
               `rmx switch curator off --global`; status -> "curator OFF (rule: global-marker)"
               + dated flip; as hook -> nothing; as agent -> "curator-queue: 1 ...".
               `rmx switch prompt-recall off`; `rmx memory recall --stdin-json --pack` as hook
               -> no output, exit 0, no query.log written.
SA-10 power:   N/A, kind: change (L413-L415): no red run. The switch test's paused-block
               assertions are on the mod push and both hook paths, each with an on-control
               in the same test.
SA-8 handoff:  the curator switch's SessionStart scope -> ruled by the lead: (a), both events;
               prefilter.ts parity drift at master -> open item 1 (no registry row found).
```

## Open items {#open}

1. `test_ac4_the_generated_mod_surface_has_no_parity_problem` fails at master `a51d7592`
   (`prefilter.ts` differs from a fresh render); no `workflow/bug_registry.md` row names it.
2. The lead flips `prompt-recall` and `curator` off globally after the deploy (L600); no live
   marker was touched.
