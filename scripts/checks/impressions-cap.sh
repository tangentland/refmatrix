#!/bin/sh
# task-I1.e check `impressions-cap` (L234, F7; .claude/checks/impressions-cap.md): a commit that
# carries workflow/bullshit/IMPRESSIONS.md keeps it at 50 lines or fewer, counted in the commit
# judged (RMX_CHECK_COMMIT, or the index while the commit is being made).
F=workflow/bullshit/IMPRESSIONS.md
CAP=50
printf '%s\n' "$RMX_CHECK_FILES" | grep -qx "$F" || exit 0
git cat-file -e "$RMX_CHECK_COMMIT:$F" || exit 0               # the commit removes it
N=$(git show "$RMX_CHECK_COMMIT:$F" | wc -l | tr -d ' ') || exit 1
if [ "$N" -gt "$CAP" ]; then
  echo "impressions-cap: $F has $N lines in this commit; the cap is $CAP" >&2
  exit 1
fi
