"""Write the draft feedback class map (26.10 D1) from classes.py: the repo draft (its own id) and,
with --memory, the live-ready memory file (id reference_feedback_classes)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from classes import CLASSES

LEAD = ("Every feedback memory in exactly one class, superseded ones too; within a class a "
        "rule ranks above any rule it `amends` or `supersedes` (task 26.10 D1, Q195: no rank "
        "rule across classes). `MEMORY.md` renders one line per class from this file "
        "(`memory_index.CLASS_MAPS[\"feedback\"]`); a lesson shows its memory's hook (Q188). "
        "{#lead}")

def body(rels):
    out = ["# Feedback classes: every feedback rule, ranked within its class {#root}", "",
           LEAD, ""]
    for slug, title, ids in CLASSES:
        out += [f"## {title} {{#{slug}}}", ""] + [f"- [[feedback_{i}]]" for i in ids] + [""]
    out += rels
    return "\n".join(out) + "\n"

def draft() -> str:
    fm = ['---', 'gmd: "0.1"', 'id: feedback-classes-draft-2026-12',
          'title: "Draft feedback class map (26.10 D6 step 1): ids and class names only"',
          'tags: [measurement, memory-index, feedback, class-map]', 'metadata:',
          '  node_type: measurement', '  created: 2026-12-04', '  author: draft-2610 (ch-builder)',
          '  base: 2f7def6b', '---', '', '']
    return "\n".join(fm) + body(["rel: specified-by -> [[task-26.10-feedback-class-map#d1-map]]",
                                 "rel: derives-from -> [[reference_impression_classes]]"])

def memory() -> str:
    fm = ['---', 'gmd: "0.1"', 'id: reference_feedback_classes',
          'title: "Feedback classes: every feedback rule, ranked within its class"',
          'tags: [reference, feedback, class-map]', 'metadata:', '  node_type: memory',
          '  type: reference', '  originSessionId: 845fc540-dfba-468d-b6fc-cf4dc9292d60',
          '  created: 2026-12-04', '  updated: 2026-12-04', '---', '', '']
    return "\n".join(fm) + body(["rel: related-to -> [[reference_impression_classes]]"])

if __name__ == "__main__":
    print(memory() if "--memory" in sys.argv else draft(), end="")
