// The health tick and the `$.state` seeds (task 24.5 R6, R15, R16; d17).
//
// Every `health_interval_s` (default 15 s) the tick asks the store for its identity
// (`rmx_store_identity`, or `identity.json` when the socket is absent) and the hub for its queues
// (`rmx_queues`), derives the store's state, a fast exit (a pid change whose old record never
// carried `stopped_at`), a crash loop (3 pid changes in 5 minutes), version and schema skew and an
// HTTP socket the daemon could not bind, raises each as a toast ONCE per change, writes
// `rmx.health` and redraws the status line, then replays the outbox when the daemon is up. No hook
// sleeps (R15): the tick is a `$.clock.every` timer.
import { callVerb } from './copy.ts'
import { TransportAbsent, TransportBusy } from './generated/errors.ts'
import { TOOLS, VERB_HASHES } from './generated/verbs.ts'
import { readIdentityFile } from './discovery.ts'
import { replay } from './outbox.ts'
import {
  S, currentSession, errText, hubTarget, say, storeTargetOf, toast,
} from './session.ts'
import type { Focus, Live } from './session.ts'
import { focusIsCurrent, publishHealth, writeFocus } from './status.ts'
import { MOD_VERSION } from './version.ts'

const CRASH_WINDOW_MS = 300_000
const CRASH_COUNT = 3
const MARKER_EVERY_MS = 10_000

export const epochSeconds = () => String(Math.floor(Date.now() / 1000))

// The tools whose verb hash differs from the store's recorded one: not registered at the
// handshake (d3), and a 409 `SchemaMismatch` for any a tick finds changed since.
export function skippedTools(hashes: Record<string, string> | null | undefined): string[] {
  const rec = hashes ?? {}
  return TOOLS.map(t => t.name).filter(n => VERB_HASHES[`rmx_${n}`] !== rec[`rmx_${n}`])
}

// Say a skew once per change (R6): the key is the versions plus the not-served set. `skipped` is
// what the handshake did not register; `drift` is a registered tool whose hash the store no longer
// carries (a restart on another build): both are "not served" on the status line.
export async function noteSkew($: any, version: string | null, drift: string[]): Promise<void> {
  S.drift = drift
  const unserved = [...new Set([...S.schemaSkipped, ...drift])]
  S.skew = version && version !== MOD_VERSION ? `v${version}≠v${MOD_VERSION}` : null
  S.hubSkew = S.hubVersion && S.hubVersion !== MOD_VERSION ? `hub v${S.hubVersion}≠v${MOD_VERSION}` : null
  const key = `${version}|${S.hubVersion}|${unserved.join(',')}`
  if (key === S.lastSkewKey) return
  S.lastSkewKey = key
  const parts: string[] = []
  if (S.skew) parts.push(`the store runs v${version}, this mod v${MOD_VERSION}`)
  if (S.hubSkew) parts.push(`the hub runs v${S.hubVersion}`)
  if (unserved.length > 0) {
    parts.push(`${unserved.length} tool${unserved.length === 1 ? '' : 's'} not served, their schema ` +
               `differs from the store's: ${unserved.join(', ')}`)
  }
  if (parts.length > 0) await toast($, `rmx: ${parts.join('; ')}`)
}

export async function noteHttpError($: any, err: string | null): Promise<void> {
  if (!err || err === S.lastHttpToast) return
  S.lastHttpToast = err
  await toast($, `rmx: the store's HTTP socket is not served: ${err}`)
}

// The hub's `rmx_queues`: its reachability and this store's stale-file depth.
export async function lookHub($: any, sid: string): Promise<void> {
  const f = S.found
  try {
    const q: any = await callVerb($, hubTarget(), 'rmx_queues', {}, { session: sid })
    S.hub = 'up'
    const mine = (q?.queues ?? []).find((x: any) => x?.root === f?.storeRoot)
    S.queueDepth = typeof mine?.stale_files === 'number' ? mine.stale_files : null
  } catch (err) {
    S.hub = 'down'
    if (!(err instanceof TransportAbsent || err instanceof TransportBusy)) {
      await say($, `rmx: health: rmx_queues: ${errText(err)}`)
    }
  }
}

// One look at the store and the hub; updates the module state, the toasts, `rmx.health` and the
// status line. Never throws: a failed look is a said line and a state of `busy` or `absent`.
export async function refresh($: any): Promise<void> {
  const f = S.found
  if (!f) return
  const sid = await currentSession($)

  let live: Live = 'unknown'
  let rec: Record<string, any> | null = null
  if (f.httpSocket) {
    try {
      const r: any = await callVerb($, storeTargetOf(f, 'rmx_store_identity'), 'rmx_store_identity', {}, { session: sid })
      rec = r
      live = r?.live?.up ? 'up' : r?.live?.busy ? 'busy' : 'absent'
    } catch (err) {
      if (err instanceof TransportAbsent) {
        live = 'absent'
        rec = await readIdentityFile($, f.storeRoot)
      } else if (err instanceof TransportBusy) {
        live = 'busy'
      } else {
        live = 'busy'
        await say($, `rmx: health: rmx_store_identity: ${errText(err)}`)
      }
    }
  } else {
    live = f.state === 'busy' ? 'busy' : 'unknown'
    rec = await readIdentityFile($, f.storeRoot)
  }
  S.live = live

  if (rec) {
    f.identity = { ...f.identity, ...rec }
    await trackPid($, rec)
    const drift = skippedTools(rec.verb_hashes).filter(n => S.registered.has(`mcp__rmx__${n}`))
    await noteSkew($, rec.version ?? null, drift)
    const httpError = (rec.http_error as string | null | undefined) ?? null
    f.httpError = httpError
    if (httpError) f.httpSocket = null
    await noteHttpError($, httpError)
  }

  await lookHub($, sid)
  await publishHealth($)
}

// A pid change without `stopped_at` on the old record is a fast exit; three in five minutes a
// crash loop (R6). A graceful stop (the old pid's record carried `stopped_at`) is neither toasted
// as a fast exit nor forgotten: it still counts as a restart for the loop count.
async function trackPid($: any, rec: Record<string, any>): Promise<void> {
  const pid = typeof rec.pid === 'number' ? rec.pid : null
  if (typeof rec.stopped_at === 'string' && pid !== null) S.gracefulPids.add(pid)
  if (pid === null) return
  if (S.pid !== null && pid !== S.pid) {
    const now = Number(await $.clock.now())
    S.pidChanges = [...S.pidChanges.filter(t => now - t < CRASH_WINDOW_MS), now]
    if (!S.gracefulPids.has(S.pid)) {
      S.lastFastExit = new Date(now).toISOString()
      await toast($, `rmx: fast exit: the daemon for ${S.found?.storeName ?? 'the store'} restarted, pid ` +
                     `${S.pid} → ${pid}, with no clean stop recorded`)
    }
    if (S.pidChanges.length >= CRASH_COUNT && !S.crashLoop) {
      S.crashLoop = true
      await toast($, `rmx: the daemon for ${S.found?.storeName ?? 'the store'} is in a crash loop: ` +
                     `${S.pidChanges.length} restarts in 5 minutes`)
    }
  }
  if (S.pidChanges.length > 0) {
    const now = Number(await $.clock.now())
    S.pidChanges = S.pidChanges.filter(t => now - t < CRASH_WINDOW_MS)
    if (S.pidChanges.length < CRASH_COUNT) S.crashLoop = false
  }
  S.crashes5m = S.pidChanges.length
  S.pid = pid
}

// `rmx.focus` from the store: the session's subject and its top graph nodes (the store is the
// truth, d7; this is a projection, so re-seeding loses nothing, d17).
export async function reseedFocus($: any): Promise<void> {
  const f = S.found
  if (!f) return
  const sid = await currentSession($)
  let subject: string | null = null
  let top: string[] = []
  if (S.live === 'up' && f.httpSocket) {
    try {
      const t = storeTargetOf(f, 'rmx_focus')
      const s: any = await callVerb($, t, 'rmx_focus', { action: 'subject' }, { session: sid })
      subject = typeof s?.subject === 'string' && s.subject ? s.subject : null
      const c: any = await callVerb($, t, 'rmx_focus', { action: 'context', top: 5 }, { session: sid })
      top = (c?.graph?.nodes ?? []).map((n: any) => String(n?.name ?? '')).filter(Boolean).slice(0, 5)
    } catch (err) {
      await say($, `rmx: health: rmx_focus: ${errText(err)}`)
    }
  }
  S.focusSubject = subject
  // the prompt count of THIS session survives a re-seed (24.6 R1: a `prompt_id` is never reused)
  const cur = await $.state.get({ plugin: 'rmx', key: 'focus' }).catch(() => undefined)
  const seq = cur?.value?.session === sid && typeof cur?.value?.promptSeq === 'number'
    ? cur.value.promptSeq : 0
  const focus: Focus = { session: sid, subject, top, updated: new Date().toISOString(), promptSeq: seq }
  await writeFocus($, focus)
  S.needReseed = false
}

export async function tick($: any, epoch: number): Promise<void> {
  if (epoch !== S.epoch || !S.active || S.ticking) return
  S.ticking = true
  try {
    await refresh($)
    const sid = await currentSession($)
    if (S.needReseed || !(await focusIsCurrent($, sid))) {
      await reseedFocus($)
      await publishHealth($)
    }
    if (S.live === 'up') await replay($)
  } catch (err) {
    await say($, `rmx: health tick: ${errText(err)}`)
  } finally {
    S.ticking = false
  }
}

// `$.clock.every` outlives the dispatch (R15). A cancel handle is kept when the engine returns
// one, but a callback of an older epoch also returns at once, so a timer that cannot be cancelled
// fires nothing after `session.end`. Exported for the bus wake's 1 s tick (task-6d D10), which
// `stopTimers` stops with the rest.
export async function every($: any, ms: number, fn: () => Promise<void>): Promise<void> {
  const epoch = S.epoch
  const handle = await $.clock.every(ms, async () => {
    if (epoch !== S.epoch || !S.active) return
    await fn()
  })
  S.cancels.push(handle)
}

export async function startTimers($: any): Promise<void> {
  const epoch = S.epoch
  await every($, Math.round(S.options.health_interval_s * 1000), () => tick($, epoch))
}

// R2 (0): the stand-down marker's own timer. 24.6 d8's shell entries read `RMX_MOD_LIVE` (epoch
// seconds) and stand down while it is under 45 s old and `RMX_MOD_EVENTS` lists their class;
// this keeps both fresh across a `/clear` (d8: refreshed every 10 s).
export function markerTimer($: any): Promise<void> {
  return every($, MARKER_EVERY_MS, async () => {
    try {
      await $.env.set('RMX_MOD_LIVE', epochSeconds())
      await $.env.set('RMX_MOD_EVENTS', S.modClasses.join(','))
    } catch (err) {
      await say($, `rmx: stand-down marker could not be set: ${errText(err)}`)
    }
  })
}

// `session.end`: the timers stop for every reason but `clear` (d1: a `/clear` ends the session
// with no new `session.start`, so stopping them there would stop them for the rest of the process).
export async function stopTimers($: any): Promise<void> {
  S.active = false
  S.epoch += 1
  const handles = S.cancels
  S.cancels = []
  for (const h of handles) {
    try {
      if (typeof h === 'function') await h()
      else if (typeof h?.cancel === 'function') await h.cancel()
    } catch (err) {
      await say($, `rmx: a timer could not be cancelled: ${errText(err)}`)
    }
  }
}
