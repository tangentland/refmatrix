"""bug-417 (bsd-0900 confirm 0900-c-B1, 2026-11-30): every repo-wide guard carries the
`repo_guard` mark, so the lane scripts run it in every verify set.

The verify set's repo-wide guards were a hand list of nine names in the `lane-verify` skill.
`test_plan7_10_remedy_r4`'s getsource guard was not on it, so fix-0900-b2's verify never ran it
and master went red at the merge (bug-416); h1c2-r1-S3 (`test_template_versions`) was the first
sighting, fixed by adding one name. Now a guard carries `@pytest.mark.repo_guard` (or its file a
`pytestmark` holding it), `scripts/lane-local.sh` and `scripts/lane-mini.sh` add every marked
test to every run (`scripts/repo-guards.py`), and this census fails a test that reads the tree
without the mark.

What the census sees (`scanner_nodes`): a test that lists a directory of the repo's own tree
(`glob`, `rglob`, `iterdir`, `walk`, `os.listdir`, `glob.glob`) whose path's root operand is the
repo (`__file__`, a name assigned from it, a relative `src/` / `tests/` / `workflow/` / `docs/`
path, the `refmatrix` package's resources), in its body or through a function it calls, the path
passed down as an argument or a default. A guard of another form (a committed file compared with
its render, a registry read) is marked by its author; the nine files the skill named carry the
mark on the file.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _rg():
    spec = importlib.util.spec_from_file_location("repo_guards", REPO / "scripts" / "repo-guards.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tests_tree() -> "dict[str, str]":
    """{tests/...py: text}, nested test packages included (29.5's tests/<module>/ layout)."""
    return {p.relative_to(REPO).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted((REPO / "tests").rglob("*.py"))
            if not {"fixtures", "sandbox_site", "__pycache__"} & set(p.parts)}


@pytest.mark.repo_guard
def test_every_repo_wide_scanner_carries_the_repo_guard_mark():
    """The census over this checkout's tests/: no test that lists the repo's tree is unmarked.
    `fbc1ad46`: 64 scanners and none marked, `test_plan7_10_remedy_r4`'s guard among them."""
    rg = _rg()
    files = _tests_tree()
    scanners = rg.scanner_nodes(files)
    assert "tests/test_plan7_10_remedy_r4.py::" \
        "test_no_test_reinterprets_a_loaded_code_object_against_an_edited_file" in scanners, (
        "the census no longer sees the guard bug-416 was about: it reads too little")
    unmarked = rg.unmarked_scanners(files)
    assert not unmarked, (
        f"{len(unmarked)} test(s) read the repo's tree without @pytest.mark.repo_guard, so no "
        "lane run is sure to carry them (bug-417); mark each, or its file's pytestmark:\n"
        + "\n".join(f"{n}  ({w})" for n, w in sorted(unmarked.items())))


_HEAD = "from pathlib import Path\nimport pytest\nREPO = Path(__file__).resolve().parents[1]\n"
_PLANTS = {
    "unmarked-walk": ({"tests/test_planted.py": _HEAD + (
        "def test_walks():\n    assert list((REPO / 'src').rglob('*.py'))\n")},
        ["tests/test_planted.py::test_walks"]),
    "unmarked-relative-path": ({"tests/test_planted.py": _HEAD + (
        "def test_walks():\n    assert list(Path('workflow').glob('*.md'))\n")},
        ["tests/test_planted.py::test_walks"]),
    "unmarked-through-a-support-module": ({
        "tests/planted_support.py": _HEAD + (
            "SRC = REPO / 'src'\n\ndef sources(root=SRC):\n    return sorted(root.rglob('*.py'))\n"),
        "tests/test_planted.py": "from tests import planted_support as ps\n\n"
                                 "def test_walks():\n    assert ps.sources()\n"},
        ["tests/test_planted.py::test_walks"]),
    "unmarked-path-passed-down": ({"tests/test_planted.py": _HEAD + (
        "def _scan(root):\n    return [p for p in root.iterdir()]\n\n"
        "def test_walks():\n    assert _scan(REPO / 'docs')\n"
        "def test_walks_a_copy(tmp_path):\n    assert _scan(tmp_path) == []\n")},
        ["tests/test_planted.py::test_walks"]),
    "marked-test": ({"tests/test_planted.py": _HEAD + (
        "@pytest.mark.repo_guard\ndef test_walks():\n"
        "    assert list((REPO / 'src').rglob('*.py'))\n")}, []),
    "marked-file": ({"tests/test_planted.py": _HEAD + (
        "pytestmark = pytest.mark.repo_guard\n\n"
        "def test_walks():\n    assert list((REPO / 'src').rglob('*.py'))\n")}, []),
    "tmp-and-fixtures-walks": ({"tests/test_planted.py": _HEAD + (
        "def test_tmp(tmp_path):\n    assert not list(tmp_path.glob('*'))\n"
        "def test_fixtures():\n    assert list((REPO / 'tests' / 'fixtures').glob('*'))\n"
        "def test_copies(tmp_path):\n    for p in (REPO / 'tests').iterdir():\n"
        "        shutil.copy2(p, tmp_path)\n")}, []),
}


@pytest.mark.parametrize("case", list(_PLANTS))
def test_the_census_flags_a_planted_unmarked_scanner(case):
    """The census's must-fail cases on planted modules: an unmarked walk of the tree (by a
    rooted name, by a relative path, through a support module's default, through a parameter)
    is flagged; a marked test, a marked file, and walks of a tmp dir, of fixtures or to copy a
    sandbox are not."""
    files, want = _PLANTS[case]
    assert sorted(_rg().unmarked_scanners(files)) == want


def test_the_lane_helper_lists_the_marked_guards_a_run_does_not_name(tmp_path):
    """`scripts/repo-guards.py <repo> <sha> <args>`, the lane scripts' one source: at a commit it
    prints the run's kind, then each marked node (a test, or a marked file) the args do not
    already select, and nothing for a node of a file or directory the args name. Amendment 3:
    a run that names no whole file or directory at the sha (node ids only; an option's value is
    not a file) is `node-only` and gets no guard; one file beside node ids makes it a `file`
    run."""
    import subprocess
    import sys
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_g.py").write_text(
        "import pytest\n\n@pytest.mark.repo_guard\ndef test_guard():\n    pass\n\n"
        "def test_other():\n    pass\n")
    (repo / "tests" / "test_f.py").write_text(
        "import pytest\npytestmark = pytest.mark.repo_guard\n\ndef test_one():\n    pass\n")
    (repo / "tests" / "test_plain.py").write_text("def test_plain():\n    pass\n")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
           "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "x"], check=True)
    sha = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True,
                         check=True).stdout.strip()

    def run(*args):
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "repo-guards.py"), str(repo),
                            sha, *args], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout.split()

    assert run("tests/test_plain.py") == ["file", "tests/test_f.py",
                                          "tests/test_g.py::test_guard"]
    assert run("-x", "tests/test_g.py") == ["file", "tests/test_f.py"]
    assert run("tests/") == ["file"]
    assert run("tests/test_plain.py::test_plain", "-k", "plain") == ["node-only"]
    assert run("tests/test_plain.py::test_plain[a-1]") == ["node-only"]
    assert run("tests/test_plain.py::test_plain", "tests/test_f.py") == [
        "file", "tests/test_g.py::test_guard"]
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "repo-guards.py"), str(repo),
                        "0" * 40, "tests/test_plain.py"], capture_output=True, text=True)
    assert r.returncode == 1 and "repo-guards:" in r.stderr, (r.returncode, r.stderr)
