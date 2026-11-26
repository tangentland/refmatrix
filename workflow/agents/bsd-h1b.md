---
gmd: "0.1"
id: agent-brief-bsd-h1b
title: "ch-bsd brief: the one pass on H1.b stack-neutral cores (71e343df..ab7c0b1a)"
tags: [agent-brief, ch-bsd, plan-32, h1, templates]
metadata:
  node_type: brief
  created: 2026-11-26
---

# ch-bsd: H1.b, one pass {#root}

rel: implements -> [[task-H1.b-stack-neutral-cores]]

You are ch-bsd for [[task-H1.b-stack-neutral-cores]]. This is the large change's one pass
(CLAUDE.md `#task-completion-workflow` step 4). The range is `71e343df..ab7c0b1a` on branch
`task-H1.b-stack-neutral-cores` in `/Volumes/littlebig/refmatrix-h1b-build`: 20 commits, 43
`src/` files, mostly template text. Clone it into `/Volumes/littlebig/refmatrix-bsd-h1b` and work
there. {#role}

## Read {#read}

- The spec (D1-D10, AC-1 to AC-9, its mutations).
- ADR 0007 `#distribution`.
- L271 (the lead's rulings on spec-h1bc's points) and L226 in `workflow/plan-of-plans.md`.
- GREEN's summary `workflow/implementation_summaries/task-H1.b-stack-neutral-cores.md` (in the
  clone).
- RED's notes `/Volumes/littlebig/refmatrix-h1b-red/workflow/review-output/h1b-red-notes.md`.

{#read-body}

## What the builder claims {#claims}

- 12 stack-neutral cores and 13 SDD commands, each with the practice-stance marker.
- 12 pack cells plus `rules/stack-docker.md`. The python and node cells stay inert until H1.d.
- D6's pack gate is `pack_stack`, `is_pack_file` and `load_layers`. D7's `skills:` frontmatter
  exception is in `template_copy_class`.
- This repo is re-installed from the cores (D8).
- `#severity-levels` is byte-identical to base.
- All ten RED mutants are killed. M8 is killed only after RED's `402d9690`.
- bug-330 was a RED defect: the precedence of the missing-core set.
- Verify: 41 files at `59ddf362`, 1,159 passed plus the bug-330 failure.
- Real run: `init`, `install-hooks --apply` and `--check`, giving 39 `generated`, 0 drift, and
  13 pack files not selected.

{#claims-body}

## Check, at least {#check}

1. **Through the entry points.** In a fresh HOME and a throwaway project, with the dev `rmx` on
   the clone's `src`, run `rmx init`, `install-hooks --apply` and `--check`. Do it for a project
   with no stack, and for one that tracks a `Dockerfile`. Show what lands and what `--check`
   says. Then hand-edit one installed core and one pack cell, and show that `--check` reports
   drift.
2. **Is any stack text left in a packaged core or command?** Read the cores, not only the
   guard's seed list.
3. **Can D6's gate let a pack file through for a stack that was not detected, or drop a selected
   one?** Check D7's exception too: could it hide real drift in an agent file's frontmatter or
   body?
4. **This repo's own re-install (D8):** do this repo's agents and commands still say everything
   the old ones did, between the cores and the overlays? List any passage that was lost
   rather than moved.
5. **The handoffs** to H1.c to H1.f and the open items in the summary: is each one entered
   somewhere a later task will read it?
6. **Your own mutants on the `src/` change.** At least D6's gate and D7's exception, applied
   one at a time.

{#check-body}

## Rules {#rules}

- Every live store is read-only to you. Use `scripts/rmx-master` read verbs and the read-only
  MCP tools.
- Never `find /`, never export `REFMATRIX_ROOT`, never push.
- Run tests only through `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh` (six
  slots, L275) on a committed sha. Put a deadline on every wait.
- Return the report as text, with a verdict (GO or DIRTY, with counts), the findings by level,
  and an OPEN.md row for every BULLSHIT or GATE. The lead persists it.

{#rules-body}
