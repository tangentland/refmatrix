// Task 24.5 RED (red-245): a simulated `/clear` (d1, d17, R16; AC-12) through the module the kit
// loads: `session.end` reason `clear`, then `$.session.id()` answers a new id, no
// `session.start`, the timers live on and `$.state` is wiped (batch 2 #p8). The outbox half of
// AC-12 needs `engineWrite`: outbox.test.ts.
//
// Task 6d RED (red-6d), AC-15: the wake's lifecycle, in harness mode (the options are the
// module's `register` argument): after a sid change the next `rmx_bus_wait` carries both sids in
// `sessions` (D10); `session.end` reason `exit` stops every wait; `bus_wake: off` makes none;
// `wake_channels` expands `{store}`, and `''` sends `channels: []`.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { ENGINE, HUB_SOCK, STORE_SOCK, fetches, modReady, ok, opsOf, settle, stateSets, start, text, world } from './support.ts'

async function cleared($: any, on: any) {
  const w = world(on)
  await start($, w)
  await w.clock.advance(15_000)
  await $.session.end({ reason: 'clear' })
  w.sid = 's-2'
  w.phase = 'cleared'
  return w
}

describe('clear', () => {
  test('after a `/clear` the tick fires, sends the new session, and `RMX_MOD_LIVE` is under 15 s old', async ($, on) => {
    const w = await cleared($, on)
    await w.clock.advance(15_000)
    const after = fetches(w, 'rmx_store_identity', STORE_SOCK).filter((f: any) => f.phase === 'cleared')
    expect(after.length, 'expected an rmx_store_identity request, received none').toBeGreaterThan(0)
    expect(after.at(-1).body.session).toBe('s-2')
    await w.clock.advance(30_000)
    const marks = opsOf(w, 'env.set', 'cleared').filter((o: any) => o.e.name === 'RMX_MOD_LIVE')
    expect(marks.length, 'the stand-down marker stopped at the clear').toBeGreaterThan(1)
    expect(w.clock.now() - marks.at(-1).at <= 15_000, 'RMX_MOD_LIVE was last set over 15 s ago').toBe(true)
  })

  test('`rmx.*` wiped to version 0 is re-seeded from the store on the next tick', async ($, on) => {
    const w = await cleared($, on)
    w.state.clear()                                  // /clear wipes $.state: every rmx.* back to version 0
    const mark = w.ops.length
    await w.clock.advance(15_000)
    const sets = w.ops.slice(mark).filter((o: any) => o.ev === 'state.set' && o.e.plugin === 'rmx')
    const health = sets.filter((o: any) => o.e.key === 'health')
    const focus = sets.filter((o: any) => o.e.key === 'focus')
    expect(health.length, 'expected state.set rmx.health, received none').toBeGreaterThan(0)
    expect(focus.length, 'expected state.set rmx.focus, received none').toBeGreaterThan(0)
    expect(focus.at(-1).e.value.session).toBe('s-2')
    expect(w.state.get('rmx.health')?.value?.store).toBeDefined()
    const reseed = fetches(w, undefined, STORE_SOCK).filter((f: any) => f.phase === 'cleared')
    expect(reseed.some((f: any) => f.verb === 'rmx_focus' && f.body.session === 's-2'), 'focus not re-seeded from the store').toBe(true)
  })

  test('a tool registered before the clear is still answered by the mod', async ($, on) => {
    const w = await cleared($, on)
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(text(r), 'the call reached next(e)').not.toBe(ENGINE)
    const sent = fetches(w, 'rmx_context', STORE_SOCK)
    expect(sent.length).toBe(1)
    expect(sent[0].body.session).toBe('s-2')
    expect(opsOf(w, 'tool.register', 'cleared').length, 'the tools are process-scoped: none is registered again').toBe(0)
  })
})

const EMPTY_WAIT = { key: 'session:s-1', head_seq: 0, messages: [], acks: [], timeout_s: 20, deliveries: [] }
const busWaits = (w: any) => fetches(w, 'rmx_bus_wait', HUB_SOCK)

describe('clear: the bus wake (task 6d, AC-15)', () => {
  test('after a sid change the next wait\'s `sessions` holds both sids', async () => {
    const h = await modReady(register)
    h.w.verbs.rmx_bus_wait = () => ok(EMPTY_WAIT)
    await h.advance(1000)
    await settle()
    expect(busWaits(h.w).length, 'expected an rmx_bus_wait request, received none').toBeGreaterThan(0)
    await h.end('clear')
    h.w.sid = 's-2'
    h.w.phase = 'cleared'
    await h.advance(2000)
    await settle()
    const after = busWaits(h.w).filter((f: any) => f.phase === 'cleared')
    expect(after.length, 'no wait after the clear').toBeGreaterThan(0)
    const last = after.at(-1).body
    const sids = [last.session, ...(last.args.sessions ?? [])]
    expect(sids, `the wait after the clear names ${JSON.stringify(sids)}`).toContain('s-1')
    expect(sids).toContain('s-2')
  })

  test('`session.end` reason `exit` stops every wait', async () => {
    const h = await modReady(register)
    h.w.verbs.rmx_bus_wait = () => ok(EMPTY_WAIT)
    await h.advance(2000)
    await settle()
    expect(busWaits(h.w).length, 'expected an rmx_bus_wait request, received none').toBeGreaterThan(0)
    await h.end('exit')
    const n = busWaits(h.w).length
    await h.advance(60_000)
    await settle()
    expect(busWaits(h.w).length, 'a wait after session.end (exit)').toBe(n)
  })

  test('`bus_wake: off` makes no wait', async () => {
    const h = await modReady(register, { options: { bus_wake: 'off' } })
    await h.advance(1000)
    await settle()
    expect(fetches(h.w, 'rmx_queues', HUB_SOCK).length, 'the control: the hub was asked nothing at all').toBeGreaterThan(0)
    await h.advance(9000)
    expect(busWaits(h.w).length, 'bus_wake off still waited').toBe(0)
  })

  test('`wake_channels` expands `{store}`; an empty value sends `channels: []`', async () => {
    const h = await modReady(register, { options: { wake_channels: 'proj:{store}:*' } })
    h.w.verbs.rmx_bus_wait = () => ok(EMPTY_WAIT)
    await h.advance(1000)
    await settle()
    expect(busWaits(h.w).length, 'expected an rmx_bus_wait request, received none').toBeGreaterThan(0)
    expect(busWaits(h.w)[0].body.args.channels).toEqual(['proj:proj:*'])

    const e = await modReady(register, { options: { wake_channels: '' } })
    e.w.verbs.rmx_bus_wait = () => ok(EMPTY_WAIT)
    await e.advance(1000)
    await settle()
    expect(busWaits(e.w).length, 'expected an rmx_bus_wait request, received none').toBeGreaterThan(0)
    expect(busWaits(e.w)[0].body.args.channels).toEqual([])
  })
})
