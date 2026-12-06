#!/bin/sh
# settings hook: logs the event, the marker and the envelope's cwd / agent fields
env_in=$(cat)
printf '%s %s RP9_MARK=%s cwd=%s agent_id=%s\n' "$(date -u +%H:%M:%S)" "$1" "${RP9_MARK:-unset}" "$(printf '%s' "$env_in" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("cwd"))' 2>&1)" "$(printf '%s' "$env_in" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("agent_id"))' 2>&1)" >> /private/tmp/claude-501/s/812276742440/scratchpad/b5/settings-hook.log
exit 0
