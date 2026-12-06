import { expect, test } from 'claude-code/testing'
test('which copy answers', async ($) => {
  const r: any = await $.tool.call({ tool: 'Bash', command: 'echo hi' } as any)
  expect(JSON.stringify(r)).toContain('COPY-B')
})
