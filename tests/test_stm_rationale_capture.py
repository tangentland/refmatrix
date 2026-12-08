"""Harvest the WHY from channels that are already mandatory.

`rmx focus note` requires the agent to remember to call it, and empirically it
doesn't — the rule has existed since 2026-06-20 and goes whole sessions unused.
Extended thinking is redacted from the transcript, so there is no fallback.

The reliable channels are the ones written to finish the task anyway: the
commit message body (global rationale) and comments added in the diff (local
rationale, sitting next to the code they explain). Both are mined, not asked
for, so they cost no discipline.
"""
from __future__ import annotations

import json
import subprocess

import pytest
from click.testing import CliRunner

from refmatrix.cli import main


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True)


def _repo(tmp_path, body: str, source: str):
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    _git_init = ["init", "-q", "."]
    subprocess.run(["git", "init", "-q", str(repo)], check=True,
                   capture_output=True)
    _git(repo, "config", "user.email", "t@e.com")
    _git(repo, "config", "user.name", "T")
    (repo / "src" / "gate.py").write_text("def gate():\n    return 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    (repo / "src" / "gate.py").write_text(source)
    _git(repo, "add", "-A")
    msg = repo / "msg.txt"
    msg.write_text(body)
    _git(repo, "commit", "-q", "-F", str(msg))
    return repo


def _fire(tmp_path, repo, subject="fix(gate): tighten the gate"):
    """The commit `_repo` made, replayed the way the hooks see it: PreToolUse, the commit,
    PostToolUse (the capture needs the ref state from BEFORE the call)."""
    _git(repo, "reset", "-q", "--soft", "HEAD~1")
    env = {"REFMATRIX_ROOT": str(tmp_path / ".refmatrix")}
    d = {"session_id": "w1", "tool_use_id": "t1", "tool_name": "Bash",
         "cwd": str(repo), "tool_input": {"command": "git commit -F msg.txt"}}
    CliRunner().invoke(main, ["focus", "hook", "--event", "tool-pre"], env=env,
                       input=json.dumps(d))
    _git(repo, "commit", "-q", "-F", "msg.txt")
    d["tool_response"] = {"stdout": f"[master abc1234] {subject}\n"
                                    " 1 file changed, 4 insertions(+)"}
    return CliRunner().invoke(main, ["focus", "hook", "--event", "tool"], env=env,
                              input=json.dumps(d))


def _events(tmp_path, kind=None):
    p = tmp_path / ".refmatrix" / "stm" / "w1.jsonl"
    rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    return [r for r in rows if kind is None or r["kind"] == kind]


BODY = """fix(gate): stop the gate re-firing at its minimal size

Gating on size alone loops forever when the compacted form can never get back
under the threshold. The gate now asks whether the pass HELPED.

Co-Authored-By: Someone <x@y.z>
Signed-off-by: Someone <x@y.z>
"""

SOURCE = """def gate(size, threshold, floor=0):
    # A pass that reclaims nothing must not re-fire: the size gate alone
    # loops forever once the minimal form already exceeds the threshold.
    # ---------
    # type: ignore
    # ok
    return size >= max(threshold, floor)
"""


def test_commit_body_becomes_a_reason_event(tmp_path):
    repo = _repo(tmp_path, BODY, SOURCE)
    assert _fire(tmp_path, repo).exit_code == 0
    why = [r for r in _events(tmp_path, "reason")
           if r["terse"].startswith("why commit")]
    assert len(why) == 1
    assert "loops forever" in why[0]["detail"]
    # The git event kept only the subject; the reason event carries the body.
    assert "loops forever" not in _events(tmp_path, "git")[0]["terse"]


def test_trailers_are_not_rationale(tmp_path):
    repo = _repo(tmp_path, BODY, SOURCE)
    _fire(tmp_path, repo)
    why = next(r for r in _events(tmp_path, "reason")
               if r["terse"].startswith("why commit"))
    assert "Co-Authored-By" not in why["detail"]
    assert "Signed-off-by" not in why["detail"]


def test_added_comments_are_mined_and_denoised(tmp_path):
    repo = _repo(tmp_path, BODY, SOURCE)
    _fire(tmp_path, repo)
    com = next(r for r in _events(tmp_path, "reason")
               if r["terse"].startswith("comments added"))
    assert "must not re-fire" in com["detail"]
    # Directives, rules and stubs carry no rationale.
    for junk in ("type: ignore", "---------", ": ok"):
        assert junk not in com["detail"], f"{junk!r} kept as rationale"
    assert com["refs"] == ["src/gate.py"], "rationale must attach to its file"


def test_no_body_no_comments_means_no_reason_events(tmp_path):
    """A bare `-m` commit that adds no comments must not manufacture a why."""
    repo = _repo(tmp_path, "chore: bump\n",
                 "def gate():\n    return 2\n")
    _fire(tmp_path, repo, subject="chore: bump")
    assert _events(tmp_path, "reason") == []
    assert len(_events(tmp_path, "git")) == 1


def test_merge_body_is_not_harvested(tmp_path):
    """Merge bodies are generated, not authored — no rationale to mine."""
    repo = _repo(tmp_path, BODY, SOURCE)
    env = {"REFMATRIX_ROOT": str(tmp_path / ".refmatrix")}
    CliRunner().invoke(
        main, ["focus", "hook", "--event", "tool"], env=env,
        input=json.dumps({
            "session_id": "w1", "tool_use_id": "t2", "tool_name": "Bash",
            "cwd": str(repo), "tool_input": {"command": "git merge origin/x"},
            "tool_response": {"stdout": "Fast-forward\n 1 file changed"},
        }))
    assert _events(tmp_path, "reason") == []


# ---- bug-318: a `git` milestone is a real ref-moving event with its subject -----------------
#
# The PostToolUse capture used to file a `git` event for `git <verb>` anywhere in the command
# text, with the first output line as its terse ("git commit: 0 errors", "git checkout: ??
# .venv-eval"). Now: the command must RUN that verb, the ref state must have moved (read from
# git before/after, PreToolUse snapshot), and the terse is `<verb> <short-sha> <subject>`.

def _hook(tmp_path, event, repo, cmd, stdout="", sid="m1", tid="t9"):
    """`repo` is the envelope cwd (where the hook fires), not necessarily where the git runs."""
    env = {"REFMATRIX_ROOT": str(tmp_path / ".refmatrix")}
    d = {"session_id": sid, "tool_use_id": tid, "tool_name": "Bash", "cwd": str(repo),
         "tool_input": {"command": cmd}}
    if event == "tool":
        d["tool_response"] = {"stdout": stdout}
    r = CliRunner().invoke(main, ["focus", "hook", "--event", event], env=env,
                           input=json.dumps(d))
    assert r.exit_code == 0, r.output
    return r


def _gits(tmp_path, sid="m1"):
    p = tmp_path / ".refmatrix" / "stm" / f"{sid}.jsonl"
    if not p.exists():
        return []
    rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    return [r for r in rows if r["kind"] == "git"]


def _head(repo):
    r = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%h %s"],
                       check=True, capture_output=True, text=True)
    return r.stdout.strip()


JUNK = [
    # (command as Claude Code ran it, the output the old code filed as the milestone)
    ("git commit -m x; echo '0 errors'", "nothing to commit, working tree clean\n0 errors"),
    ("git commit -m x && echo done", "1"),
    ("git checkout -- src/gate.py", "?? .venv-eval"),
    # bug-233: a test run's tally was the label of the checkout after it
    ("pytest -q tests/test_x.py; git checkout -- src/gate.py", "1 failed, 7 passed in 17.30s"),
    ("git merge 9edfdbf1 master", "fatal: Not a valid object name 9edfdbf1"),
    ("rmx focus note 'git init later'; ls", "Usage: rmx install-hooks [OPTIONS]"),
    ("grep -rn 'git commit' src | head", "gmd lint: 1 files, 1 GMD docs, 0 errors, 8 warnings"),
    ("echo \"git push origin master\"", "git push origin master"),
    ("git pull", "Already up to date."),
]


@pytest.mark.parametrize("cmd,stdout", JUNK)
def test_non_moving_or_quoted_git_is_not_a_milestone(tmp_path, cmd, stdout):
    """The six junk lines of bug-318 (and a quoted/grep/echo mention) yield no `git` event:
    the verb did not run, or it moved no ref."""
    repo = _repo(tmp_path, BODY, SOURCE)
    _hook(tmp_path, "tool-pre", repo, cmd)
    _hook(tmp_path, "tool", repo, cmd, stdout)
    assert _gits(tmp_path) == []


@pytest.mark.parametrize("verb,run", [
    ("commit", "git add -A && git commit -q -m 'feat: real subject'"),
    ("tag", "git tag -a v1 -m rel"),
])
def test_a_ref_moving_git_verb_in_a_compound_command_records_its_subject(
        tmp_path, verb, run):
    """`cd repo && <verb>; echo 0 errors`: ONE event, `<verb> <short-sha> <subject>` read
    from git, with none of the command's output in it."""
    repo = _repo(tmp_path, BODY, SOURCE)
    (repo / "src" / "gate.py").write_text(SOURCE + "# more\n")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    cmd = f"cd {repo} && {run}; echo '0 errors'"
    _hook(tmp_path, "tool-pre", elsewhere, cmd)      # the envelope's cwd is NOT the repo
    subprocess.run(["bash", "-c", run], cwd=repo, check=True, capture_output=True)
    _hook(tmp_path, "tool", elsewhere, cmd, "0 errors\n[master abc1234] bogus\n 9 files changed")
    rows = _gits(tmp_path)
    assert len(rows) == 1, rows
    assert rows[0]["terse"].startswith(f"{verb} "), rows[0]["terse"]
    assert rows[0]["terse"] == f"{verb} {_head(repo)}", rows[0]["terse"]
    assert "errors" not in rows[0]["terse"] and "bogus" not in rows[0]["terse"]


def test_git_dash_C_runs_in_that_repo_not_cwd(tmp_path):
    """`git -C <clone> commit` from another cwd: the pre and post hooks read the CLONE's refs
    (~ and relative paths expanded), and the event carries the clone's commit."""
    repo = _repo(tmp_path, BODY, SOURCE)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (repo / "src" / "gate.py").write_text(SOURCE + "# more\n")
    cmd = f"git -C {repo} add -A && git -C ../repo commit -q -m 'feat: via dash C'"
    _hook(tmp_path, "tool-pre", other, cmd)
    subprocess.run(["bash", "-c", "git add -A && git commit -q -m 'feat: via dash C'"],
                   cwd=repo, check=True, capture_output=True)
    _hook(tmp_path, "tool", other, cmd, "")
    rows = _gits(tmp_path)
    assert [r["terse"] for r in rows] == [f"commit {_head(repo)}"], rows


@pytest.mark.parametrize("shape", [
    "git -C {o} add other_only.txt && git -C {o} commit -q -m 'feat: o'",
    "cd {o} && git add other_only.txt && git commit -q -m 'feat: o'",
    "o={o}; git -C $o add other_only.txt && git -C $o commit -q -m 'feat: o'",
], ids=["dash-C", "cd", "variable"])
def test_the_milestone_is_the_acted_on_repos_line_and_diffstat(tmp_path, shape):
    """bug-233: the envelope's cwd is a repo whose HEAD touched `src/gate.py`; the command
    commits `other_only.txt` in ANOTHER repo, by `-C`, by `cd`, or by `-C $o` after `o=<repo>`
    (the lead's 2026-12-08 shape, filed `merge (ref state unreadable: RuntimeError)` while
    `$o` was read as `<cwd>/$o`). The milestone is that repo's `commit <sha> <subject>`, read
    from git, and its refs are that repo's diffstat, not the cwd's and not the output's."""
    here = _repo(tmp_path, BODY, SOURCE)
    other = _repo(tmp_path / "o", BODY, SOURCE)
    cmd = shape.format(o=other)
    _hook(tmp_path, "tool-pre", here, cmd)
    (other / "other_only.txt").write_text("o\n")
    _git(other, "add", "other_only.txt")   # `_repo` leaves msg.txt out
    _git(other, "commit", "-q", "-m", "feat: o")
    _hook(tmp_path, "tool", here, cmd, "[master abc1234] bogus\n 9 files changed")
    assert [(r["terse"], r["refs"]) for r in _gits(tmp_path)] == [
        (f"commit {_head(other)}", ["other_only.txt"])]


def _commit_in(repo, msg):
    (repo / "src" / "gate.py").write_text((repo / "src" / "gate.py").read_text() + f"# {msg}\n")
    subprocess.run(["bash", "-c", f"git add -A && git commit -q -m '{msg}' -m 'because the gate looped'"], cwd=repo,
                   check=True, capture_output=True)


@pytest.mark.parametrize("shape", [
    "cd {r} && git commit -q -m 'feat: s'",
    "( cd {r} && git commit -q -m 'feat: s' )",
    "cd {r}; echo hi; git commit -q -m 'feat: s'",
    "pushd {r} && git commit -q -m 'feat: s'",
    "FOO=1 git -C {r} commit -q -m 'feat: s'",
    "sudo -u me git -C {r} commit -q -m 'feat: s'",
    "env X=1 git -C {r} commit -q -m 'feat: s'",
    "time git -C {r} commit -q -m 'feat: s'",
    "{{ git -C {r} commit -q -m 'feat: s'; }}",
    "echo \"$(git -C {r} commit -q -m 'feat: s')\"",
])
def test_the_repo_is_where_each_call_runs_not_the_envelope_cwd(tmp_path, shape):
    """B1/M1: envelope cwd A, the commit in repo B via cd / pushd / subshell / -C, behind env,
    sudo, time, `{ }` or a quoted `$(...)`: ONE event with B's commit."""
    repo = _repo(tmp_path, BODY, SOURCE)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    cmd = shape.format(r=repo)
    _hook(tmp_path, "tool-pre", elsewhere, cmd)
    (repo / "src" / "gate.py").write_text(SOURCE + "# more\n")
    subprocess.run(["bash", "-c", "git add -A && git commit -q -m 'feat: s'"], cwd=repo,
                   check=True, capture_output=True)
    _hook(tmp_path, "tool", elsewhere, cmd, "")
    assert [r["terse"] for r in _gits(tmp_path)] == [f"commit {_head(repo)}"]


def test_every_ref_moving_call_is_judged_not_only_the_first(tmp_path):
    """B2: `git checkout -- p && git add && git commit` records the commit with its refs and
    WHY; `git -C A commit && git -C B commit` records both repos."""
    repo = _repo(tmp_path, BODY, SOURCE)
    cmd = f"cd {repo} && git checkout -- src/gate.py && git add -A && git commit -q -m 'feat: s'"
    _hook(tmp_path, "tool-pre", tmp_path, cmd)
    _commit_in(repo, "feat: s")
    _hook(tmp_path, "tool", tmp_path, cmd, "")
    rows = _gits(tmp_path)
    assert [r["terse"] for r in rows] == [f"commit {_head(repo)}"] and rows[0]["refs"]
    p = tmp_path / ".refmatrix" / "stm" / "m1.jsonl"
    assert any(json.loads(x)["kind"] == "reason" for x in p.read_text().splitlines())
    # two repos in one command
    a = _repo(tmp_path / "a", BODY, SOURCE)
    b = _repo(tmp_path / "b", BODY, SOURCE)
    cmd = f"git -C {a} commit -q -m x && git -C {b} commit -q -m y"
    _hook(tmp_path, "tool-pre", tmp_path, cmd, sid="m2")
    _commit_in(a, "x")
    _commit_in(b, "y")
    _hook(tmp_path, "tool", tmp_path, cmd, "", sid="m2")
    assert sorted(r["terse"] for r in _gits(tmp_path, "m2")) == sorted(
        [f"commit {_head(a)}", f"commit {_head(b)}"])


_UNVERIFIABLE_STEP = {"after-unreadable": "ref-after", "no-pre-record": "ref-before",
                      "before-unreadable": "ref-before", "old-build-sig": "ref-before",
                      "repo-unknown": "repo"}


@pytest.mark.parametrize("case", list(_UNVERIFIABLE_STEP))
def test_an_unverifiable_git_call_is_counted_and_said_never_a_milestone(tmp_path, case):
    """bug-233 (2026-12-08; replaces bug-318 B3's lines IN the milestone list): a git call
    whose move cannot be shown (the ref state unreadable after or before the call, no
    PreToolUse record, a sig parked by an older build, a repo that did not resolve) records no
    milestone; the call stays on the timeline as its tool event, and the failure is ONE
    `milestone-unreadable` row in the pointer-error log (recall-state counts it) plus one
    stderr line. The repo DID move where it can, so only the unreadable read stands between
    the call and a milestone. A previous milestone's state is never borrowed."""
    from refmatrix import stm
    repo = _repo(tmp_path, BODY, SOURCE)
    cwd, cmd, pre = tmp_path, f"git -C {repo} commit -q -m x", True
    if case == "after-unreadable":
        cwd = tmp_path / "plain"
        cwd.mkdir()
        cmd = "git commit -m x"
    elif case == "no-pre-record":
        pre = False
    elif case == "repo-unknown":
        cmd = "cd $CLONE && git commit -q -m x"
    elif case == "before-unreadable":
        new = tmp_path / "newrepo"
        new.mkdir()
        cmd = f"git -C {new} commit -q -m x"
    if pre:
        _hook(tmp_path, "tool-pre", cwd, cmd)
    if case == "before-unreadable":                  # not a repo at the pre hook; one now
        subprocess.run(["git", "init", "-q", str(new)], check=True, capture_output=True)
        _git(new, "config", "user.email", "t@e.com")
        _git(new, "config", "user.name", "T")
        (new / "f").write_text("1")
        _git(new, "add", "-A")
        _git(new, "commit", "-q", "-m", "first")
    else:
        _commit_in(repo, "x")
    if case == "old-build-sig":
        f = tmp_path / ".refmatrix" / "stm" / "m1.inflight.json"
        d = json.loads(f.read_text())
        for rec in d.values():
            rec["sig"] = "abc:def"                   # an older build parked a str
        f.write_text(json.dumps(d))
    r = _hook(tmp_path, "tool", cwd, cmd, "")
    assert _gits(tmp_path) == [], "an unverifiable git call was filed as a milestone"
    ring = [json.loads(x) for x in
            (tmp_path / ".refmatrix" / "stm" / "m1.jsonl").read_text().splitlines()]
    assert [(e["kind"], e.get("detail")) for e in ring] == [("tool", cmd)], ring
    log = stm.errors_log_path()
    rows = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    rows = [x for x in rows if x.get("reason") == "milestone-unreadable"]
    assert [(x["verb"], x["step"], x["session"]) for x in rows] == [
        ("commit", _UNVERIFIABLE_STEP[case], "m1")], rows
    assert "no milestone recorded" in r.stderr, r.stderr
    # A1 (bsd-g4-68628c1e #b1): the count recall-state prints, for this root only, under the
    # STM hook clause (never the session-pointer one)
    from refmatrix import handoff
    assert handoff.session_pointer_anomalies(tmp_path / ".refmatrix") == [
        f"STM hook failures in 24h: milestone-unreadable x1; see {stm.errors_log_path()}"]
    assert handoff.session_pointer_anomalies(tmp_path / "other" / ".refmatrix") == []


@pytest.mark.parametrize("pre",["git reset -q p", "git tag t", "git pull --ff-only ."])
def test_a_content_verb_beats_every_other_ref_moving_verb(tmp_path, pre):
    """B2 residual: `<non-content verb> && git commit` records the commit with its reason."""
    repo = _repo(tmp_path, BODY, SOURCE)
    cmd = f"cd {repo} && {pre} && git commit -q -m 'feat: s'"
    _hook(tmp_path, "tool-pre", tmp_path, cmd)
    _commit_in(repo, "feat: s")
    _hook(tmp_path, "tool", tmp_path, cmd, "")
    assert [r["terse"] for r in _gits(tmp_path)] == [f"commit {_head(repo)}"]
    p = tmp_path / ".refmatrix" / "stm" / "m1.jsonl"
    assert any(json.loads(x)["kind"] == "reason" for x in p.read_text().splitlines())


@pytest.mark.parametrize("shape", [
    "for i in 1 2; do git -C {r} commit -q -m 'feat: s'; done",
    "while true; do git -C {r} commit -q -m 'feat: s'; break; done",
    "if git -C {r} commit -q -m 'feat: s'; then echo ok; fi",
])
def test_git_inside_loop_and_if_bodies_is_detected(tmp_path, shape):
    repo = _repo(tmp_path, BODY, SOURCE)
    cmd = shape.format(r=repo)
    _hook(tmp_path, "tool-pre", tmp_path, cmd)
    _commit_in(repo, "feat: s")
    _hook(tmp_path, "tool", tmp_path, cmd, "")
    assert [r["terse"] for r in _gits(tmp_path)] == [f"commit {_head(repo)}"]
