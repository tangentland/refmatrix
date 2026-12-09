#!/bin/bash
# scripts/nightly-suite.sh — the full suite on master every night, with no agent (L559, the user,
# 2026-12-07).
#
# WHY. 0.93.0's release full suite (full-0930) found ten failures that had drifted in on master
# days before: no task runs the whole suite (L385, L404), so nothing saw them until the release.
# The user ruled a full suite on master every night, as a script with no agent, on the mini,
# compared by E line with the last nightly run; each new failure becomes a bug row the next
# morning (the lead's, from the .md this writes).
#
#   scripts/nightly-suite.sh          (launchd at 02:00: scripts/launchd/, installed by the lead)
#
# 1. Reads master's sha in the repo this script sits in (NIGHTLY_REPO overrides). If it equals
#    the sha of the last nightly run that FINISHED (workflow/review-output/nightly/last-run:
#    "<sha> <stamp>"), it writes <stamp>.md saying so and exits 0: same code, same answer.
# 2. Runs `pytest tests/` at that sha through scripts/lane-mini.sh on the mini's slot rmxtest3
#    (NIGHTLY_MINI_SLOT), with the venv ~/.venv-nightly (NIGHTLY_MINI_VENV). Why rmxtest3:
#    rmxtest1-2 are the builders' mini slots (lane-verify `#where`) and a full suite holds one for
#    ~95 minutes (full-0901: 1:34:29); rmxtest3 is the only other mini slot. Its own ~/.venv-lane
#    is the latest-versions canary (L172: anthropic 2.8, duckdb 1.5.6, httpx2 on 2026-12-07), so a
#    nightly on it would mix package drift into master's drift; ~/.venv-nightly is a thin venv over
#    the shared pinned packages, as rmxtest1-2's ~/.venv-lane is. A slot without it is refused by
#    lane-mini.sh in the slot: DID NOT RUN, with the reason in the .md.
#    LANE_GUARDS=all (chg-guards, 2026-12-08): a task run carries only the repo guards its diff can
#    turn red, so the nightly carries every one, and drift no diff touched shows within a day.
# 3. Writes workflow/review-output/nightly/<stamp>.log (the lane log) and <stamp>.md (GMD): the
#    tally, then the failures that are new, changed (same test, new E line), gone and unchanged
#    against the previous finished nightly log, each with its node id and E line
#    (scripts/nightly_compare.py, tested in tests/test_test_lanes.py). <stamp> is the date, or
#    date-HHMM when that date already has an .md. <stamp>.lane.txt keeps lane-mini.sh's own
#    output.
# Never silent: a run that cannot start or finish (mini unreachable, slot busy past
# NIGHTLY_WAIT_S, no venv, no tally line) writes that, with lane-mini.sh's exit and last lines,
# in the .md, does not move last-run (the next night tries the same sha again), and exits 3.
# Exit 0: skipped, or ran and compared (a red suite is still a comparison; the .md says it).
# Exit 2: this script could not read master's sha.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${NIGHTLY_REPO:-$(cd "$HERE/.." && pwd)}
SLOT=${NIGHTLY_MINI_SLOT:-3}
VENV=${NIGHTLY_MINI_VENV:-.venv-nightly}
PY=${NIGHTLY_PY:-python3}
OUT=$REPO/workflow/review-output/nightly
mkdir -p "$OUT" || { echo "nightly: cannot create $OUT" >&2; exit 2; }
STAMP=$(date +%F)
[ -e "$OUT/$STAMP.md" ] && STAMP=$(date +%F-%H%M)
MD=$OUT/$STAMP.md

# An .md for a night with no comparison: skipped, or did not run / did not finish.
note() {   # note <heading> <anchor> <text...>
  local head=$1 anchor=$2; shift 2
  { printf -- '---\ngmd: "0.1"\nid: nightly-%s\ntitle: "Nightly full suite %s: %s"\n' "$STAMP" "$STAMP" "$head"
    printf 'tags: [nightly, tests, full-suite]\n---\n\n# Nightly full suite %s {#root}\n\n' "$STAMP"
    printf '## %s {#%s}\n\n%s {#%s-body}\n' "$head" "$anchor" "$*" "$anchor"; } > "$MD"
  echo "nightly: $head: $* ($MD)" >&2
}

SHA=$(git -C "$REPO" rev-parse --verify "master^{commit}" 2>&1) || {
  note "Did not run" did-not-run "cannot read master's sha in \`$REPO\`: \`$SHA\`."; exit 2; }

LSHA= LSTAMP=
[ -s "$OUT/last-run" ] && read -r LSHA LSTAMP < "$OUT/last-run"
if [ "$LSHA" = "$SHA" ]; then
  note "Skipped" skipped "master \`$SHA\` is the sha of the last finished nightly run ($LSTAMP: \`$OUT/$LSTAMP.md\`); nothing ran."
  exit 0
fi
PREV=
[ -n "$LSTAMP" ] && [ -f "$OUT/$LSTAMP.log" ] && PREV=$OUT/$LSTAMP.log

NAME=nightly-$STAMP
LANE_LOG=$REPO/workflow/review-output/$NAME.log
rm -f "$LANE_LOG"
LANE_GUARDS=all MINI_LANE_SLOTS=$SLOT MINI_LANE_VENV=$VENV MINI_LANE_WAIT_S=${NIGHTLY_WAIT_S:-1800} \
  "$HERE/lane-mini.sh" "$REPO" "$SHA" "$NAME" tests/ > "$OUT/$STAMP.lane.txt" 2>&1 </dev/null
RC=$?
[ -f "$LANE_LOG" ] && mv "$LANE_LOG" "$OUT/$STAMP.log"
LANE_TAIL=$(tail -5 "$OUT/$STAMP.lane.txt" | tr '\n`' '  ')
if [ ! -s "$OUT/$STAMP.log" ] || ! head -1 "$OUT/$STAMP.log" | grep -q "sha=$SHA"; then
  note "Did not run" did-not-run "master \`$SHA\` on mini slot rmxtest$SLOT (venv ~/$VENV): lane-mini.sh exit $RC and no log of this sha came back. Its last lines: \`$LANE_TAIL\` (all of it: \`$OUT/$STAMP.lane.txt\`)."
  exit 3
fi

"$PY" "$HERE/nightly_compare.py" --log "$OUT/$STAMP.log" ${PREV:+--prev "$PREV"} --sha "$SHA" \
  --stamp "$STAMP" --slot "rmxtest$SLOT@mini ~/$VENV" --out "$MD"
CRC=$?
if [ "$CRC" -ne 0 ]; then
  [ -s "$MD" ] || note "Did not finish" did-not-finish "master \`$SHA\`: scripts/nightly_compare.py exit $CRC on \`$OUT/$STAMP.log\`; lane-mini.sh exit $RC, last lines \`$LANE_TAIL\`."
  exit 3
fi
echo "$SHA $STAMP" > "$OUT/last-run"
exit 0
