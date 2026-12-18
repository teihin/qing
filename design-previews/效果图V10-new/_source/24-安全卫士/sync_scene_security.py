# -*- coding: utf-8 -*-
"""把 panelGameView.prefab 的「安全卫士入口」「安全卫士」子树同步进 drh8.fire，并清理旧子树孤儿对象。"""
import json, os

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
FIRE = os.path.join(ROOT, "assets/Scenes/drh8.fire")
PREFAB_UUID = "1c485fb2-99c7-499b-a5e1-395955406b76"
PREFAB_ROOT_ID = 1
PREFAB_ASSET_ID = 0


def find_child(d, idx, name):
    for c in d[idx].get("_children", []) or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


def find_prefab_node(f):
    for c in f[1]["_children"]:
        if f[c["__id__"]].get("_name") == "Canvas":
            canvas = c["__id__"]
            for cc_ in f[canvas]["_children"]:
                if f[cc_["__id__"]].get("_name") == "Normal":
                    normal = cc_["__id__"]
                    for ccc in f[normal]["_children"]:
                        if f[ccc["__id__"]].get("_name") == "panelGameView":
                            return ccc["__id__"]
    raise RuntimeError("panelGameView not found in drh8.fire")


p = json.load(open(PREFAB, encoding="utf-8"))
f = json.load(open(FIRE, encoding="utf-8"))
fire_panel = find_prefab_node(f)
fire_room = find_child(f, fire_panel, "RoomFrame")
assert fire_room is not None


def sync_subtree(p, f, p_target, fire_parent):
    seen = set()
    stack = [p_target]
    while stack:
        i = stack.pop()
        if i in seen or i in (0, 1) or i < 0 or i >= len(p):
            continue
        seen.add(i)
        obj = p[i]

        def scan(o, skip_parent=False):
            if isinstance(o, dict):
                if "__id__" in o and len(o) == 1:
                    tid = o["__id__"]
                    if tid not in (0, 1) and tid not in seen:
                        stack.append(tid)
                    return
                for k, v in o.items():
                    if skip_parent and k == "_parent":
                        continue
                    scan(v)
            elif isinstance(o, list):
                for v in o:
                    scan(v)
        scan(obj, True)

    order = sorted(seen)
    offset = len(f)
    idmap = {old: offset + n for n, old in enumerate(order)}
    new_objs = []
    for old in order:
        o = json.loads(json.dumps(p[old]))

        def remap(x):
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
                for v in x.values():
                    remap(v)
            elif isinstance(x, list):
                for v in x:
                    remap(v)
        remap(o)
        if old == p_target:
            o["_parent"] = {"__id__": fire_parent}
        if o.get("__type__") == "cc.PrefabInfo":
            o["root"] = {"__id__": fire_panel}
            o["asset"] = {"__uuid__": PREFAB_UUID}
            o["sync"] = False
        new_objs.append(o)

    f.extend(new_objs)
    new_target_id = idmap[p_target]
    name = p[p_target]["_name"]
    kids = f[fire_parent]["_children"]
    old_idx = None
    for i, c in enumerate(kids):
        if f[c["__id__"]].get("_name") == name:
            old_idx = i
            break
    if old_idx is None:
        kids.append({"__id__": new_target_id})
    else:
        kids[old_idx] = {"__id__": new_target_id}
    return len(seen), new_target_id


n1, fire_entry = sync_subtree(p, f, find_child(p, find_child(p, 1, "RoomFrame"), "安全卫士入口"), fire_room)
n2, fire_popup = sync_subtree(p, f, find_child(p, 1, "安全卫士"), fire_panel)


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


keep = sorted(collect_reachable(f, [0, 1]))
remap_ids = {old: n for n, old in enumerate(keep)}
out = []
for old in keep:
    o = f[old]

    def fix(x):
        if isinstance(x, dict):
            if "__id__" in x and len(x) == 1:
                x["__id__"] = remap_ids[x["__id__"]]
                return
            for v in x.values():
                fix(v)
        elif isinstance(x, list):
            for v in x:
                fix(v)
    fix(o)
    out.append(o)

json.dump(out, open(FIRE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("synced entry", n1, "objects at fire", remap_ids[fire_entry], "; popup", n2, "objects at fire", remap_ids[fire_popup], "; fire", len(f), "->", len(out))