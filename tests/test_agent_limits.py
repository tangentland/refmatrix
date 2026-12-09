"""Task 1m (POP row 1m, L403): agent run limits. The PreToolUse dispatcher counts each
subagent's calls and active minutes, and denies further work at a limit until an amendment to
the brief raises it. L610 cut 2 (2026-12-08): no `lane_runs` or `commits` limit; a brief's
retired key is ignored and said once, and a call's commit and lane start stay in its row. L612
(2026-12-08): past 4 rounds (the dispatch and each `- **A<n>` amendment) every tool but
`SendMessage` is denied. Spec: `workflow/plans/task-1m-agent-run-limits.md`
(`#acceptance`); evidence: `workflow/measurements/1m-agent-limits-evidence.md`.

Every case fires the GENERATED PreToolUse dispatcher command (`iu.dispatch_hooks`,
`iu.fire_dispatch`: `/bin/bash -c`, the envelope on stdin) in a sandbox project with a real
`install-hooks --apply`. Launch rows come from the generated PostToolUse(`Agent`) command fed
the R0 fixtures in `tests/fixtures/agent_ledger/`. A brief file holds the `limits:` lines. State
is seeded, never patched: count rows are written into `<store>/agents/limits/<agent_id>.jsonl`
(`{t, commit, lane}` per counted call, `{t, stop, n, max}` at the first deny, `{t, denied}` at
each later one: D6; `{t, notice, n, max}` when L558's near-limit notice was delivered). The clock knob (`RMX_AGENTS_NOW`) stands in for every wait. Only the
utilization cases run a script (`scripts/utilization.py`) as a child process.

Every command string below is the shape of one a subagent ran on 2026-11-29/30 (the spec's
`#ac-2`, the evidence's `#m-counts`), with its paths redacted.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests import instruction_units_support as iu
from tests import task21_1_support as h

REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "agent_ledger"
UTIL = REPO / "scripts" / "utilization.py"
NOW = "RMX_AGENTS_NOW"          # the ledger clock (epoch seconds): `agent_ledger.NOW_ENV`
T0 = 1_796_025_600              # 2026-11-30T08:00:00Z
MIN = 60
CLONE = "/Volumes/littlebig/refmatrix-green-1m"
SHA = "d315cb6c"

# Real commands (redacted paths), each with the commit / lane-run count the parse gives.
LANE_LOCAL = (f"LANE_GROUP=A timeout 900 scripts/lane-local.sh {CLONE} {SHA} green-1m-run1 "
              f"tests/test_agent_limits.py > /private/tmp/claude-501/green-1m-run1.out")
LANE_MINI = (f"LANE_GROUP=B timeout -k 10 3000 scripts/lane-mini.sh {CLONE} {SHA} green-1m-run2 "
             f"tests/test_hook_wiring.py 2>&1 | tail -5")
COMMIT_HEREDOC = ("git add -A && git status --short | head -5; git commit -q -F - <<'EOF'\n"
                  "green-1m: the limits step\n\n"
                  "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nEOF")
COMMIT_C = f"git -C {CLONE} commit -m x"
GREP_LANES = f'cd {CLONE} && grep -n "guard" scripts/lane-local.sh scripts/lane-mini.sh'
PY_HEREDOC = ("python3 - <<'EOF'\nimport subprocess\n# git commit -m x\n"
              "print('git commit -m x')\nprint('scripts/lane-local.sh a b c d')\nEOF")
COMMIT_TWICE = f"git -C {CLONE} commit -qm a; git -C {CLONE} commit -qm b"
COMMIT_AND_LANE = (f"git -C {CLONE} commit -qm a && timeout 900 scripts/lane-local.sh "
                   f"{CLONE} {SHA} both-run tests/test_agent_limits.py")
LANE_NO_ARGS = "scripts/lane-local.sh"


# ---- the rig: a sandbox project with the generated dispatcher, launches, briefs, counts ------

def brief_text(first: "str | None" = None, *, middle: "tuple[str, ...]" = (),
               amendments: "tuple[str, ...] | None" = None) -> str:
    """A brief the way the briefs are written: `limits:` at column 0, an Amendments section."""
    out = ["# Brief: limits probe {#root}", ""]
    if first:
        out += [first, ""]
    out += ["You are a probe agent. Report as text.", ""] + list(middle)
    out += ["## Amendments {#amendments}", ""]
    out += list(amendments) if amendments is not None else ["None yet."]
    return "\n".join(out) + "\n"


class Rig:
    """The sandbox store and project, `install-hooks --apply` run, the dispatcher rendered with
    every b3 event (`iu.dispatch_hooks`)."""

    def __init__(self, units: "tuple[str, ...]" = (), samples: "tuple[str, ...]" = ()):
        self.root, self.proj = iu.sandbox()
        if units:
            iu.install_dispatch(self.proj, *units)
        for uid in samples:                    # a `sample/` unit (the context inject)
            dst = self.proj / ".claude" / "triggers" / f"{uid}.md"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes((iu.SAMPLE / "triggers" / f"{uid}.md").read_bytes())
        r = iu.apply(self.root)
        assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
        self.hooks = iu.dispatch_hooks(self.proj)
        self.agents = self.root / "agents"
        self.n = 0

    # -- launches and briefs
    def brief(self, name: str, text: str) -> Path:
        p = self.proj / "workflow" / "agents" / f"{name}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def launch_cmd(self) -> str:
        hits = [hk["command"] for e in self.hooks.get("PostToolUse", [])
                if iu.matches(e.get("matcher"), "Agent") for hk in e.get("hooks", [])
                if "handoff agent --event launch" in hk.get("command", "")]
        assert len(hits) == 1, f"want one PostToolUse(Agent) ledger entry: {hits}"
        return hits[0]

    def launch(self, aid: str, name: str, *, brief: "Path | str | None" = None,
               subagent_type: str = "ch-builder", form: str = "async",
               transcript: "Path | None" = None, at: float = T0) -> None:
        """The generated launch command on a probed envelope (R0), the ids and the prompt's
        brief replaced. `form`: `async` (a background agent) or `teammate` (named, in-process:
        its PreToolUse `agent_type` is its name, not `subagent_type`)."""
        env = json.loads((FIXTURES / f"post_agent_{form}.json").read_text(encoding="utf-8"))
        prompt = "Do not use any tools."
        if brief is not None:
            prompt = f"Brief: {brief}, clone /Volumes/littlebig/probe-clone. " + prompt
        env["tool_input"].update(name=name, subagent_type=subagent_type, prompt=prompt)
        for k in ("agentId", "agent_id"):
            if k in env["tool_response"]:
                env["tool_response"][k] = aid
        env["cwd"] = str(self.proj)
        if transcript is not None:
            env["transcript_path"] = str(transcript)
        r = iu.run_entry(self.launch_cmd(), self.root, env, timeout=60, **{NOW: str(at)})
        assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
        assert r.stdout == b"", f"the launch entry printed on stdout: {r.stdout[:300]!r}"

    # -- the dispatcher
    def call(self, aid: "str | None", tool: str, tool_input: dict, *, at: float = T0,
             agent_type: str = "general-purpose", session: str = "lim-session",
             cwd: "Path | str | None" = None) -> subprocess.CompletedProcess:
        """One PreToolUse envelope through the generated dispatcher (`aid` None: the main
        session, an envelope with no `agent_id`)."""
        kw = {} if aid is None else {"agent_id": aid, "agent_type": agent_type}
        env_in = iu.tool_env(self.proj, session, "PreToolUse", tool, tool_input, cwd=cwd, **kw)
        return iu.fire_dispatch(self.root, self.hooks, env_in, timeout=90, **{NOW: str(at)})

    def read(self, aid, *, at: float = T0, **kw):
        return self.call(aid, "Read", {"file_path": str(self.proj / "README.md")}, at=at, **kw)

    def bash(self, aid, command: str, *, at: float = T0, **kw):
        return self.call(aid, "Bash", {"command": command}, at=at, **kw)

    # -- the rows
    def lim_file(self, aid: str) -> Path:
        return self.agents / "limits" / f"{aid}.jsonl"

    def rows(self, aid: str) -> "list[dict]":
        return iu.ledger_rows(self.lim_file(aid))[0]

    def counts(self, aid: str) -> "list[dict]":
        return [r for r in self.rows(aid)
                if "stop" not in r and "denied" not in r and "notice" not in r
                and "problem" not in r]

    def notices(self, aid: str) -> "list[dict]":
        return [r for r in self.rows(aid) if "notice" in r]

    def stops(self, aid: str) -> "list[dict]":
        return [r for r in self.rows(aid) if "stop" in r]

    def denied(self, aid: str) -> "list[dict]":
        return [r for r in self.rows(aid) if "denied" in r]

    def seed(self, aid: str, *, plain: int = 0, commits: int = 0, lanes: int = 0,
             t: float = T0, step: float = 0.0) -> None:
        """Count rows as D6 writes them, one per counted call, `step` seconds apart."""
        rows = ([{"t": t, "commit": False, "lane": False}] * plain
                + [{"t": t, "commit": True, "lane": False}] * commits
                + [{"t": t, "commit": False, "lane": True}] * lanes)
        rows = [dict(r, t=t + i * step) for i, r in enumerate(rows)]
        self.lim_file(aid).parent.mkdir(parents=True, exist_ok=True)
        with open(self.lim_file(aid), "a", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

    def dispatcher_failures(self) -> "list[dict]":
        return [r for r in iu.failure_rows(self.root) if r.get("kind") == "dispatcher"]


def assert_limit_deny(r: subprocess.CompletedProcess, *, limit: str, n: "int | None",
                      mx: int, brief: "Path | str", name: "str | None" = None) -> str:
    """D5: a deny (never an `ask`) whose fixed reason holds the limit, `n/max`, the brief,
    `SendMessage` and `LIMIT`. Returns the reason."""
    out = iu.assert_denied(r, "SendMessage", "LIMIT", str(brief))
    reason = str(out.get("permissionDecisionReason"))
    if name:
        assert f"[rmx limit] {name}:" in reason, reason[:300]
    if limit == "active_min":
        assert re.search(rf"active_min \d+(?:\.\d+)?/{mx}\b", reason), reason[:300]
        assert re.search(rf"LIMIT active_min \d+(?:\.\d+)?/{mx}\b", reason), reason[:300]
    else:
        assert f"{limit} {n}/{mx}" in reason, reason[:300]
        assert f"LIMIT {limit} {n}/{mx}" in reason, reason[:300]
    raw = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert '"ask"' not in raw, f"an ask path was used: {raw[:400]!r}"
    assert reason.index("LIMIT ") < reason.index("raise"), reason[:600]
    for item in RAISE_ITEMS:                       # L558: the request the lead judges
        assert item in reason, f"the deny does not ask for {item!r}: {reason[:600]!r}"
    return reason


# L558: the four items of a raise request, in the near-limit notice and the deny at a limit.
RAISE_ITEMS = ("the shas done", "what is left", "the amount you need", "and why")


def assert_near_notice(r: subprocess.CompletedProcess, name: str, keys: str,
                       counts: "dict[str, str]") -> str:
    """L558: an allowed call (no permissionDecision) whose context begins with the near-limit
    line: `[rmx limit] <name>: near a run limit (<keys>)`, every count against its limit, the
    four request items. Returns the context."""
    iu.assert_not_blocked(r, f"the near-limit call of {name}")
    out = iu.hso(r)
    assert out is not None and "permissionDecision" not in out, f"no notice: {out}"
    ctx = str(out.get("additionalContext") or "")
    assert ctx.startswith(f"[rmx limit] {name}: near a run limit ({keys}): "), ctx[:400]
    line = ctx.split("\n", 1)[0]
    for k in ("tool_calls", "active_min"):
        want = counts.get(k)
        if want is not None:
            assert f"{k} {want}" in line, f"the notice lacks {k} {want}: {line!r}"
        else:
            assert re.search(rf"\b{k} \d+(?:\.\d+)?/\d+", line), f"no {k} count: {line!r}"
    for k in ("commits", "lane_runs"):                   # L610 cut 2: no such limit
        assert not re.search(rf"\b{k} \d", line), f"the notice counts {k}: {line!r}"
    for item in RAISE_ITEMS + ("raise request", "the lead decides"):
        assert item in line, f"the notice does not carry {item!r}: {line!r}"
    return ctx


def _alternatives(pattern: str) -> "set[str]":
    return set(re.split(r"(?<!\\)\|", pattern)) - {""}


def prefilter_line(proj: Path, event: str = "PreToolUse") -> "str | None":
    """The pattern of `event`'s line of the generated prefilter sidecar (None: no such line)."""
    from refmatrix import instructions
    side = Path(proj) / instructions.SIDECAR_REL
    if not side.exists():
        return None
    for ln in side.read_text(encoding="utf-8").splitlines():
        if ln.startswith(event + "\t"):
            return ln.split("\t", 1)[1]
    return None


# ---- AC-1: the render ------------------------------------------------------------------------

def _apply_with_option(root: Path, events: str, **pp) -> subprocess.CompletedProcess:
    args = list(iu.APPLY_ARGS)
    args.insert(1, "--no-git")
    return iu.rmx(root, *args, "--instructions", events, **pp)


def test_pretooluse_entry_renders_with_no_pretooluse_unit_and_the_sidecar_holds_agent_id():
    """AC-1 `[render]` (amends I1.b3 D1): a release that ships no unit, `--instructions` listing
    PreToolUse and PostToolUse, still renders exactly one PreToolUse dispatcher entry (D8: the
    limits step needs it) and its prefilter sidecar line is the `agent_id` literal and the
    brief-path literal `workflow/agents/` (bug-467: the lead's dispatch hold); no
    PostToolUse entry (no unit lands on it); `install-hooks --check` is clean after `--apply`."""
    import tempfile
    root, proj = iu.sandbox()
    site = iu.build_no_unit_site(Path(tempfile.mkdtemp(prefix="nounit-")))
    pp = dict(PYTHONPATH=iu.overlay_pythonpath(site))
    r = _apply_with_option(root, ",".join(iu.DISPATCH_EVENTS), **pp)
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    on = iu.settings_hooks(proj)
    pre = iu.dispatch_hooks_of(on, "PreToolUse")
    post = iu.dispatch_hooks_of(on, "PostToolUse")
    assert (len(pre), len(post)) == (1, 0), (
        f"D8: want one PreToolUse and no PostToolUse dispatcher entry with no unit; got "
        f"{len(pre)} / {len(post)}")
    line = prefilter_line(proj)
    assert line is not None, "D8: the sidecar has no PreToolUse line"
    from refmatrix import instructions as _ins
    want = {"agent_id", _ins.prefilter_ere(["workflow/agents/"])}
    assert _alternatives(line) == want, (
        f"D8, bug-467: the PreToolUse line is agent_id and the brief-path literal: {line!r}")
    c = iu.check(root, **pp)
    assert c.returncode == 0, f"install-hooks --check after --apply: {iu.out_of(c)[-1200:]}"
    # D8: the entry follows the recorded option: PreToolUse absent from it, no entry
    r = _apply_with_option(root, "PostToolUse", **pp)
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    assert iu.dispatch_hooks_of(iu.settings_hooks(proj), "PreToolUse") == [], (
        "D8: PreToolUse is not in the option, yet its dispatcher entry rendered")


def test_pretooluse_sidecar_line_is_the_units_ere_plus_agent_id():
    """AC-1 `[render]`: with units on PreToolUse the line is their literals' ERE plus
    `agent_id`: every literal the compiled table delivers on PreToolUse is still there, and
    `agent_id` is one more alternative."""
    from refmatrix import instructions
    root, proj = iu.sandbox()
    iu.install_local(proj, ("sample-deny", "sample-gate", "sample-skill"))
    r = _apply_with_option(root, ",".join(iu.DISPATCH_EVENTS))
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    units = json.loads(instructions.compile_layers(instructions.load_layers(proj)))["units"]
    lits = instructions.delivery_prefilter(units)["PreToolUse"]
    assert lits, "fixture: the project's units hold no PreToolUse literal"
    want = ({instructions.prefilter_ere([lit]) for lit in lits}
            | {"agent_id", instructions.prefilter_ere(["workflow/agents/"])})
    line = prefilter_line(proj)
    assert line is not None, "D8: the sidecar has no PreToolUse line"
    assert _alternatives(line) == want, (
        f"D8: the PreToolUse line is the units' ERE plus agent_id; got {line!r}")
    c = iu.check(root)
    assert c.returncode == 0, f"install-hooks --check after --apply: {iu.out_of(c)[-1200:]}"


def test_pretooluse_line_that_reads_every_call_stays_empty():
    """AC-1 `[render]`: a PreToolUse bind with no prefilter makes every call go to Python, its
    sidecar line is "" and stays "" (adding `agent_id` would turn it into a filter); a subagent
    call is counted through it."""
    from refmatrix import instructions
    root, proj = iu.sandbox()
    src = (iu.DISPATCH / "triggers" / "dispatch-gate-any.md").read_text(encoding="utf-8")
    text = src.replace("      prefilter: 'launchit'\n", "").replace(
        "id: dispatch-gate-any", "id: dispatch-gate-nopre")
    assert "prefilter" not in text, "fixture: the unit still names a prefilter"
    dst = proj / ".claude" / "triggers" / "dispatch-gate-nopre.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8")
    r = _apply_with_option(root, ",".join(iu.DISPATCH_EVENTS))
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    units = json.loads(instructions.compile_layers(instructions.load_layers(proj)))["units"]
    assert instructions.delivery_prefilter(units)["PreToolUse"] is None, (
        "fixture: the table still has a PreToolUse prefilter")
    assert prefilter_line(proj) == "", (
        f"D8: a line that reads every call must stay empty; got {prefilter_line(proj)!r}")
    # and every subagent call still reaches the step: it is counted
    hooks = iu.dispatch_hooks(proj)
    env_in = iu.tool_env(proj, "lim-session", "PreToolUse", "Read",
                         {"file_path": str(proj / "README.md")}, agent_id="lim-empty-line",
                         agent_type="general-purpose")
    iu.assert_nothing(iu.fire_dispatch(root, hooks, env_in, timeout=90, **{NOW: str(T0)}),
                      "a subagent Read under an empty prefilter line")
    rows = iu.ledger_rows(root / "agents" / "limits" / "lim-empty-line.jsonl")[0]
    assert len(rows) == 1, f"D6: the call was not counted: {rows}"


# ---- AC-2: counting, on real inputs ----------------------------------------------------------

_COUNT_CASES = [
    ("lane-local", "Bash", LANE_LOCAL, False, True),
    ("lane-mini-behind-timeout-opts", "Bash", LANE_MINI, False, True),
    ("grep-of-the-lane-scripts", "Bash", GREP_LANES, False, False),
    ("lane-script-with-no-argument", "Bash", LANE_NO_ARGS, False, False),
    ("commit-heredoc", "Bash", COMMIT_HEREDOC, True, False),
    ("python-heredoc-saying-git-commit", "Bash", PY_HEREDOC, False, False),
    ("git-C-commit", "Bash", COMMIT_C, True, False),
    ("two-commits-count-once", "Bash", COMMIT_TWICE, True, False),
    ("commit-and-lane-in-one-call", "Bash", COMMIT_AND_LANE, True, True),
    ("read", "Read", None, False, False),
]


@pytest.mark.parametrize("case,tool,command,commit,lane", _COUNT_CASES,
                         ids=[c[0] for c in _COUNT_CASES])
def test_a_subagent_call_counts_what_the_parse_reads(case, tool, command, commit, lane):
    """AC-2 `[count-<case>]` (D3, D6): after one envelope the agent's limits file holds ONE
    `{t, commit, lane}` row; a commit is a simple command with git verb `commit` (a heredoc body
    or a grep of the lane scripts is none), a lane run is `lane-local.sh` / `lane-mini.sh` with
    an argument behind `timeout [opts] <dur>`; a call counts at most one of each. The call is
    allowed and prints nothing."""
    rig = Rig()
    aid = "lim-count-" + case.replace("_", "-")[:24]
    tool_input = {"file_path": str(rig.proj / "README.md")} if tool == "Read" else {
        "command": command}
    r = rig.call(aid, tool, tool_input)
    iu.assert_nothing(r, case)
    rows = rig.counts(aid)
    assert len(rows) == 1, f"{case}: want ONE count row in {rig.lim_file(aid)}, got {rows}"
    assert (bool(rows[0].get("commit")), bool(rows[0].get("lane"))) == (commit, lane), (
        f"{case}: want commit={commit} lane={lane}; row {rows[0]}")
    assert isinstance(rows[0].get("t"), (int, float)), rows[0]
    assert rig.stops(aid) == [] and rig.denied(aid) == []


@pytest.mark.parametrize("mentions_agent_id", [False, True], ids=["plain", "mentions-agent_id"])
def test_the_main_session_is_never_counted_or_limited(mentions_agent_id):
    """AC-2 (`[count-main-session]`), D5, D8: an envelope with no `agent_id` writes no row and
    prints nothing; one that merely MENTIONS `agent_id` (a path) passes the prefilter, starts
    Python, and the step skips it. At the limit, the lead is not denied."""
    rig = Rig()
    path = rig.proj / ("agent_id_notes.md" if mentions_agent_id else "README.md")
    r = rig.call(None, "Read", {"file_path": str(path)})
    iu.assert_nothing(r, "main session")
    limits = rig.agents / "limits"
    assert not limits.exists() or not list(limits.iterdir()), (
        f"the main session left rows: {list(limits.iterdir())}")
    r2 = rig.bash(None, COMMIT_HEREDOC)
    iu.assert_nothing(r2, "main session commit")
    assert not (rig.agents / "limits").exists() or not list((rig.agents / "limits").iterdir())


# ---- AC-3: a deny at each limit --------------------------------------------------------------

def _reach(rig: Rig, limit: str, aid: str) -> "tuple[int, int | None, float]":
    """Bring `aid` to its limit by real, allowed calls (brief: `limits: <limit>=…`). Returns
    (max, n at the limit or None for active_min, the clock of the next call)."""
    # under the limit every call is allowed; the one at `near_at` (L558) carries the notice
    if limit == "tool_calls":
        for _ in range(3):
            iu.assert_not_blocked(rig.read(aid), "a call under the limit")
        return 3, 3, T0
    for k in range(3):
        iu.assert_nothing(rig.read(aid, at=T0 + k * 10 * MIN), "a call under the limit")
    return 30, None, T0 + 30 * MIN


@pytest.mark.parametrize("limit,line", [("tool_calls", "tool_calls=3"),
                                        ("active_min", "active_min=30")])
def test_at_a_limit_every_call_but_sendmessage_is_denied(limit, line):
    """AC-3 `[deny-<limit>]` (D5, D6). The brief sets the limit low and the agent reaches it by
    real calls. At the limit: the next `Read` prints `permissionDecision: deny` whose reason
    holds the limit, `n/max`, the brief path, `SendMessage` and `LIMIT`, and no output holds an
    `ask`; the denied call writes no count row; one `stop` row is written at the first deny and
    one `denied` row per later denied call; `SendMessage` prints nothing."""
    rig = Rig()
    aid = f"lim-deny-{limit.replace('_', '-')}"
    brief = rig.brief(f"lim-deny-{limit}", brief_text(first=f"limits: {line}"))
    rig.launch(aid, "deny-agent", brief=brief)
    mx, n, at = _reach(rig, limit, aid)
    before = len(rig.counts(aid))
    r = rig.read(aid, at=at)
    assert_limit_deny(r, limit=limit, n=n, mx=mx, brief=brief, name="deny-agent")
    assert len(rig.counts(aid)) == before, "a denied call was counted"
    stops = rig.stops(aid)
    assert len(stops) == 1 and rig.denied(aid) == [], (
        f"the first deny writes ONE stop row and no denied row: {rig.rows(aid)[-3:]}")
    assert stops[0]["stop"] == limit and stops[0]["max"] == mx, stops[0]
    assert stops[0]["n"] >= mx and (n is None or stops[0]["n"] == n), stops[0]
    for _ in range(2):
        assert_limit_deny(rig.read(aid, at=at), limit=limit, n=n, mx=mx, brief=brief)
    assert len(rig.stops(aid)) == 1 and len(rig.denied(aid)) == 2, (
        f"a later denied call appends `denied`: {rig.rows(aid)[-4:]}")
    assert len(rig.counts(aid)) == before, "a denied call was counted"
    iu.assert_nothing(rig.call(aid, "SendMessage", {"to": "main", "message": "LIMIT"}, at=at),
                      "SendMessage at a limit")


# L612 (the user, 2026-12-08): an agent gets at most 4 rounds, the dispatch plus each `- **A<n>`
# work amendment; a Raise, Ruling or Correction entry is no round. Entries as the briefs write them.
def _a(n: int) -> str:
    return f"- **A{n} (2026-12-08, the lead; new work):** fold item {n}. Run its test once."


_RAISE = ("- **Raise (2026-12-08, the lead, on the agent's request):** tool_calls 300 -> 400.",
          "", "limits: tool_calls=400", "")
_NOT_ROUNDS = (*_RAISE, "- **Ruling (2026-12-08, the lead):** L612 applies.",
               "- **Correction (2026-12-08, the lead):** the test is in tests/x.py.")
_FENCED_A9 = ("```markdown", "- **A9 (an example entry, not an amendment)**", "```")
_ROUND_CASES = [
    # (case, amendments, rounds when denied or None when allowed)
    ("three-a", (_a(1), _a(2), _a(3)), None),
    ("four-a", (_a(1), _a(2), _a(3), _a(4)), 5),
    ("raises-not-rounds", (_a(1), *_NOT_ROUNDS, _a(2), _a(3)), None),
    ("fenced-a9", (_a(1), _a(2), *_FENCED_A9, _a(3)), None),
    ("six-a-and-a-raise", (_a(1), _a(2), *_RAISE, _a(3), _a(4), _a(5), _a(6)), 7),
]


@pytest.mark.parametrize("case,amendments,rounds", _ROUND_CASES,
                         ids=[c[0] for c in _ROUND_CASES])
def test_past_four_rounds_every_call_but_sendmessage_is_denied(case, amendments, rounds):
    """L612 through the PreToolUse dispatch: the dispatch plus 3 `- **A<n>` entries is 4 rounds
    and an Edit and a Bash call pass; a 4th `A<n>` is round 5 and denies both, with one reason
    line (the round count, L612's cap, "report what is done and stop", a fresh agent from the
    brief), one `rounds` stop row then a `denied` row, and `SendMessage` still passes. A Raise,
    Ruling or Correction entry and a fenced `- **A9` are no round. `utilization.py snapshot`
    names the stop: `rounds n/4, stopped rounds`. Plants: count every `- **` entry as a round
    (`raises-not-rounds` denied), deny at 4 rounds (`three-a` denied)."""
    rig = Rig()
    aid = f"lim-rounds-{case}"
    name = f"rounds-{case}"
    brief = rig.brief(name, brief_text(first="limits: tool_calls=400 active_min=180",
                                       amendments=amendments))
    rig.launch(aid, name, brief=brief)
    edit = {"file_path": str(rig.proj / "README.md"), "old_string": "a", "new_string": "b"}
    calls = (("Edit", edit), ("Bash", {"command": "git status --short"}))
    if rounds is None:
        for tool, ti in calls:
            iu.assert_not_blocked(rig.call(aid, tool, ti), f"{case}: {tool} at 4 rounds or fewer")
        assert rig.stops(aid) == [] and len(rig.counts(aid)) == 2, rig.rows(aid)
        return
    for i, (tool, ti) in enumerate(calls):
        out = iu.assert_denied(rig.call(aid, tool, ti), "SendMessage", str(brief))
        reason = str(out.get("permissionDecisionReason"))
        assert "\n" not in reason.strip(), f"the reason is not one line: {reason!r}"
        for want in (f"[rmx limit] {name}: rounds {rounds}/4", "L612", "4 rounds",
                     "Report what is done and stop",
                     "the lead gives new work to a fresh agent from your brief"):
            assert want in reason, f"{case}: {tool}'s reason lacks {want!r}: {reason!r}"
        assert "raise request" not in reason and "the amount you need" not in reason, (
            f"no raise lifts the round cap, so the reason asks for none: {reason!r}")
        stops = rig.stops(aid)
        assert len(stops) == 1 and stops[0]["stop"] == "rounds", rig.rows(aid)
        assert stops[0]["n"] == rounds and stops[0]["max"] == 4, stops[0]
        assert len(rig.denied(aid)) == i, f"one denied row per later deny: {rig.rows(aid)}"
    assert rig.counts(aid) == [], f"a denied call was counted: {rig.rows(aid)}"
    iu.assert_nothing(rig.call(aid, "SendMessage", {"to": "main", "message": "LIMIT rounds"}),
                      "SendMessage past the round cap")
    r = util("snapshot", "--store", rig.root)
    assert r.returncode == 0, (r.returncode, r.stderr[-800:])
    pat = (rf"limit {name}: calls 0/400 active 0/180 min rounds {rounds}/4, stopped rounds "
           r"since \S+, denied 1")
    lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith("limit ")]
    assert any(re.fullmatch(pat, ln) for ln in lines), (
        f"the snapshot does not name the rounds stop /{pat}/: {lines}\n{r.stdout[-1200:]}")


# L610 cut 2: the calls a lane_runs or commits limit used to stop (bug-488's lane deny, the
# commits stop of after-240 and fix-626), now made far past any old count.
_PAST_OLD_COUNTS = (
    ("lane-local", "Bash", {"command": LANE_LOCAL}),
    ("lane-mini", "Bash", {"command": LANE_MINI}),
    ("commit", "Bash", {"command": COMMIT_C}),
    ("commit-and-lane", "Bash", {"command": COMMIT_AND_LANE}),
)
_RETIRED_CASES = [
    # (case, the brief's first line, its amendments, the tool_calls limit, a retired key named)
    ("old-dispatch-line", "limits: tool_calls=60 commits=1 lane_runs=1 active_min=600", None,
     60, True),
    ("old-amendment-line", "limits: tool_calls=60 active_min=600",
     ("limits: lane_runs=0 commits=0",), 60, True),
    ("class-defaults", None, None, 400, False),
]


@pytest.mark.parametrize("case,first,amend,mx,retired", _RETIRED_CASES,
                         ids=[c[0] for c in _RETIRED_CASES])
def test_a_lane_start_and_a_commit_past_any_old_count_are_allowed(case, first, amend, mx,
                                                                  retired):
    """L610 cut 2 (the user, 2026-12-08): there is no `lane_runs` or `commits` limit. An agent
    past every old count (20 commits and 20 lane runs; the old build defaults were 30 and 12, and
    the brief says 1 or 0) starts lane runs, local and mini, and commits, through the PreToolUse
    dispatch: each call passes, prints nothing and is counted with its commit and lane marks
    (the flow report's measures), and no stop row or failure is written. A brief that names a
    retired key, in its dispatch line or an amendment, is told so ONCE, on its first call, in
    one context line; the old line still parses. `tool_calls` still stops the agent."""
    rig = Rig()
    aid = f"lim-l610-{case}"
    brief = rig.brief(aid, brief_text(first=first, amendments=amend))
    rig.launch(aid, f"{case}-agent", brief=brief)
    rig.seed(aid, commits=20, lanes=20)
    r = rig.read(aid)
    if retired:
        iu.assert_not_blocked(r, f"{case}: the first call")
        ctx = str((iu.hso(r) or {}).get("additionalContext") or "")
        assert ctx.startswith(f"[rmx limit] {case}-agent: "), ctx[:400]
        line = ctx.split("\n", 1)[0]
        for want in ("commits=", "lane_runs=", "no run limit", "ignored", str(brief)):
            assert want in line, f"{case}: the retired-key line lacks {want!r}: {line!r}"
    else:
        iu.assert_nothing(r, f"{case}: the first call")
    for what, tool, ti in _PAST_OLD_COUNTS:
        before = rig.counts(aid)
        iu.assert_nothing(rig.call(aid, tool, ti), f"{case}: {what} past every old count")
        after = rig.counts(aid)
        assert len(after) == len(before) + 1, f"{case}: {what} was not counted"
        assert after[-1].get("commit") == ("commit" in what), (what, after[-1])
        assert after[-1].get("lane") == ("lane" in what), (what, after[-1])
    assert rig.stops(aid) == [] and rig.denied(aid) == [], rig.rows(aid)[-3:]
    said = [r for r in rig.notices(aid) if r.get("notice") == "retired"]
    assert len(said) == (1 if retired else 0), f"{case}: the retired line rows: {said}"
    assert rig.dispatcher_failures() == [], f"{case}: a retired key counted a failure"
    rig.seed(aid, plain=mx - len(rig.counts(aid)))
    assert_limit_deny(rig.read(aid), limit="tool_calls", n=mx, mx=mx, brief=brief,
                      name=f"{case}-agent")


def test_the_first_call_after_a_stalled_ask_is_not_denied_for_the_wait():
    """AC-3 / D2 (Q170 = a): the limit is ACTIVE minutes. A 277-minute wait between two calls
    (build-h1c2's stalled ask) is charged 10 minutes, so under `active_min=30` the call after it
    is allowed."""
    rig = Rig()
    aid = "lim-stall"
    brief = rig.brief("lim-stall", brief_text(first="limits: active_min=30"))
    rig.launch(aid, "stall-agent", brief=brief)
    iu.assert_nothing(rig.read(aid, at=T0), "first call")
    iu.assert_nothing(rig.read(aid, at=T0 + 277 * MIN), "the call after a 277 min wait")


def test_the_limit_deny_is_the_whole_output_and_comes_before_the_units():
    """AC-3 `[deny-*]`, D6 (mutant: the step runs after the units): an agent at its limit that
    makes a call a gate unit would gate gets the limit deny alone, and the unit is not run: its
    text is absent and its ledger holds no row for the call."""
    rig = Rig(units=("dispatch-gate-any",))
    aid = "lim-first"
    brief = rig.brief("lim-first", brief_text(first="limits: tool_calls=3"))
    rig.launch(aid, "first-agent", brief=brief)
    rig.seed(aid, plain=3)
    r = rig.bash(aid, "launchit --now")
    assert_limit_deny(r, limit="tool_calls", n=3, mx=3, brief=brief, name="first-agent")
    assert "DISPATCH-GATE-TEXT" not in r.stdout.decode(), "a unit's text rode with the limit"
    assert iu.ledger_outcomes(rig.root, "dispatch-gate-any") == [], (
        "a unit ran on a call the limit denied")


def test_the_deny_does_not_depend_on_another_units_prefilter():
    """AC-3 (mutant: no `agent_id` literal in the sidecar): a `Read` carries none of the
    prefilter's other literals, so only the `agent_id` alternative sends it to Python. Past the
    limit it is still denied."""
    rig = Rig()
    aid = "lim-prefilter"
    brief = rig.brief("lim-prefilter", brief_text(first="limits: tool_calls=3"))
    rig.launch(aid, "prefilter-agent", brief=brief)
    rig.seed(aid, plain=3)
    line = prefilter_line(rig.proj)
    env_in = iu.tool_env(rig.proj, "lim-session", "PreToolUse", "Read",
                         {"file_path": str(rig.proj / "README.md")}, agent_id=aid,
                         agent_type="general-purpose")
    raw = json.dumps(env_in)
    others = [re.sub(r"\\(.)", r"\1", a) for a in _alternatives(line or "")
              if a != "agent_id"]
    hit = [lit for lit in others if lit in raw]
    assert not hit, f"fixture: the Read envelope carries the unit literal(s) {hit}"
    r = iu.fire_dispatch(rig.root, rig.hooks, env_in, timeout=90, **{NOW: str(T0)})
    assert_limit_deny(r, limit="tool_calls", n=3, mx=3, brief=brief)


# ---- AC-4: the gap cap -----------------------------------------------------------------------

def test_a_gap_over_ten_minutes_counts_ten():
    """AC-4 `[gap-cap]` (D2): `active_min=30`; calls at t, +5, +10 min, then after a 3 h gap,
    then at +5 min are allowed (5 + 5 + 10 + 5 = 25); the next call at +5 min reaches 30 and is
    denied."""
    rig = Rig()
    aid = "lim-gap"
    brief = rig.brief("lim-gap", brief_text(first="limits: active_min=30"))
    rig.launch(aid, "gap-agent", brief=brief)
    t = [T0, T0 + 5 * MIN, T0 + 10 * MIN]
    t.append(t[-1] + 180 * MIN)
    t.append(t[-1] + 5 * MIN)
    for k, at in enumerate(t):
        iu.assert_not_blocked(rig.read(aid, at=at), f"call {k + 1} under the cap")
    r = rig.read(aid, at=t[-1] + 5 * MIN)
    assert_limit_deny(r, limit="active_min", n=None, mx=30, brief=brief)


# ---- AC-5: where a limit comes from ----------------------------------------------------------

REVIEW_TYPES = ("ch-bsd", "ch-architect", "ch-runner", "ch-code-reviewer", "ch-alignment",
                "ch-security-auditor", "ch-performance-tuner", "ch-work-summary", "Explore",
                "Plan")


def test_with_no_launch_row_the_build_defaults_apply():
    """AC-5 (a) `[source-no-launch-row]`: 399 call rows seeded for an agent with no launch row:
    the next call is allowed, the one after it denied (400 calls)."""
    rig = Rig()
    aid = "lim-nolaunch"
    rig.seed(aid, plain=399)
    iu.assert_not_blocked(rig.read(aid), "the 400th call")
    assert len(rig.counts(aid)) == 400
    r = rig.read(aid)
    iu.assert_denied(r, "SendMessage", "LIMIT", "tool_calls 400/400")


def test_the_class_comes_from_the_launch_subagent_type_not_the_teammates_name():
    """AC-5 (b) `[source-class]` (D4; mutant: `agent_type` as the class key). The review class
    (ten types) stops at 300 calls; any other type, and a teammate named `ch-bsd` that was
    launched as `ch-builder`, is build (400). A teammate's PreToolUse `agent_type` is its NAME,
    so a review launch is denied under a name that looks like a builder."""
    rig = Rig()
    problems: "list[str]" = []
    for k, st in enumerate(REVIEW_TYPES):
        aid = f"lim-rev-{k}"
        brief = rig.brief(f"lim-rev-{k}", brief_text())
        rig.launch(aid, f"builder-looking-{k}", brief=brief, subagent_type=st, form="teammate")
        rig.seed(aid, plain=300)
        out = iu.hso(rig.read(aid, agent_type=f"builder-looking-{k}"))
        if not (out and out.get("permissionDecision") == "deny"
                and "tool_calls 300/300" in str(out.get("permissionDecisionReason"))):
            problems.append(f"{st}: a review type at 300 calls was not denied: {out}")
    for k, st in enumerate(("ch-builder", "general-purpose", "ch-implementer",
                            "something-new")):
        aid = f"lim-bld-{k}"
        brief = rig.brief(f"lim-bld-{k}", brief_text())
        rig.launch(aid, f"ch-bsd-lookalike-{k}", brief=brief, subagent_type=st,
                   form="teammate")
        rig.seed(aid, plain=300)
        r = rig.read(aid, agent_type="ch-bsd")
        if (iu.hso(r) or {}).get("permissionDecision"):
            problems.append(f"{st}: a build type at 300 calls was blocked: {r.stdout[:200]!r}")
    assert not problems, "\n".join(problems)


def test_the_class_defaults_are_the_table_in_d4():
    """AC-5 `[source-defaults]` (D4's table, L411, less L610 cut 2's commits and lane runs):
    build 400 calls / 180 active min, review 300 / 120. One below each is allowed, at each is
    denied."""
    rig = Rig()
    problems: "list[str]" = []

    def probe(aid: str, st: str, limit: str, mx: int, deny: bool, *, at: float = T0,
              step: float = 0.0, **seed) -> None:
        rig.launch(aid, f"name-{aid}", brief=rig.brief(aid, brief_text()), subagent_type=st)
        rig.seed(aid, step=step, **seed)
        out = iu.hso(rig.read(aid, at=at))
        got = bool(out and out.get("permissionDecision") == "deny")
        if got != deny:
            problems.append(f"{aid} ({st}, {limit} {mx}): want "
                            f"{'a deny' if deny else 'a pass'}, got {out}")
            return
        want = "active_min" if limit == "active_min" else f"{limit} {mx}/{mx}"
        if deny and want not in str(out.get("permissionDecisionReason")):
            problems.append(f"{aid}: the deny does not name {want!r}: {out}")

    ten = 10 * MIN
    probe("d-build-calls-under", "ch-builder", "tool_calls", 400, False, plain=399)
    probe("d-build-calls-at", "ch-builder", "tool_calls", 400, True, plain=400)
    probe("d-rev-calls-under", "ch-bsd", "tool_calls", 300, False, plain=299)
    probe("d-rev-calls-at", "ch-bsd", "tool_calls", 300, True, plain=300)
    # active minutes: rows ten minutes apart, the call ten minutes after the last row, so the
    # sum is (rows) x 10: 170 / 180 for build, 110 / 120 for review
    probe("d-build-active-under", "ch-builder", "active_min", 180, False,
          plain=17, step=ten, at=T0 + 17 * ten)
    probe("d-build-active-at", "ch-builder", "active_min", 180, True,
          plain=18, step=ten, at=T0 + 18 * ten)
    probe("d-rev-active-under", "ch-bsd", "active_min", 120, False,
          plain=11, step=ten, at=T0 + 11 * ten)
    probe("d-rev-active-at", "ch-bsd", "active_min", 120, True,
          plain=12, step=ten, at=T0 + 12 * ten)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("variant", ["absolute", "relative", "mid-brief", "other-keys-keep"])
def test_the_briefs_first_limits_line_overrides_the_class_default(variant):
    """AC-5 (c) `[source-brief-first-line]` (D4): the first column-0 `limits:` line anywhere in
    the brief is the dispatch's, whether the launch row's brief is absolute or relative (resolved
    against the project root); indented or list-item lines are not limits lines; a key the line
    does not name keeps its class default."""
    rig = Rig()
    aid = f"lim-first-{variant}"
    if variant == "mid-brief":
        text = brief_text(middle=("- limits: tool_calls=1", "  limits: tool_calls=1",
                                  "`limits: tool_calls=1`", "", "limits: tool_calls=3", ""))
    elif variant == "other-keys-keep":
        text = brief_text(first="limits: active_min=1000")
    else:
        text = brief_text(first="limits: tool_calls=3")
    path = rig.brief(f"lim-first-{variant}", text)
    ref = "workflow/agents/" + path.name if variant == "relative" else path
    rig.launch(aid, f"{variant}-agent", brief=ref)
    if variant == "other-keys-keep":
        rig.seed(aid, plain=399)
        iu.assert_not_blocked(rig.read(aid), "399 calls under the kept default of 400")
        assert_limit_deny(rig.read(aid), limit="tool_calls", n=400, mx=400, brief=ref)
        return
    rig.seed(aid, plain=2)
    iu.assert_not_blocked(rig.read(aid), "2 calls under `tool_calls=3`")
    r = rig.read(aid)
    assert_limit_deny(r, limit="tool_calls", n=3, mx=3, brief=ref)
    assert rig.dispatcher_failures() == [], (
        "an indented or list-item `limits:` text is not a misplaced limits line")


def test_a_line_below_amendments_raises_a_limit_and_the_last_line_wins():
    """AC-5 (d) `[source-amendment]` (D4, D5): a denied agent's brief gains a `limits:` line
    below `## Amendments {#amendments}`; its next call is allowed (no latch: the state is the
    counts and the brief); a second amendment line for the same key wins over the first."""
    rig = Rig()
    aid = "lim-amend"
    brief = rig.brief("lim-amend", brief_text(first="limits: tool_calls=3"))
    rig.launch(aid, "amend-agent", brief=brief)
    rig.seed(aid, plain=3)
    assert_limit_deny(rig.read(aid), limit="tool_calls", n=3, mx=3, brief=brief)
    brief.write_text(brief.read_text() + "\nlimits: tool_calls=6\n", encoding="utf-8")
    iu.assert_nothing(rig.read(aid), "after an amendment raised tool_calls to 6")
    brief.write_text(brief.read_text() + "\nlimits: tool_calls=3\n", encoding="utf-8")
    assert_limit_deny(rig.read(aid), limit="tool_calls", n=4, mx=3, brief=brief)
    assert rig.dispatcher_failures() == [], "an amendment line is not a failure"


# ---- L558: an agent asks the lead for a raise ------------------------------------------------

def test_the_near_limit_notice_is_given_once_per_limit_and_a_raise_rearms_it():
    """L558: the call at which a count first reaches 80% of its limit carries one context line
    (the four counts against their limits and the raise request); the next call carries nothing;
    another limit reaching 80% gets its own line; a raise (an amendment) that drops the count
    below 80% is silent, and the notice comes again at 80% of the raised value. Each delivered
    notice is one `{notice, n, max}` row, and no notice row is a counted call."""
    rig = Rig()
    aid = "lim-near"
    brief = rig.brief("lim-near", brief_text(first="limits: tool_calls=10 active_min=100"))
    rig.launch(aid, "near-agent", brief=brief)
    rig.seed(aid, plain=7)
    iu.assert_nothing(rig.read(aid), "7 of 10 calls: under 80%")
    assert_near_notice(rig.read(aid), "near-agent", "tool_calls",
                       {"tool_calls": "8/10", "active_min": "0/100"})
    iu.assert_nothing(rig.read(aid), "the call after the tool_calls notice")
    brief.write_text(brief.read_text() + "\nlimits: tool_calls=40\n", encoding="utf-8")
    iu.assert_nothing(rig.read(aid), "10 of 40 calls after the raise: under 80%")
    # eight calls ten minutes apart: 80 active minutes, 80% of active_min=100
    rig.seed(aid, plain=8, t=T0 + 10 * MIN, step=10 * MIN)
    late = T0 + 80 * MIN
    assert_near_notice(rig.read(aid, at=late), "near-agent", "active_min",
                       {"tool_calls": "19/40", "active_min": "80/100"})
    iu.assert_nothing(rig.read(aid, at=late), "the call after the active_min notice")
    brief.write_text(brief.read_text() + "\nlimits: active_min=200\n", encoding="utf-8")
    iu.assert_nothing(rig.read(aid, at=late), "80 of 200 active minutes after the raise")
    rig.seed(aid, plain=10, t=late)
    assert_near_notice(rig.read(aid, at=late), "near-agent", "tool_calls",
                       {"tool_calls": "32/40", "active_min": "80/200"})
    iu.assert_nothing(rig.read(aid, at=late), "the call after the re-armed notice")
    got = [(r["notice"], r["n"], r["max"]) for r in rig.notices(aid)]
    assert got == [("tool_calls", 8, 10), ("active_min", 80, 100), ("tool_calls", 32, 40)], got
    assert len(rig.counts(aid)) == 25 + 9, "a notice row was read as a counted call"
    assert rig.dispatcher_failures() == [], "the notice path counted a failure"


@pytest.mark.parametrize("case", ["context-unit", "gate-unit"])
def test_the_near_limit_notice_rides_with_a_context_and_waits_out_a_gate(case):
    """L558: with a context unit on the call the notice comes first and the unit's text after
    it, in one context; a gate unit's output hides the notice, no notice row is written, and
    the gate's retry carries it."""
    rig = (Rig(samples=("sample-context",)) if case == "context-unit"
           else Rig(units=("dispatch-gate-any",)))
    aid = f"lim-near-{case}"
    brief = rig.brief(aid, brief_text(first="limits: tool_calls=5"))
    rig.launch(aid, f"{case}-agent", brief=brief)
    rig.seed(aid, plain=4)
    if case == "context-unit":
        edit = {"file_path": str(rig.proj / "migrations" / "0007_add.sql"),
                "old_string": "a", "new_string": "b"}
        ctx = assert_near_notice(rig.call(aid, "Edit", edit), f"{case}-agent", "tool_calls",
                                 {"tool_calls": "4/5"})
        assert "SAMPLE-CONTEXT-TEXT" in ctx.split("\n", 1)[1], (
            f"the unit's context is not after the notice: {ctx[:800]!r}")
    else:
        first = rig.bash(aid, "launchit --now")
        iu.assert_denied(first, "DISPATCH-GATE-TEXT")
        assert "near a run limit" not in first.stdout.decode(), "the notice rode with a gate"
        assert rig.notices(aid) == [], "a notice row for a notice the gate hid"
        assert_near_notice(rig.bash(aid, "launchit --now"), f"{case}-agent", "tool_calls",
                           {"tool_calls": "4/5"})
    assert [r["notice"] for r in rig.notices(aid)] == ["tool_calls"], rig.rows(aid)[-3:]


@pytest.mark.parametrize("where", ["no-amendments-section", "above-the-section"])
def test_a_later_line_outside_the_amendments_is_ignored_and_counted(where):
    """AC-5 (e) `[source-misplaced-line]` (D4, D9; mutant: a raise line read outside the
    amendments): a second `limits:` line that is not below `## Amendments {#amendments}` is
    ignored, the call is still denied by the first, and ONE dispatcher failure is counted."""
    rig = Rig()
    aid = f"lim-misplaced-{where}"
    if where == "above-the-section":
        text = brief_text(first="limits: tool_calls=3", middle=("limits: tool_calls=9", ""))
    else:
        text = ("# Brief: limits probe {#root}\n\nlimits: tool_calls=3\n\nMore text.\n\n"
                "limits: tool_calls=9\n")
    brief = rig.brief(f"lim-misplaced-{where}", text)
    rig.launch(aid, "misplaced-agent", brief=brief)
    rig.seed(aid, plain=3)
    r = rig.read(aid)
    assert_limit_deny(r, limit="tool_calls", n=3, mx=3, brief=brief)
    rows = rig.dispatcher_failures()
    assert len(rows) == 1, f"want ONE counted failure for the misplaced line: {rows}"


# ---- AC-6: an agent cannot raise its own limits ----------------------------------------------

def test_a_subagent_cannot_edit_its_own_brief():
    """AC-6 `[own-brief]` (D7): a subagent's Edit, Write, MultiEdit or NotebookEdit whose path
    resolves to its launch row's brief (absolute, with `..`, or relative to the envelope's cwd)
    is denied with a reason naming the rule and asking for L558's raise request; another file is
    not touched by the step; the same Edit from the main session gets nothing from this step."""
    rig = Rig()
    aid = "lim-ownbrief"
    brief = rig.brief("lim-ownbrief", brief_text(first="limits: tool_calls=30"))
    rig.launch(aid, "ownbrief-agent", brief=brief)
    other = rig.proj / "README.md"
    dotdot = rig.proj / "workflow" / "agents" / ".." / "agents" / brief.name
    forms = [("Edit", "file_path", str(brief)), ("Write", "file_path", str(brief)),
             ("MultiEdit", "file_path", str(brief)),
             ("NotebookEdit", "notebook_path", str(brief)),
             ("Edit", "file_path", str(dotdot)),
             ("Edit", "file_path", "workflow/agents/" + brief.name)]
    problems: "list[str]" = []
    for tool, key, path in forms:
        ti = {key: path, "old_string": "limits: tool_calls=30",
              "new_string": "limits: tool_calls=99"}
        if tool == "MultiEdit":
            ti = {key: path, "edits": [{"old_string": "a", "new_string": "b"}]}
        if tool == "Write":
            ti = {key: path, "content": "limits: tool_calls=99\n"}
        if tool == "NotebookEdit":
            ti = {key: path, "new_source": "limits: tool_calls=99"}
        out = iu.hso(rig.call(aid, tool, ti, cwd=rig.proj))
        reason = str((out or {}).get("permissionDecisionReason"))
        if not (out and out.get("permissionDecision") == "deny"
                and "limit" in reason.lower() and "brief" in reason.lower()):
            problems.append(f"{tool} {path}: not denied with the rule named: {out}")
        elif not all(item in reason for item in RAISE_ITEMS):       # L558
            problems.append(f"{tool} {path}: the deny does not ask for a raise request: {out}")
    assert not problems, "\n".join(problems)
    assert brief.read_text() == brief_text(first="limits: tool_calls=30"), "the brief was changed"
    iu.assert_nothing(rig.call(aid, "Edit", {"file_path": str(other), "old_string": "a",
                                             "new_string": "b"}), "an Edit of another file")
    main = rig.call(None, "Edit", {"file_path": str(brief), "old_string": "a",
                                   "new_string": "b"})
    iu.assert_nothing(main, "the main session's Edit of the same brief")


# ---- AC-7: a gated call is not counted -------------------------------------------------------

def test_a_gated_call_is_not_counted_and_its_retry_is():
    """AC-7 `[gate-once]` (D6; mutant: the count before the decision / after the units): with a
    gate unit on Bash `launchit`, the first call is gated (the unit's text) and writes no count
    row; its retry is let through and writes one."""
    rig = Rig(units=("dispatch-gate-any",))
    aid = "lim-gate"
    rig.launch(aid, "gate-agent", brief=rig.brief("lim-gate", brief_text()))
    first = rig.bash(aid, "launchit --now")
    iu.assert_denied(first, "DISPATCH-GATE-TEXT")
    assert rig.counts(aid) == [], f"a gated call was counted: {rig.counts(aid)}"
    retry = rig.bash(aid, "launchit --now")
    iu.assert_not_blocked(retry, "the retry of a gated call")
    assert len(rig.counts(aid)) == 1, f"the retry must count once: {rig.counts(aid)}"


# ---- AC-8: it fails open, and every failure is counted ---------------------------------------

@pytest.mark.parametrize("case", ["limits-dir-unwritable", "malformed-value", "unreadable-brief"])
def test_a_limits_failure_allows_the_call_and_is_counted(case):
    """AC-8 `[fail-open-<case>]` (D9; mutant: a failure that denies): a fresh `agents/limits/`
    at mode 0555, `limits: tool_calls=lots`, and a brief path that cannot be read each exit 0
    with no deny and write ONE `hook_failures` row of kind `dispatcher`. In the `lots` case
    `tool_calls` keeps its default: the same agent at 400 calls is denied, and the bad line is
    not said again (bug-548: said once per agent, not on every call)."""
    rig = Rig()
    aid = f"lim-fail-{case}"
    text = brief_text(first="limits: tool_calls=lots" if case == "malformed-value" else None)
    brief = rig.brief(f"lim-fail-{case}", text)
    rig.launch(aid, f"{case}-agent", brief=brief)
    before = len(rig.dispatcher_failures())
    limits = rig.agents / "limits"
    if case == "unreadable-brief":
        os.chmod(brief, 0)
    if case == "limits-dir-unwritable":
        iu.unwritable(limits)
    try:
        r = rig.read(aid)
    finally:
        if case == "unreadable-brief":
            os.chmod(brief, 0o644)
        if case == "limits-dir-unwritable":
            iu.restore(limits)
    iu.assert_not_blocked(r, case)
    assert r.stdout.strip() == b"", f"{case}: the call printed {r.stdout[:300]!r}"
    rows = rig.dispatcher_failures()[before:]
    assert len(rows) == 1, (f"{case}: want ONE dispatcher failure row, got {rows}; stderr "
                            f"{r.stderr.decode()[-500:]!r}")
    if case == "malformed-value":
        rig.seed(aid, plain=399)
        before = len(rig.dispatcher_failures())
        r2 = rig.read(aid)
        assert_limit_deny(r2, limit="tool_calls", n=400, mx=400, brief=brief)
        assert len(rig.dispatcher_failures()) - before == 0, (
            "bug-548: the bad limits line is said again on a later call")


# ---- bug-548: 0 is none allowed, and a bad limits line never stops the agent's rules ---------

@pytest.mark.parametrize("case", ["tool-calls-zero", "tool-calls-malformed", "bad-then-amended"])
def test_a_limits_line_of_zero_or_a_bad_value_keeps_the_rules_running(case):
    """bug-548 (seen 3: perf-relform, leak-audit/arch-586/arch-130, arch-cf2a), through the
    PreToolUse rules dispatch for an agent whose brief holds the line, with a context unit
    installed (`sample-context`, an Edit of a migration). `tool-calls-zero`: `tool_calls=0` is
    none allowed: the first call is denied (`tool_calls 0/0`), and nothing is counted as a
    failure. `tool-calls-malformed`: `tool_calls=x` is said once (one dispatcher failure, naming
    the line), the Edit gets the unit's context, a second call says nothing more, and
    `tool_calls` keeps its class default. `bad-then-amended`: the dispatch line's `tool_calls=x`
    and an amendment's `tool_calls=2`: the amendment decides, no problem is said, the Edit gets
    the unit's context, the second call passes and the third is denied (2/2). Before the fix a
    0 was refused, fell to the default, and every call counted a failure. (The sightings were
    on `lane_runs`, which L610 cut 2 retired; the parse is the same for every key.)"""
    rig = Rig(samples=("sample-context",))
    aid = f"lim-548-{case}"
    first = {"tool-calls-zero": "limits: tool_calls=0",
             "tool-calls-malformed": "limits: tool_calls=x active_min=500",
             "bad-then-amended": "limits: tool_calls=x"}[case]
    brief = rig.brief(aid, brief_text(first=first, amendments=(
        ("limits: tool_calls=2",) if case == "bad-then-amended" else None)))
    rig.launch(aid, f"{case}-agent", brief=brief)
    edit = {"file_path": str(rig.proj / "migrations" / "0007_add.sql"),
            "old_string": "a", "new_string": "b"}
    before = len(rig.dispatcher_failures())

    def unit_runs(when: str) -> None:
        # the unit's context is given once per context, so each case makes one such Edit
        out = iu.hso(rig.call(aid, "Edit", edit))
        assert "SAMPLE-CONTEXT-TEXT" in str((out or {}).get("additionalContext") or ""), (
            f"{case}: the agent's rules did not run {when} (no unit context): {out}")

    if case == "tool-calls-zero":
        assert_limit_deny(rig.call(aid, "Edit", edit), limit="tool_calls", n=0, mx=0,
                          brief=brief)
    elif case == "tool-calls-malformed":
        unit_runs("with the bad line")
        fails = rig.dispatcher_failures()[before:]
        assert len(fails) == 1 and "tool_calls=x" in str(fails[0].get("stderr")), fails
        iu.assert_not_blocked(rig.read(aid), "a second call")
        assert len(rig.dispatcher_failures()) - before == 1, "bug-548: the line is said twice"
        rig.seed(aid, plain=398)
        assert_limit_deny(rig.read(aid), limit="tool_calls", n=400, mx=400, brief=brief)
        return
    else:
        unit_runs("under the amendment's limit")
        iu.assert_not_blocked(rig.read(aid), "the amendment's second call")
        assert_limit_deny(rig.read(aid), limit="tool_calls", n=2, mx=2, brief=brief)
    assert rig.dispatcher_failures()[before:] == [], "a failure was counted"


# ---- AC-9: the off switch --------------------------------------------------------------------

def test_the_off_file_switches_counting_and_denying_off():
    """AC-9 `[off]` (D8): with `<store>/agents/limits.off` present an agent past its limit is
    not denied and no row is written; remove the file and the deny is back."""
    rig = Rig()
    aid = "lim-off"
    brief = rig.brief("lim-off", brief_text(first="limits: tool_calls=3"))
    rig.launch(aid, "off-agent", brief=brief)
    rig.seed(aid, plain=3)
    off = rig.agents / "limits.off"
    off.write_text("", encoding="utf-8")
    seeded = rig.rows(aid)
    iu.assert_nothing(rig.read(aid), "an agent past its limit with the off file present")
    iu.assert_nothing(rig.bash(aid, COMMIT_C), "a commit with the off file present")
    assert rig.rows(aid) == seeded, "the step wrote a row while the off file existed"
    off.unlink()
    assert_limit_deny(rig.read(aid), limit="tool_calls", n=3, mx=3, brief=brief)


# ---- D12: the reap ---------------------------------------------------------------------------

def test_the_launch_ledgers_reap_removes_an_old_limits_file():
    """D12 `[reap]`: a limits file whose mtime is older than `agent_ledger.KEEP_S` is removed by
    the ledger's own reap (a launch append); a younger one stays. The clock is the knob."""
    from refmatrix import agent_ledger
    rig = Rig()
    now = T0 + 20 * 24 * 3600
    old = rig.lim_file("lim-reap-old")
    young = rig.lim_file("lim-reap-young")
    for p, age in ((old, agent_ledger.KEEP_S + 3600), (young, 3600)):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"t": now - age, "commit": False, "lane": False}) + "\n")
        os.utime(p, (now - age, now - age))
    rig.launch("lim-reap-launch", "reap-agent", at=now)
    assert not old.exists(), "a limits file older than KEEP_S survived the ledger's reap"
    assert young.exists(), "a younger limits file was reaped"


# ---- AC-10: the lead sees it -----------------------------------------------------------------

def util(*args, timeout: float = 240, **extra) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(UTIL), *map(str, args)],
                          env=h.clean_env(**extra), capture_output=True, text=True,
                          timeout=timeout, cwd=str(REPO))


def _seed_stop(rig: Rig, aid: str, *, limit: str, n: int, mx: int, t: float,
               denied: int = 0) -> None:
    rows = [{"t": t, "stop": limit, "n": n, "max": mx}] + [{"t": t + 1 + i, "denied": True}
                                                           for i in range(denied)]
    rig.lim_file(aid).parent.mkdir(parents=True, exist_ok=True)
    with open(rig.lim_file(aid), "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def test_snapshot_prints_a_limit_line_per_agent_near_or_at_a_limit():
    """AC-10 `[lead-sees]` (D10): `scripts/utilization.py snapshot --store <store>` prints one
    line per agent that reached 80% of any limit or is stopped, `limit <name>: calls a/b active
    g/h min rounds r/4[, stopped <limit> since <ts>, denied k]`; an agent below 80% gets none; `limits off`
    appears when the off switch exists. L610 cut 2: no line counts commits or lanes, and an
    agent whose old brief names `commits=1 lane_runs=1` and is past both gets no line and no
    problem."""
    rig = Rig()
    now = time.time()
    stopped = rig.brief("snap-stopped", brief_text(first="limits: tool_calls=3"))
    rig.launch("lim-snap-stopped", "snap-stopped", brief=stopped)
    rig.seed("lim-snap-stopped", plain=3, t=now - 600)
    _seed_stop(rig, "lim-snap-stopped", limit="tool_calls", n=3, mx=3, t=now - 590, denied=2)
    rig.launch("lim-snap-near", "snap-near", brief=rig.brief("snap-near", brief_text()))
    rig.seed("lim-snap-near", plain=320, t=now - 600)
    rig.launch("lim-snap-quiet", "snap-quiet", brief=rig.brief("snap-quiet", brief_text()))
    rig.seed("lim-snap-quiet", plain=1, t=now - 600)
    old = rig.brief("snap-old", brief_text(
        first="limits: tool_calls=400 commits=1 lane_runs=1 active_min=180"))
    rig.launch("lim-snap-old", "snap-old", brief=old)
    rig.seed("lim-snap-old", commits=5, lanes=5, t=now - 600)
    r = util("snapshot", "--store", rig.root)
    assert r.returncode == 0, (r.returncode, r.stderr[-800:])
    lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith("limit ")]
    num = r"\d+(?:\.\d+)?"
    pat = (r"limit snap-stopped: calls 3/3 active " + num
           + r"/180 min rounds 1/4, stopped tool_calls since \S+, denied 2")
    assert any(re.fullmatch(pat, ln) for ln in lines), (
        f"no stopped-agent limit line matching /{pat}/ in {lines}\n{r.stdout[-1500:]}")
    near = [ln for ln in lines if ln.startswith("limit snap-near:")]
    assert len(near) == 1 and re.fullmatch(
        r"limit snap-near: calls 320/400 active " + num + r"/180 min rounds 1/4", near[0]), (
        f"the 80% agent's line: {near}")
    assert not [ln for ln in lines if "snap-quiet" in ln], "an agent below 80% got a line"
    assert not [ln for ln in lines if "snap-old" in ln], "a retired limit gave a line"
    assert not [ln for ln in lines if "commits" in ln or "lanes" in ln], lines
    assert "unreadable source" not in r.stdout, r.stdout[-800:]
    assert "limits off" not in r.stdout
    (rig.agents / "limits.off").write_text("", encoding="utf-8")
    off = util("snapshot", "--store", rig.root)
    assert "limits off" in off.stdout, off.stdout[-800:]


# The process table of bug-397's sighting: each slot user keeps idle macOS per-user agents for
# days, a lane run is `lane-local.sh` -> `sudo -u rmxtest<N>` -> `bash -c` -> `lockf` -> python.
_SLOT_PS = "\n".join([
    "    1     0 root      0.0   1024 14-00:00:00 0:10.00 /sbin/launchd",
    "  500     1 rmxtest1  0.0   2048 14-02:03:04 0:01.00 /usr/sbin/distnoted agent",
    "  501     1 rmxtest1  0.1   2048 14-02:03:04 0:01.00 /usr/sbin/cfprefsd agent",
    "  502     1 rmxtest1  0.0   2048 3-02:03:04 0:01.00 /usr/libexec/lsd",
    "  503     1 rmxtest1  0.0   2048 3-02:03:04 0:01.00 /usr/libexec/trustd --agent",
    "  600     1 tholley   0.1   4096 05:00 0:00.10 /bin/bash scripts/lane-local.sh "
    "/Volumes/x/repo abc1234 g9 tests/test_x.py",
    "  601   600 root      0.0   2048 05:00 0:00.01 sudo -n -H -u rmxtest2 bash -c cd /tmp",
    "  602   601 rmxtest2  0.0   2048 05:00 0:00.01 bash -c cd /tmp",
    "  603   602 rmxtest2  0.0   2048 05:00 0:00.01 /usr/bin/lockf /tmp/slot2.lock env",
    "  604   603 rmxtest2 90.0  99999 04:59 1:00.00 /x/.venv-eval/bin/python -m "
    + "py" + "test tests/test_x.py",
    "  605     1 rmxtest2  0.0   2048 14-02:03:04 0:01.00 /usr/sbin/distnoted agent",
    "  700     1 tholley   0.1   4096 00:05 0:00.10 /bin/bash scripts/lane-local.sh "
    "/Volumes/x/repo def5678 g9b tests/test_y.py",
    "  701   700 root      0.0   2048 00:05 0:00.01 sudo -n -H -u rmxtest3 bash -c cd /tmp",
    "  702   701 rmxtest3  0.0   2048 00:05 0:00.01 bash -c cd /tmp",
    "  800     1 rmxtest5  2.0  65536 01:00:00 0:30.00 /x/bin/python -m refmatrix daemon serve",
    "  900     1 rmxtest6  0.0   2048 9-00:00:00 0:01.00 /usr/libexec/secd",
    "  901     1 rmxtest6  0.0   2048 9-00:00:00 0:01.00 /usr/libexec/containermanagerd",
    "  902     1 rmxtest7  0.0   2048 9-00:00:00 0:01.00 /usr/sbin/distnoted agent",
]) + "\n"


def test_snapshot_reads_a_slot_busy_only_for_lane_work(tmp_path):
    """bug-397: `utilization.py snapshot` read every slot busy, always, because each slot user
    keeps idle macOS per-user agents (`distnoted`, `cfprefsd`, `lsd`, `trustd`, `secd`,
    `containermanagerd`). A slot is busy only for a process that descends from a lane script
    (slot 3: the lane's `bash -c`, no python yet) or is a python / rmx process (slot 2's test,
    slot 5's lone daemon); slots 1, 6 and 7 with only agents are idle. `ps` is faked (a process
    boundary, mock registry): a test cannot start processes as another slot user."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "ps.txt").write_text(_SLOT_PS, encoding="utf-8")
    fake = bin_dir / "ps"
    fake.write_text(f"#!/bin/sh\nexec cat '{tmp_path / 'ps.txt'}'\n", encoding="utf-8")
    fake.chmod(0o755)
    store = tmp_path / "store"
    store.mkdir()
    r = util("snapshot", "--json", "--store", store,
             PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    assert r.returncode == 0, (r.returncode, r.stderr[-800:])
    slots = json.loads(r.stdout)["slots"]
    assert slots == {"1": "idle", "2": "busy", "3": "busy", "4": "idle", "5": "busy",
                     "6": "idle", "7": "idle"}, slots


def _start_watch(rig: Rig, tmp: Path, *args, name: str = "watch", until: int = 10, **extra):
    empty = tmp / "groups.conf"
    empty.write_text("", encoding="utf-8")
    log = tmp / f"{name}.jsonl"
    cmd = [sys.executable, str(UTIL), "watch", "--interval", "1", "--until", str(until),
           "--store", str(rig.root), "--groups", str(empty), "--log", str(log), *map(str, args)]
    p = subprocess.Popen(cmd, env=h.clean_env(**extra), cwd=str(REPO), text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p, log


def _samples(log: Path) -> int:
    return len(log.read_text().splitlines()) if log.exists() else 0


def test_watch_exits_on_a_stop_row_written_after_it_started_not_on_an_old_one(tmp_path):
    """AC-10 `[lead-sees]` (D10): `watch` exits 3 on a stop row newer than its own start; a stop
    row already present when it starts is its baseline, so with only that row it runs to its
    deadline and exits 0."""
    rig = Rig()
    now = time.time()
    rig.launch("lim-watch-old", "watch-old", brief=rig.brief("watch-old", brief_text()))
    _seed_stop(rig, "lim-watch-old", limit="tool_calls", n=3, mx=3, t=now - 300)
    p, log = _start_watch(rig, tmp_path, name="old", until=8)
    out, err = p.communicate(timeout=240)
    assert p.returncode == 0, (f"a stop row present before the watch started ended it: exit "
                               f"{p.returncode}\n{out[-1200:]}\n{err[-600:]}")
    rig.launch("lim-watch-new", "watch-new", brief=rig.brief("watch-new", brief_text()))
    p, log = _start_watch(rig, tmp_path, name="new", until=60)
    try:
        deadline = time.time() + 120
        while _samples(log) < 1 and p.poll() is None and time.time() < deadline:
            time.sleep(0.2)
        if p.poll() is not None:
            out, err = p.communicate()
            pytest.fail(f"the watch ended before its first sample: exit {p.returncode}\n"
                        f"{out[-800:]}\n{err[-800:]}")
        rig.lim_file("lim-watch-new").parent.mkdir(parents=True, exist_ok=True)
        _seed_stop(rig, "lim-watch-new", limit="tool_calls", n=3, mx=3, t=time.time())
        out, err = p.communicate(timeout=240)
    finally:
        if p.poll() is None:
            p.kill()
            p.communicate()
    assert p.returncode == 3, (f"a stop row written after the start must end the watch with "
                               f"exit 3: exit {p.returncode}\n{out[-1200:]}\n{err[-600:]}")
    assert "watch-new" in out, f"the alert does not name the stopped agent:\n{out[-1200:]}"


# ---- AC-12: the watch stays armed (D13, bug-452) ---------------------------------------------

def test_watch_keeps_going_on_a_stale_lane_group_registration(tmp_path):
    """AC-12 `[watch-stale-registration]` (D13, bug-452): a `lane-groups.conf` registration of an
    agent long past 150% of its box is an advisory alert: it is logged in every sample, printed
    once when it first appears, and the watch goes on to its deadline and exits 0."""
    rig = Rig()
    groups = tmp_path / "lane-groups.conf"
    groups.write_text("B /Volumes/littlebig/refmatrix-gone-clone gone-agent "
                      "2020-01-01T00:00 60\n", encoding="utf-8")
    log = tmp_path / "watch.jsonl"
    r = util("watch", "--interval", "1", "--until", "10", "--store", rig.root,
             "--groups", groups, "--log", log)
    assert r.returncode == 0, (f"an advisory alert ended the watch: exit {r.returncode}\n"
                               f"{r.stdout[-1200:]}\n{r.stderr[-600:]}")
    text = log.read_text()
    assert _samples(log) >= 2, f"the watch took {_samples(log)} sample(s); it did not go on"
    assert "gone-agent" in text, "the advisory alert is not logged in its sample"
    said = sum("gone-agent" in ln for ln in r.stdout.splitlines())
    assert 1 <= said <= 2, (f"the advisory alert is printed once when it first appears (the "
                            f"deadline's last-sample line may repeat it): printed on {said} lines"
                            f"\n{r.stdout[-1500:]}")


@pytest.mark.parametrize("minutes,exits", [(31, 3), (29, 0)])
def test_watch_stops_on_an_agent_waiting_over_thirty_minutes(tmp_path, minutes, exits):
    """AC-12 `[watch-waiting-<minutes>]` (D13): a launch row whose transcript's last `tool_use`
    has no result and is 31 minutes old (the clock knob) exits 3 naming the agent and the tool;
    at 29 minutes the same case does not exit (a stalled ask no hook can see)."""
    rig = Rig()
    session = "lim-waiting"
    parent = rig.proj / "projects" / "-p" / f"{session}.jsonl"
    aid = "lim-waiting-agent"
    since = T0 + 60
    at = parent.with_suffix("") / "subagents" / f"agent-{aid}.jsonl"
    at.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(since))
    rec = {"type": "assistant", "timestamp": stamp,
           "message": {"role": "assistant", "content": [
               {"type": "tool_use", "id": "toolu_wait01", "name": "Bash",
                "input": {"command": "sleep 1"}}]}}
    at.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    env = json.loads((FIXTURES / "post_agent_async.json").read_text(encoding="utf-8"))
    env.update(session_id=session, cwd=str(rig.proj), transcript_path=str(parent))
    env["tool_input"].update(name="waiting-agent", prompt="Do not use any tools.")
    env["tool_response"]["agentId"] = aid
    r0 = iu.run_entry(rig.launch_cmd(), rig.root, env, timeout=60, **{NOW: str(T0)})
    assert r0.returncode == 0, r0.stderr.decode()[-800:]
    p, log = _start_watch(rig, tmp_path, until=6, **{NOW: str(since + minutes * MIN)})
    out, err = p.communicate(timeout=240)
    assert p.returncode == exits, (f"an agent waiting {minutes} min: want exit {exits}, got "
                                   f"{p.returncode}\n{out[-1200:]}\n{err[-600:]}")
    if exits == 3:
        assert "waiting-agent" in out and "Bash" in out, (
            f"the alert must name the agent and the tool:\n{out[-1200:]}")


# ---- bug-487, L427: an agent idle on a finished background run --------------------------------
# Written by the lead (L418); rewritten 2026-12-01 on fix-487's measurement. red-0904fix ran two
# lanes with `run_in_background` and ended its turn; no turn followed for 2 h, until the lead's
# SendMessage. DURING the stall the agent's own transcript gained nothing: the completions sat in
# the PARENT session's transcript as `queue-operation` `enqueue` records (the lead's
# 40f5047c.jsonl lines 215-216, 23:19:21Z / 23:19:50Z), whose content names the agent's
# `<tool-use-id>`, and were `remove`d (lines 270-271, 01:21:55Z) only when the wake came. Claude
# Code writes them into the agent's transcript as `queued_command` attachments at the dequeue,
# AFTER the wake's first records, stamped with the enqueue time: a transcript that ends in one is
# an agent mid-turn, not a stalled one. So the stall is an enqueue with no remove, naming a
# tool_use of an open agent, past 5 minutes; the watch exits 3 and wakes the lead.

def _notification(tool_use_id: str) -> str:
    return ("<task-notification>\n<task-id>bq0487</task-id>\n"
            f"<tool-use-id>{tool_use_id}</tool-use-id>\n<status>completed</status>\n"
            "<summary>Background command \"Run the lane\" completed (exit code 0)</summary>\n"
            "</task-notification>")


def _queue_op(op: str, stamp: str, session: str, tool_use_id: str) -> dict:
    """A parent-transcript queue record, the shape of the lead's 40f5047c.jsonl line 215."""
    return {"type": "queue-operation", "operation": op, "timestamp": stamp, "sessionId": session,
            "content": _notification(tool_use_id)}


_QUEUED_CASES = [
    # (id, minutes since the enqueue, removed?, woken (attachment + records after it), whose, exits)
    ("enqueued-6-min", 6, False, False, "agent", 3),
    ("enqueued-4-min", 4, False, False, "agent", 0),
    ("removed-6-min", 6, True, False, "agent", 0),
    # Right after a wake: the agent transcript ENDS in the late-written attachment stamped with
    # the old enqueue time, and the parent has the remove. No alert (the attachment is no stall).
    ("woken-mid-turn", 120, True, True, "agent", 0),
    # An enqueue for a tool_use of no open agent (the lead's own run) names no agent: no alert.
    ("not-an-agents", 6, False, False, "lead", 0),
]


@pytest.mark.parametrize("minutes,removed,woken,whose,exits",
                         [c[1:] for c in _QUEUED_CASES], ids=[c[0] for c in _QUEUED_CASES])
def test_watch_stops_on_an_agent_idle_on_a_queued_completion(tmp_path, minutes, removed, woken,
                                                              whose, exits):
    """bug-487 (L427 (1)): an `enqueue` in the launch's parent transcript whose `<tool-use-id>`
    is a tool_use in an open agent's transcript, with no `remove` after it, older than 5 minutes,
    exits 3 naming the agent and the task-notification. At 4 minutes, after the remove, right
    after a wake (the agent transcript ending in the late attachment) or for a tool_use of no
    agent, the watch runs on."""
    rig = Rig()
    session = "lim-queued"
    parent = rig.proj / "projects" / "-p" / f"{session}.jsonl"
    aid = "lim-queued-agent"
    queued = T0 + 120
    tu = "toolu_lane0487" if whose == "agent" else "toolu_leadown0487"

    def ts(t: float) -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))

    at = parent.with_suffix("") / "subagents" / f"agent-{aid}.jsonl"
    at.parent.mkdir(parents=True, exist_ok=True)
    recs = [
        {"type": "assistant", "timestamp": ts(queued - 40), "message": {
            "role": "assistant", "content": [{
                "type": "tool_use", "id": "toolu_lane0487", "name": "Bash",
                "input": {"command": "scripts/lane-mini.sh", "run_in_background": True}}]}},
        {"type": "user", "timestamp": ts(queued - 39), "message": {
            "role": "user", "content": [{
                "type": "tool_result", "tool_use_id": "toolu_lane0487",
                "content": "Command running in background with ID: bq0487."}]}},
        {"type": "assistant", "timestamp": ts(queued - 30), "message": {
            "role": "assistant", "content": [{"type": "text", "text": "Waiting on the lane."}]}}]
    woke = queued + minutes * MIN - 30
    if woken:
        recs += [
            {"type": "user", "timestamp": ts(woke), "message": {
                "role": "user", "content": "<teammate-message teammate_id=\"team-lead\">"
                                           "your lanes finished</teammate-message>"}},
            {"type": "attachment", "timestamp": ts(queued), "attachment": {
                "type": "queued_command", "commandMode": "task-notification",
                "origin": {"kind": "task-notification", "producer": "session-task"},
                "prompt": _notification("toolu_lane0487")}}]
    at.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    ops = [_queue_op("enqueue", ts(queued), session, tu)]
    if removed:
        ops.append(_queue_op("remove", ts(woke if woken else queued + 20), session, tu))
    parent.parent.mkdir(parents=True, exist_ok=True)
    parent.write_text("".join(json.dumps(r) + "\n" for r in ops), encoding="utf-8")
    env = json.loads((FIXTURES / "post_agent_async.json").read_text(encoding="utf-8"))
    env.update(session_id=session, cwd=str(rig.proj), transcript_path=str(parent))
    env["tool_input"].update(name="queued-agent", prompt="Do not use any tools.")
    env["tool_response"]["agentId"] = aid
    r0 = iu.run_entry(rig.launch_cmd(), rig.root, env, timeout=60, **{NOW: str(T0)})
    assert r0.returncode == 0, r0.stderr.decode()[-800:]
    p, log = _start_watch(rig, tmp_path, until=6, **{NOW: str(queued + minutes * MIN)})
    out, err = p.communicate(timeout=240)
    assert p.returncode == exits, (
        f"bug-487: an enqueue {minutes} min old (removed={removed}, woken={woken}, "
        f"whose={whose}): want exit {exits}, got {p.returncode}\n{out[-1200:]}\n{err[-600:]}")
    if exits == 3:
        assert "queued-agent" in out and "task-notification" in out, (
            f"bug-487: the alert must name the agent and the queued completion:\n{out[-1200:]}")


# ---- bug-467, L416: the lead's dispatch states its run limits --------------------------------
# Written by the lead (the user, 2026-12-01: on a bug fix the lead writes the tests, the fixer
# makes them pass). red-240 and red-241 went out from briefs with no `limits:` line: the hook
# enforced the class defaults and neither brief told the agent its limits.

_HOLD_CASES = [
    # (case, brief text or None for a brief that does not exist, held?)
    ("no-line", brief_text(), True),
    ("line-only-in-a-fence", brief_text(middle=("```", "limits: tool_calls=3", "```", "")),
     True),
    ("indented-or-quoted-line", brief_text(middle=("  limits: tool_calls=3",
                                                   "`limits: tool_calls=3`", "")), True),
    ("missing-brief", None, True),
    ("first-line", brief_text(first="limits: tool_calls=3"), False),
    ("line-below-amendments", brief_text(amendments=("limits: tool_calls=50",)), False),
]


def _dispatch(rig: Rig, prompt: str) -> subprocess.CompletedProcess:
    """The lead's Agent call (no `agent_id`) through the generated dispatcher."""
    return rig.call(None, "Agent", {"description": "probe", "name": "probe",
                                    "subagent_type": "ch-builder", "prompt": prompt})


def _spend_the_gate(rig: Rig) -> None:
    """The packaged tdd practice's `dispatch-red-green-gate` holds the lead's FIRST Agent call of
    a context, whatever its `subagent_type` (once per context: the retry goes). Spend it on a
    dispatch that names no brief, so the call under test meets only the limits hold. (fix-467b
    run1: 7 passing cases met the gate, not the hold.)"""
    iu.assert_denied(_dispatch(rig, "Look up where the launch ledger is written."),
                     "dispatch-red-green-gate")


def _assert_passes_the_hold(r: subprocess.CompletedProcess, what: str) -> None:
    """The hold let the call through: no deny, no ask, no L416 text. Other units may still add
    context (the tdd practice's `brief-gate` checklist on the next Agent call: fix-467b run2),
    so the output need not be empty."""
    iu.assert_not_blocked(r, what)
    raw = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert "L416" not in raw, f"{what}: the hold spoke: {raw[:400]!r}"


@pytest.mark.parametrize("ref", ["absolute", "relative"])
@pytest.mark.parametrize("case,text,held", _HOLD_CASES, ids=[c[0] for c in _HOLD_CASES])
def test_the_leads_dispatch_is_held_until_its_brief_states_its_limits(case, text, held, ref):
    """bug-467, L416: a main-session Agent call whose prompt names a brief (the launch row's
    rule: the first `workflow/agents/<x>.md`, relative against the project root) is DENIED
    (never asked) when that brief has no column-0 `limits:` line outside a fence, or cannot be
    read; the reason names the brief and the line to add. A brief with the line, first or
    below `## Amendments`, lets the call through untouched. The rig installs no unit that
    matches Agent, so the dispatcher's prefilter must pass a main-session Agent call itself."""
    rig = Rig()
    name = f"hold-{case}"
    if text is not None:
        rig.brief(name, text)
    rel = f"workflow/agents/{name}.md"
    shown = str(rig.proj / rel) if ref == "absolute" else rel
    if not held:
        _spend_the_gate(rig)
    r = _dispatch(rig, f"You are {name}. Your brief is {shown}: read it first. Report as text.")
    if not held:
        _assert_passes_the_hold(r, f"{case} ({ref}): a brief that states its limits")
        return
    out = iu.assert_denied(r, f"{name}.md", "limits: tool_calls=N active_min=N")
    raw = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert '"ask"' not in raw, f"{case}: the hold used an ask: {raw[:400]!r}"
    assert "L416" in str(out.get("permissionDecisionReason")), out


@pytest.mark.parametrize("case", ["no-brief-named", "limits-off"])
def test_the_leads_dispatch_passes_with_no_brief_or_with_limits_off(case):
    """bug-467: a dispatch that names no brief passes (its agent runs on the class defaults,
    which the hook enforces); with `<store>/agents/limits.off` present a brief with no line
    passes too (the off switch turns the hold off with the counting)."""
    rig = Rig()
    _spend_the_gate(rig)
    if case == "no-brief-named":
        prompt = "Look up where the launch ledger is written. Report as text."
    else:
        rig.brief("hold-off", brief_text())
        (rig.agents).mkdir(parents=True, exist_ok=True)
        (rig.agents / "limits.off").write_text("", encoding="utf-8")
        prompt = "Your brief is workflow/agents/hold-off.md: read it first."
    _assert_passes_the_hold(_dispatch(rig, prompt), case)


def test_the_hold_reads_only_the_first_brief_the_prompt_names():
    """bug-467: the brief the hold judges is the one the launch row will record (the first
    match), so a prompt naming a brief with the line first and one without it second passes,
    and the reverse order is held."""
    rig = Rig()
    _spend_the_gate(rig)
    rig.brief("hold-good", brief_text(first="limits: tool_calls=3"))
    rig.brief("hold-bad", brief_text())
    good, bad = "workflow/agents/hold-good.md", "workflow/agents/hold-bad.md"
    _assert_passes_the_hold(_dispatch(rig, f"Brief {good}; the previous agent's was {bad}."),
                            "the first brief states its limits")
    iu.assert_denied(_dispatch(rig, f"Brief {bad}; the previous agent's was {good}."),
                     "hold-bad.md", "L416")


def test_a_subagent_call_is_never_held_for_a_brief():
    """bug-467: the hold is the lead's; a subagent's Agent call (an envelope with `agent_id`)
    naming a brief with no line is counted as any call and not held."""
    rig = Rig()
    rig.brief("hold-sub", brief_text())
    r = rig.call("lim-sub-spawn", "Agent", {"description": "probe", "name": "probe",
                                             "subagent_type": "Explore",
                                             "prompt": "Brief workflow/agents/hold-sub.md."})
    iu.assert_not_blocked(r, "a subagent's Agent call")
    assert len(rig.counts("lim-sub-spawn")) == 1


# ---- L580 (1): bug-487 prevented, the stop refused while a background run runs ----------------
# rep-365's transcript (2026-12-07) is the shape: a Bash `tool_use` with `run_in_background`, its
# result's `toolUseResult.backgroundTaskId`, and, when the run ends, a `queued_command`
# attachment holding the `<task-notification>` that names its tool-use id.

_STOP_CASES = [
    # (id, what follows the background launch, blocked?)
    ("running", (), True),
    ("running-envelope-says-running", ("envelope-running",), True),
    ("notified", ("notification",), False),
    ("queued-in-parent", ("enqueue",), False),
    ("killed", ("kill",), False),
    ("envelope-says-completed", ("envelope-completed",), False),
    ("no-background-run", ("foreground",), False),
    # fail open, counted: a transcript that cannot be read allows the stop
    ("transcript-unreadable", ("unreadable",), False),
]


@pytest.mark.parametrize("follows,blocked", [c[1:] for c in _STOP_CASES],
                         ids=[c[0] for c in _STOP_CASES])
def test_a_teammate_cannot_stop_while_its_background_run_is_running(follows, blocked):
    """L580 (1), bug-487 prevented: the generated SubagentStop command, fed the probed envelope
    with the agent's transcript, refuses the stop while a background run the agent started is
    still running: ONE `{"decision": "block"}` object whose reason names the task and says to
    poll the run inside the turn, and no stop row in the launch ledger (the agent did not
    stop). A run whose completion reached the transcript, is queued in the parent's, was
    killed, or that the envelope's `background_tasks` lists as completed, and a foreground
    call, let the stop through with its stop row and nothing on stdout. Before L580 the stop
    always passed and only the watch, if armed, saw the stall."""
    rig = Rig()
    session, aid, tu, task = "lim-stop", "alim-stop-agent", "toolu_stop0580", "bstop0580"
    parent = rig.proj / "projects" / "-p" / f"{session}.jsonl"
    at = parent.with_suffix("") / "subagents" / f"agent-{aid}.jsonl"
    at.parent.mkdir(parents=True, exist_ok=True)
    bg = "foreground" not in follows
    recs = [
        {"type": "assistant", "timestamp": "2026-11-30T08:01:00.000Z", "message": {
            "role": "assistant", "content": [{
                "type": "tool_use", "id": tu, "name": "Bash",
                "input": {"command": "scripts/lane-mini.sh a b c d", "description": "the lane",
                          **({"run_in_background": True} if bg else {})}}]}},
        {"type": "user", "timestamp": "2026-11-30T08:01:01.000Z", "message": {
            "role": "user", "content": [{
                "type": "tool_result", "tool_use_id": tu,
                "content": f"Command running in background with ID: {task}." if bg else "ok"}]},
         "toolUseResult": ({"stdout": "", "backgroundTaskId": task} if bg else {"stdout": "ok"})},
    ]
    if "notification" in follows:
        recs.append({"type": "attachment", "timestamp": "2026-11-30T08:09:00.000Z",
                     "attachment": {"type": "queued_command",
                                    "commandMode": "task-notification",
                                    "prompt": _notification(tu)}})
    if "kill" in follows:
        recs.append({"type": "assistant", "timestamp": "2026-11-30T08:05:00.000Z", "message": {
            "role": "assistant", "content": [{
                "type": "tool_use", "id": "toolu_kill0580", "name": "KillShell",
                "input": {"shell_id": task}}]}})
    recs.append({"type": "assistant", "timestamp": "2026-11-30T08:10:00.000Z", "message": {
        "role": "assistant", "content": [{"type": "text", "text": "Done; reporting."}]}})
    if "unreadable" in follows:
        at.mkdir()                      # a path that cannot be read as a transcript
    else:
        at.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    ops = ([_queue_op("enqueue", "2026-11-30T08:09:00.000Z", session, tu)]
           if "enqueue" in follows else [])
    parent.write_text("".join(json.dumps(r) + "\n" for r in ops), encoding="utf-8")
    env = json.loads((FIXTURES / "subagent_stop.json").read_text(encoding="utf-8"))
    env.update(session_id=session, cwd=str(rig.proj), transcript_path=str(parent),
               agent_id=aid, agent_type="stop-agent", agent_transcript_path=str(at))
    for f in follows:
        if f.startswith("envelope-"):
            env["background_tasks"] = [{"id": task, "type": "local_bash",
                                        "status": f.split("-", 1)[1]}]
    stops = [hk["command"] for e in rig.hooks.get("SubagentStop", [])
             for hk in e.get("hooks", []) if "handoff agent --event stop" in hk["command"]]
    assert len(stops) == 1, f"want one SubagentStop ledger entry: {stops}"
    r = iu.run_entry(stops[0], rig.root, env, timeout=60, **{NOW: str(T0 + 600)})
    assert r.returncode == 0, r.stderr.decode()[-800:]
    ledger = rig.agents / "launches.jsonl"
    stop_rows = [json.loads(ln) for ln in (ledger.read_text().splitlines()
                                           if ledger.exists() else []) if '"stop"' in ln]
    if blocked:
        out = json.loads(r.stdout.decode())
        assert out.get("decision") == "block", out
        reason = str(out.get("reason"))
        assert "poll the run inside your turn" in reason.lower() and task in reason, reason
        assert "stop-agent" in reason, reason
        assert stop_rows == [], f"a refused stop wrote a stop row: {stop_rows}"
    else:
        assert r.stdout == b"", f"a stop with no running run printed: {r.stdout[:300]!r}"
        assert [x.get("agent_id") for x in stop_rows] == [aid], stop_rows
    fails = [x for x in iu.failure_rows(rig.root) if x.get("kind") == "agents"]
    if "unreadable" in follows:
        assert len(fails) == 1 and "cannot read the agent transcript" in str(fails[0].get("stderr")), fails
    else:
        assert fails == [], f"the stop check counted a failure: {fails}"
