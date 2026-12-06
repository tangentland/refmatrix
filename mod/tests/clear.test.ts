// Task 24.5 RED (red-245): a simulated `/clear` (d1, d17, R16; AC-12) through the module the kit
// loads: `session.end` reason `clear`, then `$.session.id()` answers a new id, no
// `session.start`, the timers live on and `$.state` is wiped (batch 2 #p8). The outbox half of
// AC-12 needs `engineWrite`: outbox.test.ts.
import { describe, expect, test } from 'claude-code/testing'
import { ENGINE, STORE_SOCK, fetches, opsOf, stateSets, start, text, world } from './support.ts'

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
