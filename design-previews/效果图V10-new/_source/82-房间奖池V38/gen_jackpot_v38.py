#!/usr/bin/env python3
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = Path('/Volumes/SSD/qing')
SRC = ROOT / 'design-previews/效果图V10-new/82-房间顶部奖池V38/00-参考图.png'
OUT = ROOT / 'assets/V10/79-房间奖池V38'
PREV = ROOT / 'design-previews/效果图V10-new/82-房间顶部奖池V38'
OUT.mkdir(parents=True, exist_ok=True)

# 参考图主体（透明通道非空区域，去除四周杂点）
src = Image.open(SRC).convert('RGBA')
arr = np.array(src)
ys, xs = np.where(arr[..., 3] >= 128)
x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
bar_src = src.crop((x0, y0, x1, y1))  # 1956x377
W, H = bar_src.size
assert (W, H) == (1956, 377), (W, H)

# 7 个数字格（参考图内坐标）
CELLS = [(715, 880), (880, 1036), (1036, 1192), (1192, 1343), (1343, 1496), (1496, 1649), (1649, 1801)]
CELL_TOP, CELL_BOT = 67, 297

# 1) 干净底图：把 7 格里的数字用格子自身纵向渐变插值擦掉，保留格子边框/高光/圆角
blank = np.array(bar_src).copy()
for lx, rx in CELLS:
    xa, xb = lx + 9, rx - 9
    ya, yb = 102, 262
    top = blank[ya, xa:xb].astype(np.float32)
    bot = blank[yb, xa:xb].astype(np.float32)
    for y in range(ya + 1, yb):
        t = (y - ya) / float(yb - ya)
        blank[y, xa:xb, :3] = (top[:, :3] * (1 - t) + bot[:, :3] * t).round().astype(np.uint8)
blank_img = Image.fromarray(blank, 'RGBA')
# 2x 输出底图 744x144（显示 372x72）
bar_2x = blank_img.resize((744, 144), Image.LANCZOS)
bar_2x.save(OUT / 'ingame_jackpot_bar_v38.png')

# 2) 数字/符号图集 60x88 每格（2x），透明底只保留金色美术字
GW, GH = 60, 88
CHARS = '0123456789.,-+'
ATLAS_W = GW * len(CHARS)
ATLAS_H = GH
atlas = Image.new('RGBA', (ATLAS_W, ATLAS_H), (0, 0, 0, 0))
FONT_PATH = '/System/Library/Fonts/Helvetica.ttc'  # Helvetica Bold，贴近参考图字形
FONT = ImageFont.truetype(FONT_PATH, 200, index=1)
GRAD = [(0.00, (252, 237, 161)), (0.15, (251, 229, 143)), (0.35, (249, 214, 100)),
        (0.55, (247, 197, 57)), (0.75, (247, 181, 37)), (1.00, (248, 170, 48))]

def grad_color(t):
    t = max(0.0, min(1.0, t))
    for i in range(len(GRAD) - 1):
        t0, c0 = GRAD[i]
        t1, c1 = GRAD[i + 1]
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            return tuple(int(round(c0[j] * (1 - k) + c1[j] * k)) for j in range(3))
    return GRAD[-1][1]

def paste_center(dst, glyph, cx=30, cy=44):
    # glyph 为 RGBA 且按目标高度缩放完成
    px = int(round(cx - glyph.width / 2.0))
    py = int(round(cy - glyph.height / 2.0))
    dst.alpha_composite(glyph, (px, py))

def render_synth(ch, target_h):
    # 4x 渲染再缩小，得到抗锯齿边缘；只保留字形 alpha，颜色用参考图金色渐变
    scale = 4
    size = 200
    im = Image.new('L', (size * 2, size * 2), 0)
    ImageDraw.Draw(im).text((size // 3, size // 6), ch, font=FONT, fill=255)
    bb = im.getbbox()
    im = im.crop(bb)
    # 统一目标高度；标点/符号按原比例
    ratio = target_h / float(im.height)
    tw = max(1, int(round(im.width * ratio)))
    th = max(1, int(round(target_h)))
    mask = np.array(im.resize((tw, th), Image.LANCZOS)).astype(np.float32) / 255.0
    rgba = np.zeros((th, tw, 4), np.float32)
    for y in range(th):
        c = grad_color(y / max(1.0, th - 1.0))
        rgba[y, :, 0] = c[0]; rgba[y, :, 1] = c[1]; rgba[y, :, 2] = c[2]
    rgba[..., 3] = mask * 255.0
    return Image.fromarray(rgba.round().astype(np.uint8), 'RGBA')

def extract_ref_digit(box):
    bx0, by0, bx1, by1 = box
    reg = np.array(bar_src.crop((bx0 - 4, by0 - 4, bx1 + 4, by1 + 4))).astype(np.float32)
    r, g, b = reg[..., 0], reg[..., 1], reg[..., 2]
    a1 = np.clip((np.minimum(r, g) - 55.0) / 110.0, 0, 1)
    a2 = np.clip(((r - b) - 25.0) / 60.0, 0, 1)
    a = np.clip(a1 * a2, 0, 1)
    # 只保留最大连通区域附近（避免边框噪声）：用 bbox 收紧
    ys, xs = np.where(a > 0.1)
    if len(xs):
        reg = reg[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape
    # 预乘 alpha 缩放，避免黑边
    prem = reg.copy()
    prem[..., :3] *= a[..., None]
    alpha_img = Image.fromarray((a * 255).round().astype(np.uint8), 'L')
    return Image.fromarray(reg.round().astype(np.uint8), 'RGB'), alpha_img, w, h

# 0/1/6 直接抠参考图美术字；其余用 Helvetica Bold + 参考图金色渐变
EXTRACT = {'0': (762, 117, 844, 246), '1': (1241, 119, 1286, 243), '6': (1075, 119, 1160, 245)}
TARGET_DIGIT_H = 49  # 2x 图集内数字高度（显示约 24.3 逻辑像素）

for i, ch in enumerate(CHARS):
    canvas = Image.new('RGBA', (GW, GH), (0, 0, 0, 0))
    cell = Image.new('RGBA', (GW, GH), (0, 0, 0, 0))
    if ch in EXTRACT:
        bx0, by0, bx1, by1 = EXTRACT[ch]
        reg = np.array(bar_src.crop((bx0 - 4, by0 - 4, bx1 + 4, by1 + 4))).astype(np.float32)[..., :3]
        r, g, b = reg[..., 0], reg[..., 1], reg[..., 2]
        a = np.clip(np.clip((np.minimum(r, g) - 55.0) / 110.0, 0, 1) * np.clip(((r - b) - 25.0) / 60.0, 0, 1), 0, 1)
        ys, xs = np.where(a > 0.08)
        reg = reg[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        h, w = a.shape
        tw = max(1, int(round(w * TARGET_DIGIT_H / float(h))))
        # 预乘后缩放
        rgba = np.zeros((h, w, 4), np.float32)
        rgba[..., :3] = reg * a[..., None]
        rgba[..., 3] = a * 255.0
        pim = Image.fromarray(rgba.round().astype(np.uint8), 'RGBA').resize((tw, TARGET_DIGIT_H), Image.LANCZOS)
        pa = np.array(pim).astype(np.float32)
        alpha = np.clip(pa[..., 3:4] / 255.0, 1e-5, 1)
        pa[..., :3] = np.clip(pa[..., :3] / alpha, 0, 255)
        glyph = Image.fromarray(pa.round().astype(np.uint8), 'RGBA')
    else:
        th = TARGET_DIGIT_H
        if ch in '.,':
            th = 14
        elif ch == '-':
            th = 12
        glyph = render_synth(ch, th)
        if ch == ',':
            # 逗号下移一点
            canvas.alpha_composite(glyph, (int((GW - glyph.width) / 2), 49))
            atlas.alpha_composite(canvas, (i * GW, 0)); continue
    paste_center(cell, glyph, 30, 44)
    atlas.alpha_composite(cell, (i * GW, 0))

atlas.save(OUT / 'ingame_jackpot_digits_v38.png')

# 3) BMFont 文本：60x88 每格，lineHeight=88
lines = [
    'info face="Room Jackpot Digits V38" size=88 bold=1 italic=0 unicode=1 stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=0,0',
    'common lineHeight=88 base=88 scaleW=%d scaleH=%d pages=1 packed=0' % (ATLAS_W, ATLAS_H),
    'page id=0 file="ingame_jackpot_digits_v38.png"',
    'chars count=%d' % len(CHARS),
]
for i, ch in enumerate(CHARS):
    lines.append('char id=%d x=%d y=0 width=%d height=%d xoffset=0 yoffset=0 xadvance=%d page=0 chnl=15' % (ord(ch), i * GW, GW, GH, GW))
(OUT / 'ingame_jackpot_digits_v38.fnt').write_text('\n'.join(lines) + '\n', encoding='utf-8')

# 4) 预览：参考图 vs 生成效果（2x 744x144）+ 372x72 实机大小
def compose_preview(text='0061000'):
    out = bar_2x.copy()
    # 按目标 2x 布局：格子区域 271.2..685.8，格距 59.23；字形 60x88 经 label fontSize 43.43 缩放后 59.23x86.86
    xs = 713.0 * 744.0 / 1956.0
    pitch = (1090.0 * 744.0 / 1956.0) / 7.0
    top = 67.0 * 144.0 / 377.0 + (230.0 * 144.0 / 377.0 - 88.0 * (43.43 / 88.0) * 2.0) / 2.0
    for idx, ch in enumerate(text):
        ci = CHARS.index(ch)
        g = atlas.crop((ci * GW, 0, (ci + 1) * GW, GH))
        gw = max(1, int(round(GW * 43.43 / 88.0 * 2.0)))
        gh = max(1, int(round(GH * 43.43 / 88.0 * 2.0)))
        g = g.resize((gw, gh), Image.LANCZOS)
        out.alpha_composite(g, (int(round(xs + idx * pitch + (pitch - gw) / 2)), int(round(top))))
    return out

rendered = compose_preview('0061000')
ref2 = bar_src.resize((744, 144), Image.LANCZOS)

sheet = Image.new('RGBA', (784, 420), (16, 10, 12, 255))
d = ImageDraw.Draw(sheet)
d.text((20, 12), '参考图', fill=(255, 220, 150, 255))
sheet.alpha_composite(ref2, (20, 40))
d.text((20, 200), '新切图 + 动态数字合成（2x）', fill=(255, 220, 150, 255))
sheet.alpha_composite(rendered, (20, 228))
# 实机 1x 大小 372x72 展示
small = rendered.resize((372, 72), Image.LANCZOS)
sheet2 = Image.new('RGBA', (782, 460), (32, 10, 13, 255))
d2 = ImageDraw.Draw(sheet2)
d2.text((20, 14), '实机尺寸 372×72（牌桌顶部效果）', fill=(255, 220, 150, 255))
# 顶栏占位：左右圆形按钮示意
d2.ellipse((12, 56, 92, 136), fill=(40, 22, 18, 255), outline=(200, 150, 70, 255), width=3)
d2.rectangle((128, 76, 184, 110), fill=(45, 25, 22, 255), outline=(220, 220, 220, 255), width=2)
sheet2.alpha_composite(small, ((750 - 372) // 2, 44))
d2.ellipse((576, 56, 656, 136), fill=(40, 22, 18, 255), outline=(200, 150, 70, 255), width=3)
d2.ellipse((668, 56, 740, 128), fill=(40, 22, 18, 255), outline=(200, 150, 70, 255), width=3)
d2.text((20, 180), '其他数值预览：0123456789 / 12800 / 8888888', fill=(255, 220, 150, 255))
sheet2.alpha_composite(compose_preview('0123456').resize((372, 72), Image.LANCZOS), (189, 214))
sheet2.alpha_composite(compose_preview('8888888').resize((372, 72), Image.LANCZOS), (189, 306))
sheet.save(PREV / '01-奖池条-切图对比预览.png')
sheet2.save(PREV / '02-奖池条-实机尺寸预览.png')
# 导出干净底图供核对
blank_img.save(PREV / '03-底图无数字.png')
print('done', bar_2x.size, atlas.size)
