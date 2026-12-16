# -*- coding: utf-8 -*-
"""逃跑惩罚统计 V10 效果图（750x1624）PIL 合成。"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = '/Volumes/SSD/qing/design-previews/效果图V10-new/04-我的/06-逃跑惩罚统计.png'
QG = '/Volumes/SSD/qing/assets/V10/04-我的/quotagrant/'
FONT = '/Volumes/SSD/qing/assets/font/PingFF.ttf'
REF05 = '/Volumes/SSD/qing/design-previews/效果图V10-new/04-我的/05-额度授权记录.png'
W, H = 750, 1624

GOLD_HI = (255, 240, 200); GOLD_MID = (232, 200, 138); GOLD_LO = (186, 141, 79)
C_TEXT = (239, 225, 194); C_MUTED = (222, 196, 160); C_SUB = (190, 154, 110)
C_GREEN = (167, 231, 29)
C_LINE = (206, 162, 96)


def font(sz):
    return ImageFont.truetype(FONT, sz)


def gold_text(text, size, tracking=0, hi=GOLD_HI, mid=GOLD_MID, lo=GOLD_LO,
              outline=(46, 14, 8, 210)):
    f = font(size)
    tmp = Image.new('L', (10, 10))
    d = ImageDraw.Draw(tmp)
    widths = [d.textlength(ch, font=f) for ch in text]
    tw = int(sum(widths) + tracking * (len(text) - 1)) + size
    asc, desc = f.getmetrics()
    im = Image.new('L', (tw, asc + desc + 8), 0)
    dd = ImageDraw.Draw(im)
    x = size // 2
    for ch, cw in zip(text, widths):
        dd.text((x, 4), ch, font=f, fill=255)
        x += cw + tracking
    bb = im.getbbox()
    im = im.crop(bb)
    w, h = im.size
    grad = np.linspace(0, 1, h).reshape(h, 1)
    rgba = np.zeros((h, w, 4))
    for i in range(3):
        rgba[:, :, i] = (np.array(hi[i]) * (1 - grad) + np.array(lo[i]) * grad)
    rgba[:, :, 3] = np.array(im)
    out = Image.fromarray(rgba.astype(np.uint8), 'RGBA')
    m = im.filter(ImageFilter.MaxFilter(3))
    stroke = Image.new('RGBA', (w, h), outline)
    stroke.putalpha(m.point(lambda v: int(v * 0.85)))
    top = Image.new('L', (w, h), 0)
    top.paste(im, (0, max(1, h // 40)))
    hi_mask = Image.fromarray(np.clip(np.array(im, np.int16) - np.array(top, np.int16), 0, 255).astype(np.uint8))
    glow = Image.new('RGBA', (w, h), (255, 246, 214, 255))
    glow.putalpha(hi_mask.point(lambda v: int(v * 0.55)))
    body = Image.alpha_composite(out, glow)
    res = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    res.alpha_composite(stroke, (0, 0))
    res.alpha_composite(body, (0, 0))
    return res


def plain_text(text, size, color, shadow=(0, 0, 0, 150), tracking=0):
    f = font(size)
    tmp = Image.new('L', (10, 10))
    d = ImageDraw.Draw(tmp)
    widths = [d.textlength(ch, font=f) for ch in text] if tracking else None
    tw = int(sum(widths) + tracking * (len(text) - 1)) + size * 2 if tracking else int(d.textlength(text, font=f)) + size * 2
    asc, desc = f.getmetrics()
    canvas = Image.new('RGBA', (tw, asc + desc + size), (0, 0, 0, 0))
    dd = ImageDraw.Draw(canvas)
    x = size
    y = size // 2
    if tracking:
        for ch, cw in zip(text, widths):
            dd.text((x, y), ch, font=f, fill=color + (255,))
            x += cw + tracking
    else:
        dd.text((x, y), text, font=f, fill=color + (255,))
    bb = canvas.getbbox()
    canvas = canvas.crop(bb)
    sh = Image.new('RGBA', (canvas.width + 4, canvas.height + 4), (0, 0, 0, 0))
    sh.alpha_composite(canvas, (2, 2))
    rs = Image.new('RGBA', sh.size, shadow)
    a = sh.split()[3].point(lambda v: int(v * shadow[3] / 255))
    rs.putalpha(a)
    res = Image.new('RGBA', sh.size, (0, 0, 0, 0))
    res.alpha_composite(rs, (1, 1))
    res.alpha_composite(canvas, (2, 2))
    return res


def fit_text(text, size, max_width, color, min_size=11):
    """SHRINK 模拟：从 size 起每次缩 1px 直到宽度不超过 max_width。"""
    f = font(size)
    d = ImageDraw.Draw(Image.new('L', (4, 4)))
    while size > min_size and d.textlength(text, font=f) > max_width:
        size -= 1
        f = font(size)
    return plain_text(text, size, color)


def nine_slice(path, w, h, border=16):
    im = Image.open(path).convert('RGBA')
    sw, sh = im.size
    if (w, h) == (sw, sh):
        return im
    out = Image.new('RGBA', (w, h))
    xs_s = [(0, border), (border, sw - border), (sw - border, sw)]
    ys_s = [(0, border), (border, sh - border), (sh - border, sh)]
    xs_d = [0, border, w - border, w]
    ys_d = [0, border, h - border, h]
    for iy in range(3):
        for ix in range(3):
            piece = im.crop((xs_s[ix][0], ys_s[iy][0], xs_s[ix][1], ys_s[iy][1]))
            dw = xs_d[ix + 1] - xs_d[ix]
            dh = ys_d[iy + 1] - ys_d[iy]
            if piece.width and piece.height:
                out.paste(piece.resize((dw, dh), Image.BILINEAR), (xs_d[ix], ys_d[iy]))
    return out


def paste_c(canvas, img, cx, cy):
    canvas.alpha_composite(img, (int(round(cx - img.width / 2)), int(round(cy - img.height / 2))))


def paste_r(canvas, img, rx, cy):
    canvas.alpha_composite(img, (int(round(rx - img.width)), int(round(cy - img.height / 2))))


# ---------------- 背景 ----------------
base = np.zeros((H, W, 3), np.float32)
sampled = [(0, (34, 8, 11)), (450, (34, 8, 11)), (600, (29, 7, 10)), (800, (26, 6, 8)),
           (1100, (20, 5, 6)), (1400, (13, 2, 4)), (1624, (8, 1, 2))]
ys = [s[0] for s in sampled]
for ch in range(3):
    col = np.interp(np.arange(H), ys, [s[1][ch] for s in sampled])
    base[:, :, ch] = col[:, None]
bg = Image.fromarray(base.astype(np.uint8), 'RGB').convert('RGBA')

# 顶栏：取自 05 效果图 x=150 处的纵向剖面，保证同一色带
ref = np.array(Image.open(REF05).convert('RGB')).astype(np.float32)
top_strip = np.repeat(ref[:122, 150:151, :], W, axis=1)
topbar = Image.fromarray(top_strip.astype(np.uint8), 'RGB')
top_mask = np.ones((122, W), np.float32)
top_mask[-2:, :] = 0.35
top_mask[-4:-2, :] = 0.7
bg.paste(topbar, (0, 0), Image.fromarray((top_mask * 255).astype(np.uint8)))

# 返回圆钮（取自 05 同一位置）
back = Image.open(REF05).convert('RGBA').crop((16, 12, 116, 112))
bm = Image.new('L', back.size, 0)
ImageDraw.Draw(bm).ellipse((14, 14, 86, 86), fill=255)
bm = bm.filter(ImageFilter.GaussianBlur(4))
bg.paste(back, (16, 12), bm)

canvas = bg

# ---------------- 顶栏标题 ----------------
title = gold_text('逃跑惩罚统计', 46, tracking=3)
paste_c(canvas, title, W / 2, 60)

# ---------------- 汇总卡 ----------------
CARD_X, CARD_Y, CARD_W, CARD_H = 26, 142, 698, 96
card = Image.new('RGBA', (CARD_W, CARD_H), (0, 0, 0, 0))
cd = ImageDraw.Draw(card)
cd.rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), radius=12, fill=(62, 17, 21, 235))
# 纵向渐变叠加
gr = np.zeros((CARD_H, CARD_W, 4), np.float32)
grad = np.linspace(1, 0, CARD_H).reshape(CARD_H, 1)
gr[:, :, 0] = 74 * grad + 46 * (1 - grad)
gr[:, :, 1] = 20 * grad + 12 * (1 - grad)
gr[:, :, 2] = 24 * grad + 16 * (1 - grad)
gr[:, :, 3] = 255
gradim = Image.fromarray(gr.astype(np.uint8), 'RGBA')
mask = Image.new('L', (CARD_W, CARD_H), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), radius=12, fill=255)
card = Image.composite(gradim, card, mask)
cd = ImageDraw.Draw(card)
cd.rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), radius=12, outline=(206, 162, 96, 120), width=2)
canvas.alpha_composite(card, (CARD_X, CARD_Y))

# 左侧联盟名
union = gold_text('星辰联盟', 26, tracking=1)
paste_c(canvas, union, CARD_X + 76, CARD_Y + CARD_H / 2)
# 竖分隔
d = ImageDraw.Draw(canvas)
d.line([(CARD_X + 152, CARD_Y + 18), (CARD_X + 152, CARD_Y + CARD_H - 18)], fill=(206, 162, 96, 90), width=1)

stats = [('今日应扣', '1280 元'), ('到账', '1266 元'), ('笔数', '12 笔'), ('人数', '9 人')]
col_w = (CARD_W - 152 - 10) / 4.0
for i, (lab, val) in enumerate(stats):
    cx = CARD_X + 152 + 10 + col_w * (i + 0.5)
    lt = plain_text(lab, 18, C_SUB, shadow=(0, 0, 0, 90))
    paste_c(canvas, lt, cx, CARD_Y + 30)
    vt = gold_text(val, 28, tracking=0)
    paste_c(canvas, vt, cx, CARD_Y + 63)

# ---------------- 表头 ----------------
HX, HY, HW, HH = 26, 256, 698, 64
head_bg = Image.open(QG + 'qg_head.png').convert('RGBA')
canvas.alpha_composite(head_bg, (HX, HY))
COLS = [(0, 110), (110, 262), (262, 404), (404, 552), (552, 698)]  # 相对行左边界
heads = ['时间', '玩家', '扣款', '分盟', '牌桌']
for i, (a, b) in enumerate(COLS):
    t = gold_text(heads[i], 28, tracking=0)
    paste_c(canvas, t, HX + (a + b) / 2.0, HY + HH / 2.0 - 1)
dd = ImageDraw.Draw(canvas)
for cx in (110, 262, 404, 552):
    dd.line([(HX + cx, HY + 17), (HX + cx, HY + HH - 17)], fill=(206, 162, 96, 230), width=1)

# ---------------- 列表行 ----------------
rows = [
    ('21:38', '阿泰', '-1280', '星辰俱乐部', '', '星辰1号桌'),
    ('21:22', '老周', '-350.5', '星辰俱乐部', '待结转', '星辰2号桌'),
    ('20:55', '云姐', '-640', '云顶俱乐部', '', '云顶至尊桌'),
    ('20:31', '阿泰', '-80', '星辰俱乐部', '', '星辰3号桌'),
    ('19:48', '小鱼儿', '-1500', '云顶俱乐部', '', '云顶1号桌'),
    ('19:10', '老周', '-220', '星辰俱乐部', '', '星辰1号桌'),
    ('18:37', '云姐', '-960', '云顶俱乐部', '待结转', '云顶2号桌'),
    ('17:52', '阿泰', '-500', '星辰俱乐部', '', '星辰2号桌'),
    ('17:20', '小鱼儿', '-320', '云顶俱乐部', '', '云顶至尊桌'),
    ('16:48', '老周', '-760', '星辰俱乐部', '', '星辰1号桌'),
]
RY0 = 334
RH, RGAP = 100, 10
for idx, (tm, name, money, club, sub, room) in enumerate(rows):
    y = RY0 + idx * (RH + RGAP)
    rb = nine_slice(QG + 'qg_row.png', 698, RH, 16)
    canvas.alpha_composite(rb, (26, y))
    cy = y + RH / 2.0
    # 时间
    paste_c(canvas, plain_text(tm, 24, C_MUTED), HX + 55, cy)
    # 玩家
    paste_c(canvas, fit_text(name, 25, 150, C_TEXT), HX + 186, cy - 1)
    # 扣款（绿色，右对齐）
    mt = plain_text(money, 30, C_GREEN)
    paste_r(canvas, mt, HX + 404 - 12, cy)
    # 分盟
    if sub:
        paste_c(canvas, fit_text(club, 22, 140, C_TEXT), HX + 478, cy - 11)
        paste_c(canvas, plain_text(sub, 15, (232, 176, 110)), HX + 478, cy + 16)
    else:
        paste_c(canvas, fit_text(club, 22, 140, C_TEXT), HX + 478, cy)
    # 牌桌
    paste_c(canvas, fit_text(room, 22, 124, C_MUTED), HX + 625, cy)
    # 竖分隔
    for cx in (110, 262, 404, 552):
        dd = ImageDraw.Draw(canvas)
        dd.line([(HX + cx, y + 22), (HX + cx, y + RH - 22)], fill=(206, 162, 96, 150), width=1)

# ---------------- 分页 ----------------
PY = 1504
for name, cx in (('qg_first', 106), ('qg_prev', 218), ('qg_next', 532), ('qg_last', 644)):
    btn = Image.open(QG + 'qg_btn.png').convert('RGBA')
    canvas.alpha_composite(btn, (int(cx - 38), PY))
    arrow = Image.open(QG + name + '.png').convert('RGBA')
    paste_c(canvas, arrow, cx, PY + 38)
pill = Image.open(QG + 'qg_pill.png').convert('RGBA')
canvas.alpha_composite(pill, (int(375 - 85), PY + 6))
pt = plain_text('1/2', 30, (58, 22, 10), shadow=(0, 0, 0, 0))
paste_c(canvas, pt, 375, PY + 38)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
canvas.convert('RGB').save(OUT)
print('saved', OUT, canvas.size)