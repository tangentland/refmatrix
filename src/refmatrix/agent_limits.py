"""Agent run limits: the PreToolUse dispatcher counts each subagent's tool calls and active
minutes, and denies further work at a limit until an amendment to its brief raises it (task 1m,
POP row 1m, L403, 2026-11-30; spec `workflow/plans/task-1m-agent-run-limits.md`, evidence
`workflow/measurements/1m-agent-limits-evidence.md`).

L610 cut 2 (the user, 2026-12-08, `workflow/plans/overhead-cuts-2026-12-08.md` `#cut-limits`):
there is no `lane_runs` or `commits` limit. Every raise that day was on one of the two, and the
utilization watch is the check on lane load. A brief's `lane_runs=` or `commits=` key is
accepted and ignored (old briefs keep parsing), and the agent is told so once (`RETIRED_KEYS`,
`retired_notice`). A call's commit and lane start are still counted in its row: they are the
flow report's and the limits review's measures, not limits.

L612 (the user, 2026-12-08: "we should cap agents to 3-4 rounds total so they don't cycle
indefinitely burning context"): an agent gets at most `MAX_ROUNDS` rounds. Its rounds are 1 (the
dispatch) plus each work amendment of its brief, a column-0 line `- **A<n>` below
`## Amendments` outside a code fence (`count_rounds`); a `Raise`, `Ruling` or `Correction`
entry is no round. Past the cap every tool but `SendMessage` is denied, as at any limit, with
one reason line (`_rounds_reason`): report what is done and stop; the lead gives new work to a
fresh agent from the brief. No `limits:` line raises it. Why: a resumed agent carries its whole
transcript into every turn (green-0940cf reached six rounds, chg-lc nine).

Why. L403: "we need guards in place to stop agents from looping uncontrolled - limits on number of
commits, time, etc". The churn behind it built up over fold rounds (two runs of 10 rounds, no
round extreme), so the counts are per `agent_id` over the agent's whole brief, never per round.

The step (`Step`, called by `instructions.fire` first on PreToolUse, then once more after the
units decided):

- `Step.begin` (D5-D8): for an envelope with an `agent_id` it reads the agent's counts, its
  limits (the class default of its launch row's `subagent_type`, then the brief's `limits:`
  lines) and, when any count is at its limit, returns the deny that is the call's WHOLE output.
  Every tool but `SendMessage` is denied at a limit. The `ask` path is never used (an ask stalls
  a background subagent until the user answers it, bug-396). A subagent's edit of its own brief
  is denied too (D7). The lead session (no `agent_id`) is never limited, but its `Agent` call
  is held when the brief it names has no `limits:` line (bug-467, L416, `hold_reason`).
- `Step.count` (D6): appends one `{t, commit, lane}` row to
  `<store>/agents/limits/<agent_id>.jsonl` for a call whose final outcome was neither deny nor
  gate, so a gated call and its retry count once.

State is the file's rows, never a latch: a raise (a `limits:` line below `## Amendments`) frees
the agent on its next call. Rows are `{t, commit, lane}` (a counted call), `{t, stop, n, max}`
(the first deny after the last counted call, or the first naming another limit; `stop` is the
limit's name, `rounds` for L612's cap), `{t, denied}` (each
later denied call), `{t, notice, n, max}` (the near-limit notice for limit `notice` at `max`
was delivered; `{t, notice: "retired", keys}` is L610's line, said once) and `{t, problem}` (a
bad `limits:` line of the brief, said once: bug-548).

Asking for a raise (L558, the user, 2026-12-07: "make agents ask you to up there allocations,
this will allow you to make a call on if they are being effective"). An agent used to learn of a
limit only when it was denied, and twice in one session (after-240, fix-626) it then could not
commit finished work. So the step warns before the deny and asks for the request the lead
judges: when a count first reaches 80% of its limit (`near_at`) the allowed call carries one
context line (`near_notice`: the counts against their limits and "send the lead a raise
request now: the shas done, what is left, the amount you need and why; the lead decides"), and
the deny at the limit (`_reason`) asks for the same request. The notice is given once per limit
and level: its row names the limit's value, so a raise re-arms it and the agent hears again at
80% of the new value. It rides only on a call whose output is a context or nothing (a deny, an
ask or a gate from a unit would hide it), and its row is written only then, so a call that hid
it leaves it armed for the next one.

Time is ACTIVE minutes (D2, Q170 = a): the sum of the gaps between an agent's consecutive counted
calls, each capped at `GAP_CAP_S`, plus the capped gap to the call being judged. A hook acts only
at a call, so a wall clock would charge a stalled ask or a wait for the lead to the agent and
deny its first call after it.

It fails open and counts every failure (D9, ADR 0007 `#dispatcher-failure`): an unreadable brief
or ledger, a malformed `limits:` value or an unwritable limits file allow the call and are
returned as `failures` (`rules fire` says them on one stderr line, the generated wrapper writes
the one `hook_failures` row). The lead's off switch is the file `<store>/agents/limits.off`.

The rows have one writer per file (the agent's own hook) and are appended whole with one
`O_APPEND` write; they are not routed through `jsonl_ledger.append`, whose lock and stamp files
would add three files per agent. The files are reaped by mtime with the launch ledger's own reap
(`reap_files`, D12), so no ledger of the store stays unreaped (bug-333).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from refmatrix import agent_ledger, jsonl_ledger

LIMITS_DIR_REL = "agents/limits"
OFF_REL = "agents/limits.off"
KEYS = ("tool_calls", "active_min")      # the limits the hook enforces (L610 cut 2)
RETIRED_KEYS = ("commits", "lane_runs")  # accepted in a brief, ignored, said once (L610 cut 2)
RETIRED_NOTICE = "retired"               # the `notice` value of that line's row
GAP_CAP_S = 600                 # the longest a foreground call can run (D2)
NEAR = 0.8                      # the near-limit notice's fraction of a limit (L558)
SEND_MESSAGE = "SendMessage"    # the one tool an agent keeps at a limit (D5)
ROUNDS = "rounds"               # L612's cap: the `stop` name of its rows
MAX_ROUNDS = 4                  # L612: the dispatch plus at most 3 work amendments
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# D4: the review class; every other type, and an agent with no launch row, is build.
REVIEW_TYPES = frozenset((
    "ch-bsd", "ch-architect", "ch-runner", "ch-code-reviewer", "ch-alignment",
    "ch-security-auditor", "ch-performance-tuner", "ch-work-summary", "Explore", "Plan"))
DEFAULTS = {
    "build": {"tool_calls": 400, "active_min": 180},
    "review": {"tool_calls": 300, "active_min": 120},
}
_AMENDMENTS_RE = re.compile(r"^##\s+Amendments\b")
_LIMIT_VALUE_RE = re.compile(r"^(?:0|[1-9][0-9]*)$")   # 0 = none allowed (bug-548)
_FENCE_RE = re.compile(r"^(```|~~~)")
_ROUND_RE = re.compile(r"^- \*\*A[0-9]")   # a work amendment (L612); Raise etc. not
_LANE_SCRIPTS = ("lane-local.sh", "lane-mini.sh")
_TIMEOUT_OPT_ARG = ("-k", "-s", "--kill-after", "--signal")
_REDIRECT_RE = re.compile(r"^(?:\d*[<>]|&>)")


def limits_dir(root: Path) -> Path:
    return Path(root) / LIMITS_DIR_REL


def safe_id(agent_id: str) -> str:
    """The file stem of an agent id: an id is a hex string or a teammate's `name@team`, and the
    envelope is not trusted to name a path."""
    s = re.sub(r"[^A-Za-z0-9_.-]", "_", str(agent_id))
    return ("_" + s) if s.startswith(".") or not s else s


def limits_file(root: Path, agent_id: str) -> Path:
    return limits_dir(root) / f"{safe_id(agent_id)}.jsonl"


def class_of(subagent_type: "str | None") -> str:
    """`review` for the ten review types, else `build` (D4). A teammate's envelope `agent_type`
    is its NAME, so only the launch row's `subagent_type` may be passed here."""
    return "review" if subagent_type in REVIEW_TYPES else "build"


def fmt(x: float) -> str:
    """A count for the reason text and the snapshot: whole numbers bare, else one decimal."""
    return str(int(round(x))) if abs(x - round(x)) < 0.05 else f"{x:.1f}"


# ---- the brief's `limits:` lines (D4) ---------------------------------------------------------


def parse_brief_limits(text: str) -> "tuple[dict[str, int], list[str], list[str]]":
    """({key: value}, problems, retired) of a brief's `limits:` lines. A line is one column-0 line
    `limits: key=N …` outside a code fence. The first anywhere in the brief is the dispatch's;
    a later one counts only below `## Amendments {#amendments}` (the last line wins per key); a
    later one anywhere else is ignored and is a problem. N is a non-negative integer: 0 means
    none allowed (bug-548: `lane_runs=0` was refused as "not a positive integer", the key fell to
    its class default, and the agent ran with 12 lane runs). A key whose value is not such an
    integer, an unknown key and a word that is no `key=value` are problems; the key keeps what it
    had (the class default, or the dispatch's value). A later valid line for the same key drops
    that key's earlier problems: the limit in force is the later line's, so the bad value no
    longer decides anything (bug-548's third sighting: an amendment's `lane_runs=1` left the
    dispatch line's `lane_runs=0` reported on every call). `retired` lists, once each, the
    `RETIRED_KEYS` the lines name, whatever their value: no limit, no problem (L610 cut 2)."""
    out: "dict[str, int]" = {}
    problems: "list[str]" = []
    key_problems: "dict[str, list[str]]" = {}
    retired: "list[str]" = []
    lines = text.splitlines()
    amend = next((i for i, ln in enumerate(lines) if _AMENDMENTS_RE.match(ln)), None)
    fence = False
    seen_first = False
    for i, ln in enumerate(lines):
        if _FENCE_RE.match(ln):
            fence = not fence
            continue
        if fence or not ln.startswith("limits:"):
            continue
        if seen_first and not (amend is not None and i > amend):
            problems.append(f"line {i + 1} is a second `limits:` line outside `## Amendments`; "
                            "ignored (a raise is an amendment's line)")
            continue
        seen_first = True
        for word in ln[len("limits:"):].split():
            key, eq, val = word.partition("=")
            if eq and key in RETIRED_KEYS:
                if key not in retired:
                    retired.append(key)
            elif not eq or key not in KEYS:
                problems.append(f"line {i + 1}: `{word}` is not one of "
                                f"{', '.join(k + '=N' for k in KEYS)}")
            elif not _LIMIT_VALUE_RE.match(val):
                key_problems.setdefault(key, []).append(
                    f"line {i + 1}: `{word}` is not a whole number (0 = none allowed); {key} "
                    "keeps its earlier value")
            else:
                out[key] = int(val)
                key_problems.pop(key, None)     # the later valid line decides the key
    return out, problems + [p for ps in key_problems.values() for p in ps], retired


def count_rounds(text: str) -> int:
    """L612: the brief's rounds, 1 (the dispatch) plus each work amendment: a column-0 line
    `- **A<n>` (any `n`) below the first `## Amendments` heading, outside a code fence. Any other
    amendment label (`Raise`, `Ruling`, `Correction`) is no round: it changes no work. A brief
    with no `## Amendments` is round 1."""
    lines = text.splitlines()
    amend = next((i for i, ln in enumerate(lines) if _AMENDMENTS_RE.match(ln)), None)
    if amend is None:
        return 1
    fence = False
    rounds = 1
    for i, ln in enumerate(lines):
        if _FENCE_RE.match(ln):
            fence = not fence
        elif not fence and i > amend and _ROUND_RE.match(ln):
            rounds += 1
    return rounds


def has_limits_line(text: str) -> bool:
    """Whether a brief holds a `limits:` line (the rule of `parse_brief_limits`: column 0,
    outside a code fence). A malformed line is still a line: the dispatcher counts its problems
    at run time; the hold below is for a brief that states nothing (bug-467)."""
    fence = False
    for ln in text.splitlines():
        if _FENCE_RE.match(ln):
            fence = not fence
        elif not fence and ln.startswith("limits:"):
            return True
    return False


# ---- counting a call (D3) ---------------------------------------------------------------------


def _lane_run(words: "tuple[str, ...]") -> bool:
    """A command word ending in a lane script, after a leading `timeout [opts] <duration>`,
    with at least one argument before any redirect."""
    w = list(words)
    if w and w[0] == "timeout":
        i = 1
        while i < len(w) and w[i].startswith("-"):
            i += 2 if w[i] in _TIMEOUT_OPT_ARG else 1
        w = w[i + 1:]                    # the duration, then the command
    if not w:
        return False
    head = w[0]
    if not any(head == s or head.endswith("/" + s) for s in _LANE_SCRIPTS):
        return False
    args = w[1:]
    return bool(args) and not _REDIRECT_RE.match(args[0])


def classify_bash(command: str, cwd: "str | None") -> "tuple[bool, bool]":
    """(a commit, a lane run) of a Bash command, read from its simple commands
    (`shell_calls.calls`, dispatch mode: heredoc bodies and quoted text are not commands). A
    call counts at most one of each."""
    from refmatrix import shell_calls
    commit = lane = False
    for c in shell_calls.calls(command, cwd or "", dispatch=True):
        commit = commit or c.git_verb == "commit"
        lane = lane or _lane_run(c.words)
    return commit, lane


def count_row(env: dict, t: float) -> dict:
    commit = lane = False
    ti = env.get("tool_input") if isinstance(env.get("tool_input"), dict) else {}
    cmd = ti.get("command")
    if env.get("tool_name") == "Bash" and isinstance(cmd, str):
        commit, lane = classify_bash(cmd, env.get("cwd"))
    return {"t": t, "commit": commit, "lane": lane}


# ---- the counts -------------------------------------------------------------------------------


def _is_count(r: dict) -> bool:
    return "stop" not in r and "denied" not in r and "notice" not in r and "problem" not in r \
        and isinstance(r.get("t"), (int, float)) and not isinstance(r.get("t"), bool)


def tally(rows: "list[dict]", now: "float | None" = None) -> dict:
    """`{tool_calls, commits, lane_runs, active_min, last_t}` of an agent's rows (`commits` and
    `lane_runs` are measures since L610 cut 2, not limits). Active
    minutes: the capped gaps between consecutive counted calls, plus, with `now`, the capped gap
    from the last one to `now` (the call being judged)."""
    counted = [r for r in rows if _is_count(r)]
    gaps = 0.0
    for a, b in zip(counted, counted[1:]):
        gaps += min(max(b["t"] - a["t"], 0.0), GAP_CAP_S)
    last = counted[-1]["t"] if counted else None
    if now is not None and last is not None:
        gaps += min(max(now - last, 0.0), GAP_CAP_S)
    return {"tool_calls": len(counted),
            "commits": sum(1 for r in counted if r.get("commit")),
            "lane_runs": sum(1 for r in counted if r.get("lane")),
            "active_min": gaps / 60.0, "last_t": last}


def stopped_state(rows: "list[dict]") -> "tuple[dict | None, int]":
    """(the newest `stop` row, `denied` rows after it) when the file's last row is a stop or a
    denied row (the agent has not made a counted call since), else (None, 0)."""
    if not rows or _is_count(rows[-1]):
        return None, 0
    denied = 0
    for r in reversed(rows):
        if "stop" in r:
            return r, denied
        if "denied" in r:
            denied += 1
        elif _is_count(r):
            break
    return None, 0


# ---- where a limit comes from (D4) ------------------------------------------------------------


@dataclass
class Resolved:
    """An agent's limits: `limits` (every `KEYS` key), `name`, `brief` (as the launch row stored
    it, or None), `cls`, `brief_path`, `failures` (what could not be read: the call is allowed)
    `retired` (the `RETIRED_KEYS` its brief names, L610 cut 2) and `rounds` (L612; 1 when the
    brief cannot be read)."""
    agent_id: str
    name: str
    cls: str = "build"
    brief: "str | None" = None
    brief_path: "Path | None" = None
    limits: "dict[str, int]" = field(default_factory=dict)
    failures: "list[str]" = field(default_factory=list)
    problems: "list[str]" = field(default_factory=list)   # the brief's limits lines (bug-548)
    retired: "list[str]" = field(default_factory=list)    # L610 cut 2
    rounds: int = 1                                       # L612 (`count_rounds`)
    degraded: bool = False


def launch_row(root: Path, agent_id: str) -> "dict | None":
    """The newest `launch` row of `agent_id` in the launch ledger, None when there is none.
    Raises OSError when the ledger exists and cannot be read."""
    p = agent_ledger.ledger_path(root)
    rows, _bad = jsonl_ledger.read(p)
    hit = None
    for r in rows:
        if r.get("event") == "launch" and str(r.get("agent_id")) == str(agent_id):
            hit = r
    return hit


def brief_path_of(root: Path, brief: str) -> Path:
    """The brief a launch row names: absolute as written, else against the project root."""
    p = Path(brief)
    return p if p.is_absolute() else Path(root).parent / p


def resolve(root: Path, agent_id: str) -> Resolved:
    """The agent's limits from its launch row and its brief. Every read that fails is one
    `failures` line and sets `degraded` (the call is allowed, D9); the class default still
    stands for what could not be read."""
    res = Resolved(agent_id=agent_id, name=agent_id)
    row = None
    try:
        row = launch_row(root, agent_id)
    except OSError as e:
        res.failures.append(f"the launch ledger {agent_ledger.ledger_path(root)} cannot be "
                            f"read ({type(e).__name__}: {e}); run limits for {agent_id} are "
                            "not enforced on this call")
        res.degraded = True
    if row is not None:
        res.name = str(row.get("name") or agent_id)
        res.cls = class_of(row.get("subagent_type"))
        if isinstance(row.get("brief"), str) and row["brief"]:
            res.brief = row["brief"]
            res.brief_path = brief_path_of(root, res.brief)
    res.limits = dict(DEFAULTS[res.cls])
    if res.brief_path is not None:
        try:
            text = res.brief_path.read_text(encoding="utf-8")
        except (OSError, ValueError) as e:
            res.failures.append(f"the brief {res.brief_path} of {res.name} cannot be read "
                                f"({type(e).__name__}: {e}); its limits are not enforced on "
                                "this call")
            res.degraded = True
        else:
            found, problems, res.retired = parse_brief_limits(text)
            res.limits.update(found)
            res.problems = [f"{res.brief_path}: {p}" for p in problems]
            res.rounds = count_rounds(text)
    return res


# ---- the step ---------------------------------------------------------------------------------


RAISE_REQUEST = ("the shas done, what is left, the amount you need and why; the lead decides "
                 "(L558)")


def _reason(name: str, limit: str, n: float, mx: int, brief: "str | None") -> str:
    """D5's fixed reason text, with L558's raise request: the lead raises a limit only on a
    request that lets it judge whether the agent is being effective."""
    where = brief or "no brief"
    head = f"{limit} {fmt(n)}/{mx}"
    return (f"[rmx limit] {name}: {head} ({where}). You are at a run limit (L403): every tool "
            f"except {SEND_MESSAGE} is denied. Report to the lead now. Make the first line "
            f"\"LIMIT {head}\", then name any background run still going and, if the work "
            f"needs more, ask for a raise: {RAISE_REQUEST}. Do not retry. Only an amendment to "
            "your brief raises a limit.")


def _rounds_reason(name: str, rounds: int, brief: "str | None") -> str:
    """L612's one reason line: the round count, the cap, and what to do. No raise request: no
    `limits:` line raises the cap."""
    head = f"{ROUNDS} {rounds}/{MAX_ROUNDS}"
    return (f"[rmx limit] {name}: {head} ({brief or 'no brief'}). L612 caps an agent at "
            f"{MAX_ROUNDS} rounds (the dispatch and each `- **A<n>` amendment; a Raise, Ruling or "
            f"Correction is no round): every tool except {SEND_MESSAGE} is denied. Report what is "
            f"done and stop, the first line \"LIMIT {head}\"; the lead gives new work to a fresh "
            "agent from your brief.")


def retired_notice(name: str, keys: "list[str]", brief: "str | None") -> str:
    """L610 cut 2's one line, said once per agent: the retired keys its brief names are no
    limits, so it neither rations its lane runs nor asks for a raise of them."""
    named = ", ".join(f"{k}=" for k in keys)
    verb = "is" if len(keys) == 1 else "are"
    return (f"[rmx limit] {name}: {named} in your brief ({brief or 'no brief'}) {verb} no run "
            f"limit any more (L610); ignored. Your limits are {', '.join(KEYS)}.")


def near_at(mx: int) -> float:
    """The count at which limit `mx` is near (L558): 80% of it, or one short of it when 80%
    would fall on the limit itself (a limit under 5: `tool_calls=3` warns at 2, not never), and
    never below 1 (a limit of 1 has no warning before its deny)."""
    return max(1.0, min(NEAR * mx, mx - 1.0))


def near_keys(rows: "list[dict]", t: dict, limits: "dict[str, int]") -> "list[str]":
    """The limits whose count has reached `near_at` and whose notice at the limit's current
    value has not been delivered (no `{notice: key, max: value}` row)."""
    given = {(r.get("notice"), r.get("max")) for r in rows if "notice" in r}
    return [k for k in KEYS
            if t[k] >= near_at(limits[k]) and (k, limits[k]) not in given]


def near_notice(name: str, keys: "list[str]", t: dict, limits: "dict[str, int]",
                brief: "str | None") -> str:
    """The one context line of L558's near-limit notice."""
    counts = ", ".join(f"{k} {fmt(t[k])}/{limits[k]}" for k in KEYS)
    return (f"[rmx limit] {name}: near a run limit ({', '.join(keys)}): {counts} "
            f"({brief or 'no brief'}). If you expect to need more, send the lead a raise "
            f"request now: {RAISE_REQUEST}.")


def _own_brief_reason(res: Resolved, t: dict) -> str:
    """D7's reason: the rule, the brief, the agent's counts against its limits, and L558's raise
    request (an agent editing its brief wants more; the lead judges the request)."""
    counts = ", ".join(f"{k} {fmt(t[k])}/{res.limits[k]}" for k in KEYS)
    return (f"[rmx limit] {res.name}: you may not edit your own brief ({res.brief}): it holds "
            f"your run limits (L403: {counts}). Only the lead raises a limit, by an amendment to "
            f"the brief: if you need more, send the lead a raise request with {SEND_MESSAGE}: "
            f"{RAISE_REQUEST}. You may still report your result.")


def _edit_target(env: dict) -> "str | None":
    ti = env.get("tool_input") if isinstance(env.get("tool_input"), dict) else {}
    p = ti.get("file_path") or ti.get("notebook_path")
    return p if isinstance(p, str) and p else None


def _same_file(path: str, cwd: "str | None", brief: Path) -> bool:
    p = Path(path)
    if not p.is_absolute():
        p = Path(cwd or ".") / p
    return os.path.realpath(p) == os.path.realpath(brief)


HOLD_LINE = "limits: " + " ".join(f"{k}=N" for k in KEYS)


def _hold_reason(brief: str, why: str) -> str:
    return (f"[rmx limit] Agent call held (L416): the brief {brief} {why}. Every dispatch states "
            f"its run limits, or the agent runs on the class defaults and is not told them. Add "
            f"one column-0 line outside a code fence, `{HOLD_LINE}`, to the brief, and dispatch "
            "again.")


def hold_reason(root: Path, env: dict) -> "str | None":
    """bug-467 (L416): the reason the main session's `Agent` call is held, else None. The call
    is held when the brief its prompt names (the first `agent_ledger._BRIEF_RE` match, resolved
    as `brief_path_of`, the rule the launch row records) holds no `limits:` line, or cannot be
    read (the agent would run unenforced). A prompt that names no brief passes: the class
    defaults apply."""
    ti = env.get("tool_input") if isinstance(env.get("tool_input"), dict) else {}
    prompt = ti.get("prompt")
    m = agent_ledger._BRIEF_RE.search(prompt) if isinstance(prompt, str) else None
    if m is None:
        return None
    brief = m.group(0)
    path = brief_path_of(root, brief)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        return _hold_reason(brief, f"cannot be read ({type(e).__name__}: {e}), so its limits "
                            "cannot be enforced")
    if has_limits_line(text):
        return None
    return _hold_reason(brief, "has no `limits:` line")


class Step:
    """One PreToolUse envelope through the limits. `deny` is the reason text when the call is
    denied (the call's whole output), `failures` the lines to count, `active` whether the step
    applies to the envelope at all."""

    def __init__(self, root: Path, env: dict):
        self.root = Path(root)
        self.env = env
        self.deny: "str | None" = None
        self.failures: "list[str]" = []
        self.active = False
        self.now = 0.0
        self.resolved: "Resolved | None" = None
        self.allowed = False         # the call is not at a limit and the step may count it
        self.notice: "str | None" = None   # L558's near-limit line, when one is due
        self._notice_rows: "list[dict]" = []
        self._row: "dict | None" = None     # the call's count row, read once (`_read_row`)

    @classmethod
    def begin(cls, root: Path, env: dict) -> "Step":
        st = cls(root, env)
        aid = env.get("agent_id")
        if not Path(root).is_dir() or (Path(root) / OFF_REL).exists():
            return st
        if not aid:
            if env.get("tool_name") == "Agent":
                st.deny = hold_reason(root, env)         # bug-467 (L416)
            return st
        if not isinstance(aid, str):
            return st
        st.active = True
        try:
            st.now = agent_ledger.now()
        except ValueError as e:
            st.failures.append(f"agent limits: {e}; the call is not counted")
            st.active = False
            return st
        res = st.resolved = resolve(root, aid)
        st.failures += res.failures
        path = limits_file(root, aid)
        try:
            rows, bad = jsonl_ledger.read(path)
        except OSError as e:
            st.failures.append(f"agent limits: {path} cannot be read ({type(e).__name__}: {e}); "
                               "the call is allowed")
            return st
        if bad:
            st.failures.append(f"agent limits: {bad} unreadable line(s) in {path}")
        # bug-548: a bad limits line is said ONCE per agent (a `{t, problem}` row), not on every
        # call: 276 counted failures in 3 h made the SessionStart report read as rules that never
        # ran. The line's other keys, the agent's other limits and every unit keep running.
        said = {r.get("problem") for r in rows if "problem" in r}
        for p in res.problems:
            if p not in said:
                st.failures.append(p)
                st._append({"t": st.now, "problem": p})
        if res.degraded:
            st.allowed = True        # not enforced on this call (D9), but still counted
            return st
        t = tally(rows, st.now)
        if res.rounds > MAX_ROUNDS:      # L612: first, since no raise lifts it
            at, n, mx = ROUNDS, float(res.rounds), MAX_ROUNDS
        else:
            at = next((k for k in KEYS if t[k] >= res.limits[k]), None)
            n, mx = (t[at], res.limits[at]) if at is not None else (0.0, 0)
        if at is not None:
            if env.get("tool_name") == SEND_MESSAGE:
                return st            # allowed, and not counted: the counts stay at the limit
            st.deny = (_rounds_reason(res.name, res.rounds, res.brief) if at == ROUNDS
                       else _reason(res.name, at, n, mx, res.brief))
            # a stop row per limit reached: an agent stopped at tool_calls and then given an A<n>
            # is stopped again, at rounds, and the watch must see that stop (L612)
            prev = stopped_state(rows)[0]
            first = prev is None or prev.get("stop") != at
            row = ({"t": st.now, "stop": at, "n": round(n, 2), "max": mx}
                   if first else {"t": st.now, "denied": True})
            st._append(row)
            return st
        st.allowed = True
        target = _edit_target(env)
        if (env.get("tool_name") in EDIT_TOOLS and target and res.brief_path is not None
                and _same_file(target, env.get("cwd"), res.brief_path)):
            st.deny = _own_brief_reason(res, t)
            st.allowed = False
            return st
        lines: "list[str]" = []
        if res.retired and not any(r.get("notice") == RETIRED_NOTICE for r in rows):
            lines.append(retired_notice(res.name, res.retired, res.brief))   # L610 cut 2
            st._notice_rows.append({"t": st.now, "notice": RETIRED_NOTICE,
                                    "keys": list(res.retired)})
        keys = near_keys(rows, t, res.limits)
        if keys:
            lines.append(near_notice(res.name, keys, t, res.limits, res.brief))
            st._notice_rows += [{"t": st.now, "notice": k, "n": round(t[k], 2),
                                 "max": res.limits[k]} for k in keys]
        if lines:
            st.notice = "\n".join(lines)
        return st

    def _append(self, row: dict) -> None:
        """One whole line, one `O_APPEND` write. A failure is counted, never raised."""
        p = limits_file(self.root, str(self.env.get("agent_id")))
        line = (json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                os.write(fd, line)
            finally:
                os.close(fd)
        except OSError as e:
            self.failures.append(f"agent limits: the row was not written to {p} "
                                 f"({type(e).__name__}: {e})")

    def _read_row(self) -> dict:
        """The call's `{t, commit, lane}` row, read once, when `count` writes it. A command that
        cannot be read is one failure and a plain call."""
        if self._row is None:
            try:
                self._row = count_row(self.env, self.now)
            except Exception as e:      # noqa: BLE001 -- a parse that fails is counted
                self.failures.append(f"agent limits: the call could not be read "
                                     f"({type(e).__name__}: {e}); counted as a plain call")
                self._row = {"t": self.now, "commit": False, "lane": False}
        return self._row

    def notice_given(self) -> "list[str]":
        """Record that the near-limit notice was delivered (one row per limit it names), so it
        is not repeated at this limit value. Returns the failures to say: a row not written
        leaves the notice armed, and it is given again on the next call."""
        before = len(self.failures)
        for row in self._notice_rows:
            self._append(row)
        self._notice_rows = []
        return self.failures[before:]

    def count(self) -> "list[str]":
        """Count the call (D6): called after the units decided, for a call whose final outcome
        was neither deny nor gate. Returns the failures to say. A call the step did not allow
        (not active, at a limit, degraded) writes nothing."""
        if not (self.active and self.allowed):
            return []
        before = len(self.failures)
        self._append(self._read_row())
        return self.failures[before:]


# ---- the reap (D12) ---------------------------------------------------------------------------


def reap_files(root: Path, *, now: float, keep_s: float) -> int:
    """Remove the limits files whose mtime is older than `keep_s` at `now`; returns how many.
    Called by the launch ledger's own reap. Raises OSError for a directory it cannot list or a
    file it cannot remove."""
    d = limits_dir(root)
    if not d.is_dir():
        return 0
    removed = 0
    for p in sorted(d.glob("*.jsonl")):
        try:
            age = now - p.stat().st_mtime
        except FileNotFoundError:
            continue                # another reap removed it between the listing and the stat
        if age > keep_s:
            try:
                p.unlink()
            except FileNotFoundError:
                continue
            removed += 1
    return removed
