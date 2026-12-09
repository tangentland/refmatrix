"""Session handoff core — save-state (write) and recall-state (resume).

The shared, UI-free engine behind both `rmx save-state` / `rmx recall-state`
(CLI) and the `rmx_save_state` / `rmx_recall_state` MCP tools. Pure data in,
structured dict out — no `click`, no `console`, so the same logic serves a
terminal render and a JSON-RPC tool result without divergence.

What flows through here:

- **save-state** compiles ONE durable GMD handoff memory from the live session:
  git facts (branch / HEAD / commits-ahead / dirty tree), the short-term
  working-memory focus graph (top weighted symbols), the task stack, and links
  to recently-touched memories. It writes that file to the curated-memory dir,
  refreshes the MEMORY.md index, and (by default) PROMOTES a condensed STM
  digest into the durable memory store so the working memory graduates to LTM.

- **recall-state** is the mirror resume pass: it PULLS the latest save-state
  handoff memory, the live session's STM focus digest, the most-recent memories,
  the git state, and daemon health — everything the next instance needs to
  orient before acting.

This module imports only `stm` / `daemon` / `discovery` / `store` (all lazily),
never `cli`, so it is safe to import from the MCP process.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

# Shell/path tokens that pollute the STM focus graph (Bash hooks extract them
# from command lines). Dropped from the handoff Focus section so it surfaces
# real symbols, not `echo`/`grep`/the home-dir path.
_SS_FOCUS_NOISE = {
    "bash", "sh", "echo", "grep", "rg", "cat", "sed", "awk", "ls", "cd", "cp",
    "mv", "rm", "head", "tail", "git", "python", "python3", "pip", "rmx",
    "rtk", "def", "src", "tests", "true", "false", "null", "none", "self",
    "users", "tholley", "claude_tools", "tmp", "dev", "out", "tee", "sleep",
    "import", "from", "print", "the", "and", "for",
}


def default_memory_dir(repo: Path) -> Path:
    """The curated-memory dir for a project: `~/.claude/projects/<slug>/memory`,
    where the slug is Claude Code's lossy cwd encoding (`/` and `_` → `-`).
    `repo` is the .refmatrix root's parent."""
    slug = str(repo.resolve()).replace("/", "-").replace("_", "-")
    return Path.home() / ".claude" / "projects" / slug / "memory"


# ---- low-level helpers (moved verbatim from cli.py) ------------------------


def _ss_clean_focus(nodes: list[dict], limit: int = 15) -> list[dict]:
    """Drop shell/path noise; keep code/doc refs and real concepts."""
    out = []
    for nd in nodes:
        name = nd.get("name", "")
        if nd.get("kind") in ("code", "doc"):
            out.append(nd); continue
        if name.lower() in _SS_FOCUS_NOISE:
            continue
        out.append(nd)
        if len(out) >= limit:
            break
    return out[:limit]


def _ss_sh(args: list[str], cwd: Path, *, timeout: float = 20) -> str:
    """Best-effort subprocess capture; '' on any failure (never raises)."""
    try:
        r = subprocess.run(args, cwd=str(cwd), capture_output=True,
                           text=True, timeout=max(0.1, float(timeout)))
        return r.stdout.strip()
    except Exception:
        return ""


_SS_TRUNK_FALLBACK = ("origin/main", "origin/master", "main", "master")


def _ss_git_run(repo: Path, *args: str, timeout: float = 20) -> tuple[int | None, str, str]:
    """(exit code, stdout, stderr) of one git call; exit None when git could not run
    (OSError, or the timeout: 20 s, or 2 s per call on an agent's clone, task 1k D9 3). Unlike
    `_ss_sh` it lets the caller tell "not found" from "failed" -- the trunk reads need that
    (bug-225 r2, ruling L96)."""
    try:
        r = subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                           text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "", f"{type(e).__name__}: {e}"
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def _ss_git_failure(args: tuple[str, ...], rc: int | None, out: str, err: str) -> str:
    """One way to say a git call failed: the command, then how, in git's own words
    (bug-225 r3: "is corrupt" / "expected commit type" name the cause; a paraphrase
    would not). Multi-line stderr is joined with " / " so it stays one doc line."""
    cmd = f"`git {' '.join(args)}`"
    text = " / ".join(ln.strip() for ln in (err or out).splitlines() if ln.strip())
    if rc is None:
        return f"{cmd} could not run: {text}"
    return f"{cmd} exited {rc}: {text or '(no output)'}"


def _ss_origin_head(repo: Path, *, timeout: float = 20) -> tuple[str, str]:
    """(short ref origin/HEAD names, error) -- `("", "")` when origin/HEAD is unset.

    Why (bug-225, 2026-11-14): the trunk was guessed from a fixed name list, so in
    atlftpd, whose trunk is `develop`, the handoff reported 24 commits ahead of
    `origin/master` instead of 12 ahead of `origin/develop`. `refs/remotes/origin/HEAD`
    (set by `git clone`, changed per repo with `git remote set-head`) is the repo's own
    answer. `--quiet` makes "not a symbolic ref" exit 1 with no output: that is the
    unset case, and the list decides without a word. Any other result -- another
    exit, exit 1 WITH stderr, git failing to run -- is NOT unset: it is returned as
    an error the composers print (same rule as the candidate verify, bug-225 r3).
    The name is not verified here; `_ss_trunk` verifies it like every candidate.
    """
    args = ("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    rc, out, err = _ss_git_run(repo, *args, timeout=timeout)
    if rc == 0:
        return out, ""
    if rc == 1 and not err:
        return "", ""
    return "", _ss_git_failure(args, rc, out, err)


def _ss_trunk(repo: Path, facts: dict) -> None:
    """Pick the trunk and measure commits ahead of it, into `facts`.

    Candidates: the ref origin/HEAD names, then `_SS_TRUNK_FALLBACK`. Each is
    verified as `<name>^{commit}`, so a ref whose object is missing does not pass
    (bsd-225 r1 S1: plain `--verify` passed it, the ahead `git log` then failed
    inside `_ss_sh`, and the handoff said "0 commit(s) ahead -- in sync").

    "Does not resolve" is ONLY exit 1 with an empty stderr: under `--quiet`, git
    2.50.1 exits that way for a missing name or a ref to a missing sha, and the
    walk tries the next name. Everything else stops the walk and is said in git's
    own words: a corrupt object exits 128, an unreadable object, a broken ref or a
    ref to a tree exit 1 WITH stderr, and any other exit, an unrunnable git or a
    timeout is a failure too (bsd-225 r2 S1, ruling L100, 2026-11-14: reading 128
    as "not found" measured origin/master past a corrupt origin/main, silently).
    The ahead `git log` is read the same way: a failure is said and leaves
    `ahead_base` empty, so no surface can print a measured zero. When origin/HEAD
    names a ref that does not resolve, that is said too, with the trunk actually
    used (ruling L96).

    Problems land in `facts["trunk_errors"]` as (headline, detail) pairs; the
    composers render them (save-state doc line, recall-state anomaly). When
    nothing resolves and nothing failed (origin/HEAD unset, none of the list
    exists), `facts["trunk_info"]` says so: an info line in the save-state doc so
    "no trunk" reads differently from "measurement missing", but not a fault, so
    not a recall-state anomaly and not `trunk_error` (L100 M1)."""
    problems: list[tuple[str, str]] = facts["trunk_errors"]
    base = _ss_pick_trunk(repo, facts)
    if not base:
        return
    args = ("log", "--oneline", f"{base}..HEAD")
    rc, out, err = _ss_git_run(repo, *args)
    if rc == 0:
        facts["ahead_base"], facts["ahead"] = base, out
    else:
        problems.append((f"commits ahead of `{base}` not measured",
                         _ss_git_failure(args, rc, out, err)))


def _ss_pick_trunk(repo: Path, facts: dict, *, timeout: float = 20) -> str:
    """`_ss_trunk`'s walk (the docstring there): the verified trunk name, or "" with the
    problems in `facts["trunk_errors"]` and `facts["trunk_info"]` set when nothing resolves.
    Its own function since task 1k D9 3: an agent's clone is measured against its trunk by
    the same walk, each git call bounded by `timeout`."""
    problems: list[tuple[str, str]] = facts["trunk_errors"]
    origin_head, oh_err = _ss_origin_head(repo, timeout=timeout)
    candidates = ([origin_head] if origin_head else []) + \
        [b for b in _SS_TRUNK_FALLBACK if b != origin_head]
    base, stopped_at = "", ""
    for cand in candidates:
        args = ("rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}")
        rc, out, err = _ss_git_run(repo, *args, timeout=timeout)
        if rc == 0:
            base = cand
            break
        if rc == 1 and not err:
            continue
        stopped_at = cand
        what = ("origin/HEAD names `{0}`, which git could not verify" if cand == origin_head
                else "could not verify trunk candidate `{0}`").format(cand)
        problems.append((f"{what}; nothing measured", _ss_git_failure(args, rc, out, err)))
        break
    fallback = (f"measured against `{base}`" if base
                else "the fallback list was not verified" if stopped_at
                else "no fallback trunk resolves")
    if oh_err:
        problems.insert(0, ("origin/HEAD unreadable, " + (
            "measured by the fallback list" if base else fallback), oh_err))
    elif origin_head and base != origin_head and stopped_at != origin_head:
        problems.insert(0, (f"origin/HEAD names `{origin_head}`, which does not "
                            f"resolve; {fallback}", ""))
    if not base and not (origin_head or oh_err or stopped_at):
        facts["trunk_info"] = ("none (origin/HEAD unset; no "
                               + ", ".join(_SS_TRUNK_FALLBACK[:-1]) + " or "
                               + _SS_TRUNK_FALLBACK[-1] + ")")
    return base


def _ss_trunk_lines(git: dict, *, sep: str, close: str) -> list[str]:
    """The trunk problems as `trunk: <headline><sep><detail><close>` lines."""
    return [f"trunk: {h}" + (f"{sep}{d}{close}" if d else "")
            for h, d in (git.get("trunk_errors") or [])]


def _ss_git_facts(repo: Path, since: str | None) -> dict:
    """Branch, HEAD, dirty tree, commits-ahead-of-trunk, and this-session
    commits (since the first STM event, if known).

    The trunk comes from `_ss_trunk` (origin/HEAD, then the fallback list, each
    verified as a commit; bug-225). `trunk_error` is every trunk problem in one
    string, the form the save-state verb result carries to CLI and MCP callers."""
    g = lambda *a: _ss_sh(["git", *a], repo)
    facts = {
        "branch": g("rev-parse", "--abbrev-ref", "HEAD"),
        "head": g("log", "-1", "--format=%h %s"),
        "dirty": g("status", "--short"),
        "ahead_base": "", "ahead": "", "session_commits": "", "trunk_error": "",
        "trunk_errors": [], "trunk_info": "",
    }
    # No branch = not a work tree (or no commit yet): there is no trunk to measure
    # against, every git read above already came back empty, and no trunk git call
    # runs at all -- in a non-git dir each would fail "not a git repository".
    if facts["branch"]:
        _ss_trunk(repo, facts)
        facts["trunk_error"] = "; ".join(h + (f" — {d}" if d else "")
                                         for h, d in facts["trunk_errors"])
    if since:
        facts["session_commits"] = g("log", "--oneline", f"--since={since}")
    return facts


def _ss_recent_memories(memdir: Path, exclude: str, limit: int = 8) -> list[tuple[str, str]]:
    """(id, title) for the most-recently-touched memory files, newest first.

    Walks `memory_layout.iter_memory_files` -- THE walk of a memdir, so a memory
    in `feedback/` is a recent memory (task 26.3 AC-4, 2026-11-10). Save-states
    and impressions are not: a save-state is recalled through
    `_latest_savestate`, and at HEAD 8a867bc the top-level `*.md` glob here
    listed it as a "recent memory" while never seeing a type folder."""
    from refmatrix import memory_layout
    if not memdir.is_dir():
        return []
    files = []
    for p in memory_layout.iter_memory_files(memdir):
        rel = p.relative_to(memdir).parts
        if p.stem == exclude or memory_layout.is_savestate_path(memdir, p) or \
                (len(rel) > 1 and memory_layout.FOLDERS.get(rel[0]) == "impression"):
            continue
        try:
            files.append((p.stat().st_mtime, p))
        except OSError:
            continue
    files.sort(reverse=True)
    out = []
    for _, p in files[:limit]:
        title = p.stem
        try:
            m = re.search(r'^title:\s*"?(.+?)"?\s*$', p.read_text(), re.M)
            if m:
                title = m.group(1)
        except OSError:
            pass
        out.append((p.stem, title))
    return out


def _ss_frozen_created(path: Path, today: str) -> str:
    """Preserve `created:` across overwrites (MEMORY-RULES: created is frozen)."""
    if path.exists():
        try:
            m = re.search(r"^\s*created:\s*(\S+)", path.read_text(), re.M)
            if m:
                return m.group(1)
        except OSError:
            pass
    return today


def _ss_updated_stamp(today: str) -> str:
    """`metadata.updated` for a save written now: `today` plus the wall clock's
    time of day and offset (`2026-11-09T14:03:22-08:00`; task 26.3 AC-1, ch-bsd
    plan-26 r2 s3). The date is the caller's `today`, so the stamp and the
    frozen `created:` of a first save agree on the day. The time of day is
    informational: ADR-0005 #newest orders by the DATE of `updated`, then mtime."""
    return today + datetime.now().astimezone().isoformat(timespec="seconds")[10:]


def _ss_render(*, mem_id: str, session: str, repo: Path, message: str | None,
               git: dict, focus: dict, tasks: list, recents: list,
               created: str, today: str, updated: str | None = None,
               goal: "dict | None" = None, agents: "dict | None" = None) -> str:
    """Render the handoff as a GMD memory doc (MEMORY-RULES shape). `updated`
    defaults to `_ss_updated_stamp(today)`; `created` stays a frozen date.

    `goal` (task-compaction-as-handoff R6, L198, 2026-11-24) is `read_active_goal`'s answer
    for the session's transcript; it is rendered as the `{#active-goal}` block, last before
    the `rel:` lines (recall-state renders it as its own block, so it never depends on the
    24-line excerpt). None = no transcript was known: no block, never a guessed one.
    `agents` (bug-318 part 3) is the `{#agents-in-flight}` section, right after the goal."""
    head_sha = (git["head"].split() or ["?"])[0]
    headline = message or f"{repo.name} @ {head_sha}"
    L: list[str] = []
    L.append("---")
    L.append('gmd: "0.1"')
    L.append(f"id: {mem_id}")
    L.append(f'title: "Save-state {today}: {headline}"')
    L.append(f'tags: ["session:{session}"]')
    L.append("metadata:")
    L.append("  node_type: memory")
    L.append("  type: session/recall-state")
    L.append(f"  originSessionId: {session}")
    L.append(f"  created: {created}")
    L.append(f"  updated: {updated or _ss_updated_stamp(today)}")
    L.append("---")
    L.append("")
    L.append(f"# Save-state {today}: {headline} {{#root}}")
    L.append("")
    if message:
        L.append(message)
        L.append("")

    L.append("## Session {#session}")
    L.append("")
    L.append(f"- branch **{git['branch'] or '?'}** · HEAD `{git['head'] or '?'}`")
    if git["ahead_base"]:
        n = len([x for x in git["ahead"].splitlines() if x.strip()])
        L.append(f"- **{n}** commit(s) ahead of `{git['ahead_base']}`"
                 + ("" if n else " — in sync"))
    L.extend(f"- {ln}" for ln in _ss_trunk_lines(git, sep=" — ", close=""))
    if git.get("trunk_info"):
        L.append(f"- trunk: {git['trunk_info']}")
    L.append(f"- working tree: {'**dirty**' if git['dirty'] else 'clean'}")
    L.append("")

    if git["session_commits"] or git["ahead"]:
        L.append("## Git activity {#git}")
        L.append("")
        body = git["session_commits"] or git["ahead"]
        label = "this session" if git["session_commits"] else f"ahead of {git['ahead_base']}"
        L.append(f"Commits ({label}):")
        L.append("")
        L.append("```")
        L.append(body or "(none)")
        L.append("```")
        if git["dirty"]:
            L.append("")
            L.append("Uncommitted:")
            L.append("")
            L.append("```")
            L.append(git["dirty"])
            L.append("```")
        L.append("")

    nodes = _ss_clean_focus(focus.get("nodes", []))
    if nodes:
        L.append("## Focus {#focus}")
        L.append("")
        L.append(f"Top of the working-memory graph ({focus.get('events', 0)} events):")
        L.append("")
        for nd in nodes:
            L.append(f"- `{nd['name']}` [{nd['kind']}] ×{nd.get('count', 0)} "
                     f"(w={nd['weight']})")
        L.append("")

    if tasks:
        L.append("## Tasks {#tasks}")
        L.append("")
        for i, t in enumerate(reversed(tasks)):
            mark = "▸" if i == 0 else " "
            L.append(f"- {mark} {t['desc']}  ({t.get('ts', '')})")
        L.append("")

    if recents:
        L.append("## Recent memories {#memories}")
        L.append("")
        for mid, title in recents:
            L.append(f"- [[{mid}]] — {title}")
        L.append("")

    if goal is not None:
        L.extend(_goal_block_lines(goal))
        L.append("")
    if agents is not None:
        L.extend(_agents_block_lines(agents))
        L.append("")

    L.append("rel: realizes -> [[feedback_save_state_means_handoff]]")
    L.append("rel: related-to -> [[feedback_recall_state_means_resume]]")
    L.append("")
    return "\n".join(L)


# The graph read's budget on save-state's path when the caller gave no deadline (the CLI's
# interactive save-state): one attempt, never the library's 60 s x 3 (bsd-267-early B3).
# `RMX_SS_GRAPH_TIMEOUT_S` is its knob: the hung test holds it far ABOVE its gate, so a read
# that ignores the deadline and falls back to this default is still waiting when the daemon
# resumes (bsd-267 confirm B4: at 10 s it passed under the gate).
SS_GRAPH_TIMEOUT_S = float(os.environ.get("RMX_SS_GRAPH_TIMEOUT_S") or 10.0)


def _ss_index_graph(root: Path, deadline: "float | None",
                    partition_of: "Callable[[float], str] | None") -> "dict | None":
    """The store's memory index graph for save-state's index write (task 26.7, 19.3 R5): the
    daemon's `memory_index_graph` op, ONE attempt (`retries=0`) inside what the deadline
    leaves -- the index is written before the commit, and a timeout must never lose the
    commit (L203; bsd-267-early B3). Down, busy or slow: None, said on stderr, and the write
    takes the no-daemon path (the last snapshot plus its note).

    `partition_of(budget)` names the memory partition. It is `verbs.memory_partition`, THE
    legacy-aware routing, passed down by `verbs.save_state`: the engine does not import the
    capability layer (ADR 0006 #census-verbs, the L2 ratchet, which this read had breached).
    Without one (an engine call, not `rmx save-state`) there is no graph, and that is said."""
    from refmatrix import daemon as daemon_mod

    if partition_of is None:
        print("MEMORY.md: no memory-partition resolver passed (an engine call, not "
              "`rmx save-state`); the index renders from the last snapshot", file=sys.stderr)
        return None
    budget = _remaining(deadline) if deadline is not None else SS_GRAPH_TIMEOUT_S
    t_end = time.monotonic() + budget
    try:
        part = partition_of(budget)
        left = max(0.5, t_end - time.monotonic())
        resp = daemon_mod.call(root, "memory_index_graph", {"partition": part},
                               timeout=left, retries=0)
    except Exception as exc:  # noqa: BLE001 — said; the index falls back to the snapshot
        print(f"MEMORY.md: no daemon graph ({type(exc).__name__}: {exc}); the index renders "
              f"from the last snapshot", file=sys.stderr)
        return None
    graph = resp.get("result") if isinstance(resp, dict) and resp.get("ok") else None
    if not isinstance(graph, dict) or "no_line" not in graph or "subjects" not in graph:
        print(f"MEMORY.md: the daemon's memory_index_graph answered {str(resp)[:200]}; the "
              f"index renders from the last snapshot", file=sys.stderr)
        return None
    return graph


def _ss_update_index(memdir: Path, mem_id: str, title: str, hook: str, *,
                     root: "Path | None" = None, deadline: "float | None" = None,
                     partition_of: "Callable[[float], str] | None" = None) -> dict:
    """Bring MEMORY.md up to date for this save-state, and return what happened.

    An un-organised dir keeps HEAD's link, needle and per-line replacement byte for byte, then
    the compaction (ADR-0005 #marker, 26.1 AC-9).

    An organised dir (task 26.3 AC-5, task 26.7) is rendered WHOLE from the files by the 19.3
    render: the save-states pointer links `](savestates/<newest>.md)` by the one ordering of
    "newest" (26.3 AC-3), which is this save-state, and any legacy `](<id>.md)` line is gone
    with the rest of the old text. Nothing is appended first, so a render the shrink guard,
    the carried prose or a held lock refuses leaves MEMORY.md byte-identical (AC-S4). Then the
    index does not name the new save-state, and the result SAYS so (bsd-267 B2): `unnamed` is
    its id, `said` the refusal; `rmx save-state` prints it and an MCP caller reads it. No line
    is written around the render, not even where it cannot run (26.3 AC-5 as amended
    2026-11-30); `finalize_save_state` judges `unnamed` again after its bridge renders.

    Returns `{"outcome": written|current|refused|failed|unorganised, "said": <the index
    write's report>, "unnamed": <mem_id>?}`."""
    from refmatrix import memory_layout
    idx = memdir / "MEMORY.md"
    organised = memory_layout.is_organised(memdir)
    # An organised dir's index is the 19.3 render's alone (task 26.7; 26.3 AC-5 as amended
    # 2026-11-30, the lead's decision on bsd-267's confirm #b2): nothing is written around it,
    # so a render that is refused, fails or cannot run (no memory file) leaves MEMORY.md
    # byte-identical (AC-S4), and the result names the save-state it does not name. The line
    # replace that ran where the render could not was reached by no production save-state
    # (`compose_save_state` writes the save-state file first) and is gone.
    from refmatrix import memory_index as _mi

    report: dict = {"outcome": "current" if organised else "unorganised", "said": ""}
    if not organised:
        # HEAD's link, needle and per-line replacement, byte for byte (ADR-0005 #marker).
        needle = f"]({mem_id}.md)"
        line = f"- [{title}]({mem_id}.md) — {hook}"
        try:
            lines = idx.read_text().splitlines() if idx.exists() else []
        except OSError:
            lines = []
        out = [line if needle in ln else ln for ln in lines]
        if not any(needle in ln for ln in lines):
            out.append(line)
        # Atomic (bug-208): `write_text` truncated first, so a write that failed part-way left
        # MEMORY.md cut short. A failure leaves the old index whole and is said; the save-state
        # file already landed, so it is the index's failure, as the compaction's is below.
        try:
            _mi._atomic_write_text(memdir, _mi.INDEX_NAME, "\n".join(out) + "\n")
        except OSError as exc:
            print(f"warning: MEMORY.md could not be written ({type(exc).__name__}: {exc}); "
                  f"the previous index is kept unchanged", file=sys.stderr)
            report.update(outcome="failed", said=f"{type(exc).__name__}: {exc}")
    # Appending is what made the index unusable: it grew one line per memory,
    # past the 200-line cap `MEMORY-RULES.md` sets, and everything beyond that
    # is CUT when the file loads into a session — 234 lines / 34 KB on
    # 2026-09-16, with the last 34 entries unreachable through the surface whose
    # job is to reach them. Save-state is the write that grows it, so it is the
    # write that compacts it. Failure is said, never swallowed: an index that
    # silently stopped compacting would rebuild the same blind spot.
    import io

    try:
        if organised:
            # Task 26.7: the 19.3 render reads the store's graph as of this save (the daemon
            # op, bounded), and the lock wait takes what the deadline leaves (B3). An
            # un-organised dir makes no daemon call and writes HEAD's index (AC-S7).
            graph = (_ss_index_graph(root, deadline, partition_of) if root is not None
                     else None)
            lock_s = (_remaining(deadline) if deadline is not None
                      else _mi.DEFAULT_LOCK_TIMEOUT_S)
            if graph is not None or not _mi.check(memdir):
                buf = io.StringIO()
                written = _mi.write(memdir, graph=graph, lock_timeout=lock_s, out=buf)
                said = buf.getvalue()
                print(said, end="", file=sys.stderr)     # stderr, as ever (bug-045)
                report.update(outcome="written" if written else "refused", said=said.strip())
        elif not _mi.check(memdir):
            _mi.write(memdir)
    except Exception as exc:  # noqa: BLE001 — said, never mute
        print(f"warning: MEMORY.md compaction failed: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)
        report.update(outcome="failed", said=f"{type(exc).__name__}: {exc}")
    if organised:
        named, why = _ss_index_names(memdir, mem_id)
        if why:
            report["said"] = (report["said"] + f"\n{why}").strip()
        if not named:
            report["unnamed"] = mem_id
    return report


def _ss_index_names(memdir: Path, mem_id: str) -> "tuple[bool, str]":
    """`(named, why)`: whether an organised MEMORY.md links this save-state
    (`](savestates/<id>.md)`, the pointer naming the newest), and why it could not tell. One
    judge for `_ss_update_index` and for `finalize_save_state` after the bridge."""
    from refmatrix import memory_layout
    rel = f"{memory_layout.SAVESTATE_FOLDER}/{mem_id}.md"
    try:
        return f"]({rel})" in (memdir / "MEMORY.md").read_text(errors="replace"), ""
    except OSError as exc:
        return False, f"could not read {memdir / 'MEMORY.md'}: {exc}"


_WEAK_VERBS = ("push", "checkout", "switch")
MILESTONES_MAX = 30          # the digest keeps the newest 30 (bug-318)
HANDOFF_MAX_BYTES = 40_000   # the handoff file: ~20k tokens at 2 B/token, under the 25k Read cap


def _verbs_late():
    """The ONE engine import of `refmatrix.verbs` in this module (ADR 0006 #census-verbs,
    `L2_RATCHET["handoff"] = 1`): `memory_add`'s writer and `focus_block`'s focus graph both
    reach the capability layer through it. A second `import verbs` here is bug-479's mechanism
    (green-1k added one past the ratchet); a third reader calls this."""
    from refmatrix import verbs
    return verbs


def _focus_digest(s) -> str:
    """Condense a session's STM — topics, milestones, intent arc, touched
    files — into a compact markdown digest. The session's own lines only (bug-103,
    2026-12-08): a teammate's commit in its clone was a milestone of the lead's digest."""
    from refmatrix import stm as stm_mod
    g = s.focus_graph(top=60)
    events = s.own_events()
    weight = {n["name"]: n["weight"] for n in g["nodes"]}
    clean = {"nodes": [n for n in g["nodes"]
                       if n["name"].lower() not in _SS_FOCUS_NOISE],
             "edges": g["edges"]}
    clusters = stm_mod.cluster_focus(clean)
    inputs = [e for e in events if e.get("kind") == "input"]
    gits = [e for e in events if e.get("kind") == "git"]
    files = [n["name"] for n in clean["nodes"] if n["kind"] in ("code", "doc")][:10]
    span = f"{events[0]['ts']} → {events[-1]['ts']}" if events else ""
    L = [f"# Session summary — {s.session}", "",
         f"{len(events)} events · {span}", ""]
    # Top-N focus nodes in strength (weight) order — the session's heaviest
    # symbols, ranked. clean["nodes"] is already weight-sorted by focus_graph.
    topn = [{"name": n["name"], "kind": n["kind"], "weight": n["weight"]}
            for n in clean["nodes"][:10]]
    if topn:
        L.append("## Top (by strength)")
        for i, n in enumerate(topn, 1):
            L.append(f"{i}. `{n['name']}` [{n['kind']}] w={n['weight']}")
        L.append("")
    if clusters:
        L.append("## Topics worked on")
        for c in clusters:
            members = sorted(c, key=lambda n: weight.get(n, 0), reverse=True)
            L.append(f"- **{members[0]}** — {', '.join(members[:6])}")
        L.append("")
    if gits:
        # bug-318: the newest MILESTONES_MAX, one per sha (a re-run command repeats one), and
        # a line saying what was cut: an uncapped list was ~330 lines of a 9-day session.
        seen: set = set()
        keep: list = []
        for e in reversed(gits):
            m = re.match(r"^([\w-]+) ([0-9a-f]{7,40}) ", e["terse"])
            key = m.group(2) if m else e["terse"]
            if key not in seen:
                seen.add(key)
                keep.append(e)
            elif m and m.group(1) not in _WEAK_VERBS:
                # one line per sha, and the verb that carries content (commit, merge, ...)
                # beats a later push / checkout of the same commit
                j = next(j for j, k in enumerate(keep)
                         if (re.match(r"^[\w-]+ ([0-9a-f]{7,40}) ", k["terse"]) or [0, k["terse"]])[1] == key)
                if re.match(rf"^({'|'.join(_WEAK_VERBS)}) ", keep[j]["terse"]):
                    keep[j] = e
        L.append("## Milestones")
        if len(keep) > MILESTONES_MAX:
            L.append(f"- … {len(keep) - MILESTONES_MAX} older milestones cut; all of them: "
                     f"`rmx focus context` / `rmx focus export`")
        for e in reversed(keep[:MILESTONES_MAX]):
            L.append(f"- {e['terse']}")
        L.append("")
    if files:
        L.append("## Touched")
        L.append("- " + ", ".join(f"`{f}`" for f in files))
        L.append("")
    if inputs:
        L.append("## Arc")
        L.append(f"- first: {inputs[0]['terse'][:120]}")
        L.append(f"- last: {inputs[-1]['terse'][:120]}")
    return "\n".join(L)


# ---- promote: graduate the condensed STM digest to durable memory ----------


def _promote_digest(root: Path, s, *, timeout: float = 30.0) -> dict:
    """Condense the session STM and write it to the durable memory store
    (daemon-routed; in-proc Store fallback when the daemon is down). Returns
    {"name", "id"} on success, {"queued", "name", "note"} when the daemon was busy
    and the digest was queued, or {"error"} — never raises.

    `timeout` bounds the daemon write (one attempt). PreCompact passes what is left of its
    overall budget (task-compaction-as-handoff s-2, L202/L203, 2026-11-24). A write that does
    not answer in time is NOT lost: measured 2026-11-24 on a held writer, the daemon applied
    the queued `memory_add` once the lock freed.

    Queued (task-hook-writes-queue, L212, 2026-11-24; 23.1 R11.4-R11.5): this promote is
    best-effort, its handoff file is already on disk, and its id's only consumer is the
    subject filing, which rides in the entry. So a BUSY daemon (the one probe says busy, or
    the dial bounded by `deadline - now - ENQUEUE_RESERVE_S` times out) appends the digest to
    the hook-writes spool and returns the queued note; the daemon applies it at its next
    drain. Its deadline is derived from its own `timeout` (RED decision 9). The partition is
    `discovery.resolve_partition`, the resolver the Stop-hook producer uses, so both write
    one digest name under one `(op, partition, name)` key (R11.2, round 12 m6)."""
    import time as _time
    from refmatrix import discovery
    deadline = _time.monotonic() + float(timeout)
    slug = re.sub(r"[^A-Za-z0-9]+", "", s.session)[:12] or "default"
    name = f"focus_summary_{slug}"
    digest = _focus_digest(s)
    try:
        _verbs = _verbs_late()
        part = discovery.resolve_partition(root)
        authored = _time.time()
        args = {"name": name, "content": digest, "mtype": "session/digest",
                "tags": [f"session:{s.session}", "summary"],
                "metadata": {"title": f"Session summary {s.session[:8]}"},
                "protected": False, "updated_at": authored}
        subj = s.get_subject()
        label = (subj.get("label") or subj.get("subject")) if subj else None
        # Busy is not absent (ch-bsd plan-3 r3 #b-1): only a store with NO daemon may be
        # opened in-process, through `verbs.local_write`, the checked opener (bug-212 r4,
        # ruling L72, 2026-11-13) -- a hand-rolled `Store(root)` here wrote a catalog git
        # tracks. Its refusal is a VerbError, returned below as {"error"}; `rmx save-state`
        # prints that on stderr and exits non-zero (L82).
        res = _verbs._write_or_local(
            root, "memory_add", args, timeout=float(timeout),
            local=lambda st: {"id": st.add_memory(
                name=name, content=digest, mtype="session/digest",
                tags=[f"session:{s.session}", "summary"], protected=False,
                updated_at=authored)},
            local_create=True, partition=part, queue=_verbs.HOOK_WRITES_QUEUE,
            deadline=deadline, subject=label, origin="save-state")
        if res.get("queued"):
            return {"queued": res["queued"], "name": name,
                    "note": _verbs.QUEUED_WRITE_MSG.format(name=res["queued"])}
        return {"name": name, "id": res.get("id")}
    except Exception as e:  # noqa: BLE001 — promote is best-effort
        return {"error": f"{type(e).__name__}: {e}", "name": name}


# ---- save-state core -------------------------------------------------------


class SaveStateWriteError(OSError):
    """The handoff file could not be written (task 26.3 remedy-r1, 2026-11-10).

    Raised, never reported as a save: a save-state that returned a `target`
    it never wrote told the next session to resume from a file that does not
    hold this handoff. The message names the path and what was left in place,
    so the caller can say it; `verbs.save_state` turns it into a VerbError."""


def compose_save_state(s, root: Path, *, repo: Path, memdir: Path, today: str,
                       message: str | None = None, promote: bool = True,
                       dry_run: bool = False, transcript: "str | None" = None,
                       deadline: "float | None" = None,
                       memory_partition: "Callable[[float], str] | None" = None) -> dict:
    """Compile + persist the session handoff memory. `s` is a live Stm.

    `memory_partition(budget)` names the store's memory partition for the index graph
    (`verbs.save_state` passes `verbs.memory_partition`; see `_ss_index_graph`).

    Returns a structured result the caller renders. Side effects (unless
    dry_run): writes the GMD handoff file, refreshes the MEMORY.md index, and
    (when promote) writes the condensed STM digest to durable memory.

    `transcript` (R6, L198, 2026-11-24): the session's Claude Code transcript, which the
    PreCompact hook passes from its envelope's `transcript_path`; without one, the transcript
    Claude Code keeps for this session id under `~/.claude/projects/<slug>/` is used when it
    exists (a `/save-state` then `/clear` keeps the goal too). Its active `/goal` becomes the
    `{#active-goal}` block; no transcript known = no block.

    ORDER (L203, the user 2026-11-24: "a timeout must never lose the commit"): the
    `savestate_*.md` file and the MEMORY.md index are written FIRST, to disk; only then does
    the store commit (the promote, a daemon write) start. `deadline` (a `time.monotonic()`
    value) bounds the commit with what is left; a commit that overruns leaves the file as the
    durable record and the caller says the commit was deferred.
    """
    events = s.all_events()
    focus = s.focus_graph(top=20)
    tasks = s.task_list()
    since = events[0]["ts"] if events else None
    git = _ss_git_facts(repo, since)

    sess_slug = re.sub(r"[^A-Za-z0-9]+", "", s.session)[:12] or "default"
    mem_id = f"savestate_{sess_slug}"
    # Task 26.3 AC-1/AC-2 (ADR-0005 #marker): an ORGANISED dir keeps its
    # save-states in `savestates/`; a dir without the marker is written exactly
    # as at HEAD 8a867bc, at the top level. `legacy` is the top-level path.
    from refmatrix import memory_layout
    legacy = memdir / f"{mem_id}.md"
    organised = memory_layout.is_organised(memdir)
    target = memory_layout.savestate_dir(memdir) / f"{mem_id}.md" if organised else legacy
    # The frozen `created:` comes from the copy the walk keeps: of a top-level
    # / `savestates/` pair, the NEWER one (`memory_layout.savestate_pair`,
    # #rm-newer-copy); else the `savestates/` file when it exists, else the
    # legacy file it replaces. In a flat dir too (bug-208 m-1, 26.5 R-208c): the
    # walk keeps the newer copy of a pair whatever the marker says, and a guard
    # on `organised` here took `created:` from the copy it skips.
    pair = memory_layout.savestate_pair(memdir, legacy.name)
    if pair:
        created_from = pair[0]
    else:
        created_from = target if target.exists() or not legacy.exists() else legacy
    created = _ss_frozen_created(created_from, today)
    recents = _ss_recent_memories(memdir, exclude=mem_id)
    goal_src = transcript or session_transcript_path(repo, s.session)
    goal = read_active_goal(goal_src) if goal_src else None
    agents = None
    if goal and goal.get("state") == "unknown":
        agents = {"state": "unknown", "note": goal.get("note")}
    elif goal_src:
        try:
            agents = read_agents_in_flight(goal_src)
        except Exception as e:  # noqa: BLE001 -- said in the section; the save still lands
            agents = {"state": "unknown", "note": f"the transcript {goal_src} could not be read "
                                                  f"for agents ({type(e).__name__}: {e})"}

    doc = _ss_render(mem_id=mem_id, session=s.session, repo=repo,
                     message=message, git=git, focus=focus, tasks=tasks,
                     recents=recents, created=created, today=today,
                     updated=_ss_updated_stamp(today), goal=goal, agents=agents)

    head_sha = (git["head"].split() or ["?"])[0]
    result = {
        "mem_id": mem_id, "target": str(target), "session": s.session,
        "events": len(events), "doc": doc, "dry_run": dry_run,
        "branch": git["branch"], "head": git["head"],
        "dirty": bool(git["dirty"]), "promoted": None,
        # bug-225 r2 M1: the trunk problem rides back to every caller (CLI, MCP).
        "trunk_error": git.get("trunk_error") or "",
        "memdir": str(memdir),
        "moved_legacy": None,
        # #rm-newer-copy: the top-level copy of a pair this save removed, the
        # copy whose `created:` it kept, and a removal that failed (said).
        "removed_duplicate": None, "kept_copy": str(pair[0]) if pair else None,
        "remove_failed": None,
        "active_goal": goal, "agents_in_flight": agents,
    }
    if dry_run:
        return result

    try:
        memdir.mkdir(parents=True, exist_ok=True)
        if organised:
            target.parent.mkdir(parents=True, exist_ok=True)
            if legacy.exists() and not target.exists():
                # AC-2: MOVE the legacy file in (os.replace keeps its mtime)
                # BEFORE the write, so no instant holds two copies of one id
                # for 26.2's duplicate-id refusal to fire on.
                os.replace(legacy, target)
                result["moved_legacy"] = str(legacy)
        # Atomic (bug-208): a temp file beside the target, then `os.replace`. `write_text`
        # truncated first, so a write that failed part-way (ENOSPC, EIO) left a truncated
        # copy with a fresh mtime, which the walk ranked newest over the intact copy the
        # error said was kept. Now a failure leaves the target as it was.
        from refmatrix import memory_index as _mi
        _mi._atomic_write_text(target.parent, target.name, doc)
    except OSError as exc:
        if result["moved_legacy"]:
            # bug-208 m-2 (26.5 R-208b): the move landed before the write failed; saying only
            # "nothing was saved" hid where the previous save-state now lives.
            kept = (f"; the legacy top-level {legacy.name} was moved to {target} with its "
                    f"content intact")
        elif organised and legacy.exists():
            kept = f"; the top-level {legacy.name} is kept"
        elif target.exists():
            kept = f"; the previous {target.name} is kept unchanged"
        else:
            kept = ""
        raise SaveStateWriteError(
            f"save-state could not write {target} ({type(exc).__name__}: {exc})"
            f"{kept}; nothing was saved") from exc
    if organised and legacy.exists():
        # #rm-newer-copy: another writer left a top-level copy beside the
        # folder copy. Removed only NOW, after `savestates/` holds this save
        # (which carries the kept copy's `created:`), so a failed write above
        # never costs the only copy of the newest save.
        try:
            legacy.unlink()
            result["removed_duplicate"] = str(legacy)
        except OSError as exc:
            # The save landed; the stale copy stays and the walk keeps naming
            # it as skipped. Said, never mute.
            result["remove_failed"] = f"{legacy}: {type(exc).__name__}: {exc}"
    hook = (message or f"{repo.name} @ {head_sha}")[:90]
    title = f"Save-state {today}: {message or repo.name + ' @ ' + head_sha}"
    result["index"] = _ss_update_index(memdir, mem_id, title, hook, root=root,
                                       deadline=deadline, partition_of=memory_partition)

    if promote:
        result["promoted"] = _promote_digest(
            root, s, **({"timeout": _remaining(deadline)} if deadline is not None else {}))
    return result


def _remaining(deadline: "float | None", floor: float = 0.5) -> float:
    """Seconds left before `deadline` (a `time.monotonic()` value), never under `floor`, so a
    spent budget still makes one short attempt that fails loudly rather than none."""
    return max(floor, deadline - time.monotonic()) if deadline is not None else floor


def bridge_memory_dir(memdir: Path, root: "Path | None") -> dict:
    """THE memory bridge as the verbs reach it (task 26.5, Q317 = a): `cli._sync_memory_dir`
    into `root`'s store (None: the CLI's own resolution). `handoff` is the census's one
    taker of `_sync_memory_dir` (ADR 0006 L1: no new `refmatrix.cli` import outside it), so
    `rmx memory organise` bridges through here; 29.3 slice h moves the bridge out of `cli`."""
    from refmatrix.cli import _sync_memory_dir  # lazy: cli->handoff cycle
    return _sync_memory_dir(Path(memdir), root=Path(root) if root is not None else None)


def finalize_save_state(s, root: Path, result: dict, *, repo: Path,
                        lint: bool = True, sync: bool = True,
                        deadline: "float | None" = None) -> dict:
    """Post-compose steps EVERY save-state caller needs (CLI and MCP): GMD
    lint of the written handoff file, filing the promoted digest under the
    active subject (`part-of`) so the subject index reaches it, and — the
    memory bridge — `ingest-gmd --as-memory` over the whole curated-memory
    dir so the handoff and every memory file written this session are in
    the store before the next SessionStart recall. Before 2026-09-06 lint +
    filing lived only in the CLI command, so an MCP save-state promoted an
    orphaned digest (parity audit finding 7). Before 2026-09-14 NOTHING ran
    the bridge: memory files sat on disk for ten days while
    `memory recall --session-start` reported an empty window.

    Since bug-065 it also DRAINS the memory embed queue after the bridge: the
    bridge inserts rows without vectors, so until then every save-state wrote
    memories that `memory get` could find and `memory recall` could not — and
    recall is the only way the next session reaches them.

    Returns {"lint": str | None, "filed_subject": str | None,
    "sync": dict | None, "embed": dict | None}; best-effort throughout — a
    lint, filing, bridge, or embed failure never breaks the handoff, but the
    bridge failure is returned in `sync["error"]` and the embed outcome in
    `embed` for the caller to surface, never swallowed."""
    out: dict = {"lint": None, "filed_subject": None, "sync": None,
                 "embed": None}
    if result.get("dry_run"):
        return out
    if sync:
        memdir = result.get("memdir")
        target = result.get("target")
        if not memdir and target:
            memdir = Path(target).parent
        if memdir:
            # `root` (task 26.5 AC-1, r2 m8): the store this save-state is FOR. Without it the
            # bridge took `cli._root()`, so an MCP save-state for store B from a process whose
            # store is A bridged A.
            out["sync"] = bridge_memory_dir(Path(memdir), root)
            # bug-065: the bridge writes memory rows, and since the fix it
            # also EMBEDS them — an as-memory ingest implies memory vectors,
            # because a row without one is durable and invisible to recall,
            # which is the only way the next session reaches it. The drain
            # lives in `ingest_gmd.drain_memory_vectors` so every bridge
            # caller gets it (this one, `rmx memory sync-disk`, and the
            # SessionStart `--detach` catch-up), not just save-state. Its
            # counts ride back here for the caller to print.
            out["embed"] = (out["sync"] or {}).get("embed")
            # bsd-267 confirm MEH: the bridge renders the index again, from the store it just
            # wrote; when that render names the save-state, the compose step's `unnamed` is stale.
            index = result.get("index") or {}
            if index.get("unnamed") and _ss_index_names(Path(memdir), index["unnamed"])[0]:
                index.pop("unnamed")
                index["outcome"] = "written by the bridge"
    if lint:
        lint_py = Path.home() / "claude_tools" / "gmd" / "lint.py"
        target = result.get("target")
        if lint_py.exists() and target:
            out["lint"] = _ss_sh(["python3", str(lint_py), str(target)], repo,
                                 timeout=_remaining(deadline) if deadline is not None else 20)
    promoted = result.get("promoted") or {}
    leaf = promoted.get("id") if not promoted.get("error") else None
    if leaf:
        subj = None
        try:
            subj = s.get_subject()
        except Exception:
            subj = None
        if subj:
            label = subj.get("label") or subj.get("subject")
            try:
                # Lazy import breaks the cli->handoff import cycle; these
                # helpers carry the partition injection + daemon-or-inproc
                # routing that a bare daemon call here would get wrong.
                from refmatrix.cli import _subject_link, _subject_upsert
                # Under a deadline (PreCompact, s-2): one attempt each, inside the budget;
                # `retries=2` on a 60 s default multiplied the worst case to ~6 min.
                bound = ({"timeout": _remaining(deadline), "retries": 0}
                         if deadline is not None else {})
                sid = _subject_upsert(label, **bound)
                if sid:
                    _subject_link(int(leaf), int(sid),
                                  **({"timeout": _remaining(deadline), "retries": 0}
                                     if deadline is not None else {}))
                    out["filed_subject"] = label
            except Exception as e:  # noqa: BLE001 — named in the result
                out["filed_subject_error"] = f"{label}: {e}"
    return out


# ---- recall-state core -----------------------------------------------------


def _latest_savestate(memdir: Path, *, head_chars: int = 1800) -> dict | None:
    """The most-recent save-state handoff memory file (id + bounded body,
    frontmatter stripped). This is the prior session's durable handoff — the
    primary thing recall-state pulls.

    The body is capped to `head_chars` (the current-state header — arc, git,
    resume point — is front-loaded by `_ss_render`) with a pointer to the full
    file, so recall-state stays a thin resume signal instead of re-dumping a
    multi-KB (and growing) handoff inline every time (cliquedb UX report
    2026-07-09). `truncated` flags when the tail was elided; full via
    `rmx memory get <id>`.

    "Most recent" is `memory_layout.iter_savestates`' ONE ordering across
    `savestates/` and the legacy top level (task 26.3 AC-3, ADR-0005 #newest:
    `updated` date, then mtime, never `created`), the same answer the MEMORY.md
    pointer gives. At HEAD 8a867bc this globbed the top level only and took the
    newest MTIME, which in cliquedb was a file a later copy had touched, not
    its newest save (ch-bsd plan-26 r1 #s2)."""
    from refmatrix import memory_layout
    if not memdir.is_dir():
        return None
    cands = memory_layout.iter_savestates(memdir)
    if not cands:
        return None
    p = cands[0]
    try:
        txt = p.read_text()
    except OSError:
        return None
    body = re.sub(r"^---\n.*?\n---\n", "", txt, count=1, flags=re.S).strip()
    truncated = len(body) > head_chars
    if truncated:
        body = (body[:head_chars].rstrip() +
                f"\n\n… [truncated — full handoff: `rmx memory get {p.stem}`]")
    # R6 (L198): the `{#active-goal}` block is read from the WHOLE file, not the capped body,
    # so a long handoff never hides the goal.
    i = txt.find("## Agents in flight {#agents-in-flight}")
    nxt = re.search(r"^(#{1,6} |rel: )", txt[i + 3:], re.M) if i >= 0 else None
    agents = (txt[i:i + 3 + nxt.start()] if nxt else txt[i:]) if i >= 0 else None
    return {"id": p.stem, "path": str(p), "body": body, "truncated": truncated,
            "active_goal": parse_active_goal_block(txt), "agents_in_flight": agents}


def session_pointer_anomalies(root: Path, *, window_s: float = 86400.0) -> list[str]:
    """The reader of the user-level pointer-error log, SCOPED to `root` (bug-109 r2 #s-2;
    task 21.1 D6, round-7 #s-2: D3 made the log one file for every project, and an unscoped
    reader in project X counted project Y's rows). Up to three clauses, kept apart:
    (1) session-pointer failures — count per reason, and what each purpose did with the miss;
    (2) STM hook failures (`stm.STM_HOOK_REASONS`: `sweep-failed`, `composite-failed`,
        `enrichment-unresolved`, `milestone-unreadable`) — no session wording, they are not
        session misses;
    (3) rows of this store dropped by the log's halving.
    Unreadable lines (r3 #m-2) and rows with no `root` (a writer defect) are counted apart,
    never attributed to this store silently. The path comes from `stm.errors_log_path()`, and
    the scope (`dropped_by_root`) is spelled by `stm.scope_key` (21.1 r1 #s3)."""
    import time as _t
    from collections import Counter
    from refmatrix import stm as stm_mod
    path = stm_mod.errors_log_path()
    rows = stm_mod.read_pointer_errors(root=root, since=_t.time() - window_s)
    bad = sum(1 for r in rows if r.get("reason") == "unreadable-line")
    unscoped = sum(1 for r in rows if r.get("reason") == "unscoped-row")
    trunc = sum(int((r.get("dropped_by_root") or {}).get(stm_mod.scope_key(root), 0))
                for r in rows if r.get("reason") == "errors-truncated")
    special = ("unreadable-line", "unscoped-row", "errors-truncated")
    hook_rows = [r for r in rows if r.get("reason") in stm_mod.STM_HOOK_REASONS]
    ptr_rows = [r for r in rows if r.get("reason") not in special
                and r.get("reason") not in stm_mod.STM_HOOK_REASONS]
    out: list[str] = []
    if ptr_rows or bad:
        by = Counter(str(r.get("reason")) for r in ptr_rows)
        parts = ", ".join(f"{k} x{v}" for k, v in by.most_common())
        if ptr_rows:
            msg = (f"{len(ptr_rows)} session-pointer failure(s) in 24h ({parts}): the session "
                   f"could not be resolved: reads used the labelled newest ring, writes were "
                   f"refused, events carry `session: null`")
            if bad:
                msg += f"; {bad} unreadable line(s) in the log"
        else:
            msg = f"session-pointer log has {bad} unreadable line(s)"
        out.append(f"{msg}; see {path}")
    if hook_rows:
        by = Counter(str(r.get("reason")) for r in hook_rows)
        parts = ", ".join(f"{k} x{v}" for k, v in by.most_common())
        # 21.1 r1 #m4 (2026-10-19): the path comes from `errors_log_path()` like every other
        # clause (round-9 #m9-2), never a hand-typed name.
        out.append(f"STM hook failures in 24h: {parts}; see {path}")
    if unscoped:
        out.append(f"pointer-error log rows with no store root (a writer defect, not "
                   f"attributed here): unscoped-row x{unscoped}; see {path}")
    if trunc:
        out.append(f"{trunc} pointer-error row(s) of this store were dropped when the log "
                   f"halved; see {path}")
    return out


# ---- recall checks: a project's own lines in the recall-state anomalies (L287 (3)) --------------
#
# The user, 2026-11-26: "we need the pop current at compaction". The plan-of-plans fell behind the
# agent clones twice that day, and nothing tied it to compaction: the instance after a compaction
# reads the `compact` handoff file first, and that file is this report. So a project names its
# own checks as executables in `<project>/.claude/recall-checks/` (this repo: `pop-drift`, which
# runs `scripts/pop-drift.py`), and each stdout line becomes an anomaly. Not in save-state: its
# document is a durable memory, where a drift line goes stale. Bounded (3 s a check, 5 s for the
# set, 20 lines of 300 characters a check) because it runs inside the SessionStart hook, and a
# clean check adds 0 B: hook text is paid in tokens. Every failure is one line, never a skip
# (CLAUDE.md #no-silent-failures). When I1.e builds T4 checks, these fold into `checks/` units
# bound to the compaction events (workflow/deferral_registry.md).
#
# The allow gate (lead follow-up, 2026-11-26): these are executables COMMITTED to a repo, and
# recall-state (the CLI, the `rmx_recall_state` MCP verb, the compact hook) runs in any project
# with a store. Unlike a Claude Code project hook there is no trust step, so a cloned repo could
# run code through rmx. They run only when the resolved project root is a line of the user-level
# `<user_home()>/recall-checks.allow` (one absolute path a line; blank and `#` lines ignored).
# Not listed, or the file unreadable: no check runs and ONE anomaly line says so.
RECALL_CHECKS_DIR = Path(".claude") / "recall-checks"
RECALL_CHECKS_ALLOW = "recall-checks.allow"
RECALL_CHECK_TIMEOUT_S = 3.0
RECALL_CHECKS_BUDGET_S = 5.0
RECALL_CHECK_MAX_LINES = 20
RECALL_CHECK_MAX_CHARS = 300
# Test knobs (CLAUDE.md #test-discipline rule 6: no real waits): seconds, read on every call.
RECALL_CHECK_TIMEOUT_ENV = "RMX_RECALL_CHECK_TIMEOUT_S"
RECALL_CHECKS_BUDGET_ENV = "RMX_RECALL_CHECKS_BUDGET_S"


def _recall_check_seconds(env: str, default: float, said: "list[str]") -> float:
    v = os.environ.get(env)
    if not v:
        return default
    try:
        f = float(v)
    except ValueError:
        f = -1.0
    if f > 0:
        return f
    said.append(f"recall checks: {env}={v!r} is not a positive number of seconds; "
                f"using {default:g} s")
    return default


def _recall_checks_gate(project: Path, n: int) -> "str | None":
    """None when the user allow-listed `project` (resolved) in `<user_home()>/recall-checks.
    allow`; else the ONE anomaly line saying why its `n` checks did not run. A missing allow
    file lists nothing. A listed line that is not absolute, or does not resolve, matches
    nothing."""
    from refmatrix.taxonomy import user_home
    allow = user_home() / RECALL_CHECKS_ALLOW
    try:
        root = project.resolve()
        text = allow.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
    except (OSError, UnicodeDecodeError, RuntimeError) as e:
        why = getattr(e, "strerror", None) or str(e)
        return (f"recall checks: {n} present, not run: cannot read {allow}: "
                f"{type(e).__name__}: {why}")
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or not os.path.isabs(line):
            continue
        try:
            if Path(line).resolve() == root:
                return None
        except (OSError, RuntimeError):
            continue
    return f"recall checks: {n} present, not run: {root} is not in {allow}"


def _run_recall_check(path: Path, name: str, project: Path, limit: float, timeout: float,
                      budget: float) -> "list[str]":
    """One check's anomaly lines: its capped stdout lines, or ONE failure line. Its own
    process group, so a timeout kills what it started too, and nothing outlives the call."""
    if not os.access(path, os.X_OK):
        return [f"recall check {name} failed: not executable"]
    try:
        p = subprocess.Popen([str(path)], cwd=str(project), stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             start_new_session=True)
    except OSError as e:
        return [f"recall check {name} failed: {type(e).__name__}: {e}"]
    try:
        out, err = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        kill = ""
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:     # the group exited between the timeout and the kill
            pass
        except OSError as e:
            kill = f"; killing its process group failed: {type(e).__name__}: {e}"
            p.kill()
        for f in (p.stdout, p.stderr):
            f.close()                  # a grandchild that left the group cannot hold the read
        p.wait()
        if limit < timeout:
            return [f"recall check {name} failed: timed out: the {budget:g} s recall-check "
                    f"budget ran out{kill}"]
        return [f"recall check {name} failed: timed out after {timeout:g} s{kill}"]
    lines = [ln.rstrip() for ln in out.decode("utf-8", "replace").splitlines()]
    lines = [ln for ln in lines if ln.strip()]
    if p.returncode != 0 and not lines:
        why = (f"killed by signal {-p.returncode}" if p.returncode < 0
               else f"exit {p.returncode}")
        tail = [ln.strip() for ln in err.decode("utf-8", "replace").splitlines() if ln.strip()]
        if tail:
            why += f": {tail[-1][:RECALL_CHECK_MAX_CHARS]}"
        return [f"recall check {name} failed: {why}"]
    cap = RECALL_CHECK_MAX_CHARS
    said = [f"{name}: {ln if len(ln) <= cap else ln[:cap - 1] + '…'}"
            for ln in lines[:RECALL_CHECK_MAX_LINES]]
    if len(lines) > RECALL_CHECK_MAX_LINES:
        said.append(f"{name}: {len(lines) - RECALL_CHECK_MAX_LINES} more lines")
    return said


def recall_check_anomalies(project: Path) -> "list[str]":
    """Run every file of `<project>/.claude/recall-checks/` in name order (L287 (3)), cwd at
    the project root, stdin closed: each non-empty stdout line is `<name>: <line>`, each
    failure (a non-zero exit with no stdout, a timeout, a file that is not executable, an
    OSError) is `recall check <name> failed: <reason>`, and a check the 5 s budget leaves no
    time for is `recall check <name> not run: ...`. No directory: no lines. A subdirectory is
    not a check. Nothing runs unless the user allow-listed the project
    (`_recall_checks_gate`: a repo's committed executables, no trust step)."""
    project = Path(project)
    d = project / RECALL_CHECKS_DIR
    said: list[str] = []
    timeout = _recall_check_seconds(RECALL_CHECK_TIMEOUT_ENV, RECALL_CHECK_TIMEOUT_S, said)
    budget = _recall_check_seconds(RECALL_CHECKS_BUDGET_ENV, RECALL_CHECKS_BUDGET_S, said)
    try:
        with os.scandir(d) as it:
            entries = sorted(it, key=lambda e: e.name)
    except FileNotFoundError:
        return said
    except OSError as e:
        return said + [f"recall checks: cannot read {d}: {type(e).__name__}: {e}"]
    checks: "list[tuple[os.DirEntry, OSError | None]]" = []
    for e in entries:
        try:
            if not e.is_dir():
                checks.append((e, None))
        except OSError as exc:
            checks.append((e, exc))
    if not checks:
        return said
    gate = _recall_checks_gate(project, len(checks))
    if gate is not None:
        return said + [gate]
    start = time.monotonic()
    for e, exc in checks:
        if exc is not None:
            said.append(f"recall check {e.name} failed: {type(exc).__name__}: {exc}")
            continue
        left = budget - (time.monotonic() - start)
        if left <= 0:
            said.append(f"recall check {e.name} not run: the {budget:g} s recall-check budget "
                        f"was spent")
            continue
        said.extend(_run_recall_check(Path(e.path), e.name, project, min(timeout, left),
                                      timeout, budget))
    return said


def compose_recall_state(s, root: Path, *, repo: Path, memdir: Path,
                         pointer_anomalies: "list[str] | None" = None,
                         whole: bool = False, source: "str | None" = None,
                         focus_top: "int | None" = None, arm: bool = False) -> dict:
    """Pull everything needed to resume: the latest save-state handoff, the
    live STM focus digest, recent memories, git state, and daemon health.

    `s` is a live Stm for the active session. Returns a structured dict; the
    caller renders the resume report. Writes nothing itself (but `arm`, the `--handoff`
    hook's: L580 (2) starts the watch while an agent is open, `arm_watch`); the last
    anomalies are the lines of the project's recall checks (`recall_check_anomalies`, L287
    (3)), which run.

    `whole` (task 1k D8/D9, L395): the WHOLE recall-state the handoff file and a plain
    `rmx recall-state` carry: also the source rule (`source`, else the session's last handoff
    source), the status file's goal block, each ledger agent's clone facts and class, the
    daemon's and hub's versions, the bridge's newest job and lag, the session-start pack and
    the focus context. Off for the budgeted forms (`--max-bytes`, the verb's `text`).
    """
    from refmatrix import daemon as daemon_mod

    events = s.all_events()
    since = events[0]["ts"] if events else None
    git = _ss_git_facts(repo, since)

    savestate = _latest_savestate(memdir)
    stm_digest = _focus_digest(s) if events else None
    recents = _ss_recent_memories(memdir, exclude="")

    # Busy is not absent (bsd-plan3-r4 #b-1): a bare ping here turned every
    # busy daemon into "stale pid" on the resume report, and the render's
    # `busy` branch had no producer since 0.41.0.
    from refmatrix import discovery
    st = discovery.daemon_status(root, retries=0)
    pid = st.get("pid")
    daemon_info = {
        "running": bool(st.get("up")),
        "busy": bool(st.get("busy")),
        "pid": pid,
    }

    anomalies: list[str] = []
    if git["dirty"]:
        anomalies.append("working tree is dirty (uncommitted changes)")
    if git["ahead_base"]:
        n = len([x for x in git["ahead"].splitlines() if x.strip()])
        if n:
            anomalies.append(f"{n} commit(s) ahead of {git['ahead_base']} "
                             f"(unmerged/undeployed?)")
    anomalies.extend(_ss_trunk_lines(git, sep=" (", close=")"))
    # A caller that resolved its own session AFTER reading the pointer-error log passes the
    # clauses it read first (task 21.1 D6): the report is about the rows that were there,
    # not about the miss this very call recorded while choosing which ring to show.
    anomalies.extend(pointer_anomalies if pointer_anomalies is not None
                     else session_pointer_anomalies(root))
    if pid and not daemon_info["running"]:
        if daemon_info["busy"]:
            anomalies.append(f"daemon pid {pid} alive but not answering (busy: "
                             f"starting, rebuilding an index, or holding the store lock)")
        else:
            anomalies.append(f"daemon pid {pid} present but the process is gone (stale)")
    anomalies.extend(recall_check_anomalies(repo))
    # Q141 / L367: the subagent launch ledger, across sessions (a file read; an unreadable
    # ledger or transcript is said in the section, never raised).
    from refmatrix import agent_ledger

    rep = {
        "session": s.session,
        "events": len(events),
        "git": git,
        "savestate": savestate,
        "stm_digest": stm_digest,
        "recent_memories": recents,
        "daemon": daemon_info,
        "anomalies": anomalies,
        "agent_ledger": agent_ledger.open_agents(root),
    }
    if arm and (rep["agent_ledger"] or {}).get("agents"):
        # L580 (2): the post-compaction hook arms the watch itself while an agent is open.
        rep["watch"] = arm_watch(root)
    if not whole:
        return rep
    rep["whole"] = True
    rep["source"] = source or last_handoff_source(root, s.session)
    rep["status_goal"] = status_goal(repo)
    annotate_agents(rep["agent_ledger"])
    rep["versions"] = versions_state(root, daemon_info)
    rep["bridge"] = bridge_state(root, memdir, daemon_info["running"])
    rep["pack"] = session_start_pack(root, s.session)
    top = FOCUS_TOP if focus_top is None else int(focus_top)
    rep["focus_text"] = focus_block(s, top=top) if top > 0 else None
    return rep


# ---- the recall-state text (task 25.1 R11) -------------------------------------------------

NEWEST_RING_LABEL = "(newest ring; not resolved)"


def recall_state_blocks(rep: dict, *, handoff_lines: int = 24,
                        recent_limit: int = 8) -> "list[str]":
    """`rmx recall-state`'s report as WHOLE text blocks, in the order a byte budget keeps them
    (task 25.1 R11, user 2026-11-11), which is task 1k D9's order (L395): 1 the head (the
    session line, which save-state is the handoff, the source rule and `ListAgents`), 2 the
    goal (the save-state's active goal, R6, then the status file's `{#active-goal}` block), 3
    the agents, 4 git, 5 the daemon and hub, 6 the memory bridge, 7 anomalies, 8 the
    save-state excerpt, 9 the memories (the session-start pack, then the recent memory files),
    10 the focus context, 11 the STM digest. The legs a `whole` report adds (`compose_recall_
    state`) render only when composed; a failed leg is one cause line in its block. Each block
    ends with a newline.

    ONE renderer for the CLI, the handoff file and the `recall_state` verb's `text`
    (`max_bytes`), so a hook's fitted output and an interactive run start with the same lines.
    Plain text: a hook's stdout is not a terminal, and rich markup in a payload is bytes the
    model pays for."""
    sess = rep.get("session") or "?"
    if rep.get("session_source") == "latest":
        sess = f"{sess} {NEWEST_RING_LABEL}"
    ss = rep.get("savestate")
    whole = bool(rep.get("whole"))
    head = [f"recall-state · session {sess} ({rep.get('events', 0)} STM events)"]
    if ss:
        head.append(f"handoff {ss['id']} {ss['path']}")
    else:
        head.append("no prior save-state handoff found")
    if rep.get("source") in SOURCE_RULES:
        head.append(SOURCE_RULES[rep["source"]])
    if whole:
        head.append(LIST_AGENTS_LINE)
    blocks = ["\n".join(head) + "\n"]
    goal = []
    goal_text = active_goal_report_line(ss.get("active_goal"), ss["id"]) if ss else None
    if goal_text:
        # R6 (L198): right after the head, so a byte budget keeps it before the excerpt.
        goal.append(goal_text)
    sg = rep.get("status_goal") if whole else None
    if sg:
        if sg.get("state") == "read":
            goal.append(f"status file {sg['path']}, its {{#active-goal}} block:")
            goal.append(sg["text"].rstrip("\n"))
            if sg.get("cut"):
                goal.append(f"… the block is {sg['bytes']:,} B; cut at {GOAL_BLOCK_MAX_BYTES:,} B "
                            f"({sg['cut']:,} B omitted): read {sg['path']} for the rest.")
            goal.append(f"restore: re-issue `{sg['restore']}`" if sg.get("restore")
                        else "restore: the block names no `/goal` command")
        else:
            goal.append(sg.get("note") or "status file: none")
    if goal:
        blocks.append("\n".join(goal) + "\n")
    # bug-318 part 3 + Q141 / L367: the agents section after the goal, inside the byte fit: the
    # launch ledger's open launches, then the save-state's transcript-parse lines it lacks.
    agents = agents_in_flight_text(rep.get("agent_ledger"),
                                   ss.get("agents_in_flight") if ss else None,
                                   watch=rep.get("watch"))
    if agents:
        blocks.append(agents)
    git = rep.get("git") or {}
    gl = [f"git branch {git.get('branch') or '?'} · HEAD {git.get('head') or '?'}"]
    if git.get("ahead_base"):
        n = len([x for x in str(git.get("ahead") or "").splitlines() if x.strip()])
        gl.append(f"     {n} commit(s) ahead of {git['ahead_base']}" + ("" if n else " — in sync"))
    gl.append("     working tree: " + ("dirty" if git.get("dirty") else "clean"))
    blocks.append("\n".join(gl) + "\n")
    d = rep.get("daemon") or {}
    state = (f"running pid={d.get('pid')}" if d.get("running")
             else (f"busy pid {d.get('pid')}" if d.get("busy")
                   else (f"stale pid {d.get('pid')}" if d.get("pid") else "not running")))
    vs = rep.get("versions") if whole else None
    if vs:
        dv = vs.get("daemon") or {}
        if d.get("running"):
            state += (f" ({dv['note']})" if dv.get("note")
                      else _version_note(dv.get("version"), vs["rmx"]))
        hv = vs.get("hub") or {}
        hub = (f"hub running pid={hv.get('pid')}" + _version_note(hv.get("version"), vs["rmx"])
               if hv.get("running") else f"hub not running ({hv.get('note') or 'no answer'})")
        blocks.append(f"daemon {state}\n{hub}\n")
    else:
        blocks.append(f"daemon {state}\n")
    br = rep.get("bridge") if whole else None
    if br is not None:
        if br.get("job"):
            from refmatrix import agent_ledger
            line = (f"memory bridge: newest as-memory job {br['job']} {br.get('status')}"
                    + (f" ({br['error']})" if br.get("error") else "")
                    + (f", ended {agent_ledger.iso(br['ended'])}" if br.get("ended")
                       else f", started {agent_ledger.iso(br.get('started'))}")
                    + f"; {br.get('modified', 0)} memory file(s) modified after it"
                    + (f" ({br['unreadable']} unreadable)" if br.get("unreadable") else ""))
        else:
            line = f"memory bridge: {br.get('note')}"
        blocks.append(line + "\n")
    anomalies = rep.get("anomalies") or []
    if anomalies:
        blocks.append("anomalies\n" + "".join(f"  ! {a}\n" for a in anomalies))
    if ss and ss.get("body"):
        excerpt = "\n".join(str(ss["body"]).splitlines()[:handoff_lines])
        blocks.append(excerpt.rstrip("\n") + "\n")
    pk = rep.get("pack") if whole else None
    if pk is not None:
        blocks.append(pk["text"] if pk.get("text") else f"memories: {pk.get('error')}\n")
    recents = rep.get("recent_memories") or []
    if recents:
        blocks.append("recent memories\n" + "".join(
            f"  {mid} — {title}\n" for mid, title in recents[:recent_limit]))
    if whole and rep.get("focus_text"):
        blocks.append(rep["focus_text"])
    if rep.get("stm_digest"):
        # bug-318: the digest as one block per `## ` section, the sections a byte budget cuts
        # FIRST last (touched files, then milestones), so a cut drops them and not the whole digest.
        parts = re.split(r"(?m)^(?=## )", "STM digest (live session)\n" + str(rep["stm_digest"]))
        parts = [p if p.endswith("\n") else p + "\n" for p in parts if p.strip()]
        late = ("## Touched", "## Milestones")
        blocks.extend([p for p in parts if not p.startswith(late)]
                      + [p for k in late for p in parts if p.startswith(k)])
    return blocks


def fit_recall_state(rep: dict, max_bytes: "int | None") -> "tuple[str, int]":
    """The report fitted to `max_bytes` UTF-8 bytes (None = everything): whole blocks in
    `recall_state_blocks` order, and a trailer naming `rmx recall-state` for the full output
    when any block was cut. Returns (text, dropped)."""
    from refmatrix import hook_budget
    blocks = recall_state_blocks(rep)
    if max_bytes is None:
        return "".join(blocks), 0
    f = hook_budget.fit_blocks(
        blocks, int(max_bytes),
        trailer=lambda n: f"+{n} block(s) omitted to fit {int(max_bytes)} B; "
                          f"full: rmx recall-state")
    return f.text, f.dropped


# ==== compaction and /clear as a handoff (task-compaction-as-handoff, L195, 2026-11-24) ========
#
# The user, 2026-11-14 (Q17 a, L91-L93): compaction should behave like save-state -> /clear ->
# recall-state. No hook can suppress the compaction summary or trigger /clear, so:
# - PreCompact saves state (with promote) and prints ONE instruction: summarise in one line, the
#   handoff is authoritative (`precompact_instruction`);
# - SessionStart(compact|clear) writes the FULL `rmx recall-state` report to a per-session file
#   here and injects only a pointer (`write_pulled_handoff`, `handoff_pointer`): the measured
#   45,870 B report (2026-11-14) is over the ~10 KB hook cap and the Bash tool's 30,000-char
#   output cap, and a Read carries neither;
# - a pointer alone is not trusted (session 37b7498f read none of the dozens of oversized hook
#   outputs Claude Code had saved to files), so until the file is Read every other tool call of
#   that session is denied (`gate_status`), the pointer is re-said on every prompt, and each
#   pull and stand-down is recorded for `rmx telemetry --context` (`handoff_events`);
# - the gate can never trap a session: a missing, unreadable or expired file stands it down in
#   one line.
# R6 (L198, the user 2026-11-24: "add the goal text to the C1 handoff"): the session's active
# `/goal`, read from its transcript, rides the save-state (`{#active-goal}`), the report and
# the pointer, because /clear removes it and only the user can re-issue it.

HANDOFFS_DIR = "handoffs"
# The handoff ledger (writes, pulls, stand-downs, reaps). Not `*events.jsonl`: that name family
# is reserved for recall items (21.1 AC-9: one recall sink, named in telemetry.py only).
HANDOFF_LEDGER = "ledger.jsonl"
# The SessionStart pointer block: the `recall_state` channel's 9,000 B since task 1k D10 (was
# 1,024 B; the source-rule line, a bridge cause and the goal lines ride it now). In practice it is
# ~0.5 KB: the path, its bytes, the read rule, the source rule.
POINTER_MAX_BYTES = 9_000
PRECOMPACT_MAX_BYTES = 1000     # the PreCompact instruction (RED's contract; 3 lines at most)
FALLBACK_HEAD_MAX_BYTES = 500   # the "could not be written" line above the inline fallback
GATE_EXPIRY_S = 24 * 3600       # an unread handoff older than this stands its gate down
HANDOFF_KEEP_S = 7 * 24 * 3600  # handoff files and ledger rows older than this are reaped
# The clock every handoff age is read on: epoch seconds, `RMX_HANDOFF_NOW` when set (a test
# knob for the 24 h expiry and the 7-day reap, rule 6: no real waits), else the wall clock.
HANDOFF_NOW_ENV = "RMX_HANDOFF_NOW"

# Session ids the generated shell fast path can test without Python (`hooks._handoff_cmd`):
# the same character class there and here, so the shell and Python name the same file.
SESSION_SLUG_RE = re.compile(r"[A-Za-z0-9_-]+")


def _say(msg: str) -> None:
    print(msg, file=sys.stderr)


def _now() -> float:
    v = os.environ.get(HANDOFF_NOW_ENV)
    if v:
        try:
            return float(v)
        except ValueError:
            raise ValueError(f"{HANDOFF_NOW_ENV}={v!r} is not epoch seconds") from None
    return time.time()


def is_subagent(envelope: "dict | None") -> bool:
    """A subagent's or a teammate's hook input: Claude Code 2.1.331 gives it the PARENT's
    `session_id` plus `agent_id` / `agent_type` (bsd-cah r1 #b-1/#b-2, bug-307, 2026-11-24).
    The handoff, its gate and its pull are the session's MAIN thread's; a subagent's call
    never arms, trips or lifts them."""
    return bool((envelope or {}).get("agent_id"))


def handoff_slug(session: str) -> str:
    """The per-session file stem: the session id itself when it is `[A-Za-z0-9_-]+` (every
    Claude Code session id, a UUID), else a sanitised stem plus a hash, so two ids never
    share a file."""
    sid = str(session)
    if SESSION_SLUG_RE.fullmatch(sid):
        return sid
    import hashlib
    clean = re.sub(r"[^A-Za-z0-9_-]+", "_", sid).strip("_")[:64] or "session"
    return f"{clean}-{hashlib.sha256(sid.encode('utf-8')).hexdigest()[:10]}"


def handoffs_dir(root: Path) -> Path:
    return Path(root) / HANDOFFS_DIR


def handoff_file_path(root: Path, session: str) -> Path:
    """`<store>/handoffs/<session>.txt`: one file per session, the next write replaces it."""
    return handoffs_dir(root) / f"{handoff_slug(session)}.txt"


def _gate_path(root: Path, session: str) -> Path:
    return handoffs_dir(root) / f"{handoff_slug(session)}.gate"


def _marker_path(root: Path, session: str, kind: str) -> Path:
    return handoffs_dir(root) / f"{handoff_slug(session)}.{kind}"


def _now_ts() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(_now()))


def _record_event(root: Path, row: dict) -> bool:
    """Append one row to `<store>/handoffs/ledger.jsonl` (what `rmx telemetry --context`
    reads). A row that cannot be written is said on stderr, never dropped silently.

    Through the shared ledger helper (task-I1.b2 #d6, ADR 0007 `#ledger`, 2026-11-26): the
    append also reaps rows past `HANDOFF_KEEP_S`, at most once a day on this ledger's clock
    (`RMX_HANDOFF_NOW`), as AC-6 requires of both ledgers (lead ruling on RED's trap 2). The
    reap at a handoff write (`reap_handoffs`) stays. Rows an append-reap dropped are recorded
    as one `reap` row, the way `reap_handoffs` records its own; a reap that failed is said and
    the row is still written."""
    from refmatrix import jsonl_ledger
    p = handoffs_dir(root) / HANDOFF_LEDGER
    now = _now()
    row = {"ts": _now_ts(), "t": round(now, 3), **row}
    try:
        res = jsonl_ledger.append(p, row, now=now, keep_s=HANDOFF_KEEP_S, row_epoch=_row_epoch)
    except OSError as e:
        _say(f"rmx handoff: could not record the {row.get('event')} event in {p}: "
             f"{type(e).__name__}: {e}")
        return False
    if res.reap_error:
        _say(f"rmx handoff: could not reap old rows of {p}: {res.reap_error}")
    if res.reaped:
        # Only after a reap that succeeded: its stamp was written, so this append does not
        # reap again (after a failed reap it would, and recurse).
        _record_event(root, {"event": "reap", "gates": 0, "files": 0, "rows": res.reaped,
                             "errors": 0})
    return True


def _clip(text: str, max_bytes: int) -> str:
    from refmatrix import hook_budget
    return hook_budget.clip_utf8(text, max_bytes)


def _nbytes(text: str) -> int:
    return len(text.encode("utf-8"))


# ---- R6: the active /goal ------------------------------------------------------------------

# Claude Code's documented clearing forms (goal docs, read 2026-11-23): `/goal clear` and the
# aliases below. A bare `/goal` only SHOWS the goal and changes nothing.
GOAL_CLEAR_ALIASES = frozenset({"clear", "stop", "off", "reset", "none", "cancel"})
_GOAL_TAG = "<command-name>/goal</command-name>"
# The probed record shape (RED, 2026-11-23, shape + hashes only): a `type: user` record whose
# `message.content` is a STRING that is exactly this. A quote of it inside a tool result (list
# content) or an api-request blob is not a command.
_GOAL_CMD = re.compile(
    r"\A<command-name>/goal</command-name>\s*<command-message>goal</command-message>\s*"
    r"<command-args>(.*)</command-args>\s*\Z", re.S)
_JSONL_PROBE_LINES = 5


def _utc_second(ts) -> str:
    """An ISO timestamp as `YYYY-MM-DDTHH:MM:SSZ` (UTC, whole seconds)."""
    if not ts:
        return "an unknown time"
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return f"an unparsed time ({str(ts)[:40]})"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def session_transcript_path(repo: Path, session: "str | None") -> "str | None":
    """The transcript Claude Code keeps for `session` in this project
    (`~/.claude/projects/<slug>/<session>.jsonl`, the slug `default_memory_dir` uses), when it
    exists; None otherwise. Lets a save-state with no hook envelope (`/save-state`, the MCP
    tool) still record the goal."""
    if not session:
        return None
    p = default_memory_dir(Path(repo)).parent / f"{session}.jsonl"
    return str(p) if p.is_file() else None


def read_active_goal(transcript: "str | Path") -> dict:
    """The session's active goal from its transcript: the NEWEST `/goal <text>` command not
    followed by a clearing `/goal` (`GOAL_CLEAR_ALIASES`).

    Returns `{"state": "set", "text", "set_at"}`, `{"state": "cleared", "by", "at"}`,
    `{"state": "none"}` or `{"state": "unknown", "note"}`; each also carries `transcript`.
    `text` is verbatim; `set_at` is the record's time to the UTC second. A transcript that
    cannot be read, or holds no JSON at all, is `unknown` with a one-line `note` naming it:
    never a guessed or an empty goal. Only lines that hold the command tag, plus the first few
    lines (to tell a JSONL file from garbage), are parsed, so a long transcript costs little;
    a tag line that is not JSON is counted (`skipped`) and said, never dropped silently."""
    p = Path(transcript)
    base = {"transcript": str(p)}
    try:
        raw = p.read_bytes()
    except OSError as e:
        why = e.strerror or str(e)
        return {**base, "state": "unknown",
                "note": f"the transcript {p} could not be read ({type(e).__name__}: {why})"}
    probed = parsed = bad = bad_tag = 0
    goal: "dict | None" = None
    cleared: "dict | None" = None
    for line in raw.decode("utf-8", "replace").splitlines():
        s = line.strip()
        if not s:
            continue
        tagged = _GOAL_TAG in s
        if not tagged:
            if probed >= _JSONL_PROBE_LINES:
                continue
            probed += 1
        try:
            rec = json.loads(s)
        except ValueError:
            bad += 1
            bad_tag += int(tagged)
            continue
        parsed += 1
        if not tagged or not isinstance(rec, dict):
            continue
        if rec.get("type") != "user" or rec.get("isSidechain") or rec.get("isMeta"):
            continue
        msg = rec.get("message")
        if not isinstance(msg, dict) or msg.get("role") != "user":
            continue
        content = msg.get("content")
        if not isinstance(content, str):
            continue
        m = _GOAL_CMD.match(content)
        if not m:
            continue
        arg = m.group(1)
        word = arg.strip()
        if not word:
            continue                      # a bare `/goal` shows the goal; it sets nothing
        at = _utc_second(rec.get("timestamp"))
        if word.lower() in GOAL_CLEAR_ALIASES:
            goal, cleared = None, {"by": word, "at": at}
        else:
            goal, cleared = {"text": arg, "set_at": at}, None
    if parsed == 0 and bad:
        return {**base, "state": "unknown",
                "note": f"the transcript {p} could not be parsed ({bad} line(s) read, none "
                        f"of them JSON)"}
    extra = {"skipped": bad_tag} if bad_tag else {}
    if goal:
        return {**base, **extra, "state": "set", **goal}
    if cleared:
        return {**base, **extra, "state": "cleared", **cleared}
    return {**base, **extra, "state": "none"}


def _goal_block_lines(g: dict) -> "list[str]":
    """The save-state's `{#active-goal}` block for `read_active_goal`'s answer. A set goal is
    `- goal: /goal <text>` (verbatim; a multi-line goal continues on lines indented two
    spaces) and `- set: <UTC second>`; anything else is ONE `- goal:` line saying why there is
    no goal. `parse_active_goal_block` reads it back."""
    L = ["## Active goal {#active-goal}", ""]
    st = g.get("state")
    if st == "set":
        first, *rest = str(g.get("text") or "").split("\n")
        L.append(f"- goal: /goal {first}")
        L.extend(f"  {ln}" for ln in rest)
        L.append(f"- set: {g.get('set_at') or 'an unknown time'}")
        L.append(f"- source: `{g.get('transcript')}`")
    elif st == "cleared":
        L.append(f"- goal: none (cleared by `/goal {g.get('by')}` at {g.get('at')})")
        L.append(f"- source: `{g.get('transcript')}`")
    elif st == "none":
        L.append("- goal: none (no `/goal` was set in this session's transcript)")
        L.append(f"- source: `{g.get('transcript')}`")
    else:
        L.append(f"- goal: unknown: {g.get('note') or 'no reason recorded'}")
    if g.get("skipped"):
        L.append(f"- note: {g['skipped']} `/goal` line(s) in the transcript are not JSON and "
                 f"were skipped")
    return L


def parse_active_goal_block(doc: str) -> "dict | None":
    """A save-state's `{#active-goal}` block as `{"state", "text"?, "set_at"?, "note"?}`, or
    None when the file has no block (written before R6, or with no transcript known)."""
    i = doc.find("{#active-goal}")
    if i < 0:
        return None
    nl = doc.find("\n", i)
    start = len(doc) if nl < 0 else nl + 1
    nxt = re.search(r"^(#{1,6} |rel: )", doc[start:], re.M)
    lines = (doc[start:start + nxt.start()] if nxt else doc[start:]).splitlines()
    out: dict = {"state": None}
    j = 0
    while j < len(lines):
        ln = lines[j]
        if ln.startswith("- goal: /goal "):
            text = [ln[len("- goal: /goal "):]]
            while j + 1 < len(lines) and lines[j + 1].startswith("  "):
                text.append(lines[j + 1][2:])
                j += 1
            out.update(state="set", text="\n".join(text))
        elif ln.startswith("- goal: unknown: "):
            out.update(state="unknown", note=ln[len("- goal: unknown: "):])
        elif ln.startswith("- goal: none"):
            out.update(state="none", note=ln[len("- goal: "):])
        elif ln.startswith("- set: "):
            out["set_at"] = ln[len("- set: "):].strip()
        j += 1
    if out["state"] is None:
        return {"state": "unknown", "note": "the {#active-goal} block holds no `- goal:` line"}
    return out


def active_goal_report_line(g: "dict | None", ss_id: str) -> "str | None":
    """The recall-state report's goal block (no trailing newline), or None with no block."""
    if not g:
        return None
    st = g.get("state")
    if st == "set":
        return (f"active goal: /goal {g.get('text')}\n"
                f"     set {g.get('set_at') or 'at an unknown time'} (from {ss_id})")
    if st == "none":
        return f"active goal: {g.get('note') or 'none'} (from {ss_id})"
    return f"active goal: unknown, {g.get('note')} (from {ss_id})"


def goal_pointer_lines(g: "dict | None", ss_id: str, *, max_bytes: int) -> "list[str]":
    """The pointer's goal lines (R6): `active goal: /goal <verbatim>` and what to do with it,
    within `max_bytes` (a goal too long for the pointer is clipped there and named whole in
    the handoff file). No goal, or a cleared one: no line."""
    if not g or g.get("state") in (None, "none"):
        return []
    if g.get("state") == "set":
        first, *rest = str(g.get("text") or "").split("\n")
        more = " (it continues in the handoff file)" if rest else ""
        line2 = (f"It was set {g.get('set_at') or 'at an unknown time'} ({ss_id}). Run a bare "
                 f"/goal to check that it is still active; if none is, ask the user to "
                 f"re-issue that exact command.")
        line1 = f"active goal: /goal {first}{more}"
        if _nbytes(line1) + _nbytes(line2) + 2 > max_bytes:
            tail = " … (clipped; the full text is in the handoff file)"
            room = max_bytes - _nbytes(line2) - 2 - _nbytes(tail)
            line1 = _clip(f"active goal: /goal {first}", max(room, 40)) + tail
        return [line1, line2]
    line = (f"active goal: unknown, {g.get('note')}; run a bare /goal to check whether one "
            f"is active.")
    return [_clip(line, max_bytes - 1)]


# ---- bug-318 part 3: background agents in flight -------------------------------------------

AGENTS_MAX = 12      # the newest 12 launches are listed; the rest are counted in a cut line
# How the transcript parse's section ends a background agent's line (`_agents_block_lines`):
# the join tells a background agent (a stop row closes it) from a teammate (it stays) by it.
ASYNC_RUNNING = "running (no completion notification yet)"
_AGENT_MARKS = ('"Agent"', '"SendMessage"', "async_launched", "teammate_spawned",
                "<task-notification>", "<teammate-message")
_TASK_NOTE = re.compile(r"<task-notification>.*?<tool-use-id>([^<]*)</tool-use-id>", re.S)
_TEAM_MSG = re.compile(r'(?m)^<teammate-message teammate_id="([^"]*)"([^>]*)>(.*?)'
                       r"</teammate-message>", re.S)


def read_agents_in_flight(transcript: "str | Path") -> dict:
    """The background agents the session launched that are still owed (bug-318 part 3), read
    from the transcript `read_active_goal` reads. Record shapes probed 2026-11-26: an `Agent`
    tool_use, its tool_result's `toolUseResult.status` (`async_launched` = a plain background
    agent, `teammate_spawned` = a named teammate) and agent id; a plain agent ends with a
    `<task-notification>` naming its `<tool-use-id>` (a user string or a `queued_command`
    attachment's prompt; a quote inside a tool result is not one). A teammate gets no such
    notification, only messages and idle notices, and nothing tells a final report from a
    partial one, so a teammate stays listed with its last state. Returns `{"state": "read",
    "agents": [...], "cut", "skipped", "transcript"}`; an unreadable file raises (the caller
    says it). `skipped` counts the lines holding an agent marker that are not JSON: said on the
    section's `source:` line, never dropped silently (#no-silent-failures, lead fold)."""
    raw = Path(transcript).read_bytes()
    agents: dict = {}
    names: dict = {}
    done: set = set()
    skipped = 0
    for line in raw.decode("utf-8", "replace").splitlines():
        if not any(m in line for m in _AGENT_MARKS):
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            skipped += 1
            continue
        if not isinstance(rec, dict) or rec.get("isSidechain"):
            continue
        ts, kind = _utc_second(rec.get("timestamp")), rec.get("type")
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else {}
        content, texts = msg.get("content"), []
        for c in content if kind in ("assistant", "user") and isinstance(content, list) else []:
            if not isinstance(c, dict):
                continue
            inp = c.get("input") if isinstance(c.get("input"), dict) else {}
            if kind == "assistant" and c.get("type") == "tool_use" and c.get("name") == "Agent":
                agents[c.get("id")] = {"name": inp.get("name"), "desc": inp.get("description"),
                                       "launched": ts, "id": None, "kind": None, "last": None,
                                       "said": None}
            elif kind == "assistant" and c.get("name") == "SendMessage":
                tu = names.get(str(inp.get("to") or "").split(" [")[0])
                if tu:
                    agents[tu]["last"] = f"working: the lead messaged it at {ts}"
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in agents:
                tur = rec.get("toolUseResult")
                tur = tur if isinstance(tur, dict) else {}
                a = agents[c["tool_use_id"]]
                a["kind"], a["id"] = tur.get("status"), tur.get("agentId") or tur.get("agent_id")
                if a["kind"] == "teammate_spawned" and a["name"]:
                    names[a["name"]] = c["tool_use_id"]
        if kind == "user" and isinstance(content, str):
            texts.append(content)
        att = rec.get("attachment") if kind == "attachment" else None
        if isinstance(att, dict) and att.get("type") == "queued_command":
            texts.append(str(att.get("prompt") or ""))
        for t in texts:
            done.update(m.group(1).strip() for m in _TASK_NOTE.finditer(t))
            for m in _TEAM_MSG.finditer(t):
                a = agents.get(names.get(m.group(1)))
                if a is None:
                    continue
                try:
                    j = json.loads(m.group(3).strip())
                except ValueError:
                    j = None
                if isinstance(j, dict) and j.get("type") == "idle_notification":
                    why = j.get("idleReason")
                    at = _utc_second(j.get("timestamp") or rec.get("timestamp"))
                    a["last"] = f"idle since {at}" + (f" ({why})" if why not in (None, "available")
                                                      else "")
                else:
                    summ = re.search(r'summary="([^"]*)"', m.group(2))
                    a["said"] = ts + (f' "{_clip(summ.group(1), 100)}"' if summ else "")
                    a["last"] = f"sent a message at {ts}"
    live = [a for tu, a in agents.items()
            if a["kind"] in ("async_launched", "teammate_spawned") and tu not in done]
    return {"state": "read", "transcript": str(transcript), "agents": live[-AGENTS_MAX:],
            "cut": max(0, len(live) - AGENTS_MAX), "skipped": skipped}


def _agents_block_lines(r: dict) -> "list[str]":
    """The save-state's `{#agents-in-flight}` section for `read_agents_in_flight`'s answer, or
    for an `unknown` one with its `note` (said in one line, never "none"). Recall-state carries
    the section whole into the handoff file, after the active goal."""
    L = ["## Agents in flight {#agents-in-flight}", ""]
    if r.get("state") != "read":
        return L + [f"- unknown: {r.get('note') or 'no reason recorded'}"]
    for a in r["agents"]:
        label = f"**{a['name']}**: {a['desc']}" if a.get("name") else str(a.get("desc") or "?")
        if a["kind"] == "async_launched":
            state = ASYNC_RUNNING
        else:
            state = a["last"] or "running (no message or idle notice yet)"
            state += (f"; last message {a['said']}" if a["said"]
                      else "; no message sent: still owed work" if "idle" in state else "")
        L.append(f"- {_clip(label, 160)} (`{a['id']}`) launched {a['launched']}: {state}")
    if not r["agents"]:
        L.append("- none: every background agent launched in this transcript has completed")
    if r["cut"]:
        L.append(f"- +{r['cut']} older in-flight agent(s) not listed (the newest {AGENTS_MAX} "
                 f"are); all are in the transcript")
    n = r.get("skipped") or 0
    return L + [f"- source: `{r.get('transcript')}`"
                + (f" ({n} unparsable line{'s' if n != 1 else ''} skipped)" if n else "")]


# ---- Q141 / L367: recall-state's agents section reads the subagent launch ledger ----------------

# The section's bound (brief build-agent-ledger #build item 3, "keep the section's output
# budget"): about what bug-318 part 3's 12 transcript-parse lines took. Rows that do not fit are
# dropped oldest first and counted in a cut line, so the 9,000 B inline fallback keeps the blocks
# after it.
AGENTS_SECTION_MAX_BYTES = 7_000      # task 1k D9 3 (was 5,000: a row gained its work line)
_SAVED_AGENT_LINE = re.compile(r"^- .*\(`([^`]*)`\) launched ")
_LEDGER_KIND = {"async_launched": "background", "teammate_spawned": "teammate"}


# bug-487, L427 (1): said when the section lists an open ledger agent. The watch's STOP alerts
# (a stalled call, a queued completion with no turn after it) are the only thing that wakes the
# lead for an idle agent, and a recall-state is where a lead that lost it re-arms it.
REARM_WATCH_LINE = ("- re-arm the watch now, in the background, while an agent here is open: "
                    "`scripts/utilization.py watch --interval 300 --until 7200` (exit 3 is a "
                    "STOP alert: act on it, then re-arm)")


# L580 (2): the post-compaction hook (`rmx recall-state --handoff`) arms the watch itself when an
# agent is open, instead of telling the lead to (the lead skipped it on 2026-12-07 with the line
# in context). One watch at a time: its record names its pid, and a live one is kept.
WATCH_REL = "agents/watch.json"
WATCH_OUT_REL = "agents/watch.out"
WATCH_LOG_REL = "agents/watch.jsonl"
WATCH_SCRIPT_REL = "scripts/utilization.py"
WATCH_ARGS = ("watch", "--interval", "300", "--until", "7200")
WATCH_EXIT_LINE = "utilization watch exit "   # the wrapper's last line in the output file
# A1 (chg-lc): the watch's wrapper creates this marker when the watch exits 3 (a STOP alert); the
# lead's per-prompt remind entry tests it in bash, says the alert once, and removes it.
WATCH_ALERT_REL = "agents/watch.alert"
WATCH_OUT_KEEP_BYTES = 1024 * 1024   # a new watch starts a fresh output file past this
WATCH_ALERT_TAIL_BYTES = 64 * 1024   # the output tail read for the alert's `ALERTS:` line
_WATCH_SH = ('a=$1; shift; "$@"; s=$?; echo "' + WATCH_EXIT_LINE + '$s"; '
             'if [ "$s" -eq 3 ]; then : > "$a"; fi')


def _watch_alive(pid) -> bool:
    """`pid` is a live `utilization.py watch` (not a recycled pid of another program)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass                            # alive, another user's: the command line decides
    r = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True,
                       text=True, timeout=5)
    return r.returncode == 0 and "utilization.py" in r.stdout and " watch" in r.stdout


def arm_watch(root: Path) -> dict:
    """Start `scripts/utilization.py watch` detached, unless its record names a live one
    (L580 (2)). Returns `{"state": "started"|"running", "pid", "since", "out"}`, `{"state":
    "no-script"}` in a project without the script, or `{"state": "failed", "error"}`. The
    watch's output, then a last line `utilization watch exit <code>` (3 is a STOP alert), go
    to `<store>/agents/watch.out`; its samples to `watch.jsonl`. On exit 3 the wrapper creates
    `watch.alert`, which the lead's remind entry says once (`watch_alert_line`)."""
    root = Path(root)
    script = root.parent / WATCH_SCRIPT_REL
    if not script.is_file():
        return {"state": "no-script"}
    rec_path, out = root / WATCH_REL, root / WATCH_OUT_REL
    try:
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        rec = None
    except (OSError, ValueError):
        rec = None                      # an unreadable record is replaced by a fresh start
    try:
        if isinstance(rec, dict) and _watch_alive(rec.get("pid")):
            return {"state": "running", "pid": rec["pid"], "since": rec.get("since"),
                    "out": str(out)}
        rec_path.parent.mkdir(parents=True, exist_ok=True)
        argv = ["/bin/sh", "-c", _WATCH_SH, "sh", str(root / WATCH_ALERT_REL), sys.executable,
                str(script), *WATCH_ARGS, "--store", str(root),
                "--log", str(root / WATCH_LOG_REL)]
        # append (an alert still unsaid keeps its `ALERTS:` line), fresh past the cap
        fresh = (not (root / WATCH_ALERT_REL).exists() and out.exists()
                 and out.stat().st_size > WATCH_OUT_KEEP_BYTES)
        with open(out, "wb" if fresh else "ab") as fo:
            p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fo,
                                 stderr=subprocess.STDOUT, cwd=str(root.parent),
                                 start_new_session=True)
        since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        tmp = rec_path.with_name(rec_path.name + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"pid": p.pid, "since": since, "out": str(out)}) + "\n",
                       encoding="utf-8")
        os.replace(tmp, rec_path)
    except (OSError, subprocess.SubprocessError) as e:
        return {"state": "failed", "error": f"{type(e).__name__}: {e}"}
    return {"state": "started", "pid": p.pid, "since": since, "out": str(out)}


def watch_line(watch: "dict | None") -> str:
    """The agents section's watch line: what the hook did (L580 (2)), else `REARM_WATCH_LINE`
    (no watch state: a plain recall-state; no script; a start that failed, with its cause)."""
    st = (watch or {}).get("state")
    if st in ("started", "running"):
        did = "started" if st == "started" else "running"
        return (f"- watch {did}, pid {watch.get('pid')}, log `{watch.get('out')}` (L580: "
                f"since {watch.get('since') or '?'}; a STOP alert is said at your next prompt)")
    if st == "failed":
        return REARM_WATCH_LINE + f" (the hook could not start it: {watch.get('error')})"
    return REARM_WATCH_LINE


def watch_alert_line(root: Path) -> "tuple[str, str | None]":
    """A1 (chg-lc, L580 (2)): (the one line saying a STOP alert of the hook's watch, a problem
    to count). '' while `watch.alert` is absent. The alert is the last `ALERTS:` line of the
    watch's output before its exit-3 line; the marker is removed once the line is built, so the
    alert is said once (hook text is paid in tokens). A marker that cannot be removed is the
    problem (the line is still said; it would be said again)."""
    root = Path(root)
    marker, out = root / WATCH_ALERT_REL, root / WATCH_OUT_REL
    if not marker.exists():
        return "", None
    alerts = None
    try:
        with open(out, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - WATCH_ALERT_TAIL_BYTES))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError as e:
        lines, alerts = [], f"(its log {out} cannot be read: {type(e).__name__}: {e})"
    ends = [i for i, ln in enumerate(lines) if ln == WATCH_EXIT_LINE + "3"]
    for ln in reversed(lines[:ends[-1]] if ends else lines):
        if ln.startswith("ALERTS: "):
            alerts = ln[len("ALERTS: "):]
            break
    from refmatrix import hook_budget
    line = _clip(f"rmx watch STOP alert (L580): {alerts or f'(no ALERTS line in {out})'}. Act on "
                 f"it; the watch has ended: re-arm it in the background (`{WATCH_SCRIPT_REL} "
                 f"{' '.join(WATCH_ARGS)}`), or the next compaction or clear does. Log `{out}`.",
                 hook_budget.resolve("handoff_remind", None) - 1)
    try:
        marker.unlink()
    except FileNotFoundError:
        pass                            # another prompt's hook said it first
    except OSError as e:
        return line, f"the watch alert marker {marker} was not removed ({type(e).__name__}: {e})"
    return line, None


def _activity_text(act: dict) -> str:
    from refmatrix import agent_ledger
    st = act.get("state")
    if st == "waiting":
        out = f"waiting on {act.get('tool')} since {_utc_second(act.get('since'))}"
    elif st == "queued":
        out = f"completion queued since {_utc_second(act.get('since'))}, no turn after it"
    elif st == "written":
        out = f"last written {agent_ledger.iso(act.get('mtime'))}"
    elif st == "idle":
        out = f"idle since {agent_ledger.iso(act.get('since'))}"
    elif st == "missing":
        out = "no transcript yet"
    else:
        out = f"transcript unreadable ({act.get('error') or 'no reason recorded'})"
    n = act.get("unparsable") or 0
    out += f" ({n} unparsable tail line{'s' if n != 1 else ''})" if n else ""
    if act.get("queue_error"):          # bug-487: its queued completions could not be read
        out += f" (parent transcript unreadable, queued completions unknown: {act['queue_error']})"
    return out


def _ledger_agent_lines(a: dict) -> "list[str]":
    """One open launch: who it is and what it last did, then where its brief, clone and
    transcript are."""
    from refmatrix import agent_ledger
    label = (f"**{_clip(str(a['name']), 60)}**" if a.get("name")
             else _clip(str(a.get("description") or "(no name)"), 80))
    kind = _LEDGER_KIND.get(a.get("status"), a.get("status") or "?")
    by = f" by agent `{a['parent_agent']}`" if a.get("parent_agent") else ""
    head = (f"- {label} {a.get('subagent_type') or '?'} {kind} `{a.get('agent_id')}`, launched "
            f"{agent_ledger.iso(a.get('ts'))} in session {str(a.get('parent_session'))[:8]}{by}: "
            f"{_activity_text(a.get('activity') or {})}")
    paths = (f"  brief `{a.get('brief') or '-'}` · clone `{a.get('clone') or '-'}` · "
             f"transcript `{a.get('agent_transcript') or '?'}`")
    # task 1k D9 3: the whole report's clone facts and class (`annotate_agents`).
    return [head, paths] + ([_agent_work_line(a)] if a.get("class") else [])


def agents_in_flight_text(view: "dict | None", saved: "str | None",
                          watch: "dict | None" = None) -> "str | None":
    """recall-state's `## Agents in flight` block (Q141, L367, 2026-11-30): the launch ledger's
    open launches (`agent_ledger.open_agents`, across sessions; the stalled ones first, waiting
    or queued (bsd-0900 S1, bug-487), then newest first), then the lines of the save-state's transcript parse (`saved`,
    bug-318 part 3) whose agent the ledger has no launch row for: agents launched before the
    ledger existed. A ledger stop row closes a parse line of a background agent
    (`ASYNC_RUNNING`), never a teammate's (lead fold, 2026-11-30: a teammate stays listed with
    its last state). Bounded by `AGENTS_SECTION_MAX_BYTES`: the parse's lines are cut first,
    then the launches from the end of that order (the oldest that are not stalled), each cut
    counted. When it lists a ledger agent it ends its list with `REARM_WATCH_LINE` (bug-487).
    With no ledger the save-state's section is carried whole, as before; None when
    there is neither."""
    state = (view or {}).get("state")
    if state in (None, "absent"):
        return re.sub(r"\n{2,}", "\n", saved.strip()) + "\n" if saved else None
    head = ["## Agents in flight {#agents-in-flight}"]
    if state == "read":
        agents, cut = view["agents"], view.get("cut") or 0
        launched, stopped = set(view.get("launched_ids") or []), set(view.get("stopped_ids") or [])
        bad = view.get("unreadable") or 0
        src = (f"- launch ledger: `{view.get('ledger')}`"
               + (f" ({bad} unreadable line{'s' if bad != 1 else ''})" if bad else ""))
    else:
        agents, cut, launched, stopped = [], 0, set(), set()
        src = (f"- launch ledger: `{view.get('ledger')}` could not be read "
               f"({view.get('note') or 'no reason recorded'})")
    legacy, legacy_src = [], None
    for ln in (saved or "").splitlines():
        m = _SAVED_AGENT_LINE.match(ln)
        closed = m and (m.group(1) in launched
                        or (m.group(1) in stopped and ln.endswith(": " + ASYNC_RUNNING)))
        if (m and not closed) or ln.startswith(("- unknown:", "- +")):
            legacy.append(ln)
        elif ln.startswith("- source:"):
            legacy_src = ln.replace("- source:", "- transcript parse source:", 1)
    items = [_ledger_agent_lines(a) for a in agents]

    def render(n_items: int, n_legacy: int) -> str:
        L = list(head)
        for it in items[:n_items]:
            L.extend(it)
        if not agents and state == "read":
            L.append("- none open: every background launch in the ledger has a stop row")
        if agents:
            # bug-487 (L427 (1)): a /clear on 2026-12-01 left the watch unarmed for 2 h while an
            # agent sat idle on its queued lane completions; only the watch sees that stall.
            L.append(watch_line(watch))
        dropped = cut + len(items) - n_items
        if dropped:
            L.append(f"- +{dropped} older open launch(es) not listed (listed: the stalled ones "
                     f"first, then the newest); every row is in the ledger")
        L.append(src)
        if legacy:
            L.append("- from the save-state's transcript parse (not in the ledger: launched "
                     "before it):")
            L.extend(legacy[:n_legacy])
            if n_legacy < len(legacy):
                L.append(f"- +{len(legacy) - n_legacy} more transcript-parse line(s) not listed")
            if legacy_src:
                L.append(legacy_src)
        return "\n".join(L) + "\n"

    n_items, n_legacy = len(items), len(legacy)
    text = render(n_items, n_legacy)
    while _nbytes(text) > AGENTS_SECTION_MAX_BYTES and (n_items or n_legacy):
        if n_legacy:
            n_legacy -= 1
        else:
            n_items -= 1
        text = render(n_items, n_legacy)
    return text


# ---- R3: the per-session handoff file and its pointer ---------------------------------------


def write_pulled_handoff(root: Path, session: str, text: str, *, source: str) -> dict:
    """Write the FULL recall-state report to `handoff_file_path` (atomically: a temp file then
    `os.replace`, so a reader never sees half of it) and arm the session's read gate.

    Raises OSError when the FILE cannot be written (the caller then falls back to the inline
    report, R3). A gate that cannot be armed after the file landed is returned in
    `gate_error` for the pointer to say: the file is still the handoff."""
    path = handoff_file_path(root, session)
    data = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    now = _now()
    try:
        tmp.write_bytes(data)
        os.utime(tmp, (now, now))         # the file's age is read on the handoff clock (reap)
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    state = {"session": str(session), "path": str(path), "bytes": len(data),
             "written_at": now, "source": source or "unknown"}
    gate_error = None
    try:
        for kind in ("pulled", "stood-down"):
            _marker_path(root, session, kind).unlink(missing_ok=True)
        # A stand-down remembered from an earlier unwritable `handoffs/` (b-3) belongs to that
        # episode, not to this handoff (bsd-cah confirm-lite #m-5, L208, 2026-11-24): left in
        # place it silently dropped this new gate on its first call.
        _unwritable_marker(root, session).unlink(missing_ok=True)
        _gate_path(root, session).write_text(json.dumps(state), encoding="utf-8")
    except OSError as e:
        gate_error = f"{type(e).__name__}: {e}"
        _say(f"rmx recall-state --handoff: the read gate for {path} could not be armed: "
             f"{gate_error}")
    _record_event(root, {"event": "write", "session": str(session), "path": str(path),
                         "bytes": len(data), "source": state["source"],
                         **({"gate_error": gate_error} if gate_error else {})})
    reap_handoffs(root, keep=path)
    return {**state, "gate_error": gate_error}


def _row_epoch(row: dict) -> "float | None":
    t = row.get("t")
    if isinstance(t, (int, float)):
        return float(t)
    try:
        return time.mktime(time.strptime(str(row.get("ts"))[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        # An OverflowError from `mktime` (year 1, ch-bsd i1b2 r1 #b-1) is not caught here: this
        # function is only ever the ledger helper's `row_epoch`, whose reap treats any exception
        # as "no readable time" (lead ruling (b), 2026-11-26: one guard per path, each pinned).
        return None


def reap_handoffs(root: Path, *, keep: "Path | None" = None) -> dict:
    """What no session will consult again, reaped when a handoff is written (bsd-cah r1 #m-3,
    2026-11-24): an unread gate past `GATE_EXPIRY_S` stands down (recorded, as its own session
    would have on its next call); a handoff file older than `HANDOFF_KEEP_S`, with its
    markers, is removed; ledger rows older than that are dropped. Without this a session that
    ended unread left its `.gate` forever (every Read in every session then started Python)
    and the files grew one per session. `keep` (the file just written) is never reaped.
    Counts ride back and are recorded as one `reap` row; a failure is said, never silent."""
    d = handoffs_dir(root)
    now = _now()
    out = {"gates": 0, "files": 0, "rows": 0, "errors": 0}
    if not d.is_dir():
        return out
    for gp in sorted(d.glob("*.gate")):
        try:
            st = json.loads(gp.read_text(encoding="utf-8"))
            age = now - float(st.get("written_at") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            continue                          # its own session's gate_status says so
        if age > GATE_EXPIRY_S:
            sess = str(st.get("session") or gp.stem)
            _stand_down(root, sess, st, f"was never read; reaped {age / 3600:.0f} h after it "
                                        f"was written (past the {GATE_EXPIRY_S // 3600} h expiry)")
            out["gates"] += 1
    keep_s = str(keep) if keep else None
    # task 1k D5: a session's nudge markers go once they are a week old, like its file.
    for f in sorted([*d.glob("*.nudged"), *d.glob("*.point")]):
        try:
            if now - f.stat().st_mtime > HANDOFF_KEEP_S:
                f.unlink()
                out["files"] += 1
        except OSError as e:
            out["errors"] += 1
            _say(f"rmx handoff: could not reap {f}: {type(e).__name__}: {e}")
    for f in sorted(d.glob("*.txt")):
        if keep_s and str(f) == keep_s:
            continue
        try:
            if now - f.stat().st_mtime <= HANDOFF_KEEP_S:
                continue
            f.unlink()
            for kind in ("gate", "pulled", "stood-down"):
                f.with_suffix(f".{kind}").unlink(missing_ok=True)
            out["files"] += 1
        except OSError as e:
            out["errors"] += 1
            _say(f"rmx handoff: could not reap {f}: {type(e).__name__}: {e}")
    led = d / HANDOFF_LEDGER
    if led.is_file():
        # The row leg is the shared ledger helper's reap (task-I1.b2 #d6): an unreadable line
        # stays, for telemetry to count.
        from refmatrix import jsonl_ledger
        try:
            out["rows"] = jsonl_ledger.reap(led, now=now, keep_s=HANDOFF_KEEP_S,
                                            row_epoch=_row_epoch)
        except OSError as e:
            out["errors"] += 1
            _say(f"rmx handoff: could not reap old rows of {led}: {type(e).__name__}: {e}")
    if out["gates"] or out["files"] or out["rows"]:
        _record_event(root, {"event": "reap", **out})
    return out


def handoff_pointer(written: dict, *, source: str, savestate: "dict | None",
                    bridge_cause: "str | None" = None,
                    max_bytes: "int | None" = None) -> str:
    """The block SessionStart(compact|clear|resume) injects instead of the report: the file's
    absolute path, its byte count, "read it before any other action; it is the authoritative
    state", the source rule (task 1k D9 1: continue after compaction; report and wait after a
    clear or a resume), the PreCompact bridge's refusal cause when there was one (D2), and the
    R6 goal lines; at most `max_bytes` (`POINTER_MAX_BYTES`, D10)."""
    cap = int(max_bytes or POINTER_MAX_BYTES)
    when = {"compact": "compaction", "clear": "/clear"}.get(source, source or "session start")
    path, n = written["path"], written["bytes"]
    lines = [f"Handoff after {when}: the full recall-state report is in {path} ({n} B)."]
    if written.get("gate_error"):
        lines.append(_clip(f"Read {path} before any other action: it is the authoritative "
                           f"state (the read gate could not be armed: "
                           f"{written['gate_error']}).", 600))
    else:
        lines.append(f"Read {path} before any other action: it is the authoritative state; "
                     f"every other tool call is denied until it is read.")
    if source in SOURCE_RULES:
        lines.append(SOURCE_RULES[source])
    if bridge_cause:
        lines.append(_clip(" ".join(f"The memory bridge PreCompact starts was refused: "
                                    f"{bridge_cause}; the save-state file is on disk, and the "
                                    f"next SessionStart catch-up brings it into the "
                                    f"store.".split()), 700))
    room = cap - _nbytes("\n".join(lines) + "\n") - 1
    if savestate:
        lines.extend(goal_pointer_lines(savestate.get("active_goal"), savestate.get("id") or "?",
                                        max_bytes=room))
    return _clip("\n".join(lines) + "\n", cap)


def handoff_fallback(reason: str, fitted: str) -> str:
    """R3's fallback: one line saying the handoff file could not be written, then 25.1's
    budgeted inline report. Nothing is gated (no file was written)."""
    head = _clip(" ".join(f"handoff file could not be written ({reason}); the budgeted "
                          f"recall-state report follows inline and nothing is gated.".split()),
                 FALLBACK_HEAD_MAX_BYTES)
    return head + "\n" + fitted


# ---- R3b: the read gate, the pull marker and the re-injection --------------------------------


def _same_file(a, b: str) -> bool:
    if not isinstance(a, str) or not a:
        return False
    return os.path.realpath(a) == os.path.realpath(b)


def _load_gate(root: Path, session: str) -> "tuple[dict | None, str | None]":
    """(gate state, problem). (None, None) = this session is not gated."""
    gp = _gate_path(root, session)
    try:
        raw = gp.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, None
    except OSError as e:
        return {"path": str(gp)}, f"its gate state {gp} is unreadable ({type(e).__name__}: {e})"
    try:
        st = json.loads(raw)
    except ValueError:
        st = None
    if not isinstance(st, dict) or not isinstance(st.get("path"), str):
        return {"path": str(gp)}, f"its gate state {gp} is not a JSON object with a path"
    return st, None


def _stand_down(root: Path, session: str, state: dict, reason: str) -> str:
    """Lift a gate that cannot be satisfied, record it, and return the ONE line that says so."""
    path = state.get("path") or "?"
    try:
        _marker_path(root, session, "stood-down").write_text(
            json.dumps({"session": session, "path": path, "reason": reason, "ts": _now_ts()}),
            encoding="utf-8")
        _gate_path(root, session).unlink(missing_ok=True)
    except OSError as e:
        reason += f"; the gate could not be cleared ({type(e).__name__}: {e})"
    _record_event(root, {"event": "stand_down", "session": session, "path": path,
                         "reason": reason})
    return f"rmx handoff gate stood down: {path} {reason}; nothing is gated."


def _unwritable_marker(root: Path, session: str) -> Path:
    """Where a stand-down is remembered when `handoffs/` itself cannot be written (b-3): beside
    it, in the store root, so the stand-down line is said once, not on every call."""
    return Path(root) / f".handoff-stood-down.{handoff_slug(session)}"


def gate_status(root: Path, session: "str | None") -> "tuple[str, dict | None, str]":
    """`("none" | "armed" | "stood_down", state, line)` for `session`. A gate whose file is
    missing, unreadable or past `GATE_EXPIRY_S` stands down here, once, with its line.

    A gate that could not be LIFTED stands down too (bsd-cah r1 #b-3, bug-308, 2026-11-24):
    when `handoffs/` is not writable, neither the pull marker nor the stand-down can persist
    there, and at cbbe9e3f the session stayed denied until the 24 h expiry. Now the gate
    stands down, remembered beside the dir so its one line is said once."""
    if not session:
        return "none", None, ""
    session = str(session)
    hd = handoffs_dir(root)
    um = _unwritable_marker(root, session)
    if um.exists():
        if os.access(hd, os.W_OK):
            _gate_path(root, session).unlink(missing_ok=True)
            um.unlink(missing_ok=True)
        return "none", None, ""
    if _marker_path(root, session, "pulled").exists():
        # A pull whose gate file could not be removed must not keep the session trapped.
        try:
            _gate_path(root, session).unlink(missing_ok=True)
        except OSError:
            pass                              # unwritable dir: handled below if still armed
        if not _gate_path(root, session).exists():
            return "none", None, ""
    state, problem = _load_gate(root, session)
    if state is None:
        return "none", None, ""
    if not os.access(hd, os.W_OK):
        path = state.get("path") or "?"
        line = (f"rmx handoff gate stood down: {path} cannot be marked read ({hd} is not "
                f"writable); nothing is gated.")
        try:
            um.write_text(json.dumps({"session": session, "path": path, "ts": _now_ts()}),
                          encoding="utf-8")
        except OSError as e:
            line += f" (the stand-down could not be remembered: {type(e).__name__}: {e})"
        _record_event(root, {"event": "stand_down", "session": session, "path": path,
                             "reason": f"{hd} is not writable"})
        return "stood_down", state, line
    if problem:
        return "stood_down", state, _stand_down(root, session, state, problem)
    path = state["path"]
    age = _now() - float(state.get("written_at") or 0)
    if age > GATE_EXPIRY_S:
        why = f"was written {age / 3600:.0f} h ago, past the {GATE_EXPIRY_S // 3600} h expiry"
        return "stood_down", state, _stand_down(root, session, state, why)
    if not os.path.isfile(path):
        return "stood_down", state, _stand_down(root, session, state, "is missing")
    if not os.access(path, os.R_OK):
        return "stood_down", state, _stand_down(root, session, state, "is not readable")
    return "armed", state, ""


def gate_decision(root: Path, envelope: dict) -> "tuple[str, str]":
    """PreToolUse: `("allow", "")`, `("deny", reason)` or `("stand_down", line)`. While the
    session's handoff is unread, every tool call but a Read of that exact file is denied."""
    if is_subagent(envelope):
        return "allow", ""
    status, state, line = gate_status(root, envelope.get("session_id"))
    if status != "armed":
        return ("stand_down", line) if status == "stood_down" else ("allow", "")
    path = state["path"]
    ti = envelope.get("tool_input") or {}
    if envelope.get("tool_name") == "Read" and isinstance(ti, dict) \
            and _same_file(ti.get("file_path"), path):
        return "allow", ""
    return "deny", (f"read {path} first: it is the authoritative state (the "
                    f"{state.get('source')} handoff, {state.get('bytes')} B); every other tool "
                    f"call is denied until that Read.")


def _offset_ok(ti: dict) -> bool:
    off = ti.get("offset")
    if off in (None, ""):
        return True
    try:
        return int(off) <= 1
    except (TypeError, ValueError):
        return False


def record_pull(root: Path, envelope: dict) -> "dict | None":
    """PostToolUse(Read): a successful Read of the session's handoff, from its start (no
    offset, or offset <= 1; lead ruling L200), lifts the gate, writes the `.pulled` marker and
    records the pull (path, bytes, seconds since the file was written). A subagent's Read is
    not the session's pull (b-1). A gate that cannot be lifted stands down (b-3): the result
    is then `{"stood_down": line}`. Anything else: None."""
    if is_subagent(envelope) or envelope.get("tool_name") != "Read":
        return None
    session = envelope.get("session_id")
    status, state, line = gate_status(root, session)
    if status == "stood_down":
        return {"stood_down": line}
    if status != "armed":
        return None
    ti = envelope.get("tool_input") or {}
    if not isinstance(ti, dict) or not _same_file(ti.get("file_path"), state["path"]) \
            or not _offset_ok(ti):
        return None
    resp = envelope.get("tool_response")
    if isinstance(resp, dict) and (resp.get("is_error") or resp.get("error")):
        return None
    session = str(session)
    path = state["path"]
    try:
        nbytes = os.stat(path).st_size
    except OSError:
        nbytes = int(state.get("bytes") or 0)
    seconds = round(max(0.0, _now() - float(state.get("written_at") or _now())), 3)
    row = {"session": session, "path": path, "bytes": nbytes, "seconds": seconds}
    # Lift FIRST, then mark (b-3): a marker that cannot be written must not leave the gate.
    try:
        _gate_path(root, session).unlink(missing_ok=True)
    except OSError as e:
        return {"stood_down": _stand_down(root, session, state,
                                          f"was read but its gate could not be lifted "
                                          f"({type(e).__name__}: {e})")}
    try:
        _marker_path(root, session, "pulled").write_text(
            json.dumps({**row, "ts": _now_ts()}), encoding="utf-8")
    except OSError as e:
        _say(f"rmx handoff pulled: the gate is lifted but the read marker for {session} could "
             f"not be written: {type(e).__name__}: {e}")
    _record_event(root, {"event": "pull", **row})
    return row


def remind_line(root: Path, session: "str | None", *, agent: bool = False) -> str:
    """UserPromptSubmit: the one-line pointer while the session's handoff is unread (so a
    tool-less reply cannot skip it for more than one turn), the stand-down line when the gate
    just stood down, else ''. Never for a subagent's prompt (b-1). At most the
    `handoff_remind` channel's bytes (hook_budget)."""
    if agent:
        return ""
    status, state, line = gate_status(root, session)
    if status == "stood_down":
        return line
    if status != "armed":
        return ""
    from refmatrix import hook_budget
    return _clip(f"Handoff pending: read {state['path']} before any other action; it is the "
                 f"authoritative state ({state.get('bytes')} B, written after "
                 f"{state.get('source')}).", hook_budget.resolve("handoff_remind", None) - 1)


def record_precompact_save(root: Path, session: str, *, saved: bool,
                           promote_error: "str | None", save_error: "str | None",
                           promote_queued: "str | None" = None) -> None:
    """One ledger row per PreCompact save (L204, 2026-11-24): whether the save-state file
    landed and whether its STORE COMMIT (the promote) was deferred, and if so whether by the
    `--timeout` bound. The count of commits deferred by the bound is L204's no-go signal
    after release, so it is recorded, not inferred.

    `promote_queued` (task-hook-writes-queue, L212; lead ruling L215, 2026-11-24): the
    queued note of a promote the busy daemon could not confirm, appended durably to the
    hook-writes spool. It is recorded (`queued: true`) but NOT as deferred: L204 counts commits
    left undone, and a queued commit is applied at the daemon's next drain (L211). A FAILED
    enqueue arrives as `promote_error` and is counted as before."""
    err = promote_error or ""
    by_bound = bool(err) and bool(re.search(r"did not answer within|timed out|timeout", err,
                                            re.I))
    _record_event(root, {"event": "precompact", "session": str(session), "saved": bool(saved),
                         "commit_deferred": bool(err), "deferred_by_bound": by_bound,
                         **({"queued": True} if promote_queued and not err else {}),
                         **({"cause": " ".join((err or save_error or "").split())[:300]}
                            if (err or save_error) else {})})


def handoff_events(root: Path, *, since: "str | None" = None) -> dict:
    """`rmx telemetry --context`'s `handoff` view: every handoff written, pulled and stood
    down, from `<store>/handoffs/ledger.jsonl`. Compliance is `len(pulls) / len(written)`;
    `seconds` is from the write (the session's start) to the Read. Unreadable lines are
    counted, never skipped silently."""
    out: dict = {"written": [], "pulls": [], "stand_downs": [], "reaps": [],
                 "precompact_bridge": [],
                 "precompact": {"saves": 0, "save_failures": 0, "commits_deferred": 0,
                                "commits_deferred_by_bound": 0},
                 # L204's no-go signal: one row per PreCompact store commit deferred by the
                 # `--timeout` bound ({ts, session, cause}).
                 "precompact_deferred": [],
                 "unreadable_lines": 0}
    from refmatrix import jsonl_ledger
    p = handoffs_dir(root) / HANDOFF_LEDGER
    if not p.is_file():
        return out
    try:
        # The shared ledger helper's read (task-I1.b2 #d6): it counts every line that is not
        # a JSON object; a row of an event this view does not know is counted below.
        rows, out["unreadable_lines"] = jsonl_ledger.read(p)
    except OSError as e:
        out["error"] = f"{p}: {type(e).__name__}: {e}"
        return out
    keys = {"write": ("written", ("session", "path", "bytes", "source", "gate_error")),
            "pull": ("pulls", ("session", "path", "bytes", "seconds")),
            "stand_down": ("stand_downs", ("session", "path", "reason")),
            "reap": ("reaps", ("gates", "files", "rows", "errors")),
            # task 1k D1/D2: PreCompact's bridge starts, a job id or a refusal's cause.
            PRECOMPACT_BRIDGE_EVENT: ("precompact_bridge", ("session", "job", "cause"))}
    for row in rows:
        if row.get("event") not in (*keys, "precompact"):
            out["unreadable_lines"] += 1
            continue
        if since and str(row.get("ts") or "") < since:
            continue
        if row["event"] == "precompact":
            pc = out["precompact"]
            pc["saves" if row.get("saved") else "save_failures"] += 1
            pc["commits_deferred"] += int(bool(row.get("commit_deferred")))
            pc["commits_deferred_by_bound"] += int(bool(row.get("deferred_by_bound")))
            if row.get("deferred_by_bound"):
                out["precompact_deferred"].append(
                    {"ts": row.get("ts"), "session": row.get("session"),
                     "cause": row.get("cause")})
            continue
        bucket, fields = keys[row["event"]]
        out[bucket].append({"ts": row.get("ts"),
                            **{k: row[k] for k in fields if k in row}})
    return out


# ---- R1 / R2: the PreCompact instruction ----------------------------------------------------


def precompact_instruction(root: Path, session: "str | None", *, memdir: Path,
                           saved: "dict | None", save_failed: bool,
                           checkpoint: bool = True) -> str:
    """PreCompact's whole stdout (R2): at most one summary line naming the task in progress,
    the handoff is authoritative, do not restate files, decisions or plans; it names the
    save-state (R1: the one just written, else the last good one) and the handoff file the
    SessionStart(compact) entry will write (R3: "names the same first action"). Two lines,
    at most `PRECOMPACT_MAX_BYTES`."""
    from refmatrix import memory_layout
    hfile = (str(handoff_file_path(root, session)) if session
             else f"{handoffs_dir(root)}/<this session>.txt")
    after = f"after compaction its full report is written to {hfile} and read before any other action."
    line1 = ("Compaction summary: write at most one line, naming the task in progress. "
             "Do not restate files, decisions or plans.")

    def compose(with_paths: bool) -> str:
        if saved and not save_failed:
            ref = saved["mem_id"] + (f" ({saved['target']})" if with_paths else "")
            line2 = f"The handoff is authoritative: save-state {ref}; {after}"
        else:
            lead = ("This session's save-state could not be written (the cause is on stderr)"
                    if save_failed else
                    "No checkpoint was saved (precompact_checkpoint is off)")
            try:
                cands = memory_layout.iter_savestates(memdir) if memdir.is_dir() else []
            except OSError as e:
                _say(f"rmx precompact: could not list the save-states in {memdir}: "
                     f"{type(e).__name__}: {e}")
                cands = []
            if cands:
                last = Path(cands[0])
                ref = last.stem + (f" ({last})" if with_paths else "")
                line2 = f"{lead}; the last good handoff, {ref}, is authoritative; {after}"
            else:
                line2 = (f"{lead}, and no earlier save-state exists; the report written after "
                         f"compaction to {hfile} is authoritative and is read before any "
                         f"other action.")
        return line1 + "\n" + line2 + "\n"

    text = compose(True)
    if _nbytes(text) > PRECOMPACT_MAX_BYTES:
        text = compose(False)
    return _clip(text, PRECOMPACT_MAX_BYTES)


# ==== task 1k: the whole save-state and the whole recall-state at compaction (L393-L397) =======
#
# The user, 2026-11-30 (L393-L395): compaction gets what /save-state and /recall-state give a
# /clear. Spec `workflow/plans/task-1k-compaction-save-state.md` (approved L397):
# - D1/D2: PreCompact starts the memory bridge as a detached daemon job after the save (the
#   bridge takes 14-93 s, so it finishes after compaction); a refused start is said on stderr,
#   counted, recorded here (`record_precompact_bridge`) and named in the next pointer.
# - D3-D6: `rmx handoff nudge` tells the lead to run /save-state (no commit, no deploy) once
#   the context passes 85% of the way to the auto-compact point, while a save can still run.
# - D7-D10: `recall-state --handoff` on compact, clear AND resume writes the whole recall-state:
#   the session-start pack and the focus context folded in, the status file's goal block, the
#   agents classified from their clones, the daemon and hub versions, the bridge's lag.

# ---- D3-D6: the early save-state nudge ------------------------------------------------------

# D4: the context window W by model id (one row, risk 4). A model id ending in `[1m]` is the 1M
# window whatever its name. Any other model is `nudge-off`: said once per session, counted.
CONTEXT_WINDOWS: "dict[str, int]" = {"claude-opus-5-5": 1_000_000}
ONE_M_SUFFIX = "[1m]"
ONE_M_WINDOW = 1_000_000
AUTOCOMPACT_PCT_ENV = "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE"
# The tokens Claude Code holds back from the window before its auto-compact percentage applies
# (`workflow/measurements/1k-compaction-evidence.md` #point: at pct 70 the boundaries' preTokens
# sat at 0.70 x (W - 20,000) within 0.1-1%).
AUTOCOMPACT_RESERVE_TOKENS = 20_000
NUDGE_SHARE_PCT = 85                  # the nudge fires at 85% of the point (L396 (1))
NUDGE_TAIL_BYTES = 256 * 1024         # the first transcript tail window read for the usage row
NUDGE_TAIL_MAX_BYTES = 4 * 1024 * 1024
SYNTHETIC_MODEL = "<synthetic>"       # Claude Code's own rows (all-zero usage): never the usage


def context_window(model: "str | None") -> "int | None":
    """W for `model` (D4), or None when the table does not know it."""
    if not model:
        return None
    m = str(model)
    if m.endswith(ONE_M_SUFFIX):
        return ONE_M_WINDOW
    return CONTEXT_WINDOWS.get(m)


def nudge_point(model: "str | None", pct_raw: "str | None") -> dict:
    """The nudge threshold T for `model` under the `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` value
    `pct_raw` (D4, L396 (1)), as the `.point` marker records it:

    - override set: P = floor(pct/100 x (W - 20,000)), the auto-compact point; T = floor(0.85 x
      P's fraction), computed exactly (no float rounding at the boundary);
    - no override: T = floor(0.85 x W); P = W (Claude Code's default point is not modelled:
      risk 4);
    - an unknown window, or an override that is not a percentage in (0, 100]: `state: off`
      with the reason.
    """
    from fractions import Fraction
    w = context_window(model)
    if w is None:
        return {"state": "off", "model": model,
                "why": f"no context window is known for model {model!r} (the table holds "
                       f"{', '.join(sorted(CONTEXT_WINDOWS))} and any `{ONE_M_SUFFIX}` id)"}
    raw = (pct_raw or "").strip()
    if raw:
        try:
            pct = Fraction(raw)
        except (ValueError, ZeroDivisionError):
            pct = None
        if pct is None or not 0 < pct <= 100:
            return {"state": "off", "model": model,
                    "why": f"{AUTOCOMPACT_PCT_ENV}={raw!r} is not a percentage in (0, 100]"}
        span = w - AUTOCOMPACT_RESERVE_TOKENS
        p = int(pct * span / 100)
        t = int(Fraction(NUDGE_SHARE_PCT, 100) * pct * span / 100)
        return {"state": "on", "model": model, "w": w, "p": p, "t": t,
                "rule": f"{AUTOCOMPACT_PCT_ENV}={raw}: T = {NUDGE_SHARE_PCT}% of the "
                        f"auto-compact point P = {raw}% of (W - {AUTOCOMPACT_RESERVE_TOKENS:,})"}
    t = int(Fraction(NUDGE_SHARE_PCT, 100) * w)
    return {"state": "on", "model": model, "w": w, "p": w, "t": t,
            "rule": f"no {AUTOCOMPACT_PCT_ENV}: T = {NUDGE_SHARE_PCT}% of the {w:,}-token "
                    f"window"}


def _usage_tokens(rec: dict) -> "tuple[int, str] | None":
    """(input + cache creation + cache read, model) of a main-chain assistant row that carries
    usage (evidence #usage), or None for any other record (a `<synthetic>` row, a sidechain)."""
    if rec.get("type") != "assistant" or rec.get("isSidechain"):
        return None
    msg = rec.get("message")
    if not isinstance(msg, dict) or msg.get("model") == SYNTHETIC_MODEL:
        return None
    u = msg.get("usage")
    if not isinstance(u, dict):
        return None
    try:
        n = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                             "cache_read_input_tokens"))
    except (TypeError, ValueError):
        return None
    return n, str(msg.get("model") or rec.get("requestedModel") or "")


def transcript_usage(transcript: "str | Path | None") -> dict:
    """The context in use: the NEWEST main-chain assistant row's usage in the transcript's tail
    (widening to `NUDGE_TAIL_MAX_BYTES` until one is found). `{"state": "read", "tokens",
    "model"}`; `{"state": "none"}` when the file holds no usage row yet; `{"state":
    "unreadable", "note"}` when it is missing, cannot be read, or holds no JSON line at all;
    a file that does not exist adds `"missing": True` (bug-599: a fresh session's first prompt
    fires before Claude Code writes its transcript, and `nudge` reads that as no rows yet).
    Lines that are not JSON are counted in `unparsable`, never dropped silently."""
    if not transcript:
        return {"state": "unreadable", "note": "the hook envelope names no transcript_path"}
    p = Path(str(transcript))
    try:
        size = p.stat().st_size
        window = NUDGE_TAIL_BYTES
        with open(p, "rb") as f:
            while True:
                start = max(0, size - window)
                f.seek(start)
                lines = f.read(size - start).split(b"\n")
                if start > 0:
                    lines = lines[1:]          # the window began inside a line
                parsed = bad = 0
                found = None
                for ln in reversed(lines):
                    if not ln.strip():
                        continue
                    try:
                        rec = json.loads(ln)
                    except (ValueError, RecursionError):
                        bad += 1
                        continue
                    parsed += 1
                    if isinstance(rec, dict) and found is None:
                        found = _usage_tokens(rec)
                        if found is not None:
                            break
                if found is not None or start == 0 or window >= NUDGE_TAIL_MAX_BYTES:
                    break
                window *= 4
    except OSError as e:
        out = {"state": "unreadable",
               "note": f"the transcript {p} could not be read ({type(e).__name__}: "
                       f"{e.strerror or e})"}
        if isinstance(e, FileNotFoundError):
            out["missing"] = True
        return out
    if found is not None:
        return {"state": "read", "tokens": found[0], "model": found[1], "unparsable": bad}
    if parsed == 0 and bad:
        return {"state": "unreadable",
                "note": f"the transcript {p} holds no JSON line ({bad} line(s) read)"}
    return {"state": "none", "unparsable": bad}


def nudge_line(tokens: int, point: dict) -> str:
    """D6: the one line (at most the `compaction_nudge` channel's bytes) naming N and the
    point P, and saying how to save: now, no commit, no deploy."""
    from refmatrix import hook_budget
    if point.get("p") != point.get("w"):
        where = (f"85% of the way to auto-compaction at {point['p']:,} tokens "
                 f"({AUTOCOMPACT_PCT_ENV}, window {point['w']:,})")
    else:
        where = f"85% of the {point['w']:,}-token context window"
    line = (f"rmx: context at {tokens:,} tokens, past {where}: run /save-state now as a "
            f"triggered run, no commit and no deploy (skip steps 1 and 4, no --commit).")
    return _clip(line, hook_budget.resolve("compaction_nudge", None))


def _read_json_marker(p: Path) -> "dict | None":
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return None                          # rewritten below; an unreadable marker is redone
    return v if isinstance(v, dict) else None


def _write_marker(p: Path, data: dict) -> None:
    """Write a marker atomically (temp file, `os.replace`): the shell fast path may read it
    while it is written."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(data) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def nudge(root: Path, envelope: dict) -> "tuple[str | None, str | None]":
    """`rmx handoff nudge` (D3-D5): `(line, problem)`. The line is said once per crossing of T
    (the `.nudged` marker; main-thread PreCompact removes it, `reset_nudge`); `problem` is the
    ONE stderr line of a failure the caller counts (exit 1 through `hooks._counted`):

    - `nudge-off: …` once per session, when no window is known for the model (the `.point`
      marker then says `off`, so the shell fast path answers every later call);
    - `nudge: …` when the transcript cannot be read or holds no JSON (no line, no marker). A
      transcript that does not exist yet, before the session's first read (no `.point`
      marker), is no rows yet, not a failure: a session's first UserPromptSubmit fires before
      Claude Code writes the file (bug-599, 2026-12-06). Missing after a read, it is a failure.

    A subagent's call (`agent_id`) gives nothing and writes nothing (bug-307's rule)."""
    if is_subagent(envelope):
        return None, None
    session = envelope.get("session_id")
    if not session:
        return None, "nudge: the hook envelope carries no session_id"
    session = str(session)
    nudged = _marker_path(root, session, "nudged")
    pmark = _marker_path(root, session, "point")
    if nudged.exists():
        return None, None
    point = _read_json_marker(pmark)
    if point and point.get("state") == "off":
        return None, None
    u = transcript_usage(envelope.get("transcript_path"))
    if u["state"] == "unreadable":
        if u.get("missing") and not pmark.exists():
            return None, None                # bug-599: no transcript yet, no read yet
        return None, f"nudge: no context usage read: {u['note']}"
    if u["state"] != "read":
        return None, None                    # no assistant row yet: nothing to measure
    if not point or point.get("model") != u["model"]:
        point = nudge_point(u["model"], os.environ.get(AUTOCOMPACT_PCT_ENV))
        try:
            _write_marker(pmark, {**point, "session": session, "ts": _now_ts()})
        except OSError as e:
            return None, (f"nudge: the point marker {pmark} could not be written "
                          f"({type(e).__name__}: {e})")
        if point["state"] == "off":
            return None, f"nudge-off: {point['why']}; no compaction nudge this session"
    if u["tokens"] < int(point["t"]):
        return None, None
    line = nudge_line(u["tokens"], point)
    try:
        _write_marker(nudged, {"session": session, "tokens": u["tokens"], "t": point["t"],
                               "ts": _now_ts()})
    except OSError as e:
        return line, (f"nudge: the line was given but its marker {nudged} could not be written "
                      f"({type(e).__name__}: {e}), so it may repeat")
    return line, None


def reset_nudge(root: Path, session: str) -> "str | None":
    """Main-thread PreCompact (D5): a new crossing starts, so `.nudged` and `.point` go. Returns
    the one line saying a marker could not be removed, else None."""
    for kind in ("nudged", "point"):
        p = _marker_path(root, session, kind)
        try:
            p.unlink(missing_ok=True)
        except OSError as e:
            return (f"the nudge marker {p} could not be removed ({type(e).__name__}: {e}); "
                    f"the nudge stays silent until it is")
    return None


# ---- D1/D2: the bridge PreCompact starts ----------------------------------------------------

PRECOMPACT_BRIDGE_EVENT = "precompact_bridge"


def record_precompact_bridge(root: Path, session: "str | None", *, job: "str | None",
                             cause: "str | None") -> None:
    """One handoffs-ledger row per PreCompact bridge start (D2): the job id it started, or the
    `cause` it was refused for. `last_bridge_refusal` reads it for the next pointer."""
    row = {"event": PRECOMPACT_BRIDGE_EVENT, "session": str(session or "")}
    if job:
        row["job"] = job
    if cause:
        row["cause"] = " ".join(str(cause).split())[:300]
    _record_event(root, row)


def last_bridge_refusal(root: Path, session: str) -> "str | None":
    """The cause of the session's newest PreCompact bridge start when that start was refused
    and no handoff has been written for the session since (D2: the post-compaction pointer
    names it once), else None."""
    from refmatrix import jsonl_ledger
    p = handoffs_dir(root) / HANDOFF_LEDGER
    if not p.is_file():
        return None
    try:
        rows, _bad = jsonl_ledger.read(p)
    except OSError as e:
        return f"the handoffs ledger {p} could not be read ({type(e).__name__}: {e})"
    for row in reversed(rows):
        if str(row.get("session")) != str(session):
            continue
        if row.get("event") == "write":
            return None
        if row.get("event") == PRECOMPACT_BRIDGE_EVENT:
            return row.get("cause") or None
    return None


def last_handoff_source(root: Path, session: "str | None") -> "str | None":
    """The source (`compact`, `clear`, `resume`) of the session's newest handoff write, from
    the handoffs ledger: what a later `rmx recall-state` for that session says in its head, so
    a re-run says what the handoff said. None when the session was never handed off."""
    from refmatrix import jsonl_ledger
    p = handoffs_dir(root) / HANDOFF_LEDGER
    if not session or not p.is_file():
        return None
    try:
        rows, _bad = jsonl_ledger.read(p)
    except OSError:
        return None
    for row in reversed(rows):
        if row.get("event") == "write" and str(row.get("session")) == str(session):
            return str(row.get("source") or "") or None
    return None


# ---- D7-D10: the whole recall-state ---------------------------------------------------------

# D9 1 (L395): what the session does after reading the handoff, by SessionStart source; the
# file's head and the pointer say the same line.
SOURCE_RULES: "dict[str, str]" = {
    "compact": "After compaction: continue the task in progress from this handoff.",
    "clear": "After /clear: report this state to the user, then wait for direction.",
    "resume": "After resume: report this state to the user, then wait for direction.",
}
LIST_AGENTS_LINE = ("Agents: run ListAgents before acting on the agents block; it is the one "
                    "live view, and what it shows overrides any LIVE class below.")
# D9 2: the status file the goal block is read from, first that exists.
STATUS_FILES = ("handoff.md", "workflow/STATUS.md")
GOAL_BLOCK_MAX_BYTES = 8_000
# D9 3: each git call on an agent's clone, and the whole agents block's git reads.
AGENT_GIT_TIMEOUT_S = 2.0
AGENT_BLOCK_BUDGET_S = 10.0
LIVE_WINDOW_S = 600           # a transcript written this recently is LIVE
AGENT_CLASSES = ("LIVE", "DONE", "PARTIAL", "NOT-STARTED")
FOCUS_TOP = 15                # D9 10: the focus graph's rows (the retired resume entry's N)
# D9 10: the focus block's bound, the retired `focus_context` hook channel's 1,500 B; also
# `rmx focus context`'s default `--max-bytes`.
FOCUS_BLOCK_MAX_BYTES = 1_500
# D8: the session-start pack folded into the file, the SAME argv as the generated startup entry
# (`hooks._claude_hook_block` renders this tuple), run as a child of this interpreter.
SESSION_START_PACK_ARGV = ("memory", "recall", "--session-start", "--k", "12", "--scope",
                           "both", "--pack", "--timeout", "10")
SESSION_START_PACK_DEADLINE_S = 25.0


def status_goal(repo: Path) -> dict:
    """D9 2: the `{#active-goal}` block of the project's status file (`STATUS_FILES`, the
    first that exists), verbatim from its heading to the next heading of the same or a higher
    level, cut at `GOAL_BLOCK_MAX_BYTES` on a line boundary with the cut named, and its restore
    command (the first `/goal …` in backticks). `{"state": "read", "path", "text", "cut",
    "bytes", "restore"}`, `{"state": "none", "note"}` with no status file or no block, or
    `{"state": "unreadable", "note"}`."""
    path = next((Path(repo) / f for f in STATUS_FILES if (Path(repo) / f).is_file()), None)
    if path is None:
        return {"state": "none",
                "note": f"status file: none (no {' or '.join(STATUS_FILES)} in {repo})"}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return {"state": "unreadable",
                "note": f"status file {path} could not be read ({type(e).__name__}: {e})"}
    lines = text.splitlines(keepends=True)
    start = level = None
    for i, ln in enumerate(lines):
        m = re.match(r"(#{1,6}) ", ln)
        if m and "{#active-goal}" in ln:
            start, level = i, len(m.group(1))
            break
    if start is None:
        return {"state": "none",
                "note": f"status file {path} has no {{#active-goal}} block (no active goal "
                        f"recorded there)"}
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = re.match(r"(#{1,6}) ", lines[j])
        if m and len(m.group(1)) <= level:
            end = j
            break
    block = lines[start:end]
    while block and not block[-1].strip():
        block.pop()
    whole = "".join(block)
    m = re.search(r"`(/goal [^`\n]+)`", whole)
    out = {"state": "read", "path": str(path), "bytes": _nbytes(whole),
           "restore": m.group(1) if m else None, "cut": 0}
    if _nbytes(whole) <= GOAL_BLOCK_MAX_BYTES:
        out["text"] = whole
        return out
    kept, used = [], 0
    for ln in block:
        if used + _nbytes(ln) > GOAL_BLOCK_MAX_BYTES:
            break
        kept.append(ln)
        used += _nbytes(ln)
    out["text"] = "".join(kept)
    out["cut"] = _nbytes(whole) - used
    return out


def _version_tuple(v: "str | None") -> "tuple[int, ...] | None":
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(x) for x in nums[:4]) if nums else None


def _version_note(theirs: "str | None", ours: str) -> str:
    """`, as this rmx` / `, this rmx X: restart pending` (behind) / `, this rmx X` (other)."""
    if not theirs:
        return f", version unknown (this rmx {ours})"
    if theirs == ours:
        return f" · version {theirs}, as this rmx"
    a, b = _version_tuple(theirs), _version_tuple(ours)
    if a is not None and b is not None and a < b:
        return f" · version {theirs}, this rmx {ours}: restart pending"
    return f" · version {theirs}, this rmx {ours}"


def versions_state(root: Path, daemon_info: dict) -> dict:
    """D9 5: the daemon's and the hub's state and version against this process's own `rmx`
    version. The daemon's version comes from its `ping` (the code that process imported); the
    hub's from `hub_info`. Each failure is a cause in its line, never raised."""
    import refmatrix
    from refmatrix import daemon as daemon_mod
    ours = str(getattr(refmatrix, "__version__", "?"))
    d: dict = {}
    if daemon_info.get("running"):
        try:
            r = daemon_mod.call(root, "ping", {}, timeout=1.0, retries=0)
            res = r.get("result") if isinstance(r, dict) and r.get("ok") else None
            d["version"] = (res or {}).get("version") if isinstance(res, dict) else None
            if res is None:
                d["note"] = f"its ping answered {str(r)[:120]}"
        except Exception as e:  # noqa: BLE001 -- said in the daemon line
            d["note"] = f"its ping failed ({type(e).__name__}: {e})"
    from refmatrix import hub as hub_mod
    h: dict = {"running": False}
    sp = hub_mod.hub_sock_path()
    if not sp.exists():
        h["note"] = f"no hub socket at {sp}"
    else:
        try:
            r = hub_mod.rpc("hub_info", timeout=1.0)
            if r.get("ok"):
                res = r.get("result") or {}
                h.update(running=True, pid=res.get("pid"), version=res.get("version"))
            else:
                h["note"] = f"its socket answered {str(r.get('error'))[:120]}"
        except Exception as e:  # noqa: BLE001 -- said in the hub line
            h["note"] = f"its socket {sp} did not answer ({type(e).__name__}: {e})"
    return {"rmx": ours, "daemon": d, "hub": h}


def bridge_state(root: Path, memdir: Path, daemon_up: bool) -> dict:
    """D9 6: the newest as-memory ingest job the daemon knows (`ingest_gmd_status`) and how many
    memory files were modified after it, i.e. what the next bridge still has to bring in. A
    daemon that is down, or a status op that fails, is the block's cause line."""
    from refmatrix import daemon as daemon_mod
    if not daemon_up:
        return {"note": "the daemon is not running, so no bridge job can be read; the next "
                        "SessionStart catch-up brings the memory files in"}
    try:
        r = daemon_mod.call(root, "ingest_gmd_status", {}, timeout=2.0, retries=0)
    except Exception as e:  # noqa: BLE001 -- said in the block
        return {"note": f"could not read the daemon's ingest jobs ({type(e).__name__}: {e})"}
    if not r.get("ok"):
        return {"note": f"could not read the daemon's ingest jobs: {str(r.get('error'))[:200]}"}
    jobs = [j for j in (r.get("result") or {}).get("jobs") or []
            if isinstance(j, dict) and (j.get("args") or {}).get("as_memory")]
    if not jobs:
        return {"note": "no as-memory ingest job since the daemon started"}
    job = max(jobs, key=lambda j: float(j.get("started_at") or 0))
    since = float(job.get("ended_at") or job.get("started_at") or 0)
    modified, unreadable = 0, 0
    if memdir.is_dir():
        for f in memdir.rglob("*.md"):
            try:
                if f.stat().st_mtime > since:
                    modified += 1
            except OSError:
                unreadable += 1
    return {"job": job.get("id"), "status": job.get("status"), "error": job.get("error"),
            "ended": job.get("ended_at"), "started": job.get("started_at"),
            "modified": modified, "unreadable": unreadable}


def _clone_work(clone: str, deadline: float) -> dict:
    """D9 3's git facts of one agent clone: branch, tip, commits since its trunk's merge-base
    (`_ss_pick_trunk`'s walk), the newest of those commits' time, and the dirty path count;
    each git call bounded by `AGENT_GIT_TIMEOUT_S`, all of them by the block's `deadline`."""
    p = Path(clone)
    if not p.is_dir():
        return {"error": f"clone {clone} is missing (no such directory)"}
    if time.monotonic() >= deadline:
        return {"error": f"clone {clone} not read: the agents block's {AGENT_BLOCK_BUDGET_S:g} s "
                         f"git budget is spent"}

    def git(*args: str) -> "tuple[int | None, str, str]":
        left = max(0.1, min(AGENT_GIT_TIMEOUT_S, deadline - time.monotonic()))
        return _ss_git_run(p, *args, timeout=left)

    args = ("status", "--porcelain=v2", "--branch")
    rc, out, err = git(*args)
    if rc != 0:
        return {"error": _ss_git_failure(args, rc, out, err)}
    branch, tip, dirty = "?", "", 0
    for ln in out.splitlines():
        if ln.startswith("# branch.head "):
            branch = ln.split(" ", 2)[2]
        elif ln.startswith("# branch.oid "):
            tip = ln.split(" ", 2)[2]
        elif ln and not ln.startswith("#"):
            dirty += 1
    facts: dict = {"trunk_errors": [], "trunk_info": ""}
    base = _ss_pick_trunk(p, facts, timeout=max(0.1, min(AGENT_GIT_TIMEOUT_S,
                                                         deadline - time.monotonic())))
    work = {"branch": branch, "tip": tip[:7] if tip and tip != "(initial)" else "",
            "dirty": dirty, "trunk": base}
    if not base:
        why = "; ".join(h + (f" ({d})" if d else "") for h, d in facts["trunk_errors"])
        work["commits_error"] = why or f"no trunk resolves ({facts['trunk_info']})"
        return work
    args = ("log", "--format=%ct", f"{base}..HEAD")
    rc, out, err = git(*args)
    if rc != 0:
        work["commits_error"] = _ss_git_failure(args, rc, out, err)
        return work
    stamps = [int(x) for x in out.split() if x.isdigit()]
    work["commits"] = len(stamps)
    work["last_commit"] = max(stamps) if stamps else None
    return work


def classify_agent(a: dict, work: dict, facts: dict, now: float) -> str:
    """D9 3's class, computed (risk 5: `ListAgents` overrides LIVE):
    LIVE = waiting on a call, or its transcript written within `LIVE_WINDOW_S` and not idle
    (a `queued` completion with no turn after it is idle, never LIVE: bug-487);
    NOT-STARTED = no transcript, or no commits, a clean clone and no tool call;
    DONE = not live, a message (SendMessage) after its last commit, and a clean clone when it
    has one; else PARTIAL."""
    act = a.get("activity") or {}
    st = act.get("state")
    if st == "waiting" or (st == "written" and act.get("mtime") is not None
                           and now - float(act["mtime"]) <= LIVE_WINDOW_S):
        return "LIVE"
    has_clone = bool(a.get("clone"))
    clean = work.get("dirty") == 0 if has_clone else True
    commits = work.get("commits") if has_clone else 0
    if st == "missing" or facts.get("state") == "missing":
        return "NOT-STARTED"
    if commits == 0 and clean and not facts.get("tool_calls"):
        return "NOT-STARTED"
    msg = facts.get("last_message")
    last_commit = work.get("last_commit")
    if msg and clean and "error" not in work and (last_commit is None or msg > last_commit):
        return "DONE"
    return "PARTIAL"


def annotate_agents(view: "dict | None") -> None:
    """D9 3: each open launch of the ledger view gets `work` (its clone's git facts) and `class`
    (`classify_agent`), within the block's `AGENT_BLOCK_BUDGET_S`."""
    from refmatrix import agent_ledger
    if not view or view.get("state") != "read":
        return
    deadline = time.monotonic() + AGENT_BLOCK_BUDGET_S
    now = agent_ledger.now()
    for a in view.get("agents") or []:
        work = _clone_work(str(a["clone"]), deadline) if a.get("clone") else {}
        facts = agent_ledger.transcript_facts(a.get("agent_transcript"))
        a["work"] = work
        a["class"] = classify_agent(a, work, facts, now)
        a["last_message"] = facts.get("last_message")
        if facts.get("state") == "unreadable":
            a["work"]["transcript_error"] = facts.get("error")


def _agent_work_line(a: dict) -> str:
    """The indented third line of an agent row (D9 3): commits, dirty, artifact, class."""
    from refmatrix import agent_ledger
    w = a.get("work") or {}
    parts: "list[str]" = []
    if not a.get("clone"):
        parts.append("no clone recorded")
    elif w.get("error"):
        parts.append(w["error"])
    else:
        if w.get("commits_error"):
            parts.append(f"commits not counted: {w['commits_error']}")
        else:
            n = w.get("commits", 0)
            parts.append(f"{n} commit{'' if n == 1 else 's'} since {w.get('trunk')}")
        parts.append("clean" if w.get("dirty") == 0 else f"{w.get('dirty')} dirty")
    if a.get("clone") and not w.get("error") and w.get("commits"):
        parts.append(f"{w.get('branch')}@{w.get('tip')}")
    elif a.get("last_message"):
        parts.append(f"last message {agent_ledger.iso(a['last_message'])}")
    if w.get("transcript_error"):
        parts.append(f"transcript unreadable ({w['transcript_error']})")
    return f"  work: {', '.join(parts)} · {a.get('class') or '?'}"


def session_start_pack(root: Path, session: "str | None" = None) -> dict:
    """D8: the session-start pack, folded into the handoff file: the generated startup entry's
    own command (`SESSION_START_PACK_ARGV`), run as a child of this interpreter on this store,
    so the pack is the one the startup hook injects, built by the one implementation.
    `{"text"}`, or `{"error"}` naming the exit and the child's last stderr line.

    The child gets the report's session as `RMX_SESSION`: a hook's child has no session
    pointer of its own, and resolving none recorded a `pointer-unresolved` row on every
    handoff (seen 2026-11-30 building 1k: the next report's anomalies counted them)."""
    env = dict(os.environ, REFMATRIX_ROOT=str(root))
    if session:
        env["RMX_SESSION"] = str(session)
    argv = [sys.executable, "-m", "refmatrix.cli", *SESSION_START_PACK_ARGV]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, env=env,
                           cwd=str(Path(root).parent), timeout=SESSION_START_PACK_DEADLINE_S)
    except subprocess.TimeoutExpired:
        return {"error": f"the session-start pack did not finish within "
                         f"{SESSION_START_PACK_DEADLINE_S:g} s"}
    except OSError as e:
        return {"error": f"the session-start pack could not run ({type(e).__name__}: {e})"}
    last = next((ln.strip() for ln in reversed(r.stderr.splitlines()) if ln.strip()), "")
    if r.returncode != 0:
        return {"error": f"the session-start pack exited {r.returncode}"
                         + (f": {last}" if last else "")}
    if not r.stdout.strip():
        return {"error": "the session-start pack printed nothing"
                         + (f" ({last})" if last else "")}
    return {"text": r.stdout if r.stdout.endswith("\n") else r.stdout + "\n"}


def focus_context_lines(fres: dict, top: int, *, milestones: bool = True) -> "list[str]":
    """`rmx focus context`'s lines as rich markup, from the verb's `context` result (the ONE
    renderer: the command prints them, the handoff file's focus block (D9 10) fits their plain
    text). Empty when the graph has no node. `milestones=False` (the handoff file) leaves out
    the git milestones: the STM digest below it lists them, one line per sha (bug-318 G2), and
    a line said twice in one handoff is paid twice."""
    from rich.markup import escape as _esc
    g = fres["graph"]
    nodes = _ss_clean_focus(g["nodes"], limit=top)
    if not nodes:
        return []
    lines: list[str] = [
        f"[bold]focus[/] · {g['events']} events · session {_esc(str(g['session']))}",
        "[dim]L<n> = line in the full log; `rmx focus show <n>` for depth[/]",
    ]
    last_line: dict[str, int] = fres.get("last_line") or {}
    dialogue = fres.get("dialogue") or []
    if dialogue:
        lines.append("[bold]intent[/] [dim](dialogue + reasoning)[/]")
        _marks = {"input": "[magenta]▸[/]", "say": "[green]◂[/]", "reason": "[blue]✎[/]"}
        for d in dialogue[-7:]:
            k = d["kind"]
            mark = _marks.get(k, " ")
            dim = "" if k == "input" else "[dim]"
            undim = "" if k == "input" else "[/]"
            lines.append(f"  {mark} {dim}{_esc(d['terse'][:84])}{undim} [dim]L{d['line']}[/]")
    gits = (fres.get("milestones") or []) if milestones else []
    if gits:
        lines.append("[bold]milestones[/] [dim](git)[/]")
        for m in gits[-6:]:
            lines.append(f"  [yellow]⎇[/] [dim]{_esc(m['terse'][:84])}[/] [dim]L{m['line']}[/]")
    nbr: dict[str, list[tuple[float, str]]] = {}
    for ed in g.get("edges", []):
        a, b, w = ed["source"], ed["target"], ed["weight"]
        if b.lower() not in _SS_FOCUS_NOISE:
            nbr.setdefault(a, []).append((w, b))
        if a.lower() not in _SS_FOCUS_NOISE:
            nbr.setdefault(b, []).append((w, a))
    lines.append("[bold]graph[/]")
    for nd in nodes:
        tops = sorted(nbr.get(nd["name"], []), reverse=True)[:3]
        arrow = ("  [dim]→[/] " + ", ".join(_esc(n) for _, n in tops)) if tops else ""
        ln = last_line.get(nd["name"])
        lref = f"  [dim]L{ln}[/]" if ln else ""
        lines.append(f"  {nd['weight']:>5.2f}  [cyan]{_esc(nd['name'])}[/] "
                     f"[dim]{_esc(str(nd['kind']))} ×{nd['count']}[/]{arrow}{lref}")
    return lines


def fit_focus_lines(lines: "list[str]", cap: int) -> "tuple[str, int]":
    """The markup lines as plain text fitted to `cap` UTF-8 bytes, whole lines in render order
    with a one-line omitted trailer: (text, lines kept). One byte is held back for the newline
    written after a trailer (2026-11-13: the cap is on what is printed)."""
    from rich.text import Text as _Text
    from refmatrix import hook_budget
    plain = [_Text.from_markup(ln).plain + "\n" for ln in lines]
    f = hook_budget.fit_blocks(plain, max(1, cap - 1),
                               trailer=lambda n: f"+{n} line(s) omitted to fit {cap} B; "
                                                 f"`rmx focus context --max-bytes N` for more")
    text = f.text if f.text.endswith("\n") else f.text + "\n"
    return text, f.kept


def focus_block(s, *, top: int = FOCUS_TOP) -> str:
    """D9 10: the session's focus context (`focus_context_lines`), at most the `focus_context`
    channel's bytes; a graph with no node is its header and one line."""
    fres = _verbs_late()._focus_context(s, top=max(top * 3, 30))
    lines = focus_context_lines(fres, top, milestones=False)
    if not lines:
        return (f"focus · {fres['graph'].get('events', 0)} events · session {s.session}\n"
                f"  no focus yet\n")
    return fit_focus_lines(lines, FOCUS_BLOCK_MAX_BYTES)[0]
