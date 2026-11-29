---
gmd: "0.1"
id: release-branch-commit
title: "refmatrix local ask (window 1, L351): never check out, switch to or push to the release branch (R012)"
tags: [instruction-unit, deny, local, git]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # `git checkout` / `switch` whose branch is exactly `release` (`release-notes` passes:
    # the name ends at a space or an operator).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch)(\s+-[^\s;&|]*)*\s+release(?=\s|$|[;&|)])'
      prefilter: 'release'
    # A `git push` whose refspec targets `release` (`release`, `<src>:release`,
    # `refs/heads/release`). A commit made on `release` by a route that never checks it out is
    # not caught until `when:` can read a branch (risk 8).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(\s+[^\s;&|]+)*?\s+(\+?[^\s:;&|]*:)?(refs/heads/)?release(?=\s|$|[;&|)])'
      prefilter: 'release'
  priority: 60
  census: [R012, "C#permissions", "O#commits"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git checkout release"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /Volumes/littlebig/x switch release"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git push origin master:release"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git checkout release-notes"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git push origin release-notes"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git checkout master"}
---

# Never commit to release {#root}

Nothing is committed to the `release` branch: no checkout of it, no switch to it, no push
whose target is it.

Instead: work on a task branch, merge to `master` with `--no-ff`, and leave `release` to the
user.
