#!/usr/bin/env python3
"""Score main-loop discovery calls against the per-prompt injection (task 31.5 S0b).

Why (the user, 2026-11-15): "one way for us to score context relevance is if it reduces your
usage of grep & other similar commands". The 31.5 capture records every block the scan-prompt
and recall hooks delivered, dropped or never built; the transcript records what the agent then
searched for and fetched. This script joins the two and gives each discovery call one class
(`#r0b-3-table`), then the per-kind rows of `#r1-1-table` and the band of `#r1-2-table`. Built
ahead of row 14 as POP row SC (L297 (1), queued by L338); the labelling, the window's reading
and S2-S3 stay row 14's. ADR 0007 `#primer` and I1.h read its PRIMER figures.

Inputs are paths on the command line, never found by a walk (`#r0b-1-body`): capture day files
(`--capture`), transcripts (`--transcript`, the live ones or the measurement archive's), the
PRIMER (`--primer`), `recall-events.jsonl` for U1's `held_out` rows (`--events`), labels
(`--labels`), the project root (`--project-root`) and an output directory (`--out`). The
output directory is refused when git would track it or when it sits under a directory holding
a `.refmatrix/` (an untracked directory under a watch root is still ingested;
`feedback_generated_data_off_watched_tree`). Standard library plus two shared helpers:
`refmatrix.shell_calls.calls` (the one command segmenter, L297 (3)) and
`refmatrix.scan.is_identifier_shaped` (the one target classifier, `#r0b-2-rules`).

No text leaves (`#ac-0b-5`, `feedback_no_raw_prompts_in_public_repo`): every file written and
every line printed holds counts, rates, ids and hashes. The one exception is `--show-missed`,
which prints the `nowhere` targets on the terminal and writes them nowhere.

Output files (in `--out`)
-------------------------
- `summary.json`: THE CONTRACT. I1.i's review verb reads it and never runs this script (L338,
  I1.i Q1 = a). `tests/test_score_injection_blocks.py::test_the_summary_format_is_pinned` pins
  its keys; a change to them bumps `v` and amends I1.i in the same commit.
- `calls.jsonl`: one row per scored main-loop discovery call (ids and classes only); `sub`
  numbers the calls of one Bash line, which share its tool use id.
- `candidates.jsonl`: the label candidates (`followed`, `reply`, `ignored`) with their pair ids
  and whether the seeded draw sampled them. Labellers write `{"pair": id, "label": L}` rows to a
  file given back with `--labels`.

The summary file, `format` "rmx-injection-score-summary", `v` 1
---------------------------------------------------------------
One JSON object with exactly these top-level keys:

- `format`, `v`: the format name and version.
- `generated_by`: `{"script": "scripts/score-injection-blocks.py"}`.
- `inputs`: `{"capture_files", "transcript_files", "events_files", "labels_files",
  "primer_file", "input_sha256"}`: counts, whether a PRIMER was given, one sha256 over the
  input files' sha256s (sorted), so a re-run on the same inputs is checkable (`#ac-1-4`).
- `join`: `{"records", "records_in_scope", "records_other_channel", "joined",
  "joined_by_text", "joined_by_time_only", "records_unjoined", "hooks", "hooks_unjoined",
  "hooks_before_capture", "malformed_lines", "join_rate"}`. Every unjoined record is counted,
  both ways (`#ac-0b-4`); `hooks_before_capture` is the part of `hooks_unjoined` older than
  the first capture record (the capture had not started), and `join_rate` is
  `joined / records_in_scope`.
- `window`: `{"prompts", "prompts_joined", "sessions", "segments", "segments_20plus"}`: a
  segment runs from a session start or a `compact_boundary` to the next (Q108 = a).
- `calls`: `{"main_loop", "discovery", "search", "fetch", "sidechain_skipped", "by_class",
  "lag_bands", "overlap"}`; `by_class` maps each class of `CLASSES` seen to its call count.
- `primer`: the figures ADR 0007 `#primer` and I1.i R6 read:
  - `classified`: discovery calls with a class in `CLASSIFIED` (every exclusion removed);
  - `uncovered`, `primer_only`, `nowhere`: calls (`uncovered` = `primer_only` + `nowhere`);
  - `primer_only_share`: `primer_only` / `classified` (null when `classified` is 0), the
    share of discovery calls only the PRIMER could have served;
  - `nowhere_targets`: the count of distinct targets nothing delivered and the PRIMER does
    not hold (the names are printed only by `--show-missed`);
  - `uncovered_by_target`: `{"path": n, "identifier": n}`;
  - `primer_file`: whether a PRIMER file was read (false: `primer_only` is 0 by absence).
- `kinds`: one entry per kind of `KINDS`, each `{"bytes", "prompts", "repetition", "use",
  "ignored", "avoidable", "overlap", "band"}` (`#r1-1-table`; the band of `#r1-2-table`,
  `{"row": 1-7 | null, "band", "shrink", "U", "A", "reason"}`).
- `ignored`: the `ignored` finding (`#r0b-4`): candidates, the draw, labels by sub-case and per
  session.
- `labels`: `{"files", "rows", "applied", "unknown_pair", "invalid"}`.
- `regimes`: per regime (`rmx_version`, or `no-capture` for prompts with no joined record,
  then `@<instant label>` after each `--instant`), the `#r0b-6` counts with per-session rows:
  discovery, search, fetch and agent calls per prompt, `delivered_share` (scorable calls whose
  target was delivered; for `no-capture`, was in the hooks' stdout) and `previewed_bytes`
  (stdout minus the harness's `content`).
- `constants`: every number this script reads a rate or a band with.

Run: `.venv-eval/bin/python scripts/score-injection-blocks.py --project-root <root>
--out <scratch dir> --capture <day file>... --transcript <file>... --primer <PRIMER.md>
[--events <recall-events.jsonl>] [--labels <labels.jsonl>] [--instant LABEL=ISO]...
[--show-missed]`. Exit 0 on a report, 2 on a refused output directory or an unreadable input.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO / "src") not in sys.path:
    sys.path.insert(0, str(_REPO / "src"))

from refmatrix.scan import is_identifier_shaped  # noqa: E402
from refmatrix.shell_calls import calls as shell_calls  # noqa: E402

FORMAT = "rmx-injection-score-summary"
FORMAT_V = 1
KINDS = ("symbol_named", "content", "symbol_other", "composite", "recall")
CLASSES = ("self_found", "followed", "ignored", "held_out", "avoidable", "avoidable_unverified",
           "uncovered", "unscorable", "required", "prompt_named", "out_of_project",
           "no_capture")
CLASSIFIED = ("self_found", "followed", "ignored", "held_out", "avoidable",
              "avoidable_unverified", "uncovered")
LAG_BANDS = ("0", "1-3", "4-6", "7+")
RATE_LAG_MAX = 6                 # the rates read lag 0-6; 7+ is reported only (`#r0b-3-lag`)
LABEL_CAP = 150                  # `#r0b-5`: all candidates up to 150 per kind, else a draw
SEED_FOLLOWED = 3151
SEED_IGNORED = 3150
USE_LABELS = ("CAUSED", "INFORMED")                      # L53: bands read CAUSED + INFORMED
FOLLOWED_LABELS = ("CAUSED", "INFORMED", "CONSISTENT", "UNRELATED")
IGNORED_LABELS = ("re-verified", "unread", "stale", "answer-absent", "unjudgeable")
MOVES_TO_UNCOVERED = ("stale", "answer-absent")
JOIN_WINDOW_S = 30.0
Z95 = 1.959964
BAND_MIN_ND = 80
BAND_MIN_NX = 40
CUT_AT = 0.05
KEEP_OVER = 0.15
SEGMENT_MIN = 20
DELIVERED = ("delivered", "delivered_hook_only")
DROPPED_TEXT = ("dropped_bytes", "dropped_tokens")
NOT_BUILT = "not_built"
SCAN_CHANNELS = {"scan-prompt": "scan_prompt", "recall": "prompt_recall"}
IN_SCOPE_CHANNELS = ("scan_prompt", "prompt_recall")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
AGENT_TOOLS = ("Agent", "Task")
MCP_READ = ("context", "query", "search", "memory_recall", "graph", "locate", "where",
            "neighbors")
MCP_NAME_KEYS = ("query", "name", "symbol", "q", "pattern", "text", "selector", "concept")
GREP_VALUE_OPTS = {"-e", "-f", "-m", "-A", "-B", "-C", "-d", "-D", "-g", "-t", "-T", "-M",
                   "-j", "--regexp", "--file", "--glob", "--type", "--type-not",
                   "--max-count", "--context", "--after-context", "--before-context",
                   "--include", "--exclude", "--exclude-dir"}
HEAD_VALUE_OPTS = {"-n", "-c"}
RMX_SEARCH_VERBS = ("context", "query", "search", "neighbors", "where", "locate")
_TOKEN_RE = re.compile(r"[\w./:~-]+")
_LINE_SUFFIX_RE = re.compile(r"(:\d+)+$")
_STRIP = ".,;:!?()[]{}<>\"'`*"
_REDIRECT_RE = re.compile(r"^(\d*|&)(>>?|<<?<?|>&|<&)(.*)$")


# ---------------------------------------------------------------------------------------------
# Intervals and bands (`#r1-2`)


def wilson(k: float, n: float, z: float = Z95) -> "tuple[float, float]":
    """Wilson 95% interval of k successes in n trials; (0, 1) for n = 0."""
    if n <= 0:
        return (0.0, 1.0)
    p = min(1.0, max(0.0, k / n))
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def band_rows(*, nd: int, uses: float, nx: int, avoid: float, nx_unverified: int = 0,
              avoid_unverified: float = 0) -> "list[int]":
    """Every row of `#r1-2-table` whose condition holds, each condition read on its own: the
    table is total and its rows exclusive when exactly one comes back. `nx_unverified` /
    `avoid_unverified` are the prompts with a `not_built` block of the kind and those whose
    block an `avoidable_unverified` call matched: when adding them to `nx` and `a` takes a
    kind out of row 2, it is row 4, `ambiguous` (L297 (3))."""
    rows = []
    if nd < BAND_MIN_ND:
        return [1]
    ulo, uhi = wilson(uses, nd)
    alo, ahi = wilson(avoid, nx) if nx else (0.0, 1.0)
    row2_verified = uhi < CUT_AT and (nx < BAND_MIN_NX or ahi < CUT_AT)
    nx2, av2 = nx + nx_unverified, avoid + avoid_unverified
    row2_plus = nx2 < BAND_MIN_NX or wilson(av2, nx2)[1] < CUT_AT
    if row2_verified and row2_plus:
        rows.append(2)
    if uhi < CUT_AT and nx >= BAND_MIN_NX and alo >= CUT_AT:
        rows.append(3)
    if uhi < CUT_AT and ((nx >= BAND_MIN_NX and alo < CUT_AT <= ahi)
                         or (row2_verified and not row2_plus)):
        rows.append(4)
    if ulo >= CUT_AT and uhi <= KEEP_OVER:
        rows.append(5)
    if ulo > KEEP_OVER:
        rows.append(6)
    if (ulo < CUT_AT <= uhi) or (ulo <= KEEP_OVER < uhi):
        rows.append(7)
    return rows


BAND_NAMES = {1: "insufficient", 2: "cut", 3: "cut-was-the-cap", 4: "ambiguous", 5: "shrink",
              6: "keep", 7: "ambiguous"}


def band(*, nd: int, uses: float, nx: int, avoid: float, nx_unverified: int = 0,
         avoid_unverified: float = 0) -> dict:
    """The band of one kind, read from intervals, never from the point estimate. Rows 4 and 7
    run the window on to 800 prompts and then default to `shrink` (`plan-31 D5`): `shrink`
    says whether a shrink is `measured` (row 5) or would be the `default`."""
    rows = band_rows(nd=nd, uses=uses, nx=nx, avoid=avoid, nx_unverified=nx_unverified,
                     avoid_unverified=avoid_unverified)
    if len(rows) != 1:
        raise ValueError(f"band: rows {rows} hold for nd={nd} uses={uses} nx={nx} "
                         f"avoid={avoid}; the table must give exactly one")
    row = rows[0]
    U = list(wilson(uses, nd)) if nd else None
    A = list(wilson(avoid, nx)) if nx else None
    shrink = "measured" if row == 5 else ("default" if row in (4, 7) else None)
    return {"row": row, "band": BAND_NAMES[row], "shrink": shrink, "U": U, "A": A,
            "reason": None}


# ---------------------------------------------------------------------------------------------
# Targets


def _norm_token(tok: str, root: str) -> str:
    t = tok.strip(_STRIP)
    t = _LINE_SUFFIX_RE.sub("", t).strip(_STRIP)
    if root and t.startswith(root + "/"):
        t = t[len(root) + 1:]
    return t


def text_keys(text: str, root: str) -> "set[str]":
    """The normalised tokens of a block's text, a tool output or a PRIMER: a `path:12`
    citation is its path, a path under the project root is relative to it."""
    out = set()
    for tok in _TOKEN_RE.findall(text or ""):
        t = _norm_token(tok, root)
        if t:
            out.add(t)
    return out


def pattern_names(pattern: str) -> "list[str]":
    """The identifier-shaped tokens of a searched name or pattern. Regex escapes and
    operators split it; a plain word or a fragment is no target (the pilot's `bash_name` leg,
    0 CAUSED of 46)."""
    s = re.sub(r"\\[A-Za-z]", " ", pattern or "")
    out = []
    for tok in re.split(r"[^\w./:-]+", s):
        t = tok.strip(_STRIP + "-")
        if t and "$" not in t and is_identifier_shaped(t) and t not in out:
            out.append(t)
    return out


OUT = object()


def resolve_path(p: str, here: str, root: str):
    """A path argument as a project-relative path, `OUT` when it lies outside the project root,
    or None when it is unknown (a shell variable, a substitution, an unfollowed `cd`) or names
    the root itself."""
    if not p or "$" in p or "`" in p or here.startswith("?"):
        return None
    p = os.path.expanduser(p)
    full = os.path.normpath(p if p.startswith("/") else os.path.join(here or root, p))
    if full == root:
        return None
    if not full.startswith(root + "/"):
        return OUT
    return full[len(root) + 1:]


def _drop_redirects(words: "list[str]") -> "list[str]":
    out, skip = [], False
    for w in words:
        if skip:
            skip = False
            continue
        m = _REDIRECT_RE.match(w)
        if m:
            skip = m.group(3) == ""
            continue
        out.append(w)
    return out


def _grep_args(words: "list[str]") -> "tuple[list[str], list[str]]":
    """(patterns, path arguments) of a grep / rg / rmx grep argument list."""
    pats, pos, from_file, i = [], [], False, 0
    while i < len(words):
        w = words[i]
        if w == "--":
            pos.extend(words[i + 1:])
            break
        if w.startswith("--") and "=" in w:
            name, val = w.split("=", 1)
            if name == "--regexp":
                pats.append(val)
            from_file = from_file or name == "--file"
        elif w in GREP_VALUE_OPTS:
            val = words[i + 1] if i + 1 < len(words) else ""
            if w in ("-e", "--regexp"):
                pats.append(val)
            if w in ("-f", "--file"):
                from_file = True
            i += 1
        elif w.startswith("-") and len(w) > 1:
            pass
        else:
            pos.append(w)
        i += 1
    if not pats and not from_file and pos:
        pats, pos = [pos[0]], pos[1:]
    return pats, pos


def _find_args(words: "list[str]") -> "tuple[list[str], list[str]]":
    paths, pats, i = [], [], 0
    while i < len(words) and not words[i].startswith("-"):
        paths.append(words[i])
        i += 1
    while i < len(words):
        if words[i] in ("-name", "-iname", "-path", "-ipath", "-regex") and i + 1 < len(words):
            pats.append(words[i + 1])
            i += 1
        i += 1
    return pats, paths


def _fetch_paths(words: "list[str]", value_opts=frozenset()) -> "list[str]":
    out, i = [], 0
    while i < len(words):
        w = words[i]
        if w in value_opts:
            i += 2
            continue
        if not (w.startswith("-") and len(w) > 1):
            out.append(w)
        i += 1
    return out


def bash_discovery(cmd: str, cwd: str) -> "list[dict]":
    """The discovery calls in one Bash command: `{"kind", "patterns", "paths", "here"}` per
    search or fetch simple command, segmented by `shell_calls.calls`. A heredoc body is not a
    word there, so it is never tokenised."""
    out = []
    for c in shell_calls(cmd, cwd):
        w = _drop_redirects(list(c.words))
        if not w:
            continue
        head = os.path.basename(w[0])
        rest = w[1:]
        if head in ("rmx", "rmx-master", "refmatrix") and rest:
            verb, args = rest[0], rest[1:]
            if verb == "grep":
                pats, paths = _grep_args(args)
                out.append({"kind": "search", "patterns": pats, "paths": paths, "here": c.here})
            elif verb in RMX_SEARCH_VERBS or (verb == "memory" and args[:1] in (["recall"],
                                                                               ["search"])):
                pos = [a for a in (args[1:] if verb == "memory" else args)
                       if not a.startswith("-")]
                out.append({"kind": "search", "patterns": pos, "paths": [], "here": c.here})
        elif head in ("grep", "egrep", "fgrep", "rg"):
            pats, paths = _grep_args(rest)
            out.append({"kind": "search", "patterns": pats, "paths": paths, "here": c.here})
        elif head == "find":
            pats, paths = _find_args(rest)
            out.append({"kind": "search", "patterns": pats, "paths": paths, "here": c.here})
        elif head in ("cat", "head", "tail") or (head == "sed" and "-n" in rest):
            if head == "sed":
                paths = _fetch_paths([a for a in rest if a != "-n"], frozenset({"-e"}))[1:]
            else:
                paths = _fetch_paths(rest, HEAD_VALUE_OPTS if head != "cat" else frozenset())
            if paths:                # a cat of stdin (a heredoc, a pipe) fetches no path
                out.append({"kind": "fetch", "patterns": [], "paths": paths, "here": c.here})
    return out


def tool_discovery(name: str, inp: dict, cwd: str) -> "list[dict]":
    """The discovery calls of one main-loop tool call (`#r0b-2-kinds`)."""
    inp = inp if isinstance(inp, dict) else {}
    if name in ("Grep", "Glob"):
        paths = [inp["path"]] if isinstance(inp.get("path"), str) and inp["path"] else []
        return [{"kind": "search", "patterns": [str(inp.get("pattern") or "")], "paths": paths,
                 "here": cwd}]
    if name == "Read":
        p = inp.get("file_path")
        return [{"kind": "fetch", "patterns": [], "paths": [p] if isinstance(p, str) else [],
                 "here": cwd}]
    if name == "Bash":
        return bash_discovery(str(inp.get("command") or ""), cwd)
    # task 24.8 R7: the transcripts hold both names, the old MCP server's `mcp__refmatrix__rmx_<v>`
    # and the mod's `mcp__rmx__<v>` (L364); history stays readable under either.
    verb = next((name[len(p):] for p in ("mcp__refmatrix__rmx_", "mcp__rmx__")
                 if name.startswith(p)), None)
    if verb in MCP_READ:
        pats = [str(inp[k]) for k in MCP_NAME_KEYS if isinstance(inp.get(k), str)]
        paths = [inp["path"]] if isinstance(inp.get("path"), str) and inp["path"] else []
        return [{"kind": "search", "patterns": pats, "paths": paths, "here": cwd}]
    return []


# ---------------------------------------------------------------------------------------------
# Reading the inputs


def _hash(s: str, n: int = 12) -> str:
    return hashlib.sha256(s.encode("utf-8", "surrogatepass")).hexdigest()[:n]


def _ts(s: "str | None") -> "float | None":
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _read_jsonl(paths, counts: Counter) -> "list[dict]":
    rows = []
    for p in paths:
        with open(p, encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    counts["malformed_lines"] += 1
                    continue
                if isinstance(r, dict):
                    rows.append(r)
                else:
                    counts["malformed_lines"] += 1
    return rows


def _content_text(c) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in c)
    return ""


def _hook_channel(command: str) -> "str | None":
    for key, ch in SCAN_CHANNELS.items():
        if key in command:
            return ch
    return None


def _delivered_text(rec: dict) -> str:
    return "".join(b.get("text") or "" for b in rec.get("blocks") or []
                   if b.get("state") == "delivered" and b.get("kind") != "recall_hit")


def _confirm(rec: dict, stdout: str) -> "str | None":
    """`text` when the hook's stdout is the record's payload (sha256) or starts with its
    delivered text; `time` when the record holds no text to confirm with; None when its text
    disagrees with the stdout."""
    sha = rec.get("payload_sha256")
    if sha and sha in (hashlib.sha256(stdout.encode("utf-8", "surrogatepass")).hexdigest(),
                       hashlib.sha256((stdout + "\n").encode("utf-8",
                                                           "surrogatepass")).hexdigest()):
        return "text"
    t = _delivered_text(rec)
    if t:
        return "text" if stdout.startswith(t[:512]) else None
    return "time"


class Session:
    def __init__(self, sid: str):
        self.sid = sid
        self.prompts: "list[dict]" = []


def read_transcripts(paths, counts: Counter) -> "dict[str, Session]":
    """Main-loop hook-fired prompts per session, each with its hooks, its text, the main-loop
    tool calls and replies of its turn, and its context segment."""
    by_sid: "dict[str, list]" = defaultdict(list)
    seen = set()
    for r in _read_jsonl(paths, counts):
        u = r.get("uuid")
        if u:
            if u in seen:            # a resumed session's file repeats earlier records
                continue
            seen.add(u)
        sid = r.get("sessionId")
        if sid:
            by_sid[sid].append(r)
    sessions = {}
    for sid, recs in by_sid.items():
        recs.sort(key=lambda r: r.get("timestamp") or "")
        s = Session(sid)
        segment, pending, cur = 0, [], None
        results: "dict[str, str]" = {}
        for r in recs:
            t = r.get("type")
            if t == "system" and r.get("subtype") == "compact_boundary":
                segment += 1
                continue
            if r.get("isSidechain"):
                if t == "assistant":
                    for x in (r.get("message") or {}).get("content") or []:
                        if isinstance(x, dict) and x.get("type") == "tool_use":
                            counts["sidechain_skipped"] += 1
                continue
            if t == "attachment":
                a = r.get("attachment") or {}
                if a.get("type") == "hook_success" and a.get("hookEvent") == "UserPromptSubmit":
                    ch = _hook_channel(a.get("command") or "")
                    if ch:
                        pending.append({"channel": ch, "ts": _ts(r.get("timestamp")),
                                        "stdout": a.get("stdout") or "",
                                        "content": a.get("content") or "", "record": None,
                                        "by": None})
                continue
            if t == "user":
                content = (r.get("message") or {}).get("content")
                if isinstance(content, list) and any(isinstance(x, dict) and
                                                     x.get("type") == "tool_result"
                                                     for x in content):
                    for x in content:
                        if isinstance(x, dict) and x.get("type") == "tool_result":
                            results[x.get("tool_use_id")] = _content_text(x.get("content"))
                    continue
                if pending and not r.get("isMeta"):
                    cur = {"i": len(s.prompts), "segment": segment, "hooks": pending,
                           "text": _content_text(content), "ts": _ts(r.get("timestamp")),
                           "cwd": r.get("cwd") or "", "calls": [], "replies": [],
                           "records": []}
                    s.prompts.append(cur)
                    pending = []
                continue
            if t == "assistant" and cur is not None:
                for x in (r.get("message") or {}).get("content") or []:
                    if not isinstance(x, dict):
                        continue
                    if x.get("type") == "tool_use":
                        cur["calls"].append({"id": x.get("id"), "name": x.get("name") or "",
                                             "input": x.get("input") or {},
                                             "cwd": r.get("cwd") or cur["cwd"]})
                    elif x.get("type") == "text":
                        cur["replies"].append(x.get("text") or "")
        if pending:                  # hooks with no prompt after them stay counted
            s.prompts.append({"i": len(s.prompts), "segment": segment, "hooks": pending,
                              "text": "", "ts": None, "cwd": "", "calls": [], "replies": [],
                              "records": [], "orphan": True})
        for p in s.prompts:
            for c in p["calls"]:
                c["output"] = results.get(c["id"], "")
        sessions[sid] = s
    return sessions


def join(records: "list[dict]", sessions: "dict[str, Session]") -> dict:
    """Join capture records to `hook_success` hooks: by session, then by time (nearest within
    `JOIN_WINDOW_S`), then confirmed by text. Both directions' leftovers are counted."""
    j = Counter()
    j["records"] = len(records)
    starts = [t for t in (_ts(r.get("ts")) for r in records
                          if r.get("channel") in IN_SCOPE_CHANNELS) if t is not None]
    first = min(starts) if starts else None
    by_key: "dict[tuple, list]" = defaultdict(list)
    for r in records:
        if r.get("channel") not in IN_SCOPE_CHANNELS:
            j["records_other_channel"] += 1
            continue
        j["records_in_scope"] += 1
        r["_ts"] = _ts(r.get("ts"))
        r["_joined"] = False
        by_key[(r.get("session"), r.get("channel"))].append(r)
    for sid, s in sessions.items():
        for p in s.prompts:
            for h in p["hooks"]:
                j["hooks"] += 1
                cands = [r for r in by_key.get((sid, h["channel"]), ())
                         if not r["_joined"] and r["_ts"] is not None and h["ts"] is not None
                         and abs(r["_ts"] - h["ts"]) <= JOIN_WINDOW_S]
                cands.sort(key=lambda r: abs(r["_ts"] - h["ts"]))
                for r in cands:
                    by = _confirm(r, h["stdout"])
                    if by:
                        r["_joined"] = True
                        h["record"], h["by"] = r, by
                        p["records"].append(r)
                        j["joined"] += 1
                        j["joined_by_text" if by == "text" else "joined_by_time_only"] += 1
                        break
                else:
                    j["hooks_unjoined"] += 1
                    # a hook before the first capture record predates the capture: unjoined,
                    # and said apart, so the window's join rate is not read off them
                    if h["ts"] is not None and (first is None or h["ts"] < first):
                        j["hooks_before_capture"] += 1
    j["records_unjoined"] = j["records_in_scope"] - j["joined"]
    out = {k: j[k] for k in ("records", "records_in_scope", "records_other_channel", "joined",
                             "joined_by_text", "joined_by_time_only", "records_unjoined",
                             "hooks", "hooks_unjoined", "hooks_before_capture")}
    out["join_rate"] = (j["joined"] / j["records_in_scope"]) if j["records_in_scope"] else None
    return out


# ---------------------------------------------------------------------------------------------
# Classification (`#r0b-2`, `#r0b-3`)


def _kind(b: dict) -> "str | None":
    k = b.get("kind")
    if k == "recall_hit":
        return "recall"
    return k if k in KINDS else None


def _state_class(state: str) -> "str | None":
    if state in DELIVERED:
        return "delivered"
    if state in DROPPED_TEXT:
        return "dropped"
    if state == NOT_BUILT:
        return "not_built"
    return None


def _block_keys(b: dict, root: str) -> "set[str]":
    keys = set()
    for n in b.get("names") or []:
        if isinstance(n, str) and n:
            keys.add(n)
            keys.add(_norm_token(n, root))
    keys |= text_keys(b.get("text") or "", root)
    keys.discard("")
    return keys


def _lag_band(lag: int) -> str:
    if lag <= 0:
        return "0"
    if lag <= 3:
        return "1-3"
    if lag <= 6:
        return "4-6"
    return "7+"


class SegmentIndex:
    """key -> kind -> {first/last delivered prompt, last dropped, last not_built} for the
    blocks of one context segment, filled prompt by prompt."""

    def __init__(self):
        self.idx: "dict[str, dict[str, dict]]" = defaultdict(dict)
        self.held: "set[str]" = set()

    def add(self, key: str, kind: str, sc: str, i: int) -> None:
        e = self.idx[key].setdefault(kind, {})
        if sc == "delivered":
            e.setdefault("first", i)
            e["last"] = i
        else:
            e[sc] = i

    def look(self, keys, sc: str) -> "dict[str, dict]":
        """kind -> {"first", "last"} prompt of the blocks in state class `sc` holding any of
        `keys`."""
        out: "dict[str, dict]" = {}
        for k in keys:
            for kind, e in self.idx.get(k, {}).items():
                if sc == "delivered":
                    if "last" not in e:
                        continue
                    first, last = e["first"], e["last"]
                else:
                    if sc not in e:
                        continue
                    first = last = e[sc]
                o = out.setdefault(kind, {"first": first, "last": last})
                o["first"] = min(o["first"], first)
                o["last"] = max(o["last"], last)
        return out


def score(sessions: "dict[str, Session]", held_by_qid: "dict[str, set]", primer: "set[str]",
          root: str) -> "tuple[list[dict], list[dict], Counter, dict]":
    """Every main-loop discovery call's class, the label candidates, call counters and the
    per-prompt block facts the kind rows read."""
    rows, cands, cnt = [], [], Counter()
    facts: "dict[tuple, dict]" = {}
    for sid, s in sessions.items():
        sh = _hash(sid)
        touched: "dict[str, int]" = {}
        seg, index = None, SegmentIndex()
        for p in s.prompts:
            if p.get("orphan"):
                continue
            i = p["i"]
            if p["segment"] != seg:
                seg, index = p["segment"], SegmentIndex()
            # this prompt's blocks join the segment's injections
            pf = facts[(sid, i)] = {"session": sid, "segment": p["segment"], "kinds": {},
                                    "versions": sorted({r.get("rmx_version") or "?"
                                                        for r in p["records"]}),
                                    "ts": p["ts"], "joined": bool(p["records"])}
            for r in p["records"]:
                for name in held_by_qid.get(r.get("query_id"), ()):
                    index.held.add(name)
                for b in r.get("blocks") or []:
                    kind = _kind(b)
                    if kind is None:
                        continue
                    kf = pf["kinds"].setdefault(kind, {"states": Counter(), "delivered_bytes": 0,
                                                       "dropped_bytes": 0, "shas": [],
                                                       "sigs": []})
                    st = b.get("state") or ""
                    kf["states"][st] += 1
                    nbytes = _block_bytes(b)
                    if st in DELIVERED:
                        kf["delivered_bytes"] += nbytes
                        kf["shas"].append(b.get("sha256") or b.get("body_sha256")
                                          or "name:" + _hash(str(b.get("name"))))
                        kf["sigs"].append(tuple(sorted(str(n) for n in b.get("names") or [])))
                    elif st in DROPPED_TEXT:
                        kf["dropped_bytes"] += nbytes
                    sc = _state_class(st)
                    if sc:
                        for key in _block_keys(b, root):
                            index.add(key, kind, sc, i)
            pf["previewed"] = sum(max(0, len(h["stdout"].encode("utf-8", "surrogatepass"))
                                      - len(h["content"].encode("utf-8", "surrogatepass")))
                                  for h in p["hooks"])
            payload_keys = set()
            if not p["records"]:
                for h in p["hooks"]:
                    payload_keys |= text_keys(h["stdout"], root)
            prompt_keys = text_keys(p["text"], root)
            prompt_raw = p["text"] or ""
            outputs: "set[str]" = set()
            edits_after: "list[set]" = []
            later: "set[str]" = set()
            for c in reversed(p["calls"]):           # edits later in the same turn
                edits_after.append(set(later))
                if c["name"] in EDIT_TOOLS:
                    fp = c["input"].get("file_path") or c["input"].get("notebook_path")
                    if isinstance(fp, str):
                        rp = resolve_path(fp, c["cwd"], root)
                        if isinstance(rp, str):
                            later.add(rp)
            edits_after.reverse()
            for ci, c in enumerate(p["calls"]):
                cnt["main_loop"] += 1
                if c["name"] in AGENT_TOOLS:
                    pf["agents"] = pf.get("agents", 0) + 1
                discs = tool_discovery(c["name"], c["input"], c["cwd"])
                for di, d in enumerate(discs):
                    d["sub"] = di            # a Bash line holds several calls under one id
                    cnt["discovery"] += 1
                    cnt[d["kind"]] += 1
                    pf[d["kind"]] = pf.get(d["kind"], 0) + 1
                    if p["records"]:
                        row = _classify(d, c, i, index, touched, outputs, edits_after[ci],
                                        prompt_keys, prompt_raw, primer, root)
                    else:
                        row = _no_capture(d, c, payload_keys, root)
                    row.update({"tool_use_id": c["id"], "sub": di, "session": sh, "prompt": i,
                                "segment": p["segment"], "tool": c["name"]})
                    rows.append(row)
                    for kind, pair in row["pairs"].items():
                        cands.append({"pair": pair, "session": sh, "prompt": i, "kind": kind,
                                      "class": row["class"], "lag": row["lags"][kind],
                                      "lag_band": _lag_band(row["lags"][kind]),
                                      "credit": row["credit"][kind], "sid": sid,
                                      "call": f"{c['id']}#{di}"})
                    row["_all"] = row.pop("_targets")
                    for t in row["_all"]:
                        touched.setdefault(t, i)
                if c["name"] in EDIT_TOOLS:
                    fp = c["input"].get("file_path") or c["input"].get("notebook_path")
                    rp = resolve_path(fp, c["cwd"], root) if isinstance(fp, str) else None
                    if isinstance(rp, str):
                        touched.setdefault(rp, i)
                outputs |= text_keys(c.get("output") or "", root)
            # a reply naming a delivered item is a use candidate (`#r1-1-table` use rate)
            said = set()
            for text in p["replies"]:
                said |= text_keys(text, root)
            seen_items = set()
            for key in sorted(said):
                if not is_identifier_shaped(key):
                    continue
                for kind, e in index.look([key], "delivered").items():
                    if (kind, key) in seen_items:
                        continue
                    seen_items.add((kind, key))
                    lag = i - e["last"]
                    cands.append({"pair": _hash(f"{sid}|reply|{i}|{kind}|{key}", 16),
                                  "session": sh, "prompt": i, "kind": kind, "class": "reply",
                                  "lag": lag, "lag_band": _lag_band(lag), "credit": e["first"],
                                  "sid": sid, "call": None})
    return rows, cands, cnt, facts


def _block_bytes(b: dict) -> int:
    if b.get("kind") == "recall_hit":
        st = b.get("state")
        hb = b.get("hook_bytes") or 0
        return hb + (b.get("body_bytes") or 0) if st in ("delivered", "dropped_bytes") else hb
    return int(b.get("bytes") or 0)


def _targets(d, c, root) -> "tuple[list, list, int]":
    """(identifier targets, project-relative path targets, paths outside the project)."""
    names = []
    for pat in d["patterns"]:
        for t in pattern_names(pat):
            if t not in names:
                names.append(t)
    paths, outside = [], 0
    for raw in d["paths"]:
        rp = resolve_path(raw, d["here"] or c["cwd"], root)
        if rp is OUT:
            outside += 1
        elif rp and rp not in paths:
            paths.append(rp)
    return names, paths, outside


def _no_capture(d, c, payload_keys, root) -> dict:
    """A call on a prompt with no joined capture record: its injection is unknown, so it is in
    no rate and never `uncovered`. For the regime table it says whether a target was in the
    hooks' printed stdout (`#r0b-6`: regimes before the capture are descriptive)."""
    names, paths, _out = _targets(d, c, root)
    targets = names + paths
    return {"kind": d["kind"], "class": "no_capture", "lag": None, "lag_band": None,
            "kinds": [], "uncovered": None, "pairs": {}, "lags": {}, "credit": {},
            "prompt_named": False, "target": None, "_targets": targets,
            "_scorable": bool(targets), "_in_payload": any(t in payload_keys for t in targets)}


def _classify(d, c, i, index, touched, outputs, edited_later, prompt_keys, prompt_raw, primer,
              root) -> dict:
    """One discovery call's class, by `#r0b-3-table`'s precedence after `#r0b-2-rules`'
    exclusions."""
    names, paths, outside = _targets(d, c, root)
    row = {"kind": d["kind"], "class": None, "lag": None, "lag_band": None, "kinds": [],
           "uncovered": None, "pairs": {}, "lags": {}, "credit": {}, "prompt_named": False,
           "target": None, "_targets": names + paths}

    def done(cls, hits=None, *, pair=False):
        row["class"] = cls
        if hits:
            row["kinds"] = sorted(hits)
            row["lags"] = {k: i - e["last"] for k, e in hits.items()}
            row["credit"] = {k: e["first"] for k, e in hits.items()}
            row["lag"] = min(row["lags"].values())
            row["lag_band"] = _lag_band(row["lag"])
            if pair:
                row["pairs"] = {k: _hash(f"{c['id']}|{d['sub']}|{k}|{i}", 16) for k in hits}
        return row

    def named(t):
        return t in prompt_keys or (("/" in t) and t in prompt_raw)

    if d["kind"] == "fetch":
        if not paths:
            return done("out_of_project" if outside else "unscorable")
        if any(p in edited_later for p in paths):
            return done("required")
        if any(named(p) for p in paths):
            row["prompt_named"] = True
            return done("prompt_named")
        if any(p in outputs for p in paths):
            return done("self_found")
        hits = index.look(paths, "delivered")
        if hits:
            if any(touched.get(p, i + 1) < min(e["first"] for e in hits.values())
                   for p in paths):
                return done("self_found")
            return done("followed", hits, pair=True)
        targets = paths
    else:
        if not names and not paths:
            return done("out_of_project" if outside else "unscorable")
        hits = index.look(names, "delivered")
        if hits:
            return done("ignored", hits, pair=True)
        free = [p for p in paths if not named(p)]
        hits = index.look(free, "delivered")
        if hits:
            if any(touched.get(p, i + 1) < min(e["first"] for e in hits.values())
                   for p in free):
                return done("self_found")
            return done("followed", hits, pair=True)
        targets = names + paths
    if any(t in index.held for t in targets):
        return done("held_out")
    hits = index.look(targets, "dropped")
    if hits:
        return done("avoidable", hits)
    hits = index.look(targets, "not_built")
    if hits:
        return done("avoidable_unverified", hits)
    row["uncovered"] = "primer_only" if any(t in primer for t in targets) else "nowhere"
    row["target"] = "identifier" if (d["kind"] == "search" and names) else "path"
    row["_missed"] = targets
    return done("uncovered")


# ---------------------------------------------------------------------------------------------
# Labels and the per-kind rows (`#r0b-4`, `#r0b-5`, `#r1-1`)


def _draw(cands: "list[dict]", seed: int) -> "set[str]":
    pairs = sorted({c["pair"] for c in cands})
    if len(pairs) <= LABEL_CAP:
        return set(pairs)
    return set(random.Random(seed).sample(pairs, LABEL_CAP))


def _median(xs):
    if not xs:
        return None
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def _p90(xs):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, math.ceil(0.9 * len(xs)) - 1))]


def _rate(k, n):
    return {"rate": (k / n) if n else None, "wilson": list(wilson(k, n)) if n else None}


def kind_rows(facts, rows, cands, labels, sampled) -> dict:
    sessions_of = defaultdict(set)
    for (sid, i), pf in facts.items():
        sessions_of[sid].add(i)
    out = {}
    order = sorted(facts)
    prev_of = {}
    last_by_sid = {}
    for key in order:
        prev_of[key] = last_by_sid.get(key[0])
        last_by_sid[key[0]] = key
    for kind in KINDS:
        produced, delivered, nx_set, nb_set = set(), set(), set(), set()
        dropped = Counter()
        dbytes, xbytes = [], []
        blocks = repeated = sig_rep = 0
        for key in order:
            kf = facts[key]["kinds"].get(kind)
            if not kf:
                continue
            st = kf["states"]
            if any(n for s, n in st.items() if not s.startswith("suppressed")):
                produced.add(key)
            if any(st[s] for s in DELIVERED):
                delivered.add(key)
                dbytes.append(kf["delivered_bytes"])
                prev = prev_of[key]
                pk = facts[prev]["kinds"].get(kind) if prev else None
                for sha in kf["shas"]:
                    blocks += 1
                    if pk and sha in pk["shas"]:
                        repeated += 1
                if kind == "composite":
                    for sig in kf["sigs"]:
                        if pk and sig in pk["sigs"]:
                            sig_rep += 1
            for s in DROPPED_TEXT + (NOT_BUILT,):
                if st[s]:
                    dropped[s] += 1
            if any(st[s] for s in DROPPED_TEXT):
                nx_set.add(key)
                xbytes.append(kf["dropped_bytes"])
            elif st[NOT_BUILT]:
                nb_set.add(key)
        nd, nx = len(delivered), len(nx_set)
        # use: followed + reply candidates, labelled CAUSED / INFORMED, lag 0-6, credited to
        # the item's first delivery in the segment, weighted by the inverse sampling fraction
        kc = [c for c in cands if c["kind"] == kind and c["class"] in ("followed", "reply")]
        ks = [c for c in kc if c["pair"] in sampled]
        total = len({c["pair"] for c in kc})
        frac = (len({c["pair"] for c in ks}) / total) if total else 1.0
        labelled = [c for c in ks if c["pair"] in labels]
        by_lag = {b: 0 for b in LAG_BANDS}
        credited, credited_s = set(), defaultdict(set)
        for c in labelled:
            if labels[c["pair"]] in USE_LABELS:
                by_lag[c["lag_band"]] += 1
                if c["lag"] <= RATE_LAG_MAX:
                    credited.add((c["sid"], c["credit"]))
                    credited_s[c["sid"]].add(c["credit"])
        complete = len({c["pair"] for c in labelled}) == len({c["pair"] for c in ks})
        uses = min(len(credited) / frac, nd) if frac else 0.0
        if uses == int(uses):
            uses = int(uses)
        per_s = []
        for sid in sessions_of:
            n_s = len([k for k in delivered if k[0] == sid])
            if n_s:
                per_s.append(min(len(credited_s.get(sid, ())) / frac, n_s) / n_s)
        use = {"candidates": total, "sampled": len({c["pair"] for c in ks}),
               "labelled": len({c["pair"] for c in labelled}), "fraction": frac,
               "status": "read" if complete else "unlabelled",
               "uses": uses if complete else None,
               "u": (uses / nd if nd else None) if complete else None,
               "wilson": list(wilson(uses, nd)) if (complete and nd) else None,
               "per_session": [min(per_s), max(per_s)] if (per_s and complete) else None,
               "by_lag": by_lag}
        # ignored: prompts with an ignored call on a delivered block of the kind, lag 0-6, not
        # moved to uncovered by its label
        ig, ig_s = set(), defaultdict(set)
        for c in cands:
            if c["kind"] == kind and c["class"] == "ignored" and c["lag"] <= RATE_LAG_MAX:
                if labels.get(c["pair"]) in MOVES_TO_UNCOVERED:
                    continue
                ig.add((c["sid"], c["prompt"]))
                ig_s[c["sid"]].add(c["prompt"])
        ignored = {"prompts": len(ig), **_rate(len(ig), nd)}
        ignored["per_session"] = _range(ig_s, delivered)
        # avoidable: prompts on which an avoidable call's target was in a dropped block
        av, av_s, avu = set(), defaultdict(set), set()
        overlap = 0
        for r in rows:
            if kind in r["kinds"] and len(r["kinds"]) > 1 and r["class"] in ("followed",
                                                                             "ignored"):
                overlap += 1
            if kind not in r["lags"] or r["lags"][kind] > RATE_LAG_MAX:
                continue
            drop_at = r["prompt"] - r["lags"][kind]
            sid = r["_sid"]
            if r["class"] == "avoidable":
                av.add((sid, drop_at))
                av_s[sid].add(drop_at)
            elif r["class"] == "avoidable_unverified":
                avu.add((sid, drop_at))
        avoidable = {"prompts": len(av), "a": (len(av) / nx) if nx else None,
                     "wilson": list(wilson(len(av), nx)) if nx else None,
                     "per_session": _range(av_s, nx_set),
                     "unverified_prompts": len(avu), "not_built_prompts": len(nb_set)}
        if not complete:
            b = {"row": None, "band": "not read", "shrink": None, "U": None, "A": None,
                 "reason": f"{use['sampled'] - use['labelled']} sampled candidates unlabelled"}
        else:
            b = band(nd=nd, uses=uses, nx=nx, avoid=len(av), nx_unverified=len(nb_set),
                     avoid_unverified=len(avu))
        out[kind] = {
            "bytes": {"delivered": {"median": _median(dbytes), "p90": _p90(dbytes)},
                      "dropped": {"median": _median(xbytes), "p90": _p90(xbytes)}},
            "prompts": {"produced": len(produced), "delivered": nd,
                        "dropped": {s: dropped[s] for s in DROPPED_TEXT + (NOT_BUILT,)},
                        "nx": nx},
            "repetition": {"delivered_blocks": blocks, "repeated": repeated,
                           "share": (repeated / blocks) if blocks else None,
                           "signature_repeated": sig_rep if kind == "composite" else None},
            "use": use, "ignored": ignored, "avoidable": avoidable, "overlap": overlap,
            "band": b}
    return out


def _range(hits_by_sid, denom_keys) -> "list | None":
    per = []
    by_sid = Counter(k[0] for k in denom_keys)
    for sid, n in by_sid.items():
        per.append(len(hits_by_sid.get(sid, ())) / n)
    return [min(per), max(per)] if per else None


# ---------------------------------------------------------------------------------------------
# Output directory guard (`#r0b-1-out`)


def refuse_out(out: Path) -> "str | None":
    """Why `out` may not be written, or None. Under any directory holding a `.refmatrix/`, or
    a path git would track."""
    out = Path(os.path.abspath(out))
    for anc in [out, *out.parents]:
        if anc.name == ".refmatrix" or (anc / ".refmatrix").is_dir():
            return f"{out} is under a store root ({anc}); a watch root ingests it"
    anc = out
    while not anc.exists():
        anc = anc.parent
    real_out = os.path.join(os.path.realpath(anc), os.path.relpath(out, anc))
    try:
        top = subprocess.run(["git", "-C", str(anc), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"cannot ask git whether {out} is tracked ({type(e).__name__}: {e})"
    if top.returncode != 0:
        return None                       # not inside a work tree
    root = top.stdout.strip()
    rel = os.path.relpath(real_out, os.path.realpath(root)) + "/"
    try:
        ig = subprocess.run(["git", "-C", root, "check-ignore", "-q", "--", rel],
                            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"cannot ask git whether {out} is tracked ({type(e).__name__}: {e})"
    if ig.returncode == 0:
        return None
    if ig.returncode == 1:
        return f"git would track {out} (inside the work tree {root}, not ignored)"
    return f"git check-ignore failed on {out}: {ig.stderr.strip()}"


# ---------------------------------------------------------------------------------------------


def _sha_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _regimes(facts, rows, instants) -> dict:
    out = {}
    cls_by_prompt = defaultdict(Counter)
    for r in rows:
        cc = cls_by_prompt[(r["_sid"], r["prompt"])]
        cc[r["class"]] += 1
        cc["_scorable"] += bool(r.get("_scorable"))
        cc["_in_payload"] += bool(r.get("_in_payload"))
    for key, pf in facts.items():
        ver = "+".join(pf["versions"]) if pf["joined"] else "no-capture"
        label = None
        for lab, at in instants:
            if pf["ts"] is not None and pf["ts"] >= at:
                label = lab
        reg = ver + (f"@{label}" if label else "")
        e = out.setdefault(reg, {"prompts": 0, "discovery": 0, "search": 0, "fetch": 0,
                                 "agents": 0, "classified": 0, "in_delivered": 0,
                                 "previewed_bytes": 0, "per_session": Counter()})
        e["previewed_bytes"] += pf.get("previewed", 0)
        e["prompts"] += 1
        e["search"] += pf.get("search", 0)
        e["fetch"] += pf.get("fetch", 0)
        e["discovery"] += pf.get("search", 0) + pf.get("fetch", 0)
        e["agents"] += pf.get("agents", 0)
        cc = cls_by_prompt.get(key, Counter())
        e["classified"] += sum(cc[c] for c in CLASSIFIED) + cc["_scorable"]
        e["in_delivered"] += cc["followed"] + cc["ignored"] + cc["_in_payload"]
        e["per_session"][_hash(key[0])] += 1
    for e in out.values():
        n = e["prompts"]
        e["per_prompt"] = {k: e[k] / n for k in ("discovery", "search", "fetch", "agents")}
        e["delivered_share"] = (e["in_delivered"] / e["classified"]) if e["classified"] else None
        e["per_session"] = [{"session": s, "prompts": k} for s, k in
                            sorted(e["per_session"].items())]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--capture", action="extend", nargs="+", default=[], required=True)
    ap.add_argument("--transcript", action="extend", nargs="+", default=[], required=True)
    ap.add_argument("--primer")
    ap.add_argument("--events", action="extend", nargs="+", default=[])
    ap.add_argument("--labels", action="extend", nargs="+", default=[])
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--instant", action="append", default=[],
                    help="LABEL=ISO: a regime boundary (an install window, a rate write)")
    ap.add_argument("--show-missed", action="store_true",
                    help="print the `nowhere` targets on the terminal (never to a file)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    why = refuse_out(out)
    if why:
        print(f"score-injection-blocks: refused: {why}", file=sys.stderr)
        return 2
    root = os.path.normpath(os.path.abspath(os.path.expanduser(a.project_root)))
    instants = []
    for spec in a.instant:
        lab, _, at = spec.partition("=")
        t = _ts(at)
        if not lab or t is None:
            print(f"score-injection-blocks: --instant wants LABEL=ISO, got {spec!r}",
                  file=sys.stderr)
            return 2
        instants.append((lab, t))
    instants.sort(key=lambda x: x[1])
    inputs = [*a.capture, *a.transcript, *a.events, *a.labels] + ([a.primer] if a.primer else [])
    try:
        shas = sorted(_sha_file(p) for p in inputs)
        counts = Counter()
        records = _read_jsonl(a.capture, counts)
        sessions = read_transcripts(a.transcript, counts)
        events = _read_jsonl(a.events, counts)
        label_rows = _read_jsonl(a.labels, counts)
        primer_text = Path(a.primer).read_text(encoding="utf-8") if a.primer else ""
    except OSError as e:
        print(f"score-injection-blocks: cannot read an input ({type(e).__name__}: {e})",
              file=sys.stderr)
        return 2
    primer = text_keys(primer_text, root)
    jn = join(records, sessions)
    jn["malformed_lines"] = counts["malformed_lines"]
    held = defaultdict(set)
    for ev in events:
        if ev.get("stage") == "held_out" and ev.get("query_id"):
            for k in ("name", "path"):
                if isinstance(ev.get(k), str) and ev[k]:
                    held[ev["query_id"]].add(_norm_token(ev[k], root))
    rows, cands, cnt, facts = score(sessions, held, primer, root)
    sid_by_hash = {_hash(sid): sid for sid in sessions}
    for r in rows:
        r["_sid"] = sid_by_hash[r["session"]]
    # labels
    known = {c["pair"]: c for c in cands}
    labels, lab = {}, Counter(files=len(a.labels), rows=len(label_rows))
    for lr in label_rows:
        pair, label = lr.get("pair"), lr.get("label")
        c = known.get(pair)
        if c is None:
            lab["unknown_pair"] += 1
            continue
        allowed = IGNORED_LABELS if c["class"] == "ignored" else FOLLOWED_LABELS
        if label not in allowed:
            lab["invalid"] += 1
            continue
        labels[pair] = label
        lab["applied"] += 1
    if lab["unknown_pair"] or lab["invalid"]:
        print(f"score-injection-blocks: labels: unknown_pair={lab['unknown_pair']} "
              f"invalid={lab['invalid']} (not applied)", file=sys.stderr)
    sampled = set()
    for kind in KINDS:
        sampled |= _draw([c for c in cands if c["kind"] == kind
                          and c["class"] in ("followed", "reply")], SEED_FOLLOWED)
    ig_cands = [c for c in cands if c["class"] == "ignored"]
    sampled |= _draw(ig_cands, SEED_IGNORED)
    # an ignored call whose every labelled candidate is stale / answer-absent moves to
    # uncovered (`#r0b-4-labels`): an injection defect, not the agent's
    moved = 0
    by_call = defaultdict(list)
    for c in ig_cands:
        by_call[(c["sid"], c["call"])].append(c)
    for r in rows:
        if r["class"] != "ignored":
            continue
        cs = by_call.get((r["_sid"], f"{r['tool_use_id']}#{r['sub']}"), [])
        if cs and all(labels.get(c["pair"]) in MOVES_TO_UNCOVERED for c in cs):
            r["class"], r["moved_from"], r["target"] = "uncovered", "ignored", "identifier"
            r["uncovered"] = ("primer_only" if any(t in primer for t in r["_all"])
                              else "nowhere")
            r["_missed"] = r["_all"]
            moved += 1
    by_class = Counter(r["class"] for r in rows)
    lag_bands = Counter(r["lag_band"] for r in rows if r["lag_band"] is not None
                        and r["class"] in ("followed", "ignored", "avoidable",
                                           "avoidable_unverified"))
    classified = sum(by_class[c] for c in CLASSIFIED)
    unc = [r for r in rows if r["class"] == "uncovered"]
    missed = Counter()
    for r in unc:
        if r["uncovered"] == "nowhere":
            for t in r.get("_missed") or []:
                missed[t] += 1
    kinds = kind_rows(facts, rows, cands, labels, sampled)
    seg_prompts = Counter((pf["session"], pf["segment"]) for pf in facts.values()
                          if pf["joined"])
    all_segs = {(pf["session"], pf["segment"]) for pf in facts.values()}
    ig_by_label = Counter(labels.get(c["pair"], "unlabelled") for c in ig_cands
                          if c["pair"] in sampled)
    ig_sess = defaultdict(Counter)
    for c in ig_cands:
        ig_sess[c["session"]][labels.get(c["pair"], "unlabelled")] += 1
    n_ig = len({c["pair"] for c in ig_cands})
    summary = {
        "format": FORMAT, "v": FORMAT_V,
        "generated_by": {"script": "scripts/score-injection-blocks.py"},
        "inputs": {"capture_files": len(a.capture), "transcript_files": len(a.transcript),
                   "events_files": len(a.events), "labels_files": len(a.labels),
                   "primer_file": bool(a.primer),
                   "input_sha256": hashlib.sha256("".join(shas).encode()).hexdigest()},
        "join": jn,
        "window": {"prompts": len(facts), "prompts_joined": sum(1 for pf in facts.values()
                                                                 if pf["joined"]),
                   "sessions": len({k[0] for k in facts}), "segments": len(all_segs),
                   "segments_20plus": sum(1 for n in seg_prompts.values() if n >= SEGMENT_MIN)},
        "calls": {"main_loop": cnt["main_loop"], "discovery": cnt["discovery"],
                  "search": cnt["search"], "fetch": cnt["fetch"],
                  "sidechain_skipped": counts["sidechain_skipped"],
                  "by_class": {c: by_class[c] for c in CLASSES if by_class[c]},
                  "lag_bands": {b: lag_bands[b] for b in LAG_BANDS},
                  "overlap": sum(1 for r in rows if len(r["kinds"]) > 1
                                 and r["class"] in ("followed", "ignored"))},
        "primer": {"classified": classified, "uncovered": len(unc),
                   "primer_only": sum(1 for r in unc if r["uncovered"] == "primer_only"),
                   "nowhere": sum(1 for r in unc if r["uncovered"] == "nowhere"),
                   "primer_only_share": None, "nowhere_targets": len(missed),
                   "uncovered_by_target": {
                       "path": sum(1 for r in unc if r["target"] == "path"),
                       "identifier": sum(1 for r in unc if r["target"] == "identifier")},
                   "primer_file": bool(a.primer)},
        "kinds": kinds,
        "ignored": {"candidates": n_ig,
                    "sampled": len({c["pair"] for c in ig_cands if c["pair"] in sampled}),
                    "fraction": (len({c["pair"] for c in ig_cands if c["pair"] in sampled})
                                 / n_ig) if n_ig else 1.0,
                    "by_label": dict(sorted(ig_by_label.items())),
                    "moved_to_uncovered": moved,
                    "per_session": [{"session": s, "candidates": sum(c.values()),
                                     "by_label": dict(sorted(c.items()))}
                                    for s, c in sorted(ig_sess.items())]},
        "labels": {k: lab[k] for k in ("files", "rows", "applied", "unknown_pair", "invalid")},
        "regimes": _regimes(facts, rows, instants),
        "constants": {"rate_lag_max": RATE_LAG_MAX, "label_cap": LABEL_CAP,
                      "seed_followed": SEED_FOLLOWED, "seed_ignored": SEED_IGNORED,
                      "use_labels": list(USE_LABELS), "join_window_s": JOIN_WINDOW_S,
                      "z95": Z95, "band_min_nd": BAND_MIN_ND, "band_min_nx": BAND_MIN_NX,
                      "cut_at": CUT_AT, "keep_over": KEEP_OVER, "segment_min": SEGMENT_MIN},
    }
    p = summary["primer"]
    p["primer_only_share"] = (p["primer_only"] / classified) if classified else None
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    with open(out / "calls.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps({k: r[k] for k in (
                "tool_use_id", "sub", "session", "prompt", "segment", "tool", "kind", "class",
                "lag",
                "lag_band", "kinds", "uncovered", "pairs", "prompt_named")}, sort_keys=True)
                + "\n")
    with open(out / "candidates.jsonl", "w") as f:
        for c in sorted(cands, key=lambda c: c["pair"]):
            f.write(json.dumps({k: c[k] for k in ("pair", "session", "prompt", "kind", "class",
                                                  "lag", "lag_band")}
                               | {"sampled": c["pair"] in sampled}, sort_keys=True) + "\n")
    _print(summary, out)
    if a.show_missed:
        print("missed targets (nowhere; terminal only, never written):")
        for t, n in sorted(missed.items()):
            print(f"  {n:4d}  {t}")
    return 0


def _f(x, fmt="{:.3f}"):
    return "-" if x is None else fmt.format(x)


def _print(s: dict, out: Path) -> None:
    j, w, c, p = s["join"], s["window"], s["calls"], s["primer"]
    print(f"score-injection-blocks: {FORMAT} v{FORMAT_V} written to {out / 'summary.json'}")
    print(f"join: records={j['records']} in_scope={j['records_in_scope']} "
          f"joined={j['joined']} (text={j['joined_by_text']} "
          f"time_only={j['joined_by_time_only']}) records_unjoined={j['records_unjoined']} "
          f"hooks={j['hooks']} hooks_unjoined={j['hooks_unjoined']} "
          f"(before_capture={j['hooks_before_capture']}) "
          f"other_channel={j['records_other_channel']} malformed={j['malformed_lines']} "
          f"join_rate={_f(j['join_rate'])}")
    print(f"window: prompts={w['prompts']} joined={w['prompts_joined']} "
          f"sessions={w['sessions']} segments={w['segments']} "
          f"segments_20plus={w['segments_20plus']}")
    print(f"calls: main_loop={c['main_loop']} discovery={c['discovery']} search={c['search']} "
          f"fetch={c['fetch']} sidechain_skipped={c['sidechain_skipped']} "
          f"overlap={c['overlap']}")
    print("classes: " + " ".join(f"{k}={v}" for k, v in c["by_class"].items()))
    print("lag: " + " ".join(f"{k}={v}" for k, v in c["lag_bands"].items()))
    print(f"primer: classified={p['classified']} uncovered={p['uncovered']} "
          f"primer_only={p['primer_only']} nowhere={p['nowhere']} "
          f"primer_only_share={_f(p['primer_only_share'])} "
          f"nowhere_targets={p['nowhere_targets']} primer_file={p['primer_file']}")
    for kind, k in s["kinds"].items():
        u, b = k["use"], k["band"]
        print(f"kind {kind}: produced={k['prompts']['produced']} nd={k['prompts']['delivered']} "
              f"nx={k['prompts']['nx']} not_built={k['prompts']['dropped']['not_built']} "
              f"u={_f(u['u'])} U={_iv(u['wilson'])} candidates={u['candidates']} "
              f"labelled={u['labelled']} fraction={u['fraction']:.3f} "
              f"ignored={k['ignored']['prompts']} a={_f(k['avoidable']['a'])} "
              f"A={_iv(k['avoidable']['wilson'])} "
              f"unverified={k['avoidable']['unverified_prompts']} overlap={k['overlap']} "
              f"repeated={k['repetition']['repeated']}/{k['repetition']['delivered_blocks']} "
              f"band={b['band']} (row {b['row'] if b['row'] is not None else '-'}"
              f"{', shrink ' + b['shrink'] if b['shrink'] else ''})")
    ig = s["ignored"]
    print(f"ignored: candidates={ig['candidates']} sampled={ig['sampled']} "
          f"fraction={ig['fraction']:.3f} moved_to_uncovered={ig['moved_to_uncovered']} "
          + " ".join(f"{k}={v}" for k, v in ig["by_label"].items()))
    for reg, e in sorted(s["regimes"].items()):
        pp = e["per_prompt"]
        print(f"regime {reg}: prompts={e['prompts']} discovery/prompt={pp['discovery']:.2f} "
              f"search/prompt={pp['search']:.2f} fetch/prompt={pp['fetch']:.2f} "
              f"agents/prompt={pp['agents']:.2f} in_delivered={_f(e['delivered_share'])}")


def _iv(w):
    return "-" if not w else f"[{w[0]:.3f},{w[1]:.3f}]"


if __name__ == "__main__":
    sys.exit(main())
