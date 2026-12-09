---
gmd: "0.1"
id: impl-fix-g9
title: "fix-g9: bug-397 (a utilization.py slot reads busy only for lane work)"
tags: [implementation-summary, utilization, lanes, bug-fix]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-08
---

# fix-g9 {#root}

rel: implements -> [[agent-brief-chg-lc#amendments]]

kind: bug fix

Fix group G9 (A7), one bug fix, one agent, no red run (L413-L415); bug-397's registry symptom
(`slots: 1:busy … 7:busy` with `runs 0`) is the evidence. Branch `fix-g9` from master
`c4c19c2e`; fix `1856ee8d`. {#lead}

## bug-397 {#bug-397}

- `scripts/utilization.py` `lane_pids(ps)`: the pids whose ppid chain (cycle-safe) reaches a
  `lane-local.sh` or `lane-mini.sh` process.
- `classify(p, lane)`: a slot user's (`rmxtest<N>`) process is `tests` only when it is in that
  set or its command is a python / rmx process (a test, or an rmx CLI or daemon a test spawned
  that outlived its parent); anything else is `slot-agent`, the idle macOS per-user agents
  (`distnoted`, `cfprefsd`, `lsd`, `trustd`, `secd`, `containermanagerd`). `slot-agent` is kept
  out of the hogs list as `tests` is.
- `sample` computes the set once and passes it to every `classify` call and to `lanes`.
- Test: `tests/test_agent_limits.py::test_snapshot_reads_a_slot_busy_only_for_lane_work`, through
  `utilization.py snapshot --json`, on a process table modelled on the sighting: slots 1, 6, 7
  hold only agents (idle); slot 2 a whole lane tree to python (busy); slot 3 a lane's `bash -c`
  with no python yet (busy by ancestry); slot 5 a lone `python -m refmatrix daemon` (busy).
- The brief asked for a real process tree. `ps` is faked instead (a stand-in first on PATH, a
  process boundary, registered in `workflow/test_mock_registry.md`): a test cannot start
  processes as another slot user, and the lane run's own python makes its own slot busy, so a
  real table cannot hold an idle slot with agents beside a busy one. Every other snapshot and
  watch test reads the real `ps`.
- The row could not be withdrawn: seen 2, and the slot column carried no signal at all.

{#bug-397-body}

## Census {#census}

One mechanism, one site set: `classify`'s slot-user branch, read by `lanes` (busy, and
has-test-descendant for a run's `running`), the cpu tally and the hogs filter in `sample`. All
four now take the lane set. No other script reads slot users' processes (`ptest.py` reads only
lane run paths). {#census-body}

## Tests {#tests}

- `fix-g9-r1` at `1856ee8d` (lane-local, the guards on by default, L609 final run),
  `tests/test_agent_limits.py` plus 143 repo guards (`scripts/repo-guards.py`), slot rmxtest4:
  1003 passed, 1 xfailed in 960.57 s, exit 0 (`workflow/review-output/fix-g9-r1.log`, gitignored). One lane
  run: no earlier `LANE_GUARDS=0` run was needed. {#tests-body}

## Self-audit {#self-audit}

```
SA-1 real:     the snapshot runs the real script end to end (argparse, sample, the JSON); only
               the ps table is a stand-in (reason above)
SA-3 census:   every classify caller takes the lane set (#census)
SA-10 power:   N/A: kind bug fix, no red run (L413-L415); on master's classify the same table
               reads slots 1, 6 and 7 busy, the registry symptom
SA-8 handoff:  Status stays `open` on the branch (R162: `fixed` is written on master)
```

{#self-audit-body}
