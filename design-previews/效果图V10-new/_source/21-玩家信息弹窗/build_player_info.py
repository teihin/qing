# -*- coding: utf-8 -*-
"""玩家信息弹窗 V10 美术效果图（750×1624）。
沿用 V10 黑红玻璃 + 香槟金霓虹语言，输出：
  01-玩家信息-实机效果.png（默认：统计遮罩 ** 状态）
  02-玩家信息-解锁状态.png（扣钻后显示 6 项数据）
仅出效果图，不改 prefab/脚本。
"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np

ROOT = "/Volumes/SSD/qing"
SRC10 = os.path.join(ROOT, "design-previews/效果图V10-new/_source/10-牌局结算")
sys.path.insert(0, SRC10)
import build_review as R
import build_settlement as B

S = B.S
W, H = B.W, B.H
CW, CH = B.CW, B.CH
f = B.f
panel = B.panel
glow_layer = B.glow_layer
draw_text = B.draw_text
vgrad = B.vgrad
rgrad = B.rgrad
diamond = B.diamond
star4 = B.star4
glow_text = R.glow_text

OUT_DIR = os.path.join(ROOT, "design-previews/效果图V10-new/21-玩家信息弹窗")
BG_FILE = os.path.join(ROOT, "assets/V10/10-牌局结算/settle/settle_bg.png")
AVATAR = os.path.join(ROOT, "assets/resources/avatars/头像01.png")
V7 = os.path.join(ROOT, "assets/V7")
OUT1 = os.path.join(OUT_DIR, "01-玩家信息-实机效果.png")
OUT2 = os.path.join(OUT_DIR, "02-玩家信息-解锁状态.png")

GOLD_GRAD = [(0, (255, 252, 232)), (0.45, (255, 222, 148)), (1, (234, 162, 84))]
CREAM = (255, 238, 220)
WARM = (242, 214, 204)
DIMTXT = (186, 150, 138)

# 弹窗布局
PX0, PY0, PX1, PY1 = 36, 214, 714, 1354
PW, PH = PX1 - PX0, PY1 - PY0


def load_bg():
    bg = Image.open(BG_FILE).convert("RGB").resize((CW, CH), Image.LANCZOS).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (CW, CH), (8, 3, 6, 96)))
    # 四周暗角
    yy, xx = np.mgrid[0:CH, 0:CW]
    d = np.sqrt(((xx - CW / 2) / (CW * 0.62)) ** 2 + ((yy - CH / 2) / (CH * 0.62)) ** 2)
    a = (np.clip(d - 0.35, 0, 1) ** 1.7 * 150).astype(np.uint8)
    arr = np.zeros((CH, CW, 4), dtype=np.uint8); arr[..., 3] = a
    bg.alpha_composite(Image.fromarray(arr, "RGBA"))
    glow_layer(bg, 375, 300, 430, (220, 28, 46), 52)
    glow_layer(bg, 375, 1380, 420, (210, 24, 42), 46)
    return bg


def clipped_glow(canvas, box, radius, cx, cy, r, color, alpha):
    x0, y0, x1, y1 = [int(v * S) for v in box]
    w, h = x1 - x0, y1 - y0
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), int(radius * S), fill=255)
    yy, xx = np.mgrid[0:h, 0:w]
    lx = (cx * S - x0); ly = (cy * S - y0); R = r * S
    d = np.sqrt((xx - lx) ** 2 + (yy - ly) ** 2) / R
    a = (np.clip(1 - d, 0, 1) ** 2.0 * alpha).astype(np.uint8)
    ma = np.array(m).astype(np.float32) / 255.0
    a = (a.astype(np.float32) * ma).astype(np.uint8)
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., 0] = color[0]; arr[..., 1] = color[1]; arr[..., 2] = color[2]; arr[..., 3] = a
    canvas.alpha_composite(Image.fromarray(arr, "RGBA"), (x0, y0))


def modal_base(canvas):
    # 外层红色霓虹光 + 金色柔光
    panel(canvas, (PX0, PY0, PX1, PY1), 34,
          [(0, (40, 16, 22, 248)), (0.28, (25, 12, 18, 248)), (0.68, (16, 9, 14, 250)), (1, (9, 6, 10, 252))],
          border_stops=[(0, (255, 245, 214)), (0.28, (246, 196, 124)), (0.62, (214, 92, 64)), (1, (122, 22, 30))],
          bw=2.6, outer_glow=((255, 46, 60), 120, 8, 0))
    # 金色细柔光
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(((PX0 + 10) * S, (PY0 + 10) * S, (PX1 - 10) * S, (PY1 - 10) * S), int(24 * S),
                         outline=(255, 204, 140, 42), width=int(1.2 * S))
    canvas.alpha_composite(gl)
    # 内部顶部酒红柔光 / 底部微红
    clipped_glow(canvas, (PX0, PY0, PX1, PY1), 34, 375, 236, 320, (206, 30, 48), 70)
    clipped_glow(canvas, (PX0, PY0, PX1, PY1), 34, 375, 1330, 360, (170, 20, 36), 40)
    # 四角金线装饰
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    gcol = (255, 214, 156, 150)
    inset, arm = 18, 30
    for (cx, cy, sx, sy) in [(PX0 + inset, PY0 + inset, 1, 1), (PX1 - inset, PY0 + inset, -1, 1),
                              (PX0 + inset, PY1 - inset, 1, -1), (PX1 - inset, PY1 - inset, -1, -1)]:
        d.line([((cx) * S, (cy + sy * arm) * S), (cx * S, cy * S), ((cx + sx * arm) * S, cy * S)],
               fill=gcol, width=int(1.8 * S), joint="curve")
        dd = 2.2
        d.polygon([((cx) * S, (cy - dd) * S), ((cx + dd) * S, cy * S), (cx * S, (cy + dd) * S), ((cx - dd) * S, cy * S)],
                  fill=(255, 226, 170, 210))
    canvas.alpha_composite(lay)


def close_button(canvas, cx=656, cy=282, r=32):
    glow_layer(canvas, cx, cy, r + 26, (255, 56, 68), 62)
    panel(canvas, (cx - r, cy - r, cx + r, cy + r), r,
          [(0, (44, 18, 24, 246)), (1, (11, 7, 11, 248))],
          border_stops=[(0, (255, 186, 168)), (0.45, (236, 62, 72)), (1, (126, 16, 26))], bw=2.2,
          outer_glow=((255, 52, 64), 105, 4, 0))
    l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
    dd = 9.5
    d.line([((cx - dd) * S, (cy - dd) * S), ((cx + dd) * S, (cy + dd) * S)], fill=(255, 246, 242, 255), width=int(3.6 * S))
    d.line([((cx + dd) * S, (cy - dd) * S), ((cx - dd) * S, (cy + dd) * S)], fill=(255, 246, 242, 255), width=int(3.6 * S))
    for px, py in [(cx - dd, cy - dd), (cx + dd, cy + dd), (cx + dd, cy - dd), (cx - dd, cy + dd)]:
        d.ellipse(((px - 1.9) * S, (py - 1.9) * S, (px + 1.9) * S, (py + 1.9) * S), fill=(255, 246, 242, 255))
    canvas.alpha_composite(l.filter(ImageFilter.GaussianBlur(0.25 * S)))


def title_block(canvas, title="玩家信息"):
    glow_layer(canvas, 375, 282, 210, (255, 60, 70), 32)
    # 轻微加粗字重（同色描边垫底）+ 明亮香槟金渐变
    draw_text(canvas, (375, 279), title, 55, (255, 228, 178), anchor="mm", stroke=1.1, stroke_fill=(255, 228, 178),
              shadow=((0, 3), (84, 10, 16, 230)))
    draw_text(canvas, (375, 278), title, 54, None, anchor="mm",
              grad=[(0, (255, 255, 244)), (0.42, (255, 234, 184)), (1, (238, 170, 92))],
              shadow=((0, 2.5), (74, 10, 14, 190)))
    # 标题下装饰分隔：线—小菱形—大菱形—小菱形—线
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for x0, x1 in [(120, 344), (406, 630)]:
        for i in range(12):
            t0 = i / 12.0; t1 = (i + 1) / 12.0
            xa = x0 + (x1 - x0) * t0; xb = x0 + (x1 - x0) * t1
            if x0 == 120:
                al = int(20 + 110 * t0)
            else:
                al = int(130 - 110 * t0)
            d.line([(xa * S, 326 * S), (xb * S, 326 * S)], fill=(255, 200, 152, al), width=int(1.5 * S))
    canvas.alpha_composite(lay)
    diamond(canvas, 375, 326, 6.0, (255, 222, 150, 255), outline=(255, 252, 236, 220))
    diamond(canvas, 355, 326, 3.4, (255, 126, 120, 240), outline=(255, 244, 224, 170))
    diamond(canvas, 395, 326, 3.4, (120, 214, 244, 235), outline=(255, 244, 224, 170))


def ring_gradient(canvas, cx, cy, r_out, r_in):
    """竖向香槟金渐变头像环。"""
    w = int(r_out * 2 + 4); h = w
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.sqrt((xx - w / 2) ** 2 + (yy - h / 2) ** 2)
    m = ((dist <= r_out * S) & (dist >= r_in * S)).astype(np.uint8) * 255
    mask = Image.fromarray(m, "L")
    stops = [(0, (255, 253, 236)), (0.32, (255, 222, 148)), (0.68, (196, 120, 64)), (1, (120, 52, 34))]
    grad = vgrad((w, h), stops)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0)); layer.paste(grad, (0, 0), mask)
    canvas.alpha_composite(layer, (int(cx * S - w / 2), int(cy * S - h / 2)))


def avatar_block(canvas, cx, cy, r=70):
    # 外圈柔光
    glow_layer(canvas, cx, cy, r + 36, (214, 48, 54), 70)
    glow_layer(canvas, cx, cy, r + 22, (255, 176, 104), 42)
    # 外暗环底
    panel(canvas, (cx - r - 9, cy - r - 9, cx + r + 9, cy + r + 9), r + 9,
          [(0, (30, 14, 18, 255)), (1, (12, 8, 11, 255))], border=None, border_stops=None, bw=0)
    ring_gradient(canvas, cx, cy, r + 8.5, r + 3.5)
    # 头像圆裁切
    av = Image.open(AVATAR).convert("RGBA")
    side = int(r * 2 * S)
    av = av.resize((side, side), Image.LANCZOS)
    mask = Image.new("L", (side, side), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, side - 1, side - 1), fill=255)
    canvas.paste(av, (int(cx * S - side / 2), int(cy * S - side / 2)), mask)
    # 内圈暗描边
    ir = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(ir)
    d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), outline=(44, 12, 16, 180), width=int(1.6 * S))
    d.ellipse(((cx - r + 2) * S, (cy - r + 2) * S, (cx + r - 2) * S, (cy + r - 2) * S), outline=(255, 236, 204, 70), width=int(1.0 * S))
    canvas.alpha_composite(ir)
    # 星芒点缀
    star4(canvas, cx - 54, cy - 54, 10, (255, 244, 214), core=(255, 255, 255), alpha=235)
    star4(canvas, cx + 60, cy - 30, 5, (255, 220, 160), core=(255, 252, 236), alpha=190)


def copy_icon(canvas, x, y, sz=18, col=(255, 222, 174, 235)):
    l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
    w = int(1.55 * S)
    # 两张错位叠放的小卡片（前卡遮住后卡，经典复制图标）
    d.rounded_rectangle(((x - 1.0) * S, (y - 8.5) * S, (x + 8.0) * S, (y + 3.0) * S),
                        int(2.4 * S), outline=col, width=w)
    d.rounded_rectangle(((x - 8.0) * S, (y - 3.0) * S, (x + 1.0) * S, (y + 8.5) * S),
                        int(2.4 * S), fill=(30, 14, 18, 255), outline=col, width=w)
    canvas.alpha_composite(l)


def toggle_on(canvas, cx, cy, w=66, h=36):
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - h / 2, cy + h / 2
    glow_layer(canvas, cx, cy, 48, (255, 176, 90), 55)
    panel(canvas, (x0, y0, x1, y1), h / 2,
          [(0, (255, 246, 212, 245)), (0.45, (255, 215, 140, 245)), (1, (214, 142, 68, 245))],
          border_stops=[(0, (255, 252, 234)), (1, (176, 98, 44))], bw=1.8,
          outer_glow=((255, 180, 96), 85, 3, 0))
    kx = x1 - h / 2 + 2
    # 旋钮
    panel(canvas, (kx - 14, cy - 14, kx + 14, cy + 14), 14,
          [(0, (255, 255, 252, 255)), (1, (255, 232, 202, 255))], border=None, border_stops=None, bw=0)
    sh = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    d.ellipse(((kx - 14) * S, (cy - 12) * S, (kx + 14) * S, (cy + 16) * S), outline=(90, 36, 18, 70), width=int(1.6 * S))
    canvas.alpha_composite(sh)


def mic_icon(canvas, cx, cy, col_grad=None):
    # 线性渐变麦克风
    l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
    g = (255, 214, 150, 255) if col_grad is None else col_grad
    d.rounded_rectangle(((cx - 5.5) * S, (cy - 15) * S, (cx + 5.5) * S, (cy + 3) * S), int(5.5 * S), fill=g)
    d.arc(((cx - 10) * S, (cy - 7) * S, (cx + 10) * S, (cy + 8) * S), start=0, end=180, fill=g, width=int(2.4 * S))
    d.line([(cx * S, (cy + 8) * S), (cx * S, (cy + 13) * S)], fill=g, width=int(2.4 * S))
    d.line([((cx - 6) * S, (cy + 13) * S), ((cx + 6) * S, (cy + 13) * S)], fill=g, width=int(2.4 * S))
    canvas.alpha_composite(l)
    # 高光
    hl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); dh = ImageDraw.Draw(hl)
    dh.rounded_rectangle(((cx - 2.8) * S, (cy - 13) * S, (cx - 0.8) * S, (cy - 1) * S), int(1 * S), fill=(255, 252, 236, 140))
    canvas.alpha_composite(hl)


def button_secondary(canvas, box, label, icon=None):
    x0, y0, x1, y1 = box
    glow_layer(canvas, (x0 + x1) / 2, (y0 + y1) / 2, 170, (206, 36, 48), 42)
    panel(canvas, box, (y1 - y0) / 2,
          [(0, (72, 30, 36, 246)), (0.45, (42, 19, 26, 248)), (1, (24, 12, 18, 250))],
          border_stops=[(0, (255, 226, 178)), (0.48, (226, 134, 88)), (1, (132, 42, 40))], bw=2.2,
          outer_glow=((255, 62, 68), 85, 4, 0))
    tw = f(28).getlength(label) / S
    icon_w = 30 if icon else 0
    total = tw + icon_w
    sx = (x0 + x1) / 2 - total / 2
    if icon == "mic":
        mic_icon(canvas, sx + 11, (y0 + y1) / 2 + 1)
    draw_text(canvas, ((x0 + x1) / 2 + (icon_w / 2), (y0 + y1) / 2 - 1), label, 28, None, anchor="mm",
              grad=[(0, (255, 250, 236)), (1, (255, 214, 178))], shadow=((0, 2), (60, 8, 12, 190)))


def button_primary(canvas, box, label):
    x0, y0, x1, y1 = box
    glow_layer(canvas, (x0 + x1) / 2, (y0 + y1) / 2, 190, (255, 182, 90), 60)
    panel(canvas, box, (y1 - y0) / 2,
          [(0, (255, 248, 222, 255)), (0.38, (255, 222, 154, 255)), (0.78, (240, 178, 98, 255)), (1, (204, 126, 58, 255))],
          border_stops=[(0, (255, 253, 238)), (0.5, (255, 228, 168)), (1, (150, 78, 34))], bw=2.2,
          outer_glow=((255, 172, 86), 115, 6, 0))
    # 内高光
    l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
    d.rounded_rectangle(((x0 + 14) * S, (y0 + 5) * S, (x1 - 14) * S, (y1 - 5) * S), int((y1 - y0) / 2 - 6) * S,
                        outline=(255, 255, 244, 80), width=int(1.2 * S))
    canvas.alpha_composite(l)
    draw_text(canvas, ((x0 + x1) / 2, (y0 + y1) / 2 - 1), label, 29, (92, 32, 20, 255), anchor="mm",
              stroke=0, shadow=((0, 1.5), (255, 246, 220, 160)))


def stat_tile(canvas, box, label, value, unlocked=False):
    x0, y0, x1, y1 = box
    panel(canvas, box, 16,
          [(0, (64, 30, 38, 238)), (0.5, (40, 20, 27, 238)), (1, (25, 14, 19, 242))],
          border_stops=[(0, (255, 220, 190, 210)), (0.5, (236, 140, 120, 170)), (1, (130, 54, 58, 160))], bw=1.5,
          outer_glow=((180, 32, 44), 40, 2, 0))
    # 顶部内高光
    l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
    d.line([((x0 + 18) * S, (y0 + 3) * S), ((x1 - 18) * S, (y0 + 3) * S)], fill=(255, 226, 206, 44), width=int(1.0 * S))
    canvas.alpha_composite(l)
    cx = (x0 + x1) / 2
    draw_text(canvas, (cx, y0 + 29), label, 22, WARM, anchor="mm", shadow=((0, 1.5), (28, 6, 10, 180)))
    if unlocked:
        draw_text(canvas, (cx, y0 + 69), value, 29, None, anchor="mm",
                  grad=GOLD_GRAD, shadow=((0, 2), (70, 10, 14, 200)))
    else:
        # 锁定态：两枚香槟金四角星（替代细小的 **，在暗底上更清晰统一）
        for dx, rr, al in [(-11.0, 8.2, 245), (11.0, 8.2, 245)]:
            glow_layer(canvas, cx + dx, y0 + 67, 30, (255, 182, 90), 40)
            star4(canvas, cx + dx, y0 + 67, rr, (255, 226, 160), core=(255, 255, 246), alpha=al)


def rich_center(canvas, cx, cy, segs, size):
    """segs: [(text, color or grad)]，整体居中绘制。"""
    font = f(size)
    widths = [font.getlength(t) / S for t, _ in segs]
    total = sum(widths)
    x = cx - total / 2
    for (t, col), w in zip(segs, widths):
        if isinstance(col, list):
            draw_text(canvas, (x + w / 2, cy), t, size, None, anchor="mm", grad=col,
                      shadow=((0, 1.5), (34, 6, 10, 180)))
        else:
            draw_text(canvas, (x + w / 2, cy), t, size, col, anchor="mm", shadow=((0, 1.5), (34, 6, 10, 180)))
        x += w


def stats_panel(canvas, y0=628, unlocked=False):
    x0, x1 = 64, 686
    y1 = y0 + 326
    panel(canvas, (x0, y0, x1, y1), 24,
          [(0, (42, 20, 27, 232)), (0.5, (24, 13, 19, 234)), (1, (14, 9, 13, 236))],
          border_stops=[(0, (255, 196, 170, 235)), (0.46, (230, 96, 90, 205)), (1, (116, 24, 34, 195))], bw=2.0,
          outer_glow=((255, 54, 64), 60, 4, 0))
    clipped_glow(canvas, (x0, y0, x1, y1), 24, 375, y0 + 6, 250, (214, 38, 50), 34)
    tiles_row1 = ["总手数", "总胜率", "摊牌率"]
    tiles_row2 = ["胜利", "平局", "失败"]
    vals_u = ["128", "62%", "18%", "79", "12", "37"]
    k = 0
    for r, labels in enumerate([tiles_row1, tiles_row2]):
        ty = y0 + 18 + r * 114
        for c, lab in enumerate(labels):
            tx = 82 + c * 200
            stat_tile(canvas, (tx, ty, tx + 186, ty + 102), lab, vals_u[k] if unlocked else "**", unlocked=unlocked)
            k += 1
    # 解锁按钮
    bx0, bx1 = 195, 555
    by0, by1 = y0 + 258, y0 + 310
    if unlocked:
        panel(canvas, (bx0, by0, bx1, by1), 26,
              [(0, (52, 32, 26, 220)), (1, (24, 16, 14, 225))],
              border_stops=[(0, (255, 226, 170, 175)), (1, (150, 94, 48, 150))], bw=1.6)
        cx = (bx0 + bx1) / 2
        # 小勾
        l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
        d.line([((cx - 52) * S, (by0 + 27) * S), ((cx - 44) * S, (by0 + 35) * S), ((cx - 30) * S, (by0 + 18) * S)],
               fill=(255, 224, 160, 235), width=int(2.8 * S), joint="curve")
        canvas.alpha_composite(l)
        draw_text(canvas, (cx + 12, (by0 + by1) / 2 - 1), "已解锁", 25, None, anchor="mm",
                  grad=[(0, (255, 238, 204)), (1, (216, 156, 96))], shadow=((0, 1.5), (30, 8, 8, 180)))
    else:
        glow_layer(canvas, 375, (by0 + by1) / 2, 190, (214, 42, 52), 36)
        panel(canvas, (bx0, by0, bx1, by1), 26,
              [(0, (74, 32, 38, 244)), (0.5, (44, 20, 27, 246)), (1, (26, 13, 19, 248))],
              border_stops=[(0, (255, 232, 190)), (0.5, (238, 158, 96)), (1, (146, 54, 42))], bw=2.0,
              outer_glow=((255, 64, 70), 85, 4, 0))
        l = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(l)
        d.rounded_rectangle(((bx0 + 12) * S, (by0 + 4) * S, (bx1 - 12) * S, (by1 - 4) * S), int(22 * S),
                            outline=(255, 206, 150, 38), width=int(1.0 * S))
        canvas.alpha_composite(l)
        # 小钻石图标 + 富文本
        segs = [("查看（扣除 ", (255, 240, 224)), ("10", GOLD_GRAD), (" 钻石）", (255, 240, 224))]
        font = f(24); total = sum(font.getlength(t) / S for t, _ in segs)
        gx = 375 - total / 2 - 15
        diamond(canvas, gx, (by0 + by1) / 2, 6.5, (140, 224, 248, 250), outline=(244, 252, 255, 220))
        diamond(canvas, gx, (by0 + by1) / 2, 3.2, (255, 252, 236, 200))
        rich_center(canvas, 375 + 5, (by0 + by1) / 2 - 1, segs, 24)
    return y1


def gift_card(canvas, box, icon_name, price, hot=False):
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2
    if hot:
        glow_layer(canvas, cx, (y0 + y1) / 2, 140, (255, 178, 92), 62)
    if hot:
        panel(canvas, box, 16,
              [(0, (70, 34, 38, 242)), (0.48, (42, 21, 27, 242)), (1, (25, 14, 19, 244))],
              border_stops=[(0, (255, 252, 232, 245)), (0.5, (255, 212, 138, 230)), (1, (212, 138, 68, 220))], bw=2.2,
              outer_glow=((255, 176, 88), 90, 5, 0))
        star4(canvas, x1 - 17, y0 + 17, 5.2, (255, 240, 196), core=(255, 255, 255), alpha=220)
    else:
        panel(canvas, box, 16,
              [(0, (54, 26, 34, 236)), (0.48, (34, 17, 24, 238)), (1, (20, 12, 17, 242))],
              border_stops=[(0, (255, 226, 196, 210)), (0.5, (232, 132, 112, 165)), (1, (118, 46, 52, 155))], bw=1.6,
              outer_glow=((255, 62, 70), 42, 3, 0))
    # 图标底部柔光
    glow_layer(canvas, cx, y0 + 66, 66, (230, 54, 58) if not hot else (255, 170, 86), 36)
    # 图标
    ip = os.path.join(V7, "player_info_v8_icon_%s.png" % icon_name)
    icon = Image.open(ip).convert("RGBA")
    box_w, box_h = 104, 86
    ratio = min(box_w / icon.width, box_h / icon.height)
    nw, nh = max(1, int(icon.width * ratio)), max(1, int(icon.height * ratio))
    icon = icon.resize((nw * S, nh * S), Image.LANCZOS)
    ox = int(cx * S - icon.width / 2); oy = int((y0 + 64) * S - icon.height / 2)
    # 轻微投影
    sh = Image.new("RGBA", (icon.width, icon.height), (0, 0, 0, 0)); sh.paste((0, 0, 0, 120), (0, 0), icon.split()[-1])
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.2 * S)), (ox + int(1 * S), oy + int(3 * S)))
    canvas.alpha_composite(icon, (ox, oy))
    # 价格行：小钻石 + 数字
    py = y1 - 27
    price_str = str(price)
    tw = f(23).getlength(price_str) / S
    total = 16 + 5 + tw
    sx = cx - total / 2
    diamond(canvas, sx + 7, py, 6.2, (150, 226, 248, 250), outline=(248, 254, 255, 220))
    diamond(canvas, sx + 7, py, 2.8, (255, 252, 238, 205))
    draw_text(canvas, (sx + 16 + 5 + tw / 2, py - 1), price_str, 25 if hot else 24, None, anchor="mm",
              grad=GOLD_GRAD if not hot else [(0, (255, 255, 248)), (0.5, (255, 238, 172)), (1, (255, 192, 96))],
              shadow=((0, 1.5), (28, 6, 8, 190)))


def build(unlocked, out_path):
    canvas = load_bg()
    modal_base(canvas)
    title_block(canvas)
    close_button(canvas)

    # 头像 + 资料
    avatar_block(canvas, 132, 436, 70)
    ix, iy = 226, 378
    id_text = "ID: 981050"
    draw_text(canvas, (ix, iy), id_text, 21, (216, 190, 178), anchor="lm", shadow=((0, 1.5), (26, 6, 10, 170)))
    iw = f(21).getlength(id_text) / S
    copy_icon(canvas, ix + iw + 18, iy - 1, 17)
    draw_text(canvas, (ix, 424), "帝王洁具张军", 38, None, anchor="lm",
              grad=[(0, (255, 252, 244)), (0.55, (255, 234, 206)), (1, (255, 206, 154))],
              shadow=((0, 2.5), (54, 8, 12, 210)))
    # 语音聊天
    vx = 590
    draw_text(canvas, (vx, 424), "语音聊天", 21, WARM, anchor="rm", shadow=((0, 1.5), (26, 6, 10, 170)))
    toggle_on(canvas, 640, 424)

    # 双按钮
    button_secondary(canvas, (64, 544, 356, 608), "语音回放", icon="mic")
    button_primary(canvas, (378, 544, 686, 608), "赠送")

    # 统计
    stats_panel(canvas, 628, unlocked=unlocked)

    # 道具 6 格
    gifts = [("chicken", 10), ("fishing", 10), ("nice", 1), ("like", 10), ("bomb", 10), ("poop", 10)]
    for i, (icon, price) in enumerate(gifts):
        r, c = divmod(i, 3)
        gx = 82 + c * 200
        gy = 976 + r * 178
        gift_card(canvas, (gx, gy, gx + 186, gy + 164), icon, price, hot=(price == 1))

    canvas.resize((W, H), Image.LANCZOS).convert("RGB").save(out_path)
    print("wrote", out_path)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    build(False, OUT1)
    build(True, OUT2)
