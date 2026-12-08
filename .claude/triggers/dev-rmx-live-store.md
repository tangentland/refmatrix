---
gmd: "0.1"
id: dev-rmx-live-store
title: "refmatrix local ask (window 1, L351): the dev-venv rmx never runs against a live store (R001)"
tags: [instruction-unit, ask, local, store-safety]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # `.venv-eval/bin/rmx` (or `python -m refmatrix.cli`) in command position, judged where the
    # call acts: `cd X &&`, `--root X` and `REFMATRIX_ROOT=X` move it (task-I1.b3 D3). Bumped
    # or not (L243): the version handshake is not readable from the call. Who: anyone.
    # `--help` / `--version` anywhere in the call's own words, `-h` / `-V` only as its last
    # own word, and `version` after any subcommand path (`rmx install-hooks --help`,
    # `rmx memory -h`, `rmx version`), pass: they touch no store (L288 P7; fold 3, bsd-i1c
    # c-B2; fold 4, L320 (2), c2-S1: a `-h` mid-call is an option, not help). Redirects
    # after `-h` / `-V` (`2>&1`, `> x`, `>> x`, `< x`) are not words (L324 (2), r4-M1:
    # `rmx memory -h 2>&1 | head -5` is help). `$PWD` / `${PWD}` in a root is the call's
    # own directory (r4-S1); any other `$` root is unknown, so `where: store` holds (c2-M2,
    # L360). Accepted
    # under-matches: `version` as a plain argument (`rmx context version`), and a trailing
    # `-h` that is not help (`rmx grep store_lock src/ -h`: grep's `-h` is no-filename,
    # its help is `--help` only), pass too.
    # A `NAME=value;` is an assignment, not a prefix, and the path before the command holds
    # no `=` (L288 P6). Accepted under-match (L289 (4)): `R=…/.venv-eval/bin/rmx; $R init`
    # runs the dev rmx unseen. The command is matched as the shell runs it (L288 P1,
    # L290 (2), per parsed call: `instructions.command_calls`): `bash -c`, `eval` and a heredoc fed to a shell are read;
    # a heredoc fed to `python3 -` is not, even when it shells out (L289 (5)). A `cd $B`
    # whose `B` the same command took from `$(mktemp …)` / `$(cat …)` is no store; any other
    # unresolved `cd` is unknown and `where: store` holds from any cwd (L360). L341 (3), P10: a
    # variable the same command assigned EARLIER, unconditionally, from a literal absolute path,
    # `$(mktemp …)` or a resolved variable plus a literal suffix (`P=$S/p`) resolves in `cd`,
    # `git -C`, `--root` and `REFMATRIX_ROOT=`, and is judged as itself (`shell_calls.calls`).
    # bug-384 (a): one ordered resolver, the last unconditional assignment before the use wins;
    # P5's `$(mktemp …)` / `$(cat …)` are cases of it.
    # L341 (2), P11: a store tree whose resolved path is under a temp root is a scratch store.
    # bug-660 (A1 on L591; window 1's over-blocks): a call in a function body is judged where
    # the line calls the function (`R() { … rmx "$@"; }; cd $P && R init` runs in `$P`); a `;`
    # in a `for` / `while` header ends no `&&` list (`D=$(mktemp …) && for a in x; do (cd $D
    # && …); done`); and an unresolved target whose leading `$NAME` is bound in the line ONLY to
    # paths under a temp root (a literal, `$(mktemp …)` there, or another such name plus a
    # suffix; every binding wherever it sits) is a scratch store. `HOME` / `RMX_HOME` are never
    # read as a store root: rmx opens the cwd's project store first, so a scratch `HOME` in the
    # dev tree still meets the live store and asks. Accepted under-matches (A1): a sourced file
    # or the inherited environment rebinding the name, and a `..` held in a variable of the
    # path's rest (`$M/$name`), are not seen.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?\.venv-eval/bin/rmx(?!(\s+[^\s;&|]+)*?\s+(--help|--version)(?=\s|$)|(\s+[^\s;&|]+)*?\s+(-h|-V)(?=(\s+[0-9]*(&>>?|>>?|<)(&[0-9]+|&-|\s*[^\s;&|<>]+))*(\s*$|\s+\|))|(\s+[a-z][a-z0-9-]*)*?\s+version(?=\s|$|[;&|)]))(?=\s|$|[;&|)])'
      prefilter: 'venv-eval/bin/rmx'
      where: store
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?python[0-9.]*(\s+-\S+)*?\s+-m\s+refmatrix\.cli(?!(\s+[^\s;&|]+)*?\s+(--help|--version)(?=\s|$)|(\s+[^\s;&|]+)*?\s+(-h|-V)(?=(\s+[0-9]*(&>>?|>>?|<)(&[0-9]+|&-|\s*[^\s;&|<>]+))*(\s*$|\s+\|))|(\s+[a-z][a-z0-9-]*)*?\s+version(?=\s|$|[;&|)]))(?=\s|$|[;&|)])'
      prefilter: 'refmatrix.cli'
      where: store
  priority: 60
  census: [R001, "C#development-commands", "P#commands", "a:ch-bsd.local",
           "a:ch-implementer.local", "handoff#resume"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/rmx sync"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/python -m refmatrix.cli context store_lock"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd . && .venv-eval/bin/rmx memory recall daemon"}
        store: present
      # bug-660 (A1 on L591): a function body runs where the function is called
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: 'R() { env -u REFMATRIX_ROOT .venv-eval/bin/rmx "$@"; }; R sync'}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/rmx sync"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/rmx --root /private/tmp/rmx-scratch-x sync"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/python -m pytest tests/test_a.py -q 2>&1 | tee x.log"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx sync"}
        store: present
      # bug-660 (A1 on L591, build-h1c2): the body runs in the `mktemp` dir it is called in
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: 'P=$(mktemp -d); R() { env -u REFMATRIX_ROOT HOME=/x .venv-eval/bin/rmx "$@"; }; cd $P && R init'}
        store: present
---

# The dev-venv rmx never meets a live store {#root}

The dev-venv `rmx` never runs against a live store: a bumped version trips the hub
handshake and restarts the fleet, and dev code writing beside the daemon crashes DuckDB.

Instead: verify dev code with pytest through `scripts/lane-local.sh`, or run the dev `rmx`
with `--root <a mkdtemp() store>`; the deployed `rmx` reads the live store.
