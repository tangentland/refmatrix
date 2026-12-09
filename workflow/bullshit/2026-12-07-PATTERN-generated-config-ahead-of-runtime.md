---
gmd: "0.1"
id: 2026-12-07-pattern-generated-config-ahead-of-runtime
title: "PATTERN: generated config ahead of the runtime that executes it (3 sightings)"
tags: [ch-bsd, pattern, generated-config, deploy, mod, hooks]
metadata:
  node_type: pattern
  created: 2026-12-07
---

# Generated config ahead of the runtime {#root}

A generated artifact (the hook config, an agent definition's tool list) is rendered from the dev
tree or merged `master` and takes effect at once, while the runtime that executes it (the
deployed `rmx`, the running Claude Code session) is older and lacks what it names: a subcommand,
a flag, a tool. Every call through it then fails, or is silently empty, until a deploy or a
restart catches the runtime up. {#mechanism}

Sightings: bug-492 (2026-12-01, the dev tree's hooks call `rmx handoff nudge` / `agent`, which
`~/bin/rmx` 0.90.3 lacked: 112 failures), 0930-B1 (2026-12-06, 24.8's `mcp__rmx__*` agent tool
names merged into a session that ran no mod, so every agent it dispatched had no rmx tool), and
green-0930w's open item 1 (2026-12-07, B1's own entry calls a deployed `rmx` with no
`--event check` until 0.93.0 deploys; [[bsd-0930b-0586298c#b1]]), and 680-B1 (2026-12-08, a
check unit named `rules builtin template-versions`, which deployed 0.93.1 lacked, so every
commit read `fail`; [[bsd-680-fc495c90#b1]]; CF2 takes its two cases at `#builtins`). {#sightings}

rel: evidence-for -> [[bsd-0930-c4e2b034#b1]]
rel: evidence-for -> [[bsd-0930b-0586298c#s5]]

**Class fix (its own task in 0.94.0, L525 Q248; CLASS-FIX row 0930-CF1 in OPEN.md; with 6b's
G14, which holds bug-492):** a generated entry that names a runtime capability (an `rmx`
subcommand or flag, an MCP tool name) is checked against the runtime that will execute it, at
render and at `install-hooks --check`: a name the deployed binary or the session's served tools
lack is refused or written behind a capability probe that degrades with one counted line, never
a failure on every call; plus a check with a planted must-fail case (a hook naming a
subcommand the deployed `rmx` lacks; an agent listing a tool the session does not serve). {#class-fix}
