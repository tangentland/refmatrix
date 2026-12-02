import json, collections, sys, re
path, split = sys.argv[1], int(sys.argv[2])
ent = collections.Counter(); lk = collections.Counter(); lkb = collections.Counter()
def shape(n):
    return re.sub(r'[0-9a-f]{8,}', '<hex>', n)[:60]
with open(path, "rb") as f:
    f.seek(split)
    for line in f:
        try: r = json.loads(line)
        except Exception: continue
        op = r.get("op")
        if op == "entity": ent[(r.get("kind"), shape(r.get("name") or ""))] += 1
        elif op in ("link", "unlink"):
            lk[(op, r.get("linkage"), r.get("e_kind"), shape(r.get("e") or ""))] += 1; lkb[shape(r.get("e") or "")] += len(line)
print("top entity-event shapes:", ent.most_common(8))
print("top link-event source shapes (by bytes):", [(k, v) for k, v in lkb.most_common(8)])
tot = sum(lkb.values()); top5 = sum(v for _, v in lkb.most_common(5)); print("link/unlink bytes top-5 share:", round(100*top5/tot, 1), "% of", tot)
