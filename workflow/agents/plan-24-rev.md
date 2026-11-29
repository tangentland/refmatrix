---
gmd: "0.1"
id: agent-brief-plan-24-rev
title: "Brief: plan-24-rev, queue item 5 (row 16): the plan-24 freshness revision on the inputs that exist now, to approval"
tags: [agent-brief, plan-24, mod, planning, fable]
metadata:
  node_type: brief
  created: 2026-11-29
---

# plan-24-rev: the plan-24 freshness revision {#root}

rel: implements -> [[plan-24-mod-transport]]

Queue item 5 (L355): the last step before mod start. Revise plan 24 and its task specs so they
match the code and the decisions as they stand now, so the user can approve them. Planning work
on Fable 5.2. No ch-bsd round on the spec (L165, Q60 = a, L226). {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-row16`, branch `plan-24-revision`, base master
  `e210834d`. Commit only there. Docs only: no `src/` or `tests/` change.

{#where-body}

## The inputs, as they exist now {#inputs}

L355 cut the queue: 31.5, 21.5 phase M and 30.6 are post-mod and are not inputs. Use what
exists:

- [[plan-24-mod-transport]] (`drafting`) and its ten task specs under
  `workflow/plans/plan-24-mod-transport-tasks/`.
- ADR 0007, the instruction architecture (`docs/adr/0007-instruction-architecture.md`), and
  what shipped of it through 0.89.0: the compiled table (I1.b-I1.e), the probes on (I1.v), window
  1's ask units (L351), the composition (H1.c1; H1.c2/H1.c3 in flight), bsd-pass r4 (L359).
- ADR 0006 (module layout, Accepted) and the lean 29.5 (`cli.py` package move only, L355 (b)):
  any plan-24 task that names `cli.py` paths must hold after the move.
- The archived row-16 scope ([[finished-pop-rewrites#queue-2026-11-29]], row 16) and
  [[retriage-2026-11-24#row16-note]]; the Claude Code mod facts in the memory
  `reference_claude_code_mod_probe_facts`.

{#inputs-body}

## The revision {#build}

1. Record D1 as superseded (D-Q5) where the held items now retarget, or say why not.
2. Move the tool-event builder into 24.6.
3. Add 24.8's R5 rows.
4. From ADR 0007 (L226): 24.6's `tool.check` becomes a transport for the compiled table; answer
   the design note's four open questions; 24.7 ships skills, commands and hooks, never rules or
   `CLAUDE.md`, and decides whether the mod registers agents per project with their
   stack-derived `skills:` lists; 24.8's retarget list loses agent-start context (I1.g owns it);
   `skill.prompt` never fired in the probe and needs one.
5. The re-probe on the current Claude Code: list each fact the plan relies on, with the probe
   that would show it (command, expected output). Run a probe only if it needs no live store
   and no change to this machine's Claude Code settings; mark the rest `to probe` for the lead.
6. Each task spec stays about one page (L165). Cut what the inputs no longer support instead of
   extending it. Mark each spec's status `drafting` until the user approves.

Every decision that is the user's goes in a list of questions at the end of the plan, each with
options and your recommendation first. Do not allocate Q ids; the lead does that.

{#build-body}

## Rules and report {#rules}

- **Orient first:** a memory recall on the mod / plan 24 / the hooks it replaces, context lookups
  on `plan-24-mod-transport` and ADR 0007, and a bug-registry search for mod / transport rows.
  Name what you found.
- Read-only against every live store: lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`.
- GMD: `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON=/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python`, 0/0.
- Report as text by SendMessage to `team-lead`: head sha, what changed per spec (one line each),
  the probe list with results, the user's questions. Box: 120 minutes; report when done or when
  blocked.

{#rules-body}
