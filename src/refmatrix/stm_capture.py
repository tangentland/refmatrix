"""STM capture: the body of `rmx focus hook` for the four events the mod takes over (task 24.2a
R3, d3, d4).

`rmx focus hook --event input / tool-pre / tool / say` (the CLI twin) and the engine verb
`rmx_focus_observe` (the host's call) both run `observe` below: ONE body, moved here out of
`cli/focus_cmds.py` (the helpers keep their names and their docstrings). It reads no stdin and no
transcript of its own accord: the caller hands it the event's data, and the session it was given is
used verbatim (R2: never resolved by the pid ladder, never validated against a ring). The pid
pointer write stays in the CLI twin (d4): a pointer exists only for callers that cannot name the
session.

Engine layer: imports nothing from `verbs` or `cli` (tests/test_import_layering_census.py)."""
from __future__ import annotations

import json
import re as _re_mod
import sys
from pathlib import Path

from refmatrix import shell_calls as _shell_calls

# A git MILESTONE (bug-318) is a ref-moving git verb that the command RAN as a command (not a
# `git ...` inside a quoted string, an echo, a grep pattern, a `rmx focus note`) and that moved
# HEAD or a ref (`git_ref_sig` differs from before the call). Read-only and non-moving verbs
# are not milestones.
GIT_MILESTONE_VERBS = ("commit", "push", "merge", "rebase", "checkout", "switch", "tag",
                       "reset", "revert", "cherry-pick", "pull")


def git_milestone_calls(cmd: str, cwd: str = "") -> "list[tuple[str, str]]":
    """(verb, repo dir) for EVERY ref-moving git verb `cmd` runs as a command, in order. The
    repo is where that call runs: `cwd`, moved by the `cd`/`pushd` before it in the same chain
    or subshell (a `( ... )` restores it), then by each `-C <path>` of the call (`~` expanded,
    relative to the directory so far): `shell_calls.calls`, filtered to the milestone verbs."""
    return [(c.git_verb, c.repo) for c in _shell_calls.calls(cmd, cwd)
            if c.git_verb in GIT_MILESTONE_VERBS]


def _last_assistant_text(transcript_path: str) -> str:
    """Extract the most recent assistant message text from a Claude Code
    transcript JSONL. Each line is `{type, message:{role, content:[...]}}`;
    we want the last `type==assistant` with text blocks (tool-only turns are
    skipped). Returns collapsed whitespace, '' on any failure."""
    import re as _re
    try:
        lines = Path(transcript_path).read_text().splitlines()
    except OSError:
        return ""
    for ln in reversed(lines):
        try:
            d = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if d.get("type") != "assistant":
            continue
        msg = d.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            text = " ".join(b.get("text", "") for b in content
                            if isinstance(b, dict) and b.get("type") == "text")
        else:
            text = ""
        text = _re.sub(r"\s+", " ", text).strip()
        if text:
            return text
    return ""


_CONTENT_VERBS = ("commit", "merge", "cherry-pick", "revert")


def _git_ref_sig(repo: str) -> str:
    """HEAD plus every ref, as one string: it changes iff a commit, merge, reset, checkout,
    tag, pull or push moved something. RAISES when the state cannot be read (git missing, a
    timeout, not a repo): the caller records that, it never means "nothing moved"."""
    import hashlib
    import subprocess
    h = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                       text=True, timeout=5)
    refs = subprocess.run(["git", "-C", repo, "for-each-ref"], capture_output=True,
                          text=True, timeout=5)
    if h.returncode or refs.returncode or not h.stdout.strip():
        raise RuntimeError(f"git exit {h.returncode}/{refs.returncode} in {repo}")
    return f"{h.stdout.strip()}:{hashlib.sha1(refs.stdout.encode()).hexdigest()[:12]}"


def _git_head_line(repo: str) -> str:
    """`<short-sha> <subject>` of HEAD, read from git, never from a command's output.
    RAISES when it cannot be read."""
    import subprocess
    r = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%h %s", "HEAD"],
                       capture_output=True, text=True, timeout=5)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError(f"git log exit {r.returncode} in {repo}")
    return r.stdout.strip()


def _git_diff_summary(repo: str) -> "tuple[str, list[str]]":
    """(diffstat summary, changed files) for the just-created HEAD commit.
    Captured right after a milestone so the event carries WHAT changed; the
    changed files become refs so they enter the focus graph as real signal."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "-C", repo, "show", "--stat", "--format=", "HEAD"],
            capture_output=True, text=True, timeout=5)
    except Exception:
        return "", []
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    summary = lines[-1].strip() if lines and "changed" in lines[-1] else ""
    files = [ln.split("|")[0].strip() for ln in lines if "|" in ln]
    return summary, files[:10]


# Line comments the codebase actually uses. `--` would collide with diff
# metadata, so SQL comments are matched only with following whitespace.
_COMMENT_RE = _re_mod.compile(r"^\+\s*(#|//|\*|--\s)")


# Comment lines that carry no rationale: directives, noqa pragmas, shebangs,
# and section rules like `# ----------`.
_COMMENT_NOISE_RE = _re_mod.compile(
    r"^(#!|#\s*(type:|noqa|pragma|pylint|ruff|fmt:|isort:|-{3,}|={3,})"
    r"|//\s*(eslint|@ts-|prettier))"
)


def _git_commit_rationale(repo: str) -> str:
    """The commit message BODY (everything after the subject line).

    The densest rationale an agent produces, and structurally mandatory — it
    gets written to finish the task, not because someone asked for memory.
    `_git_diff_summary`'s sibling event kept only the subject (the first line
    of `git commit` output), discarding exactly the part that says WHY."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "-C", repo, "log", "-1", "--format=%B", "HEAD"],
            capture_output=True, text=True, timeout=5)
    except Exception:
        return ""
    parts = (r.stdout or "").split("\n", 1)
    body = parts[1].strip() if len(parts) > 1 else ""
    # Drop trailers (Co-Authored-By, Signed-off-by, …) — provenance, not why.
    keep = [ln for ln in body.splitlines()
            if not _re_mod.match(r"^[A-Z][A-Za-z-]+-[Bb]y:\s", ln.strip())]
    return "\n".join(keep).strip()


def _git_added_comments(repo: str, limit: int = 12) -> "tuple[list[str], list[str]]":
    """(rendered `file: comment` lines, files that gained them) for HEAD.

    Where the LOCAL why lives: a comment sits next to the code it explains, and
    in this codebase writing one is near-mandatory by style. Mined from the
    diff rather than requested, so it costs no new discipline."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "-C", repo, "show", "--unified=0", "--no-color",
             "--format=", "HEAD"],
            capture_output=True, text=True, timeout=5)
    except Exception:
        return [], []
    out: list[str] = []
    files: list[str] = []
    cur = ""
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("+++ b/"):
            cur = ln[6:].strip()
            continue
        if not _COMMENT_RE.match(ln):
            continue
        text = ln[1:].strip().lstrip("#/*- ").strip()
        if not text or _COMMENT_NOISE_RE.match(ln[1:].strip()):
            continue
        if len(text) < 12:      # `ok`, `TODO`, closing markers — no rationale
            continue
        out.append(f"{cur}: {text}" if cur else text)
        if cur and cur not in files:
            files.append(cur)
        if len(out) >= limit:
            break
    return out, files[:10]



def _tool_call_key(d: dict) -> str:
    """Stable id pairing a PreToolUse with its PostToolUse. Prefers the
    harness-supplied tool_use_id; falls back to a hash of (tool, input) so the
    pairing still works on envelopes that omit it."""
    tid = d.get("tool_use_id") or d.get("toolUseId")
    if isinstance(tid, str) and tid:
        return tid
    import hashlib
    raw = json.dumps(
        [d.get("tool_name"), d.get("tool_input")], sort_keys=True, default=str)
    return "h:" + hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:16]


_TEXTLESS_TOOLS = ("Agent", "Task", "SendMessage")


def _tool_event_fields(d: dict) -> tuple[str, list[str], str | None]:
    """(terse, refs, detail) for one tool envelope — shared by the pre and post
    hooks so a parked call and its completion describe themselves identically.

    `refs` is the graph-facing token set (file paths only, explicitly passed so
    `record()` never ref-extracts a whole command line). `detail` is the
    verbatim action — the command string, the grep pattern — which `terse`
    drops as soon as any path ref is extractable."""
    tool = d.get("tool_name") or "tool"
    if tool in _TEXTLESS_TOOLS or str(tool).startswith("mcp__"):
        # Task U1 D2c (bug-326): a spawn's prompt, a message's text and an MCP call's input
        # never reach the ring (nor the in-flight sidecar): the tool name only.
        return str(tool), [], None
    ti = d.get("tool_input") or {}
    refs: list[str] = []
    fp = ti.get("file_path")
    if isinstance(fp, str):
        refs.append(fp)
    for e in (ti.get("edits") or []):
        if isinstance(e, dict) and isinstance(e.get("file_path"), str):
            refs.append(e["file_path"])
    cmd = ti.get("command")
    if not refs and isinstance(cmd, str):
        from refmatrix import stm as _stm_mod
        refs = [m for m in _stm_mod._PATH_RE.findall(cmd)
                if ("/" in m or "." in m)][:8]
    if isinstance(cmd, str) and cmd.strip():
        detail = cmd.strip()
    elif isinstance(ti, dict) and ti:
        # Grep/Read/Glob and friends: keep the structured input, minus bulk
        # payloads that would swamp the ring.
        slim = {k: v for k, v in ti.items()
                if k not in ("content", "new_string", "old_string", "edits")}
        detail = json.dumps(slim, default=str) if slim else None
    else:
        detail = None
    terse = f"{tool} {' '.join(refs) or (cmd or '')}".strip()[:300]
    return terse, refs, detail




# ---- the capture body (the four events) -------------------------------------------------------

OBSERVE_EVENTS = ("input", "tool-pre", "tool", "say")
# How much of the ring's log tail `recorded_tool_use` reads: a duplicate `tool` event is a retry
# of the call that was just recorded, so its id is in the last few events; the ring is the full
# append-only log, and a hook must not re-read a whole session's file on every tool call.
_DUP_TAIL_BYTES = 256 * 1024


def recorded_tool_use(s, tool_use_id: str) -> bool:
    """Has the ring already recorded an event for this `tool_use_id`? Read from the ring's log,
    so the answer survives a process or daemon restart (24.6 d6, R3)."""
    needle = json.dumps(tool_use_id)
    try:
        size = s._path.stat().st_size
        with s._path.open("rb") as f:
            f.seek(max(0, size - _DUP_TAIL_BYTES))
            tail = f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return False
    return any(('"tool_use_id": ' + needle) in ln for ln in tail.splitlines())


def observe(root: Path, event: str, session: str, *, tool: "str | None" = None,
            input: "dict | None" = None, result: "dict | str | None" = None,
            tool_use_id: "str | None" = None, prompt: "str | None" = None,
            text: "str | None" = None, transcript_path: "str | None" = None,
            agent_id: "str | None" = None, cwd: "str | None" = None,
            owner_pid: "int | None" = None) -> dict:
    """Record one Claude Code hook event in `session`'s ring (the body of `rmx focus hook`,
    moved here, task 24.2a R3). Raises `OSError` when the ring cannot be written: the CLI turns
    it into its one `Error:` line and exit 1, the host into a failed verb call, never swallowed.

    `input` (UserPromptSubmit) keeps task 21.1 R9's order: the pre-prompt snapshot (the first
    state change, for every non-empty prompt, ambient included), the sweep of parked calls, then
    the input record (non-ambient only). `tool-pre` parks the call, with the ref state before
    any ref-moving git verb (bug-318). `tool` clears it and records the git milestones, the
    harvested why and the tool event. `say` records the turn's answer: `text`, else the last
    assistant message of `transcript_path`. `owner_pid` is the Claude pid the CLI twin resolved
    (it names the owner of a recorded sweep failure); the host passes none.

    Answers `{"recorded": bool, ...}`. A `tool` event for a `tool_use_id` the ring already holds
    records nothing and answers `{"recorded": False, "replayed": True}` (R14)."""
    from refmatrix import stm as stm_mod
    if event not in OBSERVE_EVENTS:
        raise ValueError(f"observe: unknown event {event!r} (one of {', '.join(OBSERVE_EVENTS)})")
    s = stm_mod.Stm(root, session)
    d = {"tool_name": tool, "tool_input": input, "tool_use_id": tool_use_id, "cwd": cwd,
         "tool_response": result}
    if event == "tool-pre":
        terse, refs, detail = _tool_event_fields(d)
        cmd = (input or {}).get("command")
        # bug-318: the ref state BEFORE a command that runs a ref-moving git verb, so the
        # post hook can tell a milestone (something moved) from a failed or no-op verb.
        sig = None
        if isinstance(cmd, str):
            sig = {}
            for _verb, prepo in git_milestone_calls(cmd, cwd or str(Path(root).parent)):
                if prepo.startswith("?"):
                    continue
                try:
                    sig[prepo] = _git_ref_sig(prepo)
                except Exception as e:  # noqa: BLE001 -- the post hook records it, visibly
                    sig[prepo] = f"!{type(e).__name__}"
            sig = sig or None
        s.inflight_begin(_tool_call_key(d), terse=terse, refs=refs, detail=detail, sig=sig)
        return {"recorded": True, "event": event, "parked": True}
    if event == "input":
        if prompt:
            s.snapshot_pre_prompt(prompt)
        # Top of a turn: anything still parked from the previous one never completed. Fold it
        # in before recording the new prompt so the abandoned call sits in front of it on the
        # timeline. A failure is said and recorded (`sweep-failed`), never swallowed.
        try:
            s.inflight_sweep()
        except Exception as e:  # noqa: BLE001 — reported and recorded below
            print(f"rmx focus hook: in-flight sweep failed: {type(e).__name__}: {e}",
                  file=sys.stderr)
            if not stm_mod.record_pointer_error("sweep-failed", root=root, owner=owner_pid,
                                                error=f"{type(e).__name__}: {e}",
                                                session=session):
                stm_mod.say_unrecorded("sweep-failed", who="rmx focus hook")
        if prompt and not stm_mod.is_ambient_text(prompt):
            s.record("input", prompt[:300], extra={"prompt_sha": stm_mod.prompt_sha(prompt)})
            return {"recorded": True, "event": event}
        return {"recorded": False, "event": event}
    if event == "say":
        # Stop hook: my reply. refs=[] keeps it text-only (visible in the intent thread)
        # without admitting prose tokens into the focus graph.
        body = text if text is not None else _last_assistant_text(transcript_path or "")
        if body:
            s.record("say", body[:300], refs=[])
            return {"recorded": True, "event": event}
        return {"recorded": False, "event": event}
    # event == "tool"
    if tool_use_id and recorded_tool_use(s, tool_use_id):
        return {"recorded": False, "replayed": True, "event": event}
    own = {"tool_use_id": tool_use_id} if tool_use_id else None
    parked = s.inflight_end(_tool_call_key(d)) or {}
    terse, refs, detail = _tool_event_fields(d)
    cmd = (input or {}).get("command")
    # Git milestones (bug-318): EVERY ref-moving git call the command ran, each judged in the
    # repo it ran in; recorded as `<verb> <short-sha> <subject>` read from git, never from the
    # output. Nothing is guessed (L221: STM capture is a memory path): a state that cannot be
    # read, before or after, is recorded as such; only a read that shows no movement drops the
    # event.
    calls = (git_milestone_calls(cmd, cwd or str(Path(root).parent))
             if isinstance(cmd, str) else [])
    per_repo: "dict[str, str]" = {}
    for verb, repo in calls:       # one event per repo: the verb that carries content
        if repo not in per_repo or (per_repo[repo] not in _CONTENT_VERBS
                                    and verb in _CONTENT_VERBS):
            per_repo[repo] = verb
    parked_sig = parked.get("sig")
    if not isinstance(parked_sig, dict):   # parked by an older build: a str
        parked_sig = {}
    n = 0
    for repo, sub in per_repo.items():
        if repo.startswith("?"):
            s.record("git", f"{sub} (repo unknown: {repo[1:]})"[:300], refs=[], detail=detail,
                     extra=own)
            n += 1
            continue
        before = parked_sig.get(repo)
        try:
            after = _git_ref_sig(repo)
        except Exception as e:  # noqa: BLE001
            s.record("git", f"{sub} (ref state unreadable: {type(e).__name__})"[:300],
                     refs=[], detail=detail, extra=own)
            n += 1
            continue
        if before is None:
            s.record("git", f"{sub} (ref state before unknown: no PreToolUse record)"[:300],
                     refs=[], detail=detail, extra=own)
            n += 1
            continue
        if before.startswith("!"):
            s.record("git", f"{sub} (ref state before unreadable: {before[1:]})"[:300],
                     refs=[], detail=detail, extra=own)
            n += 1
            continue
        if after == before:
            continue
        try:
            terse = f"{sub} {_git_head_line(repo)}"
        except Exception as e:  # noqa: BLE001
            terse = f"{sub} (head unreadable: {type(e).__name__})"
        diff_refs: list[str] = []
        if sub in ("commit", "merge", "cherry-pick", "revert"):
            diff_refs = _git_diff_summary(repo)[1]
        s.record("git", terse[:300], refs=diff_refs, detail=detail, extra=own)
        n += 1
        # Harvest the WHY from the two channels that are already mandatory, rather than asking
        # the agent to volunteer it (a `focus note` the agent must remember to call is,
        # empirically, not called). A merge is skipped: its body is generated, not authored.
        if sub in ("commit", "cherry-pick", "revert"):
            body = _git_commit_rationale(repo)
            if body:
                head = body.splitlines()[0].strip()
                s.record("reason", f"why {sub}: {head}"[:300], refs=diff_refs, detail=body,
                         extra=own)
                n += 1
            comments, cfiles = _git_added_comments(repo)
            if comments:
                s.record("reason", f"comments added ({len(comments)}): {comments[0]}"[:300],
                         refs=cfiles or diff_refs, detail="\n".join(comments), extra=own)
                n += 1
    if n:
        return {"recorded": True, "event": event, "events": n}
    s.record("tool", terse, refs=refs, detail=detail, extra=own)
    return {"recorded": True, "event": event, "events": 1}
