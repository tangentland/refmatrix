"""perf-cc: where the PostToolUse dispatcher's 9 s goes before the checks start, measured
in-process through `instructions.fire` (the verb's own call), with `checks.run_checks` wrapped
only to stamp its entry time and the deadline it was handed. Optional K CPU-bound Python threads
in the same process stand in for a busy daemon's other lane threads (a simulation: the GIL is
the shared resource). Root is a throwaway clone's own `.refmatrix` dir: no live store."""
import json, sys, threading, time
from pathlib import Path
from refmatrix import checks, instructions

repo = Path(sys.argv[1]); cmd = sys.argv[2]; k = int(sys.argv[3]); reps = int(sys.argv[4])
stamp = {}
real = checks.run_checks
def wrapped(entries, ctx, *, deadline=None):
    stamp["enter"] = time.monotonic(); stamp["deadline"] = deadline
    rep = real(entries, ctx, deadline=deadline)
    stamp["leave"] = time.monotonic()
    stamp["outcomes"] = {r.id: (r.outcome, r.why) for r in rep.results if r.outcome != "pass"}
    return rep
checks.run_checks = wrapped
stop = False
def spin():
    x = 0
    while not stop:
        x += 1
threads = [threading.Thread(target=spin, daemon=True) for _ in range(k)]
for t in threads: t.start()
env = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": cmd},
       "tool_response": {}, "cwd": str(repo), "session_id": ""}
for i in range(reps):
    stamp.clear()
    t0 = time.monotonic()
    res = instructions.fire(repo / ".refmatrix", "PostToolUse", json.dumps(env), started=t0)
    t1 = time.monotonic()
    pre = stamp.get("enter", t1) - t0
    left = (stamp["deadline"] - stamp["enter"]) if "deadline" in stamp else None
    chk = (stamp["leave"] - stamp["enter"]) if "leave" in stamp else None
    print(f"K={k} run{i}: total {t1-t0:.2f}s, before checks {pre:.2f}s, budget left at checks "
          f"{left if left is None else round(left, 2)}s, checks {chk if chk is None else round(chk, 2)}s, "
          f"not passed {stamp.get('outcomes')}, failures {len(res.failures)}")
stop = True
