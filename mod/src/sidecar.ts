// The project's prefilter sidecar (task 24.5 R2 (i), L443 a5, q4 (a)).
//
// `instructions.render_sidecar` writes `<root>/.claude/rmx-instructions.prefilter`: a `#` header,
// then one `<event><TAB><ERE>` line per tool event, the ERE being the event's literals joined by
// `|` with each ERE special escaped by `\` (`_ERE_SPECIAL_RE`: `. ^ $ * + ? ( ) [ ] { } |`). An
// empty pattern means every envelope. `parseSidecar` reads it back to the `PrefilterTable` the
// generated `prefilterFires` takes (an empty list is the empty pattern: every envelope).
//
// An unparseable line (an unescaped special inside a literal) reads EVERY envelope for its event
// (null) and is reported, so a damaged sidecar costs speed, never a missed delivery (q4 (a)).
import type { PrefilterTable } from './generated/prefilter.ts'
import { S, errText, say } from './session.ts'

const SPECIALS = '.^$*+?()[]{}|'

export type Parsed = { table: PrefilterTable; problems: string[] }

function literals(pattern: string): string[] | string {
  const out: string[] = []
  let cur = ''
  for (let i = 0; i < pattern.length; i++) {
    const c = pattern[i]
    if (c === '\\') {
      if (i + 1 >= pattern.length) return 'a trailing backslash'
      cur += pattern[++i]
    } else if (c === '|') {
      out.push(cur)
      cur = ''
    } else if (SPECIALS.includes(c)) {
      return `an unescaped "${c}"`
    } else {
      cur += c
    }
  }
  out.push(cur)
  return out
}

export function parseSidecar(text: string): Parsed {
  const table: PrefilterTable = {}
  const problems: string[] = []
  const lines = text.split('\n')
  for (let n = 0; n < lines.length; n++) {
    const line = lines[n].replace(/\r$/, '')
    if (line === '' || line.startsWith('#')) continue
    const tab = line.indexOf('\t')
    if (tab <= 0) {
      problems.push(`line ${n + 1}: no <event><TAB><pattern>`)
      continue
    }
    const event = line.slice(0, tab)
    const pattern = line.slice(tab + 1)
    if (pattern === '') {
      table[event] = []
      continue
    }
    const lits = literals(pattern)
    if (typeof lits === 'string') {
      table[event] = null
      problems.push(`line ${n + 1}: ${event}: ${lits}`)
    } else {
      table[event] = lits
    }
  }
  return { table, problems }
}

let HELD: PrefilterTable = {}

export function resetSidecar(): void {
  HELD = {}
}

// The table the last handshake holds (24.6's `prefilterFires(event, raw, table)` reads it). No
// sidecar is `{}`: no tool-event delivery.
export function sidecarTable(): PrefilterTable {
  return HELD
}

async function readOptional($: any, path: string): Promise<string | null> {
  try {
    return String(await $.fs.read(path))
  } catch (err) {
    if (/ENOENT|ENOTDIR|no such file/i.test(errText(err))) return null
    throw err
  }
}

// The handshake's read of `<root>/.claude/rmx-hooks.json` (the recorded hook flags, 24.4 R1,
// 24.6 d2) and of the sidecar. A file that is absent is the project's own state (no hooks
// installed, no tool-event delivery); one that cannot be read or parsed is said.
export async function loadProjectHooks($: any, projectRoot: string): Promise<void> {
  const hooksPath = `${projectRoot}/.claude/rmx-hooks.json`
  const sidecarPath = `${projectRoot}/.claude/rmx-instructions.prefilter`
  try {
    const raw = await readOptional($, hooksPath)
    if (raw !== null) {
      const parsed = JSON.parse(raw)
      S.hookFlags = parsed && typeof parsed === 'object' ? parsed.flags ?? {} : {}
    }
  } catch (err) {
    await say($, `rmx: session.start: ${hooksPath} is unreadable: ${errText(err)}`)
  }
  try {
    const raw = await readOptional($, sidecarPath)
    if (raw === null) {
      HELD = {}
      return
    }
    const { table, problems } = parseSidecar(raw)
    HELD = table
    if (problems.length > 0) {
      await say($, `rmx: session.start: ${sidecarPath} has ${problems.length} unparseable line(s) ` +
                   `(${problems.join('; ')}): those events read every envelope`)
    }
  } catch (err) {
    HELD = {}
    await say($, `rmx: session.start: ${sidecarPath} is unreadable: ${errText(err)}`)
  }
}
