---
gmd: "0.1"
id: agent-brief-green-h1c1
title: "GREEN brief: task-H1.c1 composition; the lead's rulings on RED's traps (L281)"
tags: [agent-brief, green, h1c1, composition, templates]
metadata:
  node_type: brief
  created: 2026-11-26
---

# GREEN: H1.c1 composition {#root}

rel: implements -> [[task-H1.c-composition-and-detection]]
rel: depends-on -> [[agent-brief-red-wave-1126]]

You are the GREEN implementer for H1.c1, which is AC-1 to AC-10 of
[[task-H1.c-composition-and-detection]]. Read the spec's H1.c1 part with every anchor it
cites. Then read RED's tests at `9250a5c2` and RED's notes
`workflow/review-output/task-H1.c1-red-notes.md` (`#traps`, the E-line table, the mutation
table), at `68a0f16c` in the clone. Change `src/` so that RED's 56 failing tests pass. Write
no tests, and edit none of RED's. If a test looks wrong, stop and report it, with the reason.
{#role}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-green-h1c1`, cloned from `refmatrix-red-h1c1`.
  Never write in the RED clone. Use branch `task-H1.c1-composition` at `68a0f16c`.
- **Base:** RED's base `eb151bd7` predates H1.b's merge. First merge dev `master` (fetch from
  `/Users/tholley/claude_tools/refmatrix`, which holds H1.b merged at `de9a610a`). Then re-run
  RED's 5 files on the lane at the merge sha: the same 56 must fail for their named reason.
- **I1.c's `tdd` pack (L281 T1):** a practice is known when `templates/practices/<name>/`
  exists, and `tdd` gets no special case. The pack is I1.c's, built by green-i1c in
  `/Volumes/littlebig/refmatrix-green-i1c`. When the lead says green-i1c has committed it,
  merge that commit to run the `--roster all` cases. Until then, those cases stay red for that
  reason alone. Before ch-bsd, the branch rebases onto I1.c's merge.
- **Rules:**
  - Commit at natural points. Never push.
  - Every live store is read-only to you; use the `scripts/rmx-master` read verbs.
  - Never `find /`. Never export `REFMATRIX_ROOT`.
- **Tests:** only `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh` (six slots,
  shared with three other tracks), on a committed sha, with a deadline on every wait. Read the
  lane log yourself.
- **bug-297:** `test_gmd_lint_requires_version` fails on every slot for environmental
  reasons. Compare its E lines against master.

{#where-body}

## Lead rulings on RED's traps (L281, binding) {#rulings}

- **T1:** as above.
- **T3:** a bare `--roster` name that is both an agent and a command selects both.
- **T4:** you choose how `all` is recorded. `rmx init` and `--apply --roster all` must write
  byte-identical files (AC-10). State the choice in the summary.
- **T11:** `requires` means the base stack is selected, by detection or by choice
  (`test_detection[framework-without-base]`).
- **T13:** keep `init_agents.install_agents` and `install_commands` as thin callers of the
  composition path, with no second copy loop. The existing tests stay as they are.
- **T2, T5-T10, T12, T14-T16:** as RED pinned them.
- **The mutation run is the proof.** Most AC-2 to AC-7 cases fail at RED on
  `No such option: --roster`, before their own assertions run. So the mutation run on your
  `src/` is what shows each assertion can fail.

{#rulings-body}

## Verify, mutations, summary {#verify}

1. **Verify set:**
   - RED's 5 files;
   - every test file that imports a module you change (list them by grep);
   - the nine repo guards;
   - `./scripts/lint-gmd.sh`, at 0 errors.
2. **Mutations:** the spec's M1-M11 and RED's O1-O11, each applied alone to your `src/`. Each
   must FAIL its named test, not hang. Record any survivor and stop. Restore with
   `git checkout` in its own command, and clear `__pycache__` after the batch.
3. **Real run:** in a sandbox project, run `rmx init`, then `install-hooks --apply --roster`
   with two agents, then `--check`. Paste the output and one installed agent's frontmatter.
4. **Summary:** write `workflow/implementation_summaries/task-H1.c1-composition.md` (GMD): the
   changes, the lanes, the mutation table, the real run and the self-audit. Report the shas
   and the counts to the lead as text.

{#verify-body}
