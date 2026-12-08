---
gmd: "0.1"
id: impl-fix-g4
title: "fix-g4: row 6b's G4, STM capture quality (bug-103, bug-104, bug-233)"
tags: [implementation-summary, bug-fix, stm, focus, milestone, 0.94.0]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-08
---

# fix-g4: STM capture quality {#root}

rel: implements -> [[agent-brief-fix-g4]]
rel: implements -> [[6b-triage#resort-l599]]

Agent `fix-g4` (ch-builder), clone `/Volumes/littlebig/refmatrix-fix-g4`, branch `fix-g4`, base
master `21606cff`. **kind: bug fix** (a bug-fix group of three adjacent rows, one agent, no red
run, L413-L415). Fix `84960a77`; a test-only fix `f85aac0a`. {#lead}

## Orient {#orient}

- **Memory recall** (STM capture, junk refs, subagent focus): `feedback_stm_capture_is_a_memory_path`
  (no silent drop on capture: it set the count-and-print shape below),
  `project_stm_composite_and_focus_rebuild` (the rebuild replays the ring, so it must skip what
  the record skips). The mod's recall timed out (daemon busy); `scripts/rmx-master` answered.
- **Context lookups:** `stm._extract_refs` / `_PATH_RE` (the truncation), `is_junk_ref` (shape
  gate only), `stm_capture.tool_event_fields` (the Bash refs site), `observe` (the milestone
  loop), `shell_calls.calls` (plain vs dispatch mode), `handoff._focus_digest`,
  `verbs._focus_context`, `_focus_topics`.
- **Registry by mechanism** (family `memory-session`): only the three rows are open. bug-318
  (the milestone rework, B3's "said in the milestone" lines this fix replaces), bug-381 / bug-384
  (dispatch mode's variable resolution, which the milestone reader did not use), bug-307 (the
  envelope's `agent_id` for subagents and teammates).
- **Withdraw first:** none can be: each was seen twice, the last on 2026-12-08 (L599), and each
  feeds the lead's digest, a memory path.

{#orient-body}

## The rows {#rows}

- **bug-104** (junk refs from inline scripts). A Bash call's refs are read from
  `stm_capture.command_ref_text(cmd)`: the simple commands' words (`shell_calls.segments`, heredoc
  bodies skipped), less an interpreter's inline-script argument (`python* -c` incl. `-Ic`,
  `node -e/-p`, `perl/ruby -e`, `osascript -e`); a shell's `-c` argument is read the same way.
  `stm._PATH_RE` gained `(?!\w)`: a ref ends where its word ends, so `s.replace(` is no longer
  `s.repla`. Test: `tests/test_stm_tool_detail.py::test_an_inline_scripts_body_is_not_a_ref_source`
  (7 cases: heredoc, heredoc with an argument, heredoc to a file, `-c` with a path argument,
  `.venv-eval/bin/python -Ic`, `bash -c` wrapping `python3 -c`, a pattern outside a script). It
  checks, through `rmx focus hook --event tool` on a `mkdtemp()` root, that the ring's refs are
  exactly the command-line paths and that no focus node is any script name whole or cut.
  {#bug-104}
- **bug-103** (agents' events in the lead's focus). The payload field is `agent_id`, read from
  real payloads: the lead's ring of 2026-12-08 tags 1,980 of its first 2,791 lines `origin:
  agent:<id>` from 16 agents, green-350's `0b8b0dc` commit among them (`agreen-350-796466370da30bbb`).
  The 2026-12-01 note "teammates carry no agent id" no longer holds; the leak was the readers. One
  predicate, `stm.is_own_event`, at every reader of the lead's focus: `Stm.record` (no graph
  ingest), `rebuild_focus` (skips them), `handoff._focus_digest` (`Stm.own_events()`),
  `verbs._focus_context` and `_focus_topics` (skip, line numbers kept), `events_n`; `input` and
  `say` lines of an agent now carry its origin. Test:
  `tests/test_stm.py::test_an_agents_events_stay_out_of_the_leads_focus_and_digest` (teammate and
  subagent ids, shell hook and verb transports): the agent's Read and its commit in its clone are
  recorded under the agent; the lead's graph (recorded and rebuilt), `rmx focus summarize`'s digest
  and `focus context`'s milestones hold the lead's Read and none of the agent's. {#bug-103}
- **bug-233** (milestone diffstat and label). Cause of today's sightings: the milestone reader
  parsed in plain mode, so `c=<clone>; git -C $c merge` became `<cwd>/$c`, a directory that does
  not exist, filed as `merge (ref state unreadable: RuntimeError)`. Now: dispatch mode (variables
  resolve; unresolved is `?cd $X`); a call whose move cannot be shown (repo unknown, ref state
  unreadable after or before, no PreToolUse record) is no milestone, but one `milestone-unreadable`
  pointer-error row (added to `STM_HOOK_REASONS`, so recall-state counts it) and one stderr line,
  with the call kept on the timeline as its tool event; every git read goes through
  `_git_read`, which raises (three readers swallowed every exception and answered empty). Tests in
  `tests/test_stm_rationale_capture.py`: `test_the_milestone_is_the_acted_on_repos_line_and_diffstat`
  (`-C`, `cd`, variable: label `commit <sha> <subject>` of the other repo, refs its diffstat
  only), `test_an_unverifiable_git_call_is_counted_and_said_never_a_milestone` (5 cases, one row
  and one stderr line each, no git event), and a `pytest …; git checkout --` case in
  `test_non_moving_or_quoted_git_is_not_a_milestone`. Four bug-318 tests that pinned the old
  in-milestone lines were folded into the 5-case test (the lead approved the default,
  2026-12-08). bug-318's loudness moves from the milestone text to the counted row: what
  `commit (ref state unreadable: …)` said in the digest is now a `milestone-unreadable` row
  that recall-state counts, plus a stderr line, and the digest lists only shown moves.
  {#bug-233}

{#rows-body}

## Census of sites {#census}

- Ref extraction from a Bash command: one site, `tool_event_fields` (the mod's TS side extracts
  nothing, q10). `_PATH_RE` has two users, both fixed by the lookahead: that site and
  `_extract_refs` (prompts, notes, terse).
- Readers of the lead's ring that build the lead's view: `record`'s graph ingest,
  `_rebuild_focus`, `_focus_digest` (the handoff file and save-state use it), `_focus_context`,
  `_focus_topics`, `events_n`: all on `is_own_event`. Left on the full log by design: `focus
  export`, `focus show`, `tail` (the timeline), save-state's `since` (the session's first ts).
- Git reads of the capture: `_git_ref_sig`, `_git_head_line`, `_git_diff_summary`,
  `_git_commit_rationale`, `_git_added_comments`: all through `_git_read`; no other
  `subprocess` call is left in `stm_capture.py`.
- Not covered: an agent's UserPromptSubmit still runs the lead's pre-prompt snapshot and in-flight
  sweep before its (now tagged) input line; no real payload showed one, so it is an open item.

{#census-body}

## Tests and logs {#tests}

- `workflow/review-output/fix-g4-r1.log` at `84960a77` (mini lane, the three touched files):
  3 failed, 122 passed. The 3 were the new acted-on-repo test: its fixture `_repo` leaves
  `msg.txt` untracked and my `git add -A` committed it, so the refs read `['msg.txt',
  'other_only.txt']` (the code right, the test wrong). Fixed in `f85aac0a`.
- `workflow/review-output/fix-g4-r2.log` at `846eb267` (mini lane, the same three files): 125
  passed in 47.23s, exit 0. The commit after it changes this summary only.

{#tests-body}

## Self-audit {#self-audit}

```
SA-1 real:     the clone's `python -m refmatrix.cli focus hook` on a mkdtemp store root and
               RMX_HOME (scratchpad g4_sa1.sh) -> the lead's heredoc script: `refs []`;
               `c=<clone>; git -C $c commit`: `commit 834b55f clone work`; `for b in clone; do
               git -C <T>/$b commit`: stderr `rmx focus hook: git commit in ?cd <T>/$b: repo
               unreadable (repo unknown: cd <T>/$b); no milestone recorded for it` and one
               `milestone-unreadable` row; a teammate's commit: ring `git agent:agreen-350-…`,
               and `rmx focus summarize` lists only `commit 834b55f clone work` as a milestone.
SA-10 power:   N/A, a bug fix has no red run (L413-L415). What each test checks is in #rows;
               the r1 run showed the acted-on-repo test failing on a real ref list.
SA-8 handoff:  the agent UserPromptSubmit path (#census) -> open item in the report, no row
               (no payload shows it); dotted git config keys (`-c user.name=t`) read as refs,
               seen in SA-1 -> reported to the lead as a candidate row, not fixed here.
```

{#self-audit-body}
