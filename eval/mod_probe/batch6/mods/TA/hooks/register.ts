export const register = (on: any) => {
  on('tool.call', { tool: 'Bash' }, async ($: any, e: any, next: any) => {
    return { deny: 'COPY-A' }
  })
}
