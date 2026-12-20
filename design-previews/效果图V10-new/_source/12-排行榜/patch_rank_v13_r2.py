# -*- coding: utf-8 -*-
"""排行榜 V13 第2轮：拉高面板/列表到底部、清理 V9 预览行恢复新行模板与滚动、替换三榜 TAB 按钮为 V13 新切图。"""
import json, os

ROOT = "/Volumes/SSD/qing"
PREF = os.path.join(ROOT, "assets/resources/Prefabs/排行榜.prefab")
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
IDS = json.load(open(os.path.join(SRC, "rank_ids_v13.json"), encoding="utf-8"))["ids"]

d = json.load(open(PREF, encoding="utf-8"))

def comp(i, t):
    for c in d[i].get("_components", []) or []:
        o = d[c["__id__"]]
        if isinstance(o, dict) and o.get("__type__") == t:
            return o
    return None

def find(i, path):
    for k in path.split("/"):
        nx = None
        for c in d[i].get("_children", []) or []:
            if d[c["__id__"]]["_name"] == k:
                nx = c["__id__"]; break
        if nx is None: raise RuntimeError("missing path " + path)
        i = nx
    return i

# 1) 底部拉到底：面板/列表/空态/底部文本
panel = find(1, "容器/玩家手数榜/V8表格底框")
wt = comp(panel, "cc.Widget"); wt["_bottom"] = 10; wt["_originalHeight"] = 1624 - wt["_top"] - 10
lst = find(1, "容器/玩家手数榜/列表")
wt = comp(lst, "cc.Widget"); wt["_bottom"] = 30; wt["_originalHeight"] = 1624 - wt["_top"] - 30
d[lst]["_contentSize"]["height"] = 1624 - 522 - 30
d[lst]["_trs"]["array"][1] = -(1624 / 2 - 522 - (1624 - 522 - 30) / 2)  # 仅编辑器初始位，运行时 Widget 拉伸

empty = find(1, "容器/玩家手数榜/V8空列表")
wt = comp(empty, "cc.Widget"); wt["_alignFlags"] = 18; wt["_top"] = 0; wt["_verticalCenter"] = 0; wt["_horizontalCenter"] = 0
footer = find(1, "容器/玩家手数榜/文本")
wt = comp(footer, "cc.Widget"); wt["_bottom"] = 30

# 2) 列表滚动：去掉 content 上干扰的 Widget，固定宽度/初始高度；清理 6 个旧 V9预览行（避免首屏复用旧行模板）
view = find(1, "容器/玩家手数榜/列表/view")
content = find(1, "容器/玩家手数榜/列表/view/content")
wt = comp(content, "cc.Widget")
if wt is not None: wt["_enabled"] = False
cn0 = d[content]
cn0["_contentSize"] = {"__type__": "cc.Size", "width": 678, "height": 98}
cn0["_anchorPoint"] = {"__type__": "cc.Vec2", "x": 0.5, "y": 1.0}
cn0["_trs"]["array"][0] = 0; cn0["_trs"]["array"][1] = 0
lay = comp(content, "cc.Layout")
lay["_layoutSize"] = {"__type__": "cc.Size", "width": 678, "height": 98}
lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0; lay["_N$spacingY"] = 8
lay["_N$layoutType"] = 2; lay["_resize"] = 1; lay["_N$verticalDirection"] = 1
# 卸载旧预览行并置为非激活
for c in d[content].get("_children", []) or []:
    ci = c["__id__"]; cn = d[ci]
    cn["_active"] = False
    cn["_parent"] = None
d[content]["_children"] = []

# 3) 三榜 TAB：新黑红霓虹/暗金玻璃烘焙按钮（on/off 成对，文字已烘焙，隐藏旧 Label）
cond = find(1, "条件")
d[cond]["_contentSize"] = {"__type__": "cc.Size", "width": 702, "height": 36}
wt = comp(cond, "cc.Widget"); wt["_top"] = 323; wt["_left"] = 24; wt["_right"] = 24
tabs = [("玩家手数榜", "hand"), ("玩家赢分榜", "score"), ("代理红利榜", "proxy")]
for i, (tn, key) in enumerate(tabs):
    t = find(cond, tn)
    d[t]["_contentSize"] = {"__type__": "cc.Size", "width": 204, "height": 36}
    d[t]["_trs"]["array"][0] = [-218, 0, 218][i]
    bg = None; cm = None
    for c in d[t]["_children"]:
        nm = d[c["__id__"]]["_name"]
        if nm == "Background": bg = c["__id__"]
        elif nm == "checkmark": cm = c["__id__"]
    for node_id, asset in ((bg, "rank_tab_%s_off" % key), (cm, "rank_tab_%s_on" % key)):
        n = d[node_id]
        n["_contentSize"] = {"__type__": "cc.Size", "width": 204, "height": 36}
        sp = comp(node_id, "cc.Sprite")
        sp["_enabled"] = True
        sp["_spriteFrame"] = {"__uuid__": IDS[asset]["sf"]}
        sp["_type"] = 0
        sp["_sizeMode"] = 0
        sp["_trim"] = True
        for c in n.get("_children", []) or []:
            d[c["__id__"]]["_active"] = False
    # 保持 Toggle 选中态与 checkmark 显隐一致
    tg = comp(t, "cc.Toggle")
    tg["_N$isChecked"] = (i == 0)
    d[cm]["_active"] = (i == 0)

json.dump(d, open(PREF, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PREF)
