"""TEMPORARY green-243 diagnostic; deleted in the next commit."""
import json, os, subprocess, time
from pathlib import Path
from tests.test_hub_http import *  # noqa
from tests.test_hub_http import _ok


def test_dbg_get_after_add(hub_main):
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory_add", {"name": "dbg1", "content": "dbg zzmark", "mtype": "feedback"}, session=S))
    t0 = time.time()
    seen = []
    for i in range(20):
        r = c.verb("rmx_memory", {"action": "get", "name": "dbg1", "scope": "global"}, session=S)
        seen.append((round(time.time() - t0, 2), r.json["result"]["memory"] is not None))
        if seen[-1][1]:
            break
        time.sleep(0.25)
    p = run_rmx(["memory", "get", "dbg1", "--scope", "global"], root=hub_main.home)
    env = {k: os.environ.get(k) for k in ("HOME", "RMX_HOME", "REFMATRIX_ROOT")}
    ls = sorted(os.listdir(hub_main.home))
    assert False, (seen, p.returncode, p.stdout, p.stderr, env, ls, str(hub_main.home))
