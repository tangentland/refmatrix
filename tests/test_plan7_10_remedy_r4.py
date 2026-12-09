"""ch-bsd r4 remedy, plans 7-10 (report 2026-09-16-0142): the one test left in this file.

The rest of the file was folded into tests/test_memory_brief_cli.py on 2026-11-30 (build-1j4, POP
row 1j part 4). This guard stays here, under its old node id, because
`tests/test_repo_guards.py::test_every_repo_wide_scanner_carries_the_repo_guard_mark` names it as
the census's known positive (bug-416); that file is build-1j's, and folds after build-1j merges.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


# ── #m-4-r4: inspect.getsource makes the suite non-hermetic ────────────────

@pytest.mark.repo_guard("code")
def test_no_test_reinterprets_a_loaded_code_object_against_an_edited_file():
    """`inspect.getsource` slices the CURRENT file with an ALREADY-LOADED code
    object's `co_firstlineno`. Edit `src/` mid-suite — this workflow's normal
    state — and the assertion reads lines from an unrelated function and fails
    with no hint why. That cost a handoff section and a round of audit time
    (ch-bsd r4 #m-4-r4, and it is what produced the phantom 6th failure)."""
    offenders = [
        p.name for p in sorted((REPO / "tests").glob("test_*.py"))
        if p.name != Path(__file__).name and "inspect.getsource(" in p.read_text()
    ]
    assert offenders == [], (
        f"{offenders} assert on inspect.getsource; snapshot the module source "
        f"at import (Path(mod.__file__).read_text()) or assert on behaviour")
