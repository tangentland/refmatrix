"""POP row V1 (ruling L337 (4), 2026-11-29): `scripts/merge-master.sh <clone>` merges master into
a task clone and REGENERATES the generated instruction artifacts (`.claude/rmx-instructions.json`
and `.claude/rmx-instructions.prefilter`) from the merged layers instead of hand-merging them.

Why: in the 0.88.0 batch every instruction-chain merge conflicted in those two files (add/add:
each branch compiled its own units), and green-i1e regenerated them by hand at `e8e50569`. Both
are wholly generated from the unit files, so a hand merge guesses at bytes a compile knows.

Everything here is real state: a git repo built in `tmp_path` whose `src` is a symlink to this
checkout's `src` (so "the clone's own dev code" is this checkout's code), two branches that each
compile their own local unit, and the script run as a child process, the way an agent runs it.
Nothing is patched. The script's interpreter is named by `RMX_DEV_PYTHON` (this interpreter).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "merge-master.sh"
COMPILED = ".claude/rmx-instructions.json"
SIDECAR = ".claude/rmx-instructions.prefilter"
GENERATED = (COMPILED, SIDECAR)


def _unit(uid: str, word: str, text: str) -> str:
    """A local deny unit whose prefilter word is `word`, so its compile changes both the units
    array and the PreToolUse prefilter line."""
    return f"""---
gmd: "0.1"
id: {uid}
title: "Merge probe deny: {word}"
tags: [instruction-unit, merge-probe]
unit:
  kind: deny
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        command: '{word} +--all'
      prefilter: '{word}'
      who: any
      where: any
  priority: 50
  census: [R900]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {{command: "{word} --all build/"}}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {{command: "ls build/"}}
---

# {uid} {{#root}}

{text}

Instead: `{word} build/` (one directory at a time).
"""


def _env(tmp_path: Path, **extra) -> dict:
    """The child's environment: no user or system git config (an empty global file), a fixed
    identity, and this interpreter as the script's dev interpreter."""
    cfg = tmp_path / "gitconfig"
    if not cfg.exists():
        cfg.write_text("")
    env = dict(os.environ)
    env.update(GIT_CONFIG_GLOBAL=str(cfg), GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME="merge probe", GIT_AUTHOR_EMAIL="probe@example.invalid",
               GIT_COMMITTER_NAME="merge probe", GIT_COMMITTER_EMAIL="probe@example.invalid",
               GIT_MERGE_AUTOEDIT="no", RMX_DEV_PYTHON=sys.executable)
    env.update(extra)
    return env


def _git(tmp_path: Path, repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       env=_env(tmp_path), timeout=60)
    if check:
        assert r.returncode == 0, f"git {' '.join(args)}: {r.stdout}{r.stderr}"
    return r


def _render(repo: Path) -> "dict[str, bytes | None]":
    """What a fresh compile of `repo`'s layers writes for the two generated files (this
    process's refmatrix is this checkout's `src`, the one the repo's `src` symlink names)."""
    from refmatrix import hooks
    arts = hooks.render_artifacts(repo)
    return {rel: arts.get(rel) for rel in GENERATED}


def _compile(repo: Path) -> None:
    for rel, data in _render(repo).items():
        p = repo / rel
        if data is None:
            if p.exists():
                p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


def _commit_units(tmp_path: Path, repo: Path, units: "dict[str, tuple[str, str]]",
                  msg: str) -> None:
    """Write the local units {id: (word, text)}, compile, commit everything."""
    for uid, (word, text) in units.items():
        p = repo / ".claude" / "triggers" / f"{uid}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_unit(uid, word, text))
    _compile(repo)
    _git(tmp_path, repo, "add", "-A")
    _git(tmp_path, repo, "commit", "-q", "-m", msg)


def _repo(tmp_path: Path, base_units: "dict[str, tuple[str, str]]") -> Path:
    repo = tmp_path / "clone"
    repo.mkdir()
    _git(tmp_path, repo, "init", "-q", "-b", "master")
    (repo / "src").symlink_to(REPO / "src")
    _commit_units(tmp_path, repo, base_units, "base")
    _git(tmp_path, repo, "checkout", "-q", "-b", "task")
    return repo


def _diverge(tmp_path: Path, repo: Path, task_units: dict, master_units: dict) -> None:
    """Commit `task_units` on `task` and `master_units` on `master`; leave `task` checked out."""
    _commit_units(tmp_path, repo, task_units, "task side")
    _git(tmp_path, repo, "checkout", "-q", "master")
    _commit_units(tmp_path, repo, master_units, "master side")
    _git(tmp_path, repo, "checkout", "-q", "task")


def _run(tmp_path: Path, *args: str, **env) -> subprocess.CompletedProcess:
    assert SCRIPT.is_file(), f"{SCRIPT.relative_to(REPO)} does not exist"
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True,
                          env=_env(tmp_path, **env), cwd=str(tmp_path), timeout=300)


def _out(r: subprocess.CompletedProcess) -> str:
    return f"exit {r.returncode}\n--- stdout\n{r.stdout}\n--- stderr\n{r.stderr}"


def _in_merge(tmp_path: Path, repo: Path) -> bool:
    return _git(tmp_path, repo, "rev-parse", "-q", "--verify", "MERGE_HEAD",
                check=False).returncode == 0


def _head(tmp_path: Path, repo: Path) -> str:
    return _git(tmp_path, repo, "rev-parse", "HEAD").stdout.strip()


def _unmerged(tmp_path: Path, repo: Path) -> "list[str]":
    return _git(tmp_path, repo, "diff", "--name-only", "--diff-filter=U").stdout.split()


def _assert_concluded_and_fresh(tmp_path: Path, repo: Path, r, *, ids: "tuple[str, ...]",
                                words: "tuple[str, ...]") -> None:
    """The merge is committed (two parents, no MERGE_HEAD, a clean tree), and HEAD's generated
    files are byte-equal to a fresh compile that holds every merged unit."""
    assert r.returncode == 0, _out(r)
    assert not _in_merge(tmp_path, repo), _out(r)
    parents = _git(tmp_path, repo, "rev-list", "--parents", "-n", "1", "HEAD").stdout.split()
    assert len(parents) == 3, f"HEAD is not a merge commit: {parents}\n{_out(r)}"
    assert _git(tmp_path, repo, "status", "--porcelain").stdout == "", _out(r)
    fresh = _render(repo)
    for rel in GENERATED:
        have = _git(tmp_path, repo, "show", f"HEAD:{rel}").stdout.encode()
        assert have == fresh[rel], f"HEAD's {rel} is not a fresh compile\n{_out(r)}"
        assert b"<<<<<<<" not in have, rel
    compiled = fresh[COMPILED].decode()
    sidecar = fresh[SIDECAR].decode()
    for uid in ids:
        assert f'"{uid}"' in compiled, uid
    for w in words:
        assert w in sidecar, w


def test_generated_only_conflict_is_regenerated_and_the_merge_concluded(tmp_path):
    """L337 (4): both branches add a local unit, so a plain `git merge master` conflicts in the
    compiled file and the prefilter and nowhere else; the script regenerates both from the
    merged layers, commits the merge and proves HEAD equals a fresh compile."""
    repo = _repo(tmp_path, {})
    _diverge(tmp_path, repo,
             task_units={"zz-merge-b": ("mergeprobeb", "MERGE-B-TEXT: the task's unit.")},
             master_units={"zz-merge-a": ("mergeprobea", "MERGE-A-TEXT: master's unit.")})
    task_tip = _head(tmp_path, repo)
    # The premise is real: git itself stops on exactly the two generated files.
    plain = _git(tmp_path, repo, "merge", "--no-commit", "master", check=False)
    assert plain.returncode != 0 and sorted(_unmerged(tmp_path, repo)) == sorted(GENERATED), (
        plain.stdout + plain.stderr)
    _git(tmp_path, repo, "merge", "--abort")

    r = _run(tmp_path, str(repo))
    _assert_concluded_and_fresh(tmp_path, repo, r, ids=("zz-merge-a", "zz-merge-b"),
                                words=("mergeprobea", "mergeprobeb"))
    assert _git(tmp_path, repo, "rev-parse", "HEAD^1").stdout.strip() == task_tip
    for rel in GENERATED:
        assert rel in r.stdout, f"the script does not name the regenerated {rel}\n{_out(r)}"
    assert "proof" in r.stdout.lower(), _out(r)


def test_source_conflict_stops_names_the_file_and_continue_concludes(tmp_path):
    """A conflict outside the generated files is the agent's: the script stops, names the file,
    commits nothing and leaves the merge in progress. After the agent resolves and stages it,
    `--continue` regenerates the generated files, commits the merge and proves it."""
    unit = ".claude/triggers/zz-merge-a.md"
    repo = _repo(tmp_path, {"zz-merge-a": ("mergeprobea", "MERGE-A-TEXT: base.")})
    _diverge(tmp_path, repo,
             task_units={"zz-merge-a": ("mergeprobea", "MERGE-A-TEXT: the task's change.")},
             master_units={"zz-merge-a": ("mergeprobea", "MERGE-A-TEXT: master's change.")})
    task_tip = _head(tmp_path, repo)

    r = _run(tmp_path, str(repo))
    assert r.returncode == 1, _out(r)
    assert unit in r.stderr, f"the conflicted source file is not named\n{_out(r)}"
    assert _in_merge(tmp_path, repo), f"the merge was not left for the agent\n{_out(r)}"
    assert _head(tmp_path, repo) == task_tip, f"something was committed\n{_out(r)}"
    assert unit in _unmerged(tmp_path, repo), _out(r)
    assert "<<<<<<<" in (repo / unit).read_text(), "the conflict was resolved for the agent"

    # The agent resolves the source conflict by hand and stages it; the generated files stay
    # conflicted, for the script.
    (repo / unit).write_text(_unit("zz-merge-a", "mergeprobea", "MERGE-A-TEXT: both changes."))
    _git(tmp_path, repo, "add", "--", unit)
    r2 = _run(tmp_path, "--continue", str(repo))
    _assert_concluded_and_fresh(tmp_path, repo, r2, ids=("zz-merge-a",), words=("mergeprobea",))
    assert "both changes" in _render(repo)[COMPILED].decode(), _out(r2)


def _stale_compiled_at_head(tmp_path: Path, repo: Path) -> None:
    p = repo / COMPILED
    p.write_bytes(p.read_bytes().replace(b'"schema": 1', b'"schema": 1 '))
    _git(tmp_path, repo, "commit", "-q", "-am", "hand-edited compiled file")


def _dirty_tracked(tmp_path: Path, repo: Path) -> None:
    p = repo / ".claude" / "triggers" / "zz-merge-a.md"
    p.write_text(p.read_text() + "\nan uncommitted edit\n")


@pytest.mark.parametrize("plant,rc,needle,env", [
    # the proof is a guard that can fail: up to date, but HEAD's compiled file is not a compile
    pytest.param(_stale_compiled_at_head, 1, COMPILED, {}, id="stale-compiled-at-head"),
    # a tracked edit would ride into the merge commit
    pytest.param(_dirty_tracked, 2, "uncommitted", {}, id="dirty-tracked-tree"),
    # no interpreter: named, never a merge without the regeneration
    pytest.param(None, 2, "nope/python", {"RMX_DEV_PYTHON": "nope/python"}, id="no-interpreter"),
])
def test_the_script_stops_loudly_and_changes_nothing(tmp_path, plant, rc, needle, env):
    repo = _repo(tmp_path, {"zz-merge-a": ("mergeprobea", "MERGE-A-TEXT: base.")})
    if plant is not None:
        plant(tmp_path, repo)
    head = _head(tmp_path, repo)
    r = _run(tmp_path, str(repo), **env)
    assert r.returncode == rc, _out(r)
    assert needle in r.stderr, _out(r)
    assert _head(tmp_path, repo) == head and not _in_merge(tmp_path, repo), _out(r)
