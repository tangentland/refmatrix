---
gmd: "0.1"
id: agent-brief-arch-341
title: "Brief: arch-341 (ch-architect, Opus): plan-34's first two task specs (34.1 forget that sticks, 34.2 the push token quick win)"
tags: [agent-brief, spec, plan-34, negation, memory]
metadata:
  node_type: brief
  created: 2026-12-05
---

# arch-341: specs for plan-34 slices 1 and 2 {#root}

rel: implements -> [[plan-34-negation#slices]]

You are arch-341, `ch-architect`. Plan-34 (negation) is settled and unspecced (POP row 1z); the
user asked for its spec work (2026-12-05). Slices 1 and 2 are **features** (RED and GREEN follow
in separate hands), so each spec carries its RED test list. You write no `src/` code and no
test. Slices 3-6 are specced after 34.1's history design is approved: they reuse it. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-341`, branch `arch-341`, base master (the
  dispatch names the sha).
- **Read:** `workflow/plans/plan-34-negation.md` whole (G1, G4, G5, G8, G10 (a) (c) (d),
  `#slices`, `#instructions`, `#constraints`); L483-L494 in `workflow/ledgers/rulings.md`;
  bug-555 and bug-556 in `workflow/bug_registry.md`; the `spec-lessons` skill; then the code
  each slice touches. 34.1: `rmx memory forget` (`store.py` `forget_memory`, near `:2893`),
  purge's tombstone events and log replay (`purge_entity`, `purge_path`,
  `rebuild_index_from_log`), the bridge (`ingest_gmd.py` `ingest_gmd_paths`), sync and
  reingest, the guardrail compiler (`.claude/p20-0/compile_guardrails.py`), the memory-dir
  layout (`memory_layout.py`, ADR 0005). 34.2: the push channels that render `rel:` and
  `amended by:` lines (`context.py:1556`, `:1628`, `recall_pack.py:141`; the
  `prompt_recall` and `session_start` pack channels in `verbs.py` near `:1409`, their budgets in
  `hook_budget.py`; `scan.py` `scan_prompt`) and the logged product path the measurement reads.
- **Write:** `workflow/plans/plan-34-negation-tasks/task-34.1-forget-that-sticks.md` and
  `task-34.2-push-token-quick-win.md`, one page each in the house spec shape (decisions,
  requirements, ACs, files, the RED list with each test's predicted E line at HEAD, open
  questions one line each). 34.1 settles where history lives (on the existing tombstone and
  purge machinery, not a new subsystem), what every rebuild path honours, the file's move,
  G1's evidence reach for a secret (L494 (1)), bug-556's guardrail half, and the first pair of
  G10 (d)'s eval. 34.2 states the before and after measurement and its numbers' source. Every
  name, file and line you cite is checked with `rg -n` at the base sha. A choice the plan or a
  ruling leaves open is a question, not a decision.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: each spec's sha, its AC and RED-list counts,
  the open questions.
- **Hard rules:** read-only against every live store (a forget probe runs only in a throwaway
  store under a short `mkdtemp()` root, never this repo's or `~/.refmatrix`); no filesystem
  search from `/`; no test suite run; caller lists from `rg -n` (bug-526); never export
  `REFMATRIX_ROOT`; never edit `~/.claude/MEMORY-RULES.md` (the user's file, changed only with
  the user's approval when the verbs ship).
- **Orient first:** a memory recall on forget, supersede, tombstone and guardrail
  (`feedback_negation_authority_and_contradictions`, `feedback_decay_never_loses_knowledge`);
  context lookups on `forget_memory`, `purge_entity`, `ingest_gmd_paths`; a bug-registry search
  on the `memory-session` and `graph-consistency` families; name what you found.
- **Time box:** 150 active minutes; report when done or blocked.

limits: tool_calls=300 commits=10 lane_runs=1 active_min=150

## Amendments {#amendments}
