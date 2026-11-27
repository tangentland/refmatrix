"""L314 (5): per-call cost of the generated PostToolUse dispatcher for a Bash call, in a sandbox
project with the instructions option on (the packaged checks only). Three envelopes:
a Bash call the prefilter misses (`ls -la`), a `git commit` the prefilter hits whose repo has
the generated commit-msg hook (the leg returns at once), and one in a repo without it (the
checks run on HEAD). Each is the entry's command run by /bin/bash with the envelope on stdin."""
import json, os, statistics, subprocess, sys, tempfile, time
from pathlib import Path
CL = "/Volumes/littlebig/refmatrix-green-i1e"
B = Path(tempfile.mkdtemp(prefix="i1ec", dir="/private/tmp/claude-501"))
home = B / "h"; home.mkdir()
proj = B / "p"; (proj / ".refmatrix").mkdir(parents=True)
env = dict(os.environ, HOME=str(home), PYTHONPATH=CL + "/src", RMX_HUB_MODELS="0",
           HF_HUB_OFFLINE="1", REFMATRIX_ROOT=str(proj / ".refmatrix"),
           PATH="/Users/tholley/claude_tools/refmatrix/.venv-eval/bin:/usr/bin:/bin",
           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="c",
           GIT_AUTHOR_EMAIL="c@l", GIT_COMMITTER_NAME="c", GIT_COMMITTER_EMAIL="c@l")
def run(*a, **k):
    return subprocess.run(list(a), cwd=str(proj), env=env, capture_output=True, text=True, **k)
(proj / ".gitignore").write_text(".refmatrix/\n"); (proj / "a.txt").write_text("a\n")
run("git", "init", "-q", "-b", "master"); run("git", "add", "-A")
run("git", "-c", "core.hooksPath=/dev/null", "commit", "-qm", "init")
r = run("rmx", "install-hooks", "--no-briefing", "--no-agent-env", "--no-search", "--apply",
        "--force", "--instructions", "PreCompact,SessionStart,InstructionsLoaded,PreToolUse,PostToolUse")
assert r.returncode == 0, r.stderr
for n in ("post-commit", "post-merge", "post-checkout", "post-rewrite"):
    (proj / ".git/hooks" / n).unlink(missing_ok=True)
hooks = json.loads((proj / ".claude/settings.json").read_text())["hooks"]
post = [e for e in hooks["PostToolUse"] if "rules fire --event PostToolUse" in json.dumps(e)]
assert len(post) == 1, post
entry = post[0]
cmd = entry["hooks"][0]["command"]
def env_of(c, stdout=""):
    return json.dumps({"hook_event_name": "PostToolUse", "session_id": "cost", "cwd": str(proj),
                       "tool_name": "Bash", "tool_input": {"command": c},
                       "tool_response": {"stdout": stdout, "stderr": "", "interrupted": False}})
def time_it(payload, n):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        p = subprocess.run(["/bin/bash", "-c", cmd], input=payload, cwd=str(proj), env=env,
                           capture_output=True, text=True)
        ts.append((time.perf_counter() - t0) * 1000)
    return statistics.median(ts), max(ts), p
out = {"matcher": entry.get("matcher")}
out["bash-miss"] = time_it(env_of("ls -la"), 30)[:2]
# the literal is in the tool output, so the prefilter passes it to Python, which
# reads the table and finds no bind matching `ls`: the bare cost of reaching Python.
out["reaches-python-decides-nothing"] = time_it(env_of("ls", "git commit"), 20)[:2]
out["commit-hook-installed"] = time_it(env_of("git commit -m x"), 10)[:2]
(proj / ".git/hooks/commit-msg").unlink()
med, mx, p = time_it(env_of("git commit -m x"), 10)
out["commit-checks-on-HEAD"] = (med, mx)
out["last-stdout"] = p.stdout[:200]
out["load"] = os.getloadavg()
print(json.dumps(out, indent=1))
