# -*- coding: utf-8 -*-
"""实时战绩 V10 新效果图（IMG_5055）切图：逻辑 714×1440 面板 + 子组件。"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v10_redraw_utils import (ROOT, S, canvas, vgrad, comp_panel, text_on, diamond, radial_glow,
                              clip_layer, write_asset, FONT)

OUT = os.path.join(ROOT, "assets/V10/19-实时战绩")
XINGKAI = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/13b8ce423f920875b28b551f9406bf1014e0a656.asset/AssetData/Xingkai.ttc"
ARIAL_UNI = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
ARIAL_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
PW, PH = 714, 1440

GOLD = [(0.0, (255, 248, 228)), (0.35, (246, 222, 178)), (0.62, (222, 184, 124)), (0.84, (244, 214, 162)), (1.0, (188, 138, 78))]
CREAM = [(0.0, (255, 246, 230)), (0.55, (240, 220, 186)), (1.0, (206, 178, 136))]


def shadow_rrect(cv, box, radius, blur, color, off=(0, 3)):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle(((x0 + off[0]) * S, (y0 + off[1]) * S, (x1 + off[0]) * S, (y1 + off[1]) * S),
                        int(radius * S), fill=color)
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur * S)))


def rounded_grad(cv, box, radius, stops, border=None, bw=1.2, inner_hi=True, shadow=True, clip_alpha=True):
    x0, y0, x1, y1 = box
    if shadow:
        shadow_rrect(cv, box, radius, 6, (0, 0, 0, 120), (0, 2))
    px0, py0, px1, py1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    w, h = px1 - px0, py1 - py0
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), fill=255)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(vgrad(w, h, stops), (0, 0), m)
    if inner_hi:
        hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(1.2 * S), int(1.2 * S), w - int(1.2 * S), int(1.6 * S)),
                                             int(radius * S), outline=(255, 232, 206, 50), width=max(1, int(0.9 * S)))
        layer = Image.alpha_composite(layer, Image.composite(hi, Image.new("RGBA", (w, h), (0, 0, 0, 0)), m))
    if border:
        bm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), outline=255, width=max(1, int(bw * S)))
        bd = Image.new("RGBA", (w, h), (0, 0, 0, 0)); bd.paste(vgrad(w, h, border), (0, 0), bm)
        layer = Image.alpha_composite(layer, bd)
    cv.alpha_composite(layer, (px0, py0))


def draw_calligraphy_title():
    W, H = 560, 96
    cv = canvas(W, H)
    # 红橙下光
    radial_glow(cv, W / 2, 86, 150, 14, (255, 72, 40), 175)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(W / 2 - 120) * S, 86 * S, (W / 2 + 120) * S, 86 * S], fill=(255, 110, 62, 255), width=int(2.0 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.2 * S)))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(W / 2 - 86) * S, 85.4 * S, (W / 2 + 86) * S, 85.4 * S], fill=(255, 208, 154, 255), width=int(1.0 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.3 * S)))
    # 两侧横线 + 菱形
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for sgn in (-1, 1):
        cxx = W / 2 + sgn * 205
        d.line([(cxx - 28) * S, 46 * S, (cxx + 28) * S, 46 * S], fill=(210, 180, 136, 130), width=int(1.0 * S))
        diamond(cv, cxx, 46, 5.5, (214, 186, 140, 255))
        d.line([(cxx + sgn * 30) * S, 46 * S, (cxx + sgn * 72) * S, 46 * S], fill=(190, 162, 122, 100), width=max(1, int(0.8 * S)))
    cv.alpha_composite(lay)
    # 黑桃
    fsp = ImageFont.truetype(ARIAL_UNI, int(34 * S))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for px in (W / 2 - 156, W / 2 + 158):
        d.text((px * S, 47 * S), "♠", font=fsp, fill=(244, 222, 184, 255), anchor="mm",
               stroke_width=max(1, int(0.5 * S)), stroke_fill=(70, 26, 18, 255))
    cv.alpha_composite(lay)
    # 行楷标题 + 渐变 + 暗红立体投影
    f = ImageFont.truetype(XINGKAI, int(56 * S))
    txt = "实时战绩"
    tw = f.getlength(txt)
    mask = Image.new("L", cv.size, 0); md = ImageDraw.Draw(mask)
    tx, ty = (W * S - tw) / 2, 44 * S
    md.text((tx, ty), txt, font=f, fill=255, anchor="lm")
    # 立体暗红/黑阴影
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for off in [(2.2, 3.6), (1.6, 2.8), (0.8, 1.6)]:
        sd.text((tx + off[0] * S, ty + off[1] * S), txt, font=f, fill=(30, 8, 8, 230), anchor="lm",
                stroke_width=max(1, int(1.2 * S)), stroke_fill=(30, 8, 8, 230))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(0.8 * S)))
    # 渐变字：在文字裁剪区域贴金色渐变
    grad = vgrad(cv.width, cv.height, GOLD)
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0)); gl.paste(grad, (0, 0))
    # 高光边缘线
    edge = mask.filter(ImageFilter.MaxFilter(3))
    ed = Image.new("RGBA", cv.size, (0, 0, 0, 0)); ed.paste(Image.new("RGBA", cv.size, (120, 78, 40, 255)), (0, 0), edge)
    cv.alpha_composite(ed)
    gl.putalpha(mask)
    cv.alpha_composite(gl)
    # 字顶高光
    hi = Image.new("RGBA", cv.size, (0, 0, 0, 0)); hd = ImageDraw.Draw(hi)
    hd.text((tx - 0.6 * S, ty - 1.0 * S), txt, font=f, fill=(255, 250, 232, 150), anchor="lm")
    hi.putalpha(Image.fromarray((np.array(hi.getchannel("A"), dtype=np.float32) * np.array(mask, dtype=np.float32) / 255.0).astype(np.uint8)))
    cv.alpha_composite(hi)
    return cv


def build_bg():
    cv = canvas(PW, PH)
    comp_panel(cv, (0, 0, PW, PH), 24,
               [(0.0, (19, 17, 16)), (0.35, (13, 12, 12)), (0.7, (10, 10, 10)), (1.0, (15, 10, 10))],
               border_stops=[(0.0, (248, 224, 184)), (0.28, (190, 154, 106)), (0.62, (126, 96, 64)),
                             (0.86, (192, 146, 98)), (1.0, (236, 196, 142))],
               bw=1.5, top_hi=False, shadow=True, outer_glow=((160, 34, 28), 110, 5))
    # 内细线
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((4 * S, 4 * S, (PW - 4) * S, (PH - 4) * S), int(20 * S), outline=(224, 190, 146, 32), width=max(1, int(0.8 * S)))
    cv.alpha_composite(lay)
    # 顶部红光 / 底部光
    radial_glow(cv, PW / 2, 12, 250, 56, (140, 26, 26), 76)
    radial_glow(cv, PW * 0.5, PH - 6, 230, 40, (150, 34, 26), 80)
    # 右下方斜向红楔+流光
    clip_layer(cv, lambda dr: dr.polygon([((PW - 300) * S, PH * S), (PW * S, (PH - 220) * S),
                                          (PW * S, PH * S)], fill=(108, 16, 22, 70)), mask_rrect=(0, 0, PW, PH, 24))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([((PW - 330) * S, (PH - 14) * S), ((PW - 8) * S, (PH - 200) * S)], fill=(176, 36, 32, 78), width=int(2 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4 * S)))
    # 中央黑桃水印（位于列表空区约 logical y=990 -> panel local y=926）
    wm = Image.new("RGBA", cv.size, (0, 0, 0, 0)); wd = ImageDraw.Draw(wm)
    fsp = ImageFont.truetype(ARIAL_UNI, int(185 * S))
    wd.text((PW / 2 * S, 890 * S), "♠", font=fsp, fill=(0, 0, 0, 150), anchor="mm")
    cv.alpha_composite(wm.filter(ImageFilter.GaussianBlur(0.4 * S)))
    return cv


def build_thead():
    W, H = 670, 56
    cv = canvas(W, H)
    rounded_grad(cv, (0, 0, W, H), 20,
                 [(0.0, (36, 32, 30, 242)), (0.5, (24, 21, 20, 240)), (1.0, (16, 14, 13, 242))],
                 border=[(0.0, (214, 184, 142, 160)), (0.5, (146, 114, 80, 110)), (1.0, (192, 146, 106, 140))],
                 bw=1.2, inner_hi=True, shadow=True)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for dx in (-118, 47, 201):
        pass
    # 列分隔竖线（与行分隔对齐：行宽 670，中心 335；屏幕中心 375，行中心 376 -> 局部 x=列 x-41+335）
    for sx in (247 - 40, 413 - 40, 579 - 40):
        d.line([(sx * S, 15 * S), (sx * S, 41 * S)], fill=(220, 200, 170, 120), width=max(1, int(1.0 * S)))
    cv.alpha_composite(lay)
    # 表头文字：昵称/带入/积分/倒计时（局部列中心 = 屏幕列中心 - 375 + 335）
    cols = [(143, "昵称"), (350, "带入"), (506, "积分"), (649, "倒计时")]
    for cx, txt in cols:
        text_on(cv, (cx - 375 + W / 2, H / 2 - 1), txt, 21, grad=CREAM, anchor="mm")
    return cv


def build_row(sold=False):
    W, H = 670, 68
    cv = canvas(W, H)
    if sold:
        stops = [(0.0, (36, 22, 22, 240)), (0.45, (22, 15, 15, 238)), (1.0, (16, 11, 11, 240))]
        border = [(0.0, (178, 142, 106, 105)), (0.5, (116, 90, 68, 68)), (1.0, (184, 122, 96, 90))]
    else:
        stops = [(0.0, (30, 22, 21, 242)), (0.42, (21, 17, 17, 240)), (1.0, (16, 13, 13, 242))]
        border = [(0.0, (212, 166, 124, 128)), (0.5, (142, 102, 76, 82)), (1.0, (218, 136, 106, 120))]
    rounded_grad(cv, (0, 0, W, H), 18, stops, border=border, bw=1.1, inner_hi=True, shadow=True)
    # 右侧边缘红晕（水平渐入，贴近右缘，避免大片亮红）
    xs = np.arange(cv.width, dtype=np.float32) / max(1, cv.width - 1)
    arow = (np.clip((xs - 0.74) / 0.26, 0, 1) ** 1.9 * 82).astype(np.uint8)
    arr = np.zeros((cv.height, cv.width, 4), np.uint8)
    arr[..., 0] = 176; arr[..., 1] = 30; arr[..., 2] = 28
    arr[..., 3] = arow[None, :]
    glow = Image.fromarray(arr, "RGBA")
    rm = Image.new("L", cv.size, 0)
    ImageDraw.Draw(rm).rounded_rectangle((0, 0, cv.width - 1, cv.height - 1), int(16 * S), fill=255)
    glow.putalpha(Image.composite(glow.getchannel("A"), Image.new("L", cv.size, 0), rm))
    cv.alpha_composite(glow)
    # 行内列分隔细线
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for sx in (206, 372, 538):
        d.line([(sx * S, 17 * S), (sx * S, 51 * S)], fill=(220, 200, 170, 22), width=max(1, int(0.8 * S)))
    cv.alpha_composite(lay)
    if not sold:
        # 左侧红色竖条
        radial_glow(cv, 12, H / 2, 20, 34, (255, 68, 58), 95)
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.rounded_rectangle((7 * S, (H / 2 - 22) * S, 12 * S, (H / 2 + 22) * S), int(2.4 * S), fill=(255, 78, 68, 255))
        cv.alpha_composite(lay)
    return cv


def build_divider():
    # 分隔/收尾提示行：中间留空给居中文字（8 字「以下为已结算记录」约 ±72px），
    # 两侧菱形 + 渐隐金线放在 ±104 以外，避免与文字重叠。
    W, H = 670, 48
    cv = canvas(W, H)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cy = 24
    for sgn in (-1, 1):
        # 主菱形（靠文字）与小菱形（靠外侧）
        diamond(cv, W / 2 + sgn * 104, cy, 4.0, (226, 196, 148, 230))
        diamond(cv, W / 2 + sgn * 118, cy, 2.3, (226, 196, 148, 170))
        # 渐隐细线：从菱形外侧向两端淡出
        x0 = W / 2 + sgn * 128
        x1 = W / 2 + sgn * 322
        steps = 160
        for k in range(steps):
            t0 = k / steps; t1 = (k + 1) / steps
            xa = x0 + (x1 - x0) * t0; xb = x0 + (x1 - x0) * t1
            a = int(120 * (1 - t0) ** 1.3)
            d.line([(xa * S, cy * S), (xb * S, cy * S)], fill=(198, 170, 128, a), width=max(1, int(0.9 * S)))
    cv.alpha_composite(lay)
    return cv


def build_watch():
    W, H = 670, 174
    cv = canvas(W, H)
    rounded_grad(cv, (0, 0, W, H), 16,
                 [(0.0, (28, 24, 22, 245)), (0.45, (16, 14, 14, 243)), (1.0, (17, 11, 11, 245))],
                 border=[(0.0, (218, 186, 142, 150)), (0.5, (142, 112, 80, 88)), (1.0, (198, 146, 106, 130))],
                 bw=1.2, inner_hi=True, shadow=True)
    # 右下红晕 + 斜楔
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    radial_glow(gl, W - 40, H - 10, 170, 58, (150, 26, 28), 82)
    rm = Image.new("L", cv.size, 0)
    ImageDraw.Draw(rm).rounded_rectangle((0, 0, cv.width - 1, cv.height - 1), int(18 * S), fill=255)
    gl.putalpha(Image.composite(gl.getchannel("A"), Image.new("L", cv.size, 0), rm))
    cv.alpha_composite(gl)
    # 黑桃水印（右侧）
    wm = Image.new("RGBA", cv.size, (0, 0, 0, 0)); wd = ImageDraw.Draw(wm)
    fsp = ImageFont.truetype(ARIAL_UNI, int(74 * S))
    wd.text((548 * S, 112 * S), "♠", font=fsp, fill=(0, 0, 0, 160), anchor="mm")
    cv.alpha_composite(wm)
    # 标题「围观」+ 分隔线 + 菱形
    text_on(cv, (42, 37), "围观", 27, grad=GOLD, anchor="lm", stroke=0.4, stroke_fill=(84, 58, 32, 150))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(112 * S, 37 * S), (566 * S, 37 * S)], fill=(198, 170, 128, 130), width=max(1, int(0.9 * S)))
    diamond(cv, 580, 37, 4.6, (228, 198, 150, 230))
    cv.alpha_composite(lay)
    # 标题下横线
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(28 * S, 63 * S), (W - 28) * S, 63 * S], fill=(210, 178, 130, 55), width=max(1, int(0.8 * S)))
    cv.alpha_composite(lay)
    return cv


def build_toggle_track():
    W, H = 120, 44
    cv = canvas(W, H)
    radial_glow(cv, W / 2, H / 2, W * 0.56, H * 0.6, (220, 48, 42), 92)
    rounded_grad(cv, (0, 0, W, H), 22,
                 [(0.0, (184, 46, 46, 255)), (0.5, (112, 24, 28, 255)), (1.0, (68, 14, 18, 255))],
                 border=[(0.0, (255, 150, 130, 235)), (0.5, (214, 66, 62, 210)), (1.0, (255, 112, 100, 220))],
                 bw=1.4, inner_hi=True, shadow=False)
    return cv


def build_toggle_knob():
    W = H = 42
    cv = canvas(W, H)
    radial_glow(cv, 21, 21, 23, 23, (255, 110, 96), 80)
    # 底阴影
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3 * S, 5 * S, 39 * S, 41 * S), fill=(0, 0, 0, 130))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2 * S)))
    # 白色珠体
    m = Image.new("L", cv.size, 0); ImageDraw.Draw(m).ellipse((4 * S, 3 * S, 38 * S, 37 * S), fill=255)
    g = vgrad(cv.width, cv.height, [(0.0, (255, 255, 252)), (0.5, (244, 238, 230)), (1.0, (198, 186, 172))])
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); lay.paste(g, (0, 0), m)
    cv.alpha_composite(lay)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((5 * S, 4 * S, 37 * S, 36 * S), outline=(255, 250, 238, 210), width=max(1, int(1.0 * S)))
    d.arc((9 * S, 8 * S, 31 * S, 30 * S), 200, 300, fill=(255, 255, 255, 170), width=max(1, int(1.4 * S)))
    cv.alpha_composite(lay)
    return cv


def build_close():
    W = H = 48
    cv = canvas(W, H)
    radial_glow(cv, 24, 24, 27, 27, (200, 42, 36), 95)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3.5 * S, 3.5 * S, 44.5 * S, 44.5 * S), fill=(24, 12, 12, 250))
    cv.alpha_composite(lay)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3.5 * S, 3.5 * S, 44.5 * S, 44.5 * S), outline=(236, 194, 146, 255), width=int(1.8 * S))
    d.arc((6 * S, 6 * S, 42 * S, 42 * S), 190, 330, fill=(255, 244, 220, 255), width=max(1, int(1.1 * S)))
    d.line([(16.5 * S, 16.5 * S), (31.5 * S, 31.5 * S)], fill=(246, 222, 182, 255), width=int(2.2 * S))
    d.line([(31.5 * S, 16.5 * S), (16.5 * S, 31.5 * S)], fill=(246, 222, 182, 255), width=int(2.2 * S))
    cv.alpha_composite(lay)
    return cv


def build_cuo_title():
    W, H = 80, 44
    cv = canvas(W, H)
    text_on(cv, (W / 2, H / 2 - 1), "搓牌", 30, grad=GOLD, anchor="mm", stroke=0.4, stroke_fill=(84, 58, 32, 150))
    return cv


def build_cuo_line():
    W, H = 240, 20
    cv = canvas(W, H)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    diamond(cv, 12, 10, 5.5, (228, 198, 150, 235))
    diamond(cv, 25, 10, 2.6, (228, 198, 150, 170))
    # 渐隐横线
    for x in range(36, 236):
        a = int(130 * max(0, 1 - (x - 36) / 200.0))
        d.line([(x * S, 10 * S), ((x + 1) * S, 10 * S)], fill=(198, 170, 128, a), width=max(1, int(0.9 * S)))
    cv.alpha_composite(lay)
    return cv


def build_ring():
    W = H = 50
    cv = canvas(W, H)
    radial_glow(cv, 25, 25, 25, 25, (190, 150, 96), 45)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((3 * S, 3 * S, 47 * S, 47 * S), outline=(232, 198, 146, 255), width=int(2.0 * S))
    d.arc((4.5 * S, 4.5 * S, 45.5 * S, 45.5 * S), 195, 330, fill=(255, 242, 212, 255), width=int(1.2 * S))
    d.ellipse((5.2 * S, 5.2 * S, 44.8 * S, 44.8 * S), outline=(60, 44, 30, 120), width=max(1, int(0.6 * S)))
    cv.alpha_composite(lay)
    return cv


def main():
    write_asset(OUT, "record_bg_v10", build_bg())
    write_asset(OUT, "record_title_v10", draw_calligraphy_title())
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
