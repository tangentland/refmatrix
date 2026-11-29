
const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
const aid = (e: any) => (e.agentId ?? 'MAIN')
const keys = (o: any) => { try { return Object.keys(o ?? {}).join(',') } catch { return '?' } }
const j = (o: any, n = 300) => { try { return JSON.stringify(o).slice(0, n) } catch { return '?' } }

export const register = (on: any) => {
  on('classic.SessionStart', async ($: any, e: any, next: any) => { put('classic.SessionStart source=' + e.source + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe3.log', lines.join('\n') + '\n'); return next(e) })
  on('tool.describe', async ($: any, e: any, next: any) => { put('tool.describe ekeys=' + keys(e) + ' e=' + j(e, 160)); await $.fs.write((await $.session.cwd()) + '/probe3.log', lines.join('\n') + '\n'); return next(e) })
  on('session.measure', async ($: any, e: any, next: any) => { put('session.measure ekeys=' + keys(e) + ' e=' + j(e, 300)); await $.fs.write((await $.session.cwd()) + '/probe3.log', lines.join('\n') + '\n'); return next(e) })
  on('agent.offer', async ($: any, e: any, next: any) => { put('agent.offer agent=' + e.agent + ' source=' + e.source + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe3.log', lines.join('\n') + '\n'); return next(e) })
}
