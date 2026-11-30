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

import ast
import json
import os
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
OPEN_REL = "workflow/bullshit/OPEN.md"
PYPROJECT_REL = "pyproject.toml"
TRUNK = "master"
# workflow/SELF_AUDIT.md #form, the ten lines a summary carries (L304, RED's trap 6).
SELF_AUDIT_LABELS = ("real", "wiring", "census", "bound", "busy", "guard", "loud", "handoff",
                     "measure", "power")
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


def hook_context(repo: Path, on: str, message: "str | None") -> Context:
    """The context of the commit being made (the commit-msg hook, or `rmx rules check` by
    hand). `on` is `auto` (read it from the repository, D3) or an event. A merge's files and
    range are MERGE_HEAD's branch; a commit's files are the staged ones (the index git points
    the hook at, `commit -a` included)."""
    event = detect_event(repo) if on == "auto" else on
    if event not in EVENTS:
        raise CheckError(f"unknown event {on!r}; one of {', '.join(EVENTS)} or auto")
    head = _rev(repo, "HEAD")
    mh_path = _git(repo, "rev-parse", "--git-path", "MERGE_HEAD").stdout.strip()
    mh_file = Path(mh_path) if os.path.isabs(mh_path) else repo / mh_path
    tips: "list[str]" = []
    if mh_file.is_file():
        tips = [t for t in (_rev(repo, s) for s in mh_file.read_text().split()) if t]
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
    """One check's verdict: `outcome` is `pass`, `fail` or `could not run`; `why` says what
    happened (an exit code, a timeout, a start failure); `stderr` is the command's last lines."""
    id: str
    sha: "str | None"
    on: str
    text: str
    outcome: str
    why: str = ""
    stderr: str = ""
    seconds: float = 0.0


@dataclass
class Report:
    event: str
    results: "list[Result]" = field(default_factory=list)
    # What to do after a failure, said once at the end (`next_step`): it depends on the trigger.
    next: "str | None" = None

    @property
    def failed(self) -> "list[Result]":
        return [r for r in self.results if r.outcome not in ("pass", SKIPPED)]

    @property
    def skipped(self) -> "list[Result]":
        return [r for r in self.results if r.outcome == SKIPPED]

    def as_dict(self) -> dict:
        return {"event": self.event, "ran": len(self.results), "next": self.next,
                "passed": [r.id for r in self.results if r.outcome == "pass"],
                "skipped": [{"id": r.id, "on": r.on, "why": r.why} for r in self.skipped],
                "failed": [{"id": r.id, "on": r.on, "outcome": r.outcome, "why": r.why,
                            "text": r.text, "stderr": r.stderr,
                            "seconds": round(r.seconds, 3)} for r in self.failed]}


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


def run_checks(entries: "list[dict]", ctx: Context, *,
               deadline: "float | None" = None) -> Report:
    """Run every entry of `ctx.event`'s units (`RUNS`) side by side from `ctx.repo`, each
    bounded by `check_timeout_s()` and by `deadline` (a `time.monotonic()` value: the
    PostToolUse leg's budget) when that comes first. A command killed at either bound, or one
    that could not start, is `could not run`."""
    wanted = [e for e in entries if e.get("on") in RUNS[ctx.event]]
    rep = Report(event=ctx.event)
    if not wanted:
        return rep
    rep.next = next_step(ctx)
    limit = check_timeout_s()
    env = dict(os.environ, **ctx.env())
    t0 = time.monotonic()
    end = t0 + limit
    by_budget = deadline is not None and deadline < end
    if by_budget:
        end = deadline
    running = []
    with tempfile.TemporaryDirectory(prefix="rmx-checks-") as tmp:
        for i, e in enumerate(wanted):
            err = Path(tmp) / f"{i}.err"
            res = Result(id=e["id"], sha=e.get("sha"), on=e["on"], text=str(e.get("text") or ""),
                         outcome="pass")
            why = _exception(e, ctx, env, max(end - time.monotonic(), 0.1))
            if why is not None:
                res.outcome, res.why = SKIPPED, why
                rep.results.append(res)
                continue
            try:
                with err.open("wb") as ef:
                    # stdout joins stderr: a check that says why on stdout (bsd-tally.py)
                    # still shows its last lines.
                    p = subprocess.Popen(["/bin/sh", "-c", e["run"]], cwd=str(ctx.repo), env=env,
                                         stdin=subprocess.DEVNULL, stdout=ef,
                                         stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as ex:
                res.outcome, res.why = "could not run", f"the shell could not start: {ex}"
                rep.results.append(res)
                continue
            running.append((res, p, err))
            rep.results.append(res)
        for res, p, err in running:
            left = end - time.monotonic()
            try:
                rc = p.wait(timeout=max(left, 0.0))
            except subprocess.TimeoutExpired:
                _kill(p)
                res.outcome = "could not run"
                res.why = (f"stopped by the dispatcher's time budget after "
                           f"{time.monotonic() - t0:.1f}s" if by_budget else
                           f"timed out after {limit:g}s ({CHECK_TIMEOUT_ENV})")
                res.seconds = time.monotonic() - t0
                res.stderr = _tail(err)
                continue
            res.seconds = time.monotonic() - t0
            res.stderr = _tail(err)
            if rc == 0:
                continue
            if rc in _CANNOT_START:
                res.outcome = "could not run"
                # i1e-c-M1 (L327): the command's own last stderr line names the cause (gmd-lint:
                # "no dev interpreter …"); sh's generic class is the fallback.
                cause = (res.stderr.splitlines()[-1].strip() if res.stderr else "") or (
                    "not found" if rc == 127 else "not executable")
                res.why = f"its command could not start (exit {rc}: {cause})"
            else:
                res.outcome = "fail"
                res.why = f"exit {rc}"
    return rep


def format_report(rep: Report, *, where: str = "") -> "list[str]":
    """The text a terminal (the hook) or an agent (the PostToolUse leg) reads: one line per
    failed check naming its id with `fail` or `could not run`, its text, and its stderr's last
    lines; a one-line pass summary when nothing failed."""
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
        out.append(f"rmx rules check: {r.id} {r.outcome} ({r.on} check, {rep.event}{where}): "
                   f"{r.why}")
        out += [f"  {ln}" for ln in r.text.splitlines()]
        if r.stderr:
            out += [f"  | {ln}" for ln in r.stderr.splitlines()]
    out.append(f"rmx rules check: {len(rep.failed)} of {len(rep.results)} check(s) for "
               f"{rep.event}{where} did not pass{n_skip}")
    if rep.next:
        out.append(f"rmx rules check: {rep.next}")
    return out


# i1e-r1-B1 (L323 (1)): the next step depends on the trigger. The units' own Fix lines say only
# what to change; this line says how to land it. Amending after trigger one rewrote the PREVIOUS
# commit (a stopped release folded its bump into the last merge), so the text never says
# "amend" where the commit was not made.
NEXT_NOT_MADE = ("the commit was not made: fix, stage the fix, and run `git commit` again "
                 "(HEAD is still the previous commit)")
NEXT_MERGE_HELD = ("the merge commit was not made and MERGE_HEAD is kept: fix, stage the fix, "
                   "then run `git commit` to conclude the merge")
NEXT_MADE = "commit {short} is made: fix it and amend before the lead merges"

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


def next_step(ctx: Context) -> str:
    """The closing instruction for `ctx`'s trigger: a commit being made (trigger one, the
    commit-msg hook: not made, MERGE_HEAD kept for a merge) or one already made (trigger two,
    the PostToolUse leg on HEAD: amend)."""
    if ctx.commit:
        return NEXT_MADE.format(short=ctx.commit[:7])
    if ctx.event == "merge" and _rev(ctx.repo, "MERGE_HEAD") is not None:
        return NEXT_MERGE_HELD
    return NEXT_NOT_MADE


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
                 cause=r.outcome) for r in rep.failed]
    rows.append(dict(base, unit=None, unit_sha=None, outcome="check_run",
                     cause=f"{len(rep.results)} ran, {len(rep.failed)} did not pass"))
    return rows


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

    def ends(self) -> "tuple[str, str] | None":
        """(base, tip) of the range, or None when there is none (a commit being made)."""
        if ".." not in self.range:
            return None
        a, b = self.range.split("..", 1)
        return a, b

    def sources(self) -> str:
        """The merge message and every `.md` file the range adds, at the branch's tip: where
        a summary's lines may stand."""
        texts = [self.message]
        ends = self.ends()
        if ends:
            a, b = ends
            out = _git(self.repo, "diff", "--name-only", "-z", "--no-renames",
                       "--diff-filter=A", f"{a}...{b}").stdout
            for p in _names(out):
                if p.endswith(".md"):
                    texts.append(_show(self.repo, f"{b}:{p}") or "")
        return "\n".join(texts)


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
    counts whatever stands between them (registry-row, never-red). A reader of a row's CELLS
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


def builtin_pop_in_commit(env: _Env) -> "list[str]":
    """R113: a merge, a release, a commit that changes the version line or a plan's
    `metadata.status` carries `workflow/plan-of-plans.md` (for a merge: the range changes it).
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
    if not why or POP_REL in env.files or env.old(POP_REL) != env.new(POP_REL):
        return []
    return [f"{POP_REL} is not in this {env.on}, and " + "; ".join(why)
            + ": the plan-of-plans changes in the same commit (R113)"]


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


def builtin_fixed_is_reachable(env: _Env) -> "list[str]":
    """R162: a registry row that newly reads `fixed` names a sha that is an ancestor of the
    commit being made (or judged), and that commit is on master (the fix is recorded once it is
    reachable from the trunk, never from a branch)."""
    new_rows = registry_rows(env.new(REGISTRY_REL))
    old_rows = registry_rows(env.old(REGISTRY_REL))
    newly = [(bid, r) for bid, r in sorted(new_rows.items())
             if _is_fixed(r.get("status", ""))
             and (bid not in old_rows
                  or (old_rows[bid].get("status"), _fixed_sha(old_rows[bid]))
                  != (r.get("status"), _fixed_sha(r)))]
    if not newly:
        return []
    problems = []
    if env.commit:
        tips = [env.commit]
    else:
        tips = [t for t in (_rev(env.repo, "HEAD"), _rev(env.repo, "MERGE_HEAD")) if t]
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
    if env.commit:
        trunk = _rev(env.repo, TRUNK)
        trunk_ok = trunk is not None and _git(env.repo, "merge-base", "--is-ancestor",
                                              env.commit, trunk, ok=(0, 1)).returncode == 0
    else:
        trunk_ok = on_trunk(env.repo)
    if not trunk_ok:
        problems.append(f"{', '.join(b for b, _ in newly)} newly read fixed in a commit that is "
                        f"not on {TRUNK}: a fix is recorded on the trunk (R162)")
    return problems


# ---- bug-410: a hand-off names the receiving AC ----------------------------------------------
#
# PATTERN handoff-without-sibling-ac, 6th sighting (bsd-h1c3-early B1, 2026-11-30): registry rows
# said "open: H1.c3's area" and H1.c3's spec named none of them, so the work had an owner on
# paper and no test anywhere. The receiving AC is now a wikilink in the row, and its section
# must name the row.
HANDOFF_LINK_RE = re.compile(r"\[\[([^\]#|\s]+)#([^\]|\s]+)\]\]")
# Prose that hands a registry row's work to someone else. A row the commit adds or changes
# that reads like this and carries no link fails; one that does not hand off may drop the word.
# Tightened on the replay (2026-11-30, `instruction-check-replay.md` #handoff): a bare `owner`
# ("has no owner yet") and the past `folded into` ("notes folded into a pointer") describe, they
# do not hand off.
HANDOFF_PHRASE_RE = re.compile(
    r"(?i)\bowner\s*[:=]|\bowner\s+(?:task|is)\b|\bfolds?\s+into\b"
    r"|\bhand(?:ed|s)?(?:[- ]off)?\s+(?:to|over)\b|\bhanded[- ]off\b|'s\s+area\b")
# A registry Status that closes the row: such a row hands nothing off.
_CLOSED_STATUS_RE = re.compile(
    r"[`*_ ]*(fixed|closed|superseded|wontfix|won't fix|resolved|remedied|ruled|withdrawn"
    r"|duplicate)\b", re.I)
OPEN_OWNER_KEY = "owner / next"
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]")


def _anchored_text(text: str, anchor: str) -> "str | None":
    """The text `{#anchor}` labels in a GMD doc: under a heading, the section up to the next
    heading of the same or a higher level; on a paragraph or list item, its block (the
    contiguous non-blank lines); alone on its line, the block above it. None when no line
    carries it (fenced code is skipped)."""
    tag = "{#" + anchor + "}"
    lines = text.splitlines()
    fence = False
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence or tag not in ln:
            continue
        m = _HEADING_RE.match(ln)
        if m:
            out = []
            for nxt in lines[i + 1:]:
                m2 = _HEADING_RE.match(nxt)
                if m2 and len(m2.group(1)) <= len(m.group(1)):
                    break
                out.append(nxt)
            return "\n".join(out)
        lo = i - 1 if ln.strip() == tag else i
        while lo > 0 and lines[lo - 1].strip():
            lo -= 1
        hi = i
        while hi + 1 < len(lines) and lines[hi + 1].strip():
            hi += 1
        return "\n".join(lines[lo:hi + 1])
    return None


def _doc_paths(env: _Env, doc: str) -> "list[str]":
    """The `.md` files of the commit judged (the index while it is being made) whose GMD
    frontmatter `id:` is `doc`, else whose file stem is `doc`."""
    where = [env.commit] if env.commit else ["--cached"]
    r = _git(env.repo, "grep", "-l", "-F", "-e", f"id: {doc}", *where, "--", "*.md",
             ok=(0, 1))
    pre = f"{env.commit}:" if env.commit else ""
    hits = []
    for p in r.stdout.splitlines():
        p = p[len(pre):] if pre and p.startswith(pre) else p
        head = (_show(env.repo, f"{env.commit}:{p}" if env.commit else f":{p}") or "")
        if not head.startswith("---\n"):
            continue
        fm = head[4:].partition("\n---")[0]
        if re.search(rf"(?m)^id:[ \t]*['\"]?{re.escape(doc)}['\"]?[ \t]*$", fm):
            hits.append(p)
    if hits:
        return hits
    ls = (_git(env.repo, "ls-tree", "-r", "--name-only", env.commit) if env.commit
          else _git(env.repo, "ls-files"))
    return [p for p in ls.stdout.splitlines() if p.rsplit("/", 1)[-1] == f"{doc}.md"]


def _changed_rows(new: "dict[str, dict]", old: "dict[str, dict]") -> "list[tuple[str, dict]]":
    return [(rid, r) for rid, r in sorted(new.items()) if old.get(rid) != r]


def builtin_handoff_ac(env: _Env) -> "list[str]":
    """bug-410: every open row the commit adds or changes that hands work to another task
    names the receiving acceptance criterion as `[[<spec-id>#<ac-anchor>]]`, and the section
    that anchor labels names the row's id.

    A row hands off when it is a registry row whose Status is open and whose Status or Fix
    cell says so (`HANDOFF_PHRASE_RE`: owner, fold into, handed to, …'s area), or an OPEN.md row
    whose level reads `handed off`. Its link stands in the registry's Status cell or OPEN.md's
    `owner / next` cell; every link there is judged, a hand-off or not. Rows the commit leaves
    alone are not judged, so an old row is held to the rule when it is next touched. A project
    with neither file keeps no hand-offs, and is not checked."""
    reg, opn = env.new(REGISTRY_REL), env.new(OPEN_REL)
    if reg is None and opn is None:
        return []
    judged: "list[tuple[str, str, str, bool]]" = []   # (id, cell name, cell, hands off)
    for rid, r in _changed_rows(registry_rows(reg), registry_rows(env.old(REGISTRY_REL))):
        status = r.get("status", "")
        if _CLOSED_STATUS_RE.match(status):
            continue
        hands = HANDOFF_PHRASE_RE.search(f"{status} {r.get('fix', '')}") is not None
        judged.append((rid, f"{REGISTRY_REL} Status", status, hands))

    def _open_rows(text):
        return {r.get("id", ""): r for r in _table_rows(text or "", "level") if r.get("id")}

    for rid, r in _changed_rows(_open_rows(opn), _open_rows(env.old(OPEN_REL))):
        hands = re.search(r"(?i)\bhanded[- ]off\b", r.get("level", "")) is not None
        judged.append((rid, f"{OPEN_REL} `{OPEN_OWNER_KEY}`", r.get(OPEN_OWNER_KEY, ""), hands))
    problems = []
    for rid, where, cell, hands in judged:
        links = HANDOFF_LINK_RE.findall(cell)
        if hands and not links:
            problems.append(f"{rid} hands its work off, and its {where} cell names no "
                            "`[[<spec-id>#<ac-anchor>]]`: add the AC to the receiving spec "
                            "(naming " + rid + ") and link it, or do not hand the row off "
                            "(bug-410)")
        for doc, anchor in links:
            paths = _doc_paths(env, doc)
            if len(paths) != 1:
                problems.append(f"{rid}: [[{doc}#{anchor}]] names "
                                + ("no doc" if not paths else f"{len(paths)} docs "
                                   f"({', '.join(paths)})") + " in this commit (bug-410)")
                continue
            spec = env.new(paths[0]) or ""
            body = _anchored_text(spec, anchor)
            if body is None:
                problems.append(f"{rid}: {paths[0]} has no `{{#{anchor}}}` (bug-410)")
            elif not re.search(rf"(?<![\w-]){re.escape(rid)}(?![\w-])", body):
                problems.append(f"{rid}: the section `{{#{anchor}}}` of {paths[0]} does not name "
                                f"{rid}: write the receiving AC there (bug-410)")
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


def _holds_self_audit(text: str) -> bool:
    return all(re.search(rf"(?m)^[ \t]*[-*]?[ \t]*{n}[ \t]+{label}:", text)
               for n, label in enumerate(SELF_AUDIT_LABELS, start=1))


SUMMARIES_DIR = "workflow/implementation_summaries/"


def _range_summaries(env: _Env) -> "list[str]":
    """The files under `workflow/implementation_summaries/` the range adds or changes."""
    ends = env.ends()
    if not ends:
        return []
    a, b = ends
    out = _git(env.repo, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=AM",
               f"{a}...{b}", "--", SUMMARIES_DIR).stdout
    return _names(out)


def builtin_self_audit_section(env: _Env) -> "list[str]":
    """R144: a build merge (its range adds or changes a file under
    `workflow/implementation_summaries/`, L314 (a)) carries the self-audit lines of
    `workflow/SELF_AUDIT.md` #form (`1 real:` … `10 power:`) in its message, in a summary it
    adds or changes, or in another `.md` file it adds. A merge with no summary (specs, ledgers,
    fixes) is not a build merge and is not checked: as first specified the check stopped 83 of
    the 85 merges since 2026-11-15 (AC-9 replay)."""
    summaries = _range_summaries(env)
    if not summaries:
        return []
    b = env.ends()[1]
    texts = [env.sources()] + [_show(env.repo, f"{b}:{p}") or "" for p in summaries]
    if _holds_self_audit("\n".join(texts)):
        return []
    return ["neither the merge message nor a file the range adds holds the self-audit lines "
            f"({', '.join(f'{n} {lb}:' for n, lb in enumerate(SELF_AUDIT_LABELS, 1))}; "
            "workflow/SELF_AUDIT.md #form)"]


def _is_test_file(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def _added(env: _Env) -> "dict[str, set[int]]":
    """{path: added line numbers at the tip} of every `.py` file the range changes."""
    ends = env.ends()
    if not ends:
        return {}
    a, b = ends
    out = _git(env.repo, "diff", "-U0", "--no-renames", "--no-color", f"{a}...{b}", "--",
               "*.py").stdout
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
    `node` pattern requires the file; a `…::test` shorthand never matches it) with its E line in
    another non-empty cell of the same row (RED notes: `| test_x.py::test_y | AC-1 | <E> |`)."""
    if not line.lstrip().startswith("|"):
        return False
    cells = [c.strip(" `") for c in _cells(line)]
    return any(node.search(c) for c in cells) and any(
        c and not node.search(c) and not re.fullmatch(r":?-{2,}:?", c) for c in cells)


# bug-418 (rule 7, bsd-0900 B3): an E text that names no error. B3's transition guard was
# entered `E none` and never seen failing; the check took any text after `E` as an error.
# Judged by the E text's FIRST WORD (bsd-0900's confirm of B3, NO-GO at 957dcb2e): prose after
# it ("none: a transition guard ..., passes at the base by design", 89078c41) is no error.
_NO_ERROR_RE = re.compile(
    r"(?i)[`'\"]*(?:none|n/?a|nothing|passe[sd]|no error|[-\u2013\u2014]+)(?![\w/])")
# The exception: the same line names the mutant, a commit of the repo judged that it failed on,
# and that run's log present under workflow/review-output/ at the commit judged (not three
# tokens: "not a mutant run; deadbeef; see verify.log" passed the token match).
_MUTANT_RE = re.compile(r"(?i)\bmutant\b")
_HEX_RE = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")
_LOG_RE = re.compile(r"[\w./-]+\.log\b")
REVIEW_OUTPUT_DIR = "workflow/review-output/"


def _error_text(line: str, node: "re.Pattern") -> "str | None":
    """The error a naming line gives: the text after its `E` (to the end of the line), or in a
    table row the `E …` cell, else the last other non-empty cell; None when it gives none."""
    if line.lstrip().startswith("|"):
        cells = [c.strip().strip("`") for c in _cells(line)]
        others = [c for c in cells if c and not node.search(c)
                  and not re.fullmatch(r":?-{2,}:?", c)]
        for c in others:
            m = re.match(r"E(?:\s+(.*)|$)", c)
            if m:
                return (m.group(1) or "").strip()
        return others[-1] if others else None
    m = re.search(r"(?:^|\s)E(?:\s+(.*)|\s*$)", line[node.search(line).end():])
    return (m.group(1) or "").strip() if m else None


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


def builtin_seen_failing(env: _Env) -> "list[str]":
    """R057, L229, L230: every test the range adds is named in the merge message or a summary
    the range adds or changes, as `<file>::<test>` with its E line on the same line
    (`E <error>`), or in a notes table row with the full node id and its E line in another cell
    (L314 (b)); a renamed or strict-xfail test with its reason (`renamed`, `xfail`)."""
    extra = []
    ends = env.ends()
    if ends:
        extra = [_show(env.repo, f"{ends[1]}:{p}") or "" for p in _range_summaries(env)]
    sources = "\n".join([env.sources(), *extra]).splitlines()
    problems = []
    for path, lines in sorted(_added(env).items()):
        if not _is_test_file(path):
            continue
        text = _tip(env, path) or ""
        src = text.splitlines()
        base = path.rsplit("/", 1)[-1]
        for no in sorted(lines):
            if no - 1 >= len(src):
                continue
            m = re.match(r"\s*(?:async\s+)?def\s+(test\w*)\s*\(", src[no - 1])
            if not m:
                continue
            node = re.compile(rf"{re.escape(base)}::{re.escape(m.group(1))}(?![A-Za-z0-9_])")
            named = [ln for ln in sources if node.search(ln)
                     and (re.search(r"(?:^|\s)E\s+\S|\b(?:renamed|xfail)\b", ln)
                          or _table_row_with_e_line(ln, node))]
            # bug-418: an entry whose E text names no error is not seen failing, unless the
            # line names the mutant commit and its log (or the test is renamed / xfail).
            empty = [ln for ln in named
                     if _names_no_error(_error_text(ln, node))
                     and not re.search(r"\b(?:renamed|xfail)\b", ln)
                     and not _names_mutant_and_log(env, ln)]
            if not named:
                problems.append(f"{path}::{m.group(1)} is added in this merge and is not named "
                                "with its E line (`<file>::<test> E <error>`) in the merge "
                                "message or a summary it adds (R057)")
            elif len(empty) == len(named):
                problems.append(f"{path}::{m.group(1)} is named with an E line that names no "
                                f"error ({empty[0].strip()[:80]!r}): name the error it failed "
                                "on, or the mutant commit it failed on and that run's log "
                                "(R057, bug-418)")
    return problems


def _xfail_nodes(tree: ast.AST) -> "list[ast.AST]":
    """Every `….mark.xfail` reference: a call (`@pytest.mark.xfail(...)`, `marks=…xfail(…)`)
    or a bare attribute (`@pytest.mark.xfail`)."""
    calls, bare = [], []
    called = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr == "xfail" and isinstance(n.func.value, ast.Attribute) \
                and n.func.value.attr == "mark":
            calls.append(n)
            called.add(id(n.func))
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr == "xfail" and id(n) not in called \
                and isinstance(n.value, ast.Attribute) and n.value.attr == "mark":
            bare.append(n)
    return calls + bare


def builtin_never_red(env: _Env) -> "list[str]":
    """R058: every `xfail` the range adds carries `strict=True` and a `reason` naming a
    `bug-NNN` that has a registry row at this commit."""
    ids = _registry_ids(env.new(REGISTRY_REL))
    problems = []
    for path, lines in sorted(_added(env).items()):
        # Only files pytest collects as tests: a fixture module that holds xfails as data
        # (tests/fixtures/suite_health/case_outcomes.py, AC-9 replay of bfc34358) is not red.
        if not lines or not (_is_test_file(path) or path.endswith("/conftest.py")):
            continue
        text = _tip(env, path)
        if text is None or "xfail" not in text:
            continue
        try:
            tree = ast.parse(text, filename=path)
        except SyntaxError as e:
            problems.append(f"{path} does not parse ({e.msg}, line {e.lineno}), so its xfail "
                            "marks cannot be read")
            continue
        for n in _xfail_nodes(tree):
            span = set(range(n.lineno, (getattr(n, "end_lineno", None) or n.lineno) + 1))
            if not span & lines:
                continue
            kw = {k.arg: k.value for k in getattr(n, "keywords", []) if k.arg}
            strict = isinstance(kw.get("strict"), ast.Constant) and kw["strict"].value is True
            reason = kw.get("reason")
            rtext = reason.value if isinstance(reason, ast.Constant) and \
                isinstance(reason.value, str) else ""
            bugs = {int(b) for b in _BUG_RE.findall(rtext)}
            if not strict or not (bugs & ids):
                lacks = [w for w, bad in (("strict=True", not strict),
                                          ("a reason naming a registry row",
                                           not (bugs & ids))) if bad]
                problems.append(f"{path}:{n.lineno}: an xfail added here lacks "
                                f"{' and '.join(lacks)} (R058: never red)")
    return problems


BUILTINS = {
    "pop-in-commit": builtin_pop_in_commit,
    "registry-row": builtin_registry_row,
    "handoff-ac": builtin_handoff_ac,
    "fixed-is-reachable": builtin_fixed_is_reachable,
    "open-findings": builtin_open_findings,
    "self-audit-section": builtin_self_audit_section,
    "seen-failing": builtin_seen_failing,
    "never-red": builtin_never_red,
}


def run_builtin(name: str, cwd: "Path | str") -> "list[str]":
    """The problems builtin `name` finds in the state the RMX_CHECK_* variables describe (an
    empty list passes). Raises CheckError when the state cannot be read."""
    fn = BUILTINS.get(name)
    if fn is None:
        raise CheckError(f"no builtin check {name!r}; one of {', '.join(sorted(BUILTINS))}")
    return fn(_Env.from_environ(cwd))
