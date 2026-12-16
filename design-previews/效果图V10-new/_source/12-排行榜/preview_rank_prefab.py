# -*- coding: utf-8 -*-
"""按正式 排行榜.prefab + V10 切图自绘校验预览（750x1624 / 750x1334）。"""
import os, json, glob, copy
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
BASE = json.load(open(os.path.join(ROOT, "assets/resources/Prefabs/排行榜.prefab"), encoding="utf-8"))
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/_source/12-排行榜")

SF = {}
for mp in glob.glob(os.path.join(ROOT, "assets/V10/12-排行榜/rank/*.png.meta")):
    meta = json.load(open(mp, encoding="utf-8"))
    for sub in meta.get("subMetas", {}).values():
        SF[sub["uuid"]] = (mp[:-5], sub)
# login logo
lp = os.path.join(ROOT, "assets/V10/01-登录界面/login_logo.png")
lm = json.load(open(lp + ".meta", encoding="utf-8"))
for sub in lm.get("subMetas", {}).values():
    if sub.get("uuid") == "1119ea96-fce3-48a2-a856-057115d168bf":
        SF[sub["uuid"]] = (lp, sub)

_img_cache = {}
def load_img(path):
    if path not in _img_cache:
        _img_cache[path] = Image.open(path).convert("RGBA")
    return _img_cache[path]

def draw_9slice(dst, img, meta, x0, y0, w, h):
    w = max(1, int(round(w))); h = max(1, int(round(h)))
    x0 = int(round(x0)); y0 = int(round(y0))
    bt = meta.get("borderTop", 0); bb = meta.get("borderBottom", 0)
    bl = meta.get("borderLeft", 0); br = meta.get("borderRight", 0)
    if not (bt or bb or bl or br):
        dst.alpha_composite(img.resize((w, h), Image.LANCZOS), (x0, y0)); return
    sw, sh = img.size
    xs = [0, bl, sw - br, sw]; ys = [0, bt, sh - bb, sh]
    dx = [x0, x0 + bl, x0 + w - br, x0 + w]; dy = [y0, y0 + bt, y0 + h - bb, y0 + h]
    for iy in range(3):
        for ix in range(3):
            sx0, sx1 = xs[ix], xs[ix + 1]; sy0, sy1 = ys[iy], ys[iy + 1]
            tx0, tx1 = dx[ix], dx[ix + 1]; ty0, ty1 = dy[iy], dy[iy + 1]
            tw = max(0, tx1 - tx0); th = max(0, ty1 - ty0)
            if sx1 <= sx0 or sy1 <= sy0 or tw <= 0 or th <= 0: continue
            piece = img.crop((sx0, sy0, sx1, sy1)).resize((int(tw), int(th)), Image.LANCZOS)
            dst.alpha_composite(piece, (int(tx0), int(ty0)))

def comp(d, idx, typ):
    for c in d[idx].get("_components", []) or []:
        o = d[c["__id__"]]
        if o.get("__type__") == typ: return o
    return None

def find(d, start, path):
    cur = start
    for part in [p for p in path.split("/") if p]:
        nxt = None
        for c in d[cur].get("_children", []) or []:
            if d[c["__id__"]].get("_name") == part:
                nxt = c["__id__"]; break
        if nxt is None: return None
        cur = nxt
    return cur

def set_label(d, idx, txt):
    l = comp(d, idx, "cc.Label")
    if l: l["_string"] = txt; l["_N$string"] = txt

def clone_subtree(d, src, parent):
    n = copy.deepcopy(d[src])
    ni = len(d); d.append(n)
    n["_parent"] = {"__id__": parent}
    n["_children"] = []
    comps = []
    for c in n.get("_components", []) or []:
        co = copy.deepcopy(d[c["__id__"]])
        co["node"] = {"__id__": ni}
        ci = len(d); d.append(co); comps.append({"__id__": ci})
    n["_components"] = comps
    if n.get("_prefab"):
        pi = copy.deepcopy(d[n["_prefab"]["__id__"]])
        pidx = len(d); d.append(pi); n["_prefab"] = {"__id__": pidx}
    for c in d[src].get("_children", []) or []:
        chi = clone_subtree(d, c["__id__"], ni)
        n["_children"].append({"__id__": chi})
    return ni

def node_rect(d, idx, parent_rect):
    n = d[idx]
    pl, pt, pw, ph = parent_rect
    sz = n["_contentSize"]; w = float(sz["width"]); h = float(sz["height"])
    tr = n["_trs"]["array"]; x = float(tr[0]); y = float(tr[1])
    ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
    cx = pl + pw / 2 + x; cy = pt + ph / 2 - y
    left = cx - w * ax; top = cy - h * ay
    wt = comp(d, idx, "cc.Widget")
    if wt and wt.get("_enabled", True):
        f = wt.get("_alignFlags", 0)
        def on(bit): return bool(f & bit)
        TOP, MID, BOT, LEFT, CENTER, RIGHT = 1, 2, 4, 8, 16, 32
        if on(TOP) and on(BOT):
            t = wt.get("_top", 0) or 0; b = wt.get("_bottom", 0) or 0
            top = pt + t; h = ph - t - b
        elif on(TOP): top = pt + (wt.get("_top", 0) or 0)
        elif on(BOT):
            bottom = wt.get("_bottom", 0) or 0; top = pt + ph - bottom - h
        elif on(MID):
            top = pt + ph / 2 - (wt.get("_verticalCenter", 0) or 0) - h * ay
        if on(LEFT) and on(RIGHT):
            l = wt.get("_left", 0) or 0; r = wt.get("_right", 0) or 0
            left = pl + l; w = pw - l - r
        elif on(LEFT): left = pl + (wt.get("_left", 0) or 0)
        elif on(RIGHT):
            right = wt.get("_right", 0) or 0; left = pl + pw - right - w
        elif on(CENTER):
            left = pl + pw / 2 + (wt.get("_horizontalCenter", 0) or 0) - w * ax
    return (left, top, w, h)

def render_node(d, idx, canvas, rect, skip_names=()):
    n = d[idx]
    if not n.get("_active", True): return
    left, top, w, h = rect
    sp = comp(d, idx, "cc.Sprite")
    if sp and sp.get("_enabled", True) and sp.get("_spriteFrame"):
        u = sp["_spriteFrame"].get("__uuid__")
        if u in SF:
            path, meta = SF[u]; img = load_img(path)
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            if sp.get("_type") == 1: draw_9slice(layer, img, meta, left, top, w, h)
            else:
                tw, th = max(1, int(round(w))), max(1, int(round(h)))
                layer.alpha_composite(img.resize((tw, th), Image.LANCZOS), (int(round(left)), int(round(top))))
            sc = sp.get("_color") or {}; nc = n.get("_color") or {}
            tr = (sc.get("r", 255) * nc.get("r", 255)) / 255.0
            tg = (sc.get("g", 255) * nc.get("g", 255)) / 255.0
            tb = (sc.get("b", 255) * nc.get("b", 255)) / 255.0
            if abs(tr - 255) > 0.5 or abs(tg - 255) > 0.5 or abs(tb - 255) > 0.5:
                r, g, b, a = layer.split()
                layer = Image.merge("RGBA", (r.point(lambda v: int(v * tr / 255)), g.point(lambda v: int(v * tg / 255)),
                                             b.point(lambda v: int(v * tb / 255)), a))
            canvas.alpha_composite(layer)
    lb = comp(d, idx, "cc.Label")
    if lb and lb.get("_enabled", True):
        txt = lb.get("_string", lb.get("_N$string", ""))
        if txt is not None and str(txt) != "":
            nc = n.get("_color") or {"r": 255, "g": 255, "b": 255}
            col = (nc.get("r", 255), nc.get("g", 255), nc.get("b", 255), 255)
            font = ImageFont.truetype(FONT, int(round(lb.get("_fontSize", 24))))
            align = lb.get("_N$horizontalAlign", 1)
            if align == 0: tx, anch = left, "lm"
            elif align == 2: tx, anch = left + w, "rm"
            else: tx, anch = left + w / 2, "mm"
            ty = top + h / 2
            ol = comp(d, idx, "cc.LabelOutline")
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer)
            if ol and ol.get("_enabled", True):
                oc = ol.get("_color", {}); ow = max(1, int(round(ol.get("_width", 1))))
                dr.text((tx, ty), str(txt), font=font, fill=(oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), 255),
                        anchor=anch, stroke_width=ow, stroke_fill=(oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), 255))
            dr.text((tx, ty), str(txt), font=font, fill=col, anchor=anch)
            canvas.alpha_composite(layer)
    if idx in skip_names: return
    kids = [c["__id__"] for c in n.get("_children", []) or []]
    layout = comp(d, idx, "cc.Layout")
    if layout and layout.get("_enabled", True):
        cursor = 0.0
        sp_y = layout.get("_N$spacingY", 0) or 0
        pad_t = layout.get("_N$paddingTop", 0) or 0
        cursor = pad_t
        for k in kids:
            kn = d[k]
            if not kn.get("_active", True): continue
            kh = float(kn["_contentSize"]["height"])
            ay = kn.get("_anchorPoint", {"x": 0.5, "y": 0.5}).get("y", 0.5)
            old_trs = kn["_trs"]["array"]; oldx, oldy = old_trs[0], old_trs[1]
            parent_cy = top + h / 2
            old_trs[1] = parent_cy - (top + cursor + kh / 2)
            render_node(d, k, canvas, node_rect(d, k, rect), skip_names)
            old_trs[0], old_trs[1] = oldx, oldy
            cursor += kh + sp_y
        return
    mask = comp(d, idx, "cc.Mask")
    if mask:
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        for k in kids:
            kn = d[k]; kr = node_rect(d, k, rect)
            if kn.get("_name") == "content":
                kh = max(float(kn["_contentSize"]["height"]), h)
                kr = (left, top, w, kh)
            render_node(d, k, layer, kr, skip_names)
        crop = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        x0, y0 = max(0, int(round(left))), max(0, int(round(top)))
        x1, y1 = min(canvas.width, int(round(left + w))), min(canvas.height, int(round(top + h)))
        if x1 > x0 and y1 > y0: crop.paste(layer.crop((x0, y0, x1, y1)), (x0, y0))
        canvas.alpha_composite(crop); return
    for k in kids:
        render_node(d, k, canvas, node_rect(d, k, rect), skip_names)

SAMPLE = [
    ("大鱼", "12888", "500"),
    ("熊猫", "9620", "300"),
    ("阿凯", "8455", "200"),
    ("小北", "7210", "120"),
    ("老王", "6500", "80"),
    ("阿杰", "5320", "50"),
    ("晴天", "4210", "30"),
    ("小七", "3088", "20"),
    ("阿明", "2100", "10"),
]

def render_scene(H, out, empty=False, show_claim=False):
    d = copy.deepcopy(BASE)
    root = 1
    for bn in ("玩家赢分榜", "代理红利榜"):
        c = find(d, root, "容器/" + bn)
        if c: d[c]["_active"] = False
    main = find(d, root, "容器/玩家手数榜")
    d[main]["_active"] = True
    # tabs state
    cond = find(d, root, "条件")
    for i, bn in enumerate(["玩家手数榜", "玩家赢分榜", "代理红利榜"]):
        n = find(d, cond, bn)
        d[find(d, n, "checkmark")]["_active"] = (i == 0)
    tier = find(d, main, "选择手数")
    for i, tn in enumerate(["1皮", "2皮", "5皮", "10皮", "20皮"]):
        n = find(d, tier, tn)
        d[find(d, n, "checkmark")]["_active"] = (i == 0)
    if not empty:
        content = find(d, main, "列表/view/content")
        template = 1815
        for r, (nm, cnt, rw) in enumerate(SAMPLE):
            ri = clone_subtree(d, template, content)
            d[content]["_children"].append({"__id__": ri})
            d[ri]["_active"] = True
            rank = r + 1
            medal = rank <= 3
            sp = comp(d, ri, "cc.Sprite")
            if sp: sp["_enabled"] = not medal
            for n, bgname in [(1, "底金"), (2, "底银"), (3, "底铜")]:
                bgi = find(d, ri, bgname)
                if bgi is not None: d[bgi]["_active"] = medal and rank == n
            idxi = find(d, ri, "idx"); d[idxi]["_active"] = not medal
            set_label(d, idxi, str(rank))
            for n in (1, 2, 3):
                ci = find(d, ri, "V8皇冠%d" % n); d[ci]["_active"] = medal and rank == n
            set_label(d, find(d, ri, "name"), nm)
            set_label(d, find(d, ri, "played_count"), cnt)
            set_label(d, find(d, ri, "user_reward"), rw)
            set_label(d, find(d, ri, "V8玩家ID"), "ID:—")
            d[find(d, ri, "V8玩家ID")]["_active"] = False
            for nmx in ("proxy_guuid", "proxy_reward", "line", "V8列分隔0", "V8列分隔1"):
                x = find(d, ri, nmx)
                if x is not None: d[x]["_active"] = False
        # keep list scroll
    else:
        d[find(d, main, "V8空列表")]["_active"] = True
        d[find(d, main, "列表")]["_active"] = True
    card = find(d, root, "广告")
    set_label(d, find(d, card, "开始时间"), "开始时间 2026/11/17 00:00")
    set_label(d, find(d, card, "结束时间"), "截止时间 2026/12/17 00:00")
    set_label(d, find(d, card, "V8排名"), "未上榜" if empty else "第 12 名")
    set_label(d, find(d, card, "V8奖励"), "500")
    if show_claim:
        d[find(d, card, "领取奖励")]["_active"] = True
    canvas = Image.new("RGBA", (750, H), (12, 6, 8, 255))
    render_node(d, root, canvas, (0, 0, 750, H))
    canvas.convert("RGB").save(out)
    print("saved", out)

if __name__ == "__main__":
    render_scene(1624, os.path.join(OUT, "preview_1624.png"))
    render_scene(1334, os.path.join(OUT, "preview_1334.png"))
    render_scene(1624, os.path.join(OUT, "preview_empty_1624.png"), empty=True, show_claim=True)
