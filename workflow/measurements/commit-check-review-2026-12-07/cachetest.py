"""perf-cc: what a content-keyed parse cache would cost to load: pickle every doc's
lint.parse_doc and parse_gmd result, then time hashing the corpus plus loading the cache."""
import hashlib, importlib.util, pickle, sys, time
from pathlib import Path
root = Path(sys.argv[1]); mem = sys.argv[2]; out = Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("gmdlint", root / "tools/gmd/lint.py")
lint = importlib.util.module_from_spec(spec); sys.modules["gmdlint"] = lint; spec.loader.exec_module(lint)
from refmatrix.ingest_gmd import parse_gmd
scope = [str(root / p) for p in ("CLAUDE.md", "docs", "workflow", "eval", ".claude/PROJECT_PROFILE.md")] + [mem]
files = lint.collect_files(scope)
cl, ci, fail = {}, {}, 0
for f in files:
    b = Path(f).read_bytes(); k = hashlib.blake2b(b, digest_size=16).hexdigest()
    cl[k] = lint.parse_doc(f)
    try: ci[k] = parse_gmd(Path(f))
    except Exception: fail += 1
for name, c in (("lint", cl), ("ingest", ci)):
    try:
        (out / f"{name}.pkl").write_bytes(pickle.dumps(c, protocol=5))
    except Exception as e:
        print(name, "not picklable:", type(e).__name__, e); continue
    t = time.perf_counter(); pickle.loads((out / f"{name}.pkl").read_bytes()); dt = time.perf_counter() - t
    print(f"{name}: {len(c)} entries, {(out / f'{name}.pkl').stat().st_size/1e6:.1f} MB, load {dt:.3f}s")
t = time.perf_counter()
for f in files: hashlib.blake2b(Path(f).read_bytes(), digest_size=16).hexdigest()
print(f"hash all {len(files)} files: {time.perf_counter()-t:.3f}s; parse_gmd refusals {fail}")
