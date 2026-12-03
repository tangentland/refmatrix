---
gmd: "0.1"
id: agent-brief-arch-1s
title: "Brief: arch-1s (ch-architect, Opus): spec for reading and replacing a GMD section by its anchor (POP row 1s)"
tags: [agent-brief, spec, gmd, verbs]
metadata:
  node_type: brief
  created: 2026-12-03
---

# arch-1s: a GMD section verb {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-1s, `ch-architect`. You write the one-page spec of a **feature** (POP row 1s, L466):
its RED test list included; a RED agent writes those tests and a separate GREEN makes them pass.
You write no `src/` and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-1s`, branch `arch-1s`, base master (the
  dispatch names the sha).
- **The ask:** agents read one section of a large GMD doc (the POP, the ledgers, the registry) and
  replace one section without rewriting the file. texio (`github.com/Allra-Fintech/texio`) does
  this by heading title; GMD anchors are the stable key, and the store already resolves
  `[[doc#anchor]]`.
- **Read:** L466; `docs/gmd/SPEC.md` (anchors on headings, paragraphs, list items);
  `src/refmatrix/ingest_gmd.py` (`parse_gmd`, how a doc id maps to a path); `verbs.py` (the verb
  registry and its MCP/CLI adapters; `tests/test_verb_parity.py`); `tools/gmd/lint.py`; the
  impression `impression_bsd_doc_edit_is_graph_mutation` (a GMD edit is a graph mutation).
- **Write:** `workflow/plans/task-1s-gmd-section-verb.md` (GMD, `status: drafting`, one page). It
  settles: (1) the verb's name and its read and replace forms (CLI, MCP); (2) addressing:
  `<doc-id>#<anchor>` and a path form; a heading anchor selects the section (nested subsections
  included or not: say which); a paragraph or list-item anchor selects that block; refusals for a
  missing, ambiguous or non-GMD target; (3) read output and its byte budget; (4) replace: dry run
  first (a diff), an explicit write, atomic, mode kept; the GMD lint and a before/after parse,
  refusing a write that drops an anchor or a `rel:` edge it did not name; (5) where it may write
  (the repo's GMD files; never a store file or the memory dir without the bridge's rules); (6) the
  RED test list through the CLI and the MCP tool on files under a short `mkdtemp()` root, each
  with the E line it fails with at HEAD; (7) the files touched. A choice the ruling leaves open
  is a question, one line each.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec path and sha, the open questions.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`
  read verbs, read-only MCP tools); no filesystem search from `/`; no tests run. Caller lists
  from `rg -n` (bug-526).
- **Orient first:** a memory recall on GMD anchors, verbs and parity; context lookups on
  `ingest_gmd.py`, `verbs.py`, `mcp.py`; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=200 commits=8 lane_runs=1 active_min=90

## Amendments {#amendments}
