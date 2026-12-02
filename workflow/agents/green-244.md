---
gmd: "0.1"
id: agent-brief-green-244
title: "Brief: green-244 (ch-builder, GREEN, Sonnet): task 24.4, the generated mod surface"
tags: [agent-brief, green, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-02
---

# green-244: task 24.4, GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-244, `ch-builder` in the **GREEN** role for a **feature** (L414/L415, L379): make
red-244's tests pass. **Never change a test RED wrote.** An existing test that encodes behaviour
the spec changes is the lead's to route: send the test, its E line and the requirement, and go
on. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-244`, branch `green-244`: red-244's tests
  (`5c5233db`) with master merged; the dispatch names the sha. Lane group B, at most 2 runs at a
  time, never slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.4-generated-mod-surface.md`
  whole; L443 and L446 in `workflow/ledgers/rulings.md` (they settle RED's 12 issues and govern
  where the spec differs); arch-244's answers
  (`git -C /Volumes/littlebig/refmatrix-arch-244 show c42d00e2:workflow/implementation_summaries/task-24.4-spec-answers.md`,
  `#a1`-`#a12`, the B5 values in `#a2`); RED's notes `task-24.4-red-notes.md`; ADR 0008; 24.3's
  summary.
- **Build:** `refmatrix.modgen` and its CLI; the `mod/` files the spec's `#files` names;
  `eval/mod_probe/fetch_rejections.json` from batch 2's log (L443 B3); `SYNC_DEADLINE_S` in the
  verbs core; every verb's declared `timeouts` (L446: the four at `SYNC_DEADLINE_S` / 10 s, the
  rest arch-244's `#a2`, defaults held outside `@verb` moved into it); `rules_check` renamed
  `rmx_rules_check`; `hub_actions` / `hub_clamped` in the schema export.
- **Run:** RED's Python files and the tests of every file you touch, at your committed sha, on a
  lane, in the foreground (Bash timeout 600000), never `run_in_background`; the TS tests with
  `claude plugin test mod` on the lane. Re-run only what a change touched. Tallies from the log's
  verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.4-generated-mod-surface.md`
  (what changed, each AC with its test and tally, the self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`, ever; no
  network installs; commit any edit before switching branches.
- **Orient first:** a memory recall on the mod transport; context lookups on `verbs.py`,
  `verbs_host.py`, `hooks.py` (`render_managed`), `instructions.py` (`render_sidecar`); a registry
  search on the generated-config family; name what you found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=500 commits=40 lane_runs=12 active_min=240

## Amendments {#amendments}
