"""Shared harness for task I1.b1's tests (units, the compiler, the fixture runner, the parity
gate): `tests/test_instruction_units.py`, the parity cases of `tests/test_hooks_reproducible.py`
and `tests/test_repo_hooks_in_sync.py`.

Not a test module (no `test_` prefix). Everything enters through the dev `rmx` as a child
process (`tests/task21_1_support.py`'s `run_rmx`: the clone's `src` first on `PYTHONPATH`, the
sandbox `HOME`, `REFMATRIX_ROOT` = the per-test sandbox store), in the sandbox project that store
sits in (`<sandbox>/r/<n>/`, a short `mkdtemp()`-style root made by the conftest). Nothing here
patches `src/`; the only state built is real files on disk and real `git`.

The unit format these tests pin (task-I1.b1 #d1, ADR-0007 #units #binding #fixtures) is what
the files under `tests/fixtures/instruction_units/` hold: GMD frontmatter plus a `unit:` map
(`kind`, `bind` list, `priority`, `census`, `fixtures`, `from`, and for checks `on` / `run`);
the unit's text is the markdown body after the frontmatter, stripped, or the section a
`from: <skill id>#<anchor>` names. Local units live in the project's `.claude/` under the
directory of their kind: `triggers/` (deny, ask, inject), `checks/`, `rules/`,
`skills/<id>/SKILL.md`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from tests import task21_1_support as h

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
FIX = REPO / "tests" / "fixtures" / "instruction_units"
SAMPLE = FIX / "sample"
PLANTED = FIX / "planted"
PACKAGED_SAMPLE = FIX / "packaged"
TEMPLATES = SRC / "refmatrix" / "templates"
# The packaged layer (task-I1.b1 #d2): units ship under these template directories.
PACKAGED_DIRS = ("triggers", "checks", "rules", "skills", "practices")
COMPILED = Path(".claude") / "rmx-instructions.json"

# The sample units a sandbox project gets as its LOCAL layer. `sample-ask` is not among them:
# `ASK_VERIFIED` is off until probe P2's evidence is committed (task-I1.b0 #verdicts), so an
# `ask` unit is refused at compile (AC-2's `ask-unverified` case); its fixtures still run in
# AC-3. When P2 flips the constant, the commit that flips it adds `sample-ask` here.
LOCAL_SAMPLES = ("sample-deny", "sample-gate", "sample-context", "sample-check",
                 "sample-rule", "sample-skill")

# The install-hooks flags every sandbox apply uses: no user-level writes (agent-env, search
# scripts), no briefing; git hooks only where a test asks for them.
APPLY_ARGS = ("install-hooks", "--no-briefing", "--no-agent-env", "--no-search",
              "--apply", "--force")


def frontmatter(path: Path) -> "tuple[dict, str]":
    """(frontmatter dict, body) of a unit file, read the plain way (`---` fences, YAML)."""
    text = Path(path).read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path}: no frontmatter"
    head, _, body = text[4:].partition("\n---\n")
    return yaml.safe_load(head) or {}, body


def unit_files(base: Path) -> "list[Path]":
    """Every `.md` under `base` whose frontmatter carries a `unit:` map, sorted."""
    out = []
    for p in sorted(Path(base).rglob("*.md")):
        try:
            fm, _ = frontmatter(p)
        except AssertionError:
            continue
        if isinstance(fm.get("unit"), dict):
            out.append(p)
    return out


def sample_path(uid: str) -> Path:
    hits = [p for p in unit_files(SAMPLE) if frontmatter(p)[0].get("id") == uid]
    assert len(hits) == 1, f"sample unit {uid}: {hits}"
    return hits[0]


def local_target(proj: Path, sample: Path) -> Path:
    """Where a sample unit goes in a project's local layer: the same path under `.claude/`
    as under the sample directory (`triggers/x.md`, `skills/<id>/SKILL.md`, …)."""
    return Path(proj) / ".claude" / sample.relative_to(SAMPLE)


def install_local(proj: Path, ids=LOCAL_SAMPLES) -> "dict[str, Path]":
    """Copy the named sample units into the project's local layer; {id: installed path}."""
    out = {}
    for uid in ids:
        src = sample_path(uid)
        dst = local_target(proj, src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out[uid] = dst
    return out


def sandbox() -> "tuple[Path, Path]":
    """(store root, project dir) of THIS test's sandbox store (the conftest's per-test
    `REFMATRIX_ROOT`, `<sandbox>/r/<n>/.refmatrix`)."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    return root, root.parent


def rmx(root: Path, *args, timeout: float = 60, **extra) -> subprocess.CompletedProcess:
    """The dev `rmx` against the sandbox store, cwd = its project."""
    return h.run_rmx(list(args), root=root, cwd=root.parent, timeout=timeout, **extra)


def apply(root: Path, *, git: bool = False, **extra) -> subprocess.CompletedProcess:
    args = list(APPLY_ARGS)
    if not git:
        args.insert(1, "--no-git")
    return rmx(root, *args, **extra)


def check(root: Path, **extra) -> subprocess.CompletedProcess:
    return rmx(root, "install-hooks", "--check", **extra)


def out_of(r: subprocess.CompletedProcess) -> str:
    return (r.stdout or "") + (r.stderr or "")


def lines_with(text: str, *needles: str) -> "list[str]":
    """The output lines that carry every needle (a class word and a file name on ONE line)."""
    return [ln for ln in text.splitlines() if all(n in ln for n in needles)]


def compiled_bytes(proj: Path) -> "bytes | None":
    p = Path(proj) / COMPILED
    return p.read_bytes() if p.exists() else None


# ---- a refmatrix that ships a packaged rule -------------------------------------------------
#
# No unit ships in b1 (task-I1.b #c-no-units), yet AC-4's first case edits "a generated rule".
# A generated rule needs a template, so the tests build the real state: a copy of this
# checkout's `refmatrix` package whose `templates/rules/` holds one rule unit, put first on the
# child's PYTHONPATH. The child runs that copy (asserted below), the way a consumer runs a
# release that ships a rule. Nothing in `src/` is patched or redirected.

def build_overlay_site(dest: Path,
                       ships: "tuple[str, ...]" = ("rules/sample-packaged-rule.md",)) -> Path:
    """`dest/refmatrix`: a copy of this checkout's package whose `templates/` also ships each
    file of `ships` (paths under `tests/fixtures/instruction_units/packaged/`; default the one
    packaged rule). Returns `dest` (the PYTHONPATH entry)."""
    pkg = Path(dest) / "refmatrix"
    shutil.copytree(SRC / "refmatrix", pkg,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for rel in ships:
        target = pkg / "templates" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        init = target.parent / "__init__.py"
        if not init.exists():
            init.write_text("")
        shutil.copyfile(PACKAGED_SAMPLE / rel, target)
    pp = overlay_pythonpath(dest)
    r = subprocess.run([sys.executable, "-c", "import refmatrix; print(refmatrix.__file__)"],
                       env=h.clean_env(PYTHONPATH=pp), capture_output=True, text=True,
                       timeout=30)
    assert r.returncode == 0 and r.stdout.strip().startswith(str(pkg)), (
        f"the overlay package is not what a child imports: {r.stdout!r} {r.stderr!r}")
    return Path(dest)


def overlay_pythonpath(site: Path) -> str:
    """The child PYTHONPATH with `site` in place of this checkout's `src`."""
    rest = [p for p in h.clean_env()["PYTHONPATH"].split(os.pathsep)
            if p and p != str(SRC)]
    return os.pathsep.join([str(site)] + rest)


# ---- task-H1.b: the stack-neutral cores, the SDD commands and the pack files ---------------
#
# The names H1.b packages (task-H1.b #m-roles, #m-commands): twelve role cores beside the
# curator, thirteen SDD commands beside H1.a's six project and two user-level commands.

CORE_ROLES = ("ch-alignment", "ch-architect", "ch-bsd", "ch-code-reviewer", "ch-doc-writer",
              "ch-gap-master", "ch-implementer", "ch-performance-tuner", "ch-security-auditor",
              "ch-test-engineer", "ch-work-summary", "general-purpose")
SDD_COMMANDS = ("ch-analyze", "ch-audit", "ch-bsd", "ch-clarify", "ch-constitution",
                "ch-crucible", "ch-handoff", "ch-implement", "ch-plan", "ch-review",
                "ch-specify", "ch-tasks", "ch-test-gen")
SESSION_COMMANDS = ("commit-state", "detour", "return", "stash", "stash-list", "stash-pop")
USER_COMMANDS = ("recall-state", "save-state")
# ADR-0007 #packs-first: the stacks the first packs cover. A skill directory named `<x>-<one of
# these>` is shaped like a cell, so it must be named for a packaged role (AC-4).
FIRST_STACKS = ("python", "shell", "postgres", "node", "node-express", "docker")


def packaged_agent_names() -> "list[str]":
    """The packaged agents' names (file stems), read the installer's way
    (`importlib.resources`, task-H1.b risk 2)."""
    from importlib import resources
    return sorted(p.name[:-3] for p in resources.files("refmatrix.templates.agents").iterdir()
                  if p.is_file() and p.name.endswith(".md"))


def packaged_tree(dirs: "tuple[str, ...]" = ("rules", "skills")) -> "dict[str, bytes]":
    """{path under templates/: bytes} of every packaged file under `dirs`, read through
    `importlib.resources` (package plumbing excluded)."""
    from importlib import resources

    out: "dict[str, bytes]" = {}

    def walk(node, prefix: str) -> None:
        for c in sorted(node.iterdir(), key=lambda q: q.name):
            if c.name in ("__init__.py", "__pycache__") or c.name.endswith(".pyc"):
                continue
            rel = f"{prefix}/{c.name}"
            if c.is_dir():
                walk(c, rel)
            elif c.is_file():
                out[rel] = c.read_bytes()

    root = resources.files("refmatrix.templates")
    for d in dirs:
        if (root / d).is_dir():
            walk(root / d, d)
    return out


def pack_of(rel: str, roles) -> "tuple[str | None, str] | None":
    """(role, stack) when `rel` (a path under `templates/`) is a pack file by task-H1.b #d6,
    read here independently of `src/` (the second hand on D6): `rules/stack-<x>.md` is
    (None, x); a file under `skills/<role>-<x>/`, `<role>` the LONGEST packaged agent name the
    directory starts with (followed by `-`), is (role, x). Anything else: None."""
    parts = rel.split("/")
    if (len(parts) == 2 and parts[0] == "rules" and parts[1].startswith("stack-")
            and parts[1].endswith(".md") and len(parts[1]) > len("stack-.md")):
        return None, parts[1][len("stack-"):-len(".md")]
    if len(parts) >= 3 and parts[0] == "skills":
        d = parts[1]
        hits = [r for r in roles if d.startswith(r + "-") and len(d) > len(r) + 1]
        if hits:
            role = max(hits, key=len)
            return role, d[len(role) + 1:]
    return None


def pack_files(tree: "dict[str, bytes]", roles) -> "dict[str, tuple[str | None, str]]":
    """{rel: (role, stack)} of the pack files in `tree`."""
    return {rel: p for rel in sorted(tree) if (p := pack_of(rel, roles)) is not None}


def frontmatter_of(text: str) -> "tuple[dict, str]":
    """`frontmatter` for text in hand (a packaged file's bytes, decoded)."""
    assert text.startswith("---\n"), "no frontmatter"
    head, _, body = text[4:].partition("\n---\n")
    return yaml.safe_load(head) or {}, body


PACK_CELL_MAX_BYTES = 6000      # task-H1.b #d4, ADR-0007 #composition-rules
DETECT_KEYS = frozenset({"manifests", "extensions", "requires", "dependencies"})  # H1.c #d2


def pack_problems(tree: "dict[str, bytes]", roles) -> "list[str]":
    """`rel: problem` for every pack file of `tree` that is not well formed (task-H1.b AC-4):

    - a cell (`skills/<role>-<x>/SKILL.md`) is at most 6,000 B, a `skill` unit with a
      `SubagentStart` bind for `agent:<role>` and no `agent:` bind for another role, and
      carries `metadata.version: 1.0.0` (#d10);
    - a skill directory shaped like a cell (`<x>-<stack>`, the stack a first-pack or a
      packaged pack's) that starts with no packaged role is a cell named for no role;
    - a rule half (`rules/stack-<x>.md`) is a `rule` unit with a non-empty `paths:` list and a
      `detect:` map of H1.c's keys, and carries `metadata.version: 1.0.0`; `stack-docker`'s
      manifests match a `Dockerfile`."""
    import fnmatch

    roles = list(roles)
    packs = pack_files(tree, roles)
    stacks = set(FIRST_STACKS) | {s for _, s in packs.values()}
    out: "list[str]" = []
    for rel in sorted(tree):
        parts = rel.split("/")
        if parts[0] != "skills" or len(parts) != 3 or parts[2] != "SKILL.md":
            continue
        if rel not in packs and any(parts[1].endswith("-" + s) for s in stacks):
            out.append(f"{rel}: a cell named for no packaged role (roles: {', '.join(roles)})")
    for rel, (role, stack) in packs.items():
        parts = rel.split("/")
        if parts[0] == "skills" and parts[-1] != "SKILL.md":
            continue                       # a cell's other files ride with its SKILL.md
        data = tree[rel]
        try:
            fm, _ = frontmatter_of(data.decode("utf-8"))
        except (AssertionError, UnicodeDecodeError, yaml.YAMLError) as e:
            out.append(f"{rel}: unreadable frontmatter ({type(e).__name__})")
            continue
        unit = fm.get("unit") if isinstance(fm.get("unit"), dict) else {}
        version = (fm.get("metadata") or {}).get("version") if isinstance(
            fm.get("metadata"), dict) else None
        if str(version) != "1.0.0":
            out.append(f"{rel}: metadata.version is {version!r}, want 1.0.0")
        if parts[0] == "skills":
            if len(data) > PACK_CELL_MAX_BYTES:
                out.append(f"{rel}: {len(data):,} B, over the {PACK_CELL_MAX_BYTES:,} B cell "
                           "limit")
            if unit.get("kind") != "skill":
                out.append(f"{rel}: not a skill unit (kind {unit.get('kind')!r})")
            binds = unit.get("bind") or []
            whos = {b.get("who") for b in binds if isinstance(b, dict)}
            if not any(isinstance(b, dict) and b.get("event") == "SubagentStart"
                       and b.get("who") == f"agent:{role}" for b in binds):
                out.append(f"{rel}: no SubagentStart bind for agent:{role}")
            other = sorted(w for w in whos if isinstance(w, str) and w.startswith("agent:")
                           and w != f"agent:{role}")
            if other:
                out.append(f"{rel}: bound for another role ({', '.join(other)})")
        else:
            if unit.get("kind") != "rule":
                out.append(f"{rel}: not a rule unit (kind {unit.get('kind')!r})")
            paths = fm.get("paths")
            if not (isinstance(paths, list) and paths
                    and all(isinstance(p, str) and p for p in paths)):
                out.append(f"{rel}: no `paths:` list")
            detect = fm.get("detect")
            if not (isinstance(detect, dict) and detect):
                out.append(f"{rel}: no `detect:` map")
            else:
                extra = sorted(set(detect) - DETECT_KEYS)
                if extra:
                    out.append(f"{rel}: `detect:` keys {extra} are not H1.c's "
                               f"({', '.join(sorted(DETECT_KEYS))})")
                if stack == "docker" and not any(
                        fnmatch.fnmatch("Dockerfile", m)
                        for m in (detect.get("manifests") or []) if isinstance(m, str)):
                    out.append(f"{rel}: `detect.manifests` matches no `Dockerfile`")
    return out


# ---- task-I1.b2: the marker and ledger entries, fired as Claude Code fires them -------------
#
# task-I1.b2 (plan-32; 10.3 R1-R4 with D1-D5, ADR-0007 #ledger #ledger-row #ledger-writers).
# The three entries this task adds hang on the recorded `instructions` option (task-I1.b
# #c-flag): `.claude/rmx-hooks.json`'s `flags.instructions` is the list of events whose
# instruction entries are rendered. `render_hooks` renders the managed block the way
# `install-hooks --check` does (`hooks.render_managed` over a flags dict); `fire` runs every
# command an event binds whose matcher matches the event's value, each by `/bin/bash -c` with
# the envelope as JSON on stdin and cwd = the project (tests/task21_1_support.py's recipe).
#
# Envelope fields are the ones Claude Code 2.1.331 sends (probe P3 and P5,
# `workflow/measurements/instruction-probes.md` #P3 #P5): a subagent's PreCompact and
# SessionStart(compact) carry the LEAD's `session_id` plus `agent_id` and `agent_type`; an
# `InstructionsLoaded` envelope carries `file_path`, `memory_type`, `load_reason` and, for a
# path rule, `globs` and `trigger_file_path`. A teammate's form was not observable headless
# (P3, #forms); it is built as the parent's `session_id` plus its own `agent_id`, the shape
# bug-307 recorded.

import hashlib  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

INSTRUCTION_EVENTS = ("PreCompact", "SessionStart", "InstructionsLoaded")
INSTRUCTIONS_ARG = ",".join(INSTRUCTION_EVENTS)
MARKER_NEEDLE = "focus hook --event compact-marker"
LOADED_NEEDLE = "rules loaded"
SAVE_NEEDLES = ("save-state --precompact", "handoff precompact")
# Base generator flags for these tests: no user-level search scripts, no background primer
# (a `( rmx primer … ) & disown` child would outlive the test on a SessionStart(startup)).
BASE_FLAGS = {"search": False, "primer": False}
SUBAGENT = {"agent_id": "a999", "agent_type": "ch-implementer"}
TEAMMATE = {"agent_id": "a123", "agent_type": "ch-bsd"}
# ADR-0007 #ledger-row / task-I1.b2 #d7: every row carries exactly these keys.
LEDGER_KEYS = frozenset({"v", "ts", "session", "agent_id", "agent_type", "event", "tool",
                         "unit", "unit_sha", "type", "outcome", "bytes", "cause"})
# The clock knobs: the handoff ledger's (`handoff.HANDOFF_NOW_ENV`) and the instruction
# ledger's (RED's name, a trap for the lead's ruling). Both are set on every timed call.
HANDOFF_NOW_ENV = "RMX_HANDOFF_NOW"
INSTRUCTIONS_NOW_ENV = "RMX_INSTRUCTIONS_NOW"
DAY = 86_400


def render_hooks(proj: Path, *, instructions=INSTRUCTION_EVENTS, **flags) -> dict:
    """The managed hook block of `proj` under BASE_FLAGS + `flags`, with
    `flags.instructions = list(instructions)` unless `instructions` is None (the key absent)."""
    from refmatrix import hooks as hooks_mod
    f = {**BASE_FLAGS, **flags}
    if instructions is not None:
        f["instructions"] = list(instructions)
    return hooks_mod.render_managed(Path(proj), f)["hooks"]


def matches(matcher, value) -> bool:
    import re as _re
    if matcher in (None, "", "*") or value is None:
        return True
    return _re.fullmatch(matcher, value) is not None


def entries_with(hooks: dict, event: str, needle: str) -> "list[tuple[dict, str]]":
    """[(entry, command)] of every command of `event` containing `needle`."""
    return [(e, hk["command"]) for e in hooks.get(event, [])
            for hk in e.get("hooks", []) if needle in hk.get("command", "")]


def the_command(hooks: dict, event: str, needle: str) -> str:
    hits = [c for _e, c in entries_with(hooks, event, needle)]
    assert len(hits) == 1, (
        f"expected exactly one generated {event} command containing {needle!r}; got {hits}")
    return hits[0]


def envelope(proj: Path, event: str, session: str, **kw) -> dict:
    t = Path(proj) / "transcript.jsonl"
    if not t.exists():
        t.write_text("")
    return {"session_id": session, "transcript_path": str(t), "cwd": str(proj),
            "hook_event_name": event, **kw}


def precompact_env(proj: Path, session: str, *, trigger: str = "auto", **kw) -> dict:
    return envelope(proj, "PreCompact", session, trigger=trigger, custom_instructions="", **kw)


def session_start_env(proj: Path, session: str, source: str, **kw) -> dict:
    return envelope(proj, "SessionStart", session, source=source, **kw)


def rule_load_env(proj: Path, session: str, rule: Path, **kw) -> dict:
    """A path rule loaded by a Read (P3's `path_glob_match` form)."""
    return envelope(proj, "InstructionsLoaded", session, prompt_id="p-0001",
                    effort={"level": "high"}, file_path=str(rule), memory_type="Project",
                    load_reason="path_glob_match", globs=["docs/adr/**"],
                    trigger_file_path=str(Path(proj) / "docs" / "adr" / "0001-x.md"), **kw)


def file_load_env(proj: Path, session: str, path: Path, *, reason: str, **kw) -> dict:
    """A CLAUDE.md-family load (`session_start`, `include`, `compact`)."""
    return envelope(proj, "InstructionsLoaded", session, file_path=str(path),
                    memory_type="Project", load_reason=reason, **kw)


def run_entry(cmd: str, root: Path, env_in: dict, *, cwd: "Path | None" = None,
              env: "dict | None" = None, timeout: float = 120, **extra
              ) -> subprocess.CompletedProcess:
    """One generated command as Claude Code runs it (stdout/stderr as bytes)."""
    env = env if env is not None else h.rmx_env(root, **extra)
    return subprocess.run(["/bin/bash", "-c", cmd], input=json.dumps(env_in).encode(),
                          env=env, cwd=str(cwd or Path(root).parent), capture_output=True,
                          timeout=timeout)


def fire(root: Path, hooks: dict, event: str, value, env_in: dict, *,
         only: "str | None" = None, timeout: float = 120, **extra
         ) -> "list[tuple[str, subprocess.CompletedProcess]]":
    """Every command `event` binds whose matcher matches `value`, in config order (`only`:
    just the commands containing that needle)."""
    out = []
    for e in hooks.get(event, []):
        if not matches(e.get("matcher"), value):
            continue
        for hk in e.get("hooks", []):
            c = hk["command"]
            if only is not None and only not in c:
                continue
            out.append((c, run_entry(c, root, env_in, timeout=timeout, **extra)))
    return out


def result_of(results, needle: str) -> subprocess.CompletedProcess:
    hits = [r for c, r in results if needle in c]
    assert len(hits) == 1, (f"the fan-out ran {len(hits)} commands containing {needle!r}: "
                            f"{[c[-90:] for c, _r in results]}")
    return hits[0]


def clock_env(epoch: float) -> dict:
    return {HANDOFF_NOW_ENV: str(int(epoch)), INSTRUCTIONS_NOW_ENV: str(int(epoch))}


def emitted_dir(root: Path, session: str) -> Path:
    """10.3 f2: `stm/<session>.emitted/`."""
    return Path(root) / "stm" / f"{session}.emitted"


def marker_file(root: Path, session: str, agent_id: "str | None" = None) -> Path:
    """10.3 f2 `marker.json`; D3 `marker.<agent_id>.json` for a subagent's own compaction."""
    name = f"marker.{agent_id}.json" if agent_id else "marker.json"
    return emitted_dir(root, session) / name


def file_state(p: Path) -> "tuple[bytes, int] | None":
    return (p.read_bytes(), p.stat().st_mtime_ns) if p.exists() else None


def stm_snapshot(root: Path) -> "dict[str, bytes]":
    """Every file under `<store>/stm/` except the `.emitted` directories, by relative path."""
    base = Path(root) / "stm"
    out = {}
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(base)
            if p.is_file() and not any(part.endswith(".emitted") for part in rel.parts):
                out[str(rel)] = p.read_bytes()
    return out


def ledger_path(root: Path) -> Path:
    """ADR-0007 #ledger / task-I1.b2 #d7: `<store>/instructions/ledger.jsonl`."""
    return Path(root) / "instructions" / "ledger.jsonl"


def handoff_ledger_path(root: Path) -> Path:
    return Path(root) / "handoffs" / "ledger.jsonl"


def ledger_rows(path: Path) -> "tuple[list[dict], int]":
    """(rows, unreadable lines) of a JSONL ledger, read the plain way."""
    rows, bad = [], 0
    if not Path(path).exists():
        return rows, bad
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            r = json.loads(ln)
        except (ValueError, RecursionError):   # a line nested past the recursion limit
            bad += 1
            continue
        if isinstance(r, dict):
            rows.append(r)
        else:
            bad += 1
    return rows, bad


def epoch_of(ts) -> float:
    """A marker or row timestamp as epoch seconds: a number, or an ISO-8601 string (naive =
    local time, as `handoff._now_ts` writes)."""
    from datetime import datetime
    if isinstance(ts, (int, float)):
        return float(ts)
    s = str(ts).replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d.timestamp() if d.tzinfo else time.mktime(d.timetuple()) + d.microsecond / 1e6


def row_epoch(row: dict) -> float:
    t = row.get("t")
    return float(t) if isinstance(t, (int, float)) else epoch_of(row.get("ts"))


def path_hash_unit(path: Path) -> str:
    """D7: a file that is not a unit is `file:<sha256 of its path>` (the path string as the
    envelope gave it; these tests give the resolved spelling)."""
    return "file:" + hashlib.sha256(str(path).encode("utf-8")).hexdigest()


def held_writer(root: Path):
    """The sandbox store opened read-write in THIS process: its catalog's writer lock is held
    until `close()`. Proven held: a second process cannot open the catalog file."""
    from refmatrix.store import Store
    s = Store(root)
    s.init()
    probe = subprocess.run([sys.executable, "-c",
                            "import duckdb, sys; duckdb.connect(sys.argv[1])", str(s.db_path)],
                           capture_output=True, text=True, timeout=30)
    assert probe.returncode != 0, "the writer lock is not held; the case would prove nothing"
    return s


def telemetry_context(root: Path, *, json_format: bool, **extra) -> subprocess.CompletedProcess:
    args = ["telemetry", "--context"] + (["--format", "json"] if json_format else [])
    return h.run_rmx(args, root=root, timeout=120, COLUMNS="250", **extra)


def unwritable(d: Path):
    """chmod 0555 on a real directory; the caller restores it (`restore`)."""
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o555)
    probe = d / ".probe"
    try:
        probe.write_text("x")
    except OSError:
        return d
    probe.unlink()
    raise AssertionError(f"{d} is still writable after chmod 0555 (running as root?)")


def restore(d: Path) -> None:
    if d.exists():
        os.chmod(d, 0o755)
