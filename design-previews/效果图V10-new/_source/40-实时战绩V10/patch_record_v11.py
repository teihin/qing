# -*- coding: utf-8 -*-
"""实时战绩 V11（对照参考图 849×1851 逐像素量测）布局写入 panelGameView.prefab + 带入记录.prefab + 观战对象.prefab。"""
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
ra = d.p[root]["_trs"]["array"]; ra[2] = 1.0; ra[3] = 1.0
d.pos(root, 0, 0)
# 面板 580×1492：left17 right153 top34 bottom98（1624）；1334 时高度 1202
bg = d.child(root, "bg"); d.size(bg, 580, 1492); d.pos(bg, -68, -16)
d.widget(bg, alignFlags=45, top=34, bottom=98, left=17, right=153)
d.p[bg]["_opacity"] = 255

# 标题 540×112：水墨中心 y≈103 screen、x≈313 screen；节点顶 41
title = d.child(root, "战绩标题"); d.size(title, 540, 112); d.pos(title, -62, 715); d.widget(title, alignFlags=1, top=41); d.sprite_on(title)

# 表头 544×58：x 35..579 screen、top 190
thead = d.child(root, "表头"); d.size(thead, 544, 58); d.pos(thead, -68, 593); d.widget(thead, alignFlags=1, top=190); d.sprite_on(thead)
for nm, x in (("表头昵称", -197), ("表头带入", -52), ("表头积分", 85), ("表头倒计时", 221)):
    n = d.child(thead, nm, False)
    if n is not None: d.pos(n, x, 0); d.activate(n, False)

# 列表 544 宽，首行 top=265，行高 66，行距 9；底部留 12 给围观卡
lst = d.child(root, "战绩列表"); d.size(lst, 544, 840); d.pos(lst, -68, 127)
d.widget(lst, alignFlags=5, top=265, bottom=519, left=0, right=0)
view = d.child(lst, "view"); d.size(view, 544, 840); d.pos(view, 0, 0)
d.widget(view, alignFlags=45, top=0, bottom=0, left=0, right=0)
content = d.child(view, "content"); d.size(content, 544, 0); d.pos(content, 0, 420)
lay = d.comp(content, "cc.Layout")
lay["_layoutSize"]["width"] = 544; lay["_N$cellSize"]["width"] = 544; lay["_N$cellSize"]["height"] = 66
lay["_N$spacingY"] = 9; lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0
sb = d.child(lst, "V8滚动条", False)
if sb is not None: d.pos(sb, 274, 0)

# 围观卡 544×144：screen y 1117..1261 -> bottom 363
watch = d.child(root, "围观底板"); d.size(watch, 544, 144); d.pos(watch, -68, -377)
d.widget(watch, alignFlags=4, bottom=363); d.sprite_on(watch)
wc = d.child(watch, "V8观战人数", False)
if wc is not None: d.activate(wc, False)
# 围观头像行：卡片本地 x=66 头像中心、y≈94 -> 列表高 64，bottom=381
wlist = d.child(root, "围观列表"); d.size(wlist, 544, 84); d.pos(wlist, -68, -389)
d.widget(wlist, alignFlags=4, bottom=380)
wview = d.child(wlist, "view"); d.size(wview, 544, 84); d.pos(wview, 0, 0)
d.widget(wview, alignFlags=45, top=0, bottom=0, left=0, right=0)
wcontent = d.child(wview, "content"); d.size(wcontent, 544, 0); d.pos(wcontent, 0, 42)
wlay = d.comp(wcontent, "cc.Layout")
wlay["_layoutSize"]["width"] = 544; wlay["_N$cellSize"]["width"] = 210; wlay["_N$cellSize"]["height"] = 84
wlay["_N$spacingX"] = 10; wlay["_N$spacingY"] = 0
wlay["_N$paddingLeft"] = 16; wlay["_N$paddingRight"] = 0
wlay["_N$paddingTop"] = 0; wlay["_N$paddingBottom"] = 0

status = d.child(root, "V8列表状态"); d.size(status, 480, 40); d.pos(status, -68, 302); d.widget(status, alignFlags=1, top=490)
d.label(status, fs=22, lh=30, color=(214, 196, 164), overflow=2, align=1)

# 底部「接牌」行：screen 中心 y≈1318，开关轨道中心 x≈405.5
cuoc = d.child(root, "搓牌字"); d.size(cuoc, 88, 48); d.pos(cuoc, -287, -506); d.widget(cuoc, alignFlags=4, bottom=283); d.sprite_on(cuoc)
cuol = d.child(root, "搓牌线"); d.size(cuol, 210, 20); d.pos(cuol, -118, -506); d.widget(cuol, alignFlags=4, bottom=296); d.sprite_on(cuol)
sw = d.child(root, "搓牌开关"); d.size(sw, 120, 48); d.pos(sw, 30, -507); d.widget(sw, alignFlags=4, bottom=281)
swbg = d.child(sw, "Background"); d.size(swbg, 102, 40); d.pos(swbg, 0, 0); d.sprite_on(swbg)
knob = d.child(sw, "滑块"); d.size(knob, 40, 40); d.pos(knob, 31, 0); d.sprite_on(knob)
st = d.child(sw, "V8状态"); d.size(st, 100, 28); d.pos(st, 124, 11)
d.label(st, fs=24, lh=30, color=(244, 240, 232), overflow=2, align=1)
pr = d.child(sw, "V8价格"); d.size(pr, 100, 24); d.pos(pr, 124, -21)
d.label(pr, fs=18, lh=22, color=(166, 160, 152), overflow=2, align=1)

# 关闭按钮：中心 (554,69) -> x=179，top=45
close = d.child(root, "关闭上层"); d.size(close, 48, 48); d.pos(close, 179, 743); d.widget(close, alignFlags=1, top=45); d.sprite_on(close)
d.save()

# ---------- 带入记录.prefab ----------
f = os.path.join(ROOT, "assets/resources/Prefabs/带入记录.prefab")
d = Doc(f); r = 1
d.size(r, 544, 66); d.pos(r, 0, 0)
for nm in ("底", "V8结算底", "V8隔行", "V8本人底"):
    n = d.child(r, nm, False)
    if n is not None: d.size(n, 544, 66)
divn = d.child(r, "V8分隔", False)
if divn is not None: d.size(divn, 544, 54)
# 头像：行内中心 x=39，直径 46，ring 50
head = d.child(r, "head"); d.pos(head, -233, 0); d.size(head, 46, 46)
img = d.child(head, "img"); d.size(img, 46, 46); d.pos(img, 0, 0)
ring = d.child(r, "ring"); d.pos(ring, -233, 0); d.size(ring, 50, 50)
# 列：name 左缘 local 86；in 右对齐右缘 291.5；score 右对齐右缘 415；countdown 居中 local 497
nm = d.child(r, "name"); d.pos(nm, -132, 0); d.label(nm, fs=24, lh=30, color=(244, 240, 234), align=0, w=108, h=34, overflow=2)
inn = d.child(r, "in"); d.pos(inn, -35.5, 0); d.label(inn, fs=24, lh=30, color=(244, 240, 234), align=2, w=110, h=34, overflow=2)
sc = d.child(r, "score"); d.pos(sc, 78, 0); d.label(sc, fs=24, lh=30, color=(255, 255, 255), align=2, w=130, h=34, overflow=2)
cd = d.child(r, "countdown"); d.pos(cd, 225, 0); d.label(cd, fs=24, lh=30, color=(244, 240, 234), align=1, w=90, h=34, overflow=2)
leave = d.child(r, "V8离桌", False)
if leave is not None: d.pos(leave, -132, -22)
d.save()

# ---------- 观战对象.prefab ----------
f = os.path.join(ROOT, "assets/resources/Prefabs/观战对象.prefab")
d = Doc(f); r = 1
d.size(r, 210, 84); d.pos(r, 0, 0)
head = d.child(r, "head"); d.pos(head, -50, 0); d.size(head, 68, 68)
img = d.child(head, "img"); d.size(img, 68, 68); d.pos(img, 0, 0)
nm = d.child(r, "name"); d.anchor(nm, 0, 0.5); d.pos(nm, -7, 0)
d.label(nm, fs=25, lh=30, color=(246, 240, 230), align=0, w=140, h=34, overflow=2)
frame = d.child(r, "V8头像框", False)
if frame is not None: d.pos(frame, -50, 0); d.size(frame, 74, 74)
hf = d.child(head, "V8头像框", False)
if hf is not None: d.activate(hf, False)
d.save()
print("record v11 prefabs patched (measured)")
