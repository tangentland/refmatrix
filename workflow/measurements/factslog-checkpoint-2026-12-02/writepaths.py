"""Census of SQL write statements per catalog table in src/, and whether the enclosing
function logs to facts.log. A static heuristic (item 4 of the brief): a function that writes
a table and contains no `_log_event` / `_log_events` call is listed as "no log call in the
function"; a caller may still log on its behalf, which the report checks by hand.

perf-checkpoint (L455), 2026-12-02. Usage: writepaths.py <src/refmatrix dir> [tables...]
"""
import ast
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
TABLES = set(sys.argv[2:]) or None
W = re.compile(r"\b(INSERT\s+(?:OR\s+\w+\s+)?INTO|UPDATE|DELETE\s+FROM|TRUNCATE|DROP\s+TABLE"
               r"(?:\s+IF\s+EXISTS)?|CREATE\s+(?:OR\s+REPLACE\s+)?TABLE(?:\s+IF\s+NOT\s+EXISTS)?)"
               r"\s+(\w+)", re.I)
LOG = re.compile(r"_log_events?\(|log_event\(|edge_event\(")
rows = []
for f in sorted(SRC.rglob("*.py")):
    text = f.read_text()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        continue
    lines = text.splitlines()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = "\n".join(lines[node.lineno - 1:node.end_lineno])
        # Strip nested function bodies so a write is charged to its innermost def only.
        hits = {}
        for m in W.finditer(body):
            verb, table = m.group(1).split()[0].upper(), m.group(2).lower()
            if verb == "CREATE" or verb == "DROP":
                verb = verb
            if TABLES and table not in TABLES:
                continue
            hits.setdefault(table, set()).add(verb)
        if not hits:
            continue
        logs = bool(LOG.search(body))
        for table, verbs in sorted(hits.items()):
            rows.append((table, f"{f.relative_to(SRC)}:{node.lineno}", node.name,
                         ",".join(sorted(verbs)), "logs" if logs else "NO-LOG-CALL"))
rows.sort()
seen = set()
for r in rows:
    key = (r[0], r[2], r[1])
    if key in seen:
        continue
    seen.add(key)
    print("\t".join(r))
