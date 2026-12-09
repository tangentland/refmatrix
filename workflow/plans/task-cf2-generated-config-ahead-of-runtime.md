---
gmd: "0.1"
id: task-cf2-generated-config-ahead-of-runtime
title: "Task CF2 (0930-CF1): generated config names only what the runtime that executes it serves"
tags: [task, class-fix, generated-config, hooks, agents, mod, deploy]
metadata:
  node_type: task
  status: approved
  kind: class-fix
  pop_row: 6b
  created: 2026-12-07
  updated: 2026-12-08
---

# Task CF2: generated config is checked against its runtime {#root}

> POP row 6b (the addendum's 0930-CF1 row) · kind: class fix, RED and GREEN apart (L382) ·
> holds 0.94.0 (L525 Q248) · folds bug-492 (G14 keeps 448, 592, 593, 599) · approved L545
> (Q294-Q297 = a, Q298 = b: route bodies in scope, [[#bodies]]) · read at `0b56bc61`, bodies at `72228fa5`, rev-specs' `#tcf2` folded at `e775278e` · 680-B1's two cases at `188537ac` ([[#amend-680b1]]).

rel: implements -> [[2026-12-07-pattern-generated-config-ahead-of-runtime#class-fix]]
rel: derives-from -> [[bsd-680-fc495c90#b1]]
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
| `search_hooks` → `~/.claude/hooks/*.sh` + entries | `"$RMX" grep` with `RMX="${RMXGREP_RMX:-rmx}"` (detached, output discarded) | the hook PATH's `rmx` | equals-render; silent | D3, D4 |
| `compose` / `init_agents` → `.claude/agents/*.md` | `tools:` `mcp__rmx__<tool>` | the dispatching session: the mod's registered tools | none at render; at dispatch `agent_ledger.check` warns when no mod is live (green-0930w) | D3; run time unchanged (Q-b) |
| `modgen` → `mod/src/generated/*` | verb routes + per-verb hashes | the store's daemon | conforms: handshake + tick register only served verbs, `noteSkew` once per change | reused (`tool_names`); no change |
| `launchctl` → plists | the `rmx` binary | that binary | conforms: `binary_identity`, fail closed | reused (the asking rule) |
| `instructions` compile → `.claude/rmx-instructions.json` (check units) | a unit's `run:` (`rmx rules builtin pop-in-commit`; the builtin is a positional) | `rules check`, from the commit-msg hook or the PostToolUse leg: the hook PATH's `rmx` | none: an unknown builtin is `ClickException` exit 1, read as `fail`: the hook stops every commit, the leg says "fix it and amend" (680-B1); the compile takes any name | D2, D3, [[#builtins]] |
| `init_agents` / `compose` / `hooks._install_briefing` → command, skill, agent and rule bodies, the user-level pair, `.refmatrix/CLAUDE.md` | `rmx` routes, fenced and inline | the session's Bash: the same `rmx` as the hook PATH's | none: a dead route fails when a model runs it (HEAD: `save-state.md:60` names `rmx memory organise`, which no release has) | D3b (L545 Q298) |

{#census-table}

Out of scope: `agent-bashrc.sh` (shell functions; a call fails loudly in the agent's shell),
`mcp__rmx__` names in prose (a body that names a tool also says its fallback; `tools:` is the
list that is checked), and the sidecar and the rest of the compiled table (data, not capability
names; no sighting). A check unit's `run:` that is not an `rmx` call (`./scripts/checks/*.sh`)
is the project's script, not checked. {#census-out}

## D2. The mechanism: one module, one judge {#mechanism}

New engine module `src/refmatrix/capabilities.py`. It imports stdlib, `shell_calls`,
`agent_ledger` (`definition_tools`, the one reader of `tools:`), `modgen` and `modctl`, and
never imports `cli` or `verbs` (ADR 0006 L1, L2).

- `Need(kind, name, where, events)`: `cli` = command path plus the options and choice values it
  passes (`handoff agent --event check`); `tool` = `mcp__rmx__<x>`. `where` = file and entry.
  **The words after the path are read as click reads them**: `--name` and `--name=value` (split
  at the first `=`); a short option `-k`; a cluster `-rn` letter by letter, where a letter that
  takes a value takes the rest of the word as that value; the word after an option that takes a
  value is that value; `--` ends the options, and every later word is positional. A value is
  checked only against an option's choices, and a value holding `$` is not checked. A
  positional word is checked only against a `click.Choice` argument at its position (D3's
  builtin case).
- `config_needs(project_root, home)` walks the installed artifacts. These are the rmx-managed
  settings entries (`_is_rmx_hook`), the marked git hooks, the search scripts
  (`search_hooks.render_scripts` names) and `.claude/agents/*.md`. `render_needs(block,
  artifacts)` does the same over a render before it is written. Both use ONE call parser,
  `shell_calls.rmx_calls(text)` on `shell_calls.calls` (a word whose basename is `rmx`, then its
  words). It lives in `shell_calls` because the instruction compile reads it too
  ([[#builtins]]), and `capabilities` imports `instructions`, so placing it here would make an
  import cycle.
  A call word that is a variable (`$RMX`, `"$RMX"`, `${RMX}`) is a call to the hook runtime when
  the same text binds it to `rmx` or to `${<ENV>:-rmx}`. Its default is what runs; an override
  through `<ENV>` names another runtime and, like an explicit path, is not modelled. Any other
  binding is not a call. R8 holds this parser to the real render, including `_counted`'s
  `$( { … } )` body and the search script's `"$RMX" grep`.
- `config_needs` also reads each check unit's `run:` from the compiled table,
  `.claude/rmx-instructions.json`, which is the file `rules check` reads. R10 reads the
  packaged `templates/checks/*.md` frontmatter `run:` lines.
- **Manifest** = `{version, import_path, commands: {"<path>": {"options": {"<form>": {"value":
  bool, "choices": [..] | null}}, "args": [[..] | null, ...], "passthrough": bool}}}`.
  `cli.cli_manifest()`, in the CLI layer beside `version`, builds it by walking `cli.main`: one
  entry per command path (groups and hidden commands included). `options` holds every `opts`
  and `secondary_opts` form of each `click.Option` (long and short, each its own key, plus
  `--help`), whether it takes a value, and the choices of a `click.Choice`. `args` holds, in
  order, the choices of each `click.Choice` argument and `null` for any other; a `nargs=-1`
  argument ends the list. `passthrough` is true when the command's `context_settings` set
  `ignore_unknown_options` or `allow_extra_args` (`rmx grep`, `cctree`). On such a command an
  unknown option is skipped, not a miss; its known options and choices are still checked. **`rmx version --json
  --cli`** prints it as one JSON line, and it is passed into the module as data. A binary from
  before CF2 rejects `--cli` (exit 2): that is `Unknown`.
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
  it is `Unknown`. None exists today, because the plugin tag is unpushed. This release's
  `tool_names` reads another release's schema. A schema it cannot read (no `verbs` list, or an
  entry with no `name` or `surface`) is `Unknown` naming the file, never an empty set.
- `missing(needs, manifest, tools) -> list[Miss]`. Each miss prints through ONE table,
  **`CAPABILITY_LINES`**. It is registered in `_HINT_TABLES` as `capabilities.py:CAPABILITY_LINES`
  → `test_hook_wiring.py::test_every_capability_hint_works` (bug-619's rule). Its classes:

  | class | names | routes |
  |---|---|---|
  | `cli-command` | the call, its file and events (or file:line for a body), runtime path and version | `rmx install-hooks --check`; "deploy the release that has it" |
  | `cli-option` | the same, plus the flag or choice value | the same |
  | `tool-unserved` | agent, tool, the mod's folder and version | `rmx install-hooks --check` |
  | `mod-off` | how many agents list `mcp__rmx__*`; no settings scope loads the mod | `rmx mod enable`, then restart the session |
  | `runtime-unknown` | runtime path and reason (no answer, timeout, not on the hook PATH, unreadable schema) | `rmx install-hooks --check` |

  Following `rmx install-hooks --check` as printed exits 1 and names the same miss: it is the
  diagnostic, so R3 asserts exactly that.

{#mechanism-body}

## D3. Render and check {#render-check}

- **`rmx install-hooks --check`**: `CheckReport` gains a third leg, `runtime_ok`, made of
  `config_needs` against `runtime_manifest(hook_runtime(...))` and `served_tools`. It runs only
  in `check_all`, so `hooks.check` (the leg that `test_repo_hooks_in_sync` pins) is unchanged.
  Any miss fails the leg, and `runtime-unknown` fails it closed (Q-c). So does an input the
  leg cannot read (settings, a git hook, an agent definition, the verb schema): it is named,
  never skipped. This makes it the check-time twin of 0930-B1's consumer case: a project with
  mod-tool agents and no mod configured fails `--check` with the `rmx mod enable` route.
- **One runtime per check.** Settings hooks, git hooks, scripts and bodies are all checked
  against `hook_runtime`. Git hooks run on git's PATH and bodies on the session's; both put
  `$HOME/bin` first on this machine. A terminal whose PATH puts another `rmx` first is not
  modelled.
- **Agents:** the leg walks the project's `.claude/agents/`, which is what this generator
  writes. `~/.claude/agents/` is not rmx's render. The run-time check still reads both.
- **Builtins:** the check units' own cases are in [[#builtins]]: the manifest records the
  builtin names, an unknown name exits 127, and the compile refuses a unit whose builtin the
  compiling rmx lacks.
- **`rmx install-hooks --apply`** (both the composed and the uncomposed paths, and every other
  writer of these artifacts; GREEN lists them with `rg`): `render_needs` against the same
  runtime. The command prints each miss line (and `runtime-unknown`) and writes anyway, with
  exit 0 (Q-a). D4 degrades the window. The dev tree commits master's render by design, so refusing would
  deadlock it against `test_repo_hooks_in_sync`. It refuses only what the compile refuses,
  which includes a unit whose builtin the compiling rmx lacks ([[#builtins]]).

{#render-check-body}

### Check units: a builtin the runtime lacks (680-B1) {#builtins}

680-B1 is this class at a check unit. The dev tree's table named `rules builtin
template-versions`. Deployed 0.93.1 lacked that builtin, and its `ClickException` exit 1 read as
`fail` on every commit. Each part below uses a mechanism CF2 or I1.e already has:

- **The manifest.** `rules builtin`'s `name` argument becomes
  `click.Choice(sorted(checks.BUILTINS))`. The manifest records the names, so a unit whose
  `run:` names a builtin the hook runtime lacks is a `cli-option` miss at `--check`, at
  `--apply` (said and written, Q-a), and in D4's line. GREEN lists the tests that pin today's
  `rules builtin <name>: no builtin check …` text (`test_retired_checks_are_gone` is one). Each
  moves to the new line, and no test is dropped.
- **An unknown name exits 127 (case 1).** The parameter type sets the usage error's
  `exit_code` to 127 and keeps click's text: `Error: Invalid value for
  '{fixed-is-reachable|…}': 'x' is not one of …` (probed on click 8.3.3). D3 said `'NAME'`
  before; the metavar is the choice list. The exit is 127, not 126. sh's 127 means "not found",
  which is true here: this runtime has no such builtin. 126 means "not executable", and the
  runner's fallback cause would print that, which is wrong. Nothing else reads this 127.
  `run_checks` is the only reader of 126/127 (`_CANNOT_START`, `checks.py:541`), and check units are the only
  callers of `rules builtin` (five `run:` lines at `188537ac`, each `rmx rules builtin <name>`).
  - The runner reads the check as `could not run`: never `fail`, and never passed (I1.e D2).
  - Its cause is `skew` when its stderr tail matches `instructions.USAGE_ERROR_RE`
    ([[#failure-schema]]), and `cannot-start` otherwise. Its `check_failed` row reads
    `skew <s>s` (bug-640's classes). A missing script stays `cannot-start`.
- **The next step for a skew.** `NEXT_STEP_LINES` gains the class `skew`. It says that `{n}`
  check(s) could not run because the `rmx` that ran them lacks the builtin each names, that
  `rmx install-hooks --check` names each, and that they are judged once a deploy has them.
  - A skew result is never routed to an amend or to `--head`: the same runtime cannot judge it.
  - Other results keep their route. When both kinds are present, the skew line is appended, as
    `judge-head` is appended to `made`.
  - At trigger one the commit is still stopped (I1.e D2). If every check that did not pass is
    a skew, the line says the commit was not made and then gives the skew line, never "fix,
    stage the fix".
- **The compile refuses a unit whose builtin this rmx lacks (case 2).** `compile_layers` gives
  each `check` unit one more rule. Each bare `rmx rules builtin <name>` call in its `run:`
  (`shell_calls.rmx_calls`) must name a key of the compiling process's `checks.BUILTINS`. A
  name holding a D3b placeholder character is not checked. A unit that breaks the rule is
  `UnitError(where, "unknown builtin", "`rmx rules builtin <name>`: this rmx (<version>) has no
  such builtin; it has <sorted names>")`. `CompileRefused` then names the file and nothing is
  written, as for every refused unit, and `--check` prints a `refused` line. Both layers are
  judged. A packaged unit can only break the rule in a release that removed its own builtin.
  - **Against Q-a.** The refusal judges the compiling process, the code that writes the table.
    Q-a's say-and-write judges the hook runtime, another binary that a deploy brings up to
    date. No runtime this rmx knows of can run a unit whose builtin the compiling rmx lacks. In
    the dev tree the compiler is master's code, which has every builtin master names, so
    `test_repo_hooks_in_sync` cannot deadlock.
  - **Where it meets 680's site.** The rule fires when an older rmx compiles a table that names
    a newer builtin through a local unit. `.claude/checks/template-versions.md` is such a unit.
    After such a merge, the deployed `rmx install-hooks --check` (CLAUDE.md's before-commit
    item) runs in the dev tree and names the unit and the builtin. D3's runtime leg names the
    same call, and D4 says it once per change.

## D3b. Route bodies (L545, Q298 = b) {#bodies}

- **Walked:** `--check`'s runtime leg walks the **installed copies**, through
  `capabilities.body_needs`. These are the files `--check` already classes against a template
  (generated, stale or local edit), from the same enumerators: agents and commands named by
  `init_agents.packaged_md`, the installed paths of `instructions.load_layers(project).packaged`
  (rules, skills, triggers, checks), the user-level pair (`USER_LEVEL_COMMANDS` under
  `user_commands_dir()`) and the briefing (`.refmatrix/CLAUDE.md`). The installed copy is what
  a model reads, local edits included. A file classed `local` is the project's own and is not
  walked. `--apply` says the misses in the bodies it writes. D4 does not walk bodies: a dead
  route fails once, loudly, when a model runs it, and the SessionStart budget stays with the
  hooks. R10 walks the **packaged templates** against this release's own manifest, so no
  release ships a dead route.
- **A route** is one of two things. The first is a line in a fence whose info string is empty
  or a shell (`bash`, `sh`, `shell`, `zsh`, `console`), with any `$ ` prompt stripped. The
  second is an inline code span that starts with `rmx `. Both go through `rmx_calls`, after an
  unquoted ` #` comment is cut. Only a bare `rmx` word is a call. An explicit path
  (`.venv-eval/bin/rmx`, `scripts/rmx-master`) names another runtime and is not checked.
- **Checked:** the command path, each `--option` and each choice value. Positional arguments
  never are, so a placeholder there needs no rule. A path word holding `/` or `|` lists
  alternatives (`rmx task push/pop/list`), and each alternative is checked.
- **Skipped, never flagged:**
  - A **placeholder** is a word that holds any of `<`, `>`, `{`, `}`, `[`, `]`, `$`, `…` or
    `...`. In the path it skips the whole call (`rmx <verb>`). In an option or a value it skips
    only that word.
  - An **example** is a fence whose info string holds the word `example` (`bash example`), or
    a fence in any other language (`text`, `json`, `markdown`). Neither is walked. This is how
    an author shows a line that is not a route.
- **Measured at `72228fa5`** with a throwaway resolver over the dev click tree. The packaged
  templates hold 130 calls and the briefing 64. All of them resolve but one:
  `commands/save-state.md:60` names `rmx memory organise`, which is 26.5's command and is not
  built. The route stays: 26.5 builds the verb in 0.94.0 before this task's GREEN, and bug-624
  closes with 26.5 (L548).

## D4. Run time: the runtime judges itself at SessionStart {#run-time}

Claude Code takes a snapshot of the hooks at session start, so SessionStart is when a hook
config takes effect. `_report_cmd`'s entry (`rmx rules fire --event SessionStart`) is always
rendered (the agent ledger is a counted producer). The hook runtime runs that entry itself.
Its process therefore checks `config_needs(project)` against **its own** in-process manifest
and `served_tools(project)`. There is no extra process and no render change, so no fleet
reinstall is needed for this leg.

- **The line**, through `CAPABILITY_LINES`:

  ```text
  rmx hooks: this project's hooks name N capabilit(y|ies) the hook runtime lacks (rmx <version>,
  <path>): `<call>` (<events>), ...; M call(s) rejected since <ts>, newest <ts>. Every call fails
  until a deploy that has them: `rmx install-hooks --check` lists each.
  ```

  With no static miss and new `skew` rows: `rmx hooks: M call(s) rejected as usage errors by
  the hook runtime (rmx <version>) since <ts> (last: <hook>: <cause>), newest <ts>`.
- It says each miss once per change. A key in `FAILURES_REPORTED_REL`'s state, `capability_said`
  (runtime version plus the sorted miss names), records what was said. It is said again only when the runtime or
  the set changes, or when new rejected calls arrive. Masked entries and git hooks are covered
  as well, because the check reads the config, not the calls.
- **One counted line, not a failure on every call.** `_failure_kind` reads a row as `skew` when
  its `stderr` is one of click's usage-error lines. `instructions.USAGE_ERROR_RE` ([[#failure-schema]]) matches the
  `Error: ` lines of click's `UsageError` family: `No such command`, `No such option`, `Invalid
  value for`, `Missing option` / `Missing argument` / `Missing parameter`, and `Got unexpected
  extra argument`. Our own exit 2 (`focus_cmds`' `SystemExit(2)`) prints none of them. This happens at read time, so bug-492's
  live rows reclassify too (Q-d). `skew` joins `FAILURE_KINDS`, and therefore the `_said_rows`
  sum (bug-528's lesson). It is said only inside the capability line (`N calls rejected since
  <ts>, newest <ts>`), never as a failure of the hook's own kind.
- **Rows already said stay said.** Rows said before CF2 move to `skew` on the first read after
  the deploy (bug-492's 112). The report finds new rows by position (`_said_rows`), not by kind.
  The stored counts of a 0.93 state sum to `rows`, and `skew` adds 0, so the first report's
  position is `rows` and nothing is said again. The stored per-kind counts are then rewritten
  under the new kinds, and their sum is still `rows`. A count that shrinks therefore changes
  nothing that is said, and no `N since` is ever negative. 33.2 replaces the position with
  `said_total` ([[#failure-schema]]), which keeps the same property under rotation.
- An input the check cannot read is a `problems` line. `rules fire` prints its lines and then
  exits 1, so the wrapper counts it as `dispatcher`. It is never a silent skip (no silent
  failures).
- Cost: inside `rules fire`'s budget. GREEN measures the added time on a copy of the dev tree's
  config. The goal is under 50 ms, and GREEN reports the number.

{#run-time-body}

## D4b. The failure-row schema, shared with 33.2 {#failure-schema}

CF2 and 33.2 (telemetry retention, 0.94.0) both change `failure_report` and
`.hook_failures.reported.json`. Agreed with arch-331 on 2026-12-07 (rev-specs `#t332-cf2`,
`#tcf2-rotation`). 33.2 states the same schema in its `#d6-cf2`:

- **One rule for a row's kind.** `instructions.failure_kind(kind, usage_error)` returns `skew`
  when `usage_error` is true, and otherwise the written `kind` (absent or unknown reads
  `dispatcher`, as today). `_failure_kind(row)` is `failure_kind(row["kind"],
  bool(USAGE_ERROR_RE.search(row["stderr"])))`. `USAGE_ERROR_RE` and `failure_kind` live in
  `instructions.py`, the module that reads the rows; `capabilities` imports them.
- **The rollup key is stable** (33.2 D4): the written `kind`, `hook`, and `usage_error`,
  computed when the row is rolled. Lifetime counts apply `failure_kind` to rollup keys and to
  raw rows alike. A rollup row without `usage_error` reads false. `usage_error` is **frozen
  when the row is rolled**. A later change to `USAGE_ERROR_RE` reclassifies raw rows only,
  never rolled ones, so a rollup's `skew` count is history and is never recomputed.
- **One authority for "new"** (33.2 D6): `said_total`, the rows said in the class's lifetime,
  all kinds together. The new rows are the newest (lifetime total now − `said_total`) rows,
  classified at report time. `lifetime` ({kind: count} under the current rule) is display only
  and is never subtracted, so reclassifying a row never says it again. A state without
  `said_total` starts from `_said_rows(state)`. The legacy `rows` and per-kind keys stay
  written for a rollback. They are counted over the live `hook_failures.jsonl` only, not the
  lifetime, because that file is all a release before 33.2 reads (CF2's position included). A
  rollback therefore reads a position in the file it reads. That holds forward only: at CF2's
  merge a rollback to 0.93 and the roll-forward after it say again every row past the stored `dispatcher` and `capture`
  counts (239 on a copy of the live log, few of them usage errors; bsd-cf2 C-S2), since
  the stored per-kind counts no longer sum to `rows` under the older reader (bsd-cf2 S1); the
  code fix is 33.2's GREEN's.
- **Clamp.** If the lifetime total now is below `said_total`, nothing new is said. This
  happens with a state copied from another store, a hand edit, or a rollback that kept
  `said_total` from a newer class. `said_total` is then reset to the lifetime total now, and the
  report prints one line: `rmx rules: failure report state said <said_total> rows, the class
  holds <total>; reset, nothing said`. So the subtraction is never negative.
- **The check ledger reads the same regex** ([[#builtins]]). A check that could not start
  (126/127) with a usage-error line in its stderr tail has cause `skew` in its `check_failed`
  row. That row is written to `instructions/ledger.jsonl`, not `hook_failures.jsonl`. The
  failure report and 33.2's rollup read only `hook_failures.jsonl`, so they never count it, and
  no key above changes.
- **CF2's key** is `capability_said`: `{"runtime": "<version>", "misses": [sorted names]}`. It
  holds no count and no position, so 33.2's rotation of `hook_failures.jsonl` never resets
  it. Whether a `skew` row is new comes from the authority above.
- **Build order:** CF2 merges first. It adds `skew`, `USAGE_ERROR_RE`, `failure_kind` and
  `capability_said`, and keeps today's position. 33.2's GREEN follows: it adds `said_total`,
  `lifetime`, the rollup, the frozen key and the clamp, and tests them (its R7: a state from
  before CF2 with usage-error rows already said, followed by a rotation). CF2's GREEN already
  waits for 26.5 (L548). 33.2's RED writes usage-error rows as literal `stderr` and imports
  nothing CF2 adds, so it runs before and after CF2 merges (arch-331 `b7940b55`).

{#failure-schema-body}

rel: related-to -> [[task-33.2-telemetry-retention#d6-report]]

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
from `cli.main` and then runs it. To remove a builtin (R12, R13), it pops the name from
`checks.BUILTINS` before it imports the CLI, so both master's lookup and D3's `Choice` lack it.
One helper serves every CF2 row. It is a fake of the deployed binary, a process boundary, with
a new row in `test_mock_registry.md`. The deploy tree is `_deploy_tree(home)` plus a real
`verb-schema.json`.

| # | test (file) | entry point | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_check_names_a_hook_call_the_runtime_lacks` [command: `handoff nudge`; choice: `--event check`; git hook: `sync`; check unit `run: rmx rules builtin pop-in-commit` on a runtime without that builtin; a short option and an `=` value the runtime lacks] (`tests/test_capabilities.py`) | `rmx install-hooks --check` (checker: `rmx_bin()`) | exit 1; one line per miss, naming the call, its events, the runtime path and version; settings and artifact legs in sync | exit 0 |
| R2 | `test_check_names_an_agent_tool_its_session_cannot_serve` [tool-unserved; mod-off] (same file) | `rmx install-hooks --check` | exit 1 naming the agent and tool / `rmx mod enable` | exit 0 |
| R3 | `test_every_capability_hint_works` [each `CAPABILITY_LINES` class] (`tests/test_hook_wiring.py`) | plant, then each backticked route as printed | `--check` exit 1 naming the same miss; `rmx mod enable` exit 0, then the agent leg clean | `ModuleNotFoundError: No module named 'refmatrix.capabilities'` |
| R4 | `test_session_start_says_a_missing_command_once_with_its_calls` [counted nudge; masked capture `tool-pre`; rows of each `USAGE_ERROR_RE` form and one `SystemExit(2)` row, written as `_counted` writes them; a 0.93 state (112 usage-error rows already said under `handoff` and `agents`)] (`tests/test_hook_wiring.py`, beside `_SAID_ONCE_CASES`) | the generated UserPromptSubmit entry ×3, then the generated SessionStart entry, both on the older runtime | ONE line naming `handoff nudge` + `3 calls rejected`; no `rmx handoff: 3 compaction hook failures`; 2nd SessionStart silent; one more call, said with 1; masked: said with 0 calls; each form read as `skew`, the `SystemExit(2)` row as its own kind; 0.93 state: no `calls rejected` for the 112, stored counts rewritten (sum = `rows`) | `rmx handoff: 3 compaction hook failures` present, no capability line |
| R5 | `test_apply_writes_and_says_what_its_runtime_lacks` [beside the hook calls, a check unit whose builtin the older runtime lacks] (`tests/test_capabilities.py`) | `rmx install-hooks --apply` (checker `rmx_bin()`, which has the builtin) | exit 0; settings == render; the table written with the unit; one miss line per capability, the builtin's among them | no miss line |
| R6 | `test_an_unknown_runtime_fails_check_closed` [binary without `--cli` (exit 2); no `rmx` on the hook PATH] (same) | `rmx install-hooks --check` | exit 1, `runtime-unknown` naming the reason | exit 0 |
| R7 | `test_a_served_install_says_nothing` [a composed install plus `rmx init`: hooks, agents, bodies, check units and the search script's `"$RMX" grep -E --limit 3`] (same) | `--check`, then the SessionStart entry | exit 0; no capability line | guard (no-noise): green at HEAD |
| R8 | `test_every_rendered_rmx_call_is_in_its_own_manifest` [each `_CENSUS_OPTIONS` setting; planted `rmx planted`] (same) | `render_managed` + `rmx version --json --cli` | the walk sees at least the known calls (scan-prompt, memory recall, handoff nudge/agent/remind, rules fire, focus hook, sync, the script's `"$RMX" grep`, `rules builtin`); every call resolves; planted named | `No such option: --cli` |
| R9 | `test_check_names_a_body_route_the_runtime_lacks` [a fenced line; an inline span; a choice value; a local edit naming `rmx planted-edit`; beside them a `<verb>` placeholder and a `bash example` fence] (`tests/test_capabilities.py`) | `rmx init`, then `rmx install-hooks --check` on the older runtime, without a command that a real installed body names in a fence and one that it names inline (RED picks both from R10's walk) | exit 1, one line per dead route naming file:line, the call and the runtime; the placeholder and the example are named nowhere | exit 0 |
| R10 | `test_no_packaged_body_names_a_route_its_release_lacks` (same) | every packaged template body plus the briefing render through `capabilities.body_needs`, resolved in `rmx version --json --cli`; a copy with a planted `rmx planted` line | 0 misses over at least 150 calls (194 measured); the planted line named | `No such option: --cli` |
| R11 | `test_an_unreadable_input_is_named_never_skipped` [agent definition not YAML; `verb-schema.json` with no `verbs`; settings not JSON at SessionStart] (`tests/test_capabilities.py`) | `rmx install-hooks --check`; the generated SessionStart entry | `--check` exit 1 naming the file; SessionStart: a `dispatcher` row naming it | `--check` exit 0, no line naming the file; SessionStart no row |
| R12 | `test_unrunnable_check_fails` [`builtin-skew`: a local unit with the dev tree's own `run: 'rmx rules builtin fixed-is-reachable'`, the older runtime without that builtin on the hook PATH; the existing `not-found` case also asserts its cause] (`tests/test_instruction_checks.py`, a case of `_AC3`) | `git commit` through the generated commit-msg hook (`rmx rules check --on auto --message`) | as the other cases (stopped, HEAD unmoved, named `could not run`), plus: the line names `exit 127` and `Invalid value for`; no line reads `fail` for it; its `check_failed` row's cause starts `skew`; the next step names `rmx install-hooks --check`, not "fix, stage the fix"; `not-found`'s cause starts `cannot-start` | `AssertionError`: "D2: no line names i1e-unrunnable-builtin-skew as could not run" (its line reads `fail`, exit 1, `no builtin check 'fixed-is-reachable'`) |
| R13 | `test_every_next_step_hint_works` [`skew`: R12's unit and older runtime, on a commit already made in a repo with no commit-msg hook, 680's path] (`tests/test_instruction_dispatch.py`, a `cls`) | the generated PostToolUse entry on `git commit`, then the printed command run as printed | the leg's text holds the `skew` line and, for that check, neither "amend" nor `--head`; `rmx install-hooks --check`, as printed, exits 1 naming `fixed-is-reachable` | `AssertionError`: no `skew` line; the leg says "fix it and amend" (680-B1's consequence) |
| R14 | `test_apply_refuses` [`check-builtin-unknown`: a local unit shaped as `3f850661`'s `.claude/checks/template-versions.md` (`kind: check`, `on: commit`, its PostToolUse binds), its `run:` `'rmx rules builtin planted-builtin'`] (`tests/test_instruction_units.py`, a case of `_REFUSALS`) | `rmx install-hooks --apply`, then `rmx install-hooks --check` | as every case (non-zero, the file and the rule `unknown builtin` named, the compiled file unchanged), plus `planted-builtin` and this rmx's version named; `--check` exit 1 with a `refused` line naming the same | `AssertionError`: "--apply accepted a bad unit (check-builtin-unknown); exit 0" |

{#red-table}

Mutants GREEN kills: answering an asked runtime in-process (R1). Checking command paths but not
options or choices (R1 choice). `skew` missing from `_said_rows` (R4, second SessionStart).
Saying the miss at every SessionStart (R4). Reading unknown as fine (R6). Reading the mod as
configured from the process env rather than the settings (R2 mod-off). An agent leg that skips
the project's `.claude/agents` (R2). A schema the reader cannot parse read as no tools (R11).
An unreadable input skipped (R11). Pass-through ignored, so `rmx grep -E` is a miss (R7,
R10). A `$RMX` call not read (R8). Short or clustered options, or an `=` value, not split
(R1). A builtin positional not checked (R1). Reclassified rows said again, or a negative
count (R4's 0.93 state). A usage-error form left out of `USAGE_ERROR_RE`, or every
exit 2 read as `skew` (R4). Inline spans not walked (R9). A path placeholder read as a miss, or an `example` fence walked (R9, R10). The packaged templates walked in place of the installed copies (R9's local edit). An unknown builtin exiting 1 or 2, so it reads `fail` (R12). Every 127 classed `skew` (R12's `not-found`). A skew routed to an amend or to `--head` (R13; R12 at trigger one). The compile judging the hook runtime instead of itself, so `--apply` refuses in the window (R5). A builtin the compiling rmx lacks compiled in (R14). A known builtin refused (R7, and `test_repo_hooks_in_sync` on the dev tree's table with its local `fixed-is-reachable` unit: both green at HEAD). {#mutants}

## Files {#files}

`src/refmatrix/capabilities.py` (new); `cli/admin_cmds.py` (`version --cli`, `install-hooks`
legs, `rules fire` SessionStart); a CLI-layer manifest walker; `hooks.py` (`CheckReport`,
`check_all`; no render change); `instructions.py` (`FAILURE_KINDS`, `_failure_kind`,
`failure_report`); `modgen.py` (`tool_names`); `modctl.py` (`mod_configured`); `cli/admin_cmds.py`'s `rules builtin` argument (a `Choice` exiting 127; its docstring's hand list of names goes, since `--help` prints the choices); `shell_calls.py` (`rmx_calls`); `checks.py` (`run_checks`' `skew` cause, `NEXT_STEP_LINES["skew"]`, `next_step`); `instructions.py` (`compile_layers`' `unknown builtin` rule). Tests for [[#builtins]]: `tests/test_instruction_checks.py` (R12), `tests/test_instruction_dispatch.py` (R13), `tests/test_instruction_units.py` (R14).
`templates/commands/save-state.md` is NOT edited: its `rmx memory organise` route stays, and
26.5 builds the verb before CF2's GREEN (L548; bug-624 closes with 26.5). If 26.5 has not
merged when GREEN runs, R10 names that route; GREEN waits, and never removes it. Tests: new
`tests/test_capabilities.py`; `tests/test_hook_wiring.py`; `tests/test_hooks_reproducible.py`
(`_HINT_TABLES` row). Registry: bug-492 `fixed` with Guard
R1, R4; `test_mock_registry.md` (the older runtime; the restart row's graduation text). On
ADR 0007's amendment, `#amend-15` with its bullet `#served-by-its-runtime`, is written by
arch-cf1b on this branch with this fold. It lands before GREEN starts, so no citation to it
dangles. `release-deploy` step 6 names the runtime leg; the lead edits it at the merge.
{#files-body}

## Risks {#risks}

- **Existing `--check` tests.** GREEN runs every existing test that calls `install-hooks
  --check`, and names in its summary any whose sandbox now fails for a real miss (mod-tool
  agents with no mod configured). The fix is that test's state, never a weaker check. Under
  the sandbox HOME with no `$HOME/bin/rmx` planted, the hook runtime is `rmx_bin()`, first on
  the sandbox PATH, and it is answered in-process. So results do not depend on the lane
  user's deploy.
- **The dev tree's gate window.** A merge that adds a hook call is followed by a window until
  its deploy. During it, the deployed `rmx`'s `--check` already fails on the settings leg,
  because master's render differs. The runtime leg adds the named miss. No gate changes, and
  D4 says the miss once to the sessions that run in the window.
- **Clones.** A builder's `--apply` in a littlebig clone prints master's new calls as misses
  against the deploy. That is expected: the line names the runtime and its version.
- **The parser.** `shell_calls.calls` was written for tool commands. `_counted`'s
  `$( { … } )` body and multi-line bodies are held by R8 and R10's floors, not assumed.
- **Transition, and the gates in the window** between CF2's merge and 0.94.0's deploy. A
  runtime from before CF2 neither answers `--cli` nor checks itself at SessionStart. A
  dev-venv `--check` run under the real HOME asks `$HOME/bin/rmx` (0.93.x), gets exit 2, and
  fails closed with `runtime-unknown` (Q-c). The line names that runtime and says the leg
  passes once 0.94.0 is deployed. None of the three gates is blocked:
  - CLAUDE.md's before-commit item ("`rmx install-hooks --check` clean") runs the bare `rmx`,
    which is the deployed 0.93.x. That code has no runtime leg, so it is unchanged until the
    deploy, after which it answers itself in-process.
  - The release gate's `devtree` leg and the lanes' `devtree` tier: the only test there that
    reads the real HOME is `test_repo_hooks_in_sync`, and it calls `hooks.check`, the settings
    leg. GREEN keeps it so: no test under the real HOME calls `check_all`.
  - `release-deploy` step 6 runs after the deploy, with the new runtime.

  A dev-venv `--check` by hand in the dev tree is red during the window, and that red is
  accepted.
- **Check units ([[#builtins]]).**
  - Both cases act only in a runtime that has CF2. Until 0.94.0 deploys, a 0.93.x runtime
    still reads an unknown builtin as `fail`, so 680-B1's own site needs its site fix (the
    check part merged in the deploy step).
  - Trigger one still stops the commit on a skew (I1.e D2). A consumer's table is compiled by
    its own runtime, which case 2 now holds to its own builtins. Only a table compiled by
    another rmx (the dev tree's, which has no commit-msg hook) reaches a runner that lacks a
    builtin.
  - After 0.94.0, a local unit whose builtin is merged but not yet deployed makes the deployed
    `--check` red through the window: a `refused` line plus the runtime leg's miss. This is
    the window above, named.
  - Left out: a check `run:` that names an rmx *command or option* the runtime lacks exits 2
    and still reads `fail` at the commit. There is none (five rmx `run:` lines at `188537ac`,
    each `rules builtin`). D3 and D4 name one at `--check`, `--apply` and SessionStart.
  - Spec lessons: `#i-stale-by-another-task`: fix-680's check part (chg-lc's round) edits
    `BUILTINS` and `rules_builtin`'s docstring (M2). GREEN re-reads both at master when it
    starts. `#i-decision-against-risks`: case 2 is checked against Q-a and the gate window
    above. `#t-real-input`: R12 and R13 use the dev tree's real `fixed-is-reachable` `run:`,
    and R14 is shaped as `3f850661`'s real unit.
  {#risks-body}

## Amendment: 680-B1's two cases (2026-12-08) {#amend-680b1}

arch-cf2a added 680-B1's two cases before RED, as ruled in the 6b POP row's cell under L545.
{#amend-680b1-lead}

- **Changed.**
  - [[#builtins]] is new: the `Choice` moves there from D3, an unknown name exits 127, the
    check ledger gets the `skew` cause, `NEXT_STEP_LINES` gets the `skew` class, and the
    compile gets the `unknown builtin` rule.
  - D2: `rmx_calls` moves to `shell_calls`.
  - D3: `--apply` refuses only what the compile refuses.
  - D4b: a bullet on the check ledger.
  - Census row 7, the older runtime (it can drop a builtin), R5's state, R12-R14, the mutants,
    the files, and the risks.
- **Where 680-B1's site fix meets these tests.** It meets none of R1-R14. They run in sandboxes
  and never read the dev tree's table or `.claude/checks/template-versions.md`, so merging the
  check part in the 0.94.0 deploy step neither turns them red nor depends on them. The two
  overlap in code only:
  - The check part adds `template-versions` to `BUILTINS`, so the `Choice` and `--help` list
    it, and M2's help-text fold needs no hand list.
  - `test_retired_checks_are_gone` moves to click's line. Its `returncode != 0` holds at 127.
  - 680-B1 closes on the deploy-step merge's sha as ruled, not on CF2's merge.
  - 680-B1 is a fourth sighting for the PATTERN. Its sightings list in
    [[2026-12-07-pattern-generated-config-ahead-of-runtime#sightings]] names it (since
    `1e35345e`; bsd-cf2 S3).

## Questions {#questions}

Answered by L545 (the user, 2026-12-07). {#answers}

- Q-a = Q294 **(a)**: `--apply` writes and says each miss, and exits 0. No flag makes it
  refuse a miss (there is no `--allow-skew`); it refuses only what the compile refuses
  ([[#builtins]]; bsd-cf2 S3). {#q-a}
- Q-b = Q295 **(a)**: the run-time agent check is unchanged in a session whose mod is live. The
  mod does not publish `RMX_MOD_TOOLS`. {#q-b}
- Q-c = Q296 **(a)**: an unknown runtime fails `--check` closed. {#q-c}
- Q-d = Q297 **(a)**: `skew` is read from click's usage-error line at read time. There is no
  shell tag. {#q-d}
- Q-e = Q298 **(b)**: command, skill and briefing bodies are in scope. The user: "#2 doesn't kick
  the can down the road. Why wouldn't we include the bodies?" See [[#bodies]]. It walks inline
  spans as well as fenced lines: the templates hold 67 of each, and a dead route in a span is
  the same defect. {#q-e}
