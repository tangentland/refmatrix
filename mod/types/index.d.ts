// The mod's `$.state` contract (task 24.5 R5, d6, d7): what the plugin `rmx` keeps in `$.state`.
// A PROJECTION of the store, never a system of record: a `/clear` wipes it and the health tick
// writes it again from the store. 24.6 adds its own keys when it needs them (no delivered or
// injected set lives here, 24.6 d3).

// the session's working subject and top graph nodes; `promptSeq` is 24.6's per-session counter
export type RmxFocus = {
  session: string
  subject: string | null
  top: string[]
  updated: string
  promptSeq: number
}

// the store's and the hub's health as the last tick saw them; null after `session.end`
export type RmxHealth = {
  store: string
  state: 'up' | 'busy' | 'absent' | 'unknown'
  pid: number | null
  version: string | null
  modVersion: string
  skew: string | null
  schemaSkipped: string[]
  queueDepth: number | null
  outbox: number
  lastFastExit: string | null
  crashes5m: number
  hub: 'up' | 'down' | 'unknown'
  httpError: string | null
  failures: number
}

declare module 'claude-code' {
  interface PluginState {
    rmx: {
      focus: RmxFocus
      health: RmxHealth | null
    }
  }
}
