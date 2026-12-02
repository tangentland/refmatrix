"""`scan-prompt`: `refmatrix.cli.scan_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import time
from pathlib import Path
import click
from refmatrix.telemetry import log_query

from refmatrix import cli as _cli


@_cli.main.command("scan-prompt")
@click.argument("query", required=False)
@click.option("--text", default=None,
              help="Prompt text — alias of the positional QUERY; else read "
                   "from stdin.")
@click.option("--stdin-json", is_flag=True,
              help="Force-parse stdin as a UserPromptSubmit JSON envelope "
                   "({\"prompt\": ...}). A raw piped envelope is auto-detected "
                   "as JSON too, so the braces are no longer indexed as prose.")
@click.option("--max-tokens", default=2000, type=int)
@click.option("--per-concept-tokens", default=600, type=int)
@click.option("--max-concepts", default=5, type=int)
@click.option("--exclude-namespace", multiple=True, default=("keyword",),
              help="Drop noise namespaces (default: keyword). import/ is kept "
                   "so prompts mentioning module names get useful bundles.")
@click.option("--full", "include_noise", is_flag=True,
              help="Include noise-marked concepts when matching.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text")
@click.option("--degree", default=0, type=int, show_default=True,
              help="Seeded-PPR walk reach for the emitted bundles. DORMANT "
                   "(0) until the helix phase-2 measurement window closes — "
                   "then the hook config flips to --degree 1 (measured "
                   "token-neutral at hook budgets, ~70ms warm via the "
                   "adjacency cache).")
@click.option("--rank",
              type=click.Choice(["salience", "ppr", "enrich", "net", "assoc"]),
              default="ppr", show_default=True,
              help="Concept selection. 'ppr' (default) seeds local-push "
                   "personalized PageRank on the matched concepts and also "
                   "surfaces strongly-related concepts the prompt never named; "
                   "'enrich' walks the seeds (plus the session's STM focus) to "
                   "degree 2 and ranks by how many seeds independently reach "
                   "each node, rather than by diffused mass; 'net' links the "
                   "prompt's concepts (plus STM focus) into a core clique, "
                   "expands via graph edges AND tldr bodies, then keeps only "
                   "nodes more than one core member reached; "
                   "falls back to 'salience' if the walk can't seed. "
                   "'assoc' keeps the concepts whose overlap with the prompt's "
                   "documents is most SURPRISING (lift over base rate) rather "
                   "than most massive, which is the correction PPR's diffused "
                   "mass does not make; "
                   "'salience' ranks only the prompt's own matched concepts "
                   "(shape+idf+PageRank prior).")
@click.option("--content/--no-content", default=True, show_default=True,
              help="Prepend a content-ranked (BM25 idf + coverage) bundle over "
                   "ALL the prompt's terms, ahead of the per-concept graph "
                   "bundles. The per-concept view ranks by raw term frequency "
                   "within one term at a time, so it cannot prefer a document "
                   "covering several of the prompt's terms — on prose that "
                   "costs more than half the recall.")
@click.option("--content-tokens", default=600, type=int, show_default=True,
              help="Token budget for the content-ranked bundle. Counts against "
                   "--max-tokens, so the graph bundles get what is left.")
@click.option("--composite/--no-composite", default=True, show_default=True,
              help="Append a GMD topic-composite subgraph of the session's "
                   "current STM focus (the running aggregate of every "
                   "prompt+result), budgeted SEPARATELY from --max-tokens.")
@click.option("--composite-max-tokens", default=1200, type=int, show_default=True,
              help="Floor budget for the composite; autoscales up with session "
                   "depth to a ceiling (RMX_STM_COMPOSITE_TOKENS_MAX). "
                   "Independent of --max-tokens.")
@click.option("--composite-k", default=3, type=int, show_default=True,
              help="Max topic clusters rendered in the composite.")
@click.option("--no-composite-expand", "composite_no_expand", is_flag=True,
              help="Build the composite from STM focus only — skip long-term "
                   "graph expansion (no build_context calls).")
@click.option("--composite-every", default=1, type=int, show_default=True,
              help="Inject the composite only every Nth turn (env "
                   "RMX_STM_COMPOSITE_EVERY). 1 = every turn; higher throttles "
                   "the per-prompt injection. Focus graph still updates each "
                   "turn — only the emitted block is suppressed on skips.")
@click.option("--composite-intra-edges", default=3, type=int, show_default=True,
              help="Per-topic cap on GROUNDED intra-cluster edges (env "
                   "RMX_STM_COMPOSITE_INTRA_EDGES). Real typed graph verbs "
                   "(calls/defines/depends-on…) between focus members, replacing "
                   "the old weak co-occurs dump. 0 = drop the block.")
@click.option("--timeout", "timeout", type=float, default=5.0, show_default=True,
              help="Budget in seconds for the shared-worker rerank of the content "
                   "bundle (probe 1 s, score the rest); past it the BM25 order "
                   "stands. The generated UserPromptSubmit hook passes 5.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="UTF-8 byte cap of the text output, whole blocks only, with a one-line "
                   "omitted trailer. Default: refmatrix.hook_budget's scan_prompt entry "
                   "(RMX_HOOK_BUDGET_BYTES overrides). Text format only.")
def scan_prompt_cmd(query, text, max_tokens, per_concept_tokens, max_concepts,
                    exclude_namespace, include_noise, fmt, stdin_json, rank,
                    degree,
                    composite, composite_max_tokens, composite_k,
                    composite_no_expand, composite_every,
                    composite_intra_edges, content, content_tokens, timeout, max_bytes):
    """Read a prompt; emit context bundles for symbols it mentions.

    Designed for the Claude Code UserPromptSubmit hook. Output goes to stdout,
    which Claude Code injects as additional context for the turn. Accepts the
    prompt as a positional QUERY, --text, or stdin (raw prose or a JSON
    envelope — auto-detected).

    Also appends (default on) a GMD topic-composite subgraph of the session's
    current focus — a running aggregate of every prompt+result — with its own
    autoscaling token budget, so it never robs the prompt-symbol context.
    """
    from refmatrix.scan import scan_prompt
    from refmatrix import hook_budget as _hb, stm as stm_mod, telemetry as _tel
    from refmatrix.context import annotate_items

    # Task 25.1 R0b: the text render is byte-capped (a JSON render is a structured answer, not
    # a hook payload, so a cap is refused there rather than silently ignored).
    if fmt == "json":
        if max_bytes is not None:
            raise click.ClickException("--max-bytes caps the text format; drop it or "
                                       "use --format text")
        cap = None
    else:
        try:
            cap = _hb.resolve("scan_prompt", max_bytes)
        except ValueError as e:
            raise click.ClickException(str(e)) from e

    # Positional QUERY > --text > stdin (JSON envelope auto-detected).
    prompt, envelope = _cli._resolve_query_env(query, text, stdin_json=stdin_json,
                                          read_stdin=True)
    if not prompt.strip():
        return
    # L423 (1), 2026-12-01 (0.90.4, ported from master's `verbs.scan_prompt` gate, which needs
    # 24.2a's verb): `rmx switch scan-prompt off` pauses the hook's push, so scan-prompt can be
    # compared with tool-keyed injection. The INVOCATION decides: only the hook's text render
    # is paused; an explicit `rmx scan-prompt` still answers. Paused: nothing printed, nothing
    # written (no query row, no events, no capture record, no hold-out).
    if fmt == "text" and _tel.invocation_source() == "hook":
        from refmatrix import switches as _sw
        sw = _sw.state(_cli._root(), "scan-prompt")
        if sw.marker_error:
            # An unreadable marker is not an answer (the walk fell through it), but it is SAID
            # where the hook keeps it (bsd-0904 B2, L426): the generated command discards
            # stderr, so the report goes to `switches.hook_reports_log()`, which `rmx switch
            # scan-prompt` prints.
            _sw.say_hook_report("scan-prompt", (
                f"marker UNREADABLE ({sw.marker_error}); the switch reads "
                f"{'ON' if sw.on else 'OFF'} (rule: {sw.rule})"))
        if not sw.on:
            return
    composite_root = _cli._root() if composite else None
    # Task 21.1 R4/R9: the row's and the events' session, resolved ONCE (the hook's
    # envelope first; null when nothing resolves — never the newest ring).
    session = _tel.resolve_event_session(_cli._root(), envelope)
    # Task 31.5 S0 (release A, 2026-11-15): the injection capture's switch and mode, read ONCE
    # per call. A JSON render is an answer, not a hook payload: never captured (R0.3).
    capture = _tel.capture_state(_cli._root()) if fmt == "text" else None
    capture_mode = capture.mode if capture is not None else None
    # Task U1 D3-D7: the hold-out plan, read ONCE when the call starts (None unless this is the
    # hook's text payload). With the store's rate above 0 and no record possible, it already
    # said so on stderr (which the generated command discards, so the row counts it too, T5).
    from refmatrix import use_observations as _uo
    uo_plan = (_uo.plan(_cli._root(), channel="scan_prompt", invocation=_tel.invocation_source(),
                        session=session) if fmt == "text" else None)
    gate = _uo.gate_terms(prompt) if uo_plan is not None else []

    def _run(s):
        trace: dict = {}
        with log_query(s, kind="scan", body=prompt[:200], source="scan-prompt",
                       session=session) as tlog:
            result = scan_prompt(
                s, prompt,
                max_tokens=max_tokens,
                per_concept_tokens=per_concept_tokens,
                max_concepts=max_concepts,
                rank=rank,
                degree=degree,
                exclude_namespaces=tuple(exclude_namespace),
                include_noise=include_noise,
                fmt=fmt,
                composite=composite,
                composite_root=composite_root,
                composite_k=composite_k,
                composite_expand=not composite_no_expand,
                composite_max_tokens=composite_max_tokens,
                content=content,
                content_tokens=content_tokens,
                composite_every=composite_every,
                composite_intra_edges=composite_intra_edges,
                rerank_timeout=timeout,
                trace=trace,
                # One byte held back for the newline click.echo writes below: the cap is
                # on what the hook PRINTS (2026-11-13: a text of exactly `cap` bytes was
                # cap+1 on the wire).
                max_bytes=None if cap is None else max(1, cap - 1),
                capture=capture_mode,
            )
            tlog.cardinality = result.count("=== context for") if result else 0
            # bug-325: the call's successor substitutions and supersedes cycles, on its row
            # (the generated command discards stderr, so a cycle is COUNTED here).
            sup = trace.get("supersede") or {}
            tlog.extra.update({f"supersede_{k}": int(v) for k, v in sup.items()})
            # The item rows' partitions, read on the store that served them (R10).
            annotate_items(s, trace.get("retrieved") or [])
            annotate_items(s, trace.get("delivered") or [])
            held: list = []
            if uo_plan is not None and result:
                result, held = _scan_holdout(s, uo_plan, result, trace, gate)
            if uo_plan is not None and uo_plan.skip:
                tlog.extra["holdout_skipped"] = uo_plan.skip
            if held:
                tlog.extra["held_out"] = len(held)
        return result, trace, tlog.query_id, held

    out, trace, qid, held = _cli._replica_read(_run)
    payload = None
    if out:
        click.echo(out)
        payload = (out + "\n").encode("utf-8")
    # R11: the scan_prompt channel's ONE emission, after the payload is written; the phase
    # inputs come from ONE pre-prompt state read (R9), never a second read of live files.
    # bug-268 (2026-11-15): a focus graph of the wrong shape raised here, after the payload,
    # and the call exited 1 with no events; it is now counted (`stm_error`), never raised.
    root = _cli._root()
    phase, stm_error = stm_mod.phase_fields_checked(root, session, prompt, t0=_cli._PROC_WALL_T0,
                                                    prompt_time=True)
    obs = None
    if uo_plan is not None:
        # D2b: the activity mode over the ring as it stood before this prompt.
        mode, mode_n = _uo.mode_counts(root, session, phase.get("stm_events_n"))
        obs = uo_plan.obs(cue_n=len(gate), mode=mode, mode_n=mode_n)
    _tel.emit_call(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                   session=session, query_id=qid,
                   retrieved=trace.get("retrieved") or [],
                   delivered=(trace.get("delivered") or []) if payload else [],
                   payload=payload, block_id=_tel.RECALL_BLOCK_IDS["scan_prompt"],
                   # bug-348: a hold-out that cut every section (the content bundle is cut
                   # whole too now) prints nothing, and its held_out rows are still the
                   # observation; `held` is empty whenever no hold-out ran.
                   phase=phase, held=held, obs=obs)
    if capture_mode is not None:
        # Task 31.5 R0.2: ONE capture record per call, after the payload is printed. The
        # outcome lives on the record; the query.log row is already written (R0.2-outcome).
        cap_info = trace.get("capture") or {}
        _tel.write_capture(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                           session=session, query_id=qid, prompt=prompt, budget_bytes=cap,
                           max_tokens=max_tokens, payload=payload, mode=capture_mode,
                           blocks=cap_info.get("blocks") or [],
                           blocks_error=cap_info.get("error"),
                           capture_built=int(cap_info.get("built") or 0),
                           build_ms=float(cap_info.get("build_ms") or 0.0),
                           composite_error=trace.get("composite_error"),
                           stm_error=stm_error, t0=time.perf_counter())


def _scan_holdout(s, plan, result: str, trace: dict, gate: "list[str]") -> "tuple[str, list]":
    """Task U1 D2/D3 on scan-prompt's text payload: the cue and path of every delivered item
    (ONE read on the snapshot `s` the call already holds), then the plan's chosen items cut out
    of the payload, nothing in their place. `trace["delivered"]` becomes what stays (offsets
    moved); returns (the payload text, the withheld items with their retrieved rank)."""
    from refmatrix import use_observations as _uo
    delivered = trace.get("delivered") or []
    # The concepts the scan already resolved its candidates to (`match_concepts`), so the cue
    # costs no second concept lookup; only the items' paths are read.
    resolved = trace.get("concepts") or {}
    term_ids, name_ids = _uo.cue_from_resolved(gate, resolved)
    _t, _n, paths = _uo.cue_and_paths(
        s, [], [], [i for it in delivered if (i := it.get("entity_id")) is not None])
    _uo.set_paths(delivered, paths, Path(s.root).parent)
    _uo.annotate(delivered, term_ids=term_ids, name_ids=name_ids,
                 names=_uo.name_map((n, c) for n, (c, _tok) in resolved.items()), terms=gate)
    chosen = plan.select(delivered)
    if not chosen:
        return result, []
    base = result.encode("utf-8")
    # L291 (1) B1: a symbol section whose every item is withheld goes whole (`section_cut`).
    sections = [tuple(c) for it in delivered if (c := it.get("section_cut"))]
    # L298 (2): a group whose every entry is withheld goes with its label.
    sections += [(int(it["offset_bytes"]) + int(g[0]), int(it["offset_bytes"]) + int(g[0])
                  + int(g[1])) for it in delivered
                 if (g := it.get("group_cut")) and it.get("offset_bytes") is not None]
    gone: list = []
    payload, kept, done = _uo.withhold(base, delivered, chosen, extra=sections, applied=gone)
    # L317 (bug-348): a kept pathless anchor whose every entry went is cut with its section, as
    # rate 0 drops a bundle with nothing left to show: retrieved, not delivered, not held out.
    drop = _uo.emptied_anchors(delivered, done)
    held_idx = done
    if drop:
        gone = []
        payload, kept, done = _uo.withhold(base, delivered, sorted(set(done) | set(drop)),
                                           extra=sections, applied=gone)
        held_idx = [i for i in done if i not in set(drop)]
    held = _uo.held_rows(delivered, held_idx, trace.get("retrieved") or [])
    if done:
        # L291 (1) B1 the tier headers name no removed section; L291 (9) M1 the footers count
        # what is left. Both edit the cut payload (the kept items' offsets move with them).
        payload, kept = _uo.apply_edits(
            payload, kept, _uo.header_edits(payload, delivered, gone)
            + _uo.footer_edits(base, payload, delivered, done, gone))
    trace["delivered"] = kept
    return payload.decode("utf-8"), held
