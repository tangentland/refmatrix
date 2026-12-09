---
gmd: "0.1"
id: refmatrix/context-samples
title: "Session-start context samples: the whole first request a session sends, rebuilt from its transcript"
tags: [measurement, context, session-start, hooks, tokens]
metadata:
  node_type: measurement
  created: 2026-12-09
  harness: scripts/session-context.py
---

# Session-start context samples {#root}

Each `.txt` here is the complete context a Claude Code session in this repo started with: the
system prompt, every tool definition and every message of the first model request after the
start, rebuilt from the session's transcript. The token count is exact: it is the `usage` of the
reply to that request. Written 2026-12-09 on the user's ask. {#lead}

## How a sample is made {#how}

Claude Code records each model request in the transcript
(`~/.claude/projects/<slug>/<session>.jsonl`) as an `api-request` row. Its `shapeHash` names an
`api-request-shape` row (system blocks and tools) and its `tail` lists `api-request-blob` hashes
(the messages, in order). `scripts/session-context.py` finds the first request after a start and
renders it whole:

```bash
scripts/session-context.py <transcript.jsonl | session id> --at first      # a startup, clear or resume
scripts/session-context.py <transcript.jsonl | session id> --at compact:-1 # after the last compaction
scripts/session-context.py ... --out docs/context_samples/<date>-<kind>-<session8>.txt
```

The script redacts two things, because this repo is public once pushed: e-mail addresses, and
the auto-mode rules block (about 10.7 KB, a description of the user's organisations and their
environments), each replaced by a placeholder with its size. It then prints every hit of a
sensitive-term list (organisation names, key and token prefixes, `password`, `secret`) for a
reader to check before committing. The two samples below hit only the word `secret`, in the artifacts tool's,
the security agent's and the git instructions' text. Thinking blocks are size placeholders. {#redaction}

## The samples {#samples}

| Sample | Start | Versions | Input tokens (exact) | System | Tools | Messages |
|---|---|---|---|---|---|---|
| `2026-12-07-startup-67d35b17.txt` | startup, `/recall-state` typed | rmx 0.93.1, Claude Code 2.1.339 | 96,693 | 13.0 KB, 3 blocks | 58.8 KB, 21 | 171.8 KB, 2 |
| `2026-12-09-compact-67d35b17.txt` | after the session's 10th compaction | rmx 0.94.0, Claude Code 2.1.339 | 98,518 | 13.0 KB, 3 blocks | 69.9 KB, 24 | 178.8 KB, 5 |

Tokens are the reply's `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`.
Sizes are bytes as rendered. Both samples come from one session, `67d35b17`, on the deploy
tree's sha of the time (`6eed8fd6` for the startup, `5f84891b` for the compaction). {#samples-table}

## Where the bytes go {#breakdown}

The startup sample's two messages, by section (bytes):

| Part | Bytes | What it is |
|---|---|---|
| Instruction files | 86,481 | one message block: the memory dir's `MEMORY.md` index 25,229; `CLAUDE.md` 19,653; `PROJECT_PROFILE.md` 11,284; `OPEN.md` 9,614; `PRIMER.md` 7,998; `MEMORY-RULES.md` 5,604; `bug-registry.md` rule 3,752; `GMD.md` 2,055 |
| Skill listing | 28,903 | every skill's one-line description |
| MCP server instructions | 7,239 | six servers: artifacts, Chrome, docs, computer use, easel, the rmx mod |
| `PRIMER.md` again | 8,456 | sent a second time as a file changed on disk: the SessionStart `rmx primer` hook rewrites it after the CLAUDE.md import has read it |
| Agent types | 10,841 | every agent definition's description |
| SessionStart hook output | 8,896 | the `rmx memory recall --session-start` pack, 12 hits |
| Deferred tool names | 5,890 | names only; schemas load on ToolSearch |
| `/recall-state` skill body | 5,260 | the command the user typed |
| User context | 2,395 | the user's e-mail (redacted) and the git status |
| Environment | 1,836 | working dir, platform, model |
| Auto-mode rules | 10,695 | redacted here, sent in the real request |

After a compaction the hook output is a pointer to `.refmatrix/handoffs/<session>.txt` (read by
the first tool call, so not in this request), and the compaction summary, the turns kept verbatim
and the bodies of the skills invoked earlier (about 22 KB for four skills) take its place.
{#breakdown-notes}

## What a sample does not show {#limits}

- What the model reads next: a compaction start's handoff file (about 34 KB) arrives with the
  first tool result, after this request.
- What a `UserPromptSubmit` hook adds on later turns, and what a subagent's start carries (a
  subagent's transcript under `subagents/` records its requests the same way; none is sampled).
- The split of tokens between parts: only the total is exact; the bytes are not tokens.
{#limits-list}
