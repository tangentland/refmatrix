// Task 24.6 RED (red-246): R5 (AC-4) and AC-12's mod half. `turn.complete` replaces the Stop
// entries: in the main loop one `say` with the turn's `e.answer`, `rmx_focus(summarize,
// promote)` submitted with the generated deadline (8 s) and polled, then the flush; with
// `agentId` (a subagent's turn) the flush only. The flush is `rmx_sync(flush, handoff=true)`,
// routed SYNCHRONOUS by its declared bound (<= 25 s: no submit, no job), answered once the
// hand-off is acknowledged (`queued`); a recorded sync error in the ack (`sync_errors`) is one
// transcript line and a status. The event is the probed one: keys `answer, durationMs,
// isAborted, turnId, reason, usage` (+ `agentId` in a subagent).
//
// The mod works class `stop` only when the project records it (`mod_guard`, q7).
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { HOOK_ARGS } from '../src/generated/hookargs.ts'
import { beneathOf, bodies, fetches, lastStatus, logs, modReady, ok, seqOf } from './support.ts'

const STOP_ROW = (HOOK_ARGS as any).events.Stop.find((r: any) => r.verb === 'rmx_focus')
const TURN = { answer: 'the final answer of the turn', durationMs: 900, isAborted: false,
               turnId: 't-1', reason: 'stop', usage: {} }

describe('stop', () => {
  test('main loop: one `say` with `e.answer`, summarize submitted with deadline 8, then the flush', async () => {
    const h = await modReady(register, { guard: ['stop'] })
    const beneath = beneathOf(h, { text: TURN.answer })
    const got = await h.fire('turn.complete', { ...TURN }, beneath)
    expect(got, 'the hook returns what `next` answered').toEqual({ text: TURN.answer })

    const obs = bodies(h.w, 'rmx_focus_observe')
    expect(obs.length, `expected rmx_focus_observe(say), received ${obs.length ? obs.length + ' request(s)' : 'no http.fetch op'}`).toBe(1)
    expect(obs[0].args.event).toBe('say')
    expect(obs[0].args.text).toBe(TURN.answer)
    expect(obs[0].session).toBe('s-1')

    // summarize: promote, a SUBMIT whose job deadline is the generated 8, polled to its end
    const sum = bodies(h.w, 'rmx_focus')
    const summarize = sum.find((b: any) => b.args.action === 'summarize')
    expect(summarize, 'no rmx_focus(summarize) request').toBeDefined()
    expect(summarize.args.promote).toBe(true)
    expect(summarize.mode).toBe('submit')
    expect(summarize.deadline_s).toBe(STOP_ROW.timeout)
    expect(STOP_ROW.timeout).toBe(8)
    expect(fetches(h.w, 'rmx_job').length, 'the submit was not polled').toBeGreaterThanOrEqual(1)

    const flush = bodies(h.w, 'rmx_sync')
    expect(flush.length).toBe(1)
    expect(flush[0].args.action).toBe('flush')

    // the order: say, summarize, flush
    const sSay = seqOf(h.w, 'rmx_focus_observe')!
    const sSum = fetches(h.w, 'rmx_focus').find((f: any) => f.body.args.action === 'summarize')!.seq
    expect(sSay).toBeLessThan(sSum)
    expect(sSum).toBeLessThan(seqOf(h.w, 'rmx_sync')!)
  })

  test('with `agentId`: the flush only', async () => {
    const h = await modReady(register, { guard: ['stop'] })
    await h.fire('turn.complete', { ...TURN, agentId: 'ag-7' }, beneathOf(h, {}))
    const sync = bodies(h.w, 'rmx_sync')
    expect(sync.length, `expected 1 rmx_sync request, received ${sync.length}`).toBe(1)
    expect(sync[0].args.action).toBe('flush')
    expect(bodies(h.w, 'rmx_focus_observe').length, 'a subagent turn recorded a `say`').toBe(0)
    expect(bodies(h.w, 'rmx_focus').filter((b: any) => b.args.action === 'summarize').length,
           'a subagent turn promoted').toBe(0)
  })

  test('the flush sends `handoff: true` synchronously, returns on the ack, and `sync_errors` become a line and a status', async () => {
    const h = await modReady(register, { guard: ['stop'] })
    h.w.verbs.rmx_sync = () => ok({ queued: true })
    await h.fire('turn.complete', { ...TURN }, beneathOf(h, {}))
    const sync = fetches(h.w, 'rmx_sync')
    expect(sync.length, 'expected rmx_sync with handoff, received no request').toBe(1)
    const b = sync[0].body
    expect(b.args.action).toBe('flush')
    expect(b.args.handoff).toBe(true)
    expect(b.mode, 'the hand-off is a synchronous call, not a submit').toBeUndefined()
    expect(b.deadline_s, 'the hand-off declares a bound of at most 25 s').toBeLessThanOrEqual(25)
    const quiet = logs(h.w).filter(l => /sync/i.test(l) && /error|fail/i.test(l)).length
    expect(quiet, 'a clean ack was reported as a sync error').toBe(0)

    // a recorded error in the ack: one transcript line and a status, where the session shows it
    const err = 'memory x: unreadable metadata'
    h.w.verbs.rmx_sync = () => ok({ queued: true, sync_errors: [err] })
    const before = logs(h.w).length
    await h.fire('turn.complete', { ...TURN, turnId: 't-2' }, beneathOf(h, {}))
    const lines = logs(h.w).slice(before).filter(l => l.includes(err))
    expect(lines.length, 'the recorded sync error is one transcript line').toBe(1)
    expect(/sync/i.test(lines[0])).toBe(true)
    expect(lastStatus(h.w) ?? '', 'the recorded sync error is on the status line').toContain(err)
  })
})
