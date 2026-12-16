# -*- coding: utf-8 -*-
"""把 panelGameView.prefab 的「牌局回顾」子树同步进 drh8.fire（场景内嵌 prefab 副本），并清理旧子树孤儿对象。"""
import json, os

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
FIRE = os.path.join(ROOT, "assets/Scenes/drh8.fire")
PREFAB_UUID = "1c485fb2-99c7-499b-a5e1-395955406b76"


def find_child(d, idx, name):
    for c in d[idx].get("_children", []) or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


p = json.load(open(PREFAB, encoding="utf-8"))
f = json.load(open(FIRE, encoding="utf-8"))

p_review = find_child(p, 1, "牌局回顾")
assert p_review is not None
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
fire_review = find_child(f, fire_panel, "牌局回顾")
assert fire_review is not None

# ---- 收集 prefab 子树内可达对象 ----
PREFAB_ROOT_ID = 1
PREFAB_ASSET_ID = 0
seen = set()
stack = [p_review]
while stack:
    i = stack.pop()
    if i in seen or i in (0, 1) or i < 0 or i >= len(p):
        continue
    seen.add(i)
    obj = p[i]
    def scan(o, is_root_obj=False):
        if isinstance(o, dict):
            if "__id__" in o:
                tid = o["__id__"]
                if not (is_root_obj and o is p[i].get("_parent")):
                    if tid not in (0, 1) and tid not in seen:
                        stack.append(tid)
                return
            for k, v in o.items():
                if k == "_parent":
                    continue
                scan(v)
        elif isinstance(o, list):
            for v in o:
                scan(v)
    scan(obj)

order = sorted(seen)
offset = len(f)
idmap = {old: offset + n for n, old in enumerate(order)}
new_objs = []
for old in order:
    o = json.loads(json.dumps(p[old]))
    def remap(x, parent_key=None):
        if isinstance(x, dict):
            if "__id__" in x and len(x) == 1:
                tid = x["__id__"]
                if tid in idmap:
                    x["__id__"] = idmap[tid]
                elif tid == PREFAB_ROOT_ID:
                    x["__id__"] = fire_panel
                elif tid == PREFAB_ASSET_ID:
                    x.clear()
                    x["__uuid__"] = PREFAB_UUID
                return
            for k, v in list(x.items()):
                remap(v, k)
        elif isinstance(x, list):
            for idx, v in enumerate(x):
                remap(v, parent_key)
    remap(o)
    if old == p_review:
        o["_parent"] = {"__id__": fire_panel}
    if o.get("__type__") == "cc.PrefabInfo":
        o["root"] = {"__id__": fire_panel}
        o["asset"] = {"__uuid__": PREFAB_UUID}
        o["sync"] = False
    new_objs.append(o)

f.extend(new_objs)
new_review_id = idmap[p_review]

# 替换 fire panel 的子节点引用
kids = f[fire_panel]["_children"]
replaced = False
for idx, c in enumerate(kids):
    if c["__id__"] == fire_review:
        kids[idx] = {"__id__": new_review_id}
        replaced = True
        break
assert replaced

# ---- GC 孤儿对象 + 全量重映射 ----
def collect_reachable(arr, starts):
    vis = set()
    st = list(starts)
    while st:
        i = st.pop()
        if i in vis or i < 0 or i >= len(arr):
            continue
        vis.add(i)
        def scan(o):
            if isinstance(o, dict):
                if "__id__" in o and len(o) == 1:
                    tid = o["__id__"]
                    if tid not in vis:
                        st.append(tid)
                    return
                for v in o.values():
                    scan(v)
            elif isinstance(o, list):
                for v in o:
                    scan(v)
        scan(arr[i])
    return vis

keep = collect_reachable(f, [0, 1])
keep_sorted = sorted(keep)
remap_ids = {old: n for n, old in enumerate(keep_sorted)}
out = []
for old in keep_sorted:
    o = f[old]
    def remap2(x):
        if isinstance(x, dict):
            if "__id__" in x and len(x) == 1:
                x["__id__"] = remap_ids[x["__id__"]]
                return
            for v in x.values():
                remap2(v)
        elif isinstance(x, list):
            for v in x:
                remap2(v)
    remap2(o)
    out.append(o)

json.dump(out, open(FIRE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("synced review subtree:", len(seen), "objects; fire", len(f), "->", len(out))
print("new review root idx", remap_ids[idmap[p_review]])