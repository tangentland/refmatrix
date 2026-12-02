// The mod's one module (task 24.4, AC-5): it imports the generated surface and registers
// nothing yet; 24.5 fills `register` with the tools, the handshake and the hooks. A module is
// loaded by its `register` export; every event hook added later is registered with a literal
// event name and `$.noun.event(...)` at the call site, the only form the loader accepts
// (re-probe row 2).
import type { Register } from 'claude-code'
import './generated/verbs.ts'
import './generated/errors.ts'
import './generated/client.ts'
import './generated/hookargs.ts'
import './generated/prefilter.ts'
import './transport.ts'

export const register: Register = _on => {}
