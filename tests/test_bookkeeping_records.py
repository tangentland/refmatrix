"""Task 35.3 (plan-35, L546): POP, open-findings and release rows as record files, their tables
rendered as GMD 0.2 views, their readers on the records
(`workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.3-records-and-views.md` `#red`).

RED (red-353, 2026-12-08). Every test drives a user's entry point: the migration's CLI
(`scripts/records-migrate.py --root`), `scripts/lint-gmd.sh` and the commit gate's
`scripts/checks/gmd-lint.sh` on a gate tree built by `tests/gmd_gate_tree.py`, and
`bsd-tally.py` and `pop-drift.py` run as scripts on a scratch tree that carries `tools/gmd/`.
Views are written by `tools/gmd/gmd view render`, never by hand; a record edit is
`tools/gmd/gmd attr set`. R3, R4, G1 and G2 are states of
`tests/test_instruction_checks.py::test_builtin`; R8 and G3 are in
`tests/test_memory_brief_cli.py`.

The migration's fixtures are real rows, verbatim, as the spec read them (`0b56bc61`): the four
rows that hold `\\|` (i1c-r4-B1 as the lead escaped it at `db67c73e`, amendment A1 (3)),
an uppercase finding id, bold items, wikilinks and inline code in cells, a `level` column,
`[[#post-mod]]`, `[[#plans]]` and `[[#decisions]]` cells, standalone `[[task-…]]` and
`(G22)` cells, `**0.94.0**` and `Row 7's releases`, both release tables, and the CLOSED row out
of date order (t04-r1-S1). No real row has an empty cell, so queue row 35's `release` cell is
blanked (the one edit to a real row). Cells are compared as tuples, read as GFM reads them: an
unescaped `|` splits a cell, inside inline code too, and `\\|` reads as `|` (A1 (3)); a row whose
unescaped `|` sits in a code span has too many cells, and the migration refuses it (R2).
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from tests import gmd_gate_tree

REPO = Path(__file__).resolve().parents[1]
GMD = REPO / "tools" / "gmd" / "gmd"
LINT = REPO / "tools" / "gmd" / "lint.py"
MIGRATE = REPO / "scripts" / "records-migrate.py"

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}


# ---- helpers ----------------------------------------------------------------------------------

def _run(args, *, cwd: "Path | None" = None, env: "dict | None" = None,
         timeout: float = 300) -> subprocess.CompletedProcess:
    return subprocess.run([str(a) for a in args], cwd=cwd, env=env, capture_output=True,
                          text=True, timeout=timeout)


def _out(r: subprocess.CompletedProcess) -> str:
    return r.stdout + r.stderr


def _gmd(*args, cwd: "Path | None" = None) -> subprocess.CompletedProcess:
    """The toolkit's dispatcher, as a user runs it."""
    return _run(["bash", GMD, *args], cwd=cwd)


def _put(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _repo_dir(base: Path) -> Path:
    """A scratch dir that is its own repo root for lint (an empty `.git` marker)."""
    base.mkdir(parents=True, exist_ok=True)
    (base / ".git").mkdir(exist_ok=True)
    return base


def _with_toolkit(root: Path, *scripts: str) -> None:
    """This checkout's `tools/gmd/` and the named `scripts/` files into a scratch tree: a
    script finds the vendored linter beside itself, as in the checkout."""
    shutil.copytree(REPO / "tools" / "gmd", root / "tools" / "gmd")
    for s in scripts:
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / "scripts" / s, root / "scripts" / s)


def _load_lint():
    spec = importlib.util.spec_from_file_location("_t353_lint", LINT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_t353_lint"] = mod
    spec.loader.exec_module(mod)
    return mod


def _snap(root: Path) -> dict:
    """Every file's bytes under a scratch root, `.git` and `__pycache__` aside (a script that
    imports the vendored linter by path compiles it there: not a write the tests judge)."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and not {".git", "__pycache__"} & set(p.relative_to(root).parts)}


def _record(doc_id: str, anchor: str, title: str, attrs, node_type: str) -> str:
    """A 0.2 record: one H1 carrying the anchor, its attribute block after a blank line."""
    body = "".join(f"{k}: {v}\n" for k, v in attrs)
    return (f'---\ngmd: "0.2"\nid: {doc_id}\ntitle: "{title}"\ntags: [{node_type}]\n'
            f"metadata:\n  node_type: {node_type}\n---\n\n# {title} {{#{anchor}}}\n\n{body}")


def _view_doc(doc_id: str, title: str, body: str) -> str:
    return (f'---\ngmd: "0.2"\nid: {doc_id}\ntitle: "{title}"\ntags: [t]\n---\n\n'
            f"# {title} {{#root}}\n\n{body}")


def _marker(params: str) -> str:
    return f"<!-- gmd:view {params} -->\n<!-- gmd:view-end -->\n"


# 35.3 D2's findings views, verbatim.
OPEN_VIEW = ('from=findings/ where=!outcome cols=@title,report,severity,question,prior,reach,'
             'class,finding,consequence,owner,opened head="id,report,level,question,prior,reach,'
             'class,finding (one line),consequence,owner / next,opened" sort=opened,order,@anchor')
CLOSED_VIEW = ('from=findings/ where=outcome cols=@title,report,severity,question,prior,reach,'
               'class,finding,outcome,evidence,closed head="id,report,level,question,prior,reach,'
               'class,finding (one line),outcome,evidence,closed" sort=closed,order,@anchor')


def _cells(line: str, *, unescape: bool = True) -> tuple:
    """A table row's cells, as GFM reads them: an unescaped `|` splits a cell, inside inline
    code too (amendment A1 (3), the lead's option (b)); `\\|` reads as `|` when `unescape`."""
    s = line.strip()
    assert s.startswith("|") and s.endswith("|"), f"not a table row: {line[:80]}"
    parts = re.split(r"(?<!\\)\|", s[1:-1])
    return tuple((c.replace("\\|", "|") if unescape else c).strip() for c in parts)


# ---- R1, R2: the migration --------------------------------------------------------------------
#
# Real rows, verbatim, from 0b56bc61 (the spec's read): plan-of-plans.md lines 84 95-97 100,
# 157 160 180 184, 188 193 195-198; releases.md 30 33-35, 71 73 78 79; OPEN.md 30 32 43 44 46;
# CLOSED.md 28 54-56 123 128 136 152 (152, i1c-r4-B1, as escaped at db67c73e: A1 (3)). Each
# table's first line is its header.

ROWS = {
    'queue': [
        ('| # | item | state | release | refs |'),
        ('| 6b | **Bug-fix release: triage and drain the registry** (L504): every open row (189 '
         'on 2026-12-06) either folded into the scheduled item that can own it or grouped by cod'
         "e area into this release's fix groups; with row 1o (plan-33) resolved to cut overhead;"
         ' the triage also takes [[#queue-stale]] and [[#queue-quiet]] (L506) and row 3 (L507); '
         "plan-34's 34.1 and 34.2 ride it (L508); it ends with one placement table for every wai"
         'ting plan task in [[#plans]] (fold into row 7, its own release after row 7, or retire)'
         '; **its searches are bounded and one-pass (L521):** a frozen row list, each row placed'
         ' once, one hop per row, 8 tool calls per row, siblings by Family only, disjoint Family'
         " slices per agent, no prior-knowledge research; with plan-33's orphans step, bug-582, "
         'bug-583 and the two stray-looking partitions (L513) | **triage done** ([[6b-triage]], '
         'tri-6b `b7b36206`, addendum `bb96da56`): 221 rows placed, 77 in 22 fix groups, 0 unpla'
         "ced; **next:** the user's one approval of its table, with window 1's exit (row 1) and "
         "the 1m limits review, after 0.93.0's deploy; then the lead applies it; builds wait for"
         " that deploy | 0.94.0, with rows 1o, 29b and 35's first three (L510, L534, L535) | L50"
         '4-L508, L510 |'),
        ('| 6c | **Cross-project leaks: verify, then clean up** (the user, 2026-12-06: "we need '
         'to verify there are no cross project leaks and if htere are, clean them up") | **audit'
         " done** ([[cross-project-leak-audit-2026-12-06]]); L1, L2 and global's L4 cleaned; bug"
         "-584 and bug-586 are in 0.93.0 (cut); **next:** after 0.93.0's deploy, L3's cleanup (t"
         "he spec's `#cleanup`, backed up first); L4's rows in project stores, L5 and L6 are G25"
         " in 0.94.0, L5 as plan-33's orphans step ([[6b-triage#addendum]]) | bug-584, bug-586 i"
         'n 0.93.0; bug-585, 34.1 and G25 in 0.94.0; the cleanups are live steps | bug-556, bug-'
         '582..586; L513, L516 |'),
        ('| 35 | **Lean bookkeeping** (plan-35; the user, 2026-12-06: "the overhead is slowing u'
         's down and costing tokens") | 35.1-35.2 merged (POP 61.1 → 53.8 KB; handoff 5.1 → 3.4 '
         "KB); **35.0's spec approved** (L536: GMD 0.2 with `gmd-view` and branch-aware lint; ar"
         "ch-350 `30c8239d`); 35.3's and 35.4's specs being written (arch-353, arch-354; `workfl"
         'ow/agents/arch-35{3,4}.md`; 35.4 is row 1s); then the builds, first in 0.94.0, after 0'
         ".93.0's deploy | 35.0, 35.3, 35.4 in 0.94.0, first (L534); 35.5 later | [[plan-35-lean"
         '-bookkeeping]]; L523, L524, L534, L536 |'),
        ("| 7 | **The mod work, fully specced before any of it is built** (L361): D1's eleven he"
         "ld items; A1 (c) with the pane (the wake and `rmx_bus_wait` are row 6d's, in 0.93.0, L"
         '530); mod-registered agents and the `ch-` → `rmx:`/`rmx-` rename; plugin skills if the'
         'y take a local override; the `prompt.context` / `session.compact` handoff forms; agent'
         ' definitions for every role rmx dispatches, so no `general-purpose` agent is used (L36'
         "2: the prober, the builder and runner being row 4b's (L363); ch-implementer / ch-test-"
         'engineer reconciled with L355; effort by role). **A packaged lane runner** (L514): an '
         'rmx verb running a committed sha in an isolated local slot (a macOS slot user, else a '
         'scratch clone with its own HOME and TMPDIR), the alternate-host backend optional, so t'
         'he packaged test-first process runs on a fresh install. The move to the mod is one-way'
         ': breaking API and DDL changes are expected. **Measured goal (L423): the agent pulls f'
         'rom rmx** (baseline: 59 raw greps, 0 rmx retrieval calls in one session); candidates: '
         'the Read/Edit-keyed file pack, grep-keyed hits, eager tool loading; scan-prompt retire'
         "s if one beats it | specced while row 6b's release is built (after plan-24; L505), tak"
         "ing what 6b's triage routes to it (I1.g by row 3; 25.1b; 21.2 and 21.4); built after 6"
         "b and 29b (L509), beside plan-34's later slices (L508) | 0.96.0 (the mod work) | L361,"
         ' L362, L505, L508, L509 |'),
    ],
    'plans': [
        ('| # | plan | status | what remains | where | evidence |'),
        ('| 7 | [[plan-7-longmemeval]] | in-progress | Tasks built; symbolic results reported. C'
         'loses on T0.6 (dense and fused re-run) and T0.7, which re-owns its four deferral rows '
         'as "no host plan; backlog" | steps M1, 4; the four rows are post-mod ([[#post-mod]]) |'
         ' D-Q6, L33, L128; [[task-t0-suite-trust-sweep#t0-6]] |'),
        ('| 31 | [[plan-31-pre-mod-loose-ends]] | approved | built: 31.1 (R1-R6), 31.3, 31.4, 31'
         ".5 step 0; left: 31.2 (bug-107, bug-247, 22.6 R4), 31.5's cut, 31.6 (one wikilink reso"
         "lver), post-mod (L355), placed by row 6b's triage. D1-D10 and D14 decided ([[#decision"
         "s]]); D14's reading is (a) (Q38) | steps 5, 9, 14 | L125, L140, L149; [[#decisions]] |"),
        ("| 35 | [[plan-35-lean-bookkeeping]] | approved | 35.1, 35.2 shipped; **35.0's spec app"
         "roved** (L536, with `gmd-view` and branch-aware lint); 35.3's spec next; 35.4 = row 1s"
         " amended, then 35.3's and 35.4's; 35.5 later | 0.94.0, built first (L534) | L523, L524"
         ', L534 |'),
    ],
    'standalone': [
        ('| task | status | what it is | where | evidence |'),
        ('| [[task-dq1-operational-content-out-of-graph]] (G22) | approved | `workflow/`, save-s'
         'tates and digests stay in the partition and leave the derivations (D-Q1, Q8 = a, Q9) |'
         ' step 10, after plan-30 release C | L60, L61, L65, L67, L69, L71, L74, L128 |'),
        ('| G32, the m1 r2-lite confirm | admitted | A ch-bsd confirm of the 21.5 measurement co'
         'rrections; no spec file | step M3 | L36, L54, L128 |'),
        ('| the cross-partition `rel:` probe | admitted | One read-only probe; no spec file | st'
         'ep M2 | L106, L128 |'),
        ('| [[task-agent-start-context]] | drafting | A generated agent-start hook (Q15) | pulle'
         'd in: I1.g (L226) | L85, L226 |'),
        ('| [[task-linked-readonly-store]] | drafting | A `.refmatrix` symlink in a clone makes '
         'a linked, read-only store (Q16 a); usage is measured first (queue review D2) | post-mo'
         'd ([[#post-mod]]) | L88, L106, L128 |'),
    ],
    'queue-releases': [
        ('| release | holds | state | fixed by |'),
        ("| **0.93.1** | only if L530's fallback fires: row 6d, the bus wake, reverted from 0.93"
         '.0 | **folded into 0.93.0** (L530) | L527, L530; POP row 6d |'),
        ("| **0.94.0** | **row 6b**, the bug-fix release (L504), with plan-33 (row 1o), plan-34'"
         's 34.1 and 34.2, and **row 29b** (29.5b, L509): [[plan-of-plans#queue]] | **queued** ('
         "POP rows 6b, 29b). Inside the release: 6b's fixes merge, then the full suite on merged"
         " `master` (6b's verification and 29b's baseline), then 29b's tool-made moves, then the"
         ' full suite once more as the gate; one release pass, one deploy (L510) | L504-L510; PO'
         'P rows 6b, 29b |'),
        ("| **Row 7's releases** | the mod work (row 7, L361); plan-34's slices 1b, 1c, 2b, 2c a"
         "nd 3-7 beside it (L499, L508); the plan tasks 6b's triage places after row 7 | [[plan-"
         "of-plans#queue]] row 7; grouped into releases when row 7's specs are approved | L361, "
         'L505, L508, L509 |'),
    ],
    'proposed-1-0': [
        ('| release | theme | holds |'),
        ("| **0.95.0** | efficiency: the performance release and the store's format | a profilin"
         "g pass over rmx's hot paths on the product path (the mod's calls and hooks, recall, co"
         'ntext, sync and ingest, daemon ops), measured before and after, and the fixes it finds'
         "; plan-30's materialisation (30.0-30.6 with G30); plan-23's bounded writes (23.4's mea"
         "surement first); plan-18 (18.1's measurement re-taken first) and plan-17 (L512); the p"
         're-split rows trigger read after 30.5, built here if it fires (L512 idea 4) |'),
        ('| **0.99.1-0.99.3** | the mop-up and the proving group (L511 q4) | fixes only, each de'
         'ployed to the fleet; the soak is these releases, not a day count |'),
        ('| **1.0.0** | the cut | the last 0.99.x, once it found no new BULLSHIT, GATE or data-l'
         'oss bug; the tag `rmx--v1.0.0`; the user pushes |'),
    ],
    'open': [
        ('| id | report | level | question | prior | reach | class | finding (one line) | conseq'
         'uence | owner / next | opened |'),
        ('| t02-r1-S4 | [[bsd-reprobe-c7550ad5]] (from 2026-11-15-2009-t02-r1-1121b4e) | SKETCHY'
         ' (handed off) | - | - | - | - | `register_spawn` has no adopter; per-test leak attribu'
         'tion missing | no leak unseen (ledger + reaper fail the session); attribution only | T'
         '0.9 `#c-kit` (`tests/daemons.py`, `recorded_daemon`) | 2026-11-15 |'),
        ('| i1g-early-B1 | [[bsd-i1g-early-d1d33de8]] | BULLSHIT | SA-3, SA-1 | task-agent-start'
         '-context#risks | brief | check-gap | the RED fires a gated (denied) Agent call and req'
         'uires its pack be delivered; D4 oldest-first contradicted risk 3 "retry replaces" | an'
         ' off-by-one recall to the next same-type spawn in every context | the I1.g GREEN build'
         'er: AC-6b, AC-6c, the RED edit (spec settled `#d4`, ACs in `#early-look`); row 3 is re'
         "-evaluated in row 6b's triage (L507) | 2026-11-30 |"),
        ('| i1g-early-G1 | [[bsd-i1g-early-d1d33de8]] | GATE | - | task-agent-start-context#d7 |'
         " brief | check-gap | AC-10 cannot see a recall-step failure that drops the call's own "
         'gate or deny (`_counted` exits 0 either way) | Agent gates fail open | the I1.g GREEN '
         "builder: AC-10 asserts the decision (`#early-look`); row 3 is re-evaluated in row 6b's"
         ' triage (L507) | 2026-11-30 |'),
        ('| 0930-CF1 | [[2026-12-07-pattern-generated-config-ahead-of-runtime]] | CLASS-FIX | - '
         '| - | - | - | generated config (hooks, agent tool lists) names a capability the execut'
         'ing runtime (deployed `rmx`, the running session) lacks: bug-492, 0930-B1, green-0930w'
         "'s open 1 | every call through the entry fails, or an agent runs with no rmx tool, unt"
         "il a deploy or restart | 0.94.0 (L525 Q248 deferred it from 0.93.0), with 6b's G14 (bu"
         'g-492); POP row 6b | 2026-12-07 |'),
    ],
    'closed': [
        ('| id | report | level | question | prior | reach | class | finding (one line) | outcom'
         'e | evidence | closed |'),
        ('| 315-r1-S2 | [[bsd-315-r1-51bbdfb]] | SKETCHY → BULLSHIT (F8) | SA-3 | pending (M7) |'
         ' pending (M7) | pending (M7) | unchanged composite re-sent, skewing `suppressed_unchan'
         'ged` (bug-277) | upheld | fixed `83125cc6` (merged `655fad9f`); re-probed in [[bsd-rep'
         'robe-c7550ad5]]; L178 | 2026-11-24 |'),
        ('| 315-r1-S4 | [[bsd-315-r1-51bbdfb]] | SKETCHY → BULLSHIT (F8) | unnamed | pending (M7'
         ') | pending (M7) | pending (M7) | bug-268 fixed on one of five focus-graph readers | u'
         'pheld | fixed `83125cc6` (merged `655fad9f`); all five readers rc 0 in [[bsd-reprobe-c'
         '7550ad5]]; L178 | 2026-11-24 |'),
        ('| t04-r1-S1 | [[bsd-t04-r1-5eae7916]] | SKETCHY → BULLSHIT (F8) | unnamed | pending (M'
         '7) | pending (M7) | pending (M7) | mock-registry guard blind to module-object swaps; a'
         ' live unregistered swap passed | upheld | fixed `0038f810` (merged `21728dac`); confir'
         'm-lite in the same report (all 7 r1 shapes seen); L186 | 2026-11-18 |'),
        ('| i1c-r1-B1 | [[bsd-i1c-r1-6a2f837b]] | BULLSHIT | SA-1, SA-3 | task-I1.c-first-denies'
         '#risks | brief | check-gap | deploy-from-master denies the sanctioned pull as typed (`'
         '-q`, `2>&1 \\| tail -3`): 20 of 20 real deploy pulls in 13 transcripts | upheld | fixed'
         ' `4760aeca` (I1.c merge of `ae7be68e`): 13 deploy lines pass, 5 wrong-ref/suffix forms'
         ' fire; mutant B1 killed by fire[17] (961bedc6); replay 0 live ([[bsd-i1c-c-22c1a652]])'
         ' | 2026-11-27 |'),
        ('| i1c-c-B1 | [[bsd-i1c-c-22c1a652]] | BULLSHIT | SA-3, SA-1 | none | n/a | novel | tes'
         "t-output-to-file's per-call `unless` misses an enclosing group, subshell or loop redir"
         'ect: `( pytest ) 2>&1 \\| tee log`, `{ …; pytest; } > log`, `for … done \\| tee log` den'
         'ied (lane `1ea412df`); about 20 in the 30-day ring | upheld | fixed `67bd8bc0` (I1.c m'
         'erge of `ae7be68e`): the four group forms pass; G1-G6 killed; ~22 group forms no longe'
         'r live ([[bsd-i1c-c2-9a5de452#open-rows]]) | 2026-11-27 |'),
        ('| 311r6-c-B1 | [[bsd-311r6-c-b780f4a4]] | BULLSHIT | SA-3, SA-10 | feedback_decay_neve'
         "r_loses_knowledge#root | brief | check-gap | the re-derive clear's out_of leg has no p"
         'in check: a default `rmx link --type part-of\\|imports adoc#sec edoc` (pinned) goes 1 →'
         ' 0 on an edit, sync and ingest | upheld | fixed `21bf851f` (R6 fold 2, merge of `d30e4'
         '1e9`): default pinned part-of/imports links 1 → 1 on sync and ingest ([[bsd-311r6-c2-b'
         '135ae15#closing]]); k1-k3 killed | 2026-11-29 |'),
        ('| i1c-r4-B1 | [[bsd-i1c-r4-a3dc8eca]] | BULLSHIT | SA-3 | none | n/a | novel | test-ou'
         "tput-to-file's first-stage `unless` (`^[^\\|]*…`) stops at a `\\|` inside an unquoted `$"
         "( … )` in the run's arguments: `pytest -q $(ls tests/test_a*.py \\| grep -v b) 2>&1 \\| "
         'tee x.log` denied (lane `24b056bf`); 3 in 30 days | upheld | fixed `4b45b47c` (bug-351'
         ', L324 (2)), merge `92386eaf`; verify `fix351-verify-merged` 1,085 passed + bug-297 on'
         'ly; M1-M4 killed | 2026-11-29 |'),
    ],
}

# table -> (doc, the section that holds it, records dir under workflow/, the doc's id)
TABLES = {
    "queue": ("workflow/plan-of-plans.md", "queue", "pop/queue", "plan-of-plans"),
    "plans": ("workflow/plan-of-plans.md", "plans", "pop/plans", "plan-of-plans"),
    "standalone": ("workflow/plan-of-plans.md", "standalone", "pop/standalone", "plan-of-plans"),
    "queue-releases": ("workflow/releases.md", "queue-releases", "pop/releases", "release-plan"),
    "proposed-1-0": ("workflow/releases.md", "proposed-1-0", "pop/releases", "release-plan"),
    "open": ("workflow/bullshit/OPEN.md", "root", "bullshit/findings", "bsd-open-findings"),
    "closed": ("workflow/bullshit/CLOSED.md", "root", "bullshit/findings",
               "bsd-closed-findings"),
}
NODE_TYPE = {"pop/queue": "pop-row", "pop/plans": "pop-row", "pop/standalone": "pop-row",
             "pop/releases": "release", "bullshit/findings": "bsd-finding"}
# D1's keys per column; None = the row-id cell that is not an attribute
KEYS = {
    "queue": [None, "item", "state", "release", "refs"],
    "plans": [None, "plan", "status", "what-remains", "where", "evidence"],
    "standalone": ["task", "status", "what-it-is", "where", "evidence"],
    "queue-releases": ["release", "holds", "state", "fixed-by"],
    "proposed-1-0": ["release", "theme", "holds"],
    "open": [None, "report", "severity", "question", "prior", "reach", "class", "finding",
             "consequence", "owner", "opened"],
    "closed": [None, "report", "severity", "question", "prior", "reach", "class", "finding",
               "outcome", "evidence", "closed"],
}
# D1's anchors (file names) and titles, per row in table order
ANCHORS = {
    "queue": ["6b", "6c", "35", "7"],
    "plans": ["7", "31", "35"],
    "standalone": ["dq1-operational-content-out-of-graph", "g32-the-m1-r2-lite-confirm",
                   "the-cross-partition-rel-probe", "agent-start-context",
                   "linked-readonly-store"],
    "queue-releases": ["0.93.1", "0.94.0", "row-7-releases"],
    "proposed-1-0": ["0.95.0", "0.99.1-0.99.3", "1.0.0"],
    "open": ["t02-r1-s4", "i1g-early-b1", "i1g-early-g1", "0930-cf1"],
    "closed": ["315-r1-s2", "315-r1-s4", "t04-r1-s1", "i1c-r1-b1", "i1c-c-b1", "311r6-c-b1",
               "i1c-r4-b1"],
}
TITLES = {
    "queue": ["Bug-fix release: triage and drain the registry",
              "Cross-project leaks: verify, then clean up", "Lean bookkeeping",
              "The mod work, fully specced before any of it is built"],
    "plans": ["Plan 7", "Plan 31", "Plan 35"],
    "standalone": ["task-dq1-operational-content-out-of-graph (G22)",
                   "G32, the m1 r2-lite confirm", "the cross-partition `rel:` probe",
                   "task-agent-start-context", "task-linked-readonly-store"],
    "queue-releases": ["0.93.1", "0.94.0", "Row 7's releases"],
    "proposed-1-0": ["0.95.0", "0.99.1-0.99.3", "1.0.0"],
    "open": ["t02-r1-S4", "i1g-early-B1", "i1g-early-G1", "0930-CF1"],
    "closed": ["315-r1-S2", "315-r1-S4", "t04-r1-S1", "i1c-r1-B1", "i1c-c-B1", "311r6-c-B1",
               "i1c-r4-B1"],
}
DATE_COL = {"open": 10, "closed": 10}   # the findings views sort by their date first
FIXTURE_DOC_IDS = {"plan-of-plans", "release-plan", "bsd-open-findings", "bsd-closed-findings"}


def _blank_cell(row: str, idx: int) -> str:
    cells = list(_cells(row, unescape=False))
    cells[idx] = ""
    return "| " + " | ".join(cells) + " |"


def _tables() -> dict:
    """{table: [header, row, …]}: the real rows, queue row 35's `release` cell blanked."""
    t = {k: list(v) for k, v in ROWS.items()}
    t["queue"] = [_blank_cell(r, 3) if _cells(r)[0] == "35" else r for r in t["queue"]]
    return t


def _table_text(lines: list) -> str:
    n = len(_cells(lines[0]))
    return "\n".join([lines[0], "|" + "|".join("---" for _ in range(n)) + "|", *lines[1:]]) + "\n"


def _docs(t: dict) -> dict:
    """The four docs, 0.1, each table in the section that holds it today; prose and paragraph
    anchors around the tables, a dormant table and a measurements table that stay."""
    tx = {k: (_table_text(v) if v else "") for k, v in t.items()}
    pop = ('---\ngmd: "0.1"\nid: plan-of-plans\ntitle: "Plan of Plans"\ntags: [planning]\n'
           "metadata:\n  node_type: index\n---\n\n"
           "# Plan of Plans {#root}\n\nThe fixture plan-of-plans. {#lead}\n\n"
           "## Queue {#queue}\n\nOne row per live item. {#queue-lead}\n\n"
           f"{tx['queue']}\n"
           "### Standing rules on the queue {#queue-notes}\n\n"
           "- The quiet rule. {#queue-quiet}\n- The stale points. {#queue-stale}\n\n"
           "## Plans {#plans}\n\nEvery live plan. {#plans-lead}\n\n"
           f"{tx['plans']}\n"
           "### Standalone tasks {#standalone}\n\n"
           f"{tx['standalone']}\n"
           "## Retired sections {#retired}\n\n- The post-mod lists. {#post-mod}\n\n"
           "## Dormant and held {#dormant}\n\n| item | why |\n|---|---|\n"
           "| a dormant item | held |\n\n"
           "## Plan decisions {#decisions}\n\nThe plan decisions. {#decisions-lead}\n")
    rel = ('---\ngmd: "0.1"\nid: release-plan\ntitle: "Release plan"\ntags: [release]\n---\n\n'
           "# Release plan {#root}\n\nThe releases ahead. {#lead}\n\n"
           "## Releases {#queue-releases}\n\nThe queued releases. {#queue-releases-lead}\n\n"
           f"{tx['queue-releases']}\n"
           "## 0.95.0 to the 1.0.0 cut {#proposed-1-0}\n\n"
           "What goes before 1.0.0. {#proposed-1-0-rule}\n\n"
           f"{tx['proposed-1-0']}\n"
           "## The measurements {#measurements}\n\n| measure | value |\n|---|---|\n"
           "| a measure | 1 |\n")
    opn = ('---\ngmd: "0.1"\nid: bsd-open-findings\ntitle: "Open ch-bsd findings"\n'
           "tags: [bsd]\n---\n\n# Open ch-bsd findings {#root}\n\n"
           "Every open finding, one row each. {#rules}\n\n"
           f"{tx['open']}\n{{#open-table}}\n")
    cls = ('---\ngmd: "0.1"\nid: bsd-closed-findings\ntitle: "Closed ch-bsd findings"\n'
           "tags: [bsd]\n---\n\n# Closed ch-bsd findings {#root}\n\n"
           "Every closed finding, with its evidence. {#purpose}\n\n"
           f"{tx['closed']}\n{{#closed-table}}\n")
    return {"workflow/plan-of-plans.md": pop, "workflow/releases.md": rel,
            "workflow/bullshit/OPEN.md": opn, "workflow/bullshit/CLOSED.md": cls}


def _stubs(texts) -> dict:
    """A 0.1 stub doc for every doc a fixture cell links (code spans aside), with the anchors
    the links name, so `lint.py --strict` judges the records and views, not the scratch tree's
    missing neighbours."""
    want: dict = {}
    for text in texts:
        for target in re.findall(r"\[\[([^\]\[]+)\]\]", re.sub(r"`[^`]*`", "", text)):
            doc, _, anchor = target.partition("#")
            if not doc or doc in FIXTURE_DOC_IDS:
                continue
            want.setdefault(doc, set())
            if anchor:
                want[doc].add(anchor)
    out = {}
    for doc, anchors in want.items():
        secs = "".join(f"## {a} {{#{a}}}\n\nText.\n\n" for a in sorted(anchors))
        out[f"workflow/stubs/{doc}.md"] = (
            f'---\ngmd: "0.1"\nid: {doc}\ntitle: "{doc}"\ntags: [stub]\n---\n\n'
            f"# {doc} {{#root}}\n\nA stub. {{#stub-lead}}\n\n{secs}")
    return out


def _migration_tree(base: Path, t: "dict | None" = None) -> "tuple[Path, dict, dict]":
    """A scratch checkout to migrate: the four docs, the stubs, this checkout's toolkit."""
    t = _tables() if t is None else t
    root = _repo_dir(base / "co")
    docs = _docs(t)
    for rel, text in {**docs, **_stubs(docs.values())}.items():
        _put(root / rel, text)
    _with_toolkit(root)
    return root, t, docs


def _migrate(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return _run([sys.executable, MIGRATE, "--root", root, *extra], cwd=root)


def _rewrite(cell: str, doc_id: str) -> str:
    """D1 `#d1-local-links`: a same-document link made absolute."""
    return cell.replace("[[#", f"[[{doc_id}#")


def _without_views(text: str) -> list:
    """The doc's lines with each view block (marker, region, end marker) taken out."""
    out, inside = [], False
    for ln in text.splitlines():
        if ln.startswith("<!-- gmd:view ") and not ln.startswith("<!-- gmd:view-end"):
            inside = True
        if not inside:
            out.append(ln)
        if ln.startswith("<!-- gmd:view-end"):
            inside = False
    return out


def test_migration_writes_one_record_per_row(tmp_path):
    """R1 (D1, D2, D5). One record per row at D1's path, id and anchor; every cell an attribute,
    verbatim (`\\|` stored as `|`, `level` stored as `severity`, `[[#x]]` made absolute), the
    row-id cell per table; `order` seeded 10, 20, … per records directory in document order;
    each view's rows equal its table's, in order (the findings stably by date, the moved row
    printed); only the tables and the `gmd:` lines of the four docs change; `lint.py --strict`
    is clean on every record and view doc; a second run is a byte-for-byte no-op.
    Mutants 8 (`\\|` stored escaped), 9 (the finding title lowercased), 11 (`order` per table)
    and 17 (`level` stored as `level`: `reserved-attr`). HEAD: no migration script."""
    root, t, docs = _migration_tree(tmp_path)
    r = _migrate(root)
    assert r.returncode == 0, f"records-migrate.py --root: exit {r.returncode}\n{_out(r)}"

    # one count line per table, N rows -> N records
    counts = [(int(a), int(b)) for a, b in
              re.findall(r"^.+: (\d+) rows -> (\d+) records$", r.stdout, re.M)]
    assert sorted(a for a, _ in counts) == sorted(len(v) - 1 for v in t.values()) and all(
        a == b for a, b in counts), (
        f"want one `<table>: N rows -> N records` line per table:\n{r.stdout}")
    moved = [ln for ln in r.stdout.splitlines() if ln.startswith("moved:")]
    assert len(moved) == 1 and "t04-r1-S1" in moved[0], (
        f"CLOSED's one row out of date order is t04-r1-S1: {moved}\n{r.stdout}")

    lint = _load_lint()
    lint._DOC_CACHE.clear()
    orders: dict = {}
    for table, (doc_rel, section, rdir, doc_id) in TABLES.items():
        rows = [_cells(x) for x in t[table][1:]]
        for i, cells in enumerate(rows):
            anchor = ANCHORS[table][i]
            path = root / "workflow" / rdir / f"{anchor}.md"
            assert path.is_file(), (
                f"{table} row {cells[0]!r}: no record at {path.relative_to(root)}")
            text = path.read_text(encoding="utf-8")
            assert re.search(r'^gmd: "0\.2"$', text, re.M), f"{path.name}: not gmd 0.2"
            assert re.search(rf"^id: {re.escape(rdir)}/{re.escape(anchor)}$", text, re.M), (
                f"{path.relative_to(root)}: the id is not `{rdir}/{anchor}`:\n{text[:300]}")
            assert re.search(rf"^  node_type: {NODE_TYPE[rdir]}$", text, re.M), (
                f"{path.name}: node_type is not {NODE_TYPE[rdir]}")
            recs = lint.doc_records(path)
            assert len(recs) == 1, f"{path.relative_to(root)}: {len(recs)} records, want one"
            rec = recs[0]
            assert (rec["@anchor"], rec["@title"]) == (anchor, TITLES[table][i]), (
                f"{table} row {cells[0]!r}: anchor/title {(rec['@anchor'], rec['@title'])}")
            want = {k: _rewrite(v, doc_id) for k, v in zip(KEYS[table], cells) if k and v}
            got = {k: v for k, v in rec.items() if not k.startswith("@") and k != "order"}
            assert got == want, (f"{table} row {cells[0]!r}: attributes differ from the cells\n"
                                 f"got:  {got}\nwant: {want}")
            assert "level" not in rec, f"{path.name}: `level` is reserved; store `severity`"
            orders.setdefault(rdir, []).append(rec.get("order"))
    for rdir, got in orders.items():
        want = [str(10 * (k + 1)) for k in range(len(got))]
        assert got == want, f"{rdir}: order {got}, want {want} (per directory, document order)"

    # the views: one per section, today's header, the table's rows in order
    for table, (doc_rel, section, rdir, doc_id) in TABLES.items():
        d, _issues = lint.parse_doc(root / doc_rel)
        owned = [v for v in d.views if v.get("owner") == section]
        assert len(owned) == 1, f"{doc_rel}#{section}: {len(owned)} views, want one"
        region = [ln for ln in lint.view_region(d, owned[0]) if ln.startswith("|")]
        got = [_cells(ln) for ln in region[:1] + region[2:]]
        rows = [tuple(_rewrite(c, doc_id) for c in _cells(x)) for x in t[table][1:]]
        if table in DATE_COL:
            rows = sorted(rows, key=lambda c: c[DATE_COL[table]])
        assert got[0] == _cells(t[table][0]), f"{doc_rel}#{section}: header {got[0]}"
        assert got[1:] == rows, (f"{doc_rel}#{section}: the view's rows differ from the table's\n"
                                 f"got:  {[c[0] for c in got[1:]]}\nwant: {[c[0] for c in rows]}")
    pop = (root / "workflow/plan-of-plans.md").read_text(encoding="utf-8")
    assert "[[plan-of-plans#post-mod]]" in pop and "[[#post-mod]]" not in pop
    assert "[[plan-of-plans#post-mod]]" in (root / "workflow/pop/plans/7.md").read_text()
    opn = (root / "workflow/bullshit/OPEN.md").read_text(encoding="utf-8")
    assert "| id | report | level |" in opn, "OPEN.md's view must show `level`"

    # only the tables and the gmd: lines changed in the four docs
    for rel, before in docs.items():
        after = (root / rel).read_text(encoding="utf-8")
        table_lines = {ln for k, (dr, *_r) in TABLES.items() if dr == rel
                       for ln in _table_text(t[k]).splitlines()}
        want_lines = [('gmd: "0.2"' if ln == 'gmd: "0.1"' else ln)
                      for ln in before.splitlines() if ln not in table_lines]
        assert _without_views(after) == want_lines, f"{rel}: more than its tables changed"

    lr = _run([sys.executable, LINT, "--strict", root / "workflow"], cwd=root)
    assert lr.returncode == 0, (
        f"lint.py --strict on the migrated tree: exit {lr.returncode}\n{_out(lr)[-3000:]}")

    before = _snap(root)
    r2 = _migrate(root)
    assert r2.returncode == 0, f"second run: exit {r2.returncode}\n{_out(r2)}"
    assert r2.stdout.count("already a view") == len(TABLES), r2.stdout
    assert _snap(root) == before, "a second run changed a byte"


def _dup_in_closed(t):
    t["closed"].append(next(r for r in t["closed"][1:] if _cells(r)[0] == "t04-r1-S1"))


def _case_twin_across(t):
    row = next(r for r in t["open"][1:] if _cells(r)[0] == "t02-r1-S4")
    t["open"].append(row.replace("| t02-r1-S4 |", "| T04-R1-S1 |", 1))


def _extra_cell(t):
    t["queue"] = [r + " extra |" if _cells(r)[0] == "6c" else r for r in t["queue"]]


def _bad_anchor(t):
    t["open"] = [r.replace("| t02-r1-S4 |", "| t02 r1 S4 |", 1) for r in t["open"]]


def _no_table(t):
    t["plans"] = []


# i1c-r4-B1 as it stood before db67c73e: an unescaped `|` inside inline code (`^[^|]*…`), so
# GFM reads 12 cells where the header has 11 (A1 (3): the row is refused, not repaired)
_I1C_R4_B1_UNESCAPED = "`^[^|]*…`"


def _pipe_in_code_span(t):
    t["closed"] = [r.replace("`^[^\\|]*…`", _I1C_R4_B1_UNESCAPED, 1) for r in t["closed"]]
    assert any(_I1C_R4_B1_UNESCAPED in r for r in t["closed"]), "fixture: the row moved"


# case -> (mutate the tables, words the refusal must name)
R2_CASES = {
    "duplicate-id": (_dup_in_closed, ["CLOSED.md", "t04-r1-S1"]),
    "ids-equal-once-lowercased": (_case_twin_across, ["T04-R1-S1"]),
    "extra-cell": (_extra_cell, ["plan-of-plans", "6c"]),
    "anchor-not-safe": (_bad_anchor, ["OPEN.md", "t02 r1 S4"]),
    "section-with-neither": (_no_table, ["plans"]),
    "pipe-in-code-span": (_pipe_in_code_span, ["CLOSED.md", "i1c-r4-B1", "12"]),
}


@pytest.mark.parametrize("case", list(R2_CASES))
def test_migration_refuses_a_lossy_table(tmp_path, case):
    """R2 (D5). A duplicate id, two ids equal once lowercased (one open, one closed: one
    records directory), a row with an extra cell, a derived anchor lint's id pattern refuses,
    a section that holds neither its table nor its view, and a row with an unescaped `|` in a
    code span (i1c-r4-B1 before db67c73e: GFM reads 12 cells, A1 (3), A2: named with its
    cell count): exit 1 naming the table and row
    (or the section), and the scratch tree's bytes unchanged. Mutant 10. HEAD: no script."""
    mutate, words = R2_CASES[case]
    t = _tables()
    mutate(t)
    root, _t, _docs_ = _migration_tree(tmp_path, t)
    before = _snap(root)
    r = _migrate(root)
    out = _out(r)
    assert r.returncode == 1, f"{case}: exit {r.returncode}, want 1 (refused)\n{out}"
    named = out.replace("plan-of-plans", "") if case == "section-with-neither" else out
    for w in words:
        assert w in named, f"{case}: the refusal does not name {w!r}:\n{out}"
    assert _snap(root) == before, f"{case}: a refused migration wrote to the tree"


# ---- R5: bsd-tally reads the records ----------------------------------------------------------

def _finding(rid: str, question: str, extra=()) -> str:
    attrs = [("order", "10"), ("report", "bsd-x1"), ("severity", "BULLSHIT"),
             ("question", question), ("prior", "none"), ("reach", "n/a"), ("class", "novel"),
             ("finding", "a defect"), ("consequence", "a consequence"), ("owner", "X1 fold"),
             ("opened", "2026-11-26"), *extra]
    return _record(f"bullshit/findings/{rid.lower()}", rid.lower(), rid, attrs, "bsd-finding")


def _ledger_tree(base: Path, question: str) -> "tuple[Path, Path]":
    """A scratch checkout with `scripts/bsd-tally.py`, the toolkit, `OPEN.md` and `CLOSED.md`
    as D2's views over `findings/`, and one finding, x1-r1-B1, rendered."""
    root = _repo_dir(base / "co")
    _with_toolkit(root, "bsd-tally.py")
    led = root / "workflow" / "bullshit"
    rec = _put(led / "findings" / "x1-r1-b1.md", _finding("x1-r1-B1", question))
    _put(led / "OPEN.md", _view_doc("bsd-open-findings", "Open ch-bsd findings",
                                    "Every open finding. {#rules}\n\n" + _marker(OPEN_VIEW)))
    _put(led / "CLOSED.md", _view_doc("bsd-closed-findings", "Closed ch-bsd findings",
                                      "Every closed finding. {#purpose}\n\n"
                                      + _marker(CLOSED_VIEW)))
    r = _gmd("view", "render", led / "OPEN.md", led / "CLOSED.md")
    assert r.returncode == 0, f"fixture: view render: {_out(r)}"
    return root, rec


# case -> (question at render, the edit after it, exit, what the output must hold)
R5_CASES = {
    "stale-region-shows-dash": ("-", ["question=SA-1"], 0,
                                "BULLSHIT-level rows: 1 (open 1, upheld 0, overruled 0)"),
    "record-lacks-its-question": ("SA-1", ["question=-"], 1, "findings/x1-r1-b1.md:"),
    "closed-record": ("SA-1", ["outcome=upheld", "evidence=fixed abc1234", "closed=2026-11-27"],
                      0, "BULLSHIT-level rows: 1 (open 0, upheld 1, overruled 0)"),
}


@pytest.mark.parametrize("case", list(R5_CASES))
def test_bsd_tally_reads_the_records(tmp_path, case):
    """R5 (D4). `bsd-tally.py` reads each view's selected records (`view_records`), never the
    rendered region: a record edited after its render is judged by the record. A record with
    its question under a region showing `-` passes; the reverse is exit 1 naming
    `findings/<id>.md`; a record that gained an `outcome` counts as upheld, not open (open is
    membership in OPEN.md's view). Mutants 4 (the rendered region read) and 5 (the views'
    `where` ignored). HEAD: the tally reads the region."""
    q0, edit, code, want = R5_CASES[case]
    root, rec = _ledger_tree(tmp_path, q0)
    r = _gmd("attr", "set", f"{rec}#x1-r1-b1", *edit)
    assert r.returncode == 0, f"fixture: attr set {edit}: {_out(r)}"
    r = _run([sys.executable, root / "scripts" / "bsd-tally.py"], cwd=root)
    assert r.returncode == code, f"{case}: exit {r.returncode}, want {code}\n{_out(r)}"
    assert want in _out(r), f"{case}: the tally does not say {want!r}:\n{_out(r)}"


# ---- R6: pop-drift counts a sha in a record ---------------------------------------------------

def _clone(path: Path) -> str:
    path.mkdir(parents=True)
    env = {**os.environ, **GIT_ENV}
    # A3 (green-353): each clone its own commit, so the two heads are two shas (one empty
    # commit with the same author, message and second would give both clones one sha)
    for args in (["init", "-q", "-b", "task-x"],
                 ["commit", "-q", "--allow-empty", "-m", f"work-{path.name}"]):
        subprocess.run(["git", "-C", str(path), *args], check=True, env=env, capture_output=True)
    return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], check=True, text=True,
                          capture_output=True).stdout.strip()


def test_pop_drift_counts_a_sha_in_a_record(tmp_path):
    """R6 (D4). "Named in the POP" is named in the POP file or in any file its views read: a
    clone head named only in a record's `refs` (an attribute the view does not show) gives no
    line; a head named nowhere gives `POP behind <agent>`; a record that cannot be read gives
    one `POP drift: cannot read <file>` line, never a skip. Mutant 7 (the POP file only).
    HEAD: `POP behind agent-x` for the first."""
    root = _repo_dir(tmp_path / "co")
    _with_toolkit(root, "pop-drift.py")
    sha_x, sha_y = _clone(tmp_path / "clone-x"), _clone(tmp_path / "clone-y")
    _put(root / "scripts" / "lane-groups.conf",
         f"A {tmp_path / 'clone-x'} agent-x\nA {tmp_path / 'clone-y'} agent-y\n")
    q = root / "workflow" / "pop" / "queue"
    _put(q / "a.md", _record("pop/queue/a", "a", "Row a",
                             [("order", "10"), ("item", "the a work"), ("state", "open"),
                              ("refs", f"merged `{sha_x[:8]}`")], "pop-row"))
    b = _put(q / "b.md", _record("pop/queue/b", "b", "Row b",
                                 [("order", "20"), ("item", "the b work"), ("state", "open")],
                                 "pop-row"))
    pop = _put(root / "workflow" / "plan-of-plans.md", _view_doc(
        "plan-of-plans", "POP", "## Queue {#queue}\n\nThe queue. {#queue-lead}\n\n"
        + _marker('from=pop/queue/ cols=@anchor,item,state head="#,item,state" '
                  "sort=order,@anchor")))
    r = _gmd("view", "render", pop)
    assert r.returncode == 0, f"fixture: view render: {_out(r)}"
    assert sha_x[:7] not in pop.read_text(), "fixture: the view must not show the refs"
    b.chmod(0)
    try:
        r = _run([sys.executable, root / "scripts" / "pop-drift.py"], cwd=root)
    finally:
        b.chmod(stat.S_IRUSR | stat.S_IWUSR)
    lines = r.stdout.splitlines()
    assert r.returncode == 0, f"exit {r.returncode}\n{_out(r)}"
    assert not [ln for ln in lines if "agent-x" in ln], (
        f"agent-x's head is named in a record's refs:\n{r.stdout}")
    assert [ln for ln in lines if ln.startswith("POP behind agent-y:")], r.stdout
    unread = [ln for ln in lines if ln.startswith("POP drift: cannot read")]
    assert len(unread) == 1 and "b.md" in unread[0], (
        f"want one `POP drift: cannot read …b.md: …` line:\n{r.stdout}")


# ---- R7: the real views serve their readers ---------------------------------------------------

REAL_VIEWS = [("workflow/plan-of-plans.md", "queue"), ("workflow/plan-of-plans.md", "plans"),
              ("workflow/plan-of-plans.md", "standalone"), ("workflow/bullshit/OPEN.md", "root"),
              ("workflow/bullshit/CLOSED.md", "root"), ("workflow/releases.md", "queue-releases"),
              ("workflow/releases.md", "proposed-1-0")]


def _section_view_problem(lint, path: Path, anchor: str) -> "str | None":
    d, _issues = lint.parse_doc(path)
    owned = [v for v in d.views if v.get("owner") == anchor]
    if len(owned) != 1:
        return f"{d.doc_id}#{anchor} holds {len(owned) or 'no'} gmd:view" + (
            "" if not owned else "s, want one")
    return None


def _open_findings_columns_problem(lint, path: Path) -> "str | None":
    """`open-findings` reads OPEN.md's rendered table by its `id` and `level` columns."""
    d, _issues = lint.parse_doc(path)
    if not d.views:
        return f"{path.name} holds no gmd:view"
    p = lint.parse_view_params(d.views[0]["params"])
    head = [h.strip() for h in (p.get("head") or p["cols"]).split(",")]
    missing = [c for c in ("id", "level") if c not in head]
    return f"{path.name}'s view shows no {', '.join(missing)} column" if missing else None


@pytest.mark.repo_guard("code", "process")
def test_real_views_serve_their_readers(tmp_path):
    """R7 (D2, D4). On the real tree: the POP's `#queue`, `#plans` and `#standalone`, OPEN.md,
    CLOSED.md and the two release sections each hold one view; OPEN.md's `head` names `id` and
    `level`, the two columns `open-findings` reads (a view that lost one passes that release
    check silently); `bsd-tally.py` exits 0 on the real records. The planted case (OPEN.md's
    view without `level`) is seen to fail the same check. HEAD: no view."""
    lint = _load_lint()
    for rel, anchor in REAL_VIEWS:
        why = _section_view_problem(lint, REPO / rel, anchor)
        assert why is None, why
    opn = REPO / "workflow" / "bullshit" / "OPEN.md"
    assert _open_findings_columns_problem(lint, opn) is None
    planted = tmp_path / "OPEN.md"
    text = opn.read_text(encoding="utf-8")
    assert "report,level," in text and "report,severity," in text, "the view's head moved"
    planted.write_text(text.replace("report,level,", "report,").replace("report,severity,",
                                                                        "report,"))
    lint._DOC_CACHE.clear()
    assert _open_findings_columns_problem(lint, planted), "the planted case was not caught"
    r = _run([sys.executable, REPO / "scripts" / "bsd-tally.py"], cwd=REPO)
    assert r.returncode == 0, f"bsd-tally.py on the real records: exit {r.returncode}\n{_out(r)}"


# ---- R9: lint-gmd.sh renders by hand; the gate only checks ------------------------------------

_ZERO_ONE = '---\ngmd: "0.1"\nid: {i}\ntitle: "{i}"\ntags: [t]\n---\n\n# {i} {{#root}}\n\nText.\n'


def _r9_tree(bad_view: bool) -> Path:
    """A gate tree (the one helper) with the dev interpreter and the ledger doc, the gate's
    scope docs, a record under `workflow/rec/` and a view doc over it, rendered, then the record
    edited (`gmd attr set`), so the view is stale. `bad_view` adds a doc whose view has a
    `view-bad-param` marker (`head` and `cols` of different lengths)."""
    root = gmd_gate_tree.build("r353", venv=True, ledger=True).resolve()
    for rel, i in (("CLAUDE.md", "claude"), (".claude/PROJECT_PROFILE.md", "project-profile"),
                   ("docs/d.md", "d"), ("eval/e.md", "e")):
        _put(root / rel, _ZERO_ONE.format(i=i))
    for rel in ("scripts/checks/gmd-lint.sh", "scripts/checks/dev-python.sh"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, root / rel)
    rec = _put(root / "workflow" / "rec" / "a.md",
               _record("rec/a", "a", "A", [("order", "10"), ("k", "1")], "rec"))
    v = _put(root / "workflow" / "v.md", _view_doc(
        "v", "V", "## V {#v}\n\nThe view. {#v-lead}\n\n"
        + _marker("from=rec/ cols=@anchor,k sort=order,@anchor")))
    r = _gmd("view", "render", v)
    assert r.returncode == 0, f"fixture: view render: {_out(r)}"
    r = _gmd("attr", "set", f"{rec}#a", "k=2")
    assert r.returncode == 0, f"fixture: attr set: {_out(r)}"
    if bad_view:
        _put(root / "workflow" / "bad.md", _view_doc(
            "bad", "Bad", "## B {#b}\n\nA bad view. {#b-lead}\n\n"
            + _marker('from=rec/ cols=@anchor,k head="only-one"')))
    return root


R9_CASES = ["by-hand", "check-flag", "rmx-check-on", "gate-script", "view", "view-bad-param"]


@pytest.mark.parametrize("case", R9_CASES)
def test_lint_gmd_renders_by_hand_and_only_checks_at_the_gate(case):
    """R9 (D6, Q307, L536). By hand, `scripts/lint-gmd.sh` renders every stale view in place,
    one `rendered <file>#<anchor>` line each, then checks: exit 0. With `--check`, with
    `RMX_CHECK_ON` set and no flag, and through the commit gate's `scripts/checks/gmd-lint.sh`
    (no `RMX_CHECK_ON`: the script's own flag), it writes nothing and fails on `stale-view`;
    `--check` is taken off before lint (lint would read it as a path: `gmd lint: not found:
    --check`). `--view DOC` prints `gmd view show DOC` and nothing else, writes nothing, and
    passes its exit through (1 on a `view-bad-param` view). Mutants 13 and 14.
    `rmx-check-on` and `gate-script` pass at HEAD (HEAD never renders): guards that the
    render never reaches the gate. HEAD: by hand exit 1, `[stale-view]`, the doc unchanged."""
    root = _r9_tree(bad_view=(case == "view-bad-param"))
    try:
        env = gmd_gate_tree.gate_env(dev_python=True)
        v = root / "workflow" / "v.md"
        before = _snap(root)
        wrapper = ["bash", root / "scripts" / "lint-gmd.sh"]
        if case == "by-hand":
            r = _run(wrapper, cwd=root, env=env)
            assert r.returncode == 0, f"by hand: exit {r.returncode}\n{_out(r)[-3000:]}"
            show = _gmd("view", "show", v)
            assert v.read_text(encoding="utf-8") == show.stdout, "the view was not rendered"
            rendered = [ln for ln in r.stdout.splitlines() if ln.startswith("rendered ")]
            assert len(rendered) == 1 and rendered[0].endswith("v.md#v"), r.stdout
            return
        if case in ("view", "view-bad-param"):
            doc = "workflow/v.md" if case == "view" else "workflow/bad.md"
            show = _gmd("view", "show", root / doc, cwd=root)
            r = _run([*wrapper, "--view", doc], cwd=root, env=env)
            want = 0 if case == "view" else 1
            assert r.returncode == want, f"--view: exit {r.returncode}, want {want}\n{_out(r)}"
            assert r.stdout == show.stdout, (
                f"--view prints `gmd view show`'s output and nothing else:\n{r.stdout[-2000:]}")
            if case == "view":
                assert r.stdout != v.read_text(encoding="utf-8"), "fixture: the view is not stale"
                assert not r.stderr.strip(), f"--view ran more than view show:\n{r.stderr}"
            else:
                assert "view-bad-param" in r.stderr, r.stderr
            assert _snap(root) == before, "--view wrote to the tree"
            return
        if case == "check-flag":
            r = _run([*wrapper, "--check"], cwd=root, env=env)
            assert "not found: --check" not in _out(r), (
                f"--check reached lint as a path:\n{_out(r)[-2000:]}")
        elif case == "rmx-check-on":
            r = _run(wrapper, cwd=root, env={**env, "RMX_CHECK_ON": "commit"})
        else:
            r = _run(["sh", root / "scripts" / "checks" / "gmd-lint.sh"], cwd=root,
                     env={**env, "RMX_CHECK_FILES": "workflow/rec/a.md"})
        assert r.returncode == 1, f"{case}: exit {r.returncode}, want 1\n{_out(r)[-3000:]}"
        assert "[stale-view]" in _out(r), f"{case}: no stale-view:\n{_out(r)[-3000:]}"
        assert _snap(root) == before, f"{case}: the gate wrote to the tree"
    finally:
        shutil.rmtree(root, ignore_errors=True)


# ---- R10: pop-in-commit reads the sources lint renders ----------------------------------------

def _covers(path: str, sources: list) -> bool:
    """`path` is a source: named exactly, or a `*.md` directly in a source directory."""
    return any(path == s or (s.endswith("/") and path.startswith(s) and "/" not in path[len(s):])
               for s in sources)


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["real", "fixture"])
def test_pop_in_commit_reads_the_sources_lint_renders(tmp_path, case):
    """R10 (D4). `checks.pop_sources(pop_text)` (repo-relative, a directory ending in `/`)
    covers every file `lint.view_sources` lists for the same POP, and no file no view reads.
    The fixture POP: a quoted `from` naming two paths (`"pop/queue/, rows/a.md"`), a marker
    inside a fence, a marker with no `from`. Mutant 15. HEAD: no `pop_sources`."""
    from refmatrix import checks
    lint = _load_lint()
    if case == "real":
        root = REPO
        unread = ["workflow/bug_registry.md", "workflow/pop/queue/sub/x.md"]
    else:
        root = _repo_dir(tmp_path / "co")
        for rel in ("workflow/pop/queue/a.md", "workflow/rows/a.md", "workflow/rows/b.md",
                    "workflow/fenced/x.md", "workflow/pop/queue/sub/y.md"):
            stem = Path(rel).stem
            _put(root / rel, _record(rel[len("workflow/"):-3], stem, stem.upper(),
                                     [("order", "10"), ("k", "1")], "pop-row"))
        _put(root / "workflow" / "plan-of-plans.md", _view_doc(
            "plan-of-plans", "POP",
            "## Queue {#queue}\n\nThe queue. {#queue-lead}\n\n"
            + _marker('from="pop/queue/, rows/a.md" cols=@anchor,k')
            + "\n## Fenced {#fenced}\n\nAn example. {#fenced-lead}\n\n```markdown\n"
            + _marker("from=fenced/ cols=@anchor") + "```\n"
            + "\n## Broken {#broken}\n\nNo source. {#broken-lead}\n\n"
            + _marker("cols=@anchor")))
        unread = ["workflow/rows/b.md", "workflow/fenced/x.md", "workflow/pop/queue/sub/y.md"]
    pop = root / "workflow" / "plan-of-plans.md"
    sources = checks.pop_sources(pop.read_text(encoding="utf-8"))
    files = [f.resolve().relative_to(root.resolve()).as_posix() for f in lint.view_sources(pop)]
    assert files, "the POP's views read no file"
    for f in files:
        assert _covers(f, sources), f"{f} is read by a view and not by pop_sources {sources}"
    for f in unread:
        assert not _covers(f, sources), f"{f} is read by no view and covered by {sources}"
    if case == "fixture":
        assert sorted(sources) == ["workflow/pop/queue/", "workflow/rows/a.md"], sources


# ---- 353-B1 (A4): a record that does not parse is refused, never dropped ----------------------

def _plant_gmd_01(root: Path) -> Path:
    p = root / "workflow" / "bullshit" / "findings" / "i1g-early-b1.md"
    p.write_text(p.read_text(encoding="utf-8").replace('gmd: "0.2"', 'gmd: "0.1"', 1))
    return p


def _plant_note(p: Path) -> Path:
    """A note paragraph between the record's heading and its attributes."""
    text = p.read_text(encoding="utf-8")
    head = re.search(r"^# .*\{#[^}]+\}\n\n", text, re.M)
    assert head, f"fixture: no record heading in {p}"
    p.write_text(text[:head.end()] + "A note on this row.\n\n" + text[head.end():])
    return p


def _plant_unreadable(root: Path) -> Path:
    p = root / "workflow" / "bullshit" / "findings" / "i1g-early-b1.md"
    p.chmod(0)
    return p


def _plant_control(root: Path) -> Path:
    return _put(root / "workflow" / "bullshit" / "findings" / "x9-r1-b1.md",
                _finding("x9-r1-B1", "SA-1"))


# case -> (plant, the file the gates must name, does bsd-tally judge it)
B1_CASES = {
    "control-a-new-record-that-parses": (_plant_control, None, True),
    "finding-at-gmd-0.1": (_plant_gmd_01, "findings/i1g-early-b1.md", True),
    "finding-note-above-attributes": (
        lambda root: _plant_note(root / "workflow/bullshit/findings/i1g-early-b1.md"),
        "findings/i1g-early-b1.md", True),
    "finding-unreadable": (_plant_unreadable, "findings/i1g-early-b1.md", True),
    "pop-row-note-above-attributes": (
        lambda root: _plant_note(root / "workflow/pop/queue/6c.md"), "pop/queue/6c.md", False),
}


def _b1_tree() -> Path:
    """A gate tree (the one helper: the dev interpreter, the ledger doc) holding the gate's
    scope docs, `scripts/bsd-tally.py` and the toolkit, and R1's fixture migrated in it by
    `scripts/records-migrate.py`."""
    root = gmd_gate_tree.build("r353b", venv=True, ledger=True).resolve()
    for rel, i in (("CLAUDE.md", "claude"), (".claude/PROJECT_PROFILE.md", "project-profile"),
                   ("docs/d.md", "d"), ("eval/e.md", "e")):
        _put(root / rel, _ZERO_ONE.format(i=i))
    docs = _docs(_tables())
    for rel, text in {**docs, **_stubs(docs.values())}.items():
        _put(root / rel, text)
    shutil.copytree(REPO / "tools" / "gmd", root / "tools" / "gmd", dirs_exist_ok=True)
    shutil.copy2(REPO / "scripts" / "bsd-tally.py", root / "scripts" / "bsd-tally.py")
    for rel in ("scripts/checks/gmd-lint.sh", "scripts/checks/dev-python.sh"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, root / rel)
    r = _migrate(root)
    assert r.returncode == 0, f"fixture: records-migrate.py: exit {r.returncode}\n{_out(r)}"
    return root


@pytest.mark.parametrize("case", list(B1_CASES))
def test_a_record_that_does_not_parse_is_refused(case):
    """353-B1 (bsd-353 `#b1`, A4; SA-7). D1: one record per file. On a migrated tree, a record
    file that yields no record (a finding at `gmd: "0.1"`, a note paragraph between a record's
    heading and its attributes, an unreadable finding, a POP queue row with such a note) and
    whose views are then rendered by hand is not dropped in silence: `scripts/bsd-tally.py`
    exits 1 naming the finding's file, and the gate exits 1 naming the record's file, both
    through `scripts/lint-gmd.sh --check` and through the commit check's own entry,
    `scripts/checks/gmd-lint.sh` with `RMX_CHECK_ON=commit` and the record in
    `RMX_CHECK_FILES` (the A4 addendum). The control, a new finding record that parses, passes both. HEAD
    (`56c5cb72`): both exit 0 and the row is gone from its view (the control passes there)."""
    plant, names, tallied = B1_CASES[case]
    root = _b1_tree()
    planted = None
    try:
        planted = plant(root)
        if names and case != "finding-unreadable":
            lint = _load_lint()
            lint._DOC_CACHE.clear()
            assert lint.doc_records(planted) == [], f"fixture: {planted.name} still parses"
        docs = [root / d for d in ("workflow/bullshit/OPEN.md", "workflow/bullshit/CLOSED.md",
                                   "workflow/plan-of-plans.md")]
        r = _gmd("view", "render", *docs)
        assert r.returncode == 0, f"fixture: the hand render: {_out(r)}"
        if tallied:
            t = _run([sys.executable, root / "scripts" / "bsd-tally.py"], cwd=root)
            want = 0 if names is None else 1
            assert t.returncode == want, (
                f"{case}: bsd-tally.py exit {t.returncode}, want {want}\n{_out(t)[-2000:]}")
            if names:
                assert names in _out(t), f"{case}: bsd-tally does not name {names}:\n{_out(t)}"
        env = gmd_gate_tree.gate_env(dev_python=True)
        rel = planted.relative_to(root).as_posix()
        # the wrapper's check-only run, and the commit check's own entry as the runner calls
        # it (bsd-353, the A4 addendum): `RMX_CHECK_ON=commit`, the commit's files
        gates = {"lint-gmd.sh --check": _run(["bash", root / "scripts" / "lint-gmd.sh",
                                              "--check"], cwd=root, env=env),
                 "checks/gmd-lint.sh": _run(["sh", root / "scripts" / "checks" / "gmd-lint.sh"],
                                            cwd=root, env={**env, "RMX_CHECK_ON": "commit",
                                                           "RMX_CHECK_FILES": rel})}
        want = 0 if names is None else 1
        for gate, g in gates.items():
            assert g.returncode == want, (
                f"{case}: {gate} exit {g.returncode}, want {want}\n{_out(g)[-3000:]}")
            if names:
                assert names in _out(g), (
                    f"{case}: {gate} does not name {names}:\n{_out(g)[-3000:]}")
    finally:
        if planted is not None and planted.exists():
            planted.chmod(stat.S_IRUSR | stat.S_IWUSR)
        shutil.rmtree(root, ignore_errors=True)
