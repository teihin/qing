# -*- coding: utf-8 -*-
"""生成「我的」常用功能里迁入的俱乐部按钮圆形图标（香槟金同色系，248x248 @2x）。"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 4
OUT = 248
W = OUT * S

def make_disc():
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    cx = cy = (W - 1) / 2.0
    dx = (xx - cx) / (W / 2.0)
    dy = (yy - cy) / (W / 2.0)
    r = np.sqrt(dx * dx + dy * dy)

    # radial base: warm champagne-brown glass
    stops = [(0.0, (66, 46, 29)), (0.42, (46, 33, 22)), (0.78, (27, 20, 15)), (0.93, (18, 14, 12)), (1.0, (14, 11, 10))]
    rgb = np.zeros((W, W, 3), np.float32)
    for i in range(len(stops) - 1):
        r0, c0 = stops[i]; r1, c1 = stops[i + 1]
        m = (r >= r0) & (r <= r1)
        t = np.clip((r - r0) / max(r1 - r0, 1e-6), 0, 1)[m][:, None]
        rgb[m] = np.array(c0) * (1 - t) + np.array(c1) * t
    # top-left warm specular glow
    g = np.exp(-(((dx + 0.30) ** 2 + (dy + 0.34) ** 2) / (2 * 0.30 ** 2)))
    rgb += g[..., None] * np.array([34, 23, 11])[None, None, :]
    # subtle lower-right cool contrast
    g2 = np.exp(-(((dx - 0.42) ** 2 + (dy - 0.48) ** 2) / (2 * 0.35 ** 2)))
    rgb -= g2[..., None] * np.array([8, 6, 5])[None, None, :]

    # rings: inner ring at 0.84, outer rim bright champagne
    def ring(radius, halfw, color, strength=1.0):
        nonlocal rgb
        d = np.abs(r - radius)
        a = np.clip(1.0 - (d - halfw) / (1.6 / (W / 2.0)), 0, 1) * strength
        c = np.array(color, np.float32)
        rgb = rgb * (1 - a[..., None]) + c[None, None, :] * a[..., None]

    ring(0.842, 0.007, (176, 133, 80), 0.55)
    ring(0.962, 0.011, (232, 189, 124), 0.95)
    ring(0.978, 0.008, (247, 214, 157), 1.0)
    # outer ring shadow just inside rim
    ring(0.925, 0.020, (24, 17, 13), 0.55)

    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    # alpha hard-ish circle w/ AA
    rad_px = 0.978
    alpha = np.clip((rad_px - r) * (W / 2.0) / 1.8 + 0.5, 0, 1)
    disc = np.dstack([rgb, (alpha * 255).astype(np.uint8)])
    img = Image.fromarray(disc, 'RGBA')
    # soft outer glow
    glow = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    rm = W * 0.489
    gd.ellipse((cx - rm, cy - rm, cx + rm, cy + rm), outline=(245, 196, 120, 64), width=int(W * 0.012))
    glow = glow.filter(ImageFilter.GaussianBlur(W * 0.012))
    out = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(img)
    return out

def canvas():
    return Image.new('RGBA', (W, W), (0, 0, 0, 0))

def P(x, y):
    return (x * S, y * S)

def line(d, pts, width=6.2, color=(250, 232, 198, 255), closed=False):
    w = max(1, int(round(width * S)))
    pp = [P(*p) for p in pts]
    if closed: pp.append(pp[0])
    d.line(pp, fill=color, width=w, joint='curve')
    # round caps
    for x, y in pp:
        rr = w / 2.0
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=color)

def circle(d, c, rad, width=6.2, color=(250, 232, 198, 255), fill=None):
    cx, cy = P(*c); rr = rad * S; w = max(1, int(round(width * S)))
    if fill is not None:
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=fill)
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=color, width=w)

def arc(d, bbox, a0, a1, width=6.2, color=(250, 232, 198, 255)):
    x0, y0, x1, y1 = [v * S for v in bbox]
    w = max(1, int(round(width * S)))
    d.arc((x0, y0, x1, y1), a0, a1, fill=color, width=w)

def poly(d, pts, color=(250, 232, 198, 255)):
    d.polygon([P(*p) for p in pts], fill=color)

def draw_icon(name):
    im = canvas(); d = ImageDraw.Draw(im)
    C = (252, 236, 205, 255)
    # slight darker under-stroke for depth
    def L(pts, w=6.0, closed=False, c=C, oy=1.5, col=(60, 38, 18, 55)):
        line(d, [(x, y + oy) for x, y in pts], w, col, closed)
    def LL(pts, w=6.0, closed=False):
        L(pts, w, closed); line(d, pts, w, C, closed)
    def CC(c, rad, w=6.0, oy=1.5):
        circle(d, (c[0], c[1] + oy), rad, w, (60, 38, 18, 55)); circle(d, c, rad, w, C)
    def AA(bbox, a0, a1, w=6.0):
        arc(d, (bbox[0], bbox[1] + 1.5, bbox[2], bbox[3] + 1.5), a0, a1, w, (60, 38, 18, 55)); arc(d, bbox, a0, a1, w, C)

    if name == "member":  # 俱乐部成员：三人
        CC((124, 94), 17, 6.2)
        AA((88, 120, 160, 194), 196, 344, 6.2)
        # side people
        CC((70, 108), 12.5, 5.4); AA((44, 133, 96, 190), 194, 330, 5.4)
        CC((178, 108), 12.5, 5.4); AA((152, 133, 204, 190), 210, 346, 5.4)
    elif name == "earnings":  # 我的收益：¥ 金币
        CC((124, 124), 41, 6.2)
        LL([(107, 103), (124, 126), (141, 103)], 6.0)
        LL([(124, 126), (124, 152)], 6.0)
        LL([(107, 132), (141, 132)], 5.4)
        LL([(107, 143), (141, 143)], 5.4)
    elif name == "apply":  # 入盟申请：文档 + 勾
        LL([(95, 74), (145, 74), (160, 90), (160, 176), (90, 176), (90, 78), (95, 74)], 5.8)
        LL([(143, 74), (143, 92), (160, 92)], 5.0)
        LL([(104, 106), (140, 106)], 5.0)
        LL([(104, 122), (132, 122)], 5.0)
        LL([(104, 148), (118, 161), (144, 130)], 6.2)
    elif name == "allies":  # 盟友管理：双人
        # back person (right, smaller)
        CC((152, 106), 13, 5.4)
        AA((128, 131, 178, 192), 200, 342, 5.4)
        # front person (left)
        CC((104, 96), 17, 6.2)
        AA((68, 124, 140, 198), 196, 344, 6.2)
    elif name == "bonus":  # 联盟红利：皇冠金币
        CC((124, 124), 42, 6.2)
        LL([(101, 142), (95, 110), (111, 122), (124, 102), (137, 122), (153, 110), (147, 142)], 5.8, closed=True)
        LL([(101, 151), (147, 151)], 5.6)
    elif name == "create":  # 创建联盟：盾牌 + 加号
        LL([(124, 72), (166, 89), (166, 126), (163, 143), (153, 158), (138, 170), (124, 177),
            (110, 170), (95, 158), (85, 143), (82, 126), (82, 89), (124, 72)], 5.8)
        LL([(124, 105), (124, 147)], 6.0)
        LL([(103, 126), (145, 126)], 6.0)
    elif name == "join":  # 加入联盟：盾牌 + 进入箭头
        LL([(124, 72), (166, 89), (166, 126), (163, 143), (153, 158), (138, 170), (124, 177),
            (110, 170), (95, 158), (85, 143), (82, 126), (82, 89), (124, 72)], 5.8)
        LL([(100, 124), (146, 124)], 6.0)
        LL([(132, 108), (148, 124), (132, 140)], 6.0)
    elif name == "dissolve":  # 解散俱乐部：圆圈 X
        CC((124, 124), 41, 6.2)
        LL([(108, 108), (140, 140)], 6.2)
        LL([(140, 108), (108, 140)], 6.2)

    # warm glow under glyph
    glow = im.filter(ImageFilter.GaussianBlur(2.2 * S))
    a = np.array(glow)
    # recolor glow to warm gold
    a[..., 0] = 255; a[..., 1] = 205; a[..., 2] = 135
    a[..., 3] = (a[..., 3].astype(np.float32) * 0.45).astype(np.uint8)
    glow = Image.fromarray(a, 'RGBA')
    out = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(im)
    return out

NAMES = [("member","俱乐部成员"),("earnings","我的收益"),("apply","入盟申请"),("allies","盟友管理"),
         ("bonus","联盟红利"),("create","创建联盟"),("join","加入联盟"),("dissolve","解散俱乐部")]

def build(outdir):
    os.makedirs(outdir, exist_ok=True)
    disc = make_disc()
    paths = []
    for key, label in NAMES:
        im = Image.new('RGBA', (W, W), (0, 0, 0, 0))
        im.alpha_composite(disc)
        im.alpha_composite(draw_icon(key))
        im = im.resize((OUT, OUT), Image.LANCZOS)
        p = os.path.join(outdir, f"club_fn_{key}.png")
        im.save(p)
        paths.append((key, label, p))
    return paths

if __name__ == "__main__":
    outdir = "/tmp/club_fn_preview"
    paths = build(outdir)
    sheet = Image.new('RGBA', (248 * 4, 248 * 2), (20, 14, 12, 255))
    for i, (k, lb, p) in enumerate(paths):
        im = Image.open(p)
        sheet.alpha_composite(im, ((i % 4) * 248, (i // 4) * 248))
    sheet.save("/tmp/club_fn_sheet.png")
    print("ok", sheet.size)
