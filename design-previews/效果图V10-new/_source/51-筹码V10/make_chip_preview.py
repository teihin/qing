# -*- coding: utf-8 -*-
"""51-筹码V10：把参考图 NG POKER 筹码合成到牌桌实机截图，输出效果图（仅设计预览，未改游戏资源/Prefab）。"""
import os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/51-筹码V10")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/51-筹码V10")
os.makedirs(OUT, exist_ok=True)

# ---------- 1. 参考筹码抠圆（去白蓝云雾背景） ----------
ref = np.array(Image.open(os.path.join(SRC, "ref_chip.png")).convert("RGBA")).astype(np.float32)
cx, cy, R = 642, 559, 316          # 参考图中筹码圆心/外径（2x 实测）
H, W = ref.shape[:2]
yy, xx = np.mgrid[0:H, 0:W]
d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
alpha = np.clip((R + 2 - d) / 3, 0, 1) * 255
cut = ref.copy(); cut[:, :, 3] = alpha
chip = Image.fromarray(np.clip(cut, 0, 255).astype(np.uint8), "RGBA").crop((cx - 320, cy - 320, cx + 320, cy + 320))
chip.save(os.path.join(OUT, "筹码透明底-640.png"))

# ---------- 2. 牌桌截图：裁 750×1624，去掉用户画的绿色圆圈标注 ----------
shot = Image.open(os.path.join(SRC, "ref_game_screenshot.png")).convert("RGB")
base = np.array(shot.crop((3, 0, 753, 1624)))          # 游戏有效画面 750×1624
Bh, Bw = base.shape[:2]
a = base.astype(int); r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
lime = ((g > 150) & (g - r > 50) & (b < 90) & (r < 190)).astype(np.uint8) * 255
n, lab, stats, cent = cv2.connectedComponentsWithStats(lime)
ann_id = None
for i in range(1, n):
    x, y, w, h, area = stats[i]
    if area > 1000 and x > 400 and x < 500 and y < 1250:   # 绿色手绘圈（与底部头像绿色圆环分开）
        ann_id = i
if ann_id is not None:
    m = (lab == ann_id).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=2)
    clean = cv2.inpaint(base, m, 5, cv2.INPAINT_TELEA)
else:
    clean = base.copy()
# 绿色圈穿过“1”底托左端，镜像右端圆角修复底托形状
im = clean
mirror = im.copy(); pcx = 492
for yy0 in range(1260, 1330):
    for xx0 in range(436, 482):
        sx = 2 * pcx - xx0
        if 0 <= sx < Bw: mirror[yy0, xx0] = im[yy0, sx]
gy, gx = np.mgrid[0:im.shape[0], 0:im.shape[1]]
roi = (gx >= 436) & (gx <= 482) & (gy >= 1260) & (gy <= 1330)
dark = (mirror.sum(axis=2) < 160) | (im.sum(axis=2) < 160)
mask = (dark & roi).astype(np.uint8) * 255
ma = np.array(Image.fromarray(mask).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255.0
clean = (mirror * ma[..., None] + im * (1 - ma[..., None])).clip(0, 255).astype(np.uint8)
base_rgba = Image.fromarray(clean).convert("RGBA")
before_img = base_rgba.convert("RGB")

# ---------- 3. 用 NG POKER 筹码替换 4 处 BF 筹码（同位置，直径 44，附红色微光） ----------
def paste_chip(canvas, px, py, diam, glow=True):
    scale = 4
    size = int(round((diam + 24) * scale))
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    c = chip.resize((int(round(diam * scale)), int(round(diam * scale))), Image.LANCZOS)
    body = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    body.alpha_composite(c, ((size - c.width) // 2, (size - c.height) // 2))
    if glow:
        al = body.getchannel("A").filter(ImageFilter.GaussianBlur(5.0))
        gl = Image.new("RGBA", (size, size), (255, 38, 38, 0))
        gl.putalpha(al.point(lambda v: int(v * 0.55)))
        lay.alpha_composite(gl)
    lay.alpha_composite(body)
    lay = lay.resize((int(round(size / scale)), int(round(size / scale))), Image.LANCZOS)
    canvas.alpha_composite(lay, (int(round(px - lay.width / 2)), int(round(py - lay.height / 2))))

CHIP_CENTERS = [(478, 167), (320, 267.5), (489, 1258), (319.5, 1430.5)]
CHIP_D = 42
for px, py in CHIP_CENTERS:
    paste_chip(base_rgba, px, py, CHIP_D, True)
full = base_rgba.convert("RGB")
full.save(os.path.join(OUT, "01-牌桌筹码-实机效果图.png"))

# ---------- 4. 细节展示板（大图筹码 + 放大落位 + 替换前后） ----------
FONT_M = "/System/Library/Fonts/STHeiti Medium.ttc"
FONT_L = "/System/Library/Fonts/STHeiti Light.ttc"
def font(p, s):
    try: return ImageFont.truetype(p, s)
    except Exception: return ImageFont.load_default()

W2, H2 = 1600, 1180
gyy, gxx = np.mgrid[0:H2, 0:W2]
rad = np.sqrt(((gxx - 400) / 780.0) ** 2 + ((gyy - 600) / 700.0) ** 2)
glow_bg = np.clip(1 - rad, 0, 1) ** 1.7
grad = np.zeros((H2, W2, 4), np.uint8)
grad[:, :, 0] = (8 + glow_bg * 98).astype(np.uint8)
grad[:, :, 1] = (3 + glow_bg * 10).astype(np.uint8)
grad[:, :, 2] = (5 + glow_bg * 20).astype(np.uint8)
grad[:, :, 3] = 255
board = Image.fromarray(grad, "RGBA")
dr = ImageDraw.Draw(board)

def big_chip(canvas, cx0, cy0, diam, glow=0.72):
    scale = 2
    size = int(round((diam + 140) * scale))
    lay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    c = chip.resize((int(diam * scale), int(diam * scale)), Image.LANCZOS)
    body = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    body.alpha_composite(c, ((size - c.width) // 2, (size - c.height) // 2))
    al = body.getchannel("A").filter(ImageFilter.GaussianBlur(46))
    gl = Image.new("RGBA", (size, size), (255, 30, 30, 0))
    gl.putalpha(al.point(lambda v: int(v * glow)))
    lay.alpha_composite(gl); lay.alpha_composite(body)
    lay = lay.resize((size // scale, size // scale), Image.LANCZOS)
    canvas.alpha_composite(lay, (int(cx0 - lay.width / 2), int(cy0 - lay.height / 2)))

big_chip(board, 400, 610, 580)
dr.text((60, 62), "NG POKER", font=font(FONT_M, 68), fill=(255, 240, 228, 255))
dr.text((64, 148), "牌桌筹码 · 游戏界面效果预览", font=font(FONT_L, 31), fill=(214, 170, 168, 255))
dr.line((62, 204, 760, 204), fill=(178, 42, 46, 210), width=2)
dr.text((96, 1030), "筹码透明底 640×640  ·  参考图直出圆形裁切", font=font(FONT_L, 25), fill=(210, 152, 152, 225))

def rounded(img, radius):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius, fill=255)
    o = img.convert("RGBA"); o.putalpha(mask); return o

# 右上：顶部玩家实机落位放大
card_x, card_y, cw, ch = 835, 62, 700, 430
disp_top = rounded(full.crop((250, 115, 550, 302)).resize((cw, ch), Image.LANCZOS), 24)
board.alpha_composite(disp_top, (card_x, card_y))
dr.rounded_rectangle((card_x, card_y, card_x + cw - 1, card_y + ch - 1), 24, outline=(126, 34, 38, 255), width=2)
dr.text((card_x + 4, card_y + ch + 14), "实机落位放大 · 顶部玩家（1 / 957 筹码位）", font=font(FONT_L, 25), fill=(236, 206, 198, 245))

# 右下：替换前 / 替换后
box = 300; by = 585
bx1, bx2 = 835, 1225
crop_box = (434, 1203, 544, 1313)   # 围绕底部“1”筹码 110×110
b_img = rounded(before_img.crop(crop_box).resize((box, box), Image.LANCZOS), 22)
a_img = rounded(full.crop(crop_box).resize((box, box), Image.LANCZOS), 22)
board.alpha_composite(b_img, (bx1, by))
board.alpha_composite(a_img, (bx2, by))
dr.rounded_rectangle((bx1, by, bx1 + box - 1, by + box - 1), 22, outline=(110, 44, 48, 255), width=2)
dr.rounded_rectangle((bx2, by, bx2 + box - 1, by + box - 1), 22, outline=(200, 42, 46, 255), width=2)
dr.text((bx1 + 4, by + box + 14), "替换前：原 BF 筹码", font=font(FONT_L, 25), fill=(190, 160, 158, 240))
dr.text((bx2 + 4, by + box + 14), "替换后：NG POKER 筹码", font=font(FONT_M, 25), fill=(255, 226, 214, 250))

# 右下底部：同比例缩略（界面实际使用 42px，另列 64/88 供适配参考）
dr.text((835, 1002), "同比例缩略  42 / 64 / 88 px", font=font(FONT_L, 24), fill=(198, 160, 158, 230))
tx = 1110; cy_s = 1070
for diam in (42, 64, 88):
    paste_chip(board, tx + diam / 2, cy_s, diam, True)
    tx += diam + 46

board.convert("RGB").save(os.path.join(OUT, "02-筹码细节展示与替换对比.png"))
print("done")
