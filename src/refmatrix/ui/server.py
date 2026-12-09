"""FastAPI app served by the hub. Read spine + watchdog control + graph/
memory/query reads + streamed ops. The hub instance is injected via
`create_app(hub)`; all DuckDB reads route through the per-project daemon
(`daemon.call`) when one is up, else a best-effort read-only Store.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from refmatrix import __version__ as _RMX_VERSION
from refmatrix import daemon as daemon_mod
from refmatrix import discovery, telemetry

STATIC_DIR = Path(__file__).parent / "static"


def _esc(s: str) -> str:
    """Escape before interpolating a caller-supplied value into HTML. The
    cctree renderers escape every transcript payload themselves; this covers
    the error paths in this module, which build markup directly."""
    from html import escape
    return escape(str(s))


# ---- read helpers ---------------------------------------------------------


def _daemon_read(root: Path, op: str, args: dict, *, timeout: float = 60.0) -> dict:
    """Route a read op through the daemon if up; else open a read-only Store
    and run the equivalent in-process. Returns {ok, result|error}."""
    root = Path(root)
    if daemon_mod.ping(root):
        try:
            return daemon_mod.call(root, op, args, timeout=timeout)
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": False, "error": "daemon not running"}


def _partition(root: Path) -> str:
    return discovery.store_name(root)


def _store_partitions(root: Path) -> list[str]:
    """All partition names in a store (so the memory views span the default +
    memory-<name> + sessions-<name> splits). Falls back to the default name if
    the daemon's partition list is unavailable."""
    default = _partition(root)
    resp = _daemon_read(root, "partition_list", {})
    if resp.get("ok"):
        rows = resp["result"].get("rows") or resp["result"].get("partitions") or []
        names = [r.get("name") for r in rows if r.get("name")]
        if names:
            # default first, then the rest, deterministic
            return [default] + [n for n in names if n != default]
    return [default]


def _drain(sub):
    """Block up to 1s for the next bus message; None on timeout (keepalive)."""
    import queue as _q
    try:
        return sub.q.get(timeout=1.0)
    except _q.Empty:
        return None


def replica_context(root: Path, ref: str, *, degree: int = 0,
                    max_entities: int = 20, max_tokens: int = 4000) -> dict:
    """Build a context bundle via a CACHED in-process READ-ONLY replica store —
    the same path `rmx context --via-replica` uses, sharing the cache with
    federated search. The daemon's `context` op reads the writer store and
    mis-resolves concepts on a multi-partition daemon; the snapshot replica is
    the consistent read source (snapshot-tier) and never contends with the
    writer lock. Returns the render_json dict, or {"error": ...}."""
    from refmatrix.context import build_context, render_json
    from refmatrix.search import cached_replica
    root = Path(root)
    part = _partition(root)
    try:
        s, lock = cached_replica(root)
    except Exception as e:
        return {"error": f"replica unavailable: {e}"}
    try:
        with lock, s.with_partition(part):
            bundle = build_context(
                s, ref, degree=degree, max_entities=max_entities,
                max_tokens=max_tokens,
                _entities_explicit=False, _tokens_explicit=False,
            )
        return json.loads(render_json(bundle))
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


import re as _re

# Test-file detector: tests/ or test_*/ *_test segments, conftest, spec files.
_TEST_PATH_RE = _re.compile(
    r"(^|/)(tests?|testing|__tests__|spec)(/|$)"
    r"|(^|/)(test_[^/]*|[^/]*_test|conftest|[^/]*\.spec|[^/]*\.test)\.[A-Za-z]+$",
    _re.IGNORECASE,
)


def _is_test_path(path: str | None) -> bool:
    return bool(path) and bool(_TEST_PATH_RE.search(path))


def _context_to_graph(bundle: dict, *, include_tests: bool = True) -> dict:
    """Convert a context-bundle JSON into {nodes, edges} for force-graph.
    Anchor is the center; each grouped neighbor is a node + a typed edge.
    When `include_tests` is False, neighbor nodes whose path is a test file are
    dropped (the anchor is always kept)."""
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    dropped_tests = 0

    def node_id(name: str, kind: str) -> str:
        return f"{kind}:{name}"

    anchor = bundle.get("anchor")
    anchor_id = None
    if anchor:
        anchor_id = node_id(anchor["name"], anchor.get("kind", "concept"))
        nodes[anchor_id] = {
            "id": anchor_id, "name": anchor["name"],
            "kind": anchor.get("kind", "concept"),
            "path": anchor.get("path"), "tldr": anchor.get("tldr"),
            "anchor": True,
        }
    else:
        # content-only / unresolved ref: synthesize a center node
        anchor_id = node_id(bundle.get("ref", "?"), "query")
        nodes[anchor_id] = {"id": anchor_id, "name": bundle.get("ref", "?"),
                            "kind": "query", "anchor": True}

    for linkage, entries in (bundle.get("groups") or {}).items():
        for e in entries:
            if not include_tests and _is_test_path(e.get("path")):
                dropped_tests += 1
                continue
            nid = node_id(e["name"], e.get("kind", "concept"))
            if nid not in nodes:
                nodes[nid] = {
                    "id": nid, "name": e["name"], "kind": e.get("kind", "concept"),
                    "path": e.get("path"), "tldr": e.get("tldr"),
                    "snippet": e.get("snippet"),
                }
            edges.append({
                "source": anchor_id, "target": nid, "linkage": linkage,
                "weight": e.get("weight"),
            })
    return {"ref": bundle.get("ref"), "nodes": list(nodes.values()),
            "edges": edges, "truncated": bundle.get("truncated", False),
            "dropped_tests": dropped_tests}


# ---- app ------------------------------------------------------------------


def create_app(hub) -> FastAPI:
    app = FastAPI(title="refmatrix hub", version="1")

    # ---- discovery / status ----
    @app.get("/api/projects")
    def projects(with_footprint: bool = True):
        return {"projects": discovery.all_projects(with_footprint=with_footprint)}

    @app.post("/api/projects/init")
    async def project_init(payload: dict):
        """Onboard a project: `rmx init` (+ optional install-hooks + launchd),
        then register it. Runs the CLI as a subprocess (daemon-routed writes)."""
        import os
        import subprocess
        import sys
        path = Path(payload["path"]).expanduser()
        if not path.is_dir():
            return {"ok": False, "error": f"not a directory: {path}"}
        steps: list[dict] = []

        def run(args, label):
            env = {**os.environ, "RMX_INVOCATION_SOURCE": "internal"}
            r = subprocess.run([sys.executable, "-m", "refmatrix.cli", *args],
                               cwd=str(path), env=env, capture_output=True, text=True)
            steps.append({"step": label, "ok": r.returncode == 0,
                          "out": (r.stdout or r.stderr)[-400:]})
            return r.returncode == 0

        run(["init"], "init")
        if payload.get("hooks", True):
            run(["install-hooks", "--apply"], "install-hooks")
        root = path / ".refmatrix"
        if payload.get("launchd") and sys.platform == "darwin":
            run(["daemon", "launchctl", "install"], "launchctl")
        if root.is_dir():
            discovery.register_root(root)
        return {"ok": True, "result": {"root": str(root), "steps": steps,
                                       "status": discovery.project_status(root)}}

    @app.post("/api/projects/register")
    async def project_register(payload: dict):
        root = Path(payload["root"])
        root = root if root.name == ".refmatrix" else root / ".refmatrix"
        if not root.is_dir():
            return {"ok": False, "error": f"no .refmatrix at {root}"}
        discovery.register_root(root)
        return {"ok": True, "result": {"root": str(root)}}

    @app.get("/api/stats")
    def stats(root: str):
        return _daemon_read(Path(root), "stats", {"include_stale": True})

    @app.get("/api/footprint")
    def footprint(root: str):
        return {"ok": True, "result": discovery.footprint(Path(root))}

    # ---- usage / adoption ----
    @app.get("/api/usage")
    def usage(since: str | None = None):
        roots = discovery.discover_roots()
        return {"ok": True, "result": telemetry.summarize_all(roots, since=since)}

    @app.get("/api/adoption")
    def adoption(since: str | None = None):
        return {"ok": True, "result": hub._op_adoption({"since": since})}

    # ---- hub / health ----
    @app.get("/api/hub")
    def hub_info():
        return {"ok": True, "result": hub._op_hub_info({})}

    @app.get("/api/health")
    def health():
        return {"ok": True, "result": {"health": hub.watchdog.health()}}

    @app.post("/api/watchdog")
    async def set_watchdog(payload: dict):
        hub.watchdog.set_policy(Path(payload["root"]), payload["policy"])
        return {"ok": True, "result": {"policy": payload["policy"]}}

    @app.post("/api/restart")
    async def restart(payload: dict):
        ok = hub.watchdog._restart(Path(payload["root"]))
        return {"ok": True, "result": {"restarted": ok}}

    @app.post("/api/daemon")
    def daemon_ctl(payload: dict):
        """Start/stop a per-project daemon. A plain `def`, so FastAPI runs it
        in its threadpool: a start can block for the readiness window, and an
        `async def` froze every other request meanwhile (bug-129 r5 m1-r5)."""
        root = Path(payload["root"])
        action = payload.get("action")
        try:
            if action == "stop":
                daemon_mod.stop_daemon(root)
            else:
                # Exec, never fork: this runs inside the hub, and a forked
                # daemon keeps the hub's listening socket (bug-129 r4).
                daemon_mod.spawn_daemon_subprocess(root)
            return {"ok": True, "result": {"up": daemon_mod.ping(root)}}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # ---- graph / reads ----
    @app.get("/api/context")
    def context(root: str, ref: str, degree: int = 0):
        bundle = replica_context(Path(root), ref, degree=degree)
        if bundle.get("error"):
            return {"ok": False, "error": bundle["error"]}
        return {"ok": True, "result": bundle}

    # ---- graph landing views ----
    @app.get("/api/top")
    def top(root: str, n: int = 30, exclude_ns: str = "keyword,kind,import"):
        """Density-ranked concept entry points for the Graph landing view.
        Excludes category/import namespaces by default so the entries are
        clickable symbols, not buckets like `kind/function`."""
        ns = [x for x in exclude_ns.split(",") if x]
        return _daemon_read(Path(root), "top_concepts",
                            {"n": n, "partition": _partition(Path(root)),
                             "exclude_ns": ns})

    @app.get("/api/file")
    def file(root: str, path: str, line: int | None = None, ctx: int = 400):
        """Read a source file for the graph doc-viewer. Path must resolve INSIDE
        the project tree (parent of .refmatrix) — no escaping the project. When
        `line` is given, returns a window of ±ctx lines around it."""
        rootp = Path(root)
        base = rootp.parent.resolve()
        p = Path(path)
        if not p.is_absolute():
            p = (base / path)
        try:
            p = p.resolve()
            p.relative_to(base)  # raises if outside the project
        except (ValueError, OSError):
            return {"ok": False, "error": "path outside project"}
        if not p.is_file():
            return {"ok": False, "error": "not a file"}
        try:
            if p.stat().st_size > 2_000_000:
                return {"ok": False, "error": "file too large"}
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            return {"ok": False, "error": str(e)}
        lines = text.split("\n")
        start = 1
        if line and len(lines) > ctx * 2:
            lo = max(0, line - ctx - 1)
            hi = min(len(lines), line + ctx)
            lines = lines[lo:hi]
            start = lo + 1
        return {"ok": True, "result": {
            "content": "\n".join(lines), "start": start, "line": line,
            "path": str(p), "total_lines": len(text.split("\n"))}}

    @app.get("/api/tree")
    def tree(root: str, max_entries: int = 800):
        """Project file tree (code/doc files) for the Graph directory view.
        Walks the project root (parent of .refmatrix); skips hidden + heavy
        dirs. Returns a flat list of {path, rel, dir, depth} the client nests."""
        rootp = Path(root)
        base = rootp.parent
        SKIP = {".git", ".refmatrix", "node_modules", "__pycache__", ".venv",
                ".venv-eval", "dist", "build", ".tldr", "vectors"}
        # Track exactly what ingest ingests (CODE_EXTS ∪ DOC_EXTS) so the file
        # tree never drifts from the graph — a hand-rolled subset silently
        # dropped .sql/.sh/.lua/etc. even though they were ingested.
        from refmatrix.ingest import CODE_EXTS, DOC_EXTS
        KEEP = CODE_EXTS | DOC_EXTS | {".gmd"}
        entries: list[dict] = []
        import os as _os
        for dirpath, dirnames, filenames in _os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP
                           and not d.startswith(".")]
            rel_dir = _os.path.relpath(dirpath, base)
            depth = 0 if rel_dir == "." else rel_dir.count(_os.sep) + 1
            for fn in sorted(filenames):
                if Path(fn).suffix not in KEEP:
                    continue
                rel = fn if rel_dir == "." else _os.path.join(rel_dir, fn)
                entries.append({"rel": rel, "name": fn, "depth": depth,
                                "dir": rel_dir if rel_dir != "." else ""})
                if len(entries) >= max_entries:
                    return {"ok": True, "result": {"base": str(base),
                            "entries": entries, "truncated": True}}
        entries.sort(key=lambda e: e["rel"])
        return {"ok": True, "result": {"base": str(base), "entries": entries,
                "truncated": False}}

    @app.get("/api/graph")
    def graph(root: str, seed: str, degree: int = 0, include_tests: bool = False):
        # bump max_entities when hiding tests so we still surface enough
        # non-test neighbors (tests often dominate a symbol's defines).
        bundle = replica_context(Path(root), seed, degree=degree,
                                 max_entities=60 if not include_tests else 20)
        if bundle.get("error"):
            return {"ok": False, "error": bundle["error"]}
        return {"ok": True,
                "result": _context_to_graph(bundle, include_tests=include_tests)}

    @app.post("/api/query")
    async def query(payload: dict):
        root = Path(payload["root"])
        body = payload.get("dsl") or payload.get("pql") or ""
        is_pql = bool(payload.get("pql"))
        # the daemon query op takes `expr` (+ pql flag), not `dsl`/`pql` keys
        return _daemon_read(root, "query", {
            "expr": body, "pql": is_pql, "partition": _partition(root),
        })

    @app.get("/api/memory")
    def memory(root: str, q: str = "", tag: str | None = None,
               mtype: str | None = None, limit: int = 100):
        """List/search memories across ALL of the store's partitions (a project's
        memories are split across <name>/memory-<name>/sessions-<name>)."""
        rootp = Path(root)
        tags = [tag] if tag else None
        op = "memory_search" if q else "memory_iter"
        merged: list[dict] = []
        seen: set = set()
        for part in _store_partitions(rootp):
            if q:
                args: dict[str, Any] = {"query": q, "limit": limit, "tags": tags,
                                        "partition": part}
            else:
                args = {"mtype": mtype, "limit": limit, "tags": tags,
                        "partition": part}
            resp = _daemon_read(rootp, op, args)
            if not resp.get("ok"):
                continue
            for m in resp["result"].get("rows", []):
                key = (m.get("name"), m.get("mtype"))
                if key in seen:
                    continue
                seen.add(key)
                m["partition"] = part
                merged.append(m)
        return {"ok": True, "result": {"rows": merged[:limit * 2]}}

    @app.post("/api/memory/retag")
    async def memory_retag(payload: dict):
        """Inline tag edit: add/remove tags on a memory (by name, in a given
        partition). Routes through the daemon writer."""
        root = Path(payload["root"])
        args = {"name": payload["name"],
                "add": payload.get("add"), "remove": payload.get("remove"),
                "replace": payload.get("replace"),
                "partition": payload.get("partition") or _partition(root)}
        if not daemon_mod.ping(root):
            return {"ok": False, "error": "daemon not running"}
        try:
            resp = daemon_mod.call(root, "memory_retag", args, timeout=30.0)
            return resp
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    @app.get("/api/memory/facets")
    def memory_facets(root: str):
        """mtype + tag counts aggregated across all the store's partitions."""
        rootp = Path(root)
        mtypes: dict[str, int] = {}
        tags: dict[str, int] = {}
        total = 0
        for part in _store_partitions(rootp):
            resp = _daemon_read(rootp, "memory_facets", {"partition": part})
            if not resp.get("ok"):
                continue
            res = resp["result"]
            total += res.get("total", 0)
            for k, v in (res.get("mtypes") or {}).items():
                mtypes[k] = mtypes.get(k, 0) + v
            for k, v in (res.get("tags") or {}).items():
                tags[k] = tags.get(k, 0) + v
        order = lambda d: dict(sorted(d.items(), key=lambda kv: kv[1], reverse=True))
        return {"ok": True, "result": {"mtypes": order(mtypes),
                "tags": order(tags), "total": total}}

    @app.get("/api/taxonomy")
    def taxonomy_get():
        from refmatrix import taxonomy as tax
        return {"ok": True, "result": tax.load()}

    # ---- "where are my keys?" — federated retrieval (shared engine) ----
    @app.get("/api/where")
    def where(q: str, limit: int = 40):
        from refmatrix.search import federated_where
        return {"ok": True, "result": federated_where(q, limit=limit)}

    @app.get("/api/search")
    def search(dsl: str, limit: int = 50):
        from refmatrix.search import federated_query
        return {"ok": True, "result": federated_query(dsl, limit=limit)}

    @app.get("/api/canon")
    def canon(concept: str):
        from refmatrix.search import federated_concept
        return {"ok": True, "result": federated_concept(concept)}

    @app.get("/api/schedule")
    def schedule_get():
        from refmatrix import scheduler as sch
        return {"ok": True, "result": {"schedule": sch.load_schedule()}}

    @app.post("/api/schedule")
    async def schedule_set(payload: dict):
        from refmatrix import scheduler as sch
        root = Path(payload["root"])
        if payload.get("remove"):
            sch.remove_job(root, payload["op"])
        else:
            sch.add_job(root, payload["op"], int(payload["interval_s"]))
        return {"ok": True, "result": {"schedule": sch.load_schedule()}}

    # ---- bus + refinement ----
    @app.get("/api/bus/channels")
    def bus_channels():
        return {"ok": True, "result": {"channels": hub.bus.channels()}}

    @app.get("/api/bus/history")
    def bus_history(channel: str, n: int = 50):
        return {"ok": True, "result": {"messages": hub.bus.history(channel, n)}}

    @app.post("/api/bus/pub")
    async def bus_pub(payload: dict):
        msg = hub.bus.publish(
            payload["channel"], payload.get("body"),
            sender=payload.get("from", "ui"), project=payload.get("project"),
            mtype=payload.get("type", "announce"))
        return {"ok": True, "result": {"message": msg}}

    @app.get("/api/refine")
    def refine_list(status: str = "pending"):
        return {"ok": True, "result": {"candidates": hub.bus.refinement_queue(status)}}

    @app.post("/api/refine/accept")
    def refine_accept(payload: dict):  # may start a daemon: threadpool
        return hub.bus.accept_refinement(payload["id"])

    @app.post("/api/refine/reject")
    async def refine_reject(payload: dict):
        return hub.bus.reject_refinement(payload["id"])

    @app.get("/api/queues")
    def queues():
        return {"ok": True, "result": hub._op_queues({})}

    # ---- short-term focus ----
    @app.get("/api/focus")
    def focus(root: str, session: str = "default", top: int = 30):
        return {"ok": True, "result": hub._op_focus(
            {"root": root, "session": session, "top": top})}

    @app.get("/api/focus/sessions")
    def focus_sessions(root: str):
        return {"ok": True, "result": hub._op_focus_sessions({"root": root})}

    @app.websocket("/ws/bus")
    async def ws_bus(ws: WebSocket):
        await ws.accept()
        try:
            req = json.loads(await ws.receive_text())
        except Exception:
            await ws.close()
            return
        patterns = req.get("channels") or ["*"]
        if isinstance(patterns, str):
            patterns = [patterns]
        sub = hub.bus.subscribe(patterns)
        try:
            loop = asyncio.get_event_loop()
            while True:
                msg = await loop.run_in_executor(None, _drain, sub)
                if msg is None:
                    # keepalive / liveness probe
                    await ws.send_json({"keepalive": True})
                    continue
                await ws.send_json(msg)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            hub.bus.unsubscribe(sub)
            try:
                await ws.close()
            except Exception:
                pass

    # ---- streamed ops ----
    @app.websocket("/ws/op")
    async def ws_op(ws: WebSocket):
        """Run `rmx <op>` in a project root and stream stdout line-by-line.
        Client sends {root, op, args:[...]} once; server streams {line} then
        {done, code}."""
        await ws.accept()
        try:
            req = json.loads(await ws.receive_text())
        except Exception:
            await ws.close()
            return
        root = Path(req["root"])
        op = req["op"]
        extra = req.get("args") or []
        allowed = {"ingest", "embed", "sync", "vacuum", "checkpoint", "reingest"}
        if op not in allowed:
            await ws.send_json({"error": f"op not allowed: {op}"})
            await ws.close()
            return
        import os
        import sys
        cmd = [sys.executable, "-m", "refmatrix.cli", op, *map(str, extra)]
        env = {**os.environ, "REFMATRIX_ROOT": str(root),
               "RMX_INVOCATION_SOURCE": "internal"}
        proc = await asyncio.create_subprocess_exec(
            *cmd, cwd=str(root.parent),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
        try:
            assert proc.stdout is not None
            async for raw in proc.stdout:
                await ws.send_json({"line": raw.decode(errors="replace").rstrip()})
            code = await proc.wait()
            await ws.send_json({"done": True, "code": code})
        except WebSocketDisconnect:
            proc.kill()
        finally:
            if proc.returncode is None:
                proc.kill()
            try:
                await ws.close()
            except Exception:
                pass

    @app.websocket("/ws/logs")
    async def ws_logs(ws: WebSocket):
        """Tail a project's rmxd.log (or the hub log) live."""
        await ws.accept()
        try:
            req = json.loads(await ws.receive_text())
        except Exception:
            await ws.close()
            return
        root = req.get("root")
        from refmatrix.hub import hub_log_path
        path = (Path(root) / "rmxd.log") if root and root != "hub" else hub_log_path()
        from refmatrix.jsonl_ledger import path_moved
        try:
            f = path.open()
            try:
                f.seek(0, 2)  # tail
                while True:
                    line = f.readline()
                    if line:
                        await ws.send_json({"line": line.rstrip()})
                    elif path_moved(f, path):
                        # task 33.2 D7: rmxd.log rotated (renamed to .1): the old file's last
                        # lines, then the new file
                        for rest in f:
                            await ws.send_json({"line": rest.rstrip()})
                        f.close()
                        f = path.open()
                    else:
                        await asyncio.sleep(0.5)
            finally:
                f.close()
        except (WebSocketDisconnect, FileNotFoundError, OSError):
            pass
        finally:
            try:
                await ws.close()
            except Exception:
                pass

    # ---- cctree: prompt -> action trees for Claude Code sessions ----
    #
    # Rendered LIVE rather than pre-generated. The static-site mode writes the
    # full tool output into every page (a 212-turn session is ~2.6MB), so the
    # whole archive materialized at once is ~100MB of HTML that goes stale the
    # moment a session advances. Parsing is fast enough to do per request.

    def _cc_args(full: bool = False, subagents: bool = True):
        """Render options straight from cctree's own CLI defaults.

        Hand-rolling the namespace here would break the moment a new flag is
        added to the renderer — which it already did — so take the real parser's
        defaults and override only what the request controls.
        """
        from refmatrix import cctree
        return cctree.render_args(full=full, no_subagents=not subagents)

    @app.get("/api/cctree/sessions")
    def cctree_sessions(project: str | None = None):
        """Session rollup: one row per transcript, grouped by real cwd.

        The transcript DIRECTORY name is lossy — Claude Code replaces both `/`
        and `_` with `-`, so `claude_tools` and `claude-tools` collapse to the
        same slug and cannot be told apart. The cwd recorded inside each
        session is the only reliable project key, which is what `stat_session`
        reports and what this groups on.
        """
        from refmatrix import cctree

        rows = []
        for d in cctree.all_projects():
            for s in cctree.sessions_in(d):
                try:
                    st = cctree.stat_session_cached(s)
                except Exception as e:  # a half-written live session
                    rows.append({"session": s.stem, "path": str(s),
                                 "error": f"{type(e).__name__}: {e}"})
                    continue
                if project and st.cwd != project:
                    continue
                rows.append({
                    "session": s.stem, "url": f"/cctree/{s.stem}",
                    "path": str(s), "cwd": st.cwd,
                    "turns": st.turns, "actions": st.actions,
                    "errors": st.errors, "mtime": st.mtime,
                    "subagents": st.subagents, "teammates": st.teammates,
                    "tools": st.tools,
                })
        rows.sort(key=lambda r: r.get("mtime") or 0, reverse=True)
        return {"sessions": rows, "count": len(rows)}

    @app.get("/api/cctree/session/{session_id}")
    def cctree_session_json(session_id: str, subagents: bool = True):
        from refmatrix import cctree

        p = cctree.find_session(session_id)
        if p is None:
            return JSONResponse({"error": f"no session {session_id}"},
                                status_code=404)
        turns, runs = cctree.parse_session(p, expand_subagents=subagents)
        return JSONResponse(json.loads(cctree.to_json(turns, p, runs)))

    @app.get("/cctree")
    def cctree_index():
        """Landing page: every session, grouped by project, linked to its tree."""
        from refmatrix import cctree

        rows, links = [], {}
        for d in cctree.all_projects():
            for s in cctree.sessions_in(d):
                try:
                    st = cctree.stat_session_cached(s)
                except Exception:
                    continue  # skip unparseable rather than 500 the index
                rows.append(st)
                # render_html_index looks links up by `path.stem` (the
                # session uuid), which is also what /cctree/{id} resolves.
                links[s.stem] = f"/cctree/{s.stem}"
        return HTMLResponse(cctree.render_html_index(
            rows, links, "refmatrix — Claude Code session trees"))

    @app.get("/cctree/{session_id}")
    def cctree_session(session_id: str, full: bool = False,
                       subagents: bool = True):
        from refmatrix import cctree

        p = cctree.find_session(session_id)
        if p is None:
            return HTMLResponse(
                f"<h1>404</h1><p>no session {_esc(session_id)}</p>",
                status_code=404)
        turns, runs = cctree.parse_session(p, expand_subagents=subagents)
        return HTMLResponse(
            cctree.render_html(turns, runs, p, _cc_args(full, subagents)))

    # ---- static SPA ----
    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @app.get("/")
        def index():
            idx = STATIC_DIR / "index.html"
            if idx.exists():
                # Cache-bust the SPA assets by app version. StaticFiles sends
                # etag/last-modified, but browsers heuristic-cache JS and skip
                # revalidation on a normal reload — so a UI deploy silently
                # served stale app.js until a hard refresh. Versioning the URL
                # (`?v=<ver>`) makes each release a fresh URL → guaranteed miss;
                # the query string is ignored by StaticFiles when reading disk.
                html = idx.read_text(encoding="utf-8")
                html = html.replace("/static/app.js",
                                    f"/static/app.js?v={_RMX_VERSION}")
                html = html.replace("/static/style.css",
                                    f"/static/style.css?v={_RMX_VERSION}")
                return HTMLResponse(html)
            return JSONResponse({"error": "UI not built"}, status_code=404)

    return app
