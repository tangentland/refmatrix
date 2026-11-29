"""The S0b scorer: discovery calls scored against the per-prompt injection (task 31.5 `#s0b`,
`#ac-1-1`, `#ac-1-2`; POP row SC, L297 (1)).

Every input is synthetic: a hand-built capture (the R0.2 record shape `telemetry._write_capture`
writes), a hand-built Claude Code transcript (`hook_success` attachments, main-loop tool calls,
`compact_boundary`), a PRIMER file, `recall-events.jsonl` `held_out` rows and a labels file. No
real transcript or capture is read or committed (`feedback_no_raw_prompts_in_public_repo`).
`tests/fixtures/injection_score/` holds the main fixture as written by `_main_fixture` (pinned by
`test_the_committed_fixture_is_the_builder_output`, so the two cannot drift).

The summary file is the contract I1.i's review verb reads (L338, I1.i Q1 = a):
`test_the_summary_format_is_pinned` fixes its keys.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "score-injection-blocks.py"
FIXTURE = REPO / "tests" / "fixtures" / "injection_score"
PROJECT = "/proj/demo"
CANARIES = ("CANARYPROMPT7f3", "CANARYCMD7f3", "CANARYBLOCK7f3", "canarypath7f3")


def _load():
    spec = importlib.util.spec_from_file_location("score_injection_blocks", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------------------------
# The synthetic fixture builder: the record shapes the real writers produce, nothing else.


def blk(kind, state, names=(), text=None):
    """One capture block as `telemetry.capture_block` writes it."""
    stores_text = state in ("delivered", "dropped_bytes", "dropped_tokens")
    if stores_text and text is None:
        text = "\n".join(f"  {n}" for n in names) + "\n"
    if not stores_text:
        text = None
    return {"kind": kind, "state": state,
            "bytes": len(text.encode()) if text is not None else None,
            "sha256": hashlib.sha256(text.encode()).hexdigest() if text is not None else None,
            "names": list(names), "dedup_rows": 0, "text": text}


def hit(name, state="delivered", rank=1):
    """One `recall_hit` block as `telemetry.capture_hit` writes it (no body text)."""
    return {"kind": "recall_hit", "state": state, "name": name, "rank": rank,
            "mtype": "project", "scope": "project", "hook_bytes": 40,
            "body_bytes": 200 if state == "delivered" else None,
            "body_sha256": "0" * 64 if state == "delivered" else None, "names": [name]}


def _ts(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


class Fx:
    """A session's capture records and transcript, built prompt by prompt."""

    def __init__(self, session="sess-0001", version="0.87.0"):
        self.session, self.version = session, version
        self.cap: list[dict] = []
        self.tx: list[dict] = []
        self.events: list[dict] = []
        self.t = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
        self.n = 0
        self.q = 0
        self.uid = 0

    def _tick(self, s=1.0):
        self.t += timedelta(seconds=s)
        return self.t

    def _u(self):
        self.uid += 1
        return f"u{self.session[-4:]}-{self.uid:05d}"

    def _record(self, channel, blocks, *, at, payload):
        self.q += 1
        qid = f"q-{self.session[-4:]}-{self.q:04d}"
        rec = {"v": 1, "ts": _ts(at), "rmx_version": self.version, "channel": channel,
               "invocation": "hook", "session": self.session, "query_id": qid,
               "prompt_sha256": "1" * 64, "prompt_chars": 10, "budget_bytes": 9500,
               "max_tokens": 2000,
               "payload_sha256": hashlib.sha256(payload.encode()).hexdigest(),
               "payload_bytes": len(payload.encode()), "capture_mode": "names",
               "capture_ms": 0.4, "capture_built": 0, "pruned": [], "composite_error": None,
               "stm_error": None, "blocks": [{"i": i, **b} for i, b in enumerate(blocks)]}
        self.cap.append(rec)
        return qid

    def _hook(self, command, stdout, tool_use_id, at):
        self.tx.append({"parentUuid": None, "isSidechain": False, "type": "attachment",
                        "uuid": self._u(), "timestamp": _ts(at), "sessionId": self.session,
                        "cwd": PROJECT,
                        "attachment": {"type": "hook_success", "hookName": "UserPromptSubmit",
                                       "toolUseID": tool_use_id,
                                       "hookEvent": "UserPromptSubmit", "content": stdout,
                                       "stdout": stdout, "stderr": "", "exitCode": 0,
                                       "command": command, "durationMs": 300,
                                       "hookKinds": ["command"]}})

    def prompt(self, text, scan=None, recall=None, held=(), record=True, hook=True):
        """A hook-fired prompt: the scan-prompt and recall capture records (`record`), their
        `hook_success` attachments (`hook`), then the user prompt. `held` names U1-withheld
        items (a `held_out` row on the recall call's query id)."""
        at = self._tick(5)
        tid = f"hook-{self.session[-4:]}-{self.n:04d}"
        qids = {}
        for channel, blocks, cmd in (("scan_prompt", scan, "rmx scan-prompt --hook"),
                                     ("prompt_recall", recall, "rmx memory recall --hook")):
            if blocks is None:
                continue
            payload = "".join((b.get("text") or "") for b in blocks
                              if b["state"] == "delivered" and b["kind"] != "recall_hit")
            if channel == "prompt_recall":
                payload = "".join(f"- {b['name']}\n" for b in blocks
                                  if b["state"] in ("delivered", "delivered_hook_only"))
            if record:
                qids[channel] = self._record(channel, blocks, at=at, payload=payload)
            if hook:
                self._hook(cmd, payload, tid, at + timedelta(milliseconds=400))
        for name in held:
            self.events.append({"stage": "held_out", "query_id": qids["prompt_recall"],
                                "session": self.session, "channel": "prompt_recall",
                                "name": name, "path": None, "arm": "held_out"})
        self.tx.append({"parentUuid": None, "isSidechain": False, "type": "user",
                        "uuid": self._u(), "timestamp": _ts(self._tick(1)),
                        "sessionId": self.session, "cwd": PROJECT, "promptId": f"p{self.n}",
                        "message": {"role": "user", "content": text}})
        self.n += 1
        return qids

    def call(self, tool, inp, output="", sidechain=False, cid=None):
        cid = cid or f"toolu_{self.session[-4:]}_{self.uid + 1:05d}"
        self.tx.append({"parentUuid": None, "isSidechain": sidechain, "type": "assistant",
                        "uuid": self._u(), "timestamp": _ts(self._tick(1)),
                        "sessionId": self.session, "cwd": PROJECT,
                        "message": {"role": "assistant", "content": [
                            {"type": "tool_use", "id": cid, "name": tool, "input": inp}]}})
        self.tx.append({"parentUuid": None, "isSidechain": sidechain, "type": "user",
                        "uuid": self._u(), "timestamp": _ts(self._tick(1)),
                        "sessionId": self.session, "cwd": PROJECT,
                        "message": {"role": "user", "content": [
                            {"type": "tool_result", "tool_use_id": cid, "content": output}]}})
        return cid

    def say(self, text):
        self.tx.append({"parentUuid": None, "isSidechain": False, "type": "assistant",
                        "uuid": self._u(), "timestamp": _ts(self._tick(1)),
                        "sessionId": self.session, "cwd": PROJECT,
                        "message": {"role": "assistant",
                                    "content": [{"type": "text", "text": text}]}})

    def compact(self):
        self.tx.append({"parentUuid": None, "isSidechain": False, "type": "system",
                        "subtype": "compact_boundary", "uuid": self._u(),
                        "timestamp": _ts(self._tick(1)), "sessionId": self.session,
                        "content": "Conversation compacted"})


def _jsonl(path: Path, rows) -> Path:
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return path


def write_inputs(d: Path, *fxs: Fx, primer="", labels=()) -> dict:
    d.mkdir(parents=True, exist_ok=True)
    cap = _jsonl(d / "capture-20261101.jsonl", [r for f in fxs for r in f.cap])
    txs = [_jsonl(d / f"{f.session}.jsonl", f.tx) for f in fxs]
    ev = _jsonl(d / "recall-events.jsonl", [e for f in fxs for e in f.events])
    pr = d / "PRIMER.md"
    pr.write_text(primer)
    lab = _jsonl(d / "labels.jsonl", labels)
    return {"capture": [cap], "transcript": txs, "events": [ev], "primer": pr, "labels": [lab]}


def argv(inp: dict, out: Path, *extra) -> list:
    a = ["--project-root", PROJECT, "--out", str(out), "--primer", str(inp["primer"])]
    for c in inp["capture"]:
        a += ["--capture", str(c)]
    for t in inp["transcript"]:
        a += ["--transcript", str(t)]
    for e in inp["events"]:
        a += ["--events", str(e)]
    for lab in inp.get("labels", ()):
        a += ["--labels", str(lab)]
    return a + list(extra)


def run(tmp_path: Path, inp: dict, *extra, name="out"):
    """The scorer through its entry point (`main(argv)`); returns (summary, calls by tool use
    id, stdout)."""
    mod = _load()
    out = tmp_path / name
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main(argv(inp, out, *extra))
    assert rc == 0, buf.getvalue()
    summary = json.loads((out / "summary.json").read_text())
    calls = {}
    for line in (out / "calls.jsonl").read_text().splitlines():
        r = json.loads(line)
        calls[r["tool_use_id"]] = r
    return summary, calls, buf.getvalue()


# ---------------------------------------------------------------------------------------------
# The main fixture: one call per class of `#r0b-3-table` and per exclusion of `#r0b-2-rules`.

SYM = "=== context for `delivered_fn` ===\n  src/pkg/delivered_mod.py:10 CANARYBLOCK7f3\n"
CONTENT = "# refmatrix content matches for prompt\n  src/pkg/content_doc.md:3\n"


def _main_fixture() -> Fx:
    f = Fx()
    f.prompt("please look at src/pkg/named_in_prompt.py CANARYPROMPT7f3 thanks",
             scan=[blk("symbol_named", "delivered", ["delivered_fn", "src/pkg/delivered_mod.py"],
                       SYM),
                   blk("content", "delivered",
                       ["src/pkg/content_doc.md", "src/pkg/found_mod.py"], CONTENT),
                   blk("symbol_other", "dropped_bytes", ["dropped_fn"]),
                   blk("symbol_other", "not_built", ["notbuilt_fn"]),
                   blk("composite", "suppressed_unchanged", []),
                   blk("marker", "delivered", [], "# [truncated by --max-tokens]\n")],
             recall=[hit("memory_note_a")], held=["held_item_x"])
    f.call("Grep", {"pattern": "delivered_fn"}, cid="c_ignored")
    f.call("Grep", {"pattern": "otherThing", "path": "src/pkg/delivered_mod.py"},
           cid="c_followed_search")
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/content_doc.md"}, cid="c_followed_fetch")
    f.call("Bash", {"command": "grep -rl helper_util src/ CANARYCMD7f3"},
           output="src/pkg/found_mod.py\n", cid="c_primer_only")
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/found_mod.py"}, cid="c_self_found")
    f.call("Grep", {"pattern": "dropped_fn"}, cid="c_avoidable")
    f.call("Grep", {"pattern": "notbuilt_fn"}, cid="c_avoidable_unverified")
    f.call("Grep", {"pattern": "missing_thing", "path": "src/pkg/canarypath7f3.py"},
           cid="c_nowhere")
    f.call("Grep", {"pattern": "held_item_x"}, cid="c_held_out")
    f.call("Grep", {"pattern": "some plain words"}, cid="c_unscorable")
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/edit_me.py"}, cid="c_required")
    f.call("Edit", {"file_path": f"{PROJECT}/src/pkg/edit_me.py", "old_string": "a",
                    "new_string": "b"}, cid="c_edit")
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/named_in_prompt.py"}, cid="c_prompt_named")
    f.call("Read", {"file_path": "/elsewhere/outside_mod.py"}, cid="c_out_of_project")
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/side_mod.py"}, sidechain=True,
           cid="c_sidechain")
    f.call("Bash", {"command": "git status"}, cid="c_not_discovery")
    f.say("the memory_note_a memory says to check delivered_fn")
    return f


PRIMER = "# refmatrix primer\nhelper_util(12) mentions:12\n"

EXPECTED_CLASSES = {
    "c_ignored": "ignored",
    "c_followed_search": "followed",
    "c_followed_fetch": "followed",
    "c_primer_only": "uncovered",
    "c_self_found": "self_found",
    "c_avoidable": "avoidable",
    "c_avoidable_unverified": "avoidable_unverified",
    "c_nowhere": "uncovered",
    "c_held_out": "held_out",
    "c_unscorable": "unscorable",
    "c_required": "required",
    "c_prompt_named": "prompt_named",
    "c_out_of_project": "out_of_project",
}


def _main_inputs(d: Path, labels=()) -> dict:
    return write_inputs(d, _main_fixture(), primer=PRIMER, labels=labels)


def test_the_committed_fixture_is_the_builder_output(tmp_path):
    built = _main_inputs(tmp_path / "in")
    for p in [*built["capture"], *built["transcript"], *built["events"], built["primer"]]:
        assert (FIXTURE / p.name).read_bytes() == p.read_bytes(), p.name


def test_each_class_is_assigned_by_its_rule(tmp_path):
    summary, calls, _ = run(tmp_path, _main_inputs(tmp_path / "in"))
    got = {cid: calls[cid]["class"] for cid in EXPECTED_CLASSES}
    assert got == EXPECTED_CLASSES
    assert calls["c_primer_only"]["uncovered"] == "primer_only"
    assert calls["c_nowhere"]["uncovered"] == "nowhere"
    assert calls["c_followed_fetch"]["kinds"] == ["content"]
    assert calls["c_followed_search"]["kinds"] == ["symbol_named"]
    assert calls["c_ignored"]["kinds"] == ["symbol_named"]
    assert calls["c_avoidable"]["kinds"] == ["symbol_other"]
    assert "c_sidechain" not in calls and "c_not_discovery" not in calls
    assert summary["calls"]["sidechain_skipped"] == 1
    assert summary["calls"]["by_class"] == {
        "self_found": 1, "followed": 2, "ignored": 1, "held_out": 1, "avoidable": 1,
        "avoidable_unverified": 1, "uncovered": 2, "unscorable": 1, "required": 1,
        "prompt_named": 1, "out_of_project": 1}
    assert summary["primer"]["primer_only"] == 1 and summary["primer"]["nowhere"] == 1
    # the share of classified calls only the PRIMER could have served: 1 of 9
    assert summary["primer"]["classified"] == 9
    assert summary["primer"]["primer_only_share"] == pytest.approx(1 / 9)
    assert summary["primer"]["nowhere_targets"] == 2      # missing_thing and the path


def test_the_cli_runs_on_the_committed_fixture(tmp_path):
    """The script as a user runs it: a subprocess on the committed fixture files."""
    out = tmp_path / "cli-out"
    inp = {"capture": [FIXTURE / "capture-20261101.jsonl"],
           "transcript": [FIXTURE / "sess-0001.jsonl"],
           "events": [FIXTURE / "recall-events.jsonl"], "primer": FIXTURE / "PRIMER.md"}
    r = subprocess.run([sys.executable, str(SCRIPT), *argv(inp, out)], capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    s = json.loads((out / "summary.json").read_text())
    assert s["calls"]["by_class"]["followed"] == 2
    assert "followed=2" in r.stdout


def test_delivered_outranks_dropped_and_lag_is_counted(tmp_path):
    f = Fx()
    f.prompt("first", scan=[blk("symbol_named", "delivered", ["lag_fn"]),
                            blk("content", "delivered", ["docs/lag_doc.md"])])
    f.prompt("second", scan=[blk("content", "delivered", ["docs/other.md"])])
    f.prompt("third", scan=[blk("symbol_named", "dropped_bytes", ["lag_fn"]),
                            blk("content", "dropped_tokens", ["docs/lag_doc.md"])])
    f.call("Grep", {"pattern": "lag_fn"}, cid="c_name")
    f.call("Read", {"file_path": f"{PROJECT}/docs/lag_doc.md"}, cid="c_path")
    _, calls, _ = run(tmp_path, write_inputs(tmp_path / "in", f))
    assert (calls["c_name"]["class"], calls["c_name"]["lag"]) == ("ignored", 2)
    assert (calls["c_path"]["class"], calls["c_path"]["lag"]) == ("followed", 2)


def test_a_compact_boundary_ends_the_injections_a_call_is_scored_against(tmp_path):
    f = Fx()
    f.prompt("first", scan=[blk("content", "delivered", ["docs/before.md"])])
    f.compact()
    f.prompt("second", scan=[blk("content", "delivered", ["docs/after.md"])])
    f.call("Read", {"file_path": f"{PROJECT}/docs/before.md"}, cid="c_before")
    f.call("Read", {"file_path": f"{PROJECT}/docs/after.md"}, cid="c_after")
    s, calls, _ = run(tmp_path, write_inputs(tmp_path / "in", f))
    assert calls["c_before"]["class"] == "uncovered"
    assert calls["c_after"]["class"] == "followed"
    assert s["window"]["segments"] == 2


def _lagged(n_between: int) -> Fx:
    f = Fx()
    f.prompt("p0", scan=[blk("content", "delivered", ["docs/far.md"])])
    for i in range(n_between):
        f.prompt(f"p{i + 1}", scan=[blk("content", "delivered", [f"docs/n{i}.md"])])
    f.call("Read", {"file_path": f"{PROJECT}/docs/far.md"}, cid="c_far")
    return f


def test_lag_7_and_over_feeds_no_rate(tmp_path):
    # the same followed call at lag 6 is a candidate of the rate; at lag 7 it is reported only
    f6 = _lagged(6)
    pid6 = None
    s6, calls6, _ = run(tmp_path, write_inputs(tmp_path / "in6", f6), name="o6")
    assert (calls6["c_far"]["class"], calls6["c_far"]["lag"]) == ("followed", 6)
    pid6 = calls6["c_far"]["pairs"]["content"]
    lab6 = write_inputs(tmp_path / "in6b", f6, labels=[{"pair": pid6, "label": "CAUSED"}])
    s6, _, _ = run(tmp_path, lab6, name="o6b")
    assert s6["kinds"]["content"]["use"]["uses"] == 1
    assert s6["kinds"]["content"]["use"]["by_lag"] == {"0": 0, "1-3": 0, "4-6": 1, "7+": 0}

    f7 = _lagged(7)
    _, calls7, _ = run(tmp_path, write_inputs(tmp_path / "in7", f7), name="o7")
    assert (calls7["c_far"]["class"], calls7["c_far"]["lag"]) == ("followed", 7)
    pid7 = calls7["c_far"]["pairs"]["content"]
    lab7 = write_inputs(tmp_path / "in7b", f7, labels=[{"pair": pid7, "label": "CAUSED"}])
    s7, _, _ = run(tmp_path, lab7, name="o7b")
    use = s7["kinds"]["content"]["use"]
    assert use["uses"] == 0 and use["u"] == 0.0
    assert use["by_lag"] == {"0": 0, "1-3": 0, "4-6": 0, "7+": 1}
    assert s7["calls"]["lag_bands"]["7+"] == 1


def test_a_target_in_two_kinds_is_a_candidate_for_both_and_counted_once_as_overlap(tmp_path):
    f = Fx()
    f.prompt("p", scan=[blk("symbol_named", "delivered", ["shared_name"]),
                        blk("content", "delivered", ["shared_name", "docs/x.md"])])
    f.call("Grep", {"pattern": "shared_name"}, cid="c_shared")
    f.call("Grep", {"pattern": "shared_name", "path": "docs/x.md"}, cid="c_shared2")
    s, calls, _ = run(tmp_path, write_inputs(tmp_path / "in", f))
    assert calls["c_shared"]["class"] == "ignored"
    assert calls["c_shared"]["kinds"] == ["content", "symbol_named"]
    assert set(calls["c_shared"]["pairs"]) == {"content", "symbol_named"}
    assert s["calls"]["overlap"] == 2
    assert s["kinds"]["content"]["overlap"] == 2
    assert s["kinds"]["symbol_named"]["overlap"] == 2
    assert s["calls"]["by_class"]["ignored"] == 2     # each call once, not once per kind


def test_plain_words_heredocs_and_shell_variables_are_not_targets(tmp_path):
    f = Fx()
    f.prompt("p", scan=[blk("content", "delivered",
                            ["implementation", "heredoc_ident_zz", "commit_ident_zz"],
                            "implementation heredoc_ident_zz commit_ident_zz\n")])
    f.call("Grep", {"pattern": "implementation"}, cid="c_plain")
    f.call("Bash", {"command": "grep -f - <<'EOF'\nheredoc_ident_zz\nEOF"}, cid="c_heredoc")
    f.call("Bash", {"command": 'cat "$FILE_PATH"'}, cid="c_var")
    f.call("Bash", {"command": "rg -n '(foo|bar)+' $DIR"}, cid="c_regex")
    f.call("Bash", {"command": 'git commit -m "$(cat <<\'EOF\'\ncommit_ident_zz\nEOF\n)"'},
           cid="c_commit")
    _, calls, _ = run(tmp_path, write_inputs(tmp_path / "in", f))
    for cid in ("c_plain", "c_heredoc", "c_var", "c_regex"):
        assert calls[cid]["class"] == "unscorable", cid
    assert "c_commit" not in calls      # a commit is no discovery call; its body is no target


def test_a_read_before_an_edit_is_required_not_ignored(tmp_path):
    f = Fx()
    f.prompt("p", scan=[blk("content", "delivered", ["src/pkg/edit_me.py"])])
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/edit_me.py"}, cid="c_read")
    f.call("Write", {"file_path": f"{PROJECT}/src/pkg/edit_me.py", "content": "x"}, cid="c_w")
    f.prompt("q", scan=[blk("content", "delivered", ["src/pkg/edit_me.py"])])
    f.call("Read", {"file_path": f"{PROJECT}/src/pkg/edit_me.py"}, cid="c_read_only")
    _, calls, _ = run(tmp_path, write_inputs(tmp_path / "in", f))
    assert calls["c_read"]["class"] == "required"
    assert calls["c_read_only"]["class"] == "followed"   # no edit in its own turn


def test_unjoined_records_are_counted_in_both_directions(tmp_path):
    f = Fx()
    f.prompt("before the capture", scan=[blk("content", "delivered", ["docs/z.md"])],
             record=False)
    f.call("Read", {"file_path": f"{PROJECT}/docs/z.md"}, cid="c_pre")
    f.call("Grep", {"pattern": "nowhere_fn"}, cid="c_pre2")
    f.prompt("joined", scan=[blk("content", "delivered", ["docs/a.md"])])
    f.prompt("no hook", scan=[blk("content", "delivered", ["docs/b.md"])], hook=False)
    f.prompt("no record", scan=[blk("content", "delivered", ["docs/c.md"])], record=False)
    f.prompt("no record either", recall=[hit("note_z")], record=False)
    s, calls, out = run(tmp_path, write_inputs(tmp_path / "in", f))
    # a call on a prompt with no capture record is in no rate and not `uncovered`: its
    # injection is unknown (R0b.6: regimes before the capture are descriptive only)
    assert calls["c_pre"]["class"] == "no_capture" and calls["c_pre2"]["class"] == "no_capture"
    assert s["primer"]["classified"] == 0 and s["primer"]["uncovered"] == 0
    pre = s["regimes"]["no-capture"]
    assert (pre["prompts"], pre["discovery"]) == (3, 2)      # three prompts had no record
    assert pre["delivered_share"] == pytest.approx(0.5)   # docs/z.md was in the hook stdout
    j = s["join"]
    assert (j["records"], j["joined"], j["records_unjoined"]) == (2, 1, 1)
    assert (j["hooks"], j["hooks_unjoined"]) == (4, 3)
    # a hook before the first capture record is unjoined, and said apart (the capture's start)
    assert j["hooks_before_capture"] == 1
    assert j["joined_by_text"] == 1
    assert "records_unjoined=1" in out and "hooks_unjoined=3" in out
    assert "before_capture=1" in out


def test_each_discovery_call_of_a_bash_line_is_its_own_candidate(tmp_path):
    """Found on the read-only real-data smoke run (SA-1): two greps in one Bash line shared one
    tool use id, so they got ONE pair id and the ignored count halved."""
    f = Fx()
    f.prompt("p", scan=[blk("symbol_named", "delivered", ["alpha_fn", "beta_fn"])])
    f.call("Bash", {"command": "grep -rn alpha_fn src; grep -rn beta_fn src"}, cid="c_two")
    s, _, _ = run(tmp_path, write_inputs(tmp_path / "in", f))
    cand = [json.loads(x) for x in (tmp_path / "out" / "candidates.jsonl").read_text()
            .splitlines()]
    assert len({c["pair"] for c in cand if c["class"] == "ignored"}) == 2
    assert s["ignored"]["candidates"] == 2
    rows = [json.loads(x) for x in (tmp_path / "out" / "calls.jsonl").read_text().splitlines()]
    assert [(r["tool_use_id"], r["sub"], r["class"]) for r in rows] == [
        ("c_two", 0, "ignored"), ("c_two", 1, "ignored")]


def test_the_report_holds_counts_only(tmp_path):
    inp = _main_inputs(tmp_path / "in")
    raw = b"".join(p.read_bytes() for p in [*inp["capture"], *inp["transcript"]])
    for c in CANARIES:
        assert c.encode() in raw, c          # the canary is in the inputs
    _, _, out = run(tmp_path, inp)
    files = sorted((tmp_path / "out").rglob("*"))
    assert files
    for c in CANARIES:
        assert c not in out, c
        for p in files:
            assert c not in p.read_text(), (c, p.name)
    # no input text at all: no delivered name, no path the fixture holds
    for word in ("delivered_fn", "content_doc", "missing_thing", "helper_util", "/elsewhere"):
        assert word not in out
        for p in files:
            assert word not in p.read_text(), (word, p.name)
    # --show-missed lists the `nowhere` targets on the terminal and in no file
    _, _, shown = run(tmp_path, inp, "--show-missed", name="out2")
    assert "missing_thing" in shown and "canarypath7f3" in shown
    for p in (tmp_path / "out2").rglob("*"):
        assert "missing_thing" not in p.read_text()


def test_a_stale_or_answer_absent_ignored_call_moves_to_uncovered(tmp_path):
    """`#r0b-4-labels`: `stale` and `answer-absent` are injection defects, not the agent's; the
    moved call is split by the PRIMER like any other `uncovered` call."""
    f = Fx()
    f.prompt("p", scan=[blk("symbol_named", "delivered", ["stale_fn", "kept_fn"])])
    f.call("Grep", {"pattern": "stale_fn"}, cid="c_stale")
    f.call("Grep", {"pattern": "kept_fn"}, cid="c_kept")
    _, calls, _ = run(tmp_path, write_inputs(tmp_path / "in", f, primer="stale_fn(3)\n"),
                      name="o1")
    labels = [{"pair": calls["c_stale"]["pairs"]["symbol_named"], "label": "stale"},
              {"pair": calls["c_kept"]["pairs"]["symbol_named"], "label": "re-verified"}]
    s, moved, _ = run(tmp_path, write_inputs(tmp_path / "in2", f, primer="stale_fn(3)\n",
                                             labels=labels), name="o2")
    assert (moved["c_stale"]["class"], moved["c_stale"]["uncovered"]) == ("uncovered",
                                                                        "primer_only")
    assert moved["c_kept"]["class"] == "ignored"
    assert s["ignored"]["moved_to_uncovered"] == 1
    assert s["ignored"]["by_label"] == {"re-verified": 1, "stale": 1}
    assert s["primer"]["primer_only"] == 1


def _git_repo(d: Path) -> Path:
    d.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(d)], check=True, timeout=60)
    return d


def test_a_tracked_output_dir_is_refused(tmp_path, capsys):
    mod = _load()
    inp = _main_inputs(tmp_path / "in")
    repo = _git_repo(tmp_path / "repo")
    rc = mod.main(argv(inp, repo / "scores"))
    assert rc == 2
    assert "git would track" in capsys.readouterr().err
    assert not (repo / "scores").exists()
    # an ignored directory inside the same repository is accepted
    (repo / ".gitignore").write_text("scores-ignored/\n")
    assert mod.main(argv(inp, repo / "scores-ignored")) == 0


def test_an_output_dir_under_a_store_root_is_refused(tmp_path, capsys):
    mod = _load()
    inp = _main_inputs(tmp_path / "in")
    proj = tmp_path / "proj"
    (proj / ".refmatrix").mkdir(parents=True)
    rc = mod.main(argv(inp, proj / "deep" / "scores"))
    assert rc == 2
    assert "store root" in capsys.readouterr().err
    assert not (proj / "deep").exists()
    assert mod.main(argv(inp, tmp_path / "elsewhere" / "scores")) == 0


def test_a_sampled_kind_weights_its_labels(tmp_path):
    f = Fx()
    for i in range(300):
        f.prompt(f"p{i}", scan=[blk("content", "delivered", [f"docs/d{i}.md"])])
        f.call("Read", {"file_path": f"{PROJECT}/docs/d{i}.md"}, cid=f"c{i}")
    inp = write_inputs(tmp_path / "in", f)
    _, calls, _ = run(tmp_path, inp, name="o1")
    cand = [json.loads(x) for x in (tmp_path / "o1" / "candidates.jsonl").read_text()
            .splitlines()]
    content = [c for c in cand if c["kind"] == "content" and c["class"] == "followed"]
    assert len(content) == 300
    sampled = [c for c in content if c["sampled"]]
    assert len(sampled) == 150
    # the draw is the seed's: the same inputs draw the same 150
    _, _, _ = run(tmp_path, inp, name="o2")
    again = [json.loads(x) for x in (tmp_path / "o2" / "candidates.jsonl").read_text()
             .splitlines()]
    assert {c["pair"] for c in again if c["sampled"]} == {c["pair"] for c in sampled}
    labels = [{"pair": c["pair"], "label": "CAUSED" if k < 30 else "UNRELATED"}
              for k, c in enumerate(sampled)]
    inp2 = write_inputs(tmp_path / "in2", f, labels=labels)
    s, _, out = run(tmp_path, inp2, name="o3")
    use = s["kinds"]["content"]["use"]
    assert use["candidates"] == 300 and use["labelled"] == 150
    assert use["fraction"] == pytest.approx(0.5)
    assert use["uses"] == pytest.approx(60.0)            # 30 labelled uses / 0.5
    assert use["u"] == pytest.approx(60 / 300)
    assert "fraction=0.500" in out


def _wilson(k, n, z=1.959964):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _rates_fixture() -> tuple[Fx, dict]:
    """Ten prompts, hand-countable. content: delivered on 9 (dropped on p8, so a rate over all
    prompts is not the rate over delivered ones), a CAUSED use at lag 0 on p0 and
    an INFORMED at lag 2 (p3's delivery read on p5), a lag-7 CAUSED use that feeds no rate;
    symbol_other: dropped (with text) on 4 prompts, 1 avoidable; composite: delivered on 2,
    the second a repeat; recall: delivered on 3."""
    f = Fx()
    for i in range(10):
        scan = [blk("content", "dropped_bytes" if i == 8 else "delivered", [f"docs/c{i}.md"],
                    "same content\n" if i in (6, 7) else None)]
        if i < 4:
            scan.append(blk("symbol_other", "dropped_tokens", [f"other_fn{i}"]))
        if i in (1, 2):
            scan.append(blk("composite", "delivered", ["comp_a", "comp_b"], "composite x\n"))
        recall = [hit(f"note_{i}")] if i < 3 else None
        f.prompt(f"p{i}", scan=scan, recall=recall)
        if i == 0:
            f.call("Read", {"file_path": f"{PROJECT}/docs/c0.md"}, cid="u_lag0")
        if i == 2:
            f.call("Grep", {"pattern": "other_fn1"}, cid="a_1")
        if i == 5:
            f.call("Read", {"file_path": f"{PROJECT}/docs/c3.md"}, cid="u_lag2")
        if i == 9:
            f.call("Read", {"file_path": f"{PROJECT}/docs/c1.md"}, cid="u_lag8")
    return f, {}


def test_per_kind_rates_on_the_fixture(tmp_path):
    f, _ = _rates_fixture()
    _, calls, _ = run(tmp_path, write_inputs(tmp_path / "in0", f), name="o0")
    labels = [{"pair": calls["u_lag0"]["pairs"]["content"], "label": "CAUSED"},
              {"pair": calls["u_lag2"]["pairs"]["content"], "label": "INFORMED"},
              {"pair": calls["u_lag8"]["pairs"]["content"], "label": "CAUSED"}]
    s, _, out = run(tmp_path, write_inputs(tmp_path / "in", f, labels=labels))
    c = s["kinds"]["content"]
    assert c["prompts"]["delivered"] == 9 and c["prompts"]["produced"] == 10
    assert c["prompts"]["nx"] == 1
    assert c["use"]["uses"] == 2                       # lag 0 and lag 2; lag 8 feeds no rate
    assert c["use"]["u"] == pytest.approx(2 / 9)       # over delivered prompts, not all 10
    assert c["use"]["wilson"] == pytest.approx(list(_wilson(2, 9)), abs=1e-4)
    assert c["use"]["by_lag"] == {"0": 1, "1-3": 1, "4-6": 0, "7+": 1}
    assert c["repetition"]["delivered_blocks"] == 9 and c["repetition"]["repeated"] == 1
    assert c["band"]["band"] == "insufficient" and c["band"]["row"] == 1
    o = s["kinds"]["symbol_other"]
    assert o["prompts"]["dropped"] == {"dropped_bytes": 0, "dropped_tokens": 4, "not_built": 0}
    assert o["prompts"]["nx"] == 4 and o["prompts"]["delivered"] == 0
    assert o["avoidable"]["prompts"] == 1 and o["avoidable"]["a"] == pytest.approx(0.25)
    assert o["avoidable"]["wilson"] == pytest.approx(list(_wilson(1, 4)), abs=1e-4)
    comp = s["kinds"]["composite"]
    assert comp["prompts"]["delivered"] == 2
    assert comp["repetition"]["repeated"] == 1 and comp["repetition"]["signature_repeated"] == 1
    r = s["kinds"]["recall"]
    assert r["prompts"]["delivered"] == 3
    assert r["bytes"]["delivered"]["median"] == 240
    assert c["ignored"]["prompts"] == 0 and c["ignored"]["rate"] == 0.0
    assert set(s["kinds"]) == {"symbol_named", "content", "symbol_other", "composite", "recall"}
    for kind in s["kinds"].values():
        for row in ("bytes", "prompts", "repetition", "use", "ignored", "avoidable", "overlap",
                    "band"):
            assert row in kind
    # uncovered is per call, by target kind, not per block (`#r1-1-table`)
    assert s["primer"]["uncovered_by_target"] == {"path": 0, "identifier": 0}
    assert "content" in out and "insufficient" in out


def test_band_assignment_follows_the_intervals():
    mod = _load()
    b = mod.band
    # row 1: under 80 delivered prompts
    assert b(nd=79, uses=0, nx=0, avoid=0)["row"] == 1
    # row 2: U upper under 5%; nx under 40
    assert b(nd=200, uses=1, nx=10, avoid=5)["band"] == "cut"
    # row 3: the useful part was dropped
    assert b(nd=200, uses=1, nx=100, avoid=30)["band"] == "cut-was-the-cap"
    # row 4: A crosses 5% on 40+ drops
    r4 = b(nd=200, uses=1, nx=60, avoid=3)
    assert (r4["row"], r4["band"]) == (4, "ambiguous")
    # row 5 measured, row 6 keep
    assert b(nd=400, uses=40, nx=0, avoid=0)["band"] == "shrink"
    assert b(nd=400, uses=40, nx=0, avoid=0)["shrink"] == "measured"
    assert b(nd=200, uses=80, nx=0, avoid=0)["band"] == "keep"
    # row 7: the point estimate is under 5% while U crosses it
    r7 = b(nd=100, uses=4, nx=0, avoid=0)
    assert 4 / 100 < 0.05 and (r7["row"], r7["band"]) == (7, "ambiguous")
    # row 2 until the not_built calls are added to `a` (L297 (3))
    assert b(nd=400, uses=2, nx=30, avoid=0)["band"] == "cut"
    ru = b(nd=400, uses=2, nx=30, avoid=0, nx_unverified=30, avoid_unverified=10)
    assert (ru["row"], ru["band"]) == (4, "ambiguous")
    assert b(nd=400, uses=2, nx=30, avoid=0, nx_unverified=5, avoid_unverified=0)["row"] == 2


def _spec_row(nd, uses, nx, avoid):
    """`#r1-2-table` read straight from the spec, on the test's own Wilson."""
    if nd < 80:
        return 1
    ulo, uhi = _wilson(uses, nd)
    if uhi < 0.05:
        if nx < 40:
            return 2
        alo, ahi = _wilson(avoid, nx)
        if ahi < 0.05:
            return 2
        return 3 if alo >= 0.05 else 4
    if ulo >= 0.05 and uhi <= 0.15:
        return 5
    if ulo > 0.15:
        return 6
    return 7


def test_every_count_gets_exactly_one_band():
    mod = _load()
    for nd in (80, 160, 400):
        for uses in range(0, nd + 1, 1 if nd < 400 else 3):
            for nx in (0, 39, 40, 120):
                for avoid in range(0, nx + 1, max(1, nx // 20)):
                    rows = mod.band_rows(nd=nd, uses=uses, nx=nx, avoid=avoid)
                    assert len(rows) == 1, (nd, uses, nx, avoid, rows)
                    assert mod.band(nd=nd, uses=uses, nx=nx, avoid=avoid)["row"] == \
                        _spec_row(nd, uses, nx, avoid), (nd, uses, nx, avoid)
    # `#r1-2-reach`: what each size can read
    def reach(nd):
        rows = {u: mod.band(nd=nd, uses=u, nx=0, avoid=0)["row"] for u in range(nd + 1)}
        return ([u for u, r in rows.items() if r == 2], [u for u, r in rows.items() if r == 5],
                min(u for u, r in rows.items() if r == 6))
    assert reach(80) == ([0], [], 19)
    assert reach(160) == ([0, 1, 2], [14, 15], 33)
    cut, shrink, keep = reach(400)
    assert (cut, shrink[0], shrink[-1], keep) == (list(range(12)), 29, 46, 74)


SUMMARY_KEYS = {
    "format", "v", "generated_by", "inputs", "join", "window", "calls", "primer", "kinds",
    "ignored", "labels", "regimes", "constants"}
PRIMER_KEYS = {"classified", "uncovered", "primer_only", "nowhere", "primer_only_share",
               "nowhere_targets", "uncovered_by_target", "primer_file"}
KIND_KEYS = {"bytes", "prompts", "repetition", "use", "ignored", "avoidable", "overlap", "band"}


def test_the_summary_format_is_pinned(tmp_path):
    """L338: I1.i's review verb reads this file and never runs the scorer. A change to these
    keys is a change to that contract: bump `v` and amend I1.i in the same commit."""
    s, _, _ = run(tmp_path, _main_inputs(tmp_path / "in"))
    assert s["format"] == "rmx-injection-score-summary" and s["v"] == 1
    assert set(s) == SUMMARY_KEYS
    assert set(s["primer"]) == PRIMER_KEYS
    assert set(s["join"]) == {"records", "records_in_scope", "records_other_channel", "joined",
                              "joined_by_text", "joined_by_time_only", "records_unjoined",
                              "hooks", "hooks_unjoined", "hooks_before_capture",
                              "malformed_lines", "join_rate"}
    assert set(s["window"]) == {"prompts", "prompts_joined", "sessions", "segments",
                                "segments_20plus"}
    for k in s["kinds"].values():
        assert set(k) == KIND_KEYS
    assert set(s["calls"]["by_class"]) <= set(_load().CLASSES)
    assert s["primer"]["primer_file"] is True
    doc = _load().__doc__
    assert "rmx-injection-score-summary" in doc and "primer_only_share" in doc
