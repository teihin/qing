#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大厅重设计渲染效果图（仅效果图，不改游戏资源）。

输出：design-previews/效果图V10-new/26-大厅重设计/01-大厅重设计-渲染效果图.png（750×1624）
风格：黑+暗红主调，背景黑红渐变+红色流线+少量扑克牌；房间桌子为 3D 立体椭圆胶囊；
      卡片/按钮/头像/玩家位有玻璃与金属层次；NG POKER 3D 红字黑底板；红光克制。
"""
import os, math, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
SRC = os.path.join(os.path.dirname(__file__))
OUT_DIR = os.path.join(ROOT, "design-previews/效果图V10-new/26-大厅重设计")
AVATARS = os.path.join(ROOT, "design-previews/效果图V10-new/_source/02-大厅/avatars")
MASTER = os.path.join(ROOT, "build-templates/jsb-link/frameworks/runtime-src/proj.ios_mac/ios/Images.xcassets/AppIcon.appiconset/Icon-1024.png")

S = 2
W, H = 750 * S, 1624 * S

FONT_CJK_M = "/System/Library/Fonts/STHeiti Medium.ttc"
FONT_CJK_B = "/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_DIN = "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf"
FONT_ARIAL_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_ARIAL_BLK = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
FONT_ARIAL = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_UNI = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"

_font_cache = {}
def F(path, size, index=0):
    key = (path, size, index)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, int(round(size * S)), index=index)
    return _font_cache[key]

def cjkB(size): return F(FONT_CJK_B, size, 2)
def cjkM(size): return F(FONT_CJK_M, size, 1)
def din(size): return F(FONT_DIN, size)
def enB(size): return F(FONT_ARIAL_B, size)
def enBlk(size): return F(FONT_ARIAL_BLK, size)
def en(size): return F(FONT_ARIAL, size)
def uni(size): return F(FONT_UNI, size)


# ---------------------------------------------------------------- utils
def P(v):
    return int(round(v * S))

def stops_array(stops, n):
    pos = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    if cols.shape[1] == 3:
        cols = np.concatenate([cols, np.full((len(cols), 1), 255, dtype=np.float32)], axis=1)
    t = np.linspace(0, 1, n, dtype=np.float32)
    out = np.zeros((n, 4), dtype=np.float32)
    for ch in range(4):
        out[:, ch] = np.interp(t, pos, cols[:, ch])
    return out

def grad_img(w, h, stops, mode="v"):
    if mode == "v":
        line = stops_array(stops, h)
        arr = np.repeat(line[:, None, :], w, axis=1)
    elif mode == "h":
        line = stops_array(stops, w)
        arr = np.repeat(line[None, :, :], h, axis=0)
    else:  # diagonal
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        t = (xx / max(1, w - 1) + yy / max(1, h - 1)) / 2.0
        line = stops_array(stops, 256)
        idx = np.clip((t * 255).astype(np.int32), 0, 255)
        arr = line[idx]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

def rmask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(round(r)), fill=255)
    return m

def paste_region(canvas, reg, rx, ry):
    x0 = max(rx, 0); y0 = max(ry, 0)
    x1 = min(rx + reg.width, canvas.width); y1 = min(ry + reg.height, canvas.height)
    if x1 <= x0 or y1 <= y0:
        return
    crop = reg.crop((x0 - rx, y0 - ry, x1 - rx, y1 - ry))
    canvas.alpha_composite(crop, (x0, y0))

def blurred(mask_img, radius_px):
    return mask_img.filter(ImageFilter.GaussianBlur(radius_px))

def color_layer(w, h, rgba):
    return Image.new("RGBA", (w, h), rgba)


def panel(canvas, box, r, fill_top, fill_bot, border=((0, (196, 128, 118, 255)), (0.5, (68, 40, 42, 255)), (1, (170, 44, 48, 255))),
          border_w=1.6, shadow=14, shadow_a=170, shadow_dy=7, glow=None, sheen=0.10, top_rim=70, inner_dark=True,
          fill_mode="v"):
    """玻璃/金属面板：外渐变金属边 + 内玻璃渐变 + 顶部高光 + 柔和投影。"""
    x0, y0, x1, y1 = [v * S for v in box]
    pad = int(max(shadow * 3.0, (glow[4] * 3.0 if glow else 0), 6) * S)
    rx = int(round(x0)) - pad; ry = int(round(y0)) - pad
    bw = int(round(x1 - x0)); bh = int(round(y1 - y0))
    rw = bw + pad * 2; rh = bh + pad * 2
    reg = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    bx, by = pad, pad

    # 阴影
    sm = Image.new("L", (rw, rh), 0)
    ImageDraw.Draw(sm).rounded_rectangle([bx, by + P(shadow_dy), bx + bw, by + bh + P(shadow_dy)], radius=P(r), fill=shadow_a)
    sm = blurred(sm, shadow * S * 0.75)
    shadow_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 255))
    shadow_layer.putalpha(sm)
    reg.alpha_composite(shadow_layer)

    # 克制的外发光
    if glow:
        gr, gg, gb, ga, gblur = glow
        gm = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(gm).rounded_rectangle([bx + P(1), by + P(1), bx + bw - P(1), by + bh - P(1)], radius=P(r), fill=int(ga))
        gm = blurred(gm, gblur * S)
        gl = Image.new("RGBA", (rw, rh), (gr, gg, gb, 255)); gl.putalpha(gm)
        reg.alpha_composite(gl)

    # 金属外框
    outer = grad_img(bw, bh, border, "diag")
    outer.putalpha(rmask(bw, bh, P(r)))
    reg.alpha_composite(outer, (bx, by))

    # 内玻璃面
    inset = max(1, int(round(border_w * S)))
    iw = bw - inset * 2; ih = bh - inset * 2
    inner = grad_img(iw, ih, [(0.0, fill_top), (1.0, fill_bot)], fill_mode)
    im = rmask(iw, ih, max(1, P(r) - inset))
    inner.putalpha(im)
    # 斜向高光带（玻璃反射）
    if sheen > 0:
        yy, xx = np.mgrid[0:ih, 0:iw].astype(np.float32)
        # 左上柔和反光
        diag = np.clip(1.0 - (xx / max(1, iw) * 1.1 + yy / max(1, ih) * 0.9), 0, 1)
        sheen_a = (diag ** 2.2) * sheen * 255
        sh = Image.new("RGBA", (iw, ih), (255, 245, 240, 0))
        a = np.clip(np.array(im, dtype=np.float32) / 255.0 * sheen_a, 0, 255).astype(np.uint8)
        sh.putalpha(Image.fromarray(a, "L"))
        inner.alpha_composite(sh)
    reg.alpha_composite(inner, (bx + inset, by + inset))

    # 顶部细亮边
    if top_rim > 0:
        full_m = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(full_m).rounded_rectangle([bx + inset, by + inset, bx + bw - inset - 1, by + bh - inset - 1], radius=max(1, P(r) - inset), fill=255)
        shifted = ImageChops.offset(full_m, 0, max(1, int(1.2 * S)))
        rim = ImageChops.subtract(full_m, shifted)
        rim = ImageChops.multiply(rim, blurred(full_m, 1.2 * S))
        rl = Image.new("RGBA", (rw, rh), (255, 232, 224, 255)); rl.putalpha(rim.point(lambda v: int(v * top_rim / 255)))
        reg.alpha_composite(rl)
    # 底部内暗线（增强凹陷/厚度）
    if inner_dark and ih > P(6):
        bm = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(bm).rounded_rectangle([bx + inset, by + inset, bx + bw - inset - 1, by + bh - inset - 1], radius=max(1, P(r) - inset), outline=60, width=max(1, int(1.1 * S)))
        dl = Image.new("RGBA", (rw, rh), (0, 0, 0, 255)); dl.putalpha(bm)
        reg.alpha_composite(dl)

    # 外轮廓暗描边保证锐度
    ol = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    ImageDraw.Draw(ol).rounded_rectangle([bx, by, bx + bw - 1, by + bh - 1], radius=P(r), outline=(0, 0, 0, 150), width=max(1, int(0.7 * S)))
    reg.alpha_composite(ol)
    paste_region(canvas, reg, rx, ry)


def draw_layer(canvas, layer, pos):
    paste_region(canvas, layer, int(pos[0]), int(pos[1]))


def text_at(canvas, xy, txt, font, fill=(245, 235, 228, 255), anchor="mm", shadow=True, s_off=(0, 2), s_alpha=170, s_blur=2.0, stroke=0, stroke_fill=None):
    """在逻辑坐标 xy 处绘制文字（带投影），anchor 同 PIL。"""
    x, y = P(xy[0]), P(xy[1])
    # 量取 bbox
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), txt, font=font, anchor="lt", stroke_width=int(stroke * S))
    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
    pad = int((s_blur * 3 + 8) * S)
    lw = tw + pad * 2; lh = th + pad * 2
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    # anchor 位置换算到 layer
    ax = {"l": 0, "m": 0.5, "r": 1}[anchor[0]]
    ay = {"t": 0, "m": 0.5, "b": 1, "s": 0.75}[anchor[1]]
    # PIL anchor 以基线等为参照，这里简单用 lt/mt/rt 或 mm；计算绘制起点
    pil_anchor = {"l": "l", "m": "m", "r": "r"}[anchor[0]] + {"t": "t", "m": "m", "b": "b", "s": "s"}[anchor[1]]
    # 计算文本在 layer 内的绘制坐标：让文字视觉中心落在 layer 中心附近
    cx = pad + tw / 2; cy = pad + th / 2
    if shadow:
        sh = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((cx + P(s_off[0] / (S / 1.0)) if False else cx + s_off[0] * S, cy + s_off[1] * S), txt, font=font, fill=(0, 0, 0, s_alpha), anchor="mm", stroke_width=int(stroke * S), stroke_fill=(0, 0, 0, s_alpha) if stroke_fill else None)
        if s_blur > 0:
            sh = sh.filter(ImageFilter.GaussianBlur(s_blur * S))
        layer.alpha_composite(sh)
    ImageDraw.Draw(layer).text((cx, cy), txt, font=font, fill=fill, anchor="mm", stroke_width=int(stroke * S), stroke_fill=stroke_fill)
    # 根据 anchor 对齐到目标点：以 layer 视觉中心为文字中心
    dx = {"l": 0, "m": 0.5, "r": 1}[anchor[0]]
    dy = {"t": 0, "m": 0.5, "b": 1, "s": 0.75}[anchor[1]]
    dest_x = x - tw / 2 - pad
    dest_y = y - th / 2 - pad
    if dx == 0: dest_x = x - pad
    elif dx == 1: dest_x = x - tw - pad
    if dy == 0: dest_y = y - pad
    elif dy == 1: dest_y = y - th - pad
    elif dy == 0.75: dest_y = y - th * 0.78 - pad
    # 覆盖式精确对齐：重新按 anchor 定位
    # 使用 textbbox 的 top-left；以上 layer 内文字中心在 (pad+tw/2, pad+th/2)
    center_x_in_layer = pad + tw / 2
    center_y_in_layer = pad + th / 2
    if anchor[0] == "m": dest_x = int(x - center_x_in_layer)
    elif anchor[0] == "l": dest_x = int(x - pad)
    else: dest_x = int(x - tw - pad)
    if anchor[1] == "m": dest_y = int(y - center_y_in_layer)
    elif anchor[1] == "t": dest_y = int(y - pad)
    elif anchor[1] == "b": dest_y = int(y - th - pad)
    else: dest_y = int(y - th * 0.80 - pad)
    paste_region(canvas, layer, dest_x, dest_y)


def text_width(txt, font):
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    b = dummy.textbbox((0, 0), txt, font=font)
    return (b[2] - b[0]) / S


# ---------------------------------------------------------------- background
def make_background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yn = yy / H
    base = np.zeros((H, W, 3), dtype=np.float32)
    stops = [(0.0, (8, 3, 5)), (0.12, (14, 5, 8)), (0.34, (6, 2, 4)), (0.60, (3, 2, 3)), (0.82, (10, 4, 6)), (1.0, (4, 2, 3))]
    pos = [s[0] for s in stops]; cols = [s[1] for s in stops]
    for ch in range(3):
        base[:, :, ch] = np.interp(yn, pos, [c[ch] for c in cols]).astype(np.float32)

    def add_glow(cx, cy, rad, col, power=2.0):
        cxp, cyp = cx * W, cy * H
        rxp = rad * W; ryp = rad * W * 1.25
        d = np.sqrt(((xx - cxp) / rxp) ** 2 + ((yy - cyp) / ryp) ** 2)
        g = np.clip(1 - d, 0, 1) ** power
        for i in range(3):
            base[:, :, i] += g * col[i]

    add_glow(0.06, 0.02, 0.55, (64, 8, 12), 2.6)
    add_glow(0.96, 0.16, 0.50, (52, 6, 10), 2.7)
    add_glow(0.08, 0.92, 0.55, (46, 6, 10), 2.6)
    add_glow(0.94, 0.95, 0.52, (56, 7, 11), 2.5)
    add_glow(0.50, 0.52, 0.90, (5, 2, 3), 2.0)

    xl = xx / S; yl = yy / S

    def silk(y_base, slope, amp, freq, phase, width, strength, col=(188, 24, 32), edge_col=(255, 86, 74), edge=0.55):
        """体积感红绸带：主体明暗褶皱 + 上下边缘亮线 + 横向渐隐。"""
        yc = y_base + slope * (xl - 375) + amp * np.sin(xl * freq + phase) + 0.35 * amp * np.sin(xl * freq * 2.15 + phase * 1.6)
        d = (yl - yc) / width
        body = np.exp(-(d * d) * 1.7)
        fold = 0.55 + 0.45 * np.clip(0.5 + 0.5 * np.sin(d * 3.2 + phase), 0, 1)
        env = np.clip(0.55 + 0.45 * np.sin(xl * 0.0052 + phase * 0.8), 0.14, 1.0)
        base[:, :, :] += (body * fold * strength * env)[:, :, None] * np.array(col, np.float32)
        if edge > 0:
            e1 = np.exp(-((d + 0.86) / 0.10) ** 2)
            e2 = np.exp(-((d - 0.86) / 0.11) ** 2)
            base[:, :, :] += ((e1 * 0.85 + e2 * 0.55) * edge * env)[:, :, None] * np.array(edge_col, np.float32)

    # 顶部红绸扫带（围绕 LOGO 与资料卡背后形成空间）
    silk(78, 0.14, 42, 0.0062, 0.3, 50, 0.62, col=(188, 24, 32), edge=0.78)
    silk(120, 0.10, 34, 0.0082, 1.9, 22, 0.58, col=(224, 30, 38), edge=0.58)
    silk(48, -0.12, 26, 0.011, 3.2, 10, 1.15, col=(255, 92, 80), edge=0.16)
    silk(92, 0.18, 38, 0.0068, 4.1, 5, 0.95, col=(255, 110, 96), edge=0.0)
    # 两侧斜向绸带（在卡片缝隙与边缘露出层次）
    silk(700, 0.58, 46, 0.0042, 1.1, 54, 0.40, col=(160, 20, 28), edge=0.42)
    silk(1010, -0.55, 44, 0.0046, 2.4, 52, 0.38, col=(156, 20, 28), edge=0.40)
    # 底部大波浪红绸（托起底部导航）
    silk(1392, 0.02, 58, 0.0086, 2.5, 58, 0.64, col=(196, 26, 34), edge=0.82)
    silk(1478, -0.12, 52, 0.0104, 0.9, 48, 0.58, col=(214, 30, 38), edge=0.80)
    silk(1340, 0.12, 44, 0.0092, 1.6, 36, 0.40, col=(154, 20, 28), edge=0.42)
    # 亮芯流光
    silk(120, 0.10, 34, 0.0082, 1.9, 3.0, 1.40, col=(255, 126, 112), edge=0.0)
    silk(1470, -0.14, 52, 0.0104, 0.9, 3.2, 1.45, col=(255, 132, 118), edge=0.0)
    silk(1398, 0.03, 56, 0.0086, 2.5, 2.8, 1.20, col=(255, 104, 92), edge=0.0)

    # 细微暗部噪点/烟雾层次
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1, (H // 8, W // 8)).astype(np.float32)
    noise = np.array(Image.fromarray(((noise * 18) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(6)), dtype=np.float32) - 128
    base += noise[:, :, None] * 0.10

    # 暗角
    vx = (xx - W / 2) / (W / 2); vy = (yy - H / 2) / (H / 2)
    v = np.clip(1 - 0.30 * (vx ** 2) - 0.20 * (vy ** 2), 0.55, 1.0)
    base *= v[:, :, None]

    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    return img


def draw_card_art(w=112, h=158, suit="spade", red=False, rot=0, alpha=255):
    """黑曜石质感黑红扑克牌（A♠ / A♥）。"""
    k = S
    cw, ch = int(w * k), int(h * k)
    pad = int(18 * k)
    im = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
    # shadow
    sm = Image.new("L", im.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle([pad, pad + 5 * k, pad + cw, pad + ch + 5 * k], radius=11 * k, fill=150)
    sm = sm.filter(ImageFilter.GaussianBlur(7 * k))
    shl = Image.new("RGBA", im.size, (0, 0, 0, 255)); shl.putalpha(sm); im.alpha_composite(shl)
    # card body
    body = grad_img(cw, ch, [(0, (58, 30, 34, 255)), (0.45, (26, 17, 20, 255)), (1, (11, 8, 10, 255))], "diag")
    body.putalpha(rmask(cw, ch, 11 * k))
    card = Image.new("RGBA", im.size, (0, 0, 0, 0)); card.alpha_composite(body, (pad, pad))
    # border
    bd = Image.new("RGBA", im.size, (0, 0, 0, 0))
    bd_d = ImageDraw.Draw(bd)
    edge = (196, 44, 50, 235) if red else (170, 86, 90, 225)
    bd_d.rounded_rectangle([pad, pad, pad + cw - 1, pad + ch - 1], radius=11 * k, outline=edge, width=int(1.5 * k))
    bd_d.rounded_rectangle([pad + 5 * k, pad + 5 * k, pad + cw - 1 - 5 * k, pad + ch - 1 - 5 * k], radius=8 * k, outline=(255, 210, 200, 26), width=max(1, int(0.8 * k)))
    card.alpha_composite(bd)
    # 高光斜纹
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    sheen = np.clip(1 - np.abs((xx / cw) * 1.3 + (yy / ch) * 1.2 - 0.72) / 0.24, 0, 1) ** 2 * 24
    sh = Image.new("RGBA", (cw, ch), (255, 235, 230, 0)); sh.putalpha(Image.fromarray(sheen.astype(np.uint8), "L"))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), rmask(cw, ch, 11 * k)))
    card.alpha_composite(sh, (pad, pad))

    d = ImageDraw.Draw(card)
    col = (235, 60, 68, 255) if red else (236, 222, 212, 255)
    sym = "♥" if red else "♠"
    # top-left rank
    d.text((pad + 12 * k, pad + 8 * k), "A", font=F(FONT_ARIAL_B, 25 * k / S), fill=col)
    d.text((pad + 13 * k, pad + 34 * k), sym, font=F(FONT_UNI, 20 * k / S), fill=col)
    # large center suit watermark
    wm = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wm)
    wd.text((cw // 2, ch // 2 + 4 * k), sym, font=F(FONT_UNI, 70 * k / S), fill=(col[0], col[1], col[2], 132), anchor="mm")
    # clip watermark
    wm.putalpha(ImageChops.multiply(wm.getchannel("A"), rmask(cw, ch, 9 * k)))
    card.alpha_composite(wm, (pad, pad))
    # rotated
    if rot:
        card = card.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 255:
        card.putalpha(card.getchannel("A").point(lambda v: int(v * alpha / 255)))
    return card


def draw_chip(canvas, cx, cy, rx=52, ry=23, thick=18, tone="red", show_ng=False, rot=0.0):
    """3D 写实质感 NG 筹码：高光斜面嵌块 + 透明红宝石侧壁 + 黑亮标签盘 + 红色轮廓泛光。"""
    k = S * 2
    pad = 16.0
    W = int((2 * rx + 2 * pad) * k); H = int((2 * ry + thick + 2 * pad + 8) * k)
    ox = (rx + pad) * k; oy = (ry + pad) * k
    rxp, ryp, th = rx * k, ry * k, thick * k
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xx - ox; dy = yy - oy

    # ---------- 侧壁遮罩与着色 ----------
    u = dx / rxp
    inside_x = np.abs(u) <= 1.0
    sq = np.sqrt(np.clip(1 - u * u, 0, 1))
    y_top = oy + ryp * sq
    y_bot = y_top + th
    side_m = inside_x & (yy >= y_top) & (yy <= y_bot)
    v = np.clip((yy - y_top) / th, 0, 1)
    p = np.arccos(np.clip(u, -1, 1)) / math.pi
    nb = 9
    q = (p + rot) * nb
    bi = np.floor(q).astype(np.int32)
    fr = q - bi
    groove = (fr < 0.12) | (fr > 0.88)
    if tone == "black":
        pal = ["black", "red", "silver", "black", "red", "dark", "black", "silver", "red"]
    else:
        pal = ["silver", "red", "dark", "red", "red", "black", "red", "silver", "dark"]
    PAL = {
        "silver": (232, 224, 216), "red": (198, 26, 32), "black": (34, 18, 20),
        "dark": (92, 14, 20), "darkred": (120, 18, 24),
    }
    base = np.zeros((H, W, 3), np.float32)
    for i, name in enumerate(pal):
        m = (bi % len(pal)) == i
        c = PAL[name]
        for ch in range(3):
            base[:, :, ch][m] = c[ch]
    # 横向圆柱光（左上主光）+ 纵向明暗
    hl = 0.46 + 0.85 * np.exp(-(((u + 0.22) / 0.52) ** 2))
    vgrad = 1.16 - 0.62 * v
    rgb = base * (hl * vgrad)[..., None]
    # 红色次表面透光（中段红宝石感）
    sub = np.exp(-(((v - 0.55) / 0.30) ** 2)) * np.exp(-(((p - 0.5) / 0.4) ** 2)) * 36
    rgb[:, :, 0] += sub
    # 竖向镜面高光条
    spec1 = np.exp(-(((p - 0.28) / 0.055) ** 2)) * (1.05 - 0.45 * v)
    spec2 = np.exp(-(((p - 0.63) / 0.040) ** 2)) * (0.62 - 0.28 * v)
    rgb += (spec1 + spec2)[..., None] * np.array([255, 226, 214], np.float32)
    # 块顶倒角亮边 / 底边压暗
    rgb += np.exp(-((v / 0.075) ** 2))[..., None] * np.array([255, 208, 192], np.float32) * 0.55
    rgb *= (1.0 - np.clip((v - 0.84) / 0.16, 0, 1) * 0.62)[..., None]
    # 凹槽压黑
    rgb *= np.where(groove, 0.16, 1.0)[..., None]

    # ---------- 顶面 ----------
    ex = dx / rxp; ey = dy / ryp
    er = np.sqrt(ex * ex + ey * ey)
    top_m = er <= 1.0
    ang = np.arctan2(ey, ex) + math.pi
    pt = ang / (2 * math.pi)
    nt = 16
    qt = (pt + rot * 0.7 + 0.03) * nt
    bt = np.floor(qt).astype(np.int32)
    frt = qt - bt
    ring_m = top_m & (er > 0.835)
    groovet = (frt < 0.09) | (frt > 0.91)
    if tone == "black":
        pal_t = ["black", "red", "black", "silver", "black", "red", "dark"]
    else:
        pal_t = ["red", "dark", "red", "silver", "red", "black", "red"]
    ring_rgb = np.zeros((H, W, 3), np.float32)
    for i, name in enumerate(pal_t):
        m = (bt % len(pal_t)) == i
        c = PAL[name]
        for ch in range(3):
            ring_rgb[:, :, ch][m] = c[ch]
    light = 0.62 + 0.55 * np.exp(-(((ex + 0.25) / 0.60) ** 2 + ((ey + 0.45) / 0.55) ** 2))
    ring_col = ring_rgb * light[..., None]
    # 外沿亮边（左上强，右下红边光）
    rim_spec = np.exp(-(((er - 0.955) / 0.028) ** 2)) * np.clip(-(ex * 0.55 + ey * 0.83), 0, 1) * 0.9
    rim_red = np.exp(-(((er - 0.93) / 0.045) ** 2)) * np.clip(ex * 0.55 + ey * 0.83, 0, 1) * 95
    ring_col += rim_spec[..., None] * np.array([255, 240, 228], np.float32)
    ring_col[:, :, 0] += rim_red
    # 块内侧压暗
    ring_col *= (0.58 + 0.42 * np.clip((er - 0.835) / 0.12, 0, 1))[..., None]
    ring_col *= np.where(groovet, 0.14, 1.0)[..., None]

    # 内场（深黑红亮面）
    inner = np.zeros((H, W, 3), np.float32)
    rad = np.clip(er / 0.80, 0, 1)
    inner[:, :, 0] = 16 + rad * 30
    inner[:, :, 1] = 8 + rad * 4
    inner[:, :, 2] = 11 + rad * 6
    # 内圈左上新月高光
    cres = np.exp(-(((er - 0.73) / 0.05) ** 2)) * np.clip(-(ex * 0.5 + ey * 0.86), 0, 1) * 0.55
    inner += cres[..., None] * np.array([255, 216, 200], np.float32)
    # 标签盘（r<=0.60 黑镜面）
    lab_m = top_m & (er <= 0.60)
    lab = np.zeros((H, W, 3), np.float32)
    lr = np.clip(er / 0.60, 0, 1)
    lab[:, :, 0] = 20 - lr * 6
    lab[:, :, 1] = 12 - lr * 4
    lab[:, :, 2] = 15 - lr * 4
    lhi = np.exp(-(((ex + 0.22) / 0.34) ** 2 + ((ey + 0.30) / 0.26) ** 2))
    lab += lhi[..., None] * np.array([38, 32, 34], np.float32)
    # 标签盘外环：银环 + 红发光环
    red_ring = np.exp(-(((er - 0.565) / 0.022) ** 2))
    lab += red_ring[..., None] * np.array([235, 44, 36], np.float32) * 0.95
    sil_ring = np.exp(-(((er - 0.625) / 0.016) ** 2))
    lab += sil_ring[..., None] * np.array([224, 210, 200], np.float32) * 0.85
    lab *= (er <= 0.66)[..., None] * 1.0 + (1 - (er <= 0.66)[..., None]) * 0.0

    # 合成颜色
    col = np.zeros((H, W, 3), np.float32)
    col[side_m] = rgb[side_m]
    col[top_m] = inner[top_m]
    col[ring_m] = ring_col[ring_m]
    col[lab_m] = lab[lab_m]
    alpha = (side_m | top_m).astype(np.float32) * 255

    rgba = np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA")

    # ---------- NG 斜体字（N 银白 / G 亮红） ----------
    if show_ng:
        fs = max(1, int(rxp * 0.31))
        f = enBlk(fs)
        tw = int(rxp * 0.95); thh = int(ryp * 1.05)
        t = Image.new("RGBA", (tw, thh), (0, 0, 0, 0))
        td0 = ImageDraw.Draw(t)
        cx0 = tw * 0.5; cy0 = thh * 0.5
        wN = td0.textlength("N", font=f)
        wG = td0.textlength("G", font=f)
        gap = -fs * 0.04
        tot = wN + wG + gap
        xN = cx0 - tot / 2 + wN / 2
        xG = cx0 - tot / 2 + wN + gap + wG / 2
        # G 红色发光层
        gl = Image.new("RGBA", (tw, thh), (0, 0, 0, 0))
        ImageDraw.Draw(gl).text((xG, cy0 + fs * 0.03), "G", font=f, fill=(255, 46, 34, 235), anchor="mm")
        gl = gl.filter(ImageFilter.GaussianBlur(max(1, int(fs * 0.10))))
        t.alpha_composite(gl)
        # 立体暗影
        td0.text((xN + fs * 0.04, cy0 + fs * 0.07), "N", font=f, fill=(4, 2, 3, 245), anchor="mm")
        td0.text((xG + fs * 0.04, cy0 + fs * 0.07), "G", font=f, fill=(36, 4, 6, 245), anchor="mm")
        # N 银白 / G 亮红
        td0.text((xN, cy0), "N", font=f, fill=(236, 232, 228, 255), anchor="mm",
                 stroke_width=max(1, int(fs * 0.028)), stroke_fill=(104, 96, 94, 255))
        td0.text((xG, cy0), "G", font=f, fill=(255, 66, 52, 255), anchor="mm",
                 stroke_width=max(1, int(fs * 0.032)), stroke_fill=(255, 156, 128, 255))
        # 斜切 + 纵向压扁（贴面透视）
        sy = 0.74
        shear = 0.20
        oy_t = thh * (1 - sy) * 0.5
        t = t.transform((tw, thh), Image.AFFINE,
                        (1, shear, -shear * thh * 0.58, 0, 1.0 / sy, -oy_t / sy),
                        resample=Image.BICUBIC)
        im.alpha_composite(t, (int(ox - tw / 2), int(oy - thh / 2 - ryp * 0.02)))

    # ---------- 红色轮廓泛光（合成到区域） ----------
    a_ch = im.getchannel("A")
    glow_a = a_ch.filter(ImageFilter.GaussianBlur(3.2 * k))
    glow = Image.new("RGBA", im.size, (255, 34, 26, 0))
    glow.putalpha(ImageChops.multiply(glow_a, Image.new("L", im.size, 130)))
    base_im = Image.new("RGBA", im.size, (0, 0, 0, 0))
    base_im.alpha_composite(glow)
    # 接触阴影
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).ellipse([ox - rxp * 0.94, oy + th - ryp * 0.2, ox + rxp * 0.94, oy + th + ryp * 0.8], fill=150)
    sh = sh.filter(ImageFilter.GaussianBlur(4.5 * k))
    shl = Image.new("RGBA", im.size, (0, 0, 0, 255)); shl.putalpha(sh)
    base_im.alpha_composite(shl)
    base_im.alpha_composite(im)

    out = base_im.resize((W // 2, H // 2), Image.LANCZOS)
    px = int(round((cx - (rx + pad)) * S)); py = int(round((cy - (ry + pad)) * S))
    paste_region(canvas, out, px, py)


def _card_shell(w=108, h=152, border_outer=(188, 74, 78, 235), border_inner=(255, 214, 198, 26), red_glow=False):
    """黑曜石卡壳：圆角、金属暗红边、斜向玻璃高光、柔和投影。"""
    k = S
    cw, ch = int(w * k), int(h * k)
    pad = int(18 * k)
    im = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
    # shadow
    sm = Image.new("L", im.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle([pad, pad + 5 * k, pad + cw, pad + ch + 5 * k], radius=11 * k, fill=160)
    sm = sm.filter(ImageFilter.GaussianBlur(7 * k))
    shl = Image.new("RGBA", im.size, (0, 0, 0, 255)); shl.putalpha(sm); im.alpha_composite(shl)
    # body
    body = grad_img(cw, ch, [(0, (64, 34, 38, 255)), (0.42, (30, 20, 23, 255)), (1, (12, 9, 11, 255))], "diag")
    if red_glow:
        arr = np.array(body, dtype=np.float32)
        yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
        g = np.exp(-(((xx / cw - 0.55) / 0.42) ** 2 + ((yy / ch - 0.48) / 0.42) ** 2))
        arr[:, :, 0] += g * 72; arr[:, :, 1] += g * 10; arr[:, :, 2] += g * 14
        body = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    body.putalpha(rmask(cw, ch, 11 * k))
    card = Image.new("RGBA", im.size, (0, 0, 0, 0)); card.alpha_composite(body, (pad, pad))
    # borders
    bd = Image.new("RGBA", im.size, (0, 0, 0, 0)); bd_d = ImageDraw.Draw(bd)
    bd_d.rounded_rectangle([pad, pad, pad + cw - 1, pad + ch - 1], radius=11 * k, outline=border_outer, width=int(1.7 * k))
    bd_d.rounded_rectangle([pad + 5 * k, pad + 5 * k, pad + cw - 1 - 5 * k, pad + ch - 1 - 5 * k], radius=8 * k, outline=border_inner, width=max(1, int(0.8 * k)))
    card.alpha_composite(bd)
    # glass sheen
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    sheen = np.clip(1 - np.abs((xx / cw) * 1.25 + (yy / ch) * 1.15 - 0.70) / 0.24, 0, 1) ** 2 * 30
    sh = Image.new("RGBA", (cw, ch), (255, 238, 232, 0)); sh.putalpha(Image.fromarray(sheen.astype(np.uint8), "L"))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), rmask(cw, ch, 11 * k)))
    card.alpha_composite(sh, (pad, pad))
    return card, pad, cw, ch


def _card_grad_text(card, pad, cw, ch, xy, txt, font, stops, stroke_col=(250, 212, 150, 255), stroke_w=1.6, extrude=(54, 8, 12, 255), anchor="mm"):
    """在卡面上绘制带描边的渐变字。"""
    k = S
    size = card.size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # extrude/shadow
    d.text((xy[0] + int(1.2 * k), xy[1] + int(2.0 * k)), txt, font=font, fill=(0, 0, 0, 190), anchor=anchor, stroke_width=int(stroke_w * k), stroke_fill=(0, 0, 0, 190))
    d.text((xy[0] + int(0.8 * k), xy[1] + int(1.0 * k)), txt, font=font, fill=extrude, anchor=anchor, stroke_width=int(stroke_w * k), stroke_fill=extrude)
    # stroke
    d.text(xy, txt, font=font, fill=stroke_col, anchor=anchor, stroke_width=int(stroke_w * k), stroke_fill=stroke_col)
    card.alpha_composite(layer)
    # gradient fill mask
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).text(xy, txt, font=font, fill=255, anchor=anchor)
    mb = mask.getbbox()
    if not mb:
        return
    grad = grad_img(cw, ch, stops, "v")
    full = Image.new("RGBA", size, (0, 0, 0, 0))
    full.alpha_composite(grad, (pad, pad))
    full.putalpha(ImageChops.multiply(full.getchannel("A"), mask))
    card.alpha_composite(full)


def _paper_card_shell(w=108, h=152, border_outer=(198, 172, 132, 245), border_inner=(214, 52, 54, 120), joker=False):
    """正常扑克牌牌面：米白纸面 + 细边框 + 柔和投影。"""
    k = S
    cw, ch = int(w * k), int(h * k)
    pad = int(18 * k)
    im = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
    # shadow
    sm = Image.new("L", im.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle([pad, pad + 5 * k, pad + cw, pad + ch + 5 * k], radius=11 * k, fill=165)
    sm = sm.filter(ImageFilter.GaussianBlur(8 * k))
    shl = Image.new("RGBA", im.size, (0, 0, 0, 255)); shl.putalpha(sm); im.alpha_composite(shl)
    # ivory paper face
    body = grad_img(cw, ch, [(0, (255, 252, 244, 255)), (0.45, (248, 241, 228, 255)), (1, (228, 217, 200, 255))], "diag")
    # subtle paper grain + gentle warm tint
    arr = np.array(body, dtype=np.float32)
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    if joker:
        g = np.exp(-(((xx / cw - 0.5) / 0.45) ** 2 + ((yy / ch - 0.5) / 0.45) ** 2))
        arr[:, :, 0] = np.clip(arr[:, :, 0] + g * 4, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] - g * 10, 0, 255)
    rng = np.random.default_rng(11 if joker else 5)
    noise = rng.normal(0, 1, (ch // 2, cw // 2)).astype(np.float32)
    noise = np.array(Image.fromarray(np.clip(noise * 16 + 128, 0, 255).astype(np.uint8)).resize((cw, ch), Image.BILINEAR).filter(ImageFilter.GaussianBlur(0.7 * k)), dtype=np.float32) - 128
    arr += noise[:, :, None] * 0.07
    body = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    body.putalpha(rmask(cw, ch, 11 * k))
    card = Image.new("RGBA", im.size, (0, 0, 0, 0)); card.alpha_composite(body, (pad, pad))
    # outline & inner frame
    bd = Image.new("RGBA", im.size, (0, 0, 0, 0)); bd_d = ImageDraw.Draw(bd)
    bd_d.rounded_rectangle([pad, pad, pad + cw - 1, pad + ch - 1], radius=11 * k, outline=border_outer, width=int(1.8 * k))
    bd_d.rounded_rectangle([pad + 5 * k, pad + 5 * k, pad + cw - 1 - 5 * k, pad + ch - 1 - 5 * k], radius=8 * k, outline=border_inner, width=max(1, int(0.9 * k)))
    card.alpha_composite(bd)
    # 纸面斜向柔光
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    sheen = np.clip(1 - np.abs((xx / cw) * 1.2 + (yy / ch) * 1.05 - 0.66) / 0.28, 0, 1) ** 2 * 38
    sh = Image.new("RGBA", (cw, ch), (255, 255, 252, 0)); sh.putalpha(Image.fromarray(sheen.astype(np.uint8), "L"))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), rmask(cw, ch, 11 * k)))
    card.alpha_composite(sh, (pad, pad))
    return card, pad, cw, ch


def _card_grad_text(card, pad, cw, ch, xy, txt, font, stops, stroke_col=(250, 212, 150, 255), stroke_w=1.6, extrude=(54, 8, 12, 255), anchor="mm"):
    """在卡面上绘制带描边的渐变字（按文字 bbox 局部取渐变，保持字形完整）。"""
    k = S
    size = card.size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # 投影 + 细立体挤出
    d.text((xy[0] + int(0.8 * k), xy[1] + int(2.0 * k)), txt, font=font, fill=(96, 46, 42, 120), anchor=anchor, stroke_width=int(stroke_w * k), stroke_fill=(96, 46, 42, 110))
    d.text((xy[0] + int(0.4 * k), xy[1] + int(0.9 * k)), txt, font=font, fill=extrude, anchor=anchor, stroke_width=int(stroke_w * k), stroke_fill=extrude)
    # 描边
    d.text(xy, txt, font=font, fill=stroke_col, anchor=anchor, stroke_width=int(stroke_w * k), stroke_fill=stroke_col)
    card.alpha_composite(layer)
    # 渐变填充
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).text(xy, txt, font=font, fill=255, anchor=anchor)
    mb = mask.getbbox()
    if not mb:
        return
    mw, mh = mb[2] - mb[0], mb[3] - mb[1]
    grad = grad_img(mw, mh, stops, "v")
    full = Image.new("RGBA", size, (0, 0, 0, 0))
    full.alpha_composite(grad, (mb[0], mb[1]))
    full.putalpha(ImageChops.multiply(full.getchannel("A"), mask))
    card.alpha_composite(full)


def _corner_index_tile(txt, sym, col, fs_num=26, fs_sym=18):
    """角标（数字/字 + 花色），用于右下角旋转 180 度。"""
    k = S
    w, h = int(26 * k), int(46 * k)
    tile = Image.new("RGBA", (w, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.text((w // 2, int(11 * k)), txt, font=enB(fs_num) if len(txt) == 1 and txt.isdigit() else cjkB(fs_num), fill=col, anchor="mm")
    d.text((w // 2, int(34 * k)), sym, font=uni(fs_sym), fill=col, anchor="mm")
    tile = tile.crop((0, 0, w, h))
    return tile.rotate(180, expand=True)


def draw_heart3_card(w=108, h=152, rot=-15):
    """红桃 3：正常白色扑克牌（红色 3 和三颗红桃）。"""
    k = S
    card, pad, cw, ch = _paper_card_shell(w, h, border_outer=(214, 196, 166, 250), border_inner=(224, 56, 60, 110))
    d = ImageDraw.Draw(card)
    red = (230, 34, 44, 255)
    red_deep = (176, 20, 30, 255)
    # 左上角标
    d.text((pad + 11 * k, pad + 6 * k), "3", font=enB(27), fill=red, stroke_width=int(0.4 * k), stroke_fill=red_deep)
    d.text((pad + 12 * k, pad + 33 * k), "♥", font=uni(19), fill=red)
    # 右下角标（倒置）
    tile = _corner_index_tile("3", "♥", red, 27, 19)
    card.alpha_composite(tile, (pad + cw - tile.width - int(5 * k), pad + ch - tile.height - int(3 * k)))
    d = ImageDraw.Draw(card)
    # 三颗红桃：上中下排列
    for (cyf, fs) in [(0.285, 33), (0.50, 39), (0.715, 33)]:
        cx = pad + cw // 2
        cy = pad + int(ch * cyf)
        # 柔和浮影
        d.text((cx + int(0.8 * k), cy + int(1.8 * k)), "♥", font=uni(fs), fill=(150, 70, 66, 70), anchor="mm")
        d.text((cx, cy), "♥", font=uni(fs), fill=red, anchor="mm", stroke_width=max(1, int(0.4 * k)), stroke_fill=red_deep)
        # 高光点
        d.ellipse([cx - int(fs * 0.30 * k), cy - int(fs * 0.30 * k), cx - int(fs * 0.20 * k), cy - int(fs * 0.20 * k)], fill=(255, 206, 196, 170))
    if rot:
        card = card.rotate(rot, resample=Image.BICUBIC, expand=True)
    return card


def _vertical_joker_strip(col=(226, 32, 36, 255), font_size=14, step=14.6):
    """竖排红色 JOKER 字条（用于大鬼牌左侧正向 / 右侧倒置）。"""
    k = S
    w = int(22 * k)
    top = int(3.5 * k)
    step_px = int(step * k)
    h = top * 2 + step_px * 5
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    f = enB(font_size)
    for i, ch in enumerate("JOKER"):
        cy = top + step_px * i + step_px // 2
        d.text((w // 2, cy), ch, font=f, fill=col, anchor="mm")
    return tile


def draw_joker_card(w=108, h=152, rot=9):
    """大鬼牌：参照经典扑克牌——白底、左侧竖排红色 JOKER、右侧倒置 JOKER、中间彩色小丑。"""
    k = S
    card, pad, cw, ch = _paper_card_shell(w, h, border_outer=(196, 188, 190, 250), border_inner=(214, 206, 208, 130), joker=False)
    # 中间彩色小丑插画
    art_path = os.path.join(SRC, "joker_art.png")
    art = Image.open(art_path).convert("RGBA")
    aw, ah = int(61 * k), int(107 * k)
    art = art.resize((aw, ah), Image.LANCZOS)
    ax = pad + (cw - aw) // 2
    ay = pad + int(22 * k)
    card.alpha_composite(art, (ax, ay))
    # 左侧竖排 JOKER
    strip = _vertical_joker_strip(col=(224, 30, 34, 255), font_size=14, step=14.7)
    card.alpha_composite(strip, (pad + int(3.5 * k), pad + int(12 * k)))
    # 右侧倒置 JOKER
    strip_inv = strip.rotate(180)
    card.alpha_composite(strip_inv, (pad + cw - strip_inv.width - int(3.5 * k), pad + ch - strip_inv.height - int(11 * k)))
    if rot:
        card = card.rotate(rot, resample=Image.BICUBIC, expand=True)
    return card


def draw_bg_decor(canvas, ox=0.0, oy=0.0):
    """左下角 3D 写实 NG 筹码：左侧高叠 + 右前矮叠（前景叠压、红宝石高光、自然旋转错位）。"""
    # 后左高叠（5 枚，最上为深色 NG 筹码）
    back_tones = ["red", "red", "black", "red", "black"]
    back_rot = [0.03, 0.14, 0.07, 0.19, 0.10]
    back_dx = [0.0, 1.4, -0.8, 1.0, -0.4]
    for i in range(5):
        draw_chip(canvas, ox + 50 + back_dx[i], oy + 1436 - i * 17.0, 51, 22.5, 18, tone=back_tones[i],
                  show_ng=(i == 4), rot=back_rot[i])
    # 前右矮叠（3 枚，最上亮红 NG 筹码）
    front_tones = ["red", "red", "red"]
    front_rot = [0.02, 0.13, 0.08]
    front_dx = [0.0, -1.2, 0.6]
    for i in range(3):
        draw_chip(canvas, ox + 92 + front_dx[i], oy + 1440 - i * 17.5, 54, 24.0, 19, tone=front_tones[i],
                  show_ng=(i == 2), rot=front_rot[i])


# ---------------------------------------------------------------- icons
def draw_icon_lightning(canvas, cx, cy, size=20, col=(255, 224, 184, 255)):
    pts = [(0.62, -1.0), (-0.55, 0.10), (-0.06, 0.10), (-0.34, 1.0), (0.62, -0.18), (0.12, -0.18)]
    k = size * S / 2.0
    pts = [(cx * S + x * k, cy * S + y * k) for x, y in pts]
    pad = int(size * S + 20)
    loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    pts2 = [(x - (cx * S - pad), y - (cy * S - pad)) for x, y in pts]
    ImageDraw.Draw(loc).polygon(pts2, fill=col)
    paste_region(canvas, loc, int(cx * S - pad), int(cy * S - pad))


def draw_icon_sliders(canvas, cx, cy):
    pad = int(36 * S); loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(loc)
    ox = pad; oy = pad
    col = (244, 232, 222, 255); gold = (243, 196, 122, 255)
    ys = [-12, 0, 12]
    knobs = [-8, 8, -4]
    for y, kx in zip(ys, knobs):
        d.line([(ox - 16 * S, oy + y * S), (ox + 16 * S, oy + y * S)], fill=col, width=int(2.4 * S))
        d.ellipse([ox + kx * S - 4.2 * S, oy + y * S - 4.2 * S, ox + kx * S + 4.2 * S, oy + y * S + 4.2 * S], fill=(40, 20, 22, 255), outline=gold, width=int(2.2 * S))
    paste_region(canvas, loc, int(cx * S - pad), int(cy * S - pad))


def draw_icon_trophy(canvas, cx, cy, col=(248, 208, 134, 255)):
    pad = int(22 * S); loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(loc)
    ox = pad; oy = pad
    # bowl
    d.pieslice([ox - 11 * S, oy - 13 * S, ox + 11 * S, oy + 7 * S], 0, 180, fill=col)
    d.rectangle([ox - 11 * S, oy - 13 * S, ox + 11 * S, oy - 5 * S], fill=col)
    # handles
    d.arc([ox - 18 * S, oy - 12 * S, ox - 6 * S, oy + 1 * S], 90, 270, fill=col, width=int(2.2 * S))
    d.arc([ox + 6 * S, oy - 12 * S, ox + 18 * S, oy + 1 * S], 270, 90, fill=col, width=int(2.2 * S))
    # stem & base
    d.rectangle([ox - 2.5 * S, oy + 5 * S, ox + 2.5 * S, oy + 11 * S], fill=col)
    d.rounded_rectangle([ox - 10 * S, oy + 11 * S, ox + 10 * S, oy + 15 * S], radius=2 * S, fill=col)
    paste_region(canvas, loc, int(cx * S - pad), int(cy * S - pad))


def draw_icon_coin(canvas, cx, cy, r=17, star=True):
    k = S; pad = int((r + 8) * k)
    loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(loc); ox = oy = pad
    d.ellipse([ox - r * k, oy - r * k, ox + r * k, oy + r * k], fill=(118, 22, 24, 255), outline=(245, 198, 118, 235), width=int(2.2 * k))
    d.ellipse([ox - (r - 5) * k, oy - (r - 5) * k, ox + (r - 5) * k, oy + (r - 5) * k], fill=(212, 48, 48, 255), outline=(255, 214, 150, 160), width=int(1.2 * k))
    if star:
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rr = (r - 8) * k if i % 2 == 0 else (r - 14) * k
            pts.append((ox + math.cos(ang) * rr, oy + math.sin(ang) * rr))
        d.polygon(pts, fill=(255, 220, 140, 255))
    paste_region(canvas, loc, int(cx * k - pad), int(cy * k - pad))


def draw_icon_diamond(canvas, cx, cy, r=16):
    k = S; pad = int((r + 8) * k)
    loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(loc); ox = oy = pad
    # gem facets
    top = oy - r * 0.72 * k; mid = oy - r * 0.15 * k; bot = oy + r * 0.9 * k
    d.polygon([(ox - r * 0.82 * k, mid), (ox - r * 0.48 * k, top), (ox + r * 0.48 * k, top), (ox + r * 0.82 * k, mid), (ox, bot)], fill=(112, 190, 224, 255))
    d.polygon([(ox - r * 0.48 * k, top), (ox + r * 0.48 * k, top), (ox + r * 0.25 * k, mid), (ox - r * 0.25 * k, mid)], fill=(206, 242, 255, 240))
    d.polygon([(ox - r * 0.82 * k, mid), (ox - r * 0.25 * k, mid), (ox, bot)], fill=(74, 156, 196, 255))
    d.polygon([(ox + r * 0.82 * k, mid), (ox + r * 0.25 * k, mid), (ox, bot)], fill=(56, 132, 174, 255))
    d.line([(ox - r * 0.82 * k, mid), (ox + r * 0.82 * k, mid)], fill=(238, 250, 255, 180), width=int(1.0 * k))
    paste_region(canvas, loc, int(cx * k - pad), int(cy * k - pad))


def draw_icon_copy(canvas, cx, cy, size=15):
    k = S; pad = int((size + 8) * k)
    loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(loc); ox = oy = pad
    col = (172, 154, 150, 235)
    d.rounded_rectangle([ox - size * 0.55 * k, oy - size * 0.55 * k, ox + size * 0.55 * k, oy + size * 0.55 * k], radius=2.5 * k, outline=col, width=int(1.6 * k))
    d.rounded_rectangle([ox - size * 0.95 * k, oy - size * 0.25 * k, ox + size * 0.15 * k, oy + size * 0.95 * k], radius=2.5 * k, fill=(18, 12, 14, 255), outline=col, width=int(1.6 * k))
    paste_region(canvas, loc, int(cx * k - pad), int(cy * k - pad))


def draw_nav_icon(canvas, kind, cx, cy, col=(238, 226, 218, 255), scale=1.0):
    k = S * scale; pad = int(36 * k)
    loc = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(loc); ox = oy = pad
    w = int(2.6 * k)
    # 先画一层暗影增加层次
    def stroke(off=(0, 1.6 * k), c=(0, 0, 0, 120)):
        return 0
    if kind == "service":
        # 对话气泡
        d.rounded_rectangle([ox - 17 * k, oy - 14 * k, ox + 17 * k, oy + 11 * k], radius=10 * k, fill=(28, 18, 20, 255), outline=col, width=w)
        d.polygon([(ox - 8 * k, oy + 9 * k), (ox - 12 * k, oy + 19 * k), (ox + 2 * k, oy + 10 * k)], fill=(28, 18, 20, 255), outline=col, width=int(2.2 * k))
        d.line([(ox - 8 * k, oy - 2 * k), (ox + 8 * k, oy - 2 * k)], fill=(242, 196, 122, 255), width=int(2.2 * k))
    elif kind == "club":
        # 双人
        for sx, sy, r in [(-8, -4, 7), (9, -2, 6)]:
            d.ellipse([ox + (sx - r) * k, oy + (sy - r) * k, ox + (sx + r) * k, oy + (sy + r) * k], outline=col, width=w)
        d.arc([ox - 23 * k, oy + 4 * k, ox + 3 * k, oy + 30 * k], 190, 350, fill=col, width=w)
        d.arc([ox - 6 * k, oy + 7 * k, ox + 23 * k, oy + 32 * k], 190, 355, fill=(242, 196, 122, 255), width=w)
    elif kind == "promo":
        # 喇叭
        d.polygon([(ox - 17 * k, oy - 7 * k), (ox - 5 * k, oy - 7 * k), (ox + 12 * k, oy - 17 * k), (ox + 12 * k, oy + 15 * k), (ox - 5 * k, oy + 7 * k), (ox - 17 * k, oy + 7 * k)], fill=(28, 18, 20, 255), outline=col, width=w)
        d.arc([ox + 10 * k, oy - 12 * k, ox + 26 * k, oy + 12 * k], -55, 55, fill=(242, 196, 122, 255), width=w)
        d.line([(ox - 10 * k, oy + 8 * k), (ox - 8 * k, oy + 18 * k)], fill=col, width=w)
    elif kind == "mine":
        d.ellipse([ox - 8 * k, oy - 17 * k, ox + 8 * k, oy - 1 * k], outline=col, width=w)
        d.arc([ox - 18 * k, oy + 1 * k, ox + 18 * k, oy + 36 * k], 195, 345, fill=col, width=w)
    # 统一投影 + 轻微金属高光，让图标更立体
    am = loc.getchannel("A")
    shm = Image.new("L", loc.size, 0); shm.paste(am, (0, int(2.0 * k)))
    shm = shm.filter(ImageFilter.GaussianBlur(2.2 * k)).point(lambda v: int(v * 0.62))
    shl = Image.new("RGBA", loc.size, (0, 0, 0, 255)); shl.putalpha(shm)
    out = Image.new("RGBA", loc.size, (0, 0, 0, 0)); out.alpha_composite(shl); out.alpha_composite(loc)
    hl = ImageChops.offset(am, 0, -int(1.0 * k))
    rim = ImageChops.subtract(am, hl).point(lambda v: int(v * 0.55))
    rl = Image.new("RGBA", loc.size, (255, 226, 210, 255)); rl.putalpha(rim)
    out.alpha_composite(rl)
    paste_region(canvas, out, int(cx * S - pad), int(cy * S - pad))


# ---------------------------------------------------------------- logo 3D
def emblem_3d(canvas, cx, cy, width):
    """从应用图标母版提取 NG 徽标，重建为清晰、锐利的红色金属立体字。"""
    master = Image.open(MASTER).convert("RGB")
    crop = master.crop((146, 208, 878, 586))  # 732x378
    arr = np.array(crop).astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    # 只取母版中的红色图形（R 通道高、黑底低），阈值化后边缘非常干净
    score = r - 0.42 * np.maximum(g, b)
    alpha0 = np.clip((score - 60.0) / 55.0, 0, 1)
    m0 = Image.fromarray((alpha0 * 255).astype(np.uint8), "L")
    target_w = int(round(width * S))
    target_h = int(round(width * 378 / 732 * S))
    m = m0.resize((target_w, target_h), Image.LANCZOS)
    # 对 alpha 做对比度收紧，去除缩放带来的朦胧边缘，保留 1px 抗锯齿
    ma = np.array(m, dtype=np.float32) / 255.0
    ma = np.clip((ma - 0.36) / 0.28, 0, 1)
    m = Image.fromarray((ma * 255).astype(np.uint8), "L")

    # 竖向金属红渐变（上亮下深，保持高饱和）
    grad = grad_img(target_w, target_h, [
        (0.0, (255, 196, 172, 255)),
        (0.16, (255, 116, 102, 255)),
        (0.48, (248, 48, 48, 255)),
        (0.78, (212, 26, 34, 255)),
        (1.0, (150, 14, 22, 255)),
    ], "v")
    # 斜向高光带
    yy, xx = np.mgrid[0:target_h, 0:target_w].astype(np.float32)
    band = np.exp(-(((xx / target_w * 0.7 + yy / target_h * 0.65) - 0.42) / 0.16) ** 2) * 62
    ga = np.array(grad, dtype=np.float32)
    ga[:, :, :3] = np.clip(ga[:, :, :3] + band[:, :, None], 0, 255)
    grad = Image.fromarray(ga.astype(np.uint8), "RGBA")
    grad.putalpha(m)

    pad = int(max(10, width * 0.07) * S)
    ow = target_w + pad * 2; oh = target_h + pad * 2
    loc = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    ox = oy = pad
    # 柔和红色背光（仅垫在字后，不覆盖字面）
    gl = Image.new("L", (ow, oh), 0); gl.paste(m, (ox, oy))
    gl = gl.filter(ImageFilter.GaussianBlur(max(2, width * 0.045) * S)).point(lambda v: int(v * 0.34))
    gll = Image.new("RGBA", (ow, oh), (255, 40, 38, 255)); gll.putalpha(gl); loc.alpha_composite(gll)
    # 深红描边/投影（沿字形外扩 1.2px，保证边缘清晰）
    outline_r = max(1, int(round(1.1 * S)))
    out_l = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    for dx in range(-outline_r, outline_r + 1):
        for dy in range(-outline_r, outline_r + 1):
            if dx * dx + dy * dy <= outline_r * outline_r:
                ex = Image.new("RGBA", (ow, oh), (58, 6, 10, 255)); ex.putalpha(Image.new("L", (ow, oh), 0)); 
                tmp = Image.new("L", (ow, oh), 0); tmp.paste(m, (ox + dx, oy + dy))
                ex.putalpha(tmp)
                out_l.alpha_composite(ex)
    loc.alpha_composite(out_l)
    # 立体挤出（右下 2px）
    depth = max(1, int(round(width * 0.022 * S)))
    for i in range(depth, 0, -1):
        ex = Image.new("RGBA", (ow, oh), (96, 10, 16, 255))
        tmp = Image.new("L", (ow, oh), 0); tmp.paste(m, (ox + i, oy + i))
        ex.putalpha(tmp)
        loc.alpha_composite(ex)
    # 主字面
    loc.alpha_composite(grad, (ox, oy))
    # 顶部细亮边（让 NG 字面更锐利）
    shifted = ImageChops.offset(m, 0, max(1, int(1.0 * S)))
    rim = ImageChops.subtract(m, shifted)
    rl = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    rtmp = Image.new("L", (ow, oh), 0); rtmp.paste(rim.point(lambda v: int(v * 0.90)), (ox, oy))
    rl.paste(Image.new("RGBA", (target_w, target_h), (255, 240, 226, 255)), (ox, oy), rtmp.crop((ox, oy, ox + target_w, oy + target_h)))
    loc.alpha_composite(rl)
    paste_region(canvas, loc, int(cx * S - ow / 2), int(cy * S - oh / 2))


def text_3d(canvas, xy, txt, font, grad_stops, extrude=(90, 6, 10, 255), depth=3, anchor="lm", glow=None):
    """立体渐变文字（POKER / 数字等）。"""
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), txt, font=font)
    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
    pad = int(16 * S)
    lw = tw + pad * 2; lh = th + pad * 2
    mask = Image.new("L", (lw, lh), 0)
    ImageDraw.Draw(mask).text((pad, pad), txt, font=font, fill=255)
    # 紧裁 mask 减少空白影响
    mbbox = mask.getbbox()
    if mbbox:
        mask = mask.crop(mbbox); tw = mask.width; th = mask.height
        lw, lh = tw + pad * 2, th + pad * 2
        m2 = Image.new("L", (lw, lh), 0); m2.paste(mask, (pad, pad)); mask = m2
    grad = grad_img(lw, lh, grad_stops, "v")
    grad.putalpha(mask)
    loc = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    # shadow
    sh = Image.new("L", (lw, lh), 0); sh.paste(mask, (int(0.6 * S), int(2.6 * S)))
    sh = sh.filter(ImageFilter.GaussianBlur(2.2 * S)).point(lambda v: int(v * 0.55))
    shl = Image.new("RGBA", (lw, lh), (0, 0, 0, 255)); shl.putalpha(sh); loc.alpha_composite(shl)
    if glow:
        gl = mask.filter(ImageFilter.GaussianBlur(glow[3] * S)).point(lambda v: int(v * glow[4]))
        gll = Image.new("RGBA", (lw, lh), glow[:3] + (255,)); gll.putalpha(gl); loc.alpha_composite(gll)
    for i in range(int(depth * S), 0, -1):
        ex = Image.new("RGBA", (lw, lh), extrude); ex.putalpha(mask)
        loc.alpha_composite(ex, (i, i))
    loc.alpha_composite(grad)
    # top edge highlight
    shifted = ImageChops.offset(mask, 0, max(1, int(1.2 * S)))
    rim = ImageChops.subtract(mask, shifted)
    rl = Image.new("RGBA", (lw, lh), (255, 246, 238, 255)); rl.putalpha(rim.point(lambda v: int(v * 0.70)))
    loc.alpha_composite(rl)
    # position
    x, y = xy[0] * S, xy[1] * S
    ax = {"l": 0, "m": 0.5, "r": 1}[anchor[0]]
    ay = {"t": 0, "m": 0.5, "b": 1}[anchor[1]]
    # 文本实际中心在 pad + tw/2, pad + th/2（mask已裁到字形bbox，但视觉上以bbox中心对齐）
    # 用原始 bbox 的 top/bottom 留白可能不同，这里用字形中心
    dest_x = x - (pad + tw / 2) if ax == 0.5 else (x - pad if ax == 0 else x - tw - pad)
    dest_y = y - (pad + th / 2) if ay == 0.5 else (y - pad if ay == 0 else y - th - pad)
    paste_region(canvas, loc, int(dest_x), int(dest_y))
    return tw / S, th / S


def draw_logo_plaque(canvas, x, y, w=336, h=90):
    """3D NG POKER 黑底板标识：黑玻璃金属底板 + 清晰红色 NG 徽标 + 四周留白充足的完整银白 3D POKER。"""
    panel(canvas, (x, y, x + w, y + h), 20,
          fill_top=(28, 16, 18, 248), fill_bot=(8, 5, 7, 252),
          border=((0, (206, 162, 154, 255)), (0.35, (80, 50, 52, 255)), (0.72, (48, 26, 28, 255)), (1, (162, 40, 46, 255))),
          border_w=2.0, shadow=14, shadow_a=190, shadow_dy=6, sheen=0.12, top_rim=110, glow=(236, 40, 44, 66, 14))
    cy = y + h / 2
    ew = 102
    gap = 16
    poker_font = enBlk(36)
    poker_w = text_width("POKER", poker_font)
    total_w = ew + gap + poker_w
    start_x = x + (w - total_w) / 2.0
    emblem_3d(canvas, start_x + ew / 2.0, cy, ew)
    # POKER 3D 银白字：居中排布、整体明亮、与底板四周留足安全边距
    px = start_x + ew + gap
    tw, th = text_3d(canvas, (px, cy), "POKER", poker_font,
                     [(0, (255, 255, 253, 255)), (0.40, (252, 246, 240, 255)), (0.72, (240, 228, 222, 255)), (1.0, (222, 208, 202, 255))],
                     extrude=(86, 20, 24, 255), depth=2, anchor="lm")
    return w, h


def icon_medallion(canvas, cx, cy, size=104):
    """底部中间 3D 应用图标徽章（黑底板 + 红色 3D NG + 白色 POKER + 金属外框）。"""
    # outer metallic frame with subtle red halo
    panel(canvas, (cx - size / 2 - 7, cy - size / 2 - 7, cx + size / 2 + 7, cy + size / 2 + 7), (size + 14) / 2,
          fill_top=(34, 20, 22, 255), fill_bot=(12, 7, 8, 255),
          border=((0, (240, 206, 186, 255)), (0.4, (96, 52, 52, 255)), (1, (166, 36, 42, 255))),
          border_w=2.0, shadow=18, shadow_a=200, shadow_dy=8, sheen=0.16, top_rim=125, glow=(252, 52, 50, 105, 20))
    panel(canvas, (cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2), size / 2 - 3,
          fill_top=(26, 18, 19, 255), fill_bot=(3, 3, 4, 255),
          border=((0, (112, 82, 82, 255)), (0.6, (24, 16, 17, 255)), (1, (74, 20, 24, 255))),
          border_w=1.4, shadow=4, shadow_a=120, shadow_dy=2, sheen=0.10, top_rim=80)
    sc = size / 104.0
    emblem_3d(canvas, cx, cy - 14 * sc, 66 * sc)
    text_3d(canvas, (cx, cy + 30 * sc), "POKER", enBlk(19 * sc),
            [(0, (255, 255, 250, 255)), (0.55, (240, 228, 220, 255)), (1, (176, 156, 150, 255))],
            extrude=(62, 18, 20, 255), depth=1, anchor="mm")


# ---------------------------------------------------------------- helpers for UI
def draw_avatar(canvas, cx, cy, d, name, ring="rose", ring_w=2.4, clip_src=None):
    """圆形头像 + 金属环。"""
    path = os.path.join(AVATARS, name)
    im = Image.open(path).convert("RGBA")
    # cover crop center
    side = min(im.size)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2, (im.width + side) // 2, (im.height + side) // 2))
    dp = int(round(d * S))
    im = im.resize((dp, dp), Image.LANCZOS)
    mask = Image.new("L", (dp, dp), 0); ImageDraw.Draw(mask).ellipse([0, 0, dp - 1, dp - 1], fill=255)
    im.putalpha(mask)
    pad = int(10 * S); size = dp + pad * 2
    loc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # shadow
    sm = Image.new("L", (size, size), 0); ImageDraw.Draw(sm).ellipse([pad, pad + P(2), pad + dp, pad + dp + P(2)], fill=130)
    sm = sm.filter(ImageFilter.GaussianBlur(3 * S))
    shl = Image.new("RGBA", (size, size), (0, 0, 0, 255)); shl.putalpha(sm); loc.alpha_composite(shl)
    # ring outer
    rw = int(round(ring_w * S))
    ring_col = (196, 142, 100, 255) if ring == "gold" else ((200, 118, 108, 255) if ring == "rose" else (150, 140, 140, 255))
    dark = (66, 26, 28, 255)
    d0 = ImageDraw.Draw(loc)
    d0.ellipse([pad - rw, pad - rw, pad + dp + rw, pad + dp + rw], fill=dark)
    d0.ellipse([pad - rw, pad - rw, pad + dp + rw, pad + dp + rw], outline=ring_col, width=max(1, int(1.1 * S)))
    # inner ring darker
    d0.ellipse([pad - rw + int(1.2 * S), pad - rw + int(1.2 * S), pad + dp + rw - int(1.2 * S), pad + dp + rw - int(1.2 * S)], outline=(38, 16, 18, 235), width=max(1, int(1.3 * S)))
    loc.alpha_composite(im, (pad, pad))
    # top-left specular arc on ring
    sp = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(sp).arc([pad - rw, pad - rw, pad + dp + rw, pad + dp + rw], start=195, end=300, fill=(255, 228, 208, 170), width=max(1, int(1.2 * S)))
    loc.alpha_composite(sp)
    paste_region(canvas, loc, int(cx * S - size / 2), int(cy * S - size / 2))


def pill(canvas, box, r, text, font, text_col, fill_top, fill_bot, border, border_w=1.4, glow=None, sheen=0.16, top_rim=90, shadow=8, shadow_a=140):
    panel(canvas, box, r, fill_top, fill_bot, border=border, border_w=border_w, shadow=shadow, shadow_a=shadow_a, shadow_dy=3,
          sheen=sheen, top_rim=top_rim, glow=glow, inner_dark=True)
    cx = (box[0] + box[2]) / 2; cy = (box[1] + box[3]) / 2
    text_at(canvas, (cx, cy - 0.5), text, font, fill=text_col, anchor="mm", shadow=True, s_off=(0, 1.2), s_alpha=150, s_blur=1.2)


# ---------------------------------------------------------------- room pod + card
def crystal_capsule(canvas, box, r, tint="red", shadow=5, sheen=1.0):
    """水晶玻璃胶囊按钮：半透明宝石玻璃 + 清晰金属包边 + 折射高光（无雾状泛光）。"""
    k = S
    x0, y0, x1, y1 = box
    w = int(round((x1 - x0) * k)); h = int(round((y1 - y0) * k))
    pad = int(10 * k)
    reg = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    bx, by = pad, pad
    if shadow > 0:
        sm = Image.new("L", reg.size, 0)
        ImageDraw.Draw(sm).rounded_rectangle([bx, by + int(2.0 * k), bx + w, by + h + int(2.0 * k)], radius=int(r * k), fill=140)
        sm = sm.filter(ImageFilter.GaussianBlur(shadow * 0.55 * k))
        sl = Image.new("RGBA", reg.size, (0, 0, 0, 255)); sl.putalpha(sm); reg.alpha_composite(sl)
    if tint == "gold":
        stops = [(0.0, (255, 216, 142, 234)), (0.16, (230, 166, 74, 222)), (0.48, (148, 92, 28, 204)),
                 (0.80, (92, 56, 16, 216)), (1.0, (158, 104, 36, 228))]
    elif tint == "dark":
        stops = [(0.0, (168, 98, 100, 232)), (0.18, (94, 50, 56, 216)), (0.52, (42, 22, 28, 198)),
                 (0.82, (24, 13, 18, 212)), (1.0, (70, 30, 36, 226))]
    else:
        stops = [(0.0, (255, 132, 118, 232)), (0.14, (236, 70, 68, 222)), (0.44, (138, 22, 32, 204)),
                 (0.78, (80, 10, 18, 216)), (1.0, (150, 30, 40, 228))]
    body = grad_img(w, h, stops, "v")
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    arr = np.array(body, dtype=np.float32)
    topband = np.clip(1 - (yy / (h * 0.36)), 0, 1) ** 1.6
    arr[:, :, :3] = np.clip(arr[:, :, :3] + topband[:, :, None] * (54 if tint == "dark" else 42) * sheen, 0, 255)
    diag = np.clip(1 - np.abs((xx / w) * 0.9 + (yy / h) * 1.5 - 0.42) / 0.13, 0, 1) ** 1.5
    hl_mask = Image.fromarray((diag * (150 if tint == "dark" else 120) * sheen).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.5 * k))
    hl = Image.new("RGBA", (w, h), (255, 244, 236, 255)); hl.putalpha(hl_mask)
    body = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    body.putalpha(rmask(w, h, int(r * k)))
    body.alpha_composite(hl)
    reg.alpha_composite(body, (bx, by))
    # 内缘折射细线
    inner = Image.new("RGBA", reg.size, (0, 0, 0, 0))
    inset = max(1, int(1.8 * k))
    icol = (255, 240, 196, 115) if tint == "gold" else ((255, 234, 222, 135) if tint == "dark" else (255, 228, 214, 115))
    ImageDraw.Draw(inner).rounded_rectangle([bx + inset, by + inset, bx + w - 1 - inset, by + h - 1 - inset],
                                             radius=max(1, int(r * k) - inset), outline=icol, width=max(1, int(1.0 * k)))
    reg.alpha_composite(inner)
    # 底部内反射弧线
    refl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rcol = (255, 192, 132, 150) if tint == "gold" else ((255, 142, 118, 155) if tint == "dark" else (255, 136, 112, 150))
    ImageDraw.Draw(refl).arc([int(4 * k), int(2 * k), w - int(4 * k), h - int(1 * k)], 18, 162, fill=rcol, width=max(1, int(1.1 * k)))
    refl.putalpha(ImageChops.multiply(refl.getchannel("A"), rmask(w, h, int(r * k))))
    reg.alpha_composite(refl, (bx, by))
    # 金属包边
    if tint == "gold":
        bstops = [(0.0, (255, 246, 214, 255)), (0.36, (226, 176, 92, 250)), (0.70, (116, 72, 24, 245)), (1.0, (255, 208, 116, 255))]
    elif tint == "dark":
        bstops = [(0.0, (255, 246, 238, 255)), (0.32, (214, 160, 150, 252)), (0.66, (108, 52, 56, 246)), (1.0, (248, 96, 86, 255))]
    else:
        bstops = [(0.0, (255, 242, 232, 255)), (0.34, (224, 112, 104, 250)), (0.68, (114, 22, 32, 245)), (1.0, (255, 122, 104, 255))]
    brd = grad_img(w, h, bstops, "diag")
    outer_m = rmask(w, h, int(r * k))
    inner_m = Image.new("L", (w, h), 0)
    bw_ = max(1, int(1.9 * k))
    ImageDraw.Draw(inner_m).rounded_rectangle([bw_, bw_, w - 1 - bw_, h - 1 - bw_], radius=max(1, int(r * k) - bw_), fill=255)
    brd.putalpha(ImageChops.subtract(outer_m, inner_m))
    reg.alpha_composite(brd, (bx, by))
    # 顶缘镜面高光细线
    spec = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(spec).arc([int(3 * k), int(2.2 * k), w - int(3 * k), h - int(2.2 * k)], 200, 340,
                             fill=(255, 250, 244, 205), width=max(1, int(1.2 * k)))
    spec.putalpha(ImageChops.multiply(spec.getchannel("A"), rmask(w, h, int(r * k))))
    reg.alpha_composite(spec, (bx, by))
    paste_region(canvas, reg, P(x0) - pad, P(y0) - pad)


def draw_pod(canvas, x0, y0, w, h, room, content=True, marks=True):
    """3D 立体椭圆房间舱：厚金属渐变光环 + 纵深黑色内腔 + 红色内反射 + 内容层级。"""
    k = S
    pad_l = 26.0
    gw_px = int(round((w + pad_l * 2) * k))
    gh_px = int(round((h + pad_l * 2) * k))
    xs = (np.arange(gw_px, dtype=np.float32) / k - pad_l)
    ys = (np.arange(gh_px, dtype=np.float32) / k - pad_l)
    xx = xs[None, :]
    yy = ys[:, None]
    r = w / 2.0
    cxl = w / 2.0
    # 胶囊边界向内距离 d（内正外负）
    dist_top = r - np.sqrt((xx - cxl) ** 2 + (yy - r) ** 2)
    dist_bot = r - np.sqrt((xx - cxl) ** 2 + (yy - (h - r)) ** 2)
    dxc = np.abs(xx - cxl)
    d = np.where(yy < r, dist_top, np.where(yy > h - r, dist_bot, r - dxc))
    nx = np.clip((xx - cxl) / r, -1.05, 1.05)
    ny = np.clip(yy / h, 0, 1)

    # 1) 外围：去掉雾状大光晕，仅保留紧贴外沿的细亮红折射边与极短柔光
    side_env = 0.55 + 0.50 * np.abs(nx) ** 1.5 + 0.25 * np.clip((ny - 0.55) / 0.45, 0, 1)
    dn = np.minimum(d, 0.0)
    tight = np.exp(dn / 1.9) * 0.40 * side_env
    ga = np.clip(tight, 0, 0.52) * (d < 0.5)
    ar = np.where(d < 0.5, ga, 0.0)
    pr = np.where(d < 0.5, 255.0 * ga, 0.0)
    pg = np.where(d < 0.5, 58.0 * ga, 0.0)
    pb = np.where(d < 0.5, 52.0 * ga, 0.0)

    # 2) 水晶玻璃 + 金属包边复合环（清晰边界、折射高光、无大片泛光）
    T = 14.0
    glass_hi = (np.exp(-(((ny - 0.14) / 0.10) ** 2)) * np.clip(0.55 + 0.45 * nx, 0, 1)
                + 0.55 * np.exp(-(((ny - 0.90) / 0.09) ** 2)) * np.clip(0.65 - 0.35 * nx, 0, 1))
    side_hi = np.clip(1.0 - np.abs(ny - 0.5) / 0.42, 0, 1) ** 0.8 * np.abs(nx) ** 4.0

    outer_metal = d <= 1.7
    glass = (d > 1.7) & (d <= 10.3)
    groove = (d > 10.3) & (d <= 11.2)
    inner_metal = (d > 11.2) & (d <= T)

    # 2.1 外金属包边：亮银粉→红金属
    base_o = np.array([214, 86, 82], np.float32)
    hi_o = np.array([255, 238, 226], np.float32)
    oe = np.clip(0.45 + 0.55 * np.abs(nx) ** 1.2 + 0.35 * glass_hi, 0, 1.35)
    hfac = np.clip(glass_hi * 0.9, 0, 1)
    orr = np.clip(base_o[0] * oe + (hi_o[0] - base_o[0]) * hfac, 0, 255)
    ogg = np.clip(base_o[1] * oe + (hi_o[1] - base_o[1]) * hfac, 0, 255)
    obb = np.clip(base_o[2] * oe + (hi_o[2] - base_o[2]) * hfac, 0, 255)

    # 2.2 玻璃体：半透明红宝石玻璃，折射暗带 + 两侧/上下高光
    gt = np.clip((d - 1.7) / 8.6, 0, 1)
    g_stops = np.array([[186, 40, 46], [120, 20, 28], [58, 9, 15], [44, 7, 12], [92, 16, 24], [172, 42, 46]], np.float32)
    gp = np.array([0.0, 0.16, 0.42, 0.60, 0.82, 1.0], np.float32)
    gr = np.interp(gt, gp, g_stops[:, 0]); gg = np.interp(gt, gp, g_stops[:, 1]); gb = np.interp(gt, gp, g_stops[:, 2])
    refl_s = (0.55 * np.clip(1 - np.abs(gt - 0.26) / 0.10, 0, 1) * (0.35 + 0.65 * side_hi)
              + 0.70 * np.clip(1 - np.abs(gt - 0.30) / 0.12, 0, 1) * np.clip(glass_hi, 0, 1.2))
    gr = np.clip(gr + refl_s * 170, 0, 255)
    gg = np.clip(gg + refl_s * 150, 0, 255)
    gb = np.clip(gb + refl_s * 140, 0, 255)
    warm = np.clip(1 - np.abs(gt - 0.88) / 0.08, 0, 1) * (0.25 + 0.55 * side_env)
    gr = np.clip(gr + warm * 70, 0, 255); gg = np.clip(gg + warm * 34, 0, 255)
    glass_alpha = 0.84 + 0.16 * np.clip(1 - np.abs(gt - 0.5) / 0.5, 0, 1)

    # 2.3 内凹槽 + 内金属倒角
    it = np.clip((d - 11.2) / (T - 11.2), 0, 1)
    i_base = np.array([[74, 14, 20], [255, 168, 148], [196, 70, 66], [255, 206, 188]], np.float32)
    ip = np.array([0.0, 0.30, 0.66, 1.0], np.float32)
    ir_m = np.interp(it, ip, i_base[:, 0]); ig_m = np.interp(it, ip, i_base[:, 1]); ib_m = np.interp(it, ip, i_base[:, 2])
    im_b = 0.62 + 0.55 * np.abs(nx) ** 1.3 + 0.45 * glass_hi
    ir_m = np.clip(ir_m * im_b, 0, 255); ig_m = np.clip(ig_m * im_b, 0, 255); ib_m = np.clip(ib_m * im_b, 0, 255)
    edge_line = np.exp(-(((d - 13.7) / 0.45) ** 2)) * (0.40 + 0.60 * np.abs(nx) ** 1.2)
    ir_m = np.clip(ir_m + edge_line * 150, 0, 255); ig_m = np.clip(ig_m + edge_line * 120, 0, 255); ib_m = np.clip(ib_m + edge_line * 105, 0, 255)

    # 合成环各层
    rr = np.zeros_like(d); rg = np.zeros_like(d); rb = np.zeros_like(d); ra = np.zeros_like(d)
    rr = np.where(outer_metal, orr, rr); rg = np.where(outer_metal, ogg, rg); rb = np.where(outer_metal, obb, rb)
    ra = np.where(outer_metal, 1.0, ra)
    rr = np.where(glass, gr, rr); rg = np.where(glass, gg, rg); rb = np.where(glass, gb, rb)
    ra = np.where(glass, glass_alpha, ra)
    rr = np.where(groove, 28.0, rr); rg = np.where(groove, 5.0, rg); rb = np.where(groove, 8.0, rb)
    ra = np.where(groove, 1.0, ra)
    rr = np.where(inner_metal, ir_m, rr); rg = np.where(inner_metal, ig_m, rg); rb = np.where(inner_metal, ib_m, rb)
    ra = np.where(inner_metal, 1.0, ra)
    # 外沿抗锯齿
    ring_a = ra * np.clip((d + 0.5) * k * 1.25, 0, 1) * (d <= T + 0.12)
    pr = pr * (1 - ring_a) + rr * ring_a
    pg = pg * (1 - ring_a) + rg * ring_a
    pb = pb * (1 - ring_a) + rb * ring_a
    ar = ar * (1 - ring_a) + ring_a

    # 3) 深黑内腔：纵深暗角 + 内外壁红色反射 + 顶部内阴影 + 左侧玻璃高光
    t = np.clip(d - T, 0, None)
    ir = np.full_like(d, 7.0); ig = np.full_like(d, 5.0); ib = np.full_like(d, 7.0)
    edge = np.exp(-t / 14.0)
    side_in = np.abs(nx) ** 2.0 * np.clip((ny - 0.06) / 0.85, 0, 1)
    ir += edge * 44 + edge * side_in * 92
    ig += edge * 12 + edge * side_in * 12
    ib += edge * 15 + edge * side_in * 15
    top_sh = np.exp(-t / 16.0) * np.clip((0.24 - ny) / 0.24, 0, 1)
    ir *= (1 - 0.50 * top_sh); ig *= (1 - 0.50 * top_sh); ib *= (1 - 0.50 * top_sh)
    bot = np.exp(-t / 12.0) * np.clip((ny - 0.78) / 0.22, 0, 1)
    ir += bot * 108; ig += bot * 16; ib += bot * 18
    band = np.exp(-(((xx - w * 0.165) / (w * 0.038)) ** 2)) * np.clip(1 - yy / (h * 0.56), 0, 1) * 26
    ir += band; ig += band * 0.80; ib += band * 0.76
    rim = np.exp(-(((d - T - 1.1) / 1.0) ** 2))
    spec_rim = rim * (0.30 + 0.60 * np.abs(nx) ** 1.6)
    ir += spec_rim * 150; ig += spec_rim * 62; ib += spec_rim * 56
    top_rim = rim * np.clip((0.2 - ny) / 0.2, 0, 1)
    ir += top_rim * 110; ig += top_rim * 85; ib += top_rim * 78
    inner_a = (d > T).astype(np.float32)
    ir = np.clip(ir, 0, 255); ig = np.clip(ig, 0, 255); ib = np.clip(ib, 0, 255)
    pr = pr * (1 - inner_a) + ir * inner_a
    pg = pg * (1 - inner_a) + ig * inner_a
    pb = pb * (1 - inner_a) + ib * inner_a
    ar = ar * (1 - inner_a) + inner_a

    asf = np.maximum(ar, 1e-4)
    rgba = np.dstack([np.clip(pr / asf, 0, 255), np.clip(pg / asf, 0, 255), np.clip(pb / asf, 0, 255),
                      np.clip(ar * 255, 0, 255)]).astype(np.uint8)
    reg = Image.fromarray(rgba, "RGBA")

    # 4) 底部柔和投影
    shm = Image.new("L", (gw_px, gh_px), 0)
    ImageDraw.Draw(shm).rounded_rectangle([pad_l * k, (pad_l + 6) * k, (pad_l + w) * k, (pad_l + h + 6) * k], radius=r * k, fill=150)
    shm = shm.filter(ImageFilter.GaussianBlur(7 * k))
    base = Image.new("RGBA", (gw_px, gh_px), (0, 0, 0, 0))
    shl = Image.new("RGBA", (gw_px, gh_px), (0, 0, 0, 255)); shl.putalpha(shm); base.alpha_composite(shl)
    base.alpha_composite(reg)
    paste_region(canvas, base, int(round((x0 - pad_l) * k)), int(round((y0 - pad_l) * k)))

    # 5) 内容（按图一视觉比例：大房号 + 大皮数胶囊 + 分层文字 + 大状态按钮）
    cx = x0 + w / 2.0
    top = y0
    # 顶部 "!" 徽章
    bcy = top + 34
    br = 12.5
    dd = ImageDraw.Draw(canvas)
    dd.ellipse([P(cx - br), P(bcy - br), P(cx + br), P(bcy + br)], fill=(24, 10, 12, 255), outline=(176, 52, 56, 210), width=P(1.4))
    dd.ellipse([P(cx - br + 3), P(bcy - br + 3), P(cx + br - 3), P(bcy + br - 3)], fill=(9, 6, 8, 255), outline=(96, 30, 34, 160), width=P(0.9))
    text_at(canvas, (cx, bcy - 0.5), "!", din(15.5), fill=(238, 220, 210, 255), anchor="mm", shadow=False)
    # 房间标签 & 房号
    text_at(canvas, (cx, top + 61), "—  房 间  —", cjkM(10.5), fill=(170, 142, 140, 230), anchor="mm", shadow=False)
    if not content:
        return
    text_at(canvas, (cx, top + 89), room["no"], din(33), fill=(250, 244, 238, 255), anchor="mm", s_off=(0, 1.8), s_alpha=190, s_blur=1.8)
    # 皮数胶囊
    pw, ph = 128, 40
    py0 = top + 113
    crystal_capsule(canvas, (cx - pw / 2, py0, cx + pw / 2, py0 + ph), ph / 2, tint="red", shadow=6, sheen=1.0)
    text_at(canvas, (cx, py0 + ph / 2 - 0.5), room["stake"], cjkB(25), fill=(255, 248, 242, 255), anchor="mm",
            s_off=(0, 1.4), s_alpha=175, s_blur=1.2)
    # 详情文字
    lines = room["lines"]
    ly = top + 190
    for i, (txt, col, fs) in enumerate(lines):
        # 图一配色：首行时间金色、玩法/可休白灰、剩余金色
        if i == 0:
            col = (242, 198, 108, 252); fnt = cjkM(16.2); step = 34
        elif i == 1:
            col = (248, 240, 232, 252); fnt = cjkB(20); step = 36
        elif i == 2:
            col = (224, 210, 202, 246); fnt = cjkB(17.5); step = 35
        else:
            col = (242, 198, 108, 250); fnt = cjkM(16.2); step = 35
        text_at(canvas, (cx, ly + step / 2), txt, fnt, fill=col, anchor="mm", s_off=(0, 1.3), s_alpha=175, s_blur=1.3)
        ly += step
        if i == 0:
            dd = ImageDraw.Draw(canvas)
            dd.line([(P(cx - 46), P(ly)), (P(cx + 46), P(ly))], fill=(150, 68, 66, 100), width=P(0.9))
            dd.polygon([(P(cx), P(ly - 2.6)), (P(cx + 3.4), P(ly)), (P(cx), P(ly + 2.6)), (P(cx - 3.4), P(ly))], fill=(192, 72, 68, 225))
            ly += 6
    # 状态按钮
    bw2, bh2 = 152, 45
    bx2 = cx - bw2 / 2
    by2 = y0 + h - 72
    waiting = room["state"] in ("wait", "等待中") or "等待" in room["state"]
    if waiting:
        f_top, f_bot = (196, 138, 54, 255), (92, 56, 18, 255)
        bd_top, bd_mid, bd_bot = (255, 240, 190, 255), (192, 138, 62, 250), (246, 194, 96, 250)
        tcol = (255, 248, 224, 255); dot = (255, 224, 140, 255)
        glow_c = (255, 184, 64, 92, 13)
        dot_outline = (255, 244, 206, 190)
        sheen_v = 0.30
    else:
        f_top, f_bot = (255, 96, 86, 255), (118, 16, 26, 255)
        bd_top, bd_mid, bd_bot = (255, 222, 204, 255), (190, 62, 60, 250), (255, 110, 96, 250)
        tcol = (255, 249, 244, 255); dot = (255, 214, 198, 255)
        glow_c = (255, 58, 52, 88, 13)
        dot_outline = (255, 230, 214, 175)
        sheen_v = 0.32
    crystal_capsule(canvas, (bx2, by2, bx2 + bw2, by2 + bh2), bh2 / 2,
                    tint=("gold" if waiting else "red"), shadow=6, sheen=1.0)
    stxt = room["state"]
    fstate = cjkB(20)
    tw = text_width(stxt, fstate)
    dot_r = 4.6
    gap = 8.0
    total = dot_r * 2 + gap + tw
    sx0 = cx - total / 2
    ImageDraw.Draw(canvas).ellipse([P(sx0), P(by2 + bh2 / 2 - dot_r), P(sx0 + dot_r * 2), P(by2 + bh2 / 2 + dot_r)],
                                   fill=dot, outline=dot_outline, width=P(0.9))
    text_at(canvas, (sx0 + dot_r * 2 + gap + tw / 2, by2 + bh2 / 2 + 0.5), stxt, fstate, fill=tcol, anchor="mm",
            s_off=(0, 1.4), s_alpha=155, s_blur=1.2)


def draw_room_card(canvas, x, y, w, h, room, seats=None, frame_only=False):
    # 外层：近黑玻璃房间舱卡片（弱化卡片外框，突出中间立体椭圆房间）
    panel(canvas, (x, y, x + w, y + h), 30,
          fill_top=(30, 17, 21, 220), fill_bot=(8, 6, 8, 236),
          border=((0, (226, 194, 186, 235)), (0.30, (92, 62, 64, 220)), (0.68, (48, 30, 34, 215)), (1, (196, 58, 60, 235))),
          border_w=1.6, shadow=16, shadow_a=195, shadow_dy=7, sheen=0.12, top_rim=105, glow=None)
    pod_w, pod_h = 206, 446
    pod_x = x + (w - pod_w) / 2
    pod_y = y + 4
    if frame_only:
        draw_pod(canvas, pod_x, pod_y, pod_w, pod_h, {}, content=False)
        return
    # 玩家席位（左右各4，贴近两侧、清晰不拥挤）
    for side in (-1, 1):
        sx = x + (38 if side == -1 else w - 38)
        ys = [y + 66, y + 172, y + 278, y + 384]
        for i, (av, nm, ring, ncol) in enumerate(seats[side]):
            cy = ys[i]
            draw_avatar(canvas, sx, cy, 46, av, ring=ring, ring_w=1.7)
            col = ncol if ncol else (244, 232, 222, 252)
            text_at(canvas, (sx, cy + 33), nm, cjkM(11.2), fill=col, anchor="mm", shadow=True, s_off=(0, 1.1), s_alpha=200, s_blur=1.1)
    # 中间 3D 椭圆房间舱（占比更大，立体突出）
    pod_w, pod_h = 206, 446
    pod_x = x + (w - pod_w) / 2
    pod_y = y + 4
    draw_pod(canvas, pod_x, pod_y, pod_w, pod_h, room)


def draw_nav_button(canvas, cx, top, w, h, kind, label, active=False):
    """底部导航水晶玻璃按钮：烟色透明玻璃 + 单层清晰金属包边 + 柔和顶部反光 + 悬浮投影。"""
    k = S
    x0 = cx - w / 2; y0 = top; x1 = cx + w / 2; y1 = top + h
    r = 24
    bw, bh = int(round(w * k)), int(round(h * k))
    pad = int(14 * k)
    reg = Image.new("RGBA", (bw + pad * 2, bh + pad * 2), (0, 0, 0, 0))
    bx, by = pad, pad
    # 1) 悬浮投影
    sm = Image.new("L", reg.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle([bx, by + int(4 * k), bx + bw, by + bh + int(4 * k)], radius=int(r * k), fill=155)
    sm = sm.filter(ImageFilter.GaussianBlur(5.5 * k))
    sl = Image.new("RGBA", reg.size, (0, 0, 0, 255)); sl.putalpha(sm); reg.alpha_composite(sl)
    # 2) 玻璃体（烟红透明玻璃，上透亮下深）
    if active:
        stops = [(0.0, (138, 58, 56, 222)), (0.16, (86, 32, 34, 204)), (0.50, (48, 18, 22, 194)),
                 (0.84, (24, 9, 12, 204)), (1.0, (72, 22, 26, 214))]
    else:
        stops = [(0.0, (86, 46, 52, 212)), (0.16, (50, 27, 33, 196)), (0.50, (26, 14, 19, 186)),
                 (0.84, (12, 8, 11, 198)), (1.0, (34, 17, 22, 208))]
    body = grad_img(bw, bh, stops, "v")
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    arr = np.array(body, dtype=np.float32)
    # 顶部玻璃亮带（柔和淡出）
    topband = np.clip(1 - yy / (bh * 0.42), 0, 1) ** 1.8
    arr[:, :, :3] = np.clip(arr[:, :, :3] + topband[:, :, None] * np.array([44, 36, 34], np.float32), 0, 255)
    # 中心轻微红宝石内透光
    rad = np.exp(-(((xx / bw - 0.5) / 0.42) ** 2 + ((yy / bh - 0.62) / 0.38) ** 2))
    _radv = 56 if active else 30
    arr[:, :, 0] = np.clip(arr[:, :, 0] + rad * _radv, 0, 255)
    arr[:, :, 1] = np.clip(arr[:, :, 1] + rad * (_radv * 0.25), 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] + rad * (_radv * 0.25), 0, 255)
    # 左上自然柔光（不切硬斜带）
    gloss = np.exp(-((((xx / bw - 0.26) / 0.22) ** 2 + ((yy / bh - 0.08) / 0.11) ** 2))) * 58
    arr[:, :, :3] = np.clip(arr[:, :, :3] + gloss[:, :, None], 0, 255)
    body = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    rm = rmask(bw, bh, int(r * k))
    body.putalpha(ImageChops.multiply(body.getchannel("A"), rm))
    reg.alpha_composite(body, (bx, by))
    # 3) 底部内侧红色折射反光（细而克制）
    refl = grad_img(bw, bh, [(0.0, (255, 120, 96, 0)), (0.62, (255, 96, 78, 0)), (0.90, (255, 92, 74, 34)), (1.0, (255, 104, 84, 70))], "v")
    refl.putalpha(ImageChops.multiply(refl.getchannel("A"), rmask(bw, bh, int(r * k) - 2)))
    reg.alpha_composite(refl, (bx, by))
    # 4) 单层金属水晶包边（清晰渐变，不叠多层内框）
    bstops = [(0.0, (255, 248, 241, 255)), (0.30, (212, 158, 148, 252)), (0.62, (92, 42, 48, 244)), (1.0, (255, 100, 88, 255))]
    brd = grad_img(bw, bh, bstops, "diag")
    outer_m = rmask(bw, bh, int(r * k))
    bw_ = max(1, int(1.7 * k))
    inner_m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(inner_m).rounded_rectangle([bw_, bw_, bw - 1 - bw_, bh - 1 - bw_], radius=max(1, int(r * k) - bw_), fill=255)
    brd.putalpha(ImageChops.subtract(outer_m, inner_m))
    reg.alpha_composite(brd, (bx, by))
    # 外轮廓极细暗线增强锐度
    ol = Image.new("RGBA", reg.size, (0, 0, 0, 0))
    ImageDraw.Draw(ol).rounded_rectangle([bx, by, bx + bw - 1, by + bh - 1], radius=int(r * k), outline=(0, 0, 0, 120), width=max(1, int(0.7 * k)))
    reg.alpha_composite(ol)
    # 5) 顶部玻璃泛光（柔和弥漫光晕，无白色弧线）
    bl = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bl)
    bd.ellipse([int(bw * 0.08), int(-bh * 0.18), int(bw * 0.92), int(bh * 0.48)], fill=(255, 236, 226, 128))
    bd.ellipse([int(bw * 0.22), int(-bh * 0.12), int(bw * 0.68), int(bh * 0.28)], fill=(255, 248, 242, 105))
    bd.ellipse([int(bw * 0.58), int(bh * 0.02), int(bw * 0.94), int(bh * 0.44)], fill=(255, 150, 132, 50))
    bl = bl.filter(ImageFilter.GaussianBlur(6.5 * k))
    bl.putalpha(ImageChops.multiply(bl.getchannel("A"), rmask(bw, bh, int(r * k) - 2)))
    reg.alpha_composite(bl, (bx, by))
    # 外侧顶部泛光微溢（玻璃透光感）
    og = Image.new("RGBA", reg.size, (0, 0, 0, 0))
    ImageDraw.Draw(og).ellipse([bx + int(bw * 0.16), by - int(2 * k), bx + int(bw * 0.84), by + int(bh * 0.32)], fill=(255, 198, 184, 62))
    og = og.filter(ImageFilter.GaussianBlur(7.5 * k))
    reg.alpha_composite(og)
    paste_region(canvas, reg, P(x0) - pad, P(y0) - pad)
    # 6) 图标 + 文字
    draw_nav_icon(canvas, kind, cx, top + 36, col=(253, 248, 243, 255), scale=1.10)
    text_at(canvas, (cx, top + 79), label, cjkB(19.5), fill=(255, 252, 248, 255), anchor="mm",
            s_off=(0, 1.6), s_alpha=195, s_blur=1.3)


def draw_dock(canvas):
    """底部导航：圆润玻璃金属底座 + 轮廓红色反光 + 中央悬浮徽章。"""
    dx0, dy0, dx1, dy1 = 22, 1468, 728, 1592
    dr = 58
    # 外围红色反光（贴合轮廓的两层光晕）
    for blur_r, alpha_v in [(11, 88), (5, 128)]:
        padp = P(52)
        rw = (dx1 - dx0) * S + padp * 2; rh = (dy1 - dy0) * S + padp * 2
        gm = Image.new("L", (rw, rh), 0)
        ImageDraw.Draw(gm).rounded_rectangle([padp, padp, padp + (dx1 - dx0) * S, padp + (dy1 - dy0) * S], radius=P(dr), fill=alpha_v)
        gm = gm.filter(ImageFilter.GaussianBlur(blur_r * S * 0.55))
        gl = Image.new("RGBA", (rw, rh), (255, 54, 48, 255)); gl.putalpha(gm)
        paste_region(canvas, gl, P(dx0) - padp, P(dy0) - padp)
    # 底栏主体：黑玻璃 + 亮银/红金属边
    panel(canvas, (dx0, dy0, dx1, dy1), dr,
          fill_top=(62, 32, 36, 242), fill_bot=(16, 10, 12, 252),
          border=((0, (255, 224, 206, 255)), (0.22, (176, 118, 108, 250)), (0.55, (86, 42, 46, 240)),
                  (0.82, (164, 40, 44, 246)), (1, (255, 88, 78, 255))),
          border_w=2.2, shadow=20, shadow_a=200, shadow_dy=8, sheen=0.18, top_rim=140, glow=(255, 58, 50, 44, 7))
    # 内缘底部红色反射 + 顶部玻璃高光带
    ix0, iy0, ix1, iy1 = dx0 + 5, dy0 + 5, dx1 - 5, dy1 - 5
    iw, ih = (ix1 - ix0) * S, (iy1 - iy0) * S
    rgrad = grad_img(iw, ih, [
        (0.0, (255, 240, 232, 30)), (0.20, (255, 140, 120, 0)),
        (0.62, (255, 88, 74, 0)), (0.84, (250, 68, 58, 46)), (1.0, (255, 86, 68, 108)),
    ], "v")
    rgrad.putalpha(ImageChops.multiply(rgrad.getchannel("A"), rmask(iw, ih, P(dr - 5))))
    paste_region(canvas, rgrad, P(ix0), P(iy0))
    rim_l = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    ImageDraw.Draw(rim_l).rounded_rectangle([P(3), P(3), iw - 1 - P(3), ih - 1 - P(3)], radius=P(dr - 9), outline=(255, 152, 124, 90), width=max(1, P(1.2)))
    paste_region(canvas, rim_l, P(ix0), P(iy0))
    # 中央徽章外圈红色光环（让中间 LOGO 突出）
    mcx, mcy, msize = 375, 1480, 132
    for br2, al2 in [(14, 70), (6, 112)]:
        padp = P(46)
        rw = int(msize * S + padp * 2); rh = rw
        gm = Image.new("L", (rw, rh), 0)
        c0 = padp + P(msize / 2 + 7)
        ImageDraw.Draw(gm).ellipse([c0 - P(msize / 2 + 7), c0 - P(msize / 2 + 7), c0 + P(msize / 2 + 7), c0 + P(msize / 2 + 7)], fill=al2)
        gm = gm.filter(ImageFilter.GaussianBlur(br2 * S * 0.45))
        gl = Image.new("RGBA", (rw, rh), (255, 56, 50, 255)); gl.putalpha(gm)
        paste_region(canvas, gl, P(mcx) - c0, P(mcy) - c0)
    icon_medallion(canvas, mcx, mcy, msize)
    # 导航图标与文字
    nav_items = [("service", "客服", 101), ("club", "俱乐部", 225), ("promo", "推广", 524), ("mine", "我的", 648)]
    for kind, label, cx in nav_items:
        draw_nav_button(canvas, cx, 1480, 104, 100, kind, label)


# ---------------------------------------------------------------- content
def build():
    canvas = make_background()

    # ===== 顶部栏
    draw_logo_plaque(canvas, 24, 24, 336, 90)
    # 设置按钮
    panel(canvas, (510, 34, 568, 92), 17,
          fill_top=(38, 23, 26, 242), fill_bot=(12, 8, 10, 250),
          border=((0, (196, 166, 156, 240)), (0.5, (70, 44, 46, 230)), (1, (146, 36, 40, 235))),
          border_w=1.6, shadow=10, shadow_a=180, shadow_dy=4, sheen=0.14, top_rim=95)
    draw_icon_sliders(canvas, 539, 63)
    # 排行榜按钮
    panel(canvas, (580, 34, 724, 92), 29,
          fill_top=(40, 24, 27, 242), fill_bot=(12, 8, 10, 250),
          border=((0, (206, 166, 150, 240)), (0.5, (72, 44, 44, 230)), (1, (176, 42, 46, 240))),
          border_w=1.6, shadow=10, shadow_a=180, shadow_dy=5, sheen=0.14, top_rim=95, glow=(190, 38, 36, 12, 4))
    draw_icon_trophy(canvas, 612, 63, (246, 206, 134, 255))
    text_at(canvas, (676, 63), "排行榜", cjkB(22), fill=(250, 238, 228, 255), anchor="mm", s_off=(0, 1.6), s_alpha=170, s_blur=1.2)

    # ===== 资料卡
    panel(canvas, (28, 126, 722, 272), 30,
          fill_top=(44, 26, 30, 236), fill_bot=(14, 10, 12, 248),
          border=((0, (244, 200, 182, 250)), (0.26, (118, 78, 76, 240)), (0.58, (56, 34, 36, 235)), (0.86, (152, 40, 44, 240)), (1, (236, 70, 66, 248))),
          border_w=2.0, shadow=18, shadow_a=205, shadow_dy=8, sheen=0.16, top_rim=115, glow=(240, 44, 46, 16, 5))
    # 头像
    draw_avatar(canvas, 96, 199, 88, "a24.png", ring="gold", ring_w=3.2)
    # 名字 / VIP / ID
    text_at(canvas, (160, 186), "两棵树", cjkB(31), fill=(252, 242, 234, 255), anchor="lm", s_off=(0, 2), s_alpha=190, s_blur=1.6)
    # VIP pill
    panel(canvas, (286, 170, 350, 202), 8,
          fill_top=(62, 42, 24, 245), fill_bot=(26, 17, 12, 245),
          border=((0, (236, 196, 126, 255)), (0.5, (116, 82, 42, 240)), (1, (198, 148, 78, 240))),
          border_w=1.4, shadow=4, shadow_a=120, shadow_dy=2, sheen=0.14, top_rim=90)
    text_at(canvas, (318, 186), "VIP 3", din(16), fill=(244, 208, 142, 255), anchor="mm", shadow=False)
    text_at(canvas, (160, 228), "ID: 157710", en(20), fill=(188, 170, 166, 245), anchor="lm", s_off=(0, 1), s_alpha=150, s_blur=1.0)
    draw_icon_copy(canvas, 332, 228, 13)

    # 货币胶囊
    for i, (label, value, icon, col, label_col) in enumerate([
        ("金币", "1,208", "coin", (252, 238, 224, 255), (240, 200, 132, 255)),
        ("钻石", "18,100", "diamond", (238, 246, 250, 255), (150, 204, 228, 255)),
    ]):
        bx0, by0, bx1, by1 = 434, 142 + i * 56, 700, 190 + i * 56
        panel(canvas, (bx0, by0, bx1, by1), 24,
              fill_top=(32, 21, 24, 248), fill_bot=(10, 8, 10, 252),
              border=((0, (148, 118, 112, 230)), (0.5, (56, 38, 40, 225)), (1, (112, 30, 34, 235))),
              border_w=1.4, shadow=5, shadow_a=160, shadow_dy=3, sheen=0.12, top_rim=80)
        # 图标
        if icon == "coin":
            draw_icon_coin(canvas, 462, (by0 + by1) / 2, 16)
        else:
            draw_icon_diamond(canvas, 462, (by0 + by1) / 2, 16)
        text_at(canvas, (488, (by0 + by1) / 2 - 0.5), value, din(25), fill=col, anchor="lm", s_off=(0, 1.4), s_alpha=170, s_blur=1.2)
        # 分隔线
        d = ImageDraw.Draw(canvas)
        d.line([(P(626), P(by0 + 10)), (P(626), P(by1 - 10))], fill=(255, 255, 255, 24), width=max(1, P(1)))
        text_at(canvas, (662, (by0 + by1) / 2), label, cjkM(15), fill=label_col, anchor="mm", shadow=False)

    # ===== 额度条
    panel(canvas, (28, 284, 722, 340), 28,
          fill_top=(34, 22, 25, 240), fill_bot=(11, 8, 10, 250),
          border=((0, (140, 110, 104, 230)), (0.5, (52, 34, 36, 220)), (1, (120, 32, 36, 235))),
          border_w=1.5, shadow=12, shadow_a=190, shadow_dy=5, sheen=0.12, top_rim=85)
    # 左半：俱乐部额度
    draw_icon_coin(canvas, 66, 313, 13, star=False)
    text_at(canvas, (90, 300), "俱乐部额度", cjkM(13.5), fill=(196, 174, 166, 240), anchor="lm", shadow=False)
    text_at(canvas, (90, 322), "12,000", din(22), fill=(246, 210, 148, 255), anchor="lm", s_off=(0, 1.2), s_alpha=160, s_blur=1.0)
    # 分隔菱形
    d = ImageDraw.Draw(canvas)
    d.line([(P(375), P(298)), (P(375), P(326))], fill=(255, 255, 255, 22), width=max(1, P(1)))
    d.polygon([(P(375), P(305)), (P(380), P(312)), (P(375), P(319)), (P(370), P(312))], fill=(196, 68, 62, 255), outline=(255, 204, 168, 200))
    # 右半：联盟池
    # 三角徽标
    cxp, cyp = 420, 312
    d.ellipse([P(cxp - 15), P(cyp - 15), P(cxp + 15), P(cyp + 15)], fill=(26, 16, 18, 255), outline=(152, 60, 56, 230), width=max(1, P(1.4)))
    d.polygon([(P(cxp), P(cyp - 8)), (P(cxp + 8), P(cyp + 6)), (P(cxp - 8), P(cyp + 6))], outline=(236, 196, 140, 255), width=max(1, P(1.6)))
    text_at(canvas, (444, 300), "联盟池", cjkM(13.5), fill=(196, 174, 166, 240), anchor="lm", shadow=False)
    text_at(canvas, (444, 322), "3,450,000", din(22), fill=(248, 236, 222, 255), anchor="lm", s_off=(0, 1.2), s_alpha=160, s_blur=1.0)

    # ===== 过滤行
    panel(canvas, (28, 356, 402, 416), 30,
          fill_top=(34, 22, 25, 240), fill_bot=(11, 8, 10, 250),
          border=((0, (140, 110, 104, 230)), (0.5, (52, 34, 36, 220)), (1, (120, 32, 36, 235))),
          border_w=1.5, shadow=10, shadow_a=180, shadow_dy=4, sheen=0.10, top_rim=85)
    # active tab 全（水晶玻璃胶囊）
    crystal_capsule(canvas, (35, 363, 123, 409), 23, tint="red", shadow=6, sheen=1.0)
    text_at(canvas, (79, 386), "全", cjkB(23), fill=(255, 244, 236, 255), anchor="mm", s_off=(0, 1.4), s_alpha=150, s_blur=1.0)
    for i, (label, cx) in enumerate([("小", 171), ("中", 258), ("大", 346)]):
        text_at(canvas, (cx, 386), label, cjkB(22), fill=(212, 196, 188, 235), anchor="mm", shadow=False)
        if i < 2:
            d.line([(P(cx + 44), P(372)), (P(cx + 44), P(400))], fill=(255, 255, 255, 14), width=max(1, P(1)))
    # checkbox 有空位
    panel(canvas, (420, 372, 445, 397), 7,
          fill_top=(36, 23, 26, 248), fill_bot=(12, 8, 10, 252),
          border=((0, (210, 100, 92, 240)), (0.5, (92, 36, 38, 230)), (1, (176, 52, 54, 240))),
          border_w=1.4, shadow=4, shadow_a=140, shadow_dy=2, sheen=0.12, top_rim=90)
    text_at(canvas, (459, 386), "有空位", cjkM(21), fill=(238, 224, 214, 245), anchor="lm", shadow=False, s_off=(0, 1.2), s_alpha=160)
    # 加入房间按钮（水晶玻璃胶囊）
    crystal_capsule(canvas, (540, 354, 722, 418), 32, tint="red", shadow=8, sheen=1.15)
    draw_icon_lightning(canvas, 578, 386, 17, (255, 232, 192, 255))
    text_at(canvas, (644, 386), "加入房间", cjkB(24), fill=(255, 247, 240, 255), anchor="mm", s_off=(0, 1.8), s_alpha=170, s_blur=1.3)

    # ===== 房间卡片 2×2
    # 席位名字配色
    names_pool = [
        ("a23.png", "小茉莉", "rose", (244, 228, 216, 250)),
        ("a47.png", "晚风", "gold", (246, 206, 142, 250)),
        ("a29.png", "阿七", "rose", (244, 228, 216, 250)),
        ("a36.png", "山河", "silver", (224, 214, 206, 250)),
        ("a41.png", "月亮", "rose", (246, 206, 142, 250)),
        ("a48.png", "小北", "gold", (244, 228, 216, 250)),
        ("a53.png", "南风知意", "silver", (232, 218, 208, 250)),
        ("a54.png", "青柠", "rose", (244, 228, 216, 250)),
        ("a59.png", "阿澈", "gold", (244, 228, 216, 250)),
        ("a60.png", "糖糖", "rose", (246, 206, 142, 250)),
        ("a65.png", "凌晨", "silver", (224, 214, 206, 250)),
        ("a66.png", "鹿鸣", "gold", (244, 228, 216, 250)),
        ("a71.png", "山野", "rose", (246, 206, 142, 250)),
        ("a72.png", "小满", "rose", (244, 228, 216, 250)),
        ("a77.png", "阿梨", "gold", (244, 228, 216, 250)),
        ("a78.png", "老周", "silver", (224, 214, 206, 250)),
        ("a83.png", "团子", "rose", (246, 206, 142, 250)),
        ("a84.png", "清和", "gold", (244, 228, 216, 250)),
        ("a89.png", "泡泡", "rose", (244, 228, 216, 250)),
        ("a90.png", "深夜", "silver", (224, 214, 206, 250)),
        ("a95.png", "十二", "gold", (246, 206, 142, 250)),
        ("a96.png", "南栀", "rose", (244, 228, 216, 250)),
    ]
    rooms = [
        {"no": "278085", "stake": "1皮", "state": "进行中",
         "lines": [("30分钟 · 3/8人", (214, 194, 184, 248), 15),
                   ("标准局", (248, 234, 222, 250), 18),
                   ("可休", (214, 194, 184, 240), 16),
                   ("剩余 25:12", (236, 194, 132, 248), 15)]},
        {"no": "242991", "stake": "2皮", "state": "等待中",
         "lines": [("30分钟 · 3/8人", (214, 194, 184, 248), 15),
                   ("标准局", (248, 234, 222, 250), 18),
                   ("可休", (214, 194, 184, 240), 16),
                   ("等待加入", (192, 172, 162, 235), 15)]},
        {"no": "485174", "stake": "1皮", "state": "进行中",
         "lines": [("30分钟 · 3/8人", (214, 194, 184, 248), 15),
                   ("标准局", (248, 234, 222, 250), 18),
                   ("可休", (214, 194, 184, 240), 16),
                   ("剩余 08:45", (236, 194, 132, 248), 15)]},
        {"no": "461645", "stake": "2皮", "state": "进行中",
         "lines": [("30分钟 · 3/8人", (214, 194, 184, 248), 15),
                   ("标准局", (248, 234, 222, 250), 18),
                   ("可休", (214, 194, 184, 240), 16),
                   ("剩余 18:30", (236, 194, 132, 248), 15)]},
    ]
    cw, ch = 355, 454
    xs = [14, 381]
    ys = [432, 898]
    idx = 0
    for r_i, y0 in enumerate(ys):
        for c_i, x0 in enumerate(xs):
            room = rooms[r_i * 2 + c_i]
            # 每个卡片取8个席位
            seats = {-1: [], 1: []}
            for j in range(4):
                seats[-1].append(names_pool[(idx * 8 + j) % len(names_pool)])
                seats[1].append(names_pool[(idx * 8 + 4 + j) % len(names_pool)])
            idx += 1
            draw_room_card(canvas, x0, y0, cw, ch, room, seats)

    # 前景装饰：右下扑克牌 + 左下筹码（压在卡片下沿与底栏之间，填满留白）
    draw_bg_decor(canvas)

    # ===== 底部导航（圆润玻璃金属底座 + 中央徽章）
    draw_dock(canvas)

    # 最终整体微调：轻微降对比/阴影感，保证夜间舒适
    out = canvas.convert("RGB").resize((750, 1624), Image.LANCZOS)
    # 细微暗角（最终层）
    arr = np.array(out).astype(np.float32)
    yy, xx = np.mgrid[0:1624, 0:750].astype(np.float32)
    vx = (xx - 375) / 375; vy = (yy - 812) / 812
    v = np.clip(1 - 0.05 * (vx ** 2) - 0.03 * (vy ** 2), 0.90, 1.0)
    arr *= v[:, :, None]
    # —— 红色泛光（Bloom）：提取高饱和红色亮部，模糊后 Screen 叠回 ——
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    redness = np.clip((r - np.maximum(g, b)) / 255.0, 0, 1)
    weight = np.clip((redness - 0.30) / 0.42, 0, 1) * np.clip((r - 150) / 105.0, 0, 1)
    # 顶部 NG POKER 标识区域减少泛光叠加，保持字面清晰锐利
    yy_p, xx_p = np.mgrid[0:1624, 0:750].astype(np.float32)
    fx = np.clip((xx_p - 14) / 10.0, 0, 1) * np.clip((370 - xx_p) / 10.0, 0, 1)
    fy = np.clip((yy_p - 16) / 10.0, 0, 1) * np.clip((124 - yy_p) / 10.0, 0, 1)
    weight *= (1.0 - 0.94 * (fx * fy))
    hi = arr * weight[:, :, None]
    hi_img = Image.fromarray(np.clip(hi, 0, 255).astype(np.uint8))
    b_small = np.array(hi_img.filter(ImageFilter.GaussianBlur(1.6)), dtype=np.float32)
    b_big = np.array(hi_img.filter(ImageFilter.GaussianBlur(5.5)), dtype=np.float32)
    bloom = b_small * 0.20 + b_big * 0.07
    # 轻微提亮暗部并叠加泛光
    arr = 255.0 - (255.0 - arr) * (1.0 - np.clip(bloom, 0, 255) / 255.0)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    os.makedirs(OUT_DIR, exist_ok=True)
    dst = os.path.join(OUT_DIR, "01-大厅重设计-渲染效果图.png")
    out.save(dst, optimize=True)
    print("saved", dst, out.size)


if __name__ == "__main__":
    build()