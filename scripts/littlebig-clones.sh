#!/bin/bash
# scripts/littlebig-clones.sh — inventory and archive-then-remove the agents' littlebig clones.
#
# Why: the lead's clones under /Volumes/littlebig/refmatrix-* pile up (198 on 2026-12-07). L276
# (2026-11-26) set the procedure: before a clone goes, its refs, a verified bundle of the work no
# dev-tree ref holds, its dirty diff and its ignored outputs (lane logs) go to a dated archive.
# 2026-11-15 a cleanup removed a clone a live proof run was using (cwd checks missed it), and
# 2026-12-07 the user named two clones active that no agent in the session listed (L532): so the
# caller passes a keep list built from ListAgents, the running agents' answers and the user, and
# this script also skips any clone written in the last hour. The scripts the lead runs for rmx
# live in the project (the user, 2026-12-07), not in a scratchpad.
#
#   scripts/littlebig-clones.sh inventory [OUT.tsv]
#       one row per clone: name, HEAD branch, dirty=N, missing=N (local commits no dev-tree
#       branch, tag or refs/archive ref holds, plus stash entries), and those refs. Read-only. Backups and archives
#       (refmatrix-backup-*, refmatrix-archive-*) are not clones and are never listed.
#   scripts/littlebig-clones.sh archive INV.tsv [KEEP ...]
#       for each row of INV.tsv not in KEEP: skip it if written in the last hour; else write
#       $ARCHIVE/<name>/{refs.txt, branches.bundle (verified IN the dev tree), dirty.patch,
#       untracked.tgz (.venv-eval excluded), ignored.tgz} and remove the clone only when every
#       step succeeded. Restore: git clone the dev tree, git fetch <bundle> 'refs/heads/*:refs/heads/*',
#       check out the HEAD in refs.txt, untar the rest; a stash entry is the bundle's
#       refs/stash-archive/<n> (stash.txt lists them): git stash store <its sha>.
#
# ARCHIVE defaults to /Volumes/littlebig/refmatrix-archive-<today>. Every skip and failure is
# printed and counted on the last line.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
LB=${LITTLEBIG:-/Volumes/littlebig}
ARCHIVE=${ARCHIVE:-$LB/refmatrix-archive-$(date +%F)}

inventory() {
  local out=${1:-/dev/stdout} d n dirty missing refs head sha ref stash
  : > "$out"
  for d in "$LB"/refmatrix-*; do
    n=${d##*/refmatrix-}
    case "$n" in backup*|archive*) continue;; esac
    if ! git -C "$d" rev-parse --git-dir >/dev/null 2>&1; then
      printf '%s\tNOT_GIT\t-\t-\t-\n' "$n" >> "$out"; continue
    fi
    dirty=$(git -C "$d" status --porcelain | wc -l | tr -d ' ')
    missing=0; refs=""
    while read -r sha ref; do
      [ -z "$sha" ] && continue
      if ! git -C "$REPO" cat-file -e "$sha^{commit}" 2>/dev/null; then
        missing=$((missing+1)); refs="$refs ${ref#refs/heads/}"
      elif [ -z "$(git -C "$REPO" for-each-ref --contains "$sha" --count=1 refs/heads refs/tags refs/archive)" ]; then
        missing=$((missing+1)); refs="$refs ${ref#refs/heads/}(unreffed)"
      fi
    done < <( { git -C "$d" for-each-ref --format='%(objectname) %(refname)' refs/heads
               echo "$(git -C "$d" rev-parse HEAD) HEAD"; } | sort -u -k1,1)
    # a stash entry is work no branch holds (bug-613): count it as missing so archive bundles it
    stash=$(git -C "$d" stash list | wc -l | tr -d ' ')
    [ "$stash" != 0 ] && { missing=$((missing+stash)); refs="$refs stash($stash)"; }
    head=$(git -C "$d" rev-parse --abbrev-ref HEAD)
    printf '%s\t%s\tdirty=%s\tmissing=%s\t%s\n' "$n" "$head" "$dirty" "$missing" "$refs" >> "$out"
  done
}

archive() {
  local inv=$1; shift
  local keep=" $* " removed=0 skipped=0 failed=0
  local n head dirty missing refs d a recent ok revs nots ut ign i s
  mkdir -p "$ARCHIVE" || { echo "FAIL: cannot make $ARCHIVE"; return 1; }
  while IFS=$'\t' read -r n head dirty missing refs; do
    [ "$head" = NOT_GIT ] && { echo "SKIP $n: not a git clone"; skipped=$((skipped+1)); continue; }
    case "$keep" in *" $n "*) echo "KEEP $n"; skipped=$((skipped+1)); continue;; esac
    d=$LB/refmatrix-$n; a=$ARCHIVE/$n
    [ -d "$d" ] || { echo "SKIP $n: gone"; skipped=$((skipped+1)); continue; }
    recent=$(find "$d" -mindepth 1 \( -name .git -o -name '.venv-eval*' -o -name __pycache__ \
             -o -name .pytest_cache \) -prune -o -newermt '-60 minutes' -print | head -1)
    if [ -n "$recent" ]; then echo "SKIP $n: written in the last hour ($recent)"; skipped=$((skipped+1)); continue; fi
    mkdir -p "$a" || { echo "FAIL $n: mkdir $a"; failed=$((failed+1)); continue; }
    ok=1
    { echo "HEAD $(git -C "$d" rev-parse HEAD) ($head)"
      git -C "$d" for-each-ref --format='%(objectname) %(refname:short)' refs/heads; } > "$a/refs.txt" || ok=0
    if [ "${missing#missing=}" != 0 ]; then
      # each stash entry gets a ref so the bundle carries it (bug-613); stash.txt names them
      i=0
      while read -r s; do
        [ -z "$s" ] && continue
        git -C "$d" update-ref "refs/stash-archive/$i" "$s" || ok=0; i=$((i+1))
      done < <(git -C "$d" stash list --format=%H)
      [ $i != 0 ] && { git -C "$d" stash list > "$a/stash.txt" || ok=0; }
      revs=$(git -C "$d" for-each-ref --format='%(refname)' refs/heads refs/stash-archive)
      [ "$head" = HEAD ] && revs="$revs HEAD"
      nots=$(git -C "$d" for-each-ref --format='%(objectname)' refs/remotes refs/tags | sort -u \
             | while read -r s; do git -C "$REPO" cat-file -e "$s^{commit}" 2>/dev/null && echo "^$s"; done)
      # shellcheck disable=SC2086
      if git -C "$d" bundle create "$a/branches.bundle" $revs $nots > "$a/bundle.log" 2>&1 \
         && git -C "$REPO" bundle verify "$a/branches.bundle" >> "$a/bundle.log" 2>&1; then :
      else echo "FAIL $n: bundle (see $a/bundle.log)"; ok=0; fi
    fi
    if [ "${dirty#dirty=}" != 0 ]; then
      git -C "$d" diff HEAD > "$a/dirty.patch" || ok=0
      ut=$(cd "$d" && git ls-files --others --exclude-standard | grep -v '^\.venv-eval')
      if [ -n "$ut" ]; then (cd "$d" && printf '%s\n' "$ut" | tar -czf "$a/untracked.tgz" -T -) || ok=0; fi
    fi
    ign=$(cd "$d" && git ls-files --others --ignored --exclude-standard \
          | grep -v -E '(^|/)(__pycache__|\.pytest_cache|node_modules|\.venv[^/]*|[^/]*\.egg-info|\.tldr|\.mypy_cache)(/|$)|\.pyc$')
    if [ -n "$ign" ]; then (cd "$d" && printf '%s\n' "$ign" | tar -czf "$a/ignored.tgz" -T -) || ok=0; fi
    if [ $ok = 1 ] && rm -rf "$d"; then echo "DONE $n"; removed=$((removed+1))
    else echo "FAIL $n: kept (archive incomplete or rm failed)"; failed=$((failed+1)); fi
  done < "$inv"
  echo "removed=$removed skipped=$skipped failed=$failed archive=$ARCHIVE"
  [ $failed = 0 ]
}

case "${1:-}" in
  inventory) shift; inventory "$@";;
  archive) shift; [ $# -ge 1 ] || { echo "usage: $0 archive INV.tsv [KEEP ...]" >&2; exit 2; }; archive "$@";;
  *) echo "usage: $0 inventory [OUT.tsv] | archive INV.tsv [KEEP ...]" >&2; exit 2;;
esac
