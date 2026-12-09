---
gmd: "0.1"
id: bsd-cf2-e93951db
title: "ch-bsd shared-code pass of CF2 (0930-CF1's class fix) d581c7f9..e93951db: NO-GO, 1 BULLSHIT (a generated hook call the judge cannot see, and no check fails for it), 3 SKETCHY, 4 MEH"
tags: [ch-bsd, report, shared-code-pass, class-fix, cf2, 0930-cf1, generated-config, bsd-pass]
metadata:
  node_type: report
  created: 2026-12-08
---

# bsd-cf2: shared-code pass of CF2, d581c7f9..e93951db {#root}

rel: implements -> [[agent-brief-bsd-cf2]]
rel: evidence-for -> [[2026-12-07-pattern-generated-config-ahead-of-runtime#class-fix]]
rel: contradicts -> [[refmatrix/adr-0007-instruction-architecture#served-by-its-runtime]]
rel: contradicts -> [[task-cf2-generated-config-ahead-of-runtime#failure-schema]]

Written 2026-12-08T21:48-0800 by bsd-cf2 (`ch-bsd`). Range `d581c7f9..e93951db`: red-cf2
`6c77a13f`..`047a7e0d` (merged at `e8141ca8`), green-cf2 `05545327`..`e93951db` (run of record
`green-cf2-final2` at `c942df58`: 1052 passed, 1 xfailed, guards on). Read on branch `bsd-cf2`
at `f97a632d` (`e93951db` plus the brief). Probes ran the clone's CLI (a script at
`<scratchpad>/cbin/rmx` that imports the clone's `src/` under `.venv-eval`) and the deployed
0.93.2 (`~/bin/rmx`, symlinked into a throwaway HOME) on COPIES of the dev tree's generated
config (`.claude/`, `.git/hooks/post-*`, `.refmatrix/CLAUDE.md`, the search scripts and the user
pair) under throwaway HOMEs, and on a copy of the live `hook_failures.jsonl` and its report
state. No live store, daemon or memory dir was read through `rmx` or written. Three lane runs
(mini, `LANE_GUARDS=0`, mutants only): `bsd-cf2-mut-ma`, `-mb`, `-mc` in this clone's
`workflow/review-output/`. {#lead}

**Verdict: NO-GO.** One BULLSHIT holds the merge: the class is not closed. The generated
PostToolUse `sync --enqueue-only -f` call (every Edit and Write) runs `rmx` from inside a
`python3 -c` string, so `shell_calls.rmx_calls` never sees it, and R8, the class fix's bypass
check, cannot fail for it: a mutant that renames its flag to one no runtime has passes all 16
tests of `tests/test_capabilities.py` ([[#b1]]). Its consequence alone is SKETCHY; it is raised
by an independent recurrence of a recorded mechanism (a class fix whose check is a hand list
misses a site). The fix is small: make that call visible and make R8 enumerate every entry.
The rest of the class holds on the real config and the real deployed runtime ([[#q1]]).
0930-CF1 closes on the merge sha once B1's fold lands and its confirm passes. {#verdict-lead}

## Orient {#orient}

- **Recall** ("generated config names a capability the executing runtime lacks; deployed rmx
  version skew"): `feedback_deploy_tree_is_the_runtime` (`~/bin/rmx` is a symlink to
  `~/refmatrix/.venv/bin/rmx`, which decides `runtime_manifest`'s in-process case: it resolves
  to the same file, so a deployed `--check` answers itself), and
  `impression_bsd_gate_in_an_artifact_no_deploy_step_rerenders` (installed != rendered drifts
  unseen without a `--check`). `impression_bsd_scan_hook_stderr_is_not_a_surface`: the
  capability lines go to stdout and SessionStart problems to a counted row, not stderr alone.
- **Impressions SA-6, SA-10 and the window:** `imp-class-fix-per-function-is-a-hand-list`
  (bsd-0900-r1 B2) is [[#b1]]'s recorded mechanism; `imp-census-at-the-base` (a rule landed
  after the branch's base) shaped [[#s2]]; `imp-unknown-builtin-reads-fail` (680) is what Q4
  probes.
- **PATTERN files:** `2026-12-07-pattern-generated-config-ahead-of-runtime` (this class; it
  names 680-B1 since `1e35345e`, see [[#s3]]).
- **Registry:** `generated-config` rows bug-492 (`recurring`, this class's live sighting, closes
  with CF2), bug-448 and bug-592 (G14 keeps them; GREEN's reading holds: project scripts, not
  usage errors), bug-624 (closed by 26.5: R10 walks the templates with 0 misses, re-walked at
  the trial merge: 131 template calls, 0 misses), bug-650, bug-651, bug-664 (other classes).
  bug-528 (`_said_rows`' sum missing a kind) is [[#s1]]'s recorded mechanism. No row names the
  hidden enqueue call.

## The brief's four questions {#questions}

### Q1. Is the class closed? {#q1}

**No, one site is not ([[#b1]]). Every other entry the census names is judged, at install, at
`--check` and at SessionStart, and a miss is said once with its route.**

- **The deployed 0.93.2 as the hook runtime** (throwaway HOME, `$HOME/bin/rmx` -> `~/bin/rmx`),
  the clone's `--check` over a copy of the dev tree's config: exit 1, `rmx hooks: the runtime
  …/h1/bin/rmx could not say what it serves (`version --json --cli` exited 2: Error: No such
  option '--cli'.; a release from before CF2 cannot answer it), …: `rmx install-hooks --check`
  passes once it answers`; summary `233 rmx call(s) unchecked; 7 mcp__rmx__ tool(s) named, the
  mod at /Users/tholley/refmatrix/mod serves 7`. `--apply` says the same line and exits 0.
  The 0.93.2 SessionStart says nothing of CF2's: the window the spec accepts. GREEN's SA-1
  reproduces.
- **A CF2 runtime over the same real config:** `233 of 233 rmx call(s) served` (32 settings
  calls, 4 git hooks, the search script's `"$RMX" grep -E --limit 3`, 5 check units, 191 body
  routes in 19 installed files); 77 agent tool names, 7 distinct, all served by the deployed
  mod. No false miss.
- **An older CF2 runtime** (the clone less `handoff nudge`, the `--event check` choice and the
  `fixed-is-reachable` builtin) under a config regenerated into the copy: `--check` and
  `--apply` (exit 0, written) name all three, the body route `~/.claude/commands/save-state.md:22`
  beside the hooks. The generated UserPromptSubmit `handoff nudge` entry ×3, then the
  generated SessionStart entry: ONE `cli-command` line `has no command `rmx handoff nudge`
  (PostToolUse, UserPromptSubmit); 3 calls rejected since …` and one `cli-option` line for the
  choice and the builtin; the second SessionStart is silent; the state holds `skew: 3` and
  `capability_said`. The older runtime's own `--apply` refuses the table (`unknown builtin`,
  nothing written).
- **The hole:** the census of the real render, entry by entry, finds one rmx-managed entry whose
  `rmx` call `rmx_calls` returns nothing for: the PostToolUse `Edit|Write|MultiEdit|NotebookEdit`
  `sync enqueue` (`calls: []`, its call is `subprocess.run(['rmx','sync','--enqueue-only','-f',p])`
  in a `python3 -c` string). The other five entries with no call run scripts (walked as scripts,
  or the project's own). [[#b1]].

### Q2. The master tests GREEN changed {#q2}

**None of the state changes hides a failure in the cases as written; the `_failure_row` change
moved the said-once-across-releases family off usage-error rows, and the one cross-release state
CF2 creates re-says rows ([[#s1]]).**

- `iu.check` / `test_composition.check` give `CLAUDE_CONFIG_DIR` a config that loads a mod with
  this release's schema. `modctl.settings_path` is the only reader of that variable in `src/`
  (grep), so only the runtime leg's mod part moves; `user_commands_dir()` reads `Path.home()`,
  so the artifact leg's user pair is unchanged; the served set is the real schema, so a
  `tool-unserved` miss still fires. A state change, not a weaker check.
- `test_every_git_hook_hint_works[*-unreadable]`: fixed in `check_all` (one line per unreadable
  file); the artifact leg still fails the run.
- `test_failures_allow_and_are_counted[old-rmx]`: the old dispatcher's `No such command 'rules'`
  row is said once as `rmx hooks: 1 call rejected as usage errors … (last: <hook>: <cause>)`
  instead of `dispatcher failed`. The hook and cause stay on the line; Q-d (L545) rules it.
- `_failure_row` (9 cases of `test_a_failure_row_is_said_once_across_releases` and
  `test_a_failure_line_names_its_newest_row`): the planted cause is now a non-usage error. The
  existing states (0.89.1, a 0.89.1 rollback, a cut file, every kind) predate `skew`, so nothing
  failing was hidden; but no case now holds a usage-error row across releases, and R4's
  `state-0.93` is the forward direction only. The reverse direction re-says ([[#s1]]).
- `test_retired_checks_are_gone`: moved to click's `Invalid value for … is not one of` line,
  still asserting non-zero (127) and the kept builtins. Nothing hidden.

### Q3. The two spec mutants GREEN did not run {#q3}

**Both are killed by RED's rows, on their stated reasons.**

- `ma` (`ad2d1ed1`, the compile judges the hook runtime: `_check_builtins` takes the hook
  runtime's `rules builtin` choices): `bsd-cf2-mut-ma`, 1 failed, R5: `--apply says no miss line
  … Error: rmx install-hooks: refused 1 instruction unit problem(s); nothing was written: …
  unknown builtin: 'rmx rules builtin fixed-is-reachable': this rmx (0.93.2) has no such
  builtin`.
- `mb` (`96bbbf57`, `installed_body_needs` walks the packaged agents and commands):
  `bsd-cf2-mut-mb`, 1 failed, R9: `no line names each dead route ['task pop at
  .claude/commands/stash-pop.md:19', 'planted-edit at .claude/commands/detour.md:29']`.

GREEN's 25 mutant logs (its clone, `green-cf2-mut-m1..m25`) were read: each failed on its
killing node (m15 survived R1; killed by tests/test_capabilities.py::test_a_served_option_form_is_no_miss E AssertionError: a served `=` value or cluster is read as a miss (1)).

### Q4. 680-B1's part that CF2 takes {#q4}

**Holds in a CF2 runtime.** `rules builtin fixed-is-reachable` on the older runtime: exit 127,
`Error: Invalid value for '{open-findings|pop-in-commit|registry-row|seen-failing}':
'fixed-is-reachable' is not one of …`; the clone's `rules builtin nope`: 127; `rules builtin`
with no name: 2 (no unit runs that). `rmx rules check --on commit` in the copy, the older runtime
first on PATH: `fixed-is-reachable could not run … (exit 127: Error: Invalid value for …)`,
never `fail`; its `check_failed` row's cause `skew 0.13s`; the next step `the commit was not
made: fix, stage the fix, … ; 1 check(s) could not run because the rmx that ran them lacks the
builtin each names: `rmx install-hooks --check` names each` (the mixed case: the copy's
`scripts/checks/*.sh` are absent, so six others are `cannot-start`). The compile refusal: the
older runtime's `--apply` exits 1 naming the unit and `this rmx (0.93.2) has no such builtin`,
the table byte-equal. Deployed 0.93.2 still exits 1 (`no builtin check 'nope'`), read `fail`:
the window, and 680-B1's own site stays the deploy step's, as ruled.

## Findings {#findings}

### BULLSHIT B1: the generated sync-enqueue call is invisible to the judge, and the class fix's bypass check cannot fail for it {#b1}

**File:** `e93951db:src/refmatrix/hooks.py:395` (`_claude_hook_block`) `"rc=[subprocess.run(['rmx','sync','--enqueue-only','-f',p]).returncode "`,
introduced by `48b1f088` (init); the check: `e93951db:tests/test_capabilities.py:261`
(`<module>`) `_KNOWN_CALLS = ("scan-prompt", "memory recall", "handoff nudge", "handoff agent",`.
Census: rmx-managed entries whose `rmx` call `rmx_calls` cannot see: 1 at `e93951db` (of 37
entries, 4 git hooks, 3 search scripts).

**What:** CF2's one judge reads calls through `shell_calls.rmx_calls` (a bare `rmx` word, or a
`$RMX` bound to it). The PostToolUse entry generated for every Edit, Write, MultiEdit and
NotebookEdit enqueues the edited paths by running `rmx` from a `python3 -c` string. `config_needs`
and `render_needs` return no need for it, so `--check`, `--apply` and D4 never judge it. R8
("every rendered rmx call is in its own manifest") checks a floor of ten known names; `sync` is
met by `sync --flush-queue` and `sync --since`, so R8 cannot fail for this call.

**Why it's bullshit:** the class fix claims every generated entry (PATTERN `#class-fix`: "a
generated entry that names a runtime capability … is checked against the runtime that will
execute it … plus a check with a planted must-fail case"; ADR 0007 `#served-by-its-runtime`:
"every `rmx` call in the hook config"). Mutant `mc` (`5e105f4f`: the list's flag renamed
`--enqueue-onlyX`, which no runtime has): `bsd-cf2-mut-mc`, **16 passed** (all of
`tests/test_capabilities.py`, R1, R2, R5-R11 and GREEN's three). Such a change would reach the
deploy window unnamed at `--check`, `--apply` and SessionStart's static leg; only the run-time
`skew` reading would say it, as a usage-error line with no route.

**Consequence:** none today (every runtime has `sync --enqueue-only -f`). By consequence it is
SKETCHY (a guard that cannot fail for the property it claims). The level comes from the pattern.

**Evidence:** Q1's per-entry census (`calls: []` for that entry, the python list printed beside
it); the mutant log above.

**Fix:** one agent, the area's owner (green-cf2), before the merge: make that call a form the
judge reads (a shell loop over the paths python prints, calling `rmx sync --enqueue-only -f
"$p"`; `xargs rmx …` is not a call `rmx_calls` sees either), or teach `rmx_calls` the
`subprocess.run(['rmx', …])` list form; and make R8 enumerate instead of floor: every
rmx-managed settings entry, generated git hook and search script yields at least one call or is
on a named exempt list with its reason, with a planted entry that calls `rmx` from `python3 -c`
and must fail. One confirm by probe (shared code: `hooks.py`).

**Recorded mechanism:** INDEPENDENT RECURRENCE of `imp-class-fix-per-function-is-a-hand-list`
([[bsd-0900-r1-e01aaa82#b2]], 2026-11-30: a class fix whose check was derived from one
function's hand list left another function's sites unchecked; low consequence, BULLSHIT by
pattern). Here the check is a hand-listed floor and the missed site is another call form. One
level up: SKETCHY to BULLSHIT.
**Self-audit question:** SA-3 (census of callers and siblings: the generator's call forms), SA-6
(the guard can fire: R8 cannot, for this site).
**Prior knowledge:** `2026-12-07-pattern-generated-config-ahead-of-runtime#class-fix`
(2026-12-07); reach: brief (green-cf2's and red-cf2's briefs name the PATTERN file); class:
check-gap.

### SKETCHY S1: a rollback across CF2, and the roll-forward after it, say already-said failure rows again {#s1}

**File:** `e93951db:src/refmatrix/instructions.py:3594` (`failure_report`) `new_state[kind] = sum(1 for k in kinds if k == kind)`
with `e93951db:src/refmatrix/instructions.py:3538` (`_said_rows`) `return n("rows") if n("rows") == known else two`.

**What:** CF2 rewrites the stored per-kind counts under the new reading (usage-error rows leave
`handoff`/`agents` for `skew`). A 0.93 reader's sum of its own kinds then misses `skew`, so it
falls back to `dispatcher + capture` and says the rest again; it carries `skew` as found, so
CF2's reader after it sums a stale `skew`, falls back the same way and says them again.

**Evidence:** on the real deployed 0.93.2: the copy whose SessionStart CF2 had just said (`3
calls rejected`, state `skew: 3, rows: 3`), run through 0.93.2's generated SessionStart entry:
`rmx handoff: 3 compaction hook failures since 2026-12-08T21:35:08-08:00 …`, said again. On a
copy of the live `hook_failures.jsonl` (650 rows) and its state: CF2 first, 175 rows read as
`skew`, nothing said again (the forward case holds); then 0.93.2's reader: 4 lines re-saying 239
rows (`dispatcher failed 179 times`, `4 compaction hook failures`, `6 reports`, `50 hook command
failures`); then CF2 again: the same 4 lines a second time.

**Why it matters:** noise, once per transition: an operator after a rollback reads old failures
as new. ADR 0007 `#amend-15` says "a row that is read under a new kind is never said again"
(line 1260) and the spec's D4b "A rollback therefore reads a position in the file it reads"
(line 322); both are false across a rollback, and 33.2 builds on D4b. `_said_rows`' own
docstring treats a rollback as a designed case (0.89.1).

**Fix:** text first, before the merge: scope both sentences to the forward direction, or fix the
code (write the legacy per-kind keys under the written kinds so an older reader's sum equals
`rows`, and read a `rows` that equals the non-`skew` sum as current); a cross-release case of
usage-error rows in `_SAID_ONCE_CASES` either way. Owner: 33.2's GREEN, which owns `said_total`
and the rollback property (D4b), or green-cf2 if the lead folds it.

**Recorded mechanism:** INDEPENDENT RECURRENCE of bug-528 (`_said_rows`' sum missing a kind, so
rows are said again; fixed `db239847`), here across releases. Base MEH (one noisy report per
transition), one level up: SKETCHY.

### SKETCHY S2: at the merge, R10's unlabelled `repo_guard` fails master's guard census {#s2}

**File:** `e93951db:tests/test_capabilities.py:371` (`<module>`) `@pytest.mark.repo_guard`.

chg-guards (`0922c370`, merged `af738c29`, after CF2's base `d581c7f9`) requires every
`repo_guard` to carry `code` and/or `process` labels covering what it reads. A trial merge of
`af738c29` into `e93951db` (clean, no conflict) and `scripts/repo-guards.py`'s census:
`{'tests/test_capabilities.py::test_no_packaged_body_names_a_route_its_release_lacks': "no
label: repo_guard('code', 'process'), one or both"}`; with `code` alone: `reads
src/refmatrix/templates/**.md …, a process path`. So `test_every_repo_wide_scanner_carries_the_
repo_guard_mark` goes red on master at the merge, and GREEN's run of record, on its own base,
could not see it. **Fix:** one line in the merge commit, `@pytest.mark.repo_guard("code",
"process")` (it reads the templates and runs the CLI's manifest), and the merged sha's guards
run once. Related: `imp-census-at-the-base`.

### SKETCHY S3: the spec's text names a flag that does not exist and a gap that is closed {#s3}

- `task-cf2-generated-config-ahead-of-runtime` `#q-a` (line 494): "It does not refuse unless
  given `--allow-skew`". No such flag exists; D3 and the build write and say, exit 0 (GREEN's
  spec issue 2 says so; the text was not changed).
- `#amend-680b1` (line 488): the PATTERN's sightings list "does not name it yet"; it names
  680-B1 since `1e35345e`.

Misleading documentation (`bsd-pass` `#docs`): the text is fixed before the merge (the lead or
arch-cf2a).

### MEH M1: every `rmx` invocation now imports `refmatrix.checks` {#m1}

`rules builtin`'s `_BuiltinName(_builtin_names())` is built when `admin_cmds` is imported, so
every CLI start (every hook call) imports `checks`: `-X importtime` 2951 µs cumulative, absent
from the 0.93.2 import. Lazy choices (read in `cli_manifest` and at convert time) would avoid it.

### MEH M2: D4's SessionStart cost is at its goal, not under it {#m2}

GREEN measured 46, 50 and 55 ms against the spec's "under 50 ms" and reported it as open. My
probe's whole SessionStart entry on the older runtime: 0.35 s wall, most of it interpreter start.

### MEH M3: `modgen.tool_names` copies `_tools`' rule instead of `_tools` using it {#m3}

The spec says "the rule `_tools` uses …, made public"; `tool_names` is a second implementation
(`_tools` unchanged). They agree today; a change to one splits `served_tools` from what the mod
registers.

### MEH M4: in the window, `scripts/check-generated.sh` is red on the runtime leg {#m4}

It runs the dev interpreter's `install-hooks --check` under the real HOME, so until 0.94.0
deploys it fails closed (`runtime-unknown`) in the dev tree and every clone; briefs use it as a
gate (fix-cc). The line names why. The spec accepts a dev-venv `--check` red in the window but
does not name this script.

## Test discipline and the summaries' self-audit {#discipline}

- New file `tests/test_capabilities.py` is named for the feature; no round- or bug-named file;
  no patched `ping` or daemon state (no CF2 path calls a daemon); `[real-default]` waits ~3 s
  inside the real 30 s bound, the one test at the real default rule 6 allows. The older runtime
  is registered (`test_mock_registry.md`, red-cf2 row).
- GREEN's SA-1 reproduces (Q1's first bullet). SA-10: RED's E lines (red-cf2 `#tests`) and
  GREEN's 25 mutant logs read. SA-8: release-deploy step 6, bug-492's `fixed` row and 680-B1's
  closure are named with owners. The SA-1 run did not walk the render entry by entry, which is
  where [[#b1]] was.

## Carried over {#carried-over}

- **0930-CF1** (CLASS-FIX): not closed by this range yet; closes on CF2's merge sha once [[#b1]]
  is fixed and confirmed.
- **680-B1** (BULLSHIT): CF2's two cases hold in a CF2 runtime ([[#q4]]); the row closes on the
  deploy-step merge, as ruled. Open.
- **680-B2**, **i1g-early-B1**, **i1g-early-G1**, **g11a-B1**, **g11a-B2**, **265-B1**,
  **0902-r1-B1**: not in this range; open as recorded (bsd-g11a's confirm closed 0902-r1-B1 and
  g11a-B2 at `a3f9edca`; the lead persists those).
- **i1b3-r1-S3** (bug-333): `failure_report` still reads `hook_failures.jsonl` through
  `jsonl_ledger.read`, no reap; untouched. Open.
- The other handed-off SKETCHY rows (t02-r1-S4, 294a-r1-s-2, h1b-r1-S3/S4, 311r6-c-S1, m3-S1/S2,
  0890-r1-S1/S4, 0890-c-C1): not in this range. Open.

## For the lead to persist {#for-the-lead-to-persist}

| id | report | level | question | prior | reach | class | finding (one line) | consequence | owner / next | opened |
|---|---|---|---|---|---|---|---|---|---|---|
| cf2-B1 | [[bsd-cf2-e93951db]] | BULLSHIT | SA-3, SA-6 | 2026-12-07-pattern-generated-config-ahead-of-runtime#class-fix | brief | check-gap | the generated PostToolUse `sync --enqueue-only -f` runs `rmx` inside `python3 -c`, so the judge never sees it, and R8's hand-listed floor cannot fail for it (mutant mc: 16 passed) | a skew in that call reaches the window unnamed at `--check`, `--apply` and SessionStart's static leg (none today) | green-cf2, before the merge: a visible call form or `rmx_calls` reads the list form; R8 enumerates every rmx-managed entry with a planted python-wrapped one; one confirm by probe | 2026-12-08 |
| cf2-S1 | [[bsd-cf2-e93951db]] | SKETCHY (handed off) | - | - | - | - | a rollback across CF2 and the roll-forward each re-say already-said failure rows (0.93.2 probe; 239 live rows twice) | one noisy SessionStart per transition; ADR 0007 #amend-15 and D4b claim otherwise | 33.2's GREEN (said_total, the rollback key), text scoped before the merge | 2026-12-08 |

The finding record of cf2-B1 is `workflow/bullshit/findings/cf2-b1.md`. S2 is one line in the
merge commit; S3 is two spec sentences before the merge; M1-M4 stay in this report (L610).
Proposed impression memory (the lead writes it): `impression_bsd_class_fix_judge_sees_one_syntax`
"A class fix that recognises its sites by one syntax (a bare `rmx` word) is blind to a generator
that names the capability in another (a python subprocess list); its bypass check must enumerate
every site and fail on one it cannot read, not floor a list of known names."

## Verdict {#verdict}

NO-GO: 8 findings (1 BULLSHIT, 0 GATE, 3 SKETCHY, 4 MEH). B1 holds the merge (small: one call
form and R8's enumeration, then one confirm by probe). S2 and S3 are folded at the merge. After
B1's confirm, CF2 merges and 0930-CF1 closes on its merge sha.

## Confirm: pass 2 over e93951db..32418aae {#confirm}

Written 2026-12-08T23:02-0800 by bsd-cf2 under brief A1 (`242117ee`). green-cf2 `32418aae`
merged into `bsd-cf2` at `8a002639` (clean). Narrow (`bsd-pass` `#confirm`): cf2-B1 and the code
its fix touched (`hooks._claude_hook_block`'s edit enqueue, its new guard), bug-593, and a glance
at S1-S3. Probes in throwaway HOMEs and projects under the scratchpad (the config regenerated
with the merged code, `/bin/sh` = bash 3.2 and `/bin/bash`); one lane run (`bsd-cf2-c-mut-mc2`,
mini, `LANE_GUARDS=0`). GREEN's logs read in its clone: `green-cf2-a1-red`, `-mut-mc`,
`-final3`, `-final4`. {#confirm-lead}

**Verdict: GO.** cf2-B1 holds as fixed, and the fix also removes bug-593's cause. Two SKETCHY
texts and one MEH in the touched code, none holding the merge. **0930-CF1 closes on CF2's merge
sha.** {#confirm-verdict}

### cf2-B1: holds {#confirm-b1}

- **The call is read.** In a project regenerated with the merged code, `rmx_calls` gives the
  enqueue entry `('sync', '--enqueue-only', '-f', '$p')`; the rmx-managed entries with no
  visible call are the 5 that run scripts, each on the guard's exempt list; `--check` with a CF2
  runtime: `234 of 234 rmx call(s) served` (233 + the enqueue).
- **The guard fails its plant.** `test_every_rmx_managed_entry_names_a_call_the_judge_reads`,
  committed alone at `17f4f2c8` (`green-cf2-a1-red`): `[render]` and `[planted-python]` both
  failed, the enqueue named beside the plant.
- **mc is killed.** Rebuilt on the merged head as `1363fcae` (`--enqueue-onlyX`):
  `bsd-cf2-c-mut-mc2`, 4 failed, 14 passed: R8 (`test_every_rendered_rmx_call_is_in_its_own_manifest`),
  R7 (`a served install fails or says a miss (1): [… has no option or value `rmx sync
  --enqueue-onlyX` (PostToolUse) …]`) and GREEN's two served-install tests. GREEN's own
  `green-cf2-mut-mc` (`801628c7`) agrees: R8 failed.

### The touched code {#confirm-code}

Run through the generated entry as Claude Code runs it (`<shell> -c`, the envelope on stdin,
cwd the project), waiting for the backgrounded list:

| case | result |
|---|---|
| Edit, `a b.txt` (a space), `/bin/sh` and `/bin/bash` | `dirty.queue`: `…/p4/a b.txt`; no row |
| MultiEdit, `m one.txt` + an edit with `m two.txt` | both queued; no row |
| a Write envelope of 3 MB | queued in 0.21 s; no row |
| `tool_input` with no path | nothing queued; no row |
| not JSON | one row, `exit 1`, `json.decoder.JSONDecodeError: …` (pipefail keeps python's status) |
| a stub `rmx` failing `a-three` (exit 3) then `b-two` (exit 2) | one row, **`exit 2`**, stderr `Error: stub fails two` |

`J=$(cat)` is read before the backgrounded list, so the list has the envelope.

### bug-593: its cause is gone {#confirm-bug593}

The same `space` envelope through the entry rendered at `e93951db` (python reading stdin inside
`( … ) & disown`): one row, `exit 1`, `json.decoder.JSONDecodeError: Expecting value: line 1
column 1 (char 0)`, nothing queued: bug-593's exact row. Through the merged entry: queued, no
row. A copy of the live `hook_failures.jsonl`: 50 `sync enqueue` rows, all that error, from
2026-12-06 16:25:53 to 18:39:57. The registry row is `withdrawn: never reproduced` with a
guessed cause; it is now reproduced: the lead reopens it as fixed by the merge (cause: an
asynchronous list without job control reads `/dev/null`; the first `) & disown` in `hooks.py`
is `653476fc`). The one other backgrounded entry (the SessionStart primer) reads no envelope, and
the generated `post-rewrite` reads its stdin before it backgrounds.

### SKETCHY C-S1: the loop keeps the last failing status, and two comments say the worst {#confirm-s1}

`8a002639:src/refmatrix/hooks.py:408` (`_claude_hook_block`) `"rmx sync --enqueue-only -f \"$p\" || s=$?; done; exit $s; }")`,
introduced by `81efefb7`. The comments at lines 390 ("exits with the worst `rmx sync` status,
as before") and 414, and green-cf2's summary ("the worst status kept"), say worst; the old code
was `max(rc)`. The stub probe recorded `exit 2` after a 3. The row is counted either way and the
report says its stderr, not its exit, so only the row's `exit` field is affected. Fix in the
merge or as a one-line fold: `|| { r=$?; [ "$r" -gt "$s" ] && s=$r; }`, or the comments say
"last". Misleading text (`#docs`).

### SKETCHY C-S2: S1's new text names usage-error rows; a rollback re-says rows of every kind {#confirm-s2}

ADR 0007 `#amend-15` ("a rollback across CF2 and the roll-forward after it still say usage-error
rows again") and spec D4b ("say usage-error rows again") name the wrong rows. The older reader
falls back to `dispatcher + capture` and says every row past it: on the live copy that was 239
rows (`dispatcher failed 179 times`, 4 handoff, 6 report, 50 hook), almost none of them usage
errors. The cause clause is right. Text: "say again every row past the `dispatcher` and
`capture` counts", before the merge (33.2's GREEN tests from it).

### MEH C-M1: the new guard counts an entry, not its calls {#confirm-m1}

`_blind_entries` passes an entry that yields at least one need, so an entry with one visible
call and one python-wrapped call passes; and an entry is exempt when its command contains an
exempt name anywhere. No such entry exists today. (The census bsd-cf2 asked for has the same
shape.)

### S2, S3: folded {#confirm-folds}

S2: R10 carries `repo_guard("code", "process")`; `scripts/repo-guards.py` over the merged
`tests/`: 0 unmarked, 0 label gaps. S3: `#q-a` names no `--allow-skew`; `#amend-680b1` says the
PATTERN names 680-B1. GREEN's run of record: `green-cf2-final3` at `86cf7a20` (1234 passed, 1
xfailed, 2 failed in `test_docs_generated.py` on the stale README table) and
`green-cf2-final4` at `2f1bfd8d` (README regenerated: that file plus 144 guards, 979 passed, 1
xfailed); `86cf7a20..32418aae` changes only README and the summary.

### For the lead to persist {#confirm-persist}

- cf2-B1: `outcome: upheld`, `evidence: fixed 81efefb7` (the guard `17f4f2c8`; bsd-cf2's
  confirm `#confirm-b1`), closed when reachable from master.
- 0930-CF1: closes on CF2's merge sha.
- bug-593: reopened and fixed by the merge (cause above).
- C-S1 and C-S2: text or one line at the merge; otherwise bug rows (C-S1 green-cf2, C-S2 the
  text's author). C-M1 stays here (L610).

**Confirm: GO, 3 findings (0 BULLSHIT, 0 GATE, 2 SKETCHY, 1 MEH).** {#confirm-tally}
