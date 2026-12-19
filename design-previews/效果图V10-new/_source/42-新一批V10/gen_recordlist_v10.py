# -*- coding: utf-8 -*-
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
from v10_batch_utils import *
import numpy as np

D = load_design("IMG_5063")
# 1) 全屏底板：抹掉动态内容（总手数/总局数值、页码）
plate = D.copy()
plate = inpaint_h(plate, (192, 412, 256, 458), src_l=176, src_r=270)
plate = inpaint_h(plate, (498, 412, 566, 458), src_l=486, src_r=582)
# 页码 1/1
plate = inpaint_h(plate, (338, 1426, 412, 1466), src_l=322, src_r=428)
IDS = {"plate": make_asset("rl_plate", plate)}

# 2) 日期页签：设计原样的选中(今日)/未选(昨日/前日)直接裁切使用；
#    其余状态用擦净的底图 + 居中文字合成。
today_sel = crop(D, (47, 483, 271, 549))
yest_off = crop(D, (281, 483, 485, 549))
bef_off = crop(D, (494, 483, 708, 549))

def clean_h_lerp(im, box, pad=8):
    """按行在 box 左右两侧干净列之间线性插值，平滑抹掉文字（保留横向/纵向渐变）。"""
    a = np.array(im).astype(np.float32)
    h, w = a.shape[:2]
    x0, y0, x1, y1 = [px(v) for v in box]
    pl, pr = px(pad), px(pad)
    for y in range(y0, y1):
        c0 = a[y, max(0, x0 - pl):x0, :3].mean(axis=0)
        c1 = a[y, x1:min(w, x1 + pr), :3].mean(axis=0)
        n = x1 - x0
        for x in range(x0, x1):
            t = (x - x0) / max(1, n - 1)
            a[y, x, :3] = np.clip(c0 * (1 - t) + c1 * t, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")

# 今日选中页签文字逻辑范围 x130..181 y502..528 → 局部 x83..134 y19..45
gold_clean = clean_h_lerp(today_sel, (76, 14, 143, 50), 8)
# 昨日未选页签文字逻辑范围 x353..404 → 局部 x72..123 y19..45
dark_clean = clean_h_lerp(yest_off, (64, 14, 133, 50), 8)

def draw_tab_text(bg, text, color, fs=28):
    im = bg.copy(); d = ImageDraw.Draw(im); f = font(fs)
    cx, cy = im.width // 2 - px(4), px(32)
    d.text((cx + px(1), cy + px(1.5)), text, font=f, fill=(0, 0, 0, 150), anchor="mm")
    d.text((cx, cy), text, font=f, fill=color, anchor="mm")
    return im

GOLD_TXT = (246, 232, 205, 255)
DARK_TXT = (58, 29, 9, 255)
# 设计原像素直接落盘
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_tab_sel_today.png"), today_sel)
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_tab_off_yest.png"), yest_off)
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_tab_off_before.png"), bef_off)
# 合成其余 3 个状态
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_tab_off_today.png"),
              draw_tab_text(dark_clean.resize(today_sel.size, Image.LANCZOS), "今日", GOLD_TXT))
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_tab_sel_yest.png"),
              draw_tab_text(gold_clean.resize(yest_off.size, Image.LANCZOS), "昨日", DARK_TXT))
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_tab_sel_before.png"),
              draw_tab_text(gold_clean.resize(bef_off.size, Image.LANCZOS), "前日", DARK_TXT))

# 3) 分页：按钮底（抹掉箭头）+ 4 个完整按钮整图 + 页码金底（纵向插值保留横向高光）
btn = crop(D, (71, 1411, 173, 1479))
btn_clean = inpaint_h(btn, (36, 20, 66, 48), src_l=24, src_r=78)
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_ghost.png"), btn_clean)
for key, bx in (("first", (71, 1411, 173, 1479)), ("prev", (179, 1411, 281, 1479)),
                ("next", (469, 1411, 571, 1479)), ("last", (577, 1411, 679, 1479))):
    IDS[key] = make_asset("rl_btn_" + key, crop(D, bx))
json.dump(IDS, open(os.path.join(os.path.dirname(__file__), "recordlist_asset_uuids.json"), "w"))

pill = crop(D, (285, 1412, 465, 1477))
pill_clean = inpaint_h_smooth(pill, (56, 16, 126, 54), 5)
overwrite_png(os.path.join(ROOT, "assets/V10/04-我的/record/rp_pill.png"), pill_clean)
print("recordlist assets done")
