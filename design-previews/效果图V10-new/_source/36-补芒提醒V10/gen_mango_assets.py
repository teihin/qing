# -*- coding: utf-8 -*-
import os, sys, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from v10_redraw_utils import *
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "assets/V10/07-弹窗")
IDS_PATH = os.path.join(HERE, "mango_ids.json")
IDS = json.load(open(IDS_PATH, encoding="utf-8")) if os.path.exists(IDS_PATH) else {}
TPL = os.path.join(ROOT, "assets/V10/07-弹窗/popup_close.png.meta")


def save(im, name):
    # 画布边缘淡出，避免外发光被画布裁成硬边
    arr = np.array(im).astype(np.float32)
    h, w = arr.shape[:2]; m = 20
    ramp = np.ones(w, dtype=np.float32)
    ramp[:m] = np.linspace(0, 1, m); ramp[-m:] = np.linspace(1, 0, m)
    rampy = np.ones(h, dtype=np.float32)
    rampy[:m] = np.linspace(0, 1, m); rampy[-m:] = np.linspace(1, 0, m)
    arr[..., 3] *= ramp[None, :] * rampy[:, None]
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    return write_asset(OUT, name, im, IDS, template_meta=TPL)


def glow_outline(cv, box, radius, color, width=2.0, blur=5.0, alpha=180, weight=None):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), int(radius * S),
                                          outline=color + (alpha,), width=max(1, int(width * S)))
    lay = lay.filter(ImageFilter.GaussianBlur(blur * S))
    if weight is not None:
        a = np.array(lay.getchannel("A"), dtype=np.float32) * weight(cv.width, cv.height)
        lay.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    cv.alpha_composite(lay)


def v_weight(top=0.0, bottom=1.0, power=1.4, lo=0.5):
    def fn(w, h):
        ys = np.linspace(0, 1, h)[:, None]
        t = np.clip((ys - top) / max(1e-6, bottom - top), 0, 1)
        return np.broadcast_to(t ** power * lo, (h, w))
    return fn


def bevel_frame(cv, box, radius, stops, bw=2.2, dark_outer=True, inner_hi=True):
    x0, y0, x1, y1 = [v * S for v in box]
    w, h = int(x1 - x0), int(y1 - y0)
    rad = int(radius * S)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if dark_outer:
        ImageDraw.Draw(lay).rounded_rectangle((0, 0, w - 1, h - 1), rad + 1, outline=(34, 16, 14, 230), width=max(1, int(1.4 * S)))
    bm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), rad, outline=255, width=max(1, int(bw * S)))
    bd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd.paste(vgrad(w, h, stops), (0, 0), bm)
    lay.alpha_composite(bd)
    if inner_hi:
        inset = int((bw + 1.6) * S)
        ih = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(ih).rounded_rectangle((inset, inset, w - 1 - inset, h - 1 - inset), max(1, rad - inset),
                                            outline=(255, 224, 190, 46), width=max(1, int(0.8 * S)))
        lay.alpha_composite(ih)
    cv.alpha_composite(lay, (int(x0), int(y0)))


def bezier_pts(p0, p1, p2, p3, n=80):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def ribbon(d, pts, thickness, fill):
    up, dn = [], []
    for i, (x, y) in enumerate(pts):
        if i == 0: dx, dy = pts[1][0] - x, pts[1][1] - y
        elif i == len(pts) - 1: dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
        else: dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        th = thickness * (math.sin(i / (len(pts) - 1) * math.pi) ** 0.7)
        up.append(((x + nx * th) * S, (y + ny * th) * S))
        dn.append(((x - nx * th) * S, (y - ny * th) * S))
    d.polygon(up + dn[::-1], fill=fill)


# ================= 面板 608x404 (pad 24, 视觉 560x356) =================
PAD, AW, AH = 24, 560, 356
cv = canvas(AW + PAD * 2, AH + PAD * 2)
box = (PAD, PAD, PAD + AW, PAD + AH)
RR = 24
# 外发光：底部红橙、顶部淡金
glow_outline(cv, box, RR, (255, 46, 54), width=2.6, blur=9.0, alpha=235, weight=v_weight(0.60, 1.0, 1.5, 0.95))
glow_outline(cv, box, RR, (255, 132, 86), width=1.6, blur=4.0, alpha=210, weight=v_weight(0.72, 1.0, 1.8, 0.85))
glow_outline(cv, box, RR, (255, 206, 150), width=1.6, blur=5.0, alpha=105, weight=v_weight(0.5, 0.0, 1.6, 0.85))
# 阴影
sl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
ImageDraw.Draw(sl).rounded_rectangle(((PAD - 2) * S, (PAD + 6) * S, (PAD + AW + 2) * S, (PAD + AH + 10) * S), RR * S, fill=(0, 0, 0, 170))
cv.alpha_composite(sl.filter(ImageFilter.GaussianBlur(12 * S)))
# 面板底色
m = rrect_mask(AW * S, AH * S, (0, 0, AW * S - 1, AH * S - 1), RR * S)
base = vgrad(AW * S, AH * S, [(0, (46, 38, 32, 255)), (0.22, (29, 24, 21, 255)), (0.58, (17, 14, 13, 255)), (1, (9, 8, 8, 255))])
layer = Image.new("RGBA", (AW * S, AH * S), (0, 0, 0, 0)); layer.paste(base, (0, 0), m)
cv.alpha_composite(layer, (PAD * S, PAD * S))
# 内部光晕（裁剪到面板圆角内）
pmask = Image.new("L", cv.size, 0)
ImageDraw.Draw(pmask).rounded_rectangle((PAD * S, PAD * S, (PAD + AW) * S, (PAD + AH) * S), RR * S, fill=255)
tmp = Image.new("RGBA", cv.size, (0, 0, 0, 0))
_sv = cv; cv = tmp
radial_glow(cv, PAD + AW - 74, PAD + AH - 46, 230, 130, (168, 24, 34), 118)
radial_glow(cv, PAD + 132, PAD + 46, 210, 110, (190, 156, 122), 40)
radial_glow(cv, PAD + 330, PAD + AH - 10, 220, 70, (190, 30, 36), 72)
cv = _sv
fa = np.array(tmp.getchannel("A"), dtype=np.float32) * (np.array(pmask, dtype=np.float32) / 255.0)
tmp.putalpha(Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8)))
cv.alpha_composite(tmp)
# 红色飘带弧线（裁剪在面板内）
m_rr = (PAD, PAD, PAD + AW, PAD + AH, RR)


def deco(d):
    ribbon(d, bezier_pts((356, 380), (416, 336), (500, 322), (584, 258)), 13, (176, 24, 34, 62))
    ribbon(d, bezier_pts((408, 380), (464, 350), (528, 330), (584, 292)), 8, (206, 36, 42, 54))
    ribbon(d, bezier_pts((60, 380), (160, 356), (236, 352), (300, 380)), 17, (186, 26, 36, 42))
    ribbon(d, bezier_pts((96, 380), (170, 362), (224, 364), (270, 380)), 6, (220, 48, 48, 48))
clip_layer(cv, deco, m_rr)
# 飘带亮边
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
pts = bezier_pts((356, 380), (416, 336), (500, 322), (584, 258))
d.line([(x * S, y * S) for x, y in pts], fill=(255, 96, 86, 90), width=int(1.0 * S))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.5 * S)))
# 内框阴影 + 内高光
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.rounded_rectangle(((PAD + 4.4) * S, (PAD + 4.4) * S, (PAD + AW - 4.4) * S, (PAD + AH - 4.4) * S), int((RR - 4.4) * S),
                    outline=(0, 0, 0, 170), width=int(2.0 * S))
d.rounded_rectangle(((PAD + 6.0) * S, (PAD + 6.0) * S, (PAD + AW - 6.0) * S, (PAD + AH - 6.0) * S), int((RR - 6.0) * S),
                    outline=(255, 214, 180, 40), width=int(0.8 * S))
cv.alpha_composite(lay)
# 主金色斜角边
bevel_frame(cv, box, RR, [(0, (255, 244, 214)), (0.16, (238, 200, 154)), (0.42, (166, 108, 82)),
                          (0.68, (110, 52, 46)), (0.86, (214, 78, 66)), (1, (255, 140, 96))], bw=2.3)
# 高光热区
radial_glow(cv, PAD + 104, PAD + 2.5, 92, 26, (255, 238, 208), 150)
radial_glow(cv, PAD + 404, PAD + 2.5, 82, 24, (255, 214, 170), 90)
radial_glow(cv, PAD + 306, PAD + AH - 1.5, 150, 34, (255, 132, 96), 190)
radial_glow(cv, PAD + 430, PAD + AH - 2.0, 92, 24, (255, 84, 74), 130)
radial_glow(cv, PAD + 2.5, PAD + 72, 24, 64, (255, 208, 156), 90)
radial_glow(cv, PAD + 2.5, PAD + AH - 80, 22, 58, (255, 150, 104), 72)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(PAD + 64) * S, (PAD + 1.6) * S, (PAD + 420) * S, (PAD + 1.6) * S], fill=(255, 248, 230, 120), width=int(1.0 * S))
cv.alpha_composite(lay)
save(cv, "mango_panel_v10")

# ================= 标题六边牌 345x95 =================
W, H = 345, 95
cv = canvas(W, H)
plate = [(42, 11), (303, 11), (332, 47), (310, 84), (35, 84), (13, 47)]
# 底部红色外发光 + 顶部淡金
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.polygon([(p[0] * S, p[1] * S) for p in plate], outline=(255, 52, 60, 235))
gl = lay.filter(ImageFilter.GaussianBlur(5.5 * S))
a = np.array(gl.getchannel("A"), dtype=np.float32) * v_weight(0.5, 1.0, 1.6, 0.95)(cv.width, cv.height)
gl.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))); cv.alpha_composite(gl)
# 填充
mask = Image.new("L", cv.size, 0); ImageDraw.Draw(mask).polygon([(p[0] * S, p[1] * S) for p in plate], fill=255)
grad = vgrad(cv.width, cv.height, [(0, (86, 68, 56, 255)), (0.28, (46, 32, 27, 255)), (0.62, (30, 18, 18, 255)), (0.86, (74, 16, 22, 255)), (1, (124, 24, 30, 255))])
fill_l = Image.new("RGBA", cv.size, (0, 0, 0, 0)); fill_l.paste(grad, (0, 0), mask)
cv.alpha_composite(fill_l)
# 内部光晕（裁剪到牌面）
tmp = Image.new("RGBA", cv.size, (0, 0, 0, 0))
yy, xx = np.mgrid[0:tmp.height, 0:tmp.width]
for (cx, cy, rx, ry, col, al) in [(112, 10, 150, 44, (255, 222, 180), 85),
                                  (172, 92, 140, 36, (255, 70, 56), 150),
                                  (250, 42, 130, 50, (190, 40, 40), 46)]:
    dd = np.sqrt(((xx - cx * S) / (rx * S)) ** 2 + ((yy - cy * S) / (ry * S)) ** 2)
    aa = np.clip(1 - dd, 0, 1) ** 2.0 * al
    arr = np.zeros((tmp.height, tmp.width, 4), dtype=np.uint8)
    arr[..., 0] = col[0]; arr[..., 1] = col[1]; arr[..., 2] = col[2]
    arr[..., 3] = np.clip(aa, 0, 255).astype(np.uint8)
    tmp.alpha_composite(Image.fromarray(arr, "RGBA"))
fa = np.array(tmp.getchannel("A"), dtype=np.float32) * (np.array(mask, dtype=np.float32) / 255.0)
tmp.putalpha(Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8)))
cv.alpha_composite(tmp)
# 边框：外暗线 + 金色渐变
blay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(blay)
pts = [(p[0] * S, p[1] * S) for p in plate]
d.line(pts + [pts[0]], fill=(38, 16, 14, 235), width=int(3.6 * S), joint="curve")
cv.alpha_composite(blay)
border_m = Image.new("L", cv.size, 0); d = ImageDraw.Draw(border_m)
d.line(pts + [pts[0]], fill=255, width=int(2.2 * S), joint="curve")
bl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
bl.paste(vgrad(cv.width, cv.height, [(0, (255, 246, 220)), (0.28, (244, 204, 154)), (0.56, (176, 112, 84)), (0.8, (198, 72, 62)), (1, (255, 130, 92))]), (0, 0), border_m)
cv.alpha_composite(bl)
# 高光与红热
radial_glow(cv, 96, 13, 86, 14, (255, 244, 220), 165)
radial_glow(cv, 172, 86, 110, 16, (255, 126, 86), 205)
radial_glow(cv, 256, 86, 66, 12, (255, 76, 66), 150)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(52 * S, 13.2 * S), (294 * S, 13.2 * S)], fill=(255, 248, 232, 125), width=int(1.1 * S))
d.line([(110 * S, 82.2 * S), (244 * S, 82.2 * S)], fill=(255, 164, 120, 170), width=int(1.3 * S))
cv.alpha_composite(lay)
text_on(cv, (173, 46), "温馨提示", 43, anchor="mm",
        grad=[(0, (255, 252, 238)), (0.48, (250, 232, 194)), (1, (206, 160, 106))],
        stroke=1.15, stroke_fill=(255, 232, 186, 110), shadow=((0, 2.2), (30, 10, 10, 235)))
save(cv, "mango_title_v10")

# ================= 按钮 254x84 (视觉 234x64) =================
BW, BH = 254, 84

def gloss_band(cv, box, radius, alpha=34, top_frac=0.48):
    x0, y0, x1, y1 = box
    w = int((x1 - x0) * S); h = int((y1 - y0) * S); rad = int(radius * S)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((int(2 * S), int(2 * S), w - int(2 * S), int(h * top_frac)), rad, fill=(255, 236, 214, alpha))
    lay = lay.filter(ImageFilter.GaussianBlur(2.2 * S))
    m = rrect_mask(w, h, (0, 0, w - 1, h - 1), rad)
    a = np.array(lay.getchannel("A"), dtype=np.float32) * (np.array(m, dtype=np.float32) / 255.0)
    lay.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    cv.alpha_composite(lay, (int(x0 * S), int(y0 * S)))


def make_btn(name, kind):
    cv = canvas(BW, BH)
    box = (10, 10, 244, 74)
    RR = 32
    if kind == "ok":
        glow_outline(cv, box, RR, (255, 48, 48), width=2.6, blur=7.5, alpha=225)
        glow_outline(cv, box, RR, (255, 96, 70), width=1.8, blur=3.6, alpha=225)
        comp_panel(cv, box, RR,
                   [(0, (192, 54, 52, 255)), (0.32, (152, 32, 36, 255)), (0.68, (112, 20, 28, 255)), (1, (78, 10, 20, 255))],
                   border_stops=None, bw=0, top_hi=False, shadow=False,
                   inner_glow=[(127, 20, 96, 34, (255, 126, 100), 135), (127, 66, 110, 24, (255, 86, 70), 95), (40, 64, 70, 34, (60, 8, 14), 120)])
        gloss_band(cv, box, RR, 40, 0.46)
        bevel_frame(cv, box, RR, [(0, (255, 246, 218)), (0.3, (255, 172, 118)), (0.62, (224, 88, 66)), (0.86, (255, 108, 82)), (1, (255, 170, 120))], bw=2.1)
        radial_glow(cv, 127, 73, 86, 14, (255, 160, 110), 175)
        radial_glow(cv, 84, 13, 64, 12, (255, 240, 216), 125)
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(38 * S, 14.6 * S), (216 * S, 14.6 * S)], fill=(255, 240, 220, 120), width=int(1.1 * S))
        d.line([(74 * S, 71.2 * S), (180 * S, 71.2 * S)], fill=(255, 196, 140, 170), width=int(1.2 * S))
        cv.alpha_composite(lay)
        text_on(cv, (127, 41), "确定", 30, anchor="mm",
                grad=[(0, (255, 252, 236)), (0.5, (252, 232, 194)), (1, (220, 176, 116))],
                stroke=0.8, stroke_fill=(255, 232, 190, 100), shadow=((0, 2.0), (48, 8, 10, 220)))
    else:
        glow_outline(cv, box, RR, (255, 190, 130), width=1.6, blur=4.5, alpha=75, weight=v_weight(0.45, 1.0, 1.6, 0.85))
        comp_panel(cv, box, RR,
                   [(0, (76, 64, 56, 255)), (0.34, (44, 35, 30, 255)), (0.72, (26, 20, 18, 255)), (1, (14, 11, 11, 255))],
                   border_stops=None, bw=0, top_hi=False, shadow=False,
                   inner_glow=[(127, 18, 100, 26, (220, 186, 150), 70), (127, 68, 92, 22, (150, 100, 76), 48), (40, 64, 70, 34, (0, 0, 0), 110)])
        gloss_band(cv, box, RR, 34, 0.45)
        bevel_frame(cv, box, RR, [(0, (255, 244, 214)), (0.35, (220, 172, 124)), (0.66, (154, 100, 76)), (1, (255, 198, 136))], bw=2.0)
        radial_glow(cv, 127, 73, 80, 12, (255, 204, 150), 150)
        radial_glow(cv, 78, 13, 58, 11, (255, 240, 216), 100)
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(38 * S, 14.6 * S), (216 * S, 14.6 * S)], fill=(255, 240, 216, 92), width=int(1.0 * S))
        d.line([(84 * S, 71.2 * S), (170 * S, 71.2 * S)], fill=(255, 224, 182, 130), width=int(1.1 * S))
        cv.alpha_composite(lay)
        text_on(cv, (127, 41), "取消", 30, anchor="mm",
                grad=[(0, (255, 250, 230)), (0.55, (244, 218, 178)), (1, (196, 150, 100))],
                stroke=0.8, stroke_fill=(255, 228, 188, 80), shadow=((0, 2.0), (22, 8, 8, 210)))
    save(cv, name)

make_btn("mango_btn_cancel_v10", "cancel")
make_btn("mango_btn_ok_v10", "ok")

json.dump(IDS, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("total", len(IDS))
