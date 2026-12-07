// Task 24.5 RED (red-245): the handshake in `session.start` (R2, d2, d3, R11, AC-1, AC-2, AC-8)
// through the module the kit loads, every op answered beneath it (tests/support.ts). The agent
// map (AC-7) and the held sidecar table (R2 (i)) read module memory: agents.test.ts and
// sidecar.test.ts.
import { describe, expect, test } from 'claude-code/testing'
import { TOOLS, VERB_HASHES } from '../src/generated/verbs.ts'
import { DISCOVERY_CASES } from '../src/generated/discovery_cases.ts'
import {
  ENGINE, HOME, HUB_SOCK, PROJECT, STORE, STORE_SOCK, TOOL_NAMES, count, discoverNone, discoverUp,
  fetches, identity, lastStatus, logs, opsOf, registered, rejection, start, statuses, text, toasts,
  world,
} from './support.ts'
// task 24.7 (red-247): the provenance test reads the mod's own module memory (the copy's id), so
// it runs the module through the harness (red-245's notes, issue 2)
import { register } from '../src/index.ts'
import { MOD_VERSION } from '../src/version.ts'
import { harness } from './support.ts'

describe('handshake', () => {
  test('a verb whose identity hash differs is not registered, every other one is, with one toast and `schema: 1 skipped`', async ($, on) => {
    const w = world(on)
    w.discover = () => discoverUp({ verb_hashes: { ...VERB_HASHES, rmx_graph: '0'.repeat(64) } })
    await start($, w)
    const names = registered(w)
    expect(names.length, `expected ${TOOL_NAMES.length - 1} tool.register ops, received ${names.length}`).toBe(TOOL_NAMES.length - 1)
    expect(names).not.toContain('graph')
    expect(new Set(names)).toEqual(new Set(TOOL_NAMES.filter(n => n !== 'graph')))
    // each is registered as generated: its description, schema and deferral (24.4 d4, R2 (e))
    const reg = opsOf(w, 'tool.register').find((o: any) => o.e.name === 'context')
    const spec: any = TOOLS.find((t: any) => t.name === 'context')
    expect(reg.e.inputSchema).toEqual(spec.inputSchema)
    expect(reg.e.isDeferred).toBe(spec.isDeferred)
    const told = toasts(w)
    expect(told.length, `expected 1 ui.toast op, received ${told.length}: ${JSON.stringify(told)}`).toBe(1)
    expect(told[0]).toContain('graph')
    expect(lastStatus(w) ?? '').toContain('schema: 1 skipped')
  })

  test('equal hashes under another version register every tool and show `vX≠vY`', async ($, on) => {
    const w = world(on)
    w.discover = () => discoverUp({ version: '0.0.1-other' })
    await start($, w)
    const n = registered(w).length
    expect(n, `expected ${TOOL_NAMES.length} tool.register ops, received ${n}`).toBe(TOOL_NAMES.length)
    expect(new Set(registered(w))).toEqual(new Set(TOOL_NAMES))
    const s = lastStatus(w) ?? ''
    expect(s).toContain('≠')
    expect(s).toContain('0.0.1-other')
    expect(s).not.toContain('skipped')
  })

  test("every `tool.register` resolves before `session.start`'s `next(e)`", async ($, on) => {
    const w = world(on)
    await start($, w)
    expect(w.startedAt.length, 'the mod never called next(e) in session.start').toBe(1)
    expect(w.startedAt[0], 'no tool.register op before next(e)').toBe(TOOL_NAMES.length)
  })

  test('hub down, the walk finds `a/.refmatrix` from `a/b/c`, never the global root', async ($, on) => {
    const w = world(on)
    // the global root is an ancestor of the session root here: HOME=/w, so /w/.refmatrix is
    // `$HOME/.refmatrix` (RMX_HOME unset) and must be passed over
    w.env.HOME = '/w'
    w.hubUp = false
    for (const d of ['/w/.refmatrix', '/w/a', '/w/a/.refmatrix', '/w/a/b', '/w/a/b/c']) w.dirs.add(d)
    w.files['/w/.refmatrix/identity.json'] = JSON.stringify(identity({}, '/w/.refmatrix'))
    w.files['/w/a/.refmatrix/identity.json'] = JSON.stringify(identity({}, '/w/a/.refmatrix'))
    w.root = '/w/a/b/c'
    await start($, w)
    const reads = opsOf(w, 'fs.read').map((o: any) => o.e.path)
    const touched = [...opsOf(w, 'fs.read'), ...opsOf(w, 'fs.stat'), ...opsOf(w, 'fs.exists'), ...opsOf(w, 'fs.list')]
    expect(touched.length, 'expected store a/.refmatrix, received no fs.stat op').toBeGreaterThan(0)
    expect(reads).toContain('/w/a/.refmatrix/identity.json')
    expect(reads).not.toContain('/w/.refmatrix/identity.json')
    expect(registered(w).length).toBe(TOOL_NAMES.length)
    expect(fetches(w, 'rmx_discover').every((f: any) => f.socketPath === '/w/.refmatrix/hub-http.sock')).toBe(true)
  })

  test('hub down, a session whose only store above is the global root has no store', async ($, on) => {
    const w = world(on)
    w.env.HOME = '/w'
    w.hubUp = false
    for (const d of ['/w/.refmatrix', '/w/b', '/w/b/c']) w.dirs.add(d)
    w.files['/w/.refmatrix/identity.json'] = JSON.stringify(identity({}, '/w/.refmatrix'))
    w.root = '/w/b/c'
    await start($, w)
    expect(registered(w).length).toBe(0)
    expect(lastStatus(w), `expected status "rmx: no store here", received ${JSON.stringify(lastStatus(w))}`).toBe('rmx: no store here')
  })

  for (const row of DISCOVERY_CASES as any[]) {
    test(`each \`DISCOVERY_CASES\` row resolves as \`store_for_cwd\`: ${row.name}`, async ($, on) => {
      const w = world(on)
      const base = `/t/${row.name}`
      w.dirs.add('/t'); w.dirs.add(base)
      for (const d of row.dirs) {
        const parts = String(d).split('/')
        for (let i = 1; i <= parts.length; i++) w.dirs.add(`${base}/${parts.slice(0, i).join('/')}`)
      }
      for (const s of row.stores) {
        const root = `${base}/${s}/.refmatrix`
        w.dirs.add(`${base}/${s}`); w.dirs.add(root)
        w.files[`${root}/identity.json`] = JSON.stringify(identity({}, root))
      }
      w.root = `${base}/${row.cwd}`
      if (row.env_root) {
        // d2 (1): the session's REFMATRIX_ROOT IS the store; the hub is up but never asked
        w.env.REFMATRIX_ROOT = `${base}/${row.env_root}`
        w.discover = () => discoverUp({}, {}, `${base}/a/.refmatrix`)
      } else {
        w.hubUp = false
      }
      await start($, w)
      const reads = opsOf(w, 'fs.read').map((o: any) => o.e.path)
      if (row.expect === null) {
        expect(registered(w).length).toBe(0)
        expect(lastStatus(w), `${row.name}: expected status "rmx: no store here", received ${JSON.stringify(lastStatus(w))}`).toBe('rmx: no store here')
        return
      }
      const want = `${base}/${row.expect}`
      expect(reads, `${row.name}: expected ${row.expect}, received ${JSON.stringify(reads)}`).toContain(`${want}/identity.json`)
      for (const s of row.stores) {
        const other = `${base}/${s}/.refmatrix`
        if (other !== want) expect(reads).not.toContain(`${other}/identity.json`)
      }
      expect(registered(w).length).toBe(TOOL_NAMES.length)
      if (row.env_root) expect(fetches(w, 'rmx_discover').length, 'REFMATRIX_ROOT is set: the hub is not asked').toBe(0)
    })
  }

  test('no store for the root registers nothing and the status says `rmx: no store here`', async ($, on) => {
    const w = world(on)
    w.discover = () => discoverNone()
    await start($, w)
    expect(lastStatus(w), `expected status "rmx: no store here", received ${JSON.stringify(lastStatus(w))}`).toBe('rmx: no store here')
    expect(registered(w).length).toBe(0)
    expect(fetches(w, 'rmx_discover', HUB_SOCK).length).toBe(1)
    expect(fetches(w, 'rmx_discover', HUB_SOCK)[0].body.args.cwd).toBe(PROJECT)
  })

  test('`RMX_MOD_LIVE` is set before the first await, `RMX_MOD_EVENTS` empty', async ($, on) => {
    const w = world(on)
    await start($, w)
    const inStart = w.ops.filter((o: any) => o.phase === 'start')
    const firstOther = inStart.findIndex((o: any) => o.ev !== 'env.set')
    const before = (firstOther < 0 ? inStart : inStart.slice(0, firstOther)).map((o: any) => o.e)
    const live = before.find((e: any) => e.name === 'RMX_MOD_LIVE')
    expect(live, `expected env.set RMX_MOD_LIVE, received ${before.length ? JSON.stringify(before) : 'no env.set op'} before ${inStart[firstOther]?.ev}`).toBeDefined()
    expect(String(live.value)).toMatch(/^\d+$/)                  // 24.6 d8: <epoch s>
    const events = before.find((e: any) => e.name === 'RMX_MOD_EVENTS')
    expect(events, 'expected env.set RMX_MOD_EVENTS before any other op').toBeDefined()
    expect(events.value).toBe('')                                  // 24.5: no class moves yet
  })

  test('a register throw naming an MCP server `rmx` stops registration, sets the status, and the tick and the outbox still run; `mcp__rmx__*` calls pass to `next(e)`', async ($, on) => {
    const w = world(on)
    // batch 2 #p7's throw, its plugin name replaced (the kit prefixes `rmx: $.tool.register: `)
    w.registerDeny = 'the session already has an MCP server named "rmx" in its MCP config; registering would replace it'
    await start($, w)
    const s = statuses(w).find(t => t.includes('an MCP server named "rmx"'))
    expect(s, `expected status naming an MCP server "rmx", received ${JSON.stringify(lastStatus(w))}`).toBeDefined()
    expect(count(w, 'tool.register'), 'registration goes on after the throw').toBe(1)
    expect(logs(w).filter(l => l.includes('MCP server')).length, 'one transcript line').toBe(1)
    expect(opsOf(w, 'store.get').some((o: any) => o.e.key === 'outbox'), 'the outbox replay did not run').toBe(true)
    await w.clock.advance(15_000)
    expect(fetches(w, 'rmx_store_identity', STORE_SOCK).length, 'the health tick did not run').toBeGreaterThan(0)
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(text(r)).toBe(ENGINE)
  })
})

// ---- task 24.7 d8, q5 (red-247): which copy sent each request -----------------------------------
// q5: the provenance is this copy's plugin id: the engine's `$.plugin` gives `{name, root}` only
// (red-245's probe, the harness), so the mod reads it from `tool.describe`'s `provider.plugin` for
// a tool it registered (batch 4: `{"plugin": "rmx@inline", "tier": "user"}`); `unknown` until then.
// A tool of an MCP server named `rmx` has the same `mcp__rmx__` prefix and the provider `mcp:rmx`:
// it is not this copy. The describe hook returns the engine's answer unchanged.
const hdr = (o: any, name: string) =>
  Object.entries(o.e.init?.headers ?? {}).find(([k]) => k.toLowerCase() === name.toLowerCase())?.[1]

describe('provenance', () => {
  for (const id of ['rmx@inline', 'rmx@tangentland']) {
    test(`the provenance header is the copy's plugin id once known (${id}), \`unknown\` before (q5)`, async () => {
      const h = harness()
      await h.load(register)
      await h.start()
      const before = opsOf(h.w, 'http.fetch')
      expect(before.length, 'the handshake made no request').toBeGreaterThan(0)
      for (const o of before) {
        const p = hdr(o, 'X-Rmx-Mod-Provenance')
        expect(p, `expected X-Rmx-Mod-Provenance 'unknown' before tool.describe, received ${p}`).toBe('unknown')
        const v = hdr(o, 'X-Rmx-Mod-Version')
        expect(v, `expected X-Rmx-Mod-Version '${MOD_VERSION}', received ${v}`).toBe(MOD_VERSION)
      }
      const answer = { isDeferred: true }
      const foreign = await h.fire('tool.describe', { tool: 'mcp__rmx__only_mcp', isDeferred: true,
        provider: { plugin: 'mcp:rmx', tier: 'user' } }, () => answer)
      expect(foreign, 'tool.describe must return the engine answer unchanged').toEqual(answer)
      const own = await h.fire('tool.describe', { tool: 'mcp__rmx__context', isDeferred: true,
        provider: { plugin: id, tier: 'user' } }, () => answer)
      expect(own, 'tool.describe must return the engine answer unchanged').toEqual(answer)
      const n = opsOf(h.w, 'http.fetch').length
      await h.toolCall('mcp__rmx__context', { ref: 'route_request' })
      const after = opsOf(h.w, 'http.fetch').slice(n)
      const call = after.find((o: any) => String(o.e.url).endsWith('/v1/verbs/rmx_context'))
      expect(call, 'mcp__rmx__context made no rmx_context request').toBeDefined()
      for (const o of after) {
        const p = hdr(o, 'X-Rmx-Mod-Provenance')
        expect(p, `expected X-Rmx-Mod-Provenance '${id}', received ${p}`).toBe(id)
      }
    })
  }
})
