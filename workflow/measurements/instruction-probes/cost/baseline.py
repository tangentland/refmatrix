#!/usr/bin/env python3
"""Cost baseline of a shell-prefiltered PreToolUse hook (I1.b R0). Renders hooks._handoff_cmd(root,
"gate", per_session=True) for a mkdtemp() root with NO gate file, runs it 200x by /bin/bash -c with a
tool envelope on stdin, timed around the process; floor = `bash -c 'exit 0'` the same way.
Bands: median <= 10 ms stands; > 10 ms with a floor under it -> fix form in b3; floor > 10 ms -> report.
Imports refmatrix from this clone's src (not the lane install).

`baseline.py dispatcher` (task-I1.b3 AC-12, D10): the same timing around the GENERATED PreToolUse
dispatcher command (`hooks._dispatch_cmd`) of a mkdtemp() project whose local layer holds the test
fixtures' dispatchable units (tests/fixtures/instruction_units/{sample,dispatch}), compiled by
`hooks.render_artifacts` (the compiled table and its prefilter sidecar), on the same non-matching
envelope: the prefilter's miss path, which starts no rmx and no Python."""
import importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "src"))
from refmatrix import hooks
# the timing code lives once, in eval/hook_cost/harness.py (task 24.0 R1); loaded by path, so that
# eval/ never lands on sys.path (its datasets.py shadows HuggingFace `datasets`)
_spec = importlib.util.spec_from_file_location(
    "hook_cost_harness", REPO / "eval" / "hook_cost" / "harness.py")
harness = importlib.util.module_from_spec(_spec); sys.modules[_spec.name] = harness
_spec.loader.exec_module(harness)
N = 200
target = sys.argv[1] if len(sys.argv) > 1 else "gate"
if target == "dispatcher":
    proj = Path(tempfile.mkdtemp())
    fx = REPO / "tests" / "fixtures" / "instruction_units"
    for src in [fx / "sample" / "triggers" / f"sample-{u}.md" for u in ("deny", "gate", "context")] + \
            sorted((fx / "dispatch" / "triggers").glob("*.md")):
        (proj / ".claude" / "triggers").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, proj / ".claude" / "triggers" / src.name)
    (proj / ".claude" / "skills" / "sample-skill").mkdir(parents=True)
    shutil.copyfile(fx / "sample" / "skills" / "sample-skill" / "SKILL.md",
                    proj / ".claude" / "skills" / "sample-skill" / "SKILL.md")
    for rel, data in hooks.render_artifacts(proj).items():
        (proj / rel).parent.mkdir(parents=True, exist_ok=True); (proj / rel).write_bytes(data)
    cmd = hooks._dispatch_cmd(proj / ".refmatrix", "PreToolUse")
    sidecar = (proj / ".claude" / "rmx-instructions.prefilter").read_text().splitlines()[1:]
elif target == "gate":
    root = Path(tempfile.mkdtemp()); (root / "handoffs").mkdir()
    cmd = hooks._handoff_cmd(root, "gate", per_session=True)
    sidecar = None
else:
    sys.exit(f"usage: baseline.py [gate|dispatcher], not {target!r}")
env = json.dumps({"session_id": "0f8e7d6c-1111-4222-8333-444455556666", "hook_event_name": "PreToolUse",
                  "tool_name": "Bash", "tool_input": {"command": "echo hi"}, "cwd": "/tmp"})
if target == "dispatcher":           # the miss path prints nothing: not a counted failure either
    probe = subprocess.run(["/bin/bash", "-c", cmd], input=env, capture_output=True, text=True)
    assert probe.returncode == 0 and not probe.stdout and not probe.stderr, (
        "the dispatcher's miss path printed (it reached rmx?)", probe.stdout, probe.stderr)
def series(argv, stdin):
    ms, failed = harness.run_series(argv, stdin, runs=N, warmups=10)
    assert failed == 0, "non-zero exit: the prefilter did not short-circuit"
    return {k: round(v, 2) for k, v in harness.stats(ms).items()}
hook = series(["/bin/bash", "-c", cmd], env)
floor = series(["/bin/bash", "-c", "exit 0"], env)
added = round(hook["median_ms"] - floor["median_ms"], 2)
band = ("median<=10ms: the form stands" if hook["median_ms"] <= 10 else
        "floor>10ms: no shell prefilter meets the band here" if floor["median_ms"] > 10 else
        "median>10ms, floor under: fix the form in b3 (candidate: $(cat) subshell)")
print(json.dumps({"target": target, "sidecar": sidecar,
                  "n": N, "hook": hook, "floor": floor, "added_median_ms": added, "band": band,
                  "load_avg": [round(x, 2) for x in os.getloadavg()], "machine": os.uname().machine,
                  "command_len": len(cmd), "command_head": cmd[:160]}, indent=1))
