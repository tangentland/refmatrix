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
g = mi.graph_from_store(st)
print("graph: successors", len(g["successors"]), "no_line", len(g["no_line"]))
n = mi.write(Path(sys.argv[1]), graph=g, out=sys.stdout)
print("write returned", n)
PY
    echo "write exit $?"
  else
    $PY -m refmatrix.memory_index $M; echo "write exit $?"
  fi
  echo "-- measure"; $PY work/measure.py $M/MEMORY.md
  echo "-- --check"; $PY -m refmatrix.memory_index $M --check; echo "check exit $?"
  echo "-- --check-reach"; $PY -m refmatrix.memory_index $M --check-reach --root $R/refmatrix; echo "check-reach exit $?"
  echo "-- second write idempotent?"; cp $M/MEMORY.md $R/legs/$leg.first.md
  if [ $leg = marked ]; then echo "(marked: --check above is the idempotence read)"; else $PY -m refmatrix.memory_index $M 2>$R/legs/$leg.second.err; cmp $M/MEMORY.md $R/legs/$leg.first.md && echo "byte-identical"; fi
done
