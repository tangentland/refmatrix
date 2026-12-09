"""The check runner, its event detection and the packaged checks' builtins (task-I1.e, plan-32;
ADR-0007 #contract, #t4-two-triggers, #amend-8).

Why: an obligation that falls due at a commit, a merge or a release was a line of prose an
agent had to remember (R097 lint the GMD, R113 the POP in the commit, R158 a registry row for a
named bug, R162 a `fixed` sha reachable from master, L216 the open findings at a release). A
`check` unit names the command that proves it, and this module runs those commands at the event:

- `run_checks` runs every compiled `check` unit of an event (`commit`; `merge` = merge + commit
  over the range's files; `release` = release + commit), each `run:` as `sh -c` from the
  repository root with `RMX_CHECK_ON`, `RMX_CHECK_FILES`, `RMX_CHECK_RANGE`,
  `RMX_CHECK_MESSAGE` and `RMX_CHECK_COMMIT` (empty while the commit is being made: read the
  index; else the sha judged). Exit 0 passes; any other exit fails with the unit's text and the
  last lines of the command's stderr. A command that cannot start (sh's 126 / 127, or no shell)
  or that outlives `RMX_CHECK_TIMEOUT_S` (60 s by default) fails as `could not run`, named
  (D2: a check never passes by not running). The commands run side by side, so the event's
  worst case is ONE timeout, not the timeout times the checks (risk 4).
- `hook_context` reads the event from the repository for the generated `commit-msg` hook (D3):
  `merge` when MERGE_HEAD exists, `release` when the staged diff changes the version line of
  `pyproject.toml`, else `commit`. `head_context` judges a commit already made, for the
  PostToolUse leg in a clone that has no generated hook (D4, `instructions.fire`).
- `BUILTINS` are the packaged checks' logic over git state and files (D5), each reached as
  `rmx rules builtin <name>` from a unit's `run:`. None calls the daemon or opens a store.

Every git call here inherits the caller's environment on purpose: inside a `git commit -a`
hook git points `GIT_INDEX_FILE` at the commit's own temporary index, and a check that dropped
it would read the wrong index (the fixture runner's `instructions._git` drops it, because a
fixture must never touch the caller's repository; this module reads the caller's repository).
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

CHECK_TIMEOUT_S = 60.0
# D2's test knob (RED's trap 2, L304): seconds, a positive number.
CHECK_TIMEOUT_ENV = "RMX_CHECK_TIMEOUT_S"
EVENTS = ("commit", "merge", "release")
# The units each event runs, in order: a merge also runs the commit checks over the range's
# files (M3), a release the commit checks over its own (D1).
RUNS = {"commit": ("commit",), "merge": ("merge", "commit"), "release": ("release", "commit")}
# sh's exits for a command it could not find (127) or not execute (126): the check did not run.
_CANNOT_START = (126, 127)
STDERR_TAIL_LINES = 5
GIT_CALL_TIMEOUT_S = 20.0
POP_REL = "workflow/plan-of-plans.md"
REGISTRY_REL = "workflow/bug_registry.md"
TEMPLATES_REL = "src/refmatrix/templates"
OPEN_REL = "workflow/bullshit/OPEN.md"
PYPROJECT_REL = "pyproject.toml"
TRUNK = "master"
_VERSION_LINE_RE = re.compile(r"(?m)^\s*version\s*=.*$")
_VERSION_DIFF_RE = re.compile(r"(?m)^[+-][ \t]*version[ \t]*=")
_PLAN_RE = re.compile(r"workflow/plans/[^/]+\.md")
_BUG_RE = re.compile(r"\bbug-(\d+)\b")
_SHA_RE = re.compile(r"`([0-9a-f]{7,40})`")


class CheckError(Exception):
    """The runner cannot run at all (not a git work tree, an unreadable compiled table, a git
    call that failed). Its text names the file or the call; the CLI says it and exits 1."""


# ---- git ---------------------------------------------------------------------------------------

def _git(repo: Path, *args: str, ok=(0,)) -> "subprocess.CompletedProcess[str]":
    """One bounded git call in `repo`, with the caller's environment (see the module
    docstring: never drop GIT_INDEX_FILE here). Raises CheckError naming the call on a
    timeout, a missing git or an exit outside `ok`."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(["git", *args], cwd=str(repo), env=env, capture_output=True,
                           text=True, timeout=GIT_CALL_TIMEOUT_S)
    except subprocess.TimeoutExpired as e:
        raise CheckError(f"`git {' '.join(args)}` in {repo} timed out after "
                         f"{GIT_CALL_TIMEOUT_S:.0f}s") from e
    except OSError as e:
        raise CheckError(f"`git {' '.join(args)}` in {repo} could not run: {e}") from e
    if r.returncode not in ok:
        err = " / ".join(ln.strip() for ln in (r.stderr or r.stdout).splitlines() if ln.strip())
        raise CheckError(f"`git {' '.join(args)}` in {repo} exited {r.returncode}: "
                         f"{err or '(no output)'}")
    return r


def _rev(repo: Path, spec: str) -> "str | None":
    """The commit `spec` names, or None when it names none."""
    r = _git(repo, "rev-parse", "-q", "--verify", f"{spec}^{{commit}}", ok=(0, 1, 128))
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def toplevel(cwd: "Path | str") -> Path:
    """The work tree root of `cwd`; CheckError when it is not in one."""
    r = _git(Path(cwd), "rev-parse", "--show-toplevel", ok=(0, 128))
    if r.returncode != 0 or not r.stdout.strip():
        raise CheckError(f"{cwd} is not inside a git work tree, so no check can run")
    return Path(r.stdout.strip())


def _names(out: str) -> "list[str]":
    """`--name-only -z` output as paths, in order, without duplicates."""
    seen: "list[str]" = []
    for p in out.split("\0"):
        if p and p not in seen:
            seen.append(p)
    return seen


def _parents(repo: Path, commit: str) -> "list[str]":
    line = _git(repo, "rev-list", "--parents", "-n", "1", commit).stdout.split()
    return line[1:]


def on_trunk(repo: Path) -> bool:
    """Is HEAD's branch the trunk (`TRUNK`)? A detached HEAD is not."""
    r = _git(repo, "symbolic-ref", "-q", "--short", "HEAD", ok=(0, 1))
    return r.stdout.strip() == TRUNK


def version_line_changed(old: "str | None", new: "str | None") -> bool:
    """Do two texts of `pyproject.toml` differ in a `version = …` line? A file that appears or
    goes counts when the side that has it carries one."""
    return (_VERSION_LINE_RE.findall(old or "") != _VERSION_LINE_RE.findall(new or ""))


# ---- the context of one run --------------------------------------------------------------------

@dataclass
class Context:
    """What a check sees (D1). `commit` is "" while the commit is being made (the commit-msg
    hook: read the index, the parent is HEAD) and the judged sha otherwise (D4)."""
    repo: Path
    event: str
    files: "list[str]"
    range: str = ""
    message: "str | None" = None
    commit: str = ""
    cleanup: "list[Path]" = field(default_factory=list)

    def env(self) -> "dict[str, str]":
        return {"RMX_CHECK_ON": self.event, "RMX_CHECK_FILES": "\n".join(self.files),
                "RMX_CHECK_RANGE": self.range, "RMX_CHECK_MESSAGE": self.message or "",
                "RMX_CHECK_COMMIT": self.commit}

    def close(self) -> None:
        for p in self.cleanup:
            try:
                p.unlink(missing_ok=True)
            except OSError as e:
                print(f"rmx rules check: the temp message file {p} was not removed: {e}",
                      file=sys.stderr)


def detect_event(repo: Path) -> str:
    """D3: the event of the commit being made in `repo`, read from the repository: `merge`
    when MERGE_HEAD exists, `release` when the staged diff changes the version line of
    `pyproject.toml`, else `commit`."""
    if _rev(repo, "MERGE_HEAD") is not None:
        return "merge"
    head = _rev(repo, "HEAD")
    diff = _git(repo, "diff", "--cached", "-U0", *([head] if head else []), "--",
                PYPROJECT_REL).stdout
    return "release" if _VERSION_DIFF_RE.search(diff) else "commit"


def _merge_range(repo: Path, base: str, tips: "list[str]") -> "tuple[str, list[str]]":
    """(range, files) of a merge of `tips` into `base`: the branch's commits (`base..tip`) and
    the files the branch changed since it left the trunk (`base...tip`), never the trunk's own."""
    files: "list[str]" = []
    for tip in tips:
        out = _git(repo, "diff", "--name-only", "-z", "--no-renames", f"{base}...{tip}").stdout
        files += [p for p in _names(out) if p not in files]
    return f"{base}..{tips[0]}", files


def merge_heads(repo: Path) -> "list[str]":
    """The commits MERGE_HEAD names while a merge is being made (an octopus names several),
    else []."""
    mh_path = _git(repo, "rev-parse", "--git-path", "MERGE_HEAD").stdout.strip()
    mh_file = Path(mh_path) if os.path.isabs(mh_path) else repo / mh_path
    if not mh_file.is_file():
        return []
    return [t for t in (_rev(repo, s) for s in mh_file.read_text().split()) if t]


def hook_context(repo: Path, on: str, message: "str | None") -> Context:
    """The context of the commit being made (the commit-msg hook, or `rmx rules check` by
    hand). `on` is `auto` (read it from the repository, D3) or an event. A merge's files and
    range are MERGE_HEAD's branch; a commit's files are the staged ones (the index git points
    the hook at, `commit -a` included)."""
    event = detect_event(repo) if on == "auto" else on
    if event not in EVENTS:
        raise CheckError(f"unknown event {on!r}; one of {', '.join(EVENTS)} or auto")
    head = _rev(repo, "HEAD")
    tips = merge_heads(repo)
    if event == "merge" and head and tips:
        rng, files = _merge_range(repo, head, tips)
    else:
        args = ["diff", "--cached", "--name-only", "-z", "--no-renames"]
        files = _names(_git(repo, *args, *([head] if head else [])).stdout)
        rng = ""
    msg = str(Path(message).resolve()) if message else None
    return Context(repo=repo, event=event, files=files, range=rng, message=msg, commit="")


def head_context(repo: Path, rev: str = "HEAD") -> Context:
    """D4: the context of the commit `rev` (HEAD) names, already made: `merge` when it has two
    or more parents (the range is its second parent's branch), `release` when it changed the
    version line of `pyproject.toml`, else `commit` (its own files). The message is the
    commit's, in a temp file removed by `Context.close`. AC-9's replay judges each commit of
    the trunk's history through this same function."""
    head = _rev(repo, rev)
    if head is None:
        raise CheckError(f"{repo} has no commit {rev} to judge")
    parents = _parents(repo, head)
    if len(parents) >= 2:
        rng, files = _merge_range(repo, parents[0], parents[1:])
        event = "merge"
    else:
        out = _git(repo, "diff-tree", "-r", "--no-commit-id", "--name-only", "-z",
                   "--no-renames", "--root", head).stdout
        files = _names(out)
        rng = f"{parents[0]}..{head}" if parents else head
        old = _show(repo, f"{parents[0]}:{PYPROJECT_REL}") if parents else None
        new = _show(repo, f"{head}:{PYPROJECT_REL}")
        event = "release" if (PYPROJECT_REL in files and version_line_changed(old, new)) \
            else "commit"
    body = _git(repo, "log", "-1", "--format=%B", head).stdout
    fd, path = tempfile.mkstemp(prefix="rmx-check-msg-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(body)
    return Context(repo=repo, event=event, files=files, range=rng, message=path, commit=head,
                   cleanup=[Path(path)])


def demote_off_trunk(ctx: Context) -> Context:
    """i1e-r1-S1 (L323 (1)), bug-636: a merge read from the repository whose HEAD is not on the
    trunk (RED into GREEN, master into a branch) is not a merge into the trunk, so it runs the
    commit checks only, over its range (i1e-c-S2, L327: its own content, a conflict resolution
    or a `bug-NNN` in its message, is still judged). The ONE rule both triggers apply: the
    PostToolUse leg had it and the commit-msg path did not, so a staged merge of master into a
    branch failed seen-failing on master's tests (perf-cc F5). An event given by hand (`--on
    merge`) is not demoted."""
    if ctx.event == "merge" and not on_trunk(ctx.repo):
        ctx.event = "commit"
    return ctx


def check_context(repo: Path, on: str = "auto", message: "str | None" = None, *,
                  head: bool = False) -> Context:
    """The context of one run, for every trigger (bug-636): the commit being made (`head`
    False: the commit-msg hook, `rmx rules check`) or the one HEAD names, already made (`head`
    True: the PostToolUse leg, `rmx rules check --head`). The off-trunk merge demotion applies
    to both whenever the event is read from the repository."""
    if head:
        if on != "auto":
            raise CheckError(f"--head reads the event from HEAD; --on {on} cannot be given "
                             "with it (use --on auto)")
        ctx = head_context(repo)
    else:
        ctx = hook_context(repo, on, message)
        if on != "auto":
            return ctx
    try:
        return demote_off_trunk(ctx)
    except CheckError:
        ctx.close()
        raise


# ---- the compiled checks -----------------------------------------------------------------------

def load_checks(project: Path) -> "list[dict]":
    """The `check` entries of `project`'s compiled table. A table that does not exist holds
    no check (a project with no unit has no table, bsd-i1b1 r1 #s-1); one that exists and
    cannot be read raises CheckError naming it (M11: unreadable is never "no checks")."""
    from refmatrix.instructions import COMPILED_REL
    cp = Path(project) / COMPILED_REL
    try:
        doc = json.loads(cp.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:
        raise CheckError(f"the compiled table {cp} cannot be read ({type(e).__name__}: {e}); "
                         "no check ran (`rmx install-hooks --apply` rewrites it)") from None
    units = doc.get("units") if isinstance(doc, dict) else None
    if not isinstance(units, list) or not all(isinstance(u, dict) for u in units):
        raise CheckError(f"the compiled table {cp} is not a compiled unit table; no check ran")
    out = []
    for u in units:
        if u.get("kind") != "check":
            continue
        if not (isinstance(u.get("id"), str) and u.get("on") in (*EVENTS, "stop", "subagent-stop")
                and isinstance(u.get("run"), str)):
            raise CheckError(f"the compiled table {cp} holds a malformed check entry "
                             f"({u.get('id')!r}); no check ran")
        out.append(u)
    return out


def check_timeout_s() -> float:
    """`RMX_CHECK_TIMEOUT_S` when set (a positive number), else CHECK_TIMEOUT_S."""
    raw = os.environ.get(CHECK_TIMEOUT_ENV)
    if raw is None or not raw.strip():
        return CHECK_TIMEOUT_S
    try:
        v = float(raw)
    except ValueError:
        raise CheckError(f"{CHECK_TIMEOUT_ENV}={raw!r} is not seconds") from None
    if not v > 0:
        raise CheckError(f"{CHECK_TIMEOUT_ENV}={raw!r} must be a positive number of seconds")
    return v


# ---- running them ------------------------------------------------------------------------------

# task-H1.c3 D12: a practice check whose project amendment's exception test exited 0
SKIPPED = "skipped"


def _exception(e: dict, ctx: "Context", env: dict, limit: float) -> "str | None":
    """Run `e`'s exception test (a project's `rel: amends` of a practice check, task-H1.c3
    D12) and return why the check is skipped, or None when it runs: the test exited non-zero,
    could not start, or was stopped at the check's own bound (an exception that cannot answer
    never skips a check)."""
    exc = e.get("exception")
    if not isinstance(exc, dict) or not isinstance(exc.get("run"), str):
        return None
    try:
        r = subprocess.run(["/bin/sh", "-c", exc["run"]], cwd=str(ctx.repo), env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=limit, start_new_session=True)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return f"its exception test ({exc.get('by') or 'the project'}'s amendment) exited 0"


@dataclass
class Result:
    """One check's verdict: `outcome` is `pass`, `fail`, `could not run` or `not judged`; `why`
    says what happened (an exit code, a timeout, a start failure, the budget); `stderr` is the
    command's last lines; `seconds` its OWN run time, start to its own end (bug-631 F6);
    `cause` the ledger's class of a verdict that is not a pass (bug-640): `fail`,
    `cannot-start`, `timeout` or `budget`."""
    id: str
    sha: "str | None"
    on: str
    text: str
    outcome: str
    why: str = ""
    stderr: str = ""
    seconds: float = 0.0
    cause: str = ""


# bug-640 (perf-cc F13): a check the dispatcher's budget stopped, or never started because the
# budget was gone, is NOT JUDGED: neither passed nor broken. It is said apart from `fail` and
# `could not run`, the once marker is not written, and the next step names a command that judges
# HEAD (`rmx rules check --head`).
NOT_JUDGED = "not judged"


@dataclass
class Report:
    event: str
    results: "list[Result]" = field(default_factory=list)
    # What to do after a failure, said once at the end (`next_step`): it depends on the trigger.
    next: "str | None" = None
    # bug-640: the dispatcher's window (seconds) and how much of it was used before the checks
    # started; None when no budget bounds the run (the commit-msg hook, `rmx rules check`).
    window_s: "float | None" = None
    before_s: "float | None" = None

    @property
    def failed(self) -> "list[Result]":
        return [r for r in self.results if r.outcome not in ("pass", SKIPPED)]

    @property
    def skipped(self) -> "list[Result]":
        return [r for r in self.results if r.outcome == SKIPPED]

    @property
    def broken(self) -> "list[Result]":
        """The checks the commit breaks: ran and failed (never one that could not run or was
        not judged, bug-640: arch-265's clean lint read "breaks 1 check")."""
        return [r for r in self.results if r.outcome == "fail"]

    @property
    def not_judged(self) -> "list[Result]":
        return [r for r in self.results if r.outcome == NOT_JUDGED]

    @property
    def finished(self) -> bool:
        """Did every check reach a verdict of its own (bug-640: the once marker is written only
        then, so a commit the budget cut is judged again on the next matching call)?"""
        return not self.not_judged

    def window_line(self) -> "str | None":
        """The budget the checks shared, said when one bounded the run (bug-640)."""
        if self.window_s is None or self.before_s is None:
            return None
        left = max(self.window_s - self.before_s, 0.0)
        return (f"the dispatcher's {self.window_s:g}s window: {self.before_s:.1f}s were used "
                f"before the checks started, {left:.1f}s were left for them")

    def as_dict(self) -> dict:
        return {"event": self.event, "ran": len(self.results), "next": self.next,
                "passed": [r.id for r in self.results if r.outcome == "pass"],
                "skipped": [{"id": r.id, "on": r.on, "why": r.why} for r in self.skipped],
                "failed": [{"id": r.id, "on": r.on, "outcome": r.outcome, "why": r.why,
                            "text": r.text, "stderr": r.stderr, "cause": r.cause,
                            "seconds": round(r.seconds, 3)} for r in self.failed],
                # bug-631 F6: every check's own run time, a pass's too
                "seconds": {r.id: round(r.seconds, 3) for r in self.results
                            if r.outcome != SKIPPED},
                "window": self.window_line()}


def _tail(path: Path) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as e:
        return f"(its stderr could not be read: {e})"
    return "\n".join([ln for ln in lines if ln.strip()][-STDERR_TAIL_LINES:])


def _kill(p: subprocess.Popen) -> None:
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError as e:
        print(f"rmx rules check: could not kill the check process group {p.pid}: {e}",
              file=sys.stderr)
    p.wait()


# How often the runner looks at its running checks: each check's end is read to this grain
# (bug-631 F6), never waited for in start order.
POLL_S = 0.005
PARTIAL_NOTE = "(partial output: the check was stopped before it finished)"


def run_checks(entries: "list[dict]", ctx: Context, *,
               deadline: "float | None" = None, window_s: "float | None" = None) -> Report:
    """Run every entry of `ctx.event`'s units (`RUNS`) side by side from `ctx.repo`, each
    bounded by `check_timeout_s()` and by `deadline` (a `time.monotonic()` value: the
    PostToolUse leg's budget, `window_s` seconds long) when that comes first.

    A command that could not start, or that outlived its own bound, is `could not run`
    (cause `cannot-start` / `timeout`). bug-640 (perf-cc F13): a check the budget stopped is
    `not judged` (cause `budget`), and once the budget is gone no further check is started: it
    is `not judged` too, as not started (the old runner started them anyway and killed whichever
    the wait reached first, so a fast check passed and gmd-lint was cut by accident). bug-631
    F6: each check's `seconds` is its own run, read as each process ends (the old wait in start
    order gave a 7 ms check the end time of gmd-lint before it)."""
    wanted = [e for e in entries if e.get("on") in RUNS[ctx.event]]
    rep = Report(event=ctx.event)
    if not wanted:
        return rep
    limit = check_timeout_s()
    env = dict(os.environ, **ctx.env())
    t0 = time.monotonic()
    end = t0 + limit
    by_budget = deadline is not None and deadline < end
    if by_budget:
        end = deadline
    if deadline is not None and window_s is not None:
        rep.window_s, rep.before_s = window_s, max(window_s - (deadline - t0), 0.0)

    def budget_gone(r: Result) -> None:
        r.outcome, r.cause = NOT_JUDGED, "budget"
        r.why = ("not started: the dispatcher's budget was gone before it could start"
                 + (f" ({rep.window_line()})" if rep.window_line() else ""))

    running: "list[tuple[Result, subprocess.Popen, Path, float]]" = []
    with tempfile.TemporaryDirectory(prefix="rmx-checks-") as tmp:
        for i, e in enumerate(wanted):
            err = Path(tmp) / f"{i}.err"
            res = Result(id=e["id"], sha=e.get("sha"), on=e["on"], text=str(e.get("text") or ""),
                         outcome="pass")
            rep.results.append(res)
            if by_budget and time.monotonic() >= end:
                budget_gone(res)
                continue
            why = _exception(e, ctx, env, max(end - time.monotonic(), 0.1))
            if why is not None:
                res.outcome, res.why = SKIPPED, why
                continue
            if by_budget and time.monotonic() >= end:
                budget_gone(res)
                continue
            try:
                with err.open("wb") as ef:
                    # stdout joins stderr: a check that says why on stdout (bsd-tally.py)
                    # still shows its last lines.
                    started = time.monotonic()
                    p = subprocess.Popen(["/bin/sh", "-c", e["run"]], cwd=str(ctx.repo), env=env,
                                         stdin=subprocess.DEVNULL, stdout=ef,
                                         stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as ex:
                res.outcome, res.cause = "could not run", "cannot-start"
                res.why = f"the shell could not start: {ex}"
                continue
            running.append((res, p, err, started))
        while running:
            now = time.monotonic()
            still = []
            for res, p, err, started in running:
                rc = p.poll()
                if rc is None and now < end:
                    still.append((res, p, err, started))
                    continue
                if rc is None:
                    _kill(p)
                    res.seconds = time.monotonic() - started
                    res.stderr = "\n".join(x for x in (PARTIAL_NOTE, _tail(err)) if x)
                    if by_budget:
                        res.outcome, res.cause = NOT_JUDGED, "budget"
                        res.why = (f"stopped by the dispatcher's budget after {res.seconds:.1f}s "
                                   "of its own run"
                                   + (f" ({rep.window_line()})" if rep.window_line() else ""))
                    else:
                        res.outcome, res.cause = "could not run", "timeout"
                        res.why = f"timed out after {limit:g}s ({CHECK_TIMEOUT_ENV})"
                    continue
                res.seconds = now - started
                res.stderr = _tail(err)
                if rc == 0:
                    continue
                if rc in _CANNOT_START:
                    # CF2 `#builtins`: a usage error in its stderr tail is a runtime that lacks
                    # what the check names (an unknown builtin exits 127 with click's line):
                    # cause `skew`, routed to `rmx install-hooks --check`, never to an amend
                    from refmatrix.instructions import USAGE_ERROR_RE
                    res.outcome = "could not run"
                    res.cause = "skew" if USAGE_ERROR_RE.search(res.stderr) else "cannot-start"
                    # i1e-c-M1 (L327): the command's own last stderr line names the cause
                    # (gmd-lint: "no dev interpreter …"); sh's generic class is the fallback.
                    cause = (res.stderr.splitlines()[-1].strip() if res.stderr else "") or (
                        "not found" if rc == 127 else "not executable")
                    res.why = f"its command could not start (exit {rc}: {cause})"
                else:
                    res.outcome, res.cause = "fail", "fail"
                    res.why = f"exit {rc}"
            running = still
            if running:
                time.sleep(min(POLL_S, max(end - time.monotonic(), 0.0)) or POLL_S)
    rep.next = next_step(ctx, rep)
    return rep


def format_report(rep: Report, *, where: str = "") -> "list[str]":
    """The text a terminal (the hook) or an agent (the PostToolUse leg) reads: one line per
    check that did not pass naming its id with `fail`, `could not run` or `not judged`, its own
    seconds, its text, and its stderr's last lines; a one-line pass summary when nothing
    failed. A budget that bounded the run is named with what was used before the checks."""
    if not rep.results:
        return [f"rmx rules check: no checks for {rep.event}{where}"]
    # task-H1.c3 D12: each skip is printed with its reason, and counted
    out = [f"rmx rules check: {r.id} skipped ({r.on} check, {rep.event}{where}): {r.why}"
           for r in rep.skipped]
    n_skip = f", {len(rep.skipped)} skipped" if rep.skipped else ""
    if not rep.failed:
        ran = len(rep.results) - len(rep.skipped)
        return out + [f"rmx rules check: {ran} check(s) for {rep.event}{where} passed{n_skip}"]
    for r in rep.failed:
        secs = "" if r.outcome == NOT_JUDGED and not r.seconds else f", {r.seconds:.2f}s"
        out.append(f"rmx rules check: {r.id} {r.outcome} ({r.on} check, {rep.event}{where}"
                   f"{secs}): {r.why}")
        out += [f"  {ln}" for ln in r.text.splitlines()]
        if r.stderr:
            out += [f"  | {ln}" for ln in r.stderr.splitlines()]
    parts = [f"{len(x)} {name}" for x, name in ((rep.broken, "failed"),
                                                ([r for r in rep.failed
                                                  if r.outcome == "could not run"],
                                                 "could not run"),
                                                (rep.not_judged, NOT_JUDGED)) if x]
    out.append(f"rmx rules check: {len(rep.failed)} of {len(rep.results)} check(s) for "
               f"{rep.event}{where} did not pass ({', '.join(parts)}){n_skip}")
    if rep.not_judged and rep.window_line():
        out.append(f"rmx rules check: {rep.window_line()}")
    if rep.next:
        out.append(f"rmx rules check: {rep.next}")
    return out


# i1e-r1-B1 (L323 (1)): the next step depends on the trigger. The units' own Fix lines say only
# what to change; this line says how to land it. Amending after trigger one rewrote the PREVIOUS
# commit (a stopped release folded its bump into the last merge), so the text never says
# "amend" where the commit was not made.
# The closing next step of a check report, one class table (bug-680; PATTERN
# hint-route-not-followed `#class-fix-per-function`): `next_step` prints only through it, and
# `tests/test_instruction_dispatch.py::test_every_next_step_hint_works` plants each class that
# names a command and runs that command as printed.
# - not-made / merge-held: trigger one (the commit-msg hook) stopped the commit being made.
# - made: a commit already made that a check broke: fix it and amend.
# - judge-head (bug-640): a commit already made that a check did not judge (cut by the budget,
#   or the check could not start) has nothing known to fix; the step is the command that judges
#   HEAD. Appended to `made` when a check also failed.
# - unjudged: no check broke the commit, some did not judge it.
NEXT_STEP_LINES = {
    "not-made": ("the commit was not made: fix, stage the fix, and run `git commit` again "
                 "(HEAD is still the previous commit)"),
    "merge-held": ("the merge commit was not made and MERGE_HEAD is kept: fix, stage the fix, "
                   "then run `git commit` to conclude the merge"),
    "made": "commit {short} is made: fix it and amend before the lead merges",
    "judge-head": ("run `rmx rules check --on auto --head` in {repo} to judge commit {short} "
                   "with every check"),
    "unjudged": ("commit {short} is made and no check is known to break it, but {n} check(s) "
                 "did not judge it: run `rmx rules check --on auto --head` in {repo} to judge "
                 "commit {short} with every check"),
    # CF2 `#builtins` (680-B1): a check whose cause is `skew` could not run because the rmx that
    # ran it lacks the builtin it names. The same runtime cannot judge it, so it is never routed
    # to an amend or to `--head`; appended to the other results' step when both are present.
    "skew": ("{n} check(s) could not run because the rmx that ran them lacks the builtin each "
             "names: `rmx install-hooks --check` names each, and they are judged once a deploy "
             "has them"),
    # ... and at trigger one, when every check that did not pass is a skew: nothing to fix.
    "skew-not-made": "the commit was not made (HEAD is still the previous commit)",
    "skew-merge-held": "the merge commit was not made and MERGE_HEAD is kept",
}

# i1e-r1-S2 with M2 (L323 (5)): the clone leg's own trigger, one simple command that makes a
# commit: `git [-C <dir>] commit` or `git [-C <dir>] merge`, never `merge-base`, `commit-tree`,
# `merge --abort` / `--quit`, nor `git merge` quoted inside another command's argument (a
# `git log --grep 'git merge'`). It is matched against each simple command's words from their
# start, so a quoted argument never reaches it. The prefilter literals of the leg are the
# words with their leading space (` commit`, ` merge`), which `git -C <dir> commit` holds and
# `git commit` too; a unit's own bind decides only that the leg exists (delivery_event).
LEG_CALL_RE = re.compile(r"^git +(-C +\S+ +)?(commit|merge)( |$)")
LEG_SKIP_RE = re.compile(r"^git +(-C +\S+ +)?merge +--(abort|quit)( |$)")
LEG_PREFILTER = (" commit", " merge")


def leg_calls(command: str, cwd: str) -> "list[str | None]":
    """The directories of the simple commands of `command` that make a commit (LEG_CALL_RE,
    not LEG_SKIP_RE): `cwd` moved by a leading `cd X &&` and by `git -C X` (shell_calls, the
    walk the dispatcher's `effective_targets` shares). None for a target that cannot be known
    (`cd $X`). Empty when no simple command makes a commit."""
    from refmatrix import shell_calls
    out: "list[str | None]" = []
    for c in shell_calls.calls(command, cwd or ""):
        text = " ".join(c.words)
        if not LEG_CALL_RE.search(text) or LEG_SKIP_RE.search(text):
            continue
        t = None if (not c.repo or c.repo.startswith("?")) else c.repo
        if t not in out:
            out.append(t)
    return out


def next_step(ctx: Context, rep: "Report | None" = None) -> str:
    """The closing instruction for `ctx`'s trigger: a commit being made (trigger one, the
    commit-msg hook: not made, MERGE_HEAD kept for a merge) or one already made (trigger two,
    the PostToolUse leg on HEAD: amend). bug-640: for a commit already made, a check that did
    not judge it (`not judged`, `could not run`) is no break: the step names `rmx rules check
    --head`, and says amend only when a check failed.

    CF2 `#builtins`: a `skew` (the runtime lacks the builtin the check names) is never routed to
    an amend or to `--head`: its `skew` line is appended to the other results' step, or is the
    step when it is the only kind; at trigger one, when every check that did not pass is a skew,
    the step says the commit was not made and gives the skew line, never "fix, stage the fix"."""
    failed = rep.failed if rep else []
    skews = [r for r in failed if r.cause == "skew"]
    others = [r for r in failed if r.cause != "skew"]
    skew = NEXT_STEP_LINES["skew"].format(n=len(skews)) if skews else ""
    merge = not ctx.commit and ctx.event == "merge" and _rev(ctx.repo, "MERGE_HEAD") is not None
    if skews and not others:
        if ctx.commit:
            return skew
        return NEXT_STEP_LINES["skew-merge-held" if merge else "skew-not-made"] + ": " + skew
    if ctx.commit:
        short = ctx.commit[:7]
        unjudged = [r for r in others if r.outcome != "fail"]
        if rep is not None and not rep.broken and unjudged:
            text = NEXT_STEP_LINES["unjudged"].format(short=short, n=len(unjudged),
                                                      repo=ctx.repo)
        else:
            text = NEXT_STEP_LINES["made"].format(short=short)
            if unjudged:
                text += "; then " + NEXT_STEP_LINES["judge-head"].format(repo=ctx.repo,
                                                                         short=short)
    else:
        text = NEXT_STEP_LINES["merge-held" if merge else "not-made"]
    return text + ("; " + skew if skew else "")


def ledger_rows(rep: Report, *, session=None, agent_id=None, agent_type=None,
                tool=None) -> "list[dict]":
    """D1's rows: one `check_run` per run, one `check_failed` per check that did not pass. A
    row holds the unit id, the event and the outcome: no file name, message or command text
    (AC-12)."""
    if not rep.results:
        return []
    base = {"session": session, "agent_id": agent_id, "agent_type": agent_type,
            "event": rep.event, "tool": tool, "type": "check"}
    rows = [dict(base, unit=r.id, unit_sha=r.sha, outcome="check_failed",
                 cause=_row_cause(r)) for r in rep.failed]
    # bug-631 F6: the run's own seconds per check, a pass's too; bug-640: the window it shared
    took = ", ".join(f"{r.id} {r.seconds:.2f}s" for r in rep.results if r.outcome != SKIPPED)
    window = (f"; window {rep.window_s:g}s, {rep.before_s:.1f}s used before the checks"
              if rep.window_s is not None and rep.before_s is not None else "")
    rows.append(dict(base, unit=None, unit_sha=None, outcome="check_run",
                     cause=f"{len(rep.results)} ran, {len(rep.failed)} did not pass"
                           f" ({len(rep.broken)} failed, {len(rep.not_judged)} not judged); "
                           f"{took}{window}"))
    return rows


def _row_cause(r: Result) -> str:
    """bug-640: a `check_failed` row's cause, `<class> <seconds>s` with the class `fail`,
    `cannot-start`, `timeout` or `budget` (`budget not-started` for a check the spent budget
    never started), so a budget cut, a missing script and the 60 s timeout no longer read
    alike in the ledger."""
    cls = r.cause or ("fail" if r.outcome == "fail" else "cannot-start")
    if r.outcome == NOT_JUDGED and not r.why.startswith("stopped"):
        return f"{cls} not-started"
    return f"{cls} {r.seconds:.2f}s"


def generated_hook_installed(repo: Path) -> bool:
    """Is the generated `commit-msg` hook installed where git runs `repo`'s hooks (D4: then
    trigger one already judged the commit, M7)?"""
    from refmatrix.hooks import GIT_HOOK_MARKER_RE
    path = _git(repo, "rev-parse", "--git-path", "hooks/commit-msg").stdout.strip()
    p = Path(path) if os.path.isabs(path) else repo / path
    try:
        return bool(GIT_HOOK_MARKER_RE.search(p.read_text(encoding="utf-8", errors="replace")))
    except FileNotFoundError:
        return False
    except OSError as e:
        raise CheckError(f"{p} exists and cannot be read ({e}), so it is unknown whether the "
                         "generated commit-msg hook judged the commit") from e


# ---- the builtins (D5): `rmx rules builtin <name>` ---------------------------------------------

@dataclass
class _Env:
    """A builtin's view, read from the RMX_CHECK_* variables the runner set."""
    repo: Path
    on: str
    files: "list[str]"
    range: str
    message: str
    commit: str

    @classmethod
    def from_environ(cls, cwd: "Path | str") -> "_Env":
        repo = toplevel(cwd)
        msg_path = os.environ.get("RMX_CHECK_MESSAGE") or ""
        message = ""
        if msg_path:
            try:
                message = Path(msg_path).read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                raise CheckError(f"the commit message {msg_path} cannot be read: {e}") from e
        on = os.environ.get("RMX_CHECK_ON") or "commit"
        files = [f for f in (os.environ.get("RMX_CHECK_FILES") or "").splitlines() if f]
        return cls(repo=repo, on=on, files=files, range=os.environ.get("RMX_CHECK_RANGE") or "",
                   message=message, commit=os.environ.get("RMX_CHECK_COMMIT") or "")

    def new(self, path: str) -> "str | None":
        """`path` in the commit judged: the index while it is being made, else its tree."""
        return _show(self.repo, f"{self.commit}:{path}" if self.commit else f":{path}")

    def old(self, path: str) -> "str | None":
        """`path` in the commit's first parent (HEAD while it is being made)."""
        parent = f"{self.commit}^1" if self.commit else "HEAD"
        if _rev(self.repo, parent) is None:
            return None
        return _show(self.repo, f"{parent}:{path}")

    def parents(self) -> "list[str]":
        """Every parent of the commit judged: its parents once made, else HEAD and the
        MERGE_HEAD tips while it is being made ([] for a root commit)."""
        if self.commit:
            return _parents(self.repo, self.commit)
        head = _rev(self.repo, "HEAD")
        return ([head] if head else []) + merge_heads(self.repo)

    def olds(self, path: str) -> "list[str | None]":
        """`path` in every parent of the commit judged (`[None]` for a root commit): a merge
        has a side per parent, and a change is the merge's own only when it differs from
        every one of them (bug-630)."""
        return [_show(self.repo, f"{p}:{path}") for p in self.parents()] or [None]

    def ends(self) -> "tuple[str, str] | None":
        """(base, tip) of the range, or None when there is none (a commit being made)."""
        if ".." not in self.range:
            return None
        a, b = self.range.split("..", 1)
        return a, b

    def sources(self) -> str:
        """The merge message and every `.md` file the range adds, at the branch's tip: where
        a summary's lines may stand."""
        return "\n".join(self.source_texts())

    def source_texts(self, *also: str) -> "list[str]":
        """`sources` as its separate texts, so a reader can tell one file's sections from the
        next's (seen-failing's short-name rows). `also`: more paths to read at the tip; a path
        the range adds AND names in `also` is read once (bug-637: seen-failing read an added
        summary twice and reported its surviving mutant twice)."""
        texts = [self.message]
        ends = self.ends()
        if ends:
            a, b = ends
            out = _git(self.repo, "diff", "--name-only", "-z", "--no-renames",
                       "--diff-filter=A", f"{a}...{b}").stdout
            paths = [p for p in _names(out) if p.endswith(".md")]
            paths += [p for p in also if p not in paths]
            texts += [_show(self.repo, f"{b}:{p}") or "" for p in paths]
        return texts


def _show(repo: Path, spec: str) -> "str | None":
    """The blob `spec` (`<rev>:<path>` or `:<path>`) as text, None when it does not exist."""
    r = _git(repo, "cat-file", "-e", spec, ok=(0, 1, 128))
    if r.returncode != 0:
        return None
    return _git(repo, "show", spec).stdout


def _cells(line: str) -> "list[str]":
    """The cells of one markdown table row (a `\\|` inside a cell is not a separator)."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def _table_rows(text: str, key: str, row_id: "str | None" = None) -> "list[dict[str, str]]":
    """Every row of every table in `text` whose header has a `key` column (compared
    case-insensitively), as {lower-case header: cell}.

    With `row_id` (a pattern a row's first cell fullmatches) the header holds across lines that
    are not table rows, and only the rows whose first cell matches are read. fix-handoff-check
    (2026-11-30): `workflow/bug_registry.md` carries its convention comment between rows (lines
    88-97 at 4027565a), and the plain reader dropped the header there, so fixed-is-reachable
    judged 44 of its 394 rows. Every reader of the registry's cells goes through
    `registry_rows`."""
    rows: "list[dict[str, str]]" = []
    header: "list[str] | None" = None
    for ln in text.splitlines():
        if not ln.lstrip().startswith("|"):
            if row_id is None:
                header = None
            continue
        cells = _cells(ln)
        low = [c.lower() for c in cells]
        if key in low:
            header = low
            continue
        if header is None or all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if row_id is not None and not re.fullmatch(row_id, cells[0] if cells else ""):
            continue
        rows.append({h: (cells[i] if i < len(cells) else "") for i, h in enumerate(header)})
    return rows


def registry_rows(text: "str | None") -> "dict[str, dict[str, str]]":
    """{`bug-NNN`: row} of the bug registry `text`, every row whatever stands between them (the
    one reader of the registry's rows; see `_table_rows`)."""
    return {r["id"]: r for r in _table_rows(text or "", "id", row_id=r"bug-\d+")}


def _registry_ids(text: "str | None") -> "set[int]":
    """The registry's bug ids, read by line (`| bug-NNN |`): no header needed, so every row
    counts whatever stands between them (registry-row). A reader of a row's CELLS
    goes through `registry_rows`."""
    return {int(m) for m in re.findall(r"(?m)^\|\s*bug-(\d+)\s*\|", text or "")}


def _plan_status(text: "str | None") -> "str | None":
    """A plan file's `metadata.status`, or None (no file, no frontmatter, no status)."""
    if not text or not text.startswith("---\n"):
        return None
    head = text[4:].partition("\n---")[0]
    m = re.search(r"(?m)^metadata:\s*\n((?:[ \t]+.*\n?)*)", head + "\n")
    if not m:
        return None
    s = re.search(r"(?m)^[ \t]+status:[ \t]*(.*?)[ \t]*$", m.group(1))
    return s.group(1).strip("'\"") if s else None


# Task 35.3 D4: the POP's views read records (`<!-- gmd:view from=pop/queue/ ... -->`). The
# marker grammar is SPEC §3's attribute list, read here without the vendored toolkit: this module
# is packaged and cannot load `tools/gmd/lint.py`, so `pop_sources` reads the markers itself and
# R10 holds it equal to `lint.view_sources` on the real POP.
_VIEW_MARKER_RE = re.compile(r"^<!--\s*gmd:view(?:\s+(.*?))?\s*-->\s*$")
_VIEW_PARAM_RE = re.compile(r'([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)')
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def _unfenced_lines(text: str) -> "list[tuple[int, str]]":
    """(index, line) of every line of `text` outside a fenced code block: a marker shown as an
    example inside a fence is no view."""
    out: "list[tuple[int, str]]" = []
    fence = ""
    for i, ln in enumerate(text.splitlines()):
        m = _FENCE_RE.match(ln)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                    and not ln.strip()[len(m.group(1)):].strip():
                fence = ""
            continue
        if m:
            fence = m.group(1)
            continue
        out.append((i, ln))
    return out


def pop_sources(pop_text: "str | None") -> "list[str]":
    """35.3 D4: the files the POP's views read, from its own `gmd:view` markers: each `from`
    path (split on `,`, a quoted value's spaces kept inside it), joined to the POP's directory
    and normalized, repo-relative; a directory keeps its trailing `/` and means the `*.md` files
    directly in it. A fenced marker, a marker with no `from` and a path that leaves the repo add
    nothing (lint reports them: `view-bad-param`, `view-source-outside`). A POP with no marker
    has no sources, and pop-in-commit then behaves as before 35.3."""
    base = posixpath.dirname(POP_REL)
    out: "list[str]" = []
    for _i, ln in _unfenced_lines(pop_text or ""):
        m = _VIEW_MARKER_RE.match(ln)
        if not m:
            continue
        params = dict(_VIEW_PARAM_RE.findall(m.group(1) or ""))
        raw = params.get("from", "")
        if len(raw) >= 2 and raw[0] == raw[-1] == '"':
            raw = raw[1:-1]
        for item in (x.strip() for x in raw.split(",")):
            if not item or item.startswith("/"):
                continue
            path = posixpath.normpath(posixpath.join(base, item))
            if path == ".." or path.startswith("../"):
                continue
            path += "/" if item.endswith("/") else ""
            if path not in out:
                out.append(path)
    return out


def _covered(path: str, sources: "list[str]") -> bool:
    """`path` is a file the views read: named exactly, or a `*.md` directly in a source
    directory."""
    return any(path == s or (s.endswith("/") and path.startswith(s) and path.endswith(".md")
                             and "/" not in path[len(s):]) for s in sources)


def _pop_and_sources(env: _Env) -> "tuple[str | None, list[str]]":
    """(the POP's text at the commit, else at its parent; the sources its markers name)."""
    text = env.new(POP_REL)
    if text is None:
        text = env.old(POP_REL)
    return text, pop_sources(text)


def _own_change(env: _Env) -> "list[str]":
    """The paths the commit itself changes against its first parent (a merge: its own change,
    the branch's included), rename-blind (`--no-renames`, as every diff here): a `git mv` of a
    record lists its source path, which a view reads, and not only its destination."""
    if env.commit:
        parents = _parents(env.repo, env.commit)
        if parents:
            out = _git(env.repo, "diff", "--name-only", "-z", "--no-renames", parents[0],
                       env.commit).stdout
        else:
            out = _git(env.repo, "diff-tree", "-r", "--no-commit-id", "--name-only", "-z",
                       "--no-renames", "--root", env.commit).stdout
        return _names(out)
    head = _rev(env.repo, "HEAD")
    out = _git(env.repo, "diff", "--cached", "--name-only", "-z", "--no-renames",
               *([head] if head else [])).stdout
    return _names(out)


def builtin_pop_in_commit(env: _Env) -> "list[str]":
    """R113: a merge, a release, a commit that changes the version line or a plan's
    `metadata.status` carries `workflow/plan-of-plans.md` (for a merge: the range changes it),
    and a merge or release changes every POP row its message names (L580 (3),
    `_pop_rows_unchanged`). Task 35.3 D4: "the POP" is the file or any record its views read
    (`pop_sources`), so a commit that carries only the record it changed carries the POP.
    A project with no plan-of-plans on either side keeps none, and is not checked (packaged
    checks compile into every project, L304 (5); without this every merge of a project that
    has no POP would be stopped)."""
    if env.new(POP_REL) is None and env.old(POP_REL) is None:
        return []
    why = []
    if env.on in ("merge", "release"):
        why.append(f"it is a {env.on}")
    elif PYPROJECT_REL in env.files and version_line_changed(env.old(PYPROJECT_REL),
                                                              env.new(PYPROJECT_REL)):
        why.append("it changes the version line of pyproject.toml")
    if env.on != "merge":
        for f in env.files:
            if _PLAN_RE.fullmatch(f):
                before, after = _plan_status(env.old(f)), _plan_status(env.new(f))
                if before != after:
                    why.append(f"{f} changes metadata.status ({before} -> {after})")
    # "In it": the files of the commit (a merge's: the branch's range), or the commit's own
    # change against its first parent: the lead often stages the POP row in the merge commit
    # itself (AC-9 replay: 58649a55 and others carried the POP only there).
    if not why:
        return []
    _text, sources = _pop_and_sources(env)

    def in_pop(paths: "list[str]") -> bool:
        return any(p == POP_REL or _covered(p, sources) for p in paths)
    if in_pop(env.files) or in_pop(_own_change(env)):
        return _pop_rows_unchanged(env)
    what = f"{POP_REL} (or a record its views read)" if sources else POP_REL
    return [f"{what} is not in this {env.on}, and " + "; ".join(why)
            + ": the plan-of-plans changes in the same commit (R113)"] + _pop_rows_unchanged(env)


# `POP row lc`, `POP rows wh, lc, 1`, `POP rows 6 and 29b`: the row ids a message names. A word
# of the list that is no row of the plan-of-plans (`POP rows 36 and the plans table`) is prose.
_POP_NAMED_RE = re.compile(
    r"\bPOP rows? ([0-9A-Za-z](?:[\w-]*[0-9A-Za-z])?"
    r"(?:(?:, and |, | and )[0-9A-Za-z](?:[\w-]*[0-9A-Za-z])?)*)")


def _without_view_regions(text: str) -> str:
    """`text` with every view region (a marker, its rendered rows, the end marker) taken out:
    a rendered row is the records', and the records are what a reader judges (35.3 A2 (7))."""
    keep, inside = [], False
    unfenced = {i for i, _ln in _unfenced_lines(text)}
    for i, ln in enumerate(text.splitlines()):
        if i in unfenced and _VIEW_MARKER_RE.match(ln):
            inside = True
        elif inside and i in unfenced and re.match(r"^<!--\s*gmd:view-end\s*-->\s*$", ln):
            inside = False
            continue
        if not inside:
            keep.append(ln)
    return "\n".join(keep)


def _pop_row_cells(text: "str | None") -> "dict[str, list[dict[str, str]]]":
    """{row id: its rows} of every plan-of-plans table whose header has a `#` column (the queue
    and the plans table; an id in both is one row for this check). A view's rendered region is
    no table here (35.3: its rows are read from the records, `_pop_row_records`)."""
    out: "dict[str, list[dict[str, str]]]" = {}
    for r in _table_rows(_without_view_regions(text or ""), "#"):
        out.setdefault(r.get("#", ""), []).append(r)
    return out


def _pop_row_records(env: _Env, rid: str, sources: "list[str]") -> "tuple[bool, bool]":
    """(known, changed) of row `rid`'s records: `<source dir><rid>.md`, or a source file whose
    stem is `rid` (D1: the anchor is the file name), read at the first parent and at the
    commit."""
    paths = [s + f"{rid}.md" if s.endswith("/") else s for s in sources
             if s.endswith("/") or posixpath.splitext(posixpath.basename(s))[0] == rid]
    known = changed = False
    for p in paths:
        old, new = env.old(p), env.new(p)
        if old is None and new is None:
            continue
        known = True
        changed = changed or old != new
    return known, changed


def _pop_rows_unchanged(env: _Env) -> "list[str]":
    """L580 (3): a merge or a release commit that names `POP row <id>` changes that row, not
    only the file. Rows are compared against the first parent (the trunk side of a merge: the
    branch's change and the merge commit's own both show there). Tonight's miss (2026-12-07):
    row 6 was named and left contradicting itself while another row of the file changed.
    Task 35.3 A2 (7): a row the POP's views read is its record, read at both sides; the
    rendered region is never read, so an unrendered view neither hides nor fakes a change."""
    if env.on not in ("merge", "release"):
        return []
    named: "list[str]" = []
    for m in _POP_NAMED_RE.finditer(env.message):
        for tok in re.split(r", and |, | and ", m.group(1)):
            if tok not in named:
                named.append(tok)
    if not named:
        return []
    old, new = _pop_row_cells(env.old(POP_REL)), _pop_row_cells(env.new(POP_REL))
    _text, sources = _pop_and_sources(env)
    out = []
    for rid in named:
        in_table = rid in old or rid in new
        table_changed = in_table and old.get(rid) != new.get(rid)
        rec_known, rec_changed = _pop_row_records(env, rid, sources)
        if (in_table or rec_known) and not (table_changed or rec_changed):
            out.append(f"the {env.on} names POP row {rid}, and that row of {POP_REL} (its "
                       f"table row or its record) does not change in it: update the row the "
                       f"message names in the same commit (L580)")
    return out


def builtin_registry_row(env: _Env) -> "list[str]":
    """R158: every `bug-NNN` the message names has a row in the registry at this commit. A
    project with no registry at this commit keeps none, and is not checked."""
    named = {int(n) for n in _BUG_RE.findall(env.message)}
    if not named:
        return []
    reg = env.new(REGISTRY_REL)
    if reg is None:
        return []
    missing = sorted(named - _registry_ids(reg))
    return [f"the message names bug-{n:03d}, and {REGISTRY_REL} at this commit has no row for "
            "it (add the row in the same commit, R158)" for n in missing]


def _fixed_sha(row: "dict[str, str]") -> "str | None":
    """The sha a `fixed` row names: its Status cell's (`fixed `<sha>``), else its Fix cell's."""
    for key in ("status", "fix"):
        m = _SHA_RE.search(row.get(key, ""))
        if m:
            return m.group(1)
    return None


def _is_fixed(status: str) -> bool:
    return re.match(r"[`*_ ]*fixed\b", status or "", re.I) is not None


def _branch_sides(parents: "list[str]", lands_on_trunk: bool) -> "list[str]":
    """bug-469: the parents of a merge that carry the branch's side, not master's. A merge
    that lands on the trunk (the lead's merge) takes master's side from its first parent, so
    every other parent is the branch's. Off the trunk there is no branch side (bsd-g11a B2):
    which parent holds rows master fixed depends on time (a RED/GREEN merge after one side
    merged a newer master, a clone of a clone merging dev master through FETCH_HEAD), and
    bug-630's rule still judges what such a merge writes itself, while each branch's own
    `fixed` commit was judged as a commit. A plain commit has no branch side."""
    return parents[1:] if lands_on_trunk and len(parents) >= 2 else []


def builtin_fixed_is_reachable(env: _Env) -> "list[str]":
    """R162: a registry row that newly reads `fixed` names a sha that is an ancestor of the
    commit being made (or judged), and that commit is on master (the fix is recorded once it is
    reachable from the trunk, never from a branch)."""
    new_rows = registry_rows(env.new(REGISTRY_REL))
    if env.commit:
        trunk = _rev(env.repo, TRUNK)
        trunk_ok = trunk is not None and _git(env.repo, "merge-base", "--is-ancestor",
                                              env.commit, trunk, ok=(0, 1)).returncode == 0
    else:
        trunk_ok = on_trunk(env.repo)
    # bug-630: a row the merge commit itself writes differs from that row in EVERY parent. Read
    # against the first parent alone, a merge of master into a branch took the rows master had
    # fixed as its own (d5215241: bug-605..623) and failed "not on master".
    parents = env.parents()
    parent_rows = [registry_rows(t) for t in env.olds(REGISTRY_REL)]

    def differs(bid: str, r: "dict[str, str]", old_rows: "dict[str, dict[str, str]]") -> bool:
        return (bid not in old_rows
                or (old_rows[bid].get("status"), _fixed_sha(old_rows[bid]))
                != (r.get("status"), _fixed_sha(r)))
    # bug-469: and the rows the branch's side wrote (changed since the merge base and carried
    # by a branch-side parent), whichever parent that is; bug-630's rule alone never judged the
    # lead's merge of a branch that wrote a fixed row. Master's side stays unjudged.
    sides = _branch_sides(parents, trunk_ok)
    side_rows: "list[dict[str, dict[str, str]]]" = []
    base_rows: "dict[str, dict[str, str]]" = {}
    if sides:
        mb = _git(env.repo, "merge-base", "--octopus", *parents, ok=(0, 1)).stdout.split()
        base_rows = registry_rows(_show(env.repo, f"{mb[0]}:{REGISTRY_REL}")) if mb else {}
        side_rows = [registry_rows(_show(env.repo, f"{p}:{REGISTRY_REL}")) for p in sides]
    newly = [(bid, r) for bid, r in sorted(new_rows.items())
             if _is_fixed(r.get("status", ""))
             and (all(differs(bid, r, old_rows) for old_rows in parent_rows)
                  or (differs(bid, r, base_rows)
                      and any(not differs(bid, r, rows) for rows in side_rows)))]
    if not newly:
        return []
    problems = []
    # every parent reaches into the commit being made (an octopus names several MERGE_HEADs)
    tips = [env.commit] if env.commit else parents
    for bid, r in newly:
        sha = _fixed_sha(r)
        if sha is None:
            problems.append(f"{bid} reads fixed and names no sha (Status `fixed `<sha>`` or the "
                            "Fix cell)")
            continue
        full = _rev(env.repo, sha)
        if full is None:
            problems.append(f"{bid} reads fixed with {sha}, which names no commit here")
            continue
        reach = any(_git(env.repo, "merge-base", "--is-ancestor", full, t, ok=(0, 1)).returncode
                    == 0 for t in tips)
        if not reach:
            problems.append(f"{bid} reads fixed with {sha}, which is not an ancestor of this "
                            "commit: record `fixed` once the fix is reachable (R162)")
    if not trunk_ok:
        problems.append(f"{', '.join(b for b, _ in newly)} newly read fixed in a commit that is "
                        f"not on {TRUNK}: a fix is recorded on the trunk (R162)")
    return problems


def builtin_open_findings(env: _Env) -> "list[str]":
    """L216, L217: at a release, each open BULLSHIT or GATE row of OPEN.md is named in the
    release message with `ruled L<n>` or `not shipped`. No OPEN.md: nothing open."""
    text = env.new(OPEN_REL)
    if text is None:
        return []
    lines = env.message.splitlines()
    problems = []
    for row in _table_rows(text, "level"):
        rid, level = row.get("id", ""), row.get("level", "")
        if not rid or not re.match(r"(BULLSHIT|GATE)\b", level):
            continue
        named = [ln for ln in lines if re.search(rf"(?<![\w-]){re.escape(rid)}(?![\w-])", ln)
                 and re.search(r"ruled L\d+|not shipped", ln, re.I)]
        if not named:
            problems.append(f"open {level.split()[0]} row {rid} ({OPEN_REL}) is not named in "
                            "the release message with `ruled L<n>` or `not shipped`")
    return problems


SUMMARIES_DIR = "workflow/implementation_summaries/"


def _range_summaries(env: _Env) -> "dict[str, set[int] | None]":
    """{path: None when the range adds it, else the line numbers it adds at the tip} of the
    files under `workflow/implementation_summaries/` the range adds or changes. bug-685,
    bug-700: a changed summary is the range's own only in the lines it adds; the rest is an
    old record (the 35.0 merge `98cc2bc7` rewrote one `rel:` line of old summaries and their
    resolved survivors, and any `kind:` they declare, read as the merge's)."""
    ends = env.ends()
    if not ends:
        return {}
    a, b = ends
    added = _names(_git(env.repo, "diff", "--name-only", "-z", "--no-renames",
                        "--diff-filter=A", f"{a}...{b}", "--", SUMMARIES_DIR).stdout)
    changed = _names(_git(env.repo, "diff", "--name-only", "-z", "--no-renames",
                          "--diff-filter=M", f"{a}...{b}", "--", SUMMARIES_DIR).stdout)
    lines = _added(env, *changed) if changed else {}
    out: "dict[str, set[int] | None]" = {p: None for p in added}
    out.update({p: lines.get(p, set()) for p in changed})
    return out


def _is_test_file(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def _added(env: _Env, *paths: str) -> "dict[str, set[int]]":
    """{path: added line numbers at the tip} of every `.py` file the range changes (or of
    `paths`, when given)."""
    ends = env.ends()
    if not ends:
        return {}
    a, b = ends
    out = _git(env.repo, "diff", "-U0", "--no-renames", "--no-color", f"{a}...{b}", "--",
               *(paths or ("*.py",))).stdout
    added: "dict[str, set[int]]" = {}
    path = None
    for ln in out.splitlines():
        if ln.startswith("+++ "):
            path = ln[6:] if ln.startswith("+++ b/") else None
            if path is not None:
                added.setdefault(path, set())
            continue
        m = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", ln)
        if m and path is not None:
            start, n = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            added[path].update(range(start, start + n))
    return added


def _tip(env: _Env, path: str) -> "str | None":
    ends = env.ends()
    return _show(env.repo, f"{ends[1]}:{path}") if ends else None


def _table_row_with_e_line(line: str, node: "re.Pattern") -> bool:
    """L314 (b): a notes table row naming the test by its full `<file>::<test>` node id (the
    `node` pattern requires the file; a `…::test` shorthand never matches it) beside another
    non-empty cell (RED notes: `| test_x.py::test_y | AC-1 | <E> |`). Which cell is its E line
    is `_table_error`'s: the cell under an E column, an `E …` cell, or `E …` after the name."""
    if not line.lstrip().startswith("|"):
        return False
    cells = [c.strip(" `") for c in _cells(line)]
    return any(node.search(c) for c in cells) and any(
        c and not node.search(c) and not re.fullmatch(r":?-{2,}:?", c) for c in cells)


_MD_HEADING_RE = re.compile(r"^#{1,6}[ \t]")


def _table_headers(lines: "list[str]") -> "list[str | None]":
    """The header row of the table each line is a row of (a table's first row; None for that
    row itself and for a line outside a table)."""
    out: "list[str | None]" = []
    header: "str | None" = None
    prev_row = False
    for ln in lines:
        row = ln.lstrip().startswith("|")
        if row and not prev_row:
            header = ln
            out.append(None)
        else:
            out.append(header if row else None)
        prev_row = row
    return out


def _lines_with_sections(texts: "list[str]") -> "list[tuple[str, str, str | None]]":
    """(line, its section, its table's header row) for every line of `texts`: the section is
    the text from the nearest markdown heading above the line (or the text's start) to the next
    heading, within the one text (fenced code is not a heading); the header is
    `_table_headers`'."""
    out: "list[tuple[str, str, str | None]]" = []
    for text in texts:
        lines = text.splitlines()
        headers = _table_headers(lines)
        starts, fence = [0], False
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("```"):
                fence = not fence
            elif not fence and i and _MD_HEADING_RE.match(ln):
                starts.append(i)
        starts.append(len(lines))
        for a, b in zip(starts, starts[1:]):
            sec = "\n".join(lines[a:b])
            out.extend((ln, sec, headers[i]) for i, ln in enumerate(lines[a:b], a))
    return out


# bsd-g11a B1 (L314 (3)): a header cell naming `E` or `error` marks the table's E column
# (`E at the RED sha (log)`, `E (lane …)`, `E line`). bug-454 (bsd-0902 B1) took the last other
# cell for the error; G11a's first rule (an `E ` cell or a cell naming a failure) read neither
# the project's E column nor a description cell right. The error is read by its column.
_E_HEADER_RE = re.compile(r"(?<![\w-])E(?![\w-])|(?i:\berrors?\b)")
# G11a A3 (L611, bsd-g11a #confirm-b1): a cell that starts the way pytest's E line does
# (`[module.]<Name>Error: …`, `KeyError: 'types'`): plan 24's RED notes put it under `exact at
# base` / `predicted`, a header naming no E
_EXC_START_RE = re.compile(
    r"(?:[A-Za-z_][\w.]*\.)?(?:[A-Z]\w*)?(?:Error|Exception|Exit|Interrupt|Warning|Failure"
    r"|Timeout)\b(?::|$)")
# `E <error>` in the text after a test's name; `E line(s)` is the phrase, not an error (S1)
_E_AFTER_RE = re.compile(r"(?:^|[\s(`:;,])E(?!\s+lines?\b)(?:\s+(.*)|\s*$)")


def _e_after(text: str) -> "str | None":
    """The error `E <error>` gives in `text` (what follows a test's name), None when none."""
    m = _E_AFTER_RE.search(text)
    return (m.group(1) or "").strip() if m else None


def _table_error(line: str, name: "re.Pattern", header: "str | None",
                 path_cell: "re.Pattern | None" = None) -> "str | None":
    """The error a table row that names a test (`name`: its node id or its short name) gives,
    read by column (bsd-g11a B1, L314 (3)): the cell under an E column (a header cell naming
    `E` or `error`; a leading `E ` is dropped), an `E …` cell, a backticked `` `E …` `` inside a
    cell, a cell that starts like pytest's E line (`KeyError: …`; A3, L611), or `E …` after the
    name in the name's own cell (a mutation row's `killed by <node> E <error>`, `` `test`: E
    `…` ``). The
    first that names an error is the row's; else the first given (a no-error text, which the
    caller refuses); else "" (an AC id or a description is no error: bug-454, 0902-r1-B1);
    None when the row names the test in no cell or has no other cell."""
    cells = [c.strip().strip("`") for c in _cells(line)]
    names = [i for i, c in enumerate(cells) if name.search(c)]
    if not names:
        return None
    others = [i for i, c in enumerate(cells) if c and i not in names
              and not (path_cell is not None and path_cell.fullmatch(c))
              and not re.fullmatch(r":?-{2,}:?", c)]
    given: "list[str]" = []
    for i, h in enumerate(_cells(header) if header else []):
        if i < len(cells) and i not in names and _E_HEADER_RE.search(h):
            m = re.match(r"E(?:\s+(.*)|$)", cells[i])
            given.append((m.group(1) or "").strip() if m else cells[i])
    for i in others:
        m = re.match(r"E(?:\s+(.*)|$)", cells[i])
        if m:
            given.append((m.group(1) or "").strip())
    for i in others:   # A3: a backticked `E <text>` in a cell (green-353's `killed, …: `E …``)
        m = re.search(r"`E\s+(\S[^`]*)", cells[i])
        if m:
            given.append(m.group(1).strip())
    for i in others:   # A3: a cell that starts as pytest's E line does (plan 24's `exact at base`)
        if _EXC_START_RE.match(cells[i]):
            given.append(cells[i])
    for i in names:
        e = _e_after(cells[i][name.search(cells[i]).end():])
        if e is not None:
            given.append(e)
    for e in given:
        if not _names_no_error(e):
            return e
    if given:
        return given[0]
    return "" if others else None


# bug-418 (rule 7, bsd-0900 B3): an E text that names no error. B3's transition guard was
# entered `E none` and never seen failing; the check took any text after `E` as an error.
# Judged by the E text's FIRST WORD (bsd-0900's confirm of B3, NO-GO at 957dcb2e): prose after
# it ("none: a transition guard ..., passes at the base by design", 89078c41) is no error.
# bsd-g11a S2: bare `pass` and emphasis (`*pass* at 825664a2`, 33.1's merge) name no error.
_NO_ERROR_RE = re.compile(
    r"(?i)[`'\"*_]*(?:none|n/?a|nothing|pass(?:e[sd])?|no error|[-\u2013\u2014]+)(?![\w/])")
# A renamed or strict-xfail test is named with its reason: `renamed from …`, `renamed: …`,
# `renamed it …`, `xfail(strict=True…`; bsd-g11a S1: a negated word (`not renamed`, `not an
# xfail`, `no xfail`) or a bare one is no reason. 33.1's merge (079865ea) named its test
# "renamed: restated by A6 (bug-669) …". C-S1: a non-strict xfail never has to fail, so
# `xfail(strict=False…` and `xfail(reason=…` exempt nothing.
_RENAMED_RE = re.compile(
    r"(?i)(?<![\w-])(?:renamed\b(?:\s*:\s*\S|\s+(?:from|it|to|by|as|into)\b)"
    r"|xfail\(\s*strict\s*=\s*True\b)")
_NEGATED_RE = re.compile(r"(?i)\b(?:not|no|never)(?:\s+an?)?\s*$")


def _renamed_with_reason(line: str) -> bool:
    """Does the line name a rename or a strict xfail with its reason, not negated?"""
    return any(not _NEGATED_RE.search(line[:m.start()]) for m in _RENAMED_RE.finditer(line))
# The exception: the same line names the mutant, a commit of the repo judged that it failed on,
# and that run's log present under workflow/review-output/ at the commit judged (not three
# tokens: "not a mutant run; deadbeef; see verify.log" passed the token match).
_MUTANT_RE = re.compile(r"(?i)\bmutant\b")
_HEX_RE = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")
_LOG_RE = re.compile(r"[\w./-]+\.log\b")
REVIEW_OUTPUT_DIR = "workflow/review-output/"


def _error_text(line: str, node: "re.Pattern", header: "str | None" = None) -> str:
    """The error a line naming the test by its node id gives: in a table row, by column
    (`_table_error`); in prose, the text after an `E` that follows the node. "" when it gives
    none (bsd-g11a S1: `E lines: see <node>` and `<node>: its E line is in #cases` name none)."""
    if line.lstrip().startswith("|"):
        return _table_error(line, node, header) or ""
    e = _e_after(line[node.search(line).end():])
    return e or ""


def _names_no_error(text: "str | None") -> bool:
    """Does an E text give no error? Empty, or its first word is a no-error word."""
    if text is None:
        return False
    return not text.strip() or _NO_ERROR_RE.match(text.strip()) is not None


def _names_mutant_and_log(env: _Env, line: str) -> bool:
    """The line names a mutant, a hex token that is a commit of `env.repo`, and a `.log` that
    exists under workflow/review-output/ at the commit judged (the index while it is made)."""
    if not _MUTANT_RE.search(line):
        return False
    if not any(_rev(env.repo, h) for h in _HEX_RE.findall(line)):
        return False
    for log in _LOG_RE.findall(line):
        rel = (log if log.startswith(REVIEW_OUTPUT_DIR)
               else REVIEW_OUTPUT_DIR + log.rsplit("/", 1)[-1])
        if env.new(rel) is not None:
            return True
    return False


# L413-L415: a bug fix or a change is the efficient path (one agent, the lead's brief names any
# test, no red run), so a summary or merge message that declares its kind as one of them needs no
# seen-failing E line; a feature (and a group, or anything undeclared) still does. The declaration
# is a line `kind: bug fix` / `kind: change` (a list dash and bold markers are allowed). Several
# declarations all have to be exempt kinds, so a `kind: feature` anywhere in the range keeps the
# check on.
_KIND_RE = re.compile(
    r"(?im)^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?kind(?:\*\*)?[ \t]*:(?:\*\*)?[ \t]*[`'\"]*"
    r"(bug[ -]fix[ -]group|bug[ -]fix|change|feature)(?![\w-])")
_EXEMPT_KINDS = {"bug fix", "change"}


def declared_kinds(texts: "list[str]") -> "set[str]":
    """The kinds the texts declare (`bug fix`, `change`, `feature`, `bug fix group`)."""
    return {re.sub(r"[ -]+", " ", m.group(1).lower())
            for t in texts for m in _KIND_RE.finditer(t)}


# bug-574 (0920-B3, L503): the merge notes of 24.6 recorded "M7 ... survived it" and the merge went
# ahead: a recorded survivor held nothing. A RECORDED surviving mutant, in the merge message or a
# summary or notes file the range adds or changes, is (bug-637, L560) a row of a mutation table (a
# table whose header has a `mutant` or `mutation` column) whose cells say `survived` / `survives`
# / `survivor` / `surviving`, or a line in the declared form: a mutant named by its id (`M7`,
# `M10table`, `mutant b4d40212`, `mutant S3`, ``mutant `flip` ``) beside one of those words. It
# stands only when the same line says `killed by <file>::<test>` with that test's `E <error>`,
# the test existing at the commit judged (bug-418's no-error words give no error). A negated
# claim (`no mutant survived`, `0 survivors`) is no survivor, and neither is prose ABOUT mutants
# that names none: perf-cc's report failed its own merge on its F8 sentence, "a surviving mutant
# that it records is reported twice" (bug-637).
# bug-702 (with bug-685's anchor id): a survive word joined to a name by `-` or `_` is part of
# the name (`changed-summary-added-survivor-row`, `{#fold2-survivors-body}`), never a record.
_SURVIVE_RE = re.compile(r"(?i)(?<![\w-])surviv(?:ed|es|ing|ors?)(?![\w-])")
_NO_SURVIVE_RE = re.compile(
    r"(?i)\b(?:no|none|zero|0)\s+(?:[\w-]+\s+){0,2}?surviv(?:ed|es|ing|ors?)\b")
_MUTANT_ID_RE = re.compile(
    r"(?<![\w.-])M\d+[a-z]*(?![\w])"
    r"|(?i:\bmutants?)\s+(?:`[^`\s][^`]*`|[\w.-]*\d[\w.-]*)")
_MUTATION_HEADER_RE = re.compile(r"(?i)\bmutants?\b|\bmutations?\b")
_KILLED_BY_RE = re.compile(
    r"(?i)\bkilled\s+by\b[^|]*?`?(?P<file>[\w./-]+\.py)::(?P<test>test\w*)(?![A-Za-z0-9_])")


def recorded_survivors(text: str, only: "set[int] | None" = None) -> "list[str]":
    """bug-637: the lines of `text` that RECORD a surviving mutant: a mutation table's row, or
    a line naming a mutant by its id, beside a (not negated) survive word that is not part of a
    name (`_SURVIVE_RE`: an anchor id or a test id, bug-685, bug-702).
    `only`: the line numbers (1-based) to report, read in the whole text so a row keeps its
    table's header (bug-685: a changed summary's added lines)."""
    out: "list[str]" = []
    header: "str | None" = None
    prev_row = False
    for no, ln in enumerate(text.splitlines(), 1):
        row = ln.lstrip().startswith("|")
        if row and not prev_row:
            header, prev_row = ln, True        # a table's first row is its header
            continue
        prev_row = row
        if not row:
            header = None
        elif all(re.fullmatch(r":?-{2,}:?", c) for c in _cells(ln) if c):
            continue                           # the separator row
        if only is not None and no not in only:
            continue
        rest = _NO_SURVIVE_RE.sub(" ", ln)
        if not _SURVIVE_RE.search(rest):
            continue
        in_mutation_table = row and header is not None and any(
            _MUTATION_HEADER_RE.search(c) for c in _cells(header))
        if in_mutation_table or _MUTANT_ID_RE.search(rest):
            out.append(ln)
    return out


def _kill_named(env: _Env, line: str) -> bool:
    """Does the line name the test that kills its survivor: `killed by <file>::<test>`, that test
    defined in a file of the commit judged, and an `E <error>` after it that names an error."""
    m = _KILLED_BY_RE.search(line)
    if not m:
        return False
    e = re.search(r"(?:^|[\s|`])E\s+([^|]*\S)", line[m.end():])
    if not e or _names_no_error(e.group(1).strip().strip("`")):
        return False
    for cand in (m.group("file"), "tests/" + m.group("file")):
        text = env.new(cand)
        if text is not None and re.search(
                rf"(?m)^\s*(?:async\s+)?def\s+{re.escape(m.group('test'))}\s*\(", text):
            return True
    return False


def surviving_mutant_problems(env: _Env,
                               texts: "list[tuple[str, set[int] | None]]") -> "list[str]":
    """bug-574: every line of `texts` that records a surviving mutant without naming its killer.
    `texts`: (text, the line numbers the range adds, None for the whole text; bug-685)."""
    problems = []
    for text, only in texts:
        for ln in recorded_survivors(text, only):
            if not _kill_named(env, ln):
                problems.append(
                    f"a surviving mutant is recorded without the test that kills it "
                    f"({ln.strip()[:100]!r}): add a test that fails on that mutant and name it "
                    "on the same line, `killed by <file>::<test> E <error>` (bug-574, L503)")
    return problems


def builtin_seen_failing(env: _Env) -> "list[str]":
    """R057, L229, L230: every test the range adds is named in the merge message or a summary
    the range adds or changes, as `<file>::<test>` with its E line on the same line
    (`E <error>`), or in a notes table row with the full node id and its E line in another cell
    (L314 (b)); a renamed or strict-xfail test with its reason (`renamed`, `xfail`).

    process-v2-texts (2026-11-30): a table row may name the test by its SHORT name when the row
    or its section (heading to heading, `_lines_with_sections`) names the test's file; 26.7's and
    H1.c3's merges listed tests that way under a heading naming the file and were stopped. A
    short name whose file is named only in another section is not named. bug-418's no-error
    rule holds for every form.

    L413-L415 (row 1l): a merge message or summary that declares `kind: bug fix` or `kind:
    change` is the efficient path, which has no red run, so it needs no E line; `kind: feature`
    (or no declaration) still does.

    bug-574 (0920-B3, L503): in every kind, a recorded surviving mutant fails unless its line
    names the test that kills it (`surviving_mutant_problems`).

    G11a (2026-12-08): a table row's error is read by its column (`_table_error`: the E
    column, an `E …` cell, or `E …` after the name), never an AC id or a description (bug-454,
    bsd-0902 B1, bsd-g11a B1); a prose line's E follows the node (S1); bare or emphasised
    `pass` is no error (S2); in a summary the range changes, a survivor and a kind count only
    from the lines it adds (bug-685, bug-700)."""
    summaries = _range_summaries(env)
    # bug-685, bug-700: the message and every file the range adds are read whole; a summary it
    # changes is its own only in the lines it adds (`ranged`: (text, those lines | None))
    ranged: "list[tuple[str, set[int] | None]]" = [
        (t, None) for t in env.source_texts(*(p for p, ln in summaries.items() if ln is None))]
    ranged += [(_tip(env, p) or "", ln) for p, ln in summaries.items() if ln is not None]
    texts = [t for t, _ln in ranged]
    survivors = surviving_mutant_problems(env, ranged)   # bug-574: no kind exempts a survivor
    kinds = declared_kinds([t if ln is None else "\n".join(
        x for i, x in enumerate(t.splitlines(), 1) if i in ln) for t, ln in ranged])
    if kinds and kinds <= _EXEMPT_KINDS:
        return survivors    # L413-L415: a declared bug fix or change is the no-red-run path
    entries = _lines_with_sections(texts)
    problems = list(survivors)
    for path, lines in sorted(_added(env).items()):
        if not _is_test_file(path):
            continue
        text = _tip(env, path) or ""
        src = text.splitlines()
        base = path.rsplit("/", 1)[-1]
        file_re = re.compile(rf"(?<![\w.-]){re.escape(base)}(?![\w])")
        path_cell = re.compile(rf"(?:[\w./-]*/)?{re.escape(base)}")
        for no in sorted(lines):
            if no - 1 >= len(src):
                continue
            m = re.match(r"\s*(?:async\s+)?def\s+(test\w*)\s*\(", src[no - 1])
            if not m:
                continue
            node = re.compile(rf"{re.escape(base)}::{re.escape(m.group(1))}(?![A-Za-z0-9_])")
            short = re.compile(rf"(?<![\w]){re.escape(m.group(1))}(?![A-Za-z0-9_])")
            # (line, the error it gives) of every line that names the test
            named: "list[tuple[str, str | None]]" = []
            for ln, sec, header in entries:
                if node.search(ln):
                    if (re.search(r"(?:^|\s)E\s+\S", ln) or _renamed_with_reason(ln)
                            or _table_row_with_e_line(ln, node)):
                        named.append((ln, _error_text(ln, node, header)))
                elif (ln.lstrip().startswith("|") and short.search(ln)
                      and (file_re.search(ln) or file_re.search(sec))):
                    err = _table_error(ln, short, header, path_cell)
                    if err is not None:
                        named.append((ln, err))
            # bug-418: an entry whose E text names no error is not seen failing, unless the
            # line names the mutant commit and its log (or the test is renamed / xfail).
            empty = [ln for ln, err in named
                     if _names_no_error(err)
                     and not _renamed_with_reason(ln)
                     and not _names_mutant_and_log(env, ln)]
            if not named:
                problems.append(f"{path}::{m.group(1)} is added in this merge and is not named "
                                "with its E line (`<file>::<test> E <error>`, or a table row "
                                "naming the test whose row or section names its file) in the "
                                "merge message or a summary it adds (R057)")
            elif len(empty) == len(named):
                problems.append(f"{path}::{m.group(1)} is named with an E line that names no "
                                f"error ({empty[0].strip()[:80]!r}): name the error it failed "
                                "on, or the mutant commit it failed on and that run's log "
                                "(R057, bug-418)")
    return problems


def builtin_template_versions(env: _Env) -> "list[str]":
    """bug-680 (L599: bug-635's class guard, at its second sighting): a commit or merge that
    changes a packaged template (`src/refmatrix/templates/<agents|commands|...>/*.md`), or the
    template's rows in `VERSIONS.json` against every parent (bsd-680 M1, M4: a commit dropping
    a row), leaves its version
    and body equal to its last row, judged by `template_versions.problems`, the function
    `scripts/template-versions.py` refuses with (one judge, never a copy): a bump with no row, a
    body edit with no bump, a lowered version. Each problem names the template, its version and
    the command that appends the row. Only those templates are judged, read at the commit judged
    (the index while it is being made, never the work tree; a merge: its range), so an untouched
    template never stops an unrelated commit and a removed one has nothing to judge. bug-635
    (`4e9c7247`) and bug-680's half (`2eb6b3b2`) each bumped a template with no row, and only
    the test saw it."""
    from refmatrix import instructions, template_versions as tv
    pre = TEMPLATES_REL + "/"
    rel = pre + instructions.VERSIONS_REL
    raw = env.new(rel)
    try:
        table = tv.parse(raw, f"{rel} at this commit") if raw is not None else {"files": {}}
    except ValueError as e:
        raise CheckError(str(e)) from e
    judged = {f[len(pre):] for f in env.files if f.startswith(pre) and f.endswith(".md")
              and f[len(pre):].split("/", 1)[0] in tv._TOP}
    # bsd-680 M4 (bug-630's rule): a template's rows changed only when they differ from EVERY
    # parent's; one parent's differing rows on a merge are the other side's, already judged
    olds = []
    for old_raw in env.olds(rel):
        try:
            olds.append(tv.parse(old_raw, rel)["files"] if old_raw is not None else {})
        except ValueError:
            olds.append({})             # a parent's unreadable table: every row reads changed
    new_rows = table["files"]
    judged |= {t for t in set(new_rows).union(*olds)
               if all(o.get(t) != new_rows.get(t) for o in olds)}
    files = {}
    for t in sorted(judged):
        text = env.new(pre + t)
        if text is not None:            # a template the commit removes has nothing to judge
            files[t] = text
    if not files:
        return []
    bad, _rows = tv.problems(files, table, appending=False)
    return [f"{pre}{b} (bug-635, L599)" for b in bad]


# Process v2 (`process-v2#changes` item 1, 2026-11-30) retired handoff-ac (bug-410),
# never-red (R058) and self-audit-section (R144): their units and builtins are gone. The first
# five are the plan's #bookkeeping list; the sixth, template-versions, is bug-635's class guard
# (bug-680, L599).
BUILTINS = {
    "pop-in-commit": builtin_pop_in_commit,
    "registry-row": builtin_registry_row,
    "fixed-is-reachable": builtin_fixed_is_reachable,
    "open-findings": builtin_open_findings,
    "seen-failing": builtin_seen_failing,
    "template-versions": builtin_template_versions,
}


def run_builtin(name: str, cwd: "Path | str") -> "list[str]":
    """The problems builtin `name` finds in the state the RMX_CHECK_* variables describe (an
    empty list passes). Raises CheckError when the state cannot be read."""
    fn = BUILTINS.get(name)
    if fn is None:
        raise CheckError(f"no builtin check {name!r}; one of {', '.join(sorted(BUILTINS))}")
    return fn(_Env.from_environ(cwd))
