"""How much of a tail survives a fold (item 2): distinct keys per op class after the rebuild's
own collapse rules (link/unlink last-ts-wins per edge key; entity per (partition, kind, name);
memory_content per name; track per path). An in-order replay pays per EVENT; a fold seeded
with the checkpoint pays per surviving KEY. Reads a tail file cut by tailcut.py.

perf-checkpoint (L455), 2026-12-02. Usage: tailfold.py <tail.jsonl>
"""
import collections
import json
import sys

events = collections.Counter()
link_keys, ent_keys, mem_keys, track_keys, other = {}, set(), set(), set(), collections.Counter()
for line in open(sys.argv[1], encoding="utf-8"):
    ev = json.loads(line)
    op = ev.get("op")
    events[op] += 1
    part = ev.get("partition")
    if op in ("link", "unlink"):
        k = (part, ev["linkage"], ev.get("c_kind"), ev["c"], ev["e_kind"], ev["e"])
        prev = link_keys.get(k)
        if prev is None or ev.get("ts", 0) >= prev[0]:
            link_keys[k] = (ev.get("ts", 0), op)
    elif op == "entity":
        ent_keys.add((part, ev["kind"], ev["name"]))
    elif op == "memory_content":
        mem_keys.add((part, ev["name"]))
    elif op in ("track", "untrack"):
        track_keys.add((part, ev["path"]))
    else:
        other[op] += 1
final = collections.Counter(v[1] for v in link_keys.values())
print(json.dumps({"events": sum(events.values()),
                  "edge_events": events["link"] + events["unlink"],
                  "edge_keys": len(link_keys), "edge_keys_final_link": final["link"],
                  "edge_keys_final_unlink": final["unlink"],
                  "entity_events": events["entity"], "entity_keys": len(ent_keys),
                  "memory_keys": len(mem_keys), "track_keys": len(track_keys),
                  "other_events": dict(other)}))
