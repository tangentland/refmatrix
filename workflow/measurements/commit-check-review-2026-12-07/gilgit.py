"""perf-cc: one `git rev-parse HEAD` through subprocess.run, timed in a process with K CPU-bound
Python threads (the GIL convoy a busy daemon's lane threads would make)."""
import statistics, subprocess, sys, threading, time
k = int(sys.argv[1]); repo = sys.argv[2]
stop = False
def spin():
    while not stop: pass
for _ in range(k): threading.Thread(target=spin, daemon=True).start()
ts = []
for _ in range(10):
    t = time.monotonic()
    subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True)
    ts.append(time.monotonic() - t)
t = time.monotonic(); sum(range(2_000_000)); cpu = time.monotonic() - t
print(f"K={k}: git call median {statistics.median(ts)*1000:.0f} ms, max {max(ts)*1000:.0f} ms; "
      f"2M-sum {cpu*1000:.0f} ms; switchinterval {sys.getswitchinterval()}")
stop = True
