---
gmd: "0.1"
id: confirm-0920-8b7539ce
title: "ch-bsd confirm pass on 0920-B1..B3 at 8b7539ce (before 0.92.0's cut): GO, B1-B3 fixed, 2 SKETCHY, 2 MEH caused by the fixes"
tags: [ch-bsd, confirm, release, report]
metadata:
  node_type: report
  created: 2026-12-06
---

# confirm-0920: the confirm pass on 0920-B1..B3 {#root}

rel: evidence-for -> [[bsd-0920-52846c49]]

Agent confirm-0920 (brief `workflow/agents/confirm-0920.md`), 2026-12-06, at master `8b7539ce`.
Verdict **GO for the cut**: B1, B2 and B3 fixed; no new BULLSHIT; the fixes caused 2 SKETCHY and
2 MEH, none of which holds (bsd-pass `#confirm`). Lane runs on `rmxtest4`: `confirm0920-head-probe`
(110 passed, 1 xfailed; 151 TS with 3 scratch probe tests), `confirm0920-m7` (8 failed, 36 passed:
the cap tests fail at M7 re-applied to HEAD), `confirm0920-o1` (mutant O1 not caught). Scratch
branches `confirm-0920-m7`, `confirm-0920-ts`, never merged. {#summary}

- **B1 fixed** (`f036c1ec`, A2 `529878bf`): `rmx verb run rmx_rules_fire` in a throwaway
  project denies call 1 and returns brief-gate's 1,857 B on call 2 with the ledger `injected`;
  the real bodies fed to the mod: a busy daemon's deny denies, the deadline's context reaches
  `tool.call`'s result whole, a live daemon gives the same text and spawns nothing. The engine
  contract fits (`tool.check` fires inside `tool.call`'s `next`). bsd-0920's doc lines are fixed. {#b1}
- **B2 fixed** (`46320dd9`, `a89572c8`): each entry keeps its store (`route.ts:243`), replay
  sends only the session's store's (`outbox.ts:125-128`, `:186`), every save is `update` with
  `ifVersion`; replay removes what it sent by key inside `update`; bug-567's fallback is
  `observe.ts:83-88`. No rmx outbox exists in any plugin store on this machine. {#b2}
- **B3 fixed** (`f036c1ec`, bug-574 `7bcf6f1a`): the cap tests fail at M7 (`the overflow line is
  809 B, over its 512 B cap`); `rmx rules check` in sandbox merges fails the 24.6 line and passes
  one naming its killing test. {#b3}

**Caused by the fixes (bug rows):** S1 bug-576 (the survivor check reads neither notes staged in
the merge commit nor the plural `survive`); S2 bug-577 (no test fails when replay's save drops
`ifVersion`: mutant O1 lived; green-0920o's summary overstates its row-4 pin, corrected); M1
bug-578 (`attachContext` adds `context` to a `{deny}` answer); M2 bug-579 (the `rules.ts` header
says "never dropped unsaid" while `hold` says only the first overflow drop). **Seen, pre-existing:**
bug-580 (the rules leg allows on `TransportUndialable` and a daemon `VerbAbsentError` though the
daemon-free path could decide), bug-581 (the outbox caps count every store's entries). {#findings}

OPEN.md: 0920-B1, B2, B3 close at the release commit (fix shas ancestors of `8b7539ce`). {#open}
