"""SA-3 rows, mechanically: each finding record whose question names SA-3, with its report's
range (base..head) and a non-merge fix commit. Targets = what the fix changed outside the event:
code/doc files the fix changed that the range did not touch (file targets), and for .py files
the range did touch, the qualnames whose old lines the fix changed minus those the range's diff
changed (qualname targets). Prints rows.tsv lines: id, base, head, fix, touched (by lines
changed desc), targets."""
import ast, re, subprocess, sys
from pathlib import Path
REPO = Path(sys.argv[1])
def git(*a, ok=True):
    r = subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""
GEN = {".claude/rmx-instructions.json", ".claude/rmx-instructions.prefilter", ".claude/settings.json",
       ".claude/rmx-hooks.json", "src/refmatrix/templates/VERSIONS.json"}
BOOK = {"workflow/bug_registry.md", "workflow/plan-of-plans.md", "workflow/deferral_registry.md",
        "workflow/test_mock_registry.md", "workflow/spec-lessons.md"}
def target_file(p):
    if p in GEN or p.startswith("tests/") or p == "handoff.md":
        return False
    if p.startswith("workflow/"):
        return p.count("/") == 1 and p.endswith(".md") and p not in BOOK
    return True
rep = {}
for p in (REPO / "workflow/bullshit").rglob("*.md"):
    t = p.read_text(errors="replace")[:3000]
    m = re.search(r"^id: (\S+)", t, re.M)
    if m: rep[m.group(1)] = t
def quals(src):
    """[(start, end, qualname)] for every def/class, innermost last."""
    out = []
    try: tree = ast.parse(src)
    except Exception: return out
    def walk(n, pre):
        for c in ast.iter_child_nodes(n):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = pre + c.name
                out.append((c.lineno, c.end_lineno, q))
                walk(c, q + ".")
            else:
                walk(c, pre)
    walk(tree, "")
    return out
def enclosing(qs, line):
    best = None
    for s, e, q in qs:
        if s <= line <= e and (best is None or s >= best[0]):
            best = (s, q)
    return best[1] if best else None
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)
def changed_quals(a, b, path, side):
    d = git("diff", "-U0", a, b, "--", path)
    sha = a if side == "old" else b
    src = git("show", f"{sha}:{path}")
    qs = quals(src)
    out = set()
    for m in HUNK.finditer(d):
        s, n = (int(m.group(1)), int(m.group(2) or 1)) if side == "old" else (int(m.group(3)), int(m.group(4) or 1))
        lines = range(s, s + n) if n else [s]
        for ln in lines:
            q = enclosing(qs, ln)
            if q: out.add(q)
    return out
drops = []
for f in sorted((REPO / "workflow/bullshit/findings").glob("*.md")):
    t = f.read_text()
    q = re.search(r"^question: (.*)$", t, re.M)
    if not q or "SA-3" not in q.group(1): continue
    g = lambda k: (re.search(rf"^{k}: (.*)$", t, re.M) or [None, ""])[1]
    rid = re.search(r"^# (\S+)", t, re.M).group(1)
    rpt = re.search(r"\[\[([^\]#|]+)", g("report"))
    mm = re.search(r"`?([0-9a-f]{7,40})\.\.([0-9a-f]{7,40})`?", rep.get(rpt.group(1) if rpt else "", ""))
    if not mm: drops.append((rid, "no range")); continue
    base, head = git("rev-parse", mm.group(1)).strip(), git("rev-parse", mm.group(2)).strip()
    fx = re.search(r"fixed\s+`?([0-9a-f]{8,40})`?", g("evidence"))
    if not base or not head: drops.append((rid, "range not in history")); continue
    if not fx: drops.append((rid, "no fix sha")); continue
    fix = git("rev-parse", fx.group(1)).strip()
    if not fix: drops.append((rid, "fix not in history")); continue
    if len(git("rev-list", "--parents", "-1", fix).split()) > 2: drops.append((rid, "fix is a merge")); continue
    if subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor", fix, head]).returncode == 0:
        drops.append((rid, "fix inside the range")); continue
    num = [l.split("\t") for l in git("diff", "--numstat", base, head).splitlines() if l.count("\t") == 2]
    touched = [p for a, b, p in sorted(num, key=lambda x: (-(int(x[0]) if x[0].isdigit() else 0) - (int(x[1]) if x[1].isdigit() else 0), x[2])) if "=>" not in p]
    ts = set(touched)
    fixfiles = git("show", "--name-only", "--format=", fix).split()
    tg = []
    for p in fixfiles:
        if not target_file(p): continue
        if p not in ts:
            tg.append(p)
        elif p.endswith(".py"):
            fq = changed_quals(fix + "^", fix, p, "old")
            eq = changed_quals(base, head, p, "new")
            tg += [f"{p}::{x}" for x in sorted(fq - eq)]
    if not tg: drops.append((rid, "no target outside the event")); continue
    print("\t".join([rid, base[:8], head[:8], fix[:8], ",".join(touched), ",".join(tg)]))
for r, why in drops:
    print(f"# drop {r}: {why}", file=sys.stderr)
