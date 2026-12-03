---
gmd: "0.1"
id: agent-brief-green-0910b1
title: "Brief: green-0910b1 (ch-builder, Sonnet): GREEN for 0910-B1, in-host reads off the mirror lock"
tags: [agent-brief, green, ch-bsd-finding, daemon]
metadata:
  node_type: brief
  created: 2026-12-03
---

# green-0910b1: GREEN for 0910-B1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-0910b1, `ch-builder` in the **GREEN** role for a **major ch-bsd finding** (0910-B1,
L467): make red-0910b1's tests pass. **Never change a test RED wrote**; a test you think wrong
goes to the lead with its E line. Your summary declares `kind: major finding GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0910b1`, branch `green-0910b1`: RED's
  `1bc6b2b4` with master merged (the dispatch names the sha). Lane group B, never slot 7.
- **Read:** the finding `workflow/bullshit/bsd-0910-fb4ae5f9.md` `#b1`; RED's notes
  `workflow/implementation_summaries/0910-b1-red-notes.md`; L467; the PATTERN file
  `workflow/bullshit/2026-11-30-PATTERN-long-read-under-the-mirror-lock.md`.
- **Build:** `private=True` in `daemon._op_snapshot_read`'s `_read_with_fallback` call, and its
  docstring (it says the read uses the mirror). Nothing else in `src/` unless a RED test needs it.
- **Measure once:** a private read opens and closes its own snapshot Store per call. Copy the dev
  tree's `.refmatrix/catalog.read.duckdb` to a short `mkdtemp()` root and time 20 read-only opens
  and closes of it (median, p90), so the lead knows what each in-host verb read now pays. Never
  open the live file itself.
- **Run:** RED's two files (`tests/test_verb_host_http.py`,
  `tests/test_read_path_partition_and_budget.py`) at your committed sha, on a lane, in the
  foreground (Bash timeout 600000), never `run_in_background`. No mutation pass: RED's run at its
  base is the reverted fix. Tallies from the log's verdict line.
- **Artifact:** branch commits; `workflow/implementation_summaries/0910-b1-green.md` (the diff,
  the tallies, the timing, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526).
- **Orient first:** a memory recall on the mirror lock and private reads; a context lookup on
  `_read_with_fallback`; name what you found.
- **Time box:** 60 active minutes; report when done or blocked.

limits: tool_calls=200 commits=8 lane_runs=3 active_min=60

## Amendments {#amendments}
