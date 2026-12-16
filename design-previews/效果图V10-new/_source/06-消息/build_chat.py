# -*- coding: utf-8 -*-
"""对话聊天 V10 素版效果图（750x1624）PIL 合成。
参考 01-登录界面/02-登录界面-素版.png：深灰蓝底 + 极淡 NG/POKER 水印 + 扁平深灰控件 + 金色主按钮。
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = '/Volumes/SSD/qing'
OUT = ROOT + '/design-previews/效果图V10-new/06-消息/02-对话聊天.png'
FONT = ROOT + '/assets/font/PingFF.ttf'
F_LATIN_BLACK = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
F_LATIN = '/System/Library/Fonts/Helvetica.ttc'
W, H = 750, 1624
S = 2  # 超采样

# 素版色板（取自登录素版 CSS）
C_WHITE = (242, 243, 245)
C_TEXT_DIM = (203, 210, 218)
C_MUTED = (126, 135, 148)
C_GOLD = (217, 174, 98)
C_GOLD_HI = (235, 197, 127)
C_LABEL = (226, 192, 131)
C_BTN_TEXT = (43, 26, 5)
C_CARD_TOP = (30, 35, 44)
C_CARD_MID = (21, 25, 32)
C_CARD_BOT = (16, 19, 25)
C_CARD_BORDER = (42, 46, 54)


def font(sz):
    return ImageFont.truetype(FONT, sz * S)


def plain_text(text, size, color, tracking=0, shadow=False, bold=0):
    f = font(size)
    tmp = Image.new('L', (8, 8))
    d = ImageDraw.Draw(tmp)
    widths = [d.textlength(ch, font=f) for ch in text] if tracking else None
    tw = int(sum(widths) + tracking * S * (len(text) - 1)) + size * S if tracking else int(d.textlength(text, font=f)) + size * S
    asc, desc = f.getmetrics()
    canvas = Image.new('RGBA', (tw, asc + desc + size * S), (0, 0, 0, 0))
    dd = ImageDraw.Draw(canvas)
    x = size * S // 2
    y = size * S // 2
    if tracking:
        for ch, cw in zip(text, widths):
            dd.text((x, y), ch, font=f, fill=color + (255,), stroke_width=bold * S, stroke_fill=color + (255,))
            x += cw + tracking * S
    else:
        dd.text((x, y), text, font=f, fill=color + (255,), stroke_width=bold * S, stroke_fill=color + (255,))
    bb = canvas.getbbox()
    canvas = canvas.crop(bb)
    if not shadow:
        return canvas
    sh = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    sh.putalpha(canvas.split()[3].point(lambda v: int(v * 0.55)))
    res = Image.new('RGBA', (canvas.width, canvas.height + S), (0, 0, 0, 0))
    res.alpha_composite(sh, (0, S))
    res.alpha_composite(canvas, (0, 0))
    return res


def paste_c(canvas, img, cx, cy):
    canvas.alpha_composite(img, (int(round(cx - img.width / 2)), int(round(cy - img.height / 2))))


def draw_icon(canvas, draw_fn, cx, cy, size=44, color_top=(238, 202, 142), color_bot=(196, 148, 86), sw=4):
    """4x 掩膜绘制金色线性图标。"""
    K = 4
    n = size * K
    mask = Image.new('L', (n, n), 0)
    d = ImageDraw.Draw(mask)
    draw_fn(d, 0, 0, K, int(round(sw * K)))
    grad = np.linspace(0, 1, n).reshape(n, 1)
    rgba = np.zeros((n, n, 4), np.float32)
    for i in range(3):
        rgba[:, :, i] = color_top[i] * (1 - grad) + color_bot[i] * grad
    rgba[:, :, 3] = np.array(mask)
    ic = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), 'RGBA').resize((size * S, size * S), Image.LANCZOS)
    paste_c(canvas, ic, cx * S, cy * S)


# ================= 背景（登录素版同款） =================
yy = np.arange(H * S) / S
stops = [(0, (11, 15, 24)), (487, (8, 10, 17)), (H, (5, 6, 10))]
arr = np.zeros((H * S, 3), np.float32)
for ch in range(3):
    arr[:, ch] = np.interp(yy, [s[0] for s in stops], [s[1][ch] for s in stops])
bg = np.repeat(arr[:, None, :], W * S, axis=1)
yy2, xx2 = np.mgrid[0:H * S, 0:W * S].astype(np.float32)
yy2 /= S
xx2 /= S
# 顶部冷光 radial-gradient(70% 42% at 50% 6%, rgba(78,98,136,.16), 0)
dx = (xx2 - 375) / (0.70 * 750)
dy = (yy2 - 0.06 * 1624) / (0.42 * 1624)
t = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1) * 0.16
for i, c in enumerate((78, 98, 136)):
    bg[:, :, i] = bg[:, :, i] * (1 - t) + c * t
# 底部暖光 radial-gradient(80% 40% at 50% 86%, rgba(226,170,90,.05), 0)
dx = (xx2 - 375) / (0.80 * 750)
dy = (yy2 - 0.86 * 1624) / (0.40 * 1624)
t = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1) * 0.05
for i, c in enumerate((226, 170, 90)):
    bg[:, :, i] = bg[:, :, i] * (1 - t) + c * t
# 暗角 radial-gradient(120% 90% at 50% 42%, 0 40%, rgba(0,0,0,.55))
dx = (xx2 - 375) / (1.20 * 750)
dy = (yy2 - 0.42 * 1624) / (0.90 * 1624)
r = np.sqrt(dx * dx + dy * dy)
v = np.clip((r - 0.40) / 0.60, 0, 1) * 0.55
bg *= (1 - v[:, :, None])
canvas = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')


def watermark(text, fpath, fsize, pos, angle, alpha, index=0):
    f = ImageFont.truetype(fpath, fsize * S)
    layer = Image.new('L', (fsize * S * (len(text) + 1), int(fsize * S * 1.6)), 0)
    d = ImageDraw.Draw(layer)
    d.text((0, 0), text, font=f, fill=255, index=index)
    bb = layer.getbbox()
    layer = layer.crop(bb)
    layer = layer.rotate(angle, expand=True, resample=Image.BICUBIC)
    col = Image.new('RGBA', layer.size, (255, 255, 255, 0))
    col.putalpha(layer.point(lambda v: int(v * alpha)))
    canvas.alpha_composite(col, (int(pos[0] * S), int(pos[1] * S)))


watermark('NG', F_LATIN_BLACK, 640, (-118, -138), 11, 0.030)
watermark('POKER', F_LATIN, 300, (286, 1340), 8, 0.015, index=1)
# 细噪点
rng = np.random.default_rng(7)
noise = (rng.normal(0, 1, (H // 2, W // 2)) * 6).astype(np.int16)
narr = np.clip(128 + noise, 0, 255).astype(np.uint8)
nimg = Image.fromarray(np.stack([narr] * 3, -1), 'RGB').resize((W * S, H * S), Image.BILINEAR).convert('RGBA')
arr_c = np.array(canvas).astype(np.float32)
arr_n = np.array(nimg).astype(np.float32)
arr_c[:, :, :3] = arr_c[:, :, :3] * 0.95 + arr_n[:, :, :3] * 0.05
canvas = Image.fromarray(np.clip(arr_c, 0, 255).astype(np.uint8), 'RGBA')


# ================= 顶栏 =================
def plain_round_button(canvas, cx, cy, r):
    size = int(r * 2 * S)
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=r * S, fill=255)
    sh = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([(cx - r) * S, (cy - r + 2) * S, (cx + r) * S, (cy + r + 2) * S], fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(5 * S))
    canvas.alpha_composite(sh)
    t = np.linspace(0, 1, size).reshape(size, 1, 1)
    a = np.array(C_CARD_TOP + (245,), np.float32)
    b = np.array(C_CARD_BOT + (250,), np.float32)
    g = np.repeat(np.repeat(a * (1 - t) + b * t, size, axis=1), 1, axis=2)
    im.paste(Image.fromarray(g.astype(np.uint8), 'RGBA'), (0, 0), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r * S, outline=C_CARD_BORDER + (255,), width=int(1.5 * S))
    d.rounded_rectangle([2 * S, 2 * S, size - 2 * S, size - 2 * S], radius=(r - 2) * S, outline=(255, 255, 255, 16), width=S)
    canvas.alpha_composite(im, (int((cx - r) * S), int((cy - r) * S)))


def chevron_icon(canvas, cx, cy, size=42):
    def fn(d, ox, oy, K, sw):
        pts = [(ox + 29 * K, oy + 10 * K), (ox + 15 * K, oy + 22 * K), (ox + 29 * K, oy + 34 * K)]
        d.line(pts, fill=255, width=sw, joint='curve')
        for p in pts:
            d.ellipse([p[0] - sw / 2, p[1] - sw / 2, p[0] + sw / 2, p[1] + sw / 2], fill=255)
    draw_icon(canvas, fn, cx, cy, size=size, sw=3.6, color_top=(236, 200, 140), color_bot=(196, 150, 90))


def trash_icon(canvas, cx, cy, size=40):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.line([L(9, 13), L(35, 13)], fill=255, width=sw)
        d.line([L(16, 13), L(17, 8), L(27, 8), L(28, 13)], fill=255, width=sw)
        d.rounded_rectangle([ox + 12 * K, oy + 16 * K, ox + 32 * K, oy + 37 * K], radius=3 * K, outline=255, width=sw)
        d.line([L(18, 21), L(18, 32)], fill=255, width=sw)
        d.line([L(26, 21), L(26, 32)], fill=255, width=sw)
    draw_icon(canvas, fn, cx, cy, size=size, sw=3.2, color_top=(226, 190, 130), color_bot=(186, 142, 86))


plain_round_button(canvas, 62, 88, 42)
chevron_icon(canvas, 62, 88, 42)
plain_round_button(canvas, 688, 88, 42)
trash_icon(canvas, 688, 88, 40)

# 标题：素版白字（登录页 POKER 同款）
title = plain_text('森浓有荒 · 玩家', 44, C_WHITE, tracking=2, shadow=True, bold=1)
paste_c(canvas, title, 375 * S, 90 * S)

# 顶部提示「没有更多消息」
tip = plain_text('没有更多消息', 22, C_MUTED, tracking=2)
ty = 180
paste_c(canvas, tip, 375 * S, ty * S)
d = ImageDraw.Draw(canvas)
for sgn in (-1, 1):
    x0 = 375 + sgn * (tip.width / S / 2 + 18)
    x1 = 375 + sgn * (tip.width / S / 2 + 108)
    for i in range(50):
        t = i / 50.0
        xx = x0 + (x1 - x0) * t
        alpha = int(70 * (1 - t) ** 1.3)
        d.line([(xx * S, ty * S), ((xx + (x1 - x0) / 50) * S, ty * S)], fill=(255, 255, 255, alpha), width=S)


# ================= 底部输入面板 =================
PANEL_T = 1372
ph = H - PANEL_T
mask = Image.new('L', (W * S, ph * S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, W * S - 1, ph * S + 80 * S], radius=26 * S, fill=255)
t = np.linspace(0, 1, ph * S).reshape(ph * S, 1, 1)
a = np.array((16, 20, 28, 238), np.float32)
b = np.array((8, 10, 15, 250), np.float32)
pf = Image.fromarray(np.repeat(np.repeat(a * (1 - t) + b * t, W * S, axis=1), 1, axis=2).astype(np.uint8), 'RGBA')
pc = Image.new('RGBA', (W * S, ph * S), (0, 0, 0, 0))
pc.paste(pf, (0, 0), mask)
canvas.alpha_composite(pc, (0, PANEL_T * S))
d = ImageDraw.Draw(canvas)
for i in range(W - 48):
    xx = 24 + i
    tt = i / (W - 49)
    alpha = int(18 + 55 * math.sin(math.pi * tt) ** 0.7)
    d.line([(xx * S, PANEL_T * S), ((xx + 1) * S, PANEL_T * S)], fill=(255, 255, 255, alpha), width=S)


def plain_card(canvas, x, y, w, h, rad=16, border=True):
    """素版扁平控件底：深灰蓝三段渐变 + 细描边 + 顶部内高光。"""
    bw, bh = w * S, h * S
    im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
    mask = Image.new('L', (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=rad * S, fill=255)
    t = np.linspace(0, 1, bh).reshape(bh, 1, 1)
    a = np.array(C_CARD_TOP + (245,), np.float32)
    m = np.array(C_CARD_MID + (248,), np.float32)
    b = np.array(C_CARD_BOT + (250,), np.float32)
    t1 = np.clip(t / 0.55, 0, 1)
    t2 = np.clip((t - 0.55) / 0.45, 0, 1)
    g = np.repeat(np.repeat((a * (1 - t1) + m * t1) * (1 - t2) + b * t2, bw, axis=1), 1, axis=2)
    im.paste(Image.fromarray(g.astype(np.uint8), 'RGBA'), (0, 0), mask)
    if border:
        dd = ImageDraw.Draw(im)
        dd.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=rad * S, outline=C_CARD_BORDER + (255,), width=int(1.4 * S))
        dd.rounded_rectangle([2 * S, 2 * S, bw - 2 * S, bh - 2 * S], radius=(rad - 2) * S, outline=(255, 255, 255, 12), width=S)
    canvas.alpha_composite(im, (int(round(x * S)), int(round(y * S))))


# ---- 第一行：语音 / 输入框 / 发送 ----
ROW1_Y = 1390
mx, my, mw, mh = 28, ROW1_Y, 84, 84
plain_card(canvas, mx, my, mw, mh, 18)


def mic_icon(canvas, cx, cy, size=42):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.rounded_rectangle([ox + 16 * K, oy + 4 * K, ox + 28 * K, oy + 25 * K], radius=6 * K, outline=255, width=sw)
        d.arc([ox + 9 * K, oy + 12 * K, ox + 35 * K, oy + 30 * K], 0, 180, fill=255, width=sw)
        d.line([L(22, 30), L(22, 37)], fill=255, width=sw)
        d.line([L(14, 37), L(30, 37)], fill=255, width=sw)
    draw_icon(canvas, fn, cx, cy, size=size, sw=3.2)


mic_icon(canvas, mx + mw / 2, my + mh / 2, 42)

ix, iy, iw, ih = 124, ROW1_Y + 2, 448, 80
plain_card(canvas, ix, iy, iw, ih, 16)
ph_txt = plain_text('输入消息...', 27, C_MUTED)
paste_c(canvas, ph_txt, ix * S + 26 * S + ph_txt.width / 2, (iy + ih / 2) * S + 1 * S)

# 发送：登录页主按钮同款金色渐变 + 深棕字
sx, sy, sw_, sh_ = 584, ROW1_Y, 138, 84
bw, bh = sw_ * S, sh_ * S
sh = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
ImageDraw.Draw(sh).rounded_rectangle([sx * S, (sy + 5) * S, (sx + sw_) * S, (sy + sh_ + 5) * S], radius=16 * S, fill=(0, 0, 0, 130))
sh = sh.filter(ImageFilter.GaussianBlur(7 * S))
canvas.alpha_composite(sh)
smask = Image.new('L', (bw, bh), 0)
ImageDraw.Draw(smask).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=16 * S, fill=255)
t = np.linspace(0, 1, bh).reshape(bh, 1)
c0 = np.array((247, 212, 134), np.float32)
c1 = np.array((236, 184, 87), np.float32)
c2 = np.array((215, 154, 51), np.float32)
ga = np.where(t <= 0.42, c0 + (c1 - c0) * (t / 0.42), c1 + (c2 - c1) * np.clip((t - 0.42) / 0.58, 0, 1))
send_fill = np.repeat(np.repeat(ga[:, None, :], bw, axis=1), 1, axis=2)
send_rgba = np.concatenate([send_fill, np.full((bh, bw, 1), 255, np.float32)], axis=2).astype(np.uint8)
send_im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
send_im.paste(Image.fromarray(send_rgba, 'RGBA'), (0, 0), smask)
sd = ImageDraw.Draw(send_im)
sd.rounded_rectangle([3 * S, 3 * S, bw - 3 * S, bh - 3 * S], radius=14 * S, outline=(255, 246, 216, 150), width=S)
sd.rounded_rectangle([2 * S, 2 * S, bw - 2 * S, bh - 2 * S], radius=14 * S, outline=(160, 100, 20, 60), width=int(2 * S))
sd.line([(8 * S, 6 * S), (bw - 8 * S, 6 * S)], fill=(255, 248, 220, 190), width=S)
canvas.alpha_composite(send_im, (sx * S, sy * S))
send_txt = plain_text('发送', 31, C_BTN_TEXT, tracking=3, bold=1)
paste_c(canvas, send_txt, (sx + sw_ / 2) * S, (sy + sh_ / 2 + 1) * S)


# ---- 第二行：5 个功能按钮 ----
def icon_camera(canvas, cx, cy):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.rounded_rectangle([ox + 5 * K, oy + 13 * K, ox + 39 * K, oy + 36 * K], radius=5 * K, outline=255, width=sw)
        d.line([L(15, 13), L(18, 8), L(27, 8), L(30, 13)], fill=255, width=sw, joint='curve')
        d.ellipse([ox + 15 * K, oy + 16 * K, ox + 30 * K, oy + 31 * K], outline=255, width=sw)
        d.ellipse([ox + 33 * K, oy + 17 * K, ox + 36 * K, oy + 20 * K], fill=255)
    draw_icon(canvas, fn, cx, cy, size=44, sw=3)


def icon_image(canvas, cx, cy):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.rounded_rectangle([ox + 6 * K, oy + 8 * K, ox + 38 * K, oy + 36 * K], radius=5 * K, outline=255, width=sw)
        d.line([L(9, 30), L(18, 21), L(24, 27), L(30, 20), L(36, 26)], fill=255, width=sw, joint='curve')
        d.ellipse([ox + 25 * K, oy + 13 * K, ox + 31 * K, oy + 19 * K], outline=255, width=sw)
    draw_icon(canvas, fn, cx, cy, size=44, sw=3)


def icon_gift(canvas, cx, cy):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.line([L(7, 16), L(37, 16)], fill=255, width=sw)
        d.rounded_rectangle([ox + 9 * K, oy + 16 * K, ox + 35 * K, oy + 37 * K], radius=2 * K, outline=255, width=sw)
        d.line([L(22, 16), L(22, 37)], fill=255, width=sw)
        d.line([L(7, 16), L(11, 9), L(22, 9), L(37, 16)], fill=255, width=sw, joint='curve')
        d.arc([ox + 11 * K, oy + 4 * K, ox + 22 * K, oy + 13 * K], 270, 90, fill=255, width=sw)
        d.arc([ox + 22 * K, oy + 4 * K, ox + 33 * K, oy + 13 * K], 90, 270, fill=255, width=sw)
    draw_icon(canvas, fn, cx, cy, size=44, sw=3)


def icon_updown(canvas, cx, cy):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.ellipse([ox + 4 * K, oy + 14 * K, ox + 26 * K, oy + 36 * K], outline=255, width=sw)
        d.rectangle([ox + 11 * K, oy + 21 * K, ox + 19 * K, oy + 29 * K], outline=255, width=max(2, sw - 4))
        d.line([L(34, 9), L(34, 37)], fill=255, width=sw)
        d.line([L(29, 14), L(34, 8), L(39, 14)], fill=255, width=sw, joint='curve')
        d.line([L(29, 32), L(34, 38), L(39, 32)], fill=255, width=sw, joint='curve')
    draw_icon(canvas, fn, cx, cy, size=44, sw=3)


def icon_clear(canvas, cx, cy):
    def fn(d, ox, oy, K, sw):
        L = lambda a, b: (ox + a * K, oy + b * K)
        d.rounded_rectangle([ox + 6 * K, oy + 8 * K, ox + 38 * K, oy + 32 * K], radius=6 * K, outline=255, width=sw)
        d.line([L(16, 32), L(12, 38), L(24, 32)], fill=255, width=sw, joint='curve')
        d.line([L(16, 15), L(28, 26)], fill=255, width=sw)
        d.line([L(28, 15), L(16, 26)], fill=255, width=sw)
    draw_icon(canvas, fn, cx, cy, size=44, sw=3)


btns = [
    ('拍照上传', icon_camera),
    ('发送图片', icon_image),
    ('赠送积分', icon_gift),
    ('上下分', icon_updown),
    ('清除聊天', icon_clear),
]
BW = 90
BY = 1482
for i, (label, ifn) in enumerate(btns):
    cx = 83 + i * 146
    bx = cx - BW / 2
    plain_card(canvas, bx, BY, BW, BW, 18)
    ifn(canvas, cx, BY + BW / 2 - 1)
    lb = plain_text(label, 21, C_LABEL, tracking=1)
    paste_c(canvas, lb, cx * S, 1598 * S)

out = canvas.convert('RGB').resize((W, H), Image.LANCZOS)
out.save(OUT)
print('saved', OUT, out.size)