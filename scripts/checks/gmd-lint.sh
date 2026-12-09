#!/bin/sh
# task-I1.e check `gmd-lint` (R097, R098; .claude/checks/gmd-lint.md): a commit that changes a
# `.md` file in scripts/lint-gmd.sh's scope (CLAUDE.md, the project profile, docs/, workflow/,
# eval/) passes that lint. The runner sets RMX_CHECK_FILES (one path per line) and runs this
# from the repository root, so the lint is THIS checkout's own wrapper.
#
# i1e-r1-B2 (L323 (2)): the wrapper's anchor-parity step needs the dev interpreter, which a
# littlebig clone lacks (bug-253). It is resolved by the one shared lookup the project checks
# source, scripts/checks/dev-python.sh (bsd-0931 0931-CF1: units-compile uses the same one);
# none found is exit 127, which the runner reports as `could not run`, named. The lint lints
# the working tree (i1e-r1-M1: an under-match on a partial stage, stated in the I1.e summary).
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eq '^(CLAUDE\.md|\.claude/PROJECT_PROFILE\.md|(docs|workflow|eval)/.*\.md)$' || exit 0
if [ ! -x ./scripts/lint-gmd.sh ]; then
  echo "gmd-lint: ./scripts/lint-gmd.sh is not in this checkout; the lint cannot run" >&2
  exit 127
fi
[ -f ./scripts/checks/dev-python.sh ] || {
  echo "gmd-lint: ./scripts/checks/dev-python.sh is not in this checkout; no dev interpreter lookup, the lint cannot run" >&2
  exit 127
}
DEV_PY_CHECK=gmd-lint
DEV_PY_WHAT=lint
. ./scripts/checks/dev-python.sh
# Task 35.3 D6: the gate only checks (`--check`): by hand the script renders stale views first,
# and a commit never rewrites a file. The runner's RMX_CHECK_ON is the fail-safe beside the flag.
exec ./scripts/lint-gmd.sh --check
