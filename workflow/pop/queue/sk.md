---
gmd: "0.2"
id: pop/queue/sk
title: "POP row sk: Teammates get their skills"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# Teammates get their skills {#sk}

order: 160
item: **Teammates get their skills** (bug-642)
state: **in 0.93.1** (the user's pull-in, L573; merged `3fd2ad76`: fix-642 `d67b4ea8`, code `21cf7649`, fix-642-d 273 passed at `ff29be44`): every generated definition names each preloaded skill to read when its body is missing; a core with skills and no marker is refused
release: 0.93.1
refs: bug-642, L562, L573
