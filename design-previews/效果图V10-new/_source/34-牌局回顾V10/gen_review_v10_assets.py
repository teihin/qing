# -*- coding: utf-8 -*-
"""V10 牌局回顾（34-牌局回顾V10）正式切图生成器，输出 2x PNG 到 assets/V10/20-牌局回顾与文字牌谱/。
保留同名旧资源 UUID/sf（仅更新像素宽高），新资源写入 review_v10_ids.json。"""
import os, json, uuid, math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
OUT = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"
S = 2
os.makedirs(OUT, exist_ok=True)
IDS = {}
if os.path.exists(os.path.join(SRCDIR, "review_v10_ids.json")):
    try:
        IDS = json.load(open(os.path.join(SRCDIR, "review_v10_ids.json"), encoding="utf-8")).get("ids", {})
    except Exception:
        IDS = {}
NEW_IDS = {}


def fnt(size, heiti=False):
    if heiti:
        return ImageFont.truetype(HEITI, int(round(size * S)), index=1)
    return ImageFont.truetype(FONT, int(round(size * S)))


def cv_new(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))


def vgrad_img(w, h, stops):
    arr = np.zeros((h, w, 4), dtype=np.float32)
    ys = np.linspace(0, 1, h)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]; t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        if not m.any():
            continue
        k = ((ys[m] - t0) / max(1e-6, t1 - t0))[:, None]
        for ch in range(4):
            v0 = c0[ch] if len(c0) > ch else 255
            v1 = c1[ch] if len(c1) > ch else 255
            arr[m, :, ch] = (v0 + (v1 - v0) * k)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def rrect_mask_px(w, h, box, radius):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255)
    return m


def panel(cv, box, radius, _, border_stops=None, bw=2, outer_glow=None, inner_hi=True, top_glow=None):
    """在 cv(2x) 上按逻辑坐标 box 绘制圆角面板。"""
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
    w, h = x1 - x0, y1 - y0
    r = int(radius * S)
    if outer_glow:
        col, al, blur = outer_glow
        pad = int((blur * 3 + 2) * S)
        gm = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), r,
                                             outline=(col[0], col[1], col[2], al), width=max(1, int(bw * S)))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        cv.alpha_composite(gm, (x0 - pad, y0 - pad))
    m = rrect_mask_px(w, h, (0, 0, w - 1, h - 1), r)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # base vertical gradient from passed stops via closure? panel receives stops as 4th arg
    return layer, m, (x0, y0, w, h, r)


def draw_panel(cv, box, radius, base_stops, border_stops=None, bw=2, outer_glow=None, inner_hi=True, top_glow=None):
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
    w, h = x1 - x0, y1 - y0
    r = int(radius * S)
    if outer_glow:
        col, al, blur = outer_glow
        pad = int((blur * 3 + 3) * S)
        gm = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((pad, pad, pad + w - 1, pad + h - 1), r,
                                             outline=(col[0], col[1], col[2], al), width=max(1, int(bw * S)))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        cv.alpha_composite(gm, (x0 - pad, y0 - pad))
    m = rrect_mask_px(w, h, (0, 0, w - 1, h - 1), r)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad_img(w, h, base_stops), (0, 0), m)
    if top_glow:
        tx, ty, rad, col, al = top_glow
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.sqrt(((xx - tx * w)) ** 2 + ((yy - ty * h)) ** 2) / max(1.0, rad * w)
        a = (np.clip(1 - d, 0, 1) ** 2 * al).astype(np.uint8)
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3] = col[0], col[1], col[2], a
        layer.alpha_composite(Image.composite(Image.fromarray(arr, "RGBA"), Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if inner_hi:
        hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.4 * S), w - int(2 * S), h - int(2 * S)),
                                             r, outline=(255, 244, 226, 46), width=max(1, int(1 * S)))
        layer.alpha_composite(Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border_stops:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), r, outline=255, width=max(1, int(bw * S)))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bd.paste(vgrad_img(w, h, border_stops), (0, 0), bm)
        layer.alpha_composite(bd)
        # 内描边暗线
        if r > 6 * S:
            il = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(il).rounded_rectangle((int(bw * S), int(bw * S), w - int(bw * S) - 1, h - int(bw * S) - 1),
                                                 max(1, r - int(bw * S)), outline=(0, 0, 0, 70), width=max(1, int(0.8 * S)))
            layer.alpha_composite(Image.composite(il, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    cv.alpha_composite(layer, (x0, y0))


def draw_text_grad(cv, xy, txt, size, stops, anchor="mm", shadow=None, stroke=0, stroke_fill=None, heiti=False):
    W, H = cv.size
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay); f = fnt(size, heiti)
    px, py = xy[0] * S, xy[1] * S
    if shadow:
        off, scol, blur = shadow
        sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sl).text((px + off[0] * S, py + off[1] * S), txt, font=f, fill=scol, anchor=anchor,
                                stroke_width=int(stroke * S), stroke_fill=scol)
        if blur > 0:
            sl = sl.filter(ImageFilter.GaussianBlur(blur * S))
        lay.alpha_composite(sl)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).text((px, py), txt, font=f, fill=255, anchor=anchor, stroke_width=int(stroke * S),
                           stroke_fill=255)
    bb = m.getbbox()
    if bb:
        x0, y0, x1, y1 = bb
        g = vgrad_img(x1 - x0, y1 - y0, stops)
        sub = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        sub.paste(g, (0, 0), m.crop(bb))
        if stroke and stroke_fill:
            # outline behind gradient
            ol = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(ol).text((px, py), txt, font=f, fill=None, anchor=anchor,
                                    stroke_width=int(stroke * S), stroke_fill=stroke_fill)
            lay.alpha_composite(ol)
        lay.alpha_composite(sub, (x0, y0))
    cv.alpha_composite(lay)


def draw_text(cv, xy, txt, size, fill=None, anchor="mm", shadow=None, stroke=0, stroke_fill=None, heiti=False):
    W, H = cv.size; lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); f = fnt(size, heiti)
    px, py = xy[0] * S, xy[1] * S
    if shadow:
        off, scol = shadow[:2]
        d.text((px + off[0] * S, py + off[1] * S), txt, font=f, fill=scol, anchor=anchor,
               stroke_width=int(stroke * S), stroke_fill=scol)
    if stroke and stroke_fill:
        d.text((px, py), txt, font=f, fill=fill, anchor=anchor, stroke_width=int(stroke * S), stroke_fill=stroke_fill)
    else:
        d.text((px, py), txt, font=f, fill=fill, anchor=anchor)
    cv.alpha_composite(lay)


def diamond(cv, cx, cy, r, color, outline=None, glow=None):
    if glow:
        gc, ga, gr = glow
        pad = int((gr * 3 + r * 2) * S)
        g = Image.new("RGBA", (cv.width, cv.height), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        pts = [((cx + dx) * S, (cy + dy) * S) for dx, dy in [(0, -r), (r, 0), (0, r), (-r, 0)]]
        gd.polygon(pts, fill=(gc[0], gc[1], gc[2], ga))
        g = g.filter(ImageFilter.GaussianBlur(gr * S))
        cv.alpha_composite(g)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(0.9 * S)))
    cv.alpha_composite(lay)


def save_asset(name, cv, w, h, border=None):
    """cv: 2x RGBA；保存为 PNG 并生成/更新 meta（2x 像素尺寸，逻辑尺寸由 Prefab 节点决定）。"""
    pw, ph = int(round(w * S)), int(round(h * S))
    if cv.size != (pw, ph):
        cv = cv.resize((pw, ph), Image.LANCZOS)
    path = os.path.join(OUT, name + ".png")
    cv.save(path)
    mp = path + ".meta"
    if os.path.exists(mp):
        meta = json.load(open(mp, encoding="utf-8"))
        uid = meta["uuid"]
        smeta = next(iter(meta["subMetas"].values()))
        sf = smeta["uuid"]
    else:
        uid = IDS.get(name, {}).get("uuid") or str(uuid.uuid4())
        sf = IDS.get(name, {}).get("sf") or str(uuid.uuid4())
        meta = {"ver": "2.3.7", "uuid": uid, "importer": "texture", "type": "sprite",
                "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
                "genMipmaps": False, "packable": False, "width": pw, "height": ph,
                "platformSettings": {},
                "subMetas": {name: {"ver": "1.0.6", "uuid": sf, "importer": "sprite-frame",
                                    "rawTextureUuid": uid, "trimType": "none", "trimThreshold": 1,
                                    "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                    "width": pw, "height": ph, "rawWidth": pw, "rawHeight": ph,
                                    "borderTop": (border[0] if border else 0),
                                    "borderBottom": (border[1] if border else 0),
                                    "borderLeft": (border[2] if border else 0),
                                    "borderRight": (border[3] if border else 0), "subMetas": {}}}}
    meta["width"], meta["height"] = pw, ph
    for sm in meta.get("subMetas", {}).values():
        for k in ("width", "height", "rawWidth", "rawHeight"):
            if k in sm:
                sm[k] = pw if k in ("width", "rawWidth") else ph
    json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    NEW_IDS[name] = {"uuid": uid, "sf": sf, "w": int(w), "h": int(h), "pxw": pw, "pxh": ph}
    print("saved", name, pw, "x", ph, "sf", sf)


# ============================================================
# 1. 背景 750x1624（黑底 + 暗红流光 + 顶部暗金方块暗纹）
# ============================================================
def make_bg():
    W, H = 750 * S, 1624 * S
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    x = xx / S; y = yy / S
    rgb = np.zeros((H, W, 3), np.float32)
    # base vertical gradient near black
    base_top = np.array([7, 6, 8], np.float32)
    base_bot = np.array([4, 4, 6], np.float32)
    t = np.clip(y / 1624.0, 0, 1)[..., None]
    rgb[:] = base_top * (1 - t) + base_bot * t
    # screen-like radial red glows
    def glow(cx, cy, rad, col, alpha, power=2.0):
        d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / rad
        a = np.clip(1 - d, 0, 1) ** power * alpha
        c = np.array(col, np.float32)
        return c[None, None, :] * a[..., None]
    rgb += glow(375, 40, 430, (92, 20, 20), 0.34, 2.0)       # top center warm
    rgb += glow(360, 175, 360, (120, 30, 22), 0.16, 2.2)
    rgb += glow(760, 1420, 430, (190, 22, 24), 0.62, 2.0)    # bottom-right red
    rgb += glow(760, 1250, 360, (130, 16, 28), 0.26, 2.2)
    rgb += glow(40, 1500, 320, (70, 16, 22), 0.18, 2.2)
    # red swirl arcs bottom right
    canvas = np.zeros((H, W), np.float32)
    def bez(p0, p1, p2, p3, n=300):
        tt = np.linspace(0, 1, n, dtype=np.float32)[:, None]
        p0, p1, p2, p3 = [np.array(p, np.float32) for p in (p0, p1, p2, p3)]
        pts = ((1 - tt) ** 3) * p0 + 3 * ((1 - tt) ** 2) * tt * p1 + 3 * (1 - tt) * (tt ** 2) * p2 + (tt ** 3) * p3
        return np.round(pts * S).astype(np.int32)
    def arc(ctrl, thick, blur, alpha, col):
        nonlocal canvas
        pts = bez(*ctrl)
        c = np.zeros((H, W), np.float32)
        cv2.polylines(c, [pts.reshape(-1, 1, 2)], False, 1.0, max(1, int(round(thick * S))), cv2.LINE_AA)
        if blur > 0:
            c = cv2.GaussianBlur(c, (0, 0), blur * S)
        rgb[:] += np.array(col, np.float32)[None, None, :] * (c * alpha)[..., None]
    arc([(430, 1680), (640, 1540), (810, 1420), (900, 1200)], 5, 16, 0.18, (200, 24, 26))
    arc([(500, 1660), (660, 1550), (790, 1460), (850, 1300)], 1.4, 1.2, 0.75, (255, 96, 80))
    arc([(620, 1640), (700, 1580), (760, 1510), (800, 1430)], 0.8, 0.8, 0.45, (255, 130, 100))
    # top-left faint gold square lattice
    rng = np.random.default_rng(7)
    sq_alpha = np.zeros((H, W), np.float32)
    for row in range(0, 7):
        for col in range(0, 7):
            # staircase pattern density decreasing right/down
            if rng.random() < 0.30 + row * 0.06 + col * 0.02:
                continue
            x0 = 18 + col * 22 + (row % 2) * 6
            y0 = 18 + row * 22
            a = float(np.clip(0.14 - 0.014 * (row + col) + rng.uniform(-0.03, 0.04), 0.02, 0.16))
            x_a, x_b = int(x0 * S), int((x0 + 17) * S)
            y_a, y_b = int(y0 * S), int((y0 + 17) * S)
            sq_alpha[y_a:y_b, x_a:x_a + int(1.6 * S)] = np.maximum(sq_alpha[y_a:y_b, x_a:x_a + int(1.6 * S)], a * 255)
            sq_alpha[y_a:y_a + int(1.6 * S), x_a:x_b] = np.maximum(sq_alpha[y_a:y_a + int(1.6 * S), x_a:x_b], a * 255)
            sq_alpha[y_b - int(1.6 * S):y_b, x_a:x_b] = np.maximum(sq_alpha[y_b - int(1.6 * S):y_b, x_a:x_b], a * 165)
            sq_alpha[y_a:y_b, x_b - int(1.6 * S):x_b] = np.maximum(sq_alpha[y_a:y_b, x_b - int(1.6 * S):x_b], a * 165)
    sq_alpha = cv2.GaussianBlur(sq_alpha, (0, 0), 0.6 * S) * 0.55
    rgb[:] += np.array([190, 140, 74], np.float32)[None, None, :] * (sq_alpha / 255.0)[..., None]
    # subtle vignette darken edges bottom-left
    vig = np.clip(1 - 0.18 * ((x - 375) / 375) ** 2, 0.75, 1.0)
    rgb *= vig[..., None]
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    alpha = np.full((H, W), 255, np.uint8)
    arr = np.dstack([rgb, alpha])
    save_asset("review_bg_ingame_v10", Image.fromarray(arr, "RGBA"), 750, 1624)

make_bg()

# ============================================================
# 2. 关闭按钮 60x60
# ============================================================
cv = cv_new(60, 60)
c = 30
# base translucent dark disc
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.ellipse(((c - 29) * S, (c - 29) * S, (c + 29) * S, (c + 29) * S), fill=(8, 8, 10, 200))
cv.alpha_composite(lay)
# ring gradient
w = 60 * S; cx = cy = 30 * S
yy, xx = np.mgrid[0:w, 0:w].astype(np.float32)
dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / S
ring = np.exp(-((dist - 28.2) / 1.15) ** 2)
g = np.clip((yy / w), 0, 1)
top = np.array([248, 220, 168], np.float32); bot = np.array([126, 82, 44], np.float32)
col = top[None, None, :] * (1 - g[..., None]) + bot[None, None, :] * g[..., None]
arr = np.dstack([np.clip(col, 0, 255), np.clip(ring * 255, 0, 255)]).astype(np.uint8)
cv.alpha_composite(Image.fromarray(arr, "RGBA"))
# faint inner glow ring
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.ellipse(((c - 25.5) * S, (c - 25.5) * S, (c + 25.5) * S, (c + 25.5) * S), outline=(255, 190, 130, 34), width=int(1.2 * S))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.6 * S)))
# X
d0 = 9.6
xl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); xd = ImageDraw.Draw(xl)
for a, b in [((c - d0, c - d0), (c + d0, c + d0)), ((c + d0, c - d0), (c - d0, c + d0))]:
    xd.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=(32, 20, 12, 160), width=int(4.2 * S))
    xd.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=(255, 246, 232, 255), width=int(2.8 * S))
for px, py in [(c - d0, c - d0), (c + d0, c + d0), (c + d0, c - d0), (c - d0, c + d0)]:
    xd.ellipse(((px - 1.4) * S, (py - 1.4) * S, (px + 1.4) * S, (py + 1.4) * S), fill=(255, 246, 232, 255))
cv.alpha_composite(xl.filter(ImageFilter.GaussianBlur(0.25 * S)))
save_asset("review_close_v10", cv, 60, 60)

# ============================================================
# 3. 标题底图（烘焙金色大标题 + 红色下划线）750x162
# ============================================================
cv = cv_new(750, 162)
# soft warm glow behind title
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.ellipse((70 * S, 66 * S, 360 * S, 170 * S), fill=(160, 40, 30, 55))
cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(18 * S)))
draw_text_grad(cv, (202, 113), "牌局回顾", 51,
               [(0, (255, 248, 222, 255)), (0.42, (250, 212, 132, 255)), (0.78, (224, 162, 84, 255)), (1, (168, 102, 42, 255))],
               shadow=((0, 3), (24, 10, 8, 190), 2.2), stroke=1.2, stroke_fill=(34, 16, 8, 220), heiti=True)
# underline with glow
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle((105 * S, 144 * S, 299 * S, 154 * S), int(4 * S), fill=(255, 44, 44, 150))
cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(4 * S)))
ul = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ud = ImageDraw.Draw(ul)
ud.rounded_rectangle((105 * S, 147 * S, 299 * S, 151.5 * S), int(2.2 * S), fill=(228, 32, 44, 255))
ud.rounded_rectangle((105 * S, 147 * S, 205 * S, 150.5 * S), int(1.8 * S), fill=(255, 130, 118, 235))
cv.alpha_composite(ul)
save_asset("review_title_bg_ingame_v10", cv, 750, 162)

# ============================================================
# 4. 地九王徽标 + 金线三钻 276x50
# ============================================================
cv = cv_new(276, 50)
yl = 25.5
ln = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(ln)
for x in range(0, 58):
    a = int(90 * (x / 58.0) + 20)
    ld.line([(x * S, yl * S), ((x + 1) * S, yl * S)], fill=(226, 176, 118, a), width=int(1.1 * S))
cv.alpha_composite(ln.filter(ImageFilter.GaussianBlur(0.3 * S)))
for dx, r in [(62, 4.2), (78, 3.4), (94, 4.2)]:
    diamond(cv, dx, yl, r, (242, 200, 128, 245), outline=(255, 246, 224, 190))
bx0 = 120
draw_panel(cv, (bx0, 0, 276, 50), 25,
           [(0, (58, 26, 26, 248)), (0.5, (32, 15, 16, 248)), (1, (16, 9, 10, 248))],
           border_stops=[(0, (255, 238, 198)), (0.45, (236, 178, 100)), (1, (132, 74, 34))], bw=2.0,
           outer_glow=((255, 176, 90), 70, 3.5), inner_hi=True)
diamond(cv, bx0 + 23, 25, 5.2, (255, 206, 118, 255), outline=(255, 250, 232, 200), glow=((255, 190, 90), 100, 3))
draw_text_grad(cv, (bx0 + 87, 24.5), "地九王", 24,
               [(0, (255, 246, 216, 255)), (0.48, (250, 208, 132, 255)), (1, (226, 150, 76, 255))],
               shadow=((0, 1.5), (24, 8, 8, 190), 0.4))
save_asset("review_mode_badge_v10", cv, 276, 50)

# ============================================================
# 5. 信息条底图 700x68
# ============================================================
cv = cv_new(700, 68)
draw_panel(cv, (0, 0, 700, 68), 20,
           [(0, (18, 15, 16, 248)), (0.55, (10, 9, 11, 250)), (1, (6, 6, 8, 252))],
           border_stops=[(0, (214, 176, 122, 235)), (0.45, (126, 86, 58, 215)), (1, (66, 42, 30, 210))],
           bw=1.6, inner_hi=True)
# inner divider at x=261 (screen 286)
dv = Image.new("RGBA", cv.size, (0, 0, 0, 0)); dd = ImageDraw.Draw(dv)
for y in range(int(16 * S), int(52 * S)):
    t = (y - 16 * S) / (36 * S)
    a = int(130 * math.sin(math.pi * t))
    dd.line([(261 * S, y), (261 * S, y + 1)], fill=(176, 142, 108, a), width=int(0.9 * S))
cv.alpha_composite(dv)
save_asset("review_infobar_v10", cv, 700, 68)

# ============================================================
# 6. 行背景 732x246（视觉 700x214 + 16 外扩）
# ============================================================
def row_bg(name, base_stops, border_stops, glows, outer_glow=None, bw=2.0):
    W_, H_ = 732, 246
    pad = 16; rw, rh = 700, 214
    cv = cv_new(W_, H_)
    # outer subtle shadow/glow
    if outer_glow:
        col, al, blur = outer_glow
        gp = int((blur * 3 + 4) * S)
        gm = Image.new("RGBA", (rw * S + gp * 2, rh * S + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + rw * S - 1, gp + rh * S - 1), 20 * S,
                                             outline=(col[0], col[1], col[2], al), width=int(bw * S))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        cv.alpha_composite(gm, (pad * S - gp, pad * S - gp))
    w, h = rw * S, rh * S
    r = 20 * S
    m = rrect_mask_px(w, h, (0, 0, w - 1, h - 1), r)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad_img(w, h, base_stops), (0, 0), m)
    trans = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for (col, al, cxf, cyf, radf, power) in glows:
        d = np.sqrt((xx - cxf * w) ** 2 + (yy - cyf * h) ** 2) / (radf * w)
        a = (np.clip(1 - d, 0, 1) ** power * al).astype(np.uint8)
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3] = col[0], col[1], col[2], a
        layer.alpha_composite(Image.composite(Image.fromarray(arr, "RGBA"), trans, m))
    # top inner highlight
    hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.2 * S), w - int(2 * S), h - int(2 * S)),
                                         r, outline=(255, 232, 208, 40), width=max(1, int(1 * S)))
    layer.alpha_composite(Image.composite(hi, trans, m))
    # border
    bm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), r, outline=255, width=int(bw * S))
    bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd.paste(vgrad_img(w, h, border_stops), (0, 0), bm)
    layer.alpha_composite(bd)
    # inner thin line
    il = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(il).rounded_rectangle((int(bw * S), int(bw * S), w - int(bw * S) - 1, h - int(bw * S) - 1),
                                         max(1, r - int(bw * S)), outline=(255, 200, 170, 24), width=max(1, int(0.8 * S)))
    layer.alpha_composite(Image.composite(il, trans, m))
    cv.alpha_composite(layer, (pad * S, pad * S))
    save_asset(name, cv, W_, H_)

row_bg("review_row_dealer_v10",
       [(0, (22, 17, 19, 250)), (0.5, (12, 11, 13, 252)), (1, (7, 7, 9, 253))],
       [(0, (230, 192, 146, 235)), (0.35, (176, 112, 82, 220)), (0.72, (104, 58, 48, 210)), (1, (66, 38, 34, 210))],
       [((184, 32, 36), 130, 0.88, 0.26, 0.46, 2.0), ((150, 46, 32), 46, 0.05, 0.22, 0.40, 2.2)],
       outer_glow=((255, 120, 96), 42, 3.5))
row_bg("review_row_open_v10",
       [(0, (26, 16, 18, 250)), (0.5, (15, 11, 13, 252)), (1, (8, 7, 9, 253))],
       [(0, (236, 200, 160, 235)), (0.38, (178, 114, 82, 215)), (1, (92, 48, 40, 210))],
       [((255, 144, 88), 72, 0.40, 0.0, 0.40, 2.0), ((176, 44, 38), 54, 0.05, 0.28, 0.36, 2.2)],
       outer_glow=((255, 150, 110), 40, 4.0))
row_bg("review_row_discard_v10",
       [(0, (19, 18, 20, 248)), (0.55, (12, 11, 13, 250)), (1, (7, 7, 9, 252))],
       [(0, (220, 190, 154, 220)), (0.42, (140, 104, 82, 205)), (1, (68, 50, 44, 205))],
       [((150, 70, 54), 26, 0.05, 0.22, 0.38, 2.2)],
       outer_glow=((150, 120, 96), 34, 3.0))

# ============================================================
# 7. 翻牌按钮 126x54 / 钻标 12x12 / 装饰 104x16
# ============================================================
cv = cv_new(126, 54)
draw_panel(cv, (0, 0, 126, 54), 27,
           [(0, (98, 30, 34, 252)), (0.45, (54, 17, 22, 252)), (1, (26, 10, 14, 252))],
           border_stops=[(0, (255, 242, 208)), (0.4, (250, 188, 118)), (0.78, (200, 84, 60)), (1, (110, 36, 30))],
           bw=2.0, outer_glow=((255, 86, 66), 88, 4.0), inner_hi=True)
hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
hd.rounded_rectangle((12 * S, 5 * S, 114 * S, 18 * S), int(8 * S), fill=(255, 255, 255, 36))
cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(1.6 * S)))
save_asset("review_flip_btn_v10", cv, 126, 54)

cv = cv_new(12, 12)
diamond(cv, 6, 6, 4.2, (255, 226, 172, 255), outline=(255, 250, 236, 170))
save_asset("review_flip_gem_v10", cv, 12, 12)

cv = cv_new(104, 16)
save_asset("review_flip_deco_v10", cv, 104, 16)

# ============================================================
# 8. 页脚装饰 366x20
# ============================================================
cv = cv_new(366, 20)
ln = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(ln)
for x0, x1 in [(66, 156), (210, 300)]:
    n = int((x1 - x0) * S)
    for i in range(n):
        t = i / max(1, n - 1)
        # fade toward both ends
        a = int(110 * (math.sin(math.pi * t) ** 0.7))
        xx0 = x0 * S + i
        ld.line([(xx0, 10 * S), (xx0, 11 * S + 0.6 * S)], fill=(196, 158, 112, a), width=1)
cv.alpha_composite(ln)
diamond(cv, 172, 10, 4.2, (200, 142, 78, 230), glow=((255, 170, 96), 50, 2))
diamond(cv, 183, 10, 4.6, (246, 202, 118, 250), glow=((255, 200, 110), 60, 2))
diamond(cv, 194, 10, 4.2, (232, 52, 58, 245), glow=((255, 60, 60), 70, 2))
save_asset("review_footer_deco_v10", cv, 366, 20)

# ============================================================
# 9. 图例横线 30x5（白色，节点染色）
# ============================================================
cv = cv_new(30, 5)
m = rrect_mask_px(cv.width, cv.height, (0, 0, cv.width - 1, cv.height - 1), int(2.5 * S))
cv.paste(Image.new("RGBA", cv.size, (255, 255, 255, 255)), (0, 0), m)
save_asset("review_rule_v10", cv, 30, 5)

# ============================================================
# 10. Tab 胶囊按钮 312x88 x4
# ============================================================
def tab_asset(name, txt, on):
    cv = cv_new(312, 88)
    if on:
        draw_panel(cv, (0, 0, 312, 88), 44,
                   [(0, (255, 244, 206, 255)), (0.35, (252, 216, 138, 255)), (0.72, (232, 172, 86, 255)), (1, (196, 130, 56, 255))],
                   border_stops=[(0, (255, 250, 228)), (0.5, (255, 222, 152)), (1, (150, 92, 38))], bw=2.2,
                   outer_glow=((255, 196, 104), 105, 4.5), inner_hi=False)
        # top glass highlight
        hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
        hd.rounded_rectangle((14 * S, 5 * S, 298 * S, 30 * S), int(14 * S), fill=(255, 255, 255, 92))
        cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(5 * S)))
        # bottom warm shade
        sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
        sd.rounded_rectangle((8 * S, 58 * S, 304 * S, 85 * S), int(27 * S), fill=(150, 82, 22, 70))
        cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * S)))
        draw_text(cv, (156, 43), txt, 36, (64, 30, 12, 255), anchor="mm", heiti=True,
                  shadow=((0, 1.2), (255, 246, 210, 140)))
    else:
        draw_panel(cv, (0, 0, 312, 88), 44,
                   [(0, (76, 20, 26, 252)), (0.45, (44, 12, 18, 252)), (0.82, (26, 9, 13, 252)), (1, (20, 8, 11, 252))],
                   border_stops=[(0, (255, 214, 168)), (0.42, (204, 114, 66)), (0.8, (126, 52, 40)), (1, (84, 32, 28))],
                   bw=2.0, outer_glow=((255, 58, 58), 74, 4.5), inner_hi=True)
        hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
        hd.rounded_rectangle((14 * S, 5 * S, 298 * S, 24 * S), int(12 * S), fill=(255, 180, 150, 34))
        cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(4 * S)))
        draw_text(cv, (156, 43), txt, 36, (255, 242, 222, 255), anchor="mm", heiti=True,
                  shadow=((0, 2), (18, 5, 6, 190)))
    save_asset(name, cv, 312, 88)

tab_asset("review_tab_huigu_on_v10", "牌局回顾", True)
tab_asset("review_tab_huigu_off_v10", "牌局回顾", False)
tab_asset("review_tab_paipu_on_v10", "文字牌谱", True)
tab_asset("review_tab_paipu_off_v10", "文字牌谱", False)

# ============================================================
# 11. 分页按钮 72x72 x4 + 页码胶囊 282x68
# ============================================================
def pg_asset(name, kind):
    cv = cv_new(72, 72)
    draw_panel(cv, (0, 0, 72, 72), 36,
               [(0, (78, 22, 28, 252)), (0.5, (38, 12, 17, 252)), (1, (18, 8, 11, 252))],
               border_stops=[(0, (255, 232, 188)), (0.42, (226, 166, 100)), (0.8, (126, 62, 44)), (1, (74, 34, 28))],
               bw=2.0, outer_glow=((210, 40, 46), 66, 3.5), inner_hi=True)
    # inner ring
    il = Image.new("RGBA", cv.size, (0, 0, 0, 0)); id_ = ImageDraw.Draw(il)
    id_.ellipse((7 * S, 7 * S, 65 * S, 65 * S), outline=(255, 210, 170, 36), width=int(1 * S))
    cv.alpha_composite(il)
    icon = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(icon)
    c = 36
    def tri(x0, x1, y0, y1, fill, flip=False):
        if flip:
            pts = [(x0 * S, (y0 + y1) / 2 * S), (x1 * S, (y1 + 1) * S), (x1 * S, (y0 - 1) * S)]
        else:
            pts = [(x1 * S, (y0 + y1) / 2 * S), (x0 * S, (y1 + 1) * S), (x0 * S, (y0 - 1) * S)]
        d.polygon(pts, fill=fill)
    col = (248, 224, 178, 255)
    if kind == "first":
        d.rounded_rectangle((24.5 * S, 26 * S, 28 * S, 46 * S), int(1.4 * S), fill=col)
        tri(27.5, 37, 27, 45, col, flip=True)
        tri(35.5, 46.5, 27, 45, col, flip=True)
    elif kind == "prev":
        tri(29, 44, 26, 46, col, flip=True)
    elif kind == "next":
        tri(28, 43, 26, 46, col, flip=False)
    else:
        d.rounded_rectangle((44 * S, 26 * S, 47.5 * S, 46 * S), int(1.4 * S), fill=col)
        tri(25.5, 35.5, 27, 45, col, flip=False)
        tri(33.5, 44.5, 27, 45, col, flip=False)
    # shadow + composite
    sh = icon.filter(ImageFilter.GaussianBlur(1.2 * S))
    arr = np.array(sh); arr[..., :3] = 14; arr[..., 3] = (arr[..., 3] * 0.55).astype(np.uint8)
    cv.alpha_composite(Image.fromarray(arr, "RGBA"), (0, int(1.2 * S)))
    cv.alpha_composite(icon)
    save_asset(name, cv, 72, 72)

pg_asset("review_pg_first_ingame_v10", "first")
pg_asset("review_pg_prev_ingame_v10", "prev")
pg_asset("review_pg_next_ingame_v10", "next")
pg_asset("review_pg_last_ingame_v10", "last")

cv = cv_new(282, 68)
draw_panel(cv, (0, 0, 282, 68), 34,
           [(0, (26, 22, 24, 250)), (0.5, (14, 12, 14, 252)), (1, (8, 8, 10, 252))],
           border_stops=[(0, (204, 172, 132, 225)), (0.45, (118, 92, 70, 190)), (1, (62, 44, 34, 190))],
           bw=1.6, inner_hi=True)
diamond(cv, 22, 34, 4.0, (248, 210, 132, 240), glow=((255, 190, 100), 55, 2.5))
diamond(cv, 260, 34, 4.0, (248, 210, 132, 240), glow=((255, 190, 100), 55, 2.5))
save_asset("review_page_pill_ingame_v10", cv, 282, 68)

# ============================================================
# 12. 头像环 104x104 x3
# ============================================================
def avatar_ring(name, top_col, bot_col, sparkle=False, glow_col=None):
    W_ = 104
    cv = cv_new(W_, W_)
    w = W_ * S; c = w / 2.0
    yy, xx = np.mgrid[0:w, 0:w].astype(np.float32)
    rr = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / S
    # outer soft glow
    if glow_col:
        g = np.exp(-((rr - 45) / 4.2) ** 2)
        arr = np.zeros((w, w, 4), dtype=np.float32)
        arr[..., 0], arr[..., 1], arr[..., 2] = glow_col[0], glow_col[1], glow_col[2]
        arr[..., 3] = g * glow_col[3]
        cv.alpha_composite(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))
    # ring gradient radial-ish
    ring_m = ((rr <= 48.5) & (rr >= 39.5)).astype(np.float32)
    ring_m = cv2.GaussianBlur(ring_m, (0, 0), 0.35 * S)
    # diagonal gradient
    gx = np.clip((xx + yy) / (2.0 * w), 0, 1)
    top = np.array(top_col, np.float32); bot = np.array(bot_col, np.float32)
    col = top[None, None, :] * (1 - gx[..., None]) + bot[None, None, :] * gx[..., None]
    # subtle angular modulation for metal sheen
    ang = np.arctan2(yy - c, xx - c)
    sheen = 0.88 + 0.18 * np.cos(ang + 2.2)
    col = np.clip(col * sheen[..., None], 0, 255)
    arr = np.dstack([col, np.clip(ring_m * 255, 0, 255)]).astype(np.uint8)
    cv.alpha_composite(Image.fromarray(arr, "RGBA"))
    # outer highlight line & inner dark border
    ov = Image.new("RGBA", cv.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.ellipse((c - 48.2 * S, c - 48.2 * S, c + 48.2 * S, c + 48.2 * S), outline=(255, 240, 208, 120), width=int(0.9 * S))
    od.ellipse((c - 40.2 * S, c - 40.2 * S, c + 40.2 * S, c + 40.2 * S), outline=(26, 14, 10, 160), width=int(1.4 * S))
    od.arc((c - 43.5 * S, c - 43.5 * S, c + 43.5 * S, c + 43.5 * S), 205, 320, fill=(255, 250, 232, 195), width=int(1.4 * S))
    cv.alpha_composite(ov.filter(ImageFilter.GaussianBlur(0.3 * S)))
    if sparkle:
        for sx, sy, r in [(18, 20, 3.0), (86, 16, 2.4), (24, 86, 2.0)]:
            lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
            pts = []
            for i in range(8):
                ang2 = -math.pi / 2 + i * math.pi / 4
                rad = r if i % 2 == 0 else r * 0.22
                pts.append(((sx + math.cos(ang2) * rad) * S, (sy + math.sin(ang2) * rad) * S))
            dd.polygon(pts, fill=(255, 248, 226, 230))
            cv.alpha_composite(lay)
    save_asset(name, cv, W_, W_)

avatar_ring("review_avatar_frame_v10", (255, 234, 180), (104, 66, 34), sparkle=True, glow_col=(255, 196, 110, 70))
avatar_ring("review_avatar_ring_open_v10", (255, 228, 182), (118, 66, 46), sparkle=False, glow_col=(255, 122, 88, 62))
avatar_ring("review_avatar_ring_discard_v10", (242, 218, 180), (92, 74, 58), sparkle=False, glow_col=(180, 150, 110, 42))

# ============================================================
# 13. 庄印 38x38 + 状态胶囊 80x30 x3
# ============================================================
cv = cv_new(38, 38)
c = 19
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.ellipse((2 * S, 2 * S, 36 * S, 36 * S), fill=(255, 190, 100, 110))
cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3 * S)))
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.ellipse(((c - 18.5) * S, (c - 18.5) * S, (c + 18.5) * S, (c + 18.5) * S), fill=(40, 22, 10, 255))
cv.alpha_composite(lay)
yy, xx = np.mgrid[0:cv.height, 0:cv.width].astype(np.float32)
rr = np.sqrt((xx - c * S) ** 2 + (yy - c * S) ** 2) / S
m = ((rr <= 16.8)).astype(np.float32)
m = cv2.GaussianBlur(m, (0, 0), 0.3 * S)
g = np.clip(yy / cv.height, 0, 1)
topc = np.array([253, 228, 168], np.float32); botc = np.array([188, 136, 74], np.float32)
col = topc[None, None, :] * (1 - g[..., None]) + botc[None, None, :] * g[..., None]
arr = np.dstack([col, m * 255]).astype(np.uint8)
cv.alpha_composite(Image.fromarray(arr, "RGBA"))
ov = Image.new("RGBA", cv.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
od.ellipse(((c - 16.8) * S, (c - 16.8) * S, (c + 16.8) * S, (c + 16.8) * S), outline=(96, 58, 24, 220), width=int(1.5 * S))
od.arc(((c - 17.5) * S, (c - 17.5) * S, (c + 17.5) * S, (c + 17.5) * S), 200, 330, fill=(255, 248, 220, 180), width=int(1.1 * S))
cv.alpha_composite(ov)
draw_text(cv, (19, 18.5), "庄", 21, (66, 32, 10, 255), anchor="mm", heiti=True)
save_asset("review_dealer_badge_v10", cv, 38, 38)

def badge_asset(name, txt, topc, botc, border_top, border_bot, text_col, glow=None):
    cv = cv_new(80, 30)
    draw_panel(cv, (0, 0, 80, 30), 15, [(0, topc), (0.55, botc), (1, (botc[0] - 10, botc[1] - 8, botc[2] - 8, 255))],
               border_stops=[(0, border_top), (1, border_bot)], bw=1.2, outer_glow=glow, inner_hi=True)
    draw_text(cv, (40, 15), txt, 20, text_col, anchor="mm", shadow=((0, 1), (10, 6, 8, 130), 0, (10, 6, 8, 130)))
    save_asset(name, cv, 80, 30)

badge_asset("review_badge_open_v10", "开牌", (182, 30, 42, 252), (104, 14, 26, 252), (255, 126, 120, 235), (150, 34, 44, 235),
            (255, 240, 236, 255), glow=((255, 60, 66), 80, 2.6))
badge_asset("review_badge_discard_v10", "弃牌", (60, 68, 80, 248), (32, 38, 48, 248), (122, 132, 146, 225), (64, 72, 84, 220),
            (226, 232, 240, 255), glow=None)
badge_asset("review_badge_rest_v10", "休牌", (62, 58, 62, 248), (36, 33, 37, 248), (128, 120, 118, 220), (68, 62, 64, 220),
            (230, 224, 220, 255), glow=None)

# 保存 ids
json.dump({"ids": NEW_IDS}, open(os.path.join(SRCDIR, "review_v10_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("total assets", len(NEW_IDS))