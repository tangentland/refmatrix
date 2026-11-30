---
gmd: "0.1"
id: impl-fix-bsdpass-l369
title: "fix-bsdpass-l369: bsd-pass 2.1.0 states the early look (L369) and the code-area owners (L370)"
tags: [implementation-summary, bsd-pass, ch-bsd, small-fix, text]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# fix-bsdpass-l369 {#root}

rel: implements -> [[ledger-rulings]]

The packaged `bsd-pass` skill and its gate said ch-bsd runs "once per critical-path task";
since the user's L369 (early look) and L370 (one builder per code area) that misled
(bsd-pass `#docs`). Small text task on the one path; the brief is
`workflow/agents/fix-bsdpass-l369.md` on master (`dcf419d5`), after this branch's base. {#lead}

## The change {#change}

- `src/refmatrix/templates/skills/bsd-pass/SKILL.md` 2.0.0 → 2.1.0 (a new rule: minor):
  the description; `#checklist-lead` item 1 (the early look on spec + test-first commit,
  task scope only, findings as acceptance criteria) and item 3 (a finding or fold goes to the
  area's owner); `#one-pass` (the early look reviews no range, re-checks no open finding,
  writes no carried-over section; the pass before the merge checks its criteria). 9,536 B,
  under the 10,000 B preload limit; no ledger id, no path (the project-specifics guard).
- The `bsd-pass-gate` unit's text is `from: bsd-pass#checklist-lead`, so its file is
  unchanged; its compiled text in `.claude/rmx-instructions.json` changed with the section.
- `CLAUDE.md` `#task-completion-workflow` item 4 and `#before-commit`, and
  `workflow/ORCHESTRATION.md` large-path step 5: the same statement with L369/L370.
- `VERSIONS.json` row by `scripts/template-versions.py --append`; the installed copy and the
  compiled table rendered by `hooks.render_artifacts` with the clone's code, throwaway HOME.
- `tests/test_instruction_units.py` `_SKILL_VERSION["bsd-pass"]` = 2.1.0 (test first).

{#change-body}

## Self-audit {#self-audit}

1. **SA-1 ran it for real:** `scripts/template-versions.py` (70 files, exit 0);
   `./scripts/lint-gmd.sh` 0 errors 0 warnings; the compiled gate text read in the diff.
2. **SA-2 wiring:** the gate pulls `#checklist-lead` by `from:`; the compiled table carries
   the new text (diff of `.claude/rmx-instructions.json`, `bsd-pass-gate` row).
3. **SA-3 census:** grep of "critical-path task" / "once per critical" over `.claude/`,
   `src/refmatrix/templates/`, `CLAUDE.md`, `docs/`, `scripts/`, `tests/`: the skill (3
   sites), its installed copy, CLAUDE.md (2), ORCHESTRATION (`#task-one-path` already right,
   step 5). The ch-bsd core and overlay restate no "when"; all sites now agree.
4. **SA-4 bounded:** N/A, no code path changed.
5. **SA-5 busy vs absent:** N/A, no daemon or store call.
6. **SA-6 guard can fire:** the version pin failed at the test-first commit (see the run logs).
7. **SA-7 failures loud:** N/A, text only.
8. **SA-8 nothing handed off:** the ch-bsd core's `#0a-open-findings` still reads as if every
   run re-checks open rows; the skill (which ch-bsd preloads) scopes the early look out. Not
   edited here: another agent owns agent definitions this release (L370).
9. **SA-9 the number measures the claim:** the byte count is `wc -c` of the packaged file.
10. **SA-10 fails for its reason:** the pin's E line names version 2.0.0 vs 2.1.0.

{#self-audit-body}
