"""meas-loc supplement S (pre-registered in #method-supplement before it ran): the main sample
is 95% lines that survive verbatim, so the layers barely differ on it. S draws only lines that
blame --reverse does NOT carry to the base: at each of the four shas, eligible statements (the
main rule) whose reverse-blame commit is not 66ddc916, grouped by scope, 60 scopes uniformly
without replacement (`random.Random("meas-loc-S:<sha>")`, fewer if fewer exist), one line
each, main-sample sites excluded. Writes sites-s.jsonl; the same truth/layers/report scripts run
on it with MEASLOC_SET=-s.
"""
from __future__ import annotations

import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor

from common import BASE, SHAS, parsed, py_files
from sample import literal, site_fps
from truth import blame_rev

PER_SHA = 60


def main():
    main_ids = {(s["sha"], s["path"], s["line"]) for s in map(json.loads, open("sites.jsonl"))}
    out = []
    for back, sha in SHAS.items():
        files = [f for f in py_files(sha) if parsed(sha, f) is not None]
        with ThreadPoolExecutor(12) as ex:
            bl = dict(zip(files, ex.map(lambda f: blame_rev(sha, f), files)))
        groups: dict[tuple[str, str], list[dict]] = {}
        for f in files:
            for st in parsed(sha, f).stmts:
                if bl[f][st["line"] - 1][0] != BASE and (sha, f, st["line"]) not in main_ids:
                    groups.setdefault((f, st["qual"]), []).append(st)
        keys = sorted(groups)
        rng = random.Random(f"meas-loc-S:{sha}")
        pick = rng.sample(keys, min(PER_SHA, len(keys)))
        for path, qual in pick:
            st = rng.choice(groups[(path, qual)])
            p = parsed(sha, path)
            site = {"sha": sha, "back": back, "path": path, "line": st["line"], "end": st["end"],
                    "type": st["type"], "qual": qual, "steps": st["path"],
                    "text": p.lines[st["line"] - 1].strip()}
            site["literal"] = literal(p, site)
            site["fps"] = site_fps(p, st["line"])
            out.append(site)
        print(f"{sha} back={back}: {len(keys)} scopes hold a non-surviving statement "
              f"({sum(len(v) for v in groups.values())} statements); sampled {len(pick)}",
              file=sys.stderr)
    with open("sites-s.jsonl", "w") as f:
        for s in out:
            f.write(json.dumps(s) + "\n")


if __name__ == "__main__":
    main()
