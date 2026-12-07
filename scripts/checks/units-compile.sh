#!/bin/sh
# bsd-0931 check `units-compile` (0931-CF1, bug-646; .claude/checks/units-compile.md): a commit
# or merge that touches an instruction unit's source compiles both layers of this checkout, as
# `rmx install-hooks` would, and a refused unit stops it. Three times a skill section that feeds
# an inject unit grew past the 2,000 B cap (ADR-0007 #contract) and landed, because the GMD lint
# and the other commit checks stay green on it (e5940bfd, bsd-0931 B1, bug-646); only
# `install-hooks --check` or `--apply` saw the refusal, after the merge.
#
# It fires when RMX_CHECK_FILES holds a path under src/refmatrix/templates/ (the packaged layer)
# or .claude/{skills,triggers,checks,rules,agents,practices}/ (the local layer and the installed
# copies). The compile is `instructions.compile_layers(instructions.load_layers("."))` under
# the dev interpreter with PYTHONPATH=src, so it is THIS checkout's compiler over THIS
# checkout's templates, never the deployed package (~0.3 s). It compiles the working tree, as
# gmd-lint lints it: a partial stage is judged by the files on disk. The interpreter comes from
# the one shared lookup, scripts/checks/dev-python.sh (bug-253's walk); none found is exit 127,
# which the runner reports as `could not run`, named.
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eq '^(src/refmatrix/templates/|\.claude/(skills|triggers|checks|rules|agents|practices)/)' \
  || exit 0
if [ ! -f ./src/refmatrix/instructions.py ]; then
  echo "units-compile: ./src/refmatrix/instructions.py is not in this checkout; the compile cannot run" >&2
  exit 127
fi
[ -f ./scripts/checks/dev-python.sh ] || {
  echo "units-compile: ./scripts/checks/dev-python.sh is not in this checkout; no dev interpreter lookup, the compile cannot run" >&2
  exit 127
}
DEV_PY_CHECK=units-compile
DEV_PY_WHAT=compile
. ./scripts/checks/dev-python.sh
PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1 exec "$DEV_PYTHON" -c '
import os, sys
try:
    from refmatrix import instructions
except Exception as e:
    print(f"units-compile: cannot import refmatrix.instructions from ./src "
          f"({type(e).__name__}: {e}); the compile cannot run", file=sys.stderr)
    sys.exit(127)
src = os.path.realpath("src")
if not os.path.realpath(instructions.__file__).startswith(src + os.sep):
    print(f"units-compile: refmatrix.instructions came from {instructions.__file__}, not this "
          "checkout'"'"'s ./src; the compile cannot run", file=sys.stderr)
    sys.exit(127)
try:
    instructions.compile_layers(instructions.load_layers("."))
except instructions.CompileRefused as e:
    print(f"units-compile: the instruction units of this working tree do not compile; "
          f"{len(e.errors)} refused:", file=sys.stderr)
    for err in e.errors:
        print(f"refused {err}", file=sys.stderr)
    sys.exit(1)
'
