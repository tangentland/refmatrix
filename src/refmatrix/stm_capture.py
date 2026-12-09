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
    relative to the directory so far): `shell_calls.calls`, filtered to the milestone verbs.

    Read in the dispatcher's mode (bug-233, 2026-12-08): a variable the line set earlier
    (`c=/clone; git -C $c merge …`) resolves, an unresolved one is `?cd $X` (unknown, never
    `<cwd>/$X`, bug-381), and the calls of an `sh -c` argument or of a heredoc fed to a shell
    are read too. The plain mode took `git -C $c` for `<cwd>/$c`, a directory that does not
    exist, and filed `merge (ref state unreadable: RuntimeError)` for the lead's clone work."""
    return [(c.git_verb, c.repo) for c in _shell_calls.calls(cmd, cwd, dispatch=True)
            if c.git_verb in GIT_MILESTONE_VERBS]


# bug-104 (2026-12-08): an interpreter's inline script is code, not a command line. Its
# `s.replace`, `collections.Counter` and `sys.path.insert` led the lead's focus topics. Each
# entry: the interpreter's name (`python3.14`, `.venv/bin/python` read by basename) and the
# flag whose next word is the script. A shell's `-c` argument IS a command line: it is read
# for refs the same way, one level down.
_SCRIPT_FLAGS = (
    (_re_mod.compile(r"^python[\d.]*$"), _re_mod.compile(r"^-[A-Za-z]*c$")),
    (_re_mod.compile(r"^(node|deno|bun)$"), _re_mod.compile(r"^(-e|-p|--eval|--print)$")),
    (_re_mod.compile(r"^(perl|ruby)$"), _re_mod.compile(r"^-[A-Za-z]*[eE]$")),
    (_re_mod.compile(r"^osascript$"), _re_mod.compile(r"^-e$")),
)


def command_ref_text(cmd: str, _depth: int = 0) -> str:
    """The words of a Bash command line that refs are read from: every simple command's
    words (`shell_calls.segments`, which skips heredoc bodies), less the script argument of an
    interpreter (`_SCRIPT_FLAGS`); a shell's `-c` argument is read the same way, at most two
    levels down. `python3 - <<EOF … EOF` keeps `python3 -`; `python3 -c '…' out.txt` keeps
    `out.txt`; `cat > f.py <<'EOF'` keeps `f.py`."""
    out: "list[str]" = []
    for seg in _shell_calls.segments(cmd):
        if seg in (_shell_calls.OPEN, _shell_calls.CLOSE, _shell_calls.PIPE):
            continue
        words = list(seg)
        head = _shell_calls.strip_prefix(list(words))
        out.extend(words[:len(words) - len(head)])       # `X=/a/b cmd`: X's path counts
        if not head:
            continue
        name = head[0].rsplit("/", 1)[-1]
        shell = name in _shell_calls.SHELLS
        flag = next((f for n, f in _SCRIPT_FLAGS if n.match(name)), None)
        out.append(head[0])
        k = 1
        while k < len(head):
            w = head[k]
            if shell and _shell_calls._SHELL_C_RE.match(w) and k + 1 < len(head):
                out.append(w)
                if _depth < 2:
                    out.append(command_ref_text(head[k + 1], _depth + 1))
                k += 2
                continue
            if flag is not None and flag.match(w) and k + 1 < len(head):
                out.append(w)
                k += 2                                    # the script: not a ref source
                continue
            out.append(w)
            k += 1
    return " ".join(out)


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


def _git_read(repo: str, *args: str) -> str:
    """THE git read of the milestone capture (bug-233, 2026-12-08): `git -C <repo> <args>`'s
    stdout. RAISES on a non-zero exit (`RuntimeError`), a timeout or a missing git: four
    readers here (`_git_diff_summary`, `_git_commit_rationale`, `_git_added_comments`, and
    the two below) used to catch every exception and answer empty, so a failed read looked
    like a commit that changed nothing. `observe` counts and prints each failure."""
    import subprocess
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=5)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} exit {r.returncode} in {repo}")
    return r.stdout


def _git_ref_sig(repo: str) -> str:
    """HEAD plus every ref, as one string: it changes iff a commit, merge, reset, checkout,
    tag, pull or push moved something. RAISES when the state cannot be read (git missing, a
    timeout, not a repo): the caller records that, it never means "nothing moved"."""
    import hashlib
    head = _git_read(repo, "rev-parse", "HEAD").strip()
    refs = _git_read(repo, "for-each-ref")
    if not head:
        raise RuntimeError(f"git rev-parse HEAD printed nothing in {repo}")
    return f"{head}:{hashlib.sha1(refs.encode()).hexdigest()[:12]}"


def _git_head_line(repo: str) -> str:
    """`<short-sha> <subject>` of HEAD, read from git, never from a command's output.
    RAISES when it cannot be read."""
    line = _git_read(repo, "log", "-1", "--format=%h %s", "HEAD").strip()
    if not line:
        raise RuntimeError(f"git log printed nothing in {repo}")
    return line


def _git_diff_summary(repo: str) -> "tuple[str, list[str]]":
    """(diffstat summary, changed files) for the just-created HEAD commit, in the repo the
    call acted on. Captured right after a milestone so the event carries WHAT changed; the
    changed files become refs so they enter the focus graph as real signal. RAISES when git
    cannot be read (`_git_read`)."""
    lines = [ln for ln in _git_read(repo, "show", "--stat", "--format=", "HEAD").splitlines()
             if ln.strip()]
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
    of `git commit` output), discarding exactly the part that says WHY. RAISES
    when git cannot be read (`_git_read`)."""
    parts = _git_read(repo, "log", "-1", "--format=%B", "HEAD").split("\n", 1)
    body = parts[1].strip() if len(parts) > 1 else ""
    # Drop trailers (Co-Authored-By, Signed-off-by, …) — provenance, not why.
    keep = [ln for ln in body.splitlines()
            if not _re_mod.match(r"^[A-Z][A-Za-z-]+-[Bb]y:\s", ln.strip())]
    return "\n".join(keep).strip()


def _git_added_comments(repo: str, limit: int = 12) -> "tuple[list[str], list[str]]":
    """(rendered `file: comment` lines, files that gained them) for HEAD.

    Where the LOCAL why lives: a comment sits next to the code it explains, and
    in this codebase writing one is near-mandatory by style. Mined from the
    diff rather than requested, so it costs no new discipline. RAISES when git
    cannot be read (`_git_read`)."""
    diff = _git_read(repo, "show", "--unified=0", "--no-color", "--format=", "HEAD")
    out: list[str] = []
    files: list[str] = []
    cur = ""
    for ln in diff.splitlines():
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

# The bulk keys the ring drops from a non-Bash tool's input (`tool_event_fields`'s `detail`): the
# ONE copy, which `instructions` imports (a bind on a key the ring drops can never be hit by
# replay, bsd-i1b1 r1 #b-1; task 24.6 R4 folded its second copy here).
RING_DROPPED_KEYS = frozenset({"content", "new_string", "old_string", "edits"})


def is_textless(tool: "str | None") -> bool:
    """Task U1 D2c (bug-326, L255): a spawn, a message and an MCP call are recorded by tool name
    only, never their prompt, message or arguments (24.6 d5: one ring policy on both
    transports)."""
    t = str(tool or "")
    return t in _TEXTLESS_TOOLS or t.startswith("mcp__")


def tool_event_fields(tool_name: "str | None", tool_input: "dict | None", *,
                      cwd: "str | None", tool_use_id: "str | None",
                      agent_id: "str | None") -> dict:
    """THE tool-event builder (task 24.6 R4, L128, Q34): one tool call's ring fields, shared by
    the pre and the post halves of both transports (the shell hook and `rmx_focus_observe`
    reach it through `observe`), so a parked call, its completion, its git milestone and its
    `abandoned` line describe themselves identically.

    `terse` is the graph-facing summary, `refs` the graph-facing token set (file paths only,
    passed explicitly so `record()` never ref-extracts a whole command line), `detail` the
    verbatim action (the command string, the structured input less `RING_DROPPED_KEYS`), which
    `terse` drops as soon as a path ref is extractable. `tool`, `cwd` and `tool_use_id` are the
    call's own, and `origin` is `agent:<agent_id>` for a subagent's call, else `parent` (19.0
    R2's field, which `Stm.events_n` reads). A textless tool (`is_textless`) keeps its name
    only."""
    tool = tool_name or "tool"
    fields = {"tool": str(tool), "cwd": cwd, "tool_use_id": tool_use_id,
              "origin": f"agent:{agent_id}" if agent_id else "parent"}
    if is_textless(tool):
        return {"terse": str(tool), "refs": [], "detail": None, **fields}
    ti = tool_input or {}
    refs: list[str] = []
    for key in ("file_path", "notebook_path"):      # NotebookEdit names its file so (q10)
        fp = ti.get(key)
        if isinstance(fp, str):
            refs.append(fp)
    for e in (ti.get("edits") or []):
        if isinstance(e, dict) and isinstance(e.get("file_path"), str):
            refs.append(e["file_path"])
    cmd = ti.get("command")
    if not refs and isinstance(cmd, str):
        from refmatrix import stm as _stm_mod
        # bug-104: from the command line, never from an inline script's body
        refs = [m for m in _stm_mod._PATH_RE.findall(command_ref_text(cmd))
                if ("/" in m or "." in m)][:8]
    if isinstance(cmd, str) and cmd.strip():
        detail = cmd.strip()
    elif isinstance(ti, dict) and ti:
        # Grep/Read/Glob and friends: keep the structured input, minus bulk
        # payloads that would swamp the ring.
        slim = {k: v for k, v in ti.items() if k not in RING_DROPPED_KEYS}
        detail = json.dumps(slim, default=str) if slim else None
    else:
        detail = None
    terse = f"{tool} {' '.join(refs) or (cmd or '')}".strip()[:300]
    return {"terse": terse, "refs": refs, "detail": detail, **fields}


# The fields a ring line carries for its call (R4): every tool-call line (the `tool` line, a git
# milestone, the sweep's `abandoned` line) takes them from the builder.
CALL_FIELDS = ("tool", "cwd", "tool_use_id", "origin")


def call_extra(fields: dict) -> dict:
    """The builder's call fields as a ring line's `extra` (a None `cwd` or `tool_use_id` is
    left out: an envelope that names none records none)."""
    return {k: fields[k] for k in CALL_FIELDS if fields.get(k) is not None}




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
            owner_pid: "int | None" = None, call_log: bool = False) -> dict:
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

    Every tool-call line carries the builder's `tool`, `cwd`, `tool_use_id` and `origin`
    (`tool_event_fields`, task 24.6 R4), the park record included, so the sweep's `abandoned`
    line carries them too. A `tool` event whose `result` is the engine's error answer
    (`{"isError": true, "result": <text>}`: a call the permission check refused, re-probe row 4)
    records that text, whole, as `refused` (24.6 C5). `call_log` (24.6 R9: the verb sets it for
    a mod caller only) makes a `tool-pre` of a textless call (`is_textless`) also append its full
    text to the session's call log (`stm.call_log_append`); the shell twin never sets it.

    Answers `{"recorded": bool, ...}`. A `tool` event for a `tool_use_id` the ring already holds
    records nothing and answers `{"recorded": False, "replayed": True}` (R14)."""
    from refmatrix import stm as stm_mod
    if event not in OBSERVE_EVENTS:
        raise ValueError(f"observe: unknown event {event!r} (one of {', '.join(OBSERVE_EVENTS)})")
    s = stm_mod.Stm(root, session)
    # bug-103: an input or say line of a subagent or teammate names it too (tool lines carry
    # `origin` from the builder), so the lead's focus readers skip it (`stm.is_own_event`)
    agent_origin = {"origin": f"agent:{agent_id}"} if agent_id else {}
    d = {"tool_name": tool, "tool_input": input, "tool_use_id": tool_use_id, "cwd": cwd,
         "tool_response": result}
    fields = (tool_event_fields(tool, input, cwd=cwd, tool_use_id=tool_use_id,
                                agent_id=agent_id) if event in ("tool-pre", "tool") else {})
    if event == "tool-pre":
        terse, refs, detail = fields["terse"], fields["refs"], fields["detail"]
        if call_log and tool_use_id and is_textless(tool):
            # R9: the text the ring leaves out, kept beside it, keyed by `tool_use_id`. A
            # failure raises (OSError) like the ring's own: a memory path is never masked.
            stm_mod.call_log_append(root, session, tool_use_id, call_text(tool, input))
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
                    sig[prepo] = f"!{type(e).__name__}: {e}"
            sig = sig or None
        s.inflight_begin(_tool_call_key(d), terse=terse, refs=refs, detail=detail, sig=sig,
                         call=call_extra(fields))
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
            s.record("input", prompt[:300], extra={"prompt_sha": stm_mod.prompt_sha(prompt),
                                                   **agent_origin})
            return {"recorded": True, "event": event}
        return {"recorded": False, "event": event}
    if event == "say":
        # Stop hook: my reply. refs=[] keeps it text-only (visible in the intent thread)
        # without admitting prose tokens into the focus graph.
        body = text if text is not None else _last_assistant_text(transcript_path or "")
        if body:
            s.record("say", body[:300], refs=[], extra=agent_origin or None)
            return {"recorded": True, "event": event}
        return {"recorded": False, "event": event}
    # event == "tool"
    if tool_use_id and recorded_tool_use(s, tool_use_id):
        return {"recorded": False, "replayed": True, "event": event}
    own = call_extra(fields) or None
    parked = s.inflight_end(_tool_call_key(d)) or {}
    terse, refs, detail = fields["terse"], fields["refs"], fields["detail"]
    cmd = (input or {}).get("command")
    # Git milestones (bug-318): EVERY ref-moving git call the command ran, each judged in the
    # repo it ran in; recorded as `<verb> <short-sha> <subject>` read from git, never from the
    # output. A milestone is a ref move git showed (bug-233, 2026-12-08): a repo that did not
    # resolve, or a ref state that could not be read before or after, is NO milestone (the
    # digest's `merge (ref state unreadable: RuntimeError)` lines said nothing); it is counted
    # in the pointer-error log (`milestone-unreadable`) and said on stderr, and the call's own
    # tool event is recorded below, so nothing drops silently (L221: STM capture is a memory
    # path). Only a read that shows no movement drops the event without a word.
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
    unread: "list[dict]" = []

    def _unreadable(sub: str, repo: str, step: str, error: str) -> None:
        unread.append({"verb": sub, "repo": repo, "step": step, "error": error})

    n = 0
    for repo, sub in per_repo.items():
        if repo.startswith("?"):
            _unreadable(sub, repo, "repo", f"repo unknown: {repo[1:]}")
            continue
        before = parked_sig.get(repo)
        try:
            after = _git_ref_sig(repo)
        except Exception as e:  # noqa: BLE001 -- counted and said below
            _unreadable(sub, repo, "ref-after", f"{type(e).__name__}: {e}")
            continue
        if before is None:
            _unreadable(sub, repo, "ref-before", "no PreToolUse record")
            continue
        if before.startswith("!"):
            _unreadable(sub, repo, "ref-before", before[1:])
            continue
        if after == before:
            continue
        try:
            terse = f"{sub} {_git_head_line(repo)}"
        except Exception as e:  # noqa: BLE001 -- the label is the subcommand alone
            terse = sub
            _unreadable(sub, repo, "head", f"{type(e).__name__}: {e}")
        diff_refs: list[str] = []
        if sub in ("commit", "merge", "cherry-pick", "revert"):
            try:
                diff_refs = _git_diff_summary(repo)[1]
            except Exception as e:  # noqa: BLE001
                _unreadable(sub, repo, "diff", f"{type(e).__name__}: {e}")
        s.record("git", terse[:300], refs=diff_refs, detail=detail, extra=own)
        n += 1
        # Harvest the WHY from the two channels that are already mandatory, rather than asking
        # the agent to volunteer it (a `focus note` the agent must remember to call is,
        # empirically, not called). A merge is skipped: its body is generated, not authored.
        if sub in ("commit", "cherry-pick", "revert"):
            try:
                body = _git_commit_rationale(repo)
            except Exception as e:  # noqa: BLE001
                body = ""
                _unreadable(sub, repo, "rationale", f"{type(e).__name__}: {e}")
            if body:
                head = body.splitlines()[0].strip()
                s.record("reason", f"why {sub}: {head}"[:300], refs=diff_refs, detail=body,
                         extra=own)
                n += 1
            try:
                comments, cfiles = _git_added_comments(repo)
            except Exception as e:  # noqa: BLE001
                comments, cfiles = [], []
                _unreadable(sub, repo, "comments", f"{type(e).__name__}: {e}")
            if comments:
                s.record("reason", f"comments added ({len(comments)}): {comments[0]}"[:300],
                         refs=cfiles or diff_refs, detail="\n".join(comments), extra=own)
                n += 1
    for u in unread:
        print(f"rmx focus hook: git {u['verb']} in {u['repo']}: {u['step']} unreadable "
              f"({u['error']}); no milestone recorded for it", file=sys.stderr)
        if not stm_mod.record_pointer_error("milestone-unreadable", root=root, owner=owner_pid,
                                            session=session, **u):
            stm_mod.say_unrecorded("milestone-unreadable", who="rmx focus hook")
    if n:
        return {"recorded": True, "event": event, "events": n, "refs": refs,
                "unreadable": len(unread)}
    refused = refusal_text(result)
    s.record("tool", terse, refs=refs, detail=detail,
             extra={**(own or {}), **({"refused": refused} if refused is not None else {})})
    # `refs`: the paths the builder read off the call, which the mod enqueues for an edit (24.6
    # R2, q10: one Python rule, so the TS side extracts nothing)
    return {"recorded": True, "event": event, "events": 1, "refs": refs,
            "unreadable": len(unread)}


def refusal_text(result: "dict | str | None") -> "str | None":
    """The engine's error answer of a call (`{"isError": true, "result": <text>}`, the form the
    mod's `next` returns for a call the permission check refused, re-probe row 4), as given and
    whole; None for any other result (24.6 C5)."""
    if isinstance(result, dict) and result.get("isError") is True:
        r = result.get("result")
        return r if isinstance(r, str) else json.dumps(r, default=str)
    return None


def call_text(tool: "str | None", tool_input: "dict | None") -> str:
    """The full text of a textless call (24.6 R9): an Agent or Task `prompt`, a SendMessage
    `message`, an MCP call's string arguments (their values, one per line, in input order)."""
    ti = tool_input or {}
    t = str(tool or "")
    for key in ({"Agent": ("prompt",), "Task": ("prompt",),
                 "SendMessage": ("message",)}.get(t) or ()):
        v = ti.get(key)
        if isinstance(v, str):
            return v
        if v is not None:
            return json.dumps(v, default=str)
    return "\n".join(v for v in ti.values() if isinstance(v, str))
