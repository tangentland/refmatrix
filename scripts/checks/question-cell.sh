#!/bin/sh
# task-I1.e check `question-cell` (L234, F4; .claude/checks/question-cell.md): a commit that
# carries workflow/bullshit/OPEN.md or CLOSED.md passes scripts/bsd-tally.py, which exits 1
# naming each BULLSHIT-level row with no question cell and each BULLSHIT or GATE row whose
# prior / reach / class cell is empty, out of set or contradictory.
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eqx 'workflow/bullshit/(OPEN|CLOSED)\.md' || exit 0
exec python3 scripts/bsd-tally.py
