"""Briefs — what the corpus knows solidly, and where it is thin.

`rmx memory compile` (consolidate.py) groups the corpus into subjects and says
what the store HAS. Nothing said what it LACKS, and that blind spot is the shape
of every coverage failure this project shipped: 43-83% of entities carrying no
terms at all (the main ingest path indexed nothing, 2026-09-03, which
invalidated eight experiments); 179 docs stranded by an mtime gate keyed on
input identity rather than on input-plus-code; a helix log so thoroughly
self-suppressed that a near-empty file was almost read as evidence of absent
demand. In every case the store answered queries. It just answered them thinly,
and nothing inside it could say so.

A **brief** is a derived `kind=memory` row in the `brief/<class>` namespace,
produced by a detector over signal THAT ALREADY EXISTS in the store — a compile
plan, a degree count, a typed edge. Three rules keep it a diagnostic instead of
a plausible-sentence generator:

  1. **Evidence or nothing.** Every brief carries entity ids a reader can
     resolve back to rows. `Brief.__post_init__` refuses an empty list, so a
     detector that cannot point at anything cannot emit.
  2. **No model.** Detectors are deterministic and their thresholds are named
     parameters. There is no LLM call anywhere in this module and no
     summarization step; the `finding` line states the measurement.
  3. **Counted skips.** A row that cannot be read is counted and returned, never
     quietly dropped — `feedback_no_silent_failures` governs anything between a
     memory and the store, and a detector is on that path.

Exclusions are IMPORTED from consolidate rather than redeclared. Operational
rows (`session/*`, `digest/*`) are per-session artifacts, not knowledge, and
they are numerous enough to dominate every class. The same junk-token bug
appeared at four separate call sites in this codebase because each one grew its
own copy of the list; one definition, imported, is the fix that stuck.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterable

from refmatrix.consolidate import DEFAULT_EXCLUDE_MTYPES, DEFAULT_SCOPE, _OPERATIONAL_RE
from refmatrix.store import _CONCEPT_SHIFT, _ENTITY_MASK
from refmatrix.terms import STOPWORDS as _SHARED_STOPWORDS

if TYPE_CHECKING:
    from refmatrix.store import Store

# One definition, imported by identity. A test asserts the `is` relationship
# precisely so a future copy-paste shows up as a failure rather than as drift.
# `brief/*` excludes ITS OWN OUTPUT. `--save` writes one memory row per brief;
# without this the tool reports the rows it wrote 30 seconds earlier as a
# coverage gap, and `memory compile` folds derived prose back into subject
# clustering and thence into the scan-prompt hook (ch-bsd r1 #b-4).
EXCLUDE_MTYPES = tuple(DEFAULT_EXCLUDE_MTYPES) + ("brief", "brief/*")
OPERATIONAL_RE = _OPERATIONAL_RE

# ONE definition, imported. This module's docstring has always said so, and
# shipped without it anyway: the top `orphan-concept` brief on the live replica
# was the word `the` (ch-bsd r1 #b-3). That is the SIXTH site of the bug
# `feedback_reuse_shared_stoplist` records. Identity-asserted by test.
STOPWORDS = _SHARED_STOPWORDS

# A memory's own id is not a concept. `project_daemon_sigabrt_diagnosed`
# surfaced as an "orphan concept" on the live replica because it is a node the
# bridge created for the FILE, mentioned by the memories that cite it.
_MEMORY_ID_RE = re.compile(
    r"^(project|feedback|reference|impression|guardrail|savestate|task|plan|bsd|impl)[-_]")

# Nodes authored by the PROCESS, not by the corpus. A ch-bsd ledger writes
# `rel: contradicts -> [[some-rule]]` as its citation convention, and a task
# spec cites the plan it contradicts — 45 of the 47 pairs this class first
# emitted on the live replica were exactly that (ch-bsd r2 #b-2-r2). They are
# not the corpus disagreeing with itself. Same principle as
# `feedback_operational_content_not_in_graph`: process artifacts are not
# knowledge, and a class that reports them trains a reader to skim past it.
_WORKFLOW_NODE_RE = re.compile(
    r"^(bsd|task|plan|impl|remedy|tdd|constitution|agent)[-_]|"
    r"^(bsd-pattern|architecture|plan-of-plans)\b|"
    # task 35.3 (Q305, D4): the POP, release and finding records are namespaced by their
    # subdirectory under workflow/ (`pop/queue/6c`, `bullshit/findings/<id>`); the `/` keeps a
    # corpus name that only begins like one (`popcorn-notes`) reported (G3)
    r"^(pop|bullshit)/")

MTYPE_PREFIX = "brief"

# Defaults, stated once. Every detector takes them as parameters; none of them
# is buried as a literal in a comparison.
MIN_MEMBERS = 3          # corroborated: members in the subject
MIN_DATES = 3            # corroborated: distinct days those members were written
MIN_MENTIONS = 4         # orphan-concept: how much talk counts as "talked about"
MAX_EVIDENCE = 12        # evidence lists are for a reader, not an export


@dataclass
class Brief:
    """One derived observation about the corpus's own coverage.

    `evidence` is the whole contract. A brief that cannot name the rows it was
    derived from is indistinguishable from a guess, so construction fails
    rather than producing one.
    """
    cls: str
    label: str
    finding: str
    evidence: list[int] = field(default_factory=list)
    detail: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.evidence = [int(e) for e in self.evidence]
        if not self.evidence:
            raise ValueError(
                f"brief {self.cls}/{self.label!r} has no evidence; a brief that "
                f"cannot point at a row is a guess, not a finding")

    @property
    def mtype(self) -> str:
        return f"{MTYPE_PREFIX}/{self.cls}"

    def as_dict(self) -> dict:
        return {"class": self.cls, "label": self.label, "finding": self.finding,
                "evidence": list(self.evidence), "detail": dict(self.detail),
                "mtype": self.mtype}


# ── helpers ────────────────────────────────────────────────────────────────

def _memory_ids(store: "Store", *, scope: str = DEFAULT_SCOPE) -> dict[int, dict]:
    """The memory rows of the active partition in compile scope `scope`'s
    corpus, minus brief's own output (`EXCLUDE_MTYPES`), by id.

    The rows ARE `consolidate._memory_rows` — the same call, over the shared
    predicate `consolidate.in_corpus` — because a brief over rows the compile
    ignored describes a corpus nobody else can see. Task 26.6 r1 remedy
    #rm-one-corpus (ch-bsd 26.6 r1 #s-3, 2026-11-10): this docstring said "same
    filter" over a hand copy that kept impressions and `tag: pattern` docs
    after the compile's scope `memory` dropped them, so `memory brief
    --compile` read two corpora.
    """
    from refmatrix.consolidate import _memory_rows

    return {r["id"]: r for r in _memory_rows(store, exclude_mtypes=EXCLUDE_MTYPES,
                                             scope=scope)}


def _pairs(store: "Store", linkage: str) -> set[tuple[int, int]]:
    """Decode a linkage fragment into (left, right) entity-id pairs.

    Cells are packed `left<<32 | right`, the same layout `pagerank` and
    `consolidate` decode. A missing fragment is an empty set, not an error: a
    store with no `contradicts` edges is the normal case, not a fault.
    """
    try:
        frag = store._load_fragment(linkage)
    except Exception:
        return set()
    if frag is None:
        return set()
    return {(int(p >> _CONCEPT_SHIFT), int(p & _ENTITY_MASK)) for p in frag}


def _day(ts: float) -> int:
    return int(float(ts) // 86400)


def memory_dates(store: "Store", ids: Iterable[int]) -> dict[int, float]:
    """The AUTHORING clock for each memory, falling back to the ingest clock.

    This read `entities.created_at` and called it "the corroboration clock".
    That is the day the BRIDGE ingested the file, not the day the thing was
    learned. On this project's live replica 74 of 236 rows share a single
    bridge run, and `reingest --force` / a fleet re-derive — both routine here
    (`project_force_reingest_fleet_rederive`) — collapses EVERY memory onto one
    day. `corroborated` requires >= N distinct days, so that silences the class
    permanently with no counter that moves (ch-bsd r1 #s-15).

    Curated memories carry the real date in `metadata.created` (the GMD
    frontmatter field MEMORY-RULES freezes at first write). Prefer it; fall
    back to `created_at` for rows that have none.
    """
    ids = list(ids)
    if not ids:
        return {}
    out: dict[int, float] = {}
    con = store._read()
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        ph = ",".join("?" * len(chunk))
        for r in con.execute(
            "SELECT e.id, e.created_at, mc.metadata FROM entities e "
            f"LEFT JOIN memory_content mc ON mc.entity_id = e.id "
            f"WHERE e.id IN ({ph})", chunk,
        ).fetchall():
            out[int(r[0])] = _authored_ts(r[2]) or float(r[1] or 0.0)
    return out


def _authored_ts(meta_json) -> "float | None":
    """`metadata.created` (YYYY-MM-DD) as epoch seconds, or None.

    A malformed or absent value returns None so the caller falls back — a date
    this cannot parse must not silently become 1970 and manufacture a distinct
    day out of nothing.
    """
    if not meta_json:
        return None
    try:
        meta = json.loads(meta_json) if isinstance(meta_json, str) else meta_json
        raw = str((meta or {}).get("created") or "").strip()[:10]
        if not raw:
            return None
        return time.mktime(time.strptime(raw, "%Y-%m-%d"))
    except Exception:
        return None


# ── detectors ──────────────────────────────────────────────────────────────

def corroborated(plan: dict, *, dates: dict[int, float],
                 min_members: int = MIN_MEMBERS,
                 min_dates: int = MIN_DATES) -> list[Brief]:
    """Subjects the corpus arrived at more than once, on more than one day.

    Size alone is not corroboration. Four memories written in one sitting are
    one observation recorded four times — the writer's mood, not the corpus's
    agreement. Requiring distinct DAYS is what separates "this keeps coming
    back" from "this was on my mind that afternoon".

    `plan` is the brief's CORPUS view (`_corpus_plan`), never a caller's raw
    plan: the thresholds count corpus members only (bug-295, 2026-11-26).
    """
    out: list[Brief] = []
    for cluster in plan.get("clusters") or []:
        members = [int(m["id"]) for m in cluster.get("members") or []]
        if len(members) < min_members:
            continue
        days = {_day(dates[m]) for m in members if m in dates}
        if len(days) < min_dates:
            continue
        out.append(Brief(
            cls="corroborated", label=str(cluster.get("label") or "unlabeled"),
            finding=(f"{len(members)} memories across {len(days)} distinct days "
                     f"converge on this subject"),
            evidence=members[:MAX_EVIDENCE],
            detail={"members": len(members), "days": len(days)}))
    return out


def singleton(plan: dict, *, name_to_id: dict[str, int],
              outside: "set[str] | frozenset[str]" = frozenset(),
              count_skips: bool = False):
    """Memories that joined no subject — a topic the corpus touched once.

    These are the compile plan's `unclustered` list, not clusters of size one:
    `compile_memories` enforces `min_size` and a lone memory never becomes a
    cluster at all. A singleton is not automatically a problem; it is a place
    the corpus has one data point and is about to be asked for a pattern.

    Returns `(briefs, skipped, by_reason)` under `count_skips`, matching
    `contradicted`. The breakdown is not decoration: `compile_briefs` sums
    BOTH detectors into one `skipped` and the CLI renders that breakdown, so a
    detector that skips without a reason key makes the sentence unanswerable —
    it printed a literal `(?)` (ch-bsd r4 #s-2-r4).

    `name_to_id` is the brief's CORPUS. `outside` names rows that exist in the
    store but lie outside that corpus (the brief's own saved `brief/*` output a
    caller plan may still carry): they are neither a singleton nor a skip,
    because the report never claimed them (bsd-t05 confirm #b-1-r2,
    2026-11-19: a save-then-brief counted its own 15 rows). Only a name the
    store does not have at all is `singleton_unresolved`.
    """
    out: list[Brief] = []
    skipped = 0
    by_reason: Counter = Counter()
    for name in plan.get("unclustered") or []:
        eid = name_to_id.get(name)
        if eid is None and name in outside:
            continue
        if eid is None:
            # Emitting here would mean a brief with no evidence. Count it —
            # and say WHY, because `compile_briefs` sums every detector's
            # skips into one number and only `contradicted` used to explain
            # itself. When this branch fired the CLI printed a literal `(?)`
            # (ch-bsd r4 #s-2-r4). The realistic cause is snapshot skew, and
            # only for a CALLER-supplied `plan`: one built elsewhere (an older
            # snapshot, another process) can name a row this store no longer
            # has. Under `compile` the op builds the plan and `name_to_id` from
            # one snapshot, so they cannot skew (bsd-t05 r1 #m-2, 2026-11-19).
            skipped += 1
            by_reason["singleton_unresolved"] += 1
            continue
        out.append(Brief(
            cls="singleton", label=str(name),
            finding="joined no subject; the corpus touched this once",
            evidence=[int(eid)]))
    return (out, skipped, dict(by_reason)) if count_skips else out


def contradicted(store: "Store", *, rows: "dict[int, dict] | None" = None,
                 count_skips: bool = False):
    """`contradicts` edges where neither side was ever superseded.

    A contradiction someone already resolved is history — the `supersedes` edge
    IS the resolution, and re-reporting it would train a reader to ignore the
    class. What survives is a pair the corpus still disagrees with itself about.

    ENDPOINTS ARE NOT ALWAYS MEMORY ROWS. This shipped requiring both sides in
    `_memory_ids()` (`kind='memory'`), and on the live replica 54 of 59
    `contradicts` endpoints are CONCEPT nodes — GMD `rel:` edges land on the
    `#anchor` node, which `project_context_nl_ref_fixes` already recorded. The
    class scored 0 on 41 real pairs while the CLI blamed "unresolvable ids",
    which was the wrong diagnosis: they resolved fine, they were the wrong kind
    (ch-bsd r1 #b-2). Any endpoint that resolves to an entity now counts; only
    a genuinely unresolvable id is a skip.
    """
    rows = _memory_ids(store) if rows is None else rows
    contradicts = _pairs(store, "contradicts")
    supersedes = _pairs(store, "supersedes")
    out: list[Brief] = []
    skipped = 0
    # WHY each pair was dropped. "N row(s) skipped — unresolvable ids" has now
    # been the wrong explanation three rounds running: first for concept
    # endpoints, now for 49/49 process-authored nodes. And without a breakdown
    # a future over-filter is INVISIBLE — if `architecture` ever grows a
    # contradicts edge the class goes quiet and the only signal is a number
    # ticking up, which is the failure mode this plan exists to prevent
    # (ch-bsd r3).
    by_reason: Counter = Counter()
    seen: set[tuple[int, int]] = set()
    for a, b in sorted(contradicts):
        key = (min(a, b), max(a, b))
        if key in seen:
            continue
        seen.add(key)
        ra, rb = _endpoint(store, a, rows), _endpoint(store, b, rows)
        if ra is None or rb is None:
            skipped += 1
            by_reason["unresolvable_or_mtype"] += 1
            continue
        if OPERATIONAL_RE.match(ra) or OPERATIONAL_RE.match(rb):
            skipped += 1
            by_reason["operational"] += 1
            continue
        if _WORKFLOW_NODE_RE.match(ra) or _WORKFLOW_NODE_RE.match(rb):
            skipped += 1
            by_reason["workflow_authored"] += 1
            continue
        if (a, b) in supersedes or (b, a) in supersedes:
            continue
        out.append(Brief(
            cls="contradicted",
            label=f"{ra} vs {rb}",
            # NOT "two memories": endpoints are usually concept `#anchor`
            # nodes, and saying otherwise mis-describes 100% of the class.
            finding="two nodes contradict and neither supersedes the other",
            evidence=[a, b]))
    if count_skips:
        return out, skipped, dict(by_reason)
    return out


def _endpoint(store: "Store", eid: int,
              rows: dict[int, dict]) -> "str | None":
    """Name for a `contradicts` endpoint — memory row OR any other entity.

    Memory rows come from the pre-filtered map (so mtype exclusions still
    apply); anything else is looked up directly, because a GMD `rel:` edge
    lands on a concept `#anchor` node and that is the normal case here.
    """
    row = rows.get(eid)
    if row is not None:
        return row["name"]
    ent = store.get_entity_by_id(eid)
    if ent is None:
        return None
    # The fallthrough must not re-admit what the mtype filter just excluded.
    # `rows` is already mtype-filtered, so a kind='memory' id that is absent
    # from it was excluded on purpose (ch-bsd r2 #b-2-r2c).
    if getattr(ent, "kind", None) == "memory":
        return None
    return str(ent.name)


def orphan_concept(store: "Store", *, min_mentions: int = MIN_MENTIONS,
                   rows: "dict[int, dict] | None" = None) -> list[Brief]:
    """Concepts the corpus talks about but never pins down.

    `mentions` degree high, `defines` and `lead` degree zero: a term that shows
    up everywhere and is anchored nowhere. This is the class that catches a
    vocabulary drifting — the point where two memories using the same word have
    no shared definition to disagree with.
    """
    rows = _memory_ids(store) if rows is None else rows
    df: Counter = Counter()
    mentioners: dict[int, list[int]] = defaultdict(list)
    for cid, eid in _pairs(store, "mentions"):
        if eid not in rows:
            continue
        df[cid] += 1
        mentioners[cid].append(eid)

    anchored = {cid for cid, _ in _pairs(store, "defines")}
    anchored |= {cid for cid, _ in _pairs(store, "lead")}

    candidates = sorted(c for c, n in df.items()
                        if n >= min_mentions and c not in anchored)
    if not candidates:
        return []

    names: dict[int, str] = {}
    con = store._read()
    for start in range(0, len(candidates), 500):
        chunk = candidates[start:start + 500]
        ph = ",".join("?" * len(chunk))
        for r in con.execute(
            f"SELECT id, name FROM entities WHERE id IN ({ph})", chunk,
        ).fetchall():
            names[int(r[0])] = str(r[1])

    out: list[Brief] = []
    for cid in candidates:
        name = names.get(cid)
        if not name or OPERATIONAL_RE.match(name):
            continue
        # A function word is never an orphan concept; it is a stopword.
        if name.lower() in STOPWORDS:
            continue
        # Nor is a memory id, a filename fragment, or a GMD anchor.
        if _MEMORY_ID_RE.match(name) or name.startswith(".") or "#" in name:
            continue
        out.append(Brief(
            cls="orphan-concept", label=name,
            finding=(f"mentioned by {df[cid]} memories; nothing defines or "
                     f"leads with it"),
            evidence=sorted(mentioners[cid])[:MAX_EVIDENCE],
            detail={"mentions": df[cid]}))
    return out


# ── the run ────────────────────────────────────────────────────────────────

def _corpus_plan(plan: dict, rows: "dict[int, dict]") -> "tuple[dict, int]":
    """`(view, dropped)`: `plan` restricted to the brief's corpus `rows`.

    A caller plan (a dry-run `memory compile` at its default exclusions) also
    clusters the brief's own saved `brief/*` rows; `corroborated` counted them
    in a subject's members, finding and evidence (bug-295, 2026-11-26). Every
    cluster member outside the corpus is dropped here, ONCE, before any
    detector reads the plan, and `dropped` counts them so the filter is never
    silent (`stats.out_of_corpus_dropped`, L270).

    A cluster left with fewer corpus members than the plan's own `min_size`
    (default 2) is no subject WITHIN the corpus: its survivors join
    `unclustered` and become singletons (L270 ruling 1). Otherwise a row
    clustered only with saved briefs would be neither a singleton nor a skip,
    and rule 3 says every corpus row is placed or counted. A cluster that keeps
    `min_size` corpus members stays a subject; `corroborated` applies its own
    thresholds to it. `unclustered` names outside the corpus are left to
    `singleton`, which needs the store to tell an outside row from a missing one.
    """
    min_size = int((plan.get("params") or {}).get("min_size") or 2)
    dropped = 0
    clusters: list[dict] = []
    demoted: list[str] = []
    for c in plan.get("clusters") or []:
        listed = c.get("members") or []
        keep = [m for m in listed if int(m["id"]) in rows]
        dropped += len(listed) - len(keep)
        if len(keep) >= min_size:
            clusters.append({**c, "members": keep, "size": len(keep)})
        else:
            demoted += [str(m["name"]) for m in keep]
    view = {**plan, "clusters": clusters,
            "unclustered": list(plan.get("unclustered") or []) + demoted}
    return view, dropped


def _plan_unplaced(plan: dict, rows: "dict[int, dict]") -> dict[str, int]:
    """`{reason: n}` for the brief's OWN corpus rows the plan placed nowhere.

    Placed = the member names of every cluster plus `unclustered`; a corpus row
    outside both is a row neither plan-derived detector can see, and rule 3
    says count it (bsd-t05 r1 #b-1, 2026-11-19). The count is over `rows`, the
    corpus `stats.memories` states, never over the plan's: the plan of a
    caller (a dry-run `memory compile`) also covers the brief's saved
    `brief/*` output, and reading its `unembedded` counted a save-then-brief's
    15 rows as 18 skips (bsd-t05 confirm #b-1-r2, L189, 2026-11-19).

    The reason splits the count. A plan names no unembedded row, only how many
    it had (`compile_memories` clusters only rows with a vector), so at most
    that many unplaced rows are `unembedded`; the rest are `not_in_plan`, rows
    the plan never saw (written after it was built, or a hand-built plan with
    no stats). Both sum to the unplaced count, so `skipped` balances. The
    <2-embedded early return puts every row in `unclustered`, and a
    concept-only plan places every row, so neither counts anything."""
    placed = {m.get("name") for c in plan.get("clusters") or []
              for m in c.get("members") or []}
    placed |= set(plan.get("unclustered") or [])
    n = sum(1 for r in rows.values() if r["name"] not in placed)
    st = plan.get("stats") or {}
    emb, cand = st.get("embedded"), st.get("candidates")
    plan_unembedded = max(0, int(cand) - int(emb)) if emb is not None and cand is not None \
        else 0
    out = {"unembedded": min(n, plan_unembedded)}
    out["not_in_plan"] = n - out["unembedded"]
    return {k: v for k, v in out.items() if v}


def _names_in_store(store: "Store", names: Iterable[str]) -> set[str]:
    """Which of `names` are memory rows of the active partition at all."""
    names = sorted(set(names))
    found: set[str] = set()
    con = store._read()
    for start in range(0, len(names), 500):
        chunk = names[start:start + 500]
        ph = ",".join("?" * len(chunk))
        found |= {str(r[0]) for r in con.execute(
            f"SELECT name FROM entities WHERE partition_id=? AND kind='memory' "
            f"AND name IN ({ph})", [store._partition_id, *chunk]).fetchall()}
    return found


def compile_briefs(store: "Store", *, plan: "dict | None" = None,
                   min_members: int = MIN_MEMBERS,
                   min_dates: int = MIN_DATES,
                   min_mentions: int = MIN_MENTIONS,
                   classes: "Iterable[str] | None" = None,
                   scope: str = DEFAULT_SCOPE) -> dict:
    """Run every detector over the active partition. Returns briefs + stats.

    `plan` is an already-computed `memory compile` plan; when absent the two
    plan-derived classes are skipped rather than silently recomputing a cluster
    pass that costs vectors and minutes. That is a deliberate asymmetry — the
    cheap classes should never be gated behind the expensive one.

    `scope` is the compile scope whose corpus every detector reads (26.6 r1
    remedy #rm-one-corpus). A `plan` compiled for a DIFFERENT scope is refused:
    its clusters cover rows the other detectors would not see.
    """
    known = {"corroborated", "singleton", "contradicted", "orphan-concept"}
    wanted = set(classes) if classes else set(known)
    # Counted skips is rule 3 of this module; a class nobody implements must
    # not read as "ran and found nothing" (ch-bsd r1 #m-17). The CLI guards
    # with click.Choice; the generated MCP schema does not.
    unknown = sorted(wanted - known)
    if unknown:
        raise ValueError(
            f"unknown brief class(es): {', '.join(unknown)}; "
            f"known classes are {', '.join(sorted(known))}")
    if plan is not None and (plan.get("scope") or DEFAULT_SCOPE) != scope:
        raise ValueError(
            f"compile_briefs: the plan was compiled for scope "
            f"{plan.get('scope')!r}, the briefs were asked for scope {scope!r}; "
            f"one report reads one corpus")
    rows = _memory_ids(store, scope=scope)
    briefs: list[Brief] = []
    skipped = 0
    # Declared BEFORE any detector runs, because every detector that skips
    # merges into it. It used to be declared after the plan-derived block and
    # assigned from `contradicted` alone (ch-bsd r4 #s-2-r4).
    skipped_by: dict = {}
    # Plan entries outside the corpus that the detectors dropped (bug-295, L270): not a skip,
    # since `skipped` balances corpus rows, but stated so the corpus filter is never silent.
    out_of_corpus = 0
    ran: list[str] = []
    not_run: dict[str, str] = {}

    if "corroborated" in wanted or "singleton" in wanted:
        if plan is None:
            for c in ("corroborated", "singleton"):
                if c in wanted:
                    # bsd-t05 r1 #m-2 (2026-11-19): name the switch that runs
                    # it. "Run `rmx memory compile` first" never helped: no op
                    # reads a stored plan.
                    not_run[c] = ("needs a `memory compile` plan; pass compile=true "
                                  "(CLI `--compile`) or a caller-built plan=")
        else:
            plan, out_of_corpus = _corpus_plan(plan, rows)
            name_to_id = {r["name"]: r["id"] for r in rows.values()}
            strays = [n for n in plan.get("unclustered") or [] if n not in name_to_id]
            outside = _names_in_store(store, strays)
            # An unclustered name outside the corpus is one more dropped plan entry, whichever
            # classes run (`singleton` passes over it via `outside`).
            out_of_corpus += sum(1 for n in strays if n in outside)
            for why_unplaced, n in _plan_unplaced(plan, rows).items():
                skipped += n
                skipped_by[why_unplaced] = skipped_by.get(why_unplaced, 0) + n
            if "corroborated" in wanted:
                dates = memory_dates(store, rows)
                briefs += corroborated(plan, dates=dates,
                                       min_members=min_members,
                                       min_dates=min_dates)
                ran.append("corroborated")
            if "singleton" in wanted:
                got, sk, why = singleton(plan, name_to_id=name_to_id, outside=outside,
                                         count_skips=True)
                briefs += got
                skipped += sk
                # MERGE, never assign: `skipped` is the sum over every
                # detector, so a breakdown built from one of them cannot
                # balance it. Assigning here is what made the CLI print `(?)`
                # whenever singleton skipped (ch-bsd r4 #s-2-r4).
                for k, v in why.items():
                    skipped_by[k] = skipped_by.get(k, 0) + v
                ran.append("singleton")

    if "contradicted" in wanted:
        got, sk, why = contradicted(store, rows=rows, count_skips=True)
        briefs += got
        skipped += sk
        for k, v in why.items():
            skipped_by[k] = skipped_by.get(k, 0) + v
        ran.append("contradicted")

    if "orphan-concept" in wanted:
        briefs += orphan_concept(store, min_mentions=min_mentions, rows=rows)
        ran.append("orphan-concept")

    return {
        "briefs": briefs,
        "stats": {
            "memories": len(rows),
            "briefs": len(briefs),
            "skipped": skipped,
            "by_class": dict(Counter(b.cls for b in briefs)),
            "skipped_by": skipped_by,
            "out_of_corpus_dropped": out_of_corpus,
            "classes_run": ran,
            "classes_not_run": not_run,
            "partition": store._partition_name,
            "scope": scope,
        },
        "params": {"min_members": min_members, "min_dates": min_dates,
                   "min_mentions": min_mentions},
    }


# ── the index on disk ──────────────────────────────────────────────────────

DOC_ID = "memory-briefs"
GENERATOR = "memory-brief"

_CLASS_ORDER = ("corroborated", "contradicted", "orphan-concept", "singleton")

# The index is ONE-directional: store -> GMD. `parse_gmd` / `_parse_evidence` (the GMD -> store
# half task 8.3 built) had no production caller in src/, scripts/, eval/ or the templates, so
# T0.5 deleted them under plan-6 Q1's rule for code no production path reaches (ch-bsd plan-8 r5
# #b-3, ruling O2, 2026-11-19). The store is the source; regenerate the index from it.


def _as_brief(b) -> "Brief":
    """Accept a `Brief` or the `as_dict()` shape that crosses the daemon wire."""
    if isinstance(b, Brief):
        return b
    return Brief(cls=b["class"], label=b["label"], finding=b["finding"],
                 evidence=list(b.get("evidence") or []),
                 detail=dict(b.get("detail") or {}))


def _anchor_safe(text: str) -> str:
    """A GMD anchor is an id, so it survives only what an id may contain."""
    out = re.sub(r"[^A-Za-z0-9._-]+", "-", str(text)).strip("-").lower()
    return out or "brief"


def render_gmd(briefs: Iterable[Brief], *, names: "dict[int, str] | None" = None,
               doc_id: str = DOC_ID, partition: "str | None" = None,
               stats: "dict | None" = None) -> str:
    """Render briefs as a GMD index doc.

    The edge verb is `evidence-for`, pointed FROM the index at each cited
    memory, because the memory is what supports the finding. Direction is not
    cosmetic here: `consolidate.render_gmd` records the sibling mistake it had
    to avoid — emitting a container's own inverse verb would have claimed the
    subject is part of its own members.

    Output is sorted by (class, label) so two runs over the same store produce
    the same bytes. A derived file that churns on every run is a file nobody
    keeps in git.

    An evidence id with no known name cannot become a `[[wikilink]]` — that
    would be a dangling edge. It is written as a bare id and counted in the
    section text instead, because a silently shortened evidence list is the
    difference between "three memories agree" and "three memories, one of which
    I could not find".
    """
    names = names or {}
    # The daemon serialises briefs with `as_dict()` and the verb returns dicts
    # over the wire, so the CLI's `--gmd` path hands dicts in. Accepting only
    # `Brief` made the flag raise AttributeError on EVERY real invocation while
    # a unit test passed objects in-process (ch-bsd r1 #b-1).
    items = sorted((_as_brief(b) for b in briefs), key=lambda b: (b.cls, b.label))
    by_class: dict[str, list[Brief]] = defaultdict(list)
    for b in items:
        by_class[b.cls].append(b)

    st = stats or {}
    lines = [
        '---',
        'gmd: "0.1"',
        f'id: {doc_id}',
        'title: "Memory coverage briefs"',
        'tags: [memory, brief, derived]',
        'metadata:',
        '  node_type: index',
        f'  generator: {GENERATOR}',
        f'  partition: {partition or st.get("partition", "?")}',
        '---',
        '',
        '# Memory coverage briefs {#root}',
        '',
    ]
    if not items:
        lines += [
            'No briefs. Every detector ran and none fired — on this corpus, at '
            'these thresholds, nothing is thin enough to report.',
            '',
            'Derived, not authored — regenerate with `rmx memory brief`.',
            '',
        ]
        return "\n".join(lines).rstrip() + "\n"

    lines += [
        f'{len(items)} brief(s) over '
        f'{st.get("memories", "an unrecorded number of")} memories. '
        f'`memory compile` says what this corpus HAS; these say where it is '
        f'THIN.',
        '',
        'Derived, not authored — regenerate with `rmx memory brief`. Every '
        'brief names the rows it was derived from; there is no model in this '
        'path and nothing here is generated prose.',
        '',
    ]

    for cls in list(_CLASS_ORDER) + sorted(set(by_class) - set(_CLASS_ORDER)):
        group = by_class.get(cls)
        if not group:
            continue
        lines += [f'## {cls} {{#{cls}}}', '',
                  f'{len(group)} brief(s).', '']
        for b in group:
            anchor = f'{cls}-{_anchor_safe(b.label)}'
            resolved = [(e, names.get(e)) for e in b.evidence]
            unresolved = [e for e, n in resolved if not n]
            lines += [f'### {b.label} {{#{anchor}}}', '', b.finding, '']
            # The id travels WITH the link, so a reader can resolve each cited
            # row even where its name is gone (r1 #b-5). Nothing reads the doc
            # back into the store: the index is one-directional (T0.5).
            ev = ", ".join(f'[[{n}]] `{e}`' if n else f'`{e}` (unresolved)'
                           for e, n in resolved)
            lines.append(f'Evidence ({len(resolved)}): {ev}.')
            if unresolved:
                lines.append(
                    f'{len(unresolved)} evidence id(s) could not be resolved '
                    f'to a memory name and are listed bare rather than '
                    f'dropped: {", ".join(str(e) for e in unresolved)}.')
            lines.append('')
            for e, n in resolved:
                if n:
                    lines.append(f'rel: evidence-for -> [[{n}]]')
            lines.append('')
    return "\n".join(lines).rstrip() + "\n"
