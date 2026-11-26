import re, subprocess, sys, collections
def split_row(line):
    """Split a GMD table row on | outside backtick spans and not escaped (\\|)."""
    body = line.rstrip("\n").strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    cells, cur, tick, i = [], [], False, 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i+1] == "|":
            cur.append("|"); i += 2; continue
        if ch == "`": tick = not tick
        if ch == "|" and not tick:
            cells.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur).strip())
    return cells
ncells = __import__("collections").Counter()
rows = []
ids = collections.Counter()
bad = []
for line in open("workflow/bug_registry.md"):
    m = re.match(r"^\| (bug-\d+) \|", line)
    if not m: continue
    cells = split_row(line)
    bid = m.group(1); ids[bid] += 1; ncells[len(cells)] += 1
    if len(cells) != 8: print("cells", bid, len(cells), file=sys.stderr)
    seen, status = cells[-1], cells[-2]
    rows.append((bid, status, seen))
    if not re.fullmatch(r"\d+", seen): bad.append((bid, status, seen))
print("ncells", dict(ncells), file=sys.stderr)
print("rows", len(rows), "dupe ids", [k for k,v in ids.items() if v>1], file=sys.stderr)
print("bad seen", bad, file=sys.stderr)
out = []
for bid, status, seen in rows:
    d = subprocess.run(["git","log","--format=%ad","--date=short",f"-S| {bid} |","--","workflow/bug_registry.md"],capture_output=True,text=True,check=True).stdout.strip().splitlines()
    if not d:  # row added inside a merge commit: -S skips merge diffs unless -m
        d = subprocess.run(["git","log","-m","--format=%ad","--date=short",f"-S| {bid} |","--","workflow/bug_registry.md"],capture_output=True,text=True,check=True).stdout.strip().splitlines()
        print("merge-added", bid, d[-1] if d else None, file=sys.stderr)
    added = d[-1] if d else "UNKNOWN"
    try: s = int(re.match(r"\d+", seen).group())
    except Exception: s = None
    inpop = (s is not None and s >= 2) or (added != "UNKNOWN" and added >= "2026-10-20")
    out.append((bid, added, seen, status, inpop))
with open(sys.argv[1], "w") as f:
    f.write("id\tadded\tseen\tstatus\n")
    for bid, added, seen, status, inpop in out:
        if inpop: f.write(f"{bid}\t{added}\t{seen}\t{status}\n")
print("unknown dates", [o[0] for o in out if o[1]=="UNKNOWN"], file=sys.stderr)
print("population", sum(o[4] for o in out), file=sys.stderr)
