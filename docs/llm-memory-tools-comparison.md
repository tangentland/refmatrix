---
gmd: "0.1"
id: refmatrix/llm-memory-tools-comparison
title: "rmx in the LLM memory tools comparison"
tags: [comparison, memory, benchmarks, positioning]
---

# rmx in the LLM memory tools comparison {#root}

rel: derives-from -> [[PERFORMANCE#benchmark-artifact]]
rel: related-to -> [[INTEGRATION]]

2026-12-05. Also published as a claude.ai doc:
<https://claude.ai/artifact/KQMEoTnx7VZZ6XabASYjSf>.

## Summary {#summary}

rmx is project memory built for coding agents: free, local, with every memory a Markdown file and
every hit carrying `path:line`. InfraNodus's
[LLM memory tools comparison](https://infranodus.com/docs/llm-memory-tools-comparison) (table as
of 2026-10-24) rates ten tools on eight columns, and the table below adds rmx on the same columns.

The ten original rows are paraphrased and shortened from the page. The rmx row was checked
against the refmatrix repo and GitHub on 2026-12-05.

## Comparison table {#table}

| Tool | Storage model | Open source / licence | Hosted or self-hosted | Free tier / starting price | Connects via | Can you read the store yourself | Shows what is missing |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **rmx (refmatrix)** | Concept × link-type bitmap matrix over docs, code and memories (DuckDB + roaring bitmaps); Lance vectors; memories are Markdown files with typed links (GMD) | MIT declared in `pyproject.toml`; no LICENSE file in the repo | Self-hosted, local only (macOS; daemons run under launchd) | Free; models run locally, no API calls | `rmx` CLI, MCP server (40 tools), Claude Code hooks (session start, every prompt, before compaction), web UI | Yes: memories are plain Markdown, the catalog is a DuckDB file you can open read-only, every hit carries `path:line` | Partly: gaps you ask for (`defines:X AND NOT mentions:X`, `stats --stale`); no automatic report of disconnected clusters |
| Mem0 | Vector + BM25 + entity graph | Apache-2.0 (cloud has proprietary parts) | Both | $0; $19/mo; $249/mo | Python and TS SDKs, CLI, REST | Partly | No |
| Zep + Graphiti | Temporal knowledge graph | Graphiti Apache-2.0; Zep not published | Graphiti self-hosted; Zep Cloud or BYOC | Free; $125/mo; Graphiti free | pip, MCP, REST, SDKs | Graphiti yes; Zep through SDKs | No |
| Letta | In-context blocks + vector archive + history | Apache-2.0 | Both | $0; $20/mo; plus $0.10 per active agent | SDKs, REST, CLI, web app | Yes, plain-text blocks | No |
| Cognee | Graph + vector + relational | Apache-2.0 | Both | $0; $1 per 1M tokens | SDKs, CLI, REST, MCP, IDE plugins | Through the databases you run | No |
| Supermemory | Fact graph + embeddings | MIT | Hosted, plus local Docker | $0; from $19/mo | SDKs, REST, MCP, plugins | Through the API; local build yes | No |
| LangMem | JSON documents + embedding index | MIT | Self-hosted library | Free | Python | Yes, rows in your Postgres | No |
| MCP memory server | Knowledge graph in `memory.jsonl` | MIT | Local | Free | MCP | Yes, one file | No |
| Native Claude memory | Per-project topics | Proprietary | Hosted | Included in Claude plans | Built in | Yes, editable topics | No |
| Native ChatGPT memory | Saved list + summary + chat reference | Proprietary | Hosted | Not published | Built in | Saved list only | No |
| InfraNodus | Knowledge graph + structure analysis | Proprietary | Hosted | Trial; MCP free with rate limits; from €19/mo | MCP, web app, Obsidian plugin | Yes | Yes: reports disconnected clusters |

## rmx (refmatrix) {#rmx}

rmx is project memory for coding agents. It indexes a repo's docs, code, concepts and the agent's
own memory files into one graph. It puts the relevant memories and code into Claude Code at the
start of a session and on each prompt, with `path:line` on every hit.

Memories stay plain Markdown files, the same CLAUDE.md and auto-memory files the page recommends
for coding agents. They carry typed links between them and are mirrored into a local DuckDB store.

It is MIT-declared, with 0 GitHub stars. It costs nothing to run: a daemon per repo and a hub per
machine, with embedding and reranking models on the local CPU and no hosted tier.

On code search (CodeSearchNet Python, 14,918 queries) it scores MRR@10 0.961 without embeddings,
against the dense CodeRankEmbed model's 0.959. Its LongMemEval figure is retrieval recall (R@5
0.605), not the judged answer accuracy the vendors report, so it cannot be compared with theirs.

It fits one developer's Claude Code on a Mac across a few repos. It does not fit hosted chat
apps, many users, or Linux.

## Before publishing {#before-publishing}

- **Licence file.** `pyproject.toml` says MIT, but the repo has no LICENSE file and GitHub shows
  no licence. Add the file before calling rmx MIT in public.
- **The source's position.** The comparison is InfraNodus's own page. InfraNodus is the only tool
  it credits with showing what is missing, and the only proprietary tool marked yes for reading
  the store yourself.
- **Price age.** The page's prices were fetched on 2026-10-24 and may have changed since.

## Sources {#sources}

- [InfraNodus, LLM memory tools comparison](https://infranodus.com/docs/llm-memory-tools-comparison):
  the ten original rows, table as of 2026-10-24.
- [tangentland/refmatrix on GitHub](https://github.com/tangentland/refmatrix): licence field and
  star count, read 2026-12-05.
- refmatrix 0.91.0 repo: `pyproject.toml` (licence), `rmx --help` (commands), the MCP tool list,
  `README.md` (storage, hooks, hosting).
- `eval/production/results/csn_python/metrics.json`: CodeSearchNet Python, re-run 2026-12-05 at
  0.91.0 (MRR@10 0.9611). CodeRankEmbed's 0.959 is from
  `eval/results/csn_python/coderankembed/metrics.json`.
- `eval/production/longmemeval/results/summary-120-0.84.0.json`: LongMemEval-S retrieval, 120
  questions, 0.84.0.
