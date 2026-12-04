"""Every file under a dir (dot files too): relpath, size, sha1."""
import hashlib, json, sys
from pathlib import Path
d = Path(sys.argv[1])
out = {}
for p in sorted(d.rglob("*")):
    if p.is_file() or p.is_symlink():
        out[str(p.relative_to(d))] = [p.stat().st_size, hashlib.sha1(p.read_bytes()).hexdigest()]
json.dump(out, open(sys.argv[2], "w"), indent=0)
print(len(out), "files")
