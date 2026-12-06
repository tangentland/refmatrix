// The outbox (task 24.5 R8, d9-d11): ENGINE-surface writes (24.6's observe events, sync
// enqueues) that could not be delivered, held in `$.store` `outbox` and replayed in order with
// the idempotency key they were first sent under, so delivery is at-least-once and the host's
// apply is at-most-once (24.2 d10). A model tool's write is never queued: the model is told.
//
// Nothing is dropped silently: an overflow drop, an entry too old to send and a terminal
// `NotConfirmed` each raise a toast AND a transcript line, and the status line counts what is
// queued (`outbox:N`).
import { callVerb } from './copy.ts'
import {
  InFlight, NotConfirmed, TransportAbsent, TransportBusy, TransportUndialable, VerbBusyError,
} from './generated/errors.ts'
import { S, errText, say, storeTargetOf, toast } from './session.ts'
import { publishHealth } from './status.ts'

const KEY = 'outbox'
const MAX_AGE_MS = 3 * 86_400_000          // the host keeps a key 7 days; an entry is sent for 3
const MAX_BYTES = 3_500_000                // `$.store` holds 4 MiB per plugin in all

export type Entry = {
  key: string
  verb: string
  args: Record<string, unknown>
  session: string
  ts: number
  agentId?: string
  // the store the write was first aimed at (0920-B2): `$.store` is one file per plugin, shared by
  // every project's session, so an entry is replayed only by a session of its own store. An entry
  // from before this field has none and is read as the current store's, as it was sent then.
  store?: string
}

// ---- sha256 (the key is `sha256(verb, args, session, first-attempt ts)`, d10) -------------------

const K = [
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]

function utf8(text: string): number[] {
  const out: number[] = []
  for (const ch of text) {
    const c = ch.codePointAt(0)!
    if (c < 0x80) out.push(c)
    else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 63))
    else if (c < 0x10000) out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63))
    else out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 63), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63))
  }
  return out
}

export function sha256Hex(text: string): string {
  const bytes = utf8(text)
  const bitLen = bytes.length * 8
  bytes.push(0x80)
  while (bytes.length % 64 !== 56) bytes.push(0)
  const hi = Math.floor(bitLen / 0x100000000)
  const lo = bitLen >>> 0
  bytes.push((hi >>> 24) & 255, (hi >>> 16) & 255, (hi >>> 8) & 255, hi & 255,
             (lo >>> 24) & 255, (lo >>> 16) & 255, (lo >>> 8) & 255, lo & 255)
  const h = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
             0x5be0cd19]
  const w = new Array<number>(64)
  const rotr = (x: number, n: number) => (x >>> n) | (x << (32 - n))
  for (let off = 0; off < bytes.length; off += 64) {
    for (let i = 0; i < 16; i++) {
      w[i] = (bytes[off + 4 * i] << 24) | (bytes[off + 4 * i + 1] << 16) |
             (bytes[off + 4 * i + 2] << 8) | bytes[off + 4 * i + 3]
    }
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3)
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10)
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0
    }
    let [a, b, c, d, e, f, g, hh] = h
    for (let i = 0; i < 64; i++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)
      const ch = (e & f) ^ (~e & g)
      const t1 = (hh + S1 + ch + K[i] + w[i]) | 0
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)
      const maj = (a & b) ^ (a & c) ^ (b & c)
      const t2 = (S0 + maj) | 0
      hh = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0
    }
    h[0] = (h[0] + a) | 0; h[1] = (h[1] + b) | 0; h[2] = (h[2] + c) | 0; h[3] = (h[3] + d) | 0
    h[4] = (h[4] + e) | 0; h[5] = (h[5] + f) | 0; h[6] = (h[6] + g) | 0; h[7] = (h[7] + hh) | 0
  }
  return h.map(x => (x >>> 0).toString(16).padStart(8, '0')).join('')
}

// The idempotency key of one logical write (d10): the same write always gets the same key, and a
// later identical write (another first-attempt time) another one.
export function writeKey(verb: string, args: unknown, session: string, ts: number): string {
  return sha256Hex(JSON.stringify([verb, args, session, ts]))
}

// ---- the queue ---------------------------------------------------------------------------------

const CAS_TRIES = 16                       // sessions racing on `outbox`: each retry is one lost race

type Versioned = { list: Entry[]; version: number }

async function loadVersioned($: any): Promise<Versioned> {
  const cur = await $.store.get(KEY, { isVersioned: true })
  const raw = cur?.value
  const version = Number(cur?.version ?? 0)
  if (raw === undefined || raw === null) return { list: [], version }
  if (!Array.isArray(raw)) {
    throw new Error(`$.store ${KEY} holds ${typeof raw}, not a list: the queue cannot be read`)
  }
  return { list: raw as Entry[], version }
}

async function load($: any): Promise<Entry[]> {
  return (await loadVersioned($)).list
}

// Is the entry this session's store's to send? (0920-B2; an entry with no store is the old shape)
function mineOf(list: Entry[]): Entry[] {
  const store = S.found?.storeRoot
  return list.filter(e => e.store === undefined || e.store === store)
}

// Every load-modify-save of the outbox (0920-B2, A1 of green-0920o): read the list with its
// version, apply `change` to it, save with `ifVersion`, and on a lost race read again and
// re-apply, so a write of another session's is never overwritten. `change` is pure over the list
// it is given (it runs again on a retry) and returns the new list.
async function update($: any, change: (list: Entry[]) => Entry[]): Promise<Entry[]> {
  for (let i = 0; i < CAS_TRIES; i++) {
    const cur = await loadVersioned($)
    const next = change(cur.list.slice())
    const res = await $.store.set(KEY, next, { ifVersion: cur.version })
    if (res?.isSet !== false) {
      S.outbox = mineOf(next).length
      return next
    }
  }
  throw new Error(`$.store ${KEY}: ${CAS_TRIES} writes lost the version race; the queue was not saved`)
}

export async function count($: any): Promise<number> {
  const n = mineOf(await load($)).length
  S.outbox = n
  return n
}

async function dropNotice($: any, why: string, e: Entry): Promise<void> {
  const text = `rmx: outbox: ${why}: ${e.verb} (${e.key.slice(0, 12)}) was dropped`
  await toast($, text)
  await say($, text)
}

// Queue one undelivered engine write under `key` (R8). Past `outbox_max_entries`, or past what
// `$.store` can hold, the OLDEST entries are dropped and each drop is loud (d11).
export async function enqueue($: any, entry: Entry): Promise<void> {
  const dropped: Entry[] = []
  const list = await update($, cur => {
    dropped.length = 0                          // a retry re-derives the drops from the fresh list
    cur.push(entry)
    const tooBig = () => JSON.stringify(cur).length > MAX_BYTES
    while (cur.length > 1 && (cur.length > S.options.outbox_max_entries || tooBig())) {
      dropped.push(cur.shift()!)
    }
    return cur
  })
  for (const e of dropped) await dropNotice($, 'the outbox is full', e)
  await say($, `rmx: ${entry.verb} was not delivered; queued in the outbox as ${entry.key.slice(0, 12)} ` +
               `(${list.length} waiting)`)
  await publishHealth($)
}

// One FIFO replay pass (d10), run at `session.start` and on a health tick that sees the daemon up.
// It sends only THIS store's entries (0920-B2): another store's wait for a session of theirs.
// An entry too old is dropped unsent; a `NotConfirmed` answer is terminal (dropped, the pass goes
// on); a busy, in-flight or unreachable answer stops the pass and the entry stays for the next
// tick. Entries keep the session they were recorded under. The pass reads a snapshot, sends, and
// then removes what it settled by key in a versioned update: an entry another session queued
// meanwhile is neither sent nor lost, it waits for the next tick.
export async function replay($: any): Promise<void> {
  const list = mineOf(await load($))
  S.outbox = list.length
  if (list.length === 0 || !S.found) return
  const now = Number(await $.clock.now())
  const done = new Set<string>()
  let target
  try {
    target = storeTargetOf(S.found, list[0]!.verb)
  } catch (err) {
    await say($, `rmx: outbox: cannot replay ${list.length} entries: ${errText(err)}`)
    return
  }
  for (const e of list) {
    if (now - e.ts > MAX_AGE_MS) {
      done.add(e.key)
      await dropNotice($, 'older than 3 days', e)
      continue
    }
    try {
      await callVerb($, target, e.verb, e.args, {
        session: e.session, idempotencyKey: e.key,
        ...(e.agentId ? { caller: { agent_id: e.agentId } } : {}),
      })
      done.add(e.key)
    } catch (err) {
      if (err instanceof NotConfirmed) {
        done.add(e.key)
        await dropNotice($, `NotConfirmed (${errText(err)})`, e)
        continue
      }
      if (err instanceof InFlight || err instanceof VerbBusyError || err instanceof TransportBusy ||
          err instanceof TransportAbsent || err instanceof TransportUndialable) {
        break                                   // the daemon is not ready: retried next tick
      }
      // any other typed answer (bad args, schema skew) cannot succeed on a retry: terminal
      done.add(e.key)
      await dropNotice($, `the host refused it (${errText(err)})`, e)
    }
  }
  if (done.size > 0) {
    await update($, cur => cur.filter(e => !done.has(e.key)))
    await publishHealth($)
  }
}
