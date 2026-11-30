const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
const keys = (o: any) => { try { return Object.keys(o ?? {}).join(',') } catch { return '?' } }
const j = (o: any, n = 400) => { try { return JSON.stringify(o).slice(0, n) } catch { return '?' } }
export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    const cwd = await $.session.cwd()
    let overlay = ''
    try { overlay = String(await $.fs.read(cwd + '/.claude/local/regagent.local.md')) } catch (err: any) { put('fs.read overlay THREW ' + String(err && err.message || err)) }
    put('overlay read type=' + typeof overlay + ' len=' + overlay.length)
    try {
      const r = await $.agent.register({ name: 'regagent', description: 'Probe agent registered by the mod. Use when asked to spawn regagent.', prompt: 'You are regagent, registered by a mod. CORE: the core code word is IBIS. When asked, list every code word that appears anywhere in your instructions or context.\n' + overlay, tools: ['Bash'], skills: ['projskill'] })
      put('agent.register OK result=' + j(r))
    } catch (err: any) { put('agent.register THREW ' + String(err && err.message || err).slice(0, 900)) }
    await $.fs.write(cwd + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('agent.offer', async ($: any, e: any, next: any) => {
    put('agent.offer agent=' + e.agent + ' source=' + e.source); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('agent.spawn', async ($: any, e: any, next: any) => {
    put('agent.spawn type=' + e.subagentType + ' ekeys=' + keys(e)); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('skill.prompt', async ($: any, e: any, next: any) => {
    let overlay = ''
    try { overlay = String(await $.fs.read((await $.session.cwd()) + '/.claude/local/ovskill.local.md')) } catch (err: any) { put('fs.read skill overlay THREW ' + String(err && err.message || err)) }
    put('skill.prompt skill=' + e.skill + ' agentId=' + (e.agentId ?? 'MAIN') + ' source=' + e.source + ' pluginName=' + e.pluginName + ' ekeys=' + keys(e) + ' textHead=' + j(String(e.text ?? '').slice(0, 40))); await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    if (e.skill === 'rp6:ovskill') return next({ ...e, text: (e.text ?? '') + '\n' + overlay })
    return next(e)
  })
}
