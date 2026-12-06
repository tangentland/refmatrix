const D = '/private/tmp/claude-501/s/812276742440/scratchpad/b4/s'
const L = (n: number) => D + '/' + 'L'.repeat(n - D.length - 1 - '.sock'.length) + '.sock'
const lines: string[] = []
const put = (line: string) => { lines.push(new Date().toISOString() + ' ' + line) }
const aid = (e: any) => (e.agentId ?? 'MAIN')
const j = (o: any, n = 400) => { try { return JSON.stringify(o).slice(0, n) } catch { return '?' } }
const shape = (err: any) => {
  let own = ''
  try { own = Object.getOwnPropertyNames(err ?? {}).join(',') } catch { own = '?' }
  return 'typeof=' + typeof err + ' ctor=' + (err?.constructor?.name) + ' name=' + err?.name + ' code=' + err?.code
    + ' message=' + JSON.stringify(err?.message ?? String(err)) + ' own=' + own
}
let engineRequests = 0
const FETCH: [string, string, any][] = [
  ['missing', D + '/nonexist.sock', {}],
  ['refused', D + '/dead.sock', {}],
  ['regular_file', D + '/regular.sock', {}],
  ['reset', D + '/reset.sock', {}],
  ['ok', D + '/ok.sock', {}],
  ['len101_ok', L(101), {}],
  ['len103_ok', L(103), {}],
  ['len104_missing', L(104), {}],
  ['too_long_124', D + '/' + 'x'.repeat(124 - D.length - 1 - 5) + '.sock', {}],
  ['hang_timeout2000', D + '/hang.sock', { timeoutMs: 2000 }],
  ['ok_timeout700000', D + '/ok.sock', { timeoutMs: 700000 }],
  ['ok_timeout0', D + '/ok.sock', { timeoutMs: 0 }],
  ['hang_default', D + '/hang.sock', {}],
]
const PROC: [string, string[], any][] = [
  ['exit3', ['sh', '-c', 'exit 3'], {}],
  ['signal_term', ['sh', '-c', 'kill -TERM $$'], {}],
  ['missing_exe', ['/nonexistent/rp7-x'], {}],
  ['sleep5_timeout1500', ['sleep', '5'], { timeoutMs: 1500 }],
  ['true_timeout700000', ['true'], { timeoutMs: 700000 }],
  ['true_timeout0', ['true'], { timeoutMs: 0 }],
  ['true_timeout_neg', ['true'], { timeoutMs: -1 }],
  ['sleep40_default', ['sleep', '40'], {}],
]

export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    for (const spec of [
      { name: 'rp7_eager', description: 'Probe: eager tool. Call it when asked.', isDeferred: false },
      { name: 'rp7_lazy', description: 'Probe: lazy tool.', isDeferred: true },
      { name: 'rp7_all', description: 'Probe: runs every fetch and process case. Call it when asked.', isDeferred: false },
    ]) {
      try { const r = await $.tool.register({ ...spec, inputSchema: { type: 'object' } }); put('tool.register ' + spec.name + ' -> ' + r.tool) }
      catch (err: any) { put('tool.register ' + spec.name + ' THREW ' + shape(err)) }
    }
    put('session.start interactive=' + e.isInteractive)
    await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('tool.describe', async ($: any, e: any, next: any) => {
    const r = await next(e)
    put('tool.describe tool=' + e.tool + ' in.isDeferred=' + e.isDeferred + ' out.isDeferred=' + r?.isDeferred + ' provider=' + j(e.provider, 80))
    await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return r
  })
  on('http.fetch', async ($: any, e: any, next: any) => {
    if (next.origin?.plugin === 'engine' && engineRequests < 3 && typeof e.init?.body === 'string' && e.init.body.includes('"tools"')) {
      engineRequests += 1
      try {
        const body = JSON.parse(e.init.body)
        const tools = (body.tools ?? []).map((t: any) => (t.name ?? t.type) + (t.defer_loading ? '[deferred]' : ''))
        const rp7 = tools.filter((n: string) => n.includes('rp7'))
        put('engine.request #' + engineRequests + ' tools=' + tools.length + ' deferred=' + tools.filter((n: string) => n.endsWith('[deferred]')).length + ' rp7=' + j(rp7))
      } catch (err: any) { put('engine.request parse failed ' + shape(err)) }
      await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    }
    return next(e)
  })
  on('tool.call', async ($: any, e: any, next: any) => {
    put('tool.call tool=' + e.tool + ' agentId=' + aid(e))
    await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
  on('tool.call', { tool: 'mcp__rp7__rp7_eager' }, async ($: any, e: any) => {
    put('rp7_eager SERVED agentId=' + aid(e))
    await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return { result: 'eager pong' }
  })
  on('tool.call', { tool: 'mcp__rp7__rp7_lazy' }, async ($: any, e: any) => {
    put('rp7_lazy SERVED agentId=' + aid(e))
    await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return { result: 'lazy pong' }
  })
  on('tool.call', { tool: 'mcp__rp7__rp7_all' }, async ($: any, e: any) => {
    const out: string[] = []
    for (const [name, sp, init] of FETCH) {
      const t0 = Date.now()
      let row: string
      try {
        const r = await $.http.fetch('http://rmx/probe?case=' + name, { socketPath: sp, ...init })
        row = 'RESOLVED status=' + r.status + ' ok=' + r.ok + ' text=' + j(r.text, 60)
      } catch (err: any) { row = 'REJECTED ' + shape(err) }
      const line = 'fetch ' + name + ' bytes=' + new TextEncoder().encode(sp).length + ' init=' + j(init) + ' after ' + (Date.now() - t0) + 'ms ' + row
      put(line); out.push(line)
      await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    }
    for (const [name, argv, init] of PROC) {
      const t0 = Date.now()
      let row: string
      try {
        const r = await $.process.run(argv, init)
        row = 'RESOLVED exitCode=' + r.exitCode + ' stdout=' + j(r.stdout, 60) + ' stderr=' + j(r.stderr, 120) + ' keys=' + Object.keys(r).join(',')
      } catch (err: any) { row = 'REJECTED ' + shape(err) }
      const line = 'process ' + name + ' init=' + j(init) + ' after ' + (Date.now() - t0) + 'ms ' + row
      put(line); out.push(line)
      await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    }
    return { result: 'rp7_all done: ' + out.length + ' cases' }
  })
  on('session.end', async ($: any, e: any, next: any) => {
    put('session.end reason=' + e.reason)
    await $.fs.write((await $.session.cwd()) + '/probe.log', lines.join('\n') + '\n')
    return next(e)
  })
}
