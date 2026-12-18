# -*- coding: utf-8 -*-
"""将「安全卫士」V10 实施写入 panelGameView.prefab。可重复执行。"""
import os, json, copy, random

ROOT = "/Volumes/SSD/qing"
SRC24 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/24-安全卫士")
IDS = json.load(open(os.path.join(SRC24, "security_ids.json"), encoding="utf-8"))["ids"]
PANEL = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
PINGFF = {"__uuid__": "fd7307b2-666e-4c26-963d-59f787cad6fb"}
MASK_SPRITE_UUID = "d046c66e-3492-5ecc-b5c3-af8798261ffd"

rng = random.Random(241218)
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


def find_node_anywhere(d, name, comp_type=None):
    for i, n in enumerate(d):
        if isinstance(n, dict) and n.get("__type__") == "cc.Node" and n.get("_name") == name:
            if comp_type is None or find_comp(d, i, comp_type) is not None:
                return i
    return None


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


def add_comp(d, node_idx, tmpl):
    obj = copy.deepcopy(tmpl)
    obj["node"] = {"__id__": node_idx}
    obj["_id"] = ""
    ci = add_obj(d, obj)
    d[node_idx]["_components"].append({"__id__": ci})
    return ci


def set_sprite(d, idx, frame, size_mode=0, typ=0):
    ci = find_comp(d, idx, "cc.Sprite")
    assert ci is not None
    c = d[ci]
    c["_enabled"] = True
    c["_spriteFrame"] = frame
    c["_type"] = typ
    c["_sizeMode"] = size_mode
    c["_isTrimmedMode"] = False


def add_sprite(d, idx, frame, spr_tmpl, size_mode=0, typ=0):
    ci = add_comp(d, idx, spr_tmpl)
    c = d[ci]
    c["_enabled"] = True
    c["_spriteFrame"] = frame
    c["_type"] = typ
    c["_sizeMode"] = size_mode
    c["_isTrimmedMode"] = False
    return ci


def set_widget(d, idx, flags, left=0, right=0, top=0, bottom=0, hc=0, vc=0, ox=0, oy=0, wgt_tmpl=None):
    ci = find_comp(d, idx, "cc.Widget")
    if ci is None:
        assert wgt_tmpl is not None
        ci = add_comp(d, idx, wgt_tmpl)
    c = d[ci]
    c["_enabled"] = True
    c["alignMode"] = 2 if flags in (18,) else 1
    c["_alignFlags"] = flags
    c["_target"] = None
    c["_left"] = left
    c["_right"] = right
    c["_top"] = top
    c["_bottom"] = bottom
    c["_horizontalCenter"] = hc
    c["_verticalCenter"] = vc
    c["_isAbsLeft"] = True
    c["_isAbsRight"] = True
    c["_isAbsTop"] = True
    c["_isAbsBottom"] = True
    c["_isAbsHorizontalCenter"] = True
    c["_isAbsVerticalCenter"] = True
    c["_originalWidth"] = ox
    c["_originalHeight"] = oy
    return ci


def set_label(d, idx, text, size, line, color, halign=1, valign=1, overflow=2, wrap=False, lbl_tmpl=None):
    ci = find_comp(d, idx, "cc.Label")
    if ci is None:
        assert lbl_tmpl is not None
        ci = add_comp(d, idx, lbl_tmpl)
    c = d[ci]
    c["_enabled"] = True
    c["_string"] = text
    c["_N$string"] = text
    c["_fontSize"] = size
    c["_lineHeight"] = line
    c["_enableWrapText"] = wrap
    c["_N$file"] = PINGFF
    c["_isSystemFontUsed"] = False
    c["_N$fontFamily"] = "PingFF"
    c["_N$horizontalAlign"] = halign
    c["_N$verticalAlign"] = valign
    c["_N$overflow"] = overflow
    d[idx]["_color"] = col(*color)
    return ci


def add_label(d, parent, name, x, y, w, h, text, size, line, color, halign=1, valign=1, overflow=2,
              anchor=(0.5, 0.5), lbl_tmpl=None, sh_tmpl=None, sh_color=None, sh_offset=(0, 1.5), sh_blur=1.5):
    node = new_node(d, name, parent, x, y, w, h)
    d[node]["_anchorPoint"] = vec2(*anchor)
    set_label(d, node, text, size, line, color, halign=halign, valign=valign, overflow=overflow, wrap=False, lbl_tmpl=lbl_tmpl)
    if sh_tmpl is not None:
        ci = add_comp(d, node, sh_tmpl)
        c = d[ci]
        c["_enabled"] = True
        c["_color"] = col(*(sh_color or (20, 4, 8, 190)))
        c["_offset"] = vec2(*sh_offset)
        c["_blur"] = sh_blur
    return node


def insert_after(d, parent, child, after_name):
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
        if d[c["__id__"]].get("_name") == after_name:
            pos = i + 1
            break
    assert pos is not None, after_name
    kids.insert(pos, ref)


def discard_child(d, parent, name):
    old = find_node(d, parent, name)
    if old is None:
        return
    d[parent]["_children"] = [c for c in d[parent]["_children"] if c["__id__"] != old]


def garbage_collect(d):
    """只保留从 Prefab(0) 和根节点(1) 可达的对象，并重映射 __id__。"""
    vis = set()
    stack = [0, 1]
    while stack:
        i = stack.pop()
        if i in vis or i < 0 or i >= len(d):
            continue
        vis.add(i)
        o = d[i]

        def scan(x):
            if isinstance(x, dict):
                if "__id__" in x and len(x) == 1:
                    t = x["__id__"]
                    if t not in vis:
                        stack.append(t)
                    return
                for v in x.values():
                    scan(v)
            elif isinstance(x, list):
                for v in x:
                    scan(v)
        scan(o)
    keep = sorted(vis)
    remap = {old: new for new, old in enumerate(keep)}
    out = []
    for old in keep:
        o = d[old]

        def fix(x):
            if isinstance(x, dict):
                if "__id__" in x and len(x) == 1:
                    x["__id__"] = remap[x["__id__"]]
                    return
                for v in x.values():
                    fix(v)
            elif isinstance(x, list):
                for v in x:
                    fix(v)
        fix(o)
        out.append(o)
    return out


d = json.load(open(PANEL, encoding="utf-8"))

# ---- 模板组件 ----
spr_src = find_node_anywhere(d, "V8底板")
spr_tmpl = copy.deepcopy(d[find_comp(d, spr_src, "cc.Sprite")])
wgt_src = find_node(d, 1, "带入窗口")
wgt_tmpl = copy.deepcopy(d[find_comp(d, wgt_src, "cc.Widget")])
lbl_src = find_node_anywhere(d, "已带入", "cc.Label")
lbl_tmpl = copy.deepcopy(d[find_comp(d, lbl_src, "cc.Label")])
sh_tmpl = copy.deepcopy(d[find_comp(d, lbl_src, "cc.LabelShadow")])
btn_src = find_node(d, find_node(d, 1, "RoomFrame"), "ConfigBT")
btn_tmpl = copy.deepcopy(d[find_comp(d, btn_src, "cc.Button")])
block_src = None
for i, n in enumerate(d):
    if isinstance(n, dict) and n.get("__type__") == "cc.BlockInputEvents":
        block_src = i
        break
block_tmpl = copy.deepcopy(d[block_src])
mask_src = None
for i, n in enumerate(d):
    if isinstance(n, dict) and n.get("__type__") == "cc.Mask":
        mask_src = n
        break
mask_tmpl = copy.deepcopy(mask_src)
layout_src = None
for i, n in enumerate(d):
    if isinstance(n, dict) and n.get("__type__") == "cc.Layout" and n.get("_N$layoutType") == 2 and n.get("_resize") == 1:
        layout_src = n
        break
layout_tmpl = copy.deepcopy(layout_src)

# =====================================================================
# 一、牌桌右下角入口：RoomFrame/安全卫士入口（麦克风 SayBT 上方）
# =====================================================================
room = find_node(d, 1, "RoomFrame")
assert room is not None
discard_child(d, room, "安全卫士入口")
entry = new_node(d, "安全卫士入口", room, 323, -469, 104, 104)
set_widget(d, entry, 36, right=0, bottom=146, ox=104, oy=104, wgt_tmpl=wgt_tmpl)
shield_child = new_node(d, "盾牌", entry, 0, 0, 104, 104)
add_sprite(d, shield_child, sf("sg_entry_shield"), spr_tmpl)
bci = add_comp(d, entry, btn_tmpl)
d[bci]["_N$transition"] = 0
d[bci]["transition"] = 0
d[bci]["_N$target"] = {"__id__": entry}
insert_after(d, room, entry, "SayBT")

# =====================================================================
# 二、全屏弹窗：panelGameView/安全卫士
# =====================================================================
discard_child(d, 1, "安全卫士")
root = new_node(d, "安全卫士", 1, 0, 0, 750, 1334, active=False)
set_widget(d, root, 45, left=0, right=0, top=0, bottom=0, ox=750, oy=1334, wgt_tmpl=wgt_tmpl)

# 遮罩（全屏吞触摸）
mask_n = new_node(d, "遮罩", root, 0, 0, 750, 1334)
add_sprite(d, mask_n, {"__uuid__": MASK_SPRITE_UUID}, spr_tmpl)
d[mask_n]["_opacity"] = 150
set_widget(d, mask_n, 45, left=0, right=0, top=0, bottom=0, ox=750, oy=1334, wgt_tmpl=wgt_tmpl)
add_comp(d, mask_n, block_tmpl)

# 面板（624x738 本体 + 四周 24 发光，中心相对画布中心上移 59）
panel = new_node(d, "面板", root, 0, 59, 672, 786)
add_sprite(d, panel, sf("sg_panel_bg"), spr_tmpl)
set_widget(d, panel, 18, hc=0, vc=59, ox=672, oy=786, wgt_tmpl=wgt_tmpl)

# ---- 主 Tab ----
main_tab = new_node(d, "主Tab", panel, 0, 0, 624, 738)
main_img = new_node(d, "主底图", main_tab, 0, 0, 624, 738)
add_sprite(d, main_img, sf("sg_main_static"), spr_tmpl)
add_label(d, main_tab, "近30天数", -143, -272, 220, 76, "0", 52, 64, (255, 222, 160), halign=1, valign=1,
          overflow=2, lbl_tmpl=lbl_tmpl, sh_tmpl=sh_tmpl, sh_color=(74, 16, 14, 210), sh_offset=(0, 2.5), sh_blur=2.0)
add_label(d, main_tab, "近3天数", 143, -272, 220, 76, "0", 52, 64, (255, 222, 160), halign=1, valign=1,
          overflow=2, lbl_tmpl=lbl_tmpl, sh_tmpl=sh_tmpl, sh_color=(74, 16, 14, 210), sh_offset=(0, 2.5), sh_blur=2.0)

# ---- 封禁名单 Tab ----
list_tab = new_node(d, "名单Tab", panel, 0, 0, 624, 738, active=False)
list_img = new_node(d, "名单底图", list_tab, 0, 0, 624, 738)
add_sprite(d, list_img, sf("sg_list_static"), spr_tmpl)

scroll_n = new_node(d, "名单滚动", list_tab, 0, -83, 560, 440)
view_n = new_node(d, "view", scroll_n, 0, 0, 560, 440)
set_widget(d, view_n, 45, left=0, right=0, top=0, bottom=0, ox=0, oy=0, wgt_tmpl=wgt_tmpl)
add_comp(d, view_n, mask_tmpl)

content_n = new_node(d, "content", view_n, 0, 220, 560, 0)
d[content_n]["_anchorPoint"] = vec2(0.5, 1)
set_widget(d, content_n, 41, left=0, right=0, top=0, bottom=0, ox=0, oy=0, wgt_tmpl=wgt_tmpl)
lay_ci = add_comp(d, content_n, layout_tmpl)
lay = d[lay_ci]
lay["_layoutSize"] = sz(560, 0)
lay["_resize"] = 1
lay["_N$layoutType"] = 2
lay["_N$cellSize"] = sz(560, 80)
lay["_N$startAxis"] = 0
lay["_N$paddingLeft"] = 0
lay["_N$paddingRight"] = 0
lay["_N$paddingTop"] = 0
lay["_N$paddingBottom"] = 0
lay["_N$spacingX"] = 0
lay["_N$spacingY"] = 10
lay["_N$verticalDirection"] = 1
lay["_N$horizontalDirection"] = 0
lay["_N$affectedByScale"] = False

# ScrollView 组件
scroll_comp = {
    "__type__": "cc.ScrollView", "_name": "", "_objFlags": 0, "node": {"__id__": scroll_n}, "_enabled": True,
    "horizontal": False, "vertical": True, "inertia": True, "brake": 0.6, "elastic": False,
    "bounceDuration": 0.23, "scrollEvents": [], "cancelInnerEvents": True,
    "_N$content": {"__id__": content_n}, "content": {"__id__": content_n}, "_id": ""
}
add_comp(d, scroll_n, scroll_comp)

# 行模板（隐藏，运行时克隆）
row = new_node(d, "行模板", content_n, 0, 0, 560, 80, active=False)
row_bg = new_node(d, "行底", row, 0, 0, 560, 80)
add_sprite(d, row_bg, sf("sg_row_bg"), spr_tmpl)
avatar = new_node(d, "头像", row, -236, 0, 56, 56)
add_sprite(d, avatar, sf("sg_avatar"), spr_tmpl)
pill = new_node(d, "原因底", row, 24, 0, 148, 34)
add_sprite(d, pill, sf("sg_reason_pill"), spr_tmpl)
add_label(d, row, "昵称", -200, 13, 140, 28, "玩家***01", 22, 26, (255, 242, 226), halign=0, valign=1,
          overflow=2, anchor=(0, 0.5), lbl_tmpl=lbl_tmpl, sh_tmpl=sh_tmpl, sh_color=(20, 4, 8, 170))
add_label(d, row, "ID", -200, -12, 140, 22, "ID: 184***21", 16, 20, (181, 154, 136), halign=0, valign=1,
          overflow=2, anchor=(0, 0.5), lbl_tmpl=lbl_tmpl)
add_label(d, row, "原因", 24, 0, 136, 26, "作弊工具检测", 18, 24, (255, 200, 188), halign=1, valign=1,
          overflow=2, lbl_tmpl=lbl_tmpl)
add_label(d, row, "封禁天数", 258, 0, 110, 30, "封禁 30 天", 21, 26, (255, 218, 160), halign=2, valign=1,
          overflow=2, anchor=(1, 0.5), lbl_tmpl=lbl_tmpl, sh_tmpl=sh_tmpl, sh_color=(40, 8, 10, 160))

empty_lbl = add_label(d, list_tab, "空提示", 0, -83, 480, 36, "暂无封禁记录", 22, 28, (210, 178, 150), halign=1, valign=1,
                      overflow=2, lbl_tmpl=lbl_tmpl, sh_tmpl=sh_tmpl, sh_color=(20, 4, 8, 160))
d[empty_lbl]["_active"] = False

# ---- Tab 底条 / 两个切换按钮 ----
tabs_bg = new_node(d, "Tab底", panel, -4, 300, 568, 82)
add_sprite(d, tabs_bg, sf("sg_tabs_bg"), spr_tmpl)

tab0 = new_node(d, "安全卫士Tab0", panel, -141, 300, 282, 70)
t0_on = new_node(d, "选中图", tab0, 0, 0, 282, 70)
add_sprite(d, t0_on, sf("sg_tab0_on"), spr_tmpl)
t0_off = new_node(d, "未选图", tab0, 0, 0, 282, 70, active=False)
add_sprite(d, t0_off, sf("sg_tab0_off"), spr_tmpl)
b0 = add_comp(d, tab0, btn_tmpl)
d[b0]["_N$transition"] = 0
d[b0]["transition"] = 0
d[b0]["_N$target"] = {"__id__": tab0}

tab1 = new_node(d, "安全卫士Tab1", panel, 139, 300, 270, 70)
t1_on = new_node(d, "选中图", tab1, 0, 0, 270, 70, active=False)
add_sprite(d, t1_on, sf("sg_tab1_on"), spr_tmpl)
t1_off = new_node(d, "未选图", tab1, 0, 0, 270, 70)
add_sprite(d, t1_off, sf("sg_tab1_off"), spr_tmpl)
b1 = add_comp(d, tab1, btn_tmpl)
d[b1]["_N$transition"] = 0
d[b1]["transition"] = 0
d[b1]["_N$target"] = {"__id__": tab1}

# ---- 关闭按钮 ----
close_n = new_node(d, "安全卫士关闭", panel, 282, 353, 72, 72)
add_sprite(d, close_n, sf("sg_close"), spr_tmpl)
bc = add_comp(d, close_n, btn_tmpl)
d[bc]["_N$transition"] = 0
d[bc]["transition"] = 0
d[bc]["_N$target"] = {"__id__": close_n}

d = garbage_collect(d)
json.dump(d, open(PANEL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched security guard; prefab objects:", len(d), "root:", 1)