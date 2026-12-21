# -*- coding: utf-8 -*-
"""V19 牌局结算-牌局回顾/文字牌谱 落地预览（直接按正式 Prefab 坐标与切图绘制，含 750×1624 与 750×1334 两档 + 参考图对照）。"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Volumes/SSD/qing"
A19 = os.path.join(ROOT, "assets/V10/59-牌局结算回顾-V19")
DEC19 = os.path.join(ROOT, "assets/resources/other/牌谱V19")
OUTD = os.path.join(ROOT, "design-previews/效果图V10-new/34-牌局回顾V10")
SRC = os.path.join(ROOT, "design-previews/效果图V10-new/_source/59-牌局结算回顾-V19")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"
S = 2
W = 750
os.makedirs(OUTD, exist_ok=True)


def A(name):
    return Image.open(os.path.join(A19, name + ".png")).convert("RGBA")


def fnt(sz, bold=False):
    return ImageFont.truetype(HEITI if bold else FONT, int(round(sz * S)), index=1 if bold else 0)


def paste_img(cv, im, cx, cy, w, h):
    im2 = im.resize((max(1, int(round(w * S))), max(1, int(round(h * S)))), Image.LANCZOS)
    cv.alpha_composite(im2, (int(round((cx - w / 2) * S)), int(round((cy - h / 2) * S))))


def paste(cv, name, cx, cy, w, h, src=A):
    paste_img(cv, src(name), cx, cy, w, h)


def paste_9slice(cv, im, cx, cy, w, h, border_x, border_y):
    """border 为 1x 设计像素（贴图本身也是 1x）；输出按 S 倍绘制，与 Cocos 9 宫格一致。"""
    sw, sh = im.size
    bx_src = int(border_x); by_src = int(border_y)
    bx = int(round(border_x * S)); by = int(round(border_y * S))
    tw = int(round(w * S)); th = int(round(h * S))
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    xs_src = [0, bx_src, sw - bx_src, sw]; ys_src = [0, by_src, sh - by_src, sh]
    xs_dst = [0, bx, tw - bx, tw]; ys_dst = [0, by, th - by, th]
    for iy in range(3):
        for ix in range(3):
            cw = xs_src[ix + 1] - xs_src[ix]; ch = ys_src[iy + 1] - ys_src[iy]
            dw = xs_dst[ix + 1] - xs_dst[ix]; dh = ys_dst[iy + 1] - ys_dst[iy]
            if cw <= 0 or ch <= 0 or dw <= 0 or dh <= 0:
                continue
            part = im.crop((xs_src[ix], ys_src[iy], xs_src[ix + 1], ys_src[iy + 1]))
            part = part.resize((max(1, dw), max(1, dh)), Image.LANCZOS)
            out.alpha_composite(part, (xs_dst[ix], ys_dst[iy]))
    cv.alpha_composite(out, (int(round((cx - w / 2) * S)), int(round((cy - h / 2) * S))))


def text(cv, x, y, s, sz, col, anchor="mm", bold=False, shadow=None):
    d = ImageDraw.Draw(cv)
    f = fnt(sz, bold)
    if shadow:
        ox, oy, sc = shadow
        d.text((x * S + ox * S, y * S + oy * S), s, font=f, fill=sc, anchor=anchor)
    d.text((x * S, y * S), s, font=f, fill=col, anchor=anchor)


def avatar(cv, idx, cx, cy, dsize):
    p = os.path.join(ROOT, f"assets/resources/avatars/头像0{idx}.png")
    im = Image.open(p).convert("RGBA")
    w, h = im.size; m = min(w, h)
    im = im.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2)).resize((int(dsize * S), int(dsize * S)), Image.LANCZOS)
    mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).ellipse((0, 0, im.size[0] - 1, im.size[1] - 1), fill=255)
    cv.paste(im, (int(round((cx - dsize / 2) * S)), int(round((cy - dsize / 2) * S))), mask)


def card_face(cv, fn, cx, cy, w=75, h=101):
    im = Image.open(os.path.join(ROOT, "assets/resources/pk2", fn + ".png")).convert("RGBA")
    paste_img(cv, im, cx, cy, w, h)


def draw_bg(cv, H):
    bg = A("settle_review_bg_v19").resize((W * S, H * S), Image.LANCZOS)
    cv.paste(bg, (0, 0))


def draw_top(cv, is_paipu=False):
    paste(cv, "settle_review_title_pp_v19" if is_paipu else "settle_review_title_hg_v19", 170, 119 if is_paipu else 133, 304, 106)
    paste(cv, "settle_review_mode_badge_pp_v19" if is_paipu else "settle_review_mode_badge_v19", 621, 119 if is_paipu else 139, 242, 78)
    paste(cv, "settle_review_infobar_v19", 375, 249, 708, 66)
    text(cv, 431, 250, "0", 24, (248, 244, 235, 255), anchor="lm")
    text(cv, 651, 250, "60", 25, (252, 218, 132, 255), anchor="lm", bold=True)


ROWS_HG = [
    dict(av=1, dealer=True, state="弃牌", name="欲望失宠", cards=["0_12a", "0_5a", "1_6a", "3_7a"], score="-320", bet="下注:320"),
    dict(av=2, dealer=False, state="弃牌", name="德高望重", cards=["1_7a", "3_10a"], score="-20", bet="下注:20"),
    dict(av=3, dealer=False, state="弃牌", name="归鹤鸣", cards=["0_8a", "3_8a"], score="-20", bet="下注:20"),
    dict(av=4, dealer=False, state=None, name="陆野竹", cards=["3_6a", "1_2a", "1_10a", "1_4a"], ptypes=["8点", "4点"], score="+520", bet="下注:640"),
]


def draw_review(cv, H, page="1 / 83"):
    draw_bg(cv, H)
    draw_top(cv, False)
    view_top = 311; view_bottom = H - 424
    row_top = view_top + 10
    for i, row in enumerate(ROWS_HG):
        rt = row_top + i * 218
        rc_y = rt + 100
        if rt + 200 <= view_top or rt >= view_bottom:
            continue
        layer = Image.new("RGBA", (W * S, int(H * S)), (0, 0, 0, 0))
        paste(layer, "settle_row_bg_v19", 375, rc_y, 706, 200)
        avx, avy = 375 - 270, rc_y - 27
        avatar(layer, row["av"], avx, avy, 98)
        paste(layer, "settle_review_ring_v19", avx, avy, 116, 116)
        if row["dealer"]:
            paste(layer, "settle_review_dealer_v19", 375 - 315, rc_y - 62, 46, 46)
        # 状态胶囊（开牌不显示）
        if row.get("state"):
            paste(layer, "settle_review_state_bg_v19", 375 - 268, rc_y + 30, 100, 42)
            text(layer, 375 - 268, rc_y + 30, row["state"], 20, (241, 216, 162, 255), bold=True)
        text(layer, 375 - 268, rc_y + 70, row["name"], 26, (252, 248, 242, 255), bold=True, shadow=(0, 1, (8, 3, 4, 180)))
        cards = row["cards"]
        has_px = "ptypes" in row
        hy = rc_y + (9.5 if has_px else -8.5)
        if len(cards) == 4:
            xs = [291 - 42, 291 + 42, 459 - 42, 459 + 42]
        else:
            xs = [293.5 - 42, 293.5 + 42]
        for k, fn in enumerate(cards):
            card_face(layer, fn, xs[k], hy, 75, 101)
        if has_px:
            for px, txt in zip([375 - 84.5, 375 + 84], row["ptypes"]):
                paste(layer, "settle_review_paixing_bg_v19", px, rc_y - 64.5, 88, 34)
                text(layer, px, rc_y - 64.5, txt, 20, (255, 246, 225, 255), bold=True)
        scol = (80, 225, 125, 255) if row["score"].startswith("-") else ((255, 74, 84, 255) if row["score"].startswith("+") else (252, 248, 242, 255))
        text(layer, 705, rc_y - 18, row["score"], 48, scol, anchor="rm", bold=True)
        text(layer, 705, rc_y + 30, row["bet"], 22, (195, 188, 183, 255), anchor="rm")
        crop = layer.crop((0, int(max(0, view_top) * S), W * S, int(min(H, view_bottom) * S)))
        cv.alpha_composite(crop, (0, int(max(0, view_top) * S)))
    # 底部 tabs
    ops_cy = H - 337
    paste(cv, "settle_tab_hg_on_v19", 215, ops_cy, 326, 106)
    paste(cv, "settle_tab_pp_off_v19", 546, ops_cy + 3, 322, 108)
    # 分页
    py = H - 215
    for cx, nm in [(82, "settle_pg_first_v19"), (182, "settle_pg_prev_v19"), (568, "settle_pg_next_v19"), (669, "settle_pg_last_v19")]:
        paste(cv, nm, cx, py, 84, 84)
    paste(cv, "settle_page_pill_v19", 375, py, 278, 76)
    text(cv, 375, py, page, 30, (252, 248, 240, 255), bold=True, shadow=(0, 1, (8, 3, 4, 170)))
    paste(cv, "settle_page_dots_v19", 375, py + 62, 68, 24)


PAIPU_ROWS = [
    ("大头(616960)", "休", "20", "860"),
    ("清欢(939927)", "休", "20", "860"),
    ("暮烟疏雨之际(460714)", "大", "480", "400"),
    ("沈子川(805931)", "敲", "880", "0"),
    ("大头(616960)", "丢", "20", "860"),
    ("清欢(939927)", "丢", "20", "860"),
    ("暮烟疏雨之际(460714)", "敲", "880", "0"),
]


def badge_img(ch):
    return Image.open(os.path.join(DEC19, ch + ".png")).convert("RGBA")


def draw_paipu(cv, H, page="2 / 85"):
    draw_bg(cv, H)
    draw_top(cv, True)
    view_top = 268; view_bottom = H - 424
    layer = Image.new("RGBA", (W * S, int(H * S)), (0, 0, 0, 0))
    round_bg = A("settle_paipu_round_bg_v19")
    arrow_down = A("settle_paipu_arrow_down_v19")
    arrow_right = A("settle_paipu_arrow_right_v19")
    sep = A("settle_paipu_sep_v19")
    # group1 expanded
    g1_top = 278
    head_h = 62; row_h = 57.7
    g1_h = head_h + 7 * row_h + 20
    paste_9slice(layer, round_bg, 375, g1_top + g1_h / 2, 704, g1_h, 36, 40)
    paste_img(layer, arrow_down, 66, g1_top + 31 + 2, 38, 40)
    text(layer, 96, g1_top + 31 + 2, "第一轮", 30, (255, 252, 246, 255), anchor="lm", bold=True, shadow=(0, 1, (10, 4, 4, 160)))
    text(layer, 719, g1_top + 31 - 3, "剩余钻石", 21, (238, 228, 214, 255), anchor="rm")
    paste_img(layer, sep, 375, g1_top + 62, 645, 1)
    for i, (nm, dec, act, rem) in enumerate(PAIPU_ROWS):
        rtop = g1_top + 62 + i * row_h; rcy = rtop + row_h / 2
        text(layer, 58, rcy, nm, 24, (248, 246, 240, 255), anchor="lm")
        paste_img(layer, badge_img(dec), 420.5, rcy, 58, 36)
        text(layer, 540, rcy, act, 24, (248, 246, 240, 255))
        text(layer, 660, rcy, rem, 24, (248, 246, 240, 255))
        paste_img(layer, sep, 375, rtop + row_h, 645, 1)
    # groups 2/3 固定全部展开（不支持收起）
    g2_top = g1_top + g1_h + 16
    cur_top = g2_top
    for k, (title, nrows) in enumerate([("第二轮", 5), ("第三轮", 4)]):
        gh = head_h + nrows * row_h + 20
        paste_9slice(layer, round_bg, 375, cur_top + gh / 2, 704, gh, 36, 40)
        paste_img(layer, arrow_down, 66, cur_top + 31 + 2, 38, 40)
        text(layer, 96, cur_top + 31 + 2, title, 30, (255, 252, 246, 255), anchor="lm", bold=True, shadow=(0, 1, (10, 4, 4, 160)))
        text(layer, 719, cur_top + 31 - 3, "剩余钻石", 21, (238, 228, 214, 255), anchor="rm")
        paste_img(layer, sep, 375, cur_top + 62, 645, 1)
        for i in range(nrows):
            nm, dec, act, rem = PAIPU_ROWS[i % len(PAIPU_ROWS)]
            rtop = cur_top + 62 + i * row_h; rcy = rtop + row_h / 2
            text(layer, 58, rcy, nm, 24, (248, 246, 240, 255), anchor="lm")
            paste_img(layer, badge_img(dec), 420.5, rcy, 58, 36)
            text(layer, 540, rcy, act, 24, (248, 246, 240, 255))
            text(layer, 660, rcy, rem, 24, (248, 246, 240, 255))
            paste_img(layer, sep, 375, rtop + row_h, 645, 1)
        cur_top += gh + 16
    crop = layer.crop((0, int(view_top * S), W * S, int(min(H, view_bottom) * S)))
    cv.alpha_composite(crop, (0, int(view_top * S)))
    # 底部 tabs
    ops_cy = H - 292
    paste(cv, "settle_tab_hg_off_v19", 209, ops_cy, 338, 104)
    paste(cv, "settle_tab_pp_on_v19", 543, ops_cy - 2, 332, 108)
    py = H - 183
    for cx, nm in [(82, "settle_pg_first_v19"), (182, "settle_pg_prev_v19"), (568, "settle_pg_next_v19"), (669, "settle_pg_last_v19")]:
        paste(cv, nm, cx, py, 84, 84)
    paste(cv, "settle_page_pill_v19", 375, py, 278, 76)
    text(cv, 375, py, page, 30, (252, 248, 240, 255), bold=True, shadow=(0, 1, (8, 3, 4, 170)))
    paste(cv, "settle_page_dots_v19", 375, py + 60.5, 68, 24)


def render(H, which):
    cv = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 255))
    if which == "huigu":
        draw_review(cv, H)
    else:
        draw_paipu(cv, H)
    return cv.resize((W, H), Image.LANCZOS)


def side_by_side(ref_path, prev, out_path):
    ref = Image.open(ref_path).convert("RGBA").resize((W, 1624), Image.LANCZOS)
    canvas = Image.new("RGBA", (W * 2 + 12, 1624), (24, 24, 24, 255))
    canvas.paste(ref, (0, 0)); canvas.paste(prev, (W + 12, 0))
    canvas.convert("RGB").save(out_path)


if __name__ == "__main__":
    hg16 = render(1624, "huigu"); hg16.convert("RGB").save(os.path.join(OUTD, "05-牌局回顾V19-1624.png"))
    hg13 = render(1334, "huigu"); hg13.convert("RGB").save(os.path.join(OUTD, "05-牌局回顾V19-1334.png"))
    pp16 = render(1624, "paipu"); pp16.convert("RGB").save(os.path.join(OUTD, "06-文字牌谱V19-1624.png"))
    pp13 = render(1334, "paipu"); pp13.convert("RGB").save(os.path.join(OUTD, "06-文字牌谱V19-1334.png"))
    side_by_side(os.path.join(SRC, "ref_huigu.jpg"), hg16, os.path.join(OUTD, "07-对照-牌局回顾V19.png"))
    side_by_side(os.path.join(SRC, "ref_paipu.jpg"), pp16, os.path.join(OUTD, "08-对照-文字牌谱V19.png"))
    print("done")