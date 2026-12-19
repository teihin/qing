# -*- coding: utf-8 -*-
"""按 34-牌局回顾V10 效果图 1:1 更新 panelGameView.prefab 牌局回顾子树 与 回顾对象.prefab。"""
import json, os, copy

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/回顾对象.prefab")
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
IDS = json.load(open(os.path.join(SRCDIR, "review_v10_ids.json"), encoding="utf-8"))["ids"]
SF = {k: v["sf"] for k, v in IDS.items()}
BK2_SF = "ee4e3a6d-8781-43f6-91fa-de1f3c3c8ae9"   # assets/resources/zuotype/牌背2.png

p = json.load(open(PREFAB, encoding="utf-8"))


def child(idx, name):
    for c in p[idx].get("_children", []) or []:
        if p[c["__id__"]].get("_name") == name:
            return c["__id__"]
    raise KeyError(f"child {name} of {p[idx].get('_name')} not found")


def path(idx, rel):
    for seg in rel.split("/"):
        idx = child(idx, seg)
    return idx


def find_by_name(idx, name):
    if p[idx].get("_name") == name:
        return idx
    for c in p[idx].get("_children", []) or []:
        r = find_by_name(c["__id__"], name)
        if r is not None:
            return r
    return None


def comp(idx, t):
    for c in p[idx].get("_components", []) or []:
        o = p[c["__id__"]]
        if o.get("__type__") == t:
            return o
    return None


def set_pos(idx, x, y):
    trs = p[idx]["_trs"]["array"]
    trs[0] = x; trs[1] = y


def set_size(idx, w, h):
    p[idx]["_contentSize"]["width"] = w
    p[idx]["_contentSize"]["height"] = h
    for c in p[idx].get("_components", []) or []:
        o = p[c["__id__"]]
        if o.get("__type__") == "cc.Sprite":
            o["_sizeMode"] = 0


def set_sf(idx, sf):
    sp = comp(idx, "cc.Sprite")
    assert sp is not None, f"{p[idx].get('_name')} has no Sprite"
    sp["_spriteFrame"] = {"__uuid__": sf}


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
    lb = comp(idx, "cc.Label")
    assert lb is not None, f"{p[idx].get('_name')} no Label"
    if s is not None:
        lb["_string"] = s
        lb["_N$string"] = s
    if fs is not None:
        lb["_fontSize"] = fs
    if lh is not None:
        lb["_lineHeight"] = lh
    if color is not None:
        lb["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
        p[idx]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
    if align is not None:
        lb["_N$horizontalAlign"] = align


R = find_by_name(1, "牌局回顾")
assert R is not None

# ---- 背景 ----
bg = child(R, "BG2")
set_sf(bg, SF["review_bg_ingame_v10"])
p[bg]["_opacity"] = 255
# 避免压暗新背景
for c in p[bg].get("_components", []):
    if p[c["__id__"]].get("__type__") == "c62d0KIf8xMmIRwTYVZlwGc":
        p[c["__id__"]]["_enabled"] = False

# ---- 标题：烘焙图 750x162，隐藏旧 V10标题 Label ----
title = child(R, "label")
set_size(title, 750, 162)
set_sf(title, SF["review_title_bg_ingame_v10"])
set_widget(title, flags=41, l=0, r=0, t=0)
set_pos(title, 0, 1334 / 2 - 81)
v10title = child(title, "V10标题")
p[v10title]["_active"] = False

# ---- 关闭按钮 60x60 @ (26,88) ----
close = child(R, "关闭上层")
set_size(close, 60, 60)
set_widget(close, flags=9, l=26, t=88)
set_pos(close, -375 + 26 + 30, 1334 / 2 - 88 - 30)
set_sf(close, SF["review_close_v10"])

# ---- 地方(地九王) 276x50 @ (446,91) ----
place = child(R, "地方")
set_size(place, 276, 50)
set_widget(place, flags=9, l=446, t=91)
set_pos(place, -375 + 446 + 138, 1334 / 2 - 91 - 25)
set_sf(place, SF["review_mode_badge_v10"])

# ---- 信息条 700x68 @ top179 ----
info = child(R, "信息条")
set_size(info, 700, 68)
set_widget(info, flags=41, l=25, r=25, t=179)
set_pos(info, 0, 1334 / 2 - 179 - 34)
set_sf(info, SF["review_infobar_v10"])

# 信息条文字（根节点下的 Widget 定位）
pool_title = child(R, "奖池 copy")
set_label(pool_title, s="奖池", fs=24, lh=28, color=(242, 228, 210, 255), align=0)
set_size(pool_title, 60, 34)
set_widget(pool_title, flags=9, l=336, t=198)
set_pos(pool_title, -375 + 336 + 30, 1334 / 2 - 198 - 17)

pool_val = child(R, "奖池")
set_label(pool_val, s="0", fs=32, lh=36, color=(255, 230, 164, 255), align=0)
set_size(pool_val, 70, 40)
set_widget(pool_val, flags=9, l=392, t=194)
set_pos(pool_val, -375 + 392 + 35, 1334 / 2 - 194 - 20)

mango_title = child(R, "芒果标题")
set_label(mango_title, s="芒果", fs=24, lh=28, color=(242, 228, 210, 255), align=0)
set_size(mango_title, 54, 34)
set_widget(mango_title, flags=9, l=571, t=198)
set_pos(mango_title, -375 + 571 + 27, 1334 / 2 - 198 - 17)
p[mango_title]["_active"] = False

mango_val = child(R, "芒池")
set_label(mango_val, s="200", fs=32, lh=36, color=(255, 236, 190, 255), align=0)
set_size(mango_val, 80, 40)
set_widget(mango_val, flags=9, l=622, t=194)
set_pos(mango_val, -375 + 622 + 40, 1334 / 2 - 194 - 20)

# ---- 图例1/2：横线 30x5，文字 ----
def setup_legend(name, x_center, tint, label_x):
    n = child(R, name)
    set_size(n, 30, 5)
    p[n]["_color"] = {"__type__": "cc.Color", "r": tint[0], "g": tint[1], "b": tint[2], "a": 255}
    set_sf(n, SF["review_rule_v10"])
    set_widget(n, flags=1, t=211.5)
    set_pos(n, x_center - 375, 1334 / 2 - 214)
    lb = child(n, "label")
    set_pos(lb, label_x, 0)
    set_label(lb, fs=24, lh=27, color=(244, 232, 216, 255), align=1)

setup_legend("图例1", 60.5, (244, 208, 70), 48.5)
setup_legend("图例2", 182.5, (238, 52, 54), 48.5)

# ---- 回顾列表：top272 bottom432，Layout 间距15 ----
lst = child(R, "回顾列表")
set_size(lst, 742, 920)
set_widget(lst, flags=45, l=4, r=4, t=272, b=432)
set_pos(lst, 0, 1334 / 2 - 272 - 460)
view = child(lst, "view")
set_size(view, 742, 920)
content = child(view, "content")
set_size(content, 710, 920)
for c in p[content].get("_components", []):
    o = p[c["__id__"]]
    if o.get("__type__") == "cc.Layout":
        o["_N$spacingY"] = 15
        o["_N$paddingTop"] = 0
        o["_N$paddingBottom"] = 0
        o["_N$spacingX"] = 0

# ---- 操作 Tab：312x88，底部 263 ----
ops = child(R, "操作")
set_size(ops, 620, 88)
set_widget(ops, flags=4, b=263)
set_pos(ops, 0, -(1334 / 2) + 263 + 44)
t_huigu = child(ops, "牌局回顾")
set_size(t_huigu, 312, 88); set_pos(t_huigu, -162, 0)
t_paipu = child(ops, "文字牌谱")
set_size(t_paipu, 312, 88); set_pos(t_paipu, 162, 0)
for toggle_node, off_sf, on_sf in [
    (t_huigu, SF["review_tab_huigu_off_v10"], SF["review_tab_huigu_on_v10"]),
    (t_paipu, SF["review_tab_paipu_off_v10"], SF["review_tab_paipu_on_v10"]),
]:
    bg_n = child(toggle_node, "Background")
    set_size(bg_n, 312, 88); set_sf(bg_n, off_sf)
    chk = child(toggle_node, "checkmark")
    set_size(chk, 312, 88); set_sf(chk, on_sf)

# ---- 分页：bottom147，圆钮 72，页码胶囊 282x68 ----
pager = child(R, "分页")
set_size(pager, 710, 76)
set_widget(pager, flags=44, l=20, r=20, b=147)
set_pos(pager, 0, -(1334 / 2) + 147 + 38)
for nname, x, sfname in [
    ("首页", -297, "review_pg_first_ingame_v10"),
    ("上一页", -195, "review_pg_prev_ingame_v10"),
    ("下一页", 195, "review_pg_next_ingame_v10"),
    ("尾页", 297, "review_pg_last_ingame_v10"),
]:
    n = child(pager, nname)
    set_size(n, 72, 72); set_pos(n, x, 0); set_sf(n, SF[sfname])
pill = child(pager, "V8页码底框")
set_size(pill, 282, 68); set_pos(pill, 0, 0); set_sf(pill, SF["review_page_pill_ingame_v10"])
pnum = child(pager, "页码")
set_size(pnum, 250, 52); set_pos(pnum, 0, 0)
set_label(pnum, fs=34, lh=38, color=(255, 240, 216, 255), align=1)

# ---- 底部：翻牌提示 / 翻牌按钮 ----
tip = child(R, "翻牌提示")
set_label(tip, s="翻牌可查看本局全部底牌", fs=20, lh=24, color=(226, 214, 204, 255), align=0)
set_size(tip, 260, 28)
set_widget(tip, flags=12, l=43, b=389)
set_pos(tip, -375 + 43 + 130, -(1334 / 2) + 389 + 14)

tip_deco = child(R, "翻牌提示装饰")
p[tip_deco]["_opacity"] = 0

flip = child(R, "翻牌")
set_size(flip, 126, 54)
set_widget(flip, flags=36, r=32, b=371)
set_pos(flip, 375 - 32 - 63, -(1334 / 2) + 371 + 27)
set_sf(flip, SF["review_flip_btn_v10"])
set_label(child(flip, "标题"), s="翻牌", fs=26, lh=30, color=(255, 246, 232, 255), align=1)
set_pos(child(flip, "标题"), 0, 10)
set_label(child(flip, "价格"), s="500钻", fs=18, lh=22, color=(255, 228, 176, 255), align=1)
set_pos(child(flip, "价格"), 8, -14)
gem = child(flip, "钻标")
set_size(gem, 12, 12); set_pos(gem, -30, -14); set_sf(gem, SF["review_flip_gem_v10"])

# ---- 页脚装饰 ----
foot = child(R, "V10页脚装饰")
set_size(foot, 366, 20)
set_widget(foot, flags=4, b=98)
set_pos(foot, 0, -(1334 / 2) + 98 + 10)
set_sf(foot, SF["review_footer_deco_v10"])

# ---- V10资源/牌背 默认绿色牌背2 ----
res = child(R, "V10资源")
bk = child(res, "牌背")
set_size(bk, 78, 108); set_sf(bk, BK2_SF)

# ---- 空记录提示位置微调 ----
empty = child(R, "V8空记录")
set_widget(empty, flags=41, l=75, r=75, t=390)

json.dump(p, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PREFAB)

# ============================================================
# 回顾对象.prefab
# ============================================================
r = json.load(open(ROW, encoding="utf-8"))


def rc_child(idx, name):
    for c in r[idx].get("_children", []) or []:
        if r[c["__id__"]].get("_name") == name:
            return c["__id__"]
    raise KeyError(name)


def r_comp(idx, t):
    for c in r[idx].get("_components", []) or []:
        o = r[c["__id__"]]
        if o.get("__type__") == t:
            return o
    return None


def r_pos(idx, x, y):
    a = r[idx]["_trs"]["array"]; a[0] = x; a[1] = y


def r_size(idx, w, h):
    r[idx]["_contentSize"]["width"] = w
    r[idx]["_contentSize"]["height"] = h
    sp = r_comp(idx, "cc.Sprite")
    if sp is not None:
        sp["_sizeMode"] = 0


def r_sf(idx, sf):
    sp = r_comp(idx, "cc.Sprite"); assert sp is not None, r[idx].get("_name"); sp["_spriteFrame"] = {"__uuid__": sf}


def r_lab(idx, s=None, fs=None, lh=None, color=None, align=None):
    lb = r_comp(idx, "cc.Label"); assert lb is not None
    if s is not None: lb["_string"] = s; lb["_N$string"] = s
    if fs is not None: lb["_fontSize"] = fs
    if lh is not None: lb["_lineHeight"] = lh
    if color is not None:
        lb["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
        r[idx]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
    if align is not None: lb["_N$horizontalAlign"] = align


ROOT_ROW = 1
# 根：高 214（宽由 content Layout/Widget 拉伸到 710）
r[ROOT_ROW]["_contentSize"]["height"] = 214
for c in r[ROOT_ROW].get("_components", []):
    o = r[c["__id__"]]
    if o.get("__type__") == "cc.Widget":
        o["_alignFlags"] = 40
        o["_left"] = 0; o["_right"] = 0

for nm in ["底_庄", "底_开牌", "底_弃牌"]:
    n = rc_child(ROOT_ROW, nm)
    r_size(n, 732, 246); r_pos(n, 0, 0)

head = rc_child(ROOT_ROW, "head")
r_size(head, 88, 88); r_pos(head, -269, 31)
img = rc_child(head, "img")
r_size(img, 88, 88); r_pos(img, 0, 0)

ring_dealer = rc_child(ROOT_ROW, "V7头像框")
r_size(ring_dealer, 104, 104); r_pos(ring_dealer, -269, 31); r_sf(ring_dealer, SF["review_avatar_frame_v10"])
ring_open = rc_child(ROOT_ROW, "环_开牌")
r_size(ring_open, 104, 104); r_pos(ring_open, -269, 31); r_sf(ring_open, SF["review_avatar_ring_open_v10"])
ring_disc = rc_child(ROOT_ROW, "环_弃牌")
r_size(ring_disc, 104, 104); r_pos(ring_disc, -269, 31); r_sf(ring_disc, SF["review_avatar_ring_discard_v10"])

name = rc_child(ROOT_ROW, "name")
r_size(name, 150, 34); r_pos(name, -269, -73)
r_lab(name, fs=24, lh=28, color=(255, 246, 240, 255), align=1)

zhuang = rc_child(ROOT_ROW, "庄")
r_size(zhuang, 38, 38); r_pos(zhuang, -310, 67); r_sf(zhuang, SF["review_dealer_badge_v10"])

state = rc_child(ROOT_ROW, "state")
r_size(state, 80, 30); r_pos(state, -269, -36)
r_sf(state, SF["review_badge_open_v10"])
for cname, sfname in [("state_open", "review_badge_open_v10"), ("state_discard", "review_badge_discard_v10"), ("state_rest", "review_badge_rest_v10")]:
    sn = rc_child(state, cname)
    r_size(sn, 80, 30); r_pos(sn, 0, 0); r_sf(sn, SF[sfname])

hand = rc_child(ROOT_ROW, "手牌")
r_pos(hand, 0, 0)
for gname, gx in [("牌组1", -80), ("牌组2", 121)]:
    g = rc_child(hand, gname)
    r_pos(g, gx, 0)
    r_size(g, 188, 150)
    for hc in r[g]["_children"]:
        hnode = r[hc["__id__"]]
        if hnode.get("_name", "").startswith("handbig"):
            r_size(hc["__id__"], 78, 108); r_pos(hc["__id__"], -47 if "copy" not in hnode["_name"] else 47, -1)
            for cc in hnode.get("_children", []):
                cn = r[cc["__id__"]]
                cnid = cc["__id__"]
                nm = cn.get("_name", "")
                if nm.startswith("BK1"):
                    r_size(cnid, 78, 108); r_pos(cnid, 0, 0); r_sf(cnid, BK2_SF)
                elif nm.startswith("BK0"):
                    r_size(cnid, 78, 108); r_pos(cnid, 0, 0); r_sf(cnid, BK2_SF)
                elif nm == "line":
                    r_size(cnid, 42, 6); r_pos(cnid, 0, -68)

for pname, px in [("牌型1", -80), ("牌型2", 121)]:
    n = rc_child(hand, pname)
    r_size(n, 190, 36); r_pos(n, px, 75)
    r_lab(n, fs=26, lh=30, color=(255, 248, 240, 255), align=1)
sanhua = rc_child(ROOT_ROW, "三花")
r_pos(sanhua, 20, 75)

score = rc_child(ROOT_ROW, "score")
r_size(score, 146, 56); r_pos(score, 280, 14)
r_lab(score, fs=46, lh=52, color=(255, 216, 128, 255), align=1)

lst = rc_child(ROOT_ROW, "list")
r_size(lst, 156, 174); r_pos(lst, 280, 0)
c3 = rc_child(lst, "3")
r_size(c3, 156, 30); r_pos(c3, 0, -41)
r_lab(c3, fs=24, lh=28, color=(242, 224, 214, 255), align=1)

json.dump(r, open(ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", ROW)