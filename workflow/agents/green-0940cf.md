---
gmd: "0.1"
id: agent-brief-green-0940cf
title: "Brief: green-0940cf (ch-builder, GREEN of class fix 0940-CF1): task runs run the repo guards"
tags: [agent-brief, green, 0.94.0, class-fix]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-0940cf: GREEN of 0940-CF1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0940cf, `ch-builder`. **Kind of work: GREEN of a pattern's class fix** (0940-CF1,
L608): you make red-0940cf's tests pass and never change them. Named teammates get no preloaded
skills (bug-642): read `.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`
and `ch-builder-local` first. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-green-0940cf`, branch `green-0940cf`: master (this brief's
commit) with red-0940cf `be12e982` merged. `scripts/lane-local.sh` for `tests/test_test_lanes.py`,
else `lane-mini.sh`; never slot 7.

## Read {#read}

- L608 and the PATTERN file `workflow/bullshit/2026-12-08-pattern-merge-turns-an-unrun-test-red.md`.
- red-0940cf's notes `workflow/implementation_summaries/red-0940cf.md`: the four tests, their E
  lines, the two choices GREEN must follow (the opt-out note wording; the `= 0` test form).

## Rulings {#rulings}

- **Any `LANE_GUARDS` value but `0` runs the guards** (unset, `1`, anything else); `0` is the one
  opt-out, and log line 2 says so in red-0940cf's wording.
- **The texts follow the scripts** (red-0940cf's gap): the `lane-verify` skill, `.claude/agents/ch-builder.local.md`
  and its generated `ch-builder-local` skill, `.claude/rmx-instructions.json` (regenerated, never
  hand-edited), `tests/conftest.py`'s marker text (bug-648's line), and CLAUDE.md
  `#test-discipline` rule 9 ("a task runs its own tests") all say a task run carries the repo
  guards, `LANE_GUARDS=0` the one opt-out. Regenerate with the clone's own code under a
  throwaway HOME (as green-g11a did); never touch `~/.claude` or the live hooks.

## Build and tests {#tests}

- `scripts/lane-local.sh` and `scripts/lane-mini.sh`: the default and the line-2 notes.
- `tests/test_test_lanes.py` passes on a lane at your committed sha (red-0940cf's four cases and
  the file's others), and `./scripts/lint-gmd.sh` (zero errors, zero warnings), and the
  `units-compile` and `install-hooks --check` legs for the texts you change (run in the clone
  under a throwaway HOME).
- **Mutants** (per `mutation-loop`): the old opt-in back in each script, the opt-out note
  removed; each killed by the test you name.

## Artifact {#artifact}

Branch commits; `workflow/implementation_summaries/green-0940cf.md` (`kind: feature`, a class
fix's RED/GREEN path): the change, the tallies and log names, the mutation table, self-audit.
Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never the real `sudo` from a test; never edit a RED test.
- Token-conservative: tallies on screen, full logs to files, targeted reads, memory recall at
  `--k 5`, no subagents, the report written once. Poll anything you run in the background inside
  your turn (bug-487).
- **Orient first:** a recall on lanes, repo guards and instruction units (`--k 5`); name what you
  found.
- **Bugs you see (L599):** fix nothing outside your files; name each in your report with its
  symptom verbatim.
- **Ask (L562)** where the rulings are silent. **Time box:** as the limits say. Near a limit, ask
  the lead with the shas done, what is left, the amount and why.

limits: tool_calls=300 commits=10 lane_runs=5 active_min=180

## Amendments {#amendments}
- **A1 (2026-12-08, the lead; L370: the lane texts are yours this release, from 0940-CF1).**
  bug-719, a change, one agent, no red run (the row's two sightings are the evidence); summary
  `workflow/implementation_summaries/fix-719.md` declaring `kind: change`. Work on a new branch
  **`fix-719`** in your clone, from master (this amendment's commit). A guarded task run takes
  ~14 min, past the foreground Bash cap lane-verify `#foreground` prescribes: say instead that
  every lane start runs with `run_in_background` and is watched inside the turn (Monitor on the
  log to the tally line; bug-487's "never end the turn" kept), in lane-verify (its version and
  VERSIONS row as the template rule asks), the ch-builder and ch-runner overlays and their
  regenerated skills, and any brief template or lane script line that says foreground; census
  them with `rmx-master grep` first. If a test pins the old text, move it with the text. Run the
  tests that read these texts once at your committed sha (`run_in_background`, as the new text
  says). Write bug-719's Fix and Guard cells; Status stays `open` on the branch (the lead
  records `fixed` at the merge). Report.

limits: tool_calls=380 commits=14 lane_runs=6 active_min=240
- **A2 (2026-12-08, the lead): fold L609 into fix-719** (the user: "guards only on the final
  pre-merge run"; amends L608). The lanes' default stays guards on; the texts you are already
  changing say: the run whose sha the lead merges (GREEN's last run, a one-agent fix's run of
  record) takes the default; every earlier run (RED's seen-failing runs, runs before the last,
  mutant runs) passes `LANE_GUARDS=0`. Same files and census as A1 (lane-verify item 2 and
  `#foreground`, the ch-builder and ch-runner overlays and regenerated skills, CLAUDE.md rule
  9, process-v2's L608 line gains L609, the brief template if it names guards); log line 2's
  opt-out note can name L609. The tests that pin these texts move with them. Same summary,
  `kind: change`, citing L609. Report.

limits: tool_calls=440 commits=17 lane_runs=7 active_min=280
- **A3 (2026-12-08, the lead; clone-only, L610): fold bug-720 into fix-719** (seen 3: agents wait
  up to an hour for the mini's two slots while local slots sit free; `scripts/lane-mini.sh:15`).
  A short default `MINI_LANE_WAIT_S` (about 2 min), then a fall back to `lane-local.sh` with the
  same args, said on the log's head line; the no-fallback rule goes with a line saying why it was
  there and why it can go; lane-verify's "prefer the mini" follows. Extend the lane tests. Report
  once, in your final message (L610).

limits: tool_calls=520 commits=40 lane_runs=40 active_min=360
- **A4 (2026-12-08, the lead; clone-only): L610's process texts, on `fix-719` after A3** (the
  user: "do all of them"; ruling L610 on master, `workflow/ledgers/rulings.md`; proposal
  `workflow/plans/overhead-cuts-2026-12-08.md`). First merge master (`d7abc65a` or later) into
  `fix-719`: A1 and A2 are merged there. A change, one agent; same summary file, a section
  `#l610`, `kind: change`. Census each rule with `rmx-master grep` before editing, and change
  every place that states it, packaged templates included (each with its version and
  `templates/VERSIONS.json` row), then regenerate what `install-hooks` renders:
  1. **Cut 1, one-agent BULLSHIT rounds:** a ch-bsd BULLSHIT round is one agent, the area owner,
     writing the test from ch-bsd's probe and fixing it; RED and GREEN stay for a feature's first
     build and a class fix; ch-bsd's confirm stays for shared code. Sites include the practice
     stance (`src/refmatrix/templates/practices/tdd/stance.md`, rendered into CLAUDE.md),
     CLAUDE.md `#task-completion-workflow` and `#before-commit`, `dispatch-red-green`,
     `bsd-pass`, PROJECT_PROFILE `#agents`, process-v2, ORCHESTRATION and the overlays.
  2. **Cut 3, amendments in the clone only**, in the brief skill and ORCHESTRATION.
  3. **Cut 4, report once:** an agent reports in its final message; SendMessage only to ask or
     to say it is blocked. Sites include the ch-* overlays and any brief template.
  4. **Cut 5, the POP at merges and releases only:** ORCHESTRATION and any text that has the lead
     record a dispatch in the POP (the save-state command's step 1a, if rmx renders it).
  5. **Cut 6, MEH stays in the report:** `bsd-pass` ("SKETCHY and MEH become bug rows"),
     CLAUDE.md item 4, process-v2; a MEH gets a registry row only at a second sighting.
  6. **Cut 7, fold at release:** `scripts/checks/impressions-cap.sh` and its unit text: cap 80,
     folded once per release (a `release-deploy` checklist step); the ch-bsd overlay and
     template lines that say 50; `tests/test_gmd_anchor_parity.py` if it pins 50.
  Cut 2 (the limits) is chg-lc's code; leave the brief skill's limits item to it. Run the tests
  that read these texts once, as your final run (guards on, L609), in the background. Report
  once, in your final message.

limits: tool_calls=700 commits=40 lane_runs=40 active_min=480
- **A5 (2026-12-08, the lead; clone-only; the user: "add changes for the tests"): split the repo
  guards and run them by what changed**, on `fix-719` after A4. A change, one agent (test
  tooling and marks, no `src/` contract); summary section `#a5`, `kind: change`.
  1. **Two labels for the one `repo_guard` mark:** `guard_code` (the guard reads `src/` or
     `tests/`) and `guard_process` (it reads `workflow/`, `.claude/`, `docs/`, CLAUDE.md,
     PROJECT_PROFILE or the template texts); a guard reading both carries both. Relabel all 143
     (`scripts/repo-guards.py . HEAD <a file>` lists them). `tests/test_repo_guards.py`'s census
     fails a tree reader whose label does not cover what it reads (`scanner_nodes`), with a
     planted case each way.
  2. **Run by path overlap:** `scripts/repo-guards.py` adds a guard to a final run only when the
     branch's diff (`git merge-base master <sha>`..`<sha>`) touches a path under what the guard
     reads: a code-only diff gets the code guards it can break, a text-only diff the process
     guards. `LANE_GUARDS=all` adds every guard (nightly and release); `LANE_GUARDS=0` adds none
     (L609's earlier runs). Log line 2 names the diff base and how many were added and why.
  3. **Nightly, every guard on master:** the mini's nightly (the `rmxtest3` canary,
     `MINI_LANE_SLOTS`) runs with `LANE_GUARDS=all`, so drift no diff touched shows within a day.
  4. Texts follow: lane-verify item 2, CLAUDE.md rule 9, the conftest marker text,
     operating-rules `#lanes`. The release's full suite is unchanged.
  Tests through the lane scripts and `repo-guards.py` on throwaway repos: a code-only diff adds
  only code guards, a process-only diff only process guards, `all` adds every one, `0` none.
  Report the before/after guard count for three real recent branches (fix-g1, fix-719, red-cf2).
  Report once, in your final message.

limits: tool_calls=900 commits=60 lane_runs=60 active_min=600
