"""Read-only scan of a facts.log: bytes and counts per op, split at a snapshot-end offset."""
import re, sys, collections, time
path, split = sys.argv[1], int(sys.argv[2])
op_re = re.compile(rb'"op": "([a-z_]+)"')
ts_re = re.compile(rb'"ts": ([0-9.eE+-]+)')
lk_re = re.compile(rb'"linkage": "([^"]*)"')
cnt = collections.defaultdict(lambda: [0, 0]); tail = collections.defaultdict(lambda: [0, 0])
tail_ops_by_link = collections.defaultdict(lambda: [0, 0])
hours = collections.defaultdict(lambda: [0, 0])
pos = 0; first_tail_ts = last_ts = None; noop = 0
with open(path, "rb") as f:
    for line in f:
        n = len(line)
        m = op_re.search(line)
        op = m.group(1).decode() if m else "?"
        if not m: noop += 1
        tgt = cnt if pos < split else tail
        tgt[op][0] += 1; tgt[op][1] += n
        if pos >= split:
            t = ts_re.search(line)
            if t:
                try:
                    ts = float(t.group(1))
                    if ts > 1e9:
                        if first_tail_ts is None: first_tail_ts = ts
                        last_ts = ts
                        h = int(ts // 3600)
                        hours[h][0] += 1; hours[h][1] += n
                except ValueError: pass
            lk = lk_re.search(line)
            tail_ops_by_link[(op, lk.group(1).decode() if lk else "-")][0] += 1
            tail_ops_by_link[(op, lk.group(1).decode() if lk else "-")][1] += n
        pos += n
print("TOTAL bytes", pos, "lines w/o op", noop)
def show(title, d):
    print(title); tot=sum(v[1] for v in d.values()); 
    for k,v in sorted(d.items(), key=lambda kv:-kv[1][1]): print(f"  {k:16s} n={v[0]:>9d} bytes={v[1]:>11d} ({100*v[1]/max(tot,1):.1f}%)")
    print("  sum", tot)
show("SNAPSHOT region [0, split)", cnt)
show("TAIL region [split, EOF)", tail)
print("tail first/last ts", first_tail_ts, last_ts)
print("TAIL by (op,linkage) top:")
for k,v in sorted(tail_ops_by_link.items(), key=lambda kv:-kv[1][1])[:15]: print("  ",k, v)
print("TAIL by hour (UTC epoch hour):")
for h,v in sorted(hours.items()): print("  ", time.strftime("%Y-%m-%dT%H", time.gmtime(h*3600)), v)
