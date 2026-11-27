#!/bin/bash
# scripts/archive-transcripts.sh — incremental LOCAL archive of Claude Code transcripts (Q110 = a,
# the user, 2026-11-26: "start now"; L53 and task-21.5 #r14-archive).
#
# WHY: Claude Code prunes transcripts after ~30 days. 31.5 S0b and 21.5 phase M read them, and on
# 2026-11-26 only 13 remained (oldest 2026-11-03) against the 15 back to 2026-10-14 the specs sized.
# Each run copies every transcript `.jsonl` (parent sessions and subagent files) of the two
# measured corpora, refmatrix and cliquedb, into the archive. It never deletes (no --delete), so a
# file Claude Code prunes stays archived.
#
# The archive is outside the repo and outside every watched tree, mode 0700. Nothing in it is ever
# committed (raw prompts never enter the public repo). It is deleted only on the user's word, after
# 21.5 phase B's AC-20 has run.
#
#   scripts/archive-transcripts.sh        # exit 0 = copied (count printed); non-zero = FAILED, loudly
set -u
ARCHIVE=${RMX_TRANSCRIPT_ARCHIVE:-/Volumes/littlebig/refmatrix-measurement-archive/transcripts}
VOL=/Volumes/littlebig
[ -d "$VOL" ] || { echo "archive-transcripts: $VOL is not mounted — DID NOT ARCHIVE" >&2; exit 3; }
mkdir -p "$ARCHIVE" && chmod 700 "$(dirname "$ARCHIVE")" "$ARCHIVE" \
  || { echo "archive-transcripts: cannot create $ARCHIVE — DID NOT ARCHIVE" >&2; exit 3; }
rc=0
for slug in -Users-tholley-claude-tools-refmatrix -Users-tholley-github-atollogy-bdep-cliquedb; do
  src="$HOME/.claude/projects/$slug"
  if [ ! -d "$src" ]; then echo "archive-transcripts: $src missing — skipped (counted)" >&2; rc=4; continue; fi
  out=$(rsync -a --itemize-changes --prune-empty-dirs \
          --exclude 'memory/' --include '*/' --include '*.jsonl' --exclude '*' \
          "$src/" "$ARCHIVE/$slug/" 2>&1)
  r=$?
  if [ "$r" -ne 0 ]; then echo "archive-transcripts: rsync FAILED ($r) for $slug: $out" >&2; rc=$r; continue; fi
  new=$(printf '%s\n' "$out" | awk '/^>f/{n++} END{print n+0}')
  total=$(find "$ARCHIVE/$slug" -name '*.jsonl' | wc -l | tr -d ' ')
  echo "archive-transcripts: $slug: $new file(s) copied or updated, $total archived"
done
# The isolated-agent runs (claude as rmxtest1..7, 2026-11-15 on) keep their transcripts in each
# slot user's own ~/.claude/projects; the user, 2026-11-26: "check the rmxtest user dirs". Read
# through `sudo -n -u` (the lane's grant) and unpacked as tholley, so the copies are ours, 0700.
for n in 1 2 3 4 5 6 7; do
  u=rmxtest$n
  sudo -n -H -u "$u" test -d "/Users/$u/.claude/projects" 2>/dev/null || continue
  dst="$ARCHIVE/rmxtest/$u"; mkdir -p "$dst" && chmod 700 "$ARCHIVE/rmxtest" "$dst"
  out=$( { sudo -n -H -u "$u" bash -c 'cd "$HOME/.claude" && find projects -name "*.jsonl" -print0 | tar --null -T - -cf -' | tar -xf - -C "$dst"; } 2>&1 )
  if [ -n "$out" ]; then echo "archive-transcripts: $u copy FAILED: $out" >&2; rc=5; continue; fi
  echo "archive-transcripts: $u: $(find "$dst" -name '*.jsonl' | wc -l | tr -d ' ') archived"
done
echo "$(date '+%F %T') rc=$rc" >> "$ARCHIVE/runs.log"
exit $rc
