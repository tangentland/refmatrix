"""Stack detection: which stack packs a project selects (task-H1.c D2; ADR-0007 #stack-detection).

task-H1.c1 (plan-32, 2026-11-26). A stack pack is a rule half `templates/rules/stack-<x>.md` and
its role cells `templates/skills/<role>-<x>/` (task-H1.b D6). Until H1.c no project selected
one, so every pack file was left out of every project (H1.b's gate in `instructions.load_layers`).
Here the rule half's frontmatter says how its stack is found:

    detect:
      manifests: ["pyproject.toml", "requirements*.txt"]  # basename globs over tracked paths
      extensions: [".py"]                                  # at least MIN_FILES tracked files
      requires: node                                       # a framework pack names its stack
      dependencies: ["express"]                            # found only in a manifest's list
    supplies: {test-runner: "pytest", ...}                 # read by c3's parameters (D13)

and `detect` turns one `git ls-files -z` of the project into the `stacks` record of
`.claude/rmx-hooks.json`: what was detected and by what, plus the extension groups no pack
claims. Selected is detected plus the project's `include`, minus its `exclude`; a framework is
selected only while its base stack is (L281 T11).

Every branch is said in a line the caller prints: a detection, an include, an exclude over a
detection, a framework left out for want of its base, vendored files dropped, an unmatched
group, no tracked file, no `.git`. A `git` that fails or runs past `LS_FILES_TIMEOUT_S` raises
`DetectionError`: `--apply` writes nothing and `--check` fails naming it, because reading a
failed read as "no stack" would silently uninstall every pack (mutation M6). Nothing here calls
the daemon or opens the store.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

# A stack is detected from its extension at this many tracked files (ADR-0007 #stack-detection).
MIN_FILES = 5
# The one `git ls-files` is bounded; the knob is read from the environment so a test can hold
# `git` past a short budget instead of sitting out ten seconds (RED's trap T2).
LS_FILES_TIMEOUT_S = 10.0
LS_FILES_TIMEOUT_ENV = "RMX_LS_FILES_TIMEOUT_S"
# A path with one of these segments is someone else's code: dropped from every count, and the
# drop is counted and printed (RED's trap T5 pins `vendor/`).
VENDORED_SEGMENTS = ("vendor", "_vendor", "node_modules", "third_party", "third-party")
# The only files dependency names are read from (D2). Another manifest is not read for them.
DEPENDENCY_FILES = ("package.json", "pyproject.toml", "requirements*.txt")
DETECT_KEYS = frozenset({"manifests", "extensions", "requires", "dependencies"})
# bsd-h1c1 r1 M1 (L332): the first packs (ADR-0007 #packs-first) ship role cells before their
# rule half; with no `detect:` map nothing names their extensions, so "695 tracked .py file(s)
# match no pack" read as if no python pack existed. This table is used ONLY to say so on the
# unmatched line, for a stack that has pack files but no rule half; detection never reads it.
# H1.d's rule halves carry `detect:` and make each entry moot.
CELLS_ONLY_HINTS = {".py": "python", ".js": "node", ".mjs": "node", ".cjs": "node",
                    ".ts": "node", ".sh": "shell", ".sql": "postgres"}
RULES_PKG = "refmatrix.templates.rules"
_RULE_RE = re.compile(r"stack-([A-Za-z0-9][A-Za-z0-9_.-]*)\.md")
_REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_COMMON_DIR", "GIT_PREFIX")


class DetectionError(Exception):
    """Stack detection could not run (a failed or held `git ls-files`, a pack whose `detect:`
    map is malformed). One line naming the cause; the caller writes nothing on it."""


@dataclass(frozen=True)
class Pack:
    """One stack pack's detection contract, read from its rule half's frontmatter."""
    name: str
    manifests: tuple = ()
    extensions: tuple = ()
    requires: "str | None" = None
    dependencies: tuple = ()
    supplies: "dict | None" = None


@dataclass
class Detection:
    """`detect`'s answer. `detected` and `unmatched` are what `--apply` records under `stacks`;
    `selected` is what the render installs; `lines` say every branch taken. `unmatched` is
    the sorted list of extensions only (L332 M1: a count moves on every commit, so recording it
    churned the tracked flags file); `unmatched_counts` holds the counts the lines print."""
    detected: "dict[str, dict]" = field(default_factory=dict)
    unmatched: "list[str]" = field(default_factory=list)
    unmatched_counts: "dict[str, int]" = field(default_factory=dict)
    selected: "list[str]" = field(default_factory=list)
    lines: "list[str]" = field(default_factory=list)

    def signature(self) -> "dict[str, str]":
        """{stack: what detected it}: what `--check` compares, never the counts (#d2)."""
        return {k: str(v.get("by")) for k, v in self.detected.items()}


def _str_list(v, where: str, key: str) -> tuple:
    if v is None:
        return ()
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
        raise DetectionError(f"{where}: `detect.{key}` must be a list of non-empty strings")
    return tuple(v)


def packs() -> "dict[str, Pack]":
    """{stack: Pack} of every packaged rule half `rules/stack-<x>.md`, read from the package
    this process imports. A rule half with no `detect:` map is a pack that is only ever
    selected by `include`; a malformed one raises `DetectionError` naming the file."""
    import yaml

    from refmatrix import instructions
    out: "dict[str, Pack]" = {}
    try:
        node = resources.files(RULES_PKG)
        children = sorted(node.iterdir(), key=lambda c: c.name)
    except (ModuleNotFoundError, FileNotFoundError):
        return out
    for c in children:
        m = _RULE_RE.fullmatch(c.name)
        if not m or not c.is_file():
            continue
        name = m.group(1)
        where = f"refmatrix/templates/rules/{c.name}"
        try:
            head, _ = instructions._split_frontmatter(c.read_bytes().decode("utf-8"), where)
            fm = yaml.load(head or "", Loader=instructions._yaml_loader()) or {}
        except (instructions.UnitError, UnicodeDecodeError, yaml.YAMLError) as e:
            raise DetectionError(f"{where}: cannot read its frontmatter ({e})") from e
        det = fm.get("detect") if isinstance(fm, dict) else None
        if det is None:
            det = {}
        if not isinstance(det, dict):
            raise DetectionError(f"{where}: `detect:` must be a map")
        extra = sorted(set(det) - DETECT_KEYS)
        if extra:
            raise DetectionError(f"{where}: unknown `detect:` key(s) {', '.join(extra)} "
                                 f"(known: {', '.join(sorted(DETECT_KEYS))})")
        req = det.get("requires")
        if req is not None and not (isinstance(req, str) and req):
            raise DetectionError(f"{where}: `detect.requires` must name one stack")
        sup = fm.get("supplies") if isinstance(fm.get("supplies"), dict) else None
        out[name] = Pack(name=name,
                         manifests=_str_list(det.get("manifests"), where, "manifests"),
                         extensions=tuple(e.lower() for e in
                                          _str_list(det.get("extensions"), where, "extensions")),
                         requires=req,
                         dependencies=_str_list(det.get("dependencies"), where, "dependencies"),
                         supplies=sup)
    return out


def ls_files_timeout() -> float:
    raw = os.environ.get(LS_FILES_TIMEOUT_ENV)
    if raw is None or not raw.strip():
        return LS_FILES_TIMEOUT_S
    try:
        v = float(raw)
    except ValueError as e:
        raise DetectionError(f"{LS_FILES_TIMEOUT_ENV}={raw!r} is not a number of seconds") from e
    if v <= 0:
        raise DetectionError(f"{LS_FILES_TIMEOUT_ENV}={raw!r} must be above 0")
    return v


def tracked_files(project_root: Path) -> "list[str]":
    """The project's tracked paths, from ONE `git ls-files -z` bounded by the knob. A failure,
    a timeout or a missing git raises `DetectionError` naming `git ls-files`."""
    timeout = ls_files_timeout()
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_DROP}
    env["GIT_TERMINAL_PROMPT"] = "0"
    cmd = ["git", "-C", str(project_root), "ls-files", "-z"]
    try:
        r = subprocess.run(cmd, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise DetectionError(f"stack detection: `git ls-files` in {project_root} did not finish "
                             f"within {timeout:g} s ({LS_FILES_TIMEOUT_ENV}); no stack can be "
                             "detected") from e
    except OSError as e:
        raise DetectionError(f"stack detection: `git ls-files` in {project_root} could not run "
                             f"({type(e).__name__}: {e})") from e
    if r.returncode != 0:
        err = " / ".join(ln.strip() for ln in r.stderr.decode("utf-8", "replace").splitlines()
                         if ln.strip())
        raise DetectionError(f"stack detection: `git ls-files` in {project_root} exited "
                             f"{r.returncode}: {err or '(no output)'}; no stack can be detected")
    return [p for p in r.stdout.decode("utf-8", "surrogateescape").split("\0") if p]


def _vendored(path: str) -> bool:
    return any(seg in VENDORED_SEGMENTS for seg in path.split("/")[:-1])


def _ext(path: str) -> str:
    base = path.rsplit("/", 1)[-1]
    if base.startswith(".") and base.count(".") == 1:
        return ""
    return ("." + base.rsplit(".", 1)[1].lower()) if "." in base else ""


def _dependency_names(project_root: Path, rel: str) -> "set[str]":
    """The dependency names one dependency file lists. Raises `DetectionError` on a file that
    is tracked but cannot be read or parsed (a silent empty list would read as "no framework")."""
    p = Path(project_root) / rel
    base = rel.rsplit("/", 1)[-1]
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise DetectionError(f"stack detection: cannot read the dependencies of {rel} "
                             f"({type(e).__name__}: {e})") from e
    names: "set[str]" = set()
    try:
        if base == "package.json":
            data = json.loads(text)
            for key in ("dependencies", "devDependencies", "peerDependencies",
                        "optionalDependencies"):
                section = data.get(key) if isinstance(data, dict) else None
                if isinstance(section, dict):
                    names.update(str(k) for k in section)
        elif base == "pyproject.toml":
            import tomllib
            data = tomllib.loads(text)
            proj = data.get("project") or {}
            reqs = list(proj.get("dependencies") or [])
            for group in (proj.get("optional-dependencies") or {}).values():
                reqs += list(group or [])
            for req in reqs:
                m = _REQ_NAME_RE.match(str(req))
                if m:
                    names.add(m.group(1))
            poetry = ((data.get("tool") or {}).get("poetry") or {})
            names.update(str(k) for k in (poetry.get("dependencies") or {}))
            for group in (poetry.get("group") or {}).values():
                names.update(str(k) for k in ((group or {}).get("dependencies") or {}))
        else:
            for ln in text.splitlines():
                ln = ln.split("#", 1)[0].strip()
                if not ln or ln.startswith("-"):
                    continue
                m = _REQ_NAME_RE.match(ln)
                if m:
                    names.add(m.group(1))
    except (ValueError, AttributeError, TypeError) as e:
        raise DetectionError(f"stack detection: cannot parse the dependencies of {rel} "
                             f"({type(e).__name__}: {e})") from e
    return {_norm(n) for n in names}


def _norm(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def detect(project_root: "Path | str", *, include=(), exclude=(),
           pack_map: "dict[str, Pack] | None" = None, known=()) -> Detection:
    """Detect the project's stacks and select its packs (#d2). See the module docstring."""
    project_root = Path(project_root)
    pack_map = packs() if pack_map is None else pack_map
    include, exclude = list(include or []), list(exclude or [])
    det = Detection()
    say = det.lines.append
    git = (project_root / ".git").exists()
    if git:
        tracked = tracked_files(project_root)
        if not tracked:
            say(f"stacks: no tracked file in {project_root}: cores only, no stack detected")
        kept = [p for p in tracked if not _vendored(p)]
        dropped = len(tracked) - len(kept)
        if dropped:
            say(f"stacks: {dropped} tracked file(s) under a vendored directory "
                f"({', '.join(VENDORED_SEGMENTS)}) dropped, not counted")
        names = {}
        for p in kept:
            names.setdefault(p.rsplit("/", 1)[-1], p)
        basenames = sorted(names)
    else:
        say(f"stacks: no .git in {project_root}: stacks detected from manifests at the project "
            "root only")
        kept = []
        try:
            basenames = sorted(c.name for c in project_root.iterdir() if c.is_file())
        except OSError as e:
            raise DetectionError(f"stack detection: cannot list {project_root} ({e})") from e
        names = {b: b for b in basenames}
    ext_count: "dict[str, int]" = {}
    for p in kept:
        e = _ext(p)
        if e:
            ext_count[e] = ext_count.get(e, 0) + 1

    def files_of(pk: Pack) -> int:
        return sum(ext_count.get(e, 0) for e in pk.extensions)

    dep_cache: "dict[str, set[str]] | None" = None

    def deps() -> "dict[str, set[str]]":
        nonlocal dep_cache
        if dep_cache is None:
            dep_cache = {}
            files = kept if git else basenames
            for rel in files:
                base = rel.rsplit("/", 1)[-1]
                if any(fnmatch.fnmatchcase(base, g) for g in DEPENDENCY_FILES):
                    dep_cache[rel] = _dependency_names(project_root, rel)
        return dep_cache

    # base stacks first: a manifest, else MIN_FILES files of an extension, else (a pack with
    # `dependencies` and no `requires`) a dependency
    for name in sorted(pack_map):
        pk = pack_map[name]
        if pk.requires is not None:
            continue
        by = None
        if pk.dependencies:
            by = _dependency_by(pk, deps())
        else:
            hit = sorted(b for b in basenames
                         if any(fnmatch.fnmatchcase(b, g) for g in pk.manifests))
            if hit:
                by = f"manifest {hit[0]}"
            elif pk.extensions and files_of(pk) >= MIN_FILES:
                by = f"extension {', '.join(pk.extensions)}"
        if by is not None:
            det.detected[name] = {"by": by, "files": files_of(pk)}
            say(f"stacks: {name} detected ({by}, {files_of(pk)} file(s))")
    selected = set(det.detected) | {n for n in include if pack_map.get(n) is None
                                    or pack_map[n].requires is None}
    # frameworks: found only in a manifest's list, and selected only while their base stack
    # is (L281 T11). Repeated until nothing changes, so a framework on a framework resolves.
    frameworks = sorted(n for n, pk in pack_map.items() if pk.requires is not None)
    said_without: "set[str]" = set()
    changed = True
    while changed:
        changed = False
        base_ok = selected - set(exclude)
        for name in frameworks:
            if name in selected:
                continue
            pk = pack_map[name]
            by = _dependency_by(pk, deps()) if pk.dependencies else None
            wanted = by is not None or name in include
            if not wanted:
                continue
            if pk.requires not in base_ok:
                if name not in said_without:
                    said_without.add(name)
                    why = f"{by}" if by else "include"
                    say(f"stacks: {name} not selected ({why}): it requires {pk.requires}, "
                        "which is not selected (not detected or included)")
                continue
            if by is not None:
                det.detected[name] = {"by": by, "files": files_of(pk)}
                say(f"stacks: {name} detected ({by}; requires {pk.requires}, selected)")
            selected.add(name)
            changed = True
    for name in frameworks:
        pk = pack_map[name]
        if (pk.requires in selected and name not in selected and pk.dependencies
                and name not in said_without):
            say(f"stacks: {name} not detected: none of {', '.join(pk.dependencies)} is in "
                f"the dependencies of {', '.join(DEPENDENCY_FILES)} (another manifest is not "
                "read for dependencies)")
    for name in include:
        if name in det.detected:
            continue
        if name in selected:
            say(f"stacks: {name} selected by include (.claude/rmx-hooks.json stacks.include)")
    for name in exclude:
        if name in selected:
            what = (f"detected ({det.detected[name]['by']})" if name in det.detected
                    else "included")
            say(f"stacks: {name} {what} but excluded (stacks.exclude): not installed")
    det.selected = sorted(selected - set(exclude))
    claimed = {e for pk in pack_map.values() for e in pk.extensions}
    det.unmatched_counts = {e: n for e, n in sorted(ext_count.items())
                            if n >= MIN_FILES and e not in claimed}
    det.unmatched = list(det.unmatched_counts)
    for e, n in det.unmatched_counts.items():
        stack = CELLS_ONLY_HINTS.get(e)
        if stack is not None and stack in set(known) and stack not in pack_map:
            say(f"stacks: {n} tracked {e} file(s) match no pack's detection: the {stack} pack "
                "has cells only (no rule half with `detect:`), so only stacks.include selects "
                "it (unmatched, recorded)")
        else:
            say(f"stacks: {n} tracked {e} file(s) match no pack (unmatched, recorded)")
    det.detected = dict(sorted(det.detected.items()))
    return det


def _dependency_by(pk: Pack, dep_map: "dict[str, set[str]]") -> "str | None":
    for want in pk.dependencies:
        for rel in sorted(dep_map):
            if _norm(want) in dep_map[rel]:
                return f"dependency {want} in {rel}"
    return None
