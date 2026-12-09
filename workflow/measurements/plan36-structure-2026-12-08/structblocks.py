"""meas-struct arm 2 (L616 (2)): event-time structure blocks of the files touched at an event, on
two row sets, pre-registered in `plan36-structure-2026-12-08.md#prereg`.

Why: the user proposed a tldr map or a GMD outline of the files being worked on, and "context in
relational form". An SA-3 miss is a caller or sibling the author did not check; a doc-edit lint
failure is a link to a target the author did not have in view. Would a block built from the
touched files have named it, against the touched files' names, which the author has for free?

How: per event, the touched files in their pre-registered order; each block is filled line by
line to 1, 2 and 4 KB (the lesson block's header bytes counted, stop at the first line that does
not fit). Blocks: N (the touched paths, the baseline), T (`tldr extract` of each touched code
file: definitions and its intra-file calls), O (GMD outline of each touched .md: headings,
anchors, `rel:` edges), T and O each in gist form and relational form (one typed edge per line).
Reach: the block names a row target. File contents come from git blobs at the event's tree
(`git show`), written under a scratch dir for `tldr`; nothing reads a live store. Prints ids,
counts, bytes and p-values only. Usage: structblocks.py <scratch dir> run | report
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SCR = Path(sys.argv[1])
BUDGETS = (1024, 2048, 4096)
HEADER = len("Lessons for this brief's areas (gist, id):\n".encode())  # arms.HEADER, the same bytes
CODE_EXT = (".py", ".ts", ".js")
ARMS = ("N", "T-gist", "T-rel", "O-gist", "O-rel")


def git(*a, ok=True) -> str:
    r = subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True)
    if r.returncode != 0 and not ok:
        raise SystemExit(f"git {' '.join(a)}: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else ""


@lru_cache(None)
def blob(sha: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{sha}:{path}"], capture_output=True)
    return r.stdout.decode(errors="replace") if r.returncode == 0 else None


# ---------------------------------------------------------------- tldr map
@lru_cache(None)
def tldr_facts(sha: str, path: str, content: str):
    """[(qualname, [callees])] in line order, from `tldr extract` of the file's content."""
    f = SCR / "blobs" / sha[:12] / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content)
    r = subprocess.run(["tldr", "extract", str(f)], capture_output=True, text=True, cwd=str(f.parent))
    if r.returncode != 0:
        print(f"tldr extract failed: {sha[:8]} {path}: {r.stderr.strip()[:120]}", file=sys.stderr)
        return []
    d = json.loads(r.stdout)
    calls = (d.get("call_graph") or {}).get("calls") or {}
    defs = []
    for fn in d.get("functions", []):
        defs.append((fn.get("line_number", 0), fn["name"], calls.get(fn["name"], [])))
    for c in d.get("classes", []):
        defs.append((c.get("line_number", 0), c["name"], []))
        for m in c.get("methods", []):
            nm = m["name"] if isinstance(m, dict) else str(m)
            ln = m.get("line_number", c.get("line_number", 0)) if isinstance(m, dict) else c.get("line_number", 0)
            defs.append((ln, f"{c['name']}.{nm}", calls.get(nm, [])))
    return [(q, cs) for _, q, cs in sorted(defs, key=lambda x: (x[0], x[1]))]


def tldr_lines(sha, files, content_of, form):
    """[(line bytes, named set)]. A name (path, q) is named by its definition line and by a call
    line naming it as a callee in the same file."""
    out = []
    for p in files:
        if not p.endswith(CODE_EXT):
            continue
        c = content_of(p)
        if c is None:
            continue
        facts = tldr_facts(sha, p, c)
        if form == "gist":
            out.append((f"{p}\n".encode(), set()))
            for q, cs in facts:
                s = f"  {q}" + (f" -> {', '.join(cs)}" if cs else "")
                out.append(((s + "\n").encode(), {(p, q)} | {(p, x) for x in cs}))
        else:
            for q, cs in facts:
                out.append((f"{p} defines {q}\n".encode(), {(p, q)}))
                for x in cs:
                    out.append((f"{q} calls {x}\n".encode(), {(p, x)}))
    return out


# ---------------------------------------------------------------- GMD outline
HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*\{#([^}\s]+)\}\s*$")
INLINE = re.compile(r"\{#([^}\s]+)\}\s*$")
RELL = re.compile(r"^rel:\s*([\w-]+)\s*->\s*\[\[([^\]\n|]+)")


def fm(text: str, key: str):
    m = re.search(rf"^{key}:\s*\"?([^\"\n]+)\"?\s*$", text.split("\n---", 1)[0] if text.startswith("---") else "", re.M)
    return m.group(1).strip() if m else None


def norm(t: str) -> str:
    return t.strip().removeprefix("refmatrix/")


def doc_ids(path: str, text: str | None) -> set[str]:
    """The ids a wikilink may use for the file: frontmatter id and name, the stem, and a skill's
    directory name."""
    ids = {Path(path).stem}
    if path.endswith("SKILL.md"):
        ids.add(Path(path).parent.name)
    if text:
        for k in ("id", "name"):
            v = fm(text, k)
            if v:
                ids.add(norm(v))
    return ids


def outline_lines(files, content_of, form):
    """[(line bytes, named set)]. Named: `doc:<id>` for a doc's header, `<id>#<anchor>` for an
    anchor, the raw target of a `rel:` edge (`<doc>` and `<doc>#<anchor>`)."""
    out = []
    for p in files:
        if not p.endswith(".md"):
            continue
        t = content_of(p)
        if t is None:
            continue
        did = norm(fm(t, "id") or Path(p).stem)
        ids = doc_ids(p, t)
        body = t.split("\n---", 1)[1] if t.startswith("---") and "\n---" in t else t
        if form == "gist":
            out.append((f"{p} ({did})\n".encode(), {f"doc:{i}" for i in ids}))
        owner = did
        infence = False
        for line in body.splitlines():
            if line.startswith("```"):
                infence = not infence
                continue
            if infence:
                continue
            m = HEAD.match(line)
            if m:
                owner = f"{did}#{m.group(3)}"
                named = {owner} | {f"{i}#{m.group(3)}" for i in ids}
                s = f"  {m.group(1)} {m.group(2)} {{#{m.group(3)}}}" if form == "gist" else \
                    f"{owner} heading {m.group(2)}"
                out.append(((s + "\n").encode(), named))
                continue
            r = RELL.match(line)
            if r:
                tgt = norm(r.group(2))
                s = f"  rel: {r.group(1)} -> [[{tgt}]]" if form == "gist" else f"{owner} {r.group(1)} {tgt}"
                out.append(((s + "\n").encode(), {f"rel:{tgt}", f"rel:{tgt.split('#')[0]}"}))
                continue
            a = INLINE.search(line)
            if a and not line.lstrip().startswith("#"):
                owner = f"{did}#{a.group(1)}"
                named = {owner} | {f"{i}#{a.group(1)}" for i in ids}
                s = f"  {{#{a.group(1)}}}" if form == "gist" else f"{did} has {owner}"
                out.append(((s + "\n").encode(), named))
    return out


def names_lines(files):
    return [(f"{p}\n".encode(), {f"path:{p}", f"doc:{Path(p).stem}"}) for p in files]


def fill(lines, b):
    used, named, n = HEADER, set(), 0
    for bs, nm in lines:
        if used + len(bs) > b:
            break
        used += len(bs)
        named |= nm
        n += 1
    return named, used, n


# ---------------------------------------------------------------- reach
def sa3_hit(named: set, targets: list[str], idmap: dict) -> bool:
    for t in targets:
        if "::" in t:
            p, q = t.split("::", 1)
            if (p, q) in named or (p, q.rsplit(".", 1)[-1]) in named:
                return True
        else:
            if f"path:{t}" in named:
                return True
            for i in idmap.get(t, ()):
                if f"rel:{i}" in named or f"doc:{i}" in named:
                    return True
    return False


def lint_hit(named: set, target: str, err_doc_ids: set[str]) -> bool:
    t = norm(target)
    if t.startswith("#"):
        return any(f"{i}{t}" in named or f"rel:{i}{t}" in named for i in err_doc_ids)
    if "#" in t:
        return t in named or f"rel:{t}" in named
    return f"doc:{t}" in named or f"rel:{t}" in named


# ---------------------------------------------------------------- rows
def read_tsv(name):
    return [l.rstrip("\n").split("\t") for l in open(HERE / name) if l.strip() and not l.startswith("#")]


def landed(path: str, ts: str) -> tuple[str | None, str | None]:
    """The first first-parent master commit at or after ts whose tree holds path."""
    iso = ts.replace("Z", "+00:00")
    shas = git("rev-list", "--first-parent", "--reverse", f"--since={iso}", "master").split()
    for s in shas:
        c = blob(s, path)
        if c is not None:
            return s, c
    return None, None


def run():
    res = {"sa3": [], "lint": []}
    for r in read_tsv("sa3-rows.tsv"):
        unit, members, base, head, fix, touched, targets = r[0], r[1].split(","), r[2], r[3], r[4], r[5].split(","), r[6].split(",")
        head = git("rev-parse", head).strip()
        content_of = lambda p, h=head: blob(h, p)
        idmap = {t: doc_ids(t, blob(head, t) or blob(git("rev-parse", fix).strip(), t)) for t in targets if t.endswith(".md")}
        lines = {"N": names_lines(touched), "T-gist": tldr_lines(head, touched, content_of, "gist"),
                 "T-rel": tldr_lines(head, touched, content_of, "rel"),
                 "O-gist": outline_lines(touched, content_of, "gist"), "O-rel": outline_lines(touched, content_of, "rel")}
        v = {}
        for arm, ls in lines.items():
            for b in BUDGETS:
                named, used, n = fill(ls, b)
                v[f"{arm}-{b}"] = {"hit": sa3_hit(named, targets, idmap), "bytes": used, "lines": n, "avail": len(ls)}
        res["sa3"].append({"id": unit, "members": members, "v": v})
        print(f"sa3 {unit}: " + " ".join(f"{a}={''.join('1' if v[f'{a}-{b}']['hit'] else '0' for b in BUDGETS)}" for a in ARMS), file=sys.stderr)
    for r in read_tsv("lint-rows.tsv"):
        rid, stem, ts, code, path, broken, fixed, touched = r[:8]
        touched = touched.split(",")
        cache = {}

        def content_of(p, path=path, broken=broken, fixed=fixed, ts=ts):
            if p not in cache:
                s, c = landed(p, ts)
                if c is not None and p == path and f"[[{fixed}]]" in c:
                    c = c.replace(f"[[{fixed}]]", f"[[{broken}]]", 1)
                cache[p] = c
            return cache[p]
        err = content_of(path)
        err_ids = {norm(fm(err, "id") or Path(path).stem)} if err else {Path(path).stem}
        lines = {"N": names_lines(touched), "T-gist": tldr_lines("lint" + rid[-8:], touched, content_of, "gist"),
                 "T-rel": tldr_lines("lint" + rid[-8:], touched, content_of, "rel"),
                 "O-gist": outline_lines(touched, content_of, "gist"), "O-rel": outline_lines(touched, content_of, "rel")}
        v = {}
        for arm, ls in lines.items():
            for b in BUDGETS:
                named, used, n = fill(ls, b)
                v[f"{arm}-{b}"] = {"hit": lint_hit(named, fixed, err_ids), "bytes": used, "lines": n, "avail": len(ls)}
        res["lint"].append({"id": rid, "v": v, "err_doc_found": err is not None})
        print(f"lint {rid}: " + " ".join(f"{a}={''.join('1' if v[f'{a}-{b}']['hit'] else '0' for b in BUDGETS)}" for a in ARMS), file=sys.stderr)
    json.dump(res, open(SCR / "struct-results.json", "w"), indent=1)
    report(res)


# ---------------------------------------------------------------- tests
def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def holm(tests):
    order = sorted(range(len(tests)), key=lambda i: tests[i][1])
    m, out, stop = len(tests), {}, False
    for rank, i in enumerate(order):
        name, p, ahead = tests[i]
        bar = 0.05 / (m - rank)
        rej = (not stop) and p < bar
        if not rej:
            stop = True
        out[name] = (p, bar, rej, rej and ahead)
    return out


def report(res):
    reach = {}
    for rs, rows in res.items():
        for r in rows:
            for k, x in r["v"].items():
                reach.setdefault((rs, k), set())
                if x["hit"]:
                    reach[(rs, k)].add(r["id"])
    for rs, rows in res.items():
        n = len(rows)
        print(f"== {rs}: {n} rows; reach (Wilson 95%), median bytes / lines in block / lines available")
        for arm in ARMS:
            cells = []
            for b in BUDGETS:
                k = len(reach[(rs, f"{arm}-{b}")])
                lo, hi = wilson(k, n)
                by = sorted(r["v"][f"{arm}-{b}"]["bytes"] for r in rows)
                ln = sorted(r["v"][f"{arm}-{b}"]["lines"] for r in rows)
                av = sorted(r["v"][f"{arm}-{b}"]["avail"] for r in rows)
                cells.append(f"{b // 1024}K {k}/{n} [{lo:.2f},{hi:.2f}] {by[n // 2]}B/{ln[n // 2]}/{av[n // 2]}")
            print(f"  {arm:7s} " + "; ".join(cells))
            print(f"          4K rows: {sorted(reach[(rs, f'{arm}-4096')])}")

    def pair(rs, a1, a2, b):
        x, y = reach[(rs, f"{a1}-{b}")], reach[(rs, f"{a2}-{b}")]
        return len(x - y), len(y - x), mcnemar(len(x - y), len(y - x)), x, y
    print()
    print("== GATE family (pre-registered), Holm at 0.05: gist block vs N, 2 and 4 KB, both row sets")
    fam = [(f"{rs} {blk}-gist vs N {b // 1024}K", rs, f"{blk}-gist", "N", b)
           for rs in ("sa3", "lint") for blk in ("T", "O") for b in (2048, 4096)]
    tests, det = [], {}
    for name, rs, a1, a2, b in fam:
        bb, cc, p, x, y = pair(rs, a1, a2, b)
        tests.append((name, p, bb > cc))
        det[name] = (len(x), len(y), bb, cc, len(x & y))
    h = holm(tests)
    for name, *_ in fam:
        p, bar, rej, ok = h[name]
        nx, ny, bb, cc, com = det[name]
        print(f"  {name}: {nx} vs {ny}; first only {bb}, second only {cc}, both {com}; p = {p:.5f}, bar {bar:.4f} -> "
              f"{'PASS' if ok else ('rejected, wrong direction' if rej else 'not rejected')}")
    passed = {blk: any(h[f'{rs} {blk}-gist vs N {b // 1024}K'][3] for rs in ('sa3', 'lint') for b in (2048, 4096))
              for blk in ("T", "O")}
    print("== DECISION: " + "; ".join(f"{'tldr map' if k == 'T' else 'GMD outline'} {'PASSES' if v else 'does not pass'}"
                                     for k, v in passed.items()) + "; rmx context bundle not run (see the doc)")
    print()
    print("== Reported, not gated (Holm at 0.05 within this family): relational vs N, relational vs gist")
    fam2 = [(f"{rs} {blk}-rel vs N {b // 1024}K", rs, f"{blk}-rel", "N", b)
            for rs in ("sa3", "lint") for blk in ("T", "O") for b in (2048, 4096)] + \
           [(f"{rs} {blk}-rel vs {blk}-gist {b // 1024}K", rs, f"{blk}-rel", f"{blk}-gist", b)
            for rs in ("sa3", "lint") for blk in ("T", "O") for b in (2048, 4096)]
    tests, det = [], {}
    for name, rs, a1, a2, b in fam2:
        bb, cc, p, x, y = pair(rs, a1, a2, b)
        tests.append((name, p, bb > cc))
        det[name] = (len(x), len(y), bb, cc, len(x & y))
    h = holm(tests)
    for name, *_ in fam2:
        p, bar, rej, ok = h[name]
        nx, ny, bb, cc, com = det[name]
        print(f"  {name}: {nx} vs {ny}; first only {bb}, second only {cc}, both {com}; p = {p:.5f}, bar {bar:.4f} -> "
              f"{'rejected, first ahead' if ok else ('rejected, second ahead' if rej else 'not rejected')}")
    print()
    print("== per row: N | T-gist | T-rel | O-gist | O-rel (1/2/4K)")
    for rs, rows in res.items():
        for r in rows:
            print(f"  {rs} {r['id']} | " + " | ".join(
                "".join("1" if r["v"][f"{a}-{b}"]["hit"] else "0" for b in BUDGETS) for a in ARMS))


if __name__ == "__main__":
    if sys.argv[2] == "run":
        run()
    else:
        report(json.load(open(SCR / "struct-results.json")))
