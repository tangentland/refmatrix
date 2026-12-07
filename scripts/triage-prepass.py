#!/usr/bin/env python3
"""Row 6b's triage pre-pass (L531, Q258-Q262): place registry rows by rule, read-only.

WHY: L521 bounds the triage's searches; L531 moves the rule-decidable rows into a script so one
agent reads only the residue. Frozen list = every row whose status starts `open`, `recurring` or
`reopened` in workflow/bug_registry.md (details sections plus the unfolded "New rows" table) at
the clone's HEAD. Output: one line per row, `bug-N | family | placement | note`. No writes, no
rmx call, stdlib only; git is called read-only (cat-file, merge-base, ls-files).

Rule order (first match wins; a later rule that also fits is named in the note):
  Q258 close fixed <sha>     Fix/Status cell names a commit that is an ancestor of HEAD
                             (not when the cell opens with open/not fixed/planned/proposed:
                              then the sha is a citation -> unplaced, sha-cited)
  Q258 close obsolete <path> every repo path the Files cell names is gone from the tree
                             (a bare name is found by basename anywhere in HEAD; a name whose
                              stem is now a package dir counts as present)
  Q259 route 0.95.0/0.97.0/0.98.0 by Family; `check-consequence` when the symptom names
                             data loss, a lost/deleted row, a wrong answer, a crash, SIGABRT,
                             corrupt or fatal
  Q260 route row-7           every named repo path is in ROW7_PATHS below
  Q261 route 0.99.0-docs     docs-process; `check-misleads` (residue decides if a doc misleads)
  else unplaced
"""
from __future__ import annotations

import fnmatch
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "workflow" / "bug_registry.md"

# Code row 7 rewrites (POP row 7, L505): the hook dispatcher, the bus and its wake, agent
# definitions, the `ch-` rename, the mod. scan.py/handoff.py are NOT listed (scan-prompt retires
# only if a candidate beats it; handoff.py is the save/recall engine, not the mod's forms).
ROW7_PATHS = [
    "src/refmatrix/hooks.py", "src/refmatrix/search_hooks.py", "src/refmatrix/bus.py",
    "src/refmatrix/init_agents.py", "src/refmatrix/modctl.py", "src/refmatrix/modgen.py",
    "src/refmatrix/verbs_host.py", "src/refmatrix/templates/agents/*", "mod/*",
    ".claude/agents/*", ".claude/hooks/*",
    "tests/*test_hooks*", "tests/*test_search_hooks*", "tests/*test_bus*", "tests/*test_mod_*",
]
FAMILY_ROUTE = {"budget-latency": "0.95.0", "graph-consistency": "0.97.0",
                "retrieval-ranking": "0.98.0"}
CONSEQ = re.compile(r"data loss|\blos(?:t|es|s|ing)\b|delet|wrong|crash|sigabrt|corrupt|fatal",
                    re.I)
# a Fix cell that cites a sha but also says anything unfinished is a citation, not a fix
NOT_FIXED = re.compile(r"\b(open|not fixed|not yet|scheduled|owner|planned|proposed|pending|part|"
                       r"worked around|rule for|still|residue|but|except|xfail|folded|named|belongs)\b", re.I)
SHA = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def cells(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def parse_details(text: str) -> dict[str, dict[str, str]]:
    start, end = text.index("## Details {#details}"), text.index("## Archived rows {#archived}")
    rows: dict[str, dict[str, str]] = {}
    for sec in re.split(r"^### (?=bug-\d+ )", text[start:end], flags=re.M)[1:]:
        bid = sec.split(" ", 1)[0]
        f = {m.group(1).lower(): m.group(2).strip()
             for m in re.finditer(r"^- \*\*([A-Za-z ]+):\*\* (.*)$", sec, re.M)}
        seen = f.get("seen", "")
        fam = re.search(r"family ([\w-]+)", seen)
        rows[bid] = {"symptom": f.get("symptom", ""), "files": f.get("files", ""),
                     "fix": f.get("fix", ""), "status": f.get("status", ""),
                     "family": fam.group(1) if fam else "other"}
    return rows


def parse_new(text: str) -> dict[str, dict[str, str]]:
    sec = text[text.index("## New rows {#new}"):]
    rows: dict[str, dict[str, str]] = {}
    for line in sec.splitlines():
        if line.startswith("| bug-"):
            c = cells(line)
            if len(c) >= 9:
                rows[c[0]] = {"symptom": c[1], "files": c[2], "fix": c[4], "status": c[6],
                              "family": c[8]}
    return rows


def repo_paths(files_cell: str, tree: set[str], names: dict[str, bool]) -> list[tuple[str, bool]]:
    """(path, present) for each repo path the Files cell names."""
    out: list[tuple[str, bool]] = []
    for tok in re.findall(r"`([^`]+)`", files_cell) or re.findall(r"\S+", files_cell):
        t = tok.strip().replace("/Users/tholley/claude_tools/refmatrix/", "")
        t = re.sub(r":[\d,\-]+$", "", t.split(" (")[0].split(" ")[0]).rstrip(".,;)")
        if (not t or t[0] in "~$/." and not t.startswith((".claude/", "./"))
                or t.startswith(".refmatrix")):
            continue
        if not re.search(r"\.(py|ts|md|sh|json|yaml|yml|toml|txt|html|css|js)$", t):
            continue
        t = t.removeprefix("./")
        if "*" in t:
            present = any(fnmatch.fnmatch(p, t) for p in tree)
        elif "/" in t:
            base = t.rsplit("/", 1)[1]
            present = t in tree or base in names or (ROOT / t.removesuffix(".py")).is_dir()
        else:
            present = t in names or (ROOT / "src/refmatrix" / t.removesuffix(".py")).is_dir()
        if t.startswith("workflow/review-output/"):
            continue  # logs are ignored artifacts, not repo code
        out.append((t, present))
    return out


def in_row7(path: str) -> bool:
    return any(fnmatch.fnmatch(path, g) for g in ROW7_PATHS)


def main() -> int:
    text = REG.read_text()
    rows = parse_details(text)
    for bid, r in parse_new(text).items():
        rows.setdefault(bid, r)
    tree = set(git("ls-files").stdout.split("\n"))
    names = {p.rsplit("/", 1)[-1]: True for p in tree}
    frozen = {b: r for b, r in rows.items() if re.match(r"(open|recurring|reopened)", r["status"])}
    print(f"# frozen rows: {len(frozen)} (status open|recurring|reopened) at "
          f"{git('rev-parse', '--short', 'HEAD').stdout.strip()}")
    print(f"# row-7 path list: {', '.join(ROW7_PATHS)}")
    for bid in sorted(frozen, key=lambda b: int(b.split("-")[1])):
        r = frozen[bid]
        fam = r["family"]
        notes: list[str] = []
        place = None
        shas = [s for s in SHA.findall(r["fix"] + " " + r["status"])
                if git("cat-file", "-e", f"{s}^{{commit}}").returncode == 0]
        anc = [s for s in shas if git("merge-base", "--is-ancestor", s, "HEAD").returncode == 0]
        if anc and not NOT_FIXED.search(r["fix"]):
            place = f"close fixed {anc[0]}"
        elif anc:
            notes.append(f"sha-cited {anc[0]} in an open fix cell")
        paths = repo_paths(r["files"], tree, names)
        if place is None and paths and not any(p for _, p in paths):
            place = f"close obsolete {paths[0][0]}"
        row7 = bool(paths) and all(in_row7(p) for p, _ in paths)
        conseq = bool(CONSEQ.search(r["symptom"]))
        if place is None and fam in FAMILY_ROUTE:
            place = f"route {FAMILY_ROUTE[fam]}" + (" check-consequence" if conseq else "")
            if row7:
                notes.append("also row-7 files")
        elif place is None and row7:
            place = "route row-7"
        elif place is None and fam == "docs-process":
            place = "route 0.99.0-docs check-misleads"
        elif place is None:
            place = "unplaced"
        print(f"{bid} | {fam} | {place}" + (f" | {'; '.join(notes)}" if notes else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
