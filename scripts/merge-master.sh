#!/usr/bin/env bash
# scripts/merge-master.sh — merge master into a task clone, and REGENERATE the generated
# instruction artifacts instead of hand-merging them (POP row V1, ruling L337 (4), 2026-11-29).
#
# Why: in the 0.88.0 batch every instruction-chain merge conflicted in
# .claude/rmx-instructions.json and .claude/rmx-instructions.prefilter (add/add: each branch
# compiled its own units). Both are wholly generated from the unit files, so a hand merge is a
# guess at bytes a compile already knows; green-i1e regenerated them by hand at e8e50569. This
# script does what it did, every time:
#   1. `git merge --no-commit <ref>` (default master) in <clone>;
#   2. when git stops on conflicts and every conflicted path is one of the two generated files,
#      it goes on; any other conflict STOPS it, names the files and leaves the merge in progress
#      for the agent (resolve them, `git add` them, then rerun with --continue);
#   3. it regenerates both files from the merged layers with the clone's own dev code
#      (PYTHONPATH=<clone>/src, a throwaway HOME, REFMATRIX_ROOT unset: no store is opened),
#      stages them and commits the merge. A clean merge is regenerated too: a textual merge of
#      a generated file is not a compile;
#   4. it proves the result: a fresh process compiles HEAD's layers again, and the committed
#      compiled file and prefilter must equal that render byte for byte (the `install-hooks
#      --check` artifact leg for these two files). Up to date or a fast-forward: only the proof.
#
# Usage: scripts/merge-master.sh <clone> [<ref>]        merge <ref> (default: master)
#        scripts/merge-master.sh --continue <clone>     after resolving the named conflicts
# The interpreter: $RMX_DEV_PYTHON, else <clone>/.venv-eval/bin/python, else the .venv-eval of
# the clone's origin when origin is a local directory (a littlebig clone has none: bug-253).
# Exit: 0 merged (or up to date) and proven; 1 stopped (a source conflict, a refused compile, a
# failed commit, a failed proof); 2 usage or environment (no repo, no interpreter, tracked
# changes before a merge, a merge already in progress).
set -uo pipefail     # not -e: every step's status is read and reported by name

GEN1=.claude/rmx-instructions.json
GEN2=.claude/rmx-instructions.prefilter
UNIT_DIRS=".claude/triggers .claude/checks .claude/rules .claude/skills"

say() { printf 'merge-master: %s\n' "$*"; }
die() { rc=$1; shift; printf 'merge-master: %s\n' "$*" >&2; exit "$rc"; }
usage() { die 2 "usage: scripts/merge-master.sh <clone> [<ref>] | --continue <clone>"; }

CONTINUE=0 CLONE="" REF=""
for a in "$@"; do
    case "$a" in
        --continue) CONTINUE=1 ;;
        -h|--help) usage ;;
        -*) die 2 "unknown option: $a (usage: <clone> [<ref>] | --continue <clone>)" ;;
        *) if [ -z "$CLONE" ]; then CLONE=$a
           elif [ -z "$REF" ]; then REF=$a
           else usage; fi ;;
    esac
done
[ -n "$CLONE" ] || usage
[ "$CONTINUE" = 1 ] && [ -n "$REF" ] && die 2 "--continue takes no ref: the merge in progress names it"
REF=${REF:-master}
[ -d "$CLONE" ] || die 2 "$CLONE is not a directory"
CLONE=$(git -C "$CLONE" rev-parse --show-toplevel) || die 2 "$CLONE is not inside a git work tree"
G() { git -C "$CLONE" "$@"; }

# ---- the dev interpreter (named before anything changes) -------------------------------------
if [ -n "${RMX_DEV_PYTHON:-}" ]; then
    PY=$RMX_DEV_PYTHON
    [ -x "$PY" ] || die 2 "dev interpreter not found at RMX_DEV_PYTHON=$PY; nothing was merged"
elif [ -x "$CLONE/.venv-eval/bin/python" ]; then
    PY=$CLONE/.venv-eval/bin/python
else
    origin=""
    if origin=$(G config --get remote.origin.url) && [ -x "$origin/.venv-eval/bin/python" ]; then
        PY=$origin/.venv-eval/bin/python
    else
        die 2 "no dev interpreter: tried $CLONE/.venv-eval/bin/python${origin:+ and $origin/.venv-eval/bin/python}; set RMX_DEV_PYTHON (nothing was merged)"
    fi
fi

say "dev interpreter: $PY (code: $CLONE/src)"

HOME_TMP=$(mktemp -d "${TMPDIR:-/tmp}/rmx-merge-home.XXXXXX") || die 2 "cannot make a throwaway HOME"
cleanup() { [ -n "${HOME_TMP:-}" ] && [ -d "$HOME_TMP" ] && rm -rf -- "$HOME_TMP"; }
trap cleanup EXIT

# compile write|prove: the clone's own refmatrix renders the two generated files from the
# layers in the working tree. `write` writes (or removes) them; `prove` compares the bytes on
# disk with the render and exits 1 on any difference. Run from the throwaway HOME so no file in
# the caller's cwd can shadow a module.
compile() {
    ( cd "$HOME_TMP" && env -u REFMATRIX_ROOT HOME="$HOME_TMP" PYTHONPATH="$CLONE/src" \
        PYTHONDONTWRITEBYTECODE=1 "$PY" -B -u - "$CLONE" "$1" <<'PY'
import json
import sys
from pathlib import Path

root, mode = Path(sys.argv[1]), sys.argv[2]
src = (root / "src").resolve()
import refmatrix
got = Path(refmatrix.__file__).resolve()
if src not in got.parents:
    sys.exit(f"merge-master: refmatrix was imported from {got}, not from the clone's {src}; "
             "the compile must run the clone's own code")
from refmatrix import hooks, instructions
try:
    arts = hooks.render_artifacts(root)
except instructions.CompileRefused as e:
    print("merge-master: the merged units do not compile:", file=sys.stderr)
    for err in e.errors:
        print(f"  refused   {err}", file=sys.stderr)
    sys.exit(1)
bad = 0
for rel in (instructions.COMPILED_REL, instructions.SIDECAR_REL):
    want, p = arts.get(rel), root / rel
    units = None
    if rel == instructions.COMPILED_REL and want is not None:
        units = len(json.loads(want)["units"])
        if units == 0 and not p.exists():
            want = None     # no unit: no table is written and none is needed (bsd-i1b1 r1 #s-1)
    note = f" ({units} unit(s))" if units is not None else ""
    if mode == "write":
        if want is None:
            if p.exists():
                p.unlink()
                print(f"  removed   {rel} (the render has none)")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(want)
            print(f"  wrote     {rel}{note}")
        continue
    have = p.read_bytes() if p.exists() else None
    if have == want:
        print(f"  generated {rel}{note}" if want is not None else f"  none      {rel} (none rendered)")
        continue
    bad += 1
    why = ("is missing" if have is None else "is stale: the render has none" if want is None
           else "differs from a fresh compile")
    print(f"  drift     {rel} {why}", file=sys.stderr)
sys.exit(1 if bad else 0)
PY
    )
}

in_merge() { G rev-parse -q --verify MERGE_HEAD >/dev/null; }

prove() {
    say "proof: HEAD's generated files against a fresh compile of HEAD's layers"
    G diff --quiet HEAD -- "$GEN1" "$GEN2" \
        || die 1 "PROOF FAILED: the working tree's $GEN1 / $GEN2 differ from HEAD's"
    stray=$(G ls-files --others --exclude-standard -- "$GEN1" "$GEN2") || die 1 "cannot list untracked files"
    [ -z "$stray" ] || die 1 "PROOF FAILED: untracked generated file(s): $stray"
    compile prove || die 1 "PROOF FAILED: HEAD's $GEN1 or $GEN2 is not a fresh compile (above)"
    say "proof ok: HEAD's $GEN1 and $GEN2 equal a fresh compile"
}

# ---- start the merge (or pick up the one in progress) ----------------------------------------
if [ "$CONTINUE" = 0 ]; then
    in_merge && die 2 "a merge is already in progress in $CLONE: resolve it and rerun with --continue, or git merge --abort"
    if ! G diff --quiet || ! G diff --cached --quiet; then
        G status --short --untracked-files=no >&2
        die 2 "$CLONE has uncommitted changes to tracked files (above); commit or stash them first, so the merge commit holds only the merge"
    fi
    sha=$(G rev-parse -q --verify "$REF^{commit}") || die 2 "$REF is not a commit in $CLONE"
    branch=$(G symbolic-ref -q --short HEAD) || branch="(detached HEAD)"
    say "merging $REF ($(G rev-parse --short "$sha")) into $branch in $CLONE"
    out=$(G merge --no-commit "$REF" 2>&1); rc=$?
    [ -z "$out" ] || printf '%s\n' "$out" | sed 's/^/  git: /'
    if ! in_merge; then
        [ "$rc" = 0 ] || die 1 "git merge failed (exit $rc) and left no merge in progress"
        say "no merge commit to make (up to date or a fast-forward)"
        prove
        exit 0
    fi
else
    in_merge || die 2 "--continue: no merge in progress in $CLONE"
    say "continuing the merge of $(G rev-parse --short MERGE_HEAD) in $CLONE"
fi

# ---- every conflict must be a generated file -------------------------------------------------
list=$(G diff --name-only --diff-filter=U) || die 1 "cannot list the unmerged paths"
others="" gens=""
while IFS= read -r p; do
    [ -n "$p" ] || continue
    case "$p" in
        "$GEN1"|"$GEN2") gens="$gens $p" ;;
        *) others="$others
    $p" ;;
    esac
done <<< "$list"
if [ -n "$others" ]; then
    printf 'merge-master: STOPPED: conflicts outside the generated files:%s\n' "$others" >&2
    printf 'merge-master: the merge is left in progress: resolve those, git add them, then run\n' >&2
    printf '  scripts/merge-master.sh --continue %s\n' "$CLONE" >&2
    printf '(it regenerates%s; git merge --abort undoes the merge)\n' \
        "${gens:- the generated files}" >&2
    exit 1
fi
# An untracked unit file would be compiled into the committed table with no source committed.
# shellcheck disable=SC2086  # UNIT_DIRS is a fixed list of four paths with no spaces
stray=$(G ls-files --others --exclude-standard -- $UNIT_DIRS) || die 1 "cannot list untracked files"
[ -z "$stray" ] || die 1 "STOPPED: untracked file(s) under the unit directories would be compiled into the table: $stray (commit, move or remove them; the merge is left in progress)"

# ---- regenerate, stage, commit ---------------------------------------------------------------
say "regenerating $GEN1 and $GEN2 from the merged layers${gens:+ (conflicted:$gens)}"
compile write || die 1 "STOPPED: the regeneration failed (above); the merge is left in progress"
for p in "$GEN1" "$GEN2"; do
    tracked=$(G ls-files -- "$p") || die 1 "cannot read the index for $p"
    if [ -e "$CLONE/$p" ] || [ -n "$tracked" ]; then
        G add -A -- "$p" || die 1 "git add $p failed; the merge is left in progress"
    fi
done
left=$(G diff --name-only --diff-filter=U) || die 1 "cannot list the unmerged paths"
[ -z "$left" ] || die 1 "STOPPED: still unmerged after the regeneration: $left"

gitdir=$(G rev-parse --absolute-git-dir) || die 1 "cannot find the git dir"
msg=$HOME_TMP/merge-msg
{ cat "$gitdir/MERGE_MSG"
  printf '\n%s\n' "$GEN1 and $GEN2 regenerated from the merged layers by scripts/merge-master.sh (L337 (4))${gens:+; they conflicted:$gens}."
} > "$msg" || die 1 "cannot write the merge message"
out=$(G commit -q --cleanup=strip -F "$msg" 2>&1); rc=$?
[ -z "$out" ] || printf '%s\n' "$out" | sed 's/^/  git: /'
if [ "$rc" != 0 ] || in_merge; then
    die 1 "STOPPED: git commit failed (exit $rc, above); the merge is left in progress with the regenerated files staged"
fi
say "merged: $(G log -1 --format='%h %s')"
prove
exit 0
