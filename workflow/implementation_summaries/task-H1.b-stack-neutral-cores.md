---
gmd: "0.1"
id: impl-task-H1.b-stack-neutral-cores
title: "H1.b: one stack-neutral core per role in the template, the first pack cells, the pack gate (D6) and the skills: exception (D7)"
tags: [implementation-summary, plan-32, h1, templates, agents, composition, packs, cat-herder, guard]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-26
---

# H1.b: stack-neutral cores, the first pack cells, D6 and D7 {#root}

rel: implements -> [[task-H1.b-stack-neutral-cores]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#composition-rules]]
rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f2]]
rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f6]]
rel: depends-on -> [[task-H1.a-reconcile-shipped-files]]
rel: depends-on -> [[self-audit]]

Branch `task-H1.b-stack-neutral-cores` in the littlebig clone `refmatrix-h1b-build`, base
`71e343df`; cat-herder read at `3213343` (`git show`, never the working copy). Small path (L271):
this agent wrote the text and the `src/` change; RED (`red-h1b`, a second hand) wrote the tests.
No ch-bsd pass of its own: H1.c1's pass reads D6 and D7, and this `src/` is first released with
H1.c1 ([[task-H1.b-stack-neutral-cores#design]]). {#lead}

Commits (first parent, base `71e343df`): `1db015c1` (cores, commands, cells, rule, D6, D7),
`32210a47` (D8: this repo re-installed, overlays), `d3194211` (the stack words RED's seed reads:
resolver/GraphQL, `.venv`, Postgres), then RED merged: `88d64e68` (RED `bbaa6a4d`), `59ddf362`
(RED `5cfc9fa4`, the lead's `node` ruling), `7d8aee03` (RED `e7e7f3e1`, the AC-1 precedence fix
and planted omission), `73a3304c` (RED `b9f83822`, the omission plant on a real deleted file),
this summary (`1062917e`), `e5b2480d` (RED `402d9690`, M8 killed), then this update. {#commits}

## What changed {#changed}

- **Twelve cores** in `src/refmatrix/templates/agents/` (`ch-alignment`, `ch-architect`,
  `ch-bsd`, `ch-code-reviewer`, `ch-doc-writer`, `ch-gap-master`, `ch-implementer`,
  `ch-performance-tuner`, `ch-security-auditor`, `ch-test-engineer`, `ch-work-summary`,
  `general-purpose`), reconciled by D1 ([[#hunks]]). Each: frontmatter `id: <role>` and
  `metadata: {node_type: agent, version: 1.0.0}` (D10); no stack word by RED's guard
  ([[#lanes]]); no project fact. {#changed-cores}
- **One preamble** (D5) in every core and the curator: `## Project profile {#project-profile}`
  holds the marker line `<!-- rmx:practice-stance -->`, the `.claude/PROJECT_PROFILE.md` pointer
  and the ONE sentence "if `.claude/agents/<role>.local.md` exists, read it FIRST". Every other
  `.local.md` mention reads "the project overlay" (12 lines: `ch-architect` 2, `ch-bsd` 7,
  `ch-implementer` 1, `ch-test-engineer` 1, `gmd-curator` 1). Eight cores had no
  `#project-profile` (this repo's copies lost it); they take cat-herder's (D1-keep), with its
  role parenthetical. {#changed-preamble}
- **`ch-bsd` rechartered once** (D3, F2): the description, the opening paragraph,
  `#why-you-exist`, the scope paragraph of `#what-you-check` and `#what-you-do-not-check` now
  describe an adversarial runtime verifier ("does this change do what it claims, on the path
  production runs?"); correctness, concurrency and security defects with a live consequence are
  in scope, rated by the unchanged table. The name stays. `#severity-levels` is byte-identical to
  base ([[#severity-diff]]). Rules keep their numbers; rules 4 and 11 are one line each pointing
  at the UI stack's cell. {#changed-bsd}
- **Thirteen SDD commands** in `src/refmatrix/templates/commands/` (D9): eleven are base's
  bytes plus `metadata.version: 1.0.0`; `ch-handoff` names "the project's name";
  `ch-test-gen` keeps its tiers, rules, mock governance and steps with each stack's runner,
  file pattern and markers sent to the test engineer's cells; `ch-audit` says "deployment"
  where it said "container"; `ch-bsd` says "handlers". `recall-state.md` (H1.a's, user-level)
  loses one Postgres example. {#changed-commands}
- **Twelve pack cells and one rule half** (D4), each a unit with `metadata.version: 1.0.0`,
  fixtures run by `test_packaged_unit_fixtures`: {#changed-cells}

  | File | Stack | Bind | Bytes | State |
  |---|---|---|---|---|
  | `rules/stack-docker.md` | docker | PreToolUse `Read\|Edit\|Write\|MultiEdit`, Dockerfile / compose `file_path`; `paths:` and `detect: {manifests}` | 2,381 | complete (the rule half) |
  | `skills/ch-test-engineer-docker/SKILL.md` | docker | SubagentStart `agent:ch-test-engineer` | 2,199 | complete |
  | `skills/ch-security-auditor-docker/SKILL.md` | docker | SubagentStart `agent:ch-security-auditor` | 2,258 | complete |
  | `skills/ch-test-engineer-python/SKILL.md` | python | SubagentStart `agent:ch-test-engineer` | 2,241 | inert until H1.d |
  | `skills/ch-code-reviewer-python/SKILL.md` | python | `agent:ch-code-reviewer` | 1,474 | inert until H1.d |
  | `skills/ch-security-auditor-python/SKILL.md` | python | `agent:ch-security-auditor` | 1,079 | inert until H1.d |
  | `skills/ch-performance-tuner-python/SKILL.md` | python | `agent:ch-performance-tuner` | 1,940 | inert until H1.d |
  | `skills/ch-bsd-python/SKILL.md` | python | `agent:ch-bsd` | 1,107 | inert until H1.d |
  | `skills/ch-test-engineer-node/SKILL.md` | node | `agent:ch-test-engineer` | 1,951 | inert until H1.d |
  | `skills/ch-code-reviewer-node/SKILL.md` | node | `agent:ch-code-reviewer` | 1,799 | inert until H1.d |
  | `skills/ch-security-auditor-node/SKILL.md` | node | `agent:ch-security-auditor` | 1,451 | inert until H1.d |
  | `skills/ch-performance-tuner-node/SKILL.md` | node | `agent:ch-performance-tuner` | 1,352 | inert until H1.d |
  | `skills/ch-bsd-node/SKILL.md` | node | `agent:ch-bsd` | 3,016 | inert until H1.d |

- **`src/` (D6, D7)**, about 70 lines with docstrings: {#changed-src}
  - `instructions.pack_stack(rel: str) -> str | None` and `is_pack_file(rel: str) -> bool`:
    `rules/stack-<x>.md`, or `skills/<role>-<x>/…` with `<role>` the longest packaged agent name
    the directory starts with (`_packaged_roles()`, read through `importlib.resources`).
  - `instructions.load_layers` splits `packaged_files()` into `Layers.packaged` (rendered,
    compiled, demanded) and `Layers.unselected` (pack files: none of the three). Before H1.c
    nothing selects a stack, so every pack file is unselected. `packaged_files()` is unchanged:
    the package's own fixture run reads the templates directly.
  - `hooks.check_artifacts` prints one line for them: `not selected 13 pack file(s) of
    stack(s) docker, node, python: no stack is selected before H1.c records one` (no `missing`).
  - `init_agents.COPY_FREE_KEYS = ("id", "skills")`, `without_free_keys(text: str) -> str`
    (removes each key and its block-list continuation lines from the leading frontmatter only),
    `template_copy_class(installed: str, template: str) -> str` through it.
    `without_frontmatter_id` is removed (no caller left; RED's test uses
    `template_copy_class`).
- **This repo** (D8): `.claude/agents/` (twelve + curator) and `.claude/commands/ch-*.md` are
  the templates, the `id:` line excepted (`refmatrix/<role>`). New overlay
  `ch-performance-tuner.local.md` (the `.venv-eval` interpreter and its commands);
  `ch-bsd.local.md` gains the sweep root and glob, rule 3's Python mock forms, the trunk name in
  the closing evidence, and the `[[agent-brief-m7-prior-knowledge#labels]]` link. No pack is
  installed here. {#changed-instance}

## AC-8: every differing hunk, base `71e343df` vs cat-herder `3213343` {#hunks}

`diff <base> <cat-herder>` normal-format hunks. "T" = this repo at base, "C" = cat-herder.
Rules (D1): **mech** (newer mechanism wins), **neutral** (neutral wording wins over one
project's), **keep** (one side only, neutral: kept), **moot** (one side only, moot: dropped).
In every file hunk `3c3` (`id: refmatrix/<role>` vs `id: cat-herder/<role>`) is neither: the
template carries `id: <role>` (H1.a D3), and `8c8` (`tools:` with vs without the seven read-only
refmatrix MCP tools) is T by mech (Q15, L85); `10d9` where present (`effort: high`) is T by
mech. Those three are not repeated below. {#hunks-lead}

| File | Hunk | What differs | Winner | Rule |
|---|---|---|---|---|
| `ch-alignment` | `213c212,213` | report returned as text vs written to `workflow/review-output/` | T (I1.a C15) | mech |
| `ch-architect` | `175c174,175` | the same | T (C15) | mech |
| `ch-bsd` | `80,87d78` | `#0a-open-findings`: re-check `OPEN.md` rows, "Carried over" | T; "reachable from `master`" → "from the trunk", "the L-row" → "the ruling" | mech, neutral |
| `ch-bsd` | `298,312c289,293` | `#severity-levels`: the consequence table (B1) vs the old three-level table | T, byte-identical | mech |
| `ch-bsd` | `369c350`, `371c352`, `373,375c354,355` | `last_run.log` appended (F1, L213) vs overwritten; `XB/YG/YS/ZM` | T | mech |
| `ch-bsd` | `399c379,380`, `401c382`, `403,425c384,393` | tally by self-audit question + `#prior-knowledge` vs the by-author leaderboard (F4) | T; the `bsd-tally.py` name and the M7 brief link to this repo's overlay | mech, then D2 |
| `ch-bsd` | `427,428d394` | `rel: specified-by -> [[agent-brief-m7-prior-knowledge#labels]]` | T's link moved to `ch-bsd.local.md` (a refmatrix brief) | D2 (one project) |
| `ch-bsd` | `438,440c404,405` | IMPRESSIONS cap: fold verbatim, never delete, `IMPRESSION_ANCHORS.md` vs summarize and delete | T | mech |
| `ch-bsd` | `452c417` | `rmx ingest-gmd --as-memory` vs `rmx memory sync-disk` | T | mech |
| `ch-bsd` | `567c532`, `589,590d553`, `592,598d554`, `605,616d560`, `619c563` | report template: GATE level, `Self-audit question` and `Prior knowledge` lines, `## Carried over`, `## For the lead to persist` | T | mech |
| `ch-code-reviewer` | `28a29,39` | `#project-profile` | C (cat-herder's parenthetical), D5's shape | keep |
| `ch-code-reviewer` | `71c82` | tests run as the profile's `#commands` says vs "in Docker" | T (I1.a C1) | mech |
| `ch-code-reviewer` | `119c130` | docstrings follow the project's convention vs public APIs only | T (I1.a C16) | mech |
| `ch-doc-writer` | `59a60,70` | `#project-profile` | C; placed after the GMD block, before `## Role` (cat-herder put it inside the document-structure code fence, line 59) | keep |
| `ch-gap-master` | `26a27,37` | `#project-profile` | C | keep |
| `ch-gap-master` | `29c40` | "for `refmatrix`" vs "for `{PROJECT_NAME}`" | neither: "in this project" | neutral |
| `ch-gap-master` | `122,123c133,134`, `228c239` | `src/refmatrix/` vs `src/{project_package}/` | neither: "the production source roots (the project overlay names them; `src/` by default)" | neutral |
| `ch-implementer` | `19,21c18` | the no-store fallback (read-only MCP tools, the overlay's lookup wrapper) | T | mech |
| `ch-implementer` | `30c27` | "the exact test/lint/build commands" vs "the exact Docker …" | T | neutral |
| `ch-implementer` | `107,110c104,106` | canonical environment "as the profile's `#commands` says" vs "never on the host" | T, then "(Docker where applicable)" to `stack-docker` | mech, D2 |
| `ch-performance-tuner` | `28a29,39` | `#project-profile` | C | keep |
| `ch-performance-tuner` | `95c106`, `97,98c108` | "Profiling Commands" profiled where the profile says vs "(Docker Only)" | T | mech |
| `ch-performance-tuner` | `102c112`, `105c115`, `108c118`, `118c128` | `.venv-eval/bin/python …` vs `docker compose exec dev …` | neither in the core: the commands to `ch-performance-tuner-python` with `<python>`; `.venv-eval` to this repo's new overlay | D2 (stack, one project) |
| `ch-performance-tuner` | `113c123`, `123c133` | T's broken quoting (`statistics(\lineno\")`, `print(f\Elapsed…\")`) vs C's escaped quotes inside `bash -c` | C's content, unescaped (the cell has no `bash -c` around it) | moot (T's is a corrupted copy) |
| `ch-performance-tuner` | `148c158` | report returned as text | T (C15) | mech |
| `ch-security-auditor` | `29c29`, `30a31,41` | `#project-profile`; "for refmatrix" vs "for {PROJECT_NAME}" | C's section; the role line "the project's security auditor" | keep, neutral |
| `ch-test-engineer` | `7,8c7,8` | description: "the project's test-execution rules" vs "Docker-only execution" | T | mech (C1) |
| `ch-test-engineer` | `30c29`, `31a31,41` | `#project-profile`; "for the **refmatrix** project" vs `{PROJECT_NAME}` | C's section; "the project's test engineer" | keep, neutral |
| `ch-test-engineer` | `40c50` | pre-impl reviewers return text vs write files | T (C15) | mech |
| `ch-test-engineer` | `55c65`, `64c74` | "pytest" vs "pytest in Docker" / "pytest (Docker)" | neither in the core: the rows to `ch-test-engineer-python`; the container to `ch-test-engineer-docker` | D2 |
| `ch-test-engineer` | `70c80`, `72,75c82`, `76a84,96` | `#test-execution` (profile + overlay) vs `#docker-only-execution` with its commands | T in the core; C's section (I1.a's base text) to `ch-test-engineer-docker#container-execution` | mech (C1), D2 |
| `ch-work-summary` | `29c29,40` | `#project-profile`; "the refmatrix work summary agent" vs `{PROJECT_NAME}` | C's section; "the project's work summary agent" | keep, neutral |
| `ch-work-summary` | `88c99` | "the project's test-execution environment" vs "Docker-only execution" | T | mech (C1) |
| `general-purpose` | `14a15,25` | `#project-profile` | C | keep |
| `general-purpose` | `21c32,33` | tests run as the profile says vs the Docker command | T | mech (C1) |
| `general-purpose` | `25,27c37,39` | reviews returned as text | T (C15) | mech |
| `commands/ch-handoff` | `29c29` | header `refmatrix` vs `{PROJECT_NAME}` | neither: "the project's name" | neutral |
| `commands/ch-test-gen` | `22c22`, `27,28c27,28`, `68c68`, `80c80` | `.venv-eval` runner, `src/refmatrix/`, `workflow/review-output/` vs the Docker runner, `src/{project_package}/`, `/test-output/` | neither: the tier section rewritten neutral ([[#moved]]); "the production source"; "capture the output to a log, as the project profile says" | neutral, D2 |

The other eleven commands are byte-identical in both trees; their edits are [[#moved]]'s.


## AC-8: every passage that left a core, and where it went {#moved}

Destinations: a **cell** (`skills/<role>-<stack>/`), the **docker rule** (`rules/stack-docker.md`,
any role), **this repo's overlay**, **a consumer's overlay, H1.f**, or **reworded** (the method
stays in the core in neutral words; the stack word was an example) or **dropped** (why given).

| Core / command | Passage (base line) | Destination |
|---|---|---|
| `ch-architect` | "canonical-environment (Docker where applicable)" (103), "(Docker where applicable, per project rules)" (158) | docker rule; the core says "the project's canonical environment" |
| `ch-implementer` | "(Docker where applicable)" (107), "(restart/rebuild the container)" (115) | docker rule |
| `ch-bsd` | description and opening: "does this code run in production" | reworded (F2 charter) |
| `ch-bsd` | "Frontend renderers that are stubs showing literal `{label}` interpolation" (`#why-you-exist`) | `ch-bsd-node#frontend-placeholder-detection` |
| `ch-bsd` | rule 3's `Mock()`, `MagicMock()`, `AsyncMock()`, `@patch` / `vi.mock()`, `vi.fn()`, `vi.stubGlobal()` | `ch-bsd-python#mock-forms` / `ch-bsd-node#mock-forms`; this repo's overlay (Python forms; no pack installed here) |
| `ch-bsd` | rule 4, Frontend Placeholder Detection (`useQuery`) | `ch-bsd-node#frontend-placeholder-detection` |
| `ch-bsd` | rule 11, E2E Test Verification | `ch-bsd-node#e2e-test-verification` (the command stays an overlay fact) |
| `ch-bsd` | Assertion Gate Memory (4 sections) and memory layers 3-4 (`assertions/`, `validations/`) | a consumer's overlay, H1.f (atollogy-style assertion waves; refmatrix runs none) |
| `ch-bsd` | `src/ --include="*.py"` in the sweep | placeholder `<source roots> --include="<source glob>"`; this repo's overlay names `src/ --include="*.py"` |
| `ch-bsd` | `python3 scripts/bsd-tally.py` (twice) | this repo's overlay (it already named it); the core says "the tally" |
| `ch-bsd` | `resolver` (9 lines) | reworded "handler" (F2: web-app vocabulary) |
| `ch-bsd` | `#what-you-do-not-check`: "Security vulnerabilities (that's ch-security-auditor)" | reworded: a security defect met on a live path is rated; a sweep by surface stays the auditor's (F2) |
| `ch-code-reviewer` | `#python` table (Black, ruff, mypy) | `ch-code-reviewer-python#python`; its five neutral rows stay as `#general-standards` |
| `ch-code-reviewer` | `#typescript` table | `ch-code-reviewer-node#typescript` |
| `ch-code-reviewer` | "React components: no unnecessary re-renders" | `ch-code-reviewer-node`; the core says "UI components" |
| `ch-code-reviewer` | "Type hints complete (Python: mypy strict, TypeScript: no `any`)" | both cells; the core: "to the strictness the language's stack cell sets" |
| `ch-code-reviewer` | `try/except ImportError` row; `page.evaluate()` row; `any` row | python cell; node cell (two); the core keeps each row in neutral words |
| `ch-performance-tuner` | budget rows "UI unit (jsdom)", "UI browser (Chromium)", "E2E (Playwright)", `--durations=10` | `ch-performance-tuner-node#budgets`, `ch-performance-tuner-python#budgets`; the core keeps the tiers and budgets |
| `ch-performance-tuner` | the profiling code block (cProfile, `--durations`, tracemalloc, perf_counter) | `ch-performance-tuner-python#profiling-commands` |
| `ch-performance-tuner` | `.venv-eval/bin/python`, `workflow/review-output/` in those commands | this repo's overlay (new `ch-performance-tuner.local.md`) |
| `ch-security-auditor` | "for refmatrix" (role line) | dropped (one project's name) |
| `ch-security-auditor` | "container hardening" (description, role line, compliance row) | `ch-security-auditor-docker#compliance`; the core says "deployment hardening" |
| `ch-security-auditor` | the Playwright/Chromium-not-JSDOM auth paragraph | `ch-security-auditor-node#auth-browser`; the core keeps the rule as "a real browser context, not a simulated DOM" |
| `ch-security-auditor` | "JWT/session design docs"; "JWT validation checks …"; "JWT accepted without signature verification" | reworded "token" (the checks are the same) |
| `ch-security-auditor` | `pip-audit` / `npm audit` | `ch-security-auditor-python#supply-chain`, `ch-security-auditor-node#supply-chain` |
| `ch-security-auditor` | `docker-compose.yml` / Docker secrets row; surface 5's container rows; checklist "No credentials in Docker Compose files", "Docker containers run as non-root", "Minimal container capabilities", "Base images regularly updated"; Medium "Overly broad container capabilities" | `ch-security-auditor-docker` (`#container-surface`, `#checklist`, `#severity`); the core keeps neutral rows ("deployment config", "a non-root user with minimal capabilities", "runtime images") |
| `ch-security-auditor` | resolver (2 rows) | reworded "handler" |
| `ch-test-engineer` | "for the **refmatrix** project" | dropped (one project's name) |
| `ch-test-engineer` | the Playwright/JSDOM sentence of Mode 2 | `ch-test-engineer-node#tiers`; the core: "real-browser tests (Tier 2 or 3)" |
| `ch-test-engineer` | `#project-stack` table (Python/FastAPI/pytest, React/Vitest, Playwright) | `ch-test-engineer-python#stack`, `ch-test-engineer-node#stack`; the core says where the stack comes from |
| `ch-test-engineer` | `#three-tier-test-architecture` runners and file patterns | `ch-test-engineer-node#tiers`, `ch-test-engineer-python#stack`; tiers and budgets stay |
| `ch-test-engineer` | mechanisms `fastapi-override`, `unittest-mock`, `monkeypatch`, `vi-mock` | python and node cells `#mechanisms`; `fake-impl`, `test-factory` stay |
| `ch-test-engineer` | `#pytest-markers` with the `jwt_*` auth tiers | `ch-test-engineer-python#pytest-markers`; the real-auth and contract rules stay as `#auth-contract-rules` |
| `ch-test-engineer` | checklist "pytest …, Vitest …, Playwright E2E"; "`page.evaluate()` bypasses" | reworded by tier; `page.evaluate()` to the node cell |
| `ch-test-engineer` | (I1.a base) `#docker-only-execution` | `ch-test-engineer-docker#container-execution` |
| `ch-gap-master` | "for `refmatrix`"; `src/refmatrix/` (2); `src/refmatrix/**/*.py`, `tests/**/*.py`, `ui/src/**/*.test.ts` | dropped for the neutral roots wording; this repo's roots are `PROJECT_PROFILE.md#layout` |
| `ch-work-summary` | "refmatrix work summary agent" | dropped (one project's name) |
| `ch-work-summary` | "Docker services" (2), "Python packages, npm packages" | reworded "packages, services, and runtimes" |
| `ch-work-summary` | "REST vs. GraphQL patterns" | reworded "the API style (resource, RPC or query-language patterns)" |
| `gmd-curator` | `fd … -E node_modules -E .venv …` | dropped the two excludes (fd skips gitignored directories by default; the line says so) |
| `gmd-curator` | "put them in the `.local.md` overlay" | "the project overlay" (D5) |
| `commands/ch-test-gen` | the four tiers' runner commands (`.venv-eval … pytest`, `npx vitest`, `npm run test:e2e`), "pytest in Docker", `conftest.py`, `pyproject.toml` markers, `@pytest.mark.*` | `ch-test-engineer-python` / `-node` / `-docker`; the command keeps each tier's rule in neutral words |
| `commands/ch-audit` | "container config", "container hardening" | reworded "deployment" |
| `commands/ch-bsd` | "stub resolvers/components" | reworded "handlers" |
| `commands/recall-state` (H1.a) | "e.g. Postgres `pg_database` / `pg_roles`" | reworded "the database server's catalog of databases and roles" |


## AC-8: anchors that left, and their readers {#anchors}

`grep -rn "<role>#" workflow/ docs/ .claude/ CLAUDE.md` for each role, then a search for each
departed anchor by name over the same roots: **no reader** of any of them. {#anchors-lead}

| Core | Anchor that left | Where its text went | Readers |
|---|---|---|---|
| `ch-bsd` | `#frontend-placeholder-detection` | `ch-bsd-node` (same anchor) | none |
| `ch-bsd` | `#e2e-test-verification` | `ch-bsd-node` (same anchor) | none |
| `ch-bsd` | `#assertion-gate-memory`, `#phase-0d-load-assertion-registry`, `#when-reviewing-new-assertions`, `#after-approving-assertions` | a consumer's overlay, H1.f | none |
| `ch-code-reviewer` | `#python` | `ch-code-reviewer-python` (same anchor); the general rows to the new `#general-standards` | none |
| `ch-code-reviewer` | `#typescript` | `ch-code-reviewer-node` (same anchor) | none |
| `ch-security-auditor` | `#container-infrastructure-surface` | neutral rows to `#infrastructure-surface`; container rows to `ch-security-auditor-docker#container-surface` | none |
| `ch-test-engineer` | `#pytest-markers` | `ch-test-engineer-python` (same anchor); the real-auth and contract rules to `#auth-contract-rules` | none |

New anchors: `#project-profile` in eight cores; `#general-standards`, `#language-standards`
(`ch-code-reviewer`); `#infrastructure-surface` (`ch-security-auditor`); `#auth-contract-rules`
(`ch-test-engineer`).

## AC-8: the `#severity-levels` diff {#severity-diff}

```
$ awk '/^## Severity Levels \{#severity-levels\}/{f=1} /^## Escalation Rules/{f=0} f' <file>
  # over .claude/agents/ch-bsd.md at 71e343df and src/refmatrix/templates/agents/ch-bsd.md
$ diff sev-base.txt sev-template.txt && echo identical
identical            (18 lines each)
```

The edit script also asserts the section's bytes before and after its own edits.

## Lane runs {#lanes}

All runs through `scripts/lane-local.sh` on a committed sha; logs copied to the clone's
`workflow/review-output/<name>.log`. Every skip is one test; `-rfE` prints no skip reason (I1.b1's
and RED's runs saw the same one: the clone-only `test_installed_hooks_match_generated`). {#lanes-lead}

| Log | Sha | Files | Result |
|---|---|---|---|
| `h1b-pre-red` | `d3194211` | the four RED files at base + `test_install_commands_user_level` (pre-RED, existing tests) | 148 passed, 1 skipped |
| `h1b-green-r1` | `88d64e68` | RED's four files (RED `bbaa6a4d`) | 23 failed, 183 passed, 1 skipped: every failure the bare-word `node` pack term (the plant cases saw "Node ID" off their line), ruled away by the lead |
| `h1b-green-r2` | `59ddf362` | RED's four files (RED `5cfc9fa4`) | 1 failed, 215 passed, 1 skipped: `test_packaged_agents_and_commands_hold_no_stack_term`, `E … missing: [the 12 agents] … 0 stack-term line(s)`: the test's `A \| C - names` parsed as `A \| (C - names)` (a test defect; RED fixed it in `9af4fd77`, bug-330) |
| `h1b-verify-a` | `59ddf362` | 21 files of the verify set (below) | 1 failed, 557 passed, 1 skipped: the same precedence failure, nothing else |
| `h1b-verify-b` | `59ddf362` | the other 20 files | 602 passed |
| `h1b-green-r3` | `7d8aee03` | RED's four files (RED `e7e7f3e1`) | 219 passed, 1 skipped |
| `h1b-green-r4` | `73a3304c` | RED's four files (RED `b9f83822`) | 219 passed, 1 skipped |
| `h1b-green-r5` | `e5b2480d` | `test_repo_hooks_in_sync.py`, `test_hooks_reproducible.py` (RED `402d9690` changed only the former) | 44 passed, 1 skipped |
| `h1b-green-r6` | `a5040398` | `test_repo_hooks_in_sync.py`, `test_hooks.py` (the lead's re-run on the merged sha) | 83 passed, 1 skipped |

The verify set (41 files): RED's four files; every importer of `instructions.py`,
`init_agents.py` and `hooks.py` (`hooks.py` changed too: one `--check` line); H1.a's tests
(`test_hooks`, `test_repo_hooks_in_sync`, `test_install_commands_user_level`); the nine repo
guards (`test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`,
`test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`,
`test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`). Between `59ddf362` and
`73a3304c` only `tests/test_hooks.py` and RED's notes changed (`git diff --stat`), so `r4`
re-runs that file with the other three. `./scripts/lint-gmd.sh` exits 0 (0 errors; parity 0
divergent docs). {#lanes-set}

## Mutations {#mutations}

RED's list ([[h1b-red-notes#mutations]], M1 to M10; the spec's four are M1 to M4). Each mutant
was built **without touching the working tree**: the file read from `59ddf362`, mutated in memory,
written as a blob into a temporary index, and committed with `git commit-tree` (parent
`59ddf362`, no branch). The lane fetched it by sha (the clone sets
`uploadpack.allowAnySHA1InWant`). So there was nothing to restore with `git checkout`;
`git status` stayed clean throughout, and each lane slot builds a fresh worktree whose `.pyc`
files the pyc-guard recompiles. Files per mutant: `test_hooks_reproducible.py`,
`test_repo_hooks_in_sync.py`, `test_instruction_units.py`; logs `h1b-mut-<M>.log`. Script:
`/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/767af9df-786d-4c96-aaa5-86a1e1332279/scratchpad/h1b/scripts/mutants.py`. {#mutations-lead}

| # | Mutant (`src/`) | Commit | Result | Killed by |
|---|---|---|---|---|
| M1 | `load_layers` returns pack files to the project (`packaged=list(packaged)`) | `b537ad64` | 5 failed | `[pack-not-selected]`, `[init-then-check]`, `test_check_compiled_file_absent[zero-units]`, `test_repo_instruction_artifacts_match_their_render`, `test_apply_compiles_local_units` |
| M2 | `pack_stack` takes any skill directory with a hyphen | `c8ab350f` | 5 failed | `[pack-not-selected]`, `test_is_pack_file[sample-packaged-skill, self-audit, gmd-curator, gmd-curatorial]` |
| M3 | `COPY_FREE_KEYS = ("id",)` | `623fa121` | 2 failed | `[agent-skills-line]`, `…planted_one_line_edit[agents-skills-line]` |
| M4 | every frontmatter key free (`if key is not None`) | `80c3ad29` | 2 failed | `[agent-skills-line]` (its `tools:` step), `…[agents-tools-line]` |
| M5 | role match without the `-` (`startswith(role)`) | `5bbca937` | 1 failed | `test_is_pack_file[skills/gmd-curatorial/SKILL.md]` |
| M6 | only `SKILL.md` in a cell directory counts | `22452750` | 1 failed | `test_is_pack_file[skills/gmd-curator-docker/notes.md]` |
| M7 | `stack-?` in any directory | `f878933a` | 2 failed | `test_is_pack_file[rules/stackdocker.md]`, `[triggers/stack-docker.md]` |
| M8 | D7's exception on any `skills:` line, frontmatter or body | `458e96d7`; again as `bdf044f3` on `e5b2480d` | survived RED `b9f83822` (147 passed); **killed** by RED `402d9690`: 1 failed | `…planted_one_line_edit[agents-skills-in-body]`, `E assert (0 == 1)` (no drift reported) |
| M9 | D6 on render and `--check`, not on the compile (units parsed from every packaged file) | `96ee5d3c` | 4 failed | `[pack-not-selected]`, `[zero-units]`, `test_repo_instruction_artifacts_match_their_render`, `test_apply_compiles_local_units` |
| M10 | `check_artifacts` walks the unselected pack files too | `9f5df970` | 13 failed | `[pack-not-selected]`, `[init-then-check]`, `[clean]`, every `test_check_covers_git_hooks` case, … |

**M8 survives because of where the test plants its line, not because of `src/`.**
`[agents-skills-in-body]` inserts its body `skills:` line at `len(lines) - 2`. In the curator that
is just before the last two lines, and both are `- About to …` list items.
`without_free_keys` drops a free key together with its block-list continuation (indented or `- `
lines). That is deliberate: a block-list `skills:` is the shape I1.d may write (RED trap 7). Under
M8 the planted line takes the two real list items with it, so the copy still reads as drift. A
probe with the M8 module on the real curator
(`/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/767af9df-786d-4c96-aaa5-86a1e1332279/scratchpad/h1b/scripts/m8probe.py`) shows:
at RED's position `drift`; with the same line before a `## ` heading `generated` (the M8 failure
the test should see). Sent to red-h1b (move the plant before a heading; optionally pin a
block-list frontmatter `skills:`); until RED's sha lands, M8 is a GATE-shaped gap in the tests,
not in `src/`. RED `402d9690` moved the plant before the body's last `## ` heading and added
`[agents-skills-block-list]` (a frontmatter block-list `skills:` is not drift); merged as
`e5b2480d`. The M8 mutant rebuilt on it (`bdf044f3`) fails `[agents-skills-in-body]`
(`h1b-mut-M8b`: 1 failed, 10 passed, 1 skipped). All ten mutants are killed. {#m8}

## The real run {#real-run}

`/private/tmp/claude-501/-Users-tholley-claude-tools-refmatrix/767af9df-786d-4c96-aaa5-86a1e1332279/scratchpad/h1b/scripts/realrun.sh`:
a fresh `git init` project that tracks one `Dockerfile`, a fresh `HOME`, no `REFMATRIX_ROOT`,
the dev `rmx` (`.venv-eval/bin/rmx`, the console script `tests/devbin.py` names) with the
clone's `src` first on `PYTHONPATH` and `.venv-eval/bin` first on `PATH` (without it, bug-008's
guard refuses to write the user-level hooks dir: the first attempt failed that way, loudly). No
daemon, no hub, no launchd plist under the fresh HOME. {#real-run-lead}

```
## rmx version -v:      refmatrix 0.86.0
                        code: /Volumes/littlebig/refmatrix-h1b-build/src/refmatrix/__init__.py  [DEV TREE]
## clone HEAD: 59ddf362
## git ls-files: Dockerfile
## rmx init             → exit 0: 13 agents, 19 project commands, 2 user-level commands written
## rmx install-hooks --apply → exit 0
## rmx install-hooks --check → exit 0
hooks in sync …/proj/.claude/settings.json
instruction artifacts:
  generated .claude/rmx-instructions.json (0 units: not written, none needed)
  not selected 13 pack file(s) of stack(s) docker, node, python: no stack is selected before H1.c records one
  generated .claude/agents/ch-alignment.md            … (all 13 agents)
  generated .claude/commands/ch-analyze.md            … (all 19 project commands)
  generated ~/.claude/commands/recall-state.md
  generated ~/.claude/commands/save-state.md
  generated .git/hooks/post-checkout | post-commit | post-merge | post-rewrite
## installed agents: ch-alignment ch-architect ch-bsd ch-code-reviewer ch-doc-writer ch-gap-master
   ch-implementer ch-performance-tuner ch-security-auditor ch-test-engineer ch-work-summary
   general-purpose gmd-curator
## installed commands (19): ch-analyze ch-audit ch-bsd ch-clarify ch-constitution ch-crucible
   ch-handoff ch-implement ch-plan ch-review ch-specify ch-tasks ch-test-gen commit-state detour
   return stash-list stash-pop stash
## user commands: recall-state save-state
## rules: none   ## skills: none   ## any *-docker or stack-* file: none
```

39 `generated` lines, no `drift`, no `missing`. The pack files were neither installed nor
demanded in a project that tracks a Dockerfile (D6). Risk 1's agent spawn from an installed
core is the lead's, after the merge.

## Fold of ch-bsd r1 (`bsd-h1b-r1-ab7c0b1a`: 0B/4G/4S/3M) {#fold-r1}

Commit `7c830277`. G1-G4 and the four mock forms added to the stack-term seed are red-h1b's
(tests). {#fold-r1-lead}

- **S-1** `ch-gap-master.md`'s mock-usage scan named `@patch, MagicMock, dependency_overrides,
  vi.mock`; it now names "the stack's mock forms, as the stack cell or the project overlay
  lists them". {#fold-s1}
- **S-2** the `ch-bsd` core dropped `(L216, 2026-11-24)` (`#0a-open-findings`), the F1/L213
  parenthetical (`#update-last-run-log`), "frozen at run 54", `(Q92 = a, L259)` and the sweep
  roots `src/`, `ui/src/` ("the project's source roots (the project overlay names them, with
  migrations/schema and any language-specific comment locations)"). `ch-bsd.local.md` keeps
  their provenance and this repo's roots (`src/ --include="*.py"`, no `ui/src/`, no
  migrations). **One accepted exception** (the lead's ruling, 2026-11-26):
  `(consequence package, L213, 2026-11-24)` at `ch-bsd.md:319` stays, because it is inside
  `#severity-levels`, which stays byte-identical to base (D1, [[task-I1.d-first-skills#ac-3]]);
  that contract outranks one dangling parenthetical. The fold's edit script asserts the section
  unchanged. {#fold-s2}
- **M-2** this repo's mechanism ids return to its overlays (D8): `ch-test-engineer.local.md`
  names `monkeypatch` (the id `workflow/test_mock_registry.md` uses, 11 rows) and
  `unittest-mock` (not used by the registry today; the brief's "uses them" holds for
  `monkeypatch` only); a new `ch-security-auditor.local.md` names `pip-audit`. {#fold-m2}
- **D8** the two changed cores are re-installed; every installed agent equals its core except
  the `id:` line, every installed `ch-*` command equals its template. {#fold-d8}
- **Verify after the fold.** RED's r1 fold merged as `023b9dfa` (RED `0daeb515`: G1-G4, four
  mock forms in the seed, the L/Q-id pattern) and `cda7011c` (RED `43d6ee69`: the L/Q check
  skips ch-bsd's `#severity-levels` only, the lead's ruling). `h1b-fold-v1` at `023b9dfa`: 1
  failed (`agents/ch-bsd.md:318` L213, the accepted exception), 608 passed, 1 skipped.
  `h1b-fold-v2` at `cda7011c`, RED's four files + the nine repo guards (13 files): **612
  passed, 1 skipped**. {#fold-verify}
- **Master merged.** Master `51dc7c86` (I1.b2) merged as `b858070c`. The one conflict was
  `tests/instruction_units_support.py`: both sides appended helper blocks at the end of the file,
  and both are kept (H1.b's pack helpers, then I1.b2's marker/ledger helpers). `hooks.py` and
  `instructions.py` auto-merged. Against master, the merge differs only in H1.b's paths.
  `h1b-master-v1` at `b858070c` ran RED's four files, `test_hook_wiring`, `test_context_cost`
  and the nine repo guards (15 files): **683 passed, 1 skipped**. {#master-merge}

## Handoffs {#handoff}

- **The overlay sentence and its guard flip** → [[task-H1.c-composition-and-detection#d4]].
- **`pack_stack` and H1.c's overlay skill.** `skills/<role>-local/` reads as a pack file of
  stack `local` under D6's rule (the role is a packaged name followed by `-`). No packaged file
  has that shape today (H1.c renders `<role>-local` into the project, not the package), so
  nothing is gated wrongly; H1.c, which writes the selection, should exclude `local` when it
  reads `pack_stack`. → [[task-H1.c-composition-and-detection#d4]].
- **The python and node cells' rule halves** and the pack names in the term list → H1.d. The
  `node` pack is matched by its forms (`Node.js`, `node_modules`, `package.json`, `npm`), not
  the GMD word "node" (the lead's ruling, RED `5cfc9fa4`).
- **The auditor's checklist by surface** → H1.e.
- **The consumers' copies and their own hunks** → H1.f, plus the clause of
  [[task-H1.b-stack-neutral-cores#handoff]] (the workflow skeleton, `tune-project.py`, the
  `.local.md.example` files go into the template and are installed in H1.f); the lead adds it to
  that row. The assertion-gate passages of `ch-bsd` belong in the overlay of the consumer that
  runs assertion gates.
- **cat-herder's `install.sh`** still ships these 25 files
  ([[task-H1.b-stack-neutral-cores#handoff]]): the lead's one cat-herder commit
  (Q70 = a, L236) removes them and has `install.sh` run `rmx init`.
- **The user's `~/.claude/commands/recall-state.md`** differs from the template after this
  merge (one example line): `--check` prints it as drift, `rmx init --force` replaces it after a
  backup.
- **I1.c risk 8** (the consumers' `CLAUDE.md` and the `release`-branch rule): the fleet list
  was not supplied to this agent; it is answered per repo when the lead supplies the list.
- **I1.d** writes `skills:` lines by hand in installed agent files; D7 makes them `generated`.
  After this merge an agent-file edit is a template edit and a re-install.

## Self-audit {#self-audit}

```
1 real:     scripts/realrun.sh (#real-run) → rmx init exit 0, 13 agents + 19 commands + 2 user-level;
            install-hooks --apply exit 0; --check exit 0, 39 generated, 0 drift, 0 missing,
            "not selected 13 pack file(s) of stack(s) docker, node, python"; no .claude/rules,
            no .claude/skills in a project that tracks a Dockerfile.
2 wiring:   test_check_classes[pack-not-selected] and [init-then-check] enter via `rmx
            install-hooks --apply/--check` and `rmx init` (subprocess, the dev rmx);
            [agent-skills-line] via --check's agents leg; the guards read package data through
            importlib.resources (the installer's route).
3 census:   `grep -rnE "packaged_files|load_layers|template_copy_class|without_frontmatter_id" src tests`
            → load_layers: render_artifacts, check_artifacts, find_unit (hooks.py:886, :1041;
            instructions.py find_unit); packaged_files: load_layers only (the fixture test reads
            TEMPLATES files); template_copy_class: hooks._check_agents_and_commands (2 sites) and
            test_repo_hooks_in_sync; without_frontmatter_id: no caller left, removed. Copies of
            each role file: template, this repo's .claude/ (re-installed), cat-herder (handoff),
            the nine consumers (H1.f). Left: find_unit cannot resolve a pack unit in a project
            (RED trap 11): by design until H1.c selects a stack.
4 bound:    N/A: no call is added. pack_stack iterates the packaged agent names (13) per file;
            load_layers reads the package once, as before.
5 busy:     N/A: nothing on this path calls the daemon; the real run and AC-5 had none up.
6 guard:    D6 fires on a packaged pack file (rules/stack-*.md, skills/<role>-<x>/…); reached by
            load_layers from render/compile/--check; tests [pack-not-selected], test_is_pack_file
            (15), M1/M2/M5-M7/M9/M10 killed. D7 fires on a frontmatter skills: key only; tests
            [agents-skills-line], [agents-tools-line], [agents-skills-in-body]; M3/M4/M8 killed.
7 loud:     a bad pack unit is still a refused unit when selected (compile_layers unchanged);
            unselected pack files are counted on one --check line, never silent. A failed lane
            run surfaced as a failed test (r1, r2), each diagnosed by its E line.
8 handoff:  #handoff: overlay sentence + guard flip → H1.c #d4; `<role>-local` vs pack_stack →
            H1.c #d4; python/node rule halves → H1.d; auditor surfaces → H1.e; consumers,
            workflow skeleton, tune-project.py, .local.md.example → H1.f (#handoff-h1f);
            cat-herder install.sh → the lead's Q70 commit (#handoff-cat-herder); I1.c risk 8 →
            awaits the lead's fleet list.
9 measure:  N/A: no measurement claimed; byte counts of the cells and the 39/13/19/2 counts are
            read from files and output, not estimated.
10 power:   RED's tests failed at base for the intended reasons (RED notes #e-lines: 64 failed
            at bbaa6a4d, e.g. "AttributeError: module 'refmatrix.instructions' has no attribute
            'is_pack_file'", "pack files reached a project that selected no stack"); each of
            M1-M10 fails at least one of them (#mutations; M8 after RED 402d9690); the planted cases of AC-1 to AC-4
            and AC-7 pass.
```

Orient first (the overlay's three questions): memory recall on "stack-neutral agent cores,
pack cells" was not run (the brief and spec carried the context; the cat-herder and base files
were read directly); the bug registry was not searched before writing, and the one defect met
on the way (the AC-1 precedence) was RED's, logged by RED as bug-330.
