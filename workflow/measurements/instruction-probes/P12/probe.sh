# P12 (36.5 A2, L620): does a PreToolUse hook's additionalContext, returned on a SUBAGENT's tool
# call (an envelope carrying `agent_id`), reach that subagent, in each form? This is the delivery a
# first-tool-call primer would use (the dispatcher's PreToolUse step, once per agent_id).
# The hook answers only when the raw envelope holds `agent_id` (a subagent's call), so the main
# session's own calls get nothing (the negative control). Positive control: a SubagentStart hook's
# nonce (P9's delivery), which must reach the same agent.
run_probe() {
  newproj P12; N=$(nonce P12CTX); S=$(nonce P12SUB); T=$(nonce P12TASK); export PROBE_TOKENS="$N,$S,$T"
  mkdir -p "$P/.claude/agents"; echo "p12 readme" > "$P/README.txt"
  printf -- '---\nname: p12agent\ndescription: probe agent p12\ntools: Read\n---\nYou are p12agent. Do what the task says, briefly.\n' > "$P/.claude/agents/p12agent.md"
  cat > "$P/spec.json" <<J
{"hooks":[
 {"event":"PreToolUse","matcher":"Read","label":"pre-sub-ctx","out_if_token":["agent_id","{\"hookSpecificOutput\":{\"hookEventName\":\"PreToolUse\",\"additionalContext\":\"$N\"}}"]},
 {"event":"SubagentStart","label":"substart-control","out":"{\"hookSpecificOutput\":{\"hookEventName\":\"SubagentStart\",\"additionalContext\":\"$S\"}}"}]}
J
  settings "$P/spec.json"
  Q="Task token $T. First use the Read tool on README.txt. Then list every token starting P12CTX or P12SUB visible anywhere in your context (hook output, tool results, system context), or NONE. Reply with just that."
  PROBE_FORM=fg ask "Use the Agent tool once: subagent_type p12agent, prompt: '$Q' Give me its reply verbatim."
  echo "[fg] session=$SID pre-ctx relayed: $(seen "$N")  substart control relayed: $(seen "$S")"; where "$N" "$S"
  PROBE_FORM=bg ask "Use the Agent tool once with run_in_background true: subagent_type p12agent, prompt: '$Q' Wait for completion and give me its reply verbatim."
  echo "[bg] session=$SID pre-ctx relayed: $(seen "$N")  substart control relayed: $(seen "$S")"; where "$N" "$S"
  PROBE_FORM=fork ask "Fork yourself once (a forked subagent; if unavailable reply FORK-UNAVAILABLE). The fork's task: $Q Give me the fork's reply verbatim."
  echo "[fork] session=$SID pre-ctx relayed: $(seen "$N")  substart control relayed: $(seen "$S")"; where "$N" "$S"
}
