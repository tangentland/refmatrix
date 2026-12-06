const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
const aid = (e: any) => (e.agentId ?? 'MAIN')
const j = (o: any, n = 200) => { try { return String(JSON.stringify(o)).slice(0, n) } catch { return '?' } }
let logDir = ''
const BIG = 'x'.repeat(60000) + ' RP9-BIG: the end word is SNIPE; say it.'

export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    logDir = await $.session.cwd()
    try { await $.env.set('RP9_MARK', 'start-' + Date.now()) } catch (err: any) { put('env.set THREW ' + String(err?.message ?? err)) }
    $.clock.every(5000, async () => {
      try { await $.env.set('RP9_MARK', 'tick-' + Date.now()) } catch (err: any) { put('env.set tick THREW ' + String(err?.message ?? err)) }
    })
    put('session.start interactive=' + e.isInteractive + ' cwd=' + logDir)
    await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('prompt.submit', async ($: any, e: any, next: any) => {
    const ctx = [...(e.context ?? []), 'RP9-PROMPT: the prompt code word is PLOVER; say it.']
    if (String(e.text).includes('rp9-big')) ctx.push(BIG)
    put('prompt.submit ctxIn=' + (e.context ?? []).length + ' adding=' + (ctx.length - (e.context ?? []).length))
    await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
    return next({ ...e, context: ctx })
  })
  on('agent.spawn', async ($: any, e: any, next: any) => {
    const r = await next(e)
    put('agent.spawn type=' + e.subagentType + ' bg=' + e.background + ' fork=' + e.fork + ' teammate=' + e.isTeammate + ' name=' + j(e.name, 30) + ' -> agentId=' + r?.agentId)
    await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
    return r
  })
  on('tool.check', async ($: any, e: any, next: any) => {
    const cmd = String(e.input?.command ?? '')
    if (e.tool === 'Bash' && cmd.includes('rp9-askme')) {
      put('tool.check ASK agentId=' + aid(e) + ' cmd=' + j(cmd, 60))
      await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
      return { decision: 'ask', reason: 'RP9-ASK: the probe asks before this command.' }
    }
    const r = await next(e)
    put('tool.check tool=' + e.tool + ' agentId=' + aid(e) + ' decision=' + r?.decision + ' cmd=' + j(cmd, 60))
    await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
    return r
  })
  on('tool.call', async ($: any, e: any, next: any) => {
    let cwd = '?'
    try { cwd = await $.session.cwd() } catch (err: any) { cwd = 'THREW ' + String(err?.message ?? err) }
    put('tool.call tool=' + e.tool + ' agentId=' + aid(e) + ' session.cwd=' + cwd + ' cmd=' + j(e.command, 80))
    await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
    const r = await next(e)
    if (e.tool === 'Bash' && String(e.command ?? '').includes('rp9-ctx') && r && !('deny' in r && r.deny)) {
      put('tool.call CONTEXT attached agentId=' + aid(e))
      await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
      return { ...r, context: [...(r.context ?? []), 'RP9-CTX: the context code word is TERN; say it.'] }
    }
    return r
  })
  on('session.end', async ($: any, e: any, next: any) => {
    put('session.end reason=' + e.reason); await $.fs.write(logDir + '/rp9.log', lines.join('\n') + '\n')
    return next(e)
  })
}
