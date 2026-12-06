// The `$.state` projection and the status line (task 24.5 R5, R7; d6, d7).
//
// `rmx.health` is derived from the store and hub on every tick and written with `update` (a
// version-checked write, retried on a miss); the status line is drawn from it. Neither is a
// system of record: a worker loss or a `/clear` wipes `$.state` and the next tick writes it again.
import { MOD_VERSION } from './version.ts'
import { S, errText, say } from './session.ts'
import type { Health, Live } from './session.ts'

const CAS_TRIES = 5
// The loader reads every `$.state` reference statically: a literal `{ plugin, key }`, written at
// the call or in a const of THIS file (batch 3: `claude plugin validate`). So each key has its own
// version-checked read-modify-write below, not one generic `update($, ref, fn)`.
const FOCUS = { plugin: 'rmx', key: 'focus' } as const
const HEALTH = { plugin: 'rmx', key: 'health' } as const

function lost(key: string): Error {
  return new Error(`$.state rmx.${key}: ${CAS_TRIES} writes lost the version race`)
}

async function updateHealth($: any, fn: (cur: any) => any): Promise<any> {
  for (let i = 0; i < CAS_TRIES; i++) {
    const cur = await $.state.get(HEALTH)
    const value = fn(cur?.value)
    const res = await $.state.set(HEALTH, value, { ifVersion: cur?.version ?? 0 })
    if (res?.isSet !== false) return value
  }
  throw lost('health')
}

async function updateFocus($: any, fn: (cur: any) => any): Promise<any> {
  for (let i = 0; i < CAS_TRIES; i++) {
    const cur = await $.state.get(FOCUS)
    const value = fn(cur?.value)
    const res = await $.state.set(FOCUS, value, { ifVersion: cur?.version ?? 0 })
    if (res?.isSet !== false) return value
  }
  throw lost('focus')
}

// Is `rmx.focus` written for this session? (version 0 is a wiped or never-seeded state, d17)
export async function focusIsCurrent($: any, sid: string): Promise<boolean> {
  const cur = await $.state.get(FOCUS)
  return (cur?.version ?? 0) > 0 && cur?.value?.session === sid
}

// `session.end` (not `clear`): the health projection is cleared.
export async function clearHealth($: any): Promise<void> {
  await $.state.set(HEALTH, null)
}

export function healthNow(failures = S.failures): Health {
  const f = S.found
  return {
    store: f?.storeName ?? '',
    state: S.live,
    pid: S.pid,
    version: (f?.identity?.version as string | undefined) ?? null,
    modVersion: MOD_VERSION,
    skew: S.skew,
    schemaSkipped: [...new Set([...S.schemaSkipped, ...S.drift])],
    queueDepth: S.queueDepth,
    outbox: S.outbox,
    lastFastExit: S.lastFastExit,
    crashes5m: S.crashes5m,
    hub: S.hub,
    httpError: f?.httpError ?? null,
    failures,
  }
}

const GLYPH: Record<Live, string> = { up: '●up', busy: '◐busy', absent: '○absent', unknown: '●up' }

function short(text: string, n = 60): string {
  const one = text.replace(/\s+/g, ' ').trim()
  return one.length > n ? `${one.slice(0, n - 1)}…` : one
}

// R7: `rmx <store> ●up | v0.91.0 | focus: <subject> | q:<depth>` plus, only when present,
// `vX≠vY`, `hub vX≠vY`, `schema: N skipped`, `outbox:N`, `hub↓`, `http: <error>`; `compact`
// keeps the first segment and the extras, `off` draws nothing.
export function statusLine(h: Health): string {
  const extras: string[] = []
  if (h.skew) extras.push(h.skew)
  if (S.hubSkew) extras.push(S.hubSkew)
  if (h.schemaSkipped.length > 0) extras.push(`schema: ${h.schemaSkipped.length} skipped`)
  if (h.outbox > 0) extras.push(`outbox:${h.outbox}`)
  if (h.hub === 'down') extras.push('hub↓')
  if (h.httpError) extras.push(`http: ${short(h.httpError)}`)
  if (S.collision) extras.push('an MCP server named "rmx" is configured')
  // 24.6: a leg's latest problem (`rules` failed and allowed, a recorded `sync` error), said at
  // once and kept until the leg answers clean
  for (const [leg, text] of S.notes) extras.push(`${leg}: ${short(text, 80)}`)
  const head = `rmx ${h.store} ${GLYPH[h.state]}`
  if (S.options.status_line === 'compact') return [head, ...extras].join(' | ')
  const base = [head, `v${h.version ?? '?'}`, `focus: ${S.focusSubject ?? '-'}`,
                `q:${h.queueDepth ?? '?'}`]
  return [...base, ...extras].join(' | ')
}

export async function drawStatus($: any, text: string): Promise<void> {
  if (S.options.status_line === 'off') return
  try { await $.ui.status(text) } catch (err) { await say($, `rmx: ui.status failed: ${errText(err)}`) }
}

// Write `rmx.health` and redraw the line from it.
export async function publishHealth($: any): Promise<Health> {
  const h = healthNow()
  try {
    await updateHealth($, () => h)
  } catch (err) {
    await say($, `rmx: rmx.health could not be written: ${errText(err)}`)
  }
  await drawStatus($, statusLine(h))
  return h
}

// 24.6 R1: the next prompt's `n` of `prompt_id` `<session>:<n>` (24.5 R5's `rmx.focus.promptSeq`),
// counted per session: a `rmx.focus` written for another session (a `/clear`, a wiped state) is
// a new count from 1. A state that cannot be read or written is said, and the module's own
// counter answers, so a prompt is never sent without an id.
export async function nextPromptSeq($: any, sid: string): Promise<number> {
  try {
    const v = await updateFocus($, (cur: any) => {
      const base = cur && cur.session === sid && typeof cur.promptSeq === 'number' ? cur : null
      return { session: sid, subject: base?.subject ?? null, top: base?.top ?? [],
               updated: new Date().toISOString(), promptSeq: (base?.promptSeq ?? 0) + 1 }
    })
    S.promptLocal = { sid, n: v.promptSeq }
    return v.promptSeq
  } catch (err) {
    await say($, `rmx: prompt.submit: rmx.focus could not be counted: ${errText(err)}`)
    const n = S.promptLocal.sid === sid ? S.promptLocal.n + 1 : 1
    S.promptLocal = { sid, n }
    return n
  }
}

// A leg's problem on the status line (and in `rmx.health`), or its clearing.
export async function noteLeg($: any, leg: string, text: string | null): Promise<void> {
  if (text === null) {
    if (!S.notes.has(leg)) return
    S.notes.delete(leg)
  } else {
    S.notes.set(leg, text)
  }
  await publishHealth($)
}

export async function writeFocus($: any, focus: any): Promise<void> {
  try {
    await updateFocus($, () => focus)
  } catch (err) {
    await say($, `rmx: rmx.focus could not be written: ${errText(err)}`)
  }
}
