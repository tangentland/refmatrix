---
gmd: "0.2"
id: bullshit/findings/i1d-r1-s2
title: "ch-bsd finding i1d-r1-S2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1d-r1-S2 {#i1d-r1-s2}

order: 1430
report: [[bsd-i1d-r1-cea912ae]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: the packaged ch-bsd template points at a bsd-pass preload it has no `skills:` line for; D7 keeps `skills:` out of packaged cores
outcome: upheld
evidence: closed `21368f52`: this tree composed with `--roster all`; the installed `.claude/agents/ch-bsd.md` carries `skills: [bsd-pass, self-audit, lane-verify, ch-bsd-local]` (H1.c1 AC-6, L331)
closed: 2026-11-29
