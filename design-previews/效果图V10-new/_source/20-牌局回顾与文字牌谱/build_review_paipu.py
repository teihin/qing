# -*- coding: utf-8 -*-
"""游戏内「牌局回顾 / 文字牌谱」V10 美术效果图（750×1624）。
沿用 10-牌局结算 V10 的黑红玻璃 + 香槟金霓虹语言，补上游戏内关闭/地九王/翻牌，
并为「文字牌谱」设计三轮分组牌谱表。仅出效果图，不改 prefab/脚本。
"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFilter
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
rich_row = B.rich_row
glow_layer = B.glow_layer
draw_text = B.draw_text
vgrad = B.vgrad
rgrad = B.rgrad
diamond = B.diamond
star4 = B.star4
glow_text = R.glow_text
paste_face = R.paste_face
paste_back = R.paste_back
pagination_button = R.pagination_button

OUT_DIR = os.path.join(ROOT, "design-previews/效果图V10-new/20-牌局回顾与文字牌谱")
BG_FILE = os.path.join(ROOT, "assets/V10/10-牌局结算/settle/settle_bg.png")
AVATARS = os.path.join(ROOT, "assets/resources/avatars")
OUT1 = os.path.join(OUT_DIR, "01-牌局回顾-实机效果.png")
OUT2 = os.path.join(OUT_DIR, "02-文字牌谱-实机效果.png")

GOLD_GRAD = [(0, (255, 252, 232)), (0.45, (255, 220, 142)), (1, (236, 164, 86))]

ROWS = [
    dict(avatar="头像01.png", name="帝王洁具张军", dealer=True, state="开牌",
         points=("8点", "天杠"), hands=[[(2, 10), (2, 8)], [(3, 12), (3, 8)]],
         score="0", bet="下注:48", tone="dealer"),
    dict(avatar="头像12.png", name="补BABA", dealer=False, state="弃牌",
         points=None, hands=None, score="-1", bet="下注:1", tone="discard"),
    dict(avatar="头像11.png", name="花季記憶", dealer=False, state="弃牌",
         points=None, hands=None, score="-1", bet="下注:1", tone="discard"),
    dict(avatar="头像04.png", name="奋斗", dealer=False, state="开牌",
         points=("9点", "地杠"), hands=[[(1, 6), (2, 3)], [(1, 8), (2, 2)]],
         score="+14", bet="下注:48", tone="open"),
]

# 文字牌谱示例数据（回合 -> 决策 -> 操作 -> 剩余）
PAIPU_ROUNDS = [
    ("第一轮", [
        ("帝王洁具张军", "882031", "头像01.png", "跟", "跟 24", "462", False),
        ("补BABA", "119402", "头像12.png", "丢", "丢牌", "158", True),
        ("花季記憶", "733518", "头像11.png", "休", "休牌", "206", False),
        ("奋斗", "590216", "头像04.png", "敲", "敲", "330", False),
        ("帝王洁具张军", "882031", "头像01.png", "大", "大 48", "414", False),
    ]),
    ("第二轮", [
        ("补BABA", "119402", "头像12.png", "跟", "跟 48", "110", False),
        ("花季記憶", "733518", "头像11.png", "跟", "跟 48", "158", False),
        ("奋斗", "590216", "头像04.png", "挨", "挨 96", "234", False),
        ("帝王洁具张军", "882031", "头像01.png", "敲", "敲", "366", False),
    ]),
    ("第三轮", [
        ("帝王洁具张军", "882031", "头像01.png", "大", "大 96", "318", False),
        ("奋斗", "590216", "头像04.png", "大", "大 96", "138", False),
        ("补BABA", "119402", "头像12.png", "丢", "丢牌", "14", True),
        ("帝王洁具张军", "882031", "头像01.png", "跟", "跟 96", "222", False),
    ]),
]

DECISION_STYLE = {
    "跟": dict(base=[(0, (96, 220, 150, 255)), (0.5, (30, 152, 98, 255)), (1, (10, 92, 60, 255))],
              border=[(0, (210, 255, 228)), (1, (42, 140, 90))], glow=((48, 205, 126), 110)),
    "敲": dict(base=[(0, (228, 156, 255, 255)), (0.5, (154, 76, 210, 255)), (1, (86, 32, 130, 255))],
              border=[(0, (252, 224, 255)), (1, (124, 62, 172))], glow=((182, 104, 240), 110)),
    "大": dict(base=[(0, (124, 210, 255, 255)), (0.5, (48, 130, 226, 255)), (1, (22, 68, 150, 255))],
              border=[(0, (218, 246, 255)), (1, (62, 122, 202))], glow=((84, 164, 255), 110)),
    "丢": dict(base=[(0, (190, 176, 168, 250)), (0.5, (122, 106, 102, 250)), (1, (70, 56, 58, 250))],
              border=[(0, (226, 214, 206)), (1, (108, 90, 88))], glow=((120, 96, 96), 55)),
    "休": dict(base=[(0, (154, 194, 255, 255)), (0.5, (72, 112, 212, 255)), (1, (32, 56, 130, 255))],
              border=[(0, (224, 238, 255)), (1, (80, 112, 192))], glow=((90, 130, 235), 95)),
    "挨": dict(base=[(0, (255, 198, 122, 255)), (0.5, (232, 104, 56, 255)), (1, (138, 36, 24, 255))],
              border=[(0, (255, 232, 196)), (1, (176, 66, 34))], glow=((255, 120, 60), 120)),
}


def load_bg():
    bg = Image.open(BG_FILE).convert("RGB").resize((CW, CH), Image.LANCZOS).convert("RGBA")
    # 轻微压暗，让前景信息层次更清晰
    ov = Image.new("RGBA", (CW, CH), (10, 3, 6, 40))
    bg.alpha_composite(ov)
    glow_layer(bg, 375, 90, 360, (230, 30, 48), 70)
    glow_layer(bg, 375, 1500, 360, (230, 30, 48), 55)
    return bg


def top_bar(canvas, title="牌局回顾"):
    # 关闭按钮（X）在左上，沿用 84 圆钮规格
    cx, cy, r = 64, 84, 38
    glow_layer(canvas, cx, cy, 62, (255, 60, 72), 55)
    panel(canvas, (cx - r, cy - r, cx + r, cy + r), r,
          [(0, (40, 16, 22, 240)), (1, (10, 7, 11, 240))],
          border_stops=[(0, (255, 170, 170)), (0.45, (232, 52, 64)), (1, (120, 14, 24))], bw=2.4,
          outer_glow=((255, 50, 62), 120, 4, 0))
    xl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    xd = ImageDraw.Draw(xl)
    d0 = 10.5
    xd.line([((cx - d0) * S, (cy - d0) * S), ((cx + d0) * S, (cy + d0) * S)],
            fill=(255, 246, 242, 255), width=int(4.0 * S))
    xd.line([((cx + d0) * S, (cy - d0) * S), ((cx - d0) * S, (cy + d0) * S)],
            fill=(255, 246, 242, 255), width=int(4.0 * S))
    for px, py in [(cx - d0, cy - d0), (cx + d0, cy + d0), (cx + d0, cy - d0), (cx - d0, cy + d0)]:
        xd.ellipse(((px - 2) * S, (py - 2) * S, (px + 2) * S, (py + 2) * S), fill=(255, 246, 242, 255))
    canvas.alpha_composite(xl.filter(ImageFilter.GaussianBlur(0.35 * S)))

    draw_text(canvas, (112, 80), title, 48, None, anchor="lm",
              grad=[(0, (255, 255, 255)), (0.55, (255, 238, 238)), (1, (255, 186, 186))],
              shadow=((0, 3), (120, 8, 18, 210)))
    acc = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ad = ImageDraw.Draw(acc)
    ad.rounded_rectangle((114 * S, 110 * S, 300 * S, 115 * S), int(2.5 * S), fill=(238, 38, 52, 255))
    acc2 = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ad2 = ImageDraw.Draw(acc2)
    ad2.rounded_rectangle((114 * S, 110 * S, 214 * S, 115 * S), int(2.5 * S), fill=(255, 150, 150, 255))
    canvas.alpha_composite(acc)
    canvas.alpha_composite(acc2)

    # 右上：地九王 模式徽标 + 金线装饰
    deco = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    dd.line([(446 * S, 84 * S), (540 * S, 84 * S)], fill=(255, 190, 160, 105), width=int(1.2 * S))
    canvas.alpha_composite(deco)
    diamond(canvas, 510, 84, 4.6, (246, 204, 128, 235), outline=(255, 250, 236, 170))
    diamond(canvas, 526, 84, 3.8, (255, 98, 106, 235), outline=(255, 250, 236, 170))
    diamond(canvas, 540, 84, 4.6, (140, 226, 250, 225), outline=(255, 250, 236, 170))

    bx0, by0, bx1, by1 = 562, 61, 720, 107
    panel(canvas, (bx0, by0, bx1, by1), 23,
          [(0, (52, 22, 26, 242)), (0.5, (28, 13, 18, 242)), (1, (14, 8, 12, 242))],
          border_stops=[(0, (255, 240, 206)), (0.45, (238, 184, 110)), (1, (156, 92, 40))], bw=2.0,
          outer_glow=((255, 176, 90), 90, 4, 0))
    # 徽标内小菱形宝石
    diamond(canvas, bx0 + 24, 84, 6.2, (255, 206, 118, 255), outline=(255, 250, 232, 200))
    glow_text(canvas, (bx0 + 94, 83), "地九王", 24, GOLD_GRAD, (255, 164, 88), 80, blur=3.5,
              shadow=((0, 1.5), (24, 8, 8, 210)))
    return canvas


def info_bar_review(canvas):
    panel(canvas, (24, 144, 726, 228), 22,
          [(0, (36, 17, 23, 234)), (0.5, (20, 11, 16, 236)), (1, (10, 7, 11, 236))],
          border_stops=[(0, (255, 170, 170)), (0.45, (224, 50, 62)), (1, (108, 14, 24))], bw=2.2,
          outer_glow=((255, 48, 60), 92, 5, 0))
    lg = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lg)
    for x0, y, rgb in [(48, 186, (248, 214, 72)), (168, 186, (255, 78, 86))]:
        ld.rounded_rectangle((x0 * S, (y - 2.5) * S, (x0 + 30) * S, (y + 2.5) * S), int(2.5 * S), fill=rgb + (255,))
        ld.rounded_rectangle(((x0 + 2) * S, (y - 2.2) * S, (x0 + 20) * S, (y - 0.6) * S), int(1 * S),
                             fill=(255, 255, 255, 110))
    canvas.alpha_composite(lg)
    draw_text(canvas, (88, 187), "底牌", 24, (250, 242, 236), anchor="lm")
    draw_text(canvas, (208, 187), "尾飞", 24, (250, 242, 236), anchor="lm")
    div = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(div).line([(280 * S, 160 * S), (280 * S, 212 * S)], fill=(255, 150, 156, 95), width=int(1.3 * S))
    canvas.alpha_composite(div)

    def stat(x, label, value, val_grad, val_glow):
        wl = f(24).getlength(label) / S
        wv = f(32).getlength(value) / S
        total = wl + 10 + wv
        sx = x - total / 2
        draw_text(canvas, (sx, 187), label, 24, (242, 226, 222), anchor="lm")
        glow_text(canvas, (sx + wl + 10 + wv / 2, 186), value, 32, val_grad, val_glow, 85, blur=4,
                  shadow=((0, 1.5), (30, 6, 10, 210)))

    stat(372, "奖池", "0", [(0, (255, 252, 232)), (0.5, (255, 224, 146)), (1, (236, 162, 84))], (255, 170, 90))
    stat(596, "芒果", "12", [(0, (255, 250, 232)), (0.5, (255, 206, 134)), (1, (255, 140, 92))], (255, 120, 80))


def info_bar_paipu(canvas):
    panel(canvas, (24, 144, 726, 228), 22,
          [(0, (36, 17, 23, 234)), (0.5, (20, 11, 16, 236)), (1, (10, 7, 11, 236))],
          border_stops=[(0, (255, 170, 170)), (0.45, (224, 50, 62)), (1, (108, 14, 24))], bw=2.2,
          outer_glow=((255, 48, 60), 92, 5, 0))
    # 左侧：金菱形 + 局数
    diamond(canvas, 52, 186, 7, (255, 208, 122, 255), outline=(255, 250, 232, 200))
    glow_text(canvas, (132, 186), "第 46 局", 30, GOLD_GRAD, (255, 168, 88), 85, blur=4,
              shadow=((0, 1.5), (28, 8, 10, 210)))
    div = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(div).line([(208 * S, 160 * S), (208 * S, 212 * S)], fill=(255, 150, 156, 95), width=int(1.3 * S))
    canvas.alpha_composite(div)
    draw_text(canvas, (228, 187), "文字牌谱", 25, (255, 244, 240), anchor="lm",
              shadow=((0, 2), (16, 5, 8, 190)))
    # 右侧：轮次 / 条数统计
    draw_text(canvas, (700, 187), "3 轮 · 13 条", 23, (248, 216, 202), anchor="rm",
              shadow=((0, 1.5), (16, 5, 8, 190)))


def review_row_y(canvas, y0, row, h=244):
    box = (20, y0, 730, y0 + h)
    cy = y0 + h / 2
    if row["tone"] == "dealer":
        base = [(0, (82, 26, 28, 238)), (0.42, (46, 18, 22, 240)), (1, (18, 10, 14, 242))]
        border = [(0, (255, 224, 178)), (0.34, (248, 112, 84)), (0.72, (180, 44, 48)), (1, (112, 22, 28))]
        left = ((255, 176, 92), 100, 0.08, 0.42, 0.46)
        right = ((255, 52, 66), 96, 0.96, 0.34, 0.46)
        outg = ((255, 104, 84), 120, 6)
        sheen = 34
        sparks = [(32, 28, 6.2, (255, 246, 214), (255, 255, 255)), (676, 34, 4.2, (255, 208, 160), (255, 255, 255))]
    elif row["tone"] == "open":
        base = [(0, (62, 22, 28, 238)), (0.5, (32, 15, 20, 240)), (1, (16, 10, 14, 242))]
        border = [(0, (255, 190, 180)), (0.42, (226, 76, 82)), (1, (102, 24, 32))]
        left = ((255, 84, 92), 72, 0.08, 0.45, 0.42)
        right = ((255, 176, 104), 58, 0.95, 0.5, 0.40)
        outg = ((255, 56, 68), 92, 5)
        sheen = 24
        sparks = [(40, 34, 4.2, (255, 226, 204), (255, 255, 255))]
    else:
        base = [(0, (34, 26, 30, 234)), (0.5, (22, 16, 21, 238)), (1, (12, 9, 13, 242))]
        border = [(0, (232, 198, 190)), (0.5, (142, 88, 86)), (1, (68, 34, 38))]
        left = ((255, 124, 112), 44, 0.10, 0.45, 0.40)
        right = ((255, 80, 90), 52, 0.95, 0.5, 0.45)
        outg = ((98, 40, 52), 98, 4)
        sheen = 18
        sparks = None
    rich_row(canvas, box, 24, base, border, left, right, bw=2.1, sheen_alpha=sheen, sparks=sparks, outer_glow=outg)
    AV_CX = 102
    GROUP_CX = (290, 498)
    SCORE_CX = 656
    CARD_W, CARD_H = 86, 114

    if row["tone"] == "dealer":
        R.avatar_badge(canvas, AV_CX, cy - 34, 51, row["avatar"], (255, 168, 82),
                       (255, 246, 206), (184, 110, 48), dealer=True)
    elif row["tone"] == "discard":
        R.avatar_badge(canvas, AV_CX, cy - 34, 50, row["avatar"], (214, 110, 100),
                       (246, 226, 214), (126, 84, 82))
    else:
        R.avatar_badge(canvas, AV_CX, cy - 34, 50, row["avatar"], (255, 92, 96),
                       (255, 224, 202), (154, 66, 62))

    if row["state"] == "开牌":
        R.pill(canvas, AV_CX, cy + 38, 82, 30,
               [(0, (255, 106, 104, 255)), (0.5, (236, 52, 62, 255)), (1, (162, 16, 28, 255))],
               "开牌", (255, 250, 246),
               [(0, (255, 214, 208)), (0.5, (255, 126, 126)), (1, (170, 30, 40))],
               glow_rgb=(255, 60, 70), font_size=21)
    else:
        R.pill(canvas, AV_CX, cy + 38, 82, 30,
               [(0, (52, 40, 44, 240)), (1, (26, 20, 24, 242))],
               "弃牌", (214, 194, 186),
               [(0, (206, 178, 170)), (0.5, (132, 98, 94)), (1, (72, 48, 50))], font_size=21)

    name = row["name"]
    fs = 25
    while f(fs).getlength(name) / S > 150 and fs > 20:
        fs -= 1
    draw_text(canvas, (AV_CX, cy + 78), name, fs, (255, 247, 242), anchor="mm",
              shadow=((0, 2), (24, 8, 10, 210)))

    card_top = cy - 56
    if row["points"]:
        for gi, gx in enumerate(GROUP_CX):
            label = row["points"][gi]
            if gi == 1:
                glow_text(canvas, (gx, cy - 90), label, 27, GOLD_GRAD, (255, 150, 90), 95, blur=4)
            else:
                draw_text(canvas, (gx, cy - 90), label, 26, (252, 244, 236), anchor="mm",
                          shadow=((0, 2), (20, 6, 10, 210)))
            pair = row["hands"][gi]
            bar_rgb = (248, 214, 72) if gi == 0 else (255, 78, 86)
            for ci, (suit, rank) in enumerate(pair):
                paste_face(canvas, gx - 47 + ci * 94, card_top, suit, rank, bar_rgb)
    else:
        gx = (GROUP_CX[0] + GROUP_CX[1]) / 2
        for ci in range(2):
            paste_back(canvas, gx - 47 + ci * 94, card_top)

    score = row["score"]
    sx, sy = SCORE_CX, cy - 22
    if score.startswith("+"):
        glow_text(canvas, (sx, sy), score, 47,
                  [(0, (255, 252, 226)), (0.46, (255, 216, 122)), (1, (255, 132, 80))],
                  (255, 120, 70), 120, blur=5)
    elif score.startswith("-"):
        glow_text(canvas, (sx, sy), score, 47,
                  [(0, (232, 255, 242)), (0.5, (112, 240, 176)), (1, (44, 176, 124))],
                  (60, 210, 140), 105, blur=5)
    else:
        glow_text(canvas, (sx, sy), score, 45,
                  [(0, (255, 255, 250)), (0.55, (255, 238, 210)), (1, (236, 190, 138))],
                  (255, 196, 140), 70, blur=4)
    draw_text(canvas, (sx, cy + 42), row["bet"], 23, (242, 224, 214), anchor="mm",
              shadow=((0, 1.5), (16, 5, 8, 190)))


def tab_selected(canvas, x0, y0, x1, y1, text, fs=30):
    panel(canvas, (x0, y0, x1, y1), 23,
          [(0, (255, 242, 200, 255)), (0.32, (255, 212, 128, 255)), (0.7, (232, 164, 80, 255)), (1, (176, 102, 42, 255))],
          border_stops=[(0, (255, 252, 232)), (0.45, (255, 222, 150)), (1, (156, 92, 34))], bw=2.4,
          glow=((255, 248, 216), 85, 1.5), outer_glow=((255, 178, 84), 140, 5, 0))
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(((x0 + 10) * S, (y0 + 7) * S, (x1 - 10) * S, (y0 + 28) * S), int(11 * S), fill=(255, 255, 255, 66))
    gl = gl.filter(ImageFilter.GaussianBlur(2.2 * S))
    canvas.alpha_composite(gl)
    draw_text(canvas, ((x0 + x1) / 2, (y0 + y1) / 2 - 1), text, fs, (68, 26, 10), anchor="mm",
              shadow=((0, 1.5), (255, 240, 196, 130)))


def tab_normal(canvas, x0, y0, x1, y1, text, fs=30):
    panel(canvas, (x0, y0, x1, y1), 23,
          [(0, (40, 19, 25, 242)), (0.5, (24, 12, 18, 242)), (1, (11, 8, 12, 242))],
          border_stops=[(0, (255, 174, 174)), (0.45, (224, 52, 64)), (1, (108, 16, 26))], bw=2.2,
          outer_glow=((255, 48, 60), 70, 4, 0))
    draw_text(canvas, ((x0 + x1) / 2, (y0 + y1) / 2 - 1), text, fs, (255, 244, 240), anchor="mm",
              shadow=((0, 2), (10, 4, 8, 200)))


def flip_button(canvas, x0, y0, x1, y1):
    panel(canvas, (x0, y0, x1, y1), 20,
          [(0, (92, 26, 30, 250)), (0.48, (52, 16, 22, 250)), (1, (22, 9, 13, 250))],
          border_stops=[(0, (255, 240, 206)), (0.42, (255, 176, 112)), (0.78, (214, 74, 62)), (1, (126, 26, 32))], bw=2.2,
          outer_glow=((255, 72, 64), 115, 5, 0))
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(((x0 + 8) * S, (y0 + 5) * S, (x1 - 8) * S, (y0 + 20) * S), int(9 * S), fill=(255, 255, 255, 48))
    canvas.alpha_composite(gl.filter(ImageFilter.GaussianBlur(1.8 * S)))
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    glow_text(canvas, (cx, cy - 11), "翻牌", 24, GOLD_GRAD, (255, 160, 88), 70, blur=3,
              shadow=((0, 1.5), (24, 8, 8, 200)))
    # 500钻 + 冰蓝小钻
    draw_text(canvas, (cx + 8, cy + 15), "500钻", 16, (255, 224, 176), anchor="mm",
              shadow=((0, 1), (18, 6, 8, 190)))
    diamond(canvas, cx - 30, cy + 15, 4.2, (140, 226, 250, 255), outline=(255, 250, 236, 180))


def pagination(canvas, cur="46", total="46"):
    py = 1512
    pagination_button(canvas, 78, py, 41, "first")
    pagination_button(canvas, 188, py, 41, "prev")
    pagination_button(canvas, 562, py, 41, "next")
    pagination_button(canvas, 672, py, 41, "last")
    panel(canvas, (232, py - 36, 518, py + 36), 20,
          [(0, (38, 18, 24, 242)), (0.5, (20, 11, 17, 242)), (1, (10, 7, 11, 242))],
          border_stops=[(0, (255, 184, 170)), (0.45, (224, 54, 64)), (1, (108, 16, 26))], bw=2.2,
          outer_glow=((255, 48, 60), 86, 4, 0))
    tot = "/ " + total
    f1, f2 = f(36), f(26)
    w1, w2 = f1.getlength(cur) / S, f2.getlength(tot) / S
    total_w = w1 + 14 + w2
    startx = 375 - total_w / 2
    glow_text(canvas, (startx + w1 / 2, py - 1), cur, 36, GOLD_GRAD, (255, 170, 90), 80, blur=4)
    draw_text(canvas, (startx + w1 + 14 + w2 / 2, py - 1), tot, 26, (246, 206, 198), anchor="mm",
              shadow=((0, 1.5), (20, 6, 8, 190)))
    diamond(canvas, 256, py, 5, (246, 204, 128, 220))
    diamond(canvas, 494, py, 5, (140, 226, 250, 220))


def footer(canvas):
    deco = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    for x0, x1 in [(212, 340), (410, 538)]:
        dd.line([(x0 * S, 1594 * S), (x1 * S, 1594 * S)], fill=(255, 150, 154, 92), width=int(1.2 * S))
    canvas.alpha_composite(deco)
    diamond(canvas, 365, 1594, 5.2, (246, 204, 128, 220))
    diamond(canvas, 375, 1594, 5.6, (255, 98, 106, 235))
    diamond(canvas, 385, 1594, 5.2, (140, 226, 250, 220))


def build_review_screen():
    canvas = load_bg()
    top_bar(canvas, "牌局回顾")
    info_bar_review(canvas)
    list_top = 246
    row_h, gap = 244, 10
    for i, row in enumerate(ROWS):
        review_row_y(canvas, list_top + i * (row_h + gap), row, h=row_h)

    # 翻牌提示条 + 翻牌按钮（在列表与切页之间）
    fy = 1291
    line = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(line)
    ld.line([(44 * S, fy * S), (340 * S, fy * S)], fill=(255, 170, 150, 60), width=int(1.2 * S))
    canvas.alpha_composite(line)
    diamond(canvas, 352, fy, 4.2, (246, 204, 128, 180))
    draw_text(canvas, (44, fy), "翻牌可查看本局全部底牌", 20, (232, 204, 190), anchor="lm",
              shadow=((0, 1.5), (16, 5, 8, 180)))
    flip_button(canvas, 588, 1263, 716, 1319)

    # 底部切换：左选中「牌局回顾」 / 右「文字牌谱」
    tab_selected(canvas, 68, 1340, 368, 1418, "牌局回顾", 30)
    tab_normal(canvas, 382, 1340, 682, 1418, "文字牌谱", 30)

    pagination(canvas, "46", "46")
    footer(canvas)
    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    out.save(OUT1)
    print("saved", OUT1, out.size)


# ================= 文字牌谱 =================
def mini_avatar(canvas, cx, cy, r, path, ring_hi=(255, 238, 204), ring_lo=(170, 102, 46), dim=False):
    glow_layer(canvas, cx, cy, r * 1.9, (255, 120, 90), 38 if not dim else 18)
    size = int((r + 4) * 2 * S)
    ring_img = rgrad((size, size), ring_hi + (255,), ring_lo + (255,), cx=0.34, cy=0.24, radius=0.86)
    om = Image.new("L", (size, size), 0)
    ImageDraw.Draw(om).ellipse((0, 0, size - 1, size - 1), fill=255)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(ring_img, (0, 0), om)
    ins = int((r + 1.2) * 2 * S)
    groove = Image.new("RGBA", (ins, ins), (0, 0, 0, 0))
    ImageDraw.Draw(groove).ellipse((0, 0, ins - 1, ins - 1), fill=(10, 6, 9, 255))
    layer.alpha_composite(groove, ((size - ins) // 2, (size - ins) // 2))
    av = Image.open(os.path.join(AVATARS, path)).convert("RGBA").resize((int(r * 2 * S), int(r * 2 * S)), Image.LANCZOS)
    am = Image.new("L", av.size, 0)
    ImageDraw.Draw(am).ellipse((0, 0, av.size[0] - 1, av.size[1] - 1), fill=255)
    av.putalpha(am)
    layer.alpha_composite(av, ((size - av.size[0]) // 2, (size - av.size[1]) // 2))
    if dim:
        dv = Image.new("RGBA", layer.size, (10, 8, 10, 96))
        layer.alpha_composite(dv)
    canvas.alpha_composite(layer, (int(cx * S - size // 2), int(cy * S - size // 2)))


def round_block(canvas, y0, title, rows):
    x0, x1 = 20, 730
    head_area = 58
    row_h, gap = 58, 6
    pad_bottom = 10
    h = head_area + len(rows) * row_h + (len(rows) - 1) * gap + pad_bottom
    # 外框玻璃卡
    panel(canvas, (x0, y0, x1, y0 + h), 22,
          [(0, (46, 19, 25, 232)), (0.45, (26, 13, 18, 236)), (1, (13, 9, 13, 240))],
          border_stops=[(0, (255, 216, 180)), (0.42, (230, 82, 84)), (0.78, (156, 38, 44)), (1, (92, 22, 30))], bw=2.0,
          outer_glow=((255, 58, 70), 58, 5, 0))
    # 组标题条
    hx0, hx1, hy0, hy1 = x0 + 8, x1 - 8, y0 + 8, y0 + 51
    panel(canvas, (hx0, hy0, hx1, hy1), 14,
          [(0, (102, 32, 36, 250)), (0.5, (62, 20, 25, 250)), (1, (32, 12, 16, 250))],
          border_stops=[(0, (255, 232, 198)), (0.45, (240, 132, 104)), (1, (132, 38, 42))], bw=1.8,
          outer_glow=((255, 68, 72), 65, 4, 0))
    hcy = (hy0 + hy1) / 2
    diamond(canvas, hx0 + 24, hcy, 5.4, (255, 212, 128, 255), outline=(255, 250, 232, 190))
    glow_text(canvas, (hx0 + 86, hcy - 0.5), title, 26, GOLD_GRAD, (255, 164, 88), 70, blur=3.2,
              shadow=((0, 1.5), (26, 8, 8, 210)))
    # 列标题
    draw_text(canvas, (366, hcy), "决策", 19, (248, 212, 196), anchor="mm",
              shadow=((0, 1), (16, 5, 8, 170)))
    draw_text(canvas, (472, hcy), "操作", 19, (248, 212, 196), anchor="mm",
              shadow=((0, 1), (16, 5, 8, 170)))
    draw_text(canvas, (704, hcy), "剩余钵钵", 19, (248, 212, 196), anchor="rm",
              shadow=((0, 1), (16, 5, 8, 170)))

    ry = y0 + head_area
    for i, (name, uid, avatar, dec, action, remain, dim) in enumerate(rows):
        draw_paipu_row(canvas, rx0=x0 + 8, rx1=x1 - 8, y0=ry, h=row_h, name=name, uid=uid, avatar=avatar,
                       dec=dec, action=action, remain=remain, dim=dim)
        ry += row_h + gap
    return y0 + h + 12


def draw_paipu_row(canvas, rx0, rx1, y0, h, name, uid, avatar, dec, action, remain, dim=False):
    st = DECISION_STYLE[dec]
    cy = y0 + h / 2
    base = [(0, (30, 18, 24, 222)), (0.55, (20, 12, 17, 226)), (1, (13, 9, 13, 230))]
    if dim:
        base = [(0, (25, 17, 21, 208)), (0.55, (18, 12, 16, 212)), (1, (12, 9, 12, 216))]
    border = [(0, (255, 190, 170, 96)), (0.5, (156, 94, 92, 88)), (1, (74, 42, 46, 90))]
    panel(canvas, (rx0, y0, rx1, y0 + h), 16, base, border_stops=border, bw=1.3, top_hi=True)
    # 左侧决策色条
    accent = st["glow"][0] + (210,)
    bar = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar)
    bd.rounded_rectangle(((rx0 + 5) * S, (y0 + 13) * S, (rx0 + 9) * S, (y0 + h - 13) * S), int(2 * S), fill=accent)
    canvas.alpha_composite(bar)
    # 头像
    mini_avatar(canvas, rx0 + 38, cy, 18.5, avatar, dim=dim)
    # 昵称 / ID
    name_col = (214, 196, 190) if dim else (255, 246, 240)
    draw_text(canvas, (rx0 + 68, cy - 9), name, 24, name_col, anchor="lm",
              shadow=((0, 1.5), (18, 6, 8, 200)))
    draw_text(canvas, (rx0 + 68, cy + 13), "ID " + uid, 16, (198, 164, 156) if not dim else (150, 128, 122), anchor="lm",
              shadow=((0, 1), (14, 4, 6, 160)))
    # 决策徽标
    bx, bw, bh = 366, 54, 36
    panel(canvas, (bx - bw / 2, cy - bh / 2, bx + bw / 2, cy + bh / 2), 12, st["base"],
          border_stops=st["border"], bw=1.8, outer_glow=(st["glow"][0], st["glow"][1], 4, 0))
    # 顶部小高光
    hl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle(((bx - bw / 2 + 7) * S, (cy - bh / 2 + 4) * S, (bx + bw / 2 - 7) * S, (cy - bh / 2 + 13) * S),
                                        int(5 * S), fill=(255, 255, 255, 62))
    canvas.alpha_composite(hl.filter(ImageFilter.GaussianBlur(1.2 * S)))
    draw_text(canvas, (bx, cy - 1), dec, 24, (255, 252, 246) if not dim else (236, 226, 220), anchor="mm",
              shadow=((0, 1.5), (10, 4, 6, 190)))
    # 操作
    draw_text(canvas, (472, cy - 1), action, 24, (250, 238, 230) if not dim else (190, 170, 164), anchor="mm",
              shadow=((0, 1.5), (16, 5, 8, 190)))
    # 剩余钵钵
    if dim:
        draw_text(canvas, (704, cy - 1), remain, 25, (196, 174, 164), anchor="rm",
                  shadow=((0, 1.5), (16, 5, 8, 180)))
    else:
        draw_text(canvas, (704, cy - 1), remain, 26, None,
                  grad=[(0, (255, 250, 232)), (0.5, (255, 224, 152)), (1, (236, 168, 94))],
                  anchor="rm", shadow=((0, 1.5), (20, 6, 8, 200)))


def build_paipu_screen():
    canvas = load_bg()
    top_bar(canvas, "牌局回顾")
    info_bar_paipu(canvas)
    y = 250
    for title, rows in PAIPU_ROUNDS:
        y = round_block(canvas, y, title, rows)
    # 底部切换：左「牌局回顾」 / 右选中「文字牌谱」
    tab_normal(canvas, 68, 1340, 368, 1418, "牌局回顾", 30)
    tab_selected(canvas, 382, 1340, 682, 1418, "文字牌谱", 30)
    pagination(canvas, "46", "46")
    footer(canvas)
    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    out.save(OUT2)
    print("saved", OUT2, out.size)


if __name__ == "__main__":
    build_review_screen()
    build_paipu_screen()