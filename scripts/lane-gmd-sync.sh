#!/bin/bash
# scripts/lane-gmd-sync.sh [local|mini|all] — give every lane slot an up-to-date checkout of the
# upstream GMD repo at ~/claude_tools/gmd, cloned on first use and fast-forwarded after that.
#
# Why (2026-11-29, the user: "checkout gmd on the mini's rmxtest accounts", then "fix the local
# slots"): the bug-179 tests read the upstream linter's history from ~/claude_tools/gmd (or
# GMD_UPSTREAM). No lane account had a checkout, so on the mini 6 of bug-297's 13 failures were
# "upstream GMD repo not found at /Users/rmxtest1/claude_tools/gmd". Run this again after any
# upstream change, or a lane tests against an old linter.
#
#   local: rmxtest1..LOCAL_LANE_SLOTS+1 on this workstation (the six lane slots and the full-suite
#          slot 7), cloned from SRC as each slot user (slots trust any repo: safe.directory = *).
#   mini:  SRC's branches pushed to the bare mirror /Users/Shared/rmx-lane/gmd.git (created on
#          first use), then rmxtest1..3 each clone or pull it, with the mirror in safe.directory.
# Fails loud: any slot that cannot be brought to SRC's main sha is named, and the exit is 1.
set -u
SRC=${GMD_SRC:-/Users/tholley/claude_tools/gmd}
WHAT=${1:-all}
WANT=$(git -C "$SRC" rev-parse --verify main^{commit}) || { echo "lane-gmd-sync: no main in $SRC" >&2; exit 2; }
bad=0
sync_local() {
  local last=$(( ${LOCAL_LANE_SLOTS:-6} + 1 )) n u got
  for n in $(seq 1 "$last"); do
    u=rmxtest$n
    id "$u" >/dev/null 2>&1 || continue
    got=$(sudo -n -H -u "$u" bash -c "
      set -e
      mkdir -p ~/claude_tools
      if [ -d ~/claude_tools/gmd/.git ]; then
        git -C ~/claude_tools/gmd fetch -q '$SRC' main && git -C ~/claude_tools/gmd merge -q --ff-only FETCH_HEAD
      else
        git clone -q --no-hardlinks '$SRC' ~/claude_tools/gmd
      fi
      git -C ~/claude_tools/gmd rev-parse HEAD" 2>&1 | tail -1)
    if [ "$got" = "$WANT" ]; then echo "lane-gmd-sync: local $u at ${WANT:0:8}"
    else echo "lane-gmd-sync: local $u NOT at ${WANT:0:8}: $got" >&2; bad=1; fi
  done
}
sync_mini() {
  local SSH=(ssh -n -o BatchMode=yes -o ForwardX11=no -o ConnectTimeout=10) n got
  "${SSH[@]}" rmxtest@mini 'test -d /Users/Shared/rmx-lane/gmd.git || git init -q --bare /Users/Shared/rmx-lane/gmd.git' \
    || { echo "lane-gmd-sync: mini unreachable — mini NOT synced" >&2; bad=1; return; }
  GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ForwardX11=no" \
    git -C "$SRC" push -q -f rmxtest@mini:/Users/Shared/rmx-lane/gmd.git 'refs/heads/*:refs/heads/*' </dev/null \
    || { echo "lane-gmd-sync: push to the mini's mirror failed" >&2; bad=1; return; }
  "${SSH[@]}" rmxtest@mini 'git -C /Users/Shared/rmx-lane/gmd.git symbolic-ref HEAD refs/heads/main && chmod -R a+rX /Users/Shared/rmx-lane/gmd.git'
  for n in 1 2 3; do
    got=$("${SSH[@]}" "rmxtest$n@mini" '
      set -e
      M=/Users/Shared/rmx-lane/gmd.git
      git config --global --get-all safe.directory | awk -v m="$M" "\$0==m{f=1} END{exit !f}" || git config --global --add safe.directory "$M"
      mkdir -p ~/claude_tools
      if [ -d ~/claude_tools/gmd/.git ]; then git -C ~/claude_tools/gmd pull -q --ff-only "$M" main
      else git clone -q "$M" ~/claude_tools/gmd; fi
      git -C ~/claude_tools/gmd rev-parse HEAD' 2>&1 | tail -1)
    if [ "$got" = "$WANT" ]; then echo "lane-gmd-sync: mini rmxtest$n at ${WANT:0:8}"
    else echo "lane-gmd-sync: mini rmxtest$n NOT at ${WANT:0:8}: $got" >&2; bad=1; fi
  done
}
case "$WHAT" in
  local) sync_local ;;
  mini) sync_mini ;;
  all) sync_local; sync_mini ;;
  *) echo "usage: lane-gmd-sync.sh [local|mini|all]" >&2; exit 2 ;;
esac
exit "$bad"
