# -*- coding: utf-8 -*-
import numpy as np, os
from PIL import Image, ImageFilter

SRC = "/Users/yy/Library/Application Support/Doubao/ClipboardTemp/0bbbdd48-f716-45d5-af88-1e9e20535f6f.png"
OUT = "/Volumes/SSD/qing/design-previews/效果图V10-new/23-游戏已就绪"

base = Image.open(SRC).convert("RGB")
a = np.array(base).astype(np.float32)

X0, X1 = 150, 614
Y0, Y1 = 432, 640
TOP, BOT, LFT, RGT = Y0-6, Y1+6, X0-6, X1+6

Hh, Ww = Y1-Y0, X1-X0
yy, xx = np.mgrid[0:Hh, 0:Ww].astype(np.float32)
# 四向边界距离权重（近似调和插值）
dT = yy + 1.0
dB = (Hh-1-yy) + 1.0
dL = xx + 1.0
dR = (Ww-1-xx) + 1.0
wT, wB, wL, wR = 1/dT**1.5, 1/dB**1.5, 1/dL**1.5, 1/dR**1.5
wsum = wT+wB+wL+wR

ct = a[TOP, X0:X1]      # (W,3)
cb = a[BOT, X0:X1]
cl = a[Y0:Y1, LFT][:, None, :]
cr = a[Y0:Y1, RGT][:, None, :]

res = (wT[..., None]*ct[None, :, :] + wB[..., None]*cb[None, :, :] +
       wL[..., None]*cl + wR[..., None]*cr) / wsum[..., None]
res += np.random.normal(0, 0.8, res.shape)
res = np.clip(res, 0, 255)

patch_img = Image.fromarray(res.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.4))

edge = np.minimum.reduce([xx, (Ww-1)-xx, yy, (Hh-1)-yy])
mask = np.clip(edge/9.0, 0, 1)*255
mask = Image.fromarray(mask.astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))

clean = base.copy()
clean.paste(patch_img, (X0, Y0), mask)
clean.save("/tmp/table_clean.png")

cx, cy = 385, 525
scale = 826/750.0
nw, nh = int(434*scale), int(145*scale)
for n in ["A", "B", "C"]:
    art = Image.open(os.path.join(OUT, "opt_%s@2x.png" % n)).resize((nw, nh), Image.LANCZOS)
    c = clean.copy()
    c.paste(art, (cx-nw//2, cy-nh//2), art)
    c.save(os.path.join(OUT, "01-实机-%s.png" % n))
print("ok")
