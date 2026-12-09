"""Task U1: use observations, recorded only (`workflow/plans/task-U1-use-observations.md`).

Why (2026-11-13 measurement, `measurement-task-21.5-usage-weight-2026-11-13#verdict`): a usage
weight could not be fitted because the evidence was 93 used units, 3 of them in a control that
was biased low (trimmed items rank lower). This module starts the record such a fit needs, and
changes no ranking and writes no weight:

- the HOLD-OUT ARM (D3-D7): on the two prompt channels (`scan_prompt`, `prompt_recall`) of a
  hook call, an eligible item (D4) that was retrieved, ranked and fitted into the payload is
  left out of it when a hash of (store salt, session, item key) falls under the store's rate
  (`<store>/use-holdout.rate`, absent = 0). Nothing takes its place. The choice is sticky for a
  session and needs no randomness; nothing is withheld that will not be recorded;
- the CUE, PATH and MODE fields of the delivered and `held_out` rows (D2, D2b): concept ids
  only, never prompt text;
- the read-only REPORT `rmx telemetry --use` (D8, D9): each delivered / held-out row classed
  `already-held`, `caused`, `informed` or `ignored` from the session's own events, with its
  evidence; what cannot be classed is counted with its reason.

Nothing in retrieval reads what this records (the spec's #root). The producers (`cli.py`'s
`scan-prompt` and `memory recall --stdin-json`) call `plan`, `Plan.select`, `withhold`,
`cue_and_paths` and `mode_counts`; the ONE event writer stays `telemetry.emit_recall_events`.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import math
import os
import re
import sys
import time
import typing
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

# D6: one number in one store; absent means 0 (the payload is then byte-identical to before U1).
RATE_FILE = "use-holdout.rate"
POLICY_NAME = "holdout-v1"
# D3: the two prompt channels; every other channel (the agent's own `rmx context`, MCP recall,
# session_start, precompact) keeps everything and its rows keep `fixed` (D4).
OBSERVED_CHANNELS = ("scan_prompt", "prompt_recall")
# D2: at most 16 concept ids per row.
CUE_CAP = 16
# D2b: the session's last 20 ring events before the call, in fixed buckets.
MODE_WINDOW = 20
MODE_BUCKETS = ("read", "search", "edit", "bash", "test", "agent", "other")
# D4: never withheld -- a feedback or guardrail memory is a rule's only delivery until I1.h.
NEVER_WITHHELD_MTYPES = ("feedback", "guardrail")

_EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
_AGENT_TOOLS = ("Agent", "Task", "SendMessage")
# D2b's "MCP reads": the read-only refmatrix MCP tools (PROJECT_PROFILE `#corpus`).
_MCP_READ_TOOLS = ("rmx_context", "rmx_query", "rmx_search", "rmx_memory_recall", "rmx_graph",
                   "rmx_locate", "rmx_where", "rmx_neighbors", "rmx_memory_get",
                   "rmx_memory_search", "rmx_memory_list", "rmx_recall_state")
# The prefix each MCP client gives a refmatrix tool, mapped to the verb name it stands for: the
# `refmatrix` MCP server keeps the verb's name (`mcp__refmatrix__rmx_context`); the mod drops the
# verb's `rmx_` (`mcp__rmx__context`, L364). Both are one rule in `bucket` (L501 q3, 2026-12-06:
# 24.6's `tool.call` observes the mod's own tools, which counted `other` before).
_MCP_TOOL_PREFIXES = (("mcp__refmatrix__", ""), ("mcp__rmx__", "rmx_"))
# D2b's `test` bucket: a Bash command `.claude/hooks/enforce-test-to-file.sh` classes as a test
# run (its runner pattern, minus its "merely mentions a runner" exclusion), one copy here.
_TEST_RUNNER_RE = re.compile(r"\bpytest\b|\bvitest\b|playwright test|\bnpm (run )?test\b|"
                             r"go test\b|cargo test\b")
_TEST_MENTION_RE = re.compile(r"^\s*(echo|printf|cat|grep|git|kill|pkill|pgrep|wc|ls|find)\b",
                              re.M)
# D2b's `search` via Bash: `rmx context` / `rmx grep` (and the read-only `rmx-master` wrapper).
_RMX_SEARCH_RE = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?(?:rmx|rmx-master)\s+(?:context|grep)\b"
                            r"|(?:^|[\s;&|(])(?:\S*/)?rmxgrep\b")
# D8: the file tools whose touch of an item's path is evidence ("file tools only").
_FILE_TOOLS = ("Read",) + _EDIT_TOOLS


# ---- the policy (D3, D5, D6) ---------------------------------------------------------------

def policy(rate: float) -> str:
    """`holdout-v1@<rate>` (`@0`, `@0.1`, `@1`): the `policy` of a delivered / held-out row."""
    return f"{POLICY_NAME}@{float(rate):g}"


def read_rate(root: Path) -> "tuple[float, str | None]":
    """The store's rate (D6) and, when the file exists but cannot be used, why (the caller says
    it; the rate is then 0: an unreadable setting never withholds anything)."""
    p = Path(root) / RATE_FILE
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return 0.0, None
    except (OSError, UnicodeDecodeError) as e:
        return 0.0, f"{p}: {type(e).__name__}: {e}"
    try:
        v = float(raw.strip())
    except ValueError:
        return 0.0, f"{p}: not a number ({raw.strip()[:40]!r})"
    if math.isnan(v) or not 0.0 <= v <= 1.0:
        return 0.0, f"{p}: {raw.strip()[:40]} is outside [0, 1]"
    return v, None


def _salt(root: Path) -> str:
    """The store salt: the store root's one spelling (`telemetry.norm_path`). Derived, never
    written: the hook writes no file to choose, and two stores choose independently."""
    from refmatrix.telemetry import norm_path
    return norm_path(root) or str(root)


def held_out(root: Path, session: "str | None", key: "tuple", rate: float) -> bool:
    """D5: True when the item `key` = `(name, kind, scope)` is withheld in `session` at `rate`.
    A hash of (store salt, session, key) read as a number in [0, 1) under the rate: the same
    item is withheld every time it is retrieved in that session, a second session draws again,
    and nothing reads back what an earlier call delivered."""
    rate = float(rate)
    if rate <= 0.0:
        return False
    if rate >= 1.0:
        return True
    raw = "\x00".join([_salt(root), str(session)] + [str(k) for k in key])
    h = hashlib.sha256(raw.encode("utf-8", "surrogatepass")).digest()
    return int.from_bytes(h[:8], "big") / float(1 << 64) < rate


def _event_kind(it: dict) -> "str | None":
    from refmatrix.telemetry import event_kind
    return event_kind(it.get("catalog_kind") or it.get("kind"), it.get("mtype"))


def eligible(it: dict) -> bool:
    """D4: an item with a path or a body the agent could fetch -- a doc, code, subject, or a
    memory -- may be withheld; never a `feedback` / `guardrail` memory, a memory whose type is
    unknown (it could be a rule: the costly error is withholding one), a term concept or a
    session card.

    L291 (bsd-u1 r1, 2026-11-26): a concept WITH a path (a doc's section anchor,
    `plover_notes.md#_h1`) is its file's text, so it goes with its file (B1: the held-out doc was
    still printed through it); a global-scope item is never withheld (S1: its rows go to the
    global file, which no project report reads, so withholding it costs the user and measures
    nothing)."""
    if (it.get("scope") or "project") == "global":
        return False
    kind = _event_kind(it)
    if kind in ("doc", "code", "subject"):
        return True
    if kind == "concept":
        return bool(it.get("path"))
    if kind == "memory":
        mtype = str(it.get("mtype") or "").split("/", 1)[0]
        return bool(mtype) and mtype not in NEVER_WITHHELD_MTYPES
    return False


def arm_key(it: dict) -> tuple:
    """L291 (1) B1: what the arm is chosen by. An item with a path is chosen by its FILE, so a
    file's keys (its doc rows, its code rows, its section-anchor concepts) never split across
    arms (at rate 0.1 two keys of one file split about 18% of the time); any other item by its
    `(name, kind, scope)`."""
    path = it.get("path")
    if path:
        return ("path", str(path).split("::", 1)[0].split("#", 1)[0])
    return item_key(it)


def item_key(it: dict) -> tuple:
    """The `(name, kind, scope)` triple `telemetry.delivered_in_session` keys on."""
    return (it.get("name"), _event_kind(it), it.get("scope") or "project")


def _not_appendable(path: Path) -> "str | None":
    """Why `path` (an event file) cannot be appended to now, or None when it can (D7)."""
    if path.exists():
        if not os.access(path, os.W_OK):
            return f"the event file {path} is not writable"
        return None
    if not path.parent.is_dir():
        return f"no store at {path.parent}"
    if not os.access(path.parent, os.W_OK):
        return f"the event file {path} cannot be created (its directory is read-only)"
    return None


def _say(channel: str, msg: str) -> None:
    print(f"rmx: {channel}: hold-out: {msg}", file=sys.stderr)


@dataclass
class Plan:
    """One observed call's hold-out: the rate it runs at (0 when it may not run), its policy,
    and why it did not run when the store's rate is above 0 (`skip`, also counted on the call's
    query.log row). `obs(...)` is what `telemetry.call_events` writes on the call's rows."""
    root: Path
    channel: str
    session: "str | None"
    rate: float
    skip: "str | None" = None
    store_rate: float = 0.0
    held_keys: list = field(default_factory=list)

    @property
    def policy(self) -> str:
        return policy(self.rate)

    def _stop(self, reason: str) -> None:
        """D7: no item is held out, ONE stderr line says so, and the policy records rate 0."""
        if self.skip is None:
            self.skip = reason
            _say(self.channel, f"nothing held out at rate {self.store_rate:g}: {reason}")
        self.rate = 0.0

    def select(self, items: "list[dict]") -> "list[int]":
        """Indices of `items` (the call's delivered items, in payload order) to withhold: the
        eligible items whose arm (`arm_key`: the file when the item has a path) falls under the
        rate. Every eligible span of a held file (its doc and code rows, its section-anchor
        concepts) hashes the same `arm_key`, so they are held together and the payload names the
        file nowhere (L291 (1)). An ineligible item sharing the path (a feedback, guardrail or
        untyped memory, a global item) stays: D4 and S1 protect it, and a mutant run on
        2026-11-26 (fg03/fg04) showed a separate "sibling" pass only duplicated this one.
        Items must carry their `path` (`set_paths`) before this runs."""
        if self.rate <= 0.0:
            return []
        return [i for i, it in enumerate(items)
                if eligible(it) and held_out(self.root, self.session, arm_key(it), self.rate)]

    def obs(self, *, cue_n: "int | None", mode: "dict | None",
            mode_n: "int | None") -> dict:
        return {"policy": self.policy, "cue_n": cue_n, "mode": mode, "mode_n": mode_n}


def observed(channel: "str | None", invocation: "str | None") -> bool:
    """THE rule for which calls U1 observes (D3, D4): a hook-invoked `scan_prompt` or
    `prompt_recall` call, or one the host serves as the push (`CALLER.hook_event ==
    "UserPromptSubmit"`, `in_host`: task 24.2a L421 (1)). `plan` and the prompt recall's cue request both ask it, so the rule
    has one copy (lead ruling with L283: the recall call site had its own `invocation` check,
    which hid a mutant of this one)."""
    return channel in OBSERVED_CHANNELS and (invocation == "hook" or _push_from_host())


def _push_from_host() -> bool:
    """Task 24.2a L421 (1), d7: a call the host serves for the mod on behalf of
    `UserPromptSubmit` is the hook's push whatever its transport, so it is observed exactly as a
    hook-invoked call is (ONE ledger). A CLI process that merely stands for the hook sets
    `hook_event` too (the capture follows it) but is not `in_host`, so its `invocation` still
    decides."""
    from refmatrix.caller import push_caller
    c = push_caller()
    return c is not None and c.in_host


def plan(root: Path, *, channel: str, invocation: str, session: "str | None") -> "Plan | None":
    """The call's hold-out plan, or None when the call is not observed: only a hook-invoked
    `scan_prompt` / `prompt_recall` call is (D3, D4; an agent's own call keeps everything).
    Read ONCE when the call starts. With a rate above 0, nothing is held out -- and ONE stderr
    line says why -- when telemetry is off, when the event file cannot be appended to (D7), or
    when the call has no session (D5's choice is per session, and D8 cannot class a row with
    none)."""
    from refmatrix import telemetry
    if not observed(channel, invocation):
        return None
    rate, problem = read_rate(root)
    p = Plan(root=Path(root), channel=channel, session=session, rate=rate, store_rate=rate)
    if problem:
        _say(channel, f"rate setting unusable ({problem}); nothing held out")
        p.skip = f"rate setting unusable: {problem}"     # counted on the call's row too (T5)
    if rate > 0.0:
        if telemetry._disabled():
            p._stop("telemetry is off (REFMATRIX_NO_TELEMETRY), so no held_out row could be "
                    "written")
        elif not session:
            p._stop("the call has no session")
        else:
            reason = _not_appendable(Path(root) / telemetry.EVENTS_NAME)
            if reason:
                p._stop(reason)
    return p


# ---- the payload (D3: nothing takes the place) ----------------------------------------------

def _cut_range(it: dict) -> "tuple[int, int]":
    """The bytes an item owns in its payload: the renderer's `cut` (start relative to
    `offset_bytes`, length; `context.render_text_spans`), else its naming span (a recall pack's
    hook line, newline included)."""
    off = int(it["offset_bytes"])
    rel, n = it.get("cut") or (0, int(it["bytes"]))
    return off + int(rel), off + int(rel) + int(n)


def _cut_ranges(it: dict) -> "list[tuple[int, int]]":
    """Every byte range an item owns: its `cut` and, in the scan's relational form (24.6 R10),
    its prose entry after the rows (`cuts_extra`, each `(start relative to offset_bytes,
    length)`)."""
    off = int(it["offset_bytes"])
    return [_cut_range(it)] + [(off + int(r), off + int(r) + int(n))
                               for r, n in it.get("cuts_extra") or ()]


def _overlaps(a: "tuple[int, int]", b: "tuple[int, int]") -> bool:
    return a[0] < b[1] and b[0] < a[1]


def withhold(payload: bytes, items: "list[dict]", chosen: "list[int]",
             extra: "list[tuple[int, int]]" = (), applied: "list | None" = None
             ) -> "tuple[bytes, list[dict], list[int]]":
    """Remove the chosen items' bytes from `payload`: (new payload, the items that stay with
    their offsets moved, the indices actually withheld). An item whose bytes cannot be removed
    without cutting into an item that stays (an anchor whose line also names an attached
    memory) is NOT withheld: a half-cut item is neither delivered nor withheld. Nothing is
    added: the payload is the base payload minus the withheld spans (AC-4).

    `extra` (L291 (1) B1) are byte ranges of `payload` that go too when they hold no item that
    stays: a scan section whose every item is withheld (its `=== context for` line names its
    anchor). The ones removed are appended to `applied`."""
    chosen_set = {i for i in chosen if items[i].get("offset_bytes") is not None}
    while True:
        cuts = {i: _cut_ranges(items[i]) for i in chosen_set}
        # What stays keeps its naming span and (24.6 R10) its prose entry, so a block whose
        # label a kept entry still sits under is never cut.
        keep_spans = [(int(it["offset_bytes"]), int(it["offset_bytes"]) + int(it["bytes"] or 0))
                      for j, it in enumerate(items)
                      if j not in chosen_set and it.get("offset_bytes") is not None]
        keep_spans += [r for j, it in enumerate(items)
                       if j not in chosen_set and it.get("offset_bytes") is not None
                       for r in _cut_ranges(it)[1:]]
        bad = {i for i, cs in cuts.items()
               if any(_overlaps(c, k) for c in cs for k in keep_spans)}
        if not bad:
            break
        chosen_set -= bad
    n = len(payload)
    whole = [(int(a), int(b)) for a, b in dict.fromkeys(tuple(r) for r in extra)
             if chosen_set and not any(_overlaps((int(a), int(b)), k) for k in keep_spans)]
    if applied is not None:
        applied.extend(whole)
    ranges = sorted((max(0, a), min(n, b))
                    for a, b in [r for cs in cuts.values() for r in cs] + whole)
    merged: "list[list[int]]" = []
    for a, b in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out = bytearray()
    pos = 0
    for a, b in merged:
        out += payload[pos:a]
        pos = b
    out += payload[pos:]

    def shift(x: "int | None") -> "int | None":
        if x is None:
            return None
        return int(x) - sum(b - a for a, b in merged if b <= int(x))

    kept: "list[dict]" = []
    for j, it in enumerate(items):
        if j in chosen_set:
            continue
        it = dict(it)
        it["offset_bytes"] = shift(it.get("offset_bytes"))
        it["body_offset_bytes"] = shift(it.get("body_offset_bytes"))
        kept.append(it)
    return bytes(out), kept, sorted(chosen_set)


_FOOTER_RE = re.compile(rb"\[~(\d+) tokens, (\d+) neighbors, degree=(\d+)\]")


def _inside(x: int, ranges: "list[tuple[int, int]]") -> bool:
    return any(a <= x < b for a, b in ranges)


def footer_edits(base: bytes, payload: bytes, items: "list[dict]", done: "list[int]",
                 gone: "list[tuple[int, int]]" = ()) -> "list[tuple[int, int, bytes]]":
    """L291 (9) M1: each context section's footer (`[~N tokens, M neighbors, degree=D]`,
    `context.render_text`) recomputed after `withhold`, as edits of `payload`, so a section
    that lost items does not show its base counts (a footer that disagrees with what is printed
    tells the agent something was withheld). Per section (the bytes up to its footer in
    `base`): M less the withheld neighbour entries (`grep_floor` marks an entry; the anchor and
    its attached memory are not neighbours), N less the withheld bytes / 4
    (`context.estimate_tokens`'s rate), never below 1. A footer inside a removed whole section
    (`gone`) has no counterpart. When the footers left do not line up, nothing is edited
    (nothing is guessed).

    bug-348 MEH-c1 (L298 (2)): the bytes a section lost are measured, not summed from its
    items: its bytes in `base` (from the footer before it) less the whole sections removed
    there (`gone` ranges that are a `section_cut`), against its bytes in `payload`. So every
    cut counts, an emptied group's label and blank line included, and a removed whole section
    is never charged to the footer after it."""
    gone = [(int(a), int(b)) for a, b in gone]
    old = [m for m in _FOOTER_RE.finditer(base) if not _inside(m.start(), gone)]
    new = list(_FOOTER_RE.finditer(payload))
    if not old or len(old) != len(new) or not done:
        return []
    sections = {tuple(int(x) for x in c) for it in items if (c := it.get("section_cut"))}
    whole = [g for g in gone if g in sections]
    lost_n = [0] * len(old)
    lost_b = [0] * len(old)
    for k, (mo, mn) in enumerate(zip(old, new)):
        b0 = old[k - 1].end() if k else 0
        p0 = new[k - 1].end() if k else 0
        w = sum(min(b, mo.start()) - max(a, b0) for a, b in whole if a < mo.start() and b > b0)
        lost_b[k] = (mo.start() - b0 - w) - (mn.start() - p0)
    ends = [m.start() for m in old]
    for i in done:
        it = items[i]
        if it.get("offset_bytes") is None:
            continue
        a, _b = _cut_range(it)
        k = next((k for k, e in enumerate(ends) if a < e), None)
        if k is None or _inside(a, whole):
            continue
        if "grep_floor" in it and not it.get("attached"):
            lost_n[k] += 1
    edits = []
    for k, m in enumerate(new):
        if lost_b[k] <= 0 and not lost_n[k]:
            continue
        tok, nb, deg = (int(x) for x in m.groups())
        edits.append((m.start(), m.end(),
                      (f"[~{max(1, tok - lost_b[k] // 4)} tokens, {max(0, nb - lost_n[k])} "
                       f"neighbors, degree={deg}]").encode("utf-8")))
    return edits


def header_edits(payload: bytes, items: "list[dict]", gone: "list[tuple[int, int]]"
                 ) -> "list[tuple[int, int, bytes]]":
    """L291 (1) B1: a scan tier header (`# refmatrix context for prompt-mentioned symbols:
    a, b, c`) no longer lists a section `withhold` removed whole (`gone`), as edits of
    `payload`: the agent is told of no symbol whose section is not there.

    L317 (bug-348): a tier whose every section went loses its header too, with the blank
    line before it (or, at the head of the payload, the newlines after it): rate 0 prints a
    tier header only above a section (it rides on the tier's first bundle)."""
    gone_set = {tuple(int(x) for x in g) for g in gone}
    tiers: "dict[str, tuple[list[str], set]]" = {}
    sections: "dict[str, set]" = {}
    for it in items:
        hdr, names, cut = it.get("tier_header"), it.get("tier_names"), it.get("section_cut")
        if not hdr or not names:
            continue
        t = tiers.setdefault(hdr, (list(names), set()))
        if cut:
            sections.setdefault(hdr, set()).add(tuple(int(x) for x in cut))
        if cut and tuple(int(x) for x in cut) in gone_set and it.get("cue_of"):
            t[1].add(it["cue_of"])
    edits = []
    pos = 0
    for hdr, (names, drop) in tiers.items():
        hb = hdr.encode("utf-8")
        at = payload.find(hb, pos)
        if at < 0:
            continue
        pos = at + len(hb)
        secs = sections.get(hdr) or set()
        if secs and secs <= gone_set:
            a, b = at, at + len(hb)
            if payload[:a].endswith(b"\n\n"):
                a -= 2
            elif a == 0:
                while b < len(payload) and payload[b:b + 1] == b"\n":
                    b += 1
            edits.append((a, b, b""))
            continue
        if not drop:
            continue
        head = hdr[:len(hdr) - len(", ".join(names))]
        edits.append((at, at + len(hb),
                      (head + ", ".join(n for n in names if n not in drop)).encode("utf-8")))
    return edits


_S_ROW_RE = re.compile(rb"^#\d+ \S+ \[[^\]\s]+\]")


def legend_edits(payload: bytes) -> "list[tuple[int, int, bytes]]":
    """Task 24.6 A1 (5), L298 (2): the scan's `# legend` (relational form S, task 24.6 R10)
    rebuilt from the rows `withhold` kept, as an edit of `payload`, so a rate-1 payload is one
    rate 0 could produce: rate 0 lists exactly the codes its delivered rows use, in the order
    they first appear (`scan._finish`). A code no kept row uses goes; with no row left the
    legend goes whole, its blank line with it. Reads the payload's own row lines (`#<rank>
    <id> [<kind>] [@<path>] <cells> n=<k>`); the legend texts are the payload's own."""
    if not payload.startswith(b"# legend\n"):
        return []
    end = payload.find(b"\n\n")
    whole = end < 0          # nothing after the legend (every section went, its blank line too)
    if whole:
        end = len(payload.rstrip(b"\n"))
    texts: "dict[bytes, bytes]" = {}
    for ln in payload[len(b"# legend\n"):end].split(b"\n"):
        code, sep, text = ln.partition(b" = ")
        if sep:
            texts[code] = text
    used: "list[bytes]" = []
    for ln in ([] if whole else payload[end + 2:].split(b"\n")):
        if not _S_ROW_RE.match(ln):
            continue
        for tok in ln.split(b" ")[2:]:
            if tok.startswith((b"[", b"@", b"n=")):
                continue
            code = tok.split(b":", 1)[0]
            if code in texts and code not in used:
                used.append(code)
    if list(texts) == used:
        return []
    if not used:
        return [(0, len(payload) if whole else end + 2, b"")]
    new = b"\n".join([b"# legend"] + [c + b" = " + texts[c] for c in used])
    return [(0, end, new)]


def apply_edits(payload: bytes, kept: "list[dict]", edits: "list[tuple[int, int, bytes]]"
                ) -> "tuple[bytes, list[dict]]":
    """Replace `payload`'s [start, end) ranges (none overlapping) with new bytes and move the
    `kept` items after each by its length change."""
    if not edits:
        return payload, kept
    edits = sorted(edits)
    out = bytearray()
    pos = 0
    for a, b, text in edits:
        out += payload[pos:a] + text
        pos = b
    out += payload[pos:]

    def shift(x):
        if x is None:
            return None
        return int(x) + sum(len(t) - (b - a) for a, b, t in edits if b <= int(x))
    moved = []
    for it in kept:
        it = dict(it)
        it["offset_bytes"] = shift(it.get("offset_bytes"))
        it["body_offset_bytes"] = shift(it.get("body_offset_bytes"))
        moved.append(it)
    return bytes(out), moved


def emptied_anchors(items: "list[dict]", done: "list[int]") -> "list[int]":
    """L317 (bug-348's residue; L298 (2): a rate-1 payload looks like one rate 0 could
    produce): the indices of kept anchors that go with their section. A symbol section
    (`section_cut`) qualifies when every group entry in it (`group_cut`) was withheld and its
    only other item is its anchor, a concept no arm can choose (pathless: `eligible` is
    false). Rate 0 never prints an anchor with no entries: scan-prompt drops a bundle whose
    rows were all shown earlier (`scan._drop_shown`), its anchor retrieved and not delivered,
    so the caller cuts the section whole and the anchor gets no row but `retrieved` (it was
    never chosen, so no `held_out` row either). A section that keeps another item (an attached
    memory, L298 (1) G3) is left as it is."""
    done_set = set(done)
    by_section: "dict[tuple, list[int]]" = {}
    for i, it in enumerate(items):
        c = it.get("section_cut")
        if c and it.get("offset_bytes") is not None:
            by_section.setdefault(tuple(int(x) for x in c), []).append(i)
    out: "list[int]" = []
    for idx in by_section.values():
        entries = [i for i in idx if items[i].get("group_cut")]
        others = [i for i in idx if not items[i].get("group_cut")]
        if not entries or not all(i in done_set for i in entries):
            continue
        if len(others) != 1 or others[0] in done_set:
            continue
        anchor = items[others[0]]
        if _event_kind(anchor) == "concept" and not eligible(anchor):
            out.append(others[0])
    return out


def held_rows(items: "list[dict]", idx: "list[int]", retrieved: "list[dict]") -> "list[dict]":
    """ONE `held_out` item per withheld key (a key withheld at several spans is one row), with
    the call's own retrieved rank (AC-2) and no span."""
    def rkey(it: dict) -> tuple:
        return (it.get("entity_id") if it.get("entity_id") is not None else it.get("id"),
                it.get("name"), _event_kind(it))
    rank_of: dict = {}
    for it in retrieved:
        rank_of.setdefault(rkey(it), it.get("rank"))
    by_name: dict = {}
    for it in retrieved:
        by_name.setdefault((it.get("name"), _event_kind(it)), it.get("rank"))
    out: "list[dict]" = []
    seen: set = set()
    for i in idx:
        it = items[i]
        k = item_key(it)
        if k in seen:
            continue
        seen.add(k)
        h = {kk: v for kk, v in it.items() if kk not in ("cut",)}
        r = rank_of.get(rkey(it))
        h["rank"] = r if r is not None else by_name.get((it.get("name"), _event_kind(it)))
        h["offset_bytes"] = h["bytes"] = h["body_offset_bytes"] = h["body_bytes"] = None
        out.append(h)
    return out


# ---- the cue and the path (D2) --------------------------------------------------------------

def gate_terms(prompt: "str | None") -> "list[str]":
    """The prompt's gate terms: its identifier-shaped candidates (`scan.extract_candidates`)
    minus the ONE shared stoplist (`scan._PROMPT_STOPWORDS`, feedback_reuse_shared_stoplist).
    `cue_n` is their count; a term with no concept is counted and dropped."""
    from refmatrix.scan import _PROMPT_STOPWORDS, extract_candidates
    return [c for c in extract_candidates(prompt or "") if c.lower() not in _PROMPT_STOPWORDS]


def cue_and_paths(s, terms: "list[str]", names: "list[str]", ids: "list[int]"
                  ) -> "tuple[list[int], dict[str, int], dict[int, str | None]]":
    """ONE read on the store the call already holds (risk 4): the concept ids of `terms`, in
    prompt order, de-duplicated (a term no concept spells is dropped: a case-insensitive name
    match, the scan's second resolution step), the concept id of each section name in `names`,
    and the `path` of each catalog id in `ids`."""
    con = s._read()
    want = sorted({t.lower() for t in terms} | {n.lower() for n in names})
    by_lower: "dict[str, int]" = {}
    by_name: "dict[str, int]" = {}
    for i in range(0, len(want), 500):
        chunk = want[i:i + 500]
        if not chunk:
            continue
        marks = ",".join("?" for _ in chunk)
        for cid, name in con.execute(
                f"SELECT id, name FROM entities WHERE kind = 'concept' AND lower(name) IN "
                f"({marks}) ORDER BY id", chunk).fetchall():
            by_lower.setdefault(str(name).lower(), int(cid))
            by_name.setdefault(str(name), int(cid))
    term_ids: "list[int]" = []
    for t in terms:
        cid = by_lower.get(t.lower())
        if cid is not None and cid not in term_ids:
            term_ids.append(cid)
    name_ids = {n: by_name.get(n, by_lower.get(n.lower())) for n in names}
    paths: "dict[int, str | None]" = {}
    uniq = sorted({int(x) for x in ids if x is not None})
    for i in range(0, len(uniq), 500):
        chunk = uniq[i:i + 500]
        marks = ",".join("?" for _ in chunk)
        for eid, path in con.execute(f"SELECT id, path FROM entities WHERE id IN ({marks})",
                                     chunk).fetchall():
            paths[int(eid)] = path
    return term_ids, {n: c for n, c in name_ids.items() if c is not None}, paths


def cue_ids(store, terms: "list[str]") -> "tuple[list[int], dict[str, list[int]]]":
    """L280 (2): the concept ids of `terms`, in prompt order, de-duplicated, resolved by the
    store the recall leg already holds (`resolve_concept_ids_many`, one indexed SELECT on
    `canonical_name`, every partition), and `{term: ids}` (L291 (3): the item whose name a term
    spells gets that concept as its `name_cid`). The daemon's `memory_recall` op and the replica
    leg call it, so prompt recall's cue costs no second snapshot open."""
    if not terms:
        return [], {}
    got = store.resolve_concept_ids_many(list(terms), all_partitions=True)
    out: "list[int]" = []
    by_term: "dict[str, list[int]]" = {}
    for t in terms:
        ids = [int(c) for c in (got.get(t) or [])]
        by_term[t] = ids
        for cid in ids:
            if cid not in out:
                out.append(cid)
    return out, by_term


# L291 (8) S3: the longest a recall leg waits for its cue lookup; each leg also caps it by the
# call's remaining budget. `RMX_CUE_LOOKUP_TIMEOUT_S` is its test-sized knob, read where the
# wait happens (the daemon's process for its leg, the CLI's for the replica leg).
CUE_LOOKUP_TIMEOUT_S = 5.0


def cue_lookup_timeout(left_s: "float | None" = None) -> float:
    """`min(CUE_LOOKUP_TIMEOUT_S or its knob, the call's remaining budget)`."""
    raw = os.environ.get("RMX_CUE_LOOKUP_TIMEOUT_S")
    try:
        t = float(raw) if raw not in (None, "") else CUE_LOOKUP_TIMEOUT_S
    except ValueError:
        print(f"rmx: RMX_CUE_LOOKUP_TIMEOUT_S={raw!r} is not a number; using "
              f"{CUE_LOOKUP_TIMEOUT_S:g}", file=sys.stderr)
        t = CUE_LOOKUP_TIMEOUT_S
    if left_s is not None:
        t = min(t, max(0.0, float(left_s)))
    return max(0.0, t)


class CueLookup:
    """`cue_ids` started on its own thread so it runs WHILE the recall embeds the query (the
    model call needs no store): L280 (2)'s ids then add about nothing to the recall's latency
    (AC-13 band; a warm canonical lookup measured 14 ms p50 / 20 ms p95 on the live copy under
    load, 2026-11-26). `reply(timeout)` returns `{"cue_ids", "cue_by_term"}` or
    `{"cue_error"}`. The bound is on the LOOKUP's own time from its start (L291 (8) S3): a lookup
    that took longer than `timeout` is discarded and said, even when it finished during the
    embedding, so the bound means the same whatever the embedding cost. A failure never reaches
    the recall."""

    def __init__(self, fn):
        import threading
        self._out: dict = {}
        self._t0 = time.monotonic()
        self._took: "float | None" = None
        self._t = threading.Thread(target=self._run, args=(fn,), name="u1-cue", daemon=True)
        self._t.start()

    def _run(self, fn) -> None:
        try:
            self._out["cue_ids"], self._out["cue_by_term"] = fn()
        except Exception as e:  # noqa: BLE001 -- returned to the caller, which counts it
            self._out["cue_error"] = f"{type(e).__name__}: {e}"
        finally:
            self._took = time.monotonic() - self._t0

    def reply(self, timeout: float) -> dict:
        self._t.join(max(0.0, timeout - (time.monotonic() - self._t0)))
        took = self._took
        if self._t.is_alive() or took is None or took > timeout:
            return {"cue_error": f"the cue lookup did not finish within {timeout:g}s"}
        return dict(self._out)


def cue_from_resolved(terms: "list[str]", resolved: "dict[str, tuple[int, str]]"
                      ) -> "tuple[list[int], dict[str, int]]":
    """The scan's own resolution (`scan.match_concepts(resolved=...)`: concept name ->
    (id, the prompt token that resolved to it)) as (the gate terms' concept ids in prompt
    order, de-duplicated; {concept name: id})."""
    by_token: "dict[str, list[int]]" = {}
    for _name, (cid, tok) in resolved.items():
        by_token.setdefault(tok, []).append(int(cid))
    ids: "list[int]" = []
    for t in terms:
        for cid in by_token.get(t, []):
            if cid not in ids:
                ids.append(cid)
    return ids, {n: int(c) for n, (c, _t) in resolved.items()}


def canon(name: "str | None") -> str:
    """One spelling for matching an item's name against a prompt term or a concept name: the
    store's own `canonicalize_name` (the form `canonical_name` indexes)."""
    from refmatrix.identifier import canonicalize_name
    return canonicalize_name(str(name or "")) or str(name or "").lower()


def name_map(pairs) -> "dict[str, int]":
    """`{canonical name: concept id}` from (name, id) pairs, first id kept: the prompt's own
    concepts, by the name the prompt spelled them with (L291 (3) B3)."""
    out: "dict[str, int]" = {}
    for n, cid in pairs:
        if cid is not None:
            out.setdefault(canon(n), int(cid))
    return out


def _eid(it: dict) -> "int | None":
    v = it.get("entity_id") if it.get("entity_id") is not None else it.get("id")
    try:
        return int(v) if v is not None and not isinstance(v, bool) else None
    except (TypeError, ValueError):
        return None


def _file_of_name(name: "str | None", project: "Path | None") -> "str | None":
    """A doc / code item the catalog gives no path (the grep floor's file hits carry no id,
    named by their path relative to the project): its file, when the name's file part (before
    `::` / `#`) is an existing file, absolute or under `project`."""
    if not name:
        return None
    part = re.split(r"::|#", str(name), maxsplit=1)[0]
    if not part:
        return None
    q = Path(part)
    if not q.is_absolute():
        if project is None:
            return None
        q = Path(project) / q
    return str(q) if q.is_file() else None


def _project_relative(p: str, project: "Path | None") -> str:
    """D9: a file under the project is stored relative to it (T13 allows either form; the
    report resolves it against the row's `root`): about 40 B less per row on the live tree."""
    if project is None or not os.path.isabs(p):
        return p
    try:
        return Path(p).relative_to(Path(project)).as_posix()
    except ValueError:
        try:
            return Path(os.path.realpath(p)).relative_to(
                Path(os.path.realpath(project))).as_posix()
        except ValueError:
            return p


def set_paths(items: "list[dict]", paths: "dict[int, str | None]",
              project: "Path | None") -> None:
    """Each item's `path`, in place: the catalog row's file, else a memory's
    `metadata.source_path`, else (a doc / code hit with no catalog path) the file its name
    spells under `project`; project-relative when under it (D9). Runs BEFORE `Plan.select`,
    which chooses the arm by file (L291 (1))."""
    for it in items:
        eid = _eid(it)
        p = paths.get(eid) if eid is not None else None
        if not p:
            md = it.get("metadata") if isinstance(it.get("metadata"), dict) else {}
            p = md.get("source_path") or it.get("source_path")
        if not p and _event_kind(it) in ("doc", "code"):
            p = _file_of_name(it.get("name"), project)
        it["path"] = _project_relative(str(p), project) if p else None


def annotate(items: "list[dict]", *, term_ids: "list[int]", name_ids: "dict[str, int]",
             names: "dict[str, int] | None" = None, terms: "list[str]" = ()) -> None:
    """Set each item's `cue`, `name_cid` and `cue_named` in place. An item a symbol section
    rendered (`cue_of` = the section's concept, scan) is cued by that concept when a prompt
    term spelled it; a content-leg item, a prompt recall hit, or an expansion the prompt's
    terms seeded, by the prompt's term concepts (at most `CUE_CAP`). `name_cid` (L291 (3) B3,
    recorded at write time) is the concept id of the item's own name when the prompt spelled
    it (`names`, a `name_map`), else None: the report compares it with the cue, since the cue
    holds concept ids and the item's entity id is not one.

    `cue_named` (bug-348, L309 (2)) is True when one of the prompt's gate `terms` has the
    item's name's canonical form (`canon`), whether or not a concept has that name: about 36%
    of the live memory names had none (bsd-u1-c S-c1, 2026-11-27), so `name_cid` could never
    fire for them. A boolean only: no term text reaches the row."""
    allc = term_ids[:CUE_CAP]
    known = set(term_ids)
    names = names or {}
    spelled = {canon(t) for t in terms}
    for it in items:
        src = it.get("cue_of")
        cid = name_ids.get(src) if src else None
        it["cue"] = [cid] if cid is not None and cid in known else list(allc)
        nc = names.get(canon(it.get("name")))
        it["name_cid"] = nc if nc is not None and nc in known else None
        it["cue_named"] = bool(it.get("name")) and canon(it.get("name")) in spelled


# ---- the activity mode (D2b) ----------------------------------------------------------------

def is_test_command(cmd: str) -> bool:
    """A Bash command the test-to-file hook classes as a test run."""
    return bool(_TEST_RUNNER_RE.search(cmd or "")) and not _TEST_MENTION_RE.search(cmd or "")


def _tool_of(ev: dict) -> str:
    t = ev.get("tool")
    if isinstance(t, str) and t:
        return t
    parts = str(ev.get("terse") or "").split(None, 1)
    return parts[0] if parts else ""


def bucket(ev) -> str:
    """D2b: one ring event's bucket. Tool events by their tool (the first word of `terse`, the
    form `focus hook --event tool` writes); a Bash call is `test` when the test-to-file hook
    classes its command as a test, `search` when it is `rmx context` / `rmx grep`; a git
    milestone is `bash` (a Bash call made it); an `rmx` event is `search`; a refmatrix MCP tool
    under either client's prefix (`_MCP_TOOL_PREFIXES`) is `search` when its verb is a read
    (`_MCP_READ_TOOLS`), else `other`; every other event (a prompt, a reply, a reason) is
    `other` -- it still fills the window (T2)."""
    if not isinstance(ev, dict):
        return "other"
    kind = ev.get("kind")
    if kind == "rmx":
        return "search"
    if kind == "git":
        return "bash"
    if kind != "tool":
        return "other"
    tool = _tool_of(ev)
    if tool == "Read":
        return "read"
    if tool in ("Grep", "Glob"):
        return "search"
    for prefix, verb_prefix in _MCP_TOOL_PREFIXES:
        if tool.startswith(prefix):
            verb = verb_prefix + tool[len(prefix):]
            return "search" if verb in _MCP_READ_TOOLS else "other"
    if tool in _EDIT_TOOLS:
        return "edit"
    if tool in _AGENT_TOOLS:
        return "agent"
    if tool == "Bash":
        cmd = str(ev.get("detail") or "")
        if is_test_command(cmd):
            return "test"
        if _RMX_SEARCH_RE.search(cmd):
            return "search"
        return "bash"
    return "other"


def _ring_lines(path: Path) -> "list[bytes]":
    """The ring's complete lines that `Stm.events_n` counts (origin absent or `parent`), in
    order. Raises OSError for a ring that exists and cannot be read."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return []
    out: "list[bytes]" = []
    for ln in data.split(b"\n")[:-1]:            # the piece after the last newline is torn
        if b'"origin"' in ln:
            try:
                if json.loads(ln).get("origin") not in (None, "parent"):
                    continue
            except (ValueError, AttributeError):
                pass
        out.append(ln)
    return out


def _ring_window(path: Path, events_n: "int | None") -> "list[bytes]":
    """The last `MODE_WINDOW` of the ring's first `events_n` counted lines. A ring never
    trimmed reaches MBs (3.7 MB measured, 2026-11-26), and this runs on every prompt: when no
    line carries `origin` (none does until 19.0 R2) every complete line counts, so the window
    is found from the end by newline positions instead of splitting the whole file."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return []
    if b'"origin"' in data:
        lines = _ring_lines(path)
        if isinstance(events_n, int):
            lines = lines[:max(0, events_n)]
        return lines[-MODE_WINDOW:]
    total = data.count(b"\n")                    # complete lines (a torn tail is not one)
    stop = total if not isinstance(events_n, int) else max(0, min(total, events_n))
    start = max(0, stop - MODE_WINDOW)
    end = data.rfind(b"\n") + 1                  # just past the last complete line
    out: "list[bytes]" = []
    for idx in range(total - 1, start - 1, -1):  # line idx spans [prev newline + 1, end - 1)
        begin = data.rfind(b"\n", 0, end - 1) + 1
        if idx < stop:
            out.append(data[begin:end - 1])
        end = begin
    return out[::-1]


def mode_counts(root: Path, session: "str | None", events_n: "int | None"
                ) -> "tuple[dict | None, int | None]":
    """D2b: (`mode`, `mode_n`) over the session's last `MODE_WINDOW` ring events BEFORE the
    call -- the first `events_n` events (the call's pre-prompt count, `stm.phase_fields`), so
    the prompt the parallel input hook records is not one of them. No session: (None, None).
    Counts only: no path, command or text leaves the ring."""
    if not session:
        return None, None
    from refmatrix.stm import Stm
    try:
        window = _ring_window(Stm(root, session)._path, events_n)
    except OSError as e:
        print(f"rmx: mode not read (ring unreadable: {type(e).__name__}: {e})", file=sys.stderr)
        return None, None
    counts = dict.fromkeys(MODE_BUCKETS, 0)
    for ln in window:
        try:
            ev = json.loads(ln)
        except ValueError:
            ev = None
        counts[bucket(ev)] += 1
    return counts, len(window)


# ---- the report (D8, D9; `rmx telemetry --use`) ---------------------------------------------

CLASSES = ("already-held", "caused", "informed", "ignored", "unclassified")
POSITIVE = ("caused", "informed")
_GROWTH_WINDOW_S = 7 * 86400


def _event_epoch(ts) -> "float | None":
    """An event's UTC `ts` (`YYYY-MM-DDTHH:MM:SS.mmmZ`) as epoch seconds."""
    try:
        t = str(ts)
        base = calendar.timegm(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S"))
        frac = float("0" + t[19:].rstrip("Z")) if len(t) > 19 and t[19] == "." else 0.0
        return base + frac
    except (TypeError, ValueError):
        return None


def _ring_epoch(ts) -> "float | None":
    """A ring event's local `ts` (`%Y-%m-%dT%H:%M:%S`) as epoch seconds."""
    try:
        return time.mktime(time.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError, OverflowError):
        return None


def _norm(p: "str | None", base: "str | None" = None) -> "str | None":
    from refmatrix.telemetry import norm_path
    if not p:
        return None
    q = Path(str(p))
    if not q.is_absolute() and base:
        q = Path(base) / q
    return norm_path(q)


class _Ring(typing.NamedTuple):
    events: "list[tuple[int, dict, float | None]]"     # (index, event, epoch)
    name: str


def _read_ring(root: Path, session: str) -> "_Ring | None":
    from refmatrix.stm import Stm
    path = Stm(root, session)._path
    if not path.exists():
        return None
    out = []
    for i, ln in enumerate(_ring_lines(path)):
        try:
            ev = json.loads(ln)
        except ValueError:
            ev = {}
        if not isinstance(ev, dict):
            ev = {}
        out.append((i, ev, _ring_epoch(ev.get("ts"))))
    return _Ring(out, path.name)


def _touches(ev: dict) -> "set[str]":
    """The files a ring tool event touched with a file tool (D8: file tools only; no Bash
    paths -- the fuller matcher is 21.5 phase B's)."""
    if ev.get("kind") != "tool" or _tool_of(ev) not in _FILE_TOOLS:
        return set()
    return {n for r in (ev.get("refs") or []) if isinstance(r, str) and (n := _norm(r))}


def _compactions(ring: "_Ring | None") -> "list[float]":
    """The epochs of the ring's compaction events (`focus hook --event session-start` with
    source `compact` / `clear` writes one; L291 (7) S2), oldest first."""
    out = []
    for _i, ev, rt in (ring.events if ring is not None else []):
        if ev.get("kind") == "mark" and ev.get("compaction"):
            t = ev.get("t")
            t = float(t) if isinstance(t, (int, float)) and not isinstance(t, bool) else rt
            if t is not None:
                out.append(t)
    return sorted(out)


def _context_start(compactions: "list[float]", marker, t: "float | None") -> float:
    """D8's context of a delivery at `t`, from the session's compactions (L291 (7) S2): since
    the latest ring compaction event at or before `t`, from the session's start when none is.
    A ring with no compaction event (written before S2) falls back to the newest marker file,
    which bounds only the context after it (older markers are not kept)."""
    if compactions:
        if t is None:
            return float("-inf")
        before = [c for c in compactions if c <= t]
        return before[-1] if before else float("-inf")
    if marker is not None and t is not None and t >= float(marker.ts):
        return float(marker.ts)
    return float("-inf")


def _after_delivery(row: dict, ring_idx: int, ring_t: "float | None",
                    row_t: "float | None") -> bool:
    """Whether a ring event came after the delivery: by the ring position the call saw
    (`stm_events_n`, exact), else by time (the ring stamps whole seconds: an event in the
    delivery's own second counts as after)."""
    n = row.get("stm_events_n")
    if isinstance(n, int) and not isinstance(n, bool):
        return ring_idx >= n
    if ring_t is None or row_t is None:
        return False
    return ring_t >= math.floor(row_t)


def _rate_difference(a: "tuple[int, int]", b: "tuple[int, int]"
                      ) -> "tuple[float, float, float] | None":
    """The difference in positive rate a - b with its 95% normal interval, or None when an
    arm has no classed row."""
    (pa, na), (pb, nb) = a, b
    if na == 0 or nb == 0:
        return None
    ra, rb = pa / na, pb / nb
    se = math.sqrt(ra * (1 - ra) / na + rb * (1 - rb) / nb)
    d = ra - rb
    return d, d - 1.96 * se, d + 1.96 * se


def report(root: Path, *, now: "float | None" = None) -> dict:
    """D8/D9: `rmx telemetry --use`, read-only. Reads `recall-events.jsonl`, the `used` events
    in it, each session's STM ring and compaction marker, and the instruction ledger; writes
    nothing. Every delivered / held_out row of the store (classed by `row_provenance`, the ONE
    classifier: malformed and test rows are excluded and counted) gets ONE class:

    - `unclassified` with a reason when it cannot be judged: `no session` (a SessionStart
      recall row, T14), `no ring` (its session's ring is gone), `no evidence route` (a term
      concept: the pilot found none);
    - `already-held`: the same key was delivered or held out earlier in this context (since
      the ring's last compaction event before it), or its file was touched before the delivery;
    - `caused`: an explicit `used` event references this delivery (or this held_out row) and
      the cue did not name the item (its `name_cid` is not in `cue` and `cue_named` is not
      true);
    - `informed`: a later main-loop Read / Edit / Write of the item's `path`, or an explicit
      use where the cue named the item;
    - `ignored`: none of these before the session ends.

    The same rules run on held-out rows (a positive is "touched anyway")."""
    from refmatrix import stm as stm_mod, telemetry
    root = Path(root)
    now = time.time() if now is None else float(now)
    p = root / telemetry.EVENTS_NAME
    rep: dict = {"log": str(p), "log_bytes": 0, "growth_7d_bytes": 0, "unparseable": 0,
                 "malformed": 0, "excluded_test_rows": 0, "rows": [], "groups": [],
                 "unclassified": {}}
    from refmatrix import jsonl_ledger
    data = jsonl_ledger.read_class_bytes(p)      # task 33.2 D5: the class, each row once
    rep["log_bytes"] = len(data)
    events: "list[tuple[int, dict, float | None]]" = []
    pieces = data.split(b"\n")
    for i, ln in enumerate(pieces):
        has_nl = i < len(pieces) - 1
        if not ln.strip():
            continue
        try:
            ev = json.loads(ln)
        except ValueError:
            ev = None
        if not isinstance(ev, dict):
            rep["unparseable"] += 1
            continue
        t = _event_epoch(ev.get("ts"))
        if t is not None and now - t <= _GROWTH_WINDOW_S:
            rep["growth_7d_bytes"] += len(ln) + (1 if has_nl else 0)
        cls = telemetry.row_provenance(ev, reader_root=root, source="events")
        if cls == "malformed":
            rep["malformed"] += 1
            continue
        if cls == "test_artifact":
            rep["excluded_test_rows"] += 1
            continue
        events.append((i, ev, t))

    def key(ev: dict) -> tuple:
        return (ev.get("name"), ev.get("kind"), ev.get("scope") or "project")

    delivered_by_sess: "dict[str, list[tuple[int, dict, float | None]]]" = {}
    used_by_ref: "dict[tuple, list[dict]]" = {}
    for i, ev, t in events:
        st, sess = ev.get("stage"), ev.get("session")
        # L291 (2) B2: an earlier held_out row of the key in the context holds it too, so both
        # arms count the same units (a repeat is `already-held` in either arm).
        if st in ("delivered", "held_out") and sess:
            delivered_by_sess.setdefault(sess, []).append((i, ev, t))
        elif st == "used" and sess:
            used_by_ref.setdefault((sess, ev.get("ref_query_id"), key(ev)), []).append(ev)

    rings: "dict[str, _Ring | None]" = {}
    markers: dict = {}
    unclassified: Counter = Counter()
    groups: "dict[tuple, Counter]" = {}
    for i, ev, t in events:
        if ev.get("stage") not in ("delivered", "held_out"):
            continue
        sess = ev.get("session")
        arm = ev.get("arm")
        row = {"session": sess, "query_id": ev.get("query_id"), "channel": ev.get("channel"),
               "name": ev.get("name"), "kind": ev.get("kind"), "arm": arm,
               "stage": ev.get("stage"), "ts": ev.get("ts"), "class": None, "reason": None,
               "evidence": None}
        cls, reason, evidence = _classify(root, i, ev, t, rings=rings, markers=markers,
                                          delivered=delivered_by_sess.get(sess) or [],
                                          used=used_by_ref, key=key, stm_mod=stm_mod)
        row["class"], row["reason"], row["evidence"] = cls, reason, evidence
        if cls == "unclassified":
            unclassified[reason] += 1
        rep["rows"].append(row)
        groups.setdefault((ev.get("channel"), ev.get("kind"), arm), Counter())[cls] += 1
    rep["unclassified"] = dict(sorted(unclassified.items()))
    for (ch, kind, arm), c in sorted(groups.items(), key=lambda kv: tuple(map(str, kv[0]))):
        pos = sum(c[x] for x in POSITIVE)
        denom = pos + c["ignored"]
        rep["groups"].append({"channel": ch, "kind": kind, "arm": arm, "n": sum(c.values()),
                              **{x: c[x] for x in CLASSES}, "positive": pos, "classed": denom,
                              "positive_rate": (pos / denom) if denom else None})
    diffs = []
    by_ck: "dict[tuple, dict]" = {}
    for g in rep["groups"]:
        by_ck.setdefault((g["channel"], g["kind"]), {})[g["arm"]] = g
    for (ch, kind), arms in sorted(by_ck.items(), key=lambda kv: tuple(map(str, kv[0]))):
        d, h = arms.get(telemetry.DELIVERED_ARM), arms.get(telemetry.HELD_OUT_ARM)
        if d is None or h is None:
            continue
        r = _rate_difference((d["positive"], d["classed"]), (h["positive"], h["classed"]))
        diffs.append({"channel": ch, "kind": kind,
                      "difference": None if r is None else r[0],
                      "interval_95": None if r is None else [r[1], r[2]]})
    rep["differences"] = diffs
    rep["units"] = _units(root)
    return rep


def _classify(root: Path, i: int, ev: dict, t: "float | None", *, rings: dict, markers: dict,
              delivered: list, used: dict, key, stm_mod) -> "tuple[str, str | None, object]":
    sess = ev.get("session")
    if not sess:
        return "unclassified", "no session", None
    if sess not in rings:
        rings[sess] = _read_ring(root, sess)
        markers[sess] = (_compactions(rings[sess]), stm_mod.last_marker(root, sess))
    ring = rings[sess]
    if ring is None:
        return "unclassified", "no ring", None
    if ev.get("kind") == "concept" and not ev.get("path"):
        # A term concept has no route; a concept with a path (a section anchor) is classed by
        # its file, the arm it was chosen by (L291 (1)).
        return "unclassified", "no evidence route", None
    k = key(ev)
    start = _context_start(*markers[sess], t)
    for j, d, dt in delivered:
        if j >= i or d.get("query_id") == ev.get("query_id") or key(d) != k:
            continue
        if dt is not None and dt >= start:
            return "already-held", None, {"earlier_query_id": d.get("query_id"),
                                          "ts": d.get("ts")}
    path = _norm(ev.get("path"), str(Path(ev.get("root") or root).parent))
    if path:
        for idx, rev, rt in ring.events:
            if _after_delivery(ev, idx, rt, t):
                continue
            if (rt is None or rt >= start) and path in _touches(rev):
                return "already-held", None, {"ring": ring.name, "line": idx,
                                              "tool": _tool_of(rev), "ts": rev.get("ts")}
    # L291 (3) B3: the cue holds concept ids; the item's own name's concept id (`name_cid`,
    # recorded at write time) is what the cue is compared with, never its entity id. bug-348:
    # or a prompt token spelled the item's name (`cue_named`, recorded at write time); a row
    # written before that field existed is classed by the concept rule alone.
    cue = ev.get("cue") or []
    ncid = ev.get("name_cid")
    named = (ncid is not None and ncid in cue) or ev.get("cue_named") is True
    for u in used.get((sess, ev.get("query_id"), k)) or []:
        evidence = {"used_query_id": u.get("query_id"), "used_evidence": u.get("evidence"),
                    "ts": u.get("ts")}
        if named:
            return "informed", None, {**evidence, "cue_named_item": True}
        return "caused", None, evidence
    if path:
        for idx, rev, rt in ring.events:
            if _after_delivery(ev, idx, rt, t) and path in _touches(rev):
                return "informed", None, {"ring": ring.name, "line": idx,
                                          "tool": _tool_of(rev), "ts": rev.get("ts")}
    return "ignored", None, None


def _units(root: Path) -> dict:
    """AC-11: the I1 units' deliveries (the instruction ledger, task-I1.b2 #d7), listed per
    unit as delivered observations; their outcome is the context review's (task I1.i), never
    judged here."""
    from refmatrix import instructions, telemetry
    lp = instructions.ledger_path(root)
    if not lp.exists():
        return {"measured": False, "ledger": str(lp)}
    return {"measured": True, "ledger": str(lp), **telemetry.instructions_view(root)}


def _rate(x: "float | None") -> str:
    return "-" if x is None else f"{x:.2f}"


def report_lines(rep: dict) -> "list[str]":
    """The text form: plain lines (never a rich table that wraps)."""
    out = [f"use observations · {rep['log']}",
           f"log_bytes={rep['log_bytes']} growth_7d_bytes={rep['growth_7d_bytes']} "
           f"rows={len(rep['rows'])} unparseable={rep['unparseable']} "
           f"malformed={rep['malformed']} excluded_test_rows={rep['excluded_test_rows']}",
           "classes by channel / kind / arm (positive = caused + informed, over caused + "
           "informed + ignored):"]
    for g in rep["groups"]:
        out.append(f"  {g['channel']} {g['kind']} {g['arm']}: n={g['n']} "
                   + " ".join(f"{c}={g[c]}" for c in CLASSES)
                   + f" positive_rate={_rate(g['positive_rate'])}")
    for d in rep.get("differences") or []:
        if d["difference"] is None:
            out.append(f"  {d['channel']} {d['kind']} difference delivered - held-out: n/a "
                       f"(an arm has no classed row)")
        else:
            lo, hi = d["interval_95"]
            out.append(f"  {d['channel']} {d['kind']} difference delivered - held-out: "
                       f"{d['difference']:+.3f} (95% interval {lo:+.3f} .. {hi:+.3f})")
    unc = rep.get("unclassified") or {}
    out.append("unclassified: " + (", ".join(f"{r}={n}" for r, n in unc.items()) or "0"))
    u = rep.get("units") or {}
    if not u.get("measured"):
        out.append(f"units: not measured (no instruction ledger at {u.get('ledger')}); their "
                   f"outcome is owned by task I1.i's context review")
    else:
        units = u.get("units") or []
        out.append(f"units: {len(units)} unit/agent entr{'y' if len(units) == 1 else 'ies'} "
                   f"delivered (instruction ledger), {u.get('unreadable_lines', 0)} unreadable "
                   f"line(s); their outcome is the context review's (task I1.i), not judged "
                   f"here")
        if u.get("error"):
            out.append(f"  ledger unreadable: {u['error']}")
        for g in units:
            name = g.get("name") or g["unit"]
            oc = ", ".join(f"{k} {v}" for k, v in sorted(g["outcomes"].items()))
            who = f"  agent {g['agent_type']}" if g.get("agent_type") else ""
            out.append(f"  unit {name}: {oc}{who}")
    return out
