# -*- coding: utf-8 -*-
"""把牌局结算 V10 切图与布局写入 panelRecordInfo.prefab / 战绩玩家对象.prefab（仅改美术节点与引用，不动牌局回顾子树/业务节点名/事件）。"""
import json, os, random, string, copy

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
IDS = json.load(open(os.path.join(SRC, "settle_ids.json"), encoding="utf-8"))
SF = {k: v["sf"] for k, v in IDS["ids"].items()}
SZ = {k: (v["w"], v["h"]) for k, v in IDS["ids"].items()}
INFO_LABELS = IDS["infobar_labels"]

PANEL_PREFAB = os.path.join(ROOT, "assets/resources/UI/panelRecordInfo.prefab")
ROW_PREFAB = os.path.join(ROOT, "assets/resources/Prefabs/战绩玩家对象.prefab")
MAT = [{"__uuid__": "eca5d2f2-8ef6-41c2-bbe6-f9c79d09c432"}]
BASE_ROOT_H = 1334.0


def fid():
    return ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(22))


def comp(d, node_id, type_name):
    for c in d[node_id].get("_components", []) or []:
        if c is None: continue
        co = d[c["__id__"]]
        if co is not None and co.get("__type__") == type_name:
            return co
    return None


def child_id(d, node_id, name):
    for c in d[node_id].get("_children", []) or []:
        if d[c["__id__"]]["_name"] == name:
            return c["__id__"]
    raise KeyError((node_id, name))


def path_id(d, root, path):
    cur = root
    for seg in path.split("/"):
        cur = child_id(d, cur, seg)
    return cur


def set_size(d, i, w, h):
    d[i]["_contentSize"] = {"__type__": "cc.Size", "width": float(w), "height": float(h)}


def set_pos(d, i, x, y):
    tr = d[i]["_trs"]; arr = list(tr["array"]); arr[0] = float(x); arr[1] = float(y); arr[2] = 0; tr["array"] = arr


def set_anchor(d, i, ax, ay):
    d[i]["_anchorPoint"] = {"__type__": "cc.Vec2", "x": float(ax), "y": float(ay)}


def set_widget_top(d, i, top, h, w=None, base_h=BASE_ROOT_H):
    set_size(d, i, w if w is not None else d[i]["_contentSize"]["width"], h)
    wg = comp(d, i, "cc.Widget")
    wg["_alignFlags"] = 17; wg["_top"] = float(top); wg["_bottom"] = 0; wg["_left"] = 0; wg["_right"] = 0
    set_pos(d, i, 0, base_h / 2.0 - top - h / 2.0)


def set_sprite(d, i, sf_name, enabled=True, stype=0):
    sp = comp(d, i, "cc.Sprite")
    if sp is None:
        raise RuntimeError("no sprite on %d %s" % (i, d[i]["_name"]))
    sp["_spriteFrame"] = {"__uuid__": SF[sf_name], "__expectedType__": "cc.SpriteFrame"}
    sp["_enabled"] = enabled; sp["_type"] = stype; sp["_sizeMode"] = 0; sp["_isTrimmedMode"] = False
    sp["_atlas"] = None
    return sp


def set_label(d, i, fs=None, line_h=None, color=None, align=None, outline=None, outline_enabled=None, anchor=None):
    lb = comp(d, i, "cc.Label")
    if lb is None: raise RuntimeError("no label on %d %s" % (i, d[i]["_name"]))
    if fs is not None: lb["_fontSize"] = fs
    if line_h is not None: lb["_lineHeight"] = line_h
    if color is not None: d[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": color[3]}
    if align is not None: lb["_N$horizontalAlign"] = align
    if anchor is not None: set_anchor(d, i, anchor[0], anchor[1])
    ol = comp(d, i, "cc.LabelOutline")
    if ol is not None:
        if outline is not None: ol["_color"] = {"__type__": "cc.Color", "r": outline[0], "g": outline[1], "b": outline[2], "a": outline[3]}
        if outline_enabled is not None: ol["_enabled"] = outline_enabled
    return lb


def make_node(d, root_id, parent_id, name, w, h, sf_name, pos=(0, 0), active=True, anchor=(0.5, 0.5), opacity=255):
    ni = len(d)
    si = ni + 1
    pi = ni + 2
    node = {
        "__type__": "cc.Node", "_name": name, "_objFlags": 0, "_parent": {"__id__": parent_id}, "_children": [],
        "_active": active, "_components": [{"__id__": si}], "_prefab": {"__id__": pi}, "_opacity": opacity,
        "_color": {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255},
        "_contentSize": {"__type__": "cc.Size", "width": float(w), "height": float(h)},
        "_anchorPoint": {"__type__": "cc.Vec2", "x": float(anchor[0]), "y": float(anchor[1])},
        "_trs": {"__type__": "TypedArray", "ctor": "Float64Array", "array": [float(pos[0]), float(pos[1]), 0, 0, 0, 0, 1, 1, 1, 1]},
        "_eulerAngles": {"__type__": "cc.Vec3", "x": 0, "y": 0, "z": 0}, "_skewX": 0, "_skewY": 0, "_is3DNode": False,
        "_groupIndex": 0, "groupIndex": 0, "_id": ""
    }
    sp = {
        "__type__": "cc.Sprite", "_name": "", "_objFlags": 0, "node": {"__id__": ni}, "_enabled": True,
        "_materials": MAT, "_srcBlendFactor": 770, "_dstBlendFactor": 771,
        "_spriteFrame": {"__uuid__": SF[sf_name], "__expectedType__": "cc.SpriteFrame"},
        "_type": 0, "_sizeMode": 0, "_fillType": 0, "_fillCenter": {"__type__": "cc.Vec2", "x": 0, "y": 0},
        "_fillStart": 0, "_fillRange": 0, "_isTrimmedMode": False, "_atlas": None, "_id": ""
    }
    pi_obj = {"__type__": "cc.PrefabInfo", "root": {"__id__": root_id}, "asset": {"__id__": 0}, "fileId": fid(), "sync": False}
    d.extend([node, sp, pi_obj])
    d[parent_id].setdefault("_children", []).append({"__id__": ni})
    return ni


def reorder_children(d, parent_id, order):
    d[parent_id]["_children"] = [{"__id__": i} for i in order]


PANEL_PATCHED = any(isinstance(o, dict) and o.get("_name") == "V10底装饰线" for o in json.load(open(PANEL_PREFAB, encoding="utf-8")))
if not PANEL_PATCHED:
    # ============================================================
    # panelRecordInfo.prefab
    # ============================================================
    d = json.load(open(PANEL_PREFAB, encoding="utf-8"))
    root = 1
    if any(isinstance(o, dict) and o.get("_name") == "V10底装饰线" for o in d):
        print("panelRecordInfo already patched, skip")
    else:
        pass

    # ---- 背景：整屏结算背景（stretch 750x1624，1:1 光影）----
    bg = child_id(d, root, "bg")
    set_sprite(d, bg, "settle_bg", True, 0)
    d[bg]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
    set_size(d, bg, 750, 1624)
    wg = comp(d, bg, "cc.Widget"); wg["_alignFlags"] = 45
    d[bg]["_trs"]["array"] = [0, 0, 0, 0, 0, 0, 1, 1, 1, 1]

    # ---- title：750x130 整条题头图（含返回圆钮/标题/牌局回顾胶囊）----
    title = child_id(d, root, "title")
    set_widget_top(d, title, 0, 130, 750)
    set_sprite(d, title, "settle_title", True, 0)
    d[title]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
    # 旧标题底图 / 旧“战局详情”文字图隐藏
    for nm in ("V8标题底图", "战局详情"):
        d[child_id(d, title, nm)]["_active"] = False
    # 返回按钮：命中区对齐设计圆心 (64,84) -> title 本地 (-311,-19)
    close_top = child_id(d, title, "关闭")
    set_pos(d, close_top, -311, -19); set_size(d, close_top, 80, 80)
    set_sprite(d, close_top, "settle_title", False, 0)
    for c in d[close_top].get("_children", []):
        d[c["__id__"]]["_active"] = False
    # 牌局回顾按钮：命中区对齐胶囊 (514..718,50..114) -> 本地中心 (241,-17)
    review_btn = child_id(d, title, "牌局回顾")
    set_pos(d, review_btn, 241, -17); set_size(d, review_btn, 208, 68)
    set_sprite(d, review_btn, "settle_title", False, 0)
    for c in d[review_btn].get("_children", []):
        d[c["__id__"]]["_active"] = False

    # ---- 排行：750x272 top=132，三枚轻量细环 + 称号牌 + 昵称 ----
    rank = child_id(d, root, "排行")
    set_widget_top(d, rank, 132, 272, 750)

    def setup_badge(holder_name, ring_sf, ring_size, mask_size, pos_local, name_y, name_fs, name_lh, hole_img_size):
        h = child_id(d, rank, holder_name)
        set_pos(d, h, pos_local[0], pos_local[1]); set_size(d, h, ring_size, ring_size)
        mask = child_id(d, h, "mask"); img = child_id(d, mask, "img")
        set_pos(d, mask, 0, 0); set_size(d, mask, hole_img_size, hole_img_size)
        set_pos(d, img, 0, 0); set_size(d, img, hole_img_size, hole_img_size)
        ring = child_id(d, h, "环")
        set_pos(d, ring, 0, 0); set_size(d, ring, SZ[ring_sf][0], SZ[ring_sf][1])
        set_sprite(d, ring, ring_sf, True, 0)
        nm = child_id(d, h, "name")
        set_pos(d, nm, 0, name_y); set_size(d, nm, 210, name_lh + 6)
        set_label(d, nm, fs=name_fs, line_h=name_lh, color=(255, 248, 248, 255), align=1,
                  outline=(8, 4, 6, 230), outline_enabled=True, anchor=(0.5, 0.5))
        # 旧英文/装饰占位节点隐藏
        th = child_id(d, h, "th"); d[th]["_active"] = False

    # 排行中心设计 y = 132+136 = 268
    setup_badge("土豪", "settle_ring_top_gold", 236, 146, (-238, 268 - 282), 282 - 384, 19, 22, 146)
    setup_badge("MVP", "settle_ring_top_mvp", 306, 194, (0, 268 - 250), 250 - 395, 14, 17, 194)
    setup_badge("大鱼", "settle_ring_top_cyan", 238, 148, (238, 268 - 282), 282 - 384, 19, 22, 148)

    # 称号牌（复用 V8称号_* 节点，换成 V10 生成图）
    def setup_plate(holder_name, plate_sf, pos_local):
        p = child_id(d, rank, holder_name)
        w, h = SZ[plate_sf]
        set_pos(d, p, pos_local[0], pos_local[1]); set_size(d, p, w, h)
        set_sprite(d, p, plate_sf, True, 0)
        # 旧称号文字节点隐藏（文字已烘进图）
        for c in d[p].get("_children", []):
            d[c["__id__"]]["_active"] = False
        wg = comp(d, p, "cc.Widget"); 
        if wg is not None: wg["_enabled"] = False

    setup_plate("V8称号_mvp", "settle_plate_mvp", (0, 268 - 361))
    setup_plate("V8称号_th", "settle_plate_th", (-238, 268 - 352))
    setup_plate("V8称号_dy", "settle_plate_dy", (238, 268 - 352))

    # 排队按钮：保留节点/按钮/Spine，默认隐藏（脚本 RefreshQueueButtonVisibility 决定）
    queue = child_id(d, rank, "排队")
    set_pos(d, queue, 85, 268 - 82); set_size(d, queue, 107, 47); d[queue]["_active"] = False

    # ---- 基本 / 扩展：V10 黑玻璃红描边信息栏（三段 + 菱形点）----
    base = child_id(d, root, "基本")
    ext = child_id(d, root, "扩展")
    set_widget_top(d, base, 392, 88, 718)
    set_widget_top(d, ext, 392, 88, 718)
    set_sprite(d, base, "settle_infobar", True, 0)
    d[base]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
    sp_ext = comp(d, ext, "cc.Sprite")
    if sp_ext is not None: sp_ext["_enabled"] = False
    d[ext]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}

    # 三段文字左对齐，x 由设计稿量取的起点决定（本地坐标 = 设计起点 - 28 - 375 + 28? 见 gen: stored=design_left-28）
    INFO_COLOR = (250, 242, 242, 255)
    def setup_info_label(node_id, key, width=230):
        x_local = INFO_LABELS[key] - (375 - 28)  # design_left = stored + 28; local = design_left - 375
        set_anchor(d, node_id, 0, 0.5); set_pos(d, node_id, x_local, 0); set_size(d, node_id, width, 34)
        set_label(d, node_id, fs=25, line_h=30, color=INFO_COLOR, align=0, outline_enabled=False, anchor=(0, 0.5))

    setup_info_label(child_id(d, base, "房间名"), "房间号:—", 230)
    setup_info_label(child_id(d, ext, "底皮"), "底皮:—", 230)
    setup_info_label(child_id(d, ext, "奖池"), "总奖池:—", 230)

    # 基本：时长隐藏（与设计稿一致，脚本仍可写入）；竖线烘进图隐藏
    d[child_id(d, base, "时长")]["_active"] = False
    for nm in ("竖线",):
        for c in d[base]["_children"]:
            ci = c["__id__"]
            if d[ci]["_name"] == nm: d[ci]["_active"] = False
    # 扩展：辅助显示节点隐藏（脚本依赖的总手数/总带入保留节点仅隐藏）
    for c in d[ext]["_children"]:
        ci = c["__id__"]; nm = d[ci]["_name"]
        if ci in (child_id(d, ext, "底皮"), child_id(d, ext, "奖池")): continue
        d[ci]["_active"] = False

    # ---- 表头：V10 红色玻璃渐变 694x64 + 4 列白字 ----
    header = child_id(d, root, "V7结算表头")
    set_widget_top(d, header, 476, 88, 718)
    set_sprite(d, header, "settle_table_header", True, 0)
    d[header]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
    for nm in ("房间名", "时长", "地九王"):
        d[child_id(d, header, nm)]["_active"] = False
    for nm, cx in (("玩家信息", 146), ("带入", 385), ("手数", 528), ("输赢", 638)):
        li = child_id(d, header, nm)
        d[li]["_active"] = True
        set_pos(d, li, cx - 375, 0); set_size(d, li, 160, 40)
        set_label(d, li, fs=29, line_h=34, color=(255, 252, 252, 255), align=1,
                  outline=(90, 4, 12, 200), outline_enabled=True, anchor=(0.5, 0.5))
    for c in d[header]["_children"]:
        ci = c["__id__"]; nm = d[ci]["_name"]
        if nm.startswith("字_") or nm == "竖线":
            d[ci]["_active"] = False

    # ---- 战绩列表：全宽 734 视口（留出卡片外发光），顶部对齐首行 y=570 ----
    lst = child_id(d, root, "战绩列表")
    set_size(d, lst, 734, BASE_ROOT_H - 548 - 180)
    wg = comp(d, lst, "cc.Widget")
    wg["_alignFlags"] = 45; wg["_top"] = 548.0; wg["_bottom"] = 454.0; wg["_left"] = 8.0; wg["_right"] = 8.0
    set_pos(d, lst, 0, BASE_ROOT_H / 2.0 - 548 - (BASE_ROOT_H - 548 - 180) / 2.0)
    view = child_id(d, lst, "view")
    content = child_id(d, view, "content")
    set_size(d, content, 734, 562)
    set_pos(d, content, 0, (BASE_ROOT_H - 548 - 180) / 2.0)
    lay = comp(d, content, "cc.Layout")
    lay["_N$layoutType"] = 2; lay["_resize"] = 1
    lay["_N$paddingLeft"] = 20; lay["_N$paddingRight"] = 20
    lay["_N$paddingTop"] = 22; lay["_N$paddingBottom"] = 22
    lay["_N$spacingY"] = 12; lay["_N$spacingX"] = 0
    lay["_N$verticalDirection"] = 1; lay["_N$horizontalDirection"] = 0
    lay["_layoutSize"] = {"__type__": "cc.Size", "width": 734, "height": 562}

    # ---- 底部装饰线（新增，置于战绩列表之后/关闭按钮之前）----
    btn = child_id(d, root, "关闭")
    deco = make_node(d, root, root, "V10底装饰线", 750, 20, "settle_deco", pos=(0, 8 + 10 - BASE_ROOT_H / 2.0), active=False)
    # 添加 Widget bottom 锚定：设计 y=1362..1382 -> 距底 1624-1382=242
    wg_d = {"__type__": "cc.Widget", "_name": "", "_objFlags": 0, "node": {"__id__": deco}, "_enabled": True, "alignMode": 1,
            "_target": None, "_alignFlags": 20, "_left": 0, "_right": 0, "_top": 0, "_bottom": 8.0,
            "_verticalCenter": 0, "_horizontalCenter": 0, "_isAbsLeft": True, "_isAbsRight": True, "_isAbsTop": True,
            "_isAbsBottom": True, "_isAbsHorizontalCenter": True, "_isAbsVerticalCenter": True, "_originalWidth": 0,
            "_originalHeight": 0, "_id": ""}
    d.append(wg_d); d[deco]["_components"].append({"__id__": len(d) - 1})

    # ---- 返回大厅：430x108 红色渐变胶囊（含外发光/文字），Widget bottom 锚定 ----
    # 节点 470x148，中心设计 (375,1250) -> 距底 1624-(1250+74)=300
    set_size(d, btn, SZ["settle_btn_return"][0], SZ["settle_btn_return"][1])
    set_sprite(d, btn, "settle_btn_return", True, 0)
    d[btn]["_color"] = {"__type__": "cc.Color", "r": 255, "g": 255, "b": 255, "a": 255}
    wg = comp(d, btn, "cc.Widget")
    wg["_alignFlags"] = 20; wg["_bottom"] = 20.0; wg["_top"] = 0; wg["_left"] = 0; wg["_right"] = 0
    set_pos(d, btn, 0, 20 + SZ["settle_btn_return"][1] / 2.0 - BASE_ROOT_H / 2.0)
    for c in d[btn].get("_children", []):
        d[c["__id__"]]["_active"] = False

    # 子节点顺序：把 V10底装饰线 放到 关闭 前（品牌回归：牌局回顾保持最后/最上层）
    kids = [c["__id__"] for c in d[root]["_children"]]
    kids = [k for k in kids if k != deco]
    kids.insert(kids.index(btn), deco)
    reorder_children(d, root, kids)

    json.dump(d, open(PANEL_PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("patched", PANEL_PREFAB, "objs", len(d))


else:
    print("panelRecordInfo already patched, skip")

# ============================================================
# 战绩玩家对象.prefab
# ============================================================
r = json.load(open(ROW_PREFAB, encoding="utf-8"))
rn = 1
set_size(r, rn, 694, 94)
# 根 Widget 关闭（避免拉伸行宽），旧根 Sprite 关闭（背景改由 底_1..3/底_普通 承担）
for c in r[rn].get("_components", []) or []:
    co = r[c["__id__"]]
    if co["__type__"] == "cc.Widget": co["_enabled"] = False
    if co["__type__"] == "cc.Sprite": co["_enabled"] = False

old_normal = child_id(r, rn, "底_普通")
for nm, sf in (("底_1", "settle_row_1"), ("底_2", "settle_row_2"), ("底_3", "settle_row_3")):
    ni = make_node(r, rn, rn, nm, 734, 134, sf, pos=(0, 0), active=False)
    # append now; reorder later
# 底_普通 -> V10 普通卡
set_size(r, old_normal, 734, 134); set_pos(r, old_normal, 0, 0)
set_sprite(r, old_normal, "settle_row_n", True, 0)
r[old_normal]["_active"] = True

# 竖线/皇冠/line 全部隐藏
for c in r[rn]["_children"]:
    ci = c["__id__"]; nm = r[ci]["_name"]
    if nm in ("竖线", "皇冠", "line", "txt"):
        r[ci]["_active"] = False

# 头像：细环 + 小头像（mask/img 58），四套环切换
av = child_id(r, rn, "头像")
set_pos(r, av, 64 - 375, 0); set_size(r, av, 104, 104)
set_sprite(r, av, "settle_ring_row_mvp", False, 0)
mask = child_id(r, av, "mask"); img = child_id(r, mask, "img")
set_pos(r, mask, 0, 0); set_size(r, mask, 58, 58)
set_pos(r, img, 0, 0); set_size(r, img, 58, 58)
ring_defs = [("环_1", "settle_ring_row_mvp", False), ("环_2", "settle_ring_row_cyan", False),
             ("环_3", "settle_ring_row_bronze", False), ("环_普通", "settle_ring_row_gold", True)]
for nm, sf, act in ring_defs:
    make_node(r, rn, av, nm, SZ[sf][0], SZ[sf][1], sf, pos=(0, 0), active=act)

# 文本
nm = child_id(r, rn, "名字"); set_pos(r, nm, -265, 16); set_size(r, nm, 200, 36)
set_label(r, nm, fs=30, line_h=34, color=(255, 253, 253, 255), align=0, outline=(0, 0, 0, 180), outline_enabled=True, anchor=(0, 0.5))
idn = child_id(r, rn, "id"); set_pos(r, idn, -265, -17); set_size(r, idn, 200, 24)
set_label(r, idn, fs=19, line_h=22, color=(166, 140, 152, 255), align=0, outline=(0, 0, 0, 120), outline_enabled=True, anchor=(0, 0.5))
for nm_, x_, fs_ in (("带入", 10, 29), ("手数", 153, 29)):
    li = child_id(r, rn, nm_); set_pos(r, li, x_, 0); set_size(r, li, 140, 40)
    set_label(r, li, fs=fs_, line_h=34, color=(250, 244, 245, 255), align=1, outline=(0, 0, 0, 150), outline_enabled=True, anchor=(0.5, 0.5))
sc = child_id(r, rn, "输赢"); set_pos(r, sc, 263, -1); set_size(r, sc, 170, 46)
set_label(r, sc, fs=35, line_h=40, color=(255, 128, 124, 255), align=1, outline=(0, 0, 0, 130), outline_enabled=True, anchor=(0.5, 0.5))
pn = child_id(r, rn, "惩罚"); set_pos(r, pn, 10, -23); set_size(r, pn, 260, 22); r[pn]["_active"] = False
set_label(r, pn, fs=16.5, line_h=20, color=(150, 238, 255, 255), align=1, outline=(0, 0, 0, 170), outline_enabled=True, anchor=(0.5, 0.5))

# 子节点顺序：底_1,底_2,底_3,底_普通 + 其余保持原序
kids = [c["__id__"] for c in r[rn]["_children"]]
bg_names = ["底_1", "底_2", "底_3", "底_普通"]
bgs = [path_id(r, rn, n) for n in bg_names]
rest = [k for k in kids if k not in bgs]
reorder_children(r, rn, bgs + rest)

json.dump(r, open(ROW_PREFAB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("patched", ROW_PREFAB, "objs", len(r))
