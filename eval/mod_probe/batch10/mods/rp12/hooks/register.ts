// Probe batch 10 (task-6d R2, L529): the first agent spawned is the mate; 15 s after the mate's first
// turn completes (it is then idle), a timer calls $.session.send({ to: { agentId } }). A later
// turn.start with that agentId means the send woke it. The log keeps event names, ids and probe marks only.
let logDir = ''
const lines: string[] = []
let mate: string | undefined
let mateTeam: string | undefined
let sent = false
const put = async ($: any, line: string) => {
  lines.push(new Date().toISOString() + ' ' + line)
  if (logDir) await $.fs.write(logDir + '/rp12.log', lines.join('\n') + '\n')
}
const sendIt = async ($: any) => {
  await put($, 'S1 send begin to.agentId=' + String(mate))
  try {
    const r = await $.session.send({ to: { agentId: mate }, text: 'WAKE-AGENT-1: answer with the one word AWAKE-T1 and nothing else.' })
    await put($, 'S1 send resolved ' + JSON.stringify(r))
  } catch (err: any) {
    await put($, 'S1 send rejected ' + String(err?.message ?? err).slice(0, 200))
  }
}
export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    logDir = await $.session.cwd()
    const r = await next(e)
    await put($, 'session.start interactive=' + e.isInteractive)
    return r
  })
  on('agent.spawn', async ($: any, e: any, next: any) => {
    const r = await next(e)
    await put($, 'agent.spawn type=' + e.subagentType + ' agentId=' + String(r?.agentId) + ' teammateId=' + String(r?.teammateId) + ' deny=' + String(r?.deny ?? ''))
    if (!mate && r?.agentId) { mate = r.agentId; mateTeam = r.teammateId }
    return r
  })
  on('turn.start', async ($: any, e: any, next: any) => {
    await put($, 'turn.start turnId=' + String(e.turnId) + ' agentId=' + String(e.agentId ?? 'MAIN') + ' head=' + String(e.text ?? '').slice(0, 14))
    return next(e)
  })
  on('turn.complete', async ($: any, e: any, next: any) => {
    const r = await next(e)
    await put($, 'turn.complete turnId=' + String(e.turnId) + ' agentId=' + String(e.agentId ?? 'MAIN') + ' reason=' + String(e.reason))
    if (mate && e.agentId === mate && !sent) { sent = true; $.clock.after(15000, () => { void sendIt($) }) }
    return r
  })
  on('session.receive', async ($: any, e: any, next: any) => {
    await put($, 'session.receive kind=' + String(e.origin?.kind) + ' agentId=' + String(e.agentId ?? 'MAIN') + ' head=' + String(e.text ?? '').slice(0, 14))
    return next(e)
  })
  on('session.end', async ($: any, e: any, next: any) => { await put($, 'session.end'); return next(e) })
}
