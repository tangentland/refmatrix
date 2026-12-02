import re, os, datetime, sys
ROOTS = {"dev":"/Users/tholley/claude_tools/refmatrix/.refmatrix","hub":"/Users/tholley/.refmatrix",
 "atldb":"/Users/tholley/github/atollogy/bdep/atldb/.refmatrix","atlftpd":"/Users/tholley/github/atollogy/bdep/atlftpd/.refmatrix",
 "cliquedb":"/Users/tholley/github/atollogy/bdep/cliquedb/.refmatrix","cliquet":"/Users/tholley/github/atollogy/bdep/cliquet/.refmatrix",
 "orderly":"/Users/tholley/github/atollogy/bdep/orderly/.refmatrix","viascope":"/Users/tholley/github/atollogy/bdep/viascope/.refmatrix"}
pat = re.compile(r'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d) facts\.log compacted (\d+) -> (\d+) bytes \(entity=(\d+) link=(\d+)')
floor_pat = re.compile(r'facts\.log compaction reclaimed (\d+) bytes \(([\d.]+)%\)')
now = datetime.datetime.now()
for store, root in ROOTS.items():
    ev = []; floors = 0; nofloor_prod = 0
    try:
        with open(os.path.join(root, "rmxd.log"), errors="replace") as f:
            for line in f:
                m = pat.match(line)
                if m:
                    ev.append((datetime.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S"), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))))
                if "floor set to" in line: floors += 1
    except FileNotFoundError: pass
    fsize = os.path.getsize(os.path.join(root, "facts.log"))
    fl = os.path.join(root, "factslog.floor")
    floor = int(open(fl).read().strip() or 0) if os.path.exists(fl) else None
    print(f"== {store}: facts.log={fsize/1048576:.0f}MiB floor={None if floor is None else round(floor/1048576)}MiB compactions_logged={len(ev)} floor_set_lines={floors}")
    if ev:
        first, last = ev[0], ev[-1]
        print(f"   first {first[0]} {first[1]/1048576:.0f}->{first[2]/1048576:.0f}MiB ; last {last[0]} {last[1]/1048576:.0f}->{last[2]/1048576:.0f}MiB (entity={last[3]} link={last[4]})")
        # regrowth per day between consecutive compactions within the last 14 days
        grows = []
        for a, b in zip(ev, ev[1:]):
            dt = (b[0] - a[0]).total_seconds()
            if dt > 0 and (now - b[0]).days <= 14: grows.append((b[1] - a[2], dt))
        if grows:
            tot_b = sum(g for g,_ in grows); tot_t = sum(t for _,t in grows)
            print(f"   regrowth over last 14d: {tot_b/1048576:.0f}MiB in {tot_t/86400:.1f}d = {tot_b/1048576/(tot_t/86400):.1f} MiB/day across {len(grows)} intervals")
        n14 = [e for e in ev if (now - e[0]).days <= 14]
        print(f"   compactions in last 14d: {len(n14)}; bytes rewritten: {sum(e[2] for e in n14)/1048576:.0f}MiB; reclaimed: {sum(e[1]-e[2] for e in n14)/1048576:.0f}MiB")
