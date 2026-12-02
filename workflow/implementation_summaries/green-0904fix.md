---
gmd: "0.1"
id: green-0904fix
title: "green-0904fix GREEN summary: the 0.90.4 fix round (0904-B1, B2, S1, S2) on rel-0904 and its master port"
tags: [implementation-summary, green, release, 0.90.4, curator, switch, scan-prompt]
metadata:
  node_type: implementation-summary
  kind: "GREEN (major findings)"
  status: green-complete
  created: 2026-12-01
---

# green-0904fix GREEN summary {#root}

The brief (`workflow/agents/green-0904fix.md`), the report (`workflow/bullshit/2026-12-01-1419-bsd-0904-4eccd37d.md`,
anchors `#b1`, `#b2`, `#s1`, `#s2`, `#s3`) and L426 are on master, not on `rel-0904`. They are
cited by path here, because a wikilink would dangle on this branch. RED's notes are
`workflow/implementation_summaries/red-0904fix-notes.md`. No test RED wrote was changed:
`git diff --quiet 79f1977d -- tests/test_scan_prompt_dedup.py` is clean on both branches. {#lead}

- **kind:** GREEN (major findings), L414/L415, L426.
- **Branches:** `green-0904fix` (RED head `79f1977d`, GREEN commit `70018e09`);
  `green-0904fix-master` (from `origin/master` `e28867c8`, merge `bdc6129a`). {#branches}

## Orient {#orient}

- **Memory recall** ("curator status drain dedupe hook stderr discarded switch report"):
  `impression_bsd_scan_hook_stderr_is_not_a_surface` says that a report on the scan or recall
  hook path goes on the row or into a log a status command prints, never on stderr alone, and
  that the check is to run the generated command with its redirect.
- **Context lookups:** `cli/hub_cmds.py` `curator_status` / `_curator_line_already_said` (keyed
  on `CLAUDE_CODE_SESSION_ID` only, applied with `--drain`); `cli/scan_cmds.py` gate (stderr
  only); `switches.py` (no report surface); `stm.is_agent_message` (`<agent-message ` only);
  master's `verbs.scan_prompt` gate (stderr plus the call's warnings, which the CLI adapter
  sends to the same discarded stderr).
- **Registry:** bug-157 (the hook drained what it never showed; B1 recurs it); bug-080 (an
  unreadable `learn.off` and `learn-switch.log`, the precedent B2's log follows: under the rmx
  home, last 24 h shown by status); bug-256 / bug-268 (scan hook failures hidden by
  `2>/dev/null`, B2's family). {#orient-list}

## Changes {#changes}

- **B1** (`cli/hub_cmds.py`): `_curator_line_already_said(root, line, *, drain)` returns False,
  without reading or writing the state, unless `telemetry.invocation_source() == "hook"` and not
  `drain`. So the hook's line is still said once per change per session, an explicit call always
  prints, and `--drain` prints every entry it drains (and drains only what it printed, as
  before). {#b1}
- **B2** (`switches.py`, `cli/scan_cmds.py` on rel-0904, `verbs.scan_prompt` on master,
  `cli/learn_cmds.py`): `switches.say_hook_report(name, text)` keeps the report in
  `<rmx home>/switch-hook-reports.log` (moved there by L430, [[#l430]]; `report_from_hook`: `<epoch> switch <name>: <text>`,
  one line per distinct report per `HOOK_REPORT_EVERY_S` = 3600 s, read from a 256 KB tail) and
  also says it on stderr. If the log cannot be written, the stderr line says so. `rmx switch
  NAME` status prints the last 24 h of reports (`recent_hook_reports`: a count and the latest
  line), and an unreadable or malformed log is counted and said. The unreadable marker still
  reads as absent (the walk is unchanged). {#b2}
- **S1** (`stm.py`): `NOT_USER_PROMPT_PREFIXES = ("<agent-message ", "<task-notification>",
  "<cross-session-message ")`; `is_agent_message` matches any of them. That one predicate is read
  by `cli._resolve_query_env` (scan-prompt, memory recall), by `memory_cmds._stm_mod_agent` and,
  on master, by `verbs.scan_prompt`. Docstrings and comments at those sites say so. {#s1}
- **S2** (`verbs.py`, `mcp.py`): the two comments now say that no session *resolver* reads
  `CLAUDE_CODE_SESSION_ID`, and that the hook's curator dedupe does. S3: no src change (RED
  pinned it). {#s2}

## Census of sites {#census}

- **B1:** `_curator_line_already_said` has one caller (`curator_status`). The generated
  SessionStart and UserPromptSubmit curator segments run under `HOOK_ENV`, so both stay
  deduped. `CLAUDE_CODE_SESSION_ID` is read nowhere else in `src/`; `mcp.py` drops it.
- **B2:** the switch's unreadable-marker report has two sites, rel-0904's `cli/scan_cmds.py`
  gate and master's `verbs.scan_prompt` gate. Both now call `say_hook_report`.
  `cli/learn_cmds.switch_cmd` and `_switch_status` are explicit commands, so they keep their
  stdout and stderr reports. The other scan / recall hook stderr reports are CLASS-FIX
  0904-CF1's, not this round's (its OPEN.md row).
- **S1:** the prompt readers are `_resolve_query_env`, `memory_cmds._stm_mod_agent` (via
  `HookEnvelope.is_agent_message`) and master's `verbs.scan_prompt`. All three ask the one
  predicate. `admin_cmds` and `focus_cmds` read envelopes for rule loads and focus capture,
  not for a search. {#census-list}

## Tests {#tests}

The test set is `tests/test_scan_prompt_dedup.py` (RED's file), `tests/test_learn_switch.py`
(`learn_cmds.py`'s other tests) and the seven `curator status` CLI tests in
`tests/test_verb_actions.py` (`test_cli_drain_form_prints_the_summary_within_limit_and_keeps_what_it_did_not_show`,
`test_cli_drain_removes_exactly_the_files_it_printed`,
`test_cli_drain_that_printed_more_leaves_the_rest_in_the_spool`,
`test_cli_drain_token_from_a_status_json_file`,
`test_cli_status_json_emits_the_token_and_entries`,
`test_drain_behind_an_oversized_head_file_reports_what_it_kept_on_stderr`,
`test_the_race_status_hook_drain_new_flush_old_token`). The `verbs.py` / `mcp.py` /
`cli/__init__.py` / `memory_cmds.py` edits are comments and docstrings only. The S1 behaviour
they describe is covered by RED's `test_an_agent_message_prompt_gets_no_injected_context`. {#test-set}

| branch | sha | log | tally |
|---|---|---|---|
| `green-0904fix` | `70018e09` | `workflow/review-output/green-0904fix-g1.log` (mini, rmxtest1) | 66 passed in 50.81s |
| `green-0904fix-master` | `bdc6129a` | `workflow/review-output/green-0904fix-master-g1.log` (mini, rmxtest1) | 66 passed in 52.17s |

{#tally}

RED's eight tests, each passing on both branches, with no failure to compare by E line:
`tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[scan-prompt-task-notification]`,
`[scan-prompt-cross-session-message]`, `[memory recall-task-notification]`,
`[memory recall-cross-session-message]`;
`::test_an_explicit_in_session_curator_status_always_prints`;
`::test_an_in_session_curator_drain_prints_every_entry_it_drains[agent]`, `[hook]`;
`::test_an_unreadable_switch_marker_is_reported_where_the_hook_keeps_it`. The S3 pins
`::test_the_scan_prompt_switch_pauses_only_the_hook_entry[store]` and `[global]` also pass. {#red-tests}

## The master port {#port}

`git merge --no-ff green-0904fix` on `green-0904fix-master` reported conflicts in
`cli/__init__.py`, `cli/hub_cmds.py`, `cli/learn_cmds.py`, `cli/memory_cmds.py`,
`cli/scan_cmds.py`, `stm.py`, `switches.py`, `tests/test_scan_prompt_dedup.py` and
`workflow/implementation_summaries/fix-hooknoise.md`. The merge base is `ed83e448`, because rel-0904's commits are
cherry-picks of master's. They were resolved as follows:

- `tests/test_scan_prompt_dedup.py`, `hub_cmds.py`, `learn_cmds.py`, `stm.py`, `switches.py`:
  master's copy is byte-identical to rel-0904's base `4eccd37d` (`git diff --quiet`), so the
  branch's copy (base plus this round) was taken.
- `cli/__init__.py`, `memory_cmds.py`: master's copy, plus the round's patch
  (`git diff 4eccd37d green-0904fix | git apply -3`); applied cleanly.
- `cli/scan_cmds.py`: master's copy. It stays master's adapter, and rel-0904's gate hunk is
  dropped. B2's report went into `verbs.scan_prompt`'s gate (`say_hook_report`, and the call's
  warning kept).
- `fix-hooknoise.md`: master's copy (its registry anchors live on master).
- The diff `origin/master..bdc6129a` is exactly the round's src files, RED's test file and RED's
  notes. The auto-merged files (`telemetry.py`, `instructions.py`, `test_verb_parity.py`,
  `tools/split_maps/cli.json`) show no diff from master. {#port-list}

## Self-audit {#self-audit}

```
SA-1 real:     B1/B2/S1 through the generated entries on throwaway stores: RED's tests (lane
               logs above). B2's rate limit, run for real on a throwaway RMX_HOME
               (mktemp under /private/tmp/claude-501), 50 calls then one at +3601 s:
               "2 written of 51" and two log lines "<epoch> switch scan-prompt: marker
               UNREADABLE (x)"; recent_hook_reports -> 2
SA-10 power:   RED's: each FAILED row of red-0904fix-notes #table at 3345bcbb (e.g.
               test_an_in_session_curator_drain_prints_every_entry_it_drains[agent]:
               "0904-B1: `status --drain` (agent) drained 3 entr(ies), printed none of ...");
               S3 at RED's mutant de1ec9fd. GREEN wrote no test.
SA-8 handoff:  the rate limit and the 24 h status window have no test of their own (run once
               above): the lead's call. The other scan/recall hook stderr reports ->
               CLASS-FIX 0904-CF1 (OPEN.md row). The known 5 dangling links in
               fix-hooknoise.md on rel-0904 are untouched (brief).
```

{#self-audit-body}

## L430 fold: the log leaves the marker directory {#l430}

The confirm (`workflow/bullshit/2026-12-01-1744-bsd-0904-confirm-a9453124.md` `#b2-global`,
on master) found B2 still open at global scope. The log sat in `<rmx home>/switches/`, which is
the global marker's own directory, so an unreadable global marker took the log with it. L430
(Q182 = a) moved it to `<rmx home>/switch-hook-reports.log`, beside bug-080's
`learn-switch.log` and outside every marker directory. The lead's test runs RED's B2 test at
store and global scope (`1f381df8` on `green-0904fix`, `b6ce1418` on `green-0904fix-master`)
and was not changed. {#l430-why}

- **Change:** `switches.HOOK_REPORTS_NAME = "switch-hook-reports.log"`. `hook_reports_log()`
  returns `rmx_home() / HOOK_REPORTS_NAME`, never under `DIR_NAME`. The module docstring and the
  `hook_reports_log` docstring say why. The status reader (`recent_hook_reports`, via
  `hook_reports_log()`) and the gates (`say_hook_report`) follow the new path without edits; the
  comment in `cli/learn_cmds.py` is updated. Commits: `12fab8f1` on `green-0904fix`, cherry-picked
  as `2b980e7d` on `green-0904fix-master`.
- **Census:** `hook_reports_log()` is the one place the path is built. A `grep -rn` of
  `src/` for `switches/hook-reports` and `hook-reports.log` (minus the new name) finds no
  other site.

| branch | sha | log | tally |
|---|---|---|---|
| `green-0904fix` | `12fab8f1` | `workflow/review-output/green-0904fix-l430.log` (mini) | 43 passed in 50.86s |
| `green-0904fix-master` | `2b980e7d` | `workflow/review-output/green-0904fix-master-l430.log` (mini) | 43 passed in 51.97s |

{#l430-tally}

```
SA-1 real:     the B2 test at both scopes through the generated entry, redirect included
               (tallies above)
SA-10 power:   the lead's 1f381df8 / b6ce1418 test (written against the old path; the confirm's
               #b2-global is its seen-failing evidence)
SA-8 handoff:  none new
```

{#l430-audit}

## L432 fold: the switch hints tabled, the cli tree regenerated {#l432}

0.90.4's change set at `6346b38a` failed three tests that come from the switch, on both
branches. The first two were `tests/test_docs_generated.py::test_cli_tree_section_equals_its_render`
and `::test_check_mode_reports_drift_and_apply_fixes_it`: `docs/ARCHITECTURE.md` listed 226
commands while the code has 227. The third was
`tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`: `cli/learn_cmds.py:switch_cmd`,
`switches.py:SWITCHES` and `switches.py:set_on` printed `rmx …` routes outside a class table
(PATTERN hint-route-not-followed). {#l432-why}

- **Change:** `switches.SWITCH_LINES` holds three classes. `pauses-scan-prompt` is the status
  "pauses:" line and the value of `SWITCHES["scan-prompt"]`. `marker-body` is the `<name>.off`
  file's body. `flip-unrecorded` is `switch_cmd`'s ClickException when the flip line cannot be
  appended. Each is printed only through `switches.switch_line(cls, **fields)`, the shape of
  `hooks.GIT_HOOK_LINES` / `_git_hook_line`. `SWITCH_CLASSES = tuple(SWITCH_LINES)`. The
  marker body is byte-identical to before. `docs/ARCHITECTURE.md`'s cli tree is regenerated by
  `scripts/gen-cli-tree.py` on each branch from that branch's code: 227 commands on
  `fold-0904b`, and 230 on `green-0904fix-master`, which also has `rmx verb run`. `--check`
  reports "ok" on both.
- **Census:** an AST scan of `switches.py` and `cli/learn_cmds.py` with the census's rule finds
  hints only in `switches.py:SWITCH_LINES`. The lead registered the table in `_HINT_TABLES` and
  wrote its following test, `tests/test_scan_prompt_dedup.py::test_every_switch_hint_works`
  (derived from `SWITCH_CLASSES`, plus a planted class). No test was edited by this builder.
- **Commits:** `f2e43274` on `fold-0904b` (from `6346b38a`), with the lead's test `2f1152e1` on
  top. On `green-0904fix-master` the change is `10d2da92` (`f2e43274` cherry-picked, then the
  cli tree re-rendered from master's code), with the lead's test `123d1d8b` on top.

| branch | sha | log | tally |
|---|---|---|---|
| `fold-0904b` | `2f1152e1` | `workflow/review-output/fold-0904b-l432.log` (mini) | 234 passed in 227.71s |
| `green-0904fix-master` | `123d1d8b` | `workflow/review-output/green-0904fix-master-l432.log` (mini) | 234 passed in 230.62s |

Each run covers `tests/test_docs_generated.py`, `tests/test_hooks_reproducible.py`,
`tests/test_scan_prompt_dedup.py` and `tests/test_learn_switch.py`. {#l432-tally}

```
SA-1 real:     scripts/gen-cli-tree.py --check -> "ok: docs sections match their render"
               on each branch; switch_line('marker-body', name='scan-prompt') printed the old
               marker text; the routes run through the lead's test (tallies above)
SA-10 power:   the three failures at 6346b38a named by L432 are the seen-failing evidence;
               the lead's test carries its own planted class
SA-8 handoff:  none
```

{#l432-audit}
