---
gmd: "0.1"
id: 2026-12-07-pattern-template-edit-uncompiled
title: "PATTERN: an instruction-unit edit committed without compiling the units (3 sightings)"
tags: [ch-bsd, pattern, generated-config, instruction-units, inject-cap, templates]
metadata:
  node_type: pattern
  created: 2026-12-07
---

# A unit edit committed uncompiled {#root}

A skill section that feeds an inject unit (`from: <skill>#<anchor>`), or any other unit text, is
edited and committed with no compile of the units. The compiler's size limits (ADR-0007
`#contract`: an inject's checklist at most 2,000 B) are checked only by `rmx install-hooks`, and
the deployed `rmx` compiles its own packaged templates, never the dev tree's. The edit passes
the GMD lint and the commit checks; the next `install-hooks --apply` or `--check` in a project
that has the edit refuses everything ("nothing was written"), and the release's fleet hook step
writes nothing. {#mechanism}

Sightings: `e5940bfd` (2026-12-02, release-deploy `#checklist-deploy` 2,256 B, a local skill;
fixed `b0fa709b`; memory `reference_skill_section_feeds_an_inject_cap`), `933bfa91`
(2026-12-07, bsd-pass 4.1.0 `#checklist-lead` 2,019 B, a packaged template; bsd-0931 B1) and
`469d8ae1` (2026-12-07, brief 2.2.0 `#checklist` 2,108 B, chg-limits; bug-646, found by the lead
while fixing B1). {#sightings}

rel: evidence-for -> [[bsd-0931-933bfa91#b1]]

**Class fix (task red-0931 / green-0931, before 0.93.1; CLASS-FIX row 0931-CF1 in OPEN.md):** a project
check unit on commit and merge that, when the commit touches `src/refmatrix/templates/**` or
`.claude/{skills,triggers,checks,rules,agents}/**`, compiles both layers of the dev tree's units
under its own `src/` (`instructions.compile_layers(load_layers('.'))`, about 0.2 s) and fails
naming each refusal; with a planted must-fail fixture (a checklist one byte over its cap). {#class-fix}
