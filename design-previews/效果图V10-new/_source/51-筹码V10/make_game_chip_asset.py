# -*- coding: utf-8 -*-
"""将 51-筹码V10 透明底 NG POKER 筹码制作为游戏内 256×256 的 bf_chip.png 替换资源。

保留原 bf_chip.png.meta（UUID/尺寸 256×256 不变），所有引用该 SpriteFrame 的
Prefab / Scene（panelGameView、drh8.fire、coin.prefab、panelTalk）自动生效。
"""
import os
import numpy as np
from PIL import Image, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/51-筹码V10/筹码透明底-640.png")
DST = os.path.join(ROOT, "assets/V10/18-桌面元素/bf_chip.png")

SZ = 256
BODY_D = 244          # 筹码主体直径（旧 BF 实心直径约 228，约放大 7%，与 42/39 预览比例一致）
GLOW_BLUR = 4

src = Image.open(SRC).convert("RGBA")
scale = 4
big = Image.new("RGBA", (SZ * scale, SZ * scale), (0, 0, 0, 0))
chip = src.resize((BODY_D * scale, BODY_D * scale), Image.LANCZOS)
big.alpha_composite(chip, ((SZ * scale - chip.width) // 2, (SZ * scale - chip.height) // 2))

# 轻微红色外发光（预览同款，贴合 256 画布边缘做淡出避免硬切）
al = big.getchannel("A").filter(ImageFilter.GaussianBlur(GLOW_BLUR * scale))
glow = Image.new("RGBA", big.size, (255, 38, 38, 0))
glow.putalpha(al.point(lambda v: int(v * 0.55)))
layer = Image.new("RGBA", big.size, (0, 0, 0, 0))
layer.alpha_composite(glow)
layer.alpha_composite(big)
out = layer.resize((SZ, SZ), Image.LANCZOS)

arr = np.array(out)
yy, xx = np.mgrid[0:SZ, 0:SZ]
edge_dist = np.maximum(np.abs(xx - 127.5), np.abs(yy - 127.5))
fade = np.clip((127.5 - edge_dist) / 2.0, 0, 1)
arr[:, :, 3] = (arr[:, :, 3] * fade).astype(np.uint8)
Image.fromarray(arr, "RGBA").save(DST)
print("wrote", DST, Image.open(DST).size, Image.open(DST).mode)
