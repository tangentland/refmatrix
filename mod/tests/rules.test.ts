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
  ENGINE, PROJECT, RMX_BIN, bodies, fail, fetches, lastStatus, logs, modReady, ok, rejection,
  spawns,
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
    // L503 (2), A2: a busy or aborted daemon is a failure only when the daemon-free path fails too
    h.w.spawn = () => ({ deny: `ENOENT: no such file or directory, posix_spawn '${RMX_BIN}'` })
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

  // 0920-B1 (L503 (1)): a rules `context` answer reaches the model through `tool.call`'s result
  // `context: string[]` (re-probe batch 5 row 7). The PreToolUse answer is held from `tool.check`
  // by `tool_use_id` and attached to THAT call's result; the PostToolUse answer is attached after
  // `next`. Until it is, the leg says "not delivered" and drops the text.
  for (const [name, pre, post, answer, want] of [
    ['a PreToolUse answer', 'CTX-PRE', null, { result: 'committed' }, ['CTX-PRE']],
    ['a PostToolUse answer', null, 'CTX-POST', { result: 'committed' }, ['CTX-POST']],
    ['both halves', 'CTX-PRE', 'CTX-POST', { result: 'committed' }, ['CTX-PRE', 'CTX-POST']],
    ['an answer beside the call\'s own context', 'CTX-PRE', null,
     { result: 'committed', context: ['ENGINE-CTX'] }, ['ENGINE-CTX', 'CTX-PRE']],
  ] as Array<[string, string | null, string | null, any, string[]]>) test(`${name} with \`context\` reaches the same call's \`tool.call\` result as \`context\` entries`, async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = (req: any) =>
      ok({ ...NONE, context: req.body.args.event === 'PreToolUse' ? pre : post })
    const id = 'toolu_ctx'
    const verdict = await h.fire('tool.check', { ...COMMIT, tool_use_id: id }, () => ALLOW)
    expect(verdict, 'a context answer is not a decision: next\'s verdict stands').toBe(ALLOW)
    const got: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: id },
                                  () => ({ ...answer }))
    expect(got?.result, 'the call\'s own result is returned as it was').toBe('committed')
    const ctx: string[] = Array.isArray(got?.context) ? got.context : []
    for (const text of want) {
      expect(ctx.some(c => typeof c === 'string' && c.includes(text)),
             `expected \`${text}\` in tool.call's result context, received ${JSON.stringify(got?.context)}`).toBe(true)
    }
    // what the engine's own answer held stays, and nothing is delivered twice
    if (answer.context) expect(ctx).toContain('ENGINE-CTX')
    expect(ctx.filter(c => c.includes('CTX-PRE')).length).toBeLessThanOrEqual(1)
  })

  test('a PreToolUse context answer is attached to its own call only, by `tool_use_id`', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = (req: any) =>
      ok({ ...NONE, context: req.body.args.event === 'PreToolUse' ? 'CTX-FOR-C1' : null })
    await h.fire('tool.check', { ...COMMIT, tool_use_id: 'toolu_c1' }, () => ALLOW)
    // another call (another id) runs first: it must not take the held text
    const other: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m y', tool_use_id: 'toolu_c9' },
                                    () => ({ result: 'other' }))
    expect(JSON.stringify(other?.context ?? []), 'a call with another tool_use_id got the held context')
      .not.toContain('CTX-FOR-C1')
    const mine: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: 'toolu_c1' },
                                   () => ({ result: 'mine' }))
    expect(JSON.stringify(mine?.context ?? []),
           `expected CTX-FOR-C1 in the result of toolu_c1, received ${JSON.stringify(mine)}`).toContain('CTX-FOR-C1')
    // delivered once: a second call under the same id gets none
    const again: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: 'toolu_c1' },
                                    () => ({ result: 'again' }))
    expect(JSON.stringify(again?.context ?? [])).not.toContain('CTX-FOR-C1')
  })
})

// bug-564 / L503 (2): `rmx_rules_fire` opens no store, so D4's "busy never spawns" does not bind
// it. The shell's `rmx rules fire` makes no daemon call and held its ask / deny units under
// load; the mod must too: on a busy, timed-out or 425 answer it takes the decision from the
// daemon-free path in the project (`rmx verb run rmx_rules_fire`, the same host handler in its own
// process, 24.5 d5), and allows the call only when that fails too, counted and said.
const BUSY: Array<[string, (req: any) => any]> = [
  ['VerbBusyError (the write lane is full)', () => fail(503, 'VerbBusyError', 'the daemon is busy')],
  ['NotConfirmed (the 9 s deadline of a write verb)', () => fail(503, 'NotConfirmed', 'the write is not confirmed; it may still complete')],
  ['TransportBusy (an engine abort)', (req: any) => rejection('engine_abort_read', req.socketPath, 'rmx_rules_fire')],
  ['425 InFlight twice', () => fail(425, 'InFlight', 'the key is running', { 'retry-after': '1' })],
]
const hostBody = (result: any) => ({ value: { exitCode: 0, stdout: JSON.stringify({ ok: true, replayed: false, result }),
                                              stderr: '', isStdoutTruncated: false, isStderrTruncated: false } })

describe('rules under load (bug-564)', () => {
  for (const [name, busy] of BUSY) test(`${name}: a deny unit still denies and an ask unit still asks, from the daemon-free path`, async () => {
    for (const [decision, reason] of [['deny', 'R-DENY: no commits here'], ['ask', 'R-ASK: confirm']]) {
      const h = await ready()
      h.w.verbs.rmx_rules_fire = busy
      h.w.spawn = () => hostBody({ ...NONE, decision, reason, units: ['u1'] })
      const verdict = { decision: 'allow', rule: ENGINE }
      const got: any = await h.fire('tool.check', { ...COMMIT }, () => verdict)
      expect(got?.decision, `${decision}: expected decision ${decision}, received ${got?.decision ?? JSON.stringify(got)}`).toBe(decision)
      expect(got.reason).toContain(reason)
      const ran = spawns(h.w).filter((s: any) => (s.argv ?? []).includes('rmx_rules_fire'))
      expect(ran.length, `${decision}: expected 1 \`verb run rmx_rules_fire\` in the project, received ${ran.length}`).toBe(1)
      expect(ran[0].argv.slice(0, 4)).toEqual([RMX_BIN, 'verb', 'run', 'rmx_rules_fire'])
      expect(ran[0].init.cwd).toBe(PROJECT)
      const sent = JSON.parse(ran[0].init.stdin)
      expect(sent.args.event).toBe('PreToolUse')
      expect(sent.args.envelope.tool_input).toEqual({ command: 'git commit -m x' })
    }
  })

  for (const [name, busy] of BUSY) test(`${name}: a pass from the daemon-free path is next's verdict, not a failure`, async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = busy
    h.w.spawn = () => hostBody(NONE)
    const verdict = { decision: 'allow', rule: ENGINE }
    const got = await h.fire('tool.check', { ...COMMIT }, () => verdict)
    expect(got, 'a pass is next\'s verdict').toBe(verdict)
    expect(health(h.w)?.failures ?? 0, 'the daemon-free path answered: nothing failed').toBe(0)
  })

  for (const [name, busy] of BUSY) test(`${name}: the call is allowed only when the daemon-free path fails too, counted and said`, async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = busy
    h.w.spawn = () => ({ deny: `ENOENT: no such file or directory, posix_spawn '${RMX_BIN}'` })
    const verdict = { decision: 'allow', rule: ENGINE }
    const before = logs(h.w).length
    const got = await h.fire('tool.check', { ...COMMIT }, () => verdict)
    expect(got, 'both paths failed: next\'s verdict').toBe(verdict)
    expect(spawns(h.w).filter((s: any) => (s.argv ?? []).includes('rmx_rules_fire')).length,
           'the daemon-free path was not tried before allowing').toBe(1)
    expect(health(h.w)?.failures, `expected rmx.health.failures 1, received ${health(h.w)?.failures}`).toBe(1)
    expect(logs(h.w).slice(before).filter(l => /rules/i.test(l)).length, 'one transcript line naming rules').toBe(1)
    expect(/rules/i.test(lastStatus(h.w) ?? ''), 'said on the status line at once').toBe(true)
  })
})

// green-0920r (A1 of the brief, red-0920's issues 3, 4, 6): the host's own 504, the PostToolUse
// half and the held pre-context's bound.
describe('rules under load, beyond the pre half (A1)', () => {
  test('a host 504 DeadlineExceeded takes the daemon-free path too (a deny unit still denies)', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = () => fail(504, 'DeadlineExceeded', 'the host deadline passed')
    h.w.spawn = () => hostBody({ ...NONE, decision: 'deny', reason: 'R-DENY: no commits here', units: ['u1'] })
    const got: any = await h.fire('tool.check', { ...COMMIT }, () => ({ decision: 'allow', rule: ENGINE }))
    expect(got?.decision, `expected decision deny, received ${got?.decision ?? JSON.stringify(got)}`).toBe('deny')
    expect(spawns(h.w).filter((s: any) => (s.argv ?? []).includes('rmx_rules_fire')).length,
           'expected 1 `verb run rmx_rules_fire`').toBe(1)
    expect(health(h.w)?.failures ?? 0).toBe(0)
  })

  test('the PostToolUse half takes the daemon-free path on a busy daemon and its context reaches the result', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = (req: any) =>
      req.body.args.event === 'PreToolUse' ? ok(NONE) : fail(503, 'VerbBusyError', 'the daemon is busy')
    h.w.spawn = () => hostBody({ ...NONE, context: 'CTX-POST-FREE' })
    const id = 'toolu_post'
    await h.fire('tool.check', { ...COMMIT, tool_use_id: id }, () => ALLOW)
    const got: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: id },
                                  () => ({ result: 'committed' }))
    const ran = spawns(h.w).filter((s: any) => (s.argv ?? []).includes('rmx_rules_fire'))
    expect(ran.length, `expected 1 \`verb run rmx_rules_fire\` for the post half, received ${ran.length}`).toBe(1)
    expect(JSON.parse(ran[0].init.stdin).args.event).toBe('PostToolUse')
    expect(JSON.stringify(got?.context ?? []),
           `expected CTX-POST-FREE in the result, received ${JSON.stringify(got)}`).toContain('CTX-POST-FREE')
    expect(health(h.w)?.failures ?? 0, 'the daemon-free path answered: nothing failed').toBe(0)
  })

  test('the post half with both paths failing is counted and said, and the result is the call\'s own', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = (req: any) =>
      req.body.args.event === 'PreToolUse' ? ok(NONE) : fail(503, 'VerbBusyError', 'the daemon is busy')
    h.w.spawn = () => ({ deny: `ENOENT: no such file or directory, posix_spawn '${RMX_BIN}'` })
    const id = 'toolu_post2'
    await h.fire('tool.check', { ...COMMIT, tool_use_id: id }, () => ALLOW)
    const got: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m x', tool_use_id: id },
                                  () => ({ result: 'committed' }))
    expect(got).toEqual({ result: 'committed' })
    expect(health(h.w)?.failures, `expected rmx.health.failures 1, received ${health(h.w)?.failures}`).toBe(1)
  })

  test('the held pre-context is bounded: past 32 waiting calls the oldest is dropped and said once', async () => {
    const h = await ready()
    h.w.verbs.rmx_rules_fire = (req: any) =>
      ok({ ...NONE, context: req.body.args.event === 'PreToolUse' ? `CTX-${req.body.args.envelope.tool_input.command}` : null })
    const before = logs(h.w).length
    for (let i = 0; i < 40; i++) {
      await h.fire('tool.check', { tool: 'Bash', input: { command: `git commit -m n${i}` }, tool_use_id: `toolu_h${i}`, isReadOnly: false }, () => ALLOW)
    }
    const said = logs(h.w).slice(before).filter(l => /rules|tool\.check/i.test(l) && /oldest/i.test(l))
    expect(said.length, `expected 1 line about the dropped oldest, received ${said.length}`).toBe(1)
    const first: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m n0', tool_use_id: 'toolu_h0' },
                                    () => ({ result: 'r' }))
    expect(JSON.stringify(first?.context ?? []), 'the dropped entry was delivered').not.toContain('CTX-git commit -m n0')
    const last: any = await h.fire('tool.call', { tool: 'Bash', command: 'git commit -m n39', tool_use_id: 'toolu_h39' },
                                   () => ({ result: 'r' }))
    expect(JSON.stringify(last?.context ?? []),
           `expected the newest entry kept, received ${JSON.stringify(last)}`).toContain('CTX-git commit -m n39')
  })
})
