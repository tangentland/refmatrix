---
gmd: "0.1"
id: agent-brief-fix-census
title: "Brief: fix-census (ch-builder, Sonnet): the three master guard failures, bug-479 (layering) and bug-563 (hint census)"
tags: [agent-brief, bug-fix, layering, census]
metadata:
  node_type: brief
  created: 2026-12-06
---

# fix-census: the master guard failures {#root}

rel: implements -> [[plan-of-plans#queue]]

You are fix-census, `ch-builder`. **Kind: bug fix**, a group of two rows in one code area
(L413-L415): one agent, no red run; the lead reviews the diff and the test output. Your
summary declares `kind: bug fix` on a line of its own. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-census`, branch `fix-census`, base master
  (the dispatch names the sha: 24.7 merged). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** `workflow/bug_registry.md` rows bug-479 and bug-563 (bug-563 is in `#new`);
  ADR 0006's member rule and L2 ratchet (`docs/adr/0006-*`); the tests' own comments:
  `tests/test_import_layering_census.py` (`L2_RATCHET`, the member rule) and
  `tests/test_hooks_reproducible.py` (`_UNTABLED_HINTS`, the hint census).
- **Fix 1 (bug-479):** `cli/state_cmds.py:428` binds `BridgeStartRefused, start_bridge_job` from
  the sibling member `cli/ingest_cmds`; read them through the core late, as the member rule says.
  `handoff.py` imports `refmatrix.verbs` twice (`:649`, `:3159`) against `L2_RATCHET["handoff"]
  = 1`: bring it back to one engine import of `verbs` (one shared late import, or the name the
  second site needs reached another way). The ratchet number does not rise.
- **Fix 2 (bug-563):** `verbs.py:_trailer` (the curator overflow trailer, moved from
  `cli/hub_cmds.py` by 24.6's `ff6ead98`) prints a hint the census does not know. Move its
  `_UNTABLED_HINTS` entry from `cli/hub_cmds.py` to `verbs.py` (a moved hint: the list does not
  grow; comment it the way task 1k D1's `start_bridge_job` line is). Nothing else in the test.
- **Test (the lead names them):** `tests/test_import_layering_census.py` whole and
  `tests/test_hooks_reproducible.py::test_hint_census_ratchet` (all four cases), plus the tests
  of the files you touch (`tests/test_handoff*.py`, the save-state / pre-compact bridge tests
  that call `start_bridge_job`; find them with `rg -n`). Run them once at your committed sha
  on the local lane (`LANE_GUARDS=1` if the census needs it), in the foreground.
- **Artifact:** branch commits; registry Fix cells for bug-479 and bug-563 (`fixed <sha>`);
  `workflow/implementation_summaries/fix-census.md` (what changed, the tests and their tally
  from the log's verdict line, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526).
- **Orient first:** a memory recall on ADR 0006's layering and the hint census (bug-414); a
  context lookup on `start_bridge_job`; name what you found.
- **Time box:** 60 active minutes; report when done or blocked.

limits: tool_calls=150 commits=6 lane_runs=3 active_min=60

## Amendments {#amendments}
