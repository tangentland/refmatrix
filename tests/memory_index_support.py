"""Shared builders for the memory-index tests (task 26.10): not a test module.

`write_feedback_map` writes the curated feedback class map (spec D1) that
`tests/test_memory_index.py`, `tests/test_memory_index_char_budget.py` and
`tests/test_memory_index_layout.py` all need, so no test file imports another for it.
"""
from __future__ import annotations

from pathlib import Path

FB_MAP_REL = "reference/reference_feedback_classes.md"


def write_feedback_map(d: Path, classes=(), *, body: "str | None" = None) -> Path:
    """The curated feedback map as the lead writes it (D1): GMD, type reference, one H2 per class
    (`## <title> {#<slug>}`), then its lessons in rank order, `- [[<feedback id>]]`, no gist.
    `classes` is `[(title, slug, [feedback id, ...]), ...]`; `body` replaces the whole body."""
    if body is None:
        parts = []
        for title, slug, ids in classes:
            parts.append(f"## {title} {{#{slug}}}\n")
            parts.extend(f"- [[{i}]]" for i in ids)
            parts.append("")
        body = "\n".join(parts)
    p = d / FB_MAP_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        '---\ngmd: "0.1"\nid: reference_feedback_classes\n'
        'title: "feedback classes"\ntags: [reference, feedback]\n'
        "metadata:\n  node_type: memory\n  type: reference\n  created: 2026-12-02\n"
        "---\n\n# feedback classes {#root}\n\nCurated by the lead.\n\n" + body, encoding="utf-8")
    return p
