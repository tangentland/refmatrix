---
gmd: "0.1"
id: practice-tdd
title: "practice/tdd: the test-first practice pack and the slots it fills"
tags: [practice, practice-tdd, tdd, manifest]
metadata:
  node_type: practice
  version: 1.0.0
---

# practice/tdd {#root}

The test-first practice, on by default: RED before GREEN, in separate hands; a new test is
seen failing first; tests go through the entry point; real states, faked boundaries only; never
red. Other units name a slot, never a unit id, so a project that replaces this pack leaves
nothing dangling (ADR-0007 `#practice-slots`). {#lead}

## Slots {#slots}

- `dispatch-red-green` fills the `dispatch` slot: classify a task, then RED and GREEN in
  separate hands (`skills/dispatch-red-green/SKILL.md`, gate
  `triggers/dispatch-red-green-gate.md`). {#dispatch-red-green}
- `mutation-loop` fills the `proof` slot: the mutation pass on the `src` change
  (`skills/mutation-loop/SKILL.md`, gate `triggers/mutation-loop-gate.md`). {#mutation-loop}

The `completion` and `test-authoring` slots are filled by later tasks (I1.e, I1.f). {#later}
