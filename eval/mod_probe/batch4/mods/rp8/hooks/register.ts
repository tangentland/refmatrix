const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
const j = (o: any, n = 300) => { try { return String(JSON.stringify(o)).slice(0, n) } catch { return '?' } }
const who = (next: any) => String(next?.origin?.plugin ?? '?')

export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    put('session.start'); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('tool.register', async ($: any, e: any, next: any) => {
    try {
      const r = await next(e)
      put('tool.register by=' + who(next) + ' name=' + e.name + ' -> ' + j(r?.tool))
      await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
      return r
    } catch (err: any) {
      put('tool.register by=' + who(next) + ' name=' + e.name + ' THREW ' + j(String(err?.message ?? err), 400))
      await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
      throw err
    }
  })
  on('ui.status', async ($: any, e: any, next: any) => {
    put('ui.status by=' + who(next) + ' ' + j(e, 300)); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('ui.log', async ($: any, e: any, next: any) => {
    put('ui.log by=' + who(next) + ' ' + j(e, 300)); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('ui.toast', async ($: any, e: any, next: any) => {
    put('ui.toast by=' + who(next) + ' ' + j(e, 300)); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('http.fetch', async ($: any, e: any, next: any) => {
    if (who(next) === 'engine') return next(e)
    put('http.fetch by=' + who(next) + ' url=' + e.url + ' socketPath=' + j(e.init?.socketPath, 120)); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('process.run', async ($: any, e: any, next: any) => {
    put('process.run by=' + who(next) + ' argv=' + j(e.argv, 200)); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('tool.describe', async ($: any, e: any, next: any) => {
    const r = await next(e)
    if (String(e.tool).startsWith('mcp__')) {
      put('tool.describe tool=' + e.tool + ' provider=' + j(e.provider, 80) + ' isDeferred=' + r?.isDeferred)
      await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    }
    return r
  })
  on('tool.call', async ($: any, e: any, next: any) => {
    const r = await next(e)
    put('tool.call tool=' + e.tool + ' isError=' + r?.isError + ' result=' + j(r?.result ?? r?.text, 160))
    await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return r
  })
  on('session.end', async ($: any, e: any, next: any) => {
    put('session.end reason=' + e.reason); await $.fs.write((await $.session.cwd()) + '/rp8.log', lines.join('\n') + '\n')
    return next(e)
  })
}
