# -*- coding: utf-8 -*-
"""V12：直接按参考图 IMG_5162/5163 切图（保留动态文字位置擦除），与参考像素级一致。"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Volumes/SSD/qing"
SRCDIR = os.path.join(ROOT, "design-previews/效果图V10-new/_source/34-牌局回顾V10")
sys.path.insert(0, os.path.join(ROOT, "design-previews/效果图V10-new/_source"))
from v10_redraw_utils import write_asset

OUT = os.path.join(ROOT, "assets/V10/20-牌局回顾与文字牌谱")
DEC_OUT = os.path.join(ROOT, "assets/resources/other/牌谱")
HG = Image.open("/tmp/mock2/hg_2x.png").convert("RGB")
PP = Image.open("/tmp/mock2/pp_2x.png").convert("RGB")


def crop2(m, x, y, w, h):
    x2, y2, w2, h2 = int(round(x * 2)), int(round(y * 2)), int(round(w * 2)), int(round(h * 2))
    return m.crop((x2, y2, x2 + w2, y2 + h2)).convert("RGBA")


def rounded_alpha(w, h, r, alpha=248, corners=(1, 1, 1, 1)):
    W, H = w * 2, h * 2
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    rr = int(round(r * 2))
    d.rounded_rectangle((0, 0, W - 1, H - 1), rr, fill=alpha, corners=tuple(bool(c) for c in corners))
    return m


def save(name, im, meta=True):
    write_asset(OUT, name, im)


def with_alpha(im, alpha):
    """整体压低透明度，让牌桌可透过面板/卡片看到（保留原 RGB）。"""
    a = np.asarray(im.convert("RGBA")).astype(np.float32).copy()
    a[..., 3] = a[..., 3] * (alpha / 255.0)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def erase_fill(im, boxes, sample_x, pad=1):
    """用同一水平行 sample_x 区间的中位色填充 boxes（逻辑坐标，相对 im 左上，im 为 2x）。"""
    a = np.asarray(im).copy()
    H, W = a.shape[:2]
    sx0, sx1 = int(sample_x[0] * 2), int(sample_x[1] * 2)
    for (x0, y0, x1, y1) in boxes:
        X0, Y0, X1, Y1 = max(0, int(x0 * 2)), max(0, int(y0 * 2)), min(W, int(x1 * 2)), min(H, int(y1 * 2))
        for y in range(Y0, Y1):
            row = a[y, sx0:sx1, :3]
            col = np.median(row, axis=0)
            a[y, X0:X1, :3] = col
    # 边缘羽化 1px
    return Image.fromarray(a, "RGBA").filter(ImageFilter.GaussianBlur(0.4))


def synth_interior(crop, inset=3, cell=24, mask_keep=None):
    """保留外圈 inset 像素原边框，内部重建为左右暗部取样的水平渐变底色。"""
    a = np.asarray(crop).astype(np.float32)
    H, W = a.shape[:2]
    lc = _strip_colors(a, 11, 16, pct=40)
    rc = _strip_colors(a, (W / 2 - 30), (W / 2 - 12), pct=40)
    t = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    field = lc[:, None, :] * (1 - t) + rc[:, None, :] * t
    out = a.copy()
    ii = int(inset * 2)
    m = np.zeros((H, W), bool)
    m[ii:H - ii, ii:W - ii] = True
    if mask_keep is not None:
        m &= ~mask_keep
    for c in range(3):
        out[..., c] = np.where(m, field[..., c], a[..., c])
    out[..., 3] = 255
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def _strip_colors(a, x0, x1, pct=35):
    """逐行返回 [x0,x1) 区间里暗像素（低分位）的平均色，H×3。"""
    strip = a[:, int(x0 * 2):int(x1 * 2), :3]
    lum = strip.mean(2)
    H = strip.shape[0]
    out = np.zeros((H, 3), np.float32)
    for y in range(H):
        l = lum[y]
        thr = np.percentile(l, pct)
        sel = strip[y][l <= thr + 0.5]
        out[y] = sel.mean(0) if len(sel) else np.array([8, 5, 7], np.float32)
    # 纵向平滑
    k = np.ones(17, np.float32) / 17
    for c in range(3):
        out[:, c] = np.convolve(np.pad(out[:, c], 8, mode="edge"), k, mode="valid")
    return out


def clean_bg(src):
    """面板内胆：按行的左右暗部取样色水平渐变，去掉全部内容，只保留底色+红晕。"""
    a = np.asarray(src).astype(np.float32)
    H, W = a.shape[:2]
    left = _strip_colors(a, 14, 20)      # 紧贴左边装饰条内侧
    right = _strip_colors(a, 622, 639)   # 右侧留白
    t = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    field = left[:, None, :] * (1 - t) + right[:, None, :] * t
    field = np.asarray(Image.fromarray(np.clip(field, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
    field += np.random.default_rng(3).normal(0, 0.7, (H, W, 1))
    return np.clip(field, 0, 255)


def gen_bg_and_static():
    # 背景面板：orig x123 → logical 109，右到屏幕边，宽 641，高 1587
    raw = crop2(HG, 109, 0, 641, 1587)
    ra = np.asarray(raw)[..., :3].astype(np.float32)
    H, W = ra.shape[:2]
    field = clean_bg(raw)
    out = field.copy()
    # 贴回纯装饰区：顶部激光带(y<96)、底部红弧带(y>=1395)、左侧霓虹边(x<14)、••• 三点
    def paste_rect(x0, y0, x1, y1, fx=0, fy=0):
        X0, Y0, X1, Y1 = int(x0 * 2), int(y0 * 2), int(x1 * 2), int(y1 * 2)
        out[Y0:Y1, X0:X1] = ra[Y0:Y1, X0:X1]
    paste_rect(0, 0, 641, 96)
    paste_rect(0, 1395, 641, 1587)
    paste_rect(0, 0, 14, 1587)
    # ••• 三点小补丁（带羽化）
    px0, py0, px1, py1 = 404, 118, 460, 150
    patch = ra[py0 * 2:py1 * 2, px0 * 2:px1 * 2]
    out[py0 * 2:py1 * 2, px0 * 2:px1 * 2] = patch
    out = np.clip(out, 0, 255).astype(np.uint8)
    bg = Image.fromarray(out, "RGB").convert("RGBA")
    # 接缝羽化
    bg = bg.filter(ImageFilter.GaussianBlur(0.6))
    bg.putalpha(rounded_alpha(641, 1587, 26, 190, corners=(1, 1, 0, 0)))
    save("review_bg_ingame_v10", bg)

    # 标题透明抠出（按亮度取 alpha，金渐变字+红底条，软边光晕）
    tt = crop2(HG, 188, 99, 184, 68)
    ta = np.asarray(tt).astype(np.float32)
    mx = ta[..., :3].max(2)
    alpha = np.clip((mx - 38) / 46.0, 0, 1) * 255
    # 红条/字全保留，暗背景清零
    ta[..., 3] = alpha
    save("review_title_bg_ingame_v10", Image.fromarray(ta.astype(np.uint8), "RGBA"))
    save("review_close_v10", crop2(HG, 126, 107, 52, 52))
    save("review_mode_badge_v10", crop2(HG, 576, 112, 148, 44))

    # 奖池信息条：擦掉 “奖池” / “芒果400”
    info = crop2(HG, 131, 188, 594, 64)
    info = erase_fill(info, [(232, 8, 308, 56), (455, 8, 572, 56)], sample_x=(376, 440))
    save("review_infobar_v10", with_alpha(info, 225))

    # 文字牌谱信息条 125,178,600x68：擦掉 “第5局” “文字牌谱” “1轮·5条”，保留菱形/竖向分隔线
    tinfo = crop2(PP, 125, 178, 600, 68)
    tinfo = erase_fill(tinfo, [(52, 11, 150, 57), (196, 11, 322, 57), (460, 11, 584, 57)], sample_x=(340, 430))
    save("review_infobar_text_v10", with_alpha(tinfo, 225))

    # 翻牌按钮 122x49 @ (602,1067)：切图，擦掉价格行（钻标+500钻），保留“翻牌”美术字
    flip = crop2(HG, 602, 1067, 122, 49)
    flip = erase_fill(flip, [(15, 21, 100, 45)], sample_x=(5, 13))
    save("review_flip_btn_v10", flip)

    # 牌背：从参考切（row2 左侧牌背）
    save("review_cardback_v10", crop2(HG, 284, 516, 63, 84))


def gen_rows_and_badges():
    specs = [("review_row_open_v10", 275, 275), ("review_row_dealer_v10", 473, 275), ("review_row_discard_v10", 869, 869)]
    for name, srctop, _ in specs:
        src = crop2(HG, 131, srctop, 594, 180)
        out = synth_interior(src, inset=3, cell=30)
        save(name, with_alpha(out, 220))
    # 状态徽章
    save("review_badge_open_v10", crop2(HG, 162, 376, 68, 26))
    save("review_badge_discard_v10", crop2(HG, 162, 574, 68, 26))
    # 庄
    save("review_dealer_badge_v10", crop2(HG, 147, 482, 36, 36))
    # 头像环（挖空中心）
    def ring(name, cx, cy):
        im = crop2(HG, cx - 47, cy - 47, 94, 94)
        a = np.asarray(im).astype(np.float32)
        H, W = a.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        c = 47 * 2
        rr = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
        inner = 41.6 * 2
        k = np.clip((rr - inner) / 1.6, 0, 1)
        a[..., 3] = k * 255
        save(name, Image.fromarray(a.astype(np.uint8), "RGBA"))
    ring("review_avatar_frame_v10", 195, 332)
    ring("review_avatar_ring_open_v10", 195, 332)
    ring("review_avatar_ring_discard_v10", 195, 332)


def gen_tabs_pager():
    # Tab 274x74：牌局回顾选中/未选中取自 HG；文字牌谱选中/未选中取自 PP（各自原图位置裁剪）
    save("review_tab_huigu_on_v10", crop2(HG, 147, 1190, 274, 74))
    save("review_tab_paipu_off_v10", crop2(HG, 437, 1190, 274, 74))
    save("review_tab_huigu_off_v10", crop2(PP, 147, 1213, 274, 74))
    save("review_tab_paipu_on_v10", crop2(PP, 437, 1213, 274, 74))
    for name, cx in [("review_pg_first_ingame_v10", 178), ("review_pg_prev_ingame_v10", 263.5),
                     ("review_pg_next_ingame_v10", 596.5), ("review_pg_last_ingame_v10", 680.5)]:
        save(name, crop2(HG, cx - 27, 1300, 54, 54))
    pill = crop2(HG, 311, 1300, 238, 52)
    pill = erase_fill(pill, [(64, 10, 174, 44)], sample_x=(30, 46))
    save("review_page_pill_ingame_v10", pill)
    save("review_footer_deco_v10", crop2(HG, 276, 1376, 300, 16))


def gen_round_and_paipu():
    # 9-slice 轮次盒 599x120：顶部40px、底部40px 取自展开的第一轮（保留红霓虹弧光），中段纯暗底
    top = crop2(PP, 125, 269, 599, 40)
    top = erase_fill(top, [(6, 11, 593, 39)], sample_x=(200, 260))
    bot = crop2(PP, 125, 586, 599, 40)
    bot = erase_fill(bot, [(6, 0, 593, 32)], sample_x=(200, 260))
    # 中段：取顶部内胆暗色，纯色 + 微噪
    a = np.asarray(top).astype(np.float32)
    midrow = a[70:76, 40:80, :3].reshape(-1, 3)
    basecol = midrow[midrow.mean(1) <= np.percentile(midrow.mean(1), 40)].mean(0)
    mid = np.zeros((80, 1198, 3), np.float32) + basecol
    mid += np.random.default_rng(5).normal(0, 0.7, (80, 1198, 1))
    mid = Image.fromarray(np.clip(mid, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    base = Image.new("RGBA", (599 * 2, 120 * 2), (0, 0, 0, 0))
    base.paste(top, (0, 0)); base.paste(mid, (0, 80)); base.paste(bot, (0, 160))
    save("review_round_bg_v10", with_alpha(base, 225))
    mp = os.path.join(OUT, "review_round_bg_v10.png.meta")
    meta = json.load(open(mp, encoding="utf-8"))
    sub = list(meta["subMetas"].values())[0]
    sub["borderTop"] = 54; sub["borderBottom"] = 54; sub["borderLeft"] = 52; sub["borderRight"] = 52
    json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    save("review_round_head_v10", Image.new("RGBA", (599 * 2, 54 * 2), (0, 0, 0, 0)))

    # 决策徽章：切参考里的 弃 / 跟；其余沿用已有
    for ch, y in [("弃", 331), ("跟", 391)]:
        im = crop2(PP, 394, y, 56, 44)
        dst = os.path.join(DEC_OUT, ch + ".png")
        assert os.path.exists(dst + ".meta"), dst
        im.save(dst)
    print("done v12")


if __name__ == "__main__":
    gen_bg_and_static(); gen_rows_and_badges(); gen_tabs_pager(); gen_round_and_paipu()
