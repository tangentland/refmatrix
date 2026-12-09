---
name: ch-performance-tuner-local
description: "Project overlay for ch-performance-tuner, preloaded (generated: edit the overlay, not this file)."
generated-from: .claude/agents/ch-performance-tuner.local.md
---

# ch-performance-tuner — refmatrix overlay

**Operating rules (mandatory, the user 2026-11-26).** Before your first lane run, read and follow `workflow/agents/operating-rules.md` ([[agent-operating-rules]]): never idle on a run in flight, at most 3 lane runs per clone, the time box, your own clone only, and your report once, in your final message (SendMessage only to ask or to say you are blocked; L610).


Read with the neutral `.claude/agents/ch-performance-tuner.md`. Facts the tuner needs for THIS
project (moved here from the definition by task-H1.b, D2 and D8, 2026-11-26).

## Where to profile

- No container: the dev interpreter is `.venv-eval/bin/python` (Python 3.14, host venv). Every
  profiling command runs with it; no stack pack is installed here (task-H1.b D8), so the
  commands below are this project's.
- Logs go to `workflow/review-output/<name>.log`; capture every run (`2>&1 | tee …`).

## Commands (this project)

```bash
# cProfile one test file
.venv-eval/bin/python -m cProfile -o workflow/review-output/profile.stats -m pytest tests/specific_test.py -v 2>&1 | tee workflow/review-output/profile.log

# Test duration analysis
.venv-eval/bin/python -m pytest tests/<file> --durations=20 -v 2>&1 | tee workflow/review-output/durations.log
```

The production benchmark harness is `eval/production/`: the benchmark path IS the production path
(`.claude/PROJECT_PROFILE.md` `#constraints`).
