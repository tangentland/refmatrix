---
gmd: "0.1"
id: mod-probe-batch8-results
title: "Plan-24 mod probes, batch 8 (2026-12-06): 24.6's AC-9 through the engine on green-246, and the mod-guard install gap (bug-562)"
tags: [eval, probe, mod, plan-24]
metadata:
  node_type: measurement
  created: 2026-12-06
---

# Plan-24 mod probes, batch 8 (2026-12-06) {#root}

rel: evidence-for -> [[task-24.6-context-and-observation#ac-9]]
rel: derives-from -> [[mod-probe-batch7-results]]

Claude Code 2.1.337, the lead, for 24.6's AC-9. The code is green-246 `594ab696` with the
lead's test edit (clone `lead-246` `8379cf94`): its `mod/` by `--plugin-dir`, and its `src/`
run from the dev interpreter (`.venv-eval`, `PYTHONPATH` on the clone) as a standalone daemon
(`rmx daemon start --standalone --no-detach`) over a throwaway store made by `rmx init` in a
scratch git project. The session ran with `REFMATRIX_ROOT` at that store and `RMX_HOME` at a
scratch dir (only for that process), `--setting-sources project`, under the lead's login. The
prompt: one Bash call, then the project agent `ac9sub` (`mods/ac9sub.agent.txt`, one Bash
call) in the foreground. Ring events are in `logs/run<n>-ring.jsonl`. {#method}

| run | hooks | ring events of the session | reading |
|---|---|---|---|
| 1 | `rmx init`'s hooks, no `mod_guard` | `input`, `tool` ×3, `say`, none with `tool`, `cwd` or `origin` | the shell hooks (the deployed 0.91.0 on PATH) wrote them; with no class recorded the mod works none (24.6 C8) |
| 2 | `install-hooks --apply --mod-guard prompt,tool,stop,rules` over run 1's hooks | `input` ×2, `say` ×2, `Agent` ×2 (one with `origin`), Bash without `origin` | **both transports ran:** the apply printed `skip .claude/settings.json (already has rmx hooks; pass --force to replace)` but recorded `flags.mod_guard`, so the shell entries had no guard (`logs/guard-counts.txt`: 0 `RMX_MOD_LIVE`) while the mod worked every class (bug-562) |
| 3 | the same apply on a fresh `settings.json` (10 guarded entries) | `input`; Bash `origin: parent`; `Agent` `origin: parent` (twice: the first call was denied once by the mod's rules gate, `dispatch-red-green-gate`, and retried); the subagent's Bash `origin: agent:a693f331b989e56a3`; `say` | **AC-9 holds:** one prompt, one tool call and one subagent tool call each left one ring event under the session id, from the mod alone |

{#results}

**What it means.** AC-9 passes on green-246's code when the guard is rendered. The install
path that records `mod_guard` without rendering the guard is a defect in R7's install step
(bug-562), sent to green-246 as amendment A2: the flag and the guarded entries land together
or not at all. At the deploy, each fleet repo's `--apply --mod-guard` is read for a skipped
settings write. {#meaning}
