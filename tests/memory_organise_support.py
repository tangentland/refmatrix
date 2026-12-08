"""Shared fixture of task 26.5's RED (`rmx memory organise`): the sandbox HOME, two throwaway
stores, and the memory-dir shape the spec's `#red` names
(`workflow/plans/plan-26-memory-organisation-tasks/task-26.5-memory-organise-verb.md`).

Used by `tests/test_memory_organise.py` (R1-R3, R5-R15, R18, R20), `tests/test_save_state.py`
(R4, R16) and `tests/test_savestate_mtype.py` (R17, R19), so the three files build one fixture
and read one result shape.

Real states only (CLAUDE.md `#test-discipline` rule 4): every store is a real `Store` under a
short `rmx_sandbox.short_root()` root, every daemon a real spawned child registered with
`rmx_sandbox.register_spawn`, every `rmx` a real subprocess of the eval venv's console script
(`tests.task21_1_support.run_rmx`), the registry the real `discovery.register_root` file under
the per-test `RMX_HOME`. HOME is per test, so `~/.claude/projects/<slug>/memory` and
`~/.refmatrix/backups/memory-organise/` are the test's own.

The result contract this RED pins for GREEN (the spec names the keys, `#exit-codes`; the
shapes are chosen here, RED author):
- `rmx memory organise MEMDIR ... --json` prints ONE JSON object on stdout: the verb's result.
- `exit` (int, the CLI's exit code too), `status`, `action`, `memdir` (as given),
  `resolved`, `store` (the resolved `.refmatrix` path, or `"no store"`), `partition`.
- `plan`: `moves` (list of `{"from", "to"}`, paths relative to the resolved memdir; the
  `by_prefix` moves included), `by_prefix`, `type_mismatch`, `misfiled_savestates`,
  `conflicts` (lists of paths), `unplaceable` (list of `{"path", "reason"}`),
  `duplicate_ids` (list of `[id, [path, ...]]`), `skipped`, `normalise` (26.4's
  `normalise_savestate_types(apply=False)` entries), `mtype_repair` (a list of row names, or a
  count), `moved_legacy` and `refresh_pending` (ints, or `"n/a"` with no store).
- `prose`: `{"prose_lines", "prose_chars"}`; `git` (a string: `"untracked"` or
  `"git_tracked: <toplevel> <n> of <m>"`); `marker` (`"absent"` or the marker's keys);
  `index`: `{"verdict": "ok" | "refuse(<key>)" | "not staged", "rendered": <path or None>}`.
- After a write: `backup` (the archive path), `record`, `rollback_command`, `moved`,
  `vanished`, `appeared`, `normalise_errors` (entries with `id`, `path`, `error`), `forced`
  (int or `"not run"`), `bridge` (a dict of counts with `moved_legacy`, or one with
  `deferred`, or the string `"no store"` / `"held (plan-27 Q4)"`), `staged`
  (`{"paths", "dirty_outside", "commit_command"}` in a tracked dir, else None).
- Paths may be given relative to the memdir or absolute under it: the readers below accept
  both (`rel`).
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py
from refmatrix import daemon as dm
from refmatrix import discovery
from refmatrix.memory_index import _with_hook
from refmatrix.store import Store
from tests.task21_1_support import rmx_env, run_rmx
from tests.timing import HANG_GUARD_S, wait_for

RS = "session/recall-state"
MARKER = ".memory-layout"
SIDECAR = ".memory_hooks.json"
CURATED_HOOK = "the curated alpha hook, kept by hand"
# 26.1 r4's shape (A3, L607): project_one's derived hook (its first body line) is longer than
# the room its top-level index line leaves after the link, and its index hook is the old
# renderer's cut of it: a prefix plus `…`, as `memory_index._with_hook` writes it.
PROJECT_ONE_BODY = ("The 26.5 fixture memory project_one has a body line that runs well past "
                    "the room an index line leaves for a hook after its link, so the old "
                    "renderer cut it short.")
_ONE_LINK = "- [project_one](project_one.md)"
CUT_HOOK = _with_hook(_ONE_LINK, PROJECT_ONE_BODY)[len(_ONE_LINK) + len(" — "):]
PROSE_LINE = "Hand-written note: this memory dir is the 26.5 sandbox fixture."
S1_PHRASE = "periwinkle lighthouse ledger"
RUN_S = 600.0

# The fixture's placement, by the spec's `#d3-placement` table (paths relative to the memdir).
MOVES = {
    "feedback_alpha.md": "feedback/feedback_alpha.md",
    "feedback_beta.md": "feedback/feedback_beta.md",
    "project_one.md": "project/project_one.md",
    "project_two.md": "project/project_two.md",
    "savestate_s1.md": "savestates/savestate_s1.md",
    "savestate_s2.md": "savestates/savestate_s2.md",
    "savestate_s3.md": "savestates/savestate_s3.md",
    "topics/topic_note.md": "project/topic_note.md",
    "feedback_bare_type.md": "feedback/feedback_bare_type.md",
}
BY_PREFIX = {"feedback_bare_type.md"}
UNPLACEABLE = {"notes_plain.md", "odd_thing.md"}
TYPE_MISMATCH = {"feedback/project_misplaced.md"}
MISFILED = {"feedback/savestate_misfiled.md"}
DUPLICATE = ("twin_id", {"dup_a.md", "topics/dup_b.md"})
IN_PLACE = {"reference/reference_link.md", "impressions/impression_one.md"}
STAY = UNPLACEABLE | TYPE_MISMATCH | MISFILED | DUPLICATE[1] | IN_PLACE


# ---- builders ---------------------------------------------------------------------------------

def gmd(memdir: Path, rel: str, *, mtype: "str | None" = "feedback", mid: "str | None" = None,
        body: "str | None" = None, top_type: "str | None" = None,
        updated: "str | None" = None, mtime: "float | None" = None) -> Path:
    """One GMD memory file. `mtype=None` writes no `metadata.type`; `top_type` writes a `type:`
    at the frontmatter's top level instead (bug-544's shape)."""
    p = Path(memdir) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    mid = mid or p.stem
    tag = (mtype or top_type or "memory").split("/")[0]
    meta = "metadata:\n  node_type: memory\n"
    if mtype is not None:
        meta += f"  type: {mtype}\n"
    meta += f"  originSessionId: 0000265a-{zlib.crc32(mid.encode()) % 10000:04d}-4000-8000-000000000000\n"
    meta += "  created: 2026-11-01\n"
    if updated is not None:
        meta += f"  updated: {updated}\n"
    top = f"type: {top_type}\n" if top_type else ""
    p.write_text('---\ngmd: "0.1"\n'
                 f"id: {mid}\n"
                 f'title: "{mid}"\n'
                 f"tags: [{tag}]\n" + top + meta + "---\n\n"
                 f"# {mid} {{#root}}\n\n{body or f'The 26.5 fixture memory {mid}.'}\n",
                 encoding="utf-8")
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


def index_text(entries: "list[tuple[str, str]]", *, prose: "list[str] | None" = None) -> str:
    """A `MEMORY.md`: the prose lines, then one `- [stem](rel) — hook` line per entry."""
    lines = list(prose if prose is not None else [PROSE_LINE])
    lines.append("")
    for rel, hook in entries:
        link = f"- [{Path(rel).stem}]({rel})"
        lines.append(f"{link} — {hook}" if hook else link)
    return "\n".join(lines) + "\n"


def fill_memdir(memdir: Path, *, marker: "dict | None" = None, sidecar: bool = True,
                cut_hook: bool = False, prose: "list[str] | None" = None,
                check_clean: bool = False) -> Path:
    """The spec's `#red` fixture, in `memdir` (created): 2 feedback, 2 project and 3 save-states
    at the top level (`savestate_s2` hand-typed `project`), 1 file in `reference/`, 1 in
    `impressions/`, 1 non-GMD file, 1 with `type:` outside `metadata`, 1 with an unknown type, a
    `project` file in `feedback/`, a `savestate_*` stem in `feedback/`, a file in `topics/`
    (outside the table), two files sharing one id, a `MEMORY.md` with one prose line, and a
    curated hook on one memory (`feedback_alpha`, path-keyed in the sidecar when `sidecar`).
    `cut_hook`: no sidecar, and `project_one`'s index hook is a cut (`…`-ended) one (26.1 r4).
    `marker`: written as the dir's `.memory-layout` (a marked-flat dir, as refmatrix's).
    `check_clean`: without the misfiled stem and the duplicate pair, the two findings an apply
    leaves in place, so `--check` can go green after the apply and a bridge (R11)."""
    memdir = Path(memdir)
    memdir.mkdir(parents=True, exist_ok=True)
    day = 86400.0
    t0 = 1793000000.0                                   # 2026-10-26, whole seconds
    gmd(memdir, "feedback_alpha.md", mtype="feedback", mtime=t0)
    gmd(memdir, "feedback_beta.md", mtype="feedback", mtime=t0 + 60)
    gmd(memdir, "project_one.md", mtype="project", body=PROJECT_ONE_BODY, mtime=t0 + 120)
    gmd(memdir, "project_two.md", mtype="project", mtime=t0 + 180)
    gmd(memdir, "savestate_s1.md", mtype=RS, updated="2026-11-01",
        body=f"Session one handed off the {S1_PHRASE} work.", mtime=t0 + day)
    gmd(memdir, "savestate_s2.md", mtype="project", updated="2026-11-02", mtime=t0 + 2 * day)
    gmd(memdir, "savestate_s3.md", mtype=RS, updated="2026-11-03", mtime=t0 + 3 * day)
    gmd(memdir, "reference/reference_link.md", mtype="reference", mtime=t0 + 240)
    gmd(memdir, "impressions/impression_one.md", mtype="impression", mtime=t0 + 300)
    (memdir / "notes_plain.md").write_text("# Plain notes\n\nNo frontmatter here.\n",
                                           encoding="utf-8")
    gmd(memdir, "feedback_bare_type.md", mtype=None, top_type="feedback", mtime=t0 + 360)
    gmd(memdir, "odd_thing.md", mtype="wibble", mtime=t0 + 420)
    gmd(memdir, "feedback/project_misplaced.md", mtype="project", mtime=t0 + 480)
    if not check_clean:
        gmd(memdir, "feedback/savestate_misfiled.md", mtype="project", mtime=t0 + 540)
    gmd(memdir, "topics/topic_note.md", mtype="project", mtime=t0 + 600)
    if not check_clean:
        gmd(memdir, "dup_a.md", mtype="feedback", mid="twin_id", mtime=t0 + 660)
        gmd(memdir, "topics/dup_b.md", mtype="feedback", mid="twin_id", mtime=t0 + 720)
    entries = [("feedback_alpha.md", CURATED_HOOK),
               ("project_one.md", CUT_HOOK if cut_hook else "project one"),
               ("savestate_s3.md", "the newest handoff")]
    (memdir / "MEMORY.md").write_text(index_text(entries, prose=prose), encoding="utf-8")
    if cut_hook:
        _assert_cut_hook_shape(memdir)
    if sidecar and not cut_hook:
        (memdir / SIDECAR).write_text(json.dumps({"feedback_alpha.md": CURATED_HOOK}),
                                      encoding="utf-8")
    if marker is not None:
        (memdir / MARKER).write_text(json.dumps(marker) + "\n", encoding="utf-8")
    return memdir


def _assert_cut_hook_shape(memdir: Path) -> None:
    """The fixture check of A3 (L607): `project_one`'s index hook is 26.1 r4's renderer cut,
    not a user's edit. It ends `…`, its prefix is a prefix of the memory's derived hook, and that
    derived hook is longer than the line's room, so `memory_index._index_hook_wins` (26.1 r3
    `#s-1`) does NOT take it over the derived hook."""
    from refmatrix import memory_index as mi
    hook, room = mi._index_hook_records(Path(memdir) / "MEMORY.md")["project_one.md"]
    derived = mi._first_prose((Path(memdir) / "project_one.md").read_text(encoding="utf-8"))
    assert derived == PROJECT_ONE_BODY, f"fixture: project_one's derived hook is {derived!r}"
    assert hook == CUT_HOOK and hook.endswith("…"), f"fixture: the index hook is {hook!r}"
    assert derived.startswith(hook[:-1].rstrip()), \
        f"fixture: {hook!r} is not a prefix of the derived hook {derived!r}"
    assert len(derived) > room, f"fixture: the line has room ({room}) for {len(derived)} chars"
    assert not mi._index_hook_wins(hook, derived, room), \
        "fixture: the cut hook would win as a user's edit (26.1 r3 #s-1)"


def organised_memdir(memdir: Path) -> Path:
    """A clean ORGANISED dir (R15's base): every file in its table folder, a bare marker, an
    index, no finding of any class."""
    memdir = Path(memdir)
    memdir.mkdir(parents=True, exist_ok=True)
    gmd(memdir, "feedback/feedback_alpha.md", mtype="feedback")
    gmd(memdir, "project/project_one.md", mtype="project")
    gmd(memdir, "reference/reference_link.md", mtype="reference")
    gmd(memdir, "savestates/savestate_c1.md", mtype=RS, updated="2026-11-03")
    (memdir / MARKER).write_text('{"layout": 1}\n', encoding="utf-8")
    (memdir / "MEMORY.md").write_text(index_text(
        [("feedback/feedback_alpha.md", "alpha"), ("project/project_one.md", "one")]),
        encoding="utf-8")
    return memdir


# ---- readers ----------------------------------------------------------------------------------

def snapshot(memdir: Path) -> dict:
    """{rel: (bytes or link target, mtime_ns)} of EVERY entry under the resolved memdir,
    dotfiles and dot-dirs included, empty dirs as `<dir>/`: what "byte-identical" compares."""
    top = Path(memdir).resolve()
    out: dict = {}
    for dirpath, dirnames, filenames in os.walk(top):
        d = Path(dirpath)
        if d != top and not dirnames and not filenames:
            out[str(d.relative_to(top)) + "/"] = ("<empty dir>", 0)
        for f in filenames:
            p = d / f
            if p.is_symlink():
                out[str(p.relative_to(top))] = ("-> " + os.readlink(p), 0)
            else:
                out[str(p.relative_to(top))] = (p.read_bytes(), p.stat().st_mtime_ns)
    return out


def diff(before: dict, after: dict) -> str:
    keys = sorted(set(before) | set(after))
    lines = [f"  {k}: {'gone' if k not in after else 'new' if k not in before else 'changed'}"
             for k in keys if before.get(k) != after.get(k)]
    return "\n".join(lines)


def rel(memdir: Path, p) -> str:
    """A result path as a path relative to the memdir: given relative, or absolute under the
    memdir as given or resolved."""
    if isinstance(p, dict):
        p = p.get("path") or p.get("from")
    s = str(p)
    if not os.path.isabs(s):
        return s
    for top in (Path(memdir), Path(memdir).resolve()):
        try:
            return str(Path(s).relative_to(top))
        except ValueError:
            continue
    return s


def rels(memdir: Path, items) -> set:
    return {rel(memdir, x) for x in (items or [])}


def count(x) -> int:
    """A count the result may carry as a list or an int."""
    if isinstance(x, (list, tuple, dict, set)):
        return len(x)
    return int(x)


def moves_of(memdir: Path, items) -> dict:
    out = {}
    for m in items or []:
        if isinstance(m, dict):
            out[rel(memdir, m["from"])] = rel(memdir, m["to"])
        else:
            out[rel(memdir, m[0])] = rel(memdir, m[1])
    return out


def as_json(cp: subprocess.CompletedProcess) -> dict:
    try:
        return json.loads(cp.stdout)
    except ValueError:
        raise AssertionError(f"`--json` printed no single JSON object:\n{said(cp)}") from None


def said(cp: subprocess.CompletedProcess) -> str:
    return (f"exit {cp.returncode}\n--- stdout ---\n{cp.stdout[-6000:]}\n"
            f"--- stderr ---\n{cp.stderr[-6000:]}")


def links_dead(memdir: Path) -> list:
    """Every `](rel)` link of the memdir's `MEMORY.md` whose target does not exist."""
    top = Path(memdir).resolve()
    text = (top / "MEMORY.md").read_text(encoding="utf-8")
    dead = []
    for line in text.splitlines():
        if line.startswith("- [") and "](" in line:
            target = line.split("](", 1)[1].split(")", 1)[0]
            if not (top / target).exists():
                dead.append(target)
    return dead


_ROWS_SQL = ("SELECT e.name, mc.mtype, mc.metadata FROM entities e "
             "JOIN memory_content mc ON mc.entity_id = e.id WHERE e.kind = 'memory'")


def _rows_of(con) -> dict:
    out = {}
    for n, m, meta in con.execute(_ROWS_SQL).fetchall():
        md = json.loads(meta) if isinstance(meta, str) and meta else (meta or {})
        out[n] = {"mtype": m, "source_path": md.get("source_path")}
    return out


def memory_rows(root: Path) -> dict:
    """{name: {"mtype", "source_path"}} of every memory row of a THROWAWAY store, every
    partition, read in-process with NO daemon answering (`Org.rows` stops it first): the
    daemon's read paths lag its writes by the snapshot debounce, so a read through them could
    pass "no row in alpha" before the row lands."""
    root = Path(root)
    assert not dm.ping(root, timeout=0.5, retries=0), f"memory_rows: a daemon serves {root}"
    if not any(root.glob("catalog*.duckdb")):
        return {}
    s = Store(root)
    try:
        return _rows_of(s._connect())
    finally:
        s.close()


def snapshot_rows(root: Path) -> dict:
    """The rows the verb layer reads (`verbs.snapshot_read`, the daemon's read snapshot)."""
    from refmatrix import verbs
    return verbs.snapshot_read(Path(root), lambda s: {"rows": _rows_of(s._connect())},
                               partition=discovery.store_name(root))["rows"]


def gmd_ids(memdir: Path) -> set:
    """The ids the bridge stores from `memdir`: each walked file's frontmatter `id`, less the
    ids two files claim (26.2 refuses both)."""
    from refmatrix import memory_index, memory_layout
    seen: dict = {}
    for p in memory_layout.iter_memory_files(Path(memdir).resolve()):
        mid = memory_index._frontmatter(p.read_text(encoding="utf-8", errors="replace")).get("id")
        if mid:
            seen[mid] = seen.get(mid, 0) + 1
    return {m for m, n in seen.items() if n == 1}


# ---- the sandbox: HOME, stores, daemons -------------------------------------------------------

@dataclass
class Org:
    base: Path
    home: Path
    rmx_home: Path
    roots: dict = field(default_factory=dict)
    pids: dict = field(default_factory=dict)
    held: dict = field(default_factory=dict)

    @property
    def projects(self) -> Path:
        return self.home / ".claude" / "projects"

    @property
    def backups(self) -> Path:
        return self.rmx_home / "backups" / "memory-organise"

    def archives(self) -> list:
        return sorted(self.backups.glob("*.tar.gz")) if self.backups.is_dir() else []

    def slug(self, name: str) -> str:
        return discovery.projects_slug(self.roots[name].parent)

    def memdir(self, name: str) -> Path:
        """`~/.claude/projects/<slug>/memory` of store `name` (not created)."""
        return self.projects / self.slug(name) / "memory"

    def home_memdir(self) -> Path:
        """The home dir's memdir: its slug is the global store's (`~/.refmatrix`'s parent)."""
        return self.projects / discovery.projects_slug(self.home) / "memory"

    def add_store(self, name: str, *, register: bool = True) -> Path:
        root = self.base / name / ".refmatrix"
        root.parent.mkdir(parents=True, exist_ok=True)
        s = Store(root)
        s.init()
        s.close()
        if register:
            discovery.register_root(root)
        self.roots[name] = root
        return root

    def start(self, name: str) -> None:
        root = self.roots[name]
        pid = dm.spawn_daemon_subprocess(root, watch_root=[])
        assert pid and dm.ping(root), f"the {name} daemon did not answer"
        rmx_sandbox.register_spawn(pid, root, f"26.5 RED: the {name} store's daemon")
        self.pids[name] = pid

    def stop(self, name: str) -> None:
        if name in self.pids:
            dm.stop_daemon(self.roots[name])
            self.pids.pop(name)

    def stop_all(self) -> None:
        for name in list(self.pids):
            self.stop(name)
        for hd in list(self.held.values()):
            hd.stop()
        self.held.clear()

    def rmx(self, *args, caller: str = "alpha", cwd: "Path | None" = None,
            timeout: float = RUN_S, **extra) -> subprocess.CompletedProcess:
        """A real `rmx` child whose caller's store is `caller` (`REFMATRIX_ROOT`, the cwd its
        project dir), under this test's HOME."""
        return run_rmx(list(args), root=self.roots[caller], cwd=cwd, timeout=timeout, **extra)

    def organise(self, memdir, *args, **kw) -> subprocess.CompletedProcess:
        """`rmx memory organise MEMDIR ...`. The command must exist before any exit code is
        read: click's own usage error is exit 2, the code the verb's refusals use too."""
        cp = self.rmx("memory", "organise", str(memdir), *args, **kw)
        assert "No such command 'organise'" not in cp.stderr, \
            f"rmx memory organise: no such command\n{said(cp)}"
        return cp

    def rows(self, name: str) -> dict:
        """`memory_rows` of store `name`, fresh: its daemon (when this test runs one) is
        stopped for the read and started again after it."""
        running = name in self.pids
        if running:
            self.stop(name)
        try:
            return memory_rows(self.roots[name])
        finally:
            if running:
                self.start(name)

    def settle(self, name: str, ok, what: str) -> dict:
        """Wait until the store's read snapshot (what the verb reads, `snapshot_read`) shows a
        fixture write: `ok(rows)` true. The snapshot trails a write by its debounce (250 ms)."""
        root = self.roots[name]
        last: dict = {}

        def _seen():
            from refmatrix import verbs
            try:
                last["rows"] = snapshot_rows(root)
            except verbs.VerbBusyError as exc:       # "no read snapshot yet": not written yet
                last["rows"] = {"<no snapshot>": str(exc)}
                return False
            return ok(last["rows"])
        try:
            wait_for(_seen, what=what)
        except AssertionError:
            raise AssertionError(f"fixture: {what}; the snapshot holds "
                                 f"{sorted(last.get('rows') or {})}") from None
        return last["rows"]

    def bridge(self, name: str, memdir: Path) -> str:
        """The memory bridge of `memdir` into store `name` through the real CLI, settled: the
        read snapshot holds a row for every id the bridge stores."""
        cp = self.rmx("ingest-gmd", "--as-memory", str(memdir), caller=name)
        assert cp.returncode == 0, f"bridge into {name}:\n{said(cp)}"
        want = gmd_ids(memdir)
        if name in self.pids or name in self.held:
            self.settle(name, lambda rows: want <= set(rows),
                        f"the bridge of {memdir} reaches {name}'s read snapshot ({sorted(want)})")
        return cp.stdout + cp.stderr

    def seed_legacy(self, name: str, memdir: Path, rel_path: str) -> str:
        """A legacy `memory_sync_disk` row (26.2 r5 s1) whose `source_path` is `rel_path`'s
        resolved path, through the daemon's `memory_add`, settled in the read snapshot."""
        mname = "legacy_" + Path(rel_path).stem
        src = str((Path(memdir).resolve() / rel_path))
        r = dm.call(self.roots[name], "memory_add", {
            "name": mname, "content": f"legacy copy of {rel_path}", "mtype": "project",
            "metadata": {"source": "memory_sync_disk", "source_path": src},
            "partition": discovery.store_name(self.roots[name])}, timeout=HANG_GUARD_S)
        assert r.get("ok"), f"seed legacy row: {r}"
        self.settle(name, lambda rows: (rows.get(mname) or {}).get("source_path") == src,
                    f"legacy row {mname} on {src}")
        return mname

    def retype(self, name: str, row: str, mtype: str) -> None:
        """Re-type one row through the daemon's `memory_reclassify` (bug-213's sticky wrong row:
        its file's hash is unchanged, so the next bridge skips it), settled in the snapshot."""
        r = dm.call(self.roots[name], "memory_reclassify", {
            "to_mtype": mtype, "names": [row],
            "partition": discovery.store_name(self.roots[name])}, timeout=HANG_GUARD_S)
        assert r.get("ok") and (r.get("result") or {}).get("changed") == 1, \
            f"memory_reclassify of {row}: {r}"
        self.settle(name, lambda rows: (rows.get(row) or {}).get("mtype") == mtype,
                    f"{row} re-typed {mtype}")

    def env(self, caller: str = "alpha", **extra) -> dict:
        return rmx_env(self.roots[caller], **extra)

    def run_shell(self, line: str, *, caller: str = "alpha") -> subprocess.CompletedProcess:
        """A printed command line run exactly as printed, by `/bin/bash -c`, with the
        sandbox's `rmx` first on PATH."""
        return subprocess.run(["/bin/bash", "-c", line], env=self.env(caller),
                              cwd=str(self.roots[caller].parent), capture_output=True,
                              text=True, timeout=RUN_S)


def make_org(monkeypatch, *, stores=("alpha", "beta")) -> Org:
    """Per-test HOME and RMX_HOME under a short sandbox root, `stores` initialised and
    registered (no daemon: `Org.start`), the caller's store `alpha` (`REFMATRIX_ROOT`)."""
    base = Path(rmx_sandbox.short_root("o265-")).resolve()
    home = base / "h"
    rh = home / ".refmatrix"
    rh.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("RMX_HOME", str(rh))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    o = Org(base=base, home=home, rmx_home=rh)
    for name in stores:
        o.add_store(name)
    if "alpha" in o.roots:
        monkeypatch.setenv("REFMATRIX_ROOT", str(o.roots["alpha"]))
    return o


@pytest.fixture
def org(monkeypatch):
    o = make_org(monkeypatch)
    try:
        yield o
    finally:
        o.stop_all()


def quote(p) -> str:
    return shlex.quote(str(p))
