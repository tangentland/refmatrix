// Task 24.4 RED, R1 `hookargs.ts`, 24.6 d2: the arguments the mod passes are the generated ones.
// The Python half (tests/test_modgen.py::test_hookargs_equal_what_hooks_py_renders) holds the
// table to what hooks.py renders; this half holds the module's shape.
import { test, expect } from 'claude-code/testing'
import { HOOK_ARGS } from '../src/generated/hookargs.ts'

test('the recall entries carry k, scope and pack and the recorded flags are present', () => {
  const ss = HOOK_ARGS.events.SessionStart
  expect(ss.length).toBeGreaterThan(0)
  expect(ss.some((a: any) => a.k === 12 && a.scope === 'both' && a.pack === true)).toBe(true)
  expect(Object.keys(HOOK_ARGS.flags).sort()).toEqual(['composite_every', 'memory_hooks', 'primer_context', 'scan_prompt', 'stop_promote'])
})
