// The stop (task 24.6 R5, AC-4, AC-12): `turn.complete` replaces the Stop and SubagentStop
// entries.
//
//   main loop:   observe `say` (the turn's `e.answer`) -> `rmx_focus(summarize, promote)`, a
//                SUBMIT whose job deadline is the generated 8 s (`HOOK_ARGS` Stop row), polled
//                -> the flush
//   `agentId`:   the flush only (a subagent's turn, re-probe row 13)
//
// The flush is `rmx_sync(flush, handoff=true)`: declared synchronous (<= 25 s), it returns on
// the hand-off's ack (`queued`), not on the drain (q5, AC-12). A recorded sync error in the ack
// (`sync_errors`) is one transcript line and a status, where the session shows it (task 26.2's
// "fail loudly" carried onto the mod path); a clean ack clears the status.
import { HOOK_ARGS } from './generated/hookargs.ts'
import { flag } from './context.ts'
import { engineWrite } from './route.ts'
import { errText, say } from './session.ts'
import { works } from './standdown.ts'
import { noteLeg } from './status.ts'

function summarizeTimeout(): number | undefined {
  const r = ((HOOK_ARGS as any).events.Stop ?? []).find((x: any) => x.verb === 'rmx_focus' &&
                                                                    x.action === 'summarize')
  return typeof r?.timeout === 'number' ? r.timeout : undefined
}

async function flush($: any, agentId: string | undefined): Promise<void> {
  let r: { queued: boolean; result?: unknown }
  try {
    r = await engineWrite($, 'rmx_sync', { action: 'flush', handoff: true }, { agentId })
  } catch (err) {
    await say($, `rmx: turn.complete: sync hand-off failed: ${errText(err)}`)
    await noteLeg($, 'sync', `hand-off failed: ${errText(err)}`)
    return
  }
  if (r.queued) return                       // the outbox replays it; its count is on the line
  const errs = (r.result as any)?.sync_errors
  const list = Array.isArray(errs) ? errs.map((x: unknown) => typeof x === 'string' ? x
                                                          : JSON.stringify(x)) : []
  if (list.length > 0) {
    const text = list.join(' || ')
    await say($, `rmx: turn.complete: sync error recorded by the daemon: ${text}`)
    await noteLeg($, 'sync', text)
  } else {
    await noteLeg($, 'sync', null)
  }
}

export async function onTurnComplete($: any, e: any, next: any): Promise<unknown> {
  if (!works('stop')) return next(e)
  const agentId = typeof e?.agentId === 'string' && e.agentId ? e.agentId : undefined
  try {
    if (!agentId) {
      const answer = typeof e?.answer === 'string' ? e.answer : ''
      try {
        await engineWrite($, 'rmx_focus_observe', { event: 'say', text: answer })
      } catch (err) {
        await say($, `rmx: turn.complete: say not recorded: ${errText(err)}`)
      }
      if (flag('stop_promote') !== false) {
        const t = summarizeTimeout()
        try {
          await engineWrite($, 'rmx_focus', { action: 'summarize', promote: true,
                                              ...(t !== undefined ? { timeout: t } : {}) })
        } catch (err) {
          await say($, `rmx: turn.complete: summarize --promote failed: ${errText(err)}`)
        }
      }
    }
    await flush($, agentId)
  } catch (err) {
    await say($, `rmx: turn.complete: ${errText(err)}`)
  }
  return next(e)
}
