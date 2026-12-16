# -*- coding: utf-8 -*-
"""牌局回顾 V10 效果图：沿用牌局结算 v4 的黑红玻璃霓虹语言，750×1624。"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

SRC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC)
import build_settlement as B

ROOT = B.ROOT
ART = B.ART
AVATARS = os.path.join(ROOT, "assets/resources/avatars")
PK = os.path.join(ROOT, "assets/resources/pk2")
BG = os.path.join(ART, "bg_raw2.png")
OUT = os.path.join(ROOT, "design-previews/效果图V10-new/10-牌局结算/02-牌局回顾.png")

W, H, S = B.W, B.H, B.S
CW, CH = B.CW, B.CH
B.OUT = OUT
f = B.f
draw_text = B.draw_text
panel = B.panel
glow_layer = B.glow_layer
rich_row = B.rich_row
diamond = B.diamond
star4 = B.star4
vgrad = B.vgrad
rgrad = B.rgrad

SUIT = {0: "diamond", 1: "club", 2: "heart", 3: "spade"}
RANK = {1: "A", 11: "J", 12: "Q", 13: "K"}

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

CARD_W, CARD_H = 86, 114
# 行内水平布局（750 屏宽）
CARD_X0, CARD_X1 = 20, 730
AV_CX = 102
GROUP_CX = (290, 498)
SCORE_CX = 656


def glow_text(canvas, xy, txt, size, grad, glow_rgb, glow_alpha=130, blur=5, shadow=((0, 2.5), (20, 4, 8, 220))):
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.text((xy[0] * S, xy[1] * S), txt, font=f(size), fill=glow_rgb + (glow_alpha,), anchor="mm")
    lay = lay.filter(ImageFilter.GaussianBlur(blur * S))
    canvas.alpha_composite(lay)
    draw_text(canvas, xy, txt, size, None, anchor="mm", grad=grad, shadow=shadow)


def avatar_badge(canvas, cx, cy, R, path, glow_rgb, ring_hi, ring_lo, dealer=False):
    glow_layer(canvas, cx, cy, R * 2.1, glow_rgb, 75)
    size = int((R + 10) * 2 * S)
    # 渐变外环
    ring_img = rgrad((size, size), ring_hi + (255,), ring_lo + (255,), cx=0.32, cy=0.22, radius=0.85)
    om = Image.new("L", (size, size), 0)
    ImageDraw.Draw(om).ellipse((0, 0, size - 1, size - 1), fill=255)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    layer.paste(ring_img, (0, 0), om)
    # 深色内凹槽
    ins = int((R + 3.5) * 2 * S)
    groove = Image.new("RGBA", (ins, ins), (0, 0, 0, 0))
    ImageDraw.Draw(groove).ellipse((0, 0, ins - 1, ins - 1), fill=(10, 6, 9, 255))
    layer.alpha_composite(groove, ((size - ins) // 2, (size - ins) // 2))
    # 头像圆裁
    av = Image.open(os.path.join(AVATARS, path)).convert("RGBA").resize((int(R * 2 * S), int(R * 2 * S)), Image.LANCZOS)
    am = Image.new("L", av.size, 0)
    ImageDraw.Draw(am).ellipse((0, 0, av.size[0] - 1, av.size[1] - 1), fill=255)
    av.putalpha(am)
    layer.alpha_composite(av, ((size - av.size[0]) // 2, (size - av.size[1]) // 2))
    # 内高光弧线
    hp = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hp)
    hd.arc((int(6 * S), int(6 * S), size - int(6 * S), size - int(6 * S)), 196, 330,
           fill=(255, 248, 238, 210), width=max(1, int(1.6 * S)))
    hp = hp.filter(ImageFilter.GaussianBlur(0.8 * S))
    layer.alpha_composite(hp)
    hd2 = ImageDraw.Draw(layer)
    hd2.ellipse((3, 3, size - 4, size - 4), outline=(255, 255, 255, 110), width=max(1, int(1.1 * S)))
    canvas.alpha_composite(layer, (int(cx * S - size // 2), int(cy * S - size // 2)))
    # 头像外缘星芒
    star4(canvas, cx - R * 0.78, cy - R * 0.62, 4.2, (255, 242, 214), core=(255, 255, 255))
    if dealer:
        bx, by = cx - R * 0.72, cy - R * 0.72
        panel(canvas, (bx - 18, by - 18, bx + 18, by + 18), 17,
              [(0, (255, 244, 200)), (0.45, (255, 204, 112)), (1, (196, 120, 46))],
              border_stops=[(0, (255, 252, 230)), (0.5, (255, 214, 132)), (1, (152, 88, 32))], bw=1.8,
              outer_glow=((255, 178, 84), 150, 4, 0))
        draw_text(canvas, (bx, by + 0.5), "庄", 23, (74, 26, 10), anchor="mm")


def card_shadow(canvas, cx, top, w, h, color=(0, 0, 0), alpha=150, blur=5, dy=5):
    x0 = cx - w / 2
    pad = int((blur * 3) * S)
    gm = Image.new("RGBA", (int(w * S) + pad * 2, int(h * S) + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(gm).rounded_rectangle((pad, pad, pad + int(w * S) - 1, pad + int(h * S) - 1),
                                         int(8 * S), fill=color + (alpha,))
    gm = gm.filter(ImageFilter.GaussianBlur(blur * S))
    canvas.alpha_composite(gm, (int(x0 * S) - pad, int((top + dy) * S) - pad))


def accent_glow(canvas, cx, top, color, alpha=120):
    w, h = CARD_W + 16, CARD_H + 16
    gm = Image.new("RGBA", (int(w * S), int(h * S)), (0, 0, 0, 0))
    ImageDraw.Draw(gm).rounded_rectangle((6 * S, 6 * S, (w - 6) * S, (h - 6) * S), int(7 * S),
                                         outline=color + (alpha,), width=int(2 * S))
    gm = gm.filter(ImageFilter.GaussianBlur(4.5 * S))
    canvas.alpha_composite(gm, (int((cx - w / 2) * S), int((top - 8) * S)))


def paste_face(canvas, cx, top, suit, rank, bar_rgb, dim=0):
    path = os.path.join(PK, f"{suit}_{rank}a.png")
    im = Image.open(path).convert("RGBA").resize((int(CARD_W * S), int(CARD_H * S)), Image.LANCZOS)
    # 圆角裁切确保边缘干净
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.size[0] - 1, im.size[1] - 1), int(7 * S), fill=255)
    im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", im.size, 0), m))
    shadow = card_shadow(canvas, cx, top, CARD_W, CARD_H)
    canvas.alpha_composite(im, (int((cx - CARD_W / 2) * S), int(top * S)))
    # 边缘高光
    hl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.rounded_rectangle(((cx - CARD_W / 2) * S, top * S, (cx + CARD_W / 2) * S, (top + CARD_H) * S),
                         int(7 * S), outline=(255, 255, 255, 160), width=max(1, int(1 * S)))
    canvas.alpha_composite(hl)
    if dim:
        dv = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        ImageDraw.Draw(dv).rounded_rectangle(((cx - CARD_W / 2) * S, top * S, (cx + CARD_W / 2) * S, (top + CARD_H) * S),
                                             int(7 * S), fill=(6, 8, 14, dim))
        canvas.alpha_composite(dv)
    # 底牌/尾飞 标识条
    by = top + CARD_H + 12
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle(((cx - 22) * S, (by - 3) * S, (cx + 22) * S, (by + 4) * S),
                                         int(3.5 * S), fill=bar_rgb + (210,))
    gl = gl.filter(ImageFilter.GaussianBlur(3 * S))
    canvas.alpha_composite(gl)
    bar = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar)
    bd.rounded_rectangle(((cx - 21) * S, (by - 2.5) * S, (cx + 21) * S, (by + 2.5) * S), int(2.5 * S),
                         fill=bar_rgb + (255,))
    bd.rounded_rectangle(((cx - 18) * S, (by - 2.2) * S, (cx + 12) * S, (by - 0.6) * S), int(1 * S),
                         fill=(255, 255, 255, 110))
    canvas.alpha_composite(bar)


def make_card_back(w, h):
    """黑红金统一牌背：深红黑玻璃 + 金色回纹角饰 + 金红菱形徽章 + 金色 8L。"""
    K = 4
    W_, H_ = w * K, h * K
    img = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    r = 7 * K
    mask = Image.new("L", (W_, H_), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W_ - 1, H_ - 1), r, fill=255)
    # 底：深红黑渐变
    base = vgrad((W_, H_), [(0, (86, 26, 32, 255)), (0.42, (46, 16, 22, 255)),
                            (0.78, (24, 11, 15, 255)), (1, (12, 8, 12, 255))])
    img.paste(base, (0, 0), mask)
    # 中心径向红辉
    yy, xx = np.mgrid[0:H_, 0:W_]
    d = np.sqrt(((xx - W_ * 0.5) / (W_ * 0.62)) ** 2 + ((yy - H_ * 0.48) / (H_ * 0.52)) ** 2)
    a = (np.clip(1 - d, 0, 1) ** 1.8 * 120).astype(np.uint8)
    arr = np.zeros((H_, W_, 4), dtype=np.uint8)
    arr[..., 0] = 255; arr[..., 1] = 64; arr[..., 2] = 64; arr[..., 3] = a
    img.alpha_composite(Image.fromarray(arr, "RGBA"))
    # 斜向暗纹
    pat = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pat)
    step = 16 * K
    for i in range(-H_ // step - 1, W_ // step + 2):
        x = i * step
        pd.line([(x, 0), (x + H_, H_)], fill=(255, 200, 170, 16), width=max(1, int(1 * K)))
        pd.line([(x + H_, 0), (x, H_)], fill=(255, 200, 170, 12), width=max(1, int(1 * K)))
    img.alpha_composite(Image.composite(pat, Image.new("RGBA", (W_, H_), (0, 0, 0, 0)), mask))
    # 外框渐变
    bm = Image.new("L", (W_, H_), 0)
    ImageDraw.Draw(bm).rounded_rectangle((0, 0, W_ - 1, H_ - 1), r, outline=255, width=int(2.2 * K))
    bd = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    bd.paste(vgrad((W_, H_), [(0, (255, 244, 212, 255)), (0.3, (252, 196, 118, 255)),
                              (0.62, (226, 88, 76, 255)), (1, (124, 30, 34, 255))]), (0, 0), bm)
    img.alpha_composite(bd)
    # 内细金框
    inn = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    id_ = ImageDraw.Draw(inn)
    inset = 6 * K
    id_.rounded_rectangle((inset, inset, W_ - inset - 1, H_ - inset - 1), 4 * K,
                          outline=(255, 220, 160, 170), width=max(1, int(1.1 * K)))
    id_.rounded_rectangle((inset + 3 * K, inset + 3 * K, W_ - inset - 3 * K - 1, H_ - inset - 3 * K - 1), 3 * K,
                          outline=(255, 150, 120, 75), width=max(1, int(0.8 * K)))
    img.alpha_composite(inn)
    # 四角金色菱形 + 短线
    cd = ImageDraw.Draw(img)
    for cx_, cy_, sx, sy in [(13 * K, 13 * K, 1, 1), (W_ - 13 * K, 13 * K, -1, 1),
                             (13 * K, H_ - 13 * K, 1, -1), (W_ - 13 * K, H_ - 13 * K, -1, -1)]:
        rad = 3.2 * K
        pts = [(cx_, cy_ - rad), (cx_ + rad, cy_), (cx_, cy_ + rad), (cx_ - rad, cy_)]
        cd.polygon(pts, fill=(255, 214, 146, 235))
        cd.line([(cx_ + sx * 5 * K, cy_), (cx_ + sx * 11 * K, cy_)], fill=(255, 206, 150, 150), width=max(1, int(1 * K)))
    # 中心菱形徽章
    cx_, cy_ = W_ * 0.5, H_ * 0.5
    R1 = 22 * K
    outer = [(cx_, cy_ - R1), (cx_ + R1 * 0.78, cy_), (cx_, cy_ + R1), (cx_ - R1 * 0.78, cy_)]
    cd.polygon(outer, fill=(20, 9, 13, 244))
    cd.line(outer + [outer[0]], fill=(255, 224, 166, 255), width=int(2 * K), joint="curve")
    R2 = 17.5 * K
    inner = [(cx_, cy_ - R2), (cx_ + R2 * 0.78, cy_), (cx_, cy_ + R2), (cx_ - R2 * 0.78, cy_)]
    cd.polygon(inner, fill=(96, 26, 32, 255))
    cd.line(inner + [inner[0]], fill=(255, 168, 130, 200), width=int(1.2 * K), joint="curve")
    # 中线与上下小菱形
    for dy in (-32 * K, 32 * K):
        for din in (-10 * K, 0, 10 * K):
            rr = 2.5 * K if din == 0 else 1.8 * K
            col = (255, 214, 146, 235) if din == 0 else (255, 150, 130, 170)
            cd.polygon([(cx_ + din, cy_ + dy - rr), (cx_ + din + rr, cy_ + dy),
                        (cx_ + din, cy_ + dy + rr), (cx_ + din - rr, cy_ + dy)], fill=col)
    # 顶部玻璃高光
    gl = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle((5 * K, 4 * K, W_ - 5 * K, 30 * K), 5 * K, fill=(255, 255, 255, 34))
    gl = gl.filter(ImageFilter.GaussianBlur(3 * K))
    img.alpha_composite(Image.composite(gl, Image.new("RGBA", (W_, H_), (0, 0, 0, 0)), mask))
    img = Image.composite(img, Image.new("RGBA", (W_, H_), (0, 0, 0, 0)), mask)
    # 金色 8L
    font = ImageFont.truetype(B.FONT, int(22 * K))
    m = Image.new("L", (W_, H_), 0)
    ImageDraw.Draw(m).text((cx_, cy_ + 0.5 * K), "8L", font=font, fill=255, anchor="mm", stroke_width=max(1, int(0.8 * K)))
    bb = m.getbbox()
    if bb:
        gw, gh = bb[2] - bb[0], bb[3] - bb[1]
        g = vgrad((gw, gh), [(0, (255, 252, 232, 255)), (0.5, (255, 214, 136, 255)), (1, (212, 140, 70, 255))])
        sub = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
        sub.paste(g, (0, 0), m.crop(bb))
        img.alpha_composite(sub, (bb[0], bb[1]))
    return img.resize((w * S, h * S), Image.LANCZOS)


def paste_back(canvas, cx, top, glow_rgb=(255, 86, 90), dim=0):
    accent_glow(canvas, cx, top, glow_rgb, 100)
    im = make_card_back(CARD_W, CARD_H)
    card_shadow(canvas, cx, top, CARD_W, CARD_H)
    canvas.alpha_composite(im, (int((cx - CARD_W / 2) * S), int(top * S)))
    # 边缘高光
    hl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle(((cx - CARD_W / 2) * S, top * S, (cx + CARD_W / 2) * S, (top + CARD_H) * S),
                                         int(7 * S), outline=(255, 226, 190, 170), width=max(1, int(1.1 * S)))
    canvas.alpha_composite(hl)

def pill(canvas, cx, cy, w, h, fill, text, text_fill, border, glow_rgb=None, font_size=21):
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    panel(canvas, box, h / 2, fill,
          border_stops=border, bw=1.8,
          outer_glow=(glow_rgb, 115, 4, 0) if glow_rgb else None)
    draw_text(canvas, (cx, cy + 0.5), text, font_size, text_fill, anchor="mm",
              shadow=((0, 1), (20, 6, 8, 150)))


def review_row(canvas, y0, row):
    h = 256
    box = (CARD_X0, y0, CARD_X1, y0 + h)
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

    # 头像
    if row["tone"] == "dealer":
        avatar_badge(canvas, AV_CX, cy - 34, 51, row["avatar"], (255, 168, 82),
                     (255, 246, 206), (184, 110, 48), dealer=True)
    elif row["tone"] == "discard":
        avatar_badge(canvas, AV_CX, cy - 34, 50, row["avatar"], (214, 110, 100),
                     (246, 226, 214), (126, 84, 82))
    else:
        avatar_badge(canvas, AV_CX, cy - 34, 50, row["avatar"], (255, 92, 96),
                     (255, 224, 202), (154, 66, 62))

    # 状态徽标
    if row["state"] == "开牌":
        pill(canvas, AV_CX, cy + 38, 82, 30,
             [(0, (255, 106, 104, 255)), (0.5, (236, 52, 62, 255)), (1, (162, 16, 28, 255))],
             "开牌", (255, 250, 246),
             [(0, (255, 214, 208)), (0.5, (255, 126, 126)), (1, (170, 30, 40))],
             glow_rgb=(255, 60, 70), font_size=21)
    else:
        pill(canvas, AV_CX, cy + 38, 82, 30,
             [(0, (52, 40, 44, 240)), (1, (26, 20, 24, 242))],
             "弃牌", (214, 194, 186),
             [(0, (206, 178, 170)), (0.5, (132, 98, 94)), (1, (72, 48, 50))], font_size=21)

    # 昵称
    name = row["name"]
    fs = 25
    while f(fs).getlength(name) / S > 150 and fs > 20:
        fs -= 1
    draw_text(canvas, (AV_CX, cy + 80), name, fs, (255, 247, 242), anchor="mm",
              shadow=((0, 2), (24, 8, 10, 210)))

    # 牌区
    card_top = cy - 56
    if row["points"]:
        for gi, gx in enumerate(GROUP_CX):
            label = row["points"][gi]
            if gi == 1:
                glow_text(canvas, (gx, cy - 90), label, 27,
                          [(0, (255, 250, 228)), (0.5, (255, 218, 140)), (1, (246, 154, 86))],
                          (255, 150, 90), 95, blur=4)
            else:
                draw_text(canvas, (gx, cy - 90), label, 26, (252, 244, 236), anchor="mm",
                          shadow=((0, 2), (20, 6, 10, 210)))
            pair = row["hands"][gi]
            bar_rgb = (248, 214, 72) if gi == 0 else (255, 78, 86)
            for ci, (suit, rank) in enumerate(pair):
                ccx = gx - 47 + ci * 94
                paste_face(canvas, ccx, card_top, suit, rank, bar_rgb)
    else:
        # 弃牌：两张牌背，居中在牌区，平衡左右留白
        gx = (GROUP_CX[0] + GROUP_CX[1]) / 2
        for ci in range(2):
            ccx = gx - 47 + ci * 94
            paste_back(canvas, ccx, card_top)

    # 输赢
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
    draw_text(canvas, (sx, cy + 44), row["bet"], 23, (242, 224, 214), anchor="mm",
              shadow=((0, 1.5), (16, 5, 8, 190)))


def pagination_button(canvas, cx, cy, R, kind):
    glow_layer(canvas, cx, cy, R * 1.75, (255, 54, 66), 60)
    panel(canvas, (cx - R, cy - R, cx + R, cy + R), R,
          [(0, (58, 24, 30, 246)), (0.46, (28, 14, 20, 246)), (1, (12, 8, 12, 246))],
          border_stops=[(0, (255, 226, 190)), (0.34, (244, 118, 102)), (0.7, (196, 54, 62)), (1, (104, 20, 28))], bw=2.3,
          outer_glow=((255, 52, 64), 120, 4, 0))
    # 按钮内高光
    hl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.arc(((cx - R + 8) * S, (cy - R + 6) * S, (cx + R - 8) * S, (cy + R - 6) * S), 200, 330,
           fill=(255, 246, 236, 92), width=max(1, int(1.6 * S)))
    canvas.alpha_composite(hl.filter(ImageFilter.GaussianBlur(0.8 * S)))
    col = (255, 246, 232, 255)
    Wd = int(4.0 * S)
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    def tri(pts):
        d.polygon([(p[0] * S, p[1] * S) for p in pts], fill=col)
    if kind == "first":
        d.rounded_rectangle(((cx - 14) * S, (cy - 10) * S, (cx - 9) * S, (cy + 10) * S), int(2 * S), fill=col)
        tri([(cx + 11, cy - 11), (cx + 11, cy + 11), (cx - 2, cy)])
    elif kind == "prev":
        tri([(cx + 7, cy - 12), (cx + 7, cy + 12), (cx - 8, cy)])
    elif kind == "next":
        tri([(cx - 7, cy - 12), (cx - 7, cy + 12), (cx + 8, cy)])
    else:
        d.rounded_rectangle(((cx + 9) * S, (cy - 10) * S, (cx + 14) * S, (cy + 10) * S), int(2 * S), fill=col)
        tri([(cx - 11, cy - 11), (cx - 11, cy + 11), (cx + 2, cy)])
    # 轻微发光描边
    gl = lay.filter(ImageFilter.GaussianBlur(2.2 * S))
    canvas.alpha_composite(gl)
    canvas.alpha_composite(lay)


def build():
    bg = Image.open(BG).convert("RGB").resize((CW, CH), Image.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(2.4 * S)).convert("RGBA")
    ov = np.zeros((CH, CW, 4), dtype=np.uint8)
    ov[..., 0:3] = [8, 5, 9]
    yy = np.linspace(0, 1, CH)
    alpha = 128 + 44 * np.clip((yy - 0.05) / 0.2, 0, 1) * np.clip((0.92 - yy) / 0.12, 0, 1)
    ov[..., 3] = alpha.astype(np.uint8)[:, None]
    canvas = bg
    canvas.alpha_composite(Image.fromarray(ov, "RGBA"), (0, 0))
    glow_layer(canvas, 375, 120, 380, (230, 30, 48), 105)
    glow_layer(canvas, 375, 1480, 360, (230, 30, 48), 80)

    # ---------- 顶栏 ----------
    cx, cy, r = 64, 84, 38
    glow_layer(canvas, cx, cy, 62, (255, 60, 72), 55)
    panel(canvas, (cx - r, cy - r, cx + r, cy + r), r,
          [(0, (40, 16, 22, 240)), (1, (10, 7, 11, 240))],
          border_stops=[(0, (255, 170, 170)), (0.45, (232, 52, 64)), (1, (120, 14, 24))], bw=2.4,
          outer_glow=((255, 50, 62), 120, 4, 0))
    chl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chl)
    cd.line([((cx + 6) * S, (cy - 12) * S), ((cx - 8) * S, cy * S), ((cx + 6) * S, (cy + 12) * S)],
            fill=(255, 250, 250, 255), width=int(4.2 * S), joint="curve")
    canvas.alpha_composite(chl)

    draw_text(canvas, (112, 80), "牌局回顾", 48, None, anchor="lm",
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

    # 右上装饰：细线 + 金红青三钻
    deco = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    dd.line([(468 * S, 84 * S), (604 * S, 84 * S)], fill=(255, 150, 154, 110), width=int(1.2 * S))
    dd.line([(674 * S, 84 * S), (712 * S, 84 * S)], fill=(255, 150, 154, 110), width=int(1.2 * S))
    canvas.alpha_composite(deco)
    diamond(canvas, 622, 84, 7, (246, 204, 128, 255), outline=(255, 250, 236, 180))
    diamond(canvas, 640, 84, 5.5, (255, 98, 106, 255), outline=(255, 250, 236, 180))
    diamond(canvas, 656, 84, 7, (140, 226, 250, 255), outline=(255, 250, 236, 180))

    # ---------- 信息条 ----------
    panel(canvas, (24, 144, 726, 228), 22,
          [(0, (36, 17, 23, 234)), (0.5, (20, 11, 16, 236)), (1, (10, 7, 11, 236))],
          border_stops=[(0, (255, 170, 170)), (0.45, (224, 50, 62)), (1, (108, 14, 24))], bw=2.2,
          outer_glow=((255, 48, 60), 92, 5, 0))
    # 图例：底牌 / 尾飞
    lg = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lg)
    for x0, y, rgb, txt in [(48, 186, (248, 214, 72), "底牌"), (168, 186, (255, 78, 86), "尾飞")]:
        ld.rounded_rectangle((x0 * S, (y - 2.5) * S, (x0 + 30) * S, (y + 2.5) * S), int(2.5 * S), fill=rgb + (255,))
        ld.rounded_rectangle(((x0 + 2) * S, (y - 2.2) * S, (x0 + 20) * S, (y - 0.6) * S), int(1 * S),
                             fill=(255, 255, 255, 110))
    canvas.alpha_composite(lg)
    draw_text(canvas, (88, 187), "底牌", 24, (250, 242, 236), anchor="lm")
    draw_text(canvas, (208, 187), "尾飞", 24, (250, 242, 236), anchor="lm")
    div = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(div).line([(280 * S, 160 * S), (280 * S, 212 * S)], fill=(255, 150, 156, 95), width=int(1.3 * S))
    canvas.alpha_composite(div)

    # 奖池 0 / 芒果 12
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

    # ---------- 玩家列表 ----------
    list_top = 248
    row_h, gap = 256, 14
    for i, row in enumerate(ROWS):
        review_row(canvas, list_top + i * (row_h + gap), row)

    # ---------- 底部切换 ----------
    ty0, ty1 = 1340, 1418
    # 牌局回顾（选中）
    panel(canvas, (68, ty0, 368, ty1), 23,
          [(0, (255, 242, 200, 255)), (0.32, (255, 212, 128, 255)), (0.7, (232, 164, 80, 255)), (1, (176, 102, 42, 255))],
          border_stops=[(0, (255, 252, 232)), (0.45, (255, 222, 150)), (1, (156, 92, 34))], bw=2.4,
          glow=((255, 248, 216), 85, 1.5), outer_glow=((255, 178, 84), 140, 5, 0))
    # 顶部玻璃高光
    hlm = Image.new("L", (int(300 * S), int(78 * S)), 0)
    ImageDraw.Draw(hlm).rounded_rectangle((0, 0, int(300 * S) - 1, int(78 * S) - 1), int(23 * S), fill=255)
    gl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.rounded_rectangle(((68 + 10) * S, (ty0 + 7) * S, (368 - 10) * S, (ty0 + 28) * S), int(11 * S), fill=(255, 255, 255, 66))
    gl = gl.filter(ImageFilter.GaussianBlur(2.2 * S))
    canvas.alpha_composite(gl)
    draw_text(canvas, (218, (ty0 + ty1) / 2 - 1), "牌局回顾", 30, (68, 26, 10), anchor="mm",
              shadow=((0, 1.5), (255, 240, 196, 130)))
    # 文字牌谱（未选中）
    panel(canvas, (382, ty0, 682, ty1), 23,
          [(0, (40, 19, 25, 242)), (0.5, (24, 12, 18, 242)), (1, (11, 8, 12, 242))],
          border_stops=[(0, (255, 174, 174)), (0.45, (224, 52, 64)), (1, (108, 16, 26))], bw=2.2,
          outer_glow=((255, 48, 60), 70, 4, 0))
    draw_text(canvas, (532, (ty0 + ty1) / 2 - 1), "文字牌谱", 30, (255, 244, 240), anchor="mm",
              shadow=((0, 2), (10, 4, 8, 200)))

    # ---------- 分页 ----------
    py = 1512
    pagination_button(canvas, 78, py, 41, "first")
    pagination_button(canvas, 188, py, 41, "prev")
    pagination_button(canvas, 562, py, 41, "next")
    pagination_button(canvas, 672, py, 41, "last")
    panel(canvas, (232, py - 36, 518, py + 36), 20,
          [(0, (38, 18, 24, 242)), (0.5, (20, 11, 17, 242)), (1, (10, 7, 11, 242))],
          border_stops=[(0, (255, 184, 170)), (0.45, (224, 54, 64)), (1, (108, 16, 26))], bw=2.2,
          outer_glow=((255, 48, 60), 86, 4, 0))
    # 页码：1 / 76
    cur, total = "1", "/ 76"
    f1, f2 = f(36), f(26)
    w1, w2 = f1.getlength(cur) / S, f2.getlength(total) / S
    total_w = w1 + 14 + w2
    startx = 375 - total_w / 2
    glow_text(canvas, (startx + w1 / 2, py - 1), cur, 36,
              [(0, (255, 252, 232)), (0.5, (255, 224, 148)), (1, (238, 168, 92))],
              (255, 170, 90), 80, blur=4)
    draw_text(canvas, (startx + w1 + 14 + w2 / 2, py - 1), total, 26, (246, 206, 198), anchor="mm",
              shadow=((0, 1.5), (20, 6, 8, 190)))
    diamond(canvas, 256, py, 5, (246, 204, 128, 220))
    diamond(canvas, 494, py, 5, (140, 226, 250, 220))

    # 底部细装饰线
    deco = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    for x0, x1 in [(212, 340), (410, 538)]:
        dd.line([(x0 * S, 1594 * S), (x1 * S, 1594 * S)], fill=(255, 150, 154, 92), width=int(1.2 * S))
    canvas.alpha_composite(deco)
    diamond(canvas, 365, 1594, 5.2, (246, 204, 128, 220))
    diamond(canvas, 375, 1594, 5.6, (255, 98, 106, 235))
    diamond(canvas, 385, 1594, 5.2, (140, 226, 250, 220))

    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    out.save(OUT)
    print("saved", OUT, out.size)


if __name__ == "__main__":
    build()