#!/bin/bash
# scripts/lane-status.sh — two lines naming what each local isolated user (rmxtest1..7) is doing,
# group A's slots, then group B's, the full-suite slot and the isolated agents:
#   lanes A 1:<run> 2:- 3:<run>
#   lanes B 4:- 5:<run> 6:-  full 7:- | agents 2:<label>
# A lane is busy while `lockf` holds ~/lane/slot.lock (scripts/lane-local.sh); its run name is
# the `runs/<log-name>.XXXX` work dir. An agent is a live `tmux -S ~/agents/tmux.sock` session
# `agent-<label>` (scripts/agent-isolated.sh). Read from `ps` only (no sudo, ~60 ms), so the
# status line can call it on every refresh (user ask, 2026-11-25). Mac mini lanes are not shown:
# an ssh per refresh is too slow for a status line.
ps -axo user=,command= | awk '
$1 ~ /^rmxtest[0-9]$/ {
  n = substr($1, 8, 1)
  if ($0 ~ /lockf -t 0 .*slot\.lock/ && match($0, /runs(\.noindex)?\/[A-Za-z0-9._-]+\./)) {
    m = substr($0, RSTART, RLENGTH); sub(/^runs(\.noindex)?\//, "", m); sub(/\.$/, "", m)
    lane[n] = m
  }
  if ($0 ~ /tmux -S .*new-session/ && match($0, /-s agent-[A-Za-z0-9._-]+/))
    ag[n] = substr($0, RSTART + 9, RLENGTH - 9)
}
END {
  # two lines (the user, 2026-11-26: "put the lanes on two lines"), one per queue group (L285):
  #   lanes A 1:<run> 2:- 3:<run>
  #   lanes B 4:- 5:<run> 6:-  full 7:- | agents 2:<label>
  printf "lanes A"
  for (i = 1; i <= 3; i++) printf " %d:%s", i, (i in lane ? lane[i] : "-")
  print ""
  printf "lanes B"
  for (i = 4; i <= 6; i++) printf " %d:%s", i, (i in lane ? lane[i] : "-")
  printf "  full 7:%s", (7 in lane ? lane[7] : "-")
  printf " | agents"; any = 0
  for (i = 1; i <= 7; i++) if (i in ag) { printf " %d:%s", i, ag[i]; any = 1 }
  if (!any) printf " -"
  print ""
}'
