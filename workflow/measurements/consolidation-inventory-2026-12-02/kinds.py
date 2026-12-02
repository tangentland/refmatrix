import json, collections, sys
p, fields = sys.argv[1], sys.argv[2].split(",")
c = collections.Counter(); b = collections.Counter(); keys = collections.Counter(); keyb = collections.Counter()
with open(p, "rb") as f:
    for line in f:
        try: r = json.loads(line)
        except Exception: c["<unparsed>"] += 1; b["<unparsed>"] += len(line); continue
        k = tuple(str(r.get(x)) for x in fields); c[k] += 1; b[k] += len(line)
        for kk, vv in r.items(): keyb[kk] += len(json.dumps(vv))
for k, n in sorted(c.items(), key=lambda kv: -b[kv[0]])[:12]: print(k, "n=", n, "bytes=", b[k], f"avg={b[k]//n}")
print("top fields by bytes:", [(k, v) for k, v in keyb.most_common(8)])
