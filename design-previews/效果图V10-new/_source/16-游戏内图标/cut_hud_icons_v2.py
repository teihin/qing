# -*- coding: utf-8 -*-
"""从用户提供的 5 个新游戏内图标（透明底大图）切出 340x340 RGBA 覆盖资产：
menu->菜单(ConfigBT) / cards(切牌) / list->实时战绩(记录按钮) / mic(语音 SayBT) / play->牌局回顾(信息按钮)。
仅圆形徽章本体，去掉设计稿在浅底上的外部灰色投影，保持原圆环/高光/内部红反光不变。"""
import os
import numpy as np
from PIL import Image

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/16-游戏内图标/source_5icons.png")
OUT = os.path.join(ROOT, "assets/V10/16-游戏内图标")
PREVIEW = os.path.join(ROOT, "design-previews/效果图V10-new/16-游戏内图标/03-游戏内图标V2-切图预览.png")

im = Image.open(SRC).convert("RGBA")
a = np.asarray(im).astype(np.float32)
# 五个圆形徽章中心（量测自 alpha>180 的外金环最宽行与顶边）
CENTERS = [(265.0, 337.0), (674.0, 337.0), (1080.5, 336.5), (1487.5, 337.5), (1898.0, 338.0)]
NAMES = ["menu", "cards", "list", "mic", "play"]  # 对应 菜单 / 切牌 / 实时战绩(记录) / 语音 / 牌局回顾(信息)
R = 188  # 取景半边长；外金环半径≈185，圆形羽化在 184~188 收 0
SIZE = 340
SS = 4

def sstep(a_, b_, x):
    t = np.clip((x - a_) / (b_ - a_), 0, 1)
    return t * t * (3 - 2 * t)

for (cx, cy), name in zip(CENTERS, NAMES):
    half = R
    x0 = int(round(cx - half)); y0 = int(round(cy - half))
    # 超采样取景再缩放，避免边缘锯齿
    crop = im.crop((x0, y0, x0 + 2 * half, y0 + 2 * half))
    big = crop.resize((SIZE * SS, SIZE * SS), Image.LANCZOS)
    arr = np.asarray(big).astype(np.float32)
    yy, xx = np.mgrid[0:SIZE * SS, 0:SIZE * SS].astype(np.float32)
    rad = (xx - (SIZE * SS - 1) / 2) ** 2 + (yy - (SIZE * SS - 1) / 2) ** 2
    rr = np.sqrt(rad) / SS * (R / (SIZE / 2))
    mask = 1 - sstep(184.0, 187.6, rr)
    arr[..., 3] *= mask
    # 把圆外(RGB 无意义)清零，减少插值渗色
    arr[arr[..., 3] <= 0.5, :3] = 0
    out = Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA").resize((SIZE, SIZE), Image.LANCZOS)
    dst = os.path.join(OUT, "hud_icon_%s.png" % name)
    out.save(dst)
    print("saved", dst, out.size)

# 预览：深色底上 5 个 170px 图标
sheet = Image.new("RGBA", (170 * 5 + 20 * 6, 210), (20, 20, 24, 255))
for i, name in enumerate(NAMES):
    ic = Image.open(os.path.join(OUT, "hud_icon_%s.png" % name)).convert("RGBA").resize((170, 170), Image.LANCZOS)
    sheet.alpha_composite(ic, (20 + i * 190, 20))
os.makedirs(os.path.dirname(PREVIEW), exist_ok=True)
sheet.convert("RGB").save(PREVIEW)
print("preview", PREVIEW)
