# -*- coding: utf-8 -*-
"""新版牌局回顾 + 文字牌谱（按 2026-12-20 参考图 IMG_5162/5163 逐像素重做）。
输出 2x PNG 到 assets/V10/20-牌局回顾与文字牌谱/（同名覆盖保留 UUID/sf），
牌谱决策徽章覆盖 assets/resources/other/牌谱/ 并新增 弃.png。"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = "/Volumes/SSD/qing"
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
sys.path.insert(0, os.path.join(ROOT, "design-previews/效果图V10-new/_source"))
from v10_redraw_utils import (S, canvas, vgrad, draw_grad_text, text_on, diamond, radial_glow, write_asset, FONT)

OUT = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
DEC_OUT = os.path.join(ROOT, "assets/resources/other/牌谱")
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"
BORDER = [(0.0, (172, 154, 136, 225)), (0.45, (118, 102, 88, 195)), (1.0, (156, 136, 116, 215))]
GOLD_BORDER = [(0.0, (236, 204, 150, 235)), (0.5, (150, 118, 72, 205)), (1.0, (206, 168, 108, 225))]


def heiti(size):
    return ImageFont.truetype(HEITI, int(round(size * S)), index=1)


def rmask(w, h, r, corners=(True, True, True, True)):
    m = Image.new("L", (int(round(w * S)), int(round(h * S))), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, int(round(w * S)) - 1, int(round(h * S)) - 1), int(round(r * S)), fill=255, corners=corners)
    return m


def rrect_layer(w, h, r, base_stops, border_stops=None, bw=1.2, corners=(True, True, True, True), top_hi=False, glow=None):
    """逻辑尺寸 w,h 的圆角面板 RGBA（2x），支持外发光 glow=(color, alpha, blur)。"""
    W, H = int(round(w * S)), int(round(h * S))
    pad = int(round((glow[2] * 3) * S)) if glow else 0
    total = Image.new("RGBA", (W + pad * 2, H + pad * 2), (0, 0, 0, 0))
    if glow:
        gm = Image.new("RGBA", total.size, (0, 0, 0, 0))
        ImageDraw.Draw(gm).rounded_rectangle((pad, pad, pad + W - 1, pad + H - 1), int(round(r * S)),
                                             outline=glow[0] + (glow[1],), width=max(1, int(1.8 * S)), corners=corners)
        total.alpha_composite(gm.filter(ImageFilter.GaussianBlur(glow[2] * S)))
    m = rmask(w, h, r, corners)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lay.paste(vgrad(W, H, base_stops), (0, 0), m)
    if top_hi:
        hi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(hi).rounded_rectangle((int(1.2 * S), int(1.0 * S), W - int(1.2 * S), H - int(1.0 * S)),
                                             max(1, int(round((r - 1) * S))), outline=(255, 240, 220, 26), width=1, corners=corners)
        lay.alpha_composite(Image.composite(hi, Image.new("RGBA", (W, H), (0, 0, 0, 0)), m))
    if border_stops:
        bm = Image.new("L", (W, H), 0)
        ImageDraw.Draw(bm).rounded_rectangle((0, 0, W - 1, H - 1), int(round(r * S)), outline=255,
                                             width=max(1, int(bw * S)), corners=corners)
        bd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd.paste(vgrad(W, H, border_stops), (0, 0), bm)
        lay.alpha_composite(bd)
    total.alpha_composite(lay, (pad, pad))
    return total, pad


def grad_text_img(txt, fs, target_w, target_h, grad=((255, 250, 232), (244, 204, 132), (212, 152, 74)), bold=True):
    """渲染粗体渐变文字并精确缩放到目标逻辑尺寸（处理参考图的窄体美术字）。"""
    f = ImageFont.truetype(HEITI, int(round(fs * S)), index=1)
    tmp = Image.new("L", (int(fs * S * len(txt) * 1.4) + 40, int(fs * S * 1.8) + 40), 0)
    ImageDraw.Draw(tmp).text((20, 20), txt, font=f, fill=255)
    bb = tmp.getbbox()
    tmp = tmp.crop(bb)
    Wt, Ht = int(round(target_w * S)), int(round(target_h * S))
    tmp = tmp.resize((Wt, Ht), Image.LANCZOS)
    arr = np.zeros((Ht, Wt, 4), dtype=np.uint8)
    for y in range(Ht):
        t = y / max(1, Ht - 1)
        if t < 0.5:
            k = t / 0.5; c = [int(grad[0][i] + (grad[1][i] - grad[0][i]) * k) for i in range(3)]
        else:
            k = (t - 0.5) / 0.5; c = [int(grad[1][i] + (grad[2][i] - grad[1][i]) * k) for i in range(3)]
        arr[y, :, 0] = c[0]; arr[y, :, 1] = c[1]; arr[y, :, 2] = c[2]
    arr[..., 3] = np.array(tmp)
    return Image.fromarray(arr, "RGBA")


def gen_bg():
    w, h = 646, 1587
    W, H = int(w * S), int(h * S)
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    corners = (True, False, False, True)
    m = rmask(w, h, 26, corners=corners)
    # 半透黑玻璃底（可透出后方牌桌）
    base = vgrad(W, H, [(0.0, (15, 7, 10, 248)), (0.30, (8, 5, 7, 246)), (0.72, (6, 4, 6, 246)), (1.0, (9, 4, 6, 248))])
    cv.paste(base, (0, 0), m)
    # 红色光效：左上红晕、顶部斜向红激光、中部红晕、右下大弧、底部红晕
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    radial_glow(deco, 0, 20, 220, 180, (190, 16, 30), 130)
    radial_glow(deco, 60, 1470, 240, 180, (190, 18, 32), 120)
    radial_glow(deco, 620, 420, 240, 300, (160, 18, 26), 75)
    radial_glow(deco, 640, 1510, 360, 280, (180, 16, 28), 110)
    d = ImageDraw.Draw(deco)
    # 顶部斜向激光（从右上向左下）
    d.polygon([(430 * S, -10 * S), (520 * S, -10 * S), (90 * S, 195 * S), (20 * S, 195 * S)], fill=(210, 22, 38, 46))
    # 右下大弧
    deco2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco2)
    dd.arc((420 * S, 1180 * S, 1360 * S, 2080 * S), 188, 272, fill=(230, 30, 46, 150), width=int(16 * S))
    deco = Image.alpha_composite(deco.filter(ImageFilter.GaussianBlur(16 * S)), deco2.filter(ImageFilter.GaussianBlur(18 * S)))
    # 激光亮芯
    core = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    cd.line([(456 * S, -4 * S), (96 * S, 181 * S)], fill=(255, 120, 130, 220), width=int(2.6 * S))
    cd.line([(410 * S, 6 * S), (160 * S, 136 * S)], fill=(255, 238, 238, 235), width=int(1.1 * S))
    cd.arc((426 * S, 1186 * S, 1354 * S, 2074 * S), 196, 264, fill=(255, 96, 104, 215), width=int(2.6 * S))
    cd.arc((470 * S, 1239 * S, 1298 * S, 2034 * S), 200, 250, fill=(255, 210, 204, 220), width=int(1.2 * S))
    core = core.filter(ImageFilter.GaussianBlur(1.2 * S))
    for lay in (deco, core):
        cv.alpha_composite(Image.composite(lay, Image.new("RGBA", cv.size, (0, 0, 0, 0)), m))
    # 三点 •••（screen x 521/537/553, y=133.3 → local 417/433/449, 133.3）
    for dx in (417, 433, 449):
        radial_glow(cv, dx, 133.3, 8, 8, (255, 205, 120), 80)
        lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).ellipse(((dx - 4.3) * S, (133.3 - 4.3) * S, (dx + 4.3) * S, (133.3 + 4.3) * S), fill=(252, 226, 172, 255))
        cv.alpha_composite(lay)
    # 红色霓虹描边（左 / 上 / 底，右侧开放）
    ob = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ob)
    box = (1.2 * S, 1.2 * S, W - 1, H - 3 * S)
    od.rounded_rectangle(box, int(25 * S), outline=(255, 54, 72, 235), width=int(2.2 * S), corners=corners)
    ob_glow = ob.filter(ImageFilter.GaussianBlur(2.4 * S))
    ob_glow2 = ob.filter(ImageFilter.GaussianBlur(7 * S))
    cv.alpha_composite(ob_glow2)
    cv.alpha_composite(ob_glow)
    cv.alpha_composite(ob)
    # 亮芯
    hi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hi).rounded_rectangle((2.4 * S, 2.2 * S, W - 2, H - 4 * S), int(24 * S), outline=(255, 188, 176, 190), width=max(1, int(0.8 * S)), corners=corners)
    cv.alpha_composite(Image.composite(hi, Image.new("RGBA", cv.size, (0, 0, 0, 0)), m))
    # 内圈暗金细线
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle((4.5 * S, 4.2 * S, W - 3, H - 6 * S), int(22 * S), outline=(210, 160, 130, 42), width=max(1, int(0.8 * S)), corners=corners)
    cv.alpha_composite(Image.composite(hl, Image.new("RGBA", cv.size, (0, 0, 0, 0)), m))
    write_asset(OUT, "review_bg_ingame_v10", cv)


def gen_title():
    w, h = 184, 68
    cv = canvas(w, h)
    # 红底高亮条（screen y 154..164 → local 55..65, x 3..176）
    glow = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((4 * S, 56 * S, 175 * S, 62 * S), int(3 * S), fill=(255, 36, 46, 230))
    cv.alpha_composite(glow.filter(ImageFilter.GaussianBlur(4.2 * S)))
    lay = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle((5 * S, 58.2 * S, 174 * S, 61.2 * S), int(1.5 * S), fill=(255, 72, 60, 255))
    cv.alpha_composite(lay)
    # 标题字：目标 167x39，位于 canvas (4, 9)
    sh = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    sh.alpha_composite(grad_text_img("牌局回顾", 52, 167, 39, grad=((30, 10, 6), (30, 10, 6), (30, 10, 6))), (4 * S, int(9.6 * S)))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.2 * S)))
    t = grad_text_img("牌局回顾", 52, 167, 39)
    for dx, dy in ((0, 0), (0, 1), (1, 0)):
        cv.alpha_composite(t, (int((4 + dx * 0.55) * S), int((9 + dy * 0.55) * S)))
    write_asset(OUT, "review_title_bg_ingame_v10", cv)


def gen_close():
    cv = canvas(52, 52)
    lay, _ = rrect_layer(52, 52, 26, [(0.0, (24, 14, 15, 210)), (1.0, (10, 7, 9, 210))],
                         border_stops=[(0.0, (226, 190, 132, 235)), (1.0, (128, 96, 58, 215))], bw=1.3, top_hi=True)
    cv.alpha_composite(lay)
    d = ImageDraw.Draw(cv)
    c = 26; r = 9.2
    for p in [((c - r, c - r), (c + r, c + r)), ((c - r, c + r), (c + r, c - r))]:
        d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], fill=(252, 250, 246, 255), width=int(2.0 * S))
    write_asset(OUT, "review_close_v10", cv)


def gen_mode_badge():
    cv = canvas(148, 44)
    lay, _ = rrect_layer(148, 44, 22, [(0.0, (26, 16, 15, 215)), (1.0, (12, 8, 10, 215))],
                         border_stops=[(0.0, (206, 168, 112, 225)), (1.0, (128, 96, 58, 210))], bw=1.25)
    cv.alpha_composite(lay)
    diamond(cv, 19, 22, 4.8, (252, 226, 170, 255), outline=(255, 240, 200, 255), lw=0.6)
    text_on(cv, (88, 21.5), "地九王", 24, grad=[(0.0, (255, 246, 216, 255)), (1.0, (232, 186, 112, 255))], anchor="mm", font_path=HEITI)
    write_asset(OUT, "review_mode_badge_v10", cv)


def gen_infobar():
    # 牌局回顾奖池条 594x64
    cv = canvas(594, 64)
    lay, _ = rrect_layer(594, 64, 24, [(0.0, (20, 12, 14, 210)), (0.5, (11, 8, 10, 208)), (1.0, (8, 6, 8, 210))],
                         border_stops=BORDER, bw=1.2)
    cv.alpha_composite(lay)
    write_asset(OUT, "review_infobar_v10", cv)
    # 文字牌谱信息条 601x79（含菱形 + 分隔线）
    cv = canvas(601, 79)
    lay, _ = rrect_layer(601, 79, 26, [(0.0, (22, 13, 15, 214)), (0.5, (11, 8, 10, 212)), (1.0, (8, 6, 8, 214))],
                         border_stops=BORDER, bw=1.2)
    cv.alpha_composite(lay)
    diamond(cv, 32.2, 45.4, 5.8, (252, 226, 166, 255), outline=(255, 242, 204, 255), lw=0.6)
    ImageDraw.Draw(cv).line([(172.5 * S, 19 * S), (172.5 * S, 60 * S)], fill=(150, 128, 100, 175), width=int(1.3 * S))
    write_asset(OUT, "review_infobar_text_v10", cv)


def gen_rows():
    specs = [
        ("review_row_open_v10", [(0.0, (20, 12, 13, 152)), (0.5, (10, 7, 9, 146)), (1.0, (8, 6, 8, 152))]),
        ("review_row_dealer_v10", [(0.0, (22, 13, 13, 154)), (0.5, (10, 7, 9, 148)), (1.0, (8, 6, 8, 154))]),
        ("review_row_discard_v10", [(0.0, (16, 11, 13, 150)), (0.5, (9, 7, 10, 144)), (1.0, (7, 6, 9, 150))]),
    ]
    for name, base in specs:
        cv = canvas(594, 180)
        lay, _ = rrect_layer(594, 180, 18, base, border_stops=BORDER, bw=1.15, top_hi=False)
        cv.alpha_composite(lay)
        write_asset(OUT, name, cv)


def gen_avatar_rings():
    for name, hi, mid, lo in [
        ("review_avatar_frame_v10", (255, 242, 206), (226, 188, 118), (134, 98, 50)),
        ("review_avatar_ring_open_v10", (255, 242, 206), (226, 188, 118), (134, 98, 50)),
        ("review_avatar_ring_discard_v10", (238, 226, 208), (176, 160, 140), (98, 86, 70)),
    ]:
        cv = canvas(94, 94)
        W, H = cv.size
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        cx = cy = (94 / 2) * S
        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        outer = 46.5 * S; inner = 41.2 * S
        t = np.clip(((xx - (cx - 46 * S)) * 0.5 + (yy - (cy - 46 * S)) * 0.5) / (92 * S), 0, 1)
        arr = np.zeros((H, W, 4), dtype=np.uint8)
        for ch in range(3):
            arr[..., ch] = (hi[ch] + (lo[ch] - hi[ch]) * t).astype(np.uint8)
        a = np.clip((outer - rr) / (1.2 * S), 0, 1) * np.clip((rr - inner) / (0.8 * S), 0, 1)
        arr[..., 3] = (a * 255).astype(np.uint8)
        ring = Image.fromarray(arr, "RGBA")
        cv.alpha_composite(ring.filter(ImageFilter.GaussianBlur(2.2 * S)))
        cv.alpha_composite(ring)
        ImageDraw.Draw(cv).ellipse((cx - outer, cy - outer, cx + outer, cy + outer), outline=(40, 26, 12, 180), width=int(0.9 * S))
        write_asset(OUT, name, cv)


def gen_badges():
    specs = [
        ("review_badge_open_v10", [(0.0, (152, 26, 32, 245)), (0.5, (200, 52, 58, 245)), (1.0, (118, 16, 24, 245))],
         [(0.0, (246, 176, 150, 200)), (1.0, (140, 56, 46, 200))], "开牌", (255, 240, 226)),
        ("review_badge_discard_v10", [(0.0, (78, 100, 128, 240)), (0.5, (48, 66, 94, 240)), (1.0, (30, 44, 66, 240))],
         [(0.0, (170, 190, 216, 190)), (1.0, (80, 98, 124, 190))], "弃牌", (226, 232, 242)),
        ("review_badge_rest_v10", [(0.0, (72, 58, 52, 240)), (1.0, (38, 30, 28, 240))],
         [(0.0, (186, 162, 130, 200)), (1.0, (96, 82, 64, 195))], "休牌", (242, 232, 220)),
    ]
    for name, base, border, s, col in specs:
        cv = canvas(68, 26)
        lay, _ = rrect_layer(68, 26, 13, base, border_stops=border, bw=1.0)
        cv.alpha_composite(lay)
        text_on(cv, (34, 12.8), s, 16.5, fill=col + (255,), anchor="mm", font_path=FONT, shadow=((0, 1), (0, 0, 0, 130)))
        write_asset(OUT, name, cv)
    cv = canvas(36, 36)
    lay, _ = rrect_layer(36, 36, 18, [(0.0, (255, 232, 156, 255)), (0.5, (230, 176, 78, 255)), (1.0, (152, 102, 34, 255))],
                         border_stops=[(0.0, (255, 246, 208, 255)), (1.0, (150, 98, 30, 255))], bw=1.4)
    cv.alpha_composite(lay)
    text_on(cv, (18, 17.5), "庄", 20, fill=(92, 42, 12, 255), anchor="mm", font_path=HEITI)
    write_asset(OUT, "review_dealer_badge_v10", cv)


def gen_flip():
    cv = canvas(122, 60)
    lay, _ = rrect_layer(122, 60, 30, [(0.0, (128, 26, 34, 235)), (0.45, (86, 15, 22, 232)), (1.0, (46, 9, 14, 235))],
                         border_stops=[(0.0, (248, 208, 148, 245)), (0.5, (200, 146, 80, 230)), (1.0, (240, 190, 118, 240))], bw=1.5, top_hi=True)
    cv.alpha_composite(lay)
    hi = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    ImageDraw.Draw(hi).rounded_rectangle((10 * S, 3 * S, 112 * S, 26 * S), int(12 * S), fill=(255, 196, 164, 34))
    cv.alpha_composite(hi.filter(ImageFilter.GaussianBlur(2.4 * S)))
    write_asset(OUT, "review_flip_btn_v10", cv)
    g = canvas(10, 10)
    diamond(g, 5, 5, 4.2, (255, 218, 140, 255), outline=(255, 240, 196, 255), lw=0.6)
    write_asset(OUT, "review_flip_gem_v10", g)


def gen_tabs():
    specs = [
        ("review_tab_huigu_on_v10", True, "牌局回顾"),
        ("review_tab_paipu_on_v10", True, "文字牌谱"),
        ("review_tab_huigu_off_v10", False, "牌局回顾"),
        ("review_tab_paipu_off_v10", False, "文字牌谱"),
    ]
    for name, on, txt in specs:
        cv = canvas(274, 74)
        if on:
            lay, _ = rrect_layer(274, 74, 37, [(0.0, (255, 244, 208, 255)), (0.32, (250, 218, 152, 255)), (0.68, (226, 170, 92, 255)), (1.0, (186, 126, 52, 255))],
                                 border_stops=[(0.0, (255, 248, 226, 240)), (0.5, (240, 200, 134, 230)), (1.0, (176, 118, 50, 230))], bw=1.4)
            cv.alpha_composite(lay)
            hi = Image.new("RGBA", cv.size, (0, 0, 0, 0))
            ImageDraw.Draw(hi).rounded_rectangle((14 * S, 3 * S, 260 * S, 26 * S), int(11 * S), fill=(255, 252, 232, 115))
            cv.alpha_composite(hi.filter(ImageFilter.GaussianBlur(2.6 * S)))
            rg = Image.new("RGBA", cv.size, (0, 0, 0, 0))
            ImageDraw.Draw(rg).rounded_rectangle((4 * S, 62 * S, 270 * S, 71 * S), int(4 * S), fill=(255, 96, 66, 80))
            cv.alpha_composite(rg.filter(ImageFilter.GaussianBlur(3 * S)))
            text_on(cv, (137, 36), txt, 31, fill=(62, 30, 10, 255), anchor="mm", font_path=HEITI)
        else:
            lay, _ = rrect_layer(274, 74, 37, [(0.0, (24, 14, 16, 205)), (0.5, (12, 8, 10, 200)), (1.0, (9, 6, 8, 205))],
                                 border_stops=BORDER, bw=1.2)
            cv.alpha_composite(lay)
            # 未选中态：顶部红点光 + 底部红晕
            glow = Image.new("RGBA", cv.size, (0, 0, 0, 0))
            radial_glow(glow, 168, 1, 26, 9, (255, 40, 54), 210)
            pg = Image.new("RGBA", cv.size, (0, 0, 0, 0))
            ImageDraw.Draw(pg).rounded_rectangle((54 * S, 70 * S, 222 * S, 72 * S), 2, fill=(255, 50, 62, 180))
            cv.alpha_composite(pg.filter(ImageFilter.GaussianBlur(2.6 * S)))
            cv.alpha_composite(glow.filter(ImageFilter.GaussianBlur(2.2 * S)))
            ImageDraw.Draw(cv).ellipse((165.5 * S, 0.2 * S, 170.5 * S, 3.2 * S), fill=(255, 210, 200, 235))
            text_on(cv, (137, 36), txt, 31, grad=[(0.0, (255, 248, 234, 255)), (1.0, (236, 222, 204, 255))], anchor="mm", font_path=HEITI,
                    shadow=((0, 1), (0, 0, 0, 160)))
        write_asset(OUT, name, cv)


def gen_pager():
    for name, kind in [("review_pg_first_ingame_v10", "first"), ("review_pg_prev_ingame_v10", "prev"),
                       ("review_pg_next_ingame_v10", "next"), ("review_pg_last_ingame_v10", "last")]:
        cv = canvas(54, 54)
        lay, _ = rrect_layer(54, 54, 27, [(0.0, (26, 15, 16, 215)), (0.5, (13, 9, 10, 210)), (1.0, (9, 6, 8, 215))],
                             border_stops=[(0.0, (222, 186, 126, 230)), (1.0, (122, 92, 54, 210))], bw=1.25, top_hi=True)
        cv.alpha_composite(lay)
        col = (252, 222, 160, 255)
        d = ImageDraw.Draw(cv); cy = 27
        def tri(x, dirn, w=5.0, h=6.4):
            pts = [((x + dirn * w) * S, cy * S), ((x) * S, (cy - h) * S), ((x) * S, (cy + h) * S)]
            d.polygon(pts, fill=col)
        def bar(x):
            d.rounded_rectangle(((x - 1.2) * S, (cy - 6.8) * S, (x + 1.2) * S, (cy + 6.8) * S), int(1 * S), fill=col)
        if kind == "first":
            bar(18); tri(30, -1)
        elif kind == "prev":
            tri(31, -1)
        elif kind == "next":
            tri(23, 1)
        else:
            bar(36); tri(24, 1)
        write_asset(OUT, name, cv)
    cv = canvas(238, 52)
    lay, _ = rrect_layer(238, 52, 26, [(0.0, (24, 14, 15, 212)), (0.5, (12, 8, 10, 208)), (1.0, (8, 6, 8, 212))],
                         border_stops=[(0.0, (210, 176, 120, 225)), (1.0, (116, 88, 52, 205))], bw=1.2)
    cv.alpha_composite(lay)
    for x in (17, 221):
        diamond(cv, x, 26, 3.2, (214, 176, 112, 220))
    write_asset(OUT, "review_page_pill_ingame_v10", cv)
    w, h = 300, 16
    W, H = w * S, h * S
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(cv)
    for side in (-1, 1):
        for i in range(int(120 * S)):
            a = int(110 * (1 - i / (120 * S)) ** 1.5)
            x = (150 - 14 - i / S) * S if side < 0 else (150 + 14 + i / S) * S
            d.point((int(x), int(8 * S)), fill=(200, 164, 104, a))
    for dx, col in [(-11, (248, 212, 132, 255)), (0, (238, 60, 64, 255)), (11, (248, 212, 132, 255))]:
        radial_glow(cv, 150 + dx, 8, 6, 6, col[:3], 90)
        ImageDraw.Draw(cv).ellipse(((150 + dx - 2.6) * S, 5.4 * S, (150 + dx + 2.6) * S, 10.6 * S), fill=col)
    write_asset(OUT, "review_footer_deco_v10", cv)


def gen_round():
    w, h = 599, 120
    cv = canvas(w, h)
    lay, _ = rrect_layer(w, h, 26, [(0.0, (20, 12, 14, 214)), (0.18, (11, 8, 10, 208)), (0.82, (8, 6, 8, 208)), (1.0, (13, 8, 10, 214))],
                         border_stops=BORDER, bw=1.2, top_hi=False)
    cv.alpha_composite(lay)
    # 顶部偏右红霓虹 / 底部偏中红霓虹
    def glow_arc(cx, y, rx, ry, alpha=200):
        g = Image.new("RGBA", cv.size, (0, 0, 0, 0))
        radial_glow(g, cx, y, rx, ry, (255, 42, 54), alpha)
        cv.alpha_composite(g.filter(ImageFilter.GaussianBlur(2.4 * S)))
    glow_arc(410, 1.5, 95, 6, 200)
    glow_arc(310, h - 1.5, 120, 6, 200)
    c = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(c)
    cd.rounded_rectangle((350 * S, 1.0 * S, 500 * S, 2.6 * S), 1, fill=(255, 176, 156, 225))
    cd.rounded_rectangle((235 * S, (h - 2.6) * S, 420 * S, (h - 1.0) * S), 1, fill=(255, 176, 156, 225))
    cv.alpha_composite(c.filter(ImageFilter.GaussianBlur(0.7 * S)))
    write_asset(OUT, "review_round_bg_v10", cv)
    mp = os.path.join(OUT, "review_round_bg_v10.png.meta")
    meta = json.load(open(mp, encoding="utf-8"))
    sub = list(meta["subMetas"].values())[0]
    sub["borderTop"] = int(27 * S); sub["borderBottom"] = int(27 * S)
    sub["borderLeft"] = int(26 * S); sub["borderRight"] = int(26 * S)
    json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    tr = Image.new("RGBA", (int(599 * S), int(54 * S)), (0, 0, 0, 0))
    write_asset(OUT, "review_round_head_v10", tr)


def gen_paipu_row():
    cv = canvas(576, 60)
    ImageDraw.Draw(cv).line([(4 * S, 59 * S), (572 * S, 59 * S)], fill=(130, 108, 86, 40), width=int(1 * S))
    write_asset(OUT, "review_paipu_row_v10", cv)
    b = canvas(4, 38)
    ImageDraw.Draw(b).rounded_rectangle((0, 0, 4 * S - 1, 38 * S - 1), int(2 * S), fill=(255, 255, 255, 255))
    write_asset(OUT, "review_paipu_bar_v10", b)
    # 头像环 64x64 白色（脚本染色）
    r = canvas(64, 64)
    W, H = r.size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    c = 32 * S
    rr = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    a = np.clip(((32 * S) - rr) / (1.1 * S), 0, 1) * np.clip((rr - (27.2 * S)) / (0.9 * S), 0, 1)
    arr = np.zeros((H, W, 4), dtype=np.uint8); arr[..., :3] = 255; arr[..., 3] = (a * 255).astype(np.uint8)
    ring = Image.fromarray(arr, "RGBA")
    r.alpha_composite(ring.filter(ImageFilter.GaussianBlur(1.6 * S)))
    r.alpha_composite(ring)
    write_asset(OUT, "review_paipu_ring_v10", r)


def gen_dec_badges():
    specs = {
        "弃": ((146, 148, 152), (84, 86, 92), (228, 230, 234)),
        "丢": ((146, 148, 152), (84, 86, 92), (228, 230, 234)),
        "跟": ((190, 84, 246), (112, 34, 190), (255, 244, 255)),
        "敲": ((198, 88, 242), (118, 36, 188), (255, 244, 255)),
        "大": ((78, 138, 236), (36, 78, 172), (238, 246, 255)),
        "休": ((100, 120, 158), (48, 64, 98), (238, 242, 250)),
        "挨": ((236, 150, 72), (160, 76, 30), (255, 246, 232)),
        "挨-": ((154, 114, 94), (86, 60, 50), (238, 230, 222)),
    }
    tmpl = os.path.join(DEC_OUT, "跟.png.meta")
    ids = {}
    for ch, (hi, lo, fg) in specs.items():
        cv = canvas(56, 44)
        mid = tuple(int((hi[i] + lo[i]) / 2) for i in range(3))
        lay, _ = rrect_layer(56, 44, 12, [(0.0, hi + (250,)), (0.5, mid + (250,)), (1.0, lo + (250,))],
                             border_stops=[(0.0, (255, 255, 255, 110)), (1.0, (0, 0, 0, 80))], bw=1.1)
        cv.alpha_composite(lay)
        hl = Image.new("RGBA", cv.size, (0, 0, 0, 0))
        ImageDraw.Draw(hl).rounded_rectangle((7 * S, 3 * S, 49 * S, 17 * S), int(7 * S), fill=(255, 255, 255, 40))
        cv.alpha_composite(hl.filter(ImageFilter.GaussianBlur(1.8 * S)))
        text_on(cv, (28, 22), ch, 24, fill=fg + (255,), anchor="mm", font_path=HEITI, shadow=((0, 1.2), (0, 0, 0, 130)))
        write_asset(DEC_OUT, ch, cv, ids=ids, template_meta=tmpl)
    json.dump({"ids": ids}, open(os.path.join(SRCDIR, "review_v11_dec_ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    gen_bg(); gen_title(); gen_close(); gen_mode_badge(); gen_infobar(); gen_rows()
    gen_avatar_rings(); gen_badges(); gen_flip(); gen_tabs(); gen_pager(); gen_round(); gen_paipu_row(); gen_dec_badges()
    print("DONE")
