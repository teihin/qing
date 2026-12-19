# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(__file__)
P = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
IDS = json.load(open(os.path.join(HERE, "clubdialogs_asset_uuids.json")))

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
def label(d, i, fs=None, color=None, align=None, lh=None, outline=False):
    co = comp(d, i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh or fs + 8
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None: d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    if not outline:
        ol = comp(d, i, "cc.LabelOutline")
        if ol: ol["_enabled"] = False

d = load(P)

# ================= 加入俱乐部弹窗 =================
S = 3583
assert nm(d, S) == "加入俱乐部弹窗"
sprite_off(d, S); widget_off(d, S); size(d, S, 750, 1624); pos(d, S, 0, 0)
msk = child(d, S, "遮罩"); widget_off(d, msk); size(d, msk, 750, 1624); pos(d, msk, 0, 0)
if "_color" in d[msk]:
    d[msk]["_color"]["r"] = 0; d[msk]["_color"]["g"] = 2; d[msk]["_color"]["b"] = 6; d[msk]["_color"]["a"] = 180
pn = child(d, S, "面板"); sprite_off(d, pn); widget_off(d, pn); size(d, pn, 750, 1624); pos(d, pn, 0, 0)
tb = child(d, pn, "标题底")
set_sf(d, tb, IDS["join_plate"]["sf"], True); size(d, tb, IDS["join_w"], IDS["join_h"])
cx, cy = IDS["join_cx"] - 375, 812 - IDS["join_cy"]
pos(d, tb, cx, cy)
title = child(d, tb, "标题"); size(d, title, 360, 56)
pos(d, title, 375 - IDS["join_cx"], IDS["join_cy"] - 427)
label(d, title, fs=44, lh=52, color=(247, 210, 132), align=1, outline=True)
cl = child(d, pn, "关闭俱乐部弹窗"); sprite_off(d, cl); widget_off(d, cl); size(d, cl, 60, 60); pos(d, cl, 656 - 375, 812 - 448)
inp = child(d, pn, "俱乐部ID输入框"); sprite_off(d, inp); widget_off(d, inp); size(d, inp, 520, 76); pos(d, inp, 0, 812 - 543)
idl = child(d, inp, "俱乐部ID显示"); size(d, idl, 500, 56); pos(d, idl, 0, 0)
label(d, idl, fs=34, lh=42, color=(230, 218, 204), align=1)
kb = child(d, pn, "俱乐部键盘"); widget_off(d, kb); size(d, kb, 750, 1624); pos(d, kb, 0, 0)
colx = {0: -177, 1: 0, 2: 178}
rowy = [812 - 665, 812 - 760, 812 - 854, 812 - 946]
keynames = [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["重输", "0", "删除"]]
for r in range(4):
    for c in range(3):
        b = child(d, kb, keynames[r][c])
        sprite_off(d, b); widget_off(d, b); size(d, b, 164, 76); pos(d, b, colx[c], rowy[r]); active(d, b, True)
        for ch in kids(d, b):
            if nm(d, ch) == "键值": active(d, ch, False)
ok = child(d, pn, "申请加入俱乐部"); sprite_off(d, ok); widget_off(d, ok); size(d, ok, 512, 80); pos(d, ok, 1, 812 - 1084)
okt = child(d, ok, "确定文字"); size(d, okt, 500, 56); pos(d, okt, 0, 0); active(d, okt, True)
label(d, okt, fs=36, lh=44, color=(28, 18, 6), align=1)
print("join club patched, active preserved:", d[S]["_active"])

# ================= 创建俱乐部弹窗 =================
C = 3533
assert nm(d, C) == "创建俱乐部弹窗"
sprite_off(d, C); widget_off(d, C); size(d, C, 750, 1624); pos(d, C, 0, 0)
msk2 = child(d, C, "遮罩"); widget_off(d, msk2); size(d, msk2, 750, 1624); pos(d, msk2, 0, 0)
if "_color" in d[msk2]:
    d[msk2]["_color"]["r"] = 0; d[msk2]["_color"]["g"] = 2; d[msk2]["_color"]["b"] = 6; d[msk2]["_color"]["a"] = 195
pn2 = child(d, C, "面板"); sprite_off(d, pn2); widget_off(d, pn2); size(d, pn2, 750, 1624); pos(d, pn2, 0, 0)
tb2 = child(d, pn2, "标题底")
set_sf(d, tb2, IDS["create_plate"]["sf"], True); size(d, tb2, IDS["create_w"], IDS["create_h"])
cx2, cy2 = IDS["create_cx"] - 375, 812 - IDS["create_cy"]
pos(d, tb2, cx2, cy2)
title2 = child(d, tb2, "标题"); size(d, title2, 360, 56)
pos(d, title2, 375 - IDS["create_cx"], IDS["create_cy"] - 527)
label(d, title2, fs=44, lh=52, color=(247, 210, 132), align=1, outline=True)
cl2 = child(d, pn2, "关闭俱乐部弹窗"); sprite_off(d, cl2); widget_off(d, cl2); size(d, cl2, 60, 60); pos(d, cl2, 666 - 375, 812 - 560)
nt = child(d, pn2, "名称标题"); widget_off(d, nt); size(d, nt, 220, 42); pos(d, nt, 0, 812 - 639)
label(d, nt, fs=32, lh=40, color=(247, 222, 178), align=1)
eb = child(d, pn2, "名称输入"); widget_off(d, eb); size(d, eb, 480, 56); pos(d, eb, 0, 812 - 721)
bgs = child(d, eb, "BACKGROUND_SPRITE"); active(d, bgs, False)
for cn, col in (("TEXT_LABEL", (250, 238, 215)), ("PLACEHOLDER_LABEL", (206, 196, 184))):
    lb = child(d, eb, cn); widget_off(d, lb); size(d, lb, 480, 56); pos(d, lb, 0, 0)
    label(d, lb, fs=30, lh=38, color=col, align=1)
ok2 = child(d, pn2, "确认创建俱乐部"); sprite_off(d, ok2); widget_off(d, ok2); size(d, ok2, 440, 78); pos(d, ok2, 374 - 375, 812 - 884)
okt2 = child(d, ok2, "确定文字"); size(d, okt2, 420, 56); pos(d, okt2, 0, 0); active(d, okt2, True)
label(d, okt2, fs=38, lh=46, color=(28, 18, 6), align=1)
sm = child(d, pn2, "说明"); widget_off(d, sm); size(d, sm, 400, 36); pos(d, sm, 0, 812 - 960)
label(d, sm, fs=26, lh=34, color=(232, 224, 210), align=1)
fee = child(d, pn2, "费用提示"); widget_off(d, fee); size(d, fee, 560, 36); pos(d, fee, 0, 812 - 806)
label(d, fee, fs=26, lh=34, color=(244, 222, 176), align=1)
print("create club patched, active preserved:", d[C]["_active"])
save(P, d)
