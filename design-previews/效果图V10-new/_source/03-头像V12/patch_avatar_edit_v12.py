# -*- coding: utf-8 -*-
"""把更换头像界面（panelMain.prefab -> 修改个人信息2）1:1 换成 V12 黑红风格"""
import json, os

ROOT = "/Volumes/SSD/qing"
PREFAB = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
ASSET_DIR = os.path.join(ROOT, "assets/resources/UI/avatar_edit")

def asset_uuid(name):
    meta = json.load(open(os.path.join(ASSET_DIR, name + ".png.meta"), encoding="utf-8"))
    return meta["subMetas"][name]["uuid"]

U = {n: asset_uuid(n) for n in ["ae_bg","ae_topbar","ae_avatar_ring","ae_name_box","ae_batch_btn","ae_panel","ae_confirm_btn","ae_clear_x"]}

p = json.load(open(PREFAB, encoding="utf-8"))

def node(i): return p[i]
def comps(i): return [(c["__id__"], p[c["__id__"]]) for c in p[i]["_components"]]
def one_comp(i, t):
    for cid, c in comps(i):
        if c.get("__type__") == t: return cid, c
    return None, None
def set_sprite(i, uuid):
    cid, c = one_comp(i, "cc.Sprite")
    assert c is not None, ("no sprite", i, p[i].get("_name"))
    c["_spriteFrame"] = {"__uuid__": uuid}
    c["_sizeMode"] = 0
def set_size(i, w, h):
    n = node(i)
    n["_contentSize"]["width"] = w; n["_contentSize"]["height"] = h
def set_pos(i, x, y):
    tr = node(i)["_trs"]["array"]; tr[0] = x; tr[1] = y
def set_widget(i, top, hc=0, ow=None, oh=None, bottom=None, left=None, right=None):
    cid, c = one_comp(i, "cc.Widget")
    assert c is not None, ("no widget", i, p[i].get("_name"))
    c["_alignFlags"] = 17  # TOP + horizontal center
    c["_top"] = top
    c["_horizontalCenter"] = hc
    if ow is not None:
        c["_originalWidth"] = ow; c["_originalHeight"] = oh
        # left/right/bottom 不再参与拉伸
        c["_bottom"] = 0
def set_color(i, r, g, b, a=255):
    node(i)["_color"] = {"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a}
def set_outline(i, r, g, b, a=220):
    cid, c = one_comp(i, "cc.LabelOutline")
    if c is not None:
        c["_color"] = {"__type__":"cc.Color","r":r,"g":g,"b":b,"a":a}
def hide(i): node(i)["_active"] = False
def show(i): node(i)["_active"] = True

# ---- 页面背景：黑红压暗版 ----
set_sprite(2699, U["ae_bg"])

# ---- 顶部栏（黑色红流光，返回箭头已烘焙）750x102 ----
set_sprite(2700, U["ae_topbar"])
set_size(2700, 750, 102)
set_pos(2700, 0, 667 - 51)
set_widget(2700, 0, 0, 750, 102)
hide(2711)             # 隐藏旧蓝金标题
hide(2708)
# 返回点击区域对齐烘焙箭头
set_size(2701, 100, 84)
set_pos(2701, -331, 4)
hide(2702)             # 旧返回图隐藏，箭头改用顶部栏烘焙图

# ---- 当前头像：200 光环 + 164 圆图，中心 (375,220) ----
set_sprite(2719, U["ae_avatar_ring"])
set_size(2719, 200, 200)
set_pos(2719, 0, 667 - 220)
set_widget(2719, 120, 0, 200, 200)
set_size(2720, 164, 164)
set_pos(2720, 0, 0)
_, wm = one_comp(2720, "cc.Widget")
wm.update({"_alignFlags":45, "_left":18, "_right":18, "_top":18, "_bottom":18, "_horizontalCenter":0, "_verticalCenter":0})
set_size(2721, 164, 164)
set_pos(2721, 0, 0)
_, wi = one_comp(2721, "cc.Widget")
wi.update({"_alignFlags":45, "_left":0, "_right":0, "_top":0, "_bottom":0, "_horizontalCenter":0, "_verticalCenter":0})

# ---- 昵称输入框 ----
set_sprite(2752, U["ae_name_box"])
set_size(2752, 586, 96)
set_pos(2752, 32.861, 667 - 380)
set_widget(2752, 332, 32.861, 586, 96)
# EditBox 节点
set_size(2756, 520, 72)
set_pos(2756, 32.861, 667 - 380)
set_widget(2756, 344, 32.861, 520, 72)
set_color(2761, 242, 218, 172); set_outline(2761, 25, 10, 10, 220)
set_color(2766, 196, 166, 128, 200); set_outline(2766, 25, 10, 10, 200)
# 清除 X
set_size(2771, 60, 60)
set_pos(2771, 192.667, 0)
set_sprite(2772, U["ae_clear_x"])
set_size(2772, 44, 44)

# ---- 换一批头像 胶囊按钮 ----
hide(2734)             # 旧“点击选择头像”提示隐藏
set_sprite(2739, U["ae_batch_btn"])
set_size(2739, 190, 56)
set_pos(2739, 0, 667 - 481)
set_widget(2739, 453, 0, 190, 56)
set_size(2740, 190, 40)
set_pos(2740, 0, 0)
set_color(2740, 247, 214, 150)
set_outline(2740, 28, 10, 10, 230)
_, lc = one_comp(2740, "cc.Label")
lc["_fontSize"] = 25; lc["_lineHeight"] = 32; lc["_enableWrapText"] = False

# ---- 头像选择面板 ----
set_sprite(2748, U["ae_panel"])
set_size(2748, 647, 758)
set_pos(2748, -0.5, 667 - 907)
set_widget(2748, 528, -0.5, 647, 758)

# ---- 底部提示与确认按钮 ----
set_size(2780, 520, 40)
set_pos(2780, 0, 667 - 1176)
set_widget(2780, 1156, 0, 520, 40)
set_color(2780, 214, 197, 170)
set_outline(2780, 20, 10, 10, 220)
_, fcost = one_comp(2780, "cc.Label")
fcost["_fontSize"] = 22; fcost["_lineHeight"] = 28

set_sprite(2785, U["ae_confirm_btn"])
set_size(2785, 320, 76)
set_pos(2785, -3, 667 - 1226)
set_widget(2785, 1188, -3, 320, 76)

# 统一把旧蓝色描边改为黑红描边（本页内）
for i in [2711, 2740, 2761, 2766, 2780]:
    set_outline(i, 25, 10, 10, 220)

json.dump(p, open(PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("patched", PREFAB)
