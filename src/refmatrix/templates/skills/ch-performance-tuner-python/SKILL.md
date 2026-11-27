---
gmd: "0.1"
id: ch-performance-tuner-python
title: "ch-performance-tuner, Python stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-python, ch-performance-tuner]
metadata:
  node_type: skill
  version: 1.0.0
  pack: python
name: ch-performance-tuner-python
description: "ch-performance-tuner on a Python project: cProfile, pytest durations, tracemalloc, timing."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-performance-tuner
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-performance-tuner
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
---

# ch-performance-tuner on a Python stack {#root}

Preloaded when the project's stacks include `python`. `<python>` is the interpreter the project
profile's `#commands` names (the project overlay may name it too); write logs where it says.

## Budgets {#budgets}

Backend unit over its 5s budget: profile with `pytest --durations=10`.

## Profiling commands {#profiling-commands}

```bash
# Python profiling (cProfile)
<python> -m cProfile -o <log dir>/profile.stats -m pytest tests/specific_test.py -v 2>&1 | tee <log dir>/profile.log

# Test duration analysis
<python> -m pytest --durations=20 -v 2>&1 | tee <log dir>/durations.log

# Memory profiling (tracemalloc)
<python> -c '
import tracemalloc
tracemalloc.start()
# import your module here
snapshot = tracemalloc.take_snapshot()
top = snapshot.statistics("lineno")
[print(s) for s in top[:20]]
'

# Timed query / operation benchmark
<python> -c '
import time
start = time.perf_counter()
# run operation here
elapsed = time.perf_counter() - start
print(f"Elapsed: {elapsed:.3f}s")
'
```
