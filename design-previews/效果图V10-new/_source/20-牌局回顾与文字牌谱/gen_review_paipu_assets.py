# -*- coding: utf-8 -*-
"""生成游戏内牌局回顾 / 文字牌谱 V10 正式切图到 assets/V10/20-牌局回顾与文字牌谱/，
并覆盖 resources/other/牌谱 下 7 个旧蓝色决策图标为 V10 彩色玻璃徽标。"""
import os, sys, json, uuid, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC20 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/20-牌局回顾与文字牌谱")
SRC10 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
OUT = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
DEC_DIR = os.path.join(ROOT, "assets/resources/other/牌谱")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
os.makedirs(OUT, exist_ok=True)
S = 2
IDS = {}

sys.path.insert(0, SRC20)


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


def new_canvas(w, h):
    return Image.new("RGBA", (int(round(w * S)), int(round(h * S))), (0, 0, 0, 0))


def rrect_mask(size, box, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius, fill=255)
    return m


def text(cv, xy, txt, size, fill, anchor="mm", shadow=None, grad=None, stroke=0, stroke_fill=None):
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


def finish(name, cv, w, h, border=None):
    out = cv.resize((int(w), int(h)), Image.LANCZOS)
    out.save(os.path.join(OUT, name + ".png"))
    IDS[name] = {"uuid": str(uuid.uuid4()), "sf": str(uuid.uuid4()), "w": int(w), "h": int(h)}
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


# ---------- 1. 关闭按钮 84x84 (X) ----------
cv = new_canvas(84, 84)
cx = cy = 42; r = 38
panel(cv, (cx - r, cy - r, cx + r, cy + r), r,
      [(0, (40, 16, 22, 240)), (1, (10, 7, 11, 240))],
      border_stops=[(0, (255, 170, 170)), (0.45, (232, 52, 64)), (1, (120, 14, 24))], bw=2.4,
      outer_glow=((255, 50, 62), 120, 4, 0))
xl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); xd = ImageDraw.Draw(xl)
d0 = 10.5
xd.line([((cx - d0) * S, (cy - d0) * S), ((cx + d0) * S, (cy + d0) * S)], fill=(255, 246, 242, 255), width=int(4.0 * S))
xd.line([((cx + d0) * S, (cy - d0) * S), ((cx - d0) * S, (cy + d0) * S)], fill=(255, 246, 242, 255), width=int(4.0 * S))
for px, py in [(cx - d0, cy - d0), (cx + d0, cy + d0), (cx + d0, cy - d0), (cx - d0, cy + d0)]:
    xd.ellipse(((px - 2) * S, (py - 2) * S, (px + 2) * S, (py + 2) * S), fill=(255, 246, 242, 255))
cv.alpha_composite(xl.filter(ImageFilter.GaussianBlur(0.35 * S)))
finish("review_close_v10", cv, 84, 84)

# ---------- 2. 标题底图（仅红下划线，无右侧装饰）750x130 ----------
cv = new_canvas(750, 130)
acc = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ad = ImageDraw.Draw(acc)
ad.rounded_rectangle((114 * S, 110 * S, 300 * S, 115 * S), int(2.5 * S), fill=(238, 38, 52, 255))
acc2 = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ad2 = ImageDraw.Draw(acc2)
ad2.rounded_rectangle((114 * S, 110 * S, 214 * S, 115 * S), int(2.5 * S), fill=(255, 150, 150, 255))
cv.alpha_composite(acc); cv.alpha_composite(acc2)
finish("review_title_bg_ingame_v10", cv, 750, 130)

# ---------- 3. 地九王徽标 + 金线三钻 274x46 ----------
cv = new_canvas(274, 46)
yl = 23
line = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(line)
ld.line([(0 * S, yl * S), (94 * S, yl * S)], fill=(255, 190, 160, 105), width=int(1.2 * S))
cv.alpha_composite(line)
diamond(cv, 64, yl, 4.6, (246, 204, 128, 235), outline=(255, 250, 236, 170))
diamond(cv, 80, yl, 3.8, (255, 98, 106, 235), outline=(255, 250, 236, 170))
diamond(cv, 94, yl, 4.6, (140, 226, 250, 225), outline=(255, 250, 236, 170))
bx0, by0, bx1, by1 = 116, 0, 274, 46
panel(cv, (bx0, by0, bx1, by1), 23,
      [(0, (52, 22, 26, 242)), (0.5, (28, 13, 18, 242)), (1, (14, 8, 12, 242))],
      border_stops=[(0, (255, 240, 206)), (0.45, (238, 184, 110)), (1, (156, 92, 40))], bw=2.0,
      outer_glow=((255, 176, 90), 90, 4, 0))
diamond(cv, bx0 + 24, 23, 6.2, (255, 206, 118, 255), outline=(255, 250, 232, 200))
text(cv, (bx0 + 94, 22.5), "地九王", 24, None, anchor="mm",
     grad=[(0, (255, 252, 232)), (0.45, (255, 220, 142)), (1, (236, 164, 86))],
     shadow=((0, 1.5), (24, 8, 8, 210)))
finish("review_mode_badge_v10", cv, 274, 46)

# ---------- 4. 信息条底图（文字牌谱态：金钻+竖分隔）702x84 ----------
cv = new_canvas(702, 84)
panel(cv, (0, 0, 702, 84), 22,
      [(0, (36, 17, 23, 234)), (0.5, (20, 11, 16, 236)), (1, (10, 7, 11, 236))],
      border_stops=[(0, (255, 170, 170)), (0.45, (224, 50, 62)), (1, (108, 14, 24))], bw=2.2,
      outer_glow=((255, 48, 60), 92, 5, 0))
diamond(cv, 28, 42, 7, (255, 208, 122, 255), outline=(255, 250, 232, 200))
dv = Image.new("RGBA", cv.size, (0, 0, 0, 0)); dd = ImageDraw.Draw(dv)
dd.line([(184 * S, 16 * S), (184 * S, 68 * S)], fill=(255, 150, 156, 95), width=int(1.3 * S))
cv.alpha_composite(dv)
finish("review_infobar_text_v10", cv, 702, 84)

# ---------- 5. 行背景 742x276 (710x244 + 16 glow) ----------
def row_bg(name, base_stops, border_stops, left_glow, right_glow, bw, sheen, sparks, outer_glow):
    W_, H_ = 742, 276
    pad = 16
    rw, rh = 710, 244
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

    def star4_(cx_, cy_, r, color, core=None):
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); dd = ImageDraw.Draw(lay)
        r2 = max(1.0, r * 0.22)
        pts = []
        for i in range(8):
            ang = -math.pi / 2 + i * math.pi / 4
            rr = r if i % 2 == 0 else r2
            pts.append(((cx_ + math.cos(ang) * rr) * S, (cy_ + math.sin(ang) * rr) * S))
        dd.polygon(pts, fill=color + (235,))
        if core:
            cr = max(0.8, r * 0.16)
            dd.ellipse(((cx_ - cr) * S, (cy_ - cr) * S, (cx_ + cr) * S, (cy_ + cr) * S), fill=core + (255,))
        cv.alpha_composite(lay)
    for sx, sy, sr, scol, score in sparks:
        star4_(pad + sx, pad + sy, sr, scol, core=score)
    finish(name, cv, W_, H_)


row_bg("review_row_dealer_v10",
       [(0, (82, 26, 28, 238)), (0.42, (46, 18, 22, 240)), (1, (18, 10, 14, 242))],
       [(0, (255, 224, 178)), (0.34, (248, 112, 84)), (0.72, (180, 44, 48)), (1, (112, 22, 28))],
       ((255, 176, 92), 100, 0.08, 0.42, 0.46), ((255, 52, 66), 96, 0.96, 0.34, 0.46),
       2.1, 34, [(32, 28, 6.2, (255, 246, 214), (255, 255, 255)), (676, 34, 4.2, (255, 208, 160), (255, 255, 255))],
       ((255, 104, 84), 120, 6))
row_bg("review_row_open_v10",
       [(0, (62, 22, 28, 238)), (0.5, (32, 15, 20, 240)), (1, (16, 10, 14, 242))],
       [(0, (255, 190, 180)), (0.42, (226, 76, 82)), (1, (102, 24, 32))],
       ((255, 84, 92), 72, 0.08, 0.45, 0.42), ((255, 176, 104), 58, 0.95, 0.5, 0.40),
       2.1, 24, [(40, 34, 4.2, (255, 226, 204), (255, 255, 255))],
       ((255, 56, 68), 92, 5))
row_bg("review_row_discard_v10",
       [(0, (34, 26, 30, 234)), (0.5, (22, 16, 21, 238)), (1, (12, 9, 13, 242))],
       [(0, (232, 198, 190)), (0.5, (142, 88, 86)), (1, (68, 34, 38))],
       ((255, 124, 112), 44, 0.10, 0.45, 0.40), ((255, 80, 90), 52, 0.95, 0.5, 0.45),
       2.1, 18, [],
       ((112, 42, 50), 98, 4))

# ---------- 6. 翻牌按钮 128x56 (纯底图) ----------
cv = new_canvas(128, 56)
panel(cv, (0, 0, 128, 56), 20,
      [(0, (92, 26, 30, 250)), (0.48, (52, 16, 22, 250)), (1, (22, 9, 13, 250))],
      border_stops=[(0, (255, 240, 206)), (0.42, (255, 176, 112)), (0.78, (214, 74, 62)), (1, (126, 26, 32))], bw=2.2,
      outer_glow=((255, 72, 64), 115, 5, 0))
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle((8 * S, 5 * S, 120 * S, 20 * S), int(9 * S), fill=(255, 255, 255, 48))
cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(1.8 * S)))
finish("review_flip_btn_v10", cv, 128, 56)

# ---------- 7. 小钻 14x14 ----------
cv = new_canvas(14, 14)
diamond(cv, 7, 7, 4.4, (140, 226, 250, 255), outline=(255, 250, 236, 180))
finish("review_flip_gem_v10", cv, 14, 14)

# ---------- 8. 翻牌提示装饰线 104x16 ----------
cv = new_canvas(104, 16)
ln = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(ln)
ld.line([(0, 8 * S), (74 * S, 8 * S)], fill=(255, 170, 150, 60), width=int(1.2 * S))
cv.alpha_composite(ln)
diamond(cv, 88, 8, 4.2, (246, 204, 128, 180))
finish("review_flip_deco_v10", cv, 104, 16)

# ---------- 9. 底部分隔装饰 366x24 ----------
cv = new_canvas(366, 24)
ln = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(ln)
for x0, x1 in [(20, 148), (218, 346)]:
    ld.line([(x0 * S, 12 * S), (x1 * S, 12 * S)], fill=(255, 150, 154, 92), width=int(1.2 * S))
cv.alpha_composite(ln)
diamond(cv, 173, 12, 5.2, (246, 204, 128, 220))
diamond(cv, 183, 12, 5.6, (255, 98, 106, 235))
diamond(cv, 193, 12, 5.2, (140, 226, 250, 220))
finish("review_footer_deco_v10", cv, 366, 24)

# ---------- 10. 文字牌谱：分组底图（9 宫格）742x160 ----------
cv = new_canvas(742, 160)
pad = 16; rw, rh = 710, 128
x0, y0, x1, y1 = pad * S, pad * S, (pad + rw) * S, (pad + rh) * S
w, h = x1 - x0, y1 - y0
radius = 22
bm = Image.new("L", (w, h), 0)
ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=int(2.0 * S))
gm = Image.new("RGBA", (w + 64 * S, h + 64 * S), (0, 0, 0, 0))
ImageDraw.Draw(gm).rounded_rectangle((32 * S, 32 * S, 32 * S + w - 1, 32 * S + h - 1), int(radius * S),
                                     outline=(255, 58, 70, 58), width=int(2.0 * S))
gm = gm.filter(ImageFilter.GaussianBlur(5 * S))
cv.alpha_composite(gm, (x0 - 32 * S, y0 - 32 * S))
m = rrect_mask((w, h), (0, 0, w - 1, h - 1), int(radius * S))
layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
layer.paste(vgrad((w, h), [(0, (46, 19, 25, 232)), (0.45, (26, 13, 18, 236)), (1, (13, 9, 13, 240))]), (0, 0), m)
bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
bd.paste(vgrad((w, h), [(0, (255, 216, 180)), (0.42, (230, 82, 84)), (0.78, (156, 38, 44)), (1, (92, 22, 30))]), (0, 0), bm)
layer.alpha_composite(bd)
hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.5 * S), w - int(2 * S), h - int(2 * S)), int(radius * S),
                                     outline=(255, 210, 200, 40), width=max(1, int(1 * S)))
layer.alpha_composite(Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
cv.alpha_composite(layer, (x0, y0))
finish("review_round_bg_v10", cv, 742, 160, border=(40, 40, 40, 40))

# ---------- 10b. 文字牌谱：分组底图（贴合节点 710 宽，9 宫格 32）710x128 ----------
cv = new_canvas(710, 128)
w, h = 710 * S, 128 * S
radius = 22
m = rrect_mask((w, h), (0, 0, w - 1, h - 1), int(radius * S))
layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
layer.paste(vgrad((w, h), [(0, (46, 19, 25, 238)), (0.45, (26, 13, 18, 240)), (1, (13, 9, 13, 244))]), (0, 0), m)
bm = Image.new("L", (w, h), 0)
ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=int(2.0 * S))
bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
bd.paste(vgrad((w, h), [(0, (255, 216, 180)), (0.42, (230, 82, 84)), (0.78, (156, 38, 44)), (1, (92, 22, 30))]), (0, 0), bm)
layer.alpha_composite(bd)
hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
ImageDraw.Draw(hi).rounded_rectangle((int(2 * S), int(1.5 * S), w - int(2 * S), h - int(2 * S)), int(radius * S),
                                     outline=(255, 210, 200, 44), width=max(1, int(1 * S)))
layer.alpha_composite(Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
cv.alpha_composite(layer, (0, 0))
finish("review_round_bg_ingame_v10", cv, 710, 128, border=(32, 32, 32, 32))

# ---------- 11. 文字牌谱：组标题条 694x43 ----------
cv = new_canvas(694, 43)
panel(cv, (0, 0, 694, 43), 14,
      [(0, (102, 32, 36, 250)), (0.5, (62, 20, 25, 250)), (1, (32, 12, 16, 250))],
      border_stops=[(0, (255, 232, 198)), (0.45, (240, 132, 104)), (1, (132, 38, 42))], bw=1.8)
diamond(cv, 24, 21.5, 5.4, (255, 212, 128, 255), outline=(255, 250, 232, 190))
finish("review_round_head_v10", cv, 694, 43)

# ---------- 12. 文字牌谱：行底图 694x58 ----------
cv = new_canvas(694, 58)
panel(cv, (0, 0, 694, 58), 16,
      [(0, (30, 18, 24, 222)), (0.55, (20, 12, 17, 226)), (1, (13, 9, 13, 230))],
      border_stops=[(0, (255, 190, 170, 96)), (0.5, (156, 94, 92, 88)), (1, (74, 42, 46, 90))], bw=1.3, top_hi=True)
finish("review_paipu_row_v10", cv, 694, 58)

# ---------- 13. 左侧决策色条 4x32 白条 ----------
cv = new_canvas(4, 32)
m = rrect_mask(cv.size, (0, 0, 4 * S - 1, 32 * S - 1), int(2 * S))
base = Image.new("RGBA", cv.size, (255, 255, 255, 255))
cv.paste(base, (0, 0), m)
finish("review_paipu_bar_v10", cv, 4, 32)

# ---------- 14. 小头像金环 46x46 ----------
W_ = H_ = 46
K = 3
w = W_ * K
cv = Image.new("RGBA", (w, w), (0, 0, 0, 0))
c = w / 2
yy, xx = np.mgrid[0:w, 0:w]
d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (22.5 * K)
a = (np.clip(1 - d, 0, 1) ** 1.7 * 95).astype(np.uint8)
arr = np.zeros((w, w, 4), dtype=np.uint8)
arr[..., 0] = 255; arr[..., 1] = 120; arr[..., 2] = 90; arr[..., 3] = a
cv.alpha_composite(Image.fromarray(arr, "RGBA"))
Rr = 22.5 * K; r_in = 18.0 * K
d2 = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
ring_mask = ((d2 <= Rr) & (d2 >= r_in)).astype(np.uint8) * 255
dx = (xx - 0.34 * w) / (0.86 * w); dy = (yy - 0.24 * w) / (0.86 * w)
dd = np.clip(np.sqrt(dx * dx + dy * dy), 0, 1)[..., None]
inner = np.array([255, 238, 204, 255], dtype=np.float32); outer = np.array([170, 102, 46, 255], dtype=np.float32)
grad = Image.fromarray(np.clip(inner[None, None, :] * (1 - dd) + outer[None, None, :] * dd, 0, 255).astype(np.uint8), "RGBA")
ring = Image.new("RGBA", (w, w), (0, 0, 0, 0)); ring.paste(grad, (0, 0), Image.fromarray(ring_mask, "L"))
cv.alpha_composite(ring)
ov = Image.new("RGBA", (w, w), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
od.ellipse((c - Rr, c - Rr, c + Rr, c + Rr), outline=(255, 248, 236, 170), width=max(1, int(1.3 * K)))
od.ellipse((c - r_in, c - r_in, c + r_in, c + r_in), outline=(0, 0, 0, 100), width=max(1, int(1.2 * K)))
od.arc((c - Rr + 3 * K, c - Rr + 3 * K, c + Rr - 3 * K, c + Rr - 3 * K), 200, 330,
       fill=(255, 250, 240, 220), width=max(1, int(1.6 * K)))
cv.alpha_composite(ov.filter(ImageFilter.GaussianBlur(0.4 * K)))
finish("review_paipu_ring_v10", cv.resize((W_, H_), Image.LANCZOS), W_, H_)

# ---------- 15. 决策徽标 54x36（同时覆盖 resources/other/牌谱 旧图标）----------
DECISION_STYLE = {
    "跟": dict(base=[(0, (96, 220, 150, 255)), (0.5, (30, 152, 98, 255)), (1, (10, 92, 60, 255))],
              border=[(0, (210, 255, 228)), (1, (42, 140, 90))], glow=((48, 205, 126), 60)),
    "敲": dict(base=[(0, (228, 156, 255, 255)), (0.5, (154, 76, 210, 255)), (1, (86, 32, 130, 255))],
              border=[(0, (252, 224, 255)), (1, (124, 62, 172))], glow=((182, 104, 240), 60)),
    "大": dict(base=[(0, (124, 210, 255, 255)), (0.5, (48, 130, 226, 255)), (1, (22, 68, 150, 255))],
              border=[(0, (218, 246, 255)), (1, (62, 122, 202))], glow=((84, 164, 255), 60)),
    "丢": dict(base=[(0, (190, 176, 168, 250)), (0.5, (122, 106, 102, 250)), (1, (70, 56, 58, 250))],
              border=[(0, (226, 214, 206)), (1, (108, 90, 88))], glow=((120, 96, 96), 30)),
    "休": dict(base=[(0, (154, 194, 255, 255)), (0.5, (72, 112, 212, 255)), (1, (32, 56, 130, 255))],
              border=[(0, (224, 238, 255)), (1, (80, 112, 192))], glow=((90, 130, 235), 52)),
    "挨": dict(base=[(0, (255, 198, 122, 255)), (0.5, (232, 104, 56, 255)), (1, (138, 36, 24, 255))],
              border=[(0, (255, 232, 196)), (1, (176, 66, 34))], glow=((255, 120, 60), 65)),
}
for ch, path in [("跟", "跟"), ("敲", "敲"), ("大", "大"), ("丢", "丢"), ("休", "休"), ("挨", "挨"), ("挨", "挨-")]:
    st = DECISION_STYLE[ch]
    cv = new_canvas(54, 36)
    panel(cv, (0, 0, 54, 36), 12, st["base"], border_stops=st["border"], bw=1.8, outer_glow=(st["glow"][0], st["glow"][1], 4, 0))
    hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
    hd.rounded_rectangle((7 * S, 4 * S, 47 * S, 13 * S), int(5 * S), fill=(255, 255, 255, 62))
    cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(1.2 * S)))
    text(cv, (27, 17.5), ch, 24, (255, 252, 246), anchor="mm", shadow=((0, 1.5), (10, 4, 6, 190)))
    out = cv.resize((54, 36), Image.LANCZOS)
    out.save(os.path.join(DEC_DIR, path + ".png"))
    # 同步 meta 尺寸，保持原 uuid
    mp = os.path.join(DEC_DIR, path + ".png.meta")
    meta = json.load(open(mp, encoding="utf-8"))
    meta["width"] = 54; meta["height"] = 36
    for sub in meta.get("subMetas", {}).values():
        sub["width"] = 54; sub["height"] = 36; sub["rawWidth"] = 54; sub["rawHeight"] = 36
    json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("decision", path, out.size)

json.dump({"ids": IDS}, open(os.path.join(SRC20, "review_paipu_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("done", len(IDS))