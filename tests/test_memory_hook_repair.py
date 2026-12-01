"""bug-195: a one-shot, backed-up repair of the hook values bug-193 cut.

bug-193 (precedence fixed in 25af9ca) saved the renderer's `prefix…` cut back into
`.memory_hooks.json` as if it were the curated hook. The fixed precedence stops new damage
but never heals old values: the live refmatrix sidecar held 66 values ending in `…` on
2026-11-10. Spec: `workflow/finished/plans/task-bug195-cut-hook-repair.md` (R1-R5, AC-1..AC-6).

Every test drives the REAL entry point, `python -m refmatrix.memory_index
--repair-cut-hooks <memdir> [--apply] [--restore k=text]`, in a child process, on a tmp
memdir. Never a real memory dir.

Backup root contract (R3): `~/.refmatrix/backups/memory-hooks/<memdir-slug>-<ts>/`, where
`~/.refmatrix` is resolved the way every other user-level path in refmatrix resolves it --
`taxonomy.user_home()`, i.e. `$RMX_HOME` when set, else `~/.refmatrix`. Each test points
`RMX_HOME` at its own tmp dir so the backup is inspectable and never reaches the sandbox's
shared home (let alone the live one).

Pinned output contract (chosen by RED, report says so): one line per `…` value naming its
key and its class -- `derived`, `bare`, `curated-lost`, `gone` -- and a count per class
written `<class>: <n>`; a second apply prints `nothing to repair`.
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from refmatrix import memory_index as mi
import errno
import io
import shutil

SIDECAR = ".memory_hooks.json"

DERIVED_PROSE = "Fix one condition in a gate and then check every sibling condition too."
DERIVED_CUT = "Fix one condition in a gate and then check…"
CURATED_CUT = "A hand-written hook whose full text is lost because the renderer cut…"
GONE_CUT = "a hook for a memory whose file was deleted…"
FINE_HOOK = "an intact curated hook with no cut"


def _mem(d: Path, name: str, *, title: str, body: str, mtype: str = "project") -> Path:
    p = d / f"{name}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        '---\ngmd: "0.1"\n'
        f"id: {Path(name).name}\n"
        f'title: "{title}"\n'
        "tags: [x]\n"
        "metadata:\n  node_type: memory\n"
        f"  type: {mtype}\n"
        "  created: 2026-09-01\n"
        "---\n\n"
        f"# {title} {{#root}}\n\n{body}\n",
        encoding="utf-8")
    return p


def _sidecar_bytes(memdir: Path) -> bytes:
    return (memdir / SIDECAR).read_bytes()


def _write_sidecar(memdir: Path, data: dict) -> None:
    # The exact shape `save_hooks` writes, so a byte comparison is meaningful.
    (memdir / SIDECAR).write_text(json.dumps(data, indent=0, sort_keys=True,
                                             ensure_ascii=False), encoding="utf-8")


def _run(memdir: Path, *flags: str, restore: "list[str] | None" = None):
    argv = [sys.executable, "-B", "-m", "refmatrix.memory_index",
            "--repair-cut-hooks", str(memdir), *flags]
    for r in restore or []:
        argv += ["--restore", r]
    p = subprocess.run(argv, capture_output=True, text=True, timeout=60,
                       env=dict(os.environ))
    return p.returncode, p.stdout + p.stderr


def _line_naming(out: str, key: str) -> str:
    lines = [ln for ln in out.splitlines() if key in ln]
    assert lines, f"no output line names {key!r}; output was:\n{out}"
    return lines[0]


def _count(out: str, cls: str) -> "int | None":
    m = re.search(rf"(?<![\w-]){re.escape(cls)}\s*:\s*(\d+)\b", out)
    return int(m.group(1)) if m else None


def _backups(home: Path) -> list:
    root = home / "backups" / "memory-hooks"
    return sorted(root.iterdir()) if root.is_dir() else []


@pytest.fixture
def rmx_home(tmp_path, monkeypatch):
    h = tmp_path / "rmxhome"
    h.mkdir()
    monkeypatch.setenv("RMX_HOME", str(h))
    return h


@pytest.fixture
def memdir(tmp_path):
    """One `…` value of each class, a gone-file key, and an intact hook (un-organised,
    path-keyed: the shape of the live refmatrix sidecar on 2026-11-10)."""
    d = tmp_path / "proj-slug" / "memory"
    d.mkdir(parents=True)
    _mem(d, "feedback_derived", title="Derived", body=DERIVED_PROSE, mtype="feedback")
    _mem(d, "project_bare", title="Bare", body="The bare one has prose of its own.")
    _mem(d, "project_curated", title="Curated", body="Prose unrelated to the curated hook.")
    _mem(d, "project_fine", title="Fine", body="Prose of the fine one.")
    _write_sidecar(d, {
        "feedback_derived.md": DERIVED_CUT,
        "project_bare.md": "…",
        "project_curated.md": CURATED_CUT,
        "project_gone.md": GONE_CUT,
        "project_fine.md": FINE_HOOK,
    })
    return d


# ---- AC-1: dry-run classifies, prints, changes nothing --------------------------------

def test_dry_run_classifies_every_cut_value_by_key_and_changes_nothing(memdir, rmx_home):
    before = _sidecar_bytes(memdir)
    rc, out = _run(memdir)
    assert rc == 0, out
    assert "derived" in _line_naming(out, "feedback_derived.md"), out
    assert "bare" in _line_naming(out, "project_bare.md"), out
    assert "curated-lost" in _line_naming(out, "project_curated.md"), out
    assert "gone" in _line_naming(out, "project_gone.md"), out
    assert "project_fine.md" not in out, "an intact hook is not a cut; it is not listed"
    assert (_count(out, "derived"), _count(out, "bare"), _count(out, "curated-lost"),
            _count(out, "gone")) == (1, 1, 1, 1), out
    assert _sidecar_bytes(memdir) == before, "dry-run must not write the sidecar"
    assert not (memdir / mi.INDEX_NAME).exists(), "dry-run must not render the index"
    assert _backups(rmx_home) == [], "dry-run takes no backup"


# ---- AC-2: apply drops derived + bare, keeps curated + gone, backs up first ----------

def test_apply_drops_derived_and_bare_keeps_the_rest_and_backs_up(memdir, rmx_home):
    before = _sidecar_bytes(memdir)
    old = json.loads(before)
    rc, out = _run(memdir, "--apply")
    assert rc == 0, out
    new = json.loads(_sidecar_bytes(memdir))
    assert "feedback_derived.md" not in new, "derived cut must be dropped (mutation: never dropped)"
    assert "project_bare.md" not in new, "bare `…` must be dropped (mutation: bare kept)"
    assert new.get("project_curated.md") == old["project_curated.md"], \
        "curated-lost must be kept unchanged (mutation: curated dropped)"
    assert new.get("project_gone.md") == old["project_gone.md"], "a gone-file key is never touched"
    assert new.get("project_fine.md") == FINE_HOOK, "an intact hook is never touched"
    assert set(new) == {"project_curated.md", "project_gone.md", "project_fine.md"}

    dirs = _backups(rmx_home)
    assert len(dirs) == 1, f"one backup dir expected under {rmx_home}, got {dirs}\n{out}"
    bak = dirs[0] / SIDECAR
    assert bak.read_bytes() == before, "the backup must equal the pre-apply sidecar"
    assert str(bak) in out, f"the backup path must be printed; output was:\n{out}"
    assert bak.exists()
    leftovers = sorted(p.name for p in memdir.iterdir()
                       if p.name not in {SIDECAR} and not p.name.endswith(".md"))
    assert leftovers == [], f"an atomic write leaves no temp file behind: {leftovers}"


# ---- AC-3: idempotent and loud -------------------------------------------------------

def test_second_apply_writes_nothing_and_says_so(memdir, rmx_home):
    rc, out = _run(memdir, "--apply")
    assert rc == 0, out
    assert "feedback_derived.md" not in json.loads(_sidecar_bytes(memdir)), out
    side = memdir / SIDECAR
    os.utime(side, (1_000_000_000, 1_000_000_000))      # an mtime a rewrite cannot keep
    before = side.read_bytes()
    rc2, out2 = _run(memdir, "--apply")
    assert rc2 == 0, out2
    assert "nothing to repair" in out2.lower(), out2
    assert side.stat().st_mtime == 1_000_000_000, "a second apply must not rewrite the sidecar"
    assert side.read_bytes() == before


# ---- AC-4: the full derived hook returns ---------------------------------------------

def test_after_apply_write_renders_the_full_first_prose_hook(memdir, rmx_home):
    rc, out = _run(memdir, "--apply")
    assert rc == 0, out
    assert "feedback_derived.md" not in json.loads(_sidecar_bytes(memdir)), out
    mi.write(memdir, out=open(os.devnull, "w"))
    idx = (memdir / mi.INDEX_NAME).read_text(encoding="utf-8")
    line = _line_naming(idx, "feedback_derived.md")
    assert line.endswith(f"— {DERIVED_PROSE}"), line
    assert DERIVED_CUT not in idx
    assert json.loads(_sidecar_bytes(memdir))["feedback_derived.md"] == DERIVED_PROSE


def test_a_derived_cut_longer_than_its_line_regains_the_full_hook_in_the_sidecar(
        tmp_path, rmx_home):
    """The live shape: 39 of the 66 cuts were on index lines too short for the prose. The
    line stays cut (that is the renderer's job); the sidecar must hold the FULL text again."""
    d = tmp_path / "long" / "memory"
    d.mkdir(parents=True)
    prose = "A derived hook " + "that keeps going " * 14 + "until the end."
    assert len(prose) > mi.MAX_LINE_CHARS
    _mem(d, "feedback_long", title="Long", body=prose, mtype="feedback")
    cut = prose[:120].rstrip() + "…"
    _write_sidecar(d, {"feedback_long.md": cut})
    rc, out = _run(d, "--apply")
    assert rc == 0, out
    assert "derived" in _line_naming(out, "feedback_long.md"), out
    mi.write(d, out=open(os.devnull, "w"))
    assert json.loads(_sidecar_bytes(d))["feedback_long.md"] == prose


def test_nested_path_keys_are_resolved_against_the_memdir(tmp_path, rmx_home):
    """`impressions/<x>.md` keys exist in live sidecars; a cut there is classified from its
    own file, not reported gone."""
    d = tmp_path / "nest" / "memory"
    d.mkdir(parents=True)
    _mem(d, "impressions/impression_one", title="One", body=DERIVED_PROSE, mtype="impression")
    _write_sidecar(d, {"impressions/impression_one.md": DERIVED_CUT})
    rc, out = _run(d)
    assert rc == 0, out
    assert "derived" in _line_naming(out, "impressions/impression_one.md"), out
    assert _count(out, "gone") in (0, None), out


def test_an_organised_id_keyed_sidecar_is_classified_by_memory_id(tmp_path, rmx_home):
    """An organised dir (`.memory-layout`) keys its sidecar by memory id (task 26.1 AC-4). A
    derived cut under an id key is dropped; an id with no memory is gone, untouched."""
    d = tmp_path / "org" / "memory"
    d.mkdir(parents=True)
    (d / ".memory-layout").write_text(json.dumps({"layout": 1}), encoding="utf-8")
    _mem(d, "feedback/feedback_derived", title="Derived", body=DERIVED_PROSE,
         mtype="feedback")
    _write_sidecar(d, {"feedback_derived": DERIVED_CUT, "project_vanished": GONE_CUT})
    rc, out = _run(d, "--apply")
    assert rc == 0, out
    assert "derived" in _line_naming(out, "feedback_derived"), out
    assert "gone" in _line_naming(out, "project_vanished"), out
    new = json.loads(_sidecar_bytes(d))
    assert "feedback_derived" not in new
    assert new.get("project_vanished") == GONE_CUT


def test_an_organised_apply_waits_on_the_index_lock_and_refuses_when_it_is_held(
        tmp_path, rmx_home, monkeypatch):
    """Task 26.7 R8: in an organised dir, `MEMORY.md`, the hook sidecar and the score snapshot
    are written under one lock on `.memory_index.lock`; the repair writes two of them, so it
    takes the same lock and refuses -- the sidecar byte-identical -- while another index write
    holds it. The lock wait is the module's budget knob (`RMX_MEMORY_INDEX_LOCK_S`), test-sized
    here."""
    import fcntl

    from refmatrix import memory_index as mi

    d = tmp_path / "org" / "memory"
    d.mkdir(parents=True)
    (d / ".memory-layout").write_text(json.dumps({"layout": 1}), encoding="utf-8")
    _mem(d, "feedback/feedback_derived", title="Derived", body=DERIVED_PROSE,
         mtype="feedback")
    _write_sidecar(d, {"feedback_derived": DERIVED_CUT})
    before = _sidecar_bytes(d)
    with open(d / mi.LOCK_NAME, "a+") as held:
        fcntl.flock(held.fileno(), fcntl.LOCK_EX)
        monkeypatch.setenv("RMX_MEMORY_INDEX_LOCK_S", "0.2")
        rc, out = _run(d, "--apply")
    assert rc == 1, out
    assert mi.LOCK_NAME in out and "untouched" in out, out
    assert _sidecar_bytes(d) == before


# ---- AC-5: a backup that cannot be written refuses the apply -------------------------

def test_unwritable_backup_root_refuses_and_leaves_the_sidecar(memdir, rmx_home):
    root = rmx_home / "backups" / "memory-hooks"
    root.mkdir(parents=True)
    root.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        before = _sidecar_bytes(memdir)
        rc, out = _run(memdir, "--apply")
        assert rc != 0, f"apply must refuse when the backup fails; output was:\n{out}"
        assert "backup" in out.lower(), out
        assert _sidecar_bytes(memdir) == before, "nothing is written when the backup fails"
    finally:
        root.chmod(stat.S_IRWXU)


# ---- AC-6: --restore sets exactly the given value, backed up -------------------------

def test_restore_sets_exactly_the_value_and_is_backed_up(memdir, rmx_home):
    before = _sidecar_bytes(memdir)
    text = "the full curated text, recovered from ~/.claude git; a=b stays whole"
    rc, out = _run(memdir, "--apply", restore=[f"project_curated.md={text}"])
    assert rc == 0, out
    new = json.loads(_sidecar_bytes(memdir))
    assert new["project_curated.md"] == text, "split on the FIRST `=` only"
    assert new["project_fine.md"] == FINE_HOOK
    assert new["project_gone.md"] == GONE_CUT
    dirs = _backups(rmx_home)
    assert len(dirs) == 1, f"a restore is backed up like any apply: {dirs}\n{out}"
    assert (dirs[0] / SIDECAR).read_bytes() == before


# ---- R4: every failure is printed and exits non-zero ---------------------------------

def test_unparseable_sidecar_fails_loud_and_writes_nothing(memdir, rmx_home):
    (memdir / SIDECAR).write_text("{not json", encoding="utf-8")
    for flags in ((), ("--apply",)):
        rc, out = _run(memdir, *flags)
        assert "Traceback" not in out, f"{flags}: a named failure, not a crash:\n{out}"
        assert rc != 0, f"{flags}: an unparseable sidecar must exit non-zero:\n{out}"
        assert SIDECAR in out, out
        assert (memdir / SIDECAR).read_text(encoding="utf-8") == "{not json"
    assert _backups(rmx_home) == []


def test_unreadable_memory_file_fails_loud_and_writes_nothing(memdir, rmx_home):
    f = memdir / "feedback_derived.md"
    f.chmod(0)
    try:
        if os.access(f, os.R_OK):
            pytest.fail("running as a user that ignores file modes; this check is unprovable")
        before = _sidecar_bytes(memdir)
        for flags in ((), ("--apply",)):
            rc, out = _run(memdir, *flags)
            # A crash is not a printed failure: HEAD's `write()` dies on this file with a
            # PermissionError traceback, which would satisfy a bare `rc != 0`.
            assert "Traceback" not in out, f"{flags}: a named failure, not a crash:\n{out}"
            assert rc != 0, f"{flags}: an unreadable memory file must exit non-zero:\n{out}"
            assert "feedback_derived.md" in _line_naming(out, "unreadable"), out
            assert _sidecar_bytes(memdir) == before, "fail closed: no partial repair"
        assert _backups(rmx_home) == []
    finally:
        f.chmod(stat.S_IRUSR | stat.S_IWUSR)


# ---- ch-bsd bug-195 r1 m-1: the sidecar's file mode survives the atomic write --------
#
# `mkstemp` creates 0600 and `os.replace` keeps it, so ccb9398 turned every save-state's
# `.memory_hooks.json` owner-only where `write_text` had left 0644 (measured on four copies).

def _mode(p: Path) -> int:
    return stat.S_IMODE(p.stat().st_mode)


@pytest.mark.parametrize("mode", [0o644, 0o640])
def test_save_hooks_preserves_the_existing_sidecar_mode(memdir, mode):
    side = memdir / SIDECAR
    side.chmod(mode)
    mi.save_hooks(memdir, mi.collect(memdir))
    assert _mode(side) == mode, f"save_hooks changed {oct(mode)} to {oct(_mode(side))}"


@pytest.mark.parametrize("mode", [0o644, 0o640])
def test_repair_apply_preserves_the_existing_sidecar_mode(memdir, rmx_home, mode):
    side = memdir / SIDECAR
    side.chmod(mode)
    rc, out = _run(memdir, "--apply")
    assert rc == 0, out
    assert "feedback_derived.md" not in json.loads(side.read_bytes()), out
    assert _mode(side) == mode, f"--apply changed {oct(mode)} to {oct(_mode(side))}"


@pytest.mark.parametrize("umask", [0o022, 0o027])
def test_a_new_sidecar_gets_the_umask_mode(memdir, umask):
    (memdir / SIDECAR).unlink()
    old = os.umask(umask)
    try:
        mi.save_hooks(memdir, mi.collect(memdir))
    finally:
        os.umask(old)
    side = memdir / SIDECAR
    assert side.exists()
    assert _mode(side) == 0o666 & ~umask, \
        f"umask {oct(umask)}: expected {oct(0o666 & ~umask)}, got {oct(_mode(side))}"


# ---- ch-bsd bug-195 r1 m-2a: a mistyped or extra argument is refused, never rendered --
#
# HEAD (e0086d5) dropped any `--` arg it did not know and called `write()`: a mistyped
# `--repair-cut-hook` would have REWRITTEN the index the operator meant to inspect.

def _run_raw(*argv: str):
    p = subprocess.run([sys.executable, "-B", "-m", "refmatrix.memory_index", *argv],
                       capture_output=True, text=True, timeout=60, env=dict(os.environ))
    return p.returncode, p.stdout + p.stderr


@pytest.mark.parametrize("argv", [
    ("--repair-cut-hook", "{d}"),                    # the typo
    ("--repair-cut-hooks", "{d}", "stray"),          # a stray second positional
    ("{d}", "stray"),                                # a stray positional on the render path
    ("{d}", "--aply"),                               # a mistyped flag on the render path
], ids=["typo-flag", "repair-stray-positional", "render-stray-positional", "typo-apply"])
def test_an_unknown_flag_or_extra_positional_exits_2_and_touches_nothing(
        memdir, rmx_home, argv):
    idx = memdir / mi.INDEX_NAME
    idx.write_text("- sentinel index a render would replace\n", encoding="utf-8")
    before_idx, before_side = idx.read_bytes(), _sidecar_bytes(memdir)
    rc, out = _run_raw(*(a.format(d=memdir) for a in argv))
    assert rc == 2, f"{argv}: expected a usage refusal (rc 2), got {rc}:\n{out}"
    assert "usage" in out.lower(), out
    assert idx.read_bytes() == before_idx, f"{argv}: MEMORY.md was rewritten"
    assert _sidecar_bytes(memdir) == before_side, f"{argv}: the sidecar was rewritten"
    assert _backups(rmx_home) == []


# ---- ch-bsd bug-195 r1 m-2b: the sidecar write is atomic ------------------------------

def _temp_leftovers(memdir: Path) -> list:
    return sorted(p.name for p in memdir.iterdir()
                  if p.name != SIDECAR and p.name.startswith(SIDECAR))


def _failing_replace(*_a, **_k):
    raise OSError("injected: rename failed")


def test_save_hooks_with_a_failing_rename_keeps_the_old_sidecar(memdir, monkeypatch, capsys):
    before = _sidecar_bytes(memdir)
    entries = mi.collect(memdir)
    monkeypatch.setattr(os, "replace", _failing_replace)
    mi.save_hooks(memdir, entries)
    monkeypatch.undo()
    assert _sidecar_bytes(memdir) == before, "a failed rename must leave the old sidecar whole"
    assert _temp_leftovers(memdir) == [], "the temp file is removed on failure"
    assert "could not write hook sidecar" in capsys.readouterr().err, "the failure is named"


def test_repair_apply_with_a_failing_rename_keeps_the_old_sidecar(memdir, rmx_home,
                                                                  monkeypatch, capsys):
    before = _sidecar_bytes(memdir)
    monkeypatch.setattr(os, "replace", _failing_replace)
    rc = mi.repair_cut_hooks(memdir, apply=True)
    monkeypatch.undo()
    err = capsys.readouterr().err
    assert rc != 0, "a failed write is a refusal"
    assert _sidecar_bytes(memdir) == before, "a failed rename must leave the old sidecar whole"
    assert _temp_leftovers(memdir) == [], "the temp file is removed on failure"
    assert "refused" in err, err


# ---- folded from test_bug199_repair_rewrites_index.py: bug-199: `--repair-cut-hooks --apply` must not be undone by the next `write`. 

# The full curated text an operator recovered from git: it starts with the cut's prefix (so
# the stale index line reads as a `prefix…` of it) and FITS its line (so `_index_hook_wins`
# lets the stale cut win -- the 26-of-29 live shape). "Fits" is sized from MAX_LINE_CHARS, not
# a literal: the 113-char sentence fit the 200 cap and broke every organised fixture at 150
# (bug-398, room 108). It is cut at a word to the room of the longest curated line these tests
# render (the organised link; flat and r2's moved `sub/` link are shorter), so it fits each.
_RESTORED_FULL = CURATED_CUT[:-1] + " it short, and git still had the whole of it."
_RESTORED_ROOM = mi.MAX_LINE_CHARS - len("- [Curated](project/project_curated.md) — ")
RESTORED = (_RESTORED_FULL if len(_RESTORED_FULL) <= _RESTORED_ROOM
            else _RESTORED_FULL[:_RESTORED_ROOM + 1].rsplit(" ", 1)[0])


def _quiet():
    return open(os.devnull, "w")


def _index(d: Path) -> str:
    return (d / mi.INDEX_NAME).read_text(encoding="utf-8")


def _hook_of(d: Path, link: str) -> str:
    """The hook part of the index line linking `link` (the text after ` — `)."""
    line = _line_naming(_index(d), f"]({link})")
    head, sep, hook = line.partition(f"]({link}) — ")
    assert sep, f"line for {link} carries no hook: {line!r}"
    return hook


def _room(d: Path, link: str) -> int:
    line = _line_naming(_index(d), f"]({link})")
    return mi.MAX_LINE_CHARS - len(line.partition(f"]({link})")[0] + f"]({link})") - len(" — ")


def _flat(tmp_path: Path) -> Path:
    """Marker-off, path-keyed: the live refmatrix shape. One curated cut and one derived cut,
    both on lines with room for the repaired value, plus an intact control."""
    d = tmp_path / "flat" / "memory"
    d.mkdir(parents=True)
    _mem(d, "feedback_derived", title="Derived", body=DERIVED_PROSE, mtype="feedback")
    _mem(d, "project_curated", title="Curated", body="Prose unrelated to the curated hook.")
    _mem(d, "project_fine", title="Fine", body="Prose of the fine one.")
    _write_sidecar(d, {"feedback_derived.md": DERIVED_CUT,
                       "project_curated.md": CURATED_CUT,
                       "project_fine.md": "an intact curated hook with no cut"})
    return d


def _organised(tmp_path: Path) -> Path:
    """Organised (`.memory-layout`), id-keyed sidecar (task 26.1 AC-4)."""
    d = tmp_path / "org" / "memory"
    d.mkdir(parents=True)
    (d / ".memory-layout").write_text(json.dumps({"layout": 1}), encoding="utf-8")
    _mem(d, "feedback/feedback_derived", title="Derived", body=DERIVED_PROSE,
         mtype="feedback")
    _mem(d, "project/project_curated", title="Curated",
         body="Prose unrelated to the curated hook.")
    _write_sidecar(d, {"feedback_derived": DERIVED_CUT, "project_curated": CURATED_CUT})
    return d


LAYOUTS = {
    "flat": (_flat, {"derived": ("feedback_derived.md", "feedback_derived.md"),
                     "curated": ("project_curated.md", "project_curated.md")}),
    "organised": (_organised, {
        "derived": ("feedback/feedback_derived.md", "feedback_derived"),
        "curated": ("project/project_curated.md", "project_curated")}),
}


@pytest.fixture(params=sorted(LAYOUTS))
def stale(request, tmp_path, rmx_home):
    """`(memdir, {role: (index link, sidecar key)})` with the pre-repair index on disk: the
    REAL `write` rendered the cut sidecar values onto lines that have room for the repair."""
    make, keys = LAYOUTS[request.param]
    d = make(tmp_path)
    mi.write(d, out=_quiet())
    for link, _key in keys.values():
        assert _hook_of(d, link).endswith("…"), f"precondition: {link} line carries the cut"
    assert RESTORED.startswith(CURATED_CUT[:-1]) and len(RESTORED) > len(CURATED_CUT), \
        f"precondition: the restored text extends the cut's prefix: {RESTORED!r}"
    assert len(RESTORED) <= _room(d, keys["curated"][0]), "precondition: the line has room"
    assert len(DERIVED_PROSE) <= _room(d, keys["derived"][0]), "precondition: room"
    return d, keys


# ---- restore on a line with room ------------------------------------------------------

def test_restore_rewrites_the_stale_index_line_on_apply(stale):
    d, keys = stale
    link, key = keys["curated"]
    rc, out = _run(d, "--apply", restore=[f"{key}={RESTORED}"])
    assert rc == 0, out
    assert _hook_of(d, link) == RESTORED, (
        f"after --apply the index line must carry the restored hook, not the stale cut "
        f"that the next write reads as a hand edit:\n{_index(d)}")
    assert mi.check(d), f"--check must be in sync right after the apply:\n{_index(d)}"


def test_restore_survives_the_next_write(stale):
    d, keys = stale
    link, key = keys["curated"]
    rc, out = _run(d, "--apply", restore=[f"{key}={RESTORED}"])
    assert rc == 0, out
    mi.write(d, out=_quiet())
    assert json.loads(_sidecar_bytes(d))[key] == RESTORED, (
        "the next write reverted the restored value to the stale index cut (bug-199)")
    assert _hook_of(d, link) == RESTORED, _index(d)
    assert mi.check(d), _index(d)


# ---- a dropped derived key on a line with room ----------------------------------------

def test_dropped_derived_key_rewrites_its_line_to_the_full_derived_hook_on_apply(stale):
    d, keys = stale
    link, key = keys["derived"]
    rc, out = _run(d, "--apply")
    assert rc == 0, out
    # Not pinned: whether the sidecar key stays absent or comes back holding the FULL derived
    # text -- a fix that renders the index after the sidecar write re-saves it (bug-199 Fix
    # column, option 2). Either way it must not hold the cut.
    assert json.loads(_sidecar_bytes(d)).get(key) in (None, DERIVED_PROSE), out
    assert _hook_of(d, link) == DERIVED_PROSE, (
        f"after --apply a dropped key's line must carry its derived hook:\n{_index(d)}")
    assert mi.check(d), _index(d)


def test_dropped_derived_key_regains_the_full_hook_after_the_next_write(stale):
    d, keys = stale
    link, key = keys["derived"]
    rc, out = _run(d, "--apply")
    assert rc == 0, out
    mi.write(d, out=_quiet())
    assert _hook_of(d, link) == DERIVED_PROSE, (
        f"the next write put the stale derived cut back (bug-199):\n{_index(d)}")
    assert json.loads(_sidecar_bytes(d)).get(key) == DERIVED_PROSE
    assert mi.check(d), _index(d)


# ---- guards: what must NOT change -----------------------------------------------------

def test_a_restore_on_a_key_with_no_index_line_still_survives_the_write(tmp_path, rmx_home):
    """The folded shape bug-195's audit checked: no index line, so nothing stale can win."""
    d = _flat(tmp_path)
    mi.write(d, out=_quiet())
    idx = d / mi.INDEX_NAME
    idx.write_text("".join(ln + "\n" for ln in _index(d).splitlines()
                           if "](project_curated.md)" not in ln), encoding="utf-8")
    rc, out = _run(d, "--apply", restore=[f"project_curated.md={RESTORED}"])
    assert rc == 0, out
    mi.write(d, out=_quiet())
    assert json.loads(_sidecar_bytes(d))["project_curated.md"] == RESTORED
    assert _hook_of(d, "project_curated.md") == RESTORED, _index(d)


def test_a_dry_run_leaves_an_existing_index_byte_identical(stale):
    d, keys = stale
    before = (d / mi.INDEX_NAME).read_bytes()
    side = _sidecar_bytes(d)
    rc, out = _run(d, restore=[f"{keys['curated'][1]}={RESTORED}"])
    assert rc == 0, out
    assert (d / mi.INDEX_NAME).read_bytes() == before, "a dry-run must not touch the index"
    assert _sidecar_bytes(d) == side


def test_a_hand_edit_on_an_unaffected_line_survives_the_apply_and_the_write(tmp_path,
                                                                          rmx_home):
    """Rewriting the affected lines must not re-render a hand edit elsewhere away."""
    d = _flat(tmp_path)
    mi.write(d, out=_quiet())
    edit = "a hook the user typed into MEMORY.md by hand"
    idx = d / mi.INDEX_NAME
    idx.write_text(_index(d).replace("an intact curated hook with no cut", edit),
                   encoding="utf-8")
    rc, out = _run(d, "--apply", restore=[f"project_curated.md={RESTORED}"])
    assert rc == 0, out
    assert _hook_of(d, "project_fine.md") == edit, _index(d)
    mi.write(d, out=_quiet())
    assert _hook_of(d, "project_fine.md") == edit, _index(d)
    assert json.loads(_sidecar_bytes(d))["project_fine.md"] == edit


# ---- the index backup (implementer mutation M3 survived, 2026-11-10) ------------------

def test_apply_backs_the_pre_apply_index_up_beside_the_sidecar(stale, rmx_home):
    """`--apply` rewrites MEMORY.md, so it must first copy the index AS IT WAS into the same
    backup dir as the sidecar (bug-199 Fix column). The GREEN mutation table's M3 -- drop the
    MEMORY.md backup write -- survived every other test: an operator whose index rewrite went
    wrong had the old sidecar back but no old index to restore."""
    d, keys = stale
    idx_before = (d / mi.INDEX_NAME).read_bytes()
    side_before = _sidecar_bytes(d)
    rc, out = _run(d, "--apply", restore=[f"{keys['curated'][1]}={RESTORED}"])
    assert rc == 0, out
    assert (d / mi.INDEX_NAME).read_bytes() != idx_before, (
        f"precondition: the apply rewrote the index, so there was something to back up:\n{out}")

    root = rmx_home / "backups" / "memory-hooks"
    dirs = sorted(root.iterdir()) if root.is_dir() else []
    assert len(dirs) == 1, f"one backup dir expected under {root}, got {dirs}\n{out}"
    bakdir = dirs[0]
    assert bakdir.name.startswith(f"{d.parent.name}-"), (
        f"the backup dir is named for the project dir (`_repair_backup_dir`): {bakdir.name}")
    bak_index = bakdir / mi.INDEX_NAME
    assert bak_index.is_file(), (
        f"the pre-apply {mi.INDEX_NAME} must be backed up into {bakdir}; it holds "
        f"{sorted(p.name for p in bakdir.iterdir())}\n{out}")
    assert bak_index.read_bytes() == idx_before, (
        "the index backup must be byte-equal to the index BEFORE the apply")
    assert (bakdir / mi.HOOKS_SIDECAR).read_bytes() == side_before, (
        "the sidecar backup sits in the SAME dir, byte-equal to the pre-apply sidecar")
    assert f"backup: {bak_index}" in out, f"the index backup path must be printed:\n{out}"


# ---- folded from test_bug199_r2_remedy.py: bug-199 r2 remedy: ch-bsd r1 #s-1, #s-2, #m-1 on `--repair-cut-hooks --apply`. 

HAND = "MY OWN HAND-WRITTEN HOOK, typed into MEMORY.md after the last write"

# The message an index-write failure must print: that NOTHING was changed. Base and branch
# print neither phrase.
NOTHING_CHANGED = re.compile(
    r"nothing (was |has been )?changed|(left|are|is|were) (both )?(untouched|unchanged)", re.I)


def _hand_edit(d: Path, old_hook: str, new_hook: str) -> None:
    idx = d / mi.INDEX_NAME
    text = _index(d)
    assert text.count(old_hook) == 1, f"precondition: {old_hook!r} is on one line:\n{text}"
    idx.write_text(text.replace(old_hook, new_hook), encoding="utf-8")


def _kept_line(out: str, link: str) -> "str | None":
    """The output line that names `link` as kept because it was edited by hand."""
    for ln in out.splitlines():
        low = ln.lower()
        if link in ln and "kept" in low and "hand" in low:
            return ln
    return None


def _replaced_line(out: str, link: str) -> "str | None":
    """The output line that names `link` as a hand edit the restore replaced."""
    for ln in out.splitlines():
        low = ln.lower()
        if link in ln and "replac" in low and "hand" in low:
            return ln
    return None


def _rewrite_line(out: str, link: str) -> "str | None":
    for ln in out.splitlines():
        if re.search(rf"\brewrite\b.*{re.escape(mi.INDEX_NAME)} line {re.escape(link)}\s*$",
                     ln):
            return ln
    return None


def _backup_dirs(home: Path) -> list:
    root = home / "backups" / "memory-hooks"
    return sorted(root.iterdir()) if root.is_dir() else []


# ---- #s-1: a hand edit on an AFFECTED line ---------------------------------------------

def test_s1_a_drop_keeps_a_hand_edit_on_the_affected_line_and_says_so(stale):
    """Probe B1: the derived key is dropped, but its line no longer carries the cut the
    sidecar rendered -- the user retyped it. The line is kept, the output says so, and the
    hand edit still wins the next `write` (as at base)."""
    d, keys = stale
    link, key = keys["derived"]
    _hand_edit(d, DERIVED_CUT, HAND)
    rc, out = _run(d, "--apply")
    assert rc == 0, out
    assert _hook_of(d, link) == HAND, (
        f"the apply overwrote a hand-edited hook on an affected line; it survives only in "
        f"the backup now (#s-1):\n{_index(d)}\n--- output ---\n{out}")
    assert _kept_line(out, link), (
        f"the output must name {link} as kept (hand edit), not as rewritten:\n{out}")
    assert _rewrite_line(out, link) is None, f"{link} is reported as rewritten:\n{out}"
    mi.write(d, out=_quiet())
    assert _hook_of(d, link) == HAND, f"the next write lost the hand edit:\n{_index(d)}"


def test_s1_a_restore_replaces_a_hand_edit_and_says_so(stale, rmx_home):
    """Probe B2: the operator restores a key whose line the user retyped by hand after the
    last write. `--restore k=text` is the newer, explicit instruction for that key, so it
    REPLACES the hand edit -- keeping it would let the next `write` read it as a hand edit
    that wins, reverting the restore (bug-199 again). The replacement is named in the output
    (not printed as a plain rewrite), and the hand edit stays recoverable from the backup
    (team-lead decision, 2026-11-10)."""
    d, keys = stale
    link, key = keys["curated"]
    _hand_edit(d, CURATED_CUT, HAND)
    hand_line = next(ln for ln in _index(d).splitlines() if f"]({link})" in ln)
    rc, out = _run(d, "--apply", restore=[f"{key}={RESTORED}"])
    assert rc == 0, out
    assert _hook_of(d, link) == RESTORED, (
        f"the restore must replace the hand edit on its line:\n{_index(d)}\n{out}")
    assert _replaced_line(out, link), (
        f"the output must name {link} as a REPLACED hand edit, not as a plain rewrite "
        f"(#s-1, B2):\n{out}")
    dirs = _backup_dirs(rmx_home)
    assert len(dirs) == 1, f"one backup dir expected, got {dirs}\n{out}"
    bak = dirs[0] / mi.INDEX_NAME
    assert bak.is_file() and hand_line in bak.read_text(encoding="utf-8").splitlines(), (
        f"the replaced hand edit must be recoverable from the index backup {bak}:\n"
        f"{bak.read_text(encoding='utf-8') if bak.is_file() else '(missing)'}")
    mi.write(d, out=_quiet())
    assert _hook_of(d, link) == RESTORED, (
        f"the next write reverted the restore:\n{_index(d)}")
    assert json.loads(_sidecar_bytes(d))[key] == RESTORED


def test_s1_a_rendered_line_is_still_rewritten_beside_a_kept_hand_edit(stale):
    """One apply, two affected lines: the hand-edited derived line is kept, the curated line
    that still carries its rendered cut is rewritten to the restore (bug-199 itself). A fix
    that stops rewriting altogether fails here."""
    d, keys = stale
    dlink, _dkey = keys["derived"]
    clink, ckey = keys["curated"]
    _hand_edit(d, DERIVED_CUT, HAND)
    rc, out = _run(d, "--apply", restore=[f"{ckey}={RESTORED}"])
    assert rc == 0, out
    assert _hook_of(d, dlink) == HAND, f"hand edit overwritten (#s-1):\n{_index(d)}\n{out}"
    assert _kept_line(out, dlink), f"{dlink} not named as kept (hand edit):\n{out}"
    assert _hook_of(d, clink) == RESTORED, f"the rendered line was not rewritten:\n{_index(d)}"
    assert _rewrite_line(out, clink), f"{clink} must be reported as rewritten:\n{out}"
    mi.write(d, out=_quiet())
    assert _hook_of(d, dlink) == HAND, _index(d)
    assert _hook_of(d, clink) == RESTORED, _index(d)
    assert json.loads(_sidecar_bytes(d))[ckey] == RESTORED


# ---- #s-2: the MEMORY.md write fails after the sidecar write ---------------------------

def _assert_rolled_back(d: Path, home: Path, before: dict, rc: int, out: str) -> None:
    assert rc != 0, f"an index-write failure must exit non-zero:\n{out}"
    assert _sidecar_bytes(d) == before["side"], (
        f"the sidecar was left repaired while the index stayed stale -- the bug-199 state, "
        f"which the next automated write turns back into the cuts (#s-2):\n"
        f"now:    {_sidecar_bytes(d)[:300]!r}\nbefore: {before['side'][:300]!r}\n"
        f"--- output ---\n{out}")
    assert (d / mi.INDEX_NAME).read_bytes() == before["index"], "the index changed"
    assert stat.S_IMODE((d / mi.HOOKS_SIDECAR).stat().st_mode) == before["mode"], (
        "the sidecar rollback must keep the sidecar's mode (the atomic write's contract)")
    assert sorted(p.name for p in d.iterdir()) == before["names"], (
        f"the failed apply left files behind in the memdir: "
        f"{sorted(p.name for p in d.iterdir())}")
    assert NOTHING_CHANGED.search(out), (
        f"the failure message must say nothing was changed (it must not read as a partial "
        f"write followed by `refused`):\n{out}")
    dirs = _backup_dirs(home)
    assert len(dirs) == 1, f"one backup dir expected, got {dirs}\n{out}"
    assert str(dirs[0]) in out, f"the message must still name the backup {dirs[0]}:\n{out}"


def _snapshot(d: Path) -> dict:
    os.chmod(d / mi.HOOKS_SIDECAR, 0o640)       # a non-default mode the rollback must keep
    return {"side": _sidecar_bytes(d), "index": (d / mi.INDEX_NAME).read_bytes(),
            "mode": 0o640, "names": sorted(p.name for p in d.iterdir())}


def test_s2_a_real_index_write_failure_puts_the_sidecar_back(stale, rmx_home):
    """REAL fault, real entry point (child process): MEMORY.md is immutable, so the index
    rename fails with EPERM while reading the index for the rewrite and its backup works."""
    d, keys = stale
    before = _snapshot(d)
    idx = d / mi.INDEX_NAME
    os.chflags(idx, stat.UF_IMMUTABLE)
    try:
        rc, out = _run(d, "--apply", restore=[f"{keys['curated'][1]}={RESTORED}"])
    finally:
        os.chflags(idx, 0)
    _assert_rolled_back(d, rmx_home, before, rc, out)


def test_s2_an_injected_index_write_failure_puts_the_sidecar_back(stale, rmx_home,
                                                                  monkeypatch, capsys):
    """Probe C, in-process: `_atomic_write_text` fails with ENOSPC for the index ONLY; the
    sidecar write -- and a sidecar rollback through the same helper -- run for real."""
    d, keys = stale
    before = _snapshot(d)
    real = mi._atomic_write_text
    calls: list = []

    def index_write_fails(memdir, name, text):
        calls.append(name)
        if name == mi.INDEX_NAME:
            raise OSError(errno.ENOSPC, "No space left on device")
        return real(memdir, name, text)

    monkeypatch.setattr(mi, "_atomic_write_text", index_write_fails)
    buf = io.StringIO()
    rc = mi.repair_cut_hooks(d, apply=True, restores=[f"{keys['curated'][1]}={RESTORED}"],
                             out=buf)
    cap = capsys.readouterr()
    out = buf.getvalue() + cap.out + cap.err
    assert mi.INDEX_NAME in calls, (
        f"precondition: the apply reached the index write through the seam: {calls}\n{out}")
    _assert_rolled_back(d, rmx_home, before, rc, out)


# ---- #m-1: a restore keyed by a moved file's OLD path ---------------------------------

def test_m1_a_restore_keyed_by_a_moved_files_old_path_rewrites_its_line(tmp_path, rmx_home):
    """Probe D: the sidecar keys the memory by `project_curated.md`; the file has since moved
    to `sub/project_curated.md` and its index line links the new path (the 26.4/26.5
    migration window). The old-path key aliases to the memory's id, so the restore must reach
    that line too -- otherwise the next `write` puts the cut back (bug-199 via the move)."""
    d = tmp_path / "moved" / "memory"
    d.mkdir(parents=True)
    _mem(d, "project_curated", title="Curated", body="Prose unrelated to the curated hook.")
    _mem(d, "project_fine", title="Fine", body="Prose of the fine one.")
    _write_sidecar(d, {"project_curated.md": CURATED_CUT,
                       "project_fine.md": "an intact curated hook with no cut"})
    mi.write(d, out=_quiet())
    (d / "sub").mkdir()
    shutil.move(d / "project_curated.md", d / "sub" / "project_curated.md")
    idx = d / mi.INDEX_NAME
    idx.write_text(_index(d).replace("](project_curated.md)", "](sub/project_curated.md)"),
                   encoding="utf-8")
    link = "sub/project_curated.md"
    assert _hook_of(d, link) == CURATED_CUT, "precondition: the moved line carries the cut"
    assert len(RESTORED) <= _room(d, link), "precondition: the moved line has room"

    rc, out = _run(d, "--apply", restore=[f"project_curated.md={RESTORED}"])
    assert rc == 0, out
    assert _hook_of(d, link) == RESTORED, (
        f"a restore keyed by the moved file's OLD path left its line stale (#m-1):\n"
        f"{_index(d)}\n--- output ---\n{out}")
    mi.write(d, out=_quiet())
    assert _hook_of(d, link) == RESTORED, (
        f"the next write reverted the old-path restore to the cut (#m-1):\n{_index(d)}")
    values = json.loads(_sidecar_bytes(d)).values()
    assert CURATED_CUT not in values and RESTORED in values, _sidecar_bytes(d)
