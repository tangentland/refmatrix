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
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # L290 (6), L294 (1) (bsd-i1c S2): a `src/` edit by `ch-test-engineer` or `ch-bsd` (the
    # roles whose every `src/` edit is a mutant) while ANOTHER `src/` file already differs
    # from HEAD; the file this call edits is left out (`others`), so a repeat edit of the one
    # dirty file passes and a multi-file mutant is committed file by file on its `mut-*`
    # branch. Notes, registries and README do not arm it. GREEN's own loop is not bound here
    # (GREEN edits `src/` to build); it stays with the `mutation-loop` skill (I1.d). The state
    # is judged where the change lands (D3; a Bash call in its own directory), with a
    # top-anchored pathspec (trap 6). Outside any git repository the state does not apply
    # (flag 1, L288 (2)); in a fresh `mktemp` directory neither (P5). The `src/` literal is
    # the python layout until a stack pack supplies the source paths (H1.d).
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: '(^|/)src/'
      prefilter: 'test-engineer'
      who: 'agent:ch-test-engineer'
      when:
        git-dirty: {paths: [':(top)src/'], others: true}
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: '(^|/)src/'
      prefilter: 'ch-bsd'
      who: 'agent:ch-bsd'
      when:
        git-dirty: {paths: [':(top)src/'], others: true}
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?(sed\s+([^\s;&|]+\s+)*?(-[A-Za-z]*i|--in-place)|perl\s+([^\s;&|]+\s+)*?-[A-Za-z]*i)(\s+[^\s;&|]+)*?\s([^\s;&|]*/)?src/[^\s;&|]+'
      prefilter: 'test-engineer'
      who: 'agent:ch-test-engineer'
      when:
        git-dirty: {paths: [':(top)src/']}
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?(sed\s+([^\s;&|]+\s+)*?(-[A-Za-z]*i|--in-place)|perl\s+([^\s;&|]+\s+)*?-[A-Za-z]*i)(\s+[^\s;&|]+)*?\s([^\s;&|]*/)?src/[^\s;&|]+'
      prefilter: 'ch-bsd'
      who: 'agent:ch-bsd'
      when:
        git-dirty: {paths: [':(top)src/']}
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
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["src/y.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/a/b/' src/x.py"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["src/y.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a888
          agent_type: ch-bsd
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["src/y.py"]}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["README.md"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["tests/test_x.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["src/x.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a777
          agent_type: ch-test-engineer
          tool_name: Edit
          tool_input: {file_path: "workflow/notes.md", old_string: "n", new_string: "m"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["src/y.py"]}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "src/x.py", old_string: "a", new_string: "b"}
        repo: {files: {"src/x.py": "a\n", "src/y.py": "y\n", "tests/test_x.py": "t\n", "README.md": "r\n", "workflow/notes.md": "n\n"}, commits: 1, dirty: ["src/y.py"]}
---

# Commit before mutating {#root}

Commit before you mutate: another `src/` file already differs from HEAD, and the mutation
loop restores each mutant with `git checkout`, which would also wipe that change.

Instead: commit the change first (`git status --short src` shows nothing), then apply each
mutant (a multi-file one file by file on its `mut-*` branch) and restore it with `git checkout -- <file>` in its own command.
