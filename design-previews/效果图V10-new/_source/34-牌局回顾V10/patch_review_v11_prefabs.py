# -*- coding: utf-8 -*-
"""按 2026-12-20 新版参考图 1:1 更新 panelGameView.prefab 牌局回顾子树、回顾对象.prefab、文字牌谱对象.prefab。"""
import json, os

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/回顾对象.prefab")
PAIPU = os.path.join(ROOT, "assets/resources/Prefabs/文字牌谱对象.prefab")
PAIPU2 = os.path.join(ROOT, "assets/resources/Prefabs/文字牌谱对象2.prefab")
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
IDS = json.load(open(os.path.join(SRCDIR, "review_v10_ids.json"), encoding="utf-8"))["ids"]
SF = {k: v["sf"] for k, v in IDS.items()}
# 新生成资源（同名覆盖）沿用旧 sf；补录新读 uuid
def _sf(name):
    mp = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱", name + ".png.meta")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        return list(m["subMetas"].values())[0]["uuid"]
    return SF[name]
for _n in ["review_bg_ingame_v10","review_close_v10","review_title_bg_ingame_v10","review_mode_badge_v10",
           "review_infobar_v10","review_infobar_text_v10","review_flip_btn_v10","review_flip_gem_v10",
           "review_footer_deco_v10","review_page_pill_ingame_v10","review_round_bg_v10","review_round_head_v10",
           "review_paipu_row_v10","review_paipu_bar_v10","review_paipu_ring_v10","review_dealer_badge_v10"]:
    SF[_n] = _sf(_n)
for _n in ["review_row_open_v10","review_row_dealer_v10","review_row_discard_v10",
           "review_avatar_frame_v10","review_avatar_ring_open_v10","review_avatar_ring_discard_v10",
           "review_badge_open_v10","review_badge_discard_v10","review_badge_rest_v10",
           "review_tab_huigu_on_v10","review_tab_huigu_off_v10","review_tab_paipu_on_v10","review_tab_paipu_off_v10",
           "review_pg_first_ingame_v10","review_pg_prev_ingame_v10","review_pg_next_ingame_v10","review_pg_last_ingame_v10"]:
    SF[_n] = _sf(_n)
DEC_IDS = json.load(open(os.path.join(SRCDIR, "review_v11_dec_ids.json"), encoding="utf-8"))["ids"]
DEC_SF = {k: v["sf"] for k, v in DEC_IDS.items()}
BK2_SF = "0e976e09-662f-4d2b-b935-d3de0064a7e3"
SX, SY = 750.0 / 849.0, 1624.0 / 1852.0
PH = 1624.0  # 设计画布高度
SAVEH = 1334.0  # prefab 原保存高度（Widget 会在运行期按实际父高覆盖）

p = json.load(open(PREFAB, encoding="utf-8"))


def child(idx, name):
    for c in p[idx].get("_children", []) or []:
        if p[c["__id__"]].get("_name") == name:
            return c["__id__"]
    raise KeyError(f"child {name} of {p[idx].get('_name')} not found")


def comp(idx, t):
    for c in p[idx].get("_components", []) or []:
        o = p[c["__id__"]]
        if o is not None and o.get("__type__") == t:
            return o
    return None


def set_pos(idx, x, y):
    a = p[idx]["_trs"]["array"]; a[0] = x; a[1] = y
    p[idx]["_trs"]["array"] = a


def set_size(idx, w, h):
    p[idx]["_contentSize"]["width"] = w; p[idx]["_contentSize"]["height"] = h
    for c in p[idx].get("_components", []) or []:
        o = p[c["__id__"]]
        if o is not None and o.get("__type__") == "cc.Sprite":
            o["_sizeMode"] = 0


def set_sf(idx, sf):
    sp = comp(idx, "cc.Sprite"); assert sp is not None, p[idx].get("_name")
    sp["_spriteFrame"] = {"__uuid__": sf}
    sp["_sizeMode"] = 0


def set_widget(idx, flags=None, l=None, r=None, t=None, b=None):
    w = comp(idx, "cc.Widget")
    if w is None:
        return
    if flags is not None: w["_alignFlags"] = flags
    if l is not None: w["_left"] = l
    if r is not None: w["_right"] = r
    if t is not None: w["_top"] = t
    if b is not None: w["_bottom"] = b


def set_label(idx, s=None, fs=None, lh=None, color=None, align=None, bold=None):
    lb = comp(idx, "cc.Label"); assert lb is not None, p[idx].get("_name")
    if s is not None:
        lb["_string"] = s; lb["_N$string"] = s
    if fs is not None: lb["_fontSize"] = fs
    if lh is not None: lb["_lineHeight"] = lh
    if color is not None:
        c = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
        lb["_color"] = c; p[idx]["_color"] = c
    if align is not None: lb["_N$horizontalAlign"] = align


def place(idx, sx, sy, w, h, widget=True, flags=9, right=None, bottom=None, pad_l=None, pad_r=None, pad_t=None, pad_b=None):
    """按屏幕左上角逻辑坐标放置并挂 TOP|LEFT Widget。"""
    set_size(idx, w, h)
    if widget:
        set_widget(idx, flags=flags,
                   l=(sx if pad_l is None else pad_l),
                   r=(right if pad_r is None else pad_r),
                   t=(sy if pad_t is None else pad_t),
                   b=(bottom if pad_b is None else pad_b))
    # 保存坐标按 1334 预览高度
    if (flags & 4) and not (flags & 1):  # 仅底部对齐
        set_pos(idx, sx + w / 2 - 375, -(SAVEH / 2) + (PH - (sy + h)) + h / 2)
    else:
        set_pos(idx, sx + w / 2 - 375, SAVEH / 2 - sy - h / 2)


R = child(1, "牌局回顾")

# ---------- 背景：右侧全高窄面板 644x1587，左 106..750，顶0，底距37 ----------
bg = child(R, "BG2")
set_sf(bg, SF["review_bg_ingame_v10"])
p[bg]["_opacity"] = 255
dim = child(R, "V8遮罩")
p[dim]["_opacity"] = 130  # 降低全屏暗幕，透出牌桌
set_widget(bg, flags=37, r=0, t=0, b=37)  # TOP|BOTTOM|RIGHT
p[bg]["_contentSize"]["width"] = 646; p[bg]["_contentSize"]["height"] = 1587
set_pos(bg, 750 - 323 - 375, SAVEH / 2 - 1587 / 2 + 0)
for c in p[bg].get("_components", []):
    o = p[c["__id__"]]
    if o is not None and o.get("__type__") == "c62d0KIf8xMmIRwTYVZlwGc":
        o["_enabled"] = False

# ---------- 标题（烘焙图 172x56）----------
title = child(R, "label")
place(title, 188, 99, 184, 68)

# ---------- 关闭 51x51 @ center(159,133) ----------
close = child(R, "关闭上层")
place(close, 125.5, 107, 52, 52)
set_sf(close, SF["review_close_v10"])

# ---------- 地九王 144x38 @ (580,116) ----------
place_n = child(R, "地方")
p[place_n]["_active"] = True
place(place_n, 576, 112, 148, 44)
set_sf(place_n, SF["review_mode_badge_v10"])

# ---------- 信息条 592x63 @ (131,188) ----------
info = child(R, "信息条")
place(info, 131, 188, 594, 64)
set_sf(info, SF["review_infobar_v10"])

pt = child(R, "奖池 copy")
set_label(pt, s="奖池", fs=28, lh=32, color=(244, 236, 224, 255), align=1)
place(pt, 360, 204, 80, 32)

pv = child(R, "奖池")
set_label(pv, s="0", fs=28, lh=32, color=(244, 236, 224, 255), align=1)
place(pv, 400, 204, 120, 32)

mt = child(R, "芒果标题")
set_label(mt, s="芒果", fs=28, lh=32, color=(244, 236, 224, 255), align=0)
place(mt, 595, 204, 60, 32)
p[mt]["_active"] = False

mv = child(R, "芒池")
set_label(mv, s="400", fs=28, lh=32, color=(244, 236, 224, 255), align=0)
place(mv, 650, 204, 70, 32)

for nm in ["图例1", "图例2", "举报", "V8标题分隔", "V8信息分隔", "V8页脚分隔", "V8局数", "V8局数线左", "V8局数线右"]:
    p[child(R, nm)]["_active"] = False

# ---------- 文字信息条 592x63 @ (131,179) ----------
tinfo = child(R, "文字信息条")
place(tinfo, 125, 178, 600, 68)
set_sf(tinfo, SF["review_infobar_text_v10"])
tj = child(tinfo, "文字局数")
set_label(tj, s="第 5 局", fs=28, lh=32, color=(252, 224, 158, 255), align=0)
set_size(tj, 140, 36); set_pos(tj, 188 + 70 - 425, 0)
tt = child(tinfo, "文字牌谱标题")
set_label(tt, s="文字牌谱", fs=26, lh=30, color=(248, 240, 226, 255), align=0)
set_size(tt, 140, 36); set_pos(tt, 328 + 70 - 425, 0)
ts = child(tinfo, "文字统计")
set_label(ts, s="1 轮 · 5 条", fs=24, lh=28, color=(244, 236, 224, 255), align=2)
set_size(ts, 180, 34); set_pos(ts, 702 - 90 - 425, 0)

# ---------- 回顾列表：顶275 底1052 -> Widget top275 bottom572，左右露出 14 ----------
lst = child(R, "回顾列表")
set_size(lst, 622, 777)
set_widget(lst, flags=45, l=117, r=11, t=275, b=345)
set_pos(lst, 0, SAVEH / 2 - 275 - (SAVEH - 275 - 345) / 2)
view = child(lst, "view")
set_size(view, 622, 777)
content = child(view, "content")
set_size(content, 594, 774)
set_widget(content, flags=41, l=14, r=14, t=0)
lay = comp(content, "cc.Layout")
if lay is not None:
    lay["_N$spacingY"] = 18; lay["_N$spacingX"] = 0
    lay["_N$paddingTop"] = 0; lay["_N$paddingBottom"] = 0

# ---------- 文字牌谱：顶268 底456，宽599 ----------
paipu = child(R, "文字牌谱")
place(paipu, 125, 268, 599, 1011, flags=45, pad_l=125, pad_r=26, pad_t=268, pad_b=345, right=26, bottom=345)
set_pos(paipu, 125 + 299.5 - 375, SAVEH / 2 - 268 - (SAVEH - 268 - 345) / 2)
pview = child(paipu, "view")
set_size(pview, 599, 1011)
pcont = child(pview, "content")
set_size(pcont, 599, 508)
set_widget(pcont, flags=41, l=0, r=0, t=0)
set_pos(pcont, 0, (SAVEH - 268 - 345) / 2)
play = comp(pcont, "cc.Layout")
if play is not None:
    play["_N$spacingY"] = 21; play["_N$spacingX"] = 0
    play["_N$paddingTop"] = 0; play["_N$paddingBottom"] = 0
    play["_N$paddingLeft"] = 0; play["_N$paddingRight"] = 0

G_HEIGHTS = {"1": 358, "2": 54, "3": 54}
G_TITLES = {"1": "◆ 第一轮", "2": "▶ 第二轮", "3": "▶ 第三轮"}
gpos_y = {"1": 0.0, "2": -379.0, "3": -454.0}
PCX = 125 + 299.5
for key in ["1", "2", "3"]:
    g = child(pcont, key)
    gh = G_HEIGHTS[key]
    set_size(g, 599, gh)
    p[g]["_contentSize"]["width"] = 599; p[g]["_contentSize"]["height"] = gh
    gs = comp(g, "cc.Sprite"); gs["_spriteFrame"] = {"__uuid__": SF["review_round_bg_v10"]}
    gs["_type"] = 1; gs["_sizeMode"] = 0
    gl = comp(g, "cc.Layout")
    if gl is not None: gl["_enabled"] = False
    p[g]["_active"] = True
    set_pos(g, 0, gpos_y[key])
    head = child(g, "标题")
    hh = 56 if key == "1" else 54
    set_size(head, 599, hh); set_pos(head, 0, -hh / 2)
    hs = comp(head, "cc.Sprite"); hs["_spriteFrame"] = {"__uuid__": SF["review_round_head_v10"]}; hs["_sizeMode"] = 0
    nl = child(head, "New Label")
    set_label(nl, s=G_TITLES[key], fs=26, lh=30, color=(252, 224, 158, 255), align=0)
    set_size(nl, 200, 36); set_pos(nl, 148 + 100 - PCX, 0)
    nc = child(head, "New Label copy")
    set_label(nc, s="剩余筹码", fs=22, lh=26, color=(246, 238, 226, 255), align=1)
    set_size(nc, 120, 30); set_pos(nc, 671 - PCX, 0)
    op = child(head, "V8操作标题")
    set_label(op, s="操作", fs=22, lh=26, color=(246, 238, 226, 255), align=1)
    set_size(op, 80, 30); set_pos(op, 530 - PCX, 0)
    dc = child(head, "决策标题")
    set_label(dc, s="决策", fs=22, lh=26, color=(246, 238, 226, 255), align=1)
    set_size(dc, 80, 30); set_pos(dc, 420 - PCX, 0)
    glist = child(g, "list")
    set_size(glist, 576, 300 if key == "1" else 0)
    set_pos(glist, 0, -56)
    p[glist]["_active"] = (key == "1")
    wl = comp(glist, "cc.Widget")
    if wl is not None:
        wl["_alignFlags"] = 40; wl["_left"] = 0; wl["_right"] = 0
    llay = comp(glist, "cc.Layout")
    if llay is not None:
        llay["_N$spacingY"] = 0; llay["_N$spacingX"] = 0
        llay["_N$paddingTop"] = 0; llay["_N$paddingBottom"] = 0
        llay["_N$paddingLeft"] = 0; llay["_N$paddingRight"] = 0

# ---------- 底部 Tab：274x74，间距15，容器 563x74，底 360 ----------
ops = child(R, "操作")
set_size(ops, 564, 74)
set_widget(ops, flags=4, b=178)
set_pos(ops, 429 - 375, -(SAVEH / 2) + 178 + 37)
olay = comp(ops, "cc.Layout")
if olay is not None:
    olay["_N$spacingX"] = 16; olay["_N$spacingY"] = 0
    olay["_N$paddingLeft"] = 0; olay["_N$paddingRight"] = 0
    olay["_N$paddingTop"] = 0; olay["_N$paddingBottom"] = 0
for nm, x, off, on in [
    ("牌局回顾", -145.0, "review_tab_huigu_off_v10", "review_tab_huigu_on_v10"),
    ("文字牌谱", 145.0, "review_tab_paipu_off_v10", "review_tab_paipu_on_v10"),
]:
    tn = child(ops, nm)
    set_size(tn, 274, 74); set_pos(tn, x, 0)
    bn = child(tn, "Background"); set_size(bn, 274, 74); set_sf(bn, SF[off])
    cn = child(tn, "checkmark"); set_size(cn, 274, 74); set_sf(cn, SF[on])

# ---------- 分页：中心 y=1326，底距 272；5 项手动排布 ----------
pager = child(R, "分页")
set_size(pager, 566, 54)
set_widget(pager, flags=4, b=108)
set_pos(pager, 430 - 375, -(SAVEH / 2) + 108 + 27)
pl = comp(pager, "cc.Layout")
if pl is not None: pl["_enabled"] = False
PCX2 = 430.0
for nm, cx, w, h, sfname in [
    ("首页", 178, 54, 54, "review_pg_first_ingame_v10"),
    ("上一页", 263.5, 54, 54, "review_pg_prev_ingame_v10"),
    ("下一页", 596.5, 54, 54, "review_pg_next_ingame_v10"),
    ("尾页", 680.5, 54, 54, "review_pg_last_ingame_v10"),
    ("V8页码底框", 430, 238, 52, "review_page_pill_ingame_v10"),
]:
    n = child(pager, nm); set_size(n, w, h); set_pos(n, cx - PCX2, 0); set_sf(n, SF[sfname])
pnum = child(pager, "页码")
set_size(pnum, 220, 44); set_pos(pnum, 0, 0)
set_label(pnum, s="13 / 91", fs=28, lh=32, color=(250, 240, 224, 255), align=1)

# ---------- 翻牌提示 / 翻牌按钮 ----------
tip = child(R, "翻牌提示")
set_label(tip, s="翻牌可查看本局全部底牌", fs=20, lh=24, color=(238, 230, 218, 255), align=0)
set_size(tip, 260, 28)
set_widget(tip, flags=12, l=146, b=293)
set_pos(tip, 146 + 130 - 375, -(SAVEH / 2) + 293 + 14)
tipd = child(R, "翻牌提示装饰")
p[tipd]["_opacity"] = 0
p[tipd]["_active"] = False

flip = child(R, "翻牌")
set_size(flip, 122, 49)
set_widget(flip, flags=36, r=26, b=282)
set_pos(flip, 375 - 26 - 61, -(SAVEH / 2) + 282 + 24.5)
set_sf(flip, SF["review_flip_btn_v10"])
set_label(child(flip, "标题"), s="", fs=26, lh=30, color=(255, 246, 232, 255), align=1)
set_size(child(flip, "标题"), 100, 30); set_pos(child(flip, "标题"), 0, 8)
set_label(child(flip, "价格"), s="500钻", fs=18, lh=22, color=(255, 230, 190, 255), align=1)
set_size(child(flip, "价格"), 90, 22); set_pos(child(flip, "价格"), 3, -8)
gem = child(flip, "钻标")
set_size(gem, 9, 9); set_pos(gem, -40, -8); set_sf(gem, SF["review_flip_gem_v10"])

# ---------- 页脚装饰：3 点 + 渐隐线，center (426,1388) ----------
foot = child(R, "V10页脚装饰")
set_size(foot, 300, 16)
set_widget(foot, flags=4, b=76)
set_pos(foot, 426 - 375, -(SAVEH / 2) + 76 + 8)
set_sf(foot, SF["review_footer_deco_v10"])
p[foot]["_active"] = True; p[foot]["_opacity"] = 255

# ---------- 空记录提示 ----------
empty = child(R, "V8空记录")
set_size(empty, 500, 40)
set_label(empty, fs=24, lh=28, color=(226, 212, 200, 255), align=1)
set_widget(empty, flags=9, l=177, t=620)
set_pos(empty, 177 + 250 - 375, SAVEH / 2 - 620 - 20)

# ---------- V10资源/牌背：保留绿色 NG POKER 牌背 ----------
res = child(R, "V10资源"); bk = child(res, "牌背")
set_size(bk, 63, 84); set_sf(bk, BK2_SF)

json.dump(p, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PREFAB)

# ============================================================
# 通用 prefab 工具
# ============================================================
def p_child(arr, idx, name):
    for c in arr[idx].get("_children", []) or []:
        if arr[c["__id__"]].get("_name") == name:
            return c["__id__"]
    raise KeyError(name)


def p_comp(arr, idx, t):
    for c in arr[idx].get("_components", []) or []:
        o = arr[c["__id__"]]
        if o is not None and o.get("__type__") == t:
            return o
    return None


def p_pos(arr, idx, x, y):
    a = arr[idx]["_trs"]["array"]; a[0] = x; a[1] = y; arr[idx]["_trs"]["array"] = a


def p_size(arr, idx, w, h):
    arr[idx]["_contentSize"]["width"] = w; arr[idx]["_contentSize"]["height"] = h
    sp = p_comp(arr, idx, "cc.Sprite")
    if sp is not None:
        sp["_sizeMode"] = 0


def p_sf(arr, idx, sf):
    sp = p_comp(arr, idx, "cc.Sprite"); assert sp is not None, arr[idx].get("_name")
    sp["_spriteFrame"] = {"__uuid__": sf}; sp["_sizeMode"] = 0


def p_lab(arr, idx, s=None, fs=None, lh=None, color=None, align=None):
    lb = p_comp(arr, idx, "cc.Label"); assert lb is not None, arr[idx].get("_name")
    if s is not None:
        lb["_string"] = s; lb["_N$string"] = s
    if fs is not None: lb["_fontSize"] = fs
    if lh is not None: lb["_lineHeight"] = lh
    if color is not None:
        c = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
        lb["_color"] = c; arr[idx]["_color"] = c
    if align is not None: lb["_N$horizontalAlignment"] = align; lb["_N$horizontalAlign"] = align


# ============================================================
# 回顾对象.prefab（行 594x180）
# ============================================================
r = json.load(open(ROW, encoding="utf-8"))
RR = 1
r[RR]["_contentSize"]["width"] = 594; r[RR]["_contentSize"]["height"] = 180
for c in r[RR].get("_components", []):
    o = r[c["__id__"]]
    if o is not None and o.get("__type__") == "cc.Widget":
        o["_alignFlags"] = 40; o["_left"] = 0; o["_right"] = 0

for nm, sfname in [("底_庄", "review_row_dealer_v10"), ("底_开牌", "review_row_open_v10"), ("底_弃牌", "review_row_discard_v10")]:
    n = p_child(r, RR, nm); p_size(r, n, 594, 180); p_pos(r, n, 0, 0); p_sf(r, n, SF[sfname])

head = p_child(r, RR, "head"); p_size(r, head, 86, 86); p_pos(r, head, -233, 33)
img = p_child(r, head, "img"); p_size(r, img, 86, 86); p_pos(r, img, 0, 0)
for nm, sfname in [("V7头像框", "review_avatar_frame_v10"), ("环_开牌", "review_avatar_ring_open_v10"), ("环_弃牌", "review_avatar_ring_discard_v10")]:
    n = p_child(r, RR, nm); p_size(r, n, 94, 94); p_pos(r, n, -233, 33); p_sf(r, n, SF[sfname])
name = p_child(r, RR, "name")
p_size(r, name, 180, 28); p_pos(r, name, -230, -56)
p_lab(r, name, fs=24, lh=28, color=(250, 242, 230, 255), align=1)
idn = p_child(r, RR, "id"); r[idn]["_active"] = False
zhuang = p_child(r, RR, "庄"); p_size(r, zhuang, 36, 36); p_pos(r, zhuang, -263, 63); p_sf(r, zhuang, SF["review_dealer_badge_v10"])
state = p_child(r, RR, "state"); p_size(r, state, 68, 26); p_pos(r, state, -232, -24); p_sf(r, state, SF["review_badge_open_v10"])
for cname, sfname in [("state_open", "review_badge_open_v10"), ("state_discard", "review_badge_discard_v10"), ("state_rest", "review_badge_rest_v10")]:
    sn = p_child(r, state, cname); p_size(r, sn, 68, 26); p_pos(r, sn, 0, 0); p_sf(r, sn, SF[sfname])

hand = p_child(r, RR, "手牌"); p_size(r, hand, 300, 110); p_pos(r, hand, 0, 0)
hlay = p_comp(r, hand, "cc.Layout")
if hlay is not None: hlay["_enabled"] = False
for gnm, gx in [("牌组1", -73.5), ("牌组2", 91.0)]:
    g = p_child(r, hand, gnm); p_size(r, g, 135, 100); p_pos(r, g, gx, 5)
    glay = p_comp(r, g, "cc.Layout")
    if glay is not None:
        glay["_enabled"] = True
        glay["_type"] = 1 if "type" in glay else glay.get("type")
        glay["_N$layoutType"] = 1; glay["_N$spacingX"] = 15; glay["_N$spacingY"] = 0
        glay["_N$paddingLeft"] = 0; glay["_N$paddingRight"] = 0; glay["_N$paddingTop"] = 0; glay["_N$paddingBottom"] = 0
        glay["_resize"] = 0
    for cnm, cx in [("handbig", -39.0), ("handbig copy", 39.0)]:
        hb = p_child(r, g, cnm); p_size(r, hb, 63, 84); p_pos(r, hb, cx, 0)
        for bnm in ["BK1", "BK0"]:
            b = p_child(r, hb, bnm); p_size(r, b, 63, 84); p_pos(r, b, 0, 0)
            bw = p_comp(r, b, "cc.Widget")
            if bw is not None:
                bw["_alignFlags"] = 45; bw["_left"] = 0; bw["_right"] = 0; bw["_top"] = 0; bw["_bottom"] = 0
        ln = p_child(r, hb, "line"); p_size(r, ln, 38, 6); p_pos(r, ln, 0, -58)

for nm, gx in [("牌型1", -72.0), ("牌型2", 91.4)]:
    n = p_child(r, hand, nm); p_size(r, n, 150, 28); p_pos(r, n, gx, 69)
    p_lab(r, n, fs=19, lh=23, align=1)
n3 = p_child(r, RR, "三花"); p_size(r, n3, 150, 28); p_pos(r, n3, -72.0, 69)
p_lab(r, n3, fs=19, lh=23, align=1)
score = p_child(r, RR, "score"); p_size(r, score, 160, 52); p_pos(r, score, 242.5, 16.5)
p_lab(r, score, fs=40, lh=46, align=1)
lst = p_child(r, RR, "list"); p_size(r, lst, 180, 64); p_pos(r, lst, 242.5, -29.5)
llay = p_comp(r, lst, "cc.Layout")
if llay is not None: llay["_enabled"] = False
for cnm, cy, fs, col, act in [("1", 0, 19, (242, 234, 222, 255), False), ("2", 0, 19, (242, 234, 222, 255), False), ("3", 0, 19, (242, 234, 222, 255), True)]:
    c = p_child(r, lst, cnm); p_size(r, c, 180, 26); p_pos(r, c, 0, cy)
    p_lab(r, c, fs=fs, lh=23, color=col, align=1)
    r[c]["_active"] = act
ln = p_child(r, RR, "line"); r[ln]["_active"] = False
json.dump(r, open(ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", ROW)

# ============================================================
# 文字牌谱对象.prefab（行 576x60）
# ============================================================
q = json.load(open(PAIPU, encoding="utf-8"))
QQ = 1
q[QQ]["_contentSize"]["width"] = 576; q[QQ]["_contentSize"]["height"] = 60
p_sf(q, QQ, SF["review_paipu_row_v10"])
bar = p_child(q, QQ, "V8色条"); p_size(q, bar, 4, 38); p_pos(q, bar, -284.5, 0); p_sf(q, bar, SF["review_paipu_bar_v10"])
head = p_child(q, QQ, "head"); p_size(q, head, 58, 58); p_pos(q, head, -244, 0)
img = p_child(q, head, "img"); p_size(q, img, 58, 58); p_pos(q, img, 0, 0)
ring = p_child(q, QQ, "ring"); p_size(q, ring, 64, 64); p_pos(q, ring, -244, 0); p_sf(q, ring, SF["review_paipu_ring_v10"])
nm = p_child(q, QQ, "name"); p_size(q, nm, 180, 30); p_pos(q, nm, -113.5, 9)
p_lab(q, nm, fs=25, lh=29, color=(250, 242, 232, 255), align=0)
idn = p_child(q, QQ, "V8玩家ID"); p_size(q, idn, 160, 20); p_pos(q, idn, -123.5, -14)
p_lab(q, idn, s="ID 282026", fs=15, lh=18, color=(172, 160, 148, 255), align=0)
dec = p_child(q, QQ, "决策"); p_size(q, dec, 56, 44); p_pos(q, dec, -2.5, 0); p_sf(q, dec, DEC_SF["跟"])
act = p_child(q, QQ, "操作"); p_size(q, act, 100, 30); p_pos(q, act, 105.5, 0)
p_lab(q, act, fs=23, lh=27, color=(232, 224, 214, 255), align=1)
rem = p_child(q, QQ, "剩余"); p_size(q, rem, 120, 32); p_pos(q, rem, 219.5, 0)
p_lab(q, rem, fs=23, lh=27, color=(250, 242, 232, 255), align=2)
sep = p_child(q, QQ, "V8分隔"); q[sep]["_active"] = False
json.dump(q, open(PAIPU, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PAIPU)

# 结算外的 文字牌谱对象2：牌谱徽章贴图已换为 2x，改为 CUSTOM 保持旧显示尺寸，避免被放大
q2 = json.load(open(PAIPU2, encoding="utf-8"))
dec2 = p_child(q2, 1, "决策")
sp2 = p_comp(q2, dec2, "cc.Sprite")
if sp2 is not None:
    sp2["_sizeMode"] = 0
    sp2["_spriteFrame"] = {"__uuid__": DEC_SF["跟"]}
json.dump(q2, open(PAIPU2, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PAIPU2)
