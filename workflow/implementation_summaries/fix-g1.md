---
gmd: "0.1"
id: fix-g1-summary
title: "Fix group G1 (bug-096): rmx reingest exits 1 on a failed step, and its siblings"
tags: [task, bug-fix, fix-group, cli, bookkeeping]
metadata:
  node_type: summary
  kind: bug fix
  created: 2026-12-08
---

# Fix group G1: bug-096 {#root}

rel: implements -> [[agent-brief-green-350]]
rel: evidence-for -> [[bug_registry#bug-096]]

Branch `fix-g1` (from master `d8c82e32`), fix `7220124b`. `kind: bug fix`: one agent, no red
run; the registry symptom (`reingest done — 4/6 steps ok`, exit 0) is the evidence. {#lead}

## Orient {#orient}

- Memory: `rmx-master memory search "reingest exit code failed step"`: no matches.
- Registry: the `exit-code` tag holds bug-096 only; family `silent-failure`.
- Context: `reingest` (`cli/__init__.py`), its `step()` helper, and the commands it invokes.
  {#orient-body}

## The change {#change}

- **`rmx reingest`:** after the ✓/✗ list and the coverage lines, one `Error: reingest: <k> of
  <n> step(s) failed: <label> (<detail>); …` on stderr and exit 1 when any step failed. A pass
  that ends in a non-zero `SystemExit` / `click.exceptions.Exit` is a failed step too (before,
  it escaped `step()` and aborted the run).
- **Census of siblings (SA-3)**, every command that runs steps and prints a done or summary
  line:
  - `rmx session ingest` (reingest's step 3) printed `raw link FAILED` and exited 0: it now
    indexes the cards, then exits 1 naming each failed link.
  - `rmx sync --stale` stopped mid-batch (daemon gone or op failed) with a yellow line and exit
    0, and swallowed an enqueue failure (`except Exception: pass`): it now exits 1 with one
    `Error:` naming where it stopped and whether the rest was enqueued.
  - `rmx sync` and `rmx ingest`: already exit 1 on a refused or failed pass (`raise_if_refused`,
    `gmd_pass_failure_message`). `rmx ingest-gmd`: exits 1 on a refusal. `rmx partition audit`:
    already exits 1 on an error or skipped store. No change.
  {#change-body}

## Test and run {#test}

`tests/test_reingest.py::test_reingest_exits_1_naming_each_failed_step`, through the CLI: a
throwaway project whose HOME has no `~/.claude/projects/<slug>`, so the sessions pass fails for
real (its own `ClickException`); nothing is patched. The other steps succeed; exit 1, one
`Error: reingest:` line naming `3/5 sessions`. It runs in process with no daemon, as the file's
other tests do: the failing step is deterministic without one, where a held writer or a busy
job needs timing. Probe by hand on a throwaway project first: `rc=1`, `Error: reingest: 1 of 4
step(s) failed: 3/5 sessions (no Claude Code project dir for …)`.

- `fix-g1-7220124b` (mini; `test_reingest.py`, `test_session_cli.py`,
  `test_session_raw_link.py`, `test_derive_coverage.py`): 49 passed. {#test-body}

The guarded run (green-350, reported by message; L608): `fix-g1-guards-7220124b` (mini, `LANE_GUARDS=1`,
142 guards) at `7220124b`: 1 failed, 969 passed, 1 xfailed in 1,003 s; the one failure is
bug-701's guard (`handoff.py:1982`), red at this branch's base and fixed on master by `8896a0d0`. {#test-guarded}

## Self-audit {#self-audit}

```
SA-1 real:     rmx reingest --no-embed --no-semantic on a throwaway project, fresh HOME
               -> rc=1; "Error: reingest: 1 of 4 step(s) failed: 3/5 sessions (...)"
SA-10 power:   kind: bug fix, no red run; the test asserts exit 1 and the named step, which
               the pre-fix code (exit 0, no Error: line) cannot pass
SA-8 handoff:  open, for the lead: the sync --stale and session link legs have no new test (a dying daemon
               mid-batch and a failed hard link need fault timing or a second filesystem)
```

{#self-audit-body}
