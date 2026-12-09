"""Task 35.0 (GMD 0.2): node and edge attributes, section extent and the write contract,
generated views, commit targets, record schemas, and the rebuild check.

WHY (plan-35, rulings L523, L524, L534, L569, L570). A bookkeeping edit read and rewrote a whole
table: POP row 6c was one ~3,500 character cell edited by exact string replacement. GMD 0.2 makes
a record a section with `key: value` lines and `rel:` edges, lets a tool read or replace one
section or one field, and makes an index table a view that lint proves equal to its records.

Spec: `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.0-gmd-0-2.md`, `#red` (A1-A14,
B1-B13, C1-C3, C7-C9), `#amend-l546-red` (C4-C6) and `#mutants` (G1). A6, A11 and A16 live in
`tests/test_gmd_anchor_parity.py`, A15 in `tests/test_instruction_units.py`, D7's L1-L6 in
`tests/test_gmd_lint_requires_version.py`.

Every test runs the toolkit through its CLI (`tools/gmd/gmd …`, `python3 tools/gmd/lint.py`),
the scripts through their command lines, and the store through `rmx ingest-gmd` on a throwaway
store under `rmx_sandbox.short_root`. Nothing is mocked. No live store is opened. Fixture docs are
`gmd: "0.2"` unless a test says otherwise; a fixture dir that needs a repo root (lint's corpus
discovery, a view's `from=` bound) carries an empty `.git` marker, or a real `git init` where git
must answer (commit refs).
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)

REPO = Path(__file__).resolve().parents[1]
GMD = REPO / "tools" / "gmd" / "gmd"
LINT = REPO / "tools" / "gmd" / "lint.py"
VENDOR = REPO / "scripts" / "check-gmd-vendor.py"
REBUILD = REPO / "scripts" / "check-attr-rebuild.py"
SYSTEM_PY = Path("/usr/bin/python3")

ISSUE_RE = re.compile(r"^(?P<path>.+?):(?P<line>\d+): (?P<sev>error|warn): \[(?P<code>[^\]]+)\]"
                      r" (?P<msg>.*)$", re.M)

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}


# ---- helpers ----------------------------------------------------------------------------------

def doc(body: str, *, version: str = "0.2", doc_id: str = "f", meta: str = "",
        title: str = "F") -> str:
    return (f'---\ngmd: "{version}"\nid: {doc_id}\ntitle: "{title}"\ntags: [t]\n{meta}---\n\n'
            f"# {title} {{#root}}\n\n{body}")


def put(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def repo_dir(base: Path) -> Path:
    """A fixture dir that is its own repo root for lint (an empty `.git` marker)."""
    base.mkdir(parents=True, exist_ok=True)
    (base / ".git").mkdir(exist_ok=True)
    return base


def run(args, *, cwd: "Path | None" = None, env: "dict | None" = None, input: "str | None" = None,
        timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run([str(a) for a in args], cwd=cwd, env=env, input=input,
                          capture_output=True, text=True, timeout=timeout)


def gmd(*args, cwd: "Path | None" = None, env: "dict | None" = None,
        input: "str | None" = None) -> subprocess.CompletedProcess:
    """The toolkit's dispatcher, as a user runs it (`gmd <subcommand> …`)."""
    return run(["bash", GMD, *args], cwd=cwd, env=env, input=input)


def out(r: subprocess.CompletedProcess) -> str:
    return r.stdout + r.stderr


def lint(*args, cwd: "Path | None" = None, lint_path: Path = LINT) -> subprocess.CompletedProcess:
    return run([sys.executable, lint_path, *args], cwd=cwd)


def issues(text: str) -> list:
    return [m.groupdict() for m in ISSUE_RE.finditer(text)]


def codes(text: str) -> set:
    return {i["code"] for i in issues(text)}


def git(cwd: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                       env={**os.environ, **GIT_ENV}, timeout=60)
    assert r.returncode == 0, f"fixture: git {' '.join(args)} in {cwd}: {r.stderr}"
    return r.stdout.strip()


def git_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "master")
    return path


def load_lint():
    spec = importlib.util.spec_from_file_location("_t350_lint", LINT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_t350_lint"] = mod
    spec.loader.exec_module(mod)
    return mod


def section_json(ref: str, *extra: str) -> dict:
    r = gmd("section", "get", ref, "--json", *extra)
    assert r.returncode == 0, f"section get {ref} --json: exit {r.returncode}\n{out(r)}"
    return json.loads(r.stdout)


def snap(p: Path) -> tuple:
    st = p.stat()
    return p.read_bytes(), st.st_ino, st.st_mtime_ns


def candidates(d: Path) -> list:
    return sorted(x.name for x in d.iterdir() if x.name.endswith(".tmp"))


def upstream_repo() -> Path:
    """The canonical GMD repo: `$GMD_UPSTREAM`, else `~/claude_tools/gmd` of the running user
    (a lane slot has its own clone, `scripts/lane-gmd-sync.sh`). Missing fails, never skips."""
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    p = Path(os.environ.get("GMD_UPSTREAM", str(home / "claude_tools" / "gmd")))
    assert (p / ".git").exists(), f"upstream GMD repo not found at {p} (GMD_UPSTREAM)"
    return p


# The 0.1 linter refmatrix mirrors at 267acc78 (G1, A10): a constant, because a lane slot is a
# clone at a sha with no `master` to name a base.
BASE_LINT_SHA = "a541248"


def base_lint(tmp: Path) -> Path:
    p = tmp / "base-lint" / "lint.py"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(git(upstream_repo(), "show", f"{BASE_LINT_SHA}:lint.py") + "\n")
    return p


# =============================================================================================
# Slice A: the format core
# =============================================================================================

A1_CASES = {
    "block-only": ("## X {#x}\n\nstate: GREEN running\nnext: the lead's read \n\nProse.\n",
                   [("state", "GREEN running"), ("next", "the lead's read")]),
    "inline-only": ("## X {#x kind=store alias=[a, b]}\n\nProse.\n", [("kind", "store")]),
    "both": ("## X {#x kind=store}\n\nstate: open\n\nProse.\n",
             [("kind", "store"), ("state", "open")]),
    "rel-inside-block": ("## X {#x}\n\nstate: open\nrel: depends-on -> [[#y]]\nnext: merge\n\n"
                         "Prose.\n", [("state", "open"), ("next", "merge")]),
    "value-with-link-and-code": ("## X {#x}\n\nstate: waits on [[#y]] and `x: y`\n\nProse.\n",
                                 [("state", "waits on [[#y]] and `x: y`")]),
}
Y_SECTION = "\n## Y {#y}\n\nY body.\n"


@pytest.mark.parametrize("case", sorted(A1_CASES))
def test_attribute_block_is_read_on_an_anchored_heading(tmp_path, case):
    """A1 (D2). `gmd attr get f#x` prints the merged pairs, inline then block; with a KEY the
    bare value; an absent KEY exits 1 naming it. Lint passes and the value's link resolves. A
    line with a trailing space is an attribute; an inline `alias=[a, b]` gives aliases, not an
    attribute, and no `reserved-attr`."""
    body, want = A1_CASES[case]
    f = put(repo_dir(tmp_path) / "f.md", doc(body + Y_SECTION))
    r = gmd("attr", "get", f"{f}#x")
    assert r.returncode == 0, f"attr get: exit {r.returncode}\n{out(r)}"
    assert r.stdout.splitlines() == [f"{k}: {v}" for k, v in want], r.stdout
    k0, v0 = want[0]
    r = gmd("attr", "get", f"{f}#x", k0)
    assert r.returncode == 0 and r.stdout.rstrip("\n") == v0, out(r)
    r = gmd("attr", "get", f"{f}#x", "nosuchkey")
    assert r.returncode == 1 and "nosuchkey" in out(r), out(r)
    lr = lint(f, "--reconcile")
    assert lr.returncode == 0, out(lr)
    assert not (codes(out(lr)) & {"reserved-attr", "dangling-local", "dangling-anchor"}), out(lr)


A2_CASES = {
    "run-on-line": ("## X {#x}\n\nstate: open\nthis is prose\n", "attr-block-run-on"),
    "duplicate-key": ("## X {#x}\n\nstate: a\nstate: b\n", "duplicate-attr"),
    "reserved-line": ("## X {#x}\n\nline: 5\n", "reserved-attr"),
    "inline-conflict": ("## X {#x state=a}\n\nstate: b\n", "attr-conflict"),
    "unanchored-heading": ("## X\n\nstate: open\n", "attr-no-anchor"),
    "anchor-on-attr-line": ("## X {#x}\n\nstate: open {#y}\n", "anchor-on-attr"),
}


@pytest.mark.parametrize("case", sorted(A2_CASES))
def test_attribute_errors_are_named(tmp_path, case):
    """A2 (D2): each attribute error is a lint error naming its code; a `{#y}` on an attribute
    line registers no anchor (mutant 2: a run-on line ends the block silently)."""
    body, code = A2_CASES[case]
    f = put(tmp_path / "f.md", doc(body))
    r = lint(f)
    assert r.returncode == 1 and code in codes(out(r)), f"want [{code}], exit 1:\n{out(r)}"
    d, _ = load_lint().parse_doc(f)
    assert "y" not in d.node_ids, f"an anchor on an attribute line registered: {d.node_ids}"


def test_a_0_1_doc_reads_no_attribute_block(tmp_path):
    """A3 (D1): in a 0.1 doc the block is not read (`attr get` prints nothing for it, lint 0
    errors); the inline pair is read as today; a view marker is `needs-0.2` (mutant 1)."""
    d = repo_dir(tmp_path)
    blk = put(d / "blk.md", doc(A1_CASES["block-only"][0], version="0.1", doc_id="blk"))
    r = gmd("attr", "get", f"{blk}#x")
    assert r.returncode == 0 and r.stdout.strip() == "", out(r)
    lr = lint(blk)
    assert lr.returncode == 0 and not [i for i in issues(out(lr)) if i["sev"] == "error"], out(lr)
    inl = put(d / "inl.md", doc(A1_CASES["inline-only"][0], version="0.1", doc_id="inl"))
    r = gmd("attr", "get", f"{inl}#x")
    assert r.returncode == 0 and r.stdout.splitlines() == ["kind: store"], out(r)
    mk = put(d / "mk.md", doc("## V {#v}\n\n<!-- gmd:view from=blk.md cols=@anchor -->\n"
                              "<!-- gmd:view-end -->\n", version="0.1", doc_id="mk"))
    lr = lint(mk)
    assert lr.returncode == 1 and "needs-0.2" in codes(out(lr)), out(lr)


@pytest.mark.parametrize("version,warns", [("0.3", True), ("2", True), ("0.1", False),
                                           ("0.2", False)])
def test_unknown_gmd_version_warns(tmp_path, version, warns):
    """A4 (D1, Q7): any `gmd:` value but 0.1 and 0.2 is the warning `unknown-gmd-version`, and
    `--strict` exits 1 on it. Its must-fail fixture is also in `tests/test_gmd_zero_warnings.py`
    `WARN_FIXTURES`."""
    f = put(tmp_path / "f.md", doc("Body.\n", version=version))
    r = lint("--strict", f)
    if warns:
        assert r.returncode == 1 and "unknown-gmd-version" in codes(out(r)), (
            f'gmd: "{version}": want the warning and --strict exit 1, got exit {r.returncode}:\n'
            f"{out(r)}")
        assert [i["sev"] for i in issues(out(r)) if i["code"] == "unknown-gmd-version"] == \
            ["warn"], out(r)
    else:
        assert r.returncode == 0 and not issues(out(r)), out(r)


# ---- the store (A5, A12, A14): `rmx ingest-gmd` on a throwaway store ---------------------------

def _store_project(prefix: str):
    from tests.test_gmd_edit_keeps_anchors import _new_project
    return _new_project(prefix)


@pytest.fixture
def store_proj(monkeypatch):
    from tests.test_bridge_move_safety import _pin_child_pythonpath
    _pin_child_pythonpath(monkeypatch)
    base, proj, root = _store_project("t350-")
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    yield base, proj, root
    shutil.rmtree(base, ignore_errors=True)


def _ingest_gmd(*paths: Path) -> str:
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod
    r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", *[str(p.resolve()) for p in paths]])
    assert r.exit_code == 0, f"rmx ingest-gmd: exit {r.exit_code}\n{r.output}\n{r.exception!r}"
    return r.output


def _rows(root: Path, sql: str, args=()) -> list:
    from tests.test_gmd_edit_keeps_anchors import _rows as rows
    return rows(root, sql, args)


def _meta(root: Path, name: str) -> dict:
    got = _rows(root, "SELECT meta FROM entities WHERE name = ?", (name,))
    assert len(got) == 1, f"{len(got)} entities named {name!r}"
    return json.loads(got[0][0]) if isinstance(got[0][0], str) else dict(got[0][0] or {})


def _links_between(root: Path, a: str, b_like: str) -> set:
    """Linkage names of every link between entity `a` and any entity named like `b_like`, in
    either column."""
    sql = ("SELECT lt.name FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
           "JOIN entities x ON x.id = el.entity_id JOIN entities y ON y.id = el.concept_id "
           "WHERE (x.name = ? AND y.name LIKE ?) OR (y.name = ? AND x.name LIKE ?)")
    return {r[0] for r in _rows(root, sql, (a, b_like, a, b_like))}


A5_BODY = ("## X {#x}\n\nstate: open\nrel: depends-on -> [[#y]]\nnext: merge\n\nProse.\n\n"
           "## Y {#y line=99}\n\nY body.\n")


def test_store_meta_carries_attributes_under_its_own_keys(store_proj):
    """A5 (D2): after `rmx ingest-gmd`, the `doc#x` meta holds `state` and `next`; the `rel:`
    inside the block is an edge from `doc#x`; meta `line` stays the heading's line under an
    inline `line=99` (mutant 3: attributes written after the structural keys)."""
    base, proj, root = store_proj
    f = put(proj / "docs" / "doc.md", doc(A5_BODY, doc_id="doc"))
    _ingest_gmd(f)
    mx = _meta(root, "doc#x")
    assert mx["state"] == "open" and mx["next"] == "merge", mx
    assert "depends-on" in _links_between(root, "doc#x", "doc#y"), "the block's rel: is no edge"
    heading_line = f.read_text().splitlines().index("## Y {#y line=99}") + 1
    my = _meta(root, "doc#y")
    assert my["line"] == heading_line, f"meta line {my['line']!r}, heading at {heading_line}"


# ---- A7: the mirror and its pin -----------------------------------------------------------------

def _vendor_tree(tmp: Path) -> "tuple[Path, Path]":
    """A git checkout holding this repo's mirror (`tools/gmd`, `docs/gmd/{SPEC,PRIMER}.md`) and
    the vendor check, plus a clone of the upstream repo. Returns (checkout, upstream clone)."""
    co = git_repo(tmp / "co")
    tracked = git(REPO, "ls-files", "tools/gmd").splitlines()
    for rel in tracked + ["docs/gmd/SPEC.md", "docs/gmd/PRIMER.md",
                          "scripts/check-gmd-vendor.py"]:
        src = REPO / rel
        assert src.is_file(), f"{rel} is missing from the checkout"
        dst = co / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    git(co, "add", "-A")
    git(co, "commit", "-q", "-m", "mirror")
    up = tmp / "up"
    r = subprocess.run(["git", "clone", "-q", str(upstream_repo()), str(up)], capture_output=True,
                       text=True, env={**os.environ, **GIT_ENV}, timeout=120)
    assert r.returncode == 0, r.stderr
    return co, up


def _vendor(co: Path, up: "Path | str") -> subprocess.CompletedProcess:
    env = {**os.environ, **GIT_ENV, "GMD_UPSTREAM": str(up)}
    return run([sys.executable, co / "scripts" / "check-gmd-vendor.py"], cwd=co, env=env)


@pytest.mark.repo_guard("code")
def test_mirror_matches_its_pin(tmp_path):
    """A7 (D6): the real mirror matches its pin (exit 0); each planted mismatch exits 1 naming
    the file; a pinned sha the upstream lacks and a missing upstream exit 2 naming the cause
    (mutant 5: the check skips localized files)."""
    r = run([sys.executable, VENDOR], cwd=REPO)
    assert r.returncode == 0, f"the real tools/gmd does not match its pin:\n{out(r)}"

    co, up = _vendor_tree(tmp_path)
    r = _vendor(co, up)
    assert r.returncode == 0, f"fixture: the copied mirror does not match:\n{out(r)}"

    def planted(edit, name: str):
        saved = {p: p.read_bytes() for p in (co / "tools" / "gmd").iterdir() if p.is_file()}
        edit()
        try:
            r = _vendor(co, up)
            assert r.returncode == 1 and name in out(r), f"{name}: exit {r.returncode}\n{out(r)}"
        finally:
            for p in (co / "tools" / "gmd").iterdir():
                if p.is_file() and p not in saved:
                    git(co, "rm", "-q", "--cached", "--ignore-unmatch", str(p.relative_to(co)))
                    p.unlink()
            for p, b in saved.items():
                p.write_bytes(b)

    lint_py = co / "tools" / "gmd" / "lint.py"
    planted(lambda: lint_py.write_bytes(lint_py.read_bytes() + b"#"), "tools/gmd/lint.py")
    disp = co / "tools" / "gmd" / "gmd"
    planted(lambda: disp.write_bytes(disp.read_bytes() + b"# local edit\n"), "tools/gmd/gmd")

    def unlisted():
        put(co / "tools" / "gmd" / "extra.py", "x = 1\n")
        git(co, "add", "tools/gmd/extra.py")
    planted(unlisted, "tools/gmd/extra.py")

    # upstream moved a mirrored file after the pin
    put(up / "lint.py", (up / "lint.py").read_text() + "# moved upstream\n")
    git(up, "commit", "-q", "-am", "move lint.py")
    r = _vendor(co, up)
    assert r.returncode == 1 and "lint.py" in out(r), out(r)
    git(up, "reset", "-q", "--hard", "HEAD~1")

    manifest = co / "tools" / "gmd" / "UPSTREAM"
    text = manifest.read_text()
    first = [ln for ln in text.splitlines() if ln.startswith("sha ")][0]
    manifest.write_text(text.replace(first, "sha " + "0" * 40))
    r = _vendor(co, up)
    assert r.returncode == 2 and "0" * 40 in out(r), out(r)
    manifest.write_text(text)

    r = _vendor(co, tmp_path / "no-such-upstream")
    assert r.returncode == 2 and "no-such-upstream" in out(r), out(r)


# ---- A8: the system python ----------------------------------------------------------------------

def _shim(tmp: Path, interp: Path) -> dict:
    b = tmp / f"bin-{interp.name}-{abs(hash(str(interp))) % 10000}"
    b.mkdir()
    sh = b / "python3"
    sh.write_text(f'#!/bin/sh\nexec "{interp}" "$@"\n')
    sh.chmod(0o755)
    return {**os.environ, "PATH": f"{b}{os.pathsep}{os.environ.get('PATH', '')}"}


def _view_fixture(d: Path) -> "tuple[Path, Path]":
    r = put(d / "r.md", doc("## A {#a}\n\nk: 1\n\n## B {#b}\n\nk: 2\n", doc_id="r", title="R"))
    v = put(d / "v.md", doc("## V {#v}\n\n<!-- gmd:view from=r.md cols=@anchor,k sort=k -->\n"
                            "<!-- gmd:view-end -->\n", doc_id="v", title="V"))
    return r, v


def test_toolkit_runs_on_the_system_python(tmp_path):
    """A8 (D4 `#d4-python`): the dispatcher runs `python3` from PATH, which is `/usr/bin/python3`
    (3.9.6) here. Each command's exit and output equal the dev interpreter's (mutant 19: syntax or
    API newer than 3.9 in `section.py`)."""
    assert SYSTEM_PY.exists(), f"{SYSTEM_PY} is missing on this host"
    d = repo_dir(tmp_path / "w")
    f = put(d / "f.md", doc("## X {#x}\n\nstate: open\n\nProse.\n"))
    _view_fixture(d)
    cmds = [("lint", f), ("section", "get", f"{f}#x"), ("attr", "get", f"{f}#x"),
            ("attr", "set", f"{f}#x", "state=done", "--dry-run"),
            ("view", "render", d / "v.md", "--dry-run")]
    dev_env, sys_env = _shim(tmp_path, Path(sys.executable)), _shim(tmp_path, SYSTEM_PY)
    for c in cmds:
        a = gmd(*c, env=dev_env)
        cmd = " ".join(map(str, c))
        assert a.returncode == 0, f"gmd {cmd} (dev): exit {a.returncode}\n{out(a)}"
        b = gmd(*c, env=sys_env)
        assert (b.returncode, b.stdout, b.stderr) == (a.returncode, a.stdout, a.stderr), (
            f"gmd {' '.join(map(str, c))}: /usr/bin/python3 differs from the dev interpreter:\n"
            f"dev:\n{out(a)}\nsystem:\n{out(b)}")


# ---- A9: where a block starts ---------------------------------------------------------------

def test_where_an_attribute_block_starts(tmp_path):
    """A9 (D2): a `rel:`-only run is not a block (mutant 29); a one-line first paragraph in the
    attribute shape is an attribute; a two-line one is `attr-block-run-on`; a block, a `rel:`,
    then a key is one block with the edge on the heading; a block under an unanchored heading is
    `attr-no-anchor`."""
    d = repo_dir(tmp_path)
    y = "\n## Y {#y}\n\nY.\n"
    f1 = put(d / "f1.md", doc("rel: related-to -> [[#y]]\nSome prose here: not a key.\n" + y,
                              doc_id="f1"))
    r = gmd("attr", "get", f"{f1}#root")
    assert r.returncode == 0 and r.stdout.strip() == "", out(r)
    lr = lint(f1)
    assert lr.returncode == 0 and "attr-block-run-on" not in codes(out(lr)), out(lr)

    f2 = put(d / "f2.md", doc("## X {#x}\n\nnote: see below\n\nProse.\n", doc_id="f2"))
    r = gmd("attr", "get", f"{f2}#x")
    assert r.returncode == 0 and r.stdout.splitlines() == ["note: see below"], out(r)

    f3 = put(d / "f3.md", doc("## X {#x}\n\nnote: see\nthe rest of the sentence.\n",
                              doc_id="f3"))
    lr = lint(f3)
    assert lr.returncode == 1 and "attr-block-run-on" in codes(out(lr)), out(lr)

    f4 = put(d / "f4.md", doc("## X {#x}\n\nstate: open\nrel: depends-on -> [[#y]]\nnext: merge\n"
                              + y, doc_id="f4"))
    r = gmd("attr", "get", f"{f4}#x")
    assert r.returncode == 0 and r.stdout.splitlines() == ["state: open", "next: merge"], out(r)
    r = gmd("edge", "get", f"{f4}#x")
    assert r.returncode == 0 and r.stdout.splitlines() == ["rel: depends-on -> [[#y]]"], out(r)

    f5 = put(d / "f5.md", doc(A1_CASES["block-only"][0].replace("## X {#x}", "## X"),
                              doc_id="f5"))
    lr = lint(f5)
    assert lr.returncode == 1 and "attr-no-anchor" in codes(out(lr)), out(lr)


# ---- A10: edge attributes -------------------------------------------------------------------

A10_BODY = ("## X {#x}\n\n"
            'rel: related-to -> [[#y]] {items="bug-585, 34.1" since=2026-12-07}\n'
            "rel: depends-on -> [[#y]] [[#z]] {k=v}\n"
            "rel: supports -> [[#z]] {tags=[a, b]}\n\n"
            "Prose.\n\n## Y {#y}\n\nY.\n\n## Z {#z}\n\nZ.\n")
A10_ERRORS = {
    "colon-form": ('rel: related-to -> [[#y]] {ruling: "L130"}\n', "bad-edge-attrs"),
    "key-twice": ("rel: related-to -> [[#y]] {k=a k=b}\n", "duplicate-edge-attr"),
    "identity-twice": ("rel: related-to -> [[#y]] {k=a}\nrel: related-to -> [[#y]] {k=b}\n",
                       "duplicate-edge"),
    "weight-not-a-number": ("rel: related-to -> [[#y]] {weight=high}\n", "bad-edge-weight"),
}
EDGE_CODES = {"bad-edge-attrs", "duplicate-edge-attr", "duplicate-edge", "bad-edge-weight"}


def test_edge_attributes_are_read_and_checked(tmp_path):
    """A10 (D2b): `gmd edge get f#x` prints the owned lines; `parse_gmd`'s `rel_attrs` holds each
    line's attributes, the two-target line's for both targets (mutant 36); in 0.2 the four edge
    codes are named (mutant 37: `duplicate-edge` keyed without the owner); in 0.1 none of them,
    and lint's output equals the 0.1 linter's (mutant 38)."""
    from refmatrix.ingest_gmd import parse_gmd
    d = repo_dir(tmp_path / "w")
    f = put(d / "f.md", doc(A10_BODY))
    r = gmd("edge", "get", f"{f}#x")
    assert r.returncode == 0, out(r)
    assert r.stdout.splitlines() == [ln for ln in A10_BODY.splitlines()
                                     if ln.startswith("rel:")], r.stdout
    x = next(n for n in parse_gmd(f).nodes if n.id == "x")
    want = {"related-to": {"items": "bug-585, 34.1", "since": "2026-12-07"},
            "depends-on": {"k": "v"}, "supports": {"tags": "[a, b]"}}
    for ln, verb, _tgt in x.rels:
        assert x.rel_attrs.get(ln) == want[verb], (ln, verb, x.rel_attrs)
    assert len([1 for _ln, v, _t in x.rels if v == "depends-on"]) == 2, x.rels
    lr = lint(f)
    assert lr.returncode == 0 and not (codes(out(lr)) & EDGE_CODES), out(lr)

    for case, (lines, code) in sorted(A10_ERRORS.items()):
        body = f"## X {{#x}}\n\n{lines}\nProse.\n\n## Y {{#y}}\n\nY.\n"
        f2 = put(d / f"{case}.md", doc(body, doc_id=case))
        lr = lint(f2)
        assert lr.returncode == 1 and code in codes(out(lr)), f"{case}: want [{code}]\n{out(lr)}"
    # the same identity under two owners is two edges, not a duplicate (mutant 37)
    two = put(d / "owners.md", doc("## X {#x}\n\nrel: related-to -> [[#y]]\n\n## W {#w}\n\n"
                                   "rel: related-to -> [[#y]]\n\n## Y {#y}\n\nY.\n",
                                   doc_id="owners"))
    lr = lint(two)
    assert "duplicate-edge" not in codes(out(lr)), out(lr)

    old = base_lint(tmp_path)
    for case, (lines, _code) in sorted(A10_ERRORS.items()):
        body = f"## X {{#x}}\n\n{lines}\nProse.\n\n## Y {{#y}}\n\nY.\n"
        f1 = put(d / f"v01-{case}.md", doc(body, version="0.1", doc_id=f"v01-{case}"))
        now, then = lint(f1), lint(f1, lint_path=old)
        assert not (codes(out(now)) & EDGE_CODES), f"{case} (0.1):\n{out(now)}"
        assert (now.returncode, now.stdout) == (then.returncode, then.stdout), (
            f"{case}: a 0.1 doc lints differently from the 0.1 linter:\nnow:\n{out(now)}\n"
            f"0.1 linter:\n{out(then)}")


# ---- A12: commit targets ----------------------------------------------------------------------

def _commit_repo(base: Path) -> "tuple[Path, str, str]":
    """A real repo with one commit; returns (repo, full commit sha, a blob's full sha)."""
    g = git_repo(base / "g")
    put(g / "file.txt", "content\n")
    git(g, "add", "file.txt")
    git(g, "commit", "-q", "-m", "one")
    return g, git(g, "rev-parse", "HEAD"), git(g, "rev-parse", "HEAD:file.txt")


def _commit_doc(sha8: str, full: str, *, doc_id: str = "cdoc", version: str = "0.2") -> str:
    return doc(f"## X {{#x}}\n\nrel: derives-from -> [[commit:{sha8}]]\n\n"
               f"Fixed by [[commit:{full}]].\n", doc_id=doc_id, version=version)


def test_commit_targets_resolve_in_git(tmp_path, monkeypatch):
    """A12 (D2b `#d2-edges-commit`): lint resolves `[[commit:<sha>]]` in git, existence only:
    clean for a real commit by 8-hex prefix or full sha; `bad-commit-ref` for a 7-hex, upper-case
    or anchored form (mutant 43); `dangling-commit` for a blob (mutant 44: no `^{commit}` peel)
    and a missing sha; `commit-unchecked` outside any checkout, which `--strict` fails (mutant 45);
    a 0.1 doc gives `dangling-doc` as at base (mutant 46). The bridge records no pending
    `commit:` ref (mutant 47), links both refs to the one concept `commit/<full sha>` (mutant
    57), and outside any checkout links to `commit/<written form>` and prints
    `commit refs unresolved: 1` (mutant 58)."""
    base = Path(rmx_sandbox.short_root("t350c-")).resolve()
    try:
        g, full, blob = _commit_repo(base)
        sha8 = full[:8]
        good = put(g / "cdoc.md", _commit_doc(sha8, full))
        r = lint(good)
        assert r.returncode == 0 and not issues(out(r)), f"a real commit ref:\n{out(r)}"

        def one(name: str, ref: str, code: str, named: str):
            f = put(g / f"{name}.md", doc(f"## X {{#x}}\n\nrel: derives-from -> [[commit:{ref}]]\n",
                                         doc_id=name))
            r = lint(f)
            hits = [i for i in issues(out(r)) if i["code"] == code]
            assert r.returncode == 1 and hits and named in hits[0]["msg"], (
                f"{name}: want [{code}] naming {named}\n{out(r)}")
            f.unlink()

        one("seven", full[:7], "bad-commit-ref", full[:7])
        one("upper", full[:8].upper(), "bad-commit-ref", full[:8].upper())
        one("anchored", f"{full}#x", "bad-commit-ref", full)
        one("blob", blob, "dangling-commit", blob)
        one("missing", "deadbeef" * 5, "dangling-commit", "deadbeef" * 5)

        outside = put(base / "out" / "cdoc.md", _commit_doc(sha8, full))
        r = lint(outside)
        assert "commit-unchecked" in codes(out(r)), out(r)
        assert [i["sev"] for i in issues(out(r)) if i["code"] == "commit-unchecked"][0] == "warn"
        r = lint("--strict", outside)
        assert r.returncode == 1, out(r)

        old = put(g / "old.md", _commit_doc(sha8, full, doc_id="old", version="0.1"))
        r = lint(old)
        assert "dangling-doc" in codes(out(r)), out(r)
        assert not (codes(out(r)) & {"bad-commit-ref", "dangling-commit", "commit-unchecked"})
        old.unlink()

        # the bridge
        from tests.test_bridge_move_safety import _pin_child_pythonpath
        _pin_child_pythonpath(monkeypatch)
        from refmatrix.store import Store
        root = base / "s" / ".refmatrix"
        s = Store(root)
        s.init()
        s.close()
        monkeypatch.setenv("REFMATRIX_ROOT", str(root))
        monkeypatch.delenv("RMX_PARTITION", raising=False)
        _ingest_gmd(good)
        pend = _rows(root, "SELECT target_name FROM pending_refs WHERE target_name LIKE ?",
                     ("%commit:%",))
        assert not pend, f"a commit ref recorded as a pending doc ref: {pend}"
        node = f"commit/{full}"
        assert _rows(root, "SELECT id FROM entities WHERE name = ?", (node,)), \
            f"no commit node {node}"
        names = _links_between(root, node, "cdoc%")
        assert {"derives-from", "mentions"} <= names, f"links to {node}: {names}"
        assert "same_as" in _links_between(root, f"commit/{sha8}", node), \
            "the written prefix is not the commit node's alias"
        lone = put(base / "out2" / "cdoc2.md",
                   doc(f"## X {{#x}}\n\nrel: derives-from -> [[commit:{sha8}]]\n",
                       doc_id="cdoc2"))
        o = _ingest_gmd(lone)
        assert "commit refs unresolved: 1" in o, o
        assert "derives-from" in _links_between(root, f"commit/{sha8}", "cdoc2%"), \
            "the unresolved ref does not link to commit/<written form>"
    finally:
        shutil.rmtree(base, ignore_errors=True)


# ---- A13: record schemas ----------------------------------------------------------------------

SCHEMA_OK = ("extra_verbs: [ships-in, refs]\n"
             "record_kinds:\n"
             "  pop-row:\n"
             "    attrs: [order, state]\n"
             "    edges: [ships-in]\n")
REC_META = "metadata:\n  node_type: {kind}\n"
REC_BODY = ("## Row {#row}\n\norder: 1\nrelease: 0.94.0\nrel: ships-in -> [[#other]]\n"
            "rel: refs -> [[#other]]\n\n## Other {#other note=y}\n\nstate: open\n")


def _schema_tree(base: Path, config: str, *, version: str = "0.2",
                 kind: str = "pop-row") -> Path:
    d = repo_dir(base)
    put(d / ".gmd" / "config.yml", config)
    return put(d / "rec.md", doc(REC_BODY, version=version, doc_id="rec",
                                 meta=REC_META.format(kind=kind)))


BAD_CONFIGS = {
    "kind-without-edges": "record_kinds:\n  pop-row:\n    attrs: [order]\n",
    "block-list": "record_kinds:\n  pop-row:\n    attrs:\n      - order\n    edges: []\n",
    "kind-twice": ("record_kinds:\n  pop-row:\n    attrs: [order]\n    edges: []\n"
                   "  pop-row:\n    attrs: [state]\n    edges: []\n"),
    "unknown-verb-in-edges": "record_kinds:\n  pop-row:\n    attrs: [order]\n"
                             "    edges: [no-such-verb]\n",
    "facet-of-unknown-verb": ("record_kinds:\n  pop-row:\n    attrs: [order]\n    edges: []\n"
                              "edge_facets:\n  no-such-verb: [items]\n"),
}


def test_record_schema_is_enforced_per_kind(tmp_path):
    """A13 (D2b `#d2-edges-schema`): a 0.2 record of a declared kind gets `schema-attr` for a
    block or inline key outside `attrs` (mutant 48) and `schema-edge` for a verb outside `edges`;
    a 0.1 doc and an undeclared kind get neither (mutant 50); a valid `edge_facets` entry changes
    nothing; each config fault is `bad-config` naming `.gmd/config.yml:<line>` (mutants 49, 60)."""
    f = _schema_tree(tmp_path / "ok", SCHEMA_OK)
    r = lint(f)
    found = issues(out(r))
    sa = " ".join(i["msg"] for i in found if i["code"] == "schema-attr")
    se = " ".join(i["msg"] for i in found if i["code"] == "schema-edge")
    assert r.returncode == 1 and "release" in sa and "note" in sa, (
        f"want schema-attr naming release and note, exit 1; got exit {r.returncode}:\n{out(r)}")
    assert "refs" in se and "ships-in" not in se, out(r)
    for name, kw in (("v01", {"version": "0.1"}), ("undeclared", {"kind": "other-kind"})):
        r = lint(_schema_tree(tmp_path / name, SCHEMA_OK, **kw))
        assert not (codes(out(r)) & {"schema-attr", "schema-edge"}), f"{name}:\n{out(r)}"
    facets = SCHEMA_OK + "edge_facets:\n  ships-in: [items]\n"
    plain, with_facet = lint(f), lint(_schema_tree(tmp_path / "facet", facets))
    strip = lambda t: sorted((i["line"], i["code"], i["msg"]) for i in issues(t))  # noqa: E731
    assert (with_facet.returncode, strip(out(with_facet))) == \
        (plain.returncode, strip(out(plain))), f"a valid facet changed lint:\n{out(with_facet)}"
    for name, cfg in sorted(BAD_CONFIGS.items()):
        r = lint(_schema_tree(tmp_path / name, "extra_verbs: [ships-in, refs]\n" + cfg))
        bad = [i for i in issues(out(r)) if i["code"] == "bad-config"]
        assert r.returncode == 1 and bad and re.search(r"\.gmd/config\.yml:\d+", out(r)), (
            f"{name}: want [bad-config] naming .gmd/config.yml:<line>\n{out(r)}")


# ---- A14: the rebuild check -----------------------------------------------------------------

A14_DOCS = {
    "a.md": ("adoc", "## R1 {#r1}\n\nstate: open\nnext: merge\n\n## R2 {#r2 kind=store}\n\n"
                     "state: parked\n"),
    "b.md": ("bdoc", "## S1 {#s1}\n\nstate: closed\n\n## S2 {#s2}\n\nowner: lead\n"),
    "c.md": ("cdoc", "## T1 {#t1}\n\nstate: open\n"),
}


def _rebuild(root: Path, *paths: Path) -> subprocess.CompletedProcess:
    return run([sys.executable, REBUILD, "--store", root, *paths], cwd=REPO, timeout=300)


@pytest.fixture
def daemon_proj(monkeypatch):
    """A throwaway project with a real test daemon (spawned on the short root, stopped at the
    end): the read snapshot `catalog.read.duckdb` that D2c step 1 copies is the daemon's."""
    from refmatrix import daemon as dm
    from tests.test_bridge_move_safety import _pin_child_pythonpath
    _pin_child_pythonpath(monkeypatch)
    base, proj, root = _store_project("t350r-")
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    assert dm.spawn_daemon_subprocess(root, watch_root=[]) and dm.ping(root)
    yield base, proj, root
    if dm.ping(root):
        dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


def _sync(proj: Path, *paths: Path) -> str:
    """`rmx sync -f … --semantic` through the daemon: the watcher's path, which records each
    file in `tracked_files` (the rebuild check's default scope and its stale rule)."""
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod
    args = ["sync", "--project-root", str(proj), "--semantic"]
    for p in paths:
        args += ["-f", str(p.resolve())]
    r = CliRunner().invoke(cli_mod.main, args)
    assert r.exit_code == 0, f"rmx sync: exit {r.exit_code}\n{r.output}\n{r.exception!r}"
    return r.output


def _snapshot(root: Path) -> None:
    from refmatrix import daemon as dm
    r = dm.call(root, "snapshot", {"force": True})
    assert "skipped" not in r, f"no read snapshot: {r}"


def test_a_rebuild_from_the_files_reproduces_the_store(daemon_proj):
    """A14 (D2c, L570), on a real test daemon: after edits each followed by a sync, the store
    equals a rebuild from the files (exit 0, nodes counted; nodes written in different runs
    compare equal, no time- or run-dependent key); doc-level stamps cleared by the daemon's
    `clear_tracked_stamps` op are not compared (mutant 61); a key in the store only is
    `[rebuild-parity] … store-only`, exit 1 (mutant 51); a file edited after its last sync is
    skipped, counted and printed (mutant 52); an empty scope says `compared none` and exits 1
    (mutant 53).

    The corpus goes in through `rmx sync -f … --semantic` rather than `rmx ingest-gmd` (lead's
    answer to red-350's A14 question): `ingest-gmd` records no `tracked_files` row, and the
    check's default scope and stale rule read that table."""
    from refmatrix import daemon as dm
    from tests.test_bridge_move_safety import _with_store
    base, proj, root = daemon_proj
    d = proj / "docs"
    files = {n: put(d / n, doc(b, doc_id=i)) for n, (i, b) in A14_DOCS.items()}
    _sync(proj, *files.values())
    a, b, c = files["a.md"], files["b.md"], files["c.md"]
    for edit, f in ((lambda t: t.replace("state: open\n", "state: running\n", 1), a),
                    (lambda t: t.replace("owner: lead\n", "owner: lead\nnote: x\n"), b),
                    (lambda t: t.replace("next: merge\n", ""), a),
                    (lambda t: t.replace("## S2 {#s2}\n\nowner: lead\nnote: x\n", ""), b),
                    (lambda t: t.replace("{#t1}", "{#t1-renamed}"), c)):
        f.write_text(edit(f.read_text()))
        _sync(proj, f)  # a later run than the files left untouched
    _snapshot(root)
    r = _rebuild(root)
    assert r.returncode == 0, f"the store differs from a rebuild of its files:\n{out(r)}"
    m = re.search(r"rebuild-parity: (\d+) nodes compared, (\d+) stale files skipped", out(r))
    assert m and int(m.group(1)) >= 4 and int(m.group(2)) == 0, out(r)

    dm.call(root, "clear_tracked_stamps", {})
    _snapshot(root)
    r = _rebuild(root)
    assert r.returncode == 0, f"cleared doc-level stamps were compared:\n{out(r)}"

    def plant(s):
        con = s._connect()
        row = con.execute("SELECT id, meta FROM entities WHERE name = 'adoc#r1'").fetchone()
        meta = json.loads(row[1]) if isinstance(row[1], str) else dict(row[1])
        meta["only_here"] = "1"
        con.execute("UPDATE entities SET meta = ? WHERE id = ?", (json.dumps(meta), row[0]))
    dm.stop_daemon(root)
    _with_store(root, plant)
    assert dm.spawn_daemon_subprocess(root, watch_root=[]) and dm.ping(root)
    _snapshot(root)
    r = _rebuild(root)
    lines = [ln for ln in out(r).splitlines() if "[rebuild-parity]" in ln]
    assert r.returncode == 1 and any("adoc#r1" in ln and "only_here" in ln and "store-only" in ln
                                     for ln in lines), out(r)

    c.write_text(c.read_text().replace("state: open", "state: edited after the sync"))
    future = time.time() + 60
    os.utime(c, (future, future))
    r = _rebuild(root)
    m = re.search(r"(\d+) stale files skipped", out(r))
    assert m and int(m.group(1)) == 1 and "c.md" in out(r), out(r)
    assert not [ln for ln in out(r).splitlines() if "[rebuild-parity]" in ln and "cdoc" in ln], \
        f"a stale file was compared:\n{out(r)}"

    empty = proj / "empty"
    empty.mkdir()
    put(empty / "plain.txt", "no GMD here\n")
    r = _rebuild(root, empty)
    assert r.returncode == 1 and "compared none" in out(r), out(r)


def test_a_rebuild_names_a_store_file_gone_from_disk(daemon_proj):
    """D2c as amended by the lead's A2 (green-350, 2026-12-08): the default scope is the tracked
    files plus the store's GMD doc entities by path, and a file the store names that is gone from
    disk is reported, named and counted, never skipped; the store then holds nodes no rebuild of
    the files gives, so the check exits 1. GREEN's own test: RED's A14 has no vanished file."""
    base, proj, root = daemon_proj
    d = proj / "docs"
    keep = put(d / "keep.md", doc("## K1 {#k1}\n\nstate: open\n", doc_id="keepdoc"))
    gone = put(d / "gone.md", doc("## G1 {#g1}\n\nstate: open\n", doc_id="gonedoc"))
    _sync(proj, keep, gone)
    gone.unlink()
    _snapshot(root)
    r = _rebuild(root)
    named = [ln for ln in out(r).splitlines() if "gone from disk" in ln and "gone.md" in ln]
    assert r.returncode == 1 and len(named) == 1 and "1 files gone" in out(r), out(r)


def test_a_rebuild_compares_each_partition_on_its_own(daemon_proj):
    """bug-674 (A4, bsd-350 S2; spec D2c step 4, "by name within its partition"): a file the
    store holds in two partitions is compared within each. Its copy in `p2`, written before an
    edit only the project partition synced, is stale there: skipped, printed naming `p2`; the
    project partition's copy compares clean, so the check exits 0. Keyed by path and name
    alone, the stale copy was compared against the edited file's rebuild."""
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod
    base, proj, root = daemon_proj
    f = put(proj / "docs" / "two.md", doc("## P1 {#p1}\n\nstate: open\n", doc_id="twodoc"))
    _sync(proj, f)
    r = CliRunner().invoke(cli_mod.main, ["-p", "p2", "ingest-gmd", str(f.resolve())])
    assert r.exit_code == 0, f"rmx -p p2 ingest-gmd: exit {r.exit_code}\n{r.output}"
    f.write_text(f.read_text().replace("state: open", "state: closed"))
    _sync(proj, f)
    _snapshot(root)
    r = _rebuild(root)
    stale = [ln for ln in out(r).splitlines() if "stale in the store" in ln and "two.md" in ln]
    assert r.returncode == 0 and len(stale) == 1 and "in p2:" in stale[0], out(r)
    m = re.search(r"rebuild-parity: (\d+) nodes compared, 1 stale files skipped", out(r))
    assert m and int(m.group(1)) >= 1, out(r)


def test_a_rebuild_names_a_file_the_bridge_refuses(daemon_proj):
    """bug-675 (A4, bsd-350 S3): a file in scope that the bridge refuses (a list `id:`) is named
    with the refusal, counted (`1 files refused`) and exits 1, never dropped from the scope
    unseen: its store nodes could not be compared."""
    base, proj, root = daemon_proj
    keep = put(proj / "docs" / "keep.md", doc("## K1 {#k1}\n\nstate: open\n", doc_id="keepdoc"))
    _sync(proj, keep)
    bad = put(proj / "docs" / "bad.md", doc("## B1 {#b1}\n\nB.\n", doc_id="[x, y]"))
    _snapshot(root)
    r = _rebuild(root, keep, bad)
    named = [ln for ln in out(r).splitlines() if "bridge refuses" in ln and "bad.md" in ln]
    assert r.returncode == 1 and len(named) == 1 and "1 files refused" in out(r), out(r)


# =============================================================================================
# Slice B: sections
# =============================================================================================

ONE = ("## One {#one}\n\n"
       "Para one. {#p1}\n\n"
       "rel: depends-on -> [[#two]]\n\n"
       "### Sub {#sub}\n\n"
       "Sub body.\n")
TWO = ("## Two {#two}\n\n"
       "```text\n## Fake {#fake}\n```\n\n"
       "A paragraph with an anchor. {#para}\nIts second line.\n\n"
       "- item one {#li}\n  continuation\nlazy continuation\n  - nested\n- item two\n\n"
       "| a | b |\n|---|---|\n| r1 {#row1} | x |\n| r2 | y |\n")
THREE = "## Three {#three}\n\nEnd.\n"
SECT = doc("Intro.\n\n" + ONE + "\n\n" + TWO + "\n" + THREE)
EXTENTS = {
    "one": ONE,
    "two": TWO,
    "para": "A paragraph with an anchor. {#para}\nIts second line.\n",
    "li": "- item one {#li}\n  continuation\nlazy continuation\n  - nested\n",
    "row1": "| r1 {#row1} | x |\n",
}


def _sect(tmp: Path, text: str = SECT, name: str = "f.md") -> Path:
    return put(repo_dir(tmp) / name, text)


def _span(full: str, piece: str) -> "tuple[int, int]":
    a = full[:full.index(piece)].count("\n") + 1
    return a, a + piece.count("\n") - 1


@pytest.mark.parametrize("anchor", sorted(EXTENTS))
def test_section_get_returns_the_extent(tmp_path, anchor):
    """B1 (D3): stdout is the file's bytes over the extent (a heading with its subsection and no
    trailing blanks, past a fenced `## Fake`; a paragraph; a list item with lazy continuation and
    a nested item; a table row); `sha == sha256(text)`; the one stderr line (mutant 6)."""
    f = _sect(tmp_path)
    want = EXTENTS[anchor]
    r = gmd("section", "get", f"{f}#{anchor}")
    assert r.returncode == 0, out(r)
    assert r.stdout == want, f"extent of #{anchor}:\n{r.stdout!r}\nwant\n{want!r}"
    sha = hashlib.sha256(want.encode()).hexdigest()
    a, b = _span(SECT, want)
    m = re.search(rf"^gmd section: (.+):(\d+)-(\d+) #{re.escape(anchor)} (\d+) B sha "
                  rf"([0-9a-f]{{12}})$", r.stderr, re.M)
    assert m, f"no `gmd section:` stderr line:\n{r.stderr}"
    assert (int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5)) == \
        (a, b, len(want.encode()), sha[:12]), m.group(0)
    j = section_json(f"{f}#{anchor}")
    assert j["sha"] == sha and j["text"] == want and j["lines"] == [a, b], j


def _set(ref: str, content: str, tmp: Path, *extra: str) -> subprocess.CompletedProcess:
    c = tmp / f"content-{abs(hash(content)) % 10**8}.txt"
    c.write_text(content)
    return gmd("section", "set", ref, "--content-file", c, *extra)


def _apply(ref: str, content: str, tmp: Path, *extra: str) -> subprocess.CompletedProcess:
    base = section_json(ref)["sha"][:12]
    return _set(ref, content, tmp, "--apply", "--base", base, *extra)


@pytest.mark.parametrize("kind", ["plain-0640", "symlink"])
def test_section_set_splices_only_the_section(tmp_path, kind):
    """B2 (D4 steps 3, 7): `--apply --base` changes only the span; the mode is kept (mutant 16);
    the inode changes; no candidate is left; a `get` returns the new sha; a symlinked doc stays a
    link and its target holds the change (mutant 17)."""
    d = repo_dir(tmp_path / "w")
    real = put(d / "real" / "f.md", SECT)
    if kind == "plain-0640":
        real.chmod(0o640)
        target = real
    else:
        target = d / "link.md"
        target.symlink_to(real)
    before = real.read_text()
    ino = real.stat().st_ino
    new = ONE.replace("Para one. {#p1}", "Para one, edited. {#p1}")
    r = _apply(f"{target}#one", new, tmp_path)
    assert r.returncode == 0, out(r)
    after = real.read_text()
    assert after == before.replace(ONE, new), "bytes outside the span changed"
    assert real.stat().st_ino != ino, "not written by rename"
    if kind == "plain-0640":
        assert (real.stat().st_mode & 0o777) == 0o640, oct(real.stat().st_mode)
    else:
        assert target.is_symlink() and target.resolve() == real.resolve()
    assert candidates(real.parent) == [] and candidates(d) == []
    assert section_json(f"{target}#one")["sha"] == hashlib.sha256(new.encode()).hexdigest()


B3_ONE_PIECES = {
    "drop-sub": (ONE.replace("### Sub {#sub}\n\n", ""), ("--drop-anchor", "sub")),
    "drop-rel": (ONE.replace("rel: depends-on -> [[#two]]\n\n", ""), "edge"),
    "move-rel": (ONE.replace("rel: depends-on -> [[#two]]\n\n", "") +
                 "\nrel: depends-on -> [[#two]]\n", "edge"),
}
B3_REFUSED = {
    "unclosed-fence": ONE.replace("Para one. {#p1}\n\n", "Para one. {#p1}\n\n```\n"),
    "rename-target": ONE.replace("{#one}", "{#uno}"),
    "sibling-heading": ONE + "\n## Extra {#extra}\n\nX.\n",
}


def _drop_edge_form(text: str, owner: str = "one") -> str:
    m = re.search(rf"(#{owner} rel: depends-on -> \[\[[^\]]*\]\])", text)
    assert m, f"the refusal does not print the dropped edge as `#{owner} rel: …`:\n{text}"
    return m.group(1)


def test_section_set_refuses_an_unnamed_graph_drop(tmp_path):
    """B3 (D4 step 4): a dropped anchor, a dropped `rel:`, a `rel:` moved under another anchored
    heading, an unclosed fence, a renamed target and a sibling heading are refused, file
    unchanged; the first three apply once named; a `rel:` moved past a paragraph anchor under one
    heading applies unnamed; naming a kept `#sub` is refused naming it (mutant 32); the unclosed
    fence stays refused with every swallowed anchor named (mutants 7, 33)."""
    for case, (content, name) in sorted(B3_ONE_PIECES.items()):
        f = _sect(tmp_path / case)
        before = f.read_bytes()
        r = _apply(f"{f}#one", content, tmp_path)
        assert r.returncode == 1 and f.read_bytes() == before, f"{case}: not refused\n{out(r)}"
        flags = name if isinstance(name, tuple) else ("--drop-edge", _drop_edge_form(out(r)))
        r = _apply(f"{f}#one", content, tmp_path, *flags)
        assert r.returncode == 0, f"{case}: refused though named {flags}\n{out(r)}"
        assert f.read_text() == SECT.replace(ONE, content), case
    for case, content in sorted(B3_REFUSED.items()):
        f = _sect(tmp_path / case)
        before = f.read_bytes()
        r = _apply(f"{f}#one", content, tmp_path)
        assert r.returncode == 1 and f.read_bytes() == before, f"{case}: not refused\n{out(r)}"
    f = _sect(tmp_path / "para-move")
    moved = ONE.replace("Para one. {#p1}\n\nrel: depends-on -> [[#two]]\n\n",
                        "rel: depends-on -> [[#two]]\n\nPara one. {#p1}\n\n")
    r = _apply(f"{f}#one", moved, tmp_path)
    assert r.returncode == 0, f"a rel: moved past a paragraph anchor was refused:\n{out(r)}"
    f = _sect(tmp_path / "kept")
    before = f.read_bytes()
    r = _apply(f"{f}#one", ONE.replace("Sub body.", "Sub body, edited."), tmp_path,
               "--drop-anchor", "sub")
    assert r.returncode == 1 and "sub" in out(r) and f.read_bytes() == before, out(r)
    # the 6b6a610 shape: every anchor the stray fence swallows, named
    f = _sect(tmp_path / "fence-named")
    before = f.read_bytes()
    content = B3_REFUSED["unclosed-fence"]
    b1 = put(tmp_path / "b1" / "f.md", SECT.replace(ONE, content))
    lm = load_lint()
    gone = sorted(set(lm.parse_doc(f)[0].node_ids) - set(lm.parse_doc(b1)[0].node_ids))
    assert gone, "fixture: the stray fence swallows no anchor"
    flags = [x for a in gone for x in ("--drop-anchor", a)]
    r = _apply(f"{f}#one", content, tmp_path, *flags)
    assert r.returncode == 1 and f.read_bytes() == before, \
        f"the unclosed fence applied once its anchors were named {gone}:\n{out(r)}"
    assert "fence" in out(r).lower(), out(r)


_PLAIN = doc("## A {#a}\n\nText.\n\n## Plain heading\n\nrel: depends-on -> [[#root]]\n")
_IN_A = doc("## A {#a}\n\nText.\n\nrel: depends-on -> [[#root]]\n\n## B {#b}\n\nB.\n")
STORE_OWNER_CASES = {
    # A3 re-judged under A4 (bug-673): the edge's stored owner is `_h1` (## Plain heading)
    # before and after, so the replace moves nothing and applies unnamed.
    "anchored-heading-added": (_PLAIN, "## A {#a}\n\nText.\n",
                               "\n### New {#new}\n\nNew.\n", None),
    # bsd-350's S1 probe: an unanchored `### Sub` above the `rel:` moves it from #a to `_h1`.
    "unanchored-above-rel": (_IN_A, "Text.\n\nrel:", "Text.\n\n### Sub\n\nrel:", "a"),
    # an unanchored heading in the span renumbers the one past it: the stored edge moves from
    # `_h1` to `_h2` outside the span (mutant 7b).
    "renumbered-past-span": (_PLAIN, "## A {#a}\n\nText.\n", "\n### Sub\n\nSub.\n", "_h1"),
}


@pytest.mark.parametrize("case", sorted(STORE_OWNER_CASES))
def test_section_set_keys_edges_on_the_store_owner(tmp_path, case):
    """B3, GREEN's cases (the lead's A3 and A4, bug-673, mutant 7b): the graph diff owns each
    `rel:` the way the store does, an unanchored heading as its auto id `_h<n>`. A replace that
    moves no stored owner applies unnamed; one that moves a stored edge is refused naming
    `#<stored owner> rel: depends-on -> [[#root]]`, file unchanged, and applies once
    `--drop-edge` names it."""
    text, old, add, owner = STORE_OWNER_CASES[case]
    f = _sect(tmp_path, text, "t.md")
    span = section_json(f"{f}#a")["text"]
    new = span.replace(old, old + add) if old.startswith("## ") else span.replace(old, add)
    want = text.replace(span, new)
    assert new != span and want != text, "fixture: the replace changes nothing"
    before = f.read_bytes()
    r = _apply(f"{f}#a", new, tmp_path)
    if owner is None:
        assert r.returncode == 0 and f.read_text() == want, f"refused:\n{out(r)}"
        return
    assert r.returncode == 1 and f.read_bytes() == before, f"not refused:\n{out(r)}"
    edge = _drop_edge_form(out(r), owner)
    assert edge == f"#{owner} rel: depends-on -> [[#root]]", out(r)
    r = _apply(f"{f}#a", new, tmp_path, "--drop-edge", edge)
    assert r.returncode == 0 and f.read_text() == want, out(r)


# The kernel cuts a regular-file write at RLIMIT_FSIZE (EFBIG past it, SIGXFSZ ignored), set in
# the child only, as bug-208's test does: an OS write fault with nothing patched.
_FSIZE_EXEC = """
import os, resource, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
lim = int(sys.argv[1])
resource.setrlimit(resource.RLIMIT_FSIZE, (lim, lim))
os.execv(sys.argv[2], sys.argv[2:])
"""


@pytest.mark.parametrize("fault", ["short-write", "read-only-dir"])
def test_a_candidate_write_is_whole_or_a_named_refusal(tmp_path, fault):
    """bug-676 (A4, bsd-350 M1, M2; D4 step 7, "an `OSError` at any step is a refusal that
    names it"): `section set --apply` whose candidate write the kernel cuts 10 bytes short (in
    the doc's trailing prose, where no gate looks) is refused naming the write, and one into a
    directory it cannot write is refused by name, not a traceback; the file is unchanged either
    way. With one unlooped `os.write` the cut candidate was installed."""
    text = SECT + "\n" + "Closing prose. " * 30 + "\n"
    f = _sect(tmp_path / fault, text)
    span = section_json(f"{f}#one")
    new = span["text"].replace("Sub body.", "Sub body, edited.")
    c = tmp_path / "content.txt"
    c.write_text(new)
    args = ["section", "set", f"{f}#one", "--content-file", c, "--apply",
            "--base", span["sha"][:12]]
    before = f.read_bytes()
    if fault == "short-write":
        limit = len(before) + len(new.encode()) - len(span["text"].encode()) - 10
        r = run([sys.executable, "-c", _FSIZE_EXEC, limit, "/bin/bash", GMD, *args])
    else:
        f.parent.chmod(0o500)
        try:
            r = gmd(*args)
        finally:
            f.parent.chmod(0o700)
    o = out(r)
    assert r.returncode == 1 and "refused" in o and "cannot write the candidate" in o, o
    assert "Traceback" not in o and f.read_bytes() == before, o
    assert not list(f.parent.glob(f".{f.name}.*.tmp")), "a candidate was left behind"


def _b4_tree(tmp: Path, text: str = SECT) -> Path:
    d = repo_dir(tmp)
    put(d / "bdoc.md", doc("## E {#exists}\n\nE.\n", doc_id="bdoc", title="B"))
    put(d / "r.md", doc("## A {#a}\n\nk: 1\n", doc_id="r", title="R"))
    return put(d / "f.md", text)


B4_NEW = {
    "local-anchor": ("See [[#nolocal]].\n", "dangling-local"),
    "cross-doc-anchor": ("See [[bdoc#nosuch]].\n", "dangling-anchor"),
    "malformed-rel": ("rel: this is not an edge\n", "malformed-rel"),
    "stale-view": ("\n<!-- gmd:view from=r.md cols=@anchor -->\n<!-- gmd:view-end -->\n",
                   "stale-view"),
}


def test_section_set_refuses_a_new_lint_finding(tmp_path):
    """B4 (D4 step 5): a new lint finding refuses, naming its code, the cross-doc
    `dangling-anchor` included (mutant 34); a new `[[nosuch]]` applies and is listed as unjudged;
    findings already in the doc never block, though they moved lines and the stale view's
    message names the path (mutants 8, 28, 35)."""
    for case, (extra, code) in sorted(B4_NEW.items()):
        f = _b4_tree(tmp_path / case)
        before = f.read_bytes()
        r = _apply(f"{f}#one", ONE + extra, tmp_path)
        assert r.returncode == 1 and code in out(r) and f.read_bytes() == before, (
            f"{case}: want a refusal naming {code}\n{out(r)}")
    f = _b4_tree(tmp_path / "doc-only")
    r = _apply(f"{f}#one", ONE + "See [[nosuch]].\n", tmp_path, "--json")
    assert r.returncode == 0, out(r)
    unjudged = json.loads(r.stdout)["lint"]["unjudged"]
    assert "dangling-doc" in json.dumps(unjudged) and "nosuch" in json.dumps(unjudged), unjudged
    planted = SECT.replace(THREE, "## Three {#three}\n\nEnd.\n\nrel: depnds-on -> [[#root]]\n\n"
                                  "<!-- gmd:view from=r.md cols=@anchor -->\n"
                                  "<!-- gmd:view-end -->\n")
    f = _b4_tree(tmp_path / "already-there", planted)
    lr = lint(f, "--reconcile")
    assert {"unknown-verb", "stale-view"} <= codes(out(lr)), f"fixture:\n{out(lr)}"
    r = _apply(f"{f}#one", ONE.replace("Sub body.\n", "Sub body.\nMore.\nMore.\n"), tmp_path)
    assert r.returncode == 0, f"findings already in the doc blocked the replace:\n{out(r)}"


def test_section_set_needs_the_current_base(tmp_path):
    """B5 (D4 steps 1, 7): no base and a stale base are refused (stale names the current sha),
    file unchanged; a 12-hex prefix applies; content equal to the section is `changed: false`
    with a stale base and with none, bytes, inode and mtime unchanged (mutants 9, 18)."""
    f = _sect(tmp_path)
    new = ONE.replace("Sub body.", "Sub body, v2.")
    before = f.read_bytes()
    r = _set(f"{f}#one", new, tmp_path, "--apply")
    assert r.returncode == 1 and f.read_bytes() == before, f"no base applied:\n{out(r)}"
    dry = _set(f"{f}#one", new, tmp_path, "--json")
    assert dry.returncode == 0, out(dry)
    old_base = json.loads(dry.stdout)["base"]
    f.write_text(SECT.replace("Sub body.", "Sub body, edited by hand."))
    cur = section_json(f"{f}#one")["sha"]
    before = f.read_bytes()
    r = _set(f"{f}#one", new, tmp_path, "--apply", "--base", old_base[:12])
    assert r.returncode == 1 and cur[:12] in out(r) and f.read_bytes() == before, out(r)
    r = _set(f"{f}#one", new, tmp_path, "--apply", "--base", cur[:12])
    assert r.returncode == 0 and new in f.read_text(), out(r)
    same = section_json(f"{f}#one")["text"]
    s0 = snap(f)
    for extra in (("--apply", "--base", old_base[:12]), ("--apply",)):
        r = _set(f"{f}#one", same, tmp_path, *extra, "--json")
        assert r.returncode == 0 and json.loads(r.stdout)["changed"] is False, out(r)
        assert snap(f) == s0, f"an equal replace touched the file ({extra})"


B6_DOC = doc("## R {#r}\n\nstate: open\nnext: merge\n\nProse r.\n\n"
             "## B {#b}\n\nProse b.\n\n"
             "## C {#c}\n\nrel: depends-on -> [[#r]]\n\nProse c.\n\n"
             "## D {#d}\n\nstate: only\n\nProse d.\n\n"
             "## E {#e kind=store}\n\nProse e.\n\nPara anchor here. {#pa}\n")
B6_WRITES = {
    "change": (("#r", "state=closed"), lambda t: t.replace("state: open\n", "state: closed\n")),
    "add": (("#r", "owner=lead"),
            lambda t: t.replace("next: merge\n", "next: merge\nowner: lead\n")),
    "unset": (("#r", "--unset", "next"), lambda t: t.replace("next: merge\n", "")),
    "create-on-bare": (("#b", "state=new"),
                       lambda t: t.replace("## B {#b}\n\n", "## B {#b}\n\nstate: new\n\n")),
    "create-before-rel-run": (("#c", "state=new"),
                              lambda t: t.replace("## C {#c}\n\n", "## C {#c}\n\nstate: new\n\n")),
    "unset-last": (("#d", "--unset", "state"),
                   lambda t: t.replace("## D {#d}\n\nstate: only\n\n", "## D {#d}\n\n")),
    "pipe-value": (("#r", "note=a | b"),
                   lambda t: t.replace("next: merge\n", "next: merge\nnote: a | b\n")),
    "dry-run": (("#r", "state=closed", "--dry-run"), lambda t: t),
}
B6_REFUSED = {
    "newline-value": (("#r", "state=a\nb"), "newline"),
    "unset-absent": (("#r", "--unset", "nosuch"), "nosuch"),
    "reserved-key": (("#r", "line=5"), "reserved-attr"),
    "inline-list-key": (("#e", "kind=x"), "attr-conflict"),
    "paragraph-anchor": (("#pa", "state=x"), "pa"),
}


def test_attr_set_rewrites_only_the_block(tmp_path):
    """B6 (D4 `attr set`): only the block's lines change; a new block sits between blank lines,
    before a `rel:`-only run; `--unset` of the last key restores the section; `--dry-run` writes
    nothing; each refusal is exit 1 naming its reason, file unchanged; a bad key shape and
    `KEY=` are exit 2 naming the key."""
    for case, (args, expect) in sorted(B6_WRITES.items()):
        f = _sect(tmp_path / case, B6_DOC)
        ref, *rest = args
        r = gmd("attr", "set", f"{f}{ref}", *rest)
        assert r.returncode == 0, f"{case}: exit {r.returncode}\n{out(r)}"
        assert f.read_text() == expect(B6_DOC), f"{case}:\n" + "".join(difflib.unified_diff(
            expect(B6_DOC).splitlines(True), f.read_text().splitlines(True)))
    for case, (args, named) in sorted(B6_REFUSED.items()):
        f = _sect(tmp_path / case, B6_DOC)
        before = f.read_bytes()
        ref, *rest = args
        r = gmd("attr", "set", f"{f}{ref}", *rest)
        assert r.returncode == 1 and named in out(r) and f.read_bytes() == before, (
            f"{case}: want exit 1 naming {named!r}\n{out(r)}")
    f = _sect(tmp_path / "v01", doc("## R {#r}\n\nProse.\n", version="0.1"))
    r = gmd("attr", "set", f"{f}#r", "state=x")
    assert r.returncode == 1 and 'attributes need gmd: "0.2"' in out(r), out(r)
    for case, kv, key in (("bad-shape", "Bad=1", "Bad"), ("empty-value", "state=", "state")):
        f = _sect(tmp_path / case, B6_DOC)
        r = gmd("attr", "set", f"{f}#r", kv)
        assert r.returncode == 2 and key in out(r), f"{case}:\n{out(r)}"


@pytest.mark.repo_guard("code")
@pytest.mark.parametrize("rel", ["workflow/plan-of-plans.md", "workflow/bug_registry.md"])
def test_every_real_pop_section_round_trips(tmp_path, rel):
    """B7 (D3, D4 step 1), real input: for every anchored heading of a copy, `get` then `set` of
    the same text is `changed: false`; the extents nest by level."""
    d = repo_dir(tmp_path)
    f = d / Path(rel).name
    shutil.copy2(REPO / rel, f)
    lines = f.read_text().splitlines()
    anchors = [a for a, ln in load_lint().parse_doc(f)[0].node_ids.items()
               if re.match(r"#{1,6} ", lines[ln - 1])]
    assert anchors, f"fixture: no anchored heading in {rel}"
    spans = []
    for a in anchors:
        j = section_json(f"{f}#{a}", "--max-bytes", "0")
        r = _set(f"{f}#{a}", j["text"], tmp_path, "--json")
        assert r.returncode == 0 and json.loads(r.stdout)["changed"] is False, f"#{a}:\n{out(r)}"
        spans.append((j["lines"][0], j["lines"][1], j["level"], a))
    spans.sort()
    for i, (a0, b0, lv0, n0) in enumerate(spans):
        for a1, b1, lv1, n1 in spans[i + 1:]:
            if a1 > b0:
                break
            assert b1 <= b0 and lv1 > lv0, f"#{n1} {a1}-{b1} does not nest in #{n0} {a0}-{b0}"


B8_ANCHOR_REFUSALS = {
    "empty-anchor": ("", ["root"]),
    "unknown-near-one": ("onee", ["one"]),
    "in-a-fence": ("fake", ["fake"]),
    "auto-id": ("_h1", ["_h1"]),
}


def test_section_get_refuses_what_it_cannot_address(tmp_path):
    """B8 (D3 `#d3-refusals`): each refusal is exit 1 with its named reason (the empty anchor
    lists the top-level anchors, the unknown one suggests `one`, the twice-carried one names both
    lines); a missing file and a ref with no `#` are exit 2."""
    f = _sect(tmp_path / "w")
    for case, (anchor, named) in sorted(B8_ANCHOR_REFUSALS.items()):
        r = gmd("section", "get", f"{f}#{anchor}")
        assert r.returncode == 1 and all(n in out(r) for n in named), f"{case}:\n{out(r)}"
    tw = _sect(tmp_path / "twice", doc("## A {#dup}\n\nA.\n\n## B {#dup}\n\nB.\n"))
    lines = [i + 1 for i, ln in enumerate(tw.read_text().splitlines()) if "{#dup}" in ln]
    r = gmd("section", "get", f"{tw}#dup")
    assert r.returncode == 1 and all(str(n) in out(r) for n in lines), out(r)
    plain = put(tmp_path / "plain" / "p.md", "# Plain\n\nNot GMD.\n")
    r = gmd("section", "get", f"{plain}#x")
    assert r.returncode == 1 and "gmd" in out(r).lower(), out(r)
    for case, raw in (("cr", SECT.replace("Intro.\n", "Intro.\r\n").encode()),
                      ("form-feed", SECT.replace("Intro.", "Intro.\x0c").encode()),
                      ("u2028", SECT.replace("Intro.", "Intro. ").encode()),
                      ("not-utf8", SECT.encode() + b"\xff\xfe\n")):
        p = tmp_path / case / "f.md"
        p.parent.mkdir()
        p.write_bytes(raw)
        r = gmd("section", "get", f"{p}#one")
        assert r.returncode == 1 and "Traceback" not in out(r), f"{case}:\n{out(r)}"
    r = gmd("section", "get", f"{tmp_path / 'nosuch.md'}#one")
    assert r.returncode == 2, out(r)
    r = gmd("section", "get", str(f))
    assert r.returncode == 2, out(r)


def test_section_get_is_bounded_by_max_bytes(tmp_path):
    """B9 (D4 `#d4-read`): the default 16,000 B on a 20 KB section gives whole lines within the
    budget, `truncated`, and the whole section's `bytes` and `sha`; stderr names the cut and the
    children; 100 cuts at 100; 0 reads it whole; -1 is exit 2."""
    big = "## Big {#big}\n\n" + "".join(f"line {i:04d} " + "x" * 89 + "\n" for i in range(200))
    big += "\n### Kid {#kid}\n\nkid.\n"
    f = _sect(tmp_path, doc(big))
    whole = big.encode()
    for flags, budget in (((), 16000), (("--max-bytes", "100"), 100)):
        r = gmd("section", "get", f"{f}#big", *flags)
        assert r.returncode == 0, out(r)
        got = r.stdout.encode()
        assert 0 < len(got) <= budget and whole.startswith(got) and got.endswith(b"\n"), len(got)
        assert re.search(rf"truncated at {len(got)} of {len(whole)} B", r.stderr), r.stderr
        assert "--max-bytes 0" in r.stderr and "#kid" in r.stderr, r.stderr
        j = section_json(f"{f}#big", *flags)
        assert j["truncated"] is True and j["bytes"] == len(whole), j
        assert j["sha"] == hashlib.sha256(whole).hexdigest()
    r = gmd("section", "get", f"{f}#big", "--max-bytes", "0")
    assert r.returncode == 0 and r.stdout == big, out(r)[-500:]
    r = gmd("section", "get", f"{f}#big", "--max-bytes", "-1")
    assert r.returncode == 2, out(r)


def test_section_set_dry_run_writes_nothing(tmp_path):
    """B10 (D4 step 6): the JSON holds `diff`, `base`, `graph` and `lint`; the file's bytes,
    inode and mtime are unchanged; no candidate is left beside it."""
    f = _sect(tmp_path)
    s0 = snap(f)
    r = _set(f"{f}#one", ONE.replace("Sub body.", "Sub body, dry."), tmp_path, "--json")
    assert r.returncode == 0, out(r)
    j = json.loads(r.stdout)
    assert {"diff", "base", "graph", "lint"} <= set(j) and j["applied"] is False, j
    assert snap(f) == s0 and candidates(f.parent) == []


# ---- B11: the write lock --------------------------------------------------------------------

_HOLDER = ("import fcntl, os, sys\n"
           "fd = os.open(sys.argv[1], os.O_RDONLY)\n"
           "fcntl.flock(fd, fcntl.LOCK_EX)\n"
           "print('held', flush=True)\n"
           "sys.stdin.readline()\n")


def _hold(d: Path) -> subprocess.Popen:
    p = subprocess.Popen([sys.executable, "-c", _HOLDER, str(d)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "held", "the lock holder did not take the lock"
    return p


def _release(p: subprocess.Popen) -> None:
    p.stdin.write("\n")
    p.stdin.flush()
    p.wait(timeout=30)


def test_writes_take_the_directory_lock(tmp_path):
    """B11 (D4 `#d4-lock`): while a helper holds the `flock` on the doc's directory (a gate, not a
    sleep), `section set --apply`, `attr set` and `view render` with `--lock-wait 0.2` are refused
    naming the dir, file unchanged; a `get` and a dry run succeed; two `attr set` processes on
    different sections of one file, released together, both land (mutant 27)."""
    d = repo_dir(tmp_path / "w")
    f = put(d / "f.md", B6_DOC)
    _view_fixture(d)
    v = d / "v.md"
    base = section_json(f"{f}#r")["sha"][:12]
    holder = _hold(d)
    try:
        before, vbefore = f.read_bytes(), v.read_bytes()
        cf = put(tmp_path / "c.txt", "## R {#r}\n\nstate: open\nnext: merge\n\nProse, locked.\n")
        for args in (("section", "set", f"{f}#r", "--content-file", cf, "--apply", "--base", base,
                      "--lock-wait", "0.2"),
                     ("attr", "set", f"{f}#r", "state=x", "--lock-wait", "0.2"),
                     ("view", "render", v, "--lock-wait", "0.2")):
            r = gmd(*args)
            msg = re.search(r"another GMD write holds (\S+) \(waited 0\.2 s\)", out(r))
            assert r.returncode == 1 and msg, f"{args[0]} {args[1]}: not refused\n{out(r)}"
            assert Path(msg.group(1)).resolve() == d.resolve(), msg.group(0)
        assert f.read_bytes() == before and v.read_bytes() == vbefore
        assert gmd("section", "get", f"{f}#r").returncode == 0
        r = gmd("attr", "set", f"{f}#r", "state=x", "--dry-run")
        assert r.returncode == 0 and f.read_bytes() == before, out(r)
        procs = [subprocess.Popen(["bash", str(GMD), "attr", "set", f"{f}{ref}", kv],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                 for ref, kv in (("#r", "state=both-r"), ("#d", "state=both-d"))]
    finally:
        _release(holder)
    for p in procs:
        o, _ = p.communicate(timeout=60)
        assert p.returncode == 0, o
    text = f.read_text()
    assert "state: both-r" in text and "state: both-d" in text, text


B12_DOC = doc("## R {#r}\n\nstate: open\nrel: depends-on -> [[#t]]\n\nProse r.\n\n"
              "## H {#h}\n\nrel: depends-on -> [[#t]] {a=1 b=2}\n\nProse h.\n\n"
              "## B {#b}\n\nProse b.\n\n"
              "## M {#m}\n\nrel: depends-on -> [[#t]] [[#u]]\n\nProse m.\n\nPara anchor. {#pa}\n\n"
              "## T {#t}\n\nT.\n\n## U {#u}\n\nU.\n")
H_LINE = "rel: depends-on -> [[#t]] {a=1 b=2}\n"
B12_WRITES = {
    "add-to-record-block": (("set", "#r", "supports", "[[#u]]"), lambda t: t.replace(
        "state: open\nrel: depends-on -> [[#t]]\n",
        "state: open\nrel: depends-on -> [[#t]]\nrel: supports -> [[#u]]\n")),
    "add-after-rel-run": (("set", "#h", "supports", "[[#u]]"),
                          lambda t: t.replace(H_LINE, H_LINE + "rel: supports -> [[#u]]\n")),
    "add-to-bare-heading": (("set", "#b", "supports", "[[#u]]"), lambda t: t.replace(
        "## B {#b}\n\n", "## B {#b}\n\nrel: supports -> [[#u]]\n\n")),
    "change-one": (("set", "#h", "depends-on", "[[#t]]", "a=3"),
                   lambda t: t.replace(H_LINE, "rel: depends-on -> [[#t]] {a=3 b=2}\n")),
    "unset-one": (("set", "#h", "depends-on", "[[#t]]", "--unset", "b"),
                  lambda t: t.replace(H_LINE, "rel: depends-on -> [[#t]] {a=1}\n")),
    "value-with-spaces": (("set", "#h", "depends-on", "[[#t]]", "note=two words"),
                          lambda t: t.replace(
                              H_LINE, 'rel: depends-on -> [[#t]] {a=1 b=2 note="two words"}\n')),
    "rm": (("rm", "#h", "depends-on", "[[#t]]"), lambda t: t.replace(H_LINE, "", 1)),
}
B12_REFUSED = {
    "quote-in-value": ("set", "#h", "depends-on", "[[#t]]", 'note=say "hi"'),
    "two-target-line": ("set", "#m", "depends-on", "[[#t]]", "k=v"),
    "paragraph-anchor": ("set", "#pa", "supports", "[[#u]]"),
}


def test_edge_set_and_rm_write_one_line(tmp_path):
    """B12 (D4 `edge set|rm`): only that line is added (at the end of the block, after the `rel:`
    run, or in a new paragraph), rewritten or removed (mutant 40); each refusal is exit 1 naming
    its reason, file unchanged; a target that is not `[[…]]` or a URL is exit 2."""
    for case, (args, expect) in sorted(B12_WRITES.items()):
        f = _sect(tmp_path / case, B12_DOC)
        sub, ref, *rest = args
        r = gmd("edge", sub, f"{f}{ref}", *rest)
        assert r.returncode == 0, f"{case}: exit {r.returncode}\n{out(r)}"
        assert f.read_text() == expect(B12_DOC), f"{case}:\n" + "".join(difflib.unified_diff(
            expect(B12_DOC).splitlines(True), f.read_text().splitlines(True)))
    for case, (sub, ref, *rest) in sorted(B12_REFUSED.items()):
        f = _sect(tmp_path / case, B12_DOC)
        before = f.read_bytes()
        r = gmd("edge", sub, f"{f}{ref}", *rest)
        assert r.returncode == 1 and out(r).strip() and f.read_bytes() == before, \
            f"{case}:\n{out(r)}"
    f = _sect(tmp_path / "v01", doc("## R {#r}\n\nProse.\n\n## T {#t}\n\nT.\n", version="0.1"))
    r = gmd("edge", "set", f"{f}#r", "supports", "[[#t]]", "k=v")
    assert r.returncode == 1 and 'edges with attributes are written in gmd: "0.2" docs' in out(r)
    f = _sect(tmp_path / "bad-target", B12_DOC)
    r = gmd("edge", "set", f"{f}#h", "supports", "#u")
    assert r.returncode == 2, out(r)


B13_DOC = doc("## H {#h}\n\nrel: depends-on -> [[#t]] {a=1 b=2}\nrel: supports -> [[#u]]\n\n"
              "Prose h.\n\n## T {#t}\n\nT.\n\n## U {#u}\n\nU.\n")
B13_H = "## H {#h}\n\nrel: depends-on -> [[#t]] {a=1 b=2}\nrel: supports -> [[#u]]\n\nProse h.\n"


def test_a_changed_edge_attribute_is_reported_not_refused(tmp_path):
    """B13 (D2b identity, D4 step 4): a replace that changes one edge's attributes applies, with
    `graph.rels.changed` listing the old and new attributes (mutant 41); one that also drops an
    edge is refused until the drop is named."""
    f = _sect(tmp_path / "changed", B13_DOC)
    r = _apply(f"{f}#h", B13_H.replace("b=2", "b=9"), tmp_path, "--json")
    assert r.returncode == 0, out(r)
    changed = json.loads(r.stdout)["graph"]["rels"]["changed"]
    blob = json.dumps(changed)
    assert changed and '"b": "2"' in blob and '"b": "9"' in blob, changed
    f = _sect(tmp_path / "dropped", B13_DOC)
    content = B13_H.replace("b=2", "b=9").replace("rel: supports -> [[#u]]\n", "")
    r = _apply(f"{f}#h", content, tmp_path)
    assert r.returncode == 1, out(r)
    r = _apply(f"{f}#h", content, tmp_path, "--drop-edge", "#h rel: supports -> [[#u]]")
    assert r.returncode == 0, out(r)


# =============================================================================================
# Slice C: views
# =============================================================================================

C1_RECORDS = doc("## R1 {#r1}\n\nk: 7a\nitem: piped | cell\n\n"
                 "## R2 {#r2}\n\nk: a7\nitem: second\n\n"
                 "## R3 {#r3}\n\nk: B2\nitem: third\n\n"
                 "## R4 {#r4}\n\nk: b10\nitem: fourth\n\n"
                 "## R5 {#r5}\n\nitem: no key\n", doc_id="r", title="R")
C1_VIEWS = {
    "asc": ('from=r.md cols=@ref,@anchor,@title,k,item head="ref,anchor,title,key,item" sort=k',
            "| ref | anchor | title | key | item |\n|---|---|---|---|---|\n"
            "| [[r#r1]] | r1 | R1 | 7a | piped \\| cell |\n"
            "| [[r#r2]] | r2 | R2 | a7 | second |\n"
            "| [[r#r3]] | r3 | R3 | B2 | third |\n"
            "| [[r#r4]] | r4 | R4 | b10 | fourth |\n"
            "| [[r#r5]] | r5 | R5 |  | no key |\n"),
    "desc": ("from=r.md cols=@anchor,k sort=-k",
             "| @anchor | k |\n|---|---|\n| r4 | b10 |\n| r3 | B2 |\n| r2 | a7 |\n| r1 | 7a |\n"
             "| r5 |  |\n"),
    "where": ("from=r.md cols=@anchor,k where=k;k!=a7",
              "| @anchor | k |\n|---|---|\n| r1 | 7a |\n| r3 | B2 |\n| r4 | b10 |\n"),
}


def marker(params: str) -> str:
    return f"<!-- gmd:view {params} -->\n"


END = "<!-- gmd:view-end -->\n"


def view_doc(views: dict, *, fresh: "set | None" = None, version: str = "0.2",
             doc_id: str = "v") -> str:
    """A doc with one section per view; a view in `fresh` holds its rendered region already."""
    body = ""
    for name, (params, table) in views.items():
        region = f"\n{table}\n" if fresh and name in fresh else ""
        body += f"## {name.title()} {{#{name}}}\n\n{marker(params)}{region}{END}\n"
    return doc(body, doc_id=doc_id, title="V", version=version)


def test_view_render_writes_the_record_table(tmp_path):
    """C1 (D5): exact region bytes for `@ref`/`@anchor`/`@title`, `head`, `where`, natural and
    `-` sort (`7a` before `a7`, `B2` before `b10`), a missing value last both ways, `|` escaped
    (mutants 11, 12, 30); a second render is a no-op."""
    d = repo_dir(tmp_path)
    put(d / "r.md", C1_RECORDS)
    v = put(d / "v.md", view_doc(C1_VIEWS))
    r = gmd("view", "render", v)
    assert r.returncode == 0, out(r)
    want = view_doc(C1_VIEWS, fresh=set(C1_VIEWS))
    assert v.read_text() == want, "".join(difflib.unified_diff(
        want.splitlines(True), v.read_text().splitlines(True)))
    s0 = snap(v)
    r = gmd("view", "render", v)
    assert r.returncode == 0 and "rendered" not in r.stdout and snap(v) == s0, out(r)


C2_RECORDS = doc("## A {#a}\n\nk: 1\n\n## B {#b}\n\nk: 2\n", doc_id="r", title="R")
C2_TABLE = "| @anchor | k |\n|---|---|\n| a | 1 |\n| b | 2 |\n"
C2_FRESH = view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)}, fresh={"v"})


def _c2(case: str, d: Path) -> Path:
    """The tree of one C2 case; returns the view doc to lint."""
    put(d / "r.md", C2_RECORDS)
    v = d / "v.md"
    one = lambda params: view_doc({"v": (params, C2_TABLE)})  # noqa: E731
    if case == "record-edited":
        put(v, C2_FRESH)
        put(d / "r.md", C2_RECORDS.replace("k: 1", "k: 9"))
    elif case == "hand-edit":
        put(v, C2_FRESH.replace("| a | 1 |", "| a | X |"))
    elif case == "unclosed":
        put(v, doc(f"## V {{#v}}\n\n{marker('from=r.md cols=@anchor,k')}\nText.\n", doc_id="v"))
    elif case == "unknown-param":
        put(v, one("from=r.md cols=@anchor,k bogus=1"))
    elif case == "head-cols-length":
        put(v, one('from=r.md cols=@anchor,k head="x"'))
    elif case == "missing-source":
        put(v, one("from=nosuch.md cols=@anchor,k"))
    elif case == "source-outside":
        put(d.parent / "outside.md", C2_RECORDS.replace("id: r", "id: o"))
        put(v, one("from=../outside.md cols=@anchor,k"))
    elif case == "symlink-out":
        put(d.parent / "outside.md", C2_RECORDS.replace("id: r", "id: o"))
        (d / "link.md").symlink_to(d.parent / "outside.md")
        put(v, one("from=link.md cols=@anchor,k"))
    elif case == "no-record":
        put(d / "e.md", doc("## A {#a}\n\nProse only.\n", doc_id="e"))
        put(v, one("from=e.md cols=@anchor,k"))
    elif case == "two-views":
        put(v, doc(f"## V {{#v}}\n\n{marker('from=r.md cols=@anchor')}{END}\n"
                   f"{marker('from=r.md cols=k')}{END}", doc_id="v"))
    elif case == "unanchored-heading":
        put(v, doc(f"## V\n\n{marker('from=r.md cols=@anchor')}{END}", doc_id="v"))
    elif case == "before-first-heading":
        put(v, f'---\ngmd: "0.2"\nid: v\ntitle: "V"\ntags: [t]\n---\n\n'
               f"{marker('from=r.md cols=@anchor')}{END}\n# V {{#root}}\n\nBody.\n")
    else:
        raise AssertionError(case)
    return v


C2_CASES = {
    "record-edited": "stale-view", "hand-edit": "stale-view", "unclosed": "view-unclosed",
    "unknown-param": "view-bad-param", "head-cols-length": "view-bad-param",
    "missing-source": "view-source-missing", "source-outside": "view-source-outside",
    "symlink-out": "view-source-outside", "no-record": "view-empty-source",
    "two-views": "view-duplicate", "unanchored-heading": "view-no-anchor",
    "before-first-heading": "view-no-anchor",
}


@pytest.mark.parametrize("case", sorted(C2_CASES))
def test_lint_reports_view_faults(tmp_path, case):
    """C2 (D5 `What lint checks`): each view fault is its error code, exit 1 without `--strict`
    (mutant 10: an empty source renders an empty table)."""
    d = repo_dir(tmp_path / "repo")
    v = _c2(case, d)
    r = lint(v)
    code = C2_CASES[case]
    assert r.returncode == 1 and code in codes(out(r)), f"want [{code}]:\n{out(r)}"


OPEN_KEYS = ["rid", "report", "level", "question", "prior", "reach", "class", "finding",
             "consequence", "owner", "opened"]


@pytest.mark.repo_guard("code", "process")
def test_a_view_of_the_open_findings_reads_as_the_table(tmp_path):
    """C3 (D5, `#downstream`), real input: today's OPEN.md rows as 0.2 records, and a view with
    `head=` equal to today's header, give the same `(id, level)` pairs through
    `checks._table_rows` as the current file."""
    from refmatrix.checks import _table_rows
    text = (REPO / "workflow" / "bullshit" / "OPEN.md").read_text()
    rows = _table_rows(text, "level")
    assert rows, "fixture: OPEN.md has no table with a `level` column"
    header = list(rows[0].keys())
    assert len(header) == len(OPEN_KEYS), header
    body = ""
    for i, row in enumerate(rows):
        body += f"## Finding {i} {{#f{i}}}\n\n"
        for key, h in zip(OPEN_KEYS, header):
            val = row[h].replace("\\|", "|").strip()
            if val:
                body += f"{key}: {val}\n"
        body += "\n"
    d = repo_dir(tmp_path)
    put(d / "recs.md", doc(body, doc_id="recs", title="Recs"))
    params = 'from=recs.md cols=' + ",".join(OPEN_KEYS) + ' head="' + ",".join(header) + '"'
    v = put(d / "v.md", doc(f"## Open {{#open}}\n\n{marker(params)}{END}", doc_id="v"))
    r = gmd("view", "show", v)
    assert r.returncode == 0, out(r)
    pairs = lambda t: [(x["id"], x["level"]) for x in _table_rows(t, "level")]  # noqa: E731
    assert pairs(r.stdout) == pairs(text), (pairs(r.stdout)[:5], pairs(text)[:5])


C4_RECORDS = doc("## X1 {#x1}\n\norder: 2\n\n## Twenty-nine {#29b}\n\norder: 1\n\n"
                 "## Seven {#7a}\n\norder: 1\n\n## No order {#nn}\n\nitem: z\n",
                 doc_id="r", title="R")


def _region(shown: str, params: str) -> str:
    start = shown.index(marker(params)) + len(marker(params))
    return shown[start:shown.index(END, start)]


def test_view_sort_takes_order_then_anchor(tmp_path):
    """C4 (`#amend-sort`): `sort=order,@anchor` orders by `order`, a tie by natural anchor (`7a`
    before `29b`), the record with no `order` last; `sort=@title` sorts; a pseudo-key in `where`
    is `view-bad-param` (mutant 13)."""
    d = repo_dir(tmp_path)
    put(d / "r.md", C4_RECORDS)
    p1, p2 = "from=r.md cols=@anchor sort=order,@anchor", "from=r.md cols=@title sort=@title"
    v = put(d / "v.md", view_doc({"a": (p1, ""), "b": (p2, "")}))
    r = gmd("view", "show", v)
    assert r.returncode == 0, out(r)
    assert _region(r.stdout, p1) == "\n| @anchor |\n|---|\n| 7a |\n| 29b |\n| x1 |\n| nn |\n\n", \
        _region(r.stdout, p1)
    assert _region(r.stdout, p2) == ("\n| @title |\n|---|\n| No order |\n| Seven |\n"
                                     "| Twenty-nine |\n| X1 |\n\n"), _region(r.stdout, p2)
    bad = put(d / "bad.md", view_doc({"c": ("from=r.md cols=@anchor where=@anchor", "")},
                                     doc_id="bad"))
    lr = lint(bad)
    assert lr.returncode == 1 and "view-bad-param" in codes(out(lr)), out(lr)


def _view_records(path: Path) -> list:
    """`view_records(path)`: a list in document order of `{"params": {...}, "records": [...]}`,
    one per view (the lead's A2, `#red-settled`); returned as (params, records) pairs here."""
    views = load_lint().view_records(path)
    assert isinstance(views, list) and all(
        isinstance(v, dict) and isinstance(v.get("params"), dict)
        and isinstance(v.get("records"), list) for v in views), views
    return [(v["params"], v["records"]) for v in views]


def test_view_records_are_what_the_render_shows(tmp_path):
    """C5 (`#amend-api`): `lint.py` loaded by path; `view_records` gives each view's records in
    its rendered row order, with `@path` and `@line`; `view_sources` lists the directory's files;
    a record outside both `where`s is in neither (mutant 14)."""
    d = repo_dir(tmp_path)
    a = put(d / "recs" / "a.md", doc("## A1 {#a1}\n\nstate: open\norder: 2\n\n"
                                     "## A2 {#a2}\n\nstate: closed\norder: 1\n", doc_id="ra"))
    b = put(d / "recs" / "b.md", doc("## B1 {#b1}\n\nstate: open\norder: 1\n\n"
                                     "## B2 {#b2}\n\nstate: parked\norder: 0\n", doc_id="rb"))
    p1 = "from=recs/ cols=@anchor,state where=state=open sort=order"
    p2 = "from=recs/ cols=@anchor,state where=state=closed sort=order"
    v = put(d / "v.md", view_doc({"open": (p1, ""), "closed": (p2, "")}))
    shown = gmd("view", "show", v)
    assert shown.returncode == 0, out(shown)
    views = _view_records(v)
    assert len(views) == 2, views
    for (params, records), p in zip(views, (p1, p2)):
        rows = [ln.split(" | ")[0].lstrip("| ").strip() for ln in
                _region(shown.stdout, p).strip().splitlines()[2:]]
        assert [rec["@anchor"] for rec in records] == rows, (records, rows)
        for rec in records:
            src = a if rec["@anchor"].startswith("a") else b
            assert Path(rec["@path"]).resolve() == src.resolve(), rec
            assert src.read_text().splitlines()[int(rec["@line"]) - 1].endswith(
                f"{{#{rec['@anchor']}}}"), rec
    assert [r["@anchor"] for r in views[0][1]] == ["b1", "a1"]
    assert all(r["@anchor"] != "b2" for _p, recs in views for r in recs)
    srcs = [Path(p).resolve() for p in load_lint().view_sources(v)]
    assert srcs[:2] == [a.resolve(), b.resolve()], srcs


def test_view_render_renders_only_the_stale_views_under_a_dir(tmp_path):
    """C6 (`#amend-render`): under a directory the stale view is written and named; the fresh
    doc's bytes and mtime are unchanged (mutant 15); a second run prints nothing, exit 0;
    `--dry-run` names the stale view and writes nothing.

    The spec's "a doc whose file changes between the read and the write" case is dropped (the
    lead's A2, `#red-settled`): `view render` builds from the current file under the lock and runs
    `section set`'s step 7 re-read, which B5 tests; D4 names the lockless window as open."""
    d = repo_dir(tmp_path / "tree")
    put(d / "r.md", C2_RECORDS)
    put(d / "sub" / "r.md", C2_RECORDS.replace("id: r", "id: rs"))
    stale = put(d / "s.md", view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)},
                                     doc_id="s"))
    stale2 = put(d / "sub" / "c.md", view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)},
                                              doc_id="c"))
    fresh = put(d / "f.md", view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)},
                                     fresh={"v"}, doc_id="fr"))
    s0, c0, f0 = snap(stale), snap(stale2), snap(fresh)
    r = gmd("view", "render", d, "--dry-run")
    assert r.returncode == 0 and "s.md#v" in r.stdout and "c.md#v" in r.stdout, out(r)
    assert "f.md" not in r.stdout, out(r)
    assert (snap(stale), snap(stale2), snap(fresh)) == (s0, c0, f0), "the dry run wrote"
    r = gmd("view", "render", d)
    assert r.returncode == 0, out(r)
    assert "rendered" in r.stdout and "s.md#v" in r.stdout and "c.md#v" in r.stdout, out(r)
    assert "f.md" not in r.stdout, out(r)
    for f, i in ((stale, "s"), (stale2, "c")):
        assert f.read_text() == view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)},
                                         fresh={"v"}, doc_id=i), f.read_text()
    assert snap(fresh) == f0, "a fresh view's file was rewritten"
    r = gmd("view", "render", d)
    assert r.returncode == 0 and r.stdout.strip() == "", out(r)


def test_view_show_prints_the_rendered_doc(tmp_path):
    """C7 (D5 `#d5-view-show`): stdout is the doc with the stale region rendered, file bytes and
    mtime unchanged; a `view-bad-param` view keeps its region, with a stderr line and exit 1; a
    0.1 doc with a marker prints unchanged with `needs-0.2`, exit 1; a doc with no view prints
    unchanged, exit 0."""
    d = repo_dir(tmp_path)
    put(d / "r.md", C2_RECORDS)
    views = {"stale": ("from=r.md cols=@anchor,k", C2_TABLE),
             "fresh": ("from=r.md cols=k", "| k |\n|---|\n| 1 |\n| 2 |\n")}
    v = put(d / "v.md", view_doc(views, fresh={"fresh"}))
    s0 = snap(v)
    r = gmd("view", "show", v)
    assert r.returncode == 0 and r.stdout == view_doc(views, fresh={"stale", "fresh"}), out(r)
    assert snap(v) == s0
    bad = put(d / "bad.md", view_doc({"b": ("from=r.md cols=@anchor bogus=1", "")},
                                     doc_id="bad"))
    r = gmd("view", "show", bad)
    assert r.returncode == 1 and r.stdout == bad.read_text(), out(r)
    assert "view-bad-param" in r.stderr and "#b" in r.stderr, r.stderr
    old = put(d / "old.md", view_doc({"o": ("from=r.md cols=@anchor", "")}, version="0.1",
                                     doc_id="old"))
    r = gmd("view", "show", old)
    assert r.returncode == 1 and r.stdout == old.read_text() and "needs-0.2" in r.stderr, out(r)
    plain = put(d / "plain.md", doc("## P {#p}\n\nNo view.\n", doc_id="plain"))
    r = gmd("view", "show", plain)
    assert r.returncode == 0 and r.stdout == plain.read_text(), out(r)


def test_view_render_refuses_what_it_cannot_render(tmp_path):
    """C8 (D4 `#d4-render-refusals`): in one doc with a fresh, a stale and a `view-bad-param`
    view the stale one is written; a 0.1 doc's marker and a missing source are refused; each
    refusal is a named line; exit 1; the other views and docs are still rendered (mutant 31)."""
    d = repo_dir(tmp_path)
    put(d / "r.md", C2_RECORDS)
    views = {"fresh": ("from=r.md cols=k", "| k |\n|---|\n| 1 |\n| 2 |\n"),
             "stale": ("from=r.md cols=@anchor,k", C2_TABLE),
             "bad": ("from=r.md cols=@anchor bogus=1", "")}
    d1 = put(d / "d1.md", view_doc(views, fresh={"fresh"}, doc_id="d1"))
    d0 = put(d / "d0.md", view_doc({"o": ("from=r.md cols=@anchor", "")}, version="0.1",
                                   doc_id="d0"))
    dm = put(d / "dm.md", view_doc({"m": ("from=nosuch.md cols=@anchor", "")}, doc_id="dm"))
    d2 = put(d / "d2.md", view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)}, doc_id="d2"))
    b0, bm = d0.read_bytes(), dm.read_bytes()
    r = gmd("view", "render", d)
    o = out(r)
    assert r.returncode == 1, o
    assert d1.read_text() == view_doc(views, fresh={"fresh", "stale"}, doc_id="d1"), d1.read_text()
    assert d2.read_text() == view_doc({"v": ("from=r.md cols=@anchor,k", C2_TABLE)},
                                      fresh={"v"}, doc_id="d2")
    assert d0.read_bytes() == b0 and dm.read_bytes() == bm
    for named, code in (("d1.md#bad", "view-bad-param"), ("d0.md", "needs-0.2"),
                        ("dm.md", "view-source-missing")):
        assert [ln for ln in o.splitlines() if named in ln and code in ln], \
            f"no line naming {named} and {code}:\n{o}"


C9_RECORDS = doc("## A {#a}\n\norder: 1\n\n"
                 "## B {#b}\n\norder: 2\n"
                 'rel: ships-in -> [[pop/releases/0.94.0]] {items="bug-585, 34.1"}\n\n'
                 "## C {#c}\n\norder: 3\n"
                 "rel: ships-in -> [[pop/releases/0.94.0]] {items=G25}\n"
                 "rel: ships-in -> [[pop/releases/0.93.0]]\n", doc_id="r", title="R")
C9_VIEWS = {
    "cols": ("from=r.md cols=@anchor,rel:ships-in,rel:ships-in.items sort=order",
             "| @anchor | rel:ships-in | rel:ships-in.items |\n|---|---|---|\n"
             "| a |  |  |\n"
             "| b | [[pop/releases/0.94.0]] (items=bug-585, 34.1) | bug-585, 34.1 |\n"
             "| c | [[pop/releases/0.94.0]] (items=G25), [[pop/releases/0.93.0]] | G25 |\n"),
    "has": ("from=r.md cols=@anchor where=rel:ships-in sort=order",
            "| @anchor |\n|---|\n| b |\n| c |\n"),
    "hasnot": ("from=r.md cols=@anchor where=!rel:ships-in sort=order",
               "| @anchor |\n|---|\n| a |\n"),
    "to": ("from=r.md cols=@anchor where=rel:ships-in=pop/releases/0.93.0",
           "| @anchor |\n|---|\n| c |\n"),
}


def test_view_renders_edge_columns(tmp_path):
    """C9 (D5 `#d5-edge-cols`): exact edge cells, joined by `, ` in document order (mutant 42),
    empty for none; the edge conditions select as named; `sort=rel:…` is `view-bad-param`; each
    record's `@edges` lists verb, target, attributes and line."""
    d = repo_dir(tmp_path)
    put(d / ".gmd" / "config.yml", "extra_verbs: [ships-in]\n")
    rec = put(d / "r.md", C9_RECORDS)
    v = put(d / "v.md", view_doc(C9_VIEWS))
    r = gmd("view", "show", v)
    assert r.returncode == 0, out(r)
    for name, (params, table) in C9_VIEWS.items():
        assert _region(r.stdout, params) == f"\n{table}\n", (name, _region(r.stdout, params))
    bad = put(d / "bad.md", view_doc({"s": ("from=r.md cols=@anchor sort=rel:ships-in", "")},
                                     doc_id="bad"))
    lr = lint(bad)
    assert lr.returncode == 1 and "view-bad-param" in codes(out(lr)), out(lr)
    lines = rec.read_text().splitlines()
    (_p, records), = [vw for vw in _view_records(v) if "rel:ships-in.items" in str(vw[0])]
    c = next(x for x in records if x["@anchor"] == "c")
    edges = c["@edges"]
    assert [e["verb"] for e in edges] == ["ships-in", "ships-in"], edges
    assert [e["target"].strip("[]") for e in edges] == ["pop/releases/0.94.0",
                                                         "pop/releases/0.93.0"], edges
    assert [e["attrs"] for e in edges] == [{"items": "G25"}, {}], edges
    assert [lines[int(e["line"]) - 1] for e in edges] == [
        "rel: ships-in -> [[pop/releases/0.94.0]] {items=G25}",
        "rel: ships-in -> [[pop/releases/0.93.0]]"], edges


# =============================================================================================
# G1: the 0.1 corpus reads unchanged
# =============================================================================================

LINT_SCOPE = ["CLAUDE.md", "docs", "workflow", "eval", ".claude/PROJECT_PROFILE.md"]
_G1_ID_RE = re.compile(r"\{#([a-z0-9][a-z0-9._/-]*)([^}]*)\}")
_G1_ATTR_RE = re.compile(r'([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)')
_G1_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
D2_D5_CODES = {"attr-block-run-on", "duplicate-attr", "attr-conflict", "reserved-attr",
               "anchor-on-attr", "attr-no-anchor", "bad-edge-attrs", "duplicate-edge-attr",
               "duplicate-edge", "bad-edge-weight", "dangling-commit", "bad-commit-ref",
               "commit-unchecked", "schema-attr", "schema-edge", "stale-view", "view-unclosed",
               "view-bad-param", "view-source-missing", "view-source-outside",
               "view-empty-source", "view-duplicate", "view-no-anchor", "unknown-gmd-version"}
G1_PLANTED = doc("## X {#x kind=store}\n\nstate: open\nnext: merge\n\nProse.\n\n"
                 "## Y {#y}\n\nnote: see below\nrel: related-to -> [[#x]] {row=L1}\n",
                 version="0.1", doc_id="planted")


def _inline_attrs(path: Path, node) -> dict:
    line = path.read_text(encoding="utf-8").splitlines()[node.line - 1]
    scan = _G1_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)
    for m in _G1_ID_RE.finditer(scan):
        if m.group(1) == node.id:
            return {k: v.strip().strip('"') for k, v in _G1_ATTR_RE.findall(m.group(2))
                    if not (k == "alias" and v.startswith("["))}
    return {}


@pytest.mark.repo_guard("code", "process")
def test_0_1_corpus_reads_unchanged(tmp_path):
    """G1 (`#mutants`): over the real scope of `scripts/lint-gmd.sh`, no 0.1 node has a block
    attribute (its attributes equal its inline list), no 0.1 doc gets a D2 or D5 code, and a
    planted 0.1 doc with an attribute-shaped block lints exactly as the 0.1 linter
    (`a541248:lint.py` upstream) lints it. Passes at base; it kills mutants 1, 38, 46."""
    from refmatrix.ingest_gmd import parse_gmd
    planted = put(repo_dir(tmp_path / "p") / "planted.md", G1_PLANTED)
    files = [planted]
    for s in LINT_SCOPE:
        p = REPO / s
        files += [p] if p.is_file() else sorted(p.rglob("*.md"))
    drift, checked = [], 0
    for f in files:
        head = f.read_text(encoding="utf-8", errors="replace")[:4000]
        if not re.search(r'^gmd: "0\.1"\s*$', head, re.M):
            continue
        for n in parse_gmd(f, lenient=True).nodes:
            if n.id == "__root__":
                continue
            checked += 1
            want = _inline_attrs(f, n)
            if dict(n.attrs) != want:
                drift.append(f"{f.relative_to(REPO) if REPO in f.parents else f}#{n.id}: "
                             f"{dict(n.attrs)} != inline {want}")
    assert checked > 1000, f"read only {checked} 0.1 nodes"
    assert not drift, ("0.1 nodes with attributes beyond their inline list:\n"
                       + "\n".join(drift[:20]))
    r = lint(*LINT_SCOPE, cwd=REPO)
    hit = [i for i in issues(out(r)) if i["code"] in D2_D5_CODES]
    v01 = [i for i in hit if re.search(r'^gmd: "0\.1"', (REPO / i["path"]).read_text()
                                       if (REPO / i["path"]).is_file() else "", re.M)]
    assert not v01, "0.1 docs given a 0.2 code:\n" + "\n".join(
        f"{i['path']}:{i['line']} [{i['code']}]" for i in v01[:20])
    now, then = lint(planted), lint(planted, lint_path=base_lint(tmp_path))
    assert (now.returncode, now.stdout) == (then.returncode, then.stdout), (
        f"the planted 0.1 doc lints differently:\nnow:\n{out(now)}\n0.1 linter:\n{out(then)}")


# =============================================================================================
# 35.0's fix round, bsd-350 B1: every counter `IngestStats.report()` prints reaches every route
# =============================================================================================
#
# WHY (bsd-350 `#b1`, BULLSHIT, 2026-12-08). `commit_unresolved` was counted, and only
# `report()` printed it, which only `rmx ingest-gmd` renders: `rmx sync` (the watcher's route,
# `_sync_paths`), `rmx ingest` (`_ingest_markdown_gmd`) and `as_dict()` never carried it. That
# is bug-258's mechanism on the same two routes, recurring. So the test covers the class, not
# the one counter: the counter list is DERIVED from `report()` itself (a field whose value
# changes what `report()` prints), each counter is planted on a real input, and its count must
# reach `rmx sync`'s output, `rmx ingest`'s output and `as_dict()`. A counter added later
# without a route fails here ("no plant or exemption"). The expected text is `report()`'s own
# line for that counter, so every route says it in the bridge's words. Whitespace is collapsed
# before matching, so a console's line wrap is not a difference.

import dataclasses  # noqa: E402

_MEMORY_ONLY = ("only the memory bridge's walk (`as_memory=True`, `rmx ingest-gmd --as-memory`) "
                "produces it; `rmx sync` and `rmx ingest` never pass `as_memory`")
ROUTE_EXEMPT = {
    "skipped_unchanged": _MEMORY_ONLY, "moved": _MEMORY_ONLY, "stale_before": _MEMORY_ONLY,
    "moved_legacy": _MEMORY_ONLY, "duplicate_ids": _MEMORY_ONLY,
    "mtype_normalised": _MEMORY_ONLY, "marker_errors": _MEMORY_ONLY,
    "skipped_index": _MEMORY_ONLY,
    "forced": "nothing sets it yet (its field comment: 26.5 AC-5 has not landed)",
    "doc_drop_failed": "a store failure while dropping a doc; no file input produces it",
    "pending_dropped": ("purge and the removal step delete a source's pending rows with it, so "
                        "no route input leaves a pending row without its source"),
}
_LENIENT = ("`rmx ingest`'s GMD pass is lenient: it parses every markdown file it is given, so "
            "nothing is skipped as non-GMD")

_SYNC_PRECHECK = ("`rmx sync` refuses an unparseable frontmatter in its pre-check, before the "
                  "GMD pass (task 31.1 `#r2-sync-order`), so the pass never counts it there")
_X_MD = ('---\ngmd: "0.1"\nid: {id}\ntitle: "{id}"\ntags: [project]\nmetadata:\n'
         '  type: feedback\n---\n# {id} {{#root}}\n\n{body}\n\n'
         '## First {{#one}}\n\nalpha\n\n## Second {{#two}}\n\nbeta\n')
PLANTS = {
    "basic": [{"docs/a.md": doc("## X {#x}\n\nrel: depends-on -> [[#y]]\n"
                                "rel: depends-on -> [[missing-doc]]\n\nSee [[#y]] and [[bdoc]].\n"
                                "\n## Y {#y}\n\nY.\n", doc_id="adoc", version="0.1"),
               "docs/bdoc.md": doc("B.\n", doc_id="bdoc", version="0.1")}],
    "linkage": [{"docs/seed.md": doc("## S {#s}\n\nrel: depends-on -> [[#t]]\n\n## T {#t}\n\nT.\n",
                                     doc_id="seed", version="0.1")},
                {"docs/l.md": doc("## X {#x}\n\nrel: zz-relates -> [[#y]]\n\n## Y {#y}\n\nY.\n",
                                  doc_id="ldoc", version="0.1")}],
    "pending": [{"docs/p.md": doc("## X {#x}\n\nrel: depends-on -> [[missing-doc]]\n",
                                  doc_id="pdoc", version="0.1")},
                {"docs/missing-doc.md": doc("M.\n", doc_id="missing-doc", version="0.1")}],
    "removed": [{"docs/r.md": doc("## One {#one}\n\nrel: depends-on -> [[#two]]\n\n"
                                  "## Two {#two}\n\nTwo.\n", doc_id="rdoc", version="0.1")},
                {"docs/r.md": doc("## One {#one}\n\nOne, without two.\n", doc_id="rdoc",
                                  version="0.1")}],
    # links_cleared counts only the links a re-derive removes from KEPT rows (33.1 `d10a0079`):
    # the `rel:` line goes, both anchors stay.
    "rel-dropped": [{"docs/k.md": doc("## One {#one}\n\nrel: depends-on -> [[#two]]\n\n"
                                      "## Two {#two}\n\nTwo.\n", doc_id="kdoc", version="0.1")},
                    {"docs/k.md": doc("## One {#one}\n\nOne, its rel: line dropped.\n\n"
                                      "## Two {#two}\n\nTwo.\n", doc_id="kdoc", version="0.1")}],
    "commit": [{"docs/c.md": doc("## X {#x}\n\nFixed by [[commit:0123abcd]].\n", doc_id="cdoc")}],
    "unparseable": [{"docs/u.md": '---\ngmd: "0.1"\nid: [a, b]\ntitle: "u"\ntags: [t]\n---\n\n'
                                  "# U {#root}\n\nU.\n"}],
    "ownership": "special",  # a memory x with unreadable metadata, see _plant_ownership
    # fix-667's counters (bug-734): one prose wikilink that resolves (`[[wb#q-r]]`, a node edge)
    # to a bare anchor no other producer links, so its concept `q_r` is marked noise...
    "wikilink": [{"docs/wb.md": doc("## Other {#q-r}\n\nanother section\n", doc_id="wb",
                                    version="0.1"),
                  "docs/wa.md": doc("## Uses {#uses}\n\nsee [[wb#q-r]].\n", doc_id="wa",
                                    version="0.1")}],
    # ...then a body term names `q_r`, another producer, so the next ingest unmarks it.
    "noise-unmark": [{"docs/wb.md": doc("## Other {#q-r}\n\nanother section\n", doc_id="wb",
                                        version="0.1"),
                      "docs/wa.md": doc("## Uses {#uses}\n\nsee [[wb#q-r]].\n", doc_id="wa",
                                        version="0.1")},
                     {"docs/wc.md": doc("prose that says q_r\n", doc_id="wc", version="0.1")}],
}
# counter -> (plant, expected count or None for "at least 1", or the printed value), or a dict
# of route -> that or an exemption reason.
ROUTE_PLANTS = {
    "docs": ("basic", 2), "nodes": ("basic", None), "rels": ("basic", 1),
    "mentions": ("basic", None), "unresolved": ("basic", None), "pending_recorded": ("basic", 1),
    "denotes_added": ("basic", None),
    "linkage_types_added": ("linkage", {"zz-relates"}),
    "pending_resolved": ("pending", 1),
    "anchors_removed": ("removed", 1),
    # The lead's A5 ruling: on the background route the names list's count IS anchors_removed,
    # which the sync.log line already carries as `anchors_removed=<n>`; no second token.
    "anchors_removed_names": {"sync": ("removed", ["rdoc#two"]),
                              "ingest": ("removed", ["rdoc#two"]),
                              "background": "its count is anchors_removed's, already a sync.log "
                                            "token (`anchors_removed=<n>`; the lead, A5)"},
    "links_cleared": ("rel-dropped", None),
    "commit_unresolved": ("commit", 1),
    "skipped_unparseable": {"sync": _SYNC_PRECHECK, "ingest": ("unparseable", 1),
                            "background": _SYNC_PRECHECK},
    "memory_ownership_refused": ("ownership", 1),
    # since `d69e0976` (331b B2) `rmx sync` runs ingest's lenient GMD pass too
    "skipped_non_gmd": {"sync": _LENIENT, "ingest": _LENIENT, "background": _LENIENT},
    "wikilink_edges": ("wikilink", 1),
    "anchor_noise_marked": ("wikilink", 1),
    "anchor_noise_unmarked": ("noise-unmark", 1),
}
# `background` (bsd-350 pass 2, the lead's A5 ruling): the daemon's watch flush and async flush
# call `sync_files` with no terminal, so their surface is the `sync.log` line `_sync_paths`
# writes; each nonzero counter is a ` <name>=<n>` token there (n = the count, a list's length).
ROUTES = ("sync", "ingest", "background")


def _sample(ann: str, n: int, tag: str):
    """`n` values of a field annotated `ann` (the dataclass field's type string), named by
    `tag`; an annotation with no sample fails the derivation, naming the field."""
    return {
        "int": lambda: n,
        "set[str]": lambda: {f"{tag}{i}" for i in range(n)},
        "list[str]": lambda: [f"{tag}{i}" for i in range(n)],
        "list[Path]": lambda: [Path(f"{tag}{i}.md") for i in range(n)],
        "list[tuple[Path, int, str]]": lambda: [(Path(f"{tag}{i}.md"), i, f"{tag}{i}")
                                                for i in range(n)],
        "list[tuple[Path, str]]": lambda: [(Path(f"{tag}{i}.md"), f"{tag}{i}") for i in range(n)],
        "list[tuple[str, list[Path]]]": lambda: [(f"{tag}{i}", [Path("p.md"), Path("q.md")])
                                                 for i in range(n)],
        "list[tuple[str, str, str]]": lambda: [(f"{tag}{i}", "a", "b") for i in range(n)],
        "list[list[str]]": lambda: [[f"{tag}{i}.md", f"{tag}{i}"] for i in range(n)],
    }[ann]()


def _zero(ann: str):
    return 0 if ann == "int" else (set() if ann.startswith("set") else [])


def _full(cls, **over):
    """Every field of `cls` set (distinct small counts), then `over`."""
    kw = {}
    for i, f in enumerate(dataclasses.fields(cls)):
        kw[f.name] = over[f.name] if f.name in over else _sample(str(f.type), 3 + i, "s")
    return cls(**kw)


def report_counters(cls) -> "tuple[list[str], list[str]]":
    """(the fields whose value changes what `cls.report()` prints, the fields with no sample)."""
    counters, unknown = [], []
    for f in dataclasses.fields(cls):
        try:
            base = _full(cls).report()
            zeroed = _full(cls, **{f.name: _zero(str(f.type))}).report()
        except KeyError:
            unknown.append(f"{f.name}: {f.type}")
            continue
        if base != zeroed:
            counters.append(f.name)
    return counters, unknown


def _norm(text: str) -> str:
    return " ".join(text.split())


def counter_pattern(cls, name: str, value) -> "tuple[re.Pattern, str]":
    """The regex of `report()`'s line for counter `name` printed with `value`: the runs that
    change when only this counter changes are its own (a digit run is captured), the other
    digit runs are any number."""
    ann = str({f.name: f.type for f in dataclasses.fields(cls)}[name])
    n = len(value) if isinstance(value, (list, set)) else int(value)
    if ann != "int" and not isinstance(value, (list, set)):
        value = _sample(ann, n, "a")  # a count for a list field: n entries
    bump = _sample(ann, n + 1, "b")
    a = [_norm(x) for x in _full(cls, **{name: value}).report().splitlines()]
    b = [_norm(x) for x in _full(cls, **{name: bump}).report().splitlines()]
    i = next(k for k in range(len(a)) if k >= len(b) or a[k] != b[k])
    ra = re.findall(r"\d+|\D+", a[i])
    rb = re.findall(r"\d+|\D+", b[i]) if i < len(b) else []
    same_shape = len(ra) == len(rb)
    parts, last = [], -1
    for k, x in enumerate(ra):
        own = not same_shape or rb[k] != x
        if x.isdigit():
            parts.append(r"(\d+)" if own else r"\d+")
        else:
            parts.append(re.escape(x))
        if own:
            last = k
    assert last >= 0, f"no part of report()'s line {a[i]!r} is {name}'s"
    tail = ""
    if last + 1 < len(ra) and not ra[last + 1].isdigit():
        tail = re.escape(ra[last + 1][:15])
    return re.compile("".join(parts[:last + 1]) + tail), a[i]


def _count(v) -> int:
    return len(v) if isinstance(v, (list, set, tuple, dict)) else int(v)


def _route(route: str, proj: Path, files: "list[Path]") -> str:
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod
    if route == "background":
        return _route_background(proj, files)
    if route == "sync":
        args = ["sync", "--project-root", str(proj), "--semantic"]
        for p in files:
            args += ["-f", str(p.resolve())]
    else:
        args = ["ingest", str(proj)]
    r = CliRunner().invoke(cli_mod.main, args)
    return f"[exit {r.exit_code}]\n{r.output}" + (f"\n{r.exception!r}" if r.exception and not
                                                 isinstance(r.exception, SystemExit) else "")


def _route_background(proj: Path, files: "list[Path]") -> str:
    """The background flushes' route: `sync_files`, the call `_sync_watch_batch` and the async
    flush's `flush_queue` make, with `rmx sync`'s `--semantic` so the plant does what it does on
    the sync route. Its only surface is the store's `sync.log`: returns the lines this call
    appended."""
    from refmatrix.store import Store
    from refmatrix.sync import sync_files
    root = proj / ".refmatrix"
    log = root / "sync.log"
    n0 = len(log.read_text().splitlines()) if log.exists() else 0
    s = Store(root)
    s.init()
    try:
        sync_files(s, [str(p.resolve()) for p in files], project_root=proj, semantic=True)
    finally:
        s.close()
    return "\n".join(log.read_text().splitlines()[n0:] if log.exists() else [])


def sync_log_count(lines: str, name: str) -> "int | None":
    """The `<n>` of the ` <name>=<n>` token on the sync.log line(s); None when no line has it."""
    m = re.search(rf"(?:^|\s){re.escape(name)}=(\d+)(?=\s|$)", lines, re.M)
    return int(m.group(1)) if m else None


def _plant(plant: str, route: str, proj: Path, root: Path) -> str:
    """Run plant `plant`'s steps through `route` on a fresh project; the last step's output."""
    if plant == "ownership":
        return _plant_ownership(route, proj, root)
    o = ""
    for step in PLANTS[plant]:
        files = [put(proj / rel, text) for rel, text in step.items()]
        o = _route(route, proj, files)
    return o


def _plant_ownership(route: str, proj: Path, root: Path) -> str:
    """test_sync_fails_loudly's real trigger: a project doc reuses memory x's id; x's metadata is
    unreadable; the doc's edit removes `## Second`, so the removal step must ask whether memory x
    owns `x#two` and is refused for that file (`MemoryOwnershipError`)."""
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod
    from tests.test_bridge_move_safety import _set_metadata_raw
    memdir = proj / ".claude" / "projects" / "slug" / "memory"
    put(memdir / "a" / "x.md", _X_MD.format(id="x", body="body of memory x"))
    r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", "--as-memory", str(memdir)])
    assert r.exit_code == 0, f"fixture: the bridge failed:\n{r.output}"
    d = put(proj / "docs" / "x.md", _X_MD.format(id="x", body="a project doc reusing id x"))
    _route(route, proj, [d])
    _set_metadata_raw(root, "x", "{not json")
    d.write_text(_X_MD.format(id="x", body="a project doc reusing id x").replace(
        "\n\n## Second {#two}\n\nbeta\n", "\n"))
    return _route(route, proj, [d])


def _route_plan(name: str) -> "dict | str":
    """route -> (plant, expected) or an exemption reason; a str when the counter has neither."""
    if name in ROUTE_EXEMPT:
        return {r: ROUTE_EXEMPT[name] for r in ROUTES}
    spec = ROUTE_PLANTS.get(name)
    if spec is None:
        return (f"{name}: report() prints it, and it has no plant and no exemption here; give it "
                "a real input on `rmx sync` and `rmx ingest` (ROUTE_PLANTS) or a reason "
                "(ROUTE_EXEMPT)")
    return spec if isinstance(spec, dict) else {r: spec for r in ROUTES}


def _counters_for_params() -> list:
    from refmatrix.ingest_gmd import IngestStats
    counters, _unknown = report_counters(IngestStats)
    return ["(derivation)"] + counters


@pytest.mark.parametrize("counter", _counters_for_params())
def test_every_report_counter_reaches_every_route(counter, monkeypatch):
    """bsd-350 B1's route census (35.0 fix round). For each counter `IngestStats.report()`
    prints: `as_dict()` carries it, and its planted count reaches `rmx sync`'s and `rmx ingest`'s
    output in `report()`'s words, and the background flushes' `sync.log` line as a
    ` <name>=<n>` token (A5), each on a throwaway store under a short root. The
    `(derivation)` case proves the census sees a counter added later (a planted subclass field)
    and that every field has a sample; a table entry naming no report() counter fails too."""
    from refmatrix.ingest_gmd import IngestStats
    counters, unknown = report_counters(IngestStats)
    if counter == "(derivation)":
        assert not unknown, f"IngestStats fields with no sample for the census: {unknown}"
        planted = dataclasses.make_dataclass(
            "Planted", [("zz_planted", "int", dataclasses.field(default=0))],
            bases=(IngestStats,),
            namespace={"report": lambda self: IngestStats.report(self) + (
                f"\nzz_planted: {self.zz_planted}" if self.zz_planted else "")})
        assert "zz_planted" in report_counters(planted)[0], "the derivation misses a new counter"
        assert isinstance(_route_plan("zz_planted"), str), "a counter with no route passed"
        stale = sorted((set(ROUTE_PLANTS) | set(ROUTE_EXEMPT)) - set(counters))
        assert not stale, f"census entries that report() does not print: {stale}"
        return
    misses = []
    full = _full(IngestStats)
    d = full.as_dict()
    if counter not in d:
        misses.append(f"as_dict(): no key {counter!r}")
    elif _count(d[counter]) != _count(getattr(full, counter)):
        misses.append(f"as_dict()[{counter!r}] = {d[counter]!r}, the field holds "
                      f"{getattr(full, counter)!r}")
    plan = _route_plan(counter)
    assert not isinstance(plan, str), plan
    from tests.test_bridge_move_safety import _pin_child_pythonpath
    _pin_child_pythonpath(monkeypatch)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    for route in ROUTES:
        spec = plan[route]
        if isinstance(spec, str):
            continue  # exempt on this route, for the reason in the table
        plant, want = spec
        value = want if isinstance(want, (list, set)) else (want or 7)
        pat, line = counter_pattern(IngestStats, counter, value)
        base, proj, root = _store_project("t350b-")
        try:
            monkeypatch.setenv("REFMATRIX_ROOT", str(root))
            o = _plant(plant, route, proj, root)
        finally:
            shutil.rmtree(base, ignore_errors=True)
        if route == "background":
            got = sync_log_count(o, counter)
            n = _count(want) if want is not None else None
            if got is None:
                misses.append(f"background sync_files (plant {plant}): no ` {counter}=<n>` "
                              f"token on the sync.log line(s):\n{o or '(no line)'}")
            elif (n is not None and got != n) or (n is None and got < 1):
                misses.append(f"background sync_files: sync.log says {counter}={got}, the "
                              f"plant makes {n if n is not None else 'at least 1'}")
            continue
        m = pat.search(_norm(o))
        if not m:
            misses.append(f"rmx {route} (plant {plant}): no {line!r}-shaped line for {counter}; "
                          f"output:\n{o[-1500:]}")
            continue
        got = [int(g) for g in m.groups()]
        if got and isinstance(want, int) and got[0] != want:
            misses.append(f"rmx {route}: {counter} printed {got[0]}, the plant makes {want}")
        elif got and want is None and got[0] < 1:
            misses.append(f"rmx {route}: {counter} printed {got[0]}, the plant makes at least 1")
    assert not misses, f"{counter} does not reach every route:\n" + "\n".join(misses)


# ---- 35.0's fix round, bsd-350 B2: the graph diff's owner is the store's owner -----------------
#
# WHY (bsd-350 `#b2`, BULLSHIT, 2026-12-08; the lead's ruling, green-350 A4 item 1). The write
# contract's graph diff took a `rel:` line's owner as the nearest ANCHORED heading, while
# `parse_gmd`, and so the store, owns it by its enclosing heading, an unanchored one included
# (its auto `_hN` id). A replace that the contract called unchanged moved a store edge: bug-036's
# mechanism (two readers of one owner) recurring. The diff now takes each edge's owner as the
# store does, so such a replace is refused until the moved edge is named.

B2_CASES = {
    # bsd-350's probe: an unanchored `### Sub` inserted above the section's `rel:` moves the edge
    # from `a` to the new heading's auto id.
    "unanchored-inserted-above-rel": (
        "## A {#a}\n\nPara a.\n\nrel: depends-on -> [[#b]]\n",
        "## A {#a}\n\nPara a.\n\n### Sub\n\nrel: depends-on -> [[#b]]\n",
        "#a"),
    # an unanchored heading inserted before another unanchored heading that owns the `rel:`:
    # the owner's auto id renumbers (`_h1` becomes `_h2`).
    "auto-id-renumbers": (
        "## A {#a}\n\nPara a.\n\n### Old\n\nrel: depends-on -> [[#b]]\n",
        "## A {#a}\n\nPara a.\n\n### New\n\nNew.\n\n### Old\n\nrel: depends-on -> [[#b]]\n",
        "#_h1"),
}


@pytest.mark.parametrize("case", sorted(B2_CASES))
def test_section_set_refuses_a_stored_owner_move_under_an_unanchored_heading(tmp_path, case):
    """bsd-350 B2 (35.0 fix round): through `gmd section set`, a replace that moves a `rel:`
    line's STORED owner (its enclosing heading, an unanchored one's auto id included) is
    refused, naming the edge as `#<owner> rel: <verb> -> <target>` with the store's old owner,
    and the file is unchanged; it applies once `--drop-edge` names that edge."""
    from refmatrix.ingest_gmd import parse_gmd
    before_sec, after_sec, owner = B2_CASES[case]
    text = doc(before_sec + "\n## B {#b}\n\nB.\n")
    f = _sect(tmp_path / case, text)
    owners = lambda p: sorted((n.id, v, t) for n in parse_gmd(p).nodes  # noqa: E731
                              for _ln, v, t in n.rels)
    staged = put(tmp_path / "staged" / "f.md", text.replace(before_sec, after_sec))
    assert owners(f) != owners(staged), \
        f"fixture: the edit does not move the stored owner: {owners(f)}"
    assert (owner.lstrip("#"), "depends-on", "[[#b]]") in owners(f), owners(f)
    before = f.read_bytes()
    r = _apply(f"{f}#a", after_sec, tmp_path)
    assert r.returncode == 1 and f.read_bytes() == before, (
        f"a replace that moves the stored owner of `rel: depends-on -> [[#b]]` "
        f"({owner}) was not refused (exit {r.returncode}):\n{out(r)}")
    named = _drop_edge_form(out(r), owner.lstrip("#"))
    assert named == f"{owner} rel: depends-on -> [[#b]]", named
    r = _apply(f"{f}#a", after_sec, tmp_path, "--drop-edge", named)
    assert r.returncode == 0, f"refused though the moved edge is named ({named}):\n{out(r)}"
    assert f.read_text() == text.replace(before_sec, after_sec)
