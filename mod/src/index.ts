// The mod's one module (task 24.4 AC-5, task 24.5 R1): `register` wires the hooks and the engine
// calls them. A module is loaded by its `register` export; every event hook is registered with a
// literal event name and `$.noun.event(...)` at the call site, the only form the loader accepts
// (re-probe row 2).
//
//   session.start  the handshake (R2): discovery, identity, the tools registered, the tick
//   session.end    reason `clear` keeps the timers; any other stops them (d1)
//   tool.call      (24.6 R2, R6) FIRST, every tool: observe it around `next`, run the rules'
//                  post half and attach the rules' context texts to the result; registered before the per-tool hooks so the mod's own tools are
//                  observed around their answer
//   tool.call      one matcher per generated tool (R1): serve it, or `next(e)` for a tool this
//                  session did not register (R11)
//   agent.spawn    records `agentId -> subagentType` for 24.6 (R2)
//   prompt.submit  (24.6 R1) the input observe, then scan, recall and the curator line
//   turn.complete  (24.6 R5) `say`, summarize --promote, the sync hand-off; (task-6d D6) a
//                  second hook: the main loop is idle again, the bus wake re-waits
//   turn.start     (task-6d D6) a main-loop turn runs: the bus wake holds the session's mail
//   tool.check     (24.6 R6) the compiled table's pre half through `rmx_rules_fire`
//   tool.describe  (24.7 d8, q5) learns this copy's plugin id for X-Rmx-Mod-Provenance; the
//                  engine's answer is returned unchanged
//
// Each 24.6 hook works its class only when the project records it in `mod_guard` (q7).
//
// Every hook body is in a `try`; the catch writes `rmx: <event>: <Type>: <message>` to the
// transcript (G6) and continues the chain, except for a `tool.call` on a tool the mod registered:
// nothing beneath serves it, so the catch answers the error itself (L480 (6)).
import type { Register } from 'claude-code'
import { TOOLS } from './generated/verbs.ts'
import { recordAgent, resetAgents } from './agents.ts'
import { onPromptSubmit } from './context.ts'
import { handshake, onSessionEnd } from './handshake.ts'
import { callOf, observePost, observePre } from './observe.ts'
import type { Call } from './observe.ts'
import { noteProvider } from './copy.ts'
import { serveToolCall } from './route.ts'
import { attachContext, onToolCheck, resetRules, rulesPost, takeHeld } from './rules.ts'
import { resetSidecar } from './sidecar.ts'
import { S, TOOL_PREFIX, errText, normaliseOptions, resetModule, say } from './session.ts'
import { works } from './standdown.ts'
import { onTurnComplete } from './stop.ts'
import { onTurnEnd, onTurnStart, resetWake } from './wake.ts'

// `userConfig` reaches the module as `register`'s second argument, defaults filled (re-probe, 2.1.333)
export const register: Register = ((on: any, options?: any) => {
  resetModule(normaliseOptions(options))
  resetAgents()
  resetSidecar()
  resetRules()
  resetWake()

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

  // 24.6 R2, R3, R6: every tool call, every loop. The answer `next` gives is returned as given,
  // plus the rules' context texts in its `context` array (L503 (1)).
  on('tool.call', async ($: any, e: any, next: any) => {
    const observing = works('tool')
    const ruling = works('rules')
    if (!observing && !ruling) return next(e)
    let call: Call | undefined
    try {
      call = await callOf($, e)
      if (observing) await observePre($, call)
    } catch (err) {
      await say($, `rmx: tool.call: ${errText(err)}`)
    }
    let answer: unknown
    let pre: string[] = []
    try {
      answer = await next(e)
    } finally {
      // the PreToolUse text held for this call is dropped here, whatever `next` did
      pre = ruling ? takeHeld(call?.toolUseId ?? (typeof e?.tool_use_id === 'string' ? e.tool_use_id : undefined)) : []
    }
    let post: string[] = []
    if (call !== undefined) {
      try {
        if (observing) await observePost($, call, answer)
        if (ruling) post = await rulesPost($, call, answer)
      } catch (err) {
        await say($, `rmx: tool.call: ${errText(err)}`)
      }
    }
    // a rules `context` answer reaches the model as entries of this result's `context` (L503 (1))
    return await attachContext($, answer, [...pre, ...post])
  }).catch(($: any, e: any, next: any) => next(e))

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

  on('prompt.submit', async ($: any, e: any, next: any) => onPromptSubmit($, e, next))
    .catch(($: any, e: any, next: any) => next(e))

  on('turn.complete', async ($: any, e: any, next: any) => onTurnComplete($, e, next))
    .catch(($: any, e: any, next: any) => next(e))

  // task-6d D6: the bus wake tracks the main loop's turns (a subagent's hold nothing) and submits
  // only while none runs; at a main-loop turn's end it re-waits (`timeout_s: 0`) on the next
  // clock step. 24.6's `turn.complete` leg above is unchanged and runs on a woken turn as on any.
  on('turn.start', async ($: any, e: any, next: any) => {
    try {
      onTurnStart(e)
    } catch (err) {
      await say($, `rmx: turn.start: ${errText(err)}`)
    }
    return next(e)
  }).catch(($: any, e: any, next: any) => next(e))

  on('turn.complete', async ($: any, e: any, next: any) => {
    try {
      await onTurnEnd($, e)
    } catch (err) {
      await say($, `rmx: turn.complete: wake: ${errText(err)}`)
    }
    return next(e)
  }).catch(($: any, e: any, next: any) => next(e))

  on('tool.check', async ($: any, e: any, next: any) => onToolCheck($, e, next))
    .catch(($: any, e: any, next: any) => next(e))

  on('tool.describe', async ($: any, e: any, next: any) => {
    try {
      noteProvider(e)
    } catch (err) {
      await say($, `rmx: tool.describe: ${errText(err)}`)
    }
    return next(e)
  })
}) as unknown as Register
