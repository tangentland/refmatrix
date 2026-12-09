"""Task 26.5: `rmx memory organise`, the one mover of a memory dir's files into ADR-0005's type
folders (`workflow/plans/plan-26-memory-organisation-tasks/task-26.5-memory-organise-verb.md`,
`#red`, R1-R3, R5-R15, R18, R20; R4 and R16 are in `test_save_state.py`, R17 and R19 in
`test_savestate_mtype.py`).

WHY. ADR-0005 makes this verb the only mover of a memory dir's files, the save-state command
already sends agents to it, and 0.93.0 serves no such command (bug-624). From the 0.94.0
deploy any session can run it on its own dir, so it must take its store from the memory dir
(never the caller's cwd), preview without writing, refuse on the index verdict before the
backup, back up before any move, never overwrite, stage instead of commit in a git-tracked
dir, say a deferred bridge, refuse a down daemon, roll back per id from its own record, check
without writing, and run alone.

Through the real CLI (`rmx memory organise`, a subprocess of the eval venv's `rmx`) and the
real MCP dispatcher (`mcp.handle_message`), on the sandbox fixture of
`tests/memory_organise_support.py`: a per-test HOME, two throwaway stores with registered
daemons (`register_spawn`), the spec's memory-dir shape. Nothing is faked: the read-only
backups dir is real mode bits (R7), R11's held job is a real ingest job parked at its first
yield by the held-writer gate, R12's daemon is stopped, R20's lock is held by this process.
No assertion has an elapsed-time upper bound. The result shape this file pins is the support
module's docstring.

Comparisons of a restored dir leave out `.memory_scores.json` and `.memory_index.lock`: the
organised index write creates both and the spec names no rule for them on rollback.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

import rmx_sandbox
from refmatrix import daemon as dm
from refmatrix import memory_index, memory_layout
from tests.held_writer import HeldWriterDaemon
from tests.memory_organise_support import (  # noqa: F401  (`org` is a fixture)
    BY_PREFIX, CURATED_HOOK, DUPLICATE, IN_PLACE, MARKER, MISFILED, MOVES, PROSE_LINE, RS,
    S1_PHRASE, SIDECAR, STAY, TYPE_MISMATCH, UNPLACEABLE, as_json, count, diff, fill_memdir,
    gmd, index_text, links_dead, moves_of, org, organised_memdir, rel, rels, said,
    snapshot)
from tests.timing import HANG_GUARD_S, wait_for

pytestmark = pytest.mark.timeout(900)

GENERATED = (".memory_scores.json", ".memory_index.lock")


def _out(cp: subprocess.CompletedProcess) -> str:
    return cp.stdout + cp.stderr


def _names_root(text: str, root: Path) -> bool:
    """`text` names a store: its `.refmatrix` path or its project dir."""
    return str(root) in text or str(root.parent) in text


def _unchanged(org, mem: Path, before: dict, n_archives: int, what: str) -> None:
    after = snapshot(mem)
    assert after == before, f"{what}: the memory dir changed:\n{diff(before, after)}"
    assert len(org.archives()) == n_archives, \
        f"{what}: an archive was written: {org.archives()}"


def _restored(before: dict, after: dict, *, skip=()) -> str:
    """The keys of a restored dir that differ from `before`, generated files and `skip` left
    out; bytes and mtimes for memory files, bytes only for MEMORY.md and dotfiles."""
    bad = []
    for k in sorted(set(before) | set(after)):
        if Path(k).name in GENERATED or k in skip:
            continue
        b, a = before.get(k), after.get(k)
        if b is None or a is None:
            bad.append(f"  {k}: {'gone' if a is None else 'new'}")
            continue
        loose = Path(k).name == "MEMORY.md" or Path(k).name.startswith(".")
        if (b[0] != a[0]) or (not loose and b[1] != a[1]):
            bad.append(f"  {k}: {'bytes' if b[0] != a[0] else 'mtime'} differ")
    return "\n".join(bad)


def _mcp(name: str, args: dict) -> "tuple[dict, str]":
    from refmatrix import mcp as mcp_mod
    rep = mcp_mod.handle_message({"jsonrpc": "2.0", "id": 26, "method": "tools/call",
                                  "params": {"name": name, "arguments": args}})
    res = rep.get("result") or {}
    text = " ".join(c.get("text", "") for c in res.get("content", []))
    assert res, f"MCP {name} gave no result: {rep}"
    return res, text


def _rows_in_beta_not_alpha(org, mem: Path, what: str) -> None:
    top = mem.resolve()
    rows_b, rows_a = org.rows("beta"), org.rows("alpha")
    for src in ("feedback_alpha.md", "project_one.md", "savestate_s1.md"):
        name = Path(src).stem
        assert name in rows_b, f"{what}: no row {name} in the memdir's store beta: {sorted(rows_b)}"
        assert rows_b[name]["source_path"] == str(top / MOVES[src]), \
            f"{what}: {name}'s row points at {rows_b[name]['source_path']}, not its new path"
    assert rows_a == {}, f"{what}: memory rows landed in the caller's store alpha: {sorted(rows_a)}"


# =============================================================================================
# AC-1: the store comes from the memdir, never the cwd
# =============================================================================================

@pytest.mark.parametrize("mode", ["default", "store-from-memdir", "require-cwd-match",
                                  "explicit-other-project", "explicit-own-project"])
def test_the_store_comes_from_the_memdir(org, mode):
    """R1. The caller stands in store alpha; the memdir is beta's. The CLI's default and
    `--store-from-memdir` bridge into beta and leave alpha empty; `--require-cwd-match` refuses
    (exit 2) naming both roots, changing nothing; the MCP tool with `project=alpha` (another
    store) is a VerbArgsError naming both, changing nothing; with `project=beta` (the memdir's
    own) it runs as the default does. E at base: no such command / unknown tool."""
    org.start("alpha")
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    before = snapshot(mem)
    if mode in ("default", "store-from-memdir"):
        extra = ["--store-from-memdir"] if mode == "store-from-memdir" else []
        cp = org.organise(mem, "--apply", "--json", *extra, caller="alpha")
        assert cp.returncode == 0, said(cp)
        res = as_json(cp)
        assert res["exit"] == 0, res
        assert Path(res["store"]).resolve() == org.roots["beta"].resolve(), res["store"]
        _rows_in_beta_not_alpha(org, mem, mode)
    elif mode == "require-cwd-match":
        cp = org.organise(mem, "--apply", "--require-cwd-match", caller="alpha")
        assert cp.returncode == 2, said(cp)
        out = _out(cp)
        assert _names_root(out, org.roots["alpha"]) and _names_root(out, org.roots["beta"]), \
            f"the refusal does not name both roots:\n{said(cp)}"
        _unchanged(org, mem, before, 0, mode)
        assert org.rows("beta") == {} and org.rows("alpha") == {}
    else:
        project = "alpha" if mode == "explicit-other-project" else "beta"
        res, text = _mcp("rmx_memory_organise", {"memory_dir": str(mem), "action": "apply",
                                                 "project": project})
        if project == "alpha":
            assert res.get("isError") is True, f"another store's project ran: {text[:800]}"
            assert "VerbArgsError" in text, text[:800]
            assert _names_root(text, org.roots["alpha"]) and _names_root(text, org.roots["beta"]), \
                f"the VerbArgsError does not name both stores: {text[:800]}"
            _unchanged(org, mem, before, 0, mode)
            assert org.rows("beta") == {} and org.rows("alpha") == {}
        else:
            assert res.get("isError") is not True, text[:800]
            body = json.loads(text)
            assert body["exit"] == 0, body
            assert Path(body["store"]).resolve() == org.roots["beta"].resolve(), body["store"]
            _rows_in_beta_not_alpha(org, mem, mode)


@pytest.mark.parametrize("shape", ["relative", "symlink-target", "outside-projects", "slug-dir",
                                   "subdir"])
def test_a_memdir_not_given_as_its_projects_path_is_refused(org, shape):
    """R2. A memdir given as anything but `~/.claude/projects/<slug>/memory`, as given, exits 2
    with the fix text, and nothing changes: never `.resolve()`d before the lookup, and a
    subdir is not organised as if it were the memdir. E at base: no such command."""
    org.start("beta")
    cwd = None
    if shape == "symlink-target":
        real = fill_memdir(org.base / "real-memory")
        link = org.memdir("beta")
        link.parent.mkdir(parents=True)
        link.symlink_to(real)
        given, watched = str(real), real
    elif shape == "outside-projects":
        watched = fill_memdir(org.base / "loose" / "memory")
        given = str(watched)
    else:
        watched = fill_memdir(org.memdir("beta"))
        given = {"relative": "memory", "slug-dir": str(watched.parent),
                 "subdir": str(watched / "feedback")}[shape]
        cwd = watched.parent if shape == "relative" else None
    before = snapshot(watched)
    cp = org.organise(given, "--apply", caller="alpha", cwd=cwd)
    assert cp.returncode == 2, said(cp)
    assert "~/.claude/projects/<slug>/memory" in _out(cp), f"no fix text:\n{said(cp)}"
    _unchanged(org, watched, before, 0, shape)
    assert org.rows("beta") == {} and org.rows("alpha") == {}


@pytest.mark.parametrize("where", ["inside", "outside", "home-memdir"])
def test_an_unregistered_store_is_named_not_found_from_the_cwd(org, where):
    """R3. Store gamma exists but is neither supervised nor registered. Standing in it, its
    memdir is refused (exit 2) naming gamma and `rmx daemon start`, since only the caller's root
    would match. From another store its memdir is `no store`: files moved, no bridge, no row
    anywhere. The home dir's memdir resolves to the global store and is organised with its
    bridge `held (plan-27 Q4)`. E at base: no such command."""
    org.start("beta")
    if where == "home-memdir":
        mem = fill_memdir(org.home_memdir())
    else:
        gamma = org.add_store("gamma", register=False)
        mem = fill_memdir(org.memdir("gamma"))
    before = snapshot(mem)
    if where == "inside":
        cp = org.organise(mem, "--apply", caller="gamma")
        assert cp.returncode == 2, said(cp)
        assert _names_root(_out(cp), gamma) and "rmx daemon start" in _out(cp), said(cp)
        _unchanged(org, mem, before, 0, where)
        return
    cp = org.organise(mem, "--apply", "--json", caller="alpha")
    assert cp.returncode == 0, said(cp)
    res = as_json(cp)
    assert (mem / "feedback" / "feedback_alpha.md").is_file() and \
        not (mem / "feedback_alpha.md").exists(), f"{where}: the files were not organised"
    if where == "outside":
        assert res["store"] == "no store", res["store"]
        assert "no store" in str(res["bridge"]), res["bridge"]
        assert org.rows("gamma") == {}
    else:
        assert "held (plan-27 Q4)" in str(res["bridge"]), res["bridge"]
        assert not list(org.rmx_home.glob("catalog*.duckdb")), "the global store was written"
    assert org.rows("alpha") == {} and org.rows("beta") == {}


# =============================================================================================
# AC-2, AC-3: the plan, the preview, the index verdict
# =============================================================================================

def test_preview_changes_nothing_and_names_every_class(org):
    """R5. With no flag nothing changes (bytes, mtimes, rows); the preview names every row of
    the placement table the fixture hits with its count, 26.4's rewrite, `mtype_repair`, the
    projected `moved_legacy` / `refresh_pending`, `prose_lines`, the marker and git state, and
    the index verdict, whose rendered `MEMORY.md` is kept under the backups dir only (the staged
    copy removed). E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    org.bridge("beta", mem)
    org.seed_legacy("beta", mem, "project_two.md")
    before, rows_before = snapshot(mem), org.rows("beta")
    cp = org.organise(mem)
    assert cp.returncode == 0, said(cp)
    for word in ("duplicate_ids", "misfiled_savestates", "unplaceable", "by_prefix",
                 "type_mismatch", "mtype_repair", "moved_legacy", "refresh_pending",
                 "prose_lines", "index: ok"):
        assert word in cp.stdout, f"the preview does not name {word!r}:\n{said(cp)}"
    cp = org.organise(mem, "--json")
    assert cp.returncode == 0, said(cp)
    res = as_json(cp)
    _unchanged(org, mem, before, 0, "preview")
    assert org.rows("beta") == rows_before, "the preview wrote the store"
    plan = res["plan"]
    assert moves_of(mem, plan["moves"]) == MOVES, plan["moves"]
    assert rels(mem, plan["by_prefix"]) == BY_PREFIX, plan["by_prefix"]
    assert rels(mem, plan["unplaceable"]) == UNPLACEABLE, plan["unplaceable"]
    assert all(isinstance(u, dict) and u.get("reason") for u in plan["unplaceable"]), \
        f"an unplaceable file without its reason: {plan['unplaceable']}"
    assert rels(mem, plan["type_mismatch"]) == TYPE_MISMATCH, plan["type_mismatch"]
    assert rels(mem, plan["misfiled_savestates"]) == MISFILED, plan["misfiled_savestates"]
    assert rels(mem, plan["conflicts"]) == set(), plan["conflicts"]
    dups = {d[0]: rels(mem, d[1]) for d in plan["duplicate_ids"]}
    assert dups == {DUPLICATE[0]: DUPLICATE[1]}, plan["duplicate_ids"]
    assert [e["id"] for e in plan["normalise"]] == ["savestate_s2"], plan["normalise"]
    assert count(plan["mtype_repair"]) == 0, plan["mtype_repair"]
    assert plan["moved_legacy"] == 1, plan["moved_legacy"]
    assert isinstance(plan["refresh_pending"], int) and \
        plan["refresh_pending"] > plan["moved_legacy"], plan["refresh_pending"]
    assert res["prose"]["prose_lines"] == 1, res["prose"]
    assert res["marker"] == "absent", res["marker"]
    assert "untracked" in str(res["git"]), res["git"]
    assert Path(res["store"]).resolve() == org.roots["beta"].resolve(), res["store"]
    assert res["partition"] == "beta", res["partition"]
    idx = res["index"]
    assert idx["verdict"] == "ok", idx
    rendered = Path(idx["rendered"])
    assert rendered.is_file() and rendered.resolve().is_relative_to(org.backups.resolve()), idx
    assert not [p for p in org.backups.iterdir() if p.is_dir()], \
        f"the staged copy was left behind: {sorted(org.backups.iterdir())}"


def _prose_over(share: float) -> "list[str]":
    """Prose lines whose carried block takes `share` of the index's char budget."""
    want = int(share * memory_index.MAX_INDEX_CHARS)
    lines, total = [], 0
    while total < want:
        line = f"Prose line {len(lines):03d}: " + "carried hand-written index prose " * 3
        lines.append(line)
        total += len(line) + 1
    return lines


def test_apply_refuses_on_the_index_verdict_before_the_backup(org):
    """R6. Carried prose at 94% of the budget: the staged render refuses (`prose-share`), so
    `--apply` exits 4 before the backup and the first move; no archive, the dir byte-identical.
    E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"), prose=_prose_over(0.94))
    before = snapshot(mem)
    cp = org.organise(mem, "--apply")
    assert cp.returncode == 4, said(cp)
    assert "prose-share" in _out(cp), said(cp)
    _unchanged(org, mem, before, 0, "index refusal")


# =============================================================================================
# AC-4, AC-8: apply
# =============================================================================================

def test_apply_moves_nothing_when_the_backups_dir_cannot_be_written(org):
    """R7, as the lead ruled it (Q1 = a): the backups dir cannot be written (real mode bits).
    The lock file an earlier run left there is writable, so the lock is not what fails; AC-3's
    staged copy, which lives in the same dir and comes before the backup, is. The apply exits
    1 with no archive and the dir byte-identical: nothing moved. A backup that fails AFTER a
    successful stage has no test here (no real state found for it; GREEN adds one if it finds
    one, else ch-bsd's probe takes it). E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    before = snapshot(mem)
    org.backups.mkdir(parents=True)
    (org.backups / f"{mem.parent.name}.lock").write_text("", encoding="utf-8")
    os.chmod(org.backups, 0o500)
    try:
        cp = org.organise(mem, "--apply")
    finally:
        os.chmod(org.backups, 0o700)
    assert cp.returncode == 1, \
        f"the backups dir cannot be written: want exit 1, nothing moved\n{said(cp)}"
    _unchanged(org, mem, before, 0, "the backups dir cannot be written")


def _line_index(lines: list, pred, what: str, out: str) -> int:
    for i, ln in enumerate(lines):
        if pred(ln):
            return i
    raise AssertionError(f"no {what} line in the apply's output:\n{out}")


@pytest.mark.parametrize("shape", ["flat-path-keyed-sidecar", "flat-cut-index-hook",
                                   "marked-flat", "symlinked-memdir"])
def test_apply_files_every_memory_and_recall_still_finds_it(org, shape):
    """R8. `--apply` files every placeable memory with its mtime kept, leaves the
    `type_mismatch` and `duplicate_ids` files where they were, merges the marker's keys (a
    marked-flat dir keeps its own), keeps every curated hook on its line keyed by id with no
    `…`-ended sidecar value (26.7 AC-C, 26.1 r4), leaves no dead index link, logs the type
    rewrite between the backup and the bridge (AC-264 d); then recall finds a moved save-state's
    phrase, recall-state names the newest, the bridge's `moved_legacy` equals the preview's, and
    a second apply is a no-op with no new archive. E at base: no such command."""
    org.start("beta")
    marker = {"layout": 1, "placed_by": "lead"} if shape == "marked-flat" else None
    if shape == "symlinked-memdir":
        real = fill_memdir(org.base / "real-memory")
        mem = org.memdir("beta")
        mem.parent.mkdir(parents=True)
        mem.symlink_to(real)
    else:
        mem = fill_memdir(org.memdir("beta"), marker=marker,
                          cut_hook=shape == "flat-cut-index-hook")
    top = mem.resolve()
    org.bridge("beta", mem)
    org.seed_legacy("beta", mem, "project_two.md")
    before = snapshot(mem)
    pre = org.organise(mem, "--json")
    assert pre.returncode == 0, said(pre)
    pre_plan = as_json(pre)["plan"]
    cp = org.organise(mem, "--apply")
    assert cp.returncode == 0, said(cp)
    out = cp.stdout
    archives = org.archives()
    assert len(archives) == 1, archives
    for src, dst in MOVES.items():
        assert not (top / src).exists() and (top / dst).is_file(), f"{src} not filed at {dst}"
        assert (top / dst).stat().st_mtime_ns == before[src][1], f"{dst}: mtime not kept"
        if src != "savestate_s2.md":
            assert (top / dst).read_bytes() == before[src][0], f"{dst}: bytes changed"
    assert f"  type: {RS}" in (top / "savestates" / "savestate_s2.md").read_text()
    for r in STAY:
        assert (top / r).read_bytes() == before[r][0], f"{r} was moved or changed"
    mk = json.loads((top / MARKER).read_text(encoding="utf-8"))
    assert mk["layout"] == 1 and mk["backup"] == str(archives[0]), mk
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?([+-]\d\d:\d\d|Z)",
                        str(mk["organised"])), mk
    if shape == "marked-flat":
        assert mk["placed_by"] == "lead", f"the marker's own key was dropped: {mk}"
    side = json.loads((top / SIDECAR).read_text(encoding="utf-8"))
    assert not [k for k in side if k.endswith(".md")], f"a path-keyed sidecar entry: {side}"
    assert not [v for v in side.values() if str(v).endswith("…")], f"a cut sidecar value: {side}"
    index = (top / "MEMORY.md").read_text(encoding="utf-8")
    if shape != "flat-cut-index-hook":
        assert side.get("feedback_alpha") == CURATED_HOOK, side
        line = [ln for ln in index.splitlines() if "](feedback/feedback_alpha.md)" in ln]
        assert line and CURATED_HOOK in line[0], f"the curated hook is off its line:\n{index}"
    assert PROSE_LINE in index, "the prose line was not carried"
    assert links_dead(mem) == [], f"dead index links: {links_dead(mem)}"
    lines = out.splitlines()
    i_backup = _line_index(lines, lambda ln: ln.startswith("backup:"), "backup", out)
    after = lines[i_backup + 1:]
    i_rewrite = i_backup + 1 + _line_index(
        after, lambda ln: "savestate_s2" in ln and RS in ln, "rewrite (after the backup)", out)
    i_bridge = i_backup + 1 + _line_index(
        after, lambda ln: ln.startswith("bridge:"), "bridge (after the backup)", out)
    assert i_rewrite < i_bridge, \
        f"backup {i_backup}, rewrite {i_rewrite}, bridge {i_bridge}: not in that order:\n{out}"
    legacy = {int(m) for m in re.findall(r"^\s*moved_legacy: (\d+)\s*$",
                                         "\n".join(lines[i_bridge:]), re.M)}
    assert legacy == {pre_plan["moved_legacy"]} == {1}, \
        f"the bridge's moved_legacy {legacy} is not the preview's {pre_plan['moved_legacy']}"
    rc = org.rmx("memory", "recall", S1_PHRASE, "--json", "-k", "5", caller="beta")
    assert rc.returncode == 0 and "savestate_s1" in rc.stdout, said(rc)
    rs = org.rmx("recall-state", "--memory-dir", str(mem), "--json", caller="beta")
    assert rs.returncode == 0, said(rs)
    assert json.loads(rs.stdout)["savestate"]["id"] == "savestate_s3", rs.stdout[:800]
    snap1 = snapshot(mem)
    again = org.organise(mem, "--apply")
    assert again.returncode == 0, said(again)
    _unchanged(org, mem, snap1, 1, "the second apply")


def test_apply_never_overwrites_a_conflict(org):
    """R9 (the planned-target-exists case; a target that appears during the run needs a seam
    in src, so the spec's #risks gives it to ch-bsd's probe). `feedback/feedback_alpha.md`
    already holds another memory: both files are kept and the conflict is listed.
    E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    other = gmd(mem, "feedback/feedback_alpha.md", mtype="feedback", mid="feedback_alpha_other",
                body="Another memory filed under the same name.")
    other_bytes = other.read_bytes()
    before = snapshot(mem)
    cp = org.organise(mem, "--apply", "--json")
    assert cp.returncode == 0, said(cp)
    res = as_json(cp)
    assert (mem / "feedback_alpha.md").read_bytes() == before["feedback_alpha.md"][0]
    assert other.read_bytes() == other_bytes, "the existing target was overwritten"
    assert {"feedback_alpha.md", "feedback/feedback_alpha.md"} & rels(mem, res["plan"]["conflicts"]), \
        f"the conflict is not listed: {res['plan']['conflicts']}"


def _git(top: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(top), "-c", "user.name=t", "-c", "user.email=t@t",
                           "-c", "commit.gpgsign=false", *args], check=True,
                          capture_output=True, text=True, timeout=HANG_GUARD_S).stdout


@pytest.mark.parametrize("tracked", ["all", "two-of-many"])
def test_apply_in_a_git_tracked_dir_stages_and_stops(org, tracked):
    """R10. The memdir sits in a git repo (`~/.claude`, as live) with dirt outside it. Tracked
    moves are staged as renames (never a delete plus an untracked file); the index, the marker
    and the rewritten save-state are staged; the bridge ran; the commit command names its paths
    after `--` and never `-a`; the dirt is counted; exit 3. E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    top = org.home / ".claude"
    _git(top, "init", "-q")
    (top / "settings.json").write_text("{}\n", encoding="utf-8")
    mrel = mem.relative_to(top)
    if tracked == "all":
        paths = [str(mrel / k) for k in snapshot(mem)]
    else:
        paths = [str(mrel / "MEMORY.md"), str(mrel / "feedback_alpha.md")]
    _git(top, "add", "settings.json", *paths)
    _git(top, "commit", "-q", "-m", "fixture")
    (top / "settings.json").write_text('{"dirty": true}\n', encoding="utf-8")
    (top / "notes.txt").write_text("untracked dirt\n", encoding="utf-8")
    moved_tracked = {str(mrel / s): str(mrel / d) for s, d in MOVES.items()
                     if str(mrel / s) in paths}
    cp = org.organise(mem, "--apply", "--json")
    assert cp.returncode == 3, said(cp)
    res = as_json(cp)
    status = _git(top, "status", "--porcelain=v1", "--untracked-files=all").splitlines()
    renamed = {}
    for ln in status:
        if ln[0] == "R":
            old, new = ln[3:].split(" -> ")
            renamed[old] = new
    for old, new in moved_tracked.items():
        assert renamed.get(old) == new, f"{old} is not staged as a rename to {new}:\n" + \
            "\n".join(status)
    deleted = [ln for ln in status if "D" in ln[:2] and ln[3:].startswith(str(mrel))]
    assert not deleted, "a tracked move shows as a delete:\n" + "\n".join(status)
    staged = {ln[3:].split(" -> ")[-1]: ln[0] for ln in status if ln[0] not in " ?"}
    for want in ("MEMORY.md", MARKER, "savestates/savestate_s2.md"):
        assert str(mrel / want) in staged, f"{want} is not staged:\n" + "\n".join(status)
    st = res["staged"]
    cmd = st["commit_command"]
    assert " commit " in cmd and " -- " in cmd and not re.search(r"\s-a\b", cmd), cmd
    assert shlex.split(cmd)[:3] == ["git", "-C", str(top.resolve())] or \
        shlex.split(cmd)[:3] == ["git", "-C", str(top)], cmd
    assert st["dirty_outside"] >= 2, st
    assert isinstance(res["bridge"], dict) and not res["bridge"].get("deferred") and \
        not res["bridge"].get("error"), res["bridge"]


def _cards(base: Path) -> Path:
    cards = base / "cards"
    cards.mkdir()
    for i in range(3):
        (cards / f"card{i}.md").write_text(
            f'---\ngmd: "0.1"\nid: card-{i}\ntitle: "Card {i}"\ntags: [session]\n---\n'
            f"# Card {i} {{#root}}\n\nSession card {i} body.\n", encoding="utf-8")
    return cards


def _job_status(root: Path, job: str) -> str:
    r = dm.call(root, "ingest_gmd_status", {"job_id": job}, timeout=HANG_GUARD_S, retries=0)
    return ((r.get("result") or {}).get("job") or {}).get("status")


def _bridge_terms(text: str) -> dict:
    return {t: int(n) for t, n in re.findall(
        r"^\s*(moved|stale_before|forced|moved_legacy): (\d+)\s*$", text, re.M)}


def test_a_deferred_bridge_is_said_and_keeps_check_red(org):
    """R11 (busy is not absent, on a real daemon). Another ingest job holds beta's slot, parked
    at its first yield by the held-writer gate, and `RMX_BRIDGE_WAIT_S` is small: the apply says
    `bridge: DEFERRED behind ingest job <id>` and prints no counts (never zeros); once the job
    ends `--check` stays red (exit 1) until a bridge has run; after one
    `rmx ingest-gmd --as-memory <memdir>` it is green and the bridge's terms equal the preview's
    projection. E at base: no such command."""
    root = org.roots["beta"]
    hd = HeldWriterDaemon(root, flush_s=3600, yield_gate=True)
    org.held["beta"] = hd
    rmx_sandbox.register_spawn(hd.pid, root, "26.5 RED R11: beta's held-writer daemon")
    mem = fill_memdir(org.memdir("beta"), check_clean=True)
    org.bridge("beta", mem)
    org.seed_legacy("beta", mem, "project_two.md")
    pre = org.organise(mem, "--json")
    assert pre.returncode == 0, said(pre)
    plan = as_json(pre)["plan"]
    r = dm.call(root, "partition_add", {"name": "cards"}, timeout=HANG_GUARD_S)
    assert r.get("ok"), r
    hd.park()
    r = dm.call(root, "ingest_gmd_start", {"targets": [str(_cards(org.base))],
                                           "partition": "cards"}, timeout=HANG_GUARD_S)
    assert r.get("ok") and r["result"].get("job_id"), r
    job = r["result"]["job_id"]
    wait_for(lambda: hd.parked() is not None or _job_status(root, job) != "running",
             what="the held ingest job to park at its first yield")
    assert hd.parked() is not None, f"the job ended ({_job_status(root, job)}) unparked"
    cp = org.organise(mem, "--apply", RMX_BRIDGE_WAIT_S="0.5")
    hd.unpark()
    wait_for(lambda: _job_status(root, job) != "running", what=f"ingest job {job} to end")
    assert cp.returncode == 0, said(cp)
    lines = cp.stdout.splitlines()
    i_def = _line_index(lines, lambda ln: ln.startswith(f"bridge: DEFERRED behind ingest job {job}"),
                        "DEFERRED", cp.stdout)
    zeros = re.findall(r"^\s*(?:moved|stale_before|forced|moved_legacy|mtype_normalised|"
                       r"embedded)\s*[:=]\s*0\b", "\n".join(lines[i_def:]), re.M)
    assert not zeros, f"a deferred bridge printed zero counts {zeros}:\n{cp.stdout}"
    chk = org.organise(mem, "--check")
    assert chk.returncode == 1 and "refresh_pending" in _out(chk), said(chk)
    br = org.rmx("ingest-gmd", "--as-memory", str(mem), caller="beta")
    assert br.returncode == 0, said(br)
    terms = _bridge_terms(_out(br))
    assert sum(terms.values()) == plan["refresh_pending"], (terms, plan["refresh_pending"])
    assert terms.get("moved_legacy", 0) == plan["moved_legacy"], (terms, plan["moved_legacy"])
    chk = org.organise(mem, "--check")
    assert chk.returncode == 0, said(chk)


def test_apply_refuses_when_the_resolved_daemon_is_down(org):
    """R12. beta's daemon is stopped: `--apply` exits 2 naming `rmx daemon start` before the
    backup, so the bridge never falls back to an in-process writer and nothing is half done.
    E at base: no such command."""
    org.start("beta")
    org.stop("beta")
    mem = fill_memdir(org.memdir("beta"))
    before = snapshot(mem)
    cp = org.organise(mem, "--apply")
    assert cp.returncode == 2, said(cp)
    assert "rmx daemon start" in _out(cp), said(cp)
    _unchanged(org, mem, before, 0, "daemon down")
    assert org.rows("beta") == {}


# =============================================================================================
# AC-5: rollback is per id
# =============================================================================================

_ASIDE = re.compile(r"kept current (\S+); archive copy set aside at (\S+)")


@pytest.mark.parametrize("archive", ["flat", "marked"])
def test_rollback_is_per_id(org, archive):
    """R13. After an apply, a save-state is re-saved and two feedback memories are edited;
    `--rollback <archive> --prefer-archive feedback_beta`: an edited file keeps its new bytes
    (flat archive: at its archive path; marked: where it is) and its archive copy goes aside
    with the line; `feedback_beta` swaps (archive bytes back, current aside); the save-state the
    apply re-typed but nobody edited gets its archive bytes back, not set aside; the rest come
    back with their mtimes; the prose line kept, every link resolves. Flat: the marker aside,
    `is_organised` False, no `savestates/`, `refresh_pending: 0`. Marked: the archived marker
    bytes. recall-state resumes the re-save. E at base: no such command."""
    org.start("beta")
    marked = archive == "marked"
    mem = fill_memdir(org.memdir("beta"), marker={"layout": 1} if marked else None)
    org.bridge("beta", mem)
    before = snapshot(mem)
    ap = org.organise(mem, "--apply", "--json")
    assert ap.returncode == 0, said(ap)
    arc = as_json(ap)["backup"]
    s3 = mem / "savestates" / "savestate_s3.md"
    s3.write_text(s3.read_text(encoding="utf-8").replace("updated: 2026-11-03",
                                                         "updated: 2026-11-04")
                  + "\nRe-saved after the apply: amber resave marker.\n", encoding="utf-8")
    edited = {}
    for f in ("feedback/feedback_alpha.md", "feedback/feedback_beta.md"):
        p = mem / f
        p.write_text(p.read_text(encoding="utf-8") + "\nEdited after the apply.\n",
                     encoding="utf-8")
        edited[f] = p.read_bytes()
    rb = org.organise(mem, "--rollback", arc, "--prefer-archive", "feedback_beta")
    assert rb.returncode == 0, said(rb)
    out = _out(rb)
    asides = {Path(cur).name: Path(aside) for cur, aside in _ASIDE.findall(out)}
    # edited, kept current
    alpha = "feedback_alpha.md" if not marked else "feedback/feedback_alpha.md"
    assert (mem / alpha).read_bytes() == edited["feedback/feedback_alpha.md"], \
        f"the edited feedback_alpha is not kept at {alpha}"
    if not marked:
        assert not (mem / "feedback" / "feedback_alpha.md").exists()
    assert "feedback_alpha.md" in asides, f"no aside line for feedback_alpha:\n{out}"
    a_alpha = asides["feedback_alpha.md"]
    assert a_alpha.read_bytes() == before["feedback_alpha.md"][0], a_alpha
    assert a_alpha.resolve().is_relative_to(org.backups.resolve()) and \
        a_alpha.resolve().parts[len(org.backups.resolve().parts)].startswith("aside-"), a_alpha
    # --prefer-archive: the archive's bytes back, the current ones aside
    assert (mem / "feedback_beta.md").read_bytes() == before["feedback_beta.md"][0], \
        "--prefer-archive did not restore feedback_beta's archive bytes"
    assert not (mem / "feedback" / "feedback_beta.md").exists()
    aside_bytes = [p.read_bytes() for p in org.backups.rglob("*.md")
                   if p.parent != org.backups and p.name == "feedback_beta.md"]
    assert edited["feedback/feedback_beta.md"] in aside_bytes, \
        "feedback_beta's current bytes were not set aside"
    # the re-save kept, the re-typed save-state restored
    s3_at = mem / ("savestates/savestate_s3.md" if marked else "savestate_s3.md")
    assert "amber resave marker" in s3_at.read_text(encoding="utf-8"), f"re-save not at {s3_at}"
    assert (mem / "savestate_s2.md").read_bytes() == before["savestate_s2.md"][0], \
        "the re-typed, unedited save-state did not get its archive bytes back"
    assert "savestate_s2.md" not in asides, f"savestate_s2 was set aside:\n{out}"
    skip = {"feedback_alpha.md", "feedback_beta.md", "savestate_s3.md", MARKER, SIDECAR,
            "MEMORY.md"}
    after = snapshot(mem)
    rest = {k: v for k, v in before.items() if k not in skip}
    bad = _restored(rest, {k: after[k] for k in rest if k in after})
    assert not bad, f"not restored with bytes and mtime:\n{bad}"
    index = (mem / "MEMORY.md").read_text(encoding="utf-8")
    assert PROSE_LINE in index, "the prose line was lost"
    assert links_dead(mem) == [], f"dead index links: {links_dead(mem)}"
    if marked:
        assert (mem / MARKER).read_bytes() == before[MARKER][0], "the archived marker is not back"
    else:
        assert not (mem / MARKER).exists(), "a flat rollback kept the marker"
        assert memory_layout.is_organised(mem) is False
        assert not (mem / "savestates").exists(), "a flat rollback left savestates/"
        chk = org.organise(mem, "--check", "--json")
        assert as_json(chk)["plan"]["refresh_pending"] == 0, said(chk)
    rs = org.rmx("recall-state", "--memory-dir", str(mem), "--json", caller="beta")
    assert rs.returncode == 0, said(rs)
    got = json.loads(rs.stdout)["savestate"]
    assert got["id"] == "savestate_s3" and "amber resave marker" in got["body"], got


@pytest.mark.parametrize("case", ["another-memdirs-archive", "missing-archive",
                                  "archive-with-apply"])
def test_rollback_refuses_an_archive_that_is_not_this_dirs(org, case):
    """R14. A rollback to another memdir's archive, or to a missing file, exits 2 naming it;
    `archive` with `action=apply` on the MCP tool is a VerbArgsError. Nothing changes.
    E at base: no such command / unknown tool."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    arc = str(org.base / "no-such-archive.tar.gz")
    if case == "another-memdirs-archive":
        org.add_store("gamma", register=False)
        other = fill_memdir(org.memdir("gamma"))
        oa = org.organise(other, "--apply", "--json")
        assert oa.returncode == 0, said(oa)
        arc = as_json(oa)["backup"]
    before, n = snapshot(mem), len(org.archives())
    if case == "archive-with-apply":
        res, text = _mcp("rmx_memory_organise", {"memory_dir": str(mem), "action": "apply",
                                                 "archive": arc, "root": str(org.roots["beta"])})
        assert res.get("isError") is True and "VerbArgsError" in text, text[:800]
    else:
        cp = org.organise(mem, "--rollback", arc)
        assert cp.returncode == 2, said(cp)
        assert arc in _out(cp), f"the refusal does not name the archive:\n{said(cp)}"
    _unchanged(org, mem, before, n, case)


# =============================================================================================
# AC-6: check
# =============================================================================================

_CHECK = ["a-file-to-move", "misfiled-stem", "mistyped-savestate", "duplicate-id",
          "hand-moved-file-with-a-legacy-row", "mtype-repair", "index-refuse",
          "only-reported-classes", "clean"]


@pytest.mark.parametrize("case", _CHECK)
def test_check_fails_on_each_finding_and_writes_nothing(org, case):
    """R15. On a clean organised dir, bridged: each finding alone makes `--check` exit 1 and
    names it (`moved_legacy: 1` on its own line for a hand-moved file whose legacy row stayed);
    `type_mismatch`, `by_prefix` and `unplaceable` alone, and the clean dir, exit 0. Bytes and
    rows unchanged. E at base: no such command."""
    org.start("beta")
    mem = organised_memdir(org.memdir("beta"))
    want, word = 1, None
    if case == "a-file-to-move":
        gmd(mem, "project_new.md", mtype="project")
        word = "project_new"
    elif case == "misfiled-stem":
        gmd(mem, "feedback/savestate_mis.md", mtype="project")
        word = "savestate_mis"
    elif case == "mistyped-savestate":
        gmd(mem, "savestates/savestate_c2.md", mtype="project", updated="2026-11-02")
        word = "savestate_c2"
    elif case == "only-reported-classes":
        gmd(mem, "feedback/project_x.md", mtype="project")
        gmd(mem, "feedback/feedback_untyped.md", mtype=None)
        (mem / "notes_plain.md").write_text("# Plain\n\nNo frontmatter.\n", encoding="utf-8")
        want = 0
    elif case == "clean":
        want = 0
    elif case == "hand-moved-file-with-a-legacy-row":
        # Bridged where it stood (the top level), with a legacy row on that path, then moved
        # by hand into its folder: the bridge has not seen the move.
        os.replace(mem / "project" / "project_one.md", mem / "project_one.md")
    org.bridge("beta", mem)
    if case == "duplicate-id":
        gmd(mem, "project/dup_x.md", mtype="project", mid="twin_x")
        gmd(mem, "feedback/dup_y.md", mtype="feedback", mid="twin_x")
        word = "twin_x"
    elif case == "hand-moved-file-with-a-legacy-row":
        org.seed_legacy("beta", mem, "project_one.md")
        os.replace(mem / "project_one.md", mem / "project" / "project_one.md")
        word = "refresh_pending"
    elif case == "mtype-repair":
        org.retype("beta", "feedback_alpha", RS)
        word = "mtype_repair"
    elif case == "index-refuse":
        (mem / "MEMORY.md").write_text(index_text([], prose=_prose_over(0.94)), encoding="utf-8")
        gmd(mem, "project_late.md", mtype="project")
        word = "refuse(prose-share)"
    before, rows_before = snapshot(mem), org.rows("beta")
    cp = org.organise(mem, "--check")
    assert cp.returncode == want, said(cp)
    out = _out(cp)
    if word:
        assert word in out, f"--check does not name {word!r}:\n{said(cp)}"
    if case == "hand-moved-file-with-a-legacy-row":
        assert re.search(r"^\s*moved_legacy: 1\s*$", out, re.M), said(cp)
    if case == "only-reported-classes":
        for w in ("type_mismatch", "by_prefix", "unplaceable"):
            assert w in out, f"--check does not report {w}:\n{said(cp)}"
    _unchanged(org, mem, before, 0, f"--check ({case})")
    assert org.rows("beta") == rows_before, "--check wrote the store"


# =============================================================================================
# AC-7 / AC-4 step 7: the sticky rows bug-213 left are repaired once
# =============================================================================================

def test_apply_repairs_sticky_rows_once(org):
    """R18. beta holds bug-213's wrong row (`feedback/savestate_misfiled.md`, a `project` file,
    stored `session/recall-state`, its hash unchanged so a bridge skips it): the preview counts
    `mtype_repair: 1`; the apply repairs it through the hash clear (`forced: 1`); a second
    apply repairs 0. E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    org.bridge("beta", mem)
    org.retype("beta", "savestate_misfiled", RS)
    pre = org.organise(mem, "--json")
    assert pre.returncode == 0, said(pre)
    rep = as_json(pre)["plan"]["mtype_repair"]
    assert count(rep) == 1, rep
    ap = org.organise(mem, "--apply", "--json")
    assert ap.returncode == 0, said(ap)
    assert count(as_json(ap)["forced"]) == 1, as_json(ap)["forced"]
    assert org.rows("beta")["savestate_misfiled"]["mtype"] == "project"
    again = org.organise(mem, "--json")
    assert count(as_json(again)["plan"]["mtype_repair"]) == 0, said(again)
    ap2 = org.organise(mem, "--apply", "--json")
    assert ap2.returncode == 0, said(ap2)
    assert count(as_json(ap2).get("forced") or 0) == 0, said(ap2)


# =============================================================================================
# AC-8: the rollback is named, and the verb runs alone
# =============================================================================================

@pytest.mark.parametrize("case", ["named", "locked", "unreadable-marker"])
def test_apply_names_its_rollback_and_runs_alone(org, case):
    """R20. The apply prints `rollback: rmx memory organise <memdir> --rollback <archive>` after
    the backup and as its last line, equal to the marker's `backup`, and that line run in a
    shell exactly as printed restores the dir. With the lock held by another process (this
    test's), exit 2 naming its pid; with an unreadable marker, exit 2 naming it; nothing changes
    in either. E at base: no such command."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    if case == "unreadable-marker":
        (mem / MARKER).write_text("{not json\n", encoding="utf-8")
    before = snapshot(mem)
    if case == "named":
        cp = org.organise(mem, "--apply")
        assert cp.returncode == 0, said(cp)
        lines = [ln for ln in cp.stdout.splitlines() if ln.strip()]
        last = lines[-1]
        assert last.startswith("rollback: rmx memory organise "), f"last line {last!r}"
        i_backup = _line_index(lines, lambda ln: ln.startswith("backup:"), "backup", cp.stdout)
        i_roll = _line_index(lines, lambda ln: ln.startswith("rollback:"), "rollback", cp.stdout)
        assert i_backup < i_roll, cp.stdout
        command = last[len("rollback: "):]
        argv = shlex.split(command)
        arc = json.loads((mem / MARKER).read_text(encoding="utf-8"))["backup"]
        assert argv[argv.index("--rollback") + 1] == arc, (argv, arc)
        assert argv[:4] == ["rmx", "memory", "organise", str(mem)], argv
        rb = org.run_shell(command)
        assert rb.returncode == 0, said(rb)
        bad = _restored(before, snapshot(mem))
        assert not bad, f"the printed rollback did not restore the dir:\n{bad}"
        return
    if case == "locked":
        org.backups.mkdir(parents=True, exist_ok=True)
        fd = os.open(org.backups / f"{mem.parent.name}.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.write(fd, str(os.getpid()).encode())
            cp = org.organise(mem, "--apply")
        finally:
            os.close(fd)
        assert cp.returncode == 2, said(cp)
        assert str(os.getpid()) in _out(cp), f"the refusal does not name pid {os.getpid()}"
    else:
        cp = org.organise(mem, "--apply")
        assert cp.returncode == 2, said(cp)
        assert MARKER in _out(cp), f"the refusal does not name the marker:\n{said(cp)}"
    _unchanged(org, mem, before, 0, case)


# =============================================================================================
# GREEN's own (green-265): AC-4 step 1 on a real state RED's set does not reach
# =============================================================================================

def test_a_backup_that_fails_rewrites_and_moves_nothing(monkeypatch):
    """AC-4 step 1 ("a failed backup moves nothing: exit 1"), on a real state: a file under the
    memory dir that the backup cannot read (mode 000; a dotfile, so the memory walk and the
    plan never read it). No move is planned, so no staged copy is made (R7 covers a failed
    stage); a save-state in `savestates/` still needs its type rewrite, so the apply is not a
    no-op and reaches the backup. The backup fails: exit 1, no archive, the rewrite NOT made,
    the dir byte-identical. File-only (the slug matches no store), so no daemon is needed.
    Added by GREEN where RED's tests leave a gap (Q1 = a: a backup that fails after a stage
    has no real state here, its archive name is never predictable; this pins the step itself).
    """
    from tests.memory_organise_support import make_org
    o = make_org(monkeypatch, stores=("alpha",))
    mem = o.projects / "-no-such-265-backup" / "memory"
    gmd(mem, "feedback/feedback_keep.md", mtype="feedback")
    gmd(mem, "savestates/savestate_t1.md", mtype="project", updated="2026-11-01")
    (mem / MARKER).write_text('{"layout": 1}\n', encoding="utf-8")
    secret = mem / ".unreadable-note"
    secret.write_text("the backup cannot read this\n", encoding="utf-8")
    os.chmod(secret, 0)
    try:
        before = {k: v for k, v in snapshot_nonsecret(mem, secret).items()}
        cp = o.organise(mem, "--apply")
        assert cp.returncode == 1, said(cp)
        assert "backup" in _out(cp), f"the failure does not name the backup:\n{said(cp)}"
        assert o.archives() == [], f"an archive was left: {o.archives()}"
        after = snapshot_nonsecret(mem, secret)
        assert after == before, f"the memory dir changed:\n{diff(before, after)}"
        assert "  type: project" in (mem / "savestates" / "savestate_t1.md").read_text(), \
            "the type rewrite ran before (or without) the backup"
    finally:
        os.chmod(secret, 0o600)
        o.stop_all()


def snapshot_nonsecret(mem: Path, secret: Path) -> dict:
    """`snapshot` of the dir with the unreadable file stated by its mode, not read."""
    st = secret.stat()
    os.chmod(secret, 0o600)
    try:
        snap = snapshot(mem)
    finally:
        os.chmod(secret, st.st_mode & 0o7777)
    return snap


# =============================================================================================
# bsd-265's round (A4): `workflow/bullshit/bsd-265-d48720ad.md` #b1, #s1, #s2, #m7
# =============================================================================================

_WRITER = r'''
import os, sys, time
trigger, target, token = sys.argv[1], sys.argv[2], sys.argv[3]
deadline = time.monotonic() + 300
while not os.path.exists(trigger):
    if time.monotonic() > deadline:
        sys.exit("writer: the first move never landed")
    time.sleep(0.0005)
data = open(target, "rb").read().decode() + "\nWritten during the apply: " + token + "\n"
tmp = os.path.join(os.path.dirname(target), "." + os.path.basename(target) + ".w-tmp")
with open(tmp, "w") as f:
    f.write(data)
os.replace(tmp, target)
print("wrote", time.time(), flush=True)
'''


def _many(mem: Path, n: int) -> None:
    """`n` more top-level feedback memories: a fixture of 100 files or more (#b1's RED)."""
    for i in range(n):
        gmd(mem, f"feedback_bulk_{i:03d}.md", mtype="feedback")


def _track(org, mem: Path, rels: list) -> Path:
    """`~/.claude` as a git repo (as live) tracking `rels` of the memdir."""
    top = org.home / ".claude"
    _git(top, "init", "-q", "--template=")
    mrel = mem.relative_to(top)
    _git(top, "add", "--", *[str(mrel / r) for r in rels])
    _git(top, "commit", "-q", "-m", "fixture")
    return top


def _rollback_line(text: str) -> "str | None":
    lines = [ln for ln in text.splitlines() if ln.startswith("rollback: ")]
    return lines[-1][len("rollback: "):] if lines else None


def test_rollback_keeps_a_write_made_during_the_apply(org):
    """265-B1 (spec `#d6-record`, AC-4 step 3's "a save-state or an agent may write during the
    run"). A real writer process waits for the apply's first move, then rewrites the file the
    apply moves LAST (the probe q2 shape, an atomic rename). Its bytes move with the file; the
    printed rollback must keep them: kept current (a flat archive: at its archive path) with the
    `kept current` line and the archive copy aside, never restored over. The record must be what
    the apply wrote (the backup manifest's sha for a move), not the disk after the last move. The
    first 15 moves are tracked (`git mv`, a process each), so the window between the first move
    and the last is wide. E at d48720ad: the writer's bytes are restored over."""
    org.start("beta")
    # A flat dir of top-level files only (the probe's live shape: every file at the top), so the
    # last move is a top-level file: 120 feedback memories and three save-states.
    mem = org.memdir("beta")
    _many(mem, 120)
    for i, day in enumerate(("2026-11-01", "2026-11-02", "2026-11-03")):
        gmd(mem, f"savestate_b1_{i}.md", mtype=RS, updated=day)
    pre = org.organise(mem, "--json")
    assert pre.returncode == 0, said(pre)
    moves = as_json(pre)["plan"]["moves"]
    assert len(moves) >= 100, f"fixture: {len(moves)} moves"
    _track(org, mem, [m["from"] for m in moves[:15]])
    target, trigger = moves[-1]["from"], mem / moves[0]["to"]
    assert "/" not in target, f"fixture: the last move {target} is not a top-level file"
    token = "amber-writer-265b1"
    writer = subprocess.Popen(
        [sys.executable, "-c", _WRITER, str(trigger), str(mem / target), token],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        ap = org.organise(mem, "--apply")
        wout, werr = writer.communicate(timeout=HANG_GUARD_S)
    finally:
        if writer.poll() is None:
            writer.kill()
            writer.wait(timeout=HANG_GUARD_S)
    assert writer.returncode == 0 and wout.startswith("wrote"), f"writer: {wout} {werr}"
    assert ap.returncode in (0, 3), said(ap)
    moved_to = mem / moves[-1]["to"]
    assert moved_to.is_file() and token in moved_to.read_text(encoding="utf-8"), \
        f"fixture: the write did not land before {target}'s move (the race was lost)"
    line = _rollback_line(ap.stdout)
    assert line, f"no rollback line:\n{said(ap)}"
    rb = org.run_shell(line)
    assert rb.returncode in (0, 3), said(rb)
    kept = mem / target
    assert kept.is_file() and token in kept.read_text(encoding="utf-8"), (
        f"265-B1: the write made during the apply was restored over at {target}: the rollback "
        f"read it as the apply's output\n{said(rb)}")
    out = rb.stdout + rb.stderr
    asides = {Path(cur).name: Path(aside) for cur, aside in _ASIDE.findall(out)}
    assert Path(target).name in asides, f"no `kept current` line for {target}:\n{out}"
    assert token not in asides[Path(target).name].read_text(encoding="utf-8"), \
        "the aside copy is not the archive's"


def test_rollback_stages_only_what_git_tracked(org):
    """265-S1 (AC-5 "stages its moves and restored files", the lead's reading): in a repo that
    tracks 2 of the memdir's files, the rollback stages the inverse of what the apply staged,
    tracked paths only. After the apply and the rollback no untracked file shows a new `A`,
    the untracked files stay untracked, and the printed commit names only tracked paths.
    E at d48720ad: every restored untracked file is staged `A`."""
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    top = _track(org, mem, ["MEMORY.md", "feedback_alpha.md"])
    mrel = str(mem.relative_to(top))
    tracked = set(_git(top, "ls-files", "--", mrel).split())
    ap = org.organise(mem, "--apply", "--json")
    assert ap.returncode == 3, said(ap)
    arc = as_json(ap)["backup"]
    rb = org.organise(mem, "--rollback", arc, "--json")
    assert rb.returncode == 3, said(rb)
    res = as_json(rb)
    status = _git(top, "status", "--porcelain=v1", "--untracked-files=all").splitlines()
    added = [ln for ln in status if ln[0] == "A" and ln[3:].startswith(mrel)
             and ln[3:].split(" -> ")[-1] not in tracked]
    assert not added, ("265-S1: the rollback staged untracked files as new additions:\n"
                       + "\n".join(added[:20]) + f"\n({len(added)} in all)")
    assert f"?? {mrel}/project_one.md" in status, "an untracked file did not stay untracked"
    cmd = shlex.split(res["staged"]["commit_command"])
    paths = cmd[cmd.index("--") + 1:]
    allowed = tracked | {f"{mrel}/feedback/feedback_alpha.md"}
    assert set(paths) <= allowed, f"the commit names untracked paths: {sorted(set(paths) - allowed)}"


def test_an_interrupted_apply_names_its_rollback(org):
    """265-S2 (AC-8: "with any failure after the backup, the apply prints `rollback: …`"). A
    real SIGINT to the CLI once the first move has landed (after the backup): stderr names the
    archive and the rollback command, and that command, run as printed, restores the dir.
    E at d48720ad: `Aborted!` and no rollback line."""
    import signal
    from tests.task21_1_support import rmx_bin
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"))
    _many(mem, 120)
    pre = org.organise(mem, "--json")
    assert pre.returncode == 0, said(pre)
    trigger = mem / as_json(pre)["plan"]["moves"][0]["to"]
    before = snapshot(mem)
    proc = subprocess.Popen([rmx_bin(), "memory", "organise", str(mem), "--apply"],
                            env=org.env("alpha"), cwd=str(org.roots["alpha"].parent),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        wait_for(lambda: trigger.exists() or proc.poll() is not None,
                 what="the apply's first move", interval=0.0005)
        assert proc.poll() is None, "fixture: the apply ended before the interrupt"
        os.kill(proc.pid, signal.SIGINT)
        out, err = proc.communicate(timeout=HANG_GUARD_S)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=HANG_GUARD_S)
    arcs = org.archives()
    assert len(arcs) == 1, f"fixture: the interrupt did not come after the backup: {arcs}"
    text = f"exit {proc.returncode}\n--- stdout ---\n{out[-3000:]}\n--- stderr ---\n{err[-3000:]}"
    line = _rollback_line(err)
    assert line and str(arcs[0]) in err, \
        f"265-S2: an interrupted apply named no rollback command on stderr\n{text}"
    argv = shlex.split(line)
    assert argv[argv.index("--rollback") + 1] == str(arcs[0]), (argv, arcs)
    rb = org.run_shell(line)
    assert rb.returncode == 0, said(rb)
    bad = _restored(before, snapshot(mem))
    assert not bad, f"the printed rollback did not restore the dir:\n{bad}"


def test_rollback_restores_the_archive_mtime_of_an_unchanged_file(org):
    """265-M7 (AC-5: "the rest back with mtimes"). A marked dir with an index and its score
    sidecar written before the apply (as live): after the apply and the rollback, every file
    whose bytes equal the archive's also has the archive's mtime (`.memory_scores.json`, which
    the apply rewrites with equal bytes, in the probe). E at d48720ad: equal bytes, new mtime."""
    import io
    org.start("beta")
    mem = fill_memdir(org.memdir("beta"), marker={"layout": 1})
    memory_index.write(mem, out=io.StringIO())
    old = 1793000000.0
    for name in ("MEMORY.md", ".memory_scores.json", SIDECAR):
        assert (mem / name).is_file(), f"fixture: no {name} before the apply"
        os.utime(mem / name, (old, old))
    before = snapshot(mem)
    ap = org.organise(mem, "--apply", "--json")
    assert ap.returncode == 0, said(ap)
    rb = org.organise(mem, "--rollback", as_json(ap)["backup"], "--json")
    assert rb.returncode == 0, said(rb)
    after = snapshot(mem)
    stale = sorted(k for k, (data, mt) in before.items()
                   if Path(k).name != ".memory_index.lock" and k in after
                   and after[k][0] == data and after[k][1] != mt)
    assert not stale, f"265-M7: equal bytes, a new mtime after the rollback: {stale}"


# =============================================================================================
# GREEN's own (green-265 A4): every hint of `memory_organise.ORGANISE_LINES`, followed as printed
# (PATTERN hint-route-not-followed `#class-fix`; `test_hint_census_ratchet` registers the table)
# =============================================================================================

def _table_line(cls: str, text: str) -> "re.Match":
    """The table's line for `cls` as a regex (each field a named group), found in `text`."""
    import string
    from refmatrix import memory_organise as mo
    rx, seen = "", set()
    for lit, field, _spec, _conv in string.Formatter().parse(mo.ORGANISE_LINES[cls]):
        rx += re.escape(lit)
        if field is not None:
            rx += f"(?P={field})" if field in seen else f"(?P<{field}>.+?)"
            seen.add(field)
    m = re.search(rx + r"$", text, re.M)
    assert m, f"[{cls}] the table's line is not printed:\n{text}"
    return m


def _follow_daemon_start(org, name: str, m: "re.Match", cls: str) -> None:
    """Run the line's `rmx daemon start` in the dir it names, as printed; the store's daemon
    then answers (stopped at teardown with the test's own)."""
    routes = re.findall(r"`(rmx [^`]+)`", m.group(0))
    assert routes == ["rmx daemon start"], (cls, routes)
    where = Path(shlex.split(m.group("dir"))[0])
    assert where == org.roots[name].parent, (cls, where, org.roots[name].parent)
    cp = subprocess.run(["/bin/bash", "-c", routes[0]], env=org.env(name), cwd=str(where),
                        capture_output=True, text=True, timeout=HANG_GUARD_S)
    assert cp.returncode == 0, f"[{cls}] `{routes[0]}` in {where}:\n{said(cp)}"
    wait_for(lambda: dm.ping(org.roots[name]), what=f"{name}'s daemon after `{routes[0]}`")
    pid = dm.read_pid(org.roots[name])
    assert pid, f"[{cls}] no pid for {name}'s daemon"
    rmx_sandbox.register_spawn(pid, org.roots[name], f"26.5 GREEN hint test: {name}'s daemon")
    org.pids[name] = pid


def _launchd_fake(loaded: dict, real_run):
    """`launchctl.subprocess.run` standing in for launchd (the process boundary): bootstrap and
    load record the plist as a loaded label, print answers with its `EnvironmentVariables`,
    bootout forgets it; every other argv runs for real (the identity probe of `RMX_BIN`)."""
    import plistlib

    def run(cmd, *a, **kw):
        if not cmd or cmd[0] != "launchctl":
            return real_run(cmd, *a, **kw)
        verb, label, out, rc = cmd[1], str(cmd[-1]).rsplit("/", 1)[-1], "", 0
        if verb in ("bootstrap", "load"):
            loaded[Path(cmd[-1]).stem] = Path(cmd[-1])
        elif verb == "bootout":
            loaded.pop(label, None)
        elif verb == "print":
            if label not in loaded:
                rc = 113
            else:
                env = (plistlib.loads(loaded[label].read_bytes())
                       .get("EnvironmentVariables") or {})
                out = ("environment = {\n"
                       + "".join(f"\t{k} => {v}\n" for k, v in env.items()) + "}\n")
        data = out if kw.get("text") else out.encode()
        return subprocess.CompletedProcess(cmd, rc, data, "" if kw.get("text") else b"")
    return run


@pytest.mark.parametrize("cls", sorted(__import__(
    "refmatrix.memory_organise", fromlist=["ORGANISE_LINES"]).ORGANISE_LINES))
def test_every_organise_hint_works(org, cls, monkeypatch):
    """Derived from `memory_organise.ORGANISE_LINES` (a class with no plant fails): each class
    is planted on a real state through the CLI, its line is found as the table renders it, and
    its route, run as printed in the dir it names, does what the line says.

    - `daemon-down`: beta's daemon is stopped. `--apply` prints the line (`run` apply); its
      `rmx daemon start` in beta's dir starts it, and the apply run again succeeds. The
      daemon is stopped again: `--rollback` prints it (`run` rollback), the route, and the
      rollback run again restores the dir.
    - `deferred-check`: R11's deferred bridge (a real ingest job parked at its first yield):
      the printed `--check`, run as printed, is red (exit 1) until a bridge has run, green
      after one.
    - `caller-store`: gamma is neither supervised nor registered and the caller stands in it.
      Its `rmx daemon launchctl install`, run through the CLI entry in gamma's dir with launchd
      (the process boundary) faked in this process, supervises it: the apply run again
      resolves gamma and, with no daemon up, is refused by the `daemon-down` line naming
      gamma's dir; nothing changes."""
    from refmatrix import memory_organise as mo
    if cls == "daemon-down":
        org.start("beta")
        org.stop("beta")
        mem = fill_memdir(org.memdir("beta"))
        before = snapshot(mem)
        cp = org.organise(mem, "--apply", caller="beta")
        assert cp.returncode == 2, said(cp)
        m = _table_line(cls, _out(cp))
        assert m.group("run") == "apply", m.group(0)
        _follow_daemon_start(org, "beta", m, cls)
        ap = org.organise(mem, "--apply", "--json", caller="beta")
        assert ap.returncode == 0, said(ap)
        arc = as_json(ap)["backup"]
        org.stop("beta")
        rb = org.organise(mem, "--rollback", arc, caller="beta")
        assert rb.returncode == 2, said(rb)
        m = _table_line(cls, _out(rb))
        assert m.group("run") == "rollback", m.group(0)
        _follow_daemon_start(org, "beta", m, cls)
        rb = org.organise(mem, "--rollback", arc, caller="beta")
        assert rb.returncode == 0, said(rb)
        bad = _restored(before, snapshot(mem))
        assert not bad, f"the rollback run again did not restore the dir:\n{bad}"
        return
    if cls == "deferred-check":
        root = org.roots["beta"]
        hd = HeldWriterDaemon(root, flush_s=3600, yield_gate=True)
        org.held["beta"] = hd
        rmx_sandbox.register_spawn(hd.pid, root, "26.5 GREEN hint test: beta's held writer")
        mem = fill_memdir(org.memdir("beta"), check_clean=True)
        org.bridge("beta", mem)
        r = dm.call(root, "partition_add", {"name": "cards"}, timeout=HANG_GUARD_S)
        assert r.get("ok"), r
        hd.park()
        r = dm.call(root, "ingest_gmd_start", {"targets": [str(_cards(org.base))],
                                               "partition": "cards"}, timeout=HANG_GUARD_S)
        assert r.get("ok") and r["result"].get("job_id"), r
        job = r["result"]["job_id"]
        wait_for(lambda: hd.parked() is not None or _job_status(root, job) != "running",
                 what="the held ingest job to park at its first yield")
        assert hd.parked() is not None, f"the job ended ({_job_status(root, job)}) unparked"
        cp = org.organise(mem, "--apply", RMX_BRIDGE_WAIT_S="0.5")
        hd.unpark()
        wait_for(lambda: _job_status(root, job) != "running", what=f"ingest job {job} to end")
        assert cp.returncode == 0, said(cp)
        m = _table_line(cls, cp.stdout)
        assert shlex.split(m.group("memdir")) == [str(mem)], m.group(0)
        routes = re.findall(r"`(rmx [^`]+)`", m.group(0))
        assert len(routes) == 1, routes
        red = org.run_shell(routes[0], caller="beta")
        assert red.returncode == 1, f"the printed check is not red before a bridge:\n{said(red)}"
        br = org.rmx("ingest-gmd", "--as-memory", str(mem), caller="beta")
        assert br.returncode == 0, said(br)
        green = org.run_shell(routes[0], caller="beta")
        assert green.returncode == 0, f"the printed check is red after a bridge:\n{said(green)}"
        return
    if cls == "caller-store":
        from click.testing import CliRunner
        from refmatrix import cli as cli_mod, launchctl
        from tests.fake_rmx import identity_binary
        gamma = org.add_store("gamma", register=False)
        mem = fill_memdir(org.memdir("gamma"))
        before = snapshot(mem)
        cp = org.organise(mem, "--apply", caller="gamma")
        assert cp.returncode == 2, said(cp)
        m = _table_line(cls, _out(cp))
        assert Path(m.group("caller")) == gamma, m.group(0)
        routes = re.findall(r"`(rmx [^`]+)`", m.group(0))
        assert routes == ["rmx daemon launchctl install"], routes
        where = Path(shlex.split(m.group("dir"))[0])
        assert where == gamma.parent, (where, gamma.parent)
        # The route runs through the CLI entry in this process, in the dir it names: the
        # sandbox refuses a mutating `launchctl` from any child, so launchd (the process
        # boundary) is faked here, as its other tests do. The plist goes under the test's HOME,
        # where the organise child's discovery reads it, rendered against a binary answering
        # the deployed identity (`RMX_BIN`).
        monkeypatch.setattr(launchctl, "LAUNCH_AGENTS_DIR",
                            org.home / "Library" / "LaunchAgents")
        monkeypatch.setattr(launchctl.subprocess, "run",
                            _launchd_fake({}, launchctl.subprocess.run))
        monkeypatch.setenv("RMX_BIN", str(identity_binary(org.base, dev_tree=False)))
        monkeypatch.setenv("REFMATRIX_ROOT", str(gamma))
        monkeypatch.chdir(where)
        inst = CliRunner().invoke(cli_mod.main, shlex.split(routes[0])[1:])
        assert inst.exit_code == 0, f"`{routes[0]}` in {where}: {inst.output}\n{inst.exception!r}"
        assert launchctl.plist_path(gamma).is_file(), "no plist was written"
        again = org.organise(mem, "--apply", caller="gamma")
        assert again.returncode == 2, said(again)
        assert "matches only the caller's store" not in _out(again), \
            f"the store still resolves only from the caller:\n{said(again)}"
        down = _table_line("daemon-down", _out(again))
        assert Path(shlex.split(down.group("dir"))[0]) == gamma.parent, down.group(0)
        _unchanged(org, mem, before, 0, cls)
        return
    pytest.fail(f"ORGANISE_LINES class {cls!r} has no plant here: add one")
