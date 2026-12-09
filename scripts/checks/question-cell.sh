#!/bin/sh
# task-I1.e check `question-cell` (L234, F4; .claude/checks/question-cell.md): a commit that
# carries workflow/bullshit/OPEN.md or CLOSED.md passes scripts/bsd-tally.py, which exits 1
# naming each BULLSHIT-level row with no question cell and each BULLSHIT or GATE row whose
# prior / reach / class cell is empty, out of set or contradictory.
# Task 35.3 D4: the findings are records (workflow/bullshit/findings/<id>.md) that OPEN.md and
# CLOSED.md render as views, and the tally reads the records, so a commit that carries only a
# record runs it too; the tally names the record (`findings/<id>.md:<line>`).
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eqx 'workflow/bullshit/((OPEN|CLOSED)\.md|findings/[^/]+\.md)' || exit 0
# A commit from before the tally existed cannot be judged: say so as `could not run` (127).
[ -f scripts/bsd-tally.py ] || { echo "question-cell: scripts/bsd-tally.py is not in this checkout" >&2; exit 127; }
exec python3 scripts/bsd-tally.py
