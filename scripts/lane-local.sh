#!/bin/bash
# scripts/lane-local.sh — INTERIM isolated test lane on THIS workstation, six slots (local users
# rmxtest1..6, standard accounts, no sudo). Lead-built 2026-11-15 (the user: "we can add three
# rmxtest users locally too"); rmxtest4..6 added 2026-11-26 (the user: "increase the number of
# rmxtest users to 6"). Slots are split into two groups (the user,
# 2026-11-26: "break the queue into two isolated groups"): a repo's group is its line in
# scripts/lane-groups.conf (or LANE_GROUP=A|B): A = rmxtest1-3, B = rmxtest4-6. An unlisted repo is
# refused. A full suite runs only on slot 7 (LANE_GROUP=FULL, user rmxtest7), from one direct
# subagent, one run at a time (the user, 2026-11-26; ORCHESTRATION #full-suite); A and B never use it.
#
#   scripts/lane-local.sh <repo-dir> <ref> <log-name> <pytest args / test files...>
#
# The first FREE slot (its ~/lane/slot.lock, `lockf -t 0`) fetches <ref> from <repo-dir> (the dev
# tree or a littlebig clone; read access only), checks it out into a fresh worktree, and runs pytest
# as that user: own HOME, own ~/.refmatrix, own launchd domain, own TMPDIR, and NO write access to
# the live stores or their sockets (they belong to tholley, mode 755 / socket 600). Packages: the
# slot's thin ~/.venv-lane over .venv-eval's site-packages (same versions as the local verify runs).
# Worktrees go under ~/lane/runs.noindex: Spotlight skips a `.noindex` folder, and on 2026-11-26 its
# mdworkers indexing each fresh worktree took ~200% CPU against ~139% for the tests themselves.
# HF_HUB_OFFLINE=1, PYTHONPATH=<worktree>/src. The log is copied to
# <repo-dir>/workflow/review-output/<log-name>.log. Exit code = pytest's.
# All slots busy → waits (15 s polls) up to LOCAL_LANE_WAIT_S (default 3600), then exit 4.
set -u
REPO=$(cd "${1:?repo dir}" && pwd); REF=${2:?ref}; NAME=${3:?log name}; shift 3
# a log name is one path component: "/" would make mktemp and `git worktree add` fail (bug-273)
NAME=$(printf '%s' "$NAME" | tr '/ ' '--')
[ $# -gt 0 ] || { echo "local-lane: no test files given" >&2; exit 2; }
SHA=$(git -C "$REPO" rev-parse --verify "$REF^{commit}") || { echo "local-lane: bad ref $REF" >&2; exit 2; }
# The lane already passes `-q -p no:cacheprovider`. A caller's own `-q` made it `-qq`, which drops
# the test runner's summary line, so reports were counted from progress dots (bug-341,
# 2026-11-26). Those two are dropped from the caller's args; every other argument passes through.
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
ARGS=$(printf '%q ' "${_kept[@]}")
# Per-clone cap (the user, 2026-11-26: "we seem to be having management issues with the subagents
# like time management"): one review queued ~25 runs on the six shared slots and four tracks waited
# behind it. A run beyond LANE_MAX_PER_REPO (default 3) for the same <repo-dir> is refused, loudly,
# instead of queued. Each run holds one file named by its pid under a per-repo directory; dead
# pids are pruned first. (pgrep was tried and over-counted: a `timeout` wrapper and this script's
# own $(…) subshells carry the same command line.)
CONF="$(cd "$(dirname "$0")" && pwd)/lane-groups.conf"
GROUP=${LANE_GROUP:-$(awk -v r="$REPO" '$1 !~ /^#/ && $2 == r {print $1; exit}' "$CONF" 2>/dev/null)}
# An unlisted /Volumes/littlebig/refmatrix-* clone takes its group from its name (L337, 2026-11-29:
# lane-groups.conf edits were a commit of their own per dispatch): an i1/h1/b1 token is A, else B.
if [ -z "$GROUP" ] && [[ "$REPO" == /Volumes/littlebig/refmatrix-* ]]; then
  if [[ "${REPO##*/}" =~ (^|-)(i1|h1|b1)[a-z0-9.]*($|-) ]]; then GROUP=A; else GROUP=B; fi
fi
case "$GROUP" in
  A) SLOTS="1 2 3";; B) SLOTS="4 5 6";;
  FULL) SLOTS="7";;   # the full-suite slot (L286): one direct subagent, one run at a time
  *) echo "local-lane: no lane group for $REPO — add it to $CONF (A or B), or set LANE_GROUP — DID NOT RUN" >&2; exit 2;;
esac
MAX=${LANE_MAX_PER_REPO:-3}
HOLD=/private/tmp/lane-local-holds/$(printf '%s' "$REPO" | shasum | cut -c1-12)
mkdir -p "$HOLD"
for f in "$HOLD"/*; do [ -e "$f" ] || continue; kill -0 "${f##*/}" 2>/dev/null || rm -f "$f"; done
active=$(ls "$HOLD" | wc -l | tr -d ' ')
if [ "$active" -ge "$MAX" ]; then
  echo "local-lane: $active runs already active for $REPO (cap LANE_MAX_PER_REPO=$MAX) — DID NOT RUN; wait for one to finish" >&2
  exit 5
fi
echo "$REPO $NAME" > "$HOLD/$$"; trap 'rm -f "$HOLD/$$"' EXIT
# The run's PATH: MacPorts first and no Homebrew (the user, 2026-11-29: "I would prefer to not
# use homebrews python3"). A slot inherited the caller's PATH, where ~/.bash_profile's `brew
# shellenv` puts /opt/homebrew/bin first, so a test's bare `python3` was Homebrew's 3.14.5.
# Now it is MacPorts' python3.14, as on the mini (lane-mini.sh). The rest of the PATH is kept.
LANE_PATH="/opt/local/bin:/opt/local/sbin:$(printf '%s' "$PATH" | tr ':' '\n' | awk '$0 !~ /^\/opt\/(homebrew|local)\// && $0 != "" ' | paste -sd: -)"
WAIT=${LOCAL_LANE_WAIT_S:-3600}; waited=0
while :; do
  for n in $SLOTS; do
    U=rmxtest$n
    sudo -n -H -u "$U" env PATH="$LANE_PATH" bash -c "
      set -u
      mkdir -p ~/lane/runs.noindex ~/lane/logs
      exec /usr/bin/lockf -t 0 ~/lane/slot.lock bash -c '
        set -u
        WT=\$(mktemp -d ~/lane/runs.noindex/$NAME.XXXX)
        git -C ~/lane/refmatrix fetch -q \"$REPO\" $SHA 2>/dev/null || git -C ~/lane/refmatrix fetch -q \"$REPO\" \"+refs/heads/*:refs/remotes/src/*\"
        git -C ~/lane/refmatrix worktree add -q --detach \"\$WT\" $SHA || { echo \"local-lane: checkout of $SHA failed\"; exit 2; }
        ln -sfn ~/.venv-lane \"\$WT/.venv-eval\"
        cd \"\$WT\"
        LOG=~/lane/logs/$NAME.log
        { echo \"# local-lane slot=\$(whoami) sha=$SHA start=\$(date +%F\ %T) load=\$(sysctl -n vm.loadavg)\"
          HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONPATH=\"\$WT/src\" ~/.venv-lane/bin/python -m pytest -q -p no:cacheprovider $ARGS
          echo \"exit \$?\"; } > \"\$LOG\" 2>&1
        RC=\$(tail -1 \"\$LOG\" | awk \"{print \\\$2}\")
        cd ~ && git -C ~/lane/refmatrix worktree remove --force \"\$WT\"
        exit \${RC:-1}
      '
    "
    RC=$?
    if [ "$RC" -ne 75 ]; then
      mkdir -p "$REPO/workflow/review-output"
      sudo -n cat "/Users/$U/lane/logs/$NAME.log" > "$REPO/workflow/review-output/$NAME.log" 2>/dev/null \
        || echo "local-lane: could not copy the log back from $U" >&2
      head -1 "$REPO/workflow/review-output/$NAME.log" 2>/dev/null; tail -2 "$REPO/workflow/review-output/$NAME.log" 2>/dev/null
      exit "$RC"
    fi
  done
  [ "$waited" -ge "$WAIT" ] && { echo "local-lane: group $GROUP slots ($SLOTS) busy for ${WAIT}s — DID NOT RUN" >&2; exit 4; }
  sleep 15; waited=$((waited+15))
done
