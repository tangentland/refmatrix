---
gmd: "0.1"
id: self-audit
title: "Self-audit: the ch-bsd questions the author answers before saying done"
tags: [workflow, governance, review, ch-bsd, testing]
metadata:
  node_type: governance
  created: 2026-11-15
---

# Self-audit {#root}

ch-bsd's findings (about 300 BULLSHIT, 730 SKETCHY and 990 MEH across 298 reports) keep returning
to eight shapes. Each is a gap between what the author claims and what the code does. The author
can check every one of them before reporting. **Every build agent answers these questions in its
summary, with evidence: a command and its output, a grep list, a test name.** "N/A" needs a
reason. An unanswered question blocks the merge. The architect answers the same questions as
risks in the spec (one line each). Adopted 2026-11-15 (L166). Since process v2 (L386) the
summary answers three of them, SA-1, SA-10 and SA-8 (the `self-audit` skill); all ten stay
ch-bsd's finding classes, by id, for the ledger's `question` column. {#lead}

rel: depends-on -> [[orchestration]]
rel: derives-from -> [[bsd-pattern-tests-prove-existence-not-wiring]]
rel: derives-from -> [[bsd-pattern-partial-bound]]
rel: derives-from -> [[bsd-pattern-busy-is-not-absent]]
rel: derives-from -> [[bsd-pattern-guard-cannot-fire]]
rel: derives-from -> [[bsd-pattern-sibling-render-path]]
rel: derives-from -> [[bsd-pattern-control-point-claim-without-census]]
rel: derives-from -> [[bsd-pattern-prereg-check-unrun-census]]
rel: derives-from -> [[bsd-pattern-handoff-without-sibling-ac]]

## The questions {#questions}

The question texts live in the `self-audit` skill
(`src/refmatrix/templates/skills/self-audit/SKILL.md`, installed as
`.claude/skills/self-audit/SKILL.md`), which every build agent preloads. The ids, for the
ledger's `question` column:

1. SA-1 Ran it for real. {#q-real}
2. SA-2 The test reaches the wiring. {#q-wiring}
3. SA-3 Census of callers and siblings. {#q-census}
4. SA-4 The whole path is bounded (L177: bug-278). {#q-bound}
5. SA-5 Busy is not absent. {#q-busy}
6. SA-6 The guard can fire. {#q-guard}
7. SA-7 Failures are loud (L178: bug-276). {#q-loud}
8. SA-8 Nothing handed off on paper. {#q-handoff}
9. SA-9 The number measures the claim (Q97 = a, L267). {#q-measure}
10. SA-10 The test can fail for the reason it names (Q97 = a, L267). {#q-power}

## Summary form {#form}

```
## Self-audit
1 real:     <command> → <output excerpt>
2 wiring:   <test node> enters via <entry point>
3 census:   <grep> → N sites; covered: …; left: … (why)
4 bound:    <calls on the path, each bound>; worst case <s>
5 busy:     busy → …; down → …
6 guard:    <guard> fires on <state>; reached by <caller>; test <node>
7 loud:     forced <failure> → exit <n>, stderr "<…>"
8 handoff:  <none> | <item> → <spec#ac / bug-NNN>
9 measure:  <number> on <path>, <load>, interval <…>, control <…>; false would read <…>
10 power:   <test> fails at base: E "<…>"; must-fail case <…>; fixture sized for <property>
```

## The loop back {#loop}

ch-bsd still reviews large changes once (see [[orchestration#task]]). For every BULLSHIT it
names the question above that should have caught it. If none would have, the lead adds a
question here, or a lint when the shape is mechanical (POP row P1 (c)). A shape that keeps
returning despite its question becomes a lint. {#loop-body}
