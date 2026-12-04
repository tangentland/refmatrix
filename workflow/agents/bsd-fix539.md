---
gmd: "0.1"
id: agent-brief-bsd-fix539
title: "Brief: bsd-fix539 (ch-bsd): the changeset review L448 asks for, fix-539 only"
tags: [agent-brief, ch-bsd, changeset]
metadata:
  node_type: brief
  created: 2026-12-04
---

# bsd-fix539: fix-539's changeset {#root}

rel: implements -> [[plan-of-plans#queue]]

You are bsd-fix539, `ch-bsd`, on the changeset review L448 requires when a fixer wrote its own
tests: fix-539 (`e91a4700..47d4ab38`, merged `e5fe51f8`), and nothing else. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-bsd-fix539`, branch `bsd-fix539` at `e5fe51f8`.
  Lane group B.
- **Read:** bug-539 (`#bug-539`); `workflow/implementation_summaries/fix-539.md`; the diff.
- **Questions:** (1) does `KEPT_STDIN_PARSES` in `tests/test_agent_context_usage.py` fail on a
  planted stale entry and on a new stdin parse in `verb_cmds.py` (plant both on a copy, one run);
  (2) is ac8b's `<channel>` prompt the ambient leg's right input (`stm.is_ambient_text`,
  `NOT_USER_PROMPT_PREFIXES`), and does its new assertion fail if either fact changes;
  (3) do the `POST_HEAD_TABLES` and allow-list edits hide anything beyond the named change.
- **Artifact:** the report as text, findings by level (the `bsd-pass` skill). The lead persists it.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; tests on a lane at a committed sha.
- **Time box:** 45 active minutes; report when done or blocked.

limits: tool_calls=120 commits=3 lane_runs=3 active_min=45

## Amendments {#amendments}
