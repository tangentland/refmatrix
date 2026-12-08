"""Task 35.4 (plan-35, POP row 1s): the section verb `rmx_section` -- read, replace and set the
attributes of one GMD section by `<doc-id>#<anchor>`, on 35.0's toolkit (`tools/gmd/section.py`).

RED tests from `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.4-section-verb.md` `#red`
(R1-R10; R11 is in `tests/test_verb_parity.py`, R12 in `tests/test_global_memory.py`). Written
2026-12-08 by red-354 BEFORE the build; the GREEN builder makes them pass and never edits them.
Each test names its R row; the E line each gave at the RED sha is in
`workflow/implementation_summaries/red-354.md`.

What is real. The fixture is a git work tree under `rmx_sandbox.short_root("sec")` holding a copy
of the repo's `tools/gmd/{lint.py,section.py}`; `HOME` is `<base>/home` (no `claude_tools/gmd`),
`REFMATRIX_ROOT` is unset and there is no `.refmatrix/`. The CLI runs in-process through
`CliRunner` with the cwd in the project (the `rules check` form: the verb runs in the caller's
process, no daemon). The rows marked H run the mod tool's path: a module-scoped real daemon
(`tests/http_unix_support.HostDaemon`) and `POST /v1/verbs/rmx_section` on its `rmxd-http.sock`.
R10's lock holder is a real second process holding 35.0's directory `flock`, taken the way
35.0's own lock test takes it. Nothing is patched; the toolkit is the real one.

Oracles. A refusal the toolkit owns is compared, verbatim, with the toolkit's own stderr for the
same address, read by running the fixture's toolkit directly; a sha is `sha256` of the fixture's
literal bytes.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from click.testing import CliRunner

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py
from refmatrix import verbs
from refmatrix.cli import main as cli_main

REPO = Path(__file__).resolve().parents[1]
_HOME0 = os.environ["HOME"]
TOOLKIT_SRC = REPO / "tools" / "gmd"

# ---- the fixture docs (spec `#red`, "The docs") --------------------------------------------

LI = "- Step item {#li kind=step}\n  continued line of the item.\n  - nested item\n"
SUB = "### Sub {#sub}\n\nSub body.\n"
ONE = ("## One {#one}\n\nProse of one.\n\nrel: depends-on -> [[bdoc#x]]\n\n" + LI
       + "- Another item\n\n" + SUB)
TWO = "## Two {#two}\n\nstate: open\nnext: fix\n\nTwo prose.\n"
FENCE = "```text\n## Fake {#fake}\n```\n"
BIG = "## Big {#big}\n\n" + "".join(f"big line {i:04d} of the big section\n" for i in range(600))
# `#two` runs to the line before `## Big`: the fence after its prose is inside it.
TWO_SECTION = TWO + "\n" + FENCE
S_SECTION = "## S {#s}\n\nS body.\n"


def _front(doc_id: "str | None", version: str = "0.2", title: str = "T") -> str:
    idl = f"id: {doc_id}\n" if doc_id else ""
    return f'---\ngmd: "{version}"\n{idl}title: "{title}"\ntags: [fx]\n---\n\n'


A_DOC = _front("adoc", title="A") + "# A {#root}\n\n" + ONE + "\n" + TWO + "\n" + FENCE + "\n" + BIG


def _put(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _git_init(d: Path) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "init", "-q", str(d)], check=True, capture_output=True, timeout=30,
                   env=env)


def build_project(proj: Path) -> None:
    """The spec's fixture tree in `proj` (created if absent): a git work tree, `.gmd/config.yml`
    (`project: fx`), the toolkit copy, and the docs."""
    proj.mkdir(parents=True, exist_ok=True)
    _git_init(proj)
    _put(proj / ".gmd" / "config.yml", "project: fx\n")
    (proj / "tools" / "gmd").mkdir(parents=True, exist_ok=True)
    for name in ("lint.py", "section.py"):
        shutil.copy2(TOOLKIT_SRC / name, proj / "tools" / "gmd" / name)
    a = _put(proj / "docs" / "a.md", A_DOC)
    os.chmod(a, 0o640)
    _put(proj / "docs" / "b.md",
         _front("bdoc", "0.1", "B") + "# B {#root}\n\n## X {#x kind=store}\n\nX body.\n")
    _put(proj / "docs" / "stemonly.md", _front(None, title="S") + "# S {#root}\n\n" + S_SECTION)
    for n in ("t1", "t2"):
        _put(proj / "docs" / f"{n}.md", _front("twin") + f"# {n} {{#root}}\n\n## A {{#a}}\n\nx\n")
    _put(proj / "docs" / "dup.md",
         _front("dup") + "# D {#root}\n\n## One {#one}\n\nx\n\n## Again {#one}\n\ny\n")
    _put(proj / "notes" / "plain.md", "---\ntitle: plain\n---\n\n# Plain\n\n## X {#x}\n\nplain\n")


@dataclass
class Fx:
    base: Path
    proj: Path
    home: Path

    @property
    def a(self) -> Path:
        return self.proj / "docs" / "a.md"


@pytest.fixture
def fx(monkeypatch):
    base = Path(rmx_sandbox.short_root("sec"))
    proj, home = base / "proj", base / "home"
    build_project(proj)
    home.mkdir()
    # the sibling project (scope by resolved path, not string prefix: `<base>/proj2` starts with
    # the string `<base>/proj`)
    _put(base / "proj2" / "a.md", _front("p2") + "# P2 {#root}\n\n## One {#one}\n\nproj2 one\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    monkeypatch.delenv("RMX_SECTION_LOCK_WAIT_S", raising=False)
    monkeypatch.chdir(proj)
    try:
        yield Fx(base=base, proj=proj, home=home)
    finally:
        shutil.rmtree(base, ignore_errors=True)


@pytest.fixture(scope="module")
def host():
    """The mod tool's path (H rows): a real daemon on `<hbase>/proj/.refmatrix`, whose project is
    its own copy of the fixture tree, so a read with no `repo` reads `root.parent`'s tree and a
    write that wrongly defaulted to it would land in a file the test can see (mutant 3)."""
    from tests.http_unix_support import HostStore
    st = HostStore("sech")
    try:
        build_project(st.root.parent)
        # the daemon's env is built from this process's: take the session's HOME, not a
        # function fixture's (this fixture may first be built inside a test that set one)
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("HOME", _HOME0)
            d = st.start()
        d.client()   # asserts the HTTP socket is bound
        yield d
    finally:
        st.close()


# ---- the two surfaces ------------------------------------------------------------------------

@dataclass
class Out:
    rc: int            # 0 done or no change, 1 refused, 2 usage (the host: 200 / 422 / 400)
    res: "dict | None"
    msg: str           # the CLI's whole output, or the host's error message


def cli(*argv: str, input: "str | None" = None):
    return CliRunner().invoke(cli_main, list(argv), input=input, catch_exceptions=False)


def _argv(action: str, ref: str, kw: dict) -> "tuple[list[str], str | None]":
    if action == "read":
        argv = ["section", "read", ref, "--json"]
        if kw.get("max_bytes") is not None:
            argv += ["--max-bytes", str(kw["max_bytes"])]
        return argv, None
    if action == "replace":
        argv = ["section", "replace", ref, "--content-file", "-", "--json"]
        if kw.get("base") is not None:
            argv += ["--base", kw["base"]]
        if kw.get("apply"):
            argv += ["--apply"]
        for x in kw.get("drop_anchors") or ():
            argv += ["--drop-anchor", x]
        for x in kw.get("drop_edges") or ():
            argv += ["--drop-edge", x]
        return argv, kw["content"]
    if action == "attr_get":
        return ["section", "attr-get", ref] + ([kw["key"]] if kw.get("key") else []) \
            + ["--json"], None
    if action == "attr_set":
        argv = ["section", "attr-set", ref, *kw.get("values", [])]
        for k in kw.get("unset") or ():
            argv += ["--unset", k]
        if kw.get("apply") is False:
            argv += ["--dry-run"]
        return argv + ["--json"], None
    raise AssertionError(action)


def call(surface: str, action: str, ref: str, *, host=None, **kw) -> Out:
    """One call of the verb through the CLI (cwd = the fixture project) or the host."""
    if surface == "cli":
        argv, inp = _argv(action, ref, kw)      # no `repo`: the CLI passes its cwd's top
        r = cli(*argv, input=inp)
        res = None
        if r.exit_code == 0:
            res = json.loads(r.stdout)
        return Out(r.exit_code, res, r.output)
    args = {"ref": ref, "action": action, **{k: v for k, v in kw.items() if v is not None}}
    r = host.client().verb("rmx_section", args)
    err = r.error
    rc = {200: 0, 422: 1, 400: 2}.get(r.status, r.status)
    msg = f"[host {r.status} {err.get('type')}] {err.get('message')}" if err else ""
    return Out(rc, r.json.get("result") if r.status == 200 else None, msg)


# ---- helpers ---------------------------------------------------------------------------------

def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snap(p: Path) -> tuple:
    st = p.stat()
    return p.read_bytes(), st.st_ino, st.st_mtime_ns


def candidates(d: Path) -> list:
    return sorted(x.name for x in d.iterdir() if x.name.endswith(".tmp"))


def span_lines(doc: str, text: str) -> "list[int]":
    i = doc.index(text)
    first = doc[:i].count("\n") + 1
    return [first, first + text.count("\n") - 1]


def prefix(text: str, budget: int) -> str:
    out, used = [], 0
    for ln in text.splitlines(True):
        n = len(ln.encode("utf-8"))
        if used + n > budget:
            break
        out.append(ln)
        used += n
    return "".join(out)


def toolkit_reason(proj: Path, path: Path, anchor: str) -> str:
    """The toolkit's own refusal text for `section get <path>#<anchor>`, after its path: the
    reason the verb must pass on verbatim (35.0 `#d3-refusals`)."""
    r = subprocess.run([sys.executable, str(proj / "tools" / "gmd" / "section.py"), "section",
                        "get", f"{path}#{anchor}"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1, (r.returncode, r.stdout, r.stderr)
    m = re.search(r"refused: (\S+): (.*)$", r.stderr.strip())
    assert m, r.stderr
    return m.group(2)


def toolkit_base(path: Path, anchor: str) -> str:
    """The current section sha by the repo's toolkit, so a write that slipped past the verb's
    scope would carry a base that applies; `0`*12 when the toolkit cannot read it at all."""
    r = subprocess.run([sys.executable, str(TOOLKIT_SRC / "section.py"), "section", "get",
                        f"{path}#{anchor}", "--json"], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout)["sha"][:12] if r.returncode == 0 else "0" * 12


# ---- R1 ----------------------------------------------------------------------------------------

R1_CASES = {
    "doc-id": ("adoc#one", ONE, "adoc", "docs/a.md", ["sub"]),
    "path": ("docs/a.md#one", ONE, "adoc", "docs/a.md", ["sub"]),
    "project-id": ("fx/adoc#one", ONE, "adoc", "docs/a.md", ["sub"]),
    "wikilink": ("[[adoc#one]]", ONE, "adoc", "docs/a.md", ["sub"]),
    "stem": ("stemonly#s", S_SECTION, "stemonly", "docs/stemonly.md", []),
    "block": ("adoc#li", LI, "adoc", "docs/a.md", []),
    "host": ("adoc#one", ONE, "adoc", "docs/a.md", ["sub"]),
}


@pytest.mark.parametrize("case", list(R1_CASES))
def test_read_resolves_the_ref_in_the_tree(case, request):
    """R1 (D1, D2, D3, D4; 1s D2's walk, 1s D3's line): the ref resolves by the tree's files (id,
    path, `<project>/<id>`, `[[...]]`, stem), never the store; `text` is the fixture's literal
    bytes (`#one` through `### Sub`'s last line; `#li` the item, its continuation and its nested
    item), `sha == sha256(text)`, the toolkit that ran is the project's copy. The CLI's stdout is
    the text exactly and its stderr 1s D3's one line. The host row reads `root.parent`'s tree
    with no `repo`. No `.refmatrix/` appears in the project or in HOME (mutant 1)."""
    ref, text, doc_id, rel, kids = R1_CASES[case]
    if case == "host":
        h = request.getfixturevalue("host")
        proj = h.root.parent
        o = call("host", "read", ref, host=h)
    else:
        fxv = request.getfixturevalue("fx")
        proj = fxv.proj
        o = call("cli", "read", ref)
    assert o.rc == 0, o.msg
    res = o.res
    doc = (proj / rel).read_text(encoding="utf-8")
    assert res["text"] == text, res["text"]
    assert res["bytes"] == len(text.encode("utf-8")) and res["sha"] == sha(text), res
    assert res["lines"] == span_lines(doc, text), res["lines"]
    assert [c["anchor"] for c in res["children"]] == kids, res["children"]
    assert res["truncated"] is False
    assert res["doc_id"] == doc_id and res["path"] == rel, res
    assert Path(res["repo"]).resolve() == proj.resolve(), res["repo"]
    assert Path(res["toolkit"]).resolve() == (proj / "tools/gmd/section.py").resolve(), res
    if case == "host":
        return
    r = cli("section", "read", ref)
    assert r.exit_code == 0, r.output
    assert r.stdout == text, r.stdout
    a, b = res["lines"]
    anchor = ref.strip("[]").rsplit("#", 1)[1]
    assert r.stderr.splitlines() == [
        f"rmx section: {rel}:{a}-{b} #{anchor} {res['bytes']} B sha {res['sha'][:12]}"], r.stderr
    fxv = request.getfixturevalue("fx")
    assert not (fxv.proj / ".refmatrix").exists() and not (fxv.home / ".refmatrix").exists()


# ---- R2 ----------------------------------------------------------------------------------------

# R2's anchor-level cases (the toolkit's refusal, passed on verbatim) -> the anchor its oracle
# reads; the ref of every case
R2_TOOLKIT_ANCHORS = {"no-anchor": "", "unknown-anchor": "nope", "fenced": "fake",
                      "auto-id": "_h1", "duplicate-anchor": "one"}
R2_REFS = {
    "no-doc": "nodoc#x", "twin": "twin#a", "not-gmd": "notes/plain.md#x", "no-anchor": "adoc",
    "outside-the-tree": "../proj2/a.md#one", "store-file": ".refmatrix/s.md#a",
    "unknown-anchor": "adoc#nope", "fenced": "adoc#fake", "auto-id": "adoc#_h1",
    "duplicate-anchor": "dup#one", "not-a-git-tree": "adoc#one",
}


@pytest.mark.parametrize("case", list(R2_REFS))
def test_read_refuses_what_it_cannot_address(case, fx, monkeypatch):
    """R2 (D2, D3 `#d3-toolkit` mapping, D5; 1s D2 refusals): exit 1, each with its reason. The
    doc-level reasons are the verb's (the three lookups tried; both twin paths; not GMD; outside
    the tree; a store file; not a git tree). The anchor-level reasons are the toolkit's stderr,
    verbatim (mutants 6, 9): no anchor (the top-level anchors listed), unknown, fenced, auto id,
    carried twice. `../proj2/a.md` is a real GMD file with `#one` (mutant 7)."""
    ref = R2_REFS[case]
    if case == "store-file":
        _put(fx.proj / ".refmatrix" / "s.md", _front("sdoc") + "# S {#root}\n\n## A {#a}\n\nx\n")
    if case == "not-a-git-tree":
        nogit = fx.base / "nogit"
        nogit.mkdir()
        monkeypatch.chdir(nogit)
    o = call("cli", "read", ref)
    assert o.rc == 1, f"{case}: exit {o.rc}\n{o.msg}"
    msg = o.msg
    if case != "not-a-git-tree":
        assert ref in msg, f"{case}: the ref is not named: {msg}"
    if case in R2_TOOLKIT_ANCHORS:
        doc = fx.proj / "docs" / ("dup.md" if case == "duplicate-anchor" else "a.md")
        reason = toolkit_reason(fx.proj, doc, R2_TOOLKIT_ANCHORS[case])
        assert reason in msg, f"{case}: the toolkit's reason {reason!r} is not passed on:\n{msg}"
    elif case == "no-doc":
        for want in ("nodoc", "fx/nodoc", "stem"):
            assert want in msg, f"no-doc: {want!r} (the three lookups) not named: {msg}"
    elif case == "twin":
        assert "docs/t1.md" in msg and "docs/t2.md" in msg, msg
    elif case == "not-gmd":
        assert re.search(r"not (a )?GMD", msg, re.I), msg
    elif case == "outside-the-tree":
        assert "outside" in msg.lower(), msg
    elif case == "store-file":
        assert ".refmatrix" in msg, msg
    else:
        assert "git work tree" in msg, msg


# ---- R3 ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("max_bytes", [None, 100, 0, -1], ids=["default", "100", "0", "-1"])
def test_read_is_bounded_by_max_bytes(max_bytes, fx):
    """R3 (1s D3 budget; mutant 8): `text` is the longest whole-line prefix within the budget
    (16000 by default), `truncated`, and `bytes` and `sha` are the whole section's; the CLI's
    stderr names the cut and the children; 0 reads it whole; -1 is a usage error (exit 2)."""
    o = call("cli", "read", "adoc#big", max_bytes=max_bytes)
    if max_bytes == -1:
        assert o.rc == 2 and re.search(r"max[-_]bytes", o.msg), f"exit {o.rc}\n{o.msg}"
        return
    assert o.rc == 0, o.msg
    want = BIG if max_bytes == 0 else prefix(BIG, 16000 if max_bytes is None else max_bytes)
    assert o.res["text"] == want and want.endswith("\n"), o.res["text"][-80:]
    assert o.res["truncated"] is (max_bytes != 0)
    assert o.res["bytes"] == len(BIG.encode()) and o.res["sha"] == sha(BIG), o.res
    argv = ["section", "read", "adoc#big"] + ([] if max_bytes is None
                                               else ["--max-bytes", str(max_bytes)])
    r = cli(*argv)
    assert r.exit_code == 0 and r.stdout == want, r.output[-300:]
    if max_bytes != 0:
        assert f"truncated at {len(want.encode())} of {len(BIG.encode())} B" in r.stderr, r.stderr
        assert "children" in r.stderr, r.stderr


# ---- R4 ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("where", ["tree", "home", "neither"])
def test_the_toolkit_is_the_trees_then_the_home(where, fx):
    """R4 (D3 "Which toolkit runs", Q2 = Q300 (a)): the tree's `tools/gmd/section.py`, else
    `~/claude_tools/gmd/section.py`; `toolkit` names the one that ran. With neither the call is
    refused naming both paths, and a replace writes nothing (mutant 2: never the running code's
    own tree)."""
    tree_tk = fx.proj / "tools" / "gmd"
    home_tk = fx.home / "claude_tools" / "gmd"
    if where != "tree":
        shutil.rmtree(tree_tk)
    if where == "home":
        home_tk.mkdir(parents=True)
        for name in ("lint.py", "section.py"):
            shutil.copy2(TOOLKIT_SRC / name, home_tk / name)
    if where != "neither":
        o = call("cli", "read", "adoc#one")
        assert o.rc == 0, o.msg
        ran = (tree_tk if where == "tree" else home_tk) / "section.py"
        assert Path(o.res["toolkit"]).resolve() == ran.resolve(), o.res["toolkit"]
        assert o.res["text"] == ONE
        return
    before = snap(fx.a)
    o = call("cli", "read", "adoc#one")
    assert o.rc == 1, f"exit {o.rc}\n{o.msg}"
    assert "proj/tools/gmd/section.py" in o.msg, o.msg
    assert re.search(r"(~|/home)/claude_tools/gmd/section\.py", o.msg), o.msg
    w = call("cli", "replace", "adoc#one", content=ONE.replace("Prose of one.", "Edited."),
             base=sha(ONE)[:12], apply=True)
    assert w.rc == 1, f"exit {w.rc}\n{w.msg}"
    assert snap(fx.a) == before


# ---- R5 ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("surface", ["cli", "host"])
def test_replace_dry_run_then_apply_with_the_reads_base(surface, fx, request):
    """R5 (D2, D3, D4 the lean edit; 1s R5-R8 merged): a dry run carries a diff, `base`, the
    graph and `lint.unjudged`, and leaves bytes, inode and mtime alone. The apply with the READ's
    `sha[:12]` splices only the span (bytes outside identical), renames (new inode), keeps mode
    0640, and a new read returns the new sha. Dropping `### Sub` is refused unnamed and applies
    with `drop_anchors=["sub"]`; dropping the `rel:` is refused printing the edge, and applies
    when that printed form is passed as `drop_edges`. No `.tmp` is left. The host row names
    `repo` (the fixture project, not the daemon's own)."""
    h = request.getfixturevalue("host") if surface == "host" else None
    kw = {"repo": str(fx.proj)} if h else {}

    def go(action, ref, **more):
        return call(surface, action, ref, host=h, **kw, **more)

    before = snap(fx.a)
    r0 = go("read", "adoc#one")
    assert r0.rc == 0, r0.msg
    sha0 = r0.res["sha"]
    new = ONE.replace("Prose of one.", "Prose of one, edited.")
    d = go("replace", "adoc#one", content=new)
    assert d.rc == 0, d.msg
    assert d.res["changed"] is True and d.res["applied"] is False, d.res
    assert "+Prose of one, edited." in d.res["diff"], d.res["diff"]
    assert d.res["base"] == sha0, (d.res["base"], sha0)
    assert {"graph", "lint"} <= set(d.res) and "unjudged" in d.res["lint"], d.res
    assert snap(fx.a) == before, "the dry run wrote"

    ap = go("replace", "adoc#one", content=new, base=sha0[:12], apply=True)
    assert ap.rc == 0, ap.msg
    assert ap.res["applied"] is True, ap.res
    old, data = before[0], fx.a.read_bytes()
    i = old.index(ONE.encode())
    assert data[:i] == old[:i] and data[i + len(new.encode()):] == old[i + len(ONE.encode()):]
    assert data[i:i + len(new.encode())] == new.encode()
    st = fx.a.stat()
    assert st.st_ino != before[1], "not written by a rename"
    assert stat.S_IMODE(st.st_mode) == 0o640, oct(st.st_mode)
    r1 = go("read", "adoc#one")
    assert r1.res["sha"] == sha(new) == ap.res["sha"], (r1.res["sha"], ap.res.get("sha"))

    nosub = new.replace("\n" + SUB, "")
    held = snap(fx.a)
    x = go("replace", "adoc#one", content=nosub, base=r1.res["sha"][:12], apply=True)
    assert x.rc == 1 and "#sub" in x.msg, f"exit {x.rc}\n{x.msg}"
    assert snap(fx.a) == held
    y = go("replace", "adoc#one", content=nosub, base=r1.res["sha"][:12], apply=True,
           drop_anchors=["sub"])
    assert y.rc == 0 and y.res["applied"] is True, y.msg
    assert "{#sub}" not in fx.a.read_text()

    norel = nosub.replace("rel: depends-on -> [[bdoc#x]]\n\n", "")
    held = snap(fx.a)
    z = go("replace", "adoc#one", content=norel, base=sha(nosub)[:12], apply=True)
    assert z.rc == 1, f"exit {z.rc}\n{z.msg}"
    m = re.search(r"#one rel: depends-on -> (\S+)", z.msg)
    assert m, f"the refusal does not print the edge: {z.msg}"
    form = m.group(0).rstrip("')")
    assert snap(fx.a) == held
    w = go("replace", "adoc#one", content=norel, base=sha(nosub)[:12], apply=True,
           drop_edges=[form])
    assert w.rc == 0 and w.res["applied"] is True, f"{form!r}: {w.msg}"
    assert "rel: depends-on" not in fx.a.read_text()
    assert candidates(fx.a.parent) == []


# ---- R6 ----------------------------------------------------------------------------------------

R6_CASES = {
    "level-3": ("adoc#one", ONE.replace("## One {#one}", "### One {#one}"), "level-2 heading"),
    "split-block": ("adoc#li", "- Step item {#li kind=step}\n  continued line of the item.\n\n"
                               "A new paragraph.\n", "located again"),
    "reused-anchor": ("adoc#one", ONE.replace("Prose of one.", "Prose of one. {#two}"),
                      "duplicate-id"),
    "two-anchors-one-line": ("adoc#one", ONE.replace("Prose of one.", "Prose {#p1} of {#p2}"),
                             "multi-anchor"),
}


@pytest.mark.parametrize("case", list(R6_CASES))
def test_replace_refuses_content_that_is_not_the_section(case, fx):
    """R6 (D3: a gate that refuses a dry run is exit 1; 1s R9): `#one` at level 3, `#li` split
    in two, `{#two}` reused, two anchors on one line: refused with the toolkit's reason (mutants
    6, 9), the file unchanged."""
    ref, content, reason = R6_CASES[case]
    before = snap(fx.a)
    o = call("cli", "replace", ref, content=content)
    assert o.rc == 1, f"{case}: exit {o.rc}\n{o.msg}"
    assert reason in o.msg, f"{case}: {reason!r} not in\n{o.msg}"
    assert snap(fx.a) == before


# ---- R7 ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("case", ["replace-no-base", "replace-stale-base", "attr-set-twice"])
def test_replays_are_no_ops(case, fx):
    """R7 (D2 `idempotent_by` natural, D3 "It never checks `base`"; mutant 4): a replace of the
    current content applies as `changed: false` with no base and with a stale one; the second
    of two identical `attr_set` calls is `changed: false`; bytes, inode and mtime unchanged."""
    if case == "attr-set-twice":
        first = call("cli", "attr_set", "adoc#two", values=["state=done"])
        assert first.rc == 0 and first.res["changed"] is True, first.msg
    before = snap(fx.a)
    if case == "attr-set-twice":
        o = call("cli", "attr_set", "adoc#two", values=["state=done"])
    else:
        base = None if case == "replace-no-base" else "0" * 12
        o = call("cli", "replace", "adoc#one", content=ONE, base=base, apply=True)
    assert o.rc == 0, f"{case}: exit {o.rc}\n{o.msg}"
    assert o.res["changed"] is False, o.res
    assert snap(fx.a) == before


# ---- R8 ----------------------------------------------------------------------------------------

R8_CASES = ["get-all", "get-key", "get-absent", "set-state", "add-owner", "unset-next", "dry-run",
            "entry-without-eq", "empty-value", "chained-replace", "no-attributes", "inline-only",
            "v01-get", "v01-set"]


@pytest.mark.parametrize("case", R8_CASES)
def test_attr_get_and_set_by_ref(case, fx):
    """R8 (D2, D3 `#d3-attr-json`, D4): `attr get` prints `key: value` lines or the bare value
    and its JSON is `{anchor, kind, gmd, attrs, inline}`; an absent KEY exits 1 naming it; a node
    with no attributes gives `attrs: {}`, exit 0, empty stdout; `#li` gives its inline pair with
    `inline: ["kind"]`; a 0.1 doc gives its inline pairs. A set changes only the block's lines
    and returns the node's pairs after the call and the section's sha; a dry run writes nothing;
    an entry with no `=` is the verb's usage error, `owner=` the toolkit's (exit 2); the
    `attr_set`'s `sha` equals a fresh read's and is a working `base` (mutant 10); a set on the
    0.1 doc is refused with `attributes need gmd: "0.2"`."""
    before = snap(fx.a)
    text = before[0].decode("utf-8")
    if case == "get-all":
        r = cli("section", "attr-get", "adoc#two")
        assert r.exit_code == 0 and r.stdout == "state: open\nnext: fix\n", r.output
        o = call("cli", "attr_get", "adoc#two")
        assert o.rc == 0, o.msg
        assert o.res["attrs"] == {"state": "open", "next": "fix"}, o.res
        assert list(o.res["attrs"]) == ["state", "next"] and o.res["inline"] == [], o.res
        assert o.res["anchor"] == "two" and o.res["gmd"] == "0.2", o.res
    elif case == "get-key":
        r = cli("section", "attr-get", "adoc#two", "state")
        assert r.exit_code == 0 and r.stdout == "open\n", r.output
        o = call("cli", "attr_get", "adoc#two", key="state")
        assert o.rc == 0 and o.res["attrs"] == {"state": "open"}, o.msg or o.res
    elif case == "get-absent":
        o = call("cli", "attr_get", "adoc#two", key="owner")
        assert o.rc == 1 and "owner" in o.msg, f"exit {o.rc}\n{o.msg}"
    elif case in ("set-state", "add-owner", "unset-next"):
        values, unset, want = {
            "set-state": (["state=closed"], [], text.replace("state: open\n", "state: closed\n")),
            "add-owner": (["owner=me"], [], text.replace("next: fix\n", "next: fix\nowner: me\n")),
            "unset-next": ([], ["next"], text.replace("next: fix\n", "")),
        }[case]
        o = call("cli", "attr_set", "adoc#two", values=values, unset=unset)
        assert o.rc == 0, o.msg
        assert fx.a.read_text(encoding="utf-8") == want, "more than the block's lines changed"
        after = dict(state="closed" if case == "set-state" else "open", next="fix")
        if case == "add-owner":
            after["owner"] = "me"
        if case == "unset-next":
            del after["next"]
        assert o.res["attrs"] == after, o.res
        assert o.res["applied"] is True and o.res["changed"] is True, o.res
        new_two = want[want.index("## Two {#two}"):want.index("## Big {#big}") - 1]
        assert o.res["sha"] == sha(new_two), (o.res.get("sha"), sha(new_two))
    elif case == "dry-run":
        o = call("cli", "attr_set", "adoc#two", values=["state=closed"], apply=False)
        assert o.rc == 0, o.msg
        assert o.res["applied"] is False and o.res["changed"] is True, o.res
        assert o.res["sha"] == sha(TWO_SECTION), "a dry run's sha is the current one"
        assert snap(fx.a) == before
        r = cli("section", "attr-set", "adoc#two", "state=closed", "--dry-run")
        assert r.exit_code == 0 and r.stdout == o.res["diff"], r.output
        assert snap(fx.a) == before
    elif case == "entry-without-eq":
        o = call("cli", "attr_set", "adoc#two", values=["owner"])
        assert o.rc == 2, f"exit {o.rc}\n{o.msg}"
        assert "owner" in o.msg and "key shape" not in o.msg, \
            f"not the verb's own usage error (the toolkit's text is in it):\n{o.msg}"
        assert snap(fx.a) == before
    elif case == "empty-value":
        o = call("cli", "attr_set", "adoc#two", values=["owner="])
        assert o.rc == 2 and "has no value" in o.msg, f"exit {o.rc}\n{o.msg}"
        assert snap(fx.a) == before
    elif case == "chained-replace":
        s = call("cli", "attr_set", "adoc#two", values=["state=closed"])
        assert s.rc == 0, s.msg
        fresh = call("cli", "read", "adoc#two")
        assert s.res["sha"] == fresh.res["sha"], (s.res.get("sha"), fresh.res["sha"])
        content = fresh.res["text"].replace("Two prose.", "Two prose, edited.")
        w = call("cli", "replace", "adoc#two", content=content, base=s.res["sha"][:12],
                 apply=True)
        assert w.rc == 0 and w.res["applied"] is True, w.msg
        assert "Two prose, edited." in fx.a.read_text()
    elif case == "no-attributes":
        r = cli("section", "attr-get", "adoc#one")
        assert r.exit_code == 0 and r.stdout == "", r.output
        o = call("cli", "attr_get", "adoc#one")
        assert o.rc == 0 and o.res["attrs"] == {}, o.msg or o.res
    elif case == "inline-only":
        r = cli("section", "attr-get", "adoc#li")
        assert r.exit_code == 0 and r.stdout == "kind: step\n", r.output
        o = call("cli", "attr_get", "adoc#li")
        assert o.rc == 0, o.msg
        assert o.res["attrs"] == {"kind": "step"} and o.res["inline"] == ["kind"], o.res
    elif case == "v01-get":
        o = call("cli", "attr_get", "bdoc#x")
        assert o.rc == 0 and o.res["attrs"] == {"kind": "store"}, o.msg or o.res
    else:
        b = fx.proj / "docs" / "b.md"
        bb = snap(b)
        o = call("cli", "attr_set", "bdoc#x", values=["kind=other"])
        assert o.rc == 1 and 'attributes need gmd: "0.2"' in o.msg, f"exit {o.rc}\n{o.msg}"
        assert snap(b) == bb


# ---- R9 ----------------------------------------------------------------------------------------

R9_CASES = ["non-gmd", "store-file", "symlink-outside", "memory-file", "host-replace-no-repo",
            "host-attr-set-no-repo"]


@pytest.mark.parametrize("case", R9_CASES)
def test_writes_stay_in_repo_gmd_files(case, fx, monkeypatch, request):
    """R9 (D2 "Writes need `repo`", D5; 1s D5, R12): a non-GMD file, a `.refmatrix/` file, a
    `docs/` symlink to a GMD file outside the tree (mutant 7: the resolved path), a memory file
    under `<HOME>/.claude/projects/` with `repo=<HOME>/.claude` a git tree; on the host a
    `replace` and an `attr_set` without `repo` (VerbArgsError, mutant 3: never the server's
    project, whose `docs/a.md` holds the target). Each is refused and its target is unchanged.
    Every write carries the target's real base, so a write past the scope would land."""
    if case.startswith("host-"):
        h = request.getfixturevalue("host")
        target = h.root.parent / "docs" / "a.md"
        before = snap(target)
        if case == "host-replace-no-repo":
            o = call("host", "replace", "adoc#one", host=h, content=ONE.replace("Prose", "Gone"),
                     base=toolkit_base(target, "one"), apply=True)
        else:
            o = call("host", "attr_set", "adoc#two", host=h, values=["state=gone"])
        assert o.rc == 2, f"{case}: {o.msg or o.res}"
        assert snap(target) == before and candidates(target.parent) == []
        return
    if case == "non-gmd":
        target, ref, anchor = fx.proj / "notes" / "plain.md", "notes/plain.md#x", "x"
        content = "## X {#x}\n\nchanged\n"
    elif case == "store-file":
        target = _put(fx.proj / ".refmatrix" / "s.md",
                      _front("sdoc") + "# S {#root}\n\n## A {#a}\n\nx\n")
        ref, anchor, content = ".refmatrix/s.md#a", "a", "## A {#a}\n\nchanged\n"
    elif case == "symlink-outside":
        target = _put(fx.base / "outside" / "o.md",
                      _front("odoc") + "# O {#root}\n\n## O {#o}\n\nx\n")
        (fx.proj / "docs" / "link.md").symlink_to(target)
        ref, anchor, content = "docs/link.md#o", "o", "## O {#o}\n\nchanged\n"
    else:
        claude = fx.home / ".claude"
        target = _put(claude / "projects" / "-p" / "memory" / "m.md",
                      _front("mem") + "# M {#root}\n\n## M {#m}\n\nx\n")
        _git_init(claude)
        monkeypatch.chdir(claude)
        ref, anchor, content = "projects/-p/memory/m.md#m", "m", "## M {#m}\n\nchanged\n"
    before = snap(target)
    o = call("cli", "replace", ref, content=content, base=toolkit_base(target, anchor),
             apply=True)
    assert o.rc == 1, f"{case}: exit {o.rc}\n{o.msg}"
    assert snap(target) == before and candidates(target.parent) == []


# ---- R10 ---------------------------------------------------------------------------------------

_HOLDER = ("import fcntl, os, sys\n"
           "fd = os.open(sys.argv[1], os.O_RDONLY)\n"
           "fcntl.flock(fd, fcntl.LOCK_EX)\n"
           "print('held', flush=True)\n"
           "sys.stdin.readline()\n")


def _hold(d: Path) -> subprocess.Popen:
    """35.0's lock test's holder (`tests/test_gmd_attributes_sections_views.py` B11): a second
    process holding the directory `flock` until released."""
    p = subprocess.Popen([sys.executable, "-c", _HOLDER, str(d)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "held", "the lock holder did not take the lock"
    return p


def _release(p: subprocess.Popen) -> None:
    p.stdin.write("\n")
    p.stdin.flush()
    p.wait(timeout=30)


def _both(*calls) -> list:
    """Run each call on its own thread, released together; [(result | None, exc | None)]."""
    gate = threading.Barrier(len(calls))
    out: list = [None] * len(calls)

    def run(i, fn):
        gate.wait(timeout=30)
        try:
            out[i] = (fn(), None)
        except Exception as e:     # collected and asserted on below
            out[i] = (None, e)
    ts = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(calls)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=120)
    assert all(o is not None for o in out), f"a writer did not finish: {out}"
    return out


@pytest.mark.parametrize("case", ["held", "two-sections", "same-section", "two-keys"])
def test_concurrent_writes_through_the_verb(case, fx, monkeypatch):
    """R10 (D7 on 35.0 D4's lock; D3's L; mutant 5): with the directory lock held by a real
    second process and `RMX_SECTION_LOCK_WAIT_S=0.3`, an apply is refused well inside the
    10 s default, naming what holds the lock, file unchanged. Two threads of the verb applying
    `#one` and `#two` with their reads' bases both land; two applying `#one` with one base: one
    applies, the other is refused naming the current sha; two `attr_set` on `#two`'s `state`
    and `next` both land."""
    v = verbs.VERBS["rmx_section"]
    root = fx.proj / ".refmatrix"

    def run(**args):
        return v.run(root, {"repo": str(fx.proj), **args})

    if case == "held":
        monkeypatch.setenv("RMX_SECTION_LOCK_WAIT_S", "0.3")
        base = run(ref="adoc#one", action="read")["sha"][:12]
        before = snap(fx.a)
        holder = _hold(fx.a.parent)
        try:
            t0 = time.monotonic()
            with pytest.raises(verbs.VerbError) as ei:
                run(ref="adoc#one", action="replace", content=ONE.replace("Prose", "Locked"),
                    base=base, apply=True)
            took = time.monotonic() - t0
        finally:
            _release(holder)
        msg = str(ei.value)
        assert took < 5.0, f"waited {took:.1f}s: the lock wait was not passed"
        assert "adoc#one" in msg and str(fx.a.parent.resolve()) in msg, msg
        assert snap(fx.a) == before and candidates(fx.a.parent) == []
        return
    if case == "two-sections":
        b1 = run(ref="adoc#one", action="read")["sha"][:12]
        b2 = run(ref="adoc#two", action="read")["sha"][:12]
        out = _both(
            lambda: run(ref="adoc#one", action="replace", apply=True, base=b1,
                        content=ONE.replace("Prose of one.", "Prose of one, thread 1.")),
            lambda: run(ref="adoc#two", action="replace", apply=True, base=b2,
                        content=TWO_SECTION.replace("Two prose.", "Two prose, thread 2.")))
        assert all(e is None and r["applied"] for r, e in out), out
        text = fx.a.read_text()
        assert "thread 1." in text and "thread 2." in text, "a change was lost"
    elif case == "same-section":
        b = run(ref="adoc#one", action="read")["sha"][:12]
        contents = [ONE.replace("Prose of one.", f"Prose of one, writer {i}.") for i in (1, 2)]
        out = _both(*[(lambda c=c: run(ref="adoc#one", action="replace", apply=True, base=b,
                                       content=c)) for c in contents])
        ok = [i for i, (r, e) in enumerate(out) if e is None and r["applied"]]
        bad = [e for _r, e in out if e is not None]
        assert len(ok) == 1 and len(bad) == 1, out
        assert isinstance(bad[0], verbs.VerbError), repr(bad[0])
        assert sha(contents[ok[0]]) in str(bad[0]), f"the current sha is not named: {bad[0]}"
        assert contents[ok[0]] in fx.a.read_text()
    else:
        out = _both(lambda: run(ref="adoc#two", action="attr_set", values=["state=s1"]),
                    lambda: run(ref="adoc#two", action="attr_set", values=["next=n2"]))
        assert all(e is None and r["applied"] for r, e in out), out
        text = fx.a.read_text()
        assert "state: s1\n" in text and "next: n2\n" in text, "a key was lost"


# ---- GREEN's gap test (green-354): the toolkit's answer, by exit code and stream ---------------
#
# RED's rows run the real toolkit, which always answers in shape; D3's mapping of an answer that
# is NOT in shape (a tree's toolkit older or newer than the verb, spec risk 3) had no test. The
# tree's `tools/gmd/section.py` is replaced by a small script that answers one way: a real file
# the verb finds and runs as it runs the real one (a fake of the toolkit process, registered in
# `workflow/test_mock_registry.md`).

_STUB_ANSWERS = {
    # exit 1 with a whole result on stdout and the reason on stderr: the reason, never stdout
    "refusal-on-stderr": ('print(\'{"anchor": "one", "text": "STDOUT-IS-IGNORED"}\')\n'
                          'sys.stderr.write("gmd section get: refused: REASON-ON-STDERR\\n")\n'
                          "sys.exit(1)\n"),
    # exit 1 and no reason: refused naming the toolkit, never a result
    "exit-1-no-reason": 'print(\'{"anchor": "one"}\')\nsys.exit(1)\n',
    # exit 0 and a JSON missing the keys the verb reads: refused naming the toolkit
    "missing-key": 'print(\'{"anchor": "one", "text": "x"}\')\n',
    # exit 0 and no JSON object
    "not-json": 'print("plain text, not JSON")\n',
}


@pytest.mark.parametrize("case", [*_STUB_ANSWERS, "usage-before-the-toolkit"])
def test_the_toolkits_answer_is_read_by_exit_code_and_stream(case, fx):
    """D3 "Mapping the answer" (green-354's gap test; mutants 6, 9 and the key check): exit 1 is
    a refusal carrying the toolkit's stderr, whatever stdout holds; exit 1 with no reason, an
    exit-0 answer missing a key the verb reads, or no JSON at all is refused naming the toolkit
    path, never returned as a result. The verb's own usage check (`max_bytes` >= 0) runs before
    the toolkit is looked for: with no toolkit in the tree, a read with -1 is exit 2."""
    tk = fx.proj / "tools" / "gmd" / "section.py"
    if case == "usage-before-the-toolkit":
        shutil.rmtree(tk.parent)
        o = call("cli", "read", "adoc#one", max_bytes=-1)
        assert o.rc == 2 and "max_bytes" in o.msg, f"exit {o.rc}\n{o.msg}"
        return
    tk.write_text("import sys\n" + _STUB_ANSWERS[case], encoding="utf-8")
    o = call("cli", "read", "adoc#one")
    assert o.rc == 1, f"{case}: exit {o.rc}\n{o.msg}"
    assert "adoc#one" in o.msg, o.msg
    if case == "refusal-on-stderr":
        assert "REASON-ON-STDERR" in o.msg and "STDOUT-IS-IGNORED" not in o.msg, o.msg
    else:
        assert str(tk.resolve()) in o.msg or str(tk) in o.msg, f"{case}: toolkit not named\n{o.msg}"


# ---- the verb's deadline (green-354, amendment A3; CLAUDE.md #test-discipline rule 6) ----------
#
# `RMX_SECTION_DEADLINE_S` is the test-sized knob of the verb's bound (D3 "The budget"); unset, the
# bound is the declared one. The two budget paths run through the CLI with the registered stand-in
# toolkit: one that outlives its bound (it leaves a candidate beside the file first, as 35.0 D4
# step 5 does), and one that would leave a marker if it ran at all.

_SLEEPER = ("import json, os, sys, time\n"
            # the attr_set capability probe (`attr get --json`) is answered at once (bug-692)
            "if sys.argv[1:3] == ['attr', 'get']:\n"
            "    print(json.dumps({'anchor': 'two', 'kind': 'heading', 'gmd': '0.2',\n"
            "                      'attrs': {'state': 'open', 'next': 'fix'}, 'inline': []}))\n"
            "    sys.exit(0)\n"
            "open(os.path.join('docs', '.a.md.%d.tmp' % os.getpid()), 'w').close()\n"
            "time.sleep(20)\n")
_MARKER = "open('RAN', 'w').close()\nprint('{}')\n"


def test_the_deadline_is_the_declared_one_when_the_knob_is_unset(monkeypatch):
    """D3 / rule 6: with `RMX_SECTION_DEADLINE_S` unset, every action's bound is the verb's
    declared timeout, the 25 s sync deadline; the knob, set, replaces it."""
    from refmatrix import gmd_section
    monkeypatch.delenv("RMX_SECTION_DEADLINE_S", raising=False)
    for action in ("read", "replace", "attr_get", "attr_set"):
        declared = verbs.verb_timeout("rmx_section", action)
        assert declared == verbs.SYNC_DEADLINE_S == 25.0, (action, declared)
        assert gmd_section.deadline(declared) == 25.0, action
    monkeypatch.setenv("RMX_SECTION_DEADLINE_S", "4.5")
    assert gmd_section.deadline(verbs.verb_timeout("rmx_section", "replace")) == 4.5


# (the call, the wording the timeout must carry, the wording it must not): bug-694 (bsd-354 M1)
# the wording follows `apply`; bug-693 (S4, ruling b) an unset's replay is named
_TIMEOUT_CASES = {
    "replace-apply": ("replace", dict(content=ONE.replace("Prose", "Slow"), base=sha(ONE)[:12],
                                      apply=True),
                      ["may or may not have landed", "a replayed write is a no-op"],
                      ["unset"]),
    "replace-dry-run": ("replace", dict(content=ONE.replace("Prose", "Slow")),
                        ["nothing was written"], ["may or may not have landed"]),
    "attr-set-unset": ("attr_set", dict(values=["state=s"], unset=["next"]),
                       ["may or may not have landed", "a replayed unset is refused naming its key"],
                       []),
}


@pytest.mark.parametrize("case", list(_TIMEOUT_CASES))
def test_a_toolkit_that_outlives_its_bound_is_killed_and_its_candidate_named(case, fx,
                                                                              monkeypatch):
    """D3 "A timeout kills the session": with a 4.5 s deadline, a toolkit that sleeps 20 s is
    killed within the bound; the refusal names the candidate it left beside the file, and the
    doc is unchanged. What it says follows `apply` (bug-694): an apply may have landed and a
    repeat is safe, with an unset's replay refused naming its key (bug-693); a dry run wrote
    nothing."""
    action, kw, says, never = _TIMEOUT_CASES[case]
    monkeypatch.setenv("RMX_SECTION_DEADLINE_S", "4.5")
    (fx.proj / "tools" / "gmd" / "section.py").write_text(_SLEEPER, encoding="utf-8")
    before = snap(fx.a)
    t0 = time.monotonic()
    o = call("cli", action, "adoc#two" if action == "attr_set" else "adoc#one", **kw)
    took = time.monotonic() - t0
    assert o.rc == 1, f"exit {o.rc}\n{o.msg}"
    assert took < 15.0, f"took {took:.1f}s: the toolkit was not killed at its bound"
    left = candidates(fx.a.parent)
    assert len(left) == 1 and left[0] in o.msg, (left, o.msg)
    for want in says:
        assert want in o.msg, f"{case}: {want!r} not in\n{o.msg}"
    for bad in never:
        assert bad not in o.msg, f"{case}: {bad!r} in\n{o.msg}"
    assert snap(fx.a) == before


def test_a_spent_budget_is_refused_before_the_toolkit_runs(fx, monkeypatch):
    """D3: when the lint bound T = (R - L - 2 s) / 2 comes out under 1 s (a 3 s deadline), the
    call is refused saying the budget is spent, and the toolkit never starts."""
    monkeypatch.setenv("RMX_SECTION_DEADLINE_S", "3")
    (fx.proj / "tools" / "gmd" / "section.py").write_text(_MARKER, encoding="utf-8")
    before = snap(fx.a)
    o = call("cli", "replace", "adoc#one", content=ONE.replace("Prose", "Late"),
             base=sha(ONE)[:12], apply=True)
    assert o.rc == 1 and "budget is spent" in o.msg and "adoc#one" in o.msg, \
        f"exit {o.rc}\n{o.msg}"
    assert not (fx.proj / "RAN").exists(), "the toolkit ran"
    assert snap(fx.a) == before


# ---- bsd-354's findings, folded before the merge (green-354, amendment A4) -------------------

@pytest.mark.parametrize("case", ["refmatrix", "git", "memory"])
def test_a_case_variant_of_a_forbidden_root_is_refused(case, fx, monkeypatch):
    """bug-690 (bsd-354 S1): the scope compares by file identity along the parents, so a case
    variant of `.refmatrix/`, `.git/` or `~/.claude/projects/` is refused on the case-blind
    default volume, as the exact spelling is (R2, R9). The write carries the target's real base
    and a toolkit is present (for the memory case the home one), so only the scope stops it."""
    if case == "memory":
        claude = fx.home / ".claude"
        target = _put(claude / "projects" / "-p" / "memory" / "m.md",
                      _front("mem") + "# M {#root}\n\n## M {#m}\n\nx\n")
        _git_init(claude)
        home_tk = fx.home / "claude_tools" / "gmd"
        home_tk.mkdir(parents=True)
        for name in ("lint.py", "section.py"):
            shutil.copy2(TOOLKIT_SRC / name, home_tk / name)
        monkeypatch.chdir(claude)
        ref, anchor, variant, reason = ("PROJECTS/-p/memory/m.md#m", "m",
                                        claude / "PROJECTS" / "-p" / "memory" / "m.md",
                                        "memory file")
    else:
        d = ".refmatrix" if case == "refmatrix" else ".git"
        target = _put(fx.proj / d / "s.md", _front("sdoc") + "# S {#root}\n\n## A {#a}\n\nx\n")
        ref, anchor, variant, reason = (f"{d.upper()}/s.md#a", "a",
                                        fx.proj / d.upper() / "s.md", f"under {d}/")
    assert variant.exists(), "the volume is case-sensitive: the case variant names no file"
    content = f"{'## M {#m}' if case == 'memory' else '## A {#a}'}\n\nchanged\n"
    before = snap(target)
    o = call("cli", "replace", ref, content=content, base=toolkit_base(target, anchor),
             apply=True)
    assert o.rc == 1 and reason in o.msg, f"{case}: exit {o.rc}\n{o.msg}"
    assert snap(target) == before and candidates(target.parent) == []


_LANDS_LATE = ("import os, time\n"
               "open('STARTED', 'w').close()\n"
               "time.sleep(3)\n"
               "with open(os.path.join('docs', 'a.md'), 'a') as f:\n"
               "    f.write('LANDED AFTER THE INTERRUPT\\n')\n"
               "print('{}')\n")


@pytest.mark.parametrize("signame", ["SIGINT", "SIGTERM"])
def test_an_interrupted_write_kills_the_toolkit(signame, fx):
    """bug-691 (bsd-354 S2, A5): a Ctrl-C (SIGINT) or a `kill` / `timeout` (SIGTERM) to `rmx
    section replace --apply` kills the toolkit's process group before the CLI exits, so a write
    cannot land after it. The CLI runs as a process of its own (the signal reaches only it: the
    toolkit is in its own session); the stand-in toolkit writes the doc 3 s after it starts."""
    import signal as _signal
    (fx.proj / "tools" / "gmd" / "section.py").write_text(_LANDS_LATE, encoding="utf-8")
    before = snap(fx.a)
    p = subprocess.Popen([sys.executable, "-m", "refmatrix.cli", "section", "replace", "adoc#one",
                          "--content-file", "-", "--base", sha(ONE)[:12], "--apply"],
                         cwd=str(fx.proj), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    try:
        p.stdin.write(ONE.replace("Prose", "Interrupted"))
        p.stdin.close()
        deadline = time.monotonic() + 20
        while not (fx.proj / "STARTED").exists():
            assert p.poll() is None, f"the CLI exited first: {p.stderr.read()}"
            assert time.monotonic() < deadline, "the toolkit never started"
            time.sleep(0.05)
        p.send_signal(getattr(_signal, signame))
        p.wait(timeout=20)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=20)
    assert p.returncode != 0, p.returncode
    time.sleep(4)       # past the stand-in's 3 s: a toolkit left running would have written
    assert snap(fx.a) == before, "the write landed after the interrupt"


def _upstream_file(name: str) -> str:
    """`<name>` at gmd 8a9514f (35.0's toolkit), from the upstream repo check-gmd-vendor reads:
    `$GMD_UPSTREAM`, else `claude_tools/gmd` under the password database's home."""
    import pwd
    up = os.environ.get("GMD_UPSTREAM") or str(Path(pwd.getpwuid(os.getuid()).pw_dir)
                                               / "claude_tools" / "gmd")
    r = subprocess.run(["git", "-C", up, "show", f"8a9514f:{name}"], capture_output=True,
                       text=True, timeout=30)
    assert r.returncode == 0, f"cannot read {name} at 8a9514f from {up}: {r.stderr}"
    return r.stdout


@pytest.mark.parametrize("action", ["attr_set", "attr_get"])
def test_an_older_toolkit_is_refused_before_it_writes(action, fx):
    """bug-692 (bsd-354 S3): a tree vendoring 35.0's toolkit (gmd 8a9514f) applied an `attr
    set` and answered without `sha`, and the verb called the landed write refused. A capability
    probe (`attr get --json`) now refuses before anything is written, naming the toolkit; the
    toolkit's own exit 2 on `attr get --json` names the toolkit that ran (bsd-354 M2)."""
    tk = fx.proj / "tools" / "gmd"
    for name in ("lint.py", "section.py"):
        (tk / name).write_text(_upstream_file(name), encoding="utf-8")
    before = snap(fx.a)
    if action == "attr_set":
        o = call("cli", "attr_set", "adoc#two", values=["state=closed"])
        assert o.rc == 1 and "nothing was written" in o.msg, f"exit {o.rc}\n{o.msg}"
    else:
        o = call("cli", "attr_get", "adoc#two")
        assert o.rc == 2, f"exit {o.rc}\n{o.msg}"
    assert str((tk / "section.py").resolve()) in o.msg or str(tk / "section.py") in o.msg, o.msg
    assert snap(fx.a) == before


_READ_ANSWER = {"anchor": "one", "kind": "heading", "level": 2, "lines": [10, 23], "bytes": 3,
                "sha": "0" * 64, "text": "x\n", "truncated": False, "children": []}
_OUT_OF_SHAPE = {
    # a write that applies and then answers without the keys: exit 0 means it landed
    "write-lacks-keys": ("replace",
                         "with open('docs/a.md', 'a') as f:\n    f.write('LANDED\\n')\n"
                         "print(json.dumps({'changed': True, 'applied': True, 'base': 'b'}))\n"),
    # a key of the wrong type: refused naming it and the toolkit, no traceback
    "wrong-type": ("read", "a = dict(ANSWER); a['lines'] = '10-23'\nprint(json.dumps(a))\n"),
    # stderr beside a good answer: passed on as a warning
    "stderr-warning": ("read", "sys.stderr.write('WARN-FROM-THE-TOOLKIT\\n')\n"
                               "print(json.dumps(ANSWER))\n"),
    # an exit 2 names the toolkit that ran
    "exit-2": ("read", "sys.stderr.write('gmd section get: unknown option --json\\n')\n"
                       "sys.exit(2)\n"),
}


@pytest.mark.parametrize("case", list(_OUT_OF_SHAPE))
def test_an_answer_out_of_shape_is_named_with_its_toolkit(case, fx):
    """bug-692 and bug-695 (bsd-354 S3, M2): an exit-0 answer to a write that lacks its keys is
    reported as written-or-no-change with the missing keys and the toolkit named, never as
    refused; a key of the wrong type is refused naming the key and the toolkit (no traceback);
    stderr beside a good answer reaches the caller as a warning; an exit 2 names the toolkit."""
    action, body = _OUT_OF_SHAPE[case]
    tk = fx.proj / "tools" / "gmd" / "section.py"
    tk.write_text(f"import json, sys\nANSWER = {_READ_ANSWER!r}\n" + body, encoding="utf-8")
    named = str(tk.resolve())
    if action == "replace":
        o = call("cli", "replace", "adoc#one", content=ONE.replace("Prose", "Late"),
                 base=sha(ONE)[:12], apply=True)
        assert o.rc == 1 and named in o.msg, f"exit {o.rc}\n{o.msg}"
        assert "exited 0" in o.msg and "refused" not in o.msg, o.msg
        assert all(k in o.msg for k in ("diff", "graph", "lint", "sha")), o.msg
        return
    r = cli("section", "read", "adoc#one")
    assert "Traceback" not in r.output, r.output
    if case == "wrong-type":
        assert r.exit_code == 1 and "lines" in r.output and named in r.output, r.output
    elif case == "stderr-warning":
        assert r.exit_code == 0 and "WARN-FROM-THE-TOOLKIT" in r.stderr, r.output
        o = call("cli", "read", "adoc#one")
        assert o.res["warnings"] == ["WARN-FROM-THE-TOOLKIT"], o.res
    else:
        assert r.exit_code == 2 and "unknown option --json" in r.output and named in r.output, \
            r.output


def test_a_replayed_unset_is_refused_naming_the_key(fx):
    """bug-693 (bsd-354 S4, the lead's ruling (b)): 35.0 keeps refusing an `--unset` of a key the
    block does not carry (it catches a mistyped key), so a replayed unset is refused naming the
    key, which says the first call landed; the verb's description says so."""
    first = call("cli", "attr_set", "adoc#two", unset=["next"])
    assert first.rc == 0 and first.res["applied"] is True, first.msg
    after = snap(fx.a)
    again = call("cli", "attr_set", "adoc#two", unset=["next"])
    assert again.rc == 1 and "`next`" in again.msg, f"exit {again.rc}\n{again.msg}"
    assert snap(fx.a) == after
    assert "replay is refused naming the key" in verbs.VERBS["rmx_section"].description
