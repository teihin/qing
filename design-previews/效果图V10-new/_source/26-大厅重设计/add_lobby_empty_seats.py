#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给房间模板 玩家1~8 每个槽位追加“空位图标”子节点（lobby_seat_empty.png 52x52）。"""
import os, json, copy
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
UUIDS = json.load(open(os.path.join(HERE, "asset_uuids.json"), encoding="utf-8"))
d = json.load(open(PREFAB, encoding="utf-8"))
MAT = {"__uuid__": "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}
PLAYER_IDS = [256, 298, 340, 382, 424, 466, 508, 550]

def new_obj(o):
    d.append(o); return len(d) - 1

for pid in PLAYER_IDS:
    kids = [d[c["__id__"]]["_name"] for c in d[pid]["_children"]]
    if "空位图标" in kids:
        continue
    ring = next(c["__id__"] for c in d[pid]["_children"] if d[c["__id__"]]["_name"] == "头像环")
    ring_spr = next(d[c["__id__"]] for c in d[ring]["_components"] if d[c["__id__"]]["__type__"] == "cc.Sprite")
    pi = new_obj({"__type__": "cc.PrefabInfo", "root": {"__id__": 1}, "asset": {"__id__": 0}, "fileId": "", "sync": False})
    node = new_obj({
        "__type__": "cc.Node", "_name": "空位图标", "_objFlags": 0, "_parent": {"__id__": pid},
        "_children": [], "_active": True, "_components": [], "_prefab": {"__id__": pi},
        "_opacity": 255, "_color": {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255},
        "_contentSize": {"__type__": "cc.Size", "width": 51.2, "height": 51.2},
        "_anchorPoint": {"__type__": "cc.Vec2", "x": 0.5, "y": 0.5},
        "_trs": {"__type__": "TypedArray", "ctor": "Float64Array", "array": [0, -0.5, 0, 0, 0, 0, 1, 1, 1, 1]},
        "_eulerAngles": {"__type__": "cc.Vec3", "x": 0, "y": 0, "z": 0},
        "_skewX": 0, "_skewY": 0, "_is3DNode": False, "_groupIndex": 0, "groupIndex": 0, "_id": ""
    })
    spr = copy.deepcopy(ring_spr)
    spr["node"] = {"__id__": node}; spr["_id"] = ""; spr["_enabled"] = True
    spr["_materials"] = [dict(MAT)]; spr["_type"] = 0; spr["_sizeMode"] = 0
    spr["_spriteFrame"] = {"__uuid__": UUIDS["lobby_seat_empty.png"]}
    cid = new_obj(spr)
    d[node]["_components"].append({"__id__": cid})
    # 顺序：mask → 头像环 → 空位图标 → 名字
    order = []
    for c in d[pid]["_children"]:
        cid2 = c["__id__"]
        if d[cid2]["_name"] == "名字":
            order.append(node); order.append(cid2)
        else:
            order.append(cid2)
    if node not in order: order.append(node)
    d[pid]["_children"] = [{"__id__": i} for i in order]

with open(PREFAB, "w", encoding="utf-8") as f:
    json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
print("empty seat icons added:", len(d), "objects")
