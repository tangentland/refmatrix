// Task 24.6 RED (red-246): R2, R3, d6, d7 (AC-2's mod half, AC-3). `tool.call` observes EVERY
// tool, in every loop: `tool-pre` is asked and answered BEFORE `next`, `tool` after it with the
// result `next` gave, the tool's input being the event's own keys less the engine's (`tool`,
// `tool_use_id`, `agentId`: batch 3's logs show the input spread on `e`). The result is returned
// untouched. A failed observe is an outbox entry (24.5 `engineWrite`), never a failed call. The
// observe hook is registered BEFORE 24.5's per-tool serving hooks, so a call to the mod's own
// `mcp__rmx__*` tool is observed around its answer.
//
// The mod observes only when the project records class `tool` (`mod_guard`, q7). Pinned where the
// spec leaves a form open (red-246's notes): `result` is the answer `next` returned, whole.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import {
  ENGINE, PROJECT, beneathSeq, bodies, fail, fetches, modReady, ok, opsOf, rejection, seqOf,
} from './support.ts'

const outbox = (w: any): any[] => w.store.get('outbox') ?? []

describe('observe', () => {
  test('every call: `tool-pre` before `next`, `tool` after it with `result`, `tool_use_id`, `agent_id`, the input from the event\'s keys', async () => {
    const h = await modReady(register, { guard: ['tool'] })
    const answer = { result: ENGINE }
    const r = await h.toolCall('Read', { file_path: `${PROJECT}/a.py`, offset: 3 })
    expect(r).toEqual(answer)
    const obs = bodies(h.w, 'rmx_focus_observe')
    expect(obs.length, `expected rmx_focus_observe(tool-pre) before next, received ${obs.length ? obs.length + ' request(s)' : 'no http.fetch op'}`).toBe(2)
    const [pre, post] = obs
    expect(pre.args.event).toBe('tool-pre')
    expect(post.args.event).toBe('tool')
    for (const b of obs) {
      expect(b.args.tool).toBe('Read')
      expect(b.args.input).toEqual({ file_path: `${PROJECT}/a.py`, offset: 3 })   // the event less tool, tool_use_id, agentId
      expect(typeof b.args.tool_use_id === 'string' && b.args.tool_use_id.length > 0).toBe(true)
      expect(b.args.cwd, 'the cwd is `$.session.cwd()` (q6, re-probe N2)').toBe(PROJECT)
      expect(b.session).toBe('s-1')
      expect(b.args.agent_id).toBeUndefined()
    }
    expect(post.args.tool_use_id).toBe(pre.args.tool_use_id)
    expect(post.args.result, 'the `tool` observe carries the answer `next` gave').toEqual(answer)
    expect(pre.args.result).toBeUndefined()
    // the order: pre, the engine's own answer, post
    expect(seqOf(h.w, 'rmx_focus_observe', 0)!).toBeLessThan(beneathSeq(h.w)!)
    expect(beneathSeq(h.w)!).toBeLessThan(seqOf(h.w, 'rmx_focus_observe', 1)!)

    // a subagent's call names its loop on both observes
    await h.toolCall('Bash', { command: 'git status' }, 'ag-7')
    const sub = bodies(h.w, 'rmx_focus_observe').slice(2)
    expect(sub.map((b: any) => b.args.agent_id)).toEqual(['ag-7', 'ag-7'])
    expect(sub[0].args.input).toEqual({ command: 'git status' })
  })

  test('a call to `mcp__rmx__context` is observed around the mod\'s answer', async () => {
    const h = await modReady(register, { guard: ['tool'] })
    const r: any = await h.toolCall('mcp__rmx__context', { ref: 'route_request' })
    const obs = bodies(h.w, 'rmx_focus_observe')
    const post = obs.find((b: any) => b.args.event === 'tool')
    expect(post, 'expected rmx_focus_observe(tool) for mcp__rmx__context, received none').toBeDefined()
    expect(post.args.tool).toBe('mcp__rmx__context')
    // the mod's tool answered (the engine beneath was never reached) and the observe saw ITS answer
    expect(r?.result).not.toBe(ENGINE)
    expect(opsOf(h.w, 'beneath').length).toBe(0)
    expect(post.args.result, 'the `tool` observe carries the answer the mod gave').toEqual(r)
    // pre, then the verb call, then the post
    expect(seqOf(h.w, 'rmx_focus_observe', 0)!).toBeLessThan(seqOf(h.w, 'rmx_context')!)
    expect(seqOf(h.w, 'rmx_context')!).toBeLessThan(seqOf(h.w, 'rmx_focus_observe', 1)!)
  })

  test('an Edit enqueues its path with `rmx_sync(enqueue)`; a Read does not', async () => {
    const h = await modReady(register, { guard: ['tool'] })
    const path = `${PROJECT}/src/a.py`
    // one Python rule (q10): the paths are the observe answer's `refs`
    h.w.verbs.rmx_focus_observe = (req: any) =>
      ok({ recorded: true, event: req.body.args.event, refs: [path] })
    for (const [tool, args] of [['Edit', { file_path: path, old_string: 'a', new_string: 'b' }],
                                ['Write', { file_path: path, content: 'x' }],
                                ['MultiEdit', { file_path: path, edits: [] }],
                                ['NotebookEdit', { notebook_path: path, new_source: 'x' }]] as const) {
      const before = fetches(h.w, 'rmx_sync').length
      await h.toolCall(tool, { ...args })
      const sent = bodies(h.w, 'rmx_sync').slice(before)
      expect(sent.length, `${tool}: expected an rmx_sync request, received none`).toBe(1)
      expect(sent[0].args.action).toBe('enqueue')
      expect(sent[0].args.files).toEqual([path])
    }
    const n = fetches(h.w, 'rmx_sync').length
    await h.toolCall('Read', { file_path: path })
    expect(fetches(h.w, 'rmx_sync').length, 'a Read enqueued a path').toBe(n)
  })

  test('each hook returns `next`\'s answer while observing it, and a failed observe is queued, never a failed call', async () => {
    const h = await modReady(register, { guard: ['tool'] })
    // the answer is returned as it came, whatever it holds (a refusal included: R3)
    const refusal = { isError: true, result: 'Permission to use Bash denied by plugins x: NO' }
    const r1: any = await h.fire('tool.call', { tool: 'Bash', command: 'rm -rf x', tool_use_id: 'toolu_r' },
                                 () => refusal)
    expect(r1, 'expected rmx_focus_observe around the call, received no http.fetch op').toBe(refusal)
    expect(bodies(h.w, 'rmx_focus_observe').length).toBe(2)
    expect(bodies(h.w, 'rmx_focus_observe')[1].args.result).toEqual(refusal)

    // the daemon absent and the spawn failing: both observes are queued, the call is not failed
    h.w.verbs.rmx_focus_observe = (req: any) => rejection('missing', req.socketPath, 'rmx_focus_observe')
    h.w.spawn = () => ({ deny: "ENOENT: no such file or directory, posix_spawn '/opt/rmx/bin/rmx'" })
    const answer = { result: ENGINE }
    const r2: any = await h.toolCall('Read', { file_path: `${PROJECT}/b.py` })
    expect(r2, 'a failed observe changed the tool call\'s answer').toEqual(answer)
    expect(r2.isError).toBeUndefined()
    const q = outbox(h.w)
    expect(q.length, `expected the two observes in the outbox, received ${q.length}`).toBe(2)
    expect(q.every((e: any) => e.verb === 'rmx_focus_observe')).toBe(true)
    expect(JSON.stringify(q.map((e: any) => e.args.event))).toBe('["tool-pre","tool"]')
  })

  // bug-567 (L503 (3), 0920-S4): the edited path comes from the observe's answer (`refs`), so an
  // edit whose observe was queued lost it, and the shell's `--enqueue-only` needed no daemon. An
  // edit whose observe was queued is enqueued for sync all the same, from the call's own input.
  const EDITS: Array<[string, string, Record<string, unknown>]> = [
    ['Edit', 'file_path', { old_string: 'a', new_string: 'b' }],
    ['Write', 'file_path', { content: 'x' }],
    ['MultiEdit', 'file_path', { edits: [] }],
    ['NotebookEdit', 'notebook_path', { new_source: 'x' }],
  ]
  for (const [tool, key, rest] of EDITS) {
    const path = `${PROJECT}/src/${tool.toLowerCase()}.py`

    test(`${tool}: the observe busy, the path is still sent to \`rmx_sync(enqueue)\``, async () => {
      const h = await modReady(register, { guard: ['tool'] })
      h.w.verbs.rmx_focus_observe = () => fail(503, 'VerbBusyError', 'the daemon is busy')
      await h.toolCall(tool, { [key]: path, ...rest })
      const sent = bodies(h.w, 'rmx_sync')
      expect(sent.length, `${tool}: expected an rmx_sync request for ${path}, received ${sent.length}`).toBe(1)
      expect(sent[0].args.action).toBe('enqueue')
      expect(sent[0].args.files).toEqual([path])
    })

    test(`${tool}: the daemon absent and the spawn failing, the path waits in the outbox and is replayed`, async () => {
      const h = await modReady(register, { guard: ['tool'] })
      const down = (req: any) => rejection('missing', req.socketPath, 'rmx_focus_observe')
      h.w.verbs.rmx_focus_observe = down
      h.w.verbs.rmx_sync = (req: any) => rejection('missing', req.socketPath, 'rmx_sync')
      h.w.spawn = () => ({ deny: "ENOENT: no such file or directory, posix_spawn '/opt/rmx/bin/rmx'" })
      await h.toolCall(tool, { [key]: path, ...rest })
      const syncs = outbox(h.w).filter((e: any) => e.verb === 'rmx_sync')
      expect(syncs.length, `${tool}: expected an rmx_sync entry in the outbox, received verbs ${JSON.stringify(outbox(h.w).map((e: any) => e.verb))}`).toBe(1)
      expect(syncs[0].args).toEqual({ action: 'enqueue', files: [path] })
      // the daemon back: the replay sends the path, once
      delete h.w.verbs.rmx_focus_observe
      delete h.w.verbs.rmx_sync
      h.w.phase = 'replay'
      await h.advance(15_000)
      const replayed = fetches(h.w, 'rmx_sync').filter((f: any) => f.phase === 'replay')
      expect(replayed.length, `${tool}: expected 1 replayed rmx_sync, received ${replayed.length}`).toBe(1)
      expect(replayed[0].body.args.files).toEqual([path])
      expect(outbox(h.w)).toEqual([])
    })
  }

  test('a Read whose observe was queued enqueues no path', async () => {
    const h = await modReady(register, { guard: ['tool'] })
    h.w.verbs.rmx_focus_observe = () => fail(503, 'VerbBusyError', 'the daemon is busy')
    await h.toolCall('Read', { file_path: `${PROJECT}/src/r.py` })
    expect(fetches(h.w, 'rmx_sync').length, 'a Read enqueued a path').toBe(0)
    expect(outbox(h.w).filter((e: any) => e.verb === 'rmx_sync').length).toBe(0)
  })
})
