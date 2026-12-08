---
gmd: "0.1"
id: test-output-to-file
title: "practice/tdd, slot test-run: a test run writes its output to a file (R047)"
tags: [instruction-unit, ask, practice-tdd, test-run]
metadata:
  node_type: unit
  version: 1.1.0
  practice: tdd
  slot: test-run
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # A test run: `pytest` or `python -m pytest` in COMMAND position (the start of a simple
    # command, after env assignments and an env/time/nice/timeout/caffeinate/lockf wrapper),
    # never the word inside a path or an argument: `ls /private/tmp/pytest-of-<u>/` and
    # `git log | grep pytest` are not test runs (task-I1.c trap 9). The runner literal is
    # `pytest` until a stack pack supplies `test-runner` (H1.d).
    # `unless`: the output reaches a file (`| tee <file>`, or stdout redirected to a file that
    # is not under /dev/), or the call only collects (`--collect-only`, `--co`). `2>&1` alone
    # is not a file, and `2> err.log` keeps stdout on the stream, so neither passes. The file
    # is read in the run's first stage only, before any filter: `| tee` as the first pipe, or
    # a redirect before it, its group's included (`{ pytest; } > log`). Output that passes a
    # filter first files the filtered part, not the run: `{ pytest; } 2>&1 | tail -5 | tee
    # x.log` is not captured (fold 4, L320 (3), bsd-i1c c2-M1; the fire[26] class). The
    # first stage is the parsed one: an operator inside an unquoted `$( … )` is masked in the
    # call's text, so the substitution's `|` ends no stage and its `>` files nothing of the run
    # (L324 (2), bsd-i1c r4-B1: `pytest $(ls t | grep a) 2>&1 | tee x.log` is captured).
    # `--help` / `--version` anywhere in the run's own words, and `-h` / `-V` as its last
    # own word (redirects after it are not words), pass (L288 P8; bug-380 P8 takes
    # dev-rmx-live-store's c2-S1 rule, L320 (2): `pytest --help -p no:cacheprovider` is
    # help; a mid-call `-h` is read as an option and fires). `T=…/pytest; echo $T` is an assignment
    # (P6). The command is matched as the shell runs it (P1): a quoted `pytest` or a heredoc
    # body fed to `cat` / `python3 -` is not a test run (accepted carve-out, L289 (5): such
    # a script that shells out to pytest passes); `bash -c` / `eval` / a heredoc fed to a
    # shell are read.
    # bug-663 (A1 on L591): `where: project`, the run's own directory (`cd X &&` moves it) in a
    # git work tree that carries rmx instructions (`.claude/rmx-instructions.json` at its top):
    # the project or an agent's clone of it. A run in another repo (`cd <llm-tldr clone> &&
    # pytest …`) or in a `mktemp` sandbox is not this project's; an unresolved `cd` holds.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate|lockf)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?(pytest|python[0-9.]*(\s+-\S+)*?\s+-m\s+pytest)(?!(\s+[^\s;&|]+)*?\s+(--help|--version)(?=\s|$)|(\s+[^\s;&|]+)*?\s+(-h|-V)(?=(\s+[0-9]*(&>>?|>>?|<)(&[0-9]+|&-|\s*[^\s;&|<>]+))*(\s*$|\s+\|)))(?=\s|$|[;&|)])'
      unless: '^[^|]*(\|\s*tee\s|(^|\s)(&|1)?>>?\s*(?!&|/dev/)[^\s;&|])|--collect-only|--co(\s|$)'
      prefilter: 'pytest'
      where: project
  priority: 50
  census: [R047, "C#development-commands", "P#commands", "a:ch-builder.local", "a:ch-builder",
           ".claude/hooks/enforce-test-to-file.sh"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: ".venv/bin/python -m pytest tests/test_a.py -q"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -q 2>&1 | tail -5"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "cd tests && timeout 600 python3 -m pytest -x"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -q > /dev/null 2>&1"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest --help -p no:cacheprovider 2>&1 | grep -c -- --timeout"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -q 2>&1 | tee logs/pytest.log"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "python -m pytest -q > logs/pytest.log 2>&1"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest --collect-only -q 2>&1 | tail -1"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "git log --oneline | grep pytest"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "ls /private/tmp/pytest-of-u/pytest-3/"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -q $(ls tests/test_a*.py | grep -v b) 2>&1 | tee logs/pytest.log"
        repo: {files: {.claude/rmx-instructions.json: '{}'}}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: ".venv/bin/python -m pytest tests/test_a.py -q -p no:cacheprovider 2>&1 | tail -30"
        repo: {files: {README.md: x}}
---

# Test output goes to a file {#root}

A test run writes its whole output to a file: a streamed tally can be cut off, and the file is
the evidence the next reader checks.

Instead: run the same command with `2>&1 | tee <log file>` on the end (the project's log
directory is in its profile), then read the tally from the file.
