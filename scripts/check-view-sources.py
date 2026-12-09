#!/usr/bin/env python3
"""Every file a GMD 0.2 view reads is exactly one record (task 35.3, bsd-353 353-B1).

Why: since 35.3 the POP's tables, `releases.md`'s release tables and the ch-bsd ledger's
`OPEN.md` / `CLOSED.md` are views over one record file per row (35.3 D1: "One record per file").
The renderer drops a source file that yields no record, uncounted: a finding written at
`gmd: "0.1"`, or with a note line between its heading and its attributes, or unreadable, left
`OPEN.md`, `open-findings` and the tally, and every gate exited 0 (bsd-353 B1, probed on an open
BULLSHIT; the same note line took POP row 35 out of the queue view). Before 35.3 a malformed
`OPEN.md` row failed the tally loudly. Lint cannot see it (a 0.1 file with no attributes is a
legal doc), so this step of `scripts/lint-gmd.sh` refuses it, for every view in the scope.

    python3 scripts/check-view-sources.py PATH...

For each GMD 0.2 doc under PATH that holds a view, every `*.md` file its views' `from` paths
name (a directory: the files directly in it) must be readable and yield exactly one record
(`lint.doc_records`: an anchored heading with an attribute block, in a 0.2 doc). Each problem is
one line naming the file, repo-relative. A view whose parameters or sources do not resolve is
lint's to report (`view-bad-param`, `view-source-missing`), not this step's. Exit 0 when every
source is one record, 1 when one is not, 2 when the vendored linter cannot load or a PATH does
not exist. It imports only the vendored linter, so it runs under python3 (no dev venv).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINT_PATH = ROOT / "tools" / "gmd" / "lint.py"


def load_lint():
    """The vendored linter, loaded by path; registered in `sys.modules` before it runs (its
    dataclasses resolve their module by name)."""
    name = "_view_sources_lint"
    spec = importlib.util.spec_from_file_location(name, LINT_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {LINT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(p)


def source_problem(lint, f: Path) -> "str | None":
    """Why the view source `f` is not exactly one record, or None. `scripts/bsd-tally.py`
    holds the same test (`record_problem`) for the findings: it runs where only it and the
    toolkit are copied (the question-cell check's sandbox), so it cannot load this file."""
    try:
        f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return f"cannot be read: {e}"
    try:
        d, _issues = lint.parse_doc(f.resolve())
    except Exception as e:  # noqa: BLE001 -- a doc lint cannot parse is named, never skipped
        return f"does not parse: {e}"
    if d.gmd_version is None:
        return "is no GMD doc (no `gmd:` frontmatter): it holds no record"
    if d.read_as != "0.2":
        return (f'is at gmd: "{d.gmd_version}", which holds no attributes: a record is '
                'gmd: "0.2"')
    n = len(lint.doc_records(f))
    if n != 1:
        return (f"yields {n} records, want exactly one (one heading with its attribute block "
                "directly under it, after one blank line; a note line between them makes it "
                "no record)")
    return None


def view_doc_problems(lint, doc: Path, seen: "set[Path]") -> "list[str] | None":
    """The problem lines of every source of `doc`'s views not already in `seen`; None when
    `doc` holds no view."""
    out: "list[str]" = []
    try:
        d, _issues = lint.parse_doc(doc.resolve())
    except Exception:  # noqa: BLE001 -- lint reports a doc it cannot parse (parse-fail)
        return None
    if d.read_as != "0.2" or not d.views:
        return None
    for v in d.views:
        try:
            params = lint.parse_view_params(v["params"])
            srcs = lint.view_from(d.path, params["from"])
        except lint.ViewError:
            continue
        for _item, files in srcs:
            for f in files:
                key = f.resolve()
                if key in seen:
                    continue
                seen.add(key)
                lint._DOC_CACHE.pop(key, None)
                why = source_problem(lint, f)
                if why:
                    out.append(f"view sources: {_rel(f)}: {why} (a source of {_rel(doc)}'s "
                               f"view #{v.get('owner')}); write it from its template "
                               "(OPEN.md #finding-record-template, the POP's "
                               "#rule-record-template)")
    return out


def main(argv: "list[str]") -> int:
    if not argv:
        print("usage: check-view-sources.py PATH...", file=sys.stderr)
        return 2
    try:
        lint = load_lint()
    except Exception as e:  # noqa: BLE001 -- a linter that cannot load stops the step, named
        print(f"view sources: cannot run: the vendored linter {LINT_PATH} does not load: {e}",
              file=sys.stderr)
        return 2
    missing = [a for a in argv if not Path(a).exists()]
    if missing:
        print(f"view sources: no such path: {', '.join(missing)}", file=sys.stderr)
        return 2
    root = lint._repo_root(Path(argv[0]).resolve())
    ignore = (lint.load_config(root).get("ignore") or []) if root else []
    docs = lint.collect_files(argv, ignore)
    seen: "set[Path]" = set()
    problems: "list[str]" = []
    n_docs = 0
    for doc in docs:
        got = view_doc_problems(lint, Path(doc), seen)
        if got is not None:
            n_docs += 1
            problems += got
    for p in problems:
        print(p, file=sys.stderr)
    print(f"view sources: {n_docs} view doc(s), {len(seen)} source file(s), "
          f"{len(problems)} not exactly one record")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
