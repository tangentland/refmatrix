---
gmd: "0.1"
id: agent-brief-green-0930f
title: "Brief: green-0930f (ch-builder, Sonnet): GREEN for 0930-B3 (bug-597) with S1 (bug-600): curate's writes through the store-less refusal; the guard keyed on the resource"
tags: [agent-brief, green, ch-bsd-finding, memory]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-0930f: GREEN for 0930-B3 with S1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0930f, `ch-builder` in the **GREEN** role for a **major ch-bsd finding** (L525): make red-0930's B3 tests pass, and fold in S1. **Never change a test RED wrote**; a test you think is wrong goes to the lead with its E line and the requirement. You own `verbs.py` (`writes_memory`, `MEMORY_WRITE_ACTIONS`, `refuse_storeless_verb_write`), `cli/removal_cmds.py`, `cli/__init__.py` `_memory_write_root`, `mcp.py` `_resolve_root`, and `tests/test_mcp_parity.py`'s five patches (S1); the other GREENs own the hook and the daemon op. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0930f`, branch `green-0930f`: red-0930's tests with master merged; the dispatch names the sha. `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); at most 2 runs at a time, never slot 7.
- **Read:** `workflow/bullshit/bsd-0930-c4e2b034.md` `#b3`, `#s1`; L516, L519, L525 in `workflow/ledgers/rulings.md`; RED's notes `workflow/implementation_summaries/0930-red-notes.md` (the B3 rows; the exempt table and the lead's ruling on it under its `## Amendments`, or this brief's); bug-584, bug-594 in `workflow/bug_registry.md`; fix-584's summary in `workflow/implementation_summaries/`.
- **Build:** curate's write actions (`forget`, `protect`, `unprotect`, `noise`, `unnoise`) from a store-less dir other than `$HOME` refused with L516's line before any preview or prompt, through `_memory_write_root` (CLI) and `writes_memory` (`rmx verb run`, the MCP server); from `$HOME` they act on global (L519 (2)); every write verb either refused store-less or on the exempt table the lead approved; `_memory_write_root`'s docstring claim made true. S1: `tests/test_mcp_parity.py`'s `lambda a: tmp_path` patches take `(args, verb)` (`lambda a, *_: tmp_path`), in its own commit naming S1 and L525, listed under "tests changed by a ruling". Nothing else.
- **Registry:** bug-597 (allocated): symptom `#b3`, files, root cause (the census keyed on command names), fix, Family `silent-failure`, Prior `bsd-pattern-control-point-claim-without-census#amend-census-the-resource` / brief / salience-miss, Guard the rekeyed guard. bug-600 (allocated): S1's five `TypeError`s since `4a2a95fe`, Family `test-isolation`, fixed by your commit.
- **Run:** RED's B3 tests, `tests/test_mcp_parity.py`, and the tests of every file you touch (`tests/test_global_memory.py`, `tests/test_mcp_*.py`, `tests/test_verb_parity.py`), at your committed sha, on a lane, foreground (Bash timeout 600000). No run on an uncommitted tree. Tallies from the log's verdict line. `./scripts/lint-gmd.sh` clean.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-0930f.md` (what changed, each RED test with its tally, the self-audit answers, `#open`). Report as text, and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; fake `HOME` under a short `mkdtemp()` root, never the real global store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on bug-584, the store-less refusal and `rmx forget`; context lookups on your files; a registry search on Families `silent-failure` and `memory-session`; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=350 commits=16 lane_runs=6 active_min=120

## Amendments {#amendments}

**A1 (the lead, 2026-12-06; L528), red-0930's issues (`0930-red-notes.md`):** RED's exempt table is approved except issue 6: `rmx_matrix`'s six write actions, `rmx_canon` `link` and `rmx_derive_denotes` from a store-less dir other than `$HOME` are **refused** like a memory write (the global store is memory-only; only an explicit route writes it, L516). Move them from `_STORELESS_EXEMPT` to the refused set in their own commit naming A1 and L528, listed under "tests changed by a ruling"; the refusal predicate then covers more than memory rows: rename it or say so in its docstring. (7) `--dry-run` writes nothing and is not refused; no test. (8) `_SINK_NAMES` stays a hand list this round; bug-597's row names it as the residual. RED's head is `e28ede97`.
