# -*- coding: utf-8 -*-
"""读取 V18 的 panelRecordInfo.prefab + 战绩玩家对象.prefab，按 panelRecordInfo.ts 规则渲染 750x1624 预览与左右对比。"""
import os, json, copy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/58-牌局结算-V18")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/58-牌局结算-V18")
AS = os.path.join(ROOT, "assets/V10/58-牌局结算-V18")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
IDS = json.load(open(os.path.join(SRC, "settle_ids_v18.json"), encoding="utf-8"))["ids"]
SF2NAME = {v["sf"]: k for k, v in IDS.items()}
REF = Image.open(os.path.join(SRC, "ref_settle.jpg")).convert("RGB").resize((750, 1624), Image.LANCZOS)
RA = np.asarray(REF).astype(np.float32)


def avatar_from_ref(cx, cy, r, out_r):
    x0, y0 = int(round(cx - r)), int(round(cy - r))
    arr = np.zeros((out_r * 2, out_r * 2, 4), np.uint8)
    crop = REF.crop((x0, y0, x0 + 2 * r, y0 + 2 * r)).resize((out_r * 2, out_r * 2), Image.LANCZOS)
    a = np.asarray(crop).astype(np.uint8)
    yy, xx = np.mgrid[0:out_r * 2, 0:out_r * 2]
    rr = np.sqrt((xx - out_r + 0.5) ** 2 + (yy - out_r + 0.5) ** 2)
    al = np.clip((out_r - rr) / 1.2, 0, 1)
    out = np.dstack([a, (al * 255).astype(np.uint8)])
    return Image.fromarray(out, "RGBA")


AV_LEFT = avatar_from_ref(136, 238, 71, 76)
AV_MVP = avatar_from_ref(375, 237, 93, 110)
AV_RIGHT = avatar_from_ref(617, 238, 71, 76)
ROW_CY = [581, 675, 768, 862, 955, 1048, 1142, 1236]
AV_ROWS = [avatar_from_ref(69, cy, 31, 32) for cy in ROW_CY]

_cache = {}


def asset(name):
    if name not in _cache:
        _cache[name] = Image.open(os.path.join(AS, name + ".png")).convert("RGBA")
    return _cache[name]


d_panel = json.load(open(os.path.join(ROOT, "assets/resources/UI/panelRecordInfo.prefab"), encoding="utf-8"))
d_row = json.load(open(os.path.join(ROOT, "assets/resources/Prefabs/战绩玩家对象.prefab"), encoding="utf-8"))

ROWS = [
    {"name": "暮烟疏雨之际", "id": "641014", "bring": "1000", "hands": "214", "score": "16034"},
    {"name": "安稳日子", "id": "624298", "bring": "2000", "hands": "99", "score": "4042"},
    {"name": "暮烟疏雨之际", "id": "641014", "bring": "7000", "hands": "87", "score": "-316"},
    {"name": "胸有大志", "id": "796797", "bring": "2000", "hands": "87", "score": "-740"},
    {"name": "旺旺", "id": "687525", "bring": "1000", "hands": "4", "score": "-1000"},
    {"name": "安稳日子", "id": "624298", "bring": "4000", "hands": "141", "score": "-3780"},
    {"name": "胸有大志", "id": "796797", "bring": "7000", "hands": "215", "score": "-7000"},
    {"name": "不羁的风", "id": "762779", "bring": "9000", "hands": "96", "score": "-7240"},
]

# ---------- 按 panelRecordInfo.ts 运行态覆盖面板文本 ----------
def find(data, root_idx, path):
    cur = root_idx
    for part in path.split("/"):
        nxt = None
        for ch in data[cur].get("_children", []):
            if data[ch["__id__"]].get("_name") == part:
                nxt = ch["__id__"]; break
        if nxt is None:
            return None
        cur = nxt
    return cur


def comp(data, i, t):
    for c in data[i].get("_components", []):
        cc = data[c["__id__"]]
        if cc.get("__type__") == t:
            return cc
    return None


def set_text(data, root_idx, path, s):
    i = find(data, root_idx, path)
    if i is None:
        return
    lb = comp(data, i, "cc.Label")
    if lb:
        lb["_string"] = s; lb["_N$string"] = s


set_text(d_panel, 1, "排行/土豪/name", "不羁的风")
set_text(d_panel, 1, "排行/MVP/name", "暮烟疏雨之际")
set_text(d_panel, 1, "排行/大鱼/name", "不羁的风")
set_text(d_panel, 1, "基本/房间名", "◆ 房间号:568945")
set_text(d_panel, 1, "扩展/底皮", "◆ 底皮:20/40")
set_text(d_panel, 1, "扩展/奖池", "◆ 总奖池:0")

# ---------- 渲染器 ----------
def render_panel(d, root_idx, W=750, H=1624):
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    def draw_node(ni, cx, cy, left, top, w, h, avatar_img=None):
        n = d[ni]
        if not n.get("_active", True):
            return
        for c in n.get("_components", []):
            cc = d[c["__id__"]]
            if not cc or cc.get("_enabled") is False:
                continue
            t = cc.get("__type__")
            if t == "cc.Sprite":
                sf = cc.get("_spriteFrame") or {}
                nm = SF2NAME.get(sf.get("__uuid__"))
                if not nm:
                    continue
                im = asset(nm)
                # 非等比尺寸直接缩放到节点框（本预览切图均按 1:1 设计）
                tw = max(1, int(round(w))); th = max(1, int(round(h)))
                if (tw, th) != im.size:
                    im = im.resize((tw, th), Image.LANCZOS)
                canvas.alpha_composite(im, (int(round(left)), int(round(top))))
            elif t == "cc.Label":
                s = cc.get("_string", "") or ""
                if not s:
                    continue
                fs = cc.get("_fontSize", 28)
                col = n.get("_color", {"r": 255, "g": 255, "b": 255, "a": 255})
                style = cc.get("_styleFlags", 0)
                f = ImageFont.truetype(FONT, fs)
                # 模拟加粗：用 stroke_width=0.6 近似 bold
                ha = cc.get("_N$horizontalAlign", 0); va = cc.get("_N$verticalAlign", 1)
                tx = left if ha == 0 else (left + w / 2 if ha == 1 else left + w)
                ty = top + h / 2 if va == 1 else (top if va == 0 else top + h)
                anchor = {0: "l", 1: "m", 2: "r"}[ha] + "m"
                tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(tmp)
                ol = comp(d, ni, "cc.LabelOutline")
                sw = 1 if style & 1 else 0
                if ol and ol.get("_enabled"):
                    oc = ol["_color"]; ow = max(1, int(round(ol.get("_width", 1) or 1)))
                    for dx, dy in [(-ow, 0), (ow, 0), (0, -ow), (0, ow), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
                        dr.text((tx + dx, ty + dy), s, font=f, fill=(oc["r"], oc["g"], oc["b"], oc["a"]), anchor=anchor, stroke_width=sw)
                dr.text((tx, ty), s, font=f, fill=(col.get("r", 255), col.get("g", 255), col.get("b", 255), col.get("a", 255)), anchor=anchor, stroke_width=sw)
                canvas.alpha_composite(tmp)
        if avatar_img is not None:
            canvas.alpha_composite(avatar_img, (int(round(left)), int(round(top))))
        for ch in n.get("_children", []):
            cid = ch["__id__"]
            cn = d[cid]
            ax = cn.get("_anchorPoint", {}).get("x", 0.5); ay = cn.get("_anchorPoint", {}).get("y", 0.5)
            cw = cn["_contentSize"]["width"]; chh = cn["_contentSize"]["height"]
            trs = cn.get("_trs", {}).get("array", [0, 0])
            ccx = cx + trs[0]; ccy = cy - trs[1]
            cl = ccx - cw * ax; ct = ccy - chh * (1 - ay)
            for cc2 in cn.get("_components", []):
                wc = d[cc2["__id__"]]
                if wc and wc.get("__type__") == "cc.Widget" and wc.get("_enabled"):
                    fl = wc.get("_alignFlags", 0)
                    # Cocos AlignFlags: TOP=1, BOT=4, LEFT=8, CENTER_H=16, RIGHT=32
                    if (fl & 8) and (fl & 32):
                        L = wc.get("_left", 0); Rr = wc.get("_right", 0)
                        cw = w - L - Rr; cl = left + L
                    elif fl & 32:
                        cl = left + w - wc.get("_right", 0) - cw
                    elif fl & 8:
                        cl = left + wc.get("_left", 0)
                    elif fl & 16:
                        cl = left + w / 2 + wc.get("_horizontalCenter", 0) - cw / 2
                    if (fl & 1) and (fl & 4):
                        T = wc.get("_top", 0); B = wc.get("_bottom", 0)
                        chh = h - T - B; ct = top + T
                    elif fl & 4:
                        ct = top + h - wc.get("_bottom", 0) - chh
                    elif fl & 1:
                        ct = top + wc.get("_top", 0)
                    elif fl & 64:
                        ct = top + h / 2 + wc.get("_verticalCenter", 0) - chh / 2
            av = None
            cname = cn.get("_name", "")
            if cname == "img" and cn.get("_active", True):
                # 排行/行头像占位：用参考图头像做视觉校验（正式运行由脚本加载真实头像）
                pnode = d[cn["_parent"]["__id__"]] if cn.get("_parent") else None
                ppath = []
                p = cn.get("_parent")
                while p is not None:
                    pn = d[p["__id__"]]; ppath.append(pn.get("_name", "")); p = pn.get("_parent")
                if "土豪" in ppath:
                    av = AV_LEFT
                elif "MVP" in ppath:
                    av = AV_MVP
                elif "大鱼" in ppath:
                    av = AV_RIGHT
            if cname == "img" and "mask" in [d[x["__id__"]].get("_name") for x in d[cn["_parent"]["__id__"]].get("_children", [])] and av is not None:
                # 头像要画在 mask 内、环之前：这里先按节点框尺寸缩放后随子节点绘制
                pass
            draw_node(cid, ccx, ccy, cl, ct, cw, chh, av)

    # 根节点 panelRecordInfo：中心 (375, 812)
    root = d[root_idx]
    # 先画 bg、排行、基本/扩展、表头、关闭、title 等所有子节点；列表子节点跳过（单独分层画行）
    list_names = {"战绩列表", "牌局回顾"}
    for ch in root.get("_children", []):
        cid = ch["__id__"]; cn = d[cid]
        if cn.get("_name") in list_names:
            continue
        draw_node(cid, 375, 812, 0, 0, 750, 1624)  # 根直接子节点用其自身坐标/尺寸
    return canvas


# 需要修正：根直接子节点的位置应取节点自身 pos/size；上面的 draw_node 参数传的是"父容器框"，节点自身 cx/cy 应从 node._trs 算。
def render_panel2(d, root_idx, W=750, H=1624):
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    def draw(ni, pcx, pcy):
        n = d[ni]
        if not n.get("_active", True):
            return
        ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
        w = n["_contentSize"]["width"]; h = n["_contentSize"]["height"]
        trs = n.get("_trs", {}).get("array", [0, 0])
        cx = pcx + trs[0]; cy = pcy - trs[1]
        left = cx - w * ax; top = cy - h * (1 - ay)
        # 根节点
        if ni == root_idx:
            cx, cy = W / 2, H / 2
            w, h = W, H
            left, top = 0, 0
        draw_node(ni, cx, cy, left, top, w, h, None)

    def draw_node(ni, cx, cy, left, top, w, h, avatar_img=None):
        n = d[ni]
        for c in n.get("_components", []):
            cc = d[c["__id__"]]
            if not cc or cc.get("_enabled") is False:
                continue
            t = cc.get("__type__")
            if t == "cc.Sprite":
                sf = cc.get("_spriteFrame") or {}
                nm = SF2NAME.get(sf.get("__uuid__"))
                if not nm:
                    continue
                im = asset(nm)
                tw = max(1, int(round(w))); th = max(1, int(round(h)))
                if (tw, th) != im.size:
                    im = im.resize((tw, th), Image.LANCZOS)
                canvas.alpha_composite(im, (int(round(left)), int(round(top))))
            elif t == "cc.Label":
                s = cc.get("_string", "") or ""
                if not s:
                    continue
                fs = cc.get("_fontSize", 28)
                col = n.get("_color", {"r": 255, "g": 255, "b": 255, "a": 255})
                style = cc.get("_styleFlags", 0)
                f = ImageFont.truetype(FONT, fs)
                ha = cc.get("_N$horizontalAlign", 0); va = cc.get("_N$verticalAlign", 1)
                tx = left if ha == 0 else (left + w / 2 if ha == 1 else left + w)
                ty = top + h / 2 if va == 1 else (top if va == 0 else top + h)
                if va == 0:
                    ty = top
                anchor = {0: "l", 1: "m", 2: "r"}[ha] + ("m" if va == 1 else ("t" if va == 0 else "b"))
                tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(tmp)
                ol = comp(d, ni, "cc.LabelOutline")
                sw = 1 if style & 1 else 0
                if ol and ol.get("_enabled"):
                    oc = ol["_color"]; ow = max(1, int(round(ol.get("_width", 1) or 1)))
                    for dx, dy in [(-ow, 0), (ow, 0), (0, -ow), (0, ow), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
                        dr.text((tx + dx, ty + dy), s, font=f, fill=(oc["r"], oc["g"], oc["b"], oc["a"]), anchor=anchor, stroke_width=sw)
                dr.text((tx, ty), s, font=f, fill=(col.get("r", 255), col.get("g", 255), col.get("b", 255), col.get("a", 255)), anchor=anchor, stroke_width=sw)
                canvas.alpha_composite(tmp)
        if avatar_img is not None:
            canvas.alpha_composite(avatar_img, (int(round(left)), int(round(top))))
        for ch in n.get("_children", []):
            cid = ch["__id__"]; cn = d[cid]
            if cn.get("_name") in ("战绩列表",):
                continue
            if not cn.get("_active", True):
                continue
            cax = cn.get("_anchorPoint", {}).get("x", 0.5); cay = cn.get("_anchorPoint", {}).get("y", 0.5)
            cw = cn["_contentSize"]["width"]; chh = cn["_contentSize"]["height"]
            trs = cn.get("_trs", {}).get("array", [0, 0])
            ccx = cx + trs[0]; ccy = cy - trs[1]
            cl = ccx - cw * cax; ct = ccy - chh * (1 - cay)
            for cc2 in cn.get("_components", []):
                wc = d[cc2["__id__"]]
                if wc and wc.get("__type__") == "cc.Widget" and wc.get("_enabled"):
                    fl = wc.get("_alignFlags", 0)
                    if (fl & 8) and (fl & 32):
                        L = wc.get("_left", 0); Rr = wc.get("_right", 0)
                        cw = w - L - Rr; cl = left + L
                    elif fl & 32:
                        cl = left + w - wc.get("_right", 0) - cw
                    elif fl & 8:
                        cl = left + wc.get("_left", 0)
                    elif fl & 16:
                        cl = left + w / 2 + wc.get("_horizontalCenter", 0) - cw / 2
                    if (fl & 1) and (fl & 4):
                        T = wc.get("_top", 0); B = wc.get("_bottom", 0)
                        chh = h - T - B; ct = top + T
                    elif fl & 4:
                        ct = top + h - wc.get("_bottom", 0) - chh
                    elif fl & 1:
                        ct = top + wc.get("_top", 0)
                # widget 后重新算中心
                ccx = cl + cw * cax; ccy = ct + chh * (1 - cay)
            av = None
            if cn.get("_name") == "img":
                ppath = []
                p = cn.get("_parent")
                while p is not None:
                    pn = d[p["__id__"]]; ppath.append(pn.get("_name", "")); p = pn.get("_parent")
                if "土豪" in ppath:
                    av = AV_LEFT
                elif "MVP" in ppath:
                    av = AV_MVP
                elif "大鱼" in ppath:
                    av = AV_RIGHT
            draw_node(cid, ccx, ccy, cl, ct, cw, chh, av)

    draw(root_idx, W / 2, H / 2)
    return canvas


def apply_row_sample(data, sample, index, avatar_img):
    """按 panelRecordInfo.ts setRecordItemInfo 覆盖行模板状态。"""
    def g(name):
        for ch in data[1].get("_children", []):
            n = data[ch["__id__"]]
            if n.get("_name") == name:
                return ch["__id__"]
        return None

    def lbl(i, s, color=None):
        if i is None:
            return
        lb = comp(data, i, "cc.Label")
        if lb:
            lb["_string"] = s; lb["_N$string"] = s
        if color is not None:
            data[i]["_color"] = {"__type__": "cc.Color", "r": color[0], "g": color[1], "b": color[2], "a": 255}

    lbl(g("名字"), sample["name"], (245, 245, 245))
    lbl(g("id"), "ID:" + sample["id"], (150, 146, 145))
    lbl(g("带入"), sample["bring"], (242, 242, 242))
    lbl(g("手数"), sample["hands"], (242, 242, 242))
    score = int(sample["score"])
    if score > 0:
        lbl(g("输赢"), "+" + sample["score"], (255, 78, 84))
    elif score < 0:
        lbl(g("输赢"), sample["score"], (124, 244, 96))
    else:
        lbl(g("输赢"), sample["score"], (240, 235, 225))
    for nm in ("底_1", "底_2", "底_3"):
        i = g(nm)
        if i is not None: data[i]["_active"] = False
    i = g("底_普通")
    if i is not None: data[i]["_active"] = True
    for nm in ("环_1", "环_2", "环_3"):
        i = g(nm)
        if i is not None: data[i]["_active"] = False
    i = g("环_普通")
    if i is not None: data[i]["_active"] = True
    for nm in ("idx", "idx2", "皇冠", "line"):
        i = g(nm)
        if i is not None: data[i]["_active"] = False
    for nm, on in [("光_赢", score > 0), ("光_输", score < 0), ("分值_红", score > 0), ("分值_绿", score < 0)]:
        i = g(nm)
        if i is not None: data[i]["_active"] = on
    # 自动隐藏的旧惩罚节点
    i = g("惩罚")
    if i is not None: data[i]["_active"] = False


def draw_rows(canvas, list_top=530.0, pad_top=8.0):
    row_h = 86; gap = 8
    y = list_top + pad_top
    for idx, sample in enumerate(ROWS):
        rd = copy.deepcopy(d_row)
        apply_row_sample(rd, sample, idx, AV_ROWS[idx])
        # 用面板渲染器绘制单行：把行 root 虚拟为位置(375, y+row_h/2) 的容器
        row_canvas = draw_row(rd, 375.0, y + row_h / 2.0)
        canvas.alpha_composite(row_canvas)
        y += row_h + gap


def draw_row(rd, cx0, cy0):
    """在 750x1624 透明画布上渲染行模板；根节点放在 (cx0, cy0)。"""
    out = Image.new("RGBA", (750, 1624), (0, 0, 0, 0))
    d = rd

    def draw(ni, pcx, pcy, is_root=False):
        n = d[ni]
        if not n.get("_active", True):
            return
        ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
        w = n["_contentSize"]["width"]; h = n["_contentSize"]["height"]
        trs = n.get("_trs", {}).get("array", [0, 0])
        cx, cy = pcx, pcy
        left = cx - w * ax; top = cy - h * (1 - ay)
        for c in n.get("_components", []):
            cc = d[c["__id__"]]
            if not cc or cc.get("_enabled") is False:
                continue
            t = cc.get("__type__")
            if t == "cc.Sprite":
                sf = cc.get("_spriteFrame") or {}
                nm = SF2NAME.get(sf.get("__uuid__"))
                if not nm:
                    continue
                im = asset(nm)
                tw = max(1, int(round(w))); th = max(1, int(round(h)))
                if (tw, th) != im.size:
                    im = im.resize((tw, th), Image.LANCZOS)
                out.alpha_composite(im, (int(round(left)), int(round(top))))
            elif t == "cc.Label":
                s = cc.get("_string", "") or ""
                if not s:
                    continue
                fs = cc.get("_fontSize", 28)
                col = n.get("_color", {"r": 255, "g": 255, "b": 255, "a": 255})
                style = cc.get("_styleFlags", 0)
                f = ImageFont.truetype(FONT, fs)
                ha = cc.get("_N$horizontalAlign", 0); va = cc.get("_N$verticalAlign", 1)
                tx = left if ha == 0 else (left + w / 2 if ha == 1 else left + w)
                ty = top + h / 2 if va == 1 else top
                anchor = {0: "l", 1: "m", 2: "r"}[ha] + "m"
                tmp = Image.new("RGBA", (750, 1624), (0, 0, 0, 0)); dr = ImageDraw.Draw(tmp)
                ol = comp(d, ni, "cc.LabelOutline")
                sw = 1 if style & 1 else 0
                if ol and ol.get("_enabled"):
                    oc = ol["_color"]; ow = max(1, int(round(ol.get("_width", 1) or 1)))
                    for dx, dy in [(-ow, 0), (ow, 0), (0, -ow), (0, ow), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
                        dr.text((tx + dx, ty + dy), s, font=f, fill=(oc["r"], oc["g"], oc["b"], oc["a"]), anchor=anchor, stroke_width=sw)
                dr.text((tx, ty), s, font=f, fill=(col.get("r", 255), col.get("g", 255), col.get("b", 255), col.get("a", 255)), anchor=anchor, stroke_width=sw)
                out.alpha_composite(tmp)
        for ch in n.get("_children", []):
            cid = ch["__id__"]; cn = d[cid]
            if not cn.get("_active", True):
                continue
            cax = cn.get("_anchorPoint", {}).get("x", 0.5); cay = cn.get("_anchorPoint", {}).get("y", 0.5)
            cw = cn["_contentSize"]["width"]; chh = cn["_contentSize"]["height"]
            trs = cn.get("_trs", {}).get("array", [0, 0])
            ccx = cx + trs[0]; ccy = cy - trs[1]
            if cn.get("_name") == "img":
                # 头像从参考图取：行序号由行框位置推得
                ridx = int(round((cy0 - 43 - 538) / 94.0))
                ridx = max(0, min(7, ridx))
                av = AV_ROWS[ridx]
                out.alpha_composite(av, (int(round(ccx - cw / 2)), int(round(ccy - chh / 2))))
                continue
            draw(cid, ccx, ccy)

    draw(1, cx0, cy0, True)
    return out


def render():
    canvas = render_panel2(d_panel, 1)
    draw_rows(canvas)
    return canvas.convert("RGB")


if __name__ == "__main__":
    im = render()
    im.save(os.path.join(PREV, "preview_settle_1624.png"))
    cmp = Image.new("RGB", (1510, 1624), (0, 0, 0))
    cmp.paste(REF, (0, 0)); cmp.paste(im, (760, 0))
    cmp.save(os.path.join(PREV, "08-对比-牌局结算-左参考右预览.png"))
    # 2x2 局部放大检查
    print("saved preview")