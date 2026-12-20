# -*- coding: utf-8 -*-
"""实时战绩 V11（严格对照参考图 849×1851 逐项测量）：左侧 580×1492 半透黑玻璃 + 红金霓虹边框。
参考量测（849×1851）：面板 x19..676 y39..1739；标题中心 (354,115)，黑桃 x≈160/532；关闭中心 (627,80) r≈24；
表头 y217..283 x40..655；行高 75、行距 10，首行 y302；结算行 y799..874；两分隔文字中心 y≈762/914；
围观卡 y1273..1437；接牌行中心 y≈1503，开关轨道 x≈402..516。"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v10_redraw_utils import ROOT, S, canvas, vgrad, text_on, diamond, radial_glow, clip_layer, write_asset, FONT

OUT = os.path.join(ROOT, "assets/V10/19-实时战绩")
XINGKAI = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/13b8ce423f920875b28b551f9406bf1014e0a656.asset/AssetData/Xingkai.ttc"
SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
ARIAL_UNI = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"

GOLD = [(0.0, (255, 252, 232)), (0.24, (252, 228, 168)), (0.52, (232, 186, 108)), (0.76, (250, 220, 152)), (1.0, (186, 126, 62))]
GOLD_SOFT = [(0.0, (255, 242, 210)), (0.40, (244, 214, 154)), (0.75, (224, 183, 112)), (1.0, (248, 216, 156))]
CREAM = [(0.0, (250, 247, 242)), (0.6, (232, 226, 216)), (1.0, (206, 198, 186))]
GOLD_DIV = [(0.0, (255, 234, 188)), (0.45, (232, 197, 128)), (1.0, (198, 154, 88))]

PW, PH = 580, 1492


def soft_shadow(cv, box, radius, blur, color, off=(0, 2)):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle(((x0 + off[0]) * S, (y0 + off[1]) * S, (x1 + off[0]) * S, (y1 + off[1]) * S), int(radius * S), fill=color)
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur * S)))


def rrect_grad(cv, box, radius, stops, border=None, bw=1.1, shadow=True, top_sheen=None):
    x0, y0, x1, y1 = box
    if shadow:
        soft_shadow(cv, box, radius, 4.5, (0, 0, 0, 120), (0, 2))
    px0, py0, px1, py1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    w, h = px1 - px0, py1 - py0
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), fill=255)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0)); layer.paste(vgrad(w, h, stops), (0, 0), m)
    if top_sheen:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sh.paste(vgrad(w, h, [(0.0, top_sheen), (0.55, (top_sheen[0], top_sheen[1], top_sheen[2], 0)), (1.0, (0, 0, 0, 0))]), (0, 0))
        layer = Image.alpha_composite(layer, Image.composite(sh, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=max(1, int(round(bw * S))))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0)); bd.paste(vgrad(w, h, border), (0, 0), bm)
        layer = Image.alpha_composite(layer, bd)
    cv.alpha_composite(layer, (px0, py0))
    return m


def corner_glow(cv, box, radius, center, strength=120, color=(255, 60, 78), sx=52, sy=40):
    """圆角内侧局部红粉辉光（右下/左下角）。"""
    x0, y0, x1, y1 = box
    px0, py0, px1, py1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    w, h = px1 - px0, py1 - py0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx = (center[0] - x0) * S; cy = (center[1] - y0) * S
    g = np.exp(-(((xx - cx) / (sx * S)) ** 2 + ((yy - cy) / (sy * S)) ** 2) * 1.6)
    arr = np.zeros((h, w, 4), np.uint8); arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]
    arr[..., 3] = (g * strength).astype(np.uint8)
    glow = Image.fromarray(arr, "RGBA")
    rm = Image.new("L", (w, h), 0); ImageDraw.Draw(rm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), fill=255)
    glow.putalpha(Image.composite(glow.getchannel("A"), Image.new("L", (w, h), 0), rm))
    cv.alpha_composite(glow, (px0, py0))


def corner_rim(cv, box, radius, color=(255, 126, 136), alpha=235, width=1.9, a0=2, a1=88):
    """圆角右下弧线高亮：只取右下圆角四分之一圆弧（0°=右边中点，90°=底边中点）。"""
    x0, y0, x1, y1 = box
    px0, py0, px1, py1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    w, h = px1 - px0, py1 - py0
    r = radius * S
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    bb = (w - 1 - 2 * r, h - 1 - 2 * r, w - 1, h - 1)
    for k in range(3):
        d.arc(bb, a0 - 6 + k * 4, a1 + 6 - k * 4, fill=(color[0], color[1], color[2], max(40, int(alpha * 0.45))), width=max(2, int(round((width + 1.4) * S))))
    glow = layer.filter(ImageFilter.GaussianBlur(1.6 * S))
    cv.alpha_composite(glow, (px0, py0))
    arc = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d2 = ImageDraw.Draw(arc)
    d2.arc(bb, a0, a1, fill=(color[0], color[1], color[2], alpha), width=max(1, int(round(width * S))))
    cv.alpha_composite(arc, (px0, py0))


def glow_line(cv, p0, p1, core=(255, 96, 108, 210), glow=(220, 30, 46, 180), glow_r=3.2, bloom_r=12, core_w=1.2):
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    a = (p0[0] * S, p0[1] * S); b = (p1[0] * S, p1[1] * S)
    d.line([a, b], fill=glow, width=max(2, int(glow_r * S * 1.6)))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(bloom_r * S * 0.45)))
    lay2 = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d2 = ImageDraw.Draw(lay2)
    d2.line([a, b], fill=(glow[0], glow[1], glow[2], 230), width=max(2, int(glow_r * S * 0.8)))
    cv.alpha_composite(lay2.filter(ImageFilter.GaussianBlur(glow_r * S * 0.55)))
    lay3 = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d3 = ImageDraw.Draw(lay3)
    d3.line([a, b], fill=core, width=max(1, int(core_w * S)))
    cv.alpha_composite(lay3.filter(ImageFilter.GaussianBlur(0.25 * S)))


def build_bg():
    cv = canvas(PW, PH)
    # 半透黑玻璃：能透出牌桌中心/顶部图标（参考图内透约 40%）
    stops = [(0.0, (9, 10, 14, 174)), (0.26, (6, 8, 12, 144)), (0.55, (5, 7, 11, 132)),
             (0.82, (6, 8, 12, 140)), (1.0, (8, 8, 11, 158))]
    border = [(0.0, (255, 140, 150, 245)), (0.30, (226, 92, 104, 230)), (0.55, (190, 60, 74, 220)),
              (0.78, (244, 74, 90, 235)), (1.0, (255, 104, 116, 245))]
    # 外发光
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((2 * S, 2 * S, (PW - 2) * S, (PH - 2) * S), 26 * S, outline=(234, 36, 54, 205), width=int(3.6 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(5.4 * S)))
    rrect_grad(cv, (0, 0, PW, PH), 28, stops, border=border, bw=1.55, shadow=False)
    # 顶部红色光锥 + 顶部边缘高光条
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.polygon([(250 * S, 0), (356 * S, 0), (455 * S, 172 * S), (318 * S, 172 * S)], fill=(188, 22, 32, 40))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10 * S)))
    clip_layer(cv, lambda dr: dr.rectangle((0, 0, PW * S, PH * S), fill=None), mask_rrect=(0, 0, PW, PH, 28))
    # 顶部光条
    gy = np.arange(int(0.7 * S), int(7 * S))
    clip_layer(cv, lambda dr: dr.polygon([
        (100 * S, 0), (440 * S, 0), (420 * S, 9 * S), (120 * S, 9 * S)], fill=(220, 30, 46, 120)), mask_rrect=(0, 0, PW, PH, 28))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for k in range(150):
        t = k / 149.0; x = 132 + (430 - 132) * t
        a = int(210 * math.sin(math.pi * t) ** 0.8)
        d.point((x * S, 1.2 * S), fill=(255, 176, 186, a))
        d.line([(x * S, 1.0 * S), ((x + 1.2) * S, 1.0 * S)], fill=(255, 126, 142, a), width=int(1.0 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.55 * S)))
    radial_glow(cv, 292, 1, 88, 7, (255, 150, 160), 240)
    radial_glow(cv, 292, 1, 190, 22, (220, 36, 52), 110)
    # 右上/右下红晕、底边红晕
    radial_glow(cv, PW - 30, 6, 44, 34, (230, 44, 60), 130)
    radial_glow(cv, PW - 22, PH - 8, 46, 42, (255, 88, 104), 160)
    radial_glow(cv, 250, PH - 2, 220, 26, (196, 30, 46), 120)
    # 两条斜向红色激光
    glow_line(cv, (310, 1128), (580, 988), (255, 112, 122, 210), (216, 28, 46, 205), 2.8, 11, 1.2)
    glow_line(cv, (86, 1484), (580, 1380), (255, 138, 144, 245), (228, 30, 48, 220), 3.2, 13, 1.35)
    # 内描边
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((4.2 * S, 4.2 * S, (PW - 4.2) * S, (PH - 4.2) * S), 24.5 * S, outline=(255, 170, 178, 42), width=max(1, int(0.8 * S)))
    cv.alpha_composite(lay)
    return cv


def build_title():
    W, H = 540, 112
    cv = canvas(W, H)
    cx, cy = W / 2, 62
    txt = "实时战绩"
    f = ImageFont.truetype(XINGKAI, int(66 * S))
    tw = f.getlength(txt) / S
    # 标题下方红色光斑 + 横向火花线
    radial_glow(cv, cx, cy + 44, 128, 11, (255, 58, 80), 215)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for k in range(110):
        t = k / 109.0; x = cx - 112 + 224 * t
        a = int(200 * math.sin(math.pi * t) ** 1.3)
        d.line([(x * S, (cy + 43) * S), ((x + 1.4) * S, (cy + 43) * S)], fill=(255, 72, 92, a), width=max(1, int(1.0 * S)))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.9 * S)))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([((cx - 38) * S, (cy + 42.6) * S), ((cx + 38) * S, (cy + 42.6) * S)], fill=(255, 212, 214, 255), width=int(1.25 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.35 * S)))
    radial_glow(cv, cx, cy + 42, 48, 4.5, (255, 228, 228), 250)
    # 黑桃 + 两侧短金线
    fsp = ImageFont.truetype(ARIAL_UNI, int(46 * S))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for sgn in (-1, 1):
        sx = cx + sgn * 170
        d.text((sx * S, (cy + 1) * S), "♠", font=fsp, fill=(250, 224, 170, 255), anchor="mm",
               stroke_width=max(1, int(0.4 * S)), stroke_fill=(94, 50, 30, 140))
        xo = cx + sgn * 200; xi = cx + sgn * 258
        for k in range(60):
            t0 = k / 60.0; t1 = (k + 1) / 60.0
            xa = xo + (xi - xo) * t0; xb = xo + (xi - xo) * t1
            a = int(210 * (1 - t0) ** 1.1)
            d.line([(xa * S, cy * S), (xb * S, cy * S)], fill=(226, 194, 136, a), width=max(1, int(0.95 * S)))
    cv.alpha_composite(lay)
    # 书法字
    tx = cx * S - tw / 2 * S; ty = (cy - 2) * S
    mask = Image.new("L", cv.size, 0); md = ImageDraw.Draw(mask)
    md.text((tx, ty), txt, font=f, fill=255, anchor="lm")
    # 深色立体投影
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for off in [(2.6, 4.2), (1.8, 3.0), (1.0, 1.8)]:
        sd.text((tx + off[0] * S, ty + off[1] * S), txt, font=f, fill=(22, 8, 8, 245), anchor="lm",
                stroke_width=max(2, int(1.6 * S)), stroke_fill=(22, 8, 8, 245))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(0.9 * S)))
    # 描边 + 金渐变 + 顶部高光
    grad = vgrad(cv.width, cv.height, GOLD)
    edge = mask.filter(ImageFilter.MaxFilter(5))
    ed = Image.new("RGBA", cv.size, (72, 38, 16, 255)); ed.putalpha(edge); cv.alpha_composite(ed)
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gl.paste(grad, (0, 0)); gl.putalpha(mask); cv.alpha_composite(gl)
    hi = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hi)
    hd.text((tx - 0.8 * S, ty - 1.3 * S), txt, font=f, fill=(255, 252, 238, 150), anchor="lm")
    hi.putalpha(Image.fromarray((np.array(hi.getchannel("A"), dtype=np.float32) * np.array(mask, dtype=np.float32) / 255.0).astype(np.uint8)))
    cv.alpha_composite(hi)
    return cv


HDR_COLS = (75, 216, 353, 489)
HDR_SEPS = (144, 284, 422)
ROW_SEPS = (202, 321, 444)


def build_thead():
    W, H = 544, 58
    cv = canvas(W, H)
    rrect_grad(cv, (0, 0, W, H), 24,
               [(0.0, (38, 32, 28, 248)), (0.45, (21, 18, 17, 246)), (1.0, (11, 11, 12, 248))],
               border=[(0.0, (214, 184, 144, 220)), (0.35, (152, 120, 86, 170)), (0.75, (190, 138, 108, 185)), (1.0, (255, 118, 128, 235))],
               bw=1.25, shadow=True, top_sheen=(120, 96, 66, 38))
    corner_glow(cv, (0, 0, W, H), 24, (W - 16, H - 4), 160, (255, 62, 82), 34, 26)
    corner_glow(cv, (0, 0, W, H), 24, (16, H - 2), 42, (255, 80, 94), 30, 22)
    corner_rim(cv, (0, 0, W, H), 24, (255, 146, 154), 245, 2.0, 12, 95)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for sx in HDR_SEPS:
        d.line([(sx * S, 17 * S), (sx * S, (H - 17) * S)], fill=(208, 188, 158, 115), width=max(1, int(1.0 * S)))
    cv.alpha_composite(lay)
    for cx, txt in zip(HDR_COLS, ("昵称", "带入", "积分", "倒计时")):
        text_on(cv, (cx, H / 2 - 0.5), txt, 23, grad=CREAM, anchor="mm", stroke=0.35, stroke_fill=(255, 250, 240, 90))
    return cv


def build_row(sold=False):
    W, H = 544, 66
    cv = canvas(W, H)
    stops = [(0.0, (34, 29, 27, 246)), (0.44, (21, 18, 19, 244)), (1.0, (12, 12, 14, 247))]
    border = [(0.0, (220, 188, 148, 220)), (0.32, (160, 126, 92, 170)), (0.72, (170, 124, 98, 175)), (1.0, (255, 120, 130, 235))]
    rrect_grad(cv, (0, 0, W, H), 25, stops, border=border, bw=1.15, shadow=True, top_sheen=(120, 96, 66, 40))
    corner_glow(cv, (0, 0, W, H), 25, (W - 12, H - 2), 118 if not sold else 92, (255, 64, 84), 28, 18)
    corner_glow(cv, (0, 0, W, H), 25, (16, H - 1), 40 if not sold else 26, (255, 84, 100), 24, 14)
    corner_rim(cv, (0, 0, W, H), 25, (255, 144, 152), 210 if not sold else 170, 1.8, 18, 88)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for sx in ROW_SEPS:
        d.line([(sx * S, 18 * S), (sx * S, (H - 18) * S)], fill=(204, 184, 156, 112), width=max(1, int(1.0 * S)))
    cv.alpha_composite(lay)
    return cv


def build_divider():
    W, H = 544, 54
    cv = canvas(W, H)
    cy = H / 2
    for sgn in (-1, 1):
        xd = W / 2 + sgn * 111
        # 竖菱形（宽 11 高 16）
        pts = [(xd * S, (cy - 8) * S), ((xd + 5.2) * S, cy * S), (xd * S, (cy + 8) * S), ((xd - 5.2) * S, cy * S)]
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.polygon(pts, fill=(248, 210, 140, 255))
        cv.alpha_composite(lay)
        # 菱形高光
        rad = Image.new("RGBA", cv.size, (0, 0, 0, 0)); rd = ImageDraw.Draw(rad)
        rd.polygon([(xd * S, (cy - 6.5) * S), ((xd + 3.2) * S, (cy - 1) * S), (xd * S, (cy + 1) * S), ((xd - 3.2) * S, (cy - 1) * S)], fill=(255, 244, 214, 230))
        cv.alpha_composite(rad)
        # 外侧渐隐线
        xs = xd + sgn * 14; xe = xd + sgn * 42
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        steps = 70
        for k in range(steps):
            t0 = k / steps; t1 = (k + 1) / steps
            xa = xs + (xe - xs) * t0; xb = xs + (xe - xs) * t1
            a = int(220 * (1 - t0) ** 1.05)
            d.line([(xa * S, cy * S), (xb * S, cy * S)], fill=(228, 196, 138, a), width=max(1, int(1.05 * S)))
        cv.alpha_composite(lay)
    return cv


def build_watch():
    W, H = 544, 144
    cv = canvas(W, H)
    rrect_grad(cv, (0, 0, W, H), 26,
               [(0.0, (40, 33, 28, 246)), (0.38, (22, 19, 18, 242)), (0.72, (14, 13, 14, 245)), (1.0, (13, 11, 12, 247))],
               border=[(0.0, (230, 194, 148, 225)), (0.35, (164, 128, 92, 170)), (0.72, (190, 130, 104, 180)), (1.0, (255, 122, 132, 240))],
               bw=1.25, shadow=True, top_sheen=(132, 104, 70, 48))
    corner_glow(cv, (0, 0, W, H), 26, (W - 16, H - 2), 150, (255, 58, 80), 34, 28)
    corner_glow(cv, (0, 0, W, H), 26, (24, H - 2), 45, (255, 82, 96), 36, 16)
    corner_rim(cv, (0, 0, W, H), 26, (255, 150, 158), 250, 2.0, 14, 92)
    # 大黑桃水印
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    fsp = ImageFont.truetype(ARIAL_UNI, int(86 * S))
    d.text(((W - 50) * S, 88 * S), "♠", font=fsp, fill=(162, 88, 78, 66), anchor="mm")
    cv.alpha_composite(lay)
    # 标题「围观」（宋体加粗+金渐变）
    title = "围观"
    f = ImageFont.truetype(SONGTI, int(30 * S), index=1)
    tx, ty = 27 * S, 29 * S
    mask = Image.new("L", cv.size, 0); ImageDraw.Draw(mask).text((tx, ty), title, font=f, fill=255, anchor="lm")
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.text((tx + 1.2 * S, ty + 2.2 * S), title, font=f, fill=(16, 8, 8, 235), anchor="lm", stroke_width=max(1, int(1.1 * S)), stroke_fill=(16, 8, 8, 235))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(0.6 * S)))
    edge = mask.filter(ImageFilter.MaxFilter(3))
    ed = Image.new("RGBA", cv.size, (86, 54, 24, 255)); ed.putalpha(edge); cv.alpha_composite(ed)
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gl.paste(vgrad(cv.width, cv.height, GOLD_SOFT), (0, 0)); gl.putalpha(mask); cv.alpha_composite(gl)
    # 标题右侧菱形+短金线
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    xd = W - 107; cy = 27
    d.polygon([(xd * S, (cy - 7) * S), ((xd + 5.2) * S, cy * S), (xd * S, (cy + 7) * S), ((xd - 5.2) * S, cy * S)], fill=(250, 214, 146, 255))
    for k in range(40):
        t0 = k / 40.0; t1 = (k + 1) / 40.0
        xa = (xd + 13) + (W - 28 - (xd + 13)) * t0; xb = (xd + 13) + (W - 28 - (xd + 13)) * t1
        a = int(180 * (1 - t0) ** 0.8)
        d.line([(xa * S, cy * S), (xb * S, cy * S)], fill=(222, 188, 132, a), width=max(1, int(0.9 * S)))
    cv.alpha_composite(lay)
    # 标题下方长分隔线（两端渐隐）
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    xl, xr = 88, W - 30; yy = 48
    steps = 120
    for k in range(steps):
        t0 = k / steps; t1 = (k + 1) / steps
        xa = xl + (xr - xl) * t0; xb = xl + (xr - xl) * t1
        a = int(140 * math.sin(math.pi * (0.08 + 0.84 * t0)) ** 0.9)
        d.line([(xa * S, yy * S), (xb * S, yy * S)], fill=(214, 184, 142, a), width=max(1, int(0.85 * S)))
    cv.alpha_composite(lay)
    return cv


def build_toggle_track():
    W, H = 102, 40
    cv = canvas(W, H)
    radial_glow(cv, W / 2, H / 2, W * 0.72, H * 0.85, (232, 50, 56), 105)
    rrect_grad(cv, (0, 0, W, H), 20,
               [(0.0, (190, 42, 46, 255)), (0.45, (104, 20, 26, 255)), (0.78, (42, 8, 12, 255)), (1.0, (86, 16, 22, 255))],
               border=[(0.0, (255, 148, 142, 235)), (0.5, (204, 64, 66, 215)), (1.0, (255, 108, 108, 235))],
               bw=1.3, shadow=False)
    return cv


def build_toggle_knob():
    W = H = 40
    cv = canvas(W, H)
    r = W / 2
    radial_glow(cv, r, r, r * 1.35, r * 1.35, (255, 116, 108), 115)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse(((r - 18) * S, (r - 17) * S, (r + 18) * S, (r + 19) * S), fill=(0, 0, 0, 140))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2.0 * S)))
    m = Image.new("L", cv.size, 0); ImageDraw.Draw(m).ellipse((2 * S, 2 * S, (W - 2) * S, (H - 2) * S), fill=255)
    g = vgrad(cv.width, cv.height, [(0.0, (255, 255, 253)), (0.5, (248, 245, 240)), (1.0, (206, 198, 186))])
    ball = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ball.paste(g, (0, 0), m); cv.alpha_composite(ball)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3 * S, 3 * S, (W - 3) * S, (H - 3) * S), outline=(255, 250, 244, 235), width=max(1, int(1.0 * S)))
    cv.alpha_composite(lay)
    return cv


def build_close():
    W = H = 48
    cv = canvas(W, H)
    r = 22; cx = cy = 24
    radial_glow(cv, cx, cy, r * 1.35, r * 1.35, (224, 52, 48), 105)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), fill=(18, 10, 11, 248))
    cv.alpha_composite(lay)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), outline=(242, 168, 142, 255), width=max(2, int(1.8 * S)))
    d.arc(((cx - r + 3) * S, (cy - r + 3) * S, (cx + r - 3) * S, (cy + r - 3) * S), 190, 330, fill=(255, 232, 214, 240), width=max(1, int(1.0 * S)))
    k = r * 0.40
    d.line([((cx - k) * S, (cy - k) * S), ((cx + k) * S, (cy + k) * S)], fill=(255, 252, 246, 255), width=max(2, int(2.5 * S)))
    d.line([((cx + k) * S, (cy - k) * S), ((cx - k) * S, (cy + k) * S)], fill=(255, 252, 246, 255), width=max(2, int(2.5 * S)))
    cv.alpha_composite(lay)
    return cv


def build_cuo_title():
    W, H = 88, 48
    cv = canvas(W, H)
    title = "接牌"
    f = ImageFont.truetype(SONGTI, int(33 * S), index=1)
    tx, ty = (W / 2) * S, (H / 2 - 0.5) * S
    mask = Image.new("L", cv.size, 0); ImageDraw.Draw(mask).text((tx, ty), title, font=f, fill=255, anchor="mm")
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.text((tx + 1.3 * S, ty + 2.2 * S), title, font=f, fill=(20, 8, 8, 235), anchor="mm", stroke_width=max(1, int(1.1 * S)), stroke_fill=(20, 8, 8, 235))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(0.6 * S)))
    edge = mask.filter(ImageFilter.MaxFilter(3))
    ed = Image.new("RGBA", cv.size, (86, 54, 24, 255)); ed.putalpha(edge); cv.alpha_composite(ed)
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gl.paste(vgrad(cv.width, cv.height, GOLD_SOFT), (0, 0)); gl.putalpha(mask); cv.alpha_composite(gl)
    return cv


def build_cuo_line():
    W, H = 210, 20
    cv = canvas(W, H)
    cy = 10
    # 菱形（中心 x=10）
    pts = [(10 * S, (cy - 7) * S), (15.8 * S, cy * S), (10 * S, (cy + 7) * S), (4.2 * S, cy * S)]
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).polygon(pts, fill=(248, 210, 138, 255)); cv.alpha_composite(lay)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for k in range(120):
        t0 = k / 120.0; t1 = (k + 1) / 120.0
        xa = 20 + (176 - 20) * t0; xb = 20 + (176 - 20) * t1
        a = int(225 * (1 - t0) ** 1.05)
        d.line([(xa * S, cy * S), (xb * S, cy * S)], fill=(230, 198, 138, a), width=max(1, int(1.05 * S)))
    cv.alpha_composite(lay)
    return cv


def build_ring():
    W = H = 50
    cv = canvas(W, H)
    radial_glow(cv, 25, 25, 25, 25, (214, 172, 112), 55)
    lay = Image.new("RGBA", cx_pre := cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((2.2 * S, 2.2 * S, (W - 2.2) * S, (H - 2.2) * S), outline=(242, 208, 156, 255), width=max(2, int(2.0 * S)))
    d.arc((3.6 * S, 3.6 * S, (W - 3.6) * S, (H - 3.6) * S), 195, 330, fill=(255, 246, 222, 255), width=int(1.1 * S))
    cv.alpha_composite(lay)
    return cv


def main():
    write_asset(OUT, "record_bg_v10", build_bg())
    write_asset(OUT, "record_title_v10", build_title())
    write_asset(OUT, "record_thead_v10", build_thead())
    write_asset(OUT, "record_row_live_v10", build_row(False))
    write_asset(OUT, "record_row_sold_v10", build_row(True))
    write_asset(OUT, "record_divide_line_v10", build_divider())
    write_asset(OUT, "record_watch_v10", build_watch())
    write_asset(OUT, "record_toggle_track_v10", build_toggle_track())
    write_asset(OUT, "record_toggle_knob_v10", build_toggle_knob())
    write_asset(OUT, "record_close_v10", build_close())
    write_asset(OUT, "record_cuo_title_v10", build_cuo_title())
    write_asset(OUT, "record_cuo_line_v10", build_cuo_line())
    write_asset(OUT, "record_avatar_ring_v10", build_ring())


if __name__ == "__main__":
    main()
