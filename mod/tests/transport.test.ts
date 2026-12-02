// Task 24.4 RED (L377, L379), R3, R4, AC-3: the TypeScript twin of `classify_transport_error`,
// held to Python by the shared case table (tests/fixtures/transport_errors.json, rendered into
// src/generated/transport_cases.ts). Run by `claude plugin test mod` (tests/test_mod_gates.py).
// A test is named `classify <case>` so a mutation run can name the case it must break.
import { test, expect } from 'claude-code/testing'
import { TRANSPORT_CASES } from '../src/generated/transport_cases.ts'
import { TransportAbsent, TransportBusy, TransportUndialable } from '../src/generated/errors.ts'
import { classifyTransportError } from '../src/transport.ts'

const CLASSES: Record<string, Function> = { TransportAbsent, TransportBusy, TransportUndialable }
const PAIRS: Record<string, string> = {
  absent: 'TransportAbsent', undialable: 'TransportUndialable', busy: 'TransportBusy',
}

// the engine throws a HooksError with a message and no `code` (probe batch 2, r3)
function rejection(cell: { name: string; message: string }): Error {
  return Object.assign(new Error(cell.message), { name: cell.name })
}

test('the case table is internally consistent (the assertion Python shares)', () => {
  expect(TRANSPORT_CASES.length).toBe(7)
  for (const row of TRANSPORT_CASES) {
    expect(PAIRS[row.expect.class]).toBe(row.expect.ts_class)
    expect(Object.keys(CLASSES)).toContain(row.expect.ts_class)
  }
})

for (const row of TRANSPORT_CASES) {
  test(`classify ${row.case}`, () => {
    const got = classifyTransportError(rejection(row.ts.rejection), {
      op: 'rmx_context', socketPath: '/tmp/rmx-case/x.sock', write: row.ts.write,
    })
    expect(got.constructor.name).toBe(row.expect.ts_class)
    expect(got instanceof (CLASSES[row.expect.ts_class] as any)).toBe(true)
    for (const other of Object.keys(CLASSES)) {
      if (other !== row.expect.ts_class) expect(got instanceof (CLASSES[other] as any)).toBe(false)
    }
    for (const word of row.expect.words) expect(got.message).toContain(word)
  })
}

test('an engine abort names the seconds it parsed, not a constant', () => {
  const got = classifyTransportError(
    rejection({ name: 'HooksError', message: 'rmx: $.http.fetch(http://rmx/x) over /tmp/s.sock aborted: no complete answer within 12000ms' }),
    { op: 'rmx_context', socketPath: '/tmp/s.sock', write: false })
  expect(got.constructor.name).toBe('TransportBusy')
  expect(got.message).toContain('did not answer within 12s')
})

test('an ENAMETOOLONG is never absent (absent licenses the daemon spawn, D4)', () => {
  const row = TRANSPORT_CASES.find((r: any) => r.case === 'too_long')
  const got = classifyTransportError(rejection(row.ts.rejection),
    { op: 'rmx_context', socketPath: '/tmp/x', write: true })
  expect(got instanceof (TransportAbsent as any)).toBe(false)
  expect(got instanceof (TransportUndialable as any)).toBe(true)
})
