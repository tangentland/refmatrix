// Task 24.6 RED (red-246): R7's mod half (AC-6), d8 to d10, q7. The stand-down marker is
// `$.env.set("RMX_MOD_LIVE", <epoch s>)` plus `RMX_MOD_EVENTS`, the class list: 24.5 R2 (0) sets
// both first in `session.start` with the list EMPTY; 24.6 fills it from the project's recorded
// `mod_guard` (`.claude/rmx-hooks.json` `flags.mod_guard`, read at the handshake, 24.5 R2 (i)),
// and the mod works EXACTLY the recorded classes (q7: one switch, exactly one transport per
// class). The classes are `prompt`, `tool`, `stop` and `rules`. The shell half (the guard
// prefix, the render, `--check`) is in tests/test_hooks.py.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { beneathOf, fetches, modReady, opsOf, ok } from './support.ts'

const sets = (w: any, name: string): string[] =>
  opsOf(w, 'env.set').filter((o: any) => o.e.name === name).map((o: any) => String(o.e.value))
const TURN = { answer: 'a', durationMs: 1, isAborted: false, turnId: 't', reason: 'stop', usage: {} }
const PROMPT = { text: 'how does route_request work', wait: false, origin: 'user' }

async function work(h: any) {
  // one prompt, one tool call, one turn: every class's event once
  h.w.verbs.rmx_scan_prompt = () => ok({ text: 'S', blocks: [], warnings: [] })
  await h.fire('prompt.submit', { ...PROMPT }, beneathOf(h, {}))
  await h.toolCall('Read', { file_path: '/w/proj/a.py' })
  await h.fire('turn.complete', { ...TURN }, beneathOf(h, {}))
}
const asked = (w: any) => new Set(fetches(w).filter((f: any) => f.phase === 'after-start').map((f: any) => f.verb))

describe('standdown', () => {
  test('`RMX_MOD_EVENTS` is the recorded `mod_guard` list, set with the marker and refreshed; an unlisted class\'s work is not done', async () => {
    // every class recorded: the list is the record, in the order recorded, and the marker is fresh
    const h = await modReady(register, { guard: ['prompt', 'tool', 'stop'] })
    const evs = sets(h.w, 'RMX_MOD_EVENTS')
    expect(evs.at(-1), `expected RMX_MOD_EVENTS "prompt,tool,stop", received ${evs.length ? JSON.stringify(evs.at(-1)) : 'no env.set op'}`).toBe('prompt,tool,stop')
    expect(h.w.env.RMX_MOD_EVENTS).toBe('prompt,tool,stop')
    expect(sets(h.w, 'RMX_MOD_LIVE').length).toBeGreaterThanOrEqual(1)
    const live0 = sets(h.w, 'RMX_MOD_LIVE').length
    await h.advance(10_000)                              // the marker's own timer
    expect(sets(h.w, 'RMX_MOD_LIVE').length, 'the marker was not refreshed').toBeGreaterThan(live0)
    expect(h.w.env.RMX_MOD_EVENTS, 'the refresh lost the class list').toBe('prompt,tool,stop')
    await work(h)
    for (const v of ['rmx_scan_prompt', 'rmx_focus_observe', 'rmx_sync']) {
      expect(asked(h.w).has(v), `${v}: a recorded class did not work`).toBe(true)
    }

    // only `prompt` recorded: the other classes' work is not done
    const p = await modReady(register, { guard: ['prompt'] })
    expect(p.w.env.RMX_MOD_EVENTS).toBe('prompt')
    await work(p)
    const a = asked(p.w)
    expect(a.has('rmx_scan_prompt') && a.has('rmx_memory_recall'), 'the listed class did not work').toBe(true)
    expect(fetches(p.w, 'rmx_focus_observe').filter((f: any) => f.body.args.event !== 'input').length,
           '`tool` or `stop` work was done though unlisted').toBe(0)
    expect(a.has('rmx_sync'), 'the unlisted `stop` class flushed').toBe(false)

    // nothing recorded: the list is empty and the mod works no class (one transport: the shell)
    const none = await modReady(register)
    expect(none.w.env.RMX_MOD_EVENTS).toBe('')
    await work(none)
    for (const v of ['rmx_scan_prompt', 'rmx_memory_recall', 'rmx_curator', 'rmx_focus_observe',
                     'rmx_sync', 'rmx_rules_fire']) {
      expect(asked(none.w).has(v), `${v}: asked with no class recorded`).toBe(false)
    }
  })
})
