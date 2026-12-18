# -*- coding: utf-8 -*-
"""将 V10 牌局回顾 / 文字牌谱 1:1 布局写入 panelGameView.prefab、回顾对象.prefab、文字牌谱对象.prefab。可重复执行。"""
import os, json, copy, random

ROOT = "/Volumes/SSD/qing"
SRC20 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/20-牌局回顾与文字牌谱")
IDS = json.load(open(os.path.join(SRC20, "review_paipu_ids.json"), encoding="utf-8"))["ids"]
IDS10 = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算/review_ids.json"), encoding="utf-8"))["ids"]
AVATAR_SF = "3e6a26fc-c7d1-501c-9039-e87edcb2a2a7"  # resources/avatars 头像01 spine frame
PANEL = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/回顾对象.prefab")
PAIPU_ROW = os.path.join(ROOT, "assets/resources/Prefabs/文字牌谱对象.prefab")


def sf(name):
    if name in IDS:
        return {"__uuid__": IDS[name]["sf"]}
    if name in IDS10:
        return {"__uuid__": IDS10[name]["sf"]}
    raise KeyError(name)


def col(r, g, b, a=255):
    return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}


def vec2(x, y):
    return {"__type__": "cc.Vec2", "x": x, "y": y}


def sz(w, h):
    return {"__type__": "cc.Size", "width": w, "height": h}


def trs(x, y):
    return {"__type__": "TypedArray", "ctor": "Float64Array", "array": [x, y, 0, 0, 0, 0, 1, 1, 1, 1]}


def fid():
    chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ+="
    return "".join(random.choice(chars) for _ in range(22))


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
    d[idx]["_trs"]["array"][0] = x
    d[idx]["_trs"]["array"][1] = y


def set_size(d, idx, w, h):
    d[idx]["_contentSize"] = sz(w, h)


def set_label(d, idx, size=None, line=None, color=None, text=None, halign=None, valign=None, overflow=None, enabled=True):
    ci = find_comp(d, idx, "cc.Label")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = enabled
    if size is not None:
        c["_fontSize"] = size
    if line is not None:
        c["_lineHeight"] = line
    if color is not None:
        c["_color"] = col(*color)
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


def set_widget(d, idx, flags=None, left=None, right=None, top=None, bottom=None, ow=None, oh=None, enabled=True, align_mode=2):
    ci = find_comp(d, idx, "cc.Widget")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = enabled
    c["alignMode"] = align_mode
    if flags is not None:
        c["_alignFlags"] = flags
    for k, v in (("_left", left), ("_right", right), ("_top", top), ("_bottom", bottom)):
        if v is not None:
            c[k] = v
    if ow is not None:
        c["_originalWidth"] = ow
    if oh is not None:
        c["_originalHeight"] = oh


def set_layout(d, idx, layout_type=2, resize=1, pad_l=0, pad_r=0, pad_t=0, pad_b=0, space_x=0, space_y=0,
               vdir=1, hdir=0, w=0, h=0):
    ci = find_comp(d, idx, "cc.Layout")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = True
    c["_N$layoutType"] = layout_type
    c["_resize"] = resize
    c["_layoutSize"] = sz(w, h)
    c["_N$paddingLeft"] = pad_l
    c["_N$paddingRight"] = pad_r
    c["_N$paddingTop"] = pad_t
    c["_N$paddingBottom"] = pad_b
    c["_N$spacingX"] = space_x
    c["_N$spacingY"] = space_y
    c["_N$verticalDirection"] = vdir
    c["_N$horizontalDirection"] = hdir


def set_sprite(d, idx, frame=None, size_mode=0, typ=0, enabled=True):
    ci = find_comp(d, idx, "cc.Sprite")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = enabled
    if frame is not None:
        c["_spriteFrame"] = frame
    c["_type"] = typ
    c["_sizeMode"] = size_mode
    c["_isTrimmedMode"] = True


def add_obj(d, obj):
    d.append(obj)
    return len(d) - 1


def new_node(d, name, parent, x, y, w, h, active=True, root=1):
    pi = add_obj(d, {"__type__": "cc.PrefabInfo", "root": {"__id__": root}, "asset": {"__id__": 0},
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


def ensure_child(d, parent, name, x, y, w, h, active=True, root=1):
    idx = find_node(d, parent, name)
    if idx is None:
        return new_node(d, name, parent, x, y, w, h, active, root)
    set_pos(d, idx, x, y)
    set_size(d, idx, w, h)
    d[idx]["_active"] = active
    return idx


def add_comp_obj(d, node_idx, tmpl_obj, skip_node=True):
    obj = copy.deepcopy(tmpl_obj)
    obj["node"] = {"__id__": node_idx}
    obj["_id"] = ""
    ci = add_obj(d, obj)
    d[node_idx]["_components"].append({"__id__": ci})
    return ci


def get_tmpl(d, idx, typ):
    ci = find_comp(d, idx, typ)
    return d[ci] if ci is not None else None


# ============ 1. panelGameView.prefab ============
d = json.load(open(PANEL, encoding="utf-8"))
root0 = find_node(d, 1, "牌局回顾")
assert root0 and d[root0]["_contentSize"]["width"] == 750
bg2_i = find_node(d, root0, "BG2")
if bg2_i is not None:
    d[bg2_i]["_opacity"] = 170  # 半透明背景，可透过看见牌桌

# 1.1 标题底图（去掉旧右侧三钻），标题文字保持 V10标题 位置/字号
label_i = find_node(d, root0, "label")
set_sprite(d, label_i, sf("review_title_bg_ingame_v10"), 0, 0)
set_size(d, label_i, 750, 130)
set_widget(d, label_i, flags=41, left=0, right=0, top=0, ow=750, oh=130)
lab_lbl = find_comp(d, label_i, "cc.Label")
if lab_lbl is not None:
    # 同一节点同时挂 Sprite 与 Label 时引擎只认 Label 渲染器（即使 Label 被禁用），导致标题底图不绘制；直接移除残留 Label
    d[lab_lbl]["_enabled"] = False
    d[label_i]["_components"] = [c for c in d[label_i]["_components"] if c["__id__"] != lab_lbl]
v10_title = find_node(d, label_i, "V10标题")
set_pos(d, v10_title, -167, -15)
set_size(d, v10_title, 240, 60)
set_label(d, v10_title, size=48, line=56, color=(255, 250, 250), text="牌局回顾", halign=1, valign=1, overflow=2)
li_out = find_comp(d, v10_title, "cc.LabelOutline")
if li_out is not None:
    d[li_out]["_color"] = col(60, 8, 16, 190)
    d[li_out]["_width"] = 1.5
v10_title_sh = find_comp(d, v10_title, "cc.LabelShadow")
if v10_title_sh is None:
    tmpl_sh = get_tmpl(d, find_node(d, label_i, "V10标题"), "cc.LabelShadow")

# 1.2 关闭按钮换 X 圆钮
close_i = find_node(d, root0, "关闭上层")
set_size(d, close_i, 84, 84)
set_pos(d, close_i, -311, 583)
set_sprite(d, close_i, sf("review_close_v10"), 0, 0)
set_widget(d, close_i, flags=9, left=22, right=0, top=42, bottom=0, ow=84, oh=84)

# 1.3 地九王徽标：274x46，贴右上
tag_i = find_node(d, root0, "地方")
set_size(d, tag_i, 274, 46)
d[tag_i]["_anchorPoint"] = vec2(0.5, 0.5)
set_pos(d, tag_i, 208, 596)
set_sprite(d, tag_i, sf("review_mode_badge_v10"), 0, 0)
set_widget(d, tag_i, flags=9, left=446, right=0, top=61, bottom=0, ow=274, oh=46)

# 1.4 举报避让徽标（显示条件仍由脚本控制）
rep_i = find_node(d, root0, "举报")
set_widget(d, rep_i, flags=33, left=0, right=22, top=108, bottom=0, ow=104, oh=44)

# 1.5 信息条（牌局回顾态）：奖池/芒果位置贴合 1:1 设计
info_i = find_node(d, root0, "信息条")
set_sprite(d, info_i, sf("review_infobar"), 0, 0)
set_size(d, info_i, 702, 84)
set_widget(d, info_i, flags=41, left=24, right=24, top=144, bottom=0, ow=702, oh=84)

pool_title = find_node(d, root0, "奖池 copy")
set_size(d, pool_title, 64, 34)
set_pos(d, pool_title, -7, 481)
set_label(d, pool_title, size=24, line=28, color=(242, 226, 222), text="奖池", halign=0, valign=1, overflow=2)
set_widget(d, pool_title, flags=9, left=333, right=0, top=169, bottom=0, ow=64, oh=34)

pool_val = find_node(d, root0, "奖池")
set_size(d, pool_val, 80, 40)
set_pos(d, pool_val, 26, 481)
set_label(d, pool_val, size=32, line=36, color=(255, 224, 146), text="0", halign=1, valign=1, overflow=2)
set_widget(d, pool_val, flags=9, left=361, right=0, top=166, bottom=0, ow=80, oh=40)

mang_title = find_node(d, root0, "芒果标题")
set_size(d, mang_title, 64, 34)
set_pos(d, mang_title, 225, 481)
set_label(d, mang_title, size=24, line=28, color=(242, 226, 222), text="芒果", halign=0, valign=1, overflow=2)
set_widget(d, mang_title, flags=9, left=550, right=0, top=169, bottom=0, ow=64, oh=34)

mang_val = find_node(d, root0, "芒池")
set_size(d, mang_val, 80, 40)
set_pos(d, mang_val, 250, 481)
set_label(d, mang_val, size=32, line=36, color=(255, 224, 190), text="", halign=1, valign=1, overflow=2)
set_widget(d, mang_val, flags=9, left=585, right=0, top=166, bottom=0, ow=80, oh=40)

# 1.6 新增“文字信息条”节点（文字牌谱态）
label_tmpl = d[find_comp(d, find_node(d, find_node(d, find_node(d, root0, "文字牌谱"), "view"), "content"), "cc.Label")] if False else None
# 取 “New Label” 的 Label/Shadow 作为模板
wp_i = find_node(d, root0, "文字牌谱")
content_i = find_path(d, wp_i, "view/content")
one1 = find_node(d, content_i, "1")
head1 = find_node(d, one1, "标题")
nl1 = find_node(d, head1, "New Label")
lab_tmpl = copy.deepcopy(d[find_comp(d, nl1, "cc.Label")])
sh_tmpl = copy.deepcopy(d[find_comp(d, nl1, "cc.LabelShadow")])
out_tmpl = copy.deepcopy(d[find_comp(d, v10_title, "cc.LabelOutline")])

wgt_tmpl = copy.deepcopy(d[find_comp(d, info_i, "cc.Widget")])
spr_tmpl = copy.deepcopy(d[find_comp(d, info_i, "cc.Sprite")])


def add_label_node(dd, parent, name, x, y, w, h, text, fs, color, halign=1, valign=1, overflow=2, shadow=False, outline=False):
    n = ensure_child(dd, parent, name, x, y, w, h, True)
    li = add_comp_obj(dd, n, lab_tmpl)
    c = dd[li]
    c["node"] = {"__id__": n}
    c["_enabled"] = True
    c["string"] = text
    c["_N$string"] = text
    c["_fontSize"] = fs
    c["_lineHeight"] = int(round(fs * 1.18))
    c["_N$horizontalAlign"] = halign
    c["_N$verticalAlign"] = valign
    c["_N$overflow"] = overflow
    c["_enableWrapText"] = False
    d_node = dd[n]
    d_node["_color"] = col(*color)
    if shadow:
        si = add_comp_obj(dd, n, sh_tmpl)
        dd[si]["_enabled"] = True
        dd[si]["_color"] = col(16, 5, 8, 190)
        dd[si]["_offset"] = vec2(0, 1.5)
        dd[si]["_blur"] = 1.5
    if outline:
        oi = add_comp_obj(dd, n, out_tmpl)
        dd[oi]["_enabled"] = True
        dd[oi]["_color"] = col(40, 8, 14, 200)
        dd[oi]["_width"] = 1.2
    return n


def add_widget_node(dd, node_idx, flags, left=0, right=0, top=0, bottom=0, ow=0, oh=0):
    wi = add_comp_obj(dd, node_idx, wgt_tmpl)
    c = dd[wi]
    c["node"] = {"__id__": node_idx}
    c["_enabled"] = True
    c["alignMode"] = 2
    c["_target"] = None
    c["_alignFlags"] = flags
    c["_left"] = left; c["_right"] = right; c["_top"] = top; c["_bottom"] = bottom
    c["_verticalCenter"] = 0; c["_horizontalCenter"] = 0
    c["_isAbsLeft"] = True; c["_isAbsRight"] = True; c["_isAbsTop"] = True; c["_isAbsBottom"] = True
    c["_isAbsHorizontalCenter"] = True; c["_isAbsVerticalCenter"] = True
    c["_originalWidth"] = ow; c["_originalHeight"] = oh
    return wi


def add_sprite_node(dd, node_idx, frame, size_mode=0, typ=0):
    si = add_comp_obj(dd, node_idx, spr_tmpl)
    c = dd[si]
    c["node"] = {"__id__": node_idx}
    c["_enabled"] = True
    c["_spriteFrame"] = frame
    c["_type"] = typ
    c["_sizeMode"] = size_mode
    c["_isTrimmedMode"] = True
    c["_atlas"] = None
    return si


text_info = find_node(d, root0, "文字信息条")
if text_info is None:
    # 插到信息条之后
    text_info = new_node(d, "文字信息条", root0, 0, 481, 702, 84, False)
    kids = [c["__id__"] for c in d[root0]["_children"]]
    kids.remove(text_info)
    kids.insert(kids.index(info_i) + 1, text_info)
    d[root0]["_children"] = [{"__id__": k} for k in kids]
else:
    set_pos(d, text_info, 0, 481); set_size(d, text_info, 702, 84); d[text_info]["_active"] = False
if find_comp(d, text_info, "cc.Sprite") is None:
    add_sprite_node(d, text_info, sf("review_infobar_text_v10"))
else:
    set_sprite(d, text_info, sf("review_infobar_text_v10"), 0, 0)
if find_comp(d, text_info, "cc.Widget") is None:
    add_widget_node(d, text_info, 41, left=24, right=24, top=144, bottom=0, ow=702, oh=84)
else:
    set_widget(d, text_info, flags=41, left=24, right=24, top=144, bottom=0, ow=702, oh=84)

# 文字信息条子 Label：坐标系相对信息条中心（中心 screen = (375, 186)）
t_jushu = ensure_child(d, text_info, "文字局数", 132 - 375, 0, 170, 38, True)
if find_comp(d, t_jushu, "cc.Label") is None:
    add_label_node(d, text_info, "文字局数", 132 - 375, 0, 170, 38, "第 0 局", 30, (255, 224, 154), halign=1, shadow=True, outline=True)
else:
    set_size(d, t_jushu, 170, 38); set_pos(d, t_jushu, 132 - 375, 0)
    set_label(d, t_jushu, size=30, line=36, color=(255, 224, 154), text="第 0 局", halign=1, valign=1, overflow=2)

t_title = ensure_child(d, text_info, "文字牌谱标题", 228 - 375 + 80, 0, 160, 34, True)
if find_comp(d, t_title, "cc.Label") is None:
    add_label_node(d, text_info, "文字牌谱标题", 228 - 375 + 80, 0, 160, 34, "文字牌谱", 25, (255, 244, 240), halign=0, shadow=True)
else:
    set_size(d, t_title, 160, 34); set_pos(d, t_title, 228 - 375 + 80, 0)
    set_label(d, t_title, size=25, line=30, color=(255, 244, 240), text="文字牌谱", halign=0, valign=1, overflow=2)

t_stat = ensure_child(d, text_info, "文字统计", 0, 0, 260, 32, True)
if find_comp(d, t_stat, "cc.Label") is None:
    add_label_node(d, text_info, "文字统计", 0, 0, 260, 32, "0 轮 · 0 条", 23, (248, 216, 202), halign=2, shadow=True)
else:
    set_size(d, t_stat, 260, 32)
    set_label(d, t_stat, size=23, line=28, color=(248, 216, 202), text="0 轮 · 0 条", halign=2, valign=1, overflow=2)
set_pos(d, t_stat, 195, 0)
set_size(d, t_stat, 260, 32)
tw = find_comp(d, t_stat, "cc.Widget")
if tw is not None:
    d[tw]["_enabled"] = False

# 1.7 回顾列表 / 文字牌谱容器：加宽到 742 防裁掉行外发光，top 246
rl_i = find_node(d, root0, "回顾列表")
set_size(d, rl_i, 742, 1030)
set_widget(d, rl_i, flags=45, left=4, right=4, top=246, bottom=366, ow=742, oh=1030)
rl_view = find_node(d, rl_i, "view")
set_size(d, rl_view, 742, 1030)
set_widget(d, rl_view, flags=45, left=0, right=0, top=0, bottom=0, ow=742, oh=1030)
rl_content = find_node(d, rl_view, "content")
set_size(d, rl_content, 710, 110)
set_pos(d, rl_content, 0, 515)
set_widget(d, rl_content, flags=41, left=16, right=16, top=0, bottom=0, ow=710, oh=110, align_mode=1)
set_layout(d, rl_content, layout_type=2, resize=1, pad_l=0, pad_r=0, pad_t=0, pad_b=0, space_y=10, w=710, h=110)

set_size(d, wp_i, 742, 1050)
set_widget(d, wp_i, flags=45, left=4, right=4, top=246, bottom=328, ow=742, oh=1050)
wp_view = find_node(d, wp_i, "view")
set_size(d, wp_view, 742, 1050)
set_widget(d, wp_view, flags=45, left=0, right=0, top=0, bottom=0, ow=742, oh=1050)
set_size(d, content_i, 710, 0)
set_pos(d, content_i, 0, 525)
set_widget(d, content_i, flags=41, left=16, right=16, top=0, bottom=0, ow=710, oh=400, align_mode=1)
set_layout(d, content_i, layout_type=2, resize=1, pad_l=0, pad_r=0, pad_t=4, pad_b=0, space_y=12, w=710, h=400)

# 轮次分组 1/2/3
for ri, rname in enumerate(["1", "2", "3"]):
    g = find_node(d, content_i, rname)
    set_size(d, g, 710, 60)
    d[g]["_anchorPoint"] = vec2(0.5, 1)
    gw = find_comp(d, g, "cc.Widget")
    if gw is not None:
        d[gw]["_enabled"] = False
    if find_comp(d, g, "cc.Sprite") is None:
        add_sprite_node(d, g, sf("review_round_bg_ingame_v10"), 0, 1)
    else:
        set_sprite(d, g, sf("review_round_bg_ingame_v10"), 0, 1)
    set_layout(d, g, layout_type=2, resize=1, pad_l=0, pad_r=0, pad_t=8, pad_b=10, space_y=7, w=710, h=60)
    head = find_node(d, g, "标题")
    set_size(d, head, 694, 43)
    set_pos(d, head, 0, 0)
    d[head]["_anchorPoint"] = vec2(0.5, 0.5)
    set_sprite(d, head, sf("review_round_head_v10"), 0, 0)
    hw = find_comp(d, head, "cc.Widget")
    if hw is not None:
        d[hw]["_enabled"] = False
    # 标题 lbl 左对齐到屏幕 68（设计标题中心 114 -> 宽 92? 使用左对齐 x=-281 起点 68）
    nl = find_node(d, head, "New Label")
    set_size(d, nl, 180, 34); set_pos(d, nl, 114 - 375, 0)
    set_label(d, nl, size=26, line=31, color=(255, 232, 184), text=("第" + ["一", "二", "三"][ri] + "轮"), halign=1, valign=1, overflow=2)
    set_shadow(d, nl, True, (26, 8, 8, 210), (0, 1.5), 2)
    # 新增/复用决策标题
    dec = find_node(d, head, "决策标题")
    if dec is None:
        dec = add_label_node(d, head, "决策标题", 366 - 375, 0, 70, 28, "决策", 19, (248, 212, 196), halign=1, shadow=True)
    else:
        set_size(d, dec, 70, 28); set_pos(d, dec, 366 - 375, 0)
        set_label(d, dec, size=19, line=23, color=(248, 212, 196), text="决策", halign=1, valign=1, overflow=2)
    # 操作
    op = find_node(d, head, "V8操作标题")
    set_size(d, op, 80, 28); set_pos(d, op, 472 - 375, 0)
    set_label(d, op, size=19, line=23, color=(248, 212, 196), text="操作", halign=1, valign=1, overflow=2)
    set_shadow(d, op, True, (16, 5, 8, 170), (0, 1), 1)
    # 剩余钵钵
    rem = find_node(d, head, "New Label copy")
    set_size(d, rem, 140, 28); set_pos(d, rem, (704 - 375) - 70, 0)
    set_label(d, rem, size=19, line=23, color=(248, 212, 196), text="剩余钵钵", halign=2, valign=1, overflow=2)
    set_shadow(d, rem, True, (16, 5, 8, 170), (0, 1), 1)
    # list
    lst = find_node(d, g, "list")
    set_size(d, lst, 694, 0); set_pos(d, lst, 0, 0)
    d[lst]["_anchorPoint"] = vec2(0.5, 1)
    lw = find_comp(d, lst, "cc.Widget")
    if lw is not None:
        d[lw]["_enabled"] = False
    set_layout(d, lst, layout_type=2, resize=1, pad_l=0, pad_r=0, pad_t=0, pad_b=0, space_y=6, w=694, h=0)
    # 确保标题在 list 前
    kids = [c["__id__"] for c in d[g]["_children"]]
    if kids.index(head) > kids.index(lst):
        kids.remove(head); kids.insert(kids.index(lst), head)
        d[g]["_children"] = [{"__id__": k} for k in kids]

# 1.8 操作 tab：隐藏预置 V8文字 防止与烘焙文字重影
op_i = find_node(d, root0, "操作")
set_size(d, op_i, 620, 78)
set_widget(d, op_i, flags=4, left=0, right=0, top=0, bottom=206, ow=620, oh=78)
for tname in ("牌局回顾", "文字牌谱"):
    ti = find_node(d, op_i, tname)
    for sub in ("Background", "checkmark"):
        subi = find_node(d, ti, sub)
        if subi is None:
            continue
        v8 = find_node(d, subi, "V8文字")
        if v8 is not None:
            d[v8]["_active"] = False
            lc = find_comp(d, v8, "cc.Label")
            if lc is not None:
                d[lc]["_enabled"] = False

# 1.9 分页底部对齐到设计中心 y1512（1624 基准）
pg = find_node(d, root0, "分页")
set_size(d, pg, 710, 92)
set_widget(d, pg, flags=44, left=20, right=20, top=0, bottom=66, ow=710, oh=92)

# 1.10 翻牌按钮 128x56 + 钻标；翻牌提示 + 装饰；页脚装饰
flip = find_node(d, root0, "翻牌")
set_size(d, flip, 128, 56)
set_pos(d, flip, 277, -297)
set_sprite(d, flip, sf("review_flip_btn_v10"), 0, 0)
set_widget(d, flip, flags=36, left=0, right=34, top=0, bottom=305, ow=128, oh=56)
ft = find_node(d, flip, "标题")
set_size(d, ft, 100, 28); set_pos(d, ft, 0, 11)
set_label(d, ft, size=24, line=28, color=(255, 236, 216), text="翻牌", halign=1, valign=1, overflow=2)
fp = find_node(d, flip, "价格")
set_size(d, fp, 90, 22); set_pos(d, fp, 8, -15)
set_label(d, fp, size=16, line=19, color=(255, 224, 176), text="500钻", halign=1, valign=1, overflow=2)
gem = find_node(d, flip, "钻标")
if gem is None:
    gem = new_node(d, "钻标", flip, -30, -15, 14, 14, True)
    add_sprite_node(d, gem, sf("review_flip_gem_v10"), 0, 0)
else:
    set_pos(d, gem, -30, -15); set_size(d, gem, 14, 14)
    set_sprite(d, gem, sf("review_flip_gem_v10"), 0, 0)

tip = find_node(d, root0, "翻牌提示")
if tip is None:
    tip = add_label_node(d, root0, "翻牌提示", -278, 333, 260, 28, "翻牌可查看本局全部底牌", 20, (232, 204, 190), halign=0, shadow=True)
else:
    set_size(d, tip, 260, 28)
    set_label(d, tip, size=20, line=24, color=(232, 204, 190), text="翻牌可查看本局全部底牌", halign=0, valign=1, overflow=2)
if find_comp(d, tip, "cc.Widget") is None:
    add_widget_node(d, tip, 12, left=44, bottom=319, ow=260, oh=28)
else:
    set_widget(d, tip, flags=12, left=44, bottom=319, top=0, ow=260, oh=28)

tipdeco = find_node(d, root0, "翻牌提示装饰")
if tipdeco is None:
    tipdeco = new_node(d, "翻牌提示装饰", root0, 0, 0, 104, 16, True)
    add_sprite_node(d, tipdeco, sf("review_flip_deco_v10"), 0, 0)
    add_widget_node(d, tipdeco, 12, left=270, bottom=325, ow=104, oh=16)
else:
    set_size(d, tipdeco, 104, 16); set_sprite(d, tipdeco, sf("review_flip_deco_v10"), 0, 0)
    set_widget(d, tipdeco, flags=12, left=270, bottom=325, top=0, ow=104, oh=16)

footer = find_node(d, root0, "V10页脚装饰")
if footer is None:
    footer = new_node(d, "V10页脚装饰", root0, 0, -794, 366, 24, True)
    add_sprite_node(d, footer, sf("review_footer_deco_v10"), 0, 0)
    add_widget_node(d, footer, 4, left=0, right=0, bottom=18, ow=366, oh=24)
else:
    set_size(d, footer, 366, 24); set_sprite(d, footer, sf("review_footer_deco_v10"), 0, 0)
    set_widget(d, footer, flags=4, left=0, right=0, bottom=18, ow=366, oh=24)

# 确保层级顺序：文字信息条在信息条后；翻牌提示/装饰在翻牌附近、分页下方；页脚最后但位于 V10资源 前
def reorder(dd, parent, order):
    kids = [c["__id__"] for c in dd[parent]["_children"]]
    for n, pos_after in order:
        node = find_node(dd, parent, n) if isinstance(pos_after, str) else None
        if node is not None and node in kids:
            kids.remove(node)
            anchor = find_node(dd, parent, pos_after)
            idx = kids.index(anchor) + 1 if anchor in kids else len(kids)
            kids.insert(idx, node)
    dd[parent]["_children"] = [{"__id__": k} for k in kids]


reorder(d, root0, [
    ("文字信息条", "信息条"),
    ("关闭上层", "地方"),
    ("地方", "举报"),
    ("回顾列表", "V8空记录"),
    ("文字牌谱", "回顾列表"),
    ("操作", "文字牌谱"),
    ("分页", "操作"),
    ("翻牌提示", "分页"),
    ("翻牌提示装饰", "翻牌提示"),
    ("翻牌", "翻牌提示装饰"),
    ("V10页脚装饰", "V10资源"),
])

# 全部 Widget 统一 ALWAYS（2），防止抽屉首次打开时 root 仍停留在 1334 设计高
def _all_nodes(dd, start):
    vis = []
    stack = [start]
    while stack:
        i = stack.pop()
        if i in vis:
            continue
        vis.append(i)
        for c in dd[i].get("_children", []) or []:
            stack.append(c["__id__"])
    return vis

for ni in _all_nodes(d, root0):
    for c in d[ni].get("_components", []) or []:
        co = d[c["__id__"]]
        if co.get("__type__") == "cc.Widget":
            co["alignMode"] = 2

json.dump(d, open(PANEL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PANEL)

# ============ 2. 回顾对象.prefab ============
rd = json.load(open(ROW, encoding="utf-8"))
set_size(rd, 1, 710, 244)
set_widget(rd, 1, flags=40, left=0, right=0, top=0, bottom=0, ow=710, oh=244)
for bgname, asset in (("底_庄", "review_row_dealer_v10"), ("底_开牌", "review_row_open_v10"), ("底_弃牌", "review_row_discard_v10")):
    bi = find_node(rd, 1, bgname)
    if bi is not None:
        set_size(rd, bi, 742, 276); set_pos(rd, bi, 0, 0)
        set_sprite(rd, bi, sf(asset), 0, 0)
name_i = find_node(rd, 1, "name")
if name_i is not None:
    set_pos(rd, name_i, -273, -78)
# 根节点旧的关闭 Sprite 保持关闭
rs = find_comp(rd, 1, "cc.Sprite")
if rs is not None:
    rd[rs]["_enabled"] = False
json.dump(rd, open(ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", ROW)

# ============ 3. 文字牌谱对象.prefab ============
pd = json.load(open(PAIPU_ROW, encoding="utf-8"))
row_template_sprite = copy.deepcopy(rd[find_comp(rd, 1, "cc.Sprite")])
head_t = find_node(rd, 1, "head")
mask_t = copy.deepcopy(rd[find_comp(rd, head_t, "cc.Mask")])
root_p = 1
set_size(pd, root_p, 694, 58)
set_pos(pd, root_p, 0, 0)
pd[root_p]["_anchorPoint"] = vec2(0.5, 0.5)
if find_comp(pd, root_p, "cc.Sprite") is None:
    si = add_comp_obj(pd, root_p, row_template_sprite)
    pd[si]["_enabled"] = True
    pd[si]["_spriteFrame"] = sf("review_paipu_row_v10")
    pd[si]["_type"] = 0; pd[si]["_sizeMode"] = 0; pd[si]["_isTrimmedMode"] = True; pd[si]["_atlas"] = None

# label/模板
lbl_tmpl_p = copy.deepcopy(pd[find_comp(pd, find_node(pd, root_p, "name"), "cc.Label")])
lbl_tmpl_p.pop("node", None)
sh_tmpl_p = copy.deepcopy(pd[find_comp(pd, find_node(pd, root_p, "name"), "cc.LabelShadow")])
sh_tmpl_p.pop("node", None)
spr_tmpl_p = copy.deepcopy(pd[find_comp(pd, find_node(pd, root_p, "决策"), "cc.Sprite")])
spr_tmpl_p.pop("node", None)


def p_ensure(name, x, y, w, h):
    n = find_node(pd, root_p, name)
    if n is None:
        n = new_node(pd, name, root_p, x, y, w, h, True)
    else:
        set_pos(pd, n, x, y); set_size(pd, n, w, h); pd[n]["_active"] = True
    return n


def p_add_sprite(n, frame, size_mode=0, typ=0):
    si = find_comp(pd, n, "cc.Sprite")
    if si is None:
        si = add_comp_obj(pd, n, spr_tmpl_p)
    c = pd[si]
    c["node"] = {"__id__": n}
    c["_enabled"] = True
    c["_spriteFrame"] = frame
    c["_type"] = typ; c["_sizeMode"] = size_mode
    c["_isTrimmedMode"] = True; c["_atlas"] = None
    c["_srcBlendFactor"] = 770; c["_dstBlendFactor"] = 771
    return si


def p_add_label(n, text, fs, color, halign, overflow=2, shadow=True):
    li = find_comp(pd, n, "cc.Label")
    if li is None:
        li = add_comp_obj(pd, n, lbl_tmpl_p)
    c = pd[li]
    c["node"] = {"__id__": n}
    c["_enabled"] = True
    c["string"] = text; c["_N$string"] = text
    c["_fontSize"] = fs; c["_lineHeight"] = int(round(fs * 1.17))
    c["_N$horizontalAlign"] = halign; c["_N$verticalAlign"] = 1
    c["_N$overflow"] = overflow; c["_enableWrapText"] = False
    pd[n]["_color"] = col(*color)
    if shadow:
        si = find_comp(pd, n, "cc.LabelShadow")
        if si is None:
            si = add_comp_obj(pd, n, sh_tmpl_p)
        pd[si]["_enabled"] = True
        pd[si]["_color"] = col(18, 6, 10, 190)
        pd[si]["_offset"] = vec2(0, 1.2)
        pd[si]["_blur"] = 1.2


def p_add_mask(n):
    mi = find_comp(pd, n, "cc.Mask")
    if mi is None:
        mi = add_comp_obj(pd, n, mask_t)
    c = pd[mi]
    c["node"] = {"__id__": n}
    c["_enabled"] = True
    c["_type"] = 1
    c["_segments"] = 48
    return mi


# 色条
bar = p_ensure("V8色条", -340, 0, 4, 32)
p_add_sprite(bar, sf("review_paipu_bar_v10"), 0, 0)
pd[bar]["_color"] = col(255, 255, 255)

# 头像
head_p = p_ensure("head", -309, 0, 37, 37)
p_add_mask(head_p)
img_p = find_node(pd, head_p, "img")
if img_p is None:
    img_p = new_node(pd, "img", head_p, 0, 0, 37, 37, True)
else:
    set_pos(pd, img_p, 0, 0); set_size(pd, img_p, 37, 37)
p_add_sprite(img_p, {"__uuid__": AVATAR_SF}, 0, 0)

ring_p = p_ensure("ring", -309, 0, 46, 46)
p_add_sprite(ring_p, sf("review_paipu_ring_v10"), 0, 0)

# 文字字段
name_p = p_ensure("name", -169, 9, 220, 28)
p_add_label(name_p, "玩家", 24, (255, 246, 240), 0)

id_p = p_ensure("V8玩家ID", -179, -13, 200, 20)
p_add_label(id_p, "ID —", 16, (198, 164, 156), 0)

dec_p = p_ensure("决策", -9, 0, 54, 36)
p_add_sprite(dec_p, {"__uuid__": "91a8a316-b937-42b1-9cfb-adf6707f2a68"}, 0, 0)

act_p = p_ensure("操作", 97, 0, 150, 30)
p_add_label(act_p, "—", 24, (250, 238, 230), 1)

rem_p = p_ensure("剩余", 259, 0, 140, 32)
p_add_label(rem_p, "—", 26, (255, 232, 188), 2)

sep_p = find_node(pd, root_p, "V8分隔")
if sep_p is not None:
    pd[sep_p]["_active"] = False

# 重排子节点
ordered = [bar, head_p, ring_p, name_p, id_p, dec_p, act_p, rem_p]
if sep_p is not None:
    ordered.append(sep_p)
for c in pd[root_p]["_children"]:
    if c["__id__"] not in ordered:
        ordered.append(c["__id__"])
pd[root_p]["_children"] = [{"__id__": k} for k in ordered]

json.dump(pd, open(PAIPU_ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PAIPU_ROW)