#!/opt/local/bin/bash
# L373's marker check on a copy (draft-2610 #amend-marker): marker on the COPY, save-state's
# writes, the index write, the 26.1 guards. HOME is the scratch home; the store is a copy.
set -u
R2=/private/tmp/claude-501/mkei1cmrnt
C=/Volumes/littlebig/refmatrix-draft-2610
PY=/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python
M=$R2/home/.claude/projects/-private-tmp-claude-501-mkei1cmrnt-refmatrix/memory
SESSION=845fc540-dfba-468d-b6fc-cf4dc9292d60
export HOME=$R2/home PYTHONPATH=$C/src
cd $R2/refmatrix
echo "== clone head $(git -C $C rev-parse --short HEAD); launchd refmatrix labels before: $(launchctl list | grep -c refmatrix)"
echo "== flat (as copied): measure"; $PY $R2/work/measure.py $M/MEMORY.md | head -4
echo "-- flat --check"; $PY -m refmatrix.memory_index $M --check; echo "exit $?"
echo '{"layout": 1}' > $M/.memory-layout
$PY $R2/work/manifest.py $M $R2/work/m0-marker.json
echo; echo "== marker placed, before any write"
echo "-- --check"; $PY -m refmatrix.memory_index $M --check; echo "exit $?"
echo "-- bridge dry run (26.2 AC-3) on the catalog copy (in run-output-marker.txt it ran after both saves: the first attempt passed -p after the subcommand)"
$PY -m refmatrix.cli -p refmatrix ingest-gmd --as-memory --dry-run --store-snapshot $R2/refmatrix/.refmatrix/catalog.read.duckdb --path-map /Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory=$M $M; echo "exit $?"
echo; echo "== save-state 1 (rmx save-state --no-promote --no-sync, daemon down)"
$PY -m refmatrix.cli save-state --no-promote --no-sync -s $SESSION -m "marker check on a copy (draft-2610)"; echo "exit $?"
$PY $R2/work/manifest.py $M $R2/work/m1-save1.json
echo "-- measure"; $PY $R2/work/measure.py $M/MEMORY.md
echo "-- --check"; $PY -m refmatrix.memory_index $M --check; echo "exit $?"
echo; echo "== the daemon's graph (graph_from_store over the catalog copy), index write"
$PY - $M <<'PY'
import sys
from pathlib import Path
from refmatrix.store import Store
from refmatrix import memory_index as mi
st = Store(Path(".refmatrix"), partition="refmatrix", read_only=True)
print("partition id", st.partition_id)
g = mi.graph_from_store(st)
print("graph: ids", len(g["ids"]), "subjects", len(g["subjects"]), "successors",
      len(g["successors"]), "no_line", len(g["no_line"]), "skipped_edges", g["skipped_edges"])
print("write returned", mi.write(Path(sys.argv[1]), graph=g, out=sys.stdout))
cc = mi.check_classes(Path(sys.argv[1]), mi._render_graph(Path(sys.argv[1])))
print("check_classes ranking:", cc.ranking, "findings:", cc.findings)
PY
$PY $R2/work/manifest.py $M $R2/work/m2-graph.json
echo "-- measure"; $PY $R2/work/measure.py $M/MEMORY.md
echo "-- --check"; $PY -m refmatrix.memory_index $M --check; echo "exit $?"
echo "-- --check-reach"; $PY -m refmatrix.memory_index $M --check-reach --root $R2/refmatrix/.refmatrix; echo "exit $?"
echo; echo "== save-state 2 (the same session again: idempotence of the moves)"
$PY -m refmatrix.cli save-state --no-promote --no-sync -s $SESSION -m "marker check on a copy (draft-2610)"; echo "exit $?"
$PY $R2/work/manifest.py $M $R2/work/m3-save2.json
echo "-- --check"; $PY -m refmatrix.memory_index $M --check; echo "exit $?"
echo "-- measure"; $PY $R2/work/measure.py $M/MEMORY.md | head -4
echo "== the walk (26.1 AC-1/AC-2): skipped count"
$PY - $M <<'PY'
import sys
from pathlib import Path
from refmatrix import memory_layout as ml
from refmatrix import memory_index as mi
m = Path(sys.argv[1])
fs = list(ml.iter_memory_files(m))
print("memory files walked", len(fs), "organised", ml.is_organised(m))
print("savestates (newest first, 3):", [p.name for p in ml.iter_savestates(m)[:3]])
es = mi.collect(m); import collections
print("collect:", len(es), dict(collections.Counter(e.kind for e in es)))
ids = collections.Counter(e.id for e in es); print("duplicate ids:", [k for k, v in ids.items() if v > 1])
PY
echo "== launchd refmatrix labels after: $(launchctl list | grep -c refmatrix)"
