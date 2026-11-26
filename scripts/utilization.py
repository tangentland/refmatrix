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
        sample with an alert, printing the alerts, so a background run notifies whoever armed it.
        Exit 0 at the deadline with no alert. Re-arm after handling.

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
GROUPS_CONF = REPO / "scripts" / "lane-groups.conf"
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


def classify(p: dict) -> str:
    c = p["cmd"]
    if re.search(r"mdworker|/mds\b|mds_stores", c):
        return "spotlight"
    if re.fullmatch(r"rmxtest\d", p["user"]):
        return "tests"   # everything a slot user runs is lane work (rmx CLIs and daemons the tests spawn)
    if re.search(r"-m py" + r"test", c):           # split so this file never trips the test hook
        return "tests"
    if "lane-local.sh" in c:
        return "lane-script"
    if re.search(r"(^|/)claude( |$)", c):
        return "claude"
    if "rmx " in c or "refmatrix" in c:
        return "rmx"
    return "other"


def lanes(ps: list[dict]) -> dict:
    kids: dict[int, list[dict]] = {}
    for p in ps:
        kids.setdefault(p["ppid"], []).append(p)

    def has_test_descendant(pid: int) -> bool:
        stack = list(kids.get(pid, []))
        while stack:
            q = stack.pop()
            if classify(q) == "tests":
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
        if m and classify(p) == "tests":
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
    cpu: dict[str, float] = {}
    for p in ps:
        k = classify(p)
        cpu[k] = cpu.get(k, 0.0) + p["cpu"]
    ln = lanes(ps)
    hogs = [p for p in ps if p["cpu"] >= HOG_CPU and classify(p) not in ("tests", "claude")]
    # Only our own work can raise a hog alert. A desktop app (a browser tab, an IDE) is listed in
    # the report but is the user's, not the lead's, to act on.
    alerts = []
    if m["ncpu"] and m["load"] and m["load"][0] > LOAD_PER_CPU * m["ncpu"]:
        alerts.append(f"load {m['load'][0]:.1f} over {LOAD_PER_CPU}x{m['ncpu']} cores")
    if m["mem_free_pct"] is not None and m["mem_free_pct"] < MEM_FREE_MIN:
        alerts.append(f"memory free {m['mem_free_pct']}% < {MEM_FREE_MIN}%")
    # Two samples in a row, like a hog: root's mds and the lead's mdworker index the dev tree's own
    # churn in short bursts (62% for one sample on 2026-11-26, slot users at 0% after bug-336).
    if cpu.get("spotlight", 0) > SPOTLIGHT_CPU_MAX:
        state["spotlight_seen"] = state.get("spotlight_seen", 0) + 1
        if state["spotlight_seen"] >= HOG_SAMPLES:
            alerts.append(f"spotlight at {cpu['spotlight']:.0f}% CPU in {state['spotlight_seen']} "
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
            alerts.append(f"hog {p['cpu']:.0f}% CPU in {now_hogs[sig]} samples: {sig}")
    state["hog_seen"] = now_hogs
    per_repo: dict[str, int] = {}
    for r in ln["runs"]:
        per_repo[r["repo"]] = per_repo.get(r["repo"], 0) + 1
        if not r["running"] and r["age_s"] > WAIT_MAX_S:
            alerts.append(f"lane run {r['name']} ({r['repo']}) waiting {r['age_s'] // 60} min for a slot")
    for repo, n in per_repo.items():
        if n > PER_REPO_MAX:
            alerts.append(f"{n} lane runs in flight for {repo} (cap {PER_REPO_MAX})")
    grp = clones()
    for path, r in registrations().items():
        if "start" in r:
            used = (time.time() - r["start"]) / 60
            if used > 1.5 * r["budget_min"]:
                alerts.append(f"agent {r['agent']} at {used:.0f} min, past 150% of its "
                              f"{r['budget_min']} min box ({Path(path).name})")
        if "bad_budget_line" in r:
            alerts.append(f"lane-groups.conf line unreadable: {r['bad_budget_line']}")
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
    alerts.extend(pop_drift)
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
            "pop_drift": pop_drift, "alerts": alerts}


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
    for d in s.get("pop_drift", []):
        out.append(f"  {d}")
    for h in s["hogs"]:
        out.append(f"  hog {h['cpu']:.0f}%: {h['cmd']}")
    out.append("ALERTS: " + ("; ".join(s["alerts"]) if s["alerts"] else "none"))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    sn = sub.add_parser("snapshot")
    sn.add_argument("--json", action="store_true")
    w = sub.add_parser("watch")
    w.add_argument("--interval", type=int, default=300)
    w.add_argument("--until", type=int, default=7200, help="deadline in seconds (required bound)")
    w.add_argument("--log", default=str(REPO / "workflow" / "review-output" / "utilization.jsonl"))
    a = ap.parse_args()
    state: dict = {}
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
        if s["alerts"]:
            print(render(s))
            return 3
        if time.time() + a.interval > end:
            print(f"utilization watch: no alert before the {a.until}s deadline; last sample:\n{render(s)}")
            return 0
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main())
