# -*- coding: utf-8 -*-
import json, os, copy
ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(__file__)
P = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
IDS = json.load(open(os.path.join(HERE, "promo_asset_uuids.json")))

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
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh or fs + 6
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None: d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    if not outline:
        ol = comp(d, i, "cc.LabelOutline")
        if ol: ol["_enabled"] = False

d = load(P)
S = 1617
assert nm(d, S) == "推广二维码"
sprite_off(d, S); widget_off(d, S); size(d, S, 750, 1624); pos(d, S, 0, 0)
plate = child(d, S, "V7游戏推广母版")
set_sf(d, plate, IDS["plate"]["sf"], True); active(d, plate, True); widget_off(d, plate); size(d, plate, 750, 1624); pos(d, plate, 0, 0)
for hide in ("V7游戏推广盾牌", "V7推广主标题", "V7推广说明", "V7推广信息卡", "V7推广地址标题", "bg", "wz"):
    active(d, child(d, S, hide), False)
# 二维码节点：透明容器，Graphics 在空白米白纸上画码
qr = child(d, S, "二维码")
sprite_off(d, qr); widget_off(d, qr); size(d, qr, 355, 359); pos(d, qr, 0, 812 - 628.5)
img = child(d, qr, "img"); widget_off(d, img); size(d, img, 306, 306); pos(d, img, 0.5, 0)

# 动态：俱乐部邀请码
idn = child(d, S, "V7推广ID"); widget_off(d, idn); anchor(d, idn, 0, .5); size(d, idn, 230, 58); pos(d, idn, -293, -163)
label(d, idn, fs=48, lh=54, color=(244, 212, 142), align=0)
# 动态：下载地址（两行）
lnk = child(d, S, "V7推广链接"); widget_off(d, lnk); anchor(d, lnk, 0, .5); size(d, lnk, 500, 62); pos(d, lnk, -295, -278)
label(d, lnk, fs=22, lh=29, color=(236, 228, 212), align=0)
lc = comp(d, lnk, "cc.Label")
lc["_N$overflowType"] = 1
if "_N$enableWrapText" in lc: lc["_N$enableWrapText"] = True

# 底部按钮点击区 / 独立复制按钮切图
cp = child(d, S, "复制推广ID"); widget_off(d, cp); size(d, cp, 110, 50); pos(d, cp, 250, 812 - 969.5)
set_sf(d, cp, IDS["copy_btn"]["sf"], True)
for c in kids(d, cp):
    if comp(d, c, "cc.Sprite"): active(d, c, False)
cpa = child(d, S, "复制推广地址"); sprite_off(d, cpa); widget_off(d, cpa); size(d, cpa, 110, 50); pos(d, cpa, 250, 812 - 1075)
for c in kids(d, cpa): active(d, c, False)
sv = child(d, S, "保存二维码"); sprite_off(d, sv); widget_off(d, sv); size(d, sv, 610, 86); pos(d, sv, -1, 812 - 1186.5)
for c in kids(d, sv): active(d, c, False)
# 顶栏：左侧返回 & 右上 X 都是关闭
tt = child(d, S, "title"); sprite_off(d, tt); widget_off(d, tt); size(d, tt, 750, 120); pos(d, tt, 0, 752); active(d, tt, True)
cl = child(d, tt, "关闭上上层"); sprite_off(d, cl); widget_off(d, cl); size(d, cl, 64, 64); pos(d, cl, -327, 18); active(d, cl, True)
for c in kids(d, cl): active(d, c, False)
if sum(1 for c in kids(d, tt) if nm(d, c) == "关闭上上层") < 2:
    # 复制关闭按钮（同 handlers：parent.parent === 推广二维码）
    nid = len(d)
    src = copy.deepcopy(d[cl])
    src["_name"] = "关闭上上层"
    src["_parent"] = {"__id__": tt}
    src["_children"] = []
    src["_trs"]["array"][0] = 328.5; src["_trs"]["array"][1] = 18
    src["_id"] = ""
    d.append(src)
    newcomp_ids = []
    for c in d[cl]["_components"]:
        co = copy.deepcopy(d[c["__id__"]])
        co["node"] = {"__id__": nid}
        if co.get("__type__") == "cc.Button":
            co["clickEvents"] = []; co["_N$target"] = {"__id__": nid}
        cid = len(d); d.append(co); newcomp_ids.append({"__id__": cid})
    d[nid]["_components"] = newcomp_ids
    d[tt]["_children"].append({"__id__": nid})
    # 旧关闭节点的 Button 也指向自身
    b = comp(d, cl, "cc.Button"); b["_N$target"] = {"__id__": cl}
# 两个关闭按钮都对齐设计圆钮中心（左 48,42；右 703.5,42），相对 title 局部坐标
closes = [c for c in kids(d, tt) if nm(d, c) == "关闭上上层"]
for idx, c in enumerate(closes):
    widget_off(d, c); size(d, c, 64, 64)
    pos(d, c, -327 if idx == 0 else 328.5, 18)
save(P, d)
print("panelMain promo patched")
