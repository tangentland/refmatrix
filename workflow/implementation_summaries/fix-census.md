---
gmd: "0.1"
id: impl-fix-census
title: "fix-census: bug-479 (layering) and bug-563 (hint census), the master guard failures green-247 found"
tags: [implementation-summary, layering, census, bug-fix]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-06
---

# fix-census {#root}

rel: implements -> [[agent-brief-fix-census]]
rel: derives-from -> [[finished-bugs#bug-479]]
rel: derives-from -> [[bug_registry#new]]

kind: bug fix

One agent, no red run (L413-L415). Branch `fix-census`, base `52846c49`; the tested sha is
`a5ac0e64`. {#lead}

## What changed {#changed}

| row | where | what |
|---|---|---|
| bug-479 | `cli/__init__.py` | re-exports `BridgeStartRefused` and `start_bridge_job` from `ingest_cmds` beside `ingest_gmd` |
| bug-479 | `cli/state_cmds.py` `_precompact_bridge` | reads both as `_cli.<name>` at call time; the sibling import is gone |
| bug-479 | `handoff.py` | `_verbs_late()` is the one `refmatrix.verbs` import; the digest writer and `focus_block` call it (was two imports, `L2_RATCHET["handoff"] = 1` unchanged) |
| bug-563 | `tests/test_hooks_reproducible.py` `_UNTABLED_HINTS` | `_trailer` moves from `cli/hub_cmds.py` to `verbs.py`, commented as a moved hint; the list does not grow |
| both | `workflow/bug_registry.md` | Fix cells `fixed a5ac0e64` |

Orient: memory recall on ADR 0006 and the hint census returned nothing; `rmx_context
start_bridge_job` named its definition in `ingest_cmds`, its one other caller
`_precompact_bridge`, and task 1k's summary; the registry rows named the cause (green-1k,
`402f67bc`; 24.6 `ff6ead98`). Census of sites: `rg -n "start_bridge_job|BridgeStartRefused"` finds
no other sibling binder and no test that patches them; `rg -n "refmatrix import verbs"
src/refmatrix/handoff.py` finds the two sites fixed.

## Tests {#tests}

`scripts/lane-local.sh`, slot rmxtest4, `LANE_GUARDS=1`, log `fix-census-a5ac0e64`:
`tests/test_import_layering_census.py`, `tests/test_hooks_reproducible.py::test_hint_census_ratchet`,
`tests/test_compaction_handoff.py`, `tests/test_handoff_trunk.py`, `tests/test_save_state.py`,
`tests/test_split_module.py` (and `tests/test_repo_guards.py`, which the lane carried). Verdict:
`2 failed, 993 passed, 1 xfailed in 810.95s`.

Both failures are outside the two rows (24.7's tree, present at the base):

- `test_l2_the_engine_imports_of_verbs_do_not_rise`: E `modgen.py: 3 imports of refmatrix.verbs,
  ratchet 0 (a module joining the list)`. `handoff.py` is no longer named. `modgen.py` is 24.7's
  engine module; the ratchet says no module joins, so it needs the lead's ruling (a `verbs_`
  home, or an ADR 0006 exception).
- `tests/test_repo_guards.py::test_every_repo_wide_scanner_carries_the_repo_guard_mark`: E `19
  test(s) read the repo's tree without @pytest.mark.repo_guard` (`test_mod_gates.py`,
  `test_modgen.py`, `test_hooks_reproducible.py::test_hint_census_ratchet` and others, bug-417).

## Self-audit {#self-audit}

```
SA-1 real:     lane run at a5ac0e64 -> test_a_member_reads_the_core_late_and_holds_no_global passes; the L2 test's E line no longer names handoff.py (only modgen.py)
SA-10 power:   bug fix, no red run: the registry symptoms (rows bug-479, bug-563) are the seen-failing evidence; the census tests plant their own must-fail cases
SA-8 handoff:  modgen.py's verbs imports and the 19 unmarked scanners -> reported to the lead, no registry row written (the lead allocates ids)
```
