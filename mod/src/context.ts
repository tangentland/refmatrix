// The prompt (task 24.6 R1, d1 to d4): `prompt.submit` in the main loop.
//
//   observe `input` (AWAITED: scan and recall read what it writes, 21.1 R9's order)
//   -> in parallel: `rmx_scan_prompt`, `rmx_memory_recall(trigger="prompt")`, `rmx_curator(status)`,
//      each a PUSH (`caller.hook_event = "UserPromptSubmit"`, `caller.prompt_id = <session>:<n>`)
//   -> `next({ ...e, context: [...(e.context ?? []), ...texts] })` (re-probe row N1, batch 5),
//      the texts in that order, an empty one omitted.
//
// Arguments and budgets are the generated ones (d2: `HOOK_ARGS`, the table `hooks.py` renders),
// the project's recorded flags deciding which parts run (`scan_prompt`, `memory_hooks`,
// `composite_every`). What was delivered is the VERBS' knowledge (d3): no delivered set here. A
// failed part is ONE transcript line `rmx: prompt.submit: <part> unavailable: <Type>: <message>`
// and the others still arrive.
import { HOOK_ARGS } from './generated/hookargs.ts'
import { engineRead, engineWrite } from './route.ts'
import { S, currentSession, errText, say } from './session.ts'
import { works } from './standdown.ts'
import { nextPromptSeq } from './status.ts'

type Row = { verb: string; k: number | null; scope: string | null; pack: boolean;
             max_tokens: number | null; timeout: number | null }

function row(event: string, verb: string): Row | undefined {
  return ((HOOK_ARGS as any).events[event] ?? []).find((r: Row) => r.verb === verb)
}

// A recorded flag of the project (`.claude/rmx-hooks.json`), else the generated default.
export function flag(name: string): unknown {
  const rec = (S.hookFlags as any)?.[name]
  return rec !== undefined ? rec : (HOOK_ARGS as any).flags[name]
}

function textOf(result: unknown): string {
  const t = (result as any)?.text
  return typeof t === 'string' ? t : ''
}

export async function onPromptSubmit($: any, e: any, next: any): Promise<unknown> {
  if (!works('prompt') || e?.agentId) return next(e)
  const prompt = typeof e?.text === 'string' ? e.text : ''
  const texts: string[] = []
  try {
    const sid = await currentSession($)
    const n = await nextPromptSeq($, sid)
    const caller = { hook_event: 'UserPromptSubmit', prompt_id: `${sid}:${n}` }

    // d1: the input observe resolves BEFORE scan, recall or curator is asked
    try {
      await engineWrite($, 'rmx_focus_observe', { event: 'input', prompt })
    } catch (err) {
      await say($, `rmx: prompt.submit: input observe unavailable: ${errText(err)}`)
    }

    const parts: Array<[string, Promise<unknown> | null]> = []
    const scan = row('UserPromptSubmit', 'rmx_scan_prompt')
    if (flag('scan_prompt') !== false && scan) {
      const every = flag('composite_every')
      parts.push(['scan', engineRead($, 'rmx_scan_prompt', {
        text: prompt,
        ...(typeof every === 'number' && every > 0 ? { composite_every: every } : {}),
        ...(scan.timeout !== null ? { timeout: scan.timeout } : {}),
      }, { caller, deadlineS: scan.timeout ?? undefined })])
    }
    const recall = row('UserPromptSubmit', 'rmx_memory_recall')
    if (flag('memory_hooks') !== false && recall) {
      parts.push(['recall', engineRead($, 'rmx_memory_recall', {
        query: prompt, k: recall.k, scope: recall.scope, pack: recall.pack, trigger: 'prompt',
        ...(recall.timeout !== null ? { timeout: recall.timeout } : {}),
      }, { caller, deadlineS: recall.timeout ?? undefined })])
    }
    if (flag('scan_prompt') !== false) {
      // the shell entry prints the curator line inside the scan command; the verb renders it
      parts.push(['curator', engineRead($, 'rmx_curator', { action: 'status' }, { caller })])
    }
    const settled = await Promise.allSettled(parts.map(([, p]) => p))
    for (const [i, r] of settled.entries()) {
      if (r.status === 'fulfilled') {
        const t = textOf(r.value)
        if (t !== '') texts.push(t)
      } else {
        await say($, `rmx: prompt.submit: ${parts[i][0]} unavailable: ${errText(r.reason)}`)
      }
    }
  } catch (err) {
    await say($, `rmx: prompt.submit: ${errText(err)}`)
  }
  if (texts.length === 0) return next(e)
  return next({ ...e, context: [...(Array.isArray(e?.context) ? e.context : []), ...texts] })
}
