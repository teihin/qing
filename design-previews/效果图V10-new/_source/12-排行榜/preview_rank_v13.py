# -*- coding: utf-8 -*-
import os, json, copy
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")
OUT = os.path.join(ROOT, "assets/V10/12-排行榜/rank")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/12-排行榜-V13")
MAIN = os.path.join(ROOT, "assets/resources/Prefabs/排行榜.prefab")
ROW = os.path.join(ROOT, "assets/resources/Prefabs/排行榜对象.prefab")
IDS = json.load(open(os.path.join(SRC, "rank_ids.json"), encoding="utf-8"))["ids"]
IDS.update(json.load(open(os.path.join(SRC, "rank_ids_v13.json"), encoding="utf-8"))["ids"])
SF2NAME = {v["sf"]: k for k, v in IDS.items()}
FONT = "/Volumes/SSD/qing/assets/font/PingFF.ttf"
FONT_L = "/System/Library/Fonts/STHeiti Light.ttc"
BC = 1876.746

def comp(d, i, t):
    for c in d[i].get("_components", []) or []:
        o = d[c["__id__"]]
        if isinstance(o, dict) and o.get("__type__") == t:
            return o
    return None

def layout(d, idx, pw, ph):
    n = d[idx]; cs = n.get("_contentSize", {})
    w = cs.get("width", 0); h = cs.get("height", 0)
    ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
    tr = n.get("_trs", {}).get("array", [0, 0, 0])
    x0 = pw/2 + tr[0] - ax * w
    y0 = ph/2 - tr[1] - (1 - ay) * h
    wt = comp(d, idx, "cc.Widget")
    if wt is not None and wt.get("_enabled", True):
        fl = wt.get("_alignFlags", 0)
        L, R, T, B, C, M = 8, 32, 1, 4, 16, 2
        if (fl & L) and (fl & R):
            x0 = wt.get("_left", 0); w = pw - wt.get("_left", 0) - wt.get("_right", 0)
        elif fl & L:
            x0 = wt.get("_left", 0)
        elif fl & C:
            x0 = pw/2 + wt.get("_horizontalCenter", 0) - ax * w
        elif fl & R:
            x0 = pw - wt.get("_right", 0) - w
        if (fl & T) and (fl & B):
            y0 = wt.get("_top", 0); h = ph - wt.get("_top", 0) - wt.get("_bottom", 0)
        elif fl & T:
            y0 = wt.get("_top", 0)
        elif fl & B:
            y0 = ph - wt.get("_bottom", 0) - h
        elif fl & M:
            cy = ph/2 - wt.get("_verticalCenter", 0)
            y0 = cy - h/2
    return x0, y0, w, h, ax, ay

def color_of(o, default=(255,255,255,255), node=None):
    c = o.get("_color") if o else None
    if not c and node is not None:
        c = node.get("_color")
    if not c: return default
    return (c.get("r",255), c.get("g",255), c.get("b",255), c.get("a",255))

_cache = {}
def get_asset(name):
    if name not in _cache:
        _cache[name] = Image.open(os.path.join(OUT, name + ".png")).convert("RGBA")
    return _cache[name]

def slice9(im, iw, ih, name):
    info = IDS.get(name, {})
    b = info.get("border", [0, 0, 0, 0])  # top,bottom,left,right
    t, bo, l, r = b
    sw, sh = im.size
    if max(b) <= 0 or iw < l + r or ih < t + bo:
        return im.resize((iw, ih), Image.LANCZOS)
    out = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    xs = [(0, l, 0, l), (l, sw - r, l, iw - r), (sw - r, sw, iw - r, iw)]
    ys = [(0, t, 0, t), (t, sh - bo, t, ih - bo), (sh - bo, sh, ih - bo, ih)]
    for sy0, sy1, dy0, dy1 in ys:
        for sx0, sx1, dx0, dx1 in xs:
            if sx1 <= sx0 or sy1 <= sy0 or dx1 <= dx0 or dy1 <= dy0: continue
            tile = im.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.LANCZOS)
            out.paste(tile, (dx0, dy0))
    return out

def aa_text(canvas, tx, ty, text, fs, col, anchor, stroke_fill=None):
    """2x supersample 绘制文字，模拟引擎 0.5px 描边加粗效果。"""
    f2 = ImageFont.truetype(FONT, int(fs * 2))
    sw = 1 if stroke_fill is not None else 0
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = tmp.textbbox((0, 0), text, font=f2, anchor=anchor, stroke_width=sw)
    bw = max(1, bbox[2] - bbox[0] + 4); bh = max(1, bbox[3] - bbox[1] + 4)
    layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ox_, oy_ = 2 - bbox[0], 2 - bbox[1]
    ld.text((ox_, oy_), text, font=f2, fill=col, anchor=anchor,
            stroke_width=sw, stroke_fill=stroke_fill if sw else None)
    layer = layer.resize((max(1, bw // 2), max(1, bh // 2)), Image.LANCZOS)
    canvas.alpha_composite(layer, (int(round(tx + (bbox[0] - 2) / 2)), int(round(ty + (bbox[1] - 2) / 2))))

def draw_node(d, idx, ox, oy, pw, ph, canvas, force=False, overrides=None):
    n = d[idx]
    if not n.get("_active", True) and not force: return
    lx, ly, w, h, ax, ay = layout(d, idx, pw, ph)
    draw = ImageDraw.Draw(canvas)
    sp = comp(d, idx, "cc.Sprite")
    if sp is not None and sp.get("_enabled", True):
        fr = sp.get("_spriteFrame") or {}
        fr_uuid = fr.get("__uuid__") if isinstance(fr, dict) else None
        nm = SF2NAME.get(fr_uuid)
        if nm:
            im = get_asset(nm)
            iw, ih = int(round(w)), int(round(h))
            if iw > 0 and ih > 0:
                if sp.get("_type", 0) == 1:
                    im2 = slice9(im, iw, ih, nm)
                else:
                    im2 = im.resize((iw, ih), Image.LANCZOS)
                canvas.alpha_composite(im2, (int(round(ox + lx)), int(round(oy + ly))))
    lb = comp(d, idx, "cc.Label")
    if lb is not None and lb.get("_enabled", True):
        text = lb.get("_string", "") or ""
        if overrides and n.get("_name") in overrides:
            text = overrides[n["_name"]]
        if text:
            fs = lb.get("_fontSize", 24)
            font = ImageFont.truetype(FONT, int(fs))
            col = color_of(lb, node=n)
            align = lb.get("_N$horizontalAlign", 0) # 0 left 1 center 2 right
            os_ = comp(d, idx, "cc.LabelOutline")
            sh = comp(d, idx, "cc.LabelShadow")
            # compute text position in node box
            bx = ox + lx; by = oy + ly
            if align == 0:
                tx = bx
            elif align == 1:
                tx = bx + w/2
            else:
                tx = bx + w
            if (ay >= 0.5):
                ty = by + h/2
            else:
                ty = by + h
            anchor = "lm" if align == 0 else ("mm" if align == 1 else "rm")
            if sh is not None and sh.get("_enabled", False):
                draw.text((tx+1, ty+1), text, font=font, fill=(0, 0, 0, 160), anchor=anchor)
            ocol = None
            if os_ is not None and os_.get("_enabled", False):
                oc = os_.get("_color") or {}
                ocol = (oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), oc.get("a", 220))
            aa_text(canvas, tx, ty, text, fs, col, anchor, ocol)
    for c in n.get("_children", []) or []:
        ci = c["__id__"]
        cn = d[ci]
        nm = cn.get("_name")
        child_force = force or (overrides and nm in overrides.get("__force_active__", set()))
        # 子节点里 V8空列表 等按 overrides 强制
        if overrides and nm in overrides.get("__active__", set()):
            draw_node_force(d, ci, ox + lx, oy + ly, w, h, canvas, overrides)
        else:
            draw_node(d, ci, ox + lx, oy + ly, w, h, canvas, overrides=overrides)

def draw_node_force(d, idx, ox, oy, pw, ph, canvas, overrides):
    n = d[idx]; old = n.get("_active", True); n["_active"] = True
    draw_node(d, idx, ox, oy, pw, ph, canvas, force=True, overrides=overrides)
    n["_active"] = old

def render_main(width=750, height=1624, with_rows=False):
    d = json.load(open(MAIN, encoding="utf-8"))
    # 调整根到 750xheight
    d[1]["_contentSize"]["width"] = width; d[1]["_contentSize"]["height"] = height
    canvas = Image.new("RGBA", (width, height), (5, 3, 4, 255))
    # 控制节点激活状态
    def find(i, path):
        for k in path.split("/"):
            nx = None
            for c in d[i].get("_children", []) or []:
                if d[c["__id__"]]["_name"] == k: nx = c["__id__"]; break
            if nx is None: return None
            i = nx
        return i
    cont = find(1, "容器/玩家手数榜")
    for bn in ("玩家手数榜", "玩家赢分榜", "代理红利榜"):
        c = find(1, "容器/" + bn)
        if c is not None: d[c]["_active"] = (bn == "玩家手数榜")
    cond_i = find(1, "条件")
    d[cond_i]["_active"] = False
    # tier toggles
    tier = find(1, "容器/玩家手数榜/选择手数")
    for i, tn in enumerate(["1皮", "2皮", "5皮", "10皮", "20皮"]):
        t = find(tier, tn)
        if t is None: continue
        cm = find(t, "checkmark")
        if cm is not None: d[cm]["_active"] = (i == 0)
    # empty state
    lst = find(cont, "列表"); content = find(lst, "view/content")
    for c in d[content].get("_children", []) or []:
        d[c["__id__"]]["_active"] = False
    empty = find(cont, "V8空列表")
    overrides = {"__active__": set(), "开始时间": "开始时间", "结束时间": "截止时间"}
    if not with_rows:
        overrides["__active__"].add("V8空列表")
        overrides["V8空列表"] = "暂无排行数据"
    else:
        overrides["__active__"].add("条件")
        for ti, tn in enumerate(["玩家手数榜", "玩家赢分榜", "代理红利榜"]):
            t = find(cond_i, tn)
            if t is not None:
                d[t]["_active"] = True
                cm = find(t, "checkmark")
                if cm is not None: d[cm]["_active"] = (ti == 0)
        # render rows using row prefab
        rowd = json.load(open(ROW, encoding="utf-8"))
        def findr(i, name):
            for c in rowd[i].get("_children", []) or []:
                if rowd[c["__id__"]]["_name"] == name: return c["__id__"]
            return None
        rows_imgs = []
        sample = [("1", "大鸡伯", "1024", "188.8"), ("2", "发条骁", "860", "88.8"), ("3", "逗比小伙", "640", "38.8"), ("4", "玩家四", "120", "0"), ("5", "玩家五", "98", "0"), ("6", "玩家六", "76", "0")]
        for rank, nm, cnt, rew in sample:
            rd = copy.deepcopy(rowd)
            medal = rank in ("1", "2", "3")
            sp = comp(rd, 1, "cc.Sprite")
            if sp: sp["_enabled"] = not medal
            for k, n in [(1, "底金"), (2, "底银"), (3, "底铜")]:
                ni = findr(1, n)
                if ni: rd[ni]["_active"] = medal and int(rank) == k
            idxn = findr(1, "idx")
            if idxn:
                rd[idxn]["_active"] = not medal
                for c in rd[idxn]["_components"]:
                    if rd[c["__id__"]].get("__type__") == "cc.Label": rd[c["__id__"]]["_string"] = rank
            for k in (1, 2, 3):
                ni = findr(1, "V8皇冠%d" % k)
                if ni: rd[ni]["_active"] = medal and int(rank) == k
            for n, val in [("name", nm), ("played_count", cnt), ("user_reward", rew)]:
                ni = findr(1, n)
                for c in rd[ni]["_components"]:
                    if rd[c["__id__"]].get("__type__") == "cc.Label": rd[c["__id__"]]["_string"] = val
            ri = Image.new("RGBA", (662, 86), (0, 0, 0, 0))
            # 行根节点背景；anchor .5
            draw_node(rd, 1, 0, 0, 662, 86, ri, force=True)
            rows_imgs.append(ri)
        overrides["__active__"].add("列表")
    draw_node(d, 2, 0, 0, width, height, canvas, overrides=overrides)  # 背景
    draw_node(d, 1, 0, 0, width, height, canvas, overrides=overrides)
    if with_rows:
        # 简单叠加行到列表区域顶部（与 Layout 近似）
        list_x = (width - 678) // 2; list_y = 582
        y = list_y + 6
        for ri in rows_imgs:
            if y + 86 > height - 30: break
            canvas.alpha_composite(ri, (list_x + 8, int(y)))
            y += 86 + 8
    return canvas.convert("RGB")

if __name__ == "__main__":
    p1 = render_main(750, 1624, False)
    p1.save(os.path.join(PREV, "01-排行榜-空态-1624.png"))
    p1_1334 = render_main(750, 1334, False)
    p1_1334.save(os.path.join(PREV, "01-排行榜-空态-1334.png"))
    p2 = render_main(750, 1624, True)
    p2.save(os.path.join(PREV, "02-排行榜-列表态-1624.png"))
    # 与参考图并排对比
    ref = Image.open("/var/folders/4h/8yrqskrn1gb07vhmr3lnxhhm0000gn/T/telegram-cloud-document-2-5278479566577381660.jpg").convert("RGB").resize((750, 1624), Image.LANCZOS)
    cmp_img = Image.new("RGB", (1500, 1624), (0, 0, 0))
    cmp_img.paste(ref, (0, 0)); cmp_img.paste(p1, (750, 0))
    cmp_img.resize((1000, 1083), Image.LANCZOS).save(os.path.join(PREV, "03-对比-左参考右预览.png"))
    # 50% 叠图检查
    blend = Image.blend(ref, p1, 0.5); blend.save(os.path.join(PREV, "04-叠图50.png"))
    print("preview done")
