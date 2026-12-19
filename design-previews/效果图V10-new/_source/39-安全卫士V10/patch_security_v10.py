# -*- coding: utf-8 -*-
"""把安全卫士 V10 新图布局写入 panelGameView.prefab（保留节点名/UUID/事件/接口）。"""
import json, os
ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
p = json.load(open(PREFAB, encoding="utf-8"))


def name(i): return p[i].get("_name", "")
def kids(i): return [c["__id__"] for c in p[i].get("_children", [])]
def find_child(i, nm):
    for c in kids(i):
        if name(c) == nm: return c
    raise KeyError(nm + " under " + name(i))
def find_path(i, path):
    cur = i
    for seg in path.split("/"): cur = find_child(cur, seg)
    return cur
def set_size(i, w, h):
    n = p[i]; n["_contentSize"]["width"] = w; n["_contentSize"]["height"] = h
    p[i]["_trs"]["array"][2] = 1.0; p[i]["_trs"]["array"][3] = 1.0
def set_pos(i, x, y):
    arr = p[i]["_trs"]["array"]; arr[0] = x; arr[1] = y
def set_anchor(i, x, y):
    p[i]["_anchorPoint"]["x"] = x; p[i]["_anchorPoint"]["y"] = y
def comp(i, t):
    for c in p[i].get("_components", []):
        co = p[c["__id__"]]
        if co["__type__"] == t: return co
    return None
def set_label(i, fs=None, color=None, lh=None, align=None, width=None, height=None):
    co = comp(i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh if lh is not None else fs + 4
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None:
        p[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    if width is not None and height is not None: set_size(i, width, height)
def set_sprite(i, w=None, h=None):
    co = comp(i, "cc.Sprite")
    if co is not None: co["_enabled"] = True
    if w is not None: set_size(i, w, h)
def set_widget(i, **kw):
    co = comp(i, "cc.Widget")
    for k, v in kw.items():
        co["_" + k] = v

sg = find_path(1, "安全卫士")
panel = find_child(sg, "面板")
set_size(panel, 614, 688); set_pos(panel, 0, 0)

main = find_child(panel, "主Tab"); set_size(main, 614, 688); set_pos(main, 0, 0)
main_bg = find_child(main, "主底图"); set_sprite(main_bg, 614, 688); set_pos(main_bg, 0, 0)
l30 = find_child(main, "近30天数"); set_label(l30, fs=40, lh=46, color=(233, 211, 168), width=200, height=46); set_pos(l30, -139, -252)
l3 = find_child(main, "近3天数"); set_label(l3, fs=40, lh=46, color=(233, 211, 168), width=200, height=46); set_pos(l3, 133, -252)
for ln in (l30, l3):
    sh = comp(ln, "cc.LabelShadow")
    if sh is not None:
        sh["_color"] = {"__type__": "cc.Color", "r": 40, "g": 8, "b": 8, "a": 210}
        sh["_offset"] = {"__type__": "cc.Vec2", "x": 0, "y": 2.0}
        sh["_blur"] = 1.5

lst = find_child(panel, "名单Tab"); set_size(lst, 614, 688); set_pos(lst, 0, 0)
lst_bg = find_child(lst, "名单底图"); set_sprite(lst_bg, 614, 688); set_pos(lst_bg, 0, 0)
scroll = find_child(lst, "名单滚动"); set_size(scroll, 540, 432); set_pos(scroll, 0, -109)
view = find_child(scroll, "view"); set_size(view, 540, 432); set_pos(view, 0, 0)
content = find_child(view, "content"); set_size(content, 540, 432); set_pos(content, 0, 216)
lay = comp(content, "cc.Layout")
lay["_layoutSize"]["width"] = 540; lay["_N$cellSize"]["width"] = 540; lay["_N$cellSize"]["height"] = 74
lay["_N$spacingY"] = 10; lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0
empty = find_child(lst, "空提示"); set_label(empty, fs=22, lh=30, color=(160, 148, 132), width=400, height=34); set_pos(empty, 0, -109)

tbg = find_child(panel, "Tab底"); set_sprite(tbg, 540, 70); set_pos(tbg, 0, 268)
for idx, x in ((0, -134), (1, 134)):
    tab = find_child(panel, "安全卫士Tab%d" % idx)
    set_size(tab, 266, 70); set_pos(tab, x, 268)
    for ch in ("选中图", "未选图"):
        cn = find_child(tab, ch); set_sprite(cn, 266, 70); set_pos(cn, 0, 0)
close = find_child(panel, "安全卫士关闭"); set_sprite(close, 52, 52); set_pos(close, 289, 336)

row = find_path(scroll, "view/content/行模板")
set_size(row, 540, 74); set_pos(row, 0, 0)
rb = find_child(row, "行底"); set_sprite(rb, 540, 74); set_pos(rb, 0, 0)
av = find_child(row, "头像"); set_sprite(av, 50, 50); set_pos(av, -230, 0)
pill = find_child(row, "原因底"); set_sprite(pill, 110, 30); set_pos(pill, 34, 6)
nick = find_child(row, "昵称"); set_anchor(nick, 0, 0.5); set_pos(nick, -194, 11); set_label(nick, fs=22, lh=28, color=(248, 236, 214), align=0, width=160, height=30)
uidn = find_child(row, "ID"); set_anchor(uidn, 0, 0.5); set_pos(uidn, -194, -12); set_label(uidn, fs=15, lh=20, color=(162, 152, 140), align=0, width=140, height=22)
reason = find_child(row, "原因"); set_pos(reason, 34, 6); set_label(reason, fs=18, lh=24, color=(255, 246, 234), align=1, width=100, height=26)
days = find_child(row, "封禁天数"); set_anchor(days, 1, 0.5); set_pos(days, 236, 1); set_label(days, fs=20, lh=26, color=(245, 221, 178), align=2, width=150, height=30)

json.dump(p, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("security prefab patched")
