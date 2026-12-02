import json, time, sys, hashlib
from pathlib import Path
from refmatrix import daemon as dm
from refmatrix.verbs import payload_context
ROOT=Path("/Users/tholley/claude_tools/refmatrix/.refmatrix")
rows=[json.loads(l) for l in open(sys.argv[1])]
rows=[r for r in rows if r["kind"]=="context" and r["source"]=="context-mcp"]
out=open(sys.argv[2],"a")
for rep in range(2):
    for r in rows:
        ref=r["body"]
        t0=time.perf_counter(); res=dm.call(ROOT,"context",payload_context(ref,degree=1),timeout=60,retries=0); dt=time.perf_counter()-t0
        w=[]
        if res.get("ok"):
            body=res["result"].get("body"); 
            try: w=json.loads(body).get("warnings") or []
            except Exception: pass
        out.write(json.dumps({"id":hashlib.sha256(ref.encode()).hexdigest()[:6],"len":len(ref),"words":len(ref.split()),"logged_s":round(r["latency_ms"]/1000,2),"replay_s":round(dt,2),"rep":rep,"warn":[x[:40] for x in w],"ok":res.get("ok")})+"\n"); out.flush()
