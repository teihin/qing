# -*- coding: utf-8 -*-
"""带入积分弹窗 V10 美术效果图（750×1624）。沿用黑红玻璃 + 香槟金霓虹语言。
仅出效果图，不改 prefab/脚本。输出 01-带入积分-实机效果.png。
"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

ROOT = "/Volumes/SSD/qing"
SRC21 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/21-玩家信息弹窗")
sys.path.insert(0, SRC21)
import build_player_info as P

W, H, S, CW, CH = P.W, P.H, P.S, P.CW, P.CH
f = P.f
panel = P.panel
glow_layer = P.glow_layer
draw_text = P.draw_text
diamond = P.diamond
star4 = P.star4
clipped_glow = P.clipped_glow
button_secondary = P.button_secondary
button_primary = P.button_primary
close_button = P.close_button
GOLD_GRAD = P.GOLD_GRAD

OUT_DIR = os.path.join(ROOT, "design-previews/效果图V10-new/22-带入积分")
OUT1 = os.path.join(OUT_DIR, "01-带入积分-实机效果.png")

# 弹窗布局：678×756，中心偏上 38px
PX0, PY0, PX1, PY1 = 36, 396, 714, 1152


def buyin_panel_base(canvas):
    panel(canvas, (PX0, PY0, PX1, PY1), 32,
          [(0, (40, 16, 22, 250)), (0.28, (25, 12, 18, 250)), (0.68, (16, 9, 14, 252)), (1, (9, 6, 10, 254))],
          border_stops=[(0, (255, 245, 214)), (0.28, (246, 196, 124)), (0.62, (214, 92, 64)), (1, (122, 22, 30))],
          bw=2.6, outer_glow=((255, 46, 60), 120, 8, 0))
    # 内金线
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(((PX0 + 10) * S, (PY0 + 10) * S, (PX1 - 10) * S, (PY1 - 10) * S), int(22 * S),
                         outline=(255, 204, 140, 42), width=int(1.2 * S))
    canvas.alpha_composite(gl)
    # 内部酒红柔光
    clipped_glow(canvas, (PX0, PY0, PX1, PY1), 32, 375, PY0 + 18, 300, (206, 30, 48), 62)
    clipped_glow(canvas, (PX0, PY0, PX1, PY1), 32, 375, PY1 - 20, 320, (170, 20, 36), 36)
    # 四角金线
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    inset, arm = 18, 28
    for (cx, cy, sx, sy) in [(PX0 + inset, PY0 + inset, 1, 1), (PX1 - inset, PY0 + inset, -1, 1),
                              (PX0 + inset, PY1 - inset, 1, -1), (PX1 - inset, PY1 - inset, -1, -1)]:
        d.line([(cx * S, (cy + sy * arm) * S), (cx * S, cy * S), ((cx + sx * arm) * S, cy * S)],
               fill=(255, 214, 156, 150), width=int(1.8 * S), joint="curve")
        dd = 2.2
        d.polygon([(cx * S, (cy - dd) * S), ((cx + dd) * S, cy * S), (cx * S, (cy + dd) * S), ((cx - dd) * S, cy * S)],
                  fill=(255, 226, 170, 210))
    canvas.alpha_composite(lay)


def hex_points(cx, cy, hw, hh, slant):
    return [(cx - hw + slant, cy - hh), (cx + hw - slant, cy - hh), (cx + hw, cy),
            (cx + hw - slant, cy + hh), (cx - hw + slant, cy + hh), (cx - hw, cy)]


def title_plaque(canvas, cx, cy, text="带入积分"):
    hw, hh, slant = 178, 42, 24
    pts = [(x * S, y * S) for x, y in hex_points(cx, cy, hw, hh, slant)]
    # 外红光
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.line(pts + [pts[0]], fill=(255, 52, 64, 125), width=int(3.0 * S), joint="curve")
    gl = gl.filter(ImageFilter.GaussianBlur(8 * S))
    canvas.alpha_composite(gl)
    glow_layer(canvas, cx, cy, 210, (214, 36, 48), 30)
    # 外框（金属渐变）：先画金边六边形，再叠内层暗红玻璃
    m = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    gold = P.vgrad((CW, CH), [(0, (255, 252, 234)), (0.35, (255, 224, 156)), (0.68, (214, 138, 76)), (1, (132, 60, 34))])
    layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); layer.paste(gold, (0, 0), m)
    canvas.alpha_composite(layer)
    # 内层玻璃
    in_pts = [(x * S, y * S) for x, y in hex_points(cx, cy, hw - 3.2, hh - 3.2, slant - 1.2)]
    im = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(im).polygon(in_pts, fill=255)
    glass = P.vgrad((CW, CH), [(0, (86, 30, 36, 252)), (0.42, (52, 20, 28, 252)), (1, (28, 13, 19, 254))])
    il = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); il.paste(glass, (0, 0), im)
    canvas.alpha_composite(il)
    # 顶部内高光
    hl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
    hd.line([((cx - hw + slant + 12) * S, (cy - hh + 5) * S), ((cx + hw - slant - 12) * S, (cy - hh + 5) * S)],
            fill=(255, 224, 204, 86), width=int(1.2 * S))
    canvas.alpha_composite(hl)
    # 标题字
    draw_text(canvas, (cx, cy + 1), text, 45, (255, 228, 178), anchor="mm", stroke=1.0, stroke_fill=(255, 228, 178),
              shadow=((0, 3), (60, 8, 12, 225)))
    draw_text(canvas, (cx, cy), text, 44, None, anchor="mm",
              grad=[(0, (255, 255, 244)), (0.42, (255, 234, 184)), (1, (238, 170, 92))],
              shadow=((0, 2.2), (54, 8, 12, 190)))
    # 两端小金钻
    for sxx in (-1, 1):
        diamond(canvas, cx + sxx * (hw - 6), cy, 3.4, (255, 238, 196, 240), outline=(255, 252, 236, 220))


def amount_display(canvas, amount="50"):
    # 本次带入 caption + 两侧装饰线
    cx = 375
    draw_text(canvas, (cx, 496), "本次带入", 26, (250, 230, 216), anchor="mm", shadow=((0, 2), (34, 6, 10, 190)))
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for x0, x1 in [(226, 298), (452, 524)]:
        for i in range(8):
            t0 = i / 8.0; t1 = (i + 1) / 8.0
            xa = x0 + (x1 - x0) * t0; xb = x0 + (x1 - x0) * t1
            al = int(18 + 100 * t0) if x0 == 226 else int(118 - 100 * t0)
            d.line([(xa * S, 497 * S), (xb * S, 497 * S)], fill=(255, 196, 150, al), width=int(1.3 * S))
    canvas.alpha_composite(lay)
    diamond(canvas, 216, 497, 3.0, (255, 200, 150, 210), outline=(255, 246, 228, 170))
    diamond(canvas, 534, 497, 3.0, (255, 200, 150, 210), outline=(255, 246, 228, 170))

    # 金额凹槽
    glow_layer(canvas, 375, 596, 230, (255, 178, 92), 24)
    panel(canvas, (94, 524, 656, 660), 22,
          [(0, (10, 6, 10, 240)), (0.45, (20, 10, 15, 240)), (1, (32, 15, 21, 242))],
          border_stops=[(0, (255, 206, 150, 190)), (0.5, (206, 100, 80, 170)), (1, (112, 38, 42, 160))], bw=1.8,
          top_hi=False, outer_glow=((255, 62, 70), 60, 4, 0))
    # 凹槽内顶部暗影 + 底部细亮
    sh = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.line([(116 * S, 530 * S), (634 * S, 530 * S)], fill=(0, 0, 0, 120), width=int(2.0 * S))
    sd.line([(116 * S, 654 * S), (634 * S, 654 * S)], fill=(255, 214, 170, 34), width=int(1.0 * S))
    canvas.alpha_composite(sh)
    # 大数字
    glow_layer(canvas, 375, 595, 160, (255, 176, 86), 42)
    draw_text(canvas, (375, 598), amount, 108, (255, 226, 170), anchor="mm", stroke=1.2, stroke_fill=(255, 226, 170),
              shadow=((0, 4), (42, 6, 10, 235)))
    draw_text(canvas, (375, 596), amount, 106, None, anchor="mm", grad=GOLD_GRAD,
              shadow=((0, 3), (32, 4, 8, 210)))


def slider_block(canvas, value=50, maxstr="49,324"):
    # 轨道
    panel(canvas, (118, 701, 632, 719), 9,
          [(0, (18, 9, 13, 255)), (0.5, (34, 16, 22, 255)), (1, (46, 22, 28, 255))],
          border_stops=[(0, (255, 176, 150, 80)), (1, (90, 32, 36, 110))], bw=1.2, top_hi=False)
    # 左端一点点金色已选进度（最低档也显得是活控件）
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((118 * S, 705 * S, 132 * S, 715 * S), int(5 * S), fill=(255, 208, 136, 220))
    canvas.alpha_composite(lay)
    # 手柄：香槟金球 + 星芒
    hx, hy, r = 118, 710, 20
    glow_layer(canvas, hx, hy, 44, (255, 184, 96), 78)
    panel(canvas, (hx - r, hy - r, hx + r, hy + r), r,
          [(0, (255, 252, 234, 255)), (0.42, (255, 224, 154, 255)), (1, (196, 122, 64, 255))],
          border_stops=[(0, (255, 254, 240)), (0.55, (255, 226, 168)), (1, (126, 62, 30))], bw=2.0,
          top_hi=False, outer_glow=((255, 178, 88), 105, 4, 0))
    tx = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); td = ImageDraw.Draw(tx)
    td.ellipse(((hx - r + 4.5) * S, (hy - r + 4.5) * S, (hx + r - 4.5) * S, (hy + r - 4.5) * S),
               outline=(255, 252, 236, 110), width=int(1.1 * S))
    canvas.alpha_composite(tx)
    star4(canvas, hx, hy, 7.2, (255, 250, 228), core=(255, 255, 255), alpha=235)
    # 最高/最低
    y = 754
    # 左：最低 50
    draw_text(canvas, (94, y), "最低", 22, (204, 170, 156), anchor="lm", shadow=((0, 1.5), (26, 6, 10, 170)))
    draw_text(canvas, (146, y - 1), str(value), 24, None, anchor="lm", grad=GOLD_GRAD,
              shadow=((0, 1.5), (42, 6, 10, 180)))
    # 右：最高 49,324
    draw_text(canvas, (656, y), maxstr, 25, None, anchor="rm", grad=GOLD_GRAD,
              shadow=((0, 1.5), (42, 6, 10, 180)))
    mw = f(25).getlength(maxstr) / S
    draw_text(canvas, (656 - mw - 12, y), "最高", 22, (204, 170, 156), anchor="rm", shadow=((0, 1.5), (26, 6, 10, 170)))


def balance_card(canvas, already="0", balance="49,324"):
    x0, y0, x1, y1 = 92, 786, 658, 946
    panel(canvas, (x0, y0, x1, y1), 20,
          [(0, (50, 23, 30, 236)), (0.5, (28, 15, 21, 238)), (1, (16, 10, 14, 242))],
          border_stops=[(0, (255, 200, 174, 232)), (0.46, (232, 100, 92, 196)), (1, (116, 24, 34, 185))], bw=1.8,
          outer_glow=((255, 58, 68), 55, 4, 0))
    clipped_glow(canvas, (x0, y0, x1, y1), 20, 375, y0 + 4, 230, (214, 38, 50), 26)
    # 行 1
    y1c = 825
    diamond(canvas, 111, y1c, 3.6, (255, 222, 160, 235), outline=(255, 250, 232, 190))
    draw_text(canvas, (128, y1c), "带入积分", 26, (250, 228, 214), anchor="lm", shadow=((0, 1.5), (28, 6, 10, 180)))
    draw_text(canvas, (636, y1c - 1), already, 33, None, anchor="rm", grad=GOLD_GRAD,
              shadow=((0, 2), (42, 6, 10, 190)))
    # 分隔线
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i in range(18):
        t0 = i / 18.0; t1 = (i + 1) / 18.0
        xa = 114 + (636 - 114) * t0; xb = 114 + (636 - 114) * t1
        d.line([(xa * S, 866 * S), (xb * S, 866 * S)], fill=(255, 194, 150, int(72 * (0.35 + 0.65 * math.sin(t0 * math.pi)))),
               width=int(1.2 * S))
    canvas.alpha_composite(lay)
    # 行 2
    y2c = 907
    diamond(canvas, 111, y2c, 3.6, (150, 226, 248, 235), outline=(248, 254, 255, 190))
    draw_text(canvas, (128, y2c), "背包积分", 26, (250, 228, 214), anchor="lm", shadow=((0, 1.5), (28, 6, 10, 180)))
    draw_text(canvas, (636, y2c - 1), balance, 33, None, anchor="rm", grad=GOLD_GRAD,
              shadow=((0, 2), (42, 6, 10, 190)))


def build():
    canvas = P.load_bg()
    buyin_panel_base(canvas)
    title_plaque(canvas, 375, 396, "带入积分")
    close_button(canvas, 656, 468, 31)
    amount_display(canvas, "50")
    slider_block(canvas, 50, "49,324")
    balance_card(canvas, "0", "49,324")
    draw_text(canvas, (375, 988), "拖动滑杆选择带入积分", 22, (172, 138, 126), anchor="mm",
              shadow=((0, 1.5), (22, 4, 8, 170)))
    button_secondary(canvas, (72, 1028, 364, 1092), "取消", None)
    button_primary(canvas, (386, 1028, 678, 1092), "确认带入")
    canvas.resize((W, H), Image.LANCZOS).convert("RGB").save(OUT1)
    print("wrote", OUT1)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    build()
