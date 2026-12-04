// Task 24.5 RED (red-245): the project's prefilter sidecar, read at the handshake and held for
// 24.6 (R2 (i), L443 a5, q4 (a)). The held table is module memory, so the handshake runs through
// the harness (tests/support.ts) on `register` imported here. The parse is held to what
// `instructions.render_sidecar` writes (mod/tests/fixtures/sidecar_cases.ts, recorded by
// tests/test_modgen.py). Pinned (the spec names none): `parseSidecar(text) -> { table, problems }`
// and `sidecarTable()`, the table the last handshake holds.
import { describe, expect, test } from 'claude-code/testing'
import { register } from '../src/index.ts'
import { parseSidecar, sidecarTable } from '../src/sidecar.ts'
import { prefilterFires } from '../src/generated/prefilter.ts'
import { SIDECAR_CASES } from './fixtures/sidecar_cases.ts'
import { PROJECT, harness, logs, opsOf } from './support.ts'

const SIDECAR = `${PROJECT}/.claude/rmx-instructions.prefilter`
const HOOKS = `${PROJECT}/.claude/rmx-hooks.json`
const CASES: any[] = (SIDECAR_CASES as any).cases
// the Python table names an every-envelope event null; the parse gives the empty pattern `[]`
const asParsed = (t: Record<string, string[] | null>) =>
  Object.fromEntries(Object.entries(t).map(([k, v]) => [k, v === null ? [] : v]))

describe('handshake', () => {
  test('the handshake reads `rmx-hooks.json` and the sidecar, and holds the sidecar\'s table', async () => {
    const row = CASES.find(c => c.name === 'escaped_specials')
    const h = harness()
    h.w.files[HOOKS] = JSON.stringify({ flags: { scan_prompt: true, memory_hooks: true } })
    h.w.files[SIDECAR] = row.text
    await h.load(register)
    await h.start()
    const reads = opsOf(h.w, 'fs.read').map((o: any) => o.e.path)
    expect(reads).toContain(HOOKS)
    expect(reads).toContain(SIDECAR)
    expect(sidecarTable()).toEqual(asParsed(row.table))

    // no sidecar: `{}` (no tool-event delivery)
    const none = harness()
    await none.load(register)
    await none.start()
    expect(sidecarTable()).toEqual({})

    // q4 (a): an unparseable line reads every envelope for its event (null), and the handshake
    // says so, naming the file
    const bad = harness()
    bad.w.files[SIDECAR] = '# header\nPreToolUse\tAgent|foo(\nPostToolUse\t commit| merge\n'
    await bad.load(register)
    await bad.start()
    expect(sidecarTable()).toEqual({ PreToolUse: null, PostToolUse: [' commit', ' merge'] })
    expect(logs(bad.w).filter(l => l.includes(SIDECAR)).length).toBe(1)
  })
})

describe('prefilter', () => {
  test('the sidecar cases parse to the tables `render_sidecar` wrote them from', () => {
    expect(CASES.length).toBeGreaterThan(3)
    for (const c of CASES.filter(x => x.text !== null)) {
      const got = parseSidecar(c.text)
      expect(got.problems, c.name).toEqual([])
      expect(got.table, c.name).toEqual(asParsed(c.table))
      for (const [ev, lits] of Object.entries(c.table as Record<string, string[] | null>)) {
        for (const lit of lits ?? ['anything']) {
          const raw = JSON.stringify({ tool_name: 'Bash', tool_input: { command: `x ${lit} y` } })
          expect(prefilterFires(ev, raw, got.table), `${c.name} ${ev} ${lit}`).toBe(true)
        }
        const plain = JSON.stringify({ tool_name: 'Read', tool_input: { file_path: '/z' } })
        expect(prefilterFires(ev, plain, got.table), `${c.name} ${ev} plain`).toBe(lits === null)
      }
    }
  })
})
