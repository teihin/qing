# -*- coding: utf-8 -*-
"""V18 牌局结算：把结算视图与战绩行模板切到 V18 切图与布局（保留牌局回顾子视图与节点名契约）。"""
import os, json, copy, uuid

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/58-牌局结算-V18")
IDS = json.load(open(os.path.join(SRC, "settle_ids_v18.json"), encoding="utf-8"))["ids"]
PANEL = os.path.join(ROOT, "assets/resources/UI/panelRecordInfo.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/战绩玩家对象.prefab")


def sf(name):
    return {"__uuid__": IDS[name]["sf"]}


def comp(d, node, tname):
    for c in node.get("_components", []):
        cc = d[c["__id__"]]
        if cc.get("__type__") == tname:
            return cc
    return None


def set_size(node, w, h):
    node["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}


def set_pos(node, x, y):
    trs = node["_trs"]["array"]
    trs[0] = x; trs[1] = y


def set_anchor(node, x, y):
    node["_anchorPoint"] = {"__type__": "cc.Vec2", "x": x, "y": y}


def set_color(node, r, g, b, a=255):
    node["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}


def set_sprite(d, node, name):
    sp = comp(d, node, "cc.Sprite")
    assert sp is not None, node["_name"]
    sp["_enabled"] = True
    sp["_spriteFrame"] = sf(name)


def disable_sprite(d, node):
    sp = comp(d, node, "cc.Sprite")
    if sp is not None:
        sp["_enabled"] = False


def set_label(d, node, fs=None, color=None, lh=None, style=None, ha=None, outline=None):
    lb = comp(d, node, "cc.Label")
    assert lb is not None, node["_name"]
    if fs is not None:
        lb["_fontSize"] = fs
    if lh is not None:
        lb["_lineHeight"] = lh
    if style is not None:
        lb["_styleFlags"] = style
    if ha is not None:
        lb["_N$horizontalAlign"] = ha
    if color is not None:
        set_color(node, color[0], color[1], color[2], color[3] if len(color) > 3 else 255)
    if outline is not None:
        ol = comp(d, node, "cc.LabelOutline")
        if ol is not None:
            ol["_color"] = {"__type__": "cc.Color", "r": outline[0], "g": outline[1], "b": outline[2], "a": outline[3]}
            ol["_width"] = outline[4]
            ol["_enabled"] = True


def set_widget(d, node, flags=None, top=None, bottom=None, left=None, right=None,
               hcenter=None, vcenter=None, ow=None, oh=None):
    w = comp(d, node, "cc.Widget")
    assert w is not None, node["_name"]
    if flags is not None:
        w["_alignFlags"] = flags
    for k, v in [("_top", top), ("_bottom", bottom), ("_left", left), ("_right", right),
                 ("_horizontalCenter", hcenter), ("_verticalCenter", vcenter),
                 ("_originalWidth", ow), ("_originalHeight", oh)]:
        if v is not None:
            w[k] = v


# =========================================================
# 1) panelRecordInfo.prefab 结算视图
# =========================================================
d = json.load(open(os.path.join(SRC, "panelRecordInfo.v18base.prefab"), encoding="utf-8"))

# 根节点 / 背景
bg = d[9]
set_sprite(d, bg, "settle_v18_bg")

# 排行
rank = d[13]
set_size(rank, 750, 330)
set_pos(rank, 0, 552)  # 812 - (95 + 165)
set_widget(d, rank, flags=17, top=95, ow=750, oh=330)

# 左：土豪（头像中心屏幕 (136,238) → 相对排行中心(260): (-239, +22)）
n = d[14]; set_size(n, 224, 224); set_pos(n, -239, 22)
m = d[15]; set_size(m, 152, 152); set_pos(m, 0, 0)
im = d[16]; set_size(im, 152, 152); set_widget(d, im, ow=152, oh=152)
set_size(d[22], 120, 59)  # th 旧贴图隐藏
set_pos(d[22], 0, -98); d[22]["_active"] = False
nm = d[25]; set_pos(nm, 0, 238 - 343); set_size(nm, 230, 28)
set_label(d, nm, fs=22, lh=26, color=(245, 245, 245), outline=(0, 0, 0, 180, 1))
rg = d[29]; set_size(rg, 224, 224); set_pos(rg, 0, 0); set_sprite(d, rg, "settle_v18_ring_th")

# 中：MVP（头像中心屏幕 (375,237) → 相对排行中心(260): (0, +23)）
n = d[34]; set_size(n, 300, 300); set_pos(n, 0, 23)
m = d[35]; set_size(m, 220, 220); set_pos(m, 0, 0)
im = d[42 - 7] if False else None
img_mvp = d[36] if d[36].get("_name") == "img" else None
# 通过 mask 子节点查找 img 更稳妥
img_mvp = next(d[ch["__id__"]] for ch in m["_children"] if d[ch["__id__"]]["_name"] == "img")
set_size(img_mvp, 220, 220); set_widget(d, img_mvp, ow=220, oh=220)
set_pos(d[42], 0, -98); d[42]["_active"] = False
nm = d[45]; set_pos(nm, 0, 237 - 351); set_size(nm, 260, 30)
set_label(d, nm, fs=22, lh=26, color=(245, 245, 245), outline=(0, 0, 0, 180, 1))
rg = d[49]; set_size(rg, 300, 300); set_pos(rg, 0, 0); set_sprite(d, rg, "settle_v18_ring_mvp")

# 右：大鱼（头像中心屏幕 (617,238) → 相对排行中心(260): (242, +22)）
n = d[54]; set_size(n, 224, 224); set_pos(n, 242, 22)
m = d[55]; set_size(m, 152, 152); set_pos(m, 0, 0)
img_dy = next(d[ch["__id__"]] for ch in m["_children"] if d[ch["__id__"]]["_name"] == "img")
set_size(img_dy, 152, 152); set_widget(d, img_dy, ow=152, oh=152)
set_pos(d[62], 0, -98); d[62]["_active"] = False
nm = d[65]; set_pos(nm, 0, 238 - 343); set_size(nm, 230, 28)
set_label(d, nm, fs=22, lh=26, color=(245, 245, 245), outline=(0, 0, 0, 180, 1))
rg = d[69]; set_size(rg, 224, 224); set_pos(rg, 0, 0); set_sprite(d, rg, "settle_v18_ring_dy")

# 三枚称号胶囊（独立节点，叠在环下方）
p = d[99]; set_size(p, 115, 43); set_pos(p, 138.5 - 375, 260 - 309.5); set_sprite(d, p, "settle_v18_plate_th")
p = d[107]; set_size(p, 141, 51); set_pos(p, 0.5, 260 - 318.5); set_sprite(d, p, "settle_v18_plate_mvp")
p = d[118]; set_size(p, 116, 44); set_pos(p, 243, 260 - 309); set_sprite(d, p, "settle_v18_plate_dy")

# 信息条：基本（带底图）+ 扩展（透明，仅保留文字节点）
base = d[130]
set_size(base, 706, 58); set_pos(base, 0, 402)  # 812 - (381 + 29)
set_widget(d, base, flags=17, top=381, ow=706, oh=58)
set_sprite(d, base, "settle_v18_infobar")
# 表头：金色选中胶囊与四个静态列标题已烘焙进 settle_v18_header，隐藏原 Label 节点避免重影
for _hidx in (202, 206, 210, 214):
    d[_hidx]["_active"] = False
lab = d[131]; set_anchor(lab, 0, 0.5); set_pos(lab, -293, 0); set_size(lab, 280, 32)
set_label(d, lab, fs=22, lh=26, color=(240, 238, 232), ha=0)

ext = d[154]
set_size(ext, 706, 58); set_pos(ext, 0, 402)
set_widget(d, ext, flags=17, top=381, ow=706, oh=58)
disable_sprite(d, ext)
lab = d[155]; set_anchor(lab, 0, 0.5); set_pos(lab, -46, 0); set_size(lab, 220, 32)
set_label(d, lab, fs=22, lh=26, color=(240, 238, 232), ha=0)
lab = d[165]; set_anchor(lab, 0, 0.5); set_pos(lab, 178, 0); set_size(lab, 220, 32)
set_label(d, lab, fs=22, lh=26, color=(240, 238, 232), ha=0)

# 表头
hdr = d[190]
set_size(hdr, 706, 70); set_pos(hdr, 0, 327)  # 812 - (450 + 35)
set_widget(d, hdr, flags=17, top=450, ow=706, oh=70)
set_sprite(d, hdr, "settle_v18_header")
lab = d[202]; set_pos(lab, 138.5 - 375, 0); set_size(lab, 190, 42)
set_label(d, lab, fs=30, lh=34, style=1, color=(26, 18, 10), ha=1)
lab = d[206]; set_pos(lab, 334 - 375, 0); set_size(lab, 150, 38)
set_label(d, lab, fs=28, lh=32, style=0, color=(244, 232, 202), ha=1)
lab = d[210]; set_pos(lab, 497 - 375, 0); set_size(lab, 150, 38)
set_label(d, lab, fs=28, lh=32, style=0, color=(244, 232, 202), ha=1)
lab = d[214]; set_pos(lab, 650.5 - 375, 0); set_size(lab, 150, 38)
set_label(d, lab, fs=28, lh=32, style=0, color=(244, 232, 202), ha=1)

# 战绩列表（顶 530 / 底 330 → 1624 高时 764；1334 时 474，滚动）
lst = d[242]
set_size(lst, 750, 764); set_pos(lst, 0, -100)  # 812 - (530 + 382)
set_widget(d, lst, flags=45, top=530, bottom=330, left=0, right=0, ow=750, oh=764)
view = d[243]; set_size(view, 750, 764); set_pos(view, 0, 0)
set_widget(d, view, flags=45, top=0, bottom=0, left=0, right=0, ow=750, oh=764)
content = d[244]; set_size(content, 750, 766); set_pos(content, 0, 382); set_anchor(content, 0.5, 1)
set_widget(d, content, flags=41, top=0, left=0, right=0, ow=750, oh=0)
lay = comp(d, content, "cc.Layout")
lay["_layoutSize"] = {"__type__": "cc.Size", "width": 750, "height": 766}
lay["_resize"] = 1
lay["_N$paddingLeft"] = 0; lay["_N$paddingRight"] = 0
lay["_N$paddingTop"] = 8; lay["_N$paddingBottom"] = 14
lay["_N$spacingX"] = 0; lay["_N$spacingY"] = 8
lay["_N$layoutType"] = 2

# 返回大厅按钮（含光晕的原位切图，540x150 居中；底边距 154）
btn = d[255]
set_size(btn, 540, 150); set_pos(btn, 0, -588)
set_widget(d, btn, flags=20, bottom=149, hcenter=0, ow=540, oh=150)
set_sprite(d, btn, "settle_v18_return")

# 顶部标题（750x100，内含金字标题+红线；左上返回钮 + 右上牌局回顾钮）
title = d[266]
set_size(title, 750, 100); set_pos(title, 0, 755)  # 812 - (7 + 50)
set_widget(d, title, flags=17, top=7, ow=750, oh=100)
set_sprite(d, title, "settle_v18_title")
b = d[274]; set_size(b, 72, 72); set_pos(b, -318.5, 0); set_sprite(d, b, "settle_v18_back")
rv = d[281]; set_size(rv, 204, 74); set_pos(rv, 257, -2); set_sprite(d, rv, "settle_v18_review")

json.dump(d, open(PANEL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("panel patched:", len(d))

# =========================================================
# 2) 战绩玩家对象.prefab 行模板
# =========================================================
d = json.load(open(os.path.join(SRC, "row.v18base.prefab"), encoding="utf-8"))
root = d[1]
set_size(root, 704, 86)
set_pos(root, 0, 0)


def add_sprite_node(src_idx, name, size, pos, sprite_name, active, parent_idx=1):
    """克隆一个简单 Sprite 子节点（含 PrefabInfo），追加到文件并返回新节点索引。"""
    new_node = copy.deepcopy(d[src_idx])
    src_comp = d[new_node["_components"][0]["__id__"]]
    src_pinfo = d[new_node["_prefab"]["__id__"]]
    # 追加节点（占位）
    d.append(new_node); ni = len(d) - 1
    # 追加 Sprite 组件
    new_comp = copy.deepcopy(src_comp)
    new_comp["node"] = {"__id__": ni}
    new_comp["_enabled"] = True
    new_comp["_spriteFrame"] = sf(sprite_name)
    new_comp["_type"] = 0; new_comp["_sizeMode"] = 0
    d.append(new_comp); ci = len(d) - 1
    # 追加 PrefabInfo
    new_pi = copy.deepcopy(src_pinfo)
    new_pi["fileId"] = uuid.uuid4().hex[:22]
    d.append(new_pi); pi = len(d) - 1
    new_node["_name"] = name
    new_node["_parent"] = {"__id__": parent_idx}
    new_node["_children"] = []
    new_node["_components"] = [{"__id__": ci}]
    new_node["_prefab"] = {"__id__": pi}
    new_node["_active"] = active
    new_node["_opacity"] = 255
    set_color(new_node, 255, 255, 255)
    set_size(new_node, size[0], size[1])
    set_pos(new_node, pos[0], pos[1])
    set_anchor(new_node, 0.5, 0.5)
    return ni


# 底卡（四档统一使用同一张黑玻璃行卡底图）
bg_name = {"底_1": 70, "底_2": 73, "底_3": 76, "底_普通": 67}
for nm, idx in bg_name.items():
    nd = d[idx]
    assert nd["_name"] == nm
    set_size(nd, 704, 86); set_pos(nd, 0, 0); set_sprite(d, nd, "settle_v18_row_bg")
    nd["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

# 新增节点：红/绿卡光、分值绿光/红胶囊
gloss = add_sprite_node(67, "光_输", (720, 104), (0, 0), "settle_v18_row_lose", False)
gwinn = add_sprite_node(67, "光_赢", (720, 104), (0, 0), "settle_v18_row_win", False)
sg = add_sprite_node(67, "分值_绿", (190, 84), (264, 0), "settle_v18_score_glow_green", False)
sw = add_sprite_node(67, "分值_红", (190, 84), (264, 0), "settle_v18_score_glow_red", False)

# 行内节点样式
d[2]["_active"] = False  # line
d[6]["_active"] = False  # idx2
d[10]["_active"] = False  # idx

av = d[14]; set_size(av, 78, 78); set_pos(av, -306, 0)
av_sp = comp(d, av, "cc.Sprite")
if av_sp is not None:
    av_sp["_enabled"] = False
mask = d[15]; set_size(mask, 64, 64); set_pos(mask, 0, 0)
img = d[16]; set_size(img, 64, 64); set_widget(d, img, ow=64, oh=64)
for ridx in (79, 82, 85, 88):
    rn = d[ridx]
    set_size(rn, 78, 78); set_pos(rn, 0, 0); set_sprite(d, rn, "settle_v18_row_ring")
    rn["_opacity"] = 255

nm = d[24]; set_pos(nm, -263, 10); set_size(nm, 240, 36)
set_label(d, nm, fs=28, lh=32, style=1, color=(245, 245, 245), outline=(0, 0, 0, 180, 1))
idn = d[28]; set_pos(idn, -263, -22); set_size(idn, 240, 24)
set_label(d, idn, fs=20, lh=24, style=0, color=(150, 146, 145), outline=(0, 0, 0, 120, 1))
br = d[32]; set_pos(br, 8, -4); set_size(br, 120, 34)
set_label(d, br, fs=24, lh=28, style=0, color=(242, 242, 242), outline=(0, 0, 0, 150, 1))
hd = d[36]; set_pos(hd, 128.5, -4); set_size(hd, 120, 34)
set_label(d, hd, fs=24, lh=28, style=0, color=(242, 242, 242), outline=(0, 0, 0, 150, 1))
sc = d[43]; set_anchor(sc, 1, 0.5); set_pos(sc, 330, -3); set_size(sc, 220, 46)
set_label(d, sc, fs=32, lh=38, style=0, ha=2, color=(255, 74, 84), outline=(0, 0, 0, 130, 1))
pn = d[47]; set_pos(pn, 8, -22)
# 行内三条竖分割线
for sx, sidx in zip((-56, 75, 190), (51, 54, 57)):
    sn = d[sidx]
    set_size(sn, 3, 46); set_pos(sn, sx, 0); set_sprite(d, sn, "settle_v18_row_sep")
    sn["_active"] = True
d[60]["_active"] = False  # 皇冠

# 子节点渲染顺序：底卡 → 红/绿卡光 → 分割/占位 → 分值光 → 头像/文本
new_children = [
    {"__id__": 70}, {"__id__": 73}, {"__id__": 76}, {"__id__": 67},
    {"__id__": gloss}, {"__id__": gwinn},
    {"__id__": 2}, {"__id__": 6}, {"__id__": 10},
    {"__id__": sg}, {"__id__": sw},
    {"__id__": 14}, {"__id__": 24}, {"__id__": 28}, {"__id__": 32}, {"__id__": 36},
    {"__id__": 40}, {"__id__": 43}, {"__id__": 47}, {"__id__": 51}, {"__id__": 54},
    {"__id__": 57}, {"__id__": 60},
]
root["_children"] = new_children
json.dump(d, open(ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("row patched:", len(d), "new nodes:", gloss, gwinn, sg, sw)