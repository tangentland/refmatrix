# scripts/checks/dev-python.sh: the ONE dev-interpreter lookup of the project checks (bsd-0931
# 0931-CF1, "one path, not a copy"). Not a check: a check script sources it by its repo-relative
# path, `. ./scripts/checks/dev-python.sh`, since the runner runs every check from the repository
# root. gmd-lint.sh and units-compile.sh source it; tests/test_instruction_checks.py
# ::test_one_dev_interpreter_helper fails when either walks the origins itself.
#
# The caller sets DEV_PY_CHECK (its check id) and DEV_PY_WHAT (what cannot run without the
# interpreter: "lint", "compile") for the messages. On return DEV_PYTHON names the interpreter
# to run, and RMX_DEV_PYTHON is exported when the lookup found it along the origin chain (so a
# wrapper that reads RMX_DEV_PYTHON, scripts/lint-gmd.sh, runs the same one). None found: the
# helper prints why and exits 127, which the runner reports as `could not run`, named (D2: a
# check never passes by not running).
#
# The order is bug-253's (i1e-r1-B2, L323 (2)): RMX_DEV_PYTHON, this checkout's `.venv-eval`,
# then the `.venv-eval` of the dev tree the clone was made from. A littlebig clone has no
# `.venv-eval` of its own (29 of 39 on 2026-11-27), and a GREEN clone made from a RED clone is
# two hops from the dev tree (i1e-c-S1, L327), so `origin` is walked hop by hop, as
# scripts/gmd_memdir.py walks it: local paths only, at most 5 hops, a cycle stops the walk.
# scripts/merge-master.sh still looks one hop only (bug-649, after 0.93.1).
: "${DEV_PY_CHECK:?dev-python.sh: the sourcing check sets DEV_PY_CHECK}"
: "${DEV_PY_WHAT:?dev-python.sh: the sourcing check sets DEV_PY_WHAT}"
if [ -z "${RMX_DEV_PYTHON:-}" ] && [ ! -x ./.venv-eval/bin/python ]; then
  DEV_PY_HERE=.
  DEV_PY_SEEN=
  DEV_PY_HOPS=0
  while [ "$DEV_PY_HOPS" -lt 5 ]; do
    DEV_PY_ORIGIN=$(git -C "$DEV_PY_HERE" config --get remote.origin.url) || break
    case "$DEV_PY_ORIGIN" in
      file://*) DEV_PY_ORIGIN=${DEV_PY_ORIGIN#file://} ;;
    esac
    case "$DEV_PY_ORIGIN" in
      /*) ;;
      *) break ;;                              # not a local path: no venv to find there
    esac
    case "$DEV_PY_SEEN" in
      *"|$DEV_PY_ORIGIN|"*) break ;;           # a cycle
    esac
    DEV_PY_SEEN="$DEV_PY_SEEN|$DEV_PY_ORIGIN|"
    if [ -x "$DEV_PY_ORIGIN/.venv-eval/bin/python" ]; then
      RMX_DEV_PYTHON="$DEV_PY_ORIGIN/.venv-eval/bin/python"
      export RMX_DEV_PYTHON
      break
    fi
    DEV_PY_HERE=$DEV_PY_ORIGIN
    DEV_PY_HOPS=$((DEV_PY_HOPS + 1))
  done
fi
if [ -n "${RMX_DEV_PYTHON:-}" ]; then
  if [ ! -x "$RMX_DEV_PYTHON" ]; then
    echo "$DEV_PY_CHECK: RMX_DEV_PYTHON=$RMX_DEV_PYTHON is not an executable interpreter; the $DEV_PY_WHAT cannot run" >&2
    exit 127
  fi
  DEV_PYTHON=$RMX_DEV_PYTHON
elif [ -x ./.venv-eval/bin/python ]; then
  DEV_PYTHON=./.venv-eval/bin/python
else
  echo "$DEV_PY_CHECK: no dev interpreter (RMX_DEV_PYTHON, ./.venv-eval, or a .venv-eval along the origin chain, 5 hops); the $DEV_PY_WHAT cannot run" >&2
  exit 127
fi
