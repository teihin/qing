# -*- coding: utf-8 -*-
import os, json, sys
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *
from PIL import Image, ImageDraw, ImageFilter

def make_dialog_plate(D, crop_box, shapes, erase_boxes):
    x0, y0, x1, y1 = crop_box
    cw, ch = x1 - x0, y1 - y0
    plate = crop(D, crop_box).convert("RGBA")
    for bx, sl, sr in erase_boxes:
        plate = inpaint_h(plate, (bx[0] - x0, bx[1] - y0, bx[2] - x0, bx[3] - y0), sl - x0, sr - x0)
    sc = 4; OS = 2
    m = Image.new("L", (cw * sc, ch * sc), 0)
    dr = ImageDraw.Draw(m)
    for (a, b, c, d_, r) in shapes:
        dr.rounded_rectangle(((a - x0) * sc, (b - y0) * sc, (c - x0) * sc, (d_ - y0) * sc), radius=r * sc, fill=255)
    m = m.resize((cw * OS, ch * OS), Image.LANCZOS).filter(ImageFilter.GaussianBlur(5))
    glow = m.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.55))
    plate.putalpha(Image.composite(m, glow, m))
    return plate

# ---- 加入俱乐部 / 联盟 ----
D = load_design("IMG_5068")
plate1 = make_dialog_plate(
    D, (45, 365, 708, 1185),
    [(60, 414, 693, 1168, 32), (183, 381, 570, 471, 28)],
    [((262, 393, 490, 452), 246, 508),      # 标题字
     ((266, 520, 482, 568), 256, 492),      # 输入框提示
     ((240, 1058, 512, 1112), 160, 588)])   # 申请按钮美术字
IDS = {"join_plate": make_asset("club_join_plate", plate1), "join_w": 663, "join_h": 820,
       "join_cx": 376.5, "join_cy": 775.0}

# ---- 创建俱乐部 / 联盟 ----
D2 = load_design("IMG_5069")
plate2 = make_dialog_plate(
    D2, (35, 465, 720, 1030),
    [(49, 515, 705, 1006, 32), (187, 483, 566, 570, 28)],
    [((262, 497, 492, 560), 250, 506),      # 标题字
     ((288, 612, 460, 664), 275, 473),      # 名称标题字（保留菱形线）
     ((262, 700, 488, 746), 250, 500),      # 输入框占位
     ((150, 784, 600, 826), 136, 614),      # 费用提示
     ((292, 858, 460, 912), 186, 570),      # 确认按钮美术字
     ((258, 940, 492, 980), 244, 506)])     # 说明
IDS.update({"create_plate": make_asset("club_create_plate", plate2), "create_w": 685, "create_h": 565,
            "create_cx": 377.5, "create_cy": 747.5})
json.dump(IDS, open(os.path.join(os.path.dirname(__file__), "clubdialogs_asset_uuids.json"), "w"))
print("club dialogs done")
