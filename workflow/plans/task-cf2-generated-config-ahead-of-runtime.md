---
gmd: "0.1"
id: task-cf2-generated-config-ahead-of-runtime
title: "Task CF2 (0930-CF1): generated config names only what the runtime that executes it serves"
tags: [task, class-fix, generated-config, hooks, agents, mod, deploy]
metadata:
  node_type: task
  status: drafting
  kind: class-fix
  pop_row: 6b
  created: 2026-12-07
  updated: 2026-12-07
---

# Task CF2: generated config is checked against its runtime {#root}

> POP row 6b (the addendum's 0930-CF1 row) · kind: class fix, RED and GREEN apart (L382) ·
> holds 0.94.0 (L525 Q248) · folds bug-492 (G14 keeps 448, 592, 593, 599) · read at `0b56bc61`.

rel: implements -> [[2026-12-07-pattern-generated-config-ahead-of-runtime#class-fix]]
rel: implements -> [[bsd-open-findings#open-table]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[bug_registry#bug-492]]
rel: derives-from -> [[bsd-0930-c4e2b034#b1]]
rel: derives-from -> [[6b-triage#addendum]]
rel: derives-from -> [[agent-brief-arch-cf1b]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#installed-equals-generated]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering]]

**Why.** `install-hooks --check` proves the installed config equals the render. Nothing proves
the runtime that executes it serves what it names. Hook commands run the hook PATH's `rmx`
(`hooks.HOOK_ENV`: `$HOME/bin`, `$HOME/.local/bin`, then `$PATH`: the deploy). Agent `tools:`
are served by the session's mod. Master's render takes effect while both are older. Three
sightings: bug-492 (112 `No such command` rows), 0930-B1 (agents with no rmx tool, silently),
green-0930w's open item 1. Two parts of the system already do this right, and CF2 generalises
them. `launchctl.binary_identity` asks a binary what it is before rendering a plist against it,
and treats an unknown answer as an objection. The mod's handshake registers only the tools whose
verb hash the store serves (`skippedTools`), and `noteSkew` says the skew once per change. {#why}

## D1. Census {#census}

Generators that name a runtime capability, at `0b56bc61`. "Today" lists the checks that exist.

| generator → artifact | names | runtime that executes it | today | CF2 |
|---|---|---|---|---|
| `hooks._claude_hook_block` → `.claude/settings.json` | `rmx <cmd> <flags>` per entry | the hook PATH's `rmx` | equals-render only; `_counted` rows, or masked (`2>/dev/null \|\| true`: silent); `_report_cmd` says only "rmx not on PATH" | D3, D4 |
| `hooks.GENERATED_GIT_HOOKS` → `.git/hooks/post-*`, `commit-msg` | `rmx sync --since`, `rmx rules check --on auto --message` | git's PATH `rmx` (commit-msg exports the hook PATH) | equals-render; post-* fail in the background | D3, D4 |
| `search_hooks` → `~/.claude/hooks/*.sh` + entries | `rmx grep` (detached, output discarded) | the hook PATH's `rmx` | equals-render; silent | D3, D4 |
| `compose` / `init_agents` → `.claude/agents/*.md` | `tools:` `mcp__rmx__<tool>` | the dispatching session: the mod's registered tools | none at render; at dispatch `agent_ledger.check` warns when no mod is live (green-0930w) | D3; run time unchanged (Q-b) |
| `modgen` → `mod/src/generated/*` | verb routes + per-verb hashes | the store's daemon | conforms: handshake + tick register only served verbs, `noteSkew` once per change | reused (`tool_names`); no change |
| `launchctl` → plists | the `rmx` binary | that binary | conforms: `binary_identity`, fail closed | reused (the asking rule) |

{#census-table}

Out of scope: command, skill and rule bodies, `CLAUDE_BRIEFING` and `agent-bashrc.sh`. They hold
routes that a model or a person runs by hand, so a failure is loud on the call, and PATTERN
hint-route-not-followed owns printed routes (Q-e). Also out: the compiled table and the sidecar.
They are data that the runtime reads, not capability names, and there is no sighting. {#census-out}

## D2. The mechanism: one module, one judge {#mechanism}

New engine module `src/refmatrix/capabilities.py`. It imports stdlib, `shell_calls`,
`agent_ledger` (`definition_tools`, the one reader of `tools:`), `modgen` and `modctl`, and
never imports `cli` or `verbs` (ADR 0006 L1, L2).

- `Need(kind, name, where, events)`: `cli` = command path plus each `--flag` and choice value it
  passes (`handoff agent --event check`; a value holding `$` is not checked); `tool` =
  `mcp__rmx__<x>`. `where` = file and entry.
- `config_needs(project_root, home)` walks the installed artifacts. These are the rmx-managed
  settings entries (`_is_rmx_hook`), the marked git hooks, the search scripts
  (`search_hooks.render_scripts` names) and `.claude/agents/*.md`. `render_needs(block,
  artifacts)` does the same over a render before it is written. Both use ONE call parser,
  `rmx_calls(text)` on `shell_calls.calls` (a word whose basename is `rmx`, then its words).
  R8 holds this parser to the real render, including `_counted`'s `$( { … } )` body.
- **Manifest** = `{version, commands: {"<path>": {"options": {"--x": [choices] | null}}}}`. The
  CLI layer builds it from the click tree. It is printed by **`rmx version --json --cli`** and
  passed into the module as data.
- `runtime_manifest(path)` returns the manifest of the `rmx` at `path`. When `path` resolves to
  this process's own console script, the CLI layer answers it in-process. Otherwise it runs
  `<path> version --json --cli` (30 s bound, cached per path, as `binary_identity`). When the
  answer is not a manifest (a binary from before CF2, a timeout, no `rmx` on the hook PATH),
  the result is `Unknown(reason)`, never "fine". `hook_runtime(home, path_env)` resolves `rmx`
  exactly as `HOOK_ENV`'s PATH does.
- `served_tools(project_root)`: when `modctl.mod_configured(cwd)` (the settings scopes read
  that `status` does, factored out, with no log read) names a mod folder, this is the
  `modgen.tool_names(schema)` of that folder's `src/generated/verb-schema.json`, prefixed
  `mcp__rmx__`. `tool_names` is the rule `_tools` uses (surface `model`, the `rmx_` prefix
  dropped), made public. When no mod is configured, the result is the empty set with reason
  `mod-off`. An enabled marketplace install (`rmx@<market>`) has no folder that rmx knows, so
  it is `Unknown`. None exists today, because the plugin tag is unpushed.
- `missing(needs, manifest, tools) -> list[Miss]`. Each miss prints through ONE table,
  **`CAPABILITY_LINES`**, which is registered in `_HINT_TABLES` (bug-619's rule). Its classes:
  `cli-command`, `cli-option` (a flag or choice value), `tool-unserved`, `mod-off` (routes
  `rmx mod enable`, then a session restart) and `runtime-unknown`. Each line names the
  runtime (path, version) and the events or agent, and routes `rmx install-hooks --check`.

{#mechanism-body}

## D3. Render and check {#render-check}

- **`rmx install-hooks --check`**: `CheckReport` gains a third leg, `runtime_ok`, made of
  `config_needs` against `runtime_manifest(hook_runtime(...))` and `served_tools`. It runs only
  in `check_all`, so `hooks.check` (the leg that `test_repo_hooks_in_sync` pins) is unchanged.
  Any miss fails the leg, and `runtime-unknown` fails it closed (Q-c). This makes it the
  check-time twin of 0930-B1's consumer case: a project with mod-tool agents and no mod
  configured fails `--check` with the `rmx mod enable` route.
- **`rmx install-hooks --apply`** (both the composed and the uncomposed paths, and every other
  writer of these artifacts; GREEN lists them with `rg`): `render_needs` against the same
  runtime. The command prints each miss line and writes anyway, with exit 0 (Q-a). D4
  degrades the window. The dev tree commits master's render by design, so refusing would
  deadlock it against `test_repo_hooks_in_sync`.

{#render-check-body}

## D4. Run time: the runtime judges itself at SessionStart {#run-time}

Claude Code takes a snapshot of the hooks at session start, so SessionStart is when a hook
config takes effect. `_report_cmd`'s entry (`rmx rules fire --event SessionStart`) is always
rendered (the agent ledger is a counted producer). The hook runtime runs that entry itself.
Its process therefore checks `config_needs(project)` against **its own** in-process manifest
and `served_tools(project)`. There is no extra process and no render change, so no fleet
reinstall is needed for this leg.

- It says each miss once per change. A key in `FAILURES_REPORTED_REL`'s state (runtime version
  plus the sorted miss names) records what was said. It is said again only when the runtime or
  the set changes, or when new rejected calls arrive. Masked entries and git hooks are covered
  as well, because the check reads the config, not the calls.
- **One counted line, not a failure on every call.** `_failure_kind` reads a row as `skew` when
  its `stderr` is one of click's usage-error lines (`capabilities.USAGE_ERROR_RE`: `No such
  command`, `No such option`, `Invalid value for`). This happens at read time, so bug-492's
  live rows reclassify too (Q-d). `skew` joins `FAILURE_KINDS`, and therefore the `_said_rows`
  sum (bug-528's lesson). It is said only inside the capability line (`N calls rejected since
  <ts>, newest <ts>`), never as a failure of the hook's own kind. When no static miss remains,
  the line is said alone.
- Cost: inside `rules fire`'s budget. GREEN measures the added time on a copy of the dev tree's
  config. The goal is under 50 ms, and GREEN reports the number.
- Transition: a runtime from before CF2 says nothing. That is one release, 0.93.0 to 0.94.0.

{#run-time-body}

## D5. The agent check and the faked restart {#faked-restart}

The run-time agent leg stays `agent_ledger.check` (no mod live: `CHECK_LINES["no-mod"]`).
CF2 does **not** replace it. Its route "restart this one" is a Claude Code session start, a
process boundary, so the fake in `test_every_agent_check_hint_works` (a fresh `RMX_MOD_LIVE`)
stays, and its registry row's graduation becomes "permanent: CF2 kept the run-time check". CF2
adds the real twin for the check leg: `rmx mod enable`, run as printed, and then
`install-hooks --check`'s agent leg is clean, with no fake (R3). {#faked-restart-body}

## RED tests {#red}

All in a sandbox HOME under a short `mkdtemp()` root. The **older runtime** is a real click
runtime at `$HOME/bin/rmx`: a dev-interpreter script that removes one command (or one choice)
from `cli.main` and then runs it. It is a fake of the deployed binary, a process boundary, with
a new row in `test_mock_registry.md`. The deploy tree is `_deploy_tree(home)` plus a real
`verb-schema.json`.

| # | test (file) | entry point | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_check_names_a_hook_call_the_runtime_lacks` [command: `handoff nudge`; choice: `--event check`; git hook: `sync`] (`tests/test_capabilities.py`) | `rmx install-hooks --check` (checker: `rmx_bin()`) | exit 1; one line per miss, naming the call, its events, the runtime path and version; settings and artifact legs in sync | exit 0 |
| R2 | `test_check_names_an_agent_tool_its_session_cannot_serve` [tool-unserved; mod-off] (same file) | `rmx install-hooks --check` | exit 1 naming the agent and tool / `rmx mod enable` | exit 0 |
| R3 | `test_every_capability_hint_works` [each `CAPABILITY_LINES` class] (`tests/test_hook_wiring.py`) | plant, then each backticked route as printed | `--check` exit 1 naming the same miss; `rmx mod enable` exit 0, then the agent leg clean | `ModuleNotFoundError: No module named 'refmatrix.capabilities'` |
| R4 | `test_session_start_says_a_missing_command_once_with_its_calls` [counted nudge; masked capture `tool-pre`] (`tests/test_hook_wiring.py`, beside `_SAID_ONCE_CASES`) | the generated UserPromptSubmit entry ×3, then the generated SessionStart entry, both on the older runtime | ONE line naming `handoff nudge` + `3 calls rejected`; no `rmx handoff: 3 compaction hook failures`; 2nd SessionStart silent; one more call, said with 1; masked: said with 0 calls | `rmx handoff: 3 compaction hook failures` present, no capability line |
| R5 | `test_apply_writes_and_says_what_its_runtime_lacks` (`tests/test_capabilities.py`) | `rmx install-hooks --apply` | exit 0; settings == render; one miss line per capability | no miss line |
| R6 | `test_an_unknown_runtime_fails_check_closed` [binary without `--cli` (exit 2); no `rmx` on the hook PATH] (same) | `rmx install-hooks --check` | exit 1, `runtime-unknown` naming the reason | exit 0 |
| R7 | `test_a_served_install_says_nothing` (same) | `--check`, then the SessionStart entry | exit 0; no capability line | guard (no-noise): green at HEAD |
| R8 | `test_every_rendered_rmx_call_is_in_its_own_manifest` [each `_CENSUS_OPTIONS` setting; planted `rmx planted`] (same) | `render_managed` + `rmx version --json --cli` | the walk sees at least the known calls (scan-prompt, memory recall, handoff nudge/agent/remind, rules fire, focus hook, sync, grep); every call resolves; planted named | `No such option: --cli` |

{#red-table}

Mutants GREEN kills: answering an asked runtime in-process (R1). Checking command paths but not
options or choices (R1 choice). `skew` missing from `_said_rows` (R4, second SessionStart).
Saying the miss at every SessionStart (R4). Reading unknown as fine (R6). Reading the mod as
configured from the process env rather than the settings (R2 mod-off). An agent leg that skips
the project's `.claude/agents` (R2). {#mutants}

## Files {#files}

`src/refmatrix/capabilities.py` (new); `cli/admin_cmds.py` (`version --cli`, `install-hooks`
legs, `rules fire` SessionStart); a CLI-layer manifest walker; `hooks.py` (`CheckReport`,
`check_all`; no render change); `instructions.py` (`FAILURE_KINDS`, `_failure_kind`,
`failure_report`); `modgen.py` (`tool_names`); `modctl.py` (`mod_configured`). Tests: new
`tests/test_capabilities.py`; `tests/test_hook_wiring.py`; `tests/test_hooks_reproducible.py`
(`_HINT_TABLES` row). GREEN runs every existing test that calls `install-hooks --check` and
names in its summary any test whose sandbox now fails for a real miss. The fix for such a test
is its state (the mod configured), never a weaker check. Registry: bug-492 `fixed` with Guard
R1, R4; `test_mock_registry.md` (the older runtime; the restart row's graduation text). On
approval, ch-architect amends ADR 0007 with `#served-by-its-runtime` beside
`#installed-equals-generated`, and `release-deploy` step 6 names the runtime leg. {#files-body}

## Questions {#questions}

- Q-a: what `--apply` does with a miss. **(a, rec)** It writes and says each miss, because D4
  degrades the window and the dev tree commits master's render. (b) It refuses before any
  write unless `--allow-skew` (bug-169: a refusal comes before the first write). {#q-a}
- Q-b: the run-time agent leg in a session whose mod is live. **(a, rec)** Unchanged: the mod's
  `noteSkew` already says unserved tools, and the check leg covers the deploy mod. (b) The mod
  publishes `RMX_MOD_TOOLS`, and the check names listed tools that it lacks. That is a mod
  change, plus one `rmx` start per dispatch. {#q-b}
- Q-c: what `--check` does with an unknown runtime. **(a, rec)** It fails closed
  (`_identity_objection`'s rule). (b) It prints a line and passes. {#q-c}
- Q-d: how `skew` is detected. **(a, rec)** At read time, by click's usage-error line: no
  render change, and live rows reclassify. (b) A shell tag in `_counted`: a render change, and
  exit 2 is not only click's (`focus_cmds` raises `SystemExit(2)`). {#q-d}
- Q-e: route bodies (commands, skills, briefing). **(a, rec)** Out: they fail loudly on the
  call, and the hint-route class owns them. (b) In, by walking their fenced `rmx` lines. {#q-e}
