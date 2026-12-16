# -*- coding: utf-8 -*-
"""牌局结算 V10 效果图 v3：黑红玻璃霓虹 + 高端生成式头像光环/奖章，前三名炫彩卡片。"""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
ART = os.path.join(SRC, "art")
BG = os.path.join(ART, "bg_raw2.png")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/10-牌局结算/01-牌局结算.png")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
W, H = 750, 1624
S = 2
CW, CH = W * S, H * S

HALO = {
    "mvp": "halo_mvp.png",
    "gold": "halo_gold.png",
    "cyan": "halo_cyan.png",
    "silver": "halo_silver.png",
    "bronze": "halo_bronze.png",
}
# visible inner hole radius ratio (hole_radius / image_size) measured from generated assets
HOLE_RATIO = {"mvp": 386.5 / 1536, "gold": 399.5 / 1536, "cyan": 342.0 / 1536,
              "silver": 390.5 / 1536, "bronze": 377.5 / 1536}

# lightweight slim rings (v4)
LRING = {"mvp": "ring_mvp.png", "gold": "ring_gold.png", "cyan": "ring_cyan.png", "bronze": "ring_bronze.png"}
LRING_HOLE = {"mvp": 487.0 / 1536, "gold": 475.0 / 1536, "cyan": 479.5 / 1536, "bronze": 597.5 / 1536}

def f(size):
    return ImageFont.truetype(FONT, int(size * S))

def vgrad(size, stops):
    w, h = size
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    ys = np.linspace(0, 1, h)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]; t1, c1 = stops[i + 1]
        m = (ys >= t0) & (ys <= t1)
        k = (ys[m] - t0) / max(1e-6, t1 - t0)
        a0 = c0[3] if len(c0) > 3 else 255
        a1 = c1[3] if len(c1) > 3 else 255
        for ch, (v0, v1) in enumerate([(c0[0], c1[0]), (c0[1], c1[1]), (c0[2], c1[2]), (a0, a1)]):
            arr[m, :, ch] = (v0 + (v1 - v0) * k)[:, None]
    return Image.fromarray(arr, "RGBA")

def rgrad(size, inner, outer, cx=0.5, cy=0.5, radius=0.5):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    dx = (xx - cx * w) / (radius * w)
    dy = (yy - cy * h) / (radius * w)
    d = np.clip(np.sqrt(dx * dx + dy * dy), 0, 1)[..., None]
    arr = np.array(inner, dtype=np.float32)[None, None, :] * (1 - d) + np.array(outer, dtype=np.float32)[None, None, :] * d
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

def rrect_mask(size, box, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255)
    return m

def glow_layer(canvas, cx, cy, radius, color, alpha=140):
    R = int(radius * S); size = R * 2
    if R <= 0:
        return
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - R) ** 2 + (yy - R) ** 2) / R
    a = (np.clip(1 - d, 0, 1) ** 2.2 * alpha).astype(np.uint8)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
    canvas.alpha_composite(Image.fromarray(arr, "RGBA"), (int(cx * S - R), int(cy * S - R)))

def draw_text(canvas, xy, txt, size, fill, anchor="mm", stroke=0, stroke_fill=None, shadow=None, grad=None):
    layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer); font = f(size)
    if grad is None:
        if shadow:
            off, scol = shadow
            d.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=font, fill=scol, anchor=anchor,
                   stroke_width=stroke, stroke_fill=scol)
        d.text((xy[0] * S, xy[1] * S), txt, font=font, fill=fill, anchor=anchor,
               stroke_width=stroke, stroke_fill=stroke_fill)
    else:
        mask = Image.new("L", (CW, CH), 0); md = ImageDraw.Draw(mask)
        md.text((xy[0] * S, xy[1] * S), txt, font=font, fill=255, anchor=anchor)
        bbox = mask.getbbox()
        if bbox:
            x0, y0, x1, y1 = bbox
            g = vgrad((x1 - x0, y1 - y0), grad)
            sub = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
            sub.paste(g, (0, 0), mask.crop(bbox))
            if shadow:
                off, scol = shadow
                sl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); sd = ImageDraw.Draw(sl)
                sd.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=font, fill=scol, anchor=anchor,
                        stroke_width=stroke, stroke_fill=scol)
                layer.alpha_composite(sl)
            layer.alpha_composite(sub, (x0, y0))
    canvas.alpha_composite(layer)

def panel(canvas, box, radius, stops, border_stops=None, border=(225, 42, 54), bw=2, top_hi=True,
          glow=None, outer_glow=None):
    x0, y0, x1, y1 = [int(v * S) for v in box]
    w, h = x1 - x0, y1 - y0
    if outer_glow:
        col, al, blur, pad = outer_glow
        gp = int((pad + blur * 2) * S)
        gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), int(radius * S),
                                             outline=(col[0], col[1], col[2], al), width=int(bw * S))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        canvas.alpha_composite(gm, (x0 - gp, y0 - gp))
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
    elif border:
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(bd).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S),
                                             outline=(border[0], border[1], border[2], border[3] if len(border) > 3 else 255),
                                             width=int(bw * S))
        layer.alpha_composite(bd)
    if glow:
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S),
                                             outline=(glow[0][0], glow[0][1], glow[0][2], glow[1]), width=int(glow[2] * S))
        gl = gl.filter(ImageFilter.GaussianBlur(6 * S))
        base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        base.alpha_composite(gl); base.alpha_composite(layer); layer = base
    canvas.alpha_composite(layer, (x0, y0))

def diamond(canvas, cx, cy, r, color, outline=None):
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(1.2 * S)))
    canvas.alpha_composite(lay)

def star4(canvas, cx, cy, r, color, core=None, alpha=235):
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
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
    canvas.alpha_composite(lay)

# ---- generated halo frames ----
def halo_badge(canvas, cx, cy, size, key, glow_col, glow_alpha, disc_r=None, text_grad=None,
               avatar_text="BY", disc_inner=(78, 26, 34, 255), disc_outer=(12, 8, 13, 255)):
    if disc_r is None:
        disc_r = HOLE_RATIO[key] * size + 1.5
    glow_layer(canvas, cx, cy, size * 0.82, glow_col, glow_alpha)
    glow_layer(canvas, cx, cy, size * 0.52, (255, 245, 240), int(glow_alpha * 0.22))
    # glass disc behind hole
    dsz = int(disc_r * 2 * S) + 4
    disc = rgrad((dsz, dsz), disc_inner, disc_outer, cx=0.42, cy=0.28, radius=0.86)
    dm = Image.new("L", (dsz, dsz), 0)
    ImageDraw.Draw(dm).ellipse((0, 0, dsz - 1, dsz - 1), fill=255)
    dl = Image.new("RGBA", (dsz, dsz), (0, 0, 0, 0))
    dl.paste(disc, (0, 0), dm)
    # inner edge shadow ring for depth
    ImageDraw.Draw(dl).ellipse((2, 2, dsz - 3, dsz - 3), outline=(0, 0, 0, 120), width=max(1, int(1.6 * S)))
    canvas.alpha_composite(dl, (int(cx * S - dsz / 2), int(cy * S - dsz / 2)))
    # generated ornament frame
    frame = Image.open(os.path.join(ART, HALO[key])).convert("RGBA").resize((int(size * S), int(size * S)), Image.LANCZOS)
    # subtle colored rim light copy behind for pop
    canvas.alpha_composite(frame, (int(cx * S - size * S / 2), int(cy * S - size * S / 2)))
    if avatar_text:
        tg = text_grad or [(0, (255, 252, 240)), (0.5, (255, 226, 170)), (1, (216, 158, 84))]
        # dark soft backing so BY reads on any disc
        draw_text(canvas, (cx, cy + 1), avatar_text, disc_r * 0.74, None, anchor="mm", grad=tg,
                  shadow=((0, 2), (0, 0, 0, 190)))

def light_ring_badge(canvas, cx, cy, size, key, glow_col, glow_alpha=70, disc_inner=(84, 30, 36, 255),
                      disc_outer=(10, 7, 11, 255), text_grad=None, avatar_text="BY", text_ratio=0.62):
    """slim elegant generated ring + glass disc; lighter than halo_badge."""
    hole_r = LRING_HOLE[key] * size
    disc_r = hole_r + 0.8
    # soft layered glow (kept restrained so ring stays light)
    glow_layer(canvas, cx, cy, size * 0.80, glow_col, glow_alpha)
    glow_layer(canvas, cx, cy, size * 0.56, (255, 248, 244), int(glow_alpha * 0.16))
    # glass disc
    dsz = int(disc_r * 2 * S) + 6
    disc = rgrad((dsz, dsz), disc_inner, disc_outer, cx=0.40, cy=0.26, radius=0.88)
    dm = Image.new("L", (dsz, dsz), 0)
    ImageDraw.Draw(dm).ellipse((0, 0, dsz - 1, dsz - 1), fill=255)
    dl = Image.new("RGBA", (dsz, dsz), (0, 0, 0, 0))
    dl.paste(disc, (0, 0), dm)
    ImageDraw.Draw(dl).ellipse((1, 1, dsz - 2, dsz - 2), outline=(0, 0, 0, 110), width=max(1, int(1.2 * S)))
    canvas.alpha_composite(dl, (int(cx * S - dsz / 2), int(cy * S - dsz / 2)))
    # slim generated ring (image centre aligned to badge centre)
    frame = Image.open(os.path.join(ART, LRING[key])).convert("RGBA").resize((int(size * S), int(size * S)), Image.LANCZOS)
    canvas.alpha_composite(frame, (int(cx * S - size * S / 2), int(cy * S - size * S / 2)))
    if avatar_text:
        tg = text_grad or [(0, (255, 252, 240)), (0.5, (255, 226, 170)), (1, (216, 158, 84))]
        draw_text(canvas, (cx, cy + 1), avatar_text, disc_r * text_ratio, None, anchor="mm", grad=tg,
                  shadow=((0, 2), (0, 0, 0, 170)))

def rgb_overlay(size, fn):
    """build RGBA np overlay via fn(xx_frac, yy_frac) -> (r,g,b,a) arrays"""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    xf = xx / max(1, w - 1); yf = yy / max(1, h - 1)
    return fn(xf, yf)

def rich_row(canvas, box, radius, base_stops, border_stops, left_glow, right_glow, bw=2.2,
             sheen_alpha=30, sparks=None, outer_glow=((255, 60, 70), 100, 6)):
    """premium card with dual colored glow, diagonal glossy sheen, sparkles & gradient border."""
    x0, y0, x1, y1 = [int(v * S) for v in box]
    w, h = x1 - x0, y1 - y0
    if outer_glow:
        col, al, blur = outer_glow
        gp = int(blur * 2 * S)
        gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), int(radius * S),
                                             outline=(col[0], col[1], col[2], al), width=int(bw * S))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        canvas.alpha_composite(gm, (x0 - gp, y0 - gp))
    m = rrect_mask((w, h), (0, 0, w - 1, h - 1), int(radius * S))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad((w, h), base_stops), (0, 0), m)
    trans = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def masked_add(overlay):
        layer.alpha_composite(Image.composite(overlay, trans, m))

    # left accent radial glow
    def mk_radial(color, alpha, cx_f, cy_f, rad_f):
        yy_, xx_ = np.mgrid[0:h, 0:w]
        xf = xx_ / max(1, w - 1); yf = yy_ / max(1, h - 1)
        d = np.sqrt(((xf - cx_f) * w) ** 2 + ((yf - cy_f) * h) ** 2) / (rad_f * w)
        a = (np.clip(1 - d, 0, 1) ** 2 * alpha).astype(np.uint8)
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
        return Image.fromarray(arr, "RGBA")
    if left_glow:
        masked_add(mk_radial(*left_glow))
    if right_glow:
        masked_add(mk_radial(*right_glow))
    # diagonal glossy sheen bands
    if sheen_alpha:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
        sd.polygon([(w * 0.10, 0), (w * 0.34, 0), (w * 0.20, h), (-w * 0.04, h)], fill=(255, 255, 255, sheen_alpha))
        sd.polygon([(w * 0.60, 0), (w * 0.68, 0), (w * 0.54, h), (w * 0.46, h)], fill=(255, 255, 255, int(sheen_alpha * 0.55)))
        sh = sh.filter(ImageFilter.GaussianBlur(3 * S))
        masked_add(sh)
    # inner top highlight line
    hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.5 * S), w - int(2 * S), h - int(2 * S)),
                                         int(radius * S), outline=(255, 235, 225, 62), width=max(1, int(1 * S)))
    masked_add(hi)
    # gradient border
    bm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=int(bw * S))
    bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd.paste(vgrad((w, h), border_stops), (0, 0), bm)
    layer.alpha_composite(bd)
    # soft inner glow along border
    ig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ig).rounded_rectangle((int(1.5 * S), int(1.5 * S), w - int(2.5 * S), h - int(2.5 * S)),
                                         int(radius * S), outline=(255, 220, 200, 120), width=int(1.5 * S))
    ig = ig.filter(ImageFilter.GaussianBlur(2.2 * S))
    layer.alpha_composite(Image.composite(ig, trans, m))
    canvas.alpha_composite(layer, (x0, y0))
    if sparks:
        for sx, sy, sr, scol, score in sparks:
            star4(canvas, x0 / S + sx, y0 / S + sy, sr, scol, core=score)

def simple_ring_badge(canvas, cx, cy, R, ring, text_grad, avatar_text="BY"):
    # layered glow: red bloom + warm inner rim + sparkle ring
    glow_layer(canvas, cx, cy, R * 2.15, (255, 50, 64), 70)
    glow_layer(canvas, cx, cy, R * 1.4, (255, 176, 120), 42)
    size = int(R * 2 * S) + 8
    # outer thin neon halo ring
    halo = Image.new("RGBA", (size + int(8 * S), size + int(8 * S)), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    off = int(4 * S)
    hd.ellipse((off, off, size + off, size + off), outline=(255, 150, 120, 120), width=max(1, int(1.2 * S)))
    halo = halo.filter(ImageFilter.GaussianBlur(1.6 * S))
    canvas.alpha_composite(halo, (int(cx * S - size / 2 - off), int(cy * S - size / 2 - off)))
    ring_img = rgrad((size, size), ring[0], ring[1], cx=0.30, cy=0.22, radius=0.88)
    om = Image.new("L", (size, size), 0)
    ImageDraw.Draw(om).ellipse((2, 2, size - 3, size - 3), fill=255)
    inner = int((R - R * 0.21) * 2 * S)
    disc = rgrad((inner, inner), (80, 24, 30, 255), (10, 6, 10, 255), cx=0.5, cy=0.28, radius=0.85)
    hp = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(hp).arc((5, 5, size - 6, size - 6), 190, 328, fill=(255, 252, 246, 235), width=max(2, int(R * 0.06 * S)))
    hp = hp.filter(ImageFilter.GaussianBlur(1.0 * S))
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(ring_img, (0, 0), om); layer.alpha_composite(hp)
    ld = ImageDraw.Draw(layer)
    # double rim: bright inner gold line + outer rose neon line
    ld.ellipse((3, 3, size - 4, size - 4), outline=(255, 205, 170, 190), width=max(1, int(1.4 * S)))
    dm = Image.new("L", (inner, inner), 0)
    ImageDraw.Draw(dm).ellipse((0, 0, inner - 1, inner - 1), fill=255)
    dl = Image.new("RGBA", (inner, inner), (0, 0, 0, 0))
    dl.paste(disc, (0, 0), dm)
    ImageDraw.Draw(dl).ellipse((1, 1, inner - 2, inner - 2), outline=(255, 236, 200, 160), width=max(1, int(1.4 * S)))
    layer.alpha_composite(dl, ((size - inner) // 2, (size - inner) // 2))
    canvas.alpha_composite(layer, (int(cx * S - size // 2), int(cy * S - size // 2)))
    # 4 gem studs on the ring (rose-gold diamonds)
    for ang in (0, 90, 180, 270):
        aa = math.radians(ang)
        gx = cx + math.cos(aa) * (R - R * 0.10)
        gy = cy + math.sin(aa) * (R - R * 0.10)
        diamond(canvas, gx, gy, 4.2, (255, 214, 170, 255), outline=(255, 250, 236, 230))
    # top-left sparkle
    star4(canvas, cx - R * 0.52, cy - R * 0.68, 6.5, (255, 244, 214), core=(255, 255, 255))
    star4(canvas, cx + R * 0.66, cy + R * 0.32, 4.0, (255, 206, 170), core=(255, 255, 255))
    draw_text(canvas, (cx, cy + 1), avatar_text, R * 0.74, None, anchor="mm", grad=text_grad,
              shadow=((0, 2), (0, 0, 0, 180)))

def build():
    bg = Image.open(BG).convert("RGB").resize((CW, CH), Image.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(2.2 * S)).convert("RGBA")
    ov = np.zeros((CH, CW, 4), dtype=np.uint8)
    ov[..., 0:3] = [8, 5, 9]
    yy = np.linspace(0, 1, CH)
    alpha = 108 + 52 * np.clip((yy - 0.12) / 0.2, 0, 1) * np.clip((0.88 - yy) / 0.15, 0, 1)
    ov[..., 3] = alpha.astype(np.uint8)[:, None]
    canvas = bg
    canvas.alpha_composite(Image.fromarray(ov, "RGBA"), (0, 0))
    glow_layer(canvas, 375, 250, 360, (230, 30, 48), 95)
    glow_layer(canvas, 375, 1250, 320, (230, 30, 48), 70)

    # ---------- top bar ----------
    cx, cy, r = 64, 84, 38
    glow_layer(canvas, cx, cy, 62, (255, 60, 72), 55)
    panel(canvas, (cx - r, cy - r, cx + r, cy + r), r,
          [(0, (40, 16, 22, 240)), (1, (10, 7, 11, 240))],
          border_stops=[(0, (255, 170, 170)), (0.45, (232, 52, 64)), (1, (120, 14, 24))], bw=2.4,
          outer_glow=((255, 50, 62), 120, 4, 0))
    chl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); cd = ImageDraw.Draw(chl)
    cd.line([((cx + 6) * S, (cy - 12) * S), ((cx - 8) * S, cy * S), ((cx + 6) * S, (cy + 12) * S)],
            fill=(255, 250, 250, 255), width=int(4.2 * S), joint="curve")
    canvas.alpha_composite(chl)

    draw_text(canvas, (112, 80), "牌局结算", 48, None, anchor="lm",
              grad=[(0, (255, 255, 255)), (0.55, (255, 238, 238)), (1, (255, 186, 186))],
              shadow=((0, 3), (120, 8, 18, 210)))
    acc = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); ad = ImageDraw.Draw(acc)
    ad.rounded_rectangle((114 * S, 110 * S, 300 * S, 115 * S), int(2.5 * S), fill=(238, 38, 52, 255))
    acc2 = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); ad2 = ImageDraw.Draw(acc2)
    ad2.rounded_rectangle((114 * S, 110 * S, 214 * S, 115 * S), int(2.5 * S), fill=(255, 150, 150, 255))
    canvas.alpha_composite(acc); canvas.alpha_composite(acc2)

    px0, py0, px1, py1 = 514, 50, 718, 114
    panel(canvas, (px0, py0, px1, py1), 32,
          [(0, (38, 14, 20, 240)), (0.5, (22, 10, 15, 240)), (1, (10, 7, 11, 240))],
          border_stops=[(0, (255, 166, 166)), (0.5, (228, 48, 60)), (1, (128, 16, 26))], bw=2.2,
          outer_glow=((255, 50, 62), 100, 4, 0))
    tri = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); td = ImageDraw.Draw(tri)
    td.polygon([(544 * S, 72 * S), (544 * S, 94 * S), (562 * S, 83 * S)], fill=(255, 104, 112, 255))
    td.line([(544 * S, 72 * S), (544 * S, 94 * S), (562 * S, 83 * S), (544 * S, 72 * S)],
            fill=(255, 196, 196, 255), width=max(1, int(1 * S)), joint="curve")
    canvas.alpha_composite(tri)
    draw_text(canvas, (574, 82), "牌局回顾", 27, (255, 248, 248), anchor="lm",
              shadow=((0, 1.5), (0, 0, 0, 150)))

    # ---------- podium: generated ornate halos ----------
    light_ring_badge(canvas, 137, 282, 236, "gold", (255, 186, 92), 78,
                     text_grad=[(0, (255, 252, 236)), (0.5, (255, 226, 168)), (1, (214, 152, 72))],
                     disc_inner=(94, 50, 26, 255), text_ratio=0.64)
    light_ring_badge(canvas, 613, 282, 238, "cyan", (104, 214, 255), 85,
                     text_grad=[(0, (244, 254, 255)), (0.5, (168, 236, 255)), (1, (70, 168, 224))],
                     disc_inner=(24, 64, 92, 255), text_ratio=0.64)
    light_ring_badge(canvas, 375, 250, 306, "mvp", (255, 54, 70), 105,
                     text_grad=[(0, (255, 252, 240)), (0.48, (255, 222, 166)), (1, (216, 152, 70))],
                     disc_inner=(94, 24, 34, 255), text_ratio=0.64)

    # plates
    panel(canvas, (375 - 68, 341, 375 + 68, 389), 24,
          [(0, (255, 112, 112)), (0.45, (232, 42, 54)), (1, (150, 12, 24))],
          border_stops=[(0, (255, 205, 205)), (0.5, (255, 110, 110)), (1, (176, 24, 36))], bw=2.2,
          glow=((255, 180, 180), 90, 1.5), outer_glow=((255, 50, 62), 130, 5, 0))
    draw_text(canvas, (375, 364), "MVP", 29, (255, 255, 255), anchor="mm", shadow=((0, 2), (110, 6, 16, 210)))
    panel(canvas, (137 - 54, 333, 137 + 54, 371), 19, [(0, (42, 22, 20, 242)), (1, (14, 9, 12, 242))],
          border_stops=[(0, (255, 240, 204)), (0.5, (226, 176, 104)), (1, (140, 92, 44))], bw=2)
    draw_text(canvas, (137, 351), "土豪", 24, None, anchor="mm", grad=[(0, (255, 246, 214)), (1, (236, 188, 116))])
    panel(canvas, (613 - 54, 333, 613 + 54, 371), 19, [(0, (18, 32, 42, 242)), (1, (9, 12, 16, 242))],
          border_stops=[(0, (206, 246, 255)), (0.5, (126, 214, 248)), (1, (40, 116, 164))], bw=2)
    draw_text(canvas, (613, 351), "大鱼", 24, None, anchor="mm", grad=[(0, (240, 254, 255)), (1, (150, 226, 250))])

    # ---------- info bar ----------
    panel(canvas, (28, 404, 722, 468), 20,
          [(0, (34, 16, 22, 232)), (0.5, (20, 11, 16, 234)), (1, (10, 7, 11, 234))],
          border_stops=[(0, (255, 160, 160)), (0.5, (218, 46, 58)), (1, (108, 14, 24))], bw=2.2,
          outer_glow=((255, 48, 60), 90, 5, 0))
    sp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); sd = ImageDraw.Draw(sp)
    for x in (256, 498):
        sd.line([(x * S, 420 * S), (x * S, 452 * S)], fill=(255, 150, 156, 100), width=int(1.3 * S))
    canvas.alpha_composite(sp)
    segs = [(148, (240, 204, 154), "房间号:—"), (380, (255, 118, 124), "底皮:—"), (614, (144, 226, 250), "总奖池:—")]
    for scx, dot, txt in segs:
        font = f(25); tw = font.getlength(txt) / S
        total = 14 + 8 + tw
        start = scx - total / 2
        diamond(canvas, start + 6, 436, 6.5, dot + (255,), outline=(255, 255, 255, 150))
        draw_text(canvas, (start + 14 + 8, 436), txt, 25, (250, 242, 242), anchor="lm")

    # ---------- table header ----------
    panel(canvas, (28, 488, 722, 552), 18,
          [(0, (186, 26, 40)), (0.42, (130, 14, 26)), (1, (76, 8, 16))],
          border_stops=[(0, (255, 188, 188)), (0.5, (255, 96, 104)), (1, (132, 18, 30))], bw=2.4,
          glow=((255, 170, 170), 70, 1.5), outer_glow=((255, 50, 62), 90, 5, 0))
    for txt, cx_ in [("玩家信息", 146), ("带入", 385), ("手数", 528), ("输赢", 638)]:
        draw_text(canvas, (cx_, 520), txt, 29, (255, 252, 252), anchor="mm",
                  shadow=((0, 2), (90, 4, 12, 200)))
    sp = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); sd = ImageDraw.Draw(sp)
    for x in (268, 466, 590):
        sd.line([(x * S, 504 * S), (x * S, 536 * S)], fill=(255, 205, 205, 90), width=int(1.1 * S))
    canvas.alpha_composite(sp)

    # ---------- rows ----------
    rows = [
        ("666111", "ID:302652", "500", "5", "+774", "逃跑被惩罚 -387"),
        ("777111", "ID:295622", "500", "4", "-190", None),
        ("测试1号选手", "ID:975597", "500", "7", "-240", None),
        ("测试2号选手", "ID:981149", "500", "8", "-500", None),
        ("测试3号选手", "ID:735443", "1000", "6", "-700", None),
    ]
    y = 570; rh, gap = 94, 12

    # --- Row 1: gold-red champion card ---
    rich_row(canvas, (28, y, 722, y + rh), 20,
             [(0, (156, 26, 28, 248)), (0.32, (108, 18, 24, 247)), (0.68, (62, 12, 18, 246)), (1, (28, 8, 13, 248))],
             [(0, (255, 244, 210)), (0.28, (255, 204, 124)), (0.58, (255, 120, 108)), (0.82, (232, 60, 70)), (1, (146, 20, 30))],
             left_glow=((255, 196, 96), 105, 0.20, 0.5, 0.42),
             right_glow=((255, 70, 76), 80, 0.88, 0.5, 0.36),
             bw=2.6, sheen_alpha=34,
             sparks=[(0.20, 0.16, 7.0, (255, 242, 200), (255, 255, 255)),
                     (0.50, 0.12, 5.0, (255, 224, 160), (255, 255, 255)),
                     (0.93, 0.30, 6.0, (255, 206, 146), (255, 255, 255))],
             outer_glow=((255, 70, 80), 150, 8))
    light_ring_badge(canvas, 64, y + rh / 2, 94, "mvp", (255, 180, 90), 62,
                     text_grad=[(0, (255, 252, 236)), (0.5, (255, 226, 168)), (1, (214, 152, 72))],
                     disc_inner=(92, 42, 24, 255), text_ratio=0.64)
    y += rh + gap

    # --- Row 2: silver-cyan card ---
    rich_row(canvas, (28, y, 722, y + rh), 20,
             [(0, (42, 64, 96, 246)), (0.34, (26, 42, 68, 247)), (0.68, (16, 25, 42, 247)), (1, (8, 11, 18, 248))],
             [(0, (245, 252, 255)), (0.3, (200, 234, 255)), (0.62, (120, 206, 250)), (0.86, (64, 146, 206)), (1, (28, 70, 110))],
             left_glow=((168, 236, 255), 85, 0.20, 0.5, 0.38),
             right_glow=((120, 190, 255), 55, 0.88, 0.5, 0.32),
             bw=2.3, sheen_alpha=28,
             sparks=[(0.22, 0.18, 5.5, (228, 248, 255), (255, 255, 255)),
                     (0.76, 0.80, 4.5, (176, 226, 255), (255, 255, 255))],
             outer_glow=((96, 176, 255), 110, 7))
    light_ring_badge(canvas, 64, y + rh / 2, 94, "cyan", (130, 200, 255), 60,
                     text_grad=[(0, (255, 255, 255)), (0.5, (226, 244, 255)), (1, (150, 196, 230))],
                     disc_inner=(26, 42, 64, 255), text_ratio=0.64)
    y += rh + gap

    # --- Row 3: copper-amber card ---
    rich_row(canvas, (28, y, 722, y + rh), 20,
             [(0, (108, 52, 26, 246)), (0.34, (72, 34, 18, 246)), (0.68, (44, 20, 13, 247)), (1, (22, 10, 8, 248))],
             [(0, (255, 236, 206)), (0.3, (255, 190, 134)), (0.62, (236, 132, 78)), (0.86, (170, 82, 40)), (1, (96, 44, 22))],
             left_glow=((255, 182, 110), 95, 0.20, 0.5, 0.40),
             right_glow=((255, 130, 70), 60, 0.88, 0.5, 0.34),
             bw=2.3, sheen_alpha=26,
             sparks=[(0.24, 0.20, 5.0, (255, 226, 190), (255, 255, 255)),
                     (0.68, 0.82, 4.2, (255, 190, 130), (255, 255, 255))],
             outer_glow=((240, 130, 70), 105, 7))
    light_ring_badge(canvas, 64, y + rh / 2, 80, "bronze", (255, 150, 80), 60,
                     text_grad=[(0, (255, 250, 236)), (0.5, (250, 206, 164)), (1, (190, 122, 72))],
                     disc_inner=(66, 32, 18, 255), text_ratio=0.64)
    y += rh + gap

    # --- Rows 4-5: black glass with glowing rings ---
    for idx in (3, 4):
        name, uid, bring, hands, score, note = rows[idx]
        panel(canvas, (28, y, 722, y + rh), 20,
              [(0, (32, 15, 21, 236)), (0.5, (21, 11, 16, 238)), (1, (10, 7, 11, 240))],
              border_stops=[(0, (255, 140, 144)), (0.35, (212, 42, 56)), (1, (92, 12, 22))], bw=1.9,
              outer_glow=((220, 32, 48), 55, 4, 0))
        light_ring_badge(canvas, 64, y + rh / 2, 94, "gold", (255, 130, 110), 46,
                         text_grad=[(0, (255, 250, 230)), (0.5, (244, 212, 156)), (1, (198, 146, 80))],
                         disc_inner=(72, 28, 24, 255), text_ratio=0.64)
        draw_text(canvas, (110, y + 31), name, 30, (255, 253, 253), anchor="lm",
                  shadow=((0, 1.5), (0, 0, 0, 170)))
        draw_text(canvas, (110, y + 64), uid, 19, (166, 140, 152), anchor="lm")
        draw_text(canvas, (385, y + rh / 2), bring, 29, (250, 244, 245), anchor="mm")
        draw_text(canvas, (528, y + rh / 2), hands, 29, (250, 244, 245), anchor="mm")
        draw_text(canvas, (638, y + rh / 2 - 1), score, 35, (255, 128, 124), anchor="mm",
                  stroke=0.8, stroke_fill=(0, 0, 0, 110), shadow=((0, 1.5), (0, 0, 0, 170)))
        y += rh + gap

    # --- top3 text overlay (drawn after frames/cards) ---
    y = 570
    for idx in range(3):
        name, uid, bring, hands, score, note = rows[idx]
        if idx == 0:
            score_col = (255, 226, 140)
            note_col = (150, 238, 255)
        elif idx == 1:
            score_col = (216, 238, 255)
            note_col = (150, 238, 255)
        else:
            score_col = (255, 206, 164)
            note_col = (150, 238, 255)
        draw_text(canvas, (110, y + 31), name, 30, (255, 254, 254), anchor="lm",
                  shadow=((0, 2), (0, 0, 0, 190)))
        draw_text(canvas, (110, y + 64), uid, 19, (196, 178, 188) if idx else (214, 190, 170), anchor="lm",
                  shadow=((0, 1), (0, 0, 0, 150)))
        draw_text(canvas, (385, y + (30 if note else rh / 2)), bring, 29, (255, 252, 252), anchor="mm",
                  shadow=((0, 1.5), (0, 0, 0, 150)))
        if note:
            draw_text(canvas, (385, y + 70), note, 16.5, note_col, anchor="mm",
                      shadow=((0, 1), (0, 0, 0, 150)))
        draw_text(canvas, (528, y + rh / 2), hands, 29, (255, 252, 252), anchor="mm",
                  shadow=((0, 1.5), (0, 0, 0, 150)))
        minus = score.startswith("-")
        col = (255, 128, 124) if minus else score_col
        if idx == 0 and not minus:
            col = (255, 222, 128)
        elif idx == 1 and not minus:
            col = (210, 238, 255)
        elif idx == 2 and not minus:
            col = (255, 200, 154)
        draw_text(canvas, (638, y + rh / 2 - 1), score, 35, col, anchor="mm",
                  stroke=0.8, stroke_fill=(0, 0, 0, 120), shadow=((0, 2), (0, 0, 0, 190)))
        y += rh + gap

    # ---------- return button ----------
    bx, by, bw_, bh = 375, 1250, 430, 108
    glow_layer(canvas, bx, by, 310, (255, 40, 56), 130)
    panel(canvas, (bx - bw_ / 2, by - bh / 2, bx + bw_ / 2, by + bh / 2), bh / 2,
          [(0, (255, 128, 128)), (0.24, (255, 78, 86)), (0.55, (232, 34, 48)), (0.84, (178, 14, 28)), (1, (122, 8, 18))],
          border_stops=[(0, (255, 228, 228)), (0.4, (255, 150, 154)), (1, (255, 96, 104))], bw=3.0,
          top_hi=False, glow=((255, 220, 220), 90, 2),
          outer_glow=((255, 40, 56), 170, 8, 0))
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(((bx - bw_ / 2 + 10) * S, (by - bh / 2 + 7) * S, (bx + bw_ / 2 - 10) * S, (by - 4) * S),
                         int((bh / 2 - 8) * S), fill=(255, 255, 255, 46))
    gl = gl.filter(ImageFilter.GaussianBlur(2.2 * S))
    mask_full = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(mask_full).rounded_rectangle(((bx - bw_ / 2) * S, (by - bh / 2) * S, (bx + bw_ / 2) * S, (by + bh / 2) * S),
                                                int(bh / 2 * S), fill=255)
    canvas.alpha_composite(Image.composite(gl, Image.new("RGBA", (CW, CH), (0, 0, 0, 0)), mask_full))
    draw_text(canvas, (bx, by - 2), "返回大厅", 48, (255, 255, 255), anchor="mm",
              stroke=0.6, stroke_fill=(255, 238, 238, 150), shadow=((0, 2.5), (110, 6, 16, 220)))

    deco = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); dd = ImageDraw.Draw(deco)
    for x0, x1 in [(196, 346), (404, 554)]:
        dd.line([(x0 * S, 1372 * S), (x1 * S, 1372 * S)], fill=(255, 150, 154, 110), width=int(1.2 * S))
    canvas.alpha_composite(deco)
    diamond(canvas, 365, 1372, 5.5, (246, 204, 128, 255))
    diamond(canvas, 375, 1372, 5.5, (255, 98, 106, 255))
    diamond(canvas, 385, 1372, 5.5, (140, 226, 250, 255))

    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    out.save(OUT)
    print("saved", OUT, out.size)

if __name__ == "__main__":
    build()
