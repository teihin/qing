# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

D = load_design("IMG_5065")
plate = D.copy()
# 抹掉档位网格（运行时按脚本克隆 4x2 档位卡）
plate = inpaint_v(plate, (48, 634, 706, 994), src_t=628, src_b=1000)
# 昵称 / ID（动态 Label 覆盖）
plate = inpaint_h(plate, (194, 462, 420, 546), src_l=430, src_r=430)
# 余额数字（原图首位 1 在 x~546，框向左扩到 536，不碰星标 x<=530）
plate = inpaint_h(plate, (536, 470, 704, 512), src_l=706, src_r=706)
plate = inpaint_h(plate, (560, 526, 704, 570), src_l=706, src_r=706)
# 角色徽章文字「群主」
plate = inpaint_h(plate, (93, 569, 153, 596), src_l=88, src_r=156)
# 底部提示文字
plate = inpaint_h(plate, (140, 1128, 610, 1172), src_l=126, src_r=624)

# 裁切 (18,308)-(736,1218) 中心 (377,763)，与节点 pos(2,49) 对齐
CROP = (18, 308, 736, 1218)
x0, y0, x1, y1 = CROP
cw, ch = x1 - x0, y1 - y0
plate = crop(plate, CROP).convert("RGBA")
sc = 4; OS = 2
m = Image.new("L", (cw * sc, ch * sc), 0)
dr = ImageDraw.Draw(m)
def rr(a, b, c, d_, r):
    dr.rounded_rectangle(((a - x0) * sc, (b - y0) * sc, (c - x0) * sc, (d_ - y0) * sc), radius=r * sc, fill=255)
rr(30, 374, 724, 1208, 38)   # 弹窗主体
rr(192, 334, 560, 412, 28)   # 顶部凸出标题牌
m = m.resize((cw * OS, ch * OS), Image.LANCZOS).filter(ImageFilter.GaussianBlur(5))
glow = m.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.55))
plate.putalpha(Image.composite(m, glow, m))
overwrite_png(os.path.join(ROOT, "assets/V10/07-弹窗/ex_panel.png"), plate)

# 档位卡：未选 / 选中（擦净卡面大钻石/小钻/数字，运行时由 Sprite + Label 动态绘制）
def clean_card_png(box):
    im = crop(D, box)
    a = np.array(im).astype(np.float32)
    orig = a.copy()
    h, w = a.shape[:2]
    # 干净竖向玻璃条带（相对卡左 22..34）逐行求均值，横向平滑填充内部，边缘羽化过渡
    sx0, sx1 = px(22), px(34)
    rowcol = a[:, sx0:sx1, :3].mean(axis=1)  # (h,3)
    x0, x1 = px(18), w - px(18)
    y0, y1 = px(14), h - px(13)
    for y in range(y0, y1):
        a[y, x0:x1, :3] = rowcol[y]
    f = px(8)
    for d in range(f):
        t = d / max(1, f - 1)
        xl, xr = x0 + d, x1 - 1 - d
        a[y0:y1, xl, :3] = orig[y0:y1, xl, :3] * (1 - t) + a[y0:y1, xl, :3] * t
        a[y0:y1, xr, :3] = orig[y0:y1, xr, :3] * (1 - t) + a[y0:y1, xr, :3] * t
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")

overwrite_png(os.path.join(ROOT, "assets/V10/07-弹窗/ex_card.png"), clean_card_png((225, 641, 379, 804)))
overwrite_png(os.path.join(ROOT, "assets/V10/07-弹窗/ex_card_sel.png"), clean_card_png((58, 640, 213, 804)))

# 大钻石：从选中卡里抠出（亮像素 alpha matte）
roi = np.array(crop(D, (92, 652, 180, 734))).astype(np.float32)
mx = roi[..., :3].max(axis=2)
a = np.clip((mx - 38) / 120.0, 0, 1)
r, g, b = roi[..., 0], roi[..., 1], roi[..., 2]
blue = np.clip(((b + g) * 0.5 - r + 18) / 55.0, 0, 1)
a = a * np.clip(blue + np.clip((mx - 180) / 60.0, 0, 1), 0, 1)
out = np.dstack([roi[..., :3], a * 255]).astype(np.uint8)
gem = Image.fromarray(out, "RGBA")
bb = gem.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
gem = gem.crop(bb)
overwrite_png(os.path.join(ROOT, "assets/V10/07-弹窗/gem_diamond.png"), gem)
print("exchange assets done", plate.size)
