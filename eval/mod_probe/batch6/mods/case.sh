#!/bin/bash
# case.sh <name> <user-settings-json|-> <project-settings-json|-> [claude args...]
S=/private/tmp/claude-501/s/812276742440/scratchpad/b6
n=$1; us=$2; ps=$3; shift 3
c=$S/cases/$n; rm -rf $c; mkdir -p $c/cfg $c/proj/.claude
[ "$us" != "-" ] && echo "$us" > $c/cfg/settings.json
[ "$ps" != "-" ] && echo "$ps" > $c/proj/.claude/settings.json
( cd $c/proj && CLAUDE_CONFIG_DIR=$c/cfg timeout 90 claude -p "reply OK" "$@" < /dev/null > $c/out.txt 2>&1 )
echo "== $n: $(sed 's/^[^ ]* //' $c/proj/load.log 2>/dev/null | tr '\n' ';')"
[ -s $c/proj/load.log ] || echo "   (no load.log) out: $(head -c 120 $c/out.txt | tr '\n' ' ')"
