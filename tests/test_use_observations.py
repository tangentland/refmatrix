"""Task U1 RED: use observations, recorded only (`workflow/plans/task-U1-use-observations.md`).

The held-out arm on the two prompt channels (D3-D7), the cue / path / mode fields (D2, D2b) and
the read-only outcome report `rmx telemetry --use` (D8, D9). The event-schema cases live in
`tests/test_agent_context_usage.py` and `tests/test_agent_context_usage.py` (AC-8), the
ring capture of spawns in `tests/test_stm.py` (AC-7c).

Every hook leg fires the GENERATED UserPromptSubmit command (`/bin/bash -c`, the envelope on
stdin, cwd = the project) against a sandbox store served by a real `rmx daemon start
--no-detach` child; the report runs as the real CLI. Nothing in `src/` is patched. The rate is
the real setting file (`<store>/use-holdout.rate`, D6), written and removed by the test. Each
call gets its own session id unless the AC is about one session, so the per-session hash (D5)
never couples two tests.

Determinism: every hook call and every daemon here runs with `RMX_RERANK=0` (an env value; the
generated command line is unchanged), so a recall's order does not depend on whether a cold
rerank worker beat the hook's 5 s budget. Byte-for-byte comparisons (AC-1, AC-5) compare calls
in FRESH sessions (no ring, no composite).

Contracts this file fixes that the spec leaves open are listed as traps in
`workflow/review-output/task-U1-red-notes.md`; the main ones:
- `arm` is `delivered` / `held-out`, `policy` is `holdout-v1@<rate:g>`; the `retrieved` rows of
  a hook call keep `fixed` / `fixed-v0` (D3's "every other row keeps fixed").
- `mode` is a dict over exactly the seven buckets of D2b, `mode_n` an int.
- The direct selection function (risk 2's "in addition") is
  `refmatrix.use_observations.held_out(root, session, key, rate) -> bool`, `key` the
  `(name, kind, scope)` triple `delivered_in_session` keys on.
- `rmx telemetry --use --format json` (the command's existing format flag, not a new `--json`)
  prints one object: `rows` (one per delivered / held-out row: `session`, `query_id`,
  `channel`, `name`, `kind`, `arm`, `class`, `reason`, `evidence`), `unparseable`, `log_bytes`,
  `growth_7d_bytes`.
- D7's stderr line names the hold-out (`hold-out` / `held out`, any spelling) and is ONE line.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from tests import instruction_units_support as iu
from tests import task21_1_support as h

CHANNELS = ["scan_prompt", "prompt_recall"]
RATE_FILE = "use-holdout.rate"
BUCKETS = ("read", "search", "edit", "bash", "test", "agent", "other")

# The prompts. Every term is a corpus word or a memory word of the fixture below.
SCAN_PROMPT = "how does wombatize work"
RECALL_PROMPT = "wombatize plan notes"

# 35 terms the store knows (concepts + a doc + a memory that hold them all) and 5 it does not
# (AC-7: 40 gate terms, 5 unknown to the store). Identifier-shaped, so both channels take every
# one as a candidate; none is a stopword.
KNOWN_TERMS = tuple(f"zqk_{w}_{i:02d}" for i, w in enumerate(
    ("amber", "basil", "cedar", "delta", "ember", "fjord", "garnet", "hazel", "indigo", "jasper",
     "kelp", "lotus", "maple", "nectar", "onyx", "pecan", "quartz", "russet", "sable", "topaz",
     "umber", "vanilla", "willow", "xenon", "yarrow", "zinnia", "acorn", "birch", "clover",
     "dune", "elm", "fern", "grove", "heath", "iris")))
UNKNOWN_TERMS = tuple(f"zqx_ghost_{i}" for i in range(5))
CUE_PROMPT = " ".join(KNOWN_TERMS[:20] + UNKNOWN_TERMS + KNOWN_TERMS[20:])
# Lead ruling T3 (a): on scan_prompt the 40 identifiers above fill the budget with the first
# named-identifier section, whose cue is (correctly, D2) that section's one concept. So the
# scan_prompt case uses 40 PLAIN words (not identifier-shaped: no `_`, digit, capital or dot),
# 35 known to the store through one doc the content leg renders, 5 unknown. Every word has a
# letter outside a-f, so none can occur inside a hex id or sha.
KNOWN_WORDS = ("quorvant", "belmixor", "trunwhal", "plosvik", "gorniquet", "wexalump",
               "brintoss", "mulvarq", "snorvelt", "kilpathy", "drovenx", "yarbolt",
               "fenwosk", "glumtrix", "horvanel", "jistrow", "lomquiver", "norbitz",
               "pexwold", "quintrel", "rumbosk", "sporlix", "torvemp", "ulgrath",
               "vintrosk", "wombrel", "xylothar", "yovrank", "zulpher", "blorvic",
               "crumwex", "dristol", "frozmik", "grevulk", "hulnorp")
UNKNOWN_WORDS = ("skorvanth", "plimzorq", "trovulix", "wrenquoth", "zympolt")
CUE_WORDS_PROMPT = " ".join(KNOWN_WORDS[:20] + UNKNOWN_WORDS + KNOWN_WORDS[20:])
CUE_CASE = {"scan_prompt": (CUE_WORDS_PROMPT, KNOWN_WORDS, UNKNOWN_WORDS),
            "prompt_recall": (CUE_PROMPT, KNOWN_TERMS, UNKNOWN_TERMS)}

# The memories. Name prefix = mtype (the spec names them by prefix, D4 by type: both agree here).
# The two kinds of note are worded alike, so the recall's top 12 mixes them (r1: notes worded
# apart ranked every `project_` note above every `feedback_` one).
N_PROJECT_NOTES = 8
N_FEEDBACK_TIPS = 8
MEMORIES = {
    "project_wombat_plan": ("project", "The wombatize plan notes: ship the wombatize step soon."),
    "feedback_wombat_rule": ("feedback", "The wombatize plan notes: run them past review."),
    "guardrail_wombat_gate": ("guardrail",
                              "The wombatize plan notes guardrail: never wombatize without them."),
    "project_cue_bank": ("project", "Cue bank: " + " ".join(KNOWN_TERMS)),
    # L291 (5) G5: a memory whose type is unknown could be a rule, so it is never withheld.
    "untyped_wombat_note": ("", "The wombatize plan notes untyped: no type was ever given."),
}
for _i in range(N_PROJECT_NOTES):
    MEMORIES[f"project_wombat_note_{_i:02d}"] = (
        "project", f"Wombatize plan notes {_i}: kept for the record.")
for _i in range(N_FEEDBACK_TIPS):
    MEMORIES[f"feedback_wombat_tip_{_i:02d}"] = (
        "feedback", f"Wombatize plan notes {_i}: kept as feedback.")

MTYPE_OF_PREFIX = {"project_": "project", "feedback_": "feedback", "guardrail_": "guardrail",
                   "untyped_": ""}

h.mark_token(SCAN_PROMPT, RECALL_PROMPT, CUE_PROMPT,
             CUE_WORDS_PROMPT)                                  # live-log guard (bug-134)


# ---- the eligibility rule the tests apply (D4) ------------------------------------------------

def _mtype(name: str) -> "str | None":
    for pfx, t in MTYPE_OF_PREFIX.items():
        if name.startswith(pfx):
            return t
    return None


def eligible(name: str, kind: str, path: "str | None" = None) -> bool:
    """D4: doc, code, subject and memory may be withheld; never a feedback or guardrail memory,
    a term concept, a session card. L291 (1): a concept WITH a path (a file's section anchor)
    goes with its file, so it is withheld when its file is; only a path-less (term) concept is
    never withheld."""
    if kind in ("doc", "code", "subject"):
        return True
    if kind == "concept":
        return bool(path)
    if kind == "memory":
        t = _mtype(name)
        assert t is not None, f"fixture: memory {name!r} is not one of this file's memories"
        return bool(t) and t not in ("feedback", "guardrail")
    return False


# ---- the fixture store ------------------------------------------------------------------------

def _corpus(proj: Path) -> Path:
    c = proj / "corpus"
    c.mkdir()
    (c / "wombat_guide.md").write_text(
        "# Wombatize guide\n\nwombatize: how the wombatize step turns burrows into maps.\n"
        "Run wombatize after the survey.\n", encoding="utf-8")
    (c / "wombat_mod.py").write_text(
        '"""wombatize module: the wombatize step."""\n\n\ndef wombatize_step(x):\n'
        "    # wombatize one burrow\n    return x\n", encoding="utf-8")
    (c / "cue_bank.md").write_text(
        "# Cue bank\n\n" + "\n".join(f"- {t} is a cue term." for t in KNOWN_TERMS) + "\n",
        encoding="utf-8")
    (c / "cue_words.md").write_text(
        "# Word list\n\n" + " ".join(KNOWN_WORDS) + "\n", encoding="utf-8")
    return c


def _build_store(*, memories: dict, corpus) -> Path:
    """A sandbox store: `corpus(proj)` ingested by the real CLI, `memories` added in the
    project's memory partition and embedded by the real `rmx embed`, the cue terms as concepts.
    No daemon yet."""
    import rmx_sandbox
    from refmatrix.store import Store
    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    s = Store(root)
    s.init()
    s.close()
    proj = root.parent
    r = h.run_rmx(["ingest", str(corpus(proj))], root=root, timeout=600)
    assert r.returncode == 0, f"fixture: ingest failed: {r.stderr[-1500:]}"
    s = Store(root)
    try:
        for t in KNOWN_TERMS + KNOWN_WORDS:
            s.add_concept(t)
        for name, (mtype, body) in memories.items():
            s.add_memory(name, body, mtype=mtype)
        s.flush_fragments()
    finally:
        s.close()
    if memories:
        r = h.run_rmx(["embed", "--kinds", "memory"], root=root, timeout=900)
        assert r.returncode == 0, f"fixture: embed failed: {r.stderr[-1500:]}"
    return root


def _concept_ids(root: Path, terms) -> "set[int]":
    """Every concept entity id whose name is one of `terms` or a variant of one (read on a
    store no daemon holds)."""
    from refmatrix.store import Store
    s = Store(root, read_only=True)
    try:
        rows = s._connect().execute(
            "SELECT id, name FROM entities WHERE kind = 'concept'").fetchall()
    finally:
        s.close()

    def norm(x: str) -> str:
        return re.sub(r"[^a-z0-9]", "", x.lower())
    want = {norm(t) for t in terms}
    return {int(i) for i, n in rows if norm(n) in want}


def _wait_recall_delivers(root: Path, *, deadline_s: float = 120.0) -> None:
    """Setup, not an AC: the generated per-prompt recall delivers memories (the daemon's embed
    worker is warm and the snapshot is current). Which memories is each AC's own precheck.
    Fails loudly on the deadline."""
    seen = []
    deadline = time.monotonic() + deadline_s
    while True:
        r = _hook(root, "prompt_recall", RECALL_PROMPT, _sid("warm"))
        got = {p["name"] for p in h.pack_rows(r.stdout)}
        seen.append(sorted(got)[:6])
        if got:
            return
        if time.monotonic() >= deadline:
            raise AssertionError(f"setup: prompt recall never delivered a memory: "
                                 f"{seen[-5:]} {r.stderr[-600:]!r}")
        time.sleep(1.0)


@pytest.fixture(scope="module")
def uo():
    """The hook ACs' store, served by a real daemon for the module."""
    import rmx_sandbox
    from refmatrix import daemon as dm
    root = _build_store(memories=MEMORIES, corpus=_corpus)
    ids = _concept_ids(root, KNOWN_TERMS + KNOWN_WORDS)
    d = h.SandboxDaemon(root, RMX_RERANK="0")
    try:
        d.wait_models_warm()
        res = dm.call(root, "snapshot", {"force": True}, timeout=300)
        assert res.get("ok"), res
        _wait_recall_delivers(root)
        yield {"root": root, "cue_ids": ids, "daemon": d}
    finally:
        (root / RATE_FILE).unlink(missing_ok=True)
        d.stop()
        rmx_sandbox.remove_tree(root.parent)


@pytest.fixture(autouse=True)
def _live_logs_untouched(monkeypatch):
    for k in h.CLAUDE_ENV:
        monkeypatch.delenv(k, raising=False)
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


# ---- calls ------------------------------------------------------------------------------------

NEEDLE = {"scan_prompt": "scan-prompt", "prompt_recall": "memory recall --stdin-json"}


def _sid(tag: str) -> str:
    s = f"uo-{tag}-{uuid.uuid4().hex[:10]}"
    h.mark_token(s)
    return s


def _cmd(root: Path, channel: str, *, keep_stderr: bool = False) -> str:
    cmd = h.generated_cmd(root, "UserPromptSubmit", NEEDLE[channel])
    if keep_stderr:
        # The generated scan-prompt command sends stderr to /dev/null (trap T5: D7's line is
        # then invisible in production); the AC reads it from the same argv with stderr kept.
        cmd = cmd.replace(" 2>/dev/null", "")
    return cmd


def _hook(root: Path, channel: str, prompt: str, session: str, *, keep_stderr=False,
          **extra) -> subprocess.CompletedProcess:
    extra.setdefault("RMX_RERANK", "0")
    env_in = {"session_id": session, "prompt": prompt, "hook_event_name": "UserPromptSubmit",
              "cwd": str(root.parent), "transcript_path": ""}
    return h.run_hook_bytes(_cmd(root, channel, keep_stderr=keep_stderr), root=root,
                            envelope=env_in, timeout=180, **extra)


class Call:
    """One hook call: its stdout bytes, stderr text, exit code, elapsed seconds, and the
    recall-event rows it appended to the project file (all of one query_id)."""

    def __init__(self, root: Path, channel: str, prompt: str, session: str, **kw):
        ev = root / "recall-events.jsonl"
        n0 = h.line_count(ev)
        t0 = time.monotonic()
        r = _hook(root, channel, prompt, session, **kw)
        self.elapsed = time.monotonic() - t0
        self.stdout: bytes = r.stdout
        self.stderr: str = r.stderr.decode("utf-8", "replace")
        self.rc = r.returncode
        self.session = session
        self.channel = channel
        self.rows = [e for e in (h.jsonl(ev)[n0:] if ev.exists() else [])
                     if e.get("session") == session]
        qids = {e.get("query_id") for e in self.rows}
        assert len(qids) <= 1, f"one hook call wrote rows of several query_ids: {qids}"
        self.query_id = next(iter(qids)) if qids else None

    def stage(self, st: str) -> list[dict]:
        return [e for e in self.rows if e.get("stage") == st]

    def keys(self, st: str) -> "set[tuple]":
        return {(e["name"], e["kind"]) for e in self.stage(st)}

    def path_of(self, key: tuple) -> "str | None":
        """The item's `path` on any of the call's rows (None when it has none)."""
        for e in self.rows:
            if (e.get("name"), e.get("kind")) == tuple(key) and e.get("path"):
                return e["path"]
        return None

    def named(self) -> "set[str]":
        """The items the payload NAMES (what a reader of the stdout sees)."""
        if self.channel == "prompt_recall":
            return {p["name"] for p in h.pack_rows(self.stdout)}
        text = self.stdout.decode("utf-8", "replace")
        out = set(re.findall(r"^  (\S+)  \[(?:code|doc|concept|memory)\]", text, re.M))
        out |= set(re.findall(r"^anchor: (\S+)  \[", text, re.M))
        return out


@contextlib.contextmanager
def rate(root: Path, value: "str | None"):
    """The real setting (D6): `<store>/use-holdout.rate` holding `value`; None = no file."""
    p = root / RATE_FILE
    p.unlink(missing_ok=True)
    if value is not None:
        p.write_text(value + "\n", encoding="utf-8")
    try:
        yield p
    finally:
        p.unlink(missing_ok=True)


def _policy(v: float) -> str:
    return f"holdout-v1@{v:g}"


def _is_file_of(path_value, root: Path, basename: str) -> bool:
    if not isinstance(path_value, str) or not path_value:
        return False
    p = Path(path_value)
    if not p.is_absolute():
        p = root.parent / p
    return p.name == basename and p.exists()


CORPUS_FILES = ("wombat_guide.md", "wombat_mod.py", "cue_bank.md", "cue_words.md",
                "kestrel_notes.md", "heron_wade.md",
                "osprey_diary.md")


def _corpus_file(name: str) -> "str | None":
    """The fixture file a doc/code item comes from, by its entity name: ingest names a file
    entity by its path relative to the ingested dir and a sub-entity `<rel>::<qname>` or
    `<rel>#<anchor>`."""
    base = Path(re.split(r"::|#", str(name), maxsplit=1)[0]).name
    return base if base in CORPUS_FILES else None


def _check_new_fields(e: dict, root: Path) -> None:
    """D2 on one delivered / held-out row: `cue` a list of at most 16 int ids, `cue_n` an int,
    `path` present (null only for an item with no file)."""
    for k in ("cue", "cue_n", "path"):
        assert k in e, f"D2: a {e.get('stage')} row has no `{k}` field: {sorted(e)}"
    # bug-348 (L309 (2), L310): every observed row records whether a prompt token named the
    # item (a text-free boolean), so no U1 row is written without it.
    assert isinstance(e.get("cue_named"), bool), (
        f"bug-348: a {e.get('stage')} row has no boolean `cue_named`: {e.get('cue_named')!r}")
    assert isinstance(e["cue"], list) and len(e["cue"]) <= 16, e["cue"]
    assert all(isinstance(x, int) and not isinstance(x, bool) for x in e["cue"]), e["cue"]
    assert isinstance(e["cue_n"], int) and e["cue_n"] >= len(e["cue"]), (e["cue"], e["cue_n"])
    if e["kind"] in ("doc", "code"):
        f = _corpus_file(e["name"]) or Path(str(e["path"] or "")).name
        assert _is_file_of(e["path"], root, f), (
            f"D2: the {e['kind']} row {e['name']!r} carries path {e['path']!r}, not its file")


# Task 24.6 R10 (C7): the scan's relational form S. A row is `#<rank> <id> [<kind>] [@<path>]
# <cells> n=<cells>`; a section's anchor row carries the `an` cell, its same-named memory the
# `bd` cell; every other row is an entry. A prose block is `# memory` / `# doc` / `# code`
# followed by `#<rank> <id>` entry lines.
_S_ROW = re.compile(r"^#(\d+) (\S+) \[(\w+)\](?: @(\S+))?((?: \S+)*) n=(\d+)$")
_S_BLOCK = re.compile(r"^# (memory|doc|code)$")


def _s_rows(chunk: str) -> "list[tuple[str, str, list[str]]]":
    """The S rows of `chunk`: (id, kind, cells)."""
    return [(m.group(2), m.group(3), m.group(5).split())
            for m in map(_S_ROW.match, chunk.splitlines()) if m]


def _s_anchor(chunk: str) -> "tuple[str, str] | None":
    return next(((n, k) for n, k, cells in _s_rows(chunk) if "an" in cells), None)


def _s_entries(chunk: str) -> "set[tuple[str, str]]":
    return {(n, k) for n, k, cells in _s_rows(chunk) if "an" not in cells and "bd" not in cells}


def _emptied_anchor(base: "Call", one: "Call", key: tuple) -> bool:
    """L317: `key` is a scan concept anchor whose base section listed entries, every one of
    them withheld by `one` (so its section goes whole and the anchor is not delivered)."""
    name, kind = key
    if base.channel != "scan_prompt" or kind != "concept":
        return False
    heads = list(re.finditer(rb"^=== context for .* ===$", base.stdout, re.M))
    for i, m in enumerate(heads):
        chunk = base.stdout[m.start():heads[i + 1].start() if i + 1 < len(heads)
                            else len(base.stdout)].decode("utf-8", "replace")
        if _s_anchor(chunk) != (name, "concept"):
            continue
        entries = _s_entries(chunk)
        return bool(entries) and entries <= one.keys("held_out")
    return False


# ---- AC-1 -------------------------------------------------------------------------------------

@pytest.mark.parametrize("channel", CHANNELS)
def test_rate_zero(uo, channel):
    """AC-1: with no rate file the payload equals the base payload byte for byte (the base is
    the call with telemetry off, which D7 never thins, and the call with the file at `0`), no
    `held_out` row is written, and every delivered row carries `cue`, `cue_n`, `path` (where
    the item has one), `arm: delivered`, `policy: holdout-v1@0`. Kills M1."""
    root = uo["root"]
    prompt = SCAN_PROMPT if channel == "scan_prompt" else RECALL_PROMPT
    assert not (root / RATE_FILE).exists()
    none = Call(root, channel, prompt, _sid("r0-none"))
    off = Call(root, channel, prompt, _sid("r0-off"), REFMATRIX_NO_TELEMETRY="1")
    with rate(root, "0"):
        zero = Call(root, channel, prompt, _sid("r0-zero"))
    assert none.stdout and none.stage("delivered"), (
        f"fixture: the {channel} call delivered nothing: {none.stderr[-600:]}")
    assert none.stdout == off.stdout, "AC-1: no rate file thinned the payload"
    assert zero.stdout == off.stdout, "AC-1: a rate file of 0 thinned the payload"
    assert off.rows == [], "fixture: REFMATRIX_NO_TELEMETRY wrote rows"
    for c in (none, zero):
        assert c.stage("held_out") == [], f"AC-1: a held_out row at rate 0: {c.stage('held_out')}"
        for e in c.stage("delivered"):
            assert (e.get("arm"), e.get("policy")) == ("delivered", _policy(0)), (
                f"D3: a delivered {channel} row carries arm/policy "
                f"{(e.get('arm'), e.get('policy'))}, not ('delivered', 'holdout-v1@0')")
            _check_new_fields(e, root)


# ---- AC-2 -------------------------------------------------------------------------------------

@pytest.mark.parametrize("channel", CHANNELS)
def test_holdout_eligibility(uo, channel):
    """AC-2: at rate 1, every item the base call delivers that D4 lets be withheld (doc, code,
    a `project_` memory) is gone from the payload and has ONE `held_out` row with its rank (the
    call's own retrieved rank), cue and path and no offset; a `feedback_` / `guardrail_` memory
    and a term concept are delivered. Kills M2, M3, M4."""
    root = uo["root"]
    prompt = SCAN_PROMPT if channel == "scan_prompt" else RECALL_PROMPT
    base = Call(root, channel, prompt, _sid("el-base"))
    with rate(root, "1"):
        one = Call(root, channel, prompt, _sid("el-one"))
    bk = base.keys("delivered")
    kinds = {k for _n, k in bk}
    if channel == "scan_prompt":
        assert {"doc", "code", "concept"} <= kinds, f"fixture: scan base delivered {sorted(bk)}"
    else:
        names = {n for n, _k in bk}
        assert any(n.startswith("project_") for n in names) and \
            any(n.startswith("feedback_") for n in names), f"fixture: recall base {sorted(names)}"
    ret_rank = {(e["name"], e["kind"]): e["rank"] for e in one.stage("retrieved")}
    held = {}
    for e in one.stage("held_out"):
        held.setdefault((e["name"], e["kind"]), []).append(e)
    dlv = one.keys("delivered")
    for key in sorted(bk):
        name, kind = key
        if eligible(name, kind, base.path_of(key) or one.path_of(key)):
            assert key not in dlv, f"AC-2: eligible {key} still has a delivered span at rate 1"
            assert name not in one.named(), f"AC-2: eligible {key} still named in the payload"
            rows = held.get(key, [])
            assert len(rows) == 1, f"AC-2: eligible {key} has {len(rows)} held_out rows (M4)"
            e = rows[0]
            assert e["offset_bytes"] is None and e["bytes"] is None, e
            assert e["rank"] == ret_rank.get(key), (e["rank"], ret_rank.get(key))
            assert (e["arm"], e["policy"]) == ("held-out", _policy(1)), e
            assert e["v"] == 1, e
            _check_new_fields(e, root)
        else:
            assert key not in held, f"AC-2: ineligible {key} has a held_out row"
            if key not in dlv and _emptied_anchor(base, one, key):
                # L317: a pathless anchor whose every entry was withheld goes with its section,
                # retrieved and not delivered, as rate 0 drops a bundle with nothing to show.
                assert key in one.keys("retrieved"), f"L317: cut anchor {key} not retrieved"
                continue
            assert key in dlv, f"AC-2: ineligible {key} was withheld at rate 1 (M2/M3)"
    stray = set(held) - bk
    assert not stray, f"AC-2: held_out rows for items the base call never delivered: {stray}"


@pytest.mark.parametrize("name,prompt", [
    ("guardrail_wombat_gate", "wombatize guardrail plan notes"),
    ("untyped_wombat_note", "wombatize plan notes untyped type")], ids=["guardrail", "untyped"])
def test_holdout_never_withholds_a_guardrail_memory(uo, name, prompt):
    """D4 (AC-2's sibling exclusion): a `guardrail` memory is a rule's only delivery until I1.h
    and is never withheld; nor is a memory with no type (L291 (5) G5, kills Y14: it could be a
    rule). The base call must deliver it (fixture), the rate-1 call too."""
    root = uo["root"]
    channel = "prompt_recall"
    base = Call(root, channel, prompt, _sid("gr-base"))
    assert (name, "memory") in base.keys("delivered"), (
        f"fixture: {name} was not delivered: {sorted(base.keys('delivered'))}")
    with rate(root, "1"):
        one = Call(root, channel, prompt, _sid("gr-one"))
    assert one.stage("held_out"), "AC-2: nothing was withheld at rate 1"
    assert (name, "memory") in one.keys("delivered"), f"D4: {name} was withheld"
    assert (name, "memory") not in one.keys("held_out")


# ---- AC-3 -------------------------------------------------------------------------------------

def test_holdout_is_sticky_and_proportional(uo):
    """AC-3 through the hook: at rate 0.5 two calls of ONE session withhold the same items and
    never withhold what the first delivered; a second session withholds a different set (kills
    M5: a hash keyed on the call). Then the selection function itself (risk 2, in addition):
    over 400 keys the withheld share is in [0.4, 0.6], sticky, and session-dependent."""
    root = uo["root"]
    a = _sid("st-a")
    with rate(root, "0.5"):
        a1 = Call(root, "prompt_recall", RECALL_PROMPT, a)
        a2 = Call(root, "prompt_recall", RECALL_PROMPT, a)
    h1, h2 = a1.keys("held_out"), a2.keys("held_out")
    # bug-357 (2026-11-29): one second session over the call's few eligible items agrees with
    # the first by chance (0.5^n: 12.5% at n=3), so the leg flaked. Draw up to 12 second
    # sessions and stop at the first that withholds a different set: a session-keyed hash
    # differs within one or two (all 12 agreeing is <= 0.25^12 at n=2), while a hash keyed on
    # the item only agrees every time and still fails the leg.
    seconds = []
    for i in range(12):
        with rate(root, "0.5"):
            seconds.append(Call(root, "prompt_recall", RECALL_PROMPT, _sid(f"st-b{i}"))
                           .keys("held_out"))
        if seconds[-1] != h1:
            break
    hb = seconds[-1]
    assert h1, "AC-3: nothing was withheld at rate 0.5 over the call's eligible items"
    elig1 = {k for k in a1.keys("retrieved") if eligible(*k, a1.path_of(k))}
    assert h1 < elig1, f"AC-3: rate 0.5 withheld every eligible item: {sorted(h1)}"
    assert h1 == h2, f"AC-3: one session withheld different sets: {sorted(h1 ^ h2)}"
    assert not (a1.keys("delivered") & h2), "AC-3: the second call withheld what the first gave"
    assert hb != h1, (f"AC-3: {len(seconds)} second sessions all withheld the same set "
                      "(keyed on the item only?)")
    from refmatrix import use_observations as uob
    keys = [(f"project_item_{i:03d}", "memory", "project") for i in range(400)]
    s1 = [k for k in keys if uob.held_out(root, "sess-one", k, 0.5)]
    s1b = [k for k in keys if uob.held_out(root, "sess-one", k, 0.5)]
    s2 = [k for k in keys if uob.held_out(root, "sess-two", k, 0.5)]
    assert 0.4 <= len(s1) / 400 <= 0.6, len(s1)
    assert s1 == s1b, "AC-3: the choice is not sticky"
    assert set(s1) != set(s2), "AC-3: the choice ignores the session"
    assert not [k for k in keys if uob.held_out(root, "sess-one", k, 0.0)]
    assert len([k for k in keys if uob.held_out(root, "sess-one", k, 1.0)]) == 400


# ---- AC-4 -------------------------------------------------------------------------------------

@pytest.mark.parametrize("channel", CHANNELS)
def test_no_backfill(uo, channel):
    """AC-4: at rate 1 the payload is the base payload minus the withheld items: every item
    delivered at rate 1 was delivered by the base call, delivered + held-out = the base's
    delivered set, and nothing below the base's cut enters. The fixture has items the base
    retrieved and cut (so a backfill has something to pull). Kills M6."""
    root = uo["root"]
    prompt = SCAN_PROMPT if channel == "scan_prompt" else RECALL_PROMPT
    base = Call(root, channel, prompt, _sid("bf-base"))
    with rate(root, "1"):
        one = Call(root, channel, prompt, _sid("bf-one"))
    cut = base.keys("retrieved") - base.keys("delivered")
    assert cut, f"fixture: the base {channel} call cut nothing, so a backfill is invisible"
    held, dlv = one.keys("held_out"), one.keys("delivered")
    assert held, "AC-4: nothing was withheld at rate 1"
    assert dlv <= base.keys("delivered"), (
        f"AC-4: items the base call did not deliver entered the payload: "
        f"{sorted(dlv - base.keys('delivered'))}")
    # L317: an anchor cut with its emptied section is retrieved, neither delivered nor held.
    cut_anchors = {k for k in base.keys("delivered") - dlv - held if _emptied_anchor(base, one, k)}
    assert cut_anchors <= one.keys("retrieved"), sorted(cut_anchors - one.keys("retrieved"))
    assert dlv | held | cut_anchors == base.keys("delivered"), sorted(
        base.keys("delivered") ^ (dlv | held | cut_anchors))
    assert one.named() <= base.named(), sorted(one.named() - base.named())
    assert len(one.stdout) < len(base.stdout), (len(one.stdout), len(base.stdout))


# ---- AC-5 -------------------------------------------------------------------------------------

_HOLD_LINE = re.compile(r"hold[- _]?out|held[- _]?out|holdout", re.I)


@contextlib.contextmanager
def _no_record(root: Path, case: str, scratch: Path):
    """The three states in which a delivery could not be recorded (D7)."""
    ev = root / "recall-events.jsonl"
    if case == "no-telemetry":
        yield {"REFMATRIX_NO_TELEMETRY": "1"}
        return
    if case == "readonly-file":
        assert ev.exists(), "fixture: no event file to make read-only"
        os.chmod(ev, 0o444)
        try:
            yield {}
        finally:
            os.chmod(ev, 0o644)
        return
    # readonly-dir: the event file absent and its directory read-only, so it cannot be created.
    aside = scratch / "recall-events.aside"
    if ev.exists():
        shutil.move(str(ev), str(aside))
    os.chmod(root, 0o555)
    try:
        yield {}
    finally:
        os.chmod(root, 0o755)
        if aside.exists():
            if ev.exists():                    # a writer got through: keep both, in order
                with aside.open("ab") as f:
                    f.write(ev.read_bytes())
                ev.unlink()
            shutil.move(str(aside), str(ev))


@pytest.mark.parametrize("channel", CHANNELS)
@pytest.mark.parametrize("case", ["no-telemetry", "readonly-dir", "readonly-file"])
def test_no_holdout_without_a_record(uo, channel, case, tmp_path):
    """AC-5 / D7: with telemetry off, with the event file's directory read-only (the file
    absent), and with the file itself not appendable, a rate-1 call delivers everything (its
    payload equals the rate-0 call's in the same state), prints exactly ONE stderr line saying
    nothing was held out, and exits as the base call does. Kills M7."""
    root = uo["root"]
    prompt = SCAN_PROMPT if channel == "scan_prompt" else RECALL_PROMPT
    # The rate file is written BEFORE the state is entered: a read-only store dir refuses it.
    with _no_record(root, case, tmp_path) as extra:
        base = Call(root, channel, prompt, _sid("nr-base"), keep_stderr=True, **extra)
    with rate(root, "1"):
        with _no_record(root, case, tmp_path) as extra:
            one = Call(root, channel, prompt, _sid("nr-one"), keep_stderr=True, **extra)
    assert base.stdout, f"fixture: the base call printed nothing ({case}): {base.stderr[-600:]}"
    assert one.stdout == base.stdout, f"AC-5 ({case}): the rate-1 call withheld an item"
    assert one.rc == base.rc, (one.rc, base.rc)
    said = [ln for ln in one.stderr.splitlines() if _HOLD_LINE.search(ln)]
    assert len(said) == 1, (
        f"AC-5 ({case}): expected ONE stderr line saying the hold-out did not run; got "
        f"{said}; stderr tail: {one.stderr[-800:]}")
    assert not [ln for ln in base.stderr.splitlines() if _HOLD_LINE.search(ln)], (
        "AC-5: the rate-0 call spoke of a hold-out")
    if case == "no-telemetry":
        return                     # telemetry off writes no query.log row to carry the count
    # Lead ruling T5 (green-u1 #rulings): the generated scan-prompt command discards stderr, so
    # the skip is ALSO counted on the call's own query.log row (`holdout_skipped`, truthy), and
    # the rate-0 call's row carries none.
    qrows = h.jsonl(root / "query.log")

    def _row(c: Call) -> dict:
        mine = [q for q in qrows if q.get("session") == c.session and
                (q.get("source") == "scan-prompt" or q.get("kind") == "recall")]
        assert len(mine) == 1, f"fixture: {len(mine)} query.log rows for the {channel} call"
        return mine[0]
    assert _row(one).get("holdout_skipped"), (
        f"T5 ({case}): the rate-1 call's query.log row does not count the skipped hold-out: "
        f"{ {k: v for k, v in _row(one).items() if k not in ('body',)} }")
    assert not _row(base).get("holdout_skipped"), _row(base)


# ---- AC-6 -------------------------------------------------------------------------------------

def _pull(root: Path, route: str, session: str):
    """An agent-made call: `rmx context` (CLI) or the MCP recall. Returns (delivered names,
    its event rows)."""
    ev = root / "recall-events.jsonl"
    n0 = h.line_count(ev)
    if route == "cli-context":
        r = h.run_rmx(["context", "wombatize"], root=root, CLAUDECODE="1", RMX_SESSION=session,
                      RMX_RERANK="0")
        assert r.returncode == 0, r.stderr[-800:]
    elif route == "agent-scan":
        # L283 (2), M8's killing case: scan-prompt run by the agent as a CLI (invocation
        # `agent`, not the hook form), with a session, so a hold-out could choose items.
        r = h.run_rmx(["scan-prompt", SCAN_PROMPT], root=root, CLAUDECODE="1",
                      RMX_SESSION=session, RMX_RERANK="0")
        assert r.returncode == 0, r.stderr[-800:]
    elif route == "agent-prompt-recall":
        # The per-prompt recall's CLI form run by the agent: `--stdin-json` makes the channel
        # `prompt_recall` whatever the invocation (R11), so the arm's channel test passes and
        # only its invocation test can keep the call whole.
        r = h.run_rmx(["memory", "recall", "--stdin-json", "--k", "12", "--scope", "both",
                       "--pack", "--timeout", "30"], root=root, CLAUDECODE="1",
                      RMX_RERANK="0", input=json.dumps({
                          "session_id": session, "prompt": RECALL_PROMPT,
                          "hook_event_name": "UserPromptSubmit", "cwd": str(root.parent),
                          "transcript_path": ""}))
        assert r.returncode == 0, r.stderr[-800:]
    elif route == "session-start":
        cmd = h.generated_cmd(root, "SessionStart", "memory recall --session-start")
        r = h.run_hook(cmd, root=root, timeout=180, RMX_RERANK="0", envelope={
            "session_id": session, "source": "startup", "hook_event_name": "SessionStart",
            "cwd": str(root.parent), "transcript_path": ""})
        assert r.returncode == 0, r.stderr[-800:]
    else:
        with h.McpServer(root, RMX_SESSION=session, RMX_RERANK="0") as m:
            out = m.tool("rmx_memory_recall", {"query": RECALL_PROMPT, "k": 12})
            assert not out["isError"], out["text"][:600]
    # By channel, not by session: the SessionStart recall reads no envelope session (its rows
    # carry `session: null`, as the 21.1 AC-8c leg found), and these calls run one at a time.
    channel = {"cli-context": "context", "mcp-recall": "recall",
               "session-start": "session_start", "agent-scan": "scan_prompt",
               "agent-prompt-recall": "prompt_recall"}[route]
    rows = [e for e in h.jsonl(ev)[n0:] if e.get("channel") == channel]
    return {(e["name"], e["kind"]) for e in rows if e["stage"] == "delivered"}, rows


@pytest.mark.parametrize("route", ["cli-context", "mcp-recall", "session-start",
                                   "agent-scan", "agent-prompt-recall"])
def test_pull_calls_keep_everything(uo, route):
    """AC-6 / D4: a call the agent made (`rmx context`, the MCP recall) is never thinned: at
    rate 1 it delivers what it delivers at rate 0, writes no `held_out` row, and its rows keep
    `arm: fixed`, `policy: fixed-v0`. The `session-start` route is D4's other exclusion (the
    generated SessionStart recall is a hook, but not a prompt channel). The `agent-scan` and
    `agent-prompt-recall` routes (L283 (2)) run the two prompt channels as the agent's own CLI
    calls (invocation `agent`): only the arm's invocation test keeps them whole, so they kill
    M8. A guard (passes at base src, where nothing is ever withheld); kills M8 and X6 (the arm
    on session_start)."""
    root = uo["root"]
    d0, r0 = _pull(root, route, _sid("pull0"))
    with rate(root, "1"):
        d1, r1 = _pull(root, route, _sid("pull1"))
    assert d0, f"fixture: the {route} call delivered nothing"
    paths0 = {(e["name"], e["kind"]): e.get("path") for e in r0 if e.get("path")}
    assert any(eligible(n, k, paths0.get((n, k))) for n, k in d0), (
        f"fixture: nothing eligible in {sorted(d0)}")
    assert d1 == d0, f"AC-6: the {route} call was thinned at rate 1: {sorted(d0 - d1)}"
    assert not [e for e in r1 if e["stage"] == "held_out"], "AC-6: a pull call has held_out rows"
    assert {(e["arm"], e["policy"]) for e in r1} == {("fixed", "fixed-v0")}, \
        {(e["arm"], e["policy"]) for e in r1}
    if route.startswith("agent-"):
        assert {e["invocation"] for e in r1} == {"agent"}, {e["invocation"] for e in r1}


# ---- AC-7 -------------------------------------------------------------------------------------

@pytest.mark.parametrize("channel", CHANNELS)
def test_cue_is_bounded_and_textless(uo, channel):
    """AC-7: a prompt of 40 gate terms, 5 unknown to the store (scan_prompt: plain words the
    content leg renders, lead ruling T3 (a); prompt_recall: identifiers). Every delivered /
    held-out row
    has `cue` of at most 16 ids, each a concept id of a KNOWN term, and `cue_n` 40; no term of
    the prompt appears in the call's rows outside an item's own identity (`name`: a concept the
    prompt named IS that item), and no unknown term appears anywhere in the event file. Kills M9,
    M10. (Run at rate 1 so held-out rows are covered too.)"""
    root = uo["root"]
    prompt, known_terms, unknown_terms = CUE_CASE[channel]
    with rate(root, "1"):
        c = Call(root, channel, prompt, _sid("cue"))
    rows = c.stage("delivered") + c.stage("held_out")
    assert rows, f"fixture: the 40-term prompt delivered nothing on {channel}: {c.stderr[-600:]}"
    known = uo["cue_ids"]
    for e in rows:
        _check_new_fields(e, root)
        assert e["cue_n"] == 40, f"AC-7: cue_n is {e['cue_n']} for {e['name']!r}, not 40"
        assert set(e["cue"]) <= known, (
            f"AC-7: cue ids {sorted(set(e['cue']) - known)} are not concepts of known terms")
    assert any(len(e["cue"]) == 16 for e in rows), (
        "AC-7: no row reached the 16-id cap with 35 known terms (cue not filled, or not "
        f"capped); cue sizes {sorted(len(e['cue']) for e in rows)}")
    for e in c.rows:
        bare = {k: v for k, v in e.items() if k not in ("name", "superseded", "superseded_by")}
        blob = json.dumps(bare)
        leaked = [t for t in known_terms + unknown_terms if t in blob]
        assert not leaked, f"AC-7: prompt terms written as text in a {e['stage']} row: {leaked}"
    text = (root / "recall-events.jsonl").read_text(encoding="utf-8", errors="replace")
    assert not [t for t in unknown_terms if t in text], "AC-7: an unknown term is in the file"


# ---- AC-7b ------------------------------------------------------------------------------------

READ_TARGETS = [f"notes/reading_{i}.txt" for i in range(5)]
EDIT_TARGETS = [f"notes/editing_{i}.txt" for i in range(3)]
TEST_CMDS = [f".venv-eval/bin/python -m pytest tests/test_uo_case_{i}.py -q 2>&1 | tee "
             f"workflow/review-output/uo-case-{i}.log" for i in range(2)]
AGENT_PROMPT = "SECRET-SPAWN-BRIEF please survey the wombat burrows uo7b"
MESSAGE_TEXT = "SECRET-PEER-MESSAGE the burrow survey is done uo7c"
h.mark_token(AGENT_PROMPT, MESSAGE_TEXT)


def tool_call(root: Path, session: str, tool: str, tool_input: dict, n: int) -> None:
    """One tool call as Claude Code reports it to the GENERATED focus hooks: the PreToolUse
    entries whose matcher matches `tool`, then the PostToolUse ones (`focus hook --event
    tool-pre`, then `--event tool`), the envelope on stdin."""
    hooks = h.hook_block(root)["hooks"]
    proj = root.parent
    base = {"session_id": session, "cwd": str(proj), "transcript_path": "",
            "tool_name": tool, "tool_input": tool_input, "tool_use_id": f"toolu_{session}_{n}"}
    iu.fire(root, hooks, "PreToolUse", tool, {**base, "hook_event_name": "PreToolUse"},
            only="focus hook --event tool-pre")
    iu.fire(root, hooks, "PostToolUse", tool,
            {**base, "hook_event_name": "PostToolUse", "tool_response": {"ok": True}},
            only="focus hook --event tool 2")


def seed_7b_ring(root: Path, session: str) -> None:
    proj = root.parent
    n = 0
    for p in READ_TARGETS:
        n += 1
        tool_call(root, session, "Read", {"file_path": str(proj / p)}, n)
    for p in EDIT_TARGETS:
        n += 1
        tool_call(root, session, "Edit", {"file_path": str(proj / p), "old_string": "a",
                                          "new_string": "b"}, n)
    for cmd in TEST_CMDS:
        n += 1
        tool_call(root, session, "Bash", {"command": cmd, "description": "run tests"}, n)
    n += 1
    tool_call(root, session, "Agent", {"description": "survey", "prompt": AGENT_PROMPT,
                                       "subagent_type": "general-purpose"}, n)


@pytest.mark.parametrize("channel", CHANNELS)
def test_mode_is_textless_counts(uo, channel):
    """AC-7b / D2b + D2c: a session whose ring tail holds 5 Reads, 3 Edits, 2 test runs and 1
    Agent call, all written by the generated focus hooks: the next delivered (rate 0) AND
    held-out (rate 1) rows carry `mode` = those counts in their buckets and `mode_n` 11; a session with an empty ring
    has every bucket 0 and `mode_n` 0; no path or command text is in the call's rows. Kills
    M4b's `test` leg (the 2 test runs are not `bash`)."""
    root = uo["root"]
    prompt = SCAN_PROMPT if channel == "scan_prompt" else RECALL_PROMPT
    s = _sid("mode")
    seed_7b_ring(root, s)
    empty = _sid("mode-empty")
    # The delivered rows come from a rate-0 call and the held-out rows from a rate-1 call, both
    # in the same session with no ring event between them (a hook call writes none), so both
    # read the same ring tail. Since L291 (1) a path-bearing concept goes with its file, and on
    # the shared store a rate-1 scan can deliver nothing at all (green-u1's probe, 2026-11-27:
    # once the store has learned the `_h1` section, it is the only anchor and it is withheld).
    d0 = Call(root, channel, prompt, s)
    with rate(root, "1"):
        c = Call(root, channel, prompt, s)
    e0 = Call(root, channel, prompt, empty)
    want = {"read": 5, "search": 0, "edit": 3, "bash": 0, "test": 2, "agent": 1, "other": 0}
    assert d0.stage("delivered"), f"fixture: the rate-0 call delivered nothing on {channel}"
    assert e0.stage("delivered"), f"fixture: the empty-ring call delivered nothing on {channel}"
    for e in d0.stage("delivered"):
        assert isinstance(e.get("mode"), dict), "D2b: no `mode` dict on a delivered row"
    assert c.stage("held_out"), f"AC-7b: no held_out row on {channel} at rate 1"
    for e in d0.stage("delivered") + c.stage("delivered") + c.stage("held_out"):
        assert isinstance(e.get("mode"), dict), f"D2b: no `mode` dict on a {e['stage']} row"
        assert set(e["mode"]) == set(BUCKETS), sorted(e["mode"])
        assert e["mode"] == want and e.get("mode_n") == 11, (e["mode"], e.get("mode_n"))
    for e in e0.stage("delivered"):
        assert e.get("mode") == dict.fromkeys(BUCKETS, 0) and e.get("mode_n") == 0, (
            e.get("mode"), e.get("mode_n"))
    blob = json.dumps(d0.rows + c.rows)
    for needle in READ_TARGETS + EDIT_TARGETS + TEST_CMDS + [AGENT_PROMPT, "pytest", "notes/"]:
        assert needle not in blob, f"AC-7b: {needle!r} written into the event rows"


def test_mode_counts_only_the_last_20_events(uo):
    """D2b's window (M4b's first leg): a ring of 5 Edits, 20 Reads, then one prompt (the
    generated input hook) gives `mode_n` 20, read 19, edit 0: the counts are the last 20 ring
    events before the call, not the whole ring, and an input event counts toward the window
    (lead ruling T2: every ring event counts, inputs included)."""
    root = uo["root"]
    s = _sid("mode20")
    proj = root.parent
    n = 0
    for i in range(5):
        n += 1
        tool_call(root, s, "Edit", {"file_path": str(proj / f"notes/w_{i}.txt"),
                                    "old_string": "a", "new_string": "b"}, n)
    for i in range(20):
        n += 1
        tool_call(root, s, "Read", {"file_path": str(proj / f"notes/r_{i}.txt")}, n)
    _input(root, s, "a prompt between the reads and the call")
    c = Call(root, "scan_prompt", SCAN_PROMPT, s)
    rows = c.stage("delivered")
    assert rows, "fixture: no delivered row"
    for e in rows:
        assert e.get("mode_n") == 20 and (e.get("mode") or {}).get("read") == 19 and \
            (e.get("mode") or {}).get("edit") == 0, (
            f"D2b/T2: mode over the last 20 ring events (19 Reads + 1 input) should be read 19, "
            f"edit 0, mode_n 20; got mode={e.get('mode')} mode_n={e.get('mode_n')}")


@pytest.mark.parametrize("tool,want", [
    ("mcp__rmx__context", "search"),
    ("mcp__rmx__memory_add", "other"),
    ("mcp__refmatrix__rmx_context", "search"),
    ("mcp__refmatrix__rmx_memory_add", "other"),
])
def test_mode_buckets_a_refmatrix_mcp_tool_under_either_prefix(tool, want):
    """D2b's "MCP reads" under both clients' names (L501 q3, 2026-12-06): the mod's tools are
    `mcp__rmx__<verb without rmx_>` (L364), the MCP server's `mcp__refmatrix__<verb>`. One call
    observed the way the mod observes it (`rmx verb run rmx_focus_observe`, `tool-pre` then
    `tool`, a real child process, no daemon: the in-process host path) is ONE ring event, and
    the reader the hook calls (`mode_counts`) buckets a read verb `search` and a write verb
    `other` under either prefix. Before the change `mcp__rmx__context` counted `other`."""
    import rmx_sandbox

    from refmatrix.store import Store
    from refmatrix.use_observations import mode_counts
    from tests.http_unix_support import run_verb_cli
    root = rmx_sandbox.new_store_root(Path(os.environ["RMX_SANDBOX_ROOT"]))
    s = Store(root)
    s.init()
    s.close()
    sid = _sid("mcp-prefix")
    try:
        for event in ("tool-pre", "tool"):
            args = {"event": event, "tool": tool, "input": {"query": "wombatize"},
                    "tool_use_id": f"toolu_{sid}", "cwd": str(root.parent)}
            if event == "tool":
                args["result"] = {"ok": True}
            r = run_verb_cli(root, "rmx_focus_observe", args, session=sid)
            assert r.rc == 0, (event, r.rc, r.out[-600:], r.err[-600:])
        mode, mode_n = mode_counts(root, sid, None)
        assert mode_n == 1, f"fixture: the pair should leave one ring event; mode={mode}"
        assert mode == {**dict.fromkeys(BUCKETS, 0), want: 1}, (
            f"D2b: {tool} should count `{want}`; got mode={mode}")
    finally:
        rmx_sandbox.remove_tree(root.parent)


# ---- AC-12 ------------------------------------------------------------------------------------

HELD_MEMORIES = ("project_wombat_plan", "feedback_wombat_rule")


@contextlib.contextmanager
def held_store():
    """A store served by a REAL daemon whose writer lock the test holds (C2's harness,
    `tests/held_writer.py`); yields the store root with the writer held. Shared with
    tests/test_recall_hook_budget.py (bug-626's mod recall under a held writer)."""
    import rmx_sandbox
    from refmatrix import daemon as dm
    from tests.held_writer import HeldWriterDaemon
    root = _build_store(memories={k: MEMORIES[k] for k in HELD_MEMORIES}, corpus=_corpus)
    d = HeldWriterDaemon(root, http=True)
    try:
        res = dm.call(root, "snapshot", {"force": True}, timeout=300)
        assert res.get("ok"), res
        # bug-626: the recall op reads the snapshot and no longer waits on the held writer, so
        # under the hold it answers once its embedder is loaded. Loaded here, before the hold,
        # so the base call and the rate-1 call meet the same warm daemon (a cold load inside the
        # base call's budget would let it miss what the next call delivers).
        warm = dm.call(root, "memory_recall", {"query": RECALL_PROMPT, "k": 1}, timeout=300)
        assert warm.get("ok"), warm
        d.hold()
        yield root
    finally:
        (root / RATE_FILE).unlink(missing_ok=True)
        d.stop()
        rmx_sandbox.remove_tree(root.parent)


@pytest.fixture(scope="module")
def held():
    with held_store() as root:
        yield root


from refmatrix import hooks as _hooks

# Each generated command's `--timeout`, from the generator's own constants (L554, bug-626: the
# prompt recall's went from 5 s to 10 s; the scan's stays 5 s).
GENERATED_TIMEOUT = {"scan_prompt": float(_hooks.SCAN_PROMPT_TIMEOUT_S),
                     "prompt_recall": float(_hooks.PROMPT_RECALL_TIMEOUT_S)}
START_SLACK_S = 5.0                # interpreter start + import of the `rmx` child


@pytest.mark.parametrize("channel", CHANNELS)
def test_holdout_beside_a_held_writer(held, channel):
    """AC-12: beside a held writer lock, a rate-1 call returns inside its `--timeout` (plus the
    child's start); when the base call prints no payload, nothing is held out and no row is
    written; when it prints one, the eligible items are withheld as usual."""
    root = held
    prompt = SCAN_PROMPT if channel == "scan_prompt" else RECALL_PROMPT
    assert f"--timeout {GENERATED_TIMEOUT[channel]:g}" in _cmd(root, channel)
    base = Call(root, channel, prompt, _sid("hw-base"))
    with rate(root, "1"):
        one = Call(root, channel, prompt, _sid("hw-one"))
    assert one.elapsed < GENERATED_TIMEOUT[channel] + START_SLACK_S, (
        f"AC-12: the rate-1 call took {one.elapsed:.1f}s beside the held writer")
    if not base.stdout.strip():
        assert not one.stdout.strip(), "AC-12: an empty base call printed at rate 1"
        assert one.rows == [], f"AC-12: rows written for a call that printed nothing: {one.rows}"
        return
    elig = {k for k in base.keys("delivered") if eligible(*k, base.path_of(k))}
    assert elig, f"fixture: the base call delivered nothing eligible: {base.keys('delivered')}"
    assert one.keys("held_out") == elig, (
        f"AC-12: beside the held writer the rate-1 call withheld {sorted(one.keys('held_out'))}, "
        f"not the base call's eligible items {sorted(elig)}")
    assert not (one.keys("delivered") & elig)


# ---- the report: one session written by the real hooks (AC-9, AC-10, AC-14) -------------------

def _session_corpus(proj: Path) -> Path:
    c = proj / "corpus"
    c.mkdir()
    # L280 (1): the three docs share no word, title and file name included. scan-prompt's
    # content match expands a hit doc's own words into prompt-mentioned symbols: with "how"
    # in every doc, t2's hit on wombat_guide.md pulled the `how` concept and through it the
    # other two docs, so their later deliveries were (by D8) already held.
    (c / "wombat_guide.md").write_text(
        "# Wombatize guide\n\nwombatize: the wombatize step turns burrows into maps.\n",
        encoding="utf-8")
    (c / "kestrel_notes.md").write_text(
        "# Kestrelize notes\n\nkestrelize: each kestrelize pass hovers over fields.\n",
        encoding="utf-8")
    (c / "osprey_diary.md").write_text(
        "# Ospreyize diary\n\nospreyize: one ospreyize dive picks a fish.\n",
        encoding="utf-8")
    # L283 (2) M13: a fourth doc, delivered twice in one context and never Read, so its
    # second delivery is already held by the earlier delivery ALONE (no file-touch leg).
    (c / "heron_wade.md").write_text(
        "# Heronize wade\n\nheronize: every heronize stalk spears minnows.\n",
        encoding="utf-8")
    return c


ALPHA = "feedback_alpha_rule"
ALPHA_PROMPT = "apply the alpha rule"
KIWI = "project_kiwi_plan"
KIWI_PROMPT = "project_kiwi_plan kiwi orchard"
LARK = "project_lark_plan"
LARK_PROMPT = "lark meadow mowing"
# bug-348 S-c1 (bsd-u1-c's P-C): a memory with NO same-named concept. The first prompt names it
# (a token whose canonical form is its name's); the second only shares words with it. The
# sentinel word is the prompt text no row may carry.
PELICAN = "project_pelican_plan"
PELICAN_SENTINEL = "quillwortish"
PELICAN_PROMPT = f"check project_pelican_plan pelican nesting {PELICAN_SENTINEL}"
PELICAN_UNNAMED_PROMPT = "pelican nesting fledging"
# L280 (1): no session prompt may share a word with a doc it is not about (the corpus docs all
# say "how the …"), or the grep floor delivers that doc early and its later delivery is, by D8,
# already held.
T2_PROMPT = "wombatize steps"
T5_PROMPT = "wombatize steps again"
T6_PROMPT = "ospreyize steps"


def _input(root: Path, session: str, prompt: str) -> None:
    cmd = h.generated_cmd(root, "UserPromptSubmit", "focus hook --event input")
    h.run_hook(cmd, root=root, envelope={"session_id": session, "prompt": prompt,
                                         "hook_event_name": "UserPromptSubmit",
                                         "cwd": str(root.parent), "transcript_path": ""})


def _compact(root: Path, session: str) -> None:
    """One compaction as Claude Code reports it: the generated PreCompact entries, then the
    SessionStart entries matching source `compact` (the focus capture and the compact-marker
    entry), each with its envelope on stdin."""
    proj = root.parent
    hooks = iu.render_hooks(proj)
    for c, r in iu.fire(root, hooks, "PreCompact", "auto", iu.precompact_env(proj, session),
                        only="compact-marker"):
        assert r.returncode == 0, (c[-80:], r.stderr[-600:])
    env_in = iu.session_start_env(proj, session, "compact")
    ran = iu.fire(root, hooks, "SessionStart", "compact", env_in, only="focus hook")
    assert ran, "setup: no generated SessionStart(compact) focus entry"
    for c, r in ran:
        assert r.returncode == 0, (c[-80:], r.stderr[-600:])


def _doc_rows(c: Call, basename: str, stage: str) -> list[dict]:
    return [e for e in c.stage(stage) if e.get("kind") == "doc" and
            _corpus_file(e["name"]) == basename]


@pytest.fixture(scope="module")
def sess():
    """ONE session S written by the real hooks (AC-9), plus a session N whose ring is gone and
    one unparseable line (AC-10). The daemon is stopped before any report runs, so nothing but
    the report can touch the store's files."""
    import rmx_sandbox
    root = _build_store(memories={
        ALPHA: ("feedback", "Always apply the alpha rule before merging parsers."),
        # L291 (3) B3: a memory the prompt names (a same-named concept is added below).
        KIWI: ("project", "Kiwi plan: the kiwi orchard step comes before the harvest."),
        # L291 (4) B4: a memory withheld at rate 1 and then fetched by name.
        LARK: ("project", "Lark plan: the lark meadow step comes before the mowing."),
        # bug-348 S-c1: named by a prompt, with no same-named concept (none is added).
        PELICAN: ("project", "Pelican plan: the pelican nesting step comes before fledging.")},
        corpus=_session_corpus)
    from refmatrix.store import Store as _Store
    _st = _Store(root)
    try:
        _st.add_concept(KIWI)
        _st.flush_fragments()
    finally:
        _st.close()
    proj = root.parent
    S = _sid("S")
    N = _sid("N")
    info: dict = {"root": root, "S": S, "N": N}
    d = h.SandboxDaemon(root, RMX_RERANK="0")
    try:
        d.wait_models_warm()
        from refmatrix import daemon as dm
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        # t1: the recall delivers the feedback memory (retried until warm; every try is S's).
        deadline = time.monotonic() + 120
        _input(root, S, ALPHA_PROMPT)
        while True:
            c = Call(root, "prompt_recall", ALPHA_PROMPT, S)
            if (ALPHA, "memory") in c.keys("delivered"):
                info["alpha"] = c
                break
            assert time.monotonic() < deadline, f"setup: recall never delivered {ALPHA}"
            time.sleep(1.0)
        # t2: scan delivers D1 (wombat_guide.md). L280 (1): the prompt names no word the other
        # two docs share: "how" reached kestrel_notes.md and osprey_diary.md through the `how`
        # concept's grep floor, so D2 and D3 were (correctly) already held at t3 and t6.
        _input(root, S, T2_PROMPT)
        info["d1_first"] = Call(root, "scan_prompt", T2_PROMPT, S)
        assert _doc_rows(info["d1_first"], "wombat_guide.md", "delivered"), "setup: no D1"
        # t3: scan delivers D2 (kestrel_notes.md), never touched afterwards.
        _input(root, S, "what about kestrelize")
        info["d2"] = Call(root, "scan_prompt", "what about kestrelize", S)
        assert _doc_rows(info["d2"], "kestrel_notes.md", "delivered"), "setup: no D2"
        # t3b: scan delivers D4 (heron_wade.md); no Read of it ever happens (L283 (2) M13).
        _input(root, S, "heronize stalk")
        info["h1"] = Call(root, "scan_prompt", "heronize stalk", S)
        assert _doc_rows(info["h1"], "heron_wade.md", "delivered"), "setup: no D4"
        # t4: the agent fetches the memory by name (a `used` event) and Reads D1's file.
        _input(root, S, "ok continue with the plan")
        n0 = h.line_count(root / "recall-events.jsonl")
        r = h.run_rmx(["memory", "get", ALPHA], root=root, CLAUDECODE="1", RMX_SESSION=S)
        assert r.returncode == 0, r.stderr[-600:]
        used = [e for e in h.jsonl(root / "recall-events.jsonl")[n0:]
                if e.get("stage") == "used" and e.get("session") == S]
        assert len(used) == 1, f"setup: the memory get wrote {len(used)} used events"
        info["used"] = used[0]
        tool_call(root, S, "Read", {"file_path": str(proj / "corpus" / "wombat_guide.md")}, 1)
        # t5: D1 again, in the same context: the second delivery is already held.
        _input(root, S, T5_PROMPT)
        info["d1_second"] = Call(root, "scan_prompt", T5_PROMPT, S)
        assert _doc_rows(info["d1_second"], "wombat_guide.md", "delivered"), "setup: no D1 again"
        # t5b: D4 again, same context, its file never Read: already held by delivery alone.
        _input(root, S, "heronize stalk again")
        info["h2"] = Call(root, "scan_prompt", "heronize stalk again", S)
        assert _doc_rows(info["h2"], "heron_wade.md", "delivered"), "setup: no D4 again"
        # Sessions K and L (L291 (3) B3, (4) B4), each with its own ring, so their memory's
        # first delivery is the call under test (S's t1 recall delivers every memory).
        # K: the prompt NAMES project_kiwi_plan (its concept is in the cue); the agent then
        # fetches it. D8: an explicit use where the cue named the item is `informed`, never
        # `caused`. Recorded only: the tests assert.
        K, L = _sid("K"), _sid("L")
        info["K"], info["L"] = K, L
        _input(root, K, KIWI_PROMPT)
        info["kiwi"] = Call(root, "prompt_recall", KIWI_PROMPT, K)
        info["kiwi_get"] = h.run_rmx(["memory", "get", KIWI], root=root, CLAUDECODE="1",
                                     RMX_SESSION=K)
        # L: at rate 1 project_lark_plan is withheld; the agent fetches it by name anyway. The
        # used event must name the held_out row.
        _input(root, L, LARK_PROMPT)
        with rate(root, "1"):
            info["lark"] = Call(root, "prompt_recall", LARK_PROMPT, L)
        n0 = h.line_count(root / "recall-events.jsonl")
        info["lark_get"] = h.run_rmx(["memory", "get", LARK], root=root, CLAUDECODE="1",
                                     RMX_SESSION=L)
        info["lark_used"] = [e for e in h.jsonl(root / "recall-events.jsonl")[n0:]
                             if e.get("stage") == "used" and e.get("session") == L]
        # bug-348 S-c1 (P-C), sessions P, Q, R, each its own ring: P (rate 0) and Q (rate 1,
        # withheld) prompt with PELICAN's name, R only with words of its body; each then
        # fetches it by name. Recorded only: the tests assert.
        for tag, prompt, rv in (("pelican", PELICAN_PROMPT, None),
                                ("pelican_held", PELICAN_PROMPT, "1"),
                                ("pelican_unnamed", PELICAN_UNNAMED_PROMPT, None)):
            sid = _sid(tag)
            _input(root, sid, prompt)
            with rate(root, rv):
                info[tag] = Call(root, "prompt_recall", prompt, sid)
            info[f"{tag}_get"] = h.run_rmx(["memory", "get", PELICAN], root=root,
                                           CLAUDECODE="1", RMX_SESSION=sid)
        # t6: rate 1: D3 (osprey_diary.md) is withheld.
        _input(root, S, T6_PROMPT)
        with rate(root, "1"):
            info["d3"] = Call(root, "scan_prompt", T6_PROMPT, S)
        # t7: the agent Reads D3's file anyway.
        _input(root, S, "next step")
        tool_call(root, S, "Read", {"file_path": str(proj / "corpus" / "osprey_diary.md")}, 2)
        # t8: a compaction (the generated PreCompact compact-marker entry, I1.b2), then D2
        # again: a new context, so the delivery is NOT already held (D8's "since the last
        # compaction marker").
        _compact(root, S)
        assert iu.marker_file(root, S).exists(), "setup: no compaction marker written"
        _input(root, S, "what about kestrelize after compaction")
        info["d2_after"] = Call(root, "scan_prompt", "what about kestrelize", S)
        assert _doc_rows(info["d2_after"], "kestrel_notes.md", "delivered"), "setup: no D2 again"
        # t9 (L291 (7) S2): a SECOND compaction, then D2 a third time. Each context has its own
        # start, from the ring's compaction events: d2_after (context 2) is not already held by
        # t3 (context 1), and the third delivery (context 3) is not held by either.
        _compact(root, S)
        _input(root, S, "what about kestrelize after the second compaction")
        info["d2_third"] = Call(root, "scan_prompt", "what about kestrelize", S)
        assert _doc_rows(info["d2_third"], "kestrel_notes.md", "delivered"), "setup: no D2 x3"
        # L280 (1): each class case's item reaches S first where the case says it does, so its
        # class is not `already-held` by an earlier delivery the case did not plan.
        order = ["d1_first", "d2", "h1", "d1_second", "h2", "d3", "d2_after"]
        first_seen: dict = {}
        how: dict = {}
        for k in order:
            for st in ("delivered", "held_out"):
                for e in info[k].stage(st):
                    f = _corpus_file(e["name"]) if e.get("kind") == "doc" else None
                    if f and f not in first_seen:
                        first_seen[f] = k
                        how[f] = (k, st, e["name"], e.get("rank"),
                                  info[k].stdout.decode("utf-8", "replace")[:1500])
        assert first_seen.get("wombat_guide.md") == "d1_first", first_seen
        assert first_seen.get("kestrel_notes.md") == "d2", (
            f"setup (L280): kestrel_notes.md reached S before t3: {how.get('kestrel_notes.md')}")
        assert first_seen.get("osprey_diary.md") == "d3", (
            f"setup (L280): osprey_diary.md reached S before t6: {how.get('osprey_diary.md')}")
        assert first_seen.get("heron_wade.md") == "h1", (
            f"setup (L283): heron_wade.md reached S before t3b: {how.get('heron_wade.md')}")
        ring = (root / "stm" / f"{S}.jsonl").read_text(encoding="utf-8", errors="replace")
        assert "heron_wade.md" not in ring, "setup (L283): heron_wade.md was touched in S"
        # A SessionStart recall: its rows carry `session: null` (lead ruling T14).
        n0 = h.line_count(root / "recall-events.jsonl")
        r = h.run_hook(h.generated_cmd(root, "SessionStart", "memory recall --session-start"),
                       root=root, timeout=180, RMX_RERANK="0", envelope={
                           "session_id": S, "source": "startup",
                           "hook_event_name": "SessionStart", "cwd": str(proj),
                           "transcript_path": ""})
        assert r.returncode == 0, r.stderr[-600:]
        ss = [e for e in h.jsonl(root / "recall-events.jsonl")[n0:]
              if e.get("channel") == "session_start" and e.get("stage") == "delivered"]
        assert ss, "setup: the SessionStart recall delivered nothing"
        info["ss_qid"] = ss[0]["query_id"]
        # N: a delivered row whose session has no ring.
        info["n"] = Call(root, "scan_prompt", "what about kestrelize", N)
        assert info["n"].stage("delivered"), "setup: N delivered nothing"
    finally:
        d.stop()
    for p in (root / "stm").glob(f"{N}*"):
        p.unlink()
    with (root / "recall-events.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"v": 1, "stage": "delivered", "name": "trunc\n')       # one unparseable line
    try:
        yield info
    finally:
        rmx_sandbox.remove_tree(root.parent)


def _report(root: Path, *args) -> subprocess.CompletedProcess:
    return h.run_rmx(["telemetry", "--use", *args], root=root, timeout=300, COLUMNS="250")


def _report_json(root: Path) -> dict:
    r = _report(root, "--format", "json")
    assert r.returncode == 0, f"`rmx telemetry --use --format json` failed: {r.stderr[-1500:]}"
    return json.loads(r.stdout)


def _class(row: dict) -> str:
    c = str(row.get("class") or "")
    if c == "unclassified" and row.get("reason"):
        return f"unclassified: {row['reason']}"
    return c


def _rows_of(rep: dict, c: Call, *, name_file: "str | None" = None, name: "str | None" = None,
             arm: "str | None" = None) -> list[dict]:
    out = []
    for r in rep.get("rows") or []:
        if r.get("query_id") != c.query_id or r.get("session") != c.session:
            continue
        if name is not None and r.get("name") != name:
            continue
        if name_file is not None and (r.get("kind") != "doc" or
                                      _corpus_file(str(r.get("name"))) != name_file):
            continue
        if arm is not None and r.get("arm") != arm:
            continue
        out.append(r)
    return out


def test_report_prints_per_channel_kind_and_arm(sess):
    """D8: the text report prints, per channel, kind and arm, the counts (and the positive-rate
    difference with its interval, whose numbers this RED does not pin): a `scan_prompt` `doc`
    line for each arm."""
    r = _report(sess["root"])
    assert r.returncode == 0, r.stderr[-1500:]
    lines = r.stdout.splitlines()
    for arm in ("delivered", "held-out"):
        assert [ln for ln in lines if "scan_prompt" in ln and "doc" in ln and arm in ln], (
            f"D8: no scan_prompt / doc / {arm} line:\n{r.stdout[-2000:]}")


@pytest.mark.parametrize("case", ["caused", "informed", "ignored", "already-held",
                                  "already-held-by-delivery", "held-out-informed",
                                  "after-compaction", "second-compaction",
                                  "named-cue-informed", "held-out-caused",
                                  "named-no-concept-informed", "named-no-concept-held-out",
                                  "unnamed-stays-caused"])
def test_report_classes(sess, case):
    """AC-9: in one session written by the real hooks: a delivered memory then `rmx memory get`
    of it -> `caused` (evidence: that `used` event); a delivered doc then a Read of its path
    two turns later -> `informed`; a delivered doc never touched -> `ignored`; the second
    delivery of a doc in one context -> `already-held`; a held-out doc Read later -> `informed`
    in the held-out arm. Each positive carries an evidence reference. Kills M12, M13.
    `after-compaction` (D8's context boundary, X11): the same doc delivered again after a
    compaction marker is a new context, so it is `ignored`, not `already-held`."""
    root = sess["root"]
    rep = _report_json(root)
    def _all(rows: list[dict], want: str, *, evidence: bool) -> None:
        assert rows, f"AC-9 ({case}): the report has no row for the item"
        assert {_class(r) for r in rows} == {want}, [(r.get("name"), _class(r)) for r in rows]
        if evidence:
            assert all(r.get("evidence") for r in rows), [r.get("evidence") for r in rows]

    if case == "caused":
        rows = _rows_of(rep, sess["alpha"], name=ALPHA)
        assert len(rows) == 1, rows
        _all(rows, "caused", evidence=True)
        assert sess["used"]["query_id"] in json.dumps(rows[0].get("evidence")), (
            f"AC-9: caused without a reference to its `used` event: {rows[0].get('evidence')!r}")
    elif case == "informed":
        _all(_rows_of(rep, sess["d1_first"], name_file="wombat_guide.md", arm="delivered"),
             "informed", evidence=True)
    elif case == "ignored":
        _all(_rows_of(rep, sess["d2"], name_file="kestrel_notes.md", arm="delivered"),
             "ignored", evidence=False)
    elif case == "already-held":
        _all(_rows_of(rep, sess["d1_second"], name_file="wombat_guide.md", arm="delivered"),
             "already-held", evidence=False)
    elif case == "already-held-by-delivery":
        # L283 (2), M13's killing case: heron_wade.md is never Read, so only the earlier
        # delivery in this context (t3b) can class its t5b delivery already held.
        _all(_rows_of(rep, sess["h2"], name_file="heron_wade.md", arm="delivered"),
             "already-held", evidence=False)
    elif case == "second-compaction":
        # L291 (7) S2: context 3 starts at the second compaction (the ring's event).
        _all(_rows_of(rep, sess["d2_third"], name_file="kestrel_notes.md", arm="delivered"),
             "ignored", evidence=False)
    elif case == "named-cue-informed":
        # L291 (3) B3, kills Y1: the prompt named project_kiwi_plan (its concept id is in the
        # row's cue), so the agent's fetch of it is `informed`, not `caused`.
        assert sess["kiwi_get"].returncode == 0, sess["kiwi_get"].stderr[-600:]
        rows = _rows_of(rep, sess["kiwi"], name=KIWI)
        assert rows, f"fixture: the kiwi recall delivered {sorted(sess['kiwi'].keys('delivered'))}"
        _all(rows, "informed", evidence=True)
    elif case == "held-out-caused":
        # L291 (4) B4: a held-out memory fetched by name gets ONE used event naming the
        # held_out row (`ref_query_id`), so the held-out arm can be `caused` too.
        assert (LARK, "memory") in sess["lark"].keys("held_out"), (
            f"fixture: {LARK} was not withheld at rate 1: {sorted(sess['lark'].keys('held_out'))}")
        assert sess["lark_get"].returncode == 0, sess["lark_get"].stderr[-600:]
        used = [u for u in sess["lark_used"] if u.get("name") == LARK]
        assert len(used) == 1 and used[0].get("ref_query_id") == sess["lark"].query_id, (
            f"B4: memory get after a held-out recall wrote {len(used)} used event(s) for {LARK}: "
            f"{[(u.get('name'), u.get('ref_query_id')) for u in sess['lark_used']]}")
        rows = _rows_of(rep, sess["lark"], name=LARK, arm="held-out")
        _all(rows, "caused", evidence=True)
    elif case in ("named-no-concept-informed", "named-no-concept-held-out",
                  "unnamed-stays-caused"):
        # bug-348 S-c1 (bsd-u1-c P-C): PELICAN has no same-named concept, so L291 (3)'s concept
        # rule cannot fire (`name_cid` is null). A prompt token that spells its name sets the
        # row's text-free `cue_named`, and the fetch is `informed` in either arm. The planted
        # must-fail: a prompt sharing only words with it (`pelican`, `nesting`) does not name
        # it, so `cue_named` is false and the fetch stays `caused`.
        tag, stage, arm, want, named = {
            "named-no-concept-informed": ("pelican", "delivered", "delivered", "informed", True),
            "named-no-concept-held-out": ("pelican_held", "held_out", "held-out", "informed",
                                          True),
            "unnamed-stays-caused": ("pelican_unnamed", "delivered", "delivered", "caused",
                                     False)}[case]
        c = sess[tag]
        assert sess[f"{tag}_get"].returncode == 0, sess[f"{tag}_get"].stderr[-600:]
        ev = [e for e in c.stage(stage) if e["name"] == PELICAN]
        assert ev, (f"fixture: {PELICAN} has no {stage} row: delivered "
                    f"{sorted(c.keys('delivered'))}, held {sorted(c.keys('held_out'))}")
        assert all(e.get("name_cid") is None for e in ev), (
            f"fixture: {PELICAN} has a same-named concept: {[e.get('name_cid') for e in ev]}")
        rows = _rows_of(rep, c, name=PELICAN, arm=arm)
        assert not any(PELICAN_SENTINEL in json.dumps(e) for e in c.rows), (
            "bug-348: a recall-event row carries prompt text")
        assert [e.get("cue_named") for e in ev] == [named] * len(ev), (
            f"bug-348 S-c1: the {stage} row's cue_named is {[e.get('cue_named') for e in ev]}, "
            f"not {named} (classed {[_class(r) for r in rows]})")
        _all(rows, want, evidence=True)
    elif case == "after-compaction":
        _all(_rows_of(rep, sess["d2_after"], name_file="kestrel_notes.md", arm="delivered"),
             "ignored", evidence=False)
    else:
        rows = _rows_of(rep, sess["d3"], name_file="osprey_diary.md")
        assert rows and {r.get("arm") for r in rows} == {"held-out"}, (
            f"AC-9: the withheld doc's rows are not held-out rows (M12): "
            f"{[(r.get('name'), r.get('arm')) for r in rows]}")
        _all(rows, "informed", evidence=True)


def _tree_state(root: Path) -> dict:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() or p.is_symlink():
            st = os.lstat(p)
            out[str(p.relative_to(root))] = (st.st_size, st.st_mtime_ns)
    return out


def _changed(a: dict, b: dict) -> "set[str]":
    return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}


@pytest.mark.parametrize("case", ["unparseable", "no-ring", "term-concept", "no-session",
                                  "read-only"])
def test_report_edges(sess, case):
    """AC-10: an unparseable line is counted; a row whose session has no ring is
    `unclassified: no ring`; a term concept is `unclassified: no evidence route`; a SessionStart
    row (session null) is `unclassified: no session` (lead ruling T14); the report
    changes no file under the store (sizes and mtimes), the generic `cli.log` row every `rmx`
    command writes excepted (trap T9). Kills M14, M15."""
    root = sess["root"]
    if case == "read-only":
        # Precheck: an existing read-only report changes nothing but cli.log, so a change
        # below is the new report's.
        s0 = _tree_state(root)
        r = h.run_rmx(["telemetry", "--agent-usage"], root=root, timeout=300)
        assert r.returncode == 0, r.stderr[-800:]
        assert _changed(s0, _tree_state(root)) <= {"cli.log"}, _changed(s0, _tree_state(root))
        s1 = _tree_state(root)
        n_cli = h.line_count(root / "cli.log")
        t = _report(root)
        j = _report(root, "--format", "json")
        assert t.returncode == 0 and j.returncode == 0, (t.stderr[-800:], j.stderr[-800:])
        changed = _changed(s1, _tree_state(root))
        assert changed <= {"cli.log"}, f"AC-10: the report wrote {sorted(changed)}"
        new_cli = h.jsonl(root / "cli.log")[n_cli:]
        assert all((x.get("argv") or [None])[0] == "telemetry" for x in new_cli), new_cli
        return
    rep = _report_json(root)
    if case == "unparseable":
        assert rep.get("unparseable") == 1, f"AC-10: unparseable={rep.get('unparseable')!r}"
        t = _report(root)
        assert re.search(r"unparseable\D{0,3}1\b", t.stdout), t.stdout[-1500:]
    elif case == "no-session":
        # Lead ruling T14: a SessionStart row (session null) is counted, unclassed, never
        # dropped and never given a guessed session.
        rows = [r for r in rep.get("rows") or [] if r.get("query_id") == sess["ss_qid"]]
        assert rows, "T14: the SessionStart rows were dropped from the report"
        assert {_class(r) for r in rows} == {"unclassified: no session"}, \
            {_class(r) for r in rows}
        assert {r.get("session") for r in rows} == {None}, {r.get("session") for r in rows}
    elif case == "no-ring":
        rows = _rows_of(rep, sess["n"])
        assert rows, "AC-10: the ring-less session's rows are not in the report"
        assert {_class(r) for r in rows} == {"unclassified: no ring"}, \
            {_class(r) for r in rows}
    else:
        # L291 (1): only a concept with NO path is a term concept; a section-anchor concept
        # is classed by its file's path (test_held_out_file_leaves_no_sibling_in_the_payload).
        concepts = [r for c in ("d1_first", "d2", "d3") for r in _rows_of(rep, sess[c])
                    if r.get("kind") == "concept"
                    and not sess[c].path_of((r.get("name"), "concept"))]
        assert concepts, "fixture: no term (path-less) concept was delivered in S"
        assert {_class(r) for r in concepts} == {"unclassified: no evidence route"}, \
            {_class(r) for r in concepts}


def test_report_prints_size(tmp_path):
    """AC-14 / D9: `rmx telemetry --use` prints the log's bytes and its growth over the last
    seven days: the bytes of the rows stamped inside the window."""
    from refmatrix import telemetry
    root = Path(os.environ["REFMATRIX_ROOT"])
    now = time.time()
    lines = []
    for i, age_days in enumerate((30, 20, 9, 2, 0.1)):
        row = {f: None for f in telemetry.RECALL_EVENT_FIELDS_V1}
        row.update(v=1, ts=telemetry.event_ts(now - age_days * 86400), session=f"sz-{i}",
                   query_id=f"{i:032x}", channel="scan_prompt", invocation="hook",
                   name=f"doc_{i}.md", entity_id=100 + i, kind="doc", scope="project",
                   partition="p", cwd=str(root.parent), root=str(root), rank=1,
                   stage="delivered", arm="delivered", policy="holdout-v1@0")
        lines.append(json.dumps(row) + "\n")
    data = "".join(lines).encode("utf-8")
    (root / "recall-events.jsonl").write_bytes(data)
    recent = sum(len(ln.encode("utf-8")) for ln in lines[3:])
    rep = _report_json(root)
    assert rep.get("log_bytes") == len(data), (rep.get("log_bytes"), len(data))
    assert rep.get("growth_7d_bytes") == recent, (rep.get("growth_7d_bytes"), recent)
    t = _report(root)
    assert t.returncode == 0 and str(len(data)) in t.stdout, t.stdout[-1200:]


# ---- AC-11 ------------------------------------------------------------------------------------

@pytest.mark.parametrize("case", ["ledger", "no-ledger"])
def test_report_units(case):
    """AC-11: with an instruction ledger holding `injected` and `gated` rows (written by the
    shared ledger writer), the report lists them per unit as delivered observations and names
    the context review as their outcome's owner; with no ledger it prints `not measured` and
    the task that owns it."""
    from refmatrix import instructions
    root = Path(os.environ["REFMATRIX_ROOT"])
    if case == "ledger":
        for unit, outcome, n in (("sample-context", "injected", 2), ("sample-gate", "gated", 1),
                                 ("sample-gate", "injected", 1)):
            for _ in range(n):
                instructions.append_ledger_row(root, {
                    "session": "uo11", "event": "UserPromptSubmit", "unit": unit,
                    "type": "inject", "outcome": outcome, "bytes": 120})
    r = _report(root)
    assert r.returncode == 0, r.stderr[-1500:]
    out = r.stdout
    if case == "ledger":
        ctx = [ln for ln in out.splitlines() if "sample-context" in ln]
        gate = [ln for ln in out.splitlines() if "sample-gate" in ln]
        assert ctx and re.search(r"injected\D{0,3}2\b", " ".join(ctx)), out[-2000:]
        assert gate and re.search(r"gated\D{0,3}1\b", " ".join(gate)), out[-2000:]
        assert re.search(r"context review", out, re.I), out[-2000:]
        assert "not measured" not in out, out[-2000:]
    else:
        assert not instructions.ledger_path(root).exists()
        assert "not measured" in out and re.search(r"\bI1\.[a-z]\b", out), out[-2000:]


# ---- the U1 fold (L291, bsd-u1 r1 [[bsd-u1-r1-7d40e30c]]) --------------------------------------

def _file_base(name: "str | None") -> str:
    return Path(re.split(r"::|#", str(name or ""), maxsplit=1)[0]).name


@contextlib.contextmanager
def _scan_store(files: "dict[str, str]", *, concepts=(), memories=(), links=()):
    """The per-test sandbox store holding `files` (ingested by the real CLI), `concepts`,
    `memories` [(name, mtype, body)] and `links` [(linkage, concept, memory name)], served by a
    real daemon with no model warmup (scan-prompt needs none)."""
    from refmatrix import daemon as dm
    from refmatrix.store import Store
    root = Path(os.environ["REFMATRIX_ROOT"])
    corpus = root.parent / "corpus"
    corpus.mkdir()
    for n, body in files.items():
        (corpus / n).write_text(body, encoding="utf-8")
    r = h.run_rmx(["ingest", str(corpus)], root=root, timeout=600)
    assert r.returncode == 0, r.stderr[-800:]
    if concepts or memories:
        st = Store(root)
        try:
            for c in concepts:
                st.add_concept(c)
            mids = {n: st.add_memory(n, body, mtype=t) for n, t, body in memories}
            for lk, c, n in links:
                st.link(lk, st.add_concept(c), mids[n])
            st.flush_fragments()
        finally:
            st.close()
    with h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0"):
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        yield root


PLOVER = {"plover_notes.md": "# Plover notes\n\nploverize: how the ploverize flock maps a shore.\n"}


def test_held_out_file_leaves_no_sibling_in_the_payload():
    """L291 (1) B1 (bsd-u1 probe P-D): at rate 1 a withheld file vanishes from the payload
    entirely: no delivered row carries its path (its section-anchor concept included) and its
    name is printed nowhere. A concept with a path is withheld with its file, and at rate 0 it
    is classed by that path (a later Read makes it `informed`, never `no evidence route`)."""
    with _scan_store(PLOVER) as root:
        S0 = _sid("b1-r0")
        _input(root, S0, "ploverize flock")
        base = Call(root, "scan_prompt", "ploverize flock", S0)
        with rate(root, "1"):
            one = Call(root, "scan_prompt", "ploverize flock", _sid("b1-r1"))
        tool_call(root, S0, "Read", {"file_path": str(root.parent / "corpus" /
                                                       "plover_notes.md")}, 1)
    concepts = [e for e in base.stage("delivered")
                if e["kind"] == "concept" and _file_base(e.get("path")) == "plover_notes.md"]
    assert concepts, f"fixture: no path-bearing concept delivered: {base.keys('delivered')}"
    held_paths = {e.get("path") for e in one.stage("held_out")}
    assert held_paths, "B1: nothing was withheld at rate 1"
    leaked = [(e["name"], e["kind"]) for e in one.stage("delivered")
              if e.get("path") in held_paths or _file_base(e.get("path")) == "plover_notes.md"]
    assert not leaked, f"B1: a withheld file is still delivered through {leaked}"
    text = one.stdout.decode("utf-8", "replace")
    assert "plover_notes.md" not in text, f"B1: the withheld file is printed:\n{text[:1500]}"
    rep = _report_json(root)
    rows = [r for r in rep["rows"] if r.get("query_id") == base.query_id and
            r.get("kind") == "concept" and _file_base(r.get("name")) == "plover_notes.md"]
    assert rows and {_class(r) for r in rows} == {"informed"}, (
        f"B1: a concept with a path is classed by that path: {[(r['name'], _class(r)) for r in rows]}")


_SECTION_HEAD = re.compile(rb"^=== context for .* ===$", re.M)
_FOOTER = re.compile(rb"\[~(\d+) tokens, (\d+) neighbors, degree=(\d+)\]")


def _scan_sections(payload: bytes) -> "dict[bytes, tuple[bytes, re.Match | None]]":
    """Each `=== context for … ===` section of a scan text payload: {its header line: (its
    bytes from that line up to its footer, or to the next section when it has none; its footer
    match)}."""
    heads = list(_SECTION_HEAD.finditer(payload))
    out: dict = {}
    for i, m in enumerate(heads):
        chunk = payload[m.start():heads[i + 1].start() if i + 1 < len(heads) else len(payload)]
        f = _FOOTER.search(chunk)
        out[m.group(0)] = (chunk[:f.start()] if f else chunk, f)
    return out


def test_withheld_payload_shows_no_empty_section_or_stale_footer():
    """bug-348 MEH-c1 (L298 (2), bsd-u1-c's P-D at rate 1): the payload shows no withhold.
    (1) A content-bundle section whose every entry was withheld is cut like a symbol section:
    no `=== context for` section is left with nothing between its header and its footer, and no
    `# refmatrix content matches` header is left with no section under it. (2) A footer that
    lost bytes counts only what is left after every cut, group labels included: against the
    same section of the rate-0 payload of the same prompt, its tokens are the base count less
    the removed bytes / 4 (`context.estimate_tokens`'s rate), never below 1."""
    with _scan_store(PLOVER) as root:
        base = Call(root, "scan_prompt", "ploverize flock", _sid("mc1-r0"))
        with rate(root, "1"):
            one = Call(root, "scan_prompt", "ploverize flock", _sid("mc1-r1"))
    shown = (f"\n--- rate 0 ---\n{base.stdout.decode('utf-8', 'replace')}"
             f"\n--- rate 1 ---\n{one.stdout.decode('utf-8', 'replace')}")
    assert b"# refmatrix content matches" in base.stdout, f"fixture: no content section{shown}"
    assert one.stage("held_out"), f"fixture: nothing withheld at rate 1{shown}"
    b_secs, o_secs = _scan_sections(base.stdout), _scan_sections(one.stdout)
    problems = []
    for head, (body, foot) in o_secs.items():
        if not [ln for ln in body.splitlines()[1:] if ln.strip()]:
            problems.append(f"(1) an empty section is left: {head.decode()!r}")
        if foot is None or head not in b_secs or b_secs[head][1] is None:
            continue
        b_body, b_foot = b_secs[head]
        removed = len(b_body) - len(body)
        want = max(1, int(b_foot.group(1)) - removed // 4) if removed else int(b_foot.group(1))
        if int(foot.group(1)) != want:
            problems.append(f"(2) {head.decode()!r}: footer {foot.group(0).decode()!r} with "
                            f"{removed} bytes removed, want ~{want} tokens (base "
                            f"{b_foot.group(0).decode()!r})")
    lines = one.stdout.decode("utf-8", "replace").splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("# refmatrix content matches"):
            nxt = next((x for x in lines[i + 1:] if x.strip()), "")
            if not nxt.startswith("=== context for"):
                problems.append(f"(1) the content header has no section under it: {ln!r}")
    assert not problems, "MEH-c1: " + "; ".join(problems) + shown


def _legend_and_row_codes(payload: bytes) -> "tuple[list[str], list[str]]":
    """(the `# legend`'s codes in order, the codes the S rows use in first-use order)."""
    lines = payload.decode("utf-8", "replace").splitlines()
    legend: "list[str]" = []
    if lines[:1] == ["# legend"]:
        for ln in lines[1:]:
            if not ln.strip():
                break
            legend.append(ln.split(" = ", 1)[0])
    used: "list[str]" = []
    for ln in lines:
        m = _S_ROW.match(ln)
        if not m:
            continue
        for cell in m.group(5).split():
            code = cell.split(":", 1)[0]
            if code not in used:
                used.append(code)
    return legend, used


def test_a_withheld_payload_has_the_legend_of_its_kept_rows():
    """Task 24.6 A1 (5), L298 (2): a rate-1 payload is one rate 0 could produce, so its
    `# legend` names exactly the codes its kept rows use, in first-use order, as rate 0's
    legend does for its rows. Planted twin: the rate-0 payload's legend has a code (the content
    section's `ct`) that no row left at rate 1 uses, so a legend kept as rendered fails."""
    with _scan_store(PLOVER) as root:
        base = Call(root, "scan_prompt", "ploverize flock", _sid("lg-r0"))
        with rate(root, "1"):
            one = Call(root, "scan_prompt", "ploverize flock", _sid("lg-r1"))
    shown = (f"\n--- rate 0 ---\n{base.stdout.decode('utf-8', 'replace')}"
             f"\n--- rate 1 ---\n{one.stdout.decode('utf-8', 'replace')}")
    b_legend, b_used = _legend_and_row_codes(base.stdout)
    assert b_legend and b_legend == b_used, f"twin: rate 0's legend is not its rows'{shown}"
    assert one.stage("held_out"), f"fixture: nothing withheld at rate 1{shown}"
    o_legend, o_used = _legend_and_row_codes(one.stdout)
    assert set(b_legend) - set(o_used), (
        f"fixture: every rate-0 code is still used at rate 1, so the twin plants nothing{shown}")
    assert o_legend == o_used, (
        f"L298 (2): the rate-1 legend {o_legend} is not its kept rows' codes {o_used}{shown}")


def test_withheld_entries_cut_their_kept_anchor_section():
    """L317 (bug-348's residue; L298 (2): a rate-1 payload looks like one rate 0 could
    produce): at rate 1 a symbol section whose kept pathless anchor (`ploverize`, a term
    concept, never eligible) lost every entry is cut whole, the way rate 0 drops a bundle whose
    rows were all shown earlier (`scan._drop_shown`). No section shows an anchor with no entries
    (under a footer or not); the anchor is retrieved but not delivered, and has no held_out row
    (it was never chosen). Planted twin: at rate 0 the same anchor is delivered with its
    entries."""
    with _scan_store(PLOVER) as root:
        base = Call(root, "scan_prompt", "ploverize flock", _sid("cs-r0"))
        with rate(root, "1"):
            one = Call(root, "scan_prompt", "ploverize flock", _sid("cs-r1"))
    shown = (f"\n--- rate 0 ---\n{base.stdout.decode('utf-8', 'replace')}"
             f"\n--- rate 1 ---\n{one.stdout.decode('utf-8', 'replace')}")
    anchor = ("ploverize", "concept")
    head = b"=== context for `ploverize` ==="
    b_secs, o_secs = _scan_sections(base.stdout), _scan_sections(one.stdout)
    # The planted twin: rate 0 delivers the anchor with its entries (task 24.6 R10, C7: S
    # has no footer; the entries are the section's non-anchor rows).
    assert head in b_secs, f"twin: no ploverize section{shown}"
    assert _s_entries(b_secs[head][0].decode("utf-8", "replace")), (
        f"twin: the rate-0 ploverize section has no entries{shown}")
    assert anchor in base.keys("delivered"), f"twin: rate 0 does not deliver {anchor}"
    assert one.stage("held_out"), f"fixture: nothing withheld at rate 1{shown}"
    problems = []
    for h_line, (body, _foot) in o_secs.items():
        chunk = body.decode("utf-8", "replace")
        if _s_anchor(chunk) is not None and not _s_entries(chunk):
            problems.append(f"{h_line.decode()!r} shows an anchor with no entries")
    if anchor in one.keys("delivered"):
        problems.append(f"{anchor} is delivered with no entries")
    if anchor in one.keys("held_out"):
        problems.append(f"{anchor} was never chosen but has a held_out row")
    if anchor not in one.keys("retrieved"):
        problems.append(f"{anchor} is not recorded as retrieved")
    # Rate 0 prints a tier header only above a section (it rides on the tier's first bundle),
    # so a header whose every section went goes too.
    lines = one.stdout.decode("utf-8", "replace").splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("# refmatrix context for prompt-mentioned symbols"):
            nxt = next((x for x in lines[i + 1:] if x.strip()), "")
            if not nxt.startswith("=== context for"):
                problems.append(f"a tier header has no section under it: {ln!r}")
    for e in one.stage("delivered"):
        span = one.stdout[e["offset_bytes"]:e["offset_bytes"] + e["bytes"]]
        if e["name"].encode() not in span:
            problems.append(f"the span of {e['name']!r} names {span!r}")
    assert not problems, "L317: " + "; ".join(problems) + shown


def _anchor_section(payload: bytes, name: str) -> "tuple[bytes, re.Match | None]":
    """The symbol section of `payload` whose anchor is `name` (a content section can carry the
    same `=== context for` line): its bytes up to its footer, and the footer match."""
    heads = list(_SECTION_HEAD.finditer(payload))
    for i, m in enumerate(heads):
        chunk = payload[m.start():heads[i + 1].start() if i + 1 < len(heads) else len(payload)]
        if _s_anchor(chunk.decode("utf-8", "replace")) == (name, "concept"):
            f = _FOOTER.search(chunk)
            return (chunk[:f.start()] if f else chunk), f
    return b"", None


PLOVER_RULE = "feedback_plover_rule"


def test_withheld_group_beside_a_kept_group_recounts_the_footer():
    """bug-348 MEH-c1 (L316, m3a's killing case): a section where one group empties and another
    keeps its entry. The `ploverize` anchor's RECALLS and REINFORCES groups hold a feedback
    memory (never withheld) and its GREP group the file's doc (withheld at rate 1, its label
    with it). The section keeps its footer, and that footer counts what is left: the rate-0
    count less every removed byte / 4, the GREP label and blank line included, and one
    neighbour less.

    Task 24.6 R10 (C7): S has no group labels and no footer. A "group" is a prose block (`#
    doc`, `# memory`), its label riding on its first entry: the `gr` row and the `# doc`
    block (label included) go, the `reca` / `rein` rows and the `# memory` block stay, and
    nothing is left to recount."""
    with _scan_store(PLOVER, memories=[(PLOVER_RULE, "feedback",
                                        "Feedback: keep plover notes short.")],
                     links=[("recalls", "ploverize", PLOVER_RULE),
                            ("reinforces", "ploverize", PLOVER_RULE)]) as root:
        base = Call(root, "scan_prompt", "ploverize", _sid("tg-r0"))
        with rate(root, "1"):
            one = Call(root, "scan_prompt", "ploverize", _sid("tg-r1"))
    shown = (f"\n--- rate 0 ---\n{base.stdout.decode('utf-8', 'replace')}"
             f"\n--- rate 1 ---\n{one.stdout.decode('utf-8', 'replace')}")
    (b_body, b_foot), (o_body, o_foot) = (_anchor_section(base.stdout, "ploverize"),
                                          _anchor_section(one.stdout, "ploverize"))

    def _cells(body: bytes) -> "set[str]":
        return {c.split(":", 1)[0] for _n, _k, cells in _s_rows(body.decode("utf-8", "replace"))
                for c in cells}

    def _blocks(body: bytes) -> "set[str]":
        return {m.group(1) for m in map(_S_BLOCK.match,
                                        body.decode("utf-8", "replace").splitlines()) if m}
    assert b_body and {"gr", "reca"} <= _cells(b_body) and {"doc", "memory"} <= _blocks(b_body), (
        f"fixture: no two-group ploverize section at rate 0{shown}")
    assert o_body and "gr" not in _cells(o_body) and "reca" in _cells(o_body), (
        f"fixture: the GREP group did not empty beside a kept group at rate 1{shown}")
    assert b_foot is None and o_foot is None, f"S prints no footer{shown}"
    assert _blocks(o_body) == {"memory"}, (
        f"MEH-c1: the emptied `# doc` block left its label, or the kept `# memory` block "
        f"went: {sorted(_blocks(o_body))}{shown}")
    lines = o_body.decode("utf-8", "replace").splitlines()
    for i, ln in enumerate(lines):
        if _S_BLOCK.match(ln):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            assert re.match(r"^#\d+ \S+$", nxt), f"MEH-c1: a block label with no entry: {ln!r}{shown}"


def test_held_out_arm_is_chosen_by_file():
    """L291 (1) B1: the arm is chosen by path, so a file's keys (its doc rows and its
    section-anchor concepts) never split across arms: at rate 0.1, over 12 files and 8
    sessions, every file's rows in a call are all delivered or all held out."""
    files = {f"pipit{i:02d}_notes.md": f"# Pipit{i:02d} notes\n\npipitize: the pipitize marsh "
             f"call {i}.\n" for i in range(12)}
    splits, seen = [], 0
    with _scan_store(files) as root:
        with rate(root, "0.1"):
            for n in range(8):
                c = Call(root, "scan_prompt", "pipitize marsh", _sid(f"b1s{n}"))
                arms: dict = {}
                for e in c.stage("delivered") + c.stage("held_out"):
                    f = _file_base(e.get("path"))
                    if f.startswith("pipit"):
                        arms.setdefault(f, set()).add(e["stage"])
                seen += len(arms)
                splits += [(n, f, sorted(a)) for f, a in arms.items() if len(a) > 1]
    assert seen >= 20, f"fixture: only {seen} file-calls observed"
    assert not splits, f"B1: a file's keys split across arms: {splits}"


def test_held_out_repeat_is_already_held():
    """L291 (2) B2 (probe P-B): a file withheld twice in one context and Read after: the first
    held-out row is `informed`, the second `already-held` -- exactly as a delivered file
    retrieved twice is classed."""
    files = {**PLOVER, "tern_notes.md": "# Tern notes\n\nternize: the ternize colony counts its "
             "nests.\n"}
    with _scan_store(files) as root:
        S = _sid("b2")
        calls = {}
        with rate(root, "1"):
            for k, pr in (("p1", "ploverize flock"), ("p2", "ploverize flock again")):
                _input(root, S, pr)
                calls[k] = Call(root, "scan_prompt", pr, S)
        for k, pr in (("t1", "ternize colony"), ("t2", "ternize colony again")):
            _input(root, S, pr)
            calls[k] = Call(root, "scan_prompt", pr, S)
        tool_call(root, S, "Read", {"file_path": str(root.parent / "corpus" /
                                                      "plover_notes.md")}, 1)
        tool_call(root, S, "Read", {"file_path": str(root.parent / "corpus" /
                                                      "tern_notes.md")}, 2)
    rep = _report_json(root)

    def classes(c: Call, base: str) -> set:
        return {_class(r) for r in rep["rows"] if r.get("query_id") == c.query_id
                and r.get("kind") == "doc" and _file_base(r.get("name")) == base}
    assert classes(calls["t1"], "tern_notes.md") == {"informed"}, "fixture: delivered arm"
    assert classes(calls["t2"], "tern_notes.md") == {"already-held"}, "fixture: delivered arm"
    assert classes(calls["p1"], "plover_notes.md") == {"informed"}, classes(calls["p1"], "plover_notes.md")
    assert classes(calls["p2"], "plover_notes.md") == {"already-held"}, (
        f"B2: the held-out repeat is {classes(calls['p2'], 'plover_notes.md')}, not already-held")


def test_global_items_are_never_held_out(uo):
    """L291 (6) S1: a scope=global memory is never withheld (D4: its rows go to the global
    file, which no project report reads): at rate 1 the per-prompt recall delivers it, and
    neither events file holds a held_out row for it."""
    from refmatrix import hub
    from refmatrix.store import Store
    root = uo["root"]
    g = h.global_root()
    assert str(g).startswith(os.environ["RMX_SANDBOX_ROOT"]), g
    name = "project_quokka_global"
    prompt = "quokka ledger reconcile"
    gs = Store(g)
    try:
        with gs.with_partition(hub.GLOBAL_PARTITION):
            gs.add_memory(name, f"global note: {prompt} weekly", mtype="project")
    finally:
        gs.close()
    with h.SandboxDaemon(g, RMX_PARTITION=hub.GLOBAL_PARTITION, RMX_NO_EMBED_WARMUP="1"):
        n_g = h.line_count(g / "recall-events.jsonl")
        base = Call(root, "prompt_recall", prompt, _sid("s1-r0"))
        assert name in base.named(), f"fixture: no global hit: {base.named()} {base.stderr[-400:]}"
        S = _sid("s1-r1")
        with rate(root, "1"):
            one = Call(root, "prompt_recall", prompt, S)
        grows = [e for e in h.jsonl(g / "recall-events.jsonl")[n_g:] if e.get("session") == S]
    assert name in one.named(), f"S1: the global memory was withheld: {one.named()}"
    held = [e for e in one.rows + grows if e.get("stage") == "held_out" and e["name"] == name]
    assert not held, f"S1: held_out rows for a global item: {held}"


def test_cue_failure_is_counted_on_the_row():
    """L291 (5) G4 (kills Y8) and (8) S3, the prompt recall's daemon leg: with the cue lookup's
    wait cut to 0 by its test knob (`RMX_CUE_LOOKUP_TIMEOUT_S`, read where the wait is), the call still
    prints its payload inside the generated `--timeout`, its rows carry an empty `cue`, and
    its query.log row carries `cue_error` naming the timeout. No real 5 s wait is sat out."""
    import rmx_sandbox
    from refmatrix import daemon as dm
    root = _build_store(memories={k: MEMORIES[k] for k in
                                  ("project_wombat_plan", "feedback_wombat_rule")},
                        corpus=_corpus)
    d = h.SandboxDaemon(root, RMX_RERANK="0", RMX_CUE_LOOKUP_TIMEOUT_S="0")
    try:
        d.wait_models_warm()
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        _wait_recall_delivers(root)
        c = Call(root, "prompt_recall", RECALL_PROMPT, _sid("g4"), RMX_CUE_LOOKUP_TIMEOUT_S="0")
        q = [r for r in h.jsonl(root / "query.log") if r.get("session") == c.session]
    finally:
        d.stop()
    assert c.stdout and c.stage("delivered"), f"fixture: the call delivered nothing {c.stderr[-400:]}"
    assert c.elapsed < GENERATED_TIMEOUT["prompt_recall"] + START_SLACK_S, c.elapsed
    assert len(q) == 1, f"fixture: {len(q)} query.log rows for the call"
    assert q[0].get("cue_error"), (
        f"G4/S3: the query.log row does not count the cue failure: "
        f"{ {k: v for k, v in q[0].items() if k != 'body'} }")
    assert all(e.get("cue") == [] for e in c.stage("delivered")), [e.get("cue") for e in c.rows]
    rmx_sandbox.remove_tree(root.parent)


# ---- L298: the overlap guard's real render, the cue helper thread, an emptied group's label ----

def test_attached_memory_keeps_its_withheld_anchor():
    """L298 (1) G3, kills Y4 (`withhold`'s overlap guard off): a section-anchor concept
    (`notes.md#_h1`, which has a path) with an attached same-named memory (`context.build_context` attaches `find_memory_any_partition(e.
    name)`, whose naming span is the anchor's own line). The memory is `feedback`, so it is
    never withheld; withholding the doc would cut the memory's line, so at rate 1 BOTH stay
    delivered, and every delivered span still names its item.

    Task 24.6 R10 (C7): in S the attached memory has its own row (`bd`) and its own prose
    entry, so the anchor's row is withheld alone (U1 withholds a ROW) and the memory's row and
    body stay delivered, each span still naming its item."""
    # The content match on the prompt's words anchors on the file's section concept
    # (`notes.md#_h1`), a path-bearing concept that goes with its file (L291 (1)); the memory
    # of the same name is attached to it.
    name = "notes.md#_h1"
    prompt = "gannetize dive depth"
    with _scan_store({"notes.md": "# Notes\n\ngannetize: the gannetize dive and its depth.\n"},
                     memories=[(name, "feedback", "Feedback: keep the notes short.")]) as root:
        base = Call(root, "scan_prompt", prompt, _sid("g3b-r0"))
        with rate(root, "1"):
            one = Call(root, "scan_prompt", prompt, _sid("g3b-r1"))
    want = {(name, "concept"), (name, "memory")}
    assert want <= base.keys("delivered"), (
        f"fixture: no doc anchor with its attached memory: {sorted(base.keys('delivered'))}")
    assert (name, "memory") in one.keys("delivered"), (
        f"G3: the attached memory was cut at rate 1: delivered "
        f"{sorted(one.keys('delivered'))}, held {sorted(one.keys('held_out'))}")
    assert (name, "concept") in one.keys("held_out"), (
        f"G3: the anchor's own row was not withheld: held {sorted(one.keys('held_out'))}")
    assert b"Feedback: keep the notes short." in one.stdout, (
        f"G3: the memory's body went with its anchor:\n{one.stdout.decode('utf-8', 'replace')}")
    for e in one.stage("delivered"):
        span = one.stdout[e["offset_bytes"]:e["offset_bytes"] + e["bytes"]]
        assert e["name"].encode() in span, (e["name"], span)


def test_withheld_group_drops_its_label(uo):
    """L298 (2), the M1 class: a scan group whose every entry was withheld drops its label. At
    rate 1 no group label (`GREP (unindexed — floor) (grep):`, `MENTIONED IN (mentions):` …) is
    left with no entry line under it."""
    root = uo["root"]
    base = Call(root, "scan_prompt", SCAN_PROMPT, _sid("lbl-r0"))
    with rate(root, "1"):
        one = Call(root, "scan_prompt", SCAN_PROMPT, _sid("lbl-r1"))
    assert one.stage("held_out"), "fixture: nothing withheld at rate 1"
    # task 24.6 R10 (C7): in S a group is a prose block, `# memory` / `# doc` / `# code`, whose
    # next line is its first `#<rank> <id>` entry.
    labels = 0
    for c, what in ((base, "fixture (rate 0)"), (one, "L298 (2)")):
        lines = c.stdout.decode("utf-8", "replace").splitlines()
        labels += sum(1 for ln in lines if _S_BLOCK.match(ln))
        empty = [ln for i, ln in enumerate(lines) if _S_BLOCK.match(ln)
                 and not (i + 1 < len(lines) and re.match(r"^#\d+ \S+$", lines[i + 1]))]
        assert not empty, f"{what}: group labels left with no entries: {empty}"
    assert labels, "fixture: no prose block label in either payload"


def test_cue_helper_never_waits_on_the_writer():
    """L298 (3): on a real held writer (C2's harness) and a store whose read snapshot lacks the
    recall's partition (so a read falls through to the writer under `_store_lock`), the
    `memory_recall` op's cue lookup gives `cue_error` within `RMX_CUE_LOOKUP_TIMEOUT_S`, and no
    helper thread is left waiting on the writer lock: while the op itself is queued on the
    lock, the daemon's thread dump (`kill -USR1`, bug-015's faulthandler) shows no frame of
    `use_observations.py`."""
    import signal
    import threading
    import rmx_sandbox
    from refmatrix import daemon as dm
    from refmatrix.store import Store
    from tests.held_writer import HeldWriterDaemon
    from tests.timing import wait_for
    root = _build_store(memories={"project_wombat_plan": MEMORIES["project_wombat_plan"]},
                        corpus=_corpus)
    try:
        part = "u1fresh"
        # The daemon snapshots at boot; with the debounced refresh off
        # (`RMX_SNAPSHOT_DEBOUNCE_MS=0`), a partition its write op creates after boot exists in
        # the writer only, so every read of it falls through to the writer under _store_lock.
        d = HeldWriterDaemon(root, flush_s=3600, RMX_CUE_LOOKUP_TIMEOUT_S="0.5",
                             RMX_SNAPSHOT_DEBOUNCE_MS="0")
        try:
            r = dm.call(root, "memory_add", {"name": "project_fresh_note",
                                             "content": "Wombatize plan notes, fresh.",
                                             "mtype": "project", "partition": part},
                        timeout=120, retries=0)
            assert r.get("ok"), f"fixture: memory_add into {part} failed: {r}"
            d.hold()
            snap = root / "catalog.read.duckdb"
            if snap.exists():
                import duckdb
                cp = root.parent / "snap-copy.duckdb"
                shutil.copy(snap, cp)
                con = duckdb.connect(str(cp), read_only=True)
                try:
                    names = {r[0] for r in con.execute("SELECT name FROM partitions").fetchall()}
                finally:
                    con.close()
                assert part not in names, f"fixture: the read snapshot already has {part}"
            box: dict = {}

            def _call():
                box["res"] = dm.call(root, "memory_recall", {
                    "query": "wombatize plan notes", "k": 5, "partition": part,
                    "cue_terms": ["wombatize", "plan"], "cue_timeout_s": 30.0},
                    timeout=180, retries=0)
            t = threading.Thread(target=_call, daemon=True)
            t.start()
            log = root.parent / "held-writer.stderr.log"

            def _op_queued() -> bool:
                n0 = log.stat().st_size if log.exists() else 0
                os.kill(d.pid, signal.SIGUSR1)
                time.sleep(0.3)
                text = log.read_text(errors="replace")[n0:]
                box["dump"] = text
                blocks = re.split(r"^(?=(?:Current thread|Thread) 0x)", text, flags=re.M)
                return any("in _op_memory_recall" in b and "embed" not in b
                           and "reply" not in b for b in blocks)
            wait_for(_op_queued, timeout=90, interval=0.5,
                     what="the memory_recall op to queue on the held writer lock")
            stuck = [b for b in re.split(r"^(?=(?:Current thread|Thread) 0x)", box["dump"],
                                         flags=re.M) if "use_observations.py" in b]
            d.release()
            t.join(120)
        finally:
            d.stop()
        assert not stuck, (
            "L298 (3): a cue helper thread is still waiting after its reply timed out:\n"
            + "\n".join(b[:1200] for b in stuck))
        res = box.get("res") or {}
        body = res.get("result") if isinstance(res.get("result"), dict) else res
        assert res.get("ok") and body.get("cue_error"), f"no cue_error in the reply: {res}"
    finally:
        rmx_sandbox.remove_tree(root.parent)


# ---- task 24.2a AC-3, AC-4 (R4, R9, d7): the scan and the recall as verbs under a mod caller ----
#
# `rmx_scan_prompt` (engine, read) is `scan-prompt`'s body behind a verb: the prompt is the
# `text` parameter (the CLI's `--text` option), `session` is required, the result is
# `{"text", "blocks": [{"block_id", "block_sha", "text"}], "warnings"}`. d7: under a caller whose
# `hook_event == "UserPromptSubmit"` the verb IS the push the CLI hook is: the capture record
# and the U1 hold-out run (the emitters live in the verb layer, once); with no `hook_event` it
# is a pull and writes neither. Run in-process against the module's served store.

def _capture_lines(root: Path) -> int:
    d = root / "injection-capture"
    return sum(h.line_count(p) for p in d.glob("capture-*.jsonl")) if d.is_dir() else 0


def _scan_verb(root: Path, session: str, **caller_kw) -> dict:
    from refmatrix import verbs
    args = {"text": SCAN_PROMPT, "session": session}
    if caller_kw:
        with verbs.caller(session=session, in_host=True, **caller_kw):
            return verbs.VERBS["rmx_scan_prompt"].run(root, args)
    return verbs.VERBS["rmx_scan_prompt"].run(root, args)


def test_scan_prompt_verb_returns_the_bytes_the_cli_prints_and_pushes_only_as_a_push(
        uo, monkeypatch):
    """AC-3 (R4, d7). On the served fixture store: (1) the verb's `text` is the bytes
    `scan-prompt --format text` prints for the same prompt and session (one trailing newline
    aside), with `blocks` entries of `{block_id, block_sha, text}` and a `warnings` list; (2)
    under `caller(hook_event="UserPromptSubmit", invocation="mod")` with the store's hold-out
    rate at 1 it writes ONE capture record and withholds an eligible item (the held text is
    shorter, and `held_out` rows carry the session); (3) with no `hook_event` it writes no capture
    record and withholds nothing, whatever the rate. HEAD: no `rmx_scan_prompt` verb."""
    root = uo["root"]
    monkeypatch.setenv("RMX_RERANK", "0")
    monkeypatch.delenv("RMX_INJECTION_CAPTURE", raising=False)
    sid = _sid("verb-scan")
    cli = h.run_rmx(["scan-prompt", "--format", "text", "--text", SCAN_PROMPT], root=root,
                    input="", timeout=180, RMX_RERANK="0", RMX_INVOCATION_SOURCE="internal",
                    RMX_SESSION=sid)
    assert cli.returncode == 0 and cli.stdout.strip(), f"fixture: the CLI printed {cli.stderr!r}"
    ev = root / "recall-events.jsonl"
    psid = _sid("verb-scan-push")
    with rate(root, "1"):
        # The control, which runs at HEAD: the SHELL hook for the push's session (the arm is
        # sticky per session) withholds an item and writes one capture record; the verb's push
        # must do exactly that.
        n_cap, n_ev = _capture_lines(root), h.line_count(ev)
        hook = h.run_rmx(["scan-prompt", "--format", "text", "--text", SCAN_PROMPT], root=root,
                         input="", timeout=180, RMX_RERANK="0", RMX_INVOCATION_SOURCE="hook",
                         RMX_SESSION=psid)
        assert hook.returncode == 0, hook.stderr[-600:]
        ctl = [e for e in h.jsonl(ev)[n_ev:]
               if e.get("session") == psid and e.get("stage") == "held_out"]
        assert ctl and _capture_lines(root) == n_cap + 1, (
            f"fixture: the shell hook held out {len(ctl)} item(s) and wrote "
            f"{_capture_lines(root) - n_cap} capture record(s)")
        assert len(hook.stdout) < len(cli.stdout), "fixture: the held item is still printed"

        pull = _scan_verb(root, sid)
        assert pull["text"].rstrip("\n") == cli.stdout.rstrip("\n"), "verb text != CLI stdout"
        assert isinstance(pull["warnings"], list) and pull["blocks"], pull
        assert all(set(b) == {"block_id", "block_sha", "text"} for b in pull["blocks"]), \
            pull["blocks"]
        n_cap, n_ev = _capture_lines(root), h.line_count(ev)
        again = _scan_verb(root, _sid("verb-scan-pull"), invocation="mod")
        assert again["text"] == pull["text"], "a pull (no hook_event) was thinned"
        assert _capture_lines(root) == n_cap, "a pull wrote a capture record"
        assert not [e for e in h.jsonl(ev)[n_ev:] if e.get("stage") == "held_out"], \
            "a pull held an item out"
        n_ev = h.line_count(ev)
        pushed = _scan_verb(root, psid, invocation="mod", hook_event="UserPromptSubmit")
        assert _capture_lines(root) == n_cap + 1, "a push did not write exactly one capture record"
        held = [e for e in h.jsonl(ev)[n_ev:]
                if e.get("session") == psid and e.get("stage") == "held_out"]
        assert {(e["name"], e["kind"]) for e in held} == {(e["name"], e["kind"]) for e in ctl}, (
            "the push withheld another set of items than the shell hook did")
        assert pushed["text"].rstrip("\n") == hook.stdout.rstrip("\n"), "push text != hook text"


def test_prompt_recall_under_a_mod_caller_emits_prompt_recall_events(uo, monkeypatch):
    """AC-4 (R9): `rmx_memory_recall(query=..., trigger="prompt", session=S)` under
    `caller(session=S, invocation="mod", in_host=True)` emits its events on the `prompt_recall`
    channel with `invocation == "mod"` and the caller's session. HEAD: `trigger` and `session`
    fall into `**internal`, the channel is inferred (`recall`) and the invocation is not `mod`."""
    from refmatrix import verbs
    root = uo["root"]
    monkeypatch.setenv("RMX_RERANK", "0")
    ctl = Call(root, "prompt_recall", RECALL_PROMPT, _sid("verb-recall-ctl"))
    assert ctl.rows and {e.get("channel") for e in ctl.rows} == {"prompt_recall"}, (
        f"fixture: the shell hook's recall wrote {len(ctl.rows)} rows: {ctl.stderr[-400:]}")
    sid = _sid("verb-recall")
    ev = root / "recall-events.jsonl"
    n0 = h.line_count(ev)
    with verbs.caller(session=sid, invocation="mod", in_host=True):
        res = verbs.VERBS["rmx_memory_recall"].run(
            root, {"query": RECALL_PROMPT, "k": 5, "trigger": "prompt", "session": sid})
    assert res.get("memories"), f"fixture: the recall returned nothing: {res}"
    rows = [e for e in h.jsonl(ev)[n0:] if e.get("session") == sid]
    assert rows, "the call wrote no recall events for the caller's session"
    assert {(e.get("channel"), e.get("invocation")) for e in rows} == {("prompt_recall", "mod")}, \
        sorted({(e.get("channel"), e.get("invocation")) for e in rows})


def test_prompt_recall_under_a_mod_caller_writes_the_rows_the_cli_writes(uo, monkeypatch):
    """AC-11 (L425 (1), 24.6 d4): the recall PUSH carries its whole channel on the mod path. Under
    `caller(invocation="mod", hook_event="UserPromptSubmit")` with `trigger="prompt"`,
    `rmx_memory_recall` writes what the generated `memory recall --stdin-json --pack` hook writes
    for the same prompt in the same session (the arm is sticky per session): the SAME recall rows
    per stage (`retrieved`, `delivered`, `held_out`), the same hold-out (rate 1), the `cue` of each
    delivered row (`cue_n`, ids) and ONE capture record. With no `hook_event` the verb is a pull
    and writes no capture (the guard half; U1's pull rule). HEAD: `_RecallCall` holds the
    hold-out arm, the cue and the capture record; the verb emits only the events."""
    from refmatrix import verbs
    root = uo["root"]
    monkeypatch.setenv("RMX_RERANK", "0")
    monkeypatch.delenv("RMX_INJECTION_CAPTURE", raising=False)
    sid = _sid("verb-recall-push")
    ev = root / "recall-events.jsonl"
    args = {"query": RECALL_PROMPT, "k": 12, "scope": "both", "pack": True, "trigger": "prompt",
            "session": sid}
    with rate(root, "1"):
        n_cap = _capture_lines(root)
        shell = Call(root, "prompt_recall", RECALL_PROMPT, sid)
        assert shell.stage("delivered") or shell.stage("held_out"), (
            f"fixture: the shell hook's recall wrote no row: {shell.stderr[-400:]}")
        assert _capture_lines(root) == n_cap + 1, "fixture: the shell hook wrote no capture record"

        # a pull (no hook_event) writes no capture and holds nothing out
        n_cap, n_ev = _capture_lines(root), h.line_count(ev)
        with verbs.caller(session=sid, invocation="mod", in_host=True):
            pull = verbs.VERBS["rmx_memory_recall"].run(root, dict(args))
        assert pull.get("memories"), f"fixture: the pull returned nothing: {pull}"
        assert _capture_lines(root) == n_cap, "a pull wrote a capture record"
        assert not [e for e in h.jsonl(ev)[n_ev:] if e.get("stage") == "held_out"], \
            "a pull held an item out"

        n_cap, n_ev = _capture_lines(root), h.line_count(ev)
        with verbs.caller(session=sid, invocation="mod", in_host=True,
                          hook_event="UserPromptSubmit"):
            verbs.VERBS["rmx_memory_recall"].run(root, dict(args))
        verb_rows = [e for e in h.jsonl(ev)[n_ev:] if e.get("session") == sid]
        verb_cap = _capture_lines(root) - n_cap

    def shape(rows):
        return {st: {(e["name"], e["kind"]) for e in rows if e.get("stage") == st}
                for st in ("retrieved", "delivered", "held_out")}

    def cues(rows):
        return {(e["name"], e.get("cue_n"), tuple(sorted(e.get("cue") or [])))
                for e in rows if e.get("stage") in ("delivered", "held_out")}

    shell_shape, verb_shape = shape(shell.rows), shape(verb_rows)
    assert verb_cap == 1 and shell_shape == verb_shape, (
        f"hold-out, cue and capture rows differ: cli 1 capture, verb {verb_cap}; stages "
        f"cli { {k: len(v) for k, v in shell_shape.items()} } verb "
        f"{ {k: len(v) for k, v in verb_shape.items()} }")
    assert shell_shape["held_out"], "fixture: the rate-1 hook held nothing out"
    assert cues(shell.rows) == cues(verb_rows), (
        f"the cue differs: cli {sorted(cues(shell.rows))} verb {sorted(cues(verb_rows))}")
    assert any(e.get("cue") for e in verb_rows), "the verb's rows carry no cue ids"
    assert {e.get("arm") for e in shell.rows if e.get("stage") in ("delivered", "held_out")} == \
        {e.get("arm") for e in verb_rows if e.get("stage") in ("delivered", "held_out")}
