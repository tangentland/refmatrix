---
gmd: "0.1"
id: agent-brief-meas-loc
title: "Brief: meas-loc (ch-architect): which locator layers re-find a bug's site at HEAD, and which find its siblings (L584)"
tags: [agent-brief, measurement, bugs, locator]
metadata:
  node_type: brief
  created: 2026-12-07
---

# meas-loc: locator layers, measured {#root}

rel: implements -> [[plan-of-plans#queue]]

You are meas-loc, `ch-architect`. **Kind of work:** a read-only measurement. You write one
report and the scripts that produce it: no spec, no `src/`, no test. First read
`.claude/skills/self-audit/SKILL.md` and `.claude/skills/ch-architect-local/SKILL.md`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-meas-loc`, branch `meas-loc`, base master (the
  dispatch names the sha). No lane run: everything reads this clone's git history and files.
- **The question (L584, read it whole in `workflow/ledgers/rulings.md`, with L578, L579, L582,
  L583):** a bug's site is recorded as `<sha>:<path>:<line> (<qualname>)` plus a locator. Which
  layers should `scripts/bug-site.py` compute?
  - **(A) Re-find.** Sample sites in `src/refmatrix/**/*.py` at older shas (about 30, 100 and
    300 first-parent commits before HEAD; at least 300 sites in all, spread over files and
    functions, statements only, not blank or comment lines). Ground truth is git's own line
    mapping from that sha to HEAD (a diff-based mapping or `git blame --reverse`; pick one and
    say why): the line survived (where), changed, or is gone. For each layer, the share that
    re-finds the true line at HEAD, the share that finds a wrong line, and the share that says
    nothing:
    1. the L583 literal (the shortest unique run of one to three lines from the site, in the
       qualname's body, else the file);
    2. a structural address (qualname plus the statement's path in its `ast` tree);
    3. winnowed token fingerprints (MOSS-style over normalised tokens; you choose k, the window
       and the match threshold before the run);
    4. `git log -L :<func>:<path>` to follow the qualname, then 1 inside it;
    5. the resolver order of L584 (1, then 2, then 3).
    Break each down by how much the enclosing function changed between the two shas.
  - **(B) Siblings.** rep-365's replay names, in its row table
    (`workflow/measurements/plan36-replay-2026-12-07.md` `#row-table` and `#ranking-kinds`), the
    rows whose missed prior is an earlier registry row (about 18). For each such pair, find each
    bug's code site from its registry row (`Files`, and the fix commit's changed functions at the
    fix's parent; say when a row has none). Score each pair by MinHash of the enclosing
    functions' token shingles and by fingerprint overlap, against a null of random bug pairs and
    of random function pairs. Report how the true pairs rank (AUC, and the true sibling's rank
    among all functions in `src/`).
  - Also report what share of registry rows name a resolvable code site at all.
- **Pre-register:** before the first run, commit the sample rule, the ground-truth rule, each
  layer's parameters and thresholds and the null, in the report's `#method`. A change after
  looking is a deviation reported with both numbers.
- **Artifact:** `workflow/measurements/locator-forms-2026-12-07.md` (GMD: `#question`,
  `#answer`, `#method`, `#refind`, `#siblings`, `#for-bug-site` (which layers to build, with
  the numbers that decide it), `#deviations`, `#asks`), scripts and outputs in
  `workflow/measurements/locator-forms-2026-12-07/`; commit on your branch; report as text by
  SendMessage.
- **Ask (L562):** where this brief and the sources are silent or disagree on a choice that
  changes the measure, ask the lead by SendMessage with the options and your pick; go on with
  what the answer does not change.
- **Hard rules:** read-only against every live store and memory dir; no filesystem search from
  `/`; never export `REFMATRIX_ROOT`; lookups through
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb>` (read verbs). Anything you
  start in the background is polled inside your turn, never left for a later wake (bug-487).
- **Orient first:** a memory recall on fingerprints, locators and sibling bugs (M8's
  `exploration-registry-prior`), and rep-365's `#ranking`; name what you found.
- **Time box:** 150 active minutes. Near a limit, ask the lead with the shas done, what is
  left, the amount and why (L558).

limits: tool_calls=450 commits=10 lane_runs=1 active_min=150

## Amendments {#amendments}

- **A1 (ask: gap; `#lead` (A)'s "about 30, 100 and 300 first-parent commits"; asked by the
  first meas-loc before it stopped at 2026-12-08T01:12Z, answered by the lead on re-dispatch):** 30 back
  from `66ddc916` is `fbe0c9ed`, and no file under `src/` differs between it and the base, so it
  measures nothing → option (b): the shas 100, 300, 1000 and 2000 first-parent commits back from
  `66ddc916` (`e3a7f8ac`, `74051929`, `341295f9` before the `cli` package split, `502c2e5b`;
  23, 61, 127 and 167 `src/` files differ from the base), 120 sites each, 480 in all. Sites are
  mapped to `66ddc916`, not to the re-dispatch's master, so the four shas stay as stated. Ground
  truth: `git blame --reverse --first-parent -w -M -C <sha>..66ddc916` per file. Pre-register a
  check of it: a sample of lines at `341295f9`'s `src/refmatrix/cli.py` whose literal is unique
  at the base, and the share blame calls gone that the literal finds; if blame does not follow
  the split, say so in `#deviations` and fall back to the literal plus `git log -L` for the
  moved lines, with both numbers.
- **A2 (2026-12-07, the lead, the user's "make sure that is token conservative"; sent by
  SendMessage after the re-dispatch):** scripts do the work and each command prints a tally or
  at most ~20 lines, full outputs to files under the measurement dir; read only the rulings,
  registry rows and rep-365 anchors needed, never those files whole; no `git log -p` or
  whole-file blame or diff on screen, no re-reading a file it wrote; orient recall at `--k 5`;
  no subagents; the report written once from the tallies.
- **A3 (ask: scope; report `#asks` Q1, answered at the merge):** a second labeller
  for a kappa on the 40 adjudicated sites → no: L3 is not built as a locator (a scored
  candidate at most), and L2's choice stands on the main sample alone.
- **A4 (ask: scope; report `#asks` Q2):** the L577 withdraw sweep keyed on the literal's miss
  goes into POP row wh's `bug-site.py` spec → yes: a row whose literal matches nothing is a
  withdraw candidate; an L2 hit there reads "changed, candidate", never a located site.
