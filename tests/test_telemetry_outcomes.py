"""bug-052: the telemetry counted two CONVENTIONS as failures.

`grep-replica` showed 278 "errors" in `query.log`. 256 of them are
`SystemExit: 1` — grep's normal no-match exit, which `rmx grep` honours on
purpose — and 22 are `BrokenPipeError`, which is a downstream `| head` closing
the pipe. Real failures were about 6. `cli.log` carried the same distortion
from the other side: `error_rate` was computed as *nonzero exits / total*, so
every no-match grep counted against it.

Anything reading `error` or `error_rate` from those logs was reading noise as
failure — including the reader that found bug-049, which had to dismiss 272
rows by hand before the real signal was visible.

The fix is not to drop the rows. It is to say WHICH of the four things
happened, and reserve `error` for the one that is a failure.
"""
from __future__ import annotations

import json

import pytest

from refmatrix import telemetry as tel
from refmatrix.store import Store
import sys
from pathlib import Path
from refmatrix import telemetry


# ---- classification ------------------------------------------------------

def test_a_clean_run_is_ok():
    assert tel.classify_outcome(None, None) == ("ok", None)


def test_an_explicit_zero_exit_is_ok():
    assert tel.classify_outcome(SystemExit, SystemExit(0)) == ("ok", None)


def test_the_no_match_exit_is_empty_not_an_error():
    """`rmx grep` exits 1 with silent stdout when nothing matched — the grep
    contract, implemented deliberately. 256 of the 278 'errors' were this."""
    outcome, error = tel.classify_outcome(SystemExit, SystemExit(1))
    assert outcome == "empty"
    assert error is None


def test_a_real_nonzero_exit_is_still_an_error():
    outcome, error = tel.classify_outcome(SystemExit, SystemExit(2))
    assert outcome == "error"
    assert error is not None and "2" in error


def test_a_closed_consumer_is_not_a_failure_of_ours():
    """`rmx grep ... | head -5` — head exits, the pipe closes, we raise. The
    command did its job; the reader stopped reading."""
    outcome, error = tel.classify_outcome(BrokenPipeError, BrokenPipeError(32, "Broken pipe"))
    assert outcome == "consumer-closed"
    assert error is None


def test_an_actual_exception_is_an_error_with_its_text():
    outcome, error = tel.classify_outcome(ValueError, ValueError("bad dsl"))
    assert outcome == "error"
    assert error == "ValueError: bad dsl"


def test_every_outcome_is_a_declared_one():
    for exc in (None, SystemExit(0), SystemExit(1), SystemExit(3),
                BrokenPipeError(), KeyError("k")):
        t = type(exc) if exc is not None else None
        assert tel.classify_outcome(t, exc)[0] in tel.OUTCOMES


# ---- the row that gets written -------------------------------------------

@pytest.fixture
def store(tmp_path):
    """A REAL store — `log_query` appends beside the catalog, and the sibling
    telemetry tests already pay this cost. No stand-in earns its keep here."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    yield s
    s.close()


def _rows(root):
    return [json.loads(ln) for ln in (root / tel.LOG_NAME).read_text().splitlines()]


def test_a_no_match_query_row_says_empty_and_carries_no_error(store):
    try:
        with tel.log_query(store, kind="grep", body="nothing", source="grep-replica") as t:
            t.cardinality = 0
            raise SystemExit(1)
    except SystemExit:
        pass
    row = _rows(store.root)[-1]
    assert row["outcome"] == "empty"
    assert row["error"] is None


def test_a_real_failure_row_still_names_the_exception(store):
    try:
        with tel.log_query(store, kind="dsl", body="x", source="query"):
            raise RuntimeError("daemon gone")
    except RuntimeError:
        pass
    row = _rows(store.root)[-1]
    assert row["outcome"] == "error"
    assert row["error"] == "RuntimeError: daemon gone"


# ---- the readers ---------------------------------------------------------

def test_summarize_does_not_count_a_no_match_as_an_error(store):
    for _ in range(3):
        try:
            with tel.log_query(store, kind="grep", body="q", source="grep-replica") as t:
                t.cardinality = 0
                raise SystemExit(1)
        except SystemExit:
            pass
    try:
        with tel.log_query(store, kind="grep", body="q", source="grep-replica"):
            raise RuntimeError("boom")
    except RuntimeError:
        pass

    s = tel.summarize(store)
    assert s["error_count"] == 1, s
    assert s["by_outcome"]["empty"] == 3, s


def test_summarize_reclassifies_legacy_rows_written_before_the_field(store):
    """The 278 rows already on disk have no `outcome`. Re-reading them by the
    same rules is what makes the historical rate honest — rewriting the log
    is not on the table."""
    root = store.root
    legacy = [
        {"ts": "2026-09-16T09:00:00", "kind": "grep", "body": "a",
         "source": "grep-replica", "cardinality": 0, "latency_ms": 12,
         "error": "SystemExit: 1"},
        {"ts": "2026-09-16T09:00:01", "kind": "grep", "body": "b",
         "source": "grep-replica", "cardinality": 0, "latency_ms": 9,
         "error": "BrokenPipeError: [Errno 32] Broken pipe"},
        {"ts": "2026-09-16T09:00:02", "kind": "dsl", "body": "c",
         "source": "query", "cardinality": None, "latency_ms": 5,
         "error": "RuntimeError: real"},
    ]
    (root / tel.LOG_NAME).write_text(
        "\n".join(json.dumps(r) for r in legacy) + "\n")
    s = tel.summarize(store)
    assert s["error_count"] == 1, s
    assert s["by_outcome"]["empty"] == 1, s
    assert s["by_outcome"]["consumer-closed"] == 1, s


def test_cli_error_rate_excludes_the_no_match_convention():
    rows = [
        {"argv": ["grep", "zzz"], "exit_code": 1, "latency_ms": 10,
         "outcome": "empty", "error": None},
        {"argv": ["grep", "zzz"], "exit_code": 1, "latency_ms": 10,
         "outcome": "empty", "error": None},
        {"argv": ["query", "bad"], "exit_code": 1, "latency_ms": 10,
         "outcome": "error", "error": "ValueError: bad"},
        {"argv": ["context", "x"], "exit_code": 0, "latency_ms": 10,
         "outcome": "ok", "error": None},
    ]
    agg = tel._aggregate_cli_rows(rows)
    assert agg["error_count"] == 1, agg
    assert agg["error_rate"] == 0.25, agg
    # the raw fact is still reported, honestly named
    assert agg["nonzero_exit_rate"] == 0.75, agg
    assert agg["exit_codes"] == {1: 3, 0: 1}, agg


def test_cli_rows_without_an_outcome_are_classified_from_their_exit_code():
    rows = [
        {"argv": ["grep", "zzz"], "exit_code": 1, "latency_ms": 10, "error": None},
        {"argv": ["sync"], "exit_code": 2, "latency_ms": 10, "error": None},
    ]
    agg = tel._aggregate_cli_rows(rows)
    assert agg["by_outcome"]["empty"] == 1, agg
    assert agg["by_outcome"]["error"] == 1, agg


# ---- folded from test_bsd_r1_telemetry_eval.py: Regressions for ch-bsd r1 findings in plan-9 (telemetry) and plan-7 (eval). 

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "eval" / "production" / "longmemeval"))
import run as lme  # noqa: E402  (after the path insert above; the fold had hoisted it, bug-482)


def _log(tmp_path, rows):
    root = tmp_path / ".refmatrix"
    root.mkdir(exist_ok=True)
    (root / telemetry.CLI_LOG_NAME).write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n")
    return root


def _rec(argv, *, out_bytes=100, ts="2026-09-16T10:00:00", source="hook"):
    return {"ts": ts, "argv": argv, "cwd": "/x", "exit_code": 0,
            "latency_ms": 10, "error": None, "pid": 1, "source": source,
            "out_bytes": out_bytes, "out_tokens_est": out_bytes // 4}


# ── #b-7: the budget must count PROMPTS, not every hook event ──────────────

def test_hook_budget_ignores_windows_with_no_prompt(tmp_path):
    """75% of real hook rows are `focus hook --event tool-pre` pairs fired by a
    single tool call. A window with no prompt in it is not a prompt."""
    root = _log(tmp_path, [
        _rec(["focus", "hook", "--event", "tool-pre"], ts="2026-09-16T10:00:00"),
        _rec(["focus", "hook", "--event", "tool"], ts="2026-09-16T10:00:01"),
        _rec(["scan-prompt", "a real prompt"], out_bytes=2000,
             ts="2026-09-16T10:00:30"),
        _rec(["memory", "recall"], out_bytes=3000, ts="2026-09-16T10:00:31"),
    ])
    s = telemetry.summarize_context(root, window_s=5)
    hb = s["hook_budget"]
    assert hb["windows"] == 1, "the tool-pre/tool pair is not a prompt"
    assert hb["max_bytes"] == 5000


def test_hook_budget_names_the_population_it_counted(tmp_path):
    root = _log(tmp_path, [_rec(["scan-prompt", "q"], out_bytes=10)])
    hb = telemetry.summarize_context(root, window_s=5)["hook_budget"]
    assert "scan-prompt" in hb["grouping"], hb["grouping"]
    assert hb["anchored_on"], hb


def test_a_log_of_only_tool_hooks_reports_zero_prompt_windows(tmp_path):
    root = _log(tmp_path, [
        _rec(["focus", "hook", "--event", "tool"], ts=f"2026-09-16T10:0{i}:00")
        for i in range(5)])
    hb = telemetry.summarize_context(root, window_s=5)["hook_budget"]
    assert hb["windows"] == 0
    assert hb["p50_bytes"] == 0


# ── #b-6: depth must reach every method, or not be claimed ─────────────────

@pytest.mark.parametrize("method",
                         sorted(set(lme.METHODS) - lme.DEPTH_UNCONTROLLED))
def test_every_method_carries_the_depth_it_is_labelled_with(method):
    """`scan`/`scan-nocontent` ignored k while the table printed depth=50 and
    REPORT.md's next step is 're-run at --depth 200'."""
    small = lme.METHODS[method].argv("a query", k=7)
    big = lme.METHODS[method].argv("a query", k=700)
    assert small != big, f"{method} ignores depth entirely: {small}"

    # The knob differs per surface (`--max-entities` for context, `-k` for
    # recall, `--max-tokens` for scan-prompt), so assert the invariant that
    # holds for all of them: the depth-bearing number scales with k.
    def _nums(argv):
        return [int(x) for x in argv if str(x).isdigit()]

    lo, hi = _nums(small), _nums(big)
    assert lo and hi, f"{method} carries no numeric depth: {small}"
    assert max(hi) > max(lo), f"{method} depth does not scale: {lo} -> {hi}"


@pytest.mark.parametrize("method", sorted(lme.DEPTH_UNCONTROLLED))
def test_a_depth_uncontrolled_surface_records_null_depth(method):
    """ch-bsd r2 #b-6-r2: --max-tokens is inert in JSON mode, so `scan` has no
    depth knob this harness can turn. It must not be LABELLED with one."""
    questions = [{"question_id": "q0", "question_type": "multi-session",
                  "question": "q"}]
    s = lme.score({"q0": ["g"]}, questions, {"q0": ["g"]}, {"q0": ["g"]},
                  ks=[1], mode="union", depth=None)
    assert s["_meta"]["depth"] is None


# ── #s-13: a dead surface must not look like an empty one in the ARTIFACT ──

def test_failures_are_counted_into_meta_not_just_printed_to_stderr(tmp_path):
    """run.py prints `! {method} {qid}: {exc}` to stderr and returns [].
    `_meta` carried only mode/depth/ceiling/retrieve_s/n_questions, so a surface
    that failed on all 120 questions produced recall 0.000 and no reader of the
    committed JSON could tell (ch-bsd r1 #s-13)."""
    questions = [{"question_id": f"q{i}", "question_type": "multi-session",
                  "question": "q"} for i in range(4)]
    qrels = {q["question_id"]: ["g"] for q in questions}
    hs = {q["question_id"]: ["g"] for q in questions}
    rankings = {"q0": ["g"], "q1": [], "q2": [], "q3": ["g"]}
    s = lme.score(rankings, questions, qrels, hs, ks=[1], mode="union",
                  failed=["q1", "q2"])
    assert s["_meta"]["n_failed"] == 2
    assert sorted(s["_meta"]["failed_ids"]) == ["q1", "q2"]


def test_meta_reports_zero_failures_when_every_surface_answered():
    questions = [{"question_id": "q0", "question_type": "multi-session",
                  "question": "q"}]
    s = lme.score({"q0": ["g"]}, questions, {"q0": ["g"]}, {"q0": ["g"]},
                  ks=[1], mode="union", failed=[])
    assert s["_meta"]["n_failed"] == 0


def test_rank_all_reports_which_questions_failed():
    """The caller must be able to distinguish 'found nothing' from 'blew up'."""
    calls = {"n": 0}

    class _M:
        @staticmethod
        def argv(q, *, k):
            return ["context", q, "--format", "json"]

    def boom(argv, rmx, root, warnings=None):
        calls["n"] += 1
        raise RuntimeError("surface is dead")

    import run as _run
    orig_json, orig_methods = _run._rmx_json, _run.METHODS
    _run._rmx_json = boom
    _run.METHODS = {"fake": _M()}
    try:
        rankings, failed, rerank = _run.rank_all(
            "fake", [{"question_id": "q0", "question": "x"}],
            rmx="rmx", root=Path("/tmp"), depth=5, workers=1)
    finally:
        _run._rmx_json, _run.METHODS = orig_json, orig_methods
    assert rankings == {"q0": []}
    assert failed == ["q0"]
    assert rerank is None   # not a rerank surface: no n_reranked to report


def test_rank_all_counts_reranked_answers_and_keeps_the_skip_warning():
    """bug-303: a `--rerank` answer that fell back to the dense order is not a rerank answer.

    The rerank leg says so twice: the rows lack `reranked`, and stderr carries
    `# rmx: warning: rerank skipped: …; hits unreranked`. run.py discarded both, so a skipped
    rerank scored as a reranked one (bsd-t06 r1 #b-1, 2026-11-24)."""
    skip = "rerank skipped: shared worker unavailable; hits unreranked"
    answers = {
        "q0": ([{"name": "s1", "reranked": True}, {"name": "s2", "reranked": True}], []),
        "q1": ([{"name": "s2"}, {"name": "s1"}], [skip]),
        "q2": ([{"name": "s3"}], [skip]),
    }

    class _M:
        rerank = True

        @staticmethod
        def argv(q, *, k):
            return ["memory", "recall", q, "--json", "-k", str(k), "--rerank"]

    def fake(argv, rmx, root, warnings=None):
        rows, ws = answers[argv[2]]
        if warnings is not None:
            warnings.extend(ws)
        return rows

    import run as _run
    orig_json, orig_methods = _run._rmx_json, _run.METHODS
    _run._rmx_json = fake
    _run.METHODS = {"fake-rr": _M()}
    try:
        rankings, failed, rerank = _run.rank_all(
            "fake-rr", [{"question_id": q, "question": q} for q in answers],
            rmx="rmx", root=Path("/tmp"), depth=5, workers=1)
    finally:
        _run._rmx_json, _run.METHODS = orig_json, orig_methods
    assert failed == []
    assert rankings["q1"] == ["s2", "s1"]
    assert rerank["n_reranked"] == 1
    assert rerank["n_rerank_skipped"] == 2
    assert sorted(rerank["unreranked_ids"]) == ["q1", "q2"]
    assert rerank["rerank_warnings"] == {skip: 2}


def test_rmx_json_keeps_the_stderr_warning_beside_a_list_payload(tmp_path):
    """`memory recall --json` prints a bare list and says a skipped rerank only on stderr,
    exit 0 (bug-303). A stand-in `rmx` executable is the process boundary."""
    import run as _run
    fake = tmp_path / "rmx"
    fake.write_text("#!/bin/sh\n"
                    "echo '# rmx: warning: rerank skipped: probe gave up; hits unreranked' >&2\n"
                    "echo 'not a warning line' >&2\n"
                    "echo '[{\"name\": \"s1\"}]'\n")
    fake.chmod(0o755)
    ws: list[str] = []
    payload = _run._rmx_json(["memory", "recall", "q", "--json"], str(fake), tmp_path,
                             warnings=ws)
    assert payload == [{"name": "s1"}]
    assert ws == ["rerank skipped: probe gave up; hits unreranked"]
    assert _run.payload_reranked(payload) is False
    assert _run.payload_reranked([{"name": "s1", "reranked": True}]) is True


# ---- task 33.2 R12 (AC-12, D10; Q287 = a, Q288 = a) ---------------------------------------------

@pytest.mark.parametrize("kind", ["scan", "context"])
def test_query_log_keeps_no_prompt_text(kind):
    """A `scan` row's `body` was the raw UserPromptSubmit prompt (5.8 MiB of `query.log`, prompt
    text kept). It is written as null with `body_sha256` and `body_len`; every other kind keeps
    its body (two `rmx telemetry` reports read it). Through the generated scan-prompt command as
    Claude Code runs it, and `rmx context` for the kept body."""
    import hashlib
    import os
    from tests import task21_1_support as h
    root = Path(os.environ["REFMATRIX_ROOT"])
    prompt = "please refactor the zebraquokka parser before lunch"
    if kind == "scan":
        cmd = h.generated_cmd(root, "UserPromptSubmit", "scan-prompt")
        env_in = {"session_id": "r332scan01", "prompt": prompt,
                  "hook_event_name": "UserPromptSubmit", "cwd": str(root.parent),
                  "transcript_path": ""}
        r = h.run_hook_bytes(cmd, root=root, envelope=env_in, timeout=180, RMX_RERANK="0")
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-1500:]
    else:
        r = h.run_rmx(["context", "zebraquokka parser"], root=root, timeout=180)
        assert r.returncode == 0, r.stdout + r.stderr
    raw = (root / tel.LOG_NAME).read_text(encoding="utf-8")
    rows = [json.loads(ln) for ln in raw.splitlines() if ln.strip()]
    mine = [x for x in rows if x.get("kind") == kind]
    assert mine, f"no {kind} row in query.log: {rows}"
    row = mine[-1]
    if kind == "context":
        assert row.get("body") == "zebraquokka parser", f"the context row lost its body: {row}"
        return
    assert "zebraquokka" not in raw, f"prompt text in query.log: {row}"
    assert row.get("body") is None, row
    assert row.get("body_len") == len(prompt) or row.get("body_len") == len(prompt.encode()), row
    assert len(str(row.get("body_sha256") or "")) == 64, row
    assert row["body_sha256"] in (hashlib.sha256(prompt.encode()).hexdigest(),
                                  hashlib.sha256(prompt[:200].encode()).hexdigest()), row
