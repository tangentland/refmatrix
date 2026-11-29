---
gmd: "0.1"
id: bsd-pass
title: "bsd-pass: one ch-bsd pass per large change, its severity levels and what each earns"
tags: [instruction-unit, skill, bsd-pass, ch-bsd, review]
metadata:
  node_type: skill
  version: 1.0.0
name: bsd-pass
description: "Run or act on a ch-bsd pass: one pass per large change, the severity table, what BULLSHIT, GATE, SKETCHY and MEH each earn, and the self-audit question named per BULLSHIT."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-bsd
  priority: 10
  census: [R140, R141]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-code-reviewer
---

# bsd-pass {#root}

The one home of the ch-bsd pass (census R140, R141): the severity table, the one-pass rules
and what each level earns. ch-bsd preloads it; `bsd-pass-gate` gives the lead
`#checklist-lead` at the first ch-bsd dispatch of a context. {#lead}

## Checklist for the lead {#checklist-lead}

Before dispatching ch-bsd:

1. **One pass per large change,** over the whole range, in its own clone, with named questions.
   A small change gets none.
2. **The brief names** the range (base and head sha), the spec, the builder's summary with its
   self-audit answers, and the builder's mutant logs to read as evidence.
3. **On the report:** only BULLSHIT and GATE hold the merge. BULLSHIT -> fold, then ONE
   confirm-lite by probe. GATE -> a killing test, seen failing on the mutant, or a lead ruling
   that names why none is possible; no new round. SKETCHY and MEH -> a bug row with an owner,
   folded only when it is a one-line fix in the same commit. No confirm pass after a fold unless
   the pass had a BULLSHIT: the lead reads the fold diff and GREEN's mutant logs.
4. **You may raise a severity, never lower it,** and record the consequence that decided.
5. **For each BULLSHIT** ch-bsd names the self-audit question that should have caught it, and
   for each BULLSHIT-level and GATE row the earlier knowledge that covered it, where the
   author could have met it, and the class of the miss; copy them into the row's `question`,
   `prior`, `reach` and `class` cells when you persist the report.

Then retry the call.

## Severity levels {#severity}

Severity follows CONSEQUENCE, never category. Rate by what the code at HEAD does.

| Level | The code at HEAD … | Action |
|-------|--------------------|--------|
| **BULLSHIT** | (1) breaks a real entry point (CLI, MCP tool, daemon op, hook); (2) silently loses or corrupts state, or skews a measurement the release relies on; (3) traps the user or holds the harness without a bound; (4) leaves a test or guard that cannot fail for the property it claims; (5) is dead (rule 1); (6) is a cheap fix (rule 10). Any breach of a CLAUDE.md CRITICAL rule is BULLSHIT. | Fold, then a confirm-lite by probe. |
| **GATE** | is correct today, but a mutation on the `src` change survives every test. | Merge needs a killing test, or a lead ruling that names why none is possible. |
| **SKETCHY** | works, but a gap needs written justification (heuristic quality, letter-vs-intent, a missing pin with no live consequence). | A bug row with an owner; folded only when it is a one-line fix in the same commit. Never holds the merge. |
| **MEH** | has a minor gap. | A bug row with an owner; folded only when it is a one-line fix in the same commit. Never holds the merge. |

Never rate DOWN because a gap is disclosed, documented, or fits the letter of a spec.
Disclosure is not wiring. When torn between two levels, state the consequence that decides it.

The category defaults in rules 3, 7 and 9 ("-> SKETCHY") are *starting points*: a finding is
raised to BULLSHIT whenever its consequence matches a BULLSHIT clause.

## One pass, for ch-bsd {#one-pass}

You review a large change once. The author answers the self-audit questions in its summary:
check those answers against reality first (re-run its "ran it for real" command, re-grep its
census). For each BULLSHIT name the self-audit question that should have caught it; the lead
copies it into the row's `question` cell. If none would have, say so and propose a new question
or a lint (name the mechanical rule). Only BULLSHIT earns a second round, and that round is one
confirm-lite: read the builder's mutant logs as evidence and re-run only the ones you doubt.
