"""task-compaction-as-handoff (L195, queue row C1): compaction and /clear as a handoff.

Spec: `workflow/finished/plans/task-compaction-as-handoff.md` (R1-R5, R3b, AC-1/2/4/5). RED, written
before `src/`; every test fails at base `e4913e51` for the reason named in its docstring.

HOW THE HOOKS ARE DRIVEN (rule 3, through the entry point). Each test fires an EVENT the way
Claude Code does: every command of the GENERATED config (`hooks._claude_hook_block`, or the
`.claude/settings.json` that `rmx install-hooks --apply` wrote) whose matcher matches the event's
value, each run by `/bin/bash -c` with the hook envelope as JSON on stdin and cwd = the project.
The tests do NOT name the new commands: the PreCompact printer, the gate, the marker writer and
the re-injection are found by what they do when the event fires. One needle is used, on a command
that exists today: `recall-state` (the SessionStart compact|clear producer, task 25.1 R11, which
`telemetry.hook_producer` and 25.1's AC-15 tests also key on).

THE CONTRACT THESE TESTS PIN FOR GREEN (behaviour, not names):

- PreCompact (R1, R2, R4, AC-1, AC-4). Exactly one generated PreCompact command prints, and it
  is the one that saves: the session's `savestate_<slug>.md` exists before its first stdout byte,
  and the STM digest was promoted (`focus_summary_<slug>`). The session comes from the
  envelope's `session_id` (no `RMX_SESSION` is set; `stm.read_hook_envelope` is the one parser).
  Its stdout is the instruction only: at most 3 lines, <= 1,000 B, naming "one line",
  "authoritative", "do not restate", the save-state it wrote and the handoff file the
  SessionStart(compact) entry will write for this session. With `trigger: manual` and non-empty
  `custom_instructions` the R2 instruction is NOT printed (the save still happens). A failed
  save prints its cause on stderr, still exits 0 and the instruction names the last good
  save-state.
- SessionStart compact|clear (R3, AC-2). The command that runs `recall-state` writes the FULL
  `rmx recall-state --session <envelope session>` stdout, byte for byte, to a per-session file
  under `<store>/.refmatrix/handoffs/` (one path per session, overwritten by the next write),
  and prints only a pointer block (<= 1,024 B): the file's absolute path, its byte count, and
  "before any other action" + "authoritative". If the write fails the stdout says so (a line
  naming the handoff and "fail"/"could not") and carries the budgeted inline recall-state
  (`--max-bytes N` with its trailer), exit 0.
- The gate (R3b, AC-5). Once that file is written for session S, a PreToolUse event of S is
  DENIED for every tool except a `Read` of that exact path: exit 2 with the reason on stderr, or
  exit 0 with `hookSpecificOutput.permissionDecision == "deny"` (either form is Claude Code's
  deny). The reason names the path, "first" and "authoritative". A PostToolUse `Read` of the path
  lifts it; until then every UserPromptSubmit of S prints one line holding the path and
  "authoritative". A missing or unreadable file lets every call through with exactly one
  stand-down line naming the path. Other sessions are never gated.
- Telemetry (R3b). `rmx telemetry --context --format json` carries `handoff`:
  `{"pulls": [{"session", "path", "bytes", "seconds"}, ...],
    "stand_downs": [{"session", "path", ...}, ...]}`.
- The briefing (R3b, R5). `rmx install-hooks --apply` writes `.refmatrix/CLAUDE.md` (the
  generated briefing) with ONE line stating the rule: it names `.refmatrix/handoffs/` and
  "authoritative".
- Generated and installed (R5). After `rmx install-hooks --apply`, `--check` is clean and the
  INSTALLED settings gate a cleared session.

No process boundary is faked: real `rmx` children on a throwaway store under
`rmx_sandbox.short_root`, no daemon (every hook here runs daemon-less in well under a second,
measured 2026-11-23). No waits: nothing sleeps; the one blocking read has a kill deadline.
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import threading
import time
from pathlib import Path

import pytest

import rmx_sandbox
from tests import task21_1_support as h
from tests import task25_1_support as s

SESSION = "cahsess01"          # alnum and <= 12 chars: the save-state slug IS the session id
OTHER = "cahother01"
CLEAR_SESSION = "cahclear01"   # /clear starts a new session id
PRE_LINE = "recall-state · session"   # the first line of every recall-state report
LONG_N = 8                     # recall-state lists 8 recent memories; long titles push it > N
DENY_TOOLS = (
    ("Bash", {"command": "ls"}),
    ("Edit", {"file_path": "/x/a.py", "old_string": "a", "new_string": "b"}),
    ("Grep", {"pattern": "x"}),
    ("Agent", {"description": "d", "prompt": "p"}),
    ("mcp__rmx__context", {"ref": "x"}),
)


@pytest.fixture(autouse=True)
def _live_logs_untouched():
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


# ---- the fixture store --------------------------------------------------------------------------


class Fx:
    def __init__(self, base: Path):
        self.base = base
        self.home = base / "g" / ".refmatrix"
        self.proj = base / "p"
        self.root = self.proj / ".refmatrix"
        self.memdir = s.memdir_of(self.proj)
        self.transcript = base / "t.jsonl"


def _long_memory(md: Path, i: int) -> None:
    title = f"Long handoff note {i} — " + "quasar ledger reconcile flux batch " * 40
    (md / f"cah_long_{i}.md").write_text(
        f'---\ngmd: "0.1"\nid: cah_long_{i}\ntitle: "{title.strip()}"\ntags: [project]\n'
        f"metadata:\n  node_type: memory\n  type: project\n  created: 2026-11-23\n"
        f"  updated: 2026-11-23\n---\n\n# Long handoff note {i} {{#root}}\n\nbody {i}\n",
        encoding="utf-8")


@pytest.fixture
def fx():
    """A store with a prior save-state (`savestate_fx01`, the committed plan25 fixture), eight
    memories whose long titles make the full recall-state larger than the recall_state budget
    (so the full report and the budgeted one differ), and an STM ring for SESSION."""
    base = Path(rmx_sandbox.short_root("cah-"))
    f = Fx(base)
    s._init_store(f.home, partition="global")
    s._init_store(f.root)
    s.copy_memdir(f.proj, include={"savestate_fx01"})
    for i in range(LONG_N):
        _long_memory(f.memdir, i)
    s.seed_ring(f.root, session=SESSION, n=12)
    f.transcript.write_text("")
    yield f
    for p in [base, *base.rglob("*")]:          # undo any chmod a test left before removal
        try:
            if p.is_dir() and not p.is_symlink():
                os.chmod(p, 0o755)
        except OSError:
            pass
    rmx_sandbox.remove_tree(base)


def _budget() -> int:
    from refmatrix.hook_budget import CHANNEL_BUDGET_BYTES
    return int(CHANNEL_BUDGET_BYTES["recall_state"])


# ---- firing an event as Claude Code does --------------------------------------------------------


def _matches(matcher, value) -> bool:
    if matcher in (None, "", "*") or value is None:
        return True
    return re.fullmatch(matcher, value) is not None


def envelope(fx: Fx, event: str, session: str, **kw) -> dict:
    return {"session_id": session, "hook_event_name": event, "cwd": str(fx.proj),
            "transcript_path": str(fx.transcript), **kw}


def fire(fx: Fx, event: str, value, env: dict, *, hooks: "dict | None" = None
         ) -> "list[tuple[str, subprocess.CompletedProcess]]":
    """Every command `event` binds whose matcher matches `value`, in config order."""
    hooks = hooks if hooks is not None else h.hook_block(fx.root)["hooks"]
    out = []
    for e in hooks.get(event, []):
        if not _matches(e.get("matcher"), value):
            continue
        for hk in e["hooks"]:
            out.append((hk["command"], run(fx, hk["command"], env)))
    return out


def run(fx: Fx, cmd: str, env: dict) -> subprocess.CompletedProcess:
    return h.run_hook_bytes(cmd, root=fx.root, envelope=env, RMX_HOME=str(fx.home))


def stdout_of(results) -> str:
    return "".join(r.stdout.decode("utf-8", "replace") for _c, r in results)


def said_of(results) -> str:
    return "".join(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
                   for _c, r in results)


def denials(results) -> "list[str]":
    """The deny reasons of a PreToolUse fan-out: exit 2 (reason on stderr) or exit 0 with a
    JSON `permissionDecision: deny` (or the older `decision: block`)."""
    out = []
    for _c, r in results:
        if r.returncode == 2:
            out.append(r.stderr.decode("utf-8", "replace"))
            continue
        if r.returncode != 0:
            continue
        try:
            j = json.loads(r.stdout.decode("utf-8", "replace") or "null")
        except ValueError:
            continue
        if not isinstance(j, dict):
            continue
        hso = j.get("hookSpecificOutput") or {}
        if hso.get("permissionDecision") == "deny":
            out.append(str(hso.get("permissionDecisionReason") or ""))
        elif j.get("decision") == "block":
            out.append(str(j.get("reason") or ""))
    return out


def pre_tool(fx: Fx, session: str, tool: str, tool_input: dict, *, hooks=None, **extra):
    """`extra` adds envelope fields: `agent_id` / `agent_type` make it a subagent's or a
    teammate's call (Claude Code's common hook input carries the PARENT's `session_id` plus
    `agent_id: g?.agentId, agent_type`, bsd-cah r1 #b-1)."""
    return fire(fx, "PreToolUse", tool,
                envelope(fx, "PreToolUse", session, tool_name=tool, tool_input=tool_input,
                         **extra),
                hooks=hooks)


def read_envelope(fx: Fx, session: str, path: Path, **extra) -> dict:
    content = path.read_text(encoding="utf-8") if path.exists() else ""
    return envelope(
        fx, "PostToolUse", session, tool_name="Read", tool_input={"file_path": str(path)},
        tool_response={"type": "text", "file": {
            "filePath": str(path), "content": content, "numLines": content.count("\n"),
            "startLine": 1, "totalLines": content.count("\n")}}, **extra)


def post_read(fx: Fx, session: str, path: Path, **extra) -> None:
    res = fire(fx, "PostToolUse", "Read", read_envelope(fx, session, path, **extra))
    for cmd, r in res:
        assert r.returncode == 0, (s.after_env(cmd)[:80], r.stderr.decode()[-600:])


def prompt(fx: Fx, session: str, text: str = "next step please") -> str:
    return stdout_of(fire(fx, "UserPromptSubmit", None,
                          envelope(fx, "UserPromptSubmit", session, prompt=text)))


def precompact(fx: Fx, session: str, *, trigger: str = "auto", custom: str = ""):
    return fire(fx, "PreCompact", trigger, envelope(
        fx, "PreCompact", session, trigger=trigger, custom_instructions=custom))


def session_start(fx: Fx, source: str, session: str):
    return fire(fx, "SessionStart", source, envelope(fx, "SessionStart", session, source=source))


# ---- reading what the hooks said ----------------------------------------------------------------


def _handoffs_dirs(fx: Fx) -> "list[str]":
    return sorted({str(fx.root / "handoffs"), str(fx.root.resolve() / "handoffs")})


def handoff_path(fx: Fx, text: str) -> "Path | None":
    """The first absolute path under `<store>/handoffs/` that `text` names."""
    for m in re.finditer(r"/[^\s`'\"()<>]+", text):
        p = m.group(0).rstrip(".,:;")
        if any(p.startswith(d + "/") for d in _handoffs_dirs(fx)):
            return Path(p)
    return None


def pointer_lines(fx: Fx, text: str, path: Path) -> "list[str]":
    """Lines that carry the one-line pointer: the path AND "authoritative". A line naming the
    path alone (an STM composite listing the file it read) is not the pointer."""
    spellings = {str(path), str(path.resolve()) if path.exists() else str(path)}
    return [ln for ln in text.splitlines()
            if any(sp in ln for sp in spellings) and "authoritative" in ln.lower()]


def savestates_of(fx: Fx, session: str) -> "list[Path]":
    return sorted(fx.memdir.rglob(f"savestate_{session}.md")) if fx.memdir.exists() else []


def recall_state_full(fx: Fx, session: str) -> bytes:
    r = h.run_rmx(["recall-state", "--session", session], root=fx.root, RMX_HOME=str(fx.home))
    assert r.returncode == 0, r.stderr[-800:]
    return r.stdout.encode("utf-8")


def handoff_cmd(fx: Fx, source: str) -> str:
    hits = [c for _e, m, c in h.hook_entries(fx.root, "SessionStart")
            if "recall-state" in c and _matches(m, source)]
    assert len(hits) == 1, f"expected one SessionStart({source}) recall-state command: {hits}"
    return hits[0]


def written_handoff(fx: Fx, source: str, session: str) -> "tuple[Path, str]":
    """Fire SessionStart(source) for `session`; the handoff file it points at, and the text of
    the pointer command's stdout. Fails (the RED line) when no pointer names a file."""
    res = session_start(fx, source, session)
    out = stdout_of(res)
    p = handoff_path(fx, out)
    assert p is not None, (
        f"R3: SessionStart({source}) named no file under {_handoffs_dirs(fx)[0]}/; it printed "
        f"{len(out.encode())} B starting {out[:300]!r}")
    return p, out


def telemetry_handoff(fx: Fx) -> dict:
    r = h.run_rmx(["telemetry", "--context", "--format", "json"], root=fx.root,
                  RMX_HOME=str(fx.home))
    assert r.returncode == 0, r.stderr[-600:]
    data = json.loads(r.stdout)
    assert "handoff" in data, f"R3b telemetry: no `handoff` view in telemetry --context: {sorted(data)}"
    return data["handoff"]


def _make_tree_read_only(top: Path) -> None:
    for p in sorted(top.rglob("*"), reverse=True):
        os.chmod(p, 0o555 if p.is_dir() else 0o444)
    os.chmod(top, 0o555)


def _restore_tree(top: Path) -> None:
    os.chmod(top, 0o755)
    for p in top.rglob("*"):
        os.chmod(p, 0o755 if p.is_dir() else 0o644)


# ---- R1 / R2 / AC-1: PreCompact saves first, then prints the one instruction --------------------


def _printing(results) -> "list[tuple[str, subprocess.CompletedProcess]]":
    return [(c, r) for c, r in results if r.stdout.strip()]


def test_precompact_prints_only_the_one_line_instruction(fx):
    """R2 / AC-1: of every generated PreCompact command (auto trigger), exactly ONE prints, and
    what it prints is the instruction and nothing else: <= 3 lines, <= 1,000 B (under the
    10,000-unit hook cap), no recall pack, no STM digest, no save-state progress lines; it says
    "one line", "authoritative" and "do not restate", and names the save-state it wrote and the
    handoff file (R3: "names the same first action"). Mutation: a second stdout writer fails.
    HEAD: two commands print (the `memory recall --recent` pack and save-state's progress) and
    neither is an instruction."""
    res = precompact(fx, SESSION)
    printing = _printing(res)
    assert len(printing) == 1, (
        "R2: exactly one generated PreCompact command may print (its stdout becomes summary "
        "instructions); printing: "
        + repr([(s.after_env(c)[:70], r.stdout[:120]) for c, r in printing]))
    out = printing[0][1].stdout.decode("utf-8")
    assert len(out) < 10_000 and len(out.encode()) <= 1000, len(out.encode())
    assert len(out.strip().splitlines()) <= 3, out
    low = out.lower()
    for phrase in ("one line", "authoritative", "do not restate"):
        assert phrase in low, (phrase, out)
    for marker in ("# rmx recall", "session summary", "promoted", "memory bridge", "lint"):
        assert marker not in low, (marker, out)
    assert f"savestate_{SESSION}" in out, f"R1: the instruction names no handoff: {out!r}"
    assert "handoffs/" in out, f"R3: the instruction does not name the handoff file: {out!r}"


def test_precompact_saves_state_and_promotes_before_its_first_byte(fx):
    """R1 / AC-1: the printing PreCompact command, run ALONE (Claude Code runs an event's
    commands in parallel, so a sibling cannot be what saved), has written
    `savestate_<session>.md` by the time its first stdout byte is readable, and promoted the
    STM digest (`focus_summary_<session>`), with the session taken from the envelope. HEAD: no
    PreCompact command both saves and prints (the save-state entry prints progress and cannot
    resolve the envelope's session: SessionUnresolved)."""
    printing = _printing(precompact(fx, OTHER))
    assert len(printing) == 1, [s.after_env(c)[:70] for c, _r in printing]
    cmd = printing[0][0]
    assert not savestates_of(fx, SESSION)
    env = h.rmx_env(fx.root, RMX_HOME=str(fx.home))
    errf = open(fx.base / "pc.stderr", "wb")
    proc = subprocess.Popen(["/bin/bash", "-c", cmd], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=errf, env=env, cwd=str(fx.proj))
    killer = threading.Timer(120, proc.kill)          # deadline on the blocking read
    killer.start()
    try:
        proc.stdin.write(json.dumps(envelope(fx, "PreCompact", SESSION, trigger="auto",
                                             custom_instructions="")).encode())
        proc.stdin.close()
        first = proc.stdout.read(1)
        saved_at_first_byte = bool(savestates_of(fx, SESSION))
        rest = proc.stdout.read()
        proc.wait(timeout=120)
    finally:
        killer.cancel()
        errf.close()
    err = (fx.base / "pc.stderr").read_text(errors="replace")
    assert first, f"the printing command printed nothing for {SESSION}; stderr: {err[-800:]}"
    assert saved_at_first_byte, (
        f"R1: no savestate_{SESSION}.md existed when the instruction's first byte was printed "
        f"(stdout {(first + rest)[:200]!r}; stderr {err[-600:]!r})")
    g = h.run_rmx(["memory", "get", f"focus_summary_{SESSION}"], root=fx.root,
                  RMX_HOME=str(fx.home))
    assert g.returncode == 0 and f"focus_summary_{SESSION}" in g.stdout, (
        f"R1: PreCompact's save-state did not promote the STM digest: {g.stderr[-400:]}")


def test_precompact_save_failure_says_why_and_names_the_last_good_handoff(fx):
    """R1 / AC-4: a save-state that cannot write (the memory dir read-only) prints its cause on
    stderr, still exits 0 with the instruction on stdout, and the instruction names the LAST
    GOOD save-state (OTHER's, written by the first PreCompact), never the one that failed.
    HEAD: no PreCompact command prints an instruction at all."""
    ok = precompact(fx, OTHER)
    assert savestates_of(fx, OTHER), (
        "R1: the first PreCompact saved no state for the envelope's session: "
        + repr([(s.after_env(c)[:50], r.stderr[-200:]) for c, r in ok]))
    _make_tree_read_only(fx.memdir)
    try:
        res = precompact(fx, SESSION)
    finally:
        _restore_tree(fx.memdir)
    assert not savestates_of(fx, SESSION)
    printing = _printing(res)
    assert len(printing) == 1, ("AC-4: the instruction must still print when save-state fails",
                                [(s.after_env(c)[:60], r.returncode, r.stderr[-300:])
                                 for c, r in res])
    _cmd, r = printing[0]
    out = r.stdout.decode("utf-8")
    assert r.returncode == 0, f"stdout is only summary instructions on exit 0: rc {r.returncode}"
    assert f"savestate_{OTHER}" in out and f"savestate_{SESSION}" not in out, out
    assert "authoritative" in out.lower(), out
    err = r.stderr.decode("utf-8", "replace")
    assert err.strip() and "Traceback" not in err, err[-800:]
    assert re.search(r"(?i)save-state|could not|permission|error", err), err[-800:]


# ---- R4: a manual /compact keeps the user's instructions ----------------------------------------


@pytest.mark.parametrize("trigger,custom,want_instruction", [
    ("auto", "", True),
    ("manual", "", True),
    ("manual", "keep the parser bug details and the failing test names", False),
])
def test_manual_compact_with_text_keeps_the_users_instructions(fx, trigger, custom,
                                                                  want_instruction):
    """R4: the R2 instruction applies to `auto`, and to a manual /compact with no text; a
    manual /compact WITH text gets no competing instruction. The save happens on every
    trigger. HEAD: no trigger prints the instruction, and no save lands for the envelope's
    session."""
    res = precompact(fx, SESSION, trigger=trigger, custom=custom)
    out = stdout_of(res).lower()
    has = all(p in out for p in ("one line", "authoritative", "do not restate"))
    assert has == want_instruction, (trigger, custom, out[:400])
    if not want_instruction:
        assert "one line" not in out and "do not restate" not in out, out[:400]
    assert savestates_of(fx, SESSION), f"R1: {trigger} PreCompact saved no state"


# ---- R3 / AC-2: SessionStart compact|clear writes the full handoff and points at it --------------


@pytest.mark.parametrize("source,session", [("compact", SESSION), ("clear", CLEAR_SESSION)])
def test_session_start_writes_the_full_recall_state_to_a_per_session_file(fx, source, session):
    """R3 / AC-2: the compact|clear recall-state command writes the FULL `rmx recall-state`
    stdout (byte-identical, larger than the recall_state budget, so never the fitted text) to a
    file under `<store>/handoffs/`, and prints a pointer block <= 1,024 B naming the file, its
    byte count, "before any other action" and "authoritative". HEAD: it prints the fitted
    report inline and writes no file."""
    cmd = handoff_cmd(fx, source)
    r = run(fx, cmd, envelope(fx, "SessionStart", session, source=source))
    assert r.returncode == 0, r.stderr.decode()[-800:]
    out = r.stdout.decode("utf-8")
    p = handoff_path(fx, out)
    assert p is not None, (f"R3: no handoff file named; the {source} entry printed "
                           f"{len(r.stdout)} B starting {out[:200]!r}")
    assert p.is_file(), p
    body = p.read_bytes()
    full = recall_state_full(fx, session)
    assert len(full) > _budget(), f"fixture: the full recall-state is only {len(full)} B"
    assert body == full, (f"AC-2: the handoff file ({len(body)} B) is not the full "
                          f"`rmx recall-state` stdout ({len(full)} B)")
    assert b"savestate_fx01" in body
    assert len(r.stdout) <= 1024, f"R3: the pointer block is {len(r.stdout)} B"
    n = len(body)
    assert str(n) in out or f"{n:,}" in out, f"R3: the pointer does not give {n} B: {out!r}"
    low = out.lower()
    assert "before any other action" in low and "authoritative" in low, out
    assert PRE_LINE not in out, "R3: the pointer carries the report inline"


@pytest.mark.parametrize("source,session", [("compact", SESSION), ("clear", CLEAR_SESSION)])
def test_session_start_injects_the_pointer_never_the_inline_handoff(fx, source, session):
    """R3 / AC-2 mutations "inline handoff on compact" and "`clear` left inline": everything the
    SessionStart(source) event prints carries the pointer and NOT the recall-state report or
    the save-state body. HEAD: the report is printed inline on both triggers."""
    p, out = written_handoff(fx, source, session)
    assert PRE_LINE not in out, f"R3: {source} still injects recall-state inline"
    assert "SAVESTATE-fx01" not in out, f"R3: {source} injects the save-state body"
    assert p.is_file()


def test_precompact_names_the_file_session_start_compact_writes(fx):
    """R3: "The PreCompact summary instruction (R2) names the same first action": the handoff
    path in the PreCompact instruction is the path SessionStart(compact) then writes for the
    same session. HEAD: PreCompact names no handoff file."""
    pre = stdout_of(precompact(fx, SESSION))
    named = handoff_path(fx, pre)
    assert named is not None, f"R3: the PreCompact instruction names no handoff file: {pre!r}"
    p, _out = written_handoff(fx, "compact", SESSION)
    assert p == named, (named, p)


def test_one_handoff_file_per_session_the_newest_kept(fx):
    """R3: one file per session, the newest kept: a second compact of the same session writes
    the same path with the new report; another session gets its own path. HEAD: no file."""
    p1, _ = written_handoff(fx, "compact", SESSION)
    _long_memory(fx.memdir, 99)                 # the report changes between the two writes
    p2, _ = written_handoff(fx, "compact", SESSION)
    assert p1 == p2, (p1, p2)
    assert p2.read_bytes() == recall_state_full(fx, SESSION)
    assert b"cah_long_99" in p2.read_bytes()
    q, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    assert q != p1 and q.is_file() and p1.is_file(), (q, p1)


def test_handoff_write_failure_says_so_and_falls_back_inline(fx):
    """R3: when the file cannot be written (`<store>/handoffs` is a regular file here), the
    injected block says so and carries 25.1's budgeted inline recall-state (its trailer, since
    the full report is over budget), exit 0; and with no file there is nothing to gate (R3b).
    HEAD: the inline report prints, but nothing says a handoff write failed."""
    (fx.root / "handoffs").write_text("not a directory\n")
    cmd = handoff_cmd(fx, "compact")
    r = run(fx, cmd, envelope(fx, "SessionStart", SESSION, source="compact"))
    assert r.returncode == 0, r.stderr.decode()[-800:]
    out = r.stdout.decode("utf-8")
    said = [ln for ln in out.splitlines()
            if "handoff" in ln.lower() and re.search(r"(?i)fail|could not", ln)]
    assert said, f"R3: the fallback block does not say the handoff write failed: {out[:400]!r}"
    assert PRE_LINE in out, "R3: no inline recall-state fallback"
    assert "full: rmx recall-state" in out, "R3: the fallback is not the budgeted (fitted) form"
    assert len(r.stdout) <= _budget() + 512, len(r.stdout)
    assert not denials(pre_tool(fx, SESSION, "Bash", {"command": "ls"})), (
        "R3b: the gate held although no handoff file was written")


# ---- R3b / AC-5: the gate, the marker and the re-injection ---------------------------------------


@pytest.mark.parametrize("source,session", [("compact", SESSION), ("clear", CLEAR_SESSION)])
def test_gate_denies_every_tool_but_a_read_of_the_handoff(fx, source, session):
    """AC-5 (mutation: the gate removed): after SessionStart(source) wrote the handoff, every
    non-Read tool call of that session is DENIED with "read <path> first: it is the
    authoritative state"; a Read of another file is denied too; a Read of the handoff is
    allowed. HEAD: nothing is denied."""
    p, _ = written_handoff(fx, source, session)
    for tool, ti in DENY_TOOLS + (("Read", {"file_path": str(fx.proj / "other.md")}),):
        reasons = denials(pre_tool(fx, session, tool, ti))
        assert reasons, f"AC-5: {tool} was allowed before {p} was read"
        why = " ".join(reasons)
        assert str(p) in why and "first" in why.lower() and "authoritative" in why.lower(), why
    assert not denials(pre_tool(fx, session, "Read", {"file_path": str(p)})), (
        "AC-5: the Read of the handoff itself was denied")


def test_reading_the_handoff_lifts_the_gate_and_stops_the_reinjection(fx):
    """AC-5 / R3b: until the handoff is read, every prompt of the session re-injects the
    one-line pointer, and the gate holds; a PostToolUse Read of ANOTHER file changes nothing; a
    PostToolUse Read of the handoff writes the marker: the same Bash call is then allowed and
    the next prompt carries no pointer. HEAD: no pointer is injected and nothing is gated."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    for _turn in range(2):
        lines = pointer_lines(fx, prompt(fx, CLEAR_SESSION), p)
        assert len(lines) == 1, f"R3b: the prompt did not re-inject the one-line pointer: {lines}"
    other = fx.proj / "notes.md"
    other.write_text("unrelated\n")
    post_read(fx, CLEAR_SESSION, other)
    assert denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})), (
        "R3b: reading another file lifted the gate")
    post_read(fx, CLEAR_SESSION, p)
    assert not denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})), (
        "AC-5: the gate still holds after the handoff was read")
    assert not pointer_lines(fx, prompt(fx, CLEAR_SESSION), p), (
        "R3b: the pointer is still re-injected after the read")


@pytest.mark.parametrize("how", ["missing", "unreadable"])
def test_gate_stands_down_on_a_missing_or_unreadable_handoff(fx, how):
    """AC-5 (mutation: the gate holds on a missing file): the handoff gone or unreadable lets
    every call through with exactly ONE stand-down line naming the path, and the stand-down is
    recorded in telemetry. HEAD: no handoff file is ever written, so the fixture step fails."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    if how == "missing":
        p.unlink()
    else:
        os.chmod(p, 0)
    try:
        first = pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})
        assert not denials(first), f"AC-5: the gate trapped the session on a {how} handoff"
        lines = [ln for ln in said_of(first).splitlines() if str(p) in ln]
        assert len(lines) == 1, f"AC-5: want one stand-down line naming {p}; got {lines}"
        for tool, ti in DENY_TOOLS:
            assert not denials(pre_tool(fx, CLEAR_SESSION, tool, ti)), tool
    finally:
        if p.exists():
            os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    downs = telemetry_handoff(fx).get("stand_downs") or []
    assert any(d.get("session") == CLEAR_SESSION and d.get("path") == str(p) for d in downs), (
        f"R3b: the stand-down was not recorded: {downs}")


def test_gate_is_scoped_to_the_session_that_was_handed_off(fx):
    """R3b: the gate never traps another session: after a clear handed off CLEAR_SESSION, a
    call of OTHER (no handoff) and of a freshly started session is allowed, and their prompts
    carry no pointer, while CLEAR_SESSION stays gated. HEAD: CLEAR_SESSION is not gated."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    session_start(fx, "startup", OTHER)
    assert not denials(pre_tool(fx, OTHER, "Bash", {"command": "ls"}))
    assert not pointer_lines(fx, prompt(fx, OTHER), p)
    assert denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})), (
        "AC-5: the handed-off session is not gated")


def test_each_pull_is_recorded_with_path_bytes_and_seconds(fx):
    """R3b: "telemetry records each pull (path, bytes, seconds from session start to the read)":
    after the clear and the Read, `rmx telemetry --context --format json` lists the pull.
    HEAD: telemetry has no `handoff` view."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    post_read(fx, CLEAR_SESSION, p)
    pulls = telemetry_handoff(fx).get("pulls") or []
    mine = [x for x in pulls if x.get("session") == CLEAR_SESSION]
    assert len(mine) == 1, pulls
    row = mine[0]
    assert row.get("path") == str(p) and row.get("bytes") == p.stat().st_size, row
    assert isinstance(row.get("seconds"), (int, float)) and row["seconds"] >= 0, row


# ---- R3b CLAUDE.md line, R5 generated + installed -----------------------------------------------


def _install(fx: Fx, *extra: str) -> subprocess.CompletedProcess:
    (fx.proj / ".git").mkdir(exist_ok=True)
    return subprocess.run([h.rmx_bin(), "install-hooks", "--no-git", *extra],
                          cwd=str(fx.proj), env=h.rmx_env(fx.root, RMX_HOME=str(fx.home)),
                          capture_output=True, text=True, timeout=300)


def test_generated_briefing_states_the_read_the_handoff_rule(fx):
    """R3b: "one CLAUDE.md line states the rule" (CLAUDE.md is re-read after compaction and
    /clear). The generated briefing `rmx install-hooks --apply` writes (`.refmatrix/CLAUDE.md`)
    holds exactly one line naming `.refmatrix/handoffs/` and "authoritative". HEAD: no line."""
    a = _install(fx, "--apply", "--force")
    assert a.returncode == 0, a.stderr[-800:]
    text = (fx.root / "CLAUDE.md").read_text(encoding="utf-8")
    rule = [ln for ln in text.splitlines()
            if ".refmatrix/handoffs/" in ln and "authoritative" in ln.lower()]
    assert len(rule) == 1, f"R3b: want one briefing line stating the rule; got {rule}"


def test_installed_hooks_gate_a_cleared_session_and_check_is_clean(fx):
    """R5: emitted by `hooks.py` and installed by `rmx install-hooks --apply`; `--check` is then
    clean, and the INSTALLED `.claude/settings.json` (search hooks included) hands off a clear
    and gates the session's first Bash call. HEAD: the installed config gates nothing."""
    a = _install(fx, "--apply")
    assert a.returncode == 0, a.stderr[-800:]
    c = _install(fx, "--check")
    assert c.returncode == 0, (c.stdout[-800:], c.stderr[-800:])
    hooks = json.loads((fx.proj / ".claude" / "settings.json").read_text())["hooks"]
    res = fire(fx, "SessionStart", "clear",
               envelope(fx, "SessionStart", CLEAR_SESSION, source="clear"), hooks=hooks)
    p = handoff_path(fx, stdout_of(res))
    assert p is not None and p.is_file(), "R5: the installed clear entry wrote no handoff"
    assert denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"}, hooks=hooks)), (
        "R5: the installed PreToolUse hooks do not gate the cleared session")


# ---- R6 / AC-6: the active /goal rides the handoff ----------------------------------------------
#
# The transcript shape (probed 2026-11-23, read-only, on the two real transcripts that hold a
# `/goal`; recorded as shape + hashes only, no text): the command is a JSONL record with
# `"type": "user"`, `message.role == "user"` and `message.content` a STRING that is exactly
#   <command-name>/goal</command-name>\n<command-message>goal</command-message>\n
#   <command-args>TEXT</command-args>
# (both observed instances: args 46 chars, sha256[:12] 96ab8d893a6c), with an ISO `timestamp`;
# the next record is a `type: user` string `<local-command-stdout>…` and then an `isMeta` user
# record. The same command text recurs later inside `api-request-blob` records (list content), and
# subagent transcripts quote the tags inside tool results (list content): neither is a command.
# Every fixture transcript below is synthetic.

GOAL_X = "draft the C1 spec review"
GOAL_Y = 'ship C1 — the "pulled" handoff, verify set green;  then T0.7 (twice-spaced)'
GOAL_DECOY = "a quoted goal inside a tool result, never a command"
T_X = "2026-11-23T09:01:02.345Z"
T_Y = "2026-11-23T10:15:30.123Z"
T_Y_SECONDS = "2026-11-23T10:15:30"


def _goal_cmd(args: str) -> str:
    return (f"<command-name>/goal</command-name>\n<command-message>goal</command-message>\n"
            f"<command-args>{args}</command-args>")


def _rec(kind: str, ts: str, content, **extra) -> dict:
    role = "assistant" if kind == "assistant" else "user"
    return {"type": kind, "timestamp": ts, "sessionId": SESSION, "isSidechain": False,
            "uuid": f"u-{ts}-{kind}", "parentUuid": None, "userType": "external",
            "message": {"role": role, "content": content}, **extra}


def goal_transcript(fx: Fx, records: "list[dict]", name: str = "goal.jsonl") -> Path:
    p = fx.base / name
    p.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return p


def x_then_y(extra_after: "list[dict] | None" = None) -> "list[dict]":
    """`/goal X`, work, `/goal Y`, then a tool result QUOTING a goal command (not a command)."""
    return [
        _rec("user", T_X, _goal_cmd(GOAL_X)),
        _rec("user", "2026-11-23T09:01:02.400Z",
             "<local-command-stdout>Goal set</local-command-stdout>"),
        _rec("assistant", "2026-11-23T09:05:00.000Z", [{"type": "text", "text": "working"}]),
        _rec("user", T_Y, _goal_cmd(GOAL_Y)),
        _rec("user", "2026-11-23T10:15:30.200Z",
             "<local-command-stdout>Goal set</local-command-stdout>"),
        _rec("user", "2026-11-23T10:20:00.000Z", [{
            "type": "tool_result", "tool_use_id": "t1",
            "content": "quoted: " + _goal_cmd(GOAL_DECOY)}]),
        *(extra_after or []),
    ]


def precompact_with(fx: Fx, session: str, transcript: Path):
    env = envelope(fx, "PreCompact", session, trigger="auto", custom_instructions="")
    env["transcript_path"] = str(transcript)
    return fire(fx, "PreCompact", "auto", env)


def start_with(fx: Fx, source: str, session: str, transcript: Path) -> "tuple[Path, str]":
    """The recall-state SessionStart command alone, with `transcript_path` set: (file, stdout)."""
    env = envelope(fx, "SessionStart", session, source=source)
    env["transcript_path"] = str(transcript)
    r = run(fx, handoff_cmd(fx, source), env)
    assert r.returncode == 0, r.stderr.decode()[-800:]
    out = r.stdout.decode("utf-8")
    p = handoff_path(fx, out)
    assert p is not None, f"R3: the {source} entry named no handoff file: {out[:300]!r}"
    return p, out


def active_goal_block(fx: Fx, session: str) -> str:
    """The `{#active-goal}` block of `savestate_<session>.md`: from the anchor's line to the next
    heading. Fails (the RED line) when the save-state or the block is missing."""
    saves = savestates_of(fx, session)
    assert saves, f"R1/R6: PreCompact wrote no savestate_{session}.md"
    text = saves[0].read_text(encoding="utf-8")
    i = text.find("{#active-goal}")
    assert i >= 0, f"R6: savestate_{session}.md has no {{#active-goal}} block"
    start = text.rfind("\n", 0, i) + 1
    nxt = re.search(r"^#{1,6} ", text[i:], re.M)
    end = i + nxt.start() if nxt else len(text)
    return text[start:end]


def goal_lines(text: str) -> "list[str]":
    return [ln for ln in text.splitlines() if "active goal: /goal" in ln]


def test_newest_goal_rides_the_save_state_the_handoff_file_and_the_pointer(fx):
    """AC-6 (mutations: the first goal taken, not the newest; the pointer line dropped): with
    `/goal X` then `/goal Y` (and a tool result quoting a third goal after them), PreCompact's
    save-state holds Y verbatim in its `{#active-goal}` block with Y's set time; the compact
    handoff file (= `rmx recall-state`) carries Y; the pointer block has exactly one line
    `active goal: /goal <Y verbatim>` and says to re-issue it when a bare `/goal` shows none.
    X and the quoted goal appear nowhere. HEAD: no save-state from the PreCompact envelope."""
    tr = goal_transcript(fx, x_then_y())
    pre = precompact_with(fx, SESSION, tr)
    block = active_goal_block(fx, SESSION)
    assert GOAL_Y in block, f"R6: the block does not hold the newest goal verbatim: {block!r}"
    assert T_Y_SECONDS in block, f"R6: the block does not carry the goal's set time: {block!r}"
    assert GOAL_X not in block and GOAL_DECOY not in block, block
    assert GOAL_Y not in stdout_of(pre), "R2: the goal must not ride the PreCompact instruction"
    p, out = start_with(fx, "compact", SESSION, tr)
    body = p.read_text(encoding="utf-8")
    assert GOAL_Y in body and GOAL_X not in body, "R6: the handoff file lacks the newest goal"
    rs = recall_state_full(fx, SESSION).decode("utf-8")
    assert GOAL_Y in rs, "R6: `rmx recall-state` does not carry the {#active-goal} block"
    lines = goal_lines(out)
    assert len(lines) == 1, f"R6: want one `active goal:` line in the pointer: {out!r}"
    tail = lines[0].split("active goal: /goal ", 1)[1]
    assert tail.startswith(GOAL_Y), f"R6: the pointer line is not verbatim: {lines[0]!r}"
    assert GOAL_X not in out and GOAL_DECOY not in out, out
    assert re.search(r"(?i)re-?issue", out) and "/goal" in out, (
        f"R6: the pointer does not say to re-issue the goal when none is active: {out!r}")


def test_clear_takes_the_goal_from_the_newest_save_state_with_its_time(fx):
    """AC-6 on `clear`: the new session's transcript is not the one that set the goal (here an
    empty file), so the pointer line comes from the newest save-state's `{#active-goal}` block,
    labelled with its time. HEAD: no save-state from the envelope, no goal line."""
    precompact_with(fx, SESSION, goal_transcript(fx, x_then_y()))
    assert GOAL_Y in active_goal_block(fx, SESSION)
    fresh = goal_transcript(fx, [], name="fresh.jsonl")
    _p, out = start_with(fx, "clear", CLEAR_SESSION, fresh)
    lines = goal_lines(out)
    assert len(lines) == 1, f"R6: no `active goal:` line on clear: {out!r}"
    assert lines[0].split("active goal: /goal ", 1)[1].startswith(GOAL_Y), lines[0]
    assert T_Y_SECONDS in out, f"R6: the clear pointer does not label the goal with its time: {out!r}"


@pytest.mark.parametrize("how", ["garbage", "missing"])
def test_unreadable_transcript_says_so_in_one_line_and_guesses_no_goal(fx, how):
    """AC-6: a transcript that cannot be parsed (not JSON) or read (missing) is SAID in one line
    of the save-state's `{#active-goal}` block naming the transcript, never a guessed or empty
    goal; the save and the R2 instruction still happen, and the pointer has no goal line.
    bug-318 part 3: the `## Agents in flight` section of the save-state and of the handoff file
    says so in one line too, never "none". HEAD: no agents section."""
    tr = fx.base / "broken.jsonl"
    if how == "garbage":
        tr.write_bytes(b"\x00\xff not json {\n" + _goal_cmd(GOAL_Y).encode() + b"\n")
    pre = precompact_with(fx, SESSION, tr)
    block = active_goal_block(fx, SESSION)
    assert "authoritative" in stdout_of(pre).lower(), "R2: the instruction did not print"
    said = [ln for ln in block.splitlines()
            if "transcript" in ln.lower() and re.search(r"(?i)could not|cannot|unreadable|"
                                                         r"not (be )?(read|pars)|missing", ln)]
    assert len(said) == 1, f"R6: want one line saying the transcript was unreadable: {block!r}"
    assert GOAL_Y not in block and not goal_lines(block), block
    # bug-318 part 3: the agents section says the same, loudly, in one line, file included.
    saved = savestates_of(fx, SESSION)[0].read_text(encoding="utf-8")
    for text in (saved, start_with(fx, "compact", SESSION, tr)[0].read_text(encoding="utf-8")):
        sec = agents_section(text)
        loud = [ln for ln in sec.splitlines() if "transcript" in ln.lower()
                and re.search(r"(?i)could not|cannot|not (be )?(read|pars)", ln)]
        assert len(loud) == 1, f"want one line saying the agents are unknown: {sec!r}"
    _p, out = start_with(fx, "compact", SESSION, tr)
    assert not goal_lines(out), f"R6: a goal line from an unreadable transcript: {out!r}"


# The clearing form comes from Claude Code's docs (https://code.claude.com/docs/en/goal.md, read
# 2026-11-23): "`/goal clear`" with "`stop`, `off`, `reset`, `none`, and `cancel` ... accepted as
# aliases for `clear`", printing "Goal cleared:" (a bare `/goal` only SHOWS the state). No real
# transcript holds a clear (probe 2026-11-23), so its record is the observed slash-command record
# above with that argument; the lead has this flagged.
CLEAR_ALIASES = ("clear", "stop", "off", "reset", "none", "cancel")


@pytest.mark.parametrize("arg", CLEAR_ALIASES)
def test_a_cleared_goal_gives_no_line(fx, arg):
    """AC-6 (mutation: the clear ignored): `/goal X`, `/goal Y`, then `/goal <clear alias>` leaves
    no active goal: the save-state block names neither goal and the compact pointer has no
    `active goal:` line, never an empty or guessed one. A bare `/goal` (show) after the clear
    changes nothing. HEAD: no save-state from the envelope."""
    after = [_rec("user", "2026-11-23T11:00:00.000Z", _goal_cmd(arg)),
             _rec("user", "2026-11-23T11:00:00.100Z",
                  f"<local-command-stdout>Goal cleared: {GOAL_Y}</local-command-stdout>"),
             _rec("user", "2026-11-23T11:05:00.000Z", _goal_cmd(""))]
    tr = goal_transcript(fx, x_then_y(after))
    precompact_with(fx, SESSION, tr)
    block = active_goal_block(fx, SESSION)
    assert not goal_lines(block), block
    stated = block.replace(f"Goal cleared: {GOAL_Y}", "")
    assert GOAL_Y not in stated and GOAL_X not in stated, (
        f"R6: a cleared goal is still recorded as active: {block!r}")
    _p, out = start_with(fx, "compact", SESSION, tr)
    assert not goal_lines(out), f"R6: an `active goal:` line after `/goal {arg}`: {out!r}"


@pytest.mark.parametrize("case", ["never-set", "set-after-clear"])
def test_no_goal_gives_no_line_and_a_goal_set_after_a_clear_wins(fx, case):
    """AC-6: a transcript with no `/goal` gives no line; `/goal X`, `/goal clear`, `/goal Y`
    gives Y (the clear only ends the goals before it). HEAD: no save-state from the envelope."""
    if case == "never-set":
        recs = [_rec("user", T_X, "plain prompt, no command"),
                _rec("assistant", T_Y, [{"type": "text", "text": "ok"}])]
    else:
        recs = [_rec("user", T_X, _goal_cmd(GOAL_X)),
                _rec("user", "2026-11-23T09:30:00.000Z", _goal_cmd("clear")),
                _rec("user", T_Y, _goal_cmd(GOAL_Y))]
    tr = goal_transcript(fx, recs)
    precompact_with(fx, SESSION, tr)
    block = active_goal_block(fx, SESSION)
    _p, out = start_with(fx, "compact", SESSION, tr)
    if case == "never-set":
        assert not goal_lines(out) and not goal_lines(block), (block, out)
    else:
        lines = goal_lines(out)
        assert len(lines) == 1 and lines[0].split("active goal: /goal ", 1)[1].startswith(
            GOAL_Y), (lines, out)
        assert GOAL_Y in block and GOAL_X not in block, block


# ---- L202 fold: bsd-cah r1 findings on cbbe9e3f ---------------------------------------------------
#
# Report: workflow/bullshit/2026-11-24-0400-cah-r1-cbbe9e3f.md. Envelopes are real-shaped: a
# subagent's or a teammate's hook input is the LEAD's `session_id` plus `agent_id` and
# `agent_type` (Claude Code 2.1.331's hook-input builder, `agent_id:g?.agentId,agent_type:h`;
# its PreCompact input carries `agentId` too; bsd-cah p5).

TEAMMATE = {"agent_id": "a123", "agent_type": "ch-bsd"}
SUBAGENT = {"agent_id": "a999", "agent_type": "ch-implementer"}
SIBLING = {"agent_id": "a777", "agent_type": "ch-test-engineer"}
TEAMMATE_TOOLS = (("Bash", {"command": "ls"}),
                  ("Edit", {"file_path": "/x/a.py", "old_string": "a", "new_string": "b"}),
                  ("mcp__rmx__context", {"ref": "x"}))


def fire_with(fx: Fx, event: str, value, env: dict, **env_extra):
    """`fire` with extra process environment (a test-sized knob)."""
    out = []
    for e in h.hook_block(fx.root)["hooks"].get(event, []):
        if not _matches(e.get("matcher"), value):
            continue
        for hk in e["hooks"]:
            out.append((hk["command"], h.run_hook_bytes(
                hk["command"], root=fx.root, envelope=env, RMX_HOME=str(fx.home), **env_extra)))
    return out


def lead_pulls(fx: Fx, session: str) -> "list[dict]":
    return [x for x in (telemetry_handoff(fx).get("pulls") or []) if x.get("session") == session]


# -- b-1 / b-2 (bug-307): the gate is the lead's; subagents and teammates never trip or lift it --


@pytest.mark.parametrize("tool,ti", TEAMMATE_TOOLS, ids=[t for t, _ in TEAMMATE_TOOLS])
def test_teammate_calls_pass_a_gated_lead_session(fx, tool, ti):
    """b-1: after the LEAD's /clear armed its gate, a teammate's call (same `session_id`,
    `agent_id` set) is allowed, while the lead's own call is still denied. cbbe9e3f: the
    teammate is denied with "read …/handoffs/<lead>.txt first"."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    got = denials(pre_tool(fx, CLEAR_SESSION, tool, ti, **TEAMMATE))
    assert not got, f"b-1: the lead's gate denied a teammate's {tool}: {got}"
    assert denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})), (
        "the lead itself must stay gated")
    assert p.is_file()


def test_teammate_read_does_not_lift_the_leads_gate_nor_count_as_its_pull(fx):
    """b-1: a teammate's Read of the lead's handoff lifts nothing and is not the lead's pull in
    telemetry; the lead is still denied and still reminded; the lead's OWN Read then lifts the
    gate and is the one pull. cbbe9e3f: the teammate's Read lifts the lead's gate and telemetry
    logs it as the lead's pull."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    post_read(fx, CLEAR_SESSION, p, **TEAMMATE)
    assert denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})), (
        "b-1: a teammate's Read lifted the lead's gate")
    assert pointer_lines(fx, prompt(fx, CLEAR_SESSION), p), (
        "b-1: the lead's reminder stopped after a teammate's Read")
    assert not lead_pulls(fx, CLEAR_SESSION), (
        f"b-1: telemetry counts the teammate's Read as the lead's pull: {lead_pulls(fx, CLEAR_SESSION)}")
    post_read(fx, CLEAR_SESSION, p)
    assert not denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"}))
    pulls = lead_pulls(fx, CLEAR_SESSION)
    assert len(pulls) == 1 and not pulls[0].get("agent_id"), pulls


def test_subagent_compact_writes_no_handoff_and_arms_no_gate(fx):
    """b-1 / b-2: a subagent's own auto-compaction fires SessionStart(compact) with the lead's
    `session_id` and its `agent_id`: it names no handoff file, and neither the lead nor a
    sibling is denied or reminded. cbbe9e3f: it writes handoffs/<lead>.txt and arms the gate,
    so the lead and every sibling are denied."""
    res = fire(fx, "SessionStart", "compact",
               envelope(fx, "SessionStart", SESSION, source="compact", **SUBAGENT))
    out = stdout_of(res)
    named = handoff_path(fx, out)
    assert named is None, f"b-2: a subagent's compaction wrote the lead's handoff {named}"
    for who, extra in (("lead", {}), ("sibling", SIBLING)):
        got = denials(pre_tool(fx, SESSION, "Bash", {"command": "git status"}, **extra))
        assert not got, f"b-1: a subagent's compaction gated the {who}: {got}"
    remind = [ln for ln in prompt(fx, SESSION).splitlines()
              if "handoffs/" in ln and "authoritative" in ln.lower()]
    assert not remind, f"b-1: the lead is reminded of a subagent's handoff: {remind}"


def test_subagent_precompact_prints_nothing_and_saves_no_lead_state(fx):
    """b-2: a subagent's PreCompact (lead's `session_id`, `agent_id` set) prints nothing, so
    Claude Code's own summary stands, and writes no save-state for the lead's session.
    cbbe9e3f: it prints the lead's one-line instruction and writes savestate_<lead>."""
    res = fire(fx, "PreCompact", "auto", envelope(
        fx, "PreCompact", SESSION, trigger="auto", custom_instructions="", **SUBAGENT))
    out = stdout_of(res)
    assert not out.strip(), f"b-2: a subagent's PreCompact printed summary instructions: {out!r}"
    assert not savestates_of(fx, SESSION), "b-2: a subagent's PreCompact saved the lead's state"


# -- b-3 (bug-308): a gate that cannot be lifted stands down; never a 24 h trap --------------------


def test_unwritable_handoffs_dir_after_arming_never_traps_the_session(fx):
    """b-3: the gate is armed, then `handoffs/` is made unwritable. The Read lifts the gate or
    stands it down (at most one line naming the file), and the next non-Read calls are
    allowed. cbbe9e3f: `pulled` fails (exit 1, PermissionError on the marker) and every later
    Bash is denied until the 24 h expiry."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    hd = p.parent
    os.chmod(hd, 0o555)
    try:
        said = fire(fx, "PostToolUse", "Read", read_envelope(fx, CLEAR_SESSION, p))
        for _turn in range(3):
            calls = pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})
            said += calls
            got = denials(calls)
            assert not got, f"b-3: the session is trapped behind an unliftable gate: {got}"
    finally:
        os.chmod(hd, 0o755)
    lines = [ln for ln in said_of(said).splitlines() if str(p) in ln]
    assert len(lines) <= 1, f"b-3: want at most one line about the stand-down: {lines}"


def test_next_handoff_after_an_unwritable_stand_down_is_gated_again(fx):
    """bsd-cah confirm-lite #m-5 (L208, 2026-11-24): the b-3 stand-down (an unwritable
    `handoffs/`) is remembered beside the dir. Once the dir is writable again, the SAME
    session's next /clear writes a new handoff and its pointer says "denied until it is
    read", so the gate must hold. 4784cdd5: the stale stand-down marker outlived the episode,
    and the first call after the new handoff silently dropped the new gate."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    os.chmod(p.parent, 0o555)
    try:
        fire(fx, "PostToolUse", "Read", read_envelope(fx, CLEAR_SESSION, p))
        assert not denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"}))
    finally:
        os.chmod(p.parent, 0o755)
    q, out = written_handoff(fx, "clear", CLEAR_SESSION)
    assert "denied until it is read" in out, out
    got = denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"}))
    assert got, "m-5: the new handoff's gate was dropped by the earlier stand-down's marker"
    assert denials(pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})), (
        "m-5: the gate held for one call only")


# -- s-1 (bug-308): deny is JSON at exit 0; any other failure of the gate allows ------------------


def test_deny_is_json_at_exit_0_never_exit_2(fx):
    """s-1: a deny is `hookSpecificOutput.permissionDecision: "deny"` on stdout at exit 0, so
    exit 2 is never the deny channel. cbbe9e3f: the gate denies by exiting 2."""
    written_handoff(fx, "clear", CLEAR_SESSION)
    res = pre_tool(fx, CLEAR_SESSION, "Bash", {"command": "ls"})
    assert not [s.after_env(c)[:60] for c, r in res if r.returncode == 2], (
        "s-1: a PreToolUse command exited 2 (the deny channel must be JSON at exit 0)")
    json_denies = []
    for _c, r in res:
        try:
            j = json.loads(r.stdout.decode("utf-8", "replace") or "null")
        except ValueError:
            continue
        if isinstance(j, dict) and (j.get("hookSpecificOutput") or {}).get(
                "permissionDecision") == "deny" and r.returncode == 0:
            json_denies.append(j)
    assert len(json_denies) == 1, f"s-1: want one JSON deny at exit 0: {json_denies}"
    hso = json_denies[0]["hookSpecificOutput"]
    assert hso.get("hookEventName") == "PreToolUse" and "authoritative" in str(
        hso.get("permissionDecisionReason")).lower(), hso


_OLD_RMX = """#!/bin/sh
# An older deployed rmx with no `handoff` group (bsd-cah p7: a rollback while a gate exists).
echo "Usage: rmx [OPTIONS] COMMAND [ARGS]..." >&2
echo "Try 'rmx --help' for help." >&2
echo "" >&2
echo "Error: No such command 'handoff'." >&2
exit 2
"""


def test_a_failing_gate_command_allows_the_call(fx):
    """s-1: with a gate file present and an `rmx` on the hook PATH that exits 2 ("No such
    command"), no PreToolUse command exits 2 and nothing denies: a broken gate allows, loudly
    (non-zero, not 2). cbbe9e3f: the wrapper passes click's exit 2 through, a block on every
    tool with no way out."""
    written_handoff(fx, "clear", CLEAR_SESSION)
    home = fx.base / "oldhome"
    (home / "bin").mkdir(parents=True)
    stub = home / "bin" / "rmx"
    stub.write_text(_OLD_RMX)
    stub.chmod(0o755)
    env = h.rmx_env(fx.root, RMX_HOME=str(fx.home))
    env["HOME"] = str(home)                      # HOOK_ENV puts $HOME/bin first on PATH
    data = json.dumps(envelope(fx, "PreToolUse", CLEAR_SESSION, tool_name="Bash",
                               tool_input={"command": "ls"})).encode()
    res = []
    for e in h.hook_block(fx.root)["hooks"].get("PreToolUse", []):
        if _matches(e.get("matcher"), "Bash"):
            for hk in e["hooks"]:
                res.append((hk["command"], subprocess.run(
                    ["/bin/bash", "-c", hk["command"]], input=data, env=env, cwd=str(fx.proj),
                    capture_output=True, timeout=120)))
    twos = [s.after_env(c)[:70] for c, r in res if r.returncode == 2]
    assert not twos, f"s-1: a failing gate command exited 2 and blocks every tool: {twos}"
    assert not denials(res), denials(res)


# -- s-2: PreCompact's save-state has one overall time bound --------------------------------------


# The margin a Claude Code hook `timeout` needs above the save-state budget, for the instruction
# print and interpreter start after the budget is spent. A test contract, not a measured budget:
# L203 leaves the budget itself (`hooks.PRECOMPACT_SAVE_TIMEOUT_S`) to green-cah's measurement.
PRECOMPACT_PRINT_MARGIN_S = 5


def precompact_save_entry(root: Path) -> "tuple[dict, int]":
    """The generated PreCompact hook entry (`{"type", "command", "timeout"?}`) and the N of its
    ONE `--timeout N`. Fails (the RED line) on anything else."""
    hooks_ = [hk for e in h.hook_block(root)["hooks"].get("PreCompact", []) for hk in e["hooks"]]
    assert len(hooks_) == 1, [hk["command"] for hk in hooks_]
    found = re.findall(r"--timeout (\d+)", hooks_[0]["command"])
    assert len(found) == 1, (
        f"s-2: want exactly one --timeout N on the PreCompact save-state: {hooks_[0]['command']!r}")
    return hooks_[0], int(found[0])


def test_precompact_save_state_budget_is_one_named_constant_inside_the_hook_timeout(tmp_path):
    """s-2 (shape only, L203: the number is measured, not pinned): the generated PreCompact
    save-state carries exactly one `--timeout N`; N is `hooks.PRECOMPACT_SAVE_TIMEOUT_S`; and
    the entry's Claude Code `timeout` (seconds) exceeds N plus the print margin, so the
    harness never kills the hook before its own budget fires and the instruction prints.
    cbbe9e3f: no `--timeout`, no constant, no entry timeout."""
    from refmatrix import hooks as hooks_mod
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    entry, n = precompact_save_entry(root)
    const = getattr(hooks_mod, "PRECOMPACT_SAVE_TIMEOUT_S", None)
    assert const is not None, "s-2: hooks.PRECOMPACT_SAVE_TIMEOUT_S is not defined"
    assert n == const, (n, const)
    ht = entry.get("timeout")
    assert isinstance(ht, (int, float)) and ht > n + PRECOMPACT_PRINT_MARGIN_S, (
        f"s-2: the PreCompact entry's hook timeout {ht!r} is not above {n} + "
        f"{PRECOMPACT_PRINT_MARGIN_S} s")


@pytest.mark.parametrize("spool", ["writable", "unwritable"])
def test_precompact_overrun_still_instructs_and_never_loses_the_commit(spool):
    """s-2 / L203 ("an overrun never loses the commit"): with a held writer (a seeded
    `_PingOnlyDaemon`: answers ping, stalls every other op) and the budget knob test-sized
    (`--timeout 2` in place of N), the PreCompact command exits 0 with the instruction naming
    a save-state, and `savestate_<session>.md` is on disk. No elapsed assert: the subprocess
    deadline is the hang guard (rule 6). cbbe9e3f: no `--timeout` on the command.

    task-hook-writes-queue (L212, 2026-11-24; R11.4-R11.5) split the held-writer outcome:
    - `writable`: the promote no longer overruns, it QUEUES. stderr carries the queued note
      (`QUEUED_WRITE_MSG`) and no "deferred" / "FAILED"; one spool entry waits for the drain.
      Decided: a queued promote is NOT a deferral, so L204's `handoff.precompact_deferred`
      stays 0 (the metric counts commits that did not reach the store or a durable queue).
    - `unwritable`: the spool directory cannot be written, the enqueue fails, and the original
      L203/L204 path holds: stderr says the store commit was deferred and the deferral is
      counted (1, with the session); a later in-time PreCompact adds nothing."""
    import os
    from refmatrix import verbs
    from tests.held_writer import flat, spool_dir, spool_files
    from tests.test_hook_install_and_promote import _PingOnlyDaemon
    d = _PingOnlyDaemon(seeded=True)
    sp = spool_dir(d.root)
    if spool == "unwritable":
        sp.mkdir()
        os.chmod(sp, 0o500)
    try:
        entry, n = precompact_save_entry(d.root)
        cmd = entry["command"].replace(f"--timeout {n}", "--timeout 2")
        proj = d.root.parent
        s.copy_memdir(proj, include={"savestate_fx01"})
        s.seed_ring(d.root, session=SESSION, n=4)
        home = d.base / "g" / ".refmatrix"
        s._init_store(home, partition="global")
        r = h.run_hook_bytes(cmd, root=d.root, envelope={
            "session_id": SESSION, "hook_event_name": "PreCompact", "trigger": "auto",
            "custom_instructions": "", "cwd": str(proj), "transcript_path": ""},
            RMX_HOME=str(home), timeout=120)
        out = r.stdout.decode("utf-8", "replace")
        err = r.stderr.decode("utf-8", "replace")
        assert r.returncode == 0, (r.returncode, err[-800:])
        assert "authoritative" in out.lower() and "savestate_" in out, out
        md = s.memdir_of(proj)
        assert list(md.rglob(f"savestate_{SESSION}.md")), (
            f"L203: the overrun lost the save-state file; stderr {err[-600:]!r}")
        if spool == "writable":
            name = "focus_summary_" + re.sub(r"[^A-Za-z0-9]+", "", SESSION)[:12]
            assert not re.search(r"(?i)deferred|FAILED", err), (
                f"a queued promote is neither deferred nor failed: {err[-800:]!r}")
            assert flat(verbs.QUEUED_WRITE_MSG.format(name=name)) in flat(err), err[-800:]
            assert len(spool_files(d.root)) == 1, list(d.root.iterdir())
            expected = (0, set())
        else:
            assert re.search(r"(?i)(store )?commit\b.*\bdeferred|deferred.*\bcommit", err), (
                f"L203: stderr does not say the store commit was deferred: {err[-800:]!r}")
            expected = (1, {SESSION})
        # L204: the deferral is counted (the post-release no-go signal), with its session; a
        # PreCompact that completes in time adds nothing. The writer is released first, so
        # the second PreCompact (another session, the generated budget) runs in time.
        _release(d)
        if sp.exists():
            os.chmod(sp, 0o700)
        assert _deferred(d.root, home) == expected, _deferred(d.root, home)
        s.seed_ring(d.root, session=OTHER, n=4)
        r2 = h.run_hook_bytes(entry["command"], root=d.root, envelope={
            "session_id": OTHER, "hook_event_name": "PreCompact", "trigger": "auto",
            "custom_instructions": "", "cwd": str(proj), "transcript_path": ""},
            RMX_HOME=str(home), timeout=120)
        assert r2.returncode == 0 and list(md.rglob(f"savestate_{OTHER}.md")), (
            r2.returncode, r2.stderr.decode("utf-8", "replace")[-600:])
        assert _deferred(d.root, home) == expected, (
            "L204: an in-time PreCompact changed the deferred count", _deferred(d.root, home))
    finally:
        if sp.exists():
            os.chmod(sp, 0o700)
        d.close()


def _release(d) -> None:
    """Stop a `_PingOnlyDaemon` holding the writer WITHOUT removing its tree (its `close()`
    deletes the base): connections and socket closed, the lookalike process reaped, the held
    writer closed, the socket and pid files removed, so the store is daemon-less."""
    from refmatrix import daemon as daemon_mod
    d._stop = True
    for c in d.held:
        try:
            c.close()
        except OSError:
            pass
    d.sock.close()
    d.proc.kill()
    d.proc.wait()
    if d.writer is not None:
        d.writer.close()
        d.writer = None
    for f in (daemon_mod.socket_path(d.root), daemon_mod.pid_path(d.root)):
        Path(f).unlink(missing_ok=True)


def _deferred(root: Path, home: Path) -> "tuple[int, set]":
    """`handoff.precompact_deferred` from `rmx telemetry --context --format json` (L204; the
    field name is green-cah's to confirm): (count, sessions). A list of rows, or a mapping
    with a count (`n` / `count`) and its rows or sessions, are both read."""
    r = h.run_rmx(["telemetry", "--context", "--format", "json"], root=root,
                  RMX_HOME=str(home))
    assert r.returncode == 0, r.stderr[-600:]
    hv = json.loads(r.stdout).get("handoff")
    assert isinstance(hv, dict) and "precompact_deferred" in hv, (
        f"L204: telemetry has no handoff.precompact_deferred: {hv!r}"[:600])
    v = hv["precompact_deferred"]
    if isinstance(v, list):
        return len(v), {x.get("session") for x in v if isinstance(x, dict)}
    assert isinstance(v, dict), v
    n = v.get("n", v.get("count"))
    rows = v.get("rows") or v.get("sessions") or []
    sess = {x.get("session") if isinstance(x, dict) else x for x in rows}
    return int(n), sess


# -- m-1: the gate resolves the baked store, whatever the cwd -------------------------------------


def test_gate_holds_with_the_cwd_outside_the_project(fx):
    """m-1: the shell fast path tests `<baked root>/handoffs`; Python must decide on the SAME
    store when the hook's cwd is outside the project (no REFMATRIX_ROOT in a real hook).
    cbbe9e3f: Python walks up from the cwd, consults another store, and allows."""
    p, _ = written_handoff(fx, "clear", CLEAR_SESSION)
    elsewhere = fx.base / "elsewhere"
    elsewhere.mkdir()
    env = h.rmx_env(fx.root, RMX_HOME=str(fx.home))
    env.pop("REFMATRIX_ROOT")
    env_in = envelope(fx, "PreToolUse", CLEAR_SESSION, tool_name="Bash",
                      tool_input={"command": "ls"})
    env_in["cwd"] = str(elsewhere)
    res = []
    for e in h.hook_block(fx.root)["hooks"].get("PreToolUse", []):
        if _matches(e.get("matcher"), "Bash"):
            for hk in e["hooks"]:
                res.append((hk["command"], subprocess.run(
                    ["/bin/bash", "-c", hk["command"]], input=json.dumps(env_in).encode(),
                    env=env, cwd=str(elsewhere), capture_output=True, timeout=120)))
    assert denials(res), f"m-1: with the cwd outside the project the gate allowed ({p})"


# -- m-2: install-hooks help ----------------------------------------------------------------------


def test_precompact_checkpoint_help_names_the_current_command(fx):
    """m-2: `rmx install-hooks --help` describes `--precompact-checkpoint` without the old
    `--no-promote` checkpoint. cbbe9e3f: "PreCompact `rmx save-state --no-promote --no-sync`
    checkpoint"."""
    r = h.run_rmx(["install-hooks", "--help"], root=fx.root, RMX_HOME=str(fx.home),
                  COLUMNS="200")
    assert r.returncode == 0, r.stderr[-400:]
    i = r.stdout.find("--precompact-checkpoint")
    assert i >= 0, r.stdout[:400]
    nxt = r.stdout.find("\n  --", i + 1)
    block = r.stdout[i:nxt if nxt > 0 else None]
    assert "--no-promote" not in block, f"m-2: stale help: {block!r}"


# -- m-3: SessionStart reaps expired gates and week-old handoffs ----------------------------------

DAY = 86_400


def test_session_start_reaps_expired_gates_and_week_old_handoffs(fx):
    """m-3: a SessionStart that writes a handoff reaps what no session will consult again.
    `RMX_HANDOFF_NOW` (epoch seconds) is the test clock knob. At now+6 d: an unread gate past
    its 24 h expiry is gone (that session is no longer denied), a 6-day-old handoff file stays.
    At now+8 d: handoff files older than 7 days and their telemetry rows are gone; the file
    just written stays. cbbe9e3f: nothing is reaped (the expired session stays denied until it
    consults its own gate)."""
    import time as _time
    a, _ = written_handoff(fx, "clear", "cahreapa01")        # read: a pull row, no gate
    post_read(fx, "cahreapa01", a)
    c, _ = written_handoff(fx, "clear", "cahreapc01")        # never read: an armed gate
    assert lead_pulls(fx, "cahreapa01")
    now = int(_time.time())

    def start_at(session: str, days: int) -> Path:
        res = fire_with(fx, "SessionStart", "clear",
                        envelope(fx, "SessionStart", session, source="clear"),
                        RMX_HANDOFF_NOW=str(now + days * DAY))
        p = handoff_path(fx, stdout_of(res))
        assert p is not None and p.is_file(), f"no handoff written for {session}"
        return p

    start_at("cahreapb01", 6)
    assert not denials(pre_tool(fx, "cahreapc01", "Bash", {"command": "ls"})), (
        "m-3: an expired, unread gate was not reaped by the next SessionStart")
    assert a.is_file() and c.is_file(), "m-3: a 6-day-old handoff file was reaped"
    b8 = start_at("cahreapd01", 8)
    assert not a.exists() and not c.exists(), "m-3: handoff files older than 7 days remain"
    assert b8.is_file(), "m-3: the reap removed the handoff it had just written"
    assert not lead_pulls(fx, "cahreapa01"), "m-3: week-old handoff telemetry rows remain"


# -- m-4: no generated precompact recall channel or budget ----------------------------------------


def test_no_precompact_budget_channel_or_producer_remains(fx):
    """m-4: R2 removed the generated PreCompact recall, so its budget channel goes too: no
    `precompact` in `hook_budget.CHANNEL_BUDGET_BYTES` / `HOOK_COMMAND_CHANNELS`, none in
    `rmx telemetry --context`'s `by_producer`, and no generated `--recent` recall. cbbe9e3f:
    `"precompact": 9_000` and `precompact_recall_cmd` remain."""
    from refmatrix import hook_budget
    assert "precompact" not in hook_budget.CHANNEL_BUDGET_BYTES, sorted(
        hook_budget.CHANNEL_BUDGET_BYTES)
    assert not [k for k, v in hook_budget.HOOK_COMMAND_CHANNELS.items() if "precompact" in v]
    r = h.run_rmx(["telemetry", "--context", "--format", "json"], root=fx.root,
                  RMX_HOME=str(fx.home))
    assert r.returncode == 0, r.stderr[-400:]
    assert "precompact" not in json.loads(r.stdout)["by_producer"]
    assert not [c for _e, _m, c in h.hook_entries(fx.root)
                if "memory recall" in c and "--recent" in c]


# ---- bug-318: the handoff file is bounded under the Read cap and its milestones are capped ----

HANDOFF_MAX = 40_000          # bytes: ~20k tokens at the measured 2 B/token, under the 25k Read cap


def _seed_milestones(fx: Fx, session: str, n: int = 200, dup: int = 10) -> int:
    """`n` git milestones in the session ring (the shape the capture writes now), `dup` of them
    repeating an earlier sha. Returns the distinct-sha count."""
    from refmatrix import stm
    s = stm.Stm(fx.root, session)
    for i in range(n):
        k = i if i < n - dup else i - (n - dup)
        s.record("git", f"commit {k:07x} " + f"milestone {k} " + "reconcile quasar ledger " * 10,
                 refs=[])
    return n - dup


def test_handoff_file_caps_milestones_and_states_the_cut(fx):
    from refmatrix import stm
    """200 milestones (10 repeating a sha): the file lists the newest 30 distinct ones, says how
    many older were cut and where the full list is, and stays <= 40,000 B with its head kept.
    HEAD: every milestone is listed and the file is over the cap."""
    distinct = _seed_milestones(fx, SESSION)
    p, _out = written_handoff(fx, "compact", SESSION)
    body = p.read_text(encoding="utf-8")
    n = len(body.encode("utf-8"))
    assert n <= HANDOFF_MAX, f"bug-318: the handoff file is {n} B > {HANDOFF_MAX}"
    ms = [ln for ln in body.splitlines() if re.match(r"- commit [0-9a-f]{7} milestone", ln)]
    assert len(ms) == 30, f"bug-318: {len(ms)} milestone lines, want the newest 30"
    assert len({ln.split()[2] for ln in ms}) == 30, "milestones are deduped by sha"
    evs = [e for e in stm.Stm(fx.root, SESSION).all_events() if e["kind"] == "git"]
    # the digest's key is the sha, or the whole terse for an event without one (the ring seed's)
    total = len({e["terse"].split()[1] if e["terse"].startswith("commit ") else e["terse"]
                 for e in evs})
    assert total >= distinct
    assert re.search(rf"{total - 30} older milestones? cut.*rmx focus (context|export)", body), \
        body[-600:]
    assert "savestate_fx01" in body and body.startswith(PRE_LINE)


def test_handoff_file_is_cut_to_the_cap_in_reverse_priority_and_says_so(fx):
    """Recent-memory titles so long that the report is over 40,000 B whatever the digest holds:
    the cut is stated in the file; the session line, git state and handoff head stay."""
    _seed_milestones(fx, SESSION)
    for i in range(LONG_N):
        f = fx.memdir / f"cah_long_{i}.md"
        f.write_text(re.sub(r'(?m)^title: ".*"$', 'title: "' + "quasar ledger flux " * 400 + '"',
                            f.read_text(encoding="utf-8")), encoding="utf-8")
    p, _out = written_handoff(fx, "compact", SESSION)
    body = p.read_text(encoding="utf-8")
    n = len(body.encode("utf-8"))
    assert n <= HANDOFF_MAX, f"bug-318: the handoff file is {n} B > {HANDOFF_MAX}"
    assert re.search(r"omitted to fit 40000 B", body), body[-400:]
    assert body.startswith(PRE_LINE) and "\ngit branch " in body and "savestate_fx01" in body


@pytest.mark.parametrize("order", [("commit", "push"), ("push", "commit")])
def test_digest_keeps_one_line_per_sha_and_the_content_verb(fx, order):
    """G2/M3: `commit X s` and `push X s` are ONE milestone line, and it is the commit's."""
    from refmatrix import stm
    s = stm.Stm(fx.root, SESSION)
    for verb in order:
        s.record("git", f"{verb} abc1234 feat: the same commit", refs=[])
    p, _out = written_handoff(fx, "compact", SESSION)
    lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if "abc1234" in ln]
    assert lines == ["- commit abc1234 feat: the same commit"], lines


def test_a_digest_over_the_cap_loses_milestones_before_topics_and_arc(fx):
    """G1: the digest alone pushes the file over 40,000 B: the cut falls on Milestones
    (reverse priority) and leaves Top, Topics and Arc."""
    from refmatrix import stm
    s = stm.Stm(fx.root, SESSION)
    for i in range(40):
        s.record("git", f"commit {i:07x} " + "x" * 440, refs=[])
    for i in range(LONG_N):
        f = fx.memdir / f"cah_long_{i}.md"
        f.write_text(re.sub(r'(?m)^title: ".*"$', 'title: "' + "q" * 3300 + '"',
                            f.read_text(encoding="utf-8")), encoding="utf-8")
    p, _out = written_handoff(fx, "compact", SESSION)
    body = p.read_text(encoding="utf-8")
    assert len(body.encode("utf-8")) <= HANDOFF_MAX
    assert "omitted to fit 40000 B" in body
    assert "## Milestones" not in body, "the milestones are cut first"
    assert "## Top" in body and "## Topics worked on" in body and "## Arc" in body, body[-900:]


# ---- bug-318 part 3: background agents in flight ----------------------------------------------
#
# Record shapes probed 2026-11-26 from real transcripts of this project (field names and value
# kinds only; every fixture value below is synthetic):
# - a launch is an `assistant` record whose content holds `{"type": "tool_use", "name": "Agent",
#   "id": <tool_use_id>, "input": {"description", "prompt", "subagent_type", "name"?,
#   "run_in_background": "true"}}` (the flag is the STRING "true");
# - its `user` tool_result record carries `toolUseResult.status`: `async_launched` (a plain
#   background agent, `agentId`) or `teammate_spawned` (a named teammate, `agentId`/`agent_id`,
#   `name`, `teammate_id` = `<name>@<team>`); a foreground agent's result is its final answer;
# - a plain agent completes with a `<task-notification>` holding `<tool-use-id>` and `<status>`,
#   either as a `user` record whose content is that string or as an `attachment` record of type
#   `queued_command` (`commandMode: task-notification`) whose `prompt` is that string;
# - a teammate never gets a task-notification: it sends `<teammate-message teammate_id="<name>"
#   summary=...>` messages and, at the end of each turn, a teammate-message whose body is
#   `{"type": "idle_notification", "from", "timestamp", "idleReason", "result"}`. Nothing in the
#   transcript tells a final report from a partial one, so a teammate stays listed with its
#   last state (the conservative reading).

T_RUN = "2026-11-25T08:10:00.000Z"
T_IDLE = "2026-11-25T08:20:00.000Z"
DONE_A, DONE_Q, RUN_D, IDLE_D = ("sweep the done docs", "queue the done probe",
                                 "probe the running lane", "review the idle teammate")


def _launch(tu: str, ts: str, desc: str, *, name: "str | None" = None) -> dict:
    inp = {"description": desc, "prompt": "synthetic brief", "subagent_type": "general-purpose",
           "run_in_background": "true", **({"name": name} if name else {})}
    return _rec("assistant", ts, [{"type": "tool_use", "id": tu, "name": "Agent", "input": inp}])


def _launched(tu: str, ts: str, agent_id: str, *, name: "str | None" = None) -> dict:
    tur = ({"status": "teammate_spawned", "agentId": agent_id, "agent_id": agent_id,
            "name": name, "teammate_id": f"{name}@cah-team"} if name else
           {"status": "async_launched", "agentId": agent_id, "isAsync": True})
    return _rec("user", ts, [{"type": "tool_result", "tool_use_id": tu, "content": [
        {"type": "text", "text": f"launched agent_id: {agent_id}"}]}], toolUseResult=tur)


def _notification(tu: str, task_id: str) -> str:
    return (f"<task-notification>\n<task-id>{task_id}</task-id>\n<tool-use-id>{tu}</tool-use-id>"
            f"\n<output-file>/x/{task_id}.output</output-file>\n<status>completed</status>\n"
            f"<summary>Agent finished</summary>\n</task-notification>")


def _idle(name: str, ts: str) -> str:
    body = json.dumps({"type": "idle_notification", "from": name, "timestamp": ts,
                       "idleReason": "available", "result": "turn ended"})
    return (f"Another Claude session sent a message:\n<teammate-message teammate_id=\"{name}\" "
            f"color=\"blue\">\n{body}\n</teammate-message>\n")


def agents_transcript() -> "list[dict]":
    """A goal, then four launches: one done by a user-record notification, one done by a queued
    notification attachment, one running (a tool result QUOTING its notification is not one),
    and a teammate that went idle without sending a message."""
    return [
        _rec("user", T_X, _goal_cmd(GOAL_Y)),
        _launch("toolu_done", "2026-11-25T08:00:00.000Z", DONE_A),
        _launched("toolu_done", "2026-11-25T08:00:01.000Z", "adone0001"),
        _launch("toolu_doneq", "2026-11-25T08:05:00.000Z", DONE_Q),
        _launched("toolu_doneq", "2026-11-25T08:05:01.000Z", "adone0002"),
        _launch("toolu_run", T_RUN, RUN_D),
        _launched("toolu_run", "2026-11-25T08:10:01.000Z", "arun00001"),
        _launch("toolu_idle", "2026-11-25T08:15:00.000Z", IDLE_D, name="idle-mate"),
        _launched("toolu_idle", "2026-11-25T08:15:01.000Z", "aidle-mate-01", name="idle-mate"),
        _rec("user", "2026-11-25T08:30:00.000Z", _notification("toolu_done", "adone0001")),
        {"type": "attachment", "timestamp": "2026-11-25T08:31:00.000Z", "isSidechain": False,
         "attachment": {"type": "queued_command", "commandMode": "task-notification",
                        "prompt": _notification("toolu_doneq", "adone0002"),
                        "origin": {"kind": "task-notification", "producer": "session-task"}}},
        _rec("user", "2026-11-25T08:32:00.000Z", [{
            "type": "tool_result", "tool_use_id": "t9",
            "content": "quoted: " + _notification("toolu_run", "arun00001")}]),
        _rec("user", T_IDLE, _idle("idle-mate", T_IDLE)),
    ]


def agents_section(text: str) -> str:
    """From the `## Agents in flight` heading to the next heading (or `rel:` line). Fails (the
    RED line) when there is no such section."""
    i = text.find("## Agents in flight")
    assert i >= 0, f"bug-318 p3: no `## Agents in flight` section in {text[:200]!r}..."
    nxt = re.search(r"^(#{1,6} |rel: )", text[i + 3:], re.M)
    return text[i:i + 3 + nxt.start()] if nxt else text[i:]


@pytest.mark.parametrize("entry", ["save-state", "precompact"])
def test_agents_in_flight_ride_the_save_state_and_the_handoff_file(fx, entry):
    """bug-318 part 3 (mutations: completion ignored; a teammate's idle taken as done): the
    save-state (`rmx save-state --transcript`, or the PreCompact hook) and the compact handoff
    file carry `## Agents in flight` with the running agent (description, agent id, launch
    time) and the idle teammate marked idle, and neither done agent. In the file the section
    comes after the active goal and before git. Two planted agent lines that are not JSON are
    counted on the `source:` line, never skipped silently (lead fold, mutation: the count
    dropped). HEAD: no section."""
    tr = goal_transcript(fx, agents_transcript(), name="agents.jsonl")
    with tr.open("a", encoding="utf-8") as f:     # cut-off writes holding an agent marker
        f.write('{"type": "assistant", "message": {"content": [{"name": "Agent", "id": "tr\n')
        f.write('{"type": "user", "toolUseResult": {"status": "async_launched"\n')
    if entry == "save-state":
        r = h.run_rmx(["save-state", "-s", SESSION, "--transcript", str(tr), "--no-promote",
                       "--no-sync", "--no-lint"], root=fx.root, RMX_HOME=str(fx.home))
        assert r.returncode == 0, (r.stdout + r.stderr)[-800:]
    else:
        precompact_with(fx, SESSION, tr)
    saves = savestates_of(fx, SESSION)
    assert saves, f"no savestate_{SESSION}.md from {entry}"
    p, _out = start_with(fx, "compact", SESSION, tr)
    body = p.read_text(encoding="utf-8")
    for where, text in (("save-state", saves[0].read_text(encoding="utf-8")),
                        ("handoff file", body)):
        sec = agents_section(text)
        run = [ln for ln in sec.splitlines() if RUN_D in ln]
        assert len(run) == 1 and "arun00001" in run[0] and "2026-11-25T08:10:00Z" in run[0], (
            f"{where}: the running agent is not listed with its id and launch time: {sec!r}")
        idle = [ln for ln in sec.splitlines() if "idle-mate" in ln]
        assert len(idle) == 1 and "aidle-mate-01" in idle[0] and "idle" in idle[0].replace(
            "idle-mate", ""), f"{where}: the idle teammate is not listed as idle: {sec!r}"
        assert DONE_A not in sec and DONE_Q not in sec and "adone000" not in sec, (
            f"{where}: a completed agent is listed as in flight: {sec!r}")
        src = [ln for ln in sec.splitlines() if ln.startswith("- source:")]
        assert len(src) == 1 and "(2 unparsable lines skipped)" in src[0], (
            f"{where}: the skipped transcript lines are not counted: {src!r}")
    g, a, git = body.find(GOAL_Y), body.find("## Agents in flight"), body.find("\ngit branch ")
    assert -1 < g < a < git, f"the section is not after the goal and before git: {(g, a, git)}"


def test_agents_in_flight_are_capped_newest_first_within_the_handoff_bound(fx):
    """bug-318 part 3 (mutation: the section left out of the 40,000 B fit): 40 running agents,
    200 milestones and recent memories long enough to push the report over the bound. The file
    stays <= 40,000 B, the section is kept near the top (before git, under the head) and lists
    the newest 12 with the cut stated. HEAD: no section."""
    recs = [_rec("user", T_X, _goal_cmd(GOAL_Y))]
    for i in range(40):
        ts = f"2026-11-25T09:{i:02d}:00.000Z"
        recs += [_launch(f"toolu_{i:02d}", ts, f"lane agent {i:02d} " + "quasar " * 30),
                 _launched(f"toolu_{i:02d}", ts, f"alane{i:04d}")]
    tr = goal_transcript(fx, recs, name="many.jsonl")
    _seed_milestones(fx, SESSION)
    for i in range(LONG_N):
        f = fx.memdir / f"cah_long_{i}.md"
        f.write_text(re.sub(r'(?m)^title: ".*"$', 'title: "' + "quasar ledger flux " * 400 + '"',
                            f.read_text(encoding="utf-8")), encoding="utf-8")
    precompact_with(fx, SESSION, tr)
    p, _out = start_with(fx, "compact", SESSION, tr)
    body = p.read_text(encoding="utf-8")
    n = len(body.encode("utf-8"))
    assert n <= HANDOFF_MAX, f"bug-318: the handoff file is {n} B > {HANDOFF_MAX}"
    assert body.startswith(PRE_LINE), body[:200]
    sec = agents_section(body)
    assert -1 < body.find("## Agents in flight") < body.find("\ngit branch "), body[:3000]
    listed = re.findall(r"alane(\d{4})", sec)
    assert listed == [f"{i:04d}" for i in range(28, 40)], f"want the newest 12: {listed}"
    assert re.search(r"28 older", sec), f"the cut is not stated: {sec[-400:]!r}"


# ---- Q141 / L367: the subagent launch ledger (brief build-agent-ledger, POP row 1c) -------------
#
# R0 (2026-11-30, Claude Code 2.1.332): `claude -p --setting-sources project` in a scratch project
# whose own settings copied each hook's stdin to a file. The envelopes are committed, redacted, in
# `tests/fixtures/agent_ledger/` (prompts, answers and last messages replaced by CANARY strings,
# the home dir by `/Users/u`):
# - PostToolUse `Agent` (`post_agent_async.json`): `tool_input` {description, prompt,
#   subagent_type, run_in_background, name}; `tool_response` {status `async_launched`, agentId,
#   isAsync, outputFile, prompt, ...}; `tool_use_id`; the parent's `session_id`, `transcript_path`.
# - A foreground agent (`post_agent_foreground.json`): status `completed`, `agentId`, the answer
#   in `content`; its SubagentStop fired BEFORE this PostToolUse.
# - A teammate (`post_agent_teammate.json`): `claude -p` spawns no teammate even with
#   CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1 (it said `async_launched`), so its `tool_response` is
#   the live lead transcript's `toolUseResult` of this task's own launch (`teammate_spawned`,
#   `agentId` = `agent_id`, `teammate_id`, `name`; the prompt cut). R0 showed the hook's
#   `tool_response` IS the record's `toolUseResult` (equal, same keys).
# - SubagentStop (`subagent_stop.json`): `agent_id`, `agent_type`, `agent_transcript_path` =
#   `<parent transcript minus .jsonl>/subagents/agent-<agent_id>.jsonl`,
#   `last_assistant_message`, `background_tasks`.

LEDGER_FIX = Path(__file__).resolve().parent / "fixtures" / "agent_ledger"
LEDGER_NOW = "RMX_AGENTS_NOW"           # the ledger's clock knob (rule 6: no real waits)
T_L0 = 1_796_025_600                    # 2026-11-30T08:00:00Z, epoch seconds
PROBE_BRIEF = "/Users/u/repo/workflow/agents/probe-brief.md"
PROBE_CLONE = "/Volumes/littlebig/probe-clone"
CANARIES = (b"CANARY-PROMPT", b"CANARY-ANSWER", b"CANARY-LAST-MESSAGE")


def _iso(t: float) -> str:
    import time as _time
    return _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(t))


def _projects_dir(fx: Fx) -> Path:
    return fx.base / "projects" / "-sandbox-proj"


def agent_transcript_of(fx: Fx, session: str, agent_id: str) -> Path:
    return _projects_dir(fx) / session / "subagents" / f"agent-{agent_id}.jsonl"


def ledger_env(fx: Fx, fixture: str, *, session: "str | None" = None,
               agent_id: "str | None" = None, name: "str | None" = None,
               tool_use_id: "str | None" = None) -> dict:
    """A probed envelope with its paths moved into the sandbox: the parent transcript at
    `<base>/projects/-sandbox-proj/<session>.jsonl` (so the agent transcript derives inside the
    sandbox), cwd = the project; the ids replaced when given."""
    env = json.loads((LEDGER_FIX / f"{fixture}.json").read_text(encoding="utf-8"))
    sess = session or env["session_id"]
    env.update(session_id=sess, cwd=str(fx.proj),
               transcript_path=str(_projects_dir(fx) / f"{sess}.jsonl"))
    if env.get("hook_event_name") == "SubagentStop":
        aid = agent_id or env["agent_id"]
        env["agent_id"] = aid
        env["agent_transcript_path"] = str(agent_transcript_of(fx, sess, aid))
        return env
    tr = env["tool_response"]
    if agent_id:
        for k in ("agentId", "agent_id"):
            if k in tr:
                tr[k] = agent_id
    if name:
        env["tool_input"]["name"] = name
    if tool_use_id:
        env["tool_use_id"] = tool_use_id
    return env


def ledger_cmd(fx: Fx, event: str) -> str:
    """The ONE generated ledger command of `event` (`launch`: PostToolUse matcher `Agent`;
    `stop`: SubagentStop). Fails (the RED line) when the generator renders none."""
    hook_event = "PostToolUse" if event == "launch" else "SubagentStop"
    m, cmd = h.generated_entry(fx.root, hook_event, f"handoff agent --event {event}")
    if event == "launch":
        assert m == "Agent", f"the launch entry's matcher is {m!r}, not 'Agent'"
    return cmd


def fire_ledger(fx: Fx, event: str, env: dict, now: float) -> subprocess.CompletedProcess:
    """The generated ledger command as Claude Code runs it, on the ledger clock `now`: exit 0
    and NOTHING on stdout (hook text is paid in tokens)."""
    r = h.run_hook_bytes(ledger_cmd(fx, event), root=fx.root, envelope=env,
                         RMX_HOME=str(fx.home), **{LEDGER_NOW: str(now)})
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
    assert r.stdout == b"", f"the {event} entry printed on stdout: {r.stdout[:300]!r}"
    return r


def ledger_file(fx: Fx) -> Path:
    return fx.root / "agents" / "launches.jsonl"


def ledger_rows(fx: Fx) -> "list[dict]":
    p = ledger_file(fx)
    assert p.exists(), f"no launch ledger at {p}"
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


# (launch fixture, its stop fixture, status, agent id) as probed.
_LAUNCH_CASES = [
    ("post_agent_async", "subagent_stop", "async_launched", "a659ac193970f8872"),
    ("post_agent_teammate", "subagent_stop", "teammate_spawned",
     "abuild-agent-ledger-248b7fb51fee673a"),
    ("post_agent_foreground", "subagent_stop_foreground", "completed", "ac621a73450dd5951"),
]


@pytest.mark.parametrize("fixture,stop_fixture,status,agent_id", _LAUNCH_CASES,
                         ids=[c[0].replace("post_agent_", "") for c in _LAUNCH_CASES])
def test_agent_launch_and_stop_rows_from_the_probed_envelopes(fx, fixture, stop_fixture,
                                                              status, agent_id):
    """Q141 / L367 (brief build-agent-ledger #build items 1-2), through the generated entries.
    PostToolUse matcher `Agent` appends ONE `launch` row to `<store>/agents/launches.jsonl`:
    `ts` (the ledger clock), parent session and transcript, tool_use_id, name, description,
    subagent type, agent id, status, the derived agent transcript and whether it exists at
    launch, and the first `workflow/agents/<x>.md` and `/Volumes/littlebig/<dir>` the prompt
    names; it prints nothing and exits 0. SubagentStop appends ONE `stop` row for that agent
    id with its transcript path. No prompt, answer or last message reaches the ledger.
    HEAD: no generated `handoff agent` entry."""
    env = ledger_env(fx, fixture)
    at = agent_transcript_of(fx, env["session_id"], agent_id)
    exists = fixture == "post_agent_teammate"        # one case with the transcript already there
    if exists:
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text("", encoding="utf-8")
    fire_ledger(fx, "launch", env, T_L0)
    rows = ledger_rows(fx)
    assert len(rows) == 1, rows
    ti = env["tool_input"]
    want = {"event": "launch", "parent_session": env["session_id"],
            "parent_transcript": env["transcript_path"], "tool_use_id": env["tool_use_id"],
            "name": ti["name"], "description": ti["description"],
            "subagent_type": ti["subagent_type"], "agent_id": agent_id, "status": status,
            "agent_transcript": str(at), "agent_transcript_exists": exists,
            "brief": PROBE_BRIEF, "clone": PROBE_CLONE}
    assert {k: rows[0].get(k) for k in want} == want, rows[0]
    assert rows[0].get("ts") == pytest.approx(T_L0), rows[0].get("ts")
    stop = ledger_env(fx, stop_fixture, session=env["session_id"], agent_id=agent_id)
    fire_ledger(fx, "stop", stop, T_L0 + 30)
    rows = ledger_rows(fx)
    assert [r.get("event") for r in rows] == ["launch", "stop"], rows
    assert rows[1].get("agent_id") == agent_id, rows[1]
    assert rows[1].get("agent_transcript") == str(at), rows[1]
    assert rows[1].get("ts") == pytest.approx(T_L0 + 30), rows[1]
    raw = ledger_file(fx).read_bytes()
    leaked = [c for c in CANARIES if c in raw]
    assert not leaked, f"prompt / answer / last-message text reached the ledger: {leaked}"


def _tool_use(tu: str, tool: str, ts: str) -> dict:
    return {"type": "assistant", "timestamp": ts, "isSidechain": True, "message": {
        "role": "assistant", "content": [{"type": "tool_use", "id": tu, "name": tool,
                                          "input": {}}]}}


def _tool_result(tu: str, ts: str) -> dict:
    return {"type": "user", "timestamp": ts, "isSidechain": True, "message": {
        "role": "user", "content": [{"type": "tool_result", "tool_use_id": tu,
                                     "content": "ok"}]}}


def _write_agent_transcript(path: Path, records: "list[dict]", mtime: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    os.utime(path, (mtime, mtime))


def _agent_block(sec: str, agent_id: str) -> str:
    """The section's lines for `agent_id`: its `- ` line and the indented lines under it."""
    out, on = [], False
    for ln in sec.splitlines():
        if ln.startswith("- "):
            on = agent_id in ln
        if on:
            out.append(ln)
    assert out, f"{agent_id} is not listed: {sec!r}"
    return "\n".join(out)


def test_recall_state_lists_open_ledger_agents_across_sessions_waiting_first(fx):
    """Q141 / L367 (#build item 3): after a /clear, recall-state's `## Agents in flight` reads
    the ledger: every launch with no stop, across sessions, each with name, type, agent id,
    launch time, parent session, brief, clone, agent transcript path and last activity. An
    agent whose transcript ends in a `tool_use` with no result is `waiting on <tool> since
    <ts>` (bug-396's sign); one whose transcript closed its calls shows the transcript's last
    write; one with no transcript says so. A stopped agent and a foreground agent
    (`completed`, whose stop row came BEFORE its launch row) are not listed.
    Order (bsd-0900 S1, bug-405): the waiting agents first, then the rest newest first, so the
    oldest launch here, the waiting one, leads. 4cb2d13a: newest first by launch time only.
    HEAD: no ledger entry, no ledger in the report."""
    s_old, s_new = "ledgerold001", "ledgernew001"
    t_wait = T_L0 + 50
    wait = ledger_env(fx, "post_agent_async", session=s_old, agent_id="aledgerwait01",
                      name="waiter", tool_use_id="toolu_wait")
    mate = ledger_env(fx, "post_agent_teammate", session=s_new, agent_id="aledgermate01",
                      name="pal-one", tool_use_id="toolu_mate")
    done = ledger_env(fx, "post_agent_async", session=s_new, agent_id="aledgerdone01",
                      name="done", tool_use_id="toolu_done")
    fg = ledger_env(fx, "post_agent_foreground", session=s_new, agent_id="aledgerfg0001",
                    name="fg", tool_use_id="toolu_fg")
    fresh = ledger_env(fx, "post_agent_async", session=s_new, agent_id="aledgerfresh1",
                       name="fresh", tool_use_id="toolu_fresh")
    _write_agent_transcript(agent_transcript_of(fx, s_old, "aledgerwait01"), [
        _tool_use("t1", "Read", _iso(T_L0 + 10)), _tool_result("t1", _iso(T_L0 + 11)),
        _tool_use("t2", "Bash", _iso(t_wait))], mtime=t_wait)
    _write_agent_transcript(agent_transcript_of(fx, s_new, "aledgermate01"), [
        _tool_use("t3", "Bash", _iso(T_L0 + 70)), _tool_result("t3", _iso(T_L0 + 80))],
        mtime=T_L0 + 500)
    fire_ledger(fx, "launch", wait, T_L0)
    fire_ledger(fx, "launch", mate, T_L0 + 60)
    fire_ledger(fx, "launch", done, T_L0 + 120)
    fire_ledger(fx, "stop", ledger_env(fx, "subagent_stop_foreground", session=s_new,
                                       agent_id="aledgerfg0001"), T_L0 + 170)
    fire_ledger(fx, "launch", fg, T_L0 + 180)
    fire_ledger(fx, "launch", fresh, T_L0 + 240)
    fire_ledger(fx, "stop", ledger_env(fx, "subagent_stop", session=s_new,
                                       agent_id="aledgerdone01"), T_L0 + 300)
    p, _out = start_with(fx, "clear", CLEAR_SESSION, goal_transcript(fx, [], name="fresh.jsonl"))
    body = p.read_text(encoding="utf-8")
    sec = agents_section(body)
    order = list(dict.fromkeys(re.findall(r"aledger\w+", sec)))
    assert order == ["aledgerwait01", "aledgerfresh1", "aledgermate01"], (
        f"want the waiting launch first, then the open ones newest first, the stopped and the "
        f"foreground ones out: {sec!r}")
    w = _agent_block(sec, "aledgerwait01")
    for part in ("waiter", "general-purpose", _iso(T_L0), s_old[:8], PROBE_BRIEF, PROBE_CLONE,
                 str(agent_transcript_of(fx, s_old, "aledgerwait01")),
                 f"waiting on Bash since {_iso(t_wait)}"):
        assert part in w, f"{part!r} missing from the waiting agent's lines: {w!r}"
    m = _agent_block(sec, "aledgermate01")
    assert "pal-one" in m and s_new[:8] in m and _iso(T_L0 + 60) in m, m
    assert f"last written {_iso(T_L0 + 500)}" in m and "waiting" not in m, m
    f = _agent_block(sec, "aledgerfresh1")
    assert re.search(r"(?i)no transcript", f), f"the missing transcript is not said: {f!r}"
    assert -1 < body.find("## Agents in flight") < body.find("\ngit branch "), body[:3000]


def test_recall_state_says_an_agent_is_idle_on_a_queued_completion_and_to_rearm_the_watch(fx):
    """bug-487, L427 (1), written by the lead (L418); rewritten 2026-12-01 on fix-487's
    measurement. A background run of an agent finished and Claude Code started no turn for it:
    the PARENT transcript holds a `queue-operation` `enqueue` naming the agent's tool_use in its
    `<tool-use-id>`, with no `remove` after it (the agent's own transcript gains nothing until
    the wake). The agent is shown as `completion queued since <ts>, no turn after it`, so the
    lead sees the stall at recall-state; and a section that lists an open agent tells the lead to
    re-arm `scripts/utilization.py watch` (the /clear of 2026-12-01 left it unarmed for 2 h)."""
    s = "ledgerqueue01"
    t_q = T_L0 + 90
    q = ledger_env(fx, "post_agent_async", session=s, agent_id="aledgerqueue1", name="queued",
                   tool_use_id="toolu_queue")
    _write_agent_transcript(agent_transcript_of(fx, s, "aledgerqueue1"), [
        _tool_use("t1", "Bash", _iso(T_L0 + 50)), _tool_result("t1", _iso(T_L0 + 51)),
        {"type": "assistant", "timestamp": _iso(T_L0 + 60), "isSidechain": True, "message": {
            "role": "assistant", "content": [{"type": "text", "text": "Waiting on the lane."}]}}],
        mtime=T_L0 + 60)
    parent = _projects_dir(fx) / f"{s}.jsonl"
    parent.parent.mkdir(parents=True, exist_ok=True)
    parent.write_text(json.dumps({
        "type": "queue-operation", "operation": "enqueue", "timestamp": _iso(t_q),
        "sessionId": s, "content": ("<task-notification>\n<task-id>bq0487</task-id>\n"
                                    "<tool-use-id>t1</tool-use-id>\n<status>completed</status>\n"
                                    "</task-notification>")}) + "\n", encoding="utf-8")
    fire_ledger(fx, "launch", q, T_L0)
    p, _out = start_with(fx, "clear", CLEAR_SESSION, goal_transcript(fx, [], name="fresh.jsonl"))
    sec = agents_section(p.read_text(encoding="utf-8"))
    b = _agent_block(sec, "aledgerqueue1")
    assert f"completion queued since {_iso(t_q)}, no turn after it" in b, (
        f"bug-487: the parent's unremoved enqueue is not said in the agent's lines: {b!r}")
    assert "scripts/utilization.py watch" in sec, (
        f"bug-487: an open agent is listed and the lead is not told to re-arm the watch: {sec!r}")


# A stand-in for `scripts/utilization.py` (a process boundary: the watch samples `ps`, `vm_stat`
# and git for up to 2 h). It records its argv, holds until the test releases it, prints an
# `ALERTS:` line and exits 3 (a STOP alert). Registered in workflow/test_mock_registry.md (chg-lc).
_FAKE_WATCH = """#!/usr/bin/env python3
import pathlib, sys, time
d = pathlib.Path(__file__).resolve().parent
with open(d / "argv.txt", "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
end = time.time() + 60
while not (d / "release").exists() and time.time() < end:
    time.sleep(0.05)
print("ALERTS: agent probe-agent stopped at a run limit (fake)", flush=True)
sys.exit(3)
"""


@pytest.mark.parametrize("agent_open", [True, False], ids=["agent-open", "no-agent"])
def test_the_post_compaction_hook_arms_the_watch_itself(fx, agent_open):
    """L580 (2): the SessionStart(compact|clear) recall-state entry STARTS the project's
    `scripts/utilization.py watch --interval 300 --until 7200` (detached, `--store` this store)
    when the agents section lists an open agent, and says so ("watch started, pid N, log L")
    instead of telling the lead to re-arm it. A second clear while it runs keeps the one watch
    ("watch running", the same pid, no second start). A1: when it ends on a STOP alert (exit 3)
    the lead's generated UserPromptSubmit entries say the alert's `ALERTS:` text at the next
    prompt, once: the prompt after says nothing of it. With no open agent nothing starts."""
    import os as _os
    scripts = fx.proj / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    (scripts / "utilization.py").write_text(_FAKE_WATCH, encoding="utf-8")
    s = "ledgerwatch01"
    if agent_open:
        fire_ledger(fx, "launch", ledger_env(fx, "post_agent_async", session=s,
                                             agent_id="aledgerwatch1", name="watched",
                                             tool_use_id="toolu_watch"), T_L0)
    rec = fx.root / "agents" / "watch.json"
    pid = None
    try:
        p, _out = start_with(fx, "clear", CLEAR_SESSION,
                             goal_transcript(fx, [], name="fresh.jsonl"))
        if not agent_open:
            assert not rec.exists() and not (scripts / "argv.txt").exists(), (
                "the watch started with no open agent")
            assert "re-arm" not in p.read_text(encoding="utf-8"), "no agent, no watch line"
            return
        sec = agents_section(p.read_text(encoding="utf-8"))
        assert rec.exists(), f"L580 (2): no watch record at {rec}; section: {sec!r}"
        pid = json.loads(rec.read_text(encoding="utf-8"))["pid"]
        assert f"watch started, pid {pid}, log `{fx.root / 'agents' / 'watch.out'}`" in sec, sec
        assert "re-arm the watch now" not in sec, f"the lead is still told to arm it: {sec!r}"
        deadline = time.time() + 20
        while not (scripts / "argv.txt").exists() and time.time() < deadline:
            time.sleep(0.05)
        argv = (scripts / "argv.txt").read_text(encoding="utf-8").split()
        assert argv[:5] == ["watch", "--interval", "300", "--until", "7200"], argv
        assert argv[argv.index("--store") + 1] == str(fx.root), argv
        p2, _ = start_with(fx, "clear", CLEAR_SESSION,
                           goal_transcript(fx, [], name="fresh2.jsonl"))
        sec2 = agents_section(p2.read_text(encoding="utf-8"))
        assert f"watch running, pid {pid}, log" in sec2, sec2
        assert len((scripts / "argv.txt").read_text().splitlines()) == 1, "a second watch started"
        (scripts / "release").write_text("go\n")
        out = fx.root / "agents" / "watch.out"
        deadline = time.time() + 20
        while "utilization watch exit" not in (out.read_text() if out.exists() else "") \
                and time.time() < deadline:
            time.sleep(0.05)
        assert out.read_text().splitlines()[-1] == "utilization watch exit 3", out.read_text()
        alert = fx.root / "agents" / "watch.alert"
        deadline = time.time() + 10
        while not alert.exists() and time.time() < deadline:
            time.sleep(0.05)
        said = prompt(fx, CLEAR_SESSION)
        assert ("rmx watch STOP alert (L580): agent probe-agent stopped at a run limit (fake)"
                in said), f"A1: the STOP alert is not said at the next prompt: {said[-800:]!r}"
        assert not alert.exists(), "A1: the alert is not marked said"
        again = prompt(fx, CLEAR_SESSION)
        assert "STOP alert" not in again, f"A1: the alert is said twice: {again[-800:]!r}"
    finally:
        (scripts / "release").write_text("go\n")
        if pid:
            try:
                _os.kill(pid, 0)
            except ProcessLookupError:
                pass
            else:
                _os.kill(pid, 15)


def test_a_stopped_teammate_stays_listed_idle_and_a_stopped_background_agent_does_not(fx):
    """Lead fold on Q141 (2026-11-30), keeping bug-318 part 3's rule "a teammate stays listed
    with its last state": nothing shows whether SubagentStop fires at a teammate's every idle,
    and a teammate can be resumed by SendMessage, so a stop row does not close a
    `teammate_spawned` launch. Through the generated SubagentStop command: a teammate whose
    newest stop is newer than its transcript's last activity is listed `idle since <stop ts>`;
    a teammate whose transcript moved on after its stop (resumed) shows the transcript's
    activity; a background agent (`async_launched`) with a stop row is not listed.
    db7c1805: any stop row closes the launch, so both teammates vanish."""
    s = "ledgeridle01"
    idle = ledger_env(fx, "post_agent_teammate", session=s, agent_id="aledgeridle01",
                      name="idler", tool_use_id="toolu_idle")
    back = ledger_env(fx, "post_agent_teammate", session=s, agent_id="aledgerback01",
                      name="resumed", tool_use_id="toolu_back")
    bg = ledger_env(fx, "post_agent_async", session=s, agent_id="aledgerbg0001",
                    name="bg", tool_use_id="toolu_bg")
    _write_agent_transcript(agent_transcript_of(fx, s, "aledgeridle01"), [
        _tool_use("t1", "Bash", _iso(T_L0 + 10)), _tool_result("t1", _iso(T_L0 + 20))],
        mtime=T_L0 + 100)
    _write_agent_transcript(agent_transcript_of(fx, s, "aledgerback01"), [
        _tool_use("t2", "Bash", _iso(T_L0 + 10)), _tool_result("t2", _iso(T_L0 + 20)),
        _tool_use("t3", "Read", _iso(T_L0 + 300))], mtime=T_L0 + 300)
    for i, env in enumerate((idle, back, bg)):
        fire_ledger(fx, "launch", env, T_L0 + i)
    for aid in ("aledgeridle01", "aledgerback01", "aledgerbg0001"):
        fire_ledger(fx, "stop", ledger_env(fx, "subagent_stop", session=s, agent_id=aid),
                    T_L0 + 200)
    p, _out = start_with(fx, "clear", CLEAR_SESSION, goal_transcript(fx, [], name="fresh.jsonl"))
    sec = agents_section(p.read_text(encoding="utf-8"))
    assert "aledgerbg0001" not in sec, f"a stopped background agent is listed: {sec!r}"
    i = _agent_block(sec, "aledgeridle01")
    assert f"idle since {_iso(T_L0 + 200)}" in i, f"the idle teammate's stop is not said: {i!r}"
    b = _agent_block(sec, "aledgerback01")
    assert f"waiting on Read since {_iso(T_L0 + 300)}" in b and "idle since" not in b, (
        f"a teammate resumed after its stop does not show its transcript's activity: {b!r}")


def test_the_ledger_joins_the_save_states_transcript_parse_by_agent_id(fx):
    """Q141 / L367 (#build item 3): agents the save-state's transcript parse found (bug-318
    part 3, launched before the ledger existed) still show, joined by agent id: the parse's
    running agent with no ledger row is listed after the ledger's own; a second background agent
    of the parse that has a ledger stop row is not listed; the parse's idle teammate has a stop
    row and STAYS listed (lead fold, 2026-11-30: a stop does not close a teammate, it can be
    resumed). HEAD: the ledger is never read. db7c1805: the teammate's stop drops it."""
    tr = goal_transcript(fx, agents_transcript() + [
        _launch("toolu_run2", "2026-11-25T08:11:00.000Z", "probe the second lane"),
        _launched("toolu_run2", "2026-11-25T08:11:01.000Z", "arun00002")], name="agents.jsonl")
    r = h.run_rmx(["save-state", "-s", SESSION, "--transcript", str(tr), "--no-promote",
                   "--no-sync", "--no-lint"], root=fx.root, RMX_HOME=str(fx.home))
    assert r.returncode == 0, (r.stdout + r.stderr)[-800:]
    fire_ledger(fx, "launch", ledger_env(fx, "post_agent_async", session=SESSION,
                                         agent_id="aledgernew001", name="newer"), T_L0)
    for aid in ("aidle-mate-01", "arun00002"):
        fire_ledger(fx, "stop", ledger_env(fx, "subagent_stop", session=SESSION, agent_id=aid),
                    T_L0 + 10)
    p, _out = start_with(fx, "compact", SESSION, tr)
    sec = agents_section(p.read_text(encoding="utf-8"))
    run = [ln for ln in sec.splitlines() if "arun00001" in ln]
    assert len(run) == 1 and RUN_D in run[0], f"the parse's running agent is gone: {sec!r}"
    assert "arun00002" not in sec, f"a stopped background agent is listed from the parse: {sec!r}"
    idle = [ln for ln in sec.splitlines() if "aidle-mate-01" in ln]
    assert len(idle) == 1 and "idle" in idle[0].replace("idle-mate", ""), (
        f"the parse's idle teammate was dropped by its stop row: {sec!r}")
    assert -1 < sec.find("aledgernew001") < sec.find("arun00001"), sec


def test_a_waiting_agent_is_listed_ahead_of_newer_idle_teammates(fx):
    """bsd-0900 S1 (bug-405), bsd's probe: a teammate stalled 6 h ago (its transcript ends in a
    call with no result, bug-396's sign, and no stop row), then 14 teammates launched after it,
    each stopped (idle; a teammate stays listed for the ledger's 7 days). The section lists the
    stalled one first, `waiting on Bash since <ts>`, then the idle ones newest first, and counts
    the oldest idle ones it cuts. Through the generated entries for the stalled teammate and the
    first idle one; the other 13 are copies of the producers' rows.
    4cb2d13a: the newest 12 by launch time are listed and the stalled one is cut ("+3 older
    open launch(es) not listed")."""
    s = "ledgerstal01"
    stall = ledger_env(fx, "post_agent_teammate", session=s, agent_id="aledgerstall1",
                       name="stalled", tool_use_id="toolu_stall")
    _write_agent_transcript(agent_transcript_of(fx, s, "aledgerstall1"), [
        _tool_use("t1", "Read", _iso(T_L0 + 5)), _tool_result("t1", _iso(T_L0 + 6)),
        _tool_use("t2", "Bash", _iso(T_L0 + 10))], mtime=T_L0 + 10)
    fire_ledger(fx, "launch", stall, T_L0)
    fire_ledger(fx, "launch", ledger_env(fx, "post_agent_teammate", session=s,
                                         agent_id="aledgeridle00", name="idle-00",
                                         tool_use_id="toolu_idle00"), T_L0 + 6 * 3600)
    fire_ledger(fx, "stop", ledger_env(fx, "subagent_stop", session=s, agent_id="aledgeridle00"),
                T_L0 + 6 * 3600 + 100)
    launch, stop = ledger_rows(fx)[1:3]
    with ledger_file(fx).open("a", encoding="utf-8") as fh:   # 13 more teammates, idle
        for i in range(1, 14):
            aid = f"aledgeridle{i:02d}"
            at = str(agent_transcript_of(fx, s, aid))
            fh.write(json.dumps(dict(launch, ts=T_L0 + 6 * 3600 + 60 * i, agent_id=aid,
                                     name=f"idle-{i:02d}", agent_transcript=at,
                                     tool_use_id=f"toolu_idle{i:02d}")) + "\n")
            fh.write(json.dumps(dict(stop, ts=T_L0 + 6 * 3600 + 60 * i + 100, agent_id=aid,
                                     agent_transcript=at)) + "\n")
    p, _out = start_with(fx, "clear", CLEAR_SESSION, goal_transcript(fx, [], name="fresh.jsonl"))
    sec = agents_section(p.read_text(encoding="utf-8"))
    w = _agent_block(sec, "aledgerstall1")
    assert f"waiting on Bash since {_iso(T_L0 + 10)}" in w, w
    order = list(dict.fromkeys(re.findall(r"aledger\w+", sec)))
    k = len(order) - 1
    assert order == ["aledgerstall1"] + [f"aledgeridle{i:02d}" for i in range(13, 13 - k, -1)], (
        f"want the waiting teammate first, then the idle ones newest first: {order}")
    assert re.search(rf"\+{14 - k} older open launch", sec), f"the cut is not said: {sec!r}"


def test_ledger_agents_are_capped_newest_first_within_the_section_budget(fx):
    """Q141 / L367 (#build item 3: keep the section's output budget): 40 open launches with
    long descriptions. The section stays within `handoff.AGENTS_SECTION_MAX_BYTES`, lists a
    newest-first run of them and states how many older ones are not listed.
    HEAD: no ledger in the report (and no budget constant)."""
    from refmatrix.handoff import AGENTS_SECTION_MAX_BYTES
    fire_ledger(fx, "launch", ledger_env(fx, "post_agent_async", agent_id="alot0000"), T_L0)
    first = ledger_rows(fx)[0]
    with ledger_file(fx).open("a", encoding="utf-8") as fh:   # 39 more of the producer's rows
        for i in range(1, 40):
            aid = f"alot{i:04d}"
            fh.write(json.dumps(dict(first, ts=T_L0 + i, agent_id=aid,
                                     agent_transcript=str(agent_transcript_of(
                                         fx, first["parent_session"], aid)),
                                     tool_use_id=f"toolu_lot{i:04d}",
                                     description=f"lane agent {i:02d} " + "quasar " * 30))
                     + "\n")
    p, _out = start_with(fx, "clear", CLEAR_SESSION, goal_transcript(fx, [], name="fresh.jsonl"))
    sec = agents_section(p.read_text(encoding="utf-8"))
    n = len(sec.encode("utf-8"))
    assert n <= AGENTS_SECTION_MAX_BYTES, f"the section is {n} B > {AGENTS_SECTION_MAX_BYTES}"
    listed = list(dict.fromkeys(re.findall(r"alot(\d{4})", sec)))
    k = len(listed)
    assert k >= 5 and listed == [f"{i:04d}" for i in range(39, 39 - k, -1)], listed
    assert re.search(rf"\+{40 - k} older", sec), f"the cut is not stated: {sec[-500:]!r}"


# ---- L287 (3): the project's recall checks ride the anomalies -----------------------------------
#
# The user, 2026-11-26: "we need the pop current at compaction". Every regular file of
# `<project>/.claude/recall-checks/` is a check; `rmx recall-state` (so the verb and the compact
# handoff file) adds each non-empty stdout line as `<name>: <line>`, and every failure as one
# `recall check <name> ...` line, never a skip. Brief: workflow/agents/fix-recall-checks.md.

RC_TIMEOUT_KNOB = "RMX_RECALL_CHECK_TIMEOUT_S"    # rule 6: test-sized knobs, never a real 3 s wait
RC_BUDGET_KNOB = "RMX_RECALL_CHECKS_BUDGET_S"
RC_SH = "#!/bin/sh\n"
RC_SLOW = RC_SH + "sleep 5\necho late\n"          # a mutant that ignores the timeout says `late`
RC_DRIFT = "POP behind red-x: /Volumes/littlebig/x task-x 1234abcd 5m \"x\""

RC_MARK = RC_SH + "touch .rc-gated-ran\necho ran\n"   # proves a gated check never ran

RECALL_CHECK_CASES = [
    pytest.param({"drift": (RC_SH + f"echo '{RC_DRIFT}'\necho\n"
                            "[ -f .claude/recall-checks/drift ] && echo 'ran at the project root'\n",
                            0o755)},
                 {}, [f"drift: {RC_DRIFT}", "drift: ran at the project root"], "listed",
                 id="two-lines"),
    pytest.param({"clean": (RC_SH + "touch .rc-clean-ran\n", 0o755)}, {}, [], "listed", id="clean"),
    pytest.param({"failing": (RC_SH + "echo 'no POP here' >&2\nexit 3\n", 0o755)}, {},
                 ["recall check failing failed: exit 3: no POP here"], "listed", id="failing"),
    pytest.param({"slow": (RC_SLOW, 0o755)}, {RC_TIMEOUT_KNOB: "0.3"},
                 ["recall check slow failed: timed out after 0.3 s"], "listed", id="timeout"),
    pytest.param({"a-slow": (RC_SLOW, 0o755), "b-next": (RC_SH + "echo next\n", 0o755)},
                 {RC_BUDGET_KNOB: "0.3"},
                 ["recall check a-slow failed: timed out: the 0.3 s recall-check budget ran out",
                  "recall check b-next not run: the 0.3 s recall-check budget was spent"],
                 "listed", id="budget"),
    pytest.param({"plain": ("echo never\n", 0o644)}, {},
                 ["recall check plain failed: not executable"], "listed", id="not-executable"),
    pytest.param({"long": (RC_SH + "printf '%0400d\\n' 0\n"
                           "i=1; while [ $i -lt 25 ]; do echo \"line $i\"; i=$((i+1)); done\n",
                           0o755)},
                 {}, ["long: " + "0" * 299 + "…", *[f"long: line {i}" for i in range(1, 20)],
                      "long: 5 more lines"], "listed", id="caps"),
    pytest.param(None, {}, [], "unlisted", id="no-dir"),
    # The allow gate (lead follow-up, 2026-11-26): a repo's committed executables run only in
    # a project the user listed in <user_home()>/recall-checks.allow.
    pytest.param({"marker": (RC_MARK, 0o755), "other": (RC_SH + "echo other\n", 0o755)}, {},
                 ["recall checks: 2 present, not run: {root} is not in {allow}"], "unlisted",
                 id="not-listed"),
    pytest.param({"marker": (RC_MARK, 0o755)}, {},
                 ["recall checks: 1 present, not run: {root} is not in {allow}"], "missing",
                 id="allow-missing"),
    pytest.param({"marker": (RC_MARK, 0o755)}, {},
                 ["recall checks: 1 present, not run: cannot read {allow}: IsADirectoryError: "
                  "Is a directory"], "unreadable", id="allow-unreadable"),
    pytest.param({"vialink": (RC_SH + "echo 'ran through the link'\n", 0o755)}, {},
                 ["vialink: ran through the link"], "symlink", id="symlinked-root"),
]


def _check_lines(anomalies, names) -> "list[str]":
    """The anomalies a recall check produced: `<name>: ...` for a check of the case, or a
    `recall check ...` line."""
    return [a for a in anomalies
            if a.startswith("recall check") or any(a.startswith(f"{n}: ") for n in names)]


def _text_anomalies(text: str) -> "list[str]":
    m = re.search(r"(?m)^anomalies\n((?:  ! .*\n)+)", text)
    return [ln[4:] for ln in m.group(1).splitlines()] if m else []


@pytest.mark.parametrize("checks,knobs,want,allow", RECALL_CHECK_CASES)
def test_recall_checks_ride_the_anomalies_of_recall_state_the_verb_and_the_handoff(
        fx, monkeypatch, checks, knobs, want, allow):
    """L287 (3). Through the entry points: `rmx recall-state` (a real child on the sandbox
    store), the `recall_state` verb (what `rmx_recall_state` adapts) and, for the drift case,
    the SessionStart(compact) handoff file the next instance reads first. Every case fails at
    the base `f692f3f5` except `no-dir`, an absence: it is seen failing under the mutant that
    reads a missing directory as an error. `clean` proves its check RAN and said nothing (a
    clean check costs 0 B).

    `allow` is the user-level allow file (`<RMX_HOME>/recall-checks.allow`): `listed` names the
    project (with a comment and a blank line), `unlisted` names another path, `missing` has
    none, `unreadable` is a directory, `symlinked-root` lists the REAL path and reaches the
    store through a symlink. At `d6130f9c` (no gate) not-listed, allow-missing and
    allow-unreadable fail: the marker check runs. listed and symlinked-root pass there by
    design (the gate adds no line for them); each is seen failing under its own mutant (the
    gate never allows; the root compared unresolved)."""
    from refmatrix import verbs
    names = sorted(checks or {})
    root, allow_file = fx.root, fx.home / "recall-checks.allow"
    if allow == "listed":
        allow_file.write_text(f"# the projects whose recall checks may run\n\n{fx.proj}\n")
    elif allow == "unlisted":
        allow_file.write_text(f"# {fx.proj}\n{fx.base / 'elsewhere'}\n")
    elif allow == "unreadable":
        allow_file.mkdir()
    elif allow == "symlink":
        link = fx.base / "plink"
        link.symlink_to(fx.proj, target_is_directory=True)
        root = link / ".refmatrix"
        allow_file.write_text(f"{fx.proj.resolve()}\n")
    else:
        assert allow == "missing" and not allow_file.exists()
    want = [w.format(root=fx.proj.resolve(), allow=allow_file) for w in want]
    if checks is not None:
        d = fx.proj.joinpath(".claude", "recall-checks")
        d.mkdir(parents=True)
        for name, (body, mode) in checks.items():
            (d / name).write_text(body, encoding="utf-8")
            os.chmod(d / name, mode)
    text = h.run_rmx(["recall-state", "--session", SESSION], root=root,
                     RMX_HOME=str(fx.home), **knobs)
    assert text.returncode == 0, text.stderr[-800:]
    got_cli = _check_lines(_text_anomalies(text.stdout), names)
    assert got_cli == want, f"rmx recall-state anomalies: {got_cli!r}\n{text.stdout[:1500]}"
    if checks is not None and "clean" in checks:
        assert (fx.proj / ".rc-clean-ran").exists(), "the clean check never ran"
    monkeypatch.setenv("RMX_HOME", str(fx.home))
    for k, v in knobs.items():
        monkeypatch.setenv(k, v)
    rep = verbs.recall_state(root, session=SESSION)
    assert _check_lines(rep["anomalies"], names) == want, rep["anomalies"]
    if allow in ("unlisted", "missing", "unreadable") and checks is not None:
        assert not (fx.proj / ".rc-gated-ran").exists(), "a check ran in an unlisted project"
    if checks is not None and "drift" in checks:
        p, _out = written_handoff(fx, "compact", SESSION)
        got_file = _check_lines(_text_anomalies(p.read_text(encoding="utf-8")), names)
        assert got_file == want, f"the compact handoff file's anomalies: {got_file!r}"


# ==== task 1k (POP row 1k; L393-L397): compaction gets the whole save-state and recall-state =====
#
# Spec: `workflow/plans/task-1k-compaction-save-state.md` (approved, L397), AC-1..AC-14. RED by
# red-1k; GREEN never changes these tests. Every test fails at base `544f9c30` for the reason its
# docstring names (`workflow/implementation_summaries/task-1k-red-notes.md` has each E line).
#
# R0-c (2026-11-30, Claude Code 2.1.333, lane slot rmxtest1, `claude -p --setting-sources project`
# in a throwaway project whose only hooks copied each stdin raw): `resume` (`--resume <sid>`),
# `compact` (`--resume <sid> "/compact"`) and `clear` (`--resume <sid> "/clear"`) all fire
# headless. The envelopes are committed in `tests/fixtures/handoff_envelopes/`, ids and paths
# replaced, every key kept:
# - SessionStart `resume` carries `context_tokens`, `seconds_since_last_response`,
#   `prompt_cache_likely_expired`, `estimated_cache_write_usd`; `compact` carries `model` and
#   `prompt_id`; `clear` and `startup` carry only the five common keys;
# - the manual PreCompact has `custom_instructions: null` (not "");
# - `assistant_usage_row.json` is the newest main-chain assistant row before the boundary
#   (content replaced): its usage sum 18,322 trailed the boundary's `preTokens` 18,327.
#
# THE CONTRACT THESE TESTS PIN FOR GREEN where the spec names no text (said in the notes'
# `spec issues:` line):
# - a counted row (D2 `precompact-bridge`, D4 `nudge-off`, AC-6 `nudge`) is a row of
#   `<store>/hook_failures.jsonl` whose `hook` or `stderr` holds the name as a word;
# - the handoffs-ledger cause (D2) is a `<store>/handoffs/ledger.jsonl` row whose `event` names
#   the bridge and which has a non-empty `cause`;
# - the D9 blocks are found by their first line: 1 `recall-state · session`, 2 `active goal` or
#   the status file's `{#active-goal}`, 3 `## Agents in flight`, 4 `git branch `, 5 `daemon ` and
#   `hub `, 6 `memory bridge`, 7 `anomalies`, 8 the save-state body, 9 the `--pack` header
#   `# rmx recall · `, 10 `focus · N events`, 11 `STM digest`;
# - an agent row (D9 3) says `N commit(s)`, `N dirty` (or `clean`), `<branch>@<tip>` and its
#   class word `DONE` / `PARTIAL` / `NOT-STARTED` / `LIVE`.

ENV_DIR = Path(__file__).resolve().parent / "fixtures" / "handoff_envelopes"
OPUS = "claude-opus-5-5"
PCT_KNOB = "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE"
T_PCT70 = 583_100               # floor(0.85 x 70/100 x (1,000,000 - 20,000)), D4
P_BAND = (681_763, 691_285)     # the observed last-usage .. preTokens band at pct 70 (evidence #point)
T_NOPCT = 850_000               # floor(0.85 x 1,000,000), D4 / L396 (1)
NUDGE_MAX = 512                 # D3 / D6: the `compaction_nudge` channel
POINTER_1K_MAX = 9_000          # D10
GOAL_MAX = 8_000                # D9 2
HANDOFF_GOAL = "land the 1k handoff with every recall leg"
GOAL_BLOCK = (
    "## Active goal {#active-goal}\n\n"
    f"**`/goal {HANDOFF_GOAL}`** (set 2026-11-30T07:53Z, this session). Restore by re-issuing "
    f"`/goal {HANDOFF_GOAL}`. {{#active-goal-body}}\n\n"
    "**Scope:** GOAL-SCOPE-1K the queue rows 1k, R and the mod start. {#scope}\n\n"
    "**Position.** GOAL-POSITION-1K red-1k writing the tests; GREEN next. {#position}\n")
AFTER_GOAL = "## Next section {#next}\n\nNOT-THE-GOAL-1K this paragraph is outside the block.\n"
USAGE_ROW = json.loads((ENV_DIR / "assistant_usage_row.json").read_text(encoding="utf-8"))


def real_env(fx: Fx, name: str, session: str, *, transcript: "Path | str | None" = None,
             **extra) -> dict:
    """A recorded envelope (R0-c) with its session, cwd and transcript moved into the sandbox;
    every other key as Claude Code sent it."""
    env = json.loads((ENV_DIR / f"{name}.json").read_text(encoding="utf-8"))
    env.update(session_id=session, cwd=str(fx.proj),
               transcript_path=str(transcript if transcript is not None else fx.transcript))
    env.update(extra)
    return env


def usage_row(n: int, *, model: str = OPUS, ts: str = "2026-11-30T22:47:45.779Z") -> dict:
    """The recorded assistant row with its usage summing to `n` (input + cache creation + cache
    read, evidence #usage), iterations and cache split kept consistent."""
    r = json.loads(json.dumps(USAGE_ROW))
    inp, cc = 2, 1_000
    cr = n - inp - cc
    u = r["message"]["usage"]
    for d in (u, u["iterations"][0]):
        d.update(input_tokens=inp, cache_creation_input_tokens=cc, cache_read_input_tokens=cr)
        d["cache_creation"]["ephemeral_1h_input_tokens"] = cc
    r["message"]["model"] = model
    r["requestedModel"] = model
    r.update(timestamp=ts, sessionId=SESSION, uuid=f"u1k-{n}-{ts}")
    return r


def synthetic_row(ts: str = "2026-11-30T22:48:00.000Z") -> dict:
    """A `<synthetic>` assistant row (Claude Code's own, usage all zero): never the usage."""
    r = usage_row(10_000, ts=ts)
    r["message"]["model"] = "<synthetic>"
    r.pop("requestedModel", None)
    for d in (r["message"]["usage"], r["message"]["usage"]["iterations"][0]):
        d.update(input_tokens=0, cache_creation_input_tokens=0, cache_read_input_tokens=0)
    return r


def tool_result_row(ts: str = "2026-11-30T22:47:50.000Z") -> dict:
    return _rec("user", ts, [{"type": "tool_result", "tool_use_id": "toolu_01PROBE1K", "content":
                              "probe1k"}])


def usage_transcript(fx: Fx, n: int, *, model: str = OPUS, name: str = "usage.jsonl") -> Path:
    """A lead transcript whose newest main-chain usage sums to `n`: an older smaller row, the
    row, a tool result and a `<synthetic>` row after it (the reader must skip both)."""
    recs = [usage_row(1_000, model=model, ts="2026-11-30T22:40:00.000Z"),
            usage_row(n, model=model), tool_result_row(), synthetic_row()]
    return goal_transcript(fx, recs, name=name)


def nudge_cmd(fx: Fx, event: str) -> str:
    """The ONE generated `rmx handoff nudge` command of `event` (D3). Fails (the RED line) when
    the generator renders none."""
    return h.generated_cmd(fx.root, event, "handoff nudge")


def run_nudge(fx: Fx, event: str, env: dict, *, pct: "str | None" = "70"
              ) -> subprocess.CompletedProcess:
    r = h.run_hook_bytes(nudge_cmd(fx, event), root=fx.root, envelope=env,
                         RMX_HOME=str(fx.home), **{PCT_KNOB: pct})
    assert r.returncode == 0, (event, r.returncode, r.stderr.decode()[-600:])
    return r


def nudge_lines(r: subprocess.CompletedProcess) -> "list[str]":
    """The nudge lines a hook delivered: `hookSpecificOutput.additionalContext` when stdout is
    JSON, else stdout; a nudge line names `/save-state`."""
    out = r.stdout.decode("utf-8", "replace")
    text = out
    try:
        j = json.loads(out) if out.strip() else None
    except ValueError:
        j = None
    if isinstance(j, dict):
        text = str((j.get("hookSpecificOutput") or {}).get("additionalContext") or "")
    return [ln for ln in text.splitlines() if "/save-state" in ln]


def nudge_at(fx: Fx, event: str, n: int, *, pct: "str | None" = "70", model: str = OPUS,
             session: str = SESSION, **extra) -> "list[str]":
    tr = usage_transcript(fx, n, model=model, name=f"usage-{n}-{model}.jsonl")
    name = "post_tool_use_bash" if event == "PostToolUse" else "user_prompt_submit"
    return nudge_lines(run_nudge(fx, event, real_env(fx, name, session, transcript=tr, **extra),
                                 pct=pct))


def counted_rows(root: Path, name: str) -> "list[dict]":
    """`<store>/hook_failures.jsonl` rows naming `name` as a word in `hook` or `stderr`."""
    p = Path(root) / "hook_failures.jsonl"
    rows = h.jsonl(p) if p.exists() else []
    pat = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
    return [r for r in rows if pat.search(f"{r.get('hook', '')} {r.get('stderr', '')}")]


def handoff_ledger(root: Path) -> "list[dict]":
    p = Path(root) / "handoffs" / "ledger.jsonl"
    return h.jsonl(p) if p.exists() else []


def numbers_in(line: str) -> "list[int]":
    return [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\d|\d", line)]


def wait_until(pred, deadline_s: float, step: float = 0.5):
    """Poll `pred` until truthy or the deadline; returns the last value (a real job, never a
    production timeout sat out)."""
    import time as _time
    end = _time.monotonic() + deadline_s
    while True:
        v = pred()
        if v or _time.monotonic() >= end:
            return v
        _time.sleep(step)


def memory_row(fx_root: Path, home: Path, name: str) -> bool:
    g = h.run_rmx(["memory", "get", name], root=fx_root, RMX_HOME=str(home))
    return g.returncode == 0 and name in g.stdout


def ingest_jobs(root: Path) -> "list[dict]":
    from refmatrix import daemon as daemon_mod
    r = daemon_mod.call(root, "ingest_gmd_status", {}, timeout=10, retries=0)
    assert r.get("ok"), r
    return list((r.get("result") or {}).get("jobs") or [])


def instruction_ok(out: str) -> None:
    """C1's instruction contract (R2) and nothing about the bridge: stdout stays the summary
    instruction alone (D1, D2: the bridge's outcome goes to stderr and the ledgers)."""
    low = out.lower()
    assert out.strip(), "no instruction printed"
    assert len(out.encode()) <= 1000 and len(out.strip().splitlines()) <= 3, out
    for phrase in ("one line", "authoritative", "do not restate"):
        assert phrase in low, (phrase, out)
    for word in ("bridge", "ingest", "daemon", "job"):
        assert word not in low, f"D1/D2: the instruction carries bridge text ({word!r}): {out!r}"


# ---- AC-1 / AC-2 / AC-3: PreCompact starts the bridge as a detached job ------------------------


def test_precompact_starts_the_bridge_after_the_save_and_prints_the_exact_instruction(fx):
    """AC-1 (mutation: `--no-sync` restored): with a real sandbox daemon, the recorded manual
    PreCompact (`custom_instructions: null`) prints only the instruction, exits 0, and the
    bridge it starts after the save makes the new `savestate_<session>` a memory row (the job
    reads the memory dir after the save wrote the file). HEAD: `--no-sync`, so no bridge runs
    and the save-state never becomes a row."""
    with h.SandboxDaemon(fx.root, RMX_HOME=str(fx.home)):
        assert not memory_row(fx.root, fx.home, f"savestate_{SESSION}")
        res = fire(fx, "PreCompact", "manual", real_env(fx, "pre_compact_manual", SESSION))
        printing = _printing(res)
        assert len(printing) == 1, [s.after_env(c)[:70] for c, _r in printing]
        _c, r = printing[0]
        assert r.returncode == 0, r.stderr.decode()[-600:]
        instruction_ok(r.stdout.decode("utf-8"))
        assert savestates_of(fx, SESSION), "R1: no save-state file"
        got = wait_until(lambda: memory_row(fx.root, fx.home, f"savestate_{SESSION}"), 90)
        assert got, (f"AC-1: savestate_{SESSION} never became a memory row: PreCompact started "
                     f"no bridge job; jobs: {ingest_jobs(fx.root)}")


def _held_fx() -> "tuple[object, Fx]":
    """A `_PingOnlyDaemon` holding the writer (the registered held-writer simulation) with an
    Fx view of its tree: project = the daemon's base, the save-state fixture and a ring."""
    from tests.test_hook_install_and_promote import _PingOnlyDaemon
    d = _PingOnlyDaemon(seeded=True)
    f = Fx.__new__(Fx)
    f.base, f.proj, f.root = d.base, d.root.parent, d.root
    f.home = d.base / "g" / ".refmatrix"
    f.memdir = s.memdir_of(f.proj)
    f.transcript = d.base / "t.jsonl"
    f.transcript.write_text("")
    s._init_store(f.home, partition="global")
    s.copy_memdir(f.proj, include={"savestate_fx01"})
    s.seed_ring(d.root, session=SESSION, n=4)
    return d, f


@pytest.mark.parametrize("how", ["daemon-stopped", "writer-held"])
def test_a_refused_bridge_start_is_loud_counted_and_pointed_at(fx, how):
    """AC-2 (mutations: the refusal swallowed; a synchronous bridge): the bridge start is
    refused (no daemon; a daemon that holds the writer, `RMX_DETACH_WAIT_S=1` and the save's
    budget test-sized). PreCompact still prints exactly the instruction and exits 0, inside the
    subprocess's 60 s deadline; stderr has one cause line naming the bridge; one
    `precompact-bridge` row is counted; the handoffs ledger carries the cause; and (no daemon)
    the next `compact` pointer has one line naming the bridge's cause. HEAD: `--no-sync`: no
    start is tried, so nothing is said or counted."""
    d = None
    f = fx
    if how == "writer-held":
        d, f = _held_fx()
    try:
        entry, n = precompact_save_entry(f.root)
        cmd = entry["command"].replace(f"--timeout {n}", "--timeout 2")
        r = h.run_hook_bytes(cmd, root=f.root, envelope=real_env(f, "pre_compact_manual", SESSION),
                             RMX_HOME=str(f.home), RMX_DETACH_WAIT_S="1", timeout=60)
        out, err = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        assert r.returncode == 0, (r.returncode, err[-800:])
        instruction_ok(out)
        cause = [ln for ln in err.splitlines() if re.search(r"(?i)bridge", ln)]
        assert len(cause) == 1, f"D2: want one stderr cause line naming the bridge: {err[-1200:]!r}"
        rows = counted_rows(f.root, "precompact-bridge")
        assert len(rows) == 1, f"D2: want one counted precompact-bridge row: {rows}"
        led = [x for x in handoff_ledger(f.root)
               if "bridge" in str(x.get("event", "")) and str(x.get("cause") or "").strip()]
        assert len(led) == 1, f"D2: the handoffs ledger has no bridge cause: {handoff_ledger(f.root)}"
        if how == "daemon-stopped":
            ptr = stdout_of(fire(f, "SessionStart", "compact",
                                 real_env(f, "session_start_compact", SESSION)))
            said = [ln for ln in ptr.splitlines() if re.search(r"(?i)bridge", ln)]
            assert len(said) == 1, f"D2: the compact pointer does not name the bridge cause: {ptr!r}"
    finally:
        if d is not None:
            d.close()


def test_subagent_precompact_starts_no_bridge_job_and_prints_nothing(fx):
    """AC-3: a subagent's compaction (the recorded PreCompact plus `agent_id`/`agent_type`) starts
    no bridge job and prints nothing; the lead's PreCompact right after it starts one (the
    positive control, so "no job" is not "no bridge at all"). HEAD: the subagent half holds;
    the control fails: no PreCompact starts a job (`--no-sync`)."""
    with h.SandboxDaemon(fx.root, RMX_HOME=str(fx.home)):
        res = fire(fx, "PreCompact", "manual",
                   real_env(fx, "pre_compact_manual", SESSION, **SUBAGENT))
        assert not stdout_of(res).strip(), f"AC-3: a subagent's PreCompact printed: {stdout_of(res)!r}"
        assert ingest_jobs(fx.root) == [], "AC-3: a subagent's PreCompact started a bridge job"
        fire(fx, "PreCompact", "manual", real_env(fx, "pre_compact_manual", SESSION))
        jobs = wait_until(lambda: ingest_jobs(fx.root), 30)
        assert jobs, "AC-3 control: the lead's PreCompact started no bridge job"


# ---- AC-4 .. AC-7: the early save-state nudge ---------------------------------------------------


def test_nudge_fires_once_per_crossing_and_again_after_precompact(fx):
    """AC-4 (mutation: no `.nudged` write): on the recorded PostToolUse and UserPromptSubmit
    envelopes with a real-shape usage row (pct 70, so T = 583,100): below T nothing; above T
    one line, then nothing on either event; after the lead's PreCompact, one line again.
    HEAD: no generated `handoff nudge` command."""
    below = usage_transcript(fx, 500_000, name="below.jsonl")
    above = usage_transcript(fx, 600_000, name="above.jsonl")
    post = lambda tr: nudge_lines(run_nudge(fx, "PostToolUse",                      # noqa: E731
                                            real_env(fx, "post_tool_use_bash", SESSION, transcript=tr)))
    sub = lambda tr: nudge_lines(run_nudge(fx, "UserPromptSubmit",                   # noqa: E731
                                           real_env(fx, "user_prompt_submit", SESSION, transcript=tr)))
    assert post(below) == [] and sub(below) == [], "below T: no line"
    first = post(above)
    assert len(first) == 1, f"AC-4: want one line on the crossing: {first}"
    assert sub(above) == [] and post(above) == [], "AC-4: the nudge repeated in one crossing"
    fire(fx, "PreCompact", "manual", real_env(fx, "pre_compact_manual", SESSION, transcript=above))
    again = sub(above)
    assert len(again) == 1, f"AC-4: no line after PreCompact reset the crossing: {again}"


@pytest.mark.parametrize("case", ["pct70", "no-pct", "unknown-model"])
def test_nudge_threshold_follows_the_override_the_window_table_or_stays_off(fx, case):
    """AC-5 (mutations: the override ignored; a guessed window). pct 70 + `claude-opus-5-5`: the
    line at usage 600,000 names N and a point P inside the observed 681,763-691,285 band; no
    override: T = 850,000, a line at 850,000 and none at 849,999; an unknown model: no line at
    900,000, and one `nudge-off` row for the session however many calls. HEAD: no generated
    `handoff nudge` command."""
    if case == "pct70":
        lines = nudge_at(fx, "PostToolUse", 600_000, pct="70")
        assert len(lines) == 1, lines
        nums = numbers_in(lines[0])
        assert 600_000 in nums, f"D6: the line does not name N: {lines[0]!r}"
        assert any(P_BAND[0] <= x <= P_BAND[1] for x in nums), (
            f"D4: no point P in {P_BAND} in {lines[0]!r}")
    elif case == "no-pct":
        assert nudge_at(fx, "PostToolUse", T_NOPCT - 1, pct=None) == [], "fired below 850,000"
        lines = nudge_at(fx, "PostToolUse", T_NOPCT, pct=None)
        assert len(lines) == 1, f"L396 (1): no line at 850,000 without the override: {lines}"
    else:
        for event in ("PostToolUse", "UserPromptSubmit", "PostToolUse"):
            assert nudge_at(fx, event, 900_000, model="claude-unknown-9") == []
        rows = counted_rows(fx.root, "nudge-off")
        assert len(rows) == 1, f"D4: want one nudge-off row per session: {rows}"


@pytest.mark.parametrize("case", ["agent_id", "garbage"])
def test_nudge_never_fires_for_a_subagent_or_an_unreadable_transcript(fx, case):
    """AC-6: a call with `agent_id` (above T) gives no line and writes no marker: the lead's call
    after it still gets its line. A garbage transcript: no line, exit 0, one `nudge` row (a
    missing one is the next test's, bug-599). HEAD: no generated `handoff nudge` command."""
    if case == "agent_id":
        assert nudge_at(fx, "PostToolUse", 600_000, **SUBAGENT) == []
        lines = nudge_at(fx, "PostToolUse", 600_000)
        assert len(lines) == 1, f"AC-6: the subagent's call marked the lead nudged: {lines}"
        return
    tr = fx.base / "nope.jsonl"
    if case == "garbage":
        tr.write_bytes(b"\x00\xff not json {\n" + json.dumps(usage_row(900_000))[:40].encode())
    r = run_nudge(fx, "PostToolUse", real_env(fx, "post_tool_use_bash", SESSION, transcript=tr))
    assert nudge_lines(r) == [], r.stdout[:300]
    rows = counted_rows(fx.root, "nudge")
    assert len(rows) == 1, f"AC-6: want one nudge row for a {case} transcript: {rows}"


@pytest.mark.parametrize("state", ["before-first-read", "after-a-read"])
def test_nudge_missing_transcript_is_a_failure_only_after_the_first_read(fx, state):
    """bug-599 (2026-12-06, sessions 8ff1cca5 and 14886357): a session's first UserPromptSubmit
    fires before Claude Code writes its transcript. Missing before the session's first read (no
    `.point` marker): no rows yet, so no line, exit 0, no `nudge` row and no marker. Missing
    after a read (a call below T wrote `.point`): a failure, one `nudge` row, as AC-6 had it."""
    point = fx.root / "handoffs" / f"{SESSION}.point"
    if state == "after-a-read":
        tr = usage_transcript(fx, 500_000, name="read-once.jsonl")
        r = run_nudge(fx, "UserPromptSubmit", real_env(fx, "user_prompt_submit", SESSION,
                                                       transcript=tr))
        assert nudge_lines(r) == [] and counted_rows(fx.root, "nudge") == [], r.stderr[-300:]
        assert point.exists(), "the read below T wrote no .point marker"
    gone = fx.base / f"not-yet-{state}.jsonl"
    r = run_nudge(fx, "UserPromptSubmit", real_env(fx, "user_prompt_submit", SESSION,
                                                   transcript=gone))
    assert nudge_lines(r) == [], r.stdout[:300]
    rows = counted_rows(fx.root, "nudge")
    if state == "before-first-read":
        assert rows == [], f"bug-599: a fresh session's missing transcript was counted: {rows}"
        assert not point.exists(), "bug-599: a call with no transcript wrote a .point marker"
    else:
        assert len(rows) == 1, f"a missing transcript after a read went uncounted: {rows}"
        assert "could not be read" in rows[0].get("stderr", ""), rows[0]


def _triggered_run_problems(text: str) -> "list[str]":
    """D6's rule on `templates/commands/save-state.md`: ONE paragraph starting "Triggered run"
    that skips steps 1 and 4, names `--commit` and says no deploy."""
    paras = re.split(r"\n\s*\n", text)
    hits = [p for p in paras if re.match(r"\s*(\*\*)?Triggered run", p)]
    if len(hits) != 1:
        return [f"want one 'Triggered run' paragraph, found {len(hits)}"]
    p, out = hits[0], []
    if not re.search(r"steps? 1 and 4", p):
        out.append("it does not skip steps 1 and 4")
    if "--commit" not in p:
        out.append("it does not name --commit")
    if not re.search(r"(?i)deploy", p):
        out.append("it does not say no deploy")
    return out


def test_the_nudge_says_no_commit_no_deploy_and_the_template_says_how(fx):
    """AC-7: the line (<= 512 B) tells the lead to run /save-state now with no commit and no
    deploy; the shipped save-state template has the "Triggered run" paragraph (a guard on D6,
    with planted must-fail cases: the paragraph gone, `--commit` gone). HEAD: no generated
    `handoff nudge` command."""
    import refmatrix
    tpl = Path(refmatrix.__file__).parent / "templates" / "commands" / "save-state.md"
    good = ("**Triggered run** (the compaction nudge): skip steps 1 and 4, run save-state "
            "without `--commit`; no deploy.")
    assert _triggered_run_problems("# x\n\n" + good + "\n") == []
    assert _triggered_run_problems("# x\n\nno such paragraph\n"), "planted: paragraph gone"
    assert _triggered_run_problems("# x\n\n" + good.replace("`--commit`", "commit") + "\n"), (
        "planted: --commit gone")
    lines = nudge_at(fx, "UserPromptSubmit", 600_000)
    assert len(lines) == 1, lines
    line = lines[0]
    assert len(line.encode()) <= NUDGE_MAX, len(line.encode())
    assert re.search(r"(?i)no commit", line) and re.search(r"(?i)no deploy", line), line
    probs = _triggered_run_problems(tpl.read_text(encoding="utf-8"))
    assert probs == [], f"D6: {tpl}: {probs}"


# ---- AC-8 .. AC-13: the whole recall-state on compact, clear and resume -------------------------

SOURCES = [("compact", SESSION), ("clear", CLEAR_SESSION), ("resume", SESSION)]
BLOCKS = [  # (name, pattern of the block's first line), D9 order
    ("head", r"\Arecall-state · session"),
    ("goal", r"(?m)^active goal|\{#active-goal\}"),
    ("agents", r"(?m)^## Agents in flight"),
    ("git", r"(?m)^git branch "),
    ("versions", r"(?m)^(daemon|hub) "),
    ("bridge", r"(?m)^memory bridge"),
    ("anomalies", r"(?m)^anomalies$"),
    ("excerpt", r"SAVESTATE-fx01"),
    ("memories", r"(?m)^# rmx recall · "),
    ("focus", r"(?m)^focus · \d+ events"),
    ("digest", r"(?m)^STM digest"),
]


def block_offsets(text: str) -> "dict[str, int]":
    out = {}
    for name, pat in BLOCKS:
        m = re.search(pat, text)
        out[name] = m.start() if m else -1
    return out


def head_block(text: str) -> str:
    offs = [o for o in block_offsets(text).values() if o > 0]
    return text[:min(offs)] if offs else text


def seed_recall_legs(fx: Fx) -> None:
    """Every D9 leg has something to say: a status file with the goal block, an open ledger
    launch, a recall check (anomalies) the user allowed, rings for both sessions."""
    (fx.proj / "handoff.md").write_text("# Handoff {#root}\n\n" + GOAL_BLOCK + "\n" + AFTER_GOAL,
                                        encoding="utf-8")
    fire_ledger(fx, "launch", ledger_env(fx, "post_agent_async", agent_id="a1kopen0001"), T_L0)
    d = fx.proj / ".claude" / "recall-checks"
    d.mkdir(parents=True)
    (d / "drift").write_text(RC_SH + "echo 'POP behind 1k'\n", encoding="utf-8")
    os.chmod(d / "drift", 0o755)
    (fx.home / "recall-checks.allow").write_text(f"{fx.proj}\n", encoding="utf-8")
    s.seed_ring(fx.root, session=CLEAR_SESSION, n=12)


def start_real(fx: Fx, source: str, session: str, **extra) -> "tuple[Path, str, list]":
    """Every generated SessionStart command matching `source`, fed the recorded envelope: (the
    handoff file the stdout names, all stdout, the results). Fails when none is named."""
    res = fire(fx, "SessionStart", source,
               real_env(fx, f"session_start_{source}", session, **extra))
    out = stdout_of(res)
    p = handoff_path(fx, out)
    assert p is not None, (f"L395: SessionStart({source}) named no handoff file; stdout "
                           f"{len(out.encode())} B starting {out[:300]!r}")
    return p, out, res


@pytest.mark.parametrize("source,session", SOURCES, ids=[x for x, _ in SOURCES])
def test_compact_clear_and_resume_write_the_whole_recall_state_and_arm_the_gate(
        fx, source, session):
    """AC-8 (mutation: `resume` dropped from the matcher): the recorded `compact` / `clear` /
    `resume` envelope writes the handoff file, prints a pointer to it, arms the gate (a Bash
    call is then denied), and the file holds blocks 1-11 in D9 order with the head naming
    `ListAgents`. HEAD: `resume` writes no file; `compact` / `clear` files lack the new blocks
    (`hub`, `memory bridge`, the pack, focus) and the status file's goal block."""
    seed_recall_legs(fx)
    p, out, _res = start_real(fx, source, session)
    assert p.is_file()
    assert pointer_lines(fx, out, p), f"no pointer line for {p}: {out!r}"
    assert denials(pre_tool(fx, session, "Bash", {"command": "ls"})), (
        f"L396 (2): the {source} handoff did not arm the gate")
    body = p.read_text(encoding="utf-8")
    offs = block_offsets(body)
    missing = [k for k, v in offs.items() if v < 0]
    assert not missing, f"D9: blocks missing from the {source} file: {missing}"
    order = sorted(offs, key=offs.get)
    assert order == [b for b, _ in BLOCKS], f"D9: blocks out of order: {order}"
    assert re.search(r"(?m)^daemon ", body) and re.search(r"(?m)^hub ", body), "D9 5"
    assert "ListAgents" in head_block(body), f"D9 1: the head does not name ListAgents: {head_block(body)!r}"


@pytest.mark.parametrize("source,session", SOURCES, ids=[x for x, _ in SOURCES])
def test_compact_says_continue_and_clear_or_resume_say_report_and_wait(fx, source, session):
    """AC-9 (mutation: swapped): the head of the file and the pointer's source-rule line say,
    after `compact`, continue the task; after `clear` or `resume`, report and wait for
    direction. HEAD: no source rule (and no `resume` file)."""
    p, out, _res = start_real(fx, source, session)
    head = head_block(p.read_text(encoding="utf-8"))
    for where, text in (("file head", head), ("pointer", out)):
        if source == "compact":
            assert re.search(r"(?i)\bcontinue\b", text) and not re.search(r"(?i)\bwait\b", text), (
                f"L395: after compact the {where} must say continue: {text[:800]!r}")
        else:
            assert re.search(r"(?i)\breport\b", text) and re.search(r"(?i)\bwait\b", text) \
                and not re.search(r"(?i)\bcontinue\b", text), (
                f"L395: after {source} the {where} must say report and wait: {text[:800]!r}")


def _git(cwd: Path, *args: str, when: "float | None" = None) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@x")
    if when is not None:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"@{int(when)} +0000"
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env,
                       timeout=60)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def make_clone(fx: Fx, trunk: Path, name: str, commits: "list[float]", dirty: int) -> "tuple[Path, str]":
    """A clone of `trunk` on branch `<name>` with one commit per time in `commits` and `dirty`
    uncommitted paths (one modified tracked file, the rest untracked). Returns (clone, tip)."""
    c = fx.base / "clones" / name
    c.parent.mkdir(exist_ok=True)
    subprocess.run(["git", "clone", "-q", str(trunk), str(c)], check=True, timeout=60,
                   capture_output=True)
    _git(c, "checkout", "-q", "-b", name)
    for i, t in enumerate(commits):
        (c / f"work{i}.txt").write_text(f"{name} {i}\n")
        _git(c, "add", f"work{i}.txt")
        _git(c, "commit", "-q", "-m", f"{name} {i}", when=t)
    if dirty:
        (c / "base.txt").write_text("changed\n")
        for j in range(dirty - 1):
            (c / f"untracked{j}.txt").write_text("x\n")
    return c, _git(c, "rev-parse", "HEAD")


def _send_message(tu: str, ts: str) -> dict:
    return {"type": "assistant", "timestamp": ts, "isSidechain": True, "message": {
        "role": "assistant", "content": [{"type": "tool_use", "id": tu, "name": "SendMessage",
                                          "input": {"to": "team-lead", "message": "report"}}]}}


def test_agent_rows_are_classified_from_their_clones_transcripts_and_ledger(fx):
    """AC-10 (mutation: dirty ignored): four teammates from the probed ledger rows, each with a
    temp clone of one trunk:
    - DONE: 2 commits, clean, a message to the lead after its last commit, then idle;
    - PARTIAL: 1 commit and a message after it, but 2 dirty paths, then idle;
    - NOT-STARTED: no transcript, no commits, clean;
    - LIVE: waiting on a tool call (no result);
    each row says its commits since the merge-base, its dirty count and (with commits)
    `<branch>@<tip>`; a fifth row whose clone is gone says so in a cause line.
    HEAD: rows carry no commits, dirty count, artifact or class."""
    trunk = fx.base / "trunk"
    trunk.mkdir()
    _git(trunk, "init", "-q", "-b", "master")
    (trunk / "base.txt").write_text("base\n")
    _git(trunk, "add", "base.txt")
    _git(trunk, "commit", "-q", "-m", "base", when=T_L0 - 3600)
    s_ = "ledger1k0001"
    specs = {  # name: (commits, dirty)
        "done": ([T_L0 + 100, T_L0 + 200], 0), "partial": ([T_L0 + 100], 2),
        "fresh": ([], 0), "live": ([T_L0 + 100], 0)}
    clones = {k: make_clone(fx, trunk, f"red-{k}", c, dty) for k, (c, dty) in specs.items()}
    fire_ledger(fx, "launch", ledger_env(fx, "post_agent_teammate", session=s_,
                                         agent_id="a1kdone00001", name="mate-done",
                                         tool_use_id="toolu_1kdone"), T_L0)
    launch = ledger_rows(fx)[0]
    ids = {k: f"a1k{k}0001" for k in specs}
    ids["done"] = "a1kdone00001"
    gone = str(fx.base / "clones" / "gone")
    ids["gone"] = "a1kgone0001"
    rows = [dict(launch, clone=str(clones["done"][0]))]     # the producer's row, its clone moved
    for k in ("partial", "fresh", "live", "gone"):            # copies of it, one per teammate
        rows.append(dict(launch, ts=T_L0 + 1, agent_id=ids[k], name=f"mate-{k}",
                         tool_use_id=f"toolu_1k{k}",
                         agent_transcript=str(agent_transcript_of(fx, s_, ids[k])),
                         clone=str(clones[k][0]) if k in clones else gone))
    ledger_file(fx).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    _write_agent_transcript(agent_transcript_of(fx, s_, ids["done"]), [
        _tool_use("d1", "Bash", _iso(T_L0 + 50)), _tool_result("d1", _iso(T_L0 + 60)),
        _send_message("d2", _iso(T_L0 + 300)), _tool_result("d2", _iso(T_L0 + 301))],
        mtime=T_L0 + 301)
    _write_agent_transcript(agent_transcript_of(fx, s_, ids["partial"]), [
        _tool_use("p1", "Bash", _iso(T_L0 + 50)), _tool_result("p1", _iso(T_L0 + 60)),
        _send_message("p2", _iso(T_L0 + 300)), _tool_result("p2", _iso(T_L0 + 301))],
        mtime=T_L0 + 301)
    _write_agent_transcript(agent_transcript_of(fx, s_, ids["live"]), [
        _tool_use("l1", "Read", _iso(T_L0 + 50)), _tool_result("l1", _iso(T_L0 + 60)),
        _tool_use("l2", "Bash", _iso(T_L0 + 400))], mtime=T_L0 + 400)
    for k in ("done", "partial"):
        fire_ledger(fx, "stop", ledger_env(fx, "subagent_stop", session=s_, agent_id=ids[k]),
                    T_L0 + 1000)
    r = h.run_hook_bytes(handoff_cmd(fx, "clear"), root=fx.root,
                         envelope=real_env(fx, "session_start_clear", CLEAR_SESSION),
                         RMX_HOME=str(fx.home), **{LEDGER_NOW: str(T_L0 + 7200)})
    assert r.returncode == 0, r.stderr.decode()[-800:]
    p = handoff_path(fx, r.stdout.decode("utf-8"))
    assert p is not None, r.stdout[:300]
    sec = agents_section(p.read_text(encoding="utf-8"))
    want = {"done": ("DONE", 2, 0), "partial": ("PARTIAL", 1, 2), "fresh": ("NOT-STARTED", 0, 0),
            "live": ("LIVE", 1, 0)}
    classes = ("DONE", "PARTIAL", "NOT-STARTED", "LIVE")
    for k, (cls, ncommits, ndirty) in want.items():
        b = _agent_block(sec, ids[k])
        got = [c for c in classes if re.search(rf"(?<![\w-]){c}(?![\w-])", b)]
        assert got == [cls], f"D9 3: {k} is classed {got}, want {cls}: {b!r}"
        assert re.search(rf"\b{ncommits} commits?\b", b), f"D9 3: {k}: no '{ncommits} commit(s)': {b!r}"
        if ndirty:
            assert re.search(rf"\b{ndirty} dirty\b", b), f"D9 3: {k}: no '{ndirty} dirty': {b!r}"
        else:
            assert re.search(r"\b0 dirty\b|\bclean\b", b), f"D9 3: {k}: not said clean: {b!r}"
        if ncommits:
            clone, tip = clones[k]
            m = re.search(rf"red-{k}@([0-9a-f]{{7,40}})", b)
            assert m and tip.startswith(m.group(1)), f"D9 3: {k}: no red-{k}@<tip>: {b!r}"
    g = _agent_block(sec, ids["gone"])
    assert re.search(r"(?i)(missing|not found|no such|does not exist)", g) and gone in g, (
        f"D9 3: the missing clone is not said: {g!r}")


@pytest.mark.parametrize("case", ["handoff.md", "STATUS.md", "oversize", "none"])
def test_goal_block_is_the_status_files_active_goal_verbatim(fx, case):
    """AC-11: the goal block holds the transcript's `/goal` line first, then the status file's
    `{#active-goal}` block verbatim (`handoff.md`, else `workflow/STATUS.md`) with its restore
    command, never the section after it; a block over 8,000 B is cut there and the cut named;
    no status file is one line. HEAD: the status file is never read."""
    tail = "GOAL-TAIL-1K the last line of an oversize block\n"
    block = GOAL_BLOCK
    if case == "oversize":
        block = GOAL_BLOCK + "".join(f"- position row {i:03d} " + "quasar ledger flux " * 6 + "\n"
                                     for i in range(110)) + tail
        assert len(block.encode()) > GOAL_MAX + 2000
    text = "# Handoff {#root}\n\n" + block + "\n" + AFTER_GOAL
    if case in ("handoff.md", "oversize"):
        (fx.proj / "handoff.md").write_text(text, encoding="utf-8")
    elif case == "STATUS.md":
        (fx.proj / "workflow").mkdir()
        (fx.proj / "workflow" / "STATUS.md").write_text(text, encoding="utf-8")
    tr = goal_transcript(fx, x_then_y())
    precompact_with(fx, SESSION, tr)
    p, _out = start_with(fx, "compact", SESSION, tr)
    body = p.read_text(encoding="utf-8")
    assert "NOT-THE-GOAL-1K" not in body, "D9 2: the section after the goal block was copied"
    if case == "none":
        said = [ln for ln in body.splitlines()
                if re.search(r"(?i)status file|handoff\.md|STATUS\.md", ln)
                and re.search(r"(?i)\bno\b|not found|missing|none", ln)]
        assert len(said) == 1, f"D9 2: want one line saying there is no status file: {said}"
        return
    assert f"/goal {HANDOFF_GOAL}" in body, "D9 2: no restore command"
    tg, sg = body.find(f"active goal: /goal {GOAL_Y}"), body.find("{#active-goal}")
    assert -1 < tg < sg, f"D9 2: the transcript goal is not first: {(tg, sg)}"
    if case == "oversize":
        assert GOAL_BLOCK.strip() in body, "D9 2: the head of an oversize block is not verbatim"
        assert "GOAL-TAIL-1K" not in body, "D9 2: an oversize block was not cut at 8,000 B"
        assert re.search(r"(?i)(cut|omitted|truncated).{0,80}8,?000 B|8,?000 B.{0,80}(cut|omitted"
                         r"|truncated)", body), "D9 2: the cut is not named"
    else:
        assert GOAL_BLOCK.strip() in body, f"D9 2: the {case} goal block is not verbatim"


class _VersionDaemon:
    """A daemon at `root` that answers `ping` with `version` and every other op with an error,
    the way an older daemon answers ops it lacks (the `_OldOpDaemon` pattern, registered as a
    "daemon older than the dev tree" simulation: a real daemon of an older version cannot be
    started from the dev tree). Nothing faked below the socket; the pid file names a live
    rmx-lookalike process."""

    def __init__(self, root: Path, version: str):
        import socket as _socket
        import threading as _threading
        from refmatrix import daemon as daemon_mod
        from tests.test_hook_install_and_promote import rmx_lookalike_process
        self.root, self.version, self._stop = root, version, False
        self.proc = rmx_lookalike_process()
        self.pid = self.proc.pid
        daemon_mod.pid_path(root).write_text(str(self.pid))
        self.sock = _socket.socket(_socket.AF_UNIX, _socket.SOCK_STREAM)
        self.sock.bind(str(daemon_mod.socket_path(root)))
        self.sock.listen(16)
        _threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while not self._stop:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            try:
                buf = b""
                while not buf.endswith(b"\n"):
                    chunk = c.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
                op = json.loads(buf.decode() or "{}").get("op")
                resp = ({"ok": True, "result": {"pid": self.pid, "version": self.version}}
                        if op == "ping" else {"ok": False, "error": f"unknown op {op}"})
                c.sendall((json.dumps(resp) + "\n").encode())
            except (OSError, ValueError):
                pass
            finally:
                c.close()

    def close(self):
        from refmatrix import daemon as daemon_mod
        self._stop = True
        self.sock.close()
        self.proc.kill()
        self.proc.wait()
        for f in (daemon_mod.socket_path(self.root), daemon_mod.pid_path(self.root)):
            Path(f).unlink(missing_ok=True)


@pytest.mark.parametrize("case", ["current", "behind", "down"])
def test_versions_and_bridge_blocks_say_state_version_and_lag(fx, case):
    """AC-12: block 5 names the daemon's and the hub's state and version against the hook's own
    `rmx` version, `restart pending` when the daemon is behind; block 6 names the newest
    as-memory job and how many memory files changed after it; a daemon that is down is a cause
    line in both. `current`: a real sandbox daemon after a real bridge job, 2 files touched
    after it. `behind`: a daemon answering ping as 0.0.1. The hub is not running in the
    sandbox (a real state, its own cause line). HEAD: no hub line, no `memory bridge` block,
    no version on the daemon line."""
    import refmatrix
    import time as _time
    shipped = refmatrix.__version__
    daemon = None
    try:
        if case == "current":
            daemon = h.SandboxDaemon(fx.root, RMX_HOME=str(fx.home))
            g = h.run_rmx(["ingest-gmd", "--as-memory", str(fx.memdir)], root=fx.root,
                          RMX_HOME=str(fx.home), timeout=300)
            assert g.returncode == 0, (g.stdout + g.stderr)[-800:]
            later = _time.time() + 120
            for f in sorted(fx.memdir.rglob("cah_long_*.md"))[:2]:
                os.utime(f, (later, later))
        elif case == "behind":
            daemon = _VersionDaemon(fx.root, "0.0.1")
        p, _out = start_with(fx, "compact", SESSION, fx.transcript)
        body = p.read_text(encoding="utf-8")
    finally:
        if daemon is not None:
            daemon.stop() if case == "current" else daemon.close()
    dl = [ln for ln in body.splitlines() if ln.startswith("daemon ")]
    hl = [ln for ln in body.splitlines() if ln.startswith("hub ")]
    bl = body[body.find("\nmemory bridge"):] if "\nmemory bridge" in body else ""
    bl = bl[:bl.find("\n\n", 1)] if "\n\n" in bl[1:] else bl
    assert len(dl) == 1 and len(hl) == 1, f"D9 5: want one daemon and one hub line: {dl} {hl}"
    assert re.search(r"(?i)not running|down|no hub|unreachable", hl[0]), f"hub cause: {hl}"
    assert bl, "D9 6: no `memory bridge` block"
    if case == "current":
        assert shipped in dl[0] and "restart pending" not in dl[0], dl
        assert re.search(r"(?i)\bjob\b", bl), f"D9 6: no job named: {bl!r}"
        assert re.search(r"\b2\b[^\n]*modified|modified[^\n]*\b2\b", bl), (
            f"D9 6: the 2 files modified after the job are not counted: {bl!r}")
    elif case == "behind":
        assert "0.0.1" in dl[0] and "restart pending" in dl[0] and shipped in dl[0], dl
    else:
        assert re.search(r"(?i)not running|down|no daemon", dl[0]), dl
        assert re.search(r"(?i)not running|down|no daemon|cannot|could not", bl), bl


def test_an_oversize_handoff_keeps_blocks_1_to_5_whole_the_pointer_small_and_memories_once(fx):
    """AC-13: memories, milestones, a 7,000 B goal block and 40 agents push the report over
    40,000 B: the file is <= 40,000 B with the cut stated, blocks 1-5 whole (head, the goal
    block to its last line, agents, git, the daemon and hub lines); the pointer is <= 9,000 B;
    and on `resume` the session-start pack is in the file once and in no hook's stdout.
    HEAD: `resume` writes no file (and the status file's goal block is never read)."""
    big_goal = GOAL_BLOCK + "".join(f"- position row {i:03d} " + "quasar ledger flux " * 4 + "\n"
                                    for i in range(70)) + "GOAL-LAST-1K\n"
    assert 6_000 < len(big_goal.encode()) < GOAL_MAX
    (fx.proj / "handoff.md").write_text("# Handoff {#root}\n\n" + big_goal + "\n" + AFTER_GOAL,
                                        encoding="utf-8")
    _seed_milestones(fx, SESSION)
    for i in range(LONG_N):
        f = fx.memdir / f"cah_long_{i}.md"
        f.write_text(re.sub(r'(?m)^title: ".*"$', 'title: "' + "quasar ledger flux " * 400 + '"',
                            f.read_text(encoding="utf-8")), encoding="utf-8")
    fire_ledger(fx, "launch", ledger_env(fx, "post_agent_async", agent_id="a1kbig0000"), T_L0)
    first = ledger_rows(fx)[0]
    with ledger_file(fx).open("a", encoding="utf-8") as fh:
        for i in range(1, 40):
            fh.write(json.dumps(dict(first, ts=T_L0 + i, agent_id=f"a1kbig{i:04d}",
                                     tool_use_id=f"toolu_1kbig{i:04d}")) + "\n")
    p, out, res = start_real(fx, "resume", SESSION)
    body = p.read_text(encoding="utf-8")
    n = len(body.encode("utf-8"))
    assert n <= HANDOFF_MAX, f"D10: the file is {n} B"
    assert re.search(r"omitted to fit 40,?000 B", body), "D10: the cut is not stated"
    assert body.startswith(PRE_LINE) and "GOAL-LAST-1K" in body, "D10: block 1 or 2 was cut"
    assert "## Agents in flight" in body and "\ngit branch " in body, "D10: block 3 or 4 was cut"
    assert re.search(r"(?m)^daemon ", body) and re.search(r"(?m)^hub ", body), "D10: block 5 cut"
    assert len(out.encode()) <= POINTER_1K_MAX, f"D10: the pointer is {len(out.encode())} B"
    packs_in_stdout = sum(r.stdout.decode("utf-8", "replace").count("# rmx recall · ")
                          for _c, r in res)
    assert packs_in_stdout == 0, f"D8: the session-start pack is still printed on resume"
    assert body.count("# rmx recall · ") == 1, "D8: the pack is not in the resume file once"


def test_installed_hooks_carry_the_nudge_the_bridge_and_the_three_source_recall(fx):
    """AC-14: `install-hooks --apply`, then `--check` is clean, and the installed settings have
    the nudge on PostToolUse (no matcher) and UserPromptSubmit, no `--no-sync` anywhere, the
    `recall-state --handoff` entry on compact, clear and resume (not startup), the
    `memory recall --session-start` entry on startup only, no `focus context` entry, and the
    `compaction_nudge` channel at 512 B in `hook_budget`. HEAD: none of these."""
    from refmatrix import hook_budget
    a = _install(fx, "--apply")
    assert a.returncode == 0, a.stderr[-800:]
    c = _install(fx, "--check")
    assert c.returncode == 0, (c.stdout[-800:], c.stderr[-800:])
    hooks = json.loads((fx.proj / ".claude" / "settings.json").read_text())["hooks"]
    entries = [(ev, e.get("matcher"), hk["command"]) for ev, es in hooks.items() for e in es
               for hk in e.get("hooks", [])]
    problems = []
    post = [m for ev, m, c_ in entries if ev == "PostToolUse" and "handoff nudge" in c_]
    if post != [None]:
        problems.append(f"PostToolUse nudge entries (want one, no matcher): {post}")
    if len([1 for ev, _m, c_ in entries if ev == "UserPromptSubmit" and "handoff nudge" in c_]) != 1:
        problems.append("want one UserPromptSubmit nudge entry")
    if [c_ for _e, _m, c_ in entries if "--no-sync" in c_]:
        problems.append("a command still has --no-sync")
    rs = [m for ev, m, c_ in entries if ev == "SessionStart" and "recall-state --handoff" in c_]
    if len(rs) != 1 or not all(_matches(rs[0], x) for x in ("compact", "clear", "resume")) \
            or _matches(rs[0], "startup"):
        problems.append(f"recall-state --handoff matchers: {rs}")
    mr = [m for ev, m, c_ in entries if ev == "SessionStart" and "memory recall --session-start" in c_]
    if len(mr) != 1 or not _matches(mr[0], "startup") or any(
            _matches(mr[0], x) for x in ("compact", "clear", "resume")):
        problems.append(f"memory recall --session-start matchers: {mr}")
    if [c_ for _e, _m, c_ in entries if "focus context" in c_]:
        problems.append("a focus context entry remains")
    if hook_budget.CHANNEL_BUDGET_BYTES.get("compaction_nudge") != NUDGE_MAX:
        problems.append("no compaction_nudge channel at 512 B")
    if not any("compaction_nudge" in v for v in hook_budget.HOOK_COMMAND_CHANNELS.values()):
        problems.append("no command maps to compaction_nudge")
    assert not problems, problems
