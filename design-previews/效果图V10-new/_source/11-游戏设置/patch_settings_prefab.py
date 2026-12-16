# -*- coding: utf-8 -*-
import os, json, copy, shutil

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/11-游戏设置")
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameSettings.prefab")
IDS = json.load(open(os.path.join(SRC, "settings_ids.json"), encoding="utf-8"))["ids"]
MAT = {"__uuid__": "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}

with open(PREFAB, encoding="utf-8") as f:
    d = json.load(f)

def ref(i): return {"__id__": i}
def node_name(i): return d[i].get("_name", "")

def find_idx(start, path):
    parts = [p for p in path.split("/") if p]
    cur = start
    for part in parts:
        nxt = None
        for c in d[cur].get("_children", []) or []:
            if node_name(c["__id__"]) == part:
                nxt = c["__id__"]; break
        if nxt is None:
            raise KeyError("missing path %s under %s (at %s)" % (path, node_name(start), part))
        cur = nxt
    return cur

ROOT_IDX = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Node" and o.get("_name") == "panelGameSettings")

def N(path):
    return find_idx(ROOT_IDX, path)

def comps(idx, t):
    return [d[c["__id__"]] for c in d[idx].get("_components", []) or [] if d[c["__id__"]].get("__type__") == t]

def set_size(idx, w, h):
    d[idx]["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}

def set_pos(idx, x=None, y=None):
    arr = d[idx]["_trs"]["array"]
    if x is not None: arr[0] = x
    if y is not None: arr[1] = y

def set_anchor(idx, x=None, y=None):
    ap = d[idx]["_anchorPoint"]
    if x is not None: ap["x"] = x
    if y is not None: ap["y"] = y

def set_color(idx, r, g, b, a=255):
    d[idx]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

def set_sprite(idx, name, sliced=False, color=None, opacity=None):
    sp = comps(idx, "cc.Sprite")
    if not sp:
        raise KeyError("no Sprite on " + node_name(idx))
    for s in sp:
        s["_spriteFrame"] = {"__uuid__": IDS[name]["sf"]}
        s["_type"] = 1 if sliced else 0
        s["_sizeMode"] = 0
        s["_isTrimmedMode"] = False
        if color is not None:
            s["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3] if len(color) > 3 else 255}
    if opacity is not None:
        d[idx]["_opacity"] = opacity

def add_sprite(idx, name, sliced=False):
    sp = comps(idx, "cc.Sprite")
    if sp:
        set_sprite(idx, name, sliced); return
    comp = {"__type__": "cc.Sprite", "_name": "", "_objFlags": 0, "_enabled": True,
            "node": ref(idx), "_materials": [copy.deepcopy(MAT)],
            "_srcBlendFactor": 770, "_dstBlendFactor": 771,
            "_spriteFrame": {"__uuid__": IDS[name]["sf"]}, "_type": 1 if sliced else 0,
            "_sizeMode": 0, "_fillType": 0, "_fillCenter": {"__type__": "cc.Vec2", "x": 0, "y": 0},
            "_fillStart": 0, "_fillRange": 0, "_isTrimmedMode": False, "_atlas": None, "_id": ""}
    ci = len(d); d.append(comp)
    d[idx]["_components"].insert(0, ref(ci))

def set_label(idx, font=None, color=None, line=None, text=None, overflow=None):
    labs = comps(idx, "cc.Label")
    for l in labs:
        if font is not None:
            l["_fontSize"] = font
        if line is not None:
            l["_lineHeight"] = line
        elif font is not None:
            l["_lineHeight"] = int(round(font * 1.2))
        if text is not None:
            l["_string"] = text; l["_N$string"] = text
        if overflow is not None:
            l["_N$overflow"] = overflow
    if color is not None:
        set_color(idx, *color)

def set_outline(idx, width=1.4, color=(28, 9, 10)):
    for o in comps(idx, "cc.LabelOutline"):
        o["_enabled"] = True
        o["_width"] = width
        o["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}

def style_switch(path, on_color_label=(255, 246, 236), off_color_label=(230, 204, 170)):
    sw = N(path)
    for state, asset, labcolor, lx in (("开", "toggle_on", on_color_label, -22), ("关", "toggle_off", off_color_label, 22)):
        try:
            ch = find_idx(sw, state)
        except KeyError:
            continue
        set_sprite(ch, asset, sliced=False)
        set_size(ch, 104, 52)
        lab = find_idx(ch, "文字") if any(node_name(c["__id__"]) == "文字" for c in d[ch].get("_children", []) or []) else None
        if lab:
            set_label(lab, font=20, line=24, color=labcolor)
            set_outline(lab, 1.2)
            set_pos(lab, x=lx, y=0)
            set_size(lab, 38, 38)

def style_value_box(path, font=26, text_color=(246, 216, 166)):
    box = N(path)
    set_sprite(box, "value_box", sliced=True)
    # child label
    for ch in d[box].get("_children", []) or []:
        cidx = ch["__id__"]
        if comps(cidx, "cc.Label"):
            set_label(cidx, font=font, line=font + 4, color=text_color)

def style_quick_chips(prefix, count, text_on=(60, 36, 12), text_off=(255, 240, 220), font=22):
    for i in range(count):
        p = "创建规则弹窗/面板/%s_%d" % (prefix, i)
        try: chip = N(p)
        except KeyError: continue
        set_sprite(chip, "chip_off", sliced=True)
        set_size(chip, 116, 48)
        lab = find_idx(chip, "文字")
        set_label(lab, font=font, line=font + 4, color=text_off)

# ================================================================ root / bg / top bar
set_sprite(N("大厅背景"), "bg_settings", sliced=False)
d[N("暗化")]["_opacity"] = 80

top = N("顶栏")
set_size(top, 750, 92)
set_sprite(top, "topbar_bg", sliced=False)
ret = N("顶栏/返回")
set_size(ret, 96, 92)
arrow = N("顶栏/返回/箭头")
set_size(arrow, 42, 42)
set_sprite(arrow, "back_arrow", sliced=False)
title = N("顶栏/标题")
set_label(title, font=40, line=46, color=(255, 242, 220))
set_outline(title, 1.6, (40, 14, 12))

# ================================================================ tabs
tabs = N("页签")
set_size(tabs, 702, 68)
for wc in comps(tabs, "cc.Widget"):
    wc["_top"] = 102
for i, (asset, tx) in enumerate((("tab_on", (54, 32, 10)), ("tab_off", (222, 192, 150)))):
    tab = N("页签/页签_%d" % i)
    set_size(tab, 136, 68)
    set_sprite(tab, asset, sliced=True)
    lab = find_idx(tab, "文字")
    set_label(lab, font=26, line=30, color=tx)
    set_size(lab, 136, 68)
    set_outline(lab, 1.0, (70, 40, 18) if i == 0 else (28, 10, 12))

# ================================================================ pool card (卡片)
card = N("卡片")
set_sprite(card, "panel_bg", sliced=True)
for p in ("卡片", "规则卡片"):
    n = N(p)
    for wc in comps(n, "cc.Widget"):
        wc["_top"] = 180; wc["_bottom"] = 40
    set_sprite(n, "panel_bg", sliced=True)

for p, is_rule in (("卡片", False), ("规则卡片", True)):
    ic = N(p + "/卡片图标")
    set_size(ic, 46, 46)
    set_sprite(ic, "star_badge", sliced=False)
    for wc in comps(ic, "cc.Widget"):
        wc["_left"] = 26; wc["_top"] = 22
    t = N(p + "/卡片标题")
    set_label(t, font=36, line=42, color=(255, 242, 224))
    set_outline(t, 1.3, (30, 10, 12))
    for wc in comps(t, "cc.Widget"):
        wc["_left"] = 84
    s = N(p + "/卡片说明")
    set_label(s, font=22, line=26, color=(208, 176, 138))
    for wc in comps(s, "cc.Widget"):
        wc["_left"] = 84

# pool switch row
row = N("卡片/池总开关行")
set_sprite(row, "row_bg", sliced=True)
for wc in comps(row, "cc.Widget"):
    wc["_left"] = 24
    wc["_right"] = 24
set_label(N("卡片/池总开关行/名称"), font=26, line=30, color=(255, 242, 224))
set_outline(N("卡片/池总开关行/名称"), 1.2, (30, 10, 12))
set_label(N("卡片/池总开关行/说明"), font=16, line=20, color=(204, 172, 136))
style_switch("卡片/池总开关行/池总开关")

# pool scroll rows
for i in range(5):
    r = N("卡片/滚动/view/content/行_%d" % i)
    set_sprite(r, "row_bg", sliced=True)
    badge = N("卡片/滚动/view/content/行_%d/徽章" % i)
    set_size(badge, 46, 46); set_sprite(badge, "star_badge", sliced=False)
    nm = N("卡片/滚动/view/content/行_%d/名称" % i)
    set_label(nm, font=32, line=38, color=(255, 242, 226))
    set_outline(nm, 1.2, (30, 10, 12))
    style_switch("卡片/滚动/view/content/行_%d/开关_%d" % (i, i))
    box = N("卡片/滚动/view/content/行_%d/比例_%d" % (i, i))
    set_sprite(box, "value_box", sliced=True)
    set_size(box, 124, 52)
    set_label(find_idx(box, "数值"), font=26, line=30, color=(246, 214, 162))

set_label(N("卡片/滚动/view/content/牌型标题"), font=28, line=32, color=(255, 238, 214))
set_outline(N("卡片/滚动/view/content/牌型标题"), 1.2, (30, 10, 12))
set_label(N("卡片/滚动/view/content/底皮标题"), font=28, line=32, color=(255, 238, 214))
set_outline(N("卡片/滚动/view/content/底皮标题"), 1.2, (30, 10, 12))

for i in range(8):
    r = N("卡片/滚动/view/content/底皮行_%d" % i)
    set_sprite(r, "row_bg", sliced=True)
    badge = N("卡片/滚动/view/content/底皮行_%d/徽章" % i)
    set_size(badge, 46, 46); set_sprite(badge, "star_badge", sliced=False)
    nm = N("卡片/滚动/view/content/底皮行_%d/名称" % i)
    set_label(nm, font=28, line=34, color=(255, 240, 222))
    set_outline(nm, 1.2, (30, 10, 12))
    box = N("卡片/滚动/view/content/底皮行_%d/数量_%d" % (i, i))
    set_sprite(box, "value_box", sliced=True)
    set_size(box, 200, 52)
    set_label(find_idx(box, "数值"), font=26, line=30, color=(246, 214, 162))
    set_label(N("卡片/滚动/view/content/底皮行_%d/提示" % i), font=16, line=18, color=(196, 162, 128))

set_label(N("卡片/合计"), font=20, line=24, color=(214, 182, 146))

# rules card
set_label(N("规则卡片/汇总"), font=22, line=26, color=(242, 210, 164))
set_label(N("规则卡片/空提示"), font=22, line=26, color=(200, 168, 132))

btn_new = N("规则卡片/创建游戏规则")
set_sprite(btn_new, "btn_gold", sliced=True)
set_size(btn_new, 654, 92)
for wc in comps(btn_new, "cc.Widget"):
    wc["_bottom"] = 20; wc["_left"] = 24; wc["_right"] = 24
b_lab = find_idx(btn_new, "文字")
set_label(b_lab, font=32, line=38, color=(64, 36, 10), text="+ 创建游戏规则")
set_outline(b_lab, 1.0, (255, 240, 200))

row_t = N("规则卡片/滚动/view/content/规则行")
set_sprite(row_t, "row_bg", sliced=True)
badge = N("规则卡片/滚动/view/content/规则行/徽章")
set_size(badge, 34, 34); set_sprite(badge, "star_badge", sliced=False)
set_label(N("规则卡片/滚动/view/content/规则行/底皮"), font=32, line=38, color=(255, 242, 226))
set_outline(N("规则卡片/滚动/view/content/规则行/底皮"), 1.2, (30, 10, 12))

tidx = N("规则卡片/滚动/view/content/规则行/类型")
add_sprite(tidx, "tag_nine", sliced=False)
set_anchor(tidx, 0.5, 0.5)
set_pos(tidx, x=-75, y=86)
set_size(tidx, 108, 34)
set_label(tidx, font=20, line=24, color=(255, 234, 198), text="地九王")
for l in comps(tidx, "cc.Label"):
    l["_N$horizontalAlign"] = 1
# remove outline on tag label to keep clean
for o in comps(tidx, "cc.LabelOutline"):
    o["_enabled"] = False

delb = N("规则卡片/滚动/view/content/规则行/删除")
set_sprite(delb, "btn_red", sliced=True)
set_size(delb, 96, 48)
set_pos(delb, x=262, y=84)
set_label(find_idx(delb, "文字"), font=22, line=26, color=(255, 238, 224))

set_label(N("规则卡片/滚动/view/content/规则行/准入"), font=21, line=25, color=(216, 186, 152))
set_label(N("规则卡片/滚动/view/content/规则行/房间"), font=21, line=25, color=(206, 174, 138))

water = N("规则卡片/滚动/view/content/规则行/抽水")
set_sprite(water, "btn_dark", sliced=True)
set_size(water, 300, 64)
set_pos(water, x=0, y=-8)
set_label(find_idx(water, "文字"), font=24, line=28, color=(255, 240, 220))

dark = N("规则卡片/滚动/view/content/规则行/暗抽")
set_sprite(dark, "btn_dark", sliced=True)
set_size(dark, 300, 64)
set_label(find_idx(dark, "文字"), font=22, line=26, color=(255, 240, 220))

set_label(N("规则卡片/滚动/view/content/规则行/带入钻石"), font=22, line=26, color=(244, 198, 132))
set_outline(N("规则卡片/滚动/view/content/规则行/带入钻石"), 1.2, (40, 14, 12))

# ================================================================ percent dialog (弹窗)
pd = "弹窗/面板"
set_sprite(N(pd), "panel_bg", sliced=True)
set_label(N(pd + "/标题"), font=34, line=40, color=(255, 242, 224))
set_outline(N(pd + "/标题"), 1.4, (30, 10, 12))
set_label(N(pd + "/副标题"), font=24, line=28, color=(208, 176, 138))
inp = N(pd + "/输入")
bg = find_idx(inp, "BACKGROUND_SPRITE")
set_sprite(bg, "row_bg", sliced=True)
set_label(find_idx(inp, "TEXT_LABEL"), font=34, line=40, color=(255, 244, 226))
set_label(find_idx(inp, "PLACEHOLDER_LABEL"), font=28, line=34, color=(160, 130, 104))
for k in ("快捷5", "快捷10", "快捷20", "快捷25"):
    q = N(pd + "/" + k)
    set_sprite(q, "btn_dark", sliced=True)
    set_label(find_idx(q, "文字"), font=26, line=30, color=(255, 240, 220))
set_label(N(pd + "/提示"), font=20, line=24, color=(204, 174, 138))
cancel = N(pd + "/弹窗取消")
set_sprite(cancel, "btn_dark", sliced=True)
set_label(find_idx(cancel, "文字"), font=30, line=34, color=(255, 240, 220))
ok = N(pd + "/弹窗确定")
set_sprite(ok, "btn_gold", sliced=True)
set_label(find_idx(ok, "文字"), font=30, line=34, color=(64, 36, 10))
set_outline(find_idx(ok, "文字"), 1.0, (255, 240, 200))

# ================================================================ create dialog (创建规则弹窗)
cd = "创建规则弹窗/面板"
set_sprite(N(cd), "panel_bg", sliced=True)
t = N(cd + "/标题")
set_label(t, font=38, line=44, color=(255, 244, 228))
set_outline(t, 1.5, (36, 12, 12))
set_label(N(cd + "/副标题"), font=20, line=24, color=(210, 178, 142))
set_label(N(cd + "/底皮标题"), font=26, line=30, color=(255, 242, 224))
set_outline(N(cd + "/底皮标题"), 1.2, (30, 10, 12))
set_label(N(cd + "/底皮说明"), font=18, line=22, color=(204, 172, 136))

for i in range(5):
    chip = N(cd + "/底皮_%d" % i)
    set_sprite(chip, "chip_on" if i == 0 else "chip_off", sliced=True)
    nm = find_idx(chip, "名称")
    adm = find_idx(chip, "准入")
    on = (i == 0)
    set_label(nm, font=25, line=30, color=(58, 34, 12) if on else (255, 242, 224))
    set_label(adm, font=17, line=21, color=(78, 50, 22) if on else (204, 174, 138))
    for n2 in (nm, adm):
        for o in comps(n2, "cc.LabelOutline"):
            o["_enabled"] = False

for rowp, swp, nm, desc in (("地九王行", "地九王开关", "地九王", "开启后按地九王规则结算"),
                             ("同步带入钻石行", "同步带入钻石开关", "同步带入钻石", None)):
    r = N(cd + "/" + rowp)
    set_sprite(r, "row_bg", sliced=True)
    set_label(find_idx(r, "名称"), font=26, line=30, color=(255, 242, 224))
    set_outline(find_idx(r, "名称"), 1.2, (30, 10, 12))
    set_label(find_idx(r, "说明"), font=18, line=22, color=(204, 172, 136))
    style_switch(cd + "/" + rowp + "/" + swp)

for prefix, title_name, desc_name, right_name in (("抽水", "抽水标题", "抽水说明", "抽水右侧"), ("暗抽", "暗抽标题", "暗抽说明", "暗抽右侧")):
    set_label(N(cd + "/" + title_name), font=26, line=30, color=(255, 242, 224))
    set_outline(N(cd + "/" + title_name), 1.2, (30, 10, 12))
    set_label(N(cd + "/" + desc_name), font=18, line=22, color=(204, 172, 136))
    set_label(N(cd + "/" + right_name), font=18, line=22, color=(204, 172, 136))
    for b in ("减", "加"):
        bn = N(cd + "/" + prefix + b)
        set_sprite(bn, "value_box", sliced=True)
        set_size(bn, 64, 64)
        set_label(find_idx(bn, "文字"), font=36, line=40, color=(255, 238, 214))
    vb = N(cd + "/" + prefix + "值")
    set_sprite(vb, "value_box", sliced=True)
    set_label(find_idx(vb, "数值"), font=40, line=46, color=(246, 212, 156))

style_quick_chips("抽水快捷", 5)
style_quick_chips("暗抽快捷", 5)
set_label(N(cd + "/抽水提示"), font=18, line=22, color=(200, 168, 134))
set_label(N(cd + "/暗抽提示"), font=18, line=22, color=(200, 168, 134))

stats = N(cd + "/自动信息")
set_sprite(stats, "row_bg", sliced=True)
for lbl, val in (("准入", "准入值"), ("人数", "人数值"), ("时长", "时长值")):
    set_label(find_idx(stats, lbl), font=18, line=22, color=(204, 172, 136))
    set_label(find_idx(stats, val), font=28, line=34, color=(255, 242, 224))

set_label(N(cd + "/创建提示"), font=18, line=22, color=(204, 172, 136))
set_label(N(cd + "/房费提示"), font=18, line=24, color=(204, 172, 136))
set_outline(N(cd + "/房费提示"), 1.0, (30, 10, 12))
c_cancel = N(cd + "/创建规则取消")
set_sprite(c_cancel, "btn_dark", sliced=True)
set_label(find_idx(c_cancel, "文字"), font=30, line=34, color=(255, 240, 220))
c_ok = N(cd + "/创建规则确认")
set_sprite(c_ok, "btn_gold", sliced=True)
c_ok_lab = find_idx(c_ok, "文字")
set_label(c_ok_lab, font=30, line=34, color=(64, 36, 10))
set_outline(c_ok_lab, 1.0, (255, 240, 200))

# ================================================================ delete dialog (删除规则弹窗)
dd = "删除规则弹窗/面板"
set_sprite(N(dd), "panel_bg", sliced=True)
set_label(N(dd + "/标题"), font=34, line=40, color=(255, 242, 224))
set_outline(N(dd + "/标题"), 1.4, (30, 10, 12))
set_label(N(dd + "/副标题"), font=20, line=24, color=(208, 176, 138))
set_sprite(N(dd + "/规则摘要"), "row_bg", sliced=True)
set_label(N(dd + "/规则摘要/名称"), font=24, line=28, color=(255, 240, 220))
set_label(N(dd + "/规则摘要/准入摘要"), font=18, line=22, color=(206, 174, 138))
set_label(N(dd + "/规则摘要/收益摘要"), font=18, line=22, color=(206, 174, 138))
set_label(N(dd + "/警告"), font=18, line=24, color=(214, 176, 140))
set_label(N(dd + "/提示"), font=18, line=22, color=(255, 140, 120))
d_cancel = N(dd + "/删除规则取消")
set_sprite(d_cancel, "btn_dark", sliced=True)
set_label(find_idx(d_cancel, "文字"), font=28, line=32, color=(255, 240, 220))
d_ok = N(dd + "/删除规则确认")
set_sprite(d_ok, "btn_red", sliced=True)
set_label(find_idx(d_ok, "文字"), font=28, line=32, color=(255, 238, 224))

# global LabelOutline darken from blue to wine
for o in d:
    if o.get("__type__") == "cc.LabelOutline":
        c = o.get("_color") or {}
        if c.get("b", 0) > c.get("r", 0):
            o["_color"] = {"__type__": "cc.Color", "r": 30, "g": 10, "b": 12, "a": 255}

# create dialog bottom group (compact baseline -40 to match V10)
for nm, yy in [("同步带入钻石行", -278), ("自动信息", -358), ("创建提示", -412),
               ("房费提示", -450), ("创建规则取消", -520), ("创建规则确认", -520)]:
    set_pos(N(cd + "/" + nm), y=yy)

with open(PREFAB, "w", encoding="utf-8") as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
print("patched", PREFAB)
