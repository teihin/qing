# -*- coding: utf-8 -*-
"""生成「牌局回顾」V10 正式切图到 assets/V10/10-牌局结算/review/，并写 meta 与 review_ids.json。"""
import os, sys, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
OUTDIR = os.path.join(ROOT, "assets/V10/10-牌局结算/review")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
S = 2
os.makedirs(OUTDIR, exist_ok=True)
sys.path.insert(0, SRC)
import build_review as BR

IDS = {}


def f(size):
    return ImageFont.truetype(FONT, int(round(size * S)))


def vgrad(size, stops):
    w, h = size
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    ys = np.linspace(0, 1, h)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]; t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        k = (ys[m] - t0) / max(1e-6, t1 - t0)
        a0 = c0[3] if len(c0) > 3 else 255; a1 = c1[3] if len(c1) > 3 else 255
        for ch, (v0, v1) in enumerate([(c0[0], c1[0]), (c0[1], c1[1]), (c0[2], c1[2]), (a0, a1)]):
            arr[m, :, ch] = (v0 + (v1 - v0) * k)[:, None]
    return Image.fromarray(arr, "RGBA")


def rgrad(size, inner, outer, cx=0.5, cy=0.5, radius=0.5):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    dx = (xx - cx * w) / (radius * w); dy = (yy - cy * h) / (radius * w)
    d = np.clip(np.sqrt(dx * dx + dy * dy), 0, 1)[..., None]
    arr = np.array(inner, dtype=np.float32)[None, None, :] * (1 - d) + np.array(outer, dtype=np.float32)[None, None, :] * d
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def new_canvas(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))


def soft_glow(cv, cx, cy, radius, color, alpha=140):
    R = int(radius * S); size = R * 2
    if R <= 0:
        return
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - R) ** 2 + (yy - R) ** 2) / R
    a = (np.clip(1 - d, 0, 1) ** 2.2 * alpha).astype(np.uint8)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
    cv.alpha_composite(Image.fromarray(arr, "RGBA"), (int(cx * S - R), int(cy * S - R)))


def text(cv, xy, txt, size, fill, anchor="mm", shadow=None, grad=None, stroke=0, stroke_fill=None):
    w, h = cv.size
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay); fnt = f(size)
    if grad is None:
        if shadow:
            off, scol = shadow
            d.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=fnt, fill=scol, anchor=anchor,
                   stroke_width=stroke, stroke_fill=scol)
        d.text((xy[0] * S, xy[1] * S), txt, font=fnt, fill=fill, anchor=anchor)
    else:
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).text((xy[0] * S, xy[1] * S), txt, font=fnt, fill=255, anchor=anchor)
        bb = m.getbbox()
        if bb:
            x0, y0, x1, y1 = bb
            g = vgrad((x1 - x0, y1 - y0), grad)
            sub = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
            sub.paste(g, (0, 0), m.crop(bb))
            if shadow:
                off, scol = shadow
                sl = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sl)
                sd.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=fnt, fill=scol, anchor=anchor,
                        stroke_width=stroke, stroke_fill=scol)
                lay.alpha_composite(sl)
            lay.alpha_composite(sub, (x0, y0))
    cv.alpha_composite(lay)


def rrect_mask(size, box, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255)
    return m


def panel(cv, box, radius, stops, border_stops=None, bw=2, top_hi=True, glow=None, outer_glow=None):
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
    w, h = x1 - x0, y1 - y0
    if outer_glow:
        col, al, blur, pad = outer_glow
        gp = int((pad + blur * 2) * S)
        gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), int(radius * S),
                                             outline=(col[0], col[1], col[2], al), width=int(bw * S))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        cv.alpha_composite(gm, (x0 - gp, y0 - gp))
    m = rrect_mask((w, h), (0, 0, w - 1, h - 1), int(radius * S))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad((w, h), stops), (0, 0), m)
    if top_hi:
        hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.5 * S), w - int(2 * S), h - int(2 * S)),
                                             int(radius * S), outline=(255, 210, 210, 42), width=max(1, int(1 * S)))
        layer.alpha_composite(Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border_stops:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=int(bw * S))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bd.paste(vgrad((w, h), border_stops), (0, 0), bm)
        layer.alpha_composite(bd)
    if glow:
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S),
                                             outline=(glow[0][0], glow[0][1], glow[0][2], glow[1]), width=int(glow[2] * S))
        gl = gl.filter(ImageFilter.GaussianBlur(6 * S))
        base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        base.alpha_composite(gl); base.alpha_composite(layer); layer = base
    cv.alpha_composite(layer, (x0, y0))


def diamond(cv, cx, cy, r, color, outline=None):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(1.2 * S)))
    cv.alpha_composite(lay)


def star4(cv, cx, cy, r, color, core=None, alpha=235):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    r2 = max(1.0, r * 0.22)
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else r2
        pts.append(((cx + math.cos(ang) * rr) * S, (cy + math.sin(ang) * rr) * S))
    d.polygon(pts, fill=color + (alpha,))
    if core:
        cr = max(0.8, r * 0.16)
        d.ellipse(((cx - cr) * S, (cy - cr) * S, (cx + cr) * S, (cy + cr) * S), fill=core + (255,))
    cv.alpha_composite(lay)


def finish(name, cv, w, h, scale_to=None):
    out = cv.resize((int(w), int(h)), Image.LANCZOS) if scale_to is None else cv.resize((int(w), int(h)), Image.LANCZOS)
    out.save(os.path.join(OUTDIR, name + ".png"))
    IDS[name] = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4()), "w": int(w), "h": int(h)}
    print("saved", name, out.size)


# ============ 1. row backgrounds 742x288 (710x256 + 16 glow pad) ============
def row_bg(name, base_stops, border_stops, left_glow, right_glow, bw, sheen, sparks, outer_glow):
    W_, H_ = 742, 288
    pad = 16
    rw, rh = 710, 256
    cv = new_canvas(W_, H_)
    x0, y0, x1, y1 = int(pad * S), int(pad * S), int((pad + rw) * S), int((pad + rh) * S)
    w, h = x1 - x0, y1 - y0
    radius = 24
    col, al, blur = outer_glow
    gp = int(blur * 2 * S)
    gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
    ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), int(radius * S),
                                         outline=(col[0], col[1], col[2], al), width=int(bw * S))
    gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
    cv.alpha_composite(gm, (x0 - gp, y0 - gp))
    m = rrect_mask((w, h), (0, 0, w - 1, h - 1), int(radius * S))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad((w, h), base_stops), (0, 0), m)
    trans = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def masked_add(overlay):
        layer.alpha_composite(Image.composite(overlay, trans, m))

    def radial(color, alpha_, cx_f, cy_f, rad_f):
        yy_, xx_ = np.mgrid[0:h, 0:w]
        xf = xx_ / max(1, w - 1); yf = yy_ / max(1, h - 1)
        d = np.sqrt(((xf - cx_f) * w) ** 2 + ((yf - cy_f) * h) ** 2) / (rad_f * w)
        a = (np.clip(1 - d, 0, 1) ** 2 * alpha_).astype(np.uint8)
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
        return Image.fromarray(arr, "RGBA")
    if left_glow: masked_add(radial(*left_glow))
    if right_glow: masked_add(radial(*right_glow))
    if sheen:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
        sd.polygon([(w * 0.10, 0), (w * 0.34, 0), (w * 0.20, h), (-w * 0.04, h)], fill=(255, 255, 255, sheen))
        sd.polygon([(w * 0.60, 0), (w * 0.68, 0), (w * 0.54, h), (w * 0.46, h)], fill=(255, 255, 255, int(sheen * 0.55)))
        sh = sh.filter(ImageFilter.GaussianBlur(3 * S))
        masked_add(sh)
    hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.5 * S), w - int(2 * S), h - int(2 * S)),
                                         int(radius * S), outline=(255, 235, 225, 62), width=max(1, int(1 * S)))
    masked_add(hi)
    bm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=int(bw * S))
    bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd.paste(vgrad((w, h), border_stops), (0, 0), bm)
    layer.alpha_composite(bd)
    ig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ig).rounded_rectangle((int(1.5 * S), int(1.5 * S), w - int(2.5 * S), h - int(2.5 * S)),
                                         int(radius * S), outline=(255, 220, 200, 120), width=int(1.5 * S))
    ig = ig.filter(ImageFilter.GaussianBlur(2.2 * S))
    layer.alpha_composite(Image.composite(ig, trans, m))
    cv.alpha_composite(layer, (x0, y0))
    for sx, sy, sr, scol, score in sparks:
        star4(cv, pad + sx, pad + sy, sr, scol, core=score)
    finish(name, cv, W_, H_)


row_bg("review_row_dealer",
       [(0, (82, 26, 28, 238)), (0.42, (46, 18, 22, 240)), (1, (18, 10, 14, 242))],
       [(0, (255, 224, 178)), (0.34, (248, 112, 84)), (0.72, (180, 44, 48)), (1, (112, 22, 28))],
       ((255, 176, 92), 100, 0.08, 0.42, 0.46), ((255, 52, 66), 96, 0.96, 0.34, 0.46),
       2.1, 34, [(32, 28, 6.2, (255, 246, 214), (255, 255, 255)), (676, 34, 4.2, (255, 208, 160), (255, 255, 255))],
       ((255, 104, 84), 120, 6))
row_bg("review_row_open",
       [(0, (62, 22, 28, 238)), (0.5, (32, 15, 20, 240)), (1, (16, 10, 14, 242))],
       [(0, (255, 190, 180)), (0.42, (226, 76, 82)), (1, (102, 24, 32))],
       ((255, 84, 92), 72, 0.08, 0.45, 0.42), ((255, 176, 104), 58, 0.95, 0.5, 0.40),
       2.1, 24, [(40, 34, 4.2, (255, 226, 204), (255, 255, 255))],
       ((255, 56, 68), 92, 5))
row_bg("review_row_discard",
       [(0, (34, 26, 30, 234)), (0.5, (22, 16, 21, 238)), (1, (12, 9, 13, 242))],
       [(0, (232, 198, 190)), (0.5, (142, 88, 86)), (1, (68, 34, 38))],
       ((255, 124, 112), 44, 0.10, 0.45, 0.40), ((255, 80, 90), 52, 0.95, 0.5, 0.45),
       2.1, 18, [],
       ((112, 42, 50), 98, 4))

# ============ 2. avatar rings 126x126 ============
def ring_asset(name, hi, lo, glow):
    W_ = H_ = 126
    K = 3
    w = W_ * K
    cv = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    c = w / 2
    # 外发光
    yy, xx = np.mgrid[0:w, 0:w]
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (62 * K)
    a = (np.clip(1 - d, 0, 1) ** 1.6 * 120).astype(np.uint8)
    arr = np.zeros((w, w, 4), dtype=np.uint8)
    arr[..., 0] = glow[0]; arr[..., 1] = glow[1]; arr[..., 2] = glow[2]; arr[..., 3] = a
    cv.alpha_composite(Image.fromarray(arr, "RGBA"))
    # 渐变圆环（外半径 61K，内孔 51K）
    R = 61 * K; r_in = 51 * K
    d2 = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    ring_mask = ((d2 <= R) & (d2 >= r_in)).astype(np.uint8) * 255
    grad = rgrad((w, w), hi + (255,), lo + (255,), cx=0.32, cy=0.22, radius=0.82)
    ring = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    ring.paste(grad, (0, 0), Image.fromarray(ring_mask, "L"))
    cv.alpha_composite(ring)
    # 内/外细线
    ov = Image.new("RGBA", (w, w), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.ellipse((c - R, c - R, c + R, c + R), outline=(255, 248, 236, 160), width=max(1, int(1.4 * K)))
    od.ellipse((c - r_in, c - r_in, c + r_in, c + r_in), outline=(0, 0, 0, 110), width=max(1, int(1.4 * K)))
    od.arc((c - R + 4 * K, c - R + 4 * K, c + R - 4 * K, c + R - 4 * K), 200, 330,
           fill=(255, 250, 240, 225), width=max(1, int(2.2 * K)))
    ov = ov.filter(ImageFilter.GaussianBlur(0.5 * K))
    cv.alpha_composite(ov)
    # 左上小星芒
    lay = Image.new("RGBA", (w, w), (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
    sx, sy, r = 29 * K, 24 * K, 5.0 * K
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else max(1, r * 0.22)
        pts.append((sx + math.cos(ang) * rr, sy + math.sin(ang) * rr))
    dd.polygon(pts, fill=(255, 246, 220, 235))
    cv.alpha_composite(lay)
    finish(name, cv.resize((W_, H_), Image.LANCZOS), W_, H_)


ring_asset("review_ring_dealer", (255, 246, 206), (184, 110, 48), (255, 168, 82))
ring_asset("review_ring_open", (255, 224, 202), (154, 66, 62), (255, 92, 96))
ring_asset("review_ring_discard", (246, 226, 214), (126, 84, 82), (214, 110, 100))

# ============ 3. state badges 82x30 ============
def badge_asset(name, txt, red=True):
    W_, H_ = 82, 30
    cv = new_canvas(W_, H_)
    if red:
        panel(cv, (0, 0, W_, H_), 15,
              [(0, (255, 106, 104, 255)), (0.5, (236, 52, 62, 255)), (1, (162, 16, 28, 255))],
              border_stops=[(0, (255, 214, 208)), (0.5, (255, 126, 126)), (1, (170, 30, 40))], bw=1.6,
              outer_glow=((255, 60, 70), 105, 3, 0))
        text(cv, (W_ / 2, H_ / 2 + 0.5), txt, 20, (255, 250, 246), anchor="mm", shadow=((0, 1), (40, 4, 8, 150)))
    else:
        panel(cv, (0, 0, W_, H_), 15,
              [(0, (52, 40, 44, 240)), (1, (26, 20, 24, 242))],
              border_stops=[(0, (206, 178, 170)), (0.5, (132, 98, 94)), (1, (72, 48, 50))], bw=1.6)
        text(cv, (W_ / 2, H_ / 2 + 0.5), txt, 20, (214, 194, 186), anchor="mm", shadow=((0, 1), (14, 8, 10, 160)))
    finish(name, cv, W_, H_)


badge_asset("review_badge_open", "开牌", True)
badge_asset("review_badge_discard", "弃牌", False)
badge_asset("review_badge_rest", "休牌", False)

# ============ 4. dealer seal 38x38 ============
cv = new_canvas(38, 38)
soft_glow(cv, 19, 19, 22, (255, 178, 84), 110)
panel(cv, (2, 2, 36, 36), 17,
      [(0, (255, 246, 206)), (0.45, (255, 204, 112)), (1, (196, 120, 46))],
      border_stops=[(0, (255, 252, 230)), (0.5, (255, 214, 132)), (1, (152, 88, 32))], bw=1.8)
text(cv, (19, 19.5), "庄", 22, (74, 26, 10), anchor="mm", shadow=((0, 1), (255, 236, 180, 110)))
finish("review_dealer_seal", cv, 38, 38)

# ============ 5. mode tag 96x34 ============
cv = new_canvas(96, 34)
panel(cv, (0, 0, 96, 34), 16,
      [(0, (48, 26, 26, 242)), (1, (20, 12, 15, 242))],
      border_stops=[(0, (255, 234, 190)), (0.5, (236, 162, 92)), (1, (136, 72, 36))], bw=1.8)
text(cv, (48, 17.5), "地九王", 18, None, anchor="mm",
     grad=[(0, (255, 248, 220)), (1, (242, 194, 122))])
finish("review_mode_tag", cv, 96, 34)

# ============ 6. back button 84x84 ============
cv = new_canvas(84, 84)
soft_glow(cv, 42, 42, 44, (255, 60, 72), 65)
panel(cv, (4, 4, 80, 80), 38,
      [(0, (40, 16, 22, 242)), (1, (10, 7, 11, 242))],
      border_stops=[(0, (255, 170, 170)), (0.45, (232, 52, 64)), (1, (120, 14, 24))], bw=2.4,
      outer_glow=((255, 50, 62), 120, 3, 0))
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([((42 + 6) * S, (42 - 12) * S), ((42 - 8) * S, 42 * S), ((42 + 6) * S, (42 + 12) * S)],
       fill=(255, 250, 250, 255), width=int(4.2 * S), joint="curve")
cv.alpha_composite(lay)
finish("review_back_btn", cv, 84, 84)

# ============ 7. title bg 750x130 ============
W_, H_ = 750, 130
cv = new_canvas(W_, H_)
ov = np.zeros((H_ * S, W_ * S, 4), dtype=np.uint8)
ov[..., 0:3] = [10, 6, 9]
alpha = (88 * np.clip((1 - np.linspace(0, 1, H_ * S)) * 1.3, 0, 1)).astype(np.uint8)
ov[..., 3] = alpha[:, None]
cv.alpha_composite(Image.fromarray(ov, "RGBA"))
soft_glow(cv, 230, 62, 250, (230, 30, 48), 78)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.rounded_rectangle((114 * S, 110 * S, 300 * S, 115 * S), int(2.5 * S), fill=(238, 38, 52, 255))
d.rounded_rectangle((114 * S, 110 * S, 214 * S, 115 * S), int(2.5 * S), fill=(255, 150, 150, 255))
d.line([(468 * S, 84 * S), (604 * S, 84 * S)], fill=(255, 150, 154, 110), width=int(1.2 * S))
d.line([(674 * S, 84 * S), (712 * S, 84 * S)], fill=(255, 150, 154, 110), width=int(1.2 * S))
cv.alpha_composite(lay)
diamond(cv, 622, 84, 7, (246, 204, 128, 255), outline=(255, 250, 236, 180))
diamond(cv, 640, 84, 5.5, (255, 98, 106, 255), outline=(255, 250, 236, 180))
diamond(cv, 656, 84, 7, (140, 226, 250, 255), outline=(255, 250, 236, 180))
finish("review_title_bg", cv, W_, H_)

# ============ 8. info bar 702x84 ============
W_, H_ = 702, 84
cv = new_canvas(W_, H_)
panel(cv, (0, 0, W_, H_), 22,
      [(0, (36, 17, 23, 234)), (0.5, (20, 11, 16, 236)), (1, (10, 7, 11, 236))],
      border_stops=[(0, (255, 170, 170)), (0.45, (224, 50, 62)), (1, (108, 14, 24))], bw=2.2,
      outer_glow=((255, 48, 60), 92, 4, 0))
lg = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lg)
# bar positions: left legend bars relative to pill (screen x 24..726)
for x0, y, rgb in [(24, 42, (248, 214, 72)), (144, 42, (255, 78, 86))]:
    ld.rounded_rectangle((x0 * S, (y - 2.5) * S, (x0 + 30) * S, (y + 2.5) * S), int(2.5 * S), fill=rgb + (255,))
    ld.rounded_rectangle(((x0 + 2) * S, (y - 2.2) * S, (x0 + 20) * S, (y - 0.6) * S), int(1 * S),
                         fill=(255, 255, 255, 110))
ld.line([(256 * S, 16 * S), (256 * S, 68 * S)], fill=(255, 150, 156, 95), width=int(1.3 * S))
cv.alpha_composite(lg)
text(cv, (64, 43), "底牌", 24, (250, 242, 236), anchor="lm")
text(cv, (184, 43), "尾飞", 24, (250, 242, 236), anchor="lm")
finish("review_infobar", cv, W_, H_)

# ============ 9. pagination ============
# page pill 286x72
W_, H_ = 286, 72
cv = new_canvas(W_, H_)
panel(cv, (0, 0, W_, H_), 20,
      [(0, (38, 18, 24, 242)), (0.5, (20, 11, 17, 242)), (1, (10, 7, 11, 242))],
      border_stops=[(0, (255, 184, 170)), (0.45, (224, 54, 64)), (1, (108, 16, 26))], bw=2.2,
      outer_glow=((255, 48, 60), 86, 3, 0))
diamond(cv, 24, 36, 5, (246, 204, 128, 220))
diamond(cv, 262, 36, 5, (140, 226, 250, 220))
finish("review_page_pill", cv, W_, H_)


def pg_btn(name, kind):
    W_ = H_ = 82
    cv = new_canvas(W_, H_)
    soft_glow(cv, 41, 41, 46, (255, 54, 66), 65)
    panel(cv, (3, 3, 79, 79), 38,
          [(0, (58, 24, 30, 246)), (0.46, (28, 14, 20, 246)), (1, (12, 8, 12, 246))],
          border_stops=[(0, (255, 226, 190)), (0.34, (244, 118, 102)), (0.7, (196, 54, 62)), (1, (104, 20, 28))], bw=2.3,
          outer_glow=((255, 52, 64), 115, 3, 0))
    hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
    hd.arc((11 * S, 9 * S, 71 * S, 73 * S), 200, 330, fill=(255, 246, 236, 92), width=max(1, int(1.6 * S)))
    cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(0.8 * S)))
    col = (255, 246, 232, 255)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cx = cy = 41

    def tri(pts):
        d.polygon([(p[0] * S, p[1] * S) for p in pts], fill=col)
    if kind == "first":
        d.rounded_rectangle(((cx - 14) * S, (cy - 10) * S, (cx - 9) * S, (cy + 10) * S), int(2 * S), fill=col)
        tri([(cx + 11, cy - 11), (cx + 11, cy + 11), (cx - 2, cy)])
    elif kind == "prev":
        tri([(cx + 7, cy - 12), (cx + 7, cy + 12), (cx - 8, cy)])
    elif kind == "next":
        tri([(cx - 7, cy - 12), (cx - 7, cy + 12), (cx + 8, cy)])
    else:
        d.rounded_rectangle(((cx + 9) * S, (cy - 10) * S, (cx + 14) * S, (cy + 10) * S), int(2 * S), fill=col)
        tri([(cx - 11, cy - 11), (cx - 11, cy + 11), (cx + 2, cy)])
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2.0 * S)))
    cv.alpha_composite(lay)
    finish(name, cv, W_, H_)


pg_btn("review_pg_first", "first")
pg_btn("review_pg_prev", "prev")
pg_btn("review_pg_next", "next")
pg_btn("review_pg_last", "last")

# ============ 10. tabs 300x78 ============
def tab_asset(name, txt, on):
    W_, H_ = 300, 78
    cv = new_canvas(W_, H_)
    if on:
        panel(cv, (0, 0, W_, H_), 23,
              [(0, (255, 242, 200, 255)), (0.32, (255, 212, 128, 255)), (0.7, (232, 164, 80, 255)), (1, (176, 102, 42, 255))],
              border_stops=[(0, (255, 252, 232)), (0.45, (255, 222, 150)), (1, (156, 92, 34))], bw=2.4,
              glow=((255, 248, 216), 85, 1.5), outer_glow=((255, 178, 84), 135, 4, 0))
        hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
        hd.rounded_rectangle((12 * S, 7 * S, (W_ - 12) * S, 28 * S), int(11 * S), fill=(255, 255, 255, 66))
        cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(2.2 * S)))
        text(cv, (W_ / 2, H_ / 2 - 1), txt, 30, (68, 26, 10), anchor="mm", shadow=((0, 1.5), (255, 240, 196, 130)))
    else:
        panel(cv, (0, 0, W_, H_), 23,
              [(0, (40, 19, 25, 242)), (0.5, (24, 12, 18, 242)), (1, (11, 8, 12, 242))],
              border_stops=[(0, (255, 174, 174)), (0.45, (224, 52, 64)), (1, (108, 16, 26))], bw=2.2,
              outer_glow=((255, 48, 60), 62, 3, 0))
        text(cv, (W_ / 2, H_ / 2 - 1), txt, 30, (255, 244, 240), anchor="mm", shadow=((0, 2), (10, 4, 8, 200)))
    finish(name, cv, W_, H_)


tab_asset("review_tab_bg_huigu", "牌局回顾", False)
tab_asset("review_tab_bg_paipu", "文字牌谱", False)
tab_asset("review_tab_on_huigu", "牌局回顾", True)
tab_asset("review_tab_on_paipu", "文字牌谱", True)

# ============ 11. V10 card back 172x228 (display 86x114) ============
im_back = BR.make_card_back(86, 114)
im_back.save(os.path.join(OUTDIR, "review_card_back.png"))
IDS["review_card_back"] = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4()), "w": im_back.size[0], "h": im_back.size[1]}
print("saved review_card_back", im_back.size)

# ============ 12. meta ============
def write_meta(name):
    info = IDS[name]; w, h = info["w"], info["h"]
    meta = {
        "ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
        "subMetas": {name: {
            "ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame", "rawTextureUuid": info["uuid"],
            "trimType": "none", "trimThreshold": 1, "rotated": False, "offsetX": 0, "offsetY": 0,
            "trimX": 0, "trimY": 0, "width": w, "height": h, "rawWidth": w, "rawHeight": h,
            "borderTop": 0, "borderBottom": 0, "borderLeft": 0, "borderRight": 0, "subMetas": {}}
        }
    }
    with open(os.path.join(OUTDIR, name + ".png.meta"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False, indent=2)


for name in IDS:
    write_meta(name)
folder_meta = OUTDIR + ".meta"
if not os.path.exists(folder_meta):
    with open(folder_meta, "w", encoding="utf-8") as fp:
        json.dump({"ver": "1.1.3", "uuid": str(uuid.uuid4()), "importer": "folder", "isBundle": False,
                   "bundleName": "", "priority": 1, "compressionType": {}, "optimizeHotUpdate": {},
                   "inlineSpriteFrames": {}, "isRemoteBundle": {}, "subMetas": {}}, fp, ensure_ascii=False, indent=2)
with open(os.path.join(SRC, "review_ids.json"), "w", encoding="utf-8") as fp:
    json.dump({"ids": IDS}, fp, ensure_ascii=False, indent=2)
print("ALL", len(IDS))