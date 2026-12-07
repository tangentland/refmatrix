---
gmd: "0.1"
id: agent-brief-green-0931
title: "Brief: green-0931 (ch-builder, GREEN): bsd-0931's two enforcing checks (0931-CF1 units-compile; B3 release-row-shipped) and S1's docstring, to red-0931's tests"
tags: [agent-brief, green, class-fix, checks, release, instruction-units]
metadata:
  node_type: brief
  created: 2026-12-07
---

# green-0931: the checks, to red-0931's tests {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[agent-brief-red-0931]]

You are green-0931, `ch-builder`. **Kind of work: GREEN of a class fix (0931-CF1) and a BULLSHIT's mechanism (0931-r1-B3)**: make red-0931's tests pass; never change them (a wrong test goes to the lead). Named teammates get no preloaded skills (bug-642): read `.claude/skills/dispatch-red-green/SKILL.md`, `mutation-loop`, `self-audit`, `lane-verify` and `ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-0931`, branch `green-0931`, from red-0931's tip (the dispatch names it). `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); never slot 7.
- **Read:** [[agent-brief-red-0931]] (the spec: items (1) and (2)), red-0931's notes `workflow/implementation_summaries/red-0931.md` and its tests, then the files that brief names.
- **Build:** (1) and (2) as that brief states them, with the one interpreter helper. **(3) S1:** `daemon.py`'s recall-op docstring (~`:7465-7471`) and comment (~`:7534-7537`) name `_read_with_fallback`'s unbounded writer fallback (no partition in the snapshot; no read store) and bug-633; no code change. Registry: bug-633's symptom adds the no-read-store branch (`:6126`); bug-626's Fix cell drops "never the writer" for that caveat; bug-646's Guard cell names `units-compile`.
- **Tests:** RED's tests, `tests/test_hook_install_and_promote.py`, `tests/test_hooks.py` and `scripts/check-generated.sh`, once at your committed sha on a lane (bsd-0931's rerun asks for B1; the lead's cut is `d19f0623`, in your base); a mutation pass on each new script (`mutation-loop`).
- **Artifact:** branch commits; `workflow/implementation_summaries/green-0931.md` (`kind: class fix GREEN`, tallies and log names, the mutation table, self-audit answers). Report as text by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; `install-hooks --apply` only in your clone; no other change.
- **Orient first:** a memory recall on project check units and the inject cap; name what you found.
- **Time box:** 75 active minutes. Near a limit, ask the lead with the shas done, what is left, the amount and why (L558).

limits: tool_calls=260 commits=10 lane_runs=4 active_min=90

## Amendments {#amendments}
- **A1 (ask: gap; red-0931 brief (1)):** `.claude/practices/` in units-compile's trigger set →
  yes: a class fix covers every path whose units compile; one case of GREEN's own covers it.
- **A2 (2026-12-07, the lead):** one more lane run. Merge master (`2d92cc9e` or later: bug-650
  removed the L-row ids from the shipped templates, so `test_packaged_templates_hold_no_project_specifics`
  passes there), add A1's case in a test of your own, then run `tests/test_instruction_checks.py`
  and `tests/test_hooks.py` once at that sha. Regenerate `.claude/rmx-instructions.json` after the
  merge if it differs from the render.

limits: tool_calls=300 commits=12 lane_runs=5 active_min=120
- **A3 (ask: contradiction; red-0931 brief (1) against A1):** `load_layers('.')` loads no local
  practice pack, so a practice-path commit would compile nothing of it → (a), as built in
  `669fe1ab`: a composed project compiles through `compose.render(strict=False)`, what
  `install-hooks` compiles; an uncomposed one keeps `load_layers('.')`; a failed stack detection
  exits 127.
- **A4 (2026-12-07, the lead, at the merge):** the merge check `seen-failing` held
  `test_units_compile_fires_on_a_practice_pack` (never seen failing on a lane). Done: a throwaway
  detached commit `e85db663` on `b7ce79af` with `units-compile.sh` at `26ecd8bc`, lane
  `green0931-a4-seen-failing`, 1 failed: the old `load_layers('.')` compile let the over-cap
  practice unit through. Never merged.
