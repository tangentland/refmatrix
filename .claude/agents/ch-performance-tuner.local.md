# ch-performance-tuner — refmatrix overlay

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
