// Routing a tool call or an engine write to the daemon that serves it (task 24.5 R3, R4, d4, d5,
// d16).
//
//   mcp__rmx__<t>  ->  verb `rmx_<t>`  ->  the store's socket, the hub's, or one chosen by the
//   call's `scope` / `hubActions` (`both`)  ->  `callVerb` (generated: deadlines, submit-then-poll,
//   425 retry)  ->  on `TransportAbsent` ONLY, `rmx verb run` in the project (the in-process path).
//
// Busy and undialable NEVER spawn (D4): a daemon that is alive and slow must not be raced by a
// second process. A model tool's result is a STRING (d4); a failed call is `{ isError, result:
// "<Type>: <message>" }`. An ENGINE write (24.6's observe and sync) goes through `engineWrite`,
// which queues it in the outbox when neither the socket nor the spawn delivered it.
import { callVerb } from './copy.ts'
import type { Target } from './generated/client.ts'
import {
  ERROR_BY_TYPE, HostError, TransportAbsent, TransportBusy, VerbAbsentError, VerbArgsError,
  VerbBusyError, VerbError,
} from './generated/errors.ts'
import { ROUTES, TOOLS } from './generated/verbs.ts'
import type { Route } from './generated/verbs.ts'
import { discoverOther, forgetOther } from './discovery.ts'
import { enqueue, writeKey } from './outbox.ts'
import {
  S, TOOL_PREFIX, currentSession, errText, hubTarget, say, storeTargetOf,
} from './session.ts'
import type { Found } from './session.ts'

const SPAWN_MARGIN_MS = 5_000              // the CLI's own deadline fires before the process is killed
const SPAWN_MAX_MS = 600_000               // `$.process.run`'s cap (L480 (3))

const HAS_SCOPE = new Set(
  TOOLS.filter(t => (t.inputSchema as any)?.properties?.scope !== undefined).map(t => `rmx_${t.name}`))

// The two `rmx_<t>` verbs a model tool name can name: `<t>` is the tool's own name (24.4 d4).
export const verbOfTool = (tool: string): string => `rmx_${tool.slice(TOOL_PREFIX.length)}`

function declared(table: Record<string, number | null>, action: string | undefined,
                  args: Record<string, unknown>): number | null | undefined {
  // `client.ts`'s `pick` order (and `verbs_host._declared_timeout`'s): a truthy flag argument that
  // names an entry (`compile`), then the action's entry, then "*"
  for (const k of Object.keys(table)) {
    if (k !== '*' && k !== action && args[k] === true) return table[k]
  }
  if (action !== undefined && Object.prototype.hasOwnProperty.call(table, action)) return table[action]
  return Object.prototype.hasOwnProperty.call(table, '*') ? table['*'] : undefined
}

function isWrite(route: Route, action: string | undefined): boolean {
  if (route.writes === true) return true
  return Array.isArray(route.writes) && action !== undefined && route.writes.includes(action)
}

// Which daemon serves this call (R3). A `both` verb goes to the hub for `scope: "global"`, or,
// when the verb has no `scope` parameter, when its non-null `hubActions` names the action
// (`rmx_canon` find: one synchronous hub call, not a store submit; q1).
export function tierOf(verb: string, args: Record<string, unknown>): 'store' | 'hub' {
  const route = ROUTES[verb]
  if (!route) throw new VerbArgsError(`no route for ${verb}: it is not in the generated verb table`)
  if (route.tier !== 'both') return route.tier
  if (args.scope === 'global') return 'hub'
  const action = typeof args.action === 'string' ? args.action : undefined
  if (!HAS_SCOPE.has(verb) && route.hubActions !== null && action !== undefined &&
      route.hubActions.includes(action)) return 'hub'
  return 'store'
}

export type Ctx = {
  sid: string; agentId?: string; key?: string; deadlineS?: number
  // 24.6 R1: the push's caller (`hook_event`, `prompt_id`), sent beside the agent id
  caller?: Record<string, unknown>
}

// The request's `caller`: the push fields (24.6 R1) and the subagent's id (24.5)
function callerOf(ctx: Ctx): Record<string, unknown> | undefined {
  const c = { ...(ctx.caller ?? {}), ...(ctx.agentId ? { agent_id: ctx.agentId } : {}) }
  return Object.keys(c).length > 0 ? c : undefined
}
export type Meta = { warnings: string[]; replayed: boolean }

async function target($: any, found: Found, tier: 'store' | 'hub', verb: string): Promise<Target> {
  return tier === 'hub' ? hubTarget() : storeTargetOf(found, verb)
}

function asError(type: unknown, message: unknown): Error {
  const Cls = typeof type === 'string' ? (ERROR_BY_TYPE as any)[type] : undefined
  if (Cls) return new Cls(String(message ?? ''))
  return new HostError(`${String(type)}: ${String(message ?? '')}`)
}

const firstLine = (s: unknown) => String(s ?? '').split('\n').find(l => l.trim() !== '')?.trim() ?? ''

// `rmx verb run` in the project (d5): the SAME host handler runs the verb in its own process.
// Its stdout is the host's body (`--json`), typed by `error.type` through `ERROR_BY_TYPE`, never
// by status: `NotConfirmed` and `VerbBusyError` both exit 3 and must stay apart. Only stdout that
// is not the host's JSON is read by exit code (R4). A process that cannot start, or is killed at
// its timeout, is `TransportBusy` (a write: not confirmed), never a hang (L480 (3)).
export async function spawnVerb($: any, found: Found, verb: string, args: Record<string, unknown>,
                         ctx: Ctx, meta: (m: Meta) => void): Promise<unknown> {
  const bin = found.rmxBin
  if (!bin) {
    const idPath = `${found.storeRoot}/identity.json`
    throw new VerbAbsentError(
      `the daemon for ${found.storeRoot} is not running and no rmx binary is known to start it: ` +
      `${idPath} names none (rmx_bin is null)` +
      (found.rmxBinError ? `; ${found.rmxBinError}` : '') + '; start the daemon with rmx')
  }
  const route = ROUTES[verb]
  const action = typeof args.action === 'string' ? args.action : undefined
  const write = isWrite(route, action)
  const own = typeof args.timeout === 'number' ? args.timeout : undefined
  const bound = own ?? declared(route.timeouts, action, args) ?? SPAWN_MAX_MS / 1000
  const timeoutMs = Math.max(1, Math.min(SPAWN_MAX_MS, Math.round(bound * 1000) + SPAWN_MARGIN_MS))
  const stdin = JSON.stringify({
    args,
    ...(callerOf(ctx) ? { caller: callerOf(ctx) } : {}),
    ...(ctx.key !== undefined ? { idempotency_key: ctx.key } : {}),
  })
  const argv = [bin, 'verb', 'run', verb, '--session', ctx.sid, '--json']
  let res: any
  try {
    res = await $.process.run(argv, { cwd: found.projectRoot ?? S.sessionRoot, stdin, timeoutMs })
  } catch (err) {
    throw new TransportBusy(
      `the daemon for ${found.storeRoot} is not running and ${bin} verb run ${verb} could not be ` +
      `run: ${errText(err)}` +
      (write ? ' — the write is not confirmed and may still complete' : ''))
  }
  let body: any
  try { body = JSON.parse(String(res?.stdout ?? '')) } catch { body = undefined }
  if (body && typeof body === 'object' && typeof body.ok === 'boolean') {
    if (body.ok === false) throw asError(body.error?.type, body.error?.message)
    meta({ warnings: Array.isArray(body.warnings) ? body.warnings : [], replayed: body.replayed === true })
    return body.result
  }
  const code = res?.exitCode
  if (typeof code !== 'number') {
    throw new TransportBusy(
      `${bin} verb run ${verb} ended with no exit status (killed at its ${timeoutMs} ms timeout?)` +
      (write ? ' — the write is not confirmed and may still complete' : ''))
  }
  const said = firstLine(res?.stderr) || firstLine(res?.stdout) || `exit ${code}`
  const truncated = res?.isStdoutTruncated ? ' (stdout was truncated)' : ''
  if (code === 2) throw new VerbArgsError(`${said}${truncated}`)
  if (code === 3) throw new VerbBusyError(`${said}${truncated}`)
  if (code === 4) throw new VerbAbsentError(`${said}${truncated}`)
  if (code === 5) throw new VerbError(`${said}${truncated}`)
  throw new HostError(`${bin} verb run ${verb} exited ${code}: ${said}${truncated}`)
}

// One call to the daemon that serves it, the spawn when THIS store's socket is absent (d5).
async function dispatch($: any, found: Found, verb: string, args: Record<string, unknown>,
                        ctx: Ctx, meta: (m: Meta) => void): Promise<unknown> {
  const tier = tierOf(verb, args)
  const t = await target($, found, tier, verb)
  const caller = callerOf(ctx)
  try {
    return await callVerb($, t, verb, args, {
      session: ctx.sid, caller, deadlineS: ctx.deadlineS, idempotencyKey: ctx.key,
      onMeta: m => meta({ warnings: m.warnings, replayed: m.replayed }),
    })
  } catch (err) {
    if (err instanceof TransportAbsent && tier === 'store') {
      return spawnVerb($, found, verb, args, ctx, meta)
    }
    throw err
  }
}

export type ToolAnswer = { result: string; isError?: true }

// A model tool call (R3): the answer is a string (d4), the envelope's warnings follow the JSON
// and each is also one transcript line (q3 (a)). `e` is the engine's event: the tool's own
// arguments sit beside `tool`, `tool_use_id` and `agentId`.
export async function serveToolCall($: any, e: Record<string, any>): Promise<ToolAnswer> {
  const sid = await currentSession($)
  const verb = verbOfTool(String(e.tool))
  const args: Record<string, any> = { ...e }
  delete args.tool
  delete args.tool_use_id
  delete args.agentId
  const route = ROUTES[verb]
  if (!route) throw new VerbArgsError(`no route for ${verb}: it is not in the generated verb table`)

  let found = S.found
  const named = typeof args.project === 'string' && args.project !== '' ||
                typeof args.root === 'string' && args.root !== ''
  if (named) {
    // a `project` / `root` naming a store re-runs discovery for it and targets ITS socket; the
    // host refuses the argument on any socket but its own store's, so it is consumed here
    found = await discoverOther($, args, sid)
    if (!found) {
      throw new VerbArgsError(`no registered store matches ${JSON.stringify(args.project ?? args.root)}`)
    }
    if (tierOf(verb, args) !== 'hub') { delete args.project; delete args.root }
  }
  if (!found) throw new VerbAbsentError('no store for this session: rmx has nothing to call')

  const action = typeof args.action === 'string' ? args.action : undefined
  const write = isWrite(route, action)
  const ctx: Ctx = {
    sid, agentId: typeof e.agentId === 'string' ? e.agentId : undefined,
    deadlineS: typeof args.timeout === 'number' ? args.timeout : undefined,
    key: write ? writeKey(verb, args, sid, Number(await $.clock.now())) : undefined,
  }
  const warnings: string[] = []
  let replayed = false
  try {
    const result = await dispatch($, found, verb, args, ctx, m => {
      warnings.push(...m.warnings)
      replayed = replayed || m.replayed
    })
    for (const w of warnings) await say($, `rmx: ${verb}: warning: ${w}`)
    if (replayed) await say($, `rmx: ${verb}: the host answered an earlier run of this request (same key)`)
    const json = JSON.stringify(result === undefined ? null : result)
    return { result: warnings.length > 0 ? `${json}\n\nwarnings:\n${warnings.map(w => `- ${w}`).join('\n')}` : json }
  } catch (err) {
    if (err instanceof TransportAbsent && named) forgetOther(found)
    throw err
  }
}

// The one call 24.6's observe and sync writes make (R8): the same routing as a model call, and
// when the daemon was absent AND the spawn could not deliver it (or the host was busy, or could
// not confirm), the write is queued in the outbox under a key and replayed later. A write the host
// REFUSED (bad args, schema skew) is not queued: it cannot succeed on a retry, so it throws.
export async function engineWrite($: any, verb: string, args: Record<string, unknown>,
                                  opts: { agentId?: string } = {}): Promise<{ queued: boolean; key: string; result?: unknown }> {
  const sid = await currentSession($)
  const ts = Number(await $.clock.now())
  const key = writeKey(verb, args, sid, ts)
  const found = S.found
  if (!found) throw new VerbAbsentError('no store for this session: the write has nowhere to go')
  const warnings: string[] = []
  try {
    const result = await dispatch($, found, verb, args, { sid, agentId: opts.agentId, key },
                                  m => warnings.push(...m.warnings))
    for (const w of warnings) await say($, `rmx: ${verb}: warning: ${w}`)
    return { queued: false, key, result }
  } catch (err) {
    const retryable = err instanceof TransportAbsent || err instanceof TransportBusy ||
                      err instanceof VerbBusyError || err instanceof VerbAbsentError
    if (!retryable) throw err
    await enqueue($, { key, verb, args: args as Record<string, unknown>, session: sid, ts,
                       store: found.storeRoot,
                       ...(opts.agentId ? { agentId: opts.agentId } : {}) })
    return { queued: true, key }
  }
}

// 24.6 R1 (rev-table row 25): an ENGINE READ, beside `engineWrite`: the prompt's scan, recall and
// curator line, sent with the push's `caller` (`hook_event`, `prompt_id`) and the generated
// `deadlineS`, routed like a model call (the spawn when this store's socket is absent). It is
// never queued: a read that did not answer is the caller's failed part, said as one line.
// The envelope's warnings are transcript lines (24.5 d4).
export async function engineRead($: any, verb: string, args: Record<string, unknown>,
                                 opts: { caller?: Record<string, unknown>; deadlineS?: number;
                                         agentId?: string } = {}): Promise<unknown> {
  const sid = await currentSession($)
  const found = S.found
  if (!found) throw new VerbAbsentError('no store for this session: rmx has nothing to call')
  const warnings: string[] = []
  const result = await dispatch($, found, verb, args,
                                { sid, agentId: opts.agentId, caller: opts.caller,
                                  deadlineS: opts.deadlineS },
                                m => warnings.push(...m.warnings))
  for (const w of warnings) await say($, `rmx: ${verb}: warning: ${w}`)
  return result
}
