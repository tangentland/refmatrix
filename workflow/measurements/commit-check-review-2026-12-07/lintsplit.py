"""perf-cc: split the gmd gate's parse work (lint.parse_doc, ingest_gmd.parse_gmd, file walk,
project-root lookup) by wall time, in one process, over lint-gmd.sh's scope."""
import importlib.util, sys, time
from pathlib import Path
root = Path(sys.argv[1]); mem = sys.argv[2]
spec = importlib.util.spec_from_file_location("gmdlint", root / "tools/gmd/lint.py")
lint = importlib.util.module_from_spec(spec); sys.modules["gmdlint"] = lint; spec.loader.exec_module(lint)
from refmatrix.ingest_gmd import parse_gmd
from refmatrix.ingest import find_project_root, ignore_reason
scope = [str(root / p) for p in ("CLAUDE.md", "docs", "workflow", "eval", ".claude/PROJECT_PROFILE.md")] + [mem]
t = time.perf_counter(); files = lint.collect_files(scope); t_walk = time.perf_counter() - t
t = time.perf_counter(); raw = [Path(f).read_bytes() for f in files]; t_read = time.perf_counter() - t
nbytes = sum(map(len, raw))
t = time.perf_counter()
for f in files: lint.parse_doc(f)
t_lint = time.perf_counter() - t
t = time.perf_counter()
for f in files:
    try: parse_gmd(Path(f))
    except Exception: pass
t_ing = time.perf_counter() - t
t = time.perf_counter()
for f in files: find_project_root(Path(f))
t_root = time.perf_counter() - t
print(f"files={len(files)} bytes={nbytes} walk={t_walk:.3f}s read={t_read:.3f}s "
      f"lint.parse_doc={t_lint:.3f}s parse_gmd={t_ing:.3f}s find_project_root={t_root:.3f}s")
