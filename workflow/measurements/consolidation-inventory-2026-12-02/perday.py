import re, datetime, collections, time
root = "/Users/tholley/claude_tools/refmatrix/.refmatrix"
iso = re.compile(rb'^(\d{4}-\d\d-\d\d)'); jts = re.compile(rb'"ts": "(\d{4}-\d\d-\d\d)')
files = ["cli.log", "recall-events.jsonl", "query.log", "rmxd.log", "sync.log"]
days = [(datetime.date.today() - datetime.timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
res = {}
for f in files:
    c = collections.Counter(); last = None
    with open(f"{root}/{f}", "rb") as fh:
        for line in fh:
            m = iso.match(line) or jts.search(line[:300])
            d = m.group(1).decode() if m else last
            last = d; c[d] += len(line)
    res[f] = c
print(f"{'day':10s} " + " ".join(f"{f[:14]:>14s}" for f in files) + "   (KiB)")
for d in days: print(f"{d} " + " ".join(f"{res[f][d]/1024:>14.0f}" for f in files))
