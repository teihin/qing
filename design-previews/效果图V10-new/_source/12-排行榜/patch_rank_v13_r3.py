# -*- coding: utf-8 -*-
"""排行榜 V13 第3轮：三榜 TAB 放大到与手数胶囊同尺寸 148×76，手数行/面板/表头/列表整体下移 60。"""
import json, os
ROOT = "/Volumes/SSD/qing"
PREF = os.path.join(ROOT, "assets/resources/Prefabs/排行榜.prefab")
d = json.load(open(PREF, encoding="utf-8"))

def comp(i, t):
    for c in d[i].get("_components", []) or []:
        o = d[c["__id__"]]
        if isinstance(o, dict) and o.get("__type__") == t: return o
    return None

def find(i, path):
    for k in path.split("/"):
        nx = None
        for c in d[i].get("_children", []) or []:
            if d[c["__id__"]]["_name"] == k: nx = c["__id__"]; break
        if nx is None: raise RuntimeError("missing " + path)
        i = nx
    return i

SY = 60
# 三榜 TAB：148×76（与 1皮/2皮/5皮/10皮/20皮 胶囊同尺寸）
cond = find(1, "条件")
d[cond]["_contentSize"] = {"__type__": "cc.Size", "width": 702, "height": 76}
wt = comp(cond, "cc.Widget"); wt["_top"] = 330; wt["_left"] = 24; wt["_right"] = 24
for i, tn in enumerate(["玩家手数榜", "玩家赢分榜", "代理红利榜"]):
    t = find(cond, tn)
    d[t]["_contentSize"] = {"__type__": "cc.Size", "width": 148, "height": 76}
    d[t]["_trs"]["array"][0] = [-218, 0, 218][i]
    for nm in ("Background", "checkmark"):
        n = find(t, nm)
        d[n]["_contentSize"] = {"__type__": "cc.Size", "width": 148, "height": 76}
        sp = comp(n, "cc.Sprite")
        sp["_type"] = 0; sp["_sizeMode"] = 0

# 下方整体下移 60：手数行、榜单面板、表头、列表
tier = find(1, "容器/玩家手数榜/选择手数")
wt = comp(tier, "cc.Widget"); wt["_top"] = wt["_top"] + SY
panel = find(1, "容器/玩家手数榜/V8表格底框")
wt = comp(panel, "cc.Widget"); wt["_top"] = wt["_top"] + SY; wt["_originalHeight"] = 1624 - wt["_top"] - wt["_bottom"]
d[panel]["_contentSize"]["height"] = 1624 - wt["_top"] - wt["_bottom"]
title = find(1, "容器/玩家手数榜/标题")
wt = comp(title, "cc.Widget"); wt["_top"] = wt["_top"] + SY
lst = find(1, "容器/玩家手数榜/列表")
wt = comp(lst, "cc.Widget"); wt["_top"] = wt["_top"] + SY; wt["_originalHeight"] = 1624 - wt["_top"] - wt["_bottom"]
h = 1624 - wt["_top"] - wt["_bottom"]
d[lst]["_contentSize"]["height"] = h
d[lst]["_trs"]["array"][1] = -(1624 / 2 - wt["_top"] - h / 2)
json.dump(d, open(PREF, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched r3", wt["_top"], h)
