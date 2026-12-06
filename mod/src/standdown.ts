// The stand-down classes (task 24.6 R7, d8 to d10, q7).
//
// A class of hook work (`prompt`, `tool`, `stop`, `rules`) moves to the mod only when the user
// records it: `rmx install-hooks --apply --mod-guard <classes>` writes `mod_guard` in
// `.claude/rmx-hooks.json`, which the handshake reads (24.5 R2 (i)). The mod then works EXACTLY
// those classes and publishes them as `RMX_MOD_EVENTS` beside the `RMX_MOD_LIVE` marker, so the
// generated shell entry of a listed class stands down and exactly one transport carries it.
// Nothing recorded is no class: the shell entries carry everything (q7: one switch).
import { S, errText, say } from './session.ts'

export const MOD_CLASSES = ['prompt', 'tool', 'stop', 'rules'] as const

// The recorded list, in its recorded order; an unknown name is said and left out (the shell's
// `--mod-guard` refuses one, so it is a hand edit), never guessed into a class.
export async function loadClasses($: any): Promise<void> {
  const raw = (S.hookFlags as any)?.mod_guard
  const out: string[] = []
  const bad: string[] = []
  for (const c of Array.isArray(raw) ? raw : raw === undefined || raw === null ? [] : [raw]) {
    const name = String(c).trim()
    if ((MOD_CLASSES as readonly string[]).includes(name)) {
      if (!out.includes(name)) out.push(name)
    } else {
      bad.push(name)
    }
  }
  if (bad.length > 0) {
    await say($, `rmx: session.start: .claude/rmx-hooks.json mod_guard names unknown class(es) ` +
                 `${bad.join(', ')}; the mod works ${out.join(', ') || 'no class'}`)
  }
  S.modClasses = out
}

// Does the mod work this class? (q7: exactly the recorded ones)
export function works(cls: string): boolean {
  return S.active && S.found !== null && S.modClasses.includes(cls)
}

// `RMX_MOD_EVENTS` = the recorded list (d8). The marker's own timer refreshes it.
export async function publishClasses($: any): Promise<void> {
  try {
    await $.env.set('RMX_MOD_EVENTS', S.modClasses.join(','))
  } catch (err) {
    await say($, `rmx: session.start: RMX_MOD_EVENTS could not be set: ${errText(err)}`)
  }
}
