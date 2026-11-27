---
gmd: "0.1"
id: task-25.2-thin-prompt-gate
title: "Task 25.2: one ack-only gate, beside the shared stoplist, decides whether scan-prompt and the prompt recall inject anything; a prompt made only of acknowledgements injects nothing and is counted, and a single content word still gets its recall (bug-165)"
tags: [task, plan-25, bug-165, scan-prompt, memory-recall, stopwords, gate, verbs, cliquedb]
metadata:
  node_type: task
  status: pending
  plan: plan-25-cliquedb-field-report
  created: 2026-11-08
  updated: 2026-11-27
---

# Task 25.2: ack-only prompt gate {#root}

> Plan: [[plan-25-cliquedb-field-report]]
> Status: Pending (spec drafted 2026-11-08; revision rounds 1-3 2026-11-09, [[#rev-round-1]],
> [[#rev-round-2]], [[#rev-round-3]]; r3 folded, a short r4-lite confirm is next; revision round 4
> 2026-11-13, [[#rev-round-4]]: built ONLY if [[#r0]]'s replay passes L34's band, else not built)
> Bug: bug-165 (cliquedb priority 2)
> Depends on: [[task-25.1-recall-hook-byte-budget]] merged (it moves the per-prompt recall into
> the verb, where this gate lives, and owns the hook generator; the after-measurement is taken on
> the packed payload); task 3.7 merged; [[#r0]]'s replay PASSED (L34). R0 itself needs no code.
> It runs on the labels as confirmed by the m1 confirm (plan review G32), which the queue orders
> before this task's build (L54 S10).
> Amended 2026-11-27 ([[#amended-2026-11-27]]): R0's first input set is re-specified (Q111 = a,
> [[#r0-sets]]).

rel: part-of -> [[plan-25-cliquedb-field-report]]
rel: depends-on -> [[task-25.1-recall-hook-byte-budget]]
rel: depends-on -> [[task-3.7-verb-it-backlog]]
rel: derives-from -> [[bug_registry#registry]]
rel: derives-from -> [[bsd-plan25-spec-r1-2f4a1df]]
rel: derives-from -> [[bsd-plan25-spec-r2-5b8ed15]]
rel: derives-from -> [[bsd-plan25-spec-r3-2f64edb]]
rel: depends-on -> [[feedback_reuse_shared_stoplist]]
rel: related-to -> [[task-24.2a-hook-verbs-explicit-session]]
rel: related-to -> [[task-21.1-context-usage-telemetry]]
rel: depends-on -> [[task-U1-use-observations]]

**Amended 2026-11-27 (spec alignment).** align-r11-13 read this spec against `master` `34607998`.
The lead ruled in L301 and the user answered Q111. What changed, each at its own site:
- **R0's first set is re-specified** (Q111 = a). L255 recorded the pilot's labels as lost, so
  the first set became U1's `caused` / `informed` classes plus explicit `used` rows. The labels
  were then recovered on 2026-11-27, so they are read beside U1's classes: [[#r0-sets]];
- R0 reports guardrail-memory uses apart from the rest, and L34's band reads the non-guardrail
  count (L226, L301): [[#r0-sets]];
- R0's and R5's gate rates are split into human and machine prompts by L268 A1's rule (L301):
  [[#r0-sets]], [[#r5]];
- a gated scan-prompt call's capture record carries the gated reason: [[#r4]];
- AC-6 plants a second ack set and a bypassing call site and is seen failing; AC-8 lists both
  (`#test-discipline` rule 5): AC-6, AC-8;
- the tests extend `tests/test_scan_stopwords.py` and the scan-prompt and recall files; no new
  per-task file (`#test-discipline` rules 1 and 2): [[#files-to-modify]].

g1 to g6, R1 to R3 and AC-0 to AC-5, AC-7 and AC-7b hold as written. Nothing is built, and M10
built no answer cue (L269), so nothing conflicts. The revision rounds below are history and are
not edited. {#amended-2026-11-27}

rel: derives-from -> [[spec-alignment-2026-11-26#rows-11-13]]

## Why {#why}

On "a - next", "yes next" and "i - next", cliquedb's scan-prompt content block carried ~500 tokens
of unrelated save-state «NEXT» hits, and the per-prompt recall returned its LARGEST payload of the
session (29,151 B on "yes next", 2026-11-08). Nothing in either path asks whether the prompt says
anything: scan-prompt's content leg runs whenever `extract_candidates` returns any token
(`scan.py:948`, `if content and cands`), and recall embeds whatever the prompt is. A prompt made
only of acknowledgements has no topic; every hit it gets is noise. {#why-lead}

The first draft gated any prompt with fewer than two content terms. Simulated on the STM rings'
input events ([[bsd-plan25-spec-r1-2f4a1df#s4]], counts only) it gated 8.6% of refmatrix prompts
and 7.6% of cliquedb's, and about half of those were ONE content word: `push`, `deploy`, `build`,
`commit`, `littlebig`, `fold`, `status`, `dispatch`, an issue reference `#44`. Those one-word
commands are exactly where guardrail memories fire (`push` has
`feedback_push_from_dev_not_deploy`, `littlebig` has `feedback_isolate_work_in_littlebig_clones`).
Gating them would remove the recall that justifies the hook. So the gate is narrowed to ACK-ONLY
prompts (orchestrator decision 2026-11-09).

Under the shared stoplist (`terms.STOPWORDS`, re-exported as `scan._PROMPT_STOPWORDS`) "yes", "a",
"i" are stopwords and "next", "ok", "continue", "go" are not. The stoplist is function words only
by design (`scan.py:60-73`): `next`, `go`, `use` can be real concepts. A genuinely different need
goes in a separate, documented set applied IN ADDITION ([[feedback_reuse_shared_stoplist]]).

## Decisions {#decisions}

| # | decision | reason |
|---|---|---|
| g1 | ONE function `terms.prompt_gate(prompt) -> PromptGate(passed, tokens, reason)` | two call sites (scan-prompt, prompt recall) and the mod later must agree |
| g2 | The gate tokenizes on WHITESPACE, not `scan._IDENT_RE` | `#44`, `25.2`, `bug-164` must be tokens it sees; the identifier regex cannot start on `#` or a digit. No second identifier regex is introduced: the gate only asks "is every token an ack" |
| g3 | `terms.ACK_WORDS`: a documented set of acknowledgement / continuation words, applied in addition to `STOPWORDS`, used ONLY by the gate | `next` must stay a matchable concept everywhere else |
| g4 | Gated iff EVERY token (punctuation stripped, lower-cased) is in `STOPWORDS ∪ ACK_WORDS` or is a list-marker shape (a single letter or digit, a roman numeral up to `x`, optionally followed by `.` / `)` / `-`, or a bare `-` / `—`), AND at least one token is an `ACK_WORDS` word or a list marker; an empty prompt is gated | a single content word, an issue or task number, or any identifier passes; a prompt made only of function words (`where are we`, `so where are we`) is a real question and passes (orchestrator 2026-11-09). `what now` also passes, but as a CONTENT-word prompt: `now` is in neither `terms.STOPWORDS` nor `ACK_WORDS` (r3 #m6) |
| g5 | The gate suppresses prompt-DERIVED output only: concept bundles, the content leg, helix, the prompt recall. The STM topic composite (session-derived, own `--composite-every` cadence) is not gated | on "yes next" the session's current topics are the relevant thing; AC-5 measures it |
| g6 | A gated call prints nothing and is counted | a one-line stub costs tokens on every ack; the count lives in telemetry ([[#r4]]) |

## Requirements {#requirements}

0. **R0 Replay the gate on the uses that sank Q10's gate, before anything is built** (L19, L34,
   revision round 4). The rule in R1 / R2 (g4) is applied, as written, by a standalone script that
   imports nothing from `src/`, to the DELIVERING prompt of every use in two sets:
   - the labelled CAUSED and INFORMED uses on prompt channels (11 of the 13 labelled pairs,
     [[measurement-injection-already-held-2026-11-13#gate-comparison]], labels from
     [[measurement-task-21.5-r12-pilot-2026-11-13]]);
   - the 16 R12 explicit uses on prompt channels (same addendum).

   Uses on `session_start` or `precompact` have no prompt and are counted as not applicable. The
   delivering prompt is read locally from `query.log` and the STM rings (the join the addendum
   used). The committed file is counts only:
   `workflow/measurements/task-25.2-gate-replay-<date>.md` holds n per set, n gated per set, the
   gate rate over all prompt calls in the same window, and the script's sha256. No prompt text is
   committed ([[feedback_no_raw_prompts_in_public_repo]]).
   - **Band (L34, pre-registered):** PASS iff 0 CAUSED / INFORMED uses and 0 explicit uses ride
     a gated prompt. PASS → R1-R5 are built as specced.
   - **FAIL (L43, pre-decided):** 25.2 is not built. bug-165 moves to the T3 backlog with R0's
     counts in its row. 25.3's helix half drops with it. Q10's rule (no separate gate) stands.

   The decision row is written in the measurement file and in [[#rev-round-4]] before any `src/`
   commit. R0 runs AFTER the m1 confirm (plan review G32), on the labels as confirmed there. The
   queue orders G32 before this task's build (L54 S10), so a built 25.2 can never rest on labels
   that change afterwards. **Amended 2026-11-27: the sets, the report and the rates are
   re-specified in [[#r0-sets]]** (Q111 = a; L226, L268 A1, L301). The band (0 and 0), the FAIL
   branch and the "counts only" rule above are unchanged. {#r0}
1. **R1 The gate.** `terms.prompt_gate(prompt: str) -> PromptGate`, a frozen dataclass
   `(passed: bool, tokens: tuple[str, ...], reason: str)`. Tokens are the whitespace-split prompt
   with leading/trailing `.,;:!?"'()[]` stripped and lower-cased. `passed` is False iff g4 holds:
   all tokens are stopwords, ack words or list markers, and at least one is an ack word or a list
   marker. A prompt of stopwords alone passes.
   `reason` is `"ok"` or `"ack-only: <n> tokens"` (never the tokens themselves: telemetry must not
   carry prompt text, [[feedback_no_raw_prompts_in_public_repo]]). {#r1}
2. **R2 `ACK_WORDS`.** In `terms.py` next to `STOPWORDS`, documented as gate-only. Initial
   membership, each with the motivating prompt shape in a comment: `ok okay k kk next continue cont
   go ahead proceed sure thanks thank ty please pls yep yeah yup yes y nope lgtm approved agree
   agreed done fine good great cool right correct exactly perfect nice option`. A word is added
   only with the prompt that motivated it named (shape only, no raw text). A word that is also a
   plausible command (`push`, `commit`, `deploy`, `build`, `status`) is NEVER added. {#r2}
3. **R3 Call sites.**
   - `scan.scan_prompt(...)` calls `prompt_gate(prompt)` first. Not passed → it returns the
     composite alone (when asked for and its cadence fires) or the empty string; no
     `match_concepts`, no content leg, no helix, no rerank.
   - Prompt recall: `verbs.memory_recall(..., gate_thin_prompt: bool = False)`. 25.1 R5 makes the
     per-prompt argv call the verb, so the CLI's `--stdin-json` passes `True` and the gate runs in
     the verb. Not passed → no retrieval, empty payload, exit 0. An explicit query
     (`rmx memory recall "next"`) is never gated. When 24.2a lands, `trigger="prompt"` implies
     `gate_thin_prompt=True`.
   - No other module re-implements the rule (AC-6). {#r3}
4. **R4 Counted, never silent.** Every gated invocation writes the call's existing telemetry row
   with `gated: "ack-only"`, `gate_tokens: <n>` and `retrieved: 0`: scan-prompt's `query.log` row
   and the recall channel's 21.1 row (`prompt_recall`). The hook-cost report shows a gated count
   per channel. Amended 2026-11-27: 31.5 release A writes one capture record per scan-prompt
   call, after `scan_prompt` returns (`cli.scan_prompt_cmd`). A gated call's record carries the
   same gated reason, so the capture does not read a gated prompt as an empty payload. {#r4}
5. **R5 Gate rate and noise, measured.** Before GREEN, re-run the gate over every input event in
   the local STM rings of refmatrix and cliquedb (counts only: gated / total, and a count of gated
   prompts with a token outside `STOPWORDS ∪ ACK_WORDS ∪ list-marker shapes` (g4's full union: a
   single letter or digit, a roman numeral up to `x`, optionally followed by `.` / `)` / `-`, or a
   bare `-` / `—`), which must be 0 by construction. The union MUST include the list-marker shapes:
   cliquedb's `b` / `c` option answers are gated by design, and a check over
   `STOPWORDS ∪ ACK_WORDS` alone would report them and invite "fixing" a correct gate, r3 #m6).
   Record the rate beside the first draft's 8.6% / 7.6%. After deploy, record bytes
   per UserPromptSubmit event (scan-prompt + recall summed) for ack prompts and real prompts, and
   whether rerank ran. If real prompts still carry save-state «NEXT» content hits with rerank live,
   log a new bug row (not fixed here). Amended 2026-11-27 (L301; L268 A1): every gate rate here
   is reported twice, for human prompts and for machine prompts, by the rule in [[#r0-sets]]. {#r5}

### R0's sets, report and rates (amended 2026-11-27; Q111 = a) {#r0-sets}

rel: amends -> [[#r0]]
rel: depends-on -> [[task-U1-use-observations#d8-rules]]
rel: depends-on -> [[measurement-task-21.5-r12-pilot-2026-11-13#recovered]]

**Why.** R0's first set was the 21.5 pilot's labelled CAUSED and INFORMED pairs. L255 recorded
those labels as no longer on disk, and Q111 = a replaced them. On 2026-11-27 the labels were
recovered from the labellers' transcripts, so the original set exists again beside its
replacement. R0 reads both. {#r0-sets-why}

**The sets R0 replays the gate on.** The rule, the standalone script and the delivering-prompt
join are R0's, unchanged. {#r0-sets-list}

| set | what it is | source |
|---|---|---|
| 1a | U1's `caused` and `informed` classes on the two prompt channels (scan-prompt, prompt recall), over U1's first window | U1's report-time classes ([[task-U1-use-observations#d8-rules]]); held-out rows are not uses |
| 1b | the recovered pilot labels: 5 CAUSED and 8 INFORMED of 201 pairs | `eval/spikes/task-21.5-r12-pilot/labels.tsv` (pair hash and label only) |
| 2 | every explicit `used` row on a prompt channel, in U1's window and in the 21.5 addendum's 16 | the recall events' `used` rows; [[measurement-injection-already-held-2026-11-13#gate-comparison]] |

- **Pre-registered before any count is read.** The measurement file's first commit holds the
  sets, the window's bounds, the join, the band and the script's sha256, and holds no count.
  The counts come in a second commit. This is the change Q111 = a asked to be pre-registered.
- **Set 1b needs its join rebuilt.** The labels are committed, but `pairs.jsonl`, which maps a
  pair id to its item and touch, was not recovered. The pairs are rebuilt from the ring with
  the pilot's draw (seed 21513) and checked against the committed pair hashes. A pair whose
  hash does not match is counted as not joinable and is reported; it is never guessed. If no
  pair joins, set 1b is reported as unusable and R0 rests on sets 1a and 2.
- **G32.** R0 still runs after the m1 confirm (M3). The confirm reads the recovered labels of
  set 1b; set 1a's classes are U1's own and need no confirm.
- **The user's note stays open** (Q111, verbatim: "depending on the result, we may still
  re-label a new set"). If the result is close, or set 1a is small, the lead puts a new
  labelled set to the user before the band is read as final. A new set is committed as a
  hashed fixture (L255).

**The report.** {#r0-sets-report}
- Every count is given twice: for uses of guardrail memories, and for the rest (L226). ADR 0007
  `#pointers` moves a memory encoded as a unit out of the per-prompt pack, so a gate cannot
  cost it its delivery.
- **L34's band reads the non-guardrail count** (L301): PASS iff 0 `caused` / `informed` uses
  (sets 1a and 1b) and 0 explicit uses (set 2) of non-guardrail memories ride a gated prompt.
  The guardrail count is reported beside it and does not decide the band.
- **Gate rates are split human / machine** (L301; L268 A1). A human prompt is a turn that does
  not start with "Another Claude session sent", "<bash-", "[Request interrupted" or "This
  session is being continued", and is not a `stm.is_ambient_text` shape. 438 of 627 held-out
  turns were machine turns in M10's split, so one pooled rate would mostly describe relayed
  messages. Machine prompts are counted, not dropped.

## Acceptance criteria {#acceptance}

0. **AC-0 R0 before any build** (bsd-spec-t3ab M4). The R0 measurement file exists with n and
   n gated per set, the window's gate rate, the script's sha256, and the PASS / FAIL row. A
   structural check over the script fails if it imports anything from `refmatrix` (the replay
   must not grade the code under test with itself). The file's commit, and G32's confirm report,
   are older than this task's first `src/` commit (commit order checked). Mutations: the script
   imports `refmatrix.terms` (AC-0's structural check fails); the decision row committed after the
   first `src/` commit (commit order).

Run in 23.0's sandbox on 25.1's fixture store, extended with 6 synthetic save-state-shaped memory
rows whose bodies carry a «NEXT» section, so scan-prompt's content leg has the noise cliquedb saw.
Run through the GENERATED UserPromptSubmit commands from `hooks._claude_hook_block(...)` with
`bash -c` and the envelope on stdin. At RED time, verify scan's content leg reaches those rows on
the fixture (the bsd could not trace how cliquedb's save-states reached it); if it does not, the
fixture is changed until AC-1 is RED, and the route is recorded. {#acceptance-lead}

1. **AC-1 scan-prompt on a bare ack.** The generated scan-prompt command on "yes next" prints a
   content block naming at least one fixture save-state at HEAD (RED, bytes recorded); after, 0
   bytes of concept / content / helix output (composite disabled; AC-5 covers it enabled).
2. **AC-2 recall on a bare ack.** The generated per-prompt recall command on "yes next" prints hits
   at HEAD (RED); after, stdout is empty and exit is 0.
3. **AC-3 The table.** Asserted through BOTH generated commands (scan-prompt: prompt-derived
   output present / absent; recall: retrieval ran / did not, read from the R4 row).
   - Gated: `yes next`, `a - next`, `i - next`, `ok`, `please continue`, `next.`, `yes.`, `go
     ahead`, `thanks!`, `1 - next`, `b)`, `—`.
   - Passed (the bsd's measured false-gate set, single content words): `push`, `deploy`, `build`,
     `commit`, `purge`, `reap`, `ugrep`, `littlebig`, `refmatrix`, `hooks`, `fold`, `status`,
     `dispatch`, `bsd`, `spec`, `vocab`, `login`, `#44`; and `do 25.2`, `bug-164?`, `ScanPrompt`,
     `fix rmx_context timeout`, `why is the daemon slow`, `yes, push`; the all-stopword status
     questions `where are we`, `so where are we` (gated 7 times across the two stores under the r1
     rule; decided 2026-11-09: a real status question, recall is useful there; these rows kill
     the "drop the ack-or-marker clause" mutation); and `what now`, which passes as a CONTENT-word
     prompt (`now` is not in `terms.STOPWORDS`, checked in the dev venv 2026-11-09), so it guards
     the false-gate side and does not test the ack-or-marker clause (r3 #m6).
   - At HEAD every gated row fails (nothing is gated).
4. **AC-4 Counted.** After AC-1..AC-3, `query.log` and the recall rows carry exactly one
   `gated: "ack-only"` row per gated invocation per channel and no prompt text in `reason` (RED:
   the field does not exist at HEAD).
5. **AC-5 Composite survives.** With the composite enabled and a session ring holding two topics,
   "yes next" prints the composite block and nothing else; its bytes are recorded.
6. **AC-6 One gate.** A structural test parses `src/refmatrix/` and fails if any module other than
   `terms.py` defines an ack-word set, or if scan-prompt or the recall verb decides "thin prompt"
   without calling `terms.prompt_gate` (the bypass check [[feedback_converge_repeated_shapes]]
   asks for). Amended 2026-11-27 (`#test-discipline` rule 5): the test proves it can fail. It
   plants a module with a second ack-word set, and a call site that decides "thin prompt"
   without the gate, and asserts that each plant is reported.
7. **AC-7 Verb parity.** `verbs.memory_recall(query="yes next", gate_thin_prompt=True, pack=True)`
   returns empty text and the gated reason; the parity test lists `gate_thin_prompt` with the CLI's
   `--stdin-json` as its twin.
7b. **AC-7b R0 parity** (PASS branch only). At GREEN, R0's replay is re-run with
    `terms.prompt_gate` imported from `src/` in place of the standalone rule, on the same local
    sets. It gives the same gated counts. Both implementations also run over AC-3's committed
    prompt table and must give identical verdicts row by row. A difference is a defect in one of
    the two, resolved before merge. Mutation: `src/`'s gate with the "at least one ack word or
    marker" clause dropped (AC-7b's row-by-row check differs on `where are we`).
8. **AC-8 Mutations that must FAIL a test:** gate on "< 2 content terms" (AC-3: `push` gated);
   `ACK_WORDS` not applied (AC-3: `please continue` passes); punctuation not stripped (AC-3:
   `next.` passes); list-marker shape not recognised (AC-3: `a - next` passes); adding `push` to
   `ACK_WORDS` (AC-3); dropping the "at least one ack word or marker" clause (AC-3: `where are
   we` gated); the recall call site skipping the gate (AC-2); the gated branch not writing
   its row (AC-4); gating the composite (AC-5). Amended 2026-11-27: AC-6's census with its
   module walk emptied, so it reports nothing (AC-6's two plants go unreported).

## Measurement {#measurement}

Rows appended to `workflow/measurements/plan-25-hook-bytes.md`: bytes per UserPromptSubmit event,
scan-prompt + recall, HEAD vs GREEN, for each AC-3 prompt, three runs each; R5's gate rate on the
local rings (counts only) beside the first draft's; R5's live counts after deploy.

## Files to modify {#files-to-modify}

| file | change |
|---|---|
| `src/refmatrix/terms.py` | `ACK_WORDS`, `PromptGate`, `prompt_gate()` |
| `src/refmatrix/scan.py` | `scan_prompt` gates first; gated telemetry row |
| `src/refmatrix/verbs.py` (`memory_recall`) | `gate_thin_prompt` |
| `src/refmatrix/cli.py` (`_memory_recall_impl`) | `--stdin-json` passes `gate_thin_prompt=True` to the verb; gated row through `_RecallCall` |
| `src/refmatrix/telemetry.py` | `gated` / `gate_tokens` fields; per-channel gated count in the hook-cost report |
| ~~`tests/test_task25_2_prompt_gate.py` (new)~~ | not created (amended 2026-11-27, `#test-discipline` rules 1 and 2). The gate's table and AC-6 extend `tests/test_scan_stopwords.py`; the scan-prompt cases extend the scan-prompt hook tests and the recall cases the prompt-recall tests (`tests/test_verbs_memory_recall.py`, the recall hook file), named at RED |
| `tests/test_verb_parity.py` | `gate_thin_prompt` twin |
| `workflow/bug_registry.md` | bug-165 → fixed at merge |

Amended 2026-11-27: cites are read by symbol. The content leg's condition is in
`scan.scan_prompt` (it was `scan.py:948`).

## Test strategy {#test-strategy}

- RED first on AC-1, AC-2, AC-3, AC-4 at HEAD (after 25.1 merges); recorded.
- No mock of the gate, scan-prompt, recall or telemetry; AC-3's table runs through the generated
  commands, because a unit-green gate that one call site skips is the failure this repo has had
  four times.
- Fixture save-state rows are synthetic; no cliquedb prompt or body is committed; R5 reads the
  local rings in-process and writes counts only.

## Open decisions {#open-decisions}

| # | decision | recommendation |
|---|---|---|
| o1 | Empty output vs a one-line stub on a gated prompt | empty; the count lives in telemetry (g6) |
| o2 | Gate the STM composite too | no (g5); revisit if AC-5's bytes on an ack exceed ~1,500 B |
| o3 | Number-like tokens (`25.2`, `#44`, `bug-164`) | pass: they are not ack words (g4) |
| o4 | `ACK_WORDS` membership owner | `terms.py`, one comment per addition; command-like words are never added |
| o5 | `gate_thin_prompt` as an explicit verb param, or wait for 24.2a's `trigger` | explicit param now, implied by `trigger="prompt"` later; 24.2a's d9 gains one line |

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan25-spec-r1-2f4a1df]] and the orchestrator's decisions of 2026-11-09.

| finding | change | anchor |
|---|---|---|
| S4 false gates on single-topic commands | gate narrowed to ACK-ONLY prompts (every token a stopword, an ACK_WORD or a list marker); whitespace tokens so `#44` is seen; AC-3 carries the bsd's measured false-gate set as must-pass rows; R5 re-measures the gate rate on the local rings (counts only); `ahead`, `option` added to `ACK_WORDS`; command words barred from it | [[#why]], [[#decisions]] g2/g4, [[#r1]], [[#r2]], [[#r5]], AC-3, AC-8 |
| S1 (25.2 half) the CLI does not call the verb | the gate is reached because 25.1 R5 moves the per-prompt rows into the verb; R3 says so | [[#r3]] |
| q5 / o3 | o3 restated under the ack-only rule | [[#open-decisions]] |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan25-spec-r2-5b8ed15]] with the orchestrator's decisions of 2026-11-09.

| finding | change | anchor |
|---|---|---|
| M4 `where are we` is gated and undecided | decided NOT gated: g4 now also requires at least one ack word or list marker, so an all-stopword question passes; AC-3 rows `where are we`, `so where are we`, `what now`; mutation added | [[#decisions]] g4, [[#r1]], AC-3, AC-8 |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan25-spec-r3-2f64edb#m6]]. Text only; the gate rule (g4) is unchanged.

rel: derives-from -> [[bsd-plan25-spec-r3-2f64edb]]

| finding | change | anchor |
|---|---|---|
| M6 R5's "0 by construction" check ignores list markers | the check's union is `STOPWORDS ∪ ACK_WORDS ∪ list-marker shapes`, g4's full union | [[#r5]] |
| M6 `what now` is not all-stopword | relabelled a content-word prompt (`now` is not in `terms.STOPWORDS`); `where are we` / `so where are we` still kill the ack-or-marker mutation | [[#decisions]] g4, AC-3 |

## Revision round 4 (2026-11-13, the plan review: L19, L34, L43) {#rev-round-4}

The plan review found that this gate has the shape the user rejected for non-human turns in Q10 (a
gated call prints nothing), and that it was never scored against the labelled and R12 explicit
uses that killed that gate (contra-b CB-13). L19 and L34 put it to a replay before it is built.
L43 pre-decides what happens if it fails. {#rev-round-4-lead}

rel: implements -> [[plan-review-2026-11-13#lead]]
rel: derives-from -> [[measurement-injection-already-held-2026-11-13#gate-comparison]]
rel: derives-from -> [[measurement-task-21.5-r12-pilot-2026-11-13]]
rel: related-to -> [[task-10.2-plan-10-injection-dedup]]

| item | change | anchor |
|---|---|---|
| L19 + L34: scored first | R0 replays g4 over the labelled CAUSED / INFORMED and R12 explicit uses on prompt channels, with L34's band (0 and 0) | [[#r0]] |
| L43: the else-branch | FAIL → not built; bug-165 to the T3 backlog; 25.3's helix half drops; Q10's rule stands. Nothing is re-specced and no user stop is needed | [[#r0]] |
| parity | AC-7b: the shipped `terms.prompt_gate` reproduces R0's counts | AC-7b |
| header | the build depends on R0's PASS; R0 has no code dependency | [[#root]] |
| R0 decision row | _written here when R0 reports: PASS or FAIL, with the counts_ | — |

10.2 R5 ("25.2's ack-only gate still runs first where it applies") holds only on PASS. On FAIL,
that clause has nothing to point at, and 10.2's owner removes it.

**Q8 note:** R1-R5 hold under Q8 a and c, where save-states stay in the store as
`session/recall-state` rows. **Under Q8 b** (save-states out at ingest), bug-165's noise source,
save-state «NEXT» content hits, no longer reaches scan-prompt. The acceptance lead's fixture of six
synthetic save-state rows would then not be reachable through the production bridge, and AC-1's
RED would need noise rows of another kind. Those are the lines that change under b. {#q8-b}

## Revision round 5 (2026-11-13, ch-bsd joint spec review r1; lead ruling L54) {#rev-round-5}

rel: derives-from -> [[bsd-spec-t3ab-ff1d453-369e0b5]]
rel: implements -> [[plan-review-2026-11-13#lead]]

| finding | change | anchor |
|---|---|---|
| S10 R0's re-run after a build was undecided | resolved by order: G32 runs before this task's build, and R0 runs on the confirmed labels; the re-run sentence is gone | [[#r0]], [[#root]] |
| M4 R0 had no AC; AC-7b named no mutation | AC-0 (the file, a script that imports nothing from `refmatrix`, commit order) with two mutations; AC-7b adds a row-by-row check over AC-3's table and a mutation | AC-0, AC-7b |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t3ab r4 CLEAN (2026-11-13/14) | `workflow/bullshit/2026-11-14-0015-spec-t3ab-r4.md` (CLEAN, 0B/0S/0M, over `spec-wave-t3a` up to `97dc7fa`) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t3ab-r4-451112c-29ad4a5]]
