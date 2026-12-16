# -*- coding: utf-8 -*-
"""生成「牌局结算」V10 正式切图到 assets/V10/10-牌局结算/settle/，并写 meta 与 settle_ids.json。"""
import os, math, json, uuid
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
ART = os.path.join(SRC, "art")
OUTDIR = os.path.join(ROOT, "assets/V10/10-牌局结算/settle")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
S = 2
os.makedirs(OUTDIR, exist_ok=True)

LRING = {"mvp": "ring_mvp.png", "gold": "ring_gold.png", "cyan": "ring_cyan.png", "bronze": "ring_bronze.png"}
LRING_HOLE = {"mvp": 487.0 / 1536, "gold": 475.0 / 1536, "cyan": 479.5 / 1536, "bronze": 597.5 / 1536}

IDS = {}


def font(size):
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


def rrect_mask(size, box, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255)
    return m


def new_canvas(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))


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
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer); fnt = font(size)
    if grad is None:
        if shadow:
            off, scol = shadow
            d.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=fnt, fill=scol, anchor=anchor,
                   stroke_width=stroke, stroke_fill=scol)
        d.text((xy[0] * S, xy[1] * S), txt, font=fnt, fill=fill, anchor=anchor,
               stroke_width=stroke, stroke_fill=stroke_fill)
    else:
        mask = Image.new("L", (w, h), 0); md = ImageDraw.Draw(mask)
        md.text((xy[0] * S, xy[1] * S), txt, font=fnt, fill=255, anchor=anchor)
        bbox = mask.getbbox()
        if bbox:
            x0, y0, x1, y1 = bbox
            g = vgrad((x1 - x0, y1 - y0), grad)
            sub = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
            sub.paste(g, (0, 0), mask.crop(bbox))
            if shadow:
                off, scol = shadow
                sl = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sl)
                sd.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=fnt, fill=scol, anchor=anchor,
                        stroke_width=stroke, stroke_fill=scol)
                layer.alpha_composite(sl)
            layer.alpha_composite(sub, (x0, y0))
    canvas.alpha_composite(layer)


def panel(canvas, box, radius, stops, border_stops=None, border=(225, 42, 54), bw=2, top_hi=True,
          glow=None, outer_glow=None):
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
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
    d = ImageDraw.Draw(canvas)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(1.2 * S)))


def star4(canvas, cx, cy, r, color, core=None, alpha=235):
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    r2 = max(1.0, r * 0.22); pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else r2
        pts.append(((cx + math.cos(ang) * rr) * S, (cy + math.sin(ang) * rr) * S))
    d.polygon(pts, fill=color + (alpha,))
    if core:
        cr = max(0.8, r * 0.16)
        d.ellipse(((cx - cr) * S, (cy - cr) * S, (cx + cr) * S, (cy + cr) * S), fill=core + (255,))
    canvas.alpha_composite(lay)


def save_png(name, im):
    out = im.convert("RGBA") if im.mode != "RGBA" else im
    out.save(os.path.join(OUTDIR, name + ".png"))
    w, h = out.size
    IDS[name] = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4()), "w": w, "h": h}
    print("saved", name, out.size)


def finish(name, canvas, w, h):
    save_png(name, canvas.resize((int(w), int(h)), Image.LANCZOS))


def ring_asset(name, size, key, glow_col, glow_alpha, white_alpha=None):
    side = int(round(size * 1.62))
    if side % 2: side += 1
    cv = new_canvas(side, side); c = side / 2
    glow_layer(cv, c, c, size * 0.80, glow_col, glow_alpha)
    glow_layer(cv, c, c, size * 0.56, (255, 248, 244), white_alpha if white_alpha is not None else int(glow_alpha * 0.16))
    frame = Image.open(os.path.join(ART, LRING[key])).convert("RGBA").resize((int(round(size * S)), int(round(size * S))), Image.LANCZOS)
    cv.alpha_composite(frame, (int(round(c * S - size * S / 2)), int(round(c * S - size * S / 2))))
    finish(name, cv, side, side)


def rich_row(name, base_stops, border_stops, left_glow, right_glow, bw, sheen_alpha, sparks, outer_glow, radius=20, pad=20, rh=94, rw=694):
    cv = new_canvas(rw + pad * 2, rh + pad * 2)
    box = (pad, pad, pad + rw, pad + rh)
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
    w, h = x1 - x0, y1 - y0
    col, al, blur = outer_glow[:3]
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

    def mk_radial(color, alpha, cx_f, cy_f, rad_f):
        yy_, xx_ = np.mgrid[0:h, 0:w]
        xf = xx_ / max(1, w - 1); yf = yy_ / max(1, h - 1)
        d = np.sqrt(((xf - cx_f) * w) ** 2 + ((yf - cy_f) * h) ** 2) / (rad_f * w)
        a = (np.clip(1 - d, 0, 1) ** 2 * alpha).astype(np.uint8)
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
        return Image.fromarray(arr, "RGBA")
    if left_glow: masked_add(mk_radial(*left_glow))
    if right_glow: masked_add(mk_radial(*right_glow))
    if sheen_alpha:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
        sd.polygon([(w * 0.10, 0), (w * 0.34, 0), (w * 0.20, h), (-w * 0.04, h)], fill=(255, 255, 255, sheen_alpha))
        sd.polygon([(w * 0.60, 0), (w * 0.68, 0), (w * 0.54, h), (w * 0.46, h)], fill=(255, 255, 255, int(sheen_alpha * 0.55)))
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
    # sparks
    for sx, sy, sr, scol, score in sparks:
        star4(cv, box[0] + sx, box[1] + sy, sr, scol, core=score)
    finish(name, cv, rw + pad * 2, rh + pad * 2)


# ============ 1. bg ============
bg = Image.open(os.path.join(ART, "bg_raw2.png")).convert("RGB").resize((750 * S, 1624 * S), Image.LANCZOS)
bg = bg.filter(ImageFilter.GaussianBlur(2.2 * S)).convert("RGBA")
ov = np.zeros((1624 * S, 750 * S, 4), dtype=np.uint8)
ov[..., 0:3] = [8, 5, 9]
yy = np.linspace(0, 1, 1624 * S)
alpha = 108 + 52 * np.clip((yy - 0.12) / 0.2, 0, 1) * np.clip((0.88 - yy) / 0.15, 0, 1)
ov[..., 3] = alpha.astype(np.uint8)[:, None]
bg.alpha_composite(Image.fromarray(ov, "RGBA"), (0, 0))
glow_layer(bg, 375, 250, 360, (230, 30, 48), 95)
glow_layer(bg, 375, 1250, 320, (230, 30, 48), 70)
finish("settle_bg", bg, 750, 1624)

# ============ 2. title 750x130 ============
cv = new_canvas(750, 130)
cx, cy, r = 64, 84, 38
glow_layer(cv, cx, cy, 62, (255, 60, 72), 55)
panel(cv, (cx - r, cy - r, cx + r, cy + r), r,
      [(0, (40, 16, 22, 240)), (1, (10, 7, 11, 240))],
      border_stops=[(0, (255, 170, 170)), (0.45, (232, 52, 64)), (1, (120, 14, 24))], bw=2.4,
      outer_glow=((255, 50, 62), 120, 4, 0))
d = ImageDraw.Draw(cv)
d.line([((cx + 6) * S, (cy - 12) * S), ((cx - 8) * S, cy * S), ((cx + 6) * S, (cy + 12) * S)],
       fill=(255, 250, 250, 255), width=int(4.2 * S), joint="curve")
draw_text(cv, (112, 80), "牌局结算", 48, None, anchor="lm",
          grad=[(0, (255, 255, 255)), (0.55, (255, 238, 238)), (1, (255, 186, 186))],
          shadow=((0, 3), (120, 8, 18, 210)))
ad = ImageDraw.Draw(cv)
ad.rounded_rectangle((114 * S, 110 * S, 300 * S, 115 * S), int(2.5 * S), fill=(238, 38, 52, 255))
ad.rounded_rectangle((114 * S, 110 * S, 214 * S, 115 * S), int(2.5 * S), fill=(255, 150, 150, 255))
px0, py0, px1, py1 = 514, 50, 718, 114
panel(cv, (px0, py0, px1, py1), 32,
      [(0, (38, 14, 20, 240)), (0.5, (22, 10, 15, 240)), (1, (10, 7, 11, 240))],
      border_stops=[(0, (255, 166, 166)), (0.5, (228, 48, 60)), (1, (128, 16, 26))], bw=2.2,
      outer_glow=((255, 50, 62), 100, 4, 0))
d = ImageDraw.Draw(cv)
d.polygon([(544 * S, 72 * S), (544 * S, 94 * S), (562 * S, 83 * S)], fill=(255, 104, 112, 255))
d.line([(544 * S, 72 * S), (544 * S, 94 * S), (562 * S, 83 * S), (544 * S, 72 * S)],
       fill=(255, 196, 196, 255), width=max(1, int(1 * S)), joint="curve")
draw_text(cv, (574, 82), "牌局回顾", 27, (255, 248, 248), anchor="lm", shadow=((0, 1.5), (0, 0, 0, 150)))
finish("settle_title", cv, 754, 130)  # right glow clipped? keep 750

# fix title asset width to 750
finish("settle_title", cv, 750, 130)

# ============ 3. plates ============
PAD = 14
cv = new_canvas(136 + PAD * 2, 48 + PAD * 2)
panel(cv, (PAD, PAD, PAD + 136, PAD + 48), 24,
      [(0, (255, 112, 112)), (0.45, (232, 42, 54)), (1, (150, 12, 24))],
      border_stops=[(0, (255, 205, 205)), (0.5, (255, 110, 110)), (1, (176, 24, 36))], bw=2.2,
      glow=((255, 180, 180), 90, 1.5), outer_glow=((255, 50, 62), 130, 5, 0))
draw_text(cv, (PAD + 68, PAD + 23), "MVP", 29, (255, 255, 255), anchor="mm", shadow=((0, 2), (110, 6, 16, 210)))
finish("settle_plate_mvp", cv, 136 + PAD * 2, 48 + PAD * 2)

PAD = 8
cv = new_canvas(108 + PAD * 2, 38 + PAD * 2)
panel(cv, (PAD, PAD, PAD + 108, PAD + 38), 19, [(0, (42, 22, 20, 242)), (1, (14, 9, 12, 242))],
      border_stops=[(0, (255, 240, 204)), (0.5, (226, 176, 104)), (1, (140, 92, 44))], bw=2)
draw_text(cv, (PAD + 54, PAD + 18), "土豪", 24, None, anchor="mm", grad=[(0, (255, 246, 214)), (1, (236, 188, 116))])
finish("settle_plate_th", cv, 108 + PAD * 2, 38 + PAD * 2)

cv = new_canvas(108 + PAD * 2, 38 + PAD * 2)
panel(cv, (PAD, PAD, PAD + 108, PAD + 38), 19, [(0, (18, 32, 42, 242)), (1, (9, 12, 16, 242))],
      border_stops=[(0, (206, 246, 255)), (0.5, (126, 214, 248)), (1, (40, 116, 164))], bw=2)
draw_text(cv, (PAD + 54, PAD + 18), "大鱼", 24, None, anchor="mm", grad=[(0, (240, 254, 255)), (1, (150, 226, 250))])
finish("settle_plate_dy", cv, 108 + PAD * 2, 38 + PAD * 2)

# ============ 4. infobar 694x64 with pad 12 ============
PAD = 12
cv = new_canvas(694 + PAD * 2, 64 + PAD * 2)
ox, oy = PAD, PAD
panel(cv, (ox, oy, ox + 694, oy + 64), 20,
      [(0, (34, 16, 22, 232)), (0.5, (20, 11, 16, 234)), (1, (10, 7, 11, 234))],
      border_stops=[(0, (255, 160, 160)), (0.5, (218, 46, 58)), (1, (108, 14, 24))], bw=2.2,
      outer_glow=((255, 48, 60), 90, 5, 0))
d = ImageDraw.Draw(cv)
for x in (256, 498):
    d.line([((ox + x - 28) * S, (oy + 420 - 404) * S), ((ox + x - 28) * S, (oy + 452 - 404) * S)],
           fill=(255, 150, 156, 100), width=int(1.3 * S))
segs = [(148, (240, 204, 154), "房间号:—"), (380, (255, 118, 124), "底皮:—"), (614, (144, 226, 250), "总奖池:—")]
infobar_labels = {}
for scx, dot, txt in segs:
    tw = font(25).getlength(txt) / S
    total = 14 + 8 + tw
    start = scx - total / 2
    diamond(cv, ox + (start + 6 - 28), oy + (436 - 404), 6.5, dot + (255,), outline=(255, 255, 255, 150))
    infobar_labels[txt] = round(start + 22 - 28, 2)  # local x relative to card left (design 28)
finish("settle_infobar", cv, 694 + PAD * 2, 64 + PAD * 2)

# ============ 5. table header 694x64 with pad 12 ============
cv = new_canvas(694 + PAD * 2, 64 + PAD * 2)
ox, oy = PAD, PAD
panel(cv, (ox, oy, ox + 694, oy + 64), 18,
      [(0, (186, 26, 40)), (0.42, (130, 14, 26)), (1, (76, 8, 16))],
      border_stops=[(0, (255, 188, 188)), (0.5, (255, 96, 104)), (1, (132, 18, 30))], bw=2.4,
      glow=((255, 170, 170), 70, 1.5), outer_glow=((255, 50, 62), 90, 5, 0))
d = ImageDraw.Draw(cv)
for x in (268, 466, 590):
    d.line([((ox + x - 28) * S, (oy + 504 - 488) * S), ((ox + x - 28) * S, (oy + 536 - 488) * S)],
           fill=(255, 205, 205, 90), width=int(1.1 * S))
finish("settle_table_header", cv, 694 + PAD * 2, 64 + PAD * 2)

# ============ 6. rows (694x94 with pad 20) ============
# row1 gold-red champion
rich_row("settle_row_1",
         [(0, (156, 26, 28, 248)), (0.32, (108, 18, 24, 247)), (0.68, (62, 12, 18, 246)), (1, (28, 8, 13, 248))],
         [(0, (255, 244, 210)), (0.28, (255, 204, 124)), (0.58, (255, 120, 108)), (0.82, (232, 60, 70)), (1, (146, 20, 30))],
         left_glow=((255, 196, 96), 105, 0.20, 0.5, 0.42), right_glow=((255, 70, 76), 80, 0.88, 0.5, 0.36),
         bw=2.6, sheen_alpha=34,
         sparks=[(0.20, 0.16, 7.0, (255, 242, 200), (255, 255, 255)),
                 (0.50, 0.12, 5.0, (255, 224, 160), (255, 255, 255)),
                 (0.93, 0.30, 6.0, (255, 206, 146), (255, 255, 255))],
         outer_glow=((255, 70, 80), 150, 8))
# row2 silver-cyan
rich_row("settle_row_2",
         [(0, (42, 64, 96, 246)), (0.34, (26, 42, 68, 247)), (0.68, (16, 25, 42, 247)), (1, (8, 11, 18, 248))],
         [(0, (245, 252, 255)), (0.3, (200, 234, 255)), (0.62, (120, 206, 250)), (0.86, (64, 146, 206)), (1, (28, 70, 110))],
         left_glow=((168, 236, 255), 85, 0.20, 0.5, 0.38), right_glow=((120, 190, 255), 55, 0.88, 0.5, 0.32),
         bw=2.3, sheen_alpha=28,
         sparks=[(0.22, 0.18, 5.5, (228, 248, 255), (255, 255, 255)),
                 (0.76, 0.80, 4.5, (176, 226, 255), (255, 255, 255))],
         outer_glow=((96, 176, 255), 110, 7))
# row3 copper-amber
rich_row("settle_row_3",
         [(0, (108, 52, 26, 246)), (0.34, (72, 34, 18, 246)), (0.68, (44, 20, 13, 247)), (1, (22, 10, 8, 248))],
         [(0, (255, 236, 206)), (0.3, (255, 190, 134)), (0.62, (236, 132, 78)), (0.86, (170, 82, 40)), (1, (96, 44, 22))],
         left_glow=((255, 182, 110), 95, 0.20, 0.5, 0.40), right_glow=((255, 130, 70), 60, 0.88, 0.5, 0.34),
         bw=2.3, sheen_alpha=26,
         sparks=[(0.24, 0.20, 5.0, (255, 226, 190), (255, 255, 255)),
                 (0.68, 0.82, 4.2, (255, 190, 130), (255, 255, 255))],
         outer_glow=((240, 130, 70), 105, 7))
# rows 4+: black glass red border
PAD = 20
cv = new_canvas(694 + PAD * 2, 94 + PAD * 2)
ox, oy = PAD, PAD
panel(cv, (ox, oy, ox + 694, oy + 94), 20,
      [(0, (32, 15, 21, 236)), (0.5, (21, 11, 16, 238)), (1, (10, 7, 11, 240))],
      border_stops=[(0, (255, 140, 144)), (0.35, (212, 42, 56)), (1, (92, 12, 22))], bw=1.9,
      outer_glow=((220, 32, 48), 55, 4, 0))
finish("settle_row_n", cv, 694 + PAD * 2, 94 + PAD * 2)

# ============ 7. return button 430x108 pad 20 ============
PAD = 20
bw_, bh = 430, 108
cv = new_canvas(bw_ + PAD * 2, bh + PAD * 2)
ox, oy = PAD, PAD
bx, by = ox + bw_ / 2, oy + bh / 2
glow_layer(cv, bx, by, 310, (255, 40, 56), 130)
panel(cv, (ox, oy, ox + bw_, oy + bh), bh / 2,
      [(0, (255, 128, 128)), (0.24, (255, 78, 86)), (0.55, (232, 34, 48)), (0.84, (178, 14, 28)), (1, (122, 8, 18))],
      border_stops=[(0, (255, 228, 228)), (0.4, (255, 150, 154)), (1, (255, 96, 104))], bw=3.0,
      top_hi=False, glow=((255, 220, 220), 90, 2),
      outer_glow=((255, 40, 56), 170, 8, 0))
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle(((ox + 10) * S, (oy + 7) * S, (ox + bw_ - 10) * S, (oy + bh - 4) * S),
                     int((bh / 2 - 8) * S), fill=(255, 255, 255, 46))
gl = gl.filter(ImageFilter.GaussianBlur(2.2 * S))
mask_full = Image.new("L", cv.size, 0)
ImageDraw.Draw(mask_full).rounded_rectangle((ox * S, oy * S, (ox + bw_) * S, (oy + bh) * S), int(bh / 2 * S), fill=255)
cv.alpha_composite(Image.composite(gl, Image.new("RGBA", cv.size, (0, 0, 0, 0)), mask_full))
draw_text(cv, (bx, by - 2), "返回大厅", 48, (255, 255, 255), anchor="mm",
          stroke=0.6, stroke_fill=(255, 238, 238, 150), shadow=((0, 2.5), (110, 6, 16, 220)))
finish("settle_btn_return", cv, bw_ + PAD * 2, bh + PAD * 2)

# ============ 8. bottom deco 750x20 (y 1362..1382, line at 1372) ============
cv = new_canvas(750, 20)
d = ImageDraw.Draw(cv)
for x0, x1 in [(196, 346), (404, 554)]:
    d.line([(x0 * S, 10 * S), (x1 * S, 10 * S)], fill=(255, 150, 154, 110), width=int(1.2 * S))
diamond(cv, 365, 10, 5.5, (246, 204, 128, 255))
diamond(cv, 375, 10, 5.5, (255, 98, 106, 255))
diamond(cv, 385, 10, 5.5, (140, 226, 250, 255))
finish("settle_deco", cv, 750, 20)

# ============ 9. rings ============
ring_asset("settle_ring_top_mvp", 306, "mvp", (255, 54, 70), 105)
ring_asset("settle_ring_top_gold", 236, "gold", (255, 186, 92), 78)
ring_asset("settle_ring_top_cyan", 238, "cyan", (104, 214, 255), 85)
ring_asset("settle_ring_row_mvp", 94, "mvp", (255, 180, 90), 62)
ring_asset("settle_ring_row_cyan", 94, "cyan", (130, 200, 255), 60)
ring_asset("settle_ring_row_bronze", 80, "bronze", (255, 150, 80), 60)
ring_asset("settle_ring_row_gold", 94, "gold", (255, 130, 110), 46)

# ============ 10. meta ============
def write_meta(name, borders=None):
    info = IDS[name]; w, h = info["w"], info["h"]
    bt, bb, bl, br = borders if borders else (0, 0, 0, 0)
    meta = {
        "ver": "2.3.7", "uuid": info["uuid"], "importer": "texture", "type": "sprite",
        "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False,
        "genMipmaps": False, "packable": False, "width": w, "height": h, "platformSettings": {},
        "subMetas": {name: {
            "ver": "1.0.6", "uuid": info["sf"], "importer": "sprite-frame", "rawTextureUuid": info["uuid"],
            "trimType": "none", "trimThreshold": 1, "rotated": False, "offsetX": 0, "offsetY": 0,
            "trimX": 0, "trimY": 0, "width": w, "height": h, "rawWidth": w, "rawHeight": h,
            "borderTop": bt, "borderBottom": bb, "borderLeft": bl, "borderRight": br, "subMetas": {}}
        }
    }
    with open(os.path.join(OUTDIR, name + ".png.meta"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

for name in IDS:
    write_meta(name)

folder_meta = OUTDIR + ".meta"
if not os.path.exists(folder_meta):
    with open(folder_meta, "w", encoding="utf-8") as f:
        json.dump({"ver": "1.1.3", "uuid": str(uuid.uuid4()), "importer": "folder", "isBundle": False,
                   "bundleName": "", "priority": 1, "compressionType": {}, "optimizeHotUpdate": {},
                   "inlineSpriteFrames": {}, "isRemoteBundle": {}, "subMetas": {}}, f, ensure_ascii=False, indent=2)
parent_meta = os.path.join(ROOT, "assets/V10/10-牌局结算.meta")
if not os.path.exists(parent_meta):
    with open(parent_meta, "w", encoding="utf-8") as f:
        json.dump({"ver": "1.1.3", "uuid": str(uuid.uuid4()), "importer": "folder", "isBundle": False,
                   "bundleName": "", "priority": 1, "compressionType": {}, "optimizeHotUpdate": {},
                   "inlineSpriteFrames": {}, "isRemoteBundle": {}, "subMetas": {}}, f, ensure_ascii=False, indent=2)

with open(os.path.join(SRC, "settle_ids.json"), "w", encoding="utf-8") as f:
    json.dump({"ids": IDS, "infobar_labels": infobar_labels}, f, ensure_ascii=False, indent=2)
print("infobar_labels", infobar_labels)
print("ALL", len(IDS))
