# -*- coding: utf-8 -*-
"""把牌局回顾 V10 切图/布局写入 回顾对象2.prefab、回顾对象.prefab 与 panelRecordInfo.prefab 的 牌局回顾 子树。保持可重复执行。"""
import os, json, copy, uuid, random

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
IDS = json.load(open(os.path.join(SRC, "review_ids.json"), encoding="utf-8"))["ids"]
SETTLE = json.load(open(os.path.join(SRC, "settle_ids.json"), encoding="utf-8"))["ids"]


def sf(name):
    return {"__uuid__": IDS[name]["sf"]}


def settle_sf(name):
    return {"__uuid__": SETTLE[name]["sf"]}


def col(r, g, b, a=255):
    return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}


def vec2(x, y):
    return {"__type__": "cc.Vec2", "x": x, "y": y}


def sz(w, h):
    return {"__type__": "cc.Size", "width": w, "height": h}


def trs(x, y, sx=1, sy=1):
    return {"__type__": "TypedArray", "ctor": "Float64Array", "array": [x, y, 0, 0, 0, 0, sx, sy, 1, 1]}


def fid():
    chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ+="
    return "".join(random.choice(chars) for _ in range(22))


def find_node(d, idx, name):
    n = d[idx]
    for c in n.get("_children") or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


def find_comp(d, idx, typ):
    n = d[idx]
    for c in n.get("_components") or []:
        ci = c["__id__"]
        if d[ci].get("__type__") == typ:
            return ci
    return None


def set_pos(d, idx, x, y):
    d[idx]["_trs"]["array"][0] = x
    d[idx]["_trs"]["array"][1] = y


def set_size(d, idx, w, h):
    d[idx]["_contentSize"] = sz(w, h)


def set_label(d, idx, size=None, line=None, color=None, text=None, halign=None, valign=None, overflow=None):
    ci = find_comp(d, idx, "cc.Label")
    if ci is None:
        return
    c = d[ci]
    if size is not None:
        c["_fontSize"] = size
    if line is not None:
        c["_lineHeight"] = line
    if color is not None:
        c["_color"] = col(*color)
        n = d[idx]
        # node color is used by renderer in 2.4 for Label? label _color used in 2.x
        n["_color"] = col(*color)
    if text is not None:
        c["string"] = text
    if halign is not None:
        c["_N$horizontalAlign"] = halign
    if valign is not None:
        c["_N$verticalAlign"] = valign
    if overflow is not None:
        c["_N$overflow"] = overflow


def set_outline(d, idx, color=(44, 10, 14), width=1):
    ci = find_comp(d, idx, "cc.LabelOutline")
    if ci is not None:
        d[ci]["_color"] = col(*color)
        d[ci]["_width"] = width


def set_widget(d, idx, flags=None, left=None, right=None, top=None, bottom=None, ow=None, oh=None, enabled=True):
    ci = find_comp(d, idx, "cc.Widget")
    if ci is None:
        return
    c = d[ci]
    c["_enabled"] = enabled
    if flags is not None:
        c["_alignFlags"] = flags
    for k, v in (("_left", left), ("_right", right), ("_top", top), ("_bottom", bottom)):
        if v is not None:
            c[k] = v
    if ow is not None:
        c["_originalWidth"] = ow
    if oh is not None:
        c["_originalHeight"] = oh


def add_obj(d, obj):
    d.append(obj)
    return len(d) - 1


def add_prefab_info(d, root=1):
    return add_obj(d, {"__type__": "cc.PrefabInfo", "root": {"__id__": root}, "asset": {"__id__": 0},
                       "fileId": fid(), "sync": False})


def new_node(d, name, parent, x, y, w, h, active=True, root=1):
    pi = add_prefab_info(d, root)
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
    set_pos(d, idx, x, y); set_size(d, idx, w, h); d[idx]["_active"] = active
    # 重设 prefab info 的 root 不变
    return idx


def add_comp(d, node_idx, typ, template_idx, patch=None):
    ci = find_comp(d, node_idx, typ)
    if ci is None:
        obj = copy.deepcopy(d[template_idx])
        obj["node"] = {"__id__": node_idx}
        obj["_id"] = ""
        ci = add_obj(d, obj)
        d[node_idx]["_components"].append({"__id__": ci})
    if patch:
        for k, v in patch.items():
            d[ci][k] = v
    return ci


def add_sprite(d, node_idx, frame, size_mode=0, typ=0):
    tmpl = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Sprite")
    ci = add_comp(d, node_idx, "cc.Sprite", tmpl)
    c = d[ci]
    c["_enabled"] = True
    c["_spriteFrame"] = frame
    c["_type"] = typ
    c["_sizeMode"] = size_mode
    c["_fillType"] = 0
    c["_fillStart"] = 0
    c["_fillRange"] = 0
    c["_isTrimmedMode"] = True
    c["_atlas"] = None
    c["_srcBlendFactor"] = 770
    c["_dstBlendFactor"] = 771
    return ci


def add_widget(d, node_idx, tmpl_idx, flags, left=0, right=0, top=0, bottom=0, w=0, h=0, enabled=True):
    ci = add_comp(d, node_idx, "cc.Widget", tmpl_idx)
    c = d[ci]
    c["node"] = {"__id__": node_idx}
    c["_enabled"] = enabled
    c["alignMode"] = 1
    c["_target"] = None
    c["_alignFlags"] = flags
    c["_left"] = left; c["_right"] = right; c["_top"] = top; c["_bottom"] = bottom
    c["_verticalCenter"] = 0; c["_horizontalCenter"] = 0
    c["_isAbsLeft"] = True; c["_isAbsRight"] = True; c["_isAbsTop"] = True; c["_isAbsBottom"] = True
    c["_isAbsHorizontalCenter"] = True; c["_isAbsVerticalCenter"] = True
    c["_originalWidth"] = w; c["_originalHeight"] = h
    return ci


# ====================== 1. row prefabs ======================
def patch_row(path, is_game):
    with open(path, encoding="utf-8") as fp:
        d = json.load(fp)
    root = 1
    # 原始 node 索引
    head = find_node(d, root, "head"); img = find_node(d, head, "img")
    ring0 = find_node(d, root, "V7头像框")
    name_i = find_node(d, root, "name"); id_i = find_node(d, root, "id")
    zhuang = find_node(d, root, "庄"); state = find_node(d, root, "state")
    hand = find_node(d, root, "手牌")
    g1 = find_node(d, hand, "牌组1"); g2 = find_node(d, hand, "牌组2")
    type1 = find_node(d, hand, "牌型1"); type2 = find_node(d, hand, "牌型2")
    score = find_node(d, root, "score"); sanhua = find_node(d, root, "三花")
    lst = find_node(d, root, "list"); l1 = find_node(d, lst, "1"); l2 = find_node(d, lst, "2"); l3 = find_node(d, lst, "3")
    oldline = find_node(d, root, "line")
    # —— 根节点 ——
    set_size(d, root, 710, 256)
    d[root]["_anchorPoint"] = vec2(0.5, 0.5)
    # 根节点自身旧 Sprite 关闭（改由背景子节点绘制）
    ri_sprite = find_comp(d, root, "cc.Sprite")
    if ri_sprite is not None:
        d[ri_sprite]["_enabled"] = False
    set_widget(d, root, flags=40, left=0, right=0, top=0, bottom=0, ow=710, oh=256, enabled=True)
    # 背景节点（插到最前面）
    bg_d = ensure_child(d, root, "底_庄", 0, 0, 742, 288, True)
    add_sprite(d, bg_d, sf("review_row_dealer"))
    bg_o = ensure_child(d, root, "底_开牌", 0, 0, 742, 288, False)
    add_sprite(d, bg_o, sf("review_row_open"))
    bg_x = ensure_child(d, root, "底_弃牌", 0, 0, 742, 288, False)
    add_sprite(d, bg_x, sf("review_row_discard"))
    kids = [c["__id__"] for c in d[root]["_children"]]
    ordered = [bg_d, bg_o, bg_x] + [k for k in kids if k not in (bg_d, bg_o, bg_x)]
    d[root]["_children"] = [{"__id__": k} for k in ordered]

    # —— 头像 ——
    set_pos(d, head, -273, 34); set_size(d, head, 102, 102)
    d[head]["_anchorPoint"] = vec2(0.5, 0.5)
    mask = find_comp(d, head, "cc.Mask")
    if mask is not None:
        d[mask]["_type"] = 1  # ELLIPSE
        d[mask]["_segments"] = 48
        d[mask]["_enabled"] = True
    set_pos(d, img, 0, 0); set_size(d, img, 102, 102)
    # —— 头像环 ——
    set_pos(d, ring0, -273, 34); set_size(d, ring0, 126, 126)
    sp = find_comp(d, ring0, "cc.Sprite")
    d[sp]["_spriteFrame"] = sf("review_ring_dealer"); d[sp]["_sizeMode"] = 0; d[sp]["_enabled"] = True
    w = find_comp(d, ring0, "cc.Widget")
    if w is not None:
        d[w]["_enabled"] = False
    ring_open = ensure_child(d, root, "环_开牌", -273, 34, 126, 126, False)
    add_sprite(d, ring_open, sf("review_ring_open"))
    ring_dis = ensure_child(d, root, "环_弃牌", -273, 34, 126, 126, False)
    add_sprite(d, ring_dis, sf("review_ring_discard"))
    # 环在头像上方：确保顺序 head < 环
    kids = [c["__id__"] for c in d[root]["_children"]]
    def move_after(seq, node, after):
        if node in seq and after in seq and seq.index(node) < seq.index(after):
            seq.remove(node); seq.insert(seq.index(after) + 1, node)
    move_after(kids, ring0, head); move_after(kids, ring_open, ring0); move_after(kids, ring_dis, ring_open)
    d[root]["_children"] = [{"__id__": k} for k in kids]
    # —— 文字 ——
    set_pos(d, name_i, -273, -80); set_size(d, name_i, 150, 34)
    set_label(d, name_i, size=24, line=28, color=(255, 247, 242), overflow=2, halign=1, valign=1)
    set_outline(d, name_i, (34, 8, 12), 1)
    set_pos(d, id_i, -273, -116); set_size(d, id_i, 160, 22)
    set_label(d, id_i, size=18, line=22, color=(200, 180, 174))
    # 庄印
    set_pos(d, zhuang, -309, 70); set_size(d, zhuang, 38, 38)
    zs = find_comp(d, zhuang, "cc.Sprite"); d[zs]["_spriteFrame"] = sf("review_dealer_seal"); d[zs]["_sizeMode"] = 0
    d[zhuang]["_active"] = True
    # 状态徽标
    set_pos(d, state, -273, -38); set_size(d, state, 82, 30)
    ss = find_comp(d, state, "cc.Sprite")
    if ss is not None:
        d[ss]["_enabled"] = False
    d[state]["_active"] = True
    for cname, frame, act in (("state_open", "review_badge_open", True),
                              ("state_discard", "review_badge_discard", False),
                              ("state_rest", "review_badge_rest", False)):
        ci = ensure_child(d, state, cname, 0, 0, 82, 30, act)
        add_sprite(d, ci, sf(frame))
    # 手牌区
    set_pos(d, hand, 0, 0); set_size(d, hand, 540, 150)
    hl = find_comp(d, hand, "cc.Layout")
    if hl is not None:
        d[hl]["_enabled"] = False
    for gi, gnode in ((1, g1), (2, g2)):
        set_pos(d, gnode, -85 if gi == 1 else 123, 0); set_size(d, gnode, 188, 150)
        gl = find_comp(d, gnode, "cc.Layout")
        if gl is not None:
            d[gl]["_enabled"] = False
        cards = [c["__id__"] for c in d[gnode]["_children"]]
        for ci, card in enumerate(cards[:2]):
            set_pos(d, card, -47 if ci == 0 else 47, -1); set_size(d, card, 86, 114)
            # 卡容器本身不需要 Widget
            cw = find_comp(d, card, "cc.Widget")
            if cw is not None:
                d[cw]["_enabled"] = False
            for cn in ("BK1", "BK0", "line"):
                ch = find_node(d, card, cn)
                if ch is None:
                    continue
                csp = find_comp(d, ch, "cc.Sprite")
                chw = find_comp(d, ch, "cc.Widget")
                if chw is not None:
                    d[chw]["_enabled"] = False
                if cn == "BK1":
                    set_pos(d, ch, 0, 0); set_size(d, ch, 86, 114)
                    if csp is not None:
                        d[csp]["_spriteFrame"] = sf("review_card_back"); d[csp]["_sizeMode"] = 0; d[csp]["_enabled"] = True
                elif cn == "BK0":
                    set_pos(d, ch, 0, 0); set_size(d, ch, 86, 114)
                    if csp is not None:
                        d[csp]["_sizeMode"] = 0; d[csp]["_enabled"] = True
                elif cn == "line":
                    set_pos(d, ch, 0, -71); set_size(d, ch, 42, 5)
                    d[ch]["_anchorPoint"] = vec2(0.5, 0.5)
                    if csp is not None:
                        d[csp]["_color"] = col(248, 214, 72, 255); d[csp]["_sizeMode"] = 0
                    d[ch]["_active"] = False
    # 牌型
    for ti, xx in ((type1, -85), (type2, 123)):
        set_pos(d, ti, xx, 90); set_size(d, ti, 190, 36)
        set_label(d, ti, size=26, line=30, color=(255, 248, 240), halign=1, valign=1)
        set_outline(d, ti, (36, 8, 12), 1)
    # 分数
    set_pos(d, score, 280, 22); set_size(d, score, 146, 56)
    set_label(d, score, size=46, line=52, color=(255, 216, 128), halign=1, valign=1)
    d[score]["_active"] = True
    # 三花
    set_pos(d, sanhua, 19, 90); set_size(d, sanhua, 190, 36)
    set_label(d, sanhua, size=26, line=30, color=(255, 214, 140), halign=1, valign=1)
    set_outline(d, sanhua, (36, 8, 12), 1)
    # 右侧列表
    set_pos(d, lst, 280, 0); set_size(d, lst, 156, 174)
    ll = find_comp(d, lst, "cc.Layout")
    if ll is not None:
        d[ll]["_enabled"] = False
    set_pos(d, l1, 0, 78); set_size(d, l1, 156, 26)
    set_label(d, l1, size=19, line=24, color=(255, 214, 150), halign=1, valign=1)
    set_outline(d, l1, (34, 8, 12), 1)
    d[l1]["_active"] = True
    set_pos(d, l2, 0, 0); set_size(d, l2, 140, 40)
    d[l2]["_active"] = False
    set_pos(d, l3, 0, -46); set_size(d, l3, 156, 30)
    set_label(d, l3, size=23, line=28, color=(242, 224, 214), text="下注:0", halign=1, valign=1)
    set_outline(d, l3, (30, 8, 12), 1)
    # 旧分隔线隐藏
    d[oldline]["_active"] = False

    with open(path, "w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False, indent=2)
    print("patched row", path)


# ====================== 2. panelRecordInfo.prefab ======================
def patch_record():
    path = os.path.join(ROOT, "assets/resources/UI/panelRecordInfo.prefab")
    with open(path, encoding="utf-8") as fp:
        d = json.load(fp)
    root_panel = 1
    review = find_node(d, root_panel, "牌局回顾")
    assert review is not None
    # 根透明，旧 Sprite 关闭
    rs = find_comp(d, review, "cc.Sprite")
    if rs is not None:
        d[rs]["_enabled"] = False
    # 背景
    bg = find_node(d, review, "V7回顾长背景")
    bs = find_comp(d, bg, "cc.Sprite"); d[bs]["_spriteFrame"] = settle_sf("settle_bg"); d[bs]["_sizeMode"] = 0
    set_size(d, bg, 750, 1334); set_pos(d, bg, 0, 0); d[bg]["_anchorPoint"] = vec2(0.5, 0.5)
    set_widget(d, bg, 45, 0, 0, 0, 0, 750, 1334, True)
    # title
    title = find_node(d, review, "title")
    set_size(d, title, 750, 130); set_pos(d, title, 0, 602); d[title]["_anchorPoint"] = vec2(0.5, 0.5)
    ts = find_comp(d, title, "cc.Sprite"); d[ts]["_spriteFrame"] = sf("review_title_bg"); d[ts]["_sizeMode"] = 0
    set_widget(d, title, 41, 0, 0, 0, None, 750, 130, True)
    tline = find_node(d, title, "line")
    if tline is not None: d[tline]["_active"] = False
    # 标题文字
    tlabel = find_node(d, title, "V8标题文字")
    set_pos(d, tlabel, -167, -15); set_size(d, tlabel, 240, 60)
    set_label(d, tlabel, size=48, line=56, color=(255, 250, 250), halign=1, valign=1, overflow=2, text="牌局回顾")
    set_outline(d, tlabel, (88, 8, 16), 2)
    # 返回按钮
    back = find_node(d, title, "关闭上上层")
    set_pos(d, back, -311, -19); set_size(d, back, 84, 84); d[back]["_anchorPoint"] = vec2(0.5, 0.5)
    bsp = find_comp(d, back, "cc.Sprite"); d[bsp]["_spriteFrame"] = sf("review_back_btn"); d[bsp]["_sizeMode"] = 0
    bw = find_comp(d, back, "cc.Widget")
    if bw is not None: d[bw]["_enabled"] = False
    bchild = find_node(d, back, "关闭")
    if bchild is not None: d[bchild]["_active"] = False
    # 地九王
    djw = find_node(d, title, "地九王")
    set_pos(d, djw, 280, -19); set_size(d, djw, 96, 34)
    dsp = find_comp(d, djw, "cc.Sprite"); d[dsp]["_spriteFrame"] = sf("review_mode_tag"); d[dsp]["_sizeMode"] = 0
    dw = find_comp(d, djw, "cc.Widget")
    if dw is not None: d[dw]["_enabled"] = False
    # 平台
    plat = find_node(d, title, "平台")
    set_pos(d, plat, 95, -19); set_size(d, plat, 260, 30)
    set_label(d, plat, size=20, line=24, color=(255, 222, 184), halign=1, valign=1, text="")
    set_outline(d, plat, (40, 8, 12), 1)
    pw = find_comp(d, plat, "cc.Widget")
    if pw is not None: d[pw]["_enabled"] = False
    # 奖池/芒池
    jp_t = find_node(d, title, "奖池标题")
    set_pos(d, jp_t, -29, -121); set_size(d, jp_t, 64, 34)
    set_label(d, jp_t, size=24, line=28, color=(242, 226, 222), halign=1, valign=1, text="奖池")
    set_outline(d, jp_t, (34, 8, 12), 1)
    for nm in ("奖池标题",):
        w0 = find_comp(d, find_node(d, title, nm), "cc.Widget")
        if w0 is not None: d[w0]["_enabled"] = False
    jp = find_node(d, title, "奖池")
    set_pos(d, jp, 33, -121); set_size(d, jp, 80, 40)
    set_label(d, jp, size=32, line=36, color=(255, 224, 146), halign=1, valign=1, text="0")
    set_outline(d, jp, (52, 12, 12), 1)
    jw = find_comp(d, jp, "cc.Widget")
    if jw is not None: d[jw]["_enabled"] = False
    mp = find_node(d, title, "芒池")
    set_pos(d, mp, 246, -121); set_size(d, mp, 110, 40)
    set_label(d, mp, size=32, line=36, color=(255, 224, 190), halign=1, valign=1, text="")
    set_outline(d, mp, (34, 8, 12), 1)
    mw = find_comp(d, mp, "cc.Widget")
    if mw is not None: d[mw]["_enabled"] = False
    d[mp]["_active"] = False
    # 芒果静态标签（动态值放在 芒池 节点）
    mt = ensure_child(d, title, "芒果标题", 199, -121, 64, 34, False)
    if find_comp(d, mt, "cc.Label") is None:
        add_comp(d, mt, "cc.Label", find_comp(d, jp_t, "cc.Label"))
    set_label(d, mt, size=24, line=28, color=(242, 226, 222), halign=1, valign=1, text="芒果")
    if find_comp(d, mt, "cc.LabelOutline") is None:
        add_comp(d, mt, "cc.LabelOutline", find_comp(d, jp_t, "cc.LabelOutline"))
    set_outline(d, mt, (34, 8, 12), 1)
    # 图例隐藏
    for nm in ("图例1", "图例2", "战局详情"):
        n = find_node(d, title, nm)
        if n is not None: d[n]["_active"] = False
    # 信息条
    ib = ensure_child(d, review, "信息条", 0, 481, 702, 84, True)
    add_sprite(d, ib, sf("review_infobar"))
    add_widget(d, ib, find_comp(d, bg, "cc.Widget"), 41, 24, 24, 144, 0, 702, 84, True)
    # 列表区域
    lst = find_node(d, review, "回顾列表")
    set_size(d, lst, 710, 778); set_pos(d, lst, 0, 30)
    set_widget(d, lst, 45, 20, 20, 248, 308, 710, 778, True)
    ls = find_comp(d, lst, "cc.Sprite")
    if ls is not None: d[ls]["_enabled"] = False
    view = find_node(d, lst, "view")
    set_size(d, view, 710, 778); set_pos(d, view, 0, 0)
    set_widget(d, view, 45, 0, 0, 0, 0, 710, 778, True)
    content = find_node(d, view, "content")
    set_size(d, content, 710, 110); set_pos(d, content, 0, 389); d[content]["_anchorPoint"] = vec2(0.5, 1)
    set_widget(d, content, 41, 0, 0, 0, None, 710, 110, True)
    cl = find_comp(d, content, "cc.Layout")
    if cl is not None:
        d[cl]["_enabled"] = True
        d[cl]["_resize"] = 1
        d[cl]["_N$layoutType"] = 2
        d[cl]["_N$paddingLeft"] = 0; d[cl]["_N$paddingRight"] = 0
        d[cl]["_N$paddingTop"] = 0; d[cl]["_N$paddingBottom"] = 0
        d[cl]["_N$spacingY"] = 14
        d[cl]["_N$verticalDirection"] = 1
        d[cl]["_N$horizontalDirection"] = 0
        d[cl]["_layoutSize"] = sz(710, 110)
    # 操作 tabs
    ops = find_node(d, review, "操作")
    set_size(d, ops, 620, 78); set_pos(d, ops, 0, -422)
    set_widget(d, ops, 4, 0, 0, 0, 206, 620, 78, True)
    ol = find_comp(d, ops, "cc.Layout")
    if ol is not None: d[ol]["_enabled"] = False
    for nm, xx, bgf, onf, on in (("牌局回顾", -157, "review_tab_bg_huigu", "review_tab_on_huigu", True),
                                 ("文字牌谱", 157, "review_tab_bg_paipu", "review_tab_on_paipu", False)):
        tg = find_node(d, ops, nm)
        set_pos(d, tg, xx, 0); set_size(d, tg, 300, 78)
        bgc = find_node(d, tg, "Background")
        set_size(d, bgc, 300, 78); set_pos(d, bgc, 0, 0)
        bgs = find_comp(d, bgc, "cc.Sprite"); d[bgs]["_spriteFrame"] = sf(bgf); d[bgs]["_sizeMode"] = 0
        ck = find_node(d, tg, "checkmark")
        set_size(d, ck, 300, 78); set_pos(d, ck, 0, 0)
        cks = find_comp(d, ck, "cc.Sprite"); d[cks]["_spriteFrame"] = sf(onf); d[cks]["_sizeMode"] = 0
        d[ck]["_active"] = on
    # 分页
    pg = find_node(d, review, "分页")
    set_size(d, pg, 710, 92); set_pos(d, pg, 0, -555)
    set_widget(d, pg, 44, 20, 20, 0, 68, 710, 92, True)
    pgs = find_comp(d, pg, "cc.Sprite")
    if pgs is not None: d[pgs]["_enabled"] = False
    pgl = find_comp(d, pg, "cc.Layout")
    if pgl is not None: d[pgl]["_enabled"] = False
    for nm, xx, frame in (("首页", -297, "review_pg_first"), ("上一页", -187, "review_pg_prev"),
                          ("下一页", 187, "review_pg_next"), ("尾页", 297, "review_pg_last")):
        bn = find_node(d, pg, nm)
        set_pos(d, bn, xx, 0); set_size(d, bn, 82, 82)
        bs2 = find_comp(d, bn, "cc.Sprite"); d[bs2]["_spriteFrame"] = sf(frame); d[bs2]["_sizeMode"] = 0
        for ch in d[bn].get("_children") or []:
            d[ch["__id__"]]["_active"] = False
    pill = find_node(d, pg, "V8页码底框")
    set_pos(d, pill, 0, 0); set_size(d, pill, 286, 72)
    ps = find_comp(d, pill, "cc.Sprite"); d[ps]["_spriteFrame"] = sf("review_page_pill"); d[ps]["_sizeMode"] = 0
    pw2 = find_comp(d, pill, "cc.Widget")
    if pw2 is not None: d[pw2]["_enabled"] = False
    pnum = find_node(d, pg, "页码")
    set_pos(d, pnum, 0, -1); set_size(d, pnum, 250, 52)
    set_label(d, pnum, size=30, line=34, color=(255, 236, 208), halign=1, valign=1, text="1 / 2")
    set_outline(d, pnum, (36, 8, 12), 1)
    # 隐藏翻牌
    flip = find_node(d, review, "翻牌")
    if flip is not None: d[flip]["_active"] = False
    # 资源节点（固定 V10 牌背）
    res = ensure_child(d, review, "V10资源", 0, 0, 1, 1, False)
    backnode = ensure_child(d, res, "牌背", 0, 0, 86, 114, True)
    add_sprite(d, backnode, sf("review_card_back"))
    # 根 children 顺序：bg, title, 信息条, 回顾列表, 文字牌谱, 操作, 分页, V10资源, 其他
    kids = [c["__id__"] for c in d[review]["_children"]]
    keep = [bg, ib, title, lst]
    txt = find_node(d, review, "文字牌谱")
    tail_names = []
    # 保留其余非 keep 节点的相对顺序，但把 翻牌 放最后
    rest = [k for k in kids if k not in keep]
    rest.sort(key=lambda k: 1 if d[k].get("_name") == "翻牌" else 0)
    d[review]["_children"] = [{"__id__": k} for k in keep + rest]
    with open(path, "w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False, indent=2)
    print("patched", path, "review idx", review)



def ensure_widget(d, idx, flags=None, left=None, right=None, top=None, bottom=None, ow=None, oh=None, enabled=True):
    if find_comp(d, idx, "cc.Widget") is None:
        tmpl = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Widget")
        add_comp(d, idx, "cc.Widget", tmpl)
    set_widget(d, idx, flags, left, right, top, bottom, ow, oh, enabled)


def ensure_sprite(d, idx, frame, size_mode=0):
    return add_sprite(d, idx, frame, size_mode)


def ensure_label(d, idx, text, size, line, color, halign=1, valign=1, overflow=2, outline=(34, 8, 12), ow=1):
    if find_comp(d, idx, "cc.Label") is None:
        tmpl = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Label")
        add_comp(d, idx, "cc.Label", tmpl)
    set_label(d, idx, size=size, line=line, color=color, text=text, halign=halign, valign=valign, overflow=overflow)
    if outline is not None:
        if find_comp(d, idx, "cc.LabelOutline") is None:
            tmpl = next(i for i, o in enumerate(d) if o.get("__type__") == "cc.LabelOutline")
            add_comp(d, idx, "cc.LabelOutline", tmpl)
        set_outline(d, idx, outline, ow)


def patch_gameview():
    path = os.path.join(ROOT, "assets/resources/UI/panelGameView.prefab")
    with open(path, encoding="utf-8") as fp:
        d = json.load(fp)
    root_panel = 1
    review = None
    for i, o in enumerate(d):
        if o.get("__type__") == "cc.Node" and o.get("_name") == "牌局回顾" and find_node(d, i, "BG2") is not None:
            review = i; break
    assert review is not None
    set_size(d, review, 750, 1334)
    d[review]["_anchorPoint"] = vec2(0.5, 0.5)
    set_widget(d, review, 45, 0, 0, 0, 0, 750, 1334, True)

    # 全屏 V10 背景：复用 BG2（OnReviewTouch 仍引用它；不再作为右侧抽屉）
    bg2 = find_node(d, review, "BG2")
    set_pos(d, bg2, 0, 0); set_size(d, bg2, 750, 1334); d[bg2]["_anchorPoint"] = vec2(0.5, 0.5)
    ensure_widget(d, bg2, 45, 0, 0, 0, 0, 750, 1334, True)
    bs = find_comp(d, bg2, "cc.Sprite"); d[bs]["_spriteFrame"] = settle_sf("settle_bg"); d[bs]["_sizeMode"] = 0; d[bs]["_enabled"] = True

    mask = find_node(d, review, "V8遮罩")
    if mask is not None:
        d[mask]["_active"] = False

    # 标题条（复用原 label 节点：Sprite=标题背景，旧 Label 关闭，新增 V10 标题文字）
    title = find_node(d, review, "label")
    set_size(d, title, 750, 130); set_pos(d, title, 0, 602); d[title]["_anchorPoint"] = vec2(0.5, 0.5)
    ensure_sprite(d, title, sf("review_title_bg"), 0)
    tl = find_comp(d, title, "cc.Label")
    if tl is not None: d[tl]["_enabled"] = False
    ensure_widget(d, title, 41, 0, 0, 0, None, 750, 130, True)
    old_title_child = find_node(d, title, "牌局回顾")
    if old_title_child is not None: d[old_title_child]["_active"] = False
    v10title = ensure_child(d, title, "V10标题", -167, -15, 240, 60, True)
    ensure_label(d, v10title, "牌局回顾", 48, 56, (255, 250, 250), outline=(88, 8, 16), ow=2)

    # 返回按钮（复用 关闭上层）
    back = find_node(d, review, "关闭上层")
    set_size(d, back, 84, 84); set_pos(d, back, -311, 583); d[back]["_anchorPoint"] = vec2(0.5, 0.5)
    ensure_sprite(d, back, sf("review_back_btn"), 0)
    ensure_widget(d, back, 9, 22, 0, 42, 0, 84, 84, True)

    # 地方标签
    place = find_node(d, review, "地方")
    set_size(d, place, 96, 34); set_pos(d, place, 280, 602)
    ensure_sprite(d, place, sf("review_mode_tag"), 0)
    ensure_widget(d, place, 9, 310, 0, 30, 0, 96, 34, True)
    d[place]["_active"] = False

    # 信息条（新增） + 奖池/芒果
    ib = ensure_child(d, review, "信息条", 0, 481, 702, 84, True)
    ensure_sprite(d, ib, sf("review_infobar"), 0)
    ensure_widget(d, ib, 41, 24, 24, 144, 0, 702, 84, True)

    award_t = find_node(d, review, "奖池 copy")
    set_size(d, award_t, 64, 34); set_pos(d, award_t, -29, 484)
    ensure_label(d, award_t, "奖池", 24, 28, (242, 226, 222))
    ensure_widget(d, award_t, 9, 314, 0, 166, 0, 64, 34, True)
    d[award_t]["_active"] = True

    award = find_node(d, review, "奖池")
    set_size(d, award, 80, 40); set_pos(d, award, 33, 481)
    ensure_label(d, award, "0", 32, 36, (255, 224, 146))
    ensure_widget(d, award, 9, 368, 0, 166, 0, 80, 40, True)
    d[award]["_active"] = True

    mang_title = ensure_child(d, review, "芒果标题", 197, 484, 64, 34, False)
    ensure_label(d, mang_title, "芒果", 24, 28, (242, 226, 222))
    ensure_widget(d, mang_title, 9, 542, 0, 166, 0, 64, 34, True)

    mang = find_node(d, review, "芒池")
    set_size(d, mang, 90, 40); set_pos(d, mang, 250, 481)
    ensure_label(d, mang, "", 32, 36, (255, 224, 190))
    ensure_widget(d, mang, 9, 580, 0, 166, 0, 90, 40, True)

    # 旧图例：信息条已烘焙 底牌/尾飞，脚本仍切 active，这里关闭组件避免重复
    for nm in ("图例1", "图例2"):
        n = find_node(d, review, nm)
        if n is None: continue
        sp = find_comp(d, n, "cc.Sprite")
        if sp is not None: d[sp]["_enabled"] = False
        for c in d[n].get("_children") or []:
            lc = find_comp(d, c["__id__"], "cc.Label")
            if lc is not None: d[lc]["_enabled"] = False
        d[n]["_active"] = False

    # 旧分隔线/局数隐藏
    for nm in ("V8标题分隔", "V8信息分隔", "V8页脚分隔", "V8局数", "V8局数线左", "V8局数线右", "txt"):
        n = find_node(d, review, nm)
        if n is not None:
            d[n]["_active"] = False

    # 举报按钮
    report = find_node(d, review, "举报")
    if report is not None:
        set_size(d, report, 104, 44); set_pos(d, report, 265, 576)
        ensure_sprite(d, report, sf("review_report_btn"), 0)
        ensure_widget(d, report, 33, 0, 20, 24, 0, 104, 44, True)
        for c in d[report].get("_children") or []:
            d[c["__id__"]]["_active"] = False
        d[report]["_active"] = False

    # 空记录
    empty = find_node(d, review, "V8空记录")
    if empty is not None:
        set_size(d, empty, 600, 45); set_pos(d, empty, 0, 250)
        ensure_widget(d, empty, 41, 75, 75, 390, 0, 600, 45, True)
        ensure_label(d, empty, "暂无已完成牌局", 28, 32, (255, 226, 216), outline=(34, 8, 12))

    # 回顾列表
    lst = find_node(d, review, "回顾列表")
    set_size(d, lst, 710, 778); set_pos(d, lst, 0, 30)
    ensure_widget(d, lst, 45, 20, 20, 248, 308, 710, 778, True)
    ls = find_comp(d, lst, "cc.Sprite")
    if ls is not None: d[ls]["_enabled"] = False
    view = find_node(d, lst, "view")
    set_size(d, view, 710, 778); set_pos(d, view, 0, 0)
    ensure_widget(d, view, 45, 0, 0, 0, 0, 710, 778, True)
    content = find_node(d, view, "content")
    set_size(d, content, 710, 110); set_pos(d, content, 0, 389); d[content]["_anchorPoint"] = vec2(0.5, 1)
    ensure_widget(d, content, 41, 0, 0, 0, None, 710, 110, True)
    cl = find_comp(d, content, "cc.Layout")
    if cl is not None:
        d[cl]["_enabled"] = True; d[cl]["_resize"] = 1; d[cl]["_N$layoutType"] = 2
        d[cl]["_N$paddingLeft"] = 0; d[cl]["_N$paddingRight"] = 0; d[cl]["_N$paddingTop"] = 0; d[cl]["_N$paddingBottom"] = 0
        d[cl]["_N$spacingY"] = 14; d[cl]["_N$verticalDirection"] = 1; d[cl]["_N$horizontalDirection"] = 0
        d[cl]["_layoutSize"] = sz(710, 110)

    # 文字牌谱：同区域（保持原内部结构）
    tlist = find_node(d, review, "文字牌谱")
    if tlist is not None:
        set_size(d, tlist, 710, 778); set_pos(d, tlist, 0, 30)
        ensure_widget(d, tlist, 45, 20, 20, 248, 308, 710, 778, True)
        ts = find_comp(d, tlist, "cc.Sprite")
        if ts is not None: d[ts]["_enabled"] = False
        tv = find_node(d, tlist, "view")
        if tv is not None:
            set_size(d, tv, 710, 778); set_pos(d, tv, 0, 0); ensure_widget(d, tv, 45, 0, 0, 0, 0, 710, 778, True)
            tc = find_node(d, tv, "content")
            if tc is not None:
                set_pos(d, tc, 0, 389); d[tc]["_anchorPoint"] = vec2(0.5, 1)
                ensure_widget(d, tc, 41, 0, 0, 0, None, 710, 778, True)

    # 操作 tabs
    ops = find_node(d, review, "操作")
    set_size(d, ops, 620, 78); set_pos(d, ops, 0, -422)
    ensure_widget(d, ops, 4, 0, 0, 0, 206, 620, 78, True)
    ol = find_comp(d, ops, "cc.Layout")
    if ol is not None: d[ol]["_enabled"] = False
    for nm, xx, bgf, onf, on in (("牌局回顾", -157, "review_tab_bg_huigu", "review_tab_on_huigu", True),
                                 ("文字牌谱", 157, "review_tab_bg_paipu", "review_tab_on_paipu", False)):
        tg = find_node(d, ops, nm)
        set_pos(d, tg, xx, 0); set_size(d, tg, 300, 78)
        bgc = find_node(d, tg, "Background")
        set_size(d, bgc, 300, 78); set_pos(d, bgc, 0, 0)
        ensure_sprite(d, bgc, sf(bgf), 0)
        ck = find_node(d, tg, "checkmark")
        set_size(d, ck, 300, 78); set_pos(d, ck, 0, 0)
        ensure_sprite(d, ck, sf(onf), 0)
        d[ck]["_active"] = on

    # 分页
    pg = find_node(d, review, "分页")
    set_size(d, pg, 710, 92); set_pos(d, pg, 0, -555)
    ensure_widget(d, pg, 44, 20, 20, 0, 68, 710, 92, True)
    pgs = find_comp(d, pg, "cc.Sprite")
    if pgs is not None: d[pgs]["_enabled"] = False
    pgl = find_comp(d, pg, "cc.Layout")
    if pgl is not None: d[pgl]["_enabled"] = False
    for nm, xx, frame in (("首页", -297, "review_pg_first"), ("上一页", -187, "review_pg_prev"),
                          ("下一页", 187, "review_pg_next"), ("尾页", 297, "review_pg_last")):
        bn = find_node(d, pg, nm)
        set_pos(d, bn, xx, 0); set_size(d, bn, 82, 82)
        d[bn]["_anchorPoint"] = vec2(0.5, 0.5)
        ensure_sprite(d, bn, sf(frame), 0)
        for c in d[bn].get("_children") or []:
            d[c["__id__"]]["_active"] = False
    pill = find_node(d, pg, "V8页码底框")
    if pill is None:
        pill = new_node(d, "V8页码底框", pg, 0, 0, 286, 72)
        # 放到 页码 前面
        kids = [c["__id__"] for c in d[pg]["_children"]]
        kids.remove(pill)
        pnum0 = find_node(d, pg, "页码")
        if pnum0 in kids: kids.insert(kids.index(pnum0), pill)
        else: kids.append(pill)
        d[pg]["_children"] = [{"__id__": k} for k in kids]
    set_pos(d, pill, 0, 0); set_size(d, pill, 286, 72)
    ensure_sprite(d, pill, sf("review_page_pill"), 0)
    pnum = find_node(d, pg, "页码")
    set_pos(d, pnum, 0, -1); set_size(d, pnum, 250, 52)
    ensure_label(d, pnum, "1 / 1", 30, 34, (255, 236, 208))

    # 翻牌按钮（保留付费翻牌功能，V10 黑红样式，放列表右下角）
    flip = find_node(d, review, "翻牌")
    if flip is not None:
        set_size(d, flip, 116, 52); set_pos(d, flip, 260, -430)
        ensure_sprite(d, flip, sf("review_flip_btn"), 0)
        ensure_widget(d, flip, 36, 0, 16, 0, 300, 116, 52, True)
        for c in d[flip].get("_children") or []:
            lc = find_comp(d, c["__id__"], "cc.Label")
            if lc is not None: d[lc]["_color"] = col(255, 236, 216, 255)

    # V10 固定牌背资源
    res = ensure_child(d, review, "V10资源", 0, 0, 1, 1, False)
    backnode = ensure_child(d, res, "牌背", 0, 0, 86, 114, True)
    ensure_sprite(d, backnode, sf("review_card_back"), 0)

    # 根 children 排序：背景 → 顶栏 → 信息条/动态值 → 列表 → 底部 → 隐藏资源
    order_names = ["BG2", "V8遮罩", "label", "信息条", "奖池 copy", "奖池", "芒果标题", "芒池",
                   "图例1", "图例2", "关闭上层", "地方", "举报", "V8空记录",
                   "回顾列表", "文字牌谱", "操作", "分页", "翻牌",
                   "V8标题分隔", "V8信息分隔", "V8页脚分隔", "V8局数", "V8局数线左", "V8局数线右",
                   "txt", "V10资源"]
    kids = [c["__id__"] for c in d[review]["_children"]]
    known = []
    for nm in order_names:
        idx = find_node(d, review, nm)
        if idx is not None and idx in kids and idx not in known:
            known.append(idx)
    rest = [k for k in kids if k not in known]
    d[review]["_children"] = [{"__id__": k} for k in known + rest]

    with open(path, "w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False, indent=2)
    print("patched gameview review", review)


if __name__ == "__main__":
    patch_row(os.path.join(ROOT, "assets/resources/Prefabs/回顾对象2.prefab"), False)
    patch_row(os.path.join(ROOT, "assets/resources/Prefabs/回顾对象.prefab"), True)
    patch_record()
    patch_gameview()