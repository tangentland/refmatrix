#!/bin/bash
# scripts/lane-mini.sh — INTERIM macOS test lane on the Mac mini, until T0.9 (d) ships
# scripts/test-lane-host.sh. Lead-built 2026-11-15 ("setup the macmini to run test now"; the
# user approved three isolated test users).
#
#   scripts/lane-mini.sh <repo-dir> <ref> <log-name> <pytest args / test files...>
#
# Slots: rmxtest1..2 on the mini (rmxtest3 is the canary, L172), standard users (no sudo), each with its own home, launchd
# domain, clone (~/lane/refmatrix) and thin venv (~/.venv-lane over the shared pinned venv in
# /Users/Shared/rmx-lane/venv). <ref> is pushed once (as the setup account rmxtest) to the shared
# mirror /Users/Shared/rmx-lane/refmatrix.git as refs/lane/<log-name>; the first FREE slot (its
# ~/lane/slot.lock, taken with `lockf -t 0`) checks it out into a fresh worktree, runs pytest with
# HF_HUB_OFFLINE=1 and PYTHONPATH=<worktree>/src, then removes the worktree. The log comes back to
# <repo-dir>/workflow/review-output/<log-name>.log. Exit code = pytest's.
# Fails loud: unreachable mini → exit 3 "DID NOT RUN"; all slots busy → waits, polling every 15 s,
# up to MINI_LANE_WAIT_S (default 120), then falls back to scripts/lane-local.sh with the same
# args, said on stderr and on the local log's head line (`fallback=mini: ...`). bug-720
# (2026-12-08, seen 3): the old rule waited up to an hour and never fell back. It was written on
# 2026-11-15 when three mini slots served one or two agents, so a run asked for the mini stayed on
# the mini and kept load off this workstation. Two verify slots now serve every agent, and agents
# waited 10-40 min (one was killed at the Bash cap with no log) while local slots sat free. The
# local slots are isolated users too, and the fallback is said, not silent, so the rule can go.
# A caller that names its slots (MINI_LANE_SLOTS: the nightly) never falls back: exit 4.
# ssh dropped (255) → the exit is read from the copied log's `exit N` line, else exit 5 "RUN STATE UNKNOWN".
# Parity with lane-local.sh (the mini was away 2026-11-24 to 11-29; the local lane gained three rules
# in that time, ported here 2026-11-29): bug-341's `-q` / `-p no:cacheprovider` strip, the
# per-clone run cap, and the lane-groups.conf registration. The cap's hold directory is the local
# lane's, so the cap counts a clone's runs on both lanes together. bug-336's `runs.noindex` is not
# needed: Spotlight indexing is off on the mini's /Users volume (`mdutil -s /Users`, 2026-11-29).
# Two knobs for the nightly full suite (L559, scripts/nightly-suite.sh), unset for every other run:
# MINI_LANE_SLOTS (default "1 2", the verify slots) names the slot numbers to try, so the nightly
# takes rmxtest3 and never holds a builder's slot for ~95 minutes; MINI_LANE_VENV (default
# .venv-lane) names the venv under the slot's HOME, so the nightly runs rmxtest3 on a venv over
# the shared pinned packages (~/.venv-nightly) instead of the canary's latest-versions
# ~/.venv-lane. A slot without that venv is refused in the slot, before any checkout: DID NOT RUN.
set -u
SLOTS=${MINI_LANE_SLOTS:-1 2}
VENV=${MINI_LANE_VENV:-.venv-lane}
[[ "$SLOTS" =~ ^[0-9]+( [0-9]+)*$ ]] || { echo "mini-lane: MINI_LANE_SLOTS='$SLOTS' is not a list of slot numbers — DID NOT RUN" >&2; exit 2; }
[[ "$VENV" =~ ^[.A-Za-z0-9_-]+$ ]] || { echo "mini-lane: MINI_LANE_VENV='$VENV' is not a directory name under the slot's HOME — DID NOT RUN" >&2; exit 2; }
# The repo guards' mode (chg-guards; below), refused before any ssh: a typo is never a mode.
case "${LANE_GUARDS:-}" in
  ""|0|all) ;;
  *) echo "mini-lane: LANE_GUARDS='${LANE_GUARDS:-}' is not a mode (unset: by the branch's diff; all: every guard; 0: none) — DID NOT RUN" >&2; exit 2;;
esac
REPO=$(cd "${1:?repo dir}" && pwd); REF=${2:?ref}; NAME=${3:?log name}; shift 3
ORIG_ARGS=("$@")   # bug-720: the local fallback gets the caller's args as given
# a log name is one path component: "/" would make mktemp and `git worktree add` fail (bug-273)
NAME=$(printf '%s' "$NAME" | tr '/ ' '--')
[ $# -gt 0 ] || { echo "mini-lane: no test files given" >&2; exit 2; }
# The lane already passes `-q -p no:cacheprovider`; a caller's own `-q` made it `-qq`, which drops
# pytest's summary line (bug-341, seen on the local lane 2026-11-26, and on the mini's first run
# after its return, 2026-11-29). Those two are dropped from the caller's args.
_kept=()
_skip_next=0
for _a in "$@"; do
    if [ "$_skip_next" = 1 ]; then
        _skip_next=0
        [ "$_a" = "no:cacheprovider" ] && continue
        _kept+=("-p")
    fi
    case "$_a" in
        -q) continue ;;
        -p) _skip_next=1; continue ;;
    esac
    _kept+=("$_a")
done
[ "$_skip_next" = 1 ] && _kept+=("-p")
[ ${#_kept[@]} -gt 0 ] || { echo "mini-lane: no test files given" >&2; exit 2; }
# A repo must be registered in lane-groups.conf (either group; the mini's two slots are shared by A
# and B), as on the local lane: the lead registers each clone when it dispatches the agent.
CONF="$(cd "$(dirname "$0")" && pwd)/lane-groups.conf"
GROUP=${LANE_GROUP:-$(awk -v r="$REPO" '$1 !~ /^#/ && $2 == r {print $1; exit}' "$CONF" 2>/dev/null)}
# An unlisted /Volumes/littlebig/refmatrix-* clone takes its group from its name (L337, 2026-11-29:
# lane-groups.conf edits were a commit of their own per dispatch): an i1/h1/b1 token is A, else B.
if [ -z "$GROUP" ] && [[ "$REPO" == /Volumes/littlebig/refmatrix-* ]]; then
  if [[ "${REPO##*/}" =~ (^|-)(i1|h1|b1)[a-z0-9.]*($|-) ]]; then GROUP=A; else GROUP=B; fi
fi
case "$GROUP" in
  A|B) ;;
  *) echo "mini-lane: no lane group for $REPO — add it to $CONF (A or B), or set LANE_GROUP — DID NOT RUN" >&2; exit 2;;
esac
# Per-clone cap (LANE_MAX_PER_REPO, default 3), counted with the local lane's runs of the same clone.
MAX=${LANE_MAX_PER_REPO:-3}
HOLD=${LANE_HOLD_ROOT:-/private/tmp/lane-local-holds}/$(printf '%s' "$REPO" | shasum | cut -c1-12)
mkdir -p "$HOLD"
for f in "$HOLD"/*; do [ -e "$f" ] || continue; kill -0 "${f##*/}" 2>/dev/null || rm -f "$f"; done
active=$(ls "$HOLD" | wc -l | tr -d ' ')
if [ "$active" -ge "$MAX" ]; then
  echo "mini-lane: $active runs already active for $REPO (cap LANE_MAX_PER_REPO=$MAX, both lanes) — DID NOT RUN; wait for one to finish" >&2
  exit 5
fi
echo "$REPO $NAME mini" > "$HOLD/$$"; trap 'rm -f "$HOLD/$$"' EXIT
# Keepalives (bug-280, 2026-11-15): four lane clients sat ESTABLISHED for hours on half-open
# TCP connections after the mini's sshd sessions were gone (remote runs finished, logs
# complete); without ServerAlive the client never notices a dead peer. ~60 s to give up.
# No ssh/scp/push here may read the CALLER's stdin (bug-283: a driver looping over a list on
# stdin lost the rest of it to the reachability ssh): -n or </dev/null on each; the run's own
# ssh reads only its heredoc.
SSH=(ssh -o BatchMode=yes -o ForwardX11=no -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
SHA=$(git -C "$REPO" rev-parse --verify "$REF^{commit}") || { echo "mini-lane: bad ref $REF" >&2; exit 2; }
"${SSH[@]}" -n rmxtest@mini true 2>/dev/null || { echo "mini-lane: mini unreachable — DID NOT RUN" >&2; exit 3; }
GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ForwardX11=no" \
  git -C "$REPO" push -q -f rmxtest@mini:/Users/Shared/rmx-lane/refmatrix.git "$SHA:refs/lane/$NAME" </dev/null 2>&1 \
  | grep -v 'X11\|cargo' >&2
# bug-417 (2026-11-30): the tests marked `repo_guard` at $SHA (which ones: below) join a run
# that names a whole test file, as on the local lane (scripts/repo-guards.py; a run that cannot list them does not
# run); a run of node ids only gets none (amendment 3), and so does a file run that -k, -m,
# --deselect or --ignore narrows (`filtered`; bsd-0900's confirm S1). Log line 2 says which.
# L608 (0940-CF1, 2026-12-08; amends process v2's opt-in): a task run carries the guards by
# default, as on the local lane. chg-guards (2026-12-08): by default only the guards the
# branch's diff can turn red (repo-guards.py, by labels; line 2 says which); LANE_GUARDS=all
# every guard (the nightly), LANE_GUARDS=0 none; any other value is refused.
NGUARD=0; GUARD_NOTE=" (LANE_GUARDS=0: the run opted out)"; KIND=
if [ "${LANE_GUARDS:-}" != 0 ]; then
  _MODE=; [ "${LANE_GUARDS:-}" = all ] && _MODE=--all
  GUARDS=$(python3 "$(cd "$(dirname "$0")" && pwd)/repo-guards.py" $_MODE "$REPO" "$SHA" "${_kept[@]}") \
    || { echo "mini-lane: the repo-wide guards at $SHA could not be listed (scripts/repo-guards.py) — DID NOT RUN" >&2; exit 2; }
  KIND=$(printf '%s\n' "$GUARDS" | sed -n 1p)
  # line 2 is the why; it lands in the slot's heredoc, so only plain characters pass
  WHY=$(printf '%s\n' "$GUARDS" | sed -n 2p | sed 's/^# //' | tr -cd 'A-Za-z0-9 .,:;()=+/_-')
  while IFS= read -r _g; do
    case "$_g" in ""|"#"*) continue;; esac
    _kept+=("$_g"); NGUARD=$((NGUARD+1))
  done < <(printf '%s\n' "$GUARDS" | sed -n '3,$p')
  case "$KIND" in
    node-only|filtered) GUARD_NOTE=" ($KIND run: not a verify run)";;
    *) GUARD_NOTE=" by scripts/repo-guards.py ($WHY)";;
  esac
fi
ARGS=$(printf '%q ' "${_kept[@]}")
WAIT=${MINI_LANE_WAIT_S:-120}; waited=0
while :; do
  for n in $SLOTS; do   # default 1 2: rmxtest3 is the latest-versions canary (L172), never a verify slot
    U=rmxtest$n
    "${SSH[@]}" "$U@mini" "bash -s" <<EOF 2>&1 | grep -v 'X11 forwarding\|cargo/env'
set -u
# sshd gives a command session /usr/bin:/bin:/usr/sbin:/sbin, so the run found no rg (bug-297's
# "needs rg" SkipGate) and Apple's python3 3.9. MacPorts first, as on this workstation's slots:
# rg 16 and python3 = MacPorts python314 (installed and selected 2026-11-29). Then the slot's own
# ~/.local/bin: Claude Code's native install, which tests/test_mod_gates.py runs as claude plugin
# test mod (bug-614: installed per lane user 2026-12-08, the user's go; the local slots get
# tholley's from the PATH they inherit). This heredoc is unquoted: no backtick or dollar-paren
# in a comment here, or the workstation runs it while expanding (bug-689).
export PATH=/opt/local/bin:/opt/local/sbin:\$HOME/.local/bin:\$PATH
mkdir -p ~/lane/runs ~/lane/logs
/usr/bin/lockf -t 0 ~/lane/slot.lock bash -c '
  set -u
  [ -x ~/$VENV/bin/python ] || { echo "mini-lane: \$(whoami) has no ~/$VENV/bin/python — DID NOT RUN"; exit 2; }
  WT=\$(mktemp -d ~/lane/runs/$NAME.XXXX)
  git -C ~/lane/refmatrix fetch -q /Users/Shared/rmx-lane/refmatrix.git "refs/lane/$NAME" \
    && git -C ~/lane/refmatrix worktree add -q --detach "\$WT" $SHA || { echo "mini-lane: checkout failed"; exit 2; }
  ln -sfn ~/$VENV "\$WT/.venv-eval"
  cd "\$WT"
  LOG=~/lane/logs/$NAME.log
  # The mini login gets launchd maxfiles soft=256 (hard unlimited); a 163-file verify set
  # hit EMFILE at ~65% and pytest died in sessionfinish with no summary (green-315,
  # 2026-11-15, bug-279). Raise the soft limit to match this workstation; fail loudly if refused.
  ulimit -n 65536 || { echo "mini-lane: cannot raise open-file limit (soft \$(ulimit -n))"; exit 2; }
  { echo "# mini-lane slot=\$(whoami) sha=$SHA host=\$(hostname) macOS \$(sw_vers -productVersion) py=\$(~/$VENV/bin/python -V 2>&1) venv=$VENV start=\$(date "+%F %T") load=\$(sysctl -n vm.loadavg) nofile=\$(ulimit -n)"
    echo "# mini-lane repo guards added: $NGUARD$GUARD_NOTE"
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONPATH="\$WT/src" ~/$VENV/bin/python -m pytest -q -p no:cacheprovider $ARGS
    echo "exit \$?"; } > "\$LOG" 2>&1
  RC=\$(tail -1 "\$LOG" | awk "{print \\\$2}")
  cd ~ && git -C ~/lane/refmatrix worktree remove --force "\$WT"
  exit \${RC:-1}
'
EOF
    RC=${PIPESTATUS[0]}
    if [ "$RC" -ne 75 ]; then   # 75 = EX_TEMPFAIL from lockf -t 0: slot busy
      mkdir -p "$REPO/workflow/review-output"
      scp -q -o ForwardX11=no "$U@mini:lane/logs/$NAME.log" </dev/null "$REPO/workflow/review-output/$NAME.log" 2>/dev/null \
        || echo "mini-lane: could not copy the log back from $U" >&2
      head -1 "$REPO/workflow/review-output/$NAME.log" 2>/dev/null; tail -2 "$REPO/workflow/review-output/$NAME.log" 2>/dev/null
      if [ "$RC" -eq 255 ]; then   # ssh itself failed (bug-280): pytest's own verdict is the log's last line
        LRC=$(tail -1 "$REPO/workflow/review-output/$NAME.log" 2>/dev/null | awk '$1=="exit"{print $2}')
        if [ -n "$LRC" ]; then echo "mini-lane: ssh to $U dropped after the run finished; exit taken from the log ($LRC)" >&2; exit "$LRC"; fi
        echo "mini-lane: ssh to $U dropped and the log has no exit line — RUN STATE UNKNOWN" >&2; exit 5
      fi
      exit "$RC"
    fi
  done
  if [ "$waited" -ge "$WAIT" ]; then
    [ -n "${MINI_LANE_SLOTS:-}" ] && { echo "mini-lane: slots ($SLOTS) busy for ${WAIT}s — DID NOT RUN" >&2; exit 4; }
    echo "mini-lane: both mini verify slots ($SLOTS) busy for ${WAIT}s — falling back to scripts/lane-local.sh with the same args (bug-720)" >&2
    rm -f "$HOLD/$$"; trap - EXIT   # the local lane takes its own hold under the same per-clone cap
    LANE_FALLBACK_FROM=mini LANE_FALLBACK_WAITED=$WAIT \
      exec "$(cd "$(dirname "$0")" && pwd)/lane-local.sh" "$REPO" "$REF" "$NAME" "${ORIG_ARGS[@]}"
  fi
  sleep 15; waited=$((waited+15))
done
