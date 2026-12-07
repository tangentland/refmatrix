// Probe batch 9 (row 6d, L527): W1 = a timer's $.prompt.submit (wait default) 20 s after start, with the
// session idle; W2 = $.prompt.submit({ wait: false }) 8 s into a turn whose prompt says RUN-LONG (the model
// is inside a `sleep 25` Bash call then). The log keeps event names, origins, turn ids and probe marks only.
let logDir = ''
const lines: string[] = []
const put = async ($: any, line: string) => {
  lines.push(new Date().toISOString() + ' ' + line)
  if (logDir) await $.fs.write(logDir + '/rp11.log', lines.join('\n') + '\n')
}
const fire = async ($: any, tag: string, args: any) => {
  await put($, tag + ' submit begin wait=' + String(args.wait))
  try {
    const r = await $.prompt.submit(args)
    await put($, tag + ' submit resolved keys=' + Object.keys(r ?? {}).join(',') + ('drop' in (r ?? {}) ? ' drop=' + String(r.drop) : ''))
  } catch (err: any) {
    await put($, tag + ' submit rejected ' + String(err?.message ?? err).slice(0, 200))
  }
}
export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    logDir = await $.session.cwd()
    const r = await next(e)
    await put($, 'session.start interactive=' + e.isInteractive)
    $.clock.after(20000, () => { void fire($, 'W1', { text: 'WAKE-PROBE-1: answer with the one word WOKE1 and nothing else.' }) })
    return r
  })
  on('prompt.submit', async ($: any, e: any, next: any) => {
    const t = String(e.text ?? '')
    await put($, 'prompt.submit origin=' + JSON.stringify(e.origin) + ' turnId=' + String(e.turnId) + ' wait=' + String(e.wait) + ' head=' + t.slice(0, 14))
    if (t.includes('RUN-LONG')) $.clock.after(8000, () => { void fire($, 'W2', { text: 'WAKE-PROBE-2: include the word MIDTURN2 in your answer.', wait: false }) })
    return next(e)
  })
  on('turn.start', async ($: any, e: any, next: any) => {
    await put($, 'turn.start turnId=' + String(e.turnId) + ' agentId=' + String(e.agentId ?? 'MAIN') + ' head=' + String(e.text ?? '').slice(0, 14))
    return next(e)
  })
  on('turn.complete', async ($: any, e: any, next: any) => {
    const r = await next(e)
    await put($, 'turn.complete turnId=' + String(e.turnId ?? '?'))
    return r
  })
  on('session.end', async ($: any, e: any, next: any) => { await put($, 'session.end'); return next(e) })
}
