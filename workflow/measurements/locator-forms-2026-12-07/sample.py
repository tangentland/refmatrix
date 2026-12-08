"""meas-loc step 1: sample 120 statement sites at each of the four shas and build, at that sha,
every locator a site would carry (the L583 literal, the structural address, the winnowed
fingerprints with their line offsets). Writes sites.jsonl. Outcome-blind: reads only the old
sha's tree.

Sample rule (pre-registered): eligible statements are every `ast.stmt` in
`src/refmatrix/**/*.py` except def/class headers and docstrings; they are grouped by enclosing
scope (qualname: `Class.method`, `function`, `Class` for a class body, `<module>`); 120 scopes
are drawn uniformly without replacement with `random.Random("meas-loc:<sha>")`, then one
statement uniformly inside each. The site line is the statement's first line.
"""
from __future__ import annotations

import json
import random
import sys

from common import CTX, SHAS, SITES_PER_SHA, kgrams, norm_tokens, parsed, py_files, winnow


def literal(p, site) -> dict:
    """L583: the shortest run of 1-3 consecutive lines starting at the site line that is unique
    (lines compared stripped) in the qualname's body; for `<module>` the body is the file."""
    lines = [x.strip() for x in p.lines]
    sc = p.scope_for(site["qual"], site["line"]) if site["qual"] != "<module>" else None
    lo, hi = (sc["start"], sc["end"]) if sc else (1, len(lines))
    L = site["line"]
    for n in (1, 2, 3):
        if L - 1 + n > len(lines):
            break
        run = lines[L - 1:L - 1 + n]
        cnt = sum(1 for s in range(lo, hi - n + 2) if lines[s - 1:s - 1 + n] == run)
        if cnt == 1:
            return {"run": run, "n": n}
    return {"run": None, "n": 0}


def site_fps(p, line: int) -> list[list[int]]:
    toks = [t for t in norm_tokens(p.text) if line - CTX <= t[1] <= line + CTX]
    return [[h, ln - line] for h, ln in winnow(kgrams(toks))]


def main():
    out = []
    for back, sha in SHAS.items():
        groups: dict[tuple[str, str], list[dict]] = {}
        for path in py_files(sha):
            p = parsed(sha, path)
            if p is None:
                print(f"unparsable {sha}:{path}", file=sys.stderr)
                continue
            for st in p.stmts:
                groups.setdefault((path, st["qual"]), []).append(st)
        keys = sorted(groups)
        rng = random.Random(f"meas-loc:{sha}")
        pick = rng.sample(keys, SITES_PER_SHA)
        for path, qual in pick:
            st = rng.choice(groups[(path, qual)])
            p = parsed(sha, path)
            site = {"sha": sha, "back": back, "path": path, "line": st["line"], "end": st["end"],
                    "type": st["type"], "qual": qual, "steps": st["path"],
                    "text": p.lines[st["line"] - 1].strip()}
            site["literal"] = literal(p, site)
            site["fps"] = site_fps(p, st["line"])
            out.append(site)
        print(f"{sha} back={back}: {len(keys)} scopes, {sum(len(v) for v in groups.values())} "
              f"statements, {len(py_files(sha))} files; sampled {len(pick)} sites in "
              f"{len({k[0] for k in pick})} files", file=sys.stderr)
    with open("sites.jsonl", "w") as f:
        for s in out:
            f.write(json.dumps(s) + "\n")


if __name__ == "__main__":
    main()
