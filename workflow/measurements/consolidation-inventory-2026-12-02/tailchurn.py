import json, collections, sys
path, split = sys.argv[1], int(sys.argv[2])
edge_ops = collections.defaultdict(list)
ent = collections.Counter(); ent_content = {}; ent_same = 0; ent_total = 0
with open(path, "rb") as f:
    f.seek(split)
    for line in f:
        try: r = json.loads(line)
        except Exception: continue
        op = r.get("op")
        if op in ("link", "unlink"):
            edge_ops[(r.get("linkage"), r.get("c"), r.get("e"), r.get("partition"))].append(op)
        elif op == "entity":
            k = (r.get("partition"), r.get("kind"), r.get("name")); ent[k] += 1; ent_total += 1
            sig = (r.get("path"), r.get("tldr"), json.dumps(r.get("meta"), sort_keys=True))
            if ent_content.get(k) == sig: ent_same += 1
            ent_content[k] = sig
n_link = sum(ops.count("link") for ops in edge_ops.values()); n_unlink = sum(ops.count("unlink") for ops in edge_ops.values())
# net: edge ends present if last op is link
cancelled = sum(min(ops.count("link"), ops.count("unlink")) for ops in edge_ops.values())
print("edges touched", len(edge_ops), "link events", n_link, "unlink events", n_unlink, "link/unlink pairs that cancel", cancelled)
print("edges whose last op is link:", sum(1 for ops in edge_ops.values() if ops[-1]=="link"), " last op unlink:", sum(1 for ops in edge_ops.values() if ops[-1]=="unlink"))
print("edges touched >=3 times:", sum(1 for ops in edge_ops.values() if len(ops)>=3), "max touches", max(len(o) for o in edge_ops.values()))
print("entity events", ent_total, "distinct entities", len(ent), "events identical to the previous event of the same entity", ent_same)
kinds = collections.Counter(k[1] for k in ent); print("distinct entities by kind", dict(kinds))
top = ent.most_common(3); print("max events per entity:", [c for _, c in top])
