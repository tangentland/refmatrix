---
gmd: "0.2"
id: pop/standalone/linked-readonly-store
title: "POP standalone task: task-linked-readonly-store"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# task-linked-readonly-store {#linked-readonly-store}

order: 90
task: [[task-linked-readonly-store]]
status: drafting
what-it-is: A `.refmatrix` symlink in a clone makes a linked, read-only store (Q16 a); usage is measured first (queue review D2)
where: retire (6b triage, approved L576): subagents read through `scripts/rmx-master` and the read-only mod tools
evidence: L88, L106, L128
