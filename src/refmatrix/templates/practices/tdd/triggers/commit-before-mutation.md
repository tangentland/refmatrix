---
gmd: "0.1"
id: commit-before-mutation
title: "practice/tdd, slot proof: the test engineer commits before mutating (R065)"
tags: [instruction-unit, deny, practice-tdd, proof]
metadata:
  node_type: unit
  version: 1.0.0
  practice: tdd
  slot: proof
unit:
  kind: deny
  bind:
    # The one stateful unit (task-I1.c D1): `ch-test-engineer` changes a file outside the
    # test paths while a tracked file outside them already differs from HEAD. The state is
    # judged where the change lands: a file tool in the directory of its `file_path` (D3), a
    # Bash call in its effective directory (`cd`, `git -C`). The pathspecs are TOP-anchored, so
    # the whole repository is read from any subdirectory (trap 6, L279 T6). The test-paths
    # literal is `tests/` until a stack pack supplies `test-paths` (H1.d).
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: '\S'
      unless: '(^|/)tests/'
      prefilter: 'test-engineer'
      who: 'agent:ch-test-engineer'
      when:
        git-dirty: {paths: [':(top)', ':(top,exclude)tests/']}
    # A Bash in-place edit (`sed -i`, `sed --in-place`, `perl -i` / `-pi`) of a path that is
    # not under `tests/`.
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(\n])\s*([^\s=;&|]*/)?(sed\s+([^\s;&|]+\s+)*?(-[A-Za-z]*i|--in-place)|perl\s+([^\s;&|]+\s+)*?-[A-Za-z]*i)'
      unless: '(^|[\s/''"])tests/'
      prefilter: 'test-engineer'
      who: 'agent:ch-test-engineer'
      when:
        git-dirty: {paths: [':(top)', ':(top,exclude)tests/']}
  priority: 55
  census: [R065, "f:commit_before_mutation_revert", "f:mutation_commit_must_hold_the_fix"]
  fixtures:
    # `file_path` is relative: it names a file of the fixture repo, the envelope's `cwd`.
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "tests/test_x.py": "t\n"}, commits: 1,
               dirty: ["src/x.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Bash
          tool_input:
            command: "sed -i '' 's/a/b/' src/x.py"
        repo: {files: {"src/x.py": "a\n", "README.md": "r\n"}, commits: 1,
               dirty: ["README.md"]}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "tests/test_x.py": "t\n"}, commits: 1}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "tests/test_x.py": "t\n"}, commits: 1,
               dirty: ["tests/test_x.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "tests/test_x.py", old_string: "t", new_string: "u"}
        repo: {files: {"src/x.py": "a\n", "tests/test_x.py": "t\n"}, commits: 1,
               dirty: ["src/x.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "tests/test_x.py": "t\n"}, commits: 1,
               dirty: ["src/x.py"]}
---

# Commit before mutating {#root}

Commit before you mutate: a tracked file outside `tests/` already differs from HEAD, and the
mutation loop restores each mutant with `git checkout`, which would also wipe that change.

Instead: commit the change first (`git status --short` shows nothing outside `tests/`), then
apply each mutant and restore it with `git checkout -- <file>` in its own command.
