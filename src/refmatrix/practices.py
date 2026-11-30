"""Practice packs (task-H1.c3 D9 to D14). The test-first commit holds only the table of the
lines c3 prints (AC-38), added and not yet used; the change fills the module."""
from __future__ import annotations

PRACTICE_NONE = "practice: none"

# Every line a c3 `--check` (and `--apply`) prints, by class (bsd-h1c3-early S11 / AC-38, the
# class fix of PATTERN hint-route-not-followed per function, #class-fix-per-function): a line
# that names a command names the one that fixes it, and
# `tests/test_composition.py::test_every_practice_hint_works` follows it literally in each
# project kind the class prints in (`kinds`). `PRACTICE_LINES[cls] = (template, kinds)`.
PRACTICE_LINES: "dict[str, tuple[str, tuple[str, ...]]]" = {
    "active": ("  practice  {name} ({source}: {where})", ("uncomposed", "composed")),
    "none": (f"  {PRACTICE_NONE} (`practices: []`: no practice unit is compiled and no stance "
             "is rendered)", ("composed",)),
    "empty-slot": ("  practice  {name}: slot {slot} empty: {reason}", ("uncomposed", "composed")),
    "superseded": ("  practice  {target} superseded by {by} ({where})",
                   ("uncomposed", "composed")),
    "amended": ("  practice  {target} amended by {by} ({where})", ("uncomposed", "composed")),
    "inert": ("  practice  {unit} inert: no selected stack supplies {keys}, so it is not "
              "compiled", ("uncomposed", "composed")),
    "no-supply": ("  practice  stack {stack} supplies no {key} (needed by {unit})",
                  ("composed",)),
    "not-announced": (f"  {PRACTICE_NONE} is not announced at SessionStart: no rendered "
                      "SessionStart command prints it on startup or resume", ("composed",)),
    "stance-current": ("  generated CLAUDE.md (the practice stance region)", ("composed",)),
    "stance-missing-file": ("  missing   CLAUDE.md: the practice stance has no copy; `rmx "
                            "install-hooks --apply` writes the file", ("composed",)),
    "stance-no-pair": ("  out of sync CLAUDE.md: no practice stance pair; `rmx install-hooks "
                       "--apply` backs it up, then inserts the pair under the first heading",
                       ("composed",)),
    "stance-differs": ("  out of sync CLAUDE.md: the practice stance region differs from the "
                       "render; `rmx install-hooks --apply` rewrites the region", ("composed",)),
}
PRACTICE_CLASSES = tuple(PRACTICE_LINES)


def practice_line(cls: str, **fields: str) -> str:
    """The line of class `cls` (PRACTICE_LINES), its fields filled."""
    return PRACTICE_LINES[cls][0].format(**fields)
