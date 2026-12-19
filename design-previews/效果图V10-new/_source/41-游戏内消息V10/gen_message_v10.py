# -*- coding: utf-8 -*-
"""游戏内消息界面 V10 新效果图（IMG_5054）切图。"""
import os, sys, math, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v10_redraw_utils import (ROOT, S, canvas, vgrad, comp_panel, text_on, diamond, radial_glow,
                              clip_layer, write_asset, FONT)

OUT = os.path.join(ROOT, "assets/V10/06-消息")
GOLD = [(0.0, (255, 248, 228)), (0.35, (246, 222, 178)), (0.62, (222, 184, 124)), (0.84, (244, 214, 162)), (1.0, (188, 138, 78))]
CREAM = [(0.0, (255, 246, 230)), (0.55, (240, 220, 186)), (1.0, (206, 178, 136))]


def shadow_rrect(cv, box, radius, blur, color, off=(0, 3)):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle(((x0 + off[0]) * S, (y0 + off[1]) * S, (x1 + off[0]) * S, (y1 + off[1]) * S),
                        int(radius * S), fill=color)
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur * S)))


def rounded_grad(cv, box, radius, stops, border=None, bw=1.2, inner_hi=True, shadow=True):
    x0, y0, x1, y1 = box
    if shadow:
        shadow_rrect(cv, box, radius, 6, (0, 0, 0, 130), (0, 2))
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


def build_bg():
    W, H = 750, 1624
    cv = canvas(W, H)
    rounded_grad(cv, (0, 0, W, H), 1,
                 [(0.0, (18, 16, 15)), (0.4, (12, 11, 11)), (0.75, (10, 10, 10)), (1.0, (15, 10, 10))],
                 border=None, bw=0, inner_hi=False, shadow=False)
    radial_glow(cv, W * 0.5, 0, 300, 160, (110, 24, 24), 70)
    radial_glow(cv, W * 0.5, H, 330, 130, (130, 28, 24), 86)
    # 右下暗红斜楔
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.polygon([((W - 300) * S, H * S), (W * S, (H - 230) * S), (W * S, H * S)], fill=(108, 16, 22, 105))
    cv.alpha_composite(lay)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([((W - 330) * S, (H - 12) * S), ((W - 6) * S, (H - 210) * S)], fill=(190, 38, 34, 105), width=int(2 * S))
    cv.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4 * S)))
    return cv


def build_title():
    W, H = 160, 64
    cv = canvas(W, H)
    # 竖条 + 下划线
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((14 * S, 12 * S, 19 * S, 45 * S), int(2 * S), fill=(236, 204, 152, 255))
    d.line([(12 * S, 55 * S), ((W - 12) * S, 55 * S)], fill=(206, 172, 124, 170), width=max(1, int(1.0 * S)))
    diamond(cv, W / 2, 55, 2.8, (232, 204, 158, 230))
    cv.alpha_composite(lay)
    text_on(cv, (84, 28), "消息", 35, grad=GOLD, anchor="mm", stroke=0.5, stroke_fill=(86, 58, 32, 160),
            shadow=((0, 2), (0, 0, 0, 150)))
    return cv


def build_row():
    W, H = 692, 112
    cv = canvas(W, H)
    rounded_grad(cv, (0, 0, W, H), 18,
                 [(0.0, (30, 27, 25, 246)), (0.42, (20, 18, 17, 244)), (1.0, (15, 12, 12, 246))],
                 border=[(0.0, (214, 178, 132, 145)), (0.5, (142, 108, 76, 88)), (1.0, (210, 130, 98, 130))],
                 bw=1.2, inner_hi=True, shadow=True)
    # 右下角柔和红晕（径向渐隐，避免大片亮红）
    gl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    radial_glow(gl, W - 46, H - 12, 150, 46, (170, 30, 30), 96)
    rm = Image.new("L", cv.size, 0)
    ImageDraw.Draw(rm).rounded_rectangle((0, 0, cv.width - 1, cv.height - 1), int(18 * S), fill=255)
    gl.putalpha(Image.composite(gl.getchannel("A"), Image.new("L", cv.size, 0), rm))
    cv.alpha_composite(gl)
    # 左侧红竖条 + 光晕
    radial_glow(cv, 11, H / 2, 20, 56, (255, 68, 58), 92)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((5.5 * S, (H / 2 - 38) * S, 10.5 * S, (H / 2 + 38) * S), int(2.4 * S), fill=(255, 78, 68, 255))
    cv.alpha_composite(lay)
    return cv


def build_back():
    W = H = 56
    cv = canvas(W, H)
    radial_glow(cv, 28, 28, 30, 30, (176, 140, 96), 46)
    comp_panel(cv, (1.5, 1.5, W - 1.5, H - 1.5), 12,
               [(0.0, (34, 30, 26, 235)), (0.55, (16, 14, 13, 238)), (1.0, (20, 15, 13, 238))],
               border_stops=[(0.0, (252, 226, 182, 230)), (0.5, (184, 146, 98, 190)), (1.0, (226, 178, 122, 215))],
               bw=1.5, top_hi=True, shadow=False)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    # 左箭头
    p1 = (34 * S, 28 * S); p2 = (15 * S, 28 * S)
    d.line([p1, p2], fill=(248, 228, 194, 255), width=int(2.4 * S))
    d.line([(15 * S, 28 * S), (24 * S, 18 * S)], fill=(248, 228, 194, 255), width=int(2.4 * S), joint="curve")
    d.line([(15 * S, 28 * S), (24 * S, 38 * S)], fill=(248, 228, 194, 255), width=int(2.4 * S), joint="curve")
    cv.alpha_composite(lay)
    return cv


def build_refresh():
    W = H = 36
    cv = canvas(W, H)
    radial_glow(cv, 18, 18, 19, 19, (210, 174, 118), 60)
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    col = (246, 222, 180, 255); lw = int(2.4 * S)
    # 两段圆弧 + 箭头
    d.arc((6 * S, 6 * S, 30 * S, 30 * S), 200, 345, fill=col, width=lw)
    d.arc((6 * S, 6 * S, 30 * S, 30 * S), 20, 165, fill=col, width=lw)
    # 上箭头（右上）
    d.line([(26.5 * S, 12.5 * S), (28.5 * S, 7.5 * S), (23.2 * S, 8.2 * S)], fill=col, width=lw, joint="curve")
    d.line([(9.5 * S, 23.5 * S), (7.5 * S, 28.5 * S), (12.8 * S, 27.8 * S)], fill=col, width=lw, joint="curve")
    cv.alpha_composite(lay)
    return cv


def build_overlay():
    W, H = 750, 1624
    arr = np.zeros((H * S, W * S, 4), dtype=np.uint8)
    arr[:, :, 0] = 2; arr[:, :, 1] = 4; arr[:, :, 2] = 6
    ys = np.arange(H * S) / S
    # 顶部近黑遮住列表，下方渐弱保留牌桌/HUD 可见
    a = np.interp(ys, [0, 640, 720, 860, 1050, 1400, 1624], [252, 248, 242, 238, 236, 232, 226])
    arr[:, :, 3] = np.repeat(a[:, None], W * S, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def main():
    write_asset(OUT, "msg_bg", build_bg())
    write_asset(OUT, "msg_title", build_title())
    write_asset(OUT, "msg_row", build_row())
    write_asset(OUT, "msg_back_v10", build_back())
    write_asset(OUT, "msg_refresh_v10", build_refresh())
    write_asset(OUT, "msg_overlay_v10", build_overlay())


if __name__ == "__main__":
    main()
