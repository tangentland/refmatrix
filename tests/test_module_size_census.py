"""No member of the CLI package is over 3,000 lines (ADR 0006 #ceiling, task 29.5 R2b, AC-13).

Why (2026-11-30, task 29.5): `cli.py` grew 1,276 lines in fifteen days while a spec to split it
was approved, and every merge that touched it waited for the others. The split makes it a
package of members of at most a few thousand lines; without a census the split is undone one
merge at a time (ADR 0006 #alt-no-ceiling). The ceiling and exception rows for the other
modules are not built in 29.5 (`#r7`, out of scope); this census holds `src/refmatrix/cli/`.
It plants a 3,001-line member, so it is seen to fire on input the real tree does not hold.
"""
from __future__ import annotations

from pathlib import Path
import pytest

REPO = Path(__file__).resolve().parents[1]
CLI_PKG = REPO / "src" / "refmatrix" / "cli"
CEILING = 3000


def over_ceiling(pkg: Path, ceiling: int = CEILING) -> "list[str]":
    """Every `*.py` directly in `pkg` with more than `ceiling` lines."""
    out = []
    for p in sorted(pkg.glob("*.py")) if pkg.is_dir() else []:
        n = len(p.read_text().splitlines())
        if n > ceiling:
            out.append(f"{p.name}: {n} lines, over the {ceiling}-line ceiling")
    return out


@pytest.mark.repo_guard
def test_no_cli_member_is_over_the_ceiling():
    assert over_ceiling(CLI_PKG) == []


def test_the_census_names_a_planted_3001_line_member(tmp_path):
    (tmp_path / "__init__.py").write_text("x = 1\n" * CEILING)
    (tmp_path / "big_cmds.py").write_text("x = 1\n" * (CEILING + 1))
    assert over_ceiling(tmp_path) == [
        f"big_cmds.py: {CEILING + 1} lines, over the {CEILING}-line ceiling"]
