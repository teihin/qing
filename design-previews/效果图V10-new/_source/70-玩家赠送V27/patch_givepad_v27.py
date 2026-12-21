# -*- coding: utf-8 -*-
"""把 panelGivePad.prefab 按 V17「赠送金币」视觉 1:1 重建为 V27（保留脚本依赖的节点路径与交互）。
可重跑：始终从 panelGivePad.v10base.prefab 恢复后重建。
"""
import json, os, re
ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/70-玩家赠送V27")
BASE = os.path.join(SRC, "panelGivePad.v10base.prefab")
PREF = os.path.join(ROOT, "assets/resources/UI/panelGivePad.prefab")
GIVE_IDS = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/57-赠送金币-V17/give_ids_v17.json"), encoding="utf-8"))["ids"]
INNER_META = json.load(open(os.path.join(ROOT, "assets/V10/70-玩家赠送V27/ud_avatar_inner_v27.png.meta"), encoding="utf-8"))
INNER_SF = INNER_META["subMetas"]["ud_avatar_inner_v27"]["uuid"]
PREFAB_UUID = "5f6968c5-a5f0-464c-8a0b-15d3b8f94258"
BASE_MAT = [{"__uuid__": "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}]
FONT = {"__uuid__": "fd7307b2-666e-4c26-963d-59f787cad6fb"}
BAR_SF = "75f48176-9390-5ed0-a8b8-214c8e611b0e"
EYE_SF = "3bb752bf-13dd-5b77-b438-2876f6381cc7"

d = json.load(open(BASE, encoding="utf-8"))

def SF(name):
    return GIVE_IDS[name]["sf"]

def node_by_path(path):
    cur = 1
    assert d[cur].get("_name") == "panelGivePad"
    if path == "panelGivePad":
        return cur
    if path.startswith("panelGivePad/"):
        path = path[len("panelGivePad/"):]
    for part in path.split("/"):
        nxt = None
        for ch in d[cur].get("_children", []):
            if d[ch["__id__"]].get("_name") == part:
                nxt = ch["__id__"]
                break
        assert nxt is not None, "missing path: " + path + " / " + part
        cur = nxt
    return cur

def comp_of(ni, typ):
    for c in d[ni].get("_components", []):
        if d[c["__id__"]].get("__type__") == typ:
            return d[c["__id__"]]
    return None

def set_pos(ni, pos):
    d[ni]["_trs"]["array"][0] = pos[0]
    d[ni]["_trs"]["array"][1] = pos[1]

def set_size(ni, w, h):
    d[ni]["_contentSize"]["width"] = w
    d[ni]["_contentSize"]["height"] = h

def set_anchor(ni, ax, ay):
    d[ni]["_anchorPoint"]["x"] = ax
    d[ni]["_anchorPoint"]["y"] = ay

def set_color(ni, rgb):
    d[ni]["_color"] = {"__type__": "cc.Color", "r": rgb[0], "g": rgb[1], "b": rgb[2], "a": 255}

def set_label(ci, text=None, fs=None, lh=None, rgb=None, style=None, overflow=None, custom_font=True, h_align=None):
    if isinstance(ci, dict):
        ci = d.index(ci)
    l = d[ci]
    if text is not None:
        l["_string"] = text
        l["_N$string"] = text
    if fs is not None:
        l["_fontSize"] = fs
        l["_N$fontSize"] = fs
    if lh is not None:
        l["_lineHeight"] = lh
        l["_N$lineHeight"] = lh
    if rgb is not None:
        c = {"__type__": "cc.Color", "r": rgb[0], "g": rgb[1], "b": rgb[2], "a": 255}
        l["_color"] = c
        ni = l.get("node", {}).get("__id__")
        if ni is not None:
            set_color(ni, rgb)
    if style is not None:
        l["_styleFlags"] = style
        if "_N$styleFlags" in l:
            l["_N$styleFlags"] = style
    if overflow is not None:
        l["_N$overflow"] = overflow
        if "_overflow" in l:
            l["_overflow"] = overflow
    if h_align is not None:
        l["_N$horizontalAlign"] = h_align
        if "_horizontalAlign" in l:
            l["_horizontalAlign"] = h_align
    l["_N$verticalAlign"] = 1
    if "_verticalAlign" in l:
        l["_verticalAlign"] = 1
    if custom_font:
        l["_N$file"] = {"__uuid__": FONT["__uuid__"]}
        l["_isSystemFontUsed"] = False
        l["_materials"] = BASE_MAT
    return l

def set_sprite(ci, sf_uuid, stype=0):
    if isinstance(ci, dict):
        ci = d.index(ci)
    s = d[ci]
    s["spriteFrame" if False else "_spriteFrame"] = {"__uuid__": sf_uuid, "__expectedType__": "cc.SpriteFrame"}
    s["_type"] = stype
    s["_sizeMode"] = 0
    s["_isTrimmedMode"] = False
    s["_enabled"] = True

def add_prefab_info(name):
    idx = len(d)
    d.append({"__type__": "cc.PrefabInfo", "root": {"__id__": 1}, "asset": {"__uuid__": PREFAB_UUID},
              "fileId": "v27_%04d_%s" % (idx, name), "sync": False})
    return idx

def add_node(parent, name, pos, size, anchor=(0.5, 0.5), color=(255, 255, 255), active=True):
    pi = add_prefab_info(name)
    idx = len(d)
    d.append({
        "__type__": "cc.Node", "_name": name, "_objFlags": 0, "_parent": {"__id__": parent},
        "_children": [], "_active": active, "_components": [], "_prefab": {"__id__": pi}, "_opacity": 255,
        "_color": {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255},
        "_contentSize": {"__type__": "cc.Size", "width": size[0], "height": size[1]},
        "_anchorPoint": {"__type__": "cc.Vec2", "x": anchor[0], "y": anchor[1]},
        "_trs": {"__type__": "TypedArray", "ctor": "Float64Array", "array": [pos[0], pos[1], 0, 0, 0, 0, 1, 1, 1, 1]},
        "_eulerAngles": {"__type__": "cc.Vec3", "x": 0, "y": 0, "z": 0},
        "_skewX": 0, "_skewY": 0, "_is3DNode": False, "_groupIndex": 0, "groupIndex": 0, "_id": ""
    })
    d[parent]["_children"].append({"__id__": idx})
    return idx

def add_sprite_comp(ni, sf_uuid, stype=0):
    ci = len(d)
    d.append({"__type__": "cc.Sprite", "_name": "", "_objFlags": 0, "node": {"__id__": ni}, "_enabled": True,
              "_materials": BASE_MAT, "_srcBlendFactor": 770, "_dstBlendFactor": 771,
              "_spriteFrame": {"__uuid__": sf_uuid, "__expectedType__": "cc.SpriteFrame"},
              "_type": stype, "_sizeMode": 0, "_fillType": 0,
              "_fillCenter": {"__type__": "cc.Vec2", "x": 0, "y": 0},
              "_fillStart": 0, "_fillRange": 0, "_isTrimmedMode": False, "_atlas": None, "_id__": ""})
    d[ni]["_components"].append({"__id__": ci})
    return ci

def add_label_comp(ni, text, fs, lh, rgb, style=0):
    ci = len(d)
    d.append({"__type__": "cc.Label", "_name": "", "_objFlags": 0, "node": {"__id__": ni}, "_enabled": True,
              "_materials": BASE_MAT, "_srcBlendFactor": 770, "_dstBlendFactor": 771,
              "_useOriginalSize": False, "_string": text, "_N$string": text,
              "_fontSize": fs, "_lineHeight": lh, "_enableWrapText": False,
              "_N$file": {"__uuid__": FONT["__uuid__"]}, "_isSystemFontUsed": False,
              "_spacingX": 0, "_batchAsBitmap": False,
              "_N$horizontalAlign": 0, "_N$verticalAlign": 1, "_N$fontFamily": "Arial",
              "_N$overflow": 0, "_N$cacheMode": 0, "_id": "",
              "_overflow": 0, "_horizontalAlign": 0, "_styleFlags": style,
              "_color": {"__type__": "cc.Color", "r": rgb[0], "g": rgb[1], "b": rgb[2], "a": 255}})
    d[ni]["_components"].append({"__id__": ci})
    return ci

def add_outline_comp(ni, rgb, width=1):
    ci = len(d)
    d.append({"__type__": "cc.LabelOutline", "_name": "", "_objFlags": 0, "node": {"__id__": ni},
              "_enabled": True, "_color": {"__type__": "cc.Color", "r": rgb[0], "g": rgb[1], "b": rgb[2], "a": 255},
              "_width": width, "_id": ""})
    d[ni]["_components"].append({"__id__": ci})
    return ci

# ---------- 根遮罩与底板 ----------
root = node_by_path("panelGivePad")
msk = node_by_path("panelGivePad/msk")
d[msk]["_opacity"] = 150
bk = node_by_path("panelGivePad/bk")
set_pos(bk, (0, 0)); set_size(bk, 750, 866)
bkw = comp_of(bk, "cc.Widget")
if bkw:
    bkw["_originalWidth"] = 750; bkw["_originalHeight"] = 866
set_sprite(comp_of(bk, "cc.Sprite"), SF("ud_panel_give_v17"), 0)

# ---------- 标题（原 Label 停用，改为 V17 烘字图） ----------
title = node_by_path("panelGivePad/bk/赠送金币")
set_pos(title, (4, 328)); set_size(title, 198, 64); set_color(title, (255, 255, 255))
tl = comp_of(title, "cc.Label")
if tl:
    tl["_enabled"] = False
title_art = add_node(title, "标题图", (0, 0), (198, 64))
add_sprite_comp(title_art, SF("ud_title_give_v17"), 0)

# ---------- 赠送对象标题 / 昵称 / ID ----------
sub_title = node_by_path("panelGivePad/bk/名字垫底")
set_pos(sub_title, (-285, 228.5)); set_size(sub_title, 240, 34); set_anchor(sub_title, 0, 0.5)
set_color(sub_title, (250, 247, 242))
set_label(comp_of(sub_title, "cc.Label"), "赠送对象", 28, 34, (250, 247, 242), style=1, overflow=0)

name_node = node_by_path("panelGivePad/bk/name")
set_pos(name_node, (-85, 139.5)); set_size(name_node, 300, 44); set_anchor(name_node, 0, 0.5)
set_color(name_node, (250, 247, 242))
set_label(comp_of(name_node, "cc.Label"), None, 36, 44, (250, 247, 242), style=1, overflow=2)
add_outline_comp(name_node, (250, 247, 242), 1)

txt_old = node_by_path("panelGivePad/bk/txt")
d[txt_old]["_active"] = False
id_node = node_by_path("panelGivePad/bk/id")
set_pos(id_node, (-19, 90)); set_size(id_node, 260, 31); set_anchor(id_node, 0, 0.5)
set_color(id_node, (176, 168, 160))
set_label(comp_of(id_node, "cc.Label"), None, 27, 31, (176, 168, 160), style=0, overflow=0)
id_title = add_node(bk, "ID标题", (-84, 90), (90, 31), anchor=(0, 0.5), color=(252, 208, 112))
add_label_comp(id_title, "ID：", 27, 31, (252, 208, 112), style=1)
# ID 标题节点色与文字色保持一致（252,208,112）

# ---------- 头像：V17 剪影+光环底图 + 动态头像圆窗默认同款剪影 ----------
avatar = node_by_path("panelGivePad/bk/头像")
set_pos(avatar, (-210, 104.5)); set_size(avatar, 180, 180)
set_sprite(comp_of(avatar, "cc.Sprite"), SF("ud_avatar_give_v17"), 0)
mask = node_by_path("panelGivePad/bk/头像/mask")
set_pos(mask, (0, 0)); set_size(mask, 144, 144)
mw = comp_of(mask, "cc.Widget")
if mw:
    mw["_enabled"] = False
img = node_by_path("panelGivePad/bk/头像/mask/img")
set_pos(img, (0, 0)); set_size(img, 144, 144)
iw = comp_of(img, "cc.Widget")
if iw:
    iw["_enabled"] = False
img_sprite = comp_of(img, "cc.Sprite")
set_sprite(img_sprite, INNER_SF, 0)
# 旧 V8 头像框停用
frame = node_by_path("panelGivePad/bk/头像/V8头像框")
d[frame]["_active"] = False

# ---------- 横向饰线：停用顶部，旧中部饰线换成 V17 分隔线 ----------
topline = node_by_path("panelGivePad/bk/V8顶部饰线")
d[topline]["_active"] = False
divider = node_by_path("panelGivePad/bk/V8中部饰线")
set_pos(divider, (1, 35)); set_size(divider, 632, 3)
set_sprite(comp_of(divider, "cc.Sprite"), SF("ud_divider_give_v17"), 0)

# ---------- 金额标题行（复用旧 img 节点） ----------
amt_title = node_by_path("panelGivePad/bk/img")
set_pos(amt_title, (-308, -49.5)); set_size(amt_title, 120, 40)
comp_of(amt_title, "cc.Sprite")["_enabled"] = False
amt_text = node_by_path("panelGivePad/bk/img/金额")
set_pos(amt_text, (23, -2.5)); set_size(amt_text, 180, 36); set_anchor(amt_text, 0, 0.5)
set_color(amt_text, (244, 238, 230))
set_label(comp_of(amt_text, "cc.Label"), "赠送金额", 29, 35, (244, 238, 230), style=1, overflow=0)
add_outline_comp(amt_text, (244, 238, 230), 0.8)
amt_bar = add_node(amt_title, "竖条", (0, 0), (7, 34))
add_sprite_comp(amt_bar, BAR_SF, 0)

# ---------- 密码标题行（复用旧 img copy 节点） ----------
pwd_title = node_by_path("panelGivePad/bk/img copy")
set_pos(pwd_title, (-308, -145.5)); set_size(pwd_title, 120, 40)
comp_of(pwd_title, "cc.Sprite")["_enabled"] = False
pwd_text = node_by_path("panelGivePad/bk/img copy/img")
set_pos(pwd_text, (23, -2)); set_size(pwd_text, 180, 36); set_anchor(pwd_text, 0, 0.5)
set_color(pwd_text, (244, 238, 230))
set_label(comp_of(pwd_text, "cc.Label"), "交易密码", 29, 35, (244, 238, 230), style=1, overflow=0)
add_outline_comp(pwd_text, (244, 238, 230), 0.8)
pwd_bar = add_node(pwd_title, "竖条", (0, 0), (7, 34))
add_sprite_comp(pwd_bar, BAR_SF, 0)

# ---------- 输入框（金额 / 密码） ----------
def style_input(node_path, pos, placeholder, text_rgb, ph_rgb, eye=False):
    ni = node_by_path(node_path)
    set_pos(ni, pos); set_size(ni, 452, 68)
    bg = node_by_path(node_path + "/BACKGROUND_SPRITE")
    d[bg]["_active"] = True; set_pos(bg, (0, 0)); set_size(bg, 452, 68)
    bw = comp_of(bg, "cc.Widget")
    if bw:
        bw["_enabled"] = False
    set_sprite(comp_of(bg, "cc.Sprite"), SF("ud_input_give_v17"), 1)

    for child_name, is_ph in (("TEXT_LABEL", False), ("PLACEHOLDER_LABEL", True)):
        cn = node_by_path(node_path + "/" + child_name)
        d[cn]["_active"] = True
        set_anchor(cn, 0, 0.5); set_pos(cn, (-197, 0))
        rgb = ph_rgb if is_ph else text_rgb
        set_color(cn, rgb)
        set_label(comp_of(cn, "cc.Label"), placeholder if is_ph else None, 28, 36, rgb, style=0, overflow=0)
        w = comp_of(cn, "cc.Widget")
        if w:
            w["_enabled"] = True
            w["alignMode"] = 2
            w["_alignFlags"] = 45
            w["_left"] = 29; w["_right"] = 29; w["_top"] = 4; w["_bottom"] = 4
            w["_isAbsLeft"] = True; w["_isAbsRight"] = True
            w["_isAbsTop"] = True; w["_isAbsBottom"] = True
    eb = comp_of(ni, "cc.EditBox")
    if eb:
        c1 = {"__type__": "cc.Color", "r": text_rgb[0], "g": text_rgb[1], "b": text_rgb[2], "a": 255}
        c2 = {"__type__": "cc.Color", "r": ph_rgb[0], "g": ph_rgb[1], "b": ph_rgb[2], "a": 255}
        for k, v in (("_N$fontSize", 28), ("fontSize", 28), ("_N$placeholderFontSize", 28), ("placeholderFontSize", 28)):
            eb[k] = v
        for k in ("_N$fontColor", "fontColor"):
            eb[k] = dict(c1)
        for k in ("_N$placeholderFontColor", "placeholderFontColor"):
            eb[k] = dict(c2)
    if eye:
        en = add_node(ni, "眼睛", (192, 0), (52, 36))
        add_sprite_comp(en, EYE_SF, 0)

style_input("panelGivePad/bk/输入金额", (89, -51.5), "请输入整数", (250, 245, 238), (192, 186, 180), eye=False)
style_input("panelGivePad/bk/密码", (89, -142.5), "请输入交易密码", (250, 245, 238), (192, 186, 180), eye=True)

# 固定金额 Label（有预设金额时显示在输入框文字位置）
fixed_amt = node_by_path("panelGivePad/bk/金额")
set_pos(fixed_amt, (-108, -51.5)); set_size(fixed_amt, 300, 44); set_anchor(fixed_amt, 0, 0.5)
set_color(fixed_amt, (250, 245, 238))
set_label(comp_of(fixed_amt, "cc.Label"), None, 28, 36, (250, 245, 238), style=0, overflow=0)

# ---------- 确定按钮 ----------
confirm = node_by_path("panelGivePad/bk/确定赠送")
set_pos(confirm, (0, -269.5)); set_size(confirm, 630, 89)
set_sprite(comp_of(confirm, "cc.Sprite"), SF("ud_btn_gold_give_v17"), 0)
confirm_txt = node_by_path("panelGivePad/bk/确定赠送/V8确定赠送文字")
d[confirm_txt]["_active"] = True
set_pos(confirm_txt, (0, 0)); set_size(confirm_txt, 260, 54)
set_color(confirm_txt, (36, 18, 6))
set_label(comp_of(confirm_txt, "cc.Label"), "确定赠送", 38, 44, (36, 18, 6), style=1, overflow=0, h_align=1)
add_outline_comp(confirm_txt, (36, 18, 6), 1)

# ---------- 关闭按钮 ----------
close = node_by_path("panelGivePad/bk/关闭")
set_pos(close, (311, 323)); set_size(close, 72, 72)
set_sprite(comp_of(close, "cc.Sprite"), SF("ud_close_give_v17"), 0)

# 旧密码锁保持隐藏
d[node_by_path("panelGivePad/bk/V8交易密码锁")]["_active"] = False

json.dump(d, open(PREF, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("wrote", PREF, "objects", len(d))
