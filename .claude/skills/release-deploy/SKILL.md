---
gmd: "0.1"
id: release-deploy
title: "release-deploy: this repo's release commit and its deploy to the live tree"
tags: [instruction-unit, skill, release, deploy, local]
metadata:
  node_type: skill
name: release-deploy
description: "Cut a refmatrix release (the version bump, step 1b's findings-ledger walk, the flow report, the gate by E line, the user's go / no-go) and deploy it to ~/refmatrix (status first, fast-forward, relaunch, version, fleet, hooks, /mcp, the stderr read, the live check)."
unit:
  kind: skill
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        command: 'git +-C +~/refmatrix +pull'
      prefilter: '~/refmatrix pull'
      who: main
  priority: 10
  census: [R163, R036, R037, R038, R039, R045, R196]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix pull --ff-only origin master"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix status --short"}
---

# release-deploy {#root}

The one home of this repo's release and deploy procedure (census R163, R036 to R039, R045,
R196; L217; Q57 = b). Two gates deliver it: `release-version-gate` gives `#checklist-release`
at the main session's first version bump in a store tree (a `sed -i` / `perl -i` of the
`version` line, or an Edit, MultiEdit or Write of it, in `pyproject.toml` or
`src/refmatrix/__init__.py`), and `release-deploy-gate` gives `#checklist-deploy` at the
first pull of the deploy tree (`git -C ~/refmatrix pull`, its absolute path, or after a `cd`
into it). Never
shipped: it names this workstation's deploy tree. {#lead}

## Release checklist {#checklist-release}

0. **The go / no-go review came first** (L401): the release pass over the merged range and the
   bug rows since the last release were put to the user as one list before this bump, and the
   pull-ins the user chose are merged. If not, stop: review first.
1. **Bump both files** in the release commit on `master`: `pyproject.toml` and
   `src/refmatrix/__init__.py`, by [[#bump]]. Never on a task branch. Then `modgen --write`
   ([[#mod-release]]).
2. **Step 1b, the findings ledger** (L217), in the same commit: walk each row of
   `OPEN.md`'s view and close what [[#findings-walk]] closes. An open BULLSHIT or GATE row on
   code this release ships holds the release unless an L-row rules it, and so does every open
   `CLASS-FIX` row (a pattern's class fix, due before the next release, L382).
2a. **The impressions fold** (L610), in the same commit: fold `IMPRESSIONS.md`'s oldest
   bullets by the ch-bsd overlay's procedure (once per release; the cap is 80 lines).
3. **The commit body** states the counts (closed this release, still open) and the lines of
   `python3 scripts/bsd-tally.py` (it exits 1 on an unfilled or contradictory cell).
4. **The flow report** (a measure, not a guard; L384) in the same body: the (overhead + tests) :
   code ratio by L384's definition, and per task the agents, lane runs, review passes and wall
   time (launch ledger, lane logs).
5. **The gate on merged `master`:** the full suite, once (the `rmxtest7` slot). Compare failures
   by E line with the previous release's log. A fix after it is re-tested by targeted runs only
   (the failed tests and the touched files' tests), never a second full suite (L404).
6. **A second, short go / no-go** only on what the suite found that item 0's list did not
   (L401); otherwise item 0's go stands. No go, no deploy.
7. **Tag:** `claude plugin tag mod`; the user pushes the tag and `main`.

Then retry the edit.

## The findings walk {#findings-walk}

Step 1b's rule (L217, task 35.3): a row whose fix sha is reachable from `master`
(`git merge-base --is-ancestor <sha> master`), or that an L-row ruled, is closed on its record
(`gmd attr set` outcome, evidence, closed), and `CLOSED.md` shows it. {#findings-walk-body}

## The version bump {#bump}

A shared path is **major** (`0.N.0`); a fix in a few modules is **minor** (`0.N.x`); when
unsure, major. {#bump-body}

## Deploy checklist {#checklist-deploy}

0. **The user's go** on this release's list (`#checklist-release` items 0 and 6, L388, L401):
   no go, no deploy.
0a. **The mod's first release:** a full backup first ([[#mod-full-backup]], L452).
1. **First** `git -C ~/refmatrix status --short`: name every file that differs; the deploy tree
   is never edited in place (Q57 = b).
2. `git -C ~/refmatrix pull --ff-only origin master` (a committed `master` sha only).
3. `rmx daemon restart --relaunch` (it checks the new pid and version); a stop-path fix needs a
   SECOND restart to be observed.
4. `rmx version -v`: no `[DEV TREE]`; the import path is `~/refmatrix` (the dist-info version
   may lag an editable install). Then `rmx mod status`: the mod at the new version
   ([[#mod-release]]); restart sessions without it ([[#mod-sessions]]).
5. `rmx hub relaunch-fleet`. A stale hub: `launchctl list` first, then `rmx hub stop` and ONE
   `launchctl kickstart`; never `rmx hub start`.
6. Per fleet repo: `rmx install-hooks --check`, then `rmx install-hooks --apply` (it writes
   what is missing, out of sync or stale and skips each `local edit`), then read each
   remaining `local edit` diff in a second `--check`. `rmx install-hooks --apply --force`
   only for the edits being dropped (each is backed up first: project files to
   `~/.refmatrix/backups/instructions/<project>-<stamp>/`; in a composed repo the user-level
   pair too, to `~/.refmatrix/backups/commands/`; in an uncomposed one `install-hooks` writes
   no command, and the pair is `rmx init`'s), after backing up every `.claude/settings*.json`
   it touches. A repo's own unmarked `.git/hooks/post-*` is a `local edit` too: forcing it
   replaces the project's hook (H1.c2, bsd-h1c2 r1 S1).
7. `mcp.py` changed: `/mcp` reconnect in each client.
8. Read `FatalException` lines in `.refmatrix/daemon.stderr.log` (status cannot see them).
9. **Live check** of the release's claim, after backing up `catalog.read.duckdb`, `facts.log`
   and `active`.

Then retry the pull.

## Sessions without the mod {#mod-sessions}

Step 4 of [[#checklist-deploy]] (0930-B1, L525). After the deploy, `rmx mod status` lists each
open session working on rmx; restart every one that started before `rmx mod enable` or shows no
mod row. Such a session serves no `mcp__rmx__*` tool, so every agent it dispatches starts with no
rmx tool: the PreToolUse `Agent` check (`rmx handoff agent --event check`) warns at dispatch,
and `scripts/rmx-master` is the agents' fallback until the restart. {#mod-sessions-body}

## The mod release's full backup {#mod-full-backup}

Before the mod's first release deploys (L452): every fleet store's whole `.refmatrix/`, the hub
home `~/.refmatrix` (its `backups/` aside), every `~/.claude/projects/*/memory/`, the Claude
settings, hooks, commands and agents, and the deploy tree's sha, to one dated
`refmatrix-backup-mod-*` dir on littlebig, with a size and file count per source. It is kept
outside the two-release keep rule (L451) until the user releases it. {#mod-full-backup-body}

## The mod in a release {#mod-release}

Task 24.7 (R5, R7; L500 q4; batch 6 rows N4, N5). The bump's commit also holds
`PYTHONPATH=src .venv-eval/bin/python -m refmatrix.modgen --write`: it renders the mod's
`plugin.json`, `mod/src/version.ts` and the root marketplace entry from `pyproject.toml`, and
`--check` fails when one differs. `claude plugin tag mod`, at the repo root on the release
commit, makes the tag `rmx--v<version>` and refuses when `plugin.json` and the marketplace entry
disagree; the older `v0.90.4` and `v0.91.0` tags stay. After the deploy, `rmx mod status` shows
the deploy copy's version and whether the user settings load it. A live session reloads the
mod by its next turn after the fast-forward, else the next session takes it. A dev copy given by
`--plugin-dir` wins over the deploy copy in that session; two copies named `rmx` never both
load, and `rmx mod status` names the copy that served each session. {#mod-release-body}

## Why {#why}

Each line was re-derived at a release and missed at least once: a deploy that overwrote a
hand-edited file in the deploy tree (Q57), a hub restarted outside launchd that wedged port
7777, a daemon serving the code it imported before the pull, an MCP server still running the
old `mcp.py`, a crash loop that `rmx daemon status` reported as healthy.
