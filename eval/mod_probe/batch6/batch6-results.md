---
gmd: "0.1"
id: mod-probe-batch6-results
title: "Plan-24 mod probes, batch 6 (2026-12-06): 24.7's load rows 22, N3, N4, N5, N6 on Claude Code 2.1.337"
tags: [eval, probe, mod, plan-24]
metadata:
  node_type: measurement
  created: 2026-12-06
---

# Plan-24 mod probes, batch 6 (2026-12-06) {#root}

rel: evidence-for -> [[plan-24-mod-transport#reprobe]]
rel: evidence-for -> [[task-24.7-distribution#rev-reprobe]]
rel: derives-from -> [[mod-probe-batch5-results]]

Claude Code 2.1.337, the lead, for 24.7 ([[task-24.7-distribution#rev-reprobe]],
[[task-24.7-distribution#rev-answers-q7]]). Each probe mod (`mods/mk.sh <dir> <name> <label>`)
appends `<label> session.start` to `<cwd>/load.log`, so a session's log names the copy that
loaded. Copies A and B (`pd7`), an installed copy INST (`pd7` from the scratch marketplace
`mods/mkt`), and R (`pd9`). {#method}

**No login needed for a load question:** under a scratch `CLAUDE_CONFIG_DIR` with no login,
`claude -p` prints `Not logged in` and exits 1, but the plugins load and `session.start` runs
first. So rows 22, N3, N5 and N6 ran under scratch config dirs (`mods/case.sh`), and this
machine's settings and plugin list were never touched. N4 needs a live turn: it ran
interactively in `tmux` under the lead's own login, in a scratch project, with the mod given
by the process env (no settings file edited). {#no-login}

| row | fact | result | evidence (`logs/load-logs.txt`) |
|---|---|---|---|
| N3 | `CLAUDE_CODE_PLUGIN_DIRS` in a user settings `env` block loads the mod; the same in a project's settings does not | **yes, and no:** the user block loads it (`-p`); a two-path list loads both; a project's `.claude/settings.json` or `settings.local.json` `env` block loads nothing. Interactive under the user block: not run (no login in a scratch config; the process-env load is interactive in N4) | `n3-user-env`, `n3-list`; `n3-project-env` and `n3-project-local-env` wrote no log |
| N4 | a change under the loaded folder reloads the mod in a live interactive session | **yes, by the next turn:** the transcript showed `∷ pd9: reloaded (1 hook: session.start)` and `session.start` ran again with the new code (R1 → R2, 9.6 s apart, no restart). The version header of the next request follows from the reloaded module's constant (not probed with rmx itself) | `n4` |
| N5 | a dev copy beside the user-settings copy of one name: which loads; which copy `claude plugin test` and `validate` run | **`--plugin-dir` wins:** B loaded, A did not. **A process-env copy loses** to the user settings block (the settings `env` value replaces the process's). **`claude plugin test <dev copy>` tests the dev copy:** its test asserting copy B passed with A in user settings; `validate` passed | `n5-plugindir-vs-user`, `n5-procenv`; `mods/TA`, `mods/TB` |
| N6 | a project's `enabledPlugins["<name>@inline"]: false` keeps the mod out while the user settings load it | **yes:** no load in that project (`-p`); a project's `settings.local.json` `false` does the same (2026-12-06, for red-247's issue 7; control loads), and a user-level `false` too | `n6-project-disable`, `n6-user-disable` wrote no log |
| 22 | an installed copy against an inline copy of one name, by scope | **the inline copy wins in every scope:** installed at user, project or local scope beside the user-settings copy, only A loaded. Alone, the installed copy loads (control); `--plugin-dir` beats it too | `r22-user`, `r22-project`, `r22-local`; controls `r22-ctl-user`, `r22-ctl-project` |
| 26 (part) | `claude plugin validate` / `test` with no login | **yes:** both ran under a scratch config with no login. As an `rmxtest*` user: not run | N5's runs |

{#results}

**What it means for 24.7.** R4's refusal of an installed copy is not needed for the deploy
copy's sake: the inline copy always wins (rows 22, [[task-24.7-distribution#rp-22]]: AC-3 keeps
only the status listing). `rmx mod enable`'s user-settings write is the carrier d4 assumed (N3).
The deploy fast-forward reloads live sessions (N4), so R5 can say so. The 24.4 R7 gates test
the dev copy on this machine even with the deploy copy enabled (N5): `run_claude` needs no
change. A process-env copy is overridden by the user settings once `enable` runs (N5): a dev
loop uses `--plugin-dir`. The per-project switch works (N6, L500 q7). {#meaning}
