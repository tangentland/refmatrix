---
gmd: "0.1"
id: agent-brief-spec-1k
title: "Brief: spec-1k (ch-architect, Opus 5.5), POP row 1k: compaction gets the whole save-state (PreCompact bridge, an early save-state trigger)"
tags: [agent-brief, spec, compaction, save-state, hooks]
metadata:
  node_type: brief
  created: 2026-11-30
---

# spec-1k: compaction gets the whole save-state {#root}

rel: implements -> [[plan-of-plans#queue]]

You are spec-1k, `ch-architect` on Opus 5.5. Write ONE one-page feature spec (process v2: feature
level, the smallest mechanism that closes the gap) with its RED test list, for POP row 1k. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-spec-1k`, branch `spec-1k`, base master `b6f50392`. Write the
spec as `workflow/plans/task-1k-compaction-save-state.md` (GMD, `metadata.status: drafting`) and
commit it on the branch. No code, no tests run. Return your report as text.

## The rulings {#rulings}

- **L393** (the user: "the pre-compact should include everything in save-state"): the PreCompact hook
  runs every leg a hook can run. Today it runs `rmx save-state --precompact --no-sync --timeout 10`
  (checkpoint, promote, lint, the transcript's goal and agents in flight) and skips the memory bridge.
  Add the bridge.
- **L394** (Q161 = a): an early trigger. A hook reads the lead's token use from the transcript and,
  past 85% of the auto-compact point, injects ONE line telling the lead to run `/save-state` now (the
  model-only legs: memory files, the POP, `handoff.md`'s `#active-goal`). Once per crossing, never
  for a subagent. **No commit is driven by compaction** (the user: "we can skip commits driven by
  compaction. they are handled by the workflow and manually"): the line says so, and the save-state
  command text (`src/refmatrix/templates/commands/save-state.md`) says the triggered run skips step 1.
- Never a deploy from either path (L388). Hook config is generated (`hooks.py`), never hand-edited.

## Read first {#read}

`workflow/finished/plans/task-compaction-as-handoff.md` and its summary
`workflow/implementation_summaries/task-compaction-as-handoff.md` (L195, L200, L203: what PreCompact
and SessionStart(compact) do now); `src/refmatrix/cli/state_cmds.py` (`save_state`,
`_precompact_hook`); `src/refmatrix/handoff.py` (the compaction section, `precompact_instruction`,
`gate_status`); `src/refmatrix/hooks.py` (the PreCompact entry, `precompact_checkpoint`);
`src/refmatrix/hook_budget.py`; `workflow/measurements/instruction-probes.md` (P5: the compaction
events, `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`); `workflow/templates/task-spec.md`; the spec lessons on
`/Volumes/littlebig/refmatrix-1j/workflow/spec-lessons.md` (not merged yet).

## What the spec must settle {#settle}

1. **The token count and the auto-compact point**, from evidence, not assumption: which transcript
   fields give the context size (assistant `usage`), how the window size is known (the model, a
   `[1m]` suffix), where Claude Code compacts. If the point cannot be read, the spec names an R0 probe
   (a throwaway session with `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`, as P5 did) and its go / no-go bands.
2. **The event** that carries the trigger: compaction can land mid-turn with no user prompt, so say
   why UserPromptSubmit, PostToolUse or both; the once-per-crossing state; the hook_budget channel.
3. **The bridge inside PreCompact**: its cost on the real memory dir (~460 files, most unchanged:
   measure read-only on a copy) against the entry's 40 s and `--timeout 10`; what an overrun says.
4. The failure surface on a memory path: loud, counted, never silent (CLAUDE.md `#no-silent-failures`).

RED list: feature-level tests through the entry users call (the generated hook command on a real
envelope; `rmx install-hooks --check` parity); at least one uses an observed real input (a real
transcript's usage line). Name what other in-flight tasks touch (build-1j: skills and `lane-verify`;
build-1j4: the test files).

## Hard rules {#rules}

Read-only against every live store (lookups via
`/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
filesystem search from `/`; a measurement on a copy under the scratchpad, never the live store.

## Orient first {#orient}

A memory recall on "compaction handoff precompact"; a context lookup on `_precompact_hook` and
`precompact_instruction`; a bug-registry search for bug-307, bug-308 and the `memory-session`
family; name what you found.

## Report {#report}

Time box 60 minutes. Report the branch head, the spec path, the decisions it took and any question
that needs the user (with your recommendation).

## Dispatch {#dispatch}

Dispatched 2026-11-30 by the lead (`ch-architect`, `model: opus`).

## Amendments {#amendments}

1. **L395** (sent ~14:20 PST): the spec also covers the recall side. SessionStart on `compact`, `clear` and `resume` delivers the whole recall-state in the pulled handoff file: the legs L395 lists. Today `compact` misses the session-start memory recall, the bridge catch-up and focus context (their matchers are `startup|resume|clear` and `resume`); `resume` misses the handoff file; the file has no hub status, no `handoff.md` `#active-goal` block and no per-agent class. Settle in the spec: the byte budget (the file is Read, so the 9,000 B cap is the pointer's, not the file's), which existing SessionStart entries fold into the one pull, and after `compact` continue vs after `clear` / `resume` wait. Title and path stay; the spec's scope widens.
2. (sent ~14:23 PST, after its first report, head `47db8828`): cover amendment 1 (L395) now, with RED tests incl. a real `source=resume` envelope; finish the cut-off report (RED list, risks, user questions); name the two rules checks that failed after its commit. Time box 40 minutes.
