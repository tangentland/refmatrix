#!/usr/bin/env python3
"""Rebuild the full context a Claude Code session started with, from its transcript.

Claude Code's transcript (`~/.claude/projects/<slug>/<session>.jsonl`) records each model request
as an `api-request` row whose `shapeHash` names an `api-request-shape` row (the system prompt
blocks and the tool definitions) and whose `tail` lists `api-request-blob` hashes (the messages,
in order). Shapes and blobs are written once and referenced by hash afterwards. The first request
after a session start (the file's first, or the first after a `compact_boundary`) is therefore the
exact context the model was given at that start: system prompt, tools, CLAUDE.md files, hook
output, skill and agent listings, the compaction summary. Its reply's `usage` gives the exact
input-token count.

Why (the user, 2026-12-09): to keep samples of what a session start costs and carries, in
`docs/context_samples/`. The repo is public on push, so the render redacts e-mail addresses and
the auto-mode rules block (it describes the user's organisations and their environments) and
prints every remaining hit of a sensitive-term list for the lead to read before committing.

Usage:
  scripts/session-context.py <transcript.jsonl | session id> [--at first|compact:<n>|compact:-1]
                             [--out FILE]
`--at first` (default) is the session's first request; `compact:-1` the request after its last
compaction, `compact:1` after its first.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECTS = Path.home() / ".claude" / "projects"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
AUTO_MODE = re.compile(r"## Auto mode rules\n.*?(?=</system-reminder>)", re.S)
# Printed, not redacted: the lead reads each hit before the sample is committed.
SENSITIVE = re.compile(
    r"at0l|atollogy|thinkiq|uplabs|enduris|databricks|tiq-(?:dev|prd)|bitbucket|"
    r"password|api[_-]?key|secret|sk-ant-|ghp_|xox[bp]-|BEGIN [A-Z ]*PRIVATE KEY", re.I)


def resolve(arg: str) -> Path:
    p = Path(arg).expanduser()
    if p.is_file():
        return p
    hits = sorted(PROJECTS.glob(f"*/{arg}*.jsonl"))
    if len(hits) != 1:
        sys.exit(f"session-context: {arg!r} names {len(hits)} transcripts; give the path")
    return hits[0]


def redact(text: str, counts: dict) -> str:
    def _auto(m: re.Match) -> str:
        counts["auto-mode rules blocks"] = counts.get("auto-mode rules blocks", 0) + 1
        return (f"[auto-mode rules redacted: {len(m.group(0).encode())} bytes, the user's "
                "organisations and their environments]\n")
    text = AUTO_MODE.sub(_auto, text)
    n = len(EMAIL.findall(text))
    if n:
        counts["e-mail addresses"] = counts.get("e-mail addresses", 0) + n
    return EMAIL.sub("[e-mail redacted]", text)


def block_text(b: dict) -> tuple[str, str]:
    """(label, text) for one message content block."""
    t = b.get("type", "?")
    if t == "text":
        return "text", b.get("text", "")
    if t == "tool_use":
        return f"tool_use {b.get('name')} {b.get('id')}", json.dumps(b.get("input"), indent=1)
    if t == "tool_result":
        c = b.get("content")
        if isinstance(c, list):
            c = "\n".join(x.get("text", f"[{x.get('type')} block]") for x in c)
        return f"tool_result {b.get('tool_use_id')}", str(c or "")
    if t in ("thinking", "redacted_thinking"):
        return t, f"[{t} block, {len(json.dumps(b))} bytes, not rendered]"
    return t, json.dumps(b, indent=1)


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("transcript")
    ap.add_argument("--at", default="first")
    ap.add_argument("--out")
    a = ap.parse_args()
    path = resolve(a.transcript)

    rows = []
    with path.open() as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                rows.append({})
    shapes = {r["shapeHash"]: r["shape"] for r in rows if r.get("type") == "api-request-shape"}
    blobs = {r["hash"]: r["message"] for r in rows if r.get("type") == "api-request-blob"}
    bounds = [i for i, r in enumerate(rows)
              if r.get("type") == "system" and r.get("subtype") == "compact_boundary"]

    if a.at == "first":
        start, label = 0, "the session's first request"
    else:
        m = re.fullmatch(r"compact:(-?\d+)", a.at)
        if not m:
            sys.exit("session-context: --at is first or compact:<n>")
        k = int(m.group(1))
        try:
            start = bounds[k - 1 if k > 0 else k]
        except IndexError:
            sys.exit(f"session-context: {len(bounds)} compactions in {path.name}, no {a.at}")
        idx = bounds.index(start) + 1
        label = f"the first request after compaction {idx} of {len(bounds)}"

    req_i = next((i for i in range(start, len(rows)) if rows[i].get("type") == "api-request"),
                 None)
    if req_i is None:
        sys.exit(f"session-context: no api-request after record {start}")
    req = rows[req_i]
    shape = shapes.get(req["shapeHash"])
    if shape is None:
        sys.exit(f"session-context: shape {req['shapeHash'][:12]} not in {path.name}")
    missing = [h for h in req["tail"] if h not in blobs]
    if missing:
        sys.exit(f"session-context: {len(missing)} message blob(s) not in {path.name}")
    msgs = [blobs[h] for h in req["tail"]]
    reply = next((r for r in rows[req_i:] if r.get("type") == "assistant"
                  and r.get("requestRef") in (None, req.get("id"))), None)
    usage = (reply or {}).get("message", {}).get("usage", {})
    version = next((r.get("version") for r in rows[req_i:] if r.get("version")), "?")

    counts: dict = {}
    system = [redact(b.get("text", json.dumps(b)), counts) for b in shape["system"]]
    tools = [(t.get("name", "?"), redact(json.dumps(t, indent=1), counts)) for t in shape["tools"]]
    rendered = []
    for m in msgs:
        c = m.get("content")
        blocks = [{"type": "text", "text": c}] if isinstance(c, str) else (c or [])
        rendered.append((m.get("role"), [(lab, redact(txt, counts))
                                         for lab, txt in map(block_text, blocks)]))

    nb = lambda s: len(s.encode())  # noqa: E731
    sys_b = sum(map(nb, system))
    tool_b = sum(nb(t) for _, t in tools)
    msg_b = sum(nb(t) for _, bl in rendered for _, t in bl)
    cw, cr = usage.get("cache_creation_input_tokens", 0), usage.get("cache_read_input_tokens", 0)
    un = usage.get("input_tokens", 0)
    out = [
        "# Session-start context sample (scripts/session-context.py)",
        f"source: {path.name}, record {req_i}: {label}",
        f"request: {req.get('timestamp')}, Claude Code {version}, "
        f"model {req.get('params', {}).get('model')}",
        f"input tokens (exact, the reply's usage): {un + cw + cr:,} "
        f"= {un:,} uncached + {cw:,} cache write + {cr:,} cache read",
        f"bytes as rendered: system {sys_b:,} ({len(system)} blocks), tools {tool_b:,} "
        f"({len(tools)} definitions), messages {msg_b:,} ({len(rendered)} messages)",
        "redacted: " + (", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "nothing"),
        "",
    ]
    for i, s in enumerate(system, 1):
        out += [f"======== SYSTEM block {i}/{len(system)} ({nb(s):,} bytes) ========", s, ""]
    out.append(f"======== TOOLS ({len(tools)} definitions, {tool_b:,} bytes) ========")
    for i, (name, t) in enumerate(tools, 1):
        out += [f"-------- tool {i}/{len(tools)}: {name} ({nb(t):,} bytes)", t]
    out.append("")
    for i, (role, bl) in enumerate(rendered, 1):
        size = sum(nb(t) for _, t in bl)
        out.append(f"======== MESSAGE {i}/{len(rendered)}: {role} ({size:,} bytes) ========")
        for j, (lab, t) in enumerate(bl, 1):
            out += [f"-------- block {j}/{len(bl)}: {lab} ({nb(t):,} bytes)", t]
        out.append("")
    text = "\n".join(out)

    hits = sorted({m.group(0).lower() for m in SENSITIVE.finditer(text)})
    if a.out:
        Path(a.out).write_text(text)
        print(f"wrote {a.out}: {nb(text):,} bytes; {out[3]}")
    else:
        sys.stdout.write(text)
    print("sensitive-term hits to read before committing: " + (", ".join(hits) or "none"),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
