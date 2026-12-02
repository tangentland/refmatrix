import os, sys
ROOTS = {"dev":"/Users/tholley/claude_tools/refmatrix/.refmatrix","hub":"/Users/tholley/.refmatrix",
 "atldb":"/Users/tholley/github/atollogy/bdep/atldb/.refmatrix","atlftpd":"/Users/tholley/github/atollogy/bdep/atlftpd/.refmatrix",
 "cliquedb":"/Users/tholley/github/atollogy/bdep/cliquedb/.refmatrix","cliquet":"/Users/tholley/github/atollogy/bdep/cliquet/.refmatrix",
 "orderly":"/Users/tholley/github/atollogy/bdep/orderly/.refmatrix","viascope":"/Users/tholley/github/atollogy/bdep/viascope/.refmatrix"}
def dsize(p):
    t = n = 0
    for dp, dn, fn in os.walk(p):
        for f in fn:
            try: t += os.lstat(os.path.join(dp, f)).st_size; n += 1
            except OSError: pass
    return t, n
print(f"{'store':9s} {'datasets':>8s} {'manifests':>9s} {'_versions':>10s} {'_txn':>8s} {'_del':>8s} {'data':>8s}  (MiB)")
for s, root in ROOTS.items():
    vroot = os.path.join(root, "vectors"); nds = 0; tot = {"_versions": [0,0], "_transactions": [0,0], "_deletions": [0,0], "data": [0,0]}
    for dp, dn, fn in os.walk(vroot):
        if dp.endswith(".lance"):
            nds += 1
            for sub in tot:
                sp = os.path.join(dp, sub)
                if os.path.isdir(sp):
                    b, n = dsize(sp); tot[sub][0] += b; tot[sub][1] += n
    print(f"{s:9s} {nds:>8d} {tot['_versions'][1]:>9d} {tot['_versions'][0]/1048576:>10.1f} {tot['_transactions'][0]/1048576:>8.1f} {tot['_deletions'][0]/1048576:>8.1f} {tot['data'][0]/1048576:>8.1f}")
