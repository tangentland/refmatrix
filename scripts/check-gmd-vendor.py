#!/usr/bin/env python3
"""Check refmatrix's GMD mirror against its pin in the canonical upstream repo.

WHY (task 35.0 D6, Q2 = a, Q275). Two copies of the GMD toolkit run: the upstream one
(`~/claude_tools/gmd`) on every memory write (the PostToolUse memory hook and save-state run it),
and the mirror under `tools/gmd/` in the repo gate. Nothing kept them equal, and `audit.py` had
already drifted (it lacked upstream's bug-179 fix). The manifest `tools/gmd/UPSTREAM` pins the
mirror to one upstream sha and lists each mirrored file; this script checks the pin.

Manifest (`tools/gmd/UPSTREAM`): the first non-comment line is `sha <40 hex>`; then one line per
mirrored file, `<local path> <upstream path> exact` or `<local path> <upstream path> localized
<upstream blob id> <local sha256>`. Paths are relative to the two repo roots; `#` lines are
comments.

The upstream repo is `$GMD_UPSTREAM`, else `claude_tools/gmd` under the running user's home
directory from the password database, not `$HOME`: a test or lane sandbox redirects `$HOME`, and
the user's upstream clone does not move with it. Exit 0 on a match; 1 with one
line per finding (an exact file's bytes differ from the pin; a localized file's recorded hashes
no longer match, on either side; a file `git ls-files tools/gmd` tracks is not in the manifest;
upstream `main` holds a different blob for a mirrored file than the pin does); 2 when it cannot
run (no upstream repo, a pinned sha the repo lacks, a manifest it cannot parse). A missing
upstream is a failure, never a skip.

It runs in the suite (`tests/test_gmd_attributes_sections_views.py`, A7) and in the lead's
re-vendor step, not in `lint-gmd.sh` (Q6 = a: the docs gate needs no upstream checkout). Stdlib
only.
"""
from __future__ import annotations

import hashlib
import os
import pwd
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tools" / "gmd" / "UPSTREAM"
_SHA_RE = re.compile(r"^sha ([0-9a-f]{40})$")
_HEX_RE = re.compile(r"^[0-9a-f]{40,64}$")


class CannotRun(Exception):
    pass


def _git(repo: Path, *args: str, check: bool = True) -> "subprocess.CompletedProcess":
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env,
                       timeout=60)
    if check and p.returncode != 0:
        raise CannotRun(f"git {' '.join(args)} in {repo}: "
                        f"{p.stderr.decode(errors='replace').strip()}")
    return p


def parse_manifest(text: str) -> "tuple[str, list[tuple[str, str, str, str, str]]]":
    """(pinned sha, [(local, upstream, mode, upstream blob, local sha256)])."""
    sha = None
    entries = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if sha is None:
            m = _SHA_RE.match(line)
            if not m:
                raise CannotRun(f"{MANIFEST.name}:{n}: the first line must be `sha <40 hex>`, "
                                f"got {line!r}")
            sha = m.group(1)
            continue
        parts = line.split()
        if len(parts) == 3 and parts[2] == "exact":
            entries.append((parts[0], parts[1], "exact", "", ""))
        elif (len(parts) == 5 and parts[2] == "localized" and _HEX_RE.match(parts[3])
              and re.match(r"^[0-9a-f]{64}$", parts[4])):
            entries.append((parts[0], parts[1], "localized", parts[3], parts[4]))
        else:
            raise CannotRun(f"{MANIFEST.name}:{n}: not `<local> <upstream> exact` or `<local> "
                            f"<upstream> localized <blob> <sha256>`: {line!r}")
    if sha is None:
        raise CannotRun(f"{MANIFEST.name}: no `sha <40 hex>` line")
    return sha, entries


def check(root: Path, upstream: Path) -> list[str]:
    if not (upstream / ".git").exists():
        raise CannotRun(f"no upstream GMD repo at {upstream} (set GMD_UPSTREAM, or clone it "
                        "to ~/claude_tools/gmd)")
    manifest = root / "tools" / "gmd" / "UPSTREAM"
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError as e:
        raise CannotRun(f"cannot read the manifest {manifest}: {e}")
    sha, entries = parse_manifest(text)
    if _git(upstream, "cat-file", "-e", f"{sha}^{{commit}}", check=False).returncode != 0:
        raise CannotRun(f"the pinned sha {sha} is not a commit of the upstream repo {upstream}")
    main_ref = "refs/heads/main"
    if _git(upstream, "rev-parse", "--verify", "-q", main_ref, check=False).returncode != 0:
        main_ref = "HEAD"
    findings: list[str] = []
    listed = set()
    for local, up_path, mode, blob, digest in entries:
        listed.add(local)
        lp = root / local
        try:
            data = lp.read_bytes()
        except OSError:
            findings.append(f"{local}: listed in the manifest but missing from the checkout")
            continue
        pin_blob = _git(upstream, "rev-parse", f"{sha}:{up_path}", check=False)
        if pin_blob.returncode != 0:
            findings.append(f"{local}: upstream {up_path} does not exist at the pin {sha}")
            continue
        pin_blob_id = pin_blob.stdout.decode().strip()
        if mode == "exact":
            up_bytes = _git(upstream, "show", f"{sha}:{up_path}").stdout
            if data != up_bytes:
                findings.append(f"{local}: differs from upstream {up_path} at the pin {sha[:12]} "
                                "(an exact file: re-vendor it, never edit the mirror)")
        else:
            if pin_blob_id != blob:
                findings.append(f"{local}: the manifest records upstream blob {blob[:12]} for "
                                f"{up_path}, the pin {sha[:12]} holds {pin_blob_id[:12]}")
            if hashlib.sha256(data).hexdigest() != digest:
                findings.append(f"{local}: the localized copy changed since it was pinned "
                                "(its sha256 no longer matches the manifest): re-vendor it")
        main_blob = _git(upstream, "rev-parse", f"{main_ref}:{up_path}", check=False)
        if main_blob.returncode != 0:
            findings.append(f"{local}: upstream {main_ref} no longer holds {up_path} (moved "
                            f"after the pin {sha[:12]}): re-pin on master, then merge master")
        elif main_blob.stdout.decode().strip() != pin_blob_id:
            findings.append(f"{local}: upstream moved {up_path} after the pin {sha[:12]} "
                            f"({main_ref}): re-pin on master, then merge master")
    tracked = _git(root, "ls-files", "tools/gmd").stdout.decode().splitlines()
    for t in tracked:
        if t != "tools/gmd/UPSTREAM" and t not in listed:
            findings.append(f"{t}: tracked under tools/gmd but not in the manifest")
    return findings


def main() -> int:
    home = pwd.getpwuid(os.getuid()).pw_dir
    upstream = Path(os.environ.get("GMD_UPSTREAM") or os.path.join(home, "claude_tools", "gmd"))
    try:
        findings = check(ROOT, upstream)
    except CannotRun as e:
        print(f"check-gmd-vendor: cannot run: {e}", file=sys.stderr)
        return 2
    for f in findings:
        print(f"check-gmd-vendor: {f}")
    print(f"check-gmd-vendor: {len(findings)} finding(s) against {upstream}",
          file=sys.stderr if findings else sys.stdout)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
