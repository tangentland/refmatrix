// The tool call (task 24.6 R2, R3, d5 to d7): `tool.call` for EVERY tool, in every loop.
//
//   observe `tool-pre` (awaited) -> `next(e)` -> observe `tool` with the answer `next` gave
//   -> for an edit, `rmx_sync(enqueue)` of the paths the observe's answer names (`refs`: one
//      Python rule, the builder's, q10)
//
// The tool's input is the event's own keys less the engine's (`tool`, `tool_use_id`, `agentId`:
// batch 3's logs show the input spread on `e`); `cwd` is `$.session.cwd()` (q6: until re-probe
// row N2 shows a loop's own). The hook is registered BEFORE 24.5's per-tool serving hooks, so a
// call to the mod's own `mcp__rmx__*` tool is observed around its answer. The answer is returned
// as `next` gave it (R3). A failed observe is an outbox entry (24.5 `engineWrite`) or one
// transcript line, never a failed tool call (d7).
import { engineWrite } from './route.ts'
import { S, errText, say } from './session.ts'

const ENGINE_KEYS = new Set(['tool', 'tool_use_id', 'agentId'])
const EDIT_TOOLS = new Set(['Edit', 'Write', 'MultiEdit', 'NotebookEdit'])

export function inputOf(e: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const [k, v] of Object.entries(e ?? {})) if (!ENGINE_KEYS.has(k)) out[k] = v
  return out
}

// The cwd the mod passes (q6): the session's, the session root when the engine has none.
export async function sessionCwd($: any): Promise<string> {
  try {
    const c = await $.session.cwd()
    if (typeof c === 'string' && c) return c
  } catch (err) {
    await say($, `rmx: tool.call: $.session.cwd() failed, using the session root: ${errText(err)}`)
  }
  return S.sessionRoot
}

// `answered` is false when the observe did not reach the host (queued in the outbox, or failed):
// then there is no `refs` answer, and an edit's paths come from the call itself (bug-567).
async function observe($: any, args: Record<string, unknown>, agentId: string | undefined):
    Promise<{ answered: boolean; result?: unknown }> {
  try {
    const r = await engineWrite($, 'rmx_focus_observe', args, { agentId })
    return { answered: !r.queued, result: r.result }
  } catch (err) {
    await say($, `rmx: tool.call: observe ${String(args.event)} of ${String(args.tool)} not ` +
                 `recorded: ${errText(err)}`)
    return { answered: false }
  }
}

// The paths an edit tool names in its own input (bug-567): the observe's `refs` answer is the
// Python rule's (q10), so this is used only when that answer never came.
const PATH_KEYS = ['file_path', 'notebook_path']
function inputPaths(input: Record<string, unknown>): string[] {
  return PATH_KEYS.map(k => input[k]).filter((p): p is string => typeof p === 'string' && p !== '')
}

export type Call = { tool: string; input: Record<string, unknown>; toolUseId: string | undefined;
                     agentId: string | undefined; cwd: string }

export async function callOf($: any, e: Record<string, any>): Promise<Call> {
  return {
    tool: String(e.tool), input: inputOf(e),
    toolUseId: typeof e.tool_use_id === 'string' ? e.tool_use_id : undefined,
    agentId: typeof e.agentId === 'string' && e.agentId ? e.agentId : undefined,
    cwd: await sessionCwd($),
  }
}

function observeArgs(c: Call, event: string): Record<string, unknown> {
  return { event, tool: c.tool, input: c.input,
           ...(c.toolUseId !== undefined ? { tool_use_id: c.toolUseId } : {}),
           cwd: c.cwd, ...(c.agentId ? { agent_id: c.agentId } : {}) }
}

export async function observePre($: any, c: Call): Promise<void> {
  await observe($, observeArgs(c, 'tool-pre'), c.agentId)
}

export async function observePost($: any, c: Call, answer: unknown): Promise<void> {
  const o = await observe($, { ...observeArgs(c, 'tool'), result: answer }, c.agentId)
  if (!EDIT_TOOLS.has(c.tool)) return
  const r: any = o.result
  const refs = o.answered
    ? (Array.isArray(r?.refs) ? r.refs.filter((p: unknown) => typeof p === 'string' && p) : [])
    : inputPaths(c.input)
  if (refs.length === 0) return
  try {
    await engineWrite($, 'rmx_sync', { action: 'enqueue', files: refs }, { agentId: c.agentId })
  } catch (err) {
    await say($, `rmx: tool.call: ${c.tool}: the edited path(s) were not enqueued: ${errText(err)}`)
  }
}
