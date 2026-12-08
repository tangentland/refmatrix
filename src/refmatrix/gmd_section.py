"""The section verb's engine (task 35.4, plan-35, POP row 1s): resolve a `<doc-id>#<anchor>` ref
to a GMD file in a git work tree, hold it to the scope, run the GMD toolkit's `section.py` on it
and map the toolkit's answer.

WHY (2026-12-08, task 35.4 D1-D7). A bookkeeping edit read and rewrote a whole file (the POP is
34 KB; one row is a few hundred bytes). L536 (35.0 Q1 = a) put the extent, the graph diff and the
write contract once in the GMD toolkit (`tools/gmd/section.py`, canonical home
`~/claude_tools/gmd`); this module adds only what the toolkit cannot know: a doc id, the tree,
the scope, and the budget. It never parses a section itself: anchor addressing, extents, the
shape gates, the graph diff, lint, `base` and the no-op rule are the toolkit's, and its
refusals are passed on verbatim.

The steps, each the spec's:

- the tree is the git work tree of `repo` (`checks.toplevel`); a write needs `repo` (the verb
  checks that), a read defaults to `root.parent`'s tree (D2);
- the ref is `<doc>#<anchor>`, optionally `[[...]]`; a `<doc>` ending in `.md` or `.gmd` is a path
  (absolute or relative to the tree), anything else a doc id, looked up by a walk of the tree's
  files (`ingest_gmd.collect_gmd_files`, frontmatter only), never the store: the literal `id`,
  then `<project>/<id>`, then a GMD doc's filename stem, the first step with a match winning and
  two matches at it ambiguous (1s D2);
- the scope: the resolved path is inside the tree and not under `.git/`, `.refmatrix/` or
  `~/.claude/projects/` (1s D5), so a symlink out of the tree and a sibling whose path merely
  starts with the tree's string are both refused;
- the toolkit is the tree's `tools/gmd/section.py`, else `~/claude_tools/gmd/section.py`, else
  refused naming both (D3, Q2 = Q300 a); never the running code's own tree;
- it runs as `[python, toolkit, <args>, --json]` from the tree's top, content on stdin, in its own
  session, bounded by the budget the verb passes (D3 "The budget"): the lock wait L
  (`RMX_SECTION_LOCK_WAIT_S`, 10 s) and the lint bound T are cut from it;
- exit 0 is the parsed JSON (its keys checked) plus `ref`, `doc_id`, `repo`, `path`, `toolkit`;
  exit 1 a `SectionError` carrying the toolkit's stderr whole; exit 2 a `SectionArgsError`
  carrying it. A refusal is never read from stdout (the stream rule, 35.0 D4).

It imports `checks`, `ingest_gmd`, `subproc` and `envknob`, never `verbs` or `cli` (ADR 0006 L2):
the verb in `verbs.py` maps `SectionArgsError` to `VerbArgsError` and `SectionError` to
`VerbError`.
"""
from __future__ import annotations

import json
import os
import pwd
import signal
import subprocess
import time
from pathlib import Path

LOCK_WAIT_ENV = "RMX_SECTION_LOCK_WAIT_S"
# The verb's whole bound, R before the walk (green-354 A3, CLAUDE.md #test-discipline rule 6: a
# budget has a test-sized knob and one test at the real default). Unset, it is the verb's
# declared timeout (`verbs.verb_timeout("rmx_section", action)`, SYNC_DEADLINE_S = 25 s).
DEADLINE_ENV = "RMX_SECTION_DEADLINE_S"
DEFAULT_LOCK_WAIT_S = 10.0
# D3 "The budget": the lock wait is at most R - 4 s, and each of the two lint runs gets
# (R - L - 2 s) / 2; under 1 s the call is refused without running the toolkit.
_LOCK_RESERVE_S = 4.0
_LINT_RESERVE_S = 2.0
_MIN_LINT_S = 1.0
# Bytes of a file read to find its frontmatter during the doc-id walk; a frontmatter that is not
# closed within them is read whole.
_PEEK_BYTES = 4096

ACTIONS = ("read", "replace", "attr_get", "attr_set")
WRITE_ACTIONS = frozenset({"replace", "attr_set"})

# The keys the verb reads from the toolkit's JSON, per action (D3 "The JSON the verb reads"). A
# `section set` no-op carries `changed`, `applied`, `base` and `sha` only; a change adds the diff,
# the graph and the lint; an apply adds `sha`.
_KEYS = {
    "read": ("anchor", "kind", "level", "lines", "bytes", "sha", "text", "truncated", "children"),
    "replace": ("changed", "applied", "base"),
    "attr_get": ("anchor", "kind", "gmd", "attrs", "inline"),
    "attr_set": ("changed", "applied", "diff", "attrs", "sha"),
}
_REPLACE_CHANGED_KEYS = ("diff", "graph", "lint")


class SectionError(Exception):
    """Refused (the CLI's exit 1): the verb maps it to `VerbError`."""


class SectionArgsError(SectionError):
    """A usage error (the CLI's exit 2): the verb maps it to `VerbArgsError`."""


# ---- the tree, the ref, the doc -----------------------------------------------------------------

def tree_top(where: "Path | str") -> Path:
    """The git work tree root of `where`; refused, named, when it is in none."""
    from refmatrix import checks
    try:
        return checks.toplevel(Path(where))
    except checks.CheckError:
        raise SectionError(f"{where} is not inside a git work tree") from None


def split_ref(ref: str) -> "tuple[str, str | None]":
    """(`<doc>`, `<anchor>` or None) of a ref; `[[...]]` is unwrapped (1s D2)."""
    r = (ref or "").strip()
    if r.startswith("[[") and r.endswith("]]"):
        r = r[2:-2].strip()
    doc, sep, anchor = r.rpartition("#")
    if not sep:
        doc, anchor = r, None
    if not doc:
        raise SectionArgsError(f"{ref!r}: a ref is <doc-id>#<anchor> (or a path ending in .md "
                               "or .gmd); the doc is empty")
    return doc, anchor


def _frontmatter(path: Path) -> dict:
    """The frontmatter of `path`, read from its first bytes (the whole file when the block is not
    closed within them). Raises `OSError` / `UnicodeDecodeError` for the caller to count."""
    from refmatrix.ingest_gmd import _parse_frontmatter
    with open(path, "rb") as fh:
        head = fh.read(_PEEK_BYTES)
        text = head.decode("utf-8", errors="strict") if len(head) < _PEEK_BYTES else None
        if text is None:
            lines = head.decode("utf-8", errors="ignore").splitlines()
            closed = (bool(lines) and lines[0].strip() == "---"
                      and any(ln.strip() == "---" for ln in lines[1:-1]))
            text = (head.decode("utf-8", errors="ignore") if closed
                    else (head + fh.read()).decode("utf-8"))
    return _parse_frontmatter(text.splitlines())[0]


def project_name(top: Path) -> str:
    """The tree's GMD project: `.gmd/config.yml` `project:`, else the tree's directory name
    (SPEC #project-namespace)."""
    cfg = top / ".gmd" / "config.yml"
    try:
        for ln in cfg.read_text(encoding="utf-8").splitlines():
            k, sep, v = ln.partition(":")
            if sep and k.strip() == "project" and not ln.startswith((" ", "\t")):
                v = v.split("#", 1)[0].strip().strip("\"'")
                if v:
                    return v
    except FileNotFoundError:
        pass
    except (OSError, UnicodeDecodeError) as e:
        raise SectionError(f"cannot read {cfg}: {type(e).__name__}: {e}") from None
    return top.name


def _rel(top: Path, p: Path) -> str:
    try:
        return str(p.relative_to(top))
    except ValueError:
        return str(p)


def _home_dirs() -> "list[Path]":
    """`~` as `$HOME` says and as the password database says (a sandbox moves the first)."""
    out = [Path.home()]
    try:
        pw = Path(pwd.getpwuid(os.getuid()).pw_dir)
        if pw not in out:
            out.append(pw)
    except KeyError:
        pass
    return out


def in_scope(top: Path, path: Path, ref: str) -> Path:
    """The resolved `path`, held to 1s D5: inside the tree by resolved path (never a string
    prefix: `<x>/proj2` starts with `<x>/proj`), not under `.git/` or `.refmatrix/`, not a memory
    file under `~/.claude/projects/`."""
    real = path.resolve()
    rtop = top.resolve()
    for home in _home_dirs():
        mem = (home / ".claude" / "projects").resolve()
        if real == mem or mem in real.parents:
            raise SectionError(f"{ref}: {real} is a memory file under {mem}; the section verb "
                               "does not write the memory store's files")
    if real != rtop and rtop not in real.parents:
        raise SectionError(f"{ref}: {real} is outside the tree {rtop}")
    parts = real.relative_to(rtop).parts
    for bad in (".git", ".refmatrix"):
        if bad in parts:
            raise SectionError(f"{ref}: {_rel(rtop, real)} is under {bad}/, a store or repository "
                               "file the section verb does not address")
    return real


def resolve_doc(top: Path, doc: str, ref: str) -> "tuple[Path, str]":
    """(resolved path, doc id) of `<doc>` in the tree (1s D2): a path, else the doc-id walk."""
    from refmatrix.ingest_gmd import frontmatter_doc_id, frontmatter_type_refusal
    if doc.endswith((".md", ".gmd")):
        p = Path(doc)
        real = in_scope(top, p if p.is_absolute() else top / p, ref)
        if not real.is_file():
            raise SectionError(f"{ref}: no such file {_rel(top.resolve(), real)} in {top}")
        try:
            fm = _frontmatter(real)
        except (OSError, UnicodeDecodeError) as e:
            raise SectionError(f"{ref}: cannot read {real}: {type(e).__name__}: {e}") from None
        why = frontmatter_type_refusal(fm)
        if why:
            raise SectionError(f"{ref}: not a GMD doc the verb can address: {why}")
        if "gmd" not in fm:
            raise SectionError(f"{ref}: {_rel(top.resolve(), real)} is not a GMD doc (no `gmd:` "
                               "frontmatter)")
        return real, frontmatter_doc_id(fm) or real.stem
    return _walk(top, doc, ref)


def _walk(top: Path, doc: str, ref: str) -> "tuple[Path, str]":
    from refmatrix.ingest_gmd import collect_gmd_files, frontmatter_doc_id
    project = project_name(top)
    qualified = doc if doc.startswith(project + "/") else f"{project}/{doc}"
    by_id: "list[Path]" = []
    by_project: "list[Path]" = []
    by_stem: "list[Path]" = []
    ids: "dict[Path, str]" = {}
    unreadable: "list[str]" = []
    ignored: "list[Path]" = []
    for p in collect_gmd_files([top], ignored=ignored):
        try:
            fm = _frontmatter(p)
        except (OSError, UnicodeDecodeError) as e:
            unreadable.append(f"{_rel(top, p)} ({type(e).__name__})")
            continue
        if "gmd" not in fm:
            continue
        doc_id = frontmatter_doc_id(fm)
        ids[p] = doc_id or p.stem
        if doc_id == doc:
            by_id.append(p)
        if doc_id and f"{project}/{doc_id}" == qualified:
            by_project.append(p)
        if p.stem == doc:
            by_stem.append(p)
    for hits in (by_id, by_project, by_stem):
        if len(hits) == 1:
            return in_scope(top, hits[0], ref), ids[hits[0]]
        if len(hits) > 1:
            raise SectionError(f"{ref}: ambiguous: {len(hits)} GMD docs match `{doc}`: "
                               + ", ".join(_rel(top, p) for p in hits))
    tail = (f"; {len(unreadable)} file(s) could not be read: {', '.join(unreadable[:5])}"
            if unreadable else "")
    raise SectionError(f"{ref}: no GMD doc in {top} matches: tried the id `{doc}`, the project "
                       f"id `{qualified}` (project `{project}`) and the filename stem `{doc}`"
                       + tail)


# ---- the toolkit --------------------------------------------------------------------------------

def find_toolkit(top: Path) -> Path:
    """The tree's `tools/gmd/section.py`, else the canonical home's (D3, Q2 = Q300 a)."""
    tree = top / "tools" / "gmd" / "section.py"
    home = Path.home() / "claude_tools" / "gmd" / "section.py"
    for cand in (tree, home):
        if cand.is_file():
            return cand
    raise SectionError(f"no GMD toolkit: neither {tree} nor {home} exists")


def deadline(declared_s: float) -> float:
    """The verb's bound: `RMX_SECTION_DEADLINE_S` when set (a test-sized budget), else the
    declared timeout the verb passes. A malformed value is the declared one, warned once
    (`envknob.env_float`)."""
    from refmatrix.envknob import env_float
    return env_float(DEADLINE_ENV, declared_s, logger=__name__)


def budget(deadline_s: float, spent_s: float) -> "tuple[float, float, float]":
    """(R, L, T) of D3 "The budget": R the time left, L the lock wait, T each lint run's bound."""
    from refmatrix.envknob import env_float
    r = deadline_s - spent_s
    lock = min(env_float(LOCK_WAIT_ENV, DEFAULT_LOCK_WAIT_S, logger=__name__),
               r - _LOCK_RESERVE_S)
    lock = max(lock, 0.0)
    lint = (r - lock - _LINT_RESERVE_S) / 2
    return r, lock, lint


def _argv(action: str, target: str, *, key, values, unset, apply: bool, base, drop_anchors,
          drop_edges, max_bytes: int, lock: float, lint: float) -> "list[str]":
    if action == "read":
        return ["section", "get", target, f"--max-bytes={max_bytes}"]
    if action == "attr_get":
        return ["attr", "get", target] + ([key] if key else [])
    timing = [f"--lint-timeout={lint:.3f}", f"--lock-wait={lock:.3f}"]
    if action == "replace":
        out = ["section", "set", target, "--content-file=-", f"--max-bytes={max_bytes}"]
        if base is not None:
            out.append(f"--base={base}")
        if apply:
            out.append("--apply")
        out += [f"--drop-anchor={a}" for a in drop_anchors or ()]
        out += [f"--drop-edge={e}" for e in drop_edges or ()]
        return out + timing
    out = ["attr", "set", target, *(values or ())]
    out += [f"--unset={k}" for k in unset or ()]
    if not apply:
        out.append("--dry-run")
    return out + timing


def _check_attr_values(values, unset) -> None:
    """D3 "The verb's own checks" for `attr_set`: a `values` entry with no `=`, and a key both
    set and unset, are usage errors (the toolkit checks the key shape and an empty value)."""
    keys = []
    for v in values or ():
        k, eq, _val = str(v).partition("=")
        if not eq or not k or k.startswith("-"):
            raise SectionArgsError(f"attr_set: the values entry `{v}` is not KEY=VALUE (no `=` "
                                   "after a key)")
        keys.append(k)
    both = sorted(set(keys) & set(unset or ()))
    if both:
        raise SectionArgsError(f"attr_set: {', '.join(f'`{k}`' for k in both)} is both set and "
                               "unset")


def run(root: Path, ref: str, *, action: str, content=None, base=None, apply: bool = False,
        drop_anchors=None, drop_edges=None, key=None, values=None, unset=None,
        max_bytes: int = 16000, repo=None, deadline_s: float) -> dict:
    """One call of the section verb (D1-D5), bounded by `deadline_s` (the verb's declared
    timeout). `apply` is already resolved per action by the verb."""
    t0 = time.monotonic()
    if action not in ACTIONS:
        raise SectionArgsError(f"action {action!r} is not one of {', '.join(ACTIONS)}")
    # D3: max_bytes, key, values and unset are ignored by the actions that do not take them
    if action in ("read", "replace") and (max_bytes is None or int(max_bytes) < 0):
        raise SectionArgsError(f"max_bytes must be 0 (whole) or more; got {max_bytes}")
    if action in WRITE_ACTIONS and not repo:
        raise SectionArgsError(f"{action} writes a file in a repository: `repo` names it (the "
                               "tree whose doc is written; a write never defaults to the "
                               "server's project)")
    if action == "replace" and content is None:
        raise SectionArgsError("replace needs `content`: the section's new text, its anchor "
                               "line first")
    if action == "attr_set":
        _check_attr_values(values, unset)
    doc, anchor = split_ref(ref)
    top = tree_top(Path(repo) if repo else Path(root).parent)
    real, doc_id = resolve_doc(top, doc, ref)
    toolkit = find_toolkit(top)
    r, lock, lint = budget(deadline_s, time.monotonic() - t0)
    # for R under 14 s, L = R - 4 and T = (4 - 2) / 2 = 1 s exactly; float noise in R - L must
    # not turn that boundary into a refusal
    if lint < _MIN_LINT_S - 1e-6:
        raise SectionError(f"{ref}: the budget is spent ({r:.1f} s of {deadline_s:g} s left after "
                           "the doc walk); nothing ran")
    rtop = top.resolve()
    rel = str(real.relative_to(rtop))
    target = f"{rel}#{anchor if anchor is not None else ''}"
    from refmatrix.subproc import python_executable
    argv = [python_executable(), str(toolkit)] + _argv(
        action, target, key=key, values=values, unset=unset, apply=bool(apply), base=base,
        drop_anchors=drop_anchors, drop_edges=drop_edges,
        max_bytes=int(max_bytes) if max_bytes is not None else 0, lock=lock,
        lint=lint) + ["--json"]
    out, err, code = _spawn(argv, rtop, content if action == "replace" else None,
                            time.monotonic() - t0, deadline_s, ref, toolkit, real, action)
    if code == 1:
        if not err.strip():
            raise SectionError(f"{ref}: the toolkit {toolkit} refused with exit 1 and no reason "
                               "on stderr")
        raise SectionError(f"{ref}: {err.strip()}")
    if code == 2:
        raise SectionArgsError(f"{ref}: {err.strip() or f'the toolkit {toolkit} exited 2'}")
    if code != 0:
        raise SectionError(f"{ref}: the toolkit {toolkit} exited {code}: {err.strip()}")
    res = _parse(out, action, toolkit, ref)
    res.update({"ref": ref, "doc_id": doc_id, "repo": str(top), "path": rel,
                "toolkit": str(toolkit)})
    return res


def _spawn(argv, cwd: Path, stdin_text, spent: float, deadline_s: float, ref: str,
           toolkit: Path, real: Path, action: str) -> "tuple[str, str, int]":
    left = deadline_s - spent
    p = subprocess.Popen(argv, cwd=str(cwd), start_new_session=True,
                         stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = p.communicate(input=stdin_text.encode("utf-8") if stdin_text is not None
                                 else None, timeout=max(left, 0.1))
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.communicate()
        cand = real.parent / f".{real.name}.{p.pid}.tmp"
        what = ("the write may or may not have landed; repeating the call is safe (a replayed "
                "write is a no-op)" if action in WRITE_ACTIONS else "nothing was written")
        left_over = f"; its candidate {cand} is left beside the file" if cand.exists() else ""
        raise SectionError(f"{ref}: the toolkit {toolkit} did not finish within {left:.1f} s "
                           f"and was killed: {what}{left_over}") from None
    return out.decode("utf-8", "replace"), err.decode("utf-8", "replace"), p.returncode


def _parse(out: str, action: str, toolkit: Path, ref: str) -> dict:
    """The toolkit's exit-0 stdout: exactly one JSON object holding the keys the verb reads."""
    try:
        res = json.loads(out)
    except ValueError as e:
        raise SectionError(f"{ref}: the toolkit {toolkit} printed no JSON object on exit 0 ({e}); "
                           f"stdout began {out[:120]!r}") from None
    if not isinstance(res, dict):
        raise SectionError(f"{ref}: the toolkit {toolkit} printed a {type(res).__name__}, not an "
                           "object")
    want = list(_KEYS[action])
    if action == "replace":
        if res.get("changed"):
            want += _REPLACE_CHANGED_KEYS
        if res.get("applied"):
            want.append("sha")
    missing = [k for k in want if k not in res]
    if missing:
        raise SectionError(f"{ref}: the toolkit {toolkit} answered without {', '.join(missing)}: "
                           "it is older or newer than this verb (35.4 D3's interface)")
    return res
