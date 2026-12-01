---
gmd: "0.1"
id: 2026-12-01-pattern-scan-hook-stderr-not-a-surface
title: "PATTERN: on the scan-prompt / recall hook path stderr is not a surface (3 sightings)"
tags: [ch-bsd, pattern, hooks, scan-prompt, silent-failure]
metadata:
  node_type: pattern
  created: 2026-12-01
---

# On the scan hook path, stderr is not a surface {#root}

The generated UserPromptSubmit scan-prompt entry runs `rmx scan-prompt … 2>/dev/null || true`,
so a report written with `err=True` / `file=sys.stderr` on that path reaches no one. {#mechanism}

Sightings: bug-256 (2026-11-15), bug-268 (2026-11-15), 0904-B2 (2026-12-01, the switch's
unreadable-marker report). {#sightings}

rel: evidence-for -> [[bsd-0904-4eccd37d#b2]]

**Class fix (its own task, due before the release after 0.90.4; CLASS-FIX row in OPEN.md):** one
helper on the scan-prompt and recall hook path records a problem on the call's row or capture
record and in a hook-reports log that `rmx telemetry --context` or a status command prints; plus
a check, with a planted must-fail case, that fails when an `err=True` / `file=sys.stderr` report
in `scan_prompt_cmd` or `verbs.scan_prompt` has no twin through the helper. {#class-fix}
