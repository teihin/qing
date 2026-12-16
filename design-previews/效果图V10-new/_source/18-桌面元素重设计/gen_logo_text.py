#!/usr/bin/env python3
"""Render 地九王 title text (Xingkai SC Bold) as a high-res styled RGBA layer for logo.html."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import numpy as np

FONT = '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/13b8ce423f920875b28b551f9406bf1014e0a656.asset/AssetData/Xingkai.ttc'
W, H = 1200, 400   # 4x of 300x100 viewBox
SIZE = 198         # 49.5 viewBox * 4
SPACING = 10       # 2.5 viewBox * 4
TEXT = '地九王'

font = ImageFont.truetype(FONT, SIZE, index=0)
adv = int(font.getlength('地'))
total_w = adv * len(TEXT) + SPACING * (len(TEXT) - 1)
bbox = font.getbbox(TEXT)  # (0, top, w, bottom) relative to draw origin
glyph_h = bbox[3] - bbox[1]
left = (W - total_w) // 2
top = (H - glyph_h) // 2
y = top - bbox[1]

# raw glyph mask
mask = Image.new('L', (W, H), 0)
d = ImageDraw.Draw(mask)
for i, ch in enumerate(TEXT):
    d.text((left + i * (adv + SPACING), y), ch, font=font, fill=255)

def dilate(m, r):
    return m.filter(ImageFilter.MaxFilter(2 * r + 1))

def erode(m, r):
    return m.filter(ImageFilter.MinFilter(2 * r + 1))

def colorize(m, color, alpha=1.0):
    c = Image.new('RGBA', (W, H), color + (0,))
    if len(color) == 4:
        c = Image.new('RGBA', (W, H), color)
        c.putalpha(m.point(lambda v: int(v * color[3] / 255)))
    else:
        c = Image.new('RGBA', (W, H), color + (255,))
        c.putalpha(m.point(lambda v: int(v * alpha)))
    return c

out = Image.new('RGBA', (W, H), (0, 0, 0, 0))

# 1) drop shadow
sh_mask = mask.filter(ImageFilter.GaussianBlur(6))
sh_full = Image.new('L', (W, H), 0)
sh_full.paste(sh_mask, (3, 13))
out = Image.alpha_composite(out, colorize(sh_full, (10, 2, 4), 0.62))

# 2) extrusion (dark wine 3D depth) + outline
outline = dilate(mask, 11)
extr = Image.new('L', (W, H), 0)
for k, (dx, dy, col) in enumerate([(0, 12, (26, 4, 7)), (0, 9, (34, 7, 11)), (0, 6, (46, 11, 15)), (0, 3, (64, 17, 21))]):
    layer = Image.new('L', (W, H), 0)
    layer.paste(outline, (dx, dy))
    out = Image.alpha_composite(out, colorize(layer, col, 0.96))
# dark outline
out = Image.alpha_composite(out, colorize(outline, (40, 8, 12), 1.0))

# 3) gold fill with metallic vertical gradient
stops = [
    (0.00, (255, 253, 238)),
    (0.14, (255, 243, 202)),
    (0.32, (252, 214, 138)),
    (0.48, (236, 180, 96)),
    (0.62, (206, 142, 64)),
    (0.78, (234, 178, 96)),
    (0.92, (255, 224, 158)),
    (1.00, (217, 158, 78)),
]
y0, y1 = top, top + glyph_h
grad = np.zeros((H, W, 4), dtype=np.uint8)
ys = np.clip((np.arange(H) - y0) / max(1, (y1 - y0)), 0, 1)
for ch in range(3):
    vals = np.interp(ys, [s[0] for s in stops], [s[1][ch] for s in stops])
    grad[:, :, ch] = vals[:, None]
grad[:, :, 3] = 255
gold_img = Image.fromarray(grad, 'RGBA')
gold_img.putalpha(mask)
out = Image.alpha_composite(out, gold_img)

# 4) bottom bronze shading inside glyphs
shade = np.zeros((H, W, 4), dtype=np.uint8)
ramp = np.clip((np.arange(H) - (y0 + 0.5 * glyph_h)) / (0.5 * glyph_h), 0, 1) ** 1.4 * 0.38
shade[:, :, 0] = 110; shade[:, :, 1] = 56; shade[:, :, 2] = 20
shade[:, :, 3] = (ramp[:, None] * 255 * (np.array(mask) / 255.0)).astype(np.uint8)
out = Image.alpha_composite(out, Image.fromarray(shade, 'RGBA'))

# 5) top sheen (metallic highlight) + inner top rim light
sheen = np.zeros((H, W, 4), dtype=np.uint8)
ramp2 = np.clip(1 - (np.arange(H) - y0) / (0.48 * glyph_h), 0, 1) ** 1.2
sheen[:, :, 0:3] = 255
sheen[:, :, 3] = (ramp2[:, None] * 255 * 0.50 * (np.array(mask) / 255.0)).astype(np.uint8)
out = Image.alpha_composite(out, Image.fromarray(sheen, 'RGBA'))

inner_rim = ImageChops.subtract(mask, erode(mask, 5))
clip_top = Image.new('L', (W, H), 0)
cd = ImageDraw.Draw(clip_top)
cd.rectangle([0, 0, W, y0 + int(glyph_h * 0.55)], fill=255)
rim_top = ImageChops.multiply(inner_rim, clip_top)
out = Image.alpha_composite(out, colorize(rim_top, (255, 248, 226), 0.72))
clip_bot = Image.new('L', (W, H), 0)
ImageDraw.Draw(clip_bot).rectangle([0, y0 + int(glyph_h * 0.62), W, H], fill=255)
rim_bot = ImageChops.multiply(inner_rim, clip_bot)
out = Image.alpha_composite(out, colorize(rim_bot, (122, 60, 20), 0.55))

out.save('logo_title.png')
print('saved logo_title.png', out.size, out.getbbox())