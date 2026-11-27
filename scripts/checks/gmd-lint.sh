#!/bin/sh
# task-I1.e check `gmd-lint` (R097, R098; .claude/checks/gmd-lint.md): a commit that changes a
# `.md` file in scripts/lint-gmd.sh's scope (CLAUDE.md, the project profile, docs/, workflow/,
# eval/) passes that lint. The runner sets RMX_CHECK_FILES (one path per line) and runs this
# from the repository root, so the lint is THIS checkout's own wrapper.
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eq '^(CLAUDE\.md|\.claude/PROJECT_PROFILE\.md|(docs|workflow|eval)/.*\.md)$' || exit 0
exec ./scripts/lint-gmd.sh
