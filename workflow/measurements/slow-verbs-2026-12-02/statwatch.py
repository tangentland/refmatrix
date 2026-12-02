import os, sys, time, json
R="/Users/tholley/claude_tools/refmatrix/.refmatrix/"
names=["facts.log","adjacency.cache.json","catalog.read.duckdb","catalog.B.duckdb"]
last={}; end=time.time()+float(sys.argv[2]); out=open(sys.argv[1],"a")
while time.time()<end:
    for n in names:
        try: st=os.stat(R+n); cur=(st.st_size, round(st.st_mtime,1))
        except OSError: cur=None
        if last.get(n)!=cur:
            out.write(json.dumps({"t":time.strftime("%H:%M:%S"),"f":n,"size":cur[0] if cur else None,"mtime":time.strftime("%H:%M:%S",time.localtime(cur[1])) if cur else None})+"\n"); out.flush(); last[n]=cur
    time.sleep(1)
