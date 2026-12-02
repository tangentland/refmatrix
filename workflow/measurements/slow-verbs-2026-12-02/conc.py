import json, bisect, statistics, collections, math, datetime as dt
cut="2026-11-02T00:00:00"
def t(ts): return dt.datetime.fromisoformat(ts).timestamp()
rows=[]
for l in open("logs/dev-query.log"):
    r=json.loads(l)
    if r["ts"]>=cut and r["kind"] in ("recall","scan","context"): rows.append(r)
iv=[(t(r["ts"])-r["latency_ms"]/1000, t(r["ts"]), r) for r in rows]
iv.sort(key=lambda x:x[0])
starts=[x[0] for x in iv]
def pct(xs,p):
    xs=sorted(xs); return xs[max(0,min(len(xs)-1, math.ceil(p/100*len(xs))-1))]
def overlap(i):
    s,e,r=iv[i]; n=0
    j=bisect.bisect_left(starts, e)  # intervals starting before e
    for k in range(max(0,j-400), j):
        if k==i: continue
        s2,e2,_=iv[k]
        if e2>s and s2<e: n+=1
    return n
for kind in ("recall","scan"):
    bucket=collections.defaultdict(list)
    for i,(s,e,r) in enumerate(iv):
        if r["kind"]!=kind: continue
        n=overlap(i); b = "0" if n==0 else "1" if n==1 else "2-3" if n<=3 else "4+"
        bucket[b].append(r["latency_ms"]/1000)
    print(kind)
    for b in ("0","1","2-3","4+"):
        xs=bucket.get(b,[]); 
        if xs: print(f"  overlap={b:4s} n={len(xs):5d} p50={pct(xs,50):.2f} p95={pct(xs,95):.2f} max={max(xs):.1f}")
print("--- hook recall (stdin_json) only, overlap counted against ALL recall/scan/context rows")
bucket=collections.defaultdict(list)
for i,(s,e,r) in enumerate(iv):
    if r["kind"]!="recall" or not r.get("stdin_json"): continue
    n=overlap(i); b = "0" if n==0 else "1" if n==1 else "2+"
    bucket[b].append(r["latency_ms"]/1000)
for b in ("0","1","2+"):
    xs=bucket.get(b,[]); 
    if xs: print(f"  overlap={b:3s} n={len(xs):5d} p50={pct(xs,50):.2f} p95={pct(xs,95):.2f} max={max(xs):.1f}")
# paired: for each stdin recall, the scan row of the same session within 3 s
by_sess=collections.defaultdict(list)
for s,e,r in iv:
    if r["kind"] in("scan","recall") and r.get("session"): by_sess[r["session"]].append((s,e,r))
print("--- the 5 s budget: recall rows over 4.5 s ->", sum(1 for _,_,r in iv if r["kind"]=="recall" and r.get("stdin_json") and r["latency_ms"]>4500), "of", sum(1 for _,_,r in iv if r["kind"]=="recall" and r.get("stdin_json")))
