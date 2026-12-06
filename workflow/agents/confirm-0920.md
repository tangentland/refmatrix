---
gmd: "0.1"
id: agent-brief-confirm-0920
title: "Brief: confirm-0920 (ch-bsd): the confirm pass on 0920-B1, 0920-B2 and 0920-B3 before 0.92.0's cut"
tags: [agent-brief, ch-bsd, confirm, release]
metadata:
  node_type: brief
  created: 2026-12-06
---

# confirm-0920: the confirm pass on 0920-B1..B3 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are confirm-0920, `ch-bsd`, on the **confirm pass** for 0.92.0 (`bsd-pass`: each iteration
narrows): B1, B2 and B3 only. You check whether each is fixed on the path production runs, and
you report anything new only if a fix itself caused it. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-confirm-0920`, branch `confirm-0920` at master
  (the dispatch names the sha). The fix merges: fix-0920c (bug-574), green-0920r (B1, bug-564),
  green-0920o (B2, bug-567), the lead's test edit `a89572c8` (bug-575). Lane group B, at most 2
  runs at a time, never slot 7.
- **Read:** the report `workflow/bullshit/bsd-0920-52846c49.md` `#b1`, `#b2`, `#b3`, `#s1`, `#s4`;
  L503 (the lead's design rulings) and L506's neighbours in `workflow/ledgers/rulings.md`; RED's
  notes `0920-red-notes.md`; the summaries `green-0920r.md` (its A2 test edit), `green-0920o.md`
  (its kit edit to `mod/tests/support.ts`, accepted by the lead), `fix-0920c.md`.
- **Check:**
  - **B1 with bug-564:** a rules `context` answer reaches `tool.call`'s result (pre and post);
    a busy, timed-out, 425 or host-504 daemon takes `rmx verb run rmx_rules_fire` and a deny or
    ask still decides; allowed only when both fail. Re-run bsd-0920's probe against a throwaway
    project (the verb's `injected` row now matches a delivered context).
  - **B2 with bug-567:** an entry queued under store A is never replayed to store B; concurrent
    queues lose none (`ifVersion` on every save, replay's included); an edit whose observe was
    queued reaches `rmx_sync`. Read the replay-versus-enqueue path GREEN says is closed.
  - **B3 and bug-574:** the cap test fails on the M7 mutant (`1b998a4f`, cherry-picked onto a
    scratch branch, never merged); the `seen-failing` check fails a planted merge body that
    records an unkilled mutation result and passes one naming its killing test.
- **Artifact:** the report as text (send it to the lead with SendMessage too): for each of B1,
  B2, B3 `fixed` (its sha and the probe or run that shows it) or `not fixed`; new findings ranked
  by level, each BULLSHIT with `question`, `prior`, `reach`, `class`; GO or NO-GO for the cut.
- **Hard rules:** read-only against every live store; no plugin install or settings edit on this
  machine; no filesystem search from `/`; probes under a short `mkdtemp()` root with their own
  `RMX_HOME`; tests on a lane at a committed sha in the FOREGROUND (Bash timeout 600000), never
  background-then-idle (bug-487); no full suite (the cut's gate runs it).
- **Orient first:** a memory recall on the mod's rules leg, the outbox and the plugin store;
  context lookups on `mod/src/rules.ts`, `outbox.ts`, `observe.ts`, `checks.py`
  `surviving_mutant_problems`; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=250 commits=10 lane_runs=4 active_min=90

## Amendments {#amendments}
