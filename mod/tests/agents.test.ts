// Task 24.5 RED (red-245): the agent map (R2; AC-7). `agentTypeOf` reads module memory, and a
// module the kit loads is not the instance a test imports (red-245, probed on 2.1.333), so this
// file imports `register` itself and runs its `agent.spawn` hook through the harness
// (tests/support.ts). It imports `../src/agents.ts`, which 24.5 adds: until then the file does
// not load, and only this file fails for it (the kit refuses a dynamic import: notes, issue 1).
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { agentTypeOf } from '../src/agents.ts'
import { harness } from './support.ts'

describe('handshake', () => {
  test("`agent.spawn` records `a1 → ch-builder` and returns `next`'s answer unchanged", async () => {
    const h = harness()
    await h.load(register)
    const answer = { model: 'claude-sonnet-5-5', agentId: 'a1' }
    const got = await h.fire('agent.spawn', { subagentType: 'ch-builder', prompt: 'p', description: 'd' },
                             () => answer)
    expect(got).toEqual({ model: 'claude-sonnet-5-5', agentId: 'a1' })
    expect(agentTypeOf('a1')).toBe('ch-builder')
    expect(agentTypeOf('a-never-spawned')).toBeUndefined()
    // the map keeps whatever name the engine gives (plan D11: `rmx:<role>` once registered)
    await h.fire('agent.spawn', { subagentType: 'rmx:ch-runner', prompt: 'p', description: 'd' },
                 () => ({ model: 'm', agentId: 'a2' }))
    expect(agentTypeOf('a2')).toBe('rmx:ch-runner')
    expect(agentTypeOf('a1')).toBe('ch-builder')
  })
})
