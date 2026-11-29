"""Task 31.3 (plan-31): in a ch-bsd ledger, every dated bullet ends with exactly one `{#id}`.

WHY (bug-242, 2026-11-13). Three ch-bsd ledger bullets were committed to
`workflow/bullshit/IMPRESSIONS.md` cut to their first line, with no body and no `{#id}`. Each was a
lesson another run was meant to recall, and none was addressable. The lint gate passed, because a
bullet without an anchor is legal GMD. `scripts/check-ledger-anchors.py` is the guard; the gate
(`scripts/lint-gmd.sh`) runs it as a third step under `python3`, never the dev interpreter, so a
clone with no `.venv-eval` still runs it (bug-253). Spec: task-31.3-ledger-anchor-guard `#r1` to
`#r3`, `#ac-1` to `#ac-6`.

The fixture docs are synthetic and written into a tmp tree. The checker is run as the gate runs
it: `python3 <checker> <targets>` from the tree's root, which is the root it checks for
`workflow/bullshit/IMPRESSIONS.md` (`#r3`).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHECKER = REPO / "scripts" / "check-ledger-anchors.py"

# The bug-242 shape: a bullet cut to its first line (spec `#ac-1`).
CUT = ("- 2026-11-13 (fixture r1, abc1234): A DEFAULT CHANGED IN ONE PREDICATE CHANGES EVERY "
       "CALLER, SO")
FINDING_RE = re.compile(r"^(?P<path>\S+):(?P<line>\d+): error: \[(?P<code>ledger-[a-z-]+)\] "
                        r"(?P<text>.*)$")
SUMMARY_RE = re.compile(r"ledger anchors: (?P<docs>\d+) ledger doc\(s\), (?P<bullets>\d+) dated "
                        r"bullet\(s\), (?P<findings>\d+) finding\(s\), (?P<undated>\d+) undated "
                        r"bullet\(s\) not checked")


def _doc(doc_id: str, body: str, tags: str = "[bsd, impressions, ledger-archive]") -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: {tags}\n---\n\n'
            f"# {doc_id} {{#root}}\n\n{body}")


def _write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def _line_of(path: Path, prefix: str) -> int:
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if line.startswith(prefix):
            return i
    raise AssertionError(f"no line starts with {prefix!r} in {path}")


def _check(root: Path, *targets: str) -> subprocess.CompletedProcess:
    """The checker's own command line, from `root`: `python3 <checker> <targets>`."""
    assert CHECKER.is_file(), (
        f"the checker {CHECKER.relative_to(REPO)} does not exist: nothing checks that a dated "
        "ledger bullet ends with its id (bug-242; task 31.3 R2)")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.run(["python3", str(CHECKER), *targets], capture_output=True, text=True,
                          cwd=root, env=env, timeout=60)


def _findings(r: subprocess.CompletedProcess) -> list:
    return [m.groupdict() for m in map(FINDING_RE.match, r.stdout.splitlines()) if m]


def _summary(r: subprocess.CompletedProcess) -> dict:
    hits = [m.groupdict() for m in map(SUMMARY_RE.search, r.stderr.splitlines()) if m]
    assert len(hits) == 1, f"expected one `ledger anchors:` summary line on stderr:\n{r.stderr}"
    return {k: int(v) for k, v in hits[0].items()}


def _out(r: subprocess.CompletedProcess) -> str:
    return f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"


# A whole ledger bullet, used where a test needs one clean ledger doc beside its subject.
WHOLE = "- 2026-11-20 (fixture): A WHOLE BULLET ENDS WITH ITS ID. {#imp-fixture-whole}\n"


# ---- R1: the rule ----------------------------------------------------------------------------

def test_a_bullet_cut_to_its_first_line_fails(tmp_path):
    """AC-1 (M2, M7): the bug-242 shape, in a ledger selected by its tag under an arbitrary
    filename, exits 1 with `[ledger-no-anchor]`, the file and the bullet's line."""
    p = _write(tmp_path, "notes/arbitrary-name.md", _doc("fixture-ledger-a", CUT + "\n"))
    r = _check(tmp_path, "notes/")
    assert r.returncode == 1, _out(r)
    found = _findings(r)
    assert [(f["path"], int(f["line"]), f["code"]) for f in found] == [
        ("notes/arbitrary-name.md", _line_of(p, "- 2026-11-13"), "ledger-no-anchor")], _out(r)
    assert found[0]["text"] == CUT[:60], _out(r)
    assert _summary(r) == {"docs": 1, "bullets": 1, "findings": 1, "undated": 0}, _out(r)


def test_whole_bullets_pass(tmp_path):
    """AC-2 (M1): the three whole shapes the real ledgers hold pass. An undated bullet is counted
    and not judged (`#baseline-undated`)."""
    body = (
        "- 2026-11-25 (fixture r1): ONE LINE ENDING IN ITS ID. {#imp-one-line}\n"
        "- 2026-11-25 (fixture r1, ee36bb10): A BULLET WRAPPED OVER FOUR LINES KEEPS ITS ID ON\n"
        "  THE LAST. The fold copies the whole block, so the id at the end of the fourth line is\n"
        "  the bullet's anchor and the three lines before it are its body, not a cut bullet of\n"
        "  their own. {#imp-four-lines}\n"
        "- 2026-11-25 (fixture r1): THE ID ALONE ON ITS OWN CONTINUATION LINE. The body wraps\n"
        "  once and the id follows.\n"
        "  {#imp-id-alone}\n"
        "- an undated bullet: counted, not checked\n"
    )
    _write(tmp_path, "led/l.md", _doc("fixture-ledger-b", body))
    r = _check(tmp_path, "led/")
    assert r.returncode == 0, _out(r)
    assert _findings(r) == [], _out(r)
    assert _summary(r) == {"docs": 1, "bullets": 3, "findings": 0, "undated": 1}, _out(r)


def test_two_anchors_across_lines_fail(tmp_path):
    """AC-3 (M3): two ids in one bullet, one per line (on one line the linter fails it already),
    is `ledger-multi-anchor` and no other finding."""
    body = ("- 2026-11-25 (fixture): TWO IDS IN ONE BULLET. {#imp-first}\n"
            "  The second line carries another. {#imp-second}\n")
    _write(tmp_path, "led/l.md", _doc("fixture-ledger-c", body))
    r = _check(tmp_path, "led/")
    assert r.returncode == 1, _out(r)
    assert [f["code"] for f in _findings(r)] == ["ledger-multi-anchor"], _out(r)


@pytest.mark.parametrize("body", [
    "- 2026-11-25 (fixture): JOINED MID-WAY. {#imp-joined} and the next bullet's text\n",
    "- 2026-11-25 (fixture): THE ID ENDS THE FIRST LINE. {#imp-early}\n"
    "  and text follows on the next one.\n",
], ids=["same-line", "next-line"])
def test_an_anchor_followed_by_text_fails(tmp_path, body):
    """AC-3 (M4): the one id is not the last token of the bullet's last non-blank line, so the
    block was joined or cut mid-way: `ledger-anchor-not-last` and no other finding."""
    _write(tmp_path, "led/l.md", _doc("fixture-ledger-d", body))
    r = _check(tmp_path, "led/")
    assert r.returncode == 1, _out(r)
    assert [f["code"] for f in _findings(r)] == ["ledger-anchor-not-last"], _out(r)


# ---- R1: only ledger bullets are judged -------------------------------------------------------

def test_non_ledger_docs_are_not_judged(tmp_path):
    """AC-4 (M5): a changelog-shaped doc with dated, anchorless bullets is not a ledger doc (its
    id is not `bsd-impressions` and its tags lack `ledger-archive`), so it passes."""
    _write(tmp_path, "docs/CHANGELOG.md", _doc(
        "changelog", "- 2026-11-01 released 0.80.0\n- 2026-11-02 released 0.80.1\n",
        tags="[changelog]"))
    _write(tmp_path, "docs/ledger.md", _doc("fixture-ledger-e", WHOLE))
    r = _check(tmp_path, "docs/")
    assert r.returncode == 0, _out(r)
    assert _findings(r) == [], _out(r)
    assert _summary(r) == {"docs": 1, "bullets": 1, "findings": 0, "undated": 0}, _out(r)


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_fenced_bullets_are_ignored(tmp_path, fence):
    """AC-4: a dated bullet inside a code fence (the linter's own fence rule) is text, not a
    bullet."""
    body = WHOLE + f"\n{fence}text\n{CUT}\n{fence}\n"
    _write(tmp_path, "led/l.md", _doc("fixture-ledger-f", body))
    r = _check(tmp_path, "led/")
    assert r.returncode == 0, _out(r)
    assert _summary(r) == {"docs": 1, "bullets": 1, "findings": 0, "undated": 0}, _out(r)


def test_an_id_inside_a_code_span_is_not_the_anchor(tmp_path):
    """AC-4 (M6): an id in backticks is code (the linter's own `strip_inline_code`), so a bullet
    whose only `{#id}` is in a code span has no anchor."""
    body = "- 2026-11-25 (fixture): THE ID IS QUOTED, NOT WRITTEN: `{#imp-quoted}`\n"
    _write(tmp_path, "led/l.md", _doc("fixture-ledger-g", body))
    r = _check(tmp_path, "led/")
    assert r.returncode == 1, _out(r)
    assert [f["code"] for f in _findings(r)] == ["ledger-no-anchor"], _out(r)


# ---- R3: no input is not clean -----------------------------------------------------------------

def test_no_ledger_doc_exits_2(tmp_path):
    """AC-6 (M9): targets that hold no ledger doc could not be checked: exit 2, said on stderr,
    never a clean 0."""
    _write(tmp_path, "docs/d.md", _doc("plain", "Body.\n", tags="[t]"))
    r = _check(tmp_path, "docs/")
    assert r.returncode == 2, _out(r)
    assert "no ledger doc" in r.stderr, _out(r)
    assert _summary(r)["docs"] == 0, _out(r)


def test_impressions_md_that_is_not_selected_exits_2(tmp_path):
    """AC-6 (M10): `workflow/bullshit/IMPRESSIONS.md` exists under the root but its id changed,
    so it is not selected; another ledger doc is, so the exit 2 is for the window alone."""
    imp = _write(tmp_path, "workflow/bullshit/IMPRESSIONS.md",
                 _doc("bsd-impressions-renamed", CUT + "\n", tags="[bsd, impressions]"))
    _write(tmp_path, "workflow/archive.md", _doc("fixture-ledger-h", WHOLE))
    r = _check(tmp_path, "workflow/")
    assert r.returncode == 2, _out(r)
    assert "IMPRESSIONS.md" in r.stderr and "not selected" in r.stderr, _out(r)
    # The positive control: restore the id and the same tree is checked, and the cut bullet in
    # the window is found.
    imp.write_text(_doc("bsd-impressions", CUT + "\n", tags="[bsd, impressions]"))
    r = _check(tmp_path, "workflow/")
    assert r.returncode == 1, _out(r)
    assert [(f["path"], f["code"]) for f in _findings(r)] == [
        ("workflow/bullshit/IMPRESSIONS.md", "ledger-no-anchor")], _out(r)


# ---- R2: the gate runs it ----------------------------------------------------------------------

def _mini(doc_id: str) -> str:
    return _doc(doc_id, "Body.\n", tags="[t]")


def _gate_tree(prefix: str, *, venv: bool) -> Path:
    import tests.gmd_gate_tree as gt
    root = gt.build(prefix, venv=venv, ledger=True)
    for rel, doc_id in (("CLAUDE.md", "claude-md"), (".claude/PROJECT_PROFILE.md", "profile"),
                        ("docs/index.md", "docs-index"), ("eval/index.md", "eval-index")):
        _write(root, rel, _mini(doc_id))
    _write(root, "workflow/bullshit/archive.md", _doc("fixture-ledger-gate", CUT + "\n"))
    return root


def test_the_lint_gate_fails_on_a_cut_bullet():
    """AC-5 (M8, M12): the real wrapper, in a tree built by `tests/gmd_gate_tree.py`, exits
    non-zero on one cut bullet, prints the finding, and still runs lint and parity (every step
    always runs; the exit is the worst of the three)."""
    import tests.gmd_gate_tree as gt
    root = _gate_tree("l31g", venv=True)
    try:
        r = subprocess.run(["bash", str(root / "scripts" / "lint-gmd.sh")], capture_output=True,
                           text=True, cwd=root, env=gt.gate_env(), timeout=300)
        out = _out(r)
        assert r.returncode == 1, out
        assert "workflow/bullshit/archive.md" in out and "[ledger-no-anchor]" in out, out
        lint = [l for l in out.splitlines() if l.startswith("gmd lint:")]
        assert lint and " 0 errors" in lint[0], f"lint did not run clean beside the step:\n{out}"
        assert "gmd parity: 0 divergent doc(s)" in out, f"parity did not run:\n{out}"
    finally:
        shutil.rmtree(root)


def _path_without_dev_interpreter() -> str:
    """PATH with every entry inside this interpreter's prefix removed, so `python3` is not the
    dev interpreter that runs this suite."""
    prefix = Path(sys.prefix).resolve()
    keep = [d for d in os.environ.get("PATH", "").split(os.pathsep)
            if d and prefix not in Path(d).resolve().parents and Path(d).resolve() != prefix]
    return os.pathsep.join(keep)


def test_the_ledger_step_does_not_need_the_dev_interpreter():
    """AC-5 (M11): the step's command line as the wrapper spells it (`python3 "$LEDGER" …`), run
    with the system `python3` in a tree with no `.venv-eval`, finds the cut bullet. A checker that
    imported `refmatrix` would need the dev interpreter, which a clone lacks (bug-253).

    bug-362 (2026-11-29): the checker runs under `-I -S` (no site-packages, no PYTHON* env), so
    any non-stdlib import fails whatever that `python3` has installed. Before, the kill relied on
    the system `python3` lacking pyroaring, and the test compared resolved binaries: a venv's
    python resolves to its base, so with MacPorts first on PATH (Q122 = b) the two were the same
    file and the test failed with nothing wrong."""
    import tests.gmd_gate_tree as gt
    root = _gate_tree("l31p", venv=False)
    try:
        assert not (root / ".venv-eval").exists()
        wrapper = (root / "scripts" / "lint-gmd.sh").read_text().splitlines()
        # The line that RUNS it: an interpreter, then "$LEDGER" (not its `-f` test).
        runs = [m.group(1) for m in (re.match(r'\s*(\S+)\s+"\$LEDGER"\s', l) for l in wrapper)
                if m]
        assert runs == ["python3"], f"the ledger step must run once, under python3: {runs!r}"
        path = _path_without_dev_interpreter()
        py = shutil.which("python3", path=path)
        assert py, f"no python3 on PATH outside {sys.prefix}"
        env = dict(gt.gate_env(), PATH=path)
        r = subprocess.run([py, "-I", "-S", str(root / "scripts" / "check-ledger-anchors.py"),
                            "workflow/"],
                           capture_output=True, text=True, cwd=root, env=env, timeout=60)
        out = _out(r)
        assert "Traceback" not in r.stderr, f"the step needs more than {py}:\n{out}"
        assert r.returncode == 1, out
        assert [(f["path"], f["code"]) for f in _findings(r)] == [
            ("workflow/bullshit/archive.md", "ledger-no-anchor")], out
    finally:
        shutil.rmtree(root)
