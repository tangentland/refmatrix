#!/usr/bin/env python3
"""Tidy `workflow/bug_registry.md` and archive its fixed, closed and withdrawn bugs.

Why (the user, 2026-12-01: "write a script to archive closed bugs and clean up the malformed rows
and formatting, then run it"; then "the bug_registry still displays like crap"): 449 rows of an
11-column table, about 1.3 KB of prose per row, render unreadably anywhere. The layout now is:

- **Index** (`## Registry {#registry}`): one short table row per open bug
  (`ID | Summary | Status | Fix | Seen | Family | Guard`), the ID linking to its section.
- **Details** (`## Details {#details}`): one `### bug-NNN {#bug-NNN}` section per open bug, each
  field a labelled line (symptom, files, root cause, fix, status, tags, prior).
- **Archived** (`## Archived rows {#archived}`): `ID | Status | Fix` per fixed or closed bug; the
  whole entry lives in `workflow/finished/bugs.md` in the same section shape.
- **New rows** (`## New rows {#new}`, last): the 11-column table, so `.claude/rules/bug-registry.md`'s
  "append a row" still works; the next run folds each appended row into the index and details.

`checks.registry_rows` (the one reader) reads `id`, `status` and `fix` from the index, the archived
table and the new-rows table, so a commit naming any bug still finds its row (R158). An archived
row's Status shortens to its canonical word and its Fix holds the sha the check reads, so R162
re-verifies each archived fix once: a sha that is missing or not on master is reported (listed
here first). Repairs on the way: a pipe inside a code span is escaped; `ROW_FIXES` mends the rows
whose cells were cut or fused; a status outside the vocabulary becomes `open: …` / `closed: …`.
`withdrawn` (L577, 2026-12-07: a row judged not worth fixing, `withdrawn: <reason>; reopen if
<…>`) is archived like `closed`, its status kept verbatim (wd-6b A2: the first withdraw pass
stopped on `status outside the vocabulary`).

Re-runnable and idempotent. `--dry-run` writes nothing. Run under the dev interpreter:
`PYTHONPATH=src .venv-eval/bin/python scripts/bug-registry-tidy.py`.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from refmatrix import checks  # noqa: E402  (the registry's one reader: parity by construction)

REG = REPO / "workflow" / "bug_registry.md"
ARCH = REPO / "workflow" / "finished" / "bugs.md"
FIELDS = ["id", "symptom", "files", "root cause", "fix", "tags", "status", "seen", "family",
          "prior", "guard"]
LABELS = {"opened": "Opened", "release": "Release", "symptom": "Symptom", "files": "Files", "root cause": "Root cause",
          "fix": "Fix", "status": "Status", "tags": "Tags", "prior": "Prior"}
NEW_HEADER = ("| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family "
              "| Prior | Guard |")
NEW_SEP = "|" + "|".join(["----"] * 11) + "|"
FAMILIES = {"test-isolation", "graph-consistency", "daemon-concurrency", "silent-failure",
            "generated-config", "budget-latency", "retrieval-ranking", "memory-session",
            "docs-process", "other"}
ROW_RE = re.compile(r"^\| (bug-\d+) \|")
SEC_RE = re.compile(r"^### (bug-\d+) \{#bug-\d+\}\s*$")
ITEM_RE = re.compile(r"^- \*\*([A-Za-z ]+):\*\* ?(.*)$")
CANON = re.compile(r"[`*_ ]*(fixed|open|in fix|recurring|closed|withdrawn)\b", re.I)
ARCHIVED_WORDS = ("fixed", "closed", "withdrawn")   # the statuses that leave the index (L577)
STATUS_MAP = [
    (re.compile(r"(duplicate|accepted|remedied|ruled|moot|superseded)\b", re.I), "closed"),
    (re.compile(r"(scheduled|deferred|post-mod|suspected|fix on branch|fix pending)", re.I),
     "open"),
]
ANCHOR_MARKERS = ("## Registry {#registry}", "## Details {#details}", "## Archived rows {#archived}",
                  "## New rows {#new}")


def esc_code_pipes(line: str) -> str:
    """Escape every unescaped `|` inside a backtick code span (GFM splits table cells on them)."""
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            tick = line[i:j]
            k = line.find(tick, j)
            if k == -1:
                out.append(line[i:])
                break
            out.append(tick + re.sub(r"(?<!\\)\|", r"\\|", line[j:k]) + tick)
            i = k + len(tick)
        else:
            out.append(line[i])
            i += 1
    return "".join(out)


def split_cells(line: str) -> list[str]:
    t = line.strip()[1:]
    if t.endswith("|") and not t.endswith("\\|"):
        t = t[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", t)]


def _fix_081(c: list[str]) -> list[str]:
    return [c[0], " \\| ".join(c[1:4])] + c[4:]       # an unbalanced backtick split the symptom


def _split_seen_family(c: list[str]) -> list[str]:
    seen, fam = c[7].split(None, 1)                    # "4 budget-latency": Seen and Family fused
    return c[:7] + [seen, fam] + c[8:]


ROW_FIXES = {"bug-081": _fix_081, "bug-085": _split_seen_family, "bug-088": _split_seen_family}


def normalise_status(status: str) -> str:
    if CANON.match(status):
        return status
    for rx, word in STATUS_MAP:
        if rx.search(status):
            return f"{word}: {status}"
    raise ValueError(f"status outside the vocabulary and the map: {status!r}")


def canon_word(status: str) -> str:
    m = CANON.match(status)
    return m.group(1).lower() if m else "open"


def entry_from_row(line: str) -> dict:
    bid = ROW_RE.match(line).group(1)
    cells = split_cells(esc_code_pipes(line))
    if bid in ROW_FIXES and len(cells) != 11:
        cells = ROW_FIXES[bid](cells)
    if len(cells) != 11:
        raise SystemExit(f"{bid}: {len(cells)} cells after repair, want 11")
    e = {k: (v.replace("\\|", "|") if k not in ("id",) else v) for k, v in zip(FIELDS, cells)}
    if not e["seen"].isdigit() or e["family"] not in FAMILIES:
        raise SystemExit(f"{bid}: Seen {e['seen']!r} / Family {e['family']!r} not valid")
    e["status"] = normalise_status(e["status"])
    return e


def parse_sections(lines: list[str]) -> dict:
    """{bug-NNN: entry} from `### bug-NNN` sections (labelled lines; Seen/Family/Guard on one)."""
    out, cur = {}, None
    for ln in lines:
        m = SEC_RE.match(ln)
        if m:
            cur = {"id": m.group(1)}
            out[cur["id"]] = cur
            continue
        if cur is None:
            continue
        if ln.startswith("## "):
            cur = None
            continue
        mi = ITEM_RE.match(ln)
        if mi:
            label, val = mi.group(1).strip().lower(), mi.group(2).strip()
            if label == "seen":
                parts = [p.strip() for p in val.split("·")]
                cur["seen"], cur["family"], cur["guard"] = (parts + ["", "", ""])[:3]
                cur["family"] = cur["family"].removeprefix("family ").strip()
                cur["guard"] = cur["guard"].removeprefix("guard ").strip()
                cur["seen"] = cur["seen"].strip()
            else:
                cur[label] = val
    return out


def plain(s: str, n: int) -> str:
    # a summary is link text: no code ticks, no brackets (a stripped `[[x]]` reads as a wikilink)
    s = re.sub(r"[`*]", "", s).replace("|", "/").replace("\\", "")
    s = s.replace("[", "(").replace("]", ")")
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def _git(*args: str) -> str:
    import subprocess
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True,
                          check=False).stdout


def git_history() -> "tuple[dict, dict]":
    """({bug-NNN: day first added}, {bug-NNN: day its row first read fixed}) from one pass over the
    registry's history (the user, 2026-12-01: "add the dates"; the rows never recorded one)."""
    out = _git("log", "--reverse", "--date=short", "--format=C %ad", "-p", "-U0", "--",
               "workflow/bug_registry.md")
    first, fixed, day = {}, {}, None
    for ln in out.splitlines():
        if ln.startswith("C "):
            day = ln[2:12]
            continue
        m = re.match(r"^\+(?:\| |### )(bug-\d+)\b", ln)
        if not (m and day):
            continue
        bid = m.group(1)
        first.setdefault(bid, day)
        if ln.startswith("+| ") and bid not in fixed:
            cells = split_cells(esc_code_pipes(ln[1:]))
            if len(cells) > 6 and re.match(r"[`*_ ]*fixed\b", cells[6], re.I):
                fixed[bid] = day
    return first, fixed


def release_points() -> "list[tuple[str, str, str]]":
    """[(day, version, sha)] of every first-parent master commit that changed the version line."""
    out = _git("log", "--first-parent", "--reverse", "--date=short", "--format=C %H %ad", "-p",
               "-U0", "master", "--", "pyproject.toml")
    pts, cur = [], None
    for ln in out.splitlines():
        if ln.startswith("C "):
            cur = ln.split()[1:3]
            continue
        m = re.match(r'^\+version = "([^"]+)"', ln)
        if m and cur:
            pts.append((cur[1], m.group(1), cur[0]))
    return pts


def release_of(e: dict, pts: list, fixed_day: dict) -> str:
    """The release an archived fix shipped in: the first version change on master after its
    sha; with no sha, the first release on or after the day its row first read fixed (`~`)."""
    if canon_word(e["status"]) != "fixed":
        return "-"
    sha = checks._fixed_sha({"status": e["status"], "fix": e["fix"]})
    if sha:
        after = set(_git("log", "--format=%H", "--ancestry-path", f"{sha}..master", "--",
                         "pyproject.toml").split())
        for _, ver, rsha in pts:
            if rsha in after:
                return ver
        return "unreleased"
    day = fixed_day.get(e["id"])
    if day:
        for rday, ver, _ in pts:
            if rday >= day:
                return "~" + ver
    return "-"


def fill_dates(open_entries: "list[dict]", arch: "list[dict]") -> "tuple[int, int]":
    """Fill a missing Opened (git first appearance, else today) and Release (open: the expected
    release, `post-mod` where the status defers it, else `-`; archived: the release it shipped
    in). Set once; after that both are the row's own, edited by hand."""
    need_o = [e for e in open_entries + arch if not e.get("opened")]
    need_r = [e for e in open_entries + arch if not e.get("release")]
    if not (need_o or need_r):
        return 0, 0
    import datetime
    first, fixed_day = git_history()
    today = datetime.date.today().isoformat()
    for e in need_o:
        e["opened"] = first.get(e["id"], today)
    pts = release_points() if any(e in arch for e in need_r) else []
    for e in need_r:
        if e in arch:
            e["release"] = release_of(e, pts, fixed_day)
        else:
            e["release"] = ("post-mod" if re.search(r"post-mod|deferred", e["status"], re.I)
                            else "-")
    return len(need_o), len(need_r)


def section(e: dict) -> str:
    lines = [f"### {e['id']} {{#{e['id']}}}", ""]
    for k in ("opened", "release", "symptom", "files", "root cause", "fix", "status", "tags",
              "prior"):
        lines.append(f"- **{LABELS[k]}:** {e.get(k, '').strip() or '-'}")
    lines.append(f"- **Seen:** {e.get('seen', '1')} · family {e.get('family', 'other')} · "
                 f"guard {e.get('guard', 'prose-only') or 'prose-only'}")
    return "\n".join(lines)


def tcell(s: str) -> str:
    return s.replace("|", "\\|")


def index_row(e: dict) -> str:
    st = canon_word(e["status"])
    note = e["status"].split(":", 1)[1] if ":" in e["status"][:12] else ""
    st_cell = st + (f" ({plain(note, 28)})" if note.strip() else "")
    sha = checks._fixed_sha({"status": e["status"], "fix": e["fix"]})
    # the ID cell stays bare (`checks._table_rows` fullmatches `bug-\d+`); the summary links
    return "| " + " | ".join([e["id"], e.get("opened", "-"), e.get("release", "-"),
                              f"[{tcell(plain(e['symptom'], 90))}](#{e['id']})",
                              tcell(st_cell), f"`{sha}`" if sha else "-", e["seen"], e["family"],
                              tcell(plain(e.get("guard", "") or "prose-only", 40))]) + " |"


def arch_index_row(e: dict) -> str:
    sha = checks._fixed_sha({"status": e["status"], "fix": e["fix"]})
    # Status verbatim: 158 old fixed rows name no sha, and a changed status reads as newly fixed
    # to R162 (`fixed-is-reachable`), which would report every one of them
    return (f"| {e['id']} | {tcell(e['status'])} | {'`' + sha + '`' if sha else '-'} | "
            f"{e.get('release', '-')} |")


def num(bid: str) -> int:
    return int(bid.split("-")[1])


def load(path: Path) -> tuple[list[str], dict, set]:
    """(preamble lines, {id: entry} from sections and 11-column rows, archived index ids)."""
    if not path.exists():
        return [], {}, set()
    lines = path.read_text().splitlines()
    cut = next((i for i, ln in enumerate(lines)
                if ln.strip() in ANCHOR_MARKERS[1:] or ln.strip() == NEW_HEADER
                or ROW_RE.match(ln) or SEC_RE.match(ln)), len(lines))
    # the preamble ends before the first table header / section of the registry body
    while cut > 0 and lines[cut - 1].lstrip().startswith("|"):
        cut -= 1
    pre = [ln for ln in lines[:cut] if "{#registry-how}" not in ln]   # re-rendered each run
    body = lines[cut:]
    entries = parse_sections(body)
    archived_ids = set()
    header = None
    for ln in body:
        if ln.lstrip().startswith("| ID |"):
            header = ln.strip()
            continue
        m = ROW_RE.match(ln)
        if not m:
            continue
        if header == NEW_HEADER or len(split_cells(ln)) >= 10:
            e = entry_from_row(ln)
            entries[e["id"]] = e
        elif header and header.startswith("| ID | Status | Fix"):
            archived_ids.add(m.group(1))
    return pre, entries, archived_ids


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    reg_before = REG.read_text()
    before = checks.registry_rows(reg_before)
    pre, entries, arch_ids = load(REG)
    apre, archived, _ = load(ARCH)

    # repair / normalise every open entry; archive the fixed, closed and withdrawn ones
    moved = [e for e in entries.values() if canon_word(e["status"]) in ARCHIVED_WORDS]
    for e in moved:
        archived[e["id"]] = e
        entries.pop(e["id"])
        arch_ids.add(e["id"])
    open_entries = sorted(entries.values(), key=lambda e: num(e["id"]))
    arch_all = sorted(archived.values(), key=lambda e: num(e["id"]))
    dated = fill_dates(open_entries, arch_all)
    missing_arch = sorted(arch_ids - set(archived), key=num)
    if missing_arch:
        raise SystemExit(f"archived index ids with no archived entry: {missing_arch[:10]}")

    pre_text = "\n".join(pre).rstrip("\n")
    if "## Registry {#registry}" not in pre_text:
        pre_text += "\n\n## Registry {#registry}"
    reg = [pre_text, "",
           "One line per open bug; the ID links to its section in [[#details]]. Fixed and closed "
           "bugs are in [[#archived]]. Append a new bug as a row of [[#new]] (11 columns, last in "
           "this file); `scripts/bug-registry-tidy.py` folds it in. {#registry-how}", "",
           "| ID | Opened | Release | Summary | Status | Fix | Seen | Family | Guard |",
           "|----|----|----|----|----|----|----|----|----|",
           *[index_row(e) for e in open_entries], "",
           "## Details {#details}", ""]
    for e in open_entries:
        reg += [section(e), ""]
    reg += ["## Archived rows {#archived}", "",
            "Fixed and closed bugs, whole, in [[finished-bugs#rows]]. One line each here, so a "
            "commit that names one still finds its row (R158) and its fix sha (R162). "
            "{#archived-body}", "", "rel: catalogs -> [[finished-bugs]]", "",
            "| ID | Status | Fix | Release |", "|----|----|----|----|",
            *[arch_index_row(e) for e in arch_all], "",
            "## New rows {#new}", "",
            "Append a new bug here as one row (the 11 columns below); the next "
            "`scripts/bug-registry-tidy.py` run moves it into the index and [[#details]]. "
            "{#new-body}", "", NEW_HEADER, NEW_SEP]
    reg_text = "\n".join(reg) + "\n"

    apre_text = "\n".join(apre).rstrip("\n") if apre else (
        "---\ngmd: \"0.1\"\nid: finished-bugs\ntitle: \"Finished bugs — fixed and closed "
        "entries of the bug registry, whole\"\ntags: [process, bugs, archive]\nmetadata:\n"
        "  node_type: registry\n---\n\n# Finished bugs {#root}\n\nFixed and closed entries of "
        "[[bug_registry]], moved here whole by `scripts/bug-registry-tidy.py` (the user, "
        "2026-12-01). {#lead}\n\nrel: part-of -> [[bug_registry]]")
    if "## Rows {#rows}" not in apre_text:
        apre_text += "\n\n## Rows {#rows}"
    arch_text = apre_text + "\n\n" + "\n\n".join(section(e) for e in arch_all) + "\n"

    # verification with the checks' own reader
    after = checks.registry_rows(reg_text)
    lost = set(before) - set(after)
    if lost:
        raise SystemExit(f"ids no longer read by checks.registry_rows: {sorted(lost, key=num)[:10]}")
    unverified = []
    for bid in sorted(set(after) & arch_ids, key=num):
        r = after[bid]
        if not checks._is_fixed(r.get("status", "")):
            continue
        sha = checks._fixed_sha(r)
        rc = None if sha is None else checks._git(REPO, "merge-base", "--is-ancestor", sha,
                                                  "master", ok=(0, 1, 128)).returncode
        if rc != 0:
            unverified.append((bid, sha))
    print(f"opened / release filled: {dated[0]} / {dated[1]}")
    print(f"open {len(open_entries)}, archived {len(arch_all)} (moved now {len(moved)}); "
          f"ids read by checks: {len(after)} (were {len(before)})")
    print(f"archived fixed rows whose sha is missing or not on master ({len(unverified)}): "
          + ", ".join(f"{b}={s}" for b, s in unverified))
    if args.dry_run:
        print("dry run: nothing written")
        return 0
    REG.write_text(reg_text)
    ARCH.write_text(arch_text)
    print(f"wrote {REG.relative_to(REPO)} ({len(reg_text):,} B, was {len(reg_before):,} B) and "
          f"{ARCH.relative_to(REPO)} ({len(arch_text):,} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
