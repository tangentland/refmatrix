"""Instruction units: the one source file of a rule, its compiler, its fixture runner, and the
read-only replay of its pattern over the STM ring.

task-I1.b1 (plan-32; ADR-0007 `#units`, `#binding`, `#fixtures`, `#layers`,
`#installed-equals-generated`; bug-209). Before this module a rule lived as prose in several
places at once (CLAUDE.md, an agent file, a memory, a hand-written hook script), and nothing
proved that a hook which claimed to enforce it could fire at all. A **unit** is one markdown
file: GMD frontmatter plus a `unit:` map that carries the rule's binding (event, tool, the
`tool_input` patterns, who, where, when), its priority, the census rows it carries, and the
`fire` / `pass` envelopes that prove it fires. Its text is the body, or a skill's anchored
section named by `from:`.

Two layers, one schema (ADR-0007 `#layers`): packaged units under
`refmatrix/templates/{triggers,checks,rules,skills,practices/<name>}/`, found through
`importlib.resources` so the package a process imports is the package whose units it compiles
(never a path into another tree); and a project's own under `.claude/{triggers,checks,rules,
skills}/`. A file under `.claude/rules/` or `.claude/skills/` with no `unit:` map is a native
Claude Code rule or skill: local, listed, neither compiled nor refused (lead ruling on RED's
trap 4, 2026-11-25).

`compile_layers` turns every unit of both layers into `.claude/rmx-instructions.json`: units
sorted by id, each with its bindings, text and sha, and the per-event prefilter built from the
dispatchable kinds (deny, ask, inject; trap 5). The bytes depend on the unit files only, so a
second `--apply` writes the same bytes and `--check` can compare the tracked file with a fresh
compile. A bad unit is REFUSED with the file and the rule named and nothing written
(`CompileRefused`); no partial table ever reaches a hook.

`decide` is the one decision the dispatcher makes (I1.b3 calls it from `rmx rules fire`);
`run_fixtures` puts each of a unit's envelopes through it, building `repo:` and `store:` states
in a temp directory with real `git` (every call bounded by `GIT_TIMEOUT_S`). Nothing here calls
the daemon or opens the store: `install-hooks --check` must work beside a held writer and in a
clone with no store.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

# ---- the probe constants (task-I1.b0 #verdicts) ----------------------------------------------
#
# Each is a literal that a commit flips only together with the probe's committed evidence. While
# one is off, the delivery it gates is refused at compile (ADR-0007 #dispatcher-allow,
# #t3-fallbacks; task-I1.b3 #d4). Both were turned on together by task-I1.v (L284, 2026-11-26,
# Claude Code 2.1.332; instruction-probes-2026-11-25 #verdicts). The off branches stay: a
# Claude Code release that fails a re-run probe turns its literal off again, and the tests run
# that state as a copy of this package with the literals off (`tests/instruction_units_support.py`
# `set_probes_off`).

# Probe P2: does an `ask` decision from a PreToolUse hook prompt the user? It does, in default
# and in auto mode, naming the hook and its reason (`P2/evidence/2.1.332-interactive.jsonl`).
ASK_VERIFIED = True
# Probe P1: does a `context` inject (additionalContext with no permissionDecision) reach the
# model? P1 (headless) and P1b (interactive) hold: the permission prompt is unchanged and the
# context arrives once the call is approved, not on a refused call
# (`P1b/evidence/2.1.332-interactive.jsonl`). A `context` unit's `fallback` is then unused.
CONTEXT_VERIFIED = True

KINDS = ("deny", "ask", "inject", "check", "rule", "skill")
# The directory of each kind, in both layers (ADR-0007 #units).
KIND_DIR = {"deny": "triggers", "ask": "triggers", "inject": "triggers", "check": "checks",
            "rule": "rules", "skill": "skills"}
LAYER_DIRS = ("triggers", "checks", "rules", "skills")
# Directories that hold units only: a file there with no `unit:` map is refused. `rules/` and
# `skills/` are also Claude Code's own directories, so a plain file there is a native one.
UNIT_ONLY_DIRS = ("triggers", "checks")
# Packaged files of these directories are installed into the project (`--apply` writes them and
# `--check` compares them); triggers and checks reach a project only through the compiled file.
INSTALLED_DIRS = ("rules", "skills")
DISPATCHABLE = ("deny", "ask", "inject")

# ADR-0007 #contract: the size of each type's text, in UTF-8 bytes. At the limit is accepted.
SIZE_LIMITS = {"deny": 600, "ask": 600, "inject": 2000, "rule": 4000, "skill": 20000,
               "check": 1000}
SIZE_NAMES = {"deny": "reason", "ask": "reason", "inject": "checklist", "rule": "rule",
              "skill": "skill body", "check": "check message"}

# `needs` (task-H1.c3 D13): the parameters a practice unit's patterns and text name.
UNIT_KEYS = frozenset({"kind", "bind", "priority", "census", "fixtures", "from", "on", "run",
                       "needs"})
# task-H1.c3 D12: the keys a deny's (or an ask's) amendment may hold in its binds; `event`,
# `tool`, `prefilter` and `mode` would make it another unit, not an amendment of this one.
AMEND_BIND_KEYS = frozenset({"unless", "match", "who", "where", "when"})
BIND_KEYS = frozenset({"event", "tool", "match", "unless", "prefilter", "who", "where", "when",
                       "mode", "fallback"})
FIXTURE_SIDES = ("fire", "pass")
FIXTURE_KEYS = frozenset({"envelope", "repo", "store"})
REPO_KEYS = frozenset({"files", "commits", "dirty", "branch"})
# `ref-off-branch` (bug-661, A1 on L591): the call is not a fast-forward to a commit on `branch`
# of the repo's local origin (`_ff_to_branch`)
WHEN_KEYS = frozenset({"git-dirty", "git-head", "copy-into-worktree", "ref-off-branch"})
WHEN_STATE_KEYS = frozenset({"repo", "paths", "others", "branch"})
MODES = ("gate", "context", "post")
FALLBACKS = ("gate", "post")
CHECK_ON = ("commit", "merge", "release", "stop", "subagent-stop")
# The ring records tool calls (PreToolUse parks them, PostToolUse writes them): replay can read
# binds on these events only.
TOOL_EVENTS = ("PreToolUse", "PostToolUse")

# Deny beats ask beats gate beats context (task-I1.b3 #d3); the non-dispatchable kinds after.
PRECEDENCE = {"deny": 0, "ask": 1, "gate": 2, "context": 3, "post": 4, "check": 5, "rule": 6,
              "skill": 7}

# Every git call a stateful fixture or a `when:` state makes is bounded (task-I1.b1 #risks 4).
GIT_TIMEOUT_S = 2.0
# A fixture repo's `commits` is capped at parse: `--check` builds every local unit's fixture
# repos, one bounded git call per commit (bsd-i1b1 r1 #s-4, lead ruling).
FIXTURE_MAX_COMMITS = 10
# Characters a prefilter may not hold: each spans JSON structure, so the fixture runner's
# `json.dumps` and the dispatcher's raw stdin bytes (I1.b3 D2) could disagree on a match
# (bsd-i1b1 r1 #s-2, lead ruling).
PREFILTER_FORBIDDEN = ('"', "\\", ":")
# ... and every control character (bsd-i1b3 r1 M3): JSON escapes them (a tab as backslash-t),
# so a raw literal holding one can never match the envelope's bytes, and a tab or newline would
# also break the sidecar's `<event><TAB><ERE>` line.
PREFILTER_FORBIDDEN_BELOW = 0x20
# What the STM ring keeps of a tool call (`stm_capture.tool_event_fields`): a Bash call's
# `command`; every other tool's input minus the builder's bulk keys, ONE constant imported here
# (task 24.6 R4). A bind on a key the ring drops can never be hit by replay (bsd-i1b1 r1 #b-1).
from refmatrix.stm_capture import RING_DROPPED_KEYS  # noqa: E402
COMPILED_REL = ".claude/rmx-instructions.json"
COMPILED_SCHEMA = 1
TEMPLATE_PKG = "refmatrix.templates"

_INSTEAD_RE = re.compile(r"(?m)^[ \t]*Instead:")
# task-H1.c3 D12: a local unit's typed edge to a practice unit, `rel: supersedes|amends ->
# [[practice-<name>#<unit>]]`, at column 0 of its body. Any supersede or amend edge of a unit is
# read (a target that is not a practice unit is refused, AC-34 (d)). SPEC §5 allows an attribute
# tail `{...}` after the target; the pattern ended at `]]`, so an attributed edge was not read and
# its line stayed in the served text (bug-652, task 35.0 A15): the optional tail is part of the
# line now, and dropped with it.
PRACTICE_EDGE_RE = re.compile(
    r"(?m)^rel:[ \t]*(supersedes|amends)[ \t]*->[ \t]*\[\[([^\]#\s]+)#([^\]\s]+)\]\]"
    r"(?:[ \t]*\{[^}\n]*\})?[ \t]*$")
_UNIT_LINE_RE = re.compile(r"(?m)^unit:")
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]")
_WHO_RE = re.compile(r"^(any|main|subagent|agent:[A-Za-z0-9_.:-]+)$")
# Variables that would point a fixture's git at another repository (bug-212's lesson).
_GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_COMMON_DIR", "GIT_PREFIX")


# ---- errors ----------------------------------------------------------------------------------

class UnitError(Exception):
    """One refused unit file: `where` (the file, project-relative when it is in a project),
    `rule` (which D3 rule) and `detail`. Its text is one line, so a refusal on stderr names the
    file and the rule together."""

    def __init__(self, where: str, rule: str, detail: str):
        self.where, self.rule, self.detail = where, rule, detail
        super().__init__(f"{where}: {rule}: {detail}")


class CompileRefused(Exception):
    """The compile refused one or more unit files; nothing was written (task-I1.b1 #d3)."""

    def __init__(self, errors: "list[UnitError]"):
        self.errors = sorted(errors, key=lambda e: (e.where, e.rule, e.detail))
        lines = [f"rmx install-hooks: refused {len(self.errors)} instruction unit problem(s); "
                 "nothing was written:"]
        lines += [f"  {e}" for e in self.errors]
        super().__init__("\n".join(lines))


class StateUnreadable(Exception):
    """A `when:` state (git) could not be read: the decision cannot be made. The fixture runner
    fails the envelope with it; the dispatcher (I1.b3) counts it and allows the call."""


class FixtureStateError(Exception):
    """A fixture's `repo:` / `store:` state could not be built."""


# ---- the unit model --------------------------------------------------------------------------

@dataclass
class Unit:
    """One loaded unit. `where` names its file for messages; `rel` is its path inside its layer
    (`triggers/x.md`, `skills/<id>/SKILL.md`); `body` is the markdown after the frontmatter;
    `text` is that body with its leading H1 (the title, already in the frontmatter) dropped and
    stripped, before any `from:` is resolved."""
    id: str
    kind: str
    spec: dict
    body: str
    text: str
    where: str
    rel: str
    layer: str
    # task-H1.c3 D12: (verb, target doc id, target unit id) of a local unit's practice edge
    edge: "tuple[str, str, str] | None" = None

    @property
    def bind(self) -> list:
        return self.spec.get("bind") or []

    @property
    def fixtures(self) -> dict:
        return self.spec.get("fixtures") or {}

    @property
    def priority(self) -> int:
        return int(self.spec.get("priority") or 0)

    def decision_entry(self) -> dict:
        """What `decide` reads of a unit: the same keys a compiled entry carries."""
        return {"id": self.id, "kind": self.kind, "bind": self.bind, "priority": self.priority}


@dataclass
class LocalFile:
    """A project file of the local layer: a unit, a native rule or skill (no `unit:` map), or a
    file the loader refused (`error` holds why)."""
    where: str
    rel: str
    unit: "Unit | None"
    error: "str | None" = None


@dataclass
class PackagedFile:
    """One packaged file: its path under `templates/`, where it lands in a project
    (`.claude/...`), its bytes, and whether `--apply` installs it (rules and skills) or it
    reaches the project only through the compiled file (triggers and checks)."""
    rel: str
    installed: str
    data: bytes
    installs: bool


@dataclass
class Layers:
    packaged: "list[PackagedFile]" = field(default_factory=list)
    units: "list[Unit]" = field(default_factory=list)
    local: "list[LocalFile]" = field(default_factory=list)
    errors: "list[UnitError]" = field(default_factory=list)
    # pack files of stacks the project did not select: not rendered, compiled or demanded
    unselected: "list[PackagedFile]" = field(default_factory=list)
    # task-H1.c3: the active practice packs and what resolving them did (`practices.resolve`)
    practice: "object | None" = None


def _split_frontmatter(text: str, where: str) -> "tuple[str | None, str]":
    """(frontmatter block, body). The block is the text between the opening `---` line and
    the next `---` line; no opening line means no frontmatter."""
    if not text.startswith("---\n"):
        return None, text
    head, sep, body = text[4:].partition("\n---\n")
    if not sep:
        if head.endswith("\n---"):
            return head[:-4], ""
        raise UnitError(where, "frontmatter not closed", "no closing `---` line")
    return head, body


def _drop_title(body: str) -> str:
    """The body without its leading H1 line, stripped."""
    lines = body.strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip()


def _decode(data: bytes, where: str) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise UnitError(where, "not valid UTF-8", f"cannot decode the file as UTF-8 ({e})") from e


def _read_bytes(path: Path, where: str) -> bytes:
    try:
        return Path(path).read_bytes()
    except OSError as e:
        raise UnitError(where, "cannot read the file",
                        f"{type(e).__name__}: {e.strerror or e}") from e


_LOADER = None


def _yaml_loader():
    """`yaml.SafeLoader` with YAML 1.2 booleans: only true/false are booleans. Under YAML 1.1 a
    check's `on: commit` key parsed as the boolean True (`on`, `off`, `yes`, `no` are booleans
    there), which turned a valid unit into an unknown-key refusal."""
    global _LOADER
    if _LOADER is None:
        import yaml

        class _UnitLoader(yaml.SafeLoader):
            pass

        bool_tag = "tag:yaml.org,2002:bool"
        _UnitLoader.yaml_implicit_resolvers = {
            ch: [(tag, rx) for tag, rx in rs if tag != bool_tag]
            for ch, rs in yaml.SafeLoader.yaml_implicit_resolvers.items()}
        _UnitLoader.add_implicit_resolver(
            bool_tag, re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))
        _LOADER = _UnitLoader
    return _LOADER


def _parse(data: bytes, where: str, rel: str, layer: str, *,
           require_unit: bool, layer_dir: "str | None" = None) -> "Unit | None":
    """Parse one file. Returns None for a native file (no `unit:` map) when `require_unit` is
    false; raises UnitError for anything that is not a valid unit. `layer_dir` (`triggers`,
    `checks`, `rules`, `skills`) is the directory the file sits in; a unit whose kind belongs in
    another one is refused (`KIND_DIR`, bsd-i1b1 r1 #b-2: a deny under `rules/` would be both a
    compiled deny and an always-on native rule, and a packaged one would be copied into every
    project's `.claude/rules/`)."""
    text = _decode(data, where)
    head, body = _split_frontmatter(text, where)
    if head is None or not _UNIT_LINE_RE.search(head):
        if require_unit:
            raise UnitError(where, "not a unit",
                            "no `unit:` map in its frontmatter (this directory holds units only)")
        return None
    import yaml
    try:
        fm = yaml.load(head, Loader=_yaml_loader())
    except yaml.YAMLError as e:
        raise UnitError(where, "frontmatter is not valid YAML",
                        " ".join(str(e).split())) from e
    if not isinstance(fm, dict) or not isinstance(fm.get("unit"), dict):
        raise UnitError(where, "bad unit map", "`unit:` must be a map")
    uid = fm.get("id")
    if not isinstance(uid, str) or not uid.strip():
        raise UnitError(where, "no id", "the frontmatter needs a GMD `id:`")
    spec = fm["unit"]
    edges = PRACTICE_EDGE_RE.findall(body)
    if len(edges) > 1:
        raise UnitError(where, "two practice edges",
                        "a unit supersedes or amends one practice unit (task-H1.c D12)")
    edge = edges[0] if edges else None
    if edge is not None and edge[0] == "amends":
        _validate_amendment(spec, where)
    else:
        _validate_spec(spec, where)
    if layer_dir is not None and KIND_DIR[spec["kind"]] != layer_dir:
        raise UnitError(where, "kind in the wrong directory",
                        f"a {spec['kind']} unit belongs in {KIND_DIR[spec['kind']]}/, not "
                        f"{layer_dir}/ (ADR-0007 #units)")
    try:
        json.dumps(spec, allow_nan=False)
    except (TypeError, ValueError) as e:
        raise UnitError(where, "unit map is not plain data", str(e)) from e
    # the edge line is a graph edge, not instruction text
    return Unit(id=uid.strip(), kind=spec["kind"], spec=spec, body=body,
                text=_drop_title(PRACTICE_EDGE_RE.sub("", body)), where=where, rel=rel,
                layer=layer, edge=edge)


def load_unit(path: "Path | str") -> Unit:
    """Load one unit file (any layer, or a fixture file outside both). Raises UnitError when
    the file cannot be read, is not UTF-8, or is not a valid unit. `from:` is resolved at
    compile, where the skill it names is in reach."""
    p = Path(path)
    where = str(p)
    unit = _parse(_read_bytes(p, where), where, p.name, "file", require_unit=True)
    assert unit is not None
    return unit


# ---- schema ----------------------------------------------------------------------------------

def _unknown(where: str, found, allowed, what: str) -> None:
    extra = sorted(set(found) - set(allowed), key=str)
    if extra:
        raise UnitError(where, "unknown key",
                        f"{', '.join(f'`{k}`' for k in extra)} in {what} "
                        f"(allowed: {', '.join(sorted(allowed))})")


def _regex(where: str, pattern, what: str) -> None:
    if not isinstance(pattern, str) or not pattern:
        raise UnitError(where, "bad pattern", f"{what} must be a non-empty ERE string")
    try:
        re.compile(pattern)
    except re.error as e:
        raise UnitError(where, "bad pattern", f"{what} {pattern!r} does not compile: {e}") from e


def _validate_spec(spec: dict, where: str) -> None:
    """Structure of the `unit:` map (task-I1.b1 #d1). Compile-time rules that need every unit
    (duplicate ids, `from:`) or the probe constants are in `compile_layers`."""
    _unknown(where, spec, UNIT_KEYS, "unit")
    kind = spec.get("kind")
    if kind not in KINDS:
        raise UnitError(where, "bad kind", f"`kind` is {kind!r}; one of {', '.join(KINDS)}")
    binds = spec.get("bind")
    if not isinstance(binds, list) or not binds:
        raise UnitError(where, "no binding", "`bind` must be a non-empty list")
    for i, b in enumerate(binds):
        _validate_bind(b, kind, where, i)
    pr = spec.get("priority", 0)
    if not isinstance(pr, int) or isinstance(pr, bool):
        raise UnitError(where, "bad priority", f"`priority` must be an integer, not {pr!r}")
    census = spec.get("census", [])
    if not isinstance(census, list) or not all(isinstance(c, str) for c in census):
        raise UnitError(where, "bad census", "`census` must be a list of row ids")
    frm = spec.get("from")
    if frm is not None and (not isinstance(frm, str) or "#" not in frm
                            or not all(frm.split("#", 1))):
        raise UnitError(where, "bad from", f"`from` must be `<skill id>#<anchor>`, not {frm!r}")
    if kind == "check":
        if spec.get("on") not in CHECK_ON:
            raise UnitError(where, "bad check", f"a check needs `on`, one of {', '.join(CHECK_ON)}")
        if not isinstance(spec.get("run"), str) or not spec["run"].strip():
            raise UnitError(where, "bad check", "a check needs `run`, the command it runs")
    else:
        for k in ("on", "run"):
            if k in spec:
                raise UnitError(where, "unknown key", f"`{k}` belongs to a check, not a {kind}")
    _validate_needs(spec, where)
    _validate_fixtures(spec.get("fixtures"), where)


def _validate_needs(spec: dict, where: str) -> None:
    needs = spec.get("needs")
    if needs is not None and (not isinstance(needs, list) or not needs or not all(
            isinstance(n, str) and re.fullmatch(r"[a-z][a-z0-9-]*", n) for n in needs)):
        raise UnitError(where, "bad needs",
                        "`needs` is a list of parameter names (`test-runner`, `test-paths`)")


def _validate_amendment(spec: dict, where: str) -> None:
    """The `unit:` map of a local unit carrying `rel: amends -> [[practice-<name>#<unit>]]`
    (task-H1.c3 D12): what it may hold depends on its kind, and it is merged into the target at
    compile (`practices.resolve`), so the keys a whole unit needs are not asked for here.

    - deny / ask: `bind` maps holding only `unless`, `match`, `who`, `where`, `when`
      (AMEND_BIND_KEYS), merged into each bind of the target; an `event` or a `tool` makes it
      another unit (refused: use `supersedes`), a `prefilter` or a `mode` is the target's
      (refused, named: AC-34 (b));
    - rule, skill, inject: no `bind`; its text is appended to the target's;
    - check: `run`, the exception test; no `bind`.

    Its fixtures run against the merged unit (`--check`): at least one envelope, on either
    side (an amendment that only excepts has no `fire` envelope of its own)."""
    _unknown(where, spec, UNIT_KEYS, "unit")
    kind = spec.get("kind")
    if kind not in KINDS:
        raise UnitError(where, "bad kind", f"`kind` is {kind!r}; one of {', '.join(KINDS)}")
    binds = spec.get("bind")
    if kind in ("deny", "ask"):
        if not isinstance(binds, list) or not binds:
            raise UnitError(where, "no binding",
                            "a deny's amendment holds `bind` maps of `unless`, `match`, `who`, "
                            "`where` or `when`")
        for i, b in enumerate(binds):
            if not isinstance(b, dict):
                raise UnitError(where, "bad binding", f"bind[{i}] must be a map")
            for k in ("event", "tool"):
                if k in b:
                    raise UnitError(where, "amendment changes the binding",
                                    f"bind[{i}].{k}: an amendment cannot change `{k}`; a unit "
                                    "with its own event or tool supersedes the target "
                                    "(`rel: supersedes`), it does not amend it")
            extra = sorted(set(b) - AMEND_BIND_KEYS)
            if extra:
                raise UnitError(where, "amendment holds a key it cannot",
                                f"bind[{i}] holds {', '.join(f'`{k}`' for k in extra)}: a deny's "
                                "amendment may hold only `unless`, `match`, `who`, `where` and "
                                "`when` (task-H1.c D12)")
            _validate_bind(dict(b, event="PreToolUse"), kind, where, i)
    elif binds:
        raise UnitError(where, "amendment holds a key it cannot",
                        f"a {kind}'s amendment holds no `bind`: "
                        + ("its `run` is an exception test for the target's"
                           if kind == "check" else "its text is appended to the target's"))
    if kind == "check":
        if not isinstance(spec.get("run"), str) or not spec["run"].strip():
            raise UnitError(where, "bad check",
                            "a check's amendment needs `run`, its exception test")
        if spec.get("on") is not None and spec["on"] not in CHECK_ON:
            raise UnitError(where, "bad check", f"`on` is one of {', '.join(CHECK_ON)}")
    else:
        for k in ("on", "run"):
            if k in spec:
                raise UnitError(where, "unknown key", f"`{k}` belongs to a check, not a {kind}")
    census = spec.get("census", [])
    if not isinstance(census, list) or not all(isinstance(c, str) for c in census):
        raise UnitError(where, "bad census", "`census` must be a list of row ids")
    fx = spec.get("fixtures")
    if not isinstance(fx, dict) or not any(fx.get(side) for side in FIXTURE_SIDES):
        raise UnitError(where, "missing fixture",
                        "an amendment proves itself with at least one fixture envelope (its "
                        "fixtures run against the merged unit)")
    _validate_fixtures({side: fx.get(side) or [{"envelope": {"hook_event_name": "x"}}]
                        for side in FIXTURE_SIDES}, where)


# `where:` values besides `path:<glob>`. `user-store` (bug-389, 2026-11-29): the call opens a
# user-level store (`~/.refmatrix` or one under it), by its named root or, with none, by the
# store `rmx` resolves from its target (`discovery.resolve_root`: no project store at or
# above it means the global one). `project` (bug-663, A1 on L591): the target's git work tree
# carries rmx instructions (`PROJECT_MARKER` at its top): the project or a clone of it, not
# another repo the session `cd`s into (`_in_project`).
WHERE_SPECS = ("any", "store", "no-store", "user-store", "project")


def _validate_bind(b, kind: str, where: str, i: int) -> None:
    what = f"bind[{i}]"
    if not isinstance(b, dict):
        raise UnitError(where, "bad binding", f"{what} must be a map")
    _unknown(where, b, BIND_KEYS, what)
    if not isinstance(b.get("event"), str) or not b["event"]:
        raise UnitError(where, "bad binding", f"{what} needs an `event`")
    if "tool" in b:
        _regex(where, b["tool"], f"{what}.tool")
    match = b.get("match", {})
    if not isinstance(match, dict):
        raise UnitError(where, "bad binding", f"{what}.match must map a tool_input key to an ERE")
    for k, ere in match.items():
        _regex(where, ere, f"{what}.match.{k}")
    if "unless" in b:
        _regex(where, b["unless"], f"{what}.unless")
    if "prefilter" in b and (not isinstance(b["prefilter"], str) or not b["prefilter"]):
        raise UnitError(where, "bad binding", f"{what}.prefilter must be a non-empty literal")
    pre = b.get("prefilter", "")
    if isinstance(pre, str) and any(ord(c) < PREFILTER_FORBIDDEN_BELOW for c in pre):
        raise UnitError(where, "bad prefilter",
                        f"{what}.prefilter {pre!r} contains a control character: JSON escapes "
                        "it, so the raw envelope never holds it, and it would break the "
                        "sidecar line (bsd-i1b3 r1 M3)")
    for ch in PREFILTER_FORBIDDEN:
        if ch in b.get("prefilter", ""):
            raise UnitError(where, "bad prefilter",
                            f"{what}.prefilter {b['prefilter']!r} contains {ch!r}: a prefilter is "
                            "a literal inside one JSON string value; a quote, a backslash or a "
                            "colon spans JSON structure, which the fixture runner and the "
                            "dispatcher's raw-byte test would read differently")
    who = b.get("who", "any")
    if not isinstance(who, str) or not _WHO_RE.match(who):
        raise UnitError(where, "bad binding",
                        f"{what}.who is {who!r}; any, main, subagent or agent:<type>")
    wh = b.get("where", "any")
    if not isinstance(wh, str) or not (wh in WHERE_SPECS
                                        or (wh.startswith("path:") and len(wh) > 5)):
        raise UnitError(where, "bad binding",
                        f"{what}.where is {wh!r}; any, store, no-store, user-store, project "
                        "or path:<glob>")
    when = b.get("when")
    if when is not None:
        if not isinstance(when, dict) or not when:
            raise UnitError(where, "bad binding", f"{what}.when must be a map of states")
        _unknown(where, when, WHEN_KEYS, f"{what}.when")
        for state, arg in when.items():
            if not isinstance(arg, dict):
                raise UnitError(where, "bad binding", f"{what}.when.{state} must be a map")
            _unknown(where, arg, WHEN_STATE_KEYS, f"{what}.when.{state}")
            paths = arg.get("paths", [])
            if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
                raise UnitError(where, "bad binding", f"{what}.when.{state}.paths must be a list")
            if "repo" in arg and not isinstance(arg["repo"], str):
                raise UnitError(where, "bad binding", f"{what}.when.{state}.repo must be a path")
            if "branch" in arg and (state != "ref-off-branch" or not isinstance(arg["branch"], str)
                                    or not arg["branch"]):
                raise UnitError(where, "bad binding",
                                f"{what}.when.{state}.branch is a branch name of ref-off-branch")
    if kind == "inject":
        if b.get("mode") not in MODES:
            raise UnitError(where, "bad binding",
                            f"{what}: an inject needs `mode`, one of {', '.join(MODES)}")
    elif "mode" in b:
        raise UnitError(where, "unknown key", f"{what}.mode belongs to an inject, not a {kind}")
    if "fallback" in b:
        if b.get("mode") != "context":
            raise UnitError(where, "unknown key", f"{what}.fallback belongs to a `context` inject")
        if b["fallback"] not in FALLBACKS:
            raise UnitError(where, "bad binding",
                            f"{what}.fallback is {b['fallback']!r}; one of {', '.join(FALLBACKS)}")


def _validate_fixtures(fx, where: str) -> None:
    if fx is None:
        fx = {}
    if not isinstance(fx, dict):
        raise UnitError(where, "missing fixture", "`fixtures` must map fire and pass to envelopes")
    _unknown(where, fx, FIXTURE_SIDES, "fixtures")
    for side in FIXTURE_SIDES:
        items = fx.get(side)
        if not isinstance(items, list) or not items:
            raise UnitError(where, "missing fixture",
                            f"no `{side}` envelope: a unit proves it can fire with at least one "
                            "`fire` and one `pass` fixture (ADR-0007 #fixtures)")
        for i, item in enumerate(items):
            what = f"fixtures.{side}[{i}]"
            if not isinstance(item, dict) or not isinstance(item.get("envelope"), dict):
                raise UnitError(where, "bad fixture", f"{what} needs an `envelope` map")
            _unknown(where, item, FIXTURE_KEYS, what)
            if not isinstance(item["envelope"].get("hook_event_name"), str):
                raise UnitError(where, "bad fixture", f"{what}.envelope needs `hook_event_name`")
            if "store" in item and item["store"] not in ("present", "absent"):
                raise UnitError(where, "bad fixture", f"{what}.store is present or absent")
            if "repo" in item:
                repo = item["repo"]
                if not isinstance(repo, dict):
                    raise UnitError(where, "bad fixture", f"{what}.repo must be a map")
                _unknown(where, repo, REPO_KEYS, f"{what}.repo")
                commits = repo.get("commits", 0)
                if (not isinstance(commits, int) or isinstance(commits, bool)
                        or not 0 <= commits <= FIXTURE_MAX_COMMITS):
                    raise UnitError(where, "fixture repo too large",
                                    f"{what}.repo.commits is {commits!r}; a fixture repo has 0 "
                                    f"to {FIXTURE_MAX_COMMITS} commits (each is a bounded git "
                                    "call that `--check` makes for every local unit)")


# ---- the two layers --------------------------------------------------------------------------

def _walk_traversable(node, prefix: str) -> "list[tuple[str, object]]":
    """(path under templates/, Traversable) of every file under `node`, sorted; package
    plumbing (`__init__.py`, `__pycache__`) excluded."""
    out: list = []
    try:
        children = sorted(node.iterdir(), key=lambda c: c.name)
    except (FileNotFoundError, NotADirectoryError):
        return out
    for c in children:
        if c.name in ("__init__.py", "__pycache__") or c.name.endswith(".pyc"):
            continue
        rel = f"{prefix}/{c.name}"
        if c.is_dir():
            out.extend(_walk_traversable(c, rel))
        elif c.is_file():
            out.append((rel, c))
    return out


def _unit_rel(rel_in_dir: str, d: str) -> bool:
    """Is a file at `<d>/<rel_in_dir>` a unit candidate? Skills: `<id>/SKILL.md`; the other
    directories: any `.md`."""
    if d == "skills":
        parts = rel_in_dir.split("/")
        return len(parts) == 2 and parts[1] == "SKILL.md"
    return rel_in_dir.endswith(".md")


def packaged_files() -> "list[PackagedFile]":
    """Every packaged file of the unit directories, from the package this process imports
    (`importlib.resources`, RED's trap 1): `templates/<d>/…` and
    `templates/practices/<name>/<d>/…`, each with the `.claude/<d>/…` path it has in a project."""
    root = resources.files(TEMPLATE_PKG)
    bases: list = [(d, root / d, d) for d in LAYER_DIRS]
    practices = root / "practices"
    if practices.is_dir():
        for p in sorted(practices.iterdir(), key=lambda c: c.name):
            if p.is_dir() and p.name not in ("__pycache__",):
                bases += [(d, p / d, f"practices/{p.name}/{d}") for d in LAYER_DIRS]
    out: list[PackagedFile] = []
    for d, node, prefix in bases:
        if not node.is_dir():
            continue
        for rel, trav in _walk_traversable(node, prefix):
            inner = rel[len(prefix) + 1:]
            out.append(PackagedFile(rel=rel, installed=f".claude/{d}/{inner}",
                                    data=trav.read_bytes(), installs=d in INSTALLED_DIRS))
    return out


AGENTS_PKG = "refmatrix.templates.agents"


def _packaged_roles() -> "list[str]":
    """The packaged agent names (`ch-bsd`, `ch-builder`, ...), longest first."""
    pkg = resources.files(AGENTS_PKG)
    names = [p.name[:-3] for p in pkg.iterdir() if p.is_file() and p.name.endswith(".md")]
    return sorted(names, key=lambda n: (-len(n), n))


def pack_stack(rel: str) -> "str | None":
    """The stack a packaged file belongs to, or None when it is not a pack file. `rel` is its
    path under `templates/`. A pack file is a stack pack's rule half, `rules/stack-<x>.md`, or
    one of its role cells, `skills/<role>-<x>/…`, where `<role>` is the LONGEST packaged agent
    name the directory starts with (so `ch-security-auditor-docker` is the auditor's cell).
    Any other skill, hyphenated or not, is not a pack file.

    task-H1.b D6 (L271; ADR-0007 #composition-rules, #amend-9): as built in I1.b1 every packaged
    rule and skill was installed into, and demanded of, every project. H1.b adds the first pack
    files (the `docker` pack), so they are told apart here and gated by `load_layers`."""
    parts = rel.split("/")
    if len(parts) == 2 and parts[0] == "rules":
        m = re.fullmatch(r"stack-([A-Za-z0-9][A-Za-z0-9_.-]*)\.md", parts[1])
        return m.group(1) if m else None
    if len(parts) >= 3 and parts[0] == "skills":
        for role in _packaged_roles():
            if parts[1].startswith(role + "-") and len(parts[1]) > len(role) + 1:
                return parts[1][len(role) + 1:]
    return None


def is_pack_file(rel: str) -> bool:
    """Is the packaged file at `templates/<rel>` part of a stack pack (`pack_stack`)?"""
    return pack_stack(rel) is not None


# ---- per-file versions (task-H1.c D7, L241) ---------------------------------------------------
#
# task-H1.c2 (2026-11-29). Until here a template's version was the rmx version, so `--check`
# could only say an installed copy "differs": an older release's body and a project's own edit
# read the same, and `--force` replaced both with no way back (bug-319's stale curator copies).
# Every packaged agent, command, skill, rule and unit now carries `metadata.version`;
# `templates/VERSIONS.json` keeps every released (version, source_sha) row per file, append-only,
# written by `scripts/template-versions.py`; and each installed copy is stamped with
# `metadata.installed_from: "<rmx version>+<source_sha, 12 hex>"`. `source_sha` hashes a file
# with its generated parts removed, so a copy's id, its generated preload list and its stamp never
# decide which release it equals.

STAMP_KEY = "installed_from"
VERSIONS_REL = "VERSIONS.json"
STAMP_SHA_HEX = 12
# task-H1.c D11 (c3): the stance a render writes between this pair; the core holds the marker
STANCE_BEGIN = "<!-- rmx:practice-stance:begin -->"
STANCE_END = "<!-- rmx:practice-stance:end -->"
STANCE_MARKER = "<!-- rmx:practice-stance -->"
_STANCE_RE = re.compile(re.escape(STANCE_BEGIN) + r".*?" + re.escape(STANCE_END), re.S)
# bug-642 (2026-12-07): a named teammate gets none of its definition's preloaded skill bodies
# (Claude Code 2.1.337; a plain subagent gets them), so the render writes, between this pair, one
# line naming each skill of the agent's `skills:` line and its file to read; the core holds the
# marker. Generated from the same list as the `skills:` line, so the two cannot drift.
PRELOADS_BEGIN = "<!-- rmx:preloads:begin -->"
PRELOADS_END = "<!-- rmx:preloads:end -->"
PRELOADS_MARKER = "<!-- rmx:preloads -->"
_PRELOADS_RE = re.compile(re.escape(PRELOADS_BEGIN) + r".*?" + re.escape(PRELOADS_END), re.S)
# Frontmatter keys an installed copy holds that the render writes for the project: its GMD `id:`
# (the project's own, task-H1.a AC-2) and the agent's `skills:` preload list (task-H1.b D7).
GENERATED_KEYS = ("id", "skills")
_STAMP_LINE_RE = re.compile(r"^[ \t]*" + STAMP_KEY + r":")
_VERSION_LINE_RE = re.compile(r"^[ \t]+version:[ \t]*['\"]?([^'\"\s#]+)")
_SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def strip_generated(text: str) -> str:
    """`text` with its generated parts removed (task-H1.c D7): in the leading frontmatter block,
    each GENERATED_KEYS key with its continuation lines (an indented or `- ` block list) and every
    `installed_from:` line; in the whole text, the stance between its markers and the preload
    fallback between its markers (bug-642), each reduced to the core's one marker. Nothing else
    changes, so every other frontmatter line (`tools:`, `model:`, `metadata.version`, ...) still
    counts."""
    text = _STANCE_RE.sub(STANCE_MARKER, text)
    text = _PRELOADS_RE.sub(PRELOADS_MARKER, text)
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\n") != "---":
        return text
    out = [lines[0]]
    i = 1
    while i < len(lines):
        ln = lines[i]
        if ln.rstrip("\n") == "---":
            return "".join(out + lines[i:])
        key = ln.split(":", 1)[0] if ":" in ln and not ln[:1].isspace() else None
        if key in GENERATED_KEYS:
            i += 1
            while i < len(lines) and lines[i].rstrip("\n") != "---" and (
                    lines[i][:1].isspace() or lines[i].startswith("- ")):
                i += 1
            continue
        if _STAMP_LINE_RE.match(ln):
            i += 1
            continue
        out.append(ln)
        i += 1
    return text


def source_sha(text: str) -> str:
    """The sha256 (hex) of `text` with its generated parts removed (`strip_generated`): the
    identity a VERSIONS.json row records and an installed copy is classed by."""
    return hashlib.sha256(strip_generated(text).encode("utf-8")).hexdigest()


def _frontmatter_close(lines: "list[str]") -> "int | None":
    if not lines or lines[0].rstrip("\n") != "---":
        return None
    return next((i for i in range(1, len(lines)) if lines[i].rstrip("\n") == "---"), None)


def _version_index(lines: "list[str]", close: int) -> "int | None":
    """The line index of `metadata.version` in a frontmatter block (`  version:` under the
    top-level `metadata:` key), or None."""
    in_meta = False
    for i in range(1, close):
        ln = lines[i]
        if ln[:1] not in (" ", "\t"):
            in_meta = ln.split(":", 1)[0] == "metadata"
            continue
        if in_meta and _VERSION_LINE_RE.match(ln):
            return i
    return None


def file_version(text: str) -> "str | None":
    """A file's `metadata.version`, or None when its frontmatter carries none."""
    lines = text.splitlines(keepends=True)
    close = _frontmatter_close(lines)
    if close is None:
        return None
    i = _version_index(lines, close)
    return None if i is None else _VERSION_LINE_RE.match(lines[i]).group(1)


def version_key(v: "str | None") -> "tuple[int, int, int] | None":
    """`1.2.3` as (1, 2, 3); None for anything that is not a plain semver."""
    m = _SEMVER_RE.match(v or "")
    return tuple(int(x) for x in m.groups()) if m else None


def stamp(text: str, rmx_version: "str | None" = None) -> str:
    """`text` with `metadata.installed_from: "<rmx version>+<source_sha, 12 hex>"` on the line
    after its `metadata.version` (task-H1.c D7), replacing any stamp it had. A file whose
    frontmatter carries no version is returned unchanged: the guard
    (`scripts/template-versions.py`) gives every packaged file one, so only a test fixture lacks
    it. `source_sha` of the result equals that of `text`."""
    if rmx_version is None:
        from refmatrix import __version__ as rmx_version
    lines = text.splitlines(keepends=True)
    close = _frontmatter_close(lines)
    if close is None:
        return text
    lines = lines[:1] + [ln for ln in lines[1:close] if not _STAMP_LINE_RE.match(ln)] + \
        lines[close:]
    close = _frontmatter_close(lines)
    i = _version_index(lines, close)
    if i is None:
        return text
    indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
    value = f"{rmx_version}+{source_sha(text)[:STAMP_SHA_HEX]}"
    lines.insert(i + 1, f'{indent}{STAMP_KEY}: "{value}"\n')
    return "".join(lines)


def stamp_bytes(data: bytes) -> bytes:
    """`stamp` of a packaged file's bytes (UTF-8); bytes that are not UTF-8 are returned as
    they are (the loader refuses them by name)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    return stamp(text).encode("utf-8")


def stamp_of(text: str) -> "str | None":
    """The `installed_from` value of a copy's frontmatter, or None."""
    lines = text.splitlines(keepends=True)
    close = _frontmatter_close(lines)
    if close is None:
        return None
    for ln in lines[1:close]:
        if _STAMP_LINE_RE.match(ln):
            return ln.split(":", 1)[1].strip().strip("'\"")
    return None


class VersionsUnreadable(ValueError):
    """The package's `templates/VERSIONS.json` is missing or is not a table (task-H1.c D7). A
    ValueError, so `install-hooks --apply` and `rmx init` exit 1 naming it; `--check` reports it
    as a refused line (`hooks.check_artifacts`)."""


def versions_table() -> dict:
    """`templates/VERSIONS.json` of the package this process imports: `{"files": {path under
    templates/: [{"version", "sha"}, ...]}}`, oldest row first. A package without it, or with
    one that is not that shape, raises ValueError naming the file: a release that cannot say
    which version a copy came from must not guess one."""
    node = resources.files(TEMPLATE_PKG) / VERSIONS_REL
    try:
        doc = json.loads(node.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise VersionsUnreadable(f"refmatrix/templates/{VERSIONS_REL}: cannot read it "
                                 f"({type(e).__name__}: {e}); the package is broken") from e
    files = doc.get("files") if isinstance(doc, dict) else None
    if not isinstance(files, dict):
        raise VersionsUnreadable(f"refmatrix/templates/{VERSIONS_REL}: no `files` map; the "
                                 "package is broken")
    return files


def _local_candidates(project_root: Path) -> "list[tuple[str, str, Path]]":
    """(dir, path under `.claude/<dir>/`, file) of every local unit candidate, sorted."""
    out = []
    base = Path(project_root) / ".claude"
    for d in LAYER_DIRS:
        top = base / d
        if not top.is_dir():
            continue
        for p in sorted(top.rglob("*")):
            if not p.is_file():
                continue
            inner = p.relative_to(top).as_posix()
            if _unit_rel(inner, d):
                out.append((d, inner, p))
    return out


def load_layers(project_root: "Path | str", *, keep=None,
                skip_local: "set[str] | frozenset" = frozenset(),
                practices: "list[str] | None" = None,
                stacks: "dict[str, dict] | None" = None) -> Layers:
    """Both layers of `project_root`. Never raises for a bad unit: each problem is an entry of
    `.errors` (the compile refuses on them; `--check` prints them). A local file at an
    installed packaged file's `.claude/` path (a rule or a skill) is that file's copy, compared
    by `--check`. A local file at a packaged trigger's or check's path is refused: those are
    never installed, so it can only be a local unit the loader would otherwise drop
    (bsd-i1b1 r1 #s-3).

    A pack file (`is_pack_file`) reaches a project only for a stack it selected, and no project
    selects one before H1.c records the selection (task-H1.b D6, L271; ADR-0007 #amend-9). So
    every pack file is left out of the project's render, compile and `--check`, and is listed
    in `.unselected`. The package's own fixture run reads the template files directly.

    task-H1.c1 (D3): a COMPOSED project passes `keep`, the selection (`compose.render`): a
    packaged file is in the layer when `keep(pf)` is true (a pack file of a selected stack and,
    for a cell, a rostered role; a file of an active practice; any other packaged file), and in
    `.unselected` otherwise. A local file at ANY packaged installed path is then never read as
    a local unit: the copy of a pack or practice file the selection left out is an orphan the
    composition removes, not a project's own unit (without this, the stale copy compiled as a
    local unit until `--apply` removed it). `skip_local` names the generated files (the overlay
    skills) and the D6-refused files, which are not local units either. With no `keep` the
    project is not composed and I1.b1's split above stands (H1.b's G2: a local file at a pack
    path is local).

    task-H1.c3 (D9-D13): `practices` names the active packs of a composed project (None: an
    uncomposed one, whose active packs are every packaged one, as I1.c left it); a local pack
    (`.claude/practices/<name>/`) among them is loaded here as local units. `stacks` maps each
    selected stack to its `supplies:` (D13). `practices.resolve` then checks the slot contract,
    applies the supersedes and amends, fills the parameters and records the active packs
    (`.practice`); every problem is an entry of `.errors`."""
    project_root = Path(project_root)
    packaged = packaged_files()
    if keep is None:
        layers = Layers(packaged=[pf for pf in packaged if not is_pack_file(pf.rel)],
                        unselected=[pf for pf in packaged if is_pack_file(pf.rel)])
    else:
        layers = Layers(packaged=[pf for pf in packaged if keep(pf)],
                        unselected=[pf for pf in packaged if not keep(pf)])
    all_installed = {pf.installed for pf in packaged if pf.installs}
    for pf in layers.packaged:
        d = pf.installed.split("/")[1]
        inner = pf.installed.split("/", 2)[2]
        if not _unit_rel(inner, d):
            continue
        where = f"refmatrix/templates/{pf.rel}"
        try:
            unit = _parse(pf.data, where, pf.rel, "packaged", require_unit=d in UNIT_ONLY_DIRS,
                          layer_dir=d)
        except UnitError as e:
            layers.errors.append(e)
            continue
        if unit is not None:
            layers.units.append(unit)
    packaged_at = {pf.installed: pf for pf in layers.packaged}
    for d, inner, path in _local_candidates(project_root):
        rel = f".claude/{d}/{inner}"
        if rel in skip_local:
            continue
        pf = packaged_at.get(rel)
        if pf is not None and pf.installs:
            continue
        if keep is not None and pf is None and rel in all_installed:
            continue
        try:
            if pf is not None:
                raise UnitError(rel, "duplicate path with a packaged unit",
                                f"refmatrix/templates/{pf.rel} compiles from the package and is "
                                "never installed here; give the local unit its own file name")
            unit = _parse(_read_bytes(path, rel), rel, f"{d}/{inner}", "local",
                          require_unit=d in UNIT_ONLY_DIRS, layer_dir=d)
        except UnitError as e:
            layers.errors.append(e)
            layers.local.append(LocalFile(where=rel, rel=f"{d}/{inner}", unit=None,
                                          error=f"{e.rule}: {e.detail}"))
            continue
        layers.local.append(LocalFile(where=rel, rel=f"{d}/{inner}", unit=unit))
        if unit is not None:
            layers.units.append(unit)
    from refmatrix import practices as practices_mod
    for name in practices_mod.local_names(project_root, practices):
        for d, inner, path in practices_mod.local_candidates(project_root, name):
            where = f"{practices_mod.LOCAL_DIR}/{name}/{d}/{inner}"
            rel = f"practices/{name}/{d}/{inner}"
            try:
                unit = _parse(_read_bytes(path, where), where, rel, "local",
                              require_unit=d in UNIT_ONLY_DIRS, layer_dir=d)
            except UnitError as e:
                layers.errors.append(e)
                layers.local.append(LocalFile(where=where, rel=rel, unit=None,
                                              error=f"{e.rule}: {e.detail}"))
                continue
            layers.local.append(LocalFile(where=where, rel=rel, unit=unit))
            if unit is not None:
                layers.units.append(unit)
    layers.practice = practices_mod.resolve(layers, project_root, practices, stacks)
    return layers


# ---- compile ---------------------------------------------------------------------------------

def section(body: str, anchor: str) -> "str | None":
    """The text under the heading that carries `{#anchor}`, up to the next heading of the same
    or a higher level, stripped; None when no heading carries the anchor."""
    lines = body.splitlines()
    tag = "{#" + anchor + "}"
    for i, ln in enumerate(lines):
        m = _HEADING_RE.match(ln)
        if m and ln.rstrip().endswith(tag):
            level = len(m.group(1))
            out = []
            for nxt in lines[i + 1:]:
                m2 = _HEADING_RE.match(nxt)
                if m2 and len(m2.group(1)) <= level:
                    break
                out.append(nxt)
            return "\n".join(out).strip()
    return None


def _resolve_text(u: Unit, skills: "dict[str, Unit]") -> str:
    frm = u.spec.get("from")
    if frm is None:
        if not u.text:
            raise UnitError(u.where, "no text", "the unit has no body and no `from:`")
        return u.text
    if u.text:
        raise UnitError(u.where, "two texts",
                        "the unit has both a body and `from:`; the text comes from one of them")
    sid, anchor = frm.split("#", 1)
    skill = skills.get(sid)
    if skill is None:
        raise UnitError(u.where, "bad from", f"`from: {frm}` names no skill unit `{sid}`")
    text = section(skill.body, anchor)
    if not text:
        raise UnitError(u.where, "bad from",
                        f"`from: {frm}`: {skill.where} has no non-empty section `{{#{anchor}}}`")
    return text


def _check_text(u: Unit, text: str) -> None:
    size = len(text.encode("utf-8"))
    limit = SIZE_LIMITS[u.kind]
    if size > limit:
        raise UnitError(u.where, "text over its size limit",
                        f"the {SIZE_NAMES[u.kind]} is {size:,} B; the limit for {u.kind} units is "
                        f"{limit:,} B (ADR-0007 #contract)")
    if u.kind in ("deny", "ask") and not _INSTEAD_RE.search(text):
        raise UnitError(u.where, "no Instead: line",
                        f"a {u.kind}'s text states the command to run instead, on a line that "
                        "starts `Instead:`")


def _check_probes(u: Unit) -> None:
    if u.kind == "ask" and not ASK_VERIFIED:
        raise UnitError(u.where, "ask is probe-gated",
                        "an `ask` unit compiles only once ASK_VERIFIED is on (probe P2's "
                        "committed evidence, task-I1.b0); it is off")
    for i, b in enumerate(u.bind):
        if b.get("mode") == "context" and not CONTEXT_VERIFIED and "fallback" not in b:
            raise UnitError(u.where, "context without a fallback",
                            f"bind[{i}] is a `context` inject with no `fallback`, and "
                            "CONTEXT_VERIFIED is off (probe P1): name `fallback: gate` or "
                            "`fallback: post`")


# CF2 `#builtins` (680-B1's case 2): a word holding one of these is a placeholder (D3b), and a
# builtin named by one is not judged.
_PLACEHOLDER_MARKS = ("<", ">", "{", "}", "[", "]", "$", "\u2026", "...")


def _check_builtins(u: Unit) -> None:
    """A unit's `run:` may call only builtins this rmx has: each bare `rmx rules builtin <name>`
    (`shell_calls.rmx_calls`) names a key of the compiling process's `checks.BUILTINS`. The
    compile judges itself, the code that writes the table (the hook runtime is `--check`'s and
    D4's to judge, Q-a): no runtime this rmx knows of can run a unit whose builtin it lacks.
    680-B1: the dev tree's table named `template-versions`, which deployed 0.93.1 lacked, and
    every commit read `fail`."""
    run = u.spec.get("run")
    if not isinstance(run, str):
        return
    from refmatrix import __version__, checks, shell_calls
    for words in shell_calls.rmx_calls(run):
        if len(words) < 3 or list(words[:2]) != ["rules", "builtin"]:
            continue
        name = words[2]
        if any(m in name for m in _PLACEHOLDER_MARKS) or name in checks.BUILTINS:
            continue
        raise UnitError(u.where, "unknown builtin",
                        # the refused call, quoted, not a route (H1.c3 AC-40's census)
                        f"'rmx rules builtin {name}': this rmx ({__version__}) has no such "
                        f"builtin; it has {', '.join(sorted(checks.BUILTINS))}")


def _entry(u: Unit, text: str) -> dict:
    e = {"id": u.id, "kind": u.kind, "bind": u.bind, "priority": u.priority,
         "census": list(u.spec.get("census") or []), "text": text,
         "source": u.where}
    for k in ("from", "on", "run", "exception"):
        if k in u.spec:
            e[k] = u.spec[k]
    e["sha"] = hashlib.sha256(json.dumps(e, sort_keys=True, ensure_ascii=False)
                              .encode("utf-8")).hexdigest()
    return e


def prefilter_table(entries: "list[dict]") -> "dict[str, list[str] | None]":
    """Per event, the sorted literals a raw envelope must contain for the dispatcher to read it;
    None for an event where some dispatchable bind has no prefilter (every envelope is read).
    Built from the dispatchable kinds only (lead ruling on RED's trap 5)."""
    lits: "dict[str, set | None]" = {}
    for e in entries:
        if e["kind"] not in DISPATCHABLE:
            continue
        for b in e["bind"]:
            ev = b["event"]
            if "prefilter" not in b:
                lits[ev] = None
            elif ev not in lits or lits[ev] is not None:
                lits.setdefault(ev, set()).add(b["prefilter"])
    return {ev: (sorted(v) if v is not None else None) for ev, v in sorted(lits.items())}


def compile_layers(layers: Layers) -> bytes:
    """The compiled file's bytes for `layers`, or CompileRefused naming every bad file and
    rule. Deterministic: units sorted by id, keys sorted, no time, no absolute path."""
    errors = list(layers.errors)
    by_id: "dict[str, list[Unit]]" = {}
    for u in layers.units:
        by_id.setdefault(u.id, []).append(u)
    for uid, us in sorted(by_id.items()):
        if len(us) > 1:
            names = ", ".join(sorted(x.where for x in us))
            for x in us:
                errors.append(UnitError(x.where, "duplicate id",
                                        f"the id `{uid}` is used by {len(us)} units ({names})"))
    skills = {u.id: u for u in layers.units if u.kind == "skill" and len(by_id[u.id]) == 1}
    entries = []
    for uid in sorted(by_id):
        if len(by_id[uid]) > 1:
            continue
        u = by_id[uid][0]
        try:
            text = _resolve_text(u, skills)
            _check_text(u, text)
            _check_probes(u)
            _check_builtins(u)
        except UnitError as e:
            errors.append(e)
            continue
        entries.append(_entry(u, text))
    if errors:
        raise CompileRefused(errors)
    doc = {"schema": COMPILED_SCHEMA,
           "generated_by": "rmx install-hooks --apply (task-I1.b1; do not edit)",
           "units": entries, "prefilter": prefilter_table(entries)}
    if layers.practice is not None:
        # task-H1.c3 D10: the active packs and where each comes from (both project kinds)
        doc["practices"] = layers.practice.record
    return (json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


# ---- decide ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Fired:
    unit: str
    kind: str
    outcome: str
    bind: int
    priority: int


def _outcome(kind: str, b: dict) -> "str | None":
    if kind in ("deny", "ask", "check", "rule", "skill"):
        return kind
    mode = b.get("mode")
    if mode == "context" and not CONTEXT_VERIFIED:
        return b.get("fallback")        # None: no verified route, so nothing is delivered
    return mode


def _key_values(tool_input: dict, key: str) -> "list[str]":
    """Every string value of `key` in a call's `tool_input`: the top-level one, then the one in
    each `edits[*]` item (MultiEdit carries `old_string` / `new_string` per edit, not at the
    top). task-I1.c, lead ruling L279 (T19 amended): `version-edit` covers MultiEdit, and a
    match key read only at the top level never saw a MultiEdit's version line."""
    out = []
    v = tool_input.get(key)
    if isinstance(v, str):
        out.append(v)
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        out.extend(ed[key] for ed in edits
                   if isinstance(ed, dict) and isinstance(ed.get(key), str))
    return out


def _input_matches(b: dict, tool_input: dict) -> bool:
    """`match` (every pair: some string value of that `tool_input` key, at the top level or in
    an `edits[*]` item, searched by its ERE) and `unless` (an ERE over the values that matched,
    or over every top-level string value when there is no `match`)."""
    match = b.get("match") or {}
    vals = []
    for key, ere in match.items():
        hit = [v for v in _key_values(tool_input, key) if re.search(ere, v)]
        if not hit:
            return False
        vals.extend(hit)
    unless = b.get("unless")
    if unless:
        if not match:
            vals = [v for v in tool_input.values() if isinstance(v, str)]
        if any(re.search(unless, v) for v in vals):
            return False
    return True


def _who(spec: str, env: dict) -> bool:
    if spec == "any":
        return True
    agent_id = env.get("agent_id")
    if spec == "main":
        return not agent_id
    if spec == "subagent":
        return bool(agent_id)
    want = spec[len("agent:"):]
    have = str(env.get("agent_type") or "")
    return bool(agent_id) and (have == want or have.endswith(":" + want))


def store_tree(cwd: "str | None") -> "Path | None":
    """The nearest directory at or above `cwd` that holds a project store (`.refmatrix/`), the
    user-level home store excluded; None when there is none or no cwd."""
    if not cwd:
        return None
    p = Path(cwd)
    if not p.is_dir():
        return None
    from refmatrix.taxonomy import user_home
    home = user_home()
    for d in (p, *p.parents):
        st = d / ".refmatrix"
        if st.is_dir() and st != home:
            return d
    return None


# L341 (2), bug-380 P11: the temp roots. A store tree whose RESOLVED path is under one is a
# scratch store (`CLAUDE.md` #development-commands puts the throwaway store there), not a store,
# for `where:`. No live or shared store lives under a temp root.
TEMP_ROOTS = ("/private/tmp", "/private/var/folders")
SCRATCH_ROOTS_ENV = "RMX_INSTRUCTIONS_SCRATCH_ROOTS"


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def hook_temp_roots() -> "tuple[str, ...]":
    """The temp roots of THIS process (the hook's), each resolved: `TEMP_ROOTS` and `$TMPDIR`
    (L341 (2)). Read from the process, never from a command's words: a `TMPDIR=/Users/… cmd`
    prefix does not widen it. A `$TMPDIR` that resolves to `/` or to the home or above it is no
    temp root (a misset one would make every project scratch).

    `RMX_INSTRUCTIONS_SCRATCH_ROOTS`, when set, NARROWS the set: a `:` list whose entries are
    each resolved and kept only when at or under a root above, so the knob never widens it, and
    an empty value means no scratch root. The test sandbox lives under `/private/tmp`, so the
    suite sets it empty and its stores model live trees; one test runs at this default
    (`tests/test_instruction_units.py::test_scratch_store_under_a_temp_root`)."""
    base = [os.path.realpath(r) for r in TEMP_ROOTS]
    tmp = os.environ.get("TMPDIR") or ""
    if os.path.isabs(tmp):
        r = os.path.realpath(tmp)
        home = os.path.realpath(os.path.expanduser("~"))
        at_home = r == home
        above_home = home.startswith(r.rstrip("/") + "/")     # `/` is above every home
        if not (at_home or above_home):
            base.append(r)
    knob = os.environ.get(SCRATCH_ROOTS_ENV)
    if knob is None:
        return tuple(dict.fromkeys(base))
    kept = [os.path.realpath(e) for e in knob.split(":") if os.path.isabs(e)]
    return tuple(dict.fromkeys(r for r in kept if any(_under(r, b) for b in base)))


def _scratch(tree: Path, roots: "tuple[str, ...]") -> bool:
    """Is the store tree `tree` a scratch store: its resolved path under a temp root (a temp
    symlink to the dev tree resolves to the dev tree and stays a store)."""
    real = os.path.realpath(tree)
    return any(_under(real, r) for r in roots)


def _where(spec: str, cwd: "str | None", roots: "tuple[str, ...]" = ()) -> bool:
    """`where:` at `cwd`. `roots`: the temp roots (`hook_temp_roots()`); a store tree under one is
    no store (L341 (2), bug-380 P11)."""
    if spec == "any" or cwd == UNKNOWN_ROOT:
        return True             # bug-384 (b): an unknown exported root fails closed
    if spec == "user-store":
        return _opens_user_store(None, cwd)     # a target with no call: judged by its walk
    if cwd == FRESH_DIR:
        return spec == "no-store"
    if spec == "store":
        tree = store_tree(cwd)
        return tree is not None and not _scratch(tree, roots)
    if spec == "project":
        return _in_project(cwd)
    if spec == "no-store":
        if not (bool(cwd) and Path(cwd).is_dir()):
            return False
        tree = store_tree(cwd)
        return tree is None or _scratch(tree, roots)
    # task-I1.c fold (L290 (5) M4/M5): `~` names the home the call's own `cd ~/…` expands to
    glob = os.path.expanduser(spec[len("path:"):])
    return bool(cwd) and (fnmatch.fnmatch(cwd, glob)
                          or fnmatch.fnmatch(str(Path(cwd).resolve()), glob))


# bug-663 (A1 on L591): the file at a work tree's top that says the tree carries rmx instructions
# (the compiled table `--apply` writes, tracked in this repo, so a clone carries it too).
PROJECT_MARKER = (".claude", "rmx-instructions.json")


def _in_project(target: "str | None") -> bool:
    """`where: project` (bug-663, A1 on L591): the target's git work tree (the nearest directory
    at or above it holding `.git`, the target itself need not exist yet: `cd tests && pytest`)
    has `PROJECT_MARKER` at its top. The project and an agent's clone of it carry the marker;
    another repo (`llm-tldr-alias-fix`, window 1's four over-blocks) does not. A project in no
    work tree (`rmx init` in a plain directory; the lane's sandbox project) counts by the marker
    at the nearest directory above the target that has one; a `mktemp` sandbox has none.
    Stat-only: no git call."""
    if not target or target.startswith("?"):
        return False
    p = Path(os.path.expanduser(target))
    if not p.is_absolute():
        return False
    for d in (p, *p.parents):
        if os.path.lexists(d / ".git"):
            return os.path.isfile(d.joinpath(*PROJECT_MARKER))
    return any(os.path.isfile(d.joinpath(*PROJECT_MARKER)) for d in (p, *p.parents))


def _git_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_DROP}
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


class NotARepository(StateUnreadable):
    """`git` said the directory is in no repository (exit 128, `not a git repository`). A
    `when:` git state reads it as NOT APPLICABLE, not as a failure (GREEN's flag 1, L288 (2)):
    outside any repository there is no tracked file and no HEAD, so `git-dirty` and `git-head`
    are false. Before the fold a test engineer's scratch file counted a dispatcher failure on
    every edit. Every other `git` failure stays a counted failure."""


class BudgetExceeded(StateUnreadable):
    """The dispatcher's own time budget ran out before a `when:` state was read (task-I1.b3
    #d8: it stops one second inside its entry's `timeout`). Its text names the budget."""


def _git_timeout(deadline: "float | None") -> "tuple[float, bool]":
    """(timeout for one git call, whether the dispatcher's budget is what bounds it): the
    per-call GIT_TIMEOUT_S, or what is left of the budget when that is less. Raises
    BudgetExceeded when nothing is left."""
    if deadline is None:
        return GIT_TIMEOUT_S, False
    left = deadline - time.monotonic()
    if left <= 0:
        raise BudgetExceeded("the dispatcher's time budget ran out before its `when:` state "
                             "was read")
    return (left, True) if left < GIT_TIMEOUT_S else (GIT_TIMEOUT_S, False)


def _git(cwd: Path, *args: str, deadline: "float | None" = None) -> str:
    """One git call, bounded by GIT_TIMEOUT_S (and by the dispatcher's budget `deadline`, a
    `time.monotonic()` value, when that comes first); a timeout, a missing git or a non-zero
    exit raises StateUnreadable naming the call (BudgetExceeded when the budget stopped it)."""
    cmd = ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
           "-c", "user.name=rmx-fixture", "-c", "user.email=rmx-fixture@localhost", *args]
    timeout, by_budget = _git_timeout(deadline)
    # git's outcome FIRST, then the call and its directory (L289 (2)): the counted row keeps
    # 200 characters of the cause, and the command and path used to fill them, so a row never
    # said which git error it was.
    call = f"`git {' '.join(args)}` in {cwd}"
    try:
        r = subprocess.run(cmd, cwd=str(cwd), env=_git_env(), capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired as e:
        if by_budget:
            raise BudgetExceeded(f"git stopped by the dispatcher's time budget after "
                                 f"{timeout:.2f}s; {call}") from e
        raise StateUnreadable(f"git timed out after {GIT_TIMEOUT_S}s; {call}") from e
    except OSError as e:
        raise StateUnreadable(f"git could not run: {e}; {call}") from e
    if r.returncode != 0:
        lines = [ln.strip() for ln in (r.stderr or r.stdout).splitlines() if ln.strip()]
        last = lines[-1] if lines else "(no output)"
        cls = (NotARepository if r.returncode == 128
               and any("not a git repository" in ln.lower() for ln in lines) else StateUnreadable)
        raise cls(f"git exit {r.returncode}: {last}; {call}")
    return r.stdout


def _when(when: dict, cwd: "str | None", deadline: "float | None" = None, *,
          own_file: "str | None" = None, call=None) -> bool:
    """Every named state holds. `git-dirty`: a tracked file under `paths` differs from HEAD
    (staged or not). `git-head`: the HEAD commit touched a file under `paths`. `repo` is
    relative to the call's effective target (`effective_targets`). One bounded git call per
    state (`_git`). A state that cannot be read raises StateUnreadable."""
    if not cwd:
        raise StateUnreadable("the call has no known directory, so its `when:` state cannot "
                              "be read")
    for state, arg in when.items():
        if state == "copy-into-worktree":
            # reads the call's own source and destination, not `cwd`, so it is judged in a
            # fresh directory too (bug-388: `cd $S && cp -r <store> <clone>/` passed there)
            if not _copy_into_worktree(call, deadline):
                return False
            continue
        if state == "ref-off-branch":
            if cwd == FRESH_DIR or _ff_to_branch(call, cwd, arg.get("branch") or "master",
                                                 deadline):
                return False
            continue
        if cwd == FRESH_DIR:
            return False    # a directory the call just made (P5): no repository, no state
        repo = Path(cwd) / arg.get("repo", ".")
        paths = list(arg.get("paths") or [])
        if arg.get("others") and own_file:
            # L290 (6), L294 (1): ANOTHER file differs; the one this call edits is left out
            paths.append(f":(exclude){os.path.realpath(own_file)}")
        try:
            if state == "git-dirty":
                out = _git(repo, "status", "--porcelain", "--untracked-files=no", "--", *paths,
                           deadline=deadline)
            else:
                out = _git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root",
                           "HEAD", "--", *paths, deadline=deadline)
        except NotARepository:
            return False    # flag 1 (L288 (2)): no repository, so the state does not hold
        if not out.strip():
            return False
    return True


_REDIRECT_RE = re.compile(r"^[0-9]*(&>>?|>>?|<)(.*)$")


def _git_args(call) -> "list[str]":
    """A git call's words after its verb, redirects (`2>&1`, `> f`, `>/dev/null`) dropped."""
    from refmatrix import shell_calls
    w, k = list(call.words), 1
    while k < len(w) and w[k].startswith("-"):
        k += 2 if w[k] in shell_calls.GIT_OPT_WITH_ARG else 1
    out, rest = [], w[k + 1:]
    i = 0
    while i < len(rest):
        m = _REDIRECT_RE.match(rest[i])
        if m:
            i += 1 if m.group(2) else 2      # `>` alone takes the next word as its file
            continue
        out.append(rest[i]); i += 1
    return out


def _local_origin(repo: str, deadline: "float | None") -> "str | None":
    """The directory of `repo`'s `origin` when it is a local path (`file://…` or absolute)."""
    try:
        url = _git(Path(repo), "remote", "get-url", "origin", deadline=deadline).strip()
    except BudgetExceeded:
        raise
    except StateUnreadable:
        return None
    if url.startswith("file://"):
        url = url[len("file://"):]
    return url if os.path.isabs(url) and os.path.isdir(url) else None


def _ff_to_branch(call, repo: str, branch: str, deadline: "float | None") -> bool:
    """bug-661 (A1 on L591, window 1's four approved deploys): is this git call a fast-forward
    of `repo` to a commit on `branch`: `merge --ff-only <ref>` or `pull --ff-only origin <ref>`
    (`-q` / `--quiet` beside it, one ref), where `<ref>` is an ancestor of `branch` IN THE
    LOCAL ORIGIN (`git merge-base --is-ancestor`). The origin is asked, not `repo`: at
    PreToolUse a `fetch && merge --ff-only <sha>` has not fetched the sha yet. A merge's ref
    that `repo` already resolves (`origin/master`) is read there first, as the sha it names.
    Anything not read (another verb, another flag, a `$` ref, no local origin, a ref git does
    not know, a git failure) is False, so the `ref-off-branch` state holds and the unit asks:
    `merge --ff-only cd330a51` after `fetch origin rel-0904` is off `master` and asks. Each git
    call is bounded (`_git`); the dispatcher's budget running out still raises."""
    if call is None or call.git_verb not in ("merge", "pull"):
        return False
    args = _git_args(call)
    flags = [a for a in args if a.startswith("-")]
    refs = [a for a in args if not a.startswith("-")]
    if "--ff-only" not in flags or any(f not in ("--ff-only", "-q", "--quiet") for f in flags):
        return False
    if call.git_verb == "merge" and len(refs) == 1:
        ref = refs[0]
    elif call.git_verb == "pull" and len(refs) == 2 and refs[0] == "origin":
        ref = refs[1]
    else:
        return False
    if "$" in ref or "`" in ref or ref.startswith("-"):
        return False
    origin = _local_origin(repo, deadline)
    if origin is None:
        return False
    try:
        if call.git_verb == "merge":
            try:
                ref = _git(Path(repo), "rev-parse", "--verify", "--quiet", ref + "^{commit}",
                           deadline=deadline).strip() or ref
            except BudgetExceeded:
                raise
            except StateUnreadable:
                pass                    # not in the deploy tree yet: the origin is asked
        _git(Path(origin), "merge-base", "--is-ancestor", ref, branch, deadline=deadline)
    except BudgetExceeded:
        raise
    except StateUnreadable:
        return False                    # not an ancestor (exit 1), or a ref git cannot read
    return True


def _worktree(path: str, deadline: "float | None") -> "str | None":
    """The top of the git work tree holding `path` (judged at its nearest existing ancestor,
    L294 (3), as T4 does for file tools), or None when there is none (`NotARepository`). Any
    other git failure raises, and is counted."""
    d = os.path.normpath(path)
    while not os.path.isdir(d):
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    if not os.access(d, os.R_OK | os.X_OK):
        # a directory this user cannot enter is no work tree it can copy into (found on the
        # lane: a slot user cannot enter /private/tmp/claude-501)
        return None
    try:
        return _git(Path(d), "rev-parse", "--show-toplevel", deadline=deadline).strip() or None
    except NotARepository:
        return None


def _copy_into_worktree(call, deadline: "float | None") -> bool:
    """The `copy-into-worktree` state (L290 (3), bsd-i1c S3): a `cp` / `ln` / `rsync` call
    whose destination (its last word) lies inside a git work tree other than the one its
    `.refmatrix` source is in: a store copied or linked into a clone. A destination that is not
    in a work tree (a backup, a scratch store) passes. Accepted under-match (L294 (4)): a
    destination that is a variable (`$R/.refmatrix/`), or a relative path after an unfollowed
    `cd`, is not resolved, and passes. An absolute (or `~`) source and destination are judged
    as themselves after any `cd` (`shell_calls.resolve_dir`, bug-388: before, any unknown or
    fresh `here` passed the call)."""
    if call is None or len(call.words) < 3:
        return False
    from refmatrix import shell_calls
    args = [w for w in call.words[1:] if not w.startswith("-")]
    if len(args) < 2:
        return False
    dest, srcs = args[-1], [a for a in args[:-1] if ".refmatrix" in a]
    if "$" in dest or "`" in dest or not srcs or "$" in srcs[0]:
        return False
    dest_dir = shell_calls.resolve_dir(call.here, dest)
    src_dir = shell_calls.resolve_dir(call.here, srcs[0])
    if dest_dir.startswith("?") or src_dir.startswith("?"):
        return False            # a relative path from a base not known: not resolved
    dest_top = _worktree(dest_dir, deadline)
    if dest_top is None:
        return False
    src_top = _worktree(src_dir, deadline)
    return dest_top != src_top


def _store_home(path: str) -> str:
    """A store root (`.../.refmatrix`) as the project directory it serves; any other path as
    is. `REFMATRIX_ROOT=X` and `--root X` name a store; `where` is judged on its tree."""
    p = os.path.normpath(path)
    return os.path.dirname(p) if os.path.basename(p) == ".refmatrix" else p


def _root_flag(words: "tuple[str, ...]") -> "str | None":
    """The value of a `--root X` / `--root=X` argument of one simple command, or None."""
    for i, w in enumerate(words[1:], start=1):
        if w == "--root" and i + 1 < len(words):
            return words[i + 1]
        if w.startswith("--root="):
            return w[len("--root="):]
    return None


def file_target(file_path: str, cwd: "str | None") -> "str | None":
    """The directory a file tool's call acts in (task-I1.c D3): the directory of `file_path`,
    so `where` and `when` are judged where the file is. A subagent's envelope carries the dev
    tree's `cwd` while it edits a clone, so a rule read off `cwd` judged the wrong tree.

    A relative `file_path` is joined to the envelope's `cwd`, never to this process's cwd
    (lead ruling L279 T3; mutant O4), and the join is NORMALISED before anything walks it:
    `<store>/../elsewhere/x` left as is would let `store_tree` climb its `..` parents back into
    the tree the path left (L278 (8); mutant O9, the first scratch D3's bug). A directory that
    does not exist yet (a Write creating `src/<new package>/mod.py`) is judged at its nearest
    existing ancestor (L279 T4), or `store_tree` would find no directory and call the call "no
    store". A relative path with no `cwd` has no known directory: None, which no `where` but
    `any` accepts and `when` refuses as unreadable."""
    p = os.path.expanduser(file_path.strip())
    if not os.path.isabs(p):
        if not cwd:
            return None
        p = os.path.join(cwd, p)
    d = os.path.dirname(os.path.normpath(p))
    while not os.path.isdir(d):
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    return d


# L288 P5: the target of a `cd $B` whose `B` the same command assigned from `$(mktemp …)` or
# `$(cat …)` (the sandbox shape briefs ask for): a directory the call made or was handed, with
# no store. Never a real path, so nothing walks it.
FRESH_DIR = "?fresh-dir"
# bug-384 (b), L345 (3): the root of an `export REFMATRIX_ROOT=…` that holds a `$` the line did
# not resolve (`$PWD` after an unfollowed `cd $X`): not known, so every `where:` holds there
# (fail closed). Never a real path, so nothing walks it.
UNKNOWN_ROOT = "?unknown-root"
# L360 (the user, Q130 = a; bug-388): a command target the walk could not resolve (`?cd $X`, a
# `--root` / `REFMATRIX_ROOT=` through a `$` it did not resolve) after `shell_calls.resolve_dir`
# made every absolute and `~` move known. `where: store` holds there (UNKNOWN, so the unit
# asks); every other `where:` judges it at the envelope's `cwd` (`_where_at`). Never a path.
UNRESOLVED = "?unresolved"
_FRESH_SUBST_RE = re.compile(r"^[\"']?\$\(\s*(?:mktemp|cat)\b")
_PWD_RE = re.compile(r"\$PWD(?!\w)|\$\{PWD\}")


def _export_root(words: "tuple[str, ...]") -> "str | None":
    """The `REFMATRIX_ROOT=X` an `export` call sets, or None (bug-380 P12)."""
    if not words or words[0] != "export":
        return None
    for w in words[1:]:
        if w.startswith("REFMATRIX_ROOT="):
            return w[len("REFMATRIX_ROOT="):]
    return None


def _call_target(c, cwd: "str | None") -> "str | None":
    """`_call_target_text`'s target."""
    return _call_target_text(c, cwd)[0]


def _call_target_text(c, cwd: "str | None") -> "tuple[str | None, str | None]":
    """(target, text): the text is the path as the line wrote it (`$M/$name`) when the target is
    `UNRESOLVED` or `UNKNOWN_ROOT`, else None (bug-660: `_scratch_text` reads it).

    The directory one simple command acts in: its `cd`-moved directory, its git `-C` repo,
    or the store tree `REFMATRIX_ROOT=X` / `--root X` / `export REFMATRIX_ROOT=X` names.

    The variables are resolved by ONE ordered walk, `shell_calls.calls` (bug-384 (a), L345 (3)):
    the last unconditional top-level assignment before the use wins, and P5's `$(mktemp …)` /
    `$(cat …)` (L288) are cases of it, a fresh directory (`shell_calls.FRESH`, judged here as
    `FRESH_DIR`, no store). Before, P5 was a regex over the whole command that ignored order,
    so `S=$(mktemp -d); S=<dev tree>; cd $S && git add -A` was judged fresh.

    An absolute or `~` root leaves any base (`shell_calls.resolve_dir`, bug-388): after an
    unfollowed `cd $X`, `--root <store tree>` is judged at that tree. A target the walk still
    could not resolve (`?cd $X`, `cd $HOME/…`, a root through a `$` it did not resolve) is
    `UNRESOLVED` (L360, Q130 = a): `where: store` holds there, so a store unit asks from any
    cwd; every other `where:` judges it at the envelope's `cwd` (P5, L320 (4), L324 (2);
    `_where_at`). Before L360 every `where:` judged it at `cwd`, which is closed only at a
    store cwd: from a no-store cwd (a clone, where subagents work) a store unit passed it
    (PATTERN unresolved-target-judged-at-cwd). The
    exception is an EXPORTED root (bug-384 (b)): `export REFMATRIX_ROOT=$PWD/…`
    after an unfollowed `cd $X` is `UNKNOWN_ROOT`, which every `where:` accepts, so
    `no-store-export` fires from any cwd; at cwd it passed from a no-store one (bug-380 P12
    moved the `$PWD` form onto `where:`). bug-380 P12: an exported root names its store tree as
    the one-process form does. r4-S1: `$PWD` / `${PWD}` is the call's own `here`."""
    from refmatrix import shell_calls
    t = c.repo
    moved = c.env.get("REFMATRIX_ROOT")
    if moved is None:
        moved = _root_flag(c.words)
    exported = False
    if moved is None:
        moved = _export_root(c.words)
        exported = moved is not None
    if moved and "$" in moved and c.here and (c.here == shell_calls.FRESH
                                              or not c.here.startswith("?")):
        moved = _PWD_RE.sub(lambda _m: c.here, moved)
    if moved and "$" in moved and c.resolved:
        moved = shell_calls.expand(moved, c.resolved)
    if moved and _FRESH_SUBST_RE.match(moved):
        return FRESH_DIR, None  # a root that is itself `$(mktemp …)` / `$(cat …)` (P5)
    if moved and "$" in moved:
        # fold 4 (L320 (4), bsd-i1c c2-M2): a root through a variable the line did not resolve
        return (UNKNOWN_ROOT if exported else UNRESOLVED), moved
    if moved:
        t = shell_calls.move(c.here, moved)
        if not t.startswith("?"):
            t = _store_home(t)
    if t == shell_calls.FRESH:
        return FRESH_DIR, None
    if t and t.startswith("?cd "):
        return (UNKNOWN_ROOT if exported else UNRESOLVED), t[len("?cd "):]
    return (None if (not t or t.startswith("?")) else t), None


def _site_views(c) -> list:
    """bug-660 (A1 on L591): a call in a function body, as it runs at each later call of the
    function in the line (`shell_calls.Call.sites`): there, not where the body was written. A
    call with no sites is itself. `R() { … .venv-eval/bin/rmx "$@"; }; cd $P && R init` (P a
    `mktemp` dir) runs the dev rmx in `$P`; read at the definition it was judged in the dev
    tree and asked (build-h1c2)."""
    from dataclasses import replace
    if not c.sites:
        return [c]
    return [replace(c, here=h, repo=(h if c.repo == c.here else c.repo), resolved=r, sites=())
            for h, r in c.sites]


_LEAD_VAR_RE = re.compile(r"^\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")
_MKTEMP_RE = re.compile(r"^\$\(\s*mktemp\b(.*)\)$", re.S)
_DOTDOT_RE = re.compile(r"(^|/)\.\.(/|$)")


def _scratch_text(text: str, binds: dict, roots: "tuple[str, ...]",
                  seen: "frozenset[str]" = frozenset()) -> bool:
    """bug-660 / bug-662 (A1 on L591, window 1's over-blocks): is an unresolved target text
    (`$M/$name`, `$S/f1probe-$1`) under a temp root (`roots`, P11) by what the line binds?
    True when it holds no `..`, and it is a literal absolute path under a root (the part
    before its first `$`), a `$(mktemp …)` whose template (else `$TMPDIR`) is under one, or
    starts with a `$NAME` whose EVERY binding in the line (`shell_calls.line_bindings`:
    wherever it sits, a function body, after a newline, before a `source`) is such a value.
    A name with no binding, or a binding the line does not show (`for`, `read`, `NAME+=`, a
    `local NAME`), is not scratch; nor is `$(cat …)` or a positional `$1`.

    Accepted under-matches (A1): a file the line sources (`. $SP/envrc`) or the inherited
    environment (an earlier `&&` that failed, leaving the name unset) rebinding the name, and a
    variable in the rest of the path (`$M/$name`) that holds `..`, are not seen."""
    v = text.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    if not roots or not v or _DOTDOT_RE.search(v):
        return False
    m = _MKTEMP_RE.match(v)
    if m:
        tmpl = [a.strip("\"'") for a in m.group(1).split()]
        tmpl = [a for a in tmpl if a.startswith("/")]
        base = os.path.dirname(tmpl[-1]) if tmpl else (os.environ.get("TMPDIR") or "/tmp")
        real = os.path.realpath(base)
        return any(_under(real, r) for r in roots)
    if v.startswith("$("):
        return False
    m = _LEAD_VAR_RE.match(v)
    if m:
        name = m.group(1) or m.group(2)
        vals = binds.get(name)
        if name in seen or not vals or any(x is None for x in vals):
            return False
        return all(_scratch_text(x, binds, roots, seen | {name}) for x in vals)
    if v == "~" or v.startswith("~/"):
        v = os.path.expanduser(v)
    if not v.startswith("/") or "`" in v:
        return False
    lit = v.split("$", 1)[0]
    base = lit if "$" not in v or lit.endswith("/") else os.path.dirname(lit)
    real = os.path.realpath(base)
    return any(_under(real, r) for r in roots)


def command_calls(cmd: str, cwd: "str | None") -> list:
    """(call, text, context, bare) for each simple command `cmd` runs, in the dispatcher's reading
    (`shell_calls.calls(dispatch=True)`: heredoc bodies skipped, quotes grouped into one masked
    word, `sh|bash|zsh -c` / `eval` arguments and shell-fed heredocs parsed as commands).
    `context` is the text plus the redirects and pipeline of every
    group the call runs inside (fold 3, bsd-i1c c-B1): what `unless` reads, so a test run in
    `( … ) 2>&1 | tee log` is captured by its subshell's tee.

    task-I1.c fold, L290 (2) (bsd-i1c S1, the replay's P1): a `command` ERE is judged per
    parsed simple command, never on the raw line, so a heredoc body, a commit message or a
    quoted regex is never a command, and the heads anchor at the call's start. A call's text
    is its view words joined by spaces, followed by the calls its `|` pipes into (`| tee
    <file>` belongs to the test run it captures; `; ls > out.txt` does not: M2).

    L312 (3) (I1.b3 fold 2's Y8 on the merged tree): a call's text includes its leading
    `NAME=value` words, so `REFMATRIX_ROOT=[^ ]+ +zapstore` hits the command carrying the
    assignment and only it. `bare` is the same text without them: a head anchored at the
    command (`^git`, `^find`) still reads `GIT_SSH_COMMAND=x git push` from its command word,
    as it did before the assignments joined the text."""
    from refmatrix import shell_calls
    calls = shell_calls.calls(cmd, cwd or "", dispatch=True)

    def own(c, lead: bool) -> str:
        return " ".join((c.assign_view if lead else ()) + c.view)

    texts, bares = [], []
    for i, c in enumerate(calls):
        tail, j = "", i
        while calls[j].piped and j + 1 < len(calls):
            j += 1
            tail += " | " + own(calls[j], True)
        texts.append(own(c, True) + tail)
        bares.append(own(c, False) + tail)
    # fold 3 (bsd-i1c c-B1): a group's redirects and pipeline are its closer's text
    # (`( pytest ) 2>&1 | tee log`, `{ …; pytest; } > log`, `for … done | tee log`)
    # A call that pipes into another command inside its group is captured by its own pipeline
    # only: `( pytest | tail -5 ) > x.log` files the filtered tail, not the run (RED fire[26]).
    tails = {c.closer_of: texts[i] for i, c in enumerate(calls) if c.closer_of is not None}
    return [(c, texts[i], texts[i] if c.piped else
             " ".join([texts[i]] + [tails[g] for g in c.enclosing if g in tails]), bares[i])
            for i, c in enumerate(calls)]


def _command_hits(b: dict, cmd: str, cwd: "str | None") -> list:
    """The calls of `cmd` that bind `b`'s `match.command` hits (on the call's own text) and
    its `unless` does not (on the call's text and its enclosing groups' redirects)."""
    ere, unless = (b.get("match") or {})["command"], b.get("unless")
    return [c for c, text, context, bare in command_calls(cmd, cwd)
            if (re.search(ere, text) or (bare != text and re.search(ere, bare)))
            and not (unless and re.search(unless, context))]


def effective_targets(env: dict) -> "list[str | None]":
    """The directories a tool call acts in (task-I1.b3 #d3): `where` and `when` are judged on
    these, never on the envelope's `cwd` alone. ch-bsd counted 360 of 551 live git events
    running `cd <clone> && git ...` under the dev tree's `cwd`
    (bsd-impressions #imp-capture-cwd-is-not-the-repo), so a rule bound to "the store tree"
    read off `cwd` would deny in the wrong tree and allow in the right one.

    A call whose `tool_input` has a `command` (Bash) yields one target per simple command of
    the line (`shell_calls.calls`, the walk bug-318's milestone capture shares): `cwd` moved by
    a leading `cd X &&` / `pushd X`, then by `git -C X`, `--root X` or `REFMATRIX_ROOT=X` (a
    store root counts as the tree it serves); an absolute or `~` move leaves any base, an
    unfollowed `cd $X` included (bug-388). A target still unresolved is `UNRESOLVED`
    (`_call_target`, L360): `where: store` holds there and every other `where:` judges it at
    cwd (`_where_at`). A file tool's call (a `file_path` in its `tool_input`) has one
    target, the directory of that file (`file_target`, task-I1.c D3). Any other call has one
    target, `cwd`. Distinct targets, in order.

    task-I1.c fold, L290 (2): a bind that matches `command` is decided per parsed call in
    `_bind_fires` (`_command_hits`), the call being its own target, so the old `command_ere`
    filter and its fallback to every call (a pattern spanning an operator judged on `cwd`) are
    gone. This serves binds with no `command` pattern: every call of the line counts."""
    cwd = env.get("cwd") or None
    ti = env.get("tool_input")
    cmd = ti.get("command") if isinstance(ti, dict) else None
    if not isinstance(cmd, str) or not cmd.strip():
        fp = ti.get("file_path") if isinstance(ti, dict) else None
        if isinstance(fp, str) and fp.strip():
            return [file_target(fp, cwd)]
        return [cwd]
    calls = [c for c, _text, _context, _bare in command_calls(cmd, cwd)]
    out: "list[str | None]" = []
    for c in (v for c0 in calls for v in _site_views(c0)):
        tgt = _call_target(c, cwd)
        if tgt == UNKNOWN_ROOT:
            tgt = cwd           # bug-384 (b) is for the command-matched path (no-store-export)
        if tgt not in out:
            out.append(tgt)
    return out or [cwd]


def _where_at(spec: str, target: "str | None", cwd: "str | None",
              roots: "tuple[str, ...]" = (), call=None) -> bool:
    """`where:` on one call's target. L360 (the user, Q130 = a; bug-388): an `UNRESOLVED`
    target is UNKNOWN on `where: store` (it holds, so the unit asks from any cwd) and judged at
    the envelope's `cwd` by every other `where:`. Judged at `cwd` alone, a store unit passed an
    unresolved `cd $X && rmx sync` from a no-store cwd (a clone), the PATTERN
    unresolved-target-judged-at-cwd that bug-381, bug-384 (b) and bug-388 each met.
    `user-store` reads the call's named root (`call`, None for a call that names none)."""
    if target == UNRESOLVED:
        if spec in ("store", "project"):
            return True         # bug-663: `project` holds on an unresolved `cd` as `store` does
        target = cwd
    if spec == "user-store" and target != UNKNOWN_ROOT:
        return _opens_user_store(call, target)
    return _where(spec, target, roots)


def _opens_user_store(call, target: "str | None") -> bool:
    """`where: user-store` (bug-389, bsd-0890 r1 S2 and the lead's ruling, 2026-11-29): does
    the call open a user-level store, `user_home()` or a store under it (`~/.refmatrix/global`)?
    A call that names a root (`--root X`, `REFMATRIX_ROOT=X`; `target` is the tree it serves)
    opens that root. One that names none opens the store `rmx` resolves from `target`, by the
    resolver `cli._root` uses (`discovery.resolve_root`): with no project store at or above
    it, the GLOBAL store, so a subagent's `rmx sync` from a clone writes `~/.refmatrix`. A
    fresh directory (P5) is a sandbox, whose recipe runs `rmx init` there first: no."""
    if not target or target == FRESH_DIR or target.startswith("?"):
        return False
    from refmatrix import discovery
    from refmatrix.taxonomy import user_home
    home = os.path.realpath(user_home())

    def user_level(path) -> bool:
        return _under(os.path.realpath(path), home)

    named = call is not None and (call.env.get("REFMATRIX_ROOT") is not None
                                  or _root_flag(call.words) is not None)
    if named:
        # `_store_home` made `<tree>/.refmatrix` its tree, and left any other root as is
        return user_level(os.path.join(target, ".refmatrix")) or user_level(target)
    return user_level(discovery.resolve_root(Path(target)))


def _bind_fires(b: dict, env: dict, deadline: "float | None" = None,
                roots: "tuple[str, ...]" = ()) -> bool:
    if env.get("hook_event_name") != b["event"]:
        return False
    tool = b.get("tool")
    if tool and not re.fullmatch(tool, str(env.get("tool_name") or "")):
        return False
    ti = env.get("tool_input")
    ti = ti if isinstance(ti, dict) else {}
    match = b.get("match") or {}
    spec = b.get("where", "any")
    cmd = ti.get("command")
    if "command" in match and isinstance(cmd, str):
        # L290 (2): the command ERE and `unless` per parsed call; the call is the target
        rest = {k: v for k, v in match.items() if k != "command"}
        if rest and not _input_matches({"match": rest}, ti):
            return False
        if not _who(b.get("who", "any"), env):
            return False
        cwd = env.get("cwd") or None
        binds = None
        for c in (v for c0 in _command_hits(b, cmd, cwd) for v in _site_views(c0)):
            target, text = _call_target_text(c, cwd)
            if target == UNRESOLVED and text is not None and roots:
                # bug-660 / bug-662 (A1 on L591): a target under a temp root by what the line
                # binds is a sandbox, judged as a fresh dir (no store, no project)
                if binds is None:
                    from refmatrix import shell_calls
                    binds = shell_calls.line_bindings(cmd)
                if _scratch_text(text, binds, roots):
                    target = FRESH_DIR
            if not _where_at(spec, target, cwd, roots, call=c):
                continue
            # an unknown root (exported or not) has no state to read: `when` is read at cwd
            at = cwd if target in (UNKNOWN_ROOT, UNRESOLVED) else target
            if b.get("when") and not _when(b["when"], at, deadline, call=c):
                continue
            return True
        return False
    if not _input_matches(b, ti):
        return False
    if not _who(b.get("who", "any"), env):
        return False
    fp = ti.get("file_path")
    own = None
    if isinstance(fp, str) and fp.strip():
        own = os.path.normpath(os.path.join(env.get("cwd") or "", os.path.expanduser(fp.strip())))
        own = own if os.path.isabs(own) else None
    cwd = env.get("cwd") or None
    for target in effective_targets(env):
        if not _where_at(spec, target, cwd, roots):
            continue
        at = cwd if target == UNRESOLVED else target
        if b.get("when") and not _when(b["when"], at, deadline, own_file=own):
            continue
        return True
    return False


def decide(entries: "list[dict]", envelope: dict, *,
           deadline: "float | None" = None,
           temp_roots: "tuple[str, ...] | None" = None) -> "list[Fired]":
    """The decision for one hook envelope over compiled entries (or `Unit.decision_entry()`s):
    every unit that fires, by its first firing bind, most decisive first (deny, ask, gate,
    context, post, then the rest), higher `priority` first within an outcome. The ONE decision
    the fixture runner and the dispatcher (I1.b3) share. `where` and `when` are judged on the
    call's effective targets (`effective_targets`). Raises StateUnreadable when a `when:`
    state cannot be read (BudgetExceeded when `deadline`, a `time.monotonic()` value, passed
    first).

    `temp_roots` (L341 (2), bug-380 P11): the temp roots a scratch store lives under; None is
    this process's (`hook_temp_roots()`, the dispatcher's). The fixture runner passes `()`: a
    fixture's `store: present` is a live store tree, built under `mkdtemp()` only because
    that is where the runner can build it."""
    roots = hook_temp_roots() if temp_roots is None else tuple(temp_roots)
    out = []
    for e in entries:
        for i, b in enumerate(e["bind"]):
            if _bind_fires(b, envelope, deadline, roots):
                oc = _outcome(e["kind"], b)
                if oc:
                    out.append(Fired(e["id"], e["kind"], oc, i, int(e.get("priority") or 0)))
                break
    out.sort(key=lambda f: (PRECEDENCE[f.outcome], -f.priority, f.unit))
    return out


# ---- the fixture runner ----------------------------------------------------------------------

@dataclass(frozen=True)
class FixtureResult:
    unit: str
    side: str
    index: int
    ok: bool
    outcome: "str | None"
    reason: str


def _safe_rel(rel: str) -> str:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        raise FixtureStateError(f"repo path {rel!r} must stay inside the fixture repo")
    return rel


def _build_state(tmp: Path, fx: dict) -> None:
    repo = fx.get("repo")
    if repo is not None:
        files = repo.get("files") or {}
        for rel, content in files.items():
            p = tmp / _safe_rel(str(rel))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(content), encoding="utf-8")
        try:
            _git(tmp, "init", "-q")
            _git(tmp, "symbolic-ref", "HEAD", f"refs/heads/{repo.get('branch') or 'main'}")
            commits = int(repo.get("commits") or 0)
            for n in range(commits):
                if n == 0:
                    _git(tmp, "add", "-A")
                    _git(tmp, "commit", "-q", "--allow-empty", "-m", "fixture commit 1")
                else:
                    _git(tmp, "commit", "-q", "--allow-empty", "-m", f"fixture commit {n + 1}")
        except StateUnreadable as e:
            raise FixtureStateError(str(e)) from e
        for rel in repo.get("dirty") or []:
            if str(rel) not in {str(k) for k in files} or commits < 1:
                raise FixtureStateError(f"dirty path {rel!r} is not a committed file of the "
                                        "fixture repo")
            with (tmp / _safe_rel(str(rel))).open("a", encoding="utf-8") as f:
                f.write("fixture: modified after the commits\n")
    if fx.get("store") == "present":
        (tmp / ".refmatrix").mkdir(exist_ok=True)


def _run_one(entry: dict, side: str, index: int, fx: dict) -> FixtureResult:
    uid = entry["id"]
    env = dict(fx["envelope"])
    tmp = None
    try:
        if "repo" in fx or "store" in fx:
            tmp = Path(tempfile.mkdtemp(prefix="rmx-fx-"))
            try:
                _build_state(tmp, fx)
            except (FixtureStateError, OSError, ValueError) as e:
                return FixtureResult(uid, side, index, False, None,
                                     f"its repo/store state could not be built: {e}")
            env["cwd"] = str(tmp)
        try:
            # L341 (2): a fixture's state models a live tree, wherever mkdtemp put it
            fired = decide([entry], env, temp_roots=())
        except StateUnreadable as e:
            return FixtureResult(uid, side, index, False, None, f"decide() failed: {e}")
        outcome = fired[0].outcome if fired else None
        if side == "pass":
            if outcome:
                return FixtureResult(uid, side, index, False, outcome,
                                     f"a pass envelope fired ({outcome})")
            return FixtureResult(uid, side, index, True, None, "")
        if not outcome:
            return FixtureResult(uid, side, index, False, None,
                                 "a fire envelope gave no outcome: no bind matched it")
        pre = entry["bind"][fired[0].bind].get("prefilter")
        raw = json.dumps(env, ensure_ascii=False)
        if pre and pre not in raw:
            return FixtureResult(uid, side, index, False, outcome,
                                 f"the raw envelope does not contain the prefilter {pre!r}, so "
                                 "the dispatcher would never read it")
        return FixtureResult(uid, side, index, True, outcome, "")
    finally:
        if tmp is not None:
            try:
                shutil.rmtree(tmp)
            except OSError as e:
                print(f"rmx: fixture temp dir {tmp} not removed: {e}", file=sys.stderr)


def run_fixtures(unit: Unit) -> "list[FixtureResult]":
    """Every `fire` and `pass` envelope of `unit` through `decide` (task-I1.b1 #d4): a fire
    envelope must give the unit's outcome AND carry the fired bind's prefilter in its raw JSON;
    a pass envelope must give nothing. `repo:` / `store:` states are built in a temp directory
    (real files, real `git`) and the envelope's `cwd` is set to it."""
    entry = unit.decision_entry()
    out = []
    for side in FIXTURE_SIDES:
        for i, fx in enumerate(unit.fixtures.get(side) or []):
            out.append(_run_one(entry, side, i, fx))
    return out


# ---- replay ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class ReplayHit:
    ts: str
    session_hash: str
    text_sha: str
    text: str


@dataclass
class ReplayReport:
    unit: Unit
    ring_dir: Path
    days: int
    files: int = 0
    scanned: int = 0
    unreadable: int = 0
    hits: "list[ReplayHit]" = field(default_factory=list)
    tool_binds: int = 0
    unmeasurable: "list[str]" = field(default_factory=list)


def find_unit(project_root: "Path | str", uid: str) -> Unit:
    """The unit `uid` of either layer, compiled or not (a deny is replayed before it ships,
    ADR-0007 #fixtures). Raises LookupError naming the unreadable files when it is absent."""
    layers = load_layers(project_root)
    hits = [u for u in layers.units if u.id == uid]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        raise LookupError(f"the id `{uid}` is used by {len(hits)} units: "
                          + ", ".join(u.where for u in hits))
    msg = f"no unit `{uid}` in the packaged or the local layer of {project_root}"
    if layers.errors:
        msg += "; unreadable unit files: " + "; ".join(str(e) for e in layers.errors)
    raise LookupError(msg)


def _ring_call(ev: dict) -> "tuple[str, dict] | None":
    """(tool name, tool_input) of a ring tool event, rebuilt from its `tool` (the builder's
    field, task 24.6 R4; `terse`'s first word on a line written before it) and its `detail`
    (`stm_capture.tool_event_fields`: Bash keeps the command, other tools a JSON of their
    input)."""
    detail = ev.get("detail")
    if not isinstance(detail, str):
        return None
    if ev.get("kind") == "git":
        return "Bash", {"command": detail}
    tool = (ev.get("tool") if isinstance(ev.get("tool"), str) and ev.get("tool")
            else str(ev.get("terse") or "").split(" ", 1)[0] or "tool")
    if tool == "Bash":
        return tool, {"command": detail}
    try:
        ti = json.loads(detail)
    except json.JSONDecodeError:
        return tool, {"command": detail}
    return tool, (ti if isinstance(ti, dict) else {"command": detail})


# Claude Code tools other than Bash, to tell a Bash-only `tool` pattern from a wider one.
_NON_BASH_TOOLS = ("Write", "Edit", "MultiEdit", "Read", "Grep", "Glob", "Agent", "Task",
                   "WebFetch", "WebSearch", "NotebookEdit")


def ring_unmeasurable_keys(b: dict) -> "list[str]":
    """The `match` keys of bind `b` the STM ring never stores (`stm_capture.tool_event_fields`):
    the bulk keys it drops for every tool, and for a bind that can only match Bash, every key
    but `command`. Replay leaves such a bind out of its hit count and names it (bsd-i1b1 r1 #b-1:
    a Write unit bound to `content` read "hits 0", a false all-clear before a deny ships)."""
    tool = b.get("tool")
    bash_only = bool(tool) and bool(re.fullmatch(tool, "Bash")) and not any(
        re.fullmatch(tool, t) for t in _NON_BASH_TOOLS)
    out = []
    for key in (b.get("match") or {}):
        if key in RING_DROPPED_KEYS or (bash_only and key != "command"):
            out.append(key)
    return out


def replay(store_root: "Path | str", unit: Unit, *, days: int = 30,
           now: "float | None" = None) -> ReplayReport:
    """Read-only over `<store>/stm/*.jsonl` as files (task-I1.b1 #d7): every tool event of the
    last `days` days, matched against the unit's tool-event binds (tool, `match`, `unless`).
    `who`, `where` and `when` are not evaluated: the ring holds no agent id, no cwd and no git
    state. No daemon, no store open."""
    ring = Path(store_root) / "stm"
    rep = ReplayReport(unit=unit, ring_dir=ring, days=days)
    binds = []
    for i, b in enumerate(unit.bind):
        if b.get("event") not in TOOL_EVENTS:
            continue
        rep.tool_binds += 1
        lost = ring_unmeasurable_keys(b)
        rep.unmeasurable += [f"bind[{i}].match.{k}" for k in lost]
        if not lost:
            binds.append(b)
    cutoff = (now if now is not None else time.time()) - days * 86400
    if not ring.is_dir():
        return rep
    for path in sorted(ring.glob("*.jsonl")):
        rep.files += 1
        try:
            fh = path.open("r", encoding="utf-8", errors="replace")
        except OSError:
            rep.unreadable += 1
            continue
        with fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    rep.unreadable += 1
                    continue
                if not isinstance(ev, dict) or ev.get("kind") not in ("tool", "git"):
                    continue
                if ev.get("kind") == "git" and not isinstance(ev.get("detail"), str):
                    continue
                ts = str(ev.get("ts") or "")
                try:
                    t = time.mktime(time.strptime(ts, "%Y-%m-%dT%H:%M:%S"))
                except ValueError:
                    rep.unreadable += 1
                    continue
                if t < cutoff:
                    continue
                rep.scanned += 1
                call = _ring_call(ev)
                if call is None:
                    continue
                tool, ti = call
                for b in binds:
                    if b.get("tool") and not re.fullmatch(b["tool"], tool):
                        continue
                    if "command" in (b.get("match") or {}) and isinstance(
                            ti.get("command"), str):
                        rest = {k: v for k, v in b["match"].items() if k != "command"}
                        # L290 (2): replay reads the command per call, as the dispatcher does
                        if (rest and not _input_matches({"match": rest}, ti)) or \
                                not _command_hits(b, ti["command"], None):
                            continue
                    elif not _input_matches(b, ti):
                        continue
                    text = ev["detail"]
                    rep.hits.append(ReplayHit(
                        ts=ts,
                        session_hash=hashlib.sha256(
                            str(ev.get("session") or path.stem).encode()).hexdigest()[:12],
                        text_sha=hashlib.sha256(text.encode()).hexdigest()[:12],
                        text=text))
                    break
    return rep


def format_replay(rep: ReplayReport, *, show: bool) -> "list[str]":
    """The replay's lines. The matched text is printed only with `show` (to the terminal; the
    hashes are what a report may carry)."""
    from refmatrix import stm
    u = rep.unit
    out = [f"rules replay {u.id} ({u.kind}, {u.where}): the last {rep.days} days of "
           f"{rep.ring_dir}"]
    if not rep.ring_dir.is_dir():
        out.append(f"no STM ring directory at {rep.ring_dir}")
    for name in rep.unmeasurable:
        out.append(f"unmeasurable: {name} is not stored in the ring; this bind is left out of "
                   "the hit count")
    if rep.tool_binds == 0:
        out.append("the unit binds no tool event (PreToolUse / PostToolUse): nothing in the "
                   "ring can match it")
    # The counts stand alone on their line: "in 1 ring file(s); hits 3" read as "1 … hits" to a
    # loose reader, which let a replay that counted every event as a hit look like one hit
    # (mutation M27a survived RED's regex, 2026-11-25).
    out.append(f"ring files read: {rep.files}")
    out.append(f"scanned {rep.scanned} tool events; hits {len(rep.hits)}")
    if rep.unreadable:
        out.append(f"unreadable: {rep.unreadable} ring line(s) or file(s) could not be parsed "
                   "and were not scanned")
    for h in rep.hits:
        out.append(f"  {h.ts}  session {h.session_hash}  sha256 {h.text_sha}")
        if show:
            out.append(f"      {h.text}")
    out.append(f"limits: each event's detail is cut at stm.DETAIL_MAX = {stm.DETAIL_MAX} "
               "characters, so text past it is not matched; ring events carry no agent id, so "
               "a `who`-bound unit's count is an upper bound; `when` (git state) and `where` "
               "(the call's directory) are not evaluated.")
    return out


# ---- the instruction ledger's `loaded` writer (task-I1.b2 #d7, #d8; ADR 0007 #ledger) --------
#
# `<store>/instructions/ledger.jsonl`: one row per delivery, appended through the helper the
# handoff ledger uses (`jsonl_ledger`, D6), so "was it delivered" is a row and not a belief.
# This module writes the `loaded` rows: the generated `InstructionsLoaded` entry runs
# `rmx rules loaded` for every CLAUDE.md, nested CLAUDE.md and rule load (ADR 0007
# #ledger-writers). The dispatcher (I1.b3), the SubagentStart entry (I1.g) and the `invoked`
# writer (I1.d) add their own outcomes later, through `append_ledger_row`.

LEDGER_REL = Path("instructions") / "ledger.jsonl"
LEDGER_SCHEMA = 1
LEDGER_KEEP_S = 90 * 86_400       # rows kept 90 days (D7); reaped at most once a day, on append
# The instruction ledger's clock: epoch seconds, `RMX_INSTRUCTIONS_NOW` when set (a test knob
# for the 90-day keep and the once-a-day reap, CLAUDE.md #test-discipline rule 6), else the
# wall clock. The handoff ledger's is `handoff.HANDOFF_NOW_ENV` (RED's trap 1, ruled as RED
# wrote it).
INSTRUCTIONS_NOW_ENV = "RMX_INSTRUCTIONS_NOW"
# ADR 0007 #ledger-row: every row carries exactly these keys, `None` where one does not apply.
LEDGER_KEYS = ("v", "ts", "session", "agent_id", "agent_type", "event", "tool", "unit",
               "unit_sha", "type", "outcome", "bytes", "cause")
_TEMPLATES_PREFIX = "refmatrix/templates/"


class LedgerWriteError(Exception):
    """A ledger row that could not be written; the message names the ledger's path."""


def ledger_path(root: Path) -> Path:
    return Path(root) / LEDGER_REL


def ledger_now() -> float:
    v = os.environ.get(INSTRUCTIONS_NOW_ENV)
    if v:
        try:
            return float(v)
        except ValueError:
            raise ValueError(f"{INSTRUCTIONS_NOW_ENV}={v!r} is not epoch seconds") from None
    return time.time()


def ledger_ts(epoch: float) -> str:
    """ISO-8601 with the local offset, to the second (`2026-11-26T01:20:28-08:00`)."""
    from datetime import datetime
    return datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds")


def ledger_row_epoch(row: dict) -> "float | None":
    """A row's time as epoch seconds (its `ts`), or None when it has none readable (the reap
    then keeps it)."""
    from datetime import datetime
    ts = row.get("ts")
    if not isinstance(ts, str):
        return None
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d.timestamp() if d.tzinfo else time.mktime(d.timetuple()) + d.microsecond / 1e6
    except (ValueError, OverflowError, OSError):
        # OverflowError / OSError: a year `mktime` / `timestamp` cannot convert, e.g.
        # `0001-01-01T00:00:00` (ch-bsd i1b2 r1 #b-1): no readable time, never a crash.
        return None


def file_unit(path: str) -> str:
    """D7: a loaded file that is not a unit is `file:<sha256 of its path>`, the path exactly as
    the envelope spells it (lead ruling on RED's trap 4): no path text enters the ledger. The
    view names it by hashing the known instruction files the same way (`known_files`)."""
    return "file:" + hashlib.sha256(str(path).encode("utf-8")).hexdigest()


def _installed_rel(source: str) -> str:
    """A compiled entry's `source` as the `.claude/` path its file has in a project: a local
    unit's source already is one; a packaged one is `refmatrix/templates/[practices/<name>/]
    <dir>/<inner>` and lands at `.claude/<dir>/<inner>` (`packaged_files`)."""
    if not source.startswith(_TEMPLATES_PREFIX):
        return source
    rest = source[len(_TEMPLATES_PREFIX):].split("/")
    if rest[0] == "practices" and len(rest) > 2:
        rest = rest[2:]
    return ".claude/" + "/".join(rest)


def _unit_of(project_root: Path, file_path: str) -> "tuple[str, str] | None":
    """(unit id, unit sha) of the compiled unit whose installed file is `file_path`, or None
    (a native rule, a CLAUDE.md, a file outside the project, no compiled file). A compiled file
    that exists and cannot be read raises `ValueError` naming it."""
    proj = Path(project_root).resolve()
    try:
        rel = Path(file_path).resolve().relative_to(proj).as_posix()
    except (OSError, ValueError):
        return None
    if not rel.startswith(".claude/"):
        return None
    cp = proj / COMPILED_REL
    try:
        doc = json.loads(cp.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise ValueError(f"{cp} unreadable ({type(e).__name__}: {e}); the row names the "
                         "file by hash, not by unit") from e
    for e in (doc.get("units") or []) if isinstance(doc, dict) else []:
        if isinstance(e, dict) and _installed_rel(str(e.get("source") or "")) == rel:
            return str(e.get("id")), str(e.get("sha"))
    return None


def append_ledger_row(root: Path, row: dict, *, now: "float | None" = None) -> dict:
    """Append one ledger row (exactly `LEDGER_KEYS`; missing keys are None, unknown keys are
    refused) through the shared helper, reaping at most once a day. Raises `LedgerWriteError`
    naming the ledger when the row is not written; a failed reap rides back as `reap_error`
    (the row was written)."""
    from refmatrix import jsonl_ledger
    extra = set(row) - set(LEDGER_KEYS)
    if extra:
        raise ValueError(f"ledger row: unknown keys {sorted(extra)} (ADR 0007 #ledger-row)")
    t = ledger_now() if now is None else now
    full = {k: row.get(k) for k in LEDGER_KEYS}
    full["v"] = LEDGER_SCHEMA
    full["ts"] = ledger_ts(t)
    p = ledger_path(root)
    try:
        res = jsonl_ledger.append(p, full, now=t, keep_s=LEDGER_KEEP_S,
                                  row_epoch=ledger_row_epoch)
    except OSError as e:
        raise LedgerWriteError(f"could not append to {p}: {type(e).__name__}: {e}") from e
    return {"row": full, "reaped": res.reaped, "reap_error": res.reap_error, "path": str(p)}


def record_loaded(root: Path, envelope: dict) -> dict:
    """The `loaded` row of one `InstructionsLoaded` envelope (task-I1.b2 #d8): `unit` the
    compiled unit's id when the file is a unit's installed file (`unit_sha` its compiled sha),
    else `file:<sha256 of the path>` (`unit_sha` the sha256 of the file's bytes, so a changed
    file is a new version); `type` = `memory_type`; `cause` = `load_reason` (a reload after
    compaction is told from a first load, ADR 0007 #ledger-writers); `bytes` the file's size;
    `agent_id` / `agent_type` from the envelope (None in the main session). No path, prompt or
    glob text is written (D7).

    Returns {"row", "reaped", "reap_error", "path", "problems"}: `problems` are what the row
    could not carry (an unreadable file, an unreadable compiled file), each said by the caller,
    which exits 1. Raises `ValueError` for an envelope with no `file_path`, and
    `LedgerWriteError` when the row is not written."""
    fp = envelope.get("file_path")
    if not isinstance(fp, str) or not fp:
        raise ValueError("InstructionsLoaded envelope carries no file_path")
    problems: "list[str]" = []
    try:
        hit = _unit_of(Path(root).parent, fp)
    except ValueError as e:
        hit = None
        problems.append(str(e))
    size = None
    digest = None
    try:
        data = Path(fp).read_bytes()
        size = len(data)
        digest = hashlib.sha256(data).hexdigest()
    except OSError as e:
        problems.append(f"the loaded file could not be read ({type(e).__name__}); "
                        "its bytes are not recorded")
    unit, unit_sha = hit if hit is not None else (file_unit(fp), digest)
    row = {"session": envelope.get("session_id"),
           "agent_id": envelope.get("agent_id") or None,
           "agent_type": envelope.get("agent_type") or None,
           "event": "InstructionsLoaded", "tool": None, "unit": unit, "unit_sha": unit_sha,
           "type": envelope.get("memory_type"), "outcome": "loaded", "bytes": size,
           "cause": envelope.get("load_reason")}
    out = append_ledger_row(root, row)
    out["problems"] = problems
    return out


# ---- known instruction files, by hash (task-I1.b2 #d9) ----------------------------------------

_IMPORT_RE = re.compile(r"(?m)^\s*@(\S+)\s*$")
_IMPORT_DEPTH = 5                 # Claude Code follows `@path` imports at most five hops deep
NESTED_GIT_TIMEOUT_S = GIT_TIMEOUT_S


def known_files(project_root: Path) -> "tuple[dict[str, str], list[str]]":
    """({`file:<sha>`: display name}, notes) for the instruction files Claude Code loads, so
    the view shows a file row by name (D9): the project's `CLAUDE.md`, `CLAUDE.local.md` and
    `.claude/CLAUDE.md`, nested `CLAUDE.md` files git tracks, `.claude/rules/**/*.md`, the
    user-level `~/.claude/CLAUDE.md` and `~/.claude/rules/**/*.md`, and every file those
    `CLAUDE.md` files import with an `@path` line (to `_IMPORT_DEPTH` hops).

    Each file is hashed in the form Claude Code hands a hook, absolute and resolved (probe P3,
    `workflow/measurements/instruction-probes.md` #P3: every `file_path` observed was absolute;
    lead ruling on RED's trap 4), and also as its unresolved absolute spelling, so a path
    through a symlink still matches. A name is the path relative to the project, or `~/…` for a
    user-level file. `notes` say what could not be listed (a `git ls-files` that failed); a
    file that is not there is not an error."""
    proj = Path(project_root).resolve()
    home = Path.home()
    names: "dict[str, str]" = {}
    notes: "list[str]" = []

    def name_of(p: Path) -> str:
        for base, prefix in ((proj, ""), (home, "~/")):
            try:
                return prefix + p.relative_to(base).as_posix()
            except ValueError:
                continue
        return p.name

    def add(p: Path) -> bool:
        try:
            if not p.is_file():
                return False
            r = p.resolve()
        except OSError:
            return False
        nm = name_of(r)
        for spelling in {str(p.absolute()), str(r)}:
            names.setdefault(file_unit(spelling), nm)
        return True

    roots: "list[Path]" = [proj / "CLAUDE.md", proj / "CLAUDE.local.md",
                           proj / ".claude" / "CLAUDE.md", home / ".claude" / "CLAUDE.md"]
    if (proj / ".git").exists():
        try:
            r = subprocess.run(["git", "-C", str(proj), "ls-files", "-z", "--",
                                ":(glob)**/CLAUDE.md"], capture_output=True,
                               timeout=NESTED_GIT_TIMEOUT_S, env=_git_env())
            if r.returncode == 0:
                roots += [proj / x for x in r.stdout.decode("utf-8", "replace").split("\0")
                          if x]
            else:
                notes.append("nested CLAUDE.md files not listed: git ls-files exit "
                             f"{r.returncode}")
        except (OSError, subprocess.TimeoutExpired) as e:
            notes.append(f"nested CLAUDE.md files not listed: {type(e).__name__}")
    for rules in (proj / ".claude" / "rules", home / ".claude" / "rules"):
        if rules.is_dir():
            for p in sorted(rules.rglob("*.md")):
                add(p)
    seen: "set[Path]" = set()
    frontier = [(p, 0) for p in roots]
    while frontier:
        p, depth = frontier.pop(0)
        if not add(p):
            continue
        r = p.resolve()
        if r in seen or depth >= _IMPORT_DEPTH:
            continue
        seen.add(r)
        try:
            text = r.read_text(encoding="utf-8")
        except (OSError, ValueError) as e:
            # Listed by name; its imports cannot be followed, and the view says so
            # (ch-bsd i1b2 r1 #m-2: this was an uncounted `continue`).
            notes.append(f"imports of {name_of(r)} not followed: {type(e).__name__}")
            continue
        for m in _IMPORT_RE.finditer(text):
            ref = m.group(1)
            q = Path(ref).expanduser() if ref.startswith("~") else (r.parent / ref)
            frontier.append((q, depth + 1))
    return names, notes


# ---- the dispatcher (task-I1.b3; ADR 0007 #dispatcher #once #cap #dispatcher-failure) -------
#
# `rmx rules fire --event <E>` is the one generated entry per tool event (D1). A bash prefilter
# in front of it (`hooks._dispatch_cmd`) reads the event's pattern from the sidecar this module
# renders (`render_sidecar`, written by `install-hooks --apply` beside the compiled table) and
# exits 0 on a miss without starting a process (D2). On a hit, `fire` reads the compiled table,
# decides (`decide`, the decision the fixture runner shares) on the call's effective targets
# (D3), and prints at most one JSON object: a deny, a gate (a deny once per context), an `ask`
# or a `context` only under its probe constant, or a `post` inject on the PostToolUse entry of
# the same call (D4). No path prints `allow`. A failure never blocks: `fire` returns the call's
# output (possibly none) AND its causes; the CLI says the causes on ONE stderr line and exits 1,
# and the generated command's counted-failure wrapper (`hooks._counted`) appends the one
# `<store>/hook_failures.jsonl` row and exits 0 (D8). No daemon call, no store open, no retry:
# the worst case is the entry's `timeout`, and the budget stops `fire` one second inside it.

# The tool entries' Claude Code `timeout`, seconds. `fire`'s own budget stops it one second
# inside (D8); each `when:` git call is GIT_TIMEOUT_S at most.
DISPATCH_TIMEOUT_S = 10
# A test-sized budget (CLAUDE.md #test-discipline rule 6): float seconds (RED's trap 12).
FIRE_BUDGET_ENV = "RMX_RULES_FIRE_BUDGET_S"
SIDECAR_REL = ".claude/rmx-instructions.prefilter"
HOOK_FAILURES_REL = "hook_failures.jsonl"
# What the SessionStart report has already said, per kind of failure (D8, D9: once per count).
FAILURES_REPORTED_REL = ".hook_failures.reported.json"
ONCE_SUBDIR = "instructions"
# A project with no store keeps its once entries here, under the hook's temp directory (D5).
ONCE_TMP_DIR = "rmx-instructions-once"
# hook_budget channels (D6): the bytes one entry's stdout may carry.
CHANNEL_OF = {"PreToolUse": "instruction_pre", "PostToolUse": "instruction_post"}
_ERE_SPECIAL_RE = re.compile(r"([.^$*+?()\[\]{}|])")
_LABEL = {"deny": "rule", "ask": "rule", "gate": "checklist", "context": "context",
          "post": "context"}
_ROW_OUTCOME = {"deny": "denied", "ask": "asked", "gate": "gated", "context": "injected",
                "post": "injected"}
_ONCE_OUTCOMES = ("gate", "context", "post")


def delivery_event(kind: str, b: dict) -> "str | None":
    """The event whose dispatcher delivers bind `b` of a `kind` unit: a `post` outcome (an
    inject's `mode: post`, or a `context` inject's `fallback: post` in a build with
    CONTEXT_VERIFIED off) rides the PostToolUse entry of the same call (RED's trap 2); every
    other outcome is delivered on the bind's own event. None when nothing is delivered."""
    if kind == "check":
        # task-I1.e #d4: a check's bind is its PostToolUse trigger in a clone (the call made a
        # commit; it is judged on HEAD), the only tool event a check delivers on.
        return "PostToolUse" if b.get("event") == "PostToolUse" else None
    oc = _outcome(kind, b)
    if not oc:
        return None
    if oc == "post":
        return "PostToolUse" if b.get("event") in TOOL_EVENTS else None
    return b.get("event")


def delivery_prefilter(entries: "list[dict]") -> "dict[str, list[str] | None]":
    """Per delivering event, the sorted prefilter literals a raw envelope must hold to reach
    Python; None for an event where some delivering bind has no prefilter (every envelope is
    read). The compiled table's `prefilter` keys by the bind's event; a `post` delivery needs
    its literals on PostToolUse, so the sidecar is built from this view."""
    lits: "dict[str, set | None]" = {}
    for e in entries:
        if e.get("kind") not in (*DISPATCHABLE, "check"):
            continue
        for b in e.get("bind") or []:
            ev = delivery_event(e["kind"], b)
            if ev is None:
                continue
            if e["kind"] == "check":
                # The clone leg's own literals (checks.LEG_PREFILTER), whatever the unit's bind
                # names: the leg decides on its own trigger (i1e-r1-S2 / M2, L323 (5)).
                from refmatrix.checks import LEG_PREFILTER
                if ev not in lits or lits[ev] is not None:
                    lits.setdefault(ev, set()).update(LEG_PREFILTER)
                continue
            if "prefilter" not in b:
                lits[ev] = None
            elif ev not in lits or lits[ev] is not None:
                lits.setdefault(ev, set()).add(b["prefilter"])
    return {ev: (sorted(v) if v is not None else None) for ev, v in sorted(lits.items())}


def delivery_matcher(entries: "list[dict]", event: str) -> "str | None":
    """The Claude Code `matcher` of `event`'s dispatcher entry: the tool patterns of every
    bind delivering on it, joined (`Bash|Edit|Write`), so a call of any other tool never starts
    the entry's bash at all; None (no matcher, every tool) when some delivering bind names no
    `tool`. L314 (5): the packaged checks put a Bash-only bind on PostToolUse in every project,
    and an entry with no matcher ran the prefilter's bash for every tool call."""
    tools: "set[str]" = set()
    for e in entries:
        if e.get("kind") not in (*DISPATCHABLE, "check"):
            continue
        for b in e.get("bind") or []:
            if delivery_event(e["kind"], b) != event:
                continue
            if not b.get("tool"):
                return None
            tools.add(str(b["tool"]))
    return "|".join(sorted(tools)) if tools else None


def delivery_matchers(project_root: "Path | str") -> "dict[str, str | None] | None":
    """`delivery_matcher` of each tool event for `project_root`'s layers; None when they do not
    compile (the render then keeps no matcher, as `delivery_events` keeps every event)."""
    try:
        compiled = compile_layers(load_layers(project_root))
    except CompileRefused:
        return None
    units = json.loads(compiled).get("units") or []
    return {ev: delivery_matcher(units, ev) for ev in TOOL_EVENTS}


def prefilter_ere(literals: "list[str] | None") -> str:
    """The literals as one POSIX ERE for bash's `[[ $J =~ $P ]]` (each ERE metacharacter
    escaped; a prefilter holds no quote, backslash or colon, `PREFILTER_FORBIDDEN`); "" when
    every envelope is read."""
    if literals is None:
        return ""
    return "|".join(_ERE_SPECIAL_RE.sub(r"\\\1", lit) for lit in literals)


# The literal the PreToolUse sidecar line gains when PreToolUse is in the recorded `instructions`
# option (task 1m D8): a subagent's envelope carries `"agent_id"`, the lead's does not, so a call
# of the lead's that mentions no other literal never starts Python.
LIMITS_LITERAL = "agent_id"
# bug-467 (L416): the lead's `Agent` call that names a brief holds `workflow/agents/`, the
# literal the hold's brief match needs, so the hold is judged in a project with no unit on `Agent`.
LIMITS_LITERALS = (LIMITS_LITERAL, "workflow/agents/")


def sidecar_table(compiled: bytes, events: "Iterable[str] | None" = None
                  ) -> "dict[str, list[str] | None]":
    """The table the prefilter sidecar renders (D2, task 24.4 a5): per tool event a unit delivers
    on, the sorted literals a raw envelope must hold (None: every envelope is read). The ONE
    computation: `render_sidecar` formats it as the bash sidecar and `modgen` emits it as the
    mod's packaged `PREFILTER`.

    task 1m D8: a PreToolUse line carries the `agent_id` literal (bug-467: and `workflow/agents/`,
    for the brief hold) beside the units' literals, so the agent run limits (`agent_limits`) see
    every subagent call and the lead's brief-naming `Agent` call; a line that is None stays None
    (every call is read already; adding the literal would turn it into a filter). With no unit
    on PreToolUse the line exists only when PreToolUse is in `events` (the recorded
    `instructions` option; None: the caller does not know it, so none), and is those literals
    alone."""
    table = delivery_prefilter(json.loads(compiled).get("units") or [])
    if "PreToolUse" in table or (events is not None and "PreToolUse" in set(events)):
        lits = table.get("PreToolUse", [])
        table["PreToolUse"] = None if lits is None else sorted({*lits, *LIMITS_LITERALS})
    return {ev: table[ev] for ev in TOOL_EVENTS if ev in table}


def render_sidecar(compiled: bytes, events: "Iterable[str] | None" = None) -> "bytes | None":
    """The prefilter sidecar for a compiled table (D2): one `<event>\\t<pattern>` line per tool
    event a unit delivers on (`sidecar_table`), read by the generated command with bash builtins
    only. The pattern is the ERE of the event's literals, or "" when some delivering bind has no
    prefilter (every call goes to Python). None when no unit delivers on a tool event and the
    limits step needs none: no file, and no tool entry (RED's trap 1). A release with no unit and
    no recorded PreToolUse option still renders no sidecar."""
    table = sidecar_table(compiled, events)
    evs = list(table)
    if not evs:
        return None
    lines = ["# rmx instruction prefilter: <event><TAB><ERE> (generated by rmx install-hooks "
             "--apply from .claude/rmx-instructions.json; do not edit)"]
    lines += [f"{ev}\t{prefilter_ere(table[ev])}" for ev in evs]
    return ("\n".join(lines) + "\n").encode("utf-8")


def delivery_events(project_root: "Path | str") -> "set[str] | None":
    """The tool events a unit of `project_root`'s layers delivers on: the render's rule (D1,
    RED's trap 1, lead ruling 2026-11-26): a tool event's dispatcher entry renders only when a
    unit's outcome lands on it, a PreToolUse-bound `context` unit's `post` fallback landing on
    PostToolUse. A deny-only project gets no PostToolUse entry: one bash spawn per tool call
    saved. None when the layers do not compile: the render then keeps every listed tool event,
    and the dispatcher counts the bad table on its first call.

    task 1m D8 amends the rule for PreToolUse only: its entry renders whenever PreToolUse is in
    the recorded option, unit or no unit (the agent run limits step runs there), so a caller
    that renders entries (`hooks._add_instruction_entries`) never asks this about PreToolUse."""
    try:
        compiled = compile_layers(load_layers(project_root))
    except CompileRefused:
        return None
    return set(delivery_prefilter(json.loads(compiled).get("units") or [])) & set(TOOL_EVENTS)


def fire_budget_s() -> float:
    """The dispatcher's own time budget: `RMX_RULES_FIRE_BUDGET_S` when set (a positive float),
    else one second inside the entry's `timeout` (D8). A set value that is not a positive
    number raises ValueError naming the variable."""
    raw = os.environ.get(FIRE_BUDGET_ENV)
    if raw is None or not raw.strip():
        return float(DISPATCH_TIMEOUT_S - 1)
    try:
        v = float(raw)
    except ValueError:
        raise ValueError(f"{FIRE_BUDGET_ENV}={raw!r} is not seconds") from None
    if not v > 0:
        raise ValueError(f"{FIRE_BUDGET_ENV}={raw!r} must be a positive number of seconds")
    return v


@dataclass
class FireResult:
    """`fire`'s answer: `stdout` (one JSON object, or None for "nothing") and `failures` (one
    line each; the CLI says them and exits 1 so the generated wrapper counts them, D8)."""
    stdout: "str | None" = None
    failures: "list[str]" = field(default_factory=list)
    units: "list[str]" = field(default_factory=list)   # ids of the units whose text was shown


@dataclass
class _Item:
    entry: dict
    fired: Fired
    event: str


def _read_table(project: Path) -> "list[dict]":
    """The compiled table's units. Raises ValueError naming the file when it is missing,
    unreadable or not the compiled shape (D8: the call is then allowed and counted)."""
    cp = project / COMPILED_REL
    try:
        doc = json.loads(cp.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"the compiled table {cp} is missing (run `rmx install-hooks "
                         "--apply`)") from None
    except (OSError, ValueError) as e:
        raise ValueError(f"the compiled table {cp} is unreadable ({type(e).__name__}: "
                         f"{e})") from None
    units = doc.get("units") if isinstance(doc, dict) else None
    if not isinstance(units, list) or not all(
            isinstance(u, dict) and isinstance(u.get("id"), str) and isinstance(u.get("bind"), list)
            and isinstance(u.get("text"), str) and isinstance(u.get("sha"), str) for u in units):
        raise ValueError(f"the compiled table {cp} is not a compiled unit table")
    return units


def _sidecar_has(project: Path, event: str) -> bool:
    """Whether the sidecar is readable and carries `event`'s line (the shell read it then)."""
    try:
        text = (project / SIDECAR_REL).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return False
    return any(ln.split("\t", 1)[0] == event for ln in text.splitlines())


def _ctx(env: dict) -> str:
    """The once key's context: the envelope's `agent_id` (a subagent or a teammate), else
    `main` (D5)."""
    return str(env.get("agent_id") or "main")


def once_dir(root: Path, session: str) -> Path:
    """Where `session`'s once entries live: `stm/<session>.emitted/instructions/` (b2's
    directory helper) in a store; with no store, under the hook's temp directory, keyed by
    the project (D5; RED's trap 13). Nothing here creates a store."""
    from refmatrix import stm
    if Path(root).is_dir():
        return stm.emitted_dir(root, session) / ONCE_SUBDIR
    proj = hashlib.sha256(str(Path(root).parent.resolve()).encode("utf-8")).hexdigest()[:16]
    return (Path(tempfile.gettempdir()) / ONCE_TMP_DIR / proj / stm._safe(session)
            / ONCE_SUBDIR)


def _once_path(d: Path, ctx: str, entry: dict) -> Path:
    from refmatrix import stm
    return d / f"{stm._safe(ctx)}.{stm._safe(entry['id'])}.{str(entry['sha'])[:16]}.json"


_UNREAD = object()       # `once_suppresses`: the caller did not read the marker for it


def context_marker(root: Path, session: str, env: dict):
    """This call's context's compaction marker (`stm.last_marker`: the subagent's own for an
    `agent_id`), read ONCE per `fire` call and handed to every `once_suppresses` of the call
    (bsd-i1b3 confirm-lite M-c: two reads printed the unreadable line twice, and the stderr
    lines reach the failure row and the SessionStart report). Read with `say=False`:
    `_marker_problem`'s failure line is the one line said. None with no store, no session or
    no marker."""
    from refmatrix import stm
    if not session or not Path(root).is_dir():
        return None
    agent = env.get("agent_id") or None
    return stm.last_marker(root, session, agent_id=str(agent) if agent else None, say=False)


def _marker_problem(root: Path, session: str, env: dict, marker) -> "str | None":
    """The one failure line when the context's marker is unreadable, else None (confirm-lite
    M-c: `last_marker`'s stderr line at exit 0 left a corrupt marker unsaid). `fire` adds it to
    its failures, prints its decision as usual and exits 1; the generated wrapper passes the
    decision through, exits 0 and counts ONE row (the contract every caught failure of `fire`
    uses: D8, `hooks._counted`)."""
    from refmatrix import stm
    if marker is None or marker.source != "unreadable":
        return None
    agent = env.get("agent_id") or None
    mp = stm.marker_path(root, session, str(agent) if agent else None)
    return (f"the compaction marker {mp} is unreadable; once entries reset on its mtime "
            "(the next compaction rewrites it)")


def once_suppresses(root: Path, session: str, env: dict, entry: dict, now: float,
                    marker=_UNREAD) -> bool:
    """Was `entry` already delivered in this context since its last compaction? An entry
    older than the context's marker (`stm.last_marker`: the subagent's own for an `agent_id`)
    suppresses nothing; an unreadable entry suppresses nothing (the inject is delivered again).

    An unreadable marker resets against the marker FILE's mtime, or, when even that cannot be
    read, against nothing; never against `now` (bsd-i1b3 r1 B1, 2026-11-26). `fire` counts
    the unreadable marker once per call (`_marker_problem`, confirm-lite M-c) and passes
    `marker`, read once per call (`context_marker`). 10.3 f5's "read it
    as a compaction now" is safe for an inject but traps a gate: no once entry is ever newer
    than `now`, so every retry was denied again (probe p1: gated, gated, gated), breaking AC-4
    and D5. The mtime still re-delivers once after the corrupt marker appeared, and the retry
    then passes."""
    from refmatrix import stm
    p = _once_path(once_dir(root, session), _ctx(env), entry)
    try:
        ts = float(json.loads(p.read_text(encoding="utf-8"))["ts"])
    except FileNotFoundError:
        return False
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if Path(root).is_dir():
        m = context_marker(root, session, env) if marker is _UNREAD else marker
        if m is not None:
            # `last_marker` gives an unreadable marker its file's mtime (0 when even that
            # cannot be read: it resets nothing); bsd-i1b3 confirm-lite M-c. `fire` counts it.
            if ts < m.ts:
                return False
    return True


def write_once(root: Path, session: str, env: dict, entry: dict, now: float) -> None:
    """Write `entry`'s once file for this context: one small file per key, by temp + replace,
    so parallel hooks never read-modify-write (D5). Raises OSError when it cannot."""
    d = once_dir(root, session)
    d.mkdir(parents=True, exist_ok=True)
    p = _once_path(d, _ctx(env), entry)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    doc = {"ts": now, "unit": entry["id"], "sha": entry["sha"], "agent_id": env.get("agent_id")}
    try:
        tmp.write_text(json.dumps(doc, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError as e:
            print(f"rmx rules fire: could not remove the temp once entry {tmp}: "
                  f"{type(e).__name__}: {e}", file=sys.stderr)
        raise


def _pointer_where(entry: dict, table: "dict[str, dict]") -> str:
    """The file (and anchor) a pointer line sends the reader to: the skill section of a
    `from:` unit, else the unit's own file, as its `.claude/` path."""
    frm = entry.get("from")
    if isinstance(frm, str) and "#" in frm:
        sid, anchor = frm.split("#", 1)
        skill = table.get(sid)
        if skill is not None:
            return f"{_installed_rel(str(skill.get('source') or sid))}#{anchor}"
    return _installed_rel(str(entry.get("source") or entry["id"]))


def _payload(event: str, outcome: str, body: str) -> dict:
    if outcome in ("deny", "gate"):
        return {"hookSpecificOutput": {"hookEventName": event, "permissionDecision": "deny",
                                       "permissionDecisionReason": body}}
    if outcome == "ask":
        return {"hookSpecificOutput": {"hookEventName": event, "permissionDecision": "ask",
                                       "permissionDecisionReason": body}}
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": body}}


def pack(items: "list[_Item]", event: str, outcome: str, table: "dict[str, dict]",
         cap: int) -> "tuple[str | None, list[_Item], list[_Item], list[_Item]]":
    """(stdout JSON, shown whole, shown as a pointer line, not shown) under the channel's `cap`
    UTF-8 bytes of stdout (D6, ADR 0007 #cap). Units go in decision order (most decisive, then
    priority), each labelled by kind; one that does not fit whole becomes ONE pointer line (its
    id, its file and anchor), and one whose pointer does not fit either is not shown. The JSON
    is ASCII (`\\u` escapes), so its length is its byte count."""
    channel = CHANNEL_OF.get(event, event)
    parts: "list[str]" = []
    whole: "list[_Item]" = []
    pointed: "list[_Item]" = []
    hidden: "list[_Item]" = []

    def size(ps: "list[str]") -> int:
        return len(json.dumps(_payload(event, outcome, "\n\n".join(ps))))

    for it in items:
        uid, text = it.entry["id"], it.entry["text"]
        label = _LABEL.get(it.fired.outcome, it.fired.outcome)
        block = f"[rmx {label}: {uid}]\n{text}"
        if size(parts + [block]) <= cap:
            parts.append(block)
            whole.append(it)
            continue
        ptr = (f"[rmx {label}: {uid}] {len(text.encode('utf-8')):,} B not shown: over the "
               f"{channel} hook channel ({cap:,} B); read {_pointer_where(it.entry, table)}")
        if size(parts + [ptr]) <= cap:
            parts.append(ptr)
            pointed.append(it)
        else:
            hidden.append(it)
    if not parts:
        return None, whole, pointed, hidden
    return json.dumps(_payload(event, outcome, "\n\n".join(parts))), whole, pointed, hidden


def _decide_each(entries: "list[dict]", env: dict, event: str, keep, deadline: float,
                 failures: "list[str]", errors: "list[tuple[dict, str]]", *,
                 temp_roots: "tuple[str, ...]") -> "list[_Item]":
    """`decide` one entry at a time, so one unit whose `when:` state cannot be read is counted
    (and allows) while the others still decide. The budget running out stops the rest.

    `temp_roots` (bug-639, perf-cc F11): this process's `hook_temp_roots()`, read ONCE per
    `fire` by the caller. Left to `decide` it was recomputed per unit: 80 calls and 1,138 lstat
    calls per PostToolUse commit check, 2 ms quiet but 15.7 s with 4 CPU-bound threads holding
    the GIL, which spent the budget before the checks started."""
    out: "list[_Item]" = []
    for e in entries:
        try:
            got = decide([e], env, deadline=deadline, temp_roots=temp_roots)
        except BudgetExceeded as ex:
            failures.append(f"budget: {ex} (unit {e['id']}; {FIRE_BUDGET_ENV} / "
                            f"{DISPATCH_TIMEOUT_S - 1}s default)")
            errors.append((e, "budget"))
            break
        except StateUnreadable as ex:
            failures.append(f"{e['id']}: {ex}")     # `<unit>: git exit <n>: <err>; …`
            errors.append((e, "state-unreadable"))
            continue
        for f in got:
            if keep(f.outcome):
                out.append(_Item(e, f, event))
    return out


def _row(env: dict, event: str, entry: "dict | None", outcome: str, *,
         nbytes: "int | None" = None, cause: "str | None" = None) -> dict:
    """A D7 ledger row: no command, path or prompt text."""
    return {"session": env.get("session_id"), "agent_id": env.get("agent_id") or None,
            "agent_type": env.get("agent_type") or None, "event": event,
            "tool": env.get("tool_name"), "unit": entry["id"] if entry else None,
            "unit_sha": entry.get("sha") if entry else None,
            "type": entry.get("kind") if entry else None, "outcome": outcome,
            "bytes": nbytes, "cause": cause}


def _check_once_path(root: Path, session: str, repo: Path, head: str) -> Path:
    """The once marker of one judged (repo, HEAD) in `session` (i1e-r1-S2, L323 (5)): a second
    matching call on an unchanged HEAD (a failed `git commit`, `git log --grep 'git merge'`)
    re-judged it and returned the same block, about 0.5 s and a repeated text each time."""
    from refmatrix import stm
    key = hashlib.sha256(str(repo).encode("utf-8")).hexdigest()[:16]
    return once_dir(root, session) / f"check.{key}.{stm._safe(head)}.json"


def _post_checks(root: Path, entries: "list[dict]", env: dict, deadline: float,
                 failures: "list[str]", errors: "list[tuple[dict, str]]",
                 rows: "list[dict]", *, window_s: "float | None" = None) -> "str | None":
    """task-I1.e #d4 (ADR-0007 #amend-8): trigger two, for a clone. Git hooks are not cloned,
    so when a Bash call matches a check's bind (`git commit`, `git merge`) in a repository with
    no generated `commit-msg` hook, the checks run on the commit the call made, HEAD: the
    index after the call is not the commit (`git add … && git commit` and `commit -a` stage
    inside the call), so this is PostToolUse and reads HEAD (M8). Where the generated hook is
    installed it already judged the commit: nothing runs, nothing is written (M7).

    The dispatcher's own table only says the leg exists (a check unit binds the call); each
    repository is judged by ITS OWN compiled table (bug-641, perf-cc F14: the dispatcher's
    checks ran in any repo a call committed in, so a commit in another project "broke" four
    checks that could not start there). A repository with no table is not judged.

    Appends the `check_run` / `check_failed` rows to `rows` and returns the text for
    `additionalContext` (None when every check passed or none ran). The commands share the
    dispatcher's budget (`deadline`, `window_s` long): one it stops or never starts is `not
    judged`, named with the window (bug-640). Inside the daemon's verb host (the mod path) the
    judgment runs in a child process (bug-638, perf-cc F12): in a lane thread it shared the
    daemon's GIL, and on a saturated daemon the work before the checks spent the whole budget."""
    cand = [e for e in entries if e.get("kind") == "check"]
    if not cand:
        return None
    if env.get("tool_name") != "Bash":
        return None
    ti = env.get("tool_input")
    cmd = ti.get("command") if isinstance(ti, dict) else None
    if not isinstance(cmd, str) or not cmd.strip():
        return None
    from refmatrix import checks
    # i1e-r1-S2 / M2 (L323 (5)): the leg's own trigger (checks.LEG_CALL_RE) decides, not each
    # unit's bind: `git +merge` matched `git merge-base` (17% of matching calls in 3 days) and
    # missed `git -C <dir> commit`.
    targets = checks.leg_calls(cmd, str(env.get("cwd") or ""))
    if not targets:
        return None
    from refmatrix import httpsock
    if httpsock.in_host() is not None:
        texts = _judge_in_child(root, env, targets, deadline, window_s, failures, rows)
    else:
        texts = _judge_commits(root, env, targets, deadline, window_s, failures, rows)
    return "\n\n".join(texts) if texts else None


def _judge_commits(root: Path, env: dict, targets: "list[str | None]", deadline: float,
                   window_s: "float | None", failures: "list[str]",
                   rows: "list[dict]") -> "list[str]":
    """The leg's judgment of each repository the call committed in (`targets`, from
    `checks.leg_calls`): the texts to report; rows and failures appended."""
    from refmatrix import checks
    texts: "list[str]" = []
    seen: "set[str]" = set()
    for target in targets:
        if not target or not Path(target).is_dir():
            continue
        try:
            repo = checks.toplevel(target)
        except checks.CheckError:
            continue                     # the call ran outside a work tree: no commit to judge
        if str(repo) in seen:
            continue
        seen.add(str(repo))
        ctx = None
        session = str(env.get("session_id") or "")
        try:
            if checks.generated_hook_installed(repo):
                continue
            own = checks.load_checks(repo)      # bug-641: the repository's own table
            if not own:
                continue                        # no table: the repository keeps no check
            head = checks._rev(repo, "HEAD")
            once = _check_once_path(root, session, repo, head) if (session and head) else None
            if once is not None and once.exists():
                continue                 # this HEAD was judged in this session already
            # bug-636: the one builder both triggers share; it demotes a merge made off the
            # trunk (RED into GREEN, master into a branch) to the commit checks over its range
            # (i1e-r1-S1, i1e-c-S2).
            ctx = checks.check_context(repo, head=True)
            rep = checks.run_checks(own, ctx, deadline=deadline, window_s=window_s)
            if rep.finished:
                _mark_check_once(once, failures)    # bug-640: a cut commit is judged again
        except checks.CheckError as e:
            failures.append(f"the checks of {repo} could not run: {e}")
            continue
        finally:
            if ctx is not None:
                ctx.close()
        rows.extend(checks.ledger_rows(rep, session=env.get("session_id"),
                                       agent_id=env.get("agent_id") or None,
                                       agent_type=env.get("agent_type") or None,
                                       tool=env.get("tool_name")))
        if rep.failed:
            short = (ctx.commit or "")[:7]
            texts.append(_check_header(rep, short, repo) + "\n"
                         + "\n".join(checks.format_report(rep, where=f" {short}")))
    return texts


def _check_header(rep, short: str, repo: Path) -> str:
    """bug-640: the header says what the commit BREAKS (a check that ran and failed) apart from
    what did not judge it (`could not run`, `not judged`): arch-265's commit read "breaks 1
    check" while its lint printed 0 errors. The closing line (checks.NEXT_STEP_LINES'
    `made` / `unjudged`) says what to do; the header does not repeat it."""
    cnr = [r for r in rep.failed if r.outcome == "could not run"]
    parts = []
    if rep.broken:
        parts.append(f"breaks {len(rep.broken)} check(s)")
    if cnr:
        parts.append(f"{len(cnr)} check(s) could not run")
    if rep.not_judged:
        parts.append(f"{len(rep.not_judged)} check(s) not judged (the dispatcher's time budget)")
    return f"[rmx check] commit {short} in {repo}: " + "; ".join(parts) + ":"


# bug-638: the child the leg runs in on the mod path, and the grace it gets past the budget to
# start, answer and exit (its checks are killed at the budget's deadline in the child).
LEG_CHILD_GRACE_S = 1.0
LEG_CHILD_CODE = ("import sys; from refmatrix.instructions import leg_child_main; "
                  "sys.exit(leg_child_main())")


def _judge_in_child(root: Path, env: dict, targets: "list[str | None]", deadline: float,
                    window_s: "float | None", failures: "list[str]",
                    rows: "list[dict]") -> "list[str]":
    """bug-638 (perf-cc F12): `_judge_commits` in a child process, off the daemon's GIL. The
    child gets the budget that is left, so the time to start it counts as time used before the
    checks. A child that fails or answers nothing readable is a failure, said (the commit is not
    judged, never passed)."""
    left = deadline - time.monotonic()
    req = {"root": str(root), "env": env, "targets": targets, "left_s": left,
           "window_s": window_s}
    try:
        r = subprocess.run([sys.executable, "-c", LEG_CHILD_CODE], input=json.dumps(req),
                           capture_output=True, text=True,
                           timeout=max(left, 0.0) + LEG_CHILD_GRACE_S)
    except subprocess.TimeoutExpired:
        failures.append(f"the commit check's child process did not answer within the budget "
                        f"({max(left, 0.0):.1f}s left, +{LEG_CHILD_GRACE_S:g}s); the commit is "
                        "not judged")
        return []
    except OSError as e:
        failures.append(f"the commit check's child process could not start ({e}); the commit "
                        "is not judged")
        return []
    try:
        out = json.loads(r.stdout)
        texts, kid_failures, kid_rows = out["texts"], out["failures"], out["rows"]
    except (ValueError, KeyError, TypeError):
        tail = " / ".join(ln for ln in (r.stderr or "").splitlines()[-3:] if ln.strip())
        failures.append(f"the commit check's child process exited {r.returncode} with no "
                        f"readable answer ({tail or 'no stderr'}); the commit is not judged")
        return []
    failures.extend(kid_failures)
    rows.extend(kid_rows)
    return texts


def leg_child_main() -> int:
    """The child `_judge_in_child` starts: one JSON request on stdin ({root, env, targets,
    left_s, window_s}), one JSON answer on stdout ({texts, failures, rows})."""
    req = json.loads(sys.stdin.read())
    failures: "list[str]" = []
    rows: "list[dict]" = []
    deadline = time.monotonic() + float(req["left_s"])
    texts = _judge_commits(Path(req["root"]), req["env"], req["targets"], deadline,
                           req.get("window_s"), failures, rows)
    sys.stdout.write(json.dumps({"texts": texts, "failures": failures, "rows": rows}))
    return 0


def _mark_check_once(path: "Path | None", failures: "list[str]") -> None:
    """Write the (repo, HEAD) once marker; one that cannot be written is said (the next call
    re-judges, which costs time and repeats the text, never a missed check)."""
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"ts": ledger_now()}) + "\n", encoding="utf-8")
    except OSError as e:
        failures.append(f"the check once marker {path} was not written "
                        f"({type(e).__name__}: {e}); the next matching call re-judges HEAD")


def _with_check_text(stdout: "str | None", event: str, text: str) -> str:
    """The check report joined to whatever `fire` already prints for the call (one JSON object
    per hook), under the event's channel cap: a report that does not fit is cut, and the cut
    says how to read the rest."""
    from refmatrix.hook_budget import budget
    cap = budget(CHANNEL_OF[event])
    prior = ""
    if stdout:
        prior = str(json.loads(stdout)["hookSpecificOutput"].get("additionalContext") or "")
    body = f"{prior}\n\n{text}" if prior else text
    if len(json.dumps(_payload(event, "post", body))) > cap:
        note = "\n… cut at the hook channel's cap; run `rmx rules check --on <event>` for all"
        lo, hi = 0, len(text)
        while lo < hi:                   # the longest prefix whose escaped JSON fits
            mid = (lo + hi + 1) // 2
            if len(json.dumps(_payload(event, "post", (prior + "\n\n" if prior else "")
                                         + text[:mid] + note))) <= cap:
                lo = mid
            else:
                hi = mid - 1
        body = (prior + "\n\n" if prior else "") + text[:lo] + note
    return json.dumps(_payload(event, "post", body))


def _notice_bytes(notice: str) -> int:
    """The stdout bytes the near-limit notice adds to a context: its escaped JSON text and the
    escaped blank line after it."""
    return len(json.dumps(notice)) - 2 + len(json.dumps("\n\n")) - 2


def _with_limits_notice(stdout: "str | None", event: str, notice: str) -> "str | None":
    """L558: the agent run limits' near-limit line first in the call's context (`stdout` is
    a context or nothing), or None when the result is over the channel's cap."""
    from refmatrix.hook_budget import budget
    prior = ""
    if stdout:
        prior = str(json.loads(stdout)["hookSpecificOutput"].get("additionalContext") or "")
    out = json.dumps(_payload(event, "context", f"{notice}\n\n{prior}" if prior else notice))
    return out if len(out) <= budget(CHANNEL_OF[event]) else None


def parse_envelope(raw: str) -> "tuple[dict | None, str | None]":
    """`(envelope, None)`, or `(None, why)` when `raw` is not a JSON object: the ONE reading of
    the dispatcher's stdin, shared by `fire` and `rmx rules fire` (task 24.2a R8)."""
    try:
        env = json.loads(raw)
    except ValueError as e:
        return None, f"the hook envelope is not JSON ({e})"
    if not isinstance(env, dict):
        return None, "the hook envelope is not a JSON object"
    return env, None


def decision_of(stdout: "str | None") -> dict:
    """What `fire` printed, as data: `{"decision": "deny" | "ask" | None, "reason", "context"}`
    (the inverse of `render_decision`)."""
    if not stdout:
        return {"decision": None, "reason": None, "context": None}
    out = json.loads(stdout)["hookSpecificOutput"]
    return {"decision": out.get("permissionDecision"),
            "reason": out.get("permissionDecisionReason"),
            "context": out.get("additionalContext")}


def render_decision(event: str, decision: "str | None", reason: "str | None",
                    context: "str | None") -> "str | None":
    """The one JSON object the dispatcher prints for a decision (`decision_of`'s inverse), or
    None for "nothing": a deny or an ask carries its reason, anything else its context."""
    if decision in ("deny", "ask"):
        return json.dumps(_payload(event, decision, reason or ""))
    if context:
        return json.dumps(_payload(event, "context", context))
    return None


def fire(root: Path, event: str, raw: str, *, started: float) -> FireResult:
    """One tool call through the compiled table (task-I1.b3 D3-D7): what the generated
    `rmx rules fire --event <event>` prints and the failures it must count. `root` is the
    store the entry was generated for (it may not exist: then no ledger row is written, the
    once entries go under the temp directory, and nothing creates a store); `started` is a
    `time.monotonic()` value, the start of the budget.

    Deny beats ask beats gate beats context (D3): the most decisive class that has a unit to
    deliver is the output; the others wait for the retry. A gate is delivered only once its
    once entry is written (D5); one that cannot be written is allowed and counted, so a gate
    never denies twice. Never `allow` (D4).

    task 1m (D5, D6, D8): on PreToolUse for a subagent's call the agent run limits step goes
    FIRST. At a limit its deny is the call's whole output: no unit runs and no ledger row is
    written for one. Otherwise the units decide, and the call is counted after them, unless its
    final outcome was a deny or a gate (a gated call and its retry count once).

    L558: a call that brings a count to 80% of its limit carries the step's near-limit line
    (`agent_limits.near_notice`; L610's once-said line for a retired `lane_runs=` / `commits=`
    key rides the same way) first in its context, when the units' outcome is a context or
    nothing; the units are packed under the cap less the line's bytes, so both fit. Under a
    deny, an ask or a gate the line is not shown and stays armed for the next call."""
    res = FireResult()
    root = Path(root)
    env, why = parse_envelope(raw)
    if env is None:
        res.failures.append(why)
        return res
    step = None
    if event == "PreToolUse":
        from refmatrix import agent_limits
        step = agent_limits.Step.begin(root, env)
        res.failures.extend(step.failures)
        step.failures = []
        if step.deny:
            res.stdout = json.dumps(_payload(event, "deny", step.deny))
            return res

    def finish(outcome: "str | None") -> FireResult:
        if step is not None and step.notice and outcome in (None, "context"):
            merged = _with_limits_notice(res.stdout, event, step.notice)
            if merged is None:
                res.failures.append("agent limits: the near-limit notice does not fit the "
                                    f"{CHANNEL_OF[event]} cap; not shown")
            else:
                res.stdout = merged
                res.failures.extend(step.notice_given())
        # D6: counted after the units decided, unless the final outcome was a deny or a gate
        if step is not None and outcome not in ("deny", "gate"):
            res.failures.extend(step.count())
        return res

    project = root.parent
    store = root.is_dir()
    try:
        entries = _read_table(project)
        now = ledger_now()
        window_s = fire_budget_s()
        deadline = started + window_s
    except ValueError as e:
        res.failures.append(str(e))
        return finish(None)
    table = {e["id"]: e for e in entries}
    if event in delivery_prefilter(entries) and not _sidecar_has(project, event):
        res.failures.append(f"the prefilter sidecar {project / SIDECAR_REL} is missing or has "
                            f"no {event} line, so every call starts Python (run `rmx "
                            "install-hooks --apply`)")
    errors: "list[tuple[dict, str]]" = []
    roots = hook_temp_roots()           # bug-639: once per fire, never once per unit
    if event == "PreToolUse":
        items = _decide_each(entries, env, event, lambda oc: oc != "post", deadline,
                             res.failures, errors, temp_roots=roots)
    elif event == "PostToolUse":
        items = _decide_each(entries, env, event, lambda oc: oc == "post", deadline,
                             res.failures, errors, temp_roots=roots)
        seen = {it.entry["id"] for it in items}
        pre_env = dict(env, hook_event_name="PreToolUse")
        items += [it for it in _decide_each(entries, pre_env, event, lambda oc: oc == "post",
                                            deadline, res.failures, errors, temp_roots=roots)
                  if it.entry["id"] not in seen]
    else:
        res.failures.append(f"`rules fire --event {event}` decides tool events only")
        return finish(None)

    # `_decide_each` calls `decide` one entry at a time, so `decide`'s own sort never ran
    # across entries: over the cap units were packed by id, not priority (bsd-i1b3 r1 B2; probe
    # p2: at priorities 70/80/90 the 90 became the pointer). Most decisive, then priority, then
    # id, as `decide` orders them.
    items.sort(key=lambda it: (PRECEDENCE[it.fired.outcome], -it.fired.priority, it.entry["id"]))
    rows: "list[dict]" = [_row(env, event, e, "error", cause=c) for e, c in errors]
    session = str(env.get("session_id") or "")
    marker = context_marker(root, session, env)
    marker_problem = _marker_problem(root, session, env, marker)
    if marker_problem:
        res.failures.append(marker_problem)
    outcome, chosen = None, []
    for oc in ("deny", "ask", "gate", "context", "post"):
        cand = [it for it in items if it.fired.outcome == oc]
        if not cand:
            continue
        if oc == "ask" and not ASK_VERIFIED:
            res.failures.append("an `ask` unit is in the table while ASK_VERIFIED is off "
                                f"({', '.join(it.entry['id'] for it in cand)}); not delivered")
            continue
        if oc in _ONCE_OUTCOMES:
            live = []
            for it in cand:
                if session and once_suppresses(root, session, env, it.entry, now, marker):
                    rows.append(_row(env, event, it.entry, "suppressed_once", cause="once"))
                    continue
                try:
                    if not session:
                        raise OSError("the envelope has no session_id, so no once entry")
                    write_once(root, session, env, it.entry, now)
                except OSError as e:
                    res.failures.append(f"unit {it.entry['id']}: its once entry was not "
                                        f"written ({type(e).__name__}: {e})"
                                        + ("; the gate is allowed" if oc == "gate" else ""))
                    rows.append(_row(env, event, it.entry, "error", cause="once-unwritable"))
                    if oc == "gate":
                        continue       # D5: a gate denies only after its entry is written
                live.append(it)
            cand = live
        if cand:
            outcome, chosen = oc, cand
            break

    check_text = None
    if event == "PostToolUse":
        check_text = _post_checks(root, entries, env, deadline, res.failures, errors, rows,
                                  window_s=window_s)
    if chosen:
        from refmatrix.hook_budget import budget
        cap = budget(CHANNEL_OF[event])
        if step is not None and step.notice and outcome == "context":
            cap = max(cap - _notice_bytes(step.notice), 0)   # L558: room for the notice
        out, whole, pointed, hidden = pack(chosen, event, outcome, table, cap)
        res.stdout = out
        res.units = [it.entry["id"] for it in whole + pointed]
        for it in whole:
            rows.append(_row(env, event, it.entry, _ROW_OUTCOME[outcome],
                             nbytes=len(it.entry["text"].encode("utf-8"))))
        for it in pointed + hidden:
            rows.append(_row(env, event, it.entry, "dropped_bytes",
                             nbytes=len(it.entry["text"].encode("utf-8")),
                             cause=f"cap {CHANNEL_OF[event]}"
                             + ("" if it in pointed else "; pointer not shown")))
    if check_text:
        res.stdout = _with_check_text(res.stdout, event, check_text)
    if store:
        for r in rows:
            try:
                wrote = append_ledger_row(root, r, now=now)
            except (LedgerWriteError, ValueError) as e:
                res.failures.append(f"ledger row not written: {e}")
                break
            if wrote.get("reap_error"):
                res.failures.append(f"ledger reap failed: {wrote['reap_error']}")
    return finish(outcome)


# ---- the SessionStart report (D8, D9) ----------------------------------------------------------

def _row_ts(r: dict) -> str:
    t = r.get("ts")
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        return ledger_ts(float(t))
    return str(t) if t else "?"


# The longest cause a failure row or a report line carries (bsd-i1b3 r1 M1); the wrapper cuts
# the row's `stderr` at the same length (`hooks._counted`).
CAUSE_MAX_CHARS = 200


def _row_cause(r: dict) -> str:
    s = " ".join(str(r.get("stderr") or "").split())[:CAUSE_MAX_CHARS]
    return s or f"exit {r.get('exit')}"


# The kinds `failure_report` says, each under its own name and in this order. A row of any other
# kind (a newer release's) is said as the dispatcher's, never dropped; a rendered producer of a
# kind not here fails `tests/test_hook_wiring.py::
# test_every_counted_producer_is_reported_at_session_start` (bsd-0900 B1).
FAILURE_KINDS = ("dispatcher", "capture", "agents", "handoff", "report", "hook", "skew")
# CF2 (0930-CF1, task-cf2 D4, D4b): `skew` is no producer's kind. A row of any kind whose stderr
# is one of click's usage-error lines is read as `skew` at report time (`failure_kind`, Q-d): the
# hook runtime rejected a call the generated config names (bug-492's 112 `No such command`
# rows). It is said only inside the capability line (`capabilities.session_reporter`), never as
# a failure of the hook's own kind, and it is in `_said_rows`' sum like every kind (bug-528).
# CF1 (0904-CF1, L458, spec D3): the `report` kind is the prompt hook commands' stderr lines
# (`hook_reports.record`, `hook_reports.REPORTED`), said as `rmx hook reports: N report(s) ...`.
# It is no `_counted` producer's kind: a REPORTED command records it from inside the command.
# task 1k (L393-L396): the `handoff` kind is the compaction producers' (`hooks._counted` with
# kind `handoff`): PreCompact's bridge start (hook `precompact-bridge`, D2) and the nudge (hook
# `handoff nudge`, D3/D4). A PreCompact row's cause is NOT repeated by the report: the
# post-compaction pointer, printed by the same SessionStart, names it (D2), and a warning said
# twice in one injection is paid twice (the user, 2026-11-26).
# Task 24.6 R8: the `hook` kind is the plumbing commands that used to mask their failure
# (`2>/dev/null || true`): scan-prompt, `curator status`, the PRIMER regeneration and the edit
# enqueue, each through `hooks._counted` (`hooks.HOOK_KIND`), said as `rmx hooks: N ...`.
PRECOMPACT_BRIDGE_HOOK = "precompact-bridge"


# CF2 (task-cf2 D4, D4b): the `Error: ` lines of click's UsageError family, as `_counted` stores
# a row's last stderr line and as a check's stderr tail holds them: `No such command`, `No such
# option`, `Invalid value for`, `Missing option` / `Missing argument` / `Missing parameter`,
# `Got unexpected extra argument(s)`, and BadOptionUsage's `Option '…' requires an argument` /
# `does not take a value`. click 8.3 says `No such option: --x`, 8.4 (the deploy venv's,
# green-cf2's probe 2026-12-08) `No such option '--x'.`: both. Our own exit 2 (`focus_cmds`' `SystemExit(2)`) prints none of them.
# The check ledger reads the same regex (`checks.run_checks`' `skew` cause).
USAGE_ERROR_RE = re.compile(
    r"(?m)^Error: (?:No such command '|No such option(?:: | ')|Invalid value for |"
    r"Missing (?:option|argument|parameter)\b|Got unexpected extra arguments? \(|"
    r"Option '[^']*' (?:requires an argument|does not take a value))")


def failure_kind(kind: "object", usage_error: bool) -> str:
    """THE rule for a row's kind (D4b, shared with 33.2): `skew` when its stderr is a usage
    error, else the written kind; an absent or unknown kind reads `dispatcher`, as before."""
    if usage_error:
        return "skew"
    return kind if isinstance(kind, str) and kind in FAILURE_KINDS else "dispatcher"


def _failure_kind(row: dict) -> str:
    return failure_kind(row.get("kind"),
                        bool(USAGE_ERROR_RE.search(str(row.get("stderr") or ""))))


# CF2's key in the report state (D4b): `{"runtime": "<version>", "misses": [sorted names]}`, what
# the capability line last said. No count and no position, so 33.2's rotation never resets it.
CAPABILITY_SAID_KEY = "capability_said"


def usage_error_line(rows: "list[dict]", version: str) -> str:
    """D4's line for new `skew` rows when the config names no miss: the calls the hook runtime
    rejected as usage errors, since the first, the last's hook and cause, newest."""
    n, last = len(rows), rows[-1]
    return (f"rmx hooks: {n} call{'' if n == 1 else 's'} rejected as usage errors by the hook "
            f"runtime (rmx {version}) since {_row_ts(rows[0])} (last: {last.get('hook') or '?'}: "
            f"{_row_cause(last)}), newest {_row_ts(last)}")


def _said_rows(state: dict) -> int:
    """How many rows of `hook_failures.jsonl`, from its start, a report already said (bsd-0900
    M2). Every report sets each count it keeps to that kind's rows in the whole file, so the
    counts one release knows sum to the rows it read; this release also keeps that sum as
    `rows`. 0.89.1 knows two counts, `capture` and `dispatcher` (everything else, the ledger's
    rows included), and carries keys it does not know as it found them. So: `rows` while it
    still equals the sum of EVERY kind this release knows (`FAILURE_KINDS`: this release wrote
    last); when it does not, a 0.89.1 report wrote after this one (a rollback) and its two
    counts cover the file; with no `rows` (0.89.1's state, or 0.90.0's three counts), the sum
    of the counts there.

    bug-528 (CF1, L458 Q206 = a): the sum used to leave out `handoff` (task 1k added the kind
    without it), so on a file with `handoff` rows `rows` never equalled the sum and each
    SessionStart said the rows past the two counts again (live: 258 rows, 70 `handoff`, 175
    said again). The sum is now over `FAILURE_KINDS`, so a kind added later is in it."""
    def n(key: str) -> int:
        v = state.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0
    two = n("dispatcher") + n("capture")
    known = sum(n(k) for k in FAILURE_KINDS)
    if "rows" in state:
        return n("rows") if n("rows") == known else two
    return known


def failure_report(root: Path, capability=None) -> "tuple[list[str], list[str]]":
    """(lines for stdout, problems) of the SessionStart report over `<store>/hook_failures.jsonl`
    (D8, D9): `rmx rules: dispatcher failed N time(s) since <ts> (last: <cause>)` for the
    dispatcher's rows and `rmx focus hook: N capture failure(s) since <ts> (last: <event>:
    <cause>)` for the capture entries' rows, each counted apart, each said once per count: N is
    the rows since the last report, and the counts said are kept in
    `FAILURES_REPORTED_REL`. Unreadable lines are counted and said too. `problems` are what the
    report could not do (the state not kept); the caller says them and exits 1.

    The subagent launch ledger's entries (`hooks._agent_ledger_cmd`, kind `agents`; Q141,
    L367, 2026-11-30) are a third count, `rmx handoff agent: N agent-ledger failure(s) since
    <ts> (last: <event>: <cause>)`: before it, every kind but `capture` was the dispatcher's.

    A prompt hook command's stderr lines (`hook_reports`, kind `report`; CF1, 0904-CF1, L458) are
    a fourth count, `rmx hook reports: N report(s) since <ts> (last: <command>: <line>),
    newest <ts>`: the generated scan-prompt command discards stderr, and at exit 0 Claude Code
    keeps a hook's stderr from the model, so this line is where those reports are read.

    Said once across that change (bsd-0900 M2): which rows were said is one position in the
    file (`_said_rows`), not a count per kind. 0.89.1 said the ledger's rows as "dispatcher
    failed N times"; read per kind, the next report reset the dispatcher count (said > rows)
    and said the same rows again as agent-ledger failures.

    Every line ends `, newest <ts>`, the newest row it counts (bug-473, 2026-12-01).

    CF2 (task-cf2 D4): `skew` rows (usage errors, `_failure_kind`) are said by `capability`,
    `(new skew rows, the state's capability_said) -> (lines, capability_said, problems)`
    (`capabilities.session_reporter`, which judges the config against the hook runtime), never
    as a failure of their written kind; without it they are one usage-error line. Rows said
    before CF2 under another kind stay said: the position (`_said_rows`) is not by kind."""
    from refmatrix import jsonl_ledger, retention
    root = Path(root)
    if not root.is_dir():
        return [], []
    # Task 33.2 D6 (bug-333): "new" is one count over the class's LIFETIME, all kinds together
    # (`said_total`), never a position in the live file: rotation cuts the live file at every
    # close, and the old position (reset to 0 when the file was shorter) said the whole new
    # live file again after each one. The legacy `rows` and per-kind keys stay written over the
    # live file alone, which is all a release before 33.2 reads (a rollback re-says at most
    # once).
    live_rows, live_bad = jsonl_ledger.read(root / HOOK_FAILURES_REL)
    units = retention.class_units(root, HOOK_FAILURES_REL)
    unit_counts = [u.count() for u in units]
    total = sum(n for n, _b in unit_counts)
    total_bad = sum(b for _n, b in unit_counts)
    sp = root / FAILURES_REPORTED_REL
    try:
        state = json.loads(sp.read_text(encoding="utf-8"))
        if not isinstance(state, dict):
            state = {}
    except FileNotFoundError:
        state = {}
    except (OSError, ValueError):
        state = {}
    st_total = state.get("said_total")
    said = (st_total if isinstance(st_total, int) and not isinstance(st_total, bool)
            and st_total >= 0 else _said_rows(state))     # D6 point 5: the first 33.2 report
    lines: "list[str]" = []
    problems: "list[str]" = []
    if total < said:
        # D6 point 4, the clamp (shared with CF2's D4b): a state copied from another store, a
        # hand edit, or a rollback that kept `said_total` from a newer class
        lines.append(f"rmx rules: failure report state said {said} rows, the class holds "
                     f"{total}; reset, nothing said")
        said = total
    # The newest (total - said) rows in class order: read raw while their file is on disk;
    # a removed segment's rows exist only as its rollup counts (D6 point 2).
    need = total - said
    picked: "list[tuple[str, object]]" = []
    for u, (n, _b) in zip(reversed(units), reversed(unit_counts)):
        if need <= 0:
            break
        take = min(need, n)
        if u.path is None:
            left, part = take, {}
            for ck in sorted(u.counts, key=lambda c: (str(c[0]), c[1])):
                got = min(left, u.counts[ck])
                if got:
                    part[ck] = got
                    left -= got
            picked.append(("removed", (u, part)))
        else:
            picked.append(("raw", u.newest(take)))
        need -= take
    picked.reverse()
    new_rows: "list[dict]" = []
    removed: "dict[str, list]" = {}            # kind -> [rows, oldest first day]
    for what, val in picked:
        if what == "raw":
            new_rows += val  # type: ignore[operator]
        else:
            u, part = val  # type: ignore[misc]
            for (k, ue), c in part.items():
                kind = failure_kind(k, ue)
                cur = removed.setdefault(kind, [0, None])
                cur[0] += c
                if u.first_day and (cur[1] is None or u.first_day < cur[1]):
                    cur[1] = u.first_day
    new_state = dict(state, rows=len(live_rows))
    live_kinds = [_failure_kind(r) for r in live_rows]
    kinds = [_failure_kind(r) for r in new_rows]
    for kind in FAILURE_KINDS:
        new_state[kind] = sum(1 for k in live_kinds if k == kind)
        new = [r for r, k in zip(new_rows, kinds) if k == kind]
        gone, gone_day = removed.get(kind, [0, None])
        if kind == "skew":
            if capability is not None:
                cl, key, cp = capability(new, state.get(CAPABILITY_SAID_KEY))
                lines += cl
                problems += cp
                new_state[CAPABILITY_SAID_KEY] = key
            elif new:
                from refmatrix import __version__
                lines.append(usage_error_line(new, __version__))
            if gone:
                lines.append(f"rmx hooks: {gone} call{'' if gone == 1 else 's'} rejected as "
                             f"usage errors since {gone_day or '?'}, in a segment removed "
                             f"before this report")
            continue
        if not new and not gone:
            continue
        n = len(new) + gone
        last = new[-1] if new else {}
        # bug-473 (2026-12-01): `since` names the first row; without the newest row's time a
        # line of rows from before a fix reads as a live failure. Every line ends with it.
        newest = f", newest {_row_ts(new[-1])}" if new else ""
        since = (gone_day or "?") if gone else _row_ts(new[0])
        if gone:
            since += f", {gone} of them in a segment removed before this report"
        cause = _row_cause(last) if new else "the rows' causes left with the segment"
        if kind == "dispatcher":
            lines.append(f"rmx rules: dispatcher failed {n} time{'' if n == 1 else 's'} since "
                         f"{since} (last: {cause}){newest}")
        elif kind == "agents":
            lines.append(f"rmx handoff agent: {n} agent-ledger failure{'' if n == 1 else 's'} "
                         f"since {since} (last: {last.get('event') or '?'}: "
                         f"{cause}){newest}")
        elif kind == "handoff":
            hcause = ("the memory ingest job was not started; the post-compaction pointer "
                      "names why" if last.get("hook") == PRECOMPACT_BRIDGE_HOOK else cause)
            lines.append(f"rmx handoff: {n} compaction hook failure{'' if n == 1 else 's'} "
                         f"since {since} (last: {last.get('event') or '?'}: "
                         f"{hcause}){newest}")
        elif kind == "hook":
            lines.append(f"rmx hooks: {n} hook command failure{'' if n == 1 else 's'} since "
                         f"{since} (last: {last.get('event') or '?'}: "
                         f"{last.get('hook') or '?'}: {cause}){newest}")
        elif kind == "report":
            lines.append(f"rmx hook reports: {n} report{'' if n == 1 else 's'} since "
                         f"{since} (last: {last.get('hook') or '?'}: "
                         f"{cause}){newest}")
        else:
            lines.append(f"rmx focus hook: {n} capture failure{'' if n == 1 else 's'} since "
                         f"{since} (last: {last.get('event') or '?'}: "
                         f"{cause}){newest}")
    # D6 point 3: `lifetime` ({kind: rows} over the whole class under today's rule) is for
    # display only, never subtracted
    lifetime: "dict[str, int]" = {}
    for u in units:
        if u.path is None or u.start:
            for (k, ue), c in u.counts.items():
                kk = failure_kind(k, ue)
                lifetime[kk] = lifetime.get(kk, 0) + c
        for r in u.tail()[0]:
            kk = _failure_kind(r)
            lifetime[kk] = lifetime.get(kk, 0) + 1
    new_state["said_total"] = total
    new_state["lifetime"] = lifetime
    st_bad = state.get("unreadable_total")
    said_bad = (st_bad if isinstance(st_bad, int) else
                state.get("unreadable") if isinstance(state.get("unreadable"), int) else 0)
    new_state["unreadable"] = live_bad
    new_state["unreadable_total"] = total_bad
    if total_bad > said_bad:
        lines.append(f"rmx rules: {total_bad - said_bad} unreadable line(s) in "
                     f"{root / HOOK_FAILURES_REL}")
    if new_state != state:
        tmp = sp.with_name(f"{sp.name}.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps(new_state, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp, sp)
        except OSError as e:
            problems.append(f"the report state {sp} was not written ({type(e).__name__}: {e}); "
                            "the same lines print again next session")
    return lines, problems


# ---- the SessionStart practice line (task-H1.c3 D14) -------------------------------------------

def practice_lines(root: "Path | str", raw: str) -> "list[str]":
    """D14's SessionStart line (`practices.practice_lines`): what `rmx rules fire --event
    SessionStart` prints after the failure report (`cli/admin_cmds.py` `rules_fire`, wired
    after 29.5 moved cli.py into its package: amendment 2 of build-h1c3, ruling (d))."""
    from refmatrix import practices
    return practices.practice_lines(root, raw)
