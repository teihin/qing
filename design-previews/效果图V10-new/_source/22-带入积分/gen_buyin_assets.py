# -*- coding: utf-8 -*-
"""生成「带入积分」V10 正式切图到 assets/V10/22-带入积分/。可重复执行（固定 UUID）。"""
import os, json, math, uuid
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np

ROOT = "/Volumes/SSD/qing"
SRC22 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/22-带入积分")
OUT = os.path.join(ROOT, "assets/V10/22-带入积分")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
os.makedirs(OUT, exist_ok=True)
S = 2
IDS_PATH = os.path.join(SRC22, "buyin_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8"))["ids"] if os.path.exists(IDS_PATH) else {}

GOLD_GRAD = [(0, (255, 252, 232)), (0.45, (255, 222, 148)), (1, (234, 162, 84))]


def f(size):
    return ImageFont.truetype(FONT, int(round(size * S)))


def new_canvas(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))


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


def rrect_mask(size, box, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255)
    return m


def glow(cv, cx, cy, radius, color, alpha):
    R = int(radius * S)
    size = R * 2
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - R) ** 2 + (yy - R) ** 2) / R
    a = (np.clip(1 - d, 0, 1) ** 2.2 * alpha).astype(np.uint8)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
    cv.alpha_composite(Image.fromarray(arr, "RGBA"), (int(round(cx * S - R)), int(round(cy * S - R))))


def panel(cv, box, radius, stops, border_stops=None, bw=2, top_hi=True, outer_glow=None, glow_inside=None):
    x0, y0, x1, y1 = [int(round(v * S)) for v in box]
    w, h = x1 - x0, y1 - y0
    if outer_glow:
        col, al, blur, pad = outer_glow
        gp = int((pad + blur * 2.2) * S)
        gm = Image.new("RGBA", (w + gp * 2, h + gp * 2), (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((gp, gp, gp + w - 1, gp + h - 1), int(radius * S),
                                             outline=(col[0], col[1], col[2], al), width=max(1, int(bw * S)))
        gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
        cv.alpha_composite(gm, (x0 - gp, y0 - gp))
    m = rrect_mask((w, h), (0, 0, w - 1, h - 1), int(radius * S))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad((w, h), stops), (0, 0), m)
    if glow_inside:
        for (gx, gy, gr, gcol, gal) in glow_inside:
            R = max(1, int(gr * S))
            yy, xx = np.mgrid[0:h, 0:w]
            d = np.sqrt((xx - gx * S) ** 2 + (yy - gy * S) ** 2) / R
            a = (np.clip(1 - d, 0, 1) ** 2.0 * gal).astype(np.float32)
            ma = np.array(m).astype(np.float32) / 255.0
            arr = np.zeros((h, w, 4), dtype=np.uint8)
            arr[..., 0] = gcol[0]; arr[..., 1] = gcol[1]; arr[..., 2] = gcol[2]
            arr[..., 3] = (a * ma).astype(np.uint8)
            layer.alpha_composite(Image.fromarray(arr, "RGBA"))
    if top_hi:
        hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.5 * S), w - int(2 * S), h - int(2 * S)),
                                             int(radius * S), outline=(255, 210, 210, 42), width=max(1, int(1 * S)))
        layer.alpha_composite(Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border_stops:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=max(1, int(bw * S)))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bd.paste(vgrad((w, h), border_stops), (0, 0), bm)
        layer.alpha_composite(bd)
    cv.alpha_composite(layer, (x0, y0))


def text(cv, xy, txt, size, fill=None, anchor="mm", shadow=None, grad=None, stroke=0, stroke_fill=None):
    w, h = cv.size
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay); fnt = f(size)
    if grad is None:
        if shadow:
            off, scol = shadow
            d.text((xy[0] * S + off[0] * S, xy[1] * S + off[1] * S), txt, font=fnt, fill=scol, anchor=anchor,
                   stroke_width=stroke, stroke_fill=scol)
        d.text((xy[0] * S, xy[1] * S), txt, font=fnt, fill=fill, anchor=anchor,
               stroke_width=stroke, stroke_fill=stroke_fill)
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


def diamond(cv, cx, cy, r, color, outline=None):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(1.2 * S)))
    cv.alpha_composite(lay)


def star4(cv, cx, cy, r, color, core=None, alpha=235, thick=0.22):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    r2 = max(1.0, r * thick)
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


def finish(name, cv, w, h, border=None):
    out = cv.resize((int(w), int(h)), Image.LANCZOS)
    out.save(os.path.join(OUT, name + ".png"))
    if name not in IDS:
        IDS[name] = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4())}
    IDS[name]["w"] = int(w); IDS[name]["h"] = int(h)
    meta = {"ver": "2.3.7", "uuid": IDS[name]["uuid"], "importer": "texture", "type": "sprite",
            "wrapMode": "clamp", "filterMode": "bilinear", "premultiplyAlpha": False, "genMipmaps": False,
            "packable": False, "width": int(w), "height": int(h), "platformSettings": {},
            "subMetas": {name: {"ver": "1.0.6", "uuid": IDS[name]["sf"], "importer": "sprite-frame",
                                "rawTextureUuid": IDS[name]["uuid"], "trimType": "none", "trimThreshold": 1,
                                "rotated": False, "offsetX": 0, "offsetY": 0, "trimX": 0, "trimY": 0,
                                "width": int(w), "height": int(h), "rawWidth": int(w), "rawHeight": int(h),
                                "borderTop": (border[0] if border else 0), "borderBottom": (border[1] if border else 0),
                                "borderLeft": (border[2] if border else 0), "borderRight": (border[3] if border else 0),
                                "subMetas": {}}}}
    json.dump(meta, open(os.path.join(OUT, name + ".png.meta"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved", name, out.size)


# ========== 1. 主面板 678x756 + pad24 = 726x804 ==========
PAD = 24
W0, H0 = 678, 756
cv = new_canvas(W0 + PAD * 2, H0 + PAD * 2)
box = (PAD, PAD, PAD + W0, PAD + H0)
panel(cv, box, 32,
      [(0, (40, 16, 22, 250)), (0.28, (25, 12, 18, 250)), (0.68, (16, 9, 14, 252)), (1, (9, 6, 10, 254))],
      border_stops=[(0, (255, 245, 214)), (0.28, (246, 196, 124)), (0.62, (214, 92, 64)), (1, (122, 22, 30))],
      bw=2.6, outer_glow=((255, 46, 60), 120, 8, 0),
      glow_inside=[(339, 18, 300, (206, 30, 48), 62), (339, 736, 320, (170, 20, 36), 36)])
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle(((PAD + 10) * S, (PAD + 10) * S, (PAD + W0 - 10) * S, (PAD + H0 - 10) * S), int(22 * S),
                     outline=(255, 204, 140, 42), width=int(1.2 * S))
cv.alpha_composite(gl)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
inset, arm = 18, 28
for (cx, cy, sx, sy) in [(PAD + inset, PAD + inset, 1, 1), (PAD + W0 - inset, PAD + inset, -1, 1),
                          (PAD + inset, PAD + H0 - inset, 1, -1), (PAD + W0 - inset, PAD + H0 - inset, -1, -1)]:
    d.line([(cx * S, (cy + sy * arm) * S), (cx * S, cy * S), ((cx + sx * arm) * S, cy * S)],
           fill=(255, 214, 156, 150), width=int(1.8 * S), joint="curve")
    dd = 2.2
    d.polygon([(cx * S, (cy - dd) * S), ((cx + dd) * S, cy * S), (cx * S, (cy + dd) * S), ((cx - dd) * S, cy * S)],
              fill=(255, 226, 170, 210))
cv.alpha_composite(lay)
finish("buyin_panel_v10", cv, W0 + PAD * 2, H0 + PAD * 2)

# ========== 2. 标题牌（六边形 356x84，画布 420x160 含光晕） ==========
def hex_points(cx, cy, hw, hh, slant):
    return [(cx - hw + slant, cy - hh), (cx + hw - slant, cy - hh), (cx + hw, cy),
            (cx + hw - slant, cy + hh), (cx - hw + slant, cy + hh), (cx - hw, cy)]

cv = new_canvas(420, 160)
cx, cy = 210, 80
hw, hh, slant = 178, 42, 24
pts = [(x * S, y * S) for x, y in hex_points(cx, cy, hw, hh, slant)]
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.line(pts + [pts[0]], fill=(255, 52, 64, 125), width=int(3.0 * S), joint="curve")
gl = gl.filter(ImageFilter.GaussianBlur(8 * S))
cv.alpha_composite(gl)
glow(cv, cx, cy, 112, (214, 36, 48), 28)
m = Image.new("L", cv.size, 0)
ImageDraw.Draw(m).polygon(pts, fill=255)
gold = vgrad(cv.size, [(0, (255, 252, 234)), (0.35, (255, 224, 156)), (0.68, (214, 138, 76)), (1, (132, 60, 34))])
layer = Image.new("RGBA", cv.size, (0, 0, 0, 0)); layer.paste(gold, (0, 0), m)
cv.alpha_composite(layer)
in_pts = [(x * S, y * S) for x, y in hex_points(cx, cy, hw - 3.2, hh - 3.2, slant - 1.2)]
im = Image.new("L", cv.size, 0)
ImageDraw.Draw(im).polygon(in_pts, fill=255)
glass = vgrad(cv.size, [(0, (86, 30, 36, 252)), (0.42, (52, 20, 28, 252)), (1, (28, 13, 19, 254))])
il = Image.new("RGBA", cv.size, (0, 0, 0, 0)); il.paste(glass, (0, 0), im)
cv.alpha_composite(il)
hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
hd.line([((cx - hw + slant + 12) * S, (cy - hh + 5) * S), ((cx + hw - slant - 12) * S, (cy - hh + 5) * S)],
        fill=(255, 224, 204, 86), width=int(1.2 * S))
cv.alpha_composite(hl)
text(cv, (cx, cy + 1), "带入积分", 45, (255, 228, 178), anchor="mm", stroke=1.0, stroke_fill=(255, 228, 178),
     shadow=((0, 3), (60, 8, 12, 225)))
text(cv, (cx, cy), "带入积分", 44, anchor="mm",
     grad=[(0, (255, 255, 244)), (0.42, (255, 234, 184)), (1, (238, 170, 92))],
     shadow=((0, 2.2), (54, 8, 12, 190)))
for sxx in (-1, 1):
    diamond(cv, cx + sxx * (hw - 6), cy, 3.4, (255, 238, 196, 240), outline=(255, 252, 236, 220))
finish("buyin_title_v10", cv, 420, 160)

# ========== 3. 关闭按钮 120x120 ==========
cv = new_canvas(120, 120); cx = cy = 60; r = 31
glow(cv, cx, cy, r + 27, (255, 56, 68), 62)
panel(cv, (cx - r, cy - r, cx + r, cy + r), r,
      [(0, (44, 18, 24, 246)), (1, (11, 7, 11, 248))],
      border_stops=[(0, (255, 186, 168)), (0.45, (236, 62, 72)), (1, (126, 16, 26))], bw=2.2,
      outer_glow=((255, 52, 64), 105, 4, 0))
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
dd = 9.5
d.line([((cx - dd) * S, (cy - dd) * S), ((cx + dd) * S, (cy + dd) * S)], fill=(255, 246, 242, 255), width=int(3.6 * S))
d.line([((cx + dd) * S, (cy - dd) * S), ((cx - dd) * S, (cy + dd) * S)], fill=(255, 246, 242, 255), width=int(3.6 * S))
for px, py in [(cx - dd, cy - dd), (cx + dd, cy + dd), (cx + dd, cy - dd), (cx - dd, cy + dd)]:
    d.ellipse(((px - 1.9) * S, (py - 1.9) * S, (px + 1.9) * S, (py + 1.9) * S), fill=(255, 246, 242, 255))
cv.alpha_composite(l.filter(ImageFilter.GaussianBlur(0.25 * S)))
finish("buyin_close_v10", cv, 120, 120)

# ========== 4. 本次带入 标题条 360x48（设计 x195..555, y472..520） ==========
cv = new_canvas(360, 48)
text(cv, (180, 24), "本次带入", 26, (250, 230, 216), anchor="mm", shadow=((0, 2), (34, 6, 10, 190)))
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
for x0, x1 in [(31, 103), (257, 329)]:
    for i in range(8):
        t0 = i / 8.0; t1 = (i + 1) / 8.0
        xa = x0 + (x1 - x0) * t0; xb = x0 + (x1 - x0) * t1
        al = int(18 + 100 * t0) if x0 == 31 else int(118 - 100 * t0)
        d.line([(xa * S, 25 * S), (xb * S, 25 * S)], fill=(255, 196, 150, al), width=int(1.3 * S))
cv.alpha_composite(lay)
diamond(cv, 21, 25, 3.0, (255, 200, 150, 210), outline=(255, 246, 228, 170))
diamond(cv, 339, 25, 3.0, (255, 200, 150, 210), outline=(255, 246, 228, 170))
finish("buyin_caption_v10", cv, 360, 48)

# ========== 5. 金额凹槽 562x136 + pad14 = 590x164 ==========
PAD = 14
cv = new_canvas(562 + PAD * 2, 136 + PAD * 2)
box = (PAD, PAD, PAD + 562, PAD + 136)
panel(cv, box, 22,
      [(0, (10, 6, 10, 240)), (0.45, (20, 10, 15, 240)), (1, (32, 15, 21, 242))],
      border_stops=[(0, (255, 206, 150, 190)), (0.5, (206, 100, 80, 170)), (1, (112, 38, 42, 160))], bw=1.8,
      top_hi=False, outer_glow=((255, 62, 70), 60, 4, 0),
      glow_inside=[(281, 72, 150, (255, 150, 80), 15)])
sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
sd.line([((PAD + 22) * S, (PAD + 6) * S), ((PAD + 540) * S, (PAD + 6) * S)], fill=(0, 0, 0, 120), width=int(2.0 * S))
sd.line([((PAD + 22) * S, (PAD + 130) * S), ((PAD + 540) * S, (PAD + 130) * S)], fill=(255, 214, 170, 34), width=int(1.0 * S))
cv.alpha_composite(sh)
finish("buyin_amount_bg_v10", cv, 562 + PAD * 2, 136 + PAD * 2)

# ========== 6. 滑杆轨道 514x18 ==========
cv = new_canvas(514, 18)
panel(cv, (0, 0, 514, 18), 9,
      [(0, (18, 9, 13, 255)), (0.5, (34, 16, 22, 255)), (1, (46, 22, 28, 255))],
      border_stops=[(0, (255, 176, 150, 80)), (1, (90, 32, 36, 110))], bw=1.2, top_hi=False)
finish("buyin_slider_track_v10", cv, 514, 18)

# ========== 7. 滑杆进度 Fill 514x18（九宫格左右 9px） ==========
cv = new_canvas(514, 18)
panel(cv, (0, 0, 514, 18), 9,
      [(0, (255, 250, 230, 255)), (0.45, (255, 222, 154, 255)), (1, (206, 132, 64, 255))],
      border_stops=[(0, (255, 253, 238)), (0.5, (255, 228, 168)), (1, (150, 78, 34))], bw=1.2, top_hi=False)
finish("buyin_slider_fill_v10", cv, 514, 18, border=(0, 0, 9, 9))

# ========== 8. 滑杆手柄 76x76（圆心 38，视觉 r=20） ==========
cv = new_canvas(76, 76); cx = cy = 38; r = 20
glow(cv, cx, cy, 38, (255, 184, 96), 78)
panel(cv, (cx - r, cy - r, cx + r, cy + r), r,
      [(0, (255, 252, 234, 255)), (0.42, (255, 224, 154, 255)), (1, (196, 122, 64, 255))],
      border_stops=[(0, (255, 254, 240)), (0.55, (255, 226, 168)), (1, (126, 62, 30))], bw=2.0,
      top_hi=False, outer_glow=((255, 178, 88), 105, 4, 0))
tx = Image.new("RGBA", cv.size, (0, 0, 0, 0)); td = ImageDraw.Draw(tx)
td.ellipse(((cx - r + 4.5) * S, (cy - r + 4.5) * S, (cx + r - 4.5) * S, (cy + r - 4.5) * S),
           outline=(255, 252, 236, 110), width=int(1.1 * S))
cv.alpha_composite(tx)
star4(cv, cx, cy, 7.2, (255, 250, 228), core=(255, 255, 255), alpha=235)
finish("buyin_handle_v10", cv, 76, 76)

# ========== 9. 积分内卡 566x160 + pad14 = 594x188 ==========
PAD = 14
W0, H0 = 566, 160
cv = new_canvas(W0 + PAD * 2, H0 + PAD * 2)
box = (PAD, PAD, PAD + W0, PAD + H0)
panel(cv, box, 20,
      [(0, (50, 23, 30, 236)), (0.5, (28, 15, 21, 238)), (1, (16, 10, 14, 242))],
      border_stops=[(0, (255, 200, 174, 232)), (0.46, (232, 100, 92, 196)), (1, (116, 24, 34, 185))], bw=1.8,
      outer_glow=((255, 58, 68), 55, 4, 0),
      glow_inside=[(283, 4, 230, (214, 38, 50), 26)])
# 两行小钻石 + 分隔线
diamond(cv, PAD + 19, PAD + 39, 3.6, (255, 222, 160, 235), outline=(255, 250, 232, 190))
diamond(cv, PAD + 19, PAD + 121, 3.6, (150, 226, 248, 235), outline=(248, 254, 255, 190))
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
for i in range(18):
    t0 = i / 18.0; t1 = (i + 1) / 18.0
    xa = PAD + 22 + 522 * t0; xb = PAD + 22 + 522 * t1
    d.line([(xa * S, (PAD + 80) * S), (xb * S, (PAD + 80) * S)],
           fill=(255, 194, 150, int(72 * (0.35 + 0.65 * math.sin(t0 * math.pi)))), width=int(1.2 * S))
cv.alpha_composite(lay)
finish("buyin_balance_card_v10", cv, W0 + PAD * 2, H0 + PAD * 2)


# ========== 10. 静态标签切图 ==========
def label_asset(name, txt, fs, color, shadow, align="l", padx=8, h=40):
    tw = f(fs).getlength(txt) / S
    w = int(math.ceil(tw)) + padx * 2
    cv = new_canvas(w, h)
    if align == "l":
        text(cv, (padx, h / 2), txt, fs, color, anchor="lm", shadow=shadow)
    elif align == "r":
        text(cv, (w - padx, h / 2), txt, fs, color, anchor="rm", shadow=shadow)
    else:
        text(cv, (w / 2, h / 2), txt, fs, color, anchor="mm", shadow=shadow)
    finish(name, cv, w, h)


label_asset("buyin_label_bringin_v10", "带入积分", 26, (250, 228, 214), ((0, 1.5), (28, 6, 10, 180)))
label_asset("buyin_label_balance_v10", "背包积分", 26, (250, 228, 214), ((0, 1.5), (28, 6, 10, 180)))
label_asset("buyin_label_min_v10", "最低", 22, (204, 170, 156), ((0, 1.5), (26, 6, 10, 170)), h=36)
label_asset("buyin_label_max_v10", "最高", 22, (204, 170, 156), ((0, 1.5), (26, 6, 10, 170)), align="r", h=36)

# ========== 11. 取消按钮 292x64 + pad16 = 324x96 ==========
PAD = 16
cv = new_canvas(292 + PAD * 2, 64 + PAD * 2)
box = (PAD, PAD, PAD + 292, PAD + 64)
panel(cv, box, 32,
      [(0, (72, 30, 36, 246)), (0.45, (42, 19, 26, 248)), (1, (24, 12, 18, 250))],
      border_stops=[(0, (255, 226, 178)), (0.48, (226, 134, 88)), (1, (132, 42, 40))], bw=2.2,
      outer_glow=((255, 62, 68), 85, 4, 0))
text(cv, (PAD + 146, PAD + 31), "取消", 28, anchor="mm",
     grad=[(0, (255, 250, 236)), (1, (255, 214, 178))], shadow=((0, 2), (60, 8, 12, 190)))
finish("buyin_btn_cancel_v10", cv, 292 + PAD * 2, 64 + PAD * 2)

# ========== 12. 确认带入按钮 292x64 + pad16 = 324x96 ==========
cv = new_canvas(292 + PAD * 2, 64 + PAD * 2)
box = (PAD, PAD, PAD + 292, PAD + 64)
panel(cv, box, 32,
      [(0, (255, 248, 222, 255)), (0.38, (255, 222, 154, 255)), (0.78, (240, 178, 98, 255)), (1, (204, 126, 58, 255))],
      border_stops=[(0, (255, 253, 238)), (0.5, (255, 228, 168)), (1, (150, 78, 34))], bw=2.2,
      outer_glow=((255, 172, 86), 115, 6, 0))
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
d.rounded_rectangle(((PAD + 14) * S, (PAD + 5) * S, (PAD + 292 - 14) * S, (PAD + 64 - 5) * S), int(26 * S),
                    outline=(255, 255, 244, 80), width=int(1.2 * S))
cv.alpha_composite(l)
text(cv, (PAD + 146, PAD + 31), "确认带入", 29, (92, 32, 20, 255), anchor="mm",
     shadow=((0, 1.5), (255, 246, 220, 160)))
finish("buyin_btn_confirm_v10", cv, 292 + PAD * 2, 64 + PAD * 2)

json.dump({"ids": IDS}, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("wrote ids:", len(IDS))
