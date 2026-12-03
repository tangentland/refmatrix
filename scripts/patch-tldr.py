#!/usr/bin/env python3
"""scripts/patch-tldr.py: carry the llm-tldr module-alias call fix on the installed tldr.

POP row 1r, L461 / L463, bug-526. llm-tldr 1.5.2 `cross_file_calls._build_python_call_graph`
puts `import pkg.mod as m` in `module_imports` but `from pkg import mod [as m]` in `import_map`;
its `attr` branch (`m.func()`) reads only `module_imports`, so a call through a submodule bound
the second way gets no edge. The fix adds an `elif obj in import_map:` branch. The same fix is on
the upstream branch `fix-from-import-module-alias-calls`; this script keeps it on the installed
tldr until upstream ships it, and refuses (exit 2) when the anchor block moved.

  scripts/patch-tldr.py --check    exit 0 patched, 1 not patched, 2 the anchor block not found
  scripts/patch-tldr.py --apply    back up, patch, drop the package's __pycache__, verify

`--apply` copies `cross_file_calls.py` beside itself as `cross_file_calls.py.orig-<tldr version>`
(an existing backup is kept: it is the original), writes the patched file atomically, removes
that package's `__pycache__`, then verifies on a fixture project under a short `mkdtemp()` root by
running the installed `tldr warm` and reading the edge from `.tldr/cache/call_graph.json`. A
failed verification restores the backup (exit 3). Idempotent: an already patched file is left
alone (exit 0, no second backup).

The interpreter is found, in order, from `--package-dir` (no interpreter needed), `--tldr-python`,
or the shebang of `REFMATRIX_TLDR_BIN` / `tldr` on PATH. `--no-verify` skips the fixture run and
says so; it exists for a package dir that no installed `tldr` runs (the unit test's fake one).
Exit codes: 0 ok, 1 not patched (`--check`), 2 anchor not found, 3 verification failed (the
backup was restored), 4 the tldr install could not be located or the file could not be written.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TARGET = "cross_file_calls.py"

# The unpatched block, from the `module_imports` check to the next branch of the call-type chain.
ANCHOR = """\
                        if obj in module_imports:
                            module = module_imports[obj]
                            simple_module = module.split('.')[-1]
                            key = (simple_module, method)
                            if key in func_index:
                                dst_file = func_index[key]
                                graph.add_edge(rel_path, caller_func, dst_file, method)
                elif call_type == 'ref':
"""

# What the fix inserts between the two (identical to the upstream branch's hunk).
INSERT = """\
                        elif obj in import_map:
                            # `from pkg import mod [as m]` binds a submodule
                            # name, so `m.func()` is a call into mod.
                            _pkg, name = import_map[obj]
                            key = (name, method)
                            if key in func_index:
                                dst_file = func_index[key]
                                graph.add_edge(rel_path, caller_func, dst_file, method)
"""

_TAIL = "                elif call_type == 'ref':\n"
assert ANCHOR.endswith(_TAIL)
PATCHED = ANCHOR[: -len(_TAIL)] + INSERT + _TAIL

# The fixture project `--apply` verifies on: both `from` forms, one caller each.
FIXTURE = {
    "pkg/__init__.py": "",
    "pkg/mod.py": "def helper():\n    return 1\n",
    "pkg/with_alias.py": "from pkg import mod as m\n\ndef via_alias():\n    return m.helper()\n",
    "pkg/plain.py": "from pkg import mod\n\ndef via_plain():\n    return mod.helper()\n",
}
FIXTURE_EDGES = {
    ("pkg/with_alias.py", "via_alias", "pkg/mod.py", "helper"),
    ("pkg/plain.py", "via_plain", "pkg/mod.py", "helper"),
}


class PatchError(Exception):
    """A failure that carries its exit code."""

    def __init__(self, msg: str, code: int):
        super().__init__(msg)
        self.code = code


def state(source: str) -> str:
    """'patched', 'unpatched' or 'moved' for the file's text."""
    if PATCHED in source:
        return "patched"
    if source.count(ANCHOR) == 1:
        return "unpatched"
    return "moved"


def _shebang_python(binpath: str) -> str:
    """The interpreter a console script's `#!` line names (a launcher script, not a binary)."""
    try:
        with open(binpath, "rb") as fh:
            first = fh.readline().decode("utf-8", "replace").strip()
    except OSError as e:
        raise PatchError(f"cannot read {binpath}: {e}", 4) from e
    if not first.startswith("#!"):
        raise PatchError(f"{binpath} has no `#!` line; pass --tldr-python or --package-dir", 4)
    parts = first[2:].split()
    return parts[0] if parts else ""


def tldr_bin(arg: str | None) -> str | None:
    return arg or os.environ.get("REFMATRIX_TLDR_BIN") or shutil.which("tldr")


def package_dir(args: argparse.Namespace) -> Path:
    if args.package_dir:
        return Path(args.package_dir).resolve()
    py = args.tldr_python
    if not py:
        binpath = tldr_bin(args.tldr_bin)
        if not binpath:
            raise PatchError(
                "no `tldr` on PATH and no REFMATRIX_TLDR_BIN; pass --tldr-python or --package-dir", 4)
        py = _shebang_python(binpath)
    rv = subprocess.run(
        [py, "-I", "-c", "import os, tldr; print(os.path.dirname(tldr.__file__))"],
        capture_output=True, text=True, timeout=60)
    if rv.returncode != 0:
        raise PatchError(f"{py} cannot import llm-tldr's `tldr` package: {rv.stderr.strip()}", 4)
    return Path(rv.stdout.strip().splitlines()[-1]).resolve()


def tldr_version(pkg: Path) -> str:
    """llm-tldr's version from the dist-info beside the package; 'unknown' says so in the name."""
    found = sorted(pkg.parent.glob("llm_tldr-*.dist-info"))
    if found:
        return found[-1].name[len("llm_tldr-"):-len(".dist-info")]
    return "unknown"


def read_target(pkg: Path) -> tuple[Path, str]:
    target = pkg / TARGET
    try:
        return target, target.read_text(encoding="utf-8")
    except OSError as e:
        raise PatchError(f"cannot read {target}: {e}", 4) from e


def write_atomic(target: Path, text: str) -> None:
    tmp = target.with_name(target.name + ".patch-tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        shutil.copymode(target, tmp)
        os.replace(tmp, target)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise PatchError(f"cannot write {target}: {e}", 4) from e


def verify(binpath: str) -> None:
    """Run the installed `tldr warm` over the fixture project and read both edges."""
    root = Path(tempfile.mkdtemp(prefix="tp-", dir="/tmp" if os.path.isdir("/tmp") else None))
    try:
        for rel, text in FIXTURE.items():
            f = root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        try:
            rv = subprocess.run([binpath, "warm", str(root), "--lang", "python"],
                                capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise PatchError(f"`tldr warm` did not run on the fixture: {e}", 3) from e
        if rv.returncode != 0:
            raise PatchError(f"`tldr warm` failed on the fixture (rc={rv.returncode}): "
                             f"{(rv.stderr or rv.stdout).strip()}", 3)
        cache = root / ".tldr" / "cache" / "call_graph.json"
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise PatchError(f"no readable call graph at {cache}: {e}", 3) from e
        got = {(e["from_file"], e["from_func"], e["to_file"], e["to_func"])
               for e in data.get("edges", [])}
        missing = sorted(FIXTURE_EDGES - got)
        if missing:
            raise PatchError(f"the fixture's edges are missing after the patch: {missing}", 3)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def cmd_check(pkg: Path) -> int:
    target, source = read_target(pkg)
    s = state(source)
    print(f"{target}: {s}")
    return {"patched": 0, "unpatched": 1, "moved": 2}[s]


def cmd_apply(pkg: Path, args: argparse.Namespace) -> int:
    target, source = read_target(pkg)
    s = state(source)
    if s == "patched":
        print(f"{target}: already patched; nothing to do")
        return 0
    if s == "moved":
        print(f"{target}: the anchor block was not found exactly once (tldr's code moved); "
              "not patched. Update ANCHOR / INSERT in scripts/patch-tldr.py, or drop the patch "
              "once upstream ships the fix.", file=sys.stderr)
        return 2
    version = tldr_version(pkg)
    backup = target.with_name(f"{TARGET}.orig-{version}")
    if backup.exists():
        print(f"backup kept (already there): {backup}")
    else:
        shutil.copy2(target, backup)
        print(f"backup: {backup}")
    write_atomic(target, source.replace(ANCHOR, PATCHED, 1))
    pyc = pkg / "__pycache__"
    if pyc.is_dir():
        shutil.rmtree(pyc)
        print(f"removed {pyc}")
    print(f"patched: {target}")
    if args.no_verify:
        print("verification skipped (--no-verify)")
        return 0
    binpath = tldr_bin(args.tldr_bin)
    if not binpath:
        raise PatchError("patched, but no `tldr` to verify with (pass --tldr-bin or --no-verify)", 4)
    try:
        verify(binpath)
    except PatchError as e:
        # A patch that does not produce the edge is not carried: put the original back.
        shutil.copy2(backup, target)
        shutil.rmtree(pkg / "__pycache__", ignore_errors=True)
        print(f"verification failed, original restored from {backup}", file=sys.stderr)
        raise e
    print("verified: the fixture project yields both module-alias edges")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Carry llm-tldr's module-alias call fix (bug-526).")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 0 patched, 1 not, 2 code moved")
    mode.add_argument("--apply", action="store_true", help="back up, patch, verify (idempotent)")
    ap.add_argument("--tldr-python", help="interpreter that imports `tldr` (default: the "
                    "shebang of REFMATRIX_TLDR_BIN or `tldr` on PATH)")
    ap.add_argument("--tldr-bin", help="the `tldr` launcher for the verification run "
                    "(default: REFMATRIX_TLDR_BIN, else PATH)")
    ap.add_argument("--package-dir", help="the directory holding cross_file_calls.py "
                    "(skips interpreter discovery)")
    ap.add_argument("--no-verify", action="store_true", help="skip the fixture run (stated)")
    args = ap.parse_args(argv)
    try:
        pkg = package_dir(args)
        return cmd_check(pkg) if args.check else cmd_apply(pkg, args)
    except PatchError as e:
        print(f"patch-tldr: {e}", file=sys.stderr)
        return e.code
    except subprocess.TimeoutExpired as e:
        print(f"patch-tldr: timed out: {e}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
