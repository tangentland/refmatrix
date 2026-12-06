#!/usr/bin/env bash
# Check every file this repo GENERATES against a fresh render (task 24.4 R2, d1).
#
#   1. `python -m refmatrix.modgen --check`: the mod's generated surface (mod/src/generated/*:
#      the verb-schema artifact, the tool specs and route table, the route client, the typed
#      errors, the hook arguments, the prefilter and the case tables), and the release version
#      rendered from pyproject.toml into mod/.claude-plugin/plugin.json, mod/src/version.ts and
#      the root .claude-plugin/marketplace.json entry (task 24.7 R7). Exit 1 prints a unified
#      diff per stale file; `--write` regenerates them. It also exits 1 naming each path the
#      plugin tree holds beyond the hooks module (a rule, a CLAUDE.md, a skill, a command, an
#      agent, an .mcp.json, a classic `hooks` key; task 24.7 d10).
#   2. `rmx install-hooks --check`: the installed hook config against the one generator.
#
# Both always run (one failure never hides the other); the exit is the worse of the two. Both run
# under the DEV interpreter ($RMX_DEV_PYTHON when set, else .venv-eval/bin/python; a littlebig
# clone names the dev tree's interpreter): `rmx` on PATH is the deployed build, which would check
# the deployed tree. A missing interpreter stops the gate with exit 2 and names the path.
set -u
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
PY=${RMX_DEV_PYTHON:-$ROOT/.venv-eval/bin/python}
if [ ! -x "$PY" ]; then
    echo "check-generated: no dev interpreter at $PY (set RMX_DEV_PYTHON)" >&2
    exit 2
fi
cd "$ROOT" || exit 2
rc=0
echo "== python -m refmatrix.modgen --check"
PYTHONPATH="$ROOT/src" "$PY" -m refmatrix.modgen --check || rc=1
echo "== rmx install-hooks --check"
PYTHONPATH="$ROOT/src" "$PY" -m refmatrix.cli install-hooks --check || rc=1
exit $rc
