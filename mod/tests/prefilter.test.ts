// Task 24.4 RED (L377, L379), R1 `prefilter.ts`, AC-2: the mod's prefilter agrees with the bash
// prefilter on every packaged unit fixture envelope. `PREFILTER_CASES[i].fires` is what real bash
// answered (tests/test_modgen.py checks it against `[[ $J =~ $P ]]`); here the TypeScript decision
// must equal it. Pinned: `prefilterFires(event, raw): boolean` exported by `src/generated/prefilter.ts`.
import { test, expect } from 'claude-code/testing'
import { PREFILTER, PREFILTER_CASES, prefilterFires } from '../src/generated/prefilter.ts'

test('every packaged unit fixture envelope is decided as bash decides it', () => {
  expect(PREFILTER_CASES.length).toBeGreaterThan(0)
  const wrong: string[] = []
  for (const c of PREFILTER_CASES) {
    if (prefilterFires(c.event, c.raw) !== c.fires) wrong.push(`${c.unit}/${c.side}/${c.event}`)
  }
  expect(wrong).toEqual([])
})

test('an event whose table is null reads every envelope', () => {
  const open = Object.keys(PREFILTER).filter(ev => (PREFILTER as any)[ev] === null)
  for (const ev of open) expect(prefilterFires(ev, '{"anything":1}')).toBe(true)
})

test('a literal-less envelope on a filtered event does not fire', () => {
  expect(prefilterFires('PreToolUse', '{"tool_name":"Read","tool_input":{"file_path":"/x"}}')).toBe(false)
})
