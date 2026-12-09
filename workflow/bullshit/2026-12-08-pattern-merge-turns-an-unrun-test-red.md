---
gmd: "0.1"
id: 2026-12-08-pattern-merge-turns-an-unrun-test-red
title: "PATTERN: a merge turns a test red outside its task's run (4 sightings)"
tags: [ch-bsd, pattern, test-scope, repo-guard, lane]
metadata:
  node_type: pattern
  created: 2026-12-08
---

# A merge turns a test red outside its task's run {#root}

A task runs only its own tests at its sha (process v2, L385, L404: no importer sweep, no repo
guards), so a change that breaks a test it never ran merges green and leaves master's suite
red until the release's full suite finds it. Most such tests are repo guards: fast
`repo_guard`-marked tests that read `src/` (a census over ops, a phase-language scan), which a
task run skips unless `LANE_GUARDS=1`. {#mechanism}

Sightings: bug-416 (a census of ops a change did not extend); bug-699 (2026-12-08, chg-sw's
curator switch, shipped in the 0.93.2 patch on targeted tests only, turned
`test_hook_reports.py`'s unreadable-marker case red); bug-701 (2026-12-08, chg-lc A1's comment
turned `test_no_stale_phase_language_in_src` red); 634-B2 (2026-12-08, fix-634 moved five ops
onto `_read_with_fallback` without their `LIVE_COPY_MS` entries,
[[bsd-634-f44fe83c#b2]]). {#sightings}

rel: evidence-for -> [[bsd-634-f44fe83c#b2]]

**Class fix (L608, CLASS-FIX row 0940-CF1, before 0.94.0):** a task's lane run runs the repo
guards with its own tests by default (`scripts/lane-mini.sh`, `scripts/lane-local.sh`; the
`lane-verify` skill and every brief that says "no repo guards" follow), with a must-fail check
that a task run's log names a non-zero guard count, and a planted guard failure that a task run
reports. The release's full suite stays the net for non-guard tests. {#class-fix}
