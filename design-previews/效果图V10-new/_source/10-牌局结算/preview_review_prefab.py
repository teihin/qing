# -*- coding: utf-8 -*-
"""按实际 Prefab 节点树 + 正式切图 自绘牌局回顾预览（750x1624 / 750x1334），用于布局校验。"""
import os, json, glob
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
REC = json.load(open(os.path.join(ROOT, "assets/resources/UI/panelRecordInfo.prefab"), encoding="utf-8"))
ROW = json.load(open(os.path.join(ROOT, "assets/resources/Prefabs/回顾对象2.prefab"), encoding="utf-8"))

# uuid(spriteFrame) -> png path
SF2PNG = {}
for base in ["assets/V10/10-牌局结算/settle", "assets/V10/10-牌局结算/review"]:
    for mp in glob.glob(os.path.join(ROOT, base, "*.png.meta")):
        meta = json.load(open(mp, encoding="utf-8"))
        for sub in meta.get("subMetas", {}).values():
            SF2PNG[sub["uuid"]] = mp[:-5]

SETTLE_BG = os.path.join(ROOT, "assets/V10/10-牌局结算/settle/settle_bg.png")


def find(d, idx, name):
    for c in d[idx].get("_children") or []:
        if d[c["__id__"]].get("_name") == name:
            return c["__id__"]
    return None


def comp(d, idx, typ):
    for c in d[idx].get("_components") or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ:
            return o
    return None


def label_render(im, txt, cx, cy, size, color, halign=1, line=None, outline=None):
    if txt is None or str(txt) == "":
        return
    font = ImageFont.truetype(FONT, int(round(size)))
    d = ImageDraw.Draw(im)
    anch = "mm" if halign == 1 else ("lm" if halign == 0 else "rm")
    # LabelOutline
    ol = comp_dummy.get("outline") if False else None
    if ol:
        d.text((cx, cy + ol[1]), txt, font=font, fill=ol[0], anchor=anch)
    d.text((cx, cy), txt, font=font, fill=color, anchor=anch)


def draw_node(d, idx, im, ox, oy, active=True, state="开牌", bank="闲家", sample=None, overrides=None, is_row=False):
    n = d[idx]
    act = active and n.get("_active", True)
    if overrides and idx in overrides.get("force_active", {}):
        act = overrides["force_active"][idx]
    if overrides and idx in overrides.get("force_inactive", {}):
        act = False
    if not act:
        return
    tr = n["_trs"]["array"]
    lx, ly = tr[0], tr[1]
    sx = ox + lx
    sy = oy - ly
    w = n["_contentSize"]["width"]; h = n["_contentSize"]["height"]
    ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
    # sprite
    sp = comp(d, idx, "cc.Sprite")
    if sp and sp.get("_enabled", True) and sp.get("_spriteFrame"):
        u = sp["_spriteFrame"].get("__uuid__")
        p = SF2PNG.get(u)
        if p:
            simg = Image.open(p).convert("RGBA")
            if sp.get("_sizeMode", 0) == 0 and (abs(simg.width - w) > 0.5 or abs(simg.height - h) > 0.5):
                simg = simg.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS)
            x0 = int(round(sx - w * ax)); y0 = int(round(sy - h * ay))
            # color tint
            c = sp.get("_color")
            if c and (c.get("r", 255) != 255 or c.get("g", 255) != 255 or c.get("b", 255) != 255):
                r, g, b, a = simg.split()
                r = r.point(lambda v: int(v * c["r"] / 255))
                g = g.point(lambda v: int(v * c["g"] / 255))
                b = b.point(lambda v: int(v * c["b"] / 255))
                simg = Image.merge("RGBA", (r, g, b, a))
            im.alpha_composite(simg, (x0, y0)) if 0 <= x0 and 0 <= y0 and x0 + simg.width <= im.width and y0 + simg.height <= im.height else im.paste(simg, (x0, y0), simg)
    # label
    lb = comp(d, idx, "cc.Label")
    if lb:
        txt = lb.get("string", "")
        if is_row and idx == ROW_BY_NAME.get("name"):
            txt = sample["name"]
        if is_row and idx == ROW_BY_NAME.get("score"):
            txt = sample["score"]
        if is_row and idx == ROW_BY_NAME.get("l1"):
            txt = sample.get("extra", "")
        if is_row and idx == ROW_BY_NAME.get("l3"):
            txt = sample["bet"]
        col = lb.get("_color") or n.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
        cc = (col.get("r", 255), col.get("g", 255), col.get("b", 255), col.get("a", 255))
        if is_row and idx == ROW_BY_NAME.get("score"):
            cc = sample.get("score_color", cc)
        if is_row and idx in (ROW_BY_NAME.get("type1"), ROW_BY_NAME.get("type2")):
            txt = sample["points"][0 if idx == ROW_BY_NAME.get("type1") else 1]
        outline = None
        ol = comp(d, idx, "cc.LabelOutline")
        if ol:
            oc = ol.get("_color", {})
            outline = ((oc.get("r", 0), oc.get("g", 0), oc.get("b", 0), oc.get("a", 255)), ol.get("_width", 1))
        draw_text_outlined(im, txt, sx, sy, lb.get("_fontSize", 24), cc, lb.get("_N$horizontalAlign", 1), outline)
    # children
    for c in n.get("_children") or []:
        draw_node(d, c["__id__"], im, sx, sy, act, state, bank, sample, overrides, is_row)


def draw_text_outlined(im, txt, cx, cy, size, color, halign, outline):
    if txt is None or str(txt) == "":
        return
    font = ImageFont.truetype(FONT, int(round(size)))
    d = ImageDraw.Draw(im)
    anch = "mm" if halign == 1 else ("lm" if halign == 0 else "rm")
    if outline:
        oc, ow = outline
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    d.text((cx + dx, cy + dy), str(txt), font=font, fill=oc, anchor=anch)
    d.text((cx, cy), str(txt), font=font, fill=color[:3], anchor=anch)


ROW_BY_NAME = {}


def init_row_names():
    for i, o in enumerate(ROW):
        if o.get("__type__") == "cc.Node" and o.get("_name") in ("name", "score", "1", "2", "3", "牌型1", "牌型2"):
            ROW_BY_NAME.setdefault(o["_name"], i)
    ROW_BY_NAME["l1"] = find(ROW, find(ROW, 1, "list"), "1")
    ROW_BY_NAME["l2"] = find(ROW, find(ROW, 1, "list"), "2")
    ROW_BY_NAME["l3"] = find(ROW, find(ROW, 1, "list"), "3")


init_row_names()

# 找 review 子树
review_idx = None
for i, o in enumerate(REC):
    if o.get("__type__") == "cc.Node" and o.get("_name") == "牌局回顾":
        if find(REC, i, "回顾列表") is not None and find(REC, i, "V10资源") is not None:
            review_idx = i; break

SAMPLES = [
    dict(avatar="头像01.png", name="帝王洁具张军", dealer=True, state="开牌", points=("8点", "天杠"),
         hands=[[(2, 10), (2, 8)], [(3, 12), (3, 8)]], score="0", bet="下注:48", score_color=(255, 242, 216, 255)),
    dict(avatar="头像12.png", name="补BABA", dealer=False, state="弃牌", points=None, hands=None,
         score="-1", bet="下注:1", score_color=(100, 235, 168, 255)),
    dict(avatar="头像11.png", name="花季記憶", dealer=False, state="弃牌", points=None, hands=None,
         score="-1", bet="下注:1", score_color=(100, 235, 168, 255)),
    dict(avatar="头像04.png", name="奋斗", dealer=False, state="开牌", points=("9点", "地杠"),
         hands=[[(1, 6), (2, 3)], [(1, 8), (2, 2)]], score="+14", bet="下注:48", score_color=(255, 216, 128, 255)),
]


def render(H, out):
    im = Image.open(SETTLE_BG).convert("RGBA").resize((750, H), Image.LANCZOS)
    # review children screen layout
    # title: top 0..130, center (375,65)
    title = find(REC, review_idx, "title")
    # 强制激活标题动态节点便于预览
    ov = {"force_active": {find(REC, title, "奖池标题"): True, find(REC, title, "奖池"): True,
                           find(REC, title, "芒池"): True, find(REC, title, "芒果标题"): True}, "force_inactive": {}}
    # 设置奖池/芒池文案
    set_label_text(REC, find(REC, title, "奖池"), "0")
    set_label_text(REC, find(REC, title, "芒池"), "12")
    # infobar 先画，title 的动态奖池/芒果叠加在信息条上（与 prefab 子节点顺序一致）
    ib = find(REC, review_idx, "信息条")
    draw_node_at(REC, ib, im, 24, 144)
    draw_root_at(REC, title, im, 375, 65, overrides=ov)
    # list + rows
    lst_top = 248; lst_bottom = H - 308
    row_h = 256; gap = 14
    for i, s in enumerate(SAMPLES):
        y0 = lst_top + i * (row_h + gap)
        if y0 >= lst_bottom - 2:
            break
        row_im = Image.new("RGBA", (750, H), (0, 0, 0, 0))
        draw_row(s, row_im, 375, y0 + 128)
        im.alpha_composite(row_im.crop((0, 0, 750, min(H, lst_bottom))) if y0 + row_h > lst_bottom else row_im)
    # ops bottom 206
    ops = find(REC, review_idx, "操作")
    draw_root_at(REC, ops, im, 375, H - 206 - 39)
    # 分页 bottom 68 height 92
    pg = find(REC, review_idx, "分页")
    draw_root_at(REC, pg, im, 375, H - 68 - 46)
    im.convert("RGB").save(out)
    print("saved", out, im.size)


def set_label_text(d, idx, txt):
    c = comp(d, idx, "cc.Label")
    if c: c["string"] = txt


def draw_root_at(d, idx, im, cx, cy, overrides=None):
    n = d[idx]
    old = list(n["_trs"]["array"][:2]); olda = dict(n.get("_anchorPoint", {"x": 0.5, "y": 0.5}))
    n["_trs"]["array"][0] = 0; n["_trs"]["array"][1] = 0
    n["_anchorPoint"] = {"x": 0.5, "y": 0.5}
    draw_node(d, idx, im, cx, cy, True, overrides=overrides)
    n["_trs"]["array"][0] = old[0]; n["_trs"]["array"][1] = old[1]
    n["_anchorPoint"] = olda


def draw_node_at(d, idx, im, left, top):
    n = d[idx]; w = n["_contentSize"]["width"]; h = n["_contentSize"]["height"]
    draw_root_at(d, idx, im, left + w / 2, top + h / 2)


def draw_row(s, im, cx, cy):
    d = ROW
    root = 1
    n = d[root]
    # 按状态/庄家/弃牌设置 active
    is_dealer = s["dealer"]; is_discard = s["points"] is None
    fa = {}; fi = {}
    for nm, on in (("底_庄", is_dealer), ("底_开牌", (not is_dealer) and (not is_discard)),
                   ("底_弃牌", (not is_dealer) and is_discard),
                   ("环_开牌", (not is_dealer) and (not is_discard)),
                   ("环_弃牌", (not is_dealer) and is_discard)):
        idx = find(d, root, nm)
        if idx is not None:
            (fa if on else fi)[idx] = on
    ringD = find(d, root, "V7头像框")
    (fa if is_dealer else fi)[ringD] = is_dealer
    zhuang = find(d, root, "庄"); (fa if is_dealer else fi)[zhuang] = is_dealer
    state = find(d, root, "state")
    st_open = find(d, state, "state_open"); st_dis = find(d, state, "state_discard"); st_res = find(d, state, "state_rest")
    (fa if s["state"] == "开牌" else fi)[st_open] = (s["state"] == "开牌")
    (fa if s["state"] == "弃牌" else fi)[st_dis] = (s["state"] == "弃牌")
    fi[st_res] = False
    # score active + hide list2
    score = find(d, root, "score"); fa[score] = True
    l2 = ROW_BY_NAME["l2"]; fi[l2] = False
    if s.get("extra"): fa[ROW_BY_NAME["l1"]] = True
    else: fi[ROW_BY_NAME["l1"]] = True
    # type labels active for open
    for nm in ("牌型1", "牌型2"):
        idx = ROW_BY_NAME[nm]
        (fa if not is_discard else fi)[idx] = not is_discard
    hand_probe = find(d, root, "手牌")
    for gn in (find(d, hand_probe, "牌组1"), find(d, hand_probe, "牌组2")):
        for ci in d[gn].get("_children") or []:
            cardn = d[ci["__id__"]]
            fi[ci["__id__"]] = True
            for sub in cardn.get("_children") or []:
                fi[sub["__id__"]] = True
    ov = {"force_active": fa, "force_inactive": fi}
    # 取节点树子节点索引：渲染 row root 于 (cx,cy) 作为 root 中心
    # draw_node 中 ox,oy 是父节点坐标，root 的本地 tr=(0,0)；这里把 ox,oy 设为 cx,cy 并临时设 root tr=0
    oldtr = list(d[root]["_trs"]["array"][:2]); olda = dict(d[root]["_anchorPoint"])
    d[root]["_trs"]["array"][0] = 0; d[root]["_trs"]["array"][1] = 0
    d[root]["_anchorPoint"] = {"x": 0.5, "y": 0.5}
    # 先画根背景（draw_node 会按 root 的 active；root tr 0）
    # 但 draw_node 会把 root 坐标算作 ox+0, oy-0，即 (cx,cy)
    draw_node(d, root, im, cx, cy, True, s["state"], "庄家" if is_dealer else "闲家", s, ov, True)
    # 手牌：手牌节点局部坐标 (0,0)，手牌父坐标屏幕 (cx,cy)
    hand = find(d, root, "手牌")
    g1 = find(d, hand, "牌组1"); g2 = find(d, hand, "牌组2")
    if s["points"]:
        # 4 张牌
        gx = [-85, 123]
        for gi, gn in ((0, g1), (1, g2)):
            for ci in range(2):
                suit, rank = s["hands"][gi][ci]
                cxp = cx + gx[gi] + (-47 if ci == 0 else 47)
                cyp = cy - (-1)  # screen cy - local y(-1) = cy+1
                face = os.path.join(ROOT, f"assets/resources/pk2/{suit}_{rank}a.png")
                if os.path.exists(face):
                    im.alpha_composite(Image.open(face).convert("RGBA").resize((86, 114), Image.LANCZOS),
                                       (int(cxp - 43), int(cyp - 57)))
                bar = (248, 214, 72, 255) if gi == 0 else (255, 78, 86, 255)
                ImageDraw.Draw(im).rounded_rectangle((cxp - 21, cyp - 71 - 2.5, cxp + 21, cyp - 71 + 2.5), 2, fill=bar)
    else:
        # 两张牌背居中 local x=19 => screen cx+19
        cb = Image.open(os.path.join(ROOT, "assets/V10/10-牌局结算/review/review_card_back.png")).convert("RGBA").resize((86, 114), Image.LANCZOS)
        for ci in range(2):
            cxp = cx + 19 + (-47 if ci == 0 else 47)
            cyp = cy + 1
            im.alpha_composite(cb, (int(cxp - 43), int(cyp - 57)))
    # 头像（绘制在环下方：先环后头像会被环盖？环中心是透明孔；画头像先，再叠环？实际 prefab 顺序 head 前, 环后 → 环在上但中心透明）
    # 由于 draw_node 已把环和 head/img(空白占位)画了；这里把头像一个贴到头像圆上
    av = Image.open(os.path.join(ROOT, "assets/resources/avatars", s["avatar"])).convert("RGBA")
    R = 51; size = R * 2
    av = av.resize((size * 2, size * 2), Image.LANCZOS)
    mask = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 2 - 1, size * 2 - 1), fill=255)
    avp = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0)); avp.paste(av, (0, 0), mask)
    avp = avp.resize((size, size), Image.LANCZOS)
    acx = cx - 273; acy = cy - 34
    im.alpha_composite(avp, (int(acx - R), int(acy - R)))
    # 重画：头像要在环下面，但环透明孔没问题，这里贴头像会覆盖环中心；再补一圈环? 简单可接受
    # 重新画环在头像上
    ring_png = "review_ring_dealer" if is_dealer else ("review_ring_discard" if is_discard else "review_ring_open")
    ring = Image.open(os.path.join(ROOT, "assets/V10/10-牌局结算/review", ring_png + ".png")).convert("RGBA")
    im.alpha_composite(ring, (int(acx - 63), int(acy - 63)))
    d[root]["_trs"]["array"][0] = oldtr[0]; d[root]["_trs"]["array"][1] = oldtr[1]
    d[root]["_anchorPoint"] = olda


if __name__ == "__main__":
    render(1624, "/tmp/review_prefab_1624.png")
    render(1334, "/tmp/review_prefab_1334.png")