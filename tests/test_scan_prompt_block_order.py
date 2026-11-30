"""scan-prompt puts the most precise block first, keeps each header with its body, and gets
the 9.5k command budget.

Why (the user, 2026-11-15: "fix the scan-prompt ordering right now" / "make sure the 9.5k
constraint is added with it"): in session 070141d0 nearly every scan-prompt output ended
`[+N block(s) omitted by --max-bytes 4499]`. The cap kept the FIRST blocks: the keyword
content-match bundle (built from every prompt word, stopwords included) and the bare header of
the symbol section, and dropped the bundles for the identifiers the prompt actually named. The
command budget was 0.9 x the measured 10,000-unit harness cap with scan-prompt given only 4,500 B
of the 9,000. Order now: bundles for identifier-shaped tokens the prompt names → the content
matches → the other matched concepts (plain words, PPR expansions) → the composite. A header is
part of its section's block, so the budget never keeps a header without its body.
"""
from __future__ import annotations

import os
import re

import pytest

from refmatrix import hook_budget as hb
from refmatrix.ingest_gmd import ingest_gmd_paths
from refmatrix.scan import _PROMPT_STOPWORDS, scan_prompt
from refmatrix.store import Store
import json
import shutil
import subprocess
import time
from pathlib import Path
import rmx_sandbox
from refmatrix import stm as stm_mod
from refmatrix.composite import build_topic_composite
from devbin import dev_bin, dev_env

PROMPT = "how does widget_registry relate to the common closet"


def _doc(i: int, body: str) -> str:
    return (f'---\ngmd: "0.1"\nid: doc-{i}\ntitle: "D{i}"\ntags: [t]\n'
            f'metadata: {{node_type: memory, type: test/doc}}\n---\n\n# D{i} {{#root}}\n\n'
            f'{body}\n')


BODIES = [
    "The widget_registry holds every widget; see widget_registry for the table.",
    "widget_registry is rebuilt nightly by the scheduler.",
    "The common closet holds common things, common common common.",
    "Another common note about the closet and common words.",
]


@pytest.fixture
def store(tmp_path):
    os.environ.pop("REFMATRIX_ROOT", None)
    docs = tmp_path / "docs"
    docs.mkdir()
    for i, b in enumerate(BODIES):
        (docs / f"doc-{i}.md").write_text(_doc(i, b), encoding="utf8")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True,
                     memory_mtype_default="test/doc")
    yield s
    s.close()


# ---- the 9.5k budget ---------------------------------------------------------------------

def test_command_budget_is_095_of_the_measured_cap():
    assert hb.HOOK_CAP_UNITS == 10_000
    assert hb.HOOK_COMMAND_BUDGET_BYTES == 9_500


def test_scan_cmd_gets_the_whole_9500():
    chans = hb.HOOK_COMMAND_CHANNELS["scan_cmd"]
    assert sum(hb.CHANNEL_BUDGET_BYTES[c] for c in chans) == 9_500
    assert hb.CHANNEL_BUDGET_BYTES["scan_prompt"] == 9_000
    assert hb.budget("scan_prompt") == 9_000 or os.environ.get(hb.ENV_VAR)


# ---- the order ---------------------------------------------------------------------------

def test_the_named_identifier_bundle_comes_before_the_content_matches(store):
    out = scan_prompt(store, PROMPT, composite=False)
    ident = out.find("=== context for `widget_registry` ===")
    content = out.find("content matches for prompt")
    assert ident != -1, out
    assert content != -1, out
    assert ident < content, out


def test_plain_word_bundles_come_after_the_content_matches(store):
    out = scan_prompt(store, PROMPT, composite=False)
    plain = out.find("=== context for `closet` ===")
    content = out.find("content matches for prompt")
    assert plain != -1 and content != -1, out
    assert content < plain, out


def test_a_prompt_with_no_identifier_keeps_the_content_matches_first(store):
    out = scan_prompt(store, "the common closet", composite=False)
    assert out.lstrip().startswith("# refmatrix content matches for prompt"), out


# ---- the budget keeps whole sections ------------------------------------------------------

_HEADER = re.compile(r"^# refmatrix (content matches for prompt|context for )", re.M)


def _headers_have_bodies(out: str) -> bool:
    """Every section header is followed by a `=== context for` line before the next header,
    the omission trailer, or the end."""
    lines = out.splitlines()
    for i, ln in enumerate(lines):
        if _HEADER.match(ln):
            rest = lines[i + 1:]
            for nxt in rest:
                if nxt.startswith("=== context for"):
                    break
                if _HEADER.match(nxt) or nxt.startswith("# [+"):
                    return False
            else:
                return False
    return True


@pytest.mark.parametrize("cap", [400, 700, 1000, 1400, 2000])
def test_the_budget_never_keeps_a_header_without_its_body(store, cap):
    out = scan_prompt(store, PROMPT, composite=False, max_bytes=cap)
    assert len(out.encode("utf-8")) <= cap
    assert _headers_have_bodies(out), out


def test_a_tight_budget_keeps_the_named_identifier_first(store):
    full = scan_prompt(store, PROMPT, composite=False)
    cap = full.find("content matches for prompt") + 120   # room for the first section only
    out = scan_prompt(store, PROMPT, composite=False, max_bytes=max(cap, 600))
    assert "=== context for `widget_registry` ===" in out, out


# ---- the content header names the terms, not the stopwords ---------------------------------

def test_the_content_header_lists_no_stopwords(store):
    out = scan_prompt(store, PROMPT, composite=False)
    m = re.search(r"^# refmatrix content matches for prompt: (.*)$", out, re.M)
    assert m, out
    terms = [t.strip() for t in m.group(1).split(",")]
    assert terms, out
    assert not [t for t in terms if t.lower() in _PROMPT_STOPWORDS], terms


# ---- folded from test_scanorder_r2_l120.py: scan-prompt order fix, ch-bsd r1 fold (ruling L120): REDs for S1, S2, S3 and M1. 

REPO = Path(__file__).resolve().parents[1]
DEV_BIN = dev_bin()

LONG_WORDS = ["implementation", "architecture", "measurements", "relationships"]
IDENTS = ["widget_registry", "scan-prompt", "KeyError", "bug-241", "src/pkg/widget.py"]

P_LONG = ("Please review the implementation and architecture of widget_registry; "
          "follow-up on daemon measurements and relationships")
P_IDENTS = "why does scan-prompt raise KeyError for bug-241 in src/pkg/widget.py and widget_registry"
P_HYPHEN = ("check scan-prompt against the implementation architecture measurements "
            "relationships daemon")

# Plain words are central (every doc mentions them); each identifier is peripheral.
BODIES_scanorder_r2_l120 = [
    "The widget_registry implementation keeps every widget; architecture notes.",
    "Implementation architecture measurements relationships daemon overview.",
    "Daemon measurements and relationships across the implementation architecture.",
    "Architecture relationships implementation measurements daemon daemon.",
    "More implementation, architecture, measurements, relationships and the daemon.",
    "A KeyError in scan-prompt was bug-241; see src/pkg/widget.py.",
]
# Concepts the GMD body pass does not mint (hyphenated, path, mixed case): added explicitly,
# each linked to the one doc that names it.
EXPLICIT = {"scan-prompt": 5, "bug-241": 5, "src/pkg/widget.py": 5, "KeyError": 5}


@pytest.fixture
def env():
    base = Path(rmx_sandbox.short_root("sco.")).resolve()
    proj = base / "proj"
    docs = proj / "docs"
    docs.mkdir(parents=True)
    for i, b in enumerate(BODIES_scanorder_r2_l120):
        (docs / f"doc-{i}.md").write_text(_doc(i, b), encoding="utf8")
    root = proj / ".refmatrix"
    s = Store(root)
    s.init()
    ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True,
                     memory_mtype_default="test/doc")
    for name, i in EXPLICIT.items():
        cid = s.add_concept(name)
        ent = s.get_entity("memory", f"doc-{i}")
        assert ent is not None, f"no memory row doc-{i}"
        s.link("mentions", cid, ent.id)
    s.flush_fragments()
    c = {"s": s, "root": root, "proj": proj}
    try:
        yield c
    finally:
        if c["s"] is not None:
            c["s"].close()
        shutil.rmtree(base, ignore_errors=True)


_SYM_HDR = re.compile(r"^# refmatrix context for prompt-mentioned symbols: (.*)$", re.M)
_BUNDLE = re.compile(r"^=== context for `([^`]+)` ===$", re.M)


def _tier1(out: str) -> "list[str]":
    """Names in the tier-1 header: the first symbol header, when it precedes the content
    matches (or there are none)."""
    m = _SYM_HDR.search(out)
    if not m:
        return []
    content = out.find("# refmatrix content matches for prompt")
    if content != -1 and content < m.start():
        return []
    return [t.strip().lower() for t in m.group(1).split(",")]


# ---- S1 ---------------------------------------------------------------------------------


def test_s1_long_plain_words_are_not_placed_in_tier_1(env):
    out = scan_prompt(env["s"], P_LONG, composite=False, max_concepts=10)
    tier1 = _tier1(out)
    assert "widget_registry" in tier1, f"fixture: widget_registry not in tier 1: {tier1}\n{out}"
    plain = [w for w in LONG_WORDS if w in tier1]
    assert not plain, (f"plain long words placed in tier 1 ahead of the content matches: "
                       f"{plain} (tier 1: {tier1})")


def test_s1_guard_real_identifiers_are_placed_in_tier_1(env):
    out = scan_prompt(env["s"], P_IDENTS, composite=False, max_concepts=10)
    tier1 = _tier1(out)
    missing = [i for i in IDENTS if i.lower() not in tier1]
    assert not missing, f"identifiers missing from tier 1: {missing} (tier 1: {tier1})\n{out}"


def _ring(root: Path, refs: "list[str]", session: str = "sess") -> None:
    s = stm_mod.Stm(root, session)
    s.record("input", " ".join(refs), refs=refs)
    s.record("tool", "again " + " ".join(refs), refs=refs)


@pytest.mark.parametrize("refs", [
    ["implementation", "e.g", "architecture"],
    ["measurements", "t.repla", "relationships"],
    ["implementation", "architecture", "relationships"],
    ["p.read", "e.g", "measurements"],
], ids=["long+e.g", "long+t.repla", "long-only", "dotted-fragments"])
def test_s1_a_topic_grounded_only_by_fragments_or_long_words_is_not_emitted(tmp_path, refs):
    root = tmp_path / ".refmatrix"
    _ring(root, refs)
    out = build_topic_composite(None, root, expand=False, session="sess")
    assert out == "", f"topic {refs} was emitted as grounded:\n{out}"


@pytest.mark.parametrize("ident", ["widget_registry", "bug-241", "KeyError", "src/pkg/a.py"])
def test_s1_guard_a_topic_with_a_real_identifier_is_emitted(tmp_path, ident):
    root = tmp_path / ".refmatrix"
    _ring(root, [ident, "implementation", "architecture"])
    out = build_topic_composite(None, root, expand=False, session="sess")
    assert ident in out, f"a topic holding {ident} was not emitted:\n{out}"


# ---- S2 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("prompt,ident", [(P_HYPHEN, "scan-prompt"), (P_LONG, "widget_registry")],
                         ids=["scan-prompt", "widget_registry"])
def test_s2_a_named_identifier_survives_the_ppr_cut_and_comes_first(env, prompt, ident):
    out = scan_prompt(env["s"], prompt, composite=False)          # max_concepts=5
    # A name with a space is the content bundle (its ref is the candidate bag), not a concept.
    bundles = [b.lower() for b in _BUNDLE.findall(out) if " " not in b]
    assert ident.lower() in bundles, (
        f"the named identifier {ident!r} was cut before ordering; bundles: {bundles}\n"
        f"headers: {_SYM_HDR.findall(out)}")
    assert bundles[0] == ident.lower(), f"{ident!r} is not the first bundle: {bundles}"


# ---- S3 / M1 helpers ------------------------------------------------------------------------

COMP_MARK = "# STM topic composite"
GROUNDED = ["parser.py", "lexer_table", "token_stream"]


SCAN_PROMPT = "what does the daemon implementation do"


def _scan(env, **kw) -> str:
    return scan_prompt(env["s"], SCAN_PROMPT, composite=True, composite_root=env["root"], **kw)


# ---- S3 ---------------------------------------------------------------------------------


def test_s3_a_composite_the_cap_dropped_is_delivered_when_there_is_room(env):
    _ring(env["root"], GROUNDED)
    sections = scan_prompt(env["s"], SCAN_PROMPT, composite=False)
    assert sections, "fixture: no sections"
    cap = len(sections.encode("utf-8")) + 80          # sections + trailer, not the composite
    capped = _scan(env, max_bytes=cap)
    assert COMP_MARK not in capped, f"fixture: the cap did not drop the composite:\n{capped}"
    again = _scan(env)
    assert COMP_MARK in again, (
        "the composite dropped by the byte cap was marked sent and is suppressed as "
        f"unchanged on the next prompt with room:\n{again[-1500:]}")


# ---- M1 ---------------------------------------------------------------------------------


def _event_commands() -> "list[tuple[str, dict, str]]":
    """(event, stdin envelope, command) for every command the generated config binds to
    PreCompact and to SessionStart `compact|clear`."""
    from refmatrix.hooks import _claude_hook_block
    block = _claude_hook_block(Path("/nonexistent/.refmatrix"))["hooks"]
    out = []
    for entry in block.get("PreCompact", []):
        for h in entry["hooks"]:
            out.append(("PreCompact", {"hook_event_name": "PreCompact", "trigger": "manual"},
                        h["command"]))
    for entry in block.get("SessionStart", []):
        if set(entry.get("matcher", "").split("|")) >= {"compact"}:
            for h in entry["hooks"]:
                out.append(("SessionStart", {"hook_event_name": "SessionStart",
                                             "source": "compact"}, h["command"]))
    return out


def _cli_scan(run_env: dict, proj: Path) -> str:
    """The hook's scan path: `rmx scan-prompt` (composite on, every turn) through the real CLI,
    which reads through the daemon's store."""
    r = subprocess.run([str(DEV_BIN / "rmx"), "scan-prompt", "--composite-every", "1",
                        "--max-tokens", "2000", "--text", SCAN_PROMPT],
                       capture_output=True, text=True, cwd=proj, env=run_env, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def test_m1_an_unchanged_composite_is_delivered_again_after_compaction(env):
    home = Path(os.environ["HOME"])
    for shadow in (home / "bin" / "rmx", home / ".local" / "bin" / "rmx"):
        assert not shadow.exists(), f"{shadow} would shadow the dev rmx in the hook PATH"
    _ring(env["root"], GROUNDED)
    env["s"].close()
    env["s"] = None
    run_env = {**dev_env(), "REFMATRIX_ROOT": str(env["root"]),
               "RMX_INVOCATION_SOURCE": "eval",
               # The session the envelope names; a live hook resolves it from its pid pointer.
               "RMX_SESSION": "sess",
               "PATH": f"{DEV_BIN}:{os.environ.get('PATH', '')}"}
    r = subprocess.run([str(DEV_BIN / "rmx"), "daemon", "start", "--no-watch"],
                       capture_output=True, text=True, env=run_env, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    try:
        for _ in range(120):
            if list(env["root"].glob("*.sock")):
                break
            time.sleep(0.5)
        first = _cli_scan(run_env, env["proj"])
        assert COMP_MARK in first, f"fixture: no composite on the first call:\n{first}"
        assert COMP_MARK not in _cli_scan(run_env, env["proj"]), (
            "fixture: an unchanged composite was re-sent")
        cmds = _event_commands()
        assert any(e == "PreCompact" for e, _, _ in cmds), cmds
        assert any(e == "SessionStart" for e, _, _ in cmds), cmds
        ran = []
        for event, envelope, cmd in cmds:
            payload = {"session_id": "sess", "cwd": str(env["proj"]),
                       "transcript_path": str(env["proj"] / "t.jsonl"), **envelope}
            h = subprocess.run(["bash", "-c", cmd], input=json.dumps(payload), text=True,
                               capture_output=True, cwd=env["proj"], env=run_env, timeout=180)
            ran.append((event, cmd.split("; ")[-1], h.returncode, h.stderr[-200:]))
        again = _cli_scan(run_env, env["proj"])
    finally:
        subprocess.run([str(DEV_BIN / "rmx"), "daemon", "stop"], capture_output=True,
                       text=True, env=run_env, timeout=120)
    assert COMP_MARK in again, (
        "after PreCompact + SessionStart compact the unchanged composite is still "
        f"suppressed; hook commands run (event, command, rc, stderr tail): {ran}")
