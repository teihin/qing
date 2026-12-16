# -*- coding: utf-8 -*-
"""生成「玩家信息弹窗」V10 正式切图到 assets/V10/21-玩家信息弹窗/。可重复执行（固定 UUID）。"""
import os, sys, json, math, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np

ROOT = "/Volumes/SSD/qing"
SRC21 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/21-玩家信息弹窗")
OUT = os.path.join(ROOT, "assets/V10/21-玩家信息弹窗")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
V7 = os.path.join(ROOT, "assets/V7")
os.makedirs(OUT, exist_ok=True)
S = 2
IDS_PATH = os.path.join(SRC21, "player_info_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8"))["ids"] if os.path.exists(IDS_PATH) else {}
rng = random.Random(211216)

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
    cv.alpha_composite(Image.fromarray(arr, "RGBA"), (int(cx * S - R), int(cy * S - R)))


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
            R = int(gr * S)
            yy, xx = np.mgrid[0:h, 0:w]
            d = np.sqrt((xx - gx * S) ** 2 + (yy - gy * S) ** 2) / max(1, R)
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


def ring_gradient(cv, cx, cy, r_out, r_in):
    w = cv.size[0]; h = cv.size[1]
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.sqrt((xx - cx * S) ** 2 + (yy - cy * S) ** 2)
    m = ((dist <= r_out * S) & (dist >= r_in * S)).astype(np.uint8) * 255
    mask = Image.fromarray(m, "L")
    stops = [(0, (255, 253, 236)), (0.32, (255, 222, 148)), (0.68, (196, 120, 64)), (1, (120, 52, 34))]
    grad = vgrad((w, h), stops)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0)); layer.paste(grad, (0, 0), mask)
    cv.alpha_composite(layer)


def finish(name, cv, w, h, border=None):
    out = cv.resize((int(w), int(h)), Image.LANCZOS)
    out.save(os.path.join(OUT, name + ".png"))
    if name not in IDS:
        IDS[name] = {"uuid": str(__import__("uuid").uuid4()), "sf": str(__import__("uuid").uuid4())}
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


# ========== 1. 主面板 678x1140 + pad24 = 726x1188 ==========
PAD = 24
cv = new_canvas(678 + PAD * 2, 1140 + PAD * 2)
box = (PAD, PAD, PAD + 678, PAD + 1140)
panel(cv, box, 34,
      [(0, (40, 16, 22, 250)), (0.28, (25, 12, 18, 250)), (0.68, (16, 9, 14, 252)), (1, (9, 6, 10, 254))],
      border_stops=[(0, (255, 245, 214)), (0.28, (246, 196, 124)), (0.62, (214, 92, 64)), (1, (122, 22, 30))],
      bw=2.6, outer_glow=((255, 46, 60), 120, 8, 0),
      glow_inside=[(339, 22, 320, (206, 30, 48), 70), (339, 1116, 360, (170, 20, 36), 40)])
# 内金线
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle(((PAD + 10) * S, (PAD + 10) * S, (PAD + 668) * S, (PAD + 1130) * S), int(24 * S),
                     outline=(255, 204, 140, 42), width=int(1.2 * S))
cv.alpha_composite(gl)
# 四角金线
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
inset, arm = 18, 30
for (cx, cy, sx, sy) in [(PAD + inset, PAD + inset, 1, 1), (PAD + 678 - inset, PAD + inset, -1, 1),
                          (PAD + inset, PAD + 1140 - inset, 1, -1), (PAD + 678 - inset, PAD + 1140 - inset, -1, -1)]:
    d.line([(cx * S, (cy + sy * arm) * S), (cx * S, cy * S), ((cx + sx * arm) * S, cy * S)],
           fill=(255, 214, 156, 150), width=int(1.8 * S), joint="curve")
    dd = 2.2
    d.polygon([(cx * S, (cy - dd) * S), ((cx + dd) * S, cy * S), (cx * S, (cy + dd) * S), ((cx - dd) * S, cy * S)],
              fill=(255, 226, 170, 210))
cv.alpha_composite(lay)
finish("userinfo_panel_v10", cv, 678 + PAD * 2, 1140 + PAD * 2)

# ========== 2. 标题 + 分隔线 560x110（设计区域 x95..655, y232..342） ==========
cv = new_canvas(560, 110)
# 标题文本（局部：设计坐标 - (95,232)）
text(cv, (280, 47), "玩家信息", 55, (255, 228, 178), anchor="mm", stroke=1.1, stroke_fill=(255, 228, 178),
     shadow=((0, 3), (84, 10, 16, 230)))
text(cv, (280, 46), "玩家信息", 54, anchor="mm",
     grad=[(0, (255, 255, 244)), (0.42, (255, 234, 184)), (1, (238, 170, 92))],
     shadow=((0, 2.5), (74, 10, 14, 190)))
# 分隔线
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
yline = 94
for x0, x1 in [(25, 249), (311, 535)]:
    for i in range(12):
        t0 = i / 12.0; t1 = (i + 1) / 12.0
        xa = x0 + (x1 - x0) * t0; xb = x0 + (x1 - x0) * t1
        al = int(20 + 110 * t0) if x0 == 25 else int(130 - 110 * t0)
        d.line([(xa * S, yline * S), (xb * S, yline * S)], fill=(255, 200, 152, al), width=int(1.5 * S))
cv.alpha_composite(lay)
diamond(cv, 280, yline, 6.0, (255, 222, 150, 255), outline=(255, 252, 236, 220))
diamond(cv, 260, yline, 3.4, (255, 126, 120, 240), outline=(255, 244, 224, 170))
diamond(cv, 300, yline, 3.4, (120, 214, 244, 235), outline=(255, 244, 224, 170))
finish("userinfo_title_v10", cv, 560, 110)

# ========== 3. 关闭按钮 120x120（圆心 60,60，视觉圆 r=32） ==========
cv = new_canvas(120, 120); cx = cy = 60; r = 32
glow(cv, cx, cy, r + 26, (255, 56, 68), 62)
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
finish("userinfo_close_v10", cv, 120, 120)

# ========== 4. 头像环 216x216（圆心 108,108，头像孔 r=70，环 r=73.5..78.5） ==========
cv = new_canvas(216, 216); cx = cy = 108; r = 70
glow(cv, cx, cy, r + 36, (214, 48, 54), 70)
glow(cv, cx, cy, r + 22, (255, 176, 104), 42)
panel(cv, (cx - r - 9, cy - r - 9, cx + r + 9, cy + r + 9), r + 9,
      [(0, (30, 14, 18, 255)), (1, (12, 8, 11, 255))], border_stops=None, bw=0, top_hi=False)
ring_gradient(cv, cx, cy, r + 8.5, r + 3.5)
ir = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ir)
d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), outline=(44, 12, 16, 180), width=int(1.6 * S))
d.ellipse(((cx - r + 2) * S, (cy - r + 2) * S, (cx + r - 2) * S, (cy + r - 2) * S), outline=(255, 236, 204, 70), width=int(1.0 * S))
cv.alpha_composite(ir)
star4(cv, cx - 54, cy - 54, 10, (255, 244, 214), core=(255, 255, 255), alpha=235)
star4(cv, cx + 60, cy - 30, 5, (255, 220, 160), core=(255, 252, 236), alpha=190)
finish("userinfo_avatar_ring_v10", cv, 216, 216)

# ========== 5. 复制图标 36x36 ==========
cv = new_canvas(36, 36); x = y = 18
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
w = int(1.55 * S); col = (255, 222, 174, 235)
d.rounded_rectangle(((x - 1.0) * S, (y - 8.5) * S, (x + 8.0) * S, (y + 3.0) * S), int(2.4 * S), outline=col, width=w)
d.rounded_rectangle(((x - 8.0) * S, (y - 3.0) * S, (x + 1.0) * S, (y + 8.5) * S), int(2.4 * S),
                    fill=(30, 14, 18, 255), outline=col, width=w)
cv.alpha_composite(l)
finish("userinfo_copy_v10", cv, 36, 36)

# ========== 6. 开关 OFF / ON 96x64（轨道 66x36 居中） ==========
# OFF
cv = new_canvas(96, 64); cx = 48; cy = 32; w_ = 66; h_ = 36
panel(cv, (cx - w_ / 2, cy - h_ / 2, cx + w_ / 2, cy + h_ / 2), h_ / 2,
      [(0, (54, 28, 34, 245)), (1, (24, 14, 19, 245))],
      border_stops=[(0, (255, 196, 170, 190)), (1, (126, 44, 48, 180))], bw=1.8,
      outer_glow=((255, 62, 70), 45, 3, 0))
# 关闭态：左侧暗象牙旋钮，一眼可辨是开关
kkx = cx - w_ / 2 + h_ / 2 - 2
panel(cv, (kkx - 12, cy - 12, kkx + 12, cy + 12), 12,
      [(0, (246, 232, 216, 255)), (1, (176, 148, 132, 255))],
      border_stops=[(0, (255, 246, 232, 220)), (1, (104, 68, 62, 220))], bw=1.4,
      top_hi=False)
finish("userinfo_toggle_bg_v10", cv, 96, 64)
# ON
cv = new_canvas(96, 64)
panel(cv, (cx - w_ / 2, cy - h_ / 2, cx + w_ / 2, cy + h_ / 2), h_ / 2,
      [(0, (255, 246, 212, 245)), (0.45, (255, 215, 140, 245)), (1, (214, 142, 68, 245))],
      border_stops=[(0, (255, 252, 234)), (1, (176, 98, 44))], bw=1.8,
      outer_glow=((255, 180, 96), 85, 3, 0))
kx = cx + w_ / 2 - h_ / 2 + 2
panel(cv, (kx - 14, cy - 14, kx + 14, cy + 14), 14,
      [(0, (255, 255, 252, 255)), (1, (255, 232, 202, 255))], border_stops=None, bw=0, top_hi=False)
sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
d.ellipse(((kx - 14) * S, (cy - 12) * S, (kx + 14) * S, (cy + 16) * S), outline=(90, 36, 18, 70), width=int(1.6 * S))
cv.alpha_composite(sh)
finish("userinfo_toggle_on_v10", cv, 96, 64)

# ========== 7. 按钮：语音回放 292x64 + pad16 = 324x96 ==========
PAD = 16
cv = new_canvas(292 + PAD * 2, 64 + PAD * 2)
box = (PAD, PAD, PAD + 292, PAD + 64); bcx = PAD + 146; bcy = PAD + 32
panel(cv, box, 32,
      [(0, (72, 30, 36, 246)), (0.45, (42, 19, 26, 248)), (1, (24, 12, 18, 250))],
      border_stops=[(0, (255, 226, 178)), (0.48, (226, 134, 88)), (1, (132, 42, 40))], bw=2.2,
      outer_glow=((255, 62, 68), 85, 4, 0))
finish("userinfo_btn_secondary_v10", cv, 292 + PAD * 2, 64 + PAD * 2)

# ========== 8. 按钮：赠送/充值 308x64 + pad16 = 340x96 ==========
PAD = 16
cv = new_canvas(308 + PAD * 2, 64 + PAD * 2)
box = (PAD, PAD, PAD + 308, PAD + 64); bcx = PAD + 154; bcy = PAD + 32
panel(cv, box, 32,
      [(0, (255, 248, 222, 255)), (0.38, (255, 222, 154, 255)), (0.78, (240, 178, 98, 255)), (1, (204, 126, 58, 255))],
      border_stops=[(0, (255, 253, 238)), (0.5, (255, 228, 168)), (1, (150, 78, 34))], bw=2.2,
      outer_glow=((255, 172, 86), 115, 6, 0))
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
d.rounded_rectangle(((PAD + 14) * S, (PAD + 5) * S, (PAD + 308 - 14) * S, (PAD + 64 - 5) * S), int(26 * S),
                    outline=(255, 255, 244, 80), width=int(1.2 * S))
cv.alpha_composite(l)
finish("userinfo_btn_primary_v10", cv, 308 + PAD * 2, 64 + PAD * 2)

# ========== 9. 麦克风 32x40 ==========
cv = new_canvas(32, 40); cx = 16; cy = 21
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
g = (255, 214, 150, 255)
d.rounded_rectangle(((cx - 5.5) * S, (cy - 15) * S, (cx + 5.5) * S, (cy + 3) * S), int(5.5 * S), fill=g)
d.arc(((cx - 10) * S, (cy - 7) * S, (cx + 10) * S, (cy + 8) * S), start=0, end=180, fill=g, width=int(2.4 * S))
d.line([(cx * S, (cy + 8) * S), (cx * S, (cy + 13) * S)], fill=g, width=int(2.4 * S))
d.line([((cx - 6) * S, (cy + 13) * S), ((cx + 6) * S, (cy + 13) * S)], fill=g, width=int(2.4 * S))
cv.alpha_composite(l)
hl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); dh = ImageDraw.Draw(hl)
dh.rounded_rectangle(((cx - 2.8) * S, (cy - 13) * S, (cx - 0.8) * S, (cy - 1) * S), int(1 * S), fill=(255, 252, 236, 140))
cv.alpha_composite(hl)
finish("userinfo_mic_v10", cv, 32, 40)

# ========== 10. 统计内面板 622x326 + pad14 = 650x354 ==========
PAD = 14
cv = new_canvas(622 + PAD * 2, 326 + PAD * 2)
box = (PAD, PAD, PAD + 622, PAD + 326)
panel(cv, box, 24,
      [(0, (42, 20, 27, 232)), (0.5, (24, 13, 19, 234)), (1, (14, 9, 13, 236))],
      border_stops=[(0, (255, 196, 170, 235)), (0.46, (230, 96, 90, 205)), (1, (116, 24, 34, 195))], bw=2.0,
      outer_glow=((255, 54, 64), 60, 4, 0),
      glow_inside=[(311, 6, 250, (214, 38, 50), 34)])
finish("userinfo_stats_panel_v10", cv, 622 + PAD * 2, 326 + PAD * 2)

# ========== 11. 统计卡 186x102 + pad8 = 202x118 ==========
PAD = 8
cv = new_canvas(186 + PAD * 2, 102 + PAD * 2)
box = (PAD, PAD, PAD + 186, PAD + 102)
panel(cv, box, 16,
      [(0, (64, 30, 38, 238)), (0.5, (40, 20, 27, 238)), (1, (25, 14, 19, 242))],
      border_stops=[(0, (255, 220, 190, 210)), (0.5, (236, 140, 120, 170)), (1, (130, 54, 58, 160))], bw=1.5,
      outer_glow=((180, 32, 44), 40, 2, 0))
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
d.line([((PAD + 18) * S, (PAD + 3) * S), ((PAD + 168) * S, (PAD + 3) * S)], fill=(255, 226, 206, 44), width=int(1.0 * S))
cv.alpha_composite(l)
finish("userinfo_statcard_v10", cv, 186 + PAD * 2, 102 + PAD * 2)

# ========== 12. 锁定四角星 96x56 ==========
cv = new_canvas(96, 56); cx = 48; cy = 28
for dx in (-11.0, 11.0):
    glow(cv, cx + dx, cy, 24, (255, 182, 90), 40)
    star4(cv, cx + dx, cy, 9.4, (255, 226, 160), core=(255, 255, 246), alpha=248, thick=0.27)
finish("userinfo_lock_stars_v10", cv, 96, 56)

# ========== 13. 查看按钮（锁定态）360x52 + pad16 = 392x84 ==========
PAD = 16
cv = new_canvas(360 + PAD * 2, 52 + PAD * 2)
box = (PAD, PAD, PAD + 360, PAD + 52); bcx = PAD + 180; bcy = PAD + 26
panel(cv, box, 26,
      [(0, (74, 32, 38, 244)), (0.5, (44, 20, 27, 246)), (1, (26, 13, 19, 248))],
      border_stops=[(0, (255, 232, 190)), (0.5, (238, 158, 96)), (1, (146, 54, 42))], bw=2.0,
      outer_glow=((255, 64, 70), 85, 4, 0))
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
d.rounded_rectangle(((PAD + 12) * S, (PAD + 4) * S, (PAD + 348) * S, (PAD + 48) * S), int(22 * S),
                    outline=(255, 206, 150, 38), width=int(1.0 * S))
cv.alpha_composite(l)
# 冰钻位置按设计文字宽度计算
segs_text = "查看（扣除 10 钻石）"
tw = f(24).getlength(segs_text) / S
gx = bcx - tw / 2 - 15
diamond(cv, gx, bcy, 6.5, (140, 224, 248, 250), outline=(244, 252, 255, 220))
diamond(cv, gx, bcy, 3.2, (255, 252, 236, 200))
finish("userinfo_btn_view_locked_v10", cv, 360 + PAD * 2, 52 + PAD * 2)
print("view locked text width PingFF24 =", round(tw, 1), "diamond rel =", round(gx - bcx, 1))

# ========== 14. 查看按钮（已解锁态，烘焙勾+已解锁）360x52 + pad10 = 380x72 ==========
PAD = 10
cv = new_canvas(360 + PAD * 2, 52 + PAD * 2)
box = (PAD, PAD, PAD + 360, PAD + 52); bcx = PAD + 180; bcy = PAD + 26
panel(cv, box, 26,
      [(0, (52, 32, 26, 220)), (1, (24, 16, 14, 225))],
      border_stops=[(0, (255, 226, 170, 175)), (1, (150, 94, 48, 150))], bw=1.6)
l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(l)
d.line([((bcx - 52) * S, (bcy + 1) * S), ((bcx - 44) * S, (bcy + 9) * S), ((bcx - 30) * S, (bcy - 8) * S)],
       fill=(255, 224, 160, 235), width=int(2.8 * S), joint="curve")
cv.alpha_composite(l)
text(cv, (bcx + 12, bcy - 1), "已解锁", 26, anchor="mm",
     grad=[(0, (255, 252, 236)), (0.5, (255, 228, 178)), (1, (226, 172, 108))],
     shadow=((0, 1.5), (26, 6, 8, 210)), stroke=0.5, stroke_fill=(255, 236, 196))
finish("userinfo_btn_unlocked_v10", cv, 360 + PAD * 2, 52 + PAD * 2)

# ========== 15. 道具卡 普通 186x164 + pad10 = 206x184 / 热门 + pad14 = 214x192 ==========
def gift_card_asset(name, hot=False):
    PAD = 14 if hot else 10
    cv = new_canvas(186 + PAD * 2, 164 + PAD * 2)
    bx0, by0, bx1, by1 = PAD, PAD, PAD + 186, PAD + 164
    cx = PAD + 93; cy = PAD + 82
    if hot:
        panel(cv, (bx0, by0, bx1, by1), 16,
              [(0, (70, 34, 38, 242)), (0.48, (42, 21, 27, 242)), (1, (25, 14, 19, 244))],
              border_stops=[(0, (255, 252, 232, 245)), (0.5, (255, 212, 138, 230)), (1, (212, 138, 68, 220))], bw=2.2,
              outer_glow=((255, 176, 88), 90, 5, 0))
        star4(cv, bx1 - 17, by0 + 17, 6.6, (255, 240, 196), core=(255, 255, 255), alpha=235, thick=0.24)
    else:
        panel(cv, (bx0, by0, bx1, by1), 16,
              [(0, (54, 26, 34, 236)), (0.48, (34, 17, 24, 238)), (1, (20, 12, 17, 242))],
              border_stops=[(0, (255, 226, 196, 210)), (0.5, (232, 132, 112, 165)), (1, (118, 46, 52, 155))], bw=1.6,
              outer_glow=((255, 62, 70), 42, 3, 0))
    # 图标底部柔光（叠在卡面上）
    glow(cv, cx, by0 + 64, 66, (255, 170, 86) if hot else (230, 54, 58), 36 if hot else 36)
    # 价格前小冰钻（设计：卡片中心左 14px，距离卡片中心向下 55px）
    dx = cx - 14; dy = cy + 55
    diamond(cv, dx, dy, 6.2, (150, 226, 248, 250), outline=(248, 254, 255, 220))
    diamond(cv, dx, dy, 2.8, (255, 252, 238, 205))
    finish(name, cv, 186 + PAD * 2, 164 + PAD * 2)

gift_card_asset("userinfo_giftcard_v10", hot=False)
gift_card_asset("userinfo_giftcard_hot_v10", hot=True)

json.dump({"ids": IDS}, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("done", len(IDS))
