# -*- coding: utf-8 -*-
import os, json, copy, random, string

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
MAIN = os.path.join(ROOT, "assets/resources/Prefabs/排行榜.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/排行榜对象.prefab")
BAK_MAIN = "/tmp/排行榜.prefab.bak"
BAK_ROW = "/tmp/排行榜对象.prefab.bak"
IDS = json.load(open(os.path.join(SRC, "rank_ids.json"), encoding="utf-8"))["ids"]
LOGIN_LOGO_SF = "1119ea96-fce3-48a2-a856-057115d168bf"

def sf(name):
    return IDS[name]["sf"]

def col(r, g, b, a=255):
    return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

def random_fileid():
    alphabet = string.ascii_letters + string.digits + "+/"
    return "".join(random.choice(alphabet) for _ in range(22))

def comp_obj(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return o
    return None

def comp_id(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        if d[c["__id__"]].get("__type__") == typ:
            return c["__id__"]
    return None

TEMPLATES = {}

def refresh_templates(d):
    for i, o in enumerate(d):
        if isinstance(o, dict):
            t = o.get("__type__")
            if t in ("cc.Label", "cc.Sprite", "cc.Widget", "cc.LabelOutline", "cc.LabelShadow", "cc.Layout") and t not in TEMPLATES:
                TEMPLATES[t] = i

def add_comp(d, idx, typ, template_idx=None):
    if template_idx is None:
        template_idx = TEMPLATES.get(typ)
        if template_idx is None:
            raise RuntimeError("no template for " + typ)
    o = copy.deepcopy(d[template_idx])
    o["node"] = {"__id__": idx}
    oid = len(d)
    d.append(o)
    d[idx]["_components"].append({"__id__": oid})
    return o

def ensure_comp(d, idx, typ):
    o = comp_obj(d, idx, typ)
    if o is not None:
        return o
    return add_comp(d, idx, typ)

def find(d, root, path):
    i = root
    if not path:
        return i
    for p in path.split("/"):
        nxt = None
        for c in d[i].get("_children", []) or []:
            if d[c["__id__"]].get("_name") == p:
                nxt = c["__id__"]
                break
        if nxt is None:
            return None
        i = nxt
    return i

def set_pos(d, idx, x=None, y=None):
    if x is not None: d[idx]["_trs"]["array"][0] = x
    if y is not None: d[idx]["_trs"]["array"][1] = y

def set_size(d, idx, w, h):
    cs = d[idx]["_contentSize"]
    if w is not None: cs["width"] = w
    if h is not None: cs["height"] = h
    wc = comp_obj(d, idx, "cc.Widget")
    if wc is not None:
        if w is not None: wc["_originalWidth"] = w
        if h is not None: wc["_originalHeight"] = h

def set_anchor(d, idx, ax=None, ay=None):
    ap = d[idx]["_anchorPoint"]
    if ax is not None: ap["x"] = ax
    if ay is not None: ap["y"] = ay

def set_color(d, idx, r, g, b, a=255):
    d[idx]["_color"] = col(r, g, b, a)

def set_sprite(d, idx, frame_name, w=None, h=None, sliced=False, enabled=True, sf_uuid=None):
    sp = ensure_comp(d, idx, "cc.Sprite")
    sp["_enabled"] = enabled
    sp["_type"] = 1 if sliced else 0
    sp["_sizeMode"] = 0
    sp["_fillType"] = 0
    sp["_isTrimmedMode"] = True
    sp["_spriteFrame"] = {"__uuid__": sf_uuid if sf_uuid else sf(frame_name)}
    if w is not None or h is not None:
        set_size(d, idx, w, h)
    set_color(d, idx, 255, 255, 255, 255)

def set_label(d, idx, text=None, font=None, line=None, color=None, align=None, valign=None,
              w=None, h=None, ax=None, ay=None, x=None, y=None, outline=None, shadow=False, active=None):
    lb = ensure_comp(d, idx, "cc.Label")
    lb["_enabled"] = True
    if text is not None:
        lb["_string"] = text; lb["_N$string"] = text
    if font is not None: lb["_fontSize"] = font
    if line is not None: lb["_lineHeight"] = line
    elif font is not None: lb["_lineHeight"] = int(font * 1.22)
    if align is not None: lb["_N$horizontalAlign"] = align
    if valign is not None: lb["_N$verticalAlign"] = valign
    lb["_N$overflow"] = 2
    lb["_N$enableWrapText"] = False
    if ax is not None or ay is not None: set_anchor(d, idx, ax, ay)
    if w is not None or h is not None: set_size(d, idx, w, h)
    if x is not None or y is not None: set_pos(d, idx, x, y)
    if color is not None: set_color(d, idx, *color)
    if active is not None: d[idx]["_active"] = active
    # outline
    if outline is not None:
        ol = ensure_comp(d, idx, "cc.LabelOutline")
        ol["_enabled"] = True
        if outline == "wine":
            ol["_color"] = col(30, 10, 12, 220); ol["_width"] = 1.4
    else:
        ol = comp_obj(d, idx, "cc.LabelOutline")
        if ol is not None: ol["_enabled"] = False
    ls = comp_obj(d, idx, "cc.LabelShadow")
    if ls is not None: ls["_enabled"] = bool(shadow)
    return lb

def set_widget(d, idx, flags, top=None, bottom=None, left=None, right=None, hc=None, vc=None, w=None, h=None):
    wt = ensure_comp(d, idx, "cc.Widget")
    wt["_enabled"] = True
    wt["_alignFlags"] = flags
    if top is not None: wt["_top"] = top
    if bottom is not None: wt["_bottom"] = bottom
    if left is not None: wt["_left"] = left
    if right is not None: wt["_right"] = right
    if hc is not None: wt["_horizontalCenter"] = hc
    if vc is not None: wt["_verticalCenter"] = vc
    if w is not None: wt["_originalWidth"] = w
    if h is not None: wt["_originalHeight"] = h
    set_size(d, idx, w, h)

def clone_leaf(d, tmpl_idx, parent_idx, name=None, skip_types=()):
    t = d[tmpl_idx]
    node = copy.deepcopy(t)
    nidx = len(d); d.append(node)
    node["_parent"] = {"__id__": parent_idx}
    node["_children"] = []
    comps = []
    for c in t.get("_components", []) or []:
        co = d[c["__id__"]]
        if co.get("__type__") in skip_types:
            continue
        cc2 = copy.deepcopy(co)
        cidx = len(d); d.append(cc2)
        cc2["node"] = {"__id__": nidx}
        comps.append({"__id__": cidx})
    node["_components"] = comps
    if t.get("_prefab"):
        pi = copy.deepcopy(d[t["_prefab"]["__id__"]])
    else:
        pi = {"__type__": "cc.PrefabInfo", "root": {"__id__": 1}, "asset": {"__id__": 0}, "fileId": "", "sync": False}
    pi["root"] = {"__id__": 1}; pi["asset"] = {"__id__": 0}; pi["fileId"] = random_fileid()
    pidx = len(d); d.append(pi)
    node["_prefab"] = {"__id__": pidx}
    if name is not None: node["_name"] = name
    return nidx

def attach_child(d, parent_idx, child_idx, at=None):
    if at is None:
        d[parent_idx]["_children"].append({"__id__": child_idx})
    else:
        d[parent_idx]["_children"].insert(at, {"__id__": child_idx})

def patch_row(d):
    root = 1
    refresh_templates(d)
    kids = {d[c["__id__"]]["_name"]: c["__id__"] for c in d[root].get("_children", [])}
    # root size and normal bg
    set_size(d, root, 654, 92)
    set_sprite(d, root, "rank_row_normal", 654, 92, sliced=True, enabled=True)
    wt = comp_obj(d, root, "cc.Widget")
    if wt is not None:
        wt["_enabled"] = False
    # insert 3 background leaves
    line_tmpl = kids["line"]
    for nm, frame in [("底金", "rank_row_gold"), ("底银", "rank_row_silver"), ("底铜", "rank_row_bronze")]:
        # remove existing if any
        existing = None
        for c in d[root].get("_children", []) or []:
            if d[c["__id__"]]["_name"] == nm: existing = c["__id__"]; break
        if existing is None:
            bidx = clone_leaf(d, line_tmpl, root, nm, skip_types=("cc.Widget",))
            attach_child(d, root, bidx, 0)
        else:
            bidx = existing
        d[bidx]["_active"] = False
        set_pos(d, bidx, 0, 0)
        set_sprite(d, bidx, frame, 654, 92, sliced=True, enabled=True)
    # idx
    set_label(d, kids["idx"], text="1", font=28, line=34, color=(232, 206, 166), align=1, valign=1,
              w=80, h=44, ax=0.5, ay=0.5, x=-262, y=0, shadow=False)
    # crowns -> medals
    for n, frame in [(1, "rank_medal_1"), (2, "rank_medal_2"), (3, "rank_medal_3")]:
        idx = kids["V8皇冠%d" % n]
        d[idx]["_active"] = False
        set_pos(d, idx, -278, 2)
        set_sprite(d, idx, frame, 76, 76, sliced=False, enabled=True)
    # avatar
    av = kids["头像"]
    set_pos(d, av, -192, 0)
    set_sprite(d, av, "rank_avatar_ring", 86, 86, sliced=False, enabled=True)
    mask = find(d, av, "mask") or find(d, av, "mask") or d[av]["_children"][0]["__id__"]
    img = None
    for c in d[mask].get("_children", []) or []:
        if d[c["__id__"]]["_name"] == "img": img = c["__id__"]; break
    if mask is not None:
        set_pos(d, mask, 0, 0); set_size(d, mask, 66, 66)
    if img is not None:
        set_pos(d, img, 0, 0); set_size(d, img, 66, 66)
    # name / id
    set_label(d, kids["name"], text="玩家昵称", font=26, line=32, color=(255, 244, 228), align=0, valign=1,
              w=250, h=36, ax=0, ay=0.5, x=-140, y=0, shadow=False)
    set_label(d, kids["V8玩家ID"], text="ID:—", font=16, line=20, color=(190, 158, 124), align=0, valign=1,
              w=250, h=24, ax=0, ay=0.5, x=-140, y=-16, shadow=False, active=False)
    # played_count / user_reward
    set_label(d, kids["played_count"], text="0", font=27, line=34, color=(240, 220, 190), align=1, valign=1,
              w=140, h=44, ax=0.5, ay=0.5, x=112, y=0, shadow=False)
    set_label(d, kids["user_reward"], text="0", font=29, line=34, color=(255, 214, 140), align=1, valign=1,
              w=140, h=44, ax=0.5, ay=0.5, x=248, y=0, shadow=False)
    for c in d[kids["user_reward"]].get("_children", []) or []:
        d[c["__id__"]]["_active"] = False
    for nm in ("proxy_guuid", "proxy_reward", "line", "V8列分隔0", "V8列分隔1"):
        if nm in kids: d[kids[nm]]["_active"] = False

def patch_main(d):
    refresh_templates(d)
    root = 1
    # background
    bg = find(d, root, "V8大厅背景")
    set_sprite(d, bg, "bg_rank", 750, 1624, sliced=False, enabled=True)
    set_widget(d, bg, 45, top=0, bottom=0, left=0, right=0)
    set_pos(d, bg, 0, 0)
    # topbar
    title = find(d, root, "title")
    set_pos(d, title, 0, 0)
    set_sprite(d, title, "topbar_rank", 750, 92, sliced=False, enabled=True)
    set_widget(d, title, 41, top=0, left=0, right=0, h=92)
    back = find(d, title, "关闭上上层")
    set_size(d, back, 96, 92)
    set_widget(d, back, 17, top=0, hc=-327, w=96, h=92)
    back_sp = comp_obj(d, back, "cc.Sprite")
    if back_sp is not None: back_sp["_enabled"] = False
    arrow = find(d, back, "关闭")
    d[arrow]["_active"] = True
    set_pos(d, arrow, 0, 0)
    set_sprite(d, arrow, "back_arrow", 42, 42, sliced=False, enabled=True)
    title_lab = find(d, title, "排行榜")
    set_pos(d, title_lab, 0, 2)
    set_sprite(d, title_lab, "back_arrow", 360, 56, sliced=False, enabled=False)
    sp = comp_obj(d, title_lab, "cc.Sprite")
    if sp is not None: sp["_enabled"] = False; sp["_spriteFrame"] = None
    set_label(d, title_lab, text="排行榜", font=40, line=46, color=(255, 244, 228), align=1, valign=1,
              w=360, h=56, ax=0.5, ay=0.5, outline="wine")
    d[find(d, title, "V8标题牌")]["_active"] = False

    # info card
    card = find(d, root, "广告")
    old_card_bg = find(d, card, "V8底框")
    if old_card_bg is not None:
        d[old_card_bg]["_active"] = False
        osp = comp_obj(d, old_card_bg, "cc.Sprite")
        if osp is not None: osp["_enabled"] = False
    set_sprite(d, card, "panel_bg", 702, 196, sliced=True, enabled=True)
    set_widget(d, card, 41, top=104, left=24, right=24, h=196)
    set_pos(d, card, 0, 0)
    shield = find(d, card, "V8盾牌")
    set_pos(d, shield, -252, -28)
    set_sprite(d, shield, None, 138, 193, sliced=False, enabled=True, sf_uuid=LOGIN_LOGO_SF)
    # divider via first img
    imgs = []
    for c in d[card]["_children"]:
        if d[c["__id__"]]["_name"] == "img": imgs.append(c["__id__"])
    if imgs:
        set_pos(d, imgs[0], 65, -24)
        set_sprite(d, imgs[0], "divider_gold", 470, 2, sliced=False, enabled=True)
        d[imgs[0]]["_active"] = True
        for i in imgs[1:]:
            d[i]["_active"] = False
    set_label(d, find(d, card, "开始时间"), text="开始时间 —", font=25, line=34, color=(255, 244, 228),
              align=0, valign=1, w=340, h=38, ax=0, ay=0.5, x=-170, y=44, shadow=False)
    set_label(d, find(d, card, "结束时间"), text="截止时间 —", font=25, line=34, color=(255, 244, 228),
              align=0, valign=1, w=340, h=38, ax=0, ay=0.5, x=-170, y=8, shadow=False)
    set_label(d, find(d, card, "V8排名标题"), text="我的排名：", font=26, line=32, color=(222, 190, 150),
              align=0, valign=1, w=130, h=38, ax=0, ay=0.5, x=-170, y=-60, shadow=False)
    set_label(d, find(d, card, "V8排名"), text="—", font=28, line=34, color=(255, 236, 200),
              align=0, valign=1, w=110, h=40, ax=0, ay=0.5, x=-42, y=-60, shadow=False)
    set_label(d, find(d, card, "V8奖励标题"), text="当前奖励：", font=26, line=32, color=(222, 190, 150),
              align=0, valign=1, w=140, h=38, ax=0, ay=0.5, x=78, y=-60, shadow=False)
    set_label(d, find(d, card, "V8奖励"), text="—", font=30, line=36, color=(255, 214, 140),
              align=0, valign=1, w=110, h=42, ax=0, ay=0.5, x=212, y=-60, shadow=False)
    # claim button
    claim = find(d, card, "领取奖励")
    d[claim]["_active"] = False
    set_pos(d, claim, 270, 22)
    set_sprite(d, claim, "btn_gold", 114, 46, sliced=True, enabled=True)
    if not d[claim].get("_children"):
        lab_tmpl = find(d, card, "开始时间")
        cl = clone_leaf(d, lab_tmpl, claim, "文字")
        attach_child(d, claim, cl)
        set_label(d, cl, text="领取奖励", font=21, line=26, color=(54, 32, 10), align=1, valign=1,
                  w=114, h=46, ax=0.5, ay=0.5, x=0, y=0, shadow=False)
    else:
        cl = d[claim]["_children"][0]["__id__"]
        set_label(d, cl, text="领取奖励", font=22, line=26, color=(54, 32, 10), align=1, valign=1,
                  w=122, h=48, x=0, y=0, shadow=False)
    set_label(d, find(d, card, "已领取"), text="已领取", font=22, line=30, color=(204, 172, 136),
              align=1, valign=1, w=114, h=46, ax=0.5, ay=0.5, x=270, y=22, shadow=False, active=False)
    for nm in ("我的信息", "V8本人指标", "V8荣耀标题"):
        idx = find(d, card, nm)
        if idx is not None:
            d[idx]["_active"] = False

    # board tabs 条件
    cond = find(d, root, "条件")
    set_widget(d, cond, 41, top=308, left=24, right=24, h=46)
    set_size(d, cond, 702, 46)
    sp = comp_obj(d, cond, "cc.Sprite")
    if sp is not None: sp["_enabled"] = False
    # label template from tier tab V8文字
    tier = find(d, root, "容器/玩家手数榜/选择手数")
    lab_tmpl = find(d, tier, "1皮/Background/V8文字")
    boards = ["玩家手数榜", "玩家赢分榜", "代理红利榜"]
    for i, bn in enumerate(boards):
        bnode = find(d, cond, bn)
        set_pos(d, bnode, -230 + i * 230, 0)
        set_size(d, bnode, 214, 46)
        bgc = find(d, bnode, "Background"); cmc = find(d, bnode, "checkmark")
        set_size(d, bgc, 214, 46); set_size(d, cmc, 214, 46)
        set_sprite(d, bgc, "tab_off", 214, 46, sliced=True, enabled=True)
        set_sprite(d, cmc, "tab_on", 214, 46, sliced=True, enabled=True)
        # add labels if missing
        for parent, is_on in ((bgc, False), (cmc, True)):
            existing = None
            for c in d[parent].get("_children", []) or []:
                if d[c["__id__"]]["_name"] == "文字": existing = c["__id__"]; break
            if existing is None:
                li = clone_leaf(d, lab_tmpl, parent, "文字")
                attach_child(d, parent, li)
            else:
                li = existing
            set_label(d, li, text=bn, font=26, line=30,
                      color=(54, 32, 10) if is_on else (238, 214, 176),
                      align=1, valign=1, w=214, h=46, ax=0.5, ay=0.5, x=0, y=0, shadow=False, active=True)

    # tier tabs 选择手数
    set_widget(d, tier, 41, top=360, left=24, right=24, h=54)
    set_size(d, tier, 702, 54)
    lay = comp_obj(d, tier, "cc.Layout")
    if lay is not None: lay["_enabled"] = False
    tiers = ["1皮", "2皮", "5皮", "10皮", "20皮"]
    for i, tn in enumerate(tiers):
        t = find(d, tier, tn)
        set_pos(d, t, -286 + i * 143, 0)
        set_size(d, t, 128, 54)
        bgc = find(d, t, "Background"); cmc = find(d, t, "checkmark")
        set_size(d, bgc, 128, 54); set_size(d, cmc, 128, 54)
        set_sprite(d, bgc, "tab_off", 128, 54, sliced=True, enabled=True)
        set_sprite(d, cmc, "tab_on", 128, 54, sliced=True, enabled=True)
        for parent, is_on in ((bgc, False), (cmc, True)):
            for c in d[parent].get("_children", []) or []:
                cn = d[c["__id__"]]
                if cn["_name"] == "V8文字":
                    set_label(d, c["__id__"], text=tn, font=26, line=30,
                              color=(54, 32, 10) if is_on else (238, 214, 176),
                              align=1, valign=1, w=128, h=54, ax=0.5, ay=0.5, x=0, y=0, shadow=False, active=True)
                else:
                    cn["_active"] = False
    t50 = find(d, tier, "50皮")
    if t50 is not None: d[t50]["_active"] = False

    # boards
    board_specs = [
        ("玩家手数榜", ["名次", "玩家信息", "手数", "奖励"]),
        ("玩家赢分榜", ["名次", "玩家信息", "赢分", "奖励"]),
        ("代理红利榜", ["名次", "玩家信息", "红利", "奖励"]),
    ]
    for bn, headers in board_specs:
        cont = find(d, root, "容器/" + bn)
        bgbox = find(d, cont, "V8表格底框")
        set_sprite(d, bgbox, "panel_bg", 702, None, sliced=True, enabled=True)
        set_widget(d, bgbox, 45, top=426, bottom=24, left=24, right=24, w=702)
        set_pos(d, bgbox, 0, 0)
        hdr = find(d, cont, "标题")
        d[hdr]["_active"] = True
        sp = comp_obj(d, hdr, "cc.Sprite")
        if sp is not None: sp["_enabled"] = False
        set_widget(d, hdr, 41, top=444, left=48, right=48, h=64)
        set_size(d, hdr, 654, 64)
        set_pos(d, hdr, 0, 0)
        # children labels/sprites
        labels = []; sprites = []
        for c in d[hdr].get("_children", []) or []:
            ci = c["__id__"]; nm = d[ci]["_name"]
            if nm in ("总排行榜", "表头_名次", "表头_玩家信息", "表头_手数", "表头_奖励", "表头_赢分"): pass
            if comp_obj(d, ci, "cc.Label") is not None and not nm.startswith("New Label") or (comp_obj(d, ci, "cc.Label") is not None and nm.startswith("New Label")):
                labels.append(ci)
            elif comp_obj(d, ci, "cc.Sprite") is not None:
                sprites.append(ci)
            else:
                d[ci]["_active"] = False
        # prefer original four labels; filter to 4
        labels = labels[:4]
        cols_x = [-278, -98, 112, 248]
        cols_w = [110, 130, 110, 110]
        for i, li in enumerate(labels):
            set_label(d, li, text=headers[i], font=28, line=34, color=(238, 214, 178),
                      align=1, valign=1, w=cols_w[i], h=40, ax=0.5, ay=0.5, x=cols_x[i], y=0,
                      shadow=False, active=True)
        # hide all header sprites; repurpose 3 as vlines
        line_pos = [-218, 50, 186]
        used = 0
        vtmpl = sprites[0] if sprites else None
        for si in sprites:
            if used < 3:
                set_pos(d, si, line_pos[used], 0)
                set_sprite(d, si, "vline", 4, 32, sliced=False, enabled=True)
                d[si]["_active"] = True
                used += 1
            else:
                d[si]["_active"] = False
        while used < 3 and vtmpl is not None:
            ni = clone_leaf(d, vtmpl, hdr, "V8标题分隔%d" % used, skip_types=("cc.Widget",))
            attach_child(d, hdr, ni)
            set_pos(d, ni, line_pos[used], 0)
            set_sprite(d, ni, "vline", 4, 32, sliced=False, enabled=True)
            d[ni]["_active"] = True
            used += 1
        # list
        lst = find(d, cont, "列表")
        set_pos(d, lst, 0, 0)
        set_widget(d, lst, 45, top=520, bottom=40, left=48, right=48)
        sp = comp_obj(d, lst, "cc.Sprite")
        if sp is not None: sp["_enabled"] = False
        view = find(d, lst, "view")
        set_pos(d, view, 0, 0)
        set_widget(d, view, 45, top=0, bottom=0, left=0, right=0)
        content = find(d, view, "content")
        set_pos(d, content, 0, 0)
        set_anchor(d, content, 0.5, 1.0)
        set_widget(d, content, 41, top=0, left=0, right=0)
        lay = comp_obj(d, content, "cc.Layout")
        if lay is not None:
            lay["_enabled"] = True
            lay["_N$layoutType"] = 2
            lay["_N$spacingX"] = 0
            lay["_N$spacingY"] = 6
            lay["_N$paddingTop"] = 8
            lay["_N$paddingBottom"] = 8
            lay["_N$paddingLeft"] = 0
            lay["_N$paddingRight"] = 0
        for c in d[content].get("_children", []) or []:
            d[c["__id__"]]["_active"] = False
        # empty
        empty = find(d, cont, "V8空列表")
        set_label(d, empty, text="本次活动还没有开启任何榜单", font=26, line=34, color=(204, 172, 136),
                  align=1, valign=1, w=600, h=50, shadow=False, active=False)
        set_widget(d, empty, 18, hc=0, vc=-204, w=600, h=50)
        set_pos(d, empty, 0, 0)
        # notice text row
        txtwrap = find(d, cont, "文本")
        if txtwrap is not None:
            d[txtwrap]["_active"] = False
            sp = comp_obj(d, txtwrap, "cc.Sprite")
            if sp is not None: sp["_enabled"] = False
            set_widget(d, txtwrap, 44, left=48, right=48, bottom=46)
            txt = find(d, txtwrap, "txt")
            if txt is not None:
                set_label(d, txt, font=18, line=24, color=(204, 172, 136), align=1, valign=1, shadow=False)
                set_widget(d, txt, 45, top=0, bottom=0, left=0, right=0)

    # embedded row template
    rt = 1815
    # patch row using a temporary view: patch_row expects root index 1; factor helper instead
    patch_row_subtree(d, rt)


def patch_row_subtree(d, root):
    refresh_templates(d)
    kids = {d[c["__id__"]]["_name"]: c["__id__"] for c in d[root].get("_children", [])}
    set_size(d, root, 654, 92)
    set_sprite(d, root, "rank_row_normal", 654, 92, sliced=True, enabled=True)
    wt = comp_obj(d, root, "cc.Widget")
    if wt is not None: wt["_enabled"] = False
    line_tmpl = kids["line"]
    for nm, frame in [("底金", "rank_row_gold"), ("底银", "rank_row_silver"), ("底铜", "rank_row_bronze")]:
        existing = None
        for c in d[root].get("_children", []) or []:
            if d[c["__id__"]]["_name"] == nm: existing = c["__id__"]; break
        if existing is None:
            bidx = clone_leaf(d, line_tmpl, root, nm, skip_types=("cc.Widget",))
            attach_child(d, root, bidx, 0)
        else:
            bidx = existing
        d[bidx]["_active"] = False
        set_pos(d, bidx, 0, 0)
        set_sprite(d, bidx, frame, 654, 92, sliced=True, enabled=True)
    set_label(d, kids["idx"], text="1", font=28, line=34, color=(232, 206, 166), align=1, valign=1,
              w=80, h=44, ax=0.5, ay=0.5, x=-262, y=0, shadow=False)
    for n, frame in [(1, "rank_medal_1"), (2, "rank_medal_2"), (3, "rank_medal_3")]:
        idx = kids["V8皇冠%d" % n]
        d[idx]["_active"] = False
        set_pos(d, idx, -278, 2)
        set_sprite(d, idx, frame, 76, 76, sliced=False, enabled=True)
    av = kids["头像"]
    set_pos(d, av, -192, 0)
    set_sprite(d, av, "rank_avatar_ring", 86, 86, sliced=False, enabled=True)
    mask = d[av]["_children"][0]["__id__"]
    img = None
    for c in d[mask].get("_children", []) or []:
        if d[c["__id__"]]["_name"] == "img": img = c["__id__"]; break
    set_pos(d, mask, 0, 0); set_size(d, mask, 66, 66)
    if img is not None:
        set_pos(d, img, 0, 0); set_size(d, img, 66, 66)
    set_label(d, kids["name"], text="玩家昵称", font=26, line=32, color=(255, 244, 228), align=0, valign=1,
              w=250, h=36, ax=0, ay=0.5, x=-140, y=0, shadow=False)
    set_label(d, kids["V8玩家ID"], text="ID:—", font=16, line=20, color=(190, 158, 124), align=0, valign=1,
              w=250, h=24, ax=0, ay=0.5, x=-140, y=-16, shadow=False, active=False)
    set_label(d, kids["played_count"], text="0", font=27, line=34, color=(240, 220, 190), align=1, valign=1,
              w=140, h=44, ax=0.5, ay=0.5, x=112, y=0, shadow=False)
    set_label(d, kids["user_reward"], text="0", font=29, line=34, color=(255, 214, 140), align=1, valign=1,
              w=140, h=44, ax=0.5, ay=0.5, x=248, y=0, shadow=False)
    for c in d[kids["user_reward"]].get("_children", []) or []:
        d[c["__id__"]]["_active"] = False
    for nm in ("proxy_guuid", "proxy_reward", "line", "V8列分隔0", "V8列分隔1"):
        if nm in kids: d[kids[nm]]["_active"] = False

def main():
    d = json.load(open(BAK_MAIN, encoding="utf-8"))
    patch_main(d)
    with open(MAIN, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print("patched", MAIN, len(d))
    rd = json.load(open(BAK_ROW, encoding="utf-8"))
    patch_row_subtree(rd, 1)
    with open(ROW, "w", encoding="utf-8") as f:
        json.dump(rd, f, ensure_ascii=False, indent=2)
    print("patched", ROW, len(rd))

if __name__ == "__main__":
    main()
