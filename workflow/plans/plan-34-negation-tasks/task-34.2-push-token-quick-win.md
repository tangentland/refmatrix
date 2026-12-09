---
gmd: "0.1"
id: task-34.2-push-token-quick-win
title: "Task 34.2: the push channels deliver memory bodies without their rel: lines and no amended-by line, measured before and after on the logged product path"
tags: [task, plan-34, negation, token-budget, push-channels, supersede, row-1z]
metadata:
  node_type: task
  status: approved
  plan: plan-34-negation
  kind: feature
  pop_row: 1z
  created: 2026-12-05
---

# Task 34.2: the push token quick win {#root}

> Plan: [[plan-34-negation]] slice 2 (G4) · POP row 1z · kind: feature (RED and GREEN apart) ·
> rulings L483, L484, L490, L491, L495 · independent of 34.1 (no shared file but none) · read at
> `e7eec83b`; every line cited was checked there with `rg -n`. Amended at `ead3eab7` by
> rev-specs (A2) with the L552 review's items ([[spec-gaps-2026-12-07#t342]]); the lines those
> items cite were re-read there. L559 settles Q-c and Q-d (Q322, Q323 = a), written in at
> `933bfa91` with scan-prompt's pause ([[#measure-after-scan]]); cited lines re-checked there.
> The lead's review (L557) adds the paused saving ([[#why-paused]]), the order with 35.0
> ([[#specs-changed-35-0]]) and 0.2 attributes in a body ([[#d2-stays]]), read at `933bfa91`.

rel: part-of -> [[plan-34-negation]]
rel: derives-from -> [[spec-gaps-2026-12-07#t342]]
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
the model never acts on them in a push, and a pull by name still shows them (L490). Most of scan_prompt's share of those bytes is the STM composite, which 34.2 does not strip ([[#corrected-bsd-342]], which overrides this paragraph's numbers too). {#why}

**The saving while scan-prompt is paused.** The 69 tokens a prompt are 27 from prompt_recall and
42 from scan_prompt ([[#measure-before]]), and scan-prompt has been off since 2026-12-02
([[#measure-after-scan]]). While the pause holds, 34.2 saves two things:
- prompt_recall's `amended by:` lines: about 107 B (27 tokens) a call, on every prompt;
- session_start's lines: about 375 B (94 tokens) a session start, from the 5 transcripts that
  hold one.

scan_prompt's share applies only when the switch reads on: 168 B (42 tokens) a prompt, 58% of
the window's 277,963 B. {#why-paused}

**L600 (2026-12-08, the lead's amendment before RED):** prompt recall is paused too (`rmx switch
prompt-recall off --global`, live since 0.93.2), so while both pauses hold 34.2 saves
session_start's lines only (about 375 B, 94 tokens a session start). The tests are unchanged:
they call the channels directly. The after-measure ([[#measure-after]]) reads each channel
whose switch is on during its window and names the paused ones; their share applies when
their switches read on. {#why-paused-l600}

**Corrected by bsd-342's pass (2026-12-08, [[bsd-342-47fd7f4f#s1]], [[bsd-342-47fd7f4f#s2]]); it overrides `#why` and the two paragraphs above where they differ.** Of the scan_prompt `rel:` bytes in the baseline's capture leg, 86% (115,695 of 134,821 B) sit in the STM topic composite, a generated GMD subgraph that is not a memory body and that 34.2 does not strip; 34.2's scan_prompt share is at most about 23 B of `rel:` and 11 B of `amended by:` a prompt, not 168 B, and [[#measure-after-kinds]] gives the composite a bucket of its own. The session start is packed to its 9,000 B cap (39 of 40 captured calls over 8,000 B) and the packer refills what the strip frees, so its gain is more body per byte, not 375 B fewer: over five simulated windows of real bodies the payload fell 133 B on average and one rose 196 B, while the delivered `rel:` lines went to 0. The after report's bytes per call ([[#measure-after-bytes]]) show the net. {#corrected-bsd-342}

**Placement.** 34.2 builds in 0.94.0 (L508, L549) and does not wait for row 7's spec, though
L508 holds the delivery-path slices (2, 2b, 2c; this is slice 2) for it "if it changes how pushed
context is presented" (L559, Q323 = a). The strip runs on the rows before any pack or render, so
a form row 7 adds (the mod's `prompt.context` / `session.compact`) inherits it whenever its call
resolves a push channel ([[#d1-body]]). Row 7's spec states that, and adds any new channel of
its forms to `supersede.HOOK_CHANNELS`. {#placement}

## D1. Push is the hook channels, and only them {#d1-push}

Push = a call whose channel is one of `supersede.HOOK_CHANNELS`
(`supersede.py:47`: `scan_prompt`, `prompt_recall`, `session_start`), the set bug-325 already
treats as push. It is not `hook_budget.HOOK_CHANNELS`, which names every hook producer's budget
key (`curator_status`, `focus_input`, …), most of which carry no memory body.

- **The call's channel** is the one it resolves. The CLI takes it from its flags
  (`telemetry.recall_channel`). The verb takes its `channel` argument, or `prompt_recall` for a
  `trigger="prompt"` call from a push caller (the verb's `push`, 24.6 d4). That is the mod's only
  trigger today (`mod/src/context.ts:67`).
- **A `trigger="session_start"` call** resolves no channel, so it stays a pull, as it does for
  supersede. No caller sends one today.
- **Pull is everything else** and keeps every line: `rmx context`, `rmx memory get`, an
  interactive or MCP recall, and an MCP `rmx_memory_recall(pack=true)` with no `channel`. Its pack
  label, `_PACK_CHANNEL_OF_MODE` (`verbs.py:1483`), picks a budget, not a channel (Q-b).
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
   `amended_by`. With no producer left, these go too:
   - the fields `ContextEntry.amended_by` and `ContextBundle.anchor_amended_by`;
   - their five renders: in `context.py`, `_render_entry`, `render_text_spans`, `_entry_prose`
     and `render_relational_spans`; and `recall_pack.hook_line`;
   - `SupersedeView.amended_by` (`:279`), with any reader that only fed it (GREEN lists them by
     `rg -n amended_by`).

   Nothing is left reading a key that nothing produces. `apply_to_bundle`'s `marked` count
   counts `superseded by:` marks only, so it stays. {#d2-amended}
3. **Stays:** `superseded by:` lines (G4's one-line flag; bsd-325 B1's typed groups need them),
   the successor substitution, every hook line, every pull. G7's trajectory breadcrumb is slice
   3's; nothing here pre-builds it.
   - **GMD 0.2 attributes stay too.** 35.0's attribute lines and inline `{#id k=v}` pairs are
     not edges ([[task-35.0-gmd-0-2#d2-body]]), so the strip leaves them. Memory files stay
     `gmd: "0.1"` ([[task-35.0-gmd-0-2#d1-body]], MEMORY-RULES), so a memory body holds no
     attribute block, and its inline pairs are 0.1 syntax that push delivers today, like its
     `{#id}` anchors. A task that bumps memory files to 0.2 decides whether a pushed body drops
     its block. {#d2-stays}

## D3. Where, once {#d3-where}

- **One definition of an edge line.** `_REL_RE` and `_CODE_FENCE_RE` move to a leaf module that
  imports nothing from `refmatrix` (proposed `gmd_syntax.py`, ADR 0006's layout rules), imported
  by the parser and by one function `strip_edge_lines(text) -> (text, removed)`. The push path
  never imports `ingest_gmd` (it imports `store`), and the parser and the strip cannot drift.
  The other `rel:` regexes (`memory_index.py:242`, `practices.py:51`) read targets, not lines;
  they are named here and left. {#d3-one-def}
- **One step, after supersede, whether or not it ran.** `live_rows` (`supersede.py:343`) can be
  skipped (budget, read failure), and it skips global rows (`verbs._live_successors`,
  `cli/memory_cmds.py:1147`). So the strip is NOT inside it: it is its own pure step on every
  push row and bundle, global rows included, before the pack and before the capture.
  `scan_prompt` runs it per bundle beside `_live` (`scan.py`). {#d3-step}
- **The count has its own field.** `edge_lines_removed` is written whenever the strip runs, 0
  included, whether supersede ran, was skipped or did not apply (global rows). It never sits
  inside the supersede counts, which a skipped or global call does not have. It goes to:
  - scan_prompt: `trace["edge_lines_removed"]`, written to the call's `query.log` row beside
    `supersede_<k>` (the scan verb's `trace.get("supersede")` update, `verbs.py:3597`);
  - the recall verb: `out["edge_lines_removed"]`, and its `query.log` row;
  - the CLI fall-through: `_RecallCall.edge_lines_removed`, logged beside `supersede_<k>`
    (`cli/memory_cmds.py:1528`).

  It counts the lines removed from the rows handed to the packer, delivered or not (a hook-only
  hit, or a prompt_recall pointer list, counts lines the model never received), so it is an upper
  bound on the delivered lines and not a cross-check of them (bsd-342 S3: about 3.5x on
  session_start). {#d3-count}
- **A cut anchor body is stripped as cut.** `build_context` cuts a memory anchor's
  `anchor_body` to its byte budget, adding `…[body truncated to fit budget]`
  (`context.py:337`-`344`). That happens before scan's per-bundle step. The strip runs on the cut
  body, so the marker stays, and the bytes it frees are not refilled in this task. A fence the cut
  leaves open keeps the lines after it, as the parser reads that text. The after report's bytes
  per call show this. {#d3-cut}
- **The delivered body is the recorded body.** The capture records a hit's body from the rows
  the packer is given: `verbs.recall_capture_blocks` over the pack's `memories`, through
  `capture_hit(content=r.get("content"))`, `verbs.py:1761`. Recall-events record the pack's
  spans. So the rows a push call hands the packer ARE the stripped rows: `body_bytes` /
  `body_sha256` in the capture and `body_bytes` in recall-events describe what the model
  received, never the stored body; for a hook-only hit they describe the stripped body the pack
  was given, which the model did not receive (bsd-342 S3). {#d3-recorded}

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
Expected: 0 `amended by:` lines on every channel measured, in both sources; 0 `rel:` lines inside
memory bodies; `superseded by:` lines unchanged in kind. {#measure-after}

- **Memory bodies only (L559, Q322 = a).** The strip covers memory bodies (`anchor_body` and an
  entry's `body` come from memory `content`). A doc or code entry in a scan_prompt bundle renders
  its `tldr` (the title and the first 8 body lines, `rel:` lines included) or a KWIC window of
  its section, and keeps those lines. The instrument counts every line of the shape, so before
  the after run it splits the `rel:` count by the kind of the entry each line sits in (a capture
  block's `names`, resolved read-only to their entities' kinds). The zero is read on the memory
  share; the doc and code share is reported beside it, and a later slice decides it. The STM topic
  composite's lines are their own bucket, never read as the doc and code share (bsd-342 S1). {#measure-after-kinds}
- **scan_prompt is paused.** L423's switch has held scan-prompt off globally since
  2026-12-02T10:20Z (`~/.refmatrix/switches/flips.jsonl`). A paused hook or mod call returns no
  text and writes no capture record and no `query.log` row (`verbs.py:3528`), so the deploy
  window holds no scan_prompt call, and the baseline's scan_prompt rows all predate the pause.
  The deploy-window report lists scan_prompt with 0 calls, marked paused, never read as a pass.
  The channel's behaviour is held by R1 through the hook entry on a test store with the switch
  on. Its live after is the same command over the first 7 days, or 300 scan_prompt calls, after
  the switch next reads on (the flip's `at`), whichever is later. If scan-prompt retires instead
  (L423, row 7), that after is never taken, and the report says so. {#measure-after-scan}
- **Not gated, reported beside the baseline:** payload bytes per call and hits named per call
  from the capture. prompt_recall averages 2,838 B of its 4,000 B budget; scan_prompt averaged
  5,501 B, against 8,488 B today (`hook_budget.CHANNEL_BUDGET_BYTES`: 9,500 - 512 - 500). Most
  calls are under the cap and shrink; a capped call refills with more hits instead. {#measure-after-bytes}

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
- **AC-7** The after measurement ([[#measure-after]]) is run and recorded by the lead, with the
  kind split ([[#measure-after-kinds]]); scan_prompt's part runs when its switch reads on
  ([[#measure-after-scan]]). The baseline and instrument are committed with this spec. {#ac-7}

## RED tests {#red}

Through the hook entry points the bug-325 tests already use (the `supersede_store` fixture,
real GMD memories ingested by the bridge, so the bodies hold real `rel:` lines; one memory body
is copied from a real memory file holding a fenced `rel:` example, [[spec-lessons#t-real-input]]).
No new test file. R1 and R2 also assert the call's `edge_lines_removed` field: present on every
case, the skipped and global ones included, and equal to the edge lines the bodies held. RED
inverts every test that asserts an `amended by:` line (R3 lists the four;
`rg -n "amended by" tests/` finds no other), because GREEN may not change a test and would
otherwise stop on one not on its list. {#red-lead}

| # | test [cases] | file | entry point | asserts | E at HEAD |
|---|---|---|---|---|---|
| R1 | `test_scan_prompt_hook_delivers_bodies_without_edge_lines` [anchor body; entry body] | `tests/test_scan_prompt_dedup.py` | scan-prompt hook | no delivered line matches the edge shape; the fenced example stays; the capture block text has none | `AssertionError: edge line delivered on scan_prompt: 'rel: supersedes -> [[b325_old]]'` |
| R2 | `test_session_start_hook_delivers_bodies_without_edge_lines` [project row; global row; supersede step skipped by a budget under `MIN_BUDGET_S`] | `tests/test_verbs_memory_recall.py` | session_start hook | no edge line in a body; capture `body_bytes` and recall-event `body_bytes` = stripped bytes | `AssertionError: edge line delivered on session_start: 'rel: …'` |
| R3 | the four bug-325 amendment tests, inverted and renamed for the new behaviour: `test_scan_prompt_hook_names_an_amendment_on_one_line` (`test_scan_prompt_dedup.py:479`), `test_scan_prompt_hook_points_a_named_memory_at_its_successor_and_amendment` (`:464`, `superseded by:` kept), `test_prompt_recall_hook_names_an_amendment_on_one_line` (`test_verbs_memory_recall.py:195`) [hook; the mod's push call: `trigger="prompt"` under `caller(invocation="mod", hook_event="UserPromptSubmit")`, as `test_use_observations.py::test_prompt_recall_under_a_mod_caller_writes_the_rows_the_cli_writes`], `test_session_start_hook_delivers_the_live_successors` (`:221`, its successor lines kept) | both files | the hooks, the verb | no `amended by:` line on any push channel | `AssertionError: 'amended by: b325_amend_note' delivered` |
| R4 | `test_pull_calls_return_the_superseded_memory_asked_for`, extended [context; memory get; recall, no channel; MCP pack, no channel; verb `trigger="session_start"`, no channel] | `tests/test_verbs_memory_recall.py` | CLI, MCP | the body's edge lines present | passes (guard; the mutant "strip in the renderer" fails it) |
| R5 | `test_strip_removes_exactly_the_parsers_edge_lines` [col-0 edge; edge with `{attrs}`; indented; fenced; mid-line; CRLF body; an attribute-shaped line and an inline `{#id k=v}` pair, which stay] | `tests/test_gmd_anchor_parity.py` (the parser-parity file) | `strip_edge_lines`, `parse_gmd` | removed lines = parser's edges, the rest byte-equal | `ImportError: cannot import name 'strip_edge_lines'` |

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
pinned "an amended memory carries one `amended by:` line"; R3 inverts its four tests
([[spec-lessons#m-contradicting-specs]]). Plan-34 G6 then folds amendments without any line to
retire. ADR 0007 `#contract` (T6, the prompt channels) gains the push-body rule on approval, by
ch-architect. {#specs-changed-body}

**35.0 (GMD 0.2) edits the same parser module in 0.94.0, and builds first.** Plan-35 goes first
in the release (L534), and 34.2 comes after 26.5 and CF2 (`releases.md` 0.94.0, L549). The two
edits are not disjoint:
- 35.0's D2 changes `parse_gmd`'s body loop: its attribute block runs over attribute and `rel:`
  lines and ends at a fence.
- 35.0 adds attribute-parity rows to `tests/test_gmd_anchor_parity.py`, the file R5 extends.

So 34.2's RED and GREEN branch from `master` after 35.0 merges. GREEN moves `_REL_RE` and
`_CODE_FENCE_RE` together with every use of them, 35.0's included, so the block's run test and
the strip read one definition. 35.0's attribute-line pattern stays where 35.0 puts it, since the
strip does not need it. R5's parity is against the parser as 35.0 leaves it. D2 keeps a `rel:`
line inside a block as an edge of its heading, so the edge set, and therefore the strip, do not
change. If 35.0 has not merged when 34.2 starts, the lead holds 34.2: rebasing a moved pattern
over a changed loop is the conflict this order avoids. {#specs-changed-35-0}

rel: depends-on -> [[task-35.0-gmd-0-2#files-body]]

## Risks {#risks}

- SA-1: the real path is the generated hook command; R1-R3 go through it on bridged GMD
  memories, not hand-built rows.
- SA-2: entry points are the three hooks and the pull CLI/MCP; `strip_edge_lines` is tested
  directly only for parser parity (R5).
- SA-3: callers: `live_rows` has two call sites (`verbs._live_successors`,
  `cli/memory_cmds.py:1151`), the bundle path one (`scan.py`, `_live`); `amended_by` by
  `rg -n amended_by` (GREEN's census at its base, comments included). The push set is
  `supersede.HOOK_CHANNELS`, never `hook_budget.HOOK_CHANNELS` ([[#d1-body]]).
- Deploy cost: `ingest_gmd.py` is a derive-pass module (`store._DERIVE_PASS_MODULES`, `gmd` and
  `sessions`), so moving its two patterns into `gmd_syntax.py` changes its code hash. After the
  deploy every fleet store reads `behind_code` for both passes (the hub row's `derive_stale`
  alert) until it is re-ingested; 34.2's part changes no derived row. 35.0's parser edit changes
  the same hash in the same deploy ([[#specs-changed-35-0]]), so the deploy raises one alert for
  both. The release's deploy note names it, so the alert is not read as drift.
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

- Q-a (answered (a), L495): the save-state body that `recall_state` and the compaction handoff
  inject (2-3 `rel:` lines, about 150 B a session) keeps its lines for now; they are the
  handoff's own pointers. {#q-a}
- Q-b (answered (a), L495): an MCP `rmx_memory_recall(pack=true)` with no `channel` is a pull,
  lines kept (the channel argument decides, D1). {#q-b}
- Q-c (answered (a), L559, Q322): the strip and the after zero cover memory bodies; doc and
  code entry text keeps its `rel:` lines, counted apart by the instrument's kind split, and a
  later slice decides it ([[#measure-after-kinds]]). A strip at the tldr's build would change
  the stored tldr the embedder reads (`embedder.py:293`), so it is not a push-only change. {#q-c}
- Q-d (answered (a), L559, Q323): 34.2 builds in 0.94.0, and row 7's spec inherits the strip
  ([[#placement]]). {#q-d}
