"""Cut the tail of a facts.log COPY at a compaction's end offset (read from rmxd.log's
`facts.log compacted A -> B bytes` line) and count its events by op (items 2 and 5).

perf-checkpoint (L455), 2026-12-02. Usage: tailcut.py <facts.log copy> <offset> <out tail>
Checks that <offset> is a line boundary (the byte before it is a newline).
"""
import collections
import json
import sys

src, off, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3]
with open(src, "rb") as f:
    f.seek(off - 1)
    assert f.read(1) == b"\n", "offset is not a line boundary"
    data = f.read()
open(dst, "wb").write(data)
ops = collections.Counter()
bytes_by = collections.Counter()
ts = []
bad = 0
for line in data.splitlines():
    try:
        ev = json.loads(line)
    except ValueError:
        bad += 1
        continue
    ops[ev.get("op")] += 1
    bytes_by[ev.get("op")] += len(line) + 1
    ts.append(ev.get("ts", 0))
print(json.dumps({"tail_bytes": len(data), "events": sum(ops.values()), "unparseable": bad,
                  "first_ts": min(ts), "last_ts": max(ts), "hours": round((max(ts) - min(ts)) / 3600, 2),
                  "ops": dict(ops.most_common()), "bytes_by_op": dict(bytes_by.most_common())}))
