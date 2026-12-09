"""
`rmx scan-prompt` — dynamic context for `UserPromptSubmit` hooks.

Reads a prompt (stdin or argv), tokenizes it, matches tokens against the
concept set, and emits a token-budgeted concatenation of `rmx context`
bundles for the top-K matches. Exit code 0 always so the hook never blocks
the user prompt.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time

from refmatrix.terms import STOPWORDS as _STOPWORDS
from refmatrix import hook_budget as _hook_budget
from pathlib import Path

from refmatrix.context import (
    build_context, bundle_items, content_only_bundle, name_spans, relational_legend,
    render_json, render_relational_spans,
)
from refmatrix.store import Store


# Tokenization: identifier-shaped runs only. Skip pure-English noise.
_IDENT_RE = re.compile(r"[A-Za-z_][\w\-./]*(?:::[\w\-./]+)*")

# Minimum `_salience` a PLAIN lowercase word (shape-score 0, not namespaced)
# must reach to earn a context bundle in the always-on scan-prompt hook, once
# PageRank has been computed. Calibrated on the live refmatrix graph: central
# domain concepts (`entity`≈1.62, `store`≈2.74, `memory`≈2.71) clear it;
# code-mentioned common-English words (`keep`≈1.53, `selection`≈1.19,
# `lower`≈1.21, `send`≈1.11) fall below. Shaped / namespaced tokens bypass this
# floor entirely — they are cited symbols, not prose.
# Calibrated on a CODE graph, and it inverts on prose. `_salience` is
# `central + 1.5*idf + shape + ns_bonus`, where `central` (PageRank) spans
# 0..2.5 and `1.5*idf` spans ~0.15..0.45 -- centrality outweighs specificity
# about tenfold, so salience RISES with df. On code that is right: central
# means domain. On prose central means function word, and the floor then drops
# exactly the discriminative terms. Measured on eval/memaware (N=2940):
# `vacuum` df=16 sal 0.89 DROP, `sneakers` df=22 sal 1.43 DROP, while
# `need` df=850 sal 2.65 and `there` df=864 sal 2.65 both survive.
# `RMX_SCAN_SHAPE0_FLOOR=0` disables the gate for an A/B.
SHAPE0_SALIENCE_FLOOR = 1.55


def _shape0_floor(code_frac: float = 1.0) -> float:
    """The active shape-0 salience floor, faded out by corpus mode.

    The gate exists to demote plain lowercase words as second-class against
    cited symbols. In prose there are no cited symbols — every token is
    shape-0 — so the gate has nothing to discriminate and scales to 0.
    `RMX_SCAN_SHAPE0_FLOOR` pins it for an A/B."""
    raw = os.environ.get("RMX_SCAN_SHAPE0_FLOOR")
    if raw is not None and raw != "":
        try:
            return float(raw)
        except ValueError:
            pass
    cf = 0.0 if code_frac < 0.0 else (1.0 if code_frac > 1.0 else code_frac)
    return SHAPE0_SALIENCE_FLOOR * cf

# Function words that are never useful concept anchors. The graph sometimes
# carries junk concepts for them (`THE`, `Does`, `How` from capitalized-word /
# acronym extraction, noise=0); without this guard a prompt like "how does the
# camera work" emits bundles for `the`/`does`/`how` and crowds out the real
# concepts. Deliberately function-words-ONLY (articles, prepositions,
# conjunctions, pronouns, interrogatives, auxiliaries/copula). Content words —
# `user`, `get`, `make`, `use`, `work`, `show`, `go`, ... — are NOT here: they
# can be legit domain concepts / method names and must stay matchable.
# Canonical home is `terms.STOPWORDS`. Re-exported under the historical
# name because consolidate.py, stm.py and context.py import it from here.
_PROMPT_STOPWORDS = _STOPWORDS


def _strip_trailing_punct() -> bool:
    """Strip sentence-final punctuation off candidate tokens. OFF by default.

    Correct by inspection and NEGATIVE by measurement, which is why it ships
    disabled. `_IDENT_RE` keeps a trailing `.` so dotted paths survive, so the
    last word of every prose sentence arrives as `first.` and
    `_token_shape_score` reads it as an attribute path, scoring 1.0 — an
    artificial bonus that also exempts it from the shape-0 floor. Removing
    that bonus COST recall on MemAware: concept-path MRR 0.069 -> 0.052,
    hit@20 0.267 -> 0.222. Sentence-final position evidently correlates with
    the topical noun well enough to be worth more than the noise it admits.

    Kept behind `RMX_SCAN_STRIP_PUNCT=1` rather than deleted: the reasoning
    for the fix is still sound and a corpus where it pays may well exist."""
    return os.environ.get("RMX_SCAN_STRIP_PUNCT", "0") not in ("0", "false", "False")


def extract_candidates(text: str) -> list[str]:
    """Return distinct identifier-shaped tokens from a prompt, in first-seen order."""
    seen: set[str] = set()
    out: list[str] = []
    for m in _IDENT_RE.finditer(text):
        tok = m.group(0)
        # Sentence-final punctuation is not part of the token. `_IDENT_RE`
        # keeps a trailing `.` so dotted paths (`os.path`) survive, but that
        # also means the last word of every prose sentence arrives as `first.`
        # -- which `_token_shape_score` reads as a dotted attribute path and
        # rewards with 1.0. In prose that promoted sentence-final words to the
        # top of the concept ranking AND exempted them from the shape-0 floor,
        # which only applies at shape exactly 0. Interior dots are untouched,
        # so `os.path.` still resolves to `os.path`.
        if _strip_trailing_punct():
            tok = tok.rstrip(".,;:!?")
        if not tok or tok in seen:
            continue
        seen.add(tok)
        out.append(tok)
    return out


def _token_shape_score(token: str) -> float:
    """Reward identifier-shaped tokens, penalize plain dictionary words.

    `MCP` (acronym), `KeyError` (CamelCase), `scan_prompt` (snake),
    `a.b::c` (qualified) look like code the author cited deliberately;
    `first` / `call` / `results` / `query` are bare lowercase English
    words that merely happen to exist as degree-0 concepts. Shape alone
    separates the two without a hand-maintained blocklist."""
    leaf = token.rsplit("/", 1)[-1].rsplit("::", 1)[-1]
    score = 0.0
    has_upper = any(c.isupper() for c in leaf)
    has_lower = any(c.islower() for c in leaf)
    if has_upper and has_lower:
        score += 1.0                       # CamelCase / mixedCase
    if leaf.isupper() and len(leaf) >= 2:
        score += 1.0                       # acronym (MCP, API, RPC)
    if "_" in leaf or "." in leaf or "::" in token or "-" in leaf:
        score += 1.0                       # compound identifier
    if any(c.isdigit() for c in leaf):
        score += 0.5
    if len(leaf) >= 12:
        score += 0.5                       # long token ≠ plain word
    return score


def is_identifier_shaped(token: str) -> bool:
    """True when `token` has identifier STRUCTURE, the way an author cites code or a doc on
    purpose: a path (`/`), a qualified name (`::`), an interior `_`, an interior `-` between word
    characters (`scan-prompt`, `bug-241`), CamelCase (`KeyError`), an acronym (`MCP`), a digit
    beside letters (`p20`), or a dotted name whose every part has 2+ characters (`os.path`,
    `stm.py`). Plain words are not, however long (`implementation`); neither are one- or
    two-letter dotted fragments (`e.g`, `t.repla`).

    Why (ch-bsd scan-order r1 #s1, 2026-11-15): tier-1 placement and the composite's grounded
    filter used `_token_shape_score > 0`, a RANKING score whose 12+-character bonus made
    `implementation` and `architecture` "identifiers". One structural classifier, shared by
    both, with no length term."""
    t = token.strip().strip(".,;:!?()[]{}<>\"'`")
    if len(t) < 2:
        return False
    if "/" in t or "::" in t:
        return True
    if t.startswith("_") and len(t) > 2 and t.lstrip("_")[:1].isalpha():
        return True                                   # a private name (`_finish`, `__init__`)
    core = t.strip("_-")
    if "_" in core:
        return True
    if re.search(r"[A-Za-z0-9]-[A-Za-z0-9]", core):
        return True
    if re.search(r"[a-z][A-Z]", core) or re.match(r"[A-Z][a-z]+[A-Z]", core):
        return True                                   # CamelCase / mixedCase
    if core.isupper() and len(core) >= 2 and core.isalpha():
        return True                                   # acronym
    if any(c.isdigit() for c in core) and any(c.isalpha() for c in core):
        return True
    if "." in core:
        parts = core.split(".")
        if len(parts) >= 2 and all(len(x) >= 2 for x in parts):
            return True
    return False


def _concept_signal(
    s: Store, con, name: str,
) -> tuple[int | None, int, int, float]:
    """`(concept_id, linkage_degree, mention_doc_freq, max_mention_tf)` for a
    concept name.

    Single source of truth for the graph signals that feed both the
    unlinked-plain-word gate and the salience score, so `match_concepts`
    queries each matched concept once. All-zero / `None` on any lookup
    failure so callers degrade gracefully.

    `max_mention_tf` is the PEAK per-document mention weight — how hard the
    concept's single most-invested document leans on it. Measured on the live
    graph it is the signal that separates discourse words from domain words
    when both are PageRank-central: `working` (df=56) and `just` (df=45) never
    exceed tf=2 in ANY document — mentioned everywhere, the subject of
    nothing — while `memory` peaks at 24, `hub` at 15, `daemon` at 13,
    because some document is actually ABOUT them."""
    cid = None
    try:
        row = con.execute(
            "SELECT id FROM entities WHERE kind='concept' AND name=? LIMIT 1",
            (name,),
        ).fetchone()
        if row:
            cid = row[0]
    except Exception:
        cid = None
    deg = 0
    df = 0
    if cid is not None:
        try:
            r = con.execute(
                "SELECT COUNT(*) FROM entity_links WHERE concept_id=?", (cid,),
            ).fetchone()
            deg = int(r[0]) if r else 0
        except Exception:
            deg = 0
        try:
            df = len(s.load_bitmap("mentions", cid))
        except Exception:
            df = 0
    max_tf = 0.0
    if cid is not None:
        try:
            r = con.execute(
                "SELECT MAX(COALESCE(el.weight, 1)) FROM entity_links el "
                "JOIN linkage_types lt ON lt.id = el.linkage_id "
                "WHERE el.concept_id = ? AND lt.name = 'mentions'", (cid,),
            ).fetchone()
            max_tf = float(r[0]) if r and r[0] is not None else 0.0
        except Exception:
            max_tf = 0.0
    return cid, deg, df, max_tf


def _is_unlinked_plain(token: str, deg: int) -> bool:
    """True when a matched concept is a degree-0 node whose citing token is a
    plain lowercase word — indistinguishable from an accidental prose-word
    extraction (`meaningful`, `selection`, `keep`, `send`, `note`, `lower`,
    `start`), and whose context bundle is empty anyway. The always-on
    scan-prompt hook drops these so the token budget lands on real symbols.

    NOT dropped: linked concepts (`deg > 0` → a real domain concept, even a
    plain-word one like `user`/`camera` that is mentioned in code), and
    identifier-shaped tokens the author cited deliberately (`max_tokens`,
    `scan-prompt`, `adr-0036`, `p20`) which keep `_token_shape_score > 0`
    even at degree 0."""
    return deg == 0 and _token_shape_score(token) == 0.0


def _code_fraction(s: Store) -> float:
    """How code-like this corpus is, in [0, 1]. `RMX_SCAN_MODE=code|prose`
    pins it for an A/B; anything else (or unset) derives it from the store."""
    mode = (os.environ.get("RMX_SCAN_MODE") or "").strip().lower()
    if mode == "prose":
        return 0.0
    if mode == "auto":
        try:
            return float(s.code_fraction())
        except Exception:
            return 1.0
    # Default 1.0 == the original salience expression exactly. Prose weighting
    # is real and does what it claims to the CONCEPT SELECTION -- it picks
    # `sneakers`/`vacuum` over `first`/`items` on the MemAware questions -- but
    # it does not improve RETRIEVAL, and measured against the shipped
    # tokenizer it is slightly worse (concept-path MRR 0.069 -> 0.062).
    # The apparent +13%/+20% win came from pairing it with
    # RMX_SCAN_STRIP_PUNCT, where it was only offsetting that flag's own loss.
    return 1.0


def _salience(
    s: Store, name: str, token: str, cid: int | None, deg: int, df: int,
    *, pr_computed: bool = False, code_frac: float = 1.0, n_docs: int = 0,
    max_tf: "float | None" = None,
) -> float:
    """Rank score for a matched concept. Higher = more worth surfacing in
    the always-on scan-prompt hook. Combines graph signal (linkage degree),
    specificity (inverse mention frequency = idf), token shape, and a small
    namespaced-concept bonus. Demote-only: weak matches sort last and fall
    off the per-prompt budget rather than being hard-dropped. Graph signals
    (`cid`/`deg`/`df`) are precomputed by `_concept_signal`; `pr_computed` is
    `pagerank.has_scores(s)`, hoisted out of the per-concept loop."""
    # Two specificity terms, blended by how code-like the corpus is.
    #
    # `idf_weak` (the original) is a RECIPROCAL log: it compresses the whole
    # corpus into roughly 0.10..0.30, so `1.5 * idf_weak` spans ~0.45 against a
    # `central` term spanning 0..2.5. Specificity never had a vote. On code
    # that is survivable, because centrality genuinely tracks domain relevance.
    # On prose it inverts the ranking outright: measured on eval/memaware,
    # `need` (df=850) scored 2.65 and `sneakers` (df=22) scored 1.43.
    #
    # `idf_true` is textbook log(N/df), which spreads the same two terms by 4x
    # (1.79 vs 7.06). Scaled to sit in the same band as `central`, it makes
    # rarity decisive in the regime where rarity is what carries meaning.
    # Centrality prior: the global PageRank ratio (avg node ≈ 1.0) when it has
    # been computed (`rmx pagerank`), log-compressed and capped so a mega-hub
    # can't swamp the other signals.
    from refmatrix import pagerank as pr_mod
    pr = pr_mod.get_score(s, cid) if cid is not None else None
    if pr is not None and pr > 0:
        central = min(2.5, 0.8 * math.log2(pr + 1.0))
    elif pr_computed:
        # PageRank ran but this concept is absent/zero — genuinely peripheral
        # (or created after the last `rmx pagerank`). Give only a tiny
        # degree-derived nudge, NOT the fresh-store flat prior below: a plain
        # word like `meaningful` (deg 5, unscored) must not inflate to
        # hub-level and outrank real domain concepts.
        central = 0.1 * min(deg, 10)
    else:
        # No PageRank table at all — a fresh store. Fall back to raw linkage
        # degree so it still ranks sensibly before the first `rmx pagerank`.
        central = (2.0 + 0.1 * min(deg, 10)) if deg > 0 else 0.0
    return _salience_from_parts(central=central, df=df, token=token, name=name,
                                code_frac=code_frac, n_docs=n_docs,
                                max_tf=max_tf)


# Scale on prose idf, chosen so `log2(N/df)` lands in the same band as the
# capped `central` term (0..2.5) rather than dwarfing it.
_PROSE_IDF_W = 0.25


def _salience_from_parts(
    *, central: float, df: int, token: str, name: str,
    code_frac: float = 1.0, n_docs: int = 0,
    max_tf: "float | None" = None,
) -> float:
    """The salience arithmetic, split out from the graph lookups so the
    identity property below is directly testable.

    At `code_frac == 1.0` and `max_tf=None` this reduces EXACTLY to the
    original `central + 1.5*idf_weak + shape + ns_bonus` — the property that
    lets the prose blend exist at all without putting any code store at risk.

    Concentration demotion (`max_tf`): a shape-0 plain word only keeps its
    centrality prior to the extent SOME document actually leans on it.
    PageRank rewards being mentioned everywhere, which is exactly the profile
    of a discourse word (`working` df=56 max-tf 2, `just` df=45 max-tf 2) —
    while every domain hub that deserves its centrality also has a document
    that is about it (`memory` max-tf 24, `hub` 15, `daemon` 13). Scaling
    `central` by peak-tf concentration kills the first class without touching
    the second, where the shape-0 floor alone could not tell them apart.
    Shaped / namespaced tokens are cited symbols and keep full centrality.
    `RMX_SCAN_CONC_DEMOTE=0` disables for an A/B."""
    idf_weak = 1.0 / math.log2(df + 2) if df > 0 else 0.3
    idf_true = (math.log2(max(1.0, n_docs / float(df)))
                if (n_docs > 0 and df > 0) else 0.0)
    ns_bonus = 0.5 if "/" in name else 0.0
    cf = 0.0 if code_frac < 0.0 else (1.0 if code_frac > 1.0 else code_frac)
    w_central = 0.3 + 0.7 * cf
    spec = cf * (1.5 * idf_weak) + (1.0 - cf) * (_PROSE_IDF_W * idf_true)
    shape = _token_shape_score(token)
    if (max_tf is not None and shape == 0.0 and "/" not in name
            and _conc_demote()):
        central = central * _mention_concentration(max_tf)
    return w_central * central + spec + shape + ns_bonus


# Peak mention tf at which a shape-0 word earns FULL centrality. log-scaled
# below it: max-tf 2 (the ceiling every measured discourse word sits at)
# keeps half its centrality prior; 8+ keeps all of it.
_CONC_SAT_TF = 8.0


def _mention_concentration(max_tf: float) -> float:
    """[0, 1] factor from peak per-document mention weight."""
    if max_tf <= 0:
        return 0.0
    return min(1.0, math.log2(max_tf + 1.0) / math.log2(_CONC_SAT_TF + 1.0))


def _conc_demote() -> bool:
    """Concentration demotion of shape-0 centrality. On by default;
    RMX_SCAN_CONC_DEMOTE=0 restores the undemoted salience for an A/B."""
    return os.environ.get("RMX_SCAN_CONC_DEMOTE", "1") not in (
        "0", "false", "False")


# Salience bump for an STM seed that carries a body. Small — it reorders
# among survivors of the gate, it does not rescue a node the gate rejected.
_STM_BODY_BONUS = 0.5


def _variant_expansion() -> bool:
    """Canonical-variant expansion in `match_concepts`. On by default; set
    RMX_SCAN_VARIANTS=0 to restore exact-name-only resolution (the pre-fix
    behavior) for an A/B. Read per call, not at import, so the eval harness
    can flip it without a fresh interpreter."""
    return os.environ.get("RMX_SCAN_VARIANTS", "1") not in ("0", "false", "False")


def match_concepts(
    s: Store,
    candidates: list[str],
    *,
    exclude_namespaces: tuple[str, ...] = ("keyword",),
    case_insensitive: bool = True,
    include_noise: bool = False,
    drop_unlinked_plain: bool = True,
    resolved: "dict | None" = None,
) -> list[str]:
    """Resolve candidate tokens to concept names that exist in the index,
    salience-ranked (most-informative first).

    Resolution per candidate, in order:
    1. exact bare-name match
    2. case-insensitive bare-name match
    3. namespaced suffix match — `tree_sitter` matches `import/tree_sitter`
       (excluding namespaces in `exclude_namespaces`)

    Survivors of the unlinked-plain-word gate (`drop_unlinked_plain`, see
    `_is_unlinked_plain`) are then ranked by `_salience` so the always-on
    scan-prompt hook spends its small budget on the concepts the prompt
    actually cared about, not on the first lowercase dictionary word that
    happened to be registered. Order is salience desc, first-seen as the
    stable tie-break. Set `drop_unlinked_plain=False` to keep every resolved
    match (demote-only, pre-gate behavior).

    `resolved` (task U1 D2), when given, receives `{concept name: (concept id, source token)}`
    for every concept a candidate resolved to, gated or not: the ids the call already holds,
    so the hook's `cue` costs no second lookup (AC-13's band)."""
    excluded = set(exclude_namespaces)
    found: list[tuple[str, str]] = []   # (concept name, source token)
    seen: set[str] = set()
    con = s._connect()
    noise_clause = "" if include_noise else " AND noise=0"

    def consider(name: str, token: str) -> None:
        if name in seen:
            return
        ns = name.split("/", 1)[0] if "/" in name else None
        if ns and ns in excluded:
            return
        seen.add(name)
        found.append((name, token))

    for cand in candidates:
        # Drop function words before they can match junk concepts in the
        # graph (THE / Does / How). Content words pass through untouched.
        if cand.lower() in _PROMPT_STOPWORDS:
            continue
        # exact (case-preserving)
        e = s.resolve_entity(cand)
        if e is not None and e.kind == "concept" and (include_noise or not e.noise):
            consider(e.name, cand)
            continue
        if case_insensitive:
            row = con.execute(
                f"SELECT name FROM entities WHERE kind='concept'{noise_clause} "
                "AND lower(name) = lower(?) LIMIT 1",
                (cand,),
            ).fetchone()
            if row:
                consider(row[0], cand)
                continue
        # Canonical-form expansion. `resolve_concept_ids` matches on
        # `canonical_name`, folding camelCase / PascalCase-with-acronym /
        # dash / space / digit-boundary variants into one indexed lookup.
        # store.py documents it as "used by the query/context/neighbors path
        # so an LLM passing any surface form lands on the same set" — but
        # scan-prompt, the always-on hook, resolved by exact name only and so
        # was the ONE read surface that missed every variant. `parse_url` in a
        # prompt did not find `parseURL` in the graph.
        if _variant_expansion():
            try:
                ids = s.resolve_concept_ids(cand)
            except Exception:
                ids = []
            if ids:
                in_list = ",".join("?" * len(ids))
                rows = con.execute(
                    f"SELECT name FROM entities WHERE id IN ({in_list})"
                    f"{noise_clause}",
                    list(ids),
                ).fetchall()
                if rows:
                    for r in rows:
                        consider(r[0], cand)
                    continue
        # namespaced suffix: match anything */<cand>
        rows = con.execute(
            f"SELECT name FROM entities WHERE kind='concept'{noise_clause} "
            "AND name LIKE ?",
            (f"%/{cand}",),
        ).fetchall()
        for r in rows:
            consider(r[0], cand)

    # Gate then rank. Query each matched concept's graph signal once
    # (`_concept_signal`) and reuse it for both the unlinked-plain-word gate
    # and the salience score. Stable sort: equal scores keep first-seen order;
    # negate the score for descending without disturbing the index tie-break.
    from refmatrix import pagerank as pr_mod
    pr_computed = pr_mod.has_scores(s)
    # Corpus mode + document count, hoisted out of the per-concept loop for the
    # same reason `pr_computed` is: both are per-store constants.
    code_frac = _code_fraction(s)
    try:
        n_docs = s._mentions_bm25_stats(s.get_linkage_id("mentions"))[0]
    except Exception:
        n_docs = 0
    scored: list[tuple[int, str, float]] = []
    for idx, (name, token) in enumerate(found):
        cid, deg, df, max_tf = _concept_signal(s, con, name)
        if resolved is not None and cid is not None:
            resolved.setdefault(name, (int(cid), token))
        if drop_unlinked_plain and _is_unlinked_plain(token, deg):
            continue
        sal = _salience(s, name, token, cid, deg, df, pr_computed=pr_computed,
                        code_frac=code_frac, n_docs=n_docs, max_tf=max_tf)
        # Shape-0 salience floor: a plain lowercase word (no identifier shape,
        # not namespaced) must clear SHAPE0_SALIENCE_FLOOR to earn a bundle in
        # the always-on hook. Kills common-English hapaxes that happen to be
        # code-mentioned (`selection`, `lower`, `thing`, `going`) — degree>0
        # so the unlinked-plain gate above misses them — while central domain
        # concepts (`store`, `memory`, `concept`, `entity`) clear it and every
        # identifier-shaped / namespaced token is exempt. Only applied once
        # PageRank exists, so a fresh store (flat central prior) keeps all.
        if (drop_unlinked_plain and pr_computed
                and "/" not in name and _token_shape_score(token) == 0.0
                and sal < _shape0_floor(code_frac)):
            continue
        scored.append((idx, name, sal))
    ranked = sorted(scored, key=lambda it: (-it[2], it[0]))
    # Alias twins (`scan-prompt` vs `scan_prompt`) both resolve and both rank;
    # keep the higher-salience member so one concept can't take two slots.
    return _dedup_twin_concepts([name for _idx, name, _sc in ranked])


def _clique_weight() -> float:
    """Weight of the artificial edges linking the prompt's own concepts to
    each other before the PPR walk. 0 = off (plain joint seeding).

    Default 2.0, matching `build_adjacency`'s `link_weight`. It ships ON only
    in company: measured alone it makes things WORSE (concept-path hit@20
    0.200 -> 0.178), because a junk seed that survives the salience gate gets
    a path into every other seed's neighborhood. Coverage is the corrective —
    with both on the same walk goes to 0.222, and with variant expansion too,
    0.267. Turning coverage off while leaving this on reproduces the
    regression, so the two move together."""
    try:
        return float(os.environ.get("RMX_SCAN_CLIQUE_W", "2.0") or "2.0")
    except ValueError:
        return 0.0


def _coverage_alpha() -> float:
    """Exponent on per-seed prompt-coverage when ordering concepts. 0 = off.

    The same lever `content_rank` uses at alpha=3 for entities, where it was
    the biggest single win in the CSN scoring stack. Applied to concept
    SELECTION here, which never had it. Default 3 to match content_rank;
    measured identical at alpha=1, so the exponent is not sensitive on this
    corpus and the shared constant is the better default."""
    try:
        return float(os.environ.get("RMX_SCAN_COVERAGE_ALPHA", "3") or "3")
    except ValueError:
        return 0.0


def _stm_seed_ids(s: Store, root, *, max_seeds: int = 8,
                  session: "str | None" = None) -> list[int]:
    """Concept ids for the session's current focus, as extra walk seeds.

    The STM focus graph is already maintained per session and already
    rendered into the prompt as a topic composite. Using it as a RETRIEVAL
    seed is different: it conditions what the graph walk explores on what the
    session is actually about, which is the one input in the enrichment chain
    that adds information rather than rearranging what the prompt already
    said. A three-word prompt in a long session is exactly the case the rest
    of the pipeline cannot help with.

    Best-effort: no STM, no session, unresolvable names -> no extra seeds.

    `session` (task 24.2a R2, bug-100's mechanism): the caller's own session, used verbatim; with
    none the newest ring stands, as before.
    """
    if root is None:
        return []
    try:
        from pathlib import Path as _P

        from refmatrix.stm import Stm, latest_session
        root = _P(root)
        session = session or latest_session(root)
        if not session:
            return []
        graph = Stm(root, session=session).focus_graph(top=30)
    except Exception:
        return []
    # Gate them the same way prompt tokens are gated. `_stm_seed_ids` used to
    # resolve every focus-graph name straight through, which put discourse
    # vocabulary into the core: measured live mid-session, the top five STM
    # seeds were `multiple`, `cross`, `terms`, `prompt`, `link` — the words of
    # a conversation ABOUT retrieval, not the domain. Seeding a graph walk with
    # those spends the walk on nothing.
    #
    # The gate is applied directly on the resolved concept rather than through
    # `match_concepts`, whose resolution ladder ends in a leading-wildcard LIKE
    # (a full concept-table scan per name). Thirty of those per prompt is not
    # something an always-on hook can pay for.
    from refmatrix import pagerank as pr_mod
    con = s._connect()
    pr_computed = pr_mod.has_scores(s)
    # Corpus mode + document count, hoisted out of the per-concept loop for the
    # same reason `pr_computed` is: both are per-store constants.
    code_frac = _code_fraction(s)
    try:
        n_docs = s._mentions_bm25_stats(s.get_linkage_id("mentions"))[0]
    except Exception:
        n_docs = 0
    scored: list[tuple[float, int, int]] = []
    seen: set[int] = set()
    for idx, nd in enumerate(graph.get("nodes") or []):
        name = (nd.get("name") or "").split("#", 1)[0]
        if not name or name.lower() in _PROMPT_STOPWORDS:
            continue
        try:
            cids = s.resolve_concept_ids(name)
        except Exception:
            continue
        for cid in cids:
            if cid in seen:
                continue
            seen.add(cid)
            row = con.execute(
                "SELECT name FROM entities WHERE id = ?", (cid,)).fetchone()
            if row is None:
                continue
            cname = row[0]
            _cid, deg, df, max_tf = _concept_signal(s, con, cname)
            if _is_unlinked_plain(name, deg):
                continue
            sal = _salience(s, cname, name, cid, deg, df,
                            pr_computed=pr_computed,
                            code_frac=code_frac, n_docs=n_docs,
                            max_tf=max_tf)
            if (pr_computed and "/" not in cname
                    and _token_shape_score(name) == 0.0
                    and sal < _shape0_floor(code_frac)):
                continue
            # Prefer a node that can actually carry the tldr expansion. A bare
            # concept has no body, so it contributes edges but nothing for
            # `net._body_expansion` to work with.
            body = con.execute(
                "SELECT length(coalesce(tldr,'')) FROM entities WHERE id = ?",
                (cid,)).fetchone()
            if body and body[0]:
                sal += _STM_BODY_BONUS
            scored.append((sal, idx, cid))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [cid for _sal, _idx, cid in scored[:max_seeds]]


def _enrich_rerank(
    s: Store, matches: list[str], *, max_concepts: int, root=None,
    session: "str | None" = None,
) -> list[str]:
    """Full-enrichment ranking: canonical-expanded seeds (+ STM focus) walked
    to degree 2, coalesced by how many seeds reach each node, then ranked.

    Falls back to the salience order on any failure — same contract as
    `_ppr_rerank`, because the always-on hook must never go dark."""
    from refmatrix import enrich as enrich_mod

    seed_ids: list[int] = []
    for name in matches:
        e = s.resolve_entity(name)
        if e is not None and e.kind == "concept":
            seed_ids.append(e.id)
    if not seed_ids:
        return matches
    try:
        ranked = enrich_mod.enrich_concepts(
            s, seed_ids, k=max_concepts, kinds=("concept",),
            include_seeds=True,
            hops=_enrich_hops(),
            stm_seed_ids=_stm_seed_ids(s, root, session=session) if _enrich_stm() else None,
            clique_weight=_clique_weight(),
        )
    except Exception:
        return matches
    names = [r["name"] for r in ranked]
    for name in matches:
        if name not in names:
            names.append(name)
    return names


def _net_rerank(
    s: Store, matches: list[str], *, max_concepts: int, root=None,
    session: "str | None" = None,
) -> list[str]:
    """Core clique -> tldr expansion -> corroboration cull -> ranked concepts.

    STM focus joins the core unconditionally here (not only under a flag):
    it is what gives a one-term prompt a core large enough for the
    `>1 edge` cull to mean anything. Falls back to the PPR order when the net
    comes back empty — a short prompt in a fresh session with no STM is
    exactly that case, and the always-on hook must not go dark."""
    from refmatrix import net as net_mod

    seed_ids: list[int] = []
    for name in matches:
        e = s.resolve_entity(name)
        if e is not None and e.kind == "concept":
            seed_ids.append(e.id)
    if not seed_ids:
        return matches
    try:
        ranked = net_mod.net_concepts(
            s, seed_ids, k=max_concepts, kinds=("concept",),
            include_seeds=True,
            stm_seed_ids=_stm_seed_ids(s, root, session=session),
            min_support=_net_min_support(),
            use_bodies=_net_use_bodies(),
        )
    except Exception:
        return _ppr_rerank(s, matches, max_concepts=max_concepts)
    corroborated = [r for r in ranked if r.get("support", 0) > 0]
    if not corroborated:
        # Empty net: nothing was reached by more than one core member.
        return _ppr_rerank(s, matches, max_concepts=max_concepts)
    names = [r["name"] for r in ranked]
    for name in matches:
        if name not in names:
            names.append(name)
    return names


def _net_min_support() -> int:
    """Core members that must independently reach a node for it to join the
    net. 2 is corroboration; 1 would be no cull at all."""
    try:
        return max(1, int(os.environ.get("RMX_SCAN_NET_SUPPORT", "2") or "2"))
    except ValueError:
        return 2


def _net_use_bodies() -> bool:
    """Expand the core through `tldr` bodies as well as graph edges."""
    return os.environ.get("RMX_SCAN_NET_BODIES", "1") not in (
        "0", "false", "False")


def _enrich_hops() -> int:
    try:
        return max(1, int(os.environ.get("RMX_SCAN_ENRICH_HOPS", "2") or "2"))
    except ValueError:
        return 2


def _enrich_stm() -> bool:
    """Merge STM focus into the walk seeds. On by default under `--rank
    enrich`; note that an independent-question benchmark cannot measure it,
    since there is no session to condition on."""
    return os.environ.get("RMX_SCAN_ENRICH_STM", "1") not in ("0", "false", "False")


def _assoc_rerank(
    s: Store, matches: list[str], *, max_concepts: int,
) -> list[str]:
    """Lift-scored association ranking: seeds plus the concepts whose overlap
    with the prompt's documents is most SURPRISING, rather than most massive.

    Same fallback contract as `_ppr_rerank` — the always-on hook must never go
    dark, so any failure returns the salience order untouched."""
    from refmatrix import assoc as assoc_mod
    seed_ids: list[int] = []
    for name in matches:
        e = s.resolve_entity(name)
        if e is not None and e.kind == "concept":
            seed_ids.append(e.id)
    if not seed_ids:
        return matches
    try:
        ranked = assoc_mod.rank_assoc_for_prompt(
            s, seed_ids, k=max_concepts, kinds=("concept",),
            include_seeds=True,
        )
    except Exception:
        return matches
    names = [r["name"] for r in ranked]
    for name in matches:
        if name not in names:
            names.append(name)
    return names


def _twin_key(name: str) -> str:
    """Alias-collapse key: `scan-prompt` / `scan_prompt` / `ScanPrompt` all
    map to one key, so variant twins cannot each spend a bundle slot. Anchored
    names keep their anchor — `doc#a` and `doc#b` are distinct sections, not
    twins."""
    from refmatrix.identifier import canonicalize_name
    if "#" in name:
        base, anchor = name.split("#", 1)
        return f"{canonicalize_name(base)}#{anchor.lower()}"
    return canonicalize_name(name)


def _dedup_twin_concepts(names: list[str]) -> list[str]:
    """Keep the first (best-ranked) member of each twin group, preserve order."""
    seen: set[str] = set()
    out: list[str] = []
    for n in names:
        k = _twin_key(n)
        if k in seen:
            continue
        seen.add(k)
        out.append(n)
    return out


def _render_key(name: str) -> str:
    """Cross-section dedup key. A GMD doc ingests as BOTH a doc/memory row
    `X` and a concept row `X#root` carrying the same headline — collapse the
    `#root` anchor onto its base so the pair counts as one shown row. Other
    anchors stay distinct (real sections)."""
    return _twin_key(name[:-5] if name.endswith("#root") else name)


def _is_operational_anchor(name: str) -> bool:
    """True for save-state cards, session cards and focus summaries (and
    their `#anchor` sections). These mention everything a session touched, so
    they are PPR gravity wells that win walk mass on ANY prompt. Procedural
    recall of save-states belongs to the SessionStart hook and content match
    (query-driven); the per-prompt PPR expansion must not spend bundle slots
    on them unless the prompt named them (seeds are exempt at the call site)."""
    base = name.split("#", 1)[0]
    return (base.startswith("savestate_")
            or base.startswith("session-")
            or base.startswith("focus_summary_"))


def _ppr_rerank(
    s: Store, matches: list[str], *, max_concepts: int,
) -> list[str]:
    """Seed local-push PPR on the matched concepts and return a concept list
    re-ranked by PPR mass — seeds plus the most strongly related concepts the
    prompt never named. Falls back to the salience order on any failure so the
    always-on hook can never go dark."""
    from refmatrix import ppr as ppr_mod
    seed_ids: list[int] = []
    for name in matches:
        e = s.resolve_entity(name)
        if e is not None and e.kind == "concept":
            seed_ids.append(e.id)
    if not seed_ids:
        return matches
    try:
        ranked = ppr_mod.rank_related_for_prompt(
            s, seed_ids, k=max_concepts, kinds=("concept",),
            include_seeds=True,
            clique_weight=_clique_weight(),
            coverage_alpha=_coverage_alpha(),
        )
    except Exception:
        return matches
    # Walk-DISCOVERED names face the same bar as prompt tokens; a seed the
    # prompt actually named passes through untouched. Two gates: operational
    # nodes (save-state / session cards) never spend a slot, and a plain
    # shape-0 word must clear the salience floor — the walk otherwise
    # reintroduces exactly the diffuse discourse words (`instance`) that
    # match_concepts just floored out of the seed set.
    seed_names = set(matches)
    pr_computed = None
    con, code_frac, n_docs = None, 1.0, 0
    names: list[str] = []
    for r in ranked:
        nm = r["name"]
        if nm in seed_names:
            names.append(nm)
            continue
        if _is_operational_anchor(nm):
            continue
        if "/" not in nm and _token_shape_score(nm) == 0.0:
            if pr_computed is None:   # hoist per-store constants, first need
                from refmatrix import pagerank as pr_mod2
                con = s._connect()
                pr_computed = pr_mod2.has_scores(s)
                code_frac = _code_fraction(s)
                try:
                    n_docs = s._mentions_bm25_stats(
                        s.get_linkage_id("mentions"))[0]
                except Exception:
                    n_docs = 0
            if pr_computed:
                cid, deg, df, max_tf = _concept_signal(s, con, nm)
                sal = _salience(s, nm, nm, cid, deg, df, pr_computed=True,
                                code_frac=code_frac, n_docs=n_docs,
                                max_tf=max_tf)
                if sal < _shape0_floor(code_frac):
                    continue
        names.append(nm)
    # Guarantee seeds survive even if the walk surfaced unrelated hubs: append
    # any matched concept the PPR top-k dropped, preserving salience order.
    for name in matches:
        if name not in names:
            names.append(name)
    return names


def scan_prompt(
    s: Store,
    prompt: str,
    *,
    max_tokens: int = 2000,
    per_concept_tokens: int = 600,
    max_concepts: int = 5,
    exclude_namespaces: tuple[str, ...] = ("keyword",),
    fmt: str = "text",
    include_noise: bool = False,
    rank: str = "ppr",
    composite: bool = False,
    composite_root: "str | Path | None" = None,
    composite_k: int = 3,
    composite_expand: bool = True,
    composite_max_tokens: int = 1200,
    composite_every: int = 1,
    composite_intra_edges: int = 3,
    content: bool = True,
    content_tokens: int = 600,
    degree: int = 0,
    rerank_timeout: float = 5.0,
    trace: "dict | None" = None,
    max_bytes: "int | None" = None,
    capture: "str | None" = None,
    session: "str | None" = None,
) -> str:
    """Emit context bundles for a prompt's symbols.

    `session` (task 24.2a R2): the caller's own session, used verbatim for the STM seeds and the
    composite; with none, the newest ring stands, as before.

    `trace` (task 21.1 R11), when given, receives `retrieved` — every item the bundles
    retrieved, before the cross-section dedup and the budget cut — and `delivered` — every
    item the returned text NAMES, with byte spans into it. This function only returns the
    spans; the caller emits. When `composite` is set (and
    `composite_root` names the project `.refmatrix` dir), ALSO append a GMD
    topic-composite subgraph of the session's current focus — a running
    aggregate of every prompt+result — budgeted SEPARATELY by
    `composite_max_tokens`, independent of `max_tokens`. Text mode only; JSON
    output is unchanged.

    `max_bytes` (task 25.1 R0b, 2026-11-11; task 24.6 R10, q3): the TEXT render (the relational
    form S) is fitted to at most that many UTF-8 bytes, its legend included, in render order
    (named symbols, the content matches, the other symbols, the composite), a prefix of rows;
    the rows and the composite past it are named in ONE last line, `+N more: rmx context <id>
    …`, outside the budget under its own cap (`OVERFLOW_LINE_BYTES`). `delivered` names only
    what the kept rows carry. `max_tokens` is no longer a stop on the text (q3: one budget, in
    the unit the hook cap counts, bug-552); it is accepted and unused, every bundle is built and
    the byte fit alone decides what is delivered.

    `capture` (task 31.5 S0, release A, 2026-11-15): `"full"` or `"names"` asks for the call's
    blocks for the injection capture, handed back through `trace["capture"]` (the same hand-off
    as `retrieved` / `delivered`; the returned text is unchanged). Every block is recorded in
    render order with its kind (`symbol_named`, `content`, `symbol_other`, `composite`,
    `marker`: the legend and the overflow line) and its state: `delivered`, `dropped_bytes`
    (what the `max_bytes` fit cut of a section, with its text and the cut rows' names),
    `suppressed_unchanged`, `suppressed_cadence`. Since every bundle is built for the payload
    (task 24.6 q3), no block is built for the capture alone (`built` is 0) and the two modes
    record the same blocks; `dropped_tokens` and `not_built` no longer arise here.
    `trace["composite_error"]` (bug-256) is the composite build's exception
    class and message, else None; the failure is also said on stderr, one line."""

    if capture is not None:
        if capture not in ("full", "names"):
            raise ValueError(f"scan_prompt: unknown capture mode {capture!r}")
        if trace is None or fmt == "json":
            raise ValueError("scan_prompt: capture needs the trace hand-off and the text "
                             "format (a JSON render is an answer, not a hook payload)")

    _comp_commit: list = []          # the composite's "sent" marker, committed on delivery
    # Why the composite is absent, for the capture: `build_topic_composite_pending` fills it.
    _comp_status: dict = {}
    _comp_error: list = []

    def _composite_text() -> str:
        if not composite or composite_root is None or fmt == "json":
            return ""
        try:
            from .composite import build_topic_composite_pending
            comp, commit = build_topic_composite_pending(
                s, composite_root, k=composite_k,
                expand=composite_expand, max_tokens=composite_max_tokens,
                every=composite_every, intra_edges=composite_intra_edges,
                session=session, status=_comp_status)
            if comp:
                _comp_commit.append(commit)
        except Exception as e:  # noqa: BLE001 -- bug-256: said and counted, never silent
            # bug-256 (2026-11-15): this was `except Exception: comp = ""`, so a composite
            # that failed was indistinguishable from one that was absent, and the hook's
            # `2>/dev/null` hid anything else. The payload stays as it is (no composite); the
            # failure is one stderr line for callers that keep stderr, and `composite_error`
            # on the call's capture record, counted by `rmx telemetry --context`.
            err = " ".join(f"{type(e).__name__}: {e}".split())
            _comp_error.append(err)
            print(f"rmx scan-prompt: STM composite build failed, sent without it ({err})",
                  file=sys.stderr)
            comp = ""
        return comp or ""

    cands = extract_candidates(prompt)
    _resolved: dict = {}
    matches = match_concepts(
        s, cands,
        exclude_namespaces=exclude_namespaces,
        include_noise=include_noise,
        resolved=_resolved,
    )
    if trace is not None:
        trace["concepts"] = _resolved          # task U1 D2: the cue's ids, no second lookup
    # Named identifiers get their slots BEFORE the rerank and the `max_concepts` cut (ch-bsd
    # scan-order r1 #s2, 2026-11-15): on the real hook prompt PPR kept five PageRank-central
    # plain words and cut the `scan-prompt` the prompt named, so tier 1 was empty.
    _named_lc = {c.lower() for c in cands}
    named_ids = [m for m in matches
                 if m.lower() in _named_lc and is_identifier_shaped(m)][:max_concepts]
    if matches and rank == "ppr":
        matches = _ppr_rerank(s, matches, max_concepts=max_concepts)
    elif matches and rank == "enrich":
        matches = _enrich_rerank(
            s, matches, max_concepts=max_concepts, root=composite_root, session=session)
    elif matches and rank == "net":
        matches = _net_rerank(
            s, matches, max_concepts=max_concepts, root=composite_root, session=session)
    elif matches and rank == "assoc":
        matches = _assoc_rerank(s, matches, max_concepts=max_concepts)
    # Rerankers can reintroduce a twin the salience pass already collapsed
    # (PPR expansion returns raw graph names); dedup again before the trim.
    matches = _dedup_twin_concepts(matches)
    matches = (named_ids + [m for m in matches if m not in named_ids])[:max_concepts]

    # ---- content-ranked view over the WHOLE candidate bag ------------------
    # The per-concept bundles below answer "what neighbours this term", once
    # per term, independently. That question has no notion of idf and none of
    # coverage: a bundle ranks by raw `mentions` weight (= term frequency), so
    # a COMMON prompt word with a high tf outranks a RARE one with a low tf,
    # and nothing ever prefers a document that contains several of the prompt's
    # terms over one that contains a single term many times.
    #
    # Measured on a prose corpus (eval/memaware, 90 questions): scan-prompt hit
    # @20 0.200 against 0.433 for `rmx context` over the SAME store, because
    # `vacuum` alone at tf=12 crowded out the session that actually carried
    # `sneakers` + `closet`. content_rank supplies exactly the two missing
    # terms — BM25 idf and coverage^alpha.
    #
    # This path already existed here, but only as a fallback for when NO
    # concept matched. On a corpus where every content word is a concept it
    # therefore never ran — the case that needs it most was the case that
    # could not reach it.
    #
    # grep_backstop stays OFF: scan-prompt is the always-on UserPromptSubmit
    # hook, and spawning `rg` (plus learning its hits) on every prompt would
    # tax every turn. Explicit `rmx context` carries the grep floor.
    cbundle = None
    if content and cands:
        # Shared-or-nothing reranker: `scan-prompt` is the always-on
        # UserPromptSubmit hook running in a short-lived CLI process, so it
        # uses the hub's worker if one is listening and otherwise keeps the
        # BM25 order. It must never spawn a model of its own — see
        # `reranker.shared_reranker`.
        from refmatrix.reranker import shared_reranker
        rr_why: list[str] = []
        cb = content_only_bundle(
            s, " ".join(cands),
            max_tokens=content_tokens, max_entities=10,
            # the text render admits by bytes (24.6 R10, bug-552); a JSON answer keeps tokens
            max_bytes=SECTION_BYTES if fmt != "json" else None,
            grep_backstop=False, degree=degree,
            # bounded like `memory recall`'s hook path: the probe gets 1 s,
            # the score call the rest (bug-015: the hook hung 20 s+ on a
            # broken shared worker at the client's 300 s default)
            reranker=shared_reranker(timeout=rerank_timeout,
                                     probe_timeout=min(rerank_timeout, 1.0),
                                     why=rr_why),
            # The bundle's `ref` is the candidate BAG; the reranker needs the
            # sentence the user actually typed.
            rerank_query=prompt,
        )
        # A reached-but-failed worker rides on the bundle (ch-bsd r7 #s-1);
        # a hub that is simply down adds nothing, as before.
        cb.warnings[:0] = [f"rerank skipped: {w}; BM25 order kept" for w in rr_why]
        if cb.groups:
            cbundle = cb

    # bug-325 (Q88 = a, L254): superseded memories are replaced by their live successor on
    # every bundle this hook renders (an amended one carries no pointer since task 34.2 D2). One view per call, read
    # lazily from the store the bundles came from; cycles are said once and counted in
    # `trace["supersede"]` (the generated command sends stderr to /dev/null, so the call's
    # query.log row carries the count).
    from refmatrix import supersede as supersede_mod
    sup_view: list = []
    sup_stats = {"substituted": 0, "dropped": 0, "marked": 0, "cycles": 0,
                 "skipped_endpoints": 0}

    def _view():
        if not sup_view:
            sup_view.append(supersede_mod.SupersedeView(s))
        return sup_view[0]

    def _live(b) -> None:
        """Successors in place of superseded entries (after `_retrieve`, so `retrieved` still
        names what the bundle found)."""
        st = supersede_mod.apply_to_bundle(_view(), s, b)
        for k in ("substituted", "dropped", "marked"):
            sup_stats[k] += st[k]

    # Task 34.2 D3: the memory bodies this hook renders lose their `rel:` edge lines, per
    # bundle, after `_live` (so a substituted successor's body is stripped too) and before the
    # render and the capture; the count is the call's `edge_lines_removed` (0 included).
    from refmatrix.gmd_syntax import strip_edge_lines
    edge_removed = [0]

    def _strip(b) -> None:
        """The anchor's body and every entry's body (memory `content`, Q322 = a), as cut by
        `build_context`'s byte budget (D3 `#d3-cut`: the marker stays)."""
        if b.anchor_body:
            b.anchor_body, n = strip_edge_lines(b.anchor_body)
            edge_removed[0] += n
        for es in b.groups.values():
            for e in es:
                if e.body:
                    e.body, n = strip_edge_lines(e.body)
                    edge_removed[0] += n

    def _say_cycles() -> None:
        if trace is not None:
            trace["edge_lines_removed"] = edge_removed[0]
        if sup_view:
            sup_stats["cycles"] = len(sup_view[0].cycles)
            sup_stats["skipped_endpoints"] = sup_view[0].skipped_endpoints
            for line in sup_view[0].cycle_lines():
                print(f"rmx scan-prompt: {line}", file=sys.stderr)
        if trace is not None:
            trace["supersede"] = dict(sup_stats)

    retrieved: list[dict] = []
    # Task 31.5 S0 / 24.6 R10: the capture's own cost (`build_ms`); since q3 no section is cut
    # before it is built (the byte fit below cuts and names), so nothing is built for the
    # capture alone (`built` stays 0).
    cap = {"built": 0, "build_ms": 0.0, "error": None}

    def _retrieve(b) -> None:
        retrieved.extend(bundle_items(b))

    def _set_retrieved() -> "list[dict]":
        """trace["retrieved"]: every item retrieved, once, ranked in retrieval order."""
        seen: set = set()
        uniq = []
        for it in retrieved:
            k = (it.get("entity_id"), it.get("name"), it.get("catalog_kind"))
            if k not in seen:
                seen.add(k)
                uniq.append(it)
        for rank, it in enumerate(uniq, 1):
            it["rank"] = rank
        trace["retrieved"] = uniq
        return uniq

    def _set_delivered(delivered: "list[dict]") -> None:
        for rank, it in enumerate(delivered, 1):
            it["rank"] = rank
        trace["delivered"] = delivered

    if fmt == "json":
        out = []
        _named = {c.lower() for c in cands}
        _first = [n for n in matches if n.lower() in _named and is_identifier_shaped(n)]
        _rest = [n for n in matches if n not in _first]

        def _bc(name):
            return build_context(s, name, max_tokens=per_concept_tokens, max_entities=10,
                                 degree=degree)
        # Same section order as the text path (named identifiers, content, the rest).
        blist = ([_bc(n) for n in _first] + ([cbundle] if cbundle is not None else [])
                 + [_bc(n) for n in _rest])
        for b in blist:
            _retrieve(b)
            out.append(json.loads(render_json(b)))
        text = json.dumps(out, indent=2)
        if trace is not None:
            # 21.1 ch-bsd r1 #m2 (2026-10-19): `delivered` is only an item the payload names
            # (a found span); GREEN kept unfound items with null offsets, computed the text
            # spans and then overwrote them, and left an unused `items`.
            _set_delivered([it for it in name_spans(text, _set_retrieved())
                            if it.get("offset_bytes") is not None])
        return text

    # ---- the text render: S sections (task 24.6 R10, L479) ---------------------------------
    # Each section renders as labeled sparse rows (`context.render_relational_spans`), its prose
    # after its rows in blocks labelled by kind; ranks run on across the payload, and ONE
    # `# legend` at its head names the cell codes the delivered rows use. `_finish` fits the
    # sections to `max_bytes` by UTF-8 bytes (bug-552, q3), unit by unit in render order, and
    # names every row it cut, by id, in one last line outside the budget.
    sections: "list[dict]" = []
    rank = [0]
    # Rows already rendered by an earlier section (keyed via `_render_key`).
    # The content bundle and the per-symbol bundles pull from the same graph,
    # so without this a later bundle re-prints the exact memories an earlier
    # section just showed — measured on a live prompt, ~30-40% of the spent
    # budget was duplicate rows.
    shown: set[str] = set()

    # Section order (the user, 2026-11-15: "fix the scan-prompt ordering right now").
    # The fit keeps a PREFIX of the render and cuts the tail, so the order is the ranking:
    #   1. bundles for identifier-shaped tokens the prompt NAMES (`widget_registry`, `bug-241`,
    #      `task-29.5`, a path) — the author cited them deliberately (`_token_shape_score`);
    #   2. the content-ranked bundle over the prompt's terms;
    #   3. the other matched concepts: plain words and PPR expansions;
    #   4. the composite (appended by `_finish`).
    # A section's header rides on its first row, so the fit never keeps a header alone.
    named = {c.lower() for c in cands}

    def _is_named_identifier(name: str) -> bool:
        return name.lower() in named and is_identifier_shaped(name)

    first = [n for n in matches if _is_named_identifier(n)]
    rest = [n for n in matches if not _is_named_identifier(n)]

    def _drop_shown(b) -> "tuple[bool, int]":
        """Remove rows an earlier section showed; (False, n) when nothing is left. `n` is the
        rows removed: the capture counts them per block (`dedup_rows`), never stores them."""
        removed = 0
        if shown:
            for ln in list(b.groups):
                kept = [e for e in b.groups[ln] if _render_key(e.entity.name) not in shown]
                removed += len(b.groups[ln]) - len(kept)
                if kept:
                    b.groups[ln] = kept
                else:
                    del b.groups[ln]
        return bool(b.groups), removed

    def _mark_shown(b) -> None:
        for entries in b.groups.values():
            for e in entries:
                shown.add(_render_key(e.entity.name))

    def _add_section(header: str, b, *, kind: str, dedup_rows: int,
                     cue_of: "str | None" = None,
                     tier: "tuple[str, list[str]] | None" = None) -> None:
        """One section: optional tier header + the bundle's S render. `cue_of` (task U1 D2)
        is the concept a symbol section was built for; None for the content bundle, which
        every prompt term retrieved. `tier` (task U1 L291 (1) B1) is the symbol tier's
        header and the names it lists."""
        sec = render_relational_spans(b, rank0=rank[0])
        rank[0] += len(sec.row_ids)
        sections.append({"header": header, "sec": sec, "kind": kind, "dedup_rows": dedup_rows,
                         "cue_of": cue_of, "tier": tier})

    def _content_header() -> str:
        terms = [c for c in cands if c.lower() not in _PROMPT_STOPWORDS]
        return f"# refmatrix content matches for prompt: {', '.join((terms or cands)[:8])}"

    def _tier_header(names: "list[str]") -> str:
        return f"# refmatrix context for prompt-mentioned symbols: {', '.join(names)}"

    def _live_names(names: "list[str]", kind: str) -> "tuple[list[str], dict[str, str]]":
        """bug-325: a symbol the prompt did NOT name (a PPR expansion, a plain word's concept)
        that is a superseded memory, its `#root` or a section `X#<anchor>` of it (bsd-325 r1
        B2) is replaced by each live head (a bare name by the head's name, a node by the head's
        `#root`), and a head already in the payload or in this list is not repeated; a symbol
        the prompt named is what it asked for and stays (its anchor gets the pointer line).
        Returns the names and `{head symbol: superseded}`."""
        if kind == "symbol_named" or not names:
            return names, {}
        view = _view()
        if not view:
            return names, {}
        listed = {_render_key(n) for n in names}
        out: list[str] = []
        was: dict[str, str] = {}
        for n in names:
            base, sep, _anchor = n.partition("#")
            mid = view.by_name.get(base)
            heads = view.heads_of(mid) if mid is not None else None
            if heads is None:
                out.append(n)
                continue
            new = []
            for h in heads:
                hn = view.name(h)
                sym = f"{hn}#root" if sep and s.get_entity("concept", f"{hn}#root") else hn
                if _render_key(sym) in shown or _render_key(sym) in listed or \
                        _render_key(sym) in {_render_key(o) for o in out}:
                    continue
                new.append(sym)
            if not new:
                sup_stats["dropped"] += 1
                continue
            for sym in new:
                out.append(sym)
                was[sym] = base
            sup_stats["substituted"] += 1
        return out, was

    def _symbol_sections(names: "list[str]", kind: str) -> None:
        """Render `names`' bundles under one tier header (it rides on the tier's first
        bundle). Every bundle is built: the byte fit, not a build-time stop, decides what is
        delivered, so a cut row is known and named (R10, q3)."""
        names, was = _live_names(names, kind)
        if not names:
            return
        header = _tier_header(names)
        tier = (header, list(names))
        for name in names:
            b = build_context(s, name, max_tokens=per_concept_tokens, max_entities=10,
                              degree=degree, max_bytes=SECTION_BYTES)
            if name in was:
                b.anchor_superseded = was[name]
            if b.anchor is None or not b.groups:
                continue
            _retrieve(b)
            _live(b)
            _strip(b)
            ok, removed = _drop_shown(b)
            if not ok:
                continue
            _add_section(header, b, kind=kind, dedup_rows=removed, cue_of=name, tier=tier)
            header = ""                       # the header rides on the tier's first bundle
            _mark_shown(b)

    def _finish() -> str:
        """The payload: `# legend`, the sections, the composite; fitted to `max_bytes` (the
        overflow line outside it); each delivered item's spans resolved to the payload."""
        comp = _composite_text()
        # ---- the units, in render order: (bytes, section index or None, unit, row index) ----
        units: "list[dict]" = []
        sec_start: "list[int]" = []
        for si, sd in enumerate(sections):
            sec = sd["sec"]
            tb = sec.text.encode("utf-8") + b"\n"
            prefix = ("\n" if si else "") + ((sd["header"] + "\n\n") if sd["header"] else "")
            pb = prefix.encode("utf-8")
            sd["pb"] = len(pb)
            for ui, (ua, ub, row) in enumerate(sec.units):
                chunk = tb[ua:ub if ub < len(tb) - 1 else len(tb)]
                if ui == 0:
                    chunk = pb + chunk
                units.append({"bytes": chunk, "section": si, "unit": ui, "row": row,
                              "a": ua, "b": ub})
        if comp:
            units.append({"bytes": (("\n" if units else "") + comp + "\n").encode("utf-8"),
                          "section": None, "unit": None, "row": None})
        all_codes: "dict[str, str]" = {}
        for sd in sections:
            for c, t in sd["sec"].codes.items():
                all_codes.setdefault(c, t)
        legend_full = (relational_legend(all_codes) + "\n\n").encode("utf-8") if all_codes \
            else b""
        room = None if max_bytes is None else max(0, int(max_bytes) - len(legend_full))
        used = 0
        kept_n = len(units)
        if room is not None:
            for i, u in enumerate(units):
                if used + len(u["bytes"]) > room:
                    kept_n = i
                    break
                used += len(u["bytes"])
        kept = units[:kept_n]
        cut = units[kept_n:]
        # the legend names exactly the codes the KEPT rows use
        kept_rows = {(u["section"], u["row"]) for u in kept if u["row"] is not None}
        codes: "dict[str, str]" = {}
        for si, sd in enumerate(sections):
            sec = sd["sec"]
            for ri, rid in enumerate(sec.row_ids):
                if (si, ri) in kept_rows:
                    for c in _row_codes(sec, ri):
                        codes.setdefault(c, all_codes.get(c, sec.codes.get(c, c)))
        legend = (relational_legend(codes) + "\n\n").encode("utf-8") if codes else b""
        body = b"".join(u["bytes"] for u in kept)
        cut_ids = [sections[u["section"]]["sec"].row_ids[u["row"]] for u in cut
                   if u["row"] is not None]
        comp_cut = bool(comp) and any(u["section"] is None for u in cut)
        over = _overflow_line(cut_ids, comp_cut) if (cut_ids or comp_cut) else ""
        payload = legend + body
        if over:
            text_b = payload + over.encode("utf-8")
        else:
            text_b = payload[:-1] if payload.endswith(b"\n") else payload
        text = text_b.decode("utf-8")
        # Mark the composite sent only when its unit survived the fit (ch-bsd scan-order r1
        # #s3): marking a dropped block made the next prompt suppress it as "unchanged".
        if comp and _comp_commit and not comp_cut:
            _comp_commit[0]()
        _say_cycles()
        if trace is None:
            return text
        trace["composite_error"] = _comp_error[0] if _comp_error else None
        # ---- where each section and item landed ----
        pos = len(legend)
        sec_pos: "dict[int, dict]" = {}
        for u in kept:
            si = u["section"]
            if si is not None:
                d = sec_pos.setdefault(si, {"start": pos, "units": {}})
                d["units"][u["unit"]] = pos + (sections[si]["pb"] if u["unit"] == 0 else 0)
                d["end"] = pos + len(u["bytes"])
            pos += len(u["bytes"])
        if capture is not None:
            t_blocks = time.perf_counter()
            try:
                cblocks, cerr = _capture_blocks(legend, kept, cut, over, comp, text), \
                    cap["error"]
            except Exception as e:  # noqa: BLE001 -- bug-276: the payload is kept, the
                # failure goes to the writer's guard as `capture_failed` (L178 S1)
                cblocks, cerr = [], cap["error"] or f"{type(e).__name__}: {e}"
            cap["build_ms"] += (time.perf_counter() - t_blocks) * 1000.0
            trace["capture"] = {"blocks": cblocks, "built": cap["built"],
                                "build_ms": round(cap["build_ms"], 1), "error": cerr}
        _set_retrieved()
        delivered = []
        for si, sd in enumerate(sections):
            d = sec_pos.get(si)
            if d is None:
                continue                  # a section the fit cut delivers nothing
            sec = sd["sec"]
            base = d["units"][0]          # where the section's own text starts
            # Task U1 L291 (1) B1: the bytes a section takes, so a section whose every item is
            # withheld leaves no trace. A headed section keeps its tier header: the cut starts
            # at the blank line after it; else it takes the separator before it.
            section_cut = [max(0, base - 1 if sd["header"] else d["start"]), d["end"]]
            if sd["kind"] == "content":
                # bug-348 MEH-c1 (L298 (2)): the content bundle's section goes with its own
                # `# refmatrix content matches` header, so a bundle whose every row is
                # withheld leaves no header with nothing under it. After a section it takes
                # the separator before it; as the first section, the newlines after it, so
                # what follows starts right after the legend.
                end = min(d["end"], len(text_b))
                if not si:
                    while end < len(text_b) and text_b[end:end + 1] == b"\n":
                        end += 1
                section_cut = [d["start"], end]
            kept_row_units = {row for ui, (_ua, _ub, row) in enumerate(sec.units)
                              if ui in d["units"] and row is not None}
            # the fit keeps a prefix of a section's units: one interval of the payload
            lo_u, hi_u = base, d["end"]

            def _inside(x: int, n: int, lo_u=lo_u, hi_u=hi_u) -> bool:
                return lo_u <= x and x + n <= hi_u
            for ri, it in enumerate(sec.items):
                if ri not in kept_row_units:
                    continue
                it = dict(it)
                it["cue_of"] = sd["cue_of"]
                if sd["tier"] is not None:
                    it["tier_header"], it["tier_names"] = sd["tier"][0], list(sd["tier"][1])
                it["section_cut"] = list(section_cut)
                it["offset_bytes"] = base + int(it["offset_bytes"])
                # a prose entry, a body or a block the fit cut is not this item's to cut
                extra = [(r, n) for r, n in it.get("cuts_extra") or []
                         if _inside(it["offset_bytes"] + r, n)]
                it["cuts_extra"] = extra
                for key in ("label_cut", "group_cut"):
                    g = it.get(key)
                    if g is not None and g != it["cut"] and not _inside(
                            it["offset_bytes"] + g[0], g[1]):
                        it[key] = it["cut"] if key == "group_cut" else None
                if it.get("body_offset_bytes") is not None:
                    if _inside(base + int(it["body_offset_bytes"]), int(it["body_bytes"])):
                        it["body_offset_bytes"] = base + int(it["body_offset_bytes"])
                    else:
                        it["body_offset_bytes"] = it["body_bytes"] = None
                delivered.append(it)
        _set_delivered(delivered)
        return text

    def _capture_blocks(legend: bytes, kept: list, cut: list, over: str, comp: str,
                        text: str) -> "list[dict]":
        """The call's blocks for the capture, in render order: the legend (a `marker`), each
        section (`delivered` with the bytes the fit kept; what it cut of it, or of a later
        section, `dropped_bytes`, with the cut rows' names), the composite (rendered, or why it
        is absent) and the overflow line (a `marker`). The delivered and marker texts, joined,
        are the payload."""
        from refmatrix.telemetry import capture_block
        out: "list[dict]" = []
        pieces: "list[tuple[dict, str]]" = []
        if legend:
            pieces.append((capture_block("marker", "delivered", text=legend.decode("utf-8")),
                           "legend"))
        by_sec: "dict[int, dict]" = {}
        for state, units in (("delivered", kept), ("dropped_bytes", cut)):
            for u in units:
                si = u["section"]
                if si is None:
                    continue
                d = by_sec.setdefault((si, state), {"bytes": b"", "rows": []})
                d["bytes"] += u["bytes"]
                if u["row"] is not None:
                    d["rows"].append(sections[si]["sec"].items[u["row"]].get("name"))
        for si, sd in enumerate(sections):
            for state in ("delivered", "dropped_bytes"):
                d = by_sec.get((si, state))
                if d is None:
                    continue
                names = [n for n in d["rows"] if n]
                blk = capture_block(sd["kind"], state, text=d["bytes"].decode("utf-8"),
                                    names=list(dict.fromkeys(names)),
                                    dedup_rows=sd["dedup_rows"] if state == "delivered" or
                                    (si, "delivered") not in by_sec else 0)
                pieces.append((blk, state))
        if comp:
            comp_kept = not any(u["section"] is None for u in cut)
            cu = next(u for u in kept + cut if u["section"] is None)
            pieces.append((capture_block("composite", "delivered" if comp_kept
                                         else "dropped_bytes",
                                         text=cu["bytes"].decode("utf-8"),
                                         names=_composite_names(comp)), "composite"))
        elif _comp_status.get("state") == "cadence":
            out_c = capture_block("composite", "suppressed_cadence")
            pieces.append((out_c, "x"))
        elif _comp_status.get("state") == "unchanged":
            pieces.append((capture_block("composite", "suppressed_unchanged",
                                         signature=_comp_status.get("signature")), "x"))
        if over:
            pieces.append((capture_block("marker", "delivered", text=over), "over"))
        out = [blk for blk, _k in pieces]
        # the payload drops its last newline when nothing follows it: so does its last block
        joined = "".join(b.get("text") or "" for b in out
                         if b.get("state") == "delivered")
        if joined != text and joined.endswith("\n") and joined[:-1] == text:
            for blk in reversed(out):
                if blk.get("state") == "delivered" and blk.get("text"):
                    # rebuilt, so `bytes` and `sha256` describe the text it now holds
                    blk.update(capture_block(blk["kind"], blk["state"], text=blk["text"][:-1],
                                             names=blk["names"],
                                             dedup_rows=blk["dedup_rows"]))
                    break
        return out

    _symbol_sections(first, "symbol_named")
    if cbundle is not None:
        _retrieve(cbundle)
        _live(cbundle)
        _strip(cbundle)
        ok, removed = _drop_shown(cbundle)
        if ok:
            _add_section(_content_header(), cbundle, kind="content", dedup_rows=removed)
            _mark_shown(cbundle)
    _symbol_sections(rest, "symbol_other")
    return _finish()


# Task 24.6 R10: a section's own byte budget (`build_context(max_bytes=...)`: the bundle admits
# entries by UTF-8 bytes, bug-552), a third of the scan channel's budget, so three sections can
# share it. Fixed, never derived from a call's `max_bytes`: a capped and an uncapped render build
# the same rows, and the fit names exactly what it cut (q3).
SECTION_BYTES = 3_000
# q3 (L497) / C6: the overflow line rides OUTSIDE the content's byte budget under its own cap.
OVERFLOW_LINE_BYTES = _hook_budget.SCAN_OVERFLOW_LINE_BYTES


def _row_codes(sec, ri: int) -> "list[str]":
    """The cell codes of a section's row `ri` (read back from its row line)."""
    line = sec.text.encode("utf-8")
    it = sec.items[ri]
    row = line[int(it["offset_bytes"]):int(it["offset_bytes"]) + int(it["bytes"])].decode("utf-8")
    toks = row.split(" ")
    out = []
    for t in toks[2:]:
        if t.startswith("[") or t.startswith("@") or t.startswith("n="):
            continue
        out.append(t.split(":", 1)[0])
    return out


def _overflow_line(ids: "list[str]", composite_cut: bool) -> str:
    """The one line naming what the fit cut (R10, q3): `+N more: rmx context <id> ...`, the
    ids in rank order up to `OVERFLOW_LINE_BYTES` with the printer's newline (one byte held back,
    as the curator line holds one: A1 (2), the command budget counts what is printed), then `…`;
    N is every row cut. A cut composite
    is said at its end as a second command, `; rmx focus composite` (it re-reads it), so the
    line after `+N more: ` runs as printed in a shell (A3 (1); the ids are shell-safe,
    `context.ROW_ID_ESCAPED`). `…` follows at least one id, never `rmx context` itself: when no
    id fits, the line is `+N more` (and `: rmx focus composite` for a cut composite), bug-569."""
    tail = " ; rmx focus composite" if composite_cut else ""
    head = f"+{len(ids)} more: rmx context"
    line = head
    kept = 0
    for i, rid in enumerate(ids):
        cand = f"{line} {rid}"
        rest = len(ids) - i - 1
        reserve = (len(" …".encode("utf-8")) if rest else 0) + len(tail.encode("utf-8"))
        if len(cand.encode("utf-8")) + reserve + 1 > OVERFLOW_LINE_BYTES:
            if not kept and (len(cand.encode("utf-8")) + len(tail.encode("utf-8")) + 1
                             <= OVERFLOW_LINE_BYTES):
                line, kept = cand, 1        # the first id fits; only its `…` marker does not
            elif kept:
                line += " …"
            break
        line = cand
        kept += 1
    if not kept:
        # bug-569 (bsd-0920 M2): no id fits the line, so there is no `rmx context` to print and
        # no `…` after it (`rmx context …` queried `…` as a symbol). The count says what was
        # cut; a cut composite is still named, as the one command.
        return f"+{len(ids)} more" + (": rmx focus composite" if composite_cut else "")
    return line + tail


_COMPOSITE_MEMBERS = re.compile(r"^Members: (.*)$", re.M)
_COMPOSITE_TARGET = re.compile(r"\[\[([^\]]+)\]\]")


def _composite_names(comp: str) -> "list[str]":
    """The item names a rendered composite carries, for its capture block: every printed
    topic member, then every `[[target]]` of its `rel:` lines, first occurrence order. Read
    from the composite's own render (`composite._render_gmd`, whose two line shapes these
    are), never from the payload around it."""
    names: "list[str]" = []
    for m in _COMPOSITE_MEMBERS.finditer(comp):
        names += [n.strip() for n in m.group(1).split(",") if n.strip()]
    names += _COMPOSITE_TARGET.findall(comp)
    return list(dict.fromkeys(names))
