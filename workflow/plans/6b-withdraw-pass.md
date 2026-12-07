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

## Frozen scope {#scope}

The list judged, frozen from `workflow/plans/6b-triage.md` at base `0f8b45a0`: every row of
`#fg-table` (G1 to G23; bug-250 joins G1 by the addendum), G24a, G24b, G25's three audit items,
and the 14 rows placed `MOP 0.99.x` in `#residue`. {#scope-body}

| row | group |
|---|---|
| bug-096 | G1 |
| bug-203 | G1 |
| bug-207 | G1 |
| bug-210 | G1 |
| bug-226 | G1 |
| bug-250 | G1 |
| bug-125 | G2 |
| bug-188 | G2 |
| bug-321 | G2 |
| bug-208 | G3 |
| bug-261 | G3 |
| bug-320 | G3 |
| bug-343 | G3 |
| bug-463 | G3 |
| bug-103 | G4 |
| bug-104 | G4 |
| bug-233 | G4 |
| bug-538 | G5 |
| bug-603 | G5 |
| bug-532 | G6 |
| bug-533 | G6 |
| bug-542 | G6 |
| bug-545 | G6 |
| bug-480 | G8 |
| bug-488 | G8 |
| bug-548 | G8 |
| bug-397 | G9 |
| bug-590 | G9 |
| bug-189 | G10 |
| bug-489 | G10 |
| bug-490 | G10 |
| bug-493 | G10 |
| bug-512 | G10 |
| bug-439 | G11a |
| bug-453 | G11a |
| bug-454 | G11a |
| bug-455 | G11a |
| bug-469 | G11a |
| bug-346 | G11b |
| bug-446 | G11b |
| bug-486 | G11b |
| bug-596 | G11b |
| bug-402 | G12 |
| bug-440 | G12 |
| bug-356 | G13 |
| bug-438 | G13 |
| bug-443 | G13 |
| bug-444 | G13 |
| bug-447 | G13 |
| bug-448 | G14 |
| bug-492 | G14 |
| bug-592 | G14 |
| bug-593 | G14 |
| bug-599 | G14 |
| bug-322 | G15 |
| bug-339 | G15 |
| bug-151 | G16 |
| bug-152 | G16 |
| bug-153 | G16 |
| bug-154 | G16 |
| bug-234 | G18 |
| bug-235 | G18 |
| bug-238 | G18 |
| bug-354 | G19 |
| bug-355 | G19 |
| bug-449 | G20 |
| bug-543 | G20 |
| bug-582 | G20 |
| bug-583 | G20 |
| bug-585 | G20 |
| bug-485 | G21 |
| bug-513 | G21 |
| bug-505 | G22 |
| bug-507 | G22 |
| bug-508 | G22 |
| bug-595 | G22 |
| bug-371 | G23 |
| bug-468 | G23 |
| bug-604 | G24a |
| bug-608 | G24a |
| bug-612 | G24a |
| bug-610 | G24b |
| bug-611 | G24b |
| bug-232 | MOP 0.99.x |
| bug-286 | MOP 0.99.x |
| bug-327 | MOP 0.99.x |
| bug-328 | MOP 0.99.x |
| bug-342 | MOP 0.99.x |
| bug-432 | MOP 0.99.x |
| bug-491 | MOP 0.99.x |
| bug-494 | MOP 0.99.x |
| bug-496 | MOP 0.99.x |
| bug-534 | MOP 0.99.x |
| bug-540 | MOP 0.99.x |
| bug-546 | MOP 0.99.x |
| bug-547 | MOP 0.99.x |
| bug-573 | MOP 0.99.x |
| G25 L4 (project stores) | G25 |
| G25 L5 (viascope, cliquedb) | G25 |
| G25 L6 (strays, empty session registrations, prep_prolific) | G25 |

{#scope-table}
