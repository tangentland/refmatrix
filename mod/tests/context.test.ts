// Task 24.6 RED (red-246): R1, the prompt (AC-1, d1 to d4). `prompt.submit` observes the `input`
// event FIRST (awaited), then asks for the scan, the recall and the curator line in parallel,
// each as the push the shell hook is (`caller.hook_event` = UserPromptSubmit, `caller.prompt_id`
// = `<session>:<n>`), and hands `next` the prompt with their texts added in the form re-probe
// row N1 establishes (batch 5: `next({ ...e, context: [...] })`, delivered whole to 60 KB).
//
// The mod works a class only when the project's recorded `mod_guard` lists it (d9, R7, q7), so
// every test records `prompt` (`modReady`, tests/support.ts). The hook is run through the
// harness on `register` imported here (a module the kit loads is not the instance a test
// imports: red-245's notes, issue 2). The event is the probed one: keys `text, wait, origin`.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { HOOK_ARGS } from '../src/generated/hookargs.ts'
import {
  beneathOf, bodies, fail, fetches, logs, modReady, ok, seqOf, settle, verbsAsked,
} from './support.ts'

const PROMPT = 'how does route_request pick a worker'
const EVENT = { text: PROMPT, wait: false, origin: 'user' }
const SCAN_ROW = (HOOK_ARGS as any).events.UserPromptSubmit.find((r: any) => r.verb === 'rmx_scan_prompt')
const RECALL_ROW = (HOOK_ARGS as any).events.UserPromptSubmit.find((r: any) => r.verb === 'rmx_memory_recall')

// the three texts the verbs answer (a scan's `text`, a pack's `text`, the curator line's `text`)
function answers(w: any, over: { scan?: string; recall?: string; curator?: string } = {}) {
  w.verbs.rmx_scan_prompt = () => ok({ text: over.scan ?? 'SCAN-TEXT', blocks: [], warnings: [] })
  w.verbs.rmx_memory_recall = () => ok({ memories: [], text: over.recall ?? 'RECALL-TEXT' })
  w.verbs.rmx_curator = () => ok({ entries: [], token: [], text: over.curator ?? 'CURATOR-TEXT' })
}

describe('context', () => {
  test('the `input` observe resolves before scan, recall or curator is requested', async () => {
    const h = await modReady(register, { guard: ['prompt'] })
    answers(h.w)
    let release: () => void = () => {}
    const held = new Promise<void>(r => { release = r })
    h.w.verbs.rmx_focus_observe = async () => { await held; return ok({ recorded: true, event: 'input' }) }

    const beneath = beneathOf(h, { text: PROMPT })
    const done = h.fire('prompt.submit', { ...EVENT }, beneath)
    await settle()
    // the observe is asked, and NOTHING else is while it is unanswered
    const asked = verbsAsked(h.w)
    expect(asked[0], `expected rmx_focus_observe(input) first, received ${asked.length ? asked.join(', ') : 'no http.fetch op'}`).toBe('rmx_focus_observe')
    expect(asked.filter(v => v !== 'rmx_focus_observe'), 'scan, recall or curator was requested before the input observe resolved').toEqual([])
    const obs = bodies(h.w, 'rmx_focus_observe')[0]
    expect(obs.args.event).toBe('input')
    expect(obs.args.prompt).toBe(PROMPT)
    expect(obs.session).toBe('s-1')

    release()
    await done
    const after = verbsAsked(h.w)
    for (const v of ['rmx_scan_prompt', 'rmx_memory_recall', 'rmx_curator']) {
      expect(after.includes(v), `${v} was never requested`).toBe(true)
      expect(seqOf(h.w, v)!, `${v} before the observe`).toBeGreaterThan(seqOf(h.w, 'rmx_focus_observe')!)
    }
  })

  test('the three texts are added in order, an empty one omitted, the prompt read from `e.text`', async () => {
    const h = await modReady(register, { guard: ['prompt'] })
    answers(h.w, { scan: 'SCAN-T', recall: 'RECALL-T', curator: '' })
    const beneath = beneathOf(h, { text: PROMPT, usage: {} })
    const got = await h.fire('prompt.submit', { ...EVENT, context: ['EARLIER'] }, beneath)
    expect(beneath.seen.length, 'the hook did not hand the prompt on').toBe(1)
    const e = beneath.seen[0]
    expect(e.text).toBe(PROMPT)
    expect(e.context, `expected 3 added texts (EARLIER, SCAN-T, RECALL-T), received ${JSON.stringify(e.context ?? 'the event unchanged')}`).toEqual(['EARLIER', 'SCAN-T', 'RECALL-T'])
    expect(got, 'the hook returns what `next` answered').toEqual({ text: PROMPT, usage: {} })

    // the prompt is `e.text`, and the generated arguments are the ones passed (d2)
    const scan = bodies(h.w, 'rmx_scan_prompt')[0]
    expect(scan.args.text).toBe(PROMPT)
    const recall = bodies(h.w, 'rmx_memory_recall')[0]
    expect(recall.args.query).toBe(PROMPT)
    expect(recall.args.k).toBe(RECALL_ROW.k)
    expect(recall.args.scope).toBe(RECALL_ROW.scope)
    expect(recall.args.pack).toBe(RECALL_ROW.pack)
    expect(recall.args.trigger).toBe('prompt')
    expect(bodies(h.w, 'rmx_curator')[0].args.action).toBe('status')
    expect(SCAN_ROW.verb).toBe('rmx_scan_prompt')
  })

  test('each call carries `caller.hook_event` and `prompt_id` `<session>:<n>`, `n` restarting after `/clear`', async () => {
    const h = await modReady(register, { guard: ['prompt'] })
    answers(h.w)
    const verbs = ['rmx_scan_prompt', 'rmx_memory_recall', 'rmx_curator']
    const ids = async (sid: string, n: number) => {
      for (const v of verbs) {
        const sent = bodies(h.w, v)
        const b = sent[sent.length - 1]
        expect(b?.caller?.hook_event, `${v}: no http.fetch op or no caller.hook_event`).toBe('UserPromptSubmit')
        expect(b.caller.prompt_id, `${v}`).toBe(`${sid}:${n}`)
        expect(b.session).toBe(sid)
      }
    }
    await h.fire('prompt.submit', { ...EVENT }, beneathOf(h, {}))
    await ids('s-1', 1)
    await h.fire('prompt.submit', { ...EVENT }, beneathOf(h, {}))
    await ids('s-1', 2)
    // `/clear`: a new session id, no new `session.start`, `rmx.*` state wiped (probe facts)
    await h.fire('session.end', { reason: 'clear' }, () => ({ sessionId: 's-1' }))
    h.w.sid = 's-2'
    h.w.state.clear()
    await h.fire('prompt.submit', { ...EVENT }, beneathOf(h, {}))
    await ids('s-2', 1)
  })

  test('a failed scan leaves the other texts and one line `rmx: prompt.submit: scan unavailable: …`', async () => {
    const h = await modReady(register, { guard: ['prompt'] })
    answers(h.w, { recall: 'RECALL-T', curator: 'CURATOR-T' })
    h.w.verbs.rmx_scan_prompt = () => fail(500, 'RuntimeError', 'boom in scan')
    const before = logs(h.w).length
    const beneath = beneathOf(h, {})
    await h.fire('prompt.submit', { ...EVENT }, beneath)
    const lines = logs(h.w).slice(before).filter(l => /^rmx: prompt\.submit: scan unavailable: /.test(l))
    expect(lines.length, `expected a ui.log op naming scan, received ${logs(h.w).slice(before).length ? JSON.stringify(logs(h.w).slice(before)) : 'none'}`).toBe(1)
    expect(lines[0]).toContain('boom in scan')
    expect(beneath.seen[0].context).toEqual(['RECALL-T', 'CURATOR-T'])
    expect(fetches(h.w, 'rmx_memory_recall').length).toBe(1)
  })
})
