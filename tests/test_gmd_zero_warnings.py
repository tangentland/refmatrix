"""Task 31.4 (plan-31): zero standing lint warnings; every warning class fails this repo's gate.

WHY (2026-11-15, `f3a508f`). `./scripts/lint-gmd.sh` exited 0 and printed 89 warnings (93 at
`be32c1f3`). Nobody read them, so a ninetieth would not have been read either. A missing `gmd:`
key went the same way until it was made an error (tests/test_gmd_lint_requires_version.py: "as a
warning it was a gate that could not fail"). Each of the four warning classes named a real defect
(plan-31 D8, ruling L125): a mistyped memory type changes what recall hides, a mistyped verb is a
linkage nobody meant, a `rel:` line whose target is not a link is an edge that lands nowhere, and
a stem several docs share binds a link to whichever doc was read first.

The fix is one opt-in flag in the linter, `--strict` (any warning exits 1, and the summary line
ends `(strict: warnings fail)`), which `scripts/lint-gmd.sh` passes. The single-file lint the
user-level memory hook runs, and every other project, keep today's behaviour (AC-7). The linter
is the upstream GMD linter, vendored byte for byte (plan-31 D10, Q37 = a).

Spec: task-31.4-retire-standing-warnings `#ac-2` to `#ac-5` and `#ac-7`. AC-1, the real gate on
the real tree, is `test_the_repo_gate_reports_zero_warnings` in
tests/test_gmd_lint_requires_version.py (a `devtree`-tier file: it reads the real home's memory
dir), so this file stays on the lanes.
"""
from __future__ import annotations

import ast
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LINTER = REPO / "tools" / "gmd" / "lint.py"
SUMMARY_RE = re.compile(r"^gmd lint: \d+ files, \d+ GMD docs, (?P<errors>\d+) errors, "
                        r"(?P<warnings>\d+) warnings .*$", re.M)
STRICT_SUFFIX = "(strict: warnings fail)"


def warn_classes(source: str) -> set:
    """Every rule id `source` (a linter's text) emits with a LITERAL warn severity: each
    `Issue(<path>, <line>, "warn", "<id>", …)` call, positional or keyword (spec `#ac-3`). The
    phase-2 cross-doc misses (`dangling-doc`, `dangling-anchor`) pass their severity in a
    variable: they warn only on a single-file lint and are errors at the repository gate."""
    out = set()
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Issue"):
            continue
        args = {i: a for i, a in enumerate(node.args)}
        kw = {k.arg: k.value for k in node.keywords}
        sev, code = args.get(2, kw.get("severity")), args.get(3, kw.get("code"))
        if (isinstance(sev, ast.Constant) and sev.value == "warn"
                and isinstance(code, ast.Constant) and isinstance(code.value, str)):
            out.add(code.value)
    return out


def _doc(doc_id: str, body: str = "Body.\n", *, meta: str = "") -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [fixture]\n{meta}---\n\n'
            f"# {doc_id} {{#root}}\n\n{body}")


def _memory(doc_id: str, mtype: str, body: str = "Body.\n") -> str:
    """A memory file in the shape MEMORY-RULES `#frontmatter` gives (and handoff.py writes for a
    save-state): `metadata.node_type: memory`, `metadata.type: <mtype>`."""
    return _doc(doc_id, body, meta=("metadata:\n  node_type: memory\n"
                                    f"  type: {mtype}\n  created: 2026-11-29\n"))


# One must-fail fixture per warn class: files (relative to a tree root) holding exactly ONE
# instance of the class and nothing else the linter reports. AC-3 fails on a warn class with no
# entry here, so a class added to the linter later cannot arrive unproven (mutation M6).
WARN_FIXTURES = {
    "unknown-memory-type": {
        "docs/fixture-mistyped.md": _memory("fixture-mistyped", "feedbak"),
    },
    "unknown-verb": {
        "docs/fixture-verb.md": _doc("fixture-verb", "rel: depnds-on -> [[#root]]\n"),
    },
    "rel-target-shape": {
        "docs/fixture-shape.md": _doc("fixture-shape", "rel: related-to -> `fixture-other`\n"),
    },
    "ambiguous-stem": {
        "docs/one/shared.md": _doc("fixture-shared-one"),
        "docs/two/shared.md": _doc("fixture-shared-two"),
        "docs/fixture-linker.md": _doc("fixture-linker", "See [[shared]].\n"),
    },
}

WARN_CLASSES = sorted(warn_classes(LINTER.read_text(encoding="utf-8")))


def _write(root: Path, files: dict) -> None:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def _lint(*args) -> "tuple[int, str, str]":
    """The vendored linter on `args`: (exit, every output line, the summary line)."""
    r = subprocess.run([sys.executable, str(LINTER), *map(str, args)], capture_output=True,
                       text=True, timeout=60)
    out = r.stdout + r.stderr
    m = SUMMARY_RE.search(r.stderr)
    assert m, f"no `gmd lint:` summary line (exit {r.returncode}):\n{out}"
    return r.returncode, out, m.group(0)


def _warn_lines(out: str) -> list:
    return [l for l in out.splitlines() if ": warn: [" in l]


# ---- the gate: the real wrapper in a tree built by tests/gmd_gate_tree.py -------------------


def _gate_tree(prefix: str, files: dict) -> Path:
    """The gate (task 31.3 R6) plus one clean doc per scope root and `files`."""
    import tests.gmd_gate_tree as gt
    root = gt.build(prefix, venv=True, ledger=True)
    _write(root, {"CLAUDE.md": _doc("fixture-claude-md"),
                  ".claude/PROJECT_PROFILE.md": _doc("fixture-profile"),
                  "docs/index.md": _doc("fixture-docs-index"),
                  "eval/index.md": _doc("fixture-eval-index")})
    _write(root, files)
    return root


def _gate(root: Path) -> subprocess.CompletedProcess:
    import tests.gmd_gate_tree as gt
    return subprocess.run(["bash", str(root / "scripts" / "lint-gmd.sh")], capture_output=True,
                          text=True, cwd=root, env=gt.gate_env(), timeout=300)


def _out(r: subprocess.CompletedProcess) -> str:
    return f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"


def test_a_gate_tree_with_no_warning_passes_the_gate():
    """The control for AC-2: the tree every AC-2 case starts from passes the gate with zero
    warnings, so an AC-2 failure is its one planted instance and nothing else."""
    root = _gate_tree("w31c", {})
    try:
        r = _gate(root)
        out = _out(r)
        assert r.returncode == 0, out
        m = SUMMARY_RE.search(r.stderr)
        assert m and m.group("errors") == "0" and m.group("warnings") == "0", out
    finally:
        shutil.rmtree(root)


@pytest.mark.parametrize("cls", WARN_CLASSES)
def test_each_warning_class_fails_the_gate(cls):
    """AC-2 (M1, M2, M3): one instance of each warn class the linter has fails the real
    `scripts/lint-gmd.sh`. The lint step fails, and only it: parity and the ledger step pass."""
    files = WARN_FIXTURES.get(cls)
    assert files is not None, f"warn class {cls!r} has no fixture in WARN_FIXTURES (AC-3)"
    root = _gate_tree(f"w31{WARN_CLASSES.index(cls)}", files)
    try:
        r = _gate(root)
        out = _out(r)
        assert r.returncode == 1, (
            f"one `{cls}` warning did not fail the gate:\n{out}")
        assert f": warn: [{cls}]" in r.stdout, out
        assert ("lint-gmd: lint exit 1, anchor parity exit 0, ledger anchors exit 0"
                in r.stderr), f"the failure is not the lint step's alone:\n{out}"
    finally:
        shutil.rmtree(root)


# ---- the linter: the flag, the class list, the enum ------------------------------------------


def test_every_warn_class_has_a_must_fail_fixture(tmp_path):
    """AC-3 (M6): every rule id the linter emits with a literal warn severity has a fixture
    here, and the fixture is must-fail: linted alone with `--strict` it exits 1, and its one
    warning is that class. The reader is shown to see a planted fifth class first."""
    planted = LINTER.read_text(encoding="utf-8") + (
        '\n\ndef _planted(p):\n    return Issue(p, 1, "warn", "planted-class", "x")\n')
    assert "planted-class" in warn_classes(planted), "the warn-class reader misses a new class"
    assert len(WARN_CLASSES) >= 4, f"read only {WARN_CLASSES} out of {LINTER}: reader broken"
    missing = [c for c in WARN_CLASSES if c not in WARN_FIXTURES]
    assert not missing, f"warn classes with no must-fail fixture in WARN_FIXTURES: {missing}"
    not_failing = []
    for cls in WARN_CLASSES:
        tree = tmp_path / cls
        _write(tree, WARN_FIXTURES[cls])
        rc, out, _summary = _lint("--strict", tree)
        warns = _warn_lines(out)
        if rc != 1 or len(warns) != 1 or f"[{cls}]" not in warns[0]:
            not_failing.append(f"{cls}: exit {rc}, warnings {warns}")
    assert not not_failing, ("fixtures that are not must-fail under `lint.py --strict`:\n"
                             + "\n".join(not_failing))


def test_strict_exits_1_on_a_warning_and_says_so(tmp_path):
    """AC-4 (M2): `--strict` exits 1 on a doc whose only finding is a warning, and the summary
    line ends `(strict: warnings fail)`. A clean doc still exits 0 under the flag."""
    _write(tmp_path, WARN_FIXTURES["unknown-verb"])
    rc, out, summary = _lint("--strict", tmp_path / "docs" / "fixture-verb.md")
    assert rc == 1, out
    assert "warn: [unknown-verb]" in out and " 0 errors, 1 warnings" in summary, out
    assert summary.endswith(STRICT_SUFFIX), f"the summary does not say strict: {summary!r}"
    _write(tmp_path, {"clean.md": _doc("fixture-clean")})
    rc, out, summary = _lint("--strict", tmp_path / "clean.md")
    assert rc == 0, out
    assert " 0 errors, 0 warnings" in summary, out


def test_without_strict_a_warning_still_exits_0(tmp_path):
    """AC-4 (M8): without the flag a warning is reported and the exit is 0, as before 31.4."""
    _write(tmp_path, WARN_FIXTURES["unknown-verb"])
    rc, out, summary = _lint(tmp_path / "docs" / "fixture-verb.md")
    assert rc == 0, out
    assert "warn: [unknown-verb]" in out and " 0 errors, 1 warnings" in summary, out
    assert STRICT_SUFFIX not in summary, summary


def test_a_save_state_memory_type_is_known(tmp_path):
    """AC-5 (M4): `session/recall-state` is the type handoff.py writes on every save-state, so
    the linter's enum names it: such a memory file yields no finding, even under `--strict`."""
    p = tmp_path / "savestate_000000000000.md"
    p.write_text(_memory("savestate_000000000000", "session/recall-state"))
    rc, out, summary = _lint("--strict", p)
    assert "unknown-memory-type" not in out, out
    assert rc == 0 and " 0 errors, 0 warnings" in summary, out


def test_a_mistyped_memory_type_fails_strict(tmp_path):
    """AC-5 (M5): a mistyped type is still unknown, and fails under `--strict`."""
    p = tmp_path / "feedback_fixture.md"
    p.write_text(_memory("feedback_fixture", "feedbak"))
    rc, out, _summary = _lint("--strict", p)
    assert rc == 1, out
    assert "[unknown-memory-type]" in out and "feedbak" in out, out


def test_the_memory_hook_lint_of_an_unknown_verb_exits_0_with_one_warning(tmp_path):
    """AC-7 (M8), characterization: the user-level memory hook lints one memory file without
    `--strict` and counts `error:` lines. A memory with an undeclared verb exits 0 with one
    warning line there, as before 31.4; the repository gate is where it fails (Q105 = a)."""
    p = tmp_path / "feedback_fixture.md"
    p.write_text(_memory("feedback_fixture", "feedback", "rel: amended-by -> [[#root]]\n"))
    rc, out, summary = _lint(p)
    assert rc == 0, out
    warns = _warn_lines(out)
    assert len(warns) == 1 and "[unknown-verb]" in warns[0], out
    assert ": error:" not in out and STRICT_SUFFIX not in summary, out
