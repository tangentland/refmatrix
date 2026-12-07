#!/usr/bin/env python3
"""Compare one full-suite log with the previous one by E line (L559, the nightly suite).

WHY. 0.93.0's full suite found ten drift failures only at the release (full-0930): tests that
broke on `master` days before, unseen because no task runs the whole suite (L385). The user
ruled (L559) a full suite on master every night, run by `scripts/nightly-suite.sh` with no
agent, compared with the last nightly run by E line, so each new failure becomes a bug row the
next morning. This is the comparison, kept apart from the shell driver so it can be tested on
fixture logs (`tests/test_test_lanes.py`).

The E line is the project's one definition (`tests/conftest.py::e_line`): the first `E ` line of
a failed phase's report text, else its first non-empty line (a `pytest.fail(pytrace=False)`
verdict, a strict XPASS). A plain pytest log carries that text in its FAILURES and ERRORS
sections; the short summary names each node id in the same order, so section k of a kind is the
report of the k-th summary line of that kind. (The summary's own " - message" is cut to 80
columns in a lane log, and full-0901's carries none at all, so it is not the source.) Two runs'
E lines are equal after `scripts/ptest.py::normalise_e_line`, the one normalisation rule
(sandbox roots, temp dirs, lane worktrees, pids, hex, seconds), loaded from its file so the two
comparisons cannot drift apart.

A failure is keyed by (node id, phase): `call` for a FAILED line, `setup` / `teardown` /
`collect` for an ERROR line. Against the previous log each key is:
  new        not in the previous log;
  changed    in both, a different E line (a new failure under an old name);
  unchanged  in both, the same E line;
  gone       only in the previous log (it passes now, or no longer runs).

  nightly_compare.py --log CUR [--prev PREV] --sha SHA --stamp STAMP --out MD [--slot SLOT]

writes MD (GMD: the tally, then each class with its node id and E line) and prints its summary
line. Exit 0 when it wrote MD (a red suite is still a comparison), 2 when CUR has no tally line
(the run did not finish; MD says so) or an argument is wrong.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load_normaliser():
    spec = importlib.util.spec_from_file_location("_ptest_for_nightly", _HERE / "ptest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.normalise_e_line


normalise_e_line = _load_normaliser()

_SUMMARY = re.compile(r"^(FAILED|ERROR) (.+?)(?: - .*)?$")
_TALLY_WORDS = r"(?:passed|failed|errors?|skipped|xfailed|xpassed|warnings?|deselected)"
_TALLY = re.compile(rf"^=*\s*((?:\d+ {_TALLY_WORDS}(?:, )?)+ in [\d.]+s.*?|no tests ran in .*?)"
                    r"\s*=*$")


def _header(name: str):
    return re.compile(r"^=+ " + re.escape(name) + r" =+$")


def _regions(lines: list) -> dict:
    """The outer run's ERRORS, FAILURES and short-summary lines. A failing test's captured
    output can hold a nested pytest run's own `=== FAILURES ===` (this suite runs fixture
    suites), so the summary is the LAST summary header and ERRORS / FAILURES the FIRST of each
    before it; a section ends where the next outer one starts."""
    summ = [i for i, ln in enumerate(lines) if _header("short test summary info").match(ln)]
    if not summ:
        return {"ERRORS": [], "FAILURES": [], "summary": []}
    s = summ[-1]

    def first(name):
        return next((i for i, ln in enumerate(lines[:s]) if _header(name).match(ln)), None)

    e, f = first("ERRORS"), first("FAILURES")
    return {"ERRORS": lines[e + 1:(f if f is not None and f > e else s)] if e is not None else [],
            "FAILURES": lines[f + 1:s] if f is not None else [],
            "summary": lines[s + 1:]}


def _title(kind: str, node: str, phase: str) -> str:
    """The report header pytest writes for a summary line: `Class.test[p]` for a call failure,
    `ERROR at setup of test` / `ERROR collecting tests/x.py` for an error."""
    if phase == "collect":
        return f"ERROR collecting {node}"
    head = ".".join(node.split("::")[1:])
    return head if kind == "FAILED" else f"ERROR at {phase} of {head}"


def _header_re(title: str):
    return re.compile(r"^_+ " + re.escape(title) + r" _+$")


def _e_line(body: list) -> str:
    """conftest.e_line over a section body."""
    for ln in body:
        if ln.startswith("E "):
            return ln.rstrip()[:2000]
    for ln in body:
        if ln.strip():
            return ln.strip()[:2000]
    return "<no report text in the log>"


def _bodies(section: list, titles: list) -> list:
    """The body of each expected report in order: from its header to the next header taken."""
    starts, i = [], 0
    for t in titles:
        rx = _header_re(t)
        j = i
        while j < len(section) and not rx.match(section[j]):
            j += 1
        starts.append(j if j < len(section) else None)
        if j < len(section):
            i = j + 1
    bodies = []
    for k, s in enumerate(starts):
        if s is None:
            bodies.append(None)
            continue
        nxt = next((x for x in starts[k + 1:] if x is not None), len(section))
        bodies.append(section[s + 1:nxt])
    return bodies


def parse_failures(text: str) -> dict:
    """(node id, phase) -> E line, for every FAILED and ERROR line of the short summary."""
    reg = _regions(text.splitlines())
    want = {"FAILED": [], "ERROR": []}
    for ln in reg["summary"]:
        m = _SUMMARY.match(ln)
        if m:
            want[m.group(1)].append(m.group(2))
    out = {}
    for kind, name in (("FAILED", "FAILURES"), ("ERROR", "ERRORS")):
        section = reg[name]
        keys = []
        for node in want[kind]:
            if kind == "FAILED":
                phase = "call"
            elif "::" not in node:
                phase = "collect"
            else:
                rx = _header_re(_title(kind, node, "teardown"))
                phase = "teardown" if any(rx.match(x) for x in section) else "setup"
            keys.append((node, phase))
        titles = [_title(kind, n, p) for n, p in keys]
        for key, body in zip(keys, _bodies(section, titles)):
            out[key] = _e_line(body) if body is not None else "<no report section in the log>"
    return out


def parse_tally(text: str) -> "str | None":
    """pytest's final tally line (with or without its `=` border), else None."""
    for ln in reversed(text.splitlines()):
        m = _TALLY.match(ln.strip())
        if m:
            return m.group(1).strip()
    return None


def compare(prev: "dict | None", cur: dict) -> dict:
    """The four classes, each a sorted list of (node id, phase, E line[, previous E line])."""
    prev = prev or {}
    res = {"new": [], "changed": [], "unchanged": [], "gone": []}
    for key in sorted(cur):
        if key not in prev:
            res["new"].append((*key, cur[key]))
        elif normalise_e_line(prev[key]) != normalise_e_line(cur[key]):
            res["changed"].append((*key, cur[key], prev[key]))
        else:
            res["unchanged"].append((*key, cur[key]))
    for key in sorted(set(prev) - set(cur)):
        res["gone"].append((*key, prev[key]))
    return res


def _md_line(row: tuple) -> str:
    node, phase, e = row[0], row[1], row[2]
    s = f"- `{node}` [{phase}]: `{e.replace('`', chr(39))}`"
    if len(row) > 3:
        s += f" (was: `{row[3].replace('`', chr(39))}`)"
    return s


def render(stamp: str, sha: str, slot: str, log: str, prev_log: "str | None",
           tally: "str | None", res: "dict | None") -> str:
    out = ["---", 'gmd: "0.1"', f"id: nightly-{stamp}",
           f'title: "Nightly full suite {stamp}: master {sha[:8]}"',
           "tags: [nightly, tests, full-suite]", "---", "",
           f"# Nightly full suite {stamp} {{#root}}", "",
           f"master `{sha}` on mini slot `{slot}`; log `{log}`; previous nightly log "
           f"`{prev_log or 'none'}`. {{#run}}", ""]
    if tally is None:
        out += ["## Did not finish {#did-not-finish}", "",
                "The log has no pytest tally line: the run was cut short. No comparison. "
                "{#did-not-finish-body}", ""]
        return "\n".join(out)
    n = {k: len(v) for k, v in res.items()}
    out += ["## Tally {#tally}", "", f"`{tally}` {{#tally-line}}", "",
            f"By E line against the previous nightly: {n['new']} new, {n['changed']} changed, "
            f"{n['unchanged']} unchanged, {n['gone']} gone. {{#counts}}", ""]
    heads = {"new": "New failures (each needs a bug row)",
             "changed": "Same test, new E line (each needs a bug row)",
             "gone": "Gone (failed last time, not now)",
             "unchanged": "Unchanged (same test, same E line)"}
    for cls in ("new", "changed", "gone", "unchanged"):
        out += [f"## {heads[cls]} {{#{cls}}}", ""]
        out += [_md_line(r) for r in res[cls]] or ["- none"]
        out.append("")
    return "\n".join(out)


def main(argv: "list | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--log", required=True)
    ap.add_argument("--prev")
    ap.add_argument("--sha", required=True)
    ap.add_argument("--stamp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--slot", default="?")
    a = ap.parse_args(argv)
    cur_text = Path(a.log).read_text(encoding="utf-8", errors="replace")
    tally = parse_tally(cur_text)
    res = None
    if tally is not None:
        prev = None
        if a.prev:
            prev = parse_failures(Path(a.prev).read_text(encoding="utf-8", errors="replace"))
        res = compare(prev, parse_failures(cur_text))
    Path(a.out).write_text(render(a.stamp, a.sha, a.slot, a.log, a.prev, tally, res) + "\n",
                           encoding="utf-8")
    if tally is None:
        print(f"nightly: {a.log} has no tally line: the run did not finish ({a.out})")
        return 2
    print(f"nightly: {tally}; {len(res['new'])} new, {len(res['changed'])} changed, "
          f"{len(res['gone'])} gone, {len(res['unchanged'])} unchanged ({a.out})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
