// The `session.start` handshake (task 24.5 R2) and the `session.end` hook (R1, d1).
//
//  (0) FIRST, before any await: the stand-down marker of 24.6 d8 (`RMX_MOD_LIVE`, `RMX_MOD_EVENTS`,
//      EMPTY here: the recorded classes are read at (i)) and its own 10 s timer;
//  (a) the session root; (b) discovery (d2); (c) the store's identity; (d) compare its per-verb
//  schema hashes with this build's (d3); (e) `await $.tool.register` for each passing model tool,
//  so they are listed by turn one; (f) write `health`; (g) start the health tick; (h) replay the
//  outbox; (i) read the project's recorded hook flags and its prefilter sidecar, and publish the
//  recorded stand-down classes as `RMX_MOD_EVENTS` (24.6 R7); (j) start the bus wake (task-6d
//  D10) when `bus_wake` is on.
// Each failed step is a transcript line naming it and the handshake goes on to the next.
import { TOOLS, VERB_HASHES } from './generated/verbs.ts'
import { discoverSession } from './discovery.ts'
import {
  lookHub, markerTimer, noteHttpError, noteSkew, reseedFocus, skippedTools, startTimers, stopTimers,
  epochSeconds,
} from './health.ts'
import { replay } from './outbox.ts'
import { loadProjectHooks } from './sidecar.ts'
import { loadClasses, publishClasses } from './standdown.ts'
import { S, currentSession, errText, say } from './session.ts'
import { clearHealth, drawStatus, publishHealth } from './status.ts'
import { startWake } from './wake.ts'

async function step<T>($: any, name: string, fn: () => Promise<T>): Promise<T | undefined> {
  try {
    return await fn()
  } catch (err) {
    await say($, `rmx: session.start: ${name}: ${errText(err)}`)
    return undefined
  }
}

async function registerTools($: any, names: string[]): Promise<void> {
  let failed = 0
  for (const name of names) {
    const spec = TOOLS.find(t => t.name === name)!
    try {
      await $.tool.register({ name: spec.name, description: spec.description,
                              inputSchema: spec.inputSchema, isDeferred: spec.isDeferred })
      S.registered.add(`mcp__rmx__${name}`)
    } catch (err) {
      const text = errText(err)
      if (/MCP server/i.test(text)) {
        // R11: a session with an MCP server of this plugin's name refuses the registration; the
        // rest of the handshake goes on and `mcp__rmx__*` calls pass through to that server
        S.collision = true
        await say($, `rmx: session.start: tool.register: ${text}`)
        return
      }
      failed += 1
      if (failed <= 3) await say($, `rmx: session.start: tool.register ${name}: ${text}`)
    }
  }
  if (failed > 3) await say($, `rmx: session.start: tool.register failed for ${failed} tools in all`)
}

export async function handshake($: any): Promise<void> {
  // (0) before any await: the marker, its timer
  S.active = true
  const marks = [$.env.set('RMX_MOD_LIVE', epochSeconds()), $.env.set('RMX_MOD_EVENTS', '')]
  const timer = markerTimer($)
  for (const [i, r] of (await Promise.allSettled([...marks, timer])).entries()) {
    if (r.status === 'rejected') {
      await say($, `rmx: session.start: stand-down marker step ${i + 1}: ${errText(r.reason)}`)
    }
  }
  S.registered = new Set()
  S.modClasses = []
  S.collision = false
  S.schemaSkipped = []
  S.lastSkewKey = ''
  S.statusOverride = null

  const sid = (await step($, 'session id', () => currentSession($))) ?? ''
  const root = await step($, 'session root', async () => String(await $.session.root()))
  S.sessionRoot = root ?? ''
  if (root === undefined) return

  const d = await step($, 'discovery', () => discoverSession($, root, sid))
  S.found = d?.found ?? null
  if (!S.found) {
    S.live = 'unknown'
    await drawStatus($, 'rmx: no store here')
    return
  }
  const f = S.found
  S.hub = d!.hub

  if (f.identity === null) {
    // q7: no identity.json, nothing to compare, so no tools; the daemon has never run here
    S.live = f.state === 'busy' ? 'busy' : 'absent'
    await drawStatus($, `rmx ${f.storeName} ○absent | no identity.json in ${f.storeRoot}; ` +
                        'start the daemon (rmx daemon start), then restart the session')
    await say($, `rmx: session.start: ${f.storeRoot}/identity.json is absent: no tools are registered`)
    return
  }

  S.live = f.state === 'up' ? 'up' : f.state === 'busy' ? 'busy' : f.state === 'absent' ? 'absent' : 'unknown'
  S.pid = typeof f.identity.pid === 'number' ? f.identity.pid : null
  if (typeof f.identity.stopped_at === 'string' && S.pid !== null) S.gracefulPids.add(S.pid)
  S.schemaSkipped = skippedTools(f.identity.verb_hashes)
  const ok = TOOLS.map(t => t.name).filter(n => !S.schemaSkipped.includes(n))
  await step($, 'tool registration', () => registerTools($, ok))
  await step($, 'skew check', async () => {
    await noteSkew($, (f.identity!.version as string) ?? null, [])
    await noteHttpError($, f.httpError)
  })

  // (f) health from what discovery answered; the first look at the live store is the first tick
  await step($, 'health', async () => {
    await lookHub($, sid)
    await publishHealth($)
    await reseedFocus($)
  })
  await step($, 'health tick', () => startTimers($))
  await step($, 'outbox replay', () => replay($))
  await step($, 'project hooks', () => loadProjectHooks($, f.projectRoot ?? S.sessionRoot))
  // 24.6 R7, q7: the recorded `mod_guard` classes are the ones the mod works, and the list the
  // shell's guard reads (`RMX_MOD_EVENTS`, empty until now)
  await step($, 'stand-down classes', async () => {
    await loadClasses($)
    await publishClasses($)
  })
  // (j) task-6d D10: the bus wake's 1 s tick, on the health timers' epoch
  await step($, 'bus wake', () => startWake($))
}

// `session.end`: reason `clear` keeps everything running (the new session's id is read on the next
// tick or hook, R16); any other reason stops the timers and clears `health`.
export async function onSessionEnd($: any, reason: unknown): Promise<void> {
  if (reason === 'clear') return
  await stopTimers($)
  try {
    await clearHealth($)
  } catch (err) {
    await say($, `rmx: session.end: could not clear rmx.health: ${errText(err)}`)
  }
}
