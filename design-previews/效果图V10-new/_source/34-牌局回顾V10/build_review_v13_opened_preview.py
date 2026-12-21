# -*- coding: utf-8 -*-
"""新版牌局回顾 + 文字牌谱 落地预览（使用正式切图与 Prefab 同款坐标，按 IMG_5162/5163 1:1）。"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = "/Volumes/SSD/qing"
ASSETS = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
DEC = os.path.join(ROOT, "assets/resources/other/牌谱")
OUTD = os.path.join(ROOT, "design-previews/效果图V10-new/34-牌局回顾V10")
FONT = os.path.join(ROOT, "assets/font/PingFF.ttf")
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"
S = 2
W = 750
os.makedirs(OUTD, exist_ok=True)


def A(name):
    return Image.open(os.path.join(ASSETS, name + ".png")).convert("RGBA")


def fnt(sz, bold=False):
    return ImageFont.truetype(HEITI if bold else FONT, int(round(sz * S)), index=1 if bold else 0)


def paste(cv, name, x, y, w, h):
    im = A(name).resize((int(round(w * S)), int(round(h * S))), Image.LANCZOS)
    cv.alpha_composite(im, (int(round(x * S)), int(round(y * S))))


def paste_center(cv, name, cx, cy, w, h):
    paste(cv, name, cx - w / 2, cy - h / 2, w, h)


def paste_img(cv, im, cx, cy, w, h):
    im2 = im.resize((int(round(w * S)), int(round(h * S))), Image.LANCZOS)
    cv.alpha_composite(im2, (int(round((cx - w / 2) * S)), int(round((cy - h / 2) * S))))


def text(cv, x, y, s, sz, col, anchor="mm", bold=False, shadow=None):
    d = ImageDraw.Draw(cv)
    f = fnt(sz, bold)
    if shadow:
        ox, oy, sc = shadow
        d.text((x * S + ox * S, y * S + oy * S), s, font=f, fill=sc, anchor=anchor)
    d.text((x * S, y * S), s, font=f, fill=col, anchor=anchor)


def avatar(cv, idx, cx, cy, dsize):
    p = os.path.join(ROOT, f"assets/resources/avatars/头像0{idx}.png")
    if not os.path.exists(p):
        p = os.path.join(ROOT, "assets/resources/avatars/头像1.png")
    im = Image.open(p).convert("RGBA")
    w, h = im.size; m = min(w, h)
    im = im.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2)).resize((int(dsize * S), int(dsize * S)), Image.LANCZOS)
    mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).ellipse((0, 0, im.size[0] - 1, im.size[1] - 1), fill=255)
    cv.paste(im, (int(round((cx - dsize / 2) * S)), int(round((cy - dsize / 2) * S))), mask)


def card_face(cv, fn, cx, cy, w=63, h=84):
    im = Image.open(os.path.join(ROOT, "assets/resources/pk2", fn + ".png")).convert("RGBA")
    paste_img(cv, im, cx, cy, w, h)


def card_back(cv, cx, cy, w=60, h=84):
    im = Image.open(os.path.join(ROOT, "assets/resources/zuotype/牌背2.png")).convert("RGBA")
    paste_img(cv, im, cx, cy, w, h)


def line(cv, cx, cy, col, w=38, h=6):
    d = ImageDraw.Draw(cv)
    d.rounded_rectangle(((cx - w / 2) * S, (cy - h / 2) * S, (cx + w / 2) * S, (cy + h / 2) * S), int(h * S / 2), fill=col)


def diamond(cv, cx, cy, r, color, outline=None, lw=0.6):
    d = ImageDraw.Draw(cv)
    pts = [(cx * S, (cy - r) * S), ((cx + r) * S, cy * S), (cx * S, (cy + r) * S), ((cx - r) * S, cy * S)]
    d.polygon(pts, fill=color)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=max(1, int(lw * S)))


def draw_panel_bg(cv, H):
    ph = H - 37
    bg = A("review_bg_ingame_v10").resize((646 * S, int(ph * S)), Image.LANCZOS)
    cv.alpha_composite(bg, (104 * S, 0))


def draw_header(cv):
    paste(cv, "review_title_bg_ingame_v10", 188, 99, 184, 68)
    paste(cv, "review_close_v10", 125.5, 107, 52, 52)
    paste(cv, "review_mode_badge_v10", 576, 112, 148, 44)


def draw_tabs(cv, H, active):
    ty = H - 178 - 74
    for nm, cx, on_sf, off_sf, is_on in [
        ("牌局回顾", 284, "review_tab_huigu_on_v10", "review_tab_huigu_off_v10", active == "huigu"),
        ("文字牌谱", 574, "review_tab_paipu_on_v10", "review_tab_paipu_off_v10", active == "paipu"),
    ]:
        paste_center(cv, on_sf if is_on else off_sf, cx, ty + 37, 274, 74)


def draw_pager(cv, H, page_txt):
    SC = 0.91
    py = H - 108
    for rx, nm in [(-291.33 * SC, "review_pg_first_v13"), (-193.33 * SC, "review_pg_prev_v13"),
                   (192.67 * SC, "review_pg_next_v13"), (291.0 * SC, "review_pg_last_v13")]:
        paste_center(cv, nm, 427 + rx, py, 100 * SC, 100 * SC)
    paste_center(cv, "review_page_pill_v13", 427 + 0.33 * SC, py + 11.67 * SC, 298 * SC, 119.33 * SC)
    text(cv, 427, py - 4.67 * SC, page_txt, 33, (239, 204, 162, 255), bold=True)


def draw_review(cv, H, rows, opened=False):
    draw_header(cv)
    # 奖池信息条 594x64 @ (131,188)
    paste(cv, "review_infobar_v10", 131, 188, 594, 64)
    text(cv, 400, 220, "奖池", 28, (244, 236, 224, 255))
    text(cv, 595, 220, "芒果", 28, (244, 236, 224, 255), anchor="lm")
    text(cv, 650, 220, "400", 28, (244, 236, 224, 255), anchor="lm")
    # 列表 594x180，顶 275，间距 18
    top = 275; rowh = 180; gap = 18
    layer = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    for i, row in enumerate(rows):
        rt = top + i * (rowh + gap); rc_y = rt + rowh / 2; rc_x = 428.0
        paste_center(layer, row["bg"], rc_x, rc_y, 594, 180)
        av_cx = rc_x - 233; av_cy = rc_y - 33
        avatar(layer, row["av"], av_cx, av_cy, 86)
        paste_center(layer, "review_avatar_frame_v10", av_cx, av_cy, 94, 94)
        if row.get("dealer"):
            paste_center(layer, "review_dealer_badge_v10", av_cx - 30, av_cy - 30, 36, 36)
        st_sf = "review_badge_open_v10" if row["state"] == "开牌" else "review_badge_discard_v10"
        paste_center(layer, st_sf, rc_x - 232, rc_y + 24, 68, 26)
        text(layer, rc_x - 230, rc_y + 56, row["name"], 24, (250, 242, 230, 255))
        if row.get("cards") == "back":
            card_back(layer, rc_x - 73.5 - 39, rc_y - 5)
            card_back(layer, rc_x - 73.5 + 39, rc_y - 5)
        elif row.get("cards"):
            xs = [rc_x - 73.5 - 39, rc_x - 73.5 + 39, rc_x + 91 - 39, rc_x + 91 + 39]
            for k, fn in enumerate(row["cards"]):
                card_face(layer, fn, xs[k], rc_y - 5)
            for k, col in row.get("lines", {}).items():
                line(layer, xs[int(k)], rc_y + 54, col)
            text(layer, rc_x - 72, rc_y - 69, row["types"][0], 19, (248, 236, 220, 255))
            text(layer, rc_x + 91.4, rc_y - 69, row["types"][1], 19, (248, 236, 220, 255))
        scol = (100, 235, 168, 255) if row["score"].startswith("-") else ((255, 216, 128, 255) if row["score"].startswith("+") else (250, 242, 230, 255))
        text(layer, rc_x + 242.5, rc_y - 16.5, row["score"], 40, scol)
        text(layer, rc_x + 242.5, rc_y + 29.5, row["bet"], 19, (242, 234, 222, 255))
    list_bottom = H - 345
    clip = layer.crop((0, int(top * S), W * S, int(list_bottom * S)))
    cv.alpha_composite(clip, (0, int(top * S)))
    # 翻牌提示 / 按钮：底锚定（对应 V13 prefab：提示 left120.7 bottom293.7，按钮 right15 bottom282）
    paste_center(cv, "review_flip_tip_v13", 120.7 + 171.5, H - 267.7 - 38.5, 343, 77)
    fcx, fcy = 635, H - 256 - 48
    if opened:
        # 已翻牌态：深红底图（含烘焙「翻牌」+ 分隔线），整体透明度 200，副文案「已翻牌」
        im = A("review_flip_btn_opened_v13").copy()
        a = im.getchannel("A").point(lambda v: int(v * 200 / 255))
        im.putalpha(a)
        paste_img(cv, im, fcx, fcy, 200, 96)
        text(cv, fcx + 3.5, fcy + 15.3, "已翻牌", 17, (249, 231, 200, 255), bold=True)
    else:
        paste_center(cv, "review_flip_btn_v13", fcx, fcy, 200, 96)
        paste_center(cv, "review_flip_gem_v13", fcx - 34, fcy + 11.7, 16, 16)
        text(cv, fcx + 7.8, fcy - 15, "翻牌", 23, (247, 208, 94, 255), bold=True)
        text(cv, fcx + 12.7, fcy + 11.7, "500钻", 22, (245, 202, 76, 255), bold=True)
    draw_tabs(cv, H, "huigu")
    draw_pager(cv, H, "13 / 91")


def dec_badge(cv, ch, cx, cy):
    im = Image.open(os.path.join(DEC, ch + ".png")).convert("RGBA")
    paste_img(cv, im, cx, cy, 56, 44)


def circle_ring(cv, cx, cy, color, size=64):
    im = A("review_paipu_ring_v10").resize((size * S, size * S), Image.LANCZOS)
    a = np.array(im).astype(np.float32)
    for k in range(3):
        a[..., k] = a[..., k] * color[k] / 255.0
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    cv.alpha_composite(out, (int((cx - size / 2) * S), int((cy - size / 2) * S)))


def draw_round_box(cv, x, y, w, h):
    src = A("review_round_bg_v10")
    cap = 54; lcap = 52
    W2, H2 = int(w * S), int(h * S)
    out = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    top = src.crop((0, 0, src.width, cap))
    bot = src.crop((0, src.height - cap, src.width, src.height))
    mid = src.crop((0, cap, src.width, src.height - cap))

    def stretch_h(im, outw):
        a = im.crop((0, 0, lcap, im.height)); b = im.crop((lcap, 0, im.width - lcap, im.height)); c = im.crop((im.width - lcap, 0, im.width, im.height))
        r = Image.new("RGBA", (outw, im.height), (0, 0, 0, 0))
        r.paste(a, (0, 0))
        if outw > 2 * lcap:
            r.paste(b.resize((outw - 2 * lcap, im.height), Image.LANCZOS), (lcap, 0))
        r.paste(c, (outw - lcap, 0))
        return r

    out.paste(stretch_h(top, W2), (0, 0))
    if H2 > 2 * cap:
        out.paste(stretch_h(mid, W2).resize((W2, H2 - 2 * cap), Image.LANCZOS), (0, cap))
    out.paste(stretch_h(bot, W2), (0, H2 - cap))
    cv.alpha_composite(out, (int(x * S), int(y * S)))


def draw_paipu(cv, H):
    draw_header(cv)
    # 文字信息条 600x68 @ (125,178)
    paste(cv, "review_infobar_text_v10", 125, 178, 600, 68)
    text(cv, 188, 212, "第 5 局", 28, (252, 224, 158, 255), anchor="lm", bold=True)
    text(cv, 328, 212, "文字牌谱", 26, (248, 240, 226, 255), anchor="lm")
    text(cv, 702, 212, "1 轮 · 5 条", 24, (244, 236, 224, 255), anchor="rm")
    rows = [
        ("月色黯然", "ID 282026", 1, "弃", "20", "1320", (236, 178, 96)),
        ("贪了杯", "ID 253372", 4, "跟", "380", "0", (182, 76, 242)),
        ("清欢", "ID 939927", 3, "跟", "380", "0", (182, 76, 242)),
        ("不羁的风", "ID 762779", 2, "弃", "20", "360", (236, 160, 96)),
        ("月色黯然", "ID 282026", 1, "弃", "20", "1320", (236, 140, 96)),
    ]
    box_x, box_w = 125, 599
    top = 268; head_h = 56; rowh = 60
    g1h = head_h + len(rows) * rowh
    draw_round_box(cv, box_x, top, box_w, g1h)
    # header
    diamond(cv, 156.5, top + 30, 5.6, (252, 226, 166, 255), outline=(255, 242, 204, 255), lw=0.6)
    text(cv, 187, top + 31, "第一轮", 26, (252, 224, 158, 255), anchor="lm", bold=True)
    for cx, s in [(420, "决策"), (530, "操作"), (671, "剩余筹码")]:
        text(cv, cx, top + 30, s, 22, (246, 238, 226, 255))
    for i, (nm, uid, av, dec, act, rem, col) in enumerate(rows):
        ry = top + head_h + i * rowh + rowh / 2
        # 分隔线
        d = ImageDraw.Draw(cv)
        if i > 0:
            d.line([(141 * S, (ry - 30) * S), (710 * S, (ry - 30) * S)], fill=(130, 108, 86, 40), width=S)
        d.rounded_rectangle(((140 - 2) * S, (ry - 19) * S, (140 + 2) * S, (ry + 19) * S), int(2 * S), fill=col + (255,))
        avatar(cv, av, 180.5, ry, 58)
        circle_ring(cv, 180.5, ry, col)
        text(cv, 221, ry - 9, nm, 25, (250, 242, 232, 255), anchor="lm")
        text(cv, 221, ry + 14, uid, 15, (172, 160, 148, 255), anchor="lm")
        dec_badge(cv, dec, 422, ry)
        text(cv, 529, ry, act, 23, (232, 224, 214, 255))
        text(cv, 704, ry, rem, 23, (250, 242, 232, 255), anchor="rm")
    # 第二轮 / 第三轮折叠
    for i, (label, y0) in enumerate([("第二轮", top + g1h + 21), ("第三轮", top + g1h + 21 + 54 + 21)]):
        draw_round_box(cv, box_x, y0, box_w, 54)
        text(cv, 187, y0 + 27, "▶ " + label, 24, (252, 224, 158, 255), anchor="lm", bold=True)
        for cx, s in [(420, "决策"), (530, "操作"), (671, "剩余筹码")]:
            text(cv, cx, y0 + 27, s, 22, (246, 238, 226, 255))
    draw_tabs(cv, H, "paipu")
    draw_pager(cv, H, "5 / 72")


def render(H, kind, outname):
    bgp = os.path.join(ROOT, "design-previews/效果图V10-new/18-桌面元素重设计/01-桌面元素-实机效果.png")
    cv = Image.open(bgp).convert("RGBA").resize((W * S, H * S), Image.LANCZOS)
    draw_panel_bg(cv, H)
    review_rows = [
        dict(name="不羁的风", av=2, bg="review_row_open_v10", state="开牌", score="0", bet="下注:440",
             types=["4点", "地礼"], cards=["0_4a", "1_10a", "2_2a", "3_8a"], lines={1: (255, 78, 86, 255), 2: (248, 214, 72, 255), 3: (248, 214, 72, 255)}),
        dict(name="月色黯然", av=1, bg="review_row_discard_v10", state="弃牌", score="-20", bet="下注:20", dealer=True, cards="back"),
        dict(name="贪了杯", av=4, bg="review_row_open_v10", state="开牌", score="+440", bet="下注:440",
             types=["4点", "5点"], cards=["3_12a", "0_4a", "2_10a", "3_5a"], lines={0: (248, 214, 72, 255), 2: (255, 78, 86, 255), 3: (248, 214, 72, 255)}),
        dict(name="清欢", av=3, bg="review_row_discard_v10", state="弃牌", score="-20", bet="下注:20", cards="back"),
    ]
    if kind == "review":
        draw_review(cv, H, review_rows)
    elif kind == "review_opened":
        draw_review(cv, H, review_rows, opened=True)
    else:
        draw_paipu(cv, H)
    out = cv.resize((W, H), Image.LANCZOS).convert("RGB")
    out.save(os.path.join(OUTD, outname), quality=95)
    print("saved", outname, out.size)


if __name__ == "__main__":
    for H in (1624, 1334):
        render(H, "review", f"01-牌局回顾V13-{H}.png")
        render(H, "paipu", f"02-文字牌谱V13-{H}.png")
        render(H, "review_opened", f"04-牌局回顾V13-已翻牌-{H}.png")
