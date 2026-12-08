"""Plan 36.5's replay: would a scoped-lesson block at agent start have reached the priors of the
measured subagent misses, and at what bytes? (rep-365, Q330, L565)

Why: 36.5 re-specs I1.g so an agent's start carries the gists of live lessons whose code areas
meet the areas of its brief's named files, filtered by the role's mode and ranked by strength,
before the recall. Before that is specced, replay it on every subagent salience and retrieval
miss we have (M7, OPEN/CLOSED, M8, the registry's forward Prior column) in M9's style: the pool
as of each author's dispatch, a provisional area map from file globs, the block at 1, 2 and 4 KB.

Inputs (read-only): this clone's git history (registry, specs, reports, briefs at the cutoff
commit); R365_ROOT/mem (a copy of the memory dir, savestates excluded); R365_ROOT/prompts.json
(the lead's Agent-call prompts, extracted from a copy of the transcripts; never committed).
A1 (L568): R365_ROOT/graph_map.tsv, the lesson entities graph_pull.sh got from
`rmx-master query "mentions:<module>"` on today's store, gives the graph-scoped variant.
Hand inputs here: rows.tsv (each row's authors and priors), prior_gists.tsv (one imperative gist
per prior, <= 160 B). Prints ids, counts, ranks and bytes only; no brief text.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ROOT = Path(os.environ["R365_ROOT"])
MEM = ROOT / "mem"
PROMPTS = json.load(open(ROOT / "prompts.json"))
BUDGETS = (1024, 2048, 4096)
GIST_MAX = 160

# ---------------------------------------------------------------- the provisional area map
# One area per path, first match wins. Registry Families and src modules merged (36.1's job is
# the real map); hub files that nearly every brief names map to no area.
SRC = "src/refmatrix/"
AREA_SRC = {
    "daemon": "daemon verbs_host httpsock scheduler watch learn_queue launchctl session_launchctl "
              "subproc net jsonl_ledger cli/daemon_cmds",
    "hub": "hub bus modelsrv embed_worker models_local embedder reranker cli/hub_cmds",
    "store": "store duckdb_catalog vectors query graphread edge_records ingest_records ingest "
             "replica_merge partitions supersede coref assoc terms taxonomy enrich identifier "
             "stacks fingerprint backend sync cctree cli/catalog_cmds cli/graph_cmds "
             "cli/ingest_cmds cli/removal_cmds cli/vectors_cmds cli/query_cmds",
    "memory": "ingest_gmd memory_index memory_layout handoff promote consolidate gmd_curator "
              "reinforcement cli/memory_cmds cli/state_cmds",
    "stm": "stm stm_capture helix composite session_ingest shell_calls use_observations "
           "agent_ledger telemetry cli/focus_cmds cli/session_cmds",
    "retrieval": "context scan search recall recall_pack kwic pagerank ppr primer "
                 "cli/search_cmds cli/scan_cmds cli/grep_cmds",
    "hooks": "hooks search_hooks instructions checks hook_budget hook_reports hook_writes compose "
             "init_agents practices modgen upgrade switches learn_switch envknob agent_limits brief",
    "mod": "modctl mcp cli/mod_cmds",
    "verbs": "verbs caller discovery workdir cli/__init__ cli/verb_cmds cli/admin_cmds "
             "cli/learn_cmds cli/__main__",
}
MOD_AREA = {m: a for a, ms in AREA_SRC.items() for m in ms.split()}
PREFIX_AREA = [  # (path prefix, area)
    ("src/refmatrix/templates/", "hooks"), ("src/refmatrix/ui/", "hub"), (".claude/", "hooks"),
    ("mod/", "mod"), ("tools/gmd/", "memory"), ("eval/", "retrieval"),
    ("scripts/checks/", "hooks"), ("scripts/check-generated", "hooks"),
    ("scripts/template-versions", "hooks"), ("scripts/gmd_memdir", "memory"),
    ("scripts/lane-", "lanes"), ("scripts/ptest", "lanes"), ("scripts/merge-master", "lanes"),
    ("scripts/test-lane", "lanes"), ("scripts/nightly", "lanes"), ("scripts/agent-", "lanes"),
    ("scripts/littlebig", "lanes"), ("scripts/repo-guards", "lanes"), ("scripts/sandbox", "lanes"),
    ("scripts/gmd-lint", "lanes"), ("scripts/lint-gmd", "lanes"), ("scripts/launchd", "daemon"),
    ("tests/conftest", "lanes"), ("tests/daemons", "lanes"), ("tests/fake_rmx", "lanes"),
    ("tests/devbin", "lanes"), ("tests/sandbox_site", "lanes"), ("tests/held_writer", "lanes"),
    ("scripts/", "process"),
]
TEST_KEYS = [  # substring of a tests/ path -> area, first match wins
    ("lane", "lanes"), ("suite", "lanes"), ("shard", "lanes"), ("isolation", "lanes"),
    ("mod", "mod"), ("mcp", "mod"), ("hook", "hooks"), ("instruction", "hooks"),
    ("check", "hooks"), ("template", "hooks"), ("compos", "hooks"), ("init", "hooks"),
    ("practice", "hooks"), ("switch", "hooks"), ("brief", "hooks"), ("unit", "hooks"),
    ("generated", "hooks"), ("limit", "hooks"), ("gmd", "memory"), ("memory", "memory"),
    ("bridge", "memory"), ("handoff", "memory"), ("savestate", "memory"),
    ("save_state", "memory"), ("compaction", "memory"), ("promote", "memory"),
    ("stm", "stm"), ("focus", "stm"), ("helix", "stm"), ("composite", "stm"),
    ("session", "stm"), ("telemetry", "stm"), ("agent_ledger", "stm"), ("capture", "stm"),
    ("call_log", "stm"), ("daemon", "daemon"), ("reap", "daemon"), ("shutdown", "daemon"),
    ("liveness", "daemon"), ("lock", "daemon"), ("adopt", "daemon"), ("fork", "daemon"),
    ("restart", "daemon"), ("hub", "hub"), ("bus", "hub"), ("embed", "hub"),
    ("rerank", "hub"), ("worker", "hub"), ("model", "hub"), ("context", "retrieval"),
    ("scan", "retrieval"), ("search", "retrieval"), ("recall", "retrieval"),
    ("grep", "retrieval"), ("kwic", "retrieval"), ("primer", "retrieval"),
    ("rank", "retrieval"), ("verb", "verbs"), ("cli", "verbs"), ("discovery", "verbs"),
    ("parity", "verbs"), ("store", "store"), ("duckdb", "store"), ("derive", "store"),
    ("fragment", "store"), ("catalog", "store"), ("graph", "store"), ("ingest", "store"),
    ("dual_write", "store"), ("bulk", "store"), ("replica", "store"), ("partition", "store"),
    ("coref", "store"), ("sync", "store"), ("vector", "store"), ("landing", "store"),
]
HUB_FILES = {
    "workflow/plan-of-plans.md", "handoff.md", "workflow/bug_registry.md", "CLAUDE.md",
    ".claude/PROJECT_PROFILE.md", "workflow/ORCHESTRATION.md", "workflow/agents/operating-rules.md",
    "workflow/bullshit/OPEN.md", "workflow/bullshit/CLOSED.md", "workflow/CONSTITUTION.md",
    "workflow/SELF_AUDIT.md", "workflow/test_mock_registry.md", "workflow/deferral_registry.md",
    "workflow/spec-lessons.md", "workflow/ledger-rulings.md", "workflow/finished/bugs.md",
    "docs/INDEX.md", "docs/architecture/ARCHITECTURE_INDEX.md", "workflow/bullshit/IMPRESSIONS.md",
}
HUB_PREFIX = ("workflow/", "docs/", "scripts/lane-mini", "scripts/lane-local", "scripts/rmx-master",
              "workflow/agents/", "workflow/ledger-rulings", "workflow/review-output/",
              "workflow/implementation_summaries/", "workflow/past_handoffs/")


def area_of(path: str) -> str | None:
    if path in HUB_FILES or path.startswith(HUB_PREFIX):
        return None
    if path.startswith(SRC):
        mod = path[len(SRC):].rsplit(".", 1)[0]
        if mod in MOD_AREA:
            return MOD_AREA[mod]
    if path == SRC + "cli.py":  # the pre-29.5 monolith
        return "verbs"
    for pre, a in PREFIX_AREA[:-1]:
        if path.startswith(pre):
            return a
    if path.startswith("tests/"):
        low = path.lower()
        for k, a in TEST_KEYS:
            if k in low:
                return a
        return None
    for pre, a in PREFIX_AREA[-1:]:
        if path.startswith(pre):
            return a
    return None


PATH = re.compile(r"(?:[\w.\-~]+/)*[\w.\-]+/[\w.\-]+\.(?:py|md|sh|json|toml|ya?ml|txt|jsonl|ts|js)")
PREFIX = re.compile(r"^(?:/Users/[^/]+/claude_tools/refmatrix/|/Users/[^/]+/refmatrix/|"
                    r"~/refmatrix/|/Volumes/littlebig/[^/]+/|\./)")
MODREF = re.compile(r"\b((?:cli/)?[a-z_]+)\.([A-Za-z_]\w*)")
NOT_ATTR = {"md", "log", "json", "jsonl", "txt", "sh", "toml", "yaml", "yml", "ts", "js", "html",
            "css", "lock", "db", "duckdb", "tsv", "off", "on", "env", "plist", "sock", "pid", "gz"}
TESTREF = re.compile(r"\b(test_[a-z0-9_]+)\.py\b")


def git(*args, ok=False):
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    if r.returncode != 0:
        if ok:
            return None
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def paths_in(text: str) -> set[str]:
    out = set()
    for m in PATH.findall(text):
        out.add(PREFIX.sub("", m))
    for m, attr in MODREF.findall(text):
        if m in MOD_AREA and attr not in NOT_ATTR:
            out.add(SRC + m + ".py")
    for m in TESTREF.findall(text):
        out.add("tests/" + m + ".py")
    return out


def mod_of(path: str) -> str | None:
    """The fine grain: one area per src module (cli members apart), else the coarse area."""
    a = area_of(path)
    if a and path.startswith(SRC) and not path.startswith(SRC + "templates/"):
        return path[len(SRC):].rsplit(".", 1)[0]
    return a


def mods_in(text: str) -> set[str]:
    return {a for a in (mod_of(p) for p in paths_in(text)) if a}


def areas_in(text: str) -> set[str]:
    return {a for a in (area_of(p) for p in paths_in(text)) if a}


# ---------------------------------------------------------------- dates and commits
def ts_of(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


@lru_cache(None)
def commit_at(ts: float) -> str:
    iso = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sha = git("rev-list", "-1", "--first-parent", f"--before={iso}", "master").strip()
    if not sha:
        raise SystemExit(f"no master commit before {iso}")
    return sha


@lru_cache(None)
def show(sha: str, path: str) -> str | None:
    return git("show", f"{sha}:{path}", ok=True)


@lru_cache(None)
def tree(sha: str) -> tuple[str, ...]:
    return tuple(git("ls-tree", "-r", "--name-only", sha).split())


@lru_cache(None)
def add_date(path: str) -> str:
    out = git("log", "--diff-filter=A", "--format=%ad", "--date=short", "--", path, ok=True) or ""
    out = out.split()
    return out[-1] if out else "9999-12-31"


# ---------------------------------------------------------------- the reports (sightings)
REPORT_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
KEY = re.compile(r"(impression_bsd_\w+|imp-[\w-]+|bug-\d+|(?:feedback|project|reference)_\w+|"
                 r"bsd-pattern-[\w-]+|\d{4}-\d{2}-\d{2}-pattern-[\w-]+)")


def load_reports():
    """{key: sorted [report date]} over workflow/bullshit/*.md reports (one sighting per report)."""
    seen = defaultdict(set)
    for p in (REPO / "workflow" / "bullshit").glob("*.md"):
        if p.name in ("OPEN.md", "CLOSED.md", "IMPRESSIONS.md", "IMPRESSION_ANCHORS.md", "INDEX.md"):
            continue
        m = REPORT_DATE.match(p.name)
        d = m.group(1) if m else add_date(str(p.relative_to(REPO)))
        for k in set(KEY.findall(p.read_text(errors="replace"))):
            seen[k.lower()].add((d, p.name))
    return seen


# ---------------------------------------------------------------- the pool
def first_sentence(t: str) -> str:
    t = re.sub(r"\{#[\w-]+\}", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    s = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0]
    return s


def cap(s: str, n: int = GIST_MAX) -> str:
    b = s.encode()
    if len(b) <= n:
        return s
    return b[: n - 3].decode(errors="ignore").rstrip() + "..."


def fm(text: str, key: str) -> str | None:
    m = re.search(rf"^\s*{key}:\s*\"?([^\"\n]+)\"?\s*$", text, re.M)
    return m.group(1).strip() if m else None


def body(text: str) -> str:
    parts = text.split("\n---\n", 1)
    return parts[1] if text.startswith("---") and len(parts) == 2 else text


M9 = REPO / "workflow" / "measurements" / "impression-routes-2026-11-25"
M9_GISTS = dict(l.rstrip("\n").split("\t", 1) for l in open(M9 / "lesson_gists.tsv") if "\t" in l)


def bullet_blocks(t: str):
    """(text, anchor) per `- ` bullet carrying an `{#imp-...}` anchor; a bullet runs to the next
    bullet, heading or blank line, so wrapped bullets keep their anchor."""
    out, cur = [], None
    for line in t.splitlines() + [""]:
        if re.match(r"^\s*-\s", line) or line.startswith("#") or not line.strip():
            if cur:
                m = re.search(r"\{#(imp-[\w-]+)\}", cur)
                if m:
                    out.append((re.sub(r"^\s*-\s*", "", cur), m.group(1)))
            cur = line if re.match(r"^\s*-\s", line) else None
        elif cur is not None:
            cur += " " + line.strip()
    return out


def load_memory_items():
    """Impression lessons (standalone and ledger bullets), feedback, facts, from the copy."""
    items = []
    for p in sorted(MEM.rglob("*.md")):
        if p.name == "MEMORY.md" or "savestates" in p.parts:
            continue
        t = p.read_text(errors="replace")
        iid = fm(t, "id") or p.stem
        mtype = fm(t, "type") or ""
        created = fm(t, "created") or "0000-00-00"  # no created: predates the frontmatter rule
        title = fm(t, "title") or iid
        bullets = bullet_blocks(t)
        if mtype == "impression" or iid.startswith("impression_bsd_"):
            if bullets:
                for line, anc in bullets:
                    dm = re.match(r"(\d{4}-\d{2}-\d{2})", line)
                    key = f"{iid}#{anc}"
                    items.append({"key": key, "kind": "impression", "created": dm.group(1) if dm else created,
                                  "text": line, "src": line, "gist": cap(M9_GISTS.get(key) or first_sentence(re.sub(r"^\d{4}-\d{2}-\d{2}\s*\([^)]*\):\s*", "", line))),
                                  "alias": [anc]})
            else:
                items.append({"key": iid, "kind": "impression", "created": created, "text": t, "src": body(t),
                              "gist": cap(M9_GISTS.get(iid) or title), "alias": [iid]})
        elif mtype == "feedback" or iid.startswith("feedback_"):
            items.append({"key": iid, "kind": "feedback", "created": created, "text": t, "src": body(t),
                          "gist": cap(title), "alias": [iid]})
        elif mtype in ("project", "reference") or iid.startswith(("project_", "reference_")):
            items.append({"key": iid, "kind": "fact", "created": created, "text": t, "src": body(t),
                          "gist": cap(title), "alias": [iid]})
    return items


def load_repo_items(sha: str):
    """Items whose files are in git, as of `sha`: IMPRESSIONS.md bullets, PATTERN docs, registry
    rows (bug_registry + finished/bugs), spec lessons."""
    items = []
    t = show(sha, "workflow/bullshit/IMPRESSIONS.md") or ""
    for line, anc in bullet_blocks(t):  # read at the cut commit, so present = available
        items.append({"key": f"bsd-impressions#{anc}", "kind": "impression",
                      "created": "0000-00-00", "text": line, "src": line,
                      "gist": cap(first_sentence(re.sub(r"^\d{4}-\d{2}-\d{2}\s*\([^)]*\):\s*", "", line))),
                      "alias": [anc]})
    for path in tree(sha):
        if path.startswith("workflow/bullshit/") and "PATTERN" in path:
            pt = show(sha, path) or ""
            pid = (fm(pt, "id") or Path(path).stem).lower()
            items.append({"key": pid, "kind": "classfix", "created": "0000-00-00", "text": pt, "src": body(pt),
                          "gist": cap(fm(pt, "title") or pid), "alias": [pid]})
    for path in ("workflow/bug_registry.md", "workflow/finished/bugs.md"):
        for d in registry_rows(show(sha, path) or ""):
            items.append({"key": d["id"], "kind": "registry", "created": "0000-00-00",
                          "text": d["files"], "src": d["full"], "seen": d["seen"], "alias": [d["id"]],
                          "gist": cap(first_sentence(d["rc"]) or d["id"]), "family": d["family"]})
    st = show(sha, "workflow/spec-lessons.md") or ""
    for line, anc in re.findall(r"^\s*(?:-|\d+\.)\s*(.*\{#([\w-]+)\}.*)$", st, re.M):
        items.append({"key": f"spec-lessons#{anc}", "kind": "speclesson", "created": "0000-00-00",
                      "text": line, "src": line, "gist": cap(first_sentence(line)), "alias": [anc]})
    return items


def registry_rows(rt: str):
    """Rows of a bug registry in either form: the old table (a header naming File(s)) or the
    section form (`### bug-N {#bug-N}` with `- **Files:**`, `- **Root cause:**`, `- **Seen:**`)."""
    out, hdr = {}, None
    for line in rt.splitlines():
        if line.startswith("| ID") or line.startswith("| id "):
            hdr = [c.strip() for c in line.strip().strip("|").split("|")]
            continue
        if line.startswith("| bug-") and hdr and any(h.startswith("File") for h in hdr):
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            d = dict(zip(hdr, c))
            fcol = next(h for h in hdr if h.startswith("File"))
            rc = next((d[h] for h in hdr if h.lower().startswith("root")), "")
            m = re.match(r"\d+", d.get("Seen", "") or "")
            out[c[0]] = {"id": c[0], "files": d.get(fcol, ""), "rc": rc, "full": line,
                         "seen": int(m.group(0)) if m else 1, "family": d.get("Family")}
    for m in re.finditer(r"^### (bug-\d+) \{#bug-\d+\}\n(.*?)(?=^### |\Z)", rt, re.M | re.S):
        sec = m.group(2)
        f = re.search(r"^- \*\*Files?:\*\*\s*(.*)$", sec, re.M)
        rc = re.search(r"^- \*\*Root cause:\*\*\s*(.*)$", sec, re.M)
        sn = re.search(r"^- \*\*Seen:\*\*\s*(\d+)(?:.*?family\s+([\w-]+))?", sec, re.M)
        out[m.group(1)] = {"id": m.group(1), "files": f.group(1) if f else "", "rc": rc.group(1) if rc else "",
                           "full": sec, "seen": int(sn.group(1)) if sn else 1,
                           "family": sn.group(2) if sn else None}
    return list(out.values())


# ---------------------------------------------------------------- rows, briefs, cues
def tsv(name):
    rows = []
    for l in open(HERE / name):
        if l.startswith("#") or not l.strip():
            continue
        rows.append(l.rstrip("\n").split("\t"))
    return rows


ROLE_MODE = {"ch-test-engineer": "building", "ch-implementer": "building", "ch-builder": "building",
             "general-purpose": "building", "ch-architect": "specifying", "ch-doc-writer": "building"}
MODE_KINDS = {  # plan-36 #modes "admits first", read as a kind filter (the literal reading)
    "building": {"impression", "classfix", "registry", "feedback"},
    "specifying": {"speclesson", "feedback"},
}
VARIANTS = [(False, True, False), (True, True, False), (False, False, False), (False, True, True),
            (True, True, True), (False, False, True)]  # (mode filter, area-free tier, fine areas)
ALL_KINDS = {"impression", "classfix", "registry", "feedback", "fact", "speclesson"}


def author_info(name: str):
    calls = sorted(PROMPTS.get(name, []), key=lambda c: c["ts"] or "9999")
    calls = [c for c in calls if c["ts"]] or calls
    if not calls:
        own = REPO / "workflow" / "agents" / f"{name}.md"
        if own.exists():  # a brief file with no Agent call in the transcripts: its add commit
            sha = git("log", "--diff-filter=A", "--format=%H %ct", "--", str(own.relative_to(REPO))).split()
            if sha:
                return {"ts": float(sha[-1]) + 1, "type": "ch-implementer", "prompt": ""}
        return None
    c = calls[0]
    ts = ts_of(c["ts"]) if c["ts"] else None
    return {"ts": ts, "type": c["type"], "prompt": c["prompt"]}


def cue(name: str, info: dict, hop: bool):
    sha = commit_at(info["ts"])
    text = info["prompt"]
    own = show(sha, f"workflow/agents/{name}.md")
    if own:
        text += "\n" + own
    files = paths_in(text)
    if hop:
        for p in list(files):
            if (p.startswith("workflow/plans/") or p.startswith("docs/adr/")) and p.endswith(".md"):
                st = show(sha, p)
                if st:
                    files |= paths_in(st)
        # a spec named by id (task-..., plan-...) rather than by path
        for sid in set(re.findall(r"\b(task-[\w.\-]+?)(?:#|\b)", text)):
            for p in tree(sha):
                if p.startswith("workflow/plans/") and Path(p).stem == sid:
                    st = show(sha, p)
                    if st:
                        files |= paths_in(st)
    return ({a for a in (area_of(p) for p in files) if a},
            {a for a in (mod_of(p) for p in files) if a})


def cue_full(name: str, info: dict):
    """A5: the one-hop cue's named files and its text (prompt, agent file, the specs and plans
    the hop reaches), at the cut."""
    sha = commit_at(info["ts"])
    text = info["prompt"]
    own = show(sha, f"workflow/agents/{name}.md")
    if own:
        text += "\n" + own
    files = paths_in(text)
    parts = [text]
    hop = [p for p in list(files) if (p.startswith("workflow/plans/") or p.startswith("docs/adr/"))
           and p.endswith(".md")]
    for sid in set(re.findall(r"\b(task-[\w.\-]+?)(?:#|\b)", text)):
        hop += [p for p in tree(sha) if p.startswith("workflow/plans/") and Path(p).stem == sid]
    for p in dict.fromkeys(hop):
        st = show(sha, p)
        if st:
            files |= paths_in(st)
            parts.append(st)
    return files, "\n".join(parts)


def is_hub(path: str) -> bool:
    return path in HUB_FILES or path.startswith(HUB_PREFIX)


def defect_paths(rid: str, head_reg: dict) -> set[str]:
    """The defect's own files, for the 'items on the defect's area' count: a registry row's
    Files cell; a ch-bsd row's finding and evidence cells plus the Files of every bug id they
    name; failing both, the src/tests/scripts files of its `fixed <sha>` commit."""
    if rid.startswith("bug-"):
        return paths_in(head_reg.get(rid, {}).get("files", ""))
    text = ""
    for f in ("workflow/bullshit/CLOSED.md", "workflow/bullshit/OPEN.md"):
        for line in open(REPO / f):
            if line.startswith(f"| {rid} "):
                text = line
    out = paths_in(text)
    for b in set(re.findall(r"bug-\d+", text)):
        out |= paths_in(head_reg.get(b, {}).get("files", ""))
    if not {p for p in out if area_of(p)}:
        for sha in re.findall(r"fixed `([0-9a-f]{7,40})`", text):
            names = git("show", "--name-only", "--format=", sha, ok=True) or ""
            out |= {n for n in names.split() if n.startswith(("src/", "tests/", "scripts/", "mod/"))}
    return out


AREA_NAMES = {"lanes", "process", "mod", "memory", "retrieval"}  # coarse areas that are not modules


STRENGTH = os.environ.get("STRENGTH", "final")


def registry_citations(sha: str) -> dict:
    """{key: set of registry row ids whose row text names it}, at the cut commit."""
    out = defaultdict(set)
    for path in ("workflow/bug_registry.md", "workflow/finished/bugs.md"):
        rt = show(sha, path) or ""
        for line in rt.splitlines():
            if line.startswith("| bug-"):
                rid = line.split("|")[1].strip()
                for k in set(KEY.findall(line)):
                    out[k.lower()].add(rid)
        for m in re.finditer(r"^### (bug-\d+) \{#bug-\d+\}\n(.*?)(?=^### |\Z)", rt, re.M | re.S):
            for k in set(KEY.findall(m.group(2))):
                out[k.lower()].add(m.group(1))
    return out


def load_graph():
    """A1 (L568): {module concept: set of pool keys} from R365_ROOT/graph_map.tsv, the lesson
    entities `rmx-master query "mentions:<module>"` returned on today's store (graph_pull.sh)."""
    path = ROOT / "graph_map.tsv"
    if not path.exists():
        return None
    g = defaultdict(set)
    for line in open(path):
        c, name = line.rstrip("\n").split("\t", 1)
        doc, _, anc = name.partition("#")
        if doc in ("bug_registry", "finished-bugs") and anc.startswith("bug-"):
            g[c].add(anc)
        elif doc == "bsd-impressions" and anc.startswith("imp-"):
            g[c].add(name)
        elif doc.startswith("impression_bsd_ledger_"):
            if anc.startswith("imp-"):  # a ledger's whole-file mention (#bullets) is not a lesson
                g[c].add(name)
        elif doc.startswith(("impression_bsd_", "feedback_", "project_", "reference_")):
            g[c].add(doc)
        elif "pattern" in doc.lower():
            g[c].add(doc.lower())
    return g


def graph_concepts(mods: set[str]) -> set[str]:
    out = set()
    for m in mods:
        if m in AREA_NAMES:
            continue
        m = m.replace("cli/", "")
        out.add("cli" if m == "__init__" else m)
    return out


def main():
    reports = load_reports()
    graph = load_graph()
    head_reg = {d["id"]: d for f in ("workflow/bug_registry.md", "workflow/finished/bugs.md")
                for d in registry_rows((REPO / f).read_text())}
    mem_items = load_memory_items()
    rows = tsv("rows.tsv")
    gists = {k: g for k, g in tsv("prior_gists.tsv")}
    for k, g in gists.items():
        if len(g.encode()) > GIST_MAX:
            raise SystemExit(f"gist over {GIST_MAX} B: {k}")
    repo_cache, reg_cites = {}, {}
    results = []
    ranker, reg_cut = None, {}
    if os.environ.get("A5"):
        import ranking
        pattern_ids = {}
        for pth in (REPO / "workflow" / "bullshit").glob("*PATTERN*.md"):
            pattern_ids[pth.name] = (fm(pth.read_text(), "id") or pth.stem).lower()
        store = ranking.Store(ROOT / "catalog-copy.duckdb", pattern_ids)
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("BAAI/bge-small-en-v1.5")
        ranker = ranking.Ranker(store, ranking.load_classes(M9, MEM),
                                {k: d["family"] for k, d in head_reg.items()},
                                lambda ts: model.encode(ts, batch_size=64, normalize_embeddings=True))
        print(f"A5 store: {len(store.links)} lessons with links, {len(store.functions)} functions",
              file=sys.stderr)
    for r in rows:
        rid, source, cls, authors, priors, dfiles = (r + [""] * 6)[:6]
        priors = [p for p in priors.split("|") if p]
        pool_priors = [p for p in priors if not p.startswith("NOPOOL:")]
        dpaths = set(p for p in dfiles.split(",") if p) or defect_paths(rid, head_reg)
        defect_areas = {a for a in (area_of(p) for p in dpaths) if a}
        row = {"id": rid, "source": source, "class": cls, "priors": priors, "authors": [],
               "defect_areas": sorted(defect_areas)}
        for name in [a for a in authors.split(",") if a]:
            info = author_info(name)
            if not info or not info["ts"]:
                row["authors"].append({"name": name, "missing": True})
                continue
            sha = commit_at(info["ts"])
            cut_date = datetime.fromtimestamp(info["ts"], timezone.utc).strftime("%Y-%m-%d")
            if sha not in repo_cache:
                repo_cache[sha] = load_repo_items(sha)
            pool = [dict(it) for it in mem_items if it["created"] < cut_date] + \
                   [dict(it) for it in repo_cache[sha] if it["created"] < cut_date or it["created"] == "0000-00-00"]
            if sha not in reg_cites:
                reg_cites[sha] = registry_citations(sha)
            for it in pool:
                # final rule: a registry row's Seen; else 1 + distinct reports citing it.
                # STRENGTH=ratified (A2's record): 1 + distinct reports and registry rows citing
                # it before the cut, + Seen - 1 for a registry row, on one scale.
                sight = set()
                for a in it["alias"]:
                    sight |= {n for d, n in reports.get(a.lower(), ()) if d < cut_date}
                if STRENGTH == "ratified":
                    rows_citing = set()
                    for a in it["alias"]:
                        rows_citing |= reg_cites[sha].get(a.lower(), set()) - {it["key"]}
                    it["strength"] = 1 + len(sight) + len(rows_citing) + (it.get("seen", 1) - 1 if it["kind"] == "registry" else 0)
                elif it["kind"] == "registry":
                    it["strength"] = it.get("seen", 1)
                else:
                    it["strength"] = 1 + len(sight)
                it["areas"] = areas_in(it["text"])
                it["mods"] = mods_in(it["text"])
                if it["key"] in gists:
                    it["gist"] = gists[it["key"]]
                if ranker is not None:
                    src = it.get("src", it["text"])
                    it["doc"] = it["gist"] + " " + src.encode()[:600].decode(errors="ignore")
                    it["derived_mods"] = {Path(p).stem.lower().lstrip("_") for p in paths_in(src)}
                    it["idents"] = ranking.idents(src)
            keys = {it["key"] for it in pool}
            mode = ROLE_MODE.get(info["type"], "building")
            if name.startswith("arch-"):
                mode = "specifying"
            arow = {"name": name, "mode": mode, "cut": cut_date, "sha": sha[:8],
                    "prior_avail": {p: (p in keys) for p in pool_priors}, "v": {}}
            for hop in (False, True):
                areas_c, areas_f = cue(name, info, hop)
                if graph is not None:  # A1: the graph-scoped block, ranked by strength
                    reach = set().union(*[graph.get(c, set()) for c in graph_concepts(areas_f)])
                    gc = sorted(((-it["strength"], it["key"], it) for it in pool if it["key"] in reach),
                                key=lambda x: x[:2])
                    grank = {c[1]: i + 1 for i, c in enumerate(gc)}
                    for b in BUDGETS:
                        used = len("Lessons for this brief's areas (gist, id):\n".encode())
                        ks = set()
                        for c in gc:
                            n = len(f"- {c[2]['gist']} ({c[1].replace('impression_bsd_', '')})\n".encode())
                            if used + n > b:
                                break
                            used += n
                            ks.add(c[1])
                        arow["v"][f"graph-hop{int(hop)}-{b}"] = {
                            "hit": [p for p in pool_priors if p in ks], "bytes": used, "items": len(ks),
                            "rank": {p: grank.get(p) for p in pool_priors}, "cand": len(gc),
                            "reach": {p: (p in reach) for p in pool_priors}}
                if ranker is not None and hop:
                    if sha not in reg_cut:
                        reg_cut[sha] = {d["id"]: d for f in ("workflow/bug_registry.md", "workflow/finished/bugs.md")
                                        for d in registry_rows(show(sha, f) or "")}
                    cfiles, ctext = cue_full(name, info)
                    U = {it["key"] for it in pool if (it["areas"] & areas_c) or not it["areas"]} | reach
                    orders = ranker.rank_all(pool, U, ctext, cfiles, graph_concepts(areas_f),
                                             reg_cut[sha], paths_in, is_hub)
                    arow["a5_diag"] = ranker.last
                    gl = {it["key"]: it["gist"] for it in pool}
                    for oname, keys in orders.items():
                        rk = {k: i + 1 for i, k in enumerate(keys)}
                        for b in (2048, 4096):
                            used = len("Lessons for this brief's areas (gist, id):\n".encode())
                            ks = set()
                            for k in keys:
                                n = len(f"- {gl[k]} ({k.replace('impression_bsd_', '')})\n".encode())
                                if used + n > b:
                                    break
                                used += n
                                ks.add(k)
                            arow["v"][f"a5-{oname}-{b}"] = {"hit": [p for p in pool_priors if p in ks],
                                                           "bytes": used, "items": len(ks),
                                                           "rank": {p: rk.get(p) for p in pool_priors}}
                arow["areas_hop" if hop else "areas"] = sorted(areas_c)
                arow["mods_hop" if hop else "mods"] = sorted(areas_f)
                for modef, gen, fine in VARIANTS:
                        areas = areas_f if fine else areas_c
                        akey = "mods" if fine else "areas"
                        kinds = MODE_KINDS[mode] if modef else ALL_KINDS
                        cand = []
                        for it in pool:
                            if it["kind"] not in kinds:
                                continue
                            ov = len(it[akey] & areas)
                            if ov:
                                tier = 0
                            elif not it[akey] and gen:
                                tier = 1
                            else:
                                continue
                            cand.append((tier, -it["strength"], -ov, it["key"], it))
                        cand.sort(key=lambda x: x[:4])
                        rank = {c[3]: i + 1 for i, c in enumerate(cand)}
                        cum, to_prior = len("Lessons for this brief's areas (gist, id):\n".encode()), {}
                        for c in cand:
                            cum += len(f"- {c[4]['gist']} ({c[3].replace('impression_bsd_', '')})\n".encode())
                            if c[3] in pool_priors:
                                to_prior[c[3]] = cum
                        if os.environ.get("DUMP") == name and hop and not modef and gen:
                            print(f"DUMP {name} areas {sorted(areas)} cand {len(cand)}", file=sys.stderr)
                            for c in cand[:25]:
                                print(f"  t{c[0]} s{-c[1]} ov{-c[2]} {c[4]['kind'][:5]} {sorted(c[4]['areas'])} {c[3][:70]}",
                                      file=sys.stderr)
                        for b in BUDGETS:
                            used = len("Lessons for this brief's areas (gist, id):\n".encode())
                            inblock = []
                            for c in cand:
                                it = c[4]
                                line = f"- {it['gist']} ({it['key'].replace('impression_bsd_', '')})\n"
                                n = len(line.encode())
                                if used + n > b:
                                    break
                                used += n
                                inblock.append(it)
                            ks = {it["key"] for it in inblock}
                            bear = sum(1 for it in inblock if it["key"] in pool_priors or
                                       (defect_areas and it["areas"] & defect_areas))
                            arow["v"][f"hop{int(hop)}-mode{int(modef)}-gen{int(gen)}-fine{int(fine)}-{b}"] = {
                                "hit": [p for p in pool_priors if p in ks],
                                "rank": {p: rank.get(p) for p in pool_priors},
                                "bytes_to_prior": {p: to_prior.get(p) for p in pool_priors},
                                "bytes": used, "items": len(inblock), "bear": bear,
                                "cand": len(cand)}
            row["authors"].append(arow)
        results.append(row)
    suffix = ('' if STRENGTH == 'final' else '-' + STRENGTH) + ('-a5' if os.environ.get("A5") else '')
    json.dump(results, open(ROOT / f"replay-results{suffix}.json", "w"),
              indent=1, default=list)
    report(results)


M9_ROWS = {"294a-r1-b-1", "294a-r1-s-1", "315-r1-S4", "31a-spec-r1-B2", "31b-spec-r1-B1",
           "31b-spec-r1-B2", "b318-r1-B1", "cah-r1-b-1", "cah-r1-b-2", "t02-r1-B1", "t02-r1-B2",
           "t03-r1-B1", "t08-r1-S2"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return (max(0.0, c - w), min(1.0, c + w))


def vkey(hop, mode, gen, fine, b):
    return f"hop{hop}-mode{mode}-gen{gen}-fine{fine}-{b}"


def report(results):
    def authors(row):
        return [a for a in row["authors"] if "v" in a]

    def reached(row, key):
        return any(a["v"][key]["hit"] for a in authors(row))

    def best_rank(row, key):
        rs = [r for a in authors(row) for r in a["v"][key]["rank"].values() if r]
        return min(rs) if rs else None

    def avail(row):
        return any(ok for a in authors(row) for ok in a["prior_avail"].values())

    print("rows", len(results), dict(Counter(r["source"] for r in results)))
    joined = [r for r in results if authors(r)]
    print("joined to a brief:", len(joined), "; not joined:",
          [(r["id"], [a["name"] for a in r["authors"]]) for r in results if not authors(r)])
    inpool = [r for r in joined if avail(r)]
    print("prior is a pool item available at the author's cut:", len(inpool))
    why = Counter()
    for r in joined:
        if r not in inpool:
            kinds = [p.split(":")[1].split("(")[0] if p.startswith("NOPOOL:") else "after-cut" for p in r["priors"]]
            k = "after-cut" if "after-cut" in kinds else kinds[0]
            why[k] += 1
            print(f"  out: {r['id']} [{r['class'][:3]}] {k}: {r['priors']}")
    print("  out by kind:", dict(why))
    print()
    variants = [("headline: coarse areas, hop, all kinds, area-free tier", 1, 0, 1, 0),
                ("mode filter", 1, 1, 1, 0), ("no area-free tier", 1, 0, 0, 0),
                ("brief only (no hop)", 0, 0, 1, 0), ("fine areas (module)", 1, 0, 1, 1),
                ("fine areas + mode filter", 1, 1, 1, 1), ("fine areas, no area-free tier", 1, 0, 0, 1),
                ("fine areas, brief only", 0, 0, 1, 1)]
    subsets = [("all in-pool rows", inpool),
               ("retrieval", [r for r in inpool if r["class"] == "retrieval-miss"]),
               ("salience", [r for r in inpool if r["class"] == "salience-miss"]),
               ("M9's 13", [r for r in inpool if r["id"] in M9_ROWS])]
    for label, h, m, g, f in variants:
        print(f"== {label}")
        for sl, sub in subsets:
            cells = []
            for b in BUDGETS:
                key = vkey(h, m, g, f, b)
                k = sum(reached(r, key) for r in sub)
                lo, hi = wilson(k, len(sub))
                cells.append(f"{b // 1024}K {k}/{len(sub)} [{lo:.2f},{hi:.2f}]")
            print(f"  {sl}: " + "; ".join(cells))
        key4 = vkey(h, m, g, f, 4096)
        ranks = sorted(best_rank(r, key4) or 99999 for r in inpool)
        byts = {b: sorted(a["v"][vkey(h, m, g, f, b)]["bytes"] for r in inpool for a in authors(r)) for b in BUDGETS}
        items = {b: sorted(a["v"][vkey(h, m, g, f, b)]["items"] for r in inpool for a in authors(r)) for b in BUDGETS}
        cand = sorted(a["v"][key4]["cand"] for r in inpool for a in authors(r))
        print(f"  best prior rank median {ranks[len(ranks) // 2]}; ranks <= 10: {sum(x <= 10 for x in ranks)}, "
              f"<= 30: {sum(x <= 30 for x in ranks)}, <= 100: {sum(x <= 100 for x in ranks)}, unranked "
              f"{sum(x == 99999 for x in ranks)}; candidates median {cand[len(cand) // 2]}")
        btp = sorted(min([x for a in authors(r) for x in a["v"][key4]["bytes_to_prior"].values() if x] or [10**9])
                     for r in inpool)
        print(f"  bytes the block needs to hold the prior: median {btp[len(btp) // 2]}; quartiles "
              f"{btp[len(btp) // 4]} / {btp[3 * len(btp) // 4]}; <= 8 KB {sum(x <= 8192 for x in btp)}, "
              f"<= 16 KB {sum(x <= 16384 for x in btp)}, never {sum(x == 10**9 for x in btp)}")
        print("  bytes median " + ", ".join(f"{b // 1024}K {byts[b][len(byts[b]) // 2]} ({items[b][len(items[b]) // 2]} items)" for b in BUDGETS))
    if all("graph-hop1-1024" in a["v"] for r in inpool for a in authors(r)):
        for hop in (1, 0):
            print(f"== A1 graph-scoped block (one hop {hop}), strength order")
            for sl, sub in subsets:
                cells = []
                for b in BUDGETS:
                    k = sum(reached(r, f"graph-hop{hop}-{b}") for r in sub)
                    lo, hi = wilson(k, len(sub))
                    cells.append(f"{b // 1024}K {k}/{len(sub)} [{lo:.2f},{hi:.2f}]")
                print(f"  {sl}: " + "; ".join(cells))
            g4 = f"graph-hop{hop}-4096"
            walk = sum(any(x for a in authors(r) for x in a["v"][g4]["reach"].values()) for r in inpool)
            ranks = sorted(best_rank(r, g4) or 99999 for r in inpool)
            cand = sorted(a["v"][g4]["cand"] for r in inpool for a in authors(r))
            byts = {b: sorted(a["v"][f"graph-hop{hop}-{b}"]["bytes"] for r in inpool for a in authors(r)) for b in BUDGETS}
            print(f"  walk reaches the prior at any rank: {walk}/{len(inpool)}; best rank median "
                  f"{ranks[len(ranks) // 2]}; <= 30: {sum(x <= 30 for x in ranks)}; candidates median "
                  f"{cand[len(cand) // 2]}; bytes median " + ", ".join(str(byts[b][len(byts[b]) // 2]) for b in BUDGETS))
            hk = f"graph-hop{hop}-2048"
            print("  reached at 2K:", sorted(r["id"] for r in inpool if reached(r, hk)))
            print("  walk reaches, any rank:", sorted(r["id"] for r in inpool if any(
                x for a in authors(r) for x in a["v"][g4]["reach"].values())))
    print()
    print("ROW TABLE (headline variant; fine in brackets): id | source | class | authors | areas | prior | "
          "best rank (fine) | in block 1/2/4K (fine) | block items 4K | on defect area 1/2/4K")
    for r in joined:
        a0 = authors(r)
        hk = [vkey(1, 0, 1, 0, b) for b in BUDGETS]
        fk = [vkey(1, 0, 1, 1, b) for b in BUDGETS]
        hits = "".join("1" if reached(r, k) else "0" for k in hk)
        fh = "".join("1" if reached(r, k) else "0" for k in fk)
        bear = [max(a["v"][k]["bear"] for a in a0) for k in hk]
        areas = sorted(set().union(*[set(a["areas_hop"]) for a in a0]))
        print(f"{r['id']} | {r['source']} | {r['class'][:3]} | {','.join(a['name'] + ':' + a['mode'][:4] for a in a0)} | "
              f"{','.join(areas) or '-'} | {'; '.join(r['priors'])} | {best_rank(r, hk[2])} ({best_rank(r, fk[2])}) | "
              f"{hits} ({fh}) | {a0[0]['v'][hk[2]]['items']} | {'/'.join(map(str, bear))} | defect {','.join(r['defect_areas']) or '-'}")


if __name__ == "__main__":
    main()
