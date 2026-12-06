---
gmd: "0.1"
id: task-34.2-push-token-quick-win
title: "Task 34.2: the push channels deliver memory bodies without their rel: lines and no amended-by line, measured before and after on the logged product path"
tags: [task, plan-34, negation, token-budget, push-channels, supersede, row-1z]
metadata:
  node_type: task
  status: drafting
  plan: plan-34-negation
  kind: feature
  pop_row: 1z
  created: 2026-12-05
---

# Task 34.2: the push token quick win {#root}

> Plan: [[plan-34-negation]] slice 2 (G4) · POP row 1z · kind: feature (RED and GREEN apart) ·
> rulings L483, L484, L490, L491 · independent of 34.1 (no shared file but none) · read at
> `e7eec83b`; every line cited was checked there with `rg -n`.

rel: part-of -> [[plan-34-negation]]
rel: implements -> [[plan-34-negation#g4]]
rel: implements -> [[plan-34-negation#slices]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-341]]
rel: depends-on -> [[bug_registry]]
rel: related-to -> [[refmatrix/adr-0007-instruction-architecture#contract]]
rel: related-to -> [[task-34.1-forget-that-sticks]]
rel: related-to -> [[spec-lessons#m-contradicting-specs]]
rel: related-to -> [[spec-lessons#t-real-input]]

**Why.** Every memory body a push channel delivers carries its GMD `rel:` lines, and every
amended memory carries an `amended by:` line (bug-325's pointer). Measured on the logged product
path over 2026-11-24 → 2026-12-05 ([[#measure]]): 277,963 B (about 69,500 tokens) of such
lines, about 275 B (69 tokens) on every prompt. They are graph edges the store already holds;
the model never acts on them in a push, and a pull by name still shows them (L490). {#why}

## D1. Push is the hook channels, and only them {#d1-push}

Push = a call whose `channel` argument is one of `supersede.HOOK_CHANNELS`
(`supersede.py:47`: `scan_prompt`, `prompt_recall`, `session_start`), the set bug-325 already
treats as push. Pull is everything else and keeps every line: `rmx context`, `rmx memory get`,
an interactive or MCP recall, and an MCP `rmx_memory_recall(pack=true)` with no `channel` (its
pack label `_PACK_CHANNEL_OF_MODE`, `verbs.py:1408`, picks a budget, not a channel; Q-b).
{#d1-body}

## D2. What leaves {#d2-what}

1. **Typed-edge lines.** In a delivered memory body (a row's `content`, a bundle's
   `anchor_body`, an entry's `body`), exactly the lines the GMD parser reads as `rel:` edges:
   `ingest_gmd._REL_RE` (`ingest_gmd.py:160`) at column 0, outside a fenced code block
   (`_CODE_FENCE_RE`, `:170`, the parser's fence rule at `:411`). A `rel:` inside a fence, an
   indented one, or one mid-line is text and stays. A run of blank lines the removal leaves is
   one blank line. {#d2-rel}
2. **`amended by:` lines, on every push channel.** `supersede.apply_to_rows` (`:299`, its
   `amended` at `:311`) and `apply_to_bundle` (`:377`, `:406`, `:418`, `:438`) stop attaching
   `amended_by`. With no producer left, the field and its three renders go too (`context.py:92`,
   `:146`, `:1555`, `:1627`; `recall_pack.py:140`), and `SupersedeView.amended_by` (`:279`) with
   any reader that only fed it (GREEN lists them by `rg -n amended_by`): no reader of a key
   nothing produces. {#d2-amended}
3. **Stays:** `superseded by:` lines (G4's one-line flag; bsd-325 B1's typed groups need them),
   the successor substitution, every hook line, every pull. G7's trajectory breadcrumb is slice
   3's; nothing here pre-builds it. {#d2-stays}

## D3. Where, once {#d3-where}

- **One definition of an edge line.** `_REL_RE` and `_CODE_FENCE_RE` move to a leaf module that
  imports nothing from `refmatrix` (proposed `gmd_syntax.py`, ADR 0006's layout rules), imported
  by the parser and by one function `strip_edge_lines(text) -> (text, removed)`. The push path
  never imports `ingest_gmd` (it imports `store`), and the parser and the strip cannot drift.
  The other `rel:` regexes (`memory_index.py:242`, `practices.py:51`) read targets, not lines;
  they are named here and left. {#d3-one-def}
- **One step, after supersede, whether or not it ran.** `live_rows` (`supersede.py:343`) can be
  skipped (budget, read failure) and skips global rows (`verbs.py:1887`,
  `cli/memory_cmds.py:1136`), so the strip is NOT inside it: it is its own pure step on every
  push row and bundle, global rows included, before the pack and before the capture.
  `scan_prompt` runs it per bundle beside `_live` (`scan.py:1106`). The lines removed are
  counted on the call's trace beside the supersede counts (`edge_lines_removed`, written to
  the call's `query.log` row as `trace["supersede"]` is), so the after measurement can
  cross-check. {#d3-step}
- **The delivered body is the recorded body.** The capture records a hit's body from the rows
  the recall returns (`cli/memory_cmds.py:1613`, `capture_hit(content=r.get("content"))`), and
  recall-events record the pack's spans. So the rows a push call returns ARE the stripped rows:
  `body_bytes` / `body_sha256` in the capture and `body_bytes` in recall-events describe what
  the model received, never the stored body. {#d3-recorded}

## D4. The measurement {#measure}

**Instrument:** `workflow/measurements/push-edge-lines-2026-12-05/measure.py` (committed with
this spec; read-only, prints counts, no payload text). Sources: the project's Claude Code
transcripts (every `hook_success` attachment is one hook call as the model received it; the
only source of prompt_recall's hook-line text) and a copy of `<store>/injection-capture/`
(`telemetry.py:2366`; scan_prompt blocks carry text, a recall hit carries `hook_bytes` and
`body_bytes`). Tokens are bytes / 4. {#measure-instrument}

**Before** (`baseline-2026-11-24-to-12-05.json` beside it; this project, main sessions;
`--since 2026-11-24 --until 2026-12-06`): {#measure-before}

| channel | source | calls | payload B | `rel:` lines / B | `amended by:` lines / B | per call |
|---|---|---|---|---|---|---|
| prompt_recall | transcripts | 1,071 | 3,039,998 | 0 / 0 (no bodies, d3) | 1,385 / 115,050 (3.8%) | 107 B, 27 tokens |
| scan_prompt | transcripts | 958 | 5,270,057 | 1,816 / 150,667 (2.9%) | 145 / 10,370 | 168 B, 42 tokens |
| scan_prompt | capture | 827 | 4,289,460 | 1,632 / 134,821 | 132 / 9,489 | 175 B |
| session_start | transcripts | 5 | 42,066 | 29 / 1,773 | 2 / 103 | 375 B |

The capture saw 19 session_start calls in the window (221 hits, 94,907 body bytes) but holds no
body text; the transcripts hold 5 of them as `hook_success` attachments. Stated, not chased:
session_start is 0.7% of the removable bytes. {#measure-gap}

**After** (the lead, from the deploy): the same command over the first 7 days after the deploy
date, or until 300 prompt_recall calls, whichever is later, on a fresh copy of the capture.
Expected: 0 `rel:` and 0 `amended by:` lines on all three channels in both sources;
`superseded by:` lines unchanged in kind. Reported beside the baseline, not gated: payload
bytes per call (prompt_recall averages 2,838 B of its 4,000 B budget, scan_prompt 5,501 B of
9,000 B, `hook_budget.py:42`, `:46`, so most calls are under the cap and shrink; a capped call
refills with more hits instead) and hits named per call from the capture. {#measure-after}

## Acceptance criteria {#acs}

- **AC-1** scan_prompt delivers no typed-edge line in any memory body (anchor and entries) and
  no `amended by:` line; `superseded by:` stays (R1, R3). {#ac-1}
- **AC-2** session_start delivers bodies without typed-edge lines, for project and global rows,
  and also when the supersede step was skipped (R2). {#ac-2}
- **AC-3** prompt_recall's hook lines carry no `amended by:` line (R3). {#ac-3}
- **AC-4** Pull keeps every line: `rmx context <name>`, `rmx memory get`, a recall with no
  channel, MCP `pack=true` with no channel (R4). {#ac-4}
- **AC-5** The strip removes exactly the parser's edge lines: a fenced, indented or mid-line
  `rel:` stays; the count removed equals `parse_gmd`'s edge count on the same body (R5). {#ac-5}
- **AC-6** The capture's `body_bytes` and the recall-event's `body_bytes` of a delivered hit
  equal the stripped body's bytes (R2). {#ac-6}
- **AC-7** The after measurement ([[#measure-after]]) is run and recorded by the lead; the
  baseline and instrument are committed with this spec. {#ac-7}

## RED tests {#red}

Through the hook entry points the bug-325 tests already use (the `supersede_store` fixture,
real GMD memories ingested by the bridge, so the bodies hold real `rel:` lines; one memory body
is copied from a real memory file holding a fenced `rel:` example, [[spec-lessons#t-real-input]]).
No new test file. R1 and R2 also assert the call's `edge_lines_removed` count. {#red-lead}

| # | test [cases] | file | entry point | asserts | E at HEAD |
|---|---|---|---|---|---|
| R1 | `test_scan_prompt_hook_delivers_bodies_without_edge_lines` [anchor body; entry body] | `tests/test_scan_prompt_dedup.py` | scan-prompt hook | no delivered line matches the edge shape; the fenced example stays; the capture block text has none | `AssertionError: edge line delivered on scan_prompt: 'rel: supersedes -> [[b325_old]]'` |
| R2 | `test_session_start_hook_delivers_bodies_without_edge_lines` [project row; global row; supersede step skipped by a budget under `MIN_BUDGET_S`] | `tests/test_verbs_memory_recall.py` | session_start hook | no edge line in a body; capture `body_bytes` and recall-event `body_bytes` = stripped bytes | `AssertionError: edge line delivered on session_start: 'rel: …'` |
| R3 | the three bug-325 amendment tests, inverted: `test_scan_prompt_hook_names_an_amendment_on_one_line`, `test_scan_prompt_hook_points_a_named_memory_at_its_successor_and_amendment` (`superseded by:` kept), `test_prompt_recall_hook_names_an_amendment_on_one_line`, renamed for the new behaviour | both files | the hooks | no `amended by:` line on any push channel | `AssertionError: 'amended by: b325_amend_note' delivered` |
| R4 | `test_pull_calls_return_the_superseded_memory_asked_for`, extended [context; memory get; recall, no channel; MCP pack, no channel] | `tests/test_verbs_memory_recall.py` | CLI, MCP | the body's edge lines present | passes (guard; the mutant "strip in the renderer" fails it) |
| R5 | `test_strip_removes_exactly_the_parsers_edge_lines` [col-0 edge; edge with `{attrs}`; indented; fenced; mid-line; CRLF body] | `tests/test_gmd_anchor_parity.py` (the parser-parity file) | `strip_edge_lines`, `parse_gmd` | removed lines = parser's edges, the rest byte-equal | `ImportError: cannot import name 'strip_edge_lines'` |

{#red-table}

**Mutants, each must fail the named test:** the strip in `render_text_spans` or `pack` (pull
loses lines, or the capture records the unstripped body) → R4, R2; the strip inside
`live_rows` → R2's skipped case; global rows skipped → R2; a regex without the fence rule →
R5, R1; `amended_by` still attached but not printed → R3 (the recall-event and capture carry
no `amended_by`). {#mutants}

## Files {#files}

`src/refmatrix/supersede.py` (no `amended_by`; module docstring item 3), new leaf
`src/refmatrix/gmd_syntax.py` (the two patterns, `strip_edge_lines`), `ingest_gmd.py` (imports
them), `context.py` (the field and renders go), `recall_pack.py` (`hook_line` loses the
amended line; docstring), `scan.py` (the strip step per bundle), `verbs.py` and
`cli/memory_cmds.py` (the strip step on push rows, both recall paths), docs: `docs/SYSTEM.md`
(push bodies). Tests: the two files above. Instrument: the measurement dir. {#files-body}

## Specs this changes {#specs-changed}

bug-325's fix ([[bug_registry]], `workflow/implementation_summaries/fix-bug325-supersede.md`)
pinned "an amended memory carries one `amended by:` line"; R3 inverts its three tests
([[spec-lessons#m-contradicting-specs]]). Plan-34 G6 then folds amendments without any line to
retire. ADR 0007 `#contract` (T6, the prompt channels) gains the push-body rule on approval, by
ch-architect. {#specs-changed-body}

## Risks {#risks}

- SA-1: the real path is the generated hook command; R1-R3 go through it on bridged GMD
  memories, not hand-built rows.
- SA-2: entry points are the three hooks and the pull CLI/MCP; `strip_edge_lines` is tested
  directly only for parser parity (R5).
- SA-3: callers: `live_rows` has two call sites (`verbs.py:1887`, `cli/memory_cmds.py:1136`), the
  bundle path one (`scan.py:1106`); `amended_by` by `rg -n amended_by` (23 lines in 3 files at
  HEAD, comments included).
- SA-4/SA-5: the strip is pure text, no store read, no new bound; it runs when the store step is
  skipped or busy.
- SA-6: the guard (R4) fails under the renderer mutant; the fence rule is reached by a real body.
- SA-7: nothing is dropped silently: each removed line is counted on the call's `query.log`
  row (`edge_lines_removed`, [[#d3-step]]).
- SA-8: the after measurement is AC-7, the lead's, with a date window; the session_start
  transcript gap is stated ([[#measure-gap]]).
- SA-9: the number measures the claim: both sources, the same instrument before and after;
  capped calls refill, so bytes per call is reported, not gated.
- SA-10: each RED names the line it expects; R4 is a guard and says so.
- Consequence, stated: until slice 6 folds amendments, an amended memory's push delivery no
  longer says it is amended; a pull of it (or of the amendment) still shows the `amends` edge.

## Questions {#questions}

- Q-a: the save-state body that `recall_state` and the compaction handoff inject (2-3 `rel:`
  lines, about 150 B a session): **(a, rec)** not now, its lines are the handoff's own pointers;
  (b) strip there too. {#q-a}
- Q-b: an MCP `rmx_memory_recall(pack=true)` with no `channel`: **(a, rec)** pull, lines kept
  (the channel argument decides, D1); (b) push. {#q-b}
