// `tool.check` as a transport of the compiled table (task 24.6 R6, plan D7; ADR 0007).
//
// `decide` runs in Python ONCE (`rmx_rules_fire`: the same table, once-ledger, budget and ledger
// rows as `rmx rules fire`); the mod holds no matcher of its own. It reads the PROJECT's prefilter
// sidecar held at the handshake (24.5 `sidecarTable()`) through the generated `prefilterFires`,
// and asks the verb only on a hit. The envelope is the hook's: `hook_event_name`, `tool_name`,
// `tool_input`, `session_id`, `cwd`, `tool_response` on the post half, and `agent_id` with
// `agent_type` (24.5's agent map; tool events carry no type, row 11) ONLY for a subagent, as the
// hook envelope does (`LIMITS_LITERAL` and `who:` read the key's presence).
//
// A deny or an ask is answered by the mod; a pass is `next`'s verdict: the mod never builds an
// allow of its own (ADR 0007 #dispatcher-allow). EVERY failure allows (`next`'s verdict), adds
// one to `rmx.health.failures`, and is said at once on the status line and in one transcript
// line (#dispatcher-failure). Off unless the project records class `rules` (R6's probes, q7).
import { prefilterFires } from './generated/prefilter.ts'
import { agentTypeOf } from './agents.ts'
import { callOf } from './observe.ts'
import type { Call } from './observe.ts'
import { engineRead } from './route.ts'
import { S, currentSession, errText, say } from './session.ts'
import { sidecarTable } from './sidecar.ts'
import { works } from './standdown.ts'
import { noteLeg } from './status.ts'

const FIRE_DEADLINE_S = 9          // the verb's declared bound (DISPATCH_TIMEOUT_S less 1, D8)

export async function envelopeOf($: any, event: string, c: Call,
                                 response?: unknown): Promise<Record<string, unknown>> {
  const sid = await currentSession($)
  const env: Record<string, unknown> = {
    hook_event_name: event, tool_name: c.tool, tool_input: c.input, session_id: sid, cwd: c.cwd,
  }
  if (event === 'PostToolUse') env.tool_response = response
  if (c.agentId) {
    env.agent_id = c.agentId
    const type = agentTypeOf(c.agentId)
    if (type !== undefined) env.agent_type = type
  }
  return env
}

// The decision for one envelope, or null for "no decision" (a prefilter miss, a pass, or a
// failure: each is `next`'s verdict). A failure is counted and said here.
async function fire($: any, event: string, env: Record<string, unknown>):
    Promise<{ decision: string; reason: string } | null> {
  if (!prefilterFires(event, JSON.stringify(env), sidecarTable())) return null
  let answer: any
  try {
    answer = await engineRead($, 'rmx_rules_fire', { event, envelope: env },
                              { deadlineS: FIRE_DEADLINE_S,
                                agentId: typeof env.agent_id === 'string' ? env.agent_id : undefined })
  } catch (err) {
    S.failures += 1
    const text = errText(err)
    await say($, `rmx: ${event}: rules unavailable, the call is allowed (failure ${S.failures}): ` +
                 text)
    await noteLeg($, 'rules', `failed ${S.failures}x, allowed (${text})`)
    return null
  }
  await noteLeg($, 'rules', null)
  const decision = answer?.decision
  const reason = typeof answer?.reason === 'string' ? answer.reason : ''
  if (decision === 'deny' || decision === 'ask') return { decision, reason }
  if (typeof answer?.context === 'string' && answer.context) {
    // re-probe row 7: no context form a tool event delivers was found, so the inject is said,
    // never dropped unsaid (`rules` stays off until a form is shown)
    await say($, `rmx: ${event}: rules context for ${String(env.tool_name)} not delivered (no ` +
                 `form reaches the model from a tool event): ${answer.context.slice(0, 200)}`)
  }
  return null
}

// `tool.check`: the event carries the tool's input nested (`e.input`, batch 3).
export async function onToolCheck($: any, e: any, next: any): Promise<unknown> {
  if (!works('rules')) return next(e)
  let verdict: { decision: string; reason: string } | null = null
  try {
    const c = await callOf($, { tool: e?.tool, tool_use_id: e?.tool_use_id, agentId: e?.agentId })
    c.input = e?.input && typeof e.input === 'object' ? e.input : {}
    verdict = await fire($, 'PreToolUse', await envelopeOf($, 'PreToolUse', c))
  } catch (err) {
    S.failures += 1
    await say($, `rmx: tool.check: rules failed, the call is allowed: ${errText(err)}`)
    await noteLeg($, 'rules', `failed ${S.failures}x, allowed (${errText(err)})`)
  }
  if (verdict !== null) return verdict
  return next(e)
}

// `tool.call`'s post half (PostToolUse): the verb sees the call with its response. It decides
// nothing the call can still take back; a failure is counted like the pre half's.
export async function rulesPost($: any, c: Call, answer: unknown): Promise<void> {
  try {
    const v = await fire($, 'PostToolUse', await envelopeOf($, 'PostToolUse', c, answer))
    if (v !== null) {
      await say($, `rmx: PostToolUse: rules ${v.decision} for ${c.tool} after it ran: ${v.reason}`)
    }
  } catch (err) {
    S.failures += 1
    await say($, `rmx: tool.call: rules post half failed: ${errText(err)}`)
    await noteLeg($, 'rules', `failed ${S.failures}x (${errText(err)})`)
  }
}
