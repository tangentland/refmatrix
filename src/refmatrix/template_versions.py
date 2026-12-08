"""The packaged instruction files' version table, `templates/VERSIONS.json`: what the
`scripts/template-versions.py` writer and the `template-versions` commit check judge with (one
`problems`, never a copy; bug-680, L599: bug-635's class guard). Every released (version,
source_sha) of each packaged file, append-only (task-H1.c D7, L241). Moved from the script
2026-12-08 so the commit check (`checks.builtin_template_versions`) judges with the same
function the writer refuses with."""
from __future__ import annotations

import json
from pathlib import Path

from refmatrix import instructions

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


def parse(text: str, where: str) -> dict:
    """A VERSIONS table from its JSON `text` (bsd-680 M3: the one reader `load` and the commit
    check share). Raises ValueError naming `where` for text that is not JSON or not a table."""
    try:
        doc = json.loads(text)
    except ValueError as e:
        raise ValueError(f"{where}: not JSON ({e})") from e
    if not (isinstance(doc, dict) and isinstance(doc.get("files"), dict)):
        raise ValueError(f"{where}: not a VERSIONS table (no `files` map)")
    return doc


def load(versions: Path) -> dict:
    if not versions.exists():
        return {"schema": SCHEMA, "about": ABOUT, "files": {}}
    return parse(versions.read_text(encoding="utf-8"), str(versions))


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
                       "contract changed shape), then run "
                       "`scripts/template-versions.py --append`")
    return bad, add
