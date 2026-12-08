---
gmd: "0.1"
id: agent-brief-green-354
title: "Brief: green-354 (ch-builder, GREEN of 35.4): the section verb"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-354: GREEN of 35.4 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-354, `ch-builder`. **Kind of work: GREEN of a feature's first build** (35.4, the
section verb): you make red-354's tests pass and never change them. Named teammates get no
preloaded skills (bug-642): read `.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`,
`lane-verify`, `mutation-loop` and `ch-builder-local` first. {#lead}

## Where {#where}

- **Refmatrix:** clone `/Volumes/littlebig/refmatrix-green-354`, branch `green-354`: master
  `0547a01b` with red-354 `7126fade` merged (`b2a536b3`), then master again for this brief.
  `scripts/lane-mini.sh`, else `lane-local.sh`; never slot 7.
- **Upstream GMD:** clone `/Volumes/littlebig/gmd-green-354`, branch `green-354` at upstream
  `main` `8a9514f` (35.0's toolkit as live). You commit the toolkit half there. You never write
  in `~/claude_tools/gmd` (L342): the lead fast-forwards it.

## Read {#read}

- The spec `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.4-section-verb.md` whole: D1-D7,
  `#carry`, `#files`, `#risks`.
- red-354's notes `workflow/implementation_summaries/red-354.md`: each test, its E line, the
  spec issues and the toolkit probe.
- 35.0 as built: `tools/gmd/section.py`, `tools/gmd/lint.py` (the write lock, `--lock-wait`),
  and `workflow/implementation_summaries/green-350.md`.

## Rulings {#rulings}

- L523, L524, L534, L536 (plan-35); L546 (Q299-Q302 as recommended); L552; L601 (35.0's write
  contract keys on the store's owner; a `section set` that moves a stored owner is refused
  naming the edge, and the verb passes that refusal through).
- **red-354's spec issues, ruled as it resolved them:** (1) R2's "three lookups tried" names
  `nodoc`, `fx/nodoc` and the stem; (2) R1's stem case gives `doc_id` `stemonly`; (3) an
  `attr set` has no base, so its D4 stderr line names none; (4) R11's click dest names
  (`as_json`, `drop_anchor`, `drop_edge`, `content_file`, `values`, `unset`, `key`, `apply`).
- **Risk 1 (0930-CF1's class):** no instruction, skill, agent definition or hook text names
  `rmx section` or `mcp__rmx__section` in this change; the deployed rmx lacks it until 0.94.0.

## The upstream-first order (spec `#d3-toolkit`, 35.0 D6) {#upstream-order}

1. Build the toolkit half in the gmd clone: `section.py`'s `attr get --json` and `attr set
   --json` (the full attribute map after the write and the file's sha, the shapes red-354's R8
   holds), and any stream or argv rule `#d3-toolkit` names that 35.0 left out (red-354 found
   argv unshifted, refusals on stderr with exit 1, `--lock-wait`: keep them). Add a gate case
   per new form to `scripts/test-lint-gates.py` there; every case passes.
2. Mirror it into the refmatrix clone (`tools/gmd/section.py`, and `lint.py` if touched), pin
   `tools/gmd/UPSTREAM` to that upstream sha, and commit; `scripts/check-gmd-vendor.py` passes.
3. SendMessage the lead (`team-lead`) the upstream sha and the gate tally. The lead reads the
   upstream diff, runs the gate test, fast-forwards `~/claude_tools/gmd` and runs
   `scripts/lane-gmd-sync.sh all`, then replies. **Your lane runs wait for that reply.** Before
   it you may iterate with `GMD_UPSTREAM=/Volumes/littlebig/gmd-green-354`; that is not the run
   that counts. A later upstream fix repeats steps 1-3.

## Build and tests {#tests}

- The source half as `#files` says: `src/refmatrix/gmd_section.py` (the engine), the verb in
  `verbs.py` with its `CLI_MAP`, `CLI_ACTIONS` and `ACTION_DEFAULTS` rows, `cli/section_cmds.py`
  with its import in `cli/__init__.py`, `python -m refmatrix.modgen --write`, and
  `scripts/gen-cli-tree.py` for `docs/ARCHITECTURE.md`'s `cli-tree` section.
- Every RED test passes on a lane at your committed sha: `tests/test_gmd_section_verb.py`,
  `tests/test_verb_parity.py`, `tests/test_global_memory.py`. Also once: `tests/test_docs_generated.py`,
  `tests/test_mod_gates.py` (the generated mod) and `RMX_DEV_PYTHON=<dev tree>/.venv-eval/bin/python
  ./scripts/lint-gmd.sh` (zero errors, zero warnings). Re-run only a test that is wrong,
  insufficient, broken or regressed.
- **Mutants** (per `mutation-loop`; the spec has no `#mutants`): each refusal and guard in
  `gmd_section.py`, one at a time: the base check, the toolkit key check, `max_bytes`, the
  missing-doc lookup, and the pass-through of the toolkit's refusal and exit code; each killed by
  the RED test you name.

## Artifact {#artifact}

Branch commits in both clones; `workflow/implementation_summaries/green-354.md` (`kind: feature`):
per RED row the change and its test, the tallies and log names, the upstream sha and its gate
tally, the mutation table, self-audit. Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never edit a RED test; `ingest_gmd.py`, `store.py`, `daemon.py`,
  `verbs_host.py`, the hooks and the agent definitions are not changed (`#files`).
- Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted reads,
  memory recall at `--k 5`, no subagents, the report written once. Poll anything you run in the
  background inside your turn (bug-487).
- **Orient first:** a recall on the section verb and the vendored toolkit (`--k 5`);
  `scripts/rmx-master context` on `verbs.py`'s `CLI_ACTIONS` and `tools/gmd/section.py`; a
  registry search on Families `generated-config` and `graph-consistency`; name what you found.
- **Bugs you see (L599):** fix nothing outside your files; name each in your report with its
  symptom verbatim.
- **Ask (L562)** where the spec is silent or wrong, with the options and your pick; go on with
  what the answer does not change. **Time box:** as the limits say. Near a limit, ask the lead
  with the shas done, what is left, the amount and why (L558).

limits: tool_calls=500 commits=20 lane_runs=5 active_min=300

## Amendments {#amendments}
- **A1 (green-354's ask at `1346fad3`, L558):** (a): one verify run, six mutants (the brief's
  five and the exit-2 mapping), each its own sha, and one spare. The upstream step was done
  before this ask: `~/claude_tools/gmd` at `9f064f5`, every lane slot synced; your lane runs
  count. Merge master for this amendment.

limits: tool_calls=500 commits=20 lane_runs=8 active_min=300
- **A2 (green-354's ask at `b75dff0b`, L558):** one more lane run for the real pass-through
  mutant ("exit 1 read as success", `0d5633cb` on `mut354-exit1ok`); report mutant exit1 as
  equivalent, with the reason. bug-614's second sighting is the lead's to bump (done).

limits: tool_calls=500 commits=20 lane_runs=9 active_min=300
- **A3 (green-354's open item 4):** CLAUDE.md `#test-discipline` rule 6: a budget gets a
  test-sized knob and one test at the real default. Add an `envknob` override of the verb's
  deadline (the declared 25 s stays the default; name it like the module's other knobs), a test
  that the deadline is the declared one when the knob is unset, and two tests through the verb
  with your registered stand-in toolkit: the timeout path (the toolkit outlives its bound, is
  killed, and the answer names the candidate) and the spent-budget refusal (refused before the
  toolkit runs). Run `tests/test_gmd_section_verb.py` once at the new sha; one mutant on the
  kill path. Merge master for this amendment.

limits: tool_calls=600 commits=24 lane_runs=11 active_min=360
- **A4 (bsd-354's pass, [[bsd-354-f3d112e2]]: 0 BULLSHIT, 0 GATE, 4 SKETCHY, 2 MEH):** fix all
  six before the merge, in `gmd_section.py` and the verb's text in `verbs.py`; each is a bug fix
  (one agent, no red run): write its test as your own test function, never in RED's, run the
  file once at your sha. bsd-354 then confirms on the changed code (L448).
  - **bug-690 (S1, first sight under L599: a scope guard on a memory path):** compare paths by
    `st_dev`/`st_ino` along the parents, not by spelling; a case variant of every forbidden root
    (`.REFMATRIX`, `.GIT`, `PROJECTS/-p/memory`) is refused; plant each.
  - **bug-691 (S2):** kill the toolkit's process group on every way out of the wait (any
    exception, `KeyboardInterrupt` included), not only on a timeout; a test interrupts the wait
    and shows the doc unchanged.
  - **bug-692 (S3):** refuse before the write when the tree's toolkit cannot give the answer the
    action needs (one cheap capability probe), and report a malformed exit-0 write as landed,
    naming the missing keys and the toolkit, never as "refused". Plant the 35.0-era toolkit
    (gmd `8a9514f`) in a scratch tree.
  - **bug-693 (S4), the lead's ruling (b):** 35.0's refusal of an `--unset` of an absent key
    stays (it catches a mistyped key); the verb's description and its timeout message state that
    a replayed unset is refused naming the key; add a replayed-unset case.
  - **bug-694 (M1):** the timeout message follows `apply`: a dry run says nothing was written.
  - **bug-695 (M2):** stderr on an exit-0 answer is passed on as a warning; each value's type is
    checked, a wrong one refused naming the key and the toolkit (no traceback); an exit 2 names
    the toolkit's path.
  Merge master for this amendment. Report the shas and the run.

limits: tool_calls=750 commits=30 lane_runs=14 active_min=480
- **A5 (bsd-354's confirm at `aa4e7b35`: bug-690, 692-695 hold; bug-691 partly):** SIGTERM to
  the CLI or its group still leaves the toolkit running (the doc changed 3.5 s after exit -15),
  and `_spawn`'s docstring (`gmd_section.py:443`) says "SIGTERM turned into an exception", which
  is false (`#docs`: fixed before the merge). In `cli/section_cmds._call` (the main thread)
  install a SIGTERM handler that raises for the call's duration and restore the old one after;
  the interrupt test covers SIGINT and SIGTERM (parametrized); the docstring says what is true.
  Run `tests/test_gmd_section_verb.py` once at the new sha. Merge master for this amendment.

limits: tool_calls=750 commits=30 lane_runs=14 active_min=480
