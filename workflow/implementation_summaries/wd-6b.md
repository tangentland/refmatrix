---
gmd: "0.1"
id: impl-wd-6b
title: "wd-6b: L577's withdraw pass over 0.94.0's bug rows, applied; the registry tidy archives withdrawn rows"
tags: [implementation-summary, registry, triage, l577, change]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-07
---

# wd-6b {#root}

rel: implements -> [[agent-brief-wd-6b]]

kind: change

One agent, no red run (L413-L415). Written by the lead from wd-6b's report: bug-488 denied
the agent every tool once it reached its lane-run limit, so it could not commit this file.
Branch `wd-6b`, base `0f8b45a0`. {#lead}

- **The pass** (`c2d90004`, scope frozen in `054df1e8`): 100 items, 46 WITHDRAW, 50 KEEP and
  4 FIXED, in [[6b-withdraw-pass]]. The lead approved it as written (A1).
- **Applied** (`ff3fc6da`, `bfcb1ddf`): 46 registry rows now read `withdrawn: <ground>; reopen
  if <...> (L577, 6b-withdraw-pass)`. 489 and 512 are `fixed` at `90e07f84`, and 534 at
  `ff6ead98`; bug-534's unescaped `||` is fixed. 6b's `#fg-table`, `#add-groups`, `#counts`
  and owner map are updated.
- **The class fix** (A2): `scripts/bug-registry-tidy.py` adds `withdrawn` to `CANON` and to
  the archive set. New `tests/test_bug_registry_tidy.py` has one case. No test file existed
  before.
- **The tidy run:** 207 open and 428 archived; 102 rows moved (this pass's 50, bug-625, and 51
  rows already fixed or closed that the tidy had not archived while bug-534's row broke it);
  635 ids read by checks before and after. 17 `[[bug_registry#bug-NNN]]` links in 14 docs now
  point at `[[finished-bugs#bug-NNN]]`.

## Tests {#tests}

`tests/test_bug_registry_tidy.py` on `lane-local`, slot rmxtest1:
- **First run** (`ff3fc6da`, log `wd-6b-tidy`): 1 failed. `ARCH.write_text` raised
  FileNotFoundError because the test's planted repo had no `workflow/finished/`. That was a
  fault in the test's own fixture, not the defect.
- **Second run** (`bfcb1ddf`, log `wd-6b-tidy-2`): 1 passed in 0.22s.

{#tests-body}

## Self-audit {#self-audit}

- **SA-1:** each WITHDRAW and FIXED was checked at the base. The tidy's real output is in
  `ff3fc6da`'s commit body.
- **SA-8:** each withdrawal names its reopen condition. On the branch, `fixed-is-reachable`
  (R162) fails for the 14 archived rows whose shas are on master. That is bug-630's class, and
  the lead's merge on master passes it.
- **SA-10:** N/A (a change, no red run).
- **Could it have been withdrawn (L577)?** No. Without the script change the tidy cannot archive
  any withdrawn row.

{#self-audit-body}
