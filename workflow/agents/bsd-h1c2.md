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
