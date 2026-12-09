"""`save-state`, `recall-state`, `handoff`: `refmatrix.cli.state_cmds`, a member of the CLI package (task 29.5, ADR 0006).

Moved out of `cli.py` by `tools/split_module.py` from `tools/split_maps/cli.json`; never
hand-edited in the move. A core name is read late as `_cli.<name>`, so a test's patch on
`refmatrix.cli` reaches this code (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
import click
from rich.markup import escape as rich_escape

from refmatrix import cli as _cli
from refmatrix.hook_reports import reported as _reported


@_cli.main.command("save-state")
@click.option("-m", "--message", default=None,
              help="Headline / notes to weave into the handoff.")
@click.option("--commit", is_flag=True,
              help="Also `git add -A && git commit` the repo (code only).")
@click.option("-s", "--session", default=None,
              help="STM session to compile. Default: active Claude session.")
@click.option("--memory-dir", "memory_dir", type=click.Path(path_type=Path),
              default=None, help="Override the curated-memory dir.")
@click.option("--dry-run", is_flag=True, help="Render to stdout; write nothing.")
@click.option("--no-lint", is_flag=True, help="Skip the GMD lint pass.")
@click.option("--promote/--no-promote", default=True, show_default=True,
              help="Also promote the condensed STM digest to durable memory.")
@click.option("--no-sync", "no_sync", is_flag=True,
              help="Skip the memory bridge (ingest-gmd --as-memory over the "
                   "memory dir) that normally runs after the handoff is "
                   "written. With --precompact the bridge is a detached daemon "
                   "job started after the save (task 1k D1); this skips it.")
@click.option("--transcript", type=click.Path(path_type=str), default=None,
              help="The session's Claude Code transcript (JSONL); its active `/goal` is "
                   "written to the handoff's {#active-goal} block. Default: the transcript "
                   "Claude Code keeps for the session id, when it exists.")
@click.option("--timeout", "timeout", type=float, default=None,
              help="One overall bound, in seconds, on the save: the savestate file is "
                   "written first, then the store commit (promote), subject filing and lint "
                   "get what is left, one attempt each. An overrun leaves the file on disk and "
                   "says the commit was deferred. Default: no overall bound.")
@click.option("--precompact", is_flag=True,
              help="The PreCompact hook form: the session and transcript come from the hook "
                   "envelope on stdin, nothing but the one-line summary instruction reaches "
                   "stdout (progress and errors go to stderr), and it exits 0 even when the "
                   "save fails, so the instruction still reaches the summary. After the save it "
                   "starts the memory bridge as a detached daemon job (it finishes after "
                   "compaction); a refused start is one stderr line and exit 1, AFTER the "
                   "instruction, for the generated wrapper to count.")
@click.option("--global", "is_global", is_flag=True,
              help="Save to the shared global store (~/.refmatrix) and the home dir's memory "
                   "dir. Without it, a directory with no project store is refused (bug-584).")
def save_state(message, commit, session, memory_dir, dry_run, no_lint, promote,
               no_sync, transcript, timeout, precompact, is_global=False):
    """Compile + persist a session handoff — the resume point for the next instance.

    SAVES, into ONE durable GMD memory (`savestate_<session>`) in the curated-
    memory dir (overwritten each call: `created:` frozen, `updated:` refreshed):

    \b
      • git state — branch, HEAD sha + subject, commits-ahead-of-trunk,
        dirty-tree / uncommitted file list, and this-session's commits
      • Focus — top of the short-term working-memory graph (heaviest symbols
        by recency-weight: files, concepts), with event count
      • Tasks — the session's task stack (active item marked)
      • Recent memories — links to the most-recently-touched memory files
      • the headline / notes passed via `-m`

    Then (unless `--no-promote`) it PROMOTES a condensed STM digest
    (`focus_summary_<session>`, mtype `session/digest`) into the durable memory
    store — topics, milestones, intent arc, touched files — so the working
    memory graduates to LTM and `recall-state` / `memory recall` find it. If a
    subject is active, the digest is filed under it (`part-of`).

    The handoff file lands OUTSIDE the repo. save-state then runs the memory
    bridge itself — `ingest-gmd --as-memory` over the whole curated-memory
    dir — so the handoff AND every memory file written this session are in
    the store before the next instance's SessionStart recall runs (the
    SessionStart hook re-runs the bridge detached, as catch-up only).
    `--no-sync` skips the bridge. `--commit` commits repo CODE only.
    `--precompact` (the PreCompact hook) starts the bridge as a detached daemon
    job after the save instead, so it finishes after compaction (task 1k D1).
    `--dry-run` renders the file to stdout and writes nothing. Mirror of
    `recall-state`.
    """
    import time as _time

    # bug-584 (L516): a store-less dir is refused before the handoff file, the promote or the
    # bridge writes anything (the PreCompact form too: its wrapper counts the exit 1).
    root = _cli._memory_write_root(
        to_global=is_global, sources=[Path(memory_dir).resolve()] if memory_dir else [])
    repo = root.parent
    today = _time.strftime("%Y-%m-%d")
    from refmatrix import verbs as _verbs

    if precompact:
        _precompact_hook(root, save=True, message=message, promote=promote,
                         memory_dir=memory_dir, lint=not no_lint, bridge=not no_sync,
                         timeout=timeout)
        return

    # ONE implementation (verbs.save_state): compose + promote + lint + file
    # under the subject + memory bridge. This command renders; --commit is
    # the CLI-only git post-step.
    # A failed promote or memory bridge after the handoff was written is the verb's
    # `SaveStateIncompleteError` (bug-212 r5, L95): render what WAS written, run `--commit`,
    # then print the verb's own message as this command's `Error:` line, exit 1.
    incomplete: "_verbs.SaveStateIncompleteError | None" = None
    try:
        res = _verbs.save_state(root, message=message, promote=promote,
                                dry_run=dry_run, session=session,
                                memory_dir=str(memory_dir) if memory_dir else None,
                                lint=not no_lint, sync=not no_sync, transcript=transcript,
                                timeout=timeout)
    except _verbs.SaveStateIncompleteError as e:
        incomplete, res = e, e.result
    except _verbs.VerbError as e:
        raise click.ClickException(str(e))
    memdir = Path(res.get("memory_dir") or _cli._default_memory_dir(repo))

    if dry_run:
        _cli.console.print(f"[dim]# would write {res['target']}[/]")
        click.echo(res["doc"])
        return

    _cli.console.print(f"[green]save-state[/] {res['target']}  "
                  f"[dim]({res['events']} events, session {res.get('session')}, "
                  f"{res.get('session_source')})[/]")
    # bsd-267 B2 (26.3 AC-5 on the path production runs): an organised index render that did
    # not land leaves MEMORY.md untouched (AC-S4), so it does not name this save-state; said
    # here, with the refusal, on ONE unwrapped line (rich would wrap it at the terminal width).
    index = res.get("index") or {}
    if index.get("unnamed"):
        said = (index.get("said") or "").splitlines()
        why = said[0].removeprefix("MEMORY.md: ") if said else index.get("outcome", "")
        click.echo(f"index: MEMORY.md does not name {index['unnamed']} "
                   f"({index.get('outcome')}): {why} -- the save-state is on disk and "
                   f"recall-state reads it")
        for extra in said[1:]:
            click.echo(f"  {extra}")
    # bug-225 r2 M1: a trunk the handoff could not read or measure is said here,
    # not only inside the written file.
    if res.get("trunk_error"):
        _cli.console.print(f"[yellow]trunk:[/] {rich_escape(res['trunk_error'])}")
    # Task 26.3: say every file the save MOVED or REMOVED in the memory dir.
    if res.get("moved_legacy"):
        _cli.console.print(f"[dim]  moved legacy top-level {Path(res['moved_legacy']).name} "
                      f"into savestates/[/]")
    if res.get("removed_duplicate"):
        # #rm-newer-copy: name the copy removed AND the copy whose `created:`
        # this save kept (the newer of the pair; `savestates/` on a tie).
        gone = Path(res["removed_duplicate"]).name
        if res.get("kept_copy") == res["removed_duplicate"]:
            _cli.console.print(f"[yellow]removed top-level {gone}[/] after writing this save "
                          f"to savestates/ (the top-level copy was the newer one; its "
                          f"created: is kept)")
        else:
            _cli.console.print(f"[yellow]removed stale top-level {gone}[/] (kept "
                          f"savestates/{gone}, the newer copy)")
    if res.get("remove_failed"):
        _cli.console.print(f"[red]could not remove the top-level save-state copy:[/] "
                      f"{res['remove_failed']} -- the walk keeps naming it as skipped")

    fin = res
    lint_out = fin.get("lint")
    if lint_out:
        tag = ("[green]lint ok[/]" if "0 error" in lint_out.lower()
               else "[yellow]lint[/]")
        _cli.console.print(f"{tag} {lint_out.splitlines()[-1]}")

    promoted = res.get("promoted")
    if promoted:
        if promoted.get("error"):
            # Not "promote skipped" on stdout with exit 0 (bug-212 r4, ruling L82,
            # 2026-11-13): a refused or failed promote leaves the STM digest out of durable
            # memory. The error itself is the verb's `SaveStateIncompleteError`, printed
            # on stderr at the end (r5, L95).
            _cli.console.print(f"[red]promote FAILED[/] -- the session digest did not reach "
                          f"durable memory; the error follows on stderr")
        elif promoted.get("queued"):
            # task-hook-writes-queue (L212, 2026-11-24; R11.4): the daemon was busy, so the
            # digest -- and its subject filing -- were queued for the next drain. Printed in
            # place of `promoted … (id=…)`: there is no id yet. Plain echo (no markup).
            click.echo(promoted.get("note") or "")
        else:
            _cli.console.print(f"[green]promoted[/] {promoted['name']} "
                          f"(id={promoted.get('id')}) → durable memory")
            if fin.get("filed_subject"):
                _cli.console.print(
                    f"[dim]  filed under subject {fin['filed_subject']}[/]")
            elif fin.get("filed_subject_error"):
                _cli.console.print(
                    f"[yellow]subject filing failed:[/] {fin['filed_subject_error']} "
                    f"— the digest landed but the subject index does not reach it")

    subj = res.get("subject")
    if subj:
        _cli.console.print(f"[dim]subject:[/] {subj.get('label')} "
                      f"(slug={subj.get('subject')})")

    sync = fin.get("sync")
    if sync:
        if sync.get("error"):
            # The error is the verb's `SaveStateIncompleteError`, on stderr at the end
            # (bug-212 r5, ch-bsd r4 s-1: this line was the whole report, on stdout, exit 0).
            _cli.console.print(f"[red]memory bridge FAILED[/] -- the error follows on stderr; "
                          f"run `rmx ingest-gmd --as-memory {memdir}` by hand once it is fixed")
        elif sync.get("deferred"):
            # Deferred behind another running ingest job (bug-212 r6, L98): a warning on
            # stderr naming the job, exit 0 -- not an `Error:` line, not a failure.
            click.echo(f"warning: memory bridge deferred: {sync['deferred']['reason']}",
                       err=True)
        else:
            # Report may quote unresolved `[[wikilinks]]`; keep them out of
            # Rich markup (which renders `[[foo]]` as `[]`).
            if sync.get("waited"):
                _cli.console.print(f"[dim]  waited for ingest job {sync.get('waited_job')}[/]")
            _cli.console.print(f"[green]memory bridge[/] {memdir} → store:")
            click.echo(sync["report"])

    # NOT re-printed here (bug-065 follow-up, caught live in this session's own
    # save-state): the bridge appends `render_memory_embed_line` to the report
    # that `click.echo(sync["report"])` just emitted, so printing it again from
    # `fin["embed"]` said "memory embed: 3 row(s)" TWICE. The structured field
    # still rides back on the result for MCP callers; the human line comes
    # from the report, once, from the renderer the bridge itself used.

    # Task 26.5 AC-6 (Q318): the organise check's one line, on STDERR only (the verb puts it
    # on the result in a marked dir, also when the save ends incomplete; never under
    # `--no-sync`, and `--precompact` never reaches here, its stdout becomes summary text).
    if res.get("organise"):
        click.echo(res["organise"], err=True)

    commit_error = None
    if commit:
        msg = f"chore(save-state): {today} {message or 'session handoff'}"
        commit_error = _save_state_commit(repo, msg)

    if incomplete is not None or commit_error is not None:
        raise click.ClickException("; ".join(str(x) for x in (incomplete, commit_error)
                                             if x is not None))


def _save_state_commit(repo: Path, msg: str) -> "str | None":
    """`git add -A` then `git commit` for `save-state --commit`; None when the commit was made
    or there was nothing to commit, else the one-line error the caller raises.

    i1e-r1-B3 (L323 (3), 2026-11-27): this ran through `_ss_sh`, which is best-effort (stdout
    only, exit code ignored, 20 s): when the generated commit-msg hook stopped the commit, its
    report went to the discarded stderr and the CLI printed "committed (nothing to commit)" and
    exited 0, with `git add -A`'s staging left behind (CLAUDE.md #no-silent-failures names
    save-state). Each step now reads its exit code and stderr; the hook's report is passed to
    stderr and the stopped checks are named. The commit's bound is the check timeout plus a
    margin (the hook runs its checks side by side, so its worst case is one timeout)."""
    import re
    import subprocess
    from refmatrix import checks as _checks
    try:
        bound = _checks.check_timeout_s() + 60.0
    except _checks.CheckError as e:
        return f"save-state --commit: {e}"
    steps = ((["git", "add", "-A"], 60.0), (["git", "commit", "-m", msg], bound))
    for argv, limit in steps:
        try:
            r = subprocess.run(argv, cwd=str(repo), capture_output=True, text=True,
                               timeout=limit)
        except subprocess.TimeoutExpired:
            return (f"save-state --commit: `{' '.join(argv[:2])}` did not finish within "
                    f"{limit:.0f}s; nothing was committed (the changes stay staged)")
        except OSError as e:
            return f"save-state --commit: `{' '.join(argv[:2])}` could not run: {e}"
        if r.returncode == 0:
            if argv[1] == "commit":
                first = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
                from rich.markup import escape
                _cli.console.print(f"[green]committed[/] {escape(first)}")
            continue
        both = (r.stdout or "") + (r.stderr or "")
        if argv[1] == "commit" and "nothing to commit" in both:
            _cli.console.print("[green]committed[/] (nothing to commit)")
            return None
        if r.stderr.strip():
            click.echo(r.stderr.rstrip(), err=True)
        stopped = sorted({m.group(1) for m in re.finditer(
            r"(?m)^rmx rules check: (\S+) (?:fail|could not run) \(", both)})
        if stopped:
            return (f"save-state --commit: the commit was stopped by the commit-msg hook's "
                    f"check(s) {', '.join(stopped)}; nothing was committed and the changes stay "
                    "staged (the report is above)")
        tail = " / ".join(ln.strip() for ln in both.splitlines() if ln.strip())[-300:]
        return (f"save-state --commit: `{' '.join(argv[:2])}` exited {r.returncode}: "
                f"{tail or '(no output)'}")
    return None


def _hook_envelope(root: Path, hook: str) -> "dict | None":
    """The hook envelope on stdin (`stm.read_hook_envelope`, the ONE parser), or None when it
    is unreadable or carries no session id (the parser says which on stderr and records it)."""
    from refmatrix import stm as stm_mod
    raw = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    return stm_mod.read_hook_envelope(raw, root=root, hook=hook, require_session=True,
                                      prose_ok=False).envelope


# task 1k D1 (L396 (3)): the bridge start gets what is left of the save's `--timeout`, never
# under this floor, so a save that spent its budget still makes one short start attempt.
PRECOMPACT_BRIDGE_FLOOR_S = 2.0


def _precompact_hook(root: Path, *, save: bool, message: "str | None" = None,
                     promote: bool = True, memory_dir: "Path | None" = None,
                     lint: bool = True, bridge: bool = True,
                     timeout: "float | None" = None) -> None:
    """PreCompact (task-compaction-as-handoff R1/R2/R4, L195, 2026-11-24): save state WITH
    promote for the envelope's session (its `transcript_path` feeds R6's goal), THEN print the
    one summary instruction (`handoff.precompact_instruction`) and nothing else, since every
    PreCompact stdout byte becomes summary instructions. Progress and failures go to stderr;
    the exit is 0 even when the save fails (lead ruling L200), so the instruction, naming the
    last good save-state, still reaches the summary. A manual `/compact <text>` saves and
    prints nothing (R4): the user's instructions are not competed with.

    `save=False` is `rmx handoff precompact`, the entry generated with
    `precompact_checkpoint=False`: no save, the instruction names the newest save-state.

    Before this, the generated `rmx save-state --no-promote` read no envelope and raised
    SessionUnresolved in every sandbox child (measured 2026-11-23, RED).

    A subagent's compaction (`agent_id` in the envelope; it carries the LEAD's session id)
    saves nothing and prints nothing, so Claude Code's own summary stands for it (bsd-cah r1
    #b-2, bug-307, 2026-11-24). `timeout` is ONE bound on the save (s-2, L203): the file is
    written first; a store commit that overruns is said as deferred, never lost.

    task 1k (L393, L396): the lead's PreCompact also removes the nudge markers (D5: a new
    crossing starts) and, after the save, starts the memory bridge as a detached daemon job
    (D1; `bridge=False` is `--no-sync`): the bridge takes 14-93 s, so it finishes after
    compaction. A refused start (no daemon, busy, an ingest already active, past the deadline)
    is D2: the instruction prints exactly as without it, then ONE stderr line naming the bridge
    and its cause, a handoffs-ledger row the next pointer names, and exit 1, which the
    generated wrapper (`hooks._counted`, hook `precompact-bridge`) counts and turns into 0."""
    import time as _time
    from refmatrix import handoff as _handoff, verbs as _verbs
    t0 = _time.monotonic()
    tag = "rmx save-state --precompact" if save else "rmx handoff precompact"
    d = _hook_envelope(root, tag) or {}
    if _handoff.is_subagent(d):
        click.echo(f"{tag}: a subagent's compaction (agent_id {d.get('agent_id')}): nothing "
                   f"saved, no instruction; Claude Code's own summary stands", err=True)
        return
    session = str(d["session_id"]) if d.get("session_id") else None
    if session:
        why = _handoff.reset_nudge(root, session)
        if why:
            click.echo(f"{tag}: {why}", err=True)
    trigger = str(d.get("trigger") or "auto")
    custom = str(d.get("custom_instructions") or "")
    saved, failed = None, False
    if save:
        if session is None:
            failed = True
            click.echo(f"{tag}: FAILED: the hook envelope carries no session_id; nothing was "
                       f"saved", err=True)
        else:
            err, incomplete = None, False
            try:
                saved = _verbs.save_state(
                    root, message=message, promote=promote, session=session,
                    memory_dir=str(memory_dir) if memory_dir else None, lint=lint, sync=False,
                    transcript=str(d.get("transcript_path") or "") or None, timeout=timeout)
            except _verbs.SaveStateIncompleteError as e:
                saved, err, incomplete = e.result, None, True   # the handoff file WAS written
                # No "bridge" word here: the bridge's own outcome is its ONE line below (D2).
                click.echo(f"{tag}: the store commit was deferred: "
                           f"{' '.join(str(e).split())}. {saved.get('target')} is on disk and "
                           f"is the durable record; a promote the daemon did not confirm is "
                           f"applied when the writer frees.", err=True)
            except _verbs.VerbError as e:
                failed, err = True, str(e)
            except Exception as e:  # noqa: BLE001 -- said on stderr; PreCompact exits 0
                failed, err = True, f"{type(e).__name__}: {e}"
            perr = ((saved or {}).get("promoted") or {}).get("error")
            promo = ((saved or {}).get("promoted") or {})
            queued = promo.get("note") if promo.get("queued") else None
            if queued and not err and not incomplete:
                # task-hook-writes-queue (L212; lead ruling L215, 2026-11-24): a QUEUED promote
                # is NOT a deferred commit. It is durable in the hook-writes spool and the daemon
                # applies it at its next drain, so stderr carries the queued note only and the
                # L204 counter (commits left undone) is not touched; counting it would report a
                # risk that does not exist (L211). Only a FAILED enqueue takes the deferral
                # path above (SaveStateIncompleteError).
                click.echo(f"{tag}: {queued}", err=True)
            _handoff.record_precompact_save(root, session, saved=bool(saved),
                                            promote_error=perr, promote_queued=queued,
                                            save_error=None if saved else err)
            if saved:
                click.echo(f"{tag}: wrote {saved.get('target')} ({saved.get('events')} events, "
                           f"session {session})"
                           + (f"; promoted {promo.get('name')}" if promo.get("id") else "")
                           + (f"; queued {promo.get('name')}" if queued else ""),
                           err=True)
            if err:
                click.echo(f"{tag}: FAILED: {' '.join(err.split())}", err=True)
    memdir = (Path(memory_dir).resolve() if memory_dir
              else _handoff.default_memory_dir(root.parent))
    refused = None
    if save and bridge:
        refused = _precompact_bridge(root, session, memdir, tag=tag, saved=saved,
                                     deadline=(t0 + float(timeout)) if timeout else None)
    if trigger == "manual" and custom.strip():
        if refused:
            raise SystemExit(1)
        return
    try:
        text = _handoff.precompact_instruction(root, session, memdir=memdir, saved=saved,
                                               save_failed=failed, checkpoint=save)
    except Exception as e:  # noqa: BLE001 -- said; a minimal instruction still prints
        click.echo(f"{tag}: could not name the handoff in the instruction: "
                   f"{type(e).__name__}: {e}", err=True)
        text = ("Compaction summary: write at most one line, naming the task in progress. "
                "Do not restate files, decisions or plans; the handoff injected after "
                "compaction is authoritative.\n")
    click.echo(text, nl=False)
    if refused:
        sys.stdout.flush()
        raise SystemExit(1)


def _precompact_bridge(root: Path, session: "str | None", memdir: Path, *, tag: str,
                       saved: "dict | None", deadline: "float | None") -> "str | None":
    """task 1k D1/D2: start the memory bridge (`_cli.start_bridge_job`, read late from `ingest_cmds` through the core, ADR 0006's
    member rule, bug-479; the one start
    `ingest-gmd --detach` uses) over the memory dir as a detached daemon job, with what is left
    of the save's deadline (`PRECOMPACT_BRIDGE_FLOOR_S` at least; `RMX_DETACH_WAIT_S` without
    one). Says the outcome in ONE stderr line, records it in the handoffs ledger, and returns
    the refusal's cause (None when the job started or there was nothing to ingest)."""
    import os
    import time as _time
    from refmatrix import handoff as _handoff
    if deadline is not None:
        budget = max(PRECOMPACT_BRIDGE_FLOOR_S, deadline - _time.monotonic())
    else:
        budget = float(os.environ.get("RMX_DETACH_WAIT_S", "10") or "10")
    try:
        job = _cli.start_bridge_job(root, [memdir], budget_s=budget)
    except _cli.BridgeStartRefused as e:
        cause = " ".join(str(e).split())
    except Exception as e:  # noqa: BLE001 -- a refusal like any other: said, counted, pointed at
        cause = " ".join(f"{type(e).__name__}: {e}".split())
    else:
        _handoff.record_precompact_bridge(root, session, job=job.get("job_id"), cause=None)
        if job.get("job_id"):
            click.echo(f"{tag}: memory bridge job {job['job_id']} started "
                       f"({job.get('files_total', 0)} files); it finishes after compaction",
                       err=True)
        else:
            click.echo(f"{tag}: memory bridge: {job.get('report') or 'nothing to ingest'}",
                       err=True)
        return None
    target = (saved or {}).get("target") or "the save-state file"
    click.echo(f"{tag}: memory bridge not started: {cause}. {target} is on disk; the next "
               f"SessionStart catch-up brings {memdir} into the store.", err=True)
    _handoff.record_precompact_bridge(root, session, job=None, cause=cause)
    return cause


def _recall_state_handoff(root: Path, memory_dir: "Path | None",
                          max_bytes: "int | None", focus_top: int = 15) -> None:
    """`rmx recall-state --handoff`, the SessionStart(compact|clear|resume) entry
    (task-compaction-as-handoff R3/R3b/R6, L195, 2026-11-24; `resume` since task 1k D7, L395):
    write the WHOLE report (task 1k D8/D9: the session-start pack and the focus context folded
    in, the source rule, the goal block, the agents' clones, versions and the bridge), byte for
    byte what `rmx recall-state --session <s>` prints (over `handoff.HANDOFF_MAX_BYTES`,
    40,000 B, the fitted report with the cut stated: bug-318, D10), to
    `<store>/handoffs/<session>.txt`, arm the session's read gate, and print only the pointer
    (path, bytes, "before any other action", "authoritative", the source rule, a refused
    PreCompact bridge's cause, the active goal), at most `--max-bytes`. A full handoff measured
    45,870 B on 2026-11-14, over the hook cap and the Bash tool's output cap; a Read carries
    neither. The file cannot be written (or the envelope names no session): one line saying
    so, then 25.1's budgeted inline report (`--max-bytes N`), exit 0. A report that cannot be
    built is one `Error:` line and exit 1, as without `--handoff`."""
    from refmatrix import handoff as _handoff, hook_budget, verbs as _verbs
    d = _hook_envelope(root, "recall-state --handoff") or {}
    if _handoff.is_subagent(d):
        # bsd-cah r1 #b-1/#b-2 (bug-307): a subagent's compaction fires the project's
        # SessionStart(compact) with the LEAD's session id. Its handoff is not the lead's: no
        # file, no gate, no pointer; Claude Code's own summary stands for the subagent.
        click.echo(f"recall-state --handoff: a subagent's {d.get('source') or 'session start'} "
                   f"(agent_id {d.get('agent_id')}): no handoff written, nothing gated",
                   err=True)
        return
    session = str(d["session_id"]) if d.get("session_id") else None
    source = str(d.get("source") or "")
    try:
        rep = _verbs.recall_state_report(root, session=session,
                                         memory_dir=str(memory_dir) if memory_dir else None,
                                         max_bytes=max_bytes, whole=True,
                                         source=source or None, focus_top=focus_top,
                                         arm=True)
        # bug-318: the file stays under the Read cap; the cut is stated in it.
        full = _handoff.fit_recall_state(rep, _handoff.HANDOFF_MAX_BYTES)[0]
        fitted = rep.get("text")
        if fitted is None:
            fitted = _handoff.fit_recall_state(
                rep, hook_budget.resolve("recall_state", None))[0]
    except _verbs.VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from e
    except Exception as e:  # noqa: BLE001 -- converted to ONE named Error: line, exit 1
        raise click.ClickException(
            " ".join(f"recall-state: {type(e).__name__}: {e}".split())) from e
    if session is None:
        out = _handoff.handoff_fallback("the hook envelope carries no session_id", fitted)
    else:
        # D2: a PreCompact bridge start refused since this session's last handoff, named once.
        bridge_cause = _handoff.last_bridge_refusal(root, session)
        try:
            written = _handoff.write_pulled_handoff(root, session, full, source=source)
        except OSError as e:
            click.echo(f"recall-state --handoff: could not write the handoff file: "
                       f"{type(e).__name__}: {e}", err=True)
            out = _handoff.handoff_fallback(f"{type(e).__name__}: {e}", fitted)
        else:
            out = _handoff.handoff_pointer(written, source=source,
                                           savestate=rep.get("savestate"),
                                           bridge_cause=bridge_cause, max_bytes=max_bytes)
    click.echo(out, nl=False)


@_cli.main.command("recall-state")
@click.option("-s", "--session", default=None,
              help="STM session to resume. Default: active Claude session.")
@click.option("--memory-dir", "memory_dir", type=click.Path(path_type=Path),
              default=None, help="Override the curated-memory dir.")
@click.option("--json", "as_json", is_flag=True,
              help="Emit the structured resume payload as JSON.")
@click.option("--max-bytes", "max_bytes", type=int, default=None,
              help="Fit the report into N UTF-8 bytes, whole blocks only (handoff head, "
                   "goal, agents, git, daemon, anomalies, excerpt, recent memories, STM "
                   "digest), with a trailer naming `rmx recall-state` when anything was cut. "
                   "The SessionStart compact|clear|resume hook passes hook_budget's "
                   "recall_state entry.")
@click.option("--handoff", "handoff_file", is_flag=True,
              help="The SessionStart compact|clear|resume hook form: write the whole "
                   "report (over 40,000 B the fitted one, cut stated) to "
                   "<store>/handoffs/<session>.txt (session from the hook envelope on "
                   "stdin), gate the session's tools until that file is Read, and print "
                   "only a pointer to it (at most --max-bytes). If the file cannot be "
                   "written, the --max-bytes report prints inline instead.")
@click.option("--focus-top", "focus_top", type=int, default=15, show_default=True,
              help="Rows of the focus block (the session's focus context, task 1k D9 10) in "
                   "the whole report and the handoff file; 0 = no focus block.")
def recall_state(session, memory_dir, as_json, max_bytes, handoff_file, focus_top):
    """Pull the prior session's handoff and orient — the mirror of save-state.

    Read-only. PULLS and reports, so the next instance starts warm instead of
    cold:

    \b
      • Latest save-state handoff (`savestate_<session>`) — the durable
        resume point: prior git state, focus, tasks, recent-memory links
      • the active goal — the save-state's `/goal`, then the status file's
        `{#active-goal}` block (handoff.md, else workflow/STATUS.md)
      • agents in flight — the launch ledger's open agents, each with its
        clone's commits, dirty count, artifact and class
      • git state — branch, HEAD, commits-ahead-of-trunk, dirty tree
      • daemon and hub — state and version against this rmx
      • the memory bridge — its newest job and the files modified since
      • Anomalies — dirty tree, unmerged/undeployed commits, a stale daemon,
        and each line of the project's `.claude/recall-checks/` (L287; only in a
        project listed in `~/.refmatrix/recall-checks.allow`)
      • the session-start memory pack and the recent memory files
      • the focus context and the STM focus digest (top symbols, topics,
        milestones, intent arc)

    `--json` emits the raw payload (what the `rmx_recall_state` MCP tool
    returns). After this, decide the next action — recall-state does not start
    work on its own.

    The text report is `handoff.recall_state_blocks`, the renderer the verb's `text` uses
    (task 25.1 R11, 2026-11-11), so the compact|clear hook's fitted output and an
    interactive run begin with the same lines. A failure is ONE `Error:` line and a non-zero
    exit, never a traceback (the user's 2026-11-10 rule).
    """
    root = _cli._root()
    if handoff_file:
        _recall_state_handoff(root, memory_dir, max_bytes, focus_top)
        return
    from refmatrix import handoff as _handoff, verbs as _verbs
    # ANY failure is one `Error:` line (bsd-251 m-5, ruling L68, 2026-11-14): only the verb's
    # `VerbError`s were converted, so a save-state with non-UTF-8 bytes (`UnicodeDecodeError`)
    # put a traceback into the compact|clear hook. A `VerbError` keeps its own words; anything
    # else is named by its type. The output is built before anything is written, so a failure
    # never leaves half a report on stdout.
    try:
        # The verb resolves (bug-109 r2 #s-2: a CLI-resolved session reached it as
        # `explicit`), after it has read the pointer-error clauses (task 21.1 D6).
        # task 1k D8/D9: the plain report is the WHOLE recall-state, the handoff file's text
        # (its head says the source rule of the session's last handoff); --json and
        # --max-bytes stay the verb's structured and budgeted forms.
        mdir = str(memory_dir) if memory_dir else None
        if not as_json and max_bytes is None:
            rep = _verbs.recall_state_report(root, session=session, memory_dir=mdir,
                                             whole=True, focus_top=focus_top)
        else:
            rep = _verbs.recall_state(root, session=session, memory_dir=mdir,
                                      max_bytes=max_bytes)
        if as_json:
            import json as _json
            out, nl = _json.dumps(rep, default=str, indent=2), True
        elif max_bytes is not None:
            out, nl = rep["text"], False
        else:
            out, nl = _handoff.fit_recall_state(rep, None)[0], False
    except _verbs.VerbError as e:
        raise click.ClickException(" ".join(str(e).split())) from e
    except Exception as e:  # noqa: BLE001 -- converted to ONE named Error: line, exit 1
        raise click.ClickException(
            " ".join(f"recall-state: {type(e).__name__}: {e}".split())) from e
    click.echo(out, nl=nl)


@_cli.main.group("handoff")
def handoff_grp():
    """Compaction and /clear as a handoff: the generated hooks behind the pulled handoff file.

    After compaction or /clear, `rmx recall-state --handoff` writes the full report to
    `.refmatrix/handoffs/<session>.txt` and injects a pointer. Until that file is Read, these
    hooks deny every other tool call of the session (`gate`), re-say the pointer on every
    prompt (`remind`), and record the Read (`pulled`); a missing or unreadable file stands the
    gate down in one line. `rmx telemetry --context` reports the pulls and stand-downs.
    Generated by `rmx install-hooks`; not for interactive use (task-compaction-as-handoff,
    L195, 2026-11-24)."""


@handoff_grp.command("gate")
def handoff_gate():
    """PreToolUse: deny every tool call but a Read of the unread handoff file (JSON
    `permissionDecision: deny` at exit 0); a missing or unreadable file stands the gate down
    in one line. Never exit 2 (bsd-cah r1 #s-1): any failure here allows the call, loudly."""
    from refmatrix import handoff as _handoff
    root = _cli._root()
    d = _hook_envelope(root, "handoff gate")
    if d is None:
        return
    verdict, msg = _handoff.gate_decision(root, d)
    if verdict == "deny":
        click.echo(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": msg}}))
        return
    if verdict == "stand_down":
        # One line, on stdout as Claude Code's `systemMessage` (shown to the user): the call
        # proceeds, nothing is decided for the permission system.
        click.echo(json.dumps({"systemMessage": msg}))


@handoff_grp.command("pulled")
def handoff_pulled():
    """PostToolUse(Read): a Read of the session's handoff from its start lifts the gate and
    records the pull (path, bytes, seconds since the file was written)."""
    from refmatrix import handoff as _handoff
    root = _cli._root()
    d = _hook_envelope(root, "handoff pulled")
    if d is None:
        return
    try:
        got = _handoff.record_pull(root, d)
    except OSError as e:
        raise click.ClickException(
            f"handoff pulled: could not record the pull: {type(e).__name__}: {e}") from e
    if got and got.get("stood_down"):
        click.echo(json.dumps({"systemMessage": got["stood_down"]}))


@handoff_grp.command("remind")
@_reported("handoff remind", root=lambda: _cli._root())
def handoff_remind():
    """UserPromptSubmit: the one-line pointer while the session's handoff is unread; and a STOP
    alert of the watch the post-compaction hook started, said once (A1, L580 (2):
    `handoff.watch_alert_line`). A marker that cannot be removed is one stderr line and exit 1."""
    from refmatrix import handoff as _handoff
    root = _cli._root()
    d = _hook_envelope(root, "handoff remind")
    if d is None:
        return
    agent = _handoff.is_subagent(d)
    line = _handoff.remind_line(root, d.get("session_id"), agent=agent)
    if line:
        click.echo(line)
    if agent:
        return
    alert, problem = _handoff.watch_alert_line(root)
    if alert:
        click.echo(alert)
    if problem:
        click.echo(f"rmx handoff remind: {problem}", err=True)
        raise SystemExit(1)


@handoff_grp.command("precompact")
def handoff_precompact():
    """PreCompact with the checkpoint off (`precompact_checkpoint=False`): no save; print the
    one-line summary instruction naming the newest save-state and the handoff file."""
    _precompact_hook(_cli._root(), save=False)


@handoff_grp.command("nudge")
def handoff_nudge():
    """PostToolUse / UserPromptSubmit (task 1k D3-D6, L393, L396): once the context in use
    passes 85% of the way to the auto-compact point, ONE line telling the lead to run
    /save-state now with no commit and no deploy, as JSON `additionalContext`; then nothing
    until the next PreCompact. The generated command answers most calls in bash first (a
    subagent, the `.nudged` marker, a `.point` that is off, usage below the point); a failure
    (`nudge-off` for an unknown window, once per session; a garbage transcript, or a missing
    one after the session's first read: before it the file is not written yet, bug-599) is
    one stderr line and exit 1, which the generated wrapper counts."""
    from refmatrix import handoff as _handoff
    root = _cli._root()
    d = _hook_envelope(root, "handoff nudge")
    if d is None:
        raise SystemExit(1)             # the parser said why on stderr and recorded it
    line, problem = _handoff.nudge(root, d)
    if line:
        click.echo(json.dumps({"hookSpecificOutput": {
            "hookEventName": str(d.get("hook_event_name") or "PostToolUse"),
            "additionalContext": line}}))
    if problem:
        click.echo(f"rmx handoff {problem}", err=True)
        raise SystemExit(1)


@handoff_grp.command("agent")
@click.option("--event", "event", type=click.Choice(["launch", "stop", "check"]),
              required=True,
              help="launch: the PostToolUse(Agent) row; stop: the SubagentStop row (refused while "
                   "a background run of the agent still runs, L580); check: "
                   "the PreToolUse(Agent) warning when no mod serves the agent's rmx tools.")
def handoff_agent(event):
    """PostToolUse(Agent) / SubagentStop: one row of the subagent launch ledger,
    `.refmatrix/agents/launches.jsonl`, which `rmx recall-state` reads after a /clear or a
    restart (Q141, L367, 2026-11-30; `agent_ledger`). Prints nothing on stdout (hook text is
    paid in tokens). A row that cannot be written, or a ledger reap that failed, is one stderr
    line and exit 1, which the generated wrapper counts in `hook_failures.jsonl`.

    `--event stop` first runs the stop check (L580 (1), bug-487 prevented;
    `agent_ledger.stop_check`): while a background run the agent started is still running it
    prints ONE `{"decision": "block", "reason": ...}` object (the stop is refused: "poll the
    run inside your turn") and writes no stop row. A transcript it cannot read allows the stop,
    one stderr line and exit 1, counted.

    `--event check` (PreToolUse `Agent`; 0930-B1, L525): when the definition of the type about
    to start lists an `mcp__rmx__` tool and `RMX_MOD_LIVE` is unset or stale, ONE JSON object
    whose `additionalContext` and `systemMessage` say the agent gets no rmx tool
    (`agent_ledger.check`); exit 0, never a deny. An unreadable definition is one stderr line
    and exit 1, counted."""
    from refmatrix import agent_ledger
    root = _cli._root()
    d = _hook_envelope(root, f"handoff agent --event {event}")
    if d is None:
        raise SystemExit(1)             # the parser said why on stderr and recorded it
    if event == agent_ledger.CHECK_EVENT:
        try:
            warning = agent_ledger.check(root, d)
        except (OSError, ValueError) as e:
            click.echo(f"rmx handoff agent: no check: {type(e).__name__}: {e}", err=True)
            raise SystemExit(1) from e
        if warning:
            click.echo(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                          "additionalContext": warning},
                                   "systemMessage": warning}))
        return
    problems: "list[str]" = []
    if event == "stop":
        # L580 (1): a stop with a background run of the agent still running is refused, and
        # writes no stop row (the agent did not stop).
        reason, problems = agent_ledger.stop_check(d)
        if reason:
            click.echo(json.dumps({"decision": "block", "reason": reason}))
            for p in problems:
                click.echo(f"rmx handoff agent: {p}", err=True)
            if problems:
                raise SystemExit(1)
            return
    for p in problems:
        click.echo(f"rmx handoff agent: {p}", err=True)
    try:
        _row, res = agent_ledger.record(root, d, event)
    except (OSError, ValueError) as e:
        click.echo(f"rmx handoff agent: no {event} row written: {type(e).__name__}: {e}",
                   err=True)
        raise SystemExit(1) from e
    if res.reap_error:
        click.echo(f"rmx handoff agent: the {event} row was written; the ledger reap failed: "
                   f"{res.reap_error}", err=True)
        raise SystemExit(1)
    if problems:
        raise SystemExit(1)
