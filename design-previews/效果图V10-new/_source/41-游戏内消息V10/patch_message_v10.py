# -*- coding: utf-8 -*-
"""把游戏内消息 V10 新图布局写入 panelMessage.prefab。"""
import json, os, copy, glob
ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelMessage.prefab")
p = json.load(open(PREFAB, encoding="utf-8"))


def sf_uuid(png):
    meta = os.path.join(ROOT, "assets/V10/06-消息", png + ".png.meta")
    d = json.load(open(meta, encoding="utf-8"))
    for sm in d.get("subMetas", {}).values():
        if sm.get("importer") == "sprite-frame": return sm["uuid"]
    raise KeyError(png)

def name(i): return p[i].get("_name", "")
def kids(i): return [c["__id__"] for c in p[i].get("_children", [])]
def child(i, nm, required=True):
    for c in kids(i):
        if name(c) == nm: return c
    if required: raise KeyError(nm + " under " + name(i))
    return None
def size(i, w, h):
    n = p[i]; n["_contentSize"]["width"] = w; n["_contentSize"]["height"] = h
    n["_trs"]["array"][2] = 1.0; n["_trs"]["array"][3] = 1.0
def pos(i, x, y):
    a = p[i]["_trs"]["array"]; a[0] = x; a[1] = y
def anchor(i, x, y):
    p[i]["_anchorPoint"]["x"] = x; p[i]["_anchorPoint"]["y"] = y
def comp(i, t):
    for c in p[i].get("_components", []):
        co = p[c["__id__"]]
        if co["__type__"] == t: return co
    return None
def label(i, fs=None, lh=None, color=None, align=None, w=None, h=None, overflow=None):
    co = comp(i, "cc.Label")
    if fs is not None: co["_fontSize"] = fs
    if lh is not None: co["_lineHeight"] = lh
    if align is not None: co["_N$horizontalAlign"] = align
    if overflow is not None: co["_N$overflow"] = overflow
    if color is not None:
        p[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}
    if w is not None: size(i, w, h)
def widget(i, **kw):
    co = comp(i, "cc.Widget")
    for k, v in kw.items(): co["_" + k] = v
def set_sf(i, png):
    co = comp(i, "cc.Sprite")
    co["_spriteFrame"] = {"__uuid__": sf_uuid(png)}
    co["_enabled"] = True

r = 1
mask = child(r, "游戏内遮罩"); size(mask, 750, 1624); pos(mask, 0, 0); set_sf(mask, "msg_overlay_v10")
p[mask]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
p[mask]["_opacity"] = 255
bg = child(r, "背景"); size(bg, 750, 1624); pos(bg, 0, 0); set_sf(bg, "msg_bg")
title = child(r, "标题"); size(title, 160, 64); pos(title, 0, 715); widget(title, alignFlags=9, top=65, left=295, right=0, bottom=0); set_sf(title, "msg_title")
back = child(r, "返回"); size(back, 56, 56); pos(back, -331, 717); widget(back, alignFlags=9, top=67, left=16, right=0, bottom=0); set_sf(back, "msg_back_v10")

# 新增右上角刷新按钮（复制 返回 节点的结构，保持 Button 自动绑定）
if child(r, "刷新", False) is None:
    old_node = copy.deepcopy(p[back])
    old_comps = [copy.deepcopy(p[c["__id__"]]) for c in p[back].get("_components", [])]
    new_node_id = len(p)
    p.append(old_node)
    new_comp_ids = []
    for co in old_comps:
        cid = len(p); co["node"] = {"__id__": new_node_id}; p.append(co); new_comp_ids.append({"__id__": cid})
    p[new_node_id]["_name"] = "刷新"
    p[new_node_id]["_components"] = new_comp_ids
    p[new_node_id]["_children"] = []
    p[new_node_id]["_parent"] = {"__id__": r}
    p[new_node_id]["_id"] = "refreshBtnV10Node0001"
    p[r]["_children"].append({"__id__": new_node_id})
    refresh = new_node_id
else:
    refresh = child(r, "刷新")
size(refresh, 36, 36); pos(refresh, 221, 713); widget(refresh, alignFlags=33, top=81, right=136, left=0, bottom=0); set_sf(refresh, "msg_refresh_v10")

lst = child(r, "列表"); size(lst, 692, 1348); pos(lst, 0, -38); widget(lst, alignFlags=45, top=176, bottom=100, left=29, right=29)
view = child(lst, "view"); size(view, 692, 1348); pos(view, 0, 0)
content = child(view, "content"); size(content, 692, 0); pos(content, 0, 674)

def patch_row(node, official=False):
    size(node, 692, 112); pos(node, 0, 0)
    head = child(node, "头像"); pos(head, -293, 0)
    if official: size(head, 76, 80)
    else: size(head, 80, 80)
    nick = child(node, "昵称"); anchor(nick, 0, 0.5); pos(nick, -237, 20)
    label(nick, fs=30, lh=38, color=(246, 228, 196), align=0)
    prev = child(node, "预览"); anchor(prev, 0, 0.5); pos(prev, -237, -26)
    label(prev, fs=22, lh=28, color=(170, 164, 160), align=0)
    tm = child(node, "时间"); anchor(tm, 1, 0.5); pos(tm, 324, 20)
    label(tm, fs=18, lh=24, color=(170, 163, 157), align=2)
    dot = child(node, "红点", False)
    if dot is not None: pos(dot, 306, 16)

patch_row(child(content, "官方客服"), True)
patch_row(child(content, "会话项"), False)

# 聊天托管/BF 开关在大厅下移一层，避免与新顶栏刷新按钮重叠（游戏内由脚本隐藏）
host = child(r, "聊天托管", False)
if host is not None:
    widget(host, top=116.291); pos(host, 190, 663.7)
bf = child(r, "BF开关", False)
if bf is not None:
    widget(bf, top=188.291); pos(bf, 190, 591.7)

pull = child(r, "下拉提示", False)
if pull is not None:
    widget(pull, top=170); pos(pull, 0, 535)

json.dump(p, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("panelMessage prefab patched; refresh node", refresh)
