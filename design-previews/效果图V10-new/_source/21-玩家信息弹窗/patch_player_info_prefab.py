# -*- coding: utf-8 -*-
"""将「玩家信息弹窗」V10 1:1 布局写入 assets/resources/UI/panelUserInfo.prefab。可重复执行。"""
import os, json, copy, random

ROOT = "/Volumes/SSD/qing"
SRC21 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/21-玩家信息弹窗")
IDS = json.load(open(os.path.join(SRC21, "player_info_ids.json"), encoding="utf-8"))["ids"]
PANEL = os.path.join(ROOT, "assets/resources/UI/panelUserInfo.prefab")

rng = random.Random(211216)
CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ+="


def fid():
    return "".join(rng.choice(CHARS) for _ in range(22))


def sf(name):
    return {"__uuid__": IDS[name]["sf"]}


def col(r, g, b, a=255):
    return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}


def vec2(x, y):
    return {"__type__": "cc.Vec2", "x": x, "y": y}


def sz(w, h):
    return {"__type__": "cc.Size", "width": w, "height": h}


def trs(x, y):
    return {"__type__": "TypedArray", "ctor": "Float64Array", "array": [x, y, 0, 0, 0, 0, 1, 1, 1, 1]}


def find_node(d, idx, name):
    for c in d[idx].get("_children") or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


def find_comp(d, idx, typ):
    for c in d[idx].get("_components") or []:
        ci = c["__id__"]
        if d[ci].get("__type__") == typ:
            return ci
    return None


def find_path(d, idx, path):
    cur = idx
    for seg in path.split("/"):
        cur = find_node(d, cur, seg)
        if cur is None:
            return None
    return cur


def set_pos(d, idx, x, y):
    arr = d[idx]["_trs"]["array"]
    arr[0] = x; arr[1] = y


def set_size(d, idx, w, h):
    d[idx]["_contentSize"] = sz(w, h)


def set_anchor(d, idx, ax, ay):
    d[idx]["_anchorPoint"] = vec2(ax, ay)


def set_sprite(d, idx, frame, size_mode=0, typ=0, enabled=True):
    ci = find_comp(d, idx, "cc.Sprite")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = enabled
    c["_spriteFrame"] = frame
    c["_type"] = typ
    c["_sizeMode"] = size_mode
    c["_isTrimmedMode"] = True


def set_label(d, idx, size=None, line=None, color=None, text=None, halign=None, valign=None, overflow=None,
              wrap=None, enabled=None):
    ci = find_comp(d, idx, "cc.Label")
    if ci is None:
        return
    c = d[ci]
    if enabled is not None:
        c["_enabled"] = enabled
    if size is not None:
        c["_fontSize"] = size
    if line is not None:
        c["_lineHeight"] = line
    if color is not None:
        d[idx]["_color"] = col(*color)
    if text is not None:
        c["string"] = text
        c["_N$string"] = text
    if halign is not None:
        c["_N$horizontalAlign"] = halign
    if valign is not None:
        c["_N$verticalAlign"] = valign
    if overflow is not None:
        c["_N$overflow"] = overflow
    if wrap is not None:
        c["_enableWrapText"] = wrap


def set_shadow(d, idx, enabled=True, color=(20, 6, 10, 200), offset=(0, 1.5), blur=1.5):
    ci = find_comp(d, idx, "cc.LabelShadow")
    if ci is None:
        return None
    c = d[ci]
    c["_enabled"] = enabled
    c["_color"] = col(*color)
    c["_offset"] = vec2(*offset)
    c["_blur"] = blur
    return ci


def set_widget_center(d, idx, hc, vc, ow=None, oh=None):
    ci = find_comp(d, idx, "cc.Widget")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = True
    c["alignMode"] = 2
    c["_alignFlags"] = 18  # MID + CENTER
    c["_target"] = None
    c["_left"] = 0; c["_right"] = 0; c["_top"] = 0; c["_bottom"] = 0
    c["_horizontalCenter"] = hc
    c["_verticalCenter"] = vc
    if ow is not None:
        c["_originalWidth"] = ow
    if oh is not None:
        c["_originalHeight"] = oh


def add_obj(d, obj):
    d.append(obj)
    return len(d) - 1


def new_node(d, name, parent, x, y, w, h, active=True):
    pi = add_obj(d, {"__type__": "cc.PrefabInfo", "root": {"__id__": 1}, "asset": {"__id__": 0},
                     "fileId": fid(), "sync": False})
    idx = add_obj(d, {
        "__type__": "cc.Node", "_name": name, "_objFlags": 0, "_parent": {"__id__": parent}, "_children": [],
        "_active": active, "_components": [], "_prefab": {"__id__": pi}, "_opacity": 255,
        "_color": col(255, 255, 255), "_contentSize": sz(w, h), "_anchorPoint": vec2(0.5, 0.5),
        "_trs": trs(x, y), "_eulerAngles": {"__type__": "cc.Vec3", "x": 0, "y": 0, "z": 0},
        "_skewX": 0, "_skewY": 0, "_is3DNode": False, "_groupIndex": 0, "groupIndex": 0, "_id": ""
    })
    d[parent]["_children"].append({"__id__": idx})
    return idx


def ensure_child(d, parent, name, x, y, w, h, active=True):
    idx = find_node(d, parent, name)
    if idx is None:
        return new_node(d, name, parent, x, y, w, h, active)
    set_pos(d, idx, x, y)
    set_size(d, idx, w, h)
    d[idx]["_active"] = active
    return idx


def add_comp(d, node_idx, tmpl):
    obj = copy.deepcopy(tmpl)
    obj["node"] = {"__id__": node_idx}
    obj["_id"] = ""
    ci = add_obj(d, obj)
    d[node_idx]["_components"].append({"__id__": ci})
    return ci


def add_widget(d, node_idx, hc, vc, w, h, wgt_tmpl):
    wi = add_comp(d, node_idx, wgt_tmpl)
    c = d[wi]
    c["node"] = {"__id__": node_idx}
    c["_enabled"] = True
    c["alignMode"] = 2
    c["_target"] = None
    c["_alignFlags"] = 18
    c["_left"] = 0; c["_right"] = 0; c["_top"] = 0; c["_bottom"] = 0
    c["_horizontalCenter"] = hc; c["_verticalCenter"] = vc
    c["_originalWidth"] = w; c["_originalHeight"] = h
    # 其他字段保持模板默认
    return wi


d = json.load(open(PANEL, encoding="utf-8"))

# 模板组件（先保存深拷贝）
bk = find_node(d, 1, "bk copy")
spr_tmpl = copy.deepcopy(d[find_comp(d, bk, "cc.Sprite")])
wgt_tmpl = copy.deepcopy(d[find_comp(d, bk, "cc.Widget")])
lbl_tmpl = copy.deepcopy(d[find_comp(d, find_path(d, 12, "统计/总手数"), "cc.Label")])
sh_tmpl = copy.deepcopy(d[find_comp(d, find_path(d, 12, "统计/总手数"), "cc.LabelShadow")])

# ============ 根/遮罩 ============
msk = find_node(d, 1, "msk")
d[msk]["_opacity"] = 150  # 更深压暗底层牌桌，衬托弹窗

# ============ 主面板 bk copy ============
set_pos(d, bk, 0, 28)
set_size(d, bk, 726, 1188)
set_sprite(d, bk, sf("userinfo_panel_v10"), 0, 0)
set_widget_center(d, bk, 0, 28, 726, 1188)

# ============ 数据容器 ============
data = find_node(d, 1, "数据")
set_pos(d, data, 0, 28)
set_size(d, data, 678, 1140)
data_w = find_comp(d, data, "cc.Widget")
if data_w is None:
    add_widget(d, data, 0, 28, 678, 1140, wgt_tmpl)
else:
    set_widget_center(d, data, 0, 28, 678, 1140)

# ============ 标题 玩家信息（bk copy 子节点） ============
title = find_node(d, bk, "玩家信息")
set_pos(d, title, 0, 497)
set_size(d, title, 560, 110)
set_sprite(d, title, sf("userinfo_title_v10"), 0, 0)
set_widget_center(d, title, 0, 497, 560, 110)

# ============ 头像 + 环 ============
av = find_path(d, data, "头像")
set_pos(d, av, -243, 348)
set_size(d, av, 216, 216)
set_sprite(d, av, sf("userinfo_avatar_ring_v10"), 0, 0)
if find_comp(d, av, "cc.Widget") is None:
    add_widget(d, av, -243, 348, 216, 216, wgt_tmpl)
else:
    set_widget_center(d, av, -243, 348, 216, 216)
mask = find_path(d, data, "头像/mask")
set_pos(d, mask, 0, 0)
set_size(d, mask, 140, 140)
mw = find_comp(d, mask, "cc.Widget")
if mw is not None:
    c = d[mw]
    c["_alignFlags"] = 45
    c["_left"] = 38; c["_right"] = 38; c["_top"] = 38; c["_bottom"] = 38
    c["_originalWidth"] = 140; c["_originalHeight"] = 140
img = find_path(d, data, "头像/mask/img")
set_pos(d, img, 0, 0)
set_size(d, img, 140, 140)
iw = find_comp(d, img, "cc.Widget")
if iw is not None:
    c = d[iw]
    c["_alignFlags"] = 45
    c["_left"] = 0; c["_right"] = 0; c["_top"] = 0; c["_bottom"] = 0
    c["_originalWidth"] = 140; c["_originalHeight"] = 140

# ============ ID / 昵称 / 复制 ============
txt = find_path(d, data, "txt")
set_pos(d, txt, -149, 406)
set_size(d, txt, 40, 28)
set_anchor(d, txt, 0, 0.5)
set_label(d, txt, size=21, line=24, color=(216, 190, 178, 255), halign=0, valign=1, overflow=0, wrap=False)
idn = find_path(d, data, "id")
set_pos(d, idn, -114, 406)
set_size(d, idn, 110, 28)
set_anchor(d, idn, 0, 0.5)
set_label(d, idn, size=21, line=24, color=(216, 190, 178, 255), halign=0, valign=1, overflow=0, wrap=False)
copy_i = find_path(d, data, "复制ID")
set_pos(d, copy_i, -25, 406)
set_size(d, copy_i, 36, 36)
set_sprite(d, copy_i, sf("userinfo_copy_v10"), 0, 0)

name_i = find_path(d, data, "name")
set_pos(d, name_i, -149, 360)
set_size(d, name_i, 310, 48)
set_anchor(d, name_i, 0, 0.5)
set_label(d, name_i, size=37, line=44, color=(255, 244, 228, 255), halign=0, valign=1, overflow=2, wrap=False)
if find_comp(d, name_i, "cc.LabelShadow") is None:
    add_comp(d, name_i, sh_tmpl)
set_shadow(d, name_i, True, (54, 8, 12, 210), (0, 2), 1.5)

# ============ 语音聊天 Toggle ============
tog = find_path(d, data, "屏蔽语音")
set_pos(d, tog, 212, 360)
set_size(d, tog, 190, 44)
bg = find_path(d, tog, "Background")
set_pos(d, bg, 53, 0); set_size(d, bg, 96, 64)
set_sprite(d, bg, sf("userinfo_toggle_bg_v10"), 0, 0)
ck = find_path(d, tog, "checkmark")
set_pos(d, ck, 53, 0); set_size(d, ck, 96, 64)
set_sprite(d, ck, sf("userinfo_toggle_on_v10"), 0, 0)
vt = find_path(d, tog, "语音聊天")
set_pos(d, vt, -47, 0); set_size(d, vt, 100, 30)
set_label(d, vt, size=21, line=24, color=(242, 214, 204, 255), halign=1, valign=1, overflow=0, wrap=False)
if find_comp(d, vt, "cc.LabelShadow") is None:
    add_comp(d, vt, sh_tmpl)
set_shadow(d, vt, True, (26, 6, 10, 170), (0, 1.5), 1.2)

# ============ 语音回放 / 赠送 / 充值 ============
play = find_path(d, data, "语音回放")
set_pos(d, play, -165, 208); set_size(d, play, 324, 96)
set_sprite(d, play, sf("userinfo_btn_secondary_v10"), 0, 0)
if find_comp(d, play, "cc.Widget") is None:
    add_widget(d, play, -165, 208, 324, 96, wgt_tmpl)
else:
    set_widget_center(d, play, -165, 208, 324, 96)
play_txt = find_path(d, play, "V8文字")
set_pos(d, play_txt, 15, 0); set_size(d, play_txt, 180, 40)
set_label(d, play_txt, size=28, line=32, color=(255, 244, 230, 255), halign=1, valign=1, overflow=0, wrap=False)
if find_comp(d, play_txt, "cc.LabelShadow") is None:
    add_comp(d, play_txt, sh_tmpl)
set_shadow(d, play_txt, True, (60, 8, 12, 190), (0, 2), 1.5)
mic = find_path(d, play, "V8麦克风")
set_pos(d, mic, -60, 0); set_size(d, mic, 32, 40)
set_sprite(d, mic, sf("userinfo_mic_v10"), 0, 0)

for btn_name, label_text in [("赠送", "赠送"), ("充值", "充值")]:
    bn = find_path(d, data, btn_name)
    set_pos(d, bn, 157, 208); set_size(d, bn, 340, 96)
    set_sprite(d, bn, sf("userinfo_btn_primary_v10"), 0, 0)
    if find_comp(d, bn, "cc.Widget") is None:
        add_widget(d, bn, 157, 208, 340, 96, wgt_tmpl)
    else:
        set_widget_center(d, bn, 157, 208, 340, 96)
    bl = find_path(d, bn, "V8文字")
    set_pos(d, bl, 0, 0); set_size(d, bl, 160, 44)
    set_label(d, bl, size=29, line=34, color=(92, 32, 20, 255), text=label_text, halign=1, valign=1, overflow=0, wrap=False)
    si = find_comp(d, bl, "cc.LabelShadow")
    if si is not None:
        d[si]["_enabled"] = False

# ============ 统计 ============
stats = find_path(d, data, "统计")
set_pos(d, stats, 0, -7); set_size(d, stats, 650, 354)
set_sprite(d, stats, sf("userinfo_stats_panel_v10"), 0, 0)
set_widget_center(d, stats, 0, -7, 650, 354)

stat_defs = [
    ("V8统计卡_总手数", "img", "总手数", -200, 94),
    ("V8统计卡_总胜率", "img", "总胜率", 0, 94),
    ("V8统计卡_摊牌率", "img", "摊牌率", 200, 94),
    ("V8统计卡_胜利", "img", "胜利", -200, -20),
    ("V8统计卡_平局", "img", "平局", 0, -20),
    ("V8统计卡_失败", "img", "失败", 200, -20),
]
# 卡片
for i, (card_name, _, _, cx, cy) in enumerate(stat_defs):
    cnode = find_path(d, stats, card_name)
    assert cnode is not None, card_name
    set_pos(d, cnode, cx, cy); set_size(d, cnode, 202, 118)
    set_sprite(d, cnode, sf("userinfo_statcard_v10"), 0, 0)
    set_widget_center(d, cnode, cx, cy, 202, 118)

# 标签/数值：按父节点 统计 本地坐标（设计中心 375,791）
labels_def = [
    ("img", -200, 116, "总手数"),
    ("img", 0, 116, "总胜率"),
    ("img", 200, 116, "摊牌率"),
    ("img", -200, 2, "胜利"),
    ("img", 0, 2, "平局"),
    ("img", 200, 2, "失败"),
]
# 同名 img 节点按顺序匹配
imgs = [c["__id__"] for c in d[stats]["_children"] if d[c["__id__"]].get("_name") == "img"]
# 前三个是六格标签，后三个是隐藏的入池率等；只处理前 3+3? 实际上子顺序可能为 6 个 img 后 3 个隐藏
# 精确按已有坐标/顺序：取前 6 个 active 为 true 的 img
active_imgs = [i for i in imgs if d[i].get("_active")]
# 原顺序：总手数,总胜率,摊牌率,胜利(no wait hidden 入池率 also name img and active false)
assert len(active_imgs) >= 6, len(active_imgs)
for k, (_, x, y, lab) in enumerate(labels_def):
    n = active_imgs[k]
    set_pos(d, n, x, y); set_size(d, n, 186, 34)
    set_label(d, n, size=22, line=26, color=(242, 214, 204, 255), text=lab, halign=1, valign=1, overflow=0, wrap=False)
    set_widget_center(d, n, x, y, 186, 34)
    if find_comp(d, n, "cc.LabelShadow") is None:
        add_comp(d, n, sh_tmpl)
    set_shadow(d, n, True, (28, 6, 10, 180), (0, 1.5), 1.2)

value_defs = [
    ("总手数", -200, 76, 78),
    ("总胜率", 0, 76, 78),
    ("摊牌率", 200, 76, 78),
    ("胜利", -200, -38, -36),
    ("平局", 0, -38, -36),
    ("失败", 200, -38, -36),
]
for name, x, yv, ys in value_defs:
    vn = find_path(d, stats, name)
    assert vn is not None, name
    set_pos(d, vn, x, yv); set_size(d, vn, 180, 44)
    set_label(d, vn, size=30, line=36, color=(255, 226, 166, 255), halign=1, valign=1, overflow=0, wrap=False)
    set_widget_center(d, vn, x, yv, 180, 44)
    set_shadow(d, vn, True, (70, 10, 14, 200), (0, 2), 1.5)
    d[vn]["_active"] = False  # 默认锁定态隐藏数值，显示四角星
    # 四角星节点
    sn = ensure_child(d, stats, "锁_" + name, x, ys, 96, 56, active=True)
    if find_comp(d, sn, "cc.Sprite") is None:
        add_comp(d, sn, spr_tmpl)
    set_sprite(d, sn, sf("userinfo_lock_stars_v10"), 0, 0)
    if find_comp(d, sn, "cc.Widget") is None:
        add_widget(d, sn, x, ys, 96, 56, wgt_tmpl)
    else:
        set_widget_center(d, sn, x, ys, 96, 56)

# 查看按钮
view = find_path(d, stats, "查看")
set_pos(d, view, 0, -121); set_size(d, view, 392, 84)
set_sprite(d, view, sf("userinfo_btn_view_locked_v10"), 0, 0)
set_widget_center(d, view, 0, -121, 392, 84)
vlab = find_path(d, view, "V8文字")
set_pos(d, vlab, 5, 0); set_size(d, vlab, 350, 38)
set_label(d, vlab, size=24, line=28, color=(255, 240, 224, 255), halign=1, valign=1, overflow=0, wrap=False)
if find_comp(d, vlab, "cc.LabelShadow") is None:
    add_comp(d, vlab, sh_tmpl)
set_shadow(d, vlab, True, (34, 6, 10, 180), (0, 1.5), 1.5)
unlock_n = ensure_child(d, view, "V10已解锁", 0, 0, 380, 72, active=False)
if find_comp(d, unlock_n, "cc.Sprite") is None:
    add_comp(d, unlock_n, spr_tmpl)
set_sprite(d, unlock_n, sf("userinfo_btn_unlocked_v10"), 0, 0)

# ============ 道具 3x2 ============
props = find_path(d, data, "道具")
set_pos(d, props, 0, -363); set_size(d, props, 650, 400)
if find_comp(d, props, "cc.Widget") is None:
    add_widget(d, props, 0, -363, 650, 400, wgt_tmpl)
else:
    set_widget_center(d, props, 0, -363, 650, 400)

# 节点名 -> (图标子节点, 设计显示尺寸, 卡片中心x, 卡片中心y, 是否热门)
prop_defs = [
    ("抓鸡", "鸡", (95.0, 86.0), -200, 89, False),
    ("钓鱼", "钓鱼图标", (86.0, 86.0), 0, 89, False),
    ("Nice", "Nice图标", (86.0, 86.0), 200, 89, True),
    ("大拇指", "拇指", (82.8, 86.0), -200, -89, False),
    ("炸弹", "炸弹", (71.4, 86.0), 0, -89, False),
    ("屎", "屎图标", (97.0, 86.0), 200, -89, False),
]
for pname, icon_child, (iw_, ih_), cx, cy, hot in prop_defs:
    pn = find_path(d, props, pname)
    assert pn is not None, pname
    set_pos(d, pn, cx, cy)
    set_size(d, pn, 214, 192) if hot else set_size(d, pn, 206, 184)
    d[pn]["_active"] = True
    set_sprite(d, pn, sf("userinfo_giftcard_hot_v10" if hot else "userinfo_giftcard_v10"), 0, 0)
    # 图标
    ic = find_node(d, pn, icon_child)
    assert ic is not None, (pname, icon_child)
    set_pos(d, ic, 0, 18); set_size(d, ic, iw_, ih_)
    # 价签
    ln = find_node(d, pn, "label copy")
    if ln is None:
        ln = find_node(d, pn, "label")
    assert ln is not None, pname
    # 统一重命名为 label copy? 不改现有名字（Nice 用的是 label），只改样式
    set_pos(d, ln, 11, -55); set_size(d, ln, 80, 30)
    set_label(d, ln, size=24, line=28, color=(255, 238, 176, 255) if hot else (255, 222, 160, 255),
              halign=1, valign=1, overflow=0, wrap=False)
    if find_comp(d, ln, "cc.LabelShadow") is None:
        add_comp(d, ln, sh_tmpl)
    set_shadow(d, ln, True, (28, 6, 8, 190), (0, 1.5), 1.2)

# 鲨鱼：与钓鱼重叠的遗留项，隐藏（保留节点）
shark = find_path(d, props, "鲨鱼")
if shark is not None:
    d[shark]["_active"] = False

# ============ 分隔线（已烘焙进标题图）与关闭按钮 ============
sep = find_path(d, data, "分隔线")
if sep is not None:
    d[sep]["_active"] = False

close_i = find_node(d, 1, "关闭")
set_pos(d, close_i, 281, 530); set_size(d, close_i, 120, 120)
set_sprite(d, close_i, sf("userinfo_close_v10"), 0, 0)
if find_comp(d, close_i, "cc.Widget") is None:
    add_widget(d, close_i, 281, 530, 120, 120, wgt_tmpl)
else:
    set_widget_center(d, close_i, 281, 530, 120, 120)

# 保存
json.dump(d, open(PANEL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PANEL, "objects", len(d))
