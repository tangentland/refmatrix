// Task 24.5 RED (red-245): `userConfig` and the timers (R14, R15; AC-11) through the module the
// kit loads, with a non-default option (`test(name, { options }, ...)`: the kit hands the
// options to `register(on, options)`, probed on 2.1.333) and the kit's mocked clock.
import { describe, expect, test } from 'claude-code/testing'
import { STORE_SOCK, fetches, opsOf, start, world } from './support.ts'

describe('config', () => {
  test('`health_interval_s = 5` ticks every 5 s; after `session.end` exit no timer fires', { options: { health_interval_s: 5 } }, async ($, on) => {
    const w = world(on)
    await start($, w)
    const ticks = () => fetches(w, 'rmx_store_identity', STORE_SOCK).filter((f: any) => f.phase !== 'start').length
    const base = ticks()
    await w.clock.advance(5_000)
    expect(ticks() - base, `expected 1 tick at 5 s, received ${ticks() - base}`).toBe(1)
    await w.clock.advance(5_000)
    expect(ticks() - base).toBe(2)
    await w.clock.advance(4_000)
    expect(ticks() - base, 'a tick before its 5 s').toBe(2)
    w.phase = 'ended'
    await $.session.end({ reason: 'exit' })
    const afterEnd = w.ops.length
    await w.clock.advance(60_000)
    const fired = w.ops.slice(afterEnd).filter((o: any) => o.ev === 'http.fetch' || o.ev === 'env.set')
    expect(fired.length, `a timer fired after session.end exit: ${JSON.stringify(fired.map((o: any) => o.e.url ?? o.e.name))}`).toBe(0)
  })
})
