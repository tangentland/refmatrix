# P12b (36.5 A2, L620): does a file the project CLAUDE.md @-imports (as this repo imports
# `.refmatrix/PRIMER.md`) reach a subagent, in each form? If it does, a primer imported there is
# already in every subagent's context and a primer block or step would deliver it twice.
# The agent must relay the import's nonce from its context without reading any file.
run_probe() {
  newproj P12b; I=$(nonce P12IMP); T=$(nonce P12TASK); export PROBE_TOKENS="$I,$T"
  mkdir -p "$P/.claude/agents"
  printf 'Probe primer: %s\n' "$I" > "$P/prim.md"
  printf '# Project\n\n@prim.md\n' > "$P/CLAUDE.md"
  printf -- '---\nname: p12agent\ndescription: probe agent p12b\ntools: Read\n---\nYou are p12agent. Do what the task says, briefly.\n' > "$P/.claude/agents/p12agent.md"
  echo '{"hooks":[{"event":"SubagentStart","label":"substart-log"}]}' > "$P/spec.json"
  settings "$P/spec.json"
  Q="Task token $T. Do not use any tool. List every token starting P12IMP visible anywhere in your context (system context, project instructions), or NONE. Reply with just that."
  PROBE_FORM=fg ask "Use the Agent tool once: subagent_type p12agent, prompt: '$Q' Give me its reply verbatim, and nothing from your own context."
  echo "[fg] session=$SID"; where "$I"
  PROBE_FORM=bg ask "Use the Agent tool once with run_in_background true: subagent_type p12agent, prompt: '$Q' Wait for completion and give me its reply verbatim, nothing from your own context."
  echo "[bg] session=$SID"; where "$I"
  PROBE_FORM=fork ask "Fork yourself once (a forked subagent; if unavailable reply FORK-UNAVAILABLE). The fork's task: $Q Give me the fork's reply verbatim."
  echo "[fork] session=$SID"; where "$I"
}
