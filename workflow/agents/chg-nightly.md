---
gmd: "0.1"
id: agent-brief-chg-nightly
title: "Brief: chg-nightly (ch-builder): a nightly full suite on master as a script, compared by E line with the last run (L559)"
tags: [agent-brief, change, tests, lanes]
metadata:
  node_type: brief
  created: 2026-12-07
---

# chg-nightly: the full suite every night, no agent {#root}

rel: implements -> [[plan-of-plans#queue]]

You are chg-nightly, `ch-builder`. **Kind of work: a change** (one agent, no red run; your summary declares `kind: change`). {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-chg-nightly`, branch `chg-nightly`, base master (the dispatch names the sha). Lanes: `scripts/lane-local.sh` (group B) for your own test; never slot 7.
- **Ruling (L559, the user):** a full suite on master every night, as a script with no agent, on the mini, compared by E line with the last nightly run; each new failure becomes a bug row the next morning. Why: 0.93.0's full suite found ten drift failures only at the release.
- **Read:** `scripts/lane-mini.sh` and `scripts/lane-local.sh` (slots, logs, `LANE_GUARDS`), `workflow/agents/operating-rules.md`, the `lane-verify` and `release-deploy` skills (`#checklist-release` item 5: the full suite on `rmxtest7`), how ch-runner compares failures by E line (`.claude/agents/ch-runner*.md`), `CLAUDE.md` `#test-discipline`.
- **Build:** `scripts/nightly-suite.sh` (with a docstring saying why): skip when master's sha equals the last run's; run the full suite at master's sha on a mini slot that is not a builder's slot (say which and why) through `lane-mini.sh`; write `workflow/review-output/nightly/<date>.log` and a short `<date>.md`: the tally, and the failures that are new against the previous nightly log by E line (a pure function in a small Python helper under `scripts/`, so it can be tested), each with its node id and E line, and the ones that went away. Never fail silently: a run that cannot start (mini unreachable, lane busy) writes that in the `.md`. Also a launchd plist template under `scripts/launchd/` for 02:00; **do not install it** (the lead installs it after review).
- **Test:** the E-line comparison on fixture logs (new, gone, unchanged, a changed E line on the same test), in an existing tests file for lane scripts if one exists (`rg -n lane- tests/`), else one new file named for the behaviour. Run it once at your committed sha on a lane.
- **Artifact:** branch commits; `workflow/implementation_summaries/chg-nightly.md` (`kind: change`, the tally and log name, the self-audit answers). Report as text and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; do not run the full suite yourself; no launchd install.
- **Orient first:** a memory recall on lanes, the mini and the release full suite; name what you found.
- **Time box:** 90 active minutes. If you expect to need more than your limits allow, ask the lead with the shas done, what is left, the amount and why (L558).

limits: tool_calls=250 commits=8 lane_runs=2 active_min=90

## Amendments {#amendments}

**A1 (lead, 2026-12-07, on its raise request):** the build is done in two runs, one of them a wrong expectation it fixed; granted one more lane run for the mini smoke (`NIGHTLY_REPO=<clone> scripts/nightly-suite.sh`, expected: did-not-run, the venv missing) and the tools to write and lint the summary. Nothing else.

limits: lane_runs=3
