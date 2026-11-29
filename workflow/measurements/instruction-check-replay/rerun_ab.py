"""L314 (a)/(b): re-run self-audit-section and seen-failing over the replay's merges with the
ruled forms; also seen-failing with the table form off, to count what the table row clears."""
import json, os, subprocess, sys
sys.path.insert(0, "/Volumes/littlebig/refmatrix-green-i1e/src")
from refmatrix import checks
from pathlib import Path
SP = sys.argv[1]; RP = Path(SP + "/rp")
d = json.load(open(SP + "/replay.json"))
out = {"self-audit-section": [], "seen-failing": [], "seen-failing-no-table": [], "build": 0,
       "merges": 0}
orig = checks._table_row_with_e_line
for c in d["commits"]:
    if c["event"] != "merge":
        continue
    out["merges"] += 1
    ctx = checks.head_context(RP, c["sha"])
    try:
        os.environ.update(ctx.env())
        env = checks._Env.from_environ(RP)
        if checks._range_summaries(env):
            out["build"] += 1
        date = subprocess.run(["git", "-C", str(RP), "log", "-1", "--format=%cd",
                               "--date=short", c["sha"]], capture_output=True, text=True).stdout.strip()
        for cid in ("self-audit-section", "seen-failing"):
            p = checks.run_builtin(cid, RP)
            if p:
                out[cid].append((c["sha"][:8], date, p[:3]))
        checks._table_row_with_e_line = lambda *a: False
        try:
            p = checks.run_builtin("seen-failing", RP)
        finally:
            checks._table_row_with_e_line = orig
        if p:
            out["seen-failing-no-table"].append((c["sha"][:8], date))
    finally:
        ctx.close()
json.dump(out, open(SP + "/rerun_ab.json", "w"), indent=1)
after = lambda L: sum(1 for x in L if x[1] >= "2026-11-15")
print({"merges": out["merges"], "build": out["build"],
       "self-audit": (len(out["self-audit-section"]), after(out["self-audit-section"])),
       "seen": (len(out["seen-failing"]), after(out["seen-failing"])),
       "seen-no-table": (len(out["seen-failing-no-table"]), after(out["seen-failing-no-table"]))})
