# -*- coding: utf-8 -*-
"""从大厅顶部按钮效果图切出牌局设置(齿轮)与排行榜按钮 2x 素材，写入 assets/V10/02-大厅。"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
ROOT = "/Volumes/SSD/qing"
sys.path.insert(0, os.path.join(ROOT, "design-previews/效果图V10-new/_source"))
from v10_redraw_utils import write_asset
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/02-大厅房间列表/大厅顶部按钮效果图.png")
OUT = os.path.join(ROOT, "assets/V10/02-大厅")

def make(src, name, box, body_rel, radius, out_size):
    crop = src.crop(box).convert("RGBA")
    w, h = crop.size
    bm = Image.new("L", (w, h), 0); ImageDraw.Draw(bm).rounded_rectangle(body_rel, radius=radius, fill=255)
    bm = bm.filter(ImageFilter.GaussianBlur(0.8))
    gm = Image.new("L", (w, h), 0)
    x0, y0, x1, y1 = body_rel
    ImageDraw.Draw(gm).rounded_rectangle((x0-4, y0-4, x1+3, y1+4), radius=radius+4, fill=90)
    gm = gm.filter(ImageFilter.GaussianBlur(4.0))
    crop.putalpha(Image.fromarray(np.maximum(np.array(bm), np.array(gm))))
    write_asset(OUT, name, crop.resize(out_size, Image.LANCZOS))

src = Image.open(SRC).convert("RGB")
make(src, "lobby_btn_settings_v10", (603, 123, 721, 241), (12, 14, 106, 102), 22, (180, 180))
make(src, "lobby_btn_rank_v10", (732, 126, 985, 234), (8, 9, 243, 96), 43, (422, 180))
print("done lobby top buttons")
