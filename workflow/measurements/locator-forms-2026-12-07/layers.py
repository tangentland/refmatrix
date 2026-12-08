"""meas-loc step 3: each locator layer's answer at 66ddc916 for every site, and how much the
site's enclosing scope changed. Reads sites.jsonl (built at the old shas); never reads
truth.jsonl, so the answers are computed blind to the ground truth. Writes answers.jsonl.

Layers (pre-registered in the report's #method):
  L1  the L583 literal: unique in the qualname's body at the base, else unique in the file,
      else unique in src/; several matches at a step -> nothing.
  L2  the structural address: qualname + typed ast path, in the same path, else the one file
      that defines the qualname.
  L3  winnowed fingerprints (k=5, w=4, +-3 lines), offset voting over every k-gram of every
      base file; the best (file, line) when its vote share >= 0.5 and no other candidate ties.
  L4  git's own `-L :<funcname>` range (the python funcname driver) in the same path, then the
      literal inside it.
  L5a L584's order: L1's body step, then L2, then L3.   L5b: all of L1, then L2, then L3.
"""
from __future__ import annotations

import difflib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from common import (BASE, CTX, HERE, REPO, THETA, THETA_SENS, kgrams, norm_tokens, parsed,
                    py_files, resolve_struct, winnow)

ATTR = str(HERE / "gitattributes-python")
FILES = py_files(BASE)
P = {f: parsed(BASE, f) for f in FILES}
STRIP = {f: [x.strip() for x in P[f].lines] for f in FILES}
FIRST: dict[str, list[tuple[str, int]]] = {}
for f in FILES:
    for i, s in enumerate(STRIP[f], 1):
        FIRST.setdefault(s, []).append((f, i))
QUAL_FILES: dict[str, list[str]] = {}
for f in FILES:
    for q in P[f].scopes:
        if q != "<module>":
            QUAL_FILES.setdefault(q, []).append(f)


SET = os.environ.get("MEASLOC_SET", "")


def build_index(keep_names: bool) -> dict:
    idx: dict[int, list[tuple[str, int]]] = {}
    for f in FILES:
        for h, ln in kgrams(norm_tokens(P[f].text, keep_names)):
            idx.setdefault(h, []).append((f, ln))
    return idx


IDX = {True: build_index(True), False: build_index(False)}


def run_matches(run: list[str], files, lo_hi=None) -> list[tuple[str, int]]:
    out = []
    for f, i in FIRST.get(run[0], []):
        if f not in files:
            continue
        if lo_hi and not (lo_hi[0] <= i and i + len(run) - 1 <= lo_hi[1]):
            continue
        if STRIP[f][i - 1:i - 1 + len(run)] == run:
            out.append((f, i))
    return out


def qual_home(site) -> tuple[str | None, dict | None]:
    """The base file and scope for the site's qualname: same path, else the only file with it."""
    q = site["qual"]
    if q == "<module>":
        return (site["path"], P[site["path"]].scopes["<module>"][0]) if site["path"] in P else (None, None)
    if site["path"] in P and q in P[site["path"]].scopes:
        f = site["path"]
    elif len(QUAL_FILES.get(q, [])) == 1:
        f = QUAL_FILES[q][0]
    else:
        return None, None
    sc = P[f].scopes[q]
    return (f, sc[0]) if len(sc) == 1 else (f, None)


def l1(site, body_only=False):
    lit = site["literal"]
    if not lit["run"]:
        return None, "ambiguous-locator"
    run = lit["run"]
    f, sc = qual_home(site)
    if f and sc:
        m = run_matches(run, {f}, (sc["start"], sc["end"]))
        if len(m) == 1:
            return {"path": m[0][0], "line": m[0][1], "step": "body"}, None
        if len(m) > 1:
            return None, "body-many"
    if body_only:
        return None, "body-none"
    if site["path"] in P:
        m = run_matches(run, {site["path"]})
        if len(m) == 1:
            return {"path": m[0][0], "line": m[0][1], "step": "file"}, None
        if len(m) > 1:
            return None, "file-many"
    m = run_matches(run, set(FILES))
    if len(m) == 1:
        return {"path": m[0][0], "line": m[0][1], "step": "src"}, None
    return None, "src-many" if m else "none"


def l2(site):
    q = site["qual"]
    cands = [site["path"]] if site["path"] in P and q in P[site["path"]].scopes else \
        (QUAL_FILES.get(q, []) if q != "<module>" else [])
    if len(cands) != 1:
        return None, "qual-not-found" if not cands else "qual-many-files"
    steps = [tuple(s) for s in site["steps"]]
    ln = resolve_struct(P[cands[0]], q, steps)
    if ln is None:
        return None, "path-unresolved"
    return {"path": cands[0], "line": ln}, None


def l3(site, fps, keep_names=True, theta=THETA):
    if not fps:
        return None, "no-fps", 0.0
    votes: dict[tuple[str, int], set] = {}
    idx = IDX[keep_names]
    for k, (h, d) in enumerate(fps):
        for f, m in idx.get(h, ()):
            votes.setdefault((f, m - d), set()).add(k)
    if not votes:
        return None, "no-votes", 0.0
    ranked = sorted(((len(v), c) for c, v in votes.items()), reverse=True)
    top = ranked[0][0]
    score = top / len(fps)
    if len(ranked) > 1 and ranked[1][0] == top:
        return None, "tie", score
    if score < theta:
        return None, "below-theta", score
    f, ln = ranked[0][1]
    return {"path": f, "line": ln, "score": round(score, 3)}, None, score


def l4(site):
    q = site["qual"]
    lit = site["literal"]
    if not lit["run"]:
        return None, "ambiguous-locator"
    f = site["path"]
    if f not in P:
        return None, "path-gone"
    if q == "<module>":
        m = run_matches(lit["run"], {f})
        return ({"path": f, "line": m[0][1]}, None) if len(m) == 1 else (None, "file-module")
    name = q.split(".")[-1]
    kind = "class" if any(s["kind"] == "class" for s in parsed(site["sha"], f).scopes.get(q, [])) \
        else "def"
    rx = f":def {name}(" if kind == "def" else f":class {name}[^A-Za-z0-9_]"
    r = subprocess.run(["git", "-C", str(REPO), "-c", f"core.attributesFile={ATTR}", "blame",
                        "--porcelain", "-L", rx, f"{BASE}~1..{BASE}", "--", f],
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        return None, "funcname-no-match"
    lines = [int(x.split()[2]) for x in r.stdout.splitlines()
             if len(x) > 41 and x[40] == " " and all(c in "0123456789abcdef" for c in x[:40])]
    if not lines:
        return None, "funcname-empty"
    m = run_matches(lit["run"], {f}, (min(lines), max(lines)))
    if len(m) == 1:
        return {"path": f, "line": m[0][1], "range": [min(lines), max(lines)]}, None
    return None, "range-many" if m else "range-none"


def scope_tokens(p, qual, scope):
    own = set(p.own_lines(qual, scope))
    return [t for t, ln in norm_tokens(p.text) if ln in own]


def change_bucket(site, counterpart):
    """Similarity of the site's scope at its sha and a base scope (difflib over own-line tokens)."""
    old_p = parsed(site["sha"], site["path"])
    sc = old_p.scope_for(site["qual"], site["line"]) if site["qual"] != "<module>" else \
        old_p.scopes["<module>"][0]
    if counterpart is None or sc is None:
        return None
    f, q, nsc = counterpart
    a = scope_tokens(old_p, site["qual"], sc)
    b = scope_tokens(P[f], q, nsc)
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def site_fps_v(site):
    p = parsed(site["sha"], site["path"])
    L = site["line"]
    toks = [t for t in norm_tokens(p.text, False) if L - CTX <= t[1] <= L + CTX]
    return [[h, ln - L] for h, ln in winnow(kgrams(toks))]


def answer(site):
    a = {"sid": f"{site['sha']}:{site['path']}:{site['line']}"}
    r1, w1 = l1(site)
    r1b, w1b = l1(site, body_only=True)
    r2, w2 = l2(site)
    r3, w3, s3 = l3(site, site["fps"])
    r4, w4 = l4(site)
    a.update(L1=r1, L1_why=w1, L1body=r1b, L2=r2, L2_why=w2, L3=r3, L3_why=w3, L3_score=s3,
             L4=r4, L4_why=w4)
    a["L5a"] = r1b or r2 or r3
    a["L5a_by"] = "L1body" if r1b else "L2" if r2 else "L3" if r3 else None
    a["L5b"] = r1 or r2 or r3
    a["L5b_by"] = "L1" if r1 else "L2" if r2 else "L3" if r3 else None
    for th in THETA_SENS:
        a[f"L3_t{th}"] = l3(site, site["fps"], True, th)[0]
        a[f"L3v_t{th}"] = l3(site, site_fps_v(site), False, th)[0]
    return a


def main():
    sites = [json.loads(l) for l in open(f"sites{SET}.jsonl")]
    with ThreadPoolExecutor(8) as ex:
        ans = list(ex.map(answer, sites))
    with open(f"answers{SET}.jsonl", "w") as f:
        for a in ans:
            f.write(json.dumps(a) + "\n")
    print(f"answers for {len(ans)} sites", file=sys.stderr)


if __name__ == "__main__":
    main()
