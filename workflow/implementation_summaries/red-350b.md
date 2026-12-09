---
gmd: "0.1"
id: task-350b-red-notes
title: "35.0 fix round RED notes (bsd-350 B1, B2): the route census, and the stored owner in the graph diff"
tags: [task, feature, red, gmd, plan-35, silent-failure]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-08
---

# 35.0 fix round RED notes: the route census {#root}

rel: implements -> [[agent-brief-red-350]]
rel: related-to -> [[task-350-red-notes]]

Branch `red-350b`, made from green-350's head `fcd433c8`; `src/`, `scripts/` and `tools/` are
`500ac0ef`'s (`git diff --stat 500ac0ef f5b30335 -- src scripts tools` is empty). Test heads:
`b18dba31` (B1) and `bcdbaca1` (B2, the lead's A2). No `src/` change. The finding is bsd-350 `#b1` (report `bsd-350-500ac0ef.md`,
`3a9bc36e` on branch `bsd-350`). {#summary}

## Orient {#orient}

- The report's B1: `commit_unresolved` is printed only by `report()`, which only `rmx
  ingest-gmd` renders; `_sync_paths`, `_ingest_markdown_gmd` and `as_dict()` drop it. This is a
  recurrence of bug-258 (fixed `e692cb81`, no guard) and of `impression_bsd_unread_diagnostic_field`.
- Context read: `IngestStats` (fields, `as_dict`, `report`), `_sync_paths`'s GMD block
  (`sync.py:440`), `_ingest_markdown_gmd` (`ingest.py:1532`), the CLI's `_ingest` and `sync`
  printing (`_say_anchors_removed`), and `test_sync_fails_loudly`'s ownership plant. {#orient-body}

## The test {#test}

`tests/test_gmd_attributes_sections_views.py::test_every_report_counter_reaches_every_route`.
There is one parametrized case per counter, plus `(derivation)`.

- **The counter list is derived from `report()`.** It is every `IngestStats` field whose value
  changes what `report()` prints, with all other fields set. There are 27 at base.
- **The expected text is `report()`'s own line** for that counter, with its count. The runs of
  the line that change when only that counter changes are the counter's, and the other numbers
  on the line match any number. Whitespace is collapsed, so a console line wrap is no
  difference.
- **Each case checks three things:**
  1. `as_dict()` has the key, with the field's count.
  2. On a fresh short-root store, the planted count reaches `rmx sync --semantic -f …`'s output.
  3. The same count reaches `rmx ingest <proj>`'s output.
  Both commands run in-process through the CLI, as `proj_inproc` runs them.
- **Plants** (`PLANTS`), each checked through both routes with a probe of the pass's stats:
  - `basic` gives `docs`, `nodes`, `rels`, `mentions`, `unresolved`, `pending_recorded` and
    `denotes_added`.
  - `linkage` gives `linkage_types_added`: a seed doc, then a new verb `zz-relates`.
  - `pending` gives `pending_resolved`.
  - `removed` gives `anchors_removed` and `anchors_removed_names`.
  - `rel-dropped` gives `links_cleared`: a `rel:` line dropped between two kept anchors
    (A4; since 33.1's `d10a0079` `cleared` counts only links removed from kept rows).
  - `commit` gives `commit_unresolved`: a 0.2 doc outside any checkout.
  - `unparseable` gives `skipped_unparseable`.
  - `ownership` gives `memory_ownership_refused`, using `test_sync_fails_loudly`'s real trigger.
- **Route exemptions** (`ROUTE_EXEMPT`, each with its reason):
  - Eight counters come only from the memory bridge's walk (`as_memory=True`):
    `skipped_unchanged`, `moved`, `stale_before`, `moved_legacy`, `duplicate_ids`,
    `mtype_normalised`, `marker_errors` and `skipped_index`.
  - Nothing sets `forced` yet.
  - `doc_drop_failed` needs a store failure.
  - Nothing leaves a pending row without its source, so `pending_dropped` never fires on these
    routes.
  - `skipped_non_gmd` is exempt on both routes: their passes are lenient (`rmx sync`'s since
    `d69e0976`, A4).
  - `skipped_unparseable` is exempt on `rmx sync`: sync's pre-check refuses the file before the
    pass.
  - An exempt counter is still checked in `as_dict()`.
- **`(derivation)`** proves that a field added to a subclass, printed by its `report()`, joins
  the list, and that such a counter, with no plant and no exemption, fails. It also checks that
  every field has a sample and that the tables name no counter `report()` does not print. {#test-body}

## The run at base {#run}

- Lane `red-350b-f5b30335` (mini, rmxtest2): **15 failed, 13 passed** in 20.97 s.
  `(derivation)` failed there on a fixture error, not its reason: the planted field's
  annotation was the class `int`, not the string `"int"` that `IngestStats`'s fields carry.
- Fixed at `b18dba31`. Lane `red-350b-b18dba31` ran `(derivation)` alone: **1 passed**. It
  guards the census itself, so it passes at base by design.
- At `b18dba31`: 14 counters fail, and 13 pass (2 already reach every route, 11 are route-exempt
  with `as_dict()` holding them), plus `(derivation)`. {#run-body}

## E table {#e-table}

At `f5b30335` (code `500ac0ef`), from `red-350b-f5b30335`. "no line" means the route's output
holds no line of `report()`'s shape for that counter. Every miss named below appears in the
case's E line.

| case | E at base |
|---|---|
| `docs` | sync and ingest: no `ingested 2 doc(s), …` line (sync prints `synced +2 ~0 -0`) |
| `nodes` | sync and ingest: no `ingested …, <n> node(s)` line |
| `rels` | sync and ingest: no `…, 1 rel: edge(s)` line |
| `mentions` | sync and ingest: no `…, <n> mention(s)` line |
| `linkage_types_added` | `as_dict(): no key 'linkage_types_added'`; sync and ingest: no `new linkage types: zz-relates` |
| `unresolved` | sync and ingest: no `unresolved refs: <n> (…` line |
| `pending_recorded` | sync and ingest: no `unresolved refs: …, (1 rel: line(s) recorded as pending` |
| `pending_resolved` | sync and ingest: no `pending refs resolved: 1` |
| `commit_unresolved` | `as_dict(): no key 'commit_unresolved'`; sync and ingest: no `commit refs unresolved: 1` (B1 itself) |
| `denotes_added` | sync and ingest: no `denotes links added: <n>` |
| `links_cleared` | sync and ingest: no `links_cleared: <n> (the previous version's GMD links …` |
| `skipped_non_gmd` | sync: no `skipped_non_gmd: 1` (sync prints `synced +0 ~0 -0 (touched=1)`); ingest exempt |
| `skipped_unparseable` | ingest: no `skipped_unparseable: 1` (it says `Error: … frontmatter id must be a string` only); sync exempt |
| `memory_ownership_refused` | sync and ingest: no `memory_ownership_refused: 1 (file(s) not re-derived …` (both say `Error: … refused` in their own words) |
| `anchors_removed`, `anchors_removed_names` | pass: both routes print `anchors_removed_lines` already |
| 11 route-exempt counters | pass: `as_dict()` holds each; no route leg |
| `(derivation)` | passes by design at `b18dba31` (at `f5b30335`: the fixture error above) |

{#e-table-body}

## B2: the stored owner in the graph diff {#b2}

bsd-350 B2 (its `#correction`, raised from S1's code half; the lead's ruling, green-350 A4 item
1): the graph diff takes a `rel:` line's owner as the store does, an unanchored heading's auto
id included. The test is
`test_section_set_refuses_a_stored_owner_move_under_an_unanchored_heading`, in the same file and
parametrized, through `gmd section set` on a throwaway doc. {#b2-lead}

- `unanchored-inserted-above-rel`: bsd-350's probe, `### Sub` inserted above `## A`'s `rel:`.
  The stored owner moves from `a` to `_h1`.
- `auto-id-renumbers`: `### New` inserted before the unanchored `### Old` that owns the `rel:`.
  Its auto id moves from `_h1` to `_h2`.
- In each case a fixture check through `parse_gmd` first proves that the stored owner moves.
- Asserted: refused with exit 1 and the file unchanged. The refusal names
  `#<old store owner> rel: depends-on -> [[#b]]` (`#a`, `#_h1`), and the replace applies once
  `--drop-edge` gives that form.
- The parity gate's owner comparison is GREEN's own guard (A2), not tested here.

Run at `bcdbaca1` (code `500ac0ef`; `git diff --stat 500ac0ef bcdbaca1 -- src scripts tools` is
empty), lane `red-350b2-bcdbaca1`: **2 failed** in 1.08 s. Both fixture checks passed.

| case | E at base |
|---|---|
| `auto-id-renumbers` | `a replace that moves the stored owner of rel: depends-on -> [[#b]] (#_h1) was not refused (exit 0)` |
| `unanchored-inserted-above-rel` | `… (#a) was not refused (exit 0)` |

{#b2-e-table}

## Spec issues {#spec-issues}

1. **Wording (ruled by the lead: `report()`'s own wording on every route; an `Error:` line in other words may stay beside it).** The test asks each route for `report()`'s line, not for the count in any words.
   `memory_ownership_refused` and `skipped_unparseable` already reach their routes as an
   `Error:` line in another wording, and they fail here until the route also prints the
   report's line. This is the bsd fix's "printed as the other GMD-pass lines are". If the lead
   rules that a count in any wording suffices, those two cases change.
2. **(Accepted by the lead.) `as_dict()` is checked directly on a fully set `IngestStats`, not through an entry point.**
   Its consumers are the daemon's `ingest_gmd` result (`stats`) and the bridge, and the routes
   under test do not return it.
3. **Exact counts are asserted only where the plant fixes them:**
   - `docs` 2, `rels` 1, `pending_recorded` 1, `pending_resolved` 1, `anchors_removed` 1;
   - `commit_unresolved` 1, `skipped_non_gmd` 1, `skipped_unparseable` 1,
     `memory_ownership_refused` 1.

   `nodes`, `mentions`, `unresolved`, `denotes_added` and `links_cleared` are by-products, so
   the test asks for at least 1.
4. **`list[Path]` sample (the lead's A3).** Master's 33.1 added `IngestStats.cancelled_unstarted:
   list[Path]` after this branch's base, so `(derivation)` would fail on the census's own
   sample table at green-350's merge. `_sample` gains `list[Path]`. On master `report()` does
   not print that field, so it is not a counter and needs no plant. No lane run (A3).
5. **Two cases stale after master's 33.1 (the lead's A4), amended at `60e2102a`.**
   - `skipped_non_gmd`: `d69e0976` made `rmx sync`'s GMD pass lenient, so it never counts a
     non-GMD file. The sync leg takes ingest's `_LENIENT` exemption, and the unused `gmd-ext`
     plant is gone.
   - `links_cleared`: since `d10a0079` it counts only links removed from kept rows, and the
     `removed` plant purges `## Two`. The new `rel-dropped` plant drops the `rel:` line and
     keeps both anchors. A probe on `779d926a`'s code gave `links_cleared` 1 on both routes,
     and the old plant 0.
   - Seen failing on scratch merges of `60e2102a`:
     - into green-350's `fa7a84c3` (pre-fix), merge `b6bec278`, lane `red-350b-a4-b6bec278`:
       1 failed, 1 passed. `[links_cleared]` fails with `rmx sync (plant rel-dropped): no
       "links_cleared: …"-shaped line`, and the same on `rmx ingest`.
     - `[skipped_non_gmd]` passes there, because it has no route leg left (exempt on both). Only
       its `as_dict()` leg runs, and `as_dict()` already carried that key before the fix.
     - into `779d926a` (with the fix), merge `6c9f495d`, lane `red-350b-a4-6c9f495d`: 2 passed.
       {#spec-issues-list}

## Self-audit {#self-audit}

```
SA-1 real:     scripts/lane-mini.sh … red-350b-f5b30335 <census> -> 15 failed, 13 passed in
               20.97s; each plant goes through `rmx sync` / `rmx ingest` on a short-root store; a
               probe wrapping ingest_gmd_paths confirmed every plant produces its counter on its
               routes at base (e.g. commit/sync: commit_unresolved=1; ownership: refused=1)
SA-10 power:   test_every_report_counter_reaches_every_route[commit_unresolved] fails at
               f5b30335: E as_dict(): no key 'commit_unresolved' | rmx sync (plant commit): no
               'commit refs unresolved: 1 (…)'-shaped line; every case's E line in #e-table
SA-8 handoff:  wording rule and as_dict leg -> spec issues 1, 2 for the lead
```

{#self-audit-body}
