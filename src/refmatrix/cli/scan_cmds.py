"""`scan-prompt`: `refmatrix.cli.scan_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import time
from pathlib import Path
import click
from refmatrix.hook_reports import reported as _reported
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
@click.option("--max-tokens", default=2000, type=int,
              help="Accepted and unused (task 24.6 q3): the text is fitted to the "
                   "channel's byte budget (--max-bytes). Kept so installed hooks that "
                   "still pass it keep working until their install window.")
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
              help="Token budget for the content-ranked bundle.")
@click.option("--composite/--no-composite", default=True, show_default=True,
              help="Append a GMD topic-composite subgraph of the session's "
                   "current STM focus (the running aggregate of every "
                   "prompt+result), budgeted by --composite-max-tokens.")
@click.option("--composite-max-tokens", default=1200, type=int, show_default=True,
              help="Floor budget for the composite; autoscales up with session "
                   "depth to a ceiling (RMX_STM_COMPOSITE_TOKENS_MAX). "
                   "Independent of the scan's byte budget.")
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
@_reported("scan-prompt", root=lambda: _cli._root())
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
    from refmatrix import telemetry as _tel, verbs as _verbs

    # Positional QUERY > --text > stdin (JSON envelope auto-detected).
    prompt, envelope = _cli._resolve_query_env(query, text, stdin_json=stdin_json,
                                          read_stdin=True)
    if not prompt.strip():
        return
    root = _cli._root()
    # Task 21.1 R4/R9: the row's and the events' session, resolved ONCE (the hook's
    # envelope first; null when nothing resolves — never the newest ring).
    session = _tel.resolve_event_session(root, envelope)
    # Task 24.2a R4, D7: the body is the `rmx_scan_prompt` verb's; this command maps its options
    # and echoes the payload. It stands for the UserPromptSubmit hook, so a text render is the
    # push (the injection capture record), as it was before the move; whether U1's hold-out
    # applies still follows the call's own invocation (`hook`), never this command's `hook_event`.
    echoed: list = []

    def _deliver(out: str) -> None:
        click.echo(out)
        echoed.append(out)
    try:
        with _verbs.caller(hook_event="UserPromptSubmit" if fmt == "text" else None):
            res = _verbs.scan_prompt(
                root, text=prompt, session=session, max_tokens=max_tokens,
                per_concept_tokens=per_concept_tokens, max_concepts=max_concepts,
                exclude_namespace=list(exclude_namespace), include_noise=include_noise,
                fmt=fmt, degree=degree, rank=rank, content=content,
                content_tokens=content_tokens, composite=composite,
                composite_max_tokens=composite_max_tokens, composite_k=composite_k,
                composite_no_expand=composite_no_expand, composite_every=composite_every,
                composite_intra_edges=composite_intra_edges, timeout=timeout,
                max_bytes=max_bytes, partition=_cli._resolve_partition(),
                wall_t0=_cli._PROC_WALL_T0,
                # The payload is printed as soon as it exists, BEFORE the call's events and
                # capture record are written: a failure there never costs the hook its output.
                deliver=_deliver)
    except _verbs.VerbError as e:
        raise click.ClickException(str(e)) from e
    if res.get("text") and not echoed:
        click.echo(res["text"])
