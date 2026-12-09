"""GMD's edge-line syntax, in one place (task 34.2 D3, 2026-12-08).

Why: the push channels (scan_prompt, prompt_recall, session_start) delivered memory bodies with
their `rel:` lines, measured on the logged product path over 2026-11-24 -> 2026-12-05
(`workflow/measurements/push-edge-lines-2026-12-05/`): about 23 B a scan prompt (86% of scan's
`rel:` bytes were the STM composite, which this does not strip) and a capped session start that
refills what the strip frees (task 34.2 `#corrected-bsd-342`, bsd-342 S1, S2). Those lines are
graph edges the store already holds; a push drops them, a pull by name keeps them (L490).

The strip must remove exactly the lines the parser reads as edges, so the two cannot drift:
`ingest_gmd.parse_gmd` imports `_REL_RE` and `_CODE_FENCE_RE` from here, and
`strip_edge_lines` reads them with the parser's own rule (a `rel:` line at column 0, in the edge
shape, outside a fenced code block). This module imports nothing from `refmatrix`: the push path
reaches it without importing the parser (ADR 0006's layout rules)."""
from __future__ import annotations

import re

# A typed edge: `rel: <verb> -> <target(s)> [{attrs}]`, at column 0 (SPEC section 5).
_REL_RE = re.compile(
    r"^rel:\s+([a-z][a-z0-9-]*)\s*->\s*(\S+(?:\s+\S+)*?)(?:\s*\{([^}]*)\})?\s*$"
)
# A fence line opens or closes a code block; it is matched on the stripped line, so an
# indented fence toggles too (the parser's rule).
_CODE_FENCE_RE = re.compile(r"^(```|~~~)")


def is_edge_line(line: str) -> bool:
    """Whether `line` (outside a fence, its line end removed) is one the parser reads as an
    edge: the `rel:` prefix at column 0 and the edge shape."""
    return line.startswith("rel:") and _REL_RE.match(line) is not None


def strip_edge_lines(text: str) -> "tuple[str, int]":
    """`text` without the lines `parse_gmd` reads as `rel:` edges, and how many it removed.

    A fenced, indented or mid-line `rel:` and a malformed `rel:` line are text and stay. Every
    other byte stays, line ends included; a run of blank lines that a removal leaves is folded
    to one blank line (a blank run the text had of its own stays as it was). Lines split as the
    parser splits them (`str.splitlines`)."""
    if not text or "rel:" not in text:
        return text, 0
    out: list[str] = []
    removed = 0
    in_code = False
    cut = False          # a line was removed since the last non-blank line kept
    for raw in text.splitlines(keepends=True):
        line = raw.rstrip("\r\n")
        if _CODE_FENCE_RE.match(line.strip()):
            in_code = not in_code
        elif not in_code and is_edge_line(line):
            removed += 1
            cut = True
            continue
        if not line.strip():
            if cut and out and not out[-1].strip():
                continue
        else:
            cut = False
        out.append(raw)
    return ("".join(out) if removed else text), removed
