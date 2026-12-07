"""`scripts/bug-registry-tidy.py`: the statuses that leave the registry's index.

L577 (the user, 2026-12-07) added the status `withdrawn: <reason>; reopen if <...>`, "archived like
`closed`". The tidy knew only fixed/open/in fix/recurring/closed, so the first withdraw pass
(wd-6b A2) stopped on `status outside the vocabulary` for a withdrawn new row, and a withdrawn
details row would have stayed in the index as `open`. The case runs the script itself (its
entry point) on a throwaway copy of the repo layout; only the registry text is planted.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "bug-registry-tidy.py"

_REGISTRY = """\
---
gmd: "0.1"
id: bug_registry
title: "Bug registry (fixture)"
tags: [process, bugs]
---

# Bug Registry {#root}

## Registry {#registry}

| ID | Opened | Release | Summary | Status | Fix | Seen | Family | Guard |
|----|----|----|----|----|----|----|----|----|
| bug-901 | 2026-12-01 | - | [kept open](#bug-901) | open | - | 1 | other | - |
| bug-902 | 2026-12-01 | - | [withdrawn in details](#bug-902) | withdrawn: cosmetic; reopen if X | - | 1 | other | - |

## Details {#details}

### bug-901 {#bug-901}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** an open row
- **Files:** `a.py`
- **Root cause:** r
- **Fix:** open
- **Status:** open
- **Tags:** t
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-902 {#bug-902}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** a withdrawn details row
- **Files:** `b.py`
- **Root cause:** r
- **Fix:** open
- **Status:** withdrawn: cosmetic; reopen if a user follows the printed remedy (L577)
- **Tags:** t
- **Prior:** -
- **Seen:** 1 · family other · guard -

## Archived rows {#archived}

| ID | Status | Fix | Release |
|----|----|----|----|

## New rows {#new}

| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family | Prior | Guard |
|----|----|----|----|----|----|----|----|----|----|----|
| bug-903 | a withdrawn new row | `c.py` | r | open | t | withdrawn: never reproduced; reopen if it is seen (L577) | 1 | other | `none` / n/a / novel | prose-only |
"""


def test_withdrawn_rows_in_details_and_new_rows_are_archived(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "workflow" / "finished").mkdir(parents=True)   # the archive the script writes
    shutil.copy2(SCRIPT, root / "scripts" / SCRIPT.name)
    (root / "workflow" / "bug_registry.md").write_text(_REGISTRY)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}

    r = subprocess.run([sys.executable, str(root / "scripts" / SCRIPT.name)], cwd=root, env=env,
                       capture_output=True, text=True, timeout=120)

    assert r.returncode == 0, r.stderr[-2000:]
    reg = (root / "workflow" / "bug_registry.md").read_text()
    index, _, rest = reg.partition("## Details {#details}")
    details, _, rest = rest.partition("## Archived rows {#archived}")
    archived, _, _ = rest.partition("## New rows {#new}")
    assert "| bug-901 |" in index and "### bug-901 " in details
    for bid in ("bug-902", "bug-903"):
        assert f"| {bid} |" not in index, f"{bid} stayed in the index"
        assert f"### {bid} " not in details, f"{bid} stayed in the details"
        assert f"| {bid} | withdrawn: " in archived, f"{bid} not archived as withdrawn"
    finished = (root / "workflow" / "finished" / "bugs.md").read_text()
    assert "### bug-902 " in finished and "### bug-903 " in finished
    assert "reopen if it is seen (L577)" in finished
