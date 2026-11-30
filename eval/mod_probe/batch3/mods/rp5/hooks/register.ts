const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    await $.env.set('RMX_MOD_PROBE', 'live-1')
    put('session.start env set'); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('tool.call', async ($: any, e: any, next: any) => {
    put('tool.call tool=' + e.tool + ' agentId=' + (e.agentId ?? 'MAIN') + ' tool_use_id=' + e.tool_use_id); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
}
