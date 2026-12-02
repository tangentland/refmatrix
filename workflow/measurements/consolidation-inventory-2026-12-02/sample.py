import os, time
root = "/Users/tholley/claude_tools/refmatrix/.refmatrix"
files = ["catalog.read.duckdb", "adjacency.cache.npz", "facts.log", "cli.log", "recall-events.jsonl", "rmxd.log"]
t_end = time.time() + 240; prev = {}; changes = {f: 0 for f in files}; first = {}
while time.time() < t_end:
    for f in files:
        st = os.stat(os.path.join(root, f)); key = (st.st_mtime_ns, st.st_size)
        if f not in first: first[f] = (time.time(), st.st_size)
        if f in prev and prev[f] != key: changes[f] += 1
        prev[f] = key; last_size = st.st_size
    time.sleep(2)
dt = time.time() - min(v[0] for v in first.values())
print(f"window {dt:.0f}s")
for f in files:
    st = os.stat(os.path.join(root, f))
    print(f"{f:24s} mtime-changes={changes[f]:3d}  size {first[f][1]} -> {st.st_size} (+{(st.st_size-first[f][1])/1024:.0f} KiB)")
