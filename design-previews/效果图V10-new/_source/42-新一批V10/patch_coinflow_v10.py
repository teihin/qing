# -*- coding: utf-8 -*-
import json, os, sys
ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(__file__)
P = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
RP = os.path.join(ROOT, "assets/resources/Prefabs/金币流向对象.prefab")
IDS = json.load(open(os.path.join(HERE, "coinflow_asset_uuids.json")))

def load(p): return json.load(open(p, encoding="utf-8"))
def save(p, d): json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
def nm(d, i): return d[i].get("_name", "")
def kids(d, i): return [c["__id__"] for c in d[i].get("_children", [])]
def child(d, i, name):
    for c in kids(d, i):
        if nm(d, c) == name: return c
    raise KeyError(name + " under " + nm(d, i))
def comp(d, i, t):
    for c in d[i].get("_components", []):
        co = d[c["__id__"]]
        if co.get("__type__") == t: return co
    return None
def size(d, i, w, h): d[i]["_contentSize"]["width"] = w; d[i]["_contentSize"]["height"] = h
def pos(d, i, x, y): a = d[i]["_trs"]["array"]; a[0] = x; a[1] = y
def active(d, i, v): d[i]["_active"] = v
def anchor(d, i, x, y): d[i]["_anchorPoint"]["x"] = x; d[i]["_anchorPoint"]["y"] = y
def sprite_off(d, i):
    co = comp(d, i, "cc.Sprite")
    if co is not None: co["_enabled"] = False
def widget_off(d, i):
    co = comp(d, i, "cc.Widget")
    if co is not None: co["_enabled"] = False
def outline_off(d, i):
    co = comp(d, i, "cc.LabelOutline")
    if co is not None: co["_enabled"] = False
def set_sf(d, i, sf):
    co = comp(d, i, "cc.Sprite")
    if co is not None: co["_spriteFrame"] = {"__uuid__": sf, "__expectedType__": "cc.SpriteFrame"}
def label(d, i, fs=None, color=None, align=None, lh=None, outline=False):
    co = comp(d, i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh or fs + 6
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None: d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    if not outline: outline_off(d, i)

def findname(d, root, name):
    if nm(d, root) == name: return root
    for c in kids(d, root):
        r = findname(d, c, name)
        if r is not None: return r
    return None

d = load(P)
S = 3175
assert nm(d, S) == "资金明细" and nm(d, 1) == "Canvas" or True
# 整屏底板
master = child(d, S, "V7金币流向母版")
set_sf(d, master, IDS["plate"]["sf"]); size(d, master, 750, 1624); pos(d, master, 0, 0); active(d, master, True)
sprite_off(d, S)
for hide in ("横幅", "V8盾牌", "V8资金概况", "V8记录标题", "标题"):
    active(d, child(d, S, hide), False)
tc = child(d, S, "title copy"); sprite_off(d, tc); widget_off(d, tc); size(d, tc, 750, 120); pos(d, tc, 0, 752)
close = child(d, tc, "关闭上上层")
sprite_off(d, close); widget_off(d, close); size(d, close, 70, 70); pos(d, close, -327, 18); active(d, close, True)
for c in kids(d, close): active(d, c, False)

# 列表
lst = child(d, S, "资金明细列表")
sprite_off(d, lst); widget_off(d, lst); size(d, lst, 698, 796); pos(d, lst, 1, -135)
view = child(d, lst, "view"); widget_off(d, view); size(d, view, 698, 796); pos(d, view, 0, 0)
cont = child(d, lst, "content") if False else child(d, view, "content")
size(d, cont, 698, 796); pos(d, cont, 0, 398)
lay = comp(d, cont, "cc.Layout")
lay["_N$layoutType"] = 2; lay["_N$cellSize"] = {"__type__": "cc.Size", "width": 690, "height": 84}
lay["_N$spacingX"] = 0; lay["_N$spacingY"] = 11.5; lay["_N$paddingLeft"] = 4; lay["_N$paddingRight"] = 4
lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0; lay["_resize"] = 1

# 分页（按钮/金丸已烘焙到 plate，仅保留透明点击区与动态页码）
pg = child(d, S, "分页")
sprite_off(d, pg); widget_off(d, pg); size(d, pg, 750, 1624); pos(d, pg, 0, 0)
lpg = comp(d, pg, "cc.Layout")
if lpg: lpg["_enabled"] = False
for nmb, cx, cy, w, h in (("首页", 108.5, 1453, 69, 54), ("上一页", 215.5, 1453, 69, 54),
                           ("下一页", 525.0, 1453, 70, 54), ("尾页", 625.5, 1453, 73, 54)):
    b = child(d, pg, nmb)
    sprite_off(d, b); widget_off(d, b); size(d, b, w, h); pos(d, b, cx - 375, 812 - cy); active(d, b, True)
    for c in kids(d, b):
        if comp(d, c, "cc.Sprite"): active(d, c, False)
bgp = child(d, pg, "V8页码底框"); set_sf(d, bgp, IDS["pill"]["sf"]); sp = comp(d, bgp, "cc.Sprite"); sp["_enabled"] = True; widget_off(d, bgp); size(d, bgp, 183, 82); pos(d, bgp, -0.5, 812 - 1457); active(d, bgp, True)
num = child(d, pg, "页码"); widget_off(d, num); size(d, num, 174, 56); pos(d, num, -0.5, 812 - 1453)
label(d, num, fs=30, lh=38, color=(64, 34, 12), align=1)
nn = comp(d, num, "cc.LabelOutline")
if nn: nn["_enabled"] = False
save(P, d)
print("panelMain coinflow patched")

# ---------- 行 prefab ----------
r = load(RP)
rr = 0
for z in range(1, len(r)):
    if r[z].get("__type__") == "cc.Node" and r[z].get("_name") == "资金明细对象":
        rr = z; break
size(r, rr, 690, 84); widget_off(r, rr)
active(r, findname(r, rr, "line"), False)
active(r, findname(r, rr, "小金币"), False)
for nmic in ("V8类型图标_in", "V8类型图标_out", "V8类型图标_gift", "V8类型图标_game"):
    ic = child(r, rr, nmic); size(r, ic, 46, 46); pos(r, ic, -140.5, 0)
for nmsep, x in (("V8列分隔0", -175), ("V8列分隔1", 1), ("V8列分隔2", 180)):
    sep = child(r, rr, nmsep); size(r, sep, 2, 46); pos(r, sep, x, 0); active(r, sep, True)
t = child(r, rr, "time"); anchor(r, t, .5, .5); size(r, t, 170, 50); pos(r, t, -258, 0); label(r, t, fs=22, lh=28, color=(240, 224, 196), align=1)
tp = child(r, rr, "type"); anchor(r, tp, 0, .5); size(r, tp, 130, 50); pos(r, tp, -110, 0); label(r, tp, fs=23, lh=29, color=(245, 230, 200), align=0)
ct = child(r, rr, "count"); anchor(r, ct, 1, .5); size(r, ct, 160, 50); pos(r, ct, 164, 0); label(r, ct, fs=26, lh=32, align=2)
nw = child(r, rr, "now"); anchor(r, nw, 1, .5); size(r, nw, 170, 50); pos(r, nw, 320, 0); label(r, nw, fs=24, lh=31, color=(245, 235, 215), align=2)
save(RP, r)
print("row prefab patched")
