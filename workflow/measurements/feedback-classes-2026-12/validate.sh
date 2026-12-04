#!/opt/local/bin/bash
# 26.10 D6 step 2 on copies: flat and marked legs with the draft map placed on the copy.
set -u
R=/private/tmp/claude-501/d26wpmql5sb
C=/Volumes/littlebig/refmatrix-draft-2610
PY=/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python
export HOME=$R/home PYTHONPATH=$C/src
cd $R
echo "== clone head: $(git -C $C rev-parse HEAD)"
echo "== live copy MEMORY.md (as copied)"; $PY work/measure.py mem/MEMORY.md
for leg in flat-nomap flat marked; do
  rm -rf legs/$leg; mkdir -p legs; cp -Rp mem legs/$leg
  M=legs/$leg
  [ $leg != flat-nomap ] && $PY work/gen.py --memory > $M/reference/reference_feedback_classes.md
  echo; echo "######## leg $leg"
  if [ $leg = marked ]; then
    echo '{"layout": 1}' > $M/.memory-layout
    $PY - "$M" <<'PY'
import sys, time
from pathlib import Path
from refmatrix.store import Store
from refmatrix import memory_index as mi
st = Store(Path("refmatrix/.refmatrix"), partition="refmatrix", read_only=True)
# Resolve the partition id first: graph_from_store reads store._partition_id, which a fresh
# Store leaves None (every memory-row query then returns nothing; the daemon binds it).
print("partition id", st.partition_id)
g = mi.graph_from_store(st)
print("graph: ids", len(g["ids"]), "subjects", len(g["subjects"]), "successors", len(g["successors"]), "no_line", len(g["no_line"]), "skipped_edges", g["skipped_edges"])
n = mi.write(Path(sys.argv[1]), graph=g, out=sys.stdout)
print("write returned", n)
PY
    echo "write exit $?"
  else
    $PY -m refmatrix.memory_index $M; echo "write exit $?"
  fi
  echo "-- measure"; $PY work/measure.py $M/MEMORY.md
  echo "-- --check"; $PY -m refmatrix.memory_index $M --check; echo "check exit $?"
  echo "-- --check-reach"; $PY -m refmatrix.memory_index $M --check-reach --root $R/refmatrix/.refmatrix; echo "check-reach exit $?"
  echo "-- second write idempotent?"; cp $M/MEMORY.md $R/legs/$leg.first.md
  if [ $leg = marked ]; then echo "(marked: --check above is the idempotence read)"; else $PY -m refmatrix.memory_index $M 2>$R/legs/$leg.second.err; cmp $M/MEMORY.md $R/legs/$leg.first.md && echo "byte-identical"; fi
done

echo; echo "######## the ranking leg on the marked copy"
$PY - legs/marked <<'PY2'
import json, sys
from pathlib import Path
from refmatrix import memory_index as mi
m = Path(sys.argv[1])
snap = json.loads((m / mi.SCORES_SIDECAR).read_text())
print("snapshot successors:", len(snap.get("successors") or {}))
cc = mi.check_classes(m, mi._render_graph(m))
print("ranking:", cc.ranking, "findings:", cc.findings)
PY2
echo "-- planted: lean_process_reset moved above one_process_path_cut_queue on a second copy"
rm -rf legs/planted; cp -Rp legs/marked legs/planted
$PY - legs/planted/reference/reference_feedback_classes.md <<'PY2'
import sys
from pathlib import Path
p = Path(sys.argv[1]); ls = p.read_text().splitlines()
a = ls.index("- [[feedback_one_process_path_cut_queue]]"); b = ls.index("- [[feedback_lean_process_reset]]")
ls[a], ls[b] = ls[b], ls[a]; p.write_text("\n".join(ls) + "\n")
PY2
$PY -m refmatrix.memory_index legs/planted --check; echo "planted check exit $?"
