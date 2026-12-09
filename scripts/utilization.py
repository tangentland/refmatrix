#!/usr/bin/env python3
"""scripts/utilization.py — machine, lane and agent utilization signals, sampled from `ps`,
`sysctl`, `vm_stat`, `memory_pressure` and git, with alerts.

Why (the user, 2026-11-26): "we need a way to produce these utilization signals automatically.
we should have seen all of this overhead sooner. we would have not lost so much time". That
afternoon every overhead was visible from the shell long before anyone looked:
- Spotlight's mdworkers indexing each lane worktree at ~200% CPU, against ~139% for the tests
  (bug-336);
- a scan-prompt grep floor reading a 1.5 GB catalog at 100% CPU per call (bug-337);
- one review queuing ~25 lane runs, and runs waiting an hour for a slot;
- agents idle with their runs long finished;
- verify runs on a sha the branch had already moved past.

  scripts/utilization.py snapshot            one report, human-readable; exit 0
  scripts/utilization.py snapshot --json     the same as one JSON object
  scripts/utilization.py watch --interval 300 --until 7200 [--log FILE]
        sample every --interval s for at most --until s, appending each sample as one JSON line
        to --log (default workflow/review-output/utilization.jsonl). Exit 3 at the first
        sample with a STOP alert, printing the alerts, so a background run notifies whoever armed
        it. Exit 0 at the deadline with no stop alert. Re-arm after handling.

  Both modes take `--store DIR` (default `<repo>/.refmatrix`: the launch ledger and the agent
  run limits files are read from it) and `--groups FILE` (default scripts/lane-groups.conf).

Two classes of alert (task 1m D13, bug-452: on 2026-11-30 the watch exited three times in 20 min
on load and POP drift and on stale registrations, and was not armed when a real stop came):
- STOP (the watch exits 3): an agent stopped at a run limit (task 1m D10: a `stop` row written
  after the watch started; rows already there are its baseline); an open launch-ledger agent
  whose last tool call has been waiting over 30 min (a stalled ask, which no hook can see); an
  open launch-ledger agent with a `task-notification` enqueued in its parent transcript, not
  removed and with no turn after it, for over 5 min (bug-487: Claude Code starts no turn for an
  idle agent's finished background run, so the lead must message it); memory free below its floor; a lane run waiting for a slot past its threshold.
- ADVISORY (printed once when it first appears, logged in every sample, the watch goes on): load,
  Spotlight, hogs, the per-repo lane cap, POP drift, an agent past 150% of a lane-groups.conf box,
  an unreadable lane-groups.conf line. The hook enforces time now, and the ledger alert catches
  stalls.

Reads only; never kills or changes anything. Uses sudo nowhere. Run it as the lead.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))   # the dev tree's agent_ledger / agent_limits, read-only
GROUPS_CONF = REPO / "scripts" / "lane-groups.conf"
DEFAULT_STORE = REPO / ".refmatrix"     # read-only: the launch ledger and the limits files
DEFAULT_GROUPS = GROUPS_CONF
STORE = DEFAULT_STORE
HOLDS = Path("/private/tmp/lane-local-holds")
SLOT_GROUP = {1: "A", 2: "A", 3: "A", 4: "B", 5: "B", 6: "B", 7: "FULL"}

# Alert thresholds. Each is a level the afternoon of 2026-11-26 crossed without anyone seeing it.
LOAD_PER_CPU = 1.5          # 1-min load average over this many times the core count
MEM_FREE_MIN = 20           # memory_pressure's free percentage below this
SPOTLIGHT_CPU_MAX = 60      # summed %CPU of mdworker/mds above this (bug-336 ran ~200%)
HOG_CPU = 80                # one non-test process above this %CPU ...
HOG_SAMPLES = 2             # ... in this many consecutive samples
WAIT_MAX_S = 20 * 60        # a lane run waiting for a slot longer than this
PER_REPO_MAX = 3            # lane runs in flight per repo (lane-local.sh's cap)
AGENT_QUIET_S = 30 * 60     # a registered clone with no lane run and nothing new for this long
POP_DRIFT_MIN_AGE_MIN = 45  # an agent head the POP has not named past one check-in interval (L287)
WAITING_MAX_MIN = 30        # a ledger agent whose last tool call has no result this long (D13)
QUEUED_MAX_MIN = 5          # a ledger agent idle this long on a queued completion (bug-487)
LIMIT_NEAR = 0.8            # an agent at this fraction of any run limit gets a snapshot line (D10)


def sh(*cmd: str, timeout: float = 20) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError) as e:  # a missing tool is said, never hidden
        return f"<{cmd[0]} failed: {e}>"


def etime_s(et: str) -> int:
    d = 0
    if "-" in et:
        dd, et = et.split("-", 1)
        d = int(dd)
    parts = [int(x) for x in et.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return d * 86400 + h * 3600 + m * 60 + s


def cputime_s(t: str) -> float:
    """`ps time=` (`[[dd-]hh:]mm:ss.cc`) as seconds of CPU used since the process started."""
    d = 0
    if "-" in t:
        dd, t = t.split("-", 1)
        d = int(dd)
    parts = [float(x) for x in t.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    h, m, sec = parts
    return d * 86400 + h * 3600 + m * 60 + sec


def procs() -> list[dict]:
    out = sh("ps", "-axo", "pid=,ppid=,user=,pcpu=,rss=,etime=,time=,command=")
    rows = []
    for line in out.splitlines():
        f = line.split(None, 7)
        if len(f) < 8:
            continue
        try:
            rows.append({"pid": int(f[0]), "ppid": int(f[1]), "user": f[2], "cpu": float(f[3]),
                         "rss_mb": int(f[4]) // 1024, "age_s": etime_s(f[5]),
                         "cpu_s": cputime_s(f[6]), "cmd": f[7]})
        except ValueError:
            continue
    return rows


def machine() -> dict:
    ncpu = int(sh("sysctl", "-n", "hw.ncpu").strip() or 0)
    la = [float(x) for x in re.findall(r"[\d.]+", sh("sysctl", "-n", "vm.loadavg"))[:3]]
    mp = re.search(r"free percentage:\s*(\d+)%", sh("memory_pressure"))
    vm = sh("vm_stat")
    sw = re.search(r"Swapouts:\s+(\d+)", vm)
    return {"ncpu": ncpu, "load": la, "mem_free_pct": int(mp.group(1)) if mp else None,
            "swapouts": int(sw.group(1)) if sw else None}


# bug-397 (seen 2): a slot user's process is lane work only when it descends from a lane script
# or is a python / rmx process (a test, an rmx CLI or daemon a test spawned). Each `rmxtest<N>`
# keeps idle macOS per-user agents alive for days (`distnoted`, `cfprefsd`, `lsd`, `trustd`,
# `secd`, `containermanagerd`), so "everything a slot user runs" read every slot busy, always.
_LANE_SCRIPT_RE = re.compile(r"lane-(?:local|mini)\.sh\b")
_LANE_WORK_RE = re.compile(r"python|py" + r"test|(^|/)rmx( |$)|refmatrix")  # split: the test hook


def lane_pids(ps: list[dict]) -> "set[int]":
    """The pids whose ancestry (by ppid) reaches a lane script process (bug-397)."""
    by = {p["pid"]: p for p in ps}
    out: "set[int]" = set()
    for p in ps:
        q, seen = p, set()
        while q is not None and q["pid"] not in seen:
            seen.add(q["pid"])
            if _LANE_SCRIPT_RE.search(q["cmd"]):
                out.add(p["pid"])
                break
            q = by.get(q["ppid"])
    return out


def classify(p: dict, lane: "set[int] | frozenset[int]" = frozenset()) -> str:
    """The class of process `p`; `lane` is `lane_pids` of the same table (bug-397)."""
    c = p["cmd"]
    if re.search(r"mdworker|/mds\b|mds_stores", c):
        return "spotlight"
    if re.fullmatch(r"rmxtest\d", p["user"]):
        return "tests" if p["pid"] in lane or _LANE_WORK_RE.search(c) else "slot-agent"
    if re.search(r"-m py" + r"test", c):           # split so this file never trips the test hook
        return "tests"
    if "lane-local.sh" in c:
        return "lane-script"
    if re.search(r"(^|/)claude( |$)", c):
        return "claude"
    if "rmx " in c or "refmatrix" in c:
        return "rmx"
    return "other"


def lanes(ps: list[dict], lane: "set[int] | None" = None) -> dict:
    lane = lane_pids(ps) if lane is None else lane
    kids: dict[int, list[dict]] = {}
    for p in ps:
        kids.setdefault(p["ppid"], []).append(p)

    def has_test_descendant(pid: int) -> bool:
        stack = list(kids.get(pid, []))
        while stack:
            q = stack.pop()
            if classify(q, lane) == "tests":
                return True
            stack.extend(kids.get(q["pid"], []))
        return False

    outer = [p for p in ps if re.match(r"/bin/bash \S*lane-local\.sh /", p["cmd"])]
    runs = []
    for p in outer:
        a = p["cmd"].split()
        repo, ref, name = (a[2], a[3], a[4]) if len(a) > 4 else ("?", "?", "?")
        runs.append({"repo": repo, "sha": ref, "name": name, "age_s": p["age_s"],
                     "running": has_test_descendant(p["pid"])})
    busy = {}
    for p in ps:
        m = re.match(r"rmxtest(\d)$", p["user"])
        if m and classify(p, lane) == "tests":
            busy[int(m.group(1))] = True
    slots = {n: ("busy" if busy.get(n) else "idle") for n in SLOT_GROUP}
    return {"runs": runs, "slots": slots}


def clones() -> dict[str, str]:
    return {p: v["group"] for p, v in registrations().items()}


def registrations() -> dict[str, dict]:
    """lane-groups.conf lines: `<group> <repo> [<agent> <start ISO> <budget min>]`. The optional
    three name the agent working in the clone, when it started, and its time box
    (operating-rules #time). The watch alerts at 150% of the box (the rule's stop point)."""
    out: dict[str, dict] = {}
    try:
        for line in GROUPS_CONF.read_text().splitlines():
            f = line.split()
            if len(f) >= 2 and not f[0].startswith("#"):
                r = {"group": f[0]}
                if len(f) >= 5:
                    try:
                        r.update(agent=f[2], start=time.mktime(time.strptime(f[3], "%Y-%m-%dT%H:%M")),
                                 budget_min=int(f[4]))
                    except ValueError:
                        r["bad_budget_line"] = line
                out[f[1]] = r
    except OSError as e:
        out["<groups conf unreadable>"] = {"group": "?", "error": str(e)}
    return out


def clone_activity(path: str) -> dict:
    p = Path(path)
    if not (p / ".git").exists():
        return {"exists": False}
    ct = sh("git", "-C", path, "log", "-1", "--format=%ct %h").split()
    head_age = int(time.time()) - int(ct[0]) if ct and ct[0].isdigit() else None
    logs = sorted((p / "workflow" / "review-output").glob("*.log"), key=lambda f: f.stat().st_mtime,
                  reverse=True)[:1] if (p / "workflow" / "review-output").is_dir() else []
    log_age = int(time.time() - logs[0].stat().st_mtime) if logs else None
    head = sh("git", "-C", path, "rev-parse", "HEAD").strip()
    return {"exists": True, "head": head[:8], "commit_age_s": head_age, "log_age_s": log_age}


def sample(state: dict) -> dict:
    ps = procs()
    m = machine()
    lane = lane_pids(ps)
    cpu: dict[str, float] = {}
    for p in ps:
        k = classify(p, lane)
        cpu[k] = cpu.get(k, 0.0) + p["cpu"]
    ln = lanes(ps, lane)
    hogs = [p for p in ps if p["cpu"] >= HOG_CPU
            and classify(p, lane) not in ("tests", "claude", "slot-agent")]
    # Only our own work can raise a hog alert. A desktop app (a browser tab, an IDE) is listed in
    # the report but is the user's, not the lead's, to act on.
    alerts: list[str] = []        # STOP: the watch exits 3 (D13)
    advisories: list[str] = []    # printed once, logged, the watch goes on (D13)
    if m["ncpu"] and m["load"] and m["load"][0] > LOAD_PER_CPU * m["ncpu"]:
        advisories.append(f"load {m['load'][0]:.1f} over {LOAD_PER_CPU}x{m['ncpu']} cores")
    if m["mem_free_pct"] is not None and m["mem_free_pct"] < MEM_FREE_MIN:
        alerts.append(f"memory free {m['mem_free_pct']}% < {MEM_FREE_MIN}%")
    # Two samples in a row, like a hog: root's mds and the lead's mdworker index the dev tree's own
    # churn in short bursts (62% for one sample on 2026-11-26, slot users at 0% after bug-336).
    if cpu.get("spotlight", 0) > SPOTLIGHT_CPU_MAX:
        state["spotlight_seen"] = state.get("spotlight_seen", 0) + 1
        if state["spotlight_seen"] >= HOG_SAMPLES:
            advisories.append(f"spotlight at {cpu['spotlight']:.0f}% CPU in {state['spotlight_seen']} "
                          f"samples (tests {cpu.get('tests', 0):.0f}%)")
    else:
        state["spotlight_seen"] = 0
    # A hog is CPU used BETWEEN samples (the `time` delta over the interval), not the instant
    # %CPU: the live daemon bursts ~150% for ~5 s on every prompt hook (scan-prompt and
    # memory-recall, query.log 2026-11-26) and two samples landing on bursts read as a hog.
    seen = state.setdefault("hog_seen", {})
    prev_cpu = state.setdefault("cpu_s", {})
    t_now = time.time()
    dt = t_now - state.get("cpu_t", t_now)
    state["cpu_t"] = t_now
    cur_cpu = {p["pid"]: p["cpu_s"] for p in ps}
    state["cpu_s"] = cur_cpu
    now_hogs = {}
    ours = re.compile(r"refmatrix|/rmx|grep|/Volumes/littlebig|/private/tmp/claude|lane-|scripts/")
    for p in hogs:
        if not ours.search(p["cmd"]):
            continue
        sig = re.sub(r"\s+", " ", p["cmd"])[:80]
        if dt > 0 and p["pid"] in prev_cpu:
            used = (p["cpu_s"] - prev_cpu[p["pid"]]) / dt * 100
            if used < HOG_CPU:
                continue
            p = {**p, "cpu": used}
        now_hogs[sig] = seen.get(sig, 0) + 1
        if now_hogs[sig] >= HOG_SAMPLES:
            advisories.append(f"hog {p['cpu']:.0f}% CPU in {now_hogs[sig]} samples: {sig}")
    state["hog_seen"] = now_hogs
    per_repo: dict[str, int] = {}
    for r in ln["runs"]:
        per_repo[r["repo"]] = per_repo.get(r["repo"], 0) + 1
        if not r["running"] and r["age_s"] > WAIT_MAX_S:
            alerts.append(f"lane run {r['name']} ({r['repo']}) waiting {r['age_s'] // 60} min for a slot")
    for repo, n in per_repo.items():
        if n > PER_REPO_MAX:
            advisories.append(f"{n} lane runs in flight for {repo} (cap {PER_REPO_MAX})")
    grp = clones()
    for path, r in registrations().items():
        if "start" in r:
            used = (time.time() - r["start"]) / 60
            if used > 1.5 * r["budget_min"]:
                advisories.append(f"agent {r['agent']} at {used:.0f} min, past 150% of its "
                                  f"{r['budget_min']} min box ({Path(path).name})")
        if "bad_budget_line" in r:
            advisories.append(f"lane-groups.conf line unreadable: {r['bad_budget_line']}")
    agents = {}
    for path, g in grp.items():
        a = clone_activity(path)
        if not a.get("exists"):
            continue
        a["group"] = g
        a["lane_runs"] = per_repo.get(path, 0)
        reg = registrations().get(path, {})
        if "start" in reg:
            a["agent"] = reg["agent"]
            a["used_min"] = round((time.time() - reg["start"]) / 60)
            a["budget_min"] = reg["budget_min"]
        stale = [r["name"] for r in ln["runs"] if r["repo"] == path and a["head"]
                 and not a["head"].startswith(r["sha"][:7]) and re.fullmatch(r"[0-9a-f]{7,40}", r["sha"])
                 and subprocess.run(["git", "-C", path, "merge-base", "--is-ancestor", r["sha"], "HEAD"],
                                    capture_output=True).returncode == 0
                 and r["sha"][:7] != a["head"][:7]]
        if stale:
            a["runs_on_old_sha"] = stale
        agents[path] = a
    # L287: an agent clone head the POP does not name is drift, and drift is an alert, so the
    # watch exits and the lead records the report before a compaction can lose it.
    pop_drift = pop_drift_lines()
    advisories.extend(pop_drift)
    lim = agent_limits_state(STORE)
    alerts.extend(limit_stop_alerts(lim, state))
    alerts.extend(waiting_alerts(STORE, advisories))
    # a group's waiters while another group's slots idle is a balance signal, not an alert
    waiting = {g: 0 for g in ("A", "B", "FULL")}
    for r in ln["runs"]:
        if not r["running"]:
            waiting[grp.get(r["repo"], "?")] = waiting.get(grp.get(r["repo"], "?"), 0) + 1
    idle = {g: sum(1 for n, s in ln["slots"].items() if SLOT_GROUP[n] == g and s == "idle")
            for g in ("A", "B", "FULL")}
    return {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "machine": m,
            "cpu_by_kind": {k: round(v) for k, v in sorted(cpu.items(), key=lambda kv: -kv[1])},
            "slots": ln["slots"], "waiting_by_group": waiting, "idle_by_group": idle,
            "runs": ln["runs"], "agents": agents,
            "hogs": [{"cpu": p["cpu"], "cmd": p["cmd"][:120]} for p in hogs],
            "pop_drift": pop_drift, "limits": lim, "alerts": alerts, "advisories": advisories}


def agent_limits_state(store: Path) -> dict:
    """Task 1m D10: every agent's run-limit counts, read-only from `<store>/agents/limits/`.
    `{"off": bool, "agents": [{id, name, counts, limits, near, stopped, since, denied}],
    "problems": [...]}`; a store with no limits directory has no agents. A file or a brief that
    cannot be read is a `problems` line, never a skip."""
    from refmatrix import agent_limits, jsonl_ledger
    out: dict = {"off": (store / agent_limits.OFF_REL).exists(), "agents": [], "problems": []}
    d = agent_limits.limits_dir(store)
    if not d.is_dir():
        return out
    from refmatrix import agent_ledger
    try:
        launches, _bad = jsonl_ledger.read(agent_ledger.ledger_path(store))
    except OSError as e:
        launches = []
        out["problems"].append(f"launch ledger unreadable: {e}")
    ids = {agent_limits.safe_id(str(r["agent_id"])): str(r["agent_id"])
           for r in launches if r.get("event") == "launch" and r.get("agent_id")}
    for f in sorted(d.glob("*.jsonl")):
        try:
            rows, bad = jsonl_ledger.read(f)
        except OSError as e:
            out["problems"].append(f"{f.name}: {e}")
            continue
        if bad:
            out["problems"].append(f"{f.name}: {bad} unreadable line(s)")
        aid = ids.get(f.stem, f.stem)
        res = agent_limits.resolve(store, aid)
        out["problems"] += [f"{res.name}: {x}" for x in res.failures + res.problems]
        t = agent_limits.tally(rows)
        stop, denied = agent_limits.stopped_state(rows)
        # L612: an agent on its last round is near its cap (the lead gives it no more work)
        near = (any(t[k] >= LIMIT_NEAR * res.limits[k] for k in agent_limits.KEYS)
                or res.rounds >= agent_limits.MAX_ROUNDS)
        out["agents"].append({
            "id": aid, "file": f.stem, "name": res.name,
            "counts": {**{k: t[k] for k in agent_limits.KEYS},
                       agent_limits.ROUNDS: res.rounds},
            "limits": {**res.limits, agent_limits.ROUNDS: agent_limits.MAX_ROUNDS},
            "near": near, "stopped": stop["stop"] if stop else None,
            "since": stop["t"] if stop else None, "denied": denied,
            "stops": [(r["t"], r["stop"]) for r in rows if "stop" in r]})
    return out


def limit_line(a: dict) -> str:
    """D10's line: `limit <name>: calls a/b active g/h min rounds r/4[, stopped <limit> since
    <ts>, denied k]` (`rounds`: L612's cap). No commits or lanes: L610 cut 2 retired those two
    limits, and the watch's own slot and run lines are the check on lane load."""
    from refmatrix.agent_limits import fmt
    c, lm = a["counts"], a["limits"]
    line = (f"limit {a['name']}: calls {fmt(c['tool_calls'])}/{lm['tool_calls']} "
            f"active {fmt(c['active_min'])}/{lm['active_min']} min "
            f"rounds {c['rounds']}/{lm['rounds']}")
    if a["stopped"]:
        from refmatrix.agent_ledger import iso
        line += f", stopped {a['stopped']} since {iso(a['since'])}, denied {a['denied']}"
    return line


def limit_stop_alerts(lim: dict, state: dict) -> list[str]:
    """STOP alerts (D10): a `stop` row that was not there when the watch started. The first
    sample's stop rows are the baseline (`state["limit_baseline"]`), so a snapshot (one sample)
    and a watch over old stops raise none."""
    seen = {(a["file"], t, lim_) for a in lim["agents"] for t, lim_ in a["stops"]}
    if "limit_baseline" not in state:
        state["limit_baseline"] = seen
        return []
    out = []
    for a in lim["agents"]:
        for t, lim_ in a["stops"]:
            if (a["file"], t, lim_) not in state["limit_baseline"]:
                state["limit_baseline"].add((a["file"], t, lim_))
                # a stop row of a retired limit (L610 cut 2) predates the deploy: no count
                c, mx = a["counts"].get(lim_, "-"), a["limits"].get(lim_, "-")
                rule = "L612" if lim_ == "rounds" else "L403"
                out.append(f"agent {a['name']} stopped at its {lim_} run limit "
                           f"({c}/{mx}): it was denied every tool but SendMessage ({rule})")
    return out


def waiting_alerts(store: Path, advisories: list[str]) -> list[str]:
    """STOP alerts for a stalled launch-ledger agent (`agent_ledger.STALLED_STATES`): its last
    tool call has had no result for over `WAITING_MAX_MIN` (D13: a stalled ask or a hung call,
    which no hook can see: bug-396), or a background run's completion has been queued with no
    turn after it for over `QUEUED_MAX_MIN` (bug-487: an `enqueue` in the parent transcript
    with no `remove`, naming one of its tool calls; Claude Code starts no turn for an idle
    agent's queued `task-notification`, and only a message wakes it). An unreadable ledger or
    parent transcript, or a stalled agent whose time does not parse, is an advisory line, not a
    skip."""
    from refmatrix import agent_ledger
    st = agent_ledger.open_agents(store)
    if st.get("state") == "unknown":
        advisories.append(f"agent ledger unreadable: {st.get('note')}")
        return []
    now = agent_ledger.now()
    out = []
    for a in st.get("agents", []):
        act = a.get("activity", {})
        state = act.get("state")
        who = a.get("name") or a.get("agent_id")
        if act.get("queue_error"):
            advisories.append(f"agent {who}: its parent transcript cannot be read, so a queued "
                              f"completion cannot be seen ({act['queue_error']})")
        if state not in agent_ledger.STALLED_STATES:
            continue
        since = agent_ledger._epoch_of(act.get("since"))
        if since is None:
            advisories.append(f"agent {who} is {state} since an unparsed time "
                              f"({str(act.get('since'))[:40]}): its stall cannot be timed")
            continue
        mins = (now - since) / 60
        if state == "waiting" and mins > WAITING_MAX_MIN:
            out.append(f"agent {who} waiting on {act.get('tool')} for {mins:.0f} min (a stalled "
                       "ask or a hung call: no hook can see it)")
        elif state == "queued" and mins > QUEUED_MAX_MIN:
            out.append(f"agent {who} idle for {mins:.0f} min on a queued task-notification (a "
                       "background run finished and no turn followed: send it a message, "
                       "bug-487)")
    return out


def pop_drift_lines() -> list[str]:
    """`scripts/pop-drift.py`'s lines (L287). A run that fails is itself a line, never a skip."""
    try:
        out = subprocess.run([sys.executable, str(REPO / "scripts" / "pop-drift.py"),
                              "--min-age", str(POP_DRIFT_MIN_AGE_MIN)],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [f"POP drift: check did not run: {exc}"]
    lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
    if out.returncode != 0 and not lines:
        lines = [f"POP drift: check exit {out.returncode}: {out.stderr.strip()[:200]}"]
    return lines


def render(s: dict) -> str:
    m = s["machine"]
    out = [f"{s['t']}  load {'/'.join(f'{x:.1f}' for x in m['load'])} on {m['ncpu']} cores  "
           f"mem free {m['mem_free_pct']}%  swapouts {m['swapouts']}",
           "cpu%: " + "  ".join(f"{k} {v}" for k, v in s["cpu_by_kind"].items()),
           "slots: " + " ".join(f"{n}:{v}" for n, v in s["slots"].items())
           + f"   waiting A={s['waiting_by_group'].get('A', 0)} B={s['waiting_by_group'].get('B', 0)}"
           + f"   idle A={s['idle_by_group']['A']} B={s['idle_by_group']['B']}"]
    for path, a in s["agents"].items():
        if a["lane_runs"] or (a["commit_age_s"] or 1e9) < 6 * 3600:
            ca = f"{a['commit_age_s'] // 60}m" if a["commit_age_s"] is not None else "-"
            la = f"{a['log_age_s'] // 60}m" if a["log_age_s"] is not None else "-"
            extra = f"  OLD-SHA runs: {a['runs_on_old_sha']}" if a.get("runs_on_old_sha") else ""
            box = (f", {a['agent']} {a['used_min']}/{a['budget_min']} min"
                   if "agent" in a else "")
            out.append(f"  [{a['group']}] {Path(path).name}: runs {a['lane_runs']}, last commit {ca}, "
                       f"last log {la}{box}{extra}")
    for h in s["hogs"]:
        out.append(f"  hog {h['cpu']:.0f}%: {h['cmd']}")
    lim = s["limits"]
    shown = [a for a in lim["agents"] if a["near"] or a["stopped"]]
    for a in shown:
        out.append(limit_line(a))
    stopped = sum(1 for a in lim["agents"] if a["stopped"])
    out.append(f"limits: {stopped} stopped, {len(shown) - stopped} near a limit"
               + (f", {len(lim['problems'])} unreadable source(s)" if lim["problems"] else ""))
    if lim["off"]:
        out.append("limits off (agents/limits.off exists: nothing is counted or denied)")
    if s.get("advisories"):
        out.append("ADVISORY: " + "; ".join(s["advisories"]))
    out.append("ALERTS: " + ("; ".join(s["alerts"]) if s["alerts"] else "none"))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    sn = sub.add_parser("snapshot")
    sn.add_argument("--json", action="store_true")
    w = sub.add_parser("watch")
    for sp in (sn, w):
        sp.add_argument("--store", default=str(DEFAULT_STORE),
                        help="the store whose launch ledger and agent limits files are read")
        sp.add_argument("--groups", default=str(DEFAULT_GROUPS),
                        help="the lane-groups.conf to read registrations from")
    w.add_argument("--interval", type=int, default=300)
    w.add_argument("--until", type=int, default=7200, help="deadline in seconds (required bound)")
    w.add_argument("--log", default=str(REPO / "workflow" / "review-output" / "utilization.jsonl"))
    a = ap.parse_args()
    global STORE, GROUPS_CONF
    STORE, GROUPS_CONF = Path(a.store), Path(a.groups)
    state: dict = {"advised": set()}
    if a.mode == "snapshot":
        s = sample(state)
        print(json.dumps(s, indent=1) if a.json else render(s))
        return 0
    end = time.time() + a.until
    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    while True:
        s = sample(state)
        with open(a.log, "a") as f:
            f.write(json.dumps(s) + "\n")
        # D13: an advisory is said once when it first appears (digits normalised, so a moving
        # load figure is the same advisory); only a STOP alert ends the watch
        for adv in s["advisories"]:
            key = re.sub(r"[\d.]+", "#", adv)
            if key not in state["advised"]:
                state["advised"].add(key)
                print(f"advisory: {adv}", flush=True)
        if s["alerts"]:
            print(render(s))
            return 3
        if time.time() + a.interval > end:
            print(f"utilization watch: no stop alert before the {a.until}s deadline; "
                  f"last sample:\n{render(s)}")
            return 0
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main())
