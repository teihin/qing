# -*- coding: utf-8 -*-
"""将「带入积分」V10 1:1 布局写入 panelGameView.prefab 的「带入窗口」子树。可重复执行。"""
import os, json, copy, random

ROOT = "/Volumes/SSD/qing"
SRC22 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/22-带入积分")
IDS = json.load(open(os.path.join(SRC22, "buyin_ids.json"), encoding="utf-8"))["ids"]
PANEL = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
PINGFF = {"__uuid__": "fd7307b2-666e-4c26-963d-59f787cad6fb"}

rng = random.Random(221216)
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
    c["_isTrimmedMode"] = False


def set_label(d, idx, size=None, line=None, color=None, text=None, halign=None, valign=None, overflow=None,
              wrap=None, enabled=None, font=None):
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
        c["_string"] = text
        c["_N$string"] = text
    if halign is not None:
        c["_N$horizontalAlign"] = halign
    if valign is not None:
        c["_N$verticalAlign"] = valign
    if overflow is not None:
        c["_N$overflow"] = overflow
    if wrap is not None:
        c["_enableWrapText"] = wrap
    if font is not None:
        c["_N$file"] = font
        c["_isSystemFontUsed"] = False
        c["_N$fontFamily"] = "PingFF"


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


def disable_widgets(d, idx):
    for cr in d[idx].get("_components") or []:
        c = d[cr["__id__"]]
        if c.get("__type__") == "cc.Widget":
            c["_enabled"] = False


def set_widget_center(d, idx, hc, vc, ow=None, oh=None):
    ci = find_comp(d, idx, "cc.Widget")
    if ci is None:
        return False
    c = d[ci]
    c["_enabled"] = True
    c["alignMode"] = 2
    c["_alignFlags"] = 18
    c["_target"] = None
    c["_left"] = 0; c["_right"] = 0; c["_top"] = 0; c["_bottom"] = 0
    c["_horizontalCenter"] = hc
    c["_verticalCenter"] = vc
    if ow is not None:
        c["_originalWidth"] = ow
    if oh is not None:
        c["_originalHeight"] = oh
    return True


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
    return wi


def insert_child_before(d, parent, child, before_name):
    kids = d[parent]["_children"]
    ref = None
    for c in kids:
        if c["__id__"] == child:
            ref = c
            break
    assert ref is not None
    kids.remove(ref)
    pos = None
    for i, c in enumerate(kids):
        if d[c["__id__"]].get("_name") == before_name:
            pos = i
            break
    assert pos is not None, before_name
    kids.insert(pos, ref)


d = json.load(open(PANEL, encoding="utf-8"))
root = find_node(d, 1, "带入窗口")
assert root is not None
bk = find_node(d, root, "bk")
assert bk is not None

# 模板组件
base_spr_node = find_node(d, bk, "V8底板")
spr_tmpl = copy.deepcopy(d[find_comp(d, base_spr_node, "cc.Sprite")])
wgt_tmpl = copy.deepcopy(d[find_comp(d, root, "cc.Widget")])
lbl_src = find_node(d, root, "已带入")
lbl_tmpl = copy.deepcopy(d[find_comp(d, lbl_src, "cc.Label")])
sh_tmpl = copy.deepcopy(d[find_comp(d, lbl_src, "cc.LabelShadow")])

# ============ 遮罩 ============
mask = find_node(d, root, "mask")
d[mask]["_opacity"] = 150
set_size(d, mask, 750, 1334)

# ============ 主面板 / 标题 / 关闭 ============
panel_n = find_path(d, bk, "V8底板")
set_pos(d, panel_n, 0, 38)
set_size(d, panel_n, 726, 804)
set_sprite(d, panel_n, sf("buyin_panel_v10"), 0, 0)

title = find_path(d, bk, "V8标题")
set_pos(d, title, 0, 416)
set_size(d, title, 420, 160)
set_sprite(d, title, sf("buyin_title_v10"), 0, 0)

close_n = find_path(d, bk, "关闭上上层")
set_pos(d, close_n, 281, 344)
set_size(d, close_n, 120, 120)
set_sprite(d, close_n, sf("buyin_close_v10"), 0, 0)

# ============ 旧蓝版合成底图保持隐藏 ============
for nm in ("V8_selection", "V8_amount", "V8_balance"):
    n = find_node(d, root, nm)
    if n is not None:
        d[n]["_active"] = False

# ============ 新增金额凹槽 / 积分内卡背景（插在首个数值底框之前） ============
amount_bg = ensure_child(d, root, "V10金额底框", 0, 220, 590, 164, True)
if find_comp(d, amount_bg, "cc.Sprite") is None:
    add_comp(d, amount_bg, spr_tmpl)
set_sprite(d, amount_bg, sf("buyin_amount_bg_v10"), 0, 0)
disable_widgets(d, amount_bg)
add_widget(d, amount_bg, 0, 220, 590, 164, wgt_tmpl)
insert_child_before(d, root, amount_bg, "数值底框")

balance_bg = ensure_child(d, root, "V10积分底框", 0, -54, 594, 188, True)
if find_comp(d, balance_bg, "cc.Sprite") is None:
    add_comp(d, balance_bg, spr_tmpl)
set_sprite(d, balance_bg, sf("buyin_balance_card_v10"), 0, 0)
disable_widgets(d, balance_bg)
add_widget(d, balance_bg, 0, -54, 594, 188, wgt_tmpl)
insert_child_before(d, root, balance_bg, "数值底框")

# ============ 本次带入标题条 ============
cap = find_node(d, root, "V8_caption")
d[cap]["_active"] = True
set_pos(d, cap, 0, 316)
set_size(d, cap, 360, 48)
set_sprite(d, cap, sf("buyin_caption_v10"), 0, 0)
disable_widgets(d, cap)

# ============ 大数字 msg ============
msg = find_node(d, root, "msg")
set_pos(d, msg, 0, 216)
set_size(d, msg, 480, 130)
set_anchor(d, msg, 0.5, 0.5)
set_label(d, msg, size=106, line=124, color=(255, 228, 176), text="0", halign=1, valign=1, overflow=2, wrap=False, font=PINGFF)
set_shadow(d, msg, True, (42, 6, 10, 220), (0, 3), 2.5)
disable_widgets(d, msg)

# ============ 滑杆 ============
slider = find_node(d, root, "Slider")
set_pos(d, slider, 0, 102)
set_size(d, slider, 514, 45)
set_anchor(d, slider, 0.5, 0.5)
sl = d[find_comp(d, slider, "cc.Slider")]
sl["progress"] = 0
sl["_N$progress"] = 0
pb = d[find_comp(d, slider, "cc.ProgressBar")]
pb["_N$totalLength"] = 514
pb["_N$progress"] = 0
pb["_N$mode"] = 0

bg_n = find_node(d, slider, "Background")
set_pos(d, bg_n, 0, 0)
set_size(d, bg_n, 514, 18)
set_anchor(d, bg_n, 0.5, 0.5)
set_sprite(d, bg_n, sf("buyin_slider_track_v10"), 0, 0)
disable_widgets(d, bg_n)

fill_n = find_node(d, slider, "Fill")
set_pos(d, fill_n, 0, 0)
set_size(d, fill_n, 514, 18)
set_anchor(d, fill_n, 0.5, 0.5)
set_sprite(d, fill_n, sf("buyin_slider_fill_v10"), 0, 1)

handle = find_node(d, slider, "Handle")
set_pos(d, handle, -257, 0)
set_size(d, handle, 76, 76)
set_anchor(d, handle, 0.5, 0.5)
set_sprite(d, handle, sf("buyin_handle_v10"), 0, 0)

# ============ 最低 / 最高 ============
min_l = find_node(d, root, "V8_minimum")
set_anchor(d, min_l, 0, 0.5)
set_pos(d, min_l, -289, 58)
set_size(d, min_l, 60, 36)
set_sprite(d, min_l, sf("buyin_label_min_v10"), 0, 0)
disable_widgets(d, min_l)

max_l = find_node(d, root, "V8_maximum")
set_anchor(d, max_l, 1, 0.5)
set_pos(d, max_l, 193, 58)
set_size(d, max_l, 60, 36)
set_sprite(d, max_l, sf("buyin_label_max_v10"), 0, 0)
disable_widgets(d, max_l)

min_v = find_node(d, root, "V8最低值")
set_anchor(d, min_v, 0, 0.5)
set_pos(d, min_v, -229, 58)
set_size(d, min_v, 130, 36)
set_label(d, min_v, size=24, line=34, color=(255, 228, 176), text="0", halign=0, valign=1, overflow=2, wrap=False, font=PINGFF)
set_shadow(d, min_v, True, (42, 6, 10, 190), (0, 1.5), 1.5)
disable_widgets(d, min_v)

max_v = find_node(d, root, "V8最高值")
set_anchor(d, max_v, 1, 0.5)
set_pos(d, max_v, 281, 58)
set_size(d, max_v, 84, 36)
set_label(d, max_v, size=25, line=34, color=(255, 228, 176), text="0", halign=2, valign=1, overflow=2, wrap=False, font=PINGFF)
set_shadow(d, max_v, True, (42, 6, 10, 190), (0, 1.5), 1.5)
disable_widgets(d, max_v)

# ============ 积分内卡文字（静态 sprite 标签 + 动态数值 Label） ============
already_lbl = find_node(d, root, "V8_already")
set_anchor(d, already_lbl, 0, 0.5)
set_pos(d, already_lbl, -255, -13)
set_size(d, already_lbl, 120, 40)
set_sprite(d, already_lbl, sf("buyin_label_bringin_v10"), 0, 0)
disable_widgets(d, already_lbl)

balance_lbl = find_node(d, root, "V8_balance_label")
set_anchor(d, balance_lbl, 0, 0.5)
set_pos(d, balance_lbl, -255, -95)
set_size(d, balance_lbl, 120, 40)
set_sprite(d, balance_lbl, sf("buyin_label_balance_v10"), 0, 0)
disable_widgets(d, balance_lbl)

# 已带入 数值 Label（3038 节点名为 已带入，且在 数值底框 之后）
already_val = None
for c in d[root]["_children"]:
    n = d[c["__id__"]]
    if n.get("_name") == "已带入" and find_comp(d, c["__id__"], "cc.Label") is not None:
        already_val = c["__id__"]
assert already_val is not None
set_anchor(d, already_val, 1, 0.5)
set_pos(d, already_val, 261, -13)
set_size(d, already_val, 140, 40)
set_label(d, already_val, size=33, line=40, color=(255, 228, 176), text="0", halign=2, valign=1, overflow=2, wrap=False, font=PINGFF)
set_shadow(d, already_val, True, (42, 8, 12, 210), (0, 2), 2.0)
disable_widgets(d, already_val)

gold_val = find_node(d, root, "gold")
set_anchor(d, gold_val, 1, 0.5)
set_pos(d, gold_val, 261, -95)
set_size(d, gold_val, 140, 40)
set_label(d, gold_val, size=33, line=40, color=(255, 228, 176), text="0", halign=2, valign=1, overflow=2, wrap=False, font=PINGFF)
set_shadow(d, gold_val, True, (42, 8, 12, 210), (0, 2), 2.0)
disable_widgets(d, gold_val)

# 旧提示保持隐藏
vh = find_node(d, root, "V8_hint")
if vh is not None:
    d[vh]["_active"] = False

# ============ 按钮 ============
confirm = find_node(d, root, "确认带入")
set_pos(d, confirm, 157, -248)
set_size(d, confirm, 324, 96)
set_sprite(d, confirm, sf("buyin_btn_confirm_v10"), 0, 0)
disable_widgets(d, confirm)
add_widget(d, confirm, 157, -248, 324, 96, wgt_tmpl)

cancel = find_node(d, root, "关闭上层")
set_pos(d, cancel, -157, -248)
set_size(d, cancel, 324, 96)
set_sprite(d, cancel, sf("buyin_btn_cancel_v10"), 0, 0)
disable_widgets(d, cancel)
add_widget(d, cancel, -157, -248, 324, 96, wgt_tmpl)

# ============ 提示 Label ============
hint = ensure_child(d, root, "V10提示", 0, -176, 360, 30, True)
if find_comp(d, hint, "cc.Label") is None:
    add_comp(d, hint, lbl_tmpl)
    add_comp(d, hint, sh_tmpl)
set_anchor(d, hint, 0.5, 0.5)
set_label(d, hint, size=22, line=28, color=(172, 138, 126), text="拖动滑杆选择带入积分",
          halign=1, valign=1, overflow=2, wrap=False, font=PINGFF)
set_shadow(d, hint, True, (22, 4, 8, 170), (0, 1.5), 1.5)
disable_widgets(d, hint)
add_widget(d, hint, 0, -176, 360, 30, wgt_tmpl)
insert_child_before(d, root, hint, "确认带入")

# 其他旧隐藏节点保持原状态
for nm in ("充值", "编辑", "实时扣钻石", "钻石余额", "余额不足提示"):
    n = find_node(d, root, nm)
    if n is not None:
        # 余额不足提示在运行时由 panelGameView 控制，保持原 active=false
        if nm == "余额不足提示":
            d[n]["_active"] = False

json.dump(d, open(PANEL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched buyin subtree; prefab objects:", len(d), "root:", root)
