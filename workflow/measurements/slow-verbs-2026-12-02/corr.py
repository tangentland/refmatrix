import json, re, bisect, math, datetime as dt, collections
def t(ts): return dt.datetime.fromisoformat(ts).timestamp()
cut="2026-11-02T00:00:00"
ev=[]  # (epoch, kind)
for l in open("logs/dev-rmxd.log", errors="replace"):
    ts=l[:19]
    if ts<cut: continue
    if "watch flush" in l: ev.append((t(ts),"flush"))
    elif re.search(r"hook_writes drain: [1-9]", l): ev.append((t(ts),"hookdrain"))
    elif "ingest-progress" in l: ev.append((t(ts),"ingest"))
    elif "daemon starting" in l: ev.append((t(ts),"start"))
    elif "periodic flush" in l or "facts.log compact" in l: ev.append((t(ts),"compact"))
ev.sort(); times=[e[0] for e in ev]
def near(start,end,pre):
    i=bisect.bisect_left(times,start-pre); j=bisect.bisect_right(times,end+2)
    return collections.Counter(e[1] for e in ev[i:j])
rows=[json.loads(l) for l in open("logs/dev-query.log")]
def run(label, sel, pre=45):
    sel=[r for r in rows if r["ts"]>=cut and sel(r)]
    slow=[r for r in sel if r["latency_ms"]>=4500]; fast=[r for r in sel if r["latency_ms"]<4500]
    def frac(rs, kinds):
        if not rs: return None
        k=0
        for r in rs:
            end=t(r["ts"]); start=end-r["latency_ms"]/1000
            c=near(start,end,pre)
            if any(c[x] for x in kinds): k+=1
        return round(k/len(rs),2), len(rs)
    for kinds in (("flush",),("ingest",),("flush","ingest","hookdrain","compact","start")):
        print(f"{label:22s} slow(>=4.5s) vs fast, an rmxd event {kinds} within [start-{pre}s,end]: slow={frac(slow,kinds)} fast={frac(fast,kinds)}")
run("hook recall", lambda r: r["kind"]=="recall" and r.get("stdin_json"))
run("scan-prompt", lambda r: r["kind"]=="scan")
run("cli context", lambda r: r["kind"]=="context" and r["source"]=="context-replica", pre=45)
