"""Task 31.1 R1-R5 (bug-244, bug-255, bug-258): a non-string frontmatter `id` or `title` is refused
per file by lint and ingest alike, named on every route, and no longer fails the GMD batch.

WHY. One markdown file whose frontmatter `id:` is a list made the batched GMD pass raise
(`TypeError: cannot use 'list' as a dict key`), and 0.83.1's fallback then registered EVERY
markdown file of the tree as a plain doc, on that ingest and every later one. The per-file guard
wrapped the parse only, and the parse accepted the list. On the sync route the batch call is
not inside a `try` at all, so a list `title:` in one edited file rolled back the whole batch;
and on `rmx ingest` and `rmx sync` a file the guard did skip (a non-UTF-8 file) was dropped with
nothing printed (bug-258). The lint had the same hole the other way round: a list `id:` crashed it
with a traceback naming no file, and a list `title:` passed with 0 errors (bug-255).

Spec: `workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.1-frontmatter-type-refusal.md`
`#r1`-`#r5`, `#acceptance` AC-1 to AC-10 (AC-6 is in `tests/test_bug241_r2_l112.py` and
`tests/test_bug241_r3_l114.py`; AC-8 is R0's measurement), `#mutations` rows 1-18. R6 (AC-11)
merged first and lives in `tests/test_gmd_edit_keeps_anchors.py`.

Every store is a throwaway under `rmx_sandbox.short_root`; no live `.refmatrix/` is opened. Every
tree that runs the gate's scripts is built by `tests/gmd_gate_tree.py` (31.3). Two test doubles,
both registered in `workflow/test_mock_registry.md`: AC-5's second leg replaces
`refmatrix.ingest_gmd.parse_gmd` for ONE path (a dependency of the sync route under test), and
AC-10 (ii) runs the lint with its `bad-frontmatter-type` issues filtered out (the must-fail input
that proves the parity check can fail).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

import gmd_gate_tree
import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix import ingest_gmd
from refmatrix import sync as syncmod
from refmatrix.store import Store
from test_bug241_r2_l112 import _init, _project, _rmx, _start, base  # noqa: F401 (fixture)
from tests.test_bridge_move_safety_r1 import _pin_child_pythonpath
from tests.test_gmd_edit_keeps_anchors import _edges, _ids, _mentions_term, _relpath_links, _rows
from tests.test_sync_fails_loudly_r1 import _cli_env, _log_lines

REPO = Path(__file__).resolve().parents[1]

# ---- the shapes (#baseline-raise-table, #fact-other-shapes) ---------------------------------

_H = '---\ngmd: "0.1"\n'
_B = '---\n\n# T {#root}\n\nbody\n'

# name -> (file text or bytes, the refused key or None)
REFUSED = {
    "list-id-inline": (_H + 'id: [a, b]\ntitle: "t"\n' + _B, "id"),
    "list-id-items": (_H + 'id:\n  - a\n  - b\ntitle: "t"\n' + _B, "id"),
    "list-title-inline": (_H + 'id: lti\ntitle: [a, b]\n' + _B, "title"),
    "list-title-items": (_H + 'id: lts\ntitle:\n  - a\n  - b\n' + _B, "title"),
    # no `gmd:` key: the check runs before the `gmd`-key test (#r1-where), so strict refuses too
    "plain-list-id": ('---\nid: [a, b]\ntitle: "t"\n' + _B, "id"),
    "plain-list-title": ('---\nid: plt\ntitle: [a, b]\n' + _B, "title"),
}

# name -> (file text or bytes, {mode: (doc_id, title) | None | exception class}), read at base
# 59cad657 (`#fact-other-shapes`, `#r1-empty`): "every other shape returns what it returns at
# base". The lenient id of a file with no `id:` is its path relative to the project root.
NON_UTF8 = (_H + 'id: nu\ntitle: "t"\n---\n\n# T {#root}\n\n').encode() + b"x" * 600 + b"\xff\xfe\n"
KEPT = {
    "nul-id": (_H + 'id: a\x00b\ntitle: "t"\n' + _B,
               {"strict": ("a\x00b", "t"), "lenient": ("a\x00b", "t"), "memory": ("a\x00b", "t")}),
    "nul-title": (_H + 'id: nt\ntitle: t\x00u\n' + _B,
                  {"strict": ("nt", "t\x00u"), "lenient": ("nt", "t\x00u"),
                   "memory": ("nt", "t\x00u")}),
    "nul-body": (_H + 'id: nb\ntitle: "t"\n---\n\n# T {#root}\n\nbo\x00dy\n',
                 {"strict": ("nb", "t"), "lenient": ("nb", "t"), "memory": ("nb", "t")}),
    "tags-string": (_H + 'id: ts\ntitle: "t"\ntags: one\n' + _B,
                    {"strict": ("ts", "t"), "lenient": ("ts", "t"), "memory": ("ts", "t")}),
    "imports-string": (_H + 'id: is\ntitle: "t"\nimports: other\n' + _B,
                       {"strict": ("is", "t"), "lenient": ("is", "t"), "memory": ("is", "t")}),
    "gmd-list": ('---\ngmd: [a, b]\nid: gl\ntitle: "t"\n' + _B,
                 {"strict": ("gl", "t"), "lenient": ("gl", "t"), "memory": ("gl", "t")}),
    "hash-in-id": (_H + 'id: a#b\ntitle: "t"\n' + _B,
                   {"strict": ("a#b", "t"), "lenient": ("a#b", "t"), "memory": ("a#b", "t")}),
    "unclosed": (_H + 'id: uc\ntitle: "t"\n\n# T {#root}\n\nbody\n',
                 {"strict": ("uc", "t"), "lenient": ("uc", "t"), "memory": ("uc", "t")}),
    "empty-file": ("", {"strict": None, "lenient": ("empty-file.md", "empty-file.md"),
                        "memory": ("empty-file", "empty-file")}),
    "lone-dashes": ("---\n", {"strict": None, "lenient": ("lone-dashes.md", "lone-dashes.md"),
                              "memory": ("lone-dashes", "lone-dashes")}),
    "non-utf8": (NON_UTF8, {"strict": UnicodeDecodeError, "lenient": UnicodeDecodeError,
                            "memory": UnicodeDecodeError}),
    "empty-id": (_H + 'id:\ntitle: "t"\n' + _B,
                 {"strict": ("empty-id", "t"), "lenient": ("empty-id.md", "t"),
                  "memory": ("empty-id", "t")}),
    "empty-list-id": (_H + 'id: []\ntitle: "t"\n' + _B,
                      {"strict": ("empty-list-id", "t"), "lenient": ("empty-list-id.md", "t"),
                       "memory": ("empty-list-id", "t")}),
    "empty-title": (_H + 'id: et\ntitle:\n' + _B,
                    {"strict": ("et", "et"), "lenient": ("et", "et"), "memory": ("et", "et")}),
}

MODES = ("strict", "lenient", "memory")


def _put(p: Path, content) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(content, encoding="utf-8")
    return p


def _parse(p: Path, mode: str):
    kw = {"strict": {}, "lenient": {"lenient": True, "project_root": p.parent},
          "memory": {"lenient": True, "project_root": p.parent, "memory_ids": True}}[mode]
    return ingest_gmd.parse_gmd(p, **kw)


@pytest.fixture
def scratch():
    d = Path(rmx_sandbox.short_root("fm-")).resolve()
    yield d
    shutil.rmtree(d, ignore_errors=True)


# =============================================================================================
# AC-1: the parser refuses the two shapes and nothing else (R1)
# =============================================================================================

@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("shape", sorted(REFUSED))
def test_ac1_parse_gmd_refuses_a_non_empty_list_id_or_title(scratch, shape, mode):
    """RED at base: `DID NOT RAISE` (the parser returns `doc_id=['a', 'b']`)."""
    text, key = REFUSED[shape]
    p = _put(scratch / f"{shape}.md", text)
    with pytest.raises(ValueError) as ei:
        _parse(p, mode)
    assert type(ei.value).__name__ == "GmdFrontmatterError", (
        f"{shape} ({mode}) raised {type(ei.value).__name__}: {ei.value}, not GmdFrontmatterError")
    assert isinstance(ei.value, ingest_gmd.GmdFrontmatterError)
    msg = str(ei.value)
    assert f"`{key}`" in msg and "['a', 'b']" in msg, (
        f"the refusal does not name the key `{key}` and its value: {msg!r}")


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("shape", sorted(KEPT))
def test_ac1_every_other_shape_parses_as_at_base(scratch, shape, mode):
    """Characterization (passes at base): the eleven odd shapes and the empty values keep their
    base result (`#fact-other-shapes`, `#r1-empty`); `doc_id` and `title` are always `str`.
    Kills mutation 9 (an empty `id:` refused too) on the empty rows."""
    text, want = KEPT[shape]
    p = _put(scratch / f"{shape}.md", text)
    expected = want[mode]
    if isinstance(expected, type):
        with pytest.raises(expected):
            _parse(p, mode)
        return
    doc = _parse(p, mode)
    if expected is None:
        assert doc is None, f"{shape} ({mode}): {doc}"
        return
    assert doc is not None, f"{shape} ({mode}) returned None"
    assert isinstance(doc.doc_id, str) and isinstance(doc.title, str), (doc.doc_id, doc.title)
    assert (doc.doc_id, doc.title) == expected


# =============================================================================================
# AC-2: one bad file does not demote the batch (R1's two existing guards)
# =============================================================================================

BAD_LIST_ID = ('---\ngmd: "0.1"\nid: [a, b]\ntitle: "bad"\ntags: [t]\n---\n\n'
               "# Bad {#root}\n\nA list id.\n")
BAD_LIST_TITLE = ('---\ngmd: "0.1"\nid: badt\ntitle: [a, b]\ntags: [t]\n---\n\n'
                  "# Bad {#root}\n\nA list title.\n")
# `---` and `gmd:` as ASCII in the first 512 bytes, the bad bytes after them: `is_gmd_file` sniffs
# only that head, and a file that does not sniff as GMD is never refused (ch-bsd r1 M2).
BAD_NON_UTF8 = (('---\ngmd: "0.1"\nid: badu\ntitle: "bad"\ntags: [t]\n---\n\n# Bad {#root}\n\n'
                 + "padding " * 80 + "\n").encode() + b"\xff\xfe bad bytes\n")
BAD = {"list-id": BAD_LIST_ID, "list-title": BAD_LIST_TITLE, "non-utf8": BAD_NON_UTF8}
BAD_ERROR = {"list-id": "GmdFrontmatterError", "list-title": "GmdFrontmatterError",
             "non-utf8": "UnicodeDecodeError"}


def _good(doc_id: str, i: int) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\n## Part {i} {{#p{i}}}\n\nBody {i} about frobnication.\n")


GOOD = {f"g{i}": i for i in range(3)}
GOOD_ANCHORS = {f"g{i}#p{i}" for i in range(3)}


def _names(root: Path, *names: str) -> dict:
    """{name: kind} for the entities named."""
    return {n: k for n, k in _rows(root, f"SELECT name, kind FROM entities WHERE name IN "
                                         f"({','.join('?' * len(names))})", names)}


@pytest.mark.parametrize("bad", ["list-id", "list-title"])
@pytest.mark.parametrize("route", ["docs-strict", "docs-lenient", "as-memory", "plan-refresh"])
def test_ac2_one_bad_file_is_skipped_and_named_and_the_batch_is_gmd_parsed(scratch, route, bad):
    """RED at base: the `TypeError` of `#baseline-raise-table` out of `ingest_gmd_paths` (list id:
    `cannot use 'list' as a dict key`; list title: `expected string or bytes-like object`)."""
    d = scratch / "tree"
    for name, i in GOOD.items():
        _put(d / f"{name}.md", _good(name, i))
    badp = _put(d / "bad.md", BAD[bad])
    paths = sorted(d.glob("*.md"))
    root = scratch / ".refmatrix"
    s = Store(root)
    s.init()
    try:
        if route == "plan-refresh":
            st = ingest_gmd.plan_memory_refresh(s, paths, project_root=d)
        else:
            st = ingest_gmd.ingest_gmd_paths(
                s, paths, as_memory=route == "as-memory", lenient=route == "docs-lenient",
                project_root=d)
    finally:
        s.close()
    skipped = [(str(p), e) for p, e in st.skipped_unparseable]
    assert [p for p, _e in skipped] == [str(badp)], f"skipped_unparseable: {skipped}"
    assert skipped[0][1].startswith("GmdFrontmatterError: "), skipped
    if route == "plan-refresh":
        return
    kind = "memory" if route == "as-memory" else "doc"
    got = _names(root, *GOOD, *GOOD_ANCHORS)
    assert {n for n in GOOD if got.get(n) == kind} == set(GOOD), (
        f"the good docs' {kind} rows: {got}")
    assert set(got) >= GOOD_ANCHORS, f"the good docs' anchor nodes are missing: {sorted(got)}"


# =============================================================================================
# AC-3 (+ AC-5 on these routes): `rmx ingest` names the file, and the rest is GMD-parsed (R2)
# =============================================================================================

def _ingest_tree(base: Path, bad: str) -> tuple[Path, Path]:
    proj = _project(base, "metadata", extra={"docs/bad.md": BAD[bad]})
    return proj, proj / "docs" / "bad.md"


_D_ANCHORS = {"d00", "d01", "d02", "d00#p0", "d01#p1", "d02#p2"}


def _assert_good_docs_parsed(root: Path) -> None:
    got = _names(root, *_D_ANCHORS)
    assert set(got) == _D_ANCHORS, (
        f"the good docs are not GMD-parsed (doc rows and anchors): {sorted(got)}")


@pytest.mark.parametrize("bad", sorted(BAD))
def test_ac3_the_ingest_op_result_names_the_skipped_file(base, bad):
    """RED at base: list shapes `gmd_pass_failed > 0` (the whole pass fell back to plain docs);
    non-UTF-8 the missing `gmd_files_skipped` field (bug-258: skipped, said nowhere). Kills
    mutations 4 and 5 (the daemon route)."""
    proj, badp = _ingest_tree(base, bad)
    root, env = _init(proj)
    _start(root, env)
    try:
        r = dm.call(root, "ingest_path", {"path": str(proj)}, timeout=180, retries=0)
    finally:
        _rmx(env, "daemon", "stop", timeout=120)
    assert r.get("ok"), f"the ingest op itself failed: {r}"
    res = r.get("result") or {}
    assert res.get("gmd_pass_failed") == 0, (
        f"the GMD pass failed as a whole over one bad file: {res}")
    skipped = res.get("gmd_files_skipped")
    assert skipped and [p for p, _e in skipped] == [str(badp)], (
        f"the op result does not name the skipped file in `gmd_files_skipped`: {res}")
    assert skipped[0][1].startswith(BAD_ERROR[bad]), skipped
    _assert_good_docs_parsed(root)


@pytest.mark.parametrize("bad", ["list-id", "non-utf8"])
@pytest.mark.parametrize("route", ["daemon", "in_process"])
def test_ac3_rmx_ingest_names_the_skipped_file_and_exits_1(base, route, bad):
    """`plan-31 D11`: the rest lands, then one `Error:` line naming the file and the count, exit
    1. RED at base: list id `GMD pass failed (TypeError …) … registered as plain docs`; non-UTF-8
    exit 0 and no `Error:` line. Kills mutation 4 on both routes."""
    proj, badp = _ingest_tree(base, bad)
    root, env = _init(proj)
    if route == "daemon":
        _start(root, env)
    try:
        r = _rmx(env, "ingest", str(proj))
    finally:
        if route == "daemon":
            _rmx(env, "daemon", "stop", timeout=120)
    out = r.stdout + r.stderr
    errs = [ln for ln in out.splitlines() if ln.startswith("Error:")]
    assert "registered as plain docs" not in out, f"the whole pass fell back:\n{out}"
    assert r.returncode == 1, f"`rmx ingest` exited {r.returncode} over a skipped file:\n{out}"
    assert len(errs) == 1, f"expected one `Error:` line: {errs}\n{out}"
    assert re.search(r"GMD pass skipped 1 markdown file", errs[0]) and str(badp) in errs[0], (
        f"the `Error:` line does not name the count and the file: {errs[0]!r}")
    assert BAD_ERROR[bad] in errs[0] and "the other 3 were GMD-parsed" in errs[0], errs[0]
    assert "Traceback (most recent call last)" not in out, out
    _assert_good_docs_parsed(root)


def test_ac3_the_agent_routes_job_record_names_the_skipped_file(base):
    """`rmx_ingest` (the verb) -> `ingest_path_start` -> the job record: the same sentence at the
    top level, as for a failed pass (ruling L114). RED at base: the top-level error is the
    failed-pass sentence (`GMD pass failed (TypeError …)`)."""
    from refmatrix.verbs import VERBS
    proj, badp = _ingest_tree(base, "list-id")
    root, env = _init(proj)
    _start(root, env)
    try:
        job_id = VERBS["rmx_ingest"].run(root, {"path": str(proj)})["job_id"]
        job: dict = {}
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            job = VERBS["rmx_ingest_status"].run(root, {"job_id": job_id}).get("job") or {}
            if job.get("status") != "running":
                break
            time.sleep(0.5)
        assert job.get("status") != "running", f"the job never finished: {job}"
    finally:
        _rmx(env, "daemon", "stop", timeout=120)
    err = str(job.get("error") or "")
    assert "GMD pass skipped 1 markdown file" in err and str(badp) in err, (
        f"the job record's top-level error does not name the skipped file: {job}")
    assert "registered as plain docs" not in json.dumps(job, default=str), job


# =============================================================================================
# AC-4 (+ AC-5): `rmx sync` names the file and keeps the rest (R2 #r2-sync, #r2-sync-order)
# =============================================================================================

_MT = [1_700_000_000.0]


def _w(p: Path, content) -> Path:
    """Write and stamp a strictly later mtime, so the mtime gate sees every edit, no real wait."""
    _put(p, content)
    _MT[0] += 10.0
    os.utime(p, (_MT[0], _MT[0]))
    return p


def _a(body: str = "Body one names zanzibar.", title: str = '"A"') -> str:
    return (f'---\ngmd: "0.1"\nid: adoc\ntitle: {title}\ntags: [t]\n---\n\n# A {{#root}}\n\n'
            f"Root prose.\n\n## Sec {{#sec}}\n\n{body}\n")


def _a_bad(bad: str, n: int = 0):
    if bad == "list-title":
        return _a(title=f"[x, y{n}]")
    return (_a(body="padding " * 80).encode() + f"rev {n} ".encode() + b"\xff\xfe\n")


B_DOC = ('---\ngmd: "0.1"\nid: bdoc\ntitle: "B"\ntags: [t]\n---\n\n# B {#root}\n\n'
         "rel: depends-on -> [[adoc#sec]]\n\nBody of b.\n")


def _other(doc_id: str, body: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\n{body}\n")


A_REL = "docs/a.md"
A_NAMES = ("adoc", "adoc#root", "adoc#sec", A_REL)


def _sync_project(prefix: str) -> tuple[Path, Path, Path, dict]:
    """docs a (id adoc, anchor sec), b (a `rel:` line to adoc#sec), c and e synced once, in
    process; then a relpath-named `doc` row for a planted as a store synced before bug-334 holds
    it (the semantic pass re-made it on every sync then), so the guard WOULD fire (`#ac-4`: "its
    relpath row exists and the guard would fire"). Returns (base, proj, root, paths)."""
    base = Path(rmx_sandbox.short_root(prefix)).resolve()
    proj = base / "proj"
    proj.mkdir()
    root = proj / ".refmatrix"
    assert len(str(dm.socket_path(root))) < 100, dm.socket_path(root)
    p = {"a": _w(proj / "docs" / "a.md", _a()), "b": _w(proj / "docs" / "b.md", B_DOC),
         "c": _w(proj / "docs" / "c.md", _other("cdoc", "c, first version.")),
         "e": _w(proj / "docs" / "e.md", _other("edoc", "e, first version."))}
    s = Store(root)
    s.init()
    try:
        rep = syncmod.sync_files(s, [str(x) for x in p.values()], project_root=proj)
        assert not rep.get("memory_ownership_errors"), f"fixture: the first sync refused: {rep}"
        s.upsert_entity(kind="doc", name=A_REL, path=str(p["a"]))
    finally:
        s.close()
    assert set(_ids(root, *A_NAMES)) == set(A_NAMES), f"fixture: {_ids(root, *A_NAMES)}"
    assert _edges(root, "adoc#sec", "bdoc"), "fixture: b's edge to adoc#sec is missing"
    return base, proj, root, p


def _a_state(root: Path, a: Path) -> dict:
    tracked = _rows(root, "SELECT mtime FROM tracked_files WHERE path = ?", (str(a),))
    return {"ids": _ids(root, *A_NAMES), "edges": _edges(root, "adoc#sec", "bdoc"),
            "links": _relpath_links(root, "adoc"),
            "stamped": bool(tracked) and tracked[0][0] == a.stat().st_mtime}


def _edit_batch(p: dict, bad: str) -> None:
    _w(p["a"], _a_bad(bad))
    _w(p["c"], _other("cdoc", "c, edited: names quokka."))
    _w(p["e"], _other("edoc", "e, edited: names narwhal."))


def _queued(root: Path) -> list:
    q = root / syncmod.QUEUE_FILE
    return [str(Path(x.strip()).resolve()) for x in q.read_text().splitlines() if x.strip()] \
        if q.exists() else []


def _flush(root: Path, proj: Path) -> dict:
    s = Store(root)
    try:
        return syncmod.flush_queue(s, project_root=proj)
    finally:
        s.close()


def _assert_refused_and_kept(root: Path, a: Path, before: dict, refused, what: str) -> None:
    assert refused and [r[0] for r in refused] == [str(a)], (
        f"{what}: `gmd_refused` does not name {a}: {refused}")
    after = _a_state(root, a)
    assert after["ids"] == before["ids"], (
        f"{what}: the refused doc's rows changed (ids incl. the relpath row): "
        f"{before['ids']} -> {after['ids']}")
    assert after["links"] == before["links"], f"{what}: adoc's semantic links changed"
    assert after["edges"] == before["edges"] and after["edges"], (
        f"{what}: b's edge to adoc#sec: {before['edges']} -> {after['edges']}")
    assert not after["stamped"], f"{what}: the refused file's mtime was stamped (it is 'touched')"


@pytest.fixture
def sync_env(monkeypatch):
    _pin_child_pythonpath(monkeypatch)
    made: list = []

    def make(prefix: str):
        out = _sync_project(prefix)
        made.append(out)
        monkeypatch.setenv("REFMATRIX_ROOT", str(out[2]))
        monkeypatch.delenv("RMX_PARTITION", raising=False)
        return out
    yield make
    for b, _p, r, _ in made:
        if dm.ping(r):
            dm.stop_daemon(r)
        shutil.rmtree(b, ignore_errors=True)


@pytest.mark.parametrize("bad", ["list-title", "non-utf8"])
def test_ac4_flush_queue_refuses_the_file_twice_keeps_its_rows_and_syncs_the_rest(sync_env, bad):
    """`_sync_paths` through `flush_queue`, two flushes, then the fix. RED at base: list title
    `TypeError: expected string or bytes-like object, got 'list'` out of `_sync_paths`; non-UTF-8
    no `gmd_refused` (the skip is silent). Kills mutations 6, 7, 15, 16 and 17; with R1 alone the
    second flush is RED (0 paths touched, no refusal: `#fact-b1-probe` arm A)."""
    _base, proj, root, p = sync_env("ac4q-")
    a = p["a"]
    before = _a_state(root, a)
    _edit_batch(p, bad)
    syncmod.enqueue(root, [str(p["a"]), str(p["c"]), str(p["e"])])
    r1 = _flush(root, proj)
    _assert_refused_and_kept(root, a, before, r1.get("gmd_refused"), "flush 1")
    assert _mentions_term(root, "cdoc", "quokka") and _mentions_term(root, "edoc", "narwhal"), (
        "the good docs of the batch were not synced")
    with pytest.raises(Exception) as ei:
        syncmod.raise_if_refused(r1)
    assert str(a) in str(ei.value), f"raise_if_refused does not name {a}: {ei.value}"
    q = _queued(root)
    assert q == [str(a)], f"after flush 1 the queue must hold exactly the refused file: {q}"
    # flush 2, nothing changed: refused AGAIN (never stamped), not a silent skip
    r2 = _flush(root, proj)
    _assert_refused_and_kept(root, a, before, r2.get("gmd_refused"), "flush 2 (nothing changed)")
    assert _queued(root) == [str(a)], f"after flush 2: {_queued(root)}"
    # the fix: the error clears and the doc is updated, its ids kept (R6)
    _w(a, _a(body="Fixed body names wombat."))
    r3 = _flush(root, proj)
    assert not r3.get("gmd_refused"), f"the fixed file is still refused: {r3.get('gmd_refused')}"
    syncmod.raise_if_refused(r3)
    assert _mentions_term(root, "adoc", "wombat"), "the fixed doc was not updated"
    after = _a_state(root, a)
    assert after["stamped"] and _queued(root) == [], (after, _queued(root))
    assert {k: after["ids"][k] for k in A_NAMES[:3]} == {k: before["ids"][k] for k in A_NAMES[:3]}


def _cli(proj: Path, root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "refmatrix.cli", *args], capture_output=True,
                          text=True, cwd=str(proj), env=_cli_env(root), timeout=240)


def _assert_cli_refused(r: subprocess.CompletedProcess, a: Path, what: str) -> None:
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert "Traceback (most recent call last)" not in r.stderr, f"{what}: a crash\n{text}"
    assert r.returncode == 1, f"{what}: `rmx sync` exited {r.returncode} over a refused file\n{text}"
    errs = [ln for ln in r.stderr.splitlines() if ln.startswith("Error:")]
    assert any(str(a) in ln and "refused" in ln for ln in errs), (
        f"{what}: no `Error:` line (the refusal_summary line) naming {a}\n{text}")


@pytest.mark.parametrize("bad", ["list-title", "non-utf8"])
def test_ac4_rmx_sync_names_the_refused_file_exits_1_and_refuses_it_again(sync_env, bad):
    """`rmx sync -f` in process (no daemon), twice, then the fix. RED at base: list title the
    `TypeError` out of `_sync_paths` (a traceback, not an `Error:` line); non-UTF-8 exit 0. Kills
    mutations 6 and 7 (the CLI line) and 16 (the second run finds the file stamped)."""
    _base, proj, root, p = sync_env("ac4c-")
    a = p["a"]
    before = _a_state(root, a)
    _edit_batch(p, bad)
    files = [x for k in ("a", "c", "e") for x in ("-f", str(p[k]))]
    r = _cli(proj, root, "sync", "--project-root", str(proj), *files)
    _assert_cli_refused(r, a, "run 1")
    assert _mentions_term(root, "cdoc", "quokka") and _mentions_term(root, "edoc", "narwhal"), (
        f"the good docs were not synced\n{r.stderr}")
    _assert_refused_and_kept(root, a, before, [[str(a), "-"]], "run 1")
    r = _cli(proj, root, "sync", "--project-root", str(proj), "-f", str(a))
    _assert_cli_refused(r, a, "run 2 (nothing changed)")
    _assert_refused_and_kept(root, a, before, [[str(a), "-"]], "run 2")
    _w(a, _a(body="Fixed body names wombat."))
    r = _cli(proj, root, "sync", "--project-root", str(proj), "-f", str(a))
    assert r.returncode == 0, f"the fixed file still fails:\n{r.stdout}\n{r.stderr}"
    assert _mentions_term(root, "adoc", "wombat")


def _status() -> str:
    return CliRunner().invoke(cli_mod.main, ["daemon", "status"]).output


def _wait(root: Path, pred, what: str, bound: float = 90.0):
    deadline = time.monotonic() + bound
    while time.monotonic() < deadline:
        got = pred()
        if got:
            return got
        time.sleep(0.5)
    raise AssertionError(f"{what}: not within {bound}s; rmxd.log tail:\n"
                         + "\n".join(_log_lines(root)[-15:]))


def _new_flush_lines(root: Path, seen: int, kind: str) -> list:
    return [ln for ln in _log_lines(root)[seen:] if f"{kind} flush" in ln]


def _first_watch_flush(root: Path, seen: int, touch, bound: float = 120.0) -> str:
    """Re-touch (each write a fresh fs event: the first can land before the observer is
    scheduled) until a `watch flush` line newer than `seen` appears; return it."""
    deadline = time.monotonic() + bound
    next_touch, n = 0.0, 0
    while time.monotonic() < deadline:
        lines = _new_flush_lines(root, seen, "watch")
        if lines:
            return lines[0]
        if time.monotonic() >= next_touch:
            n += 1
            touch(n)
            next_touch = time.monotonic() + 3.0
        time.sleep(0.2)
    raise AssertionError(f"no `watch flush` line in {bound}s ({n} touches):\n"
                         + "\n".join(_log_lines(root)[-20:]))


def _queue_async_flush(root: Path, proj: Path) -> None:
    deadline = time.monotonic() + 60
    while True:
        resp = dm.call(root, "flush_queue_async", {"project_root": str(proj), "semantic": False},
                       timeout=30.0, retries=0)
        assert resp.get("ok"), f"flush_queue_async op failed: {resp}"
        if resp["result"].get("queued"):
            return
        if time.monotonic() >= deadline:
            raise AssertionError("no async flush could be queued in 60 s")
        time.sleep(0.5)


@pytest.mark.timeout(420)
@pytest.mark.parametrize("bad", ["list-title", "non-utf8"])
def test_ac4_a_daemon_records_the_refusal_on_every_flush_until_the_file_is_fixed(sync_env, bad):
    """A real watching daemon. The watch route records a sync error that `rmx daemon status`
    prints; the async-flush route (the queue) refuses the same path on two flushes with nothing
    changed, keeps it queued and keeps the error; the fix clears it. RED at base: list title the
    first watch flush fails with the bare `TypeError` (it names no file); non-UTF-8 the first
    watch flush succeeds (the skip is silent). Kills mutations 6, 7 (the recorded error, the
    re-queue), 16 and 17 on the daemon routes."""
    _base, proj, root, p = sync_env("ac4d-")
    a = p["a"]
    before = _a_state(root, a)
    pid = dm.spawn_daemon_subprocess(root, watch_root=[proj])
    assert pid and dm.ping(root), "fixture: the watching daemon did not come up"
    rmx_sandbox.register_spawn(pid, root, "31.1 AC-4 watch + async-flush legs")
    seen = len(_log_lines(root))

    def _touch(n: int) -> None:
        _w(a, _a_bad(bad, n))
        if n == 1:
            _w(p["c"], _other("cdoc", "c, edited: names quokka."))
    first = _first_watch_flush(root, seen, _touch)
    assert "watch flush failed" in first and str(a) in first, (
        f"the watch flush does not fail naming {a}: {first!r}")
    out = _status()
    assert re.search(r"watch", out, re.I) and str(a) in out, (
        f"`rmx daemon status` does not print the watch route's refusal naming {a}:\n{out}")
    # the queue route: two flushes, the second with nothing changed
    syncmod.enqueue(root, [str(a)])
    for n in (1, 2):
        seen_async = len(_log_lines(root))
        _queue_async_flush(root, proj)
        line = _wait(root, lambda: _new_flush_lines(root, seen_async, "async"),
                     f"async flush {n} logged no failure (a refused path must fail the flush)")[0]
        assert "async flush failed" in line and str(a) in line, f"async flush {n}: {line!r}"
        out = _status()
        assert re.search(r"async", out, re.I) and str(a) in out, (
            f"async flush {n}: `rmx daemon status` does not print the refusal of {a}:\n{out}")
        _wait(root, lambda: str(a) in _queued(root), f"async flush {n}: {a} not back on the queue")
    # the fix: a clean watch flush and a clean queue flush clear both records
    seen_fix = len(_log_lines(root))
    _w(a, _a(body="Fixed body names wombat."))
    _wait(root, lambda: _new_flush_lines(root, seen_fix, "watch"), "no watch flush after the fix")
    _queue_async_flush(root, proj)
    _wait(root, lambda: str(a) not in _status(), "`rmx daemon status` still names the fixed file")
    dm.stop_daemon(root)
    after = _a_state(root, a)
    assert {k: after["ids"][k] for k in A_NAMES[:3]} == {k: before["ids"][k] for k in A_NAMES[:3]}
    assert after["edges"] == before["edges"]
    assert _mentions_term(root, "cdoc", "quokka") and _mentions_term(root, "adoc", "wombat")


def test_ac5_a_file_the_gmd_pass_itself_skips_is_refused_unstamped_and_refused_again(
        sync_env, monkeypatch):
    """`#r2-sync-order` step 2: a path the GMD pass skips for a reason the pre-check does not know
    (here `parse_gmd` raises for that one path: a registered double of the parser, a dependency
    of the sync route) is in `gmd_refused`, is not stamped, and is refused again on the second
    flush. RED at base: no `gmd_refused` key (the skip is silent). Kills mutation 18."""
    _base, proj, root, p = sync_env("ac5p-")
    a = p["a"]
    real = ingest_gmd.parse_gmd

    def _parse_gmd(path, *args, **kw):
        if Path(path).resolve() == a.resolve():
            raise RuntimeError("injected parse failure (31.1 AC-5)")
        return real(path, *args, **kw)
    monkeypatch.setattr(ingest_gmd, "parse_gmd", _parse_gmd)
    _w(a, _a(body="An edit the pass will skip."))
    _w(p["c"], _other("cdoc", "c, edited: names quokka."))
    syncmod.enqueue(root, [str(a), str(p["c"])])
    for n in (1, 2):
        r = _flush(root, proj)
        refused = r.get("gmd_refused")
        assert refused and [x[0] for x in refused] == [str(a)], (
            f"flush {n}: the path the GMD pass skipped is not in `gmd_refused`: {r}")
        assert "injected parse failure" in refused[0][1], refused
        assert not _a_state(root, a)["stamped"], f"flush {n}: the skipped path was stamped"
        assert _queued(root) == [str(a)], f"flush {n}: {_queued(root)}"
    assert _mentions_term(root, "cdoc", "quokka"), "the rest of the batch was not synced"


# ---- the fold of bsd-311 r1 (ruling L349): B1 and G1 ----------------------------------------

def _a_refused(kind: str, n: int = 0) -> str:
    """Doc a with a list `id:` or a list `title:` (`n` varies the bytes)."""
    if kind == "list-id":
        return _a(body=f"Body rev {n}.").replace("id: adoc\n", "id: [adoc, z]\n")
    return _a(body=f"Body rev {n}.", title="[x, y]")


def _ingested_project(prefix: str) -> tuple[Path, Path, Path, dict]:
    """docs a (id adoc, anchor sec), b (a `rel:` line to adoc#sec) and c, ingested once by a
    child `rmx ingest <tree>` (no daemon: the in-process code+docs pass)."""
    base = Path(rmx_sandbox.short_root(prefix)).resolve()
    proj = base / "proj"
    proj.mkdir()
    root = proj / ".refmatrix"
    assert len(str(dm.socket_path(root))) < 100, dm.socket_path(root)
    s = Store(root)
    s.init()
    s.close()
    p = {"a": _w(proj / "docs" / "a.md", _a()), "b": _w(proj / "docs" / "b.md", B_DOC),
         "c": _w(proj / "docs" / "c.md", _other("cdoc", "c, first version."))}
    r = _cli(proj, root, "ingest", str(proj))
    assert r.returncode == 0, f"fixture: the clean ingest failed:\n{r.stdout}\n{r.stderr}"
    assert "adoc#sec" in _ids(root, "adoc#sec"), "fixture: adoc#sec was not ingested"
    return base, proj, root, p


@pytest.mark.timeout(420)
@pytest.mark.parametrize("kind", ["list-id", "list-title"])
def test_ac4_a_file_rmx_ingest_refused_is_refused_again_by_every_sync_route(monkeypatch, kind):
    """bsd-311 r1 B1 (ruling L349): `rmx ingest` refuses a GMD file (exit 1, named) and stamps its
    mtime anyway, and `_gmd_route_pending`'s bare `except` reads the refusal's raise as "not
    pending", so with the file unchanged every later sync skips it as unchanged: the refusal goes
    quiet on `rmx sync -f`, `rmx sync --flush-queue`, the async flush and the watch flush, which is
    `#r2-sync-order` step 3's promise broken from the other route. Probe P6
    (`/Volumes/littlebig/refmatrix-bsd-311`, `tests/test_bsd311_probe.py`). RED at 11ce527c:
    `rmx sync -f a.md` prints `synced +0 ~0 -0` and exits 0."""
    _pin_child_pythonpath(monkeypatch)
    base, proj, root, p = _ingested_project("b1-")
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))  # `rmx daemon status` in this process
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    a = p["a"]
    try:
        _w(a, _a_refused(kind))
        r = _cli(proj, root, "ingest", str(proj))
        assert r.returncode == 1 and str(a) in r.stderr, (
            f"fixture: `rmx ingest` did not refuse a.md:\n{r.stdout}\n{r.stderr}")
        before = _a_state(root, a)
        # 1. `rmx sync -f a.md`, the file unchanged since the refused ingest
        r = _cli(proj, root, "sync", "--project-root", str(proj), "-f", str(a))
        _assert_cli_refused(r, a, "rmx sync -f (unchanged since the refused ingest)")
        # 2. `rmx sync --flush-queue`, a.md queued and unchanged: refused, named, re-queued
        syncmod.enqueue(root, [str(a)])
        r = _cli(proj, root, "sync", "--project-root", str(proj), "--flush-queue")
        _assert_cli_refused(r, a, "rmx sync --flush-queue (unchanged)")
        assert str(a) in _queued(root), f"the refused file was not re-queued: {_queued(root)}"
        after = _a_state(root, a)
        assert after["ids"] == before["ids"] and after["edges"] == before["edges"], (
            f"the refused file's rows changed: {before} -> {after}")
        # 3. a daemon: the async flush (a.md still queued) and a watch flush both record it
        pid = dm.spawn_daemon_subprocess(root, watch_root=[proj])
        assert pid and dm.ping(root), "fixture: the watching daemon did not come up"
        rmx_sandbox.register_spawn(pid, root, "31.1 fold B1 async + watch legs")
        seen = len(_log_lines(root))
        _queue_async_flush(root, proj)
        line = _wait(root, lambda: _new_flush_lines(root, seen, "async"),
                     "the async flush of the queued refused file logged no failure")[0]
        assert "async flush failed" in line and str(a) in line, f"async flush: {line!r}"
        out = _status()
        assert str(a) in out, f"`rmx daemon status` does not print the refusal of {a}:\n{out}"
        # an fs event on the unchanged file (same bytes, same mtime): the watch flush refuses it
        mtime = a.stat().st_mtime
        seen = len(_log_lines(root))

        def _touch(_n: int) -> None:
            a.write_bytes(a.read_bytes())
            os.utime(a, (mtime, mtime))
        first = _first_watch_flush(root, seen, _touch)
        assert "watch flush failed" in first and str(a) in first, (
            f"the watch flush of the unchanged refused file: {first!r}")
    finally:
        if dm.ping(root):
            dm.stop_daemon(root)
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(240)
def test_ac4_rmx_watch_prints_each_refusal_and_keeps_watching(sync_env):
    """bsd-311 r1 G1 (ruling L349; bug-382): `rmx watch` (the foreground watcher, `watch.run_watcher`)
    echoes a per-path refusal as `Error: watch flush failed: <refusal_summary>` on stderr, and keeps
    running: the refused file is refused again on its next event. Passes at 11ce527c, where the
    echo exists; FAILS on bsd's mutant `3dc5065f` (`if refused and False:` in `cli.watch`), which
    every other test survived. Probe P1 is the template."""
    base, proj, root, p = sync_env("g1-")
    a = p["a"]
    errp, outp = base / "watch.err", base / "watch.out"
    with errp.open("wb") as ef, outp.open("wb") as of:
        proc = subprocess.Popen([sys.executable, "-m", "refmatrix.cli", "watch", str(proj),
                                 "--debounce", "100"], env=_cli_env(root), cwd=str(proj),
                                stdout=of, stderr=ef)
    rmx_sandbox.register_spawn(proc.pid, root, "31.1 fold G1 rmx watch")

    def _lines() -> list:
        return [ln for ln in errp.read_text(errors="replace").splitlines()
                if ln.startswith("Error: watch flush failed:") and "refused" in ln
                and str(a) in ln]

    def _await(n: int, edit) -> list:
        """Re-edit every 3 s (the first event can land before the observer is scheduled) until
        `n` refusal lines are on stderr; 60 s bound."""
        deadline = time.monotonic() + 60
        nxt, k = 0.0, 0
        while time.monotonic() < deadline:
            got = _lines()
            if len(got) >= n:
                return got
            if proc.poll() is not None:
                break
            if time.monotonic() >= nxt:
                k += 1
                edit(k)
                nxt = time.monotonic() + 3.0
            time.sleep(0.2)
        raise AssertionError(
            f"`rmx watch` printed {len(_lines())} refusal line(s) naming {a}, wanted {n} "
            f"(exit {proc.poll()}):\nstderr:\n{errp.read_text(errors='replace')[-2000:]}\n"
            f"stdout:\n{outp.read_text(errors='replace')[-1000:]}")
    try:
        _wait(root, lambda: b"watching" in outp.read_bytes() or proc.poll() is not None,
              "`rmx watch` never said it is watching", bound=60)
        assert proc.poll() is None, errp.read_text(errors="replace")
        _await(1, lambda k: _put(a, _a_refused("list-title", k)))
        _await(2, lambda k: _put(a, _a_refused("list-title", 100 + k)))
        assert proc.poll() is None, "`rmx watch` exited after a refusal"
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)


# =============================================================================================
# AC-7: the lint names the file (R3, bug-255) -- through a gate tree (31.3's helper)
# =============================================================================================

GOOD_DOC = ('---\ngmd: "0.1"\nid: good\ntitle: "Good"\ntags: [t]\n---\n\n'
            "# Good {#root}\n\nBody of the good doc.\n")
LINT_CASES = {  # name -> (text, key named by the error, or None: no such error)
    "list-id-inline": (_H + 'id: [a, b]\ntitle: "t"\ntags: [t]\n' + _B, "id"),
    "list-id-items": (_H + 'id:\n  - a\n  - b\ntitle: "t"\ntags: [t]\n' + _B, "id"),
    "list-title-inline": (_H + 'id: lti\ntitle: [a, b]\ntags: [t]\n' + _B, "title"),
    "list-title-items": (_H + 'id: lts\ntitle:\n  - a\n  - b\ntags: [t]\n' + _B, "title"),
    "list-name-no-id": (_H + 'name: [a, b]\ntitle: "t"\ntags: [t]\n' + _B, "name"),
    "empty-id": (_H + 'id:\ntitle: "t"\ntags: [t]\n' + _B, None),
    "empty-title": (_H + 'id: et\ntitle:\ntags: [t]\n' + _B, None),
}
_ISSUE = re.compile(r"^(?P<path>.+?):(?P<line>\d+): (?P<sev>error|warn): \[(?P<code>[^\]]+)\] "
                    r"(?P<msg>.*)$")


@pytest.fixture(scope="module")
def gate():
    root = gmd_gate_tree.build("fmgate-")
    yield root
    shutil.rmtree(root, ignore_errors=True)


def _lint(gate_root: Path, target: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(gate_root / "tools" / "gmd" / "lint.py"),
                           str(target)], capture_output=True, text=True, timeout=120,
                          env=gmd_gate_tree.gate_env())


def _issues(r: subprocess.CompletedProcess) -> list:
    return [m.groupdict() for m in map(_ISSUE.match, r.stdout.splitlines()) if m]


@pytest.mark.parametrize("case", sorted(LINT_CASES))
def test_ac7_the_lint_names_a_list_id_or_title_on_line_1_with_no_traceback(gate, scratch, case):
    """RED at base: a list `id:` (or `name:`) is a `TypeError` traceback out of `main._ingest`
    naming no file; a list `title:` exits 0 with 0 errors. Kills mutations 10 (list title), 11
    (the traceback returns) and 12 (the empty `title:` leg)."""
    text, key = LINT_CASES[case]
    alone = scratch / "alone"
    _put(alone / "good.md", GOOD_DOC)
    good_alone = [(i["line"], i["code"], i["msg"]) for i in _issues(_lint(gate, alone))]
    d = scratch / "pair"
    _put(d / "good.md", GOOD_DOC)
    bad = _put(d / "bad.md", text)
    r = _lint(gate, d)
    out = r.stdout + r.stderr
    assert "Traceback" not in out, f"the lint crashed:\n{out[-2000:]}"
    hits = [i for i in _issues(r) if i["code"] == "bad-frontmatter-type"]
    good_now = [(i["line"], i["code"], i["msg"]) for i in _issues(r)
                if Path(i["path"]).name == "good.md"]
    assert good_now == good_alone, f"the good doc's issues changed: {good_alone} -> {good_now}"
    if key is None:
        assert not hits, f"an empty value is absent, not an error: {hits}"
        return
    assert len(hits) == 1, f"expected one bad-frontmatter-type issue: {hits}\n{out[-2000:]}"
    h = hits[0]
    assert (Path(h["path"]).resolve(), h["line"], h["sev"]) == (bad.resolve(), "1", "error"), h
    assert re.search(rf"\b{key}\b", h["msg"]), f"the error does not name `{key}`: {h['msg']!r}"
    assert r.returncode == 1, f"lint exit {r.returncode}:\n{out[-2000:]}"


def _upstream() -> Path:
    import pwd
    return Path(os.environ.get("GMD_UPSTREAM", str(Path(pwd.getpwuid(os.getuid()).pw_dir)
                                                   / "claude_tools" / "gmd"))).expanduser()


def test_ac7_the_upstream_gate_test_carries_the_frontmatter_type_cases():
    """`#r3-upstream`: `tools/gmd/lint.py` is a committed upstream blob (bug-179 AC-8), so the
    upstream gate test must prove the new error and pass (the 31.4 AC-6 shape). RED at base:
    upstream `3e6a8e7` has no `bad-frontmatter-type` case."""
    gate_test = _upstream() / "scripts" / "test-lint-gates.py"
    assert gate_test.is_file(), f"upstream GMD gate test not found at {gate_test} (GMD_UPSTREAM)"
    src = gate_test.read_text()
    assert "bad-frontmatter-type" in src, "the upstream gate test lacks the 31.1 R3 cases"
    r = subprocess.run([sys.executable, "-I", str(gate_test)], capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]


# =============================================================================================
# AC-9: lint and ingest refuse the same files (R3 #r3-same-rule)
# =============================================================================================

PARITY_SHAPES = {**{k: (t, True) for k, (t, _key) in REFUSED.items()},
                 **{k: (t, False) for k, (t, _w2) in KEPT.items()}}


@pytest.mark.parametrize("shape", sorted(PARITY_SHAPES))
def test_ac9_the_lint_refuses_exactly_what_parse_gmd_refuses(gate, scratch, shape):
    """`bad-frontmatter-type` for `id`/`title` iff `parse_gmd` raises `GmdFrontmatterError`, for
    the strict, lenient and `memory_ids` parses, and both equal the shape's verdict. RED at base on
    the list rows (the lint says nothing on a list title and crashes on a list id; the ingester
    does not refuse). Kills mutations 9, 10 and 12."""
    text, refused = PARITY_SHAPES[shape]
    f = _put(scratch / "one" / f"{shape}.md", text)
    r = _lint(gate, f)
    lint_refuses = any(i["code"] == "bad-frontmatter-type" for i in _issues(r))
    verdicts = {}
    for mode in MODES:
        try:
            _parse(f, mode)
            verdicts[mode] = False
        except Exception as e:  # noqa: BLE001 -- the verdict is the class
            verdicts[mode] = type(e).__name__ == "GmdFrontmatterError"
    assert verdicts == {m: refused for m in MODES}, f"{shape}: parse_gmd refuses {verdicts}"
    assert lint_refuses == refused, (
        f"{shape}: lint bad-frontmatter-type={lint_refuses}, parse_gmd refuses={refused}\n"
        f"{(r.stdout + r.stderr)[-1500:]}")


# =============================================================================================
# AC-10: the gate fails when the two sides differ (R5)
# =============================================================================================

# The lint with its check removed (a test double of the unit's dependency, registered in
# workflow/test_mock_registry.md): `parse_doc`'s `bad-frontmatter-type` issues are filtered out.
_NO_CHECK = '''

_parse_doc_with_check = parse_doc


def parse_doc(path):  # 31.1 AC-10 (ii): the lint that lacks the frontmatter-type check
    doc, issues = _parse_doc_with_check(path)
    return doc, [i for i in issues if i.code != "bad-frontmatter-type"]

'''


def _lint_without_check() -> str:
    text = (REPO / "tools" / "gmd" / "lint.py").read_text()
    marker = '\nif __name__ == "__main__":'
    assert text.count(marker) == 1, "fixture: lint.py's main guard moved"
    return text.replace(marker, _NO_CHECK + marker)


PARITY_FILES = {
    "gmd-list-title": (_H + 'id: plt2\ntitle: [a, b]\ntags: [t]\n' + _B),
    # a plain file (no `gmd:`): kills mutation 13 (scan compares only files lint treats as GMD)
    "plain-list-id": ('---\nid: [a, b]\ntitle: "t"\n' + _B),
}


def _parity(gate_root: Path, target: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(gate_root / "scripts" / "check-gmd-parity.py"),
                           str(target)], capture_output=True, text=True, timeout=300,
                          env=gmd_gate_tree.gate_env())


@pytest.mark.parametrize("case", sorted(PARITY_FILES))
def test_ac10_both_sides_refuse_so_the_parity_step_adds_nothing(gate, case):
    """(i) Both refuse: the lint's error line is the report; the parity step reports nothing for
    the file (no `[frontmatter-parity]`, no `[parity-parse-fail]`) and exits 0. RED at base: the
    lint does not refuse the file."""
    d = gate / "docs" / f"par-{case}"
    f = _put(d / f"{case}.md", PARITY_FILES[case])
    lint = _lint(gate, d)
    assert any(i["code"] == "bad-frontmatter-type" and Path(i["path"]).name == f.name
               for i in _issues(lint)), f"the lint does not refuse {f.name}:\n{lint.stdout}"
    r = _parity(gate, d)
    named = [ln for ln in (r.stdout + r.stderr).splitlines() if f.name in ln]
    assert not named and r.returncode == 0, (
        f"the parity step reports a file both sides refuse (exit {r.returncode}): {named}\n"
        f"{r.stdout}{r.stderr}")


@pytest.mark.parametrize("case", sorted(PARITY_FILES))
def test_ac10_a_lint_without_the_check_is_a_frontmatter_parity_error(case):
    """(ii) The must-fail input: a gate tree whose lint lacks the check (a text override through
    31.3's helper). One `[frontmatter-parity]` error naming the file and "ingester only", exit 1.
    RED at base: no such finding kind; the step returns nothing. Kills mutations 13 and 14."""
    root = gmd_gate_tree.build("fmnochk-", overrides={"tools/gmd/lint.py": _lint_without_check()})
    try:
        d = root / "docs" / f"par-{case}"
        f = _put(d / f"{case}.md", PARITY_FILES[case])
        r = _parity(root, d)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    out = r.stdout + r.stderr
    found = [ln for ln in out.splitlines() if "[frontmatter-parity]" in ln]
    assert len(found) == 1 and f.name in found[0] and "ingester only" in found[0], (
        f"expected one `[frontmatter-parity]` error naming {f.name} and 'ingester only':\n{out}")
    assert not any("[parity-parse-fail]" in ln and f.name in ln for ln in out.splitlines()), out
    assert r.returncode == 1, f"exit {r.returncode}:\n{out}"


def test_ac10_the_repo_scope_has_no_frontmatter_parity_finding():
    """(iii) Guard (characterization; passes at base, where the finding kind does not exist): the
    gate's own scope reports no `[frontmatter-parity]` finding (`#baseline-fleet-table`: no file
    in the repo has the shape)."""
    scope = [str(REPO / x) for x in ("CLAUDE.md", "docs", "workflow", "eval",
                                     ".claude/PROJECT_PROFILE.md") if (REPO / x).exists()]
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "check-gmd-parity.py"), *scope],
                       capture_output=True, text=True, timeout=600, env=gmd_gate_tree.gate_env())
    found = [ln for ln in (r.stdout + r.stderr).splitlines() if "[frontmatter-parity]" in ln]
    assert not found, found[:10]
