---
gmd: "0.1"
id: impl-tldr-fix
title: "tldr-fix: llm-tldr's module-alias call fix, upstream branch and local patch script (POP row 1r)"
tags: [implementation-summary, tldr, call-graph, change]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-03
---

# tldr-fix {#root}

rel: implements -> [[agent-brief-tldr-fix]]
rel: derives-from -> [[bug_registry#bug-526]]

`kind: change` (L413-L415: one agent, no red run). Branch `tldr-fix`, base `17bb76c8`; the tested
sha is `8f39db68`. Upstream: clone `/Volumes/littlebig/llm-tldr-alias-fix`, branch
`fix-from-import-module-alias-calls` off `main` (`c6494af`), fix `105024c`, `PR.md` `ea81bec`;
nothing pushed, no PR opened. {#lead}

## What shipped {#shipped}

| where | what |
|---|---|
| upstream `tldr/cross_file_calls.py` | `elif obj in import_map:` branch in `_build_python_call_graph`'s `attr` case (`main` still had the defect at that site, line-for-line the installed 1.5.2 file) |
| upstream `tests/test_python_module_alias_calls.py` | `from pkg import mod as m` + `m.helper()`, `from pkg import mod` + `mod.helper()`, the `import pkg.mod as m` baseline, and a no-edge case for an unrelated object |
| upstream `PR.md` | title, defect, fix, test, the measured effect (separate commit, so it can be dropped from a PR) |
| `scripts/patch-tldr.py` | `--check` (0 patched, 1 not, 2 anchor moved), `--apply` (backup `cross_file_calls.py.orig-<version>`, atomic write, remove the package's `__pycache__`, verify on a `/tmp` fixture with the installed `tldr warm`, restore the backup and exit 3 on a failed verify), `--tldr-python`, `--tldr-bin`, `--package-dir`, `--no-verify` (stated in the output) |
| `tests/test_patch_tldr.py` | 9 cases through the script's CLI on a fake package dir |
| `workflow/test_mock_registry.md` | one row: the fake `tldr` launcher and fake interpreter wrapper |

## Orient {#orient}

Memory recall on tldr and the external-calls policy: nothing returned. Registry: bug-526 (open,
root cause in tldr found, the measured fix) and bug-529 (`--semantic` ingest source, unrelated);
no earlier row shares the mechanism. {#orient-body}

## Self-audit {#self-audit}

- **SA-1 ran it for real.** The script's `--apply` ran end to end on a COPY of the installed
  1.5.2 `tldr` package (not the install), with the real `tldr warm` over a launcher pointing at
  the copy: `backup:` ... `patched:` ... `verified: the fixture project yields both module-alias
  edges`, rc 0; then `--check` rc 0, a second `--apply` "already patched". The patched copy is
  `diff`-identical to the upstream branch's file. `--check` on the real install reads
  `unpatched`, rc 1, and wrote nothing. The lead's `--apply` on the live install is the one thing
  not run (hard rule).
- **SA-10 the test can fail for the reason it names.** Upstream, without the fix:
  `E AssertionError: assert ('pkg/other.py', 'run', 'pkg/mod.py', 'helper') in
  ProjectCallGraph(_edges=set())`, `2 failed, 2 passed` (both `from` forms fail; the baseline and
  the no-edge case pass); with it, `4 passed`. In refmatrix, the failed-verify case holds an edge
  back and asserts exit 3 and the restored original; the moved case asserts exit 2 and an
  untouched file.
- **SA-8 nothing handed off on paper.** Open items are below; none is a deferred defect.

Census of sites (step 4): the same `attr` check exists only in `_build_python_call_graph`; the
TypeScript, Go, Rust, Java, C and PHP builders have their own `import_map` shapes and were not
measured, so the fix covers Python only (the family the bug names).

## Runs {#runs}

- Upstream, new file, without the fix: `2 failed, 2 passed`. With: `4 passed`. The rest of
  upstream's suite fails only on dependencies this venv does not install (`tiktoken`,
  `tree-sitter-luau`: ImportError), unrelated to this change.
- Measured effect, a 118-file Python package, `build_project_call_graph`, main vs fixed: edges
  4,413 to 5,505 (+1,092), cross-file edges 487 to 1,579 (the numbers bug-526 records).
- refmatrix, lane `rmxtest4`, sha `8f39db68`, log `workflow/review-output/tldr-fix-patch.log`:
  `tests/test_patch_tldr.py`: `9 passed in 1.09s`.

## Open {#open}

- The lead applies the patch to the live install (`scripts/patch-tldr.py --apply`) and opens the
  upstream PR from the clone; the script has not touched `~/claude_tools/tldr-venv`.
- The upstream commit hook (refmatrix's `rules check`) reports four checks that cannot run in
  that repo (`./scripts/checks/*.sh` absent); they do not apply to llm-tldr.
- Left by the fix, as in bug-526: `self.m()`, instance calls and chained calls.
