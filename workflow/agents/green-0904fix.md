---
gmd: "0.1"
id: agent-brief-green-0904fix
title: "Brief: green-0904fix (ch-builder, GREEN, Sonnet): the 0.90.4 fix round (0904-B1, 0904-B2, S1, S2, S3) and its master port"
tags: [agent-brief, green, release, 0.90.4]
metadata:
  node_type: brief
  created: 2026-12-01
---

# green-0904fix: GREEN for the 0.90.4 fix round {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[agent-brief-red-0904fix]]

You are green-0904fix, `ch-builder` in the **GREEN** role for major ch-bsd findings (L414/L415,
L426): make red-0904fix's tests pass. **Never change a test RED wrote**; a test you think wrong
goes to the lead (test, E line, reason) and you go on. Summary declares `kind: GREEN (major findings)`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0904fix`, branch `green-0904fix` at RED's
  head `79f1977d` (base `rel-0904` `4eccd37d`; RED commit `3345bcbb`). `origin/master` is
  `8e5f2fd8`. Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** RED's notes `workflow/implementation_summaries/red-0904fix-notes.md` (`#tests`, `#pins`,
  `#for-green`); bsd-0904 `#b1`, `#b2`, `#s1`, `#s2`, `#s3`
  (`git show origin/master:workflow/bullshit/2026-12-01-1419-bsd-0904-4eccd37d.md`); L426 in
  `origin/master:workflow/ledgers/rulings.md`.
- **Build on `green-0904fix`:**
  1. **B1:** the curator line's once-per-session dedupe (`cli/hub_cmds.py`
     `_curator_line_already_said`) applies only under the hook invocation; an explicit call always
     prints; `--drain` is never suppressed and prints every entry it drains.
  2. **B2:** the switch's unreadable-marker report (`cli/scan_cmds.py`) lands in
     `<rmx home>/switches/hook-reports.log` (rate-limited; no growth per prompt), and
     `rmx switch scan-prompt` status prints it. The unreadable marker still reads as absent.
  3. **S1:** one predicate (`stm.is_agent_message` or its successor) skips `<agent-message`,
     `<task-notification>` and `<cross-session-message` prompts for scan-prompt and memory recall.
  4. **S2:** fix the two false comments (`verbs.py` ~1005, `mcp.py` ~376: `CLAUDE_CODE_SESSION_ID`
     IS read, by `_curator_line_already_said`). S3 needs no src change (RED pinned it).
- **Port to master (L426):** branch `green-0904fix-master` from `origin/master`;
  `git merge --no-ff green-0904fix`; resolve every conflict to master's layout (the gate lives in
  `verbs.scan_prompt`, `cli/scan_cmds.py` stays master's adapter) and put B2's report in
  `verbs.scan_prompt` too. RED's tests go through the generated entry and must pass unchanged.
- **Run:** `tests/test_scan_prompt_dedup.py` plus the tests of every file you touch, once per
  branch at its committed sha, with `scripts/lane-mini.sh` in the FOREGROUND (Bash timeout 600000).
  Never `run_in_background` a lane and end your turn: a completion does not wake an idle agent
  (bug-487). Tallies from the log; failures compared by E line.
- **Known, not yours:** `./scripts/lint-gmd.sh` on `rel-0904` reports 5 dangling links in
  `workflow/implementation_summaries/fix-hooknoise.md` (registry rows live on master). Leave them.
  No registry, POP or ledger edits: those are the lead's.
- **Artifact:** both branches' commits; `workflow/implementation_summaries/green-0904fix.md`
  (each finding: the change, its tests with full node ids and tallies per branch; the port's
  conflicts and how each was resolved; the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`; tests under a short `mkdtemp()` root; every chmod restored.
- **Orient first:** a memory recall on the curator drain and hook stderr surfaces; context
  lookups on `cli/hub_cmds.py`, `cli/scan_cmds.py`, `switches.py`, `stm.py`, and on master's
  `verbs.scan_prompt`; a registry search on bug-157, bug-080, bug-256, bug-268; name what you found.
- **Time box:** 150 active minutes; report when done or blocked.

limits: tool_calls=400 commits=30 lane_runs=6 active_min=150

## Amendments {#amendments}

**2026-12-01, L430 (the user: Q182 = a):** the confirm ([[bsd-0904-confirm-a9453124]] `#b2-global`)
found B2 open at global scope: `hook-reports.log` sits in `<rmx home>/switches/`, the global
marker's own directory. The lead's test (`1f381df8` on `green-0904fix`, cherry-picked as
`b6ce1418` on `green-0904fix-master`) runs RED's B2 test at both scopes and pins the log at
`<rmx home>/switch-hook-reports.log`. Move the log there on both branches, correct
`switches.py`'s docstrings (`:21-25`, `:167`), keep the status reader following it, and run
`tests/test_scan_prompt_dedup.py` once per branch at the committed sha (foreground lane). Never
change the test. No further confirm round; report as text. {#amend-l430}

**2026-12-01, L432 (the user: Q185 = a, "then deploy"):** the change set at `6346b38a`
(`workflow/review-output/rel-0904-changeset.log` on master) failed three tests from the switch
on both branches: `tests/test_docs_generated.py::test_cli_tree_section_equals_its_render` and
`::test_check_mode_reports_drift_and_apply_fixes_it` (`docs/ARCHITECTURE.md`'s cli tree has
226 commands, the code 227: regenerate it with the script the section names), and
`tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]` (`cli/learn_cmds.py:switch_cmd`,
`switches.py:SWITCHES`, `switches.py:set_on` print `rmx` hints outside a class table: table
them with the existing helper, PATTERN hint-route-not-followed). Work on a branch `fold-0904b`
from `rel-0904` `6346b38a` (fetch it from `/Volumes/littlebig/refmatrix-rel-0904`) and on
`green-0904fix-master`. `_HINT_TABLES` / `_UNTABLED_HINTS` are in the test file: send the lead
the exact entry; the lead commits it on both branches. Re-test once per branch at the committed
sha (foreground): the three tests' files and the touched files' tests. Report as text and
SendMessage it before your final text (bug-491). {#amend-l432}

limits: tool_calls=550 commits=40 lane_runs=10 active_min=300
