#!/usr/bin/env python3
"""Render 实时战绩 title (Xingkai SC) as gold-lacquer RGBA layer, style matching 地九王 logo."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

FONT = '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/13b8ce423f920875b28b551f9406bf1014e0a656.asset/AssetData/Xingkai.ttc'
W, H = 1440, 480
SIZE = 250
SPACING = 20
TEXT = '实时战绩'
font = ImageFont.truetype(FONT, SIZE, index=0)
advs = [int(font.getlength(ch)) for ch in TEXT]
total_w = sum(advs) + SPACING * (len(TEXT) - 1)
bbox = font.getbbox(TEXT)
glyph_h = bbox[3] - bbox[1]
left = (W - total_w) // 2
top = (H - glyph_h) // 2 - 8
y = top - bbox[1]

mask = Image.new('L', (W, H), 0)
d = ImageDraw.Draw(mask)
cx = left
for i, ch in enumerate(TEXT):
    d.text((cx, y), ch, font=font, fill=255)
    cx += advs[i] + SPACING

def dilate(m, r): return m.filter(ImageFilter.MaxFilter(2 * r + 1))

def colorize(m, color, alpha=1.0):
    c = Image.new('RGBA', (W, H), color + (0,))
    c.putalpha(m.point(lambda v: int(v * alpha)))
    return c

out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
# shadow
sh = Image.new('L', (W, H), 0); sh.paste(mask.filter(ImageFilter.GaussianBlur(12)), (0, 22))
out = Image.alpha_composite(out, colorize(sh, (8, 1, 3), 0.7))
# extrusion dark wine
outline = dilate(mask, 15)
for dx, dy, col in [(0, 22, (24, 4, 7)), (0, 16, (34, 6, 10)), (0, 10, (48, 10, 14)), (0, 5, (68, 16, 20))]:
    layer = Image.new('L', (W, H), 0); layer.paste(outline, (dx, dy))
    out = Image.alpha_composite(out, colorize(layer, col, 0.96))
out = Image.alpha_composite(out, colorize(outline, (42, 8, 12), 1.0))

stops = [(0.00,(255,253,238)),(0.14,(255,243,202)),(0.32,(252,214,138)),(0.48,(236,180,96)),(0.62,(206,142,64)),(0.78,(234,178,96)),(0.92,(255,224,158)),(1.00,(217,158,78))]
y0, y1 = top, top + glyph_h
grad = np.zeros((H, W, 4), dtype=np.uint8)
ys = np.clip((np.arange(H) - y0) / max(1, (y1 - y0)), 0, 1)
for ch in range(3):
    grad[:, :, ch] = np.interp(ys, [s[0] for s in stops], [s[1][ch] for s in stops])[:, None]
grad[:, :, 3] = 255
gold = Image.fromarray(grad, 'RGBA'); gold.putalpha(mask)
out = Image.alpha_composite(out, gold)

# bottom bronze shade
shade = np.zeros((H, W, 4), dtype=np.uint8)
ramp = np.clip((np.arange(H) - (y0 + 0.5 * glyph_h)) / (0.5 * glyph_h), 0, 1) ** 1.4 * 0.36
shade[:, :, 0] = 110; shade[:, :, 1] = 56; shade[:, :, 2] = 20
shade[:, :, 3] = (ramp[:, None] * 255 * (np.array(mask) / 255.0)).astype(np.uint8)
out = Image.alpha_composite(out, Image.fromarray(shade, 'RGBA'))

# top sheen
sheen = np.zeros((H, W, 4), dtype=np.uint8)
ramp2 = np.clip(1 - (np.arange(H) - y0) / (0.46 * glyph_h), 0, 1) ** 1.2
sheen[:, :, 0:3] = 255
sheen[:, :, 3] = (ramp2[:, None] * 255 * 0.5 * (np.array(mask) / 255.0)).astype(np.uint8)
out = Image.alpha_composite(out, Image.fromarray(sheen, 'RGBA'))

# inner rim top/bottom highlight
from PIL import ImageChops
def erode(m, r): return m.filter(ImageFilter.MinFilter(2 * r + 1))
inner = ImageChops.subtract(mask, erode(mask, 6))
clip_top = Image.new('L', (W, H), 0)
ImageDraw.Draw(clip_top).rectangle([0, 0, W, y0 + int(glyph_h * 0.55)], fill=255)
out = Image.alpha_composite(out, colorize(ImageChops.multiply(inner, clip_top), (255, 248, 226), 0.72))
clip_bot = Image.new('L', (W, H), 0)
ImageDraw.Draw(clip_bot).rectangle([0, y0 + int(glyph_h * 0.62), W, H], fill=255)
out = Image.alpha_composite(out, colorize(ImageChops.multiply(inner, clip_bot), (122, 60, 20), 0.55))

out.save('title_record.png')
print('saved', out.size, out.getbbox())
