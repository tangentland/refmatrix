// Task 24.5 RED (red-245): the outbox (R8, d9-d11; AC-6) and its half of AC-12 (R16). An
// engine write is reached only through `engineWrite($, verb, args)` (`../src/route.ts`), which
// needs the plugin's `$`: this file imports `register` and `engineWrite` itself and runs them
// through the harness (tests/support.ts), whose stand-in `$` answers every op as the kit world
// does and whose clock fires the health tick. The outbox is `$.store` `outbox` (R8), the
// harness's store. Until 24.5 adds route.ts the file does not load (notes, issue 1).
// Pinned: the time an entry is recorded at and aged by is `$.clock.now()` (notes, issue 8).
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { engineWrite } from '../src/route.ts'
import {
  PROJECT, STORE, discoverUp, fail, fetches, harness, identity, logs, ok, opsOf, rejection, toasts,
} from './support.ts'

const TICK = 15_000
const VERB = 'rmx_focus_observe'               // an engine-surface write (24.6's observe)

async function ready(options: Record<string, any> = {}) {
  const h = harness({ options })
  await h.load(register)
  await h.start()
  return h
}
// the daemon absent AND the spawn failing: an engine write lands in the outbox (d9)
function absent(w: any) {
  w.verbs[VERB] = (req: any) => rejection('missing', req.socketPath, VERB)
  w.verbs.rmx_focus_note = (req: any) => rejection('missing', req.socketPath, 'rmx_focus_note')
  w.spawn = () => ({ deny: "ENOENT: no such file or directory, posix_spawn '/opt/rmx/bin/rmx'" })
}
function upAgain(w: any) {
  delete w.verbs[VERB]
  delete w.verbs.rmx_focus_note
}
const outbox = (w: any): any[] => w.store.get('outbox') ?? []
const tu = (n: string) => ({ tool_use_id: n, tool: 'Bash', kind: 'tool' })
async function write(h: any, args: any) {
  try { await engineWrite(h.$, VERB, args) } catch { /* the outbox is the record, not the throw */ }
}
const replays = (w: any) => fetches(w, VERB).filter((f: any) => f.phase === 'replay')

describe('outbox', () => {
  test('an `engineWrite` absent + spawn-failed is enqueued with a key and replayed once on the next up tick', async () => {
    const h = await ready()
    absent(h.w)
    await write(h, tu('tu-1'))
    const queued = outbox(h.w)
    expect(queued.length, `expected 1 outbox entry, received ${queued.length}`).toBe(1)
    upAgain(h.w)
    h.w.phase = 'replay'
    await h.advance(TICK)
    const sent = replays(h.w)
    expect(sent.length, `expected 1 replay request, received ${sent.length}`).toBe(1)
    const key = sent[0].body.idempotency_key
    expect(typeof key === 'string' && key.length > 0, 'the replay carries no idempotency key').toBe(true)
    expect(JSON.stringify(queued[0])).toContain(key)
    expect(sent[0].body.args).toEqual(tu('tu-1'))
    expect(outbox(h.w)).toEqual([])
    await h.advance(TICK)
    expect(replays(h.w).length, 'replayed twice').toBe(1)
  })

  test("a model tool's write in that state answers an error and enqueues nothing", async () => {
    const h = await ready()
    absent(h.w)
    const r = await h.toolCall('mcp__rmx__focus_note', { text: 'n' })
    expect(r?.isError, `expected isError, received ${r === undefined ? 'no answer from the mod' : JSON.stringify(r)}`).toBe(true)
    expect(outbox(h.w)).toEqual([])
    expect(opsOf(h.w, 'store.set').filter((o: any) => o.e.key === 'outbox').length).toBe(0)
  })

  test('past `outbox_max_entries` the oldest is dropped with a toast and a line each time', async () => {
    const h = await ready({ outbox_max_entries: 3 })
    absent(h.w)
    const t0 = toasts(h.w).length
    for (const n of ['tu-1', 'tu-2', 'tu-3', 'tu-4', 'tu-5']) await write(h, tu(n))
    const q = JSON.stringify(outbox(h.w))
    expect(outbox(h.w).length).toBe(3)
    for (const n of ['tu-3', 'tu-4', 'tu-5']) expect(q).toContain(n)
    for (const n of ['tu-1', 'tu-2']) expect(q).not.toContain(n)
    const told = toasts(h.w).slice(t0).filter(t => /outbox/i.test(t))
    expect(told.length, `expected 2 drop toasts, received ${told.length}`).toBe(2)
    expect(logs(h.w).filter(l => /outbox/i.test(l) && /drop/i.test(l)).length).toBe(2)
  })

  test('a 425 stays queued; `NotConfirmed` is dropped and the pass goes on; busy stops the pass', async () => {
    const h = await ready()
    absent(h.w)
    for (const n of ['tu-1', 'tu-2', 'tu-3', 'tu-4']) await write(h, tu(n))
    expect(outbox(h.w).length).toBe(4)
    upAgain(h.w)
    let pass = 1
    h.w.verbs[VERB] = (req: any) => {
      const id = req.body?.args?.tool_use_id
      if (pass === 1 && id === 'tu-1') return fail(503, 'NotConfirmed', 'the write is not confirmed; the daemon may still complete it')
      if (pass === 1 && id === 'tu-3') return fail(425, 'InFlight', 'the key is running', { 'retry-after': '1' })
      if (pass === 2 && id === 'tu-3') return fail(503, 'VerbBusyError', 'the daemon is busy')
      return ok({ observed: id })
    }
    h.w.phase = 'replay'
    const t0 = toasts(h.w).length
    await h.advance(TICK)
    const p1 = replays(h.w).map((f: any) => f.body.args.tool_use_id)
    expect(p1.length, `expected 2 replay requests, received ${p1.length}`).toBeGreaterThan(1)
    expect(p1).toEqual(['tu-1', 'tu-2', 'tu-3', 'tu-3'])      // tu-3: client.ts's one 425 retry
    expect(JSON.stringify(outbox(h.w).map((e: any) => JSON.stringify(e).match(/tu-\d/)?.[0]))).toBe('["tu-3","tu-4"]')
    expect(toasts(h.w).slice(t0).length, 'NotConfirmed: one toast').toBe(1)
    expect(logs(h.w).filter(l => l.includes('NotConfirmed')).length, 'NotConfirmed: one line').toBe(1)
    pass = 2
    const n1 = replays(h.w).length
    await h.advance(TICK)
    const p2 = replays(h.w).slice(n1).map((f: any) => f.body.args.tool_use_id)
    expect(p2, 'busy stops the pass').toEqual(['tu-3'])
    expect(outbox(h.w).length).toBe(2)
    pass = 3
    const n2 = replays(h.w).length
    await h.advance(TICK)
    expect(replays(h.w).slice(n2).map((f: any) => f.body.args.tool_use_id)).toEqual(['tu-3', 'tu-4'])
    expect(outbox(h.w)).toEqual([])
  })

  test('an entry 3 days + 1 minute old is dropped unsent with the notices', async () => {
    const h = await ready()
    absent(h.w)
    await write(h, tu('tu-old'))
    expect(outbox(h.w).length).toBe(1)
    upAgain(h.w)
    h.jump(3 * 86_400_000 + 60_000)
    h.w.phase = 'replay'
    const t0 = toasts(h.w).length
    const l0 = logs(h.w).length
    await h.advance(TICK)
    expect(replays(h.w).length, 'the old entry was sent').toBe(0)
    expect(outbox(h.w)).toEqual([])
    const told = toasts(h.w).slice(t0)
    expect(told.length, `expected a ui.toast op, received ${told.length ? JSON.stringify(told) : 'none'}`).toBe(1)
    expect(logs(h.w).slice(l0).length).toBeGreaterThan(0)
  })
})

describe('clear', () => {
  test('an entry queued before the clear replays under its own session, one after under the new', async () => {
    const h = await ready()
    absent(h.w)
    await write(h, tu('tu-before'))
    await h.end('clear')
    h.w.sid = 's-2'
    await write(h, tu('tu-after'))
    expect(outbox(h.w).length).toBe(2)
    upAgain(h.w)
    h.w.phase = 'replay'
    await h.advance(TICK)
    const sent = replays(h.w)
    const by = Object.fromEntries(sent.map((f: any) => [f.body.args.tool_use_id, f.body.session]))
    expect(by).toEqual({ 'tu-before': 's-1', 'tu-after': 's-2' })
  })
})

// 0920-B2 (L503 (3)): `$.store` is ONE file per plugin id, shared by every project's session, so
// the outbox keeps each entry's STORE and replays only the current store's entries; and it saves
// with `ifVersion`, so two sessions queuing at once lose none. A session is a harness (its own
// `$`, its own project, its own daemon answers); the `$.store` beneath them is one.
const OTHER = '/w/other'
const OTHER_STORE = `${OTHER}/.refmatrix`

// a session of another project (`/w/other`, its own store and socket) over the SAME `$.store`
async function sessionOf(shared: any, project: 'a' | 'b', sid: string) {
  const h = harness()
  h.w.store = shared.w.store                                  // one plugin file, every session
  h.w.storeVersions = shared.w.storeVersions
  Object.defineProperty(h.w, 'storeLast', { get: () => shared.w.storeLast, set: (v: number) => { shared.w.storeLast = v } })
  h.w.sid = sid
  if (project === 'b') {
    h.w.root = OTHER
    h.w.dirs.add(OTHER); h.w.dirs.add(OTHER_STORE)
    h.w.files[`${OTHER_STORE}/identity.json`] = JSON.stringify(identity({}, OTHER_STORE))
    h.w.discover = () => discoverUp({}, {}, OTHER_STORE)
  }
  await h.load(register)
  await h.start()
  return h
}
const ids = (reqs: any[]) => reqs.map((f: any) => f.body.args.tool_use_id)

describe('outbox across stores (0920-B2)', () => {
  test('an entry queued under store A is never sent to store B, and is sent when A\'s session ticks', async () => {
    const a1 = await sessionOf({ w: harness().w }, 'a', 's-a1')
    absent(a1.w)
    await write(a1, tu('tu-A'))
    expect(outbox(a1.w).length, 'fixture: store A queued its write').toBe(1)

    // project B opens (its handshake replays) and ticks, its daemon up: nothing of A's goes to B
    const b = await sessionOf(a1, 'b', 's-b')
    b.w.phase = 'replay'
    await b.advance(TICK)
    await b.advance(TICK)
    const toB = fetches(b.w, VERB)
    expect(toB.length, `expected no ${VERB} request from store B's session, received ${toB.length}: ${JSON.stringify(ids(toB))}`).toBe(0)
    expect(outbox(a1.w).length, 'A\'s entry is still queued after B\'s ticks').toBe(1)

    // B queues its own write (its daemon absent): B's tick sends B's, only B's, to B's socket
    absent(b.w)
    await write(b, tu('tu-B'))
    upAgain(b.w)
    // the lead's edit (bug-575): B's own failed direct write (answered `missing` while B's daemon was
    // absent) is in the fetch list too; only what B's tick sends counts as the replay
    const beforeTick = fetches(b.w, VERB).length
    await b.advance(TICK)
    const sentB = fetches(b.w, VERB).slice(beforeTick)
    expect(ids(sentB), 'B replays its own entry and none of A\'s').toEqual(['tu-B'])
    expect(sentB[0].socketPath).toBe(`${OTHER_STORE}/rmxd-http.sock`)
    expect(outbox(a1.w).length, 'A\'s entry survived B\'s replay').toBe(1)

    // A's session again: its tick sends A's entry to A's socket, once
    const a2 = await sessionOf(a1, 'a', 's-a2')
    a2.w.phase = 'replay'
    await a2.advance(TICK)
    const sentA = fetches(a2.w, VERB)
    expect(ids(sentA), 'A\'s entry is sent when A\'s session ticks').toEqual(['tu-A'])
    expect(sentA[0].socketPath).toBe(`${STORE}/rmxd-http.sock`)
    expect(sentA[0].body.session, 'under the session it was recorded under').toBe('s-a1')
    expect(outbox(a1.w)).toEqual([])
  })

  test('two sessions queuing at once lose no entry', async () => {
    const s1 = await sessionOf({ w: harness().w }, 'a', 's-1')
    const s2 = await sessionOf(s1, 'a', 's-2')
    absent(s1.w); absent(s2.w)
    await Promise.all([write(s1, tu('tu-1')), write(s2, tu('tu-2')),
                       write(s1, tu('tu-3')), write(s2, tu('tu-4'))])
    const got = outbox(s1.w).map((e: any) => e.args.tool_use_id).sort()
    expect(got, `expected 4 queued entries, received ${JSON.stringify(got)}`).toEqual(['tu-1', 'tu-2', 'tu-3', 'tu-4'])
    // the writes carry the store version they read: a save over a newer one is retried, not blind
    const sets = opsOf(s1.w, 'store.set').concat(opsOf(s2.w, 'store.set')).filter((o: any) => o.e.key === 'outbox')
    expect(sets.every((o: any) => o.e.ifVersion !== undefined), 'an outbox save without `ifVersion`').toBe(true)
  })

  // green-0920o: the races RED could not gate (red-0920 notes, issue 5), seen with a writer that
  // lands between a session's read of `outbox` and its save, as another session's would.
  test('a save that loses the version race re-reads and keeps the other session\'s entry', async () => {
    const h = await ready()
    absent(h.w)
    const other = { key: 'k-other', verb: VERB, args: tu('tu-other'), session: 's-x', ts: 1, store: STORE }
    let armed = true
    class Racing extends Map<string, number> {
      get(k: string) {
        const v = super.get(k)
        if (k === 'outbox' && armed) {          // the other writer lands right after this read
          armed = false
          h.w.store.set('outbox', [other]); h.w.storeLast += 1; this.set('outbox', h.w.storeLast)
        }
        return v
      }
    }
    h.w.storeVersions = new Racing(h.w.storeVersions)
    await write(h, tu('tu-mine'))
    const got = outbox(h.w).map((e: any) => e.args.tool_use_id).sort()
    expect(got, `expected both entries, received ${JSON.stringify(got)}`).toEqual(['tu-mine', 'tu-other'])
  })

  test('a replay\'s removal of what it sent keeps an entry queued while it sent', async () => {
    const h = await ready()
    absent(h.w)
    await write(h, tu('tu-1'))
    upAgain(h.w)
    h.w.phase = 'replay'
    // the host's answer for the replayed write is the moment another session queues its own
    h.w.verbs[VERB] = () => {
      h.w.store.set('outbox', [...outbox(h.w), { key: 'k-late', verb: VERB, args: tu('tu-late'), session: 's-x', ts: 1, store: STORE }])
      h.w.storeLast += 1; h.w.storeVersions.set('outbox', h.w.storeLast)
      return undefined
    }
    await h.advance(TICK)
    const left = outbox(h.w).map((e: any) => e.args.tool_use_id)
    expect(left, `expected only the late entry to stay, received ${JSON.stringify(left)}`).toEqual(['tu-late'])
  })

  test('an entry recorded before entries carried a store is replayed by the current store', async () => {
    const h = await ready()
    h.w.store.set('outbox', [{ key: 'k-old', verb: VERB, args: tu('tu-old'), session: 's-old', ts: Number(await h.$.clock.now()) }])
    h.w.storeLast += 1; h.w.storeVersions.set('outbox', h.w.storeLast)
    h.w.phase = 'replay'
    await h.advance(TICK)
    expect(ids(replays(h.w))).toEqual(['tu-old'])
    expect(outbox(h.w)).toEqual([])
  })
})
