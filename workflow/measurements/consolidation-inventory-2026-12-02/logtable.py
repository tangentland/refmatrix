import json, datetime, sys
d = json.load(open(sys.argv[1])); now = __import__("time").time()
def fd(t): return datetime.datetime.fromtimestamp(t).strftime("%m-%d") if t else "-"
rows = []
for k, r in d.items():
    store, rel = k.split(":", 1)
    span = ((r["last"] - r["first"]) / 86400) if r["first"] and r["last"] else None
    avg = (r["size"] / max(span, 1)) if span else None
    rows.append((store, rel, r["size"], r["lines"], fd(r["first"]), fd(r["last"]), span, avg, r["d7"]/7, r["d30"]/30))
def mb(x): return f"{x/1048576:.2f}" if x is not None else "-"
print(f"{'store':9s} {'file':32s} {'MiB':>8s} {'lines':>9s} {'first':>6s} {'last':>6s} {'span_d':>6s} {'avgMiB/d':>8s} {'7dMiB/d':>8s} {'30dMiB/d':>8s}")
for r in sorted(rows, key=lambda x: -x[2]):
    if sys.argv[2:] and r[0] not in sys.argv[2:]: continue
    print(f"{r[0]:9s} {r[1]:32s} {mb(r[2]):>8s} {r[3]:>9d} {r[4]:>6s} {r[5]:>6s} {(f'{r[6]:.0f}' if r[6] else '-'):>6s} {mb(r[7]):>8s} {mb(r[8]):>8s} {mb(r[9]):>8s}")
