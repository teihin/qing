# -*- coding: utf-8 -*-
"""把 panelGameView.prefab 的「系统设置/芒果提示/带入窗口」子树同步进 drh8.fire（场景内嵌副本）。"""
import json, os, sys
ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
FIRE = os.path.join(ROOT, "assets/Scenes/drh8.fire")
PREFAB_UUID = "1c485fb2-99c7-499b-a5e1-395955406b76"
ROOTS = ["系统设置", "芒果提示", "带入窗口"]


def find_child(d, idx, name):
    for c in d[idx].get("_children", []) or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


p = json.load(open(PREFAB, encoding="utf-8"))
f = json.load(open(FIRE, encoding="utf-8"))
fire_panel = None
for c in f[1]["_children"]:
    if f[c["__id__"]].get("_name") == "Canvas":
        canvas = c["__id__"]
        for cc_ in f[canvas]["_children"]:
            if f[cc_["__id__"]].get("_name") == "Normal":
                normal = cc_["__id__"]
                for ccc in f[normal]["_children"]:
                    if f[ccc["__id__"]].get("_name") == "panelGameView":
                        fire_panel = ccc["__id__"]
assert fire_panel is not None


def sync_one(name):
    global f
    p_root = find_child(p, 1, name)
    assert p_root is not None, name
    f_root = find_child(f, fire_panel, name)
    assert f_root is not None, (name, "missing in fire")
    seen = set(); stack = [p_root]
    while stack:
        i = stack.pop()
        if i in seen or i in (0, 1) or i < 0 or i >= len(p): continue
        seen.add(i); obj = p[i]
        def scan(o, is_root_obj=False):
            if isinstance(o, dict):
                if "__id__" in o:
                    tid = o["__id__"]
                    if not (is_root_obj and o is p[i].get("_parent")):
                        if tid not in (0, 1) and tid not in seen: stack.append(tid)
                    return
                for k, v in o.items():
                    if k == "_parent": continue
                    scan(v)
            elif isinstance(o, list):
                for v in o: scan(v)
        scan(obj)
    order = sorted(seen); offset = len(f)
    idmap = {old: offset + n for n, old in enumerate(order)}
    new_objs = []
    for old in order:
        o = json.loads(json.dumps(p[old]))
        def remap(x):
            if isinstance(x, dict):
                if "__id__" in x and len(x) == 1:
                    tid = x["__id__"]
                    if tid in idmap: x["__id__"] = idmap[tid]
                    elif tid == 1: x["__id__"] = fire_panel
                    elif tid == 0:
                        x.clear(); x["__uuid__"] = PREFAB_UUID
                    return
                for v in list(x.values()): remap(v)
            elif isinstance(x, list):
                for v in x: remap(v)
        remap(o)
        if old == p_root: o["_parent"] = {"__id__": fire_panel}
        if o.get("__type__") == "cc.PrefabInfo":
            o["root"] = {"__id__": fire_panel}; o["asset"] = {"__uuid__": PREFAB_UUID}; o["sync"] = False
        new_objs.append(o)
    f.extend(new_objs); new_id = idmap[p_root]
    kids = f[fire_panel]["_children"]; ok = False
    for idx, c in enumerate(kids):
        if c["__id__"] == f_root:
            kids[idx] = {"__id__": new_id}; ok = True; break
    assert ok
    print("synced", name, len(seen), "objects ->", new_id)


for r in ROOTS: sync_one(r)

def collect_reachable(arr, starts):
    vis = set(); st = list(starts)
    while st:
        i = st.pop()
        if i in vis or i < 0 or i >= len(arr): continue
        vis.add(i)
        def scan(o):
            if isinstance(o, dict):
                if "__id__" in o and len(o) == 1:
                    tid = o["__id__"]
                    if tid not in vis: st.append(tid)
                    return
                for v in o.values(): scan(v)
            elif isinstance(o, list):
                for v in o: scan(v)
        scan(arr[i])
    return vis

keep = collect_reachable(f, [0, 1]); ks = sorted(keep)
rid = {old: n for n, old in enumerate(ks)}
out = []
for old in ks:
    o = f[old]
    def remap2(x):
        if isinstance(x, dict):
            if "__id__" in x and len(x) == 1:
                x["__id__"] = rid[x["__id__"]]; return
            for v in x.values(): remap2(v)
        elif isinstance(x, list):
            for v in x: remap2(v)
    remap2(o); out.append(o)
json.dump(out, open(FIRE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("fire", len(f), "->", len(out))
