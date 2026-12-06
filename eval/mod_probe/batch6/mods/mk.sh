#!/bin/bash
# mk.sh <dir> <name> <label>: a probe mod that appends "<label> session.start" to <cwd>/load.log
d=$1; n=$2; l=$3
mkdir -p $d/.claude-plugin $d/hooks
printf '{ "name": "%s", "version": "0.1.0", "description": "batch 6 load probe copy %s" }\n' $n $l > $d/.claude-plugin/plugin.json
echo '{ "modules": ["./register.ts"] }' > $d/hooks/hooks.json
cat > $d/hooks/register.ts <<TS
export const register = (on: any) => {
  on('session.start', async (\$: any, e: any, next: any) => {
    const cwd = await \$.session.cwd()
    let prev = ''
    try { prev = await \$.fs.read(cwd + '/load.log') } catch {}
    await \$.fs.write(cwd + '/load.log', prev + new Date().toISOString() + ' $l session.start interactive=' + e.isInteractive + '\n')
    return next(e)
  })
}
TS
