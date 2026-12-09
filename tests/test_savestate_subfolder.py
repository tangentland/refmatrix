"""Task 26.3: save-states live in `savestates/` (ADR-0005 #folders, #legacy, #newest).

At HEAD 8a867bc `handoff` knows one place for a save-state, the memdir's top level:
`compose_save_state` writes `<memdir>/savestate_<slug>.md`, `_latest_savestate` globs
`savestate_*.md` there and takes the newest MTIME (ch-bsd plan-26 r1 #s2: cliquedb's newest
mtime was not its newest save), `_ss_recent_memories` globs top-level `*.md` (so a save-state is
listed as a "recent memory" and a memory in `feedback/` never is), and `_ss_update_index` links
`](<id>.md)`. ADR-0005 makes `savestates/` the home of a save-state in an ORGANISED dir (one
with `.memory-layout`), keeps the top level readable forever, and makes
`memory_layout.iter_savestates` the ONE "newest" ordering (`updated` date, then mtime; never
`created`; a date-only `updated` is never midnight).

Inherited from ch-bsd 26.1 r4 (spec #inherit-261-r4): 26.3 is the first task that MOVES memory
files, so it owns `load_hooks`' id fallback -- an index line whose path is gone (the file moved
into a type folder) must resolve the memory's DERIVED hook by id, or a HEAD cut of derived prose
is frozen into the sidecar as if it were curated (bug-195's shape, by a new door).

Real files under short `mkdtemp()` roots, the real `rmx save-state` / `rmx recall-state` CLI
through CliRunner, the real `rmx_save_state` / `rmx_recall_state` verbs through the verb
registry, a real spawned daemon + the real embed model for AC-6. Nothing in `handoff`,
`memory_layout` or `memory_index` is mocked; the only patch is `cli._root` (and `HOME` for the
lint tool's location), as tests/test_memory_bridge.py does.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix import handoff, memory_index as mi, memory_layout, verbs
from refmatrix.stm import Stm
from refmatrix.store import Store

_REPO = Path(__file__).resolve().parent.parent
RECALL_SOURCE = "newest save-state (`savestates/`, legacy top-level)"


# ---- builders -------------------------------------------------------------------------------

@pytest.fixture
def base():
    d = Path(tempfile.mkdtemp(prefix="rmx263-"))
    yield d
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def memdir(base):
    d = base / "memory"
    d.mkdir()
    return d


def organise(memdir: Path) -> None:
    """The ADR-0005 #marker-encoding marker, as 26.5's writer will lay it down."""
    (memdir / ".memory-layout").write_text(json.dumps(
        {"layout": 1, "organised": "2026-11-09T10:00:00-08:00",
         "backup": str(memdir.parent / "backup.tar.gz")}), encoding="utf-8")


def at(y: int, mo: int, d: int, h: int = 12, mi_: int = 0) -> float:
    """A local wall-clock time as an epoch (what an mtime is)."""
    return time.mktime((y, mo, d, h, mi_, 0, 0, 0, -1))


def ss(memdir: Path, rel: str, *, created: str = "2026-11-01", updated: "str | None" = None,
       mtime: "float | None" = None, body: str = "handoff body") -> Path:
    """A save-state file in the shape `_ss_render` writes."""
    p = memdir / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    meta = ("metadata:\n  node_type: memory\n  type: session/recall-state\n"
            f"  originSessionId: s-{p.stem}\n  created: {created}\n")
    if updated:
        meta += f"  updated: {updated}\n"
    p.write_text('---\ngmd: "0.1"\n'
                 f"id: {p.stem}\n"
                 f'title: "Save-state {p.stem}"\n'
                 f'tags: ["session:s-{p.stem}"]\n' + meta + "---\n\n"
                 f"# Save-state {p.stem} {{#root}}\n\n{body} of {p.stem}\n", encoding="utf-8")
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


def note(memdir: Path, rel: str, *, mtype: str, mtime: float) -> Path:
    p = memdir / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('---\ngmd: "0.1"\n'
                 f"id: {p.stem}\n"
                 f'title: "Title of {p.stem}"\n'
                 f"tags: [{mtype}]\n"
                 f"metadata:\n  node_type: memory\n  type: {mtype}\n  created: 2026-11-01\n"
                 "---\n\n"
                 f"# Title of {p.stem} {{#root}}\n\nprose of {p.stem}\n", encoding="utf-8")
    os.utime(p, (mtime, mtime))
    return p


def fm(path: Path, key: str) -> str:
    m = re.search(rf"^\s+{key}:\s*(\S+)\s*$", path.read_text(encoding="utf-8"), re.M)
    assert m, f"no metadata.{key} in {path}"
    return m.group(1)


def latest(memdir: Path) -> "str | None":
    r = handoff._latest_savestate(memdir)
    return r["id"] if r else None


def stm(base: Path, session: str) -> tuple:
    root = base / "proj" / ".refmatrix"
    root.parent.mkdir(parents=True, exist_ok=True)
    s = Stm(root, session)
    s.record("input", "hand off the 26.3 work")
    return s, root


def compose(base: Path, memdir: Path, session: str = "sess-263", *, today: str = "2026-11-09",
            dry_run: bool = False) -> dict:
    s, root = stm(base, session)
    return handoff.compose_save_state(s, root, repo=root.parent, memdir=memdir, today=today,
                                      message="hand off 26.3", promote=False, dry_run=dry_run)


def store_root() -> Path:
    """The per-test sandbox store the autouse conftest fixture names in `REFMATRIX_ROOT`."""
    return Path(os.environ["REFMATRIX_ROOT"])


def save_verb(memdir: Path, session: str, **extra) -> dict:
    args = {"session": session, "memory_dir": str(memdir), "promote": False,
            "lint": False, "sync": False}
    args.update(extra)
    return verbs.VERBS["rmx_save_state"].run(store_root(), args)


def save_cli(memdir: Path, session: str) -> None:
    r = CliRunner().invoke(cli_mod.main, ["save-state", "-s", session, "--memory-dir",
                                          str(memdir), "--no-lint", "--no-promote", "--no-sync"])
    assert r.exit_code == 0, f"{r.output}\n{r.exception!r}"


def md_files(memdir: Path) -> list:
    """Every `.md` under the memdir except the index, relative and sorted."""
    return sorted(str(p.relative_to(memdir)) for p in memdir.rglob("*.md")
                  if p.name != "MEMORY.md")


SLUG = "sess263"            # `compose_save_state`'s slug of "sess-263"
MEM_ID = f"savestate_{SLUG}"


# ---- AC-1: the writer, organised dirs only ---------------------------------------------------

def test_ac1_compose_writes_savestates_in_an_organised_dir_creating_the_folder(base, memdir):
    organise(memdir)
    assert not (memdir / "savestates").exists()
    res = compose(base, memdir)
    want = memdir / "savestates" / f"{MEM_ID}.md"
    assert res["target"] == str(want), res["target"]
    assert want.is_file(), md_files(memdir)
    assert not (memdir / f"{MEM_ID}.md").exists(), "an organised save wrote the top level"


def test_ac1_compose_writes_the_top_level_in_an_unorganised_dir_as_at_head(base, memdir):
    res = compose(base, memdir)
    want = memdir / f"{MEM_ID}.md"
    assert res["target"] == str(want)
    assert want.is_file()
    assert not (memdir / "savestates").exists(), "an un-organised dir grew savestates/"


def test_ac1_dry_run_in_an_organised_dir_names_the_new_path_and_writes_nothing(base, memdir):
    organise(memdir)
    ss(memdir, f"{MEM_ID}.md", created="2026-11-02", mtime=at(2026, 11, 2))
    before = md_files(memdir)
    res = compose(base, memdir, dry_run=True)
    assert res["target"] == str(memdir / "savestates" / f"{MEM_ID}.md"), res["target"]
    assert md_files(memdir) == before, "a dry run moved or wrote a file"


@pytest.mark.parametrize("organised", [True, False], ids=["organised", "unorganised"])
def test_ac1_the_mcp_verb_writes_where_the_layout_says(memdir, organised):
    if organised:
        organise(memdir)
    res = save_verb(memdir, "sess-mcp")
    rel = "savestates/savestate_sessmcp.md" if organised else "savestate_sessmcp.md"
    # the verb resolves `memory_dir` (`/var` -> `/private/var` on macOS)
    assert res["target"] == str(memdir.resolve() / rel), res["target"]
    assert md_files(memdir) == [rel], md_files(memdir)


@pytest.mark.parametrize("organised", [True, False], ids=["organised", "unorganised"])
def test_ac1_the_cli_writes_where_the_layout_says(memdir, organised):
    if organised:
        organise(memdir)
    save_cli(memdir, "sess-cli")
    rel = "savestates/savestate_sesscli.md" if organised else "savestate_sesscli.md"
    assert md_files(memdir) == [rel], md_files(memdir)


def test_ac1_updated_is_a_datetime_with_time_of_day_and_created_stays_a_date(memdir):
    """r2 s3: a date-only `updated:` cannot order two saves of one day, so `newest` picked the
    session STARTED last. Going forward `updated:` carries the time of day; `created:` is a
    frozen date. Through the verb, so the date is the real clock's on both."""
    res = save_verb(memdir, "sess-clock")
    p = Path(res["target"])
    upd, cre = fm(p, "updated"), fm(p, "created")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:?\d{2}|Z)?", upd), upd
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", cre), cre
    assert upd[:10] == cre, (upd, cre)


# ---- AC-2: the frozen `created:` survives the move -------------------------------------------

def test_ac2_a_legacy_file_is_moved_into_savestates_and_its_created_survives(base, memdir):
    organise(memdir)
    ss(memdir, f"{MEM_ID}.md", created="2026-10-30", updated="2026-10-31",
       mtime=at(2026, 10, 31))
    res = compose(base, memdir)
    new = memdir / "savestates" / f"{MEM_ID}.md"
    assert res["target"] == str(new), res["target"]
    assert not (memdir / f"{MEM_ID}.md").exists(), \
        "the legacy file was left behind -- 26.2's duplicate-id refusal fires on it"
    assert fm(new, "created") == "2026-10-30", "the frozen created: did not survive the move"
    assert "hand off 26.3" in new.read_text(encoding="utf-8"), "the save did not overwrite it"
    same_id = [p for p in memory_layout.iter_memory_files(memdir) if p.stem == MEM_ID]
    assert same_id == [new], same_id


def test_ac2_a_resave_in_savestates_keeps_its_created(base, memdir):
    organise(memdir)
    ss(memdir, f"savestates/{MEM_ID}.md", created="2026-11-01", updated="2026-11-08",
       mtime=at(2026, 11, 8))
    compose(base, memdir)
    p = memdir / "savestates" / f"{MEM_ID}.md"
    assert "hand off 26.3" in p.read_text(encoding="utf-8"), "the re-save did not reach it"
    assert fm(p, "created") == "2026-11-01"
    assert md_files(memdir) == [f"savestates/{MEM_ID}.md"], md_files(memdir)


def test_ac2_an_unorganised_dir_overwrites_the_legacy_file_in_place(base, memdir):
    ss(memdir, f"{MEM_ID}.md", created="2026-10-30", mtime=at(2026, 10, 31))
    compose(base, memdir)
    p = memdir / f"{MEM_ID}.md"
    assert p.is_file() and fm(p, "created") == "2026-10-30"
    assert not (memdir / "savestates").exists()


# ---- AC-3: the reader, with legacy fallback, through the ONE ordering ------------------------

def test_ac3_only_new_files(memdir):
    organise(memdir)
    ss(memdir, "savestates/savestate_a.md", updated="2026-11-08", mtime=at(2026, 11, 8))
    ss(memdir, "savestates/savestate_b.md", updated="2026-11-09", mtime=at(2026, 11, 9))
    r = handoff._latest_savestate(memdir)
    assert r and r["id"] == "savestate_b", r
    assert r["path"] == str(memdir / "savestates" / "savestate_b.md")
    assert "handoff body of savestate_b" in r["body"]


def test_ac3_only_legacy_files_still_resume(memdir):
    """Every other project today: a flat dir, no marker. It must keep resuming."""
    ss(memdir, "savestate_a.md", updated="2026-11-08", mtime=at(2026, 11, 8))
    ss(memdir, "savestate_b.md", updated="2026-11-09", mtime=at(2026, 11, 9))
    assert latest(memdir) == "savestate_b"


def test_ac3_mixed_the_newest_is_legacy(memdir):
    organise(memdir)
    ss(memdir, "savestates/savestate_n.md", updated="2026-11-07", mtime=at(2026, 11, 7))
    ss(memdir, "savestate_l.md", updated="2026-11-09", mtime=at(2026, 11, 9))
    assert latest(memdir) == "savestate_l"


def test_ac3_mixed_the_newest_is_new(memdir):
    organise(memdir)
    ss(memdir, "savestates/savestate_n.md", updated="2026-11-09", mtime=at(2026, 11, 9))
    ss(memdir, "savestate_l.md", updated="2026-11-07", mtime=at(2026, 11, 7))
    assert latest(memdir) == "savestate_n"


@pytest.mark.parametrize("new_rel", ["savestates/savestate_n.md", "savestate_n.md"],
                         ids=["mixed", "legacy-only"])
def test_ac3_cliquedb_shape_a_newer_mtime_with_an_older_updated_loses(memdir, new_rel):
    """ch-bsd r1 #s2: cliquedb's newest MTIME was a save-state touched by a later copy, not
    its newest save. The newer `updated:` wins."""
    ss(memdir, "savestate_l.md", updated="2026-11-07", mtime=at(2026, 11, 9, 20))
    ss(memdir, new_rel, updated="2026-11-08", mtime=at(2026, 11, 8, 9))
    assert latest(memdir) == "savestate_n"


@pytest.mark.parametrize("fmt", ["date-only", "datetime"])
@pytest.mark.parametrize("folder", ["savestates/", ""], ids=["new", "legacy"])
def test_ac3_same_day_two_sessions_the_session_saved_last_wins(memdir, fmt, folder):
    """r2 s3: A was created 11-07 and re-saved 11-08 at 23:00; B was created and saved 11-08 at
    15:00. A is the newest save. Mutation: `created` before mtime in the key turns this RED."""
    ua, ub = (("2026-11-08", "2026-11-08") if fmt == "date-only"
              else ("2026-11-08T23:00:00", "2026-11-08T15:00:00"))
    ss(memdir, f"{folder}savestate_a.md", created="2026-11-07", updated=ua,
       mtime=at(2026, 11, 8, 23))
    ss(memdir, f"{folder}savestate_b.md", created="2026-11-08", updated=ub,
       mtime=at(2026, 11, 8, 15))
    assert latest(memdir) == "savestate_a"


def test_ac3_mixed_formats_on_one_date_the_later_mtime_wins(memdir):
    """r3 m2: an old MCP server wrote `updated: 2026-11-08` (date-only); the other file has
    `2026-11-08T15:00:00`. Same date, so mtime decides. Mutation: date-only read as midnight
    turns this RED."""
    ss(memdir, "savestates/savestate_x.md", updated="2026-11-08", mtime=at(2026, 11, 8, 18))
    ss(memdir, "savestates/savestate_y.md", updated="2026-11-08T15:00:00",
       mtime=at(2026, 11, 8, 15))
    assert latest(memdir) == "savestate_x"


def test_ac3_recall_state_cli_and_mcp_return_the_same_newest_from_savestates(memdir):
    organise(memdir)
    ss(memdir, "savestate_l.md", updated="2026-11-07", mtime=at(2026, 11, 9, 20))
    ss(memdir, "savestates/savestate_n.md", updated="2026-11-08", mtime=at(2026, 11, 8, 9))
    mcp = verbs.VERBS["rmx_recall_state"].run(
        store_root(), {"session": "sess-rs", "memory_dir": str(memdir)})
    r = CliRunner().invoke(cli_mod.main, ["recall-state", "--json", "-s", "sess-rs",
                                          "--memory-dir", str(memdir)])
    assert r.exit_code == 0, f"{r.output}\n{r.exception!r}"
    cli = json.loads(r.stdout)
    assert mcp["savestate"] and mcp["savestate"]["id"] == "savestate_n", mcp["savestate"]
    assert cli["savestate"] == mcp["savestate"], (cli["savestate"], mcp["savestate"])


# ---- AC-4: recents walk THE walk and never list a save-state or an impression ----------------

def test_ac4_recents_walk_every_folder_and_exclude_savestates_and_impressions(memdir):
    organise(memdir)
    note(memdir, "feedback/feedback_x.md", mtype="feedback", mtime=at(2026, 11, 9, 10))
    note(memdir, "project_top.md", mtype="project", mtime=at(2026, 11, 9, 9))
    note(memdir, "impressions/imp_z.md", mtype="impression", mtime=at(2026, 11, 9, 11))
    ss(memdir, "savestates/savestate_n.md", updated="2026-11-09", mtime=at(2026, 11, 9, 12))
    ss(memdir, "savestate_l.md", updated="2026-11-09", mtime=at(2026, 11, 9, 13))
    got = [mid for mid, _ in handoff._ss_recent_memories(memdir, exclude="")]
    assert got == ["feedback_x", "project_top"], got


def test_ac4_recall_state_recents_carry_no_savestate(base, memdir):
    ss(memdir, "savestate_l.md", updated="2026-11-09", mtime=at(2026, 11, 9, 13))
    note(memdir, "feedback/feedback_x.md", mtype="feedback", mtime=at(2026, 11, 9, 10))
    s, root = stm(base, "sess-rec")
    rep = handoff.compose_recall_state(s, root, repo=root.parent, memdir=memdir,
                                       pointer_anomalies=[])
    assert rep["savestate"]["id"] == "savestate_l"
    assert [mid for mid, _ in rep["recent_memories"]] == ["feedback_x"], rep["recent_memories"]


# ---- AC-5: the index link, and ONE definition of "newest" ------------------------------------

def test_ac5_an_organised_index_the_render_cannot_write_names_the_save_state_in_the_result(
        memdir):
    """AC-5 as amended 2026-11-30 (the lead's decision on bsd-267's confirm, #b2): an organised
    dir's index is the 19.3 render's, never a line written around it. With no memory file on
    disk the render cannot run (`memory_index.write` never renders an empty dir), so MEMORY.md
    stays byte-identical, the legacy line included, and the result names the save-state the
    index does not name (`rmx save-state` prints it: tests/test_memory_index.py)."""
    organise(memdir)
    idx = memdir / "MEMORY.md"
    before = "- [Old](savestate_x.md) — old hook\n- [Keep](other.md) — keep\n"
    idx.write_text(before, encoding="utf-8")
    res = handoff._ss_update_index(memdir, "savestate_x", "New Title", "new hook")
    assert idx.read_text(encoding="utf-8") == before
    assert res.get("unnamed") == "savestate_x" and res.get("outcome") == "refused", res
    assert "untouched" in res.get("said", ""), res


def test_ac5_update_index_in_an_unorganised_dir_is_heads(memdir):
    idx = memdir / "MEMORY.md"
    idx.write_text("- [Old](savestate_x.md) — old hook\n", encoding="utf-8")
    handoff._ss_update_index(memdir, "savestate_x", "New Title", "new hook")
    body = idx.read_text(encoding="utf-8")
    assert body == "- [New Title](savestate_x.md) — new hook\n", body


def test_ac5_the_pointer_line_and_recall_state_name_the_same_newest(memdir):
    organise(memdir)
    ss(memdir, "savestate_l.md", created="2026-11-09", updated="2026-11-07",
       mtime=at(2026, 11, 9, 20))
    ss(memdir, "savestates/savestate_n.md", created="2026-11-01", updated="2026-11-08",
       mtime=at(2026, 11, 8, 9))
    mi.write(memdir, out=io.StringIO())
    ptr = [ln for ln in (memdir / "MEMORY.md").read_text(encoding="utf-8").splitlines()
           if ln.startswith("- [Save-states (")]
    assert ptr == ["- [Save-states (2), newest savestate_n](savestates/savestate_n.md) — "
                   "session handoffs; `rmx recall-state` reads the newest"], ptr
    assert latest(memdir) == "savestate_n"


def test_ac5_a_save_in_an_organised_dir_leaves_no_top_level_link(base, memdir):
    organise(memdir)
    ss(memdir, f"{MEM_ID}.md", created="2026-10-30", mtime=at(2026, 10, 31))
    note(memdir, "feedback/feedback_x.md", mtype="feedback", mtime=at(2026, 11, 1))
    (memdir / "MEMORY.md").write_text(
        f"- [Old]({MEM_ID}.md) — old\n- [Title of feedback_x](feedback/feedback_x.md) — fx\n",
        encoding="utf-8")
    res = compose(base, memdir)
    body = (memdir / "MEMORY.md").read_text(encoding="utf-8")
    assert f"]({MEM_ID}.md)" not in body, body
    assert f"](savestates/{MEM_ID}.md)" in body, body
    # AC-5 as amended 2026-11-30: the render landed, so the result names nothing as unnamed.
    assert res["index"].get("outcome") == "written" and "unnamed" not in res["index"], res


# ---- AC-6: lint at the new path; the bridge ingests it; a recall finds it --------------------

@pytest.fixture
def live(monkeypatch, base):
    root = base / "proj" / ".refmatrix"
    root.parent.mkdir()
    Store(root).init()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    yield root
    dm.stop_daemon(root)


@pytest.mark.timeout(900)
def test_ac6_save_state_lints_the_savestates_path_and_recall_finds_the_handoff(
        live, base, monkeypatch):
    from tests.test_save_state_embeds_memories import _read_snapshot
    root = live
    memdir = base / "memory"
    memdir.mkdir()
    organise(memdir)
    note(memdir, "feedback/feedback_x.md", mtype="feedback", mtime=at(2026, 11, 1))
    # `finalize_save_state` runs `~/claude_tools/gmd/lint.py`; the sandbox HOME has none, so a
    # throwaway HOME gets this checkout's copy (set AFTER the daemon spawned).
    home = base / "h"
    (home / "claude_tools" / "gmd").mkdir(parents=True)
    shutil.copy(_REPO / "tools" / "gmd" / "lint.py", home / "claude_tools" / "gmd" / "lint.py")
    monkeypatch.setenv("HOME", str(home))
    phrase = "quarried tamarind lighthouse cadastre"
    res = verbs.VERBS["rmx_save_state"].run(root, {
        "session": "sess-ac6", "memory_dir": str(memdir), "promote": False,
        "lint": True, "sync": True, "message": f"resume at the {phrase}"})
    want = memdir.resolve() / "savestates" / "savestate_sessac6.md"
    assert res["target"] == str(want), res["target"]
    assert res["lint"] and str(want) in res["lint"], f"lint did not run on {want}: {res['lint']}"
    # `_ss_sh` captures lint's stdout: its findings, one per line (the summary is stderr)
    assert not [ln for ln in res["lint"].splitlines() if ": error:" in ln], res["lint"]
    assert res["sync"]["error"] is None, res["sync"]
    assert res["embed"] and res["embed"]["error"] is None, res["embed"]
    part = verbs.memory_partition(root)
    r = dm.call(root, "memory_recall", {"query": phrase, "k": 5, "partition": part},
                timeout=300)
    assert r.get("ok"), r
    hits = (r.get("result") or {}).get("hits") or []
    assert hits, f"recall found nothing for a phrase unique to the handoff: {r}"
    name = _read_snapshot(root, part, "name", str(int(hits[0]["id"])))
    assert name == "savestate_sessac6", (name, hits)


# ---- AC-7: the command docs ------------------------------------------------------------------

# The project copy `.claude/commands/recall-state.md` is gone (task-user-level-state-commands,
# 2026-11-10): /recall-state installs at user level, and "installed == template" is pinned by
# tests/test_install_commands_user_level.py::test_handoff_commands_go_to_the_user_dir_and_nowhere_else.
def test_ac7_recall_state_docs_name_the_savestates_source():
    rel = "src/refmatrix/templates/commands/recall-state.md"
    text = (_REPO / rel).read_text(encoding="utf-8")
    assert RECALL_SOURCE in text, f"{rel} does not say {RECALL_SOURCE!r}"


# ---- inherited from ch-bsd 26.1 r4: the id fallback for a MOVED file's derived hook ----------

DERIVED = ("derived prose " * 30).strip()


def _moved_dir(memdir: Path) -> tuple:
    """The r4 probe shape (scratchpad/edge_moved.py): organised, NO sidecar, the index line
    still at the flat path `feedback_a.md`, the file moved to `feedback/feedback_a.md`, and the
    line's hook a HEAD cut of the memory's derived prose."""
    (memdir / "feedback").mkdir()
    (memdir / "feedback" / "feedback_a.md").write_text(
        '---\ngmd: "0.1"\nid: feedback_a\ntitle: A\ntags: [feedback]\nmetadata:\n'
        "  type: feedback\n---\n\n# A {#root}\n\n" + DERIVED + "\n", encoding="utf-8")
    full = f"- [A](feedback_a.md) — {DERIVED}"
    cut = full[:mi.MAX_LINE_CHARS - 1].rstrip() + "…"
    (memdir / "MEMORY.md").write_text(cut + "\n", encoding="utf-8")
    organise(memdir)
    return cut


def test_r4_a_moved_files_derived_cut_is_never_frozen_into_the_sidecar(memdir):
    _moved_dir(memdir)
    fresh = memdir.parent / "fresh"
    shutil.copytree(memdir, fresh)
    (fresh / "MEMORY.md").unlink()
    mi.write(fresh, out=io.StringIO())
    derived_line = [ln for ln in (fresh / "MEMORY.md").read_text(encoding="utf-8").splitlines()
                    if "](feedback/feedback_a.md)" in ln]
    mi.write(memdir, out=io.StringIO())
    side = json.loads((memdir / mi.HOOKS_SIDECAR).read_text(encoding="utf-8"))
    frozen = {k: v for k, v in side.items() if v.endswith("…")}
    assert not frozen, f"a cut of derived prose was frozen as a curated hook: {frozen}"
    assert side.get("feedback_a") == DERIVED, side
    got = [ln for ln in (memdir / "MEMORY.md").read_text(encoding="utf-8").splitlines()
           if "](feedback/feedback_a.md)" in ln]
    assert got == derived_line and len(got) == 1, (got, derived_line)


def test_r4_load_hooks_resolves_a_moved_files_derived_hook_by_id(memdir):
    cut = _moved_dir(memdir)
    hooks = mi.load_hooks(memdir)
    assert cut.split(" — ", 1)[1] not in hooks.values(), hooks
    assert hooks.get("feedback_a") == DERIVED, hooks
    assert hooks.get("feedback_a.md") == DERIVED, hooks


# ---- RED-round decisions (spec #red-decisions, 995daa9) --------------------------------------
#
# #rd-one-newest: the MEMORY.md save-state pointer and the reader use ONE ordering
# (`memory_layout.sort_savestates`) in EVERY dir. At HEAD a flat dir's pointer ordered by
# (created, mtime) while the reader took the newest mtime: two answers to "newest". The flat
# pointer changing is a named exception to 26.1 AC-9's byte-identity.

def _pointer_newest(memdir: Path) -> str:
    ptr = [ln for ln in (memdir / "MEMORY.md").read_text(encoding="utf-8").splitlines()
           if ln.startswith("- [Save-states (")]
    assert len(ptr) == 1, ptr
    m = re.match(r"- \[Save-states \(\d+\), newest (\S+)\]\(([^)]+)\)", ptr[0])
    assert m, ptr
    return m.group(1), m.group(2)


@pytest.mark.parametrize("shape", ["created-vs-mtime", "mixed-format"])
def test_rd_one_newest_a_flat_dirs_pointer_names_the_readers_newest(memdir, shape):
    """A flat (no marker) cliquedb-shaped dir. `savestate_n` is the newest save by the ONE key;
    `savestate_l` has the later `created` (HEAD's pointer key) and, in the mixed-format shape,
    also the later mtime under an older date."""
    if shape == "created-vs-mtime":
        # HEAD's pointer -> l (later created); HEAD's reader -> n (later mtime): they disagree.
        ss(memdir, "savestate_l.md", created="2026-11-09", updated="2026-11-07",
           mtime=at(2026, 11, 7, 9))
        ss(memdir, "savestate_n.md", created="2026-11-01", updated="2026-11-08",
           mtime=at(2026, 11, 8, 9))
    else:
        # date-only vs datetime on one date: mtime decides -> n. HEAD's pointer -> l (created).
        ss(memdir, "savestate_l.md", created="2026-11-08", updated="2026-11-08T15:00:00",
           mtime=at(2026, 11, 8, 15))
        ss(memdir, "savestate_n.md", created="2026-11-07", updated="2026-11-08",
           mtime=at(2026, 11, 8, 23))
    note(memdir, "feedback_x.md", mtype="feedback", mtime=at(2026, 11, 1))
    assert not (memdir / ".memory-layout").exists()
    mi.write(memdir, out=io.StringIO())
    name, rel = _pointer_newest(memdir)
    assert name == latest(memdir), f"pointer names {name}, recall-state reads {latest(memdir)}"
    assert (name, rel) == ("savestate_n", "savestate_n.md"), (name, rel)


# #rm-newer-copy (remedy after ch-bsd 26.3 r1; supersedes #rd-duplicate): two copies of one
# save-state id -- `<id>.md` and `savestates/<id>.md` -- form when ANOTHER writer (an MCP
# server not yet respawned after the deploy, or a flat dir that still has `savestates/`) puts a
# fresh top-level copy beside an older folder copy; the writer's replace-first order cannot
# produce a crash pair. Of the two, the walk keeps the one that sorts newest under ADR-0005's
# key (`sort_savestates`); a full tie keeps `savestates/`. The other copy is skipped, counted
# and named. #rd-duplicate's "the folder copy always wins" read the STALE copy (the auditor's
# orgshadow.py / flatshadow.py probes: `newest read: STALE`, organised and flat).

DUP = "savestate_sessdup"
PAIR_CASES = ("fresh-top", "fresh-folder", "tie")


def _pair(memdir: Path, case: str) -> tuple:
    """`(kept, other)` for one pair case.

    fresh-top    (a): top-level updated 11-10, folder 11-01 -> top-level.
    fresh-folder (b): folder updated 11-10; the top-level copy has the LATER mtime but an older
                      `updated` date -> the folder (the date decides before mtime).
    tie          (c): same `updated`, same mtime -> the folder."""
    folder_p, top_p = f"savestates/{DUP}.md", f"{DUP}.md"
    if case == "fresh-top":
        folder = ss(memdir, folder_p, created="2026-10-01", updated="2026-11-01",
                    mtime=at(2026, 11, 1, 9), body="STALE folder copy")
        top = ss(memdir, top_p, created="2026-11-05", updated="2026-11-10T10:00:00",
                 mtime=at(2026, 11, 10, 10), body="FRESH top-level copy")
        return top, folder
    if case == "fresh-folder":
        folder = ss(memdir, folder_p, created="2026-11-05", updated="2026-11-10T09:00:00",
                    mtime=at(2026, 11, 10, 9), body="FRESH folder copy")
        top = ss(memdir, top_p, created="2026-10-01", updated="2026-11-01",
                 mtime=at(2026, 11, 10, 10), body="STALE top-level copy")
        return folder, top
    assert case == "tie", case
    folder = ss(memdir, folder_p, created="2026-11-05", updated="2026-11-08",
                mtime=at(2026, 11, 8, 9), body="TIED folder copy")
    top = ss(memdir, top_p, created="2026-11-05", updated="2026-11-08",
             mtime=at(2026, 11, 8, 9), body="TIED top-level copy")
    return folder, top


def _marker_of(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip().splitlines()[-1]


@pytest.mark.parametrize("organised", [True, False], ids=["organised", "flat"])
@pytest.mark.parametrize("case", PAIR_CASES)
def test_rm_newer_copy_the_walk_keeps_the_newer_copy_and_skips_the_other(memdir, case,
                                                                        organised):
    if organised:
        organise(memdir)
    kept, other = _pair(memdir, case)
    skipped: list = []
    walked = [Path(p) for p in memory_layout.iter_memory_files(memdir, skipped=skipped)]
    assert kept in walked and other not in walked, (case, walked)
    assert other in [Path(p) for p in skipped], f"the other copy is not named: {skipped}"
    assert [Path(p) for p in memory_layout.iter_savestates(memdir)] == [kept]


@pytest.mark.parametrize("organised", [True, False], ids=["organised", "flat"])
@pytest.mark.parametrize("case", PAIR_CASES)
def test_rm_newer_copy_reader_pointer_and_recall_state_use_the_kept_copy(memdir, case,
                                                                        organised):
    if organised:
        organise(memdir)
    kept, other = _pair(memdir, case)
    note(memdir, "feedback_x.md", mtype="feedback", mtime=at(2026, 11, 1))
    r = handoff._latest_savestate(memdir)
    assert r and r["path"] == str(kept), (case, r and r["path"])
    assert _marker_of(kept) in r["body"] and _marker_of(other) not in r["body"], r["body"]
    mi.write(memdir, out=io.StringIO())
    _name, rel = _pointer_newest(memdir)
    assert rel == str(kept.relative_to(memdir)), (case, rel)
    rep = verbs.VERBS["rmx_recall_state"].run(
        store_root(), {"session": "sess-pair", "memory_dir": str(memdir)})
    assert rep["savestate"]["path"] == str(memdir.resolve() / kept.relative_to(memdir)), \
        (case, rep["savestate"]["path"])


def test_rm_newer_copy_the_next_save_keeps_the_fresh_top_levels_created(memdir):
    """(a) in an organised dir: the next save writes `savestates/` with the KEPT copy's
    `created:` (the fresh top-level one), removes the top-level copy, and says which it
    removed. At #rd-duplicate the folder copy's `created:` was taken."""
    organise(memdir)
    top, folder = _pair(memdir, "fresh-top")
    r = CliRunner().invoke(cli_mod.main, ["save-state", "-s", "sess-dup", "--memory-dir",
                                          str(memdir), "--no-lint", "--no-promote", "--no-sync",
                                          "-m", "after the pair"])
    assert r.exit_code == 0, f"{r.output}\n{r.exception!r}"
    assert "after the pair" in folder.read_text(encoding="utf-8")
    assert fm(folder, "created") == "2026-11-05", "the kept (top-level) copy's created: was lost"
    assert not top.exists(), "the top-level copy survived the next save"
    assert md_files(memdir) == [f"savestates/{DUP}.md"], md_files(memdir)
    said = " ".join(r.output.split())
    assert "removed" in said and f"{DUP}.md" in said, r.output


def test_rm_newer_copy_the_top_level_copy_is_removed_only_after_savestates_is_written(memdir):
    """The top-level copy goes only once `savestates/` holds the save (or holds the top-level
    copy's content, if it was moved in). With `savestates/` unwritable -- a read-only folder
    AND a read-only file, so neither a write in place, a temp+rename nor an `os.replace` into
    it can land -- the save fails, and the fresh top-level copy must still be there: it is the
    only copy of the newest save."""
    organise(memdir)
    top, folder = _pair(memdir, "fresh-top")
    fresh = top.read_text(encoding="utf-8")
    os.chmod(folder, 0o444)
    os.chmod(folder.parent, 0o555)
    try:
        r = CliRunner().invoke(cli_mod.main, ["save-state", "-s", "sess-dup", "--memory-dir",
                                              str(memdir), "--no-lint", "--no-promote",
                                              "--no-sync", "-m", "cannot land"])
    finally:
        os.chmod(folder.parent, 0o755)
        os.chmod(folder, 0o644)
    landed = folder.read_text(encoding="utf-8")
    if not top.exists():
        assert "cannot land" in landed or landed == fresh, \
            "the top-level copy was removed before savestates/ held the save"
    else:
        assert top.read_text(encoding="utf-8") == fresh
    assert r.exit_code != 0 or "cannot land" in landed, \
        f"the save reported success without writing savestates/: {r.output}"


@pytest.fixture
def inproc_store(monkeypatch, base):
    root = base / "proj" / ".refmatrix"
    root.parent.mkdir()
    Store(root).init()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    return root


@pytest.mark.parametrize("organised", [True, False], ids=["organised", "flat"])
@pytest.mark.parametrize("case", PAIR_CASES)
def test_rm_newer_copy_the_bridge_skips_and_names_the_other_copy(inproc_store, base, case,
                                                                organised):
    root = inproc_store
    memdir = base / "memory"
    memdir.mkdir()
    if organised:
        organise(memdir)
    kept, other = _pair(memdir, case)
    note(memdir, "feedback/feedback_x.md", mtype="feedback", mtime=at(2026, 11, 1))
    assert not dm.ping(root, retries=0), "the in-process leg must run with NO daemon"
    out = cli_mod._sync_memory_dir(memdir)
    assert out["error"] is None, out
    assert out.get("skipped") == 1, f"the other copy is not counted as a skip: {out}"
    named = [str(p) for p in (out.get("skipped_paths") or [])]
    rel = str(other.relative_to(memdir))
    spellings = {str(other), str(memdir.resolve() / rel), rel}
    assert any(n in spellings for n in named), (case, named)
    report = " ".join(str(out.get("report") or "").split())
    assert re.search(r"skipped 1\b", report), report
    s = Store(root)
    try:
        row = s.find_memory_any_partition(DUP)
    finally:
        s.close()
    assert row and _marker_of(kept) in (row.get("content") or ""), (case, row)


# ---- bug-208: every save-state write is atomic (26.5 #ac-208, L551 Q312) ---------------------
#
# The fault is real, not patched: the child `rmx` runs under RLIMIT_FSIZE, so the kernel fails
# a regular-file write past LIMIT bytes with EFBIG AFTER writing up to it -- the part-way
# failure (ENOSPC, EIO) the row names, with no patch of `compose_save_state` or of the write
# helper (`#test-discipline` rule 4; the OS-call fault row in workflow/test_mock_registry.md).
# At HEAD `Path.write_text` truncated first, so the target was left cut at LIMIT bytes with a
# fresh mtime; the walk then ranked that copy newest.

import subprocess
import sys

import devbin

BIG_LIMIT = 60_000            # the doc carries BIG_MSG twice (title + body): ~80 KB, past it
BIG_MSG = "bug-208 part-way " + "x" * 40_000


# The limit is set by a small exec trampoline, not `preexec_fn`: a `preexec_fn` fork runs the
# at-fork handlers of this process (lance warns it is not fork-safe), and the trampoline's
# setrlimit + exec leaves the test process untouched.
_LIMIT_EXEC = """
import os, resource, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)       # EFBIG, not a SIGXFSZ kill
lim = int(sys.argv[1])
resource.setrlimit(resource.RLIMIT_FSIZE, (lim, lim))
os.execv(sys.argv[2], sys.argv[2:])
"""


def run_limited(argv: list, limit: int, *, cwd: Path, stdin: "str | None" = None):
    env = devbin.dev_env()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, "-c", _LIMIT_EXEC, str(limit), *map(str, argv)],
                          input=stdin, capture_output=True, text=True, env=env, cwd=str(cwd),
                          timeout=180)


def save_cli_limited(memdir: Path, base: Path, *, limit: int = BIG_LIMIT,
                     message: str = BIG_MSG, extra: tuple = (), stdin: "str | None" = None):
    return run_limited([str(devbin.dev_rmx()), "save-state", "-s", "sess-dup", "--memory-dir",
                        str(memdir), "--no-lint", "--no-promote", "--no-sync", "-m", message,
                        *extra], limit, cwd=base, stdin=stdin)


def snapshot(memdir: Path) -> dict:
    """Every file under the memdir (hidden ones too) -> its bytes."""
    return {str(p.relative_to(memdir)): p.read_bytes()
            for p in sorted(memdir.rglob("*")) if p.is_file()}


def temps_left(memdir: Path) -> list:
    return sorted(str(p.relative_to(memdir)) for p in memdir.rglob("*.tmp"))


def _part_way_setup(memdir: Path, case: str) -> "tuple[Path, Path | None]":
    """`(kept, other)`: the copy recall-state must return after the failed save, and the other
    copy of a pair (None when there is one copy)."""
    if case in ("fresh-top", "fresh-folder"):
        organise(memdir)
        return _pair(memdir, case)
    if case == "moved":
        organise(memdir)
        ss(memdir, f"{DUP}.md", created="2026-10-30", updated="2026-10-31",
           mtime=at(2026, 10, 31), body="LEGACY top-level copy")
        return memdir / "savestates" / f"{DUP}.md", None
    assert case == "flat", case
    return ss(memdir, f"{DUP}.md", created="2026-10-30", updated="2026-10-31",
              mtime=at(2026, 10, 31), body="FLAT prior copy"), None


@pytest.mark.parametrize("case", ["fresh-top", "fresh-folder", "flat", "moved"])
def test_bug208_a_save_that_fails_part_way_leaves_every_copy_whole(memdir, base, case):
    """AC-208 (a), and (b) on the CLI: a save-state write that the kernel cuts off part-way
    leaves the save-state on disk byte for byte as it was, and recall-state still returns the
    kept copy. fresh-top: the top-level copy stays newest and no truncated `savestates/` copy
    exists; fresh-folder: the folder copy is its pre-save bytes; flat: the one top-level copy;
    moved: the legacy file moved into `savestates/` keeps its content, and the error says it
    was moved (R-208b) instead of only "nothing was saved"."""
    kept, _other = _part_way_setup(memdir, case)
    legacy_bytes = (memdir / f"{DUP}.md").read_bytes() if case == "moved" else None
    before = snapshot(memdir)
    r = save_cli_limited(memdir, base)
    err = " ".join(r.stderr.split())
    assert r.returncode == 1, (r.returncode, r.stdout[-800:], r.stderr[-1500:])
    assert "save-state could not write" in err and "File too large" in err, err[-1500:]
    assert "Traceback" not in r.stderr, r.stderr[-1500:]
    assert temps_left(memdir) == [], f"a temp file was left: {temps_left(memdir)}"
    after = snapshot(memdir)
    if case == "moved":
        # The move is the one change, and it carries the legacy bytes unchanged.
        assert kept.read_bytes() == legacy_bytes, "the moved legacy copy was truncated"
        assert not (memdir / f"{DUP}.md").exists()
        moved_to = memdir.resolve() / kept.relative_to(memdir)    # the verb resolves the dir
        assert f"was moved to {moved_to}" in err and "content intact" in err, err[-1500:]
    else:
        assert after == before, sorted(k for k in set(after) | set(before)
                                       if after.get(k) != before.get(k))
    rep = verbs.VERBS["rmx_recall_state"].run(
        store_root(), {"session": "sess-pair", "memory_dir": str(memdir)})
    assert rep["savestate"]["path"] == str(memdir.resolve() / kept.relative_to(memdir)), \
        (case, rep["savestate"]["path"])


_VERB_CHILD = """
import json, sys
from pathlib import Path
from refmatrix import verbs
try:
    verbs.VERBS["rmx_save_state"].run(Path(sys.argv[1]), json.loads(sys.argv[2]))
except BaseException as e:
    print(json.dumps({"mro": [c.__name__ for c in type(e).__mro__], "msg": str(e)}))
    raise SystemExit(3)
print(json.dumps({"mro": [], "msg": "saved"}))
"""


def test_bug208_b_the_mcp_verb_raises_a_verb_error_that_names_the_move(memdir, base):
    """AC-208 (b) on the MCP verb, and R-208d's `SaveStateWriteError` -> `VerbError`
    conversion through the verb: the moved-legacy failure reaches an MCP caller as a
    VerbError (never the raw OSError), and its message names the move."""
    kept, _ = _part_way_setup(memdir, "moved")
    legacy_bytes = (memdir / f"{DUP}.md").read_bytes()
    args = {"session": "sess-dup", "memory_dir": str(memdir), "promote": False,
            "lint": False, "sync": False, "message": BIG_MSG}
    r = run_limited([sys.executable, "-c", _VERB_CHILD, str(store_root()), json.dumps(args)],
                    BIG_LIMIT, cwd=base)
    assert r.returncode == 3, (r.returncode, r.stdout[-800:], r.stderr[-1500:])
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert "VerbError" in got["mro"] and "OSError" not in got["mro"], got["mro"]
    msg = " ".join(got["msg"].split())
    assert "File too large" in msg and "content intact" in msg, msg[-800:]
    assert f"was moved to {memdir.resolve() / 'savestates' / (DUP + '.md')}" in msg, msg[-800:]
    assert kept.read_bytes() == legacy_bytes, "the moved legacy copy was truncated"
    assert temps_left(memdir) == []


def test_bug208_c_a_flat_dirs_next_save_takes_created_from_the_kept_copy(base, memdir):
    """AC-208 (c), R-208c: in a flat dir that holds `savestates/`, the walk keeps the newer
    copy of a pair (here the folder copy, created 2026-11-05), so the next save's frozen
    `created:` is that copy's -- not the skipped top-level copy's 2026-10-01."""
    kept, other = _pair(memdir, "fresh-folder")
    assert not memory_layout.is_organised(memdir)
    res = compose(base, memdir, session="sess-dup")
    assert res["target"] == str(other), res["target"]
    assert fm(other, "created") == fm(kept, "created") == "2026-11-05", \
        (fm(other, "created"), fm(kept, "created"))


@pytest.mark.parametrize("case,said,not_said", [
    ("fresh-top", "the top-level copy was the newer one; its created: is kept",
     "removed stale top-level"),
    ("fresh-folder", f"removed stale top-level {DUP}.md (kept savestates/{DUP}.md, the newer "
     f"copy)", "the top-level copy was the newer one"),
    ("tie", f"removed stale top-level {DUP}.md (kept savestates/{DUP}.md, the newer copy)",
     "the top-level copy was the newer one"),
])
def test_bug208_d_each_removal_message_branch_is_its_own(memdir, case, said, not_said):
    """AC-208 (d), R-208d: the newer-copy removal says WHICH copy was kept, one branch each:
    the removed top-level copy was the newer one (its `created:` kept), or it was the stale
    one. Collapsing the two branches into one fails a case here."""
    organise(memdir)
    _pair(memdir, case)
    r = CliRunner().invoke(cli_mod.main, ["save-state", "-s", "sess-dup", "--memory-dir",
                                          str(memdir), "--no-lint", "--no-promote", "--no-sync",
                                          "-m", "after the pair"])
    assert r.exit_code == 0, f"{r.output}\n{r.exception!r}"
    out = " ".join(r.output.split())
    assert said in out and not_said not in out, out


def test_bug208_d_a_failed_removal_is_said_and_the_save_stands(memdir):
    """AC-208 (d), R-208d: the `remove_failed` catch, on a real read-only directory (no patch):
    the save lands in `savestates/`, the top-level copy cannot be unlinked, and the command
    says so and exits 0 -- the stale copy stays for the walk to name as skipped. Deleting the
    catch makes the unlink raise and fails this."""
    organise(memdir)
    top, folder = _pair(memdir, "fresh-top")
    os.chmod(memdir, 0o555)              # the top level: no unlink; savestates/ stays writable
    try:
        r = CliRunner().invoke(cli_mod.main, ["save-state", "-s", "sess-dup", "--memory-dir",
                                              str(memdir), "--no-lint", "--no-promote",
                                              "--no-sync", "-m", "the save stands"])
    finally:
        os.chmod(memdir, 0o755)
    assert r.exit_code == 0, f"{r.output}\n{r.exception!r}"
    out = " ".join(r.output.split())
    assert "could not remove the top-level save-state copy" in out, out
    assert top.is_file(), "the top-level copy was removed from a read-only directory"
    assert "the save stands" in folder.read_text(encoding="utf-8")
    assert fm(folder, "created") == "2026-11-05", "the kept (top-level) copy's created: was lost"


def test_bug208_e_precompact_part_way_failure_keeps_the_prior_save_and_exits_0(memdir, base):
    """AC-208 (e): PreCompact (`rmx save-state --precompact --no-sync`) catches a failed save
    and exits 0, so the part-way failure must leave the prior save-state byte-identical and
    say FAILED with its reason on stderr; stdout carries only the summary instruction."""
    prior, _ = _part_way_setup(memdir, "flat")
    prior_bytes = prior.read_bytes()
    env = json.dumps({"session_id": "sess-dup", "hook_event_name": "PreCompact",
                      "trigger": "auto", "cwd": str(base)})
    r = run_limited([str(devbin.dev_rmx()), "save-state", "--precompact", "--no-sync",
                     "--memory-dir", str(memdir), "-m", BIG_MSG], BIG_LIMIT, cwd=base,
                    stdin=env)
    assert r.returncode == 0, (r.returncode, r.stdout[-800:], r.stderr[-1500:])
    assert prior.read_bytes() == prior_bytes, "the prior save-state was truncated"
    assert temps_left(memdir) == []
    err = " ".join(r.stderr.split())
    assert "FAILED" in err and "File too large" in err, err[-1500:]
    assert "Traceback" not in r.stderr, r.stderr[-1500:]
    out = " ".join(r.stdout.split())
    assert "FAILED" not in out and "File too large" not in out, out[-800:]
    assert "could not be written" in out and DUP in out, out[-800:]   # names the last good


INDEX_LIMIT = 12_000          # past the save-state doc, short of MEMORY.md and its render


def test_bug208_census_a_part_way_index_write_leaves_memory_md_whole(memdir, base):
    """The class: every save-state write, not only the save-state file. A flat dir's save
    rewrites MEMORY.md twice (the line replace, then the compaction), and a write the kernel
    cuts off part-way must leave it whole: byte-identical, or a complete render
    (`memory_index.check`). At HEAD the line replace truncated it and raised a raw OSError.
    The save-state file itself (smaller than the limit) lands, the index failure is said on
    stderr, and the exit is 0. The organised render and the sidecar already took the helper
    (bug-195, task 26.7); the guard below pins all of them."""
    for i in range(90):         # ~20 KB of index lines: under MAX_LINES and MAX_INDEX_CHARS
        p = note(memdir, f"feedback_census_{i:03d}.md", mtype="feedback", mtime=at(2026, 11, 1))
        p.write_text(p.read_text(encoding="utf-8").replace(
            f'title: "Title of {p.stem}"',
            f'title: "Title of {p.stem}, long enough to fill an index line {"y" * 90}"'),
            encoding="utf-8")
    mi.write(memdir, out=io.StringIO())
    idx = memdir / "MEMORY.md"
    idx_before = idx.read_bytes()
    assert len(idx_before) > INDEX_LIMIT, f"precondition: MEMORY.md is {len(idx_before)} B"
    r = save_cli_limited(memdir, base, limit=INDEX_LIMIT, message="census save")
    assert r.returncode == 0, (r.returncode, r.stdout[-800:], r.stderr[-1500:])
    assert "Traceback" not in r.stderr, r.stderr[-1500:]
    target = memdir / f"{DUP}.md"
    assert target.is_file() and "census save" in target.read_text(encoding="utf-8")
    assert temps_left(memdir) == [], temps_left(memdir)
    idx_after = idx.read_bytes()
    assert idx_after == idx_before or mi.check(memdir), \
        f"MEMORY.md was left cut: {len(idx_after)} B of {len(idx_before)} B"
    side = memdir / mi.HOOKS_SIDECAR
    if side.exists():
        json.loads(side.read_text(encoding="utf-8"))
    err = " ".join(r.stderr.split())
    assert "MEMORY.md could not be written" in err and "File too large" in err, err[-1500:]


# The save-state write path: every function that writes a memdir file during a save-state.
SAVE_STATE_WRITERS = {
    handoff: ("compose_save_state", "_ss_update_index"),
    mi: ("write", "_write_organised", "_store_sidecar", "save_hooks"),
}


def _in_place_writes(src: str, names: "tuple[str, ...]") -> list:
    """`name:line` of every `.write_text(` / `.write_bytes(` call inside the named top-level
    functions: an in-place write truncates first (bug-208)."""
    import ast
    hits = []
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            for sub in ast.walk(node):
                if (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
                        and sub.func.attr in ("write_text", "write_bytes")):
                    hits.append(f"{node.name}:{sub.lineno}")
    return hits


@pytest.mark.repo_guard("code")
def test_bug208_guard_every_save_state_write_goes_through_the_atomic_helper():
    """Stated rule (bug-208, `memory_index._atomic_write_text`'s docstring): every save-state
    write goes through the one atomic helper. A guard on the source, so a new in-place write
    on the path fails here even where no part-way test reaches it. The planted case proves it
    can fire: HEAD's `target.write_text(doc)` is flagged."""
    planted = "def compose_save_state(s):\n    target.write_text(doc)\n"
    assert _in_place_writes(planted, ("compose_save_state",)) == ["compose_save_state:2"]
    for mod, names in SAVE_STATE_WRITERS.items():
        src = Path(mod.__file__).read_text(encoding="utf-8")
        missing = [n for n in names if f"\ndef {n}(" not in src]
        assert not missing, f"{mod.__name__}: no top-level def {missing} (rename? update)"
        assert _in_place_writes(src, names) == [], (mod.__name__, _in_place_writes(src, names))


def test_bug208_a_resave_keeps_the_save_states_mode(base, memdir):
    """The atomic write keeps the file's mode (impression imp-atomic-write-changes-mode:
    `mkstemp` creates 0600, and the rename kept it for every sidecar in bug-195 r1)."""
    p = ss(memdir, f"{MEM_ID}.md", created="2026-10-30", mtime=at(2026, 10, 31))
    os.chmod(p, 0o640)
    compose(base, memdir)
    assert "hand off 26.3" in p.read_text(encoding="utf-8")
    assert (os.stat(p).st_mode & 0o777) == 0o640, oct(os.stat(p).st_mode & 0o777)
