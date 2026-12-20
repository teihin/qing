# -*- coding: utf-8 -*-
import os, json, copy, random, string

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
MAIN = os.path.join(ROOT, "assets/resources/Prefabs/排行榜.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/排行榜对象.prefab")
BAK_MAIN = "/tmp/排行榜.prefab.bak"
BAK_ROW = "/tmp/排行榜对象.prefab.bak"
IDS = json.load(open(os.path.join(SRC, "rank_ids.json"), encoding="utf-8"))["ids"]
IDS.update(json.load(open(os.path.join(SRC, "rank_ids_v13.json"), encoding="utf-8"))["ids"])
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
        elif outline == "self":
            c2 = d[idx].get("_color", {"r": 255, "g": 255, "b": 255})
            ol["_color"] = col(c2.get("r", 255), c2.get("g", 255), c2.get("b", 255), 255)
            ol["_width"] = 0.6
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
    return wt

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


BOARDS = [("玩家手数榜", ["名次", "玩家信息", "手数", "奖励"]),
          ("玩家赢分榜", ["名次", "玩家信息", "赢分", "奖励"]),
          ("代理红利榜", ["名次", "玩家信息", "红利", "奖励"])]

def clear_widget_extras(wt):
    for k in ("_top", "_bottom", "_left", "_right", "_horizontalCenter", "_verticalCenter"):
        if k in wt: wt[k] = 0

def patch_row_root(d, root):
    refresh_templates(d)
    kids = {d[c["__id__"]]["_name"]: c["__id__"] for c in d[root].get("_children", [])}
    # 根节点
    set_size(d, root, 662, 86)
    set_sprite(d, root, "rank_row_normal", 662, 86, sliced=True, enabled=True)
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
        set_sprite(d, bidx, frame, 662, 86, sliced=True, enabled=True)
    # 名次
    set_label(d, kids["idx"], text="1", font=27, line=32, color=(236, 210, 170), align=1, valign=1,
              w=92, h=42, ax=0.5, ay=0.5, x=-280, y=0, outline="self", shadow=False)
    # 前三奖牌
    for n, frame in [(1, "rank_medal_1"), (2, "rank_medal_2"), (3, "rank_medal_3")]:
        idx = kids["V8皇冠%d" % n]
        d[idx]["_active"] = False
        set_pos(d, idx, -280, 0)
        set_sprite(d, idx, frame, 66, 66, sliced=False, enabled=True)
    # 头像
    av = kids["头像"]
    set_pos(d, av, -205, 0)
    set_sprite(d, av, "rank_avatar_ring", 84, 84, sliced=False, enabled=True)
    mask = find(d, av, "mask") or (d[av]["_children"][0]["__id__"] if d[av].get("_children") else None)
    if mask is not None:
        set_pos(d, mask, 0, 0); set_size(d, mask, 64, 64)
        img = None
        for c in d[mask].get("_children", []) or []:
            if d[c["__id__"]]["_name"] == "img": img = c["__id__"]; break
        if img is not None:
            set_pos(d, img, 0, 0); set_size(d, img, 64, 64)
    # 文本列
    set_label(d, kids["name"], text="玩家昵称", font=26, line=32, color=(255, 244, 228), align=0, valign=1,
              w=245, h=36, ax=0, ay=0.5, x=-156, y=0, outline="self", shadow=False)
    set_label(d, kids["V8玩家ID"], text="ID:—", font=16, line=20, color=(190, 158, 124), align=0, valign=1,
              w=245, h=24, ax=0, ay=0.5, x=-156, y=-16, shadow=False, active=False)
    set_label(d, kids["played_count"], text="0", font=27, line=34, color=(240, 220, 190), align=1, valign=1,
              w=140, h=44, ax=0.5, ay=0.5, x=122, y=0, outline="self", shadow=False)
    set_label(d, kids["user_reward"], text="0", font=29, line=34, color=(255, 214, 140), align=1, valign=1,
              w=140, h=44, ax=0.5, ay=0.5, x=274, y=0, outline="self", shadow=False)
    for c in d[kids["user_reward"]].get("_children", []) or []:
        d[c["__id__"]]["_active"] = False
    for nm in ("proxy_guuid", "proxy_reward", "line", "V8列分隔0", "V8列分隔1"):
        if nm in kids: d[kids[nm]]["_active"] = False

def patch_row(d):
    patch_row_root(d, 1)

def patch_main(d):
    refresh_templates(d)
    root = 1
    # 背景
    bg = find(d, root, "V8大厅背景")
    set_sprite(d, bg, "bg_rank", 750, 1624, sliced=False, enabled=True)
    set_widget(d, bg, 45, top=0, bottom=0, left=0, right=0)
    set_pos(d, bg, 0, 0)
    # 顶栏
    title = find(d, root, "title")
    set_pos(d, title, 0, 0)
    set_sprite(d, title, "topbar_rank", 750, 132, sliced=False, enabled=True)
    set_widget(d, title, 41, top=0, left=0, right=0, h=132)
    back = find(d, title, "关闭上上层")
    set_widget(d, back, 9, top=23, left=26, w=80, h=80)
    set_pos(d, back, 0, 0)
    back_sp = comp_obj(d, back, "cc.Sprite")
    if back_sp is not None: back_sp["_enabled"] = False
    arrow = find(d, back, "关闭")
    if arrow is not None:
        d[arrow]["_active"] = False
    title_lab = find(d, title, "排行榜")
    if title_lab is not None:
        d[title_lab]["_active"] = False
    tt = find(d, title, "V8标题牌")
    if tt is not None: d[tt]["_active"] = False

    # 信息卡
    card = find(d, root, "广告")
    old_card_bg = find(d, card, "V8底框")
    if old_card_bg is not None:
        d[old_card_bg]["_active"] = False
        osp = comp_obj(d, old_card_bg, "cc.Sprite")
        if osp is not None: osp["_enabled"] = False
    set_sprite(d, card, "rank_info_bg", 726, 207, sliced=False, enabled=True)
    wt = set_widget(d, card, 41, top=125, left=12, right=12, h=207)
    wt["_top"] = 125
    set_pos(d, card, 0, 0)
    shield = find(d, card, "V8盾牌")
    if shield is not None: d[shield]["_active"] = False
    # 分隔线
    imgs = [c["__id__"] for c in d[card]["_children"] if d[c["__id__"]]["_name"] == "img"]
    if imgs:
        set_pos(d, imgs[0], 68, -24)
        set_sprite(d, imgs[0], "divider_gold", 475, 2, sliced=False, enabled=True)
        d[imgs[0]]["_active"] = True
        for i in imgs[1:]: d[i]["_active"] = False
    # 动态文字
    set_label(d, find(d, card, "开始时间"), text="开始时间 —", font=25, line=32, color=(240, 232, 220),
              align=0, valign=1, w=470, h=36, ax=0, ay=0.5, x=-167, y=51, outline="self", shadow=False)
    set_label(d, find(d, card, "结束时间"), text="截止时间 —", font=25, line=32, color=(240, 232, 220),
              align=0, valign=1, w=470, h=36, ax=0, ay=0.5, x=-167, y=13, outline="self", shadow=False)
    set_label(d, find(d, card, "V8排名标题"), text="我的排名：", font=25, line=30, color=(232, 214, 190),
              align=0, valign=1, w=150, h=38, ax=0, ay=0.5, x=-167, y=-50, outline="self", shadow=False)
    set_label(d, find(d, card, "V8排名"), text="—", font=25, line=32, color=(255, 240, 214),
              align=0, valign=1, w=190, h=38, ax=0, ay=0.5, x=-31, y=-50, outline="self", shadow=False)
    set_label(d, find(d, card, "V8奖励标题"), text="当前奖励：", font=25, line=30, color=(232, 214, 190),
              align=0, valign=1, w=160, h=38, ax=0, ay=0.5, x=85, y=-50, outline="self", shadow=False)
    set_label(d, find(d, card, "V8奖励"), text="—", font=26, line=32, color=(255, 220, 155),
              align=0, valign=1, w=150, h=38, ax=0, ay=0.5, x=228, y=-50, outline="self", shadow=False)
    claim = find(d, card, "领取奖励")
    d[claim]["_active"] = False
    set_label(d, claim, font=18, line=22, w=100, h=36, ax=0.5, ay=0.5, x=288, y=-50, outline="self")
    set_sprite(d, claim, "btn_gold", 100, 36, sliced=True, enabled=True)
    if d[claim].get("_children"):
        cl = d[claim]["_children"][0]["__id__"]
        set_label(d, cl, text="领取奖励", font=18, line=22, w=100, h=36, ax=0.5, ay=0.5, x=0, y=0, outline="self", shadow=False)
    set_label(d, find(d, card, "已领取"), text="已领取", font=20, line=26, color=(204, 172, 136),
              align=1, valign=1, w=100, h=36, ax=0.5, ay=0.5, x=288, y=-50, shadow=False, active=False)
    for nm in ("我的信息", "V8本人指标", "V8荣耀标题"):
        idx = find(d, card, nm)
        if idx is not None: d[idx]["_active"] = False

    # 榜切换（新图默认只有一个榜时隐藏；多榜时落入卡片与手数胶囊之间）
    cond = find(d, root, "条件")
    wtc = set_widget(d, cond, 41, top=321, left=24, right=24, h=38)
    wtc["_bottom"] = 0
    set_pos(d, cond, 0, 0)
    d[cond]["_active"] = False
    sp = comp_obj(d, cond, "cc.Sprite")
    if sp is not None: sp["_enabled"] = False
    tier = find(d, root, "容器/玩家手数榜/选择手数")
    lab_tmpl = find(d, tier, "1皮/Background/V8文字")
    for i, (bn, _) in enumerate(BOARDS):
        bnode = find(d, cond, bn)
        if bnode is None: continue
        set_pos(d, bnode, -218 + i * 218, 0)
        set_size(d, bnode, 204, 38)
        bgc = find(d, bnode, "Background"); cmc = find(d, bnode, "checkmark")
        if bgc is not None: set_size(d, bgc, 204, 38)
        if cmc is not None: set_size(d, cmc, 204, 38)
        if bgc is not None: set_sprite(d, bgc, "tab_off", 204, 38, sliced=True, enabled=True)
        if cmc is not None: set_sprite(d, cmc, "tab_on", 204, 38, sliced=True, enabled=True)
        for parent, is_on in ((bgc, False), (cmc, True)):
            if parent is None: continue
            existing = None
            for c in d[parent].get("_children", []) or []:
                if d[c["__id__"]]["_name"] == "文字": existing = c["__id__"]; break
            if existing is None and lab_tmpl is not None:
                li = clone_leaf(d, lab_tmpl, parent, "文字")
                attach_child(d, parent, li)
            else:
                li = existing
            if li is None: continue
            set_label(d, li, text=bn, font=22, line=26,
                      color=(255, 245, 235) if is_on else (238, 214, 176),
                      align=1, valign=1, w=204, h=38, ax=0.5, ay=0.5, x=0, y=0, outline="self", shadow=False, active=True)

    # 手数胶囊（1皮/2皮/5皮/10皮/20皮）
    wtt = set_widget(d, tier, 41, top=355, left=24, right=24, h=76)
    wtt["_bottom"] = 0
    set_size(d, tier, 702, 76)
    set_pos(d, tier, 0, 0)
    lay = comp_obj(d, tier, "cc.Layout")
    if lay is not None: lay["_enabled"] = False
    tier_names = ["1皮", "2皮", "5皮", "10皮", "20皮"]
    tier_x = [-286.2, -139.1, 3.1, 146.2, 289.3]
    for i, tn in enumerate(tier_names):
        t = find(d, tier, tn)
        if t is None: continue
        set_pos(d, t, tier_x[i], 0)
        set_size(d, t, 148, 76)
        bgc = find(d, t, "Background"); cmc = find(d, t, "checkmark")
        if bgc is not None:
            set_pos(d, bgc, 0, 0); set_size(d, bgc, 148, 76)
            set_sprite(d, bgc, "rank_tier%d_off" % (i + 1), 148, 76, sliced=False, enabled=True)
        if cmc is not None:
            set_pos(d, cmc, 0, 0); set_size(d, cmc, 148, 76)
            set_sprite(d, cmc, "rank_tier%d_on" % (i + 1), 148, 76, sliced=False, enabled=True)
        for parent in (bgc, cmc):
            if parent is None: continue
            for c in d[parent].get("_children", []) or []:
                d[c["__id__"]]["_active"] = False
        for c in d[t].get("_children", []) or []:
            ci = c["__id__"]
            if ci not in (bgc, cmc): d[ci]["_active"] = False
    t50 = find(d, tier, "50皮")
    if t50 is not None: d[t50]["_active"] = False

    # 三个榜的列表容器
    for bn, headers in BOARDS:
        cont = find(d, root, "容器/" + bn)
        if cont is None: continue
        bgbox = find(d, cont, "V8表格底框")
        set_sprite(d, bgbox, "rank_table_bg", 729, 1051, sliced=True, enabled=True)
        wtb = set_widget(d, bgbox, 45, top=436, bottom=136, left=10, right=10)
        wtb["_top"] = 436; wtb["_bottom"] = 136; wtb["_left"] = 10; wtb["_right"] = 10
        set_pos(d, bgbox, 0, 0)
        hdr = find(d, cont, "标题")
        d[hdr]["_active"] = True
        sp = comp_obj(d, hdr, "cc.Sprite")
        if sp is not None: sp["_enabled"] = False
        wth = set_widget(d, hdr, 41, top=447, left=24, right=24, h=75)
        wth["_bottom"] = 0
        set_size(d, hdr, 702, 75)
        set_pos(d, hdr, 0, 0)
        labels = []; sprites = []
        for c in d[hdr].get("_children", []) or []:
            ci = c["__id__"]; nm = d[ci]["_name"]
            if comp_obj(d, ci, "cc.Label") is not None: labels.append(ci)
            elif comp_obj(d, ci, "cc.Sprite") is not None: sprites.append(ci)
            else: d[ci]["_active"] = False
        labels = labels[:4]
        cols_x = [-280, -88, 122, 274]
        cols_w = [130, 230, 120, 130]
        for i, li in enumerate(labels):
            set_label(d, li, text=headers[i], font=30, line=36, color=(240, 216, 178),
                      align=1, valign=1, w=cols_w[i], h=42, ax=0.5, ay=0.5, x=cols_x[i], y=-7,
                      outline="self", shadow=True, active=True)
            olo = comp_obj(d, li, "cc.LabelOutline")
            if olo is not None: olo["_width"] = 0.8
        line_pos = [-213.3, 53.9, 193.5]
        for i, si in enumerate(sprites):
            if i < 3:
                set_pos(d, si, line_pos[i], -7)
                set_sprite(d, si, "vline", 3, 48, sliced=False, enabled=True)
                set_color(d, si, 200, 168, 122, 170)
                d[si]["_active"] = True
            else:
                d[si]["_active"] = False
        # 列表区域
        lst = find(d, cont, "列表")
        set_pos(d, lst, 0, 0)
        wtl = set_widget(d, lst, 45, top=522, bottom=155, left=36, right=36, w=678, h=947)
        wtl["_top"] = 522; wtl["_bottom"] = 155; wtl["_left"] = 36; wtl["_right"] = 36
        sp = comp_obj(d, lst, "cc.Sprite")
        if sp is not None: sp["_enabled"] = False
        view = find(d, lst, "view")
        set_pos(d, view, 0, 0)
        set_widget(d, view, 45, top=0, bottom=0, left=0, right=0)
        content = find(d, view, "content")
        set_pos(d, content, 0, 0)
        set_anchor(d, content, 0.5, 1.0)
        wtcnt = set_widget(d, content, 41, top=0, left=0, right=0)
        wtcnt["_bottom"] = 0; wtcnt["_left"] = 0; wtcnt["_right"] = 0
        lay = comp_obj(d, content, "cc.Layout")
        if lay is not None:
            lay["_enabled"] = True
            lay["_N$layoutType"] = 2
            lay["_N$spacingX"] = 0
            lay["_N$spacingY"] = 8
            lay["_N$paddingTop"] = 6
            lay["_N$paddingBottom"] = 6
            lay["_N$paddingLeft"] = 0
            lay["_N$paddingRight"] = 0
        for c in d[content].get("_children", []) or []:
            d[c["__id__"]]["_active"] = False
        # 空态文案
        empty = find(d, cont, "V8空列表")
        set_label(d, empty, text="暂无排行数据", font=28, line=36, color=(226, 202, 168),
                  align=1, valign=1, w=600, h=50, outline="self", shadow=False, active=False)
        wte = set_widget(d, empty, 17, top=908, hc=0, w=600, h=50)
        wte["_bottom"] = 0; wte["_verticalCenter"] = 0; wte["_left"] = 0; wte["_right"] = 0
        set_pos(d, empty, 0, 0)
        # 提示文案
        txtwrap = find(d, cont, "文本")
        if txtwrap is not None:
            d[txtwrap]["_active"] = False
            sp = comp_obj(d, txtwrap, "cc.Sprite")
            if sp is not None: sp["_enabled"] = False
            wtx = set_widget(d, txtwrap, 44, bottom=155, left=36, right=36)
            wtx["_left"] = 36; wtx["_right"] = 36; wtx["_bottom"] = 155
            txt = find(d, txtwrap, "txt")
            if txt is not None:
                set_label(d, txt, font=20, line=26, color=(204, 172, 136), align=1, valign=1, shadow=False)
                set_widget(d, txt, 45, top=0, bottom=0, left=0, right=0)

    # 内嵌行模板
    rows = [i for i, o in enumerate(d) if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == "排行榜对象"]
    for r in rows:
        patch_row_root(d, r)

def reorder_label_comps(d):
    """保证同节点 Label 在 LabelOutline/LabelShadow 之前，避免销毁时 _renderFlag 空指针。"""
    order = {"cc.Label": 1, "cc.LabelOutline": 2, "cc.LabelShadow": 3}
    for n in d:
        if isinstance(n, dict) and n.get("__type__") == "cc.Node" and n.get("_components"):
            comps = n["_components"]
            if all(isinstance(d[c["__id__"]], dict) for c in comps):
                comps.sort(key=lambda c: order.get(d[c["__id__"]].get("__type__"), 0))

def main():
    d = json.load(open(MAIN, encoding="utf-8"))
    patch_main(d)
    reorder_label_comps(d)
    json.dump(d, open(MAIN, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    r = json.load(open(ROW, encoding="utf-8"))
    patch_row(r)
    reorder_label_comps(r)
    json.dump(r, open(ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("patched main/row")

if __name__ == "__main__":
    main()
