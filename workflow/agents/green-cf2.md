---
gmd: "0.1"
id: agent-brief-green-cf2
title: "Brief: green-cf2 (ch-builder, GREEN of a class fix): CF2, generated config checked against its runtime (0930-CF1)"
tags: [agent-brief, green, class-fix, cf2, 0930-cf1, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-cf2: GREEN of CF2 {#root}

You are green-cf2, `ch-builder`, GREEN of a class fix: CF2, the class fix for 0930-CF1
(generated config names a capability the executing runtime lacks), which holds 0.94.0. Make
RED's tests pass; never change them. Read `.claude/skills/self-audit/SKILL.md`,
`.claude/skills/dispatch-red-green/SKILL.md` and your overlay first. {#lead}

rel: implements -> [[task-cf2-generated-config-ahead-of-runtime]]

- **Where:** this clone, branch `green-cf2` from master `d581c7f9` (26.5 is merged, as spec D6
  and L548 need). Summary `workflow/implementation_summaries/green-cf2.md`.
- **First, merge RED:** `red-cf2` at `047a7e0d` from `/Volumes/littlebig/refmatrix-red-cf2`. It
  conflicts in `tests/test_hooks_reproducible.py` and `workflow/test_mock_registry.md`, where
  26.5 (the hint census ratchet, its launchd fake) and RED both added. Keep both sides whole:
  every RED test exactly as RED wrote it, every master test as master has it; no assertion
  changes. Name each conflict hunk and how you kept both in your summary.
- **Read:** the spec `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` whole (its
  `#amend-680b1` included), the PATTERN file
  `workflow/bullshit/2026-12-07-PATTERN-generated-config-ahead-of-runtime.md`, and red-cf2's
  summary (`#tests`, `#older-runtime`, `#contracts`, `#spec-issues`, `#green-notes`).
- **The lead's rulings on RED's open points:** the three contracts RED pinned where the spec is
  silent stand (a miss line's content, the module API, the count wording). RED's spec notes
  stand: R9's test checks the lines first, and R3's error is ImportError. A RED test that looks
  wrong is reported to the lead (L562), never edited.
- **Your own tests, for three gaps RED left** (extend RED's files; each seen failing on a
  planted mutant or at a commit without the fix, its E line copied into your summary's mutation
  table, never by reference; 26.5's merge was held for want of exactly that):
  1. a test-sized timeout knob for the runtime check, with one case where the runtime's answer
     times out (unknown, said, never read as a pass), and one test at the real default
     (test discipline 6);
  2. a report that mixes a skew line and a failure line in one run;
  3. D5's graduation text in `workflow/test_mock_registry.md`'s restart row ("permanent: CF2
     kept the run-time check"): a text change, no test.
- **Also:** say whether CF2 fixes G14's bug-448 (the deploy's post-merge check fails
  gmd-lint) and bug-592 (the seed joins a running ingest). Name the evidence; fix nothing beyond
  the spec. Regenerate what `install-hooks` renders with the clone's code under a throwaway HOME,
  keeping only real changes (restore `settings.json` and `rmx-hooks.json` from git if
  `--no-claude` strips them).
- **Tests:** RED's R1-R14 and your own, at your committed sha. Earlier runs `LANE_GUARDS=0`; the
  final run carries the guards, in the background and watched in the turn. Mutants for the
  class's mechanism, one at a time (the mutation-loop skill), logged in the table.
- **After you:** ch-bsd's pass at the merge (shared code, L559).
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; never run a dev-venv `rmx` against the live store. Token-conservative:
  targeted reads, `scripts/rmx-master` lookups, no subagents. Your commit check may say
  `gmd-lint could not run` (bug-631): run `./scripts/lint-gmd.sh` yourself.
- **Orient first:** a memory recall on generated config and the runtime check; a context lookup
  on each file the spec's `#files` names; a bug-registry search on the `generated-config`
  family. Name what you found.
- **Ask (L562)** where the spec, RED and your sources disagree. Report once, in your final
  message.

limits: tool_calls=900 active_min=480

## Amendments {#amendments}

- **Raise (the lead, 2026-12-08):** green-cf2 asked at lane_runs 10/12 for 3 more (the final
  guarded run and two spares; the spec's `#risks` sweep took 3 runs and its fix surface 2). The
  deployed 0.93.2 hook still counts lane runs (L610 cut 2 lands at 0.94.0's deploy); one more
  than asked, so a re-run does not stop on the limit.

limits: tool_calls=900 lane_runs=16 active_min=480

- **A1 (the lead, 2026-12-08): bsd-cf2's round, before CF2 merges.** bsd-cf2 is NO-GO on one
  BULLSHIT (`workflow/bullshit/bsd-cf2-e93951db.md` `#b1`, on branch `bsd-cf2` at `54525956`, in
  `/Volumes/littlebig/refmatrix-bsd-cf2`; read its `#b1`, `#s2`, `#s3`, `#s1`). L610 cut 1: you,
  the area's owner, write the test from its probe, see it fail, fix the code, and run it once.
  1. **cf2-B1:** the PostToolUse `sync --enqueue-only -f` hook calls `rmx` inside a
     `python3 -c` string (`hooks._claude_hook_block`, `hooks.py:395`), so `rmx_calls` returns
     nothing and no check judges it; R8 checks a fixed list of ten names, so a renamed flag there
     passes all 16 capability tests (bsd's mutant `mc`). Make that call a form `rmx_calls` reads,
     and make the guard check every rmx-managed entry, not a hand list, with a planted
     python-wrapped entry that must fail. A new test of yours, seen failing first (E line in
     your mutation table); RED's tests stay as they are.
  2. **S2:** merge master `af738c29` (the guard split) into your branch; R10
     (`tests/test_capabilities.py:371`) then needs a guard label, `repo_guard("code",
     "process")`. The lead's ruling: a mark is metadata, not behaviour, so you add it; change
     nothing else in a RED test.
  3. **S3 and S1's text:** fix the spec's `#q-a` (no `--allow-skew` flag exists) and
     `#amend-680b1` (the PATTERN does list 680-B1); scope ADR 0007 `#amend-15` (near line 1260)
     and spec D4b (near line 322), which say a rollback cannot repeat a said failure: one
     sentence each naming bsd-cf2's S1 and that the code fix goes to 33.2's GREEN. No S1 code.
  Then your final run, guarded, and the report. bsd-cf2's pass 2 confirms B1's fix before the
  merge.

- **Raise (the lead, 2026-12-08):** green-cf2 reached lane_runs 16/16 with `green-cf2-final4`
  (the docs table drift after final3's two failures) in flight; it needs its tools to read that
  tally and commit the summary, and one more run if final4 fails.

limits: tool_calls=900 lane_runs=18 active_min=480
