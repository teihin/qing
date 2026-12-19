# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(__file__)
P = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
IDS = json.load(open(os.path.join(HERE, "joinroom_asset_uuids.json")))
PLATE_W, PLATE_H = 663, 710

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
def set_sf(d, i, sf, on=True):
    co = comp(d, i, "cc.Sprite")
    if co is not None:
        co["_spriteFrame"] = {"__uuid__": sf, "__expectedType__": "cc.SpriteFrame"}; co["_enabled"] = on
def label(d, i, fs=None, color=None, align=None, lh=None):
    co = comp(d, i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh or fs + 6
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None: d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    ol = comp(d, i, "cc.LabelOutline")
    if ol: ol["_enabled"] = False

d = load(P)
S = 3421
assert nm(d, S) == "加入房间"
sprite_off(d, S); widget_off(d, S); size(d, S, 750, 1624); pos(d, S, 0, 0)
msk = child(d, S, "msk"); widget_off(d, msk); size(d, msk, 750, 1624); pos(d, msk, 0, 0)
if "_color" in d[msk]:
    d[msk]["_color"]["r"] = 0; d[msk]["_color"]["g"] = 4; d[msk]["_color"]["b"] = 10; d[msk]["_color"]["a"] = 165
bk = child(d, S, "bk"); widget_off(d, bk); size(d, bk, 750, 1624); pos(d, bk, 0, 0); sprite_off(d, bk)
active(d, child(d, bk, "加入房间"), False)
frame = child(d, bk, "加入房间框")
set_sf(d, frame, IDS["plate"]["sf"], True); active(d, frame, True); size(d, frame, PLATE_W, PLATE_H)
pos(d, frame, 1.5, 42)
num = child(d, bk, "房号"); anchor(d, num, .5, .5); size(d, num, 500, 60); pos(d, num, 0, 812 - 636)
label(d, num, fs=42, lh=50, color=(250, 238, 212), align=1)
kb = child(d, bk, "键盘"); widget_off(d, kb); size(d, kb, 750, 1624); pos(d, kb, 0, 0)
lay = comp(d, kb, "cc.Layout")
if lay: lay["_enabled"] = False
colx = {0: -179, 1: 0, 2: 179}
rowy = [71, -20, -111.5, -203.5]
keynames = [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["重置", "0", "删除"]]
for r in range(4):
    for c in range(3):
        b = child(d, kb, keynames[r][c])
        sprite_off(d, b); widget_off(d, b); size(d, b, 164, 66); pos(d, b, colx[c], rowy[r]); active(d, b, True)
        for ch in kids(d, b): active(d, ch, False)
cl = child(d, bk, "关闭上上层"); widget_off(d, cl); size(d, cl, 64, 64); pos(d, cl, 291, 309); active(d, cl, True)
for c in kids(d, cl): active(d, c, False)
save(P, d)
print("panelMain joinroom patched; active preserved:", d[S]["_active"])
