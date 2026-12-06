// Task 24.6 RED (red-246): R6 (AC-5's mod half), `tool.check` as a transport of the compiled
// table (plan D7). `decide` runs in Python once (`rmx_rules_fire`); the mod holds the PROJECT's
// prefilter sidecar (24.5, `sidecarTable()`), asks the verb only on a hit, builds the envelope
// from the event (`hook_event_name`, `tool_name`, `tool_input`, `session_id`, `cwd`,
// `tool_response` on the post half, and `agent_id` + `agent_type` ONLY for a subagent), answers a
// deny or an ask itself, and returns `next`'s verdict on a pass: the mod NEVER returns `allow`.
// Every failure allows (returns `next`'s verdict), counted in `rmx.health.failures`, said on the
// status line and in one transcript line.
//
// `rules` is a class of the recorded `mod_guard` (d9): until the re-probe rows read yes and the
// user records it, this leg is built, tested and OFF (R6 "on or off"): with it not recorded NO
// `rmx_rules_fire` request is made (the last test). The event is the probed one (batch 3): keys
// `tool, input, tool_use_id, isReadOnly` (+ `agentId`); `input` is nested here, not spread.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import {
  ENGINE, PROJECT, bodies, fail, fetches, lastStatus, logs, modReady, ok, rejection,
} from './support.ts'

const SIDECAR = '# prefilter\nPreToolUse\tgit commit\nPostToolUse\tgit commit\n'
const COMMIT = { tool: 'Bash', input: { command: 'git commit -m x' }, tool_use_id: 'toolu_c1', isReadOnly: false }
const LS = { tool: 'Bash', input: { command: 'ls -la' }, tool_use_id: 'toolu_c2', isReadOnly: true }
const ALLOW = { decision: 'allow', rule: 'Bash(git:*)' }
const NONE = { decision: null, reason: null, context: null, units: [], failures: [] }

const ready = (over: Record<string, any> = {}) =>
  modReady(register, { guard: ['rules'], sidecar: SIDECAR, ...over })
const health = (w: any) => w.state.get('rmx.health')?.value

describe('rules', () => {
  test('with `rules` recorded, a sidecar hit calls `rmx_rules_fire` with R6\'s envelope; a miss calls nothing', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = () => ok(NONE)
    await h.fire('tool.check', { ...COMMIT }, () => ALLOW)
    const hit = bodies(h.w, 'rmx_rules_fire')
    expect(hit.length, 'expected an rmx_rules_fire request, received none').toBe(1)
    expect(hit[0].args.event).toBe('PreToolUse')
    expect(hit[0].session).toBe('s-1')
    expect(hit[0].args.envelope).toEqual({
      hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: { command: 'git commit -m x' },
      session_id: 's-1', cwd: PROJECT })
    expect('agent_id' in hit[0].args.envelope, 'a main-loop envelope has no agent_id key').toBe(false)
    expect('agent_type' in hit[0].args.envelope).toBe(false)

    // a miss of the prefilter: the verb is not called
    await h.fire('tool.check', { ...LS }, () => ALLOW)
    expect(fetches(h.w, 'rmx_rules_fire').length, 'a prefilter miss called the verb').toBe(1)

    // a subagent: `agent_id` from the event, `agent_type` from 24.5's agent map (tool events carry
    // no type, row 11): the spawn fills the map
    await h.fire('agent.spawn', { subagentType: 'ch-builder', prompt: 'p', description: 'd' },
                 () => ({ model: 'm', agentId: 'ag-7' }))
    await h.fire('tool.check', { ...COMMIT, tool_use_id: 'toolu_c3', agentId: 'ag-7' }, () => ALLOW)
    const sub = bodies(h.w, 'rmx_rules_fire')[1]
    expect(sub.args.envelope.agent_id).toBe('ag-7')
    expect(sub.args.envelope.agent_type).toBe('ch-builder')

    // the post half: `tool.call` after `next`, with `tool_response`
    const answer = { result: 'committed' }
    await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: 'toolu_c4' },
                 () => answer)
    const post = bodies(h.w, 'rmx_rules_fire').filter((b: any) => b.args.event === 'PostToolUse')
    expect(post.length, 'the post half called the verb once').toBe(1)
    expect(post[0].args.envelope.hook_event_name).toBe('PostToolUse')
    expect(post[0].args.envelope.tool_response).toEqual(answer)
    expect(post[0].args.envelope.tool_input).toEqual({ command: 'git commit -m x' })
    const n = fetches(h.w, 'rmx_rules_fire').length
    await h.fire('tool.call', { tool: 'Bash', command: 'ls -la', tool_use_id: 'toolu_c5' }, () => answer)
    expect(fetches(h.w, 'rmx_rules_fire').length, 'a post-half miss called the verb').toBe(n)
  })

  test('a deny answers `{decision: "deny", reason}`; a pass returns `next`\'s verdict', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = () => ok({ ...NONE, decision: 'deny', reason: 'R-DENY: no commits here', units: ['u1'] })
    const denied: any = await h.fire('tool.check', { ...COMMIT }, () => ALLOW)
    expect(denied?.decision, `expected decision deny, received ${denied?.decision ?? JSON.stringify(denied)}`).toBe('deny')
    expect(denied.reason).toContain('R-DENY: no commits here')

    h.w.verbs.rmx_rules_fire = () => ok({ ...NONE, decision: 'ask', reason: 'R-ASK: confirm', units: ['u2'] })
    const asked: any = await h.fire('tool.check', { ...COMMIT, tool_use_id: 'toolu_a' }, () => ALLOW)
    expect(asked?.decision).toBe('ask')
    expect(asked.reason).toContain('R-ASK: confirm')

    // a pass (no decision): `next`'s verdict itself, not a verdict of the mod's own
    h.w.verbs.rmx_rules_fire = () => ok(NONE)
    const verdict = { decision: 'allow', rule: 'Bash(git commit:*)' }
    const passed = await h.fire('tool.check', { ...COMMIT, tool_use_id: 'toolu_b' }, () => verdict)
    expect(passed).toBe(verdict)
    // and a miss never reaches the verb, so it is `next`'s verdict as well
    const missed = await h.fire('tool.check', { ...LS }, () => verdict)
    expect(missed).toBe(verdict)
  })

  test('a held daemon, a verb error and an abort each give `next(e)`, `failures` + 1, a status and one line', async () => {
    const h = await ready()
    const verdict = { decision: 'allow', rule: ENGINE }
    const cases: Array<[string, (req: any) => any]> = [
      ['a held daemon', () => fail(503, 'VerbBusyError', 'the daemon is busy')],
      ['a verb error', () => fail(422, 'VerbError', 'the table is unreadable')],
      ['an abort', (req: any) => rejection('engine_abort_read', req.socketPath, 'rmx_rules_fire')],
    ]
    let want = 0
    for (const [name, answer] of cases) {
      h.w.verbs.rmx_rules_fire = answer
      const before = logs(h.w).length
      const got = await h.fire('tool.check', { ...COMMIT, tool_use_id: `toolu_${want}` }, () => verdict)
      expect(got, `${name}: the failure must allow (next's verdict)`).toBe(verdict)
      want += 1
      expect(health(h.w)?.failures, `expected rmx.health.failures ${want}, received ${health(h.w)?.failures}`).toBe(want)
      const lines = logs(h.w).slice(before).filter(l => /rules/i.test(l))
      expect(lines.length, `${name}: one transcript line naming rules`).toBe(1)
      expect(/rules/i.test(lastStatus(h.w) ?? ''), `${name}: said on the status line at once`).toBe(true)
    }
  })

  test('with `rules` not recorded no `rmx_rules_fire` request is made', async () => {
    // R6's off state: the class is not in `mod_guard`, so the shell dispatcher is the one path
    const off = await modReady(register, { guard: ['prompt', 'tool', 'stop'], sidecar: SIDECAR })
    off.w.verbs.rmx_rules_fire = () => ok({ ...NONE, decision: 'deny', reason: 'must not be asked' })
    const v = { decision: 'allow', rule: 'x' }
    expect(await off.fire('tool.check', { ...COMMIT }, () => v)).toBe(v)
    await off.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: 'toolu_z' },
                   () => ({ result: 'r' }))
    expect(fetches(off.w, 'rmx_rules_fire').length, 'a request was made with `rules` not recorded').toBe(0)
    // no record at all: the same
    const none = await modReady(register, { sidecar: SIDECAR })
    expect(await none.fire('tool.check', { ...COMMIT }, () => v)).toBe(v)
    expect(fetches(none.w, 'rmx_rules_fire').length).toBe(0)
  })
})
