---
gmd: "0.1"
id: agent-brief-green-0920r
title: "Brief: green-0920r (ch-builder, Sonnet): GREEN for the rules leg: 0920-B1 with bug-564 (make red-0920's tests pass)"
tags: [agent-brief, green, ch-bsd-finding, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-0920r: GREEN for the rules leg: 0920-B1 with bug-564 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0920r, `ch-builder` in the **GREEN** role for a **major ch-bsd finding** (L503): make
red-0920's tests for the rules leg: 0920-B1 with bug-564 pass. **Never change a test RED wrote**; a test you think is wrong goes
to the lead with its E line and the requirement. You own `mod/src/rules.ts`, the `tool.call` handler in `mod/src/index.ts`, and the `install-hooks --mod-guard` help (`cli/admin_cmds.py`) for this release; the other
GREEN owns the other leg, so stay in your files. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0920r`, branch `green-0920r`: red-0920's tests with
  master merged; the dispatch names the sha. Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the report `workflow/bullshit/bsd-0920-52846c49.md` (its section for your finding,
  and `#docs`); L503 in `workflow/ledgers/rulings.md` (the lead's design rulings); RED's notes
  `workflow/implementation_summaries/0920-red-notes.md` (your rows); 24.5's spec `#decisions`
  and 24.6's `#r6`; `eval/mod_probe/batch5/`; `mod/tests/support.ts`.
- **Build:** a rules `context` answer reaches the model through `tool.call`'s result `context: string[]` (the PreToolUse answer held from `tool.check` by `tool_use_id` and attached to that call's result; the PostToolUse answer attached after `next`), never a `$.ui.log` line; on a busy, timed-out or 425 answer the decision comes from the daemon-free path in the project (`rmx_rules_fire` opens no store, so D4's never-spawn-on-busy does not bind it), and the call is allowed only when that fails too (counted, said); the misleading texts `#docs` names (the `rules.ts` comment, the `--mod-guard` help) say what the code does. Nothing else.
- **Run:** RED's tests for your leg and the tests of every file you touch, at your committed sha,
  on the local lane (`scripts/lane-local.sh`), in the foreground (Bash timeout 600000). The TS
  tests run through `tests/test_mod_gates.py`, and their per-test lines with `claude plugin
  test mod` on a `git archive` of the committed sha in the scratchpad (bug-559). No test run on
  an uncommitted tree. Tallies from the log's verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-0920r.md` (what changed, each
  RED test with its tally, the self-audit answers, `#open`). Report as text, and send it to the
  lead with SendMessage.
- **Hard rules:** read-only against every live store; no plugin install or settings edit on this
  machine; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from
  `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on the mod's rules leg and the busy path; context lookups on your files;
  a registry search on the `daemon-concurrency` and `silent-failure` families; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=350 commits=16 lane_runs=6 active_min=120

## Amendments {#amendments}

**A1 (the lead, 2026-12-06), red-0920's issues (`0920-red-notes.md`):** (1) the daemon-free path is `rmx verb run rmx_rules_fire` in the project, as RED pinned (24.5 d5's spawn path, the same verb). (3) a host 504 `DeadlineExceeded` (`HostError` in the mod) is a busy daemon too: it takes the daemon-free path; add a test for it and list it in your summary as yours, with how it was seen failing. (4) the PostToolUse half takes the same busy path (its checks' context must reach the model); add a test likewise. (6) a held pre-context is dropped when its call's `tool.call` returns, and the held map is bounded (oldest first past a small cap, said once); state the cap in your summary. Issue 7 needs nothing.

**A2 (the lead, 2026-12-06), on green-0920r's question:** red-246's `rules > a held daemon, a verb
error and an abort each give next(e), failures + 1, a status and one line` fails at `b2f8fb57`
(`expected rmx.health.failures 1, received 0`) because L503 (2) changed its requirement: a busy
daemon is a failure only when the daemon-free path fails too. Edit it as proposed (`h.w.spawn`
answers `ENOENT` before the loop; the 422 `VerbError` case unchanged), in its own commit naming
L503 (2) and A2, listed in the summary under "tests changed by a ruling".
