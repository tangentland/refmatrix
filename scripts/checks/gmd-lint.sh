#!/bin/sh
# task-I1.e check `gmd-lint` (R097, R098; .claude/checks/gmd-lint.md): a commit that changes a
# `.md` file in scripts/lint-gmd.sh's scope (CLAUDE.md, the project profile, docs/, workflow/,
# eval/) passes that lint. The runner sets RMX_CHECK_FILES (one path per line) and runs this
# from the repository root, so the lint is THIS checkout's own wrapper.
#
# i1e-r1-B2 (L323 (2)): the wrapper's anchor-parity step needs the dev interpreter. A littlebig
# clone has no `.venv-eval` of its own (29 of 39 on 2026-11-27; bug-253), so the wrapper exited 2
# and the runner said `fail`, which no amend can fix. The interpreter is resolved here, in
# bug-253's order: RMX_DEV_PYTHON, this checkout's `.venv-eval`, then the `.venv-eval` of the
# dev tree the clone was made from, found by walking `origin` hop by hop (a GREEN clone made from
# a RED clone is two hops from the dev tree; i1e-c-S1, L327), as scripts/gmd_memdir.py walks
# it: local paths only, at most 5 hops, a cycle stops the walk. None found: exit 127, which the
# runner reports as `could not run`, named. The lint lints the working tree (i1e-r1-M1: an
# under-match on a partial stage, stated in the I1.e summary).
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eq '^(CLAUDE\.md|\.claude/PROJECT_PROFILE\.md|(docs|workflow|eval)/.*\.md)$' || exit 0
if [ ! -x ./scripts/lint-gmd.sh ]; then
  echo "gmd-lint: ./scripts/lint-gmd.sh is not in this checkout; the lint cannot run" >&2
  exit 127
fi
if [ -z "${RMX_DEV_PYTHON:-}" ] && [ ! -x ./.venv-eval/bin/python ]; then
  HERE=.
  SEEN=
  HOPS=0
  while [ "$HOPS" -lt 5 ]; do
    ORIGIN=$(git -C "$HERE" config --get remote.origin.url) || break
    case "$ORIGIN" in
      file://*) ORIGIN=${ORIGIN#file://} ;;
    esac
    case "$ORIGIN" in
      /*) ;;
      *) break ;;                              # not a local path: no venv to find there
    esac
    case "$SEEN" in
      *"|$ORIGIN|"*) break ;;                  # a cycle
    esac
    SEEN="$SEEN|$ORIGIN|"
    if [ -x "$ORIGIN/.venv-eval/bin/python" ]; then
      RMX_DEV_PYTHON="$ORIGIN/.venv-eval/bin/python"
      export RMX_DEV_PYTHON
      break
    fi
    HERE=$ORIGIN
    HOPS=$((HOPS + 1))
  done
fi
if [ -n "${RMX_DEV_PYTHON:-}" ]; then
  if [ ! -x "$RMX_DEV_PYTHON" ]; then
    echo "gmd-lint: RMX_DEV_PYTHON=$RMX_DEV_PYTHON is not an executable interpreter; the lint cannot run" >&2
    exit 127
  fi
elif [ ! -x ./.venv-eval/bin/python ]; then
  echo "gmd-lint: no dev interpreter (RMX_DEV_PYTHON, ./.venv-eval, or a .venv-eval along the origin chain, 5 hops); the lint cannot run" >&2
  exit 127
fi
exec ./scripts/lint-gmd.sh
