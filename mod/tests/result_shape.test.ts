// Task 24.5 RED (red-245): a tool result is a STRING (d4, q3 (a); AC-13), through
// `$.tool.call` on the mod's context tool under the kit, with `http.fetch` answered by the
// host's recorded bodies (mod/tests/fixtures/store_bodies.ts, tests/test_verb_host_http.py).
import { describe, expect, test } from 'claude-code/testing'
import { STORE_SOCK, fetches, logs, reply, start, storeBody, text, world } from './support.ts'

describe('result_shape', () => {
  test('a recorded 200 body resolves `text == JSON.stringify(dict)`', async ($, on) => {
    const w = world(on)
    await start($, w)
    const rec = storeBody('context_200')
    w.verbs.rmx_context = () => reply(rec.status, rec.body)
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(fetches(w, 'rmx_context', STORE_SOCK).length, 'no tool named mcp__rmx__context answered').toBe(1)
    expect(typeof r?.result).toBe('string')
    expect(r.result).toBe(JSON.stringify(rec.body.result))
    expect(r.isError === true).toBe(false)
  })

  test('a recorded 422 body resolves `isError` with `"VerbError: …"`', async ($, on) => {
    const w = world(on)
    await start($, w)
    const rec = storeBody('verb_error_422')
    w.verbs.rmx_context = () => reply(rec.status, rec.body)
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(fetches(w, 'rmx_context', STORE_SOCK).length, 'no tool named mcp__rmx__context answered').toBe(1)
    expect(r?.isError).toBe(true)
    expect(r.result).toBe(`VerbError: ${rec.body.error.message}`)
  })

  test("a body's `warnings` become `ui.log` lines and follow the JSON (per q3)", async ($, on) => {
    const w = world(on)
    await start($, w)
    const rec = storeBody('context_200')
    const warned = { ...rec.body, warnings: ['the idempotency key was not recorded'] }
    w.verbs.rmx_context = () => reply(200, warned)
    const before = logs(w).length
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(fetches(w, 'rmx_context', STORE_SOCK).length, 'no tool named mcp__rmx__context answered').toBe(1)
    const s = text(r)
    const json = JSON.stringify(rec.body.result)
    expect(s.startsWith(json), s.slice(0, 200)).toBe(true)
    expect(s.slice(json.length)).toContain('the idempotency key was not recorded')
    expect(logs(w).slice(before).filter(l => l.includes('the idempotency key was not recorded')).length).toBe(1)
  })
})
