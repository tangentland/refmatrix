// The agent map (task 24.5 R2, AC-7): tool events carry `agentId` only, never the agent's type
// (re-probe row 11), so the `agent.spawn` hook records `agentId → subagentType` from `next`'s
// answer and 24.6 R6 reads it back with `agentTypeOf`. The map holds whatever name the engine
// gives: `ch-<role>` today, `rmx:<role>` once the mod registers the agents (plan D11).
const TYPES = new Map<string, string>()

export function resetAgents(): void {
  TYPES.clear()
}

export function recordAgent(agentId: unknown, subagentType: unknown): void {
  if (typeof agentId === 'string' && agentId && typeof subagentType === 'string' && subagentType) {
    TYPES.set(agentId, subagentType)
  }
}

// An agent missing from the map is undefined: the caller sends no type.
export function agentTypeOf(agentId: string): string | undefined {
  return TYPES.get(agentId)
}
