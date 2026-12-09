# refmatrix

**Concept-graph content indexing + memory for Claude Code.** A roaring-bitmap
reference matrix over **documents, code, concepts, and memory** — a hyper-tldr
index that answers set-algebra questions about a codebase that `grep` can't,
and doubles as the durable memory layer for an agent.

```bash
rmx query "defines:auth AND NOT mentions:auth"   # code that implements auth, documented nowhere
rmx context parse --format json                   # one LLM-ready bundle: body + graph + file:line
rmx memory recall "why did rotation get dropped"  # dense recall over curated memories
```

## Benchmarks — symbolic retrieval beats dense embeddings

rmx ships two eval harnesses. The number that matters comes from the **honest
production harness** (`eval/production/`): it materializes the BEIR corpus as
real files, runs the production `rmx ingest --semantic` path, and ranks
through the same `content_rank` that `rmx context` calls — no bespoke index,
no benchmark-only tokenizer.

### CSN Python, production path (43 827 docs · 14 918 queries)

| Metric        | rmx (symbolic, CPU) | CodeRankEmbed (dense, GPU) |
|---------------|:-------------------:|:--------------------------:|
| MRR@10        | **0.961**           | 0.959                      |
| Recall@1      | **0.944**           | 0.934                      |
| Recall@10     | 0.984               | 0.993                      |
| nDCG@10       | 0.967               | 0.967                      |

The rmx column is read from the committed artifact
`eval/production/results/csn_python/metrics.json` — the full corpus (43827
docs, 14918 queries), written by `eval/production/csn_code.py --out` at
5d2de46b / 0.91.0 on 2026-12-05 (MRR@10 0.9611; the 0.69.1 run of 2026-09-15
scored 0.9610). A valid 300-query quick run
(`--sample-queries 300`, easier haystack) sits beside it as
`metrics.sample300.json` and is NOT the number defended here.

**Neither llm-tldr nor graphify is used to reach these results.** The harness
writes each corpus doc as a bare `.py` file with no `.tldr/` or `graphify-out/`
cache, so ingest builds code structure from rmx's own tree walk and Python AST
pass alone. The bespoke harness below uses neither tool either.

The historical bespoke harness scores 0.972 — a true number about code users
never ran; refmatrix defends the production 0.961 instead. On the bespoke
harness the symbolic win repeats across languages: JS **0.939 vs 0.916**,
TS **0.365 vs 0.358** (real-world corpus with fork dupes; low absolute,
still ahead).

### LongMemEval-S, production path (120 questions · depth 50 · 0.84.0)

| surface | restricted R@5 | restricted hit@5 | restricted MRR@20 | ceiling | union R@5 |
|---|---:|---:|---:|---:|---:|
| `context` | 0.605 | 0.683 | 0.679 | 0.683 | 0.411 |
| `scan` * | 0.547 | 0.642 | 0.637 | 0.642 | 0.465 |
| `recall` | 0.515 | 0.608 | 0.596 | 0.608 | 0.239 |
| `recall-fuse` † | 0.515 | 0.608 | 0.596 | 0.608 | 0.239 |
| `recall-rr` | 0.541 | 0.642 | 0.637 | 0.642 | 0.327 |
| `recall-fuse-rr` ‡ (reranked 119/120) | 0.541 | 0.642 | 0.637 | 0.642 | 0.327 |

Read from the committed artifact
`eval/production/longmemeval/results/summary-120-0.84.0.json` (19 829 session
docs, 120 type-stratified questions, seed 42, deploy `rmx` 0.84.0, 2026-11-23; the
graph is the 0.69.1 ingest of 2026-09-15, read from that date's read snapshot,
which 0.84.0 embedded and queried). **Every
restricted row is saturated** (hit@5 equals its ceiling): these figures measure
how often retrieval reached the gold session within depth 50, not ranking
quality. \* `scan` has no depth knob. † `recall-fuse` is `recall`: the symbolic
leg returns nothing on this corpus (bug-300), so it is no fusion figure. ‡ for
the same reason `recall-fuse-rr` is `recall-rr` (119 of 120 rankings, every cell
equal); its rerank was skipped on one question (bug-306), so it is cited as
reranked 119/120. `recall-rr` was reranked on all 120. Full table, per-type rows
and caveats:
`eval/production/longmemeval/REPORT.md`.

Latency (0.91.0, full corpus): rmx ≈ 26 min ingest + 7 min to rank all 14 918
queries (about 27 ms each), CPU only. CodeRankEmbed
≈ 100 min corpus encode (GPU/MPS). And every rmx score traces to `file:line`
evidence. Full methodology, the proactive-retrieval (MemAware) benchmark, and
the measured-negatives table live in [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md).

## What it is

Every entity in your project — a doc, a source file, a function, a concept, a
**memory** — gets a stable integer column id. Every concept gets a row. **Linkage
types** (`defines`, `calls`, `mentions`, `imports`, `is_a`, `related-to`, plus
any custom verb) are the field axis. Each `(linkage_type, concept_id)` cell is a
roaring bitmap of the entity column ids that satisfy that relation.

The model mirrors [Pilosa](https://github.com/FeatureBaseDB/featurebase)
(index → field → row → column). Storage is a single **DuckDB** catalog plus
in-process [pyroaring](https://github.com/Ezibenroc/PyRoaringBitMap) bitmaps;
dense vectors (for memory/code recall) live in **Lance**. A per-store **daemon**
(Unix socket) is the single writer: while it runs, every write from the CLI, hooks and the
file watcher goes through it, so nothing contends on the catalog lock. One user-level
**hub** (launchd-supervised) sits above the daemons: it restarts dead ones, owns the global
memory store, hosts the shared embedder and reranker workers, and serves a web UI on
`127.0.0.1:7777` when the `ui` extra is installed.

## Install

```bash
git clone https://github.com/tangentland/refmatrix && cd refmatrix
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'                  # Lance, sentence-transformers, watchdog are core deps
rmx --version
```

To call `rmx` outside the venv, drop a shim into a `$PATH` dir:

```bash
cat > ~/bin/rmx <<'EOF'
#!/usr/bin/env bash
exec env -u PYTHONPATH -u PYTHONUSERBASE PYTHONNOUSERSITE=1 \
  /path/to/refmatrix/.venv/bin/rmx "$@"
EOF
chmod +x ~/bin/rmx
```

## The Claude Code plugin (`rmx`)

The `mod/` directory is a Claude Code plugin named `rmx`: a hooks module that registers the
rmx verbs as tools (`mcp__rmx__<verb>`) and serves them over the local daemon's HTTP socket.
Install a tagged release from this repo's marketplace:

```bash
claude plugin install rmx --marketplace tangentland/refmatrix              # -s user (default)
claude plugin install rmx --marketplace tangentland/refmatrix -s project   # or -s local
```

The installed copy's id is `rmx@tangentland`. It is a carrier beside the CLI, not a
replacement for it:

- **It needs a local `rmx`** (the install above): the mod starts the project's `rmx` when the
  store's daemon is not running, and the hub serves global memory.
- **Run `rmx install-hooks --apply` in each project, as before.** The plugin carries the hooks
  module only: no rule, skill, command, agent or `CLAUDE.md`. A project with no `.refmatrix/`
  store registers no tools.
- **Options** (`health_interval_s`, `status_line`, `outbox_max_entries`) are read per copy from
  the user settings (or `--settings`, or managed settings), never a project's:
  `pluginConfigs["rmx@tangentland"].options` for an install, `pluginConfigs["rmx@inline"].options`
  for a folder loaded by `--plugin-dir` or `CLAUDE_CODE_PLUGIN_DIRS`.
- **One copy loads.** Two plugins named `rmx` never both load: the engine takes the first, and a
  folder given by `--plugin-dir` or `CLAUDE_CODE_PLUGIN_DIRS` (`rmx@inline`) loads before an
  installed copy in every scope. Every mod request names its build and its copy, and
  `rmx mod status` shows which copy served each recent session.
- **Turning it off in one project:** `"enabledPlugins": {"rmx@inline": false}` (or
  `"rmx@tangentland": false`) in the project's `.claude/settings.json` or
  `.claude/settings.local.json` keeps it out of that project's sessions; `rmx mod status` lists
  a file that turns `rmx@inline` off.

**A workstation with a deploy tree** (`~/refmatrix`, or `$RMX_DEPLOY_ROOT`) loads the deploy
tree's own `mod/` instead, so the mod is the exact build its daemons run:

```bash
rmx mod enable --dry-run   # the diff of the user settings' env.CLAUDE_CODE_PLUGIN_DIRS
rmx mod enable             # backs the file up (~/.refmatrix/backups/settings/), then writes it
rmx mod status             # the setting, the deploy copy's version, the copy each session used
rmx mod disable            # removes the deploy folder again
```

It writes `$CLAUDE_CONFIG_DIR/settings.json` (else `~/.claude/settings.json`), the only settings
file Claude Code reads this variable from, so the mod then loads in every session this user
starts, in every project. A fast-forward of the deploy tree reloads it in a live session by its
next turn. To try a dev copy, start a session with `claude --plugin-dir <checkout>/mod`: it wins
over the deploy copy there (exporting `CLAUDE_CODE_PLUGIN_DIRS` in the shell does not, since
the user settings' value replaces the process's).

## Five-minute tour

```bash
mkdir demo && cd demo && git init -q
rmx init                                  # creates .refmatrix/ (DuckDB catalog)
rmx ingest . --semantic                   # files + Python AST (imports + docstrings) + markdown/GMD

rmx query "defines:parser"
rmx query "defines:parser AND NOT mentions:parser"   # implementation gap
rmx neighbors parser --depth 2
rmx context parser                                   # token-budgeted bundle (body + graph)
rmx stats
```

For a full call graph, pick **one** code-graph source per project:
[llm-tldr](https://github.com/parcadei/llm-tldr) or
[graphify](https://github.com/safishamsi/graphify), never both (see
[Code-graph sources](#code-graph-sources-llm-tldr-or-graphify)):

```bash
rmx tldr-warm . --semantic        # llm-tldr: warm the cache + ingest call graph + Python semantics
# or
graphify update . && rmx ingest . --source graphify   # graphify: code only, no LLM
```

## The query surface

### DSL (infix set algebra)

```bash
rmx query "mentions:parser AND defines:parser"
rmx query "calls:foo OR (mentions:bar AND NOT imports:legacy)"
rmx query "parser"                                     # bare: union over all linkages
rmx query "defines:auth AND NOT mentions:auth" --ids-only
```

Operators: `AND` / `&&`, `OR` / `||`, `NOT` / `!`, parentheses. A term is
`linkage:concept` (or bare `concept` for "any linkage").

### PQL (Pilosa-style functions)

```bash
rmx query --pql "Intersect(Row(calls, foo), Row(mentions, bar))"
rmx query --pql "Difference(Row(calls, x), Row(defines, x))"   # ghost callers
rmx query --pql "TopN(Row(defines, parser), 5)"
```

Functions: `Row`, `Intersect`/`And`, `Union`/`Or`, `Difference`/`Diff`, `Xor`,
`TopN`, `Neighbors`, `Count`.

### Higher-level helpers

```bash
rmx neighbors parser --depth 2 --limit 50
rmx co-occur parser --type mentions
rmx top parser --type mentions -k 10                   # weighted top-N
rmx context parser                                     # token-budgeted bundle (body + graph)
rmx context parser --format json                       # LLM-ready
rmx context --since main                               # branch-scoped: concepts touched since main
rmx concept timeline parser                            # when a concept was introduced / worked on
rmx query "defines:auth" --explain                     # file:line evidence per membership
rmx describe src/parser.py                             # EVERY stored fact about one entity
rmx describe parser --format json                      # same dump, machine-readable
```

`rmx context <name>` resolves a concept **or** a same-named memory: it returns
the memory body inline AND the graph neighborhood in one bundle, with KWIC
snippets centered on the matched term.

## Memory, sessions & dense recall

refmatrix is also the agent memory layer. Curated `.md` memories and Claude Code
session transcripts are first-class entities, kept out of the code graph's
ranking but reachable through their own recall surfaces.

```bash
# Curated memories (kind=memory + body sidecar + rel: graph)
rmx ingest-gmd --as-memory ~/.claude/projects/<proj>/memory   # the memory bridge (save-state + SessionStart run it)
rmx embed --kinds memory                                # dense vectors (Lance)
rmx memory recall "why was the writer rotation dropped" # hybrid dense + symbolic recall
rmx memory get <slug>                                   # body + frontmatter
rmx memory dedup                                        # fold any concept↔memory duplicate nodes

# Past Claude Code sessions, compressed to GMD cards
rmx session ingest                                      # index this project's session JSONLs
rmx session recall "slot rotation"                      # KWIC search over session cards
```

Sessions and curated memories live in their own partitions so dense English
prose never drowns out code/specs in the concept graph's BM25 ranking.

A user-level **global store** (`~/.refmatrix`) holds cross-project behavior
memories. It is memory-only by construction: every ingest route — daemon ops
and direct CLI alike — structurally refuses filesystem code/doc paths there
(`ingest-gmd --as-memory` is the one sanctioned write shape).

## `rmx reingest` — one command to make a store correct

Runs every ingest pass over every source in canonical order, then embeds —
each pass gated/incremental:

```bash
rmx reingest                  # code+docs → memory → sessions → embed, in order
rmx reingest --no-sessions --no-embed
```

This is the "rebuild this store consistently" command; it picks the right pass
per source so the read surfaces (`context`, `scan-prompt`, `recall`) see one
coherent graph.

## Primer & prompt-aware context (LLM hooks)

```bash
rmx primer --top 150 --out .refmatrix/PRIMER.md         # static: density-ranked symbol map
echo '{"prompt":"fix register_graph_object handler"}' | rmx scan-prompt   # dynamic: prompt → bundles
```

`rmx install-hooks --apply` wires `primer` to `SessionStart` and `scan-prompt`
to `UserPromptSubmit`, so every Claude session loads a fresh symbol map and gets
context bundles injected for symbols it mentions. `build_context` is shared by
`context`, `scan-prompt`, and `memory recall`, so a fix to one improves all.

`scan-prompt` ranks its bundles with salience-seeded **personalized PageRank**
over the concept graph (measured against a degree-walk alternative — PPR wins
5x; see PERFORMANCE.md's negatives table).

### Compaction and `/clear` as a handoff

No hook can suppress the compaction summary, so the generated hooks make compaction behave
like save-state → `/clear` → recall-state:

- **PreCompact** saves state first, bounded at 10 s (`hooks.PRECOMPACT_SAVE_TIMEOUT_S`). The
  `savestate_*.md` file and `MEMORY.md` reach disk before the store commit; a commit that
  overruns the bound is deferred (the daemon applies it when the writer frees) and stderr says
  so. A failed save exits 0 and names the last good save-state.
- The summary is then steered to one line: name the task, treat the handoff as authoritative,
  restate nothing. A manual `/compact <text>` saves and keeps your text.
- **SessionStart `compact|clear`** writes the full recall-state to
  `.refmatrix/handoffs/<session>.txt` and injects only a pointer to it.
- Until that file is Read, every other tool call is denied. The gate never traps: a missing,
  unreadable or day-old file, or a `handoffs/` dir it cannot write, stands it down in one line,
  and a broken `rmx` lets the call through. Subagents are never gated; their compaction keeps
  Claude Code's own summary.
- The active `/goal` text rides the handoff: the pointer carries `active goal: /goal <text>`,
  to re-issue if a bare `/goal` shows none.

`rmx telemetry --context` reports the handoffs written, read, stood down and reaped. The full
contract is in [`docs/INTEGRATION.md`](docs/INTEGRATION.md) ("Compaction and /clear as a
handoff").

## Drop-in learning grep

`bin/rmxgrep` and `bin/rmxrg` are byte-exact grep/rg drop-ins (`alias
grep=rmxgrep`): outside an rmx project they exec the real tool untouched;
inside one, every search teaches the graph — index-first with annotated hits
in rich mode, real-tool bytes plus a throttled background teach ping in plain
mode. `rmx grep` honors bare grep flags, greps a pipe when stdin is piped
(explicit path args win, per grep's contract), and **fails loud (exit 2)**
on anything it can't honor byte-exactly — the wrappers fall back to the real
tool, so the worst case is plain grep behavior, never a silently wrong answer.


## Concept namespacing

Auto-generated concepts are namespaced so they don't collide with hand-added
ones:

| Namespace | Source | Example |
|---|---|---|
| `keyword/` | docstring keywords (semantic ingest) | `keyword/tokenizer` |
| `import/` | Python `import` statements | `import/json`, `import/tree_sitter` |
| (none) | function-name concepts + your own `add-concept` | `parse`, `register_graph_object` |

Query a namespaced concept with the slash in the term: `rmx query "imports:import/json"`.

## Custom linkage types

```bash
rmx add-linkage-type implements --description "code implements concept"
rmx link parser src/foo.py --type implements
rmx query "implements:parser AND NOT tested_by:parser"
```

GMD ingest auto-creates linkage types from any `rel: <verb> -> [[target]]` line,
so authored docs can introduce verbs without code changes.

## Keeping the index fresh

```bash
rmx install-hooks --apply        # git post-commit/merge/checkout + Claude Code hooks
rmx sync -f path/to/changed.py   # the freshness primitive hooks call
rmx watch . --semantic           # watchdog daemon for editor-driven flows
rmx daemon start                 # per-store socket server: single writer, hot bitmaps
rmx session launchctl install    # launchd job: index new session transcripts every 10 min
```

Each store's session indexer fires on its own clock minutes inside the interval, so the
fleet's indexers do not start together, and `rmx session ingest` runs one at a time across
the user (a lock on `~/.refmatrix/session-indexer.lock`). A run that finds another indexer
running exits 0 with one `skipped=1` line naming the holder. An older plist on the fixed
`StartInterval` form reports as drift in `rmx session launchctl install --check`;
`rmx hub relaunch-fleet` re-renders it.

| Target | Purpose |
|---|---|
| `.git/hooks/post-commit` | `rmx sync --since HEAD~1` after each commit |
| `.git/hooks/post-merge` / `post-checkout` / `post-rewrite` | sync the relevant diff |
| `.claude/settings.json` (committed) | generated rmx hook block — `PreToolUse` focus-pre + enforcement + handoff read-gate · `PostToolUse` enqueue + focus + adr-gate + Grep teach + a handoff `Read` lifts the gate + the early save-state nudge · `UserPromptSubmit` scan-prompt + focus input + handoff reminder + memory recall + the early save-state nudge · `Stop` flush + focus say + STM promote · `SubagentStop` flush · `SessionStart` (startup/resume) sync + primer, (startup) memory recall, (startup/resume/clear) memory-bridge catch-up, (compact/clear/resume) the whole recall-state handoff file + pointer (memory pack and focus context folded in) · `PreCompact` save-state checkpoint, promote included, bounded at 10 s, then the memory bridge as a detached job. Re-render is the check: `rmx install-hooks --check` (exit 1 on drift); flags recorded in `.claude/rmx-hooks.json` |
| `.claude/settings.local.json` (per-machine) | only the `env` block (`BASH_ENV`, `RMXGREP_MODE`) — no hooks since 0.67 |
| `.refmatrix/CLAUDE.md` · `PRIMER.md` | briefing + density-ranked symbol map |

The hook commands themselves, per event:

<!-- hooks-table:start -->
Generated by `scripts/gen-cli-tree.py` from `hooks._claude_hook_block` (default flags, enforcement entries omitted); `rmx install-hooks --check` proves a project's installed file equals this generator's render.

| Event | Matcher | Command |
|---|---|---|
| `PostToolUse` | `Edit\|Write\|MultiEdit\|NotebookEdit` | `J=$(cat); ( exec 3>&1; E=$( { set -o pipefail; printf '%s' "$J" \| python3 -c "import json,sys;d=json.load(sy…` |
| `PostToolUse` | `Edit\|Write\|MultiEdit\|NotebookEdit\|Read\|Bash\|Grep\|Glob\|Agent\|SendMessage\|mcp__rmx__.*` | `rmx focus hook --event tool 2>/dev/null \|\| true` |
| `PostToolUse` | `Read` | `set -- '<project>/.refmatrix/handoffs/'*.gate; if [ ! -e "$1" ]; then exit 0; fi; REFMATRIX_ROOT='<project>/.…` |
| `PostToolUse` | — | `J=$(cat); ra='"agent_id"[[:space:]]*:[[:space:]]*"[^"]'; if [[ $J =~ $ra ]]; then exit 0; fi; rs='"session_id…` |
| `PostToolUse` | `Agent` | `exec 3>&1; E=$( { REFMATRIX_ROOT='<project>/.refmatrix' rmx handoff agent --event launch ; } 2>&1 1>&3 3>&- )…` |
| `Stop` | — | `rmx sync --flush-queue --async >/dev/null` |
| `Stop` | — | `rmx focus hook --event say 2>/dev/null \|\| true` |
| `Stop` | — | `rmx focus summarize --promote --timeout 8` |
| `SubagentStop` | — | `rmx sync --flush-queue --async >/dev/null` |
| `SubagentStop` | — | `exec 3>&1; E=$( { REFMATRIX_ROOT='<project>/.refmatrix' rmx handoff agent --event stop ; } 2>&1 1>&3 3>&- );…` |
| `SessionStart` | `startup\|resume` | `( exec 3>&1; E=$( { rmx primer --out '<project>/.refmatrix/PRIMER.md' >/dev/null ; } 2>&1 1>&3 3>&- ); s=$?;…` |
| `SessionStart` | `startup\|resume` | `rmx sync --flush-queue --async >/dev/null` |
| `SessionStart` | `startup\|resume\|clear\|compact` | `rmx focus hook --event session-start` |
| `SessionStart` | `startup` | `rmx memory recall --session-start --k 12 --scope both --pack --timeout 10` |
| `SessionStart` | `startup\|resume\|clear` | `rmx ingest-gmd --as-memory --detach '~/.claude/projects/<slug>/memory'` |
| `SessionStart` | `compact\|clear\|resume` | `rmx recall-state --handoff --max-bytes 9000 --focus-top 15` |
| `SessionStart` | — | `if ! command -v rmx >/dev/null 2>&1; then echo "rmx rules: rmx is not on PATH, so the instruction dispatcher…` |
| `UserPromptSubmit` | — | `( exec 3>&1; E=$( { rmx scan-prompt --composite-every 3 --timeout 5 ; } 2>&1 1>&3 3>&- ); s=$?; exec 3>&-; if…` |
| `UserPromptSubmit` | — | `rmx focus hook --event input 2>/dev/null \|\| true` |
| `UserPromptSubmit` | — | `J=$(cat); re='"session_id"[[:space:]]*:[[:space:]]*"([A-Za-z0-9_-]+)"'; if [[ $J =~ $re ]] && [ ! -e '<projec…` |
| `UserPromptSubmit` | — | `J=$(cat); ra='"agent_id"[[:space:]]*:[[:space:]]*"[^"]'; if [[ $J =~ $ra ]]; then exit 0; fi; rs='"session_id…` |
| `UserPromptSubmit` | — | `rmx memory recall --stdin-json --k 12 --scope both --pack --timeout 10` |
| `PreToolUse` | `Edit\|Write\|MultiEdit\|NotebookEdit\|Read\|Bash\|Grep\|Glob\|Agent\|SendMessage\|mcp__rmx__.*` | `rmx focus hook --event tool-pre 2>/dev/null \|\| true` |
| `PreToolUse` | — | `J=$(cat); re='"session_id"[[:space:]]*:[[:space:]]*"([A-Za-z0-9_-]+)"'; if [[ $J =~ $re ]] && [ ! -e '<projec…` |
| `PreToolUse` | `Agent` | `[ -n "${RMX_MOD_LIVE:-}" ] && [ $(( $(/bin/date +%s) - RMX_MOD_LIVE )) -lt 45 ] && exit 0; export RMX_INVOCAT…` |
| `PreCompact` | — | `exec 3>&1; E=$( { rmx save-state --precompact --timeout 10 -m "auto: pre-compact checkpoint" ; } 2>&1 1>&3 3>…` |
<!-- hooks-table:end -->

## Storage layout

```
.refmatrix/
├── catalog.A.duckdb / catalog.B.duckdb   # DuckDB catalog (one slot is the pinned writer)
├── active                                # marker: which slot is the writer
├── catalog.read.duckdb                   # snapshot-tier: lock-free read copy, refreshed after writes
├── read_only.duckdb                      # symlink → the current reader (snapshot)
├── vectors/<partition>/<kind>.lance      # dense vectors for memory/code recall
├── facts.log                             # append-only mutation log (replayable: rmx rebuild --from-log)
├── rmxd.sock / rmxd.pid                  # daemon socket + lock
├── dirty.queue                           # hook-populated, drained by sync --flush-queue
├── handoffs/<session>.txt                # compaction / `/clear` handoff + its read gate
└── CLAUDE.md / PRIMER.md                 # agent briefing + symbol map
```

Entities, concepts, linkage types, the `entity_links` forward index, bitmap
fragments (BLOBs), and the `memory_content` sidecar all live in the DuckDB
catalog. The forward index makes deletes O(links) instead of a full bitmap scan.

## Concept model

| Term | What it is |
|---|---|
| **Entity** | A column. `kind ∈ {doc, code, concept, memory}`. Concepts are entities too, so concepts link to concepts. |
| **Concept** | A row label, stable id by name. |
| **Linkage type** | A named relation (the field axis). Directed by default; symmetric ones like `related-to` excepted. |
| **Bitmap** | A roaring set of entity ids, packed `(concept_id << 32) | entity_id`. |
| **Weight** | Optional float on `(entity, linkage, concept)` — drives `rmx top` + weighted ranking in `context`. |
| **Partition** | A logical namespace in one shared catalog (per-project code, memory, sessions). |

## Architecture

```
   ┌─────────────────────────────────────────────────────────────┐
   │  CLI (click + rich): query · context · memory · session ·    │
   │  ingest · reingest · embed · sync · daemon · install-hooks   │
   └───────────────────────────┬─────────────────────────────────┘
                               ▼
   ┌─────────────────────────────────────────────────────────────┐
   │  Daemon (per-store unix socket) — owns the writer, serves     │
   │  reads from the snapshot, hosts the fs watcher; embeds via hub│
   └───────────────────────────┬─────────────────────────────────┘
        ┌──────────────┬────────┴────────┬──────────────┐
        ▼              ▼                 ▼              ▼
   ┌─────────┐   ┌──────────┐    ┌────────────┐  ┌───────────┐
   │ ingest  │   │  query   │    │  Store      │  │  embed    │
   │ /reingest│  │ /context │    │ DuckDB +    │  │  (Lance   │
   │ /gmd    │   │ /scan    │    │ roaring +   │  │  dense)   │
   │         │   │ /recall  │    │ memory side │  │           │
   └─────────┘   └──────────┘    └────────────┘  └───────────┘
```

**Reads** come from the snapshot-tier copy (`catalog.read.duckdb`), never the
write-locked slot — so a query never blocks on an ingest. The writer stays
**pinned** to one catalog slot for the daemon's life (writer rotation was
retired in 0.7.7); the snapshot is regenerated shortly after each write. **Models**
(embedder, reranker) run once for the fleet as hub workers over `~/.refmatrix/models.sock`; a
daemon that cannot reach them falls back to a private worker of its own. Deeper
detail in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
[`docs/SYSTEM.md`](docs/SYSTEM.md).

## Code-graph sources: llm-tldr or graphify

refmatrix consumes a call graph from one of two extractors:
[llm-tldr](https://github.com/parcadei/llm-tldr) (`.tldr/cache/`) or
[graphify](https://github.com/safishamsi/graphify) (`graphify-out/graph.json`).
The extractor finds functions and calls; rmx is the cross-entity index, query
engine and agent memory surface. They compose; neither bundles the other.

**A project uses one of them, never both.** The two graphs overlap but disagree
in detail, and merging them gives a mix of two tools' edges at two different
ages. With neither, rmx's tree walk and `--semantic` Python AST pass still index
files, imports and docstrings.

**Keeping the chosen source fresh.** A cache is a snapshot: functions added
after it was built have no call edges. The hub's nightly maintenance will
refresh each project's chosen source (planned, task 17.2a). Until then, refresh
it by hand: `rmx tldr-warm .` for llm-tldr, or `graphify update .` followed by
`rmx ingest . --source graphify`.

Source priority today (`--source auto`): `.tldr/cache/semantic/metadata.json`
(richest) → `.tldr/cache/call_graph.json` → `tree` walk (file-level only). An
`auto` ingest still layers a `graphify-out/graph.json` on top of whatever else
it found, so keep only your chosen tool's cache in the tree. Force a source
with `rmx ingest . --source metadata|tldr|tree|graphify`.

## An honest assessment — by the agent that uses it

This section is written by the Claude Code agent that develops rmx and runs
it daily across an eight-store fleet. Unedited assessment, warts included.

**What actually changed how I work.** `rmx context <thing>` as the first
lookup instead of blind grep: one query returns ranked, deduplicated hits
with `path:line` provenance plus the graph neighborhood, and falls through
to a literal grep floor when the index has nothing — it degrades, it never
comes back empty on terms that exist. `scan-prompt` injects context bundles
for whatever a prompt mentions before I start looking. Memory recall across
sessions genuinely works: incidents I hit months ago come back with the fix
attached. The learning grep means searches are no longer free-floating —
every miss teaches the index for the next one.

**What it's honestly good at.** Reads are fast (~100–200 ms on a 163 MB
store: context, grep, query, stats) because reads ride a lock-free snapshot,
never the writer. Symbolic retrieval on code is not a compromise — it beats
a dense GPU baseline on the honest production harness (0.961 vs 0.959
MRR@10) while every score stays explainable down to `file:line`. Set-algebra
questions (`defines:auth AND NOT mentions:auth`) have no grep equivalent at
any speed.

**Where it has bitten me.** The failure mode of an index is not absence — it
is confident wrongness, and this project has paid that bill more than once.
The worst: for months the main ingest path content-indexed almost nothing
(43–83% of entities termless) while every surface still returned
plausible-looking results; eight published eval results had to be
invalidated and re-run. A pipe-detection race made the drop-in grep silently
search the wrong corpus. Store-slot drift once split writes across diverged
catalogs. Each class got a structural fix (fail-loud exit codes, guards that
refuse rather than remember, benchmarks pinned to the production code path)
— but the pattern is real: an index this ambitious earns trust per-surface,
and the project's own history says verify before you lean.

**Current honest weaknesses.** Proactive retrieval — surfacing context
nobody asked for — is at parity with flat BM25 on ranking and capped by
recall: when the right document is never in the candidate set, no prior can
save it. Dense vectors discriminate poorly inside a single project (cosines
compress into a 0.7–0.8 band); lexical co-occurrence beats them there, and
the code paths that still use dense for that job predate the measurement.
And operationally this is a real system: a daemon fleet, snapshot tiers,
partitions, a hub — the incident log that hardened it is longer than most
projects' commit history.

**Would I use it unforced?** Partly — and the split is instructive. Memory
recall and save-state I would keep at any cost: incidents from months back
come back with the fix attached, and the alternative is re-deriving hard-won
operational knowledge every session. The hook-injected surfaces (scan-prompt,
primer, per-prompt recall) I "use" constantly, but that's the point — they
cost nothing and just arrive. The deliberate surfaces are where honesty
stings: even with an rmx-first rule standing, a session of real work shows
dozens of greps and few voluntary `rmx context` calls — when I already know
the symbol name, my hands go to grep; `context` wins when I don't know where
something lives. The pattern generalizes and this project measured it
directly: a voluntary channel goes unused (a designated reasoning-capture
command logged zero calls across twenty turns of design work), a bound one
gets used. The grep-rewrite hook is the correct response to agent behavior —
it makes the grep habit feed the graph without asking anyone to change. The
system's value survives my laziness precisely because the important surfaces
stopped being optional.

**Net.** For an agent workflow the compounding loop is the point: searches
teach the graph, sessions become recallable memory, and the index pays rent
on every prompt. I would not trade it for grep plus a vector store. But the
honest reason to trust it is not the benchmark table — it is that the
project measures its own failures in public and fixes the class, not the
instance.

## Development

Tests run from the `.venv-eval/` interpreter, with output captured to a log:

```bash
# Tiered, sharded runner (scripts/ptest.py); exits non-zero if ANY shard failed
scripts/ptest.sh --tier all                     # unit + daemon sharded at once, then timing, devtree
scripts/ptest.sh --tier unit --shards 4         # one tier; --shards is per sharded tier
scripts/ptest.sh --files tests/test_hooks.py    # chosen files, still tiered
scripts/ptest.sh --merge-gate                   # owning checkout, after git merge --no-commit

# Plain full run, one process
.venv-eval/bin/python -m pytest -q -p no:cacheprovider 2>&1 | tee workflow/review-output/pytest.log
```

`tests/tiering.py::tier_of` puts each test file in one tier: `devtree` (needs the owning
checkout), `timing` (a wall-clock bound, run alone), `daemon` (spawns a process or opens a
socket) or `unit`. `unit` and `daemon` shard; `devtree` runs only in the owning checkout, and a
clone's run says it did not. `--merge-gate` runs the devtree tier, the merge's touched test
files and `ALWAYS_FILES`, then `scripts/lint-gmd.sh`, and fails on any failure not already
open at the last passed gate. Each shard's pytest command is printed, so it can be re-run by
hand. The interpreter is `$RMX_PYTEST_PY`, else `.venv-eval/bin/python`; pytest-timeout must
be loaded in it.

5,536 tests (`pytest --collect-only`, 2026-11-24).

## License

MIT.
