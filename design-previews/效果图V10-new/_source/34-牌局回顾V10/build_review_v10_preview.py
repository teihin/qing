# -*- coding: utf-8 -*-
"""合成 34-牌局回顾V10 落地预览（750x1624 / 750x1334），使用正式切图与 Prefab 布局参数。"""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
OUTD = os.path.join(ROOT, "design-previews/效果图V10-new/34-牌局回顾V10")
ASSETS = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"
os.makedirs(OUTD, exist_ok=True)
S = 2


def A(name):
    return Image.open(os.path.join(ASSETS, name + ".png")).convert("RGBA")


def font(sz, heiti=False):
    return ImageFont.truetype(HEITI if heiti else FONT, int(round(sz * S)), index=1 if heiti else 0)


def paste(cv, name, x, y, w=None, h=None):
    im = A(name)
    if w is not None:
        im = im.resize((int(round(w * S)), int(round(h * S))), Image.LANCZOS)
    cv.alpha_composite(im, (int(round(x * S)), int(round(y * S))))


def paste_center(cv, name, cx, cy, w, h):
    paste(cv, name, cx - w / 2, cy - h / 2, w, h)


def text(cv, x, y, s, sz, color, anchor="mm", heiti=False, shadow=None):
    d = ImageDraw.Draw(cv)
    f = font(sz, heiti)
    if shadow:
        ox, oy, scol = shadow
        d.text((x * S + ox * S, y * S + oy * S), s, font=f, fill=scol, anchor=anchor)
    d.text((x * S, y * S), s, font=f, fill=color, anchor=anchor)


def avatar_circle(cv, idx, cx, cy, dsize):
    im = Image.open(os.path.join(ROOT, f"assets/resources/avatars/头像0{idx}.png")).convert("RGBA")
    # cover crop to square
    w, h = im.size
    m = min(w, h)
    im = im.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2)).resize((int(dsize * S), int(dsize * S)), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, im.size[0] - 1, im.size[1] - 1), fill=255)
    cv.paste(im, (int(round((cx - dsize / 2) * S)), int(round((cy - dsize / 2) * S))), mask)


def card_face(cv, fname, cx, cy, w=78, h=108):
    im = Image.open(os.path.join(ROOT, "assets/resources/pk2", fname + ".png")).convert("RGBA")
    im = im.resize((int(w * S), int(h * S)), Image.LANCZOS)
    cv.alpha_composite(im, (int(round((cx - w / 2) * S)), int(round((cy - h / 2) * S))))


def card_back(cv, cx, cy, w=78, h=108):
    im = Image.open(os.path.join(ROOT, "assets/resources/zuotype/牌背2.png")).convert("RGBA").resize((int(w * S), int(h * S)), Image.LANCZOS)
    cv.alpha_composite(im, (int(round((cx - w / 2) * S)), int(round((cy - h / 2) * S))))


def draw_round_line(cv, cx, cy, color, w=42, h=6):
    d = ImageDraw.Draw(cv)
    r = h * S / 2
    x0, y0 = (cx - w / 2) * S, (cy - h / 2) * S
    x1, y1 = (cx + w / 2) * S, (cy + h / 2) * S
    d.rounded_rectangle((x0, y0, x1, y1), radius=int(r), fill=color)


def render(H, outname):
    W = 750
    cv = Image.new("RGBA", (W * S, H * S), (5, 5, 7, 255))
    # 背景：1624 原图；1334 等比压缩
    bg = A("review_bg_ingame_v10").resize((W * S, H * S), Image.LANCZOS)
    cv.alpha_composite(bg, (0, 0))

    # 顶部
    paste(cv, "review_close_v10", 26, 88, 60, 60)
    paste(cv, "review_title_bg_ingame_v10", 0, 0, 750, 162)
    paste(cv, "review_mode_badge_v10", 446, 91, 276, 50)

    # 信息条
    paste(cv, "review_infobar_v10", 25, 179, 700, 68)
    paste(cv, "review_rule_v10", 45.5, 211.5, 30, 5)
    # 染色横线（白色底图）
    d = ImageDraw.Draw(cv)
    # 重新按染色粘贴横线
    def tinted_paste(name, x, y, w, h, col):
        im = A(name).resize((int(w * S), int(h * S)), Image.LANCZOS)
        arr = list(im.getdata())
        im2 = Image.new("RGBA", im.size)
        im2.putdata([(col[0], col[1], col[2], a) for (r, g, b, a) in arr])
        cv.alpha_composite(im2, (int(x * S), int(y * S)))
    # 覆盖刚才未染色线
    cv.paste(bg.crop((int(40 * S), int(208 * S), int(80 * S), int(220 * S))), (int(40 * S), int(208 * S)))
    tinted_paste("review_rule_v10", 45.5, 211.5, 30, 5, (244, 208, 70))
    tinted_paste("review_rule_v10", 167.5, 211.5, 30, 5, (238, 52, 54))
    text(cv, 109, 214, "底牌", 24, (244, 232, 216, 255))
    text(cv, 231, 214, "尾飞", 24, (244, 232, 216, 255))
    text(cv, 336, 215, "奖池", 24, (242, 228, 210, 255), anchor="lm")
    text(cv, 393, 215, "0", 32, (255, 230, 164, 255), anchor="lm")
    text(cv, 571, 215, "芒果", 24, (242, 228, 210, 255), anchor="lm")
    text(cv, 622, 215, "200", 32, (255, 236, 190, 255), anchor="lm")

    # 列表可视区域
    list_top = 272
    list_bottom = H - 432

    rows = [
        dict(name="洛子霜", av=1, bg="review_row_discard_v10", ring="review_avatar_ring_discard_v10", dealer=False,
             state="discard", score="-20", score_col=(96, 226, 156, 255), bet="下注:20", cards="back2",
             types=None, lines=[]),
        dict(name="沈子川", av=2, bg="review_row_dealer_v10", ring="review_avatar_frame_v10", dealer=True,
             state="discard", score="-20", score_col=(96, 226, 156, 255), bet="下注:20", cards="back2",
             types=None, lines=[]),
        dict(name="陆野竹", av=3, bg="review_row_open_v10", ring="review_avatar_ring_open_v10", dealer=False,
             state="open", score="+140", score_col=(255, 216, 128, 255), bet="下注:200",
             cards=["0_7a", "0_12a", "2_12a", "3_8a"], types=["3点", "天杠"], lines=[0, 1, 2]),
        dict(name="欲望失宠", av=4, bg="review_row_open_v10", ring="review_avatar_ring_open_v10", dealer=False,
             state="open", score="+120", score_col=(255, 216, 128, 255), bet="下注:60",
             cards=["2_2a", "1_11a", "1_5a", "2_10a"], types=["3点", "5点"], lines=[0, 1, 2]),
    ]

    rows_layer = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    for i, row in enumerate(rows):
        rt = list_top + i * 229
        rc = rt + 107
        paste(rows_layer, row["bg"], 25 - 16, rt - 16, 732, 246)
        if row["types"]:
            text(rows_layer, 295, rc - 75, row["types"][0], 26, (255, 248, 240, 255))
            text(rows_layer, 495.5, rc - 75, row["types"][1], 26, (255, 248, 240, 255))
        if row["cards"] == "back2":
            card_back(rows_layer, 295 - 47, rc + 1)
            card_back(rows_layer, 295 + 47, rc + 1)
        else:
            xs = [295 - 47, 295 + 47, 495.5 - 47, 495.5 + 47]
            for k, fn in enumerate(row["cards"]):
                card_face(rows_layer, fn, xs[k], rc + 1)
            for k in row["lines"]:
                col = (255, 78, 86, 255) if k == 1 else (248, 214, 72, 255)
                draw_round_line(rows_layer, xs[k], rc + 69, col)
        avatar_circle(rows_layer, row["av"], 106, rc - 31, 88)
        paste_center(rows_layer, row["ring"], 106, rc - 31, 104, 104)
        if row["dealer"]:
            paste_center(rows_layer, "review_dealer_badge_v10", 65, rc - 67, 38, 38)
        st_name = {"discard": "review_badge_discard_v10", "open": "review_badge_open_v10", "rest": "review_badge_rest_v10"}[row["state"]]
        paste_center(rows_layer, st_name, 106, rc + 36, 80, 30)
        text(rows_layer, 106, rc + 73, row["name"], 24, (255, 246, 240, 255))
        text(rows_layer, 655, rc - 14, row["score"], 46, row["score_col"])
        text(rows_layer, 655, rc + 41, row["bet"], 24, (242, 224, 214, 255))

    # 列表 Mask：只显示 top272..bottom 区间
    lb_px = int(list_bottom * S)
    rows_clip = rows_layer.crop((0, int(list_top * S), W * S, lb_px))
    cv.alpha_composite(rows_clip, (0, int(list_top * S)))

    # 底部控件（按 bottom 锚定）
    # 翻牌提示
    tip_c = H - 389 - 14
    text(cv, 43, tip_c, "翻牌可查看本局全部底牌", 20, (226, 214, 204, 255), anchor="lm")
    # 翻牌按钮
    fx, fy = 750 - 32 - 126, H - 371 - 54
    paste(cv, "review_flip_btn_v10", fx, fy, 126, 54)
    text(cv, fx + 63, fy + 17, "翻牌", 26, (255, 246, 232, 255))
    paste_center(cv, "review_flip_gem_v10", fx + 63 - 30, fy + 27 + 14, 12, 12)
    text(cv, fx + 63 + 8, fy + 27 + 14, "500钻", 18, (255, 228, 176, 255))
    # Tabs
    ty = H - 263 - 44
    paste(cv, "review_tab_huigu_on_v10", 375 - 162 - 156, ty - 44, 312, 88)
    paste(cv, "review_tab_paipu_off_v10", 375 + 162 - 156, ty - 44, 312, 88)
    # 分页
    py = H - 147 - 38
    for cx, nm in [(78, "review_pg_first_ingame_v10"), (180, "review_pg_prev_ingame_v10"), (570, "review_pg_next_ingame_v10"), (672, "review_pg_last_ingame_v10")]:
        paste_center(cv, nm, cx, py, 72, 72)
    paste_center(cv, "review_page_pill_ingame_v10", 375, py, 282, 68)
    text(cv, 375, py, "75 / 75", 34, (255, 240, 216, 255))
    # 页脚
    paste_center(cv, "review_footer_deco_v10", 375, H - 98 - 10, 366, 20)

    out = cv.resize((W, H), Image.LANCZOS).convert("RGB")
    out.save(os.path.join(OUTD, outname), quality=95)
    print("saved", outname, out.size)


render(1624, "02-实机落地-1624.png")
render(1334, "03-实机落地-1334.png")