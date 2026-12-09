"""Task 24.4 RED (L377, L379): the TypeScript gates -- `claude plugin validate mod` (AC-5),
`claude plugin test mod` (the TS half of AC-3 and of AC-2's client / prefilter / hookargs), and
the mutation run over copies of `mod/src/transport.ts` (AC-3: the copied probe cells prove nothing
about the twin, so each of three mutations must fail the TS half, for the case it breaks).

d9: a missing `claude` binary is a FAILURE naming the gap, never a skip. These tests need the
binary where the dev tree's gate legs run (not an `rmxtest*` lane slot, which has none): on a
slot without `claude` they fail with that message, by design.

Pinned (the spec names none): `Transport*` classes take `(message: string)`; the loader-form rule
(every `on(` call in the mod's own source names its event as a literal) is checked here too.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MOD = REPO / "mod"
TS_TEST_FILES = ("transport.test.ts", "client.test.ts", "prefilter.test.ts", "hookargs.test.ts",
                 # task 24.5 R13 (red-245): the mod core's files. `agents` and `sidecar` hold the
                 # tests that import a 24.5 module beyond index.ts (the kit refuses a dynamic
                 # import, so a missing module fails its whole file: red-245 notes, issue 1)
                 "handshake.test.ts", "routing.test.ts", "health.test.ts", "outbox.test.ts",
                 "config.test.ts", "clear.test.ts", "result_shape.test.ts", "agents.test.ts",
                 "sidecar.test.ts",
                 # task 24.6 R13 (red-246): context and observation
                 "context.test.ts", "observe.test.ts", "stop.test.ts", "rules.test.ts",
                 "standdown.test.ts")


def claude() -> str:
    exe = shutil.which("claude")
    if exe is None:
        pytest.fail("the `claude` binary is not on PATH: `claude plugin validate` and `claude plugin "
                    "test` are build gates (24.4 R7, d9) and a missing binary is a failure, not a "
                    "skip. Where it is installed and why is recorded in "
                    "workflow/development_resources.md (24.4 adds the entry).", pytrace=False)
    return exe


def run_claude(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run([claude(), *args], capture_output=True, text=True, timeout=timeout)


def tail(r: subprocess.CompletedProcess) -> str:
    return f"exit {r.returncode}\n{(r.stdout + r.stderr)[-2500:]}"


def copy_mod(tmp_path: Path) -> Path:
    dest = tmp_path / "mod"
    shutil.copytree(MOD, dest, ignore=shutil.ignore_patterns("node_modules", ".git"))
    return dest


# ---- AC-5, R7 ---------------------------------------------------------------------------------

@pytest.mark.repo_guard("code")
def test_the_plugin_is_named_rmx_and_has_a_hooks_module():
    """d10, AC-5: `mod/.claude-plugin/plugin.json` names the plugin `rmx` (the tools' server
    segment, `mcp__rmx__<verb>`, L364) and `mod/hooks/hooks.json` names a module that exists."""
    manifest = json.loads((MOD / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "rmx"
    hooks = json.loads((MOD / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    assert hooks["modules"], "hooks.json names no module"
    for rel in hooks["modules"]:
        assert (MOD / "hooks" / rel).exists(), f"hooks.json names {rel}, which is not there"


def test_claude_plugin_validate_exits_0_on_the_generated_surface():
    """AC-5, R7: `claude plugin validate mod` exits 0 (24.4's minimal `register` imports the
    generated modules and registers nothing)."""
    r = run_claude("plugin", "validate", str(MOD))
    assert r.returncode == 0, f"claude plugin validate mod: {tail(r)}"


def test_claude_plugin_test_passes_every_ts_test_file():
    """R7, AC-2, AC-3 (TS half): `claude plugin test mod` exits 0, runs each of this task's four
    test files and reports no failure."""
    r = run_claude("plugin", "test", str(MOD))
    assert r.returncode == 0, f"claude plugin test mod: {tail(r)}"
    out = r.stdout + r.stderr
    for name in TS_TEST_FILES:
        assert name in out, f"claude plugin test ran no {name}: {out[-1500:]}"
    assert re.search(r"(?m)^\s*0 fail\b", out), f"no `0 fail` tally: {out[-800:]}"


# ---- AC-3: the mutation run over copies of transport.ts ---------------------------------------

DECL = re.compile(r"export\s+(?:async\s+)?(function|const)\s+classifyTransportError\b")
WRAP_HEAD = """
import * as __E from './generated/errors.ts'
export function classifyTransportError(err: any, ctx: any): any {
  const r: any = __classifyOrig(err, ctx)
"""
MUTATIONS = {
    # swap the absent / undialable branches: absent would license the D4 spawn
    "swap_absent_undialable": (
        "  if (r instanceof (__E as any).TransportAbsent) return new (__E as any).TransportUndialable(r.message)\n"
        "  if (r instanceof (__E as any).TransportUndialable) return new (__E as any).TransportAbsent(r.message)\n",
        "classify missing"),
    # classify the engine's 30 s abort as absent
    "abort_as_absent": (
        "  if (/aborted: no complete answer/.test(String(err?.message))) "
        "return new (__E as any).TransportAbsent(r.message)\n",
        "classify engine_abort_read"),
    # drop the write wording
    "drop_write_wording": (
        "  if (ctx.write) return new r.constructor(String(r.message)"
        ".replace(/not confirmed/gi, 'unknown').replace(/may still complete/gi, 'may be done'))\n",
        "classify engine_abort_write"),
}


def mutate_transport(mod: Path, mutation: str) -> None:
    path = mod / "src" / "transport.ts"
    text = path.read_text(encoding="utf-8")
    m = DECL.search(text)
    assert m, "mod/src/transport.ts has no `export function|const classifyTransportError`"
    text = text[:m.start()] + f"{m.group(1)} __classifyOrig" + text[m.end():]
    body, _case = MUTATIONS[mutation]
    path.write_text(text + WRAP_HEAD + body + "  return r\n}\n", encoding="utf-8")


def test_the_unmutated_copy_passes_the_transport_tests(tmp_path):
    """The mutation run's control: the copy before any mutation passes."""
    mod = copy_mod(tmp_path)
    r = run_claude("plugin", "test", str(mod))
    assert r.returncode == 0, f"the unmutated copy: {tail(r)}"


@pytest.mark.parametrize("mutation", sorted(MUTATIONS))
def test_a_mutated_transport_twin_fails_the_ts_half_for_the_case_it_breaks(tmp_path, mutation):
    """AC-3: the table's TS cells are COPIED from the probe, so equality proves nothing about the
    twin; each mutation of a copy of `transport.ts` must fail the TS half, naming the case."""
    mod = copy_mod(tmp_path)
    mutate_transport(mod, mutation)
    r = run_claude("plugin", "test", str(mod))
    assert r.returncode != 0, f"{mutation}: the mutated twin passed `claude plugin test`"
    out = r.stdout + r.stderr
    case = MUTATIONS[mutation][1]
    assert f"(fail) {case}" in out, f"{mutation}: the run did not fail `{case}`:\n{out[-1800:]}"


# ---- the loader's form rule (re-probe row 2), a guard on a stated rule ------------------------

NONLITERAL_ON = re.compile(r"(?<![\w.$])on\(\s*(?![\"'])")


def nonliteral_on_calls(text: str) -> "list[str]":
    return [text[m.start():m.start() + 40] for m in NONLITERAL_ON.finditer(text)]


def test_the_loader_form_rule_guard_can_fire():
    """The guard's planted must-fail case: a variable event, and a template, are flagged; a
    literal is not."""
    assert nonliteral_on_calls("on(evt, h)") and nonliteral_on_calls("on(`a${b}`, h)")
    assert nonliteral_on_calls('on("session.start", h)') == []


def test_every_on_call_in_the_mods_source_names_a_literal_event():
    """24.4 R1, re-probe row 2: the loader refuses any form but `on("<event>", hook)` with a
    literal event (and `$.noun.event(...)` at the call site); `claude plugin validate` exits 1 on
    the refused form. Generated and hand-written modules alike."""
    files = [p for root in (MOD / "src", MOD / "hooks") for p in root.rglob("*.ts")]
    assert files, "mod/ has no TypeScript source"
    bad = {str(p.relative_to(MOD)): nonliteral_on_calls(p.read_text(encoding="utf-8"))
           for p in files}
    assert {k: v for k, v in bad.items() if v} == {}


# ---- R2: the generated-file check runs with install-hooks --check -----------------------------

def check_generated_runs_both(text: str) -> bool:
    return "refmatrix.modgen" in text and "--check" in text and "install-hooks" in text


def test_check_generated_script_runs_modgen_check_and_install_hooks_check():
    """R2: `scripts/check-generated.sh` runs `modgen --check` with `rmx install-hooks --check`
    (a guard on a stated rule; the planted case is a script that runs only one)."""
    assert not check_generated_runs_both("python -m refmatrix.modgen --check\n")
    assert not check_generated_runs_both("rmx install-hooks --check\n")
    script = REPO / "scripts" / "check-generated.sh"
    assert script.exists(), "scripts/check-generated.sh is not there (R2)"
    text = script.read_text(encoding="utf-8")
    assert check_generated_runs_both(text), text[:600]


# ---- task 24.5 R5, R14: the manifest's state contract and the mod-only knobs -------------------

@pytest.mark.repo_guard("code")
def test_the_manifest_declares_types_and_user_config():
    """task 24.5 R5, R14 (d6, d14): `plugin.json` names its type contract (`types`, a `.d.ts`
    under the plugin that declares `PluginState`'s `rmx` entry with `focus` and `health`: the
    validator refuses a `$.state` key the contract does not declare) and `userConfig` holds the
    three mod-only knobs with R14's defaults; nothing in it repeats a generated hook argument."""
    manifest = json.loads((MOD / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    types = manifest["types"]
    assert isinstance(types, str) and types.startswith("./") and types.endswith(".d.ts"), types
    contract = (MOD / types).read_text(encoding="utf-8")
    assert re.search(r"interface\s+PluginState\b", contract), contract[:600]
    assert re.search(r"\brmx\s*:", contract), "PluginState names no `rmx` entry"
    for key in ("focus", "health"):
        assert re.search(rf"\b{key}\s*:", contract), f"the contract declares no rmx.{key}"
    cfg = manifest["userConfig"]
    # task-6d D10: the wake's two knobs (`bus_wake` on/off, `wake_channels` patterns)
    assert set(cfg) == {"health_interval_s", "status_line", "outbox_max_entries", "bus_wake",
                        "wake_channels"}, sorted(cfg)
    assert cfg["health_interval_s"]["type"] == "number"
    assert cfg["health_interval_s"]["default"] == 15
    assert cfg["status_line"]["type"] == "string"
    assert cfg["status_line"]["options"] == ["full", "compact", "off"]
    assert cfg["status_line"]["default"] == "full"
    assert cfg["outbox_max_entries"]["type"] == "number"
    assert cfg["outbox_max_entries"]["default"] == 2000
    assert cfg["bus_wake"]["type"] == "string" and cfg["bus_wake"]["options"] == ["on", "off"]
    assert cfg["bus_wake"]["default"] == "on"
    assert cfg["wake_channels"]["type"] == "string"
    assert cfg["wake_channels"]["default"] == "proj:{store}:*"


# ---- task 24.5 R5, R7: the mod's own version is the release's ----------------------------------

def mod_version_problems(pyproject: str, manifest: dict, version_ts: str) -> list[str]:
    """The three places a release version lives for the mod: `pyproject.toml` (the release),
    `plugin.json` and `mod/src/version.ts` (`MOD_VERSION`, what the status line compares the store's
    `identity.json` version with). One that differs from the release is named."""
    m = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject)
    release = m.group(1) if m else None
    t = re.search(r"MOD_VERSION\s*=\s*'([^']+)'", version_ts)
    found = {"plugin.json": manifest.get("version"), "mod/src/version.ts": t.group(1) if t else None}
    return [f"{name} is {v!r}, the release is {release!r}" for name, v in found.items()
            if release is None or v != release]


@pytest.mark.repo_guard("code")
def test_the_mod_version_is_the_release_version():
    """24.5 R7: `MOD_VERSION` and `plugin.json`'s `version` equal `pyproject.toml`'s, so a release
    bump that misses one is a failure here and not a `vX≠vY` on every status line. The guard plants
    its must-fail case: a copy with one of the three changed is reported by name."""
    pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    manifest = json.loads((MOD / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    version_ts = (MOD / "src" / "version.ts").read_text(encoding="utf-8")
    release = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject).group(1)
    assert mod_version_problems(pyproject, manifest, version_ts) == []
    assert mod_version_problems(pyproject, {**manifest, "version": "0.0.0"}, version_ts) == [
        f"plugin.json is '0.0.0', the release is {release!r}"]
    bumped = version_ts.replace("MOD_VERSION = '", "MOD_VERSION = '9.")
    assert [p.split(" is ")[0] for p in mod_version_problems(pyproject, manifest, bumped)] == [
        "mod/src/version.ts"]


# ---- task 24.6 R6, AC-5: the mod never returns `allow` of its own -------------------------------

_ALLOW_LITERAL = re.compile(r"""decision\s*:\s*['"]allow['"]""")
_TS_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def returned_allows(src_dir: Path) -> "list[str]":
    """The hand-written modules of `src_dir` (the generated ones carry verb text, not decisions)
    that build a `decision: 'allow'` of their own, comments left out. ADR 0007 `#dispatcher-allow`:
    a pass returns `next`'s verdict, so exactly one transport ever says `allow`."""
    out = []
    for p in sorted(Path(src_dir).glob("*.ts")):
        if _ALLOW_LITERAL.search(_TS_COMMENT.sub("", p.read_text(encoding="utf-8"))):
            out.append(p.name)
    return out


@pytest.mark.repo_guard("code")
def test_no_mod_source_builds_an_allow_decision_and_a_planted_one_is_flagged(tmp_path):
    """24.6 AC-5 ("no code path returns `allow`"), a guard on a stated rule (ADR 0007
    `#dispatcher-allow`). Green at HEAD by design (the mod has no `tool.check` hook). Its must-fail
    case: a copy of `mod/src` with one `return { decision: 'allow' }` is flagged by file name, and an
    `allow` in a comment is not."""
    assert returned_allows(MOD / "src") == [], returned_allows(MOD / "src")
    plant = tmp_path / "src"
    shutil.copytree(MOD / "src", plant, ignore=shutil.ignore_patterns("generated"))
    (plant / "planted.ts").write_text("export const v = () => ({ decision: 'allow', rule: 'x' })\n",
                                      encoding="utf-8")
    (plant / "commented.ts").write_text("// returns { decision: 'allow' } only from next\n",
                                        encoding="utf-8")
    assert returned_allows(plant) == ["planted.ts"], returned_allows(plant)


# ---- task 24.7 R1, d1, L500 q3, q4 (red-247): the marketplace and the release tag ---------------
# Read on Claude Code 2.1.337 (red-247's notes): `claude plugin validate --json <repo root>`
# validates `.claude-plugin/marketplace.json` there (`target`; the repo's `.claude/` is not read),
# and its report lists the entry's plugin under `contents`; the report names neither the
# marketplace nor the entry, and an entry whose source is missing still exits 0 with no content.
# So "names rmx" is read as: the manifest's entry `rmx` and a report that read `mod/`.

MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"


def release_version() -> str:
    return re.search(r'(?m)^version\s*=\s*"([^"]+)"',
                     (REPO / "pyproject.toml").read_text(encoding="utf-8")).group(1)


def marketplace_problems(report: dict, root: Path) -> "list[str]":
    """What R1 asks of a `claude plugin validate --json` report on the marketplace at `root`: it
    validated that manifest, with no error, and read the `rmx` entry's plugin from `root/mod`."""
    out = []
    want = str((root / ".claude-plugin" / "marketplace.json").resolve())
    if str(Path(report.get("target", "")).resolve()) != want:
        out.append(f"the report's target is {report.get('target')!r}, not {want}")
    man = report.get("manifest") or {}
    if man.get("type") != "marketplace" or man.get("errors"):
        out.append(f"the manifest is not a clean marketplace: {json.dumps(man)[:400]}")
    mod = (root / "mod").resolve()
    read = [c.get("file", "") for c in report.get("contents") or []]
    if not any(Path(f).resolve().is_relative_to(mod) for f in read):
        out.append(f"the report read no file of the rmx entry's source {mod}: {read}")
    return out


def validate_json(root: Path) -> "tuple[subprocess.CompletedProcess, dict]":
    r = run_claude("plugin", "validate", "--json", str(root))
    try:
        return r, json.loads(r.stdout)
    except json.JSONDecodeError:
        raise AssertionError(f"claude plugin validate --json printed no JSON: {tail(r)}")


@pytest.mark.repo_guard("code")
def test_the_marketplace_validates_and_names_rmx(tmp_path):
    """R1, AC-1: `claude plugin validate --json <repo root>` exits 0 on the root's marketplace and
    its report read the `rmx` entry's plugin from `mod/`. The planted case: a copy whose entry
    names `./nope` is reported by the same check (2.1.337 exits 0 on it: red-247's notes)."""
    assert MARKETPLACE.is_file(), "no .claude-plugin/marketplace.json at the repo root"
    r, report = validate_json(REPO)
    assert r.returncode == 0, f"claude plugin validate {REPO}: {tail(r)}"
    assert marketplace_problems(report, REPO) == [], marketplace_problems(report, REPO)
    bad = tmp_path / "bad"
    (bad / ".claude-plugin").mkdir(parents=True)
    market = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
    for e in market["plugins"]:
        e["source"] = "./nope"
    (bad / ".claude-plugin" / "marketplace.json").write_text(json.dumps(market), encoding="utf-8")
    _r, bad_report = validate_json(bad)
    assert any("read no file" in p for p in marketplace_problems(bad_report, bad)), (
        f"a marketplace entry naming ./nope passed the check: {json.dumps(bad_report)[:800]}")


@pytest.mark.repo_guard("code", "process")
def test_the_marketplace_entry_is_rmx_from_mod_at_the_release_version():
    """d1, L500 q3: marketplace `tangentland`, one entry `rmx` whose source `./mod` holds a
    `plugin.json` named `rmx`, and whose `version` is the release (`pyproject.toml`'s; modgen
    renders it, tests/test_modgen.py holds it). The spec's row said "no version": q3 reversed it."""
    market = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
    assert market.get("name") == "tangentland", market.get("name")
    plugins = market.get("plugins")
    assert isinstance(plugins, list) and len(plugins) == 1, plugins
    entry = plugins[0]
    assert entry.get("name") == "rmx" and entry.get("source") == "./mod", entry
    manifest = json.loads((REPO / entry["source"] / ".claude-plugin" / "plugin.json")
                          .read_text(encoding="utf-8"))
    assert manifest.get("name") == "rmx", manifest.get("name")
    assert entry.get("version") == release_version(), (
        f"the entry's version is {entry.get('version')!r}, the release is {release_version()!r}")


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.email=red-247@example.invalid",
                    "-c", "user.name=red-247", *args], check=True, capture_output=True, timeout=60)


def tag_copy(tmp_path: Path, version: "str | None" = None) -> Path:
    """A committed git repo holding copies of `mod/` and the root's `.claude-plugin/`, the rmx
    entry's version set to `version` when given."""
    root = tmp_path / "tagrepo"
    copy_mod(root)
    if (REPO / ".claude-plugin").is_dir():
        shutil.copytree(REPO / ".claude-plugin", root / ".claude-plugin")
    if version is not None:
        p = root / ".claude-plugin" / "marketplace.json"
        market = json.loads(p.read_text(encoding="utf-8"))
        for e in market["plugins"]:
            if e.get("name") == "rmx":
                e["version"] = version
        p.write_text(json.dumps(market, indent=2) + "\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "tag probe")
    return root


@pytest.mark.repo_guard("code")
def test_claude_plugin_tag_names_rmx_v_the_release_and_reads_the_marketplace_entry(tmp_path):
    """L500 q4, R5: a release is tagged `rmx--v<version>` by `claude plugin tag`, which checks that
    `plugin.json` and the enclosing marketplace entry agree. `--dry-run` on a committed copy names
    the tag and the marketplace entry at the release; the planted case, an entry at another
    version, exits 1 naming the mismatch."""
    release = release_version()
    root = tag_copy(tmp_path)
    r = subprocess.run([claude(), "plugin", "tag", "--dry-run", "mod"], cwd=str(root),
                       capture_output=True, text=True, timeout=300)
    out = r.stdout + r.stderr
    assert r.returncode == 0, f"claude plugin tag --dry-run mod: {tail(r)}"
    assert re.search(rf"(?m)^Tag:\s+rmx--v{re.escape(release)}$", out), out[-1500:]
    assert re.search(rf"(?m)^Marketplace entry: .*\.claude-plugin/marketplace\.json "
                     rf"\(version: {re.escape(release)}\)$", out), (
        f"claude plugin tag read no marketplace entry at {release}: {out[-1500:]}")
    bad = tag_copy(tmp_path / "bad", version="0.0.0")
    b = subprocess.run([claude(), "plugin", "tag", "--dry-run", "mod"], cwd=str(bad),
                       capture_output=True, text=True, timeout=300)
    assert b.returncode == 1 and "Version mismatch" in b.stdout + b.stderr, (
        f"an entry at 0.0.0 was not refused: {tail(b)}")


# ---- task 24.7 d8 (green-247): no request leaves without the copy's id ---------------------------
# A guard on a stated rule (mod/src/copy.ts): every verb call in the mod goes through copy.ts's
# `callVerb`, which adds the copy's plugin id (`X-Rmx-Mod-Provenance`, q5). A module that imports
# the generated client's `callVerb` directly sends `unknown` from every copy, and `rmx mod status`
# would read the session's provenance wrong. A type-only import is not a call path.
_CLIENT_IMPORT = re.compile(
    r"""(?m)^import\s+(?!type\b)(?:(?!^import\b)[^;])*?from\s+['"][^'"\n]*generated/client"""
    r"""(?:\.ts)?['"]""")


def direct_client_importers(src_dir: Path) -> "list[str]":
    """mod source files, other than the generated tree and copy.ts, holding a value import of
    the generated route client."""
    out = []
    for p in sorted(src_dir.rglob("*.ts")):
        rel = p.relative_to(src_dir).as_posix()
        if rel.startswith("generated/") or rel == "copy.ts":
            continue
        if _CLIENT_IMPORT.search(p.read_text(encoding="utf-8")):
            out.append(rel)
    return out


@pytest.mark.repo_guard("code")
def test_every_mod_request_goes_through_the_copy_wrapper(tmp_path):
    """task 24.7 d8, q5: no mod source file but copy.ts imports the generated `callVerb`, so
    every request carries the copy's id. The planted case: a module importing it directly is
    named; a type-only import is not."""
    plant = tmp_path / "src"
    plant.mkdir()
    (plant / "planted.ts").write_text(
        "import { callVerb } from './generated/client.ts'\n", encoding="utf-8")
    (plant / "typed.ts").write_text(
        "import { x } from './copy.ts'\nimport type { Target } from './generated/client.ts'\n",
        encoding="utf-8")
    (plant / "multi.ts").write_text(
        "import {\n  callVerb,\n} from '../src/generated/client.ts'\n", encoding="utf-8")
    assert direct_client_importers(plant) == ["multi.ts", "planted.ts"], (
        direct_client_importers(plant))
    assert direct_client_importers(MOD / "src") == []
