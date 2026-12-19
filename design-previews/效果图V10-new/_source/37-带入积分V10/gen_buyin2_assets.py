# -*- coding: utf-8 -*-
import os, sys, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from v10_redraw_utils import *
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "assets/V10/22-带入积分")
OLD_IDS = json.load(open(os.path.join(ROOT, "design-previews/效果图V10-new/_source/22-带入积分/buyin_ids.json"), encoding="utf-8"))["ids"]
IDS_PATH = os.path.join(HERE, "buyin2_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8")) if os.path.exists(IDS_PATH) else {}
TPL = os.path.join(ROOT, "assets/V10/07-弹窗/popup_close.png.meta")


def save(im, name):
    return write_asset(OUT, name, im, IDS, template_meta=TPL)


# ===== 1. 面板 697x788 (pad 20, 视觉 657x748) =====
PAD, AW, AH = 20, 657, 748
cv = canvas(AW + PAD * 2, AH + PAD * 2)
box = (PAD, PAD, PAD + AW, PAD + AH)
# 外发光红边
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
gd.rounded_rectangle(((PAD + 1) * S, (PAD + 1) * S, (PAD + AW - 1) * S, (PAD + AH - 1) * S), int(23 * S),
                     outline=(255, 54, 62, 175), width=int(2.0 * S))
gl = gl.filter(ImageFilter.GaussianBlur(5.5 * S))
aa = np.array(gl.getchannel("A")).astype(np.float32); ys = np.linspace(0, 1, cv.height)[:, None]
aa = aa * (0.35 + 0.65 * np.clip((ys - 0.5) / 0.35, 0, 1) ** 1.4)
gl.putalpha(Image.fromarray(np.clip(aa, 0, 255).astype(np.uint8))); cv.alpha_composite(gl)
comp_panel(cv, box, 24,
           [(0, (29, 21, 18, 255)), (0.25, (20, 15, 13, 255)), (0.6, (14, 11, 10, 255)), (1, (9, 7, 7, 255))],
           border_stops=[(0, (246, 212, 176)), (0.25, (176, 118, 90)), (0.55, (110, 58, 52)), (0.82, (160, 46, 48)), (1, (255, 76, 84))],
           bw=1.7, top_hi=False, shadow=True,
           inner_glow=[(520, 30, 260, 190, (186, 28, 38), 84), (640, 640, 300, 200, (150, 22, 32), 62),
                       (120, 690, 260, 150, (82, 14, 22), 40)])
m_rr = (PAD, PAD, PAD + AW, PAD + AH, 24)
def deco(d):
    # 右上红光楔形
    d.polygon([((PAD + 280) * S, (PAD + 0) * S), ((PAD + AW) * S, (PAD + 0) * S), ((PAD + AW) * S, (PAD + 240) * S)],
              fill=(170, 24, 34, 62))
    # 左下至右下红色斜向光带
    d.polygon([((PAD + AW - 130) * S, (PAD + AH) * S), ((PAD + AW) * S, (PAD + AH - 250) * S), ((PAD + AW) * S, (PAD + AH) * S)],
              fill=(176, 24, 36, 90))
    d.polygon([((PAD + 30) * S, (PAD + AH) * S), ((PAD + 420) * S, (PAD + AH) * S), ((PAD + 240) * S, (PAD + AH - 40) * S), ((PAD + 30) * S, (PAD + AH - 90) * S)],
              fill=(200, 30, 40, 48))
clip_layer(cv, deco, m_rr)
# 左上 / 右下 金色角标
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
x0, y0 = PAD, PAD
d.line([((x0 + 9) * S, (y0 + 50) * S), ((x0 + 9) * S, (y0 + 26) * S), ((x0 + 25) * S, (y0 + 13) * S), ((x0 + 52) * S, (y0 + 13) * S)],
       fill=(255, 220, 178, 215), width=int(2.0 * S), joint="curve")
d.line([((x0 + 22) * S, (y0 + 30) * S), ((x0 + 22) * S, (y0 + 22) * S), ((x0 + 34) * S, (y0 + 22) * S)],
       fill=(255, 210, 164, 150), width=int(1.3 * S))
x1, y1 = PAD + AW, PAD + AH
d.line([((x1 - 9) * S, (y1 - 50) * S), ((x1 - 9) * S, (y1 - 26) * S), ((x1 - 25) * S, (y1 - 13) * S), ((x1 - 52) * S, (y1 - 13) * S)],
       fill=(255, 170, 140, 200), width=int(2.0 * S), joint="curve")
d.line([((x1 - 22) * S, (y1 - 30) * S), ((x1 - 22) * S, (y1 - 22) * S), ((x1 - 34) * S, (y1 - 22) * S)],
       fill=(255, 150, 130, 140), width=int(1.3 * S))
cv.alpha_composite(lay)
save(cv, "buyin_panel_v10")

# ===== 2. 标题六边牌 370x116 (视觉 345x92) =====
W, H = 370, 116
cv = canvas(W, H)
plate = [(44, 12), (326, 12), (357, 58), (326, 104), (44, 104), (13, 58)]
gl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
ImageDraw.Draw(gl).polygon([(p[0] * S, p[1] * S) for p in plate], outline=(255, 52, 60, 160))
cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(4.5 * S)))
mask = Image.new("L", cv.size, 0); ImageDraw.Draw(mask).polygon([(p[0] * S, p[1] * S) for p in plate], fill=255)
grad = vgrad(cv.width, cv.height, [(0, (48, 30, 24, 255)), (0.4, (30, 20, 17, 255)), (0.78, (58, 16, 20, 255)), (1, (108, 22, 28, 255))])
fill_l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); fill_l.paste(grad, (0, 0), mask); cv.alpha_composite(fill_l)
bm = Image.new("L", cv.size, 0)
ImageDraw.Draw(bm).line([(p[0] * S, p[1] * S) for p in plate] + [(plate[0][0] * S, plate[0][1] * S)], fill=255, width=int(1.8 * S), joint="curve")
bl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
bl.paste(vgrad(cv.width, cv.height, [(0, (255, 236, 208)), (0.38, (212, 152, 112)), (0.72, (176, 70, 62)), (1, (255, 92, 96))]), (0, 0), bm)
cv.alpha_composite(bl)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(50 * S, 15 * S), (320 * S, 15 * S)], fill=(255, 232, 204, 70), width=int(1.0 * S))
cv.alpha_composite(lay)
text_on(cv, (185, 58), "带入积分", 40, anchor="mm",
        grad=[(0, (255, 252, 236)), (0.45, (250, 228, 186)), (0.78, (224, 180, 118)), (1, (172, 116, 62))],
        stroke=1.0, stroke_fill=(255, 228, 184, 110), shadow=((0, 2.4), (38, 10, 10, 220)))
save(cv, "buyin_title_v10")

# ===== 3. 关闭按钮 84x84 =====
cv = canvas(84, 84)
radial_glow(cv, 42, 42, 40, 40, (255, 54, 62), 75)
comp_panel(cv, (14, 14, 70, 70), 28,
           [(0, (42, 29, 24, 250)), (0.5, (28, 17, 15, 250)), (1, (15, 9, 9, 252))],
           border_stops=[(0, (255, 226, 184)), (0.45, (224, 128, 96)), (0.82, (190, 44, 48)), (1, (255, 74, 80))],
           bw=1.8, top_hi=False, shadow=False)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
cx = 42
d.line([((cx - 10) * S, (cx - 10) * S), ((cx + 10) * S, (cx + 10) * S)], fill=(255, 240, 220, 255), width=int(3.0 * S))
d.line([((cx + 10) * S, (cx - 10) * S), ((cx - 10) * S, (cx + 10) * S)], fill=(255, 240, 220, 255), width=int(3.0 * S))
for px, py in [(cx - 10, cx - 10), (cx + 10, cx + 10), (cx + 10, cx - 10), (cx - 10, cx + 10)]:
    d.ellipse(((px - 1.7) * S, (py - 1.7) * S, (px + 1.7) * S, (py + 1.7) * S), fill=(255, 240, 220, 255))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.3 * S)))
save(cv, "buyin_close_v10")

# ===== 4. 本次带入 标题行 520x44 =====
W, H = 520, 44
cv = canvas(W, H)
text_on(cv, (260, 21), "本次带入", 30, anchor="mm",
        grad=[(0, (255, 246, 224)), (0.55, (242, 214, 172)), (1, (196, 148, 94))],
        shadow=((0, 1.6), (28, 8, 8, 200)))
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
for xa, xb in [(0, 88)]:
    for i in range(30):
        t0 = i / 30.0; t1 = (i + 1) / 30.0
        al = int(35 + 175 * math.sin(t0 * math.pi) ** 0.8) if xa == 0 else 0
        d.line([((xa + (xb - xa) * t0) * S, 22 * S), ((xa + (xb - xa) * t1) * S, 22 * S)], fill=(244, 206, 166, al), width=int(1.4 * S))
        al2 = int(35 + 175 * math.sin((1 - t0) * math.pi) ** 0.8)
        d.line([((432 + 88 * t0) * S, 22 * S), ((432 + 88 * t1) * S, 22 * S)], fill=(244, 206, 166, al2), width=int(1.4 * S))
cv.alpha_composite(lay)
for cx in (103, 427):
    radial_glow(cv, cx, 22, 12, 9, (255, 170, 110), 60)
    diamond(cv, cx, 22, 4.6, (248, 220, 180, 255), outline=(255, 244, 222, 230), lw=0.9)
save(cv, "buyin_caption_v10")

# ===== 5. 金额底框 560x142 (视觉 548x130) =====
cv = canvas(560, 142)
comp_panel(cv, (6, 6, 554, 136), 18,
           [(0, (20, 15, 14, 255)), (0.35, (13, 10, 10, 255)), (0.72, (10, 8, 8, 255)), (1, (16, 10, 10, 255))],
           border_stops=[(0, (255, 226, 190, 190)), (0.4, (150, 104, 78, 150)), (0.75, (116, 54, 50, 150)), (1, (242, 66, 66, 220))],
           bw=1.3, top_hi=False, shadow=False,
           inner_glow=[(470, 112, 230, 90, (176, 28, 36), 92), (60, 20, 160, 60, (180, 150, 120), 18)])
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(28 * S, 7.5 * S), (532 * S, 7.5 * S)], fill=(255, 232, 204, 50), width=int(1.0 * S))
cv.alpha_composite(lay)
save(cv, "buyin_amount_bg_v10")

# ===== 6. 背包积分卡 562x162 (视觉 550x150) =====
cv = canvas(562, 162)
comp_panel(cv, (6, 6, 556, 156), 18,
           [(0, (22, 16, 14, 255)), (0.4, (15, 11, 10, 255)), (0.75, (11, 9, 9, 255)), (1, (15, 10, 10, 255))],
           border_stops=[(0, (255, 224, 190, 170)), (0.4, (150, 104, 80, 120)), (0.78, (116, 52, 50, 140)), (1, (232, 62, 64, 200))],
           bw=1.3, top_hi=False, shadow=False,
           inner_glow=[(480, 130, 230, 100, (160, 26, 34), 62)])
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
for i in range(40):
    t0 = i / 40.0; t1 = (i + 1) / 40.0
    al = int(46 * math.sin(t0 * math.pi) ** 0.6)
    d.line([((32 + 498 * t0) * S, 81 * S), ((32 + 498 * t1) * S, 81 * S)], fill=(255, 206, 180, al), width=int(1.0 * S))
d.line([(28 * S, 7.5 * S), (534 * S, 7.5 * S)], fill=(255, 230, 204, 44), width=int(1.0 * S))
cv.alpha_composite(lay)
save(cv, "buyin_balance_card_v10")

# ===== 7. 滑杆轨道 / 填充 / 手柄 =====
cv = canvas(504, 18)
comp_panel(cv, (0, 0, 504, 18), 9,
           [(0, (18, 13, 13, 255)), (0.5, (26, 18, 17, 255)), (1, (38, 25, 23, 255))],
           border_stops=[(0, (140, 96, 78, 160)), (0.5, (220, 170, 140, 110)), (1, (110, 52, 46, 170))],
           bw=1.0, top_hi=False, shadow=False)
save(cv, "buyin_slider_track_v10")
cv = canvas(504, 18)
comp_panel(cv, (0, 0, 504, 18), 9,
           [(0, (255, 240, 206, 255)), (0.45, (238, 194, 132, 255)), (1, (172, 116, 60, 255))],
           border_stops=[(0, (255, 248, 226, 220)), (1, (140, 88, 40, 220))],
           bw=1.0, top_hi=False, shadow=False)
save(cv, "buyin_slider_fill_v10")

cv = canvas(64, 64)
# 阴影
sh = Image.new("RGBA", cv.size, (0, 0, 0, 0))
ImageDraw.Draw(sh).ellipse((9 * S, 12 * S, 55 * S, 58 * S), fill=(0, 0, 0, 170))
cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4 * S)))
radial_glow(cv, 32, 31, 32, 32, (255, 190, 120), 55)
# 球体
Wp, Hp = cv.size
yy, xx = np.mgrid[0:Hp, 0:Wp]
r = 21.0
dd = np.sqrt((xx - 32 * S) ** 2 + (yy - 31 * S) ** 2) / (r * S)
hi = np.sqrt((xx - 27 * S) ** 2 + (yy - 24 * S) ** 2) / (r * 1.8 * S)
t = np.clip(0.28 + 0.72 * (1 - hi), 0, 1)
c0 = np.array([150, 102, 58], dtype=np.float32); c1 = np.array([255, 248, 226], dtype=np.float32)
col = c0[None, None, :] * (1 - t[..., None]) + c1[None, None, :] * t[..., None]
arr = np.zeros((Hp, Wp, 4), dtype=np.float32); arr[..., 0:3] = col; arr[..., 3] = np.clip((1.0 - dd) * r * S * 1.1, 0, 1) * 255
cv.alpha_composite(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.ellipse(((32 - r) * S, (31 - r) * S, (32 + r) * S, (31 + r) * S), outline=(255, 242, 214, 235), width=int(1.4 * S))
d.ellipse(((32 - r + 4) * S, (31 - r + 4) * S, (32 + r - 4) * S, (31 + r - 4) * S), outline=(120, 76, 40, 100), width=int(1.0 * S))
cv.alpha_composite(lay)
save(cv, "buyin_handle_v10")

# ===== 8. 文本小图 =====
def make_lbl(name, text, w=156, h=38):
    cv = canvas(w, h)
    if w == 156:
        diamond(cv, 14, h / 2, 4.4, (248, 220, 180, 255), outline=(255, 244, 222, 220), lw=0.8)
        text_on(cv, (32, h / 2), text, 27, anchor="lm",
                grad=[(0, (255, 246, 224)), (0.55, (240, 212, 170)), (1, (196, 148, 94))],
                shadow=((0, 1.5), (28, 8, 8, 190)))
    else:
        text_on(cv, (w / 2, h / 2), text, 26, anchor="mm", fill=(236, 212, 178, 255),
                shadow=((0, 1.4), (28, 8, 8, 180)))
    save(cv, name)

make_lbl("buyin_label_bringin_v10", "带入积分")
make_lbl("buyin_label_balance_v10", "背包积分")
make_lbl("buyin_label_min_v10", "最低", 52, 34)
make_lbl("buyin_label_max_v10", "最高", 52, 34)

# ===== 9. 按钮 296x96 (视觉 276x76) =====
BW, BH = 296, 96
def make_btn(name, kind):
    cv = canvas(BW, BH)
    box = (10, 10, 286, 86)
    if kind == "ok":
        gl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle(box, 38, outline=(255, 216, 140, 160), width=int(2.2 * S))
        cv.alpha_composite(gl.filter(ImageFilter.GaussianBlur(4.5 * S)))
        comp_panel(cv, box, 38,
                   [(0, (255, 244, 208, 255)), (0.4, (244, 212, 158, 255)), (0.8, (214, 166, 102, 255)), (1, (168, 118, 60, 255))],
                   border_stops=[(0, (255, 252, 232)), (0.5, (255, 232, 188)), (1, (150, 96, 44))],
                   bw=1.6, top_hi=False, shadow=False,
                   inner_glow=[(148, 24, 130, 26, (255, 255, 240), 120)])
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(36 * S, 16.5 * S), (260 * S, 16.5 * S)], fill=(255, 255, 244, 150), width=int(1.1 * S))
        cv.alpha_composite(lay)
        text_on(cv, (148, 48), "确认带入", 30, anchor="mm", fill=(62, 34, 18, 255),
                shadow=((0, 1.4), (255, 234, 196, 90)))
    else:
        comp_panel(cv, box, 38,
                   [(0, (52, 41, 35, 255)), (0.4, (34, 25, 22, 255)), (1, (18, 14, 13, 255))],
                   border_stops=[(0, (250, 224, 186)), (0.5, (182, 130, 94)), (1, (112, 64, 48))],
                   bw=1.5, top_hi=False, shadow=False,
                   inner_glow=[(148, 24, 120, 24, (160, 120, 94), 46)])
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(36 * S, 16.5 * S), (260 * S, 16.5 * S)], fill=(255, 226, 198, 60), width=int(1.1 * S))
        cv.alpha_composite(lay)
        text_on(cv, (148, 48), "取消", 30, anchor="mm",
                grad=[(0, (255, 248, 228)), (0.55, (244, 220, 182)), (1, (198, 152, 100))],
                shadow=((0, 1.8), (24, 8, 8, 210)))
    save(cv, name)

make_btn("buyin_btn_cancel_v10", "cancel")
make_btn("buyin_btn_confirm_v10", "ok")

json.dump(IDS, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("total", len(IDS))
