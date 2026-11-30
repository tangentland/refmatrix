#!/usr/bin/env python3
"""Keep `src/refmatrix/templates/VERSIONS.json`: every released (version, source_sha) of each
packaged instruction file, append-only (task-H1.c D7, L241).

task-H1.c2 (2026-11-29). `rmx install-hooks --check` classes an installed copy by the row its
`source_sha` equals: the last row is `current`, an older one is `stale` (replaced by `--apply`),
none is a `local edit` (backed up before `--force` replaces it). That only holds while each
template's `metadata.version` and `source_sha` equal its LAST row, so this script is both the
guard and the one writer:

    scripts/template-versions.py            # check: exit 1 naming each file that disagrees
    scripts/template-versions.py --append   # append a row for each file bumped since its last

A body edited with no version bump, a bump with no row and a lowered version each fail the
check, and `--append` refuses the first and the last (it writes nothing). `--templates DIR`
reads another templates tree (an older release's, to seed its rows; a planted copy in a test);
`--versions FILE` names the table (default `DIR/VERSIONS.json`). `source_sha` is
`refmatrix.instructions.source_sha` from this checkout's `src/`, the function the installer
classes copies with.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from refmatrix import instructions  # noqa: E402

# the packaged instruction files: agents and commands (`*.md`), the unit dirs and the practices
_TOP = ("agents", "commands", "triggers", "checks", "rules", "skills", "practices")
SCHEMA = 1
ABOUT = ("Every released (version, source_sha) of each packaged instruction file, oldest first; "
         "append-only, written by scripts/template-versions.py (task-H1.c D7, L241)")


def packaged(templates: Path) -> "dict[str, str]":
    """{path under templates/: text} of every packaged instruction file (`.md`), sorted."""
    out = {}
    for top in _TOP:
        base = templates / top
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            if "__pycache__" in p.parts:
                continue
            out[p.relative_to(templates).as_posix()] = p.read_text(encoding="utf-8")
    return dict(sorted(out.items()))


def load(versions: Path) -> dict:
    if not versions.exists():
        return {"schema": SCHEMA, "about": ABOUT, "files": {}}
    doc = json.loads(versions.read_text(encoding="utf-8"))
    if not (isinstance(doc, dict) and isinstance(doc.get("files"), dict)):
        raise SystemExit(f"{versions}: not a VERSIONS table (no `files` map)")
    return doc


def problems(files: "dict[str, str]", table: dict, *, appending: bool,
             unversioned: "str | None" = None) -> "tuple[list, dict]":
    """(problems, rows to append). A problem names the file and what to do. `unversioned`
    (seeding only): the version a file with no `metadata.version` is recorded at."""
    bad, add = [], {}
    for rel, text in files.items():
        v = instructions.file_version(text) or unversioned
        sha = instructions.source_sha(text)
        if instructions.version_key(v) is None:
            bad.append(f"{rel}: no semver `metadata.version` in its frontmatter (found {v!r})")
            continue
        rows = table["files"].get(rel) or []
        last = rows[-1] if rows else None
        if last is None or instructions.version_key(v) > instructions.version_key(
                last["version"]):
            if appending:
                add[rel] = {"version": v, "sha": sha}
            else:
                had = f"its last row is {last['version']}" if last else "it has no row"
                bad.append(f"{rel}: version {v} has no row ({had}); run "
                           "`scripts/template-versions.py --append`")
            continue
        if instructions.version_key(v) < instructions.version_key(last["version"]):
            bad.append(f"{rel}: version {v} is lower than its last row {last['version']}; a "
                       "version never goes down")
        elif sha != last["sha"]:
            bad.append(f"{rel}: its body changed with no version bump (still {v}; source_sha "
                       f"{sha[:12]}, the {v} row's is {last['sha'][:12]}); bump "
                       "`metadata.version` (patch: wording, minor: a new section, major: a "
                       "contract changed shape), then run `--append`")
    return bad, add


def history(files: "dict[str, str]", table: dict,
            unversioned: "str | None" = None) -> "tuple[list, list]":
    """(problems, (rel, index, row) inserts) for `--history`: each file of an OLDER release's
    tree is recorded at its place among the rows, before the first row of an equal or higher
    version, so the last row stays the template's own (bsd-h1c2 r1 S2, bug-393: 0.88.0 shipped
    1.0.0 bodies that the current 1.0.0 replaced with no bump). A body the table already holds
    is skipped; a version above a file's last row, or a file with no row, is `--append`'s."""
    bad, ins = [], []
    for rel, text in files.items():
        v = instructions.file_version(text) or unversioned
        sha = instructions.source_sha(text)
        rows = table["files"].get(rel) or []
        if instructions.version_key(v) is None:
            bad.append(f"{rel}: no semver `metadata.version` in its frontmatter (found {v!r})")
            continue
        if any(r.get("sha") == sha for r in rows):
            continue
        if not rows or instructions.version_key(v) > instructions.version_key(
                rows[-1]["version"]):
            bad.append(f"{rel}: version {v} is above its last row (or it has none): a newer "
                       "body is `--append`'s, not `--history`'s")
            continue
        at = next(i for i, r in enumerate(rows)
                  if instructions.version_key(r["version"]) >= instructions.version_key(v))
        ins.append((rel, at, {"version": v, "sha": sha}))
    return bad, ins


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--templates", type=Path, default=REPO / "src" / "refmatrix" / "templates")
    ap.add_argument("--versions", type=Path, default=None)
    ap.add_argument("--append", action="store_true",
                    help="append a row for each file whose version is above its last row")
    ap.add_argument("--history", action="store_true",
                    help="record the bodies of an OLDER release's tree (--templates) at their "
                         "place among the rows, before the last; never the last row")
    ap.add_argument("--unversioned-as", default=None, metavar="VERSION",
                    help="with --append, seeding an older release's tree: record a file that "
                         "carries no metadata.version (a body released before versions) at "
                         "VERSION, e.g. 0.0.0")
    a = ap.parse_args(argv)
    versions = a.versions or a.templates / instructions.VERSIONS_REL
    files = packaged(a.templates)
    if not files:
        print(f"template-versions: no packaged file under {a.templates}", file=sys.stderr)
        return 1
    table = load(versions)
    if a.unversioned_as and not (a.append or a.history):
        ap.error("--unversioned-as seeds rows: it needs --append or --history")
    if a.history and a.append:
        ap.error("--history and --append are two writers; pass one")
    if a.history:
        bad, ins = history(files, table, unversioned=a.unversioned_as)
        if bad:
            print(f"template-versions: {len(bad)} file(s) refused by --history; nothing was "
                  "written:", file=sys.stderr)
            for b in bad:
                print(f"  {b}", file=sys.stderr)
            return 1
        for rel, at, row in sorted(ins, key=lambda x: (x[0], -x[1])):
            table["files"][rel].insert(at, row)
            print(f"history {rel} {row['version']} {row['sha'][:12]} (row {at + 1})")
        versions.write_text(json.dumps(table, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
        print(f"template-versions: {len(ins)} history row(s) recorded in {versions}")
        return 0
    bad, add = problems(files, table, appending=a.append, unversioned=a.unversioned_as)
    if bad:
        print(f"template-versions: {len(bad)} file(s) disagree with {versions}"
              + ("; nothing was written" if a.append else "") + ":", file=sys.stderr)
        for b in bad:
            print(f"  {b}", file=sys.stderr)
        return 1
    if a.append:
        for rel, row in add.items():
            table["files"].setdefault(rel, []).append(row)
            print(f"append {rel} {row['version']} {row['sha'][:12]}")
        table["files"] = dict(sorted(table["files"].items()))
        table.setdefault("schema", SCHEMA)
        table.setdefault("about", ABOUT)
        versions.write_text(json.dumps(table, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"template-versions: {len(add)} row(s) appended to {versions}")
        return 0
    print(f"template-versions: {len(files)} file(s); each version and source_sha equals its "
          f"last row in {versions}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
