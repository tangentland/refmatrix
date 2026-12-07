---
gmd: "0.1"
id: mod-probe-batch9-results
title: "Plan-24 mod probes, batch 9 (2026-12-06): row 6d's gate, a mod's $.prompt.submit wakes an idle session and enters a running turn, on Claude Code 2.1.337"
tags: [eval, probe, mod, bus, wake]
metadata:
  node_type: measurement
  created: 2026-12-06
---

# Plan-24 mod probes, batch 9 (2026-12-06) {#root}

rel: evidence-for -> [[plan-of-plans#queue]]
rel: derives-from -> [[mod-probe-batch7-results]]

Claude Code 2.1.337, the lead, for POP row 6d (the bus wake, L527). `mods/rp11` sets a timer at
`session.start`: **W1**, `$.prompt.submit({ text })` (wait for idle, the default) 20 s later;
and on a prompt that says `RUN-LONG`, **W2**, `$.prompt.submit({ text, wait: false })` 8 s
into that turn, while the model is inside a Bash call. It logs `prompt.submit` (origin, wait),
`turn.start` / `turn.complete` (turn ids) and each submit's begin and resolve, nothing the model
wrote. Run 1 interactive in `tmux`, run 2 headless (`-p`); each in a scratch project under the
lead's login, the mod by `--plugin-dir`, `--setting-sources project`, a clean environment (`env
-i`, so the user's `CLAUDE_CODE_PLUGIN_DIRS` and the rmx mod were not loaded), model Haiku 5.5.
{#method}

| row | fact | result | evidence |
|---|---|---|---|
| W1, interactive | a timer's `$.prompt.submit` with the session idle | **yes: it wakes the session.** The turn started 23 ms after the call, shown as "Prompt from the rp11 plugin", and the model answered it | `logs/interactive-rp11.log` 07:15:27 |
| W1, headless | the same call while the `-p` turn is still running | **queued, then run:** it resolved when the turn completed and ran as a turn of its own before `session.end` | `logs/headless-rp11.log` 07:18:27-30 |
| W2, interactive | `wait: false` while a tool call is under way | **enters the running turn at its next step:** it resolved 12.7 s later, once the call under way returned; no new `turn.start`; the model answered it inside that turn and went on | `logs/interactive-rp11.log` 07:17:47-07:18:29 |
| W2, headless | the same during a 20 s `ping` | **the same:** it resolved 12.9 s later, when the ping returned; one turn; the output carries the wake's answer before the turn's own | `logs/headless-rp11.log` 07:18:15-29 |
| W2 on an idle session | `wait: false` with no turn running (run 1's first try: the session's own hook refused `sleep 25`, so the turn had ended) | it starts a turn of its own, as W1 does | `logs/interactive-rp11.log` 07:16:01 |

{#results}

**Caveats.** In run 1's second try the session's auto-mode classifier gave no verdict, so the
`ping` never ran; the call was under way (the check) when W2 entered, which is the row's fact. A
wake interrupts nothing: it waits for the tool call under way, however long, as the API says
(`wait: false` "interrupts nothing"). {#caveat}

**What it means for row 6d.** The R1 gate holds: a bus message reaching the mod can wake an
idle session (`$.prompt.submit`, wait for idle) or reach a running turn at its next step (`wait:
false`), interactive and headless. The prompt arrives framed as the plugin's ("Prompt from the
rmx plugin"), so no `asUser` is needed. **The submitting mod's own `prompt.submit` hook did not
hear its submits** (no `prompt.submit` line for W1 or W2 in either log; other plugins' hooks do,
per the API, with `origin: { kind: 'plugin' }`): rmx's own prompt hook (scan, recall, the input
observe) does not run on a wake, and loop control cannot rely on that hook seeing it. Whether
a session can be woken from outside depends on the mod learning of the message (a long poll or a
timer), which is the spec's to decide. {#meaning}
