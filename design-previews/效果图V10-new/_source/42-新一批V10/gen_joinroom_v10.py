# -*- coding: utf-8 -*-
import os, json, sys
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *
from PIL import Image, ImageDraw, ImageFilter

D = load_design("IMG_5072")
# 弹窗区域 (45,415)-(708,1125)
x0, y0, x1, y1 = 45, 415, 708, 1125
cw, ch = x1 - x0, y1 - y0
plate = crop(D, (x0, y0, x1, y1)).convert("RGBA")
# 4x 超采样蒙版：圆角主体 + 顶部凸出标题牌，外缘轻微羽化保留外发光
sc = 4
OS = 2  # 输出 2x
m = Image.new("L", (cw * sc, ch * sc), 0)
dr = ImageDraw.Draw(m)
def rr(a, b, c, d_, r):
    dr.rounded_rectangle((a * sc, b * sc, c * sc, d_ * sc), radius=r * sc, fill=255)
rr(57 - x0, 477 - y0, 694 - x0, 1113 - y0, 40)
rr(199 - x0, 432 - y0, 552 - x0, 524 - y0, 28)
m = m.resize((cw * OS, ch * OS), Image.LANCZOS).filter(ImageFilter.GaussianBlur(5))
# 外发光：将蒙版外扩一圈低透明度
glow = m.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.55))
alpha = Image.composite(m, glow, m)
plate.putalpha(alpha)
IDS = {"plate": make_asset("jr_plate", plate)}
json.dump(IDS, open(os.path.join(os.path.dirname(__file__), "joinroom_asset_uuids.json"), "w"))
print("joinroom done", plate.size)
