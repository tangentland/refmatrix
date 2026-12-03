---
gmd: "0.1"
id: agent-brief-tldr-fix
title: "Brief: tldr-fix (ch-builder, Sonnet): llm-tldr's module-alias call fix, upstream branch and local patch script (POP row 1r)"
tags: [agent-brief, change, tldr, call-graph]
metadata:
  node_type: brief
  created: 2026-12-03
---

# tldr-fix: carry the tldr alias fix {#root}

rel: implements -> [[plan-of-plans#queue]]

You are tldr-fix, `ch-builder`, on a **change** (POP row 1r; L461, L463): one agent, no red run.
Your summary declares `kind: change`. {#lead}

- **The defect (bug-526):** llm-tldr 1.5.2 `tldr/cross_file_calls.py` `_build_python_call_graph`
  puts `import pkg.mod as m` in `module_imports` but `from pkg import mod as m` in `import_map`;
  its `attr` branch (`m.func()`) checks only `module_imports`, so those calls get no edge. The fix
  the lead measured is an `elif obj in import_map:` branch: `_pkg, name = import_map[obj]`, key
  `(name, method)` in `func_index`, then `graph.add_edge(...)`. Measured on copies: +1,092 edges,
  0 lost. Read bug-526 in `workflow/bug_registry.md`.
- **Part 1, upstream (nothing pushed):** `gh repo clone parcadei/llm-tldr
  /Volumes/littlebig/llm-tldr-alias-fix`; branch `fix-from-import-module-alias-calls` off `main`.
  Check `main` still has the defect at that site (it may differ from 1.5.2). Apply the fix in the
  project's style; add a test in its suite: a temp project with `from pkg import mod as m` +
  `m.f()` (and `from pkg import mod` + `mod.f()`) yields the edge, and fails without the fix (run
  it both ways). Set up its test deps in a venv inside that clone (PyPI is fine); run that test
  file. Commit. Write `PR.md` there: title, what breaks, the fix, the test, the measured effect on
  a generic 119-file Python package (no refmatrix internals, no names, no paths).
- **Part 2, refmatrix:** `scripts/patch-tldr.py`: `--check` (exit 0 patched, 1 not patched, 2
  the anchor block not found: the code moved) and `--apply` (backs the file up beside itself as
  `cross_file_calls.py.orig-<tldr version>`, applies, removes that package's `__pycache__`, then
  verifies on a fixture project under a short `mkdtemp()` root by running the installed `tldr
  warm` and reading the edge). Finds the file through `--tldr-python` (default the interpreter
  behind `REFMATRIX_TLDR_BIN` or `tldr` on PATH). Idempotent. A test,
  `tests/test_patch_tldr.py`, drives the script's CLI on a fake package dir holding the anchor
  block (unpatched, patched, moved), with no tldr install needed.
- **Never** edit `~/claude_tools/tldr-venv` or any installed tldr (the lead applies it); never
  push; never open a PR.
- **Run:** your test at your committed sha on a lane (`scripts/lane-local.sh` or
  `scripts/lane-mini.sh`), in the foreground (Bash timeout 600000), once.
- **Where:** clone `/Volumes/littlebig/refmatrix-tldr-fix`, branch `tldr-fix`, base master (the
  dispatch names the sha); lane group B.
- **Artifact:** commits on both branches; `workflow/implementation_summaries/tldr-fix.md`
  (`kind: change`, both shas, the upstream test run both ways, your lane tally). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`. Caller lists from `rg -n` (bug-526).
- **Orient first:** a memory recall on tldr and the external-calls policy; a registry search on
  `graph-consistency` (bug-526, bug-529); name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=300 commits=10 lane_runs=3 active_min=120

## Amendments {#amendments}
