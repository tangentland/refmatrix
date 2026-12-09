"""Ingest emits per-pass progress so the blocking daemon ingest isn't opaque."""
from __future__ import annotations

from pathlib import Path

from refmatrix.ingest import ingest_path
from refmatrix.store import Store


def test_ingest_path_fires_progress_cb_per_pass(tmp_path):
    (tmp_path / "a.py").write_text("def foo():\n    return 1\n")
    (tmp_path / "r.md").write_text("# Title\n\nbody about foo\n")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    phases: list[tuple[str, int, int]] = []
    n = ingest_path(s, tmp_path, source="auto", semantic=True,
                    progress_cb=lambda ph, d, t: phases.append((ph, d, t)))
    assert n >= 1
    names = [p[0] for p in phases]
    assert any("tldr/tree" in x for x in names)        # primary pass
    assert any("python-semantic" in x for x in names)  # semantic pass (a.py)
    assert any("markdown/adr" in x for x in names)      # md pass
    # the semantic pass reports its file count
    sem = [p for p in phases if p[0] == "code+docs: python-semantic"]
    assert sem and sem[0][2] == 1
    s.close()


def test_ingest_path_reports_per_file_counts(tmp_path):
    """The parse-heavy loops report incremental done/total, not just a single
    pass marker — so a big tree shows movement, not a frozen line."""
    for i in range(30):
        (tmp_path / f"m{i}.py").write_text(f"def f{i}():\n    return {i}\n")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    sem: list[tuple[int, int]] = []
    ingest_path(s, tmp_path, source="auto", semantic=True,
                progress_cb=lambda ph, d, t: (
                    sem.append((d, t)) if ph == "code+docs: python-semantic" else None))
    # incremental: a mid-run count (25/30) and a final (30/30)
    assert (30, 30) in sem
    assert any(0 < d < 30 for d, _ in sem)
    s.close()


def test_ingest_path_progress_cb_is_optional_and_isolated(tmp_path):
    """No cb → silent (back-compat); a throwing cb never breaks the ingest."""
    (tmp_path / "a.py").write_text("x = 1\n")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    assert ingest_path(s, tmp_path) >= 0           # no cb, unchanged behavior
    def _boom(*a):
        raise RuntimeError("progress sink died")
    # a broken sink is swallowed — ingest still completes
    assert ingest_path(s, tmp_path, source="tree", progress_cb=_boom) >= 0
    s.close()


def test_a_repeated_skip_is_logged_once_per_change(tmp_path):
    """Task 33.2 R9 (AC-9, D7, bug-518): an ingest of unchanged GMD docs wrote one
    `ingest-progress pass1-skip` / `pass2-skip` line per logged file to `rmxd.log`. A re-ingest
    of 20 unchanged GMD docs through the daemon's op writes ONE skip summary line naming the
    skipped count."""
    import tempfile
    from refmatrix import daemon as dm
    base = Path(tempfile.mkdtemp(prefix="r332g-"))
    root = base / "proj" / ".refmatrix"
    root.parent.mkdir()
    docs = base / "proj" / "docs"
    docs.mkdir()
    for k in range(20):
        (docs / f"n{k}.md").write_text(
            f'---\ngmd: "0.1"\nid: probe-note-{k}\ntitle: "Probe note {k}"\ntags: [probe]\n---\n\n'
            f"# Probe note {k} {{#root}}\n\nbody of note {k}\n", encoding="utf-8")
    Store(root).init()
    d = dm.Daemon(root)
    d.store = Store(root)
    d.store.init()
    d._request_snapshot = lambda: None
    d.log_fh = (root / "rmxd.log").open("a", encoding="utf-8")
    try:
        dm._op_ingest_gmd(d, {"targets": [str(docs)]})
        mark = (root / "rmxd.log").stat().st_size
        dm._op_ingest_gmd(d, {"targets": [str(docs)]})
        d.log_fh.flush()
        text = (root / "rmxd.log").read_bytes()[mark:].decode("utf-8")
        skips = [ln for ln in text.splitlines() if "skip" in ln and "ingest" in ln]
        assert len(skips) == 1, (f"{len(skips)} skip lines for one ingest run of 20 unchanged "
                                 f"docs: {skips}")
        assert "20" in skips[0], f"the skip summary does not name the 20 skipped: {skips[0]}"
    finally:
        d.log_fh.close()
        d.store.close()
        import shutil
        shutil.rmtree(base, ignore_errors=True)
