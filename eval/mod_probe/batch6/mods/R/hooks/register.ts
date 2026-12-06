export const register = (on: any) => {
  on('session.start', async ($: any, e: any, next: any) => {
    const cwd = await $.session.cwd()
    let prev = ''
    try { prev = await $.fs.read(cwd + '/load.log') } catch {}
    await $.fs.write(cwd + '/load.log', prev + new Date().toISOString() + ' R2 session.start interactive=' + e.isInteractive + '\n')
    return next(e)
  })
}
