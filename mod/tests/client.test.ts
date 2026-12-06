// Task 24.4 RED (L377, L379), R1 `client.ts`, AC-2: the generated route client, run under
// `claude plugin test mod` with `$.http.fetch` answered beneath it (a scripted engine: the one
// process boundary here) and `$.clock.sleep` recorded, never waited.
//
// Pinned by this file (the spec names none; see the RED notes): `callVerb($, target, name, args,
// opts)` with `target = { socketPath, tier: 'store' | 'hub' }`; the fetch resolves `{ status, ok,
// text, headers }` (probe batch 2 shows `status`, `ok`, `text`); a 425's wait is `$.clock.sleep`.
import { test, expect } from 'claude-code/testing'
import { ROUTES } from '../src/generated/verbs.ts'
import {
  HostError, HubJobUnsupported, InFlight, NotConfirmed, SchemaMismatch, SessionRequired,
  SessionUnresolved, TransportAbsent, TransportBusy, UnknownJob, VerbAbsentError, VerbArgsError,
  VerbBusyError, VerbError,
} from '../src/generated/errors.ts'
import { callVerb } from '../src/generated/client.ts'
import { MOD_VERSION } from '../src/version.ts'

type Req = { url: string; init: any; body: any }
// The engine's runtime has no global `Headers`: a response's headers are a plain lowercase-keyed
// record that also answers `get(name)`, so a client may read them either way.
type Hdrs = Record<string, string> & { get: (name: string) => string | null }
type Reply = { status: number; ok: boolean; text: string; headers: Hdrs; json: () => Promise<any> }
type Step = (req: Req) => Reply | Error

const STORE = { socketPath: '/tmp/rmx-c/store.sock', tier: 'store' as const }
const HUB = { socketPath: '/tmp/rmx-c/hub.sock', tier: 'hub' as const }
const SESSION = { session: 'sess-1' }

function hdrs(rec: Record<string, string>): Hdrs {
  const low: Record<string, string> = {}
  for (const [k, v] of Object.entries(rec)) low[k.toLowerCase()] = v
  Object.defineProperty(low, 'get', { value: (n: string) => low[n.toLowerCase()] ?? null, enumerable: false })
  return low as Hdrs
}
function reply(status: number, body: unknown, headers: Record<string, string> = {}): Reply {
  return { status, ok: status >= 200 && status < 300, text: JSON.stringify(body),
           headers: hdrs(headers), json: async () => body }
}
const ok = (result: unknown) => reply(200, { ok: true, result })
const accepted = (job_id: string) => reply(202, { ok: true, job_id })
const fail = (status: number, type: string, message = `${type} happened`, headers = {}) =>
  reply(status, { ok: false, error: { type, message } }, headers)
const poll = (status: string, extra: object = {}) => ok({ status, ...extra })

function engine(steps: Step[]) {
  const reqs: Req[] = []
  const slept: number[] = []
  const left = [...steps]
  const $ = {
    http: {
      fetch: async (url: string, init: any) => {
        const req = { url, init, body: init?.body ? JSON.parse(init.body) : undefined }
        reqs.push(req)
        const step = left.shift()
        if (!step) throw new Error(`unscripted request #${reqs.length}: ${url}`)
        const r = step(req)
        if (r instanceof Error) throw r
        return r
      },
    },
    clock: { sleep: async (ms: number) => { slept.push(ms) } },
  }
  return { $: $ as any, reqs, slept }
}
const header = (req: Req, name: string) =>
  Object.entries(req.init?.headers ?? {}).find(([k]) => k.toLowerCase() === name.toLowerCase())?.[1]
const verbOf = (req: Req) => req.url.split('/v1/verbs/')[1]

test('a sync read POSTs 24.2 R5 to the store socket with the verb hash and returns the result', async () => {
  const e = engine([() => ok({ hits: [1] })])
  const r = await callVerb(e.$, STORE, 'rmx_context', { ref: 'x' },
    { ...SESSION, caller: { agent_id: 'ag-1' } })
  expect(r).toEqual({ hits: [1] })
  expect(e.reqs.length).toBe(1)
  const q = e.reqs[0]
  expect(q.url).toBe('http://rmx/v1/verbs/rmx_context')
  expect(q.init.method).toBe('POST')
  expect(q.init.socketPath).toBe(STORE.socketPath)
  expect(header(q, 'X-Rmx-Schema')).toBe(ROUTES.rmx_context.hash)
  expect(q.body.args).toEqual({ ref: 'x' })
  expect(q.body.session).toBe('sess-1')
  expect(q.body.caller).toEqual({ agent_id: 'ag-1' })
  expect(q.body.mode).toBeUndefined()
})

test('deadlineS is capped at 25 and kept below it (24.2 R7)', async () => {
  const e = engine([() => ok({}), () => ok({})])
  await callVerb(e.$, STORE, 'rmx_context', {}, { ...SESSION, deadlineS: 100 })
  await callVerb(e.$, STORE, 'rmx_context', {}, { ...SESSION, deadlineS: 10 })
  expect(e.reqs[0].body.deadline_s).toBe(25)
  expect(e.reqs[1].body.deadline_s).toBe(10)
})

test('a write submit sends a generated key, polls rmx_job until done and returns the result', async () => {
  const e = engine([
    () => accepted('job-1'),
    () => poll('running'),
    () => poll('done', { result: { saved: true } }),
  ])
  const r = await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION)
  expect(r).toEqual({ saved: true })
  const [submit, p1, p2] = e.reqs
  expect(submit.body.mode).toBe('submit')
  expect(typeof submit.body.idempotency_key).toBe('string')
  expect(submit.body.idempotency_key.length).toBeGreaterThan(0)
  expect(submit.body.idempotency_key.length).toBeLessThan(129)
  for (const p of [p1, p2]) {
    expect(verbOf(p)).toBe('rmx_job')
    expect(p.body.args).toEqual({ job_id: 'job-1', wait_s: 20 })
  }
  expect(e.reqs.length).toBe(3)
})

test('a caller key is sent as given and two calls without one get different keys', async () => {
  const e = engine([
    () => accepted('j'), () => poll('done', { result: {} }),
    () => accepted('j'), () => poll('done', { result: {} }),
    () => accepted('j'), () => poll('done', { result: {} }),
  ])
  await callVerb(e.$, STORE, 'rmx_save_state', {}, { ...SESSION, idempotencyKey: 'k-fixed' })
  await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION)
  await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION)
  expect(e.reqs[0].body.idempotency_key).toBe('k-fixed')
  expect(e.reqs[2].body.idempotency_key).not.toBe(e.reqs[4].body.idempotency_key)
})

test('an error answered while polling a job is thrown by its type', async () => {
  const e = engine([() => accepted('j'), () => poll('error', { error: { type: 'VerbError', message: 'it broke' } })])
  let caught: any
  try { await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION) } catch (x) { caught = x }
  expect(caught instanceof (VerbError as any)).toBe(true)
  expect(caught.message).toContain('it broke')
})

test('a 410 UnknownJob on a write re-submits ONCE with the SAME key', async () => {
  const e = engine([
    () => accepted('job-1'),
    () => fail(410, 'UnknownJob'),
    () => accepted('job-2'),
    () => poll('done', { result: { saved: 2 } }),
  ])
  const r = await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION)
  expect(r).toEqual({ saved: 2 })
  const submits = e.reqs.filter(q => verbOf(q) === 'rmx_save_state')
  expect(submits.length).toBe(2)
  expect(submits[1].body.idempotency_key).toBe(submits[0].body.idempotency_key)
  expect(e.reqs[3].body.args.job_id).toBe('job-2')
})

test('a second UnknownJob is thrown: exactly one re-submit', async () => {
  const e = engine([
    () => accepted('job-1'), () => fail(410, 'UnknownJob'),
    () => accepted('job-2'), () => fail(410, 'UnknownJob'),
  ])
  let caught: any
  try { await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION) } catch (x) { caught = x }
  expect(caught instanceof (UnknownJob as any)).toBe(true)
  expect(e.reqs.filter(q => verbOf(q) === 'rmx_save_state').length).toBe(2)
})

test('a lost READ job is reported, never re-submitted', async () => {
  const e = engine([() => accepted('job-1'), () => fail(410, 'UnknownJob')])
  let caught: any
  try { await callVerb(e.$, STORE, 'rmx_graph', { action: 'recall', query: 'q' }, SESSION) } catch (x) { caught = x }
  expect(caught instanceof (UnknownJob as any)).toBe(true)
  expect(e.reqs.length).toBe(2)
  expect(e.reqs[0].body.mode).toBe('submit')
})

test('a 425 InFlight waits Retry-After and retries the same key', async () => {
  const e = engine([
    () => fail(425, 'InFlight', 'the key is running', { 'Retry-After': '2' }),
    () => accepted('job-1'),
    () => poll('done', { result: { saved: true } }),
  ])
  const r = await callVerb(e.$, STORE, 'rmx_save_state', {}, { ...SESSION, idempotencyKey: 'k-1' })
  expect(r).toEqual({ saved: true })
  expect(e.slept).toEqual([2000])
  expect(e.reqs[1].body.idempotency_key).toBe('k-1')
})

const BY_TYPE: Array<[number, string, Function]> = [
  [400, 'VerbArgsError', VerbArgsError],
  [400, 'SessionRequired', SessionRequired],
  [400, 'SessionUnresolved', SessionUnresolved],
  [409, 'SchemaMismatch', SchemaMismatch],
  [410, 'UnknownJob', UnknownJob],
  [422, 'HubJobUnsupported', HubJobUnsupported],
  [422, 'VerbError', VerbError],
  [424, 'VerbAbsentError', VerbAbsentError],
  [503, 'VerbBusyError', VerbBusyError],
  [503, 'NotConfirmed', NotConfirmed],
  [500, 'InternalError', HostError],
  [504, 'DeadlineExceeded', HostError],
  [418, 'NoSuchType', HostError],
]
for (const [status, type, cls] of BY_TYPE) {
  test(`an error body of type ${type} (HTTP ${status}) is the class ${cls.name}`, async () => {
    const e = engine([() => fail(status, type, `words of ${type}`)])
    let caught: any
    try { await callVerb(e.$, STORE, 'rmx_context', { ref: 'x' }, SESSION) } catch (x) { caught = x }
    expect(caught.constructor.name).toBe(cls.name)
    expect(caught.message).toContain(`words of ${type}`)
    if (cls === HostError) expect(caught.message).toContain(type)
  })
}

test('the class follows error.type, never the status', async () => {
  // a 503 typed VerbBusyError and a 503 typed NotConfirmed are two classes; a 200-class status
  // cannot turn a typed error body into a result
  const e = engine([() => fail(503, 'NotConfirmed'), () => fail(503, 'VerbBusyError'), () => fail(400, 'NotConfirmed')])
  const names: string[] = []
  for (let i = 0; i < 3; i++) {
    try { await callVerb(e.$, STORE, 'rmx_context', {}, SESSION) } catch (x: any) { names.push(x.constructor.name) }
  }
  expect(names).toEqual(['NotConfirmed', 'VerbBusyError', 'NotConfirmed'])
})

test('an engine rejection is classified by the twin: ENOENT absent, a write abort busy and not confirmed', async () => {
  const enoent = Object.assign(new Error('rmx: $.http.fetch(http://rmx/v1/verbs/rmx_context) over /tmp/rmx-c/store.sock failed: ENOENT: ENOENT: Was there a typo in the url or port?'), { name: 'HooksError' })
  const abort = Object.assign(new Error('rmx: $.http.fetch(http://rmx/v1/verbs/rmx_save_state) over /tmp/rmx-c/store.sock aborted: no complete answer within 30000ms'), { name: 'HooksError' })
  const e = engine([() => enoent, () => abort])
  let a: any, b: any
  try { await callVerb(e.$, STORE, 'rmx_context', {}, SESSION) } catch (x) { a = x }
  try { await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION) } catch (x) { b = x }
  expect(a instanceof (TransportAbsent as any)).toBe(true)
  expect(b instanceof (TransportBusy as any)).toBe(true)
  expect(b.message).toContain('not confirmed')
  expect(e.slept).toEqual([])               // no client-side race or retry timer (d7)
})

test('the hub is called synchronously for a clamped action: no submit, though the store would submit', async () => {
  // L438 (2): rmx_memory add (declared 120 s) is served on the hub clamped to 25 s; the hub has no
  // job lane, so a `mode: "submit"` there would be 422 HubJobUnsupported
  expect(ROUTES.rmx_memory.hubClamped).toContain('add')
  const e = engine([() => ok({ id: 1 }), () => accepted('job-1'), () => poll('done', { result: { id: 2 } })])
  const onHub = await callVerb(e.$, HUB, 'rmx_memory', { action: 'add', scope: 'global', name: 'n', content: 'c' }, SESSION)
  const onStore = await callVerb(e.$, STORE, 'rmx_memory', { action: 'add', scope: 'project', name: 'n', content: 'c' }, SESSION)
  expect(onHub).toEqual({ id: 1 })
  expect(e.reqs[0].body.mode).toBeUndefined()
  expect(e.reqs[0].body.deadline_s).toBe(25)
  expect(e.reqs[0].init.socketPath).toBe(HUB.socketPath)
  expect(onStore).toEqual({ id: 2 })
  expect(e.reqs[1].body.mode).toBe('submit')
})

// ---- L443 (B2, a4, a7, a12): the deadline of a submit, the 425 bound, meta, the compile flag ----

test('a submit carries the JOB deadline: the declared bound, never the 25 s sync cap', async () => {
  // B2: `deadline_s` of a submit is the job's deadline (24.2 R13: the host keeps min(it, 600));
  // rmx_graph recall declares a bound over 25 s, which is what 24.5's job lane must be given
  const bound = ROUTES.rmx_graph.timeouts.recall
  expect(bound).toBeGreaterThan(25)
  const e = engine([() => accepted('j1'), () => poll('done', { result: {} }),
                    () => accepted('j2'), () => poll('done', { result: {} })])
  await callVerb(e.$, STORE, 'rmx_graph', { action: 'recall', query: 'q' }, SESSION)
  await callVerb(e.$, STORE, 'rmx_graph', { action: 'recall', query: 'q', timeout: 90 }, SESSION)
  expect(e.reqs[0].body.mode).toBe('submit')
  expect(e.reqs[0].body.deadline_s).toBe(bound)
  expect(e.reqs[2].body.deadline_s).toBe(90)            // the call's own `timeout` wins
})

test('a submit with an unbounded declaration omits deadline_s (the host keeps its 600 s)', async () => {
  const e = engine([() => accepted('j'), () => poll('done', { result: {} })])
  await callVerb(e.$, STORE, 'rmx_save_state', {}, SESSION)
  expect(e.reqs[0].body.mode).toBe('submit')
  expect('deadline_s' in e.reqs[0].body).toBe(false)
})

test('a sync request and every rmx_job poll carry deadline_s of at most 25', async () => {
  const e = engine([() => ok({}), () => accepted('j'), () => poll('running'), () => poll('done', { result: {} })])
  await callVerb(e.$, STORE, 'rmx_context', { ref: 'x' }, { ...SESSION, deadlineS: 300 })
  await callVerb(e.$, STORE, 'rmx_save_state', {}, { ...SESSION, deadlineS: 300 })
  const sync = e.reqs[0]
  const polls = e.reqs.filter(q => verbOf(q) === 'rmx_job')
  expect(polls.length).toBe(2)
  expect(sync.body.deadline_s).toBe(25)
  for (const p of polls) {
    expect(p.body.deadline_s).toBeLessThan(26)
    expect(p.body.deadline_s).toBeGreaterThan(0)
  }
})

test('a second 425 throws InFlight, after one wait', async () => {
  const e = engine([
    () => fail(425, 'InFlight', 'still running', { 'Retry-After': '2' }),
    () => fail(425, 'InFlight', 'still running', { 'Retry-After': '2' }),
  ])
  let caught: any
  try { await callVerb(e.$, STORE, 'rmx_save_state', {}, { ...SESSION, idempotencyKey: 'k-2' }) } catch (x) { caught = x }
  expect(caught instanceof (InFlight as any)).toBe(true)
  expect(e.reqs.length).toBe(2)
  expect(e.slept).toEqual([2000])
})

test('a Retry-After over 5 s is waited at most 5 s (a12)', async () => {
  const e = engine([() => fail(425, 'InFlight', 'busy', { 'Retry-After': '30' }), () => accepted('j'), () => poll('done', { result: {} })])
  await callVerb(e.$, STORE, 'rmx_save_state', {}, { ...SESSION, idempotencyKey: 'k-3' })
  expect(e.slept).toEqual([5000])
})

test("a body's warnings and replayed reach opts.onMeta, and the result is unchanged", async () => {
  // a7: a key that fails to record is a `warnings` entry (ADR 0008 #key-loud); dropping it is a
  // silent failure on a memory path
  const metas: any[] = []
  const e = engine([() => reply(200, { ok: true, result: { saved: 1 }, replayed: true, warnings: ['key not recorded'] })])
  const r = await callVerb(e.$, STORE, 'rmx_context', { ref: 'x' }, { ...SESSION, onMeta: (m: any) => metas.push(m) })
  expect(r).toEqual({ saved: 1 })
  expect(metas).toEqual([{ replayed: true, warnings: ['key not recorded'] }])
})

test('rmx_memory brief submits only with compile: true (the flag names a declared timeout, a4)', async () => {
  expect(ROUTES.rmx_memory.timeouts.compile).toBeGreaterThan(25)
  const e = engine([() => ok({ brief: 'x' }), () => accepted('j'), () => poll('done', { result: { brief: 'y' } })])
  const plain = await callVerb(e.$, STORE, 'rmx_memory', { action: 'brief', name: 'n' }, SESSION)
  const compiled = await callVerb(e.$, STORE, 'rmx_memory', { action: 'brief', name: 'n', compile: true }, SESSION)
  expect(plain).toEqual({ brief: 'x' })
  expect(e.reqs[0].body.mode).toBeUndefined()
  expect(compiled).toEqual({ brief: 'y' })
  expect(e.reqs[1].body.mode).toBe('submit')
  expect(e.reqs[1].body.deadline_s).toBe(ROUTES.rmx_memory.timeouts.compile)
})

// ---- task 24.7 d8 (red-247): every request names the mod build and the copy that sent it -------
// Pinned (the spec names the headers only): the copy's id reaches `callVerb` as
// `opts.provenance` (q5: the route's call options); a call without one sends `unknown`.
test('every request carries X-Rmx-Mod-Version (MOD_VERSION) and X-Rmx-Mod-Provenance: sync, submit and poll', async () => {
  const e = engine([
    () => ok({}),                                         // a sync read
    () => accepted('job-1'), () => poll('running'), () => poll('done', { result: {} }),  // submit, 2 polls
    () => fail(425, 'InFlight', 'busy', { 'retry-after': '1' }), () => ok({}),          // a 425 retry
    () => ok({}),                                         // a call with no provenance
  ])
  const opts: any = { ...SESSION, provenance: 'rmx@tangentland' }
  await callVerb(e.$, STORE, 'rmx_context', { ref: 'x' }, opts)
  await callVerb(e.$, STORE, 'rmx_save_state', {}, opts)
  await callVerb(e.$, HUB, 'rmx_context', { ref: 'y' }, opts)
  await callVerb(e.$, STORE, 'rmx_context', { ref: 'z' }, SESSION)
  expect(e.reqs.length).toBe(7)
  for (const q of e.reqs) {
    const v = header(q, 'X-Rmx-Mod-Version')
    expect(v, `expected header X-Rmx-Mod-Version on ${verbOf(q)}, received ${v}`).toBe(MOD_VERSION)
  }
  for (const q of e.reqs.slice(0, 6)) {
    const p = header(q, 'X-Rmx-Mod-Provenance')
    expect(p, `expected header X-Rmx-Mod-Provenance on ${verbOf(q)}, received ${p}`).toBe('rmx@tangentland')
  }
  const last = header(e.reqs[6], 'X-Rmx-Mod-Provenance')
  expect(last, `expected X-Rmx-Mod-Provenance 'unknown' with no provenance, received ${last}`).toBe('unknown')
  // the schema header stays (24.4 R1)
  for (const q of e.reqs) expect(header(q, 'X-Rmx-Schema')).toBe(ROUTES[verbOf(q)].hash)
})
