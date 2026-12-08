---
gmd: "0.1"
id: locator-forms-2026-12-07
title: "meas-loc (L584): the literal then the structural address re-find 455/458 surviving sites and most rewritten ones; git log -L and a MinHash sibling finder earn no place"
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

- **Build the literal (L1) and the structural address (L2), in that order.** On the main sample
  (480 sites, git's truth) the literal alone re-finds 453 (0.944, Wilson [0.919, 0.961]) and is
  wrong on 4; it is never wrong on the 458 lines that survived. L1 then L2 re-finds 455 of the 458
  survivors, and L3 the last 3. On lines that did not survive (supplement S, 40 labelled by hand), the literal
  finds 3 of the 35 that have a successor; L2 finds 27, wrong on 3 of 40.
- **Fingerprints (L3) do about as well as L2 and add little after it.** L3 finds 28 of the 35
  successors on its own. As the third step of L584's order it gave 3 right answers and 5 wrong
  on the main sample. Its vote share does not tell right from wrong: wrong answers scored 0.54
  to 0.70, inside the range of right ones.
- **Drop `git log -L` (L4).** It re-finds 396 of 480 (0.825), below the literal alone, and 0 of
  the changed lines. It loses files that moved, functions with nested defs, and methods whose
  name appears earlier in the file.
- **The resolver cannot say "gone".** Where a line has no successor, L2 or L3 still answer:
  in S, L584's order gave a line for 92 of the 116 lines git calls gone, and 3 of the 5
  labelled no-successor sites got a wrong line. Report an L2 or L3 answer as "changed,
  candidate"; the L577 withdraw sweep should key on the literal's miss.
- **Do not build MinHash as a sibling finder.** Of the 18 earlier-bug pairs, 13 can be scored.
  5 of 14 prior links share a function (same path and qualname), and the site's qualname
  already finds those. The 9 with different functions score MinHash 0.008 to 0.086 (AUC 0.71
  [0.52, 0.90] against random registry pairs, post-hoc). Against random pairs that share a
  file, the pre-registered AUC is 0.61 [0.45, 0.77].
- **Registry coverage:** 470 of 642 rows (0.732) name a `src` function in their own text; 496
  (0.773) have one once fix commits are added; 101 (0.157) have no code site.
  {#answer-body}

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

The main sample's answers were computed with `e386fafb`'s rules; its truth was rerun with `235a209f`'s `truth.py`, which adds D1 beside the primary classes and leaves them unchanged. S ran at `235a209f`. Outputs `run-output-refind.txt`,
`run-output-refind-s.txt`, `check-cli.txt`, `run-output-adjudication.txt`. Cells are
right / wrong / none. {#refind-lead}

**A1's check.** At `341295f9`, 3,181 `cli.py` statement lines have a unique literal. Reverse
blame carries 3,067 of them into the `cli/` package and loses 114 (0.036, under the 0.05 cut). So
it follows the split for lines that moved verbatim, and the primary truth stands. Forward blame
`-C -C` (F2) recovers 3 of the 114. The check could not see lines that the split also rewrote
(`console.` → `_cli.console.`). Those are D1 ([[#d1]]). {#refind-check}

**Main sample (480).** The truth: 458 survived (0.954), 4 changed, 18 gone. Survival is
high because two thousand first-parent commits is one month here, and most lines outlive it.
{#refind-main-lead}

| truth | n | L1 | L2 | L3 | L4 | L5a | L5b |
|---|---|---|---|---|---|---|---|
| survived | 458 | 453/0/5 | 441/0/17 | 438/1/19 | 396/1/61 | **458/0/0** | 458/0/0 |
| changed | 4 | 0/1/3 | 3/1/0 | 2/1/1 | 0/0/4 | 3/1/0 | 3/1/0 |
| gone | 18 | 0/3/15 | 0/7/11 | 0/12/6 | 0/0/18 | 0/12/6 | 0/13/5 |
| all, git truth | 480 | 453/4/23 | 444/8/28 | 440/14/26 | 396/1/83 | 461/13/6 | 461/14/5 |
| all, D1 truth | 480 | 454/3/23 | 447/5/28 | 446/8/26 | 396/1/83 | 467/7/6 | 467/8/5 |
| all, F1 truth | 480 | 455/2/23 | 444/8/28 | 441/13/26 | 396/1/83 | 462/12/6 | 463/12/5 |

{#refind-main}

- L1's 5 survived misses: 3 sites with no unique run of 3 lines (`return None` twice) and 2 two-line
  runs whose second line changed. A run that extends below the site breaks when that next
  line is edited.
- L2 says nothing when the statement's index in its body shifts (`path-unresolved`, 22). Its
  node-type check keeps it from ever being wrong on a survived line.
- L3's misses on survivors are ties (15; repeated code) or below θ (10).
- L4's 83 misses: path gone (the `cli.py` split, 39); the literal not inside git's range (36;
  the python funcname range ends at the next nested def, and `def <name>(` takes the first
  match in the file); several matches in the range (3); no match (1); module scope (1); no
  locator (3).
- By sha (L5a): 120/120 right at 100 and 300 commits back, 113 at 1000, 108 at 2000.

**By how much the enclosing scope changed** (main, git truth): {#refind-change-lead}

| scope change | n | L1 | L2 | L3 | L4 | L5a |
|---|---|---|---|---|---|---|
| unchanged | 403 | 400/0/3 | 402/0/1 | 391/0/12 | 365/1/37 | 403/0/0 |
| light (≥ 0.9) | 46 | 38/1/7 | 34/6/6 | 37/6/3 | 20/0/26 | 40/6/0 |
| moderate (0.5-0.9) | 22 | 13/1/8 | 8/2/12 | 11/5/6 | 9/0/13 | 15/4/3 |
| heavy (< 0.5) | 5 | 2/1/2 | 0/0/5 | 1/1/3 | 2/0/3 | 3/1/1 |
| no counterpart | 4 | 0/1/3 | 0/0/4 | 0/2/2 | 0/0/4 | 0/2/2 |

{#refind-change}

**Supplement S (185 non-surviving lines; truth: 69 changed, 116 gone).** {#refind-s-lead}

| truth | n | L1 | L2 | L3 | L4 | L5a |
|---|---|---|---|---|---|---|
| changed | 69 | 1/1/67 | 42/6/21 | 45/9/15 | 0/0/69 | 49/11/9 |
| gone | 116 | 0/9/107 | 0/75/41 | 0/84/32 | 0/0/116 | 0/92/24 |

{#refind-s}

On S, θ trades right answers for wrong ones and never separates them. For changed lines, θ 0.3
gives 48/10/11 and θ 0.7 gives 32/3/34. For gone lines, θ 0.3 gives 96 wrong and θ 0.7 gives
63 wrong. Normalising names (`V`) changes little (43/6/20 at 0.5).

**Adjudication (40 S sites, labelled blind to source).** 35 have a successor at the base and 5
have none. The text truth matches the label on 19 of 40, and D1 on 21. The texts differ by more
than 0.6 for most rewritten statements (`with d._store_lock:` → `with _daemon_bind(d):`). So
S's "wrong" for L2 and L3 is mostly the truth's limit, not the layer's. {#refind-adj-lead}

| layer | all 40 | 35 with a successor | 5 with none |
|---|---|---|---|
| L1 | 3/1/36 | 3/0/32 | 0/1/4 |
| L2 | 27/3/10 | 27/1/7 | 0/2/3 |
| L3 | 28/3/9 | 28/2/5 | 0/1/4 |
| L4 | 0/0/40 | 0/0/35 | 0/0/5 |
| L5a | 30/6/4 | 30/3/2 | 0/3/2 |

L3's vote share on its 28 right answers runs 0.50 to 1.00 (median about 0.8); on its 3 wrong
answers it is 0.54, 0.60 and 0.70. One labeller and four uncertain labels (sites 3, 5, 13 and
31 in `adj-labels.tsv`), so this bounds the truth's limit; it is not a second truth. {#refind-adj}

## (B) Siblings {#siblings}

Outputs are `run-output-siblings.txt`, `run-output-siblings-posthoc.txt` and `bug-sites.json`
(every row's site tier, tree and functions). {#siblings-lead}

**Sites.** 13 of the 18 pairs can be scored. Five cannot: `31a-spec-r1-B1` and bug-214 have no
code site; bug-253 (prior of `i1e-r1-B2` and `bug-649`, defect of a third) names only scripts;
bug-575's prior bug-561 names none. {#siblings-sites}

**Pre-registered scores.** The true pairs' MinHash median is 0.047 (range 0.008 to 1.000).
{#siblings-auc-lead}

| null | n | MinHash AUC | exact Jaccard AUC | fp Jaccard AUC |
|---|---|---|---|---|
| random registry pairs | 2,000 | 0.817 [0.68, 0.96] | 0.840 [0.70, 0.97] | 0.805 [0.66, 0.95] |
| random registry pairs sharing a file | 2,000 | 0.609 [0.45, 0.77] | 0.613 [0.45, 0.78] | 0.607 [0.44, 0.77] |
| random function pairs at the base | 2,000 | 0.968 [0.90, 1.00] | 0.971 [0.91, 1.00] | 0.933 [0.84, 1.00] |

{#siblings-auc}

**Rank of the prior among all `src` functions at the defect's tree** (2,434 to 3,670 functions),
by exact Jaccard: 1 for 6 of 13, 4 for one, then 219, 268, 505, 628, 925 and 1,449. The
median is 4, and 7 of 13 are in the top 10. Ranked among the 496 resolvable registry rows by
MinHash, the prior's median rank is 38; 5 of 13 are in the top 10. {#siblings-rank}

**Post-hoc split, not pre-registered** (`siblings_posthoc.py`; b318's two priors scored apart,
14 links). A pair score is the maximum over two function sets, so when both bugs name the same
function it scores near 1 by identity, not by likeness. Five links share a function by path and
qualname: `t02-r1-S3`~bug-051 (`Daemon.serve_forever`), `b318-r1-B1`~bug-103 (`focus_hook`),
`0902-r1-B1`~bug-418 (`_error_text`), bug-285~bug-268 (`focus_graph_problem`) and bug-199~bug-050
(`check`, `write`). Those are the rank-1 hits. The other 9 links score MinHash 0.008 to 0.086 and
fingerprint Jaccard 0.000 to 0.106. Against 2,000 random registry pairs with disjoint sites
(median 0.008), that is AUC 0.71 [0.52, 0.90] for MinHash and 0.65 [0.46, 0.85] for
fingerprints. No threshold separates them without also passing most of the null. The sibling
signal in these pairs is the shared qualname, which an L578 site already gives the graph.
{#siblings-posthoc}

**Registry rows with a resolvable code site** (642 rows: 211 open, 431 finished). {#siblings-resolvable-lead}

| tier | rows | share |
|---|---|---|
| L578 site in the text | 1 | 0.002 |
| a function the text names | 469 | 0.731 |
| a function by the fix commit only | 26 | 0.040 |
| a src path but no function | 45 | 0.070 |
| none | 101 | 0.157 |

443 rows (0.690) name a `src` `.py` path that resolves. The text tier exceeds the path count
because a uniquely named function resolves without a path. The text rule's precision was not
audited: `bug-575` → `verbs.py:session` is one doubtful match. {#siblings-resolvable}

## For bug-site.py {#for-bug-site}

| layer | build? | the numbers that decide it |
|---|---|---|
| L1 literal | **yes, first** | 453/480 right, 4 wrong, 0 wrong on 458 survivors; finds a line only while its text survives (1 of 185 in S, 3 of 35 adjudicated successors) |
| L2 structural address | **yes, second** | fills most of L1's survivor misses (L1 then L2 = 455/458; L3 the other 3); 27 of 35 adjudicated successors, 3 wrong of 40; never wrong on a survivor |
| L3 winnowed fingerprints | optional; if built, a candidate with its score, never a located site | 28 of 35 successors alone, but third in order it adds 3 right and 5 wrong (main); its score overlaps between right and wrong (wrong 0.54 to 0.70); 14 wrong on the main sample against L2's 8 |
| L4 `git log -L` then L1 | **no** | 396/480, below L1 alone; 0 changed lines; breaks on file moves, nested defs and first-match names |
| L5 resolver (L1, L2, L3) | yes, as L584 orders it; L5a = L5b | 461/480 (0.960 [0.939, 0.975]), 467/480 with D1; 30 of 35 adjudicated successors |
| "gone" | from the literal's miss, not the resolver's silence | the resolver gave a line for 92 of 116 gone lines in S and for 3 of 5 labelled no-successor sites; L1 says nothing on 174 of 185 non-surviving lines and on 5 of 458 survivors |
| MinHash of the function for siblings | **no** | the 5 sibling links it scores high share a qualname, which the site gives; the 9 others score at most 0.086, AUC 0.71 [0.52, 0.90] post-hoc; against same-file pairs, AUC 0.61 [0.45, 0.77] pre-registered |

{#for-bug-site-table}

Two fixes for L1 come from its misses, neither measured. First, a run that grows only downward
fails when the next line changes, so allow windows around the site. Second, 3 sites had no
unique run within 3 lines. The ratio cut θ is not tuned: no value in 0.3 to 0.7 separates
right from wrong. {#for-bug-site-notes}

## Deviations {#deviations}

- **D1 (after looking at the main sample's 18 gone sites): cross-file pairing.** The
  pre-registered chain pairs a changed line only inside its own file's hunk. Six of the 18 gone
  sites left `cli.py` in the package split (`d9a48a37`), where the move also rewrote the line
  (`console.print(` → `_cli.console.print(`), and others moved to a new module (`graphread.py`,
  `backend.py`); A1's check could not see this, since it takes only lines whose literal is
  unchanged. D1: when the own-file step finds no descendant (file deleted, pure deletion or
  unpaired), pair against the added lines of every file in the same commit's diff, ratio ≥ 0.6
  and a unique maximum. Reported beside the primary truth (`truth = d1`), both numbers; D1 maps
  13 of the 18. The adjudication shows that D1 also pairs some wrong lines
  (`with d._store_lock:` → `lock = d._store_lock` in `_daemon_bind`). It matches the labels on
  21 of 40 against the text truth's 19. {#d1}
- **D2: supplement S and the adjudication were added after the main run.** Each was
  pre-registered in `#method` and committed before it ran (`235a209f`, then `dfa4bfc5`). S is
  conditioned on the truth and is never pooled with the main sample. {#d2}
- **D3: `siblings.py` ran slowly and was changed with its rules unchanged.** The MinHash is now
  computed only for pair scores; the ranks use the exact Jaccard, as pre-registered. One
  `git log` maps bug ids to commits, replacing one `--grep` per row with the same match
  (`bug-N` not followed by a digit). Tokens are cached per file. {#d3}
- **D4: the post-hoc split in (B)** ([[#siblings-posthoc]]) is not pre-registered. It is
  reported because the pre-registered pair score (a maximum over function sets) cannot tell a
  shared function from a similar one. {#d4}
- **(B) b318-r1-B1** takes its better-scoring prior (bug-103), as pre-registered. The post-hoc
  split scores both priors. {#d5}

## Asks {#asks}

No ask was sent during the run: A1 answered the open choice, and the rest is decided in
`#method`. For the lead: {#asks-body}

- **Q1:** should a second labeller relabel the 40 adjudicated sites for a κ? It changes only
  how firmly L2's and L3's 27 and 28 stand, not their order. My pick: no, unless L3 is a
  candidate to build.
- **Q2:** L577's withdraw sweep keyed on the literal's miss: write it into POP row wh's spec of
  `bug-site.py`? The resolver's silence is not a "gone" signal ([[#for-bug-site]]). {#asks-list}
