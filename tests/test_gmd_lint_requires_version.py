"""A missing `gmd:` key is an ERROR, not a warning.

As a warning it was a gate that could not fail. A file without the key is never
recognized as GMD, so NONE of its anchors, wikilinks or `rel:` edges are
checked — and `scripts/lint-gmd.sh` reported success the whole time. Nine
in-scope docs had drifted out of the graph that way (seven under `eval/`, the
curator log, the bullshit ledger index), found 2026-10-02 by counting rather than
by any gate.

This is the same shape the ledger filed as "a linter which reports malformed
constructs cannot report ABSENT ones" (`impression_bsd_renderer_destroys_payload`,
where `tools/gmd/lint.py` gave 0 errors on a document whose entire edge set had
been deleted, because `[[]]` is not a wikilink). The fix is to make the file
declare itself.

Genuinely-flat files opt out IN THE FILE with a reason, so the exemption is
visible where a reader will be.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

LINTER = Path(__file__).resolve().parents[1] / "tools" / "gmd" / "lint.py"


def _lint(*paths: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(LINTER), *[str(p) for p in paths]],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def _write(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body)
    return p


GOOD = '''---
gmd: "0.1"
id: fixture-good
title: "A GMD doc"
tags: [test]
---

# A GMD doc {#root}

Body.
'''


def test_a_gmd_doc_passes(tmp_path):
    rc, out = _lint(_write(tmp_path, "good.md", GOOD))
    assert rc == 0, out
    assert "no-gmd-version" not in out, out


def test_no_frontmatter_at_all_is_an_error(tmp_path):
    """The case that let seven `eval/` docs drift."""
    rc, out = _lint(_write(tmp_path, "plain.md", "# Just markdown\n\nBody.\n"))
    assert rc != 0, out
    assert "no-gmd-version" in out and "error" in out, out


def test_frontmatter_without_the_gmd_key_is_an_error(tmp_path):
    rc, out = _lint(_write(tmp_path, "fm.md", "---\nid: x\ntitle: \"X\"\n---\n\n# X\n"))
    assert rc != 0, out
    assert "no-gmd-version" in out and "error" in out, out


def test_the_error_says_what_is_lost_and_how_to_opt_out(tmp_path):
    """A gate that fires without saying why trades one silence for another."""
    rc, out = _lint(_write(tmp_path, "plain.md", "# X\n"))
    assert "not checked" in out.lower() or "not recognized" in out.lower(), out
    assert "not-gmd" in out, f"the opt-out is not discoverable from the error: {out!r}"


def test_a_reasoned_opt_out_passes(tmp_path):
    body = ("<!-- not-gmd: flat one-row-per-entry index -->\n"
            "# A flat index\n\n- a\n- b\n")
    rc, out = _lint(_write(tmp_path, "INDEXY.md", body))
    assert rc == 0, out
    assert "no-gmd-version" not in out, out


def test_an_opt_out_with_no_reason_is_an_error(tmp_path):
    """An unexplained exemption is how drift hides. The marker must say why."""
    rc, out = _lint(_write(tmp_path, "bare.md", "<!-- not-gmd: -->\n# X\n"))
    assert rc != 0, out
    assert "not-gmd-no-reason" in out, out


def test_the_opt_out_must_be_on_line_one(tmp_path):
    """Buried in the body it is neither visible to a reader nor to the gate."""
    body = "# X\n\n<!-- not-gmd: too late to count -->\n"
    rc, out = _lint(_write(tmp_path, "late.md", body))
    assert rc != 0, out
    assert "no-gmd-version" in out, out


def test_memory_index_keeps_its_by_name_exemption(tmp_path):
    """MEMORY.md is GENERATED (bug-042); the generator would have to learn to
    emit the marker, so its exemption stays by name."""
    rc, out = _lint(_write(tmp_path, "MEMORY.md", "- [A](a.md) — hook\n"))
    assert rc == 0, out
    assert "no-gmd-version" not in out, out


# ---- the repo's own tree must satisfy the gate it ships -------------------

GMD_MEMDIR = Path(__file__).resolve().parents[1] / "scripts" / "gmd_memdir.py"


def load_gmd_memdir():
    """`scripts/gmd_memdir.py`, the ONE resolver of the memory dir `scripts/lint-gmd.sh` scans
    (T0.1' R1.4, bug-155's residual). Loaded from the checkout under test by path, so the tests
    exercise this tree's copy. Interface the tests pin:

    - `resolve_memdir(root, home) -> (Path | None, str)`: the chosen memory dir (or None) and the
      one stderr line the script prints (falsy when the own-slug dir is the one used);
    - `slug(path) -> str`: the `~/.claude/projects/<slug>` name of a checkout path, so no test
      keeps a copy of the slug rule to build its decoy home (a third copy is what R1.4 removes).
    """
    assert GMD_MEMDIR.is_file(), (
        f"{GMD_MEMDIR} does not exist: there is no single memory-dir resolver; the slug and "
        "origin logic still lives in two copies, scripts/lint-gmd.sh and this test file "
        "(T0.1' R1.4)")
    import importlib.util
    spec = importlib.util.spec_from_file_location("gmd_memdir", GMD_MEMDIR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def reason_text(line: str) -> str:
    """`line` with every absolute path removed, so a reason word (`empty`, `absent`, `cycle`, …)
    is read from the words the resolver wrote, never from a path that happens to hold it (a
    pytest tmp dir is named after its test: `test_an_empty_…0`, `test_a_cycle_…0`)."""
    import re
    return re.sub(r"/[^\s;,()'\"]+", " ", line)


def gate_note_lines(r: "subprocess.CompletedProcess", root: Path, slug: str) -> list:
    """The memory-dir lines of one `scripts/lint-gmd.sh` run: stderr lines that are not a lint
    finding and name this checkout (its path, or its slug inside its own memory-dir path) with
    one of R1.4's reason words. R1.4: whenever the own-slug dir is not the one used, the script
    prints ONE such line, naming every checkout tried, in order, each `absent` or `empty`."""
    out = []
    for line in r.stderr.splitlines():
        if ": error" in line or ": warning" in line:
            continue
        words = reason_text(line)
        if (str(root) in line or slug in line) and ("absent" in words or "empty" in words):
            out.append(line)
    return out


def dangling_summary(r: "subprocess.CompletedProcess") -> str:
    """Count and first lines of the run's `dangling-doc` errors, for a failure message (R0.2:
    a failure is quoted by its E lines, here by count and first lines)."""
    lines = [l for l in (r.stdout + r.stderr).splitlines() if "error: [dangling-doc]" in l]
    return (f"exit {r.returncode}; {len(lines)} dangling-doc error(s); first:\n"
            + "\n".join(lines[:5]))


def assert_gate_ran(r: "subprocess.CompletedProcess") -> None:
    """First clause of `assert_gate_ran_clean`, on its own: the gate RAN (it did not stop on a
    missing precondition with exit 2). T0.1' AC-1.5 (ch-bsd r1 M1): every test that runs the
    script asserts this BEFORE anything else, so a no-venv clone fails on this message (bug-253's
    E line) and never on a later, unlisted one."""
    out = r.stdout + r.stderr
    missing = [l for l in out.splitlines() if "not found at" in l]
    assert r.returncode != 2 and not missing, (
        f"scripts/lint-gmd.sh did not run its checks (exit {r.returncode}); a missing "
        "precondition is a failure, not a clean tree:\n" + out[-2000:])


def assert_gate_ran_clean(r: "subprocess.CompletedProcess") -> None:
    """The verdict of one `scripts/lint-gmd.sh` run on a tree that must be clean. Shared with
    tests/test_bug230_repo_scope_gate.py, which feeds it a gate whose parity step crashed.

    bug-179 audit s1 (2026-11-09): the gate exits 2 on a missing precondition (no linter, no
    parity script, no `.venv-eval` dev interpreter) BEFORE lint runs, printing no ": error"
    line -- so a test that only counted error lines passed in 0.13 s while nothing was linted.
    Exit 2 is the script's and lint's usage/precondition code, never a lint verdict (0/1), so it
    means the gate did not run. Assert that FIRST: a gate that did not run is a failure with its
    own message, never a clean tree.

    bug-230 (2026-11-14): exit 0 is the ONLY clean verdict. Rejecting exit 2 alone let a gate
    whose parity step was killed (the sandbox's exit 86, no `: error` line) pass as clean.

    31.4 (2026-11-29): the gate runs lint `--strict`, so a warning fails it too. Warnings are
    named as warnings before the exit check, which would otherwise call a strict failure a
    crashed step."""
    out = r.stdout + r.stderr
    assert_gate_ran(r)
    errors = [l for l in out.splitlines() if ": error" in l]
    assert not errors, "in-scope GMD errors:\n" + "\n".join(errors[:20])
    warns = [l for l in out.splitlines() if ": warn: [" in l]
    assert not warns, (f"in-scope GMD warnings ({len(warns)}; the gate runs lint --strict, "
                       "task 31.4):\n" + "\n".join(warns[:20]))
    assert r.returncode == 0, (
        f"scripts/lint-gmd.sh exited {r.returncode} with no `: error` or `: warn:` line: a step "
        "did not complete (crashed, killed, or a usage error), which is a failure, not a clean "
        "tree:\n" + out[-2000:])


# ---- task 35.0 D7: branch-aware lint (L536's fold, settled by L556) ---------------------------
#
# `lint.py --against REF` resolves cross-doc links against the tree that merging REF into HEAD
# would give (`git merge-tree --write-tree`), and `scripts/lint-gmd.sh` picks REF: the target
# repo (the end of the local origin chain, `gmd_memdir.py --target`) fetched into the private ref
# `refs/gmd-lint/target`. bug-249's shape: a summary on a branch cites a report master gained
# after the branch's base. Every fixture is a real git repo under a short `mkdtemp()` root; there
# is no fake git and no live store (`task-35.0-gmd-0-2` `#d7-acs`).

import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402

import rmx_sandbox  # noqa: E402  (task-29.4 #r5: test roots live under the sandbox root)

_GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
            "GIT_CONFIG_NOSYSTEM": "1"}
_ISSUE = re.compile(r"^(?P<path>.+?):(?P<line>\d+): (?P<sev>error|warn): \[(?P<code>[^\]]+)\] "
                    r"(?P<msg>.*)$", re.M)


def _g(cwd: Path, *args: str, ok: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                       env={**os.environ, **_GIT_ENV}, timeout=60)
    if ok:
        assert r.returncode == 0, f"fixture: git {' '.join(args)} in {cwd}:\n{r.stderr}"
    return r


def _gd(doc_id: str, body: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\n{body}")


def _commit(repo: Path, files: dict, msg: str, *, rm: tuple = ()) -> None:
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        _g(repo, "add", rel)
    for rel in rm:
        _g(repo, "rm", "-q", rel)
    _g(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def short_base():
    base = Path(rmx_sandbox.short_root("d7-")).resolve()
    yield base
    shutil.rmtree(base, ignore_errors=True)


def _repo(base: Path, name: str = "r") -> Path:
    r = base / name
    r.mkdir()
    _g(r, "init", "-q", "-b", "master")
    return r


def _lint_in(cwd: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LINTER), *map(str, args)], capture_output=True,
                          text=True, cwd=cwd, env={**os.environ, **_GIT_ENV}, timeout=120)


def _iss(r: subprocess.CompletedProcess) -> list:
    return [m.groupdict() for m in _ISSUE.finditer(r.stdout + r.stderr)]


def _bug249(base: Path) -> Path:
    """master gains `bsd-r.md` with `{#f1}` after the branch's base; the branch's summary links
    `[[bsd-r]]` and `[[bsd-r#f1]]`. Returns the repo, on the branch."""
    r = _repo(base)
    _commit(r, {"a.md": _gd("a", "A.\n")}, "base")
    _g(r, "checkout", "-q", "-b", "task")
    _commit(r, {"summary.md": _gd("summary", "Cites [[bsd-r]] and [[bsd-r#f1]].\n")}, "summary")
    _g(r, "checkout", "-q", "master")
    _commit(r, {"bsd-r.md": _gd("bsd-r", "## F1 {#f1}\n\nFinding.\n")}, "report")
    _g(r, "checkout", "-q", "task")
    return r


def test_against_resolves_a_link_to_a_doc_only_on_the_target(short_base):
    """L1: `lint.py --against master` exits 0 on bug-249's shape and its summary says
    `+1 ~0 -0 docs, 2 refs resolved only there`; without the flag, exit 1 with `dangling-doc`."""
    r = _bug249(short_base)
    p = _lint_in(r, "--against", "master", r)
    o = p.stdout + p.stderr
    assert p.returncode == 0, o
    assert re.search(r"against master [0-9a-f]{12}: \+1 ~0 -0 docs, 2 refs resolved only there",
                     o), o
    p = _lint_in(r, r)
    assert p.returncode == 1 and "dangling-doc" in {i["code"] for i in _iss(p)}, p.stdout


def test_against_resolves_against_the_merge_result(short_base):
    """L2 (Q319 = a): the merge result, not the union (mutant 21): `x` (the branch deleted it)
    and `y` (master deleted it) are `dangling-doc`; `z#a` (master removed the anchor) is
    `dangling-anchor`; `z#b` (master added it) and `w#c` (an uncommitted edit) resolve."""
    r = _repo(short_base)
    _commit(r, {"x.md": _gd("x", "X.\n"), "y.md": _gd("y", "Y.\n"),
                "z.md": _gd("z", "## A {#a}\n\nA.\n"), "w.md": _gd("w", "W.\n")}, "base")
    _g(r, "checkout", "-q", "-b", "task")
    links = ["[[x]]", "[[y]]", "[[z#a]]", "[[z#b]]", "[[w#c]]"]
    _commit(r, {"s.md": _gd("s", "".join(f"- {ln}\n" for ln in links))}, "links", rm=("x.md",))
    _g(r, "checkout", "-q", "master")
    _commit(r, {"z.md": _gd("z", "## B {#b}\n\nB.\n")}, "z", rm=("y.md",))
    _g(r, "checkout", "-q", "task")
    (r / "w.md").write_text(_gd("w", "## C {#c}\n\nC.\n"))  # uncommitted
    p = _lint_in(r, "--against", "master", r)
    text = (r / "s.md").read_text().splitlines()
    line_of = {ln: text.index(f"- {ln}") + 1 for ln in links}
    got = {(int(i["line"]), i["code"]) for i in _iss(p) if Path(i["path"]).name == "s.md"}
    want = {(line_of["[[x]]"], "dangling-doc"), (line_of["[[y]]"], "dangling-doc"),
            (line_of["[[z#a]]"], "dangling-anchor")}
    assert got == want, f"s.md issues {sorted(got)}, want {sorted(want)}:\n{p.stdout}{p.stderr}"


def test_against_refuses_what_it_cannot_use(short_base):
    """L3 (Q321 = a): a REF that does not resolve and a cwd outside any checkout exit 2 naming
    the cause; a conflict in a GMD path gives the working tree's verdict, a stderr line naming the
    path, and a summary saying `off (conflict)` (mutant 23)."""
    r = _bug249(short_base)
    p = _lint_in(r, "--against", "no-such-ref", r)
    assert p.returncode == 2 and "no-such-ref" in p.stdout + p.stderr, p.stdout + p.stderr
    outside = short_base / "outside"
    outside.mkdir()
    (outside / "d.md").write_text(_gd("d", "D.\n"))
    p = _lint_in(outside, "--against", "master", outside / "d.md")
    assert p.returncode == 2 and "checkout" in (p.stdout + p.stderr).lower(), p.stdout + p.stderr

    c = _repo(short_base, "c")
    _commit(c, {"k.md": _gd("k", "Line one.\n"), "a.md": _gd("a", "See [[nosuch]].\n")}, "base")
    _g(c, "checkout", "-q", "-b", "task")
    _commit(c, {"k.md": _gd("k", "Line from the branch.\n")}, "branch side")
    _g(c, "checkout", "-q", "master")
    _commit(c, {"k.md": _gd("k", "Line from master.\n")}, "master side")
    _g(c, "checkout", "-q", "task")
    plain = _lint_in(c, c)
    p = _lint_in(c, "--against", "master", c)
    assert p.returncode == plain.returncode, (plain.returncode, p.stdout + p.stderr)
    conflict = [ln for ln in p.stderr.splitlines() if "k.md" in ln and ": error" not in ln
                and ": warn" not in ln]
    assert conflict, f"no stderr line names the conflicted path:\n{p.stderr}"
    assert "against master: off (conflict)" in p.stderr, p.stderr


def _gate_dev_tree(base: Path, branch: str = "master") -> Path:
    """A `gmd_gate_tree` checkout made a real git repo: the dev tree."""
    from tests import gmd_gate_tree
    dev = gmd_gate_tree.build(into=_mkdir(base / "dev"), ledger=True)
    _g(dev, "init", "-q", "-b", branch)
    (dev / "src").symlink_to(REPO_ROOT / "src")
    _g(dev, "add", "-A")
    _g(dev, "commit", "-q", "-m", "gate tree")
    return dev


def _mkdir(p: Path) -> Path:
    p.mkdir(parents=True)
    return p


REPO_ROOT = Path(__file__).resolve().parents[1]


def _clone(src: Path, dst: Path) -> Path:
    r = subprocess.run(["git", "clone", "-q", str(src), str(dst)], capture_output=True,
                       text=True, env={**os.environ, **_GIT_ENV}, timeout=120)
    assert r.returncode == 0, r.stderr
    return dst


def _gate(cwd: Path, home: Path, **extra) -> subprocess.CompletedProcess:
    from tests import gmd_gate_tree
    env = {**gmd_gate_tree.gate_env(dev_python=True), **_GIT_ENV, "HOME": str(home), **extra}
    return subprocess.run(["bash", str(cwd / "scripts" / "lint-gmd.sh")], capture_output=True,
                          text=True, cwd=cwd, env=env, timeout=600)


def _refs(repo: Path) -> str:
    return _g(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads",
              "refs/remotes").stdout


SUMMARY = "workflow/summary.md"
REPORT = "workflow/bsd-r.md"


def _clones_citing_a_new_report(base: Path, dev_branch: str = "master"):
    dev = _gate_dev_tree(base, dev_branch)
    c1 = _clone(dev, base / "c1")
    c2 = _clone(c1, base / "c2")
    _commit(dev, {REPORT: _gd("bsd-r", "## F1 {#f1}\n\nFinding.\n")}, "report")
    for c in (c1, c2):
        _g(c, "checkout", "-q", "-b", "task")
        _commit(c, {SUMMARY: _gd("summary", "Cites [[bsd-r]] and [[bsd-r#f1]].\n")}, "summary")
    home = _mkdir(base / "home")
    return dev, c1, c2, home


def test_the_gate_lints_a_clone_branch_against_the_dev_tree(short_base):
    """L4 (Q320 = a), through `scripts/lint-gmd.sh`: in a clone and a clone of that clone, the
    branch citing a report the dev tree's master gained after both clones exist passes; stderr
    names the target repo and REF; `refs/gmd-lint/target` equals the dev tree's master; no branch
    or `origin/*` ref moves (mutant 22); on the dev tree's master no `--against` is passed
    (mutant 24)."""
    dev, c1, c2, home = _clones_citing_a_new_report(short_base)
    master = _g(dev, "rev-parse", "master").stdout.strip()
    for c in (c1, c2):
        before = _refs(c)
        r = _gate(c, home)
        assert_gate_ran(r)
        assert r.returncode == 0, f"{c.name}: exit {r.returncode}\n{r.stdout}{r.stderr}"[-3000:]
        assert str(dev) in r.stderr and "refs/gmd-lint/target" in r.stderr, r.stderr[-2000:]
        assert _g(c, "rev-parse", "refs/gmd-lint/target").stdout.strip() == master
        assert _refs(c) == before, f"{c.name}: a branch or origin/* ref moved"
    r = _gate(dev, home)
    assert_gate_ran(r)
    assert r.returncode == 0 and "against" not in r.stdout + r.stderr, r.stdout + r.stderr


def test_the_gate_falls_back_loudly(short_base):
    """L5: `GMD_LINT_AGAINST=` (empty), a target repo with no `master` and a target the fetch
    cannot read each print one stderr line naming why, and the verdict is lint's without
    `--against` (here: `dangling-doc`, exit 1) (mutant 25)."""
    dev, c1, _c2, home = _clones_citing_a_new_report(short_base / "a")
    cases = [("empty-env", c1, {"GMD_LINT_AGAINST": ""}, "GMD_LINT_AGAINST")]
    dev_b, c1_b, _x, home_b = _clones_citing_a_new_report(_mkdir(short_base / "b"),
                                                          dev_branch="trunk")
    cases.append(("no-master", c1_b, {}, "master"))
    dev_c, c1_c, _y, home_c = _clones_citing_a_new_report(_mkdir(short_base / "c"))
    cases.append(("unreadable", c1_c, {}, "fetch"))
    objects = dev_c / ".git" / "objects"
    for name, clone, extra, word in cases:
        if name == "unreadable":
            objects.chmod(0)
        try:
            r = _gate(clone, home, **extra)
        finally:
            objects.chmod(0o755)
        assert_gate_ran(r)
        notes = [ln for ln in r.stderr.splitlines() if word in ln and ": error" not in ln]
        assert len(notes) == 1, f"{name}: want one stderr line naming {word!r}:\n{r.stderr}"
        assert r.returncode == 1 and "[dangling-doc]" in r.stdout + r.stderr, (
            f"{name}: not lint's verdict without --against:\n{r.stdout[-2000:]}")


def test_the_target_walk_is_the_memdir_walk(short_base):
    """L6: `gmd_memdir.py --target` prints the dev tree for the dev tree, a clone and a clone of
    a clone; a cycle and the 5-origin bound stop the walk and are named (mutant 26)."""
    def target(root: Path) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(GMD_MEMDIR), "--target", str(root)],
                              capture_output=True, text=True, timeout=60,
                              env={**os.environ, **_GIT_ENV})
    dev = _repo(short_base, "dev")
    _commit(dev, {"a.md": _gd("a", "A.\n")}, "base")
    c1 = _clone(dev, short_base / "c1")
    c2 = _clone(c1, short_base / "c2")
    for root in (dev, c1, c2):
        r = target(root)
        assert r.returncode == 0 and Path(r.stdout.strip()).resolve() == dev.resolve(), (
            f"{root.name}: {r.returncode}\n{r.stdout}{r.stderr}")
    a = _repo(short_base, "cy-a")
    _commit(a, {"a.md": _gd("a", "A.\n")}, "base")
    b = _clone(a, short_base / "cy-b")
    _g(a, "remote", "add", "origin", str(b))
    r = target(a)
    assert "cycle" in r.stderr, r.stderr
    chain = [_repo(short_base, "h0")]
    _commit(chain[0], {"a.md": _gd("a", "A.\n")}, "base")
    for i in range(1, 7):
        chain.append(_clone(chain[-1], short_base / f"h{i}"))
    r = target(chain[-1])
    assert "bound" in r.stderr, r.stderr
    assert Path(r.stdout.strip() or "/nonexistent").resolve() != chain[0].resolve(), r.stdout
