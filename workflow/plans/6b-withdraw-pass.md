---
gmd: "0.1"
id: 6b-withdraw-pass
title: "L577's withdraw pass over 0.94.0's bug rows in 6b's approved table"
tags: [triage, registry, l577, release-0.94.0]
metadata:
  node_type: plan
  created: 2026-12-07
---

# L577 withdraw pass over 6b's 0.94.0 rows {#root}

rel: implements -> [[agent-brief-wd-6b]]
rel: depends-on -> [[6b-triage#fix-groups]]

wd-6b (ch-builder, a change: read-only triage), base `0f8b45a0`. Each row was read from
`workflow/bug_registry.md` and its claim checked at the base: the clone's source, the 0.93.0
full-suite log (`/Volumes/littlebig/refmatrix-full-0930/workflow/review-output/full-0930.log`:
12 failed, 7468 passed), the dev tree's CLI telemetry (`.refmatrix/cli.log`, read-only, for
use counts), and `~/.refmatrix/registry.json` (read-only, the fleet roots). The registry is not
edited: the lead applies the verdicts. {#lead}

## Frozen scope {#scope}

The list judged, frozen in `054df1e8` from `workflow/plans/6b-triage.md` at `0f8b45a0`: every
row of `#fg-table` (G1 to G23; bug-250 joins G1 by the addendum), G24a, G24b, G25's three audit
items, and the 14 rows placed `MOP 0.99.x` in `#residue`: 100 items. {#scope-body}

**Verdicts.** WITHDRAW names one L577 ground; KEEP names one reason; **FIXED** marks a row
whose fix is already on master at the base, which is a close with its sha (the lead's), not a
withdrawal. Grounds: *no live consequence*, *never reproduced*, *cosmetic*, *covered* (another
row, plan or practice holds it), *cost > saves*. {#verdict-key}

## The table {#table}

| row | group | verdict | ground / reason | evidence at the base | reopen if |
|---|---|---|---|---|---|
| bug-096 | G1 | KEEP | live: a failed reingest step exits 0 | `cli/__init__.py:1394` prints `N/M steps ok`, no non-zero exit follows; fleet loops read every store as done | - |
| bug-203 | G1 | KEEP (close) | store write path, unsure | `_DaemonWriter` (`cli/__init__.py:328`) has no `purge_path`; `__getattr__` (`:372`) falls to the reader; `sync -i` calls it (`ingest_cmds.py:757`); whether the reader refuses or writes a private copy was not read | - |
| bug-207 | G1 | WITHDRAW | no live consequence | the open Store dies with the CLI process; only an in-process harness that then spawns a daemon sees the held lock (the row's own test worked around it) | a long-lived process (MCP server, hub, daemon) runs the in-process `sync` branch, or a daemon start times out after `rmx sync` in one process |
| bug-210 | G1 | KEEP | memory files ride the sync flush | an unbounded whole-batch re-queue blocks a project's syncs; not for cost alone on a memory path | - |
| bug-226 | G1 | KEEP (close) | memory path | the probe's lost answer sends a daemon-down reingest's memory pass to the default partition; whether bug-135's cached-replica fix already covers the route was not read | - |
| bug-250 | G1 | WITHDRAW | no live consequence | `ingest.refuse_file_target` (`ingest.py:~378`) still skips existence; a missing path through the verb route ingests nothing; never seen by a caller | a verb or daemon-op ingest of a missing path reports success, or purges rows |
| bug-125 | G2 | WITHDRAW | never reproduced | `discovery.root_from_projects_slug` (`discovery.py:97`) still compares an unresolved `Path.home()`; no fleet HOME has a symlink component (`/Users/tholley`, the `rmxtest<N>` users) | a host or slot whose HOME resolves through a symlink misses a `~/.claude/projects/<slug>/` root |
| bug-188 | G2 | WITHDRAW | never reproduced | no typo'd float knob has been reported since the row (2026-11); the 25-odd sites stay | a float env knob's bad value crashes a command at import or is silently ignored |
| bug-321 | G2 | WITHDRAW | never reproduced | seen only in the T0.9 Docker probe's sandbox `PermissionError`; macOS fleet pid files are the user's own | `daemon status` says "not running" for a daemon that runs, or a pid-file read error on a fleet host |
| bug-208 | G3 | FIXED | fix on master | `168be0db` (fix-208) is an ancestor of `0f8b45a0`; the registry row already says fixed | - |
| bug-261 | G3 | KEEP | live store integrity | a `git add -A` in atlftpd or the unmerged branches would commit a live store | - |
| bug-320 | G3 | KEEP | live: commits others' work | `cli/state_cmds.py:259` still runs `git add -A` | - |
| bug-343 | G3 | KEEP | live, paid in tokens | ten single-file `dangling-doc` warn lines reach the agent on every save-state verb call | - |
| bug-463 | G3 | KEEP | memory path | the bridge's error drops the failing path; not reproduced, but a memory-path failure that cannot be traced | - |
| bug-103 | G4 | KEEP | recurring | status `recurring`, Seen 2 | - |
| bug-104 | G4 | KEEP | memory path (STM) | plan-19 19.0's remainder is post-mod (POP row 19), not a scheduled replacement | - |
| bug-233 | G4 | KEEP | recurring | status `recurring`, Seen 2 | - |
| bug-538 | G5 | KEEP | memory path | every in-host verb read, memory reads included, closes through the silent `except: pass` (no-silent-failures rule) | - |
| bug-603 | G5 | KEEP | memory path | helix reads the STM rings (STM is a memory path, L221) and drops four errors uncounted | - |
| bug-532 | G6 | WITHDRAW | cosmetic | one duplicated stderr line per save-state with an orphan impression lesson | the duplicate line recurs on every save-state, or a hook budget overflows on it |
| bug-533 | G6 | WITHDRAW | cosmetic | the check exits 1 with its findings printed; only the `in sync` wording misleads, and no gate reads it | a script or gate reads `in sync` as the verdict |
| bug-542 | G6 | WITHDRAW | no live consequence | the one production caller, `daemon.py:6653`, passes `d._st()` (bound first); only draft-2610's script opened a fresh Store | a non-daemon caller of `memory_index.graph_from_store` appears, or a render loses its subject lines |
| bug-545 | G6 | WITHDRAW (close) | cosmetic | one operator misuse (`--root` at a repo root); the stray logs were moved | telemetry files appear in a repo root again |
| bug-480 | G8 | WITHDRAW | covered | bug-548 (recurring, G8) holds the same `lane_runs=0` failure and its fix (a bad limits line denies with its message); 480's hold-time check is a sibling of that fix | 548's fix lands and a malformed `limits:` line still passes the dispatch hold |
| bug-488 | G8 | KEEP | live | `agent_limits.py:16`: every tool but SendMessage is denied at a limit, so the Nth lane run cannot be read | - |
| bug-548 | G8 | KEEP | recurring | status `recurring`, Seen 2 (276 dispatcher failures 2026-12-06) | - |
| bug-397 | G9 | KEEP | live | Seen 2; the watch ended on a false STOP alert during a live run | - |
| bug-590 | G9 | KEEP | live | the watch exits 3 on every run after a TaskStop | - |
| bug-189 | G10 | WITHDRAW | no live consequence | a test gap: `recall.cold_streak_key` (`recall.py:355`) and the reset (`:400`) behave today; only a future mutation would go unseen | the cold-streak reset logic is edited, or a hub re-arms at 1200 s after a refused probe |
| bug-489 | G10 | FIXED | fix on master | fix-0930s merged at `90e07f84` (ancestor of base) marks `test_global_memory` and splits `test_6d_cli_bus_wait` into the marked `test_6d_bus_wait_verb_and_mod_surface`; `test_repo_guards.py` fails on any new instance | - |
| bug-490 | G10 | WITHDRAW | never reproduced | `test_prefilter_starts_no_process` is not among full-0930's 12 failures (0.93.0's full suite); seen once, at 0.90.4 | the subagent-miss case fails again in a full suite |
| bug-493 | G10 | KEEP | gate red | `test_memory_index.py::test_no_second_supersedes_mapper_in_src` FAILED in full-0930 (0 failed is the 0.94.0 gate) | - |
| bug-512 | G10 | FIXED | fix on master | fix-0930s `90e07f84` regenerated `docs/ARCHITECTURE.md` (236 to 237 commands); `scripts/gen-cli-tree.py --check` at base: `ok: docs sections match their render`; `test_docs_generated.py` guards drift | - |
| bug-439 | G11a | WITHDRAW (close) | cost > saves | one false flag (fixture-string defs, `f4ab9038`); the fix is a RED and GREEN `src/` change to an AST scan | a second merge is flagged for a `def test_` inside a string |
| bug-453 | G11a | KEEP | live when tests move | the `tests/<module>/` layout (CLAUDE.md test-discipline rule 2) is still to come, and every fold or move trips the check | - |
| bug-454 | G11a | KEEP | gate cannot fail | OPEN.md `0902-r1-B1` (BULLSHIT): seen-failing passes a row with no error cell | - |
| bug-455 | G11a | KEEP | live gate false positive | every plant-proven guard reads "names no error"; due before window 2 | - |
| bug-469 | G11a | KEEP | live, Seen 2 | every master merge into a clone that brings registry rows trips `fixed-is-reachable` | - |
| bug-346 | G11b | WITHDRAW (close) | cost > saves | backfilled (`9ea57bc9`); `checks.py` has no INDEX-row check; OPEN.md, checked by `bsd-tally.py`, is the findings ledger the rules require, the INDEX is a catalog | an audit finds a persisted ch-bsd report with no INDEX row or `last_run.log` line again |
| bug-446 | G11b | WITHDRAW | covered | a compiled check table naming a builtin the deployed rmx lacks is the class of OPEN.md `0930-CF1` (generated config ahead of runtime), the class fix in 0.94.0 | 0930-CF1 merges and a missing builtin still reads as a failure to fix |
| bug-486 | G11b | KEEP | live | three amends on one merge because the report shows only the first 5 problems | - |
| bug-596 | G11b | KEEP | live, Seen 2 | two merges in two days (decb2c61, tri-6b) failed on a report's own survivor line | - |
| bug-402 | G12 | KEEP | gate validity | `scripts/merge-master.sh` has no fetch: a lagging local master is merged and verified silently | - |
| bug-440 | G12 | KEEP | live | `test_this_checkout_is_composed_and_current` still `git clone --shared`s HEAD during a merge; every template bump's merge gate fails it | - |
| bug-356 | G13 | WITHDRAW | cosmetic | a checklist reminder fires on, or misses, a `sed -i` of a version line; no edit is blocked or changed | a version-edit checklist blocks an edit it should not, or a release bump goes unreminded |
| bug-438 | G13 | WITHDRAW | no live consequence | no `.claude/practices/` (`practices.LOCAL_DIR`) in any root of `~/.refmatrix/registry.json` (refmatrix, viascope, ~) | a project adds a local pack with a skill or rule |
| bug-443 | G13 | WITHDRAW | no live consequence | local units exist only in local packs; none in the fleet (above) | as bug-438 |
| bug-444 | G13 | WITHDRAW (close) | no live consequence | no registered root's CLAUDE.md frontmatter holds a `#` comment line (refmatrix, viascope checked) | a fleet CLAUDE.md gains YAML frontmatter with a `#` line, or `install-hooks --apply` writes into one |
| bug-447 | G13 | WITHDRAW | cost > saves | one roster cut (build-1j, hand `git rm` in `dc1e462d`); the render prints the unrostered copies | a roster cut leaves a copy that is dispatched or shipped |
| bug-448 | G14 | KEEP | recurring | status `recurring`, Seen 3 | - |
| bug-492 | G14 | KEEP | recurring; folds into 0930-CF1 | the addendum moves it into CF1's class-fix task; it leaves G14 | - |
| bug-592 | G14 | KEEP | live, guardrail memory ingest | `.claude/p20-0/compile_guardrails.py` is still a SessionStart entry; after every deploy the seed collides with the sync ingest | - |
| bug-593 | G14 | WITHDRAW (close) | never reproduced | two failures, both during one fleet `install-hooks --apply` and relaunch, counted in `hook_failures.jsonl`; the file was never found | a `sync enqueue` JSONDecodeError outside a hook install or relaunch |
| bug-599 | G14 | KEEP | live, Seen 2 | one counted failure per fresh session, said at every SessionStart | - |
| bug-322 | G15 | KEEP | live, Seen 3 | the hub stayed STALE after deploys 0.85.0, 0.85.1, 0.86.0 | - |
| bug-339 | G15 | WITHDRAW | never reproduced | `test_hub.py::test_set_watchdog_via_rpc` is not among full-0930's failures; one failure at load 16-18 | the test fails again in any lane |
| bug-151 | G16 | WITHDRAW | no live consequence | `rmx curator scan` was never run (dev-tree `cli.log`: only `curator scan --help`), so no curator candidate exists to accept; the accept fails loudly (`KeyError`) | `curator scan` files candidates (a hook, the gmd-curator agent, or a user runs it) |
| bug-152 | G16 | WITHDRAW | cosmetic | `cli.log`: one `refine reject` (2026-09-16, a pending candidate) in three months | a non-pending candidate is rejected |
| bug-153 | G16 | WITHDRAW | no live consequence | no fleet store has a legacy `memory-<project>` partition (bug-583's check of 9 stores and global), so `store_name` and `memory_partition` name the same partition; one `refine accept` (2026-11-23) since September | a store gains a memory partition other than its store name, or an accepted memory is missing from `rmx memory` reads |
| bug-154 | G16 | WITHDRAW | no live consequence | `curator scan` never run (above): no duplicate ids exist | as bug-151 |
| bug-234 | G18 | KEEP | live retrieval | agents use `rmx query` (`mcp__rmx__query`); a typo'd term reads as a gap with no message | - |
| bug-235 | G18 | WITHDRAW | no live consequence | 0 `matrix` / `pql` CLI calls since 2026-11-01; the mod serves no matrix tool | a saved PQL `Count()` query is run through the verb |
| bug-238 | G18 | WITHDRAW | no live consequence | as bug-235: PQL has no caller | PQL gets a caller (CLI, verb or mod tool) |
| bug-354 | G19 | KEEP | memory path | a hand memory link is lost on the next bridge; OPEN.md `311r6-c-S1` holds it | - |
| bug-355 | G19 | WITHDRAW | no live consequence | a RED's trap only; no user hand-unlink of a mirror edge recorded | a user needs to unlink a GMD mirror edge by hand |
| bug-449 | G20 | KEEP | store integrity | the 4,739 learned rows were forgotten 2026-12-06 (bug-585, L516), but the notice's remedy still walks `$HOME`: `reingest` (`cli/__init__.py:1287`) has no memory-only refusal | - |
| bug-543 | G20 | KEEP | memory rows, store integrity | four orphan legacy rows in the memory store; not for cost alone | - |
| bug-582 | G20 | KEEP | store integrity | rides plan-33's orphans step (L513) | - |
| bug-583 | G20 | KEEP | placed by a ruling | L513 fixes it in 0.94.0 with plan-33's orphans step; a small change | - |
| bug-585 | G20 | KEEP | store integrity, a gate | the root check and memory-only refusal must land before grep learning returns (31.2); the project stores' rows are G25 L4 | - |
| bug-485 | G21 | KEEP | memory writes | `rmx_memory` writes among the dials without `write=True`: a landed write reads "busy" | - |
| bug-513 | G21 | WITHDRAW (close) | cost > saves | the missed forms are named (`hub.rpc(timeout=30.0)`, two module constants); no timeout fault traced to them | a default bound outside `@verb` causes a timeout mismatch, or R13 is next edited |
| bug-505 | G22 | KEEP | memory files ride the watch flush | a failing chunk loses the committed chunks' reports (silent on a memory path) | - |
| bug-507 | G22 | WITHDRAW | no live consequence | a test assertion gap; the flush carries the paths today | the flush-yield path is edited, or a queued flush drops a path |
| bug-508 | G22 | KEEP | graph integrity | refs across a chunk boundary get no pending rows: lost edges | - |
| bug-595 | G22 | KEEP (close) | store integrity, unsure | `_op_partition_rename` (`daemon.py:5155`) exists; 0 `partition rename` CLI calls since 2026-11-01; a rename under a bound job misroutes writes | - |
| bug-371 | G23 | KEEP | misleading docs | the bsd-pass `#docs` gate holds misleading documentation; one-line edits | - |
| bug-468 | G23 | KEEP | misleading docs | L418 stands (no later ruling amends it; L427 and L448 only cite it); the stance still says "the brief names any test" | - |
| bug-604 | G24a | WITHDRAW (close) | no live consequence | one `bus_keys` row per session or agent loop; no size or speed fault | `bus_keys` passes 10,000 rows, or a bus query slows on it |
| bug-608 | G24a | KEEP | live | 7 CLI `bus pub` calls since 2026-11-01 in this store; each can wake its own session (a paid turn) | - |
| bug-612 | G24a | WITHDRAW (close) | no live consequence | 0 CLI `bus wait` calls since 2026-11-01; no hook, mod source or script calls it | a hook, brief, script or agent calls `rmx bus wait` |
| bug-610 | G24b | WITHDRAW (close) | never reproduced | the row: "no known state causes it" | a wake stops with `waking` stuck, or a delivery await never resolves |
| bug-611 | G24b | WITHDRAW (close) | no live consequence | no sighting of a retry storm; a refused `session.send` every 2 s for one turn | a log or the hub shows repeated refused sends to one agent |
| G25 L4 | G25 | KEEP | store integrity | refmatrix 138 and atldb 99 learned rows from outside their roots (leak audit `#l4`) | - |
| G25 L5 | G25 | KEEP | store integrity | viascope 77,372 and cliquedb 8,865 orphan pagerank rows; plan-33's orphans step | - |
| G25 L6 | G25 | KEEP | store integrity | stray partitions and empty session registrations; each a backed-up live step on its own go | - |
| bug-232 | MOP | WITHDRAW | cosmetic | a loud refusal's remedy text on rare commands (`compact`, `migrate-to-duckdb --out`) | a user follows the printed remedy and loops or loses work |
| bug-286 | MOP | WITHDRAW | never reproduced | code reading only; reachable only by a daemonless concurrent embed | a daemonless embed aborts another call's in-flight request |
| bug-327 | MOP | KEEP | gate cannot fail | the guard (now `tests/test_verb_daemon_states.py::test_no_site_words_a_daemon_transport_error_itself`) keys by bare name and can hide a real second classifier | - |
| bug-328 | MOP | WITHDRAW | never reproduced | `test_daemon_resilience.py::test_adoption_never_kills_a_busy_predecessor` is not among full-0930's failures; one failure at load 10-25 | it fails again, or a busy predecessor is killed in production |
| bug-342 | MOP | KEEP (close) | memory path | `handoff.default_memory_dir` (`handoff.py:54`) still carries its own slug rule; the copies agree today, a split would move the memory dir | - |
| bug-432 | MOP | WITHDRAW | never reproduced | the row: "no live instance found" | a repo-reading test escapes the census in an idiom it misses |
| bug-491 | MOP | WITHDRAW | covered | Claude Code teammate delivery, not code; the operating rules and ch-builder overlay say SendMessage the report before going idle | a teammate report is lost (not delayed) |
| bug-494 | MOP | WITHDRAW | covered | remedied by hand (`9dac86e1`, `d83d1afa`); the lead's rule: an amendment in a clone is a commit | an uncommitted brief amendment is lost again |
| bug-496 | MOP | WITHDRAW | covered | one breach; the rule is in briefs and the ch-builder overlay, and a second breach is BULLSHIT at the next ch-bsd pass (L380 (1)) | a second `find /` by an agent |
| bug-534 | MOP | FIXED | fix on master (`ff6ead98`) | `hooks.py:372-378`: both `curator status` entries go through `_counted` (24.6 R8); the installed `.claude/settings.json` wraps it with a counted failure line, no `\|\| true` | - |
| bug-540 | MOP | WITHDRAW | never reproduced | `test_watch.py::test_run_watcher_picks_up_new_file` is not among full-0930's failures; seen under a pegged `fseventsd` | it fails with `fseventsd` at normal CPU |
| bug-546 | MOP | WITHDRAW | no live consequence | the probe `3e321832` showed both checks fire today; only the committed plant is missing | the exemption filter or stale-entry assert is edited, or either is found not to fire |
| bug-547 | MOP | WITHDRAW | covered | Claude Code handback behaviour, not code; the nested-reader practice (answer to a named file) holds it | a nested reader's answer is lost after the file practice is used |
| bug-573 | MOP | WITHDRAW | covered | Claude Code mailbox delivery between lead turns, not code; L427's watch and short lead turns hold it (bug-487) | a teammate report never arrives, or the watch misses an idle agent with a committed summary |

{#table-rows}

## Counts {#counts}

100 items: **WITHDRAW 46**, **KEEP 50**, **FIXED 4** (208, 489, 512, 534: closes with a sha on
master, the lead's). Of the KEEPs, 5 are `recurring` (103, 233, 448, 492, 548). {#counts-verdict}

WITHDRAW by ground: no live consequence 18 (207, 250, 542, 189, 438, 443, 444, 151, 153, 154,
235, 238, 355, 507, 604, 612, 611, 546); never reproduced 11 (125, 188, 321, 490, 593, 339, 610,
286, 328, 432, 540); covered 7 (480, 446, 491, 494, 496, 547, 573); cosmetic 6 (532, 533, 545,
356, 152, 232); cost > saves 4 (439, 346, 447, 513); code gone 0. By place: 35 of the 86
fix-group items, 11 of the 14 mop-up rows. {#counts-ground}

## Groups that change {#groups}

- **Dissolved:** G2 (all three withdrawn), G15 (339 withdrawn; 322 moves), G6 (all four), G10 (189, 490 withdrawn; 489, 512
  fixed; 493 moves), G13 (all five withdrawn), G16 (all four), G19 (355 withdrawn; 354 moves),
  G24b (both withdrawn), G21 (513 withdrawn; 485 moves).
- **Moves:** bug-493 (practices.py's second supersedes mapper, the red gate test) joins **G8**
  (O4: 488, 548, 493). bug-354 joins **G3** (O1, memory path: 261, 320, 343, 463, 354; 208 is
  fixed). bug-485 joins **G22** (O2: 505, 508, 595, 485). bug-322 joins **G24a** (hub: 608,
  322). bug-492 leaves G14 for 0930-CF1, as the addendum already says.
- **Shrink but stand:** G1 (096, 203, 210, 226), G11a (453, 454, 455, 469), G11b (486, 596;
  merging into G11a would make 6, over the 5-row cap), G14 (448, 592, 599), and G18 (234 alone; O6
  has no other group left).
- **Unchanged:** G4, G5, G9, G12, G20, G23, G25.
- **The mop-up:** 327 and 342 stay; FIXED 534 closes. {#groups-list}

## Close calls for the lead {#close-calls}

- **KEEP, unsure:** bug-203 (whether the reader `purge_path` falls to refuses or writes a
  private copy was not read; if it refuses loudly, the row is a withdraw on no live caller of
  `sync -i`); bug-226 (whether bug-135's replica fix covers reingest's probe); bug-595 (a store
  integrity risk, never seen, rename unused since November); bug-342 (two agreeing copies of the
  memory-dir slug rule; a tiny fix).
- **WITHDRAW, near the line:** bug-439 and bug-346 (gate and ledger tooling; one sighting
  each); bug-444 (silent CLAUDE.md corruption in a consumer, no live instance); bug-513 (a
  check's reach); bug-593 (counted, cause unknown); bug-545 (stray logs could ride bug-320's
  `git add -A`); bug-604, bug-610, bug-611, bug-612 (6d's new bus and wake rows, a day old,
  none seen live). bug-153 is on a memory path; its ground is no live instance, not cost.
- **FIXED, not withdrawn:** 208, 489, 512, 534 want `fixed <sha>` (`168be0db`, `90e07f84`,
  `90e07f84`, `ff6ead98`) under the registry's closing rule, not `withdrawn`. {#close-list}

## Self-audit {#self-audit}

- **SA-1 real:** every WITHDRAW and FIXED was checked at the base, not from the row's text:
  for example `gen-cli-tree.py --check` -> `ok: docs sections match their render` (512);
  `git merge-base --is-ancestor 168be0db 0f8b45a0` -> true (208); full-0930.log's 12 FAILED
  lines read for 490, 339, 328, 540, 493; `cli.log` counts for 151-154, 235, 238, 612, 595;
  the registry roots walked for 438, 443, 444. Rows whose withdrawal rests on the row's own
  words (610 "no known state", 432 "no live instance") say so.
- **SA-10 power:** N/A: no test was written (a read-only triage, `kind: change`).
- **SA-8 handoff:** each WITHDRAW names its reopen observable in the table; the registry edits
  are the lead's (brief `#artifact`). {#self-audit-body}
