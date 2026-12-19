# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
P = os.path.join(ROOT, "assets/resources/UI/panelExchangeStone.prefab")
d = json.load(open(P, encoding="utf-8"))
def name(i): return d[i].get("_name", "")
def kids(i): return [c["__id__"] for c in d[i].get("_children", [])]
def child(i, nm):
    for c in kids(i):
        if name(c) == nm: return c
    raise KeyError(nm + " under " + name(i))
def comp(i, t):
    for c in d[i].get("_components", []):
        co = d[c["__id__"]]
        if co.get("__type__") == t: return co
    return None
def size(i, w, h): d[i]["_contentSize"]["width"] = w; d[i]["_contentSize"]["height"] = h
def pos(i, x, y): a = d[i]["_trs"]["array"]; a[0] = x; a[1] = y
def active(i, v): d[i]["_active"] = v
def anchor(i, x, y): d[i]["_anchorPoint"]["x"] = x; d[i]["_anchorPoint"]["y"] = y
def sprite_off(i):
    co = comp(i, "cc.Sprite")
    if co is not None: co["_enabled"] = False
def label(i, fs=None, color=None, lh=None, align=None):
    co = comp(i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh or fs + 4
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None:
        d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}

root = child(1, "弹窗")
size(root, 718, 910); pos(root, 2, 49)
# 标题/关闭：标题已烘焙进底板
t = child(root, "标题"); sprite_off(t)
for k in kids(t): sprite_off(k) if comp(k, "cc.Sprite") else None
cl = child(root, "关闭"); sprite_off(cl); size(cl, 62, 62); pos(cl, 300, 350)
# 用户信息
av = child(root, "头像"); pos(av, -254.5, 258); size(av, 102, 102)
mask = child(av, "mask"); size(mask, 102, 102); pos(mask, 0, 0)
img = child(mask, "img"); size(img, 102, 102); pos(img, 0, 0)
sprite_off(child(av, "外环"))
nick = child(root, "昵称"); anchor(nick, 0, 0.5); pos(nick, -172, 277); size(nick, 200, 38); label(nick, fs=30, lh=36, color=(247, 213, 148), align=0)
uid = child(root, "ID"); anchor(uid, 0, 0.5); pos(uid, -172, 233); size(uid, 240, 30); label(uid, fs=22, lh=26, color=(208, 188, 152), align=0)
for row, x, y, col in (("金币行", 191, 272, (246, 220, 175)), ("钻石行", 192, 215, (234, 226, 212))):
    r = child(root, row); pos(r, x, y); size(r, 240, 44)
    num = child(r, "数量"); anchor(num, 1, 0.5); pos(num, 110, 0); size(num, 150, 40); label(num, fs=27, lh=32, color=col)
    active(child(r, "图标"), False)
role = child(root, "角色"); pos(role, -254, 182); size(role, 96, 36); sprite_off(role)
rt = child(role, "文字"); size(rt, 96, 36); pos(rt, 0, 0); label(rt, fs=20, lh=24, color=(247, 216, 158), align=1)
active(child(root, "上级"), False); active(child(root, "上级名"), False)
sprite_off(child(root, "分隔线"))

# 档位
holder = child(root, "档位容器"); pos(holder, 7, -49.5); size(holder, 650, 342)
tpl = child(holder, "档位"); size(tpl, 152, 163); pos(tpl, -249, 89.5)
for c in ("卡底", "选中"):
    n = child(tpl, c); size(n, 152, 163); pos(n, 0, 0)
gem = child(tpl, "钻石"); size(gem, 76, 61); pos(gem, 0, 23)
small = child(tpl, "小钻"); size(small, 20, 16); pos(small, 0, -40)
num = child(tpl, "数量"); size(num, 100, 34); pos(num, 0, -40); label(num, fs=26, lh=32, color=(247, 226, 184), align=1)

# 确认按钮：金钮已烘焙进底板，保留点击区
ok = child(root, "确认"); sprite_off(ok); size(ok, 588, 84); pos(ok, 1, -295)
active(child(ok, "文字"), False)
tip = child(root, "提示"); pos(tip, 0, -391); size(tip, 640, 34); label(tip, fs=20, lh=26, color=(232, 204, 148), align=1)

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("panelExchangeStone patched")
