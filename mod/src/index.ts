// The mod's one module (task 24.4 AC-5, task 24.5 R1): `register` wires the hooks and the engine
// calls them. A module is loaded by its `register` export; every event hook is registered with a
// literal event name and `$.noun.event(...)` at the call site, the only form the loader accepts
// (re-probe row 2).
//
//   session.start  the handshake (R2): discovery, identity, the tools registered, the tick
//   session.end    reason `clear` keeps the timers; any other stops them (d1)
//   tool.call      one matcher per generated tool (R1): serve it, or `next(e)` for a tool this
//                  session did not register (R11)
//   agent.spawn    records `agentId -> subagentType` for 24.6 (R2)
//
// Every hook body is in a `try`; the catch writes `rmx: <event>: <Type>: <message>` to the
// transcript (G6) and continues the chain, except for a `tool.call` on a tool the mod registered:
// nothing beneath serves it, so the catch answers the error itself (L480 (6)).
import type { Register } from 'claude-code'
import { TOOLS } from './generated/verbs.ts'
import { recordAgent, resetAgents } from './agents.ts'
import { handshake, onSessionEnd } from './handshake.ts'
import { serveToolCall } from './route.ts'
import { resetSidecar } from './sidecar.ts'
import { S, TOOL_PREFIX, errText, normaliseOptions, resetModule, say } from './session.ts'

// `userConfig` reaches the module as `register`'s second argument, defaults filled (re-probe, 2.1.333)
export const register: Register = ((on: any, options?: any) => {
  resetModule(normaliseOptions(options))
  resetAgents()
  resetSidecar()

  on('session.start', async ($: any, e: any, next: any) => {
    try {
      await handshake($)
    } catch (err) {
      await say($, `rmx: session.start: ${errText(err)}`)
    }
    return next(e)
  })

  on('session.end', async ($: any, e: any, next: any) => {
    try {
      await onSessionEnd($, e.reason)
    } catch (err) {
      await say($, `rmx: session.end: ${errText(err)}`)
    }
    return next(e)
  })

  for (const t of TOOLS) {
    on('tool.call', { tool: `${TOOL_PREFIX}${t.name}` }, async ($: any, e: any, next: any) => {
      // R11: a call for a tool this session never registered (a collision, a skipped schema) is
      // the engine's, or another server's
      if (!S.registered.has(String(e.tool))) return next(e)
      try {
        return await serveToolCall($, e as any)
      } catch (err) {
        const text = errText(err)
        await say($, `rmx: tool.call: ${e.tool}: ${text}`)
        return { isError: true, result: text }
      }
    }).catch(($: any, e: any, next: any) => {
      // the engine's own failure of this hook (its budget, a fault beneath): the failure is the
      // tool's answer when the mod registered the tool, else the call goes on
      if (!S.registered.has(String(e.tool))) return next(e)
      return { isError: true, result: `HookFailed: ${errText(next?.error ?? 'the hook failed')}` }
    })
  }

  on('agent.spawn', async ($: any, e: any, next: any) => {
    const answer = await next(e)
    try {
      recordAgent((answer as any)?.agentId, e.subagentType)
    } catch (err) {
      await say($, `rmx: agent.spawn: ${errText(err)}`)
    }
    return answer
  }).catch(($: any, e: any, next: any) => next(e))
}) as unknown as Register
