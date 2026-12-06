// Store discovery for a session (task 24.5 R2 (b), d2), in `discovery.store_for_cwd`'s order:
//   (1) `REFMATRIX_ROOT`, when set and non-empty, IS the store: its identity.json is read here and
//       the hub is NOT asked (`rmx_discover` runs in the hub's process and cannot see the
//       session's environment);
//   (2) else the hub's `rmx_discover(cwd)`; its answer is final, a null `store_root` is "no store"
//       (the hub's walk is the one `store_for_cwd` runs, so there is no second walk after it);
//   (3) hub unreachable: walk the session root and its ancestors for the nearest `.refmatrix`
//       DIRECTORY that is not the user-level global root, then read its identity.json.
// The slug branch of `_store_walk` (a `~/.claude/projects/<slug>/` cwd) needs `discover_roots()`
// and is not in this walk: the hub answers it (2).
import { callVerb } from './generated/client.ts'
import { TransportAbsent, TransportBusy, TransportUndialable } from './generated/errors.ts'
import { S, errText, say } from './session.ts'
import type { Found } from './session.ts'

const IDENTITY = 'identity.json'

export function hubSocketPath(rmxHome: string | undefined, home: string | undefined): string {
  return rmxHome ? `${rmxHome}/hub-http.sock` : `${home ?? ''}/.refmatrix/hub-http.sock`
}

function globalRoot(rmxHome: string | undefined, home: string | undefined): string {
  return rmxHome ? rmxHome : `${home ?? ''}/.refmatrix`
}

const trimSlash = (p: string) => (p.length > 1 ? p.replace(/\/+$/, '') : p)
const parentOf = (p: string) => (p.lastIndexOf('/') <= 0 ? '/' : p.slice(0, p.lastIndexOf('/')))
const nameOfProject = (storeRoot: string) => {
  const parts = storeRoot.split('/').filter(Boolean)
  return storeRoot.endsWith('/.refmatrix') && parts.length >= 2 ? parts[parts.length - 2]
    : parts[parts.length - 1] ?? ''
}

async function exists($: any, path: string): Promise<boolean> {
  try {
    return (await $.fs.stat(path))?.kind === 'dir'
  } catch (err) {
    if (!/ENOENT|ENOTDIR|no such file/i.test(errText(err))) {
      await say($, `rmx: session.start: discovery: stat ${path}: ${errText(err)}`)
    }
    return false
  }
}

// identity.json verbatim, or null with the reason said: an absent file is the store's own state
// (its daemon never ran), an unreadable or unparseable one is a failure.
export async function readIdentityFile($: any, storeRoot: string): Promise<Record<string, any> | null> {
  const path = `${storeRoot}/${IDENTITY}`
  let raw: string
  try {
    raw = String(await $.fs.read(path))
  } catch (err) {
    if (!/ENOENT|ENOTDIR|no such file/i.test(errText(err))) {
      await say($, `rmx: discovery: ${path} cannot be read: ${errText(err)}`)
    }
    return null
  }
  try {
    const parsed = JSON.parse(raw)
    if (parsed && typeof parsed === 'object') return parsed
  } catch (err) {
    await say($, `rmx: discovery: ${path} is not JSON: ${errText(err)}`)
    return null
  }
  await say($, `rmx: discovery: ${path} is not a JSON object`)
  return null
}

function fromIdentity(storeRoot: string, source: Found['source'], identity: Record<string, any> | null,
                      answer: Record<string, any> | null): Found {
  const httpError = identity?.http_error ?? null
  const socket = httpError ? null
    : (identity?.http_socket ?? answer?.http_socket ?? (identity ? `${storeRoot}/rmxd-http.sock` : null))
  return {
    source, storeRoot,
    projectRoot: answer?.project_root ?? (storeRoot.endsWith('/.refmatrix') ? parentOf(storeRoot) : null),
    storeName: answer?.store_name ?? identity?.store_name ?? nameOfProject(storeRoot),
    httpSocket: socket, httpError, identity,
    state: answer?.state ?? null,
    rmxBin: identity?.rmx_bin ?? answer?.rmx_bin ?? null,
    rmxBinError: answer?.rmx_bin_error ?? identity?.rmx_bin_error ?? null,
    hubVersion: answer?.hub?.version ?? null,
  }
}

export type Discovered = { found: Found | null; hub: 'up' | 'down' }

async function viaHub($: any, args: Record<string, string>, sid: string): Promise<Found | null> {
  const ans: any = await callVerb($, { socketPath: S.hubSock, tier: 'hub' }, 'rmx_discover', args,
                                  { session: sid })
  S.hubVersion = ans?.hub?.version ?? S.hubVersion
  if (!ans || !ans.store_root) return null
  return fromIdentity(String(ans.store_root), 'hub', ans.identity ?? null, ans)
}

// The session's own store (R2 (a)-(c)).
export async function discoverSession($: any, sessionRoot: string, sid: string): Promise<Discovered> {
  const rmxHome = await $.env.get('RMX_HOME') || undefined
  const home = await $.env.get('HOME') || undefined
  S.hubSock = hubSocketPath(rmxHome, home)

  const envRoot = await $.env.get('REFMATRIX_ROOT')
  if (typeof envRoot === 'string' && envRoot !== '') {
    const root = trimSlash(envRoot)
    return { found: fromIdentity(root, 'env', await readIdentityFile($, root), null), hub: 'down' }
  }

  try {
    return { found: await viaHub($, { cwd: sessionRoot }, sid), hub: 'up' }
  } catch (err) {
    if (!(err instanceof TransportAbsent || err instanceof TransportBusy ||
          err instanceof TransportUndialable)) {
      await say($, `rmx: session.start: hub discovery answered ${errText(err)}; walking the tree`)
    }
  }

  const global = trimSlash(globalRoot(rmxHome, home))
  let dir = trimSlash(sessionRoot)
  for (;;) {
    const cand = dir === '/' ? '/.refmatrix' : `${dir}/.refmatrix`
    if (cand !== global && await exists($, cand)) {
      return { found: fromIdentity(cand, 'walk', await readIdentityFile($, cand), null), hub: 'down' }
    }
    if (dir === '/' || dir === '') break
    dir = parentOf(dir)
  }
  return { found: null, hub: 'down' }
}

// Another store named by a call's `project` or `root` argument: the hub is asked (a `root` names
// a project dir or a `.refmatrix`; `rmx_discover` takes `cwd` or `project`), and the answer is
// cached per name until a call to it finds it absent.
export async function discoverOther($: any, args: Record<string, any>, sid: string): Promise<Found | null> {
  const project = typeof args.project === 'string' && args.project ? args.project : null
  const root = typeof args.root === 'string' && args.root ? args.root : null
  const key = project !== null ? `project:${project}` : `root:${root}`
  const cached = S.others.get(key)
  if (cached) return cached
  let found: Found | null
  if (project !== null) {
    found = await viaHub($, { project }, sid)
  } else {
    const r = trimSlash(String(root))
    found = await viaHub($, { cwd: r.endsWith('/.refmatrix') ? parentOf(r) : r }, sid)
  }
  if (found) S.others.set(key, found)
  return found
}

export function forgetOther(found: Found): void {
  for (const [k, v] of S.others) if (v === found) S.others.delete(k)
}
