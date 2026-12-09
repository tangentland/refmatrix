---
gmd: "0.1"
id: agent-operating-rules
title: "Operating rules for every dispatched agent: waiting, time boxes, lanes, workspace, reporting"
tags: [agent-brief, operating-rules, lanes, reporting]
metadata:
  node_type: brief
  created: 2026-11-26
---

# Operating rules for every dispatched agent {#root}

Every RED, GREEN, ch-bsd and build agent follows these rules on top of its brief. Where a brief
says less, these hold. Where it says more, the brief adds to them. The user raised the problem on
2026-11-26: "we seem to be having management issues with the subagents like time management and
reporting back". These are the failures seen that day:
- three agents idled after their runs had finished;
- one review queued about 25 lane runs;
- a GREEN agent committed in RED's clone.

{#why}

## Waiting on a run {#waiting}

- Never end your turn while a run you started is in flight. A background run's completion may
  never reach you, so you would sit idle until the lead noticed.
- Start every lane run with `run_in_background: true` (bug-719: a guarded task run takes ~14
  min, past the Bash tool's 10-minute limit). Then watch it inside the turn with a bounded poll
  on its output: a `timeout` on the loop, a stated end, and a check every few minutes, until the
  tally line (`lane-verify` `#foreground`).
- Once a run's expected time has passed, read its log yourself under
  `<clone>/workflow/review-output/`.

{#waiting-body}

## Lanes {#lanes}

- At most **3 lane runs in flight per clone**. `scripts/lane-local.sh` refuses the fourth, with
  exit 5 and "DID NOT RUN".
- Six slots are shared by every track. Shard a verify set into at most 3 runs.
- Run a mutant batch as a queue you feed from, not all at once.
- **A mutant runs only against the file that holds its named killing test** (seconds to a minute),
  never the whole verify set, with `LANE_GUARDS=0` (L609). In bsd-i1b3's runs on 2026-11-26, one mutant took 43 s on its
  targeted file and 6-7 minutes on the 607-test set, for the same answer. A mutant that survives
  its targeted file is re-run once on the full verify set before you report it as a survivor.
- Run the verify set once, on your final sha, with the repo guards (the lanes' default: the
  guards whose `code` / `process` label your branch's diff touches; every earlier run passes
  `LANE_GUARDS=0`, L609). A run on an earlier sha proves nothing about the
  final one, so cancel it when the sha moves.
- In a review, read the builder's mutant logs as evidence, and re-run only the ones you doubt.

{#lanes-body}

## Time boxes and check-ins {#time}

- If your brief gives a phase a time budget, keep to it. Otherwise use these defaults. They
  were reset on 2026-11-26 once targeted mutants, the per-clone cap, the queue groups and
  bug-336's Spotlight fix were in place (the user: "there is no reason why the new work should be
  expected to have the same durations"):
  - a RED phase, with its mutation pass, gets 45 minutes;
  - a GREEN phase, from build through verify and mutants to the summary, gets 60;
  - a fold round gets 30;
  - a confirm-lite gets 20;
  - a full ch-bsd pass gets 60.
- The lead records your start and budget in `scripts/lane-groups.conf`, and
  `scripts/utilization.py watch` alerts when you pass it.
- No periodic status message (L610): the utilization watch and the launch ledger show what
  runs. Send one by `SendMessage` at once if you are blocked.
- At 150% of the budget, stop. Report what is done and what is not, and mark anything unrun as
  "not run", never as passed.

{#time-body}

## Workspace {#workspace}

- Work only in the clone your brief names. Never edit, commit or check out anything in another
  agent's clone. Fetch from it instead.
- Before your first edit, check that `git -C <clone> rev-parse --show-toplevel` and the branch
  match your brief.

{#workspace-body}

## Limits give way to correctness {#limits}

L564 (the user, 2026-12-07): "any limit that negatively impacts correctness or required
specificity is exceedable". A length, count or round limit in your brief, a skill or a template is
a default: where keeping it would make your work wrong or leave out what it must say, exceed it
and say why in the artifact. Your run limits are the exception you cannot exceed alone: ask the
lead for a raise (L558).

{#limits-body}

## Asking the lead {#asking}

L562 (the user, 2026-12-07): "instruct agents to ask you for additional context/refinement info
when they hit ambiguity or contradictions". The lead holds the rulings, the other work in flight
and the plan; you hold the code in front of you. A question closes that gap before a guess
becomes a defect, and the questions show where briefs and specs fall short.

- **Ask** by `SendMessage` to the lead when your brief, spec, rulings and lookups are silent on a
  decision that changes behaviour, a test or the scope, or when two of them disagree. Never pick
  a side of a contradiction silently.
- **Look first:** the spec, the rulings ledger, the registry and `rmx-master` lookups. Ask what
  they do not answer.
- **Make it quick to answer:** one question per message, its kind (`gap`, `contradiction` or
  `scope`), the sources you read (anchors, `file:line`), the options, the one you would pick and
  why.
- **While you wait,** go on with work the answer does not change. If everything waits on it, end
  your turn: the answer resumes you. Never build on the guess.
- **The answer is in your brief:** the lead records each question and answer under
  `## Amendments` (`- **Ruling (ask: <kind>; <spec anchor or brief>)`); a spec answer is folded into
  the spec. Your summary lists the questions you asked.

{#asking-body}

## Reporting {#reporting}

- Report once, in your final message before you go idle (L610): the idle notification carries
  it to the lead. `SendMessage` is only to ask or to say you are blocked. Going idle without a
  report counts as a failure.
- The report carries:
  - every sha you made;
  - the lane log names with their pass and fail counts;
  - the mutation table;
  - what you could not do, and why.
- Answer a lead's message that asks for status within one tool round.
- **At most 4 rounds** (L612): your dispatch is round 1, and each `- **A<n> …` amendment that
  gives you new work is one more; a `- **Raise`, `- **Ruling` or `- **Correction` entry is no
  round. At a 5th round the limits hook denies every tool but `SendMessage`: report what is done
  and stop, and a fresh agent takes the new work.

{#reporting-body}
