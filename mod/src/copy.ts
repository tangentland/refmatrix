// Which copy of the plugin this is (task 24.7 d8, q5), and the ONE way the mod calls a verb.
//
// Two copies named `rmx` can be on a machine: the deploy tree's, loaded by the user settings'
// CLAUDE_CODE_PLUGIN_DIRS as `rmx@inline`, and a marketplace install, `rmx@<marketplace>`. The
// engine loads only the first (batch 6 row 22: the inline copy wins in every scope) and says so
// in a debug line only, so every request names the copy that sent it in `X-Rmx-Mod-Provenance`
// and the verb host logs it in the request's `cli.log` row, where `rmx mod status` reads it.
//
// The engine's `$.plugin` carries `{name, root}` only (red-245's probe); the copy's id arrives
// with `tool.describe` for a tool this mod registered (batch 4: `provider.plugin` is
// `rmx@inline`). A tool of an MCP server named `rmx` shares the `mcp__rmx__` prefix and has the
// provider `mcp:rmx`: it is never taken. Until the id is known the header says `unknown`.
//
// Every verb call in the mod goes through `callVerb` here, never the generated client's own,
// so no request leaves without the copy's id (tests/test_mod_gates.py holds the rule).
import { callVerb as clientCallVerb } from './generated/client.ts'
import type { CallOpts, Target } from './generated/client.ts'
import { S } from './session.ts'

const PLUGIN_NAME = 'rmx'

// `tool.describe`'s event: learn the copy's id from a tool this session registered.
export function noteProvider(e: any): void {
  const tool = String(e?.tool ?? '')
  const plugin = e?.provider?.plugin
  if (!S.registered.has(tool) || typeof plugin !== 'string') return
  if (!plugin.startsWith(`${PLUGIN_NAME}@`)) return
  S.provenance = plugin
}

export async function callVerb($: any, target: Target, name: string, args: Record<string, any>,
                               opts: CallOpts): Promise<unknown> {
  return clientCallVerb($, target, name, args, { ...opts, provenance: S.provenance })
}
