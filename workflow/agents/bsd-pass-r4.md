---
gmd: "0.1"
id: agent-brief-bsd-pass-r4
title: "Brief: bsd-pass-r4, apply the approved ch-bsd stance and bsd-pass r4 text (repeats, patterns, misleading docs, no GATE)"
tags: [agent-brief, small-fix, bsd-pass, ch-bsd, instructions]
metadata:
  node_type: brief
  created: 2026-11-29
---

# bsd-pass-r4: the approved ch-bsd text goes in {#root}

rel: depends-on -> [[bsd-pass-r4-text]]

The user approved new text for ch-bsd (2026-11-29): a new opening stance, and a rewritten
`bsd-pass` skill. A repeated instruction breach and a known pattern are BULLSHIT whatever their
consequence. Misleading documentation is SKETCHY, but its text is fixed before the merge. GATE
is gone as a level. This is instruction text, so it takes the small path (L354): you write the
test changes and the change, the lead reads the diff. No RED/GREEN split, no mutation run, no
ch-bsd. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsd-pass-r4`, branch `bsd-pass-r4`, base master
  `e48c329b`. Commit only there. Lane group A (registered). Merge master in with
  `scripts/merge-master.sh <clone>` if master moves.

{#where-body}

## The change {#build}

The text is [[bsd-pass-r4-text]] (`workflow/agents/bsd-pass-r4-text.md`), verbatim. Do not
reword it; if a test or lint forces a wording change, stop and report it instead.

1. `src/refmatrix/templates/skills/bsd-pass/SKILL.md` becomes File A whole.
2. `src/refmatrix/templates/agents/ch-bsd.md`: B1 replaces the opening paragraph ("You are ch-bsd
   (the bullshit detector), an adversarial runtime verifier…"); B2 replaces the body of
   `## Severity Levels {#severity-levels}`; B3 replaces the body of
   `## Escalation Rules {#escalation-rules}`; B4 removes the per-rule levels in
   `## What You Check` and B5 adds check 12, Contradictions (amendment, 2026-11-29). Nothing
   else in that file changes.
3. Regenerate this repo's installed copies (`.claude/skills/bsd-pass/SKILL.md`,
   `.claude/agents/ch-bsd.md`, the compiled `.claude/rmx-instructions.json` and `.prefilter`) the
   way the repo does: the clone's own dev code, in the clone only (`merge-master.sh`'s compile,
   or the dev interpreter's `install-hooks --apply` with a throwaway HOME and `REFMATRIX_ROOT`
   unset). Never by hand. `install-hooks --check` in the clone is clean after it.
4. Tests: extend, don't add. The ones that pin the old text:
   - `tests/fixtures/instruction_units/i1d/ch-bsd-severity-table.txt` holds the old table (with
     GATE). Replace it with File A's table (header line naming this change and the approval).
   - `tests/test_instruction_units.py::test_bsd_pass_is_the_one_home`: the row count (5 table
     lines now, not 6), `_L337_ITEM3` (item 3's phrases are now the r4 ones: "only BULLSHIT holds
     the merge or release", "misleading documentation", "a bug row with an owner", "no further
     round"), and the planted cell (it replaces "survives every test", which is gone: plant a
     change in a cell that exists). Keep F4's sentence check and item 5's cells.
   - `test_rule_sources_point_at_their_skill`: `ch-bsd#severity-levels` must still name
     `bsd-pass` and hold no table row.
   - `tests/test_hooks.py`: `BSD_PASS_FALLBACK` must still match B2; `_LQ_EXEMPT_SECTIONS`'s
     exemption for `severity-levels` (it held an `L213`) is no longer needed if B2 has no L/Q id:
     drop it, and its test must still pass (the role line must not name a project).
   - Any other test the verify run shows pinning the old text (quote its E line before and
     after, standing authority L337).
   Quote each changed expectation's old and new value in your report.
5. **Misleading-docs census (report, plus pointer fixes only).** Under the new `#docs` rule, a
   document that still states the old severity rules now misleads. List every place in
   `.claude/agents/*.local.md`, `.claude/skills/`, `src/refmatrix/templates/`,
   `workflow/ORCHESTRATION.md`, `CLAUDE.md` and `.claude/rules/` that restates ch-bsd's levels
   or escalation: GATE as a level a pass can give, "SKETCHY → BULLSHIT if seen 3+ times", "one
   pass per large change", a mutation that survives as a hold. Fix only the lines that restate
   the severity table or the escalation rules, by turning them into a pointer at `bsd-pass`
   (`#severity`, `#repeats`, `#patterns`, `#docs`). List everything else, with a one-line
   proposed fix each, for the lead. Do not edit `CLAUDE.md`, `workflow/bullshit/OPEN.md` or
   `scripts/bsd-tally.py`: old GATE rows stay valid there.

{#build-body}

## Rules and report {#rules}

- **Orient first:** `rmx memory recall "bsd-pass severity table"` via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master memory recall …`, a context lookup
  on `bsd-pass` and `ch-bsd.md`, and a bug-registry search for `bsd-pass` / `severity` (by
  mechanism, `rmx grep`). Name what you found in the report.
- Read-only against every live store; lookups via `scripts/rmx-master` read verbs only; never
  export `REFMATRIX_ROOT`; never search the filesystem from `/`.
- Tests on a lane slot on committed shas: `scripts/lane-mini.sh` first (group A slots), at most
  2 runs, never slot 7. Verify set: `tests/test_instruction_units.py`,
  `tests/test_instruction_dispatch.py`, `tests/test_hooks.py`, `tests/test_hooks_reproducible.py`,
  `tests/test_repo_hooks_in_sync.py`, `tests/test_bsd_findings_ledger.py`, every other test file
  that names `bsd-pass` or `ch-bsd.md`, and the nine repo guards (the `lane-verify` skill lists
  them). `./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON` set: 0 errors, 0 warnings.
- When your lane run is in the background, read its log yourself after its expected duration;
  do not idle on a notification.
- Report as text by SendMessage to `team-lead`: head sha, verify tallies with log names, the
  changed expectations (old → new), the census list, open items. Box: 60 minutes; report when
  done or as soon as you are blocked.

{#rules-body}
