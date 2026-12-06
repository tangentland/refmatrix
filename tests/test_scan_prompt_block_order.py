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
    """Task 24.6 A1 (2): the scan's content budget is derived, the command's 9,500 less the
    overflow line's cap less the curator line's cap; with the overflow line (printed outside
    the content budget) the prompt command's channels still sum to the command budget."""
    chans = hb.HOOK_COMMAND_CHANNELS["scan_cmd"]
    assert sum(hb.CHANNEL_BUDGET_BYTES[c] + hb.CHANNEL_OUTSIDE_BYTES.get(c, 0)
               for c in chans) == 9_500
    assert hb.CHANNEL_BUDGET_BYTES["scan_prompt"] == 9_500 - 512 - 500 == 8_488
    assert OVERFLOW_LINE_BYTES == hb.SCAN_OVERFLOW_LINE_BYTES
    assert hb.budget("scan_prompt") == 8_488 or os.environ.get(hb.ENV_VAR)


# A store whose full scan render is over the scan's content budget: five named identifiers, ten
# notes each with twelve hit lines, so every section fills its byte admission.
_SUM_IDS = ["widget_registry", "ledger_codec", "harbor_index", "lantern_cache", "closet_store"]
_SUM_PROMPT = f"how do {' '.join(_SUM_IDS)} relate"


def test_the_prompt_command_prints_at_most_its_budget_with_scan_overflow_and_curator(request):
    """Task 24.6 A1 (2), through the entry point: the GENERATED UserPromptSubmit scan command
    (`rmx scan-prompt` then `rmx curator status`), run as the hook runs it on a store whose scan
    overflows and a curator spool past its line's cap, prints the scan's content (at most its
    derived budget), the `+N more` overflow line and the curator line, and the whole stdout is
    at most the command budget, 9,500 B."""
    from refmatrix import gmd_curator
    from tests import task21_1_support as h
    os.environ.pop("REFMATRIX_ROOT", None)
    base = Path(rmx_sandbox.short_root("sum.")).resolve()
    request.addfinalizer(lambda: shutil.rmtree(base, ignore_errors=True))
    proj = base / "proj"
    docs = proj / "docs"
    docs.mkdir(parents=True)
    for n in _SUM_IDS:
        for i in range(10):
            body = "\n\n".join(f"Line {j} of {n} note {i}: the {n} table keeps every row it was "
                                f"handed, in the order the caller handed it over, and says so."
                                for j in range(12))
            (docs / f"{n}-{i}.md").write_text(_doc(i, body).replace(f"id: doc-{i}",
                                                                   f"id: {n}-{i}"),
                                              encoding="utf8")
    root = proj / ".refmatrix"
    s = Store(root)
    s.init()
    try:
        ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True,
                         memory_mtype_default="test/doc")
        s.flush_fragments()
    finally:
        s.close()
    gmd_curator.write_spool(root, [str(proj / "docs" / f"sum_change_{i:02d}_with_a_long_name.md")
                                   for i in range(40)])
    cmd = h.generated_cmd(root, "UserPromptSubmit", "rmx scan-prompt")
    assert "rmx curator status" in cmd, f"fixture: the scan command runs no curator: {cmd[:300]}"
    r = h.run_hook_bytes(cmd, root=root, cwd=proj, envelope={
        "session_id": "", "prompt": _SUM_PROMPT, "hook_event_name": "UserPromptSubmit",
        "cwd": str(proj), "transcript_path": ""})
    assert r.returncode == 0, r.stderr[-1500:]
    out = r.stdout.decode("utf-8")
    lines = out.rstrip("\n").splitlines()
    cur = [i for i, ln in enumerate(lines) if ln.startswith("curator-queue: ")]
    assert cur, f"fixture: no curator line:\n{out[-800:]}\n{r.stderr[-800:]!r}"
    more = [i for i, ln in enumerate(lines) if _MORE.match(ln)]
    assert more and more[-1] == cur[0] - 1, (
        f"fixture: the scan was not cut (no `+N more` line before the curator line):\n"
        f"{out[-1500:]}")
    over = lines[more[-1]]
    content = out[:out.index(over)]
    assert len(content.encode("utf-8")) <= hb.CHANNEL_BUDGET_BYTES["scan_prompt"], (
        len(content.encode("utf-8")))
    assert len((over + "\n").encode("utf-8")) <= OVERFLOW_LINE_BYTES, len(over)
    assert len((lines[cur[0]] + "\n").encode("utf-8")) <= hb.CHANNEL_BUDGET_BYTES["curator_status"]
    assert len(r.stdout) <= hb.HOOK_COMMAND_BUDGET_BYTES, (
        f"the prompt command printed {len(r.stdout)} B, over its {hb.HOOK_COMMAND_BUDGET_BYTES} B")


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
    # task 24.6 R10 (C7): the S form opens with its `# legend`; the first section follows it
    body = out.lstrip()
    if body.startswith("# legend\n"):
        body = body.split("\n\n", 1)[1].lstrip()
    assert body.startswith("# refmatrix content matches for prompt"), out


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
    # task 24.6 R10 (C7, q3): the `+N more` overflow line is outside the byte budget, under
    # its own cap; the content before it is at most `cap` bytes
    lines = out.rstrip("\n").splitlines()
    if lines and _MORE.match(lines[-1]):
        assert len(lines[-1].encode("utf-8")) <= OVERFLOW_LINE_BYTES, lines[-1]
        out = out[: out.rindex(lines[-1])]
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


# ---- task 24.6 R10, AC-13 (red-246): the scan's relational block, labeled sparse rows ----------
#
# L479 (relational-context-form-2026-12): each scan section renders as S, in the VERB, so the hook's
# `rmx scan-prompt` and `rmx_scan_prompt` inject the same bytes (the guard in test_use_observations
# holds that equality). Pinned where the spec leaves a form open (red-246's notes, issues 1-6):
#   - a `# legend` line, then one `<code> = <text>` line per cell code the rows use; the caller
#     code's text names "a caller", the callee code's "a callee" (the spec's own example is
#     `cr = calls the anchor (a caller)`);
#   - a row is one line `#<rank> <id> [<kind>] [@<path>] <cell>... n=<cells>`, a cell is `code` or
#     `code:value` (`L<n>`, `w<x>`);
#   - a block labelled by kind is a line `# memory` / `# doc` / `# code` and the prose under it;
#   - the overflow is the LAST line, `+N more: rmx context <id> ...`, outside the byte budget and
#     under its own cap of OVERFLOW_LINE_BYTES.

OVERFLOW_LINE_BYTES = 512
_ROW = re.compile(r"^#(\d+) (\S+) \[(\w+)\](?: @(\S+))?((?: [A-Za-z][\w-]*(?::[\w.]+)?)*) n=(\d+)$")
_CELL = re.compile(r"^[a-z]{1,4}(?::(?:L\d+|w[\d.]+))?$")
_MORE = re.compile(r"^\+(\d+) more: rmx context (.+)$")


def _rows(out: str) -> "list[dict]":
    rows = []
    for ln in out.splitlines():
        m = _ROW.match(ln)
        if m:
            rows.append({"rank": int(m.group(1)), "id": m.group(2), "kind": m.group(3),
                         "path": m.group(4), "cells": m.group(5).split(), "n": int(m.group(6)),
                         "line": ln})
    return rows


def _legend(out: str) -> "dict[str, str]":
    lines = out.splitlines()
    at = next((i for i, ln in enumerate(lines) if ln.startswith("# legend")), None)
    assert at is not None, "no '# legend' line in the scan text"
    legend = {}
    for ln in lines[at + 1:]:
        m = re.match(r"^(\S+) = (.+)$", ln)
        if not m:
            break
        legend[m.group(1)] = m.group(2)
    return legend


GRAPH_PROMPT = "how does route_request pick a worker"


@pytest.fixture
def graph(tmp_path):
    """`route_request` (the anchor) with two callers and one callee, each a code unit that carries
    a snippet; stored as the ingest passes write a call (`caller_entity --calls--> callee_concept`,
    then `derive_called_by`), the shape tests/test_context.py::_call_graph uses."""
    os.environ.pop("REFMATRIX_ROOT", None)
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ents, cons = {}, {}
    for n in ("route_request", "alpha_caller", "beta_caller", "gamma_callee"):
        ents[n] = s.upsert_entity("code", f"mod.py::{n}", path="/mod.py",
                                  tldr=f"SNIPPET-{n} body of def {n}")
        cons[n] = s.upsert_entity("concept", n)
    items = [("defines", cons[n], ents[n], 1.0) for n in ents]
    items += [("calls", cons["route_request"], ents["alpha_caller"], 1.0),
              ("calls", cons["route_request"], ents["beta_caller"], 1.0),
              ("calls", cons["gamma_callee"], ents["route_request"], 1.0)]
    s.bulk_link(items)
    s.derive_called_by()
    s.flush_fragments()
    yield s
    s.close()


def test_a_symbol_section_is_a_legend_and_labeled_sparse_rows(graph):
    """AC-13, R10: a named function's section is a legend and labeled sparse rows: one row per
    entity in bundle rank (`#<rank> <id> [<kind>] @<path>`), its non-empty cells only (a cell
    names its code, nothing is read by position) and the row total `n=<cells>`; the legend holds
    exactly the codes the rows use; no row holds a snippet. HEAD: the scan renders `render_text`'s
    prose (`=== context for ... ===`): `AssertionError: no '# legend' line in the scan text`."""
    out = scan_prompt(graph, GRAPH_PROMPT, composite=False)
    legend = _legend(out)
    rows = _rows(out)
    assert rows, f"no `#<rank> <id> [<kind>]` row in the scan text:\n{out[:1500]}"
    used = {c.split(":")[0] for r in rows for c in r["cells"]}
    assert used == set(legend), f"the legend {sorted(legend)} is not the codes the rows use {sorted(used)}"
    for r in rows:
        assert r["n"] == len(r["cells"]), r["line"]
        assert all(_CELL.match(c) for c in r["cells"]), f"a cell is not `code[:value]`: {r['line']}"
        assert "SNIPPET-" not in r["line"], f"prose in a row: {r['line']}"
    assert [r["rank"] for r in rows] == sorted(r["rank"] for r in rows) and rows[0]["rank"] == 1
    ids = {r["id"] for r in rows}
    assert {"mod.py::alpha_caller", "mod.py::beta_caller"} <= ids, ids   # `rmx context <id>` names
    assert any(r["path"] for r in rows), "no row carries its `@<path>`"


@pytest.mark.parametrize("anchor", ["concept"])
def test_the_legend_reads_each_relation_from_the_anchor(graph, anchor):
    """AC-13, R10 (the direction table bug-549 fixed): the anchor's CALLERS carry the caller code
    and its CALLEES the callee code, read from the anchor, never from the stored linkage's name.
    The spec's second leg (`code` anchor) has no entry point here: a scan prompt resolves its
    symbols to CONCEPTS (`scan.match_concepts`), so a code unit is a row of a concept section and
    never an anchor (notes, issue 5). HEAD: `AssertionError: no '# legend' line in the scan text`."""
    out = scan_prompt(graph, GRAPH_PROMPT, composite=False)
    legend = _legend(out)
    caller = [c for c, text in legend.items() if "caller" in text]
    callee = [c for c, text in legend.items() if "callee" in text]
    assert len(caller) == 1 and len(callee) == 1, f"the legend names no caller/callee code: {legend}"
    cells = {r["id"]: {c.split(":")[0] for c in r["cells"]} for r in _rows(out)}
    for fn in ("alpha_caller", "beta_caller"):
        got = cells.get(f"mod.py::{fn}")
        assert got is not None and caller[0] in got and callee[0] not in got, (fn, got, legend)
    got = cells.get("mod.py::gamma_callee")
    assert got is not None and callee[0] in got and caller[0] not in got, ("gamma_callee", got, legend)


def _kind_block(out: str, kind: str) -> str:
    lines = out.splitlines()
    at = next((i for i, ln in enumerate(lines) if re.match(rf"^# {kind}(?:\s|$)", ln)), None)
    if at is None:
        return ""
    body = []
    for ln in lines[at + 1:]:
        if ln.startswith("# ") or ln.startswith("=== ") or _MORE.match(ln):
            break
        body.append(ln)
    return "\n".join(body)


def test_prose_stays_out_of_the_rows_in_a_block_labelled_by_kind(store):
    """AC-13, R10: a row never holds a snippet or a body; per section, after its rows, a block
    labelled by kind (`# memory`, `# doc`, `# code`) carries the top-ranked ones. HEAD: the scan
    renders prose inline: `AssertionError: no block labelled 'memory', 'doc' or 'code'`."""
    out = scan_prompt(store, PROMPT, composite=False)
    kinds = [k for k in ("memory", "doc", "code") if _kind_block(out, k).strip()]
    assert kinds, f"no block labelled 'memory', 'doc' or 'code':\n{out[:1500]}"
    rows = _rows(out)
    assert rows, "no rows"
    sentences = ["holds every widget", "rebuilt nightly by the scheduler", "holds common things"]
    for r in rows:
        for sentence in sentences:
            assert sentence not in r["line"], f"a body sentence in a row: {r['line']}"
    block = "\n".join(_kind_block(out, k) for k in kinds)
    assert any(s in block for s in sentences), f"no body in the labelled block: {block[:800]}"
    # the rows come first: a kind block is after the first row of its section
    first_block = min(out.find(f"# {k}") for k in kinds)
    assert out.find(rows[0]["line"]) < first_block, "a kind block precedes the first row"


@pytest.fixture
def store_mb(tmp_path):
    """The block-order store with multibyte bodies: 600 two-byte characters under each memory's
    name, so a stop counting characters (or `len // 4`) admits twice what a byte budget does."""
    os.environ.pop("REFMATRIX_ROOT", None)
    docs = tmp_path / "docs"
    docs.mkdir()
    for i, b in enumerate(BODIES):
        (docs / f"doc-{i}.md").write_text(_doc(i, b + " " + "é" * 600), encoding="utf8")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True, memory_mtype_default="test/doc")
    yield s
    s.close()


def test_the_stops_count_bytes_and_rows_past_the_budget_are_named_by_id(store_mb):
    """AC-13, R10 (bug-552, q3): every stop counts UTF-8 BYTES against the channel's budget: the
    content (everything before the overflow line) is at most `max_bytes` bytes whatever the
    characters; the rows and sections past it are named by id in ONE last line `+N more: rmx
    context <id> ...`, outside the budget under its own small cap, never dropped unsaid: `N` is
    the number of rows the cap cut. HEAD: the cap's trailer is `[+N block(s) omitted by
    --max-bytes N]`: `AssertionError: no '+N more' line naming the cut rows`."""
    full = scan_prompt(store_mb, PROMPT, composite=False)
    cap = int(len(full.encode("utf-8")) * 0.55)
    out = scan_prompt(store_mb, PROMPT, composite=False, max_bytes=cap)
    last = out.rstrip("\n").splitlines()[-1]
    m = _MORE.match(last)
    assert m, f"no '+N more' line naming the cut rows; the last line is {last!r}"
    content = out[: out.rindex(last)]
    assert len(content.encode("utf-8")) <= cap, (
        f"the content is {len(content.encode('utf-8'))} bytes, over its {cap} B budget")
    assert len(last.encode("utf-8")) <= OVERFLOW_LINE_BYTES, f"the overflow line is {len(last)} B"
    full_ids = [r["id"] for r in _rows(full)]
    kept = [r["id"] for r in _rows(content)]
    cut = [i for i in full_ids if i not in kept]
    assert kept and cut, f"fixture: the cap {cap} kept {len(kept)} and cut {len(cut)} of {len(full_ids)} rows"
    assert int(m.group(1)) == len(cut), f"N is {m.group(1)}, the cap cut {len(cut)} rows: {cut}"
    named = [t.strip("…,") for t in m.group(2).split() if t.strip("…,")]
    assert named and set(named) <= set(cut), f"the line names {named}, not (a prefix of) the cut {cut}"
    assert named == cut[:len(named)], "the cut rows are named in rank order"


@pytest.fixture
def store_long_ids(tmp_path):
    """Forty memories whose ids are 65 bytes each and all name `widget_registry`: a cut that
    keeps a few rows cuts a dozen, and the ids it cuts are more than OVERFLOW_LINE_BYTES long
    together, so the overflow line has to be truncated to hold its cap (0920-B3: every other
    fixture cut so few short ids that the cap never bound)."""
    os.environ.pop("REFMATRIX_ROOT", None)
    docs = tmp_path / "docs"
    docs.mkdir()
    for i in range(40):
        name = f"widget-registry-note-{i:02d}-" + "x" * 36
        (docs / f"{name}.md").write_text(
            f'---\ngmd: "0.1"\nid: {name}\ntitle: "T{i}"\ntags: [t]\n'
            f'metadata: {{node_type: memory, type: test/doc}}\n---\n\n# T{i} {{#root}}\n\n'
            f'The widget_registry note {i} holds widgets.\n', encoding="utf8")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True, memory_mtype_default="test/doc")
    yield s
    s.close()


@pytest.mark.parametrize("cap", [300, 450, 600])
def test_the_overflow_line_holds_its_cap_when_the_cut_ids_overflow_it(store_long_ids, cap):
    """0920-B3, AC-13, R10 (bsd-pattern-test-sized-below-its-property): the cut rows' ids are
    longer together than the overflow line's cap, so the line names a rank-order PREFIX of them
    under OVERFLOW_LINE_BYTES (the printer's newline included), ends `\u2026`, and `N` still counts
    every cut row. Mutant M7 (`OVERFLOW_LINE_BYTES * 100` in `scan._overflow_line`, bsd-0920's
    `1b998a4f`) passes every other cap assertion in this file because their cut ids all fit;
    here it prints every cut id: `AssertionError: the overflow line is <n> B, over its 512 B cap`."""
    prompt = "how does widget_registry work"
    full = scan_prompt(store_long_ids, prompt, composite=False)
    out = scan_prompt(store_long_ids, prompt, composite=False, max_bytes=cap)
    last = out.rstrip("\n").splitlines()[-1]
    m = _MORE.match(last)
    assert m, f"no '+N more' line naming the cut rows; the last line is {last!r}"
    content = out[: out.rindex(last)]
    full_ids = [r["id"] for r in _rows(full)]
    kept = [r["id"] for r in _rows(content)]
    cut = [i for i in full_ids if i not in kept]
    assert int(m.group(1)) == len(cut), f"N is {m.group(1)}, the cap cut {len(cut)} rows"
    # the fixture's point: the ids it cut do not fit one capped line, or the cap is untested
    ids_bytes = sum(len(i.encode("utf-8")) + 1 for i in cut)
    assert ids_bytes > OVERFLOW_LINE_BYTES, (
        f"fixture: the {len(cut)} cut ids are {ids_bytes} B together, they fit the {OVERFLOW_LINE_BYTES} B cap")
    assert len((last + "\n").encode("utf-8")) <= OVERFLOW_LINE_BYTES, (
        f"the overflow line is {len((last + chr(10)).encode('utf-8'))} B, over its "
        f"{OVERFLOW_LINE_BYTES} B cap")
    assert last.endswith(" \u2026"), f"the truncated line does not end `\u2026`: {last[-40:]!r}"
    named = [t for t in m.group(2).split() if t != "\u2026"]
    assert 0 < len(named) < len(cut), f"the line names {len(named)} of {len(cut)} cut ids"
    assert named == cut[:len(named)], "the cut rows are named in rank order"


def _capture_records(root: Path, session: str) -> "list[dict]":
    d = root / "injection-capture"
    out = []
    for p in sorted(d.glob("capture-*.jsonl")) if d.is_dir() else []:
        out += [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]
    return [r for r in out if r.get("session") == session]


def test_a_held_out_row_is_withheld_and_the_capture_names_its_span():
    """AC-13, R10: U1's hold-out withholds a ROW and 31.5's capture records its span as today.
    On a served store holding one doc, at rate 0 the scan lists the doc as a row and its delivered
    event's span is that row's bytes; at rate 1 the hook's text has no row, no `@<path>` and no
    mention of the withheld file, a `held_out` row names it, and the ONE capture record of the call
    is the payload's own bytes with the withheld item named in no block. HEAD: the scan is prose,
    so the doc has no S row: `AssertionError: no S row for the held-out item`."""
    from tests.test_use_observations import PLOVER, Call, _scan_store, _sid, rate
    with _scan_store(PLOVER) as root:
        base = Call(root, "scan_prompt", "ploverize flock", _sid("s-r0"))
        sid1 = _sid("s-r1")
        with rate(root, "1"):
            one = Call(root, "scan_prompt", "ploverize flock", sid1)
        caps = _capture_records(root, sid1)
    text0 = base.stdout.decode("utf-8", "replace")
    row = next((r for r in _rows(text0) if "plover_notes.md" in r["id"] + (r["path"] or "")), None)
    assert row is not None, f"no S row for the held-out item in the rate-0 text:\n{text0[:1500]}"
    spans = [(e["offset_bytes"], e["bytes"]) for e in base.stage("delivered")
             if e.get("name") and "plover_notes.md" in e["name"]]
    assert spans, f"fixture: the doc has no delivered event: {base.keys('delivered')}"
    # Several rows can name one file: its concept row from the content match, the same id as a
    # section's anchor row, and its doc row from the grep floor (green-246 #open 1). Each
    # delivered span is held to a row of its OWN item, found by the event's name, not to the
    # first row that mentions the file (lead-246, bug-561).
    own_rows: dict = {}
    for r in _rows(text0):
        if "plover_notes.md" in r["id"] + (r["path"] or ""):
            own_rows.setdefault(r["id"], []).append(r)
    for e in base.stage("delivered"):
        if not (e.get("name") and "plover_notes.md" in e["name"]):
            continue
        off, n = e["offset_bytes"], e["bytes"]
        mine = own_rows.get(e["name"], [])
        assert mine, f"no S row whose id is the delivered item {e['name']!r}: {sorted(own_rows)}"
        span = base.stdout[off:off + n]
        assert any(r["line"].encode() in span
                   or span.decode("utf-8", "replace").startswith(f"#{r['rank']} ") for r in mine), (
            f"the delivered span is not a row of its own item ({e['name']!r}): {span!r}")

    text1 = one.stdout.decode("utf-8", "replace")
    assert one.stage("held_out"), "fixture: nothing was withheld at rate 1"
    assert "plover_notes.md" not in text1, f"the withheld file is still named:\n{text1[:1500]}"
    assert not [r for r in _rows(text1) if "plover_notes.md" in r["line"]]
    assert len(caps) == 1, f"expected ONE capture record for the call, received {len(caps)}"
    assert caps[0]["payload_bytes"] == len(one.stdout), (caps[0]["payload_bytes"], len(one.stdout))
    named = {n for b in caps[0]["blocks"] for n in b.get("names", [])}
    assert not [n for n in named if "plover_notes.md" in n], named


def test_the_overflow_line_a_scan_printed_runs_as_printed():
    """Task 24.6 A3 (1): the overflow line keeps RED's form, `+N more: rmx context <id> <id> …`,
    and runs as printed: what follows `+N more: `, given to `bash -c` exactly as the CLI's
    `rmx scan-prompt` printed it, exits 0 and prints each id's context in turn, each anchored on
    the entity the id names (a grep-floor row's id, an unindexed file, gets the ranked grep over
    it). The fixture puts an id with shell metacharacters on the line (a
    memory named `closet note (draft)`, printed escaped), so an id the shell would split or
    choke on fails here."""
    import shutil
    from refmatrix.context import row_id_decode
    from tests import task21_1_support as h
    os.environ.pop("REFMATRIX_ROOT", None)
    base = Path(rmx_sandbox.short_root("ovl.")).resolve()
    try:
        proj = base / "proj"
        docs = proj / "docs"
        docs.mkdir(parents=True)
        for i, b in enumerate(BODIES):
            (docs / f"doc-{i}.md").write_text(_doc(i, b), encoding="utf8")
        root = proj / ".refmatrix"
        s = Store(root)
        s.init()
        try:
            ingest_gmd_paths(s, sorted(docs.glob("*.md")), as_memory=True,
                             memory_mtype_default="test/doc")
            m = s.add_memory(name="closet note (draft)", content="the common closet keeps a draft",
                             mtype="feedback")
            s.link("mentions", s.add_concept("closet"), m)
            s.flush_fragments()
        finally:
            s.close()
        scan = h.run_rmx(["scan-prompt", "--no-composite", "--max-bytes", "1000", "--text", PROMPT],
                         root=root, cwd=proj)
        assert scan.returncode == 0, scan.stderr[-1500:]
        line = scan.stdout.rstrip("\n").splitlines()[-1]
        m = _MORE.match(line)
        assert m, f"fixture: the scan printed no overflow line:\n{scan.stdout[-1500:]}"
        assert "closet%20note%20%28draft%29" in line, f"fixture: no escaped id on the line: {line}"
        cmd = line.split(": ", 1)[1]
        ids = [t for t in m.group(2).split() if t != "…"]
        r = h.run_hook(cmd, root=root, cwd=proj)
        assert r.returncode == 0, f"`{cmd}` exited {r.returncode}: {r.stderr[-1500:]}"
        heads = re.findall(r"^=== context for `(.*)` ===$", r.stdout, re.M)
        assert heads == [row_id_decode(i) for i in ids], (
            f"`{cmd}` printed sections for {heads}, not for each id in turn {ids}")
        # An entity row's id anchors its context on that entity; a grep-floor row (`gr`, an
        # unindexed file) names no entity, and its context is the ranked grep over it.
        # (the cut rows' cells are read from the same scan uncapped: the capped one cut them)
        whole = h.run_rmx(["scan-prompt", "--no-composite", "--max-bytes", "100000", "--text",
                           PROMPT], root=root, cwd=proj)
        assert whole.returncode == 0, whole.stderr[-1500:]
        floor = {row["id"] for row in _rows(whole.stdout)
                 if row["cells"][0].split(":")[0] == "gr"}
        assert set(ids) - floor, f"fixture: only grep-floor ids on the line: {ids}"
        chunks = re.split(r"^=== context for .* ===$", r.stdout, flags=re.M)[1:]
        unanchored = [i for i, c in zip(ids, chunks) if i not in floor and "\nanchor: " not in c]
        assert not unanchored, f"ids that resolved to no entity: {unanchored}\n{r.stdout[-1500:]}"
    finally:
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.parametrize("ids,comp,want", [
    (["a" * 600, "b"], False, "+2 more"),
    (["a" * 600], True, "+1 more: rmx focus composite"),
    ([], True, "+0 more: rmx focus composite"),
    (["a" * 490, "b"], False, "+2 more: rmx context " + "a" * 490),
    (["a" * 300, "b" * 300], False, "+2 more: rmx context " + "a" * 300 + " …"),
], ids=["first-id-too-long", "first-id-too-long-composite", "composite-only",
        "first-id-fits-its-marker-does-not", "second-id-cut"])
def test_an_overflow_line_never_prints_ellipsis_without_an_id_before_it(ids, comp, want):
    """bug-569 (bsd-0920 M2): when no id fits the line, `rmx context …` was printed and run, so
    `rmx context` queried `…` as a symbol. `…` follows at least one id; with none the line is the
    count (and the composite's own command). Every shape stays under the line's cap, and the
    cases run the real `_overflow_line` the scan prints through."""
    from refmatrix.scan import _overflow_line
    line = _overflow_line(ids, comp)
    assert line == want, f"{line[:120]!r} ... {line[-60:]!r}"
    assert len((line + "\n").encode("utf-8")) <= OVERFLOW_LINE_BYTES, len(line)
    assert not re.search(r"rmx context( ;|$)", line), f"`rmx context` with no id: {line[-80:]!r}"


def test_a_scan_whose_first_cut_id_is_longer_than_the_line_prints_no_lone_ellipsis(tmp_path):
    """bug-569, through the scan: a memory named past the overflow line's cap ranks first among
    the cut rows (the cap leaves room for the header rows only), so the line cannot name any id.
    It prints the count alone: no `rmx context`, no `…`, one line under its cap. HEAD printed
    `+N more: rmx context …`."""
    os.environ.pop("REFMATRIX_ROOT", None)
    s = Store(tmp_path / ".refmatrix")
    s.init()
    try:
        m = s.add_memory(name="widget_registry_" + "x" * 600,
                         content="widget_registry long note about the common closet",
                         mtype="feedback")
        s.link("mentions", s.add_concept("widget_registry"), m)
        for i in range(3):
            n = s.add_memory(name=f"note{i}", content="widget_registry note", mtype="feedback")
            s.link("mentions", s.add_concept("widget_registry"), n)
        s.flush_fragments()
        out = scan_prompt(s, PROMPT, composite=False, max_bytes=400)
    finally:
        s.close()
    last = out.rstrip("\n").splitlines()[-1]
    assert re.fullmatch(r"\+\d+ more", last), f"fixture or fix: the last line is {last[:160]!r}"
    assert "…" not in last and "rmx context" not in last, last


@pytest.mark.parametrize("args,heads", [(["…"], []), (["alpha", "…"], ["alpha"])],
                         ids=["lone-ellipsis", "ellipsis-after-an-id"])
def test_rmx_context_never_queries_the_overflow_lines_ellipsis(args, heads):
    """bug-569: `rmx context …` (what a line with no room for any id ran) printed `=== context
    for `…` ===` and queried the grep backstop for it. A `…` argument is said on stderr and
    skipped, alone or last; the ids before it still print, and the exit is 0."""
    from tests import task21_1_support as h
    os.environ.pop("REFMATRIX_ROOT", None)
    base = Path(rmx_sandbox.short_root("ell.")).resolve()
    try:
        proj = base / "proj"
        proj.mkdir()
        root = proj / ".refmatrix"
        s = Store(root)
        s.init()
        s.close()
        r = h.run_rmx(["context", *args], root=root, cwd=proj)
        assert r.returncode == 0, r.stderr[-1500:]
        got = re.findall(r"^=== context for `(.*)` ===$", r.stdout, re.M)
        assert got == heads, f"`rmx context {' '.join(args)}` printed sections for {got}"
        assert "the overflow line had no room for more ids" in r.stderr, r.stderr[-800:]
    finally:
        shutil.rmtree(base, ignore_errors=True)
