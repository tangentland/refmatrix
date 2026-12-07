// Task 24.5 RED (red-245), R13: the world the mod core's tests run in. Not a test file (the kit
// runs `*.test.ts` only); every 24.5 test file imports it.
//
// Two ways to drive the mod, one set of answers beneath it:
//  - `world(on)`: the kit loads the mod from `hooks/hooks.json` as the engine does and the test
//    answers the `$` ops BENEATH the plugin with `on('<noun>.<verb>', ...)` (an op is answered
//    `{ value }`, refused with `{ deny }`: the kit turns a deny into the HooksError the mod sees,
//    `rmx: $.<noun>.<verb>: <deny>`). The clock is the kit's `mock.clock`.
//  - `harness(w)`: for the tests that must read a 24.5 module's memory (the agent map, the held
//    sidecar table, `engineWrite`): a module the kit loads is NOT the instance a test imports
//    (red-245, probed on 2.1.333), so those tests import `register` from `../src/index.ts`
//    themselves, collect its hooks with a stand-in `on`, and run them with a stand-in `$` whose
//    every op goes to the SAME answers `world` registers. Its clock is a stand-in too.
//
// The host's bodies are the recordings in `fixtures/` (tests/test_verb_host_http.py,
// tests/test_hub_http.py); their placeholders (`<base>`, `<pid>`, `<verb_hashes>` ...) are
// filled here with this world's values. Registered in workflow/test_mock_registry.md.
import { mock } from 'claude-code/testing'
import { SCHEMA_HASH, TOOLS, VERB_HASHES } from '../src/generated/verbs.ts'
import { TRANSPORT_CASES } from '../src/generated/transport_cases.ts'
import { HUB_BODIES } from './fixtures/hub_bodies.ts'
import { STORE_BODIES } from './fixtures/store_bodies.ts'
import { MOD_VERSION } from '../src/version.ts'

export const HOME = '/u/me'
export const HUB_SOCK = `${HOME}/.refmatrix/hub-http.sock`   // R2 (b): $HOME/.refmatrix, RMX_HOME unset
export const PROJECT = '/w/proj'
export const STORE = `${PROJECT}/.refmatrix`
export const STORE_SOCK = `${STORE}/rmxd-http.sock`
export const RMX_BIN = '/opt/rmx/bin/rmx'
// The store answers with the version this mod is released with (modgen renders MOD_VERSION from
// pyproject.toml): a literal here broke the health status-line tests at every release bump
// (bug-587, 0.92.0's full suite, 2026-12-06).
export const STORE_VERSION = MOD_VERSION
export const TOOL_NAMES: string[] = TOOLS.map((t: any) => t.name)
export const ENGINE = 'ENGINE-ANSWERED'                       // beneath tool.call: not the mod's answer
export const DEFAULTS = { health_interval_s: 15, status_line: 'full', outbox_max_entries: 2000 }

export const clone = (x: any) => JSON.parse(JSON.stringify(x))

// ---- the recorded bodies, filled ---------------------------------------------------------

export function fill(x: any, root: string = STORE, extra: Record<string, any> = {}): any {
  const project = root.replace(/\/\.refmatrix$/, '')
  const vals: Record<string, any> = {
    '<pid>': 4242, '<version>': STORE_VERSION, '<hash>': SCHEMA_HASH,
    '<verb_hashes>': { ...VERB_HASHES }, '<count>': Object.keys(VERB_HASHES).length,
    '<bytes>': `${root}/rmxd-http.sock`.length, '<ts>': '2026-12-04T10:00:00.000Z',
    '<epoch>': 1796378400, '<age>': 0.5, '<num>': 1, '<job_id>': 'job-1',
    '<code_path>': '/opt/rmx/src/refmatrix', '<python>': '/opt/rmx/bin/python3',
    '<dev_tree>': false, '<dev_reason>': null, '<rmx_bin>': RMX_BIN,
    '<rmx_bin_source>': 'identity', ...extra,
  }
  const text = (s: string) => s
    .replaceAll('<base>/a/.refmatrix', root).replaceAll('<base>/a', project)
    .replaceAll('<store_root>', root).replaceAll('<project_root>', project)
    .replaceAll('<base>', '/w')
  const walk = (v: any): any => {
    if (typeof v === 'string') return Object.prototype.hasOwnProperty.call(vals, v) ? clone(vals[v]) : text(v)
    if (Array.isArray(v)) return v.map(walk)
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)]))
    return v
  }
  return walk(clone(x))
}

// the identity record (`identity.json` verbatim) of a store on the mod's build
export function identity(over: Record<string, any> = {}, root: string = STORE): any {
  const rec = fill((HUB_BODIES as any).discover_up.body.result.identity, root)
  return { ...rec, store_name: root.split('/').slice(-2)[0], rmx_bin: RMX_BIN, rmx_bin_error: null,
           ...over }
}

// `rmx_discover`'s answer for a store with its daemon up (the hub's recorded body, filled)
export function discoverUp(identOver: Record<string, any> = {}, over: Record<string, any> = {},
                           root: string = STORE): any {
  const res = fill((HUB_BODIES as any).discover_up.body.result, root)
  return { ...res, store_name: root.split('/').slice(-2)[0], rmx_bin: RMX_BIN,
           identity: identity(identOver, root), ...over }
}
export const discoverNone = () => fill((HUB_BODIES as any).discover_none.body.result)

export function storeBody(name: string): { status: number; body: any } {
  return fill((STORE_BODIES as any)[name])
}

// ---- engine answers ---------------------------------------------------------------------

export type Reply = { status: number; ok: boolean; headers: Record<string, string>; text: string }
export const reply = (status: number, body: any, headers: Record<string, string> = {}): Reply =>
  ({ status, ok: status >= 200 && status < 300, headers, text: typeof body === 'string' ? body : JSON.stringify(body) })
export const ok = (result: any, extra: Record<string, any> = {}) => reply(200, { ok: true, replayed: false, result, ...extra })
export const fail = (status: number, type: string, message: string, headers: Record<string, string> = {}) =>
  reply(status, { ok: false, error: { type, message } }, headers)

// a transport rejection from TRANSPORT_CASES (the probe's string; its socket path is the one
// the request went to), as the deny the kit turns into the HooksError the mod sees
export function rejection(caseName: string, socketPath: string, verb = 'rmx_context'): { deny: string } {
  const row: any = (TRANSPORT_CASES as any).find((r: any) => r.case === caseName)
  if (!row) throw new Error(`no TRANSPORT_CASES row ${caseName}`)
  const msg = String(row.ts.rejection.message)
    .replace(/\/tmp\/rmx-case\/[^\s]+/g, socketPath)
    .replace(/http:\/\/rmx\/v1\/verbs\/rmx_context/g, `http://rmx/v1/verbs/${verb}`)
  return { deny: msg.replace(/^rmx: /, '') }
}

// ---- the world ----------------------------------------------------------------------------

export type Op = { ev: string; e: any; seq: number; at: number; phase: string }
type Req = { url: string; init: any; verb: string; socketPath: string; body: any }
type FetchAnswer = Reply | { deny: string }
type Handler = (req: Req, w: World) => FetchAnswer | undefined | Promise<FetchAnswer | undefined>

export type World = ReturnType<typeof makeWorld>

function makeWorld() {
  const w = {
    sid: 's-1',
    root: PROJECT,
    env: { HOME } as Record<string, string | undefined>,
    dirs: new Set<string>(['/', '/w', PROJECT, STORE, '/u', HOME]),
    files: {} as Record<string, string>,
    ops: [] as Op[],
    seq: 0,
    phase: 'load',
    now: () => 0,
    hubUp: true,
    discover: (args: any): any => discoverUp(),
    // per-verb answer overrides, consulted before the defaults
    verbs: {} as Record<string, Handler>,
    // what `rmx verb run` answers (the spawn path, d5)
    spawn: (argv: string[], init: any): any => ({
      value: { exitCode: 0, stdout: JSON.stringify(storeBody('context_200').body), stderr: '',
               isStdoutTruncated: false, isStderrTruncated: false } }),
    store: new Map<string, any>(),
    storeVersions: new Map<string, number>(),
    storeLast: 0,
    state: new Map<string, { value: any; version: number }>(),
    queuesStale: 2,
    jobs: 0,
    sessionIdDeny: undefined as string | undefined,
    registerDeny: undefined as string | undefined,
    startedAt: [] as number[],
    // task-6d (red-6d): what `$.prompt.submit` / `$.session.send` answer (harness mode only)
    submitDeny: undefined as string | undefined,
    sendDeny: undefined as string | undefined,
  }
  w.files[`${STORE}/identity.json`] = JSON.stringify(identity())
  return w
}

// the default host: the hub serves rmx_discover / rmx_queues, a store serves everything else;
// a submit is accepted and its job answers done at the first poll
function defaultAnswer(req: Req, w: any): FetchAnswer {
  const { verb, socketPath, body } = req
  if (String(socketPath).endsWith('/hub-http.sock') && !w.hubUp) return rejection('missing', socketPath, verb)
  if (verb === 'rmx_discover') return ok(w.discover(body?.args ?? {}))
  if (verb === 'rmx_queues') {
    const q = clone((HUB_BODIES as any).queues_200.body.result)
    q.queues = q.queues.map((e: any) => fill(e))
    for (const e of q.queues) if (e.root === STORE) e.stale_files = w.queuesStale
    return ok(q)
  }
  if (verb === 'rmx_store_identity') {
    const live = { up: true, busy: false, pid: 4242, heartbeat_age_s: 0.5 }
    const rec = JSON.parse(w.files[`${STORE}/identity.json`] ?? JSON.stringify(identity()))
    return ok({ ...rec, live: { ...live, pid: rec.pid }, consistent: true })
  }
  if (verb === 'rmx_context') return reply(200, storeBody('context_200').body)
  if (body?.mode === 'submit') { w.jobs += 1; return reply(202, { ok: true, job_id: `job-${w.jobs}` }) }
  if (verb === 'rmx_job') return ok({ status: 'done', replayed: false, result: { done: body?.args?.job_id } })
  return ok({})
}

function parentOf(p: string): string { const i = p.lastIndexOf('/'); return i <= 0 ? '/' : p.slice(0, i) }

// the answers beneath the plugin, keyed by op; `e` is the op's argument as the kit passes it
function answers(w: any): Record<string, (e: any) => any> {
  const rec = (ev: string, e: any) => { w.seq += 1; w.ops.push({ ev, e: clone(e ?? {}), seq: w.seq, at: w.now(), phase: w.phase }) }
  const missing = (p: string) => ({ deny: `ENOENT: no such file or directory, ${p}` })
  const A: Record<string, (e: any) => any> = {
    'session.id': e => w.sessionIdDeny !== undefined ? { deny: w.sessionIdDeny } : { value: w.sid },
    'session.root': () => ({ value: w.root }),
    // 24.6 (red-246): `$.session.cwd()`, the cwd the mod passes to the observe and to the rules
    // envelope (q6: the session's, until re-probe row N2 shows a loop's own: it did not)
    'session.cwd': () => ({ value: w.root }),
    'env.get': e => ({ value: w.env[e.name] }),
    'env.set': e => { w.env[e.name] = e.value; return { value: {} } },
    'fs.stat': e => w.dirs.has(e.path) ? { value: { kind: 'dir', size: 64, mtimeMs: 1, isLink: false } }
      : (e.path in w.files ? { value: { kind: 'file', size: w.files[e.path].length, mtimeMs: 1, isLink: false } }
      : missing(e.path)),
    'fs.exists': e => ({ value: w.dirs.has(e.path) || e.path in w.files }),
    'fs.read': e => e.path in w.files ? { value: w.files[e.path] } : missing(e.path),
    'fs.list': e => w.dirs.has(e.path)
      ? { value: [...[...w.dirs].filter(d => d !== e.path && parentOf(d) === e.path).map(d => ({ name: d.slice(e.path.length + 1), kind: 'dir', size: 64, mtimeMs: 1, isLink: false })),
                  ...Object.keys(w.files).filter(f => parentOf(f) === e.path).map(f => ({ name: f.slice(e.path.length + 1), kind: 'file', size: 1, mtimeMs: 1, isLink: false }))] }
      : missing(e.path),
    // 24.6 (red-246): a per-verb override may return a Promise (a gate the test releases), so a
    // test can show the mod AWAITS an answer before it asks for the next
    'http.fetch': async e => {
      let body: any
      try { body = e.init?.body ? JSON.parse(e.init.body) : undefined } catch { body = undefined }
      const req = { url: e.url, init: e.init, body, verb: String(e.url).split('/v1/verbs/')[1] ?? '',
                    socketPath: e.init?.socketPath }
      const over = await w.verbs[req.verb]?.(req, w)
      const a = over ?? defaultAnswer(req, w)
      return 'deny' in a ? a : { value: a }
    },
    'process.run': e => w.spawn(e.argv, e.init ?? {}),
    'tool.register': e => w.registerDeny !== undefined ? { deny: w.registerDeny }
      : { value: { tool: `mcp__rmx__${e.name}` } },
    'ui.status': () => ({ value: undefined }),
    'ui.toast': () => ({ value: undefined }),
    'ui.log': () => ({ value: undefined }),
    // an unset key reads `undefined`, as the engine's `$.store.get` answers (2.1.337 types); a
    // `clone` of it would throw (lead's edit, green-245's dispute, 2026-12-05)
    'store.get': e => ({ value: w.store.has(e.key) ? clone(w.store.get(e.key)) : undefined, ...(e.isVersioned && { version: w.storeVersions.get(e.key) ?? 0 }) }),
    'store.set': e => {
      const cur = w.storeVersions.get(e.key) ?? 0
      const isSet = e.ifVersion === undefined || e.ifVersion === cur
      if (isSet) { w.store.set(e.key, clone(e.value)); w.storeLast += 1; w.storeVersions.set(e.key, w.storeLast) }
      return { value: e.ifVersion === undefined ? undefined : { isSet, version: w.storeVersions.get(e.key) ?? 0 } }
    },
    'store.delete': e => { w.store.delete(e.key); w.storeVersions.delete(e.key); return { value: e.ifVersion === undefined ? undefined : { isDeleted: true, version: 0 } } },
    'store.keys': () => ({ value: [...w.store.keys()] }),
    'state.get': e => {
      const h = w.state.get(`${e.plugin}.${e.key}`)
      return { value: h ? { value: clone(h.value), version: h.version } : { version: 0 } }
    },
    'state.set': e => {
      const k = `${e.plugin}.${e.key}`
      const v = w.state.get(k)?.version ?? 0
      if (e.ifVersion !== undefined && e.ifVersion !== v) return { value: { isSet: false, version: v } }
      w.state.set(k, { value: clone(e.value), version: v + 1 })
      return { value: { isSet: true, version: v + 1 } }
    },
  }
  const out: Record<string, (e: any) => any> = {}
  for (const [ev, f] of Object.entries(A)) out[ev] = (e: any) => { rec(ev, e); return f(e ?? {}) }
  return out
}

// task-6d (red-6d): the wake's two ops, answered in HARNESS mode only. In kit mode
// `prompt.submit` is also the event the mod hooks (the user's prompt), so an answer beneath it
// there would change every 24.6 prompt test; the wake tests run in harness mode. Each call is an
// op (`prompt.submit` / `session.send`) the tests read; a set `submitDeny` / `sendDeny` refuses it.
function wakeAnswers(w: any): Record<string, (e: any) => any> {
  const rec = (ev: string, e: any) => { w.seq += 1; w.ops.push({ ev, e: clone(e ?? {}), seq: w.seq, at: w.now(), phase: w.phase }) }
  return {
    'prompt.submit': e => { rec('prompt.submit', e); return w.submitDeny !== undefined ? { deny: w.submitDeny } : { value: { text: e?.text, origin: { kind: 'plugin' } } } },
    'session.send': e => { rec('session.send', e); return w.sendDeny !== undefined ? { deny: w.sendDeny } : { value: undefined } },
  }
}

// Kit mode. Call before the test's first `$` call (the kit refuses `on` after it).
export function world(on: any, opts: { clock?: boolean } = {}) {
  const w: any = makeWorld()
  const clock = mock.clock(on)
  w.clock = clock
  w.now = () => clock.now()
  const A = answers(w)
  for (const ev of Object.keys(A)) on(ev, (_$: any, e: any) => A[ev](e))
  on('session.start', (_$: any, e: any) => { w.startedAt.push(count(w, 'tool.register')); return { cwd: e.cwd } })
  on('session.end', (_$: any, e: any) => ({ sessionId: w.sid }))
  on('tool.call', (_$: any, e: any) => { w.seq += 1; w.ops.push({ ev: 'beneath.tool.call', e: clone(e), seq: w.seq, at: w.now(), phase: w.phase }); return { result: ENGINE } })
  on('agent.spawn', (_$: any, e: any) => ({ model: 'm', agentId: 'a1' }))
  return w as World & { clock: any; [k: string]: any }
}

export async function start($: any, w: any, cwd: string = w.root) {
  w.phase = 'start'
  const r = await $.session.start({ cwd, surface: 'terminal', isInteractive: true })
  w.phase = 'after-start'
  return r
}

// ---- reading what the mod did -------------------------------------------------------------

export const count = (w: any, ev: string) => w.ops.filter((o: Op) => o.ev === ev).length
export const opsOf = (w: any, ev: string, phase?: string) =>
  w.ops.filter((o: Op) => o.ev === ev && (phase === undefined || o.phase === phase))
export const registered = (w: any): string[] => opsOf(w, 'tool.register').map((o: Op) => o.e.name)
export const statuses = (w: any): string[] => opsOf(w, 'ui.status').map((o: Op) => String(o.e.text ?? ''))
export const lastStatus = (w: any): string | undefined => statuses(w).at(-1)
export const toasts = (w: any): string[] => opsOf(w, 'ui.toast').map((o: Op) => String(o.e.text ?? ''))
export const logs = (w: any): string[] => opsOf(w, 'ui.log').map((o: Op) => String(o.e.text ?? ''))
export function fetches(w: any, verb?: string, socketPath?: string): any[] {
  return opsOf(w, 'http.fetch').map((o: Op) => {
    let body: any
    try { body = o.e.init?.body ? JSON.parse(o.e.init.body) : undefined } catch { body = undefined }
    return { verb: String(o.e.url).split('/v1/verbs/')[1] ?? '', socketPath: o.e.init?.socketPath, body, at: o.at, seq: o.seq, phase: o.phase }
  }).filter((r: any) => (verb === undefined || r.verb === verb) && (socketPath === undefined || r.socketPath === socketPath))
}
export const spawns = (w: any) => opsOf(w, 'process.run').map((o: Op) => o.e)
export const stateSets = (w: any, key: string) => opsOf(w, 'state.set').filter((o: Op) => o.e.plugin === 'rmx' && o.e.key === key)

// a mod tool result's text (d4: a string; content blocks are joined)
export function text(r: any): string {
  const v = r?.result
  if (typeof v === 'string') return v
  if (Array.isArray(v)) return v.map((b: any) => (typeof b === 'string' ? b : b?.text ?? '')).join('')
  return v === undefined ? '' : JSON.stringify(v)
}

// ---- harness mode -------------------------------------------------------------------------

export type Hook = { event: string; matcher: any; hook: Function; caught?: Function }

// A stand-in `$` over the same answers, with the kit's argument shapes (probed on 2.1.333) and
// a stand-in clock: `every` / `after` run on `advance`, `sleep` resolves at once (recorded).
export function harness(opts: { options?: Record<string, any> } = {}) {
  const w: any = makeWorld()
  let now = 1_800_000_000_000
  const timers: { id: number; due: number; ms: number; fn: Function; every: boolean }[] = []
  let tid = 0
  w.now = () => now
  w.slept = [] as number[]
  const A = { ...answers(w), ...wakeAnswers(w) }
  const call = async (ev: string, e: any) => {
    const f = A[ev]
    if (!f) throw Object.assign(new Error(`no implementation for ${ev}`), { name: 'HooksError' })
    const a = await f(e)
    if (a && typeof a === 'object' && 'deny' in a) throw Object.assign(new Error(`rmx: $.${ev}: ${a.deny}`), { name: 'HooksError' })
    // a versioned read answers `{ value, version }` (claude-code.d.ts, `$.store.get`); the world's
    // answer carries `version` beside `value`, so returning `a.value` alone dropped it (green-0920o)
    if (ev === 'store.get' && e?.isVersioned) return { value: a?.value, version: a?.version }
    return a?.value
  }
  const clockOps = {
    now: async () => now,
    sleep: async (ms: number) => { w.slept.push(ms) },
    every: (ms: number, fn: Function) => { const id = ++tid; timers.push({ id, due: now + ms, ms, fn, every: true }); return () => { const i = timers.findIndex(t => t.id === id); if (i >= 0) timers.splice(i, 1) } },
    after: (ms: number, fn: Function) => { const id = ++tid; timers.push({ id, due: now + ms, ms, fn, every: false }); return () => { const i = timers.findIndex(t => t.id === id); if (i >= 0) timers.splice(i, 1) } },
  }
  const shape: Record<string, (...a: any[]) => any> = {
    'http.fetch': (url, init) => ({ url, init: init ?? {} }),
    'process.run': (argv, init) => ({ argv, init: init ?? {} }),
    'fs.stat': (path, o) => ({ path, resolve: o?.resolve ?? false }),
    'fs.read': (path, o) => ({ path, as: o?.as ?? 'text' }),
    'fs.exists': path => ({ path }),
    'fs.list': (path = '.') => ({ path }),
    'env.get': name => ({ name }),
    'env.set': (name, value) => ({ name, value }),
    'store.get': (key, o) => ({ key, ...(o ?? {}) }),
    'store.set': (key, value, o) => ({ key, value, ...(o ?? {}) }),
    'store.delete': (key, o) => ({ key, ...(o ?? {}) }),
    'store.keys': () => ({}),
    'state.get': (ref, o) => ({ ...ref, ...(o ?? {}) }),
    'state.set': (ref, value, o) => ({ ...ref, value, ...(o ?? {}) }),
    'ui.status': t => ({ text: t }),
    'ui.toast': t => (typeof t === 'object' && t ? t : { text: t }),
    'ui.log': (t, o) => ({ text: t, to: o?.to ?? 'transcript' }),
    'tool.register': def => def,
    'session.id': () => ({}),
    'session.root': () => ({}),
    'session.cwd': () => ({}),
  }
  const $: any = new Proxy({}, {
    get: (_t, noun: string) => {
      if (noun === 'plugin') return { name: 'rmx', root: '/opt/rmx/mod' }
      if (noun === 'clock') return clockOps
      return new Proxy({}, {
        get: (_u, verb: string) => (...args: any[]) => {
          const ev = `${noun}.${verb}`
          const mk = shape[ev]
          return call(ev, mk ? mk(...args) : (args[0] ?? {}))
        },
      })
    },
  })
  const hooks: Hook[] = []
  const on = (event: string, a: any, b?: any) => {
    const h: Hook = typeof a === 'function' ? { event, matcher: undefined, hook: a } : { event, matcher: a, hook: b }
    hooks.push(h)
    return { catch: (fn: Function) => { h.caught = fn } }
  }
  const matches = (h: Hook, e: any) => !h.matcher || Object.entries(h.matcher).every(([k, v]) => e?.[k] === v)
  // run the event through the mod's hooks for it, the first registered outermost; `beneath`
  // answers when the chain reaches the engine
  async function fire(event: string, e: any, beneath: (e: any) => any = () => ({})): Promise<any> {
    const chain = hooks.filter(h => h.event === event && matches(h, e))
    const run = async (i: number, ev: any): Promise<any> => {
      if (i >= chain.length) return beneath(ev)
      const h = chain[i]
      let called = false
      const next: any = (x: any) => { called = true; return run(i + 1, x) }
      Object.defineProperty(next, 'called', { get: () => called })
      try {
        return await h.hook($, ev, next)
      } catch (err) {
        if (h.caught) return h.caught($, ev, next, err)
        w.ops.push({ ev: 'hook.threw', e: { event, error: String((err as any)?.message ?? err) }, seq: ++w.seq, at: now, phase: w.phase })
        return run(i + 1, ev)              // the kit skips a hook that threw
      }
    }
    return run(0, e)
  }
  async function advance(ms: number) {
    const end = now + ms
    for (;;) {
      const due = timers.filter(t => t.due <= end).sort((a, b) => a.due - b.due)[0]
      if (!due) break
      now = due.due
      if (due.every) due.due = now + due.ms
      else timers.splice(timers.indexOf(due), 1)
      await due.fn()
    }
    now = end
  }
  const jump = (ms: number) => { now += ms; for (const t of timers) t.due = Math.max(t.due, now) }
  return {
    w, $, on, hooks, fire, advance, jump, timers,
    options: { ...DEFAULTS, ...(opts.options ?? {}) },
    async load(register: any) { w.phase = 'load'; await register(on, { ...DEFAULTS, ...(opts.options ?? {}) }) },
    async start() {
      w.phase = 'start'
      const r = await fire('session.start', { cwd: w.root, surface: 'terminal', isInteractive: true },
                           (e: any) => { w.startedAt.push(count(w, 'tool.register')); return { cwd: e.cwd } })
      w.phase = 'after-start'
      return r
    },
    async end(reason: string) { return fire('session.end', { reason }, () => ({ sessionId: w.sid })) },
    async toolCall(tool: string, args: Record<string, any> = {}, agentId?: string) {
      // 24.6 (red-246): the engine's own answer is an op too (`beneath`), so a test can order
      // the mod's requests before and after it
      return fire('tool.call', { tool, ...args, ...(agentId ? { agentId } : {}), tool_use_id: `toolu_${++w.seq}` },
                  () => { w.ops.push({ ev: 'beneath', e: {}, seq: ++w.seq, at: now, phase: w.phase }); return { result: ENGINE } })
    },
  }
}

// ---- 24.6 (red-246): the context and observation tests' helpers ------------------------------

export const HOOKS_FILE = `${PROJECT}/.claude/rmx-hooks.json`
export const SIDECAR_FILE = `${PROJECT}/.claude/rmx-instructions.prefilter`

// A harness with the mod loaded and started. `guard` is the project's recorded `mod_guard` (24.6
// d9, R7: the list of classes the mod works, in `.claude/rmx-hooks.json` `flags`); none recorded
// is no class (q7: exactly one transport carries a class). `sidecar` is the project's prefilter
// sidecar text. `register` is the test file's own import (a module the kit loads is not the
// instance a test imports: red-245's notes, issue 2).
export async function modReady(register: any, opts: {
  guard?: string[]; sidecar?: string; options?: Record<string, any>; flags?: Record<string, any>
} = {}) {
  const h = harness({ options: opts.options })
  if (opts.guard !== undefined || opts.flags !== undefined) {
    h.w.files[HOOKS_FILE] = JSON.stringify({ flags: { ...(opts.flags ?? {}),
      ...(opts.guard !== undefined ? { mod_guard: opts.guard } : {}) } })
  }
  if (opts.sidecar !== undefined) h.w.files[SIDECAR_FILE] = opts.sidecar
  await h.load(register)
  await h.start()
  return h
}

// What stands for the engine beneath the mod's hooks: answers `answer` and records one `beneath`
// op (seq-ordered with the mod's requests) and the event it was handed.
export function beneathOf(h: any, answer: any) {
  const seen: any[] = []
  const fn = (e: any) => {
    seen.push(e)
    h.w.ops.push({ ev: 'beneath', e: clone(e), seq: ++h.w.seq, at: h.w.now(), phase: h.w.phase })
    return answer
  }
  return Object.assign(fn, { seen })
}

// the request bodies of one verb, in order
export const bodies = (w: any, verb: string): any[] => fetches(w, verb).map((f: any) => f.body)
// every verb request the mod made after `phase` started, in order, as `verb`
export const verbsAsked = (w: any, phase = 'after-start'): string[] =>
  fetches(w).filter((f: any) => f.phase === phase).map((f: any) => f.verb)
// the sequence number of a verb's n-th request / of the n-th `beneath` op
export const seqOf = (w: any, verb: string, n = 0): number | undefined => fetches(w, verb)[n]?.seq
export const beneathSeq = (w: any, n = 0): number | undefined => opsOf(w, 'beneath')[n]?.seq
// let every pending microtask run (the mod's awaits settle) without advancing a clock
export async function settle(n = 500): Promise<void> {
  for (let i = 0; i < n; i++) await Promise.resolve()
}
