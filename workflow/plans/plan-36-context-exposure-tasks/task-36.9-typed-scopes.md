---
gmd: "0.1"
id: task-36.9-typed-scopes
title: "Task 36.9: typed scopes: the closed topic list (reader, lint, nodes), the [[code:<path>::<qualname>]] target under every verb, the one recorder with at and the fp per type, the hashes the bridge keeps, the MEMORY-RULES text"
tags: [task, plan-36, scope, typed-scopes, gmd, verbs, graph, fingerprints]
metadata:
  node_type: task
  status: approved
  kind: feature
  pop_row: 36
  plan: plan-36-context-exposure
  created: 2026-12-08
  author: ch-architect (arch-wh)
---

# Task 36.9: typed scopes {#root}

> POP row 36 · kind: feature, its first build: RED and GREEN apart (L415) · specified by ADR
> 0009 `#amend-scope` S1-S8 (Accepted, L589) · read at `7f21020c` · after 36.1, 36.8, 35.0
> and row wh; before 36.2 · subjects: `memory` (the bridge, MEMORY-RULES), `cli` (the verb),
> `instructions` (the check unit, the bind dialect), `store-daemon` (node meta, pending refs),
> `lanes-tests` · shared code (the bridge, ingest, the toolkit): a ch-bsd pass at its merge
> (L559).

rel: implements -> [[plan-36-context-exposure#tasks]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-tasks]]
rel: derives-from -> [[ledger-rulings#rulings]] {row="L570, L574, L575, L581, L582, L584, L585, L588, L589, L592"}
rel: depends-on -> [[task-36.1-code-areas#d9-graph]]
rel: depends-on -> [[task-35.0-gmd-0-2#d2-edges-commit]]
rel: depends-on -> [[task-35.0-gmd-0-2#d3-extent]]
rel: depends-on -> [[task-35.0-gmd-0-2#d6-home]]
rel: depends-on -> [[task-wh-bug-site#d1-module]]
rel: related-to -> [[locator-forms-2026-12-07#for-bug-site]]
rel: related-to -> [[spec-lessons#subject-memory]]

## Goal {#goal}

Every item says where and when it applies through typed scopes from a closed list, and each
typed edge carries the commit it was confirmed at and its type's fingerprint, printed by one
recorder so no writer composes one (ADR 0009 S1-S3). This task builds the list and its lint and
nodes, the `[[code:<path>::<qualname>]]` target under every verb, the recorder, the current
hashes the bridge keeps for drift, and the MEMORY-RULES text the lead applies at the merge (S7,
L589). It writes no item's scopes (36.2's backfill, 36.3's classify), compares no drift (36.3)
and selects nothing (36.4, 36.5). {#goal-body}

## D1. The topic list {#d1-list}

`.claude/scope-topics.md`, project-local, `gmd: "0.2"` (its values carry node attributes), on
36.1 D1's pattern: the reader, lint and node derive are packaged, the list is the project's own
(ADR 0007 `#layers`). {#d1-lead}

- **Frontmatter** carries the GMD keys plus `scope-topics:` with exactly `version: 1`; any other
  key is a list error naming it.
- **Body:** `# Scope topics {#root}`, then one `## <Type> {#<type>}` per type, in this order:
  `process`, `mechanism`, `action`, `behavior`, `other`. `code:` has no section: its targets are
  the area table's ids and resolved symbols (S1).
- **`process`**: a list of wikilinks, one per admitted anchor (the seeds of
  [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-seeds-table]], verbatim). A
  value's node is the anchor's own node.
- **`mechanism`**: one `### <family> {#<family>}` per Family except `other` ([[#q1]]), and a
  list of the ten wikilinks `[[self-audit#q-real]]` ... `[[self-audit#q-power]]`
  (`workflow/SELF_AUDIT.md`, the one doc holding all ten anchors).
- **`action`**: one `### <title> {#<value-id>}` per value: an attribute block with `source:`,
  then one fenced `yaml` block holding `bind:` (a list in a unit's bind dialect, read and
  validated by `instructions._validate_bind`) and `fixtures:` (`fire:` and `pass:` envelopes, as
  a unit's). An action may instead say `unit: <unit id>` in its block and hold no `bind:`; it
  then uses that unit's bind, and its own fixtures must still fire and pass through it (S2: one
  matcher, one home).
- **`behavior`**: `### <title> {#<value-id>}` with `source:` and `detector:`, one of
  `<path>::<qualname>` (a function that detects it), `unit:<id>` (a unit whose ledger shows it),
  or `none`.
- **`other`**: the section's own anchor is the one node for every label
  (`[[scope-topics#other]] {label="<text>"}`); it holds no values.
- **Value ids** are `[a-z0-9][a-z0-9-]*`, unique across the file (one GMD doc, one anchor
  namespace), and stable addresses (renamed only through the curator, ADR 0009 S2).
- **Seeds:** the ADR's table; the action matchers are [[#seed-actions]], the behavior detectors
  [[#seed-behaviors]]. `lint-gmd.sh` adds the file to its scope (as 36.1 adds
  `.claude/code-areas.md`), so every wikilink in it is checked by the GMD gate.

### Seed actions {#seed-actions}

Matchers are EREs in the bind dialect (`PreToolUse` unless named). Each action carries one fire
and one pass fixture at least; GREEN may correct a regex only where its own fixture shows it
wrong, and names each correction in the summary. An `Edit` family bind is four binds, one per
tool, `NotebookEdit` matching `notebook_path`. {#seed-actions-lead}

| id | tool | match (field: ERE) | prefilter / where | reuse |
|---|---|---|---|---|
| `bash-background` | `^Bash$` | `run_in_background: '^(true\|True)$'` | - | - |
| `bash-test-run` | `^Bash$` | `command: '(^\|[\s;&\|(])(([^\s;&\|]*/)?python[0-9.]*\s+-m\s+)?pytest(\s\|$)'`; a second bind `command: 'scripts/lane-(mini\|local)\.sh'` | `pytest`; `lane-` | - |
| `bash-git-ref` | `^Bash$` | `command:` git, any global flags, then `checkout\|switch\|merge\|reset\|rebase\|cherry-pick\|revert\|commit\|am\|stash\|restore\|pull\|tag\|update-ref\|branch\s+-[dDmMf]` (the `deploy-from-master` bind's verb set, widened) | `git` | - |
| `bash-git-merge` | `^Bash$` | `command:` git then `merge(\s\|$)` | `merge` | - |
| `bash-git-push` | `^Bash$` | `command:` git then `push(\s\|$)` | `push` | - |
| `bash-store-write` | `^Bash$` | `command: '(^\|[\s;&\|(])([^\s;&\|]*/)?(rmx\|rmx-master)\s+(sync\|ingest\|ingest-gmd\|reingest\|protect\|unprotect\|noise\|unnoise\|forget\|partition\|daemon\|hub\|memory\s+(add\|forget\|organise\|compile\s.*--apply))(\s\|$)'` (PROJECT_PROFILE `#corpus`'s write list) | `rmx` | - |
| `bash-service-restart` | `^Bash$` | `command: '(rmx\s+(daemon\|hub)\s+(start\|stop\|restart)\|launchctl\s+(kickstart\|bootout\|bootstrap\|load\|unload\|kill))'` | `rmx`; `launchctl` (two binds) | - |
| `bash-deploy-pull` | `^Bash$` | `command: '(^\|[\s;&\|(])([^\s;&\|]*/)?git\s'` | `git`; `where: path:~/refmatrix` and `path:/Users/tholley/refmatrix` (two binds, as the unit) | - |
| `bash-live-store-read` | `^Bash$` | `command: '\.refmatrix/catalog'` | `catalog` | - |
| `edit-src` | Edit family | `file_path: '(^\|/)src/refmatrix/'` | - | - |
| `edit-templates` | Edit family | `file_path: '(^\|/)src/refmatrix/templates/'` | - | - |
| `edit-tests` | Edit family | `file_path: '(^\|/)tests/'` | - | - |
| `edit-memory-dir` | Edit family | `file_path: '/\.claude/projects/[^/]+/memory/'` | - | - |
| `edit-generated` | Edit family | `file_path: '(^\|/)\.claude/(settings\.json\|hooks/)'` | - | - |
| `edit-version` | Edit family | `file_path: '(^\|/)(pyproject\.toml\|src/refmatrix/__init__\.py\|src/refmatrix/templates/VERSIONS\.json)$'` | - | `version-edit` when its bind passes these fixtures |
| `agent-dispatch` | `^(Agent\|Task)$` | none | - | - |
| `send-message` | `^SendMessage$` | none | - | - |
| `turn-end` | none | none; events `Stop` and `SubagentStop` (two binds) | - | - |

{#seed-actions-table}

Overlap is allowed (an edit under `templates/` is `edit-src` and `edit-templates`): select ranks
every matching item ([[refmatrix/adr-0009-context-pool-and-selection#amend-scope-select]]).

### Seed behaviors {#seed-behaviors}

| id | detector |
|---|---|
| `idles-on-background-run` | `scripts/utilization.py::waiting_alerts` |
| `runs-tests-inline` | `unit:test-output-to-file` |
| `writes-live-store-as-subagent` | `unit:subagent-store-write` |
| `edits-one-file-thrice`, `skips-orient-first`, and the seven the ADR lists with detector `none` | `none` (a source line names the signal: STM tool events; a transcript with no recall before the first write) |

{#seed-behaviors-table}

GREEN confirms each named detector exists at its base (a function, a unit id); one that does
not is `none` with the signal named, said in the summary.

## D2. Reader, lint and check {#d2-lint}

`pool.topics(repo, *, at=None)` reads the list (at a commit when given), and
`pool.check_topics(repo, *, at=None)` is its one judge. {#d2-lead}

- **Findings** (each naming the file, the line and the reason): an unknown type section; a
  section out of order or twice; a duplicate value id; a value with no `source:`; an action whose
  `bind:` fails `_validate_bind`, whose `unit:` names no unit, or whose fixtures do not fire
  (fire) or do fire (pass) through `instructions._bind_fires`; a behavior detector that does not
  resolve (no such function at the commit, no such unit); a list item in `process` or
  `mechanism` that is not exactly one wikilink; a `process` link with no `#anchor`, or to an
  anchor 35.0 D3 cannot address (it could carry no `section_fp`, [[#d6-hashes]]); a
  `scope-topics:` key other than `version`.
  Dangling wikilinks are the GMD gate's (D1).
- **The `scope-topics` check unit** (local, `.claude/checks/scope-topics.md`, on `commit` and
  `merge`, `run: 'rmx rules builtin scope-topics'`) calls the builtin `scope-topics` in
  `checks.BUILTINS` (36.1's `code-areas` pattern).
  - **Path filter** (A3 (5)): it runs only when the commit's files hold the list, a unit file
    (`.claude/{triggers,checks}/*.md`, `src/refmatrix/templates/**/{triggers,checks}/*.md`), a
    file a `detector:` names (read from the list at the commit), or
    `src/refmatrix/instructions.py` (the bind dialect); otherwise it is skipped, said as a
    skip. Then it judges the whole list at the commit.
  - **Bound:** at most 0.5 s on this checkout, measured by GREEN at its base and pasted
    (`rmx` starts in 0.22 s, measured at `820082db`; the rest is one parse, about 40 fixture
    envelopes and one `ast` parse per detector file). Over 0.5 s GREEN reports it before the
    merge; nothing is cut to fit.
  - **Over the dispatcher's window** it is `not judged` (bug-640): no once marker, judged again
    at the next matching call, and `rmx rules check --head` judges HEAD. The lead's merge read
    runs it unbounded through `rmx rules check`.
  - A project with no list passes, with `registry-row`'s no-file skip; a commit that removes
    it fails. Message at most 1,000 B: the first 5 findings, `+N more`.
- **Loud:** a list that cannot be read is a finding naming the line; the recorder and the node
  derive refuse on it ([[#d4-recorder]], [[#d7-nodes]]): the derive links nothing and says so.

## D3. The `[[code:]]` target {#d3-code}

A second namespace beside 35.0's `commit:`, with the same version rule and the same bridge
shape (ADR 0009 S1, A2). {#d3-lead}

- **Form:** `[[code:<path>]]` (the file) or `[[code:<path>::<qualname>]]`, `<path>` relative to
  the repo root, no `#anchor`; `<qualname>` dotted Python identifiers or `<module>`
  (`[[code:<path>::<module>]]` equals `[[code:<path>]]`). `::` is allowed only on a `.py` path.
  Anywhere a `[[…]]` may stand: a `rel:` target under any verb (`scoped-to`, `implements`,
  `guarded-by`, ...), or a body mention.
- **Version.** Read as a code reference only in 0.2 docs. In a 0.1 doc either namespaced form
  (`commit:`, `code:`) is lint's error `needs-0.2` (35.0's rule for a view marker), not the
  `dangling-doc` warning it is today, so a doc that carries one and forgot its version fails
  loudly. It stays under L593 (every memory moves to 0.2), for the 0.1 docs that remain
  ([[#q2]]). This amends 35.0 D1's one exception (a view marker) with a second, and SPEC
  §2 states both, upstream first (A3 (1)). **Census at `820082db`** (the lint scope and the
  memory dir): 51 lines hold either form; 43 are inside code spans, 6 inside fences (ADR 0009
  S7's example, 35.0 D2's example, savestate git logs) and 2 in frontmatter `title:` values (this
  spec's and row wh's). Lint reads none of the 8 today (the full-scope lint names none of them),
  and none is read after this change either, so no doc changes meaning and G1 stays green.
- **Lint (toolkit, upstream first, 35.0 D6's order).**
  - `bad-code-ref` (error): an empty path, an absolute path or `..`, an anchor, `::` on a
    non-`.py` path, a qualname that is not dotted identifiers or `<module>`.
  - `dangling-code` (error): in a doc inside a git checkout, the path is absent, or (Python) no
    `def`/`class` has the qualname, at the edge's `at` attribute when it has one (`git cat-file
    --batch`, one process per repo per run, bounded 5 s as 35.0's batch-check), else in the
    working tree. The qualname is found with `ast` (stdlib, runs on 3.9).
  - `code-unchecked` (warning): git cannot run or the batch times out; or the edge's `at` is
    not a commit in the doc's repo (a clone's sha before its merge, a rebased-away commit),
    named with the sha and the fix (fetch, or re-record). Lint never judges such a ref against
    the working tree instead (A3 (2)); refmatrix's strict gate fails on the warning.
  - A doc outside any checkout (a memory file) is checked for form only; the summary counts
    `code refs not resolved here: <n>`. Its resolution is the recorder's at write time and the
    bridge's against its store's project ([[#d5-bridge]]).
- **`parse_gmd`** keeps the form in `rels` and `refs` as written, as 35.0 does for `commit:`;
  `check-gmd-parity.py` compares it per line.
- **SPEC §4** gains the form as the fifth reference form, upstream first (35.0 D6).

## D4. The recorder {#d4-recorder}

`rmx_scope`, a read verb of the store tier (as `rmx_areas`, ADR 0008 `#tier-field`) in
`verbs.VERBS`, with its CLI twin and its generated MCP tool. It reads the repo and the lists,
opens no store and calls no daemon. {#d4-lead}

| action | arguments | prints | CLI |
|---|---|---|---|
| `record` | `type`, `value`, `verb` (default `scoped-to`), `repo` | the whole `rel:` line | `rmx scope record <type> <value> [--verb V] [--repo P] [--json]` |
| `list` | `type` (optional) | the closed values, one per line with its source | `rmx scope list [<type>]` |
| `check` | `at` (optional) | D2's findings | `rmx scope check [--at <sha>]`: exit 1 on a finding, 2 on an unreadable list |

{#d4-table}

- **`repo`** defaults to the checkout holding the cwd (`git rev-parse --show-toplevel`), never
  the store's project: under `rmx-master` the store is the dev tree's while the writer stands in
  a clone. `at` is that checkout's `HEAD`, 12 hex (S3: the HEAD of the tree the writer stands
  in).
- **Per type** (the fp of [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-fp-table]]):

  | `<type> <value>` | line printed |
  |---|---|
  | `code <path>:<line>` (a site) | `rel: <verb> -> [[code:<path>::<qualname>]] {line=<n> at=<sha> literal="<L1>" addr="<L2>"}`; non-Python: `[[code:<path>]]`, `literal` only |
  | `code <path>::<qualname>` (a symbol) | `{at=<sha> literal="<the def line's L1>" addr="<qualname>"}` |
  | `code <path>` (a file) | `[[code:<path>]] {at=<sha>}` |
  | `area <id>` | `[[code-areas#<id>]] {at=<sha>}`; the id or an alias from 36.1's table (an alias is printed as its area) |
  | `process <doc>#<anchor>` | `[[<doc>#<anchor>]] {at=<sha> fp=<12 hex>}`: sha256 of the anchor's 35.0 D3 extent, whitespace runs collapsed to one space and the ends stripped |
  | `action <id>` | `[[scope-topics#<id>]] {at=<sha> fp=<12 hex of the matcher's text, collapsed>}` (a `unit:` action: the unit's bind text) |
  | `behavior <id>` | `{at=<sha> fp=<detector>@<12 hex of its definition, collapsed>}`, or `fp=none` |
  | `mechanism <family>` / `mechanism SA-<n>` | `[[scope-topics#<family>]]` / `[[self-audit#q-<...>]]`, `{at=<sha>}` |
  | `other "<label>"` | `[[scope-topics#other]] {at=<sha> label="<label>"}` |

  {#d4-types}
- **The code fp is row wh's engine**, moved, not copied: `git mv src/refmatrix/code_sites.py
  src/refmatrix/pool_sites.py`, a member of the `pool` family whose core `pool.py` this task
  creates (ADR 0006 `#family`, ADR 0009 `#consequences`); `scripts/bug-site.py` and the tidy
  change their one import. No second literal or address function exists after the move.
- **Attribute values** (35.0's grammar, `_ATTR_LIST_RE`: a quoted value cannot hold `"`, and
  values are separated by spaces, not commas): the recorder writes `"` as `%22` and `%` as
  `%25` inside a quoted value, and `pool_sites` decodes them; nothing else is encoded ([[#q3]]).
  35.0's grammar stays as built (A2). The recorder writes spaces between attributes; ADR 0009
  S7's example, which writes commas, is a doc fix the lead makes at the merge (A2).
- **`at` is an attribute** by ADR 0009 S3 (A6), the one exception to 35.0's A2 convention that a
  sha naming a commit is an edge target: `at` is the confirmation point of the edge, not a
  relation of the item.
- **Refusals** (exit 1, nothing on stdout, stderr naming the value and the fix): a type or value
  the list or the area table lacks (with up to 5 close ids); a symbol or site that does not
  resolve at `HEAD`; a blank line; a working copy that differs from `HEAD` at the line (row wh's
  rule); a process anchor the list does not admit. Exit 2: not a repo, an unreadable list, git
  failing or timing out.

## D5. The bridge {#d5-bridge}

{#d5-lead}

- **A code ref lands on two nodes.** The unit entity (kind `code`, name `<path>::<leaf>`, the
  name ingest gives a definition today, the leaf the qualname's last part) and the file entity
  (kind `code`, name `<path>`), the same verb and attributes on both (S1: the walk reaches the
  module). A file or `<module>` ref is one edge, on the file.
- **Ambiguous** (S1): the file at the edge's `at` (else the working tree) holds two or more
  defs whose leaf is the ref's leaf; the unit entity then conflates them, so the edge lands on
  the file only. Found by `ast`, one parse per distinct (path, `at`) per run.
- **Unresolved:** the path, or the qualname, is absent at `at` (else the working tree): no
  edge; counted, the ref printed.
- **Pending:** the path resolves but the store has no such entity yet: a pending ref on the
  entity's name, carrying its attributes (36.8's pending path). Every ingest path that writes a
  file's code entities resolves the pending refs on the names it wrote, through the one
  `resolve_pending_refs`; GREEN's census lists those paths (SA-3).
- **An `at` the repo lacks** (A3 (2)): the ref is resolved in the working tree instead (the
  symbol's presence now still makes a useful edge), the edge keeps its `at` as written, and the
  ref is counted `at missing`; its drift is 36.3's to report. If the working tree lacks it too,
  it is unresolved.
- **Counted** in every bridge report, never silent: `code refs: <n> linked, <a> ambiguous (file
  only), <p> pending, <u> unresolved, <m> at missing`.
- **The repo** for resolution is the store's project root, for repo docs and memory files
  alike. A store with no project (the hub's global store, A3 (6)) resolves no code ref: each is
  counted unresolved with the reason `no project`, and no edge is written. The recorder cannot
  know where a line will be pasted, so the bridge is where this is caught; global memories stay
  outside plan 36's pool (ADR 0009 S10 Q4 (a)).

## D6. The hashes the bridge keeps (S4) {#d6-hashes}

- **Every anchored node of a GMD doc** gets `section_fp` in its meta: the process fp of
  [[#d4-types]] over its extent. One extent implementation (35.0 D3's); no second copy: a test
  compares the bridge's value with the toolkit's `gmd section get` extent hashed the same way.
  It is derived from the file, so 35.0's rebuild check compares it like any meta key (L570).
- **An anchor 35.0 D3 cannot address** (A3 (3); its refusals, 35.0 B8: an anchor inside a fence,
  `__root__`, an auto `_hN` id, an anchor carried twice, and every anchor of a file that holds a
  CR or another `splitlines()` break, or is not UTF-8) gets no `section_fp`. The bridge counts
  them by reason (`section_fp absent: <n> (<reason> <k>, ...)`), and the recorder refuses
  `process` on one.
- **Unchanged docs on the live stores** (A3 (4)): the GMD pass skips a file whose sha1 matches
  its `gmd_content_hash`, so a doc nobody edits would never get `section_fp`, and 36.3 would
  compare against absent values. A one-time derive fills them. It is keyed in `derive_stamps`
  by the extent function's version, as 36.1's `in-area` re-derive is keyed by the table's sha.
  It runs at the first ingest after the deploy. For every GMD doc entity whose anchors lack
  `section_fp`, it reads the file, computes every anchor's value with the pass's own function
  (one function, two callers: the pass for changed docs, the derive for the backlog) and merges
  the meta key. It writes no link, runs in bounded batches through the daemon's ops, and is
  counted (`section_fp derive: <docs> docs, <anchors> anchors, <absent> absent`). It does not
  re-ingest every doc: bumping the content hash would rewrite every link for one meta key.
  **Scale:** the dev store's corpus holds about 25,200 anchors in 1,500 tracked GMD docs, and
  the memory dir 2,785 (counted at `820082db`). Each other store in the fleet gets its own run
  at its first ingest after the deploy.
- **Topic nodes** (D7) carry `type` and, for an action or behavior, `fp`: the same values the
  recorder prints, so 36.3's drift pass compares an edge's `fp` with its target's current one by
  a store read.
- **Anchors in `.claude/skills/`** (the `brief`, `bsd-pass`, `release-deploy` process seeds) are
  not in the corpus until 36.2 reads the unit homes (ADR 0009 `#amend-scope-list`): their edges
  pend and their `section_fp` is absent until then; the derive counts them
  (`process anchors not ingested: <n>`).

## D7. Nodes, through 36.1 D9's one writer {#d7-nodes}

- When the list's content sha differs from its `derive_stamps` entry, the derive calls 36.1
  D9's vocabulary writer with the doc id `scope-topics` and one node per `mechanism`, `action`
  and `behavior` value plus `other` (each `scope-topics#<id>`, meta `type`, `fp`), which also
  resolves the refs pending on them. A removed value loses its node; edges naming it dangle and
  36.2's lint names them. No second node writer.
- Process and SA values are their anchors' own nodes (D1); the writer makes none for them.
- **`edge_facets`:** `scoped-to: [label]` in `.gmd/config.yml`; `scoped-to` in `extra_verbs`
  if 36.1 or 36.8 has not declared it.

## D8. The MEMORY-RULES text (S7, L593), for the lead at the merge {#d8-memory-rules}

The lead applies this to `~/.claude/MEMORY-RULES.md` when this task merges, after 0.94.0 has
deployed 35.0's 0.2 toolkit and bridge and this task's deploy carries `rmx scope` (L589, L593:
never before the tools it names exist). It loads in every session, so it is short: about 700 B
net, measured with `wc -c` in the merge note. {#d8-lead}

- In `#frontmatter`, the template's `gmd: "0.1"` becomes `gmd: "0.2"`: every memory file
  (L593). The validation gate is unchanged.
- In `#edges`, the standard verbs gain `scoped-to`.
- A new section after `#edges`:

```markdown
## Typed scopes {#scopes}

Say where and when a memory applies with one `rel: scoped-to -> [[...]]` line per typed scope
under `#root`: an area, symbol or site (`code:`), a process step, a mechanism, an action, a
behavior, or an `other` label, from the closed list `rmx scope list` prints. Print each line
with `rmx scope record <type> <value>` and paste it whole (it carries `at` and the fingerprint);
never compose one. No typed scope: the memory is knowledge only until the curator scopes it.
At 0.2 a line in `word: text` shape right after a heading is an attribute, so never open a
memory's body that way.
```

{#d8-block}

`pool:` (`gist`, `form`) is 36.2's addition to the same file, and `question` never enters it
(S7, A5). Other projects' memory dirs follow the same template from the edit on, and their
existing files stay 0.1 until someone migrates them with [[#d9-migration]]'s tool. A dir may
hold both versions.

## D9. The migration of a memory dir to 0.2 (L593) {#d9-migration}

{#d9-lead}

- **One tool:** the toolkit's `migrate_memory.py`, which today inserts `gmd: "0.1"` into a
  memory file that lacks the key. It gains `--to 0.2`, and from this task on it inserts `"0.2"`
  for a file with no `gmd:` key. As an exact-mirrored toolkit file it lands upstream first, in
  35.0 D6's order ([[#q6]]). No second migration script exists.
- **What it changes:** only the `gmd:` line of a file whose frontmatter says `"0.1"` (or
  lacks the key). The other bytes, the mode and the mtime are kept (the memory walk ranks
  save-states by mtime, so a rewrite that reset it would change which save-state is newest),
  and each file is written atomically. `MEMORY.md`, files with no frontmatter, non-GMD files and files already
  at 0.2 are skipped and counted.
- **Refusal first** (35.0 risk 1; A3 (7)): before it bumps a file, it reads the file as 0.2
  with the toolkit's own 0.2 reader and lint.
  - It lists every attribute the bump would create as `<file>:<line>: #<anchor> would gain
    <key>=<value>`. A memory carries no node attributes (its fields are frontmatter), so every
    hit is prose misread.
  - It also lists every 0.2 lint finding the file does not have at 0.1 (`attr-block-run-on`
    among them).
  - It refuses that file (leaves it unchanged) until a writer fixes it, and bumps the others.
  - Exit 1 when any file is refused, 0 when all are bumped or skipped, 2 when it cannot run.
  - `--dry-run` lists and writes nothing. `--check` lists the attributes any 0.2 memory
    already carries, so a memory written at 0.2 later with a `word: text` lead is caught by the
    same code. Wiring `--check` into the memory lint hook is the lead's call at the merge (the
    hook is user-level).
- **Census at `820082db`** (this project's memory dir, 536 files besides `MEMORY.md`): 6 would
  be refused, all of them save-states. Their line after the `{#root}` H1 is the save-state's
  message (`auto: pre-compact checkpoint` in 5, `pre-restart: bug-398 merged ...` in 1). Each is
  fixed by rewriting that one line before the run. The census applied 35.0's attribute-line
  pattern to the first non-blank line after each anchored heading outside fences. It
  approximates the toolkit's reader, which is not built yet, so the run's `--dry-run` is the
  count of record.
- **The run, the lead's**, announced and backed up first (CLAUDE.md `#permissions`):
  1. A dated archive of the memory dir.
  2. `--dry-run`.
  3. Fix every refused file.
  4. The run, then `--check` (expecting nothing).
  5. The bridge (`rmx ingest-gmd --as-memory`) re-ingests every bumped file, since each
     content hash changes. That is 536 files through the daemon on the live store, so the deploy
     note names it.
  6. `rmx memory index --check` stays clean.
- **The store sees no change but the version:** the bump moves `gmd_version` in each memory's
  meta and nothing else. Its nodes, edges and attributes are the same.

## D10. Every rmx memory writer writes 0.2 (L593) {#d10-writers}

The census at `820082db`: every `src/` writer of GMD frontmatter (a grep for `gmd: "0.1"` in
`src/refmatrix`).
{#d10-lead}

| writer | what it writes | change |
|---|---|---|
| save-state, `handoff._ss_render` | `savestates/savestate_*.md` in the memory dir | writes `gmd: "0.2"`. Its message line moves out of the attribute shape: the census's 6 refusals are this line, and the PreCompact hook's `auto: pre-compact checkpoint` would make every automatic save-state one. GREEN chooses the form (a lead word with a capital, or bold) and names it |
| compile, `consolidate.render_gmd` | the subjects index (outside the memory dir by default; `--out` may put it there) | writes `gmd: "0.2"`; its body after each heading opens with a count (`N member(s).`), never `word: text` |
| `memory add` (`verbs.memory_add`, `_op_memory_add`) | store rows only, no file | none |
| organise | no `memory organise` command exists at `820082db` (named only in `ingest_gmd.py`'s docstring as 26.5's) | none here; the task that builds it writes 0.2, and the lead adds that clause to its POP row |
| the curator (36.3) | its write paths into memory files | none here; 36.3's spec takes "writes 0.2" as an AC, and the lead adds it to plan 36's 36.3 row at this spec's approval |
| `tools/gmd/migrate_memory.py` | memory frontmatter | D9 |
| not memory files: `composite._render_gmd` (hook text), `brief.render_gmd` and `memory_cmds._render_memory_gmd_spans` (stdout), `session_ingest.build_card` (cards under the store root's `sessions/`) | GMD text that is no memory-dir file | stay 0.1 ([[#q7]]): a session card's decision paragraphs are free text that 0.2 could read as attributes |

{#d10-table}

## Acceptance criteria {#acceptance}

Each names its test ([[#red]]). CLI cases use the dev `rmx` (`tests/devbin.py`) in throwaway git
repos under a short `mkdtemp()` root; bridge cases run `rmx ingest-gmd` on a sandbox daemon's
throwaway store; the real-list cases read this checkout read-only. {#acceptance-lead}

- **AC-1 The real list is clean:** `rmx scope check` on this checkout exits 0; every seed of the
  ADR's table is present. T1.
- **AC-2 Every list error is named with its line** and the recorder refuses on it. T2.
- **AC-3 The check unit fires** at a commit that breaks the list (a fixture that no longer
  fires, a removed detector, a removed list) and passes on a clean one, through the generated
  hook; it is skipped on a commit outside its path filter. T3.
- **AC-4 Lint reads `code:`** (form, path and qualname at `at` and in the working tree,
  `needs-0.2` in a 0.1 doc, form only outside a checkout) and parity holds. T4.
- **AC-5 The bridge lands a code ref** on the unit and the file under three verbs and as a
  mention; ambiguous on the file only; unresolved counted; an `at` the repo lacks resolved in
  the working tree and counted; pending resolved when the code is ingested; a store with no
  project counts `no project`; the count line printed. T5.
- **AC-6 The recorder prints every type** as [[#d4-types]] says; each printed line lints clean in
  a 0.2 doc and bridges with its attributes intact (36.8's `link_attrs`). T6.
- **AC-7 The recorder refuses** each case of D4. T7.
- **AC-8 One re-find:** `scripts/bug-site.py` and `rmx scope record code` give the same literal
  and address for the same site, and `code_sites` no longer imports. T8.
- **AC-9 The bridge keeps `section_fp` and topic `fp`,** equal to the recorder's values, changed
  by an edit, compared by the rebuild check; absent and counted on an anchor 35.0 D3 cannot
  address; filled on an unedited doc by the one-time derive. T9.
- **AC-10 Topic nodes** are written by 36.1's writer and resolve refs pending on them; the
  `scoped-to.label` facet cell holds an `other:` item. T10.
- **AC-11 Verb parity:** `rmx_scope` has its CLI twin and MCP tool. T11.
- **AC-12 The migration** refuses each file the 0.2 bump would misread, naming each attribute,
  and bumps the rest. It changes only the `gmd:` line and keeps each mtime. It is idempotent.
  The bumped dir bridges to the same graph. T12.
- **AC-13 Every memory writer writes 0.2:** a save-state with the real automatic message, and
  compile's index, each lint clean at 0.2 with no attribute read. T13.

## RED tests {#red}

`tests/test_typed_scopes.py` is the feature's one new file; the rest extend existing files.
Real inputs ([[spec-lessons#t-real-input]]): T1 reads this checkout's list; T6's quote case is
the real line `link_plan.append(("calls", to_func, (from_file, from_func)))`; T9 hashes a real
process anchor (`process-v2#testing`) copied into the fixture. E lines are at the base (master
with 36.1, 36.8, 35.0 and row wh merged). {#red-lead}

| # | test (file) | entry point | asserts | E at base |
|---|---|---|---|---|
| T1 | `test_the_real_topic_list_is_clean` (`tests/test_typed_scopes.py`, repo guard) | `rmx scope check` | exit 0; the seed ids all listed by `rmx scope list` | `No such command 'scope'` |
| T2 | `test_topic_list_errors_are_named` [unknown type; duplicate id; no `source:`; bad bind; fire fixture not firing; pass fixture firing; `unit:` unknown; detector unresolved; prose in `process`; unknown frontmatter key] (same) | `rmx scope check`; `rmx scope record action x` | exit 1 (2 unreadable) naming file, line, reason; the recorder exits 1 | `No such command 'scope'` |
| T3 | `test_the_scope_topics_check_fires` (`tests/test_instruction_checks.py`) | the generated commit hook (`rmx rules check`) | a breaking commit fails with the finding; a clean one passes; a removed list fails; a project with none passes; a commit touching none of D2's filter paths skips it; a detector file's edit that removes the detector fails | unknown builtin `scope-topics` |
| T4 | `test_code_targets_are_read_and_checked` [method; file; `<module>`; missing path; missing qualname; `at=` an older sha holding the def; `at=` a sha the repo lacks; `::` on `.md`; `..`; a 0.1 doc; a doc outside a checkout] (the file holding 35.0's A12) | `tools/gmd/lint.py --strict`; `check-gmd-parity.py` | the codes of D3; the missing `at` is `code-unchecked` naming the sha, never judged in the working tree; outside a checkout: no finding, the count line; parity exit 0 | `dangling-doc` for every case |
| T5 | `test_code_refs_land_on_the_unit_and_the_file` [under `scoped-to`, `implements`, `guarded-by`; a body mention; two `__init__` in one file; a path absent at `at`; an `at` the repo lacks, the symbol present now; a memory bridged before its code file is ingested; a memory bridged into a store with no project (RED names the hub's global-store route at its base)] (`tests/test_typed_scopes.py`) | `rmx ingest-gmd`, `rmx ingest` | the links on `<path>::<leaf>` and `<path>`; the ambiguous one on the file only; the missing-`at` one linked from the working tree, `at` kept as written, counted `at missing`; the pending one linked after the code ingest; the no-project one unresolved `no project`, no edge; the count line | no link; no count line |
| T6 | `test_the_recorder_prints_each_type` [each row of D4's table; `--verb implements`; the real quoted line] (same) | `rmx scope record` | each printed line equals the expected; it lints clean in a 0.2 doc; after `rmx ingest-gmd`, `link_attrs` holds its attributes, `literal` decoded equal to the line | `No such command 'scope'` |
| T7 | `test_the_recorder_refuses` [unknown value with close ids; unresolved symbol; unknown area; blank line; dirty line; unadmitted process anchor; outside a repo] (same) | `rmx scope record` | exit 1 / 2, stderr names it, stdout empty | `No such command 'scope'` |
| T8 | `test_one_refind_for_a_site` (`tests/test_bug_site.py`) | `bug-site.py`, `rmx scope record code` | equal literal and address; `import refmatrix.code_sites` fails | `No such command 'scope'` |
| T9 | `test_the_bridge_keeps_current_hashes` [a process anchor; an edit to its subsection; an action's matcher edit; an anchor inside a fence and one carried twice; a doc ingested before the change, then left unedited] (`tests/test_typed_scopes.py`) | `rmx ingest-gmd`; `rmx ingest`; `gmd section get`; `scripts/check-attr-rebuild.py` | `section_fp` equals the recorder's fp and the toolkit's extent hash; changes after the edit; topic `fp` changes after the matcher edit; the unaddressable anchors have none, counted by reason; the unedited doc gains it at the next ingest through the derive, which runs once (a second ingest says nothing to derive); rebuild parity exit 0 | meta has no `section_fp` |
| T10 | `test_topic_nodes_come_from_the_one_writer` [a memory scoped to `scope-topics#bash-background` bridged before the list's derive; an `other:` label] (same) | `rmx ingest`, `rmx query` | the node exists with `type`, `fp`; the pending edge resolved; `scoped-to.label:<text>` holds the item | no node |
| T11 | the `rmx_scope` row (`tests/test_verb_parity.py`) | the parity tables | twin and MCP tool present | missing verb |
| T12 | `test_a_memory_dir_migrates_to_0_2` [a copy of real memory files at the base: `savestates/savestate_67d35b176a68.md` (refused: `auto: pre-compact checkpoint`), a feedback memory, an impression ledger, a reference class map, `MEMORY.md`, a file with no frontmatter] (`tests/test_typed_scopes.py`) | `tools/gmd/migrate_memory.py --to 0.2` (`--dry-run`, the run, `--check`) | the dry run names the save-state's line and key and writes nothing; the run exits 1, bumps the rest byte-for-byte but the `gmd:` line with mtimes kept, and leaves the save-state; after the line is fixed a re-run exits 0; a third run changes nothing; `--check` lists nothing; skips counted; `rmx ingest-gmd --as-memory` of the 0.1 copy and of the bumped copy on two short-root stores give the same nodes, edges and attributes but `gmd_version` | `unrecognized arguments: --to` |
| T13 | `test_memory_writers_write_0_2` [`rmx save-state -m "auto: pre-compact checkpoint"` into a throwaway memory dir; `rmx memory compile --apply --out <file>` on a throwaway store] (`tests/test_save_state.py`, `tests/test_memory_compile.py`) | the CLI | each file says `gmd: "0.2"`; `gmd attr get` reads no attribute; lint clean at 0.2; the save-state's message still reaches its title and body | `gmd: "0.1"` |

{#red-table}

## Files {#files}

- `src/refmatrix/pool.py` (new core: the list reader and judge, the recorder, the code-ref
  resolver the bridge and lint's twin share in refmatrix) and `src/refmatrix/pool_sites.py`
  (moved from `code_sites.py`).
- `tools/gmd/lint.py`, `docs/gmd/SPEC.md` (upstream first, 35.0 D6), `src/refmatrix/ingest_gmd.py`
  (`parse_gmd`, the bridge's code refs, `section_fp`), the code-ingest paths that resolve pending
  refs (`src/refmatrix/ingest.py`), `scripts/check-gmd-parity.py`.
- `src/refmatrix/checks.py` (`scope-topics` builtin), `src/refmatrix/verbs.py` (`rmx_scope`),
  a CLI member under `cli/` (ADR 0006 `#names`, GREEN's choice, named).
- `.claude/scope-topics.md`, `.claude/checks/scope-topics.md` (new); `.gmd/config.yml`;
  `scripts/lint-gmd.sh` (scope); `scripts/bug-site.py`, `scripts/bug-registry-tidy.py` (import).
- `tools/gmd/migrate_memory.py` (upstream first, D9); `src/refmatrix/handoff.py`
  (`_ss_render`), `src/refmatrix/consolidate.py` (`render_gmd`) (D10).
- Tests: `tests/test_typed_scopes.py` (new), `tests/test_instruction_checks.py`,
  `tests/test_verb_parity.py`, `tests/test_bug_site.py`, the file holding 35.0's A12,
  `tests/test_save_state.py`, `tests/test_memory_compile.py`.
- Not in the branch, the lead's: `~/.claude/MEMORY-RULES.md` (D8); ADR 0009 S7's example,
  commas to spaces (A2); the migration run on this project's memory dir (D9).

{#files-body}

## Risks (self-audit) {#risks}

- **SA-1 real:** GREEN's summary pastes `rmx scope check` and `rmx scope list` on its base, one
  `rmx scope record` per type on real values of this checkout, and an ingest of a copy of this
  repo into a throwaway store with one memory per type, then `rmx query "scope-of:scope-topics#bash-background"`,
  and `migrate_memory.py --to 0.2 --dry-run` on a copy of this project's memory dir (its refused
  list against D9's census of 6).
- **SA-2 wiring:** every case goes through the CLI, the generated hook, the toolkit's CLI or
  `rmx ingest-gmd`.
- **SA-3 census:** the readers of `[[…]]` targets (lint, `parse_gmd`, the bridge,
  `check-rel-landing.py`, `check-gmd-parity.py`, `slice.py`) each handle `code:` or are named as
  not needing it; every code-ingest path resolves pending refs (D5); every caller of
  `code_sites` moves to `pool_sites`.
- **SA-4 bound:** lint and the bridge make one `git cat-file --batch` per repo per run and parse
  each (path, `at`) once; the check unit is timed under the dispatcher's budget; the recorder
  makes a handful of git calls, each 30 s, loud on timeout.
- **SA-5 busy vs down:** the recorder and the check call no daemon; the bridge's work runs in
  ingest's daemon ops, so a busy daemon delays it and loses nothing.
- **SA-6 the guard can fire:** T2, T3 and T4 plant each failure; T1 fails on the real list at
  the next bad entry.
- **SA-7 loud:** D2, D4's refusals, D5's count line, D6's not-ingested count.
- **SA-8 handoff:** writing items' scopes (36.2 backfill, 36.3 classify), drift comparison and the
  `gone?` sweep (36.3), the action match at tool calls and process detection (36.4), the brief's
  task side (36.5), skill anchors as nodes (36.2), a process topic's `signals` (36.4), and
  36.10's `# rel:` block and its `blocks` action on this verb ([[task-36.10-code-rel-block#d4-drift]]);
  the curator's and organise's 0.2 writes (D10: the lead adds each to its task's row at this
  spec's approval); the migration run itself (the lead's, D9). Nothing else.
- **SA-9 the number:** `section_fp` is compared with the toolkit's extent hash (T9), and the
  recorder's fp with the bridge's topic `fp` (T9, AC-9).
- **SA-10 power:** every RED E line is a missing command, builtin, code or link.
- **Unmeasured:** `ast` resolution of the qualname is exact for Python 3.14 syntax at HEAD; an
  older `at` holding syntax the running Python cannot parse is `unresolved`, counted. The seed
  matchers are unmeasured until 36.4's replay; their fixtures prove only that they can fire.
- **The live stores** gain `section_fp` through D6's derive at their first ingest after the
  deploy. That is one meta write per anchor, through the daemon, batched: about 28,000 on the
  dev store (25,200 corpus anchors and 2,785 in the memory dir), and each fleet store its own
  count. The deploy note names the derive and its count line. The lead announces it and backs up
  first (CLAUDE.md `#permissions`).
- **Spec lessons:** `g-level` (the plan's row, one spec); `m-contradicting-specs`: 35.0 D1 says
  memory files stay 0.1; L593 amends it for every memory (D8 to D10, [[#q2]]), and 35.0's build
  is unchanged;
  `i-stale-by-another-task`: 35.0 (lint, parse_gmd, bridge), 36.1 (D9 writer, checks), 36.8
  (bridge attributes, pending refs) and row wh (`code_sites`) are all in flight on the same
  files: GREEN starts after all four merge and re-reads each named function there;
  `t-real-input`: T1, T6, T9.

## Questions {#questions}

For the lead (L562), options and my pick; the spec is written on the picks. **Answered by the
lead (A2, 2026-12-08): Q1, Q3, Q4 and Q5 each (a). Q2 by the user (L593, A4): every memory
file moves to 0.2** (wider than pick (a)), folded as D8 to D10. **Q6 and Q7 (new with A4),
answered by the lead (A5): each (a).** {#questions-lead}

1. **Q1 The Family `other` and the type `other` share the anchor `#other`** {#q1}: (a) Family
   `other` takes no `mechanism:` scope (it names no mechanism; the column keeps it, L572);
   (b) every Family id gets a `family-` prefix; (c) the `other:` type's node is renamed
   (amending S1's example). **Pick (a).**
2. **Q2 (answered, L593: every memory file to 0.2) A memory with a `code:` scope, and 35.0 D1's "memory files stay 0.1"** (the sources
   disagree: ADR 0009 S7 puts `[[code:]]` in memories; 35.0 reads namespaced targets only in
   0.2) {#q2}: (a) such a memory declares 0.2, and a namespaced target in a 0.1 doc is
   `needs-0.2`; (b) namespaced targets are read in every version (changes G1 for refs that
   dangle today); (c) memories write the symbol as plain text. **Pick (a).**
3. **Q3 A `literal=` value holding `"`** (35.0's grammar has no escape; many code lines hold
   one) {#q3}: (a) `%22` and `%25` inside the value, decoded by `pool_sites`; (b) amend 35.0's
   grammar for `\"` (both parsers, parity, in RED now); (c) a hash instead of the text (loses
   the grep and `-S` the literal exists for). **Pick (a).**
4. **Q4 The topic list's gate** {#q4}: (a) a builtin and local check unit on every commit, as
   36.1's `code-areas`; (b) the GMD gate only (wikilinks), the rest at the recorder's run.
   **Pick (a):** a matcher fixture that stops firing must fail somewhere that runs.
5. **Q5 `section_fp` on every anchored node or only on admitted process anchors** {#q5}:
   (a) every one (no coupling of the bridge to the list; a few tens of bytes per anchor);
   (b) only admitted ones (the bridge reads the list). **Pick (a).**
6. **Q6 The migration tool** {#q6}: (a) the toolkit's `migrate_memory.py` gains `--to 0.2`
   and the refusal, upstream first; (b) a new refmatrix script beside it (two tools that write
   one key). **Pick (a):** one path, and the toolkit already owns memory frontmatter.
7. **Q7 GMD renderers that write no memory-dir file** (hook text, stdout renders, session
   cards) {#q7}: (a) stay 0.1; (b) move to 0.2 with the writers. **Pick (a):** L593 names
   memory files. A session card's free-text decisions would meet risk 1, and a card is neither
   curated nor under MEMORY-RULES.
