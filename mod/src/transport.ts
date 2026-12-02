// The TypeScript twin of `refmatrix.verbs.classify_transport_error` (task 24.4 R3, d6).
//
// Transport errors now arise in TypeScript, where the Python classifier cannot run, and the busy
// / absent rule (busy never spawns, D4) must hold there as it does in Python. The engine throws a
// `HooksError` with NO `code`, so the twin parses `err.message` (probe batch 2):
//   `... failed: <ERRNO>: ...`                         the errno
//   `... aborted: no complete answer within <N>ms`     the engine's own abort of a fetch (30 s)
// Five shapes, with Python's words (tests/fixtures/transport_errors.json holds both halves to
// the same `expect` column):
//   ENOENT, ECONNREFUSED       -> TransportAbsent    "not running ... found no listening socket"
//   ENAMETOOLONG               -> TransportUndialable (NEVER absent: absent licenses the spawn)
//   the engine's abort         -> TransportBusy "did not answer within Ns", and for a write
//                                 "not confirmed ... may still complete"
//   any other errno, or an unparseable message -> TransportBusy naming the message
//   a body that is not the host's JSON         -> TransportBusy (the client passes the SyntaxError)
// An HTTP response with the host's body is never classified here: a status means the host answered.
import { TransportAbsent, TransportBusy, TransportUndialable } from './generated/errors.ts'

export type TransportContext = { op: string; socketPath: string; write: boolean }

const ERRNO = /\sfailed: (E[A-Z]+): /
const ABORT = /aborted: no complete answer within (\d+)ms/

export function classifyTransportError(err: any, ctx: TransportContext):
    TransportAbsent | TransportBusy | TransportUndialable {
  const { op, socketPath, write } = ctx
  const message = String(err?.message ?? err)
  const kind = String(err?.name ?? 'Error')

  const abort = ABORT.exec(message)
  if (abort) {
    const secs = Number(abort[1]) / 1000
    if (write) {
      return new TransportBusy(
        `daemon op ${op} on ${socketPath} did not answer within ${secs}s; the daemon is busy ` +
        `— the write is not confirmed within ${secs}s and the daemon may still complete it`)
    }
    return new TransportBusy(
      `daemon op ${op} on ${socketPath} did not answer within ${secs}s; the daemon is busy`)
  }

  const errno = ERRNO.exec(message)
  if (errno) {
    const code = errno[1]
    if (code === 'ENOENT' || code === 'ECONNREFUSED') {
      return new TransportAbsent(
        `daemon not running for ${socketPath}: ${op} found no listening socket (${code})`)
    }
    if (code === 'ENAMETOOLONG') {
      return new TransportUndialable(
        `cannot dial the daemon for ${socketPath}: its socket path is too long for AF_UNIX ` +
        `(macOS limit ~104 bytes); ${op} was not sent — use a shorter store root`)
    }
  }
  return new TransportBusy(
    `daemon op ${op} on ${socketPath} failed in transport (${kind}: ${message}); ` +
    `treating the daemon as busy`)
}
