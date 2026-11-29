#!/bin/sh
# task-I1.e check `no-local-mcp` (R033; .claude/checks/no-local-mcp.md): a commit that carries
# `.mcp.json` does not point it at `.venv-eval` (this workstation's dev wiring). The file is read
# from the commit judged: RMX_CHECK_COMMIT, or the index while the commit is being made.
printf '%s\n' "$RMX_CHECK_FILES" | grep -qx '\.mcp\.json' || exit 0
git cat-file -e "$RMX_CHECK_COMMIT:.mcp.json" || exit 0      # the commit removes it
if git show "$RMX_CHECK_COMMIT:.mcp.json" | grep -q '\.venv-eval'; then
  echo "no-local-mcp: .mcp.json in this commit names .venv-eval" >&2
  exit 1
fi
