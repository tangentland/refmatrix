// The bus wake (task-6d D6 to D10): bus mail addressed to this session, to one of its agents, or
// replying to what it published, starts a turn without a poll.
//
// A 1 s tick (`health.ts`'s `every`, so `stopTimers`' epoch stops it at `session.end`, never at
// `clear`) runs ONE `rmx_bus_wait` at a time (the `waking` guard): a long poll of at most 20 s on
// the hub (`loops: 'session'`, `consume: false`). The hub answers one rendered text per recipient
// (`deliveries: [{to, text, acks, held}]`, D5). A delivery to `session:<sid>` is
// `$.prompt.submit({ text })`, only while no main-loop turn runs (D6: the mod tracks `turn.start` /
// `turn.complete` of the main loop; mail that arrives during a turn is held, and at the turn's
// end a fresh `timeout_s: 0` wait decides what is still unread, so mail the turn consumed itself
// is not sent again). A delivery to `session:<sid>:agent:<agentId>` is
// `$.session.send({ to: { agentId }, text })` (batch 10, R2); one the engine refuses or does not
// deliver (`isDelivered: false`) goes into the main loop's prompt, naming the agent (AC-11).
//
// At least once (D7): a delivery's `acks` go back to the hub on the NEXT wait, and only once the
// delivery resolved; a failed one is not acked, so it comes again. Each delivery is acked on its
// own: its acks settle only its recipient's cursors, so a failure elsewhere never repeats mail a
// recipient already took.
//
// Rate (D8, q5): at most one wake per 30 s and 20 per rolling hour. Past the hour's cap the mail
// is held, not acked: one toast per episode and `wake: N held` on the status line.
//
// Failures (D9, G6): each distinct wait or delivery error is one transcript line, a toast at the
// start of its episode and a `wake` note on the status line until a success clears it, never a
// line per retry. A wait backs off 5 s on a busy hub (503) and 30 s on an absent hub or any other
// error. `/clear` (D10): the old sid stays in `sessions` (at most 8), so mail to it, from agents
// launched before the clear, still arrives.
import { callVerb } from './copy.ts'
import { NotConfirmed, TransportBusy, VerbBusyError } from './generated/errors.ts'
import { every } from './health.ts'
import { S, currentSession, errText, hubTarget, say, toast } from './session.ts'
import { noteLeg } from './status.ts'

const TICK_MS = 1_000
const WAIT_S = 20               // the hub's ceiling (D3)
const GAP_MS = 30_000           // q5: at most one wake per 30 s
const HOUR_MS = 3_600_000
const PER_HOUR = 20             // q5: 20 wakes per rolling hour
const BUSY_BACKOFF_MS = 5_000   // D9: 503 or busy
const OTHER_BACKOFF_MS = 30_000 // D9: an absent hub or any other error
// a refused delivery is retried after 2 s (D9 sets no number for it): short enough that the
// next wait comes well inside AC-10's 5 s window, so an ack sent early would be seen there
const DELIVERY_BACKOFF_MS = 2_000
const MAX_SESSIONS = 8          // D10
const AGENT = ':agent:'

type Leg = 'wait' | 'submit' | 'send'
type Delivery = { to: string; text: string; acks: unknown[]; held?: number }

function fresh() {
  return {
    on: false,
    waking: false,
    // a main-loop turn runs (D6); a subagent's turn holds nothing
    busy: false,
    // deliveries held for the end of the running turn: no wait until `turn.complete`
    holding: false,
    // no wait before this time (a back-off, or the rate's next opening)
    nextAt: 0,
    channels: [] as string[],
    // the acks of resolved deliveries, sent on the next wait (D7)
    pendingAcks: [] as unknown[],
    // every session id this process had, oldest first (D10)
    sids: [] as string[],
    wakes: [] as number[],
    heldN: 0,
    capToasted: false,
    errs: { wait: null, submit: null, send: null } as Record<Leg, string | null>,
    note: null as string | null,
  }
}

export const W = fresh()

export function resetWake(): void {
  Object.assign(W, fresh())
}

// The subscription patterns from the option: comma-separated, `{store}` expanded; a `session:`
// pattern is the hub's refusal (D1), so it is dropped here, said once.
async function channelsOf($: any): Promise<string[]> {
  const store = S.found?.storeName ?? ''
  const out: string[] = []
  const refused: string[] = []
  for (const raw of String(S.options.wake_channels ?? '').split(',')) {
    const p = raw.trim().replaceAll('{store}', store)
    if (!p) continue
    if (p.startsWith('session')) refused.push(p)
    else if (!out.includes(p)) out.push(p)
  }
  if (refused.length > 0) {
    await say($, `rmx: wake: wake_channels ${refused.join(', ')} refused: a session: address ` +
                 'is reached only by address')
  }
  return out
}

// Handshake step (j): the wake starts when the option is on and a store was found.
export async function startWake($: any): Promise<void> {
  if (S.options.bus_wake !== 'on' || !S.found) return
  resetWake()
  W.on = true
  W.channels = await channelsOf($)
  await every($, TICK_MS, () => wakeTick($, WAIT_S))
}

// `turn.start` of the main loop: a turn runs; nothing is submitted until it completes.
export function onTurnStart(e: any): void {
  if (typeof e?.agentId === 'string' && e.agentId) return
  W.busy = true
}

// `turn.complete` of the main loop: idle again; a fresh `timeout_s: 0` wait decides what is
// still unread (D6), on the next clock step, outside the hook.
export async function onTurnEnd($: any, e: any): Promise<void> {
  if (typeof e?.agentId === 'string' && e.agentId) return
  W.busy = false
  W.holding = false
  if (!W.on) return
  const epoch = S.epoch
  await $.clock.after(0, async () => {
    if (epoch !== S.epoch || !S.active) return
    await wakeTick($, 0)
  })
}

async function drawNote($: any): Promise<void> {
  const parts: string[] = []
  if (W.heldN > 0) parts.push(`${W.heldN} held`)
  for (const leg of ['wait', 'submit', 'send'] as Leg[]) if (W.errs[leg]) parts.push(W.errs[leg]!)
  const text = parts.length > 0 ? parts.join('; ') : null
  if (text === W.note) return
  W.note = text
  await noteLeg($, 'wake', text)
}

const LEG_OP: Record<Leg, string> = { wait: 'bus_wait', submit: 'prompt.submit', send: 'session.send' }

// One line, one toast and the status note per distinct error of a leg (D9).
async function failed($: any, leg: Leg, err: unknown, extra = ''): Promise<void> {
  const text = `${LEG_OP[leg]}: ${errText(err)}`
  if (W.errs[leg] === text) return
  W.errs[leg] = text
  await say($, `rmx: wake: ${text}${extra}`)
  await toast($, `rmx: the bus wake failed: ${text}`)
  await drawNote($)
}

async function cleared($: any, leg: Leg): Promise<void> {
  if (W.errs[leg] === null) return
  W.errs[leg] = null
  await drawNote($)
}

function backoffFor(err: unknown): number {
  return err instanceof VerbBusyError || err instanceof NotConfirmed || err instanceof TransportBusy
    ? BUSY_BACKOFF_MS : OTHER_BACKOFF_MS
}

function noteSid(sid: string): void {
  if (!sid) return
  W.sids = [...W.sids.filter(s => s !== sid), sid].slice(-MAX_SESSIONS)
}

export async function wakeTick($: any, timeoutS: number): Promise<void> {
  if (!W.on || W.waking) return
  const now = Number(await $.clock.now())
  if (now < W.nextAt) return
  if (W.holding && timeoutS !== 0) return
  W.waking = true
  try {
    const sid = await currentSession($)
    noteSid(sid)
    const args: Record<string, any> = { channels: W.channels, timeout_s: timeoutS, consume: false,
                                        loops: 'session' }
    const others = W.sids.filter(s => s !== sid)
    if (others.length > 0) args.sessions = others
    const acks = W.pendingAcks
    if (acks.length > 0) args.ack = acks
    let answer: any
    try {
      answer = await callVerb($, hubTarget(), 'rmx_bus_wait', args, { session: sid })
    } catch (err) {
      W.nextAt = Number(await $.clock.now()) + backoffFor(err)
      await failed($, 'wait', err)
      return
    }
    W.pendingAcks = W.pendingAcks.slice(acks.length)
    await cleared($, 'wait')
    await deliver($, answer)
  } catch (err) {
    await say($, `rmx: wake: ${errText(err)}`)
  } finally {
    W.waking = false
  }
}

const isAgent = (to: string) => to.includes(AGENT)
const agentOf = (to: string) => to.slice(to.indexOf(AGENT) + AGENT.length)

async function deliver($: any, answer: any): Promise<void> {
  const ds: Delivery[] = (Array.isArray(answer?.deliveries) ? answer.deliveries : [])
    .filter((d: any) => d && typeof d.to === 'string' && typeof d.text === 'string')
  if (ds.length === 0) {
    W.holding = false
    return
  }
  // D6: a main-loop delivery waits for the running turn's end (and the fresh wait there)
  if (W.busy && ds.some(d => !isAgent(d.to))) {
    W.holding = true
    return
  }
  const now = Number(await $.clock.now())
  W.wakes = W.wakes.filter(t => now - t < HOUR_MS)
  if (W.wakes.length >= PER_HOUR) {
    // D8: over the hour's cap the mail is held, not acked: one toast, a status count
    const n = Math.max(Array.isArray(answer?.messages) ? answer.messages.length : 0, ds.length) +
              ds.reduce((k, d) => k + (typeof d.held === 'number' ? d.held : 0), 0)
    W.nextAt = W.wakes[0] + HOUR_MS
    if (!W.capToasted) {
      W.capToasted = true
      await toast($, `rmx: bus wake: ${n} message${n === 1 ? '' : 's'} held: ${PER_HOUR} wakes ` +
                     'in the last hour; it resumes when the hour allows')
    }
    if (W.heldN !== n) {
      W.heldN = n
      await drawNote($)
    }
    return
  }
  const last = W.wakes.at(-1)
  if (last !== undefined && now - last < GAP_MS) {
    W.nextAt = last + GAP_MS            // D8: later mail coalesces into the next wake
    return
  }
  let delivered = 0
  let failedAny = false
  for (const d of ds) {
    if (await deliverOne($, d)) {
      W.pendingAcks.push(...(Array.isArray(d.acks) ? d.acks : []))
      delivered += 1
    } else {
      failedAny = true
    }
  }
  if (delivered > 0) {
    W.wakes.push(now)
    W.capToasted = false
    if (W.heldN !== 0) {
      W.heldN = 0
      await drawNote($)
    }
  }
  if (failedAny) W.nextAt = Number(await $.clock.now()) + DELIVERY_BACKOFF_MS
}

// One delivery; true when it resolved (its acks may be sent).
async function deliverOne($: any, d: Delivery): Promise<boolean> {
  if (!isAgent(d.to)) return submit($, d.text)
  const agentId = agentOf(d.to)
  let why: unknown
  try {
    const r: any = await $.session.send({ to: { agentId }, text: d.text })
    if (r?.isDelivered !== false) {
      await cleared($, 'send')
      return true
    }
    why = new Error(`not delivered to agent ${agentId} (isDelivered: false)`)
  } catch (err) {
    why = err
  }
  // AC-11: the text goes to the main loop, naming the agent; one line says so
  await failed($, 'send', why, `; the mail for agent ${agentId} goes to the main loop`)
  if (W.busy) return false
  return submit($, `rmx bus: this mail is for agent ${agentId}, which could not be reached ` +
                   `(${errText(why)}); it is delivered here instead.\n\n${d.text}`)
}

async function submit($: any, text: string): Promise<boolean> {
  try {
    await $.prompt.submit({ text })
  } catch (err) {
    await failed($, 'submit', err)
    return false
  }
  await cleared($, 'submit')
  return true
}
