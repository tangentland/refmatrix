---
gmd: "0.1"
id: agent-brief-chg-sw
title: "Brief: chg-sw (ch-builder): pause switches for prompt recall and the curator line (L600)"
tags: [agent-brief, change, hooks, switches, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# chg-sw: two more switchable injection points {#root}

rel: implements -> [[ledger-rulings#rulings]] {row="L600"}

You are chg-sw, `ch-builder`. **Kind of work:** a change (small, one area, no new contract: two
rows in an existing table and their two consumers): one agent, no red run (L413-L415); your
summary declares `kind: change`. L600 (the user, 2026-12-08): prompt recall and the curator line
get pause switches, as scan-prompt's (L423). Named teammates get no preloaded skills (bug-642):
read `ch-builder-local` and `self-audit` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-chg-sw`, branch `chg-sw` at master
  `a51d7592`. `scripts/lane-mini.sh` first, else `lane-local.sh`; never slot 7.
- **Read:** `src/refmatrix/switches.py` (its docstring is the design: ONE `SWITCHES` table, the
  marker walk and flip log shared with `learn_switch`), commit `4eccd37d` (how scan-prompt's
  switch was added: `cli/learn_cmds.py`, `cli/scan_cmds.py`, `verbs.py`, `tests/test_verb_parity.py`,
  `tools/split_maps/cli.json`) and its tests `2557c30f` (`tests/test_scan_prompt_dedup.py`);
  `src/refmatrix/hooks.py` (the UserPromptSubmit entries: `rmx memory recall` in hook mode, and
  `rmx curator status` inside the scan-prompt entry, ~:739, ~:842); the mod's prompt path
  (`mod/src/`: when the mod is live the settings hook exits early and the mod pushes the prompt
  context, so a switch checked only in hook text would not pause the mod's push).
- **The change:** two rows in `SWITCHES`, `prompt-recall` and `curator`, with the same store
  and global markers, flip log and status as `scan-prompt`; each pauses only its own block on
  the hook AND the mod path (check the switch where both paths run it: the command or verb the
  hook and the mod call, never only the generated hook text; that is 0930-CF1's class, generated
  config ahead of the runtime); an explicit `rmx memory recall` or `rmx curator status` still
  answers; input capture and the other blocks are untouched. `rmx install-hooks --check` stays
  clean and the verb parity test green.
- **The tests (you write them; L448: ch-bsd reviews your changeset before the merge):** extend
  the switch tests in `tests/test_scan_prompt_dedup.py` into one parametrized test over the
  three names, through `rmx switch` and the prompt hook's entry (and the mod's prompt push, if
  its test harness reaches it; say if not): a switch off pauses only its block, the others
  still print; store and global scope; an explicit command still answers; an unreadable marker
  is reported as scan-prompt's is. Run them once at your committed sha, with the files you
  touch.
- **Never flip a live marker** (`~/.refmatrix/switches/`, the dev store's): the lead flips
  them after the deploy. Probes use a throwaway `RMX_HOME` and store under a short `mkdtemp()`.
- **Artifact:** commits on `chg-sw`; `workflow/implementation_summaries/chg-sw.md`
  (`kind: change`, the change, tests and log, SA-1, SA-10, SA-8); a report by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*`
  tools; tests on a lane at your committed sha; no silent failure on the recall path.
  Token-conservative: tallies on screen, full logs to files, targeted reads, recall at `--k 5`.
- **Orient first:** a memory recall on the scan-prompt switch, hook generation and the mod's
  prompt push; a context lookup on `switches.SWITCHES` and the two hook entries; a registry
  search of Family `generated-config`; name what you found.
- **Ask (L562)** where your sources are silent or disagree. **Time box:** as the limits say.

limits: tool_calls=250 commits=6 lane_runs=3 active_min=120

## Amendments {#amendments}
- **A1 (2026-12-08, the lead, on bsd-350's changeset review `bsd-sw-2c97920e`, master
  `3639ff84`: GO once S1's text lands; 0 BULLSHIT).** Fold all three now, in files you already
  changed (L599 (2)); they close in the report, no registry rows: (1) **S1:** each pauses line
  `rmx switch NAME` prints (scan-prompt's too) says a paused push writes no `query.log` row,
  event or capture; (2) **S2:** a test that can fail for "the paused curator line is not marked
  said": the same session calls while paused, then after the switch is back on, and the line
  prints (mutant `852845ce`, which marks it said while paused, must fail it); (3) **M1:** the
  mod-path recall check asserts the pushed text is empty (`text == ""`), not `mode`. Run
  `tests/test_scan_prompt_dedup.py` and `tests/test_verb_parity.py` once at your committed sha
  (your last lane start; the parity test is green on master since `4290417e`, bug-679), and
  `852845ce`'s mutant against the S2 test inside that run if you can, else say so. Report.
- **A2 (2026-12-08, the lead):** chg-sw-3 at `044ffbc3` read by the lead: 250 passed, exit 0.
  One more lane start for S2's mutant evidence: `852845ce`'s patch on a scratch commit over
  `044ffbc3` (`git commit-tree`, no branch commit), S2's test alone; record its E line in the
  summary's `#a1`, then report.

limits: tool_calls=250 commits=8 lane_runs=4 active_min=120
- **A3 (2026-12-08, the lead; L370: the switches area is yours this release).** Two tests are red
  on master and must be green before 0.94.0 (test discipline 8). One bug fix each, no red run:
  the registry symptom is the evidence; your summary `workflow/implementation_summaries/fix-699.md`
  declares `kind: bug fix` for both. Work on branch `chg-sw` after fast-forwarding it to master
  (this amendment's commit).
  1. **bug-699** (yours, from e60b06d0): one unreadable `switches/` directory is reported twice in
     one hook run (the store switch and the curator switch), so
     `tests/test_hook_reports.py::test_a_prompt_hook_report_reaches_session_start[scan: unreadable store switch marker]`
     gets 2 `report` rows, wants 1. Fix in `switches` (one report per unreadable directory per
     hook run), not by loosening the test; the test is the guard and stays as written.
  2. **bug-701** (a one-word comment, bundled here by its row): `src/refmatrix/handoff.py`
     `arm_watch`'s comment "an alert not yet said" trips
     `tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src`; reword it ("an alert
     still unsaid").
  Before the fix: `rmx-master memory search` on the switch report and a registry search of the
  `switches` tag for siblings. Run both test files once at your committed sha on one lane start
  (`LANE_GUARDS` default: the guards run), read the tally from the log; write each row's Fix,
  Status (`fixed <sha>`) and Guard cells under its id. Report.

limits: tool_calls=250 commits=11 lane_runs=6 active_min=120
