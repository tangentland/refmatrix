"""
Hook installer. Two surfaces:

- git hooks (post-commit, post-merge, post-checkout, post-rewrite) that fire
  `rmx sync --since <ref>` after history-changing operations.
- Claude Code hook config: a JSON block adding PostToolUse enqueue and Stop
  flush. Written to `.claude/settings.json` for project scope, or
  printed for the user to merge into `~/.claude/settings.json`.

Default mode is dry-run. Pass `apply=True` to actually write. Refuses to
overwrite an existing file unless `force=True`.

The git hook scripts are intentionally minimal: they just `cd` to the project
root and shell out to `rmx`. They background the call so commits stay snappy.

They quiet the sync's STDOUT only. Its stderr stays on the committing
terminal, and a non-zero exit adds one `refmatrix: <hook> rmx sync FAILED
(exit N)` line (task 26.2 r1, user requirement 2026-11-10: "if the sync stops
in an error, it needs to fail loudly on the commandline or console, not just
logs"). Until then every line ended `>/dev/null 2>&1 || true`, so a sync that
refused -- the fail-closed anchor guard, a daemon error reply -- vanished. The
job is still backgrounded and disowned, so the commit never waits on it and
never fails because of it; the error may print after the prompt returns.

Loud is for REAL failures only (bug-212, 2026-11-11). Two things the hooks used
to treat as work are not: a checkout with no store of its own (a worktree or a
clone of a fleet repo that tracks `.refmatrix/CLAUDE.md`) has nothing to sync,
and an initial checkout (`git clone`, `git worktree add`: post-checkout's `$1`
is the null sha) is not a branch switch. Both exit 0 silently; see
`_store_gate` and the post-checkout body. Nor is a checkout whose catalog git
TRACKS and no daemon serves (bug-212 r1, 2026-11-11): a sync there would write
the committed binary, so the gate passes only a daemon socket or an untracked
catalog. And a root commit has no `HEAD~1`; post-commit diffs it against the
empty tree instead of reporting git's refusal as a failed sync.
"""
from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import NamedTuple

from refmatrix.store import WRITER_CATALOG_FILES

# Prefix for every Claude-hook command so cli.log tags the invocation form as
# `hook` (telemetry "by form" axis). Exported so it reaches every rmx in a
# compound command.
#
# It also puts rmx's install dirs on PATH, because a hook inherits whatever
# PATH the session's LAUNCHER built. On 2026-11-08 Herdr started a session as
# `bash -l`, which never sources ~/.bashrc (the only place ~/bin entered
# PATH), and every rmx hook in that session exited 127 `rmx: command not
# found` — the Stop summary visibly, the rest behind `|| true` (bug-163).
# `$HOME` is expanded by the hook's shell, not baked here, so the generated
# text is the same on every machine and `install-hooks --check` stays stable.
# The dirs lead `launchctl._LAUNCHD_PATH_DIRS` for the same reason.
#
# The two fork-safety variables are exactly what `cli._reexec_for_fork_safety` sets before
# re-exec'ing on macOS; exporting them here means a hook-run `rmx` skips that re-exec — one
# interpreter start per hook, not two (task 3.7 remedy r1 R-OBJC, user decision 2026-10-20).
HOOK_ENV = ('export RMX_INVOCATION_SOURCE=hook PATH="$HOME/bin:$HOME/.local/bin:$PATH"; '
            "export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES; "
            "export TOKENIZERS_PARALLELISM=false; ")

# PreCompact's save-state budget, seconds: ONE overall bound on the save (task-compaction-as-
# handoff s-2, bsd-cah r1, 2026-11-24). The savestate file is written to disk first (~0.6 s); the
# budget bounds the STORE COMMIT after it (the STM digest promote: a daemon write that waits on
# the single writer), the subject filing and the lint. An overrun never loses the commit: the
# file is on disk, the promote is queued and applied when the writer frees (measured
# 2026-11-24), and the hook says the commit was deferred. PROVISIONAL: L203 measures the value
# (live-shaped p99 1.45 s with no writer contention; a held writer adds its whole hold) and the
# user sets it.
PRECOMPACT_SAVE_TIMEOUT_S = 10
# The PreCompact entry's Claude Code `timeout` (seconds) sits this far above the budget, so the
# harness never kills the hook before rmx's own budget fires and the instruction prints
# (interpreter start, the instruction, a last short attempt).
PRECOMPACT_HOOK_MARGIN_S = 30

# task 24.4 a6 (L443), 24.6 d2: the arguments the generated hook commands carry, as ONE table.
# `_claude_hook_block` formats its commands from these names, and `hook_args` reads the same
# names into the rows `modgen` emits as `mod/src/generated/hookargs.ts` -- the mod passes what the
# shell entries pass, from one place. A test holds `hook_args` to what `render_managed` renders.
STOP_SUMMARIZE_TIMEOUT_S = 8          # Stop: `rmx focus summarize --promote --timeout 8`
# (`--max-tokens 2000` left the scan entry and its row, task 24.6 q3 / A1 (3): the scan's text
# is fitted to its BYTE budget alone; `rmx scan-prompt` still accepts the flag as a no-op for the
# installed hooks of other repos until their install window.)
SCAN_PROMPT_TIMEOUT_S = 5             # UserPromptSubmit: `rmx scan-prompt --timeout 5`
PROMPT_RECALL_K = 12                  # UserPromptSubmit: `rmx memory recall --stdin-json --k 12`
PROMPT_RECALL_SCOPE = "both"
# L554 (the user, bug-626, 2026-12-07): 10 s, from 5. On 0.93.0 the live prompt recall missed
# 5 s on 30 of 81 prompts; its slow leg (the daemon op waiting on the writer lock) is fixed
# beside this, and the rest of a live recall (embed, search, rerank 1.2-1.9 s, pack) measured
# 2.0-2.4 s quiet and 4.7 s at p95, too close to 5 s under load.
PROMPT_RECALL_TIMEOUT_S = 10
# The recorded-flag defaults `render_managed` reads (`rmx-hooks.json`): the four options the
# mod's hook arguments depend on, and `primer_context` (bug-740, below), which renders a
# SessionStart entry and is off unless recorded.
HOOK_FLAG_DEFAULTS = {"scan_prompt": True, "memory_hooks": True, "composite_every": 3,
                      "stop_promote": True, "primer_context": False}

# bug-740 (L625, 2026-12-09): the primer reaches a session through its OWN SessionStart entry,
# which prints `.refmatrix/PRIMER.md`, never a CLAUDE.md `@` import. Claude Code reads an import
# at load, before the SessionStart regen rewrites the file, and tracks it as a read file, so
# the rewritten copy was sent again (8,456 B more per startup, and again in every open session
# at each regen). The entry runs on every source, compact and clear too, so the primer outlives
# a compaction as the import did. Off by default: a project that never imported the primer
# does not start getting one (`install` decides an unrecorded flag from the import line).
PRIMER_IMPORT_LINE = "@.refmatrix/PRIMER.md"
PRIMER_CONTEXT_MATCHER = "startup|resume|clear|compact"
# The print's bound. Claude Code previews (does not inject) a hook's output over 10,000 UTF-16
# units (task 25.1 R0), so the print stays under it with margin; a longer file is cut at a line
# boundary and its last line says how many lines were cut.
PRIMER_CONTEXT_MAX_BYTES = 9000


def hook_args(flags: "dict | None" = None) -> dict:
    """`{"events": {<event>: [row]}, "flags": {...}}`: per hook command that carries `--k`,
    `--scope`, `--pack` or `--timeout`, a row `{verb, action, k, scope, pack, timeout}` (null
    when absent; `max_tokens` left with q3, A1 (3)), under `flags` (recorded options; the defaults
    when None). The SessionStart pack's values come from `handoff.SESSION_START_PACK_ARGV`, the
    argv `session_start_pack` runs and the startup entry renders, so no number is copied."""
    from refmatrix.handoff import SESSION_START_PACK_ARGV
    f = {**HOOK_FLAG_DEFAULTS, **(flags or {})}
    ss = list(SESSION_START_PACK_ARGV)

    def after(argv: "list[str]", opt: str) -> "str | None":
        return argv[argv.index(opt) + 1] if opt in argv else None

    def num(v: "str | None") -> "int | None":
        return None if v is None else int(v)

    def row(verb: str, action: "str | None", *, k=None, scope=None, pack=False,
            timeout=None) -> dict:
        return {"verb": verb, "action": action, "k": k, "scope": scope, "pack": pack,
                "timeout": timeout}

    events: "dict[str, list[dict]]" = {}
    if f["stop_promote"]:
        events.setdefault("Stop", []).append(row(
            "rmx_focus", "summarize", timeout=STOP_SUMMARIZE_TIMEOUT_S))
    if f["memory_hooks"]:
        events.setdefault("SessionStart", []).append(row(
            "rmx_memory_recall", None, k=num(after(ss, "--k")), scope=after(ss, "--scope"),
            pack="--pack" in ss, timeout=num(after(ss, "--timeout"))))
        events.setdefault("UserPromptSubmit", []).append(row(
            "rmx_memory_recall", None, k=PROMPT_RECALL_K, scope=PROMPT_RECALL_SCOPE, pack=True,
            timeout=PROMPT_RECALL_TIMEOUT_S))
        if f.get("precompact_checkpoint", True):
            events.setdefault("PreCompact", []).append(row(
                "rmx_save_state", None, timeout=int(PRECOMPACT_SAVE_TIMEOUT_S)))
    if f["scan_prompt"]:
        events.setdefault("UserPromptSubmit", []).append(row(
            "rmx_scan_prompt", None, timeout=SCAN_PROMPT_TIMEOUT_S))
    return {"events": {ev: rows for ev, rows in sorted(events.items())}, "flags": f}



# The focus capture's tool matcher (PreToolUse + PostToolUse). Task U1 D2c (bug-326, L255):
# `Agent|SendMessage|mcp__refmatrix__.*` added; their ring events carry the tool name only.
# Task 24.8 R7 (L364): the tools are the mod's, `mcp__rmx__<verb without rmx_>`, so the matcher
# is `mcp__rmx__.*`; Claude Code no longer reaches rmx through an `rmx mcp` server.
FOCUS_CAPTURE_MATCHER = ("Edit|Write|MultiEdit|NotebookEdit|Read|Bash|Grep|Glob|"
                         "Agent|SendMessage|mcp__rmx__.*")

def _store_gate() -> str:
    """The shell lines every generated git hook gates on: exit 0 unless THIS checkout holds a
    store of its own that a sync may write -- a live daemon's socket, or a writer catalog git
    does NOT track.

    Rendered from the ONE definition of each fact, never retyped: the catalog names from
    `store.WRITER_CATALOG_FILES`, the socket name from `daemon.SOCKET_NAME`, so the shell and
    Python cannot disagree on what a store is.

    Why, round 1 (bug-212, 2026-11-11): the gate was `[ -d "$ROOT/.refmatrix" ] || exit 0`.
    Fleet repos TRACK `.refmatrix/CLAUDE.md`, so every worktree and clone of them has the dir
    and no store; the hook ran `rmx sync` there, which created a store in the non-store dir,
    and in a removed worktree crashed on the vanished cwd.

    Why, round 2 (bug-212 r1, ch-bsd b-1, 2026-11-11): round 1 gated on catalog PRESENCE, and
    cliquet, atldb and prep_prolific commit their catalog files -- so every worktree and clone
    of them passed, the hook's in-process `rmx sync` wrote the tracked binary
    (` M .refmatrix/catalog.duckdb`), and `git worktree remove` refused. A checked-out file is
    not proof of a store: git can put it there. So:

    - a socket (`-S`) passes: git cannot track a socket, and with a daemon listening the sync
      goes through it (no in-process write). A STALE socket a crashed daemon left also passes;
      the CLI itself then refuses the in-process write to a tracked catalog (lead decision a2,
      2026-11-13), loudly, so this gate need not tell live from stale.
    - else a writer catalog must be present AND untracked (`git ls-files` prints nothing for
      those names). A tracked catalog with no socket gets no sync at all (lead decision a1:
      fail closed); its repo untracks it (bug-214) to be kept fresh without a daemon.
    - `git ls-files` itself failing is not "untracked": the hook says so on stderr and does
      not sync (fail closed, never silent)."""
    from refmatrix.daemon import SOCKET_NAME
    present = " || ".join(f'[ -e "$ROOT/.refmatrix/{name}" ]' for name in WRITER_CATALOG_FILES)
    names = " ".join(f'".refmatrix/{name}"' for name in WRITER_CATALOG_FILES)
    return (f'if [ ! -S "$ROOT/.refmatrix/{SOCKET_NAME}" ]; then\n'
            f"  {present} || exit 0\n"
            f'  TRACKED="$(git -C "$ROOT" ls-files -- {names})" || '
            '{ echo "refmatrix: ${0##*/}: git ls-files failed; not syncing" >&2; exit 0; }\n'
            '  [ -z "$TRACKED" ] || exit 0\n'
            "fi")


_NO_STORE_COMMENT = ("# no store of its own to write (no daemon socket, and no catalog -- or "
                     "only one git tracks): nothing to sync")

GIT_HOOK_SCRIPTS: dict[str, str] = {
    name: body.replace("@STORE_GATE@", f"{_NO_STORE_COMMENT}\n{_store_gate()}")
    for name, body in {
        "post-commit": r"""#!/usr/bin/env bash
# refmatrix: refresh after each commit
set -e
ROOT="$(git rev-parse --show-toplevel)"
@STORE_GATE@
# a root commit has no HEAD~1: diff against the empty tree, so its files are synced
SINCE=HEAD~1
git rev-parse -q --verify HEAD~1 >/dev/null || SINCE="$(git hash-object -t tree /dev/null)"
( cd "$ROOT" && rmx sync --since "$SINCE" >/dev/null || echo "refmatrix: post-commit rmx sync FAILED (exit $?); its error is above" >&2 ) &
disown
""",
        "post-merge": r"""#!/usr/bin/env bash
# refmatrix: refresh after merge
set -e
ROOT="$(git rev-parse --show-toplevel)"
@STORE_GATE@
( cd "$ROOT" && rmx sync --since ORIG_HEAD >/dev/null || echo "refmatrix: post-merge rmx sync FAILED (exit $?); its error is above" >&2 ) &
disown
""",
        "post-checkout": r"""#!/usr/bin/env bash
# refmatrix: refresh after checkout (only branch switches, $3==1)
set -e
[ "$3" = "1" ] || exit 0
# an initial checkout (git clone, git worktree add) has a null previous HEAD: not a branch switch
case "$1" in *[!0]*) ;; *) exit 0 ;; esac
ROOT="$(git rev-parse --show-toplevel)"
@STORE_GATE@
( cd "$ROOT" && rmx sync --since "$1..$2" >/dev/null || echo "refmatrix: post-checkout rmx sync FAILED (exit $?); its error is above" >&2 ) &
disown
""",
        "post-rewrite": r"""#!/usr/bin/env bash
# refmatrix: refresh after rebase/amend
set -e
ROOT="$(git rev-parse --show-toplevel)"
@STORE_GATE@
# Read rewritten oid pairs from stdin; sync from the oldest old-oid.
OLD=$(awk '{print $1; exit}')
[ -z "$OLD" ] && exit 0
( cd "$ROOT" && rmx sync --since "$OLD" >/dev/null || echo "refmatrix: post-rewrite rmx sync FAILED (exit $?); its error is above" >&2 ) &
disown
""",
    }.items()
}


# task-I1.e #d3 (plan-32; ADR-0007 #t4-two-triggers): trigger one, the hard stop. Rendered only
# where a check is compiled, the `instructions` option is on and the `commit_msg` option (window
# 2's install step, `--commit-msg`, bug-441) is on (`wants_commit_msg`), so it is
# not in GIT_HOOK_SCRIPTS, which every `--apply` installs and which the bug-212 tests walk as
# sync hooks; `GENERATED_GIT_HOOKS` holds both, and bug-209's parity leg compares every one.
# It calls `rmx` through the PATH every generated hook exports (L304 (10)), never an absolute
# path: a missing `rmx` stops the commit with one line naming it, never passes. The event, the
# files and the range are read by `rmx rules check --on auto` (`checks.hook_context`): `merge`
# when MERGE_HEAD exists, `release` when the staged diff changes the version line of
# pyproject.toml, else `commit`. `$1` is git's message file.
COMMIT_MSG_HOOK = r"""#!/usr/bin/env bash
# refmatrix: run this repository's instruction checks on the commit being made (task-I1.e D3)
export PATH="$HOME/bin:$HOME/.local/bin:$PATH"
ROOT="$(git rev-parse --show-toplevel)" || { echo "refmatrix: commit-msg: not in a git work tree; the commit is stopped" >&2; exit 1; }
if ! command -v rmx >/dev/null 2>&1; then
  echo "refmatrix: commit-msg: rmx is not on PATH ($PATH), so this repository's checks cannot run; the commit is stopped" >&2
  exit 1
fi
cd "$ROOT" || exit 1
exec rmx rules check --on auto --message "$1"
"""

GENERATED_GIT_HOOKS: dict[str, str] = {**GIT_HOOK_SCRIPTS, "commit-msg": COMMIT_MSG_HOOK}


def _recorded_hooks(project_root: Path) -> dict:
    """The managed hook block under the recorded flags (what `--check` compares), for D14's
    "announced" (bsd-h1c3-early S2: judged on the rendered config); {} when it cannot be
    rendered (the settings leg names why)."""
    fp = Path(project_root) / FLAGS_FILE
    try:
        flags = json.loads(fp.read_text()).get("flags") or {}
        return render_managed(Path(project_root), flags)["hooks"]
    except (OSError, ValueError, AttributeError):
        return {}


def compiled_of(artifacts: "dict[str, bytes] | None", composed) -> "bytes | None":
    """The compiled table an install renders, in either project kind (bug-408): a composed
    project's `compose.render(...).compiled`, an uncomposed one's from `render_artifacts`."""
    if composed is not None:
        return composed.compiled
    return artifacts.get(_compiled_rel()) if artifacts is not None else None


def recorded_commit_msg(project_root: Path) -> bool:
    """The `commit_msg` option recorded in `.claude/rmx-hooks.json` (window 2's opt-in, bug-441):
    False when the file or the key is absent. A flags file that exists and cannot be read, or a
    value that is not a boolean, raises `ValueError` naming it: a plain `--apply` keeps the
    recorded value, so it cannot guess one."""
    fp = Path(project_root) / FLAGS_FILE
    if not fp.exists():
        return False
    try:
        value = (json.loads(fp.read_text()).get("flags") or {}).get("commit_msg", False)
    except (OSError, ValueError, AttributeError) as e:
        raise ValueError(f"{fp}: cannot read the recorded `commit_msg` option "
                         f"({type(e).__name__}: {e}); pass --commit-msg to set it") from e
    if not isinstance(value, bool):
        raise ValueError(f"{fp}: `commit_msg` must be true or false, got {value!r}; pass "
                         "--commit-msg or --no-commit-msg to set it")
    return value


def wants_commit_msg(project_root: Path, instructions: "list[str] | None",
                     compiled: "bytes | None", commit_msg: "bool | None" = None) -> bool:
    """D3's render rule: the `commit-msg` hook exists only where the `instructions` option is
    on, the compiled table holds a check (M6: never in a project with no check) and the
    `commit_msg` option is on (bug-441: the hook BLOCKS commits on check failures, which is
    window 2's install step; in window 1 the checks run as the PostToolUse report only). The
    option is `commit_msg` when given (an `--apply` that sets it), else the one recorded in the
    project's flags, so every site reads the same rule."""
    if not instructions or compiled is None:
        return False
    try:
        units = json.loads(compiled).get("units") or []
    except ValueError:
        return False
    if not any(isinstance(u, dict) and u.get("kind") == "check" for u in units):
        return False
    return recorded_commit_msg(project_root) if commit_msg is None else commit_msg


def _primer_context_cmd(refmatrix_root: Path) -> str:
    """The SessionStart command that prints `<store>/PRIMER.md` (bug-740, L625): no `rmx`
    process (it runs at every session start, compaction and clear, in the foreground), a
    missing file prints nothing and exits 0 (the background regen writes it for the next
    session), and an unreadable one is a counted failure (`_counted`, kind `hook`). The print
    is bounded at PRIMER_CONTEXT_MAX_BYTES: a longer file is cut at the last whole line that
    leaves room for one closing line naming how many lines were cut (LC_ALL=C, so `length`
    counts bytes)."""
    path = str(Path(refmatrix_root) / "PRIMER.md")
    mx = int(PRIMER_CONTEXT_MAX_BYTES)
    prog = ("{l[NR]=$0; t+=length($0)+1} "
            "END{if(t<=max){for(i=1;i<=NR;i++)print l[i]; exit} "
            "u=0; for(i=1;i<=NR;i++){n=length(l[i])+1; if(u+n>max-64)break; print l[i]; u+=n} "
            "printf \"# [PRIMER.md cut at %d B: %d of %d lines not shown]\\n\", max, NR-i+1, NR}")
    body = (f"F='{path}'; if [ -e \"$F\" ]; then LC_ALL=C awk -v max={mx} '{prog}' \"$F\"; fi")
    return HOOK_ENV + _counted(body, refmatrix_root, hook="primer context", kind=HOOK_KIND,
                               event="SessionStart")


def _claude_hook_block(refmatrix_root: Path, primer: bool = True,
                       scan_prompt: bool = True,
                       memory_hooks: bool = True, *,
                       composite_every: "int | None" = 3,
                       precompact_checkpoint: bool = True,
                       stop_promote: bool = True,
                       resume_focus: "int | None" = 15,
                       enforce: "bool | None" = None,
                       project_root: "Path | None" = None,
                       instructions: "list[str] | tuple[str, ...] | None" = None,
                       mod_guard: "list[str] | tuple[str, ...] | None" = None,
                       primer_context: bool = False) -> dict:
    """The ONE generator of a project's rmx hook config (Claude Code
    `.claude/settings.json`).

    Every hook a project runs comes from here — `rmx install-hooks --check`
    diffs the installed file against this render, so a hook that exists only
    in a settings file is a template bug (2026-09-14: four hand-authored hooks
    lived in one project's settings.local.json; a forced reinstall would have
    deleted them, and the only unattended save-state swallowed the memory
    bridge failure the code was built to shout).

    Options (recorded in `.claude/rmx-hooks.json` on apply so --check can
    re-render identically):
      composite_every       scan-prompt `--composite-every N` (None = off)
      precompact_checkpoint PreCompact `rmx save-state --precompact` (saves with promote,
                            starts the memory bridge as a detached job, then prints the
                            one-line summary instruction); off = `rmx handoff precompact`
                            (the instruction only)
      stop_promote          Stop runs `rmx focus summarize --promote`
      resume_focus          N of the handoff file's focus block, `recall-state --handoff
                            --focus-top N` (SessionStart compact|clear|resume; task 1k D8
                            folded the resume `rmx focus context --top N` entry into the
                            file); None = no focus block
      enforce               emit the cat-herder enforcement hooks
                            (enforce-test-to-file, enforce-rmx-grep, adr-gate,
                            p20-0 guardrail compile); None = auto, i.e. each
                            entry only when its script exists under
                            `<project_root>/.claude/hooks` or `.claude/p20-0`.
      instructions          the events whose instruction entries are rendered
                            (task-I1.b #c-flag; `INSTRUCTION_EVENTS`); None or empty
                            renders none, so a flags file without the key renders exactly
                            as before it existed. task-I1.b2 hangs three entries here
                            (`_add_instruction_entries`).
      mod_guard             the stand-down classes (task 24.6 R7, d9; `MOD_CLASSES`): every
                            moved entry of a listed class starts with `MOD_GUARD(<class>)`
                            (`_add_mod_guard`); None or empty guards nothing.
      primer_context        a SessionStart entry of its own (`PRIMER_CONTEXT_MATCHER`) that
                            prints `.refmatrix/PRIMER.md` (`_primer_context_cmd`; bug-740, L625:
                            the primer reaches a session here, never through a CLAUDE.md
                            import). `primer` is the background regen beside it.

    Loudness contract: every command on a memory path (memory recall,
    ingest-gmd, save-state, focus summarize) runs in the foreground with no
    `2>/dev/null` and no `|| true`. Task 24.6 R8 (L458's one failure surface): the plumbing
    that still masked (scan-prompt, both `curator status`, the PRIMER regeneration, the edit
    enqueue) goes through `_counted` (kind `hook`), so a non-zero exit is a
    `hook_failures.jsonl` row said at the next SessionStart; only the four STM capture commands
    keep their mask, with the `instructions` option off (`_capture_cmd`, I1.b3 d9).

    Uses python -c instead of jq so the hook works on a fresh box without
    extra deps.
    """
    # PostToolUse: read tool_input JSON from stdin, extract file_path(s), enqueue them.
    # Single-line python prints the paths NUL-terminated; the shell calls `rmx` for each.
    # green-cf2 A1 (bsd-cf2 B1, 2026-12-08): the call used to be `subprocess.run(['rmx', ...])`
    # inside the python string, which `shell_calls.rmx_calls` cannot see, so CF2's runtime check
    # never judged it. The `rmx` call is now a shell word; `pipefail` keeps python's own
    # failure (an envelope that is not JSON) a non-zero status, and the loop exits with the
    # worst `rmx sync` status, as before.
    enqueue_py = (
        "import json,sys;"
        "d=json.load(sys.stdin);"
        "ti=d.get('tool_input') or {};"
        "paths=set();"
        "fp=ti.get('file_path');"
        "paths.add(fp) if isinstance(fp,str) else None;"
        "[paths.add(e.get('file_path')) for e in (ti.get('edits') or []) "
        "if isinstance(e,dict) and isinstance(e.get('file_path'),str)];"
        "sys.stdout.write(''.join(p+chr(0) for p in sorted(paths) if p))"
    )
    # green-cf2 A1 (bug-593's root cause, reproduced 2026-12-08): an asynchronous list in a
    # shell without job control reads /dev/null, not the hook's stdin, so the backgrounded
    # python read no envelope and every enqueue failed with `JSONDecodeError` (50 rows in the
    # dev store; the mod's enqueue hid it while it was live). The envelope is read first.
    enqueue_body = (f"set -o pipefail; printf '%s' \"$J\" | python3 -c \"{enqueue_py}\" | "
                    "{ s=0; while IFS= read -r -d '' p; do "
                    "rmx sync --enqueue-only -f \"$p\" || s=$?; done; exit $s; }")
    # Run enqueue in a backgrounded subshell so the PostToolUse hook never
    # blocks the agent's next tool call. The queue write is fast (text-file
    # append, no DuckDB lock), but a slow Python startup can still chew
    # 50-100ms per Edit/Write; multiplied by burst hooks it adds up.
    # Task 24.6 R8: counted, not masked (`( ... 2>/dev/null || true )` hid every failure): the
    # script exits with the worst `rmx sync` status, and `_counted` records a non-zero one.
    # bug-593 (recurring, 2026-12-08): fix-677 and green-cf2 A1 found the same root cause; the
    # merge (mrg-0940) keeps green-cf2's `J=$(cat)` above, which reads the envelope before the
    # backgrounded list, and drops fix-677's `<&0` (the subshell's stdin is spent by then).
    enqueue_cmd = (
        HOOK_ENV
        + "J=$(cat); ( " + _counted(enqueue_body, refmatrix_root,
                          hook="sync enqueue", kind=HOOK_KIND, event="PostToolUse")
        + " ) & disown"
    )
    # The four STM capture commands, from ONE rendering site (`_capture_cmd`; task-I1.b3 #d9):
    # masked as before while the `instructions` option is off, counted when it is on.
    counted = bool(parse_instruction_events(list(instructions) if instructions else None))
    # PostToolUse focus capture: record the tool + touched paths into the
    # per-project short-term focus graph. Cheap (file append).
    focus_tool_cmd = _capture_cmd("tool", refmatrix_root, counted=counted)
    # PreToolUse focus capture: park the call BEFORE it runs. PostToolUse only
    # fires for calls that complete, so a tool that hangs, is denied, or takes
    # the session down leaves no trace — exactly the moment a post-mortem
    # wants. The parked entry is cleared by the matching PostToolUse; whatever
    # is still parked at the next prompt gets folded into the ring as an
    # `abandoned` event.
    focus_tool_pre_cmd = _capture_cmd("tool-pre", refmatrix_root, counted=counted)
    # UserPromptSubmit focus capture: record the prompt as an input event
    # (opens a new STM turn + admits prompt symbols).
    focus_input_cmd = _capture_cmd("input", refmatrix_root, counted=counted)
    # Stop focus capture: record my last assistant message (read from the
    # transcript the Stop envelope points at) so STM holds the full dialogue,
    # not just the user's half — a bare "yes" stays legible against what I
    # had just proposed. Never blocks the turn.
    focus_say_cmd = _capture_cmd("say", refmatrix_root, counted=counted)

    # The queue flush: its OWN hook entry on Stop, SubagentStop and
    # SessionStart, in the FOREGROUND, stdout quieted, stderr and exit status
    # kept. `--async` hands the sync to the daemon and returns at once (the
    # ACK), so the foreground costs one round trip. That ACK carries any sync
    # error the daemon has recorded since (a previous async flush, the
    # watcher); the CLI prints it on stderr and exits 1, so the hook fails
    # loudly where the session shows it (task 26.2, ch-bsd r2 #b2-1, user
    # requirement 2026-11-10: "if the sync stops in an error, it needs to fail
    # loudly on the commandline or console, not just logs"). It used to run
    # `( ... >/dev/null 2>&1 || true ) & disown`, which hid every failure.
    # Its own entry, never chained: Claude Code drops a SessionStart hook's
    # stdout (recall, curator status) when that hook exits non-zero, so a
    # recorded sync error must not share a command with context output.
    flush_cmd = HOOK_ENV + "rmx sync --flush-queue --async >/dev/null"

    # SessionStart: (optionally) regenerate the primer in the background,
    # then EMIT (synchronously, foreground) the curator-queue status so any
    # pending curator-relevant changes surface as context for Claude to act
    # on. The status command is sub-second and silent when the queue is
    # empty, so it doesn't slow down session startup. The flush is a
    # separate entry beside it (`flush_cmd`, above).
    bg_parts: list[str] = []
    if primer:
        # task 24.6 R8: stdout quieted, the failure counted (was `>/dev/null 2>&1 || true`)
        bg_parts.append(_counted(
            "rmx primer --out '" + str(refmatrix_root / "PRIMER.md") + "' >/dev/null",
            refmatrix_root, hook="primer", kind=HOOK_KIND, event="SessionStart"))
    sess_cmd = (
        HOOK_ENV
        + ("( " + " ; ".join(bg_parts) + " ) & disown ; " if bg_parts else "")
        # stderr is NOT discarded (task 3.7, CLAUDE.md#no-silent-failures), and the hook
        # does NOT drain (remedy r1 R-B1): the line is the reminder until the gmd-curator
        # drains by token. Task 24.6 R8: counted, not `|| true` (and REPORTED, bug-534).
        + _curator_status_cmd(refmatrix_root, "SessionStart")
    )

    block = {
        "hooks": {
            "PostToolUse": [
                {
                    "matcher": "Edit|Write|MultiEdit|NotebookEdit",
                    "hooks": [{"type": "command", "command": enqueue_cmd}],
                }
            ],
            "Stop": [
                {"hooks": [
                    {"type": "command", "command": flush_cmd},
                    {"type": "command", "command": focus_say_cmd},
                    # STM graduates to durable memory at every turn end
                    # (feedback_save_state_includes_promote). Memory path
                    # → foreground, loud.
                    # bounded: 55 s live on a busy daemon (bsd-plan2-r2 #s-1);
                    # past the bound it fails loud and PreCompact/save-state
                    # catch up. 8 s, not 5 (the user, 2026-11-15): post-commit
                    # GMD re-ingests held the writer past 5 s four times in six
                    # minutes (bug-177 seen 3); the real fix is 23.1's queue.
                    *([{"type": "command",
                        "command": HOOK_ENV + "rmx focus summarize --promote --timeout "
                        f"{STOP_SUMMARIZE_TIMEOUT_S}"}]
                      if stop_promote else []),
                ]}
            ],
            "SubagentStop": [
                {"hooks": [{"type": "command", "command": flush_cmd}]}
            ],
            "SessionStart": [
                {
                    "matcher": "startup|resume",
                    "hooks": [{"type": "command", "command": sess_cmd},
                              {"type": "command", "command": flush_cmd}],
                },
                # Task 21.1 D4: re-point this Claude process's session pointer on every
                # session start, BEFORE the first prompt (after /clear the input hook was the
                # only writer, so the MCP server resolved the dead session until the user
                # typed). It also migrates this root's bug-109 files once, surfaces this
                # owner's and this root's ended-session pointer-error rows on STDOUT (where
                # SessionStart output reaches the agent) and prunes dead processes' files.
                # A memory path: stderr is NOT discarded.
                {
                    "matcher": "startup|resume|clear|compact",
                    "hooks": [{"type": "command",
                               "command": HOOK_ENV + "rmx focus hook --event session-start"}],
                },
            ],
        }
    }
    if primer_context:
        # bug-740 (L625): its own entry, never chained -- Claude Code drops a SessionStart
        # command's stdout when it exits non-zero (the 26.2 r2 lesson), and the print is
        # context output.
        block["hooks"]["SessionStart"].append({
            "matcher": PRIMER_CONTEXT_MATCHER,
            "hooks": [{"type": "command", "command": _primer_context_cmd(refmatrix_root)}],
        })

    if scan_prompt:
        # UserPromptSubmit: pipe the JSON envelope through `rmx scan-prompt`
        # so Claude sees context for symbols mentioned in the user's prompt.
        # Also surface any pending curator queue so the user's next prompt
        # arrives alongside the curator-dispatch signal (subsecond, silent
        # when empty, drains on read).
        composite = (f" --composite-every {int(composite_every)}"
                     if composite_every else "")
        # Task 24.6 R8: each command counted in its own subshell (`_counted` ends in `exit 0`),
        # so a failure is a row said at the next SessionStart, never `2>/dev/null || true`;
        # stderr kept (CF1 REPORTS both), no drain (task 3.7 remedy r1 R-B1).
        scan_cmd = (
            HOOK_ENV
            + "( " + _counted(f"rmx scan-prompt{composite} --timeout {SCAN_PROMPT_TIMEOUT_S}",
                              refmatrix_root, hook="scan-prompt", kind=HOOK_KIND,
                              event="UserPromptSubmit")
            + " ) ; " + _curator_status_cmd(refmatrix_root, "UserPromptSubmit")
        )
        block["hooks"]["UserPromptSubmit"] = [
            {
                "hooks": [
                    {"type": "command", "command": scan_cmd},
                    {"type": "command", "command": focus_input_cmd},
                ],
            }
        ]

    # PostToolUse focus capture on the read/edit/run tools so the focus graph
    # tracks what's being worked on right now (separate matcher so it composes
    # with the enqueue hook above). Task U1 D2c (bug-326, L255): spawns, messages and the
    # mod's rmx reads too, so the ring (and U1's `mode`) can see orchestration work;
    # `focus hook` records those by tool name only, never their prompt or message text.
    block["hooks"]["PostToolUse"].append({
        "matcher": FOCUS_CAPTURE_MATCHER,
        "hooks": [{"type": "command", "command": focus_tool_cmd}],
    })
    block["hooks"].setdefault("PreToolUse", []).append({
        "matcher": FOCUS_CAPTURE_MATCHER,
        "hooks": [{"type": "command", "command": focus_tool_pre_cmd}],
    })

    if memory_hooks:
        # Phase C3: intuition-style memory hooks. Each event gets its
        # OWN matcher block so the file-sync hooks above stay untouched
        # — Claude Code merges multiple matchers per event without
        # squashing either side. Routed explicitly to the `intuition`
        # partition because memories live there by default. No
        # 2>/dev/null and no `|| true` -- memory is critical, broken
        # state must surface; mask the symptom and the data quietly
        # rots.
        # Memory bridge catch-up: ingest the curated-memory dir as
        # kind=memory rows so files written outside `rmx save-state` still
        # reach the store. `--detach` hands the job to the daemon and returns
        # at once (an "ingest already active" or "no daemon" answer prints —
        # memory path, so it is never silenced). Claude Code runs an event's
        # hooks in parallel, so this cannot be ordered before the recall
        # below; save-state's own synchronous bridge is the primary path.
        from refmatrix.handoff import SESSION_START_PACK_ARGV, default_memory_dir
        memdir = default_memory_dir(refmatrix_root.parent)
        # Task 25.1 R7 (bug-164, 2026-11-11): `--pack`, not `--json` -- a pointer per hit
        # under hook_budget's session_start bytes (R0: Claude Code previews any one hook over
        # 10,000 UTF-16 units). No budget variable in the argv: the CLI resolves its own
        # default. `--k 12`, not 30 (task 25.1 rev 7 J5, 2026-11-13, R7 amended): R3 puts every
        # hook line before any body, and 30 lines took 5,961 of the 9,000 B, so no body could
        # follow them; the `+N more` trailer points at the rest.
        # task 1k D8 (L395): on `startup` only. After compact, clear and resume the SAME pack
        # (`handoff.SESSION_START_PACK_ARGV`, one argv for both) is folded into the handoff
        # file, so it is read once, never injected beside the pointer.
        block["hooks"].setdefault("SessionStart", []).append({
            "matcher": "startup",
            "hooks": [{"type": "command",
                       "command": HOOK_ENV + "rmx " + " ".join(SESSION_START_PACK_ARGV)}],
        })
        # The bridge catch-up is a WRITE, so it stays its own entry (D8); on `compact` the
        # PreCompact entry's detached bridge (D1) is the catch-up.
        block["hooks"]["SessionStart"].append({
            "matcher": "startup|resume|clear",
            "hooks": [{
                "type": "command",
                "command": (
                    HOOK_ENV
                    + "rmx ingest-gmd --as-memory --detach '"
                    + str(memdir) + "'"
                ),
            }],
        })
        # Task 25.1 R11 (user, 2026-11-11): after compaction and after /clear, re-orient
        # from the save-state handoff -- PreCompact's checkpoint (below) is the newest one
        # when compaction fires. Its OWN entry and command, never chained: Claude Code drops
        # a SessionStart command's stdout when it exits non-zero (the 26.2 r2 lesson), and R0
        # caps each command separately. N is hook_budget's recall_state TABLE entry, baked as
        # a literal: no `$` in a generated argv, and never the RMX_HOOK_BUDGET_BYTES override,
        # so the generated text (and `install-hooks --check`) does not depend on the
        # installing shell's environment.
        # task-compaction-as-handoff R3 (L91/L92, 2026-11-14; built L195, 2026-11-24):
        # `--handoff` writes the FULL report to `.refmatrix/handoffs/<session>.txt` and
        # injects only a pointer (a full handoff measured 45,870 B, over the hook cap); the
        # budgeted `--max-bytes N` report is the fallback when the file cannot be written.
        # task 1k D7-D10 (L395, L396 (2)): `resume` too, and the file is the WHOLE
        # recall-state (the session-start pack and the focus context folded in, D8); the
        # pointer keeps `--max-bytes` (D10).
        from refmatrix.hook_budget import CHANNEL_BUDGET_BYTES
        focus = f" --focus-top {int(resume_focus)}" if resume_focus else " --focus-top 0"
        block["hooks"]["SessionStart"].append({
            "matcher": "compact|clear|resume",
            "hooks": [{
                "type": "command",
                "command": HOOK_ENV
                + "rmx recall-state --handoff --max-bytes "
                + f"{int(CHANNEL_BUDGET_BYTES['recall_state'])}" + focus,
            }],
        })
        # R3b (L93): until the session reads that file, every other tool call is denied, the
        # pointer is re-said on every prompt, and a Read of it lifts the gate. No matcher on
        # the gate: every tool, MCP tools included.
        block["hooks"].setdefault("PreToolUse", []).append({
            "hooks": [{"type": "command",
                       "command": _handoff_cmd(refmatrix_root, "gate", per_session=True)}],
        })
        block["hooks"]["PostToolUse"].append({
            "matcher": "Read",
            "hooks": [{"type": "command",
                       "command": _handoff_cmd(refmatrix_root, "pulled", per_session=False)}],
        })
        block["hooks"].setdefault("UserPromptSubmit", []).append({
            "hooks": [{"type": "command",
                       "command": _handoff_cmd(refmatrix_root, "remind", per_session=True)}],
        })
        # task 1k D3 (L393, L396 (1)): the early save-state nudge, on every tool call (no
        # matcher) and every prompt, each its own entry, counted (`_nudge_cmd`).
        block["hooks"]["PostToolUse"].append({
            "hooks": [{"type": "command", "command": _nudge_cmd(refmatrix_root, "PostToolUse"),
                       "timeout": NUDGE_HOOK_TIMEOUT_S}],
        })
        block["hooks"]["UserPromptSubmit"].append({
            "hooks": [{"type": "command",
                       "command": _nudge_cmd(refmatrix_root, "UserPromptSubmit"),
                       "timeout": NUDGE_HOOK_TIMEOUT_S}],
        })
        block["hooks"].setdefault("UserPromptSubmit", []).append({
            "hooks": [{
                "type": "command",
                # Claude Code passes the UserPromptSubmit envelope on
                # stdin as JSON ({"prompt": "...", ...}); --stdin-json
                # parses it natively so the hook is one line with no
                # jq/python dependency. Empty prompt = no-op exit 0.
                # --timeout 5: the hook fires on EVERY prompt and held the
                # turn ~20 s p50 unbounded on 2026-09-14 (bsd-plan2-r5
                # #b-1); past the budget it warns on stderr, prints NOTHING on
                # stdout (25.1 d8: no context injected this turn), exits 0.
                # Task 25.1 R7: `--pack` (12 pointer lines under hook_budget's
                # prompt_recall bytes, d3) replaces 5 whole JSON rows that printed
                # 15-59 kB, i.e. a 2 kB preview of the first row.
                "command": (
                    HOOK_ENV
                    + f"rmx memory recall --stdin-json --k {PROMPT_RECALL_K} "
                    f"--scope {PROMPT_RECALL_SCOPE} --pack --timeout {PROMPT_RECALL_TIMEOUT_S}"
                ),
            }],
        })
        # task-compaction-as-handoff R1/R2/R4 (L195, 2026-11-24): ONE PreCompact command.
        # It saves state WITH promote for the envelope's session (the promote that
        # `focus summarize --promote` did beside it moved in, first), and only then prints
        # the one-line summary instruction: every PreCompact stdout byte becomes summary
        # instructions, so the `memory recall --recent` pack and save-state's progress lines
        # that used to print here are gone (progress and errors go to stderr). It exits 0 even
        # when the save fails (lead ruling L200), naming the last good save-state. Checkpoint
        # off: the instruction only.
        # s-2 (bsd-cah r1, L203): ONE overall bound, `PRECOMPACT_SAVE_TIMEOUT_S`, and the
        # entry's Claude Code `timeout` above it, so rmx fails loud (commit deferred, the
        # instruction still printed) before the harness could kill the hook.
        # task 1k D1/D2 (L396 (3)): `--no-sync` went. After the save the command starts the
        # memory bridge as a detached daemon job (14-93 s, it finishes after compaction); a
        # refused start exits 1 after the instruction, and `_counted` (hook
        # `precompact-bridge`) counts it and exits 0.
        if precompact_checkpoint:
            from refmatrix.instructions import PRECOMPACT_BRIDGE_HOOK
            pre_hook = {"type": "command",
                        "command": HOOK_ENV + _counted(
                            "rmx save-state --precompact "
                            f"--timeout {int(PRECOMPACT_SAVE_TIMEOUT_S)} "
                            "-m \"auto: pre-compact checkpoint\"",
                            refmatrix_root, hook=PRECOMPACT_BRIDGE_HOOK, kind="handoff",
                            event="PreCompact"),
                        "timeout": int(PRECOMPACT_SAVE_TIMEOUT_S + PRECOMPACT_HOOK_MARGIN_S)}
        else:
            pre_hook = {"type": "command", "command": HOOK_ENV + "rmx handoff precompact"}
        block["hooks"]["PreCompact"] = [{"hooks": [pre_hook]}]

    # cat-herder enforcement hooks — emitted by THIS generator so the
    # settings file has one author. Auto mode: each entry only when its
    # script is on disk under the project.
    _add_enforce_entries(block, project_root, enforce)
    _add_instruction_entries(block, refmatrix_root, instructions)
    _add_agent_ledger_entries(block, refmatrix_root)
    # LAST, after every producer: the report renders whenever the render counts a failure.
    _add_failure_report_entry(block, refmatrix_root)
    # After every entry exists: the stand-down guard on the moved entries of the recorded
    # classes (task 24.6 R7); the report entry above is SessionStart's and never moves.
    _add_mod_guard(block, parse_mod_guard(list(mod_guard) if mod_guard else None) or [])
    return block


# ---- task 24.6 R7 (d8-d10, q7): the stand-down guard -----------------------------------------
#
# A class of hook work the mod's engine events carry once the user records it (`mod_guard` in
# `.claude/rmx-hooks.json`, written by `rmx install-hooks --apply --mod-guard <classes>`). The
# mod sets `RMX_MOD_LIVE` (epoch seconds, refreshed every 10 s) and `RMX_MOD_EVENTS` (the
# recorded class list); a moved entry of a listed class stands down while the marker is under
# `MOD_GUARD_WINDOW_S` old and lists its class, so exactly one transport carries a class. The
# guard sits in front of the entry, outside `_counted` (a stand-down is no failure), and tests
# `[ -n ... ]` before it calls `date`, so a session without the mod pays one test.
MOD_CLASSES = ("prompt", "tool", "stop", "rules")
MOD_GUARD_WINDOW_S = 45

# The plan's event map: which generated entries each class moves, by event and by the command
# the entry runs. The two capture events' `tool` / `tool-pre` and the edit enqueue are `tool`;
# the dispatcher's `rules fire` on the tool events is `rules`; SessionStart moves nothing.
_MOD_MOVED: "dict[str, tuple[tuple[str, ...], tuple[str, ...]]]" = {
    "prompt": (("UserPromptSubmit",), (r"rmx scan-prompt", r"rmx curator status",
                                       r"rmx focus hook --event input(?![-\w])",
                                       r"rmx memory recall --stdin-json")),
    "tool": (("PreToolUse", "PostToolUse"), (r"rmx focus hook --event tool-pre(?![-\w])",
                                             r"rmx focus hook --event tool(?![-\w])",
                                             r"--enqueue-only")),
    "stop": (("Stop", "SubagentStop"), (r"rmx sync --flush-queue", r"rmx focus hook --event "
                                        r"say(?![-\w])", r"rmx focus summarize")),
    "rules": (("PreToolUse", "PostToolUse"), (r"rmx rules fire",)),
}


def _mod_live_sh() -> str:
    """THE shell test "the mod's `RMX_MOD_LIVE` marker is set and under `MOD_GUARD_WINDOW_S`
    old", ending in `&& ` for the action it gates. One text for every generated reader: the
    class guard (`MOD_GUARD`) and the agent check's stand-down (`AGENT_CHECK_STANDDOWN`,
    0930-B1); its Python twin is `agent_ledger.mod_live`."""
    return ('[ -n "${RMX_MOD_LIVE:-}" ] && '
            f'[ $(( $(/bin/date +%s) - RMX_MOD_LIVE )) -lt {MOD_GUARD_WINDOW_S} ] && ')


def MOD_GUARD(event_class: str) -> str:  # noqa: N802 -- the spec's name (R7)
    """The stand-down prefix of a moved entry of `event_class` (R7, d8)."""
    if event_class not in MOD_CLASSES:
        raise ValueError(f"mod_guard: unknown class {event_class!r} "
                         f"(known: {', '.join(MOD_CLASSES)})")
    return (_mod_live_sh()
            + f'case ",${{RMX_MOD_EVENTS:-}}," in *,{event_class},*) exit 0;; esac; ')


# 0930-B1 (bug-492's third sighting, L525): the agent check has nothing to say while the mod is
# live (the mod serves the agents' `mcp__rmx__*` tools), so its entry exits 0 before any `rmx`
# starts whenever the marker is fresh, whatever `RMX_MOD_EVENTS` lists: it moves with no class.
def AGENT_CHECK_STANDDOWN() -> str:  # noqa: N802 -- read beside MOD_GUARD
    """The agent check's stand-down prefix: exit 0 while `RMX_MOD_LIVE` is fresh."""
    return _mod_live_sh() + "exit 0; "


def parse_mod_guard(value: "str | list | tuple | None") -> "list[str] | None":
    """The `mod_guard` option as a list of known classes in the order given, or None when
    absent. A string is comma-separated; "" or `none` is an explicit empty list (nothing
    guarded). An unknown class raises `ValueError` naming it (fail closed)."""
    if value is None:
        return None
    if isinstance(value, str):
        items = [] if value.strip().lower() in ("", "none") else value.split(",")
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        raise ValueError(f"mod_guard: want a list of classes, got {type(value).__name__}")
    out: "list[str]" = []
    for it in items:
        c = str(it).strip()
        if c not in MOD_CLASSES:
            raise ValueError(f"mod_guard: unknown class {c!r} (known: {', '.join(MOD_CLASSES)})")
        if c not in out:
            out.append(c)
    return out


def mod_class(event: str, command: str) -> "str | None":
    """The class a generated entry of `event` running `command` moves with, or None."""
    for cls, (events, needles) in _MOD_MOVED.items():
        if event in events and any(re.search(n, command) for n in needles):
            return cls
    return None


def _add_mod_guard(block: dict, classes: "list[str]") -> None:
    """Prefix every moved entry of a listed class with its `MOD_GUARD` (R7). A command is
    guarded once, at its front, before any process it starts."""
    if not classes:
        return
    for event, entries in block["hooks"].items():
        for e in entries:
            for hk in e.get("hooks", []):
                cmd = hk.get("command", "")
                cls = mod_class(event, cmd)
                if cls in classes and not cmd.startswith(MOD_GUARD(cls)):
                    hk["command"] = MOD_GUARD(cls) + cmd


def recorded_mod_guard(project_root: Path) -> "list[str] | None":
    """The `mod_guard` value recorded in `.claude/rmx-hooks.json`, or None when the file or the
    key is absent. An unreadable flags file raises `ValueError` naming it (as
    `recorded_instructions`): a plain `--apply` keeps the recorded value, so it cannot guess."""
    fp = Path(project_root) / FLAGS_FILE
    if not fp.exists():
        return None
    try:
        flags = json.loads(fp.read_text()).get("flags") or {}
    except (OSError, ValueError, AttributeError) as e:
        raise ValueError(f"{fp}: cannot read the recorded `mod_guard` option "
                         f"({type(e).__name__}: {e}); pass --mod-guard to set it") from e
    return parse_mod_guard(flags.get("mod_guard"))


def recorded_primer_context(project_root: Path) -> "bool | None":
    """The `primer_context` flag recorded in `.claude/rmx-hooks.json`, or None when the file or
    the key is absent (bug-740: `install` then decides it from the CLAUDE.md import line). An
    unreadable flags file raises `ValueError` naming it, as `recorded_mod_guard` does."""
    fp = Path(project_root) / FLAGS_FILE
    if not fp.exists():
        return None
    try:
        flags = json.loads(fp.read_text()).get("flags") or {}
    except (OSError, ValueError, AttributeError) as e:
        raise ValueError(f"{fp}: cannot read the recorded `primer_context` option "
                         f"({type(e).__name__}: {e}); pass --primer-context or "
                         f"--no-primer-context to set it") from e
    v = flags.get("primer_context")
    return None if v is None else bool(v)


def primer_import(project_root: Path) -> "tuple[bytes, int] | None":
    """(bytes, count of `@.refmatrix/PRIMER.md` lines) of the project's root `CLAUDE.md`, or
    None when there is none (bug-740). A line counts when it is exactly PRIMER_IMPORT_LINE, its
    line ending aside. An unreadable file refuses the install (`compose.ComposeRefused`, exit 1,
    before any write)."""
    from refmatrix import compose
    md = Path(project_root) / "CLAUDE.md"
    if not md.exists():
        return None
    try:
        data = md.read_bytes()
    except OSError as e:
        raise compose.ComposeRefused([f"{md}: cannot read it ({type(e).__name__}: "
                                      f"{e.strerror or e}); fix its permissions"]) from e
    lines = data.decode("utf-8", "surrogateescape").splitlines()
    return data, sum(1 for ln in lines if ln == PRIMER_IMPORT_LINE)


def strip_primer_import(data: bytes) -> bytes:
    """`data` without its PRIMER_IMPORT_LINE lines; where the removed line stood between two
    blank lines, one of them goes with it, so no double blank is left."""
    lines = data.decode("utf-8", "surrogateescape").splitlines(keepends=True)
    out: list[str] = []
    drop_blank = False
    for ln in lines:
        if ln.rstrip("\r\n") == PRIMER_IMPORT_LINE:
            drop_blank = bool(out) and not out[-1].strip()
            continue
        if drop_blank and not ln.strip():
            drop_blank = False
            continue
        drop_blank = False
        out.append(ln)
    return "".join(out).encode("utf-8", "surrogateescape")


def primer_import_target(project_root: Path, primer_md: "tuple[bytes, int]"
                         ) -> "tuple[str, Path, bytes, str]":
    """The project's CLAUDE.md without its import line, as a writer target (shown path, path,
    bytes, kind `primer-import`): `install` preflights it with the other targets (checked and
    backed up before any write) and `_remove_primer_import` writes it through `compose.place`,
    the one writer (task-H1.c D8)."""
    from refmatrix import compose
    return (compose.CLAUDE_MD, Path(project_root) / compose.CLAUDE_MD,
            strip_primer_import(primer_md[0]), "primer-import")


def _remove_primer_import(project_root: Path, primer_md: "tuple[bytes, int]", *, apply: bool,
                          force: bool, skip: "str | None") -> list[str]:
    """Remove the `@.refmatrix/PRIMER.md` line from the project's CLAUDE.md (bug-740, L625)
    through `compose.place`, backed up first (`decide`'s `primer-import` kind). `skip`: why the
    settings write is skipped (`_claude_settings_skip`, read before that write); then the line
    stays and that is said, since it must not go before the entry that prints the primer is
    written. One plan line."""
    from refmatrix import compose
    if skip is not None:
        md = Path(project_root) / compose.CLAUDE_MD
        return [f"[yellow]skip[/] {md}: still imports the primer (`{PRIMER_IMPORT_LINE}`), "
                f"and {skip}; pass --force to move it to the SessionStart hook (bug-740)"]
    shown, target, data, kind = primer_import_target(project_root, primer_md)
    return [compose.place(project_root, shown, target, data, kind, apply=apply, force=force)]


def check_primer_import(project_root: Path) -> "tuple[bool, list[str]]":
    """The `--check` leg of bug-740: a root CLAUDE.md that still imports the primer is drift,
    whatever the `primer_context` flag (the import is sent twice per startup). (ok, lines)."""
    from refmatrix import compose
    try:
        got = primer_import(project_root)
    except compose.ComposeRefused as e:         # named, never a traceback
        return False, [f"  unreadable CLAUDE.md: {'; '.join(e.problems)}"]
    if not got or not got[1]:
        return True, []
    return False, [compose.install_line("primer-import", rel="CLAUDE.md")]


# The `_counted` kind of the plumbing commands R8 unmasked (scan-prompt, curator status, the
# PRIMER, the edit enqueue): `instructions.failure_report` says them as `rmx hooks: ...`.
HOOK_KIND = "hook"


def _curator_status_cmd(refmatrix_root: Path, event: str) -> str:
    """`rmx curator status`, counted (R8) in its own subshell, so a command after it still
    runs (`_counted` ends in `exit 0`)."""
    return "( " + _counted("rmx curator status", refmatrix_root, hook="curator status",
                           kind=HOOK_KIND, event=event) + " )"


def _add_failure_report_entry(block: dict, refmatrix_root: Path) -> None:
    """THE coupling of counted failures to the one thing that says them (bsd-0900 B1,
    bug-403, 2026-11-30): when any command of the render goes through `_counted` (its
    `hook_failures.jsonl` append on THIS store is in the command) or is a REPORTED command
    (`hook_reports.REPORTED`, CF1), append the SessionStart
    report entry (`_report_cmd`, no matcher: every session start), in an entry of its own.

    Why it reads the render instead of an option. i1b3-r1-B3 tied the report to the
    `instructions` option ("whenever counting is on": any listed event turns the capture
    commands' counting on), and the launch ledger then added two counted producers that render
    with the option off, every consumer's default: their failures were counted and never said.
    Deriving the report from the render covers every producer, present or later, that goes
    through `_counted`; `tests/test_hook_wiring.py::
    test_every_counted_producer_is_reported_at_session_start` walks the rendered producers
    under every option setting and fails a producer with no report, or of a kind the report
    does not name. Called last in `_claude_hook_block`, so a producer appended after it is a
    bypass that census catches. In a render with the option on, the entry lands where
    task-I1.b3 put it (after b2's SessionStart marker; nothing else appends to SessionStart
    after it)."""
    from refmatrix.hook_reports import REPORTED
    from refmatrix.instructions import HOOK_FAILURES_REL
    sink = f">> '{Path(refmatrix_root)}/{HOOK_FAILURES_REL}'"
    # CF1 (0904-CF1, L458): a REPORTED command records its stderr lines to the same file from
    # inside the command (`hook_reports.reported`), so it is a producer too, with no `_counted`
    # sink in its text.
    reported_re = re.compile(r"(?<![\w./-])rmx (?:%s)(?![\w-])" % "|".join(
        re.escape(c) for c in REPORTED))
    hooks = block["hooks"]
    if any(sink in hk.get("command", "") or reported_re.search(hk.get("command", ""))
           for entries in hooks.values() for e in entries for hk in e.get("hooks", [])):
        hooks.setdefault("SessionStart", []).append(
            {"hooks": [{"type": "command", "command": _report_cmd(refmatrix_root)}]})


def _agent_ledger_cmd(refmatrix_root: Path, event: str) -> str:
    """`rmx handoff agent --event <event>` on THIS store, through the counted-failure wrapper:
    no stdout of its own but a decision (the check's warning, the stop check's block), exit 0
    always, a failure ONE `hook_failures.jsonl` row of kind
    `agents`, said at the next SessionStart (`instructions.failure_report`) by the report entry
    `_add_failure_report_entry` renders beside every counted producer, with the `instructions`
    option on or off (bsd-0900 B1)."""
    return HOOK_ENV + _counted(
        f"REFMATRIX_ROOT='{Path(refmatrix_root)}' rmx handoff agent --event {event}",
        refmatrix_root, hook=f"handoff agent {event}", kind="agents", event=event)


def _add_agent_ledger_entries(block: dict, refmatrix_root: Path) -> None:
    """The subagent launch ledger's two producers (Q141, L367, 2026-11-30; `agent_ledger`) and
    the agent check (0930-B1, L525), each in an entry of its OWN appended after every other
    entry, so nothing else in the render moves:

    - PreToolUse matcher `Agent`: `rmx handoff agent --event check` (`agent_ledger.check`),
      behind `AGENT_CHECK_STANDDOWN`: when the definition of the type about to start lists an
      `mcp__rmx__` tool and no mod is live, a warning (`additionalContext` + `systemMessage`)
      that the agent will get no rmx tool. Before it, nothing said so (bsd-0930 B1).

    - PostToolUse matcher `Agent`: the `launch` row (ids, transcript paths, brief, clone; never
      the prompt). It fires once per launch, after the tool returns: a background agent's
      `async_launched` / `teammate_spawned`, a foreground agent's `completed`.
    - SubagentStop, no matcher: the `stop` row for the envelope's `agent_id`; while a
      background run the agent started still runs, instead a `{"decision": "block"}` that
      refuses the stop ("poll the run inside your turn"; L580 (1), `agent_ledger.stop_check`).

    Always rendered, not behind an option: recall-state reads the ledger whatever hooks a
    project runs, and an append costs one `rmx` start per launch or stop. Counted whether or not
    the `instructions` option is on (`_counted`; no `2>/dev/null`, no `|| true`), and said at the
    next SessionStart either way (`_add_failure_report_entry`, bsd-0900 B1). Each carries a
    Claude Code `timeout` (`agent_ledger.HOOK_TIMEOUT_S`, as the dispatcher's entries carry
    theirs; bsd-0900 M1): the append's lock (`jsonl_ledger`) waits with no bound of its own."""
    from refmatrix.agent_ledger import HOOK_TIMEOUT_S
    hooks = block["hooks"]
    # 0930-B1 (L525): the no-mod warning, at dispatch (before the agent starts, so the lead
    # reads it while it can still act), behind the stand-down prefix that starts no `rmx` while
    # the mod is live. Counted like the ledger's two; a warning, never a deny.
    hooks.setdefault("PreToolUse", []).append(
        {"matcher": "Agent", "hooks": [{"type": "command",
                                        "command": AGENT_CHECK_STANDDOWN()
                                        + _agent_ledger_cmd(refmatrix_root, "check"),
                                        "timeout": HOOK_TIMEOUT_S}]})
    hooks.setdefault("PostToolUse", []).append(
        {"matcher": "Agent", "hooks": [{"type": "command",
                                        "command": _agent_ledger_cmd(refmatrix_root, "launch"),
                                        "timeout": HOOK_TIMEOUT_S}]})
    hooks.setdefault("SubagentStop", []).append(
        {"hooks": [{"type": "command", "command": _agent_ledger_cmd(refmatrix_root, "stop"),
                    "timeout": HOOK_TIMEOUT_S}]})


def _capture_cmd(event: str, refmatrix_root: Path, *, counted: bool) -> str:
    """THE rendering of the four STM capture commands (`rmx focus hook --event <event>`,
    event `input`, `tool`, `tool-pre` or `say`; task-I1.b3 #d9, C13's hook half, Q56 = a).

    Option off: `2>/dev/null || true`, byte for byte what every release before I1.b3
    rendered, so a project that never enabled `instructions` sees no change. Option on (STM
    capture is a memory path, L221): no mask; the command goes through `_counted`, so it still
    exits 0 and never blocks the turn, but a failure is ONE `hook_failures.jsonl` row of kind
    `capture`, said at the next SessionStart (`rmx focus hook: N capture failure(s) ...`)."""
    if not counted:
        return HOOK_ENV + f"rmx focus hook --event {event} 2>/dev/null || true"
    return HOOK_ENV + _counted(f"rmx focus hook --event {event}", refmatrix_root,
                               hook=f"capture {event}", kind="capture", event=event)


def _counted(body: str, refmatrix_root: Path, *, hook: str, kind: str,
             event: "str | None" = None) -> str:
    """THE counted-failure wrapper (task-I1.b3 #d8; ADR 0007 #dispatcher-failure, bug-308).

    Runs `body` with its stdout passed through untouched and its stderr captured (then
    re-said on stderr). A non-zero exit appends ONE JSON row to `<store>/hook_failures.jsonl`:
    `ts` (epoch seconds), `hook`, `kind` (`dispatcher`, `capture` or `agents`: a kind
    `instructions.failure_report` names, or the census test fails), `event` for a capture or a
    ledger entry, `exit` and `stderr` (the last stderr line, JSON-escaped in bash, cut at
    `instructions.CAUSE_MAX_CHARS`: bsd-i1b3 r1 M1). Then exit 0, ALWAYS:
    Claude Code reads a PreToolUse exit 2 as a block, and click exits 2 for a usage error, so
    an older deployed `rmx` must never block a call (bug-308); a failure is counted, not shown
    (ADR 0007), and the SessionStart report (`_add_failure_report_entry`, rendered beside every
    counted producer) says the count once. The command's stdout is
    kept even on a failure: `rmx rules fire` prints its decision and THEN exits 1 to have a
    problem counted, and Claude Code reads that JSON because the wrapper exits 0.

    With no store at the baked root, nothing counts it: the wrapper says so on stderr. No
    `2>/dev/null`, no `|| true`. bash 3.2 (`/bin/bash` on macOS): no `$EPOCHSECONDS`, so the
    time is one `date`, on the failure path only."""
    root = str(Path(refmatrix_root))
    from refmatrix.instructions import CAUSE_MAX_CHARS, HOOK_FAILURES_REL
    ev = f', "event": "{event}"' if event else ""
    row = (f'{{"ts": %s, "hook": "{hook}", "kind": "{kind}"{ev}, "exit": %s, '
           f'"stderr": "%s"}}\\n')
    return ("exec 3>&1; "
            f"E=$( {{ {body} ; }} 2>&1 1>&3 3>&- ); s=$?; exec 3>&-; "
            "if [ -n \"$E\" ]; then printf '%s\\n' \"$E\" >&2; fi; "
            "if [ $s -ne 0 ]; then "
            "L=${E##*$'\\n'}; "
            # Cut BEFORE escaping, so the cut never splits an escaped pair. The cut counts BYTES
            # (LC_ALL=C, whatever the hook's locale), then drops a trailing partial UTF-8
            # sequence: under LC_ALL=C the cut used to split a multibyte character, the row was
            # invalid UTF-8, read as unreadable, and its count and cause were lost (bsd-i1b3
            # confirm-lite M-b). Pure bash: no process on this path either.
            "LC_ALL=C; "
            f"L=${{L:0:{CAUSE_MAX_CHARS}}}; "
            "case $L in "
            "*[$'\\xc0'-$'\\xf7']) L=${L%?};; "
            "*[$'\\xe0'-$'\\xf7'][$'\\x80'-$'\\xbf']) L=${L%??};; "
            "*[$'\\xf0'-$'\\xf7'][$'\\x80'-$'\\xbf'][$'\\x80'-$'\\xbf']) L=${L%???};; "
            "esac; "
            "B='\\'; Q='\"'; L=${L//\"$B\"/\"$B$B\"}; "
            "L=${L//\"$Q\"/\"$B$Q\"}; L=${L//$'\\t'/ }; L=${L//[[:cntrl:]]/}; "
            # Task 33.2 D1: the append under the ledger's lock (`jsonl_ledger.locked`'s lock
            # file, the flock(2) lock `lockf`'s fd form takes on fd 9, held until the group's
            # `}`), so it never lands in a segment the daemon is closing. A timeout or a missing
            # `lockf` (exit 127) takes the `||` branch: one stderr line, and the row is still
            # appended, unlocked (the tick counts a late row, D2 point 7). The `printf` and its
            # arguments are today's, so the row's bytes are too.
            f"if [ -d '{root}' ]; then {{ /usr/bin/lockf -s -t 2 9 || printf 'rmx {hook}: "
            "hook_failures lock not taken in 2 s; row appended unlocked\\n' >&2; "
            f"printf '{row}' \"$(/bin/date +%s)\" \"$s\" \"$L\" "
            f">> '{root}/{HOOK_FAILURES_REL}'; }} 9>> '{root}/.{HOOK_FAILURES_REL}.lock'; "
            f"else printf 'rmx {hook}: failed (exit %s); no store at {root} counts it\\n' "
            "\"$s\" >&2; fi; "
            "fi; exit 0")


# The session id as the hook envelope spells it, for the shell fast path of the handoff hooks.
# Its character class is `handoff.SESSION_SLUG_RE`'s, so the file the shell tests is the file
# Python writes.
_ENVELOPE_SESSION_RE = '"session_id"[[:space:]]*:[[:space:]]*"([A-Za-z0-9_-]+)"'


def _handoff_cmd(refmatrix_root: Path, sub: str, *, per_session: bool) -> str:
    """A `rmx handoff <sub>` hook behind a shell fast path (task-compaction-as-handoff R3b,
    2026-11-24). The gate fires on EVERY tool call and the reminder on every prompt; starting
    Python for each, when nearly always no handoff is pending, would cost an interpreter start
    per call. So bash answers first: `per_session` reads the envelope's session id and exits
    0 unless `<store>/handoffs/<session>.gate` exists (an id the pattern does not match falls
    through to Python, which decides); otherwise any `*.gate` sends the call to Python. The
    envelope is handed on unchanged.

    Python decides on the SAME store the shell tested (bsd-cah r1 #m-1): `REFMATRIX_ROOT` is
    set to the baked root for that one `rmx`, so a hook whose cwd is outside the project does
    not resolve another store and allow.

    Exit 2 is never passed through (bsd-cah r1 #s-1, bug-308): Claude Code reads a PreToolUse
    exit 2 as a block, and click exits 2 for a usage error, so an older `rmx` with no
    `handoff` group (a rollback while a gate exists) blocked every tool with no way out. The
    gate denies with JSON at exit 0; any other failure is exit 1: loud, and the call goes
    ahead. No `|| true`."""
    hd = str(Path(refmatrix_root) / "handoffs")
    run = _baked_rmx(refmatrix_root, f"handoff {sub}")
    if per_session:
        # A1 (chg-lc, L580 (2)): the reminder also goes to Python while the watch's STOP alert
        # marker exists, so the alert is said at the next prompt; one more `test` in bash.
        from refmatrix.handoff import WATCH_ALERT_REL
        alert = (f" && [ ! -e '{Path(refmatrix_root) / WATCH_ALERT_REL}' ]"
                 if sub == "remind" else "")
        return (HOOK_ENV + f"J=$(cat); re='{_ENVELOPE_SESSION_RE}'; "
                f"if [[ $J =~ $re ]] && [ ! -e '{hd}/'\"${{BASH_REMATCH[1]}}\".gate ]{alert}; "
                f"then exit 0; fi; printf '%s' \"$J\" | {run}")
    return (HOOK_ENV + f"set -- '{hd}/'*.gate; if [ ! -e \"$1\" ]; then exit 0; fi; {run}")


# task 1k D3/D5: the nudge's Claude Code timeout, and the transcript tail its shell fast path
# reads (the Python side widens past it, `handoff.NUDGE_TAIL_BYTES`).
NUDGE_HOOK_TIMEOUT_S = 10
_NUDGE_TAIL_BYTES = 262144
_ENVELOPE_AGENT_RE = '"agent_id"[[:space:]]*:[[:space:]]*"[^"]'
_ENVELOPE_TRANSCRIPT_RE = '"transcript_path"[[:space:]]*:[[:space:]]*"([^"\\]+)"'
_POINT_OFF_RE = '"state"[[:space:]]*:[[:space:]]*"off"'
_POINT_T_RE = '"t"[[:space:]]*:[[:space:]]*([0-9]+)'
# The LAST usage object in Claude Code's own key order (input, cache creation, cache read
# first): a greedy `.*` before it makes the match the newest one. Any other order does not
# match and the call falls through to Python (risk 3: slower, never wrong).
_USAGE_TAIL_RE = ('.*"usage"[[:space:]]*:[[:space:]]*\\{[[:space:]]*"input_tokens"[[:space:]]*:'
                  '[[:space:]]*([0-9]+)[[:space:]]*,[[:space:]]*"cache_creation_input_tokens"'
                  '[[:space:]]*:[[:space:]]*([0-9]+)[[:space:]]*,[[:space:]]*'
                  '"cache_read_input_tokens"[[:space:]]*:[[:space:]]*([0-9]+)')


def _nudge_cmd(refmatrix_root: Path, event: str) -> str:
    """`rmx handoff nudge` behind a shell fast path (task 1k D5, `_handoff_cmd` style): it fires
    on every tool call and every prompt, so bash answers first and exits 0 on a subagent's
    call (`agent_id`), a session already nudged (`.nudged`), a session whose `.point` is off,
    or a transcript whose newest usage (`_USAGE_TAIL_RE` over its last 256 KB; a `<synthetic>`
    row in that tail sends the call on) is below the point's T. Anything else, a session with
    no `.point` yet included, goes to Python, which writes `.point` / `.nudged` and prints the
    line. Through `_counted` (kind `handoff`, D3): a failure is one `hook_failures.jsonl` row
    and exit 0. Python decides on the SAME store the shell tested (`REFMATRIX_ROOT` baked)."""
    hd = str(Path(refmatrix_root) / "handoffs")
    root = str(Path(refmatrix_root))
    fast = (f"J=$(cat); ra='{_ENVELOPE_AGENT_RE}'; if [[ $J =~ $ra ]]; then exit 0; fi; "
            f"rs='{_ENVELOPE_SESSION_RE}'; if [[ $J =~ $rs ]]; then S=${{BASH_REMATCH[1]}}; "
            f"if [ -e '{hd}/'\"$S\".nudged ]; then exit 0; fi; P=; "
            f"if [ -r '{hd}/'\"$S\".point ]; then P=$(<'{hd}/'\"$S\".point); fi; "
            f"ro='{_POINT_OFF_RE}'; if [[ $P =~ $ro ]]; then exit 0; fi; "
            f"rt='{_POINT_T_RE}'; rp='{_ENVELOPE_TRANSCRIPT_RE}'; "
            "if [[ $P =~ $rt ]]; then T=${BASH_REMATCH[1]}; "
            "if [[ $J =~ $rp ]] && [ -r \"${BASH_REMATCH[1]}\" ]; then "
            f"U=$(tail -c {_NUDGE_TAIL_BYTES} \"${{BASH_REMATCH[1]}}\"); ru='{_USAGE_TAIL_RE}'; "
            "if [[ $U != *'<synthetic>'* ]] && [[ $U =~ $ru ]] && "
            "[ $((BASH_REMATCH[1]+BASH_REMATCH[2]+BASH_REMATCH[3])) -lt \"$T\" ]; "
            "then exit 0; fi; fi; fi; fi; ")
    return HOOK_ENV + fast + _counted(
        f"printf '%s' \"$J\" | REFMATRIX_ROOT='{root}' rmx handoff nudge", refmatrix_root,
        hook="handoff nudge", kind="handoff", event=event)


def _baked_rmx(refmatrix_root: Path, args: str) -> str:
    """`rmx <args>` on THIS store, with exit 2 mapped to 1: the tail of every generated
    command that must decide on the store it was generated for and must never hand click's
    usage-error exit 2 to Claude Code (bug-308: a PreToolUse exit 2 is a block; an older
    deployed `rmx` without the subcommand exits 2). `REFMATRIX_ROOT` is set for that one
    `rmx` (bsd-cah r1 #m-1), so a hook whose cwd is outside the project, or a project whose
    store is gone, never resolves another store (the global one `_root()` falls back to).
    First used by `_handoff_cmd` (task-compaction-as-handoff R3b); task-I1.b2's marker and
    `rules loaded` entries share it."""
    root = str(Path(refmatrix_root))
    return (f"REFMATRIX_ROOT='{root}' rmx {args}; s=$?; "
            "if [ $s -eq 2 ]; then exit 1; fi; exit $s")


# The events the recorded `instructions` option may list (task-I1.b #c-flag), in render order.
# task-I1.b2 fills PreCompact, SessionStart and InstructionsLoaded; task-I1.b3's dispatcher adds
# the tool events (D1) and its SessionStart report entry.
INSTRUCTION_EVENTS = ("PreCompact", "SessionStart", "InstructionsLoaded", "PreToolUse",
                      "PostToolUse")


def parse_instruction_events(value: "str | list | tuple | None") -> "list[str] | None":
    """The `instructions` option as a list of known events, or None when absent. A string is a
    comma-separated list (`rmx install-hooks --instructions a,b,c`); "" or `none` is an
    explicit empty list (the option off). Unknown events raise `ValueError` naming them
    (fail closed: a misspelt event must not render nothing silently)."""
    if value is None:
        return None
    if isinstance(value, str):
        items = [] if value.strip().lower() in ("", "none") else value.split(",")
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        raise ValueError(f"instructions: want a list of events, got {type(value).__name__}")
    out: "list[str]" = []
    for it in items:
        ev = str(it).strip()
        if ev not in INSTRUCTION_EVENTS:
            raise ValueError(f"instructions: unknown event {ev!r} (known: "
                             f"{', '.join(INSTRUCTION_EVENTS)})")
        if ev not in out:
            out.append(ev)
    return out


def _add_instruction_entries(block: dict, refmatrix_root: Path,
                             instructions: "list[str] | tuple[str, ...] | None") -> None:
    """task-I1.b2 #d1, #d8, #d10 (plan-32; ADR 0007 #once, #ledger-writers): the instruction
    entries of each event the recorded option lists, each in an entry of its OWN, appended
    after every other entry so nothing else in the render moves.

    - PreCompact: `rmx focus hook --event compact-marker`, never chained into the save
      command (10.3 R1): that command's stdout is the summary instruction (C1), and the
      marker must be written whether or not the memory hooks or the checkpoint are on.
    - SessionStart, matcher `compact|clear`: the same command (D1). Not a dispatch inside
      `--event session-start`: a failing SessionStart command loses its stdout, and that
      entry's stdout is the pointer-error surfacing.
    - InstructionsLoaded, no matcher (every `load_reason`): `rmx rules loaded`, the ledger's
      `loaded` writer (D8). The event is asynchronous and cannot gate.

    Each command is `_baked_rmx`: the store is baked in (no store, no row, and never the
    global store: RED's trap 9) and exit 2 is mapped to 1 (bug-308).

    task-I1.b3 #d1, #d8 adds the dispatcher's entries, each its own entry, after b2's:

    - SessionStart, no matcher: `rmx rules fire --event SessionStart`, the once-per-count
      report of `hook_failures.jsonl` (D8, D9). Not rendered here since bsd-0900 B1: it renders
      whenever the render holds a counted producer, option or not (`_add_failure_report_entry`,
      called after the launch ledger's entries). Its shell preamble says, in one line, that
      `rmx` is not on PATH when it is not.
    - PreToolUse (no matcher: the prefilter decides) and PostToolUse (matcher: the tools its
      units bind, L314 (5)): `_dispatch_cmd`, each
      rendered when its event is listed AND a compiled unit's outcome lands on it
      (`instructions.delivery_events`, RED's trap 1; a `context` unit's `post` fallback lands
      on PostToolUse; task 1m D8: the PreToolUse entry always renders when listed, the agent
      run limits step runs there). It carries a Claude Code `timeout`; the dispatcher stops
      one second inside it."""
    events = parse_instruction_events(list(instructions) if instructions else None) or []
    hooks = block["hooks"]
    marker = HOOK_ENV + _baked_rmx(refmatrix_root, "focus hook --event compact-marker")
    if "PreCompact" in events:
        hooks.setdefault("PreCompact", []).append(
            {"hooks": [{"type": "command", "command": marker}]})
    if "SessionStart" in events:
        hooks.setdefault("SessionStart", []).append(
            {"matcher": "compact|clear", "hooks": [{"type": "command", "command": marker}]})
    if "InstructionsLoaded" in events:
        hooks.setdefault("InstructionsLoaded", []).append(
            {"hooks": [{"type": "command",
                        "command": HOOK_ENV + _baked_rmx(refmatrix_root, "rules loaded")}]})
    # The SessionStart report is not rendered here (bsd-0900 B1): `_add_failure_report_entry`
    # renders it after every producer, whenever one counts (bsd-i1b3 r1 B3's "whenever counting
    # is on", widened to the producers no option turns on).
    tool_events = [ev for ev in ("PreToolUse", "PostToolUse") if ev in events]
    if tool_events:
        from refmatrix import instructions as instructions_mod
        landing = instructions_mod.delivery_events(Path(refmatrix_root).parent)
        # L314 (5): the PostToolUse entry is narrowed to the tools its units bind (the
        # packaged checks bind Bash), so other tool calls never start its bash. PreToolUse
        # keeps no matcher (task-I1.b3 D1: the prefilter decides).
        matchers = instructions_mod.delivery_matchers(Path(refmatrix_root).parent) or {}
        for ev in tool_events:
            # task 1m D8: the PreToolUse entry is the agent run limits step's, so it renders
            # whenever the option lists PreToolUse, whether or not a unit lands on it
            if ev != "PreToolUse" and landing is not None and ev not in landing:
                continue
            entry: dict = {"hooks": [{"type": "command",
                                      "command": _dispatch_cmd(refmatrix_root, ev),
                                      "timeout": instructions_mod.DISPATCH_TIMEOUT_S}]}
            if ev == "PostToolUse" and matchers.get(ev):
                entry = {"matcher": matchers[ev], **entry}
            hooks.setdefault(ev, []).append(entry)


def _fire_rmx(refmatrix_root: Path, event: str) -> str:
    """`rmx rules fire --event <event>` on THIS store (`REFMATRIX_ROOT` baked for that one
    `rmx`, as `_baked_rmx` does; the exit is `_counted`'s to map)."""
    return f"REFMATRIX_ROOT='{Path(refmatrix_root)}' rmx rules fire --event {event}"


def _report_cmd(refmatrix_root: Path) -> str:
    """The dispatcher's SessionStart entry (task-I1.b3 #d8, #d9): one line when `rmx` is not
    on PATH (nothing else can say it: every rmx hook of the session fails the same way), else
    the once-per-count failure report, itself counted."""
    return (HOOK_ENV
            + "if ! command -v rmx >/dev/null 2>&1; then echo \"rmx rules: rmx is not on PATH, "
            "so the instruction dispatcher and every rmx hook cannot run "
            "(PATH=$PATH)\"; exit 0; fi; "
            + _counted(_fire_rmx(refmatrix_root, "SessionStart"), refmatrix_root,
                       hook="rules fire SessionStart", kind="dispatcher"))


def _dispatch_cmd(refmatrix_root: Path, event: str) -> str:
    """The tool event's dispatcher command (task-I1.b3 #d2). bash reads the event's ERE from
    the sidecar (`instructions.SIDECAR_REL`, beside the compiled table) with builtins only and
    tests the raw envelope: on a definite no-match it exits 0 having started no process (the
    `cat` that reads stdin aside: b0 measured this form). A missing or unreadable sidecar, an
    event line with no pattern (a bind with no prefilter), or a match goes to Python, which
    decides and counts a missing sidecar. `[[ =~ ]]` exits 2 on a bad pattern: that is not a
    miss either. Through `_counted`: every failure ends at exit 0, counted."""
    from refmatrix.instructions import SIDECAR_REL
    side = Path(refmatrix_root).parent / SIDECAR_REL
    return (HOOK_ENV
            + f"J=$(cat); P=; G=0; F='{side}'; "
            "if [ -r \"$F\" ]; then while IFS=$'\\t' read -r e p; do "
            f"if [ \"$e\" = {event} ]; then P=$p; G=1; break; fi; done < \"$F\"; fi; "
            "if [ $G = 1 ] && [ -n \"$P\" ]; then [[ $J =~ $P ]]; "
            "if [ $? -eq 1 ]; then exit 0; fi; fi; "
            + _counted(f"printf '%s' \"$J\" | {_fire_rmx(refmatrix_root, event)}",
                       refmatrix_root, hook=f"rules fire {event}", kind="dispatcher"))


def _optional_project_hook(script: str) -> str:
    """THE rendering of an optional project hook under `.claude/hooks/`.

    Exit status = the script's own status when it is present and executable,
    0 when it is absent. bug-118 (ch-bsd plan-16/22 r8, 2026-10-15): the
    generator used `[ -x P ] && P || true`, whose `|| true` turned the enforce
    hooks' blocking `exit 2` into 0, so `enforce-test-to-file.sh` and
    `enforce-rmx-grep.sh` never blocked. No stderr redirect either: a gate's
    message is the point of the gate. Every site routes through here;
    `tests/test_bug118_optional_hook_exit.py` AST-checks for a second
    rendering.
    """
    path = f'"$CLAUDE_PROJECT_DIR/.claude/hooks/{script}"'
    return f"if [ -x {path} ]; then {path}; fi"


def _add_enforce_entries(block: dict, project_root: "Path | None",
                         enforce: "bool | None") -> None:
    if enforce is False or (enforce is None and project_root is None):
        return
    hd = (Path(project_root) / ".claude" / "hooks") if project_root else None
    p20 = (Path(project_root) / ".claude" / "p20-0") if project_root else None

    def want(rel: Path | None) -> bool:
        if enforce is True:
            return True                      # forced: emit whether or not the script is on disk yet
        return bool(rel is not None and rel.exists())

    pre = [{"type": "command", "command": _optional_project_hook(n)}
           for n in ("enforce-test-to-file.sh", "enforce-rmx-grep.sh")
           if want(hd / n if hd else None)]
    if pre:
        block["hooks"].setdefault("PreToolUse", []).append(
            {"matcher": "Bash", "hooks": pre})
    if want(hd / "adr-gate.sh" if hd else None):
        block["hooks"].setdefault("PostToolUse", []).append({
            "matcher": "Edit|Write|MultiEdit|NotebookEdit",
            "hooks": [{"type": "command", "command": _optional_project_hook("adr-gate.sh")}],
        })
    if want(p20 / "compile_guardrails.py" if p20 else None):
        # The compiler seeds guardrail memories through the bridge — a memory
        # path, so its exit and stderr reach the session. It used to run
        # behind `>/dev/null 2>&1 || true`, which hid `No such command
        # 'sync-disk'` in nine projects (bsd-plan5-r2 #b-2-r2). A plain `if`
        # keeps the hook at exit 0 when a project has no p20-0 dir.
        block["hooks"].setdefault("SessionStart", []).append({
            "matcher": "startup|resume|clear",
            "hooks": [{"type": "command", "command":
                       'if [ -d "$CLAUDE_PROJECT_DIR/.claude/p20-0" ] && command -v rmx >/dev/null 2>&1; '
                       'then python3 "$CLAUDE_PROJECT_DIR/.claude/p20-0/compile_guardrails.py"; fi'}],
        })


def install(
    project_root: Path,
    refmatrix_root: Path,
    git: bool = True,
    claude: bool = True,
    briefing: bool = True,
    scope: str = "project",
    apply: bool = False,
    force: bool = False,
    memory_hooks: bool = True,
    agent_env: bool = True,
    search: bool = True,
    primer: bool = True,
    scan_prompt: bool = True,
    composite_every: "int | None" = 3,
    precompact_checkpoint: bool = True,
    stop_promote: bool = True,
    resume_focus: "int | None" = 15,
    enforce: "bool | None" = None,
    instructions: "list[str] | None" = None,
    roster: "str | None" = None,
    commit_msg: "bool | None" = None,
    mod_guard: "list[str] | None" = None,
    primer_context: "bool | None" = None,
) -> list[str]:
    """Return a list of human-readable plan lines. Performs writes if apply=True.

    `roster` (task-H1.c D1): `all`, `none` or comma-separated agent and command names, recorded
    in `.claude/rmx-hooks.json`; None keeps the recorded one. A project with a roster is
    COMPOSED (`compose.render`): its agents, commands, selected packs, overlay skills and
    compiled file are one render, written here and recorded with the detected stacks. One with
    none renders as I1.b1 left it. Every refusal (an unknown name, a failed stack detection, a
    preload list over budget, a local pack-shaped name, a refused unit) is raised before any
    file is written.

    `instructions` (task-I1.b #c-flag, task-I1.b2 #d10): the events whose instruction entries
    are rendered. None KEEPS the value recorded in `.claude/rmx-hooks.json` (a plain `--apply`
    never drops it); a list, empty included, replaces it. It is recorded only when non-empty,
    so a project that never enabled it keeps a flags file without the key.

    `mod_guard` (task 24.6 R7, d9): the stand-down classes (`MOD_CLASSES`) whose moved entries
    carry `MOD_GUARD`. None KEEPS the recorded value (a plain `--apply` never drops it); a list,
    empty included, replaces it; recorded only when non-empty. The user's go writes it (an
    install window), so exactly one transport carries a class.

    `primer_context` (bug-740, L625): the SessionStart entry that prints the primer. None KEEPS
    the recorded value; with none recorded it is decided from the project's root `CLAUDE.md`
    (`primer_import`): the `@.refmatrix/PRIMER.md` line turns it on, its absence off (a project
    that never imported the primer does not start getting one). Always recorded. A `CLAUDE.md`
    that holds the line loses it on `--apply`, whatever the flag, backed up first
    (`_remove_primer_import`); `--check` names it as drift.

    `commit_msg` (bug-441, window 2's install step): render the blocking `commit-msg` git hook
    where a check is compiled and `instructions` is on. None KEEPS the recorded value (default
    off: a window-1 checkout has no such hook, and `--apply` removes a generated one); it is
    recorded only when on.

    At project scope the instruction units are compiled FIRST (task-I1.b1 #d3): a refused
    unit raises `instructions.CompileRefused` before any file is written, so a bad unit never
    leaves a half-installed project (settings.json and the compiled file stay as they were)."""
    out: list[str] = []
    project_root = project_root.resolve()
    hook_opts = dict(composite_every=composite_every,
                     precompact_checkpoint=precompact_checkpoint,
                     stop_promote=stop_promote, resume_focus=resume_focus,
                     enforce=enforce)
    if instructions is None and scope == "project":
        instructions = recorded_instructions(project_root)
    instructions = parse_instruction_events(instructions) or None
    if commit_msg is None and scope == "project":
        commit_msg = recorded_commit_msg(project_root)
    guard_given = mod_guard is not None
    if mod_guard is None and scope == "project":
        mod_guard = recorded_mod_guard(project_root)
    mod_guard = parse_mod_guard(mod_guard) or None
    if apply and guard_given and claude and scope == "project":
        # bug-562 (A2): the flag and the guarded entries land together or not at all.
        why = _claude_settings_skip(project_root, force=force)
        if why is not None:
            raise ModGuardRefused(
                f"--mod-guard {','.join(mod_guard or []) or 'none'}: {why}, so the shell entries "
                f"would stay as they are while the flag records the classes and the mod works "
                f"them (every event of a class twice); nothing written. Pass --force to replace "
                f"the rmx entries with the guarded ones.")
    if mod_guard:
        hook_opts["mod_guard"] = list(mod_guard)
    # bug-740 (L625): read before any write, so an unreadable CLAUDE.md refuses the install
    primer_md = primer_import(project_root) if scope == "project" else None
    if primer_context is None and scope == "project":
        primer_context = recorded_primer_context(project_root)
        if primer_context is None:
            primer_context = bool(primer_md and primer_md[1])
    hook_opts["primer_context"] = bool(primer_context)
    # The line goes only with the settings write that carries the entry replacing it, decided
    # BEFORE that write (after it, the file holds rmx hooks and a plain --apply would read as
    # skipped). None: no import line, or not this project's claude install.
    import_skip: "str | None" = None
    drop_import = bool(scope == "project" and claude and primer_md and primer_md[1])
    if drop_import:
        import_skip = _claude_settings_skip(project_root, force=force)
    artifacts = None
    composed = None
    if scope == "project":
        from refmatrix import compose
        comp = compose.load(project_root, roster)
        if comp is None:
            artifacts = render_artifacts(project_root, instructions or ())
            if apply:
                compose.preflight(project_root, artifacts, artifact_kinds(artifacts),
                                  force=force)
        else:
            composed = compose.render(project_root, comp, option=instructions or ())
            if drop_import and import_skip is None and compose.CLAUDE_MD in composed.files:
                # the practice stance region's render keeps every other byte of CLAUDE.md,
                # the import line too: render it without the line, or the composed write after
                # `_remove_primer_import` would put it back
                composed.files[compose.CLAUDE_MD] = strip_primer_import(
                    composed.files[compose.CLAUDE_MD])
            if apply:
                # bsd-h1c1 r1 M2: refuse an unreadable or unwritable target before the git
                # hooks and settings.json are written, not after
                compose.preflight(project_root, composed.files, composed.kinds, force=force,
                                  orphans=composed.orphans)

    want_msg = False
    if git:
        # bug-408 (H1.c3 AC-23..25): the compiled bytes of THIS project's kind; the composed
        # path's were never read (`artifacts` is None there), so no composed project got a
        # commit-msg hook
        want_msg = wants_commit_msg(project_root, instructions,
                                    compiled_of(artifacts, composed), commit_msg)
    if apply:
        # task-H1.c D8: the git hooks and the briefing are checked and backed up with the
        # artifacts above, before any file is written, so a failed backup replaces nothing
        from refmatrix import compose
        compose.preflight_targets(
            project_root,
            (git_hook_targets(project_root, want_msg) if git else [])
            + ([briefing_target(project_root, refmatrix_root)] if briefing else [])
            # bsd-h1c2 r1 B2 (bug-392): the user-level pair with every other target
            + (compose.user_level_targets(composed.user_commands)
               if composed is not None else [])
            # bug-740: the CLAUDE.md that loses its primer import line
            + ([primer_import_target(project_root, primer_md)]
               if drop_import and import_skip is None else []),
            force=force,
            # bsd-0900 r1 B2 (bug-406): the marked hooks the render drops, with the rest
            orphans=git_hook_orphans(project_root, want_msg) if git else None)
    if apply and scope == "project":
        # bug-261: an existing store dir that lacks its own `.gitignore` gets one; a differing
        # one is left and said (`rmx init` reaches here too, after it made the file)
        from refmatrix.store import ensure_store_gitignore
        _gi_state, _gi_line = ensure_store_gitignore(refmatrix_root)
        if _gi_line:
            out.append(_gi_line)
    if git:
        out.extend(_install_git_hooks(project_root, apply=apply, force=force,
                                      commit_msg=want_msg))
    if claude:
        out.extend(_install_claude_hooks(project_root, refmatrix_root,
                                         scope=scope, apply=apply, force=force,
                                         primer=primer, scan_prompt=scan_prompt,
                                         memory_hooks=memory_hooks,
                                         instructions=instructions, **hook_opts))
        if drop_import:
            out.extend(_remove_primer_import(project_root, primer_md, apply=apply,
                                             force=force, skip=import_skip))
    elif scope == "project":
        # --no-claude means "no rmx block is managed here": a block a
        # previous apply wrote is reaped, so --check is clean and the
        # operator has a route back without hand-editing (bsd-plan2-r3
        # #m-7). The search hooks re-add their entries below when on.
        out.extend(_reap_claude_hooks(project_root, apply=apply))
    if agent_env:
        out.extend(_install_agent_env(project_root, scope=scope,
                                      apply=apply, force=force))
    if search:
        from refmatrix.search_hooks import install_search_hooks
        out.extend(install_search_hooks(project_root, scope=scope,
                                        apply=apply, force=force))
    if briefing:
        out.extend(_install_briefing(project_root, refmatrix_root,
                                     apply=apply, force=force))
    if composed is not None:
        out.extend(_install_composed(project_root, composed, apply=apply, force=force))
        from rich.markup import escape

        from refmatrix import practices as practices_mod
        if composed.layers.practice is not None:
            out += [escape(ln.strip()) for ln in composed.layers.practice.lines(composed=True)]
        if not composed.comp.practices:
            block = (render_managed(project_root, dict(
                claude=claude, memory_hooks=memory_hooks, primer=primer,
                scan_prompt=scan_prompt, search=search, **hook_opts,
                **({"instructions": list(instructions)} if instructions else {})))["hooks"]
                if scope == "project" else {})
            if not practices_mod.announced(block):
                out.append(escape(practices_mod.practice_line("not-announced").strip()))
    elif artifacts is not None:
        out.append(compose.install_line("roster-none", flags=FLAGS_FILE))
        out.extend(_install_artifacts(project_root, artifacts, apply=apply, force=force))
    if apply and scope == "project":
        record_flags(project_root, dict(claude=claude, memory_hooks=memory_hooks,
                                        primer=primer, scan_prompt=scan_prompt,
                                        search=search, **hook_opts,
                                        **({"instructions": list(instructions)}
                                           if instructions else {}),
                                        **({"commit_msg": True} if commit_msg else {})),
                     composition=composed.record() if composed is not None else None)
        out.append(f"[green]write[/] {project_root / '.claude' / 'rmx-hooks.json'} (flags)")
    if not apply:
        out.append("[dim]dry-run — pass --apply to write[/]")
    return out


FLAGS_FILE = Path(".claude") / "rmx-hooks.json"


def record_flags(project_root: Path, flags: "dict | None",
                 composition: "dict | None" = None) -> Path:
    """Persist the generator flags so `--check` re-renders the same block.

    task-H1.c D1 (bug-measured `#m-flags`: the file was rewritten whole from the CLI options,
    so a hand-set key did not survive an `--apply`). `composition` is the three D1 keys of a
    composed project (`compose.record_keys`: the project's own lines as recorded, the detection
    rewritten). Without one the project is not composed: no D1 key is added (RED's trap T9), and
    the project's own lines already in the file (`practices`, `stacks.include`,
    `stacks.exclude`) are kept. `flags` None keeps the recorded flags (`rmx init --no-hooks`
    composes without installing hooks)."""
    from refmatrix import __version__
    p = Path(project_root) / FLAGS_FILE
    old: dict = {}
    if p.exists():
        # compose.load / recorded_instructions refused an unreadable file before any write,
        # so this read only fails on a race; it raises rather than drop the project's lines
        old = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(old, dict):
            raise ValueError(f"{p}: not a JSON object")
    doc: dict = {"version": __version__}
    if flags is not None:
        doc["flags"] = flags
    elif "flags" in old:
        doc["flags"] = old["flags"]
    if composition is not None:
        doc.update(composition)
    else:
        if "practices" in old:
            doc["practices"] = old["practices"]
        st = old.get("stacks")
        own = {k: st[k] for k in ("include", "exclude") if k in st} if isinstance(st, dict) else {}
        if own:
            doc["stacks"] = own
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=2) + "\n")
    return p


def install_composition(project_root: Path, *, roster: "str | None", apply: bool = True,
                        force: bool = False) -> list[str]:
    """The composition alone, with no hook written: `rmx init --no-hooks` (agents on). The
    same render and writer as `install`; the recorded flags are kept."""
    from refmatrix import compose
    project_root = Path(project_root).resolve()
    comp = compose.load(project_root, roster)
    if comp is None:
        return [compose.install_line("roster-none", flags=FLAGS_FILE)]
    composed = compose.render(project_root, comp)
    out = _install_composed(project_root, composed, apply=apply, force=force)
    if apply:
        record_flags(project_root, None, composition=composed.record())
        out.append(f"[green]write[/] {project_root / FLAGS_FILE} (composition)")
    return out


def _install_composed(project_root: Path, composed, *, apply: bool, force: bool) -> list[str]:
    """Write a composed project's render (`compose.write_files`) and its rostered user-level
    commands; the composition summary and every detection line first."""
    from rich.markup import escape

    from refmatrix import compose
    out = [f"composition: {escape(compose.summary(composed.comp))}"]
    out += [escape(ln) for ln in composed.notes]
    targets = compose.user_level_targets(composed.user_commands)
    if apply:
        # bsd-h1c2 r1 B2 (bug-392): the project's files, the orphans and the user-level pair are
        # checked and backed up together before any of them is written (`rmx init --no-hooks`
        # reaches this with no earlier preflight)
        root = Path(project_root)
        compose.preflight_targets(
            root, [(rel, root / rel, data, composed.kinds.get(rel, "packaged"))
                   for rel, data in composed.files.items()] + targets,
            force=force, orphans=composed.orphans, versions=compose.Versions())
    out += compose.write_files(project_root, composed.files, composed.kinds, apply=apply,
                               force=force, orphans=composed.orphans)
    out += _remove_stale_sidecar(project_root, composed.files, apply=apply)
    for shown, target, data, kind, bdir in targets:
        # bsd-h1c2 r1 B2 (bug-392): through the preflight and `place`, the one writer
        out.append(compose.place(project_root, shown, target, data, kind, apply=apply,
                                 force=force, backup_dir=bdir))
        name = target.name
        local = Path(project_root) / ".claude" / "commands" / name
        if local.exists():
            out.append(f"[yellow]warn[/] {local} is a project-local copy of the user-level "
                       f"/{name[:-3]} ({target}); remove it so the command is defined once")
    return out


def recorded_instructions(project_root: Path) -> "list[str] | None":
    """The `instructions` value recorded in `.claude/rmx-hooks.json`, or None when the file
    or the key is absent. A flags file that exists and cannot be read raises `ValueError`
    naming it: a plain `--apply` must keep the recorded value (task-I1.b #c-flag), so it
    cannot guess one."""
    fp = Path(project_root) / FLAGS_FILE
    if not fp.exists():
        return None
    try:
        flags = json.loads(fp.read_text()).get("flags") or {}
    except (OSError, ValueError, AttributeError) as e:
        raise ValueError(f"{fp}: cannot read the recorded `instructions` option "
                         f"({type(e).__name__}: {e}); pass --instructions to set it") from e
    return parse_instruction_events(flags.get("instructions"))


def sidecar_events(project_root: Path, instructions: "list[str] | tuple[str, ...] | None" = None
                   ) -> "list[str]":
    """The events the prefilter sidecar is rendered for (task 1m D8): `instructions` (the option
    an install is applying) when given, else the one recorded in `.claude/rmx-hooks.json`; empty
    when none. A recorded flags file that cannot be read raises `ValueError` naming it, as
    `recorded_instructions` does: the install and `--check` legs say it."""
    if instructions is not None:
        return parse_instruction_events(list(instructions)) or []
    return recorded_instructions(project_root) or []


def _managed_entries(hooks: dict) -> "set[tuple[str, str, str]]":
    out = set()
    for event, blocks in (hooks or {}).items():
        for blk in blocks:
            for h in blk.get("hooks", []):
                cmd = h.get("command") or ""
                if _is_rmx_hook(cmd):
                    out.add((event, blk.get("matcher") or "", cmd))
    return out


def _entry_multiset(hooks: dict):
    """(managed Counter of (event, matcher, full-entry-json), unmanaged list).
    Full entry JSON so a `timeout` edit or an extra key is drift; a Counter
    so a duplicated block is drift (bsd-plan2 #s-4)."""
    from collections import Counter
    managed: Counter = Counter()
    unmanaged: list = []
    for event, blocks in (hooks or {}).items():
        for blk in blocks:
            for h in blk.get("hooks", []):
                cmd = h.get("command") or ""
                key = (event, blk.get("matcher") or "",
                       json.dumps(h, sort_keys=True))
                if _is_rmx_hook(cmd):
                    managed[key] += 1
                else:
                    unmanaged.append((event, blk.get("matcher") or "", cmd))
    return managed, unmanaged


def render_managed(project_root: Path, flags: dict) -> dict:
    """The full rmx-managed hook set for a project under `flags`: the Claude
    block plus the search hooks when enabled. This is what `--check` compares
    against and what `--apply` writes."""
    project_root = Path(project_root)
    if flags.get("claude", True) is False:
        # --no-claude apply: no rmx block was written; only the search hooks
        # (when on) are managed. Rendering the full block here reported 17
        # lines of false drift (bsd-plan2-r2 #s-2).
        block: dict = {"hooks": {}}
        if flags.get("search", True):
            from refmatrix.search_hooks import search_hook_block
            for event, entries in search_hook_block()["hooks"].items():
                block["hooks"].setdefault(event, []).extend(entries)
        return block
    block = _claude_hook_block(
        project_root / ".refmatrix", primer=flags.get("primer", True),
        scan_prompt=flags.get("scan_prompt", HOOK_FLAG_DEFAULTS["scan_prompt"]),
        memory_hooks=flags.get("memory_hooks", HOOK_FLAG_DEFAULTS["memory_hooks"]),
        composite_every=flags.get("composite_every", HOOK_FLAG_DEFAULTS["composite_every"]),
        precompact_checkpoint=flags.get("precompact_checkpoint", True),
        stop_promote=flags.get("stop_promote", HOOK_FLAG_DEFAULTS["stop_promote"]),
        resume_focus=flags.get("resume_focus", 15),
        enforce=flags.get("enforce"),
        project_root=project_root,
        instructions=flags.get("instructions"),
        mod_guard=flags.get("mod_guard"),
        primer_context=flags.get("primer_context", HOOK_FLAG_DEFAULTS["primer_context"]),
    )
    if flags.get("search", True):
        from refmatrix.search_hooks import search_hook_block
        for event, entries in search_hook_block()["hooks"].items():
            block["hooks"].setdefault(event, []).extend(entries)
    return block


def installed_root(project_root: Path) -> "Path | None":
    """Which checkout `.claude/settings.json`'s hook commands were rendered
    for, or None when nothing in them names a tree.

    The rendered commands carry ABSOLUTE paths (`rmx primer --out
    '<root>/.refmatrix/PRIMER.md'`), and `settings.json` is committed — so a
    second checkout of the same sha holds hooks that belong to the FIRST one.
    Without this, `check()` reported that as drift and the suite failed 42
    tests in a detached worktree at the very commit under test, which is how a
    commit's suite result stopped being reproducible from its sha
    (bug-054 / ch-bsd #m-5)."""
    settings = Path(project_root) / ".claude" / "settings.json"
    if not settings.exists():
        return None
    try:
        blob = json.loads(settings.read_text())
    except json.JSONDecodeError:
        return None
    marker = "/.refmatrix/"
    for entries in (blob.get("hooks") or {}).values():
        for entry in entries or []:
            for hook in entry.get("hooks") or []:
                cmd = hook.get("command") or ""
                idx = cmd.find(marker)
                if idx <= 0:
                    continue
                head = cmd[:idx]
                # Back up to the start of the path: the quote that opened it,
                # or the whitespace before it.
                cut = max(head.rfind("'"), head.rfind('"'), head.rfind(" "))
                root = head[cut + 1:]
                if root.startswith("/"):
                    return Path(root)
    return None


def check(project_root: Path) -> "tuple[bool, str]":
    """Does `.claude/settings.json` carry exactly the rmx-managed hooks this
    version generates under the recorded flags? Returns (ok, diff). The
    diff lists `- event/matcher: cmd` for installed-only and `+ …` for
    generated-only entries.

    The settings leg only: its text is pinned line for line (bug-170's comparison in
    `tests/test_repo_hooks_in_sync.py` reads every non-`?` line as drift). `check_all` adds the
    instruction-artifact legs and is what `rmx install-hooks --check` runs (task-I1.b1)."""
    project_root = Path(project_root)
    fp = project_root / FLAGS_FILE
    if not fp.exists():
        from refmatrix import compose
        return False, compose.install_line("no-flags", rel=str(fp))
    try:
        flags = json.loads(fp.read_text()).get("flags") or {}
    except json.JSONDecodeError as e:
        return False, f"{fp}: invalid JSON ({e})"
    settings = project_root / ".claude" / "settings.json"
    installed: dict = {}
    if settings.exists():
        try:
            installed = json.loads(settings.read_text()).get("hooks") or {}
        except json.JSONDecodeError as e:
            return False, f"{settings}: invalid JSON ({e})"
    have, foreign = _entry_multiset(installed)
    try:
        want, _ = _entry_multiset(render_managed(project_root, flags)["hooks"])
    except ValueError as e:             # a recorded `instructions` naming an unknown event
        return False, f"{fp}: {e}"
    lines: list = []
    # Say WHOSE hooks these are before printing a path-rebased diff. In a
    # second checkout of the same commit every rendered command differs only
    # by its absolute prefix, and calling that "drift" sent a reader hunting
    # for a hand-edit that does not exist (bug-054).
    owner = installed_root(project_root)
    if owner is not None and owner != Path(project_root).resolve():
        lines.append(
            f"! these hooks were generated for another checkout ({owner}); "
            f"this tree is {Path(project_root).resolve()} — the entries below "
            "differ by path prefix, not by content"
        )
    for key in sorted(set(have) | set(want)):
        h, w = have.get(key, 0), want.get(key, 0)
        ev, m, entry = key
        if h > w:
            tag = "duplicate " if w else ""
            lines += [f"- {tag}{ev}/{m}: {entry}"] * (h - w)
        elif w > h:
            lines += [f"+ {ev}/{m}: {entry}"] * (w - h)
    # The three ~/.claude/hooks scripts are the second author of runtime
    # behaviour (the grep rewrite, the Grep-tool teach); an edited one is
    # drift too.
    if flags.get("search", True):
        from refmatrix.search_hooks import hooks_dir, render_scripts
        # A flags file written before 2026-11-18 may still carry `wrappers`
        # (the install-time paths the rewriter no longer bakes). It is not
        # read: the render takes no paths, so the key cannot cause drift
        # (task T0.4 R4.3).
        for name, content in render_scripts().items():
            on_disk = hooks_dir() / name
            if not on_disk.exists() or on_disk.read_text() != content:
                lines.append(f"- script {name} differs from the generator's "
                             f"render (rmx install-hooks --apply --force)")
    ok = not lines
    # Foreign hooks are listed, never failed: they survive --force by design,
    # but the operator should see the second author.
    info = [f"? {ev}/{m}: {c}" for ev, m, c in foreign]
    return ok, "\n".join(lines + info)


# ---- instruction artifacts (task-I1.b1, ADR-0007 #installed-equals-generated, bug-209) -------
#
# Until I1.b1 `--check` compared only the settings hook block, so a hand-edited rule, a stale
# compiled table or a git hook that kept the refmatrix marker over another body (the pre-26.2
# silent `|| true` one, bug-209) read as "in sync". Every installed file is now one of three
# classes: generated (equal to its render), drift (a template name whose content differs:
# shown as a diff) or local (a name the template does not have: listed, its fixtures run).
# Drift fails for rules, skills, the compiled file and the git hooks; agent and command drift
# is printed and never fails until H1.c adds backup-before-replace (task-I1.b1 #agents-leg).
# task-H1.c2 (D7, D8): drift is two classes, told apart by `templates/VERSIONS.json`: `stale`
# (an older release's copy: `--apply` replaces it) and `local edit` (no release's: `--force`
# backs it up first), and `out of sync` names a copy whose generated parts alone differ. Rules
# and skills are classed so in every project, agents and commands in a composed one; an
# uncomposed project's agents and commands are still printed only. None of these legs calls
# the daemon or opens the store.

GIT_HOOK_MARKER_RE = re.compile(r"(?m)^# refmatrix:")
_DIFF_MAX_LINES = 80

# bsd-0900 r1 B2 (bug-406) and bug-400, 2026-11-30: every line `_check_git_hooks` prints, by
# class. A line that names a command names the one that fixes its state (PATTERN
# hint-route-not-followed, #class-fix): `tests/test_hooks_reproducible.py`
# `test_every_git_hook_hint_works` plants each class in both project kinds, follows the printed
# route literally and asserts the line turns current, so a class added here cannot skip it;
# `test_git_hook_lines_go_through_the_table` fails a line printed around this table.
GIT_HOOK_LINES: "dict[str, str]" = {
    "no-git": "  git hooks: no .git directory here, none compared",
    "no-hooks-dir": "  git hooks: no .git/hooks directory, none compared",
    "generated": "  generated {rel}",
    "unreadable": "  unreadable {rel}: cannot read it ({err}), so it cannot be compared",
    "local": "  local     {rel} (no refmatrix marker; not compared)",
    "local-edit": ("  local edit {rel}: not refmatrix's hook (no refmatrix marker), so "
                   "refmatrix's {name} never runs here; `rmx install-hooks --apply --force` "
                   "backs it up, then replaces it"),
    "not-rendered": ("  drift     {rel}: a generated commit-msg hook, and this project compiles "
                     "no check, has the instructions option off or the commit_msg option off "
                     "(window 1; `rmx install-hooks --apply` "
                     "removes it)"),
    "not-rendered-edited": ("  drift     {rel}: an edited generated commit-msg hook, and this "
                            "project compiles no check, has the instructions option off or the "
                            "commit_msg option off (window 1; `rmx install-hooks --apply "
                            "--force` backs it up, then removes "
                            "it)"),
    "unrendered-name": ("  drift     {rel}: carries the refmatrix marker, but this version "
                        "renders no such hook; `rmx install-hooks --apply --force` backs it "
                        "up, then removes it"),
    "differs": ("  drift     {rel} differs from the generated hook (`rmx install-hooks --apply "
                "--force`):"),
    "missing": ("  missing   {rel}: a check is compiled and the instructions and commit_msg "
                "options are on; run `rmx install-hooks --apply`"),
}
GIT_HOOK_CLASSES = tuple(GIT_HOOK_LINES)


def _git_hook_line(cls: str, **fields: str) -> str:
    """The `--check` line of git-hook class `cls` (GIT_HOOK_LINES), its fields filled."""
    return GIT_HOOK_LINES[cls].format(**fields)


def render_artifacts(project_root: Path, option: "list[str] | tuple[str, ...] | None" = None
                     ) -> "dict[str, bytes]":
    """{project-relative path: bytes} of every instruction artifact `--apply` writes: the
    packaged rules and skills, and `.claude/rmx-instructions.json` compiled from both layers.
    Raises `instructions.CompileRefused` (nothing is rendered) on a bad unit.

    task-H1.c D3: in a composed project (a recorded `roster`) it is `compose.render`'s files:
    the rostered agents and commands, the selected packs and the rostered roles' cells, the
    overlay skills and the compiled file (`install` calls `compose.render` itself, for the
    orphans and the detection lines that go with them).

    task 1m D8: `option` is the `instructions` option the render is for (the recorded one when
    None); the sidecar's PreToolUse line exists only when it lists PreToolUse."""
    from refmatrix import compose, instructions
    events = sidecar_events(project_root, option)
    comp = compose.load(project_root)
    if comp is not None:
        return dict(compose.render(project_root, comp, option=events).files)
    layers = instructions.load_layers(project_root)
    # task-H1.c D7: every installed copy carries the stamp of the release that wrote it
    out = {pf.installed: instructions.stamp_bytes(pf.data) for pf in layers.packaged
           if pf.installs}
    out[instructions.COMPILED_REL] = instructions.compile_layers(layers)
    # task-I1.b3 #d2: the dispatcher's prefilter sidecar, rendered from the same compile; only
    # when some unit delivers on a tool event (no file in a project with nothing to dispatch).
    side = instructions.render_sidecar(out[instructions.COMPILED_REL], events)
    if side is not None:
        out[instructions.SIDECAR_REL] = side
    return out


def _install_artifacts(project_root: Path, artifacts: "dict[str, bytes]", *, apply: bool,
                       force: bool) -> list[str]:
    """Write the rendered artifacts of a project that is not composed, through the one writer
    (`compose.write_files`, task-H1.c D3). The compiled file and the prefilter sidecar are
    wholly generated, so they are always rewritten when their bytes differ; a packaged rule or
    skill that exists with other content is replaced only under `--force`, like every other
    installed file. A project whose layers hold no unit gets no compiled file (bsd-i1b1 r1
    #s-1, lead ruling (a): no new file in a consumer repo that has no units); one it already
    holds is kept current. A sidecar the render no longer has is removed (task-I1.b3 #d2)."""
    from refmatrix import compose
    out = compose.write_files(Path(project_root), artifacts, artifact_kinds(artifacts),
                              apply=apply, force=force)
    return out + _remove_stale_sidecar(project_root, artifacts, apply=apply)


def artifact_kinds(artifacts: "dict[str, bytes]") -> "dict[str, str]":
    """The writer's kind of each uncomposed artifact: the compiled table, the generated
    sidecar, else a packaged rule or skill."""
    from refmatrix import instructions
    return {rel: ("compiled" if rel == instructions.COMPILED_REL
                  else "generated" if rel == instructions.SIDECAR_REL else "packaged")
            for rel in artifacts}


def _remove_stale_sidecar(project_root: Path, artifacts: "dict[str, bytes]", *,
                          apply: bool) -> list[str]:
    """The sidecar is wholly generated: one the render no longer has (no unit delivers on a
    tool event any more) is removed, or the dispatcher would keep reading a stale pattern
    (task-I1.b3 #d2). Both install paths (composed and not) call this."""
    from refmatrix import instructions
    side = Path(project_root) / instructions.SIDECAR_REL
    if instructions.SIDECAR_REL in artifacts or not side.exists():
        return []
    if apply:
        side.unlink()
    return [f"[green]remove[/] {side} (no unit delivers on a tool event)"]


def _diff_lines(rel: str, want: str, have: str) -> list[str]:
    import difflib
    diff = list(difflib.unified_diff(want.splitlines(), have.splitlines(),
                                     fromfile=f"{rel} (template)", tofile=f"{rel} (installed)",
                                     lineterm=""))
    shown = [f"      {ln}" for ln in diff[:_DIFF_MAX_LINES]]
    if len(diff) > _DIFF_MAX_LINES:
        shown.append(f"      … {len(diff) - _DIFF_MAX_LINES} more diff lines not shown")
    return shown


def _read_text(path: Path) -> "tuple[str | None, str | None]":
    """(text, None) or (None, why it could not be read)."""
    try:
        return path.read_bytes().decode("utf-8", errors="replace"), None
    except OSError as e:
        return None, f"{type(e).__name__}: {e.strerror or e}"


def _check_git_hooks(project_root: Path,
                     commit_msg: bool = False) -> "tuple[bool, list[str]]":
    """bug-209: each `.git/hooks/<name>` that carries the refmatrix marker equals this
    version's `GENERATED_GIT_HOOKS[name]`; a hook without the marker is listed, never failed.
    task-I1.e D3: with `commit_msg` (the render has the hook) a missing `commit-msg` is drift
    (RED's trap 9, L304); without it a marked `commit-msg` is drift too (rendered for no
    check).

    bsd-0900 r1 B2 (bug-406) and bug-400, 2026-11-30: every line is a GIT_HOOK_LINES class, and
    the command it names is the one that fixes it: a marked hook the render does not hold is
    removed by the same orphan sweep `--apply` runs (`git_hook_orphans`), by plain `--apply`
    when it is the generated body, by `--apply --force` after a backup otherwise; a missing
    `commit-msg` is written by plain `--apply`. With `commit_msg` and no `.git/hooks`
    directory the missing hook is named too (it was `none compared`, exit 0)."""
    hooks_dir = Path(project_root) / ".git" / "hooks"
    if not (Path(project_root) / ".git").is_dir():
        return True, [_git_hook_line("no-git")]
    ok, lines = True, []
    if not hooks_dir.is_dir():
        lines.append(_git_hook_line("no-hooks-dir"))
        if commit_msg:
            ok = False
            lines.append(_git_hook_line("missing", rel=".git/hooks/commit-msg"))
        return ok, lines
    for p in sorted(hooks_dir.iterdir()):
        if not p.is_file() or p.name.endswith(".sample"):
            continue
        rel = f".git/hooks/{p.name}"
        text, err = _read_text(p)
        if text is None:
            ok = False
            lines.append(_git_hook_line("unreadable", rel=rel, err=err))
            continue
        if not GIT_HOOK_MARKER_RE.search(text):
            if p.name in GIT_HOOK_SCRIPTS or (p.name == "commit-msg" and commit_msg):
                # task-H1.c D8 (bsd-h1c2 r1 S4, bug-394): a project's own hook at a name
                # refmatrix writes is a local edit of refmatrix's hook: its hook never runs here
                ok = False
                lines.append(_git_hook_line("local-edit", rel=rel, name=p.name))
                continue
            lines.append(_git_hook_line("local", rel=rel))
            continue
        want = GENERATED_GIT_HOOKS.get(p.name)
        if p.name == "commit-msg" and not commit_msg:
            ok = False
            lines.append(_git_hook_line("not-rendered" if text == want
                                        else "not-rendered-edited", rel=rel))
        elif want is None:
            ok = False
            lines.append(_git_hook_line("unrendered-name", rel=rel))
        elif text != want:
            ok = False
            lines.append(_git_hook_line("differs", rel=rel))
            lines += _diff_lines(rel, want, text)
        else:
            lines.append(_git_hook_line("generated", rel=rel))
    if commit_msg and not (hooks_dir / "commit-msg").is_file():
        ok = False
        lines.append(_git_hook_line("missing", rel=".git/hooks/commit-msg"))
    return ok, lines


def _check_agents_and_commands(project_root: Path) -> list[str]:
    """Agents, project commands and the two user-level commands of an UNCOMPOSED project,
    classed and printed, never failed (task-I1.b1 #agents-leg; task-H1.c D8 classes agents and
    commands by release rows in a composed project only). A copy that differs from its template
    only by its generated parts (`id:`, `skills:`, the stamp) is generated (task-H1.a AC-2,
    task-H1.b D7, task-H1.c D7). The user-level pair: `compose.user_level_lines`."""
    from refmatrix import compose, init_agents
    lines: list[str] = []
    for kind in ("agents", "commands"):
        templates = init_agents.packaged_md(kind)
        d = Path(project_root) / ".claude" / kind
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            rel = f".claude/{kind}/{p.name}"
            text, err = _read_text(p)
            if text is None:
                lines.append(f"  unreadable {rel}: {err} (an uncomposed project: printed, "
                             "not failed)")
                continue
            if kind == "commands" and p.name in init_agents.USER_LEVEL_COMMANDS:
                lines.append(f"  drift     {rel}: a project copy of the user-level "
                             f"/{p.name[:-3]}; remove it so the command is defined once "
                             "(the project's own file: printed, never failed or removed)")
                continue
            want = templates.get(p.name)
            if want is None:
                lines.append(f"  local     {rel}")
                continue
            cls = init_agents.template_copy_class(text, want)
            if cls == "generated":
                lines.append(f"  generated {rel}")
            else:
                lines.append(compose.install_line("core-drift", rel=rel))
                lines += _diff_lines(rel, want, text)
    lines += compose.user_level_lines(init_agents.USER_LEVEL_COMMANDS, composed=False)
    return lines


def check_artifacts(project_root: Path) -> "tuple[bool, str]":
    """`_check_artifacts`, with a package whose release rows cannot be read (task-H1.c D7:
    `instructions.VersionsUnreadable`) reported as a refused line, exit 1, not a traceback."""
    from refmatrix import instructions
    try:
        return _check_artifacts(project_root)
    except instructions.VersionsUnreadable as e:
        # nothing was rendered, so no commit-msg is demanded (the refusal fails --check)
        _, git_lines = _check_git_hooks(project_root, commit_msg=False)
        return False, "\n".join(["instruction artifacts:", f"  refused   {e}"] + git_lines)


def _check_artifacts(project_root: Path) -> "tuple[bool, str]":
    """The artifact legs of `--check` (task-I1.b1 #d5): (ok, report). Fails on a refused
    unit, on drift in a packaged rule or skill (or one missing), on a compiled file that
    differs from a fresh compile, on a failed fixture of a local unit, and on a refmatrix git
    hook whose body differs; agents and commands are classed and printed only (D6). Reads
    files and runs `git` in temp directories for stateful fixtures; never the daemon."""
    from refmatrix import compose, instructions
    project_root = Path(project_root)
    try:
        comp = compose.load(project_root)
    except compose.ComposeAtHome as e:
        return False, "\n".join(["instruction artifacts:", f"  refused   {e}"])
    except compose.ComposeRefused as e:
        # nothing was rendered, so no commit-msg is demanded (the refusal fails --check)
        _, git_lines = _check_git_hooks(project_root, commit_msg=False)
        return False, "\n".join(["instruction artifacts:"]
                                + [f"  refused   {p}" for p in e.problems] + git_lines)
    try:
        recorded = recorded_instructions(project_root)
    except ValueError:
        recorded = None                 # `check` (the settings leg) names the unreadable file
    if comp is not None:
        # task-H1.c D3: a composed project's legs (agents and commands fail here, D1)
        rendered: dict = {}
        ok_c, lines_c = compose.check(project_root, comp, out=rendered,
                                      announce_hooks=_recorded_hooks(project_root))
        # bug-408: the composed render's compiled bytes decide the commit-msg hook, as they do
        # for `--apply` (one rule, `wants_commit_msg`, at every site)
        ok_git, git_lines = _check_git_hooks(
            project_root, commit_msg=wants_commit_msg(project_root, recorded,
                                                      rendered.get("compiled")))
        return ok_c and ok_git, "\n".join(["instruction artifacts:"] + lines_c + git_lines)
    ok = True
    lines = ["instruction artifacts:", compose.install_line("roster-none-check", flags=FLAGS_FILE)]
    layers = instructions.load_layers(project_root)
    compiled: "bytes | None" = None
    try:
        compiled = instructions.compile_layers(layers)
    except instructions.CompileRefused as e:
        ok = False
        lines += [f"  refused   {err}" for err in e.errors]
    if layers.practice is not None:
        # task-H1.c3 D14: the active packs (every packaged one here) and what they did
        lines += layers.practice.lines(composed=False)
    # the compiled file
    crel = instructions.COMPILED_REL
    cpath = project_root / crel
    if compiled is not None:
        n_units = len(json.loads(compiled)["units"])
        if not cpath.exists() and n_units == 0:
            # bsd-i1b1 r1 #s-1, lead ruling (a): a project with no units needs no table, so
            # its absence is the render (spec risk 3: the consumers stay clean).
            lines.append(f"  generated {crel} (0 units: not written, none needed)")
        elif not cpath.exists():
            ok = False
            lines.append(compose.install_line("generated-missing", rel=crel))
        else:
            try:
                have = cpath.read_bytes()
            except OSError as e:
                ok = False
                lines.append(f"  unreadable {crel}: {e}")
            else:
                if have == compiled:
                    lines.append(f"  generated {crel} ({n_units} unit(s))")
                else:
                    ok = False
                    lines.append(compose.install_line("generated-drift", rel=crel))
    # the dispatcher's prefilter sidecar (task-I1.b3 #d2): equal to its render, absent when
    # the render has none
    if compiled is not None:
        ok_side, side_lines = check_sidecar(project_root, compiled)
        ok = ok and ok_side
        lines += side_lines
    # packaged rules and skills (a local file at a packaged trigger's or check's path is a
    # refused unit, reported by the compile above: bsd-i1b1 r1 #s-3), each classed by its
    # release rows (task-H1.c D8): everything but current fails
    versions = compose.Versions()
    for pf in layers.packaged:
        if not pf.installs:
            continue
        target = project_root / pf.installed
        if not target.exists():
            ok = False
            lines.append(compose.install_line("packaged-missing", rel=pf.installed))
            continue
        text, err = _read_text(target)
        if text is None:
            ok = False
            lines.append(f"  unreadable {pf.installed}: {err}")
            continue
        want_b = instructions.stamp_bytes(pf.data)
        if target.read_bytes() == want_b:
            lines.append(f"  generated {pf.installed}{compose._version_tail(want_b)}")
            continue
        line_ok, more = compose.class_lines(pf.installed, text,
                                            want_b.decode("utf-8", errors="replace"), versions,
                                            kind="packaged")
        ok = ok and line_ok
        lines += more
    # pack files of an unselected stack: neither rendered nor demanded (task-H1.b D6, L271)
    if layers.unselected:
        stacks = sorted({instructions.pack_stack(pf.rel) for pf in layers.unselected})
        lines.append(f"  not selected {len(layers.unselected)} pack file(s) of stack(s) "
                     f"{', '.join(stacks)}: this project is not composed, so no stack is "
                     "selected")
    # the local layer: listed; each unit's fixtures run
    for lf in sorted(layers.local, key=lambda f: f.where):
        if lf.error is not None:
            lines.append(f"  local     {lf.where} (refused: {lf.error})")
            continue
        if lf.unit is None:
            lines.append(f"  local     {lf.where} (native: no unit map; not compiled)")
            continue
        results = instructions.run_fixtures(lf.unit)
        bad = [r for r in results if not r.ok]
        lines.append(f"  local     {lf.where} ({lf.unit.kind} `{lf.unit.id}`; fixtures "
                     f"{len(results) - len(bad)}/{len(results)} ok)")
        for r in bad:
            ok = False
            lines.append(f"  fixture FAILED {lf.unit.id} {r.side}[{r.index}] ({lf.where}): "
                         f"{r.reason}")
    lines += _check_agents_and_commands(project_root)
    ok_git, git_lines = _check_git_hooks(project_root,
                                         commit_msg=wants_commit_msg(project_root, recorded,
                                                                     compiled))
    ok = ok and ok_git
    lines += git_lines
    return ok, "\n".join(lines)


def check_sidecar(project_root: Path, compiled: bytes) -> "tuple[bool, list[str]]":
    """The dispatcher's prefilter sidecar (task-I1.b3 #d2) against its render from `compiled`:
    equal, or absent when the render has none. Both `--check` paths call it (the composed one
    since the H1.c1 merge of I1.c)."""
    from refmatrix import compose, instructions
    srel = instructions.SIDECAR_REL
    spath = Path(project_root) / srel
    try:
        events = sidecar_events(project_root)
    except ValueError as e:
        return False, [f"  unreadable {FLAGS_FILE}: {e}"]
    want_side = instructions.render_sidecar(compiled, events)
    try:
        have_side = spath.read_bytes() if spath.exists() else None
    except OSError as e:
        return False, [f"  unreadable {srel}: {e}"]
    if want_side is None and have_side is None:
        return True, []
    if want_side is None:
        return False, [compose.install_line("sidecar-stale", rel=srel)]
    if have_side is None:
        return False, [compose.install_line("generated-missing", rel=srel)]
    if have_side == want_side:
        return True, [f"  generated {srel}"]
    return False, [compose.install_line("generated-drift", rel=srel)]


class CheckReport(NamedTuple):
    """`check_all`'s answer: each leg's verdict, so a failure names the leg that drifted
    (bsd-i1b1 r1 #m-1: a git-hook-only drift was headed `hooks drift …/settings.json`).
    `runtime_ok` is CF2's third leg (task-cf2 D3): the installed config against the runtime
    that executes it."""
    settings_ok: bool
    artifacts_ok: bool
    text: str
    runtime_ok: bool = True

    @property
    def ok(self) -> bool:
        return self.settings_ok and self.artifacts_ok and self.runtime_ok


def check_all(project_root: Path, *, own_manifest=None) -> CheckReport:
    """Does every installed instruction artifact equal its render, and does the runtime that
    executes it serve what it names? `check` (the settings hook block), `check_artifacts`
    (rules, skills, agents, commands, the two user-level commands, the compiled file, the
    refmatrix git hooks, the local units' fixtures), ADR-0007 #installed-equals-generated,
    task-I1.b1 #d5, and CF2's runtime leg (`capabilities.runtime_leg`, task-cf2 D3: the hook
    PATH's `rmx` and the session's mod; `own_manifest` answers a runtime that is this process).
    Every leg always runs, so one report names every drifted file and every miss. `rmx
    install-hooks --check` runs this; `test_repo_hooks_in_sync` pins `check` alone."""
    from refmatrix import capabilities
    ok_s, text_s = check(project_root)
    ok_a, text_a = check_artifacts(project_root)
    # bug-740 (L625): a CLAUDE.md that still imports the primer, with the instruction files
    ok_p, lines_p = check_primer_import(project_root)
    if not ok_p:
        ok_a = False
        text_a = "\n".join([text_a or "instruction artifacts:"] + lines_p)
    leg = capabilities.runtime_leg(Path(project_root), own=own_manifest)
    # A file the artifact leg already failed as unreadable (a git hook at mode 000) is named
    # there once; the runtime leg does not name it a second time (one line per file).
    said = {ln.split()[1].rstrip(":") for ln in text_a.splitlines()
            if not ok_a and ln.startswith("  unreadable ") and len(ln.split()) > 1}
    problems = [ln for ln in leg.problems
                if len(ln.split()) < 2 or ln.split()[1] not in said]
    text_r = "\n".join(["runtime:"] + [f"  {ln}" for ln in leg.lines] + problems
                       + [f"  {leg.summary}"])
    return CheckReport(ok_s, ok_a, "\n".join(t for t in (text_s, text_a, text_r) if t),
                       not leg.lines and not problems)


def _compiled_rel() -> str:
    from refmatrix.instructions import COMPILED_REL
    return COMPILED_REL


def git_hook_scripts(commit_msg: bool) -> "dict[str, str]":
    """{hook name: script} of the git hooks `install` writes (`GIT_HOOK_SCRIPTS`, plus the
    generated `commit-msg` when `commit_msg`)."""
    scripts = dict(GIT_HOOK_SCRIPTS)
    if commit_msg:
        scripts["commit-msg"] = COMMIT_MSG_HOOK
    return scripts


def git_hook_targets(project_root: Path,
                     commit_msg: bool) -> "list[tuple[str, Path, bytes, str]]":
    """The git hooks as writer targets, (shown path, path, bytes, kind `githook`): what
    `install` preflights and backs up before any write (task-H1.c D8). None without `.git`."""
    git_dir = Path(project_root) / ".git"
    if not git_dir.is_dir():
        return []
    return [(f".git/hooks/{name}", git_dir / "hooks" / name, script.encode("utf-8"), "githook")
            for name, script in git_hook_scripts(commit_msg).items()]


def git_hook_orphans(project_root: Path, commit_msg: bool) -> "list":
    """Every `.git/hooks/<name>` that carries the refmatrix marker and that this render does not
    hold (`git_hook_scripts(commit_msg)`), as a `compose.Orphan` (bsd-0900 r1 B2, bug-406,
    2026-11-30): a generated `commit-msg` the render no longer has (stale when it is this
    version's body, so plain `--apply` removes it; edited otherwise), and a hook of a name this
    version does not render (an older version's, or a hand copy: never provably unedited, so
    only `--apply --force` removes it, after a backup). Before this the commit-msg was unlinked
    outside the preflight with no backup, and an unknown marked hook was never removed although
    `--check` named `--apply --force` for it. An unreadable hook is no orphan (`--check` names
    it)."""
    from refmatrix import compose
    hooks_dir = Path(project_root) / ".git" / "hooks"
    if not hooks_dir.is_dir():
        return []
    rendered = git_hook_scripts(commit_msg)
    out = []
    for p in sorted(hooks_dir.iterdir()):
        if not p.is_file() or p.name.endswith(".sample") or p.name in rendered:
            continue
        text, _err = _read_text(p)
        if text is None or not GIT_HOOK_MARKER_RE.search(text):
            continue
        if p.name == "commit-msg":
            out.append(compose.Orphan(f".git/hooks/{p.name}",
                                      "a generated commit-msg hook, and this project compiles "
                                      "no check or has the instructions option off",
                                      text == COMMIT_MSG_HOOK))
        else:
            out.append(compose.Orphan(f".git/hooks/{p.name}",
                                      "carries the refmatrix marker, but this version renders "
                                      "no such hook", False))
    return out


def _install_git_hooks(project_root: Path, apply: bool, force: bool,
                       commit_msg: bool = False) -> list[str]:
    """Write the sync hooks (`GIT_HOOK_SCRIPTS`) and, when `commit_msg` (D3's render rule,
    `wants_commit_msg`), the generated `commit-msg` hook. A generated `commit-msg` the render no
    longer has (the last check removed, the option turned off) is removed, or it would keep
    judging commits against a table it no longer matches.

    task-H1.c D8: each hook goes through `compose.place`, the one way a file is replaced: an
    equal hook is left alone, a missing one written, and one that differs (a project's own hook
    with no marker, or a marked hook with another body) is kept unless `--force`, and backed up
    first under it."""
    from refmatrix import compose
    out: list[str] = []
    git_dir = project_root / ".git"
    if not git_dir.is_dir():
        out.append(f"[yellow]skip git hooks:[/] no .git in {project_root}")
        return out
    hooks_dir = git_dir / "hooks"
    if apply:
        hooks_dir.mkdir(exist_ok=True)
    targets = git_hook_targets(project_root, commit_msg)
    orphans = git_hook_orphans(project_root, commit_msg)
    if apply:
        compose.preflight_targets(project_root, targets, force=force, orphans=orphans)
    for shown, target, data, kind in targets:
        out.append(compose.place(project_root, shown, target, data, kind, apply=apply,
                                 force=force,
                                 mode=stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH))
    out += compose.remove_orphans(project_root, orphans, apply=apply, force=force)
    return out


# task-I1.d C12 (feedback_mcp_first_agent_stm): the model as caller records a reasoning note with
# the mod's tool `mcp__rmx__focus_note`; the Bash form is the fallback when the mod is not
# loaded (task 24.8 R3: Claude Code reaches rmx through the mod, not an `rmx mcp` server).
# Until 2026-11-26 the briefing named only the Bash form.
CLAUDE_BRIEFING = """\
# refmatrix briefing for Claude

This project has a refmatrix index at `.refmatrix/` — a roaring-bitmap-backed
graph of docs, code, and concepts. Hooks keep it fresh on git operations and
on every Edit/Write tool call. **Trust the index.**

## When to reach for `rmx` instead of grep/Read

| Question | Command |
|---|---|
| "what calls X" / "where is X used" | `rmx neighbors X --depth 2` |
| "give me everything about X for an LLM" | `rmx context X` (token-budgeted) |
| "what changed since this branch diverged" | `rmx context --since main` |
| "find docs and code mentioning X" | `rmx query "mentions:X OR defines:X"` |
| "all classes" / "all functions" | `rmx query "is_a:kind/class"` (when ingested via metadata) |
| "every call site of X, including noisy stuff" | `rmx query "calls:X" --full` |
| "explain why an entity matched a query" | `rmx query "<dsl>" --explain` |
| "concepts that co-occur with X" | `rmx co-occur X --type mentions` |
| "rank entities by mention frequency" | `rmx top X --type mentions -k 10` |
| "what does this prompt's symbols touch" | (auto via `UserPromptSubmit` hook) |

`rmx context <symbol>` is the most token-efficient way to understand a symbol's
role — it bundles the symbol's tldr plus immediate neighbors per linkage with
their tldrs, capped by token budget. Prefer it over reading 5 files. For
programmatic use, `rmx context X --format json`.

When a query result surprises you, **always re-run with `--explain`** — it
shows file:line evidence for each (linkage, concept) membership that qualified
the entity. That's the trust mechanism.

## Query syntax

**DSL (infix set algebra):**
```
mentions:parser AND defines:parser
calls:foo OR (mentions:bar AND NOT imports:legacy)
mentions:keyword/data            # namespaced concept (auto-emitted by ingester)
imports:import/json              # python module concept
parser                            # bare term: union across all linkages
```

**PQL (Pilosa-style functions):**
```
Row(defines, parser)
Intersect(Row(calls, foo), Row(mentions, bar))
Union(...)  Difference(A, B)  Xor(...)  TopN(<bm>, n)  Count(<bm>)
```

## Linkage taxonomy

Defaults: `defines`, `called_by`, `calls`, `mentions`, `imports`, `is_a`,
`related-to`. Plus any custom types added with `rmx add-linkage-type`.

`rmx list-linkages` shows what's actually defined in this project.

## Concept namespacing

Auto-generated concepts are namespaced so they don't collide with your own:
- `keyword/<word>` — extracted from docstrings (noisy by design; mostly
  filtered out of the primer and `scan-prompt`)
- `import/<module>` — module dependencies (from metadata.json `dependencies`
  field, or the ast walker as fallback)
- `kind/<unit_type>` — categorical (function/class/method/...) from
  llm-tldr's per-unit metadata. Query with `is_a:kind/class`.
- bare names — symbol concepts (function/class names) and anything you
  added with `rmx add-concept`

To query a namespaced concept: `mentions:keyword/foo`, `imports:import/json`,
`is_a:kind/function`.

## Cleaned vs full graph

`rmx prune-noise` is non-destructive by default — it MARKS concepts as noise
(in `keyword/` namespace, df<2 or df>25%) instead of deleting them. Queries
hide noise concepts so the cleaned graph is what you see normally.

When you need find/grep-style completeness — every match, including
auto-generated noise — pass `--full`:
- `rmx query "mentions:foo" --full`
- `rmx neighbors X --full`
- `rmx co-occur X --full`
- `rmx primer --full`
- `rmx scan-prompt --full`

Pass `rmx prune-noise --drop` to actually delete (irrecoverable).

## Manual additions are protected

`rmx add-entity`, `rmx add-concept`, and `rmx link` mark their entities
`protected` by default — vacuum and prune-noise will never touch them.
This is the durable layer for human-curated knowledge that should outlive
ingester re-runs. Pass `--no-protect` to opt out.

## Freshness contract

Hooks installed by `rmx install-hooks --apply`:
- `PostToolUse` on Edit/Write/MultiEdit/NotebookEdit → enqueues touched paths
- `Stop` / `SubagentStop` → flushes via `rmx sync --flush-queue`
- `SessionStart` (startup|resume) → flushes + regenerates `.refmatrix/PRIMER.md` in the
  background; with the `primer_context` flag a SessionStart entry of its own prints it into
  the session (startup|resume|clear|compact)
- `UserPromptSubmit` → `rmx scan-prompt` injects bundles for symbols you mention
- git `post-commit` / `post-merge` / `post-checkout` / `post-rewrite` → syncs
  paths changed since the relevant ref

Diagnostics:
- `rmx queue` — pending paths waiting to flush
- `rmx stats --stale` — tracked files where on-disk mtime > last_synced
- `cat .refmatrix/sync.log` — append-only log of every sync, with timestamps
  and `+added ~updated -purged` counts

Repair:
- `rmx sync --flush-queue` — force the pending flush
- `rmx vacuum` — drop empty-bitmap concepts and missing-file tracked rows
  (skips protected concepts)
- `rmx prune-noise` — MARK noise concepts (non-destructive); add `--drop`
  to actually delete. Skips protected concepts.
- `rmx ingest . --semantic` — full rebuild
- `rmx tldr-warm . --semantic` — fresh call graph from llm-tldr + rebuild

## What you can trust

- Bitmap membership reflects state as of the last hook flush.
- `tldr` blobs on entities come from llm-tldr's `signature` (when
  metadata.json was ingested), `--semantic` enrichment, or manual
  `rmx add-entity --tldr ...`.
- Symbol concepts come from llm-tldr (preferred:
  `.tldr/cache/semantic/metadata.json` for per-unit data including
  `unit_type`, `signature`, dependencies; fallback:
  `.tldr/cache/call_graph.json` for just the call graph).
- `linkage_evidence` table records file:line for every semantic linkage —
  shown by `rmx query --explain`.

## Quick reference

```
rmx info                            # active .refmatrix root
rmx stats                           # cardinalities per linkage
rmx stats --stale                   # ... plus drift detection
rmx list-entities --kind concept    # all concepts
rmx list-linkages                   # all linkage types
rmx context <symbol> --format json  # LLM-friendly bundle
rmx context --since <git-ref>       # branch-scoped bundle
rmx query "<dsl>" --explain         # results + linkage chains with file:line
rmx query "<dsl>" --ids-only        # raw entity ids for piping
rmx primer --top 50 --max-tokens 1500    # density-ranked symbol map
rmx scan-prompt --text "<prompt>"        # context for symbols in a prompt
```

## Auto-generated context

- `.refmatrix/PRIMER.md` — top reference-dense symbols, one row per symbol
  with its relations as coded counts (`cr` callers, `ce` callees, ...; a
  `# legend` names the codes), regenerated on `SessionStart`
  and printed into the session by the SessionStart hook
  (`rmx install-hooks --apply --primer-context`). Do not `@`-import it from
  CLAUDE.md: Claude Code reads the import before the regen rewrites the
  file and then sends it twice (bug-740). (~2K tokens, 150 symbols.)
- `UserPromptSubmit` hook runs `rmx scan-prompt` so any symbol mentioned
  in your prompt gets a `rmx context` bundle injected before the turn.
  Token-shaped names match exactly; bare module names (e.g. `tree_sitter`
  in your prompt) match `import/tree_sitter` via suffix matching.

If you're handed a symbol you've never seen, run `rmx context <name>`
explicitly — the hook only kicks in when the symbol appears verbatim.

## Working memory (STM) — what's being worked on right now

Hooks auto-capture this session into a per-project focus graph + full log:
user prompts (`input`), tool calls (`tool`), my replies (`say`, from the Stop
hook), and git milestones (`git` — commit/push/merge captured WITH their
output + diffstat). Read surfaces default to the **active** Claude session.

```
rmx focus context        # dialogue (intent) + git milestones + ranked graph
                         #   with +1 neighbors, each row L<n>-ref'd to the log
rmx focus topics         # cluster the session into topical threads (timeline)
rmx focus show <n> [-C K] # the full untruncated event(s) at log line n
rmx focus export         # the ENTIRE session log (never trimmed), line-numbered
rmx task push/pop/list   # pushdown stack for interrupted work (snapshots focus)
```

The L<n> refs link every summary row back to raw events — follow the session's
evolution topically, then drill to depth. The log is the full session on disk.

## Capture your reasoning (add-thought-process)

STM auto-captures your prompts, tool calls, replies, and git milestones — but
your extended-thinking blocks are redacted from the transcript, so the WHY
behind your decisions is lost unless you record it. When you make a non-obvious
decision, form a hypothesis, choose between approaches, or hit a gotcha, leave
a terse reasoning note. With the rmx mod loaded, call its tool:

```
mcp__rmx__focus_note(text="chose X over Y because Z; risk is W")
```

When the rmx mod is not loaded, fall back to the Bash form:

```
rmx focus note "chose X over Y because Z; risk is W"
```

It lands as a `reason` event in STM (shown in `focus context` as ✎), so the
reasoning survives compaction and the next instance inherits not just what you
did but why. Cheap, deliberate, high-signal — do it at decision points, not
every turn.

## Durable memory (LTM) + handoff

```
rmx memory recall "<query>"     # semantic recall over curated memories
rmx memory recall --recent      # newest-first, no embedder
rmx memory add <name> -c "..."   # write a memory (--global for cross-project)
rmx context <memory-id>          # a memory's body + its graph neighborhood
rmx save-state [--commit]        # compile STM + git + recent memories into ONE
                                 #   stable-id handoff memory (overwrite, not
                                 #   rebuild). --commit also commits the repo.
```

On a cold start, `rmx memory recall --session-start` (run by the SessionStart
hook) surfaces recent context. `rmx save-state` at the end of a work session
leaves a handoff the next instance reads — and runs the memory bridge
(`ingest-gmd --as-memory` over `~/.claude/projects/<slug>/memory/`) so every
memory file written this session is in the store before that recall. The
SessionStart hook re-runs the bridge in the background as catch-up for files
written outside save-state. Write memory files BEFORE `rmx save-state`, not
after.

After compaction or `/clear` the handoff is a file: Read the `.refmatrix/handoffs/<session>.txt` the hook names before any other action; it is the authoritative state (every other tool call is denied until it is read).

## To remove

Delete `.refmatrix/`, the `rmx` lines from `.git/hooks/*`, and the rmx
entries from `.claude/settings.json`.
"""


# Agent shell environment. BASH_ENV makes every non-interactive bash the
# Claude Code harness spawns (main agent AND subagents) source this file, so
# rmx helpers and env defaults reach every Bash tool call. The rmx-owned
# content lives between marker lines so re-installs can refresh it without
# touching user-authored additions in the same file.
AGENT_BASHRC_PATH = "~/.claude/agent-bashrc.sh"
_BASHRC_BEGIN = "# >>> rmx agent env >>>"
_BASHRC_END = "# <<< rmx agent env <<<"

AGENT_BASHRC_SECTION = f"""{_BASHRC_BEGIN}
# Managed by `rmx install-hooks` — edits inside these markers are overwritten
# on reinstall. Add personal content OUTSIDE the markers.
# Sourced on EVERY Bash tool call: keep fast.

export RMXGREP_MODE="${{RMXGREP_MODE:-rich}}"

# grep/rg become the learning drop-ins (byte-exact outside a project, index
# + delegation inside) as FUNCTIONS, not aliases. An alias needs
# `shopt -s expand_aliases`, which also rewrites `grep` inside every function
# body bash parses afterwards — 2026-09-14: Claude Code's shell snapshot
# captured a user's `psg` with the rmxgrep path baked in, and its own
# `set -o | grep on` generator got rmx's note → `set -o #`. A function
# resolves at call time only, and the wrappers treat a piped stdin as a
# plain filter.
if [ -x "$HOME/refmatrix/bin/rmxgrep" ]; then grep() {{ "$HOME/refmatrix/bin/rmxgrep" "$@"; }}; fi
if [ -x "$HOME/refmatrix/bin/rmxrg" ]; then rg() {{ "$HOME/refmatrix/bin/rmxrg" "$@"; }}; fi

# Retrieval-first helpers. `rmx context` is THE first lookup (BM25 + graph
# neighbors with a literal-grep floor); see .refmatrix/PRIMER.md.
rmxc()   {{ rmx context "$@"; }}                          # rmxc "<query or symbol>"
rmxcx()  {{ rmx context "$1" --expand "${{2:-5}}"; }}       # rmxcx <name> [N] — ±N source lines/hit
rmxhl()  {{ rmx context "$1" --hit-lines "${{2:-text}}"; }} # rmxhl <name> [nums|text]
rmxn()   {{ rmx neighbors "$@"; }}                        # graph walk from a node
rmxq()   {{ rmx query "$@"; }}                            # set-algebra DSL
rmxg()   {{ rmx grep "$@"; }}                             # index-backed grep (bare grep/rg flags OK)
rmxloc() {{ rmx locate "$@"; }}                           # full paths by filename/symbol
rmxmem() {{ rmx memory recall "$@"; }}                    # memory recall
rmxtop() {{ rmx top "$@"; }}                              # top-K entities by weight
rmxd()   {{ rmx daemon status "$@"; }}                    # daemon health
rmxst()  {{ rmx stats "$@"; }}                            # catalog + bitmap stats
{_BASHRC_END}
"""


def _install_agent_env(
    project_root: Path,
    scope: str,
    apply: bool,
    force: bool,
) -> list[str]:
    """Write the rmx-managed section of ~/.claude/agent-bashrc.sh and wire
    BASH_ENV (+ RMXGREP_MODE) into the Claude settings env block.

    The bashrc lives at a user-global path regardless of scope — BASH_ENV
    needs one stable path. The env wiring follows scope: project scope merges
    into .claude/settings.local.json; user scope prints a snippet (we never
    silently edit ~/.claude/settings.json).
    """
    out: list[str] = []
    # RMX_AGENT_BASHRC overrides the target path (tests; exotic setups).
    bashrc = Path(os.environ.get("RMX_AGENT_BASHRC",
                                 AGENT_BASHRC_PATH)).expanduser()

    # --- bashrc: create, refresh markers, or append section ---
    if not bashrc.exists():
        out.append(f"[green]write[/] {bashrc}")
        if apply:
            bashrc.parent.mkdir(parents=True, exist_ok=True)
            bashrc.write_text(AGENT_BASHRC_SECTION)
    else:
        text = bashrc.read_text()
        if _BASHRC_BEGIN in text and _BASHRC_END in text:
            if force:
                out.append(f"[green]refresh[/] rmx section in {bashrc}")
                if apply:
                    pre, _, rest = text.partition(_BASHRC_BEGIN)
                    _, _, post = rest.partition(_BASHRC_END)
                    post = post.lstrip("\n")
                    section = AGENT_BASHRC_SECTION.rstrip("\n") + "\n"
                    bashrc.write_text(pre + section + post)
            else:
                out.append(f"[yellow]skip[/] {bashrc} "
                           "(rmx section present; pass --force to refresh)")
        else:
            out.append(f"[green]append[/] rmx section to {bashrc}")
            if apply:
                sep = "" if text.endswith("\n") else "\n"
                bashrc.write_text(text + sep + "\n" + AGENT_BASHRC_SECTION)

    # --- env wiring ---
    env_block = {
        "BASH_ENV": str(bashrc),
        "RMXGREP_MODE": "rich",
    }
    if scope == "user":
        out.append("[bold]Claude Code (user scope)[/] — merge into "
                   "~/.claude/settings.json:")
        out.append(json.dumps({"env": env_block}, indent=2))
        return out

    target = project_root / ".claude" / "settings.local.json"
    existing: dict = {}
    if target.exists():
        try:
            existing = json.loads(target.read_text())
        except json.JSONDecodeError:
            out.append(f"[red]warn[/] {target} is not valid JSON; "
                       "skipping env wiring")
            return out
    env = dict(existing.get("env") or {})
    added = {k: v for k, v in env_block.items()
             if force or k not in env}
    if not added:
        out.append(f"[yellow]skip[/] env block in {target} (keys present)")
        return out
    env.update(added)
    out.append(f"[green]merge[/] env {{{', '.join(sorted(added))}}} "
               f"into {target}")
    if apply:
        target.parent.mkdir(exist_ok=True)
        merged = {**existing, "env": env}
        target.write_text(json.dumps(merged, indent=2))
    return out


def briefing_target(project_root: Path,
                    refmatrix_root: Path) -> "tuple[str, Path, bytes, str]":
    """The briefing as a writer target (shown path, path, bytes, kind `briefing`)."""
    from refmatrix import compose
    target = Path(refmatrix_root) / "CLAUDE.md"
    return (compose._shown(project_root, target), target, CLAUDE_BRIEFING.encode("utf-8"),
            "briefing")


def _install_briefing(
    project_root: Path,
    refmatrix_root: Path,
    apply: bool,
    force: bool,
) -> list[str]:
    """Write .refmatrix/CLAUDE.md and print the import suggestion. task-H1.c D8: through
    `compose.place`, so a briefing that differs (an edited one, or an older release's) is kept
    unless `--force`, and backed up first under it."""
    from refmatrix import compose
    out: list[str] = []
    shown, target, data, kind = briefing_target(project_root, refmatrix_root)
    if apply:
        compose.preflight_targets(project_root, [(shown, target, data, kind)], force=force)
    out.append(compose.place(project_root, shown, target, data, kind, apply=apply, force=force))

    # Suggest (don't write) an import line for the project's main CLAUDE.md.
    try:
        rel = (refmatrix_root / "CLAUDE.md").resolve().relative_to(project_root.resolve())
        rel_path = rel.as_posix()
    except ValueError:
        rel_path = str(refmatrix_root / "CLAUDE.md")
    project_md = project_root / "CLAUDE.md"
    out.append(
        "[dim]Suggestion (not auto-applied):[/] add this line to "
        f"{project_md} so Claude loads the briefing:"
    )
    out.append(f"    @{rel_path}")
    return out


class ModGuardRefused(ValueError):
    """bug-562 (task 24.6 A2, the lead's AC-9 run, 2026-12-06): `install-hooks --apply
    --mod-guard` on a project whose `.claude/settings.json` already holds rmx hooks skipped the
    settings write (no `--force`) yet recorded `flags.mod_guard`, so the mod worked every listed
    class while the unguarded shell entries ran too (`input`, `say` and `Agent` written twice).
    Raised before any file is written."""


def _claude_settings_skip(project_root: Path, *, force: bool) -> "str | None":
    """Why `_install_claude_hooks` would not write the project's `.claude/settings.json` (the
    same two conditions, read first), or None when it would."""
    target = project_root / ".claude" / "settings.json"
    if not target.exists():
        return None
    try:
        existing = json.loads(target.read_text())
    except json.JSONDecodeError:
        return f"{target} is not valid JSON (the claude install is aborted)"
    if _managed_entries((existing or {}).get("hooks") or {}) and not force:
        return f"{target} already has rmx hooks and the write is skipped without --force"
    return None


def _install_claude_hooks(
    project_root: Path,
    refmatrix_root: Path,
    scope: str,
    apply: bool,
    force: bool,
    primer: bool = True,
    scan_prompt: bool = True,
    memory_hooks: bool = True,
    **hook_opts,
) -> list[str]:
    out: list[str] = []
    block = _claude_hook_block(
        refmatrix_root, primer=primer, scan_prompt=scan_prompt,
        memory_hooks=memory_hooks, project_root=project_root, **hook_opts,
    )
    if scope == "user":
        # Always print — never silently merge into the user's global config.
        out.append("[bold]Claude Code (user scope)[/] — merge into ~/.claude/settings.json:")
        out.append(json.dumps(block, indent=2))
        return out

    # Project scope writes the COMMITTED settings.json: hooks are project
    # customization every clone runs, not per-machine state (settings.local
    # keeps permissions and the like). Pre-0.67 installs wrote the local
    # file; its rmx entries are stripped below so nothing fires twice.
    target = project_root / ".claude" / "settings.json"
    target.parent.mkdir(exist_ok=True)
    existing: dict = {}
    if target.exists():
        try:
            existing = json.loads(target.read_text())
        except json.JSONDecodeError:
            out.append(f"[red]warn[/] {target} is not valid JSON; aborting claude install")
            return out
        if _managed_entries(existing.get("hooks") or {}) and not force:
            out.append(f"[yellow]skip[/] {target} (already has rmx hooks; pass --force to replace)")
            return out
    legacy = project_root / ".claude" / "settings.local.json"
    if legacy.exists():
        try:
            ldata = json.loads(legacy.read_text())
        except json.JSONDecodeError:
            ldata = None
        if isinstance(ldata, dict) and _managed_entries(ldata.get("hooks") or {}):
            _strip_rmx_hooks(ldata.setdefault("hooks", {}))
            if not ldata["hooks"]:
                del ldata["hooks"]
            out.append(f"[green]strip[/] rmx hooks from legacy {legacy}")
            if apply:
                legacy.write_text(json.dumps(ldata, indent=2))

    merged = {**existing}
    merged.setdefault("hooks", {})
    # --force re-install must OVERWRITE rmx-managed entries, not append them
    # (a blind extend duplicates every hook on each re-run). Strip prior rmx
    # entries first — identified by the RMX_INVOCATION_SOURCE=hook marker that
    # every rmx hook command carries — then add the fresh block. User-authored
    # hooks (without the marker) are preserved, even if they share an event.
    if force:
        _strip_rmx_hooks(merged["hooks"])
    for event, entries in block["hooks"].items():
        merged["hooks"].setdefault(event, [])
        merged["hooks"][event].extend(entries)
    out.append(f"[green]write[/] {target}")
    if apply:
        target.write_text(json.dumps(merged, indent=2))
    return out


def _reap_claude_hooks(project_root: Path, *, apply: bool) -> list[str]:
    """Strip every rmx-managed entry from the project's committed
    settings.json (user hooks untouched)."""
    out: list[str] = []
    target = project_root / ".claude" / "settings.json"
    if not target.exists():
        return out
    try:
        data = json.loads(target.read_text())
    except json.JSONDecodeError:
        out.append(f"[red]warn[/] {target} is not valid JSON; not reaping rmx hooks")
        return out
    if not isinstance(data, dict) or not _managed_entries(data.get("hooks") or {}):
        return out
    _strip_rmx_hooks(data.setdefault("hooks", {}))
    if not data["hooks"]:
        del data["hooks"]
    out.append(f"[green]reap[/] rmx hooks from {target} (--no-claude)")
    if apply:
        target.write_text(json.dumps(data, indent=2))
    return out


RMX_HOOK_MARKER = "RMX_INVOCATION_SOURCE=hook"
# Every current rmx hook carries the marker, but legacy installs predate it
# (e.g. the marker-less `--enqueue-only` PostToolUse hook). Match those
# command signatures too so a `--force` reinstall reaps stale duplicates
# instead of leaving them beside the fresh copy.
_RMX_HOOK_SIGNATURES = (
    RMX_HOOK_MARKER, "--enqueue-only", "rmx focus hook", "rmx memory recall",
    "rmx scan-prompt", "rmx sync --flush-queue", "rmx primer", "rmx curator",
    "grep-rewrite-guard.sh", "grep-tool-teach.sh",
    # rmx-generated memory/STM hooks (also carry the marker) and the
    # cat-herder enforcement hooks this generator now emits.
    "rmx ingest-gmd --as-memory", "rmx save-state", "rmx focus summarize",
    "rmx focus context", "rmx recall-state", "rmx handoff",
    # EXACT script names — a prefix (`.claude/hooks/enforce-`) classified any
    # user hook named enforce-*.sh as rmx's and `--force` deleted it
    # (bsd-plan2 #b-2, the failure mode this plan exists to end).
    ".claude/hooks/enforce-test-to-file.sh", ".claude/hooks/enforce-rmx-grep.sh",
    ".claude/hooks/adr-gate.sh", "p20-0/compile_guardrails.py",
)


def _is_rmx_hook(cmd: str) -> bool:
    return any(sig in cmd for sig in _RMX_HOOK_SIGNATURES)


def _strip_rmx_hooks(events: dict) -> None:
    """Remove rmx-managed hook entries from a settings `hooks` dict, in place.
    Preserves user hooks; drops blocks left empty and events left with no
    blocks — so a re-install re-adds a clean single copy."""
    for event in list(events.keys()):
        new_blocks = []
        for blk in events.get(event, []):
            kept = [h for h in blk.get("hooks", [])
                    if not _is_rmx_hook(h.get("command") or "")]
            if kept:
                new_blocks.append({**blk, "hooks": kept})
        if new_blocks:
            events[event] = new_blocks
        else:
            del events[event]
