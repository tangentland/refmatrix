---
gmd: "0.1"
id: agent-brief-bsd-h1c3-early
title: "Brief: bsd-h1c3-early, the early ch-bsd look at H1.c3's spec and test-first commits before the build (L369), task scope only"
tags: [agent-brief, ch-bsd, h1c3, early-look, compose, practice]
metadata:
  node_type: brief
  created: 2026-11-30
---

# bsd-h1c3-early: look before the build {#root}

rel: depends-on -> [[agent-brief-build-h1c3]]

The user ruled L369 (Q128): a critical-path task gets an early ch-bsd look at its spec and its
test-first commit before the change, **scoped to the task only**. Its findings become acceptance
criteria for the builder. H1.c3 is on the critical path: its D14 line prints from the SessionStart
dispatcher entry, and it writes project trees through `install-hooks` and `rmx init`. build-h1c3
stopped after its test-first commits `cdd387e9`, `27029caa` and `da17caa4` (no `src/` change) and
waits for your ACs. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsd-h1c3-early`, branch `bsd-h1c3-early` at `da17caa4` (lane
  group A). This is a read-only review: commit nothing but probe scripts, and only here. The
  base of the test commits is `a91039ba`.
- Master has moved since then: `git fetch origin` reads it. The changes are workflow files, plus two
  release-fix branches now in flight. **fix-0900-b2** (same builder) changes
  `_check_git_hooks`' unrendered-hook route and folds bug-400 into a hint-following test derived
  from every `_check_git_hooks` class. **fix-0900** changes the agent-ledger entries, the
  SessionStart failure report, and the packaged ch-doc-writer.

{#where-body}

## What to look at {#scope}

- **The spec:** `workflow/plans/plan-32-tasks/task-H1.c-composition-and-detection.md`, `#c3`
  (D9 to D14) and `#ac-c3` (AC-16 to AC-22), plus its `#files` rows for c3. Its rulings are in
  `workflow/ledgers/rulings.md`.
- **The tests:** `git diff a91039ba..da17caa4`, and the E lines in the clone's
  `workflow/review-output/h1c3-red-*` logs (A, B, C, D). build-h1c3's step-3 report is quoted in
  `#report` below.
- **The questions:** Does each test fail for the reason it names? Can it pass only through the
  entry point the spec names: `install-hooks --apply/--check`, `rmx init`, and the generated
  SessionStart command run through `/bin/bash -c`? Does any AC leave a gap a build could pass
  without the behaviour, such as a guard that cannot fail, a patched value, or a fixture standing
  in for the producer? Does any test or spec line contradict what master now holds, or what the
  two fix branches will change?
- **Rule on the builder's eight contracts** (in `#report`): accept each one, or name the AC that
  replaces it.
- Also rule on:
  - the AC-16 caveat: at HEAD a local pack is refused as unknown, so the cases cannot yet tell
    "unknown" from "contract not enforced". Are packaged-pack variants needed?
  - the missing test that an uncomposed `--apply` leaves CLAUDE.md alone;
  - bug-408, the composed project that renders no commit-msg. H1.c3 owns its fix: what AC does it
    need, in each kind?
  - bug-407, this repo's selected tdd dispatch slot that teaches RED/GREEN after L355. Is it in
    H1.c3's scope?
- **Task scope only** (L369): no range review, no carried-over OPEN rows, no other task's code.

{#scope-body}

## build-h1c3's step-3 report (verbatim contracts) {#report}

1. `practice.slots` in practice.md's frontmatter. A slot's value is a file name (stance), a list
   of unit ids, or `"none: <reason>"`.
2. stance.md is frontmatter plus a plain-text body. The 600 B limit applies to the body.
3. The compiled file gains top-level `practices: [{name, source: packaged|local}]`, recorded in
   both kinds.
4. `--check` prints a practice line with the name and `packaged` or `local`, or `practice: none`.
5. Edges are `rel: supersedes|amends -> [[practice-<name>#<unit-id>]]` in the local unit's body.
   A deny's amendment is `bind: [{allowed keys}]` with no text. A text amendment has no bind. A
   check's amendment is a check unit whose `run` is the exception test.
6. `needs:` sits inside the `unit:` map. `{{test-runner}}` is filled per selected supplier, and
   with two suppliers the pattern matches each value. `--check` prints an `inert` line for a unit
   with no supplier, and a line naming docker with `supplies` for a stack that supplies none.
7. The CLAUDE.md backup goes to `<RMX_HOME>/backups/instructions/**/CLAUDE.md`.
8. With `practices: []`, no stance region with text anywhere.

Six cases pass at HEAD by design (guards): the unknown-name refusal, the compact, clear and
active-practice cases of AC-22, and the AC-20 control. {#report-body}

## Rules and report {#rules}

- Rate under the clone's `.claude/skills/bsd-pass/SKILL.md` and `.claude/agents/ch-bsd.md`.
- **Orient first:**
  - a memory recall on practice packs, compose and install-hooks hints;
  - context lookups on `compose.py`, `instructions.py`'s compile, and `hooks.py`'s
    `install` / `_check_artifacts`;
  - a bug-registry search by mechanism: the `generated-config` family, bug-387, bug-391..394,
    bug-400, bug-406..408;
  - the PATTERN hint-route-not-followed.

  Name what you found.
- Read-only against every live store. Do lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools. Never export `REFMATRIX_ROOT`. Never run `rmx sync/ingest/memory add|forget/daemon/hub`.
  Never search the filesystem from `/`. Avoid `cd "$VAR"`. A probe that runs dev code uses a
  throwaway HOME / `RMX_HOME` and project under a short `mkdtemp()` root.
- Run tests only through `scripts/lane-mini.sh` (group A), on a committed sha, at most 2 runs,
  never slot 7. Watch your own logs.
- Your final message is your report, as text. Each finding carries:
  - its level;
  - its evidence;
  - **the acceptance criterion it becomes** (one line, ready for the builder).

  Then rule on each contract, list the tests that go stale on a merge onto master, and give a
  verdict: the build starts as specced, or starts after the listed ACs are added. Do not write
  the report file; the lead persists it. Box: 90 minutes. Report when done or blocked.

{#rules-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T03:05 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `absd-h1c3-early-b980ce3ed1cf3fd8` | ch-bsd (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-absd-h1c3-early-b980ce3ed1cf3fd8.jsonl` |

{#dispatch-body}
