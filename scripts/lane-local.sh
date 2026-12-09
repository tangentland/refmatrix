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
#
# The FULL runner mode (task-29.4 #r9 item 3, 29.4d; row-4 ruling 1, 2026-11-26): with
# LANE_RUNNER=ptest, accepted only with LANE_GROUP=FULL, the args are the runner's, and the slot
# runs `scripts/ptest.sh --name <log-name> <args>` in its worktree in place of plain pytest. The
# run directory the runner writes there (workflow/review-output/<log-name>/) went with the
# worktree, so plain mode could not produce T0 R7.4's leg S. After the runner exits and before the
# worktree is removed, the slot takes the worktree's `git status --porcelain` over R7.4's paths
# into the run directory as worktree-status.txt (its first line names the sha and says the status
# was taken, so an empty status is never read as a missing one) and archives the directory; the
# caller unpacks it into <repo-dir>/workflow/review-output/<log-name>/. Exit = the runner's; a
# status that cannot be taken or a run directory that does not come back is exit 3, DID NOT
# COMPLETE, with the reason on stderr. Without LANE_RUNNER nothing changes; with group A or B it
# is refused. LANE_HOLD_ROOT moves the per-clone cap's hold directory (tests/test_test_lanes.py).
set -u
REPO=$(cd "${1:?repo dir}" && pwd); REF=${2:?ref}; NAME=${3:?log name}; shift 3
# a log name is one path component: "/" would make mktemp and `git worktree add` fail (bug-273)
NAME=$(printf '%s' "$NAME" | tr '/ ' '--')
[ $# -gt 0 ] || { echo "local-lane: no test files given" >&2; exit 2; }
SHA=$(git -C "$REPO" rev-parse --verify "$REF^{commit}") || { echo "local-lane: bad ref $REF" >&2; exit 2; }
# The repo guards' mode (chg-guards; below), refused before anything starts.
case "${LANE_GUARDS:-}" in
  ""|0|all) ;;
  *) echo "local-lane: LANE_GUARDS='${LANE_GUARDS:-}' is not a mode (unset: by the branch's diff; all: every guard; 0: none) — DID NOT RUN" >&2; exit 2;;
esac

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
# bug-720: lane-mini.sh falls back here when both mini verify slots stay busy, and the log's head
# line says so. LANE_FALLBACK_FROM / LANE_FALLBACK_WAITED are its knobs, set by it alone.
HEAD_NOTE=
if [ -n "${LANE_FALLBACK_FROM:-}${LANE_FALLBACK_WAITED:-}" ]; then
  [ "${LANE_FALLBACK_FROM:-}" = mini ] && [[ "${LANE_FALLBACK_WAITED:-}" =~ ^[0-9]+$ ]] \
    || { echo "local-lane: LANE_FALLBACK_FROM='${LANE_FALLBACK_FROM:-}' LANE_FALLBACK_WAITED='${LANE_FALLBACK_WAITED:-}' are lane-mini.sh's fallback knobs (mini, seconds) — DID NOT RUN" >&2; exit 2; }
  HEAD_NOTE=" fallback=mini: both mini verify slots busy for ${LANE_FALLBACK_WAITED}s (bug-720)"
fi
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
# bug-417 (2026-11-30): the tests marked `repo_guard` at $SHA (which ones: below) join a group
# run that names a whole test file (a verify set), so no verify set omits a repo-wide guard (the
# lane-verify skill's hand list of nine missed test_plan7_10_remedy_r4, bug-416).
# scripts/repo-guards.py prints the run's kind, its why, then the marked tests the args do not
# already select; a run that
# cannot list them does not run. A run of node ids only (a red, mutant or seen-failing run)
# gets none (amendment 3: ~10 min of guards on a seconds-long run), and so does a file run that
# -k, -m, --deselect or --ignore narrows (`filtered`: pytest would drop the guards; bsd-0900's
# confirm S1): the args decide, no flag.
# The FULL slot runs the whole suite and needs none added. Log line 2 says which.
# L608 (0940-CF1, 2026-12-08; amends process v2's opt-in of 2026-11-30): a task run (its own
# tests at its sha) carries the guards by default, so a change that turns a repo guard red
# fails the task's own run instead of merging green (bug-416, bug-699, bug-701, 634-B2).
# chg-guards (2026-12-08; L609's cost): by default a run carries only the guards the branch's
# diff (git merge-base master <sha>..<sha>) can turn red, by each guard's labels (`code`,
# `process`) and the reads the census sees; repo-guards.py says which on line 2.
# LANE_GUARDS=all adds every guard (the nightly, the release); LANE_GUARDS=0 adds none (a run
# before the final one, L609). Any other value is refused (above): a typo is never a mode.
NGUARD=0; GUARD_NOTE=" by scripts/repo-guards.py"
if [ "$GROUP" = FULL ]; then
  GUARD_NOTE=" (FULL: the whole suite)"
elif [ "${LANE_GUARDS:-}" = 0 ]; then
  GUARD_NOTE=" (LANE_GUARDS=0: the run opted out)"
else
  _MODE=; [ "${LANE_GUARDS:-}" = all ] && _MODE=--all
  GUARDS=$(python3 "$(cd "$(dirname "$0")" && pwd)/repo-guards.py" $_MODE "$REPO" "$SHA" ${_kept[@]+"${_kept[@]}"}) \
    || { echo "local-lane: the repo-wide guards at $SHA could not be listed (scripts/repo-guards.py) — DID NOT RUN" >&2; exit 2; }
  KIND=$(printf '%s\n' "$GUARDS" | sed -n 1p)
  # line 2 is the why; it lands in the slot's command, so only plain characters pass
  WHY=$(printf '%s\n' "$GUARDS" | sed -n 2p | sed 's/^# //' | tr -cd 'A-Za-z0-9 .,:;()=+/_-')
  while IFS= read -r _g; do
    case "$_g" in ""|"#"*) continue;; esac
    _kept+=("$_g"); NGUARD=$((NGUARD+1))
  done < <(printf '%s\n' "$GUARDS" | sed -n '3,$p')
  case "$KIND" in
    node-only|filtered) GUARD_NOTE=" ($KIND run: not a verify run)";;
    *) GUARD_NOTE=" by scripts/repo-guards.py ($WHY)";;
  esac
  ARGS=$(printf '%q ' "${_kept[@]}")
fi
RUNNER=${LANE_RUNNER:-}
if [ -n "$RUNNER" ]; then
  [ "$RUNNER" = ptest ] || { echo "local-lane: LANE_RUNNER=$RUNNER is not a runner this lane knows (ptest) — DID NOT RUN" >&2; exit 2; }
  [ "$GROUP" = FULL ] || { echo "local-lane: LANE_RUNNER is the full-suite slot's mode (LANE_GROUP=FULL); group $GROUP runs plain pytest — DID NOT RUN" >&2; exit 2; }
  for _a in ${_kept[@]+"${_kept[@]}"}; do
    case "$_a" in --name|--name=*) echo "local-lane: the FULL runner mode names the run $NAME; drop the caller's --name — DID NOT RUN" >&2; exit 2;; esac
  done
  [ -e "$REPO/workflow/review-output/$NAME" ] && { echo "local-lane: $REPO/workflow/review-output/$NAME exists; a run directory is never merged into — pick another log name — DID NOT RUN" >&2; exit 2; }
  RUN="RMX_PYTEST_PY=\$HOME/.venv-lane/bin/python scripts/ptest.sh --name $NAME $ARGS"
else
  RUN="~/.venv-lane/bin/python -m pytest -q -p no:cacheprovider $ARGS"
fi
# The slot's half of the FULL runner mode, serialised into the slot's command with `declare -f`
# (so no single quote in it): after the runner exits, before the worktree is removed. Returns the
# runner's code, or 3 with the DID NOT COMPLETE reason on stderr.
lane_full_finish() {
  local wt=$1 sha=$2 name=$3 rc=$4 st
  local rd=$wt/workflow/review-output/$name tar=$HOME/lane/logs/$name.tar
  local paths="src tests docs workflow eval CLAUDE.md .claude/PROJECT_PROFILE.md"
  rm -f "$tar"
  if ! st=$(git -C "$wt" status --porcelain --untracked-files=all -- $paths); then
    echo "local-lane: DID NOT COMPLETE: the worktree status could not be taken in $wt (runner exit $rc)" >&2
    rc=3
  elif [ -d "$rd" ]; then
    { echo "# worktree status taken by local-lane at $(date +%FT%T) as $(whoami): sha $sha, worktree $wt, after the runner exited $rc; git status --porcelain --untracked-files=all -- $paths"
      if [ -n "$st" ]; then printf "%s\n" "$st"; fi; } > "$rd/worktree-status.txt" \
      || { echo "local-lane: DID NOT COMPLETE: could not write $rd/worktree-status.txt" >&2; rc=3; }
  fi
  if ! tar -C "$wt/workflow/review-output" -cf "$tar" "$name"; then
    echo "local-lane: DID NOT COMPLETE: no run directory to bring back from $rd (runner exit $rc)" >&2
    return 3
  fi
  return "$rc"
}
FINISH=
[ -z "$RUNNER" ] || FINISH="$(declare -f lane_full_finish)
        lane_full_finish \"\$WT\" $SHA $NAME \"\${RC:-1}\"; RC=\$?"
# The caller's half: unpack the slot's archive into <repo-dir>/workflow/review-output/<log-name>/.
copy_run_dir_back() {
  local u=$1 ps
  sudo -n cat "/Users/$u/lane/logs/$NAME.tar" | tar -C "$REPO/workflow/review-output" -xf -
  ps="${PIPESTATUS[*]}"
  if [ "$ps" != "0 0" ] || [ ! -d "$REPO/workflow/review-output/$NAME" ]; then
    echo "local-lane: DID NOT COMPLETE: the run directory did not come back from $u to $REPO/workflow/review-output/$NAME (cat, tar exit: $ps)" >&2
    return 1
  fi
  echo "local-lane: run directory $REPO/workflow/review-output/$NAME ($(head -1 "$REPO/workflow/review-output/$NAME/worktree-status.txt" 2>&1))"
}
MAX=${LANE_MAX_PER_REPO:-3}
HOLD=${LANE_HOLD_ROOT:-/private/tmp/lane-local-holds}/$(printf '%s' "$REPO" | shasum | cut -c1-12)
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
        { echo \"# local-lane slot=\$(whoami) sha=$SHA start=\$(date +%F\ %T) load=\$(sysctl -n vm.loadavg)$HEAD_NOTE\"
          echo \"# local-lane repo guards added: $NGUARD$GUARD_NOTE\"
          HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONPATH=\"\$WT/src\" $RUN
          echo \"exit \$?\"; } > \"\$LOG\" 2>&1
        RC=\$(tail -1 \"\$LOG\" | awk \"{print \\\$2}\")
        $FINISH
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
      [ -z "$RUNNER" ] || copy_run_dir_back "$U" || RC=3
      exit "$RC"
    fi
  done
  [ "$waited" -ge "$WAIT" ] && { echo "local-lane: group $GROUP slots ($SLOTS) busy for ${WAIT}s — DID NOT RUN" >&2; exit 4; }
  sleep 15; waited=$((waited+15))
done
