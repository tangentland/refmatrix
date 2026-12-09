"""
Incremental sync. Three trigger paths:

- `sync_files(paths)`         — caller hands us the list (hooks)
- `sync_since(git_ref)`       — derive list from `git diff --name-only`
- `flush_queue()`             — drain `.refmatrix/dirty.queue`

All paths route through `_sync_paths`. Missing files purge their entities.
Existing files are re-ingested via the same logic as `rmx ingest`.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable

from refmatrix.ingest import (
    CODE_EXTS,
    DOC_EXTS,
    _ingest_adr_semantics,
    _ingest_markdown_semantics,
    _ingest_pseudo_semantics,
    _ingest_tldr,
    _is_adr_file,
    adr_doc_ids,
    is_gmd_file,
    should_ignore,
)
from refmatrix.store import MemoryOwnershipError, Store
from refmatrix.workdir import current_dir


def _gmd_route_pending(s, path: Path, ext: str) -> bool:
    """Would this file route to GMD, but has never actually been GMD-ingested?

    The mtime gate above means "the previous ingest's output is still current",
    and that premise is false when the ROUTING changed rather than the file. A
    `.md` first indexed by the plain-doc branch got `mark_tracked(mtime)`
    stamped there; if it later becomes GMD-eligible — frontmatter added, or the
    GMD dispatch itself introduced after the fact — its mtime is unchanged, so
    the gate fires and the file NEVER reaches the dispatch below. It stays a
    content-less doc entity forever, because only an edit to the file can
    dislodge it.

    Measured on cliquedb: 199 `.md` files with zero `mentions` edges, 179 of
    them valid GMD, 100% skipped by this gate. That is 43% of the store's
    documents present in the index and unretrievable by their own content.

    Cost is one 512-byte sniff plus one indexed meta lookup, and ONLY for files
    that both sniff as GMD and were going to be skipped anyway.

    A REFUSED file is pending too (task 31.1 fold, bsd-311 r1 B1, ruling L349).
    `rmx ingest` stamps a file its GMD pass skipped (the markdown semantic pass
    runs on it), so the mtime gate then matched, `parse_gmd` here raised
    `GmdFrontmatterError`, and a bare `except` read the raise as "not pending":
    every later sync counted the file `skipped_unchanged`, `rmx sync -f` printed
    `synced +0 ~0 -0` with exit 0, and the queue entry drained. Now a parse that
    raises is PENDING. That covers every `frontmatter_refusal` reason (`parse_gmd`
    raises `GmdFrontmatterError` on the same rule text, and `UnicodeDecodeError`
    on a non-UTF-8 file), so `_sync_one` reaches its pre-check and refuses the
    file, named, on every sync until it is fixed; and any other parse failure,
    which the GMD pass's own per-file guard then skips and `_sync_paths` names in
    `gmd_refused` (step 2 of `#r2-sync-order`). No error is read as "unchanged".
    One rule, one site: a separate `frontmatter_refusal` call here would be a
    second net that hides a mutation of this one. A store error from the hash
    lookup propagates (CLAUDE.md #no-silent-failures).
    """
    if ext not in (".gmd", ".md"):
        return False
    if ext == ".md" and not _is_gmd_file(path):
        return False
    from refmatrix.ingest_gmd import _existing_hash_for, parse_gmd
    try:
        doc = parse_gmd(path)
    except Exception:  # noqa: BLE001 -- pending: refused by `_sync_one`, or named in gmd_refused
        return True
    if doc is None:
        return False
    return _existing_hash_for(s, doc.doc_id, ("memory", "doc")) is None


# One sniff for "carries GMD frontmatter" (bug-216 R11 shares it with the
# built-in include in `ingest.ignore_reason`).
_is_gmd_file = is_gmd_file


QUEUE_FILE = "dirty.queue"


def enqueue(root: Path, paths: list[str]) -> None:
    """Append paths to the dirty queue. Cheap, safe to call from any hook."""
    q = root / QUEUE_FILE
    q.parent.mkdir(parents=True, exist_ok=True)
    with q.open("a") as f:
        for p in paths:
            f.write(p + "\n")


# The `hook` the refused paths' ledger rows name: the edit enqueue's own `_counted` label
# (`hooks._claude_hook_block`), so SessionStart says both under one name.
ENQUEUE_HOOK = "sync enqueue"


def enqueue_owned(root: Path, paths: "list[str]", *, base: "Path | None" = None) -> dict:
    """Append to the dirty queue only the paths the store at `root` owns
    (`discovery.store_owns_path`: its project tree and its project's memory dir); refuse the rest
    and record each as a `hook` row of `<root>/hook_failures.jsonl`, said at the next SessionStart
    (`instructions.failure_report`). A relative path is read against `base` (default the
    project dir, `root.parent`, as the daemon's flush reads it). Returns `{enqueued, refused,
    recorded}`: the refused paths as given and the ledger rows written. With no store dir, nothing
    is enqueued or recorded.

    bug-677 (bsd-350, 2026-12-08; L599, first sight): `enqueue` took any path, so the edit hook
    and the mod's edit observe, which both call the `rmx_sync` verb's `enqueue`, put every path a
    teammate or subagent of the lead's session edited (its littlebig clone, its scratchpad under
    `/private/tmp`) into the dev store's queue, and the next flush indexed it: 809 entities at
    clone paths, 44 under `/private/tmp`. The check sits HERE, the one function the verb and the
    daemon's `enqueue` op share, not in the hook text (0930-CF1's class: a check in generated
    config alone misses the mod). `enqueue` itself stays raw: `flush_queue` re-enqueues what it
    drained, and the stale re-sync enqueues the store's own tracked paths.

    The rows go through `hook_reports.record` (one row per refused path, at most three a call,
    the rest counted as `more`; the same path again within `RMX_HOOK_REPORT_EVERY_S` is said
    once), so a teammate editing one clone file all session adds a row an hour, not one an edit.
    An `OSError` writing a row is RAISED, after the owned paths are enqueued."""
    root = Path(root)
    if not root.is_dir():
        return {"enqueued": 0, "refused": [], "recorded": 0}
    kept, refused = _split_owned(root, paths, Path(base) if base is not None else root.parent)
    if kept:
        enqueue(root, kept)
    recorded = _record_refused(root, refused, ENQUEUE_HOOK, "not enqueued", "PostToolUse")
    return {"enqueued": len(kept), "refused": [p for p, _why in refused], "recorded": recorded}


# The `hook` a flush's refused lines name (bsd-677 S2): lines queued before the check.
FLUSH_HOOK = "sync flush"


def _split_owned(root: Path, paths: "list[str]", base: Path
                 ) -> "tuple[list[str], list[tuple[str, str]]]":
    """(the paths the store at `root` owns, [(path, why not)] for the rest), each path as
    given; a relative one is judged against `base`. THE check of `enqueue_owned` and
    `flush_queue` (bug-677)."""
    from refmatrix import discovery
    kept: "list[str]" = []
    refused: "list[tuple[str, str]]" = []
    for p in paths:
        ap = Path(p)
        if not ap.is_absolute():
            ap = base / ap
        why = discovery.ownership_refusal(root, ap)
        if why is None:
            kept.append(str(p))
        else:
            refused.append((str(p), why))
    return kept, refused


def _record_refused(root: Path, refused: "list[tuple[str, str]]", hook: str, what: str,
                    event: str) -> int:
    """Write each refused path as a `hook` row of `<root>/hook_failures.jsonl` (`<path>: <what>,
    <why>`), said at the next SessionStart; the rows written. An `OSError` is RAISED."""
    if not refused:
        return 0
    from refmatrix import hook_reports
    return hook_reports.record(root, hook, [f"{p}: {what}, {why}" for p, why in refused],
                               exit=0, event=event, kind="hook")


def drain_queue(root: Path) -> list[str]:
    q = root / QUEUE_FILE
    if not q.exists():
        return []
    raw = q.read_text().splitlines()
    q.unlink()
    # dedup, preserve order
    seen, out = set(), []
    for line in raw:
        line = line.strip()
        if line and line not in seen:
            seen.add(line)
            out.append(line)
    return out


def sync_files(s: Store, paths: list[str], project_root: Path | None = None,
               semantic: bool = False,
               cancel_check: Callable[[], bool] | None = None) -> dict:
    return _sync_paths(s, [Path(p) for p in paths], project_root, semantic,
                       cancel_check=cancel_check)


class GitRefError(RuntimeError):
    """`git diff --name-only <ref>` refused: a ref git does not know, a null sha, a range
    with a bad end. Carries the ref, git's exit status and git's own stderr.

    Why (bug-212, 2026-11-11): `changed_since` ran git with `check=True` and let
    `subprocess.CalledProcessError` escape, whose text is the argv and the exit status --
    never git's message. A post-checkout on `git worktree add` (null previous HEAD) printed a
    raw traceback on the committing terminal. The user asked for loud sync failures
    (2026-11-10: "if the sync stops in an error, it needs to fail loudly on the commandline or
    console, not just logs"); loud means one clean line naming the ref and what git said.

    A RuntimeError, so the CLI's daemon-down `--since` branch (which turns RuntimeError into
    a ClickException) needs no second handler; the in-process route names it explicitly; the
    daemon's op dispatcher turns it into `ok:false` with this text, which the CLI prints as
    `Error: daemon sync_since failed: ...`."""

    def __init__(self, git_ref: str, returncode: int, stderr: str):
        self.git_ref = git_ref
        self.returncode = returncode
        self.stderr = stderr
        # One line: an `Error:` line that names the ref and git's message on the SAME line.
        said = " ".join(ln.strip() for ln in stderr.splitlines() if ln.strip())
        super().__init__(f"sync --since {git_ref} failed: git diff exited {returncode}: "
                         f"{said or '(git printed nothing)'}")


# `git diff` in `changed_since` is bounded (bug-212 r4, ruling L82, 2026-11-13): the
# post-commit hook's backgrounded `rmx sync --since` calls it before any store opens, and a
# hanging git (a stuck mount, an fsmonitor) hung that sync silently, forever.
GIT_DIFF_TIMEOUT_S = 10


class GitTimeoutError(RuntimeError):
    """`git diff --name-only <ref>` ran past `GIT_DIFF_TIMEOUT_S` (bug-212 r4, ruling L82,
    2026-11-13). A RuntimeError for the same reason as `GitRefError`: the daemon-down
    `--since` branch turns any RuntimeError into one `Error:` line, the in-process route names
    it explicitly, and the daemon's op dispatcher reports it as `ok:false`."""

    def __init__(self, git_ref: str, project_root: Path, timeout: float):
        self.git_ref = git_ref
        super().__init__(f"sync --since {git_ref} failed: git diff timed out after "
                         f"{timeout:g}s in {project_root}")


def changed_since(project_root: Path, git_ref: str) -> list[Path]:
    """Absolute paths of files changed since `git_ref`
    (`git diff --name-only`). No Store needed, so the CLI can resolve a
    `--since` set to enqueue for the daemon without opening the catalog.

    A ref git rejects raises `GitRefError` (ref + git's stderr), never a bare
    `CalledProcessError` (bug-212, 2026-11-11); a `git diff` past `GIT_DIFF_TIMEOUT_S`
    raises `GitTimeoutError` (bug-212 r4, L82)."""
    project_root = Path(project_root).resolve()
    if shutil.which("git") is None:
        raise RuntimeError("git not on PATH")
    try:
        out = subprocess.run(
            ["git", "-C", str(project_root), "diff", "--name-only", git_ref],
            capture_output=True, text=True, timeout=GIT_DIFF_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitTimeoutError(git_ref, project_root, GIT_DIFF_TIMEOUT_S) from exc
    if out.returncode != 0:
        raise GitRefError(git_ref, out.returncode, out.stderr)
    return [project_root / f for f in out.stdout.splitlines() if f.strip()]


# The remedy a vanished cwd names in this module: the library reads the cwd only when its
# caller passed no `project_root` (the CLI and the daemon ops always pass one).
_NO_PROJECT_ROOT = "pass project_root, or run from an existing project directory"


def sync_since(s: Store, git_ref: str, project_root: Path | None = None,
               semantic: bool = False,
               cancel_check: Callable[[], bool] | None = None) -> dict:
    """Sync every path `git diff --name-only <git_ref>` names. With no `project_root` the
    cwd is the project; a vanished cwd raises `workdir.WorkingDirectoryGone`, not a bare
    `FileNotFoundError` naming nothing (bug-212 r1, ch-bsd s-1, 2026-11-11)."""
    project_root = (project_root or current_dir(remedy=_NO_PROJECT_ROOT)).resolve()
    files = changed_since(project_root, git_ref)
    return _sync_paths(s, files, project_root, semantic,
                       cancel_check=cancel_check)


def flush_queue(s: Store, project_root: Path | None = None,
                semantic: bool = False,
                cancel_check: Callable[[], bool] | None = None) -> dict:
    """Drain `dirty.queue` and sync it. Nothing drained is lost (task 26.2,
    ch-bsd r2 #s2-1, 2026-11-10): `drain_queue` unlinks the queue BEFORE the
    sync, so a path refused per path (`memory_ownership_errors`) goes back on
    the queue for the next flush to retry -- the healthy paths of the batch do
    not -- and a batch that raises outright puts EVERY drained path back
    (its one transaction rolled them all back) before re-raising.

    bsd-677 S2 (2026-12-08): each drained line passes the enqueue's ownership check
    (`_split_owned`, against `project_root`, else the store's project dir) before the sync. A line
    an older `rmx` queued before the check, a clone or scratchpad path, is not indexed: it is
    dropped from the queue, written as a `hook` row (`sync flush`), said at the next
    SessionStart, and listed in the report's `refused_outside`."""
    drained = drain_queue(s.root)
    raws, outside = _split_owned(s.root, drained,
                                 Path(project_root) if project_root else s.root.parent)
    try:
        _record_refused(s.root, outside, FLUSH_HOOK, "not synced", "flush")
    except BaseException:
        # Nothing drained is lost: an unwritable ledger puts every drained line back.
        if drained:
            enqueue(s.root, drained)
        raise
    paths = [Path(p) for p in raws]
    try:
        report = _sync_paths(s, paths, project_root, semantic,
                             cancel_check=cancel_check)
    except BaseException:
        if raws:
            enqueue(s.root, raws)
        raise
    refused = [path for path, _msg in sync_refusals(report)]
    # A cancel's unstarted and unfinished paths go back too (bug-669): drained, not (fully)
    # synced, not stamped.
    back = list(dict.fromkeys(
        refused + report.get("unstarted", []) + report.get("unfinished", [])))
    if back:
        enqueue(s.root, back)
    report["requeued"] = len(back)
    report["refused_outside"] = [p for p, _why in outside]
    return report


def sync_refusals(report: dict) -> "list[list[str]]":
    """Every `[path, error]` a sync refused per path: the memory-ownership refusals (26.2 r2
    #s2-1) and the GMD files refused or skipped (`gmd_refused`, task 31.1 R2 `#r2-sync`).

    THE accessor: `refusal_summary`'s callers, `raise_if_refused`, the watch and async-flush
    routes' recorded sync error and `flush_queue`'s re-enqueue all read the report through it,
    so a new kind of per-path refusal cannot reach one surface and miss another (the five
    readers of `memory_ownership_errors` in the 31.1 census)."""
    return ([list(r) for r in report.get("memory_ownership_errors") or []]
            + [list(r) for r in report.get("gmd_refused") or []])


def refusal_summary(refused: "list") -> str:
    """One line naming every path a sync refused and why (the memory and the
    cause, from `MemoryOwnershipError`; a refused GMD file and the parser's
    reason, task 31.1). Shared by the CLI's `Error:` line, the daemon's error
    reply and the recorded daemon sync error, so every surface says the same
    thing (26.2 r2 #s2-1). "Their entities kept" holds for both kinds on the
    sync route: a refused path is never purged, and a file the GMD pass itself
    skipped was not re-derived (its legacy relpath row aside)."""
    parts = [f"{path}: {' '.join(str(msg).split())}" for path, msg in refused]
    return (f"{len(refused)} path(s) refused, their entities kept: " + " | ".join(parts))


class SyncRefusedError(ValueError):
    """A sync committed its healthy paths and refused others per path (26.2 r2 #s2-1; GMD
    files since task 31.1 `#risk-class`). Raised by `raise_if_refused`.

    Its own class: before 31.1 the raise was a `MemoryOwnershipError`, whose name is wrong for
    a refused GMD file. A `ValueError`, as that class is, so a handler of either still sees it;
    the `rmx sync` CLI boundary names both to print one clean `Error:` line."""


def raise_if_refused(report: dict) -> None:
    """Fail loudly AFTER the batch committed (26.2 r2 #s2-1, user requirement
    2026-11-10: "if the sync stops in an error, it needs to fail loudly on the
    commandline or console, not just logs"): the healthy paths are synced, and
    the caller still sees a `SyncRefusedError` naming every refused path."""
    refused = sync_refusals(report)
    if refused:
        # The GMD pass's report rides in the error (bsd-350 B1): on the daemon route the
        # raise replaces the result, and the report's counters would reach no terminal.
        gmd = str(report.get("gmd_report") or "")
        raise SyncRefusedError(refusal_summary(refused) + (f"\n{gmd}" if gmd else ""))


def _sync_one(s: Store, ap: Path, project_root: Path, gmd_paths: list,
              gmd_refused: list) -> str:
    """One path of `_sync_paths`' batch; returns what happened to it: `purged`,
    `none` (nothing to purge / not indexable), `skipped_unchanged`, `gmd`
    (queued on `gmd_paths` for the batch GMD ingest), `refused` (a GMD file
    `frontmatter_refusal` refuses, appended to `gmd_refused`), `added` or
    `updated`.

    Split out of the loop (task 26.2, ch-bsd r2 #s2-1, 2026-11-10) so a
    `MemoryOwnershipError` from any of its `purge_path` calls is refused for
    THIS path only. Every write here follows its purge, so a refused path has
    written nothing."""
    # Honor .refmatrix_ignore (+ built-in dir rules). A path that is or
    # became ignored — e.g. content moved under workflow/ — is purged
    # from the index and skipped, so the concept graph self-cleans on
    # the next sync rather than retaining stale operational nodes.
    if should_ignore(ap, project_root):
        return "purged" if s.purge_path(str(ap)) > 0 else "none"
    ext = ap.suffix.lower()
    is_supported = ext in CODE_EXTS or ext in DOC_EXTS or ext == ".gmd"
    if not ap.exists() or not is_supported:
        return "purged" if s.purge_path(str(ap)) > 0 else "none"

    # Skip unchanged: if the file's on-disk mtime matches what we
    # already indexed, the previous ingest's output is still
    # current and re-extraction would be wasted work.
    try:
        disk_mtime = ap.stat().st_mtime
    except OSError:
        disk_mtime = None
    if disk_mtime is not None:
        cached_mtime = s.get_tracked_mtime(str(ap))
        if (cached_mtime is not None and disk_mtime == cached_mtime
                and not _gmd_route_pending(s, ap, ext)):
            return "skipped_unchanged"

    # GMD dispatch: every .gmd and .md file, plain markdown included, as `rmx ingest` routes
    # it (`ingest._ingest_markdown_gmd`, lenient): one keep path on both routes (bsd-331 B2,
    # the lead's ruling A4 (3)). A plain doc kept in place without the lenient pass kept its
    # anchors' stale `mentions` / `lead` edges until the next ingest. Only the relpath-named
    # `doc` row an older semantic pass made goes first; the doc-id row and its anchors are
    # updated in place by the GMD pass, which removes what the new text no longer names (task
    # 31.1 R6, bug-264: `purge_path` here took the anchors' inbound `rel:` edges on every edit).
    if ext in (".gmd", ".md"):
        # The refusal comes BEFORE any purge (task 31.1 R2 `#r2-sync-order` step 1, ch-bsd
        # r1 B1). Refused here, nothing at the path is purged and it is not put on
        # `gmd_paths`, so it is never "touched": no semantic pass, no `mark_tracked`. Its
        # previous doc row, anchors and relpath row keep their ids, and its unstamped mtime
        # brings it back here, refused again, on every later sync until it is fixed. Asked
        # after the guard's purge instead, the purge would run on every edit and the
        # semantic pass would then stamp the file, so the next sync skipped it silently.
        from refmatrix.ingest_gmd import frontmatter_refusal
        why = frontmatter_refusal(ap)
        if why:
            gmd_refused.append([str(ap), why])
            return "refused"
        # Only the legacy relpath-named row (task 31.1 R6, bug-264; the helper both GMD
        # dispatches share). Since bug-334 the markdown pass names a GMD file's doc by its id
        # (`ingest.markdown_doc_name`), so that row is a twin left by an older sync.
        s.purge_legacy_relpath_doc(_relpath(ap, project_root), str(ap))
        gmd_paths.append(ap)
        return "gmd"

    kind = "code" if ext in CODE_EXTS else "doc"
    rel = _relpath(ap, project_root)
    existed_before = s.get_entity(kind, rel) is not None
    # purge before re-add: drops stale per-function entities and any
    # linkages (semantic mentions, etc.) tied to the previous version.
    # (Markdown never reaches here: the GMD dispatch above keeps its doc in place.)
    if existed_before:
        s.purge_path(str(ap))
    s.upsert_entity(kind=kind, name=rel, path=str(ap))
    s.mark_tracked(str(ap), ap.stat().st_mtime)
    return "updated" if existed_before else "added"


def _sync_paths(
    s: Store,
    paths: list[Path],
    project_root: Path | None,
    semantic: bool,
    *,
    cancel_check: Callable[[], bool] | None = None,
) -> dict:
    # Non-empty only: hook-driven `flush_queue` no-ops against an empty
    # global queue must stay quiet.
    if paths:
        from refmatrix.store import is_memory_only_root
        if is_memory_only_root(s.root):
            raise RuntimeError(
                f"sync refused: {s.root} is the memory-only global store "
                "and does not track filesystem paths. Sync from a project "
                "store instead."
            )
    # The cwd through the shared reader (bug-212 r1, ch-bsd s-1): `sync_files` and
    # `flush_queue` with no `project_root` reach here.
    project_root = (project_root or current_dir(remedy=_NO_PROJECT_ROOT)).resolve()
    added = updated = purged = skipped_unchanged = 0
    failed0 = getattr(s, "vector_delete_failures", 0)
    # Memory-bridge anchors a purge below DECLINED (task 26.2 r1 #b-1,
    # 2026-11-10): `Store.purge_path` keeps them and counts them on the store;
    # the delta is this sync's, reported and logged like a vector-delete failure.
    kept0 = getattr(s, "memory_anchors_kept", 0)
    touched_existing: list[Path] = []
    # The on-disk mtime of each path the walk took, read BEFORE any pass reads its text, for
    # `_stamp_touched` (bug-541): an edit landing mid-sync then leaves the path stale, never
    # stamped over unread content.
    walk_mtimes: dict[str, float] = {}
    gmd_paths: list[Path] = []
    # [path, error] per path refused by `MemoryOwnershipError` (26.2 r2 #s2-1)
    refused: list[list[str]] = []
    # [path, error] per GMD file refused before its purge, or skipped by the GMD pass's own
    # per-file guard (task 31.1 R2 `#r2-sync`, bug-258): read through `sync_refusals`
    gmd_refused: list[list[str]] = []
    cancelled = False
    # Rows the GMD pass removed because the edited text no longer names them
    # (task 31.1 R6): reported like the kept anchors (ruling L305: every route).
    anchors_removed = 0
    anchors_removed_names: list[str] = []

    def _cancelled() -> bool:
        return cancel_check is not None and cancel_check()

    # Whole-batch transaction + cross-file deferred-link buffer.
    # Bundles every write in this sync into one DuckDB transaction (skips
    # per-statement WAL fsync) and accumulates every emitted link into one
    # bulk_link flush at the very end. Combined this turns a per-file
    # round-trip pattern into one batch round-trip — big wins on 100+ file
    # diffs (git post-commit `--since`).
    #
    # NB: this loop deliberately does NOT yield the store lock, and takes no
    # yield_lock/yield_every parameters to suggest otherwise. Releasing
    # _store_lock mid-`s.transaction()` would let another daemon thread see
    # the connection in a half-open state. Reads (via-replica) are the real
    # CLI-priority lever -- they skip _store_lock entirely. Yielding for
    # writes is only safe BETWEEN transactions, which is why `ingest_path`
    # and `ingest_gmd_paths` take those parameters and this does not; the
    # daemon passes them only to those two. They sat dead in four signatures
    # here until task 6.1 (2026-09-16) removed them.
    # Paths a cancel left unstarted (bug-669): never reached by the loop, or gathered for the
    # GMD batch and not begun. Reported, counted in the sync log, and put back on the queue by
    # `flush_queue`, so the next flush takes them.
    unstarted: list[str] = []
    gmd_report, gmd_counts, gmd_tokens = "", {}, ""
    with s.transaction(), s.deferred_links():
        for i, p in enumerate(paths):
            if _cancelled():
                cancelled = True
                unstarted.extend(str(q) for q in paths[i:])
                break
            # Resolve so symlinked roots like /tmp -> /private/tmp on macOS
            # don't break relative_to() against the resolved project_root.
            ap = (p if p.is_absolute() else project_root / p).resolve()
            try:
                outcome = _sync_one(s, ap, project_root, gmd_paths, gmd_refused)
            except MemoryOwnershipError as exc:
                # Refused PER PATH (task 26.2, ch-bsd r2 #s2-1, 2026-11-10):
                # `purge_path` raises before it deletes anything, so this
                # path's entities are intact; recording it and going on keeps
                # one unreadable memory row from rolling back every other path
                # in the batch. Named in the report; every caller fails loudly
                # on it (`raise_if_refused`, the daemon's recorded sync error).
                refused.append([str(ap), str(exc)])
                continue
            if outcome in ("gmd", "added", "updated"):
                try:
                    walk_mtimes[str(ap)] = ap.stat().st_mtime
                except OSError:
                    pass    # gone mid-walk: no stamp, so the next sync purges it
            if outcome == "purged":
                purged += 1
            elif outcome == "skipped_unchanged":
                skipped_unchanged += 1
            elif outcome in ("added", "updated"):
                if outcome == "added":
                    added += 1
                else:
                    updated += 1
                touched_existing.append(ap)

        # Batch GMD ingest so cross-doc refs in the same sync resolve correctly. The cancel
        # is checked per doc inside the batch (bug-669, bsd-331 pass 2 P2-S1): a cancel stops
        # it between docs, the docs it began finish, and the gathered ones it did not begin are
        # unstarted (reported and re-queued, not stamped). A cancel before the batch begins
        # none of them.
        if gmd_paths:
            from refmatrix.ingest_gmd import ingest_gmd_paths
            gmd_stats = ingest_gmd_paths(s, gmd_paths, lenient=True,
                                         project_root=project_root,
                                         cancel_check=_cancelled)
            if gmd_stats.cancelled_unstarted:
                cancelled = True
                unstarted.extend(str(q) for q in gmd_stats.cancelled_unstarted)
            added += gmd_stats.docs
            anchors_removed += gmd_stats.anchors_removed
            anchors_removed_names.extend(gmd_stats.anchors_removed_names)
            # A file the GMD pass refused (L322) is refused like `_sync_one`'s
            # refusals: named in the report, not touched (no semantic pass, no
            # mtime stamp), so the flush re-queues it and the next sync retries.
            refused.extend([list(r) for r in gmd_stats.memory_ownership_refused])
            refused_gmd = {r[0] for r in gmd_stats.memory_ownership_refused}
            # A path the pass's per-file guard skipped for a reason the pre-check does not
            # know (task 31.1 `#r2-sync-order` step 2): refused, named, and NOT touched, so
            # no semantic pass stamps it and the next sync refuses it again. Before 31.1 it
            # was dropped with nothing said (bug-258) and stamped, so it stayed dropped.
            for sp, err in gmd_stats.skipped_unparseable:
                gmd_refused.append([str(sp), err])
                refused_gmd.add(str(sp))
            # The pass's whole report, in its own words, and its counters (bsd-350 B1,
            # 2026-12-08): the fields copied above were chosen one by one, and every counter
            # not chosen (`commit_unresolved` among them) reached no route. `rmx sync` prints
            # `gmd_report` (`cli._say_gmd_report`); a refusal's error carries it too.
            gmd_report = gmd_stats.report()
            gmd_counts = gmd_stats.as_dict()
            # ...and on this function's `sync.log` line, which the daemon's watch flush and the
            # edit hook's async flush write and print nothing else (bsd-350 B1 pass 2): every
            # nonzero counter as ` <name>=<n>`, but those the line already says in its own
            # tokens (`anchors_removed`, `memory_ownership_refused`, the cancelled paths).
            gmd_tokens = gmd_stats.log_tokens(skip=(
                "anchors_removed", "anchors_removed_names", "memory_ownership_refused",
                "cancelled_unstarted"))
            not_begun = {str(q) for q in gmd_stats.cancelled_unstarted}
            touched_existing.extend(ap for ap in gmd_paths
                                    if str(ap) not in refused_gmd and str(ap) not in not_begun)

        # Refresh tldr-derived linkages only when at least one .py file
        # was touched. Doc-only commits (the common case for an ADR /
        # design-doc heavy repo) skip the 5-10 MB call_graph.json rewalk
        # entirely.
        py_touched = any(ap.suffix.lower() == ".py" for ap in touched_existing)
        cache = project_root / ".tldr" / "cache" / "call_graph.json"
        if py_touched and cache.exists() and not _cancelled():
            _ingest_tldr(s, project_root)

        # Per-file semantic extraction for markdown + pseudocode. All emitted
        # links accumulate into the single outer deferred_links buffer.
        md_touched = [ap for ap in touched_existing if ap.suffix.lower() == ".md"]
        pseudo_touched = [ap for ap in touched_existing if ap.suffix.lower() == ".pseudo"]

        for ap in pseudo_touched:
            if _cancelled():
                cancelled = True
                break
            _ingest_pseudo_semantics(s, ap, project_root)

        if md_touched and not _cancelled():
            adr_touched = [ap for ap in md_touched if _is_adr_file(ap) is not None]
            # THE ADR lookup `rmx ingest` uses, by the GMD pass's doc row (bsd-331 B1: a
            # lookup by relpath name or `name LIKE '%/adr/%'` found no GMD ADR, so a sync of a
            # citer unlinked its ADR cross-reference).
            adr_num_to_eid = adr_doc_ids(
                s, [(ap, _relpath(ap, project_root)) for ap in adr_touched])

            for ap in adr_touched:
                if _cancelled():
                    cancelled = True
                    break
                _ingest_adr_semantics(s, ap, project_root, adr_num_to_eid)

            for ap in md_touched:
                if _cancelled():
                    cancelled = True
                    break
                if _is_adr_file(ap) is not None:
                    continue
                _ingest_markdown_semantics(s, ap, project_root, adr_num_to_eid)

        if semantic and not _cancelled():
            # BULK, as full ingest does (bug-093): build each file's record off
            # the store, then apply them with batched upserts. The per-row
            # `_ingest_python_semantics` issued one INSERT ... ON CONFLICT per
            # docstring keyword under `_store_lock`; a watch re-sync of cli.py
            # held the lock for minutes and the hub watchdog killed the daemon.
            from refmatrix.ingest import _build_python_semantic_record
            from refmatrix.ingest_records import bulk_apply_records
            records = []
            for ap in touched_existing:
                if _cancelled():
                    cancelled = True
                    break
                if ap.suffix.lower() == ".py":
                    records.append(_build_python_semantic_record(ap, project_root))
            if records and not cancelled:
                bulk_apply_records(s, records)

        # Every touched path is stamped here, once, in the batch's transaction (bug-541). A
        # cancelled batch stamps nothing: its paths stay behind, and `unfinished` below re-queues
        # them.
        if not cancelled and not _cancelled():
            _stamp_touched(s, touched_existing, walk_mtimes)

    # A cancel can also stop a touched path's later pass (the markdown semantic pass that
    # stamps it): such a path is `unfinished`, and is re-queued with the unstarted ones, so no
    # cancelled path waits for its next edit (bug-669).
    unfinished: list[str] = []
    if cancelled:
        for ap in touched_existing:
            try:
                disk = ap.stat().st_mtime
            except OSError:
                continue
            if s.get_tracked_mtime(str(ap)) != disk:
                unfinished.append(str(ap))
    vector_delete_failed = getattr(s, "vector_delete_failures", 0) - failed0
    memory_anchors_kept = getattr(s, "memory_anchors_kept", 0) - kept0
    report = {"added": added, "updated": updated, "purged": purged,
              "touched": len(touched_existing), "cancelled": cancelled,
              "unstarted": unstarted, "unfinished": unfinished,
              "vector_delete_failed": vector_delete_failed,
              "memory_anchors_kept": memory_anchors_kept,
              "anchors_removed": anchors_removed,
              "anchors_removed_names": anchors_removed_names,
              "memory_ownership_errors": refused,
              "gmd_refused": gmd_refused,
              "gmd_report": gmd_report, "gmd_stats": gmd_counts}
    s.append_sync_log(
        f"{time.strftime('%Y-%m-%dT%H:%M:%S')} "
        f"paths={len(paths)} +{added} ~{updated} -{purged} touched={len(touched_existing)} "
        f"semantic={semantic}"
        + (f" vector_delete_failed={vector_delete_failed}" if vector_delete_failed else "")
        + (f" memory_anchors_kept={memory_anchors_kept}" if memory_anchors_kept else "")
        + (f" anchors_removed={anchors_removed}" if anchors_removed else "")
        + (f" memory_ownership_refused={len(refused)}" if refused else "")
        + (f" gmd_refused={len(gmd_refused)}" if gmd_refused else "")
        + (f" cancelled unstarted={len(unstarted)}" if unstarted else "")
        + (f" cancelled unfinished={len(unfinished)}" if unfinished else "")
        + gmd_tokens
    )
    return report


def _stamp_touched(s: Store, touched: "list[Path]", walk_mtimes: "dict[str, float]") -> None:
    """Stamp each path `_sync_paths` synced (`mark_tracked` at the mtime the walk read), so
    `rmx stats --stale` (`mtime > last_synced`) stops listing it and the next sync's
    unchanged-skip can see it.

    Why (bug-541, 2026-12-04, seen again 2026-12-08): a GMD `.md` was stamped only by its
    semantic pass's record (`ingest_records.apply_record`), and a pass that builds no record
    stamps nothing. 0.93.2's ADR lookup found no GMD ADR's doc row, so `_build_adr_record`
    returned None: `rmx sync -f docs/adr/0007-...` re-indexed the text (its `#amend-16`
    resolved) and left `last_synced` at 2026-12-02, listed stale on every sync. master's
    lookup (d69e0976) finds the row, yet an ADR whose status weighs 0 (Superseded,
    Deprecated, Rejected) and every `.gmd` file (no semantic pass) still got no stamp. The
    stamp is now this one step for every touched path; the passes' own stamps are no-ops
    beside it. A path a pass already stamped at a newer mtime (edited mid-sync and read
    again) keeps it."""
    for ap in touched:
        m = walk_mtimes.get(str(ap))
        if m is None:
            continue
        cur = s.get_tracked_mtime(str(ap))
        if cur is None or cur < m:
            s.mark_tracked(str(ap), m)


def _relpath(ap: Path, root: Path) -> str:
    try:
        return ap.relative_to(root).as_posix()
    except ValueError:
        return str(ap)
