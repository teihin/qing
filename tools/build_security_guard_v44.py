#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 2026-12-24 两张新截图生成安全卫士 V44 切图与静态底图。

输出到 assets/V10/83-安全卫士V44/ ，全部为 2x 逻辑尺寸 PNG。
"""
from __future__ import annotations

import json
import math
import os
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path("/Volumes/SSD/qing")
OUT = ROOT / "assets/V10/83-安全卫士V44"
PREVIEW = ROOT / "design-previews/安全卫士动画"
REF_MAIN = PREVIEW / "参考-主界面.png"
REF_LIST = PREVIEW / "参考-封禁名单.png"

S = 2  # 逻辑像素 -> 输出像素
SS = 2  # 额外超采样倍数（绘制 4x 再缩到 2x）

FONT_CN = "/Volumes/SSD/qing/assets/font/PingFF.ttf"
FONT_CN_LIGHT = "/Volumes/SSD/qing/assets/font/PingFF.ttf"
FONT_NUM = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def rgb(hexstr: str):
    hexstr = hexstr.lstrip("#")
    return tuple(int(hexstr[i : i + 2], 16) for i in (0, 2, 4))


def rgba(hexstr: str, a: int = 255):
    return rgb(hexstr) + (a,)


def font(path: str, size: float):
    return ImageFont.truetype(path, int(round(size)))


def vertical_gradient(w: int, h: int, top: tuple[int, int, int], bottom: tuple[int, int, int]):
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top_arr = np.array(top, dtype=np.float32)[None, None, :]
    bot_arr = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = top_arr * (1.0 - ys) + bot_arr * ys
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def diagonal_gradient(w: int, h: int, tl, tr, bl, br):
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :, None]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    tl = np.array(tl, np.float32)[None, None, :]
    tr = np.array(tr, np.float32)[None, None, :]
    bl = np.array(bl, np.float32)[None, None, :]
    br = np.array(br, np.float32)[None, None, :]
    arr = (tl * (1 - xs) + tr * xs) * (1 - ys) + (bl * (1 - xs) + br * xs) * ys
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def rounded_mask(w: int, h: int, radius: float):
    """绘制带抗锯齿的圆角矩形蒙版。入参为输出尺寸，内部 4x 绘制。"""
    k = 4
    m = Image.new("L", (w * k, h * k), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), radius=radius * k, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rounded_asset(
    w: int,
    h: int,
    radius: float,
    fill: Image.Image | tuple,
    border: tuple | None = None,
    border_width: float = 0,
    top_highlight: tuple | None = None,
    shadow: bool = False,
):
    """生成 2x 圆角 PNG 素材；fill 可为 RGB Image 或颜色元组。"""
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mask = rounded_mask(w, h, radius)
    if isinstance(fill, tuple):
        fill_img = Image.new("RGB", (w, h), fill[:3])
    else:
        fill_img = fill.convert("RGB")
    if shadow:
        sh = mask.filter(ImageFilter.GaussianBlur(radius * 0.3))
        sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_layer.putalpha(sh.point(lambda v: int(v * 0.35)))
        out.alpha_composite(sh_layer)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(fill_img, (0, 0))
    layer.putalpha(mask)
    out.alpha_composite(layer)
    if border is not None and border_width > 0:
        k = 2
        b = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        bd = ImageDraw.Draw(b)
        bd.rounded_rectangle(
            (0, 0, w * k - 1, h * k - 1),
            radius=radius * k,
            outline=border,
            width=max(1, int(round(border_width * k))),
        )
        b = b.resize((w, h), Image.LANCZOS)
        out.alpha_composite(b)
    if top_highlight is not None:
        k = 2
        hl = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hl)
        inset = max(2, int(round(1.5 * k)))
        hd.rounded_rectangle(
            (inset, inset, w * k - inset, h * k - inset),
            radius=radius * k,
            outline=top_highlight,
            width=max(1, int(round(1 * k))),
        )
        hl = hl.resize((w, h), Image.LANCZOS)
        # 只保留上半部分，模拟顶部内高光
        alpha = np.array(hl.getchannel("A"), dtype=np.float32)
        ys = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None]
        alpha *= np.clip(ys * 2.4, 0, 1)
        hl.putalpha(Image.fromarray(alpha.astype(np.uint8), "L"))
        out.alpha_composite(hl)
    return out


def extract_on_bg(
    img: Image.Image,
    box: tuple[int, int, int, int],
    bg: tuple[int, int, int],
    alpha_gain: float = 1.0,
    alpha_floor: float = 0.0,
    alpha_ceiling: float = 1.0,
    alpha_subtract: float = 0.0,
    mask_fn=None,
):
    """从截图中按亮度差提取带透明通道的元素，并尽量去除底色污染。"""
    crop = np.array(img.crop(box).convert("RGB"), dtype=np.float32)
    bg_arr = np.array(bg, dtype=np.float32)[None, None, :]
    diff = np.clip(crop - bg_arr, 0, 255)
    denom = np.maximum(255.0 - bg_arr, 1.0)
    alpha = np.max(diff / denom, axis=2)
    if mask_fn is not None:
        alpha *= mask_fn(crop.shape[0], crop.shape[1])
    alpha = np.clip(alpha * alpha_gain, 0.0, 1.0)
    if alpha_subtract > 0:
        alpha = np.clip((alpha - alpha_subtract) / max(1.0 - alpha_subtract, 1e-6), 0.0, 1.0)
    alpha = np.where(alpha < alpha_floor, 0.0, alpha)
    alpha = np.clip(alpha / max(alpha_ceiling, 1e-6), 0.0, 1.0)
    safe = np.maximum(alpha, 1e-4)[:, :, None]
    fg = bg_arr + diff / safe
    fg = np.clip(fg, 0, 255)
    rgba_arr = np.dstack([fg, alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(rgba_arr, "RGBA")


def paste_scaled(base: Image.Image, src: Image.Image, x: int, y: int, w: int, h: int):
    """把 src 用 LANCZOS 缩放到 (w,h) 后贴到 base 的 (x,y)。"""
    resized = src.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS)
    base.alpha_composite(resized, (int(round(x)), int(round(y))))


def draw_text_center(draw: ImageDraw.ImageDraw, cx: float, cy: float, text: str, fnt, fill, shadow=None):
    if shadow is not None:
        draw.text((cx + shadow[0], cy + shadow[1]), text, font=fnt, fill=shadow[2], anchor="mm")
    draw.text((cx, cy), text, font=fnt, fill=fill, anchor="mm")


# ---------------------------------------------------------------------------
# 1. 基础底图
# ---------------------------------------------------------------------------

def build_panel_bg():
    w, h = 614 * S, 770 * S
    # 截图内部颜色约 #1b1a21 -> #17151d，左上略亮
    fill = diagonal_gradient(
        w, h,
        tl=rgb("#22202a"),
        tr=rgb("#1d1b24"),
        bl=rgb("#191720"),
        br=rgb("#16141c"),
    )
    asset = rounded_asset(w, h, radius=22 * S, fill=fill)
    # 外缘暖金细边框 + 内侧暗边
    border = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    k = 2
    bw, bh = w * k, h * k
    b = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    bd.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=22 * S * k, outline=rgba("#7c6847", 235), width=int(1.4 * S * k))
    bd.rounded_rectangle((int(1.8 * S * k), int(1.8 * S * k), bw - int(1.8 * S * k) - 1, bh - int(1.8 * S * k) - 1),
                         radius=(22 * S - 2) * k, outline=rgba("#4a3e2e", 220), width=max(1, int(1.0 * S * k)))
    b = b.resize((w, h), Image.LANCZOS)
    asset.alpha_composite(b)
    # 顶部内侧一层柔和暗金高光
    hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    k2 = 2
    hd = ImageDraw.Draw(hl)
    hd.rounded_rectangle((int(3 * S * k2), int(3 * S * k2), w * k2 - int(3 * S * k2) - 1, h * k2 - int(3 * S * k2) - 1),
                         radius=(22 * S - 3) * k2, outline=rgba("#cdb383", 36), width=int(1.0 * S * k2))
    hl = hl.resize((w, h), Image.LANCZOS)
    alpha = np.array(hl.getchannel("A"), np.float32)
    ys = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None]
    alpha *= np.clip(ys * 2.0, 0, 1)
    hl.putalpha(Image.fromarray(alpha.astype(np.uint8), "L"))
    asset.alpha_composite(hl)
    return asset


def build_tabs_bg():
    w, h = 554 * S, 78 * S
    fill = vertical_gradient(w, h, rgb("#2c2b33"), rgb("#25242b"))
    return rounded_asset(w, h, radius=16 * S, fill=fill, border=rgba("#3f3d48", 230),
                         border_width=1.2 * S, top_highlight=rgba("#ffffff", 18))


def build_tab_image(selected: bool, text_src: Image.Image, box: tuple[int, int, int, int], bg: tuple[int, int, int]):
    w, h = 270 * S, 70 * S
    if selected:
        fill = vertical_gradient(w, h, rgb("#19181c"), rgb("#111014"))
        img = rounded_asset(w, h, radius=14 * S, fill=fill, border=rgba("#4d4130", 235),
                            border_width=1.2 * S, top_highlight=rgba("#e2c995", 28))
    else:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    txt = extract_on_bg(text_src, box, bg, alpha_gain=1.08, alpha_floor=0.025, alpha_subtract=0.04)
    # 文本在 270x70 逻辑格内居中；截图里文字本身居中（偏移 < 1px）
    tw = int(round(txt.width / 1.2785 * S))
    th = int(round(txt.height / 1.283 * S))
    # 文本裁剪带少量透明边，保持原比例居中
    paste_scaled(img, txt, (w - tw) / 2.0, (h - th) / 2.0, tw, th)
    return img


# ---------------------------------------------------------------------------
# 2. 主界面静态图
# ---------------------------------------------------------------------------

def build_main_static(ref_main: Image.Image):
    w, h = 614 * S, 770 * S
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # 标题美术字：截图坐标 (46,236)-(424,348)，相对面板左上 (17,13)
    title = extract_on_bg(ref_main, (46, 236, 424, 348), (29, 27, 34), alpha_gain=1.12, alpha_floor=0.02, alpha_subtract=0.03)
    tx = (46 - 17) / 1.2785 * S
    ty = (236 - 13) / 1.283 * S
    paste_scaled(layer, title, tx, ty, 378 / 1.2785 * S, 112 / 1.283 * S)

    # 大盾牌：截图坐标 (448,160)-(772,505)，遮住左侧副标题胶囊范围
    def shield_mask(rh, rw):
        m = np.ones((rh, rw), dtype=np.float32)
        # 四边羽化，避免贴图截断边；左边界从副标题胶囊右侧开始，防止把胶囊边缘带进来
        ys, xs = np.mgrid[0:rh, 0:rw]
        edge = np.minimum.reduce([xs, ys, rw - 1 - xs, rh - 1 - ys]).astype(np.float32)
        m *= np.clip(edge / 20.0, 0.0, 1.0)
        return m

    shield = extract_on_bg(ref_main, (470, 160, 772, 505), (26, 25, 32),
                           alpha_gain=1.35, alpha_floor=0.015, alpha_subtract=0.075, mask_fn=shield_mask)
    sx = (470 - 17) / 1.2785 * S
    sy = (160 - 13) / 1.283 * S
    paste_scaled(layer, shield, sx, sy, 302 / 1.2785 * S, 345 / 1.283 * S)

    # 副标题胶囊
    pill_w, pill_h = int(322 * S), int(42 * S)
    pill = rounded_asset(pill_w, pill_h, radius=12 * S,
                         fill=vertical_gradient(pill_w, pill_h, rgb("#1b1d21"), rgb("#16181b")),
                         border=rgba("#4d4438", 180), border_width=1.0 * S,
                         top_highlight=rgba("#ffffff", 14))
    layer.alpha_composite(pill, (int(30 * S), int(272 * S)))
    # 小闹钟
    clock = extract_on_bg(ref_main, (68, 374, 108, 422), (25, 27, 30), alpha_gain=1.1, alpha_floor=0.02, alpha_subtract=0.05)
    paste_scaled(layer, clock, 42 * S, 277 * S, 40 / 1.2785 * S, 48 / 1.283 * S)

    d = ImageDraw.Draw(layer)
    f_sub = font(FONT_CN, 23.5 * S)
    d.text((78 * S, 293 * S), "7X24小时全方位实时防护", font=f_sub, fill=rgba("#d9d8dc"), anchor="lm")

    # 功能磁贴容器
    cont = rounded_asset(int(552 * S), int(212 * S), radius=18 * S,
                         fill=vertical_gradient(int(552 * S), int(212 * S), rgb("#10151a"), rgb("#0d1115")),
                         border=rgba("#3a3329", 210), border_width=1.1 * S,
                         top_highlight=rgba("#ffe3ae", 10))
    layer.alpha_composite(cont, (int(30 * S), int(370 * S)))

    # 勾选盾牌图标
    check = extract_on_bg(ref_main, (111, 540, 161, 593), (32, 35, 34), alpha_gain=1.12, alpha_floor=0.02, alpha_subtract=0.06)

    tiles = [
        ("作弊工具检测", 44, 384),
        ("伙牌检测", 316, 384),
        ("禁止数据采集", 44, 484),
        ("禁用模拟器", 316, 484),
    ]
    f_tile = font(FONT_CN, 25.5 * S)
    for label, x, y in tiles:
        tw, th = int(252 * S), int(84 * S)
        tile = rounded_asset(tw, th, radius=14 * S,
                             fill=vertical_gradient(tw, th, rgb("#282827"), rgb("#1b1d1c")),
                             border=rgba("#403d36", 210), border_width=1.0 * S,
                             top_highlight=rgba("#ffffff", 20))
        layer.alpha_composite(tile, (int(x * S), int(y * S)))
        paste_scaled(layer, check, (x + 20) * S, (y + 22) * S, 40 * S, 40 * S)
        d.text(((x + 72) * S, (y + th / S / 2 - 1) * S), label, font=f_tile, fill=rgba("#f0f0f2"), anchor="lm")

    # 底部两张统计卡（数字由 Label 动态渲染，这里只画底）
    for x in (30, 316):
        cw, ch = int(266 * S), int(130 * S)
        card = rounded_asset(cw, ch, radius=16 * S,
                             fill=vertical_gradient(cw, ch, rgb("#1f1e1a"), rgb("#171612")),
                             border=rgba("#353026", 220), border_width=1.1 * S,
                             top_highlight=rgba("#ffe6b0", 12))
        layer.alpha_composite(card, (int(x * S), int(600 * S)))

    return layer


def build_list_static():
    w, h = 614 * S, 770 * S
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(FONT_CN, 26 * S)
    d.text((307 * S, 731 * S), "- 统计近30天的封禁名单 -", font=f, fill=rgba("#8f8c95"), anchor="mm")
    return layer


# ---------------------------------------------------------------------------
# 3. 封禁名单行素材
# ---------------------------------------------------------------------------

def build_row_bg():
    w, h = 552 * S, 108 * S
    fill = vertical_gradient(w, h, rgb("#11171c"), rgb("#0d1114"))
    return rounded_asset(w, h, radius=16 * S, fill=fill, border=rgba("#26323b", 220),
                         border_width=1.1 * S, top_highlight=rgba("#ffffff", 12))


def build_avatar():
    size = 70 * S
    k = 4
    W = size * k
    U = S * k  # 1 个逻辑像素在超采样画布中的像素数（70 逻辑像素 -> 560 画布）

    def q(v):
        return int(round(v * U))

    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 外发光
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((q(1), q(1), q(69), q(69)), fill=rgba("#ff315f", 150))
    glow = glow.filter(ImageFilter.GaussianBlur(2.0 * U))
    img.alpha_composite(glow)
    # 深色底 + 红色圆环
    d.ellipse((q(3), q(3), q(67), q(67)), fill=rgb("#16131a"))
    d.ellipse((q(3), q(3), q(67), q(67)), outline=rgba("#ff426d"), width=q(3))
    d.ellipse((q(6), q(6), q(64), q(64)), outline=rgba("#b51c43"), width=q(1))
    d.ellipse((q(8), q(8), q(62), q(62)), fill=rgb("#2c2027"))
    # 白色人形（居中）
    d.ellipse((q(25), q(15), q(45), q(35)), fill=rgba("#f3ece3"))
    d.pieslice((q(14), q(35), q(56), q(72)), 180, 360, fill=rgba("#f3ece3"))
    return img.resize((size, size), Image.LANCZOS)


def build_reason_pill():
    w, h = 86 * S, 30 * S
    img = rounded_asset(w, h, radius=8 * S,
                        fill=vertical_gradient(w, h, rgb("#3d1826"), rgb("#33131f")),
                        border=rgba("#5c2639", 230), border_width=1.0 * S)
    d = ImageDraw.Draw(img)
    # 警报灯图标（与截图左侧小图标同款：半圆警灯 + 底部横条 + 左右光线）
    color = rgba("#ff4068")
    cx, cy = 17 * S, 17 * S
    r = 6.2 * S
    # 灯罩
    d.pieslice((cx - r, cy - r - 2 * S, cx + r, cy + r - 2 * S), 180, 360, fill=color)
    # 底座
    d.rounded_rectangle((cx - 8.5 * S, cy + 2.2 * S, cx + 8.5 * S, cy + 5.2 * S), radius=1.4 * S, fill=color)
    # 顶部与两侧光线
    d.line((cx, cy - 11 * S, cx, cy - 8.5 * S), fill=color, width=int(1.6 * S))
    for ang in (-140, -40, 140, 40):
        rad = math.radians(ang)
        x1 = cx + math.cos(rad) * 8.5 * S
        y1 = cy - 1 * S + math.sin(rad) * 8.5 * S
        x2 = cx + math.cos(rad) * 11.5 * S
        y2 = cy - 1 * S + math.sin(rad) * 11.5 * S
        d.line((x1, y1, x2, y2), fill=color, width=int(1.5 * S))
    return img


# ---------------------------------------------------------------------------
# 4. 落地预览（近似 Cocos 渲染结果，用于和参考截图对照）
# ---------------------------------------------------------------------------

def build_preview(panel_bg, tabs_bg, tab0_on, tab1_off, main_static, list_static,
                  row_bg, avatar, reason_pill, tab0_off, tab1_on):
    # 预览画布按 750x1624 实机画布中间区域，再缩放/裁切到参考图宽 785
    W, H = 614 * S, 770 * S
    bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bg.alpha_composite(panel_bg)
    bg.alpha_composite(tabs_bg, (int((614 - 554) / 2 * S), int(38 * S)))
    bg.alpha_composite(tab0_on, (int((614 / 2 - 137 - 135) * S), int(42 * S)))
    bg.alpha_composite(tab1_off, (int((614 / 2 + 137 - 135) * S), int(42 * S)))
    bg.alpha_composite(main_static)
    d = ImageDraw.Draw(bg)
    f_t = font(FONT_CN, 24.5 * S)
    f_n = font(FONT_NUM, 40 * S)
    # 统计卡标题与数字（Cocos Label 近似）
    for title, num, cx in [
        ("近 30 天封禁人数", "28", 163),
        ("近 3 天封禁人数", "5", 449),
    ]:
        d.text((cx * S, 636 * S), title, font=f_t, fill=rgba("#8f8e98"), anchor="mm")
        d.text((cx * S, 694 * S), num, font=f_n, fill=rgba("#ff383c"), anchor="mm")
    bg.save(PREVIEW / "落地预览-主界面.png")

    # 封禁名单
    bg2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bg2.alpha_composite(panel_bg)
    bg2.alpha_composite(tabs_bg, (int((614 - 554) / 2 * S), int(38 * S)))
    bg2.alpha_composite(tab0_off, (int((614 / 2 - 137 - 135) * S), int(42 * S)))
    bg2.alpha_composite(tab1_on, (int((614 / 2 + 137 - 135) * S), int(42 * S)))
    bg2.alpha_composite(list_static)
    d2 = ImageDraw.Draw(bg2)
    # 行列表
    names = ["B1020_wl23696481", "B1020_lz48405687", "我好起来啦", "火星撞地球", "手牌乐透", "示例玩家"]
    dates = ["2026-12-23", "2026-12-23", "2026-12-21", "2026-12-21", "2026-12-21", "2026-12-21"]
    f_name = font(FONT_CN, 29 * S)
    f_date = font(FONT_CN, 24 * S)
    f_stat = font(FONT_CN, 26 * S)
    f_reason = font(FONT_CN, 20 * S)
    row_top0 = 120
    for i, (nm, dt) in enumerate(zip(names, dates)):
        y = row_top0 + i * 116
        if y + 108 > 704:
            break
        bg2.alpha_composite(row_bg, (int(31 * S), int(y * S)))
        bg2.alpha_composite(avatar, (int((31 + 13) * S), int((y + 13) * S)))
        d2.text(((31 + 96) * S, (y + 36) * S), nm, font=f_name, fill=rgba("#f4f4f6"), anchor="lm")
        bg2.alpha_composite(reason_pill, (int((31 + 96) * S), int((y + 64) * S)))
        d2.text(((31 + 96 + 31) * S, (y + 79) * S), "伙牌", font=f_reason, fill=rgba("#ff5a82"), anchor="lm")
        d2.text(((31 + 552 - 16) * S, (y + 36) * S), dt, font=f_date, fill=rgba("#9896a0"), anchor="rm")
        d2.text(((31 + 552 - 16) * S, (y + 78) * S), "冻结", font=f_stat, fill=rgba("#f2f2f4"), anchor="rm")
    bg2.save(PREVIEW / "落地预览-封禁名单.png")



def ensure_folder_meta(folder: Path, meta_path: Path):
    if meta_path.exists():
        return
    data = {
        "ver": "1.1.3",
        "uuid": str(uuid.uuid4()),
        "importer": "folder",
        "isBundle": False,
        "bundleName": "",
        "priority": 1,
        "compressionType": {},
        "optimizeHotUpdate": {},
        "inlineSpriteFrames": {},
        "isRemoteBundle": {},
        "subMetas": {},
    }
    meta_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_texture_meta(png_path: Path):
    meta_path = png_path.with_suffix(png_path.suffix + ".meta")
    if meta_path.exists():
        return
    with Image.open(png_path) as im:
        width, height = im.size
    name = png_path.stem
    tex_uuid = str(uuid.uuid4())
    frame_uuid = str(uuid.uuid4())
    data = {
        "ver": "2.3.7",
        "uuid": tex_uuid,
        "importer": "texture",
        "type": "sprite",
        "wrapMode": "clamp",
        "filterMode": "bilinear",
        "premultiplyAlpha": False,
        "genMipmaps": False,
        "packable": False,
        "width": width,
        "height": height,
        "platformSettings": {},
        "subMetas": {
            name: {
                "ver": "1.0.6",
                "uuid": frame_uuid,
                "importer": "sprite-frame",
                "rawTextureUuid": tex_uuid,
                "trimType": "none",
                "trimThreshold": 1,
                "rotated": False,
                "offsetX": 0,
                "offsetY": 0,
                "trimX": 0,
                "trimY": 0,
                "width": width,
                "height": height,
                "rawWidth": width,
                "rawHeight": height,
                "borderTop": 0,
                "borderBottom": 0,
                "borderLeft": 0,
                "borderRight": 0,
                "subMetas": {},
            }
        },
    }
    meta_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def save_png(img: Image.Image, name: str):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    img.save(path, optimize=True)
    ensure_texture_meta(path)
    print("saved", path, img.size)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ensure_folder_meta(OUT, OUT.with_suffix(OUT.suffix + ".meta"))
    ref_main = Image.open(REF_MAIN).convert("RGB")
    ref_list = Image.open(REF_LIST).convert("RGB")

    panel_bg = build_panel_bg()
    save_png(panel_bg, "sg2_panel_bg.png")

    tabs_bg = build_tabs_bg()
    save_png(tabs_bg, "sg2_tabs_bg.png")

    tab0_on = build_tab_image(True, ref_main, (156, 88, 312, 142), (20, 19, 22))
    tab0_off = build_tab_image(False, ref_list, (151, 80, 305, 134), (41, 40, 47))
    tab1_on = build_tab_image(True, ref_list, (503, 80, 657, 134), (20, 19, 22))
    tab1_off = build_tab_image(False, ref_main, (509, 88, 663, 142), (41, 40, 47))
    save_png(tab0_on, "sg2_tab0_on.png")
    save_png(tab0_off, "sg2_tab0_off.png")
    save_png(tab1_on, "sg2_tab1_on.png")
    save_png(tab1_off, "sg2_tab1_off.png")

    main_static = build_main_static(ref_main)
    save_png(main_static, "sg2_main_static.png")

    list_static = build_list_static()
    save_png(list_static, "sg2_list_static.png")

    row_bg = build_row_bg()
    save_png(row_bg, "sg2_row_bg.png")
    avatar = build_avatar()
    save_png(avatar, "sg2_avatar.png")
    reason_pill = build_reason_pill()
    save_png(reason_pill, "sg2_reason_pill.png")

    build_preview(panel_bg, tabs_bg, tab0_on, tab1_off, main_static, list_static,
                  row_bg, avatar, reason_pill, tab0_off, tab1_on)


if __name__ == "__main__":
    main()