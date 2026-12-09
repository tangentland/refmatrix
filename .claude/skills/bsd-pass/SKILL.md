---
gmd: "0.1"
id: bsd-pass
title: "bsd-pass: when ch-bsd runs, its severity levels, repeated breaches, patterns and misleading documentation, and what each earns"
tags: [instruction-unit, skill, bsd-pass, ch-bsd, review]
metadata:
  node_type: skill
  version: 5.0.0
  installed_from: "0.93.2+2c2599b5c76a"
name: bsd-pass
description: "Run or act on a ch-bsd pass: at a release, a plan's completion and a shared-code feature's merge; each iteration narrows; a BULLSHIT is fixed by one agent, the area's owner, and confirmed when the fix changes shared code; code rated by consequence; a repeated instruction breach is BULLSHIT; an independent recurrence raises one level; misleading docs fixed before the release; a MEH stays in its report; what each level earns."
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

The one home of the ch-bsd pass (census R140, R141): when it runs, the severity table, repeated
breaches, patterns and misleading documentation, and what each level earns. ch-bsd preloads it;
`bsd-pass-gate` gives the lead `#checklist-lead` at the first ch-bsd dispatch of a context.
{#lead}

## Checklist for the lead {#checklist-lead}

Before dispatching ch-bsd:

1. **When:** on finished work whose tests are clean: at a **release** (its range, before the
   cut: the user's go / no-go reads the findings, then the cut and the full suite), at a
   **plan's completion** (its range, once its features merged), and when a feature that
   changes shared code (daemon, store, hooks, mod) merges, over its commits. Never on
   a spec. Other work merges on clean tests and the lead's read; any other pass only when the
   user asks.
2. **The brief names** the range (base and head sha), the specs of the range's features, the
   builders' summaries with their self-audit answers, and what to check against: the project's
   instructions ([[#repeats]]), the impressions and PATTERN files, and the registry's recurring
   rows ([[#patterns]]).
3. **On the report, each iteration narrows:** only BULLSHIT holds the merge or release.
   BULLSHIT → fixed before it by one agent, the area's owner, its test from the probe and seen
   failing (L610; a repeat's fix adds an enforcing mechanism); pass 2 probes a fix that changes
   shared code ([[#confirm]]), the lead reads any other; a BULLSHIT left after pass 2 goes to
   the user. A class fix is its own task, before the next release ([[#patterns]]). Misleading
   documentation → its text fixed before the merge or release ([[#docs]]). SKETCHY → a bug row
   with an owner; MEH stays in the report, a row only at a second sighting. One builder owns
   each code area for a release: a fix in an area goes to its owner, never to whoever is free.
4. **You may raise a severity, never lower it,** and record the reason that decided.
5. **For each BULLSHIT** ch-bsd names the self-audit question that should have caught it, the
   earlier knowledge that covered it, where the author could have met it, and the miss's class;
   copy them into the row's `question`, `prior`, `reach` and `class` cells.

Then retry the call.

## Severity levels {#severity}

Code is rated by its CONSEQUENCE on shipped behaviour, never by category or a pattern match
alone. Only an instruction is rated otherwise: a repeated breach is BULLSHIT whatever its
consequence ([[#repeats]]). An independent recurrence raises a code finding one level
([[#patterns]]). Misleading documentation sits on the border ([[#docs]]).

| Level | The code, the documents or the change at HEAD … | Action |
|-------|-------------------------------------------------|--------|
| **BULLSHIT** | (1) breaks a real entry point (CLI, MCP tool, daemon op, hook); (2) silently loses or corrupts state, or skews a measurement the release relies on; (3) traps the user or holds the harness without a bound; (4) holds documentation that has already led someone astray ([[#docs]]). **Or**, whatever the consequence: (5) breaches a project instruction that was breached before ([[#repeats]]). **Or** (6) a SKETCHY finding raised one level by an independent recurrence ([[#patterns]]). | Holds the merge or release. Fixed before it, by one agent, the area's owner (L610): (5) by an enforcing mechanism; (6) at its site. One confirm by probe when the fix changes shared code ([[#confirm]]). |
| **SKETCHY** | works on shipped behaviour, but leaves a gap: documentation that would lead the next reader astray ([[#docs]]); a test or guard that cannot fail for the property it claims; dead, stubbed or unwired code; a cheap fix that moves the symptom; a first breach of a project instruction; a stale or unanchored deferral; heuristic quality; letter versus intent; a missing pin with no live consequence. | Misleading documentation: text fixed before the merge or release. The rest: a bug row with an owner, folded only if a one-line fix in the same commit; never holds the merge. |
| **MEH** | has a minor gap. | Stays in the report (L610); a bug row only at a second sighting, which raises it to SKETCHY ([[#patterns]]). Never holds the merge. |

Report every finding at the level it earns, ranked by severity then consequence; never soften,
merge away or leave one out to spare the author, and never rate DOWN because a gap is disclosed or
fits the letter of a spec. When torn between two levels, state the consequence that decides it.
"No BULLSHIT" is a valid verdict, said plainly.

## Repeated instruction breaches {#repeats}

A **project instruction** is a rule in `CLAUDE.md` and the files it imports,
`.claude/PROJECT_PROFILE.md`, `workflow/ORCHESTRATION.md`, `.claude/rules/`, a skill ch-bsd
preloads, or a feedback memory.

- The **first** breach is SKETCHY: a bug row naming the instruction's anchor.
- The **second** breach of the same instruction, by any author in any range, is BULLSHIT
  **whatever its consequence**; name every earlier breach found.
- **The fix** ends the breach and enforces the instruction by a mechanism (a check unit, a deny,
  a lint, a test). Ending only the breach leaves the BULLSHIT open.

{#repeats-body}

## Code patterns: rated by consequence, raised by an independent recurrence {#patterns}

A code finding is rated by its consequence, whatever pattern it matches. A **recorded mechanism**
is one already on record: an impression or PATTERN file in `workflow/bullshit/`, a bug registry
row, or an earlier finding. Match by mechanism (root-cause words, the registry `Family`), never by
file name.

- **A sighting counts once per defect.** Re-finding an item on record (an `OPEN.md` row, a bug
  row, an earlier finding of the same task) never escalates: report it "already on record" under
  its id. Same defect = same record id and same anchored symbol (`module::function`). A MEH's
  record is its report in `workflow/bullshit/`, so search the reports as well as the registry.
- **An independent recurrence** (the mechanism in other code, or back after its recorded fix
  merged) raises the finding **one level** (MEH → SKETCHY, SKETCHY → BULLSHIT), never more, and
  names every earlier sighting. The task that trips it fixes only its own site.
- **The class fix is its own task, due before the next release.** The third independent sighting
  gets a PATTERN file, `workflow/bullshit/{date}-PATTERN-{slug}.md`, naming the sightings and the
  class fix (one shared function or guard at every site, plus a check that fails on a bypass).
  The lead schedules it and opens an `OPEN.md` row at level `CLASS-FIX`, which holds the next
  release until the fix merges; only a user ruling defers it.
- **A bypass of a class fix that exists** is fixed in the task that has it, with the helper.

{#patterns-body}

## Misleading documentation {#docs}

**Documentation** is anything a later reader acts on: `CLAUDE.md` and its imports, rules,
skills, agent definitions, specs, plans, ADRs, briefs, handoffs, memories, help text, docstrings
and comments. A change or gap that would lead the next reader astray (a false statement, a
contradiction, a stale path, command or anchor, a missing caveat) is at least SKETCHY, never MEH,
and its text is fixed before the merge or release. It is BULLSHIT once it has led someone astray
(a finding, bug row or commit traces back to it), or one level up on an independent recurrence.

{#docs-body}

## One pass, for ch-bsd {#one-pass}

You review a range once: a release's, a completed plan's, or the commits of a merged feature
that changes shared code (the daemon, the store, hooks, the mod). It is finished work
whose tests are clean. There is no other per-feature pass and no early look at a spec.

In a pass, the author has answered the self-audit questions in its summary: check those answers
against reality first (re-run its "ran it for real" command, re-read its test's E line). For each
BULLSHIT name the self-audit question that should have caught it; the lead copies it into the
row's `question` cell. If none would have, say so and propose a new question or a mechanical
check (name the rule). Only BULLSHIT earns a second iteration, and only when its fix changes
shared code: pass 2 probes the fix and the code it touched ([[#confirm]]).

## The confirm, for ch-bsd {#confirm}

Pass 2, the confirm, runs when a BULLSHIT's fix changes shared code (the daemon, the store,
hooks, the mod; L610); the lead reads the diff and test output of any other fix. It checks
**the first pass's BULLSHIT rows and the code each fix touched**:
each row holds on the path production runs, its fix does what the row asked, and the
fix broke nothing in the code it touched (the changed functions, their callers and the texts
that state them). A defect there is rated by [[#severity]], as in pass 1: a fix that breaks its
neighbour was otherwise invisible. It is not a new review of the range. Anything you notice
outside that code goes under "Seen, not rated" with its `file:line`; the lead makes each a bug
row, and none holds the merge or release. A row that does not hold stays open with the probe that shows it, and goes to the user.
