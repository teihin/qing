# -*- coding: utf-8 -*-
"""读取 panelGivePad.prefab 按默认进入状态近似渲染 750x1624 预览，并与参考图并排对比。"""
import os, json, copy
from PIL import Image, ImageDraw, ImageFont
ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/70-玩家赠送V27")
PREV = os.path.join(ROOT, "design-previews/效果图V10-new/70-玩家赠送V27")
A16 = os.path.join(ROOT, "assets/V10/56-玩家上下分-V16")
A17 = os.path.join(ROOT, "assets/V10/57-赠送金币-V17")
A27 = os.path.join(ROOT, "assets/V10/70-玩家赠送V27")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
I16 = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/56-玩家上下分-V16/updown_ids_v16.json"), encoding="utf-8"))["ids"]
I17 = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/57-赠送金币-V17/give_ids_v17.json"), encoding="utf-8"))["ids"]
INNER_SF = json.load(open(os.path.join(A27, "ud_avatar_inner_v27.png.meta"), encoding="utf-8"))["subMetas"]["ud_avatar_inner_v27"]["uuid"]
SF2NAME = {}; ASSETDIR = {}
for k, v in I16.items(): SF2NAME[v["sf"]] = k; ASSETDIR[k] = A16
for k, v in I17.items(): SF2NAME[v["sf"]] = k; ASSETDIR[k] = A17
SF2NAME[INNER_SF] = "ud_avatar_inner_v27"; ASSETDIR["ud_avatar_inner_v27"] = A27
IDS = {**I16, **I17, "ud_avatar_inner_v27": {"w": 144, "h": 144, "border": [0, 0, 0, 0]}}

d = json.load(open(os.path.join(ROOT, "assets/resources/UI/panelGivePad.prefab"), encoding="utf-8"))
d = copy.deepcopy(d)

def R(x): return d[x["__id__"]] if isinstance(x, dict) and "__id__" in x else None

def find(path):
    cur = 1
    if path == "": return cur
    for part in path.split("/"):
        nxt = None
        for ch in d[cur].get("_children", []):
            if d[ch["__id__"]].get("_name") == part: nxt = ch["__id__"]; break
        if nxt is None: return None
        cur = nxt
    return cur

def comp(i, t):
    for c in d[i].get("_components", []):
        cc = d[c["__id__"]]
        if cc.get("__type__") == t: return cc
    return None

def setlbl(i, text=None):
    l = comp(i, "cc.Label")
    if l and text is not None:
        l["_string"] = text; l["_N$string"] = text

# 按 panelGivePad.start() 的默认状态（strNum 为空、输入金额激活、固定金额隐藏、ID 写入）
setlbl(find("bk/name"), "欲望失宠")
setlbl(find("bk/id"), "974573")
d[find("bk/金额")]["_active"] = False

_cache = {}
def asset(name):
    if name not in _cache:
        _cache[name] = Image.open(os.path.join(ASSETDIR[name], name + ".png")).convert("RGBA")
    return _cache[name]

def draw9(dst, im, x, y, w, h, b):
    t, bo, l, r = b
    if sum(b) == 0 or (w <= l + r or h <= t + bo):
        dst.alpha_composite(im.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS),
                            (int(round(x)), int(round(y)))); return
    iw, ih = im.size
    xs = [(0, l, 0, l), (l, iw - r, l, w - r), (iw - r, iw, w - r, w)]
    ys = [(0, t, 0, t), (t, ih - bo, t, h - bo), (ih - bo, ih, h - bo, h)]
    for sy0, sy1, dy0, dy1 in ys:
        for sx0, sx1, dx0, dx1 in xs:
            if sx1 <= sx0 or sy1 <= sy0 or dx1 <= dx0 or dy1 <= dy0: continue
            piece = im.crop((sx0, sy0, sx1, sy1)).resize(
                (max(1, int(round(dx1 - dx0))), max(1, int(round(dy1 - dy0)))), Image.LANCZOS)
            dst.alpha_composite(piece, (int(round(x + dx0)), int(round(y + dy0))))

def render():
    W, H = 750, 1624
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    def walk(ni, px, py, box=None):
        n = d[ni]
        ax = n.get("_anchorPoint", {}).get("x", 0.5); ay = n.get("_anchorPoint", {}).get("y", 0.5)
        w = n["_contentSize"]["width"]; h = n["_contentSize"]["height"]
        trs = n.get("_trs", {}).get("array", [0, 0, 0, 0, 0, 0, 1, 1, 1, 1])
        if ni == 1: cx, cy, w, h = 375, 812, 750, 1624
        else: cx = px + trs[0]; cy = py - trs[1]
        if box is not None:
            pl, pt, pw_, ph = box
            for c in n.get("_components", []):
                cc = R(c)
                if cc and cc.get("__type__") == "cc.Widget" and cc.get("_enabled"):
                    f = cc.get("_alignFlags", 0)
                    # Cocos AlignFlags: TOP=1, MID=2, BOT=4, LEFT=8, CENTER=16, RIGHT=32
                    if (f & 8) and (f & 32):
                        L = cc.get("_left", 0); Rr = cc.get("_right", 0); w = pw_ - L - Rr; cx = pl + L + w * ax
                    elif (f & 32): cx = pl + pw_ - cc.get("_right", 0) - w * (1 - ax)
                    elif (f & 8): cx = pl + cc.get("_left", 0) + w * ax
                    elif (f & 16): cx = pl + pw_ / 2
                    if (f & 1) and (f & 4):
                        T = cc.get("_top", 0); B = cc.get("_bottom", 0); h = ph - T - B; cy = pt + T + h * (1 - ay)
                    elif (f & 4): cy = pt + ph - cc.get("_bottom", 0) - h * ay
                    elif (f & 1): cy = pt + cc.get("_top", 0) + h * (1 - ay)
                    elif (f & 2): cy = pt + ph / 2
        left = cx - w * ax; top = cy - h * (1 - ay)
        if not n.get("_active", True): return
        for c in n.get("_components", []):
            cc = R(c)
            if not cc or cc.get("_enabled") is False: continue
            t = cc.get("__type__")
            if t == "cc.Sprite":
                sf = cc.get("_spriteFrame") or {}
                nm = SF2NAME.get(sf.get("__uuid__"))
                if not nm: continue
                im = asset(nm); b = IDS[nm]["border"] if cc.get("_type") == 1 else (0, 0, 0, 0)
                draw9(canvas, im, left, top, w, h, b)
            elif t == "cc.Label":
                s = cc.get("_string", "") or ""
                if not s: continue
                fs = cc.get("_fontSize", 28)
                col = n.get("_color", {"r": 255, "g": 255, "b": 255, "a": 255})
                f = ImageFont.truetype(FONT, fs)
                ha = cc.get("_N$horizontalAlign", 0); va = cc.get("_N$verticalAlign", 1)
                tx = left if ha == 0 else (left + w / 2 if ha == 1 else left + w)
                ty = top + h / 2 if va == 1 else (top if va == 0 else top + h)
                anchor = {0: "l", 1: "m", 2: "r"}[ha] + "m"
                tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(tmp)
                ol = None
                for c2 in n.get("_components", []):
                    c3 = R(c2)
                    if c3 and c3.get("__type__") == "cc.LabelOutline" and c3.get("_enabled"): ol = c3
                if ol:
                    oc = ol["_color"]; ow = int(round(ol.get("_width", 1) or 1))
                    for dx, dy in [(-ow, 0), (ow, 0), (0, -ow), (0, ow), (-1, -1), (1, 1)]:
                        dr.text((tx + dx, ty + dy), s, font=f, fill=(oc["r"], oc["g"], oc["b"], oc["a"]), anchor=anchor)
                dr.text((tx, ty), s, font=f,
                        fill=(col.get("r", 255), col.get("g", 255), col.get("b", 255), col.get("a", 255)), anchor=anchor)
                canvas.alpha_composite(tmp)
        for ch in n.get("_children", []):
            walk(ch["__id__"], cx, cy, (left, top, w, h))
    walk(1, 0, 0, None)
    return canvas.convert("RGB")

if __name__ == "__main__":
    screen = render()
    screen.save(os.path.join(PREV, "preview_givepad_1624.png"))
    ref = Image.open(os.path.join(SRC, "ref_give_player.jpg")).convert("RGB").resize((750, 1624), Image.LANCZOS)
    cmp = Image.new("RGB", (1510, 1624), (0, 0, 0)); cmp.paste(ref, (0, 0)); cmp.paste(screen, (760, 0))
    cmp.save(os.path.join(PREV, "01-对比-玩家赠送-左参考右预览.png"))
    # 2x 近景检查
    crop = screen.crop((0, 379, 750, 1245)).resize((1500, 1732), Image.LANCZOS)
    crop.save(os.path.join(PREV, "02-预览放大-2x.png"))
    print("saved preview")
