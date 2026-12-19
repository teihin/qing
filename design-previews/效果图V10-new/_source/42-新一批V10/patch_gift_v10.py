# -*- coding: utf-8 -*-
import json, os
ROOT = "/Volumes/SSD/qing"
HERE = os.path.dirname(__file__)
P = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
RP = os.path.join(ROOT, "assets/resources/Prefabs/赠送记录对象.prefab")
IDS = json.load(open(os.path.join(HERE, "gift_asset_uuids.json")))
CFROW = json.load(open(os.path.join(ROOT, "assets/V10/04-我的/coinflow/cf_row.png.meta"), encoding="utf-8"))
CFROW_SF = list(CFROW["subMetas"].values())[0]["uuid"]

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
def set_sf(d, i, sf):
    co = comp(d, i, "cc.Sprite")
    if co is not None: co["_spriteFrame"] = {"__uuid__": sf, "__expectedType__": "cc.SpriteFrame"}
def label(d, i, fs=None, color=None, align=None, lh=None, outline=False):
    co = comp(d, i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs; co["_lineHeight"] = lh or fs + 6
    if align is not None: co["_N$horizontalAlign"] = align
    if color is not None: d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    if not outline:
        ol = comp(d, i, "cc.LabelOutline")
        if ol: ol["_enabled"] = False

d = load(P)
S = 2159
assert nm(d, S) == "赠送"
sprite_off(d, S); widget_off(d, S); size(d, S, 750, 1624); pos(d, S, 0, 0)
plate = child(d, S, "V8赠送中下背景")
set_sf(d, plate, IDS["plate"]["sf"]); active(d, plate, True); widget_off(d, plate); size(d, plate, 750, 1624); pos(d, plate, 0, 0)
for hide in ("赠送标题_941x412", "V7赠送主视觉", "V7赠送记录标题", "标题"):
    active(d, child(d, S, hide), False)
# 顶栏关闭按钮（返回圆钮已烘焙进底板）
tt = child(d, S, "title"); sprite_off(d, tt); widget_off(d, tt); size(d, tt, 750, 120); pos(d, tt, 0, 752)
cl = child(d, tt, "关闭上上层"); sprite_off(d, cl); widget_off(d, cl); size(d, cl, 64, 64); pos(d, cl, -327, 18); active(d, cl, True)
for c in kids(d, cl): active(d, c, False)
active(d, child(d, tt, "赠送_受赠记录"), False)

# 操作区（逻辑 750x1624 坐标）
op = child(d, S, "操作"); widget_off(d, op); size(d, op, 750, 1624); pos(d, op, 0, 0)
active(d, child(d, op, "垫底长"), False)
for hide in ("图标_ID", "图标_赠送金额", "图标_交易密码"):
    active(d, child(d, op, hide), False)
# 三个输入框：底板已烘焙图标/静态标签/黑金胶囊底，只留 EditBox 文本区
for row_name, eb_name, ph, ly, phs in (
        ("用户id", "用户id", "请输入对方ID", 340, 340),
        ("金额", "金额", "请输入赠送金额", 242, 242),
        ("V7交易密码", "V7交易密码", "请输入交易密码", 145, 145)):
    eb = child(d, op, eb_name)
    widget_off(d, eb); size(d, eb, 350, 56); pos(d, eb, 120, ly); active(d, eb, True)
    # 背景/旧示意节点：第一个 BACKGROUND_SPRITE 在 op 直属；本 EditBox 内无背景
    for ch in kids(d, eb):
        cn = nm(d, ch)
        if cn in ("TEXT_LABEL", "PLACEHOLDER_LABEL"):
            widget_off(d, ch); anchor(d, ch, 0, 0.5); size(d, ch, 350, 56); pos(d, ch, -175, 0)
            label(d, ch, fs=26, lh=32, color=(242, 230, 212) if cn == "TEXT_LABEL" else (200, 188, 174), align=0)
            for g in kids(d, ch):
                if nm(d, g).startswith("V8占位图"): active(d, g, False)
        elif cn == "线条":
            active(d, ch, False)
    # EditBox 内部编辑器组件引用不变
for bg in ("BACKGROUND_SPRITE",):
    pass
for c in list(op and kids(d, op)):
    if nm(d, c) == "BACKGROUND_SPRITE":
        active(d, c, False)
# 静态标签节点隐藏（进底板）
for nmhide in ("New Label", "New Sprite(Splash)", "标签_赠送金额", "标签_交易密码", "分隔线"):
    try: active(d, child(d, op, nmhide), False)
    except KeyError: pass
# op 下各 EditBox 子节点中的静态标签与分隔线
for ebname in ("用户id", "金额", "V7交易密码"):
    eb = child(d, op, ebname)
    for ch in kids(d, eb):
        if nm(d, ch) not in ("TEXT_LABEL", "PLACEHOLDER_LABEL", "线条"):
            active(d, ch, False)
# 确认赠送按钮：金钮与美术字已烘焙，只留透明点击区
ok = child(d, op, "提交赠送"); sprite_off(d, ok); widget_off(d, ok); size(d, ok, 585, 82); pos(d, ok, 1.5, 16); active(d, ok, True)
for c in kids(d, ok): active(d, c, False)

# 列表
lst = child(d, S, "赠送记录列表")
sprite_off(d, lst); widget_off(d, lst); size(d, lst, 698, 386); pos(d, lst, 0, -417)
view = child(d, lst, "view"); widget_off(d, view); size(d, view, 698, 386); pos(d, view, 0, 0)
cont = child(d, view, "content"); size(d, cont, 698, 386); pos(d, cont, 0, 193)
lay = comp(d, cont, "cc.Layout")
lay["_N$layoutType"] = 2; lay["_N$cellSize"] = {"__type__": "cc.Size", "width": 690, "height": 84}
lay["_N$spacingX"] = 0; lay["_N$spacingY"] = 10; lay["_N$paddingLeft"] = 4; lay["_N$paddingRight"] = 4
lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0; lay["_resize"] = 1

# 分页
pg = child(d, S, "分页")
sprite_off(d, pg); widget_off(d, pg); size(d, pg, 750, 1624); pos(d, pg, 0, 0)
lpg = comp(d, pg, "cc.Layout")
if lpg: lpg["_enabled"] = False
for nmb, cx, cy, w, h in (("首页", 118, 1464, 66, 54), ("上一页", 218, 1464, 66, 54),
                           ("下一页", 527, 1464, 66, 54), ("尾页", 628, 1464, 68, 54)):
    b = child(d, pg, nmb); sprite_off(d, b); widget_off(d, b); size(d, b, w, h); pos(d, b, cx - 375, 812 - cy); active(d, b, True)
    for c in kids(d, b): active(d, c, False)
pb = child(d, pg, "页码底"); set_sf(d, pb, IDS["pill"]["sf"]); widget_off(d, pb); size(d, pb, 185, 80); pos(d, pb, 0.5, 812 - 1468); active(d, pb, True)
num = child(d, pg, "页码"); widget_off(d, num); size(d, num, 170, 56); pos(d, num, 0.5, 812 - 1465)
label(d, num, fs=32, lh=40, color=(60, 32, 10), align=1)
save(P, d)
print("panelMain gift patched")

# ---------- 赠送记录行 prefab ----------
r = load(RP)
rr = 1
size(r, rr, 690, 84)
sp = comp(r, rr, "cc.Sprite")
if sp: sp["_spriteFrame"] = {"__uuid__": CFROW_SF, "__expectedType__": "cc.SpriteFrame"}
w = comp(r, rr, "cc.Widget")
if w: w["_enabled"] = False
active(r, child(r, rr, "line"), False)
active(r, child(r, rr, "头像"), False)
active(r, child(r, rr, "头像2"), False)
active(r, child(r, rr, "arrow"), False)
# 旧 type 等隐藏
for old in ("type",):
    active(r, child(r, rr, old), False)
idn = child(r, rr, "id"); anchor(r, idn, 0, .5); size(r, idn, 230, 76); pos(r, idn, -310, 0)
label(r, idn, fs=22, lh=27, color=(242, 230, 210), align=0)
id2 = child(r, rr, "id2"); anchor(r, id2, 0, .5); size(r, id2, 210, 76); pos(r, id2, -85, 0)
label(r, id2, fs=22, lh=27, color=(242, 230, 210), align=0)
ct = child(r, rr, "count"); anchor(r, ct, .5, .5); size(r, ct, 150, 50); pos(r, ct, 119, 0)
label(r, ct, fs=26, lh=32, color=(255, 92, 72), align=1)
tm = child(r, rr, "time"); anchor(r, tm, .5, .5); size(r, tm, 190, 50); pos(r, tm, 258, 0)
label(r, tm, fs=22, lh=28, color=(238, 224, 198), align=1)
save(RP, r)
print("gift row prefab patched")
