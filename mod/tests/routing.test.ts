// Task 24.5 RED (red-245): routing a model tool call (R3, R4, d1, d4, d5, d16; AC-3, AC-4,
// AC-10, AC-14) through the module the kit loads: `$.tool.call` on `mcp__rmx__<t>`, the store's
// and the hub's answers and `rmx verb run`'s beneath it (tests/support.ts).
import { describe, expect, test } from 'claude-code/testing'
import { ROUTES } from '../src/generated/verbs.ts'
import {
  ENGINE, HUB_SOCK, PROJECT, RMX_BIN, STORE_SOCK, discoverUp, fail, fetches, identity, logs, ok,
  rejection, reply, spawns, start, storeBody, text, world,
} from './support.ts'

const OTHER = '/w/other/.refmatrix'

async function ready($: any, on: any) {
  const w = world(on)
  await start($, w)
  return w
}

describe('routing', () => {
  test('after a `/clear` a tool call sends the new session', async ($, on) => {
    const w = await ready($, on)
    await $.session.end({ reason: 'clear' })
    w.sid = 's-2'                                      // `$.session.id()` answers the new id
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    const sent = fetches(w, 'rmx_context', STORE_SOCK)
    expect(sent.length, `the call was not answered by the mod: no http.fetch op (answer ${JSON.stringify(r)})`).toBe(1)
    expect(sent[0].body.session).toBe('s-2')
  })

  test("a subagent's call carries `caller.agent_id`", async ($, on) => {
    const w = await ready($, on)
    await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x', agentId: 'ag-7' })
    const sent = fetches(w, 'rmx_context', STORE_SOCK)
    expect(sent.length, 'no http.fetch op').toBe(1)
    expect(sent[0].body.caller?.agent_id).toBe('ag-7')
    expect(sent[0].body.session).toBe('s-1')
  })

  test('the target per tier (context → store, bus_pub → hub, memory_recall global → hub, memory_recall both → store, canon find → hub per q1, canon link → store)', async ($, on) => {
    const w = await ready($, on)
    const cases: Array<[string, string, Record<string, any>, string]> = [
      ['context', 'rmx_context', { ref: 'x' }, STORE_SOCK],
      ['bus_pub', 'rmx_bus_pub', { channel: 'c', text: 't' }, HUB_SOCK],
      ['memory_recall', 'rmx_memory_recall', { query: 'q', scope: 'global' }, HUB_SOCK],
      ['memory_recall', 'rmx_memory_recall', { query: 'q', scope: 'both' }, STORE_SOCK],
      ['canon', 'rmx_canon', { action: 'find', concept: 'c' }, HUB_SOCK],
      ['canon', 'rmx_canon', { action: 'link', concept: 'c', canon_name: 'n' }, STORE_SOCK],
    ]
    for (const [tool, verb, args, sock] of cases) {
      const before = fetches(w, verb).length
      await $.tool.call({ tool: `mcp__rmx__${tool}`, ...args })
      const sent = fetches(w, verb).slice(before)
      const label = `${tool} ${JSON.stringify(args)}`
      expect(sent.length, `${label}: no http.fetch op`).toBeGreaterThan(0)
      expect(sent[0].socketPath, label).toBe(sock)
    }
    // q1: canon find is one synchronous hub call, not a store submit
    const find = fetches(w, 'rmx_canon', HUB_SOCK)[0]
    expect(find.body.mode).toBeUndefined()
    // a store submit is the job lane: canon link polls rmx_job on the store
    const link = fetches(w, 'rmx_canon', STORE_SOCK)[0]
    expect(link.body.mode).toBe('submit')
    expect(fetches(w, 'rmx_job', STORE_SOCK).length).toBeGreaterThan(0)
  })

  test('a `project` argument naming another store re-runs discovery and targets its socket', async ($, on) => {
    const w = await ready($, on)
    w.discover = (args: any) => args.project === 'other'
      ? discoverUp({}, {}, OTHER) : discoverUp()
    const before = fetches(w, 'rmx_discover').length
    await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x', project: 'other' })
    const asked = fetches(w, 'rmx_discover').slice(before)
    expect(asked.length, 'expected an rmx_discover request, received none').toBeGreaterThan(0)
    expect(asked[0].socketPath).toBe(HUB_SOCK)
    expect(asked[0].body.args.project).toBe('other')
    const sent = fetches(w, 'rmx_context')
    expect(sent.length).toBe(1)
    expect(sent[0].socketPath).toBe(`${OTHER}/rmxd-http.sock`)
  })

  test('missing and refused spawn once: `rmx_bin`, the argv, stdin with no `mode`', async ($, on) => {
    const w = await ready($, on)
    for (const c of ['missing', 'refused']) {
      w.verbs.rmx_context = (req: any) => rejection(c, req.socketPath)
      const before = spawns(w).length
      const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
      const runs = spawns(w).slice(before)
      expect(runs.length, `${c}: expected 1 process.run op, received ${runs.length}`).toBe(1)
      const { argv, init } = runs[0]
      expect(argv).toEqual([RMX_BIN, 'verb', 'run', 'rmx_context', '--session', 's-1', '--json'])
      expect(init.cwd).toBe(PROJECT)
      const stdin = JSON.parse(init.stdin)
      expect(stdin.args).toEqual({ ref: 'x' })
      expect('mode' in stdin, `${c}: the spawn's stdin carries a mode`).toBe(false)
      // the spawned CLI printed the host's body: the tool's string is its result (d4)
      expect(r.isError === true).toBe(false)
      expect(text(r)).toBe(JSON.stringify(storeBody('context_200').body.result))
    }
  })

  test('an abort, a reset and a non-JSON body are busy, too-long is undialable, all with zero spawns', async ($, on) => {
    const w = await ready($, on)
    const answers: Array<[string, (req: any) => any, string]> = [
      ['abort', (req: any) => rejection('engine_abort_read', req.socketPath), 'TransportBusy'],
      ['reset', (req: any) => rejection('unknown_errno', req.socketPath), 'TransportBusy'],
      ['non-JSON', () => reply(200, '<html>not the host</html>'), 'TransportBusy'],
      ['too-long', (req: any) => rejection('too_long', req.socketPath), 'TransportUndialable'],
    ]
    for (const [label, answer, type] of answers) {
      w.verbs.rmx_context = answer
      const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
      expect(r?.isError, `${label}: expected an error result, received ${r === undefined ? 'no answer from the mod' : JSON.stringify(r)}`).toBe(true)
      expect(text(r).startsWith(`${type}: `), `${label}: ${text(r)}`).toBe(true)
    }
    expect(spawns(w).length, 'busy or undialable licensed a spawn').toBe(0)
  })

  // Amendment A1 (the lead's test, 2026-12-05): on Claude Code 2.1.337 a socket path of 104 bytes
  // or more rejects ENOENT, not ENAMETOOLONG (eval/mod_probe/batch4, re-probe row 21), so the twin
  // alone would read it as absent and spawn. The mod checks the length before any fetch.
  test('a store socket path of 104 bytes or more is undialable before any fetch: zero fetches, zero spawns', async ($, on) => {
    const dir = `${PROJECT}/.refmatrix/`
    const long = `${dir}${'s'.repeat(104 - dir.length - '.sock'.length)}.sock`
    expect(new TextEncoder().encode(long).length).toBe(104)
    const w = world(on)
    w.discover = () => discoverUp({ http_socket: long, http_socket_bytes: 104 })
    w.files[`${dir}identity.json`] = JSON.stringify(identity({ http_socket: long, http_socket_bytes: 104 }))
    w.verbs.rmx_context = (req: any) => rejection('missing', req.socketPath)   // 2.1.337's answer
    await start($, w)
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(r?.isError, `expected an error result, received ${r === undefined ? 'no answer from the mod' : JSON.stringify(r)}`).toBe(true)
    expect(text(r).startsWith('TransportUndialable: '), text(r)).toBe(true)
    expect(text(r)).toContain('too long')
    expect(fetches(w, undefined, long).length, 'the mod dialed a socket path of 104 bytes').toBe(0)
    expect(spawns(w).length, 'an undialable store licensed a spawn').toBe(0)
  })

  test('`rmx_bin: null` answers an error naming `identity.json` and `rmx_bin_error`', async ($, on) => {
    const w = world(on)
    w.discover = () => discoverUp({ rmx_bin: null }, { rmx_bin: null, rmx_bin_error: 'FileNotFoundError: no plist for this store' })
    await start($, w)
    w.verbs.rmx_context = (req: any) => rejection('missing', req.socketPath)
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(r?.isError, `expected isError, received ${r === undefined ? 'no answer from the mod' : JSON.stringify(r)}`).toBe(true)
    expect(text(r)).toContain('identity.json')
    expect(text(r)).toContain('no plist for this store')
    expect(spawns(w).length).toBe(0)
  })

  test("a spawn is typed by its stdout body (`NotConfirmed`, exit 3); exit 9 with non-JSON stdout is `HostError` with stderr's first line", async ($, on) => {
    const w = await ready($, on)
    w.verbs.rmx_focus_note = (req: any) => rejection('missing', req.socketPath, 'rmx_focus_note')
    const busy = storeBody('verb_busy_503').body
    const notConfirmed = { ...busy, error: { type: 'NotConfirmed', message: 'the write is not confirmed within 25s and the daemon may still complete it' } }
    w.spawn = () => ({ value: { exitCode: 3, stdout: JSON.stringify(notConfirmed), stderr: '', isStdoutTruncated: false, isStderrTruncated: false } })
    const a = await $.tool.call({ tool: 'mcp__rmx__focus_note', text: 'n' })
    expect(a?.isError, `expected NotConfirmed, received ${a === undefined ? 'no answer from the mod' : JSON.stringify(a)}`).toBe(true)
    expect(text(a).startsWith('NotConfirmed: '), text(a)).toBe(true)
    w.spawn = () => ({ value: { exitCode: 9, stdout: 'Traceback (most recent call last):', stderr: 'boom: the first line\nthe second line', isStdoutTruncated: false, isStderrTruncated: false } })
    const b = await $.tool.call({ tool: 'mcp__rmx__focus_note', text: 'n' })
    expect(b?.isError).toBe(true)
    expect(text(b).startsWith('HostError: '), text(b)).toBe(true)
    expect(text(b)).toContain('boom: the first line')
    expect(text(b)).not.toContain('the second line')
  })

  test('`$.session.id()` rejecting with a non-Error leaves a line naming `tool.call` and answers an error', async ($, on) => {
    const w = await ready($, on)
    // the kit answers a refused op with a HooksError, so this is the nearest a test can come to
    // a non-Error rejection (red-245 notes, issue 6)
    w.sessionIdDeny = 'session id unavailable'
    const before = logs(w).length
    const r = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    const lines = logs(w).slice(before)
    expect(lines.some(l => l.includes('tool.call')), `expected a ui.log op naming tool.call, received ${lines.length ? JSON.stringify(lines) : 'none'}`).toBe(true)
    expect(r?.isError, `expected an error result, received ${JSON.stringify(r)}`).toBe(true)
    expect(text(r)).not.toBe(ENGINE)
  })

  test('every sync request and every poll carries `deadline_s ≤ 25`; the submit carries 180', async ($, on) => {
    const w = await ready($, on)
    let polls = 0
    w.verbs.rmx_job = () => (++polls < 2 ? ok({ status: 'running' }) : ok({ status: 'done', replayed: false, result: { hits: [] } }))
    await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x', timeout: 300 })
    await $.tool.call({ tool: 'mcp__rmx__graph', action: 'recall', query: 'q' })
    const all = fetches(w)
    expect(all.length, 'no http.fetch op').toBeGreaterThan(0)
    const submits = all.filter((f: any) => f.body?.mode === 'submit')
    expect(submits.length).toBe(1)
    expect(submits[0].verb).toBe('rmx_graph')
    expect(submits[0].body.deadline_s).toBe(ROUTES.rmx_graph.timeouts.recall)
    expect(submits[0].body.deadline_s).toBe(180)
    for (const f of all.filter((x: any) => x.body?.mode !== 'submit' && x.body !== undefined)) {
      expect(typeof f.body.deadline_s, `${f.verb}: no deadline_s`).toBe('number')
      expect(f.body.deadline_s <= 25, `${f.verb}: deadline_s ${f.body.deadline_s}`).toBe(true)
    }
    expect(fetches(w, 'rmx_job').length).toBe(2)
  })

  test('a graph recall submits, polls `rmx_job` to done and returns the result as the string', async ($, on) => {
    const w = await ready($, on)
    const running = storeBody('job_running').body
    const done = storeBody('job_done').body
    done.result.result = { hits: [{ id: 1, name: 'a' }], k: 1 }
    let polls = 0
    w.verbs.rmx_graph = (req: any) => req.body?.mode === 'submit' ? reply(202, storeBody('submit_202').body) : undefined
    w.verbs.rmx_job = () => reply(200, ++polls < 3 ? running : done)
    const r = await $.tool.call({ tool: 'mcp__rmx__graph', action: 'recall', query: 'q' })
    const sent = fetches(w, 'rmx_graph')
    expect(sent.length && sent[0].body.mode, 'expected mode "submit", received no request').toBe('submit')
    const ps = fetches(w, 'rmx_job')
    expect(ps.length).toBe(3)
    expect(ps[0].body.args.job_id).toBe('job-1')
    expect(r?.isError === true).toBe(false)
    expect(text(r)).toBe(JSON.stringify({ hits: [{ id: 1, name: 'a' }], k: 1 }))
  })

  test('the engine\'s abort is busy; a write\'s says "not confirmed"', async ($, on) => {
    const w = await ready($, on)
    w.verbs.rmx_context = (req: any) => rejection('engine_abort_read', req.socketPath)
    w.verbs.rmx_focus_note = (req: any) => rejection('engine_abort_write', req.socketPath, 'rmx_focus_note')
    const read = await $.tool.call({ tool: 'mcp__rmx__context', ref: 'x' })
    expect(read?.isError, `expected TransportBusy text, received ${read === undefined ? 'no answer from the mod' : JSON.stringify(read)}`).toBe(true)
    expect(text(read).startsWith('TransportBusy: ')).toBe(true)
    expect(text(read)).toContain('busy')
    const write = await $.tool.call({ tool: 'mcp__rmx__focus_note', text: 'n' })
    expect(write?.isError).toBe(true)
    expect(text(write).startsWith('TransportBusy: ')).toBe(true)
    expect(text(write)).toContain('not confirmed')
    expect(spawns(w).length).toBe(0)
  })
})
