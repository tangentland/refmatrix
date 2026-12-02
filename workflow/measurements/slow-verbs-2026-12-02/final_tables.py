import json, math, collections
CUT = "2026-11-02T00:00:00"          # 30 days before the newest row (2026-12-02T10:00)
def pct(xs, p):
    xs = sorted(xs); return xs[max(0, min(len(xs)-1, math.ceil(p/100*len(xs))-1))]
def line(label, xs, src_note=""):
    if not xs: return f"| {label} | 0 | - | - | - | - | - | {src_note} |"
    s = lambda v: f"{v/1000:.2f}"
    return (f"| {label} | {len(xs)} | {s(pct(xs,50))} | {s(pct(xs,95))} | {s(pct(xs,99))} | {s(max(xs))} | "
            f"{sum(x>25000 for x in xs)} | {src_note} |")
cli = collections.defaultdict(list); q = collections.defaultdict(list)
for fn in ("logs/dev-cli.log", "logs/home-cli.log"):
    for l in open(fn):
        r = json.loads(l)
        if r["ts"] < CUT or "latency_ms" not in r or not r.get("argv"): continue
        a = r["argv"]
        if a[:2] == ["memory", "recall"]: k = "memory recall"
        elif a[0] in ("context", "query", "ingest-gmd", "reingest", "ingest-status"): k = a[0]
        else: continue
        cli[(k, r.get("source"))].append(r["latency_ms"])
for fn in ("logs/dev-query.log", "logs/home-query.log"):
    for l in open(fn):
        r = json.loads(l)
        if r["ts"] < CUT: continue
        mode = ""
        if r["kind"] == "recall":
            mode = "hook (--stdin-json)" if r.get("stdin_json") else "session-start" if r.get("session_start") else "recent" if r.get("recent") else "query"
        q[(r["kind"], r["source"], mode)].append(r["latency_ms"])
print("| verb path (log, key) | n | p50 s | p95 s | p99 s | max s | over 25 s | note |\n|---|---|---|---|---|---|---|---|")
print(line("rmx_context, MCP route (query.log context / context-mcp)", q[("context","context-mcp","")], "daemon op, rerank budget 3 s"))
print(line("rmx context CLI twin (query.log context / context-replica)", q[("context","context-replica","")], "in-process snapshot read, no rerank"))
print(line("rmx context CLI twin (cli.log, source agent)", cli[("context","agent")]))
print(line("rmx_query, MCP route", [], "not logged (verbs.query writes no row)"))
print(line("rmx query CLI twin (query.log dsl / query-replica)", q[("dsl","query-replica","")]))
print(line("rmx query CLI twin (cli.log, source agent)", cli[("query","agent")]))
print(line("rmx_memory_recall, MCP route (query.log recall / memory-recall-mcp, query mode)", q[("recall","memory-recall-mcp","query")]))
print(line("rmx memory recall CLI, agent query (query.log memory-recall, query mode)", q[("recall","memory-recall","query")]))
print(line("rmx memory recall CLI, hook --stdin-json (query.log)", q[("recall","memory-recall","hook (--stdin-json)")], "5 s hook budget"))
print(line("rmx memory recall CLI, session-start (query.log)", q[("recall","memory-recall","session-start")]))
print(line("rmx memory recall CLI (cli.log, source agent)", cli[("memory recall","agent")]))
print(line("rmx memory recall CLI (cli.log, source hook)", cli[("memory recall","hook")]))
print(line("rmx_ingest, MCP route (enqueue)", [], "not logged"))
print(line("rmx ingest-gmd CLI twin, BLOCKING (cli.log, source agent)", cli[("ingest-gmd","agent")], "blocks to job end; the verb returns a job id"))
print(line("rmx ingest-gmd CLI, hook (cli.log, source hook)", cli[("ingest-gmd","hook")], "SessionStart bridge"))
print(line("rmx reingest CLI, BLOCKING (cli.log, source agent)", cli[("reingest","agent")]))
