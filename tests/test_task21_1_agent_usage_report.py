"""Task 21.1 RED: R5's ONE row classifier and R7's `rmx telemetry --agent-usage` report.

AC-6 (the frozen fixture + a synthetic companion proving its mechanisms) and AC-7 (the
classifier: five query.log rows, the unit cases, the event leg, the import/no-check test).

Every test runs inside task 23.0's sandbox (the per-test `REFMATRIX_ROOT` is a store under
`/private/tmp/rmx-*`, i.e. R5's sandbox test base) and ends by asserting the live logs did not
move (the AC preamble; `os.stat` only, see tests/task21_1_support.py).
"""
from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path

import pytest
from click.testing import CliRunner

from refmatrix import telemetry
from refmatrix.cli import main
from tests import task21_1_support as h

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "agent_usage"
PYTEST_A = "/private/var/folders/x/pytest-of-u/pytest-7/test_a0"
PYTEST_B = "/private/var/folders/x/pytest-of-u/pytest-7/test_b0"
LIVE_ROOT = "/Users/x/proj/.refmatrix"


@pytest.fixture(autouse=True)
def _guard(monkeypatch):
    for k in h.CLAUDE_ENV:
        monkeypatch.delenv(k, raising=False)
    snap = h.live_snapshot()
    yield
    h.assert_live_logs_unchanged(snap)


@pytest.fixture
def R() -> Path:
    """The reader's store root: the per-test sandbox store (`/private/tmp/rmx-*/r/N/...`)."""
    r = Path(os.environ["REFMATRIX_ROOT"])
    assert "/tmp/rmx-" in str(r), r
    return r


def _need(name: str) -> None:
    assert hasattr(telemetry, name), f"R5: telemetry.{name} is not built"


def _prov(row, **kw):
    _need("row_provenance")
    return telemetry.row_provenance(row, **kw)


def _report(*args) -> "tuple[int, str]":
    r = CliRunner().invoke(main, ["telemetry", "--agent-usage", *args])
    return r.exit_code, r.output


def _write_jsonl(path: Path, rows, extra_lines=()) -> None:
    with path.open("w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
        for ln in extra_lines:
            f.write(ln + "\n")


def _grep_row(**kw) -> dict:
    row = {"ts": "2026-10-15T10:00:00", "kind": "grep", "body": "foo", "source": "grep-replica",
           "invocation": "unknown", "cardinality": 1, "latency_ms": 3, "outcome": "ok",
           "error": None, "answered_by": "floor"}
    row.update(kw)
    return row


def _five_rows(R: Path) -> list[dict]:
    """AC-7's (a)-(e). (b)'s cwd/root are inside R's project."""
    a = _grep_row(body="a-row", cwd=PYTEST_A, root=PYTEST_A + "/.refmatrix")
    b = _grep_row(body="b-row", cwd=str(R.parent), root=str(R))
    c = _grep_row(body="foo")
    d = _grep_row(body="alpha|beta")
    e = _grep_row(body="alpha")
    return [a, b, c, d, e]


def _line_with(out: str, *needles: str) -> list[str]:
    return [ln for ln in out.splitlines() if all(n in ln for n in needles)]


# ---- AC-7: the report over five rows ----------------------------------------------------------

def test_ac7_report_counts_b_c_e_and_prints_the_three_exclusion_counts(R):
    """AC-7: on a sandbox store R, five query.log rows -> the report counts 3 (b, c, e) and
    prints `excluded_test_rows=1 legacy_fixture_rows=1 legacy_unattributed=2`. The count is
    matched tolerantly (the spec fixes no per-source line format): a `grep-replica` line holding
    the number 3 as a word."""
    _need("row_provenance")
    _write_jsonl(R / "query.log", _five_rows(R))
    code, out = _report()
    assert "excluded_test_rows=1 legacy_fixture_rows=1 legacy_unattributed=2" in out, out
    hits = [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b3\b", ln)]
    assert hits, f"no grep-replica line counting 3 (b, c, e):\n{out}"
    assert not [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b5\b", ln)], out
    assert code == 0, out


# ---- AC-7: row_provenance unit cases ----------------------------------------------------------

def test_ac7_the_five_rows_classify_as_the_spec_lists(R):
    """AC-7 (a)-(e) through row_provenance with reader_root=R."""
    a, b, c, d, e = _five_rows(R)
    got = [_prov(r, reader_root=R) for r in (a, b, c, d, e)]
    assert got == ["test_artifact", "attributed", "legacy_unattributed", "legacy_fixture",
                   "legacy_unattributed"], got


@pytest.mark.parametrize("body", ["alpha", "alpha|GAMMA", "alpha.beta", "alpha|beta "])
def test_ac7_d9g_shape_is_exact_string_equality(R, body):
    """AC-7 / R5 class 2: only `body == "alpha|beta"` exactly is a legacy fixture row."""
    assert _prov(_grep_row(body=body), reader_root=R) == "legacy_unattributed"


def test_ac7_d9g_shape_needs_kind_grep(R):
    """R5 class 2: `kind == "grep"` is part of the shape."""
    assert _prov(_grep_row(body="alpha|beta", kind="context"), reader_root=R) \
        == "legacy_unattributed"


def test_ac7_another_sandbox_is_a_test_artifact_for_R_and_for_a_live_reader(R):
    """AC-7: a row whose root is ANOTHER /tmp/rmx-* sandbox is test_artifact for a reader at R
    and for a reader at a non-temp root."""
    other = "/private/tmp/rmx-zzother9/r/1/.refmatrix"
    row = _grep_row(cwd=str(Path(other).parent), root=other)
    assert _prov(row, reader_root=R) == "test_artifact"
    assert _prov(row, reader_root=Path(LIVE_ROOT)) == "test_artifact"
    assert _prov(row) == "test_artifact"          # reader_root=None: a live reader


def test_ac7_own_sandbox_row_is_attributed_for_R(R):
    """AC-7 (mutation: reader_root ignored -> a sandbox reader drops its own rows)."""
    row = _grep_row(cwd=str(R.parent), root=str(R))
    assert _prov(row, reader_root=R) == "attributed"


def test_ac7_a_sibling_store_in_R_s_own_sandbox_is_attributed(R):
    """AC-7: the test base of R is its `/tmp/rmx-*` dir, so another store under the SAME
    sandbox root shares the base and is attributed for a reader at R."""
    sandbox = Path(str(R).split("/r/", 1)[0])
    sib = sandbox / "r" / "999" / ".refmatrix"
    row = _grep_row(cwd=str(sib.parent), root=str(sib))
    assert _prov(row, reader_root=R) == "attributed"


def test_ac7_two_test_bases_keyed_on_root_not_cwd(R):
    """AC-7 two-test-base cases (round-3 #s-3; mutation: classifier keyed on cwd)."""
    in_r = _grep_row(cwd=PYTEST_B, root=str(R))
    assert _prov(in_r, reader_root=R) == "attributed"
    from_repo = _grep_row(cwd=str(REPO), root=str(R))
    assert _prov(from_repo, reader_root=R) == "attributed"
    pytest_root = _grep_row(cwd=str(R.parent), root=PYTEST_A + "/.refmatrix")
    assert _prov(pytest_root, reader_root=R) == "test_artifact"


def test_ac7_cwd_is_the_key_only_without_root(R):
    """AC-7 cwd fallback: cwd in pytest temp and no root -> test_artifact for a reader at R."""
    row = _grep_row(cwd=PYTEST_A)
    assert _prov(row, reader_root=R) == "test_artifact"


def test_ac7_a_live_tree_row_is_never_a_test_artifact(R):
    """AC-7 live-tree case (mutation: a base-None row classified test_artifact)."""
    row = _grep_row(cwd="/Users/x/proj", root=LIVE_ROOT)
    assert _prov(row, reader_root=R) == "attributed"
    _need("is_test_artifact_row")
    assert telemetry.is_test_artifact_row(row, reader_root=R) is False


def test_ac7_is_test_artifact_row_default_call_is_23_0_s_call(R):
    """R5 / 23.0 AC-4: `telemetry.is_test_artifact_row(row)` is valid as written (reader_root
    and source default) and equals `row_provenance(row) == "test_artifact"`."""
    _need("is_test_artifact_row")
    a = _grep_row(cwd=PYTEST_A, root=PYTEST_A + "/.refmatrix")
    live = _grep_row(cwd="/Users/x/proj", root=LIVE_ROOT)
    assert telemetry.is_test_artifact_row(a) is True
    assert telemetry.is_test_artifact_row(live) is False
    assert telemetry.is_test_artifact_row(_grep_row(body="alpha|beta")) is False


def test_ac7_malformed_is_only_for_events(R):
    """R5 class 0 applies to `source="events"` only: a query.log row is never `malformed`."""
    row = _grep_row(channel="cli")
    assert _prov(row, reader_root=R) == "legacy_unattributed"


# ---- AC-7: the event leg ----------------------------------------------------------------------

def _event(**kw) -> dict:
    ev = {"v": 1, "ts": "2026-10-15T10:00:00.000Z", "session": "s1", "turn": 0,
          "query_id": "q" * 32, "channel": "prompt_recall", "invocation": "hook",
          "name": "feedback_alpha_rule", "entity_id": 7, "kind": "memory", "scope": "project",
          "partition": "intuition", "rank": 1, "stage": "delivered"}
    ev.update(kw)
    return ev


def _seven_events(R: Path) -> list[dict]:
    """AC-7 event leg: a-e as events (c-e stripped of cwd/root), f channel=cli, g legacy ts."""
    a = _event(name="a", cwd=PYTEST_A, root=PYTEST_A + "/.refmatrix")
    b = _event(name="b", cwd=str(R.parent), root=str(R))
    c = _event(name="foo")
    d = _event(name="alpha|beta")
    e = _event(name="alpha")
    f = _event(name="f", channel="cli", cwd=str(R.parent), root=str(R))
    g = _event(name="g", ts="2026-10-14T14:04:41", cwd=str(R.parent), root=str(R))
    return [a, b, c, d, e, f, g]


def test_ac7_event_leg_classes(R):
    """AC-7 event leg: c-g are malformed, a test_artifact, b attributed (mutations: the
    channel-enum check dropped -> f folded; ts in local naive form -> g folded)."""
    evs = _seven_events(R)
    got = [_prov(ev, reader_root=R, source="events") for ev in evs]
    assert got == ["test_artifact", "attributed", "malformed", "malformed", "malformed",
                   "malformed", "malformed"], got


@pytest.mark.parametrize("missing", ["v", "stage", "name", "channel", "cwd", "root", "ts"])
def test_ac7_event_missing_a_required_field_is_malformed(R, missing):
    """R5 class 0: any of v, stage, name, channel, cwd, root, ts absent -> malformed."""
    ev = _event(cwd=str(R.parent), root=str(R))
    del ev[missing]
    assert _prov(ev, reader_root=R, source="events") == "malformed"


@pytest.mark.parametrize("bad", [{"v": 2}, {"channel": "mcp"}, {"ts": "2026-10-15T10:00:00Z"},
                                 {"ts": "2026-10-15T10:00:00.000+00:00"}])
def test_ac7_event_wrong_version_channel_or_ts_form_is_malformed(R, bad):
    """R5 class 0: v != 1, a channel outside R10's enum, a ts not `YYYY-MM-DDTHH:MM:SS.mmmZ`."""
    ev = _event(cwd=str(R.parent), root=str(R), **bad)
    assert _prov(ev, reader_root=R, source="events") == "malformed"


def test_ac7_event_reader_prints_malformed_and_unparseable(R):
    """AC-7 event leg through the report: `malformed=5 unparseable=1` (one garbage line added),
    and only b folds (the other attributed-looking events are a test artifact or malformed)."""
    _need("row_provenance")
    _write_jsonl(R / "recall-events.jsonl", _seven_events(R), extra_lines=["{not json"])
    code, out = _report()
    assert "malformed=5 unparseable=1" in out, out
    assert code == 0, out


# ---- AC-7: no reader carries its own copy of the predicate -------------------------------------

_CHANNELS = {"session_start", "prompt_recall", "scan_prompt", "precompact", "context", "recall",
             "nudge"}


def _reader_modules() -> list[Path]:
    """Every module that reads query.log / recall-events.jsonl for a report or fold: the
    --agent-usage report (wherever it lives), 19.2's fold module and 21.4's draw script. 19.2
    and 21.4 are not built at this HEAD; the globs pick them up once they exist."""
    out = []
    for p in sorted((REPO / "src" / "refmatrix").rglob("*.py")):
        txt = p.read_text()
        if "agent_usage" in txt or "agent-usage" in txt or "recall-events.jsonl" in txt:
            out.append(p)
    for pat in ("src/refmatrix/*fold*.py", "eval/**/*fold*.py", "eval/**/*draw*.py",
                "scripts/*draw*.py"):
        out.extend(sorted(REPO.glob(pat)))
    return sorted(set(out))


def _offending_literals(path: Path, allowed_funcs: set[str]) -> list[str]:
    tree = ast.parse(path.read_text())
    bad = []

    class V(ast.NodeVisitor):
        def __init__(self):
            self.stack: list[str] = []

        def visit_FunctionDef(self, node):
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def _allowed(self):
            return any(f in allowed_funcs for f in self.stack)

        def visit_Constant(self, node):
            if isinstance(node.value, str) and not self._allowed():
                if any(lit in node.value for lit in ("pytest-of-", "/tmp/rmx-")):
                    bad.append(f"{path.name}:{node.lineno} {node.value!r}")

        def _collection(self, node):
            vals = {e.value for e in node.elts
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)}
            if len(vals & _CHANNELS) >= 5 and not self._allowed():
                bad.append(f"{path.name}:{node.lineno} channel enum {sorted(vals)}")
            if {"cwd", "root"} <= vals and not self._allowed():
                bad.append(f"{path.name}:{node.lineno} cwd/root presence check {sorted(vals)}")
            self.generic_visit(node)

        visit_Tuple = visit_List = visit_Set = _collection

    V().visit(tree)
    return bad


@pytest.mark.repo_guard
def test_ac7_every_reader_imports_row_provenance_and_owns_no_predicate():
    """AC-7 (mutations: each reader given its own copy of the predicate; the `malformed` rule
    moved out of row_provenance into a reader). Every reader module imports/calls
    `row_provenance` from telemetry and holds no test-base literal, no channel-enum collection
    and no cwd/root presence check of its own. In telemetry.py itself only row_provenance and
    its test-base helper may hold them (the channel enum's ONE definition, a module-level
    constant, is allowed). 19.2's fold module and 21.4's draw script do not exist yet: they are
    checked when the globs find them."""
    _need("row_provenance")
    readers = _reader_modules()
    report = [p for p in readers if "agent_usage" in p.read_text()
              or "agent-usage" in p.read_text()]
    assert report, "R7: no module implements --agent-usage"
    tel = REPO / "src" / "refmatrix" / "telemetry.py"
    problems = []
    for p in readers:
        txt = p.read_text()
        if p != tel:
            if "row_provenance" not in txt and "is_test_artifact_row" not in txt:
                problems.append(f"{p.name}: reads the logs but never calls row_provenance")
            problems += _offending_literals(p, allowed_funcs=set())
        else:
            allowed = {"row_provenance", "is_test_artifact_row"} | {
                n.name for n in ast.walk(ast.parse(txt))
                if isinstance(n, ast.FunctionDef) and "test_base" in n.name}
            # module-level constants (the enum's ONE definition) are not inside a function:
            tree = ast.parse(txt)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name not in allowed:
                    seg = ast.get_source_segment(txt, node) or ""
                    for lit in ("pytest-of-", "/tmp/rmx-"):
                        if lit in seg:
                            problems.append(f"telemetry.{node.name} holds {lit!r}")
    assert not problems, problems


def test_ac7_the_bypass_check_can_fail(tmp_path):
    """AC-7 control: the literal scan reports a planted private predicate (so the check above
    cannot pass vacuously)."""
    planted = tmp_path / "planted_reader.py"
    planted.write_text(
        "CH = ('session_start', 'prompt_recall', 'scan_prompt', 'precompact', 'context')\n"
        "def mine(row):\n"
        "    return '/pytest-of-' in row.get('cwd', '') or not {'cwd', 'root'} <= set(row)\n")
    bad = _offending_literals(planted, allowed_funcs=set())
    assert len(bad) == 3, bad


# ---- AC-6: the frozen fixture -----------------------------------------------------------------

def test_ac6_frozen_fixture_prints_the_exact_counts(R):
    """AC-6. The fixture (cut by the user 2026-10-19 with `tools/cut_agent_usage_fixture.py`,
    trimmed by its `--from-fixture` re-cut, spec round 14): `--since 2026-09-23 --until
    2026-10-07T11:06:35` prints EXACTLY 3 context calls (context-replica), 1,121 grep-replica
    greps, 34 memory recalls (R11 channel `recall`: the agent's own `memory recall`, not the
    hooks' 210; not 68: phase=start excluded) and `excluded_test_rows=0 legacy_fixture_rows=0
    legacy_unattributed=<L>` (L from the manifest). Count lines matched tolerantly (the spec
    fixes no per-route format): a line naming the surface and holding the number as a word.

    1,121, not plan-21's 1,119 (round 14, measured on the fixture): 1,119 was counted with the
    upper bound `2026-10-07T11:06` (minute precision; bsd 3104a81 "to 2026-10-07T11:06", 837
    dropin + 21 index), which drops the two grep-replica rows at 11:06:04. This AC's own window
    ends at 11:06:35 and holds them (839 dropin + 21 index). Same rows, a different cut."""
    manifest = FIXTURE / "manifest.json"
    assert manifest.is_file(), (
        "AC-6 BLOCKED: the redacted fixture is not committed; run "
        "`python3 tools/cut_agent_usage_fixture.py` (reads this project's .refmatrix logs, "
        "writes tests/fixtures/agent_usage/)")
    L = json.loads(manifest.read_text())["L"]
    for name in ("query.log", "cli.log"):
        (R / name).write_bytes((FIXTURE / name).read_bytes())
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert f"excluded_test_rows=0 legacy_fixture_rows=0 legacy_unattributed={L}" in out, out
    assert [ln for ln in _line_with(out, "context-replica") if re.search(r"\b3\b", ln)], out
    assert [ln for ln in _line_with(out, "grep-replica")
            if re.search(r"\b1,?121\b", ln)], out
    rec = [ln for ln in out.splitlines() if "recall" in ln.lower()]
    assert [ln for ln in rec if re.search(r"\b34\b", ln)], out
    assert not [ln for ln in rec if re.search(r"\b68\b", ln)], out
    assert code == 0, out


def test_ac6_cli_log_recalls_are_split_per_channel(R):
    """AC-6 / R7 (round 14, RED at 246efb8): R7 prints recall "per invocation" and "per recall
    channel (R11's `recall_channel`, recomputed from the row)". A pre-21.1 store has no
    `kind=recall` query.log rows, so its recalls exist only in cli.log; the report lumps them
    into ONE `cli.log: memory recall commands=<n>` line, so the frozen fixture prints 244
    (201 prompt_recall + 6 session_start + 3 precompact hook calls + 34 agent calls) and the 34
    AC-6 pins is printed nowhere. The channel is recomputable from a cli.log row: the flag NAMES
    survive redaction (`--session-start`, `--stdin-json`, `--recent`) and `source` is the
    invocation (`hook` / `unknown`). Here: 5 prompt_recall, 2 session_start, 3 precompact
    (hook `--recent`), 4 recall (3 agent queries + 1 agent `--recent`, which R11 files as
    `recall`, not `precompact`), each with its phase=start row (never counted)."""
    def pair(ts, argv, source):
        return [_cli_row(ts, argv, phase="start", source=source), _cli_row(ts, argv, source=source)]
    cli = []
    for i in range(5):
        cli += pair(f"2026-10-01T10:0{i}:00",
                    ["memory", "recall", "--stdin-json", "--k", "sha256:" + "a" * 64,
                     "--scope", "sha256:" + "b" * 64, "--json"], "hook")
    for i in range(2):
        cli += pair(f"2026-10-02T10:0{i}:00",
                    ["memory", "recall", "--session-start", "--json"], "hook")
    for i in range(3):
        cli += pair(f"2026-10-03T10:0{i}:00",
                    ["memory", "recall", "--recent", "--scope", "sha256:" + "c" * 64], "hook")
    for i in range(3):
        cli += pair(f"2026-10-04T10:0{i}:00",
                    ["memory", "recall", "sha256:" + "d" * 64, "--k", "sha256:" + "e" * 64],
                    "unknown")
    cli += pair("2026-10-05T10:00:00", ["memory", "recall", "--recent"], "unknown")
    _write_jsonl(R / "query.log", [])
    _write_jsonl(R / "cli.log", cli)
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert code == 0, out

    def chan(name: str, n: int) -> list:
        word = re.compile(rf"(?<![\w-]){name}(?![\w-])")
        return [ln for ln in out.splitlines() if word.search(ln) and re.search(rf"\b{n}\b", ln)]
    assert chan("prompt_recall", 5), out
    assert chan("session_start", 2), out
    assert chan("precompact", 3), out
    # channel `recall` = 4: a line naming the bare channel (not `memory recall commands=14`)
    assert [ln for ln in chan("recall", 4) if "commands=" not in ln], out
    assert not chan("precompact", 4), out   # the agent's --recent is `recall`, not precompact


def _cli_row(ts, argv, *, phase=None, source="unknown"):
    if phase == "start":
        return {"ts": ts, "phase": "start", "op": "recall", "argv": argv, "pid": 1,
                "source": source}
    return {"ts": ts, "argv": argv, "cwd": "/Users/x/proj", "exit_code": 0, "latency_ms": 40,
            "outcome": "ok", "error": None, "pid": 1, "source": source, "out_bytes": 10,
            "out_tokens_est": 2}


def test_ac6_synthetic_mechanisms_window_phase_start_and_legacy_counts(R):
    """AC-6 companion (RED at HEAD: --agent-usage does not parse). A hand-built legacy store:
    query.log holds 2 context-replica + 3 grep-replica rows inside the window, one
    context-replica row before --since and one grep-replica row after --until; cli.log holds
    4 `memory recall` end rows inside the window, EACH with its phase=start intent row, plus
    one pair after --until. The report prints context-replica 2, grep-replica 3, recalls 4 (not
    8: phase=start excluded; not 5: windowed) and `excluded_test_rows=0 legacy_fixture_rows=0
    legacy_unattributed=5` (the five in-window legacy query.log rows, counted, not dropped:
    mutation "legacy rule flipped to EXCLUDE")."""
    q = [
        {"ts": "2026-09-20T09:00:00", "kind": "context", "body": "x", "source": "context-replica",
         "invocation": "unknown", "cardinality": 1, "latency_ms": 5, "error": None},
        {"ts": "2026-09-24T09:00:00", "kind": "context", "body": "y", "source": "context-replica",
         "invocation": "unknown", "cardinality": 1, "latency_ms": 5, "error": None},
        {"ts": "2026-10-01T09:00:00", "kind": "context", "body": "z", "source": "context-replica",
         "invocation": "unknown", "cardinality": 1, "latency_ms": 7, "error": None},
    ]
    for i in range(3):
        q.append({"ts": f"2026-10-0{2 + i}T09:00:00", "kind": "grep", "body": f"g{i}",
                  "source": "grep-replica", "invocation": "unknown", "cardinality": 2,
                  "latency_ms": 9, "error": None})
    q.append({"ts": "2026-10-07T11:07:00", "kind": "grep", "body": "late",
              "source": "grep-replica", "invocation": "unknown", "cardinality": 2,
              "latency_ms": 9, "error": None})
    cli = []
    for i in range(4):
        ts = f"2026-10-0{1 + i}T10:00:00"
        argv = ["memory", "recall", "--stdin-json", "--k", "5"]
        cli += [_cli_row(ts, argv, phase="start"), _cli_row(ts, argv)]
    cli += [_cli_row("2026-10-07T11:07:05", ["memory", "recall", "q"], phase="start"),
            _cli_row("2026-10-07T11:07:05", ["memory", "recall", "q"])]
    _write_jsonl(R / "query.log", q)
    _write_jsonl(R / "cli.log", cli)
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert "excluded_test_rows=0 legacy_fixture_rows=0 legacy_unattributed=5" in out, out
    assert [ln for ln in _line_with(out, "context-replica") if re.search(r"\b2\b", ln)], out
    assert not [ln for ln in _line_with(out, "context-replica") if re.search(r"\b3\b", ln)], out
    assert [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b3\b", ln)], out
    assert not [ln for ln in _line_with(out, "grep-replica") if re.search(r"\b4\b", ln)], out
    rec = [ln for ln in out.splitlines() if "recall" in ln.lower()]
    assert [ln for ln in rec if re.search(r"\b4\b", ln)], out
    assert not [ln for ln in rec if re.search(r"\b[58]\b", ln)], out
    assert code == 0, out


# ---- T0.8 R8.2: a call in both logs is counted once -------------------------------------------

def _recall_qrow(R: Path, ts: str, *, invocation: str, session_start=False, stdin_json=False,
                 recent=False) -> dict:
    """A `kind=recall` query.log row as `cli.memory_recall` writes it (`source=memory-recall`,
    the three R11 flags, `invocation` = the same `invocation_source()` value the call's cli.log
    end row carries as `source`). `body` is a hash, never a prompt."""
    return {"ts": ts, "kind": "recall", "body": "sha256:" + "f" * 64, "source": "memory-recall",
            "invocation": invocation, "cardinality": None, "latency_ms": 40, "outcome": "ok",
            "error": None, "session": None, "query_id": None, "cwd": str(R.parent),
            "root": str(R), "budget_s": 5.0, "session_start": session_start,
            "stdin_json": stdin_json, "recent": recent}


def test_t0_8_a_call_in_cli_log_and_query_log_is_counted_once(R):
    """T0.8 R8.2 / AC-8.2 (RED at c4b44d0). Since 21.1 one `rmx memory recall` call writes
    BOTH a cli.log end row (`cli_entry`) and a `kind=recall` query.log row (`log_query` in
    `cli.memory_recall`): the same cwd (`Path.cwd()` on both), the same invocation (`source`
    on the one, `invocation` on the other) and the same flags. The two rows share no call id,
    and their `ts` can differ: `log_query` exits inside `main()` and `cli_entry` stamps the end
    row afterwards, in its `finally`, so the end row can land one second later. One paired
    call here does (query.log 10-05T10:01:00, cli.log end row :01). The query.log leg already
    counts the query.log rows per channel (`memory_recall <channel>: n`, `outcomes:`), so
    R8.1's per-channel cli.log leg counts only the calls query.log does not hold (ruling L130).

    First, AC-8.1 on the frozen fixture (ruling L130; the AC-6 tests stay as they are, R8.3):
    its cli.log holds 244 recall end rows and its query.log no `kind=recall` row, so the
    cli.log leg prints one line per channel, 201 prompt_recall, 6 session_start, 3 precompact
    and 34 recall (recomputed with `recall_channel` from the argv flag names and `source` at
    c4b44d0; hook 210, unknown 34). M8.1 (one channel for every cli.log recall) fails here.

    The store mixes three kinds of call, each in the window:
      - pre-21.1, cli.log only (10-01): 2 prompt_recall, 2 session_start, 1 precompact,
        1 recall;
      - paired, in both logs (10-05): 2 prompt_recall, 1 session_start, 2 precompact,
        3 recall (2 agent queries + 1 agent `--recent`, which R11 files as `recall`);
      - post-21.1, cli.log only (10-06): 1 prompt_recall whose query.log row was never
        written (a call that died before `log_query` exited). Pairing is per call: a cut-over
        date ("ignore cli.log after the first `kind=recall` row") drops it.
    So the query.log leg prints prompt_recall 2, session_start 1, precompact 2, recall 3, and
    the cli.log leg prints prompt_recall 3, session_start 2, precompact 1, recall 1. Counting
    the paired calls twice prints the cli.log leg as 5 / 3 / 3 / 4 (mutation M8.2); every one
    of those numbers is absent from the correct report for that channel. Each phase=start
    row is never counted (21.1 R7)."""
    def chan(out: str, name: str, n: int) -> list:
        word = re.compile(rf"(?<![\w-]){name}(?![\w-])")
        return [ln for ln in out.splitlines() if word.search(ln) and re.search(rf"\b{n}\b", ln)
                and "commands=" not in ln]

    # AC-8.1: the frozen fixture, one line per channel, summing to the old 244
    assert (FIXTURE / "cli.log").is_file() and (FIXTURE / "query.log").is_file(), FIXTURE
    for name in ("query.log", "cli.log"):
        (R / name).write_bytes((FIXTURE / name).read_bytes())
    code, fx = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert code == 0, fx
    assert chan(fx, "prompt_recall", 201), fx
    assert chan(fx, "session_start", 6), fx
    assert chan(fx, "precompact", 3), fx
    assert chan(fx, "recall", 34), fx

    # AC-8.2: the synthetic store below replaces both logs
    def pair(ts, argv, source, end_ts=None):
        return [_cli_row(ts, argv, phase="start", source=source),
                {**_cli_row(end_ts or ts, argv, source=source), "cwd": str(R.parent)}]
    prompt = ["memory", "recall", "--stdin-json", "--k", "sha256:" + "a" * 64, "--json"]
    start = ["memory", "recall", "--session-start", "--json"]
    pre = ["memory", "recall", "--recent", "--scope", "sha256:" + "c" * 64]
    agent_q = ["memory", "recall", "sha256:" + "d" * 64]
    agent_recent = ["memory", "recall", "--recent"]
    cli: list[dict] = []
    q: list[dict] = []
    # pre-21.1: cli.log only
    for i in range(2):
        cli += pair(f"2026-10-01T10:0{i}:00", prompt, "hook")
    for i in range(2):
        cli += pair(f"2026-10-01T11:0{i}:00", start, "hook")
    cli += pair("2026-10-01T12:00:00", pre, "hook")
    cli += pair("2026-10-01T13:00:00", agent_q, "unknown")
    # paired: the same call in both logs
    for i in range(2):
        ts = f"2026-10-05T10:0{i}:00"
        # the second call's cli.log end row is stamped one second after its query.log row
        cli += pair(ts, prompt, "hook", end_ts=None if i == 0 else f"2026-10-05T10:0{i}:01")
        q.append(_recall_qrow(R, ts, invocation="hook", stdin_json=True))
    ts = "2026-10-05T11:00:00"
    cli += pair(ts, start, "hook")
    q.append(_recall_qrow(R, ts, invocation="hook", session_start=True, recent=True))
    for i in range(2):
        ts = f"2026-10-05T12:0{i}:00"
        cli += pair(ts, pre, "hook")
        q.append(_recall_qrow(R, ts, invocation="hook", recent=True))
    for i in range(2):
        ts = f"2026-10-05T13:0{i}:00"
        cli += pair(ts, agent_q, "agent")
        q.append(_recall_qrow(R, ts, invocation="agent"))
    ts = "2026-10-05T13:05:00"
    cli += pair(ts, agent_recent, "agent")
    q.append(_recall_qrow(R, ts, invocation="agent", recent=True))
    # post-21.1: a call whose query.log row was never written
    cli += pair("2026-10-06T10:00:00", prompt, "hook")
    _write_jsonl(R / "query.log", q)
    _write_jsonl(R / "cli.log", cli)
    code, out = _report("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
    assert code == 0, out
    # the cli.log leg, per channel, holds only the calls query.log does not
    assert chan(out, "prompt_recall", 3), out
    assert chan(out, "session_start", 2), out
    assert chan(out, "precompact", 1), out
    assert chan(out, "recall", 1), out
    # the query.log leg is unchanged
    assert chan(out, "prompt_recall", 2), out
    assert chan(out, "recall", 3), out
    # no channel counts a paired call twice
    assert not chan(out, "prompt_recall", 5), out
    assert not chan(out, "session_start", 3), out
    assert not chan(out, "precompact", 3), out
    assert not chan(out, "recall", 4), out


# ---- T0.8 ch-bsd r1 S1/S2 (ruling L143): the pairing rules and the cli.log counters ----------

_WINDOW = ("--since", "2026-09-23", "--until", "2026-10-07T11:06:35")
_PROMPT_ARGV = ["memory", "recall", "--stdin-json", "--k", "sha256:" + "a" * 64, "--json"]
_START_ARGV = ["memory", "recall", "--session-start", "--json"]
_QUERY_ARGV = ["memory", "recall", "sha256:" + "d" * 64]


def _end(R: Path, ts: str, argv: list, source: str, cwd: "str | None" = None) -> list[dict]:
    """One call's cli.log rows: its phase=start intent row (never counted) and its end row."""
    end = {**_cli_row(ts, argv, source=source), "cwd": cwd or str(R.parent)}
    return [_cli_row(ts, argv, phase="start", source=source), end]


def _cli_counters(out: str) -> dict:
    """The `cli.log: memory_recall ...` header's `name=<n>` counters (GREEN e314b19's line)."""
    lines = [ln for ln in out.splitlines() if ln.startswith("cli.log: memory_recall ")]
    assert len(lines) == 1, out
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", lines[0])}


def _cli_channel_lines(out: str) -> dict:
    """`cli.log memory_recall <channel>: <n> invocation ...` → {channel: (n, line)}."""
    got = {}
    for ln in out.splitlines():
        m = re.match(r"\s+cli\.log memory_recall (\w+): (\d+)\b", ln)
        if m:
            got[m.group(1)] = (int(m.group(2)), ln)
    return got


def _run_logs(R: Path, cli: list, q: list, *extra) -> str:
    _write_jsonl(R / "query.log", q)
    _write_jsonl(R / "cli.log", cli)
    code, out = _report(*_WINDOW, *extra)
    assert code == 0, out
    return out


def test_t0_8_a_same_key_burst_pairs_one_to_one_earliest_first(R):
    """ch-bsd r1 S1 (a)+(b): one-to-one pairing, earliest eligible query row first. The copied
    live query.log holds 6 same-key recall rows each within 1 s of the previous: concurrent
    hook calls. Here 7 prompt_recall hook calls in one cwd, each end row 0 or 1 s after its
    query row: (00,00) (00,01) (01,01) (01,02) (02,02) (02,03), plus one call at 03 whose
    query.log row was never written. 6 pair, 1 is counted on the cli.log leg.
    - one query row absorbing every eligible end row (M8.6): 7 pair, 0 counted, so the
      lost-query call vanishes from both legs (an undercount);
    - the LATEST eligible query row matched (M8.13): end rows 02 and 03 lose their partners,
      5 pair and 2 are counted (one call on both legs)."""
    cli: list[dict] = []
    for ts in ("00", "01", "01", "02", "02", "03", "03"):
        cli += _end(R, f"2026-10-05T10:00:{ts}", _PROMPT_ARGV, "hook")
    q = [_recall_qrow(R, f"2026-10-05T10:00:{ts}", invocation="hook", stdin_json=True)
         for ts in ("00", "00", "01", "01", "02", "02")]
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert (c.get("end_rows"), c.get("paired_with_query_log"), c.get("counted")) == (7, 6, 1), out
    assert _cli_channel_lines(out).get("prompt_recall", (None,))[0] == 1, out


def test_t0_8_an_end_row_never_pairs_with_a_later_query_row(R):
    """ch-bsd r1 S1 (d), ruling L143 (the window is "after only", Q1 answered from 613 real
    pairs: 610 at 0 s, 3 at 1 s, none with the end row first). Call X died before `log_query`
    exited: an end row at 10:05:00 and no query row. Call Y, same key, was killed after
    `log_query` exited (a hook timeout): a query row at 10:05:01 and no end row. They are two
    calls; X is counted on the cli.log leg. A symmetric window (M8.5) pairs X's end row with Y's
    query row and X vanishes."""
    cli = _end(R, "2026-10-05T10:05:00", _PROMPT_ARGV, "hook")
    q = [_recall_qrow(R, "2026-10-05T10:05:01", invocation="hook", stdin_json=True)]
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert (c.get("end_rows"), c.get("paired_with_query_log"), c.get("counted")) == (1, 0, 1), out
    assert _cli_channel_lines(out).get("prompt_recall", (None,))[0] == 1, out


@pytest.mark.parametrize("differs", ["cwd", "invocation", "channel"])
def test_t0_8_the_pairing_key_holds_cwd_invocation_and_channel(R, differs):
    """ch-bsd r1 S1 (c): each key component is load-bearing. Two calls one second apart that
    differ ONLY in `differs`: A is query-only (killed after `log_query` exited), B is
    cli-only (died before). Under the full key nothing pairs and B is counted on the cli.log
    leg. A key without that component, dropped on both sides (M8.14 cwd, M8.15 invocation,
    M8.16 channel), pairs B's end row with A's query row, and B vanishes."""
    other_cwd = str(R.parent / "other")
    if differs == "cwd":       # same channel (prompt_recall) and invocation (hook)
        q = [{**_recall_qrow(R, "2026-10-05T10:10:00", invocation="hook", stdin_json=True),
              "cwd": str(R.parent)}]
        cli = _end(R, "2026-10-05T10:10:01", _PROMPT_ARGV, "hook", cwd=other_cwd)
        ch = "prompt_recall"
    elif differs == "invocation":   # same channel (recall: a plain query) and cwd
        q = [_recall_qrow(R, "2026-10-05T10:10:00", invocation="agent")]
        cli = _end(R, "2026-10-05T10:10:01", _QUERY_ARGV, "unknown")
        ch = "recall"
    else:                      # same invocation (hook) and cwd; prompt_recall vs session_start
        q = [_recall_qrow(R, "2026-10-05T10:10:00", invocation="hook", stdin_json=True)]
        cli = _end(R, "2026-10-05T10:10:01", _START_ARGV, "hook")
        ch = "session_start"
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert (c.get("end_rows"), c.get("paired_with_query_log"), c.get("counted")) == (1, 0, 1), out
    assert _cli_channel_lines(out).get(ch, (None,))[0] == 1, out


def _counter_store(R: Path) -> "tuple[list, list]":
    """ch-bsd r1 S2's fixture. cli.log: one agent recall (counted), one `source=internal`
    recall (an eval harness: excluded and counted as excluded), and one prompt_recall hook end
    row whose `ts` is inside the string window but does not parse (`+99:99` is no UTC offset).
    query.log: one session_start hook recall row whose `ts` does not parse, and no end row for
    it. No row pairs."""
    bad = "2026-10-05T10:00:00+99:99"
    cli = (_end(R, "2026-10-04T09:00:00", _QUERY_ARGV, "agent")
           + _end(R, "2026-10-04T09:30:00", _QUERY_ARGV, "internal")
           + _end(R, bad, _PROMPT_ARGV, "hook"))
    q = [_recall_qrow(R, "2026-10-05T11:00:00+99:99", invocation="hook", session_start=True,
                      recent=True)]
    return cli, q


def test_t0_8_cli_log_counters_internal_and_unparseable_ts(R):
    """ch-bsd r1 S2: every counter the cli.log line prints has a fixture. Expect
    `internal_excluded=1 ts_unparseable=1 query_ts_unparseable=1`, end_rows=2, counted=2, and
    the bad-ts end row counted on its channel line (it cannot pair, so it is kept: counted
    once, never dropped). Kills: internal_excluded hard-wired 0 (M8.7); the internal filter
    removed (M8.8, the harness recall counted as a real one); the bad-ts end row silently
    dropped (M8.9, CLAUDE.md #no-silent-failures); the bad-ts query row skipped uncounted
    (M8.9q)."""
    cli, q = _counter_store(R)
    out = _run_logs(R, cli, q)
    c = _cli_counters(out)
    assert {k: c.get(k) for k in ("end_rows", "paired_with_query_log", "counted",
                                  "ts_unparseable", "query_ts_unparseable",
                                  "internal_excluded")} == {
        "end_rows": 2, "paired_with_query_log": 0, "counted": 2, "ts_unparseable": 1,
        "query_ts_unparseable": 1, "internal_excluded": 1}, out
    lines = _cli_channel_lines(out)
    assert lines.get("prompt_recall", (None,))[0] == 1, out
    assert lines.get("recall", (None,))[0] == 1, out
    assert "internal=" not in lines["recall"][1], out


def test_t0_8_cli_log_counters_with_include_internal(R):
    """ch-bsd r1 S2, `--include-internal`: the harness recall is counted on its channel line,
    by invocation, and `internal_excluded=0`."""
    cli, q = _counter_store(R)
    out = _run_logs(R, cli, q, "--include-internal")
    c = _cli_counters(out)
    assert {k: c.get(k) for k in ("end_rows", "counted", "ts_unparseable",
                                  "query_ts_unparseable", "internal_excluded")} == {
        "end_rows": 3, "counted": 3, "ts_unparseable": 1, "query_ts_unparseable": 1,
        "internal_excluded": 0}, out
    n, line = _cli_channel_lines(out).get("recall", (None, ""))
    assert n == 2 and "agent=1" in line and "internal=1" in line, out


# ---- task U1 AC-8: `--agent-usage` does not move when held_out rows are in the file -------------

def _u1_event(R: Path, *, stage: str, name: str, rank: int, arm: str, policy: str) -> dict:
    row = {f: None for f in telemetry.RECALL_EVENT_FIELDS_V1}
    row.update(v=1, ts=telemetry.event_ts(), session="u1-ac8", turn=3, query_id="a" * 32,
               channel="scan_prompt", invocation="hook", name=name, entity_id=10 + rank,
               kind="doc", scope="project", partition="p", cwd=str(R.parent), root=str(R),
               rank=rank, stage=stage, arm=arm, policy=policy)
    if stage == "delivered":
        row.update(offset_bytes=0, bytes=len(name), payload_bytes=200)
    return row


def test_u1_agent_usage_prints_the_same_counts_with_held_out_rows(R):
    """Task U1 AC-8 (`workflow/plans/task-U1-use-observations.md`): `rmx telemetry
    --agent-usage` prints the same counts with and without `held_out` rows in
    recall-events.jsonl: every line of the report without them is printed unchanged with them,
    and any line it adds names the held-out rows. RED at HEAD: the fold counts every stage, so
    `folded=` grows."""
    base = [_u1_event(R, stage="retrieved", name=f"d{i}.md", rank=i, arm="fixed",
                      policy="fixed-v0") for i in (1, 2, 3)]
    base += [_u1_event(R, stage="delivered", name="d1.md", rank=1, arm="delivered",
                       policy="holdout-v1@0.5")]
    _write_jsonl(R / "recall-events.jsonl", base)
    code_a, out_a = _report()
    held = [_u1_event(R, stage="held_out", name=f"d{i}.md", rank=i, arm="held-out",
                      policy="holdout-v1@0.5") for i in (2, 3)]
    _write_jsonl(R / "recall-events.jsonl", base + held)
    code_b, out_b = _report()
    assert code_a == 0 and code_b == 0, (out_a[-800:], out_b[-800:])
    assert "folded=4" in out_a, out_a                      # precheck: the fixture is folded
    lines_b = out_b.splitlines()
    moved = [ln for ln in out_a.splitlines() if ln not in lines_b]
    assert not moved, f"AC-8: lines changed by held_out rows: {moved}\n--- with:\n{out_b}"
    added = [ln for ln in lines_b if ln not in out_a.splitlines()]
    assert all(re.search(r"held[_ -]?out", ln) for ln in added), added


def test_u1_agent_usage_folds_out_used_events_of_held_out_rows(R):
    """Task U1 L291 (4) B4: a `used` event whose `ref_query_id` names a `held_out` row (the agent
    fetched a withheld memory) is kept out of `--agent-usage`'s fold: every line of the report
    without it is printed unchanged with it."""
    held = _u1_event(R, stage="held_out", name="project_lark_plan", rank=1, arm="held-out",
                     policy="holdout-v1@1")
    held.update(kind="memory", channel="prompt_recall", query_id="b" * 32)
    _write_jsonl(R / "recall-events.jsonl", [held])
    code_a, out_a = _report()
    used = {**held, "stage": "used", "query_id": "c" * 32, "ref_query_id": "b" * 32,
            "evidence": "memory_get_by_name", "invocation": "agent", "arm": "fixed",
            "policy": "fixed-v0"}
    _write_jsonl(R / "recall-events.jsonl", [held, used])
    code_b, out_b = _report()
    assert code_a == 0 and code_b == 0, (out_a[-800:], out_b[-800:])
    moved = [ln for ln in out_a.splitlines() if ln not in out_b.splitlines()]
    added = [ln for ln in out_b.splitlines() if ln not in out_a.splitlines()]
    assert not moved and all(re.search(r"held[_ -]?out", ln) for ln in added), (
        f"B4: the used event of a held-out row moved the fold: moved={moved} added={added}")
