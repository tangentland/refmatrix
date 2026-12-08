---
gmd: "0.2"
id: pop/queue/nt
title: "POP row nt: The nightly full suite"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# The nightly full suite {#nt}

order: 140
item: **The nightly full suite** (L559 (3))
state: **live** since 2026-12-07 (chg-nightly `dae3d69f`, in the cut `822fe07e`; the user's go): LaunchAgent `com.refmatrix.nightly-suite` at 02:00, slot rmxtest3 on the mini, `~/.venv-nightly` (duckdb 1.5.3, httpx 0.28.1). **First run** (kickstarted, master `7a378697`; `workflow/review-output/nightly/2026-12-07.md`): 887 failed, 3 errors, 6,616 passed in 1 h 44 m, nearly all one cause: `install-hooks` refused the bsd-pass gate's inject unit (its checklist 2,019 B against 2,000 B), so every fixture that compiles units failed; bsd-0931 B1's cut shortened it before the cut (`d19f0623`, 2,019 → 1,910 B), and the units-compile commit check now refuses such a unit; 0.93.1's suite does not show it; **next:** the 02:00 run on `master`, the first comparable baseline
release: live, 02:00 nightly; in 0.93.1
refs: L559
