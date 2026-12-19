# -*- coding: utf-8 -*-
"""实时战绩 V10 新图布局写入 panelGameView.prefab + 带入记录.prefab + 观战对象.prefab。"""
import json, os
ROOT = "/Volumes/SSD/qing"

class Doc:
    def __init__(self, path):
        self.path = path; self.p = json.load(open(path, encoding="utf-8"))
    def name(self, i): return self.p[i].get("_name", "")
    def kids(self, i): return [c["__id__"] for c in self.p[i].get("_children", [])]
    def child(self, i, nm, required=True):
        for c in self.kids(i):
            if self.name(c) == nm: return c
        if required: raise KeyError(nm + " under " + self.name(i))
        return None
    def path(self, i, segs):
        cur = i
        for s in segs: cur = self.child(cur, s)
        return cur
    def find_named(self, i, nm):
        if self.name(i) == nm: return i
        for c in self.kids(i):
            z = self.find_named(c, nm)
            if z is not None: return z
        return None
    def size(self, i, w, h):
        n = self.p[i]; n["_contentSize"]["width"] = w; n["_contentSize"]["height"] = h
        n["_trs"]["array"][2] = 1.0; n["_trs"]["array"][3] = 1.0
    def pos(self, i, x, y):
        a = self.p[i]["_trs"]["array"]; a[0] = x; a[1] = y
    def anchor(self, i, x, y):
        self.p[i]["_anchorPoint"]["x"] = x; self.p[i]["_anchorPoint"]["y"] = y
    def comp(self, i, t):
        for c in self.p[i].get("_components", []):
            co = self.p[c["__id__"]]
            if co["__type__"] == t: return co
        return None
    def label(self, i, fs=None, lh=None, color=None, align=None, w=None, h=None, overflow=None):
        co = self.comp(i, "cc.Label")
        if fs is not None: co["_fontSize"] = fs
        if lh is not None: co["_lineHeight"] = lh
        if align is not None: co["_N$horizontalAlign"] = align
        if overflow is not None: co["_N$overflow"] = overflow
        if color is not None:
            self.p[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
        if w is not None: self.size(i, w, h)
    def widget(self, i, **kw):
        co = self.comp(i, "cc.Widget")
        for k, v in kw.items(): co["_" + k] = v
    def activate(self, i, act=True):
        self.p[i]["_active"] = act
    def sprite_on(self, i, w=None, h=None):
        co = self.comp(i, "cc.Sprite")
        if co is not None: co["_enabled"] = True
        if w is not None: self.size(i, w, h)
    def save(self):
        json.dump(self.p, open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


# ---------- panelGameView.prefab : 实时战绩 ----------
d = Doc(os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab"))
root = d.find_named(1, "实时战绩")
# 整窗缩到约 80% 宽 × 74% 高，居中占大半屏；底板节点透明度 150 让牌桌透出
ra = d.p[root]["_trs"]["array"]; ra[2] = 0.84; ra[3] = 0.84
bg = d.child(root, "bg"); d.size(bg, 714, 1440); d.pos(bg, 0, 0); d.widget(bg, alignFlags=45, top=64, bottom=120, left=18, right=18)
d.p[bg]["_opacity"] = 150
thead = d.child(root, "表头"); d.size(thead, 670, 56); d.pos(thead, 1, 566); d.widget(thead, alignFlags=1, top=218)
d.sprite_on(thead)
title = d.child(root, "战绩标题"); d.size(title, 560, 96); d.pos(title, 0, 682); d.widget(title, alignFlags=1, top=82); d.sprite_on(title)
lst = d.child(root, "战绩列表"); d.size(lst, 670, 867); d.pos(lst, 1, 81.5); d.widget(lst, alignFlags=5, top=297, bottom=460)
view = d.child(lst, "view"); d.size(view, 670, 867); d.pos(view, 0, 0)
content = d.child(view, "content"); d.size(content, 670, 0); d.pos(content, 0, 433.5)
lay = d.comp(content, "cc.Layout")
lay["_layoutSize"]["width"] = 670; lay["_N$cellSize"]["width"] = 670; lay["_N$cellSize"]["height"] = 68
lay["_N$spacingY"] = 10; lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0
sb = d.child(lst, "V8滚动条", False)
if sb is not None: d.pos(sb, 336, 0)

watch = d.child(root, "围观底板"); d.size(watch, 670, 174); d.pos(watch, 1.5, -487); d.widget(watch, alignFlags=4, bottom=238); d.sprite_on(watch)
wc = d.child(watch, "V8观战人数", False)
if wc is not None: d.activate(wc, False)
wlist = d.child(root, "围观列表"); d.size(wlist, 620, 90); d.pos(wlist, 1.5, -524); d.widget(wlist, alignFlags=4, bottom=243)
wview = d.child(wlist, "view"); d.size(wview, 620, 90); d.pos(wview, 0, 0)
wcontent = d.child(wview, "content"); d.size(wcontent, 620, 0); d.pos(wcontent, 0, 45)
wlay = d.comp(wcontent, "cc.Layout")
wlay["_layoutSize"]["width"] = 620; wlay["_N$cellSize"]["width"] = 180; wlay["_N$cellSize"]["height"] = 56
wlay["_N$spacingX"] = 10; wlay["_N$spacingY"] = 8; wlay["_N$paddingLeft"] = 14; wlay["_N$paddingTop"] = 4
wlay["_N$paddingBottom"] = 4; wlay["_N$paddingRight"] = 4

status = d.child(root, "V8列表状态"); d.size(status, 480, 40); d.pos(status, 1, 162); d.widget(status, alignFlags=1, top=630)
d.label(status, fs=22, lh=30, color=(202, 184, 156), overflow=2, align=1)

cuoc = d.child(root, "搓牌字"); d.size(cuoc, 80, 44); d.pos(cuoc, -272, -632); d.widget(cuoc, alignFlags=4, bottom=158); d.sprite_on(cuoc)
cuol = d.child(root, "搓牌线"); d.size(cuol, 240, 20); d.pos(cuol, -73, -639); d.widget(cuol, alignFlags=4, bottom=163); d.sprite_on(cuol)
sw = d.child(root, "搓牌开关"); d.size(sw, 120, 48); d.pos(sw, 122, -638); d.widget(sw, alignFlags=4, bottom=150)
swbg = d.child(sw, "Background"); d.size(swbg, 120, 44); d.pos(swbg, 0, 0); d.sprite_on(swbg)
knob = d.child(sw, "滑块"); d.size(knob, 42, 42); d.pos(knob, 30, 0); d.sprite_on(knob)
st = d.child(sw, "V8状态"); d.size(st, 120, 28); d.pos(st, 136, 12)
d.label(st, fs=19, lh=26, color=(238, 224, 200), overflow=2, align=1)
pr = d.child(sw, "V8价格"); d.size(pr, 120, 22); d.pos(pr, 136, -14)
d.label(pr, fs=14, lh=18, color=(158, 148, 136), overflow=2, align=1)
close = d.child(root, "关闭上层"); d.size(close, 48, 48); d.pos(close, 310, 726); d.widget(close, alignFlags=1, top=62); d.sprite_on(close)
d.save()

# ---------- 带入记录.prefab ----------
f = os.path.join(ROOT, "assets/resources/Prefabs/带入记录.prefab")
d = Doc(f); r = 1
d.size(r, 670, 68); d.pos(r, 0, 0)
for nm in ("底", "V8结算底", "V8隔行", "V8本人底"):
    n = d.child(r, nm, False)
    if n is not None: d.size(n, 670, 68)
divn = d.child(r, "V8分隔", False)
if divn is not None: d.size(divn, 670, 48)
head = d.child(r, "head"); d.pos(head, -291, 0); d.size(head, 56, 56)
img = d.child(head, "img"); d.size(img, 56, 56); d.pos(img, 0, 0)
ring = d.child(r, "ring"); d.pos(ring, -291, 0); d.size(ring, 62, 62)
# 昵称左缘 -253 位于头像右缘(-263)外 10px，避免被头像遮挡
nm = d.child(r, "name"); d.pos(nm, -194, 0); d.label(nm, fs=22, lh=28, color=(242, 226, 202), align=0, w=118, h=34, overflow=2)
inn = d.child(r, "in"); d.pos(inn, -19, 0); d.label(inn, fs=22, lh=28, color=(240, 228, 208), align=1, w=110, h=34, overflow=2)
sc = d.child(r, "score"); d.pos(sc, 135, 0); d.label(sc, fs=22, lh=28, color=(255, 255, 255), align=1, w=130, h=34, overflow=2)
cd = d.child(r, "countdown"); d.pos(cd, 280, 0); d.label(cd, fs=22, lh=28, color=(240, 228, 208), align=1, w=100, h=34, overflow=2)
leave = d.child(r, "V8离桌", False)
if leave is not None: d.pos(leave, -160, -20)
d.save()

# ---------- 观战对象.prefab ----------
f = os.path.join(ROOT, "assets/resources/Prefabs/观战对象.prefab")
d = Doc(f); r = 1
d.size(r, 180, 56); d.pos(r, 0, 0)
head = d.child(r, "head"); d.pos(head, -54, 0); d.size(head, 46, 46)
img = d.child(head, "img"); d.size(img, 46, 46); d.pos(img, 0, 0)
nm = d.child(r, "name"); d.anchor(nm, 0, 0.5); d.pos(nm, -8, 0); d.label(nm, fs=22, lh=28, color=(246, 232, 208), align=0, w=120, h=32, overflow=2)
frame = d.child(r, "V8头像框", False)
if frame is not None: d.pos(frame, -54, 0); d.size(frame, 48, 48)
# 隐藏 head 下的旧大框
hf = d.child(head, "V8头像框", False)
if hf is not None: d.activate(hf, False)
d.save()
print("record prefabs patched")
