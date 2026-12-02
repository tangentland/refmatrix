import os, re, sys, json, time, collections, datetime
ROOTS = {
 "dev": "/Users/tholley/claude_tools/refmatrix/.refmatrix",
 "hub": "/Users/tholley/.refmatrix",
 "atldb": "/Users/tholley/github/atollogy/bdep/atldb/.refmatrix",
 "atlftpd": "/Users/tholley/github/atollogy/bdep/atlftpd/.refmatrix",
 "cliquedb": "/Users/tholley/github/atollogy/bdep/cliquedb/.refmatrix",
 "cliquet": "/Users/tholley/github/atollogy/bdep/cliquet/.refmatrix",
 "orderly": "/Users/tholley/github/atollogy/bdep/orderly/.refmatrix",
 "viascope": "/Users/tholley/github/atollogy/bdep/viascope/.refmatrix",
}
LOGS = ["cli.log","query.log","recall-events.jsonl","rmxd.log","sync.log","helix.log","hook_failures.jsonl","learn.queue.jsonl",
        "session-indexer.stdout.log","session-indexer.stderr.log","daemon.stderr.log","daemon.stdout.log","rmxd.stderr","hub.log","curator.queue",
        "stm/hook_failures.jsonl","instructions/ledger.jsonl","agents/launches.jsonl","switches/flips.jsonl","by-pid/_errors.jsonl","refine/queue.jsonl",
        "compact.log","curator.last-embed.log","curator.last-ingest.log"]
iso = re.compile(rb'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)')
jts = re.compile(rb'"ts": "(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)')
jtn = re.compile(rb'"ts": ([0-9]{9,10}(?:\.[0-9]+)?)')
def parse(line):
    m = iso.match(line) or jts.search(line[:400])
    if m: return datetime.datetime.strptime(m.group(1).decode(), "%Y-%m-%dT%H:%M:%S").timestamp()
    m = jtn.search(line[:400])
    if m: return float(m.group(1))
    return None
now = time.time(); out = {}
for store, root in ROOTS.items():
    for rel in LOGS:
        p = os.path.join(root, rel)
        if not os.path.isfile(p): continue
        st = os.stat(p)
        rec = {"size": st.st_size, "mtime": st.st_mtime, "birth": getattr(st, "st_birthtime", None), "lines": 0, "first": None, "last": None, "d7": 0, "d14": 0, "d30": 0, "perday": {}}
        if st.st_size > 0:
            daybytes = collections.Counter(); last_ts = None
            with open(p, "rb") as f:
                for line in f:
                    rec["lines"] += 1
                    ts = parse(line)
                    if ts is None: ts = last_ts
                    if ts is None: continue
                    last_ts = ts
                    if rec["first"] is None: rec["first"] = ts
                    rec["last"] = ts
                    age = now - ts
                    n = len(line)
                    if age <= 7*86400: rec["d7"] += n
                    if age <= 14*86400: rec["d14"] += n
                    if age <= 30*86400: rec["d30"] += n
        out[f"{store}:{rel}"] = rec
json.dump(out, open(sys.argv[1], "w"))
print("files", len(out))
