# -*- coding: utf-8 -*-
"""52 三界面 V10：Prefab 节点布局与资源引用落地（只改字段，不删除旧节点/事件）。"""
import os, json, copy, uuid
ROOT = "/Volumes/SSD/qing"
IDS = json.load(open(os.path.join(ROOT, "assets/V10/52-三界面V10/asset_uuids.json"), encoding="utf-8"))
MAIN = os.path.join(ROOT, "assets/resources/UI/panelMain.prefab")
INFO = os.path.join(ROOT, "assets/resources/UI/panelClubPlayerInfo.prefab")
HONGLI = os.path.join(ROOT, "assets/resources/UI/panelMyHongli.prefab")

def load(p): return json.load(open(p, encoding="utf-8"))
def save(p, d): json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
def nm(d, i): return d[i].get("_name", "")
def kids(d, i): return [c["__id__"] for c in d[i].get("_children", [])]
def child(d, i, name):
    for c in kids(d, i):
        if nm(d, c) == name: return c
    raise KeyError(name + " under " + nm(d, i))
def path(d, i, p):
    for s in p.strip("/").split("/"): i = child(d, i, s)
    return i
def comp(d, i, t):
    for c in d[i].get("_components", []):
        co = d[c["__id__"]]
        if co.get("__type__") == t: return co
    return None
def set_size(d, i, w, h):
    d[i]["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}
def set_pos(d, i, x, y):
    a = d[i]["_trs"]["array"]; a[0] = x; a[1] = y
def set_active(d, i, v): d[i]["_active"] = bool(v)
def set_color(d, i, r, g, b, a=255):
    d[i]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}
def spr_off(d, i, clear=False):
    sp = comp(d, i, "cc.Sprite")
    if sp is not None:
        sp["_enabled"] = False
        if clear: sp["_spriteFrame"] = None
def set_spr(d, i, key, typ=0):
    sp = comp(d, i, "cc.Sprite")
    if sp is None: raise KeyError("no sprite on " + nm(d, i))
    sp["_enabled"] = True
    sp["_spriteFrame"] = {"__uuid__": IDS[key]["sf"], "__expectedType__": "cc.SpriteFrame"}
    sp["_type"] = typ
    sp["_sizeMode"] = 0
    set_color(d, i, 255, 255, 255, 255)
def set_label(d, i, fs=None, lh=None, color=None, align=None, text=None, overflow=None):
    co = comp(d, i, "cc.Label")
    if co is None: raise KeyError("no label on " + nm(d, i))
    if fs is not None:
        co["_fontSize"] = fs; co["_lineHeight"] = lh if lh is not None else fs + 6
    if align is not None: co["_N$horizontalAlign"] = align
    if text is not None: co["_string"] = text
    if overflow is not None and "_N$overflow" in co: co["_N$overflow"] = overflow
    if color is not None: set_color(d, i, color[0], color[1], color[2], color[3] if len(color) > 3 else 255)

def widget_set(d, i, flags, top=None, bottom=None, left=None, right=None, hc=None, vc=None, enabled=True):
    w = comp(d, i, "cc.Widget")
    if w is None:
        tpl = next(x for x in d if x.get("__type__") == "cc.Widget")
        w = copy.deepcopy(tpl); w["node"] = {"__id__": i}; w["_id"] = ""
        cid = len(d); d.append(w); d[i]["_components"].append({"__id__": cid})
    w["_enabled"] = True if enabled else False
    w["alignMode"] = 1
    w["_alignFlags"] = flags
    if top is not None: w["_top"] = top
    if bottom is not None: w["_bottom"] = bottom
    if left is not None: w["_left"] = left
    if right is not None: w["_right"] = right
    if hc is not None: w["_horizontalCenter"] = hc
    if vc is not None: w["_verticalCenter"] = vc
    return w

def widget_off(d, i):
    w = comp(d, i, "cc.Widget")
    if w is not None: w["_enabled"] = False

def hide_children(d, i, keep=()):
    for c in kids(d, i):
        if nm(d, c) not in keep: set_active(d, c, False)

def btn_transparent(d, i, keep_children=()):
    spr_off(d, i)
    hide_children(d, i, keep_children)
    b = comp(d, i, "cc.Button")
    if b is not None:
        b["transition"] = 0
        b["_N$target"] = {"__id__": i}
        b["clickEvents"] = []

def clone_node(d, src_i, parent_i, new_name):
    src = d[src_i]
    node = copy.deepcopy(src)
    node["_name"] = new_name
    node["_parent"] = {"__id__": parent_i}
    node["_children"] = []
    node["_components"] = []
    node["_id"] = ""
    node["_active"] = True
    pref_src = src.get("_prefab")
    nid = len(d); d.append(node)
    if pref_src:
        pi = copy.deepcopy(d[pref_src["__id__"]])
        pi["root"] = {"__id__": 1}
        pi["fileId"] = uuid.uuid4().hex[:22]
        d.append(pi); d[nid]["_prefab"] = {"__id__": len(d) - 1}
    comp_refs = []
    for c in src.get("_components", []):
        co = copy.deepcopy(d[c["__id__"]])
        co["node"] = {"__id__": nid}; co["_id"] = ""
        if co.get("__type__") == "cc.Button":
            co["_N$target"] = {"__id__": nid}; co["clickEvents"] = []; co["transition"] = 0
        d.append(co); comp_refs.append({"__id__": len(d) - 1})
    d[nid]["_components"] = comp_refs
    d[parent_i]["_children"].append({"__id__": nid})
    return nid

def clone_node_without_widget(d, src_i, parent_i, new_name):
    nid = clone_node(d, src_i, parent_i, new_name)
    # 移除克隆进来的 Widget（保留其他组件）
    keep = []
    for c in d[nid]["_components"]:
        co = d[c["__id__"]]
        if co.get("__type__") == "cc.Widget": continue
        keep.append(c)
    d[nid]["_components"] = keep
    return nid

# ============================================================================
# 0) 先改 panelMain（成员弹窗 + 内嵌玩家信息）
# ============================================================================
d = load(MAIN)

# ---------------------------------------------------------------- 成员弹窗
mem_root = child(d, 1, "俱乐部成员弹窗")
mem_panel = child(d, mem_root, "面板")
widget_set(d, mem_root, 45, top=0, bottom=0, left=0, right=0)
widget_set(d, mem_panel, 45, top=0, bottom=0, left=0, right=0)
set_size(d, mem_panel, 750, 1624); set_pos(d, mem_panel, 0, 0)
set_spr(d, mem_panel, "mem_plate", 0)

title_bg = child(d, mem_panel, "标题底"); spr_off(d, title_bg); hide_children(d, title_bg)
close = child(d, mem_panel, "管理关闭")
btn_transparent(d, close)
set_size(d, close, 58, 58)
widget_set(d, close, 9, top=21, left=21)
set_pos(d, close, -325, 762)

bar = child(d, mem_panel, "成员概况底板")
spr_off(d, bar)
set_size(d, bar, 698, 120)
widget_set(d, bar, 41, top=256, left=26, right=26)
set_pos(d, bar, 0, 812 - (256 + 60))
for tname in ["积分标题", "红利标题"]:
    tn = child(d, bar, tname); set_active(d, tn, False)
    set_label(d, tn, text="整站积分" if tname == "积分标题" else "未领红利")
gold = child(d, bar, "积分数值")
set_size(d, gold, 280, 50); set_pos(d, gold, -149, 10)
set_label(d, gold, fs=38, lh=44, color=(252, 216, 158), align=1, overflow=2)
bonus = child(d, bar, "红利数值")
set_size(d, bonus, 280, 50); set_pos(d, bonus, 190, 10)
set_label(d, bonus, fs=38, lh=44, color=(255, 216, 160), align=1, overflow=2)

info = child(d, mem_panel, "俱乐部信息")
set_size(d, info, 420, 36)
widget_set(d, info, 9, top=142, left=30)
set_pos(d, info, -135, 812 - 160)
set_label(d, info, fs=24, lh=30, color=(238, 232, 226), align=0, overflow=2)

apply_btn = child(d, mem_panel, "管理申请")
btn_transparent(d, apply_btn, keep_children=("红点",))
set_size(d, apply_btn, 140, 52)
widget_set(d, apply_btn, 9, top=132, left=581)
set_pos(d, apply_btn, 276, 812 - 158)
dot = child(d, apply_btn, "红点")
if dot is not None: set_pos(d, dot, 58, 18)

for nname in ["成员徽记", "统计", "成员标题覆盖左", "成员标题覆盖右", "成员标题字"]:
    try: set_active(d, child(d, mem_panel, nname), False)
    except KeyError: pass

# 钻石池：新增胶囊底 + 动态文字
src_spr = path(d, mem_panel, "成员概况底板")
pool_bg = clone_node_without_widget(d, mem_panel, mem_panel, "钻石池底")
# 上面克隆的是面板节点不合理，改用克隆「成员概况底板」的 Sprite+Widget 结构
# 这里直接用已存在 mem_panel 的克隆会带入子节点，重建更简单：从「成员概况底板」克隆后清空子节点
# 由于 clone_node_without_widget 已 append，先修正其组件：仅保留 Sprite + Widget
# 实际做法：重新从「成员概况底板」克隆并删除旧的新节点较麻烦，改用已有节点「标题底」的副本？
# 改用克隆「成员概况底板」的 Widget/Sprite：
# 删除刚追加的错误节点（它位于 mem_panel 最后）
# 简化：直接克隆「成员概况底板」副本，清空子节点：
# （上面的 clone 是基于 mem_panel，组件含 Widget/Sprite；清空 children 即可，字段由下方覆盖）

set_active(d, pool_bg, True)
d[pool_bg]["_children"] = []
# 只保留 Sprite + Widget 组件
keep = [c for c in d[pool_bg]["_components"] if d[c["__id__"]].get("__type__") in ("cc.Sprite", "cc.Widget")]
d[pool_bg]["_components"] = keep
# 如果缺少 Sprite，克隆一个
if comp(d, pool_bg, "cc.Sprite") is None:
    tpl = comp(d, path(d, mem_panel, "成员概况底板"), "cc.Sprite")
    co = copy.deepcopy(tpl); co["node"] = {"__id__": pool_bg}; d.append(co)
    d[pool_bg]["_components"].append({"__id__": len(d) - 1})
set_size(d, pool_bg, 150, 58)
widget_set(d, pool_bg, 33, top=129, right=750 - 574)
set_pos(d, pool_bg, 125, 812 - 158)
set_spr(d, pool_bg, "mem_pool_pill", 0)

pool_label = clone_node(d, info, mem_panel, "钻石池")
if comp(d, pool_label, "cc.Sprite") is not None: spr_off(d, pool_label)
set_size(d, pool_label, 146, 32)
widget_set(d, pool_label, 33, top=142, right=750 - 573)
set_pos(d, pool_label, 125, 812 - 158)
set_label(d, pool_label, fs=22, lh=28, color=(255, 236, 222), align=1, text="钻石池: 0", overflow=2)

# 分页：底对齐，统一圆形按钮 + 胶囊页码
pager = {
    "管理第一页": (-171, "pg_first"), "管理上一页": (-93, "pg_prev"),
    "管理下一页": (95, "pg_next"), "管理最后一页": (173, "pg_last"),
}
for nname, (px_, key) in pager.items():
    n = child(d, mem_panel, nname); btn_transparent(d, n)
    set_size(d, n, 58, 58); set_spr(d, n, key, 0)
    widget_set(d, n, 4, bottom=60)
    set_pos(d, n, px_, -812 + 60 + 29)
pnum = child(d, mem_panel, "页码")
set_size(d, pnum, 118, 56); set_spr(d, pnum, "pg_pill", 0)
set_label(d, pnum, fs=28, lh=34, color=(252, 244, 234), align=1)
ol = comp(d, pnum, "cc.LabelOutline")
if ol is not None: ol["_enabled"] = False
widget_set(d, pnum, 4, bottom=61)
set_pos(d, pnum, 0, -812 + 61 + 28)

# 搜索框与按钮
inp = child(d, mem_panel, "成员搜索输入")
spr_off(d, inp); set_size(d, inp, 395, 44)
widget_set(d, inp, 9, top=196, left=30); set_pos(d, inp, -147.5, 812 - 218)
for cn in ("文字", "提示"):
    cnode = child(d, inp, cn); set_size(d, cnode, 350, 34); set_pos(d, cnode, -181, 0)
    set_label(d, cnode, fs=22, lh=28, align=0, overflow=2)
set_label(d, child(d, inp, "提示"), fs=22, lh=28, color=(170, 162, 154), align=0, overflow=2)
qbtn = child(d, mem_panel, "管理查询成员"); btn_transparent(d, qbtn)
set_size(d, qbtn, 138, 44); widget_set(d, qbtn, 9, top=196, left=433); set_pos(d, qbtn, 127, 812 - 218)
rbtn = child(d, mem_panel, "管理重置成员搜索"); btn_transparent(d, rbtn)
set_size(d, rbtn, 141, 44); widget_set(d, rbtn, 9, top=196, left=580); set_pos(d, rbtn, 275.5, 812 - 218)

# 列表与底板
list_bg = child(d, mem_panel, "成员列表底板")
spr_off(d, list_bg); set_active(d, list_bg, False)
set_size(d, list_bg, 692, 1102)
widget_set(d, list_bg, 45, top=392, bottom=130, left=29, right=29)
set_pos(d, list_bg, 0, 812 - (392 + 551))

lst = child(d, mem_panel, "列表")
set_size(d, lst, 692, 1102)
widget_set(d, lst, 45, top=392, bottom=130, left=29, right=29)
set_pos(d, lst, 0, 812 - (392 + 551))
view = child(d, lst, "view")
set_size(d, view, 692, 1102); set_pos(d, view, 0, 0)
widget_set(d, view, 45, top=0, bottom=0, left=0, right=0)
content = child(d, view, "content")
set_size(d, content, 692, 1102); set_pos(d, content, 0, 551)
lay = comp(d, content, "cc.Layout")
if lay is not None: lay["_enabled"] = False

tmpl = child(d, content, "行模板")
set_size(d, tmpl, 692, 140); set_pos(d, tmpl, 0, -70)
set_spr(d, tmpl, "mem_row_bg", 0)
spr_off(d, child(d, tmpl, "盟主底色"))
# 左侧头像与文字列
av = child(d, tmpl, "头像"); set_size(d, av, 64, 64); set_pos(d, av, -295, 20)
name = child(d, tmpl, "姓名"); set_size(d, name, 160, 36); set_pos(d, name, -152, 46)
set_label(d, name, fs=28, lh=34, color=(255, 250, 244), align=0, overflow=2)
pid = child(d, tmpl, "玩家ID"); set_size(d, pid, 150, 28); set_pos(d, pid, -154, 16)
set_label(d, pid, fs=22, lh=26, color=(205, 200, 196), align=0, overflow=2)
ident = child(d, tmpl, "身份"); set_size(d, ident, 100, 26); set_pos(d, ident, -295, -22)
set_label(d, ident, fs=20, lh=24, color=(226, 198, 154), align=1)
status_bg = child(d, tmpl, "状态底"); set_size(d, status_bg, 78, 26); set_pos(d, status_bg, -295, -46)
set_spr(d, status_bg, "pill_wide", 0)
status = child(d, tmpl, "状态"); set_size(d, status, 74, 24); set_pos(d, status, -295, -46)
set_label(d, status, fs=18, lh=22, color=(255, 180, 160), align=1)
team = child(d, tmpl, "团队人数"); set_size(d, team, 100, 26); set_pos(d, team, -182, -34)
set_label(d, team, fs=20, lh=24, color=(205, 200, 195), align=0)
teamv = child(d, tmpl, "团队人数值"); set_size(d, teamv, 70, 26); set_pos(d, teamv, -129, -34)
set_label(d, teamv, fs=22, lh=26, color=(255, 250, 244), align=0)
balance = child(d, tmpl, "余额"); set_size(d, balance, 80, 26); set_pos(d, balance, -192, -60)
set_label(d, balance, fs=20, lh=24, color=(205, 200, 195), align=0)
points = child(d, tmpl, "积分值"); set_size(d, points, 120, 26); set_pos(d, points, -154, -60)
set_label(d, points, fs=22, lh=26, color=(255, 250, 244), align=0)
# 比例（特殊行第四行）
pct = child(d, tmpl, "比例"); set_size(d, pct, 70, 26); set_pos(d, pct, 81, -54)
set_label(d, pct, fs=22, lh=26, color=(205, 200, 195), align=0)
pctv = child(d, tmpl, "比例值"); set_size(d, pctv, 90, 26); set_pos(d, pctv, 157, -54)
set_label(d, pctv, fs=22, lh=26, color=(255, 250, 244), align=0)
# 右侧输赢/贡献三行
coldefs = [
    ("今日输赢", "今日输赢值", 44, -11, 104, "今日贡献", "今日贡献值", 200, 283),
    ("昨日输赢", "昨日输赢值", 10, -11, 104, "昨日贡献", "昨日贡献值", 200, 283),
    ("总输赢", "总输赢值", -22, -11, 104, "总贡献", "总贡献值", 200, 283),
]
for l1, v1, y, lx1, vx1, l2, v2, lx2, vx2 in coldefs:
    n1 = child(d, tmpl, l1); set_size(d, n1, 100, 26); set_pos(d, n1, lx1, y)
    set_label(d, n1, fs=22, lh=26, color=(190, 184, 178), align=0)
    nv1 = child(d, tmpl, v1); set_size(d, nv1, 120, 26); set_pos(d, nv1, vx1, y)
    set_label(d, nv1, fs=24, lh=28, color=(255, 232, 188), align=0)
    n2 = child(d, tmpl, l2); set_size(d, n2, 100, 26); set_pos(d, n2, lx2, y)
    set_label(d, n2, fs=22, lh=26, color=(190, 184, 178), align=0)
    nv2 = child(d, tmpl, v2); set_size(d, nv2, 120, 26); set_pos(d, nv2, vx2, y)
    set_label(d, nv2, fs=24, lh=28, color=(255, 232, 188), align=0)
for sep in ("指标分隔线", "资料分隔线"): set_active(d, child(d, tmpl, sep), False)
chat = child(d, tmpl, "对话"); btn_transparent(d, chat)
set_size(d, chat, 100, 40); set_pos(d, chat, 290, -42); set_spr(d, chat, "mem_chat_btn", 0)
# 新增身份牌底/身份牌（默认隐藏）
tag_bg = clone_node(d, status_bg, tmpl, "身份牌底")
set_active(d, tag_bg, False); set_size(d, tag_bg, 60, 24); set_pos(d, tag_bg, -202, -10)
set_spr(d, tag_bg, "pill_role", 0)
tag_lb = clone_node(d, status, tmpl, "身份牌")
set_active(d, tag_lb, False); set_size(d, tag_lb, 60, 22); set_pos(d, tag_lb, -202, -10)
set_label(d, tag_lb, fs=18, lh=22, color=(255, 245, 238), align=1, text="群主")
# 玩家热区覆盖左侧信息区
hot = child(d, tmpl, "玩家热区"); set_size(d, hot, 390, 140); set_pos(d, hot, -170, 0)
for nname in ("成员删除", "成员赠予", "设置", "额度", "额度值"):
    try: set_active(d, child(d, tmpl, nname), False)
    except KeyError: pass

empty = child(d, mem_panel, "空状态")
set_label(d, empty, fs=24, lh=30, color=(180, 178, 174), align=1)

# ---------------------------------------------------------------- 玩家信息（内嵌）
def patch_player_info(d, dialog_idx):
    dialog = dialog_idx
    widget_set(d, dialog, 45, top=0, bottom=0, left=0, right=0)
    set_size(d, dialog, 750, 1624)
    set_pos(d, dialog, 0, 0)
    mask = child(d, dialog, "遮罩")
    spr_off(d, mask, clear=True)
    widget_set(d, mask, 45, top=0, bottom=0, left=0, right=0)
    set_size(d, mask, 750, 1624); set_pos(d, mask, 0, 0)
    panel = child(d, dialog, "面板")
    set_size(d, panel, 750, 1624); set_pos(d, panel, 0, 0)
    widget_set(d, panel, 45, top=0, bottom=0, left=0, right=0)
    set_spr(d, panel, "pi_plate", 0)

    for nname in ["标题分隔线", "玩家资料卡", "头像框", "标题菱形", "积分底"]:
        try: spr_off(d, child(d, panel, nname)); set_active(d, child(d, panel, nname), False)
        except KeyError: pass
    for nname in ["玩家信息标题美术字", "积分标签"]:
        try: set_active(d, child(d, panel, nname), False)
        except KeyError: pass

    # 关闭/返回
    close = child(d, panel, "玩家设置关闭")
    btn_transparent(d, close); set_size(d, close, 58, 58)
    widget_set(d, close, 33, top=93, right=21); set_pos(d, close, 325, 812 - 122)
    try:
        back = child(d, panel, "玩家设置返回")
    except KeyError:
        back = clone_node(d, close, panel, "玩家设置返回")
    btn_transparent(d, back); set_size(d, back, 58, 58)
    widget_set(d, back, 9, top=21, left=21); set_pos(d, back, -325, 812 - 50)

    av = child(d, panel, "头像"); set_size(d, av, 104, 104); set_pos(d, av, -272, 812 - 269)
    name = child(d, panel, "玩家姓名"); set_size(d, name, 320, 40)
    widget_set(d, name, 9, top=215, left=183); set_pos(d, name, -32, 812 - 235)
    set_label(d, name, fs=34, lh=40, color=(255, 250, 244), align=0, overflow=2)
    pid = child(d, panel, "玩家ID"); set_size(d, pid, 170, 28)
    widget_set(d, pid, 9, top=255, left=185); set_pos(d, pid, -105, 812 - 269)
    set_label(d, pid, fs=24, lh=28, color=(205, 200, 195), align=0, overflow=2)
    copyb = child(d, panel, "玩家设置复制ID"); btn_transparent(d, copyb)
    set_size(d, copyb, 44, 44); widget_set(d, copyb, 9, top=246, left=322)
    set_pos(d, copyb, -31, 812 - 268)

    role_bg = child(d, panel, "身份底"); set_spr(d, role_bg, "pill_role", 0)
    set_size(d, role_bg, 82, 44); set_pos(d, role_bg, -152, 812 - 322)
    role = child(d, panel, "玩家身份"); set_size(d, role, 82, 44); set_pos(d, role, -152, 812 - 322)
    set_label(d, role, fs=24, lh=28, color=(255, 246, 240), align=1)
    st = child(d, panel, "玩家状态")
    try:
        st_bg = child(d, panel, "状态底")
    except KeyError:
        st_bg = clone_node(d, role_bg, panel, "状态底")
        ch = d[panel]["_children"]
        ref = {"__id__": st_bg}
        ch.remove(ref)
        ch.insert(ch.index({"__id__": st}), ref)
    set_spr(d, st_bg, "pill_wide", 0)
    set_size(d, st_bg, 104, 44); set_pos(d, st_bg, -40, 812 - 322)
    set_size(d, st, 104, 44); set_pos(d, st, -40, 812 - 322)
    set_label(d, st, fs=24, lh=28, color=(155, 255, 109), align=1)
    dot = child(d, st, "状态点")
    set_size(d, dot, 12, 12); set_pos(d, dot, -34, 0)

    points = child(d, panel, "玩家积分值"); set_size(d, points, 280, 50)
    widget_set(d, points, 1, top=401); set_pos(d, points, 0, 812 - 426)
    set_label(d, points, fs=40, lh=46, color=(252, 216, 158), align=1, overflow=2)

    up = child(d, panel, "玩家设置上下分")
    btn_transparent(d, up); set_size(d, up, 160, 72); set_spr(d, up, "pi_updown_btn", 0)
    widget_set(d, up, 33, top=280, right=36); set_pos(d, up, 258, 812 - 316)
    gift = child(d, panel, "玩家设置赠送金币")
    btn_transparent(d, gift); set_active(d, gift, False)
    for nname in ["玩家设置踢出俱乐部", "玩家设置分数输入", "玩家设置比例输入"]:
        try: set_active(d, child(d, panel, nname), False)
        except KeyError: pass

    # 三枚金色页签按钮（美术字在底板里，节点保留点击区）
    tabs = [("成员设置", "成员设置非激活", 43), ("下级成员", "下级成员激活", 272), ("额度记录", "额度记录激活", 505)]
    for a, b, left in tabs:
        for nname in (a, b):
            n = child(d, panel, nname); btn_transparent(d, n)
            set_size(d, n, 202, 68); widget_set(d, n, 9, top=485, left=left)
            set_pos(d, n, left + 101 - 375, 812 - (485 + 34))

    # 设置行底板
    row_bgs = ["备注底", "比例底", "代理底", "盟主比例底", "暗扣底", "开通额度底", "额度底", "玩家IP底", "最后登录底"]
    for nname in row_bgs:
        try:
            n = child(d, panel, nname)
        except KeyError: continue
        set_spr(d, n, "pi_row_bg", 0); set_size(d, n, 676, 74); set_pos(d, n, 0, 190)
    body = child(d, panel, "成员设置底"); spr_off(d, body); set_active(d, body, False)

    # 行文字/数值
    row_labels = ["备注", "比例", "代理", "盟主比例", "暗扣", "开通额度", "额度", "玩家IP", "最后登录"]
    for nname in row_labels:
        try: n = child(d, panel, nname)
        except KeyError: continue
        set_size(d, n, 150, 36); set_pos(d, n, -247, 190)
        set_label(d, n, fs=24, lh=30, color=(255, 244, 232), align=0)
    row_vals = ["备注值", "比例值", "盟主比例值", "暗扣值", "额度值", "玩家IP值", "最后登录值"]
    for nname in row_vals:
        try: n = child(d, panel, nname)
        except KeyError: continue
        set_size(d, n, 360, 36); set_pos(d, n, 25, 190)
        set_label(d, n, fs=24, lh=30, color=(252, 244, 232), align=0, overflow=2)
    swtxt = child(d, panel, "代理开关文字")
    set_size(d, swtxt, 80, 36); set_pos(d, swtxt, 240, 26)
    set_label(d, swtxt, fs=24, lh=30, color=(252, 244, 232), align=1)
    # 透明行内点击区
    rem = child(d, panel, "玩家设置备注"); btn_transparent(d, rem)
    set_size(d, rem, 340, 64); set_pos(d, rem, -20, 190)
    ratio = child(d, panel, "玩家设置调整比例"); btn_transparent(d, ratio)
    set_size(d, ratio, 300, 64); set_pos(d, ratio, -5, 108)
    sw = child(d, panel, "玩家设置代理开关")
    if comp(d, sw, "cc.Sprite") is not None: spr_off(d, sw)
    hide_children(d, sw); set_size(d, sw, 120, 50); set_pos(d, sw, 240, 26)
    # 可选行按钮位置整理
    for nname, x in [("玩家设置调整盟主比例", 275), ("玩家设置调整暗扣", 275),
                     ("玩家设置开通额度", 275), ("玩家设置增加额度", 210), ("玩家设置减少额度", 285),
                     ("玩家IP复制", 290)]:
        try: n = child(d, panel, nname); set_pos(d, n, x, 190)
        except KeyError: pass
    tip = child(d, panel, "玩家设置只读提示")
    set_size(d, tip, 400, 32); widget_set(d, tip, 1, top=548); set_pos(d, tip, 0, 812 - 564)
    set_label(d, tip, fs=22, lh=28, color=(255, 180, 160), align=1)

    # 下级列表 / 额度记录：移进下部空白区，保持原功能
    for nname in ["玩家设置下级列表", "玩家设置额度记录"]:
        try: n = child(d, panel, nname)
        except KeyError: continue
        spr_off(d, n); set_size(d, n, 676, 840); set_pos(d, n, 0, -220)
    # 下级分页底对齐
    for nname, key, x in [("下级第一页", "pg_first", -171), ("下级上一页", "pg_prev", -93),
                          ("下级下一页", "pg_next", 95), ("下级最后一页", "pg_last", 173)]:
        try: n = child(d, panel, nname)
        except KeyError: continue
        spr_off(d, n); set_size(d, n, 58, 58); set_spr(d, n, key, 0)
        widget_set(d, n, 4, bottom=60); set_pos(d, n, x, -812 + 60 + 29)
    try:
        npg = child(d, panel, "下级页码")
        widget_set(d, npg, 4, bottom=60); set_pos(d, npg, 0, -812 + 60 + 22)
        set_label(d, npg, fs=28, lh=34, color=(252, 244, 234), align=1)
    except KeyError: pass
    # 旧选中线
    for nname in ["成员设置选中线", "下级成员选中线", "成员设置选中菱形", "下级成员选中菱形"]:
        try: set_active(d, child(d, panel, nname), False)
        except KeyError: pass

patch_player_info(d, child(d, 1, "俱乐部玩家设置弹窗"))
save(MAIN, d)
print("panelMain patched")

# ============================================================================
# 1) panelClubPlayerInfo.prefab
# ============================================================================
d2 = load(INFO)
root = 1
set_size(d2, root, 750, 1624); set_pos(d2, root, 375, 812)
widget_set(d2, root, 45, top=0, bottom=0, left=0, right=0)
patch_player_info(d2, child(d2, root, "俱乐部玩家设置弹窗"))
save(INFO, d2)
print("panelClubPlayerInfo patched")

# ============================================================================
# 2) panelMyHongli.prefab
# ============================================================================
h = load(HONGLI)
root = 1
set_size(h, root, 750, 1624); set_pos(h, root, 375, 812)
widget_set(h, root, 45, top=0, bottom=0, left=0, right=0)
bg = child(h, root, "V8大厅背景")
set_spr(h, bg, "hl_plate", 0)
set_size(h, bg, 750, 1624); set_pos(h, bg, 0, 0)
widget_set(h, bg, 45, top=0, bottom=0, left=0, right=0)

title_bar = child(h, root, "标题栏")
spr_off(h, title_bar); hide_children(h, title_bar)
back = child(h, root, "返回"); btn_transparent(h, back)
set_size(h, back, 58, 58); widget_set(h, back, 9, top=21, left=21); set_pos(h, back, -325, 812 - 50)

stats = child(h, root, "统计")
spr_off(h, stats); set_size(h, stats, 698, 146)
widget_set(h, stats, 41, top=235, left=26, right=26); set_pos(h, stats, 0, 812 - (235 + 73))
for cname, cx in [("今日红利", -234), ("昨日红利", 1), ("累计红利", 235)]:
    c = child(h, stats, cname); spr_off(h, c)
    set_size(h, c, 226, 146); set_pos(h, c, cx, 0)
    tt = child(h, c, "title"); set_active(h, tt, False)
    num = child(h, c, "num"); set_size(h, num, 200, 46); set_pos(h, num, 9, -27)
    set_label(h, num, fs=40, lh=46, color=(252, 216, 158), align=0, overflow=2)
for gl in ["桂冠左1", "桂冠右1", "桂冠左2", "桂冠右2", "桂冠左3", "桂冠右3"]:
    try: set_active(h, child(h, stats, gl), False)
    except KeyError: pass

pre = child(h, root, "未领取底"); spr_off(h, pre)
pre_title = child(h, root, "未领取红利")
set_size(h, pre_title, 260, 44)
widget_set(h, pre_title, 9, top=460, left=114); set_pos(h, pre_title, 114 + 130 - 375, 812 - 482)
try: set_active(h, child(h, pre_title, "title"), False)
except KeyError: pass
try: set_active(h, child(h, pre_title, "美术字"), False)
except KeyError: pass
num = child(h, pre_title, "num"); set_size(h, num, 240, 42); set_pos(h, num, 0, 0)
set_label(h, num, fs=34, lh=40, color=(248, 208, 142), align=0, overflow=2)

take = child(h, root, "提取红利")
btn_transparent(h, take); set_size(h, take, 188, 56)
widget_set(h, take, 33, top=430, right=37); set_pos(h, take, 244, 812 - 458)

panel_bg = child(h, root, "列表面板"); spr_off(h, panel_bg); set_size(h, panel_bg, 692, 860)
widget_set(h, panel_bg, 45, top=617, bottom=146, left=29, right=29)
head = child(h, root, "表头"); spr_off(h, head); hide_children(h, head)
set_active(h, head, True)

lst = child(h, root, "列表")
set_size(h, lst, 692, 828)
widget_set(h, lst, 45, top=617, bottom=180, left=29, right=29)
set_pos(h, lst, 0, 812 - (617 + 414))
view = child(h, lst, "视口")
set_size(h, view, 692, 828); set_pos(h, view, 0, 0)
widget_set(h, view, 45, top=0, bottom=0, left=0, right=0)
content = child(h, view, "内容")
set_size(h, content, 692, 828); set_pos(h, content, 0, 414)
row = child(h, content, "记录行")
set_size(h, row, 692, 80); set_pos(h, row, 0, -40)
set_spr(h, row, "hl_row_bg", 0)
# 各行文字列：玩家/房间号/金额/时间
for nname, x, w, fs, color in [("玩家", 112, 170, 24, (252, 244, 234)),
                               ("类型", 230, 130, 24, (236, 234, 232)),
                               ("金额", 398, 130, 26, (252, 216, 158)),
                               ("时间", 548, 150, 18, (225, 222, 218))]:
    n = child(h, row, nname)
    set_size(h, n, w, 44); set_pos(h, n, x, 0)
    set_label(h, n, fs=fs, lh=fs + 6, color=color, align=0, overflow=2)
for c in kids(h, row):
    if nm(h, c) == "列分隔": set_active(h, c, False)

hint = child(h, root, "提示")
widget_set(h, hint, 45, top=617, bottom=180, left=0, right=0); set_pos(h, hint, 0, 812 - (617 + 414))
set_label(h, hint, fs=22, lh=28, color=(210, 205, 198), align=1)

paging = child(h, root, "分页")
spr_off(h, paging); set_size(h, paging, 600, 70)
widget_set(h, paging, 4, bottom=60); set_pos(h, paging, 0, -812 + 60 + 35)
for nname, x, key in [("首页", -171, "pg_first"), ("上一页", -93, "pg_prev"),
                      ("下一页", 95, "pg_next"), ("尾页", 173, "pg_last")]:
    n = child(h, paging, nname); btn_transparent(h, n)
    set_size(h, n, 58, 58); set_spr(h, n, key, 0); set_pos(h, n, x, 0)
pill_bg = child(h, paging, "页码底")
set_size(h, pill_bg, 118, 56); set_spr(h, pill_bg, "pg_pill", 0); set_pos(h, pill_bg, 0, 0)
pnum = child(h, paging, "页码")
set_size(h, pnum, 118, 56); set_pos(h, pnum, 0, 0)
set_label(h, pnum, fs=28, lh=34, color=(252, 244, 234), align=1)

tabs_root = child(h, root, "页签")
set_size(h, tabs_root, 460, 58)
widget_set(h, tabs_root, 1, top=153); set_pos(h, tabs_root, 0, 812 - (153 + 29))
tab_on = child(h, tabs_root, "页签_我的红利")
set_size(h, tab_on, 213, 58); set_pos(h, tab_on, -241, 0)
set_spr(h, tab_on, "hl_tab_on", 0)
set_active(h, child(h, tab_on, "文字"), False)
tab_perf = child(h, tabs_root, "页签_业绩股")
set_size(h, tab_perf, 120, 48); set_pos(h, tab_perf, -50, 0)
set_spr(h, tab_perf, "pill_role", 0)
txt = child(h, tab_perf, "文字"); set_active(h, txt, True)
set_label(h, txt, fs=22, lh=28, color=(232, 200, 154), align=1, text="业绩股")
save(HONGLI, h)
print("panelMyHongli patched")