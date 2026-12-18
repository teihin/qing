#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把已确认的大厅重设计效果图 1:1 落到 panelMain.prefab：
- 发现页：背景/筹码装饰/品牌/设置/排行榜/资料卡/额度条/筛选条/加入房间/房间列表
- 房间对象模板（167）：椭圆舱卡片 + 8 玩家槽 + 状态三态
- Down 底部导航：新 dock 背景、中央发现徽章、四个水晶导航按钮
保留所有旧节点名/脚本引用契约，保留单行压缩 JSON 格式。"""
import os, json, copy, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
UUIDS = json.load(open(os.path.join(HERE, "asset_uuids.json"), encoding="utf-8"))
def SF(fn): return {"__uuid__": UUIDS[fn]}
MAT = {"__uuid__": "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}
FONT = {"__uuid__": "fd7307b2-666e-4c26-963d-59f787cad6fb"}

d = json.load(open(PREFAB, encoding="utf-8"))
N = len(d)

def new_obj(o):
    global N
    d.append(o); N += 1
    return len(d) - 1

def new_prefab_info():
    return new_obj({"__type__": "cc.PrefabInfo", "root": {"__id__": 1}, "asset": {"__id__": 0}, "fileId": "", "sync": False})

def mk_node(parent, name, x=0.0, y=0.0, w=10.0, h=10.0, anchor=(0.5, 0.5), active=True):
    pi = new_prefab_info()
    i = new_obj({
        "__type__": "cc.Node", "_name": name, "_objFlags": 0, "_parent": {"__id__": parent},
        "_children": [], "_active": active, "_components": [], "_prefab": {"__id__": pi},
        "_opacity": 255, "_color": {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255},
        "_contentSize": {"__type__": "cc.Size", "width": w, "height": h},
        "_anchorPoint": {"__type__": "cc.Vec2", "x": anchor[0], "y": anchor[1]},
        "_trs": {"__type__": "TypedArray", "ctor": "Float64Array", "array": [x, y, 0, 0, 0, 0, 1, 1, 1, 1]},
        "_eulerAngles": {"__type__": "cc.Vec3", "x": 0, "y": 0, "z": 0},
        "_skewX": 0, "_skewY": 0, "_is3DNode": False, "_groupIndex": 0, "groupIndex": 0, "_id": ""
    })
    d[parent]["_children"].append({"__id__": i})
    return i

def comp(node, typ):
    for c in d[node]["_components"]:
        co = d[c["__id__"]]
        if co["__type__"] == typ:
            return c["__id__"], co
    return None, None

def add_sprite(node, sf=None, enabled=True, size=None, color=None):
    cid, co = comp(node, "cc.Sprite")
    if co is None:
        co = copy.deepcopy(d[1877]); co["node"] = {"__id__": node}; co["_materials"] = [dict(MAT)]
        co["_id"] = ""
        cid = new_obj(co); d[node]["_components"].append({"__id__": cid})
    co["_enabled"] = enabled
    co["_type"] = 0; co["_sizeMode"] = 0
    if sf is not None: co["_spriteFrame"] = SF(sf)
    if size is not None: set_size(node, *size)
    if color is not None: d[node]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3] if len(color) > 3 else 255}
    return cid

def ensure_outline(node, enabled=True, color=(20, 8, 10, 190), width=1):
    cid, co = comp(node, "cc.LabelOutline")
    if co is None:
        co = {"__type__": "cc.LabelOutline", "_name": "", "_objFlags": 0, "node": {"__id__": node}, "_enabled": enabled,
              "_color": {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}, "_width": width, "_id": ""}
        cid = new_obj(co); d[node]["_components"].append({"__id__": cid})
    else:
        co["_enabled"] = enabled
        co["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
        co["_width"] = width
    return cid

def add_label(node, text, fs, lh, color=(255, 255, 255, 255), halign=1, valign=1, warp=False, outline=None, outline_color=(20, 8, 10, 190), outline_w=1):
    cid, co = comp(node, "cc.Label")
    if co is None:
        co = {
            "__type__": "cc.Label", "_name": "", "_objFlags": 0, "node": {"__id__": node}, "_enabled": True,
            "_materials": [dict(MAT)], "_srcBlendFactor": 770, "_dstBlendFactor": 771,
            "_string": text, "_N$string": text, "_fontSize": fs, "_lineHeight": lh,
            "_enableWrapText": warp, "_N$file": dict(FONT), "_isSystemFontUsed": False,
            "_spacingX": 0, "_batchAsBitmap": False, "_styleFlags": 0, "_underlineHeight": 0,
            "_N$horizontalAlign": halign, "_N$verticalAlign": valign, "_N$fontFamily": "Arial",
            "_N$overflow": 2, "_N$cacheMode": 0, "_id": ""
        }
        cid = new_obj(co); d[node]["_components"].append({"__id__": cid})
    else:
        co["_enabled"] = True
        co["_string"] = text; co["_N$string"] = text
        co["_fontSize"] = fs; co["_lineHeight"] = lh
        co["_N$horizontalAlign"] = halign; co["_N$verticalAlign"] = valign
        co["_enableWrapText"] = warp; co["_N$enableWrapText"] = warp
        co["_N$overflow"] = 2
        if "_N$file" not in co or co["_N$file"] is None: co["_N$file"] = dict(FONT)
    d[node]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
    if outline: ensure_outline(node, True, outline_color, outline_w)
    else: ensure_outline(node, False)
    return cid

def set_size(node, w, h):
    d[node]["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}

def set_anchor(node, ax, ay):
    d[node]["_anchorPoint"] = {"__type__": "cc.Vec2", "x": ax, "y": ay}

def set_pos(node, x, y):
    tr = d[node]["_trs"]["array"]; tr[0] = x; tr[1] = y

def set_active(node, a): d[node]["_active"] = a

def detach(parent, child_ids):
    keep = [c for c in d[parent]["_children"] if c["__id__"] not in child_ids]
    d[parent]["_children"] = keep

def reorder(parent, ids):
    d[parent]["_children"] = [{"__id__": i} for i in ids]

def find_child(node, name):
    for c in d[node]["_children"]:
        if d[c["__id__"]]["_name"] == name: return c["__id__"]
    return None

def set_widget(node, flags, left=0, right=0, top=0, bottom=0, ow=None, oh=None):
    cid, co = comp(node, "cc.Widget")
    if co is None:
        co = copy.deepcopy(d[4977]); co["node"] = {"__id__": node}; co["_id"] = ""
        cid = new_obj(co); d[node]["_components"].append({"__id__": cid})
    co["_enabled"] = True; co["alignMode"] = 1; co["_alignFlags"] = flags
    co["_left"] = left; co["_right"] = right; co["_top"] = top; co["_bottom"] = bottom
    co["_isAbsLeft"] = True; co["_isAbsRight"] = True; co["_isAbsTop"] = True; co["_isAbsBottom"] = True
    cs = d[node]["_contentSize"]
    co["_originalWidth"] = cs["width"] if ow is None else ow
    co["_originalHeight"] = cs["height"] if oh is None else oh
    return cid

def disable_widgets(node):
    for c in d[node]["_components"]:
        co = d[c["__id__"]]
        if co["__type__"] == "cc.Widget": co["_enabled"] = False

def find_toggle(node):
    for c in d[node]["_components"]:
        if d[c["__id__"]]["__type__"] == "cc.Toggle": return c["__id__"]
    for c in d[node]["_children"]:
        r = find_toggle(c["__id__"])
        if r is not None: return r
    return None

# 设计坐标(750x1624 左上原点) → 发现节点(中心原点, 预置 750x1334 编辑器参考系) 本地坐标
def local_xy(dx, dy): return dx - 375.0, 667.0 - dy
def local_top(dy, h=0): return 667.0 - (dy + h / 2.0)

# ---------- 1. 发现页 ----------
# 112 背景
set_size(112, 750, 1624); set_pos(112, 0, 0)
add_sprite(112, "lobby_bg.png", True)
set_widget(112, 45, 0, 0, 0, 0, 750, 1624)

# 127 额度条
set_size(127, 730, 92); set_pos(127, 0, local_top(266, 92))
add_sprite(127, "lobby_quota_bg.png", True)
set_widget(127, 17, top=266, ow=730, oh=92)
detach(127, {128, 135, 139})
set_pos(143, -285, -10); set_anchor(143, 0, 0.5); set_size(143, 180, 30)
add_label(143, "0", 22, 26, (246, 210, 148, 255), halign=0)
set_pos(147, 69, -10); set_anchor(147, 0, 0.5); set_size(147, 180, 30)
add_label(147, "0", 22, 26, (248, 236, 222, 255), halign=0)

# 601 过滤
set_size(601, 402, 88); set_pos(601, 215 - 375, local_top(342, 88))
add_sprite(601, None, False)
cid_s, co_s = comp(601, "cc.Sprite")
if co_s is not None:
    co_s["_enabled"] = True; co_s["_spriteFrame"] = SF("lobby_tabs_bg.png"); co_s["_type"] = 0; co_s["_sizeMode"] = 0
cid_l, co_l = comp(601, "cc.Layout")
if co_l is not None: co_l["_enabled"] = False
set_widget(601, 9, left=14, top=342, ow=402, oh=88)
detach(601, {602, 610})

def cfg_tab(tid, lx, label):
    set_pos(tid, lx, 0); set_size(tid, 88, 46)
    bg = find_child(tid, "Background"); ck = find_child(tid, "checkmark")
    add_sprite(bg, "lobby_tab_off.png", True, (88, 46))
    add_sprite(ck, "lobby_tab_on.png", True, (112, 70))
    set_active(bg, True)
    # 文本节点
    txt = None
    for c in d[tid]["_children"]:
        cn = d[c["__id__"]]
        if comp(c["__id__"], "cc.Label")[1] is not None: txt = c["__id__"]
    if txt is not None:
        set_pos(txt, 0, 0); set_size(txt, 88, 46)
        add_label(txt, label, 21, 26, (248, 240, 232, 255), halign=1)
        disable_widgets(txt)
    # 旧子装饰隐藏
    for c in d[tid]["_children"]:
        cid = c["__id__"]
        if cid not in (bg, ck, txt): set_active(cid, False)
    disable_widgets(bg); disable_widgets(ck)
    # Toggle 目标/勾选引用修正到当前 Sprite 组件
    tg = find_toggle(tid)
    if tg is not None:
        tco = d[tg]
        if bg is not None:
            bcid, _ = comp(bg, "cc.Sprite"); tco["_N$target"] = {"__id__": bcid}
        if ck is not None:
            ccid, _ = comp(ck, "cc.Sprite"); tco["checkMark"] = {"__id__": ccid}

cfg_tab(612, -136, "全")
cfg_tab(630, -44, "小")
cfg_tab(648, 43, "中")
cfg_tab(666, 131, "大")
# 全 默认选中
for c in d[612]["_children"]:
    if d[c["__id__"]]["_name"] == "checkmark": set_active(c["__id__"], True)
tg612 = find_toggle(612); d[tg612]["_N$isChecked"] = True

# 空位条件
set_pos(684, 0, 0); set_size(684, 374, 74)
t685 = find_toggle(684)
t685_node = d[t685]["node"]["__id__"]
set_pos(t685_node, 217.5, 1.5); set_size(t685_node, 33, 33)
bg = find_child(t685_node, "Background"); ck = find_child(t685_node, "checkmark")
add_sprite(bg, "lobby_check_off.png", True, (33, 33)); set_active(bg, True)
add_sprite(ck, "lobby_check_on.png", True, (33, 33)); set_active(ck, False)
for c in d[t685_node]["_children"]:
    if c["__id__"] not in (bg, ck, 698): set_active(c["__id__"], False)
d[t685]["_N$target"] = {"__id__": comp(bg, "cc.Sprite")[0]}
d[t685]["checkMark"] = {"__id__": comp(ck, "cc.Sprite")[0]}
d[t685]["_N$isChecked"] = False
set_active(698, True); set_pos(698, 26.5, -1.5); set_anchor(698, 0, 0.5); set_size(698, 84, 26)
add_label(698, "有空位", 17, 22, (232, 212, 202, 255), halign=0)

# 加入房间
detach(606, {c["__id__"] for c in d[606]["_children"]})
set_pos(606, 416, 0); set_size(606, 222, 104)
add_sprite(606, "lobby_join.png", True, (222, 104))

# 738 大厅品牌（新 LOGO 牌匾）
set_size(738, 396, 140); set_pos(738, 192 - 375, local_top(-1, 140))
add_sprite(738, "lobby_brand.png", True)
set_widget(738, 9, left=-6, top=-1, ow=396, oh=140)
detach(738, {739, 742, 747})

# 729 设置入口
set_size(729, 90, 90); set_pos(729, 539 - 375, local_top(18, 90))
add_sprite(729, "lobby_icon_settings_hd.png", True)
set_widget(729, 9, left=494, top=18, ow=90, oh=90)
detach(729, {730})

# 709 排行榜
set_size(709, 176, 90); set_pos(709, 652 - 375, local_top(18, 90))
add_sprite(709, "lobby_rank.png", True)
set_widget(709, 9, left=564, top=18, ow=176, oh=90)

# 753 资料卡
set_size(753, 738, 190); set_pos(753, 0, local_top(104, 190))
add_sprite(753, "lobby_profile_bg.png", True)
set_widget(753, 17, top=104, ow=738, oh=190)
# 子节点顺序（其余保持 inactive）
reorder(753, [754, 792, 799, 859, 908, 806, 904, 810, 835, 840, 882, 796, 803, 878, 901])
# 头像（设计中心 96,199，相对资料卡中心 375,199 → -279,0）
set_size(754, 96, 96); set_pos(754, -279, 0)
mask754 = find_child(754, "mask")
if mask754 is None:
    mask754 = 755
img754 = find_child(mask754, "img") if mask754 is not None else None
if mask754 is not None:
    set_pos(mask754, 0, 0); set_size(mask754, 88, 88); disable_widgets(mask754)
    mc, mco = comp(mask754, "cc.Mask")
    if mco is not None: mco["_type"] = 1; mco["_segments"] = 40
if img754 is not None:
    set_pos(img754, 0, 0); set_size(img754, 88, 88); disable_widgets(img754)
# 去掉旧头像节点的其它子节点（旧框/旧字/旧按钮），只保留 mask 与金环
ring754 = find_child(754, "V8头像前框")
for c in list(d[754]["_children"]):
    cid = c["__id__"]
    if cid not in (mask754, ring754): detach(754, {cid})
if ring754 is None:
    ring754 = mk_node(754, "头像金环", 0, 0, 112, 112)
    add_sprite(ring754, "lobby_avatar_ring_profile.png", True, (112, 112))
else:
    # 清掉旧子节点
    detach(ring754, {c["__id__"] for c in d[ring754]["_children"]})
    set_pos(ring754, 0, 0); set_size(ring754, 112, 112); set_active(ring754, True)
    add_sprite(ring754, "lobby_avatar_ring_profile.png", True, (112, 112))
reorder(754, [mask754, ring754])
# 名称
set_pos(792, -215, 13); set_anchor(792, 0, 0.5); set_size(792, 190, 40)
add_label(792, "两棵树", 31, 38, (252, 242, 234, 255), halign=0, outline=True, outline_color=(18, 7, 9, 200), outline_w=1)
# ID
set_pos(799, -215, -29); set_anchor(799, 0, 0.5); set_size(799, 190, 28)
add_label(799, "ID: 157710", 20, 24, (188, 170, 166, 255), halign=0, outline=False)
# 复制按钮
set_pos(859, -43, -29); set_size(859, 32, 32)
for c in list(d[859]["_children"]): detach(859, {c["__id__"]})
add_sprite(859, "lobby_copy_icon.png", True, (32, 32))
# VIP文字
set_active(908, False)
set_pos(908, -57, 13); set_size(908, 78, 28)
add_label(908, "VIP 3", 15, 18, (244, 208, 142, 255), halign=0, outline=True, outline_color=(30, 12, 10, 200), outline_w=1)
# 金币 / 钻石数值
set_pos(806, 113, 33); set_anchor(806, 0, 0.5); set_size(806, 140, 30)
add_label(806, "0", 25, 30, (252, 238, 224, 255), halign=0, outline=True, outline_color=(24, 10, 12, 180), outline_w=1)
set_pos(904, 113, -23); set_anchor(904, 0, 0.5); set_size(904, 140, 30)
add_label(904, "0", 25, 30, (238, 246, 250, 255), halign=0, outline=True, outline_color=(24, 10, 12, 180), outline_w=1)
# 旧货币底/旧VIP卡等保持 inactive
for old in (796, 803, 840, 878, 901): set_active(old, False)

# 筹码装饰（新节点，底部靠左，设计区 (0,1330)-(170,1480)）
chips = mk_node(111, "筹码装饰", -290, -667 + 144 + 75, 170, 150)
add_sprite(chips, "lobby_chips.png", True, (170, 150))
set_widget(chips, 12, left=0, bottom=144, ow=170, oh=150)
# 放在背景之后，其余面板之前
kids = [c["__id__"] for c in d[111]["_children"] if c["__id__"] != chips]
idx112 = kids.index(112) if 112 in kids else 0
kids.insert(idx112 + 1, chips)
reorder(111, kids)

# 158 房间列表（设计：top 432，bottom 164，左右 0；item 355x454，gap 12）
detach_children = {c["__id__"] for c in d[158]["_children"]}
set_size(158, 750, 738); set_pos(158, 0, -134)
set_widget(158, 45, 0, 0, 432, 164, 750, 738)
set_size(159, 750, 738); set_pos(159, 0, 0)
set_widget(159, 45, 0, 0, 0, 0, 750, 738)
set_anchor(160, 0.5, 1); set_pos(160, 0, 369); set_size(160, 750, 738)
cidw, cow = comp(160, "cc.Widget")
if cow is not None: cow["_enabled"] = False
cl160, col_ = comp(160, "cc.Layout")
if col_ is not None: col_["_enabled"] = False
for c in d[158]["_components"]:
    co = d[c["__id__"]]
    if co["__type__"] == "55af2sKFClD1pPk4h4O5dyV":
        co["itemHeight"] = 454; co["spaceY"] = 12; co["columns"] = 2; co["spaceX"] = 12
        co["paddingTop"] = 0; co["paddingBottom"] = 0

# ---------- 2. 房间对象模板 167 ----------
set_size(167, 355, 454)
add_sprite(167, "lobby_card_bg.png", True, (355, 454))
# 清空旧子节点，重建有序内容
old_children = [c["__id__"] for c in d[167]["_children"]]
d[167]["_children"] = []

# 玩家槽位：复用旧玩家1~8子树结构，改造内部 mask/img/名字 + 新金属环
CFG = {"cx": 177.5, "cy": 227.0}
def LY(design_y): return CFG["cy"] - design_y
# 房号
n_no = 217
d[217]["_parent"] = {"__id__": 167}; d[167]["_children"].append({"__id__": n_no})
set_pos(n_no, 0, LY(89)); set_size(n_no, 240, 44)
add_label(n_no, "888888", 33, 40, (250, 244, 238, 255), halign=1, outline=True, outline_color=(18, 7, 10, 190), outline_w=1)

# 底皮底 + 底皮
n_stk_bg = mk_node(167, "底皮底", 0, LY(133), 150, 64)
add_sprite(n_stk_bg, "lobby_stake_capsule.png", True, (150, 64))
n_stk = mk_node(167, "底皮", 0, LY(133), 140, 34)
add_label(n_stk, "80/160", 25, 30, (255, 248, 242, 255), halign=1, outline=True, outline_color=(26, 6, 8, 190), outline_w=1)

# 时长人数 / 玩法 / 剩余
n_time = mk_node(167, "时长人数", 0, LY(207), 220, 24)
add_label(n_time, "10分 · 2/9人", 16.2, 22, (242, 198, 108, 255), halign=1, outline=True, outline_color=(20, 8, 10, 170), outline_w=1)
n_play = mk_node(167, "玩法", 0, LY(265.75), 180, 112)
add_label(n_play, "标准局\n可休", 20, 35.5, (248, 240, 232, 255), halign=1, warp=True, outline=True, outline_color=(18, 7, 10, 180), outline_w=1)
d[comp(n_play, "cc.Label")[0]]["_N$overflow"] = 1  # CLAMP，多行保持字号
n_rest = mk_node(167, "剩余", 0, LY(318.5), 220, 24)
add_label(n_rest, "剩余 10分", 16.2, 22, (242, 198, 108, 255), halign=1, outline=True, outline_color=(20, 8, 10, 170), outline_w=1)

# 状态三态胶囊 + 状态文字
st_y = LY(400.5)
n_st_live = mk_node(167, "状态_进行中", 0, st_y, 176, 68)
add_sprite(n_st_live, "lobby_status_live.png", True, (176, 68))
n_st_wait = mk_node(167, "状态_等待中", 0, st_y, 176, 68, active=False)
add_sprite(n_st_wait, "lobby_status_wait.png", True, (176, 68))
n_st_full = mk_node(167, "状态_已满", 0, st_y, 176, 68, active=False)
add_sprite(n_st_full, "lobby_status_full.png", True, (176, 68))
n_st_txt = mk_node(167, "状态文字", 4, st_y, 130, 30)
add_label(n_st_txt, "进行中", 20, 24, (255, 249, 244, 255), halign=1, outline=True, outline_color=(40, 8, 10, 190), outline_w=1)

# 私密（复用 253）
set_active(253, False)
d[253]["_parent"] = {"__id__": 167}; d[167]["_children"].append({"__id__": 253})
set_pos(253, 128, 192); set_size(253, 64, 26)
add_sprite(253, "lobby_private.png", True, (64, 26))

# 8 个玩家槽（复用 256/298/340/382/424/466/508/550）
PLAYER_IDS = [256, 298, 340, 382, 424, 466, 508, 550]
for slot, pid in enumerate(PLAYER_IDS):
    side_x = -139.5 if slot < 4 else 139.5
    row = slot % 4
    dy_local = LY(66 + row * 106)   # 161, 55, -51, -157
    d[pid]["_parent"] = {"__id__": 167}; d[167]["_children"].append({"__id__": pid})
    set_active(pid, False)
    set_pos(pid, side_x, dy_local); set_size(pid, 72, 84)
    # 关闭旧底图/按钮交互组件不可用性保持原样，Button interactable false
    for c in d[pid]["_components"]:
        co = d[c["__id__"]]
        if co["__type__"] == "cc.Sprite": co["_enabled"] = False
    mask = find_child(pid, "mask")
    name = find_child(pid, "名字")
    for c in list(d[pid]["_children"]):
        cid = c["__id__"]
        if cid not in (mask, name): detach(pid, {cid})
    if mask is not None:
        set_pos(mask, 0, 0); set_size(mask, 48, 48); disable_widgets(mask)
        mc, mco = comp(mask, "cc.Mask")
        if mco is not None: mco["_type"] = 1; mco["_segments"] = 32; mco["_enabled"] = True
        img = find_child(mask, "img")
        if img is not None:
            set_pos(img, 0, 0); set_size(img, 48, 48); disable_widgets(img)
            ic, ico = comp(img, "cc.Sprite")
            if ico is not None: ico["_enabled"] = True; ico["_sizeMode"] = 0; ico["_type"] = 0
    if name is not None:
        set_pos(name, 0, -33); set_anchor(name, 0.5, 0.5); set_size(name, 68, 16)
        add_label(name, "玩家", 11.2, 14, (244, 232, 222, 255), halign=1, outline=True, outline_color=(16, 6, 8, 210), outline_w=1)
    ring = mk_node(pid, "头像环", 0, -0.5, 52, 52)
    add_sprite(ring, "lobby_avatar_ring_slot.png", True, (52, 52))
    # 顺序：mask → 头像环 → 名字
    order = [x for x in (mask, ring, name) if x is not None]
    reorder(pid, order)

# ---------- 3. Down 底部导航 ----------
set_size(1813, 750, 180); set_pos(1813, 0, -667 + 90)
add_sprite(1813, "lobby_nav_bg.png", True)
set_widget(1813, 20, bottom=0, ow=750, oh=180)
# 去掉旧底图节点 1814（含完整导航图）
detach(1813, {1814})
# 顺序：客服 / 发现 / 俱乐部 / 推广 / 我的
reorder(1813, [1820, 1840, 1852, 1830, 1864])

def nav_toggle(node_id, x, y, kind, label, checked=False):
    set_pos(node_id, x, y); set_size(node_id, 130, 126)
    bg = find_child(node_id, "Background"); ck = find_child(node_id, "checkmark")
    if bg is not None:
        set_pos(bg, 0, 0); add_sprite(bg, f"lobby_nav_{kind}.png", True, (130, 126)); set_active(bg, True)
        disable_widgets(bg)
    if ck is not None:
        set_pos(ck, 0, 0); add_sprite(ck, f"lobby_nav_{kind}_on.png", True, (130, 126))
        disable_widgets(ck)
    for c in list(d[node_id]["_children"]):
        cid = c["__id__"]
        if cid not in (bg, ck) and cid not in (red_dots.get(node_id, ())):
            detach(node_id, {cid})
    tg = find_toggle(node_id)
    if tg is not None:
        tco = d[tg]
        if bg is not None: tco["_N$target"] = {"__id__": comp(bg, "cc.Sprite")[0]}
        if ck is not None: tco["checkMark"] = {"__id__": comp(ck, "cc.Sprite")[0]}
        tco["_N$isChecked"] = checked

red_dots = {}  # 保留 客服/我的 的红点

# 客服 Button
set_pos(1820, -274, 4); set_size(1820, 130, 126)
add_sprite(1820, "lobby_nav_service.png", True, (130, 126))
red1 = find_child(1820, "红点")
if red1 is not None:
    set_pos(red1, 38, 40); set_size(red1, 22, 22); set_active(red1, False)
    red_dots[1820] = (red1,)

# 推广 Toggle
nav_toggle(1830, -150, 4, "promo", "推广", checked=False)
# 俱乐部 Toggle
nav_toggle(1852, 149, 4, "club", "俱乐部", checked=False)
# 我的 Toggle（保留红点）
red_mine = find_child(1864, "红点")
red_dots[1864] = (red_mine,) if red_mine is not None else ()
nav_toggle(1864, 273, 4, "mine", "我的", checked=False)
if red_mine is not None:
    set_pos(red_mine, 38, 40); set_size(red_mine, 22, 22); set_active(red_mine, False)

# 发现 中央徽章 Toggle：去掉旧 Background/checkmark/New Node，节点本身挂徽章图
set_pos(1840, 0, 54); set_size(1840, 190, 190)
for c in list(d[1840]["_children"]): detach(1840, {c["__id__"]})
add_sprite(1840, "lobby_nav_center.png", True, (190, 190))
tg1840 = find_toggle(1840)
if tg1840 is not None:
    d[tg1840]["_N$target"] = None; d[tg1840]["checkMark"] = None
    d[tg1840]["_N$isChecked"] = True
    d[tg1840]["clickEvents"] = []

# 写回：保持单行压缩 JSON
with open(PREFAB, "w", encoding="utf-8") as f:
    json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
print("panelMain.prefab updated:", len(d), "objects,", os.path.getsize(PREFAB), "bytes")
