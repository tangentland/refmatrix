---
gmd: "0.1"
id: chg-nightly
title: "chg-nightly summary: the full suite on master every night as a script, compared by E line with the last nightly (L559)"
tags: [implementation-summary, change, tests, lanes, nightly]
metadata:
  node_type: implementation-summary
  kind: "change"
  status: complete
  created: 2026-12-07
---

# chg-nightly summary {#root}

rel: implements -> [[agent-brief-chg-nightly]]

- **kind:** change (one agent, no red run; L413-L415).
- **Branch:** `chg-nightly`, base master `933bfa91`; build `166499ba`, test fix `8c871d5e`. {#lead}

## Orient {#orient}

- Memory recall (lanes, the mini, the release full suite): `feedback_one_full_suite_then_targeted`;
  `reference_isolated_test_lanes` (the mini has rmxtest1-3, rmxtest3 the canary);
  `reference_mac_mini_env_2026_11_29`; `reference_mac_mini_test_host` (a system change on the
  mini needs the user's go); `reference_macos_local_network_blocks_lan`.
- Context: `scripts/ptest.py::normalise_e_line` is the one E-line normaliser;
  `tests/conftest.py::e_line` is the one E-line definition; both are reused.
- Registry: no row on comparing full-suite logs by E line from text; no known fix. {#orient-body}

## The change {#change}

- `scripts/nightly-suite.sh`: skips when master's sha equals the last finished run's
  (`workflow/review-output/nightly/last-run`); else runs `tests/` through `lane-mini.sh` on the
  mini's rmxtest3 with `~/.venv-nightly`; writes `nightly/<stamp>.log`, `<stamp>.md` (GMD: tally,
  then new, changed, gone and unchanged failures, each with node id and E line) and
  `<stamp>.lane.txt`. A run that cannot start or finish writes its reason in the `.md`, keeps
  `last-run`, exits 3.
- `scripts/nightly_compare.py`: the pure comparison. E line per `conftest.e_line`, read from the
  FAILURES and ERRORS sections paired in order with the short summary's node ids; keyed by
  (node id, phase); equal after `ptest.normalise_e_line`.
- `scripts/ptest.py`: one normaliser rule maps a lane worktree path (and its memory-dir slug) to
  `<LANE-WT>`; without it the same failure on two nights reads as changed.
- `scripts/lane-mini.sh`: `MINI_LANE_SLOTS` (default `1 2`) and `MINI_LANE_VENV` (default
  `.venv-lane`), validated; a slot without `~/$VENV/bin/python` is refused in the slot before
  any checkout. Unset, every other run is as before.
- `scripts/launchd/com.refmatrix.nightly-suite.plist.template`: 02:00; not installed. {#change-body}

## The slot {#slot}

rmxtest3 on the mini. rmxtest1-2 are the builders' mini slots, and a full suite holds one for
about 95 minutes (full-0901: 1:34:29). rmxtest3's own `~/.venv-lane` is the latest-versions
canary (probed 2026-12-07: anthropic 2.8.0, duckdb 1.5.6, httpx2 against the pinned 0.109.1,
1.5.3, httpx 0.28.1), so the nightly needs its own thin venv over the shared pinned packages;
the shared venv's python alone lacks `<venv>/bin/rmx`, which tests use
(`tests/task21_1_support.py:164`). {#slot-body}

## Census {#census}

- E-line normalisation: one home (`ptest.py`); `nightly_compare.py` loads it from that file.
- The slot venv path in `lane-mini.sh`: three sites (the link, the header line, the pytest
  call), all on `$VENV`. The slot loop is the one site of `$SLOTS`.
- `lane-local.sh` is unchanged: the nightly runs on the mini. {#census-body}

## Tests {#tests}

`tests/test_test_lanes.py::test_the_nightly_comparison_classes_each_failure_by_its_e_line`
(new, gone, unchanged, changed-e-line), through the helper's CLI; every case also carries a
failure whose lane worktree differs between the two nights and must read unchanged.

- `chg-nightly-test.log` at `166499ba`: `1 failed, 3 passed in 0.51s`; the `[unchanged]` case's
  expectation was wrong (it looked for the fixture's `<WT>` placeholder, not the log's path).
- `chg-nightly-test-2.log` at `8c871d5e`: `4 passed in 0.50s`, exit 0. {#tests-body}

## Self-audit {#self-audit}

- SA-1 real: `NIGHTLY_REPO=/Volumes/littlebig/refmatrix-chg-nightly scripts/nightly-suite.sh`
  at `8c871d5e` against the real mini -> rc=3, `nightly/2026-12-07.md` "Did not run: master
  `933bfa91…` on mini slot rmxtest3 (venv ~/.venv-nightly): lane-mini.sh exit 2 … `mini-lane:
  rmxtest3 has no ~/.venv-nightly/bin/python — DID NOT RUN`", as expected. On a throwaway repo,
  the skip path -> rc=0 with a "Skipped" `.md`. By hand, `nightly_compare` on the real
  full-0900 -> full-0901 logs: 7 unchanged, 1 changed, 1 gone. {#sa-1}
- SA-10 power: N/A, kind: change (no red run, L413-L415). The `[unchanged]` case's two logs
  differ only by the lane worktree, so it depends on the new `<LANE-WT>` rule. {#sa-10}
- SA-8 handoff: three items for the lead, who allocates any row: (1) `~/.venv-nightly` on
  rmxtest3@mini (the user's go, asked by the lead): until then every night writes "Did not run";
  (2) the launchd job's ssh may meet macOS Local Network privacy (the job is its own
  responsible process), seen at the first `launchctl kickstart`, named in the plist comment;
  (3) the job runs the script from the dev tree's checked-out branch, always testing master's
  sha. {#sa-8}
