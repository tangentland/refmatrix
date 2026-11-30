---
gmd: "0.1"
id: agent-brief-bsd-h1c2
title: "Brief: bsd-h1c2, the one ch-bsd pass on H1.c2 replace safely (deploy path, L357), under bsd-pass r4"
tags: [agent-brief, ch-bsd, h1c, compose, deploy-path]
metadata:
  node_type: brief
  created: 2026-11-29
---

# bsd-h1c2: the H1.c2 pass {#root}

rel: depends-on -> [[agent-brief-build-h1c2]]
rel: depends-on -> [[bsd-pass-r4-text]]

H1.c2 writes and replaces files in project trees through `install-hooks` and `rmx init`, the
deploy path, so it gets one ch-bsd pass before it merges (L357). Rate under bsd-pass r4 (L359):
by consequence, except that a repeated instruction breach and a known pattern are BULLSHIT
whatever the consequence; misleading documentation is SKETCHY with its text fixed before the
merge; check 12, Contradictions. Only BULLSHIT holds the merge. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsd-h1c2`, branch `bsd-h1c2` at `cf013d9a`, the head of
  `task-H1.c2-replace-safely` (lane group A). Read-only review: commit nothing but probe scripts,
  and only in this clone.
- Your system prompt may be the pre-r4 `ch-bsd.md` (agent definitions load at session start).
  Follow the clone's `.claude/skills/bsd-pass/SKILL.md` (2.0.0) and `.claude/agents/ch-bsd.md`.

{#where-body}

## The range and what to check {#range}

`1aca423b..cf013d9a` (the merge `e208a700` brought only master's docs). The spec is
[[task-H1.c-composition-and-detection#c2]] and [[task-H1.c-composition-and-detection#ac-c2]];
the builder's summary is `workflow/implementation_summaries/task-H1.c2-replace-safely.md`, with
its self-audit answers. The lead accepted the builder's five readings (stamp keeps its release;
user-level pair printed not failed; git hooks and briefing as local edits; nine files at 1.0.0
with 0.0.0 rows; no same-version history seeded); `cf013d9a` wrote readings 1 and 2 into ADR
0007 `#dist-version` and the spec's `#d8`.

Points the lead wants checked, beside your own:
- **bug-387's lesson on every forced write.** `compose.decide`'s `core`, `githook`, `briefing`
  and `overlay` `--force` branches write `data` raw; only the agent / command branch goes
  through `adopt` / `keep_id`. Does any of them drop a project's own `id:` or other generated
  part (the bug-387 mechanism, `generated-config` family)?
- **Backup before replace, on every route:** `install-hooks --apply --force`, `rmx init
  --force`, the user-level commands; a failed backup replaces nothing and exits non-zero.
- **The version guard can fail** for the three planted cases, and on this checkout.
- **What deploy step 6 will do** (`install-hooks --check` then `--apply --force` per fleet repo,
  after backups) on a consumer whose copies are 0.88.0's: stale lines, local edits, backups.
- **h1c1-r1-S2** (OPEN): does the merge close it?

{#range-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on compose / install-hooks / backups, context lookups on
  `compose.py` and `hooks.py`, a bug-registry search by mechanism (`generated-config`; bug-387,
  bug-209). Name what you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`. A probe of `install-hooks` or `rmx init` runs the
  clone's code on a throwaway project with a throwaway HOME, `REFMATRIX_ROOT` unset; it never
  touches this machine's `~/.claude` or a fleet repo.
- Tests through `scripts/lane-mini.sh` (group A) or `scripts/lane-local.sh`, on a committed sha,
  at most 2 runs, never slot 7.
- Report as text by SendMessage to `team-lead` in the ch-bsd output format. Do not write the
  report file; the lead persists it. Box: 120 minutes; report when done or when blocked.

{#rules-body}

## Amendments after dispatch {#amendments}

The lead's messages to this agent after its brief, verbatim, oldest first.

### Amendment 1, 2026-11-30T00:53:35.169Z {#amendment-1}

```text
Lead: report persisted as workflow/bullshit/2026-11-29-1630-h1c2-r1-cf013d9a.md (id bsd-h1c2-r1-cf013d9a), OPEN rows h1c2-r1-B1/B2/S1/S3, the PATTERN file write-outside-the-preflight, last_run line; I added test_template_versions to the repo-guards memory (S3). build-h1c2 is fixing B1 (bug-391), B2 (bug-392), S1-S4 and M1/M2 in its branch. Stand by: when it reports, I'll send you its head for ONE confirm by probe (your consU2/consU3/consA/consA2 probes), scoped to B1/B2/S1 plus anything BULLSHIT in the fold's diff.
```

### Amendment 2, 2026-11-30T02:24:54.194Z {#amendment-2}

```text
Lead: build-h1c2's fold is at ad9d1675 (branch task-H1.c2-replace-safely, /Volumes/littlebig/refmatrix-h1c2; fix 90058036, tests fe82d4bd, rows ad9d1675). Fetch it read-only into your clone and run your ONE confirm: B1 (consU2 `rmx init --force` keeps the own id and names the dropped preload; consA's local-edit sibling), B2 (consU3 / consA2 with backups/commands a file: a clean refusal before any write, nothing replaced), S1's text (release-deploy step 6, #d8, the user-level --check line), plus anything BULLSHIT in the fold's diff (3d... no: cddfb8fb..ad9d1675 beyond the master merge 3bcf3d38). Note the fold also changed cli.py (compose.uncomposed_init_targets), added `compose._forced` and the WriteOutsidePreflight runtime guard, `template-versions.py --history`, and made an unmarked hook at a refmatrix name a failing local edit (bug-394; the builder surveyed the 9 store repos: none has one). Report as text: the confirm result, any BULLSHIT, and a GO / NO-GO for the H1.c2 merge.
```

### Amendment 3, 2026-11-30T02:25:01.341Z {#amendment-3}

```text
Lead, correction to the range in my last message: the fold's diff is cf013d9a..ad9d1675, excluding what the master merge 3bcf3d38 brought (read it as `git diff 3bcf3d38..ad9d1675` for the fold's own changes). Ignore the "3d... / cddfb8fb" text.
```

### Amendment 4, 2026-11-30T02:37:29.485Z {#amendment-4}

```text
Lead: your confirm is persisted (4ffa77b6: the report's #confirm and #b3; OPEN h1c2-c-B3). I ruled fix (a), text per project kind, plus the follow-the-hint test, and folded both MEH. build-h1c2 is on it. Stand by for ONE confirm by probe on B3's fix (f-U6 and the composed case). B1/B2/S3 close at the merge.
```

{#amendments-body}

## Resume point at save time (2026-11-29 23:3x PST) {#resume-point}

Standing by for B3's fix. The fix is `123b9f66` in `/Volumes/littlebig/refmatrix-h1c2` (RED
`8c5fea6f`); the branch head is `5a68dac9` (`9fdfe033` test data, `5a68dac9` summary only). A fresh ch-bsd re-dispatched from this file runs the **one confirm by probe** of B3
(OPEN `h1c2-c-B3`) on head `5a68dac9`: every user-level `--check` hint followed, in a
composed and an uncomposed throwaway project, turns its line current; the fold's diff since
`ad9d1675` has no new BULLSHIT. GO or NO-GO as text to team-lead. No other pass.

{#resume-point-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-29T23:55 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `absd-h1c2-4a048bc3b169db9f` | ch-bsd (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-absd-h1c2-4a048bc3b169db9f.jsonl` |

{#dispatch-body}
