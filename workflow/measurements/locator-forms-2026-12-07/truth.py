"""meas-loc step 2: ground truth for every site (A1): `git blame --reverse --first-parent -w -M -C
<sha>..66ddc916` per file. A line blame carries to 66ddc916 survived, at blame's line and path. A
line whose last commit X is earlier was changed or removed by X's first-parent child N; the
`git diff -w -M -C -U0 X N` hunk that holds it is read, and the added line most like it
(difflib ratio >= PAIR_RATIO, ties to the nearest relative position) is its descendant, followed
by blame --reverse again from N; no such line: gone. At most CHAIN_MAX steps.

Also the pre-registered check of A1 on the `cli` split, and the two fallbacks it may call for
(F1 the literal, F2 forward blame -C -C over the base's `src/refmatrix/cli/`). Writes truth.jsonl
and check-cli.txt.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from common import BASE, CHAIN_MAX, PAIR_RATIO, REPO, SHAS, git, parsed, py_files, show

HDR = re.compile(r"^([0-9a-f]{40}) (\d+) (\d+)(?: \d+)?$")
_blame: dict = {}
_diff: dict = {}


def blame_rev(start: str, path: str) -> list[tuple[str, int, str]]:
    """Per line of `path` at `start` (1-based index - 1): (last commit, its line there, its path)."""
    key = (start, path)
    if key in _blame:
        return _blame[key]
    r = subprocess.run(["git", "-C", str(REPO), "blame", "--reverse", "--first-parent", "-w", "-M",
                        "-C", "--line-porcelain", f"{start}..{BASE}", "--", path],
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"blame {start} {path}: {r.stderr.strip()}")
    rows, cur = {}, None
    for ln in r.stdout.splitlines():
        if ln.startswith("\t"):
            rows[cur[2]] = (cur[0], cur[1], cur[3])
            continue
        m = HDR.match(ln)
        if m:
            cur = [m.group(1), int(m.group(2)), int(m.group(3)), path]
        elif ln.startswith("filename ") and cur:
            cur[3] = ln[9:]
    out = [rows[i] for i in sorted(rows)]
    _blame[key] = out
    return out


def blame_fwd(path: str, lo: str) -> list[tuple[str, int, str, bool]]:
    """Forward blame of `path` at BASE with boundary `lo` and -C -C: per BASE line (commit, its
    line in that commit, its path there, boundary?)."""
    r = subprocess.run(["git", "-C", str(REPO), "blame", "--first-parent", "-w", "-M", "-C", "-C",
                        "--line-porcelain", f"{lo}..{BASE}", "--", path],
                       capture_output=True, text=True, errors="replace")
    rows, cur = [], None
    for ln in r.stdout.splitlines():
        if ln.startswith("\t"):
            rows.append(tuple(cur))
            continue
        m = HDR.match(ln)
        if m:
            cur = [m.group(1), int(m.group(2)), path, False]
        elif ln.startswith("filename ") and cur:
            cur[2] = ln[9:]
        elif ln == "boundary" and cur:
            cur[3] = True
    return rows


CHAIN = git("rev-list", "--first-parent", "--reverse", f"{SHAS[2000]}^..{BASE}").split()
NEXT = {c: CHAIN[i + 1] for i, c in enumerate(CHAIN[:-1])}


def diff_sections(x: str, n: str) -> dict:
    """old path -> (new path or None if deleted, [(a, b, c, d, minus, plus)])."""
    key = (x, n)
    if key in _diff:
        return _diff[key]
    out = git("diff", "-w", "-M", "-C", "-U0", "--no-color", "--no-ext-diff", x, n, "--",
              "src/")
    secs, cur, hunk = {}, None, None
    for ln in out.splitlines():
        if ln.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", ln)
            cur = {"old": m.group(1), "new": m.group(2), "hunks": [], "copy": False, "del": False}
            secs.setdefault(cur["old"], []).append(cur)
            hunk = None
        elif cur is None:
            continue
        elif ln.startswith("copy from "):
            cur["copy"] = True
        elif ln.startswith("deleted file"):
            cur["del"] = True
        elif ln.startswith("@@ "):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", ln)
            a, b, c, d = (int(m.group(1)), int(m.group(2) or 1), int(m.group(3)),
                          int(m.group(4) or 1))
            hunk = [a, b, c, d, [], []]
            cur["hunks"].append(hunk)
        elif hunk is not None and ln.startswith("-") and not ln.startswith("--- "):
            hunk[4].append(ln[1:])
        elif hunk is not None and ln.startswith("+") and not ln.startswith("+++ "):
            hunk[5].append(ln[1:])
    _diff[key] = secs
    return secs


def old_line_text(x: str, path: str, line: int) -> str:
    t = show(x, path)
    ls = t.splitlines() if t else []
    return ls[line - 1].strip() if 0 < line <= len(ls) else ""


def cross_file(x: str, n: str, path: str, line: int):
    """D1 (deviation, after looking): the line left its file in N (a split or a move that
    blame -C did not follow); pair it with the most similar added line in ANY file of N's diff,
    ratio >= PAIR_RATIO and a unique maximum."""
    old = old_line_text(x, path, line)
    if not old:
        return None, "d1-empty"
    best, ties = (0.0, None), 0
    for secs in diff_sections(x, n).values():
        for sec in secs:
            for a, b, c, d, minus, plus in sec["hunks"]:
                for j, s in enumerate(plus):
                    r = difflib.SequenceMatcher(None, old, s.strip(), autojunk=False).ratio()
                    if r > best[0]:
                        best, ties = (r, (sec["new"], c + j)), 0
                    elif r == best[0] and r > 0:
                        ties += 1
    if best[0] >= PAIR_RATIO and ties == 0:
        return (n, best[1][0], best[1][1], best[0]), "d1-cross-file"
    return None, "d1-none" if best[0] < PAIR_RATIO else "d1-tie"


def step(x: str, path: str, line: int, d1: bool = False):
    """The line `path:line` at commit x is changed or removed by NEXT[x]: its descendant
    (n, new path, new line, ratio) or None (gone), with a reason."""
    n = NEXT.get(x)
    if n is None:
        return None, "no-next"
    res, why = _step(x, n, path, line)
    if res is None and d1 and why in ("file-deleted", "deleted", "unpaired", "no-diff-section"):
        return cross_file(x, n, path, line)
    return res, why


def _step(x: str, n: str, path: str, line: int):
    secs = [s for s in diff_sections(x, n).get(path, []) if not s["copy"]]
    if not secs:
        return None, "no-diff-section"
    sec = secs[0]
    if sec["del"]:
        return None, "file-deleted"
    for a, b, c, d, minus, plus in sec["hunks"]:
        if b > 0 and a <= line < a + b:
            if not plus:
                return None, "deleted"
            old = minus[line - a].strip() if line - a < len(minus) else ""
            rel = (line - a) / max(b, 1)
            best = max(range(len(plus)), key=lambda j: (
                difflib.SequenceMatcher(None, old, plus[j].strip(), autojunk=False).ratio(),
                -abs(j / max(len(plus), 1) - rel)))
            ratio = difflib.SequenceMatcher(None, old, plus[best].strip(), autojunk=False).ratio()
            if ratio >= PAIR_RATIO:
                return (n, sec["new"], c + best, ratio), "changed"
            return None, "unpaired"
    return None, "no-hunk"


def chain(site: dict, d1: bool = False) -> dict:
    start, path, line, edits, trail = site["sha"], site["path"], site["line"], 0, []
    for _ in range(CHAIN_MAX):
        b = blame_rev(start, path)
        if line - 1 >= len(b):
            return {"class": "error", "why": "line-out-of-range", "edits": edits, "trail": trail}
        x, xl, xp = b[line - 1]
        if x == BASE:
            return {"class": "survived" if edits == 0 else "changed", "path": xp, "line": xl,
                    "edits": edits, "trail": trail}
        nxt, why = step(x, xp, xl, d1)
        trail.append([x[:10], xp, xl, why])
        if nxt is None:
            return {"class": "gone", "why": why, "last": x, "edits": edits, "trail": trail}
        start, path, line, _ratio = nxt
        edits += 1
    return {"class": "unresolved", "edits": edits, "trail": trail}


def base_counts() -> dict:
    cnt: dict[str, list] = {}
    for p in py_files(BASE):
        for i, ln in enumerate(show(BASE, p).splitlines(), 1):
            s = ln.strip()
            if s:
                cnt.setdefault(s, []).append((p, i))
    return cnt


SET = os.environ.get("MEASLOC_SET", "")  # "" = the main sample, "-s" = the supplement


def main():
    sites = [json.loads(l) for l in open(f"sites{SET}.jsonl")]
    with ThreadPoolExecutor(12) as ex:
        list(ex.map(lambda k: blame_rev(*k), sorted({(s["sha"], s["path"]) for s in sites})))
    with ThreadPoolExecutor(12) as ex:
        truths = list(ex.map(chain, sites))
    with ThreadPoolExecutor(12) as ex:
        alt = list(ex.map(lambda st: chain(st[0], True) if st[1]["class"] == "gone" else None,
                          zip(sites, truths)))
    for t, a in zip(truths, alt):
        t["d1"] = ({"path": a["path"], "line": a["line"], "trail": a["trail"]}
                   if a and a["class"] in ("survived", "changed") else None)
    bc = base_counts()
    if SET:
        return finish(sites, truths, bc, {})

    # ---- the pre-registered check of A1 on the cli split
    lo, cli = SHAS[1000], "src/refmatrix/cli.py"
    p = parsed(lo, cli)
    stripped = [x.strip() for x in p.lines]
    inner = {}
    for s in stripped:
        inner[s] = inner.get(s, 0) + 1
    elig = sorted({st["line"] for st in p.stmts})
    uniq = [l for l in elig if inner[stripped[l - 1]] == 1 and len(bc.get(stripped[l - 1], [])) == 1]
    b = blame_rev(lo, cli)
    lost = [l for l in uniq if b[l - 1][0] != BASE]
    moved_ok = [l for l in uniq if b[l - 1][0] == BASE and b[l - 1][2] != cli]
    lost_at = {}
    for l in lost:
        lost_at[b[l - 1][0][:10]] = lost_at.get(b[l - 1][0][:10], 0) + 1
    share = len(lost) / len(uniq) if uniq else 0.0
    follows = share < 0.05
    # F2: forward blame -C -C over the base's cli package, boundary at each pre-split sha
    fwd = {}
    for sha in (SHAS[1000], SHAS[2000]):
        m = {}
        files = [f for f in py_files(BASE) if f.startswith("src/refmatrix/cli/")]
        with ThreadPoolExecutor(12) as ex:
            res = list(ex.map(lambda f: (f, blame_fwd(f, sha)), files))
        full = git("rev-parse", sha).strip()
        for f, rows in res:
            for i, (c, ol, op, bnd) in enumerate(rows, 1):
                if c == full:
                    m[(op, ol)] = (f, i)
        fwd[sha] = m
    f2_hits = sum(1 for l in lost if (cli, l) in fwd[lo])
    f2_right = sum(1 for l in lost if fwd[lo].get((cli, l)) == bc[stripped[l - 1]][0])
    with open("check-cli.txt", "w") as f:
        print(f"A1 check: {lo} {cli}: {len(elig)} statement lines, {len(uniq)} with a literal "
              f"unique in the file there and once in src at the base", file=f)
        print(f"  blame --reverse carries {len(uniq) - len(lost)} to the base "
              f"({len(moved_ok)} of them into another path); calls {len(lost)} not surviving "
              f"= {share:.3f} (pre-registered cut 0.05) -> follows the split: {follows}", file=f)
        print(f"  last commit of the lost lines: {sorted(lost_at.items(), key=lambda kv: -kv[1])[:5]}",
              file=f)
        print(f"  F2 forward blame -C -C maps {f2_hits} of the {len(lost)} lost lines, "
              f"{f2_right} to the literal's line", file=f)
    finish(sites, truths, bc, fwd)


def finish(sites, truths, bc, fwd):
    # ---- fallbacks, applied to sites the chain calls gone (reported beside the primary)
    for s, t in zip(sites, truths):
        t["f1"] = t["f2"] = None
        if t["class"] != "gone":
            continue
        txt = s["text"]
        old_p = parsed(s["sha"], s["path"])
        once_old = sum(1 for x in old_p.lines if x.strip() == txt) == 1
        hits = bc.get(txt, [])
        if once_old and len(hits) == 1:
            t["f1"] = {"path": hits[0][0], "line": hits[0][1]}
        if s["sha"] in fwd and (s["path"], s["line"]) in fwd[s["sha"]]:
            fp, fl = fwd[s["sha"]][(s["path"], s["line"])]
            t["f2"] = {"path": fp, "line": fl}
    with open(f"truth{SET}.jsonl", "w") as f:
        for s, t in zip(sites, truths):
            t["sid"] = f"{s['sha']}:{s['path']}:{s['line']}"
            f.write(json.dumps(t) + "\n")
    # sanity: a survived line's text at the base equals the old text, whitespace removed
    bad = 0
    for s, t in zip(sites, truths):
        if t["class"] == "survived":
            head = show(BASE, t["path"]).splitlines()[t["line"] - 1]
            if "".join(head.split()) != "".join(s["text"].split()):
                bad += 1
    cls = {}
    for t in truths:
        cls[t["class"]] = cls.get(t["class"], 0) + 1
    print(f"truth classes {cls}; survived-text mismatches {bad}; blames {len(_blame)}; "
          f"diffs {len(_diff)}", file=sys.stderr)


if __name__ == "__main__":
    main()
