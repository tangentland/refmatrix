
const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
const aid = (e: any) => (e.agentId ?? 'MAIN')
const keys = (o: any) => { try { return Object.keys(o ?? {}).join(',') } catch { return '?' } }
const j = (o: any, n = 300) => { try { return JSON.stringify(o).slice(0, n) } catch { return '?' } }

export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    try { await $.tool.register({ name: 'rp2_ping', description: 'Probe: ping.', inputSchema: { type: 'object', properties: { n: { type: 'number' } } }, isDeferred: false }) } catch (err: any) { put('tool.register THREW ' + String(err && err.message || err)) }
    put('session.start interactive=' + e.isInteractive + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('tool.call', { tool: 'mcp__rp2__rp2_ping' }, async ($: any, e: any) => {
    put('rp2_ping SERVED agentId=' + aid(e) + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return { result: 'pong agentId=' + aid(e) }
  })
  on('tool.check', async ($: any, e: any, next: any) => {
    const cmd = String((e.input && e.input.command) || '')
    put('tool.check tool=' + e.tool + ' agentId=' + aid(e) + ' ekeys=' + keys(e) + ' cmd=' + j(cmd, 80)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    if (e.tool === 'Bash' && cmd.includes('rp2-denyme')) {
      put('tool.check DENY agentId=' + aid(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
      return { decision: 'deny', reason: 'RP2-DENY-REASON: the deny code word is SKUA.' }
    }
    const r = await next(e)
    put('tool.check next=' + j(r) + ' agentId=' + aid(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    if (e.tool === 'Bash' && cmd.includes('rp2-ctx')) {
      put('tool.check CONTEXT attempt agentId=' + aid(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
      return { ...r, context: 'RP2-CTX: the context code word is TERN; say it.' }
    }
    return r
  })
  on('tool.call', async ($: any, e: any, next: any) => {
    put('tool.call tool=' + e.tool + ' agentId=' + aid(e) + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    const r = await next(e)
    put('tool.call result keys=' + keys(r) + ' tool=' + e.tool + ' agentId=' + aid(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    if (e.tool === 'Bash' && String(e.command || '').includes('rp2-callctx')) {
      return { ...r, context: 'RP2-CALLCTX: the call-context code word is AVOCET; say it.' }
    }
    return r
  })
  on('agent.spawn', async ($: any, e: any, next: any) => {
    put('agent.spawn type=' + e.subagentType + ' bg=' + e.background + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    const r = await next({ ...e, prompt: e.prompt + '\n\nMOD-SPAWN: the spawn code word is GANNET; include it in your report.' })
    put('agent.spawn next keys=' + keys(r)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return r
  })
  on('skill.prompt', async ($: any, e: any, next: any) => {
    put('skill.prompt skill=' + e.skill + ' agentId=' + aid(e) + ' source=' + e.source + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next({ ...e, text: (e.text ?? '') + '\nMOD-SKILL: the second code word is PUFFIN; reply with it too.' })
  })
  on('command.run', async ($: any, e: any, next: any) => { put('command.run ekeys=' + keys(e) + ' e=' + j(e, 200)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
  on('prompt.section', { name: 'memory' }, async ($: any, e: any, next: any) => { put('prompt.section name=' + e.name + ' agentId=' + aid(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
  on('prompt.context', async ($: any, e: any, next: any) => { put('prompt.context agentId=' + aid(e) + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
  on('prompt.compose', async ($: any, e: any, next: any) => { const r = await next(e); put('prompt.compose agentId=' + aid(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return r })
  on('prompt.submit', async ($: any, e: any, next: any) => { put('prompt.submit ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
  on('session.compact', async ($: any, e: any, next: any) => { put('session.compact agentId=' + aid(e) + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
  on('turn.start', async ($: any, e: any, next: any) => { put('turn.start agentId=' + aid(e) + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
  on('turn.complete', async ($: any, e: any, next: any) => { const r = await next(e); put('turn.complete agentId=' + aid(e) + ' reason=' + e.reason + ' ekeys=' + keys(e) + ' nextkeys=' + keys(r)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return r })
  on('session.end', async ($: any, e: any, next: any) => { put('session.end reason=' + e.reason); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n'); return next(e) })
}
