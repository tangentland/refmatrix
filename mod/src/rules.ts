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
// allow of its own (ADR 0007 #dispatcher-allow). A `context` answer reaches the model through
// `tool.call`'s result `context: string[]` (re-probe batch 5 row 7; L503 (1)): the PreToolUse
// text is HELD from `tool.check` by `tool_use_id` and attached to that call's result, the
// PostToolUse text is attached after `next`; a text that cannot be attached is said, never
// dropped unsaid. A busy, timed-out or 425 answer from the daemon is NOT a failure to allow on:
// `rmx_rules_fire` opens no store, so D4's "busy never spawns" does not bind it, and the decision
// comes from `rmx verb run rmx_rules_fire` in the project (the shell's `rmx rules fire` makes no
// daemon call either, so its ask and deny units held under load; L503 (2), bug-564). Only when
// that path fails too does a failure allow (`next`'s verdict), add one to `rmx.health.failures`,
// and get said at once on the status line and in one transcript line (#dispatcher-failure; a
// dispatcher fault, an unreadable table, an abort with no daemon-free path). Off unless the
// project records class `rules` (R6's probes, q7).
import { prefilterFires } from './generated/prefilter.ts'
import { agentTypeOf } from './agents.ts'
import { callOf } from './observe.ts'
import type { Call } from './observe.ts'
import { HostError, InFlight, TransportBusy, VerbAbsentError, VerbBusyError } from './generated/errors.ts'
import { engineRead, spawnVerb } from './route.ts'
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

// What the verb answered for one envelope: a deny or an ask (`decision`), and/or the context text
// the model is to read (`context`, delivered through `tool.call`'s result).
type Fired = { decision: 'deny' | 'ask' | null; reason: string; context: string | null }

// A held daemon is not an absent one: the write lane is full (VerbBusyError, NotConfirmed), the
// engine aborted the read (TransportBusy), a key is in flight twice (425 InFlight) or the host's
// own deadline passed (a 504 `DeadlineExceeded`, which the mod reads as a `HostError`).
function isBusy(err: unknown): boolean {
  return err instanceof VerbBusyError || err instanceof TransportBusy || err instanceof InFlight ||
         (err instanceof HostError && /^DeadlineExceeded\b/.test(err.message))
}

// The daemon-free path (L503 (2), 24.5 d5's spawn path): the same host handler in its own process.
async function fireFree($: any, args: Record<string, unknown>, agentId: string | undefined):
    Promise<unknown> {
  const sid = await currentSession($)
  const found = S.found
  if (!found) throw new VerbAbsentError('no store for this session: rmx has nothing to call')
  const warnings: string[] = []
  const result = await spawnVerb($, found, 'rmx_rules_fire', args, { sid, agentId },
                                 m => warnings.push(...m.warnings))
  for (const w of warnings) await say($, `rmx: rmx_rules_fire: warning: ${w}`)
  return result
}

// The decision for one envelope, or null for "no decision and no context" (a prefilter miss or a
// pass: `next`'s verdict). A failure is counted and said here and is `null` too.
async function fire($: any, event: string, env: Record<string, unknown>): Promise<Fired | null> {
  if (!prefilterFires(event, JSON.stringify(env), sidecarTable())) return null
  const args = { event, envelope: env }
  const agentId = typeof env.agent_id === 'string' ? env.agent_id : undefined
  let answer: any
  try {
    try {
      answer = await engineRead($, 'rmx_rules_fire', args, { deadlineS: FIRE_DEADLINE_S, agentId })
    } catch (err) {
      if (!isBusy(err)) throw err
      try {
        answer = await fireFree($, args, agentId)
      } catch (free) {
        throw new Error(`${errText(err)}; the daemon-free path failed too: ${errText(free)}`)
      }
    }
  } catch (err) {
    S.failures += 1
    const text = errText(err)
    await say($, `rmx: ${event}: rules unavailable, the call is allowed (failure ${S.failures}): ` +
                 text)
    await noteLeg($, 'rules', `failed ${S.failures}x, allowed (${text})`)
    return null
  }
  await noteLeg($, 'rules', null)
  const decision = answer?.decision === 'deny' || answer?.decision === 'ask' ? answer.decision : null
  const reason = typeof answer?.reason === 'string' ? answer.reason : ''
  const context = typeof answer?.context === 'string' && answer.context ? answer.context : null
  if (decision === null && context === null) return null
  return { decision, reason, context }
}

// The PreToolUse context held for a call that has not yet reached `tool.call`, by `tool_use_id`.
// Dropped when that call's `tool.call` returns; a denied call never reaches it, so the map is
// bounded: past HELD_MAX the oldest entry goes, said once.
const HELD_MAX = 32
const held = new Map<string, string[]>()
let heldOverflowSaid = false

export function resetRules(): void {
  held.clear()
  heldOverflowSaid = false
}

async function hold($: any, id: string, text: string): Promise<void> {
  held.set(id, [...(held.get(id) ?? []), text])
  while (held.size > HELD_MAX) {
    const oldest = held.keys().next().value as string
    held.delete(oldest)
    if (!heldOverflowSaid) {
      heldOverflowSaid = true
      await say($, `rmx: tool.check: more than ${HELD_MAX} rules context answers wait for their ` +
                   `tool.call; the oldest is dropped (said once)`)
    }
  }
}

// The held PreToolUse text of one call, taken (once) when its `tool.call` returns.
export function takeHeld(id: string | undefined): string[] {
  if (id === undefined) return []
  const texts = held.get(id) ?? []
  held.delete(id)
  return texts
}

// `tool.call`'s answer with the rules' texts added to its `context` array (the engine's own
// entries stay, first). An answer that is not an object cannot carry them: said, with the text.
export async function attachContext($: any, answer: unknown, texts: string[]): Promise<unknown> {
  if (texts.length === 0) return answer
  if (answer !== null && typeof answer === 'object' && !Array.isArray(answer)) {
    const a = answer as Record<string, unknown>
    return { ...a, context: [...(Array.isArray(a.context) ? a.context : []), ...texts] }
  }
  await say($, `rmx: tool.call: rules context not delivered (the call's answer is not an ` +
               `object): ${texts.join(' ').slice(0, 200)}`)
  return answer
}

// `tool.check`: the event carries the tool's input nested (`e.input`, batch 3).
export async function onToolCheck($: any, e: any, next: any): Promise<unknown> {
  if (!works('rules')) return next(e)
  let verdict: { decision: string; reason: string } | null = null
  try {
    const c = await callOf($, { tool: e?.tool, tool_use_id: e?.tool_use_id, agentId: e?.agentId })
    c.input = e?.input && typeof e.input === 'object' ? e.input : {}
    const fired = await fire($, 'PreToolUse', await envelopeOf($, 'PreToolUse', c))
    if (fired?.decision) verdict = { decision: fired.decision, reason: fired.reason }
    // a deny never reaches `tool.call`; an ask may (the user approves), so its text is held too
    if (fired?.context && fired.decision !== 'deny') {
      if (c.toolUseId !== undefined) await hold($, c.toolUseId, fired.context)
      else {
        await say($, `rmx: tool.check: rules context for ${c.tool} not delivered (the event has ` +
                     `no tool_use_id to hold it by): ${fired.context.slice(0, 200)}`)
      }
    }
  } catch (err) {
    S.failures += 1
    await say($, `rmx: tool.check: rules failed, the call is allowed: ${errText(err)}`)
    await noteLeg($, 'rules', `failed ${S.failures}x, allowed (${errText(err)})`)
  }
  if (verdict !== null) return verdict
  return next(e)
}

// `tool.call`'s post half (PostToolUse): the verb sees the call with its response. It decides
// nothing the call can still take back; a failure is counted like the pre half's. Returns the
// context texts to attach to this call's result.
export async function rulesPost($: any, c: Call, answer: unknown): Promise<string[]> {
  try {
    const v = await fire($, 'PostToolUse', await envelopeOf($, 'PostToolUse', c, answer))
    if (v?.decision) {
      await say($, `rmx: PostToolUse: rules ${v.decision} for ${c.tool} after it ran: ${v.reason}`)
    }
    return v?.context ? [v.context] : []
  } catch (err) {
    S.failures += 1
    await say($, `rmx: tool.call: rules post half failed: ${errText(err)}`)
    await noteLeg($, 'rules', `failed ${S.failures}x (${errText(err)})`)
    return []
  }
}
