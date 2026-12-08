---
gmd: "0.1"
id: locator-forms-2026-12-07
title: "meas-loc (L584): which locator layers re-find a bug's site at HEAD, and which find its siblings"
tags: [measurement, bugs, locator, fingerprints, minhash, L584]
metadata:
  node_type: measurement
  status: provisional
  created: 2026-12-07
---

# meas-loc: locator layers, measured {#root}

rel: implements -> [[agent-brief-meas-loc#lead]]
rel: implements -> [[agent-brief-meas-loc#amendments]]
rel: evidence-for -> [[ledger-rulings#rulings]]
rel: depends-on -> [[plan36-replay-2026-12-07#ranking]]
rel: depends-on -> [[exploration-registry-prior#headline]]

## Question {#question}

L584 proposes that `scripts/bug-site.py` compute a layered locator for a bug's site
(`<sha>:<path>:<line> (<qualname>)`): the L583 literal, a structural address, winnowed token
fingerprints, `git log -L` in the re-find, and a MinHash of the enclosing function for
siblings. Which layers earn their place? (A) How often does each layer re-find a site sampled at
an older sha at the true line at `66ddc916`? (B) Do the replay's earlier-bug pairs score higher
on MinHash or fingerprint similarity than random pairs? And what share of registry rows name a
resolvable code site at all? {#question-body}

## Answer {#answer}

Pending the run. {#answer-body}

## Orientation {#orient}

- Memory recall ("fingerprints locators sibling bugs registry prior"): no memory on locators or
  fingerprints; the nearest are the `quoted_line_sibling` and `cause_broader_than_diff` ch-bsd
  impressions (a fix that patches one site leaves the same shape elsewhere), which is (B)'s
  premise.
- M8 ([[exploration-registry-prior#headline]]): 10 defects had an earlier registry row as their
  earliest prior; a registry search by the files being edited ranks the sibling top-5 for 3 of
  10, a search by mechanism for 6 of 10.
- rep-365 [[plan36-replay-2026-12-07#ranking]]: BM25 over item text reaches 10 of the 18
  registry priors at 4 KB; typed graph paths and the call graph reach 1 of 46 (seeds not
  selective). The 18 pairs are its `#ranking-rows` rows whose prior kind includes `registry`.
  {#orient-list}

## Method (pre-registered) {#method}

Committed before the first run. Scripts in `locator-forms-2026-12-07/`: `common.py` (all
parameters), `sample.py`, `truth.py`, `layers.py`, `report_a.py`, `siblings.py`. Everything
reads this clone's git history (`git show <sha>:<path>`); no store is opened. Python 3.14
`ast` and `tokenize`. {#method-lead}

### Sample {#method-sample}

- **Shas (A1):** 100, 300, 1000 and 2000 first-parent commits back from `66ddc916` (the
  base): `e3a7f8ac`, `74051929`, `341295f9`, `502c2e5b`. 120 sites each, 480 in all.
- **Eligible lines:** the first line of every `ast.stmt` in `src/refmatrix/**/*.py` at that sha,
  except def/class headers and docstrings (so never a blank or comment line).
- **Draw:** statements are grouped by enclosing scope, the qualname (`Class.method`, nested
  `outer.inner`, `Class` for a class body, `<module>`); 120 scopes are drawn uniformly without
  replacement (`random.Random("meas-loc:<sha>")`), then one statement uniformly within each. One
  site per scope spreads the sample over files and functions.

### Ground truth {#method-truth}

- **Survived:** `git blame --reverse --first-parent -w -M -C <sha>..66ddc916 -- <path>` (A1)
  carries the line to `66ddc916`; the truth is blame's path and line there. Reverse blame is
  git's own forward line mapping, with within-file moves (`-M`), copies from files changed in
  the same commit (`-C`) and whitespace (`-w`) handled by git, so no mapping of mine stands in
  for it.
- **Changed:** blame stops at commit X, so X's first-parent child N changed or removed the line.
  In `git diff -w -M -C -U0 X N` the hunk holding the line is read; the added line most like it
  (difflib ratio of stripped text ≥ 0.6, ties to the nearest relative position) is its
  descendant, and blame --reverse runs again from N on it. The chain repeats (at most 25 steps);
  a line that reaches `66ddc916` after ≥ 1 such step is `changed`, its truth the line reached.
  Blame alone cannot tell changed from gone; this pairing rule is the one addition to A1.
- **Gone:** a removal hunk with no added line, a pairing below 0.6, or a deleted file.
- **A1's check of the `cli` split (pre-registered):** at `341295f9`, the statement lines of
  `src/refmatrix/cli.py` whose stripped text is unique in that file and occurs exactly once in
  `src/` at the base. Each is findable by its literal, so the share blame calls not-surviving is
  blame's loss on the split. **Cut: a share ≥ 0.05 means blame does not follow the split.**
  Then, for sites the chain calls gone, two fallbacks are reported beside the primary, with
  both numbers: **F1** (A1's literal fallback) the site line's stripped text, unique in its file
  at the old sha and once in `src/` at the base, is the truth; **F2** forward
  `git blame --first-parent -w -M -C -C <sha>..66ddc916` over the base's `src/refmatrix/cli/*`
  maps boundary lines back to `(path, line)` at the old sha. `git log -L` cannot serve here: its
  range is resolved at the tip and it does not follow a range across files, so F2 is git's
  cross-file mapping instead. F1 favours layer 1 by construction and is labelled so.
- **Sanity:** a survived line's base text must equal the old text with whitespace removed;
  mismatches are counted.

### The layers {#method-layers}

Each layer answers a base `(path, line)` or nothing. **Right** = the truth's path and line
exactly; **wrong** = any other line (every answer for a gone site is wrong); **none** = no
answer (the right outcome for a gone site).

1. **L1, the L583 literal.** Built at the old sha: the shortest run of 1, 2 or 3 consecutive
   lines starting at the site line that is unique (lines compared stripped) in the qualname's
   body (`<module>`: the file); none unique → `locator: ambiguous`, L1 says nothing. At the
   base: unique in the qualname's body (same path, else the one file defining the qualname),
   else unique in the same path, else unique in `src/`; a step with ≥ 2 matches stops with
   nothing.
2. **L2, the structural address.** The qualname plus the typed `ast` path from its def (or the
   module) to the statement (`body[1]:If / orelse[0]:For / body[0]:Expr`). At the base: the
   same path, else the one file defining the qualname; every step's field, index and node type
   must match; two scopes with the qualname must resolve to one line.
3. **L3, winnowed fingerprints.** Tokens by `tokenize`, comments and layout dropped, strings →
   `S`, numbers → `N`, f-string delimiters → `F`, names and operators kept. **k = 5** tokens,
   **winnow window w = 4** (MOSS robust winnowing; any shared run of 8 tokens yields a shared
   fingerprint), over the site's lines **L−3..L+3**; each fingerprint keeps its line offset
   from L. At the base, every k-gram of every `src/` file votes for the line its offset implies;
   the answer is the (file, line) with the most distinct fingerprint votes when its **share ≥
   θ = 0.5** and no other candidate ties. Sensitivity, reported, not chosen after: θ 0.3 and
   0.7, and names normalised to `V`.
4. **L4, `git log -L` then L1.** The function's range at the base by git's own `-L :<funcname>`
   resolver with git's python funcname driver (`*.py diff=python`,
   `gitattributes-python`): regex `def <name>(` (a class body: `class <name>[^A-Za-z0-9_]`),
   first match in the same path (that is `-L`'s rule), read with `git blame -L` over one commit
   (the same range parser `git log -L` uses; `-L` resolves its range at the tip, so its history
   walk cannot start from the old sha and adds no answer). Then the L1 run, unique inside that
   range. `<module>` sites: unique in the same path. Path gone: nothing.
5. **L5, L584's resolver.** **L5a** as L584 states it: L1's body step, then L2, then L3 at θ.
   **L5b**: all of L1 (body, file, `src/`), then L2, then L3.

### Breakdown by scope change {#method-change}

The enclosing scope's own-line tokens (its span minus nested def/class spans) at the old sha
against those of the base scope holding the truth line (a gone site: the base scope with the
same qualname, same path else the one file): difflib ratio → `unchanged` (identical), `light`
(≥ 0.9), `moderate` (0.5-0.9), `heavy` (< 0.5), `no counterpart`. Every table also splits by sha
and by truth class. Shares carry Wilson 95% intervals.

### (B) Siblings {#method-siblings}

- **Pairs:** the 18 rows of [[plan36-replay-2026-12-07#ranking-rows]] whose prior kind includes
  `registry` (b318-r1-B1 has two registry priors: the pair takes the higher-scoring one).
- **A bug's site** (a set of functions), first rule that yields one: (1) L578 sites in its text
  (`<sha>:<path>:<line>` → the innermost function there); (2) identifiers its text names, in
  backticks or followed by `(`, that are a function's name or qualname in a `src` file its text
  names at its tree (≤ 3 matches per identifier), else the one function in `src` with that name
  (≥ 5 characters); (3) the functions its fix commit changed, at the fix's first parent
  (removed lines' innermost functions; an insertion's preceding line), within the named files
  when any: a registry row's earliest non-merge commit whose message names it and touches
  `src/refmatrix` (else the earliest merge); a ch-bsd row's first sha in its evidence cell. A
  bug's tree: a registry row's last first-parent commit on its Opened date; a ch-bsd row's
  audited sha (its report id's hex). Text: a registry row's section; a ch-bsd row's
  CLOSED/OPEN line.
- **Scores:** each function's token 5-gram shingles (L3's tokens over the whole def span):
  **MinHash** with 128 hash functions `(a·x + b) mod (2^61 − 1)` (seed 584) and its similarity
  (equal slots / 128); the exact shingle Jaccard it estimates; and the **fingerprint overlap**,
  the Jaccard of the winnowed (k 5, w 4) fingerprint sets. A pair scores the maximum over its
  two function sets.
- **Nulls:** 2,000 random pairs of resolvable registry rows (true pairs excluded); 2,000 random
  pairs of functions at the base; secondary, 2,000 random registry pairs whose sites share a
  file (does similarity add anything over "same file"?). **AUC** (Mann-Whitney, ties ½) with a
  Hanley-McNeil 95% interval.
- **Rank:** the prior's function among every function in `src` at the defect's tree, scored by
  max exact Jaccard (and fp Jaccard) against the defect's functions; the prior's function is
  taken at the same `(path, qualname)` there, else the one function with that qualname, else
  its own version. Secondary: the prior's rank among all resolvable registry rows by MinHash.
- **Resolvability:** over every registry row (open and finished), the share whose own text
  names a function in `src` (rules 1-2), the share with a function by text or fix commit, and
  the share naming a `src` `.py` path that resolves.

### Supplement S (pre-registered after the main run, before S ran) {#method-supplement}

Added after the main sample's truth was seen: 458 of its 480 sites survive verbatim, so it
cannot tell the layers apart where they differ (changed and moved lines). **S** draws only lines
reverse blame does not carry to the base: at each of the four shas, eligible statements (the
main rule) whose blame commit is not `66ddc916`, grouped by scope, 60 scopes drawn uniformly
without replacement (`random.Random("meas-loc-S:<sha>")`, fewer when fewer exist), one line
each, main-sample sites excluded (`sample_s.py`). S is conditioned on the truth, so its shares
are reported apart and never pooled with the main sample's. The truth, the layers, their
parameters and the scoring are the main sample's unchanged, with D1 ([[#deviations]]) reported
beside the primary truth as in the main sample.

### Adjudication of S (pre-registered after S ran, before any label) {#method-adjudication}

S showed that the text truth calls a rewritten statement gone when its new text is less than
0.6 like the old (`with d._store_lock:` → `with _daemon_bind(d):`), while L2 and L3 point at
that rewrite; and that D1 sometimes pairs a different statement. So an answer scored "wrong"
on S may be the successor. 40 S sites are drawn uniformly (`random.Random("meas-loc-adj")`);
each gets the union of base lines proposed by the blame truth, D1, L1, L2 and L3, shuffled and
lettered with their sources hidden in `adj-key.json` (`adjudicate.py packet`). The labeller
(meas-loc) picks the candidate that is the old statement's **successor** (the statement doing
the same job in the descendant of the enclosing scope, arguments or names possibly changed),
or `none`, in `adj-labels.tsv`, before `adjudicate.py score` reads the key. One labeller, so
the labels carry no agreement measure; they bound how much of S's "wrong" is a truth artifact.

### Not pre-registered, and so not claimed {#method-limits}

The thresholds that a reader might want after seeing the curves (θ other than 0.3/0.5/0.7, a
different pairing ratio) are reported as distributions, not tuned. The sample covers `src/`
Python only; tests, scripts and shell sites are out of scope.

## (A) Re-find {#refind}

Pending the run. {#refind-body}

## (B) Siblings {#siblings}

Pending the run. {#siblings-body}

## For bug-site.py {#for-bug-site}

Pending the run. {#for-bug-site-body}

## Deviations {#deviations}

- **D1 (after looking at the main sample's 18 gone sites): cross-file pairing.** The
  pre-registered chain pairs a changed line only inside its own file's hunk. Six of the 18 gone
  sites left `cli.py` in the package split (`d9a48a37`), where the move also rewrote the line
  (`console.print(` → `_cli.console.print(`), and others moved to a new module (`graphread.py`,
  `backend.py`); A1's check could not see this, since it takes only lines whose literal is
  unchanged. D1: when the own-file step finds no descendant (file deleted, pure deletion or
  unpaired), pair against the added lines of every file in the same commit's diff, ratio ≥ 0.6
  and a unique maximum. Reported beside the primary truth (`truth = d1`), both numbers; D1 maps
  13 of the 18. {#d1}

## Asks {#asks}

None yet. {#asks-body}
