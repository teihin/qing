# -*- coding: utf-8 -*-
"""把 panelGameSettings.prefab 按 V13 三张效果图重排（保留全部脚本节点契约）。"""
import os, json, copy

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/11-游戏设置-V13")
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameSettings.prefab")
IDS = json.load(open(os.path.join(SRC, "settings_ids_v13.json"), encoding="utf-8"))["ids"]
MAT = {"__uuid__": "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}

d = json.load(open(PREFAB, encoding="utf-8"))
ROOT_IDX = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Node" and o.get("_name") == "panelGameSettings")

def ref(i): return {"__id__": i}
def nm(i): return d[i].get("_name", "")
def find_idx(start, path):
    cur = start
    for part in [p for p in path.split("/") if p]:
        nxt = None
        for c in d[cur].get("_children", []) or []:
            if nm(c["__id__"]) == part:
                nxt = c["__id__"]; break
        if nxt is None: raise KeyError("missing %s under %s (at %s)" % (path, nm(start), part))
        cur = nxt
    return cur
def N(path): return find_idx(ROOT_IDX, path)
def comps(idx, t):
    return [d[c["__id__"]] for c in d[idx].get("_components", []) or [] if d[c["__id__"]].get("__type__") == t]
def comp(idx, t):
    cs = comps(idx, t); return cs[0] if cs else None

def set_size(i, w, h):
    d[i]["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}
def set_pos(i, x=None, y=None):
    a = d[i]["_trs"]["array"]
    if x is not None: a[0] = x
    if y is not None: a[1] = y
def set_anchor(i, x=None, y=None):
    ap = d[i]["_anchorPoint"]
    if x is not None: ap["x"] = x
    if y is not None: ap["y"] = y
def set_color(i, r, g, b, a=255):
    d[i]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}
def set_active(i, v): d[i]["_active"] = v
def set_opacity(i, v): d[i]["_opacity"] = v

def set_sprite(i, asset, sliced=False):
    sps = comps(i, "cc.Sprite")
    for s in sps:
        s["_spriteFrame"] = {"__uuid__": IDS[asset]["sf"]}
        s["_type"] = 1 if sliced else 0
        s["_sizeMode"] = 0
        s["_isTrimmedMode"] = False
        s["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

def ensure_sprite(i, asset, sliced=False):
    sps = comps(i, "cc.Sprite")
    if sps:
        set_sprite(i, asset, sliced); return
    template = comp(N("顶栏"), "cc.Sprite")
    co = copy.deepcopy(template)
    co["node"] = ref(i)
    co["_spriteFrame"] = {"__uuid__": IDS[asset]["sf"]}
    co["_type"] = 1 if sliced else 0
    co["_sizeMode"] = 0
    co["_isTrimmedMode"] = False
    ci = len(d); d.append(co)
    d[i]["_components"].insert(0, ref(ci))

def set_label(i, font=None, line=None, color=None, text=None, align=None, wrap=False, enabled=True):
    for l in comps(i, "cc.Label"):
        l["_enabled"] = enabled
        if font is not None: l["_fontSize"] = font
        if line is not None: l["_lineHeight"] = line
        elif font is not None: l["_lineHeight"] = int(round(font * 1.18))
        if text is not None:
            l["_string"] = text; l["_N$string"] = text
        if align is not None: l["_N$horizontalAlign"] = align
        l["_enableWrapText"] = wrap
        l["_N$verticalAlign"] = 1
    if color is not None: set_color(i, *color)
def disable_label(i):
    for l in comps(i, "cc.Label"): l["_enabled"] = False
    for o in comps(i, "cc.LabelOutline"): o["_enabled"] = False
def set_outline(i, width=1.1, color=(24, 8, 10), enabled=True):
    for o in comps(i, "cc.LabelOutline"):
        o["_enabled"] = enabled
        o["_width"] = width
        o["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}

def set_widget(i, flags, left=None, right=None, top=None, bottom=None, hc=None, vc=None):
    w = comp(i, "cc.Widget")
    if not w:
        w = {"__type__": "cc.Widget", "_name": "", "_objFlags": 0, "_enabled": True, "node": ref(i),
             "_target": None, "_alignMode": 1}
        ci = len(d); d.append(w); d[i].setdefault("_components", []).append(ref(ci))
    w["_enabled"] = True
    w["_alignFlags"] = flags
    for k, v in (("_left", left), ("_right", right), ("_top", top), ("_bottom", bottom),
                 ("_horizontalCenter", hc), ("_verticalCenter", vc)):
        if v is not None: w[k] = v
    for k in ("_isAbsLeft", "_isAbsRight", "_isAbsTop", "_isAbsBottom"):
        if k not in w: w[k] = True
def widget_off(i):
    w = comp(i, "cc.Widget")
    if w: w["_enabled"] = False

def remove_child(parent, name):
    ch = d[parent].get("_children", []) or []
    d[parent]["_children"] = [c for c in ch if nm(c["__id__"]) != name]

def clone_sprite_node(src_idx, parent_idx, name):
    src = d[src_idx]
    n = copy.deepcopy(src)
    n["_name"] = name; n["_children"] = []; n["_components"] = []
    ni = len(d); d.append(n)
    for c in src.get("_components", []) or []:
        co = copy.deepcopy(d[c["__id__"]]); co["node"] = ref(ni)
        ci = len(d); d.append(co); n["_components"].append(ref(ci))
    d[parent_idx].setdefault("_children", []).append(ref(ni))
    return ni

def style_toggle(path, w=116, h=50, lab_x=26, font=18):
    sw = N(path)
    set_size(sw, w, h); set_pos(sw, None, 0)
    for state, asset, lx in (("开", "toggle_on_v13", -lab_x), ("关", "toggle_off_v13", lab_x)):
        ch = find_idx(sw, state)
        set_size(ch, w, h); set_pos(ch, 0, 0)
        set_sprite(ch, asset, sliced=False)
        lab = find_idx(ch, "文字")
        set_size(lab, 38, 38); set_pos(lab, lx, 0)
        set_label(lab, font=font, line=font + 4, color=(255, 246, 236) if state == "开" else (236, 226, 212), align=1)
        set_outline(lab, 1.0, (32, 8, 10))

# ================================================================ 根 / 背景 / 顶栏
root = ROOT_IDX
set_size(root, 750, 1334)
bg = N("大厅背景")
set_sprite(bg, "bg_settings_v13", sliced=False)
set_size(bg, 750, 1624); set_pos(bg, 0, -145)
set_widget(bg, 45, left=0, right=0, top=0, bottom=0)
set_active(N("暗化"), False)

top = N("顶栏")
set_size(top, 750, 128); set_sprite(top, "topbar_settings_v13", sliced=False)
set_widget(top, 41, left=0, right=0, top=0)
set_pos(top, 0, 603)
ret = N("顶栏/返回")
set_size(ret, 96, 92)
set_widget(ret, 17, hc=-325)
set_active(N("顶栏/返回/箭头"), False)
set_active(N("顶栏/标题"), False)

# ================================================================ 页签
tabs = N("页签")
set_size(tabs, 750, 60)
set_widget(tabs, 41, left=0, right=0, top=106)
set_pos(tabs, 0, 569)
for i, (asset, tx, x) in enumerate((("tab_on_v13", 1, -275), ("tab_off_v13", 1, -105))):
    tab = N("页签/页签_%d" % i)
    set_size(tab, 164, 60); set_pos(tab, x, 0)
    set_sprite(tab, asset, sliced=False)
    lab = find_idx(tab, "文字")
    set_size(lab, 164, 60); set_pos(lab, 0, 0)
    set_label(lab, font=25, line=30, color=(255, 246, 236) if i == 0 else (230, 206, 176), align=1)
    set_outline(lab, 1.0, (32, 8, 10))

# ================================================================ 奖池卡片（卡片）
card = N("卡片")
set_sprite(card, "panel_settings_v13", sliced=True)
set_size(card, 706, 1065)
set_widget(card, 45, left=22, right=22, top=185, bottom=84)
set_pos(card, 0, 0)

icon = N("卡片/卡片图标")
set_size(icon, 44, 44); set_sprite(icon, "star_badge_v13", sliced=False)
set_widget(icon, 9, left=34, top=18)
set_anchor(icon, 0.5, 0.5); set_pos(icon, 0, 0)

t_pool = N("卡片/卡片标题")
ensure_sprite(t_pool, "title_pool_v13", sliced=False)
disable_label(t_pool)
set_size(t_pool, 168, 49); set_anchor(t_pool, 0.5, 0.5)
set_widget(t_pool, 9, left=98, top=13); set_pos(t_pool, 0, 0)

sub = N("卡片/卡片说明")
set_label(sub, font=19, line=24, color=(216, 188, 152), align=0,
          text="各牌型比例与底皮奖池数量")
set_size(sub, 560, 28); set_anchor(sub, 0.5, 0.5)
set_widget(sub, 9, left=99, top=66); set_pos(sub, 0, 0)

swrow = N("卡片/池总开关行")
set_size(swrow, 660, 72); set_sprite(swrow, "row_switch_v13", sliced=True)
set_widget(swrow, 41, left=24, right=24, top=116); set_pos(swrow, 0, 0)
rnm = N("卡片/池总开关行/名称")
set_label(rnm, font=24, line=28, color=(255, 246, 236), align=0, text="奖池总开关")
set_anchor(rnm, 0, 0.5); set_pos(rnm, -282, 13); set_size(rnm, 320, 30); set_outline(rnm, 1.1)
rds = N("卡片/池总开关行/说明")
set_label(rds, font=15.5, line=19, color=(220, 190, 152), align=0, text="开启后不进池、不兑奖、不滚池")
set_anchor(rds, 0, 0.5); set_pos(rds, -282, -15); set_size(rds, 420, 22)
sw = N("卡片/池总开关行/池总开关")
style_toggle("卡片/池总开关行/池总开关")
set_pos(sw, 187, 0); set_size(sw, 116, 50)

scroll = N("卡片/滚动")
set_widget(scroll, 45, left=0, right=0, top=200, bottom=226)
set_size(scroll, 660, 639); set_pos(scroll, 0, 0)
view = N("卡片/滚动/view")
set_widget(view, 45, left=0, right=0, top=0, bottom=0)
set_size(view, 660, 639); set_pos(view, 0, 0)
content = N("卡片/滚动/view/content")
set_anchor(content, 0.5, 1)
set_size(content, 660, 1340); set_pos(content, 0, 320)
set_widget(content, 17, left=0, top=0)
lay = comp(content, "cc.Layout")
lay["_N$layoutType"] = 2
lay["_N$spacingY"] = 14
lay["_N$paddingTop"] = 12; lay["_N$paddingBottom"] = 20
lay["_N$paddingLeft"] = 0; lay["_N$paddingRight"] = 0
lay["_N$verticalDirection"] = 1
lay["_N$horizontalDirection"] = 0
lay["_layoutSize"] = {"__type__": "cc.Size", "width": 660, "height": 1340}

ptitle = N("卡片/滚动/view/content/牌型标题")
set_size(ptitle, 660, 32); set_label(ptitle, font=24, line=28, color=(255, 234, 190), align=0, text="牌型比例")
set_outline(ptitle, 1.1)

tier_names = ["天皇", "地皇", "朵皇", "朵朵", "单独丁儿皇"]
for i in range(5):
    base = "卡片/滚动/view/content/行_%d" % i
    r = N(base)
    set_size(r, 660, 81); set_sprite(r, "row_bg_v13", sliced=True)
    badge = find_idx(r, "徽章")
    set_size(badge, 38, 38); set_pos(badge, -298, 0); set_sprite(badge, "star_badge_v13", sliced=False)
    name = find_idx(r, "名称")
    set_label(name, font=28, line=34, color=(252, 244, 234), align=0, text=tier_names[i], enabled=True)
    set_outline(name, 1.1); set_anchor(name, 0, 0.5); set_pos(name, -272, 0); set_size(name, 320, 38)
    sws = find_idx(r, "开关_%d" % i)
    set_pos(sws, 120, 0); set_size(sws, 116, 50)
    for state, asset, lx in (("开", "toggle_on_v13", -26), ("关", "toggle_off_v13", 26)):
        ch = find_idx(sws, state)
        set_size(ch, 116, 50); set_pos(ch, 0, 0); set_sprite(ch, asset, sliced=False)
        lab = find_idx(ch, "文字")
        set_size(lab, 34, 34); set_pos(lab, lx, 0)
        set_label(lab, font=18, line=22, color=(255, 246, 236), align=1)
        set_outline(lab, 1.0, (32, 8, 10))
    box = find_idx(r, "比例_%d" % i)
    set_size(box, 122, 56); set_pos(box, 261, 0); set_sprite(box, "value_box_small_v13", sliced=False)
    val = find_idx(box, "数值")
    set_size(val, 122, 56); set_pos(val, 0, 0)
    set_label(val, font=24, line=28, color=(248, 218, 170), align=1)
    set_outline(val, 0.8, (24, 10, 8))

btitle = N("卡片/滚动/view/content/底皮标题")
set_size(btitle, 660, 36)
set_label(btitle, font=22, line=28, color=(255, 234, 190), align=0,
          text="底皮奖池数量（元 · 覆盖写入，上下滑动查看全部）")
set_outline(btitle, 1.1)

pool_names = ["底皮 0.1/0.3", "底皮 0.2/0.5", "底皮 1/3", "底皮 2/5",
              "底皮 5/10", "底皮 10/20", "底皮 20/40", "底皮 50/100"]
for i in range(8):
    base = "卡片/滚动/view/content/底皮行_%d" % i
    r = N(base)
    set_size(r, 660, 81); set_sprite(r, "row_bg_v13", sliced=True)
    badge = find_idx(r, "徽章")
    set_size(badge, 38, 38); set_pos(badge, -298, 0); set_sprite(badge, "star_badge_v13", sliced=False)
    name = find_idx(r, "名称")
    set_label(name, font=27, line=32, color=(252, 244, 234), align=0, text=pool_names[i])
    set_outline(name, 1.1); set_anchor(name, 0, 0.5); set_pos(name, -272, 0); set_size(name, 320, 36)
    box = find_idx(r, "数量_%d" % i)
    set_size(box, 190, 62); set_pos(box, 214, 0); set_sprite(box, "value_box_pool_v13", sliced=False)
    val = find_idx(box, "数值")
    set_size(val, 180, 30); set_pos(val, 0, 9)
    set_label(val, font=22, line=26, color=(248, 218, 170), align=1)
    set_outline(val, 0.8, (24, 10, 8))
    hint = find_idx(r, "提示")
    set_size(hint, 180, 18); set_pos(hint, 214, -18)
    set_label(hint, font=12.5, line=16, color=(210, 182, 148), align=1)

total = N("卡片/合计")
set_label(total, font=17.5, line=22, color=(222, 194, 158), align=1,
          text="奖池 club-678565 · 池未开启：不进池、不派奖，奖池配置不可修改")
set_size(total, 660, 26)
set_widget(total, 44, left=24, right=24, bottom=185); set_pos(total, 0, 0)

# ================================================================ 规则卡片
rcard = N("规则卡片")
set_sprite(rcard, "panel_settings_v13", sliced=True)
set_size(rcard, 706, 1045)
set_widget(rcard, 45, left=22, right=22, top=216, bottom=73); set_pos(rcard, 0, 0)

ricon = N("规则卡片/卡片图标")
set_size(ricon, 44, 44); set_sprite(ricon, "star_badge_v13", sliced=False)
set_widget(ricon, 9, left=34, top=18); set_anchor(ricon, 0.5, 0.5); set_pos(ricon, 0, 0)

rtitle = N("规则卡片/卡片标题")
ensure_sprite(rtitle, "title_rules_v13", sliced=False); disable_label(rtitle)
set_size(rtitle, 146, 44); set_anchor(rtitle, 0.5, 0.5)
set_widget(rtitle, 9, left=97, top=14); set_pos(rtitle, 0, 0)

rdesc = N("规则卡片/卡片说明")
set_label(rdesc, font=18.5, line=23, color=(226, 202, 168), align=0,
          text="创建后自动开房，满员/开局自动补房")
set_size(rdesc, 560, 26); set_widget(rdesc, 9, left=101, top=66); set_pos(rdesc, 0, 0)

# 两条细分隔线（静态装饰，克隆 卡片图标 的 Sprite+Widget）
for sname, top_y in (("分隔线_上", 114), ("分隔线_下", 170)):
    if any(nm(c["__id__"]) == sname for c in d[rcard].get("_children", []) or []):
        ln = find_idx(rcard, sname)
    else:
        ln = clone_sprite_node(N("规则卡片/卡片图标"), rcard, sname)
    set_sprite(ln, "line_h_v13", sliced=False)
    set_size(ln, 660, 4); set_anchor(ln, 0.5, 0.5)
    set_widget(ln, 41, left=24, right=24, top=top_y); set_pos(ln, 0, 0)

summ = N("规则卡片/汇总")
set_label(summ, font=20, line=25, color=(250, 224, 186), align=1,
          text="已创建 1 条规则 · 8 个房间")
set_size(summ, 660, 34)
set_widget(summ, 41, left=24, right=24, top=128); set_pos(summ, 0, 0)
set_outline(summ, 0.8, (30, 10, 10))

rscroll = N("规则卡片/滚动")
set_widget(rscroll, 45, left=0, right=0, top=176, bottom=118); set_size(rscroll, 660, 751); set_pos(rscroll, 0, 0)
rview = N("规则卡片/滚动/view")
set_widget(rview, 45, left=0, right=0, top=0, bottom=0); set_size(rview, 660, 751); set_pos(rview, 0, 0)
rcontent = N("规则卡片/滚动/view/content")
set_anchor(rcontent, 0.5, 1); set_size(rcontent, 660, 751); set_pos(rcontent, 0, 375)
widget_off(rcontent)

tpl = N("规则卡片/滚动/view/content/规则行")
set_size(tpl, 660, 238); set_pos(tpl, 0, -119); set_sprite(tpl, "rule_row_bg_v13", sliced=True)
set_active(tpl, False)

b = find_idx(tpl, "徽章"); set_size(b, 36, 36); set_pos(b, -300, 79); set_sprite(b, "star_badge_v13", sliced=False)
dipi = find_idx(tpl, "底皮")
set_label(dipi, font=28, line=34, color=(255, 242, 226), align=0, text="底皮20/40")
set_outline(dipi, 1.1); set_anchor(dipi, 0, 0.5); set_pos(dipi, -272, 77); set_size(dipi, 360, 40)
typ = find_idx(tpl, "类型")
set_pos(typ, -90, 77); set_size(typ, 96, 30); set_active(typ, False)
set_outline(typ, 0, enabled=False)
delb = find_idx(tpl, "删除")
set_size(delb, 110, 44); set_pos(delb, 267, 79); set_sprite(delb, "btn_delete_v13", sliced=False)
dl = find_idx(delb, "文字"); set_size(dl, 110, 44); set_pos(dl, 0, 0)
set_label(dl, font=20, line=24, color=(255, 246, 238), align=1); set_outline(dl, 0.8, (60, 6, 10))

admit = find_idx(tpl, "准入")
set_label(admit, font=20, line=24, color=(248, 238, 226), align=0, text="准入 1000 · 8 人 · 30 分钟")
set_anchor(admit, 0, 0.5); set_pos(admit, -320, 27); set_size(admit, 540, 28)

water = find_idx(tpl, "抽水")
set_size(water, 312, 52); set_pos(water, 0, -19); set_sprite(water, "water_pill_v13", sliced=False)
wl = find_idx(water, "文字"); set_size(wl, 312, 52); set_pos(wl, 0, 0)
set_label(wl, font=22, line=26, color=(252, 238, 216), align=1, text="抽水 0%"); set_outline(wl, 0.8, (30, 10, 10))

dark = find_idx(tpl, "暗抽")
set_size(dark, 312, 52); set_pos(dark, 162, -19); set_sprite(dark, "water_pill_v13", sliced=False)
dlab = find_idx(dark, "文字"); set_size(dlab, 312, 52); set_pos(dlab, 0, 0)
set_label(dlab, font=20, line=24, color=(252, 238, 216), align=1); set_outline(dlab, 0.8, (30, 10, 10))
set_active(dark, False)

room = find_idx(tpl, "房间")
set_label(room, font=20, line=24, color=(232, 204, 168), align=0, text="房间 8 个 · 满员/开局自动补房")
set_anchor(room, 0, 0.5); set_pos(room, -320, -81); set_size(room, 520, 28)

seat = find_idx(tpl, "带入钻石")
set_label(seat, font=18, line=22, color=(246, 204, 140), align=2, text="带入钻石")
set_outline(seat, 1.0, (40, 14, 12)); set_anchor(seat, 1, 0.5); set_pos(seat, 318, -81); set_size(seat, 220, 28)

empty = N("规则卡片/空提示")
set_label(empty, font=20, line=26, color=(222, 194, 158), align=1)
set_size(empty, 660, 751)
set_widget(empty, 45, left=24, right=24, top=176, bottom=118); set_pos(empty, 0, 0)

btn_new = N("规则卡片/创建游戏规则")
set_size(btn_new, 660, 88); set_sprite(btn_new, "btn_create_gold_v13", sliced=False)
set_widget(btn_new, 44, left=24, right=24, bottom=16); set_pos(btn_new, 0, 0)
set_active(find_idx(btn_new, "文字"), False)

# ================================================================ 修改奖池比例弹窗（保留业务节点）
pd_ = "弹窗/面板"
set_sprite(N(pd_), "panel_settings_v13", sliced=True)
set_size(N(pd_), 620, 560)
set_label(N(pd_ + "/标题"), font=32, line=38, color=(255, 240, 214), align=1); set_outline(N(pd_ + "/标题"), 1.2)
set_label(N(pd_ + "/副标题"), font=21, line=26, color=(220, 190, 154), align=1)
inp = N(pd_ + "/输入")
ipbg = find_idx(inp, "BACKGROUND_SPRITE")
set_sprite(ipbg, "row_switch_v13", sliced=True); set_size(ipbg, 380, 84)
set_label(find_idx(inp, "TEXT_LABEL"), font=32, line=38, color=(255, 244, 226), align=1)
set_label(find_idx(inp, "PLACEHOLDER_LABEL"), font=26, line=32, color=(158, 130, 104), align=1)
for k in ("快捷5", "快捷10", "快捷20", "快捷25"):
    q = N(pd_ + "/" + k)
    set_sprite(q, "quick_off_v13", sliced=False); set_size(q, 124, 56)
    set_label(find_idx(q, "文字"), font=24, line=28, color=(255, 242, 224), align=1); set_outline(find_idx(q, "文字"), 0.8)
set_label(N(pd_ + "/提示"), font=18, line=23, color=(218, 188, 152), align=1)
cancel = N(pd_ + "/弹窗取消")
set_sprite(cancel, "btn_cancel_v13", sliced=True); set_size(cancel, 220, 64)
set_label(find_idx(cancel, "文字"), font=28, line=34, color=(255, 244, 232), align=1); set_outline(find_idx(cancel, "文字"), 0.8)
ok = N(pd_ + "/弹窗确定")
set_sprite(ok, "btn_gold_v13", sliced=True); set_size(ok, 220, 64)
set_label(find_idx(ok, "文字"), font=28, line=34, color=(58, 34, 12), align=1); set_outline(find_idx(ok, "文字"), 0, enabled=False)

# ================================================================ 创建规则弹窗
cd = "创建规则弹窗/面板"
cpanel = N(cd)
set_sprite(cpanel, "dialog_bg_v13", sliced=False)
set_size(cpanel, 714, 914)
set_widget(cpanel, 18, left=0, right=0, top=0, bottom=0, hc=0, vc=0)
set_pos(cpanel, 0, 0)

title_c = N(cd + "/标题")
ensure_sprite(title_c, "title_create_v13", sliced=False); disable_label(title_c)
set_size(title_c, 286, 58); set_anchor(title_c, 0.5, 0.5); set_pos(title_c, 0, 404)

subc = N(cd + "/副标题")
set_label(subc, font=21.5, line=27, color=(246, 232, 210), align=1,
          text="可按底皮创建多条规则 · 创建后自动开房")
set_size(subc, 620, 30); set_pos(subc, 0, 358); set_outline(subc, 0.6, (42, 24, 18))

bt = N(cd + "/底皮标题")
set_label(bt, font=29, line=35, color=(255, 244, 230), align=0, text="底皮")
set_outline(bt, 1.2); set_anchor(bt, 0, 0.5); set_pos(bt, -324, 313); set_size(bt, 110, 38)
bd = N(cd + "/底皮说明")
set_label(bd, font=18, line=22, color=(238, 224, 204), align=0, text="准入由底皮自动推导")
set_anchor(bd, 0, 0.5); set_pos(bd, -240, 309); set_size(bd, 280, 24)

chip_x = [-276, -138, 0, 138, 276]
chip_names = ["1/3", "2/5", "5/10", "10/20", "20/40"]
chip_admits = ["准入 50", "准入 100", "准入 250", "准入 500", "准入 1000"]
for i in range(5):
    chip = N(cd + "/底皮_%d" % i)
    set_size(chip, 128, 76); set_pos(chip, chip_x[i], 247)
    set_sprite(chip, "chip_on_v13" if i == 0 else "chip_off_v13", sliced=False)
    nname = find_idx(chip, "名称")
    set_label(nname, font=23, line=28, color=(58, 34, 12) if i == 0 else (255, 246, 236),
              align=1, text=chip_names[i]); set_outline(nname, 0, enabled=False)
    set_size(nname, 120, 30); set_pos(nname, 0, 9)
    nadm = find_idx(chip, "准入")
    set_label(nadm, font=16.5, line=20, color=(78, 50, 22) if i == 0 else (242, 222, 196),
              align=1, text=chip_admits[i]); set_outline(nadm, 0, enabled=False)
    set_size(nadm, 120, 22); set_pos(nadm, 0, -18)

for rowp in ("地九王行", "同步带入钻石行"):
    r = N(cd + "/" + rowp)
    set_size(r, 668, 84); set_sprite(r, "dialog_row_v13", sliced=True)
    set_pos(r, 0, 152 if rowp == "地九王行" else -143)
    nname = find_idx(r, "名称")
    set_label(nname, font=27, line=32, color=(255, 246, 236), align=0,
              text="地九王" if rowp == "地九王行" else "同步带入钻石")
    set_outline(nname, 1.1); set_anchor(nname, 0, 0.5); set_pos(nname, -302, 13); set_size(nname, 380, 34)
    ndesc = find_idx(r, "说明")
    set_label(ndesc, font=17, line=21, color=(238, 218, 192), align=0,
              text="开启后按地九王规则结算" if rowp == "地九王行" else "带入/结算按 1 积分 = 1 钻同步扣退")
    set_anchor(ndesc, 0, 0.5); set_pos(ndesc, -302, -17); set_size(ndesc, 520, 24)
    swp = find_idx(r, "地九王开关" if rowp == "地九王行" else "同步带入钻石开关")
    set_size(swp, 128, 52); set_pos(swp, 266, 0)
    for state, asset, lx in (("开", "toggle_on_v13", -30), ("关", "toggle_off_v13", 30)):
        ch = find_idx(swp, state)
        set_size(ch, 128, 52); set_pos(ch, 0, 0); set_sprite(ch, asset, sliced=False)
        lab = find_idx(ch, "文字"); set_size(lab, 38, 38); set_pos(lab, lx, 0)
        set_label(lab, font=19, line=24, color=(255, 246, 236), align=1)
        set_outline(lab, 1.0, (32, 8, 10))
# 初始化可见状态：地九王开，同步带入关
for pth, on in (("地九王行/地九王开关", True), ("同步带入钻石行/同步带入钻石开关", False)):
    swp = N(cd + "/" + pth)
    set_active(find_idx(swp, "开"), on); set_active(find_idx(swp, "关"), not on)

wt = N(cd + "/抽水标题")
set_label(wt, font=29, line=35, color=(255, 244, 230), align=0, text="抽水比例")
set_outline(wt, 1.2); set_anchor(wt, 0, 0.5); set_pos(wt, -324, 86); set_size(wt, 200, 38)
wd = N(cd + "/抽水说明")
set_label(wd, font=18, line=22, color=(238, 224, 204), align=0, text="房间总水率 0~20%")
set_anchor(wd, 0, 0.5); set_pos(wd, -238, 84); set_size(wd, 260, 24)
wr = N(cd + "/抽水右侧")
set_label(wr, font=18, line=22, color=(238, 224, 204), align=2, text="0 = 不抽水")
set_anchor(wr, 1, 0.5); set_pos(wr, 324, 84); set_size(wr, 240, 24)

for bchar in ("减", "加"):
    bn = N(cd + "/抽水" + bchar)
    set_size(bn, 82, 62); set_pos(bn, -276 if bchar == "减" else 276, 25)
    set_sprite(bn, "step_btn_v13", sliced=False)
    lab = find_idx(bn, "文字"); set_size(lab, 82, 62); set_pos(lab, 0, 0)
    set_label(lab, font=34, line=38, color=(255, 246, 236), align=1, text="－" if bchar == "减" else "＋")
    set_outline(lab, 0.8)
vb = N(cd + "/抽水值")
set_size(vb, 388, 62); set_pos(vb, 0, 25); set_sprite(vb, "value_box_wide_v13", sliced=False)
vlab = find_idx(vb, "数值"); set_size(vlab, 388, 62); set_pos(vlab, 0, 0)
set_label(vlab, font=38, line=44, color=(250, 208, 132), align=1, text="5%")
set_outline(vlab, 1.0, (26, 10, 8))

q_x = [-272, -136, 0, 136, 272]
q_text = ["0%", "2%", "3%", "5%", "10%"]
for i in range(5):
    q = N(cd + "/抽水快捷_%d" % i)
    set_size(q, 122, 54); set_pos(q, q_x[i], -43)
    set_sprite(q, "quick_on_v13" if i == 3 else "quick_off_v13", sliced=False)
    lab = find_idx(q, "文字"); set_size(lab, 122, 54); set_pos(lab, 0, 0)
    set_label(lab, font=20, line=24, color=(60, 36, 12) if i == 3 else (255, 246, 236),
              align=1, text=q_text[i]); set_outline(lab, 0, enabled=False)

wtip = N(cd + "/抽水提示")
set_label(wtip, font=17.5, line=22, color=(234, 214, 188), align=1,
          text="抽水从每手输赢中按比例提取，进入合伙人分账。")
set_size(wtip, 660, 24); set_pos(wtip, 0, -82)

# 暗抽整组按新效果图移除（脚本按路径取不到节点时已判空；常量偏移同时归零）
for name in ["暗抽标题", "暗抽说明", "暗抽右侧", "暗抽减", "暗抽值", "暗抽加", "暗抽提示"] + ["暗抽快捷_%d" % i for i in range(5)]:
    try: remove_child(N(cd), name)
    except KeyError: pass

stats = N(cd + "/自动信息")
set_size(stats, 668, 68); set_pos(stats, 0, -224); set_sprite(stats, "dialog_stats_bg_v13", sliced=False)
cols = [(-220, "准入", "准入值", "50 分"), (0, "人数", "人数值", "8 人"), (220, "时长", "时长值", "30 分钟")]
for cx, lab_name, val_name, val_text in cols:
    ln = find_idx(stats, lab_name); vn = find_idx(stats, val_name)
    set_size(ln, 180, 22); set_pos(ln, cx, 14)
    set_label(ln, font=16, line=19, color=(238, 220, 196), align=1)
    set_size(vn, 180, 32); set_pos(vn, cx, -12)
    set_label(vn, font=24, line=28, color=(255, 246, 236), align=1, text=val_text)
    set_outline(vn, 1.0)

hint = N(cd + "/创建提示")
set_label(hint, font=17.5, line=22, color=(238, 222, 198), align=1, text="")
set_size(hint, 660, 24); set_pos(hint, 0, -292); set_active(hint, False)

fee = N(cd + "/房费提示")
set_label(fee, font=17.5, line=22, color=(238, 222, 198), align=1, text="房间未开启：开房不扣钻石")
set_size(fee, 660, 24); set_pos(fee, 0, -292); set_active(fee, True)
set_outline(fee, 0.5, (40, 22, 18))

ccancel = N(cd + "/创建规则取消")
set_size(ccancel, 320, 82); set_pos(ccancel, -172, -377); set_sprite(ccancel, "btn_cancel_v13", sliced=False)
cl = find_idx(ccancel, "文字"); set_size(cl, 320, 82); set_pos(cl, 0, 0)
set_label(cl, font=30, line=36, color=(255, 246, 236), align=1, text="取消"); set_outline(cl, 0.8)

cok = N(cd + "/创建规则确认")
set_size(cok, 322, 82); set_pos(cok, 172, -377); set_sprite(cok, "btn_gold_v13", sliced=False)
ol = find_idx(cok, "文字"); set_size(ol, 322, 82); set_pos(ol, 0, 0)
set_label(ol, font=30, line=36, color=(58, 34, 12), align=1, text="创建并开房"); set_outline(ol, 0, enabled=False)

# ================================================================ 删除规则弹窗（同风格换皮）
dd = "删除规则弹窗/面板"
set_sprite(N(dd), "panel_settings_v13", sliced=True)
set_size(N(dd), 620, 470)
set_label(N(dd + "/标题"), font=32, line=38, color=(255, 240, 214), align=1); set_outline(N(dd + "/标题"), 1.2)
set_label(N(dd + "/副标题"), font=20, line=25, color=(220, 190, 154), align=1)
set_sprite(N(dd + "/规则摘要"), "dialog_row_v13", sliced=True)
set_size(N(dd + "/规则摘要"), 560, 100)
set_label(N(dd + "/规则摘要/名称"), font=23, line=28, color=(255, 242, 224), align=1)
set_label(N(dd + "/规则摘要/准入摘要"), font=18, line=22, color=(220, 192, 158), align=1)
set_label(N(dd + "/规则摘要/收益摘要"), font=18, line=22, color=(220, 192, 158), align=1)
set_label(N(dd + "/警告"), font=17.5, line=23, color=(226, 198, 164), align=1)
set_label(N(dd + "/提示"), font=18, line=22, color=(255, 140, 120), align=1)
dc = N(dd + "/删除规则取消")
set_sprite(dc, "btn_cancel_v13", sliced=True); set_size(dc, 240, 72)
set_label(find_idx(dc, "文字"), font=27, line=32, color=(255, 244, 232), align=1)
dok = N(dd + "/删除规则确认")
set_sprite(dok, "btn_delete_v13", sliced=True); set_size(dok, 240, 72)
set_label(find_idx(dok, "文字"), font=27, line=32, color=(255, 246, 238), align=1)

# 统一 LabelOutline 暗色以免旧蓝色描边残留
for o in d:
    if isinstance(o, dict) and o.get("__type__") == "cc.LabelOutline" and o.get("_enabled", True):
        c = o.get("_color") or {}
        if c.get("b", 0) > c.get("r", 0):
            o["_color"] = {"__type__": "cc.Color", "r": 28, "g": 10, "b": 12, "a": 255}

json.dump(d, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PREFAB)
