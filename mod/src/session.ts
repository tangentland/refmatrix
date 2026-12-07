// The mod's process-scoped state and the small helpers every module shares (task 24.5 R1, R16).
//
// One `S` per loaded module: `register` resets it, `session.start` fills it, hooks and the health
// tick read it. NOTHING here is a system of record (d7): the store and the GMD memory files stay
// authoritative, and `$.state` is a projection the tick re-seeds after a `/clear` wipe (d17).
import type { Target } from './generated/client.ts'
import { TransportUndialable } from './generated/errors.ts'

export const PLUGIN = 'rmx'
export const TOOL_PREFIX = `mcp__${PLUGIN}__`

export type Options = {
  health_interval_s: number
  status_line: 'full' | 'compact' | 'off'
  outbox_max_entries: number
  // task-6d D10: the bus wake, and the channel patterns that wake the main loop (`{store}` is
  // this project's store name; '' for addressed mail and replies only)
  bus_wake: 'on' | 'off'
  wake_channels: string
}
export const DEFAULT_OPTIONS: Options = { health_interval_s: 15, status_line: 'full',
                                          outbox_max_entries: 2000, bus_wake: 'on',
                                          wake_channels: 'proj:{store}:*' }

export type Found = {
  source: 'env' | 'hub' | 'walk'
  storeRoot: string
  projectRoot: string | null
  storeName: string
  httpSocket: string | null
  httpError: string | null
  identity: Record<string, any> | null
  state: string | null
  rmxBin: string | null
  rmxBinError: string | null
  hubVersion: string | null
}

export type Live = 'up' | 'busy' | 'absent' | 'unknown'

export type Focus = { session: string; subject: string | null; top: string[]; updated: string;
                      promptSeq: number }

export type Health = {
  store: string
  state: Live
  pid: number | null
  version: string | null
  modVersion: string
  skew: string | null
  schemaSkipped: string[]
  queueDepth: number | null
  outbox: number
  lastFastExit: string | null
  crashes5m: number
  hub: 'up' | 'down' | 'unknown'
  httpError: string | null
  failures: number
}

function fresh() {
  return {
    options: { ...DEFAULT_OPTIONS } as Options,
    // bumped by every `register` and every `session.end` that stops the timers: a callback of an
    // older epoch returns at once, so a timer the engine could not cancel fires nothing
    epoch: 0,
    active: false,
    ticking: false,
    sessionRoot: '' as string,
    sid: undefined as string | undefined,
    needReseed: false,
    found: null as Found | null,
    hubSock: '' as string,
    hub: 'unknown' as 'up' | 'down' | 'unknown',
    hubVersion: null as string | null,
    registered: new Set<string>(),
    // task 24.7 d8, q5: this copy's plugin id, learned at `tool.describe` (copy.ts)
    provenance: 'unknown' as string,
    collision: false,
    schemaSkipped: [] as string[],
    drift: [] as string[],
    live: 'unknown' as Live,
    pid: null as number | null,
    gracefulPids: new Set<number>(),
    pidChanges: [] as number[],
    crashLoop: false,
    crashes5m: 0,
    lastFastExit: null as string | null,
    lastSkewKey: '',
    lastHttpToast: '',
    queueDepth: null as number | null,
    outbox: 0,
    skew: null as string | null,
    hubSkew: null as string | null,
    focusSubject: null as string | null,
    hookFlags: {} as Record<string, unknown>,
    // 24.6 d9, q7: the classes the project records in `mod_guard`, the ONLY ones the mod works
    modClasses: [] as string[],
    // 24.6 R6: failures counted into `rmx.health.failures` (a rules failure allows, counted)
    failures: 0,
    // 24.6: the latest problem each leg said, shown on the status line until it clears
    notes: new Map<string, string>(),
    // 24.6 R1: the prompt counter when `rmx.focus` cannot be read or written
    promptLocal: { sid: '', n: 0 },
    statusOverride: null as string | null,
    cancels: [] as any[],
    others: new Map<string, Found>(),
  }
}

export const S = fresh()

export function resetModule(options: Partial<Options> | undefined): void {
  const next = fresh()
  next.epoch = S.epoch + 1
  Object.assign(S, next)
  S.options = normaliseOptions(options)
}

export function normaliseOptions(raw: Partial<Options> | undefined): Options {
  const o = { ...DEFAULT_OPTIONS }
  const n = (v: unknown, d: number) => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : d)
  o.health_interval_s = n(raw?.health_interval_s, DEFAULT_OPTIONS.health_interval_s)
  o.outbox_max_entries = Math.floor(n(raw?.outbox_max_entries, DEFAULT_OPTIONS.outbox_max_entries))
  const sl = raw?.status_line
  o.status_line = sl === 'compact' || sl === 'off' || sl === 'full' ? sl : 'full'
  const bw: unknown = raw?.bus_wake
  o.bus_wake = bw === 'off' || bw === false ? 'off' : 'on'
  const wc: unknown = raw?.wake_channels
  o.wake_channels = typeof wc === 'string' ? wc : DEFAULT_OPTIONS.wake_channels
  return o
}

// `<Type>: <message>`: the text of a tool error and of a transcript line (an engine rejection
// that is not an Error is read as `String(e)`, R1 / L480 (6))
export function errText(err: unknown): string {
  if (err instanceof Error) return `${err.name}: ${err.message}`
  const e = err as any
  if (e && typeof e === 'object' && typeof e.message === 'string') {
    return `${String(e.name ?? 'Error')}: ${e.message}`
  }
  return String(err)
}

// One transcript + debug-log line (G6). A failing log sink has no further channel to report to.
export async function say($: any, line: string): Promise<void> {
  try { await $.ui.log(line) } catch { /* the sink itself failed: nothing beneath it to tell */ }
}

export async function toast($: any, text: string): Promise<void> {
  try { await $.ui.toast(text) } catch (err) { await say($, `rmx: ui.toast failed: ${errText(err)}`) }
}

// The session id, read per call (d1). A change since the last read is a `/clear` (or a new
// session in this process): per-session module state is reset and the tick re-seeds `$.state`
// from the store (R16, d17). Tools registered and queued outbox entries are NOT per-session.
export async function currentSession($: any): Promise<string> {
  const sid = String(await $.session.id())
  if (S.sid !== undefined && S.sid !== sid) {
    S.needReseed = true
    S.focusSubject = null
  }
  S.sid = sid
  return sid
}

export const hubTarget = (): Target => ({ socketPath: S.hubSock, tier: 'hub' })

// Amendment A1 (re-probe row 21, Claude Code 2.1.337): a socket path too long for AF_UNIX no
// longer rejects with ENAMETOOLONG; the engine answers ENOENT, which the twin reads as ABSENT and
// the mod would spawn. So the length is checked BEFORE any fetch: `httpsock.SUN_PATH_MAX` is 104
// bytes and the daemon never binds a path of that length or more. The classifier's ENAMETOOLONG
// mapping stays as it is.
export const SUN_PATH_MAX = 104

export function utf8Bytes(text: string): number {
  let n = 0
  for (const ch of text) {
    const c = ch.codePointAt(0)!
    n += c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4
  }
  return n
}

export function storeTargetOf(f: Found, op: string): Target {
  if (!f.httpSocket) {
    // never reached by a spawn: an undialable store is the typed error (d5)
    const why = f.httpError ?? 'no HTTP socket in its identity.json'
    throw new TransportUndialable(`the store's HTTP socket is not served: ${why}`)
  }
  if (utf8Bytes(f.httpSocket) >= SUN_PATH_MAX) {
    throw new TransportUndialable(
      `cannot dial the daemon for ${f.httpSocket}: its socket path is too long for AF_UNIX ` +
      `(macOS limit ~${SUN_PATH_MAX} bytes); ${op} was not sent — use a shorter store root`)
  }
  return { socketPath: f.httpSocket, tier: 'store' }
}
