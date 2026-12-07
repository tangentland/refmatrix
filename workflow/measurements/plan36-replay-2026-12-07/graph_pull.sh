#!/bin/bash
# A1 (L568), rep-365: run from R365_ROOT, which holds graph_concepts.json (the module concepts
# of every cue, from replay-results.json). One read-only `rmx-master query mentions:<module>` per module concept; lesson entity names only.
set -u
out="$1"; : > "$out"
for c in $(python3 -c "import json; m=json.load(open('graph_concepts.json')); m=set(x.replace('cli/','').replace('__init__','cli') for x in m)|{'daemon','hub','store','stm','hooks','verbs'}; print(' '.join(sorted(m)))"); do
  res=$(cd /Volumes/littlebig/refmatrix-rep-365 && COLUMNS=400 /Users/tholley/claude_tools/refmatrix/scripts/rmx-master query "mentions:$c" --limit 5000 2>&1)
  rc=$?
  n=$(printf '%s\n' "$res" | grep -c '│')
  printf '%s\n' "$res" | awk -F'│' '{print $4}' | sed 's/ *$//;s/^ *//' | grep -oE "^(bug_registry#bug-[0-9]+|finished-bugs#bug-[0-9]+|impression_bsd[^ ]*|feedback_[^ ]*|project_[^ ]*|reference_[^ ]*|bsd-pattern[^ ]*|[0-9-]*pattern[^ ]*|bsd-impressions#imp-[^ ]*)" | sort -u | sed "s/^/$c\t/" >> "$out"
  echo "$c rc=$rc rows=$n" >&2
done
