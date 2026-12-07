// Task 24.5 RED (red-245): the health tick and the status line (R6, R7; AC-5) through the module
// the kit loads, on the kit's mocked clock (`mock.clock`, tests/support.ts).
import { describe, expect, test } from 'claude-code/testing'
import {
  STORE, STORE_SOCK, STORE_VERSION, discoverUp, fetches, identity, lastStatus, rejection, start,
  statuses, toasts, world,
} from './support.ts'

const ID = `${STORE}/identity.json`
const TICK = 15_000

function setPid(w: any, pid: number, over: Record<string, any> = {}) {
  w.files[ID] = JSON.stringify(identity({ pid, ...over }))
}

describe('health', () => {
  test('pid 10 → 11 with no `stopped_at` toasts fast-exit', async ($, on) => {
    const w = world(on)
    setPid(w, 10)
    w.discover = () => discoverUp({ pid: 10 }, { pid: 10 })
    await start($, w)
    await w.clock.advance(TICK)
    const quiet = toasts(w).length
    setPid(w, 11)                                   // a new daemon, and the old record has no stopped_at
    await w.clock.advance(TICK)
    const told = toasts(w).slice(quiet)
    expect(told.some(t => /fast[- ]exit/i.test(t)), `expected a ui.toast op, received ${told.length ? JSON.stringify(told) : 'none'}`).toBe(true)
    expect(fetches(w, 'rmx_store_identity', STORE_SOCK).length).toBeGreaterThan(1)
  })

  test('a graceful restart (the record carried `stopped_at`) is no fast-exit', async ($, on) => {
    const w = world(on)
    setPid(w, 10)
    w.discover = () => discoverUp({ pid: 10 }, { pid: 10 })
    await start($, w)
    await w.clock.advance(TICK)
    setPid(w, 10, { stopped_at: '2026-12-04T10:00:00.000Z', stopped_epoch: 1796378400 })
    w.verbs.rmx_store_identity = (req: any) => rejection('missing', req.socketPath, 'rmx_store_identity')
    await w.clock.advance(TICK)
    delete w.verbs.rmx_store_identity
    const quiet = toasts(w).length
    setPid(w, 11)
    await w.clock.advance(TICK)
    const told = toasts(w).slice(quiet)
    expect(told.some(t => /fast[- ]exit/i.test(t)), `a graceful stop was toasted: ${JSON.stringify(told)}`).toBe(false)
  })

  test('three pid changes in 5 min toast crash-loop', async ($, on) => {
    const w = world(on)
    setPid(w, 10)
    w.discover = () => discoverUp({ pid: 10 }, { pid: 10 })
    await start($, w)
    await w.clock.advance(TICK)
    for (const pid of [11, 12, 13]) {
      setPid(w, pid)
      await w.clock.advance(TICK)
    }
    const told = toasts(w)
    expect(told.some(t => /crash[- ]?loop/i.test(t)), `expected a ui.toast op, received ${told.length ? JSON.stringify(told) : 'none'}`).toBe(true)
  })

  test('the status line for up, busy, absent, skew, hub down (5 cases)', async ($, on) => {
    const w = world(on)
    w.queuesStale = 3
    await start($, w)
    await w.clock.advance(TICK)
    const up = lastStatus(w)
    expect(up, `up: expected "rmx … ●up …", received ${JSON.stringify(up)}`).toBeDefined()
    // The store's version is the fixture's STORE_VERSION (MOD_VERSION), never a literal (bug-587).
    const v = STORE_VERSION.replaceAll('.', '\\.')
    expect(up).toMatch(new RegExp(`^rmx proj ●up \\| v${v} \\| focus: .* \\| q:3`))
    expect(up).not.toContain('≠')
    expect(up).not.toContain('hub↓')

    w.verbs.rmx_store_identity = (req: any) => rejection('engine_abort_read', req.socketPath, 'rmx_store_identity')
    await w.clock.advance(TICK)
    expect(lastStatus(w), 'busy').toContain('◐busy')

    w.verbs.rmx_store_identity = (req: any) => rejection('missing', req.socketPath, 'rmx_store_identity')
    await w.clock.advance(TICK)
    expect(lastStatus(w), 'absent').toContain('○absent')

    delete w.verbs.rmx_store_identity
    w.files[`${STORE}/identity.json`] = JSON.stringify(identity({ version: '0.0.1-other' }))
    await w.clock.advance(TICK)
    const skew = lastStatus(w) ?? ''
    expect(skew, 'skew').toContain('≠')
    expect(skew).toContain('0.0.1-other')

    w.hubUp = false
    await w.clock.advance(TICK)
    expect(lastStatus(w), 'hub down').toContain('hub↓')
    expect(statuses(w).length).toBeGreaterThan(4)
  })

  test('`http_error` toasts once naming the path and length', async ($, on) => {
    const w = world(on)
    const path = `/w/${'p'.repeat(100)}/.refmatrix/rmxd-http.sock`
    const err = `HTTP socket path ${path} is ${path.length} bytes; AF_UNIX allows at most 104`
    w.files[ID] = JSON.stringify(identity({ http_socket: null, http_error: err }))
    w.discover = () => discoverUp({ http_socket: null, http_error: err }, { http_socket: null })
    await start($, w)
    await w.clock.advance(TICK)
    await w.clock.advance(TICK)
    const told = toasts(w).filter(t => t.includes(path))
    expect(told.length, `expected 1 ui.toast op, received ${told.length}`).toBe(1)
    expect(told[0]).toContain(String(path.length))
  })
})
