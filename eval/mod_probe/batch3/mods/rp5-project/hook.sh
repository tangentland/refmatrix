#!/bin/bash
# logs the envelope's ids and whether the mod's env marker is visible
python3 -c '
import json,sys,os
d=json.load(sys.stdin)
print(d.get("hook_event_name"), "tool=%s" % d.get("tool_name"), "agent_id=%s" % d.get("agent_id"), "agent_type=%s" % d.get("agent_type"), "tool_use_id=%s" % d.get("tool_use_id"), "source=%s" % d.get("source"), "RMX_MOD_PROBE=%s" % os.environ.get("RMX_MOD_PROBE","unset"))
' >> "$CLAUDE_PROJECT_DIR/settings-hook.log"
exit 0
