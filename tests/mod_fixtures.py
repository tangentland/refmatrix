"""Task 24.5 R13: the recorded host bodies the mod's TypeScript tests answer `$.http.fetch` and
`$.process.run` with, under `mod/tests/fixtures/`.

The bodies are recorded from a REAL host by the suites that own it (`tests/test_verb_host_http.py`
for the store's socket and `rmx verb run`, `tests/test_hub_http.py` for the hub's), and each suite
checks its committed fixture against a fresh recording, so a host change cannot leave the TS tests
on a stale body. This module is the one place that normalises a recording (volatile fields and the
sandbox's temp paths) and renders and compares a fixture file.

A fixture is a TypeScript module, `export const <NAME> = <json>`: the kit refuses a dynamic import
and a test file reads no disk of its own (red-245, probed on 2.1.333), so a static import of a `.ts`
module is the one way a test reads it. A recorder that finds the committed file different prints
the fresh text whole, so the committed file is the recording, never a hand edit.
"""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "mod" / "tests" / "fixtures"

# Fields whose value changes from one recording to the next (a pid, a clock reading, a version,
# a hash that moves with every verb change). The key is kept and its value replaced, so a TS test
# still sees the field and the shape; the hashes and the version are filled in by the test from
# the generated `VERB_HASHES` / `SCHEMA_HASH`, which is what a host on the mod's build answers.
VOLATILE = {
    "pid": "<pid>",
    "started_at": "<ts>",
    "started_epoch": "<epoch>",
    "stopped_at": "<ts>",
    "stopped_epoch": "<epoch>",
    "heartbeat_age_s": "<age>",
    "version": "<version>",
    "verb_schema_hash": "<hash>",
    "verb_hashes": "<verb_hashes>",
    "verb_count": "<count>",
    "job_id": "<job_id>",
    "python": "<python>",
    "code_path": "<code_path>",
    "dev_tree": "<dev_tree>",
    "dev_reason": "<dev_reason>",
    "rmx_bin": "<rmx_bin>",
    "rmx_bin_source": "<rmx_bin_source>",
    "http_socket_bytes": "<bytes>",
    "elapsed_ms": "<ms>",
    "took_ms": "<ms>",
    "ms": "<ms>",
}
# a float or int field named like a duration or a clock reading
_TIMING = re.compile(r"(_ms|_s|_at|_epoch|_age|_ts)$")


def normalise(obj, subs: "dict[str, str]"):
    """A recording with every `subs` path replaced by its placeholder (longest first) and every
    VOLATILE / timing value replaced. Lists keep their order: an order change is a host change."""
    order = sorted(subs.items(), key=lambda kv: -len(kv[0]))

    def text(s: str) -> str:
        for real, ph in order:
            s = s.replace(real, ph)
        return s

    def walk(v, key: "str | None" = None):
        if key is not None and key in VOLATILE and v is not None:
            return VOLATILE[key]
        if key is not None and _TIMING.search(key) and isinstance(v, (int, float)) \
                and not isinstance(v, bool):
            return "<num>"
        if isinstance(v, dict):
            return {k: walk(x, k) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, str):
            return text(v)
        return v

    return walk(obj)


def render(const: str, recorder: str, data: dict) -> str:
    """The fixture module's text: a header naming the recorder, one exported JSON constant."""
    body = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
    return (f"// RECORDED by {recorder} from a real host (task 24.5 R13); do not edit: a host\n"
            f"// change fails that test, which prints the fresh text to commit here.\n"
            f"export const {const} = {body}\n")


def committed(name: str) -> str:
    path = FIXTURES / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


def mismatch(fresh: str, committed_text: str, name: str) -> "str | None":
    """None when the committed fixture is the fresh recording; else a unified diff, then the
    fresh text whole between markers (what to commit as `mod/tests/fixtures/<name>`)."""
    if fresh == committed_text:
        return None
    diff = "".join(difflib.unified_diff(committed_text.splitlines(True), fresh.splitlines(True),
                                        f"committed {name}", f"fresh {name}", n=1))
    return (f"mod/tests/fixtures/{name} is not what the host answers now:\n{diff[:4000]}\n"
            f"----- BEGIN FRESH {name} -----\n{fresh}----- END FRESH {name} -----")


def one_byte_edit(text: str) -> str:
    """The guard's planted must-fail case: the committed text with one byte of its body changed."""
    at = text.rfind('"', 0, max(1, len(text) - 3))
    if at <= 0:
        return text + " "
    ch = text[at - 1]
    return text[:at - 1] + ("x" if ch != "x" else "y") + text[at:]
