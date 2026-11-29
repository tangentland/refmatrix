"""`rmx` with the markdown GMD pass made to raise (task 31.1 R4, ruling L112a).

WHY. Four tests pin 0.83.1's fallback chain for a failed GMD pass (`_ingest_markdown_gmd`'s
`except` -> the store counter -> the `ingest_path` op result -> the CLI's `Error:` line and the
agent route's job record): `tests/test_bug241_r2_l112.py`'s two S2 tests and
`tests/test_bug241_r3_l114.py`'s M2 test. Their raising input was a markdown file whose
frontmatter `id:` is a list; task 31.1 R1 makes that file a per-file refusal, so the pass no
longer raises on it and the four tests would lose their input. This script is their registered
patch (`workflow/test_mock_registry.md`): it replaces `refmatrix.ingest_gmd.ingest_gmd_paths`, a
dependency of the unit under test, never the unit, with a function that raises, then runs the
console script's entry point with its own argv.

`_ingest_markdown_gmd` imports the name at call time (`from refmatrix.ingest_gmd import
ingest_gmd_paths`), so the patch is in force in whichever process runs the pass: the CLI itself
on the in-process route, or the daemon on the daemon routes, which the tests start as this script
in the foreground (`daemon start --no-watch --no-detach`) and drive with the unpatched `rmx`.
`cli_entry`'s macOS fork-safety re-exec runs `sys.executable` with this same argv, so the
re-executed process is this script again and patches again.

Usage: `python tests/fixtures/rmx_gmd_pass_raises.py <rmx args...>`.
"""
from __future__ import annotations

import sys

MESSAGE = "injected GMD pass failure"


def _raising_ingest_gmd_paths(*_args, **_kwargs):
    raise RuntimeError(MESSAGE)


def main() -> None:
    import refmatrix.ingest_gmd as ingest_gmd
    ingest_gmd.ingest_gmd_paths = _raising_ingest_gmd_paths
    from refmatrix.cli import cli_entry
    cli_entry()


if __name__ == "__main__":
    sys.exit(main())
