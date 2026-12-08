---
gmd: "0.2"
id: pop/queue/wh
title: "POP row wh: Where a bug was seen"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# Where a bug was seen {#wh}

order: 180
item: **Where a bug was seen** (L578, L579, L582, L583, L584): each registry site as `` `<sha>:<path>:<line>` (`<qualname>`) "<line text>" ``, an optional sibling `pattern: /<regex>/`, the root cause `introduced by <sha>`
state: **ruled** (L578, L579, L582, L583, L584); the prose rule live now (`.claude/rules/bug-registry.md`, the registry's `#new`, ch-bsd's overlay); **measured** (meas-loc, merged 2026-12-07, [[locator-forms-2026-12-07#for-bug-site]]): build the literal, then the structural address (L1 then L2 re-find 455 of 458 surviving lines, never wrong on one); fingerprints optional, a scored candidate only; no `git log -L`, no MinHash sibling finder (a site's qualname already links the pairs it finds); in 0.94.0 `scripts/bug-site.py <path>:<line>` prints a whole site with L1 and L2 (L1's run grows around the site, not only down), the tidy refuses a new row with no site and proves each line text and pattern at its sha, a sweep lists open rows whose literal matches nothing as L577 withdraw candidates (an L2 hit there reads "changed, candidate", never a located site), and its spec **approved** ([[task-wh-bug-site]], arch-wh `382a0e82`, Q1-Q9 (a), the lead's A1; built after 35.0 merges) takes `introduced by` as a `[[commit:]]` edge; site edges wait for 36.9's `[[code:]]`
release: 0.94.0, with 35.0
refs: L578, L579, L582, L583, L584, L575, L577
