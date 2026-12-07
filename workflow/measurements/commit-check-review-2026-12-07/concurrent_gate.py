"""perf-cc prototype (measurement only, run in a THROWAWAY clone): rewrite that clone's
scripts/lint-gmd.sh so its three steps (lint, anchor parity, ledger anchors) run side by side,
each one's output buffered and printed in step order, the exit still the worst of the three.
Usage: python3 concurrent_gate.py <throwaway clone>; time `RMX_CHECK_FILES=workflow/x.md
./scripts/checks/gmd-lint.sh` there; `git checkout scripts/lint-gmd.sh` to restore."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "scripts/lint-gmd.sh"
s = p.read_text()
old = s[s.index("lint_status=0\n"):s.index("if (( lint_status != 0 ||")]
new = '''T="$(mktemp -d)"
( python3 "$LINTER" --strict "${SCOPE[@]}" "$@" >"$T/1" 2>&1; echo $? >"$T/1.rc" ) &
( "$DEVPY" "$PARITY" "${PARITY_ARGS[@]}" >"$T/2" 2>&1; echo $? >"$T/2.rc" ) &
( python3 "$LEDGER" "${LEDGER_ARGS[@]}" >"$T/3" 2>&1; echo $? >"$T/3.rc" ) &
wait
cat "$T/1" "$T/2" "$T/3"
lint_status=$(cat "$T/1.rc"); parity_status=$(cat "$T/2.rc"); ledger_status=$(cat "$T/3.rc")
rm -rf "$T"
'''
p.write_text(s.replace(old, new))
