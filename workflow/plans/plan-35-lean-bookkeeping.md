---
gmd: "0.1"
id: plan-35-lean-bookkeeping
title: "Plan 35: lean bookkeeping: current-state records, one home per fact, generated views, a section verb"
tags: [plan, process, bookkeeping, tokens, gmd]
metadata:
  node_type: plan
  status: approved
  created: 2026-12-06
---

# Plan 35: lean bookkeeping {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[ledger-rulings#rulings]]

**Why.** The user, 2026-12-06 (L523): "the overhead is slowing us down and costing tokens". The
bookkeeping is wide tables whose cells accumulate history: POP row 6c is one ~3,500-character
cell, so it is edited only by exact string replacement in a script and read whole; the same state
is restated in the POP, `handoff.md`, `workflow/releases.md` and a project memory. Includes and
an HTML overlay were weighed and not taken first: the cost is the records' shape, not missing
composition (a read-time include needs a resolver in every reader; an overlay helps reading,
not editing). {#why}

## Rules (from L523, in force now) {#rules}

1. **A status cell holds the current state only:** where it stands, the next step, the refs it
   needs. It is overwritten, never appended to; history lives in git and the ledgers. {#r1}
2. **One home per fact:** the POP row is the home of a work item's state; `handoff.md`, the
   release plan and memories link to it (`[[plan-of-plans#<row>]]`), never restate it. {#r2}
3. **A table that indexes records is a generated view** once 35.3 lands; until then it is kept
   short by rule 1. {#r3}

## Tasks {#tasks}

| id | task | kind | when |
|---|---|---|---|
| 35.0 | **GMD 0.2 (L524):** node attributes (`key: value` lines on the nearest anchored block, so a record needs no table), a section's extent defined with get and set tooling in `tools/gmd` (lint on write), and a generated-view marker that lint checks against its render; every addition optional, so `gmd: "0.1"` docs stay valid; the spec names GMD's canonical home (`~/claude_tools/gmd` is its own repo and its `SPEC.md` has drifted from `docs/gmd/SPEC.md`; `lint.py` is identical) | feature (spec) | spec before 35.3; built with 35.3-35.4 |
| 35.1 | **Trim:** every POP row, `handoff.md`'s position block and `releases.md`'s rows to rule 1 and rule 2; the table and its columns stay (5 code readers parse it: `handoff.py`, `context.py`, `brief.py`, `checks.py`, `scripts/pop-drift.py`); byte counts before and after | change (docs) | now |
| 35.2 | **The rules in the instructions:** rules 1-2 in the POP's own rules section, the `save-state` command template and the handoff template, so every writer meets them | change | now |
| 35.3 | **Records + generated views (on 35.0):** POP rows, `OPEN.md` rows and release rows as small record files; the tables rendered from them with a `--check` in `scripts/lint-gmd.sh` (the `MEMORY.md` pattern); the 5 readers move to the records | feature (spec) | 0.94.0, first (L534) |
| 35.4 | **A section verb (on 35.0's tooling):** read and replace one GMD section by `doc#anchor` (verb first, CLI and mod tool as adapters), lint-checked on write | feature (spec) | 0.94.0, first (L534) |
| 35.5 | **Obsidian resolves GMD anchors:** `[[doc#anchor]]` opens the section instead of creating an empty `<doc-id>.md` | change | later (L524) |
| 35.6 | **A reading view** of the POP and open findings in the hub UI | feature | after 1.0.0 |

{#tasks-table}

**Done when:** 35.1-35.2 merged with the byte counts recorded; 35.0, 35.3 and 35.4 through 0.95.0; the
POP under 15 KB with every row's state cell under ~400 characters. {#done}
