"""Task 26.6 (plan-26, building plan-19's 19.4) — RED on the production path.

Every behavioural test here drives the REAL `rmx` CLI (click, in-process) or the REAL
`rmx_memory_compile` verb against a REAL spawned daemon (`spawn_daemon_subprocess`) over a
throwaway store under a short `mkdtemp()` root, inside task 23.0's sandbox (tmp `HOME`, the
conftest's live-socket refusal). No mock of compile, of `apply_plan` or of the bridge. The
one in-process test (single-flight) drives the registered `OPS["memory_compile"]` handler on a
`Daemon` object over a tmp store, because holding a SPAWNED daemon's writer lock from a test
is impossible; it is the same handler the socket dispatches.

What is NOT here, and where it went (task-26.6 `#plan-19-delta`):
- 19.4 R1's tick registration and AC-2 (armed/unarmed days, `runs.jsonl`, `hub maintain arm`)
  land with task 17.2;
- 19.4 R3 (compile regenerates `MEMORY.md`), AC-3 and the marker-ON leg of AC-6 need 26.7's
  subject render (task-26.6 header: "R3 and AC-3 of 19.4 also need task-26.7");
- 19.4 AC-4's recall leg is 25.1 AC-6's (r2 s1).

Seeds are written through `Store` BEFORE the daemon opens the (throwaway) store, with
deterministic vectors — the same technique as tests/test_memory_compile.py and
tests/test_brief_real_daemon.py — because the sandbox has no embedding model.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from click.testing import CliRunner

from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix import discovery, handoff, memory_index, verbs
from refmatrix.store import Store
import tests.test_memory_compile_scope as T
import socket
from concurrent.futures import ThreadPoolExecutor
import refmatrix.store as store_mod
from refmatrix import brief, consolidate

if importlib.util.find_spec("lance") is None:
    pytest.skip("lance not installed", allow_module_level=True)

DIM = 8
# Small-corpus knobs: the defaults (`--hub-df-frac 0.10`, adaptive threshold) are tuned for
# hundreds of memories; on eight they would drop every concept as a hub.
P = ["--threshold", "0.5", "--k", "4", "--min-size", "2", "--hub-df-frac", "0.5",
     "--bridge-min", "0.35"]
VP = {"threshold": 0.5, "k": 4, "min_size": 2, "hub_df_frac": 0.5, "bridge_min": 0.35}

GMD = ('---\ngmd: "0.1"\nid: {id}\ntitle: "{id}"\ntags: [project]\nmetadata:\n'
       '  type: {t}\n---\n# {id} {{#root}}\n\n{body}\n')


def _unit(*components: float) -> np.ndarray:
    v = np.zeros(DIM, dtype="float32")
    for i, c in enumerate(components):
        v[i] = c
    return v / (np.linalg.norm(v) or 1.0)


def _cid(names) -> str:
    """19.4 R6 / 19.6 R9's member-set hash, written out here on purpose: the test must not
    trust `stm.cluster_cid` to define its own expected value."""
    return hashlib.sha256("\n".join(sorted(names)).encode("utf-8")).hexdigest()[:8]


# ---------------------------------------------------------------- seeds ---

def _seed_plain(s: Store, part: str) -> None:
    """`_seed_scopes` without impressions and without `tag: pattern` docs: the R5 tests do
    not depend on R-A's corpus split, so their RED at HEAD reaches the stale assertions."""
    _seed_scopes(s, part, full=False)


def _seed_scopes(s: Store, part: str, *, full: bool = True) -> None:
    """Project memories AND impressions, each forming clusters, plus one `tag: pattern` doc in
    each corpus that NEITHER scope may take (R-A corpus selection). The memory corpus and the
    pattern corpus both cluster under the concept `daemon_ops`, so B3's identity collision
    (`subject_daemon_ops` for both) is reachable."""
    with s.with_partition(part):
        ops = s.add_concept("daemon_ops")
        jet = s.add_concept("jetsam")
        lock = s.add_concept("store_lock")
        rmx = s.add_concept("rmx")
        spec = [
            # name, mtype, tags, concepts, vector
            ("m_ops_a", "project", None, [ops, rmx], _unit(1.0, 0.02)),
            ("m_ops_b", "project", None, [ops, rmx], _unit(1.0, 0.03)),
            ("m_jet_a", "project", None, [jet, rmx], _unit(0, 1.0, 0.02)),
            ("m_jet_b", "feedback", None, [jet, rmx], _unit(0, 1.0, 0.03)),
            ("m_hub_a", "project", None, [rmx], _unit(0, 0, 0, 0, 0, 0, 1.0)),
            ("m_hub_b", "project", None, [rmx], _unit(0, 0, 0, 0, 0, 0, 0, 1.0)),
            # a non-impression doc tagged `pattern`: out of BOTH scopes
            ("m_pat", "project", ["pattern"], [jet, rmx], _unit(0, 1.0, 0.025)),
            ("i_ops_a", "impression", None, [ops], _unit(0, 0, 1.0, 0.02)),
            ("i_ops_b", "impression", None, [ops], _unit(0, 0, 1.0, 0.03)),
            ("i_lock_a", "impression", None, [lock], _unit(0, 0, 0, 1.0, 0.02)),
            ("i_lock_b", "impression", None, [lock], _unit(0, 0, 0, 1.0, 0.03)),
            # an impression tagged `pattern` (a written pattern doc): out of BOTH scopes
            ("i_pat", "impression", ["pattern"], [ops], _unit(0, 0, 1.0, 0.025)),
        ]
        if not full:
            spec = [r for r in spec if r[1] != "impression" and not r[2]]
        ids = {}
        for name, mtype, tags, concepts, _v in spec:
            ids[name] = s.add_memory(name, f"body of {name}", mtype=mtype, tags=tags)
            for c in concepts:
                s.link("mentions", c, ids[name])
        s.upsert_vector([ids[n] for n, *_ in spec], np.vstack([r[4] for r in spec]),
                        kind="memory", dim=DIM)
        s.flush_fragments()


def _seed_tandem(s: Store, part: str) -> None:
    """Two clusters that share their ONLY label `tandem` (r2 m7: duplicate labels), plus a
    third memory of mtype `late` that joins cluster A when it is not excluded (AC-4b)."""
    with s.with_partition(part):
        t = s.add_concept("tandem")
        spec = [
            ("ta1", "project", _unit(1.0, 0.02)), ("ta2", "project", _unit(1.0, 0.03)),
            ("tb1", "project", _unit(0, 0, 1.0, 0.02)), ("tb2", "project", _unit(0, 0, 1.0, 0.03)),
            ("tc", "late", _unit(1.0, 0.025)),
        ]
        ids = {}
        for name, mtype, _v in spec:
            ids[name] = s.add_memory(name, f"body of {name}", mtype=mtype)
            s.link("mentions", t, ids[name])
        s.upsert_vector([ids[n] for n, *_ in spec], np.vstack([r[2] for r in spec]),
                        kind="memory", dim=DIM)
        s.flush_fragments()


# -------------------------------------------------------------- harness ---

@pytest.fixture
def spawn(monkeypatch):
    """`spawn(seed_fn)` -> ctx: a throwaway store under a SHORT mkdtemp root (macOS sun_path),
    seeded, then served by a real spawned daemon. The CLI resolves it through
    `REFMATRIX_ROOT`; the snapshot debounce is 60 s (19.4 round-6 #s-3) so a reader that goes
    through the replica sees nothing the op just wrote."""
    made = []

    def _make(seed=None, *, pre=None):
        base = Path(tempfile.mkdtemp(prefix="r266-"))
        root = base / "proj" / ".refmatrix"
        root.mkdir(parents=True)
        s = Store(root)
        s.init()
        part = discovery.store_name(root)
        try:
            if seed is not None:
                seed(s, part)
            if pre is not None:
                pre(s, part)
        finally:
            s.close()
        monkeypatch.setenv("REFMATRIX_ROOT", str(root))
        monkeypatch.delenv("RMX_PARTITION", raising=False)
        monkeypatch.setenv("RMX_SNAPSHOT_DEBOUNCE_MS", "60000")
        monkeypatch.setenv("COLUMNS", "250")
        dm.spawn_daemon_subprocess(root, watch_root=[])
        assert dm.ping(root), "sandbox daemon never answered"
        made.append((base, root))
        return SimpleNamespace(base=base, root=root, part=part)

    yield _make
    for base, root in made:
        try:
            dm.stop_daemon(root)
        finally:
            shutil.rmtree(base, ignore_errors=True)


def _cli(*argv: str):
    r = CliRunner().invoke(cli_mod.main, list(argv))
    out = r.output + (getattr(r, "stderr", "") or "")
    return r.exit_code, out


def _ok(*argv: str) -> str:
    code, out = _cli(*argv)
    assert code == 0, f"`rmx {' '.join(argv)}` exited {code}:\n{out}"
    return out


def _fresh(ctx) -> None:
    """Force the read snapshot. The daemon's read ops (`subject_list`, `memory_get`,
    `memory_iter`) answer from the mirror / snapshot, which the 60 s debounce holds back; the
    READ surfaces are not what these tests are about, so the harness refreshes them
    explicitly rather than sleeping."""
    r = dm.call(ctx.root, "snapshot", {"force": True}, timeout=60, retries=0)
    assert r.get("ok"), r


def _subjects(ctx) -> dict:
    """{subject row name: {"metadata": ..., "leaves": [sorted leaf names]}} read through the
    daemon's read-routed ops, after a forced snapshot."""
    _fresh(ctx)
    r = dm.call(ctx.root, "subject_list", {"partition": ctx.part}, timeout=30, retries=0)
    assert r.get("ok"), r
    out = {}
    for row in r["result"]["rows"]:
        lv = dm.call(ctx.root, "subject_leaves", {"subject": row["id"], "partition": ctx.part},
                     timeout=30, retries=0)
        assert lv.get("ok"), lv
        out[row["name"]] = {"metadata": row["metadata"],
                            "leaves": sorted(m["name"] for m in lv["result"]["rows"])}
    return out


def _scoped(subjects: dict, scope: str) -> dict:
    return {n: v for n, v in subjects.items()
            if (v["metadata"] or {}).get("compiled_scope") == scope}


def _canon(d: dict) -> str:
    return json.dumps(d, sort_keys=True, default=str)


def _compile_verb(ctx, **kw) -> dict:
    """The MCP surface: `rmx_memory_compile` run exactly as the MCP transport runs it."""
    assert "rmx_memory_compile" in verbs.VERBS, "no `rmx_memory_compile` verb (19.4 R1 op half)"
    return verbs.VERBS["rmx_memory_compile"].run(ctx.root, {**VP, "partition": ctx.part, **kw})


# ======================================================= AC-A (R-A, B3) ===

def test_ac_a_pattern_apply_leaves_every_memory_subject_byte_identical(spawn):
    ctx = spawn(_seed_scopes)
    _ok("memory", "compile", "--apply", *P)
    first = _subjects(ctx)
    mem = _scoped(first, "memory")
    assert mem.get("subject_daemon_ops", {}).get("leaves") == ["m_ops_a", "m_ops_b"], first
    assert mem.get("subject_jetsam", {}).get("leaves") == ["m_jet_a", "m_jet_b"], first
    filed = {leaf for v in mem.values() for leaf in v["leaves"]}
    # R-A corpus: scope `memory` takes no impression and no `tag: pattern` doc.
    assert not {x for x in filed if x.startswith("i_")}, filed
    assert "m_pat" not in filed, filed

    _ok("memory", "compile", "--apply", "--scope", "pattern", *P)
    second = _subjects(ctx)
    for name, before in mem.items():
        assert _canon(second.get(name)) == _canon(before), (
            f"the pattern compile touched memory-scope subject {name}: "
            f"{before} -> {second.get(name)}")
    pat = _scoped(second, "pattern")
    assert pat.get("subject_pattern_daemon_ops", {}).get("leaves") == ["i_ops_a", "i_ops_b"], second
    assert pat.get("subject_pattern_store_lock", {}).get("leaves") == ["i_lock_a", "i_lock_b"]
    assert all(n.startswith("subject_pattern_") for n in pat), sorted(pat)
    taken = {leaf for v in pat.values() for leaf in v["leaves"]}
    assert taken <= {"i_ops_a", "i_ops_b", "i_lock_a", "i_lock_b"}, taken   # never m_*, never i_pat


def test_ac_a_memory_apply_leaves_every_pattern_subject_byte_identical(spawn):
    ctx = spawn(_seed_scopes)
    _ok("memory", "compile", "--apply", "--scope", "pattern", *P)
    pat = _scoped(_subjects(ctx), "pattern")
    assert set(pat) == {"subject_pattern_daemon_ops", "subject_pattern_store_lock"}, pat
    _ok("memory", "compile", "--apply", *P)
    after = _subjects(ctx)
    for name, before in pat.items():
        assert _canon(after.get(name)) == _canon(before), (
            f"the memory compile touched pattern subject {name}: {before} -> {after.get(name)}")
    # The two scopes' `daemon_ops` subjects are two rows, not one identity (store.py slug).
    assert after["subject_daemon_ops"]["leaves"] == ["m_ops_a", "m_ops_b"]
    assert after["subject_pattern_daemon_ops"]["leaves"] == ["i_ops_a", "i_ops_b"]


def _legacy_subject(s: Store, part: str) -> None:
    """A pre-26.6 compiled row: `compiled_by` set, no `compiled_scope` (R-A: scope `memory`)."""
    with s.with_partition(part):
        rec = s.upsert_subject("legacy topic", metadata={
            "compiled_by": "memory-compile", "compiled_at": 1.0})
        hub = s.get_memory("m_hub_a")
        s.link_part_of(int(hub["id"]), int(rec["id"]))
        s.flush_fragments()


def test_ac_a_a_row_without_compiled_scope_belongs_to_scope_memory(spawn):
    ctx = spawn(_seed_scopes, pre=_legacy_subject)
    before = _subjects(ctx)["subject_legacy_topic"]
    assert before["leaves"] == ["m_hub_a"]
    _ok("memory", "compile", "--apply", "--scope", "pattern", *P)
    assert _canon(_subjects(ctx)["subject_legacy_topic"]) == _canon(before), \
        "a pattern compile pruned or marked a pre-26.6 (scope `memory`) row"
    _ok("memory", "compile", "--apply", *P)
    legacy = _subjects(ctx)["subject_legacy_topic"]
    # The memory compile owns it: its leaf is re-filed away (m_hub_a clusters nowhere) and the
    # emptied row is marked stale, never deleted.
    assert legacy["leaves"] == [], legacy
    assert legacy["metadata"].get("stale") is True, legacy
    assert legacy["metadata"].get("stale_since"), legacy


# ================================================ AC-0: 19.4 AC-4 (R5) ===

def test_ac4_a_subject_left_empty_is_marked_stale_kept_protected_and_listed(spawn):
    ctx = spawn(_seed_plain)
    _ok("memory", "compile", "--apply", *P)
    assert _subjects(ctx)["subject_jetsam"]["leaves"] == ["m_jet_a", "m_jet_b"]
    # m_jet_b is the only `feedback` row: leaving it out empties `jetsam` (a 1-member group is
    # no cluster). `--exclude-mtype` REPLACES the default globs, so they are restated.
    out = _ok("memory", "compile", "--apply", "--exclude-mtype", "feedback",
              "--exclude-mtype", "session*", "--exclude-mtype", "digest*",
              "--exclude-mtype", "subject", *P)
    m = re.search(r"(\d+) marked stale", out)
    assert m and int(m.group(1)) == 1, f"R7: the apply must say how many it marked stale:\n{out}"

    subj = _subjects(ctx)
    jet = subj.get("subject_jetsam")
    assert jet is not None, "compile removed the emptied subject row (R4/R5: never removed)"
    assert jet["leaves"] == []
    assert jet["metadata"].get("stale") is True, jet
    assert jet["metadata"].get("stale_since"), jet
    assert not subj["subject_daemon_ops"]["metadata"].get("stale"), "a live subject was marked"

    # `rmx memory get subject_jetsam` (the verb the CLI and MCP share) still returns it.
    _fresh(ctx)
    got = verbs.memory(ctx.root, action="get", name="subject_jetsam", partition=ctx.part)
    assert (got.get("memory") or {}).get("metadata", {}).get("stale") is True, got
    # R-D: the `rmx_memory` subject listing carries the mark, so CLI and MCP agree.
    rows = verbs.memory(ctx.root, action="list", mtype="subject", partition=ctx.part)["rows"]
    by = {r["name"]: r for r in rows}
    assert by["subject_jetsam"]["metadata"].get("stale") is True
    assert by["subject_jetsam"]["metadata"].get("stale_since")
    assert not by["subject_daemon_ops"]["metadata"].get("stale")
    # R-D: `rmx memory list --type subject` SHOWS the mark on the stale row only.
    listing = _ok("memory", "list", "--type", "subject")
    lines = {ln for ln in listing.splitlines() if "subject_" in ln}
    jet_line = [ln for ln in lines if "subject_jetsam" in ln]
    ops_line = [ln for ln in lines if "subject_daemon_ops" in ln]
    assert jet_line and "stale" in jet_line[0].lower(), listing
    assert ops_line and "stale" not in ops_line[0].lower(), listing

    # Still `protected` (19.4 R5). Read from the throwaway catalog once its daemon is gone.
    dm.stop_daemon(ctx.root)
    s = Store(ctx.root)
    try:
        with s.with_partition(ctx.part):
            row = s._read().execute(
                "SELECT protected FROM entities WHERE partition_id=? AND name=?",
                (s._partition_id, "subject_jetsam")).fetchone()
    finally:
        s.close()
    assert row is not None and bool(row[0]) is True


def test_r5_a_stale_subject_that_regains_members_is_unmarked(spawn):
    ctx = spawn(_seed_plain)
    excl = ["feedback", "session*", "digest*", "subject"]
    _compile_verb(ctx, apply=True)
    marked = _compile_verb(ctx, apply=True, exclude_mtypes=excl)
    assert marked["stale_new"] == 1, marked
    assert _subjects(ctx)["subject_jetsam"]["metadata"].get("stale") is True
    back = _compile_verb(ctx, apply=True)
    assert back["stale_unmarked"] == 1, back
    jet = _subjects(ctx)["subject_jetsam"]
    assert jet["leaves"] == ["m_jet_a", "m_jet_b"]
    assert not jet["metadata"].get("stale"), jet
    assert "stale_since" not in jet["metadata"], jet


# ===================================== AC-0: 19.4 AC-4b / AC-5 (R5, R6) ===

def test_ac4b_one_member_gained_mints_one_subject_and_marks_one_stale(spawn):
    ctx = spawn(_seed_tandem)
    late_out = ["late", "session*", "digest*", "subject"]
    kw = {"hub_df_frac": 1.0}
    r1 = _compile_verb(ctx, apply=True, exclude_mtypes=late_out, **kw)
    s1 = _subjects(ctx)
    a_old = f"subject_tandem_{_cid(['ta1', 'ta2'])}"
    b = f"subject_tandem_{_cid(['tb1', 'tb2'])}"
    # r2 m7: BOTH duplicated labels carry the member-set hash, never `-2` by cluster order.
    assert set(s1) == {a_old, b}, sorted(s1)

    r2 = _compile_verb(ctx, apply=True, **kw)            # `tc` joins cluster A
    s2 = _subjects(ctx)
    a_new = f"subject_tandem_{_cid(['ta1', 'ta2', 'tc'])}"
    assert set(s2) - set(s1) == {a_new}, sorted(s2)
    assert s2[a_old]["leaves"] == [] and s2[a_old]["metadata"].get("stale") is True
    assert s2[b]["leaves"] == ["tb1", "tb2"] and not s2[b]["metadata"].get("stale")
    assert r2["stale_new"] == 1, r2
    assert r2["stale_total"] == r1["stale_total"] + 1, (r1, r2)

    r3 = _compile_verb(ctx, apply=True, **kw)            # no membership change
    assert set(_subjects(ctx)) == set(s2)
    assert r3["stale_new"] == 0 and r3["stale_total"] == r2["stale_total"], r3


# ============================================ R1 op half (19.4, R-D verb) ===

def test_verb_dry_run_plans_writes_nothing_and_says_who_invoked_it(spawn):
    ctx = spawn(_seed_scopes)
    res = _compile_verb(ctx)                              # default: apply=False
    assert res["dry_run"] is True and res["applied"] is False, res
    assert res["scope"] == "memory" and res["invoked_by"] == "mcp", res
    labels = {c["label"] for c in res["plan"]["clusters"]}
    assert {"daemon_ops", "jetsam"} <= labels, labels
    assert _subjects(ctx) == {}, "a dry run wrote subjects"


def _inproc_daemon(tmp_path: Path):
    from concurrent.futures import ThreadPoolExecutor
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    part = discovery.store_name(root)
    _seed_scopes(s, part)
    d = dm.Daemon(root)
    d.store = s
    d._bg_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="t266-bg")
    return d, s, part


def test_single_flight_second_call_answers_already_running_and_status_is_lock_free(tmp_path):
    """19.4 R1 / 17.1 R11: a call arriving while a compile runs starts nothing and answers
    `already_running`; `status=True` answers without the store lock. The test HOLDS the writer
    lock so the first compile cannot finish; every probe runs in a thread with a bound, so a
    guard that is missing FAILS here instead of hanging (feedback_mutation_must_fail_not_hang)."""
    assert "memory_compile" in dm.OPS, "no `memory_compile` daemon op (19.4 R1 op half)"
    op = dm.OPS["memory_compile"]
    d, s, part = _inproc_daemon(tmp_path)
    args = {**VP, "partition": part, "dry_run": False, "invoked_by": "cli"}
    box: dict = {}

    def _run(key, a):
        try:
            box[key] = op(d, a)
        except Exception as e:            # noqa: BLE001 — recorded, asserted below
            box[key] = e

    first = threading.Thread(target=_run, args=("first", args), daemon=True)
    try:
        with d._store_lock:
            first.start()
            deadline = time.monotonic() + 10
            running = False
            while time.monotonic() < deadline and not running:
                st = threading.Thread(target=_run, args=("status", {"status": True,
                                                                    "partition": part}),
                                      daemon=True)
                st.start()
                st.join(timeout=3)
                assert not st.is_alive(), "status=True blocked on the store lock (not lock-free)"
                res = box.pop("status")
                assert not isinstance(res, Exception), res
                running = bool(res.get("running"))
                if not running:
                    time.sleep(0.05)
            assert running, "status=True never reported the first compile as running"
            second = threading.Thread(target=_run, args=("second", args), daemon=True)
            second.start()
            second.join(timeout=5)
            assert not second.is_alive(), (
                "the second call blocked behind the first instead of answering already_running")
            got = box["second"]
            assert not isinstance(got, Exception), got
            assert got.get("already_running") is True, got
            assert got.get("run_id") and got.get("started_at"), got
    finally:
        first.join(timeout=60)
        d._bg_pool.shutdown(wait=True)
    assert not first.is_alive()
    done = box["first"]
    assert not isinstance(done, Exception), done
    assert done["applied"] is True and done["subjects"], done
    idle = op(d, {"status": True, "partition": part})
    assert idle.get("running") is False, idle
    s.close()


def test_verb_and_cli_twin_are_registered_and_compile_left_legacy():
    """R-D: `memory compile` leaves LEGACY_UNPAIRED; `rmx_memory_compile` is its verb, and its
    `scope` parameter is the parity surface 26.9 uses."""
    v = verbs.VERBS.get("rmx_memory_compile")
    assert v is not None, "no `rmx_memory_compile` verb"
    assert verbs.CLI_MAP.get("rmx_memory_compile") == ("memory", "compile")
    assert ("memory", "compile") not in verbs.LEGACY_UNPAIRED
    assert v.schema["properties"]["scope"].get("enum") == ["memory", "pattern"]
    assert v.defaults.get("scope") == "memory"
    assert v.defaults.get("apply") is False
    code, out = _cli("memory", "compile", "--help")
    assert code == 0 and "--scope" in out, out


# =============================================== AC-0: 19.4 AC-1 (R2) ===

def _marker(memdir: Path) -> None:
    """ADR-0005 `#marker` encoding, written by hand: only `rmx memory organise --apply` (26.5)
    writes it in production."""
    (memdir / ".memory-layout").write_text(json.dumps(
        {"layout": 1, "organised": "2026-11-09T00:00:00-08:00",
         "backup": "/nonexistent/backup.tar.gz"}), encoding="utf-8")


def _memdir(ctx, *, organised: bool) -> Path:
    """The store's memory root, resolved the way 19.4 R2 resolves it."""
    memdir = handoff.default_memory_dir(ctx.root.parent)
    memdir.mkdir(parents=True, exist_ok=True)
    (memdir / "impressions").mkdir(exist_ok=True)
    if organised:
        _marker(memdir)
    (memdir / "old_note.md").write_text(GMD.format(id="old_note", t="project", body="older"))
    (memdir / "impressions" / "imp_one.md").write_text(
        GMD.format(id="imp_one", t="impression", body="one"))
    # A hand index from an earlier save-state: names old_note, one impression.
    (memdir / "MEMORY.md").write_text(
        "- [old_note](old_note.md) — older\n"
        "- [ch-bsd impressions (1)](impressions/) — pointer\n")
    return memdir


def test_ac1_bridge_regenerates_the_index_in_an_organised_dir(spawn):
    ctx = spawn()
    memdir = _memdir(ctx, organised=True)
    (memdir / "new_note.md").write_text(GMD.format(id="new_note", t="project", body="newest"))
    _ok("ingest-gmd", "--as-memory", str(memdir))
    idx = (memdir / "MEMORY.md").read_text()          # no sleep, no retry
    assert "](new_note.md)" in idx, idx
    assert "](old_note.md)" in idx, idx
    assert memory_index.check(memdir), "MEMORY.md is not what the index writer renders"


def test_ac1_the_sessionstart_detached_bridge_regenerates_the_index(spawn):
    ctx = spawn()
    memdir = _memdir(ctx, organised=True)
    (memdir / "new_note.md").write_text(GMD.format(id="new_note", t="project", body="newest"))
    _ok("ingest-gmd", "--as-memory", "--detach", str(memdir))     # the SessionStart hook argv
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        r = dm.call(ctx.root, "ingest_gmd_status", {}, timeout=10, retries=0)
        jobs = (r.get("result") or {}).get("jobs") or []
        if jobs and all(j.get("status") in ("done", "error") for j in jobs):
            break
        time.sleep(0.1)
    else:
        pytest.fail("the detached bridge job never finished")
    assert all(j.get("status") == "done" for j in jobs), jobs
    idx = (memdir / "MEMORY.md").read_text()
    assert "](new_note.md)" in idx, idx


def test_ac1_a_subdirectory_target_regenerates_the_memory_roots_index(spawn):
    """R2: the memdir is the STORE's memory root, never the bridge's target path."""
    ctx = spawn()
    memdir = _memdir(ctx, organised=True)
    (memdir / "impressions" / "imp_two.md").write_text(
        GMD.format(id="imp_two", t="impression", body="two"))
    _ok("ingest-gmd", "--as-memory", str(memdir / "impressions"))
    idx = (memdir / "MEMORY.md").read_text()
    assert "impressions (2)" in idx, idx
    assert not (memdir / "impressions" / "MEMORY.md").exists(), "an index was written in the target"


def test_ac1_twin_an_unorganised_dir_keeps_its_index_and_sidecar_byte_identical(spawn):
    """r2 s2 marker-OFF twin. GREEN at HEAD by design (HEAD's bridge writes no index); it is
    the guard that fails an UNGATED R2."""
    ctx = spawn()
    memdir = _memdir(ctx, organised=False)
    before = (memdir / "MEMORY.md").read_bytes()
    (memdir / "new_note.md").write_text(GMD.format(id="new_note", t="project", body="newest"))
    _ok("ingest-gmd", "--as-memory", str(memdir))
    assert (memdir / "MEMORY.md").read_bytes() == before
    assert not (memdir / memory_index.HOOKS_SIDECAR).exists()


# ================================ AC-0: 19.4 AC-6, marker-OFF twin (R3) ===

def test_ac6_twin_compile_leaves_an_unorganised_index_byte_identical(spawn):
    """r3 m3. The marker-ON leg of AC-6 waits for 26.7 (R3 needs its subject render). GREEN
    at HEAD by design (HEAD's compile writes no index); it fails an UNGATED R3. Driven through
    the verb as well as the CLI so the new op path is the one exercised."""
    ctx = spawn(_seed_scopes)
    memdir = _memdir(ctx, organised=False)
    (memdir / memory_index.HOOKS_SIDECAR).write_text('{"old_note.md": "older"}')
    idx, side = (memdir / "MEMORY.md").read_bytes(), (memdir / memory_index.HOOKS_SIDECAR).read_bytes()
    _ok("memory", "compile", "--apply", *P)
    _compile_verb(ctx, apply=True)
    assert (memdir / "MEMORY.md").read_bytes() == idx
    assert (memdir / memory_index.HOOKS_SIDECAR).read_bytes() == side


# ============================================ AC-D (R-C): the status line ===

STATUS_LINE = "memory-compile: behind code"
STATUS_FIX = "rmx memory compile --apply"


def _hash_from_copy(tmp: Path, *, edit: tuple, monkeypatch) -> str:
    """`derive_code_hash("memory-compile")` as a DIFFERENT checkout would have stamped it: the
    deriving modules are copied and `edit` ones are changed (`_DERIVE_SRC_DIR`, the seam that
    exists for this). Editing ingest.py/store.py but NOT consolidate.py is a release that did
    not touch the compile code."""
    import refmatrix.store as store_mod
    src = Path(store_mod.__file__).resolve().parent
    d = tmp / "src"
    d.mkdir(parents=True, exist_ok=True)
    for name in ("consolidate.py", "ingest.py", "ingest_gmd.py", "store.py"):
        body = (src / name).read_bytes()
        if name in edit:
            body += b"\n# a later edit\n"
        (d / name).write_bytes(body)
    store_mod._DERIVE_CODE_HASH_CACHE.clear()
    monkeypatch.setattr(store_mod, "_DERIVE_SRC_DIR", d)
    try:
        return store_mod.derive_code_hash("memory-compile")
    finally:
        monkeypatch.setattr(store_mod, "_DERIVE_SRC_DIR", None)
        store_mod._DERIVE_CODE_HASH_CACHE.clear()


def _compiled_subject(s: Store, part: str, *, stamp: "dict | None") -> None:
    with s.with_partition(part):
        s.upsert_subject("daemon_ops", metadata={
            "compiled_by": "memory-compile", "compiled_scope": "memory", "compiled_at": 1.0})
        if stamp is not None:
            s.stamp_derive("memory-compile", **stamp)


def _status(ctx) -> str:
    return _ok("daemon", "status")


def test_acd_consolidate_changed_since_the_compile_prints_the_line(spawn, tmp_path, monkeypatch):
    h = _hash_from_copy(tmp_path, edit=("consolidate.py",), monkeypatch=monkeypatch)
    ctx = spawn(pre=lambda s, p: _compiled_subject(s, p, stamp={"code_hash": h}))
    out = _status(ctx)
    assert STATUS_LINE in out and STATUS_FIX in out, out
    assert f"derive[{ctx.part}]" not in out, f"the partition verdict moved:\n{out}"


def test_acd_a_version_bump_with_consolidate_unchanged_prints_nothing(spawn, tmp_path,
                                                                       monkeypatch):
    h = _hash_from_copy(tmp_path, edit=("ingest.py", "ingest_gmd.py", "store.py"),
                        monkeypatch=monkeypatch)
    ctx = spawn(pre=lambda s, p: _compiled_subject(
        s, p, stamp={"code_hash": h, "version": "0.0.1"}))
    out = _status(ctx)
    assert "memory-compile" not in out, out
    assert f"derive[{ctx.part}]" not in out, f"the partition verdict moved:\n{out}"


def test_acd_compiled_subjects_with_no_stamp_print_the_line(spawn):
    """The 2026-07-31 case: subjects compiled before any stamp existed."""
    ctx = spawn(pre=lambda s, p: _compiled_subject(s, p, stamp=None))
    out = _status(ctx)
    assert STATUS_LINE in out and STATUS_FIX in out, out


def test_acd_no_compiled_subjects_and_no_stamp_print_nothing(spawn):
    ctx = spawn(_seed_scopes)
    out = _status(ctx)
    assert "memory-compile" not in out, out


def test_acd_a_real_apply_stamps_the_pass_and_keeps_the_verdict(spawn):
    """The wiring test: the REAL compile stamps `memory-compile` with its per-pass hash, so the
    status line stays quiet and the partition verdict does not move. Fails the 'stamp call
    skipped' mutation (task-26.6 #test-strategy)."""
    import refmatrix.store as store_mod
    ctx = spawn(_seed_scopes)
    _ok("memory", "compile", "--apply", *P)
    out = _status(ctx)
    assert "memory-compile" not in out, out
    assert f"derive[{ctx.part}]" not in out, out
    dm.stop_daemon(ctx.root)
    s = Store(ctx.root)
    try:
        rows = s._read().execute(
            "SELECT p.name, d.code_hash FROM derive_stamps d "
            "JOIN partitions p ON p.id = d.partition_id WHERE d.pass_name = 'memory-compile'"
        ).fetchall()
    finally:
        s.close()
    store_mod._DERIVE_CODE_HASH_CACHE.clear()
    assert [(r[0], r[1]) for r in rows] == [
        (ctx.part, store_mod.derive_code_hash("memory-compile"))], rows


# ---- folded from test_bug197_unknown_compile_scope.py: bug-197: an unknown `compiled_scope` must be ONE scope's record, never the 

if importlib.util.find_spec("lance") is None:
    pytest.skip("lance not installed", allow_module_level=True)

UNKNOWN = "future_scope"
UNKNOWN_LINE = f"scope {UNKNOWN}: unknown to this rmx"


def _known_subject(s: Store, part: str) -> None:
    """A memory-scope compiled subject with NO stamp: the memory scope's own
    `needs_compile` is True, so the test can see whether the unknown row moved it."""
    with s.with_partition(part):
        s.upsert_subject("daemon_ops", metadata={
            "compiled_by": "memory-compile", "compiled_scope": "memory",
            "compiled_at": 1.0})
        s.flush_fragments()


def _unknown_subjects(s: Store, part: str, n: int = 2) -> None:
    with s.with_partition(part):
        for i in range(n):
            s.upsert_subject(f"future_{i}", metadata={
                "compiled_by": "memory-compile", "compiled_scope": UNKNOWN,
                "compiled_at": 2.0})
        s.flush_fragments()


@pytest.fixture
def store():
    base = Path(tempfile.mkdtemp(prefix="b197-"))
    root = base / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    part = discovery.store_name(root)
    T._seed_scopes(s, part)
    try:
        yield s, part
    finally:
        s.close()
        shutil.rmtree(base, ignore_errors=True)


# ------------------------------------------------------------- the store ---

def test_derive_status_never_raises_on_an_unknown_compile_scope(store):
    s, part = store
    _unknown_subjects(s, part)
    with s.with_partition(part):
        st = s.derive_status()      # HEAD: ValueError("... unknown compiled_scope ...")
    scopes = st["memory_compile"]["scopes"]
    assert UNKNOWN in scopes, sorted(scopes)
    rec = scopes[UNKNOWN]
    assert rec.get("unknown") is True, rec
    assert rec.get("needs_compile") is True, rec


def test_the_known_scopes_are_still_reported_beside_the_unknown_one(store):
    s, part = store
    _unknown_subjects(s, part)
    with s.with_partition(part):
        scopes = s.derive_status()["memory_compile"]["scopes"]
    for sc in ("memory", "pattern"):
        assert sc in scopes, sorted(scopes)
        assert not scopes[sc].get("unknown"), (sc, scopes[sc])


def test_an_unknown_scope_moves_no_other_verdict_field(store):
    """Every field outside the unknown record is what it was before the row
    landed: the partition verdict, the top-level (memory-scope) compile fields,
    and each known scope's record."""
    s, part = store
    _known_subject(s, part)
    with s.with_partition(part):
        before = s.derive_status()
    _unknown_subjects(s, part)
    with s.with_partition(part):
        after = s.derive_status()

    def _verdict(st):
        return {k: v for k, v in st.items() if k != "memory_compile"}

    assert json.dumps(_verdict(after), sort_keys=True, default=str) == \
        json.dumps(_verdict(before), sort_keys=True, default=str)
    mc_b, mc_a = before["memory_compile"], after["memory_compile"]
    top_b = {k: v for k, v in mc_b.items() if k != "scopes"}
    top_a = {k: v for k, v in mc_a.items() if k != "scopes"}
    assert top_a == top_b, (top_b, top_a)
    assert top_a["needs_compile"] is True and top_a["compiled_subjects"] == 1, top_a
    for sc, rec in mc_b["scopes"].items():
        assert mc_a["scopes"][sc] == rec, (sc, rec, mc_a["scopes"][sc])


# ----------------------------------------------------------- the renderer ---

def test_the_warning_names_the_unknown_scope(store):
    from refmatrix.cli import render_memory_compile_warning

    s, part = store
    _known_subject(s, part)
    _unknown_subjects(s, part)
    with s.with_partition(part):
        st = s.derive_status()
    out = render_memory_compile_warning(st, partition=part)
    assert UNKNOWN_LINE in out, out
    # the known scope's own line still prints beside it
    assert "scope memory:" in out, out


def test_the_warning_renders_a_hand_built_unknown_record():
    """The renderer contract on its own, as the wire carries it: a daemon that
    reports the record prints the line even if no store is involved."""
    from refmatrix.cli import render_memory_compile_warning

    status = {"memory_compile": {
        "needs_compile": False, "scopes": {
            "memory": {"needs_compile": False},
            UNKNOWN: {"unknown": True, "needs_compile": True}}}}
    out = render_memory_compile_warning(status)
    assert UNKNOWN_LINE in out, out
    assert "scope memory" not in out, out


# ------------------------------------------- the daemon surfaces (real) ---

def _pre(s: Store, part: str) -> None:
    _known_subject(s, part)
    _unknown_subjects(s, part)


def test_the_derive_status_op_answers(spawn):  # noqa: F811
    ctx = spawn(T._seed_scopes, pre=_pre)
    r = dm.call(ctx.root, "derive_status", {"all": True}, timeout=30, retries=0)
    assert r.get("ok"), r
    parts = r["result"]["partitions"]
    rec = parts[ctx.part]["memory_compile"]["scopes"][UNKNOWN]
    assert rec.get("unknown") is True and rec.get("needs_compile") is True, rec


def test_ping_health_keeps_the_derive_verdict(spawn):  # noqa: F811
    ctx = spawn(T._seed_scopes, pre=_pre)
    r = dm.call(ctx.root, "stats", {"include_health": True}, timeout=60, retries=0)
    assert r.get("ok"), r
    h = r["result"]["health"]
    assert "derive_error" not in h, h.get("derive_error")
    assert "derive" in h, sorted(h)


def test_daemon_status_prints_the_unknown_line_and_a_known_verdict(spawn):  # noqa: F811
    ctx = spawn(T._seed_scopes, pre=_pre)
    out = T._ok("daemon", "status")
    assert "derive: unknown" not in out, out
    assert UNKNOWN_LINE in out, out


def test_rmx_derive_status_answers(spawn):  # noqa: F811
    ctx = spawn(T._seed_scopes, pre=_pre)
    out = T._ok("derive", "status", "--json")
    assert "unknown compiled_scope" not in out, out
    assert UNKNOWN in out, out


def test_daemon_status_prints_a_derive_status_error_reply(spawn, monkeypatch):  # noqa: F811
    """GREEN-review gap (2026-11-10): when the `derive_status` op ANSWERS with
    ok:false, `rmx daemon status` says so by name. Before bug-197's fix that
    reply fell through to an empty result and the screen printed nothing about
    derive at all. Real daemon for every other call; only the derive_status
    reply is replaced, in this process. The message carries `[x]` so a
    renderer that drops rich escaping eats it and fails here too."""
    ctx = spawn(T._seed_scopes)
    real_call = dm.call
    asked = []

    def _call(root, op, args=None, *a, **kw):
        if op == "derive_status":
            asked.append(op)
            return {"ok": False, "error": "CANARY-derive-boom [x]"}
        return real_call(root, op, args, *a, **kw)
    monkeypatch.setattr(dm, "call", _call)
    out = T._ok("daemon", "status")
    assert asked, f"daemon status never asked derive_status:\n{out}"
    assert "derive: error" in out, out
    assert "CANARY-derive-boom [x]" in out, out
    assert "[UNVERIFIED]" in out, out


# ---- folded from test_bug200_brief_compile_real_daemon.py: bug-200 m-2: `rmx memory brief --compile --scope pattern`, end to end, no fakes. 

def _brief(*argv: str) -> dict:
    code, out = _cli("memory", "brief", *argv, "--json")
    assert code == 0, f"`rmx memory brief {' '.join(argv)} --json` exited {code}:\n{out}"
    try:
        return json.loads(out)
    except ValueError as exc:
        raise AssertionError(f"--json printed no JSON document ({exc}):\n{out}") from None


def _labels(res: dict, cls: str) -> set:
    return {b["label"] for b in res.get("briefs") or [] if b.get("class") == cls}


def test_cli_brief_compile_scope_pattern_plans_and_briefs_the_pattern_corpus(spawn):
    spawn(_seed_brief_corpus_memory_compile_remedy_r1)
    res = _brief("--compile", "--scope", "pattern")
    stats = res.get("stats") or {}
    assert stats.get("scope") == "pattern", stats
    assert stats.get("memories") == 4, f"the pattern corpus is the 4 impressions: {stats}"
    assert _labels(res, "orphan-concept") == {"imp_only"}, res.get("briefs")
    # The plan-derived classes RAN (a --compile brief), on the same corpus: none of them may
    # name a row outside the pattern corpus.
    ran = stats.get("classes_run") or []
    assert "singleton" in ran and "corroborated" in ran, stats
    names = res.get("names") or {}
    seen = {names.get(str(e)) or names.get(e) for b in res.get("briefs") or []
            for e in b.get("evidence") or []}
    assert seen and all(n and n.startswith("obs_i") for n in seen), (
        f"every brief's evidence is a pattern-corpus row: {sorted(map(str, seen))}")


def test_cli_brief_compile_default_scope_is_the_memory_corpus(spawn):
    """Control in the same shape: without `--scope` the plan and the briefs are the memory
    corpus, so the pattern test above cannot pass on a scope-blind path."""
    spawn(_seed_brief_corpus_memory_compile_remedy_r1)
    res = _brief("--compile")
    stats = res.get("stats") or {}
    assert stats.get("scope") == "memory", stats
    assert stats.get("memories") == 5, stats
    assert _labels(res, "orphan-concept") == {"mem_only"}, res.get("briefs")


# ---- folded from test_memory_compile_remedy_r1.py: Task 26.6 r1 remedy (ch-bsd 26.6 r1, 2026-11-10) — RED for `#remedy-r1` items 1-5 and 7. 

PATTERN_PASS = "memory-compile:pattern"


def _tmp_store():
    """A seeded throwaway store under a SHORT mkdtemp root, no daemon. Returns (base, root,
    part, store) with the store OPEN; the caller closes it."""
    base = Path(tempfile.mkdtemp(prefix="r266r-"))
    root = base / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    return base, root, discovery.store_name(root), s


def _unstamped_memory_subject(s: Store, part: str) -> None:
    """The 2026-07-31 shape: a compiled memory-scope subject, no stamp."""
    with s.with_partition(part):
        s.upsert_subject("old junk", metadata={
            "compiled_by": "memory-compile", "compiled_scope": "memory", "compiled_at": 1.0})
        s.flush_fragments()


def _unstamped_pattern_subject(s: Store, part: str) -> None:
    with s.with_partition(part):
        s.upsert_subject("pattern old junk", metadata={
            "compiled_by": "memory-compile", "compiled_scope": "pattern", "compiled_at": 1.0})
        s.flush_fragments()


def _stamped_passes(root: Path) -> set:
    s = Store(root)
    try:
        return {r[0] for r in s._read().execute(
            "SELECT pass_name FROM derive_stamps").fetchall()}
    finally:
        s.close()


# =========================================== #rm-stamp-per-scope (r1 #s-1) ===

def test_stamp_per_scope_the_pattern_pass_is_registered_and_kept_out_of_the_verdict():
    """`memory-compile:pattern` hashes consolidate.py, is reported on its own line, and is
    never an EXPECTED pass (a store that never compiled patterns is not missing a derive)."""
    assert store_mod._DERIVE_PASS_MODULES.get(PATTERN_PASS) == ("consolidate.py",), \
        sorted(store_mod._DERIVE_PASS_MODULES)
    assert PATTERN_PASS in store_mod._DERIVE_VERDICT_EXCLUDED
    assert store_mod.MEMORY_COMPILE_PASS in store_mod._DERIVE_VERDICT_EXCLUDED
    for kind, passes in store_mod._DERIVE_EXPECTED_PASSES.items():
        assert PATTERN_PASS not in passes, (kind, passes)
        assert store_mod.MEMORY_COMPILE_PASS not in passes, (kind, passes)


def test_stamp_per_scope_a_pattern_apply_leaves_the_memory_scope_needing_compile():
    """THE audit probe (#s-1): an unstamped memory-scope subject, then a pattern-only apply.
    At HEAD the one shared stamp clears `needs_compile` while the memory subjects stay
    un-recompiled."""
    base, root, part, s = _tmp_store()
    try:
        _seed_scopes(s, part)
        _unstamped_memory_subject(s, part)
        with s.with_partition(part):
            consolidate.run_compile(s, scope="pattern", dry_run=False, **VP)
            mc = s.derive_status()["memory_compile"]
    finally:
        s.close()
    scopes = mc.get("scopes")
    assert isinstance(scopes, dict) and set(scopes) == {"memory", "pattern"}, mc
    for name, st in scopes.items():
        for key in ("stamped", "behind_code", "compiled_subjects", "needs_compile"):
            assert key in st, (name, key, st)
    mem, pat = scopes["memory"], scopes["pattern"]
    assert mem["stamped"] is False, mem
    assert mem["compiled_subjects"] == 1, mem
    assert mem["needs_compile"] is True, (
        f"a pattern apply cleared the memory scope's warning: {mc}")
    assert pat["stamped"] is True and pat["needs_compile"] is False, pat
    assert pat["compiled_subjects"] >= 2, pat          # pattern_daemon_ops + pattern_store_lock
    passes = _stamped_passes(root)
    assert PATTERN_PASS in passes, passes
    assert store_mod.MEMORY_COMPILE_PASS not in passes, (
        f"a pattern apply stamped the MEMORY pass: {passes}")
    shutil.rmtree(base, ignore_errors=True)


def test_stamp_per_scope_a_memory_apply_stamps_only_the_memory_pass():
    """The reverse: a memory apply never stamps (so never clears) the pattern scope."""
    base, root, part, s = _tmp_store()
    try:
        _seed_scopes(s, part)
        _unstamped_pattern_subject(s, part)
        with s.with_partition(part):
            consolidate.run_compile(s, scope="memory", dry_run=False, **VP)
            mc = s.derive_status()["memory_compile"]
    finally:
        s.close()
    scopes = mc.get("scopes") or {}
    assert scopes.get("memory", {}).get("needs_compile") is False, mc
    assert scopes.get("pattern", {}).get("stamped") is False, mc
    assert scopes.get("pattern", {}).get("compiled_subjects") == 1, mc
    assert scopes.get("pattern", {}).get("needs_compile") is True, mc
    passes = _stamped_passes(root)
    assert store_mod.MEMORY_COMPILE_PASS in passes and PATTERN_PASS not in passes, passes
    shutil.rmtree(base, ignore_errors=True)


def _status_lines(out: str) -> list:
    return [ln for ln in out.splitlines() if STATUS_LINE in ln]


def test_stamp_per_scope_daemon_status_still_prints_the_memory_line_after_a_pattern_apply(
        spawn):
    """AC (#rm-stamp-per-scope): through the CLI a user runs — `memory compile --apply --scope
    pattern`, then `rmx daemon status` still says the memory scope is behind."""
    ctx = spawn(_seed_scopes, pre=_unstamped_memory_subject)
    assert _status_lines(_ok("daemon", "status")), "control: the unstamped subject must warn"
    _ok("memory", "compile", "--apply", "--scope", "pattern", *P)
    lines = _status_lines(_ok("daemon", "status"))
    mem = [ln for ln in lines if "--scope pattern" not in ln]
    assert mem, f"the memory-scope line vanished after a PATTERN apply: {lines}"
    assert STATUS_FIX in mem[0], mem
    assert not [ln for ln in lines if "--scope pattern" in ln], (
        f"the freshly stamped pattern scope still warns: {lines}")


def test_stamp_per_scope_a_stale_pattern_scope_prints_its_own_line(spawn):
    """One line PER stale scope, each naming its own remedy."""
    ctx = spawn(_seed_scopes, pre=_unstamped_pattern_subject)
    _ok("memory", "compile", "--apply", *P)                     # memory scope stamped
    lines = _status_lines(_ok("daemon", "status"))
    pat = [ln for ln in lines if "rmx memory compile --apply --scope pattern" in ln]
    assert len(pat) == 1, f"no pattern-scope line naming `--scope pattern`: {lines}"
    assert len(lines) == 1, f"the stamped memory scope printed too: {lines}"


# ============================================== #rm-twin-tests (r1 #s-2) ===
# GREEN at HEAD by design; each kills one mutation (twin deleted / error swallowed / skip
# silent). See the module docstring.

def _rows_named(root: Path, *names: str) -> set:
    s = Store(root)
    try:
        ph = ",".join("?" * len(names))
        return {r[0] for r in s._read().execute(
            f"SELECT name FROM entities WHERE kind='memory' AND name IN ({ph})",
            list(names)).fetchall()}
    finally:
        s.close()


@pytest.fixture
def downstore(monkeypatch):
    """A throwaway store with NO daemon: `ingest-gmd` takes the in-process twin
    (`_ingest_gmd_sync`)."""
    base = Path(tempfile.mkdtemp(prefix="r266t-"))
    root = base / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    s.close()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    ctx = SimpleNamespace(base=base, root=root)
    yield ctx
    memdir = handoff.default_memory_dir(root.parent)
    shutil.rmtree(memdir, ignore_errors=True)
    shutil.rmtree(base, ignore_errors=True)


def test_twin_daemon_down_bridge_regenerates_the_index_in_an_organised_dir(downstore):
    ctx = downstore
    assert not dm.ping(ctx.root, retries=0), "control: no daemon may serve this store"
    memdir = _memdir(ctx, organised=True)
    (memdir / "new_note.md").write_text(GMD.format(id="new_note", t="project", body="newest"))
    code, out = _cli("ingest-gmd", "--as-memory", str(memdir))
    assert code == 0, out
    idx = (memdir / "MEMORY.md").read_text()
    assert "](new_note.md)" in idx, f"the daemon-down twin wrote no index:\n{idx}\n---\n{out}"
    assert "](old_note.md)" in idx, idx
    assert "MEMORY.md regenerated in" in out, out


def _break_marker(memdir: Path) -> None:
    (memdir / ".memory-layout").write_text("{not json", encoding="utf-8")


def _assert_not_regenerated_but_saved(code: int, out: str, memdir: Path, before: bytes) -> None:
    assert code == 0, f"an unreadable marker failed an ingest whose rows are saved:\n{out}"
    assert "MEMORY.md NOT regenerated" in out, out
    assert "the memories are SAVED" in out, out
    assert (memdir / "MEMORY.md").read_bytes() == before, "an unreadable marker read as organised"


def test_twin_daemon_down_unreadable_marker_says_not_regenerated_and_saves(downstore):
    ctx = downstore
    memdir = _memdir(ctx, organised=True)
    _break_marker(memdir)
    before = (memdir / "MEMORY.md").read_bytes()
    (memdir / "third.md").write_text(GMD.format(id="third", t="project", body="3"))
    code, out = _cli("ingest-gmd", "--as-memory", str(memdir))
    _assert_not_regenerated_but_saved(code, out, memdir, before)
    assert "third" in _rows_named(ctx.root, "third"), "the memory was not saved"


def test_twin_daemon_up_unreadable_marker_says_not_regenerated_and_saves(spawn):
    ctx = spawn()
    memdir = _memdir(ctx, organised=True)
    _break_marker(memdir)
    before = (memdir / "MEMORY.md").read_bytes()
    (memdir / "third.md").write_text(GMD.format(id="third", t="project", body="3"))
    try:
        code, out = _cli("ingest-gmd", "--as-memory", str(memdir))
        _assert_not_regenerated_but_saved(code, out, memdir, before)
    finally:
        shutil.rmtree(handoff.default_memory_dir(ctx.root.parent), ignore_errors=True)
    dm.stop_daemon(ctx.root)
    assert "third" in _rows_named(ctx.root, "third"), "the memory was not saved"


def test_twin_the_global_store_says_it_skips_the_index(tmp_path, monkeypatch):
    """The global store has no project memory root: the skip is SAID, never silent."""
    home = Path(tempfile.mkdtemp(prefix="r266g-"))
    groot = home / ".refmatrix"
    groot.mkdir()
    s = Store(groot)
    s.init()
    s.close()
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home))
    monkeypatch.setenv("REFMATRIX_ROOT", str(groot))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    src = tmp_path / "gmem"
    src.mkdir()
    (src / "gnote.md").write_text(GMD.format(id="gnote", t="project", body="global"))
    try:
        assert not dm.ping(groot, retries=0), "control: no daemon may serve this store"
        code, out = _cli("ingest-gmd", "--as-memory", str(src))
        assert code == 0, out
        assert "MEMORY.md not regenerated: the global store has no project memory root" in out, \
            out
        assert "gnote" in _rows_named(groot, "gnote")
    finally:
        shutil.rmtree(home, ignore_errors=True)


# =============================================== #rm-one-corpus (r1 #s-3) ===

def _seed_brief_corpus_memory_compile_remedy_r1(s: Store, part: str) -> dict:
    """Talk and disagreement that lives ONLY in rows scope `memory` must not see: impressions
    mention `imp_only` and contradict each other; a `tag: pattern` doc mentions `pat_only`.
    The memory corpus has its own orphan (`mem_only`) and its own contradiction, as controls.
    The two corpora DIFFER in size (5 memory rows, 4 pattern rows) so a brief that ignores its
    scope cannot match the compile's corpus by count alone (GREEN mutation M3 survived when
    both were 4)."""
    with s.with_partition(part):
        mem_c = s.add_concept("mem_only")
        imp_c = s.add_concept("imp_only")
        pat_c = s.add_concept("pat_only")
        ids = {}
        for n in ("note_m1", "note_m2", "note_m3", "note_m4", "note_m5"):
            ids[n] = s.add_memory(n, f"body of {n}", mtype="project")
            s.link("mentions", mem_c, ids[n])
        for n in ("obs_i1", "obs_i2", "obs_i3", "obs_i4"):
            ids[n] = s.add_memory(n, f"body of {n}", mtype="impression")
            s.link("mentions", imp_c, ids[n])
        for n in ("doc_p1", "doc_p2", "doc_p3", "doc_p4"):
            ids[n] = s.add_memory(n, f"body of {n}", mtype="project", tags=["pattern"])
            s.link("mentions", pat_c, ids[n])
        s.link("contradicts", ids["note_m1"], ids["note_m2"])
        s.link("contradicts", ids["obs_i1"], ids["obs_i2"])
        s.link("contradicts", ids["doc_p1"], ids["doc_p2"])
        s.flush_fragments()
    return ids


@pytest.fixture
def briefstore():
    base, root, part, s = _tmp_store()
    ids = _seed_brief_corpus_memory_compile_remedy_r1(s, part)
    yield s, part, ids
    s.close()
    shutil.rmtree(base, ignore_errors=True)


def _labels_memory_compile_remedy_r1(res: dict, cls: str) -> set:
    return {b.label for b in res["briefs"] if b.cls == cls}


def test_one_corpus_brief_detectors_exclude_impressions_and_pattern_docs_by_default(briefstore):
    """At HEAD `contradicted` and `orphan-concept` read `brief._memory_ids`, which still takes
    impressions and `tag: pattern` docs — the corpus scope `memory` compile excludes."""
    s, part, _ids = briefstore
    with s.with_partition(part):
        res = brief.compile_briefs(s, classes=["contradicted", "orphan-concept"])
    orphans = _labels_memory_compile_remedy_r1(res, "orphan-concept")
    assert "mem_only" in orphans, f"control: the memory corpus' own orphan: {orphans}"
    assert "imp_only" not in orphans and "pat_only" not in orphans, orphans
    contra = _labels_memory_compile_remedy_r1(res, "contradicted")
    assert "note_m1 vs note_m2" in contra, f"control: {contra}"
    assert not {c for c in contra if "obs_" in c or "doc_p" in c}, contra
    assert res["stats"]["memories"] == 5, res["stats"]


def test_one_corpus_brief_takes_an_explicit_scope(briefstore):
    """`brief` takes the compile's scope; scope `pattern` is exactly the impressions minus the
    `tag: pattern` docs, as in `consolidate`."""
    s, part, _ids = briefstore
    with s.with_partition(part):
        res = brief.compile_briefs(s, classes=["contradicted", "orphan-concept"],
                                   scope="pattern")
    orphans = _labels_memory_compile_remedy_r1(res, "orphan-concept")
    assert orphans == {"imp_only"}, orphans
    assert _labels_memory_compile_remedy_r1(res, "contradicted") == {"obs_i1 vs obs_i2"}, res["briefs"]
    assert res["stats"]["memories"] == 4, res["stats"]


@pytest.mark.parametrize("scope", ["memory", "pattern"])
def test_one_corpus_brief_and_compile_read_the_same_rows(briefstore, scope):
    """One predicate, two readers: brief's corpus IS the compile's corpus for the same scope
    (brief additionally drops its own `brief/*` rows, which `EXCLUDE_MTYPES` carries).

    Compared by row IDENTITY, not only by count: every orphan-concept brief's evidence must be
    a row of the compile's corpus for that scope, and the corpus must be non-trivially
    evidenced (the fixture's one orphan per corpus)."""
    s, part, _ids = briefstore
    with s.with_partition(part):
        want = {r["id"] for r in consolidate._memory_rows(
            s, exclude_mtypes=brief.EXCLUDE_MTYPES, scope=scope)}
        other = {r["id"] for r in consolidate._memory_rows(
            s, exclude_mtypes=brief.EXCLUDE_MTYPES,
            scope="pattern" if scope == "memory" else "memory")}
        res = brief.compile_briefs(s, classes=["orphan-concept"], scope=scope)
    assert len(want) != len(other), "control: the fixture corpora must differ in size"
    assert res["stats"]["memories"] == len(want), (scope, res["stats"], sorted(want))
    seen = {int(e) for b in res["briefs"] for e in b.evidence}
    assert seen, f"control: scope {scope} must yield an orphan with evidence: {res['briefs']}"
    assert seen <= want, (
        f"scope {scope}: brief evidence outside the compile's corpus: {sorted(seen - want)}")


# ============================================ #rm-status-route (r1 #m-1) ===

class _Dispatcher:
    """The daemon's REAL dispatcher (`Daemon._handle`) behind a REAL unix socket at the
    store's `socket_path`, so the REAL `rmx_memory_compile` verb dials it. `serve_forever`
    cannot run off the main thread (it installs signal handlers), so this accept loop stands
    in for its socket half only; routing — the thing under test — is `_handle`'s own."""

    def __init__(self, d: dm.Daemon, cli_pool, bg_pool):
        self.d, self.cli, self.bg = d, cli_pool, bg_pool
        self.path = dm.socket_path(d.root)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(str(self.path))
        self.sock.listen(16)
        self.sock.settimeout(0.2)
        self.stop = threading.Event()
        self.t = threading.Thread(target=self._loop, daemon=True)
        self.t.start()

    def _loop(self):
        while not self.stop.is_set():
            try:
                c, _ = self.sock.accept()
            except (socket.timeout, TimeoutError):
                continue
            except OSError:
                return
            threading.Thread(target=self.d._handle, args=(c, self.cli, self.bg),
                             daemon=True).start()

    def close(self):
        self.stop.set()
        self.t.join(5)
        self.sock.close()
        self.path.unlink(missing_ok=True)


def test_status_route_answers_while_a_bg_job_holds_the_bg_pool():
    """`memory_compile status=True` must not queue behind bulk work: the bg pool has 12
    workers in production and a reingest or bridge can hold all of them. At HEAD the op is
    not in `CLI_OPS`, so the status call waits for the bg worker and the verb times out."""
    base, root, part, s = _tmp_store()
    d = dm.Daemon(root)
    d.store = s
    d._log = lambda m: None
    cli = ThreadPoolExecutor(max_workers=2, thread_name_prefix="t266-cli")
    bg = ThreadPoolExecutor(max_workers=1, thread_name_prefix="t266-bg")
    d._cli_pool, d._bg_pool = cli, bg
    gate = threading.Event()
    hold = bg.submit(gate.wait, 30)                 # the one bg worker is occupied
    srv = _Dispatcher(d, cli, bg)
    try:
        probe = bg.submit(lambda: None)
        time.sleep(0.3)
        assert not probe.done(), "control: the bg pool must be held"
        assert dm.ping(root), "control: the dispatcher must answer"
        box: dict = {}

        def _status():
            try:
                box["res"] = verbs.memory_compile(root, status=True, partition=part, timeout=3)
            except Exception as e:        # noqa: BLE001 — asserted below
                box["err"] = e

        t = threading.Thread(target=_status, daemon=True)
        t.start()
        t.join(6)
        assert not t.is_alive(), "the status verb hung past its own 3 s bound"
        assert "err" not in box, (
            f"`memory_compile status=True` queued behind the bg pool: {box.get('err')!r}")
        assert box["res"].get("running") is False, box
    finally:
        gate.set()
        hold.result(timeout=10)
        srv.close()
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)
        s.close()
        shutil.rmtree(base, ignore_errors=True)


# ============================================ #rm-subjects-gmd (r1 #m-5) ===

def test_subjects_gmd_the_verb_carries_the_text_the_cli_writes(spawn, tmp_path):
    """MCP callers get the same subjects GMD the CLI writes to `--out`: the verb result
    carries it, the CLI only writes it."""
    ctx = spawn(_seed_scopes)
    dest = tmp_path / "subjects.md"
    _ok("memory", "compile", "--apply", "--out", str(dest), *P)
    written = dest.read_text()
    assert "rel: catalogs -> [[m_ops_a]]" in written, written   # control: a real render
    res = _compile_verb(ctx, apply=True)
    assert "subjects_gmd" in res, f"the verb result carries no subjects GMD: {sorted(res)}"
    assert res["subjects_gmd"] == written
