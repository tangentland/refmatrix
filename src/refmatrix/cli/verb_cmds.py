"""`rmx verb run`: `refmatrix.cli.verb_cmds`, a member of the CLI package (task 24.2 R11, d9).

The generic transport twin of every store-tier verb, and the mod's absent path (D4): the mod
spawns the PROJECT's `rmx verb run <name> --session S` with the args JSON on stdin and gets the
host's exact semantics. When the store's daemon answers, the request goes over its
`rmxd-http.sock` to the host's own request handler; when no daemon is up, the SAME handler
(`verbs_host.handle_in_process`) runs the verb in this process under `CALLER(invocation="mod",
session=S)`. A busy daemon never runs in this process (exit 3, no catalog file opened).

Exit codes: 0 ok, 2 args, 3 busy (or a write not confirmed), 4 absent dependency, 5 other. A
core name is read late as `_cli.<name>` (ADR 0006 #late-core-list)."""
from __future__ import annotations

import json
import sys

import click

from refmatrix import cli as _cli

_EXIT_BY_TYPE = {
    "VerbArgsError": 2, "SessionRequired": 2, "SessionUnresolved": 2, "SchemaMismatch": 2,
    "UnknownVerb": 2, "VerbUnknownProjectError": 2,
    "VerbBusyError": 3, "NotConfirmed": 3, "InFlight": 3, "DeadlineExceeded": 3,
    "VerbAbsentError": 4,
}
# The twin's own wait beyond the request's deadline (L422 (7)): the host answers inside
# `deadline_s`; the margin covers the reply.
REPLY_MARGIN_S = 5.0


def exit_code(status: int, body: dict) -> int:
    if 200 <= status < 300:
        return 0
    etype = ((body or {}).get("error") or {}).get("type")
    return _EXIT_BY_TYPE.get(etype, 5)


@_cli.main.group("verb")
def verb_group() -> None:
    """Run a verb the way the mod does (task 24.2 R11)."""


@verb_group.command("run")
@click.argument("name")
@click.option("--session", default=None, help="The session the call stands for (required by "
                                              "the host; the mod passes its own).")
@click.option("--json", "as_json", is_flag=True, help="Print the response body as JSON.")
def verb_run(name: str, session: "str | None", as_json: bool) -> None:
    """Read {"args": {...}} on stdin and run verb NAME with the host's semantics."""
    from refmatrix import daemon as daemon_mod, httpsock, verbs, verbs_host
    raw = sys.stdin.read()
    try:
        req = json.loads(raw) if raw.strip() else {}
    except ValueError as e:
        _emit({"ok": False, "error": {"type": "VerbArgsError",
                                      "message": f"stdin is not JSON: {e}"}}, as_json)
        sys.exit(2)
    if not isinstance(req, dict):
        _emit({"ok": False, "error": {"type": "VerbArgsError",
                                      "message": "stdin must be a JSON object"}}, as_json)
        sys.exit(2)
    body = {k: v for k, v in req.items() if k != "session"}
    body.setdefault("args", {})
    if session:
        body["session"] = session
    elif isinstance(req.get("session"), str):
        body["session"] = req["session"]
    root = _cli._root()
    from refmatrix import discovery
    try:
        # bug-584 A1 (L519): a memory-write verb from a dir with no store is refused before it
        # runs, as the twin's typed envelope (exit 5): `_root()` would hand it the global store.
        verbs.refuse_storeless_verb_write(name, body.get("args") or {}, _cli._cwd().resolve())
    except discovery.StorelessMemoryWrite as e:
        _emit({"ok": False, "error": {"type": "StorelessMemoryWrite", "message": str(e)}},
              as_json)
        sys.exit(exit_code(422, {"error": {"type": "StorelessMemoryWrite"}}))
    try:
        verbs.require_daemon(root, retries=0)
    except verbs.VerbBusyError as e:
        _emit({"ok": False, "error": {"type": "VerbBusyError", "message": str(e)}}, as_json)
        sys.exit(3)
    except verbs.VerbAbsentError:
        status, out = verbs_host.handle_in_process(name, body, root)
        _emit(out, as_json)
        sys.exit(exit_code(status, out))
    sock = root / daemon_mod.HTTP_SOCKET_NAME
    budget = min(float(body.get("deadline_s") or verbs.SYNC_DEADLINE_S),
                 verbs_host.SUBMIT_DEADLINE_S) + REPLY_MARGIN_S
    try:
        status, _hdrs, raw_out = httpsock.request(sock, "POST", f"/v1/verbs/{name}", body,
                                                  timeout=budget)
    except (TimeoutError, ConnectionError, OSError) as e:
        err = verbs.classify_transport_error(e, op=f"verb {name}", root=root, timeout=budget,
                                             write=_is_write(name, body))
        status, etype = verbs_host.map_exception(err)
        _emit({"ok": False, "error": {"type": etype, "message": str(err)}}, as_json)
        sys.exit(exit_code(status, {"error": {"type": etype}}))
    try:
        out = json.loads(raw_out.decode("utf-8")) if raw_out else {}
    except ValueError as e:
        _emit({"ok": False, "error": {"type": "InternalError",
                                      "message": f"the host's reply is not JSON: {e}"}}, as_json)
        sys.exit(5)
    _emit(out, as_json)
    sys.exit(exit_code(status, out))


def _is_write(name: str, body: dict) -> bool:
    from refmatrix import verbs, verbs_host
    v = verbs.VERBS.get(name)
    if v is None:
        return False
    return verbs_host._is_write(v, verbs_host._action_of(v, body.get("args") or {}))


def _emit(body: dict, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(body, sort_keys=True, default=str))
        return
    if body.get("ok"):
        click.echo(json.dumps(body.get("result"), indent=2, sort_keys=True, default=str))
    else:
        err = body.get("error") or {}
        click.echo(f"Error: {err.get('type')}: {err.get('message')}", err=True)
