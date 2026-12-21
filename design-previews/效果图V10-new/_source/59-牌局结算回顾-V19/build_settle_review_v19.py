# -*- coding: utf-8 -*-
"""V19 牌局结算 - 牌局回顾 / 文字牌谱：重建 panelRecordInfo.prefab 的牌局回顾子树、回顾对象2、文字牌谱对象2。"""
import os, json, copy, uuid, base64, random

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/59-牌局结算回顾-V19")
IDS = json.load(open(os.path.join(SRC, "settle_review_v19_ids.json"), encoding="utf-8"))["ids"]
PANEL = os.path.join(ROOT, "assets/resources/UI/panelRecordInfo.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/回顾对象2.prefab")
ROW_TPL = os.path.join(ROOT, "assets/resources/Prefabs/回顾对象.prefab")
PAIPU = os.path.join(ROOT, "assets/resources/Prefabs/文字牌谱对象2.prefab")


def sf(name):
    return {"__uuid__": IDS[name]["sf"]}


def color(r, g, b, a=255):
    return {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}


def gen_fileid():
    return base64.b64encode(uuid.uuid4().bytes).decode().rstrip("=")


def set_size(n, w, h):
    n["_contentSize"] = {"__type__": "cc.Size", "width": w, "height": h}


def set_pos(n, x, y):
    a = n["_trs"]["array"]; a[0] = x; a[1] = y


def set_anchor(n, x, y=0.5):
    n["_anchorPoint"] = {"__type__": "cc.Vec2", "x": x, "y": y}


def set_active(n, v):
    n["_active"] = bool(v)


# =========================================================
# 1) 回顾对象2.prefab（复制 in-game V11 行模板后按结算全屏尺寸重排）
# =========================================================
d = json.load(open(ROW_TPL, encoding="utf-8"))


def find_node(dd, name):
    for i, o in enumerate(dd):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == name:
            return i
    raise KeyError(name)


def comp_of(dd, ni, tname):
    for c in dd[ni].get("_components", []):
        o = dd[c["__id__"]]
        if o.get("__type__") == tname:
            return o
    return None


def set_sprite_comp(dd, ni, asset_name=None, type_=0, enabled=True):
    sp = comp_of(dd, ni, "cc.Sprite")
    if sp is None:
        raise KeyError("no sprite on " + dd[ni]["_name"])
    sp["_enabled"] = enabled
    if asset_name:
        sp["_spriteFrame"] = sf(asset_name)
    sp["_type"] = type_
    sp["_sizeMode"] = 0


root_i = 1
root = d[root_i]
root["_name"] = "回顾对象2"
set_size(root, 706, 200); set_pos(root, 0, 0); set_anchor(root, 0.5, 0.5)

# 行底
for nm in ["底_庄", "底_开牌", "底_弃牌"]:
    ni = find_node(d, nm)
    set_size(d[ni], 706, 200); set_pos(d[ni], 0, 0)
    set_sprite_comp(d, ni, "settle_row_bg_v19", 0)
    # 中间内部都透明，三个底图同款即可
set_active(d[find_node(d, "底_庄")], True)
set_active(d[find_node(d, "底_开牌")], False)
set_active(d[find_node(d, "底_弃牌")], False)

# 头像区：环、头像、庄印、状态、名字
for nm in ["V7头像框", "环_开牌", "环_弃牌"]:
    ni = find_node(d, nm)
    set_size(d[ni], 116, 116); set_pos(d[ni], -270, 27)
    set_anchor(d[ni], 0.5, 0.5)
    set_sprite_comp(d, ni, "settle_review_ring_v19", 0)
set_active(d[find_node(d, "V7头像框")], True)
set_active(d[find_node(d, "环_开牌")], False)
set_active(d[find_node(d, "环_弃牌")], False)

head_i = find_node(d, "head")
set_size(d[head_i], 98, 98); set_pos(d[head_i], -270, 27); set_anchor(d[head_i], 0.5, 0.5)
for ch in d[head_i]["_children"]:
    cn = d[ch["__id__"]]
    if cn.get("_name") == "img":
        set_size(cn, 98, 98); set_pos(cn, 0, 0); set_anchor(cn, 0.5, 0.5)
        for c in cn["_components"]:
            o = d[c["__id__"]]
            if o.get("__type__") == "cc.Widget":
                o["_alignFlags"] = 45; o["_left"] = o["_right"] = o["_top"] = o["_bottom"] = 0
                o["_originalWidth"] = o["_originalHeight"] = 98

zhuang_i = find_node(d, "庄")
set_size(d[zhuang_i], 46, 46); set_pos(d[zhuang_i], -315, 62); set_anchor(d[zhuang_i], 0.5, 0.5)
set_sprite_comp(d, zhuang_i, "settle_review_dealer_v19", 0)
set_active(d[zhuang_i], True)

# 状态胶囊：state 节点本身不显示，三个 state_* 子节点共用胶囊底，新增动态文字 state_txt
state_i = find_node(d, "state")
set_size(d[state_i], 100, 42); set_pos(d[state_i], -268, -30); set_anchor(d[state_i], 0.5, 0.5)
set_active(d[state_i], True)
for ch in d[state_i]["_children"]:
    cn = d[ch["__id__"]]; nm = cn.get("_name", "")
    if nm.startswith("state_"):
        set_size(cn, 100, 42); set_pos(cn, 0, 0); set_anchor(cn, 0.5, 0.5)
        set_sprite_comp(d, ch["__id__"], "settle_review_state_bg_v19", 0)
        set_active(cn, nm == "state_discard")
# 添加 state_txt Label（克隆已有 name 的 Label 组件）
id_i = find_node(d, "id")
set_active(d[id_i], False)
name_i = find_node(d, "name")
name_node = d[name_i]
set_size(name_node, 230, 34); set_pos(name_node, -268, -70); set_anchor(name_node, 0.5, 0.5)
name_lb = comp_of(d, name_i, "cc.Label")
name_lb["_string"] = "欲望失宠"; name_lb["_fontSize"] = 26; name_lb["_lineHeight"] = 32
name_lb["_styleFlags"] = 1; name_lb["_N$horizontalAlign"] = 1; name_lb["_N$verticalAlign"] = 1
name_lb["_N$overflow"] = 2
name_node["_color"] = color(252, 248, 242)
if "_color" in name_lb: name_lb["_color"] = color(252, 248, 242)
ol = comp_of(d, name_i, "cc.LabelOutline")
if ol is not None:
    ol["_enabled"] = True; ol["_color"] = color(8, 3, 4, 180); ol["_width"] = 1

# append state_txt node to state
def clone_label_node(nd_list, template_node_i, template_node, name, parent_i, text, fs, lh, bold, col, align, anchor, pos, size):
    """copy existing label node as new node + Label + Outline components."""
    tpl_lb = comp_of(nd_list, template_node_i, "cc.Label")
    tpl_ol = comp_of(nd_list, template_node_i, "cc.LabelOutline")
    tpl_info = nd_list[template_node["_prefab"]["__id__"]]
    ni = len(nd_list)
    nn = copy.deepcopy(template_node)
    nn["_name"] = name; nn["_parent"] = {"__id__": parent_i}; nn["_children"] = []
    nn["_components"] = []
    nn["_prefab"] = {"__id__": ni + 1}
    nn["_active"] = True
    set_size(nn, size[0], size[1]); set_anchor(nn, anchor[0], anchor[1]); set_pos(nn, pos[0], pos[1])
    nn["_color"] = color(*col)
    nd_list.append(nn)
    lb = copy.deepcopy(tpl_lb); lb["node"] = {"__id__": ni}; lb["_string"] = text
    lb["_fontSize"] = fs; lb["_lineHeight"] = lh; lb["_styleFlags"] = 1 if bold else 0
    lb["_N$horizontalAlign"] = align; lb["_N$verticalAlign"] = 1; lb["_N$overflow"] = 2
    if "_color" in lb: lb["_color"] = color(*col)
    lb_i = len(nd_list); nd_list.append(lb)
    comps = [{"__id__": lb_i}]
    if tpl_ol is not None:
        o2 = copy.deepcopy(tpl_ol); o2["node"] = {"__id__": ni}; o2["_enabled"] = False
        oi = len(nd_list); nd_list.append(o2); comps.append({"__id__": oi})
    nn["_components"] = comps
    info = copy.deepcopy(tpl_info); info["fileId"] = gen_fileid(); info["root"] = {"__id__": 1}; info["asset"] = {"__id__": 0}
    nd_list.append(info)
    nd_list[parent_i]["_children"].append({"__id__": ni})
    return ni


# state_txt 需要 Arial 任意模板：用 name_node 做模板
clone_label_node(d, name_i, name_node, "state_txt", state_i, "弃牌", 20, 24, True, (241, 216, 162), 1, (0.5, 0.5), (0, 0), (96, 34))

# 手牌
hand_i = find_node(d, "手牌")
set_size(d[hand_i], 300, 120); set_pos(d[hand_i], 0, 0); set_anchor(d[hand_i], 0.5, 0.5)
for gnm, gx in [("牌组1", -84), ("牌组2", 84)]:
    gi = find_node(d, gnm)
    set_size(d[gi], 159, 101); set_pos(d[gi], gx, 7); set_anchor(d[gi], 0.5, 0.5)
    lay = comp_of(d, gi, "cc.Layout")
    if lay is not None:
        lay["_enabled"] = True
        lay["_layoutSize"] = {"__type__": "cc.Size", "width": 159, "height": 101}
        lay["_resize"] = 0; lay["_N$layoutType"] = 1; lay["_N$spacingX"] = 9; lay["_N$spacingY"] = 0
        lay["_N$paddingLeft"] = lay["_N$paddingRight"] = lay["_N$paddingTop"] = lay["_N$paddingBottom"] = 0
    _card_idx = 0
    for ch in d[gi]["_children"]:
        cn = d[ch["__id__"]]
        if cn.get("_name", "").startswith("handbig"):
            set_size(cn, 75, 101); set_pos(cn, -42 if _card_idx == 0 else 42, 0); set_anchor(cn, 0.5, 0.5)
            _card_idx += 1
            for sub in cn["_children"]:
                sn = d[sub["__id__"]]
                if sn.get("_name") in ("BK1", "BK0"):
                    set_size(sn, 75, 101); set_anchor(sn, 0.5, 0.5)
                    sp = comp_of(d, sub["__id__"], "cc.Sprite")
                    if sp is not None:
                        sp["_sizeMode"] = 0
                elif sn.get("_name") == "line":
                    set_size(sn, 40, 6); set_pos(sn, 0, -55); set_active(sn, False)

# 牌型胶囊：给 Label 节点加 Sprite 底
for nm, px, txt in [("牌型1", -84.5, "8点"), ("牌型2", 83.5, "4点")]:
    pi = find_node(d, nm)
    pn = d[pi]
    set_size(pn, 88, 34); set_pos(pn, px, 64.5); set_anchor(pn, 0.5, 0.5); set_active(pn, True)
    lb = comp_of(d, pi, "cc.Label")
    lb["_string"] = txt; lb["_fontSize"] = 20; lb["_lineHeight"] = 24; lb["_styleFlags"] = 1
    lb["_N$horizontalAlign"] = 1; lb["_N$verticalAlign"] = 1; lb["_N$overflow"] = 2
    ol = comp_of(d, pi, "cc.LabelOutline")
    if ol is not None: ol["_enabled"] = False
    # add Sprite comp (clone from 牌型's sibling? create standard sprite dict from 底_庄)
    sp_tpl = copy.deepcopy(comp_of(d, find_node(d, "底_庄"), "cc.Sprite"))
    sp_tpl["node"] = {"__id__": pi}; sp_tpl["_spriteFrame"] = sf("settle_review_paixing_bg_v19")
    sp_tpl["_type"] = 0; sp_tpl["_sizeMode"] = 0; sp_tpl["_enabled"] = True
    si = len(d); d.append(sp_tpl)
    pn["_components"].insert(0, {"__id__": si})  # Sprite 先渲染，Label 后绘制
    pn["_color"] = color(255, 246, 225)

# 三花（花牌标签，沿用同样胶囊底，默认隐藏）
san_i = find_node(d, "三花")
set_size(d[san_i], 88, 34); set_pos(d[san_i], -84.5, 64.5); set_anchor(d[san_i], 0.5, 0.5); set_active(d[san_i], False)
slb = comp_of(d, san_i, "cc.Label")
if slb is not None:
    slb["_fontSize"] = 20; slb["_lineHeight"] = 24; slb["_styleFlags"] = 1
    slb["_N$horizontalAlign"] = 1; slb["_N$verticalAlign"] = 1
    sol = comp_of(d, san_i, "cc.LabelOutline")
    if sol is not None: sol["_enabled"] = False
    sp_tpl = copy.deepcopy(comp_of(d, find_node(d, "底_庄"), "cc.Sprite"))
    sp_tpl["node"] = {"__id__": san_i}; sp_tpl["_spriteFrame"] = sf("settle_review_paixing_bg_v19")
    sp_tpl["_type"] = 0; sp_tpl["_sizeMode"] = 0; sp_tpl["_enabled"] = True
    si = len(d); d.append(sp_tpl); d[san_i]["_components"].insert(0, {"__id__": si})

# 分数
score_i = find_node(d, "score")
sn = d[score_i]
set_size(sn, 190, 60); set_pos(sn, 330, 18); set_anchor(sn, 1, 0.5); set_active(sn, True)
slb = comp_of(d, score_i, "cc.Label")
slb["_string"] = "-320"; slb["_fontSize"] = 48; slb["_lineHeight"] = 56; slb["_styleFlags"] = 1
slb["_N$horizontalAlign"] = 2; slb["_N$verticalAlign"] = 1; slb["_N$overflow"] = 2
so = comp_of(d, score_i, "cc.LabelOutline")
if so is not None: so["_enabled"] = False
sn["_color"] = color(80, 225, 125)
if "_color" in slb: slb["_color"] = color(80, 225, 125)

# 下注列 list/3
list_i = find_node(d, "list")
ln = d[list_i]; set_size(ln, 180, 36); set_pos(ln, 330, -30); set_anchor(ln, 0.5, 0.5)
for ch in ln["_children"]:
    cn = d[ch["__id__"]]; nm = cn.get("_name", "")
    set_size(cn, 180, 36); set_anchor(cn, 1, 0.5); set_pos(cn, 90, 0)  # 右边缘对齐 list 中心 +90 = 330+90-? 见下
    lb = comp_of(d, ch["__id__"], "cc.Label")
    if lb is not None:
        lb["_fontSize"] = 22; lb["_lineHeight"] = 28; lb["_styleFlags"] = 0
        lb["_N$horizontalAlign"] = 2; lb["_N$verticalAlign"] = 1; lb["_N$overflow"] = 2
    ol2 = comp_of(d, ch["__id__"], "cc.LabelOutline")
    if ol2 is not None: ol2["_enabled"] = False
    cn["_color"] = color(200, 192, 186)
    if lb is not None and "_color" in lb: lb["_color"] = color(200, 192, 186)
    set_active(cn, nm == "3")
# list 节点中心在 row 局部 x=330；子节点 anchor.x=1，pos.x 应为 0 使右边缘=330
for ch in ln["_children"]:
    set_pos(d[ch["__id__"]], 0, 0)

json.dump(d, open(ROW, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("wrote", ROW)

# =========================================================
# 2) 文字牌谱对象2.prefab（已有 704x58 行模板，调整尺寸/贴图/配色）
# =========================================================
p = json.load(open(PAIPU, encoding="utf-8"))
p[1]["_name"] = "文字牌谱对象2"
set_size(p[1], 704, 58); set_pos(p[1], 0, 0)
# root sprite disabled (bg comes from round box)
for c in p[1]["_components"]:
    o = p[c["__id__"]]
    if o.get("__type__") == "cc.Sprite":
        o["_enabled"] = False

def p_find(name):
    for i, o in enumerate(p):
        if isinstance(o, dict) and o.get("__type__") == "cc.Node" and o.get("_name") == name:
            return i
    raise KeyError(name)

ni = p_find("name")
set_size(p[ni], 330, 36); set_anchor(p[ni], 0, 0.5); set_pos(p[ni], -317, 0)
lb = comp_of(p, ni, "cc.Label")
lb["_string"] = "大头(616960)"; lb["_fontSize"] = 24; lb["_lineHeight"] = 30; lb["_styleFlags"] = 0
lb["_N$horizontalAlign"] = 0; lb["_N$verticalAlign"] = 1; lb["_N$overflow"] = 2
p[ni]["_color"] = color(248, 246, 240)
if "_color" in lb: lb["_color"] = color(248, 246, 240)
ol = comp_of(p, ni, "cc.LabelOutline")
if ol is not None: ol["_enabled"] = False

di = p_find("决策")
set_size(p[di], 58, 36); set_pos(p[di], 45.5, 0); set_anchor(p[di], 0.5, 0.5)
sp = comp_of(p, di, "cc.Sprite")
sp["_type"] = 0; sp["_sizeMode"] = 0
# 默认徽章用 resources/other/牌谱V19/休
badge_meta = json.load(open(os.path.join(ROOT, "assets/resources/other/牌谱V19/休.png.meta"), encoding="utf-8"))
sp["_spriteFrame"] = {"__uuid__": list(badge_meta["subMetas"].values())[0]["uuid"]}

ai = p_find("操作")
set_size(p[ai], 150, 40); set_pos(p[ai], 165, 0); set_anchor(p[ai], 0.5, 0.5)
lb = comp_of(p, ai, "cc.Label"); lb["_string"] = "20"; lb["_fontSize"] = 24; lb["_lineHeight"] = 30
lb["_styleFlags"] = 0; lb["_N$horizontalAlign"] = 1; lb["_N$verticalAlign"] = 1; lb["_N$overflow"] = 2
p[ai]["_color"] = color(248, 246, 240)
if "_color" in lb: lb["_color"] = color(248, 246, 240)
ol = comp_of(p, ai, "cc.LabelOutline")
if ol is not None: ol["_enabled"] = False

ri = p_find("剩余")
set_size(p[ri], 120, 40); set_pos(p[ri], 285, 0); set_anchor(p[ri], 0.5, 0.5)
lb = comp_of(p, ri, "cc.Label"); lb["_string"] = "860"; lb["_fontSize"] = 24; lb["_lineHeight"] = 30
lb["_styleFlags"] = 0; lb["_N$horizontalAlign"] = 1; lb["_N$verticalAlign"] = 1; lb["_N$overflow"] = 2
p[ri]["_color"] = color(248, 246, 240)
if "_color" in lb: lb["_color"] = color(248, 246, 240)
ol = comp_of(p, ri, "cc.LabelOutline")
if ol is not None: ol["_enabled"] = False

sep_i = p_find("V8操作分隔线")
set_size(p[sep_i], 645, 1); set_pos(p[sep_i], 0, -28.85)
sp = comp_of(p, sep_i, "cc.Sprite")
sp["_spriteFrame"] = sf("settle_paipu_sep_v19"); sp["_type"] = 0; sp["_sizeMode"] = 0

json.dump(p, open(PAIPU, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("wrote", PAIPU)

# =========================================================
# 3) panelRecordInfo.prefab：重建「牌局回顾」子树
# =========================================================
D = json.load(open(PANEL, encoding="utf-8"))
old_root = None
for _i, _o in enumerate(D):
    if isinstance(_o, dict) and _o.get("__type__") == "cc.Node" and _o.get("_name") == "牌局回顾" and _o.get("_parent") == {"__id__": 1}:
        old_root = _i; break
assert old_root is not None
old_node = D[old_root]
root_active = old_node.get("_active", False)
# templates before rebuild
TPL_NODE = copy.deepcopy(old_node)
# strip
TPL_SPRITE = copy.deepcopy(comp_of(D, find_node(D, "牌局回顾"), "cc.Sprite"))
# find templates for widget/label/labeloutline/button/toggle/layout/scroll/mask
def find_comp_of_type(tname):
    for i, o in enumerate(D):
        if isinstance(o, dict) and o.get("__type__") == tname:
            return copy.deepcopy(o)
    raise KeyError(tname)

TPL_WIDGET = copy.deepcopy(D[comp_of(D, old_root, "cc.Widget")["node"]["__id__"] if False else 0]) if False else None
# simply grab from indices known earlier via search on component's node chain
def grab_comp(node_start, tname):
    stack = [node_start]
    while stack:
        ni = stack.pop()
        for c in D[ni].get("_components", []):
            if D[c["__id__"]].get("__type__") == tname:
                return copy.deepcopy(D[c["__id__"]])
        for ch in D[ni].get("_children", []):
            stack.append(ch["__id__"])
    return None

TPL_WIDGET = grab_comp(old_root, "cc.Widget")
TPL_LABEL = grab_comp(old_root, "cc.Label")
TPL_OUTLINE = grab_comp(old_root, "cc.LabelOutline")
TPL_BUTTON = grab_comp(old_root, "cc.Button")
TPL_TOGGLE = grab_comp(old_root, "cc.Toggle")
TPL_LAYOUT = grab_comp(old_root, "cc.Layout")
TPL_SCROLL = grab_comp(old_root, "0d83fc3wRhLQ5psw1ZE2ymI")
TPL_MASK = grab_comp(old_root, "cc.Mask")
TPL_SPRITE = grab_comp(old_root, "cc.Sprite")
TPL_INFO = copy.deepcopy(D[old_node["_prefab"]["__id__"]])
print("templates", [t is not None for t in (TPL_WIDGET, TPL_LABEL, TPL_BUTTON, TPL_TOGGLE, TPL_LAYOUT, TPL_SCROLL, TPL_MASK, TPL_SPRITE)])

N = D  # append to D; prune old at end


def new_node(name, parent=None, w=100, h=100, x=0, y=0, ax=0.5, ay=0.5, active=True, opacity=255):
    ni = len(N)
    n = copy.deepcopy(TPL_NODE)
    n["_name"] = name
    n["_parent"] = {"__id__": parent} if parent is not None else None
    n["_children"] = []
    n["_components"] = []
    n["_prefab"] = {"__id__": ni + 1}  # placeholder immediately after node
    n["_active"] = active
    n["_opacity"] = opacity
    n["_color"] = color(255, 255, 255, 255)
    set_size(n, w, h); set_anchor(n, ax, ay); set_pos(n, x, y)
    info = copy.deepcopy(TPL_INFO)
    info["root"] = {"__id__": 1}; info["asset"] = {"__id__": 0}; info["fileId"] = gen_fileid()
    N.append(n); N.append(info)
    # FIX: prefab info ref must point to ni+1, already set
    if parent is not None:
        N[parent]["_children"].append({"__id__": ni})
    return ni


def add_comp(ni, tpl, **kw):
    c = copy.deepcopy(tpl)
    c["node"] = {"__id__": ni}
    c["_id"] = ""
    for k, v in kw.items():
        c[k] = v
    ci = len(N); N.append(c)
    N[ni]["_components"].append({"__id__": ci})
    return ci


def add_widget(ni, flags, top=None, bottom=None, left=None, right=None, hcenter=None, vcenter=None, ow=None, oh=None):
    w = copy.deepcopy(TPL_WIDGET)
    w["node"] = {"__id__": ni}; w["_enabled"] = True; w["alignMode"] = 1; w["_target"] = None
    w["_alignFlags"] = flags
    for k, v in [("_top", top), ("_bottom", bottom), ("_left", left), ("_right", right),
                 ("_horizontalCenter", hcenter), ("_verticalCenter", vcenter),
                 ("_originalWidth", ow), ("_originalHeight", oh)]:
        if v is not None: w[k] = v
    w["_id"] = ""
    ci = len(N); N.append(w); N[ni]["_components"].append({"__id__": ci}); return ci


def add_sprite(ni, asset, type_=0, size_mode=0, enabled=True):
    s = copy.deepcopy(TPL_SPRITE)
    s["node"] = {"__id__": ni}; s["_enabled"] = enabled; s["_spriteFrame"] = sf(asset)
    s["_type"] = type_; s["_sizeMode"] = size_mode; s["_id"] = ""
    ci = len(N); N.append(s); N[ni]["_components"].append({"__id__": ci}); return ci


def add_label(ni, text, fs, lh, bold, col, halign=1, valign=1, outline=None):
    l = copy.deepcopy(TPL_LABEL)
    l["node"] = {"__id__": ni}; l["_enabled"] = True
    l["_string"] = text; l["_fontSize"] = fs; l["_lineHeight"] = lh
    l["_styleFlags"] = 1 if bold else 0
    l["_N$horizontalAlign"] = halign; l["_N$verticalAlign"] = valign; l["_N$overflow"] = 2
    l["_N$cacheMode"] = 0; l["_batchAsBitmap"] = False
    if "_color" in l: l["_color"] = color(*col)
    ci = len(N); N.append(l); N[ni]["_components"].append({"__id__": ci})
    N[ni]["_color"] = color(*col)
    if outline is not None:
        o = copy.deepcopy(TPL_OUTLINE)
        o["node"] = {"__id__": ni}; o["_enabled"] = True
        o["_color"] = color(*outline[:4]); o["_width"] = outline[4]; o["_id"] = ""
        oi = len(N); N.append(o); N[ni]["_components"].append({"__id__": oi})
    return ci


def add_button(ni):
    b = copy.deepcopy(TPL_BUTTON)
    b["node"] = {"__id__": ni}; b["_enabled"] = True
    b["clickEvents"] = []; b["_N$transition"] = 3; b["transition"] = 3
    b["_N$target"] = {"__id__": ni}
    b["_id"] = ""
    ci = len(N); N.append(b); N[ni]["_components"].append({"__id__": ci}); return ci


def add_toggle(ni, checked):
    t = copy.deepcopy(TPL_TOGGLE)
    t["node"] = {"__id__": ni}; t["_enabled"] = True
    t["clickEvents"] = []; t["_N$transition"] = 3; t["transition"] = 3
    t["_N$target"] = {"__id__": ni}; t["_N$isChecked"] = bool(checked)
    t["toggleGroup"] = None; t["checkMark"] = None; t["checkEvents"] = []
    t["_id"] = ""
    ci = len(N); N.append(t); N[ni]["_components"].append({"__id__": ci}); return ci


def add_layout(ni, layout_type=2, resize=1, pad_t=0, pad_b=0, pad_l=0, pad_r=0, spacing_y=0, spacing_x=0, vertical_dir=1):
    l = copy.deepcopy(TPL_LAYOUT)
    l["node"] = {"__id__": ni}; l["_enabled"] = True
    l["_resize"] = resize; l["_N$layoutType"] = layout_type
    l["_N$paddingTop"] = pad_t; l["_N$paddingBottom"] = pad_b
    l["_N$paddingLeft"] = pad_l; l["_N$paddingRight"] = pad_r
    l["_N$spacingY"] = spacing_y; l["_N$spacingX"] = spacing_x
    l["_N$verticalDirection"] = vertical_dir; l["_N$horizontalDirection"] = 0
    l["_N$affectedByScale"] = False
    l["_id"] = ""
    ci = len(N); N.append(l); N[ni]["_components"].append({"__id__": ci}); return ci


# ---------- root: 牌局回顾 ----------
R = new_node("牌局回顾", parent=1, w=750, h=1624, x=0, y=0, active=root_active)
add_widget(R, 45, 0, 0, 0, 0, ow=750, oh=1624)
add_sprite(R, "settle_review_bg_v19", 0)

# ---------- title ----------
T = new_node("title", parent=R, w=750, h=172, x=0, y=667 - 86, active=True)
# 1334 基准: top=0 -> y = 667-86 = 581
add_widget(T, 1, top=0, ow=750, oh=172)
TITLE_IMG = new_node("标题图", parent=T, w=304, h=106, x=170 - 375, y=86 - 133, active=True)
add_sprite(TITLE_IMG, "settle_review_title_hg_v19", 0)
MODE = new_node("地九王", parent=T, w=242, h=78, x=(500 + 742) / 2 - 375, y=86 - 139, active=True)
add_sprite(MODE, "settle_review_mode_badge_v19", 0)
PLAT = new_node("平台", parent=T, w=100, h=30, x=0, y=0, active=False)
add_label(PLAT, "", 20, 24, False, (255, 222, 184, 255))
CLOSE = new_node("关闭上上层", parent=T, w=72, h=72, x=60 - 375, y=86 - 111, active=True)
add_button(CLOSE)

# ---------- 信息条 ----------
INFO = new_node("信息条", parent=R, w=708, h=66, x=0, y=667 - 216 - 33, active=True)
add_widget(INFO, 1, top=216, ow=708, oh=66)
add_sprite(INFO, "settle_review_infobar_v19", 0)
JACK = new_node("奖池", parent=INFO, w=110, h=34, x=(425 - 375) + 55, y=0, ax=0.5, ay=0.5, active=True)
# anchor left: 直接用 anchor=(0,0.5)，pos.x = 425-375=50
set_anchor(N[JACK], 0, 0.5); set_pos(N[JACK], 431 - 375, -1); set_size(N[JACK], 120, 34)
add_label(JACK, "0", 24, 30, False, (248, 244, 235, 255), halign=0)
MANG = new_node("芒池", parent=INFO, w=150, h=34, x=651 - 375, y=-1, active=True)
set_anchor(N[MANG], 0, 0.5); set_pos(N[MANG], 651 - 375, -1); set_size(N[MANG], 150, 34)
add_label(MANG, "60", 25, 30, True, (252, 218, 132, 255), halign=0)


# ---------- 通用滚动容器构建 ----------
def build_scroll(name, parent, w, top, bottom, content_w, pad_top, spacing_y, h_editor):
    # 在 1334 基准下初始高度
    ni = new_node(name, parent=parent, w=w, h=h_editor, x=0, y=667 - top - h_editor / 2, active=True)
    add_widget(ni, 45, top=top, bottom=bottom, left=0, right=0, ow=w, oh=h_editor)
    vi = new_node("view", parent=ni, w=w, h=h_editor, x=0, y=0, active=True)
    add_widget(vi, 45, top=0, bottom=0, left=0, right=0, ow=w, oh=h_editor)
    add_comp(vi, TPL_MASK)
    ci = new_node("content", parent=vi, w=content_w, h=0, x=0, y=h_editor / 2, ax=0.5, ay=1, active=True)
    add_widget(ci, 41, top=0, left=(w - content_w) / 2, right=(w - content_w) / 2, ow=content_w, oh=0)
    add_layout(ci, 2, 1, pad_t=pad_top, pad_b=0, spacing_y=spacing_y)
    # ScrollViewEx
    sc = copy.deepcopy(TPL_SCROLL)
    sc["node"] = {"__id__": ni}; sc["_enabled"] = True
    sc["horizontal"] = False; sc["vertical"] = True
    sc["_N$content"] = {"__id__": ci}; sc["content"] = {"__id__": ci}
    sc["scrollEvents"] = []
    sci = len(N); N.append(sc); N[ni]["_components"].append({"__id__": sci})
    return ni, vi, ci


# 回顾列表: 750 canvas, widget top311 bottom424; content 706
LIST, LIST_VIEW, LIST_CONTENT = build_scroll("回顾列表", R, 706, 311, 424, 706, 10, 18, 1334 - 311 - 424)

# 文字牌谱: widget top268 bottom424; view 750; content 750
PAIPU_SCROLL, PP_VIEW, PP_CONTENT = build_scroll("文字牌谱", R, 750, 268, 424, 750, 10, 16, 1334 - 268 - 424)
set_active(N[PAIPU_SCROLL], False)

# 三个轮次分组
GROUPS = {}
for idx in (1, 2, 3):
    expanded = idx == 1
    gh_editor = 487 if expanded else 64
    gi = new_node(str(idx), parent=PP_CONTENT, w=704, h=gh_editor, x=0, y=0, ax=0.5, ay=1, active=True)
    add_sprite(gi, "settle_paipu_round_bg_v19", 1)
    add_layout(gi, 2, 1, pad_t=0, pad_b=20 if expanded else 0, spacing_y=0)
    # 标题行
    head_h = 62 if expanded else 64
    hi = new_node("标题", parent=gi, w=704, h=head_h, x=0, y=-head_h / 2, active=True)
    add_button(hi)
    # 箭头
    ari = new_node("箭头", parent=hi, w=38, h=40, x=-309, y=-2, active=True)
    add_sprite(ari, "settle_paipu_arrow_down_v19" if expanded else "settle_paipu_arrow_right_v19", 0)
    # 轮次标题
    tti = new_node("标题文字", parent=hi, w=200, h=40, x=-279, y=-2, ax=0, ay=0.5, active=True)
    add_label(tti, ["第一轮", "第二轮", "第三轮"][idx - 1], 30, 36, True, (255, 252, 246, 255), halign=0, outline=(10, 4, 4, 160, 1))
    # 剩余钻石标题
    remi = new_node("剩余标题", parent=hi, w=170, h=32, x=344, y=3, ax=1, ay=0.5, active=True)
    add_label(remi, "剩余钻石", 21, 26, False, (238, 228, 214, 255), halign=2)
    # 分隔线
    sepi = new_node("分隔线", parent=hi, w=645, h=1, x=0, y=-head_h / 2 + 0.5, active=expanded)
    add_sprite(sepi, "settle_paipu_sep_v19", 0)
    # 行容器 list
    li = new_node("list", parent=gi, w=704, h=0, x=0, y=-head_h, ax=0.5, ay=1, active=expanded)
    add_layout(li, 2, 1, spacing_y=0)
    GROUPS[idx] = (gi, hi, li)
    if expanded:
        set_size(N[li], 704, 7 * 57.7); set_pos(N[li], 0, -head_h)

# ---------- 底部：操作 + 分页（直接挂在牌局回顾下，保持脚本约定路径 牌局回顾/操作、牌局回顾/分页） ----------
# 1624 设计：操作中心 y=1287（距底 337，底边偏移 277）；分页中心 y=1409（距底 215，底边偏移 155）
# 1334 基准初始：y = -(667 - (1334 - bottom_center_dist))
OPS = new_node("操作", parent=R, w=750, h=120, x=0, y=337 - 667, active=True)
add_widget(OPS, 4, bottom=277, ow=750, oh=120)
# 牌局回顾 Toggle（回顾态 gold on，尺寸/位置取 hg ROI）
TAB_HG = new_node("牌局回顾", parent=OPS, w=326, h=106, x=215 - 375, y=0, active=True)
add_sprite(TAB_HG, "settle_tab_hg_on_v19", 0)
add_toggle(TAB_HG, True)
# 文字牌谱 Toggle（回顾态 off，pp off ROI 中心 (546,1284)）
TAB_PP = new_node("文字牌谱", parent=OPS, w=322, h=108, x=546 - 375, y=1287 - 1284, active=True)
add_sprite(TAB_PP, "settle_tab_pp_off_v19", 0)
add_toggle(TAB_PP, False)

PAGER = new_node("分页", parent=R, w=750, h=120, x=0, y=215 - 667, active=True)
add_widget(PAGER, 4, bottom=155, ow=750, oh=120)
for nm, px, asset in [("首页", 82 - 375, "settle_pg_first_v19"), ("上一页", 182 - 375, "settle_pg_prev_v19"),
                      ("下一页", 568 - 375, "settle_pg_next_v19"), ("尾页", 669 - 375, "settle_pg_last_v19")]:
    bi = new_node(nm, parent=PAGER, w=84, h=84, x=px, y=0, active=True)
    add_sprite(bi, asset, 0)
    add_button(bi)
PILL = new_node("页码底", parent=PAGER, w=278, h=76, x=0, y=0, active=True)
add_sprite(PILL, "settle_page_pill_v19", 0)
PAGENUM = new_node("页码", parent=PAGER, w=200, h=44, x=0, y=0, active=True)
add_label(PAGENUM, "1 / 83", 30, 36, True, (252, 248, 240, 255), halign=1, outline=(8, 3, 4, 170, 1))
DOTS = new_node("页脚圆点", parent=PAGER, w=68, h=24, x=0, y=-62, active=True)
add_sprite(DOTS, "settle_page_dots_v19", 0)

# ---------- V19资源（隐藏缓存标题贴图） ----------
RES = new_node("V19资源", parent=R, w=100, h=100, x=0, y=0, active=False)
R1 = new_node("标题_回顾", parent=RES, w=304, h=106, x=0, y=0, active=True)
add_sprite(R1, "settle_review_title_hg_v19", 0)
R2 = new_node("标题_文字", parent=RES, w=304, h=106, x=0, y=0, active=True)
add_sprite(R2, "settle_review_title_pp_v19", 0)
for _k, _asset in [("模式徽标_回顾", "settle_review_mode_badge_v19"), ("模式徽标_文字", "settle_review_mode_badge_pp_v19"),
                   ("标签_回顾开", "settle_tab_hg_on_v19"), ("标签_回顾关", "settle_tab_hg_off_v19"),
                   ("标签_文字关", "settle_tab_pp_off_v19"), ("标签_文字开", "settle_tab_pp_on_v19"),
                   ("箭头_展开", "settle_paipu_arrow_down_v19"), ("箭头_收起", "settle_paipu_arrow_right_v19")]:
    _n = new_node(_k, parent=RES, w=100, h=40, x=0, y=0, active=True)
    add_sprite(_n, _asset, 0)

# replace old root child
ch = N[1]["_children"]
for i, r in enumerate(ch):
    if r["__id__"] == old_root:
        ch[i] = {"__id__": R}
        break
else:
    raise RuntimeError("old 牌局回顾 not in parent children")

# ---------- 清理不可达对象并重编号 ----------
reachable = []
seen = set()

def visit(idx):
    if idx in seen: return
    seen.add(idx); reachable.append(idx)
    o = N[idx]
    if isinstance(o, dict):
        if "__id__" in o and isinstance(o["__id__"], int) and len(o) == 1:
            visit(o["__id__"]); return
        for v in o.values():
            walk_val(v)
    elif isinstance(o, list):
        for v in o: walk_val(v)

def walk_val(v):
    if isinstance(v, dict):
        if "__id__" in v and isinstance(v["__id__"], int) and len(v) == 1:
            visit(v["__id__"])
        else:
            for vv in v.values(): walk_val(vv)
    elif isinstance(v, list):
        for vv in v: walk_val(vv)

visit(0); visit(1)
order = sorted(set(reachable))
remap = {old: new for new, old in enumerate(order)}
new_list = []
for old in order:
    o = copy.deepcopy(N[old])
    def fix(v):
        if isinstance(v, dict):
            if "__id__" in v and isinstance(v["__id__"], int):
                v["__id__"] = remap[v["__id__"]]
            for vv in v.values(): fix(vv)
        elif isinstance(v, list):
            for vv in v: fix(vv)
    fix(o)
    new_list.append(o)
# check root prefab info root/assets refs
json.dump(new_list, open(PANEL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("wrote panelRecordInfo.prefab objects", len(N), "->", len(new_list))
print("new root idx", remap[R], "title", remap[TITLE_IMG], "pager", remap[PAGER])