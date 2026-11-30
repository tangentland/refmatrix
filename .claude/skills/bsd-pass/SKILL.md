---
gmd: "0.1"
id: bsd-pass
title: "bsd-pass: when ch-bsd runs, its severity levels, repeated breaches, patterns and misleading documentation, and what each earns"
tags: [instruction-unit, skill, bsd-pass, ch-bsd, review]
metadata:
  node_type: skill
  version: 3.0.0
  installed_from: "0.90.0+8bc0d45ff105"
name: bsd-pass
description: "Run or act on a ch-bsd pass: once per release; on a critical-path task an early look at its spec and test-first commit, then one pass before the merge; a finding goes to its code area's owner; the consequence-rated severity table; a repeated instruction breach is BULLSHIT; code is rated by consequence, and an independent recurrence raises it one level; a confirm checks only the first pass's BULLSHIT; misleading documentation is fixed before the merge; what BULLSHIT, SKETCHY and MEH each earn."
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

1. **When:** one pass per release, over its range, beside its full suite; and one pass on a
   critical-path task before it merges. A critical-path task also gets an **early look** at its
   spec and its test-first commit, before the change, scoped to the task only; its findings
   become the task's acceptance criteria ([[#one-pass]]). A critical path is `src/` code that
   runs inside a hook (the dispatcher, the matcher, the compiler, the hook producers), code that
   writes the store (daemon write ops, ingest, sync, the memory bridge, save-state), and the
   release and deploy path. No other change gets a pass unless the user asks for one.
2. **The brief names** the range (base and head sha), the spec, the builder's summary with its
   self-audit answers, and what to check against: the project's instructions ([[#repeats]]),
   the impressions and PATTERN files, and the registry's recurring rows ([[#patterns]]).
3. **On the report:** only BULLSHIT holds the merge or release. BULLSHIT → fixed before it (a
   repeat's fix adds an enforcing mechanism), then ONE confirm by probe of the first pass's
   BULLSHIT only ([[#confirm]]); no further round. A pattern's class fix is its own task, due
   before the next release ([[#patterns]]). Misleading documentation → its text fixed before the merge or release
   ([[#docs]]). Other SKETCHY and MEH → a bug row with an owner, folded only when it is a
   one-line fix in the same commit. One builder owns each code area for a release: a finding
   or a fold in an area goes to that area's owner, never to whoever is free.
4. **You may raise a severity, never lower it,** and record the reason that decided.
5. **For each BULLSHIT** ch-bsd names the self-audit question that should have caught it, the
   earlier knowledge that covered it, where the author could have met it, and the miss's class;
   copy them into the row's `question`, `prior`, `reach` and `class` cells.

Then retry the call.

## Severity levels {#severity}

Code is rated by its CONSEQUENCE on shipped behaviour, never by category and never by a pattern
match alone. The one exception is an instruction: a repeated breach of a project instruction is
BULLSHIT whatever its consequence ([[#repeats]]). An independent recurrence of a recorded code
mechanism raises a finding one level ([[#patterns]]). Misleading documentation sits on the border
([[#docs]]). Rate by what the code, the documents and the change at HEAD do. (The user,
2026-11-30, L380: "no consequence is meant to apply to breaches of claude.md and other
instructions - not code. Code should always be rated by consequence".)

| Level | The code, the documents or the change at HEAD … | Action |
|-------|-------------------------------------------------|--------|
| **BULLSHIT** | (1) breaks a real entry point (CLI, MCP tool, daemon op, hook); (2) silently loses or corrupts state, or skews a measurement the release relies on; (3) traps the user or holds the harness without a bound; (4) holds documentation that has already led someone astray ([[#docs]]). **Or**, whatever the consequence: (5) breaches a project instruction that was breached before ([[#repeats]]). **Or** (6) a SKETCHY finding raised one level by an independent recurrence ([[#patterns]]). | Holds the merge or release. Fixed before it; for (5) the fix makes the instruction enforced by a mechanism; for (6) the site is fixed and the class fix is the pattern's own task ([[#patterns]]). One confirm by probe on the fix ([[#confirm]]). |
| **SKETCHY** | works on shipped behaviour, but leaves a gap: documentation that would lead the next reader astray ([[#docs]]); a test or guard that cannot fail for the property it claims; dead, stubbed or unwired code; a cheap fix that moves the symptom; a first breach of a project instruction; a stale or unanchored deferral; heuristic quality; letter versus intent; a missing pin with no live consequence. | Misleading documentation: its text is fixed before the merge or release. The rest: a bug row with an owner, folded only when it is a one-line fix in the same commit, never holding the merge. A second breach of the same instruction is BULLSHIT (5); an independent recurrence of the same code mechanism raises it to BULLSHIT (6). |
| **MEH** | has a minor gap. | A bug row with an owner. Never holds the merge. An independent recurrence raises it to SKETCHY ([[#patterns]]). |

Report what you find, every time, at the level it earns. Never soften, merge away or leave out a
finding to spare the author: an unreported sighting is one the next pass cannot count, so the
escalation in [[#repeats]] and [[#patterns]] never fires. Never rate DOWN because a gap is
disclosed, documented, or fits the letter of a spec; disclosure is not wiring. When torn between
two levels, state the consequence that decides it. Report every finding, ranked by severity and
then consequence; "no BULLSHIT" is a valid verdict and is said plainly.

## Repeated instruction breaches {#repeats}

A **project instruction** is a rule in `CLAUDE.md` and the files it imports,
`.claude/PROJECT_PROFILE.md`, `workflow/ORCHESTRATION.md`, `.claude/rules/`, a skill ch-bsd
preloads, or a feedback memory. The instructions are there for a reason; a rule broken twice is a
boundary the project is drifting across.

- The **first** breach of an instruction is SKETCHY: a bug row naming the instruction's anchor,
  so the next breach can be found.
- The **second** breach of the same instruction is BULLSHIT, **whatever its consequence**: by any
  author, in any range, the earlier one found in the registry, an impression or an earlier
  report. Name every earlier breach found.
- **The fix** ends this breach and makes the instruction enforced by a mechanism (a check unit, a
  deny, a lint, a test) so that it no longer rests on recall. Ending only this breach leaves the
  BULLSHIT open.

{#repeats-body}

## Code patterns: rated by consequence, raised by an independent recurrence {#patterns}

A code finding is rated by its consequence (the table above), whatever pattern it matches. A
**recorded mechanism** is a defect mechanism already on record: an impression or a PATTERN file
in `workflow/bullshit/`, a `workflow/bug_registry.md` row, or an earlier ch-bsd finding. Match by
mechanism (the root-cause words, the registry `Family`), never by file name.

- **A sighting is counted once per defect.** Re-finding an item already on record (an `OPEN.md`
  row, a bug row, an earlier finding of the same task, a carried-over row re-checked) is not a new
  sighting and never escalates: report it as "already on record" under its id. Same defect = the
  same record id and the same anchored symbol (`module::function`, which survives line moves); a
  mechanical key for this is POP row 1h (Q152), and until it exists you judge it by those two.
- **An independent recurrence** is the recorded mechanism in other code (another function,
  another module, another task's change), or back in the same code after its recorded fix merged.
  It raises the finding **one level** above its consequence (MEH → SKETCHY, SKETCHY → BULLSHIT),
  never more, and names the mechanism and every earlier sighting. The task that trips it fixes
  **its own site**; it is not held for the class fix. A BULLSHIT by consequence stays BULLSHIT.
- **The class fix is the pattern's own task, due before the next release** (L382). A
  mechanism's third independent sighting gets a PATTERN file,
  `workflow/bullshit/{date}-PATTERN-{slug}.md`, naming the sightings and the class fix: one
  shared function or guard used at every site, plus a check that fails when a site bypasses it.
  The lead opens a POP row for it and an `OPEN.md` row at level `CLASS-FIX`; that row holds the
  next release until the class fix merges, and only a user ruling defers it.
- **A site that bypasses a class fix that already exists** (a regression past a recorded fix) is
  fixed in the task that has it, with the existing helper.

{#patterns-body}

## Misleading documentation {#docs}

**Documentation** is anything a later reader acts on: `CLAUDE.md` and the files it imports,
`.claude/rules/`, skills, agent definitions, specs, plans, ADRs, briefs, the plan-of-plans,
handoffs, memories, help text, docstrings and comments. A change to it, or a gap in it, that would
lead the next reader astray is borderline BULLSHIT, because the reader who follows it makes the
next BULLSHIT: it states something false about the code or the process, contradicts another
document, names a stale path, command or anchor, or leaves out a caveat the reader needs to act
safely.

- It is SKETCHY at least, never MEH, and it does not wait in a bug row: its text is fixed before
  the merge or release. A text fix costs minutes; the reader it misleads costs a task.
- It is BULLSHIT when it has already led someone astray (a finding, a bug row or a commit traces
  back to it), and when it is an independent recurrence of a recorded documentation defect
  ([[#patterns]]: one level up).

{#docs-body}

## One pass, for ch-bsd {#one-pass}

You review a release once, and a critical-path task once before it merges. An **early look**
at a critical-path task reads its spec and its test-first commit before the change exists, and
only that task: no range, no re-check of open findings, no carried-over section. Rate each
finding as usual and state it as an acceptance criterion the change must meet; the pass before
the merge checks them.

In a pass, the author has answered the self-audit questions in its summary: check those answers
against reality first (re-run its "ran it for real" command, re-grep its census). For each
BULLSHIT name the self-audit question that should have caught it; the lead copies it into the
row's `question` cell. If none would have, say so and propose a new question or a mechanical
check (name the rule). Only BULLSHIT earns a review after the pass: one confirm by probe on the
fix ([[#confirm]]).

## The confirm, for ch-bsd {#confirm}

A confirm checks **only the first pass's BULLSHIT rows**: for each, that it holds on the path
production runs and that its fix covers what the row asked (the class the row named, for (5) the
mechanism). It is not a new review of the range or the fix's diff. Anything else you notice is
listed under "Seen, not rated" with its `file:line`; the lead makes each a bug row with an owner,
and none holds the merge or release. A first-pass row that does not hold stays open with the
probe that shows it; nothing else is re-rated. (The user, 2026-11-30, Q151 = a, L380.)
