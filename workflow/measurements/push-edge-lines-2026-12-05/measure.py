#!/usr/bin/env python3
"""Task 34.2's instrument: the `rel:` / `amended by:` / `superseded by:` lines the push channels
delivered, read from the logged product path. Read-only; prints counts only (no payload text).

Two sources, each per channel (plan-34 G4: "measured on the logged product path, as bug-325
was"):

- `--transcripts DIR`: the Claude Code transcripts of one project (top-level `*.jsonl`). Every
  `attachment` of type `hook_success` is one hook call as the model received it. Channel: the
  `# rmx recall · <channel> ·` header (prompt_recall, session_start), or `scan-prompt` in the
  hook's command (scan_prompt). This is the only source holding the prompt_recall hook lines'
  text (the capture stores a recall hit's bytes, not its text).
- `--capture DIR`: `<store>/injection-capture/capture-*.jsonl` (task 31.5 S0). scan_prompt
  blocks carry their text; a recall hit carries `hook_bytes` and `body_bytes`. Used for
  scan_prompt's lines and, on every channel, payload bytes and hits named per call.

`--since` / `--until` (UTC dates, inclusive / exclusive) bound both. A line is counted when it
matches the GMD typed-edge shape at column 0 (`rel: <verb> -> `, after the renderer's indent is
removed) or starts `amended by: ` / `superseded by: ` after its indent. Tokens are bytes / 4.

    measure.py --transcripts ~/.claude/projects/<slug> --capture <copy of injection-capture> \
               [--since 2026-11-24] [--until 2026-12-06]
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import re
import sys

REL = re.compile(r"^\s*rel: [a-z][a-z0-9-]* -> ")
AMD = re.compile(r"^\s*amended by: ")
SUP = re.compile(r"^\s*superseded by: ")
HDR = re.compile(r"^# rmx recall · (\w+) · ")
DELIVERED = ("delivered", "delivered_hook_only")


def _count(text: str, a: collections.Counter) -> None:
    for ln in text.splitlines(keepends=True):
        n = len(ln.encode("utf-8"))
        for key, rx in (("rel", REL), ("amended", AMD), ("superseded", SUP)):
            if rx.match(ln):
                a[key + "_lines"] += 1
                a[key + "_bytes"] += n
                break


def _in_window(ts: str, since: "str | None", until: "str | None") -> bool:
    day = (ts or "")[:10]
    return (since is None or day >= since) and (until is None or day < until)


def transcripts(d: str, since, until) -> dict:
    agg: dict = collections.defaultdict(collections.Counter)
    bad = 0
    for p in sorted(glob.glob(d.rstrip("/") + "/*.jsonl")):
        with open(p, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if '"hook_success"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    bad += 1
                    continue
                a = r.get("attachment") or {}
                if r.get("type") != "attachment" or a.get("type") != "hook_success":
                    continue
                if not _in_window(r.get("timestamp"), since, until):
                    continue
                text = a.get("content") if isinstance(a.get("content"), str) else ""
                m = HDR.match(text)
                ch = m.group(1) if m else (
                    "scan_prompt" if "scan-prompt" in str(a.get("command") or "") else None)
                if ch is None:
                    continue
                c = agg[ch]
                c["calls"] += 1
                c["payload_bytes"] += len(text.encode("utf-8"))
                _count(text, c)
    return {"source": "transcripts", "dir": d, "unparseable_lines": bad,
            "channels": {k: dict(v) for k, v in sorted(agg.items())}}


def capture(d: str, since, until) -> dict:
    agg: dict = collections.defaultdict(collections.Counter)
    bad = 0
    for p in sorted(glob.glob(d.rstrip("/") + "/capture-*.jsonl")):
        with open(p, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    bad += 1
                    continue
                if not _in_window(r.get("ts"), since, until):
                    continue
                c = agg[r.get("channel")]
                c["calls"] += 1
                c["payload_bytes"] += r.get("payload_bytes") or 0
                for b in r.get("blocks") or []:
                    if b.get("state") not in DELIVERED:
                        continue
                    if b.get("kind") == "recall_hit":
                        c["hits_named"] += 1
                        c["hit_hook_bytes"] += b.get("hook_bytes") or 0
                        if b.get("state") == "delivered":
                            c["hit_body_bytes"] += b.get("body_bytes") or 0
                    elif isinstance(b.get("text"), str):
                        c["blocks_with_text"] += 1
                        _count(b["text"], c)
    return {"source": "capture", "dir": d, "unparseable_lines": bad,
            "channels": {str(k): dict(v) for k, v in sorted(agg.items(), key=str)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--transcripts")
    ap.add_argument("--capture")
    ap.add_argument("--since")
    ap.add_argument("--until")
    a = ap.parse_args(argv)
    if not (a.transcripts or a.capture):
        ap.error("give --transcripts and/or --capture")
    out = {"since": a.since, "until": a.until, "tokens_per_byte": 0.25, "sources": []}
    if a.transcripts:
        out["sources"].append(transcripts(a.transcripts, a.since, a.until))
    if a.capture:
        out["sources"].append(capture(a.capture, a.since, a.until))
    json.dump(out, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
