#!/usr/bin/env bash
# Lint the project's GMD graph with the correct scope.
#
# refmatrix scope: CLAUDE.md (root agent-rules doc), docs/, workflow/, eval/, the project profile,
# and —
# when present on this machine — the curated memory dir for this checkout, because the
# workflow/bullshit ledger and docs cite memory ids ([[feedback_no_silent_failures]] …) that only
# resolve with the memory files in the scanned set. Missing memory dir = those refs surface as
# dangling-doc, which is the honest answer on a machine without the memories.
#
# Then, over the SAME scope, scripts/check-gmd-parity.py: lint's registered anchor set must equal
# the store ingester's node-id set for every GMD doc (bug-179, 2026-11-09). Lint passed 0 errors
# on a ledger whose 188 packed ids the store never registered; lint alone cannot see a
# disagreement with the ingester, so the gate that runs on a docs commit checks it directly. The
# parity script imports refmatrix, so it runs under the dev interpreter: `$RMX_DEV_PYTHON` when
# set, else `.venv-eval/bin/python`. A littlebig clone has no `.venv-eval` of its own and runs the
# dev tree's interpreter (bug-253, T0.2 stage 2, 2026-11-15; ruling L142 (3)): its caller names
# that interpreter, as tests/devbin.py names the dev `rmx` from `sys.executable`. Named or not, a
# missing interpreter stops the gate with exit 2 and names the path (never a narrower gate).
# Third, over `workflow/` and the same memory dir, scripts/check-ledger-anchors.py: in a ch-bsd
# ledger (frontmatter id `bsd-impressions` or tag `ledger-archive`), every dated bullet ends with
# exactly one `{#id}` (bug-242, task 31.3, 2026-11-29). Three ledger bullets were committed cut to
# their first line and lint passed, because a bullet with no anchor is legal GMD. It runs under
# python3, not $DEVPY: it imports only the vendored linter, so the step needs no dev venv. It
# exits 2 when it finds no ledger doc, so a scope that lost the ledgers is not read as clean.
# Every step always runs (one failure never hides another); the exit is the worst of them (the fourth step, the view sources, is described below).
#
# Branch-aware lint (task 35.0 D7, L556; bug-249's shape): on a task branch, lint resolves
# cross-doc links against the merge result of the target branch into HEAD (`lint.py --against
# REF`), so a link to a doc master gained after the branch's base resolves. REF is
# `$GMD_LINT_AGAINST` when set (empty: the step is off); else the target repo is the end of the
# local origin chain (`gmd_memdir.py --target`, the memory-dir walk) and its `.gmd/config.yml`
# `target_branch:` (default master): the checkout itself uses its local branch; any other is
# fetched (10 s bound) into the private ref `refs/gmd-lint/target`, which moves no branch and no
# `origin/*` ref. HEAD already in REF passes no `--against`, so master's gate is unchanged. A walk
# that fails, a target with no such branch, or a fetch that fails or times out prints one stderr
# line naming why and lints as before. It writes inside `.git` only: objects and the one ref.
# Exit non-zero on errors AND on warnings: lint runs with --strict (task 31.4, 2026-11-29). The
# gate printed 93 warnings and exited 0 at be32c1f3; a warning tier that never fails is read by
# nobody, so a new warning would not have been read either. Each of the four warn classes named a
# real defect (plan-31 D8), and --strict covers a class added later with no edit here. The
# single-file lint the memory hook runs has no --strict and keeps warnings informational.
#
# The gate's file set: every file this gate runs or imports, one `gate-file` line each, relative
# to the checkout root. tests/gmd_gate_tree.py copies exactly this set into a test's throwaway
# checkout (task 31.3 R6). The guard that failed on an undeclared file or sibling import,
# tests/test_gmd_gate_tree.py, was cut by 2c57b794 (test-fold-cull, 2026-11-30); today only a
# declared file missing from a gate tree is caught (lint-gmd.sh exits 2 there). bsd-353, 2026-12-08.
# gate-file: scripts/lint-gmd.sh
# gate-file: scripts/gmd_memdir.py
# gate-file: scripts/check-gmd-parity.py
# gate-file: scripts/check-ledger-anchors.py
# gate-file: tools/gmd/lint.py
# gate-file: tools/gmd/section.py
# gate-file: scripts/check-view-sources.py
#
# Fourth, over the same scope less the memory dir, scripts/check-view-sources.py: every file a
# GMD 0.2 view reads is readable and exactly one record (35.3 D1; bsd-353 353-B1: a finding at
# `gmd: "0.1"` or with a note above its attributes dropped out of OPEN.md and every reader while
# all the gates exited 0). It imports only the vendored linter and runs under python3, in both
# modes, after the render.
#
# Render by hand, check at the gate (task 35.3 D6, Q307). Run by hand, a first step renders every
# stale GMD 0.2 view in the scope in place (`tools/gmd/section.py view render`, which takes the
# toolkit's write lock per file and prints one `rendered <file>#<anchor>` line each), and the
# three checks then run as before, so a view the render refused is still `stale-view`; the
# render's exit counts toward the worst. The memory dir is not rendered (it holds no view).
# Check-only, when `--check` is given OR `RMX_CHECK_ON` is set (the check runner sets it for every
# unit, so the commit gate cannot write even if a caller drops the flag): no render, no write.
# Every caller that judges a tree passes `--check` (scripts/checks/gmd-lint.sh, scripts/ptest.py's
# merge gate, the AC-12 test). `--view DOC` runs `gmd view show DOC` and nothing else (L536): the
# doc on stdout with each view region rendered, nothing written, no lock, its exit passed through.
# `--check` and `--view DOC` are taken off the argument list; the rest are lint flags.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LINTER="$ROOT/tools/gmd/lint.py"
SECTION="$ROOT/tools/gmd/section.py"

CHECK_ONLY=0
VIEW_DOC=""
VIEW_GIVEN=0
LINT_ARGS=()
while (( $# )); do
  case "$1" in
    --check) CHECK_ONLY=1 ;;
    --view)
      if (( $# < 2 )); then
        echo "lint-gmd: --view needs a doc: scripts/lint-gmd.sh --view DOC" >&2
        exit 2
      fi
      VIEW_GIVEN=1
      VIEW_DOC="$2"
      shift ;;
    --view=*) VIEW_GIVEN=1; VIEW_DOC="${1#--view=}" ;;
    *) LINT_ARGS+=("$1") ;;
  esac
  shift
done
[[ -n "${RMX_CHECK_ON:-}" ]] && CHECK_ONLY=1

if (( VIEW_GIVEN )); then
  if [[ ! -f "$SECTION" ]]; then
    echo "gmd section tool not found at $SECTION; --view cannot run" >&2
    exit 2
  fi
  exec python3 "$SECTION" view show "$VIEW_DOC"
fi
PARITY="$ROOT/scripts/check-gmd-parity.py"
DEVPY="${RMX_DEV_PYTHON:-$ROOT/.venv-eval/bin/python}"
RESOLVER="$ROOT/scripts/gmd_memdir.py"
LEDGER="$ROOT/scripts/check-ledger-anchors.py"
VIEWSRC="$ROOT/scripts/check-view-sources.py"

if [[ ! -f "$LINTER" ]]; then
  echo "gmd lint not found at $LINTER" >&2
  echo "The bundled tools/gmd/lint.py is missing — restore it from the template." >&2
  exit 2
fi
if [[ ! -f "$SECTION" ]]; then
  echo "gmd section tool not found at $SECTION (the render step needs it)" >&2
  exit 2
fi
if [[ ! -f "$PARITY" ]]; then
  echo "gmd parity check not found at $PARITY" >&2
  exit 2
fi
if [[ ! -f "$RESOLVER" ]]; then
  echo "gmd memory-dir resolver not found at $RESOLVER" >&2
  exit 2
fi
if [[ ! -f "$VIEWSRC" ]]; then
  echo "gmd view-source check not found at $VIEWSRC" >&2
  exit 2
fi
if [[ ! -f "$LEDGER" ]]; then
  echo "gmd ledger-anchor check not found at $LEDGER" >&2
  exit 2
fi
if [[ -n "${RMX_DEV_PYTHON:-}" && ! -x "$DEVPY" ]]; then
  echo "dev interpreter not found at RMX_DEV_PYTHON=$DEVPY" >&2
  echo "The anchor-parity step imports refmatrix; name an existing dev interpreter (the dev" >&2
  echo "tree's .venv-eval/bin/python) — this gate does not skip the step without it." >&2
  exit 2
fi
if [[ ! -x "$DEVPY" ]]; then
  echo "dev interpreter not found at $DEVPY" >&2
  echo "The anchor-parity step needs the .venv-eval dev venv (it imports refmatrix); create" >&2
  echo ".venv-eval/, or name the dev tree's interpreter in RMX_DEV_PYTHON (a clone, bug-253)" >&2
  echo "— this gate does not skip the step without it." >&2
  exit 2
fi

cd "$ROOT"
# The memory dir is chosen by ONE resolver, scripts/gmd_memdir.py (bug-155's residual + bug-254,
# T0.1' R1.4, 2026-11-15). The bash fallback that lived here (44d1a34) tested only that the
# own-slug dir existed and followed the origin one hop, so an EMPTY own-slug memory/ (Claude Code
# makes one for any session in the checkout) or a clone of a clone dangled every memory-id ref.
# The resolver needs a populated dir (>= 1 *.md), walks local origins hop by hop (bound 5, cycle
# guard), and prints one stderr line naming the chain whenever the own dir is not the one used.
# It runs under python3, as the linter does, never under $DEVPY: the resolver needs no refmatrix,
# and a no-venv clone (bug-253) that names its dev interpreter in RMX_DEV_PYTHON reaches this line
# and gets its memory dir. This script keeps no slug or origin logic of its own (AC-1.7).
# A resolver failure stops the gate with exit 2 (a missing precondition), never a narrower scope.
resolver_status=0
MEMDIR="$(python3 "$RESOLVER" "$ROOT" "$HOME")" || resolver_status=$?
if (( resolver_status != 0 )); then
  echo "lint-gmd: memory-dir resolver $RESOLVER failed (exit $resolver_status); the gate did not run" >&2
  exit 2
fi
# `eval/` is a CORPUS ROOT (.claude/PROJECT_PROFILE.md#corpus) and carries GMD docs with `rel:`
# edges, but was outside this list — so `eval/production/longmemeval/REPORT.md` was ingested into
# the graph and linted by nothing. A stray code fence there deleted its `#next` node and no gate
# could see it (ch-bsd r4 #b-2-r4). A corpus root that is ingested is a corpus root that is linted.
SCOPE=(CLAUDE.md docs/ workflow/ eval/ .claude/PROJECT_PROFILE.md)
PARITY_ARGS=(CLAUDE.md docs/ workflow/ eval/ .claude/PROJECT_PROFILE.md)
LEDGER_ARGS=(workflow/)
if [[ -n "$MEMDIR" ]]; then
  SCOPE+=("$MEMDIR")
  PARITY_ARGS+=(--memory-dir "$MEMDIR")
  LEDGER_ARGS+=("$MEMDIR")
fi

AGAINST_ARGS=()
# The fetch, bounded at 10 s (macOS has no `timeout`): its last stderr line on failure.
FETCH_PY='
import subprocess, sys
root, target, branch = sys.argv[1:4]
cmd = ["git", "-C", root, "fetch", "--quiet", "--no-tags", target,
       "+refs/heads/%s:refs/gmd-lint/target" % branch]
try:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
except subprocess.TimeoutExpired:
    print("timed out after 10 s")
    sys.exit(1)
if p.returncode != 0:
    print((p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1])
    sys.exit(1)
'
if [[ -n "${GMD_LINT_AGAINST+set}" ]]; then
  if [[ -z "$GMD_LINT_AGAINST" ]]; then
    echo "lint-gmd: GMD_LINT_AGAINST is set and empty: branch-aware resolution is off" >&2
  else
    AGAINST_ARGS=(--against "$GMD_LINT_AGAINST")
    echo "lint-gmd: resolving links against $GMD_LINT_AGAINST (GMD_LINT_AGAINST)" >&2
  fi
else
  TBRANCH="master"
  if [[ -f "$ROOT/.gmd/config.yml" ]]; then
    tb="$(sed -n 's/^target_branch:[[:space:]]*//p' "$ROOT/.gmd/config.yml" | head -n 1 \
      | tr -d "\"'" | sed 's/[[:space:]]*$//')"
    [[ -n "$tb" ]] && TBRANCH="$tb"
  fi
  target_err="$(mktemp "${TMPDIR:-/tmp}/lint-gmd-target.XXXXXX")"
  TARGET="$(python3 "$RESOLVER" --target "$ROOT" 2>"$target_err")" || TARGET=""
  if [[ -z "$TARGET" ]]; then
    why="$(tr '\n' ' ' <"$target_err")"
    echo "lint-gmd: no target repo for branch-aware resolution (${why:-the walk printed none}); linting without it" >&2
  elif sr_status=0; sr_err="$(git -C "$TARGET" show-ref --verify -q "refs/heads/$TBRANCH" 2>&1)" \
      || sr_status=$?; (( sr_status == 1 )); then
    # exit 1 is git's "no such ref"; any other failure (an unreadable repo) is left to the
    # fetch below, which names it
    echo "lint-gmd: target repo $TARGET has no branch $TBRANCH; linting without branch-aware resolution" >&2
  else
    REF=""
    if [[ "$(cd "$TARGET" && pwd -P)" == "$(cd "$ROOT" && pwd -P)" ]]; then
      REF="$TBRANCH"
    elif fetch_err="$(python3 -c "$FETCH_PY" "$ROOT" "$TARGET" "$TBRANCH")"; then
      REF="refs/gmd-lint/target"
    else
      echo "lint-gmd: the fetch of $TBRANCH from $TARGET failed (${fetch_err}); linting without branch-aware resolution" >&2
    fi
    if [[ -n "$REF" ]] && ! git -C "$ROOT" merge-base --is-ancestor HEAD "$REF"; then
      AGAINST_ARGS=(--against "$REF")
      echo "lint-gmd: resolving links against $TARGET $TBRANCH as $REF" >&2
    fi
  fi
  rm -f "$target_err"
fi

# Render by hand (D6): every stale view in the scope, before the checks read it. Only the paths
# that exist: a missing scope root is lint's to name, not a render refusal.
render_status=0
RENDER_ARGS=()
for p in CLAUDE.md docs/ workflow/ eval/ .claude/PROJECT_PROFILE.md; do
  [[ -e "$p" ]] && RENDER_ARGS+=("$p")
done
if (( CHECK_ONLY == 0 )); then
  if (( ${#RENDER_ARGS[@]} )); then
    python3 "$SECTION" view render "${RENDER_ARGS[@]}" || render_status=$?
  fi
fi

# Extra arguments (LINT_ARGS: "$@" without --check and --view) are lint flags and go to lint only.
#
# bug-631 F2 (perf-cc, commit-check-review-2026-12-07 #f2): the three steps need none of each
# other's output, so they run side by side (2.75 s -> 1.78-1.94 s measured). Each step's stdout
# and stderr are buffered to files and printed in step order afterwards, so the output reads as
# it did when they ran one after another; every step still runs, and the exit is still the worst.
STEPS_DIR="$(mktemp -d "${TMPDIR:-/tmp}/lint-gmd.XXXXXX")"
trap 'rm -f "$STEPS_DIR"/lint.out "$STEPS_DIR"/lint.err "$STEPS_DIR"/parity.out \
  "$STEPS_DIR"/parity.err "$STEPS_DIR"/ledger.out "$STEPS_DIR"/ledger.err \
  "$STEPS_DIR"/views.out "$STEPS_DIR"/views.err; rmdir "$STEPS_DIR"' EXIT
python3 "$LINTER" --strict ${AGAINST_ARGS[@]+"${AGAINST_ARGS[@]}"} "${SCOPE[@]}" \
  ${LINT_ARGS[@]+"${LINT_ARGS[@]}"} \
  >"$STEPS_DIR/lint.out" 2>"$STEPS_DIR/lint.err" &
lint_pid=$!
"$DEVPY" "$PARITY" "${PARITY_ARGS[@]}" >"$STEPS_DIR/parity.out" 2>"$STEPS_DIR/parity.err" &
parity_pid=$!
python3 "$LEDGER" "${LEDGER_ARGS[@]}" >"$STEPS_DIR/ledger.out" 2>"$STEPS_DIR/ledger.err" &
ledger_pid=$!
views_status=0
if (( ${#RENDER_ARGS[@]} )); then
  python3 "$VIEWSRC" "${RENDER_ARGS[@]}" >"$STEPS_DIR/views.out" 2>"$STEPS_DIR/views.err" &
  views_pid=$!
else
  : >"$STEPS_DIR/views.out"; : >"$STEPS_DIR/views.err"
  views_pid=""
fi
lint_status=0
wait "$lint_pid" || lint_status=$?
parity_status=0
wait "$parity_pid" || parity_status=$?
ledger_status=0
wait "$ledger_pid" || ledger_status=$?
if [[ -n "$views_pid" ]]; then
  wait "$views_pid" || views_status=$?
fi
for step in lint parity ledger views; do
  cat "$STEPS_DIR/$step.out"
  cat "$STEPS_DIR/$step.err" >&2
done

if (( render_status != 0 || lint_status != 0 || parity_status != 0 || ledger_status != 0 \
      || views_status != 0 )); then
  echo "lint-gmd: view render exit $render_status, lint exit $lint_status," \
    "anchor parity exit $parity_status, ledger anchors exit $ledger_status," \
    "view sources exit $views_status" >&2
  worst=$(( lint_status > parity_status ? lint_status : parity_status ))
  worst=$(( worst > ledger_status ? worst : ledger_status ))
  worst=$(( worst > views_status ? worst : views_status ))
  exit $(( worst > render_status ? worst : render_status ))
fi
