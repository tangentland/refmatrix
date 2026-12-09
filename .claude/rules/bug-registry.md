---
description: Bug registry — read before fixing, log after fixing. Native replacement for the buglog.
globs: **/*
---

Bugs are tracked in `workflow/bug_registry.md` (a GMD registry, sibling to the mock and deferral
registries). The threshold to log is LOW — when in doubt, log it.

- FIRST, for any bug work (triage, a fix group, a bug fix, a routed or mop-up row): can the row
  plausibly be withdrawn? If so, strongly prefer withdrawing it (L577): status `withdrawn:
  <reason>; reopen if <...>`. Withdraw when the code is gone or about to be replaced by a scheduled task, the
  row duplicates or is covered by another row or plan, it is cosmetic with no live consequence,
  it was never reproduced and nothing shows it, or the fix costs more than it saves. Not for
  cost alone on a memory path, a live store's integrity, or a gate that cannot fail. A builder
  whose row could have been withdrawn says so in its report.
- **Fix at the second sighting (L599).** A bug seen a second time, independently (another agent
  or session: bump `Seen` 1 → 2), goes to the lead at once, who dispatches a one-agent fix to the
  area's owner in its own clone; it is not held for a release's fix group. The agent that sees it
  does not fix it inside its own task unless it sits in files that task already changes. Fixed at
  first sight: a failure on a memory path, a live store's integrity, a gate that cannot fail,
  security or a cross-project leak (ch-bsd BULLSHIT and GATE hold merges as before). A row seen
  once stays logged and unscheduled, and is withdrawn once two releases pass without a second
  sighting. The search before logging is what shows a second sighting: a repeat logged as a new
  row is a lost sighting. It covers the ch-bsd reports in `workflow/bullshit/` too: a MEH
  finding stays in its report with no row until it is seen a second time (L610).
- BEFORE writing a change, not only before fixing one: search `workflow/bug_registry.md` for the
  change's mechanism and its `Family`, not for its file names (`rmx grep` on the family and the
  root-cause words). Siblings share a mechanism, not a file (M8, L272). Before fixing any bug or
  error, also read it for a known fix, and, if `rmx` is installed, run
  `rmx memory search "<symptom>"`.
- AFTER fixing any bug, failed test/build/lint, or user-reported problem: append a row to the
  registry with symptom (verbatim error), file(s), root cause, fix, tags, status, seen, and the
  three M8 columns (L272):
  - `File(s)`: each site as `` `<sha>:<path>:<line>` (`<qualname>`) ``, the sha of the tree the
    bug was seen in (the line stays valid for good); the qualname is `Class.method`, `function`
    or `<module>` for module-level code (it survives edits and links method, class and module,
    L582), and the root
    cause names `introduced by <sha>` when known (`git log -S`, blame), else
    `introduced: unknown` (L578). Each site is followed by its locator: the exact text, whole and
    uncapped, of the shortest run of one to three consecutive lines from the site that is unique
    in its qualname's body (else its file), the lines joined by ` ⏎ `:
    `` `<sha>:<path>:<line>` (`<qualname>`) "<line text>" ``, or `locator: ambiguous (<n>)` when
    three lines are not enough (L583; one line is unique in its file 77% of the time, three
    97%); `scripts/bug-site.py <path>:<line>` prints the whole site once it lands (POP row wh),
    until then write it by hand. A bug with
    siblings adds `pattern: /<regex>/ (<n> at <sha>)`, its match count at that sha, with any `|`
    written `\|` (L579). The line text re-finds the site (`git grep -F`) and dates it
    (`git log -S'<line text>' --reverse -- <path>` gives `introduced by`).
  - `Family`: one of `test-isolation`, `graph-consistency`, `daemon-concurrency`,
    `silent-failure`, `generated-config`, `budget-latency`, `retrieval-ranking`,
    `memory-session`, `docs-process`, `other`.
  - `Prior`: `` `<anchor>` / <reach> / <class> ``, or `` `none` / n/a / novel ``, under
    `workflow/agents/m8-registry-prior.md`'s rubric (R1-R11). This is the earlier
    knowledge that covered the defect and whether its author met it.
  - `Guard`: the test, lint rule or hook that now enforces the lesson, or `prose-only`. A
    second `prose-only` row in the same family opens a guard task.

  A subagent writes the row under an id the lead allocated in its brief; agents allocate no ids.
- If you edit the same file more than twice to get one thing right, that likely signals a bug —
  log it.
- If a bug reappears after a prior fix, bump its `Seen` count and set status `recurring` — it needs
  a durable root fix, not another patch.
