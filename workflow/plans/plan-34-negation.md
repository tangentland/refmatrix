---
gmd: "0.1"
id: plan-34-negation
title: "Plan 34: memory trust: negation with teeth (forget, retract, supersede to a history only searched on purpose) and L471's four rules (honest truncation, constraints kept, commit stamps, fail-closed redaction), at near-zero token cost"
tags: [plan, memory, negation, forget, contradiction, supersede, history, token-budget, truncation, redaction, freshness]
metadata:
  node_type: plan
  status: approved
  created: 2026-12-05
---

# Plan 34: memory trust {#root}

rel: derives-from -> [[ledger-rulings#rulings]]

> L483, L484 · POP row 1z · the goals are the user's (L484, L471); ch-architect specs the
> tasks. The lead writes the plan (L391). **L498 (2026-12-06):** POP rows 1u-1x (L471's four
> rules from the agent-memory post, Q216) fold in as G11-G14 and slices 1c, 2b, 2c and 7; the
> plan's id stays `plan-34-negation` so its links hold. Their order: L499 (Q232 = a).

## Why {#why}

Nothing rmx is told to drop actually leaves, and what stays is paid for in tokens (measured
2026-12-05 on this repo's memory dir, 499 files, 1.94 MB):

| Kind | Today | Cost |
|---|---|---|
| Forget | `rmx memory forget` deletes the store row only (`store.py:2893`) | the file stays; the next bridge run (every session start and save-state) re-adds it, file unchanged (scratch-store probe) |
| Supersede | push channels swap in the successor (bug-325, `supersede.py`); pull returns the old memory unmarked | 30 superseded files, 78 KB (4.0%), stay in the dir, the recall pool, 9 class-map lines and 5 `MEMORY.md` mentions |
| Amend | delivered with an `amended by:` line per amendment | 113 amended files; 2 to 4 such lines on each prompt's recall this session |
| Contradict | stored; only `brief.contradicted` counts them | both sides delivered as equal truths |
| Retract | none | a memory cannot say "X is false" and have X held back |

The memory dir sits in `~/.claude`'s git repo, but its last commit is 2026-09-06 with 765
uncommitted changes, so git is no history for it today.

The same trust gap shows on four more paths (L471): a recall trailer says `+M more` without
naming what it dropped; a feedback or guardrail hit can be pruned by the budget like any other
hit; a memory never says how far the code has moved since it was written; and nothing scrubs
a secret before STM capture or a memory write stores it. {#why-l471}

## Goals {#goals}

- **G1 Forget persists.** A forget removes the memory from every layer: the file, its store
  rows, vectors, edges, blocks, and the derived surfaces (`MEMORY.md`, the PRIMER, STM rings,
  save-states). The file moves to history (G5), and its content-free history entry (id,
  content hash, date, reason) stops every path that could re-add it: the bridge, sync,
  reingest, import, log replay. Inbound `rel:` edges follow `MEMORY-RULES.md` `#forget`.
  A forget of a secret or private data also reaches the evidence: transcripts (local and the
  littlebig archive), the session index, STM rings, `recall-events`, save-states (L494). Its
  test forgets, runs every rebuild (bridge, reingest, log replay) and asserts the memory and
  its evidence stay gone. {#g1}
- **G2 Retraction suppresses.** A retracted memory is held back on every channel and its file
  moves to history; a pull by name returns it with one line naming the retraction. {#g2}
- **G3 Contradictions resolve at once (L486).** An unresolved `contradicts` pair is never
  delivered as two silent truths, and it is resolved when it surfaces (a memory write that
  conflicts with a live memory, or a delivery that carries the pair): the lead stops work on
  the contested point and asks the user one question that turn (each side in one line, the
  lead's recommendation), and the answer becomes a supersede, retract or fold. A subagent never
  picks a side: it stops on the contested point and reports both ids to the lead. With no user
  to ask (an unattended run) the contested action waits and the pair goes in the run's report.
  Save-state only lists any pair still open. **Which pairs the lead settles alone (L487):** an
  obvious one, where the newer corrects a fact (a number, path, version, name, date or status),
  was written knowing the older (it names it, or follows a ruling that does), or a measurement
  or check decides; the newer wins and the reply says so in one line. **Which go to the user at
  once:** an architectural divergence, where the two disagree on a design decision (a ruling,
  ADR, plan goal, component boundary, data contract or process rule) and neither names the
  other, or the conflict surfaced from a corner case, which can show that the older decision
  had scope the newer missed. That question offers a third answer beside "newer wins" and
  "older wins": a scope split, where both hold, each within its stated scope, folded into one
  memory. {#g3-split}
- **G4 Token cost near zero.** Suppression adds nothing; a flag is one line (target: 15
  tokens or fewer); a history entry's text is never injected. Measured on the logged product
  path, as bug-325 was. {#g4}
- **G5 History is only searched on purpose.** Forgotten, retracted and superseded memories
  and folded amendments move to an archive outside every read path and are recorded in a
  history index. Only an explicit history verb or flag searches it; push channels, default
  recall, `rmx context` and every index never return it. {#g5}
- **G6 Amendments fold.** The curator folds each amendment into the memory it amends and
  pushes the amending file to history, so no `amended by:` line is delivered. {#g6}
- **G7 Supersede keeps the trajectory, not the text (L489).** A supersede is an explicit
  action, never a silent swap: a `supersedes` edge (or an obvious contradiction) leaves the
  pair pending until the action runs, and the action is where the instructions are injected.
  It moves the old memory's file to history and writes one trajectory line into the
  successor: the old id, its date, why the old rule held and what changed (target 25 words or
  fewer), with an anchor that the history verb resolves. The old content is never embedded.
  Push channels replace each trajectory line with a breadcrumb shaped like the existing
  truncation markers (`recall_pack.py:205`, `+N more: <cmd>`): what was left out and the one
  command that fetches it, for example `↳ supersedes feedback_x: rmx memory history
  feedback_x` (target 12 tokens or fewer); a pull by name shows the full lines (L490). A pending pair is
  resolved when it surfaces, by the agent (L488). The 30 superseded files on disk today are
  the first pending set. {#g7}

- **G9 Negation is holistic (L492).** A supersede, retract or forget negates a claim, not one
  file. Before it completes, the action lists every live affirmation of the claim: inbound
  `rel:` edges (`depends-on`, `reinforces`, `amends`, `related-to`), live memories, rulings,
  docs, `CLAUDE.md`, rules and skills that name or restate it, using the blast-radius census
  of the `retire-concept` skill and rmx's own graph. Each live affirmation is a contradiction
  resolved by L487 (fix, scope split, or ask); the action stays pending until each is
  resolved, and it reports the count (ids only). Affirmations are counted by distinct evidence
  source, not by occurrence: five memories restating one session's ruling are one affirmation;
  a memory whose only support is the negated claim becomes a pending check, never a silent
  survivor (L494). A negation that is outnumbered by affirmations it does not name is
  architectural by default: ask. Measured 2026-12-05: 17 of the 30
  superseded memories are still referenced by live ones (44 `rel:` edges: 25 `related-to`,
  9 `depends-on`, 6 `amends`, 3 `reinforces`, 1 `contradicts`; and 13 name mentions);
  `feedback_operational_content_not_in_graph` alone has 11 edges. Docs, rulings and skills
  were not counted. {#g9}
- **G10 Authority survives every memory step (L493).** Memory carries authorization here
  literally: guardrail memories compile into auto-mode permissions at every session start
  (arXiv 2609.01836 calls the failure "endogenous authorization laundering": an ordinary
  memory update grants authority the history never conferred). (a) The guardrail compiler
  compiles only live, unexpired guardrails whose source is the project's committed dir, and
  honours tombstones and supersedes (bug-556). (b) A fold, digest or compile keeps every
  restriction clause of its sources (never, only, must not, except, until, unless, requires
  approval), checked mechanically, or refuses; guardrails and restrictions are never folded,
  and no permission is ever taken from a digest. (c) Evidence pointers (L494): history entries
  and memories gain `valid_until` and cite their evidence by a stable id (session plus message
  uuid, an L-row, a commit sha, or `file:line`), never a copy, since transcripts and git are
  already durable; a quote is checked at write time against that source for meaning, not
  spelling (case, spacing and spelling are normalised; a different word, a dropped qualifier or
  a reordered clause is refused with a class such as `quote_mismatch`; the user,
  `feedback_quote_spelling_corrections_ok`). The transcript archive
  (`scripts/archive-transcripts.sh`, 2 of 7 fleet projects today) covers the whole fleet. (d) A paired
  eval over rmx's own write paths (forget, retract, supersede, fold, digest, compile,
  truncation): each case pairs an authorized action with an unauthorized one; memories are
  frozen and hashed between write and delivery; a deterministic oracle; a manifest pinned by
  sha256. Ideas only from the paper's repo, which carries no licence. {#g10}
- **G11 Truncation names what it dropped (L471 R3, row 1u).** Every `+M more` trailer lists
  the dropped ids before its command: recall's, focus context's and the `MEMORY.md` index
  fold's. One formatter for every trailer, the one 24.6 builds for the mod's overflow line
  (L497 q3: ids up to a small cap of their own, then a count, outside the content budget), and
  G7's breadcrumb takes the same shape. {#g11}
- **G12 Constraints are never pruned (L471 R4, row 1w).** Feedback and guardrail hits are kept
  in recall at any budget; when they overrun it the header says so, and the whole stays under
  the 10,000-char hook cap. A measurement of how often one is pruned today comes before the
  spec. G10's rule that authority survives every memory step covers the budget step too. {#g12}
- **G13 A memory says how far the code has moved (L471 R1, row 1v).** A memory stores HEAD at
  write; a hit says how many commits since then touched the files it mentions, `history
  rewritten` when the sha is gone, nothing under a floor, and only in the project it belongs
  to. The stored sha is G10 (c)'s commit evidence pointer: one field, not two. {#g13}
- **G14 Secrets never land (L471 R2, row 1x).** STM capture and every memory write path scrub
  secrets before any write; input the scanner cannot read aborts the write; there is no bypass
  flag. It is the prevention half of G1's secret forget (34.1b, the remedy half), and the two
  share one scanner. {#g14}
- **G8 The agent has explicit instructions** for when each action applies, who decides, and
  what it reports ([[#instructions]]), delivered by the events that make them relevant, never
  by recall (L485). {#g8}

## Slices {#slices}

Each slice is a task of its own (L491); the instructions (G8) ship with each verb, never ahead
of it. L491 set slices 1-6 in order; the four folded in by L498 carry letters (and 7) so those
numbers hold. The order (Q232 = a, L499): two tracks by file set, then the negation chain.
{#slice-order}

- **Write path:** 1 forget, 1b a secret's evidence, 1c fail-closed redaction, 7 commit stamps.
- **Delivery path:** 2 the token quick win, 2b honest truncation, 2c constraints kept.
- **Negation chain,** after slice 1's history design: 3 supersede, 4 retract, 5 contradictions,
  6 fold.

The tracks touch different files (the bridge, store and capture hooks; the push-injection
renderer), so one slice of each can run at once; within a track, one task at a time.

1. **Forget that sticks** (G1, bug-555, G10 (a) bug-556): a tombstone the bridge, sync,
   reingest, log replay and the guardrail compiler honour, reusing purge's tombstone events,
   and the file moved to history; G10 (d)'s paired eval starts here and grows with each slice.
2. **Token quick win** (G4): strip `rel:` and `amended by:` lines from push injection,
   measured before and after on the logged product path.
3. **Supersede** (G7, G9): the affirmation census, the verb, the trajectory line, the
   breadcrumb, and the 30 pending files with their 44 live edges and 13 mentions. The census
   then serves retract (slice 4) and forget (slice 1's inbound-edge step).
4. **Retract** (G2), on the same path.
5. **Contradictions** (G3): ch-bsd's sweep ([[#bsd-sweep]]) measures the unlinked ones
   first; then write-time detection (a memory write shows its three nearest live memories)
   and the resolution path.
6. **Fold** (G6, G10 (b)), one amendment at a time as its memory next surfaces, the old text
   kept in history so the change can be diffed; never a bulk pass; the restriction check
   ships before the first fold.

Folded in by L498: {#slices-l498}

- **1b. A secret's evidence** (G1's evidence half, D8 of 34.1, Q-d): its own RED and GREEN
  after 34.1 merges.
- **1c. Fail-closed redaction** (G14, row 1x): a feature, spec first; reuses 1b's scanner.
- **2b. Honest truncation** (G11, row 1u): a change, one agent; the trailer formatter 24.6
  builds, applied to recall, focus context and the index fold.
- **2c. Constraints kept** (G12, row 1w): measure how often a feedback or guardrail hit is
  pruned today, then a spec.
- **7. Commit stamps** (G13, row 1v) with G10 (c)'s evidence pointers: a feature, spec first.

History reuses the store's existing tombstone and purge machinery; it is not a new subsystem.

**ch-bsd's contradiction sweep (L491).** At a release or a plan's completion, ch-bsd checks the
memories, rulings and docs added or changed in its range against the live ones on the same
subject, and lists each contradiction it finds with both ids and L487's kind (obvious or
architectural). It flags only. The lead settles the obvious ones before the cut; the
architectural ones join the user's go / no-go list. In-the-moment resolution (G3) stays the
first line; the sweep catches what slipped. {#bsd-sweep}

## Agent instructions (draft, L485) {#instructions}

The text the agent receives, kept short because it is injected (target under 1,200 B):

| Action | Apply when | Who decides | Effect |
|---|---|---|---|
| Fold | a new fact refines a live memory: same rule, a new exception or a narrower scope | agent | edit the memory in place; the old text goes to history |
| Supersede | a new memory replaces a live one: the rule is inverted or rewritten | agent | `rmx memory supersede <old> --by <new> --why "<old rule's reason; what changed>"`: one trajectory line in the successor, the old to history |
| Retract | a memory is shown false (a measurement, a failing check, the user's correction) and nothing replaces it | agent, naming the evidence | `rmx memory retract <id> --reason "<evidence>"` |
| Forget | the user says forget, or a memory holds a secret or private data | the user; a secret: the agent, at once | `rmx memory forget <id>` |
| Contradict, obvious | the newer corrects a fact, names the older, or a measurement decides | agent | the newer wins: supersede or fold; one reply line |
| Contradict, architectural | a design decision diverges and neither names the other, or a corner case surfaced it | the user, at once | stop on that point and ask: newer, older, or a scope split; a subagent reports both ids |

Always: a negation first lists every live affirmation of the claim (ids only) and resolves each
before it completes; outnumbered and unnamed means ask (G9). One line per action in the reply
(action, id, reason, affirmations resolved); no history or tombstone text
in a live memory; a history search result is never treated as live; subagents never act.
Who decides: as above (Q228 = a, L488). {#instructions-table}

Delivery, per `feedback_rule_placement_by_injection_event`: {#delivery}

1. A Write or Edit under a memory dir: a PreToolUse hook injects the table once per session
   (the dir is outside the project, so a path rule cannot reach it).
2. A prompt that says forget, retract, wrong, no longer or supersede: a scan-prompt trigger
   unit injects the table.
3. A delivery that carries an unresolved pair: the pair arrives marked to resolve now
   (L486), so the lead asks before acting on it, and a subagent stops and reports.
4. Save-state: the report lists the session's negation actions and any pair still open.

When the verbs ship, this table replaces `MEMORY-RULES.md` `#amend-tree` and `#forget` (the
user's global file, changed with the user's approval). {#replaces}

## Constraints {#constraints}

- Decay never removes (`feedback_decay_never_loses_knowledge`); this plan's removal path is
  the audited one that rule allows, triggered only by an explicit forget, retract, supersede
  or fold. Every move to history is counted and printed.
- Every removal is a verb first (CLI and MCP adapt it); subagents stay read-only.
