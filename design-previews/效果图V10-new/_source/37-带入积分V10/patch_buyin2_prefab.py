# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
P = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
p = json.load(open(P, encoding="utf-8"))

def find(i, name):
    if p[i].get("_name") == name: return i
    for c in p[i].get("_children", []):
        z = find(c["__id__"], name)
        if z is not None: return z

def find_all(i, name, out=None):
    if out is None: out = []
    if p[i].get("_name") == name: out.append(i)
    for c in p[i].get("_children", []):
        find_all(c["__id__"], name, out)
    return out

def comp(i, typ):
    for c in p[i]["_components"]:
        co = p[c["__id__"]]
        if co["__type__"] == typ: return co
    return None

def size(i, w, h):
    p[i]["_contentSize"]["width"] = w; p[i]["_contentSize"]["height"] = h

def pos(i, x, y):
    p[i]["_trs"]["array"][0] = x; p[i]["_trs"]["array"][1] = y

def color(i, r, g, b, a=255):
    p[i]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

def disable_widgets(i):
    for nm in ("V10金额底框", "V10积分底框", "V10提示", "确认带入", "关闭上层", "V8底板", "V8标题", "V8_caption", "V8_already", "V8_balance_label", "V8_minimum", "V8_maximum"):
        pass
    for c in list(p[i].get("_components", [])):
        co = p[c["__id__"]]
        if co["__type__"] == "cc.Widget": co["_enabled"] = False

root = find(1, "带入窗口")

# mask 稍加深，贴合效果图压暗背景
mask = find(root, "mask")
p[mask]["_opacity"] = 180

bk = find(root, "bk")
# 注意 root 直接子节点里也有个旧数值底框；按名称取需要的即可
board = find(root, "V8底板"); size(board, 697, 788); pos(board, 0, 10)
title = find(root, "V8标题"); size(title, 370, 116); pos(title, 0, 387)

# 顶层关闭按钮（root 下 size 120 的那个）
closes = [i for i in find_all(root, "关闭上上层") if p[i]["_contentSize"]["width"] == 120]
assert len(closes) == 1, closes
close = closes[0]; size(close, 84, 84); pos(close, 276, 348)

amt_bg = find(root, "V10金额底框"); size(amt_bg, 560, 142); pos(amt_bg, 0, 193); disable_widgets(amt_bg)
bal_card = find(root, "V10积分底框"); size(bal_card, 562, 162); pos(bal_card, 0, -103); disable_widgets(bal_card)
caption = find(root, "V8_caption"); size(caption, 520, 44); pos(caption, 0, 291)

msg = find(root, "msg"); size(msg, 480, 130); pos(msg, 0, 192)
lab = comp(msg, "cc.Label"); lab["_fontSize"] = 90; lab["_lineHeight"] = 100; lab["_spacingX"] = 0
color(msg, 255, 232, 190, 255)

slider = find(root, "Slider"); size(slider, 504, 44); pos(slider, 1, 71)
bg = find(slider, "Background"); size(bg, 504, 18); pos(bg, 0, 0)
fill = find(slider, "Fill"); size(fill, 504, 18); pos(fill, 0, 0)
handle = find(slider, "Handle"); size(handle, 64, 64); pos(handle, -252, 0)

mn = find(root, "V8_minimum"); size(mn, 52, 34); pos(mn, -243, 22); mn["_anchorPoint"]["x"] = 0.5
mx = find(root, "V8_maximum"); size(mx, 52, 34); pos(mx, 158, 22); mx["_anchorPoint"]["x"] = 0.5
minv = find(root, "V8最低值"); size(minv, 140, 36); pos(minv, -208, 22); color(minv, 246, 224, 188, 255)
l = comp(minv, "cc.Label"); l["_fontSize"] = 27; l["_lineHeight"] = 36; l["_spacingX"] = 0
maxv = find(root, "V8最高值"); size(maxv, 140, 36); pos(maxv, 269, 22); color(maxv, 246, 224, 188, 255)
l = comp(maxv, "cc.Label"); l["_fontSize"] = 27; l["_lineHeight"] = 36; l["_spacingX"] = 0

al = find(root, "V8_already"); size(al, 156, 38); pos(al, -188, -65)
bl = find(root, "V8_balance_label"); size(bl, 156, 38); pos(bl, -188, -136)

# 已带入/gold 数值 Label：anchor 已在右侧
already_lab = [i for i in find_all(root, "已带入") if comp(i, "cc.Label") is not None][0]
size(already_lab, 180, 44); pos(already_lab, 258, -65); color(already_lab, 255, 228, 180, 255)
l = comp(already_lab, "cc.Label"); l["_fontSize"] = 33; l["_lineHeight"] = 42; l["_spacingX"] = 0; l["_N$horizontalAlign"] = 2
p[already_lab]["_anchorPoint"] = {"__type__": "cc.Vec2", "x": 1, "y": 0.5}

gold = find(root, "gold"); size(gold, 180, 44); pos(gold, 258, -136); color(gold, 255, 226, 172, 255)
l = comp(gold, "cc.Label"); l["_fontSize"] = 33; l["_lineHeight"] = 42; l["_spacingX"] = 0; l["_N$horizontalAlign"] = 2
p[gold]["_anchorPoint"] = {"__type__": "cc.Vec2", "x": 1, "y": 0.5}

hint = find(root, "V10提示"); size(hint, 360, 30); pos(hint, 0, -211); color(hint, 190, 166, 148, 255); disable_widgets(hint)

ok = find(root, "确认带入"); size(ok, 296, 96); pos(ok, 151, -294); disable_widgets(ok)
cancel = [i for i in find_all(root, "关闭上层") if comp(i, "cc.Button") is not None][0]
size(cancel, 296, 96); pos(cancel, -150, -294); disable_widgets(cancel)

json.dump(p, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched 带入窗口")
