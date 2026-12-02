import json, sys, collections
path, split = sys.argv[1], int(sys.argv[2])
last = {}; same = diff = 0; first_seen = 0; unl_then_link_same = 0; unl_then_link_diff = 0; lastw_before_unlink = {}
with open(path, "rb") as f:
    f.seek(split)
    for line in f:
        try: r = json.loads(line)
        except Exception: continue
        op = r.get("op")
        if op not in ("link", "unlink"): continue
        k = (r.get("linkage"), r.get("c"), r.get("e"), r.get("partition"))
        if op == "link":
            w = r.get("weight")
            if k in last:
                if last[k] == w: same += 1
                else: diff += 1
            else: first_seen += 1
            last[k] = w
print("re-links of an edge already linked in the window: same weight", same, "different weight", diff, "first link of key", first_seen)
