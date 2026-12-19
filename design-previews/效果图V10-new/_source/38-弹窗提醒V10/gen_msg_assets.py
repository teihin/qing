# -*- coding: utf-8 -*-
import os, sys, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from v10_redraw_utils import *
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "assets/V10/07-弹窗")
IDS_PATH = os.path.join(HERE, "msg_ids.json")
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
                                            outline=(255, 224, 190, 42), width=max(1, int(0.8 * S)))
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


def clip_to(cv, mask, fn):
    tmp = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    fn(tmp)
    fa = np.array(tmp.getchannel("A"), dtype=np.float32) * (np.array(mask, dtype=np.float32) / 255.0)
    tmp.putalpha(Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8)))
    cv.alpha_composite(tmp)


# ================= 面板 638x430 (pad 24, 视觉 590x382) =================
PAD, AW, AH = 24, 590, 382
cv = canvas(AW + PAD * 2, AH + PAD * 2)
box = (PAD, PAD, PAD + AW, PAD + AH)
RR = 24
# 外发光
glow_outline(cv, box, RR, (255, 46, 54), width=2.6, blur=9.0, alpha=230, weight=v_weight(0.62, 1.0, 1.5, 0.95))
glow_outline(cv, box, RR, (255, 132, 86), width=1.6, blur=4.2, alpha=205, weight=v_weight(0.74, 1.0, 1.8, 0.85))
glow_outline(cv, box, RR, (255, 206, 150), width=1.6, blur=5.0, alpha=100, weight=v_weight(0.45, 0.0, 1.6, 0.85))
# 阴影
sl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
ImageDraw.Draw(sl).rounded_rectangle(((PAD - 2) * S, (PAD + 6) * S, (PAD + AW + 2) * S, (PAD + AH + 10) * S), RR * S, fill=(0, 0, 0, 170))
cv.alpha_composite(sl.filter(ImageFilter.GaussianBlur(12 * S)))
# 底色
pmask = Image.new("L", cv.size, 0)
ImageDraw.Draw(pmask).rounded_rectangle((PAD * S, PAD * S, (PAD + AW) * S, (PAD + AH) * S), RR * S, fill=255)
m = rrect_mask(AW * S, AH * S, (0, 0, AW * S - 1, AH * S - 1), RR * S)
base = vgrad(AW * S, AH * S, [(0, (42, 36, 32, 255)), (0.2, (27, 23, 20, 255)), (0.56, (16, 14, 12, 255)), (1, (8, 7, 7, 255))])
layer = Image.new("RGBA", (AW * S, AH * S), (0, 0, 0, 0)); layer.paste(base, (0, 0), m)
cv.alpha_composite(layer, (PAD * S, PAD * S))
# 柔和内部光晕（不再用生硬三角）
def glows(tmp):
    _sv = cv
    class T: pass
    # 直接复制 radial_glow 计算到 tmp
    yy, xx = np.mgrid[0:tmp.height, 0:tmp.width]
    for (cx, cy, rx, ry, col, al) in [
        (PAD + 120, PAD + 30, 260, 130, (178, 158, 138), 18),
        (PAD + AW - 90, PAD + AH - 60, 260, 170, (168, 24, 34), 110),
        (PAD + 360, PAD + AH - 6, 240, 76, (186, 30, 36), 62),
        (PAD + 70, PAD + AH - 6, 120, 40, (170, 30, 36), 36),
    ]:
        dd = np.sqrt(((xx - cx * S) / (rx * S)) ** 2 + ((yy - cy * S) / (ry * S)) ** 2)
        aa = np.clip(1 - dd, 0, 1) ** 2.0 * al
        arr = np.zeros((tmp.height, tmp.width, 4), dtype=np.uint8)
        arr[..., 0] = col[0]; arr[..., 1] = col[1]; arr[..., 2] = col[2]
        arr[..., 3] = np.clip(aa, 0, 255).astype(np.uint8)
        tmp.alpha_composite(Image.fromarray(arr, "RGBA"))
clip_to(cv, pmask, glows)
# 红色飘带
m_rr = (PAD, PAD, PAD + AW, PAD + AH, RR)
c1 = bezier_pts((PAD + AW, PAD + 142), (PAD + 552, PAD + 238), (PAD + 468, PAD + 326), (PAD + 336, PAD + AH))
c2 = bezier_pts((PAD + AW, PAD + 286), (PAD + 536, PAD + 330), (PAD + 458, PAD + 362), (PAD + 388, PAD + AH))
c3 = bezier_pts((PAD + 46, PAD + AH), (PAD + 150, PAD + 360), (PAD + 228, PAD + 357), (PAD + 300, PAD + AH))
def deco(d):
    ribbon(d, c1, 12, (176, 24, 34, 52))
    ribbon(d, c2, 7, (208, 38, 44, 40))
    ribbon(d, c3, 12, (186, 26, 36, 36))
clip_layer(cv, deco, m_rr)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(x * S, y * S) for x, y in c1], fill=(255, 100, 88, 64), width=int(0.9 * S))
d.line([(x * S, y * S) for x, y in c2], fill=(255, 120, 100, 46), width=int(0.8 * S))
cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.45 * S)))
# 内框阴影 + 内高光
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.rounded_rectangle(((PAD + 4.4) * S, (PAD + 4.4) * S, (PAD + AW - 4.4) * S, (PAD + AH - 4.4) * S), int((RR - 4.4) * S),
                    outline=(0, 0, 0, 170), width=int(2.0 * S))
d.rounded_rectangle(((PAD + 6.0) * S, (PAD + 6.0) * S, (PAD + AW - 6.0) * S, (PAD + AH - 6.0) * S), int((RR - 6.0) * S),
                    outline=(255, 214, 180, 38), width=int(0.8 * S))
cv.alpha_composite(lay)
# 四角括号
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
ins = 21
top_ins, bot_ins = 14, 20
for sx, x in [(1, PAD + ins), (-1, PAD + AW - ins)]:
    y = PAD + top_ins
    d.line([((x - sx * 22) * S, y * S), (x * S, y * S), (x * S, (y + 20) * S)], fill=(248, 228, 194, 215), width=int(1.6 * S), joint="curve")
    y = PAD + AH - bot_ins - 14
    d.line([((x - sx * 22) * S, (y + 14) * S), (x * S, (y + 14) * S), (x * S, y * S)], fill=(244, 214, 184, 215), width=int(1.6 * S), joint="curve")
cv.alpha_composite(lay)
# 主斜角边
bevel_frame(cv, box, RR, [(0, (255, 244, 214)), (0.16, (240, 202, 156)), (0.42, (166, 108, 82)),
                          (0.68, (110, 52, 46)), (0.86, (214, 78, 66)), (1, (255, 140, 96))], bw=2.3)
radial_glow(cv, PAD + 110, PAD + 2.5, 96, 24, (255, 238, 208), 120)
radial_glow(cv, PAD + 420, PAD + 2.5, 82, 24, (255, 214, 170), 80)
radial_glow(cv, PAD + 320, PAD + AH - 1.5, 150, 34, (255, 132, 96), 190)
radial_glow(cv, PAD + 450, PAD + AH - 2.0, 92, 24, (255, 84, 74), 120)
radial_glow(cv, PAD + 2.5, PAD + 76, 24, 66, (255, 208, 156), 88)
lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
d.line([(PAD + 64) * S, (PAD + 1.6) * S, (PAD + 420) * S, (PAD + 1.6) * S], fill=(255, 248, 230, 120), width=int(1.0 * S))
cv.alpha_composite(lay)
save(cv, "popup_msg_panel_v10")

# ================= 按钮 256x92 (视觉 236x72) =================
BW, BH = 256, 92
RR = 36

def gloss_band(cv, box, radius, alpha=34, top_frac=0.46):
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
    box = (10, 10, 246, 82)
    if kind == "ok":
        glow_outline(cv, box, RR, (255, 48, 48), width=2.2, blur=6.5, alpha=170, weight=v_weight(0.35, 1.0, 1.4, 0.9))
        comp_panel(cv, box, RR,
                   [(0, (64, 50, 42, 255)), (0.34, (40, 30, 26, 255)), (0.68, (28, 19, 17, 255)), (0.88, (52, 16, 19, 255)), (1, (88, 16, 22, 255))],
                   border_stops=None, bw=0, top_hi=False, shadow=False,
                   inner_glow=[(196, 62, 116, 44, (212, 34, 40), 205), (64, 64, 80, 34, (34, 12, 14), 130), (120, 14, 110, 20, (255, 224, 190), 55)])
        gloss_band(cv, box, RR, 24, 0.46)
        bevel_frame(cv, box, RR, [(0, (255, 246, 220)), (0.28, (244, 198, 148)), (0.55, (176, 104, 82)), (0.8, (214, 74, 62)), (1, (255, 132, 92))], bw=2.1)
        radial_glow(cv, 128, 80.5, 86, 13, (255, 136, 96), 165)
        radial_glow(cv, 72, 13, 64, 11, (255, 240, 216), 115)
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(38 * S, 14.6 * S), (218 * S, 14.6 * S)], fill=(255, 240, 220, 112), width=int(1.1 * S))
        d.line([(78 * S, 78.8 * S), (178 * S, 78.8 * S)], fill=(255, 176, 130, 160), width=int(1.2 * S))
        cv.alpha_composite(lay)
        text_on(cv, (128, 45), "确定", 32, anchor="mm",
                grad=[(0, (255, 251, 234)), (0.52, (250, 228, 190)), (1, (212, 168, 112))],
                stroke=0.9, stroke_fill=(255, 230, 186, 95), shadow=((0, 2.0), (36, 8, 10, 220)))
    else:
        glow_outline(cv, box, RR, (255, 190, 130), width=1.6, blur=4.2, alpha=70, weight=v_weight(0.45, 1.0, 1.6, 0.85))
        comp_panel(cv, box, RR,
                   [(0, (76, 64, 56, 255)), (0.34, (44, 35, 30, 255)), (0.72, (26, 20, 18, 255)), (1, (14, 11, 11, 255))],
                   border_stops=None, bw=0, top_hi=False, shadow=False,
                   inner_glow=[(128, 16, 108, 26, (220, 186, 150), 64), (128, 72, 96, 22, (150, 100, 76), 44), (40, 68, 74, 34, (0, 0, 0), 110)])
        gloss_band(cv, box, RR, 32, 0.45)
        bevel_frame(cv, box, RR, [(0, (255, 244, 214)), (0.35, (220, 172, 124)), (0.66, (154, 100, 76)), (1, (255, 198, 136))], bw=2.0)
        radial_glow(cv, 128, 80.5, 82, 12, (255, 204, 150), 150)
        radial_glow(cv, 76, 13, 58, 11, (255, 240, 216), 95)
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.line([(38 * S, 14.6 * S), (218 * S, 14.6 * S)], fill=(255, 240, 216, 90), width=int(1.0 * S))
        d.line([(84 * S, 78.8 * S), (172 * S, 78.8 * S)], fill=(255, 224, 182, 125), width=int(1.1 * S))
        cv.alpha_composite(lay)
        text_on(cv, (128, 45), "取消", 32, anchor="mm",
                grad=[(0, (255, 250, 230)), (0.55, (244, 218, 178)), (1, (196, 150, 100))],
                stroke=0.8, stroke_fill=(255, 228, 188, 80), shadow=((0, 2.0), (22, 8, 8, 210)))
    save(cv, name)

make_btn("popup_msg_btn_ok_v10", "ok")
make_btn("popup_msg_btn_cancel_v10", "cancel")

json.dump(IDS, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("total", len(IDS))
