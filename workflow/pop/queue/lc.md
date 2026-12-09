---
gmd: "0.2"
id: pop/queue/lc
title: "POP row lc: Lessons become checks at the action"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# Lessons become checks at the action {#lc}

order: 190
item: **Lessons become checks at the action** (L580)
state: **ruled** (L580); **bug-488's fix in (L590):** at the lane limit only a further lane start is denied, one builder; a teammate cannot stop while its own background task runs (bug-487 prevented, not only detected); the post-compaction hook arms the idle watch itself; `pop-in-commit` also requires the named POP row to change; **merged** (chg-lc `04ecf0ae`, kind: change; runs 72, 12, 40 passed); items 2 and A1 act only once deployed (bug-492's class); at 0.94.0's deploy the lead supersedes memory `feedback_runner_lane_limit_plus_one` (brief item 8 is 2.3.2) and closes bug-488; bug-680's fix merged (`1d8cf7c6`, bsd-350 A3 GO); chg-lc's `template-versions` check (bug-635's class guard) is ready at `1a91dbe0` on `fix-680` (680-B2 fixed `d7b17d95`, bsd-350's confirm; M4 folded `c5f8994a`) and merges in the deploy step (680-B1); next: the deploy
release: 0.94.0
refs: L580, bug-487, L590
