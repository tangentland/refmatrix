// Task 6d RED (red-6d): the bus wake, the mod's half (AC-10 to AC-14; AC-15 is clear.test.ts).
// Written BEFORE the build (task-6d-bus-wake, approved L529); GREEN makes them pass and never
// edits them. The E line each failed on at the RED sha is in
// workflow/implementation_summaries/6d-red-notes.md.
//
// Harness mode (support.ts): the module under test is `register` itself, its hooks fired with
// the probed event shapes (batch 9: `turn.start` carries `turnId`, `text` and, in a subagent,
// `agentId`; `turn.complete` the keys 24.6 recorded), its timers on the stand-in clock. The hub
// answers `rmx_bus_wait` from a mailbox: an answer carries at most one pending delivery of D5's
// shape `{to, text, acks, held}`, and a wait whose `ack` equals the head delivery's `acks` settles
// it. The mod treats `acks` as opaque (D7: it sends an answer's acks back on its next wait), so a
// mailbox ack is any token; the recorded hub answer (`HUB_BODIES.bus_wait_wake`, recorded by
// tests/test_hub_http.py) is checked for the same fields in the first test.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { HUB_BODIES } from './fixtures/hub_bodies.ts'
import {
  HUB_SOCK, beneathOf, fail, fetches, lastStatus, logs, modReady, ok, opsOf, settle, toasts,
} from './support.ts'

const SID = 's-1'
const ADDR = `session:${SID}`
const TURN = { answer: 'done', durationMs: 900, isAborted: false, turnId: 't-1', reason: 'stop', usage: {} }

const delivery = (n: number, to: string = ADDR, text?: string) => ({
  to, text: text ?? `rmx bus: 1 message for ${to} (mail ${n}); data from sender-a on the bus`,
  acks: [{ key: to, seq: n }], held: 0,
})
const answer = (ds: any[]) => ({ key: ADDR, head_seq: 100, messages: [], acks: ds.flatMap((d: any) => d.acks),
                                  timeout_s: 20, deliveries: ds })

function mailbox(h: any) {
  const box = { queue: [] as any[], settled: [] as any[] }
  h.w.verbs.rmx_bus_wait = (req: any) => {
    const ack = req.body?.args?.ack
    if (ack != null && box.queue.length > 0 && JSON.stringify(ack) === JSON.stringify(box.queue[0].acks)) {
      box.settled.push(box.queue.shift())
    }
    return ok(answer(box.queue.slice(0, 1)))
  }
  return box
}

const waits = (w: any) => fetches(w, 'rmx_bus_wait', HUB_SOCK)
const acked = (w: any) => waits(w).filter((f: any) => f.body?.args?.ack != null &&
                                                      !(Array.isArray(f.body.args.ack) && f.body.args.ack.length === 0))
const submits = (w: any) => opsOf(w, 'prompt.submit')
const wakeLines = (w: any) => logs(w).filter(l => /wake|bus_wait|prompt\.submit|session\.send/i.test(l))

describe('wake', () => {
  test('the recorded hub answer carries what the wake reads: a delivery per recipient, `{to, text, acks, held}`', () => {
    const rec: any = (HUB_BODIES as any).bus_wait_wake
    expect(rec, 'expected the recorded rmx_bus_wait answer HUB_BODIES.bus_wait_wake').toBeDefined()
    expect(rec.status).toBe(200)
    const ds = rec.body.result.deliveries
    expect(ds.map((d: any) => d.to).sort()).toEqual(['session:S-6d-rec', 'session:S-6d-rec:agent:ag-6d'])
    for (const d of ds) {
      expect(typeof d.text).toBe('string')
      expect(d.acks).toBeDefined()
      expect(typeof d.held).toBe('number')
    }
  })

  test('AC-10: a delivery to the session is submitted once, as the plugin\'s prompt, and the next wait carries its acks', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    const d = delivery(1)
    box.queue.push(d)
    await h.advance(1000)
    await settle()
    const subs = submits(h.w)
    expect(subs.length, `expected 1 prompt.submit, got ${subs.length}`).toBe(1)
    expect(subs[0].e.text).toBe(d.text)
    expect(subs[0].e.asUser, 'a wake is never `asUser` (D5)').toBeUndefined()
    expect(subs[0].e.wait, 'a wake waits for idle (D6): no `wait`').toBeUndefined()

    const first = waits(h.w)[0]
    expect(first.body.args.loops).toBe('session')
    expect(first.body.args.consume, 'the mod waits with consume=false (D7)').toBe(false)
    expect(first.body.session).toBe(SID)
    expect(first.body.args.channels, 'wake_channels defaults to proj:{store}:*').toEqual(['proj:proj:*'])

    await h.advance(1000)
    await settle()
    const next = waits(h.w).find((f: any) => f.seq > subs[0].seq)
    expect(next, 'no wait after the submit').toBeDefined()
    expect(next.body.args.ack, 'the next wait does not carry the delivery\'s acks').toEqual(d.acks)
    expect(box.queue.length).toBe(0)
    expect(submits(h.w).length, 'the settled mail was submitted again').toBe(1)
  })

  test('AC-10: a rejected submit sends no ack and says one line', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    h.w.submitDeny = 'the session is not accepting prompts'
    box.queue.push(delivery(1))
    await h.advance(5000)
    await settle()
    expect(submits(h.w).length, 'expected a prompt.submit attempt, got none').toBeGreaterThan(0)
    expect(acked(h.w).length, 'a wait acked mail whose submit was rejected').toBe(0)
    expect(box.queue.length).toBe(1)
    const lines = wakeLines(h.w)
    expect(lines.length, `expected 1 transcript line for the rejected submit, got ${lines.length}: ${lines.join(' | ')}`).toBe(1)
  })

  test('AC-11: a delivery to an agent is `session.send({ to: { agentId } })`', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    const d = delivery(1, `${ADDR}:agent:ag-7`, 'mail for the agent ag-7')
    box.queue.push(d)
    await h.advance(1000)
    await settle()
    const sends = opsOf(h.w, 'session.send')
    expect(sends.length, `expected 1 session.send, got ${sends.length}`).toBe(1)
    expect(sends[0].e.to).toEqual({ agentId: 'ag-7' })
    expect(sends[0].e.text).toBe(d.text)
    expect(submits(h.w).length, 'agent mail was submitted to the main loop').toBe(0)
  })

  test('AC-11: a rejected send puts the text, naming the agent, into the session\'s prompt and says one line', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    h.w.sendDeny = 'no such agent: ag-7'
    const d = delivery(1, `${ADDR}:agent:ag-7`, 'mail for the agent ag-7')
    box.queue.push(d)
    await h.advance(2000)
    await settle()
    expect(opsOf(h.w, 'session.send').length, 'expected a session.send attempt, got none').toBeGreaterThan(0)
    const subs = submits(h.w)
    expect(subs.length, `expected 1 prompt.submit (the fallback), got ${subs.length}`).toBe(1)
    expect(subs[0].e.text).toContain('ag-7')
    expect(subs[0].e.text).toContain(d.text)
    const lines = wakeLines(h.w)
    expect(lines.length, `expected 1 transcript line, got ${lines.length}: ${lines.join(' | ')}`).toBe(1)
  })

  test('AC-12: no submit while a main-loop turn runs; at `turn.complete` a `timeout_s: 0` wait, then the submit', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    await h.fire('turn.start', { turnId: 't-1', text: 'the person\'s prompt' }, beneathOf(h, {}))
    box.queue.push(delivery(1))
    await h.advance(5000)
    await settle()
    expect(waits(h.w).length, 'the mod stopped waiting during the turn').toBeGreaterThan(0)
    expect(submits(h.w).length, 'a submit while a main-loop turn runs').toBe(0)
    expect(acked(h.w).length, 'mail held for idle was acked').toBe(0)

    const mark = h.w.seq
    await h.fire('turn.complete', { ...TURN }, beneathOf(h, {}))
    await h.advance(0)
    await settle()
    const after = waits(h.w).filter((f: any) => f.seq > mark)
    expect(after.length, 'no wait at turn.complete').toBeGreaterThan(0)
    expect(after[0].body.args.timeout_s, 'the wait at turn.complete is not `timeout_s: 0`').toBe(0)
    const subs = submits(h.w)
    expect(subs.length, `expected 1 prompt.submit, got ${subs.length}`).toBe(1)
    expect(subs[0].seq).toBeGreaterThan(after[0].seq)
  })

  test('AC-12: a subagent\'s `turn.start` holds nothing', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    await h.fire('turn.start', { turnId: 't-2', text: 'a subagent task', agentId: 'ag-x' }, beneathOf(h, {}))
    box.queue.push(delivery(1))
    await h.advance(2000)
    await settle()
    expect(submits(h.w).length, `expected 1 prompt.submit, got ${submits(h.w).length}`).toBe(1)
  })

  test('AC-13: two deliveries 10 s apart give one submit, the next at 30 s', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    box.queue.push(delivery(1))
    await h.advance(1000)
    await settle()
    expect(submits(h.w).length, `expected 1 prompt.submit, got ${submits(h.w).length}`).toBe(1)
    const t1 = submits(h.w)[0].at
    await h.advance(10_000)
    box.queue.push(delivery(2))
    await h.advance(t1 + 29_000 - h.w.now())
    await settle()
    expect(submits(h.w).length, 'a second wake within 30 s of the first').toBe(1)
    await h.advance(2_000)
    await settle()
    expect(submits(h.w).length, 'the held mail was not submitted at 30 s').toBe(2)
    expect(submits(h.w)[1].e.text).toBe(delivery(2).text)
  })

  test('AC-13: the 21st wake in an hour is held: one toast, status `wake: N held`, no ack', async () => {
    const h = await modReady(register)
    const box = mailbox(h)
    for (let n = 1; n <= 25; n++) box.queue.push(delivery(n))
    await h.advance(30_000 * 22)
    await settle()
    expect(submits(h.w).length, `expected 20 wakes in the first 11 minutes, got ${submits(h.w).length}`).toBe(20)
    await h.advance(240_000)
    await settle()
    expect(submits(h.w).length, 'a 21st wake inside the hour').toBe(20)
    expect(acked(h.w).length, 'held mail was acked').toBe(20)
    const held = toasts(h.w).filter(t => /held/i.test(t))
    expect(held.length, `expected 1 toast for the held mail, got ${held.length}: ${held.join(' | ')}`).toBe(1)
    expect(lastStatus(h.w) ?? '').toMatch(/wake: \d+ held/)
  })

  test('bug-606: two deliveries, one fails: only that delivery\'s mail comes again (acks per delivery)', async () => {
    // bsd-0930b 6d-S2 (b): the merge ruling acks each delivery once IT resolved; the mailbox
    // here answers every pending delivery (the RED mailbox answers one), and an ack settles
    // each delivery whose acks it carries.
    const h = await modReady(register)
    const mine = delivery(1)
    const agents = delivery(2, `${ADDR}:agent:ag-7`, 'mail for the agent ag-7')
    const box = { queue: [mine, agents] as any[] }
    h.w.verbs.rmx_bus_wait = (req: any) => {
      const ack = JSON.stringify(req.body?.args?.ack ?? [])
      box.queue = box.queue.filter((d: any) => !d.acks.every((a: any) => ack.includes(JSON.stringify(a))))
      return ok(answer(box.queue))
    }
    h.w.submitDeny = 'the session is not accepting prompts'
    await h.advance(1000)
    await settle()
    expect(opsOf(h.w, 'session.send').length, 'the agent delivery was not sent').toBe(1)
    expect(submits(h.w).length, 'the session delivery was not attempted').toBe(1)
    await h.advance(40_000)
    await settle()
    const acks = acked(h.w).map((f: any) => f.body.args.ack)
    expect(acks, 'the resolved agent delivery was not acked on its own').toEqual([agents.acks])
    expect(box.queue, 'the failed session delivery was settled, or the agent one kept').toEqual([mine])
    expect(opsOf(h.w, 'session.send').length, 'the agent mail came again after its delivery resolved').toBe(1)
    expect(submits(h.w).length, 'the failed session mail did not come again').toBeGreaterThan(1)
  })

  test('AC-14: an absent hub is one line, a status note and no wait for 30 s; 503 backs off 5 s; a success clears the note', async () => {
    const h = await modReady(register)
    h.w.hubUp = false
    await h.advance(1000)
    await settle()
    expect(waits(h.w).length, 'expected a wait, got none').toBe(1)
    expect(wakeLines(h.w).length, `expected 1 line for the absent hub, got ${wakeLines(h.w).length}`).toBe(1)
    expect(lastStatus(h.w) ?? '', 'the status line has no `wake` note').toMatch(/wake/)
    await h.advance(28_000)
    expect(waits(h.w).length, 'a wait inside the 30 s back-off after an absent hub').toBe(1)
    await h.advance(3_000)
    await settle()
    expect(waits(h.w).length, 'no wait after the 30 s back-off').toBe(2)
    expect(wakeLines(h.w).length, 'the same error again added a line').toBe(1)

    h.w.hubUp = true
    h.w.verbs.rmx_bus_wait = () => fail(503, 'VerbBusyError', 'the hub-wait lane is full; retry shortly')
    const before = waits(h.w).length
    await h.advance(31_000)
    await settle()
    const busy = waits(h.w).slice(before)
    expect(busy.length, 'no wait after the absent back-off').toBe(1)
    await h.advance(busy[0].at + 4_000 - h.w.now())
    expect(waits(h.w).length - before, 'a wait inside the 5 s back-off after a 503').toBe(1)
    await h.advance(2_000)
    await settle()
    expect(waits(h.w).length - before, 'no wait after the 5 s back-off').toBe(2)

    mailbox(h)
    await h.advance(6_000)
    await settle()
    expect(lastStatus(h.w) ?? '', 'a success did not clear the `wake` note').not.toMatch(/wake/)
  })
})
