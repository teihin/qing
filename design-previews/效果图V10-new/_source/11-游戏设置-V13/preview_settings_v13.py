# -*- coding: utf-8 -*-
"""按正式 panelGameSettings.prefab + V13 切图自绘校验预览（750x1624 / 750x1334）。"""
import os, json, glob, copy
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
PREFAB_PATH = os.path.join(ROOT, "assets/resources/UI/panelGameSettings.prefab")
BASE = json.load(open(PREFAB_PATH, encoding="utf-8"))

SF = {}
for mp in glob.glob(os.path.join(ROOT, "assets/V10/11-游戏设置/settings*/*.png.meta")):
    if mp.endswith("settings_v13.meta"): continue
    meta = json.load(open(mp, encoding="utf-8"))
    for sub in meta.get("subMetas", {}).values():
        SF[sub["uuid"]] = (mp[:-5], sub)
IDS = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/11-游戏设置-V13/settings_ids_v13.json"), encoding="utf-8"))["ids"]
for name, info in IDS.items():
    p = os.path.join(ROOT, "assets/V10/11-游戏设置/settings_v13", name + ".png")
    meta = json.load(open(p + ".meta", encoding="utf-8"))
    sub = list(meta["subMetas"].values())[0]
    SF[info["sf"]] = (p, sub)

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
        dst.alpha_composite(img.resize((w, h), Image.LANCZOS), (max(0, x0), max(0, y0))); return
    sw, sh = img.size
    xs = [0, bl, sw - br, sw]; ys = [0, bt, sh - bb, sh]
    dx = [x0, x0 + bl, x0 + w - br, x0 + w]; dy = [y0, y0 + bt, y0 + h - bb, y0 + h]
    for iy in range(3):
        for ix in range(3):
            sx0, sx1 = xs[ix], xs[ix + 1]; sy0, sy1 = ys[iy], ys[iy + 1]
            tx0, tx1 = dx[ix], dx[ix + 1]; ty0, ty1 = dy[iy], dy[iy + 1]
            if sx1 <= sx0 or sy1 <= sy0: continue
            tw = max(0, tx1 - tx0); th = max(0, ty1 - ty0)
            if tw <= 0 or th <= 0: continue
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

def set_sprite(d, idx, asset):
    sp = comp(d, idx, "cc.Sprite")
    if not sp: return
    sp["_spriteFrame"] = {"__uuid__": IDS[asset]["sf"]}

def set_color(d, idx, r, g, b, a=255):
    d[idx]["_color"] = {"__type__": "cc.Color", "r": r, "g": g, "b": b, "a": a}

def node_rect(d, idx, parent_rect, n_parent_anchor=None):
    n = d[idx]; pl, pt, pw, ph = parent_rect
    sz = n["_contentSize"]; w = float(sz["width"]); h = float(sz["height"])
    tr = n["_trs"]["array"]; x = float(tr[0]); y = float(tr[1])
    ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
    # 子节点坐标相对父节点锚点（局部原点）计算
    if isinstance(n_parent_anchor, dict):
        pax = float(n_parent_anchor.get("x", 0.5)); pay = float(n_parent_anchor.get("y", 0.5))
    elif n_parent_anchor:
        pax, pay = float(n_parent_anchor[0]), float(n_parent_anchor[1])
    else:
        pax, pay = 0.5, 0.5
    ox = pl + pw * pax; oy = pt + ph * (1 - pay)
    left = ox + x - w * ax; top = oy - y - h * ay
    wt = comp(d, idx, "cc.Widget")
    if wt and wt.get("_enabled", True):
        f = wt.get("_alignFlags", 0); on = lambda bit: bool(f & bit)
        TOP, MID, BOT, LEFT, CENTER, RIGHT = 1, 2, 4, 8, 16, 32
        if on(TOP) and on(BOT):
            t = wt.get("_top", 0) or 0; b = wt.get("_bottom", 0) or 0
            top = pt + t; h = ph - t - b
        elif on(TOP):
            top = pt + (wt.get("_top", 0) or 0)
        elif on(BOT):
            top = pt + ph - (wt.get("_bottom", 0) or 0) - h
        elif on(MID):
            top = pt + ph / 2 - (wt.get("_verticalCenter", 0) or 0) - h * ay
        if on(LEFT) and on(RIGHT):
            l = wt.get("_left", 0) or 0; r = wt.get("_right", 0) or 0
            left = pl + l; w = pw - l - r
        elif on(LEFT):
            left = pl + (wt.get("_left", 0) or 0)
        elif on(RIGHT):
            left = pl + pw - (wt.get("_right", 0) or 0) - w
        elif on(CENTER):
            left = pl + pw / 2 + (wt.get("_horizontalCenter", 0) or 0) - w * ax
    return (left, top, w, h)

def render_node(d, idx, canvas, rect, alpha=1.0, skip_children=(), n_parent_anchor=None):
    n = d[idx]
    if not n.get("_active", True): return
    alpha = alpha * (n.get("_opacity", 255) / 255.0)
    left, top, w, h = rect
    sp = comp(d, idx, "cc.Sprite")
    if sp and sp.get("_enabled", True) and sp.get("_spriteFrame"):
        u = sp["_spriteFrame"].get("__uuid__")
        if u in SF:
            path, meta = SF[u]; img = load_img(path)
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            if sp.get("_type") == 1:
                draw_9slice(layer, img, meta, left, top, w, h)
            else:
                tmp = img.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS)
                layer.alpha_composite(tmp, (int(round(left)), int(round(top))))
            sc = sp.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
            nc = n.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
            tr = (sc.get("r", 255) * nc.get("r", 255)) / 255.0
            tg = (sc.get("g", 255) * nc.get("g", 255)) / 255.0
            tb = (sc.get("b", 255) * nc.get("b", 255)) / 255.0
            if abs(tr - 255) > 0.5 or abs(tg - 255) > 0.5 or abs(tb - 255) > 0.5:
                r, g, b, a = layer.split()
                r = r.point(lambda v: int(v * tr / 255)); g = g.point(lambda v: int(v * tg / 255)); b = b.point(lambda v: int(v * tb / 255))
                layer = Image.merge("RGBA", (r, g, b, a))
            if alpha < 0.999:
                layer.putalpha(layer.split()[3].point(lambda v: int(v * alpha)))
            canvas.alpha_composite(layer)
    lb = comp(d, idx, "cc.Label")
    if lb and lb.get("_enabled", True):
        txt = lb.get("_string", lb.get("_N$string", ""))
        if txt is not None and str(txt) != "":
            nc = n.get("_color") or {"r": 255, "g": 255, "b": 255, "a": 255}
            col = (nc.get("r", 255), nc.get("g", 255), nc.get("b", 255), int(255 * alpha))
            size = lb.get("_fontSize", 24)
            font = ImageFont.truetype(FONT, int(round(size)))
            align = lb.get("_N$horizontalAlign", 1)
            if align == 0: tx, anch = left, "lm"
            elif align == 2: tx, anch = left + w, "rm"
            else: tx, anch = left + w / 2, "mm"
            ty = top + h / 2
            ol = comp(d, idx, "cc.LabelOutline")
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer)
            if ol and ol.get("_enabled", True):
                oc = ol.get("_color", {})
                ow = max(1, int(round(ol.get("_width", 1))))
                dr.text((tx, ty), str(txt), font=font, fill=(oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), col[3]),
                        anchor=anch, stroke_width=ow, stroke_fill=(oc.get("r", 30), oc.get("g", 10), oc.get("b", 12), col[3]))
            dr.text((tx, ty), str(txt), font=font, fill=col, anchor=anch)
            canvas.alpha_composite(layer)
    if idx in skip_children: return
    kids = [c["__id__"] for c in n.get("_children", []) or []]
    layout = comp(d, idx, "cc.Layout")
    if layout:
        cursor = float(layout.get("_N$paddingTop", 0) or 0)
        sp_y = layout.get("_N$spacingY", 0) or 0
        for k in kids:
            kn = d[k]
            if not kn.get("_active", True): continue
            kh = float(kn["_contentSize"]["height"])
            old_trs = kn["_trs"]["array"]; oldx, oldy = old_trs[0], old_trs[1]
            rel_y = -(cursor + kh / 2)
            old_trs[1] = rel_y; old_trs[0] = 0
            render_node(d, k, canvas, node_rect(d, k, rect, n.get('_anchorPoint')), alpha, skip_children, n.get('_anchorPoint'))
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
            render_node(d, k, layer, kr, alpha, skip_children, n.get('_anchorPoint'))
        crop = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        x0, y0 = max(0, int(round(left))), max(0, int(round(top)))
        x1, y1 = min(canvas.width, int(round(left + w))), min(canvas.height, int(round(top + h)))
        if x1 > x0 and y1 > y0:
            crop.paste(layer.crop((x0, y0, x1, y1)), (x0, y0))
        canvas.alpha_composite(crop)
        return
    for k in kids:
        render_node(d, k, canvas, node_rect(d, k, rect, n.get('_anchorPoint')), alpha, skip_children, n.get('_anchorPoint'))

def root_idx(d):
    return next(i for i, o in enumerate(d) if o.get("__type__") == "cc.Node" and o.get("_name") == "panelGameSettings")

def render_scene(scene, H, out, scroll_y=0):
    d = copy.deepcopy(BASE); root = root_idx(d)
    pool = find(d, root, "卡片"); rules = find(d, root, "规则卡片")
    create = find(d, root, "创建规则弹窗"); popup = find(d, root, "弹窗")
    d[popup]["_active"] = False
    d[find(d, root, "暗化")]["_active"] = False
    # 页签默认态
    on_tab = 0 if scene == "rules" else 1
    set_sprite(d, find(d, root, "页签/页签_0"), "tab_on_v13" if on_tab == 0 else "tab_off_v13")
    set_sprite(d, find(d, root, "页签/页签_1"), "tab_on_v13" if on_tab == 1 else "tab_off_v13")
    set_color(d, find(d, root, "页签/页签_0/文字"), *( (255,246,236) if on_tab == 0 else (230,206,176)))
    set_color(d, find(d, root, "页签/页签_1/文字"), *( (255,246,236) if on_tab == 1 else (230,206,176)))
    if scene == "rules":
        d[pool]["_active"] = False; d[rules]["_active"] = True; d[create]["_active"] = False
        row = find(d, rules, "滚动/view/content/规则行")
        d[row]["_active"] = True
        set_label(d, find(d, row, "底皮"), "底皮 20/40")
        set_label(d, find(d, row, "准入"), "准入 1000 · 8 人 · 30 分钟")
        set_label(d, find(d, row, "抽水/文字"), "抽水 0%")
        set_label(d, find(d, row, "房间"), "房间 8 个 · 满员/开局自动补房")
        d[find(d, row, "带入钻石")]["_active"] = False
        set_label(d, find(d, rules, "汇总"), "已创建 1 条规则 · 8 个房间")
        d[find(d, rules, "空提示")]["_active"] = False
    elif scene == "create":
        d[pool]["_active"] = False; d[rules]["_active"] = True; d[create]["_active"] = True
        row = find(d, rules, "滚动/view/content/规则行")
        d[row]["_active"] = True
        set_label(d, find(d, row, "底皮"), "底皮 20/40")
        set_label(d, find(d, row, "准入"), "准入 1000 · 8 人 · 30 分钟")
        set_label(d, find(d, row, "抽水/文字"), "抽水 0%")
        set_label(d, find(d, row, "房间"), "房间 8 个 · 满员/开局自动补房")
        d[find(d, row, "带入钻石")]["_active"] = False
        set_label(d, find(d, rules, "汇总"), "已创建 1 条规则 · 8 个房间")
        d[find(d, rules, "空提示")]["_active"] = False
        panel = find(d, create, "面板")
        # 底皮 1/3 选中(索引0)
        for i in range(5):
            chip = find(d, panel, "底皮_%d" % i); on = i == 0
            set_sprite(d, chip, "chip_on_v13" if on else "chip_off_v13")
            set_color(d, find(d, chip, "名称"), *( (58,34,12) if on else (255,246,236)))
            set_color(d, find(d, chip, "准入"), *( (78,50,22) if on else (242,222,196)))
        sw = find(d, panel, "地九王行/地九王开关")
        d[find(d, sw, "开")]["_active"] = True; d[find(d, sw, "关")]["_active"] = False
        sw = find(d, panel, "同步带入钻石行/同步带入钻石开关")
        d[find(d, sw, "开")]["_active"] = False; d[find(d, sw, "关")]["_active"] = True
        for i in range(5):
            c = find(d, panel, "抽水快捷_%d" % i); on = i == 3
            set_sprite(d, c, "quick_on_v13" if on else "quick_off_v13")
            set_color(d, find(d, c, "文字"), *( (60,36,12) if on else (255,246,236)))
        set_label(d, find(d, panel, "抽水值/数值"), "5%")
        set_label(d, find(d, panel, "自动信息/准入值"), "50 分")
        set_label(d, find(d, panel, "自动信息/人数值"), "8 人")
        set_label(d, find(d, panel, "自动信息/时长值"), "30 分钟")
        set_label(d, find(d, panel, "底皮说明"), "准入由底皮自动指导")
        set_label(d, find(d, panel, "房费提示"), "房间未开启：开房不扣钻石")
        d[find(d, panel, "创建提示")]["_active"] = False
        d[find(d, panel, "房费提示")]["_active"] = True
    elif scene == "pool":
        d[pool]["_active"] = True; d[rules]["_active"] = False; d[create]["_active"] = False
        sw = find(d, pool, "池总开关行/池总开关")
        d[find(d, sw, "开")]["_active"] = False; d[find(d, sw, "关")]["_active"] = True
        set_label(d, find(d, pool, "卡片说明"), "各牌型比例与底皮奖池数量 · 俱乐部 678565")
        set_label(d, find(d, pool, "合计"), "奖池 club-678565 · 池未开启：不进池、不派奖，奖池配置不可修改")
        vals = ["20", "10", "10", "2", "2"]
        for i in range(5):
            r = find(d, pool, "滚动/view/content/行_%d" % i)
            d[find(d, r, "开关_%d/开" % i)]["_active"] = True
            d[find(d, r, "开关_%d/关" % i)]["_active"] = False
            set_label(d, find(d, r, "比例_%d/数值" % i), vals[i] + "%")
        for i in range(8):
            r = find(d, pool, "滚动/view/content/底皮行_%d" % i)
            set_label(d, find(d, r, "数量_%d/数值" % i), "0 元")
        if scroll_y:
            vi = find(d, pool, "滚动/view")
            # 模拟滚动：由 preview 直接在 mask 裁剪前平移 content
    canvas = Image.new("RGBA", (750, H), (0, 0, 0, 0))
    render_node(d, root, canvas, (0, 0, 750, H))
    canvas.convert("RGB").save(out)
    print("saved", out)

if __name__ == "__main__":
    outdir = os.path.join(ROOT, "design-previews/效果图V10-new/11-游戏设置-V13")
    os.makedirs(outdir, exist_ok=True)
    for H in (1624, 1334):
        for sc in ("pool", "rules", "create"):
            render_scene(sc, H, os.path.join(outdir, "preview_%s_%d.png" % (sc, H)))
