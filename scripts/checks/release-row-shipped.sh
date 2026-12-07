#!/bin/sh
# bsd-0931 check `release-row-shipped` (0931-r1-B3; .claude/checks/release-row-shipped.md): a
# commit or merge that touches workflow/releases.md or workflow/plan-of-plans.md leaves no row
# for a shipped release in releases.md's `#queue-releases` table. bsd-0931 B3: the release plan
# kept 0.93.0 as "cut, next the deploy" after it deployed, the one-home rule broken a second
# time (feedback_bookkeeping_current_state_one_home). The interim check until 35.3's generated
# views make the table a view.
#
# A row is a `| **X.Y.Z** |` line of the table under the heading that carries
# `{#queue-releases}`, up to the next heading of the same or a higher level (a version in
# another section, `#proposed-1-0`, is not judged). It is shipped when the tag `rmx--vX.Y.Z`
# exists in this repository (lightweight or annotated). The file is read from what is judged:
# the commit (RMX_CHECK_COMMIT) once made, else the index being committed (a merge's index
# holds the merge result). No releases.md there: nothing to judge.
printf '%s\n' "$RMX_CHECK_FILES" \
  | grep -Eqx 'workflow/(releases|plan-of-plans)\.md' || exit 0
REL=workflow/releases.md
if [ -n "${RMX_CHECK_COMMIT:-}" ]; then
  OBJ="$RMX_CHECK_COMMIT:$REL"
else
  OBJ=":$REL"
fi
git cat-file -e "$OBJ" 2>/dev/null || exit 0
TEXT=$(git cat-file -p "$OBJ") || {
  echo "release-row-shipped: git could not read $OBJ; the check cannot run" >&2
  exit 127
}
VERSIONS=$(printf '%s\n' "$TEXT" | awk '
  /^#+[ \t]/ {
    match($0, /^#+/); lvl = RLENGTH
    if (inq && lvl <= qlvl) inq = 0
    if ($0 ~ /\{#queue-releases\}[ \t]*$/) { inq = 1; qlvl = lvl }
    next
  }
  inq && /^\|[ \t]*\*\*[0-9]+\.[0-9]+\.[0-9]+\*\*[ \t]*\|/ {
    v = $0; sub(/^\|[ \t]*\*\*/, "", v); sub(/\*\*.*$/, "", v); print v
  }')
SHIPPED=
for V in $VERSIONS; do
  if git rev-parse -q --verify "refs/tags/rmx--v$V" >/dev/null; then
    echo "release-row-shipped: $REL #queue-releases has the row | **$V** |, and its tag rmx--v$V exists" >&2
    SHIPPED="${SHIPPED:+$SHIPPED, }$V"
  fi
done
[ -z "$SHIPPED" ] && exit 0
echo "release-row-shipped: shipped release row(s) $SHIPPED: a release that ships moves to pop-finished and is deleted here, in one commit" >&2
exit 1
