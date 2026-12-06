let logDir = ''
const lines: string[] = []
const put = async ($: any, line: string) => { lines.push(new Date().toISOString() + ' ' + line); if (logDir) await $.fs.write(logDir + '/rp10.log', lines.join('\n') + '\n') }
const schema = { type: 'object', properties: { word: { type: 'string' } }, required: ['word'] }
export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    logDir = await $.session.cwd()
    await $.tool.register({ name: 'ping', description: 'Probe tool (deferred): echoes a word as PING-OK <word>.', inputSchema: schema, isDeferred: true })
    await $.tool.register({ name: 'pong', description: 'Probe tool (eager): echoes a word as PONG-OK <word>.', inputSchema: schema, isDeferred: false })
    await put($, 'session.start interactive=' + e.isInteractive)
    return next(e)
  })
  for (const n of ['ping', 'pong']) {
    on('tool.call', { tool: 'mcp__rp10__' + n }, async ($: any, e: any, next: any) => {
      await put($, 'tool.call ' + e.tool + ' agentId=' + (e.agentId ?? 'MAIN') + ' word=' + String(e.input?.word))
      return { result: (n === 'ping' ? 'PING-OK ' : 'PONG-OK ') + String(e.input?.word) }
    })
  }
  on('agent.spawn', async ($: any, e: any, next: any) => {
    const r = await next(e)
    await put($, 'agent.spawn type=' + e.subagentType + ' bg=' + e.background + ' teammate=' + e.isTeammate + ' -> ' + r?.agentId)
    return r
  })
}
